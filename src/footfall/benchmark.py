"""Benchmark the detector across backends on the same frames.

    python -m footfall.benchmark --config configs/demo.yaml

Each backend times the whole per-frame call (preprocess, model, NMS) on the same frames from
the demo video, after a warmup. It writes benchmarks/results.json and prints a Markdown table
for the README. Backends that are not available on the machine are reported as skipped,
never filled in. Only commit numbers this script printed on your own hardware.

Use onnxruntime-gpu (and not onnxruntime) to get the onnx-cuda row.
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from pathlib import Path

from .config import load_config

BACKENDS = {
    "pytorch-cpu": ("pt", "cpu"),
    "pytorch-cuda": ("pt", 0),
    "onnx-cpu": ("onnx", "cpu"),
    "onnx-cuda": ("onnx", 0),
}


def load_frames(video: str, count: int):
    import cv2

    cap = cv2.VideoCapture(video)
    frames = []
    while len(frames) < count:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if not frames:
        raise SystemExit(f"No frames read from {video}")
    return frames


def bench_one(name: str, cfg: dict, frames: list, warmup: int) -> dict:
    import psutil
    from ultralytics import YOLO

    kind, device = BACKENDS[name]
    weights = cfg["weights"] if kind == "pt" else Path(cfg["weights"]).with_suffix(".onnx").as_posix()
    if kind == "onnx" and not Path(weights).exists():
        return {"backend": name, "status": "skipped", "reason": f"{weights} not found, run footfall.export"}
    if device == 0:
        try:
            import torch

            if not torch.cuda.is_available():
                return {"backend": name, "status": "skipped", "reason": "CUDA not available"}
        except ImportError:
            return {"backend": name, "status": "skipped", "reason": "torch not installed"}

    proc = psutil.Process()
    model = YOLO(weights, task="detect")
    kwargs = dict(device=device, imgsz=cfg["imgsz"], conf=cfg["conf"], classes=[cfg["person_class_id"]], verbose=False)
    try:
        for f in frames[:warmup]:
            model.predict(f, **kwargs)
    except Exception as exc:  # for example onnx-cuda without onnxruntime-gpu
        return {"backend": name, "status": "skipped", "reason": f"{type(exc).__name__}: {exc}"[:160]}

    rss_before = proc.memory_info().rss
    times = []
    for f in frames:
        t0 = time.perf_counter()
        model.predict(f, **kwargs)
        times.append((time.perf_counter() - t0) * 1000)
    rss_after = proc.memory_info().rss
    times.sort()
    return {
        "backend": name,
        "status": "ok",
        "frames": len(times),
        "fps": round(1000 / statistics.mean(times), 1),
        "p50_ms": round(times[len(times) // 2], 1),
        "p95_ms": round(times[int(len(times) * 0.95) - 1], 1),
        "rss_mb": round(rss_after / 1e6),
        "rss_delta_mb": round((rss_after - rss_before) / 1e6),
    }


def to_markdown(results: list[dict]) -> str:
    lines = ["| Backend | FPS | p50 ms | p95 ms | RSS MB |", "|---|---|---|---|---|"]
    for r in results:
        if r["status"] == "ok":
            lines.append(f"| {r['backend']} | {r['fps']} | {r['p50_ms']} | {r['p95_ms']} | {r['rss_mb']} |")
        else:
            lines.append(f"| {r['backend']} | skipped | | | {r['reason']} |")
    return "\n".join(lines)


def run(config_path: str) -> None:
    cfg = load_config(config_path)
    bcfg = cfg["benchmark"]
    frames = load_frames(cfg["video"], bcfg["frames"])
    results = [bench_one(b, cfg, frames, bcfg["warmup"]) for b in bcfg["backends"]]
    out = {
        "machine": platform.platform(),
        "processor": platform.processor(),
        "imgsz": cfg["imgsz"],
        "weights": cfg["weights"],
        "results": results,
    }
    Path("benchmarks").mkdir(exist_ok=True)
    Path("benchmarks/results.json").write_text(json.dumps(out, indent=2))
    print(to_markdown(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/demo.yaml")
    run(parser.parse_args().config)
