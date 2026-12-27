"""What the annotated video shows at a given time, worked out from the report alone.

Needs no video or image packages. The rules, chosen so each change can be seen happening:

- An entry or exit counts from the moment the track crosses the line.
- A visit is timed from its start, but it is counted and listed only once it has lasted the
  minimum time, because until then it is not a visit. The list gives the time it started.
- A visit joins the average when it ends. A cut-off visit never does.
- A cut-off visit reads "at least": all along if it was under way when the clip starts, and from
  its last sighting if it is still under way when the clip ends.
"""
from __future__ import annotations

from math import floor
from statistics import mean
from typing import NamedTuple

NONE_YET = "-"
NEW_FOR_S = 1.0       # how long an entry or exit is highlighted
ROUNDING_S = 0.005    # the report rounds times to 0.01 s, which can put them just after their frame


class Row(NamedTuple):
    """One line in the list of events."""
    time_s: float
    kind: str      # "door" or "counter"
    text: str

    @property
    def clock(self) -> str:
        return clock(self.time_s)


class Panel(NamedTuple):
    clock: str
    length: str
    progress: float            # 0 to 1
    entries: int
    exits: int
    counter_visits: int
    average: str
    rows: list[Row]            # everything so far, newest first
    timers: dict[int, str]     # track ID -> time at the counter, for visits under way
    new_events: list[dict]     # entries and exits in the last second, as in the report


def clock(time_s: float) -> str:
    seconds = floor(time_s + ROUNDING_S)
    return f"{seconds // 60}:{seconds % 60:02d}"


def panel_at(report: dict, time_s: float, min_visit_s: float) -> Panel:
    now = time_s + ROUNDING_S
    events = [e for e in report["events"] if e["time_s"] <= now]
    rows = [Row(e["time_s"], "door", f"{e['direction'].capitalize()} at {e['door'].replace('_', ' ')}")
            for e in events]

    counted, finished, timers = 0, [], {}
    for visit in report["visits"]:
        start, end = visit["start_s"], visit["end_s"]
        if now < start:
            continue
        if now >= min(start + min_visit_s, end):
            counted += 1
            rows.append(Row(start, "counter",
                            "Already at the counter" if visit["cut_off_start"] else "Counter visit started"))
        over = now >= end
        if over:
            began = "Still at the counter" if visit["cut_off_end"] else "Visit ended"
            rows.append(Row(end, "counter", f"{began}, {_length(visit)}"))
            if not visit["cut_off"]:
                finished.append(visit["length_s"])
        if not over or visit["cut_off_end"]:
            at_least = visit["cut_off_start"] or over
            seconds = floor(min(now, end) - start + 1e-6)
            timers[visit["track_id"]] = f"{'at least ' if at_least else ''}{seconds} s"

    return Panel(
        clock=clock(time_s), length=clock(report["duration_s"]),
        progress=min(1.0, time_s / report["duration_s"]),
        entries=sum(e["direction"] == "entry" for e in events),
        exits=sum(e["direction"] == "exit" for e in events),
        counter_visits=counted,
        average=_average(report, finished),
        rows=sorted(rows, key=lambda row: row.time_s)[::-1],
        timers=timers,
        new_events=[e for e in events if now - e["time_s"] <= NEW_FOR_S],
    )


def _average(report: dict, finished: list[float]) -> str:
    if not finished:
        return NONE_YET
    everything = len(finished) == sum(not v["cut_off"] for v in report["visits"])
    # At the end, use the report's own figure, which was worked out before any rounding.
    return f"{_one_decimal(report['average_visit_s'] if everything else mean(finished))} s"


def _length(visit: dict) -> str:
    if visit["cut_off"]:   # rounded down, so that "at least" stays true
        return f"at least {floor(visit['length_s'] * 10 + 1e-6) / 10:.1f} s"
    return f"{_one_decimal(visit['length_s'])} s"


def _one_decimal(seconds: float) -> str:
    return f"{floor(seconds * 10 + 0.5 + 1e-6) / 10:.1f}"   # halves go up, as a reader expects
