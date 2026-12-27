"""Turn a tracks file into KPIs: in/out counts, unique people and dwell time per zone.

    python -m footfall.report --config configs/demo.yaml
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .analytics import count_line_crossings, summarize_visits, unique_people, zone_dwell
from .config import load_config, to_pixels
from .io import read_meta, read_tracks


def build_report(cfg: dict) -> dict:
    tracks = read_tracks(cfg["tracks_out"])
    meta = read_meta(cfg["tracks_out"])
    w, h, fps = meta["width"], meta["height"], meta["fps"]

    a, b = to_pixels([cfg["line"]["a"], cfg["line"]["b"]], w, h)
    crossings = count_line_crossings(tracks, a, b, cooldown_frames=cfg["line"]["cooldown_frames"])

    zones = {}
    for name, zone in cfg["zones"].items():
        polygon = to_pixels(zone["polygon"], w, h)
        visits = zone_dwell(
            tracks, polygon, name, fps,
            min_dwell_s=cfg["dwell"]["min_dwell_s"],
            max_gap_frames=cfg["dwell"]["max_gap_frames"],
        )
        zones[name] = summarize_visits(visits)

    return {
        "video": meta["video"],
        "frames": meta["frames"],
        "duration_s": round(meta["frames"] / fps, 1),
        "tracks": len(tracks),
        "unique_people_upper_bound": unique_people(tracks),
        "line": {"in": crossings.in_count, "out": crossings.out_count},
        "zones": zones,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/demo.yaml")
    args = parser.parse_args()
    cfg = load_config(args.config)
    report = build_report(cfg)
    out = Path(cfg["tracks_out"]).with_name("report.json")
    out.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
