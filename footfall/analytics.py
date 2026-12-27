"""KPI logic: line crossings and zone dwell time, computed from tracked foot points.

Everything here works on plain Python data so it can be unit tested without video,
a GPU or a model. Tracks are dicts of track_id -> list of (frame, x, y) sorted by frame,
where (x, y) is the bottom centre of the person's box (their feet).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean, median

from .geometry import Point, crossing_direction, point_in_polygon, segments_cross

Tracks = dict[int, list[tuple[int, float, float]]]


@dataclass
class CrossingResult:
    in_count: int = 0
    out_count: int = 0
    events: list[tuple[int, int, str]] = field(default_factory=list)  # (frame, track_id, direction)


@dataclass
class Visit:
    track_id: int
    zone: str
    enter_frame: int
    exit_frame: int
    seconds: float


def count_line_crossings(
    tracks: Tracks,
    a: Point,
    b: Point,
    cooldown_frames: int = 15,
    max_step_gap: int = 30,
) -> CrossingResult:
    """Count tracks that cross the segment a-b.

    cooldown_frames ignores a second crossing by the same track soon after the first, which
    stops jittery boxes on the line from counting one person many times.
    max_step_gap skips steps where the track vanished for a while, since a long jump is
    usually an ID switch and not real movement.
    """
    result = CrossingResult()
    events: list[tuple[int, int, str]] = []
    for track_id, pts in tracks.items():
        last_cross_frame: int | None = None
        for (f1, x1, y1), (f2, x2, y2) in zip(pts, pts[1:]):
            if f2 - f1 > max_step_gap:
                continue
            if not segments_cross((x1, y1), (x2, y2), a, b):
                continue
            if last_cross_frame is not None and f2 - last_cross_frame < cooldown_frames:
                continue
            direction = crossing_direction(a, b, (x1, y1), (x2, y2))
            events.append((f2, track_id, direction))
            last_cross_frame = f2
    events.sort()
    result.events = events
    result.in_count = sum(1 for e in events if e[2] == "in")
    result.out_count = sum(1 for e in events if e[2] == "out")
    return result


def zone_dwell(
    tracks: Tracks,
    polygon: list[Point],
    zone: str,
    fps: float,
    min_dwell_s: float = 1.0,
    max_gap_frames: int = 10,
) -> list[Visit]:
    """Visits of each track inside a polygon, merged across short tracker dropouts."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    visits: list[Visit] = []
    for track_id, pts in tracks.items():
        start: int | None = None
        last_inside: int | None = None

        def close() -> None:
            nonlocal start, last_inside
            if start is not None and last_inside is not None:
                seconds = (last_inside - start + 1) / fps
                if seconds >= min_dwell_s:
                    visits.append(Visit(track_id, zone, start, last_inside, seconds))
            start = None
            last_inside = None

        for frame, x, y in pts:
            if last_inside is not None and frame - last_inside > max_gap_frames:
                close()
            if point_in_polygon((x, y), polygon):
                if start is None:
                    start = frame
                last_inside = frame
        close()
    visits.sort(key=lambda v: (v.enter_frame, v.track_id))
    return visits


def summarize_visits(visits: list[Visit]) -> dict:
    """Headline numbers for one zone."""
    if not visits:
        return {"visits": 0, "unique_visitors": 0, "mean_s": 0.0, "median_s": 0.0, "max_s": 0.0}
    secs = [v.seconds for v in visits]
    return {
        "visits": len(visits),
        "unique_visitors": len({v.track_id for v in visits}),
        "mean_s": round(mean(secs), 2),
        "median_s": round(median(secs), 2),
        "max_s": round(max(secs), 2),
    }


def unique_people(tracks: Tracks, min_frames: int = 15) -> int:
    """Tracks that lasted long enough to be a real person and not a flicker.

    This is a track count, not an identity count. One person who leaves the frame and comes
    back gets a new ID, so treat it as an upper bound. The README says so as well.
    """
    return sum(1 for pts in tracks.values() if len(pts) >= min_frames)
