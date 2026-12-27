"""Working out and describing speed results. No model, video or graphics card is needed here."""
from __future__ import annotations

import math
import re

# The engine and device each detection row is named after.
SETUPS = {
    "pytorch-cpu": ("pytorch", "cpu"),
    "pytorch-gpu": ("pytorch", "gpu"),
    "onnx-cpu": ("onnx", "cpu"),
    "onnx-gpu": ("onnx", "gpu"),
}


def summarise_run(times_ms: list[float]) -> dict:
    """Frames per second over the whole run, and the frame times half and 95% of frames stayed within."""
    ordered = sorted(times_ms)

    def within(percent: int) -> float:
        # The nearest-rank percentile, so it is always a time that was really measured.
        return ordered[math.ceil(len(ordered) * percent / 100) - 1]

    return {"fps": 1000 * len(ordered) / sum(ordered), "p50_ms": within(50), "p95_ms": within(95)}


def middle_run(runs: list[dict]) -> dict:
    """The run whose FPS is neither the fastest nor the slowest.

    Its FPS, p50 and p95 are published together. They are never mixed from different runs.
    """
    if len(runs) % 2 == 0:
        raise ValueError(f"The number of runs must be odd to have a middle one, not {len(runs)}.")
    return sorted(runs, key=lambda run: run["fps"])[len(runs) // 2]


def device_problem(wanted: str, used: str) -> str | None:
    """Why a row cannot be published, if it did not run on the device it is named after."""
    if wanted == used:
        return None
    if wanted == "gpu":
        return "It ran on the CPU instead of the graphics card. See the graphics card steps in SETUP.md."
    return "It ran on the graphics card instead of the CPU."


def best_setup(rows: list[dict]) -> str | None:
    """The setup with the highest published FPS, leaving out skipped rows."""
    measured = [row for row in rows if row["status"] == "ok"]
    return max(measured, key=lambda row: row["fps"])["setup"] if measured else None


ENGINES = {"pytorch": "PyTorch", "onnx": "ONNX"}


def _label(row: dict) -> str:
    part = "Full pipeline" if row["setup"] == "full-pipeline" else "Detection"
    detector = row.get("detector", row["setup"])
    if detector not in SETUPS:  # the full pipeline had no working setup to run on
        return part
    engine, device = SETUPS[detector]
    return f"{part}, {ENGINES[engine]} on {device.upper()}"


def to_markdown(rows: list[dict]) -> str:
    """The table for the README. A skipped row gives its reason and no numbers."""
    lines = ["| Setup | Ran on | FPS | p50 ms | p95 ms |", "|---|---|---|---|---|"]
    for row in rows:
        if row["status"] == "ok":
            numbers = " | ".join(f"{row[key]:.1f}" for key in ("fps", "p50_ms", "p95_ms"))
            lines.append(f"| {_label(row)} | {row['device']} | {numbers} |")
        else:
            reason = " ".join(row["reason"].replace("|", "/").split())
            lines.append(f"| {_label(row)} | skipped: {reason} | | | |")
    return "\n".join(lines)


def differences(rows: list[dict]) -> list[str]:
    """Anything that makes the detection rows not like for like, in words. Empty when they match."""
    measured = [row for row in rows if row["status"] == "ok"]
    found = []
    for key in ("input_shape", "precision", "conf", "cpu_threads"):
        known = [row for row in measured if row.get(key) is not None]  # GPU rows have no cpu_threads
        if any(row[key] != known[0][key] for row in known):
            found.append(f"{key} differs: " + ", ".join(f"{row['setup']} {row[key]}" for row in known))
    return found


def without_paths(text: str) -> str:
    """Shorten full paths to the file name, because results are published and folders are private."""
    text = re.sub(r"[A-Za-z]:[\\/](?:[^\\/:*?\"<>|\n]+[\\/])*", "", text)
    return re.sub(r"(?<![\w.])/(?:[^/\s\"']+/)+", "", text)
