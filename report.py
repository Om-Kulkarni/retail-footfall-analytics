"""Write the report for a tracks file: entries and exits at each door, and counter visits.

    python report.py                                  the published tracks
    python report.py --tracks outputs/tracks.csv      your own run of track.py

The report is saved as report.json beside the tracks file.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from footfall.config import load_config
from footfall.io import write_json
from footfall.report import build_report


def run(config_path: str, tracks_path: str | None = None) -> Path:
    cfg = load_config(config_path)
    if tracks_path:
        cfg["tracks"] = tracks_path
    tracks = Path(cfg["tracks"])
    for needed in (tracks, tracks.with_suffix(".meta.json")):
        if not needed.exists():
            raise SystemExit(f"Cannot find {needed}. Run track.py to make a tracks file, then pass it with --tracks.")
    out = tracks.with_name("report.json")
    write_json(build_report(cfg), out)
    print(f"Report saved to {out}")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    parser.add_argument("--tracks", help="tracks file to use instead of the published one")
    args = parser.parse_args()
    run(args.config, args.tracks)
