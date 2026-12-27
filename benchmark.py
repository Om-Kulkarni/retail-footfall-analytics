"""Measure how fast detection and the full pipeline run on this computer.

    python benchmark.py                 # the real measurement, saved in results/speed.json
    python benchmark.py --trial         # a few frames, to check that everything works

Close other programs and plug the laptop in first. The script will not start on battery.

Detection is timed with PyTorch and ONNX, each on the CPU and the graphics card. One frame's time
covers preparing the picture, the model, and turning its output into boxes. Frames are read from
disk beforehand, so reading is not in it.

The full pipeline is then timed on the fastest of those setups. One frame's time covers reading
the frame, detection and tracking, the same work as track.py.

Each setup runs in its own process: some warm-up frames, then the same frames several times. The
middle run is published, which is the run whose FPS is neither the fastest nor the slowest. Its
FPS, p50 and p95 all come from that one run. Every run is kept in the results file.

ONNX Runtime can fall back to the CPU without an error. So each row records the device the model
is really on, and a row on the wrong device is skipped with a reason and no number.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from footfall.config import load_config
from footfall.speed import (
    SETUPS,
    best_setup,
    device_problem,
    differences,
    middle_run,
    summarise_run,
    to_markdown,
    without_paths,
)

PIPELINE = "full-pipeline"
TRIAL = {"warmup": 2, "frames": 5, "runs": 3, "results": "outputs/speed-trial.json"}
PACKAGES = ["torch", "torchvision", "ultralytics", "onnxruntime-gpu", "onnxruntime", "onnx", "opencv-python",
            "numpy", "lap"]


class Skip(Exception):
    """A setup that cannot be measured here, with the reason."""


# --- One setup, in its own process ---------------------------------------------------------------


def onnx_path(cfg: dict) -> Path:
    return Path(cfg["weights"]).with_suffix(".onnx")


def look_inside(model) -> dict:
    """What the loaded model is really running on, asked of the model itself."""
    backend = model.predictor.model.backend
    if hasattr(backend, "session"):
        providers = backend.session.get_providers()
        threads = backend.session.get_session_options().intra_op_num_threads
        used = "gpu" if "CUDAExecutionProvider" in providers else "cpu"
        kind = backend.session.get_inputs()[0].type
        precision = {"tensor(float)": "float32", "tensor(float16)": "float16"}.get(kind, kind)
        found = {"onnx_providers": providers}
    else:
        import torch

        weight = next(backend.model.parameters())
        threads = torch.get_num_threads()
        used = "gpu" if weight.device.type == "cuda" else weight.device.type
        precision = str(weight.dtype).removeprefix("torch.")
        found = {}
    return {"device_used": used, "precision": precision, "cpu_threads": threads if used == "cpu" else None, **found}


def input_shape(model, run_once) -> list[int]:
    """The size of the picture the model is given, seen by watching one untimed frame."""
    predictor, seen = model.predictor, []
    original = predictor.preprocess

    def watch(images):
        tensor = original(images)
        seen.append(list(tensor.shape))
        return tensor

    predictor.preprocess = watch
    run_once()
    predictor.preprocess = original
    return seen[0]


def measure(setup: str, detector: str, cfg: dict, plan: dict) -> dict:
    """Time one setup. `detector` is the engine and device it runs on."""
    engine, wanted = SETUPS[detector]
    if engine == "onnx" and not onnx_path(cfg).exists():
        raise Skip(f"{onnx_path(cfg).as_posix()} was not found. Run export.py first.")

    import torch
    from ultralytics import YOLO

    from footfall.video import read_frames
    from track import track_frame

    if wanted == "gpu" and not torch.cuda.is_available():
        raise Skip("PyTorch found no graphics card it can use. See the graphics card steps in SETUP.md.")

    model = YOLO(onnx_path(cfg) if engine == "onnx" else cfg["weights"], task="detect")
    options = {
        "device": 0 if wanted == "gpu" else "cpu",
        "imgsz": plan["onnx_input"] if engine == "onnx" else cfg["imgsz"],
        "conf": cfg["conf"],
        "classes": [cfg["person_class_id"]],
    }

    def read(count: int):
        return read_frames(cfg["video"], cfg["start_s"], count)

    if setup == PIPELINE:
        # Opened before the warm-up, so that skipping to the chosen minute is not timed and does
        # not leave the graphics card idle between runs.
        clips = [read(plan["frames"]) for _ in range(plan["runs"])]
        warm = list(read(plan["warmup"]))

        def one(frame, index=0):
            return track_frame(model, frame, index, cfg, **options)

        def timed_run(number: int) -> list[float]:
            for tracker in model.predictor.trackers:  # every run starts with no tracks, like track.py
                tracker.reset()
            rows, times = [], []
            for index in range(plan["frames"]):
                start = time.perf_counter()
                rows += one(next(clips[number]), index)
                times.append((time.perf_counter() - start) * 1000)
            return times
    else:
        frames = list(read(max(plan["frames"], plan["warmup"])))
        warm = frames[: plan["warmup"]]

        def one(frame):
            return model.predict(frame, verbose=False, **options)

        def timed_run(number: int) -> list[float]:
            times = []
            for frame in frames[: plan["frames"]]:
                start = time.perf_counter()
                one(frame)
                times.append((time.perf_counter() - start) * 1000)
            return times

    for frame in warm:
        one(frame)
    shape = input_shape(model, lambda: one(warm[0]))

    def check_device() -> dict:
        inside = look_inside(model)
        problem = device_problem(wanted, inside["device_used"])
        if problem:
            raise Skip(problem)
        return inside

    check_device()
    runs = [summarise_run(timed_run(number)) for number in range(plan["runs"])]
    inside = check_device()  # again, because ONNX Runtime can also fall back part-way through
    published = middle_run(runs)
    runs = [{key: round(value, 3) for key, value in run.items()} for run in [published, *runs]]
    return {"status": "ok", **runs[0], **inside, "input_shape": shape, "conf": cfg["conf"], "runs": runs[1:]}


def worker(setup: str, detector: str, cfg: dict, plan: dict, answer: Path) -> None:
    try:
        row = measure(setup, detector, cfg, plan)
    except Skip as skip:
        row = {"status": "skipped", "reason": str(skip)}
    except Exception as error:
        row = {"status": "skipped", "reason": without_paths(f"It failed with {type(error).__name__}: {error}")[:300]}
    answer.write_text(json.dumps(row), encoding="utf-8")


# --- The whole measurement -----------------------------------------------------------------------


def run_setup(setup: str, detector: str, args: argparse.Namespace) -> dict:
    print(f"Measuring {setup}" + (f" on {detector}" if setup == PIPELINE else "") + " ...", flush=True)
    # Ultralytics would otherwise install or download missing parts in the middle of a measurement.
    env = {**os.environ, "YOLO_AUTOINSTALL": "false", "YOLO_OFFLINE": "true"}
    with tempfile.TemporaryDirectory() as folder:
        answer = Path(folder) / "row.json"
        command = [sys.executable, __file__, "--config", args.config, "--worker", setup, detector, str(answer)]
        done = subprocess.run(command + (["--trial"] if args.trial else []), env=env)
        if answer.exists():
            row = json.loads(answer.read_text(encoding="utf-8"))
        else:
            row = {"status": "skipped", "reason": f"Its process stopped early with exit code {done.returncode}."}
    return {"setup": setup, **({"detector": detector} if setup == PIPELINE else {}), **row}


def ask_nvidia(fields: str) -> list[str] | None:
    try:
        done = subprocess.run(["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, check=True)
        return [value.strip() for value in done.stdout.splitlines()[0].split(",")]
    except (OSError, subprocess.CalledProcessError, IndexError):
        return None


def cpu_name() -> str:
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    if Path("/proc/cpuinfo").exists():
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def hardware() -> dict:
    import psutil

    gpu = ask_nvidia("name,driver_version,memory.total")
    return {
        "cpu": cpu_name(),
        "cpu_cores": psutil.cpu_count(logical=False),
        "cpu_logical_cores": psutil.cpu_count(),
        "memory_gb": round(psutil.virtual_memory().total / 2**30),
        "gpu": gpu and gpu[0],
        "gpu_driver": gpu and gpu[1],
        "gpu_memory_mb": gpu and int(gpu[2]),
    }


def os_name() -> str:
    # Python 3.11 calls Windows 11 "Windows-10". Build 22000 was the first Windows 11.
    if sys.platform == "win32" and sys.getwindowsversion().build >= 22000:
        return f"Windows 11, build {sys.getwindowsversion().build}"
    return platform.platform()


def software() -> dict:
    found = {"os": os_name(), "python": platform.python_version()}
    for name in PACKAGES:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            found[name] = None
    try:
        import torch

        found["cuda_used_by_torch"] = torch.version.cuda
    except ImportError:
        pass
    return found


def power_source() -> str:
    import psutil

    battery = psutil.sensors_battery()
    if battery is None:
        return "mains, no battery"
    return {True: "plugged in", False: "on battery"}.get(battery.power_plugged, "unknown")


def load_now() -> dict:
    """How busy the computer already is, in percent. Other programs would slow the measurement."""
    import psutil

    gpu = ask_nvidia("utilization.gpu")
    return {"cpu": psutil.cpu_percent(interval=2), "gpu": gpu and float(gpu[0])}


def file_note(path: Path) -> dict | None:
    return {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} if path.exists() else None


def warn(text: str) -> None:
    print(f"\n*** WARNING: {text} ***\n", file=sys.stderr, flush=True)


def main(cfg: dict, plan: dict, args: argparse.Namespace) -> None:
    from footfall.video import video_info

    out = Path(plan["results"])
    if out.exists() and not (args.trial or args.overwrite):
        raise SystemExit(f"{out.as_posix()} already exists. Add --overwrite to replace it.")
    unknown = set(plan["setups"]) - set(SETUPS)
    if unknown:
        raise SystemExit(f"Unknown setups in the settings: {sorted(unknown)}. Use some of {list(SETUPS)}.")
    if plan["runs"] % 2 == 0:
        raise SystemExit("The number of runs in the settings must be odd, so that there is a middle one.")
    if not Path(cfg["weights"]).exists():
        raise SystemExit(f"Cannot find {cfg['weights']}. See SETUP.md for how to get the weights.")
    clip = video_info(cfg["video"])

    power = power_source()
    if power == "on battery":
        if not args.trial:
            raise SystemExit("The laptop is on battery, which slows it down. Plug it in and start again.")
        warn("The laptop is on battery")
    elif power == "unknown":
        warn("Cannot tell whether the laptop is plugged in")
    load = load_now()
    if max(load["cpu"], load["gpu"] or 0) > 10:
        warn(f"The computer is busy (CPU {load['cpu']}%, graphics card {load['gpu']}%). Close other programs")

    machine = hardware()
    started = datetime.now(timezone.utc)
    rows = [run_setup(setup, setup, args) for setup in plan["setups"]]
    best = best_setup(rows)
    if best:
        rows.append(run_setup(PIPELINE, best, args))
    else:
        rows.append({"setup": PIPELINE, "status": "skipped", "reason": "No detection setup could be measured."})
    for row in rows:
        if row["status"] == "ok":
            row["device"] = machine[row["device_used"]] or row["device_used"].upper()

    power_after = power_source()
    if power_after != power:
        warn(f"The power source changed during the measurement, from '{power}' to '{power_after}'. Measure again")

    results = {
        "trial": args.trial,
        "started_utc": started.isoformat(timespec="seconds"),
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "power": {"start": power, "end": power_after},
        "load_before_percent": load,
        "hardware": machine,
        "software": software(),
        "clip": {"file": Path(cfg["video"]).name, "start_s": cfg["start_s"], **clip},
        "model": {"pytorch": file_note(Path(cfg["weights"])), "onnx": file_note(onnx_path(cfg))},
        "warmup_frames": plan["warmup"],
        "frames": plan["frames"],
        "runs": plan["runs"],
        "published": "the run with the middle FPS; its FPS, p50 and p95 are kept together",
        "detection_differences": differences(rows[:-1]),
        "rows": rows,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    if args.trial:
        print("\nTRIAL: too few frames for real speeds. Do not publish these.")
    print(f"\n{to_markdown(rows)}\n")
    for note in results["detection_differences"]:
        print(f"Not the same in every detection row: {note}")
    print(f"The clip plays at {clip['fps']:.0f} frames per second. Saved to {out.as_posix()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Measure how fast detection and the full pipeline run.")
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing results file")
    parser.add_argument("--trial", action="store_true", help="use a few frames and save in outputs/")
    parser.add_argument("--worker", nargs=3, metavar=("SETUP", "DETECTOR", "ANSWER"), help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    settings = load_config(arguments.config)
    steps = {**settings["benchmark"], **(TRIAL if arguments.trial else {})}
    if arguments.worker:
        worker(arguments.worker[0], arguments.worker[1], settings, steps, Path(arguments.worker[2]))
    else:
        main(settings, steps, arguments)
