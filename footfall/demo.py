"""Plans the demo video and the GIF: what every output frame shows. Needs no video or image packages.

`storyboard` gives one Shot per output frame, at the clip's own frame rate. Five parts:

    title        5 s
    original     5 s    the blurred clip from its start, at real speed
    annotated   35-45 s the whole minute, sped up, but slowed and paused at one entry and one visit
    dashboard   10 s    a scroll down the page with three stops
    hand count  10 s    the comparison and the limits

The two moments are chosen from the report:

- The entry at the door whose line is longest in the picture, because it is the easiest to see. If
  there are several, the earliest. The pause is on the frame where the count goes up.
- The longest full counter visit, paused on the last frame with its timer. If every visit is cut off,
  the longest one that was seen to end, or else the longest, paused when it has lasted long enough to count.

A report without an entry or a visit simply has no such pause. The rest of the minute plays at the
lowest listed speed that keeps the part within 45 s.
"""
from __future__ import annotations

from itertools import chain, count
from math import ceil, floor
from typing import NamedTuple

from .dashboard import door_name
from .panel import ROUNDING_S

TITLE_S, ORIGINAL_S, LONGEST_ANNOTATED_S = 5, 5, 45
SLOW = 0.5
SLOW_REACH_S = 1.0       # slowed this long before and after a moment
PAUSE_S = 2.5
WORDS_PER_S, SETTLE_S = 3, 0.3   # reading speed, and time to notice that a caption has changed
MOVE_S = 0.8             # time to scroll from one stop to the next

ORIGINAL_CAPTION = "One ordinary café camera. Faces are blurred."
# Caption and seconds on screen
DASHBOARD = [("The dashboard puts the main numbers first.", 2.7),
             ("Where people spent time, and which doors they used.", 3.2),
             ("One person counted the same minute by hand, before seeing these results.", 4.1)]
HAND_COUNT = [("Missed: only by hand. False: only by the tool.", 3.6),
              ("One minute, chosen because it tracks well.", 3.0),
              ("One person counted. Too few events for a percentage.", 3.4)]

GIF_BEFORE_S, GIF_AFTER_S = 2.5, 2.0
GIF_FPS = 10


class Shot(NamedTuple):
    """One output frame."""
    part: str
    source: int      # frame of the minute, or the frame's place in the part when it shows no footage
    speed: float     # 1 is real speed, 0 is paused
    caption: str


class Moment(NamedTuple):
    frame: int
    caption: str


def storyboard(report: dict, cfg: dict, clip: dict) -> list[Shot]:
    fps = clip["fps"]
    return [
        *(Shot("title", n, 1, "") for n in range(round(TITLE_S * fps))),
        *(Shot("original", n, 1, ORIGINAL_CAPTION) for n in range(round(ORIGINAL_S * fps))),
        *_annotated(report, cfg, clip),
        *_captioned("dashboard", DASHBOARD, fps),
        *_captioned("hand count", HAND_COUNT, fps),
    ]


def _captioned(part: str, captions: list[tuple[str, float]], fps: float) -> list[Shot]:
    words = chain.from_iterable([text] * round(length * fps) for text, length in captions)
    return [Shot(part, n, 1, text) for n, text in enumerate(words)]


# The moments

def entry_moment(report: dict, cfg: dict, clip: dict) -> Moment | None:
    def length(door: str) -> float:
        a, b = cfg["doors"][door]["a"], cfg["doors"][door]["b"]
        return ((a[0] - b[0]) * clip["width"]) ** 2 + ((a[1] - b[1]) * clip["height"]) ** 2

    entries = [e for e in report["events"] if e["direction"] == "entry"]
    if not entries:
        return None
    chosen = min(entries, key=lambda e: (-length(e["door"]), e["time_s"]))
    return Moment(_first_frame(chosen["time_s"], clip),
                  f"An entry at {door_name(chosen['door'])}. The count goes up by one.")


def visit_moment(report: dict, cfg: dict, clip: dict) -> Moment | None:
    if not report["visits"]:
        return None
    chosen = max(report["visits"], key=lambda v: (not v["cut_off"], not v["cut_off_end"], v["length_s"]))
    if chosen["cut_off_end"]:
        least = cfg["visit"]["min_s"]
        return Moment(_first_frame(chosen["start_s"] + least, clip), f"After {least:g} s at the counter, a visit counts.")
    # Rounded as in the side panel, so the two agree
    length = (f"lasted at least {floor(chosen['length_s'])} s" if chosen["cut_off"]
              else f"ends after {floor(chosen['length_s'] + 0.5)} s")
    return Moment(max(0, _first_frame(chosen["end_s"], clip) - 1), f"This counter visit {length}.")


def _first_frame(time_s: float, clip: dict) -> int:
    """The first frame on which the side panel shows something that happened at this time."""
    return min(clip["frames"] - 1, max(0, ceil((time_s - ROUNDING_S) * clip["fps"] - 1e-6)))


# The annotated part

