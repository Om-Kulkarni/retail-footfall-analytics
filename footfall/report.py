"""Turn a tracks file and settings into a report.

The report is the only source of numbers for the video, dashboard, comparison and README.
Its shape:

    video, frames, duration_s
    tracks      number of tracks; one person can produce several
    entries     total at all doors
    exits       total at all doors
    doors       {door name: {"entries": n, "exits": n}}, in settings order, zeros included
    events      every entry and exit in time order, each
                {"door": name, "direction": "entry" or "exit", "time_s": s, "track_id": id}
    counter     summary of counter visits

Times are seconds from the start of the tracked part of the clip (frame 0).
"""
from __future__ import annotations

from .analytics import door_events, summarize_visits, zone_dwell
from .config import to_pixels
from .io import read_meta, read_tracks


def build_report(cfg: dict) -> dict:
    tracks = read_tracks(cfg["tracks_out"])
    meta = read_meta(cfg["tracks_out"])
    w, h, fps = meta["width"], meta["height"], meta["fps"]

    events = []
    for door, line in cfg["doors"].items():
        a, b = to_pixels([line["a"], line["b"]], w, h)
        events += door_events(
            tracks, door, a, b, fps,
            buffer_box_heights=cfg["crossing"]["buffer_box_heights"],
            max_gap_s=cfg["crossing"]["max_gap_s"],
            min_height_to_width=cfg["crossing"]["min_height_to_width"],
        )
    events.sort(key=lambda e: (e.time_s, e.track_id))

    visits = zone_dwell(
        tracks, to_pixels(cfg["counter_zone"], w, h), "counter", fps,
        min_dwell_s=cfg["visit"]["min_s"],
        max_gap_frames=round(cfg["visit"]["max_absence_s"] * fps),
    )

    def count(direction: str, door: str | None = None) -> int:
        return sum(e.direction == direction and door in (None, e.door) for e in events)

    return {
        "video": meta["video"],
        "frames": meta["frames"],
        "duration_s": round(meta["frames"] / fps, 1),
        "tracks": len(tracks),
        "entries": count("entry"),
        "exits": count("exit"),
        "doors": {door: {"entries": count("entry", door), "exits": count("exit", door)} for door in cfg["doors"]},
        "events": [{"door": e.door, "direction": e.direction, "time_s": round(e.time_s, 2),
                    "track_id": e.track_id} for e in events],
        "counter": summarize_visits(visits),
    }
