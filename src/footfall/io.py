"""Reading and writing the tracks file. Plain CSV so the output is easy to inspect."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .analytics import Tracks

FIELDS = ["frame", "track_id", "x1", "y1", "x2", "y2", "conf"]


def write_tracks(rows: list[dict], path: str | Path, meta: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    path.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2))


def read_meta(path: str | Path) -> dict:
    return json.loads(Path(path).with_suffix(".meta.json").read_text())


def read_tracks(path: str | Path) -> Tracks:
    """Foot points per track: bottom centre of each box, sorted by frame."""
    tracks: Tracks = {}
    with Path(path).open(newline="") as fh:
        for row in csv.DictReader(fh):
            tid = int(row["track_id"])
            x = (float(row["x1"]) + float(row["x2"])) / 2
            y = float(row["y2"])
            tracks.setdefault(tid, []).append((int(row["frame"]), x, y))
    for pts in tracks.values():
        pts.sort()
    return tracks
