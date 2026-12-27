"""Works out what the dashboard shows. Needs no Streamlit, image or number packages.

Positions along the minute are fractions: 0 is its start and 1 its end.
"""
from __future__ import annotations

import math
from pathlib import Path

from .analytics import Tracks
from .geometry import point_in_polygon

TICK_STEPS_S = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600]
MOST_TICKS = 7
LABEL_ROOM = 0.38   # share of the minute's width that a bar's label can need on a phone


def clock(seconds: float, tenths: bool = False) -> str:
    """Minutes and seconds, such as 0:05 or 0:05.2."""
    if tenths:
        minutes, rest = divmod(round(seconds * 10), 600)
        return f"{minutes}:{rest / 10:04.1f}"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes}:{rest:02d}"


def main_numbers(report: dict) -> list[dict]:
    """The four numbers at the top, each with a label and an optional note."""
    visits = report["counter_visits"]
    full = sum(not v["cut_off"] for v in report["visits"])
    if report["average_visit_s"] is not None:
        average = f"{_whole(report['average_visit_s'])} s"
        note = f"from {full} full visit{'' if full == 1 else 's'}"
        if full < visits:
            note += "; cut-off visits left out"
    else:
        average, note = "No average", "every visit was cut off" if visits else "there were no counter visits"
    return [
        {"value": str(report["entries"]), "label": "came in", "note": None},
        {"value": str(report["exits"]), "label": "went out", "note": None},
        {"value": str(visits), "label": "counter visit" if visits == 1 else "counter visits", "note": None},
        {"value": average, "label": "average time at the counter", "note": note},
    ]


def visit_rows(report: dict) -> list[dict]:
    """One bar per counter visit."""
    rows = []
    for number, visit in enumerate(report["visits"], 1):
        start, end = visit["start_s"] / report["duration_s"], visit["end_s"] / report["duration_s"]
        if end <= 1 - LABEL_ROOM:
            side = "after"
        elif start >= LABEL_ROOM:
            side = "before"
        else:
            side = "inside"
        # Rounding a cut-off visit up would claim more than was seen.
        label = f"at least {math.floor(visit['length_s'])} s" if visit["cut_off"] else f"{_whole(visit['length_s'])} s"
        rows.append({"name": f"Visit {number}", "left": round(start, 4), "width": round(end - start, 4),
                     "label": label, "label_side": side, "cut_off": visit["cut_off"],
                     "detail": f"Visit {number}: {clock(visit['start_s'], True)} to {clock(visit['end_s'], True)}, {label}"})
    return rows


def door_rows(report: dict) -> list[dict]:
    """One row per door, with a mark for each entry and exit."""
    return [{
        "name": door_name(door).capitalize(),
        "total": f"{totals['entries']} in, {totals['exits']} out",
        "marks": [{"direction": e["direction"], "at": round(e["time_s"] / report["duration_s"], 4),
                   "detail": f"{e['direction'].capitalize()} at {door_name(door)}, {clock(e['time_s'], True)}"}
                  for e in report["events"] if e["door"] == door],
    } for door, totals in report["doors"].items()]


def time_ticks(duration_s: float) -> list[tuple[float, str]]:
    """Where to mark the time axis, and what to write there."""
    step = next((s for s in TICK_STEPS_S if duration_s / s < MOST_TICKS), TICK_STEPS_S[-1])
    return [(s / duration_s, clock(s)) for s in range(0, math.floor(duration_s) + 1, step)]


def door_name(door: str) -> str:
    return door.replace("_", " ")


def _whole(seconds: float) -> int:
    return math.floor(seconds + 0.5)


# Heatmap

def floor_time(tracks: Tracks, clip: dict, settings: dict) -> list[list[float]]:
    """Seconds that tracked people's foot points spent in each square of the picture, smoothed.

    Only the open floor counts: foot points off it are dropped, and smoothing does not spill off it.
    The square size and the smoothing distance are fractions of the picture's width.
    """
    shape = clip["height"] / clip["width"]             # distances below are all in picture widths
    cell = settings["cell"]
    columns, rows = round(1 / cell), max(1, round(shape / cell))
    floor = [(x, y) for x, y in settings["floor"]]
    left_out = [[(x, y) for x, y in points] for points in settings["leave_out"].values()]

    def on_floor(x: float, y: float) -> bool:
        return point_in_polygon((x, y), floor) and not any(point_in_polygon((x, y), p) for p in left_out)

    grid = [[0.0] * columns for _ in range(rows)]
    for boxes in tracks.values():
        for box in boxes:
            x, y = box.foot[0] / clip["width"], box.foot[1] / clip["height"]
            if on_floor(x, y):
                grid[min(rows - 1, int(y * rows))][min(columns - 1, int(x * columns))] += 1 / clip["fps"]

    if settings["smooth"] > 0:
        grid = _smooth(grid, settings["smooth"] / cell)
        for r, row in enumerate(grid):
            for c in range(columns):
                if row[c] and not on_floor((c + 0.5) / columns, (r + 0.5) / rows):
                    row[c] = 0.0
    return grid


def _smooth(grid: list[list[float]], distance: float) -> list[list[float]]:
    """Gaussian smoothing, along the rows and then down the columns."""
    reach = math.ceil(3 * distance)
    weights = [math.exp(-0.5 * (i / distance) ** 2) for i in range(-reach, reach + 1)]
    total = sum(weights)
    for _ in range(2):
        smoothed = []
        for line in grid:
            padded = [0.0] * reach + line + [0.0] * reach
            smoothed.append([sum(w * padded[i + j] for j, w in enumerate(weights)) / total for i in range(len(line))])
        grid = [list(column) for column in zip(*smoothed)]   # turn it, so the second pass does the columns
    return grid


# Hand-count comparison

def compare_command(report_path: Path) -> str:
    """The command that compares this report, and saves the result where the dashboard looks for it."""
    report = report_path.as_posix()
    if report == "results/report.json":      # what compare.py reads by default
        return "python compare.py"
    return f'python compare.py --report "{report}"' if " " in report else f"python compare.py --report {report}"


def comparison_rows(comparison: dict) -> list[tuple]:
    """By hand, tool, matched, missed and false for each kind of event."""
    names = {"entries": "Entries", "exits": "Exits", "counter_visits": "Counter visits"}
    return [(name, *(comparison[kind][c] for c in ("hand", "tool", "matched", "missed", "false")))
            for kind, name in names.items()]


def unmatched(comparison: dict) -> dict[str, list[str]]:
    """Every missed and false event in words, with its time in the minute."""
    def describe(event: dict) -> str:
        time = clock(event["start_s"], tenths=True)
        if event["type"] == "counter_visit":
            return f"counter visit from {time}"
        return f"{event['type']} at {door_name(event['door'])}, {time}"
    return {kind: [describe(e) for e in comparison[kind]] for kind in ("missed", "false")}
