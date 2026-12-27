"""Counting rules: entries and exits at a door line, and visits to a zone.

Everything here works on plain Python data, so it needs no video, GPU or model.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import dist
from statistics import mean, median
from typing import NamedTuple

from .geometry import Point, crossing_direction, point_in_polygon, segments_cross, side


class Position(NamedTuple):
    """One person's box in one frame, in pixels."""
    frame: int
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def foot(self) -> Point:
        """Bottom centre of the box."""
        return (self.x1 + self.x2) / 2, self.y2

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def width(self) -> float:
        return self.x2 - self.x1


Tracks = dict[int, list[Position]]   # track ID -> positions sorted by frame


@dataclass
class Event:
    """One entry or exit."""
    door: str
    direction: str   # "entry" or "exit"
    time_s: float    # when the track crossed the line, in seconds from frame 0
    track_id: int


@dataclass
class Visit:
    track_id: int
    zone: str
    enter_frame: int
    exit_frame: int
    seconds: float


def door_events(
    tracks: Tracks,
    door: str,
    a: Point,
    b: Point,
    fps: float,
    buffer_box_heights: float,
    max_gap_s: float,
    min_height_to_width: float,
) -> list[Event]:
    """Entries and exits through the door line a-b.

    A track must be clear of the buffer on one side, cross the line between its ends, then be
    clear on the other side. A track lost for longer than max_gap_s starts afresh.

    Boxes less than min_height_to_width times as tall as they are wide are skipped, because
    the feet are hidden. That makes them part of the gap, just like a loss.
    """
    events: list[Event] = []
    for track_id, positions in tracks.items():
        clear_side = 0     # side of the line the track was last clear on: 1, -1, or 0 for not known
        crossings: list[tuple[str, float]] = []   # direction and time of each crossing since then
        previous = None
        for position in positions:
            if position.height < min_height_to_width * position.width:
                continue
            if previous and (position.frame - previous.frame) / fps > max_gap_s:
                clear_side, crossings, previous = 0, [], None
            if previous and segments_cross(previous.foot, position.foot, a, b):
                crossings.append((crossing_direction(a, b, previous.foot, position.foot),
                                  _crossing_time(a, b, previous, position, fps)))
            previous = position

            distance = side(a, b, position.foot) / dist(a, b)
            if abs(distance) <= buffer_box_heights * position.height:
                continue
            new_side = 1 if distance > 0 else -1
            if clear_side == -new_side:
                direction = "entry" if new_side == 1 else "exit"
                times = [time for way, time in crossings if way == direction]
                # Crossings back and forth cancel out. One must be left over: a track that
                # went round the end of the line has none.
                if 2 * len(times) > len(crossings):
                    events.append(Event(door, direction, times[-1], track_id))
            clear_side = new_side
            crossings = []
    return events


def _crossing_time(a: Point, b: Point, before: Position, after: Position, fps: float) -> float:
    """When the straight path between two positions on opposite sides meets the line."""
    d1, d2 = side(a, b, before.foot), side(a, b, after.foot)
    return (before.frame + d1 / (d1 - d2) * (after.frame - before.frame)) / fps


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

        for position in pts:
            frame = position.frame
            if last_inside is not None and frame - last_inside > max_gap_frames:
                close()
            if point_in_polygon(position.foot, polygon):
                if start is None:
                    start = frame
                last_inside = frame
        close()
    visits.sort(key=lambda v: (v.enter_frame, v.track_id))
    return visits


def summarize_visits(visits: list[Visit]) -> dict:
    """Headline numbers for one zone."""
    if not visits:
        return {"visits": 0, "mean_s": 0.0, "median_s": 0.0, "max_s": 0.0}
    secs = [v.seconds for v in visits]
    return {
        "visits": len(visits),
        "mean_s": round(mean(secs), 2),
        "median_s": round(median(secs), 2),
        "max_s": round(max(secs), 2),
    }
