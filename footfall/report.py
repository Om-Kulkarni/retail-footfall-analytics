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
    counter_visits   number of counter visits, cut-off visits included
    average_visit_s  average length, leaving out cut-off visits; null when that leaves none
    visits      every counter visit in order of start, each
                {"start_s": s, "end_s": s, "length_s": s, "cut_off": bool,
                 "cut_off_start": bool, "cut_off_end": bool, "track_id": id}
                start_s and end_s are when the track was first and last seen in the zone. A cut-off
                visit was under way at the clip's start, its end or both: show it as "at least
                length_s".

Times are seconds from the start of the tracked part of the clip (frame 0).
"""
from __future__ import annotations

from statistics import mean

from .analytics import door_events, zone_visits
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

    visits = zone_visits(
        tracks, to_pixels(cfg["counter_zone"], w, h), fps,
        min_s=cfg["visit"]["min_s"],
        max_absence_s=cfg["visit"]["max_absence_s"],
        clip_edge_s=cfg["visit"]["clip_edge_s"],
        last_frame=meta["frames"] - 1,
    )
    full_lengths = [v.length_s for v in visits if not v.cut_off]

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
        "counter_visits": len(visits),
        "average_visit_s": round(mean(full_lengths), 2) if full_lengths else None,
        "visits": [{"start_s": round(v.start_s, 2), "end_s": round(v.end_s, 2),
                    "length_s": round(v.length_s, 2), "cut_off": v.cut_off,
                    "cut_off_start": v.cut_off_start, "cut_off_end": v.cut_off_end,
                    "track_id": v.track_id} for v in visits],
    }
