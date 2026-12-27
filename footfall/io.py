"""Reading and writing the tracks file. Plain CSV so the output is easy to inspect.

Files are written with "\n" line endings everywhere, so their fingerprints do not depend on the
operating system.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .analytics import Position, Tracks

FIELDS = ["frame", "track_id", "x1", "y1", "x2", "y2", "conf"]


def write_tracks(rows: list[dict], path: str | Path, meta: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    write_json(meta, path.with_suffix(".meta.json"))


def write_json(data: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def read_json(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_meta(path: str | Path) -> dict:
    return read_json(Path(path).with_suffix(".meta.json"))


def read_tracks(path: str | Path) -> Tracks:
    """Every track's boxes, sorted by frame."""
    tracks: Tracks = {}
    with Path(path).open(newline="") as fh:
        for row in csv.DictReader(fh):
            tid = int(row["track_id"])
            box = (float(row[corner]) for corner in ("x1", "y1", "x2", "y2"))
            tracks.setdefault(tid, []).append(Position(int(row["frame"]), *box))
    for pts in tracks.values():
        pts.sort()
    return tracks
