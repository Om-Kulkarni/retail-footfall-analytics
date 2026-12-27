"""Works out which parts of each frame to blur, from the tracks. Needs no video or image packages."""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from .analytics import Position, Tracks


class Area(NamedTuple):
    """A rectangle, in pixels. It may reach past the edge of the frame."""
    x1: float
    y1: float
    x2: float
    y2: float


def areas_to_blur(tracks: Tracks, clip: dict, settings: dict) -> list[list[Area]]:
    """The head areas to blur in each frame of the clip."""
    return _over_time(tracks, clip, settings, _head)


def areas_with_people(tracks: Tracks, clip: dict, settings: dict) -> list[list[Area]]:
    """The areas taken up by whole people in each frame, to leave them out of the room picture."""
    return _over_time(tracks, clip, settings, _whole)


def _over_time(tracks: Tracks, clip: dict, settings: dict,
               part: Callable[[Position, dict, dict], Area]) -> list[list[Area]]:
    """The chosen part of every tracked person in each frame, with gaps and both ends covered."""
    frames: list[list[Area]] = [[] for _ in range(clip["frames"])]
    steady = round(settings["steady_s"] * clip["fps"])
    extend = round(settings["extend_s"] * clip["fps"])
    for boxes in tracks.values():
        parts = {box.frame: part(box, clip, settings) for box in _without_gaps(boxes)}
        first, last = min(parts), max(parts)
        for frame in range(max(0, first - extend), min(clip["frames"], last + extend + 1)):
            if frame < first:
                area = _moved_on(parts, first, frame, extend)
            elif frame > last:
                area = _moved_on(parts, last, frame, -extend)
            else:
                nearby = range(max(first, frame - steady), min(last, frame + steady) + 1)
                area = _around([parts[f] for f in nearby])
            frames[frame].append(area)
    return frames


def _moved_on(parts: dict[int, Area], end: int, frame: int, inwards: int) -> Area:
    """Cover outside a track: from where it was at that end to where it would be by now,
    so it holds whether the person kept walking or stood still. `inwards` leads back into the track."""
    here = parts[end]
    inner = min(max(end + inwards, min(parts)), max(parts))   # judge the speed over a few frames
    if inner == end:
        return here
    pace = (frame - end) / (inner - end)
    dx = (parts[inner].x1 + parts[inner].x2 - here.x1 - here.x2) / 2 * pace
    dy = (parts[inner].y1 - here.y1) * pace
    return _around([here, Area(here.x1 + dx, here.y1 + dy, here.x2 + dx, here.y2 + dy)])


def _around(areas: list[Area]) -> Area:
    """The smallest area that contains all of these."""
    return Area(min(a.x1 for a in areas), min(a.y1 for a in areas),
                max(a.x2 for a in areas), max(a.y2 for a in areas))


def _head(box: Position, clip: dict, settings: dict) -> Area:
    """The top of a box, across its whole width: someone leaning has their head at one side."""
    cut_off = box.y2 >= 0.99 * clip["height"]   # the legs are missing, so the head fills more of the box
    heights = settings["cut_off_box_heights" if cut_off else "head_box_heights"]
    depth = max(heights * box.height, settings["head_box_widths"] * box.width)
    margin = settings["margin"] * box.width
    return Area(box.x1 - margin, box.y1 - margin, box.x2 + margin, box.y1 + min(depth, box.height))


def _whole(box: Position, clip: dict, settings: dict) -> Area:
    margin = settings["margin"] * box.width
    return Area(box.x1 - margin, box.y1 - margin, box.x2 + margin, box.y2 + margin)


def _without_gaps(boxes: list[Position]) -> list[Position]:
    """The same track with a box in every frame, moving evenly across each gap."""
    filled = boxes[:1]
    for before, after in zip(boxes, boxes[1:]):
        gap = after.frame - before.frame
        for step in range(1, gap):
            corners = (a + (b - a) * step / gap for a, b in zip(before[1:], after[1:]))
            filled.append(Position(before.frame + step, *corners))
        filled.append(after)
    return filled
