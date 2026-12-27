"""Turn a tracks file and settings into a report."""
from __future__ import annotations

from .analytics import count_line_crossings, summarize_visits, unique_people, zone_dwell
from .config import to_pixels
from .io import read_meta, read_tracks


def build_report(cfg: dict) -> dict:
    tracks = read_tracks(cfg["tracks_out"])
    meta = read_meta(cfg["tracks_out"])
    w, h, fps = meta["width"], meta["height"], meta["fps"]

    doors = {}
    for name, line in cfg["doors"].items():
        a, b = to_pixels([line["a"], line["b"]], w, h)
        crossings = count_line_crossings(
            tracks, a, b, max_step_gap=round(cfg["crossing"]["max_gap_s"] * fps)
        )
        doors[name] = {"in": crossings.in_count, "out": crossings.out_count}

    visits = zone_dwell(
        tracks, to_pixels(cfg["counter_zone"], w, h), "counter", fps,
        min_dwell_s=cfg["visit"]["min_s"],
        max_gap_frames=round(cfg["visit"]["max_absence_s"] * fps),
    )

    return {
        "video": meta["video"],
        "frames": meta["frames"],
        "duration_s": round(meta["frames"] / fps, 1),
        "tracks": len(tracks),
        "unique_people_upper_bound": unique_people(tracks),
        "doors": doors,
        "counter": summarize_visits(visits),
    }
