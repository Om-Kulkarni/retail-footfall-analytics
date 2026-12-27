"""Counting rules: entries and exits at a door line, and visits to a zone.

Everything here works on plain Python data, so it needs no video, GPU or model.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import dist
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
    """One track's stay in the counter zone. Times are in seconds from frame 0."""
    track_id: int
    start_s: float    # first and last time the track was seen in the zone
    end_s: float
    length_s: float   # from start to end, including brief absences
    cut_off_start: bool   # already under way when the clip starts
    cut_off_end: bool     # still under way when the clip ends

    @property
    def cut_off(self) -> bool:
        """The real length is only known to be at least length_s."""
        return self.cut_off_start or self.cut_off_end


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


def zone_visits(
    tracks: Tracks,
    zone: list[Point],
    fps: float,
    min_s: float,
    max_absence_s: float,
    clip_edge_s: float,
    last_frame: int,
) -> list[Visit]:
    """Stays of at least min_s in the zone, in time order.

    Being outside the zone or not tracked for up to max_absence_s stays in the same visit.

    A visit is cut off when the track was in the zone within clip_edge_s of the clip's first or
    last frame and was not seen outside the zone between that end of the clip and the visit. Being
    lost in between does not matter, however long it lasts. Only the time from the first to the
    last sighting in the zone counts towards its length.
    """
    visits: list[Visit] = []
    for track_id, positions in tracks.items():
        inside = [p.frame for p in positions if point_in_polygon(p.foot, zone)]
        stays: list[list[int]] = []   # first and last frame in the zone
        for frame in inside:
            if stays and (frame - stays[-1][1]) / fps <= max_absence_s:
                stays[-1][1] = frame
            else:
                stays.append([frame, frame])
        outside = [p.frame for p in positions if not point_in_polygon(p.foot, zone)]
        for first, last in stays:
            length_s = (last - first) / fps
            if length_s < min_s:
                continue
            visits.append(Visit(
                track_id, first / fps, last / fps, length_s,
                cut_off_start=inside[0] / fps <= clip_edge_s and not any(f < first for f in outside),
                cut_off_end=(last_frame - inside[-1]) / fps <= clip_edge_s and not any(f > last for f in outside),
            ))
    return sorted(visits, key=lambda v: (v.start_s, v.track_id))