def _annotated(report: dict, cfg: dict, clip: dict) -> list[Shot]:
    fps, last = clip["fps"], clip["frames"]
    moments = sorted(m for m in (entry_moment(report, cfg, clip), visit_moment(report, cfg, clip)) if m)
    reach = round(SLOW_REACH_S * fps)
    windows = [[max(0, m.frame - reach), min(last, m.frame + reach)] for m in moments]
    for before, after in zip(windows, windows[1:]):
        if after[0] < before[1]:           # too close together: each keeps its own half
            before[1] = after[0] = (moments[0].frame + moments[1].frame + 1) // 2

    # Stretches of the minute between the slow parts
    edges = [0, *chain.from_iterable(windows), last]
    between = list(zip(edges[::2], edges[1::2]))
    slowed = sum(round((b - a) / SLOW) for a, b in windows) + len(moments) * round(PAUSE_S * fps)
    speed = next(s for s in chain((1, 1.5), count(2))
                 if slowed + sum(ceil((b - a) / s) for a, b in between) <= LONGEST_ANNOTATED_S * fps)

    texts = _general_captions(report)
    shots = _fast(*between[0], speed, texts, fps)
    for moment, window, following in zip(moments, windows, between[1:]):
        for source in range(*window):
            shots += [Shot("annotated", source, SLOW, moment.caption)] * round(1 / SLOW)
            if source == moment.frame:
                shots += [Shot("annotated", source, 0, moment.caption)] * round(PAUSE_S * fps)
        if moment.frame >= window[1]:      # both moments on one frame: the window ended just before it
            shots += [Shot("annotated", moment.frame, 0, moment.caption)] * round(PAUSE_S * fps)
        shots += _fast(*following, speed, texts, fps)
    return shots


def _general_captions(report: dict) -> list[str]:
    """What to say while nothing is slowed, in order. Each is shown once, where there is time to read it."""
    texts = ["Orange lines are doors. The green area is the counter.",
             "Each tracked person gets a number, not a name."]
    if report["visits"]:
        texts.append("The green timer shows time at the counter.")
    texts.append("Hovering in a doorway is not counted.")
    if any(v["cut_off"] for v in report["visits"]):
        texts += ["Some visits are cut off by the start or end of the minute.",
                  "Cut-off visits are left out of the average."]
    return texts


def _fast(start: int, end: int, speed: float, texts: list[str], fps: float) -> list[Shot]:
    """This stretch at that speed, taking as many captions from the front of `texts` as there is time to read."""
    length = ceil((end - start) / speed)
    taken, needed = [], 0.0
    while texts and needed + _reading_s(texts[0]) <= length / fps:
        needed += _reading_s(texts[0])
        taken.append(texts.pop(0))
    captions = []
    for text in taken:                     # spare time is shared out
        captions += [text] * floor(length * _reading_s(text) / needed)
    captions += captions[-1:] * (length - len(captions)) or [""] * length
    return [Shot("annotated", start + floor(n * speed), speed, captions[n]) for n in range(length)]


def _reading_s(text: str) -> float:
    return len(text.split()) / WORDS_PER_S + SETTLE_S


# The GIF

def gif_frames(report: dict, cfg: dict, clip: dict) -> list[int]:
    """Frames of the minute for the GIF, at real speed: before and after one count goes up.

    The count is the entry shown in the video, or else the first exit, or else the first visit."""
    entry = entry_moment(report, cfg, clip)
    if entry:
        middle = entry.frame
    elif report["events"]:
        middle = _first_frame(report["events"][0]["time_s"], clip)
    elif report["visits"]:
        first = report["visits"][0]
        middle = _first_frame(min(first["start_s"] + cfg["visit"]["min_s"], first["end_s"]), clip)
    else:
        middle = 0
    step = max(1, round(clip["fps"] / GIF_FPS))
    before, after = round(GIF_BEFORE_S * clip["fps"] / step), round(GIF_AFTER_S * clip["fps"] / step)
    frames = [middle + n * step for n in range(-before, after + 1)]
    return [n for n in frames if 0 <= n < clip["frames"]]


# The dashboard

def page_position(time_s: float) -> float:
    """How far down the page to be at this time: 0 at its top, 1 at its bottom. One stop for each caption."""
    place, moved = 0.0, 0.0
    for _, length in DASHBOARD[:-1]:
        moved += length
        done = min(1.0, max(0.0, (time_s - moved) / MOVE_S + 0.5))
        place += done * done * (3 - 2 * done) / (len(DASHBOARD) - 1)      # starts and stops gently
    return place


# The comparison

def comparison_problem(comparison: dict, report: dict) -> str | None:
    """Why this comparison cannot be shown with this report, or None if it can."""
    try:
        used = [m["tool"] for m in comparison["matches"]] + comparison["false"]
        used = [(e["type"], e["door"], e["start_s"], e["end_s"], e["cut_off"], e["track_id"]) for e in used]
        totals = [comparison[kind]["tool"] for kind in ("entries", "exits", "counter_visits")]
        for kind in ("entries", "exits", "counter_visits"):
            [comparison[kind][column] for column in ("hand", "matched", "missed", "false")]
    except (KeyError, TypeError):
        return "is not a comparison made by compare.py. Run compare.py again"
    known = [(e["direction"], e["door"], e["time_s"], None, False, e["track_id"]) for e in report["events"]]
    known += [("counter_visit", None, v["start_s"], v["end_s"], v["cut_off"], v["track_id"]) for v in report["visits"]]
    if sorted(used, key=str) != sorted(known, key=str) or totals != [
            report[kind] for kind in ("entries", "exits", "counter_visits")]:
        return "was made from a different report. Run compare.py again"
    return None
