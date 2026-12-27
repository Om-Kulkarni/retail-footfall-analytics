"""Which people get a marker in the annotated video, and where their labels go.

Only for display: nothing here changes the counts. Needs no video or image packages.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from .analytics import Position, Tracks

GAP = 6            # space between a label and its marker, and between labels, in pixels
SETTLE = 20        # frames a better place must stay free before a label moves back to it


class Box(NamedTuple):
    x1: float
    y1: float
    x2: float
    y2: float


Frame = dict[int, Box]   # track ID -> box


def markers_by_frame(tracks: Tracks, clip: dict, settings: dict) -> list[Frame]:
    """The box to draw round each person in each frame, in pixels of the clip.

    A box that fits entirely inside one of the no-marker areas is left out: that is someone sitting
    there. Someone in front reaches below the area, and someone behind reaches above it. Most of the
    boxes within steady_s decide, so a marker does not flicker.
    """
    width, height, fps = clip["width"], clip["height"], clip["fps"]
    areas = [Box(a[0] * width, a[1] * height, b[0] * width, b[1] * height)
             for a, b in settings["no_marker_areas"].values()]
    steady, smooth = (round(settings[key] * fps / 2) for key in ("steady_s", "smooth_s"))
    frames: list[Frame] = [{} for _ in range(clip["frames"])]
    for track_id, positions in tracks.items():
        for run in _runs(positions, settings["fill_gap_s"] * fps):
            if len(run) < settings["min_marker_s"] * fps:
                continue
            hidden = [any(_inside(box, area) for area in areas) for _, box in run]
            for i, (frame, _) in enumerate(run):
                nearby = hidden[max(0, i - steady):i + steady + 1]
                if 2 * sum(nearby) <= len(nearby):
                    frames[frame][track_id] = _middle(run, i, smooth)
    return frames


def _runs(positions: list[Position], longest_gap: float) -> list[list[tuple[int, Box]]]:
    """A track split wherever it is lost for longer than that. Shorter gaps are filled evenly."""
    runs = [[(positions[0].frame, Box(*positions[0][1:]))]]
    for before, after in zip(positions, positions[1:]):
        steps = after.frame - before.frame
        if steps - 1 > longest_gap:
            runs.append([])
        else:
            for step in range(1, steps):
                runs[-1].append((before.frame + step, Box(*(
                    a + (b - a) * step / steps for a, b in zip(before[1:], after[1:])))))
        runs[-1].append((after.frame, Box(*after[1:])))
    return runs


def _middle(run: list[tuple[int, Box]], i: int, reach: int) -> Box:
    """The average of the boxes up to `reach` either side of i. Always as many before as after, so it does
    not lag behind someone walking."""
    reach = min(reach, i, len(run) - 1 - i)
    boxes = [box for _, box in run[i - reach:i + reach + 1]]
    return Box(*(sum(corner) / len(boxes) for corner in zip(*boxes)))


def _inside(box: Box, area: Box) -> bool:
    return box.x1 >= area.x1 and box.y1 >= area.y1 and box.x2 <= area.x2 and box.y2 <= area.y2


def place_labels(frames: list[Frame], size: Callable[[int, int], tuple[float, float]],
                 picture: Box, taken: list[Box]) -> list[Frame]:
    """Where each marker's label goes in every frame, clear of other labels and of `taken` places.

    `size(frame, track_id)` gives a label's width and height. A label goes above its marker if it
    can. Once moved aside, it stays there until its better place has been free for a while.
    """
    placed: list[Frame] = []
    last: dict[int, int] = {}      # track ID -> the place its label had
    waiting: dict[int, int] = {}   # track ID -> how many frames a better place has been free
    for number, boxes in enumerate(frames):
        labels: Frame = {}
        # Labels already on screen keep their turn, so two people cannot keep swapping places.
        for track_id in sorted(boxes, key=lambda i: (i not in last, i)):
            places = _places(boxes[track_id], *size(number, track_id), picture)
            others = [*taken, *labels.values()]
            free = [p for p, place in enumerate(places) if not any(_touch(place, other) for other in others)]
            chosen = free[0] if free else 0
            before = last.get(track_id)
            waiting[track_id] = waiting.get(track_id, 0) + 1 if before in free and chosen < before else 0
            if before in free and waiting[track_id] <= SETTLE:
                chosen = before
            labels[track_id] = places[chosen]
            last[track_id] = chosen
        last = {track_id: place for track_id, place in last.items() if track_id in boxes}
        waiting = {track_id: count for track_id, count in waiting.items() if track_id in boxes}
        placed.append(labels)
    return placed


def _places(box: Box, width: float, height: float, picture: Box) -> list[Box]:
    """Places for a label, best first: above the marker, then inside its top, then higher up."""
    middle = (box.x1 + box.x2) / 2 - width / 2
    step = height + GAP
    above = box.y1 - GAP - height
    spots = [(x, above) for x in (middle, box.x1, box.x2 - width, box.x1 - width / 2, box.x2 - width / 2)]
    spots += [(x, above - n * step) for n in (1, 2) for x in (middle, box.x1, box.x2 - width)]
    spots += [(middle, box.y1 + GAP + n * step) for n in range(4)]
    return [Box(x, y, x + width, y + height) for x, y in (
        (min(max(x, picture.x1 + GAP), picture.x2 - GAP - width),
         min(max(y, picture.y1 + GAP), picture.y2 - GAP - height)) for x, y in spots)]


def _touch(a: Box, b: Box) -> bool:
    return a.x1 < b.x2 + GAP / 2 and b.x1 < a.x2 + GAP / 2 and a.y1 < b.y2 + GAP / 2 and b.y1 < a.y2 + GAP / 2
