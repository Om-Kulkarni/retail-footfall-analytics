"""Compare a report with a hand count of the same minute.

How to fill in the hand-count table is in examples/README.md. The comparison's shape:

    video            from the report
    entries, exits, counter_visits
                     each {"hand": n, "tool": n, "matched": n, "missed": n, "false": n}
                     missed: in the hand count only. false: in the tool's results only.
    visit_length     {"typical_difference_s": s, "visits": n}
                     the middle (median) difference between hand and tool, ignoring which was
                     longer, and how many visits it rests on. Uses only matched visits with both
                     times known that neither side marks as cut off; null when there are none.
    missed           every unmatched hand-count event, in time order
    false            every unmatched tool event, in time order
    matches          every matched pair, {"hand": event, "tool": event, "length_difference_s": s}
                     length_difference_s is tool minus hand, or null when not compared
    left_out         hand-count events outside the chosen minute; not in any number above
    notes            notes about the whole hand count, a list of text

An event, from either side, is

    type             "entry", "exit" or "counter_visit"
    door             door name; null for a counter visit
    start_s, end_s   seconds from the start of the chosen minute, as in the report. end_s is null
                     for entries and exits, and for a visit with no end time in the hand count.
    cut_off          whether a visit was under way at the start or end of the minute
    clip_time        start_s as minutes and seconds from the start of the whole clip, such as
                     "1:05.5", for finding it on the footage
    track_id         tool events only
    row, note        hand-count events only: its row in the table, and its note or null

Matching: an entry or exit needs the same door and direction and at most the settings' time
difference, that limit included. Counter visits need spans that overlap; only touching is not
enough. A hand visit with no end time is taken to cover the shortest time that counts as a visit.
The closest pairs match first, and each event matches once. Visits are as far apart as the average
of their start and end differences, or their start difference alone when there is no end time. On
an exact tie the earliest hand-count event goes first, with the earliest tool event.
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from statistics import median

COLUMNS = ["event", "door", "note"]
EVENT_TYPES = {"entry": "entry", "exit": "exit", "visit": "counter_visit", "counter_visit": "counter_visit"}
TIME = re.compile(r"(-?)(?:([0-9]+):(?=[0-5][0-9](?:\.|$)))?([0-9]+(?:\.[0-9]+)?)")


def build_comparison(cfg: dict, report: dict, hand_count: str | Path) -> dict:
    """Compare a report with a hand-count table. Raises ValueError if the table is unclear."""
    start_s, min_visit_s = cfg["start_s"], cfg["visit"]["min_s"]
    rows, notes = read_hand_count(hand_count, list(report["doors"]), start_s)

    hand, left_out = [], []
    for row in rows:
        kept = _within_minute(row, report["duration_s"], min_visit_s)
        (left_out if kept is None else hand).append(_with_clip_time(kept or row, start_s))
    tool = [_with_clip_time({"type": e["direction"], "door": e["door"], "start_s": e["time_s"], "end_s": None,
                             "cut_off": False, "track_id": e["track_id"]}, start_s) for e in report["events"]]
    tool += [_with_clip_time({"type": "counter_visit", "door": None, "start_s": v["start_s"], "end_s": v["end_s"],
                              "cut_off": v["cut_off"], "track_id": v["track_id"]}, start_s)
             for v in report["visits"]]
    for events in (hand, left_out, tool):
        events.sort(key=_order)

    match_of = _match(hand, tool, cfg["comparison"]["max_time_difference_s"], min_visit_s)
    matches = [{"hand": hand[h], "tool": tool[t], "length_difference_s": _length_difference(hand[h], tool[t])}
               for h, t in sorted(match_of.items())]
    missed = [e for h, e in enumerate(hand) if h not in match_of]
    matched_tools = set(match_of.values())
    false = [e for t, e in enumerate(tool) if t not in matched_tools]
    differences = [abs(m["length_difference_s"]) for m in matches if m["length_difference_s"] is not None]

    def counts(kind: str) -> dict:
        def n(events: list[dict]) -> int:
            return sum(e["type"] == kind for e in events)
        return {"hand": n(hand), "tool": n(tool), "matched": n([m["hand"] for m in matches]),
                "missed": n(missed), "false": n(false)}

    return {
        "video": report["video"],
        "entries": counts("entry"),
        "exits": counts("exit"),
        "counter_visits": counts("counter_visit"),
        "visit_length": {"typical_difference_s": round(median(differences), 2) if differences else None,
                         "visits": len(differences)},
        "missed": missed,
        "false": false,
        "matches": matches,
        "left_out": left_out,
        "notes": notes,
    }


# Matching

def _match(hand: list[dict], tool: list[dict], max_time_difference_s: float, min_visit_s: float) -> dict[int, int]:
    """Position in hand -> position in tool. Both lists are in order, which settles ties."""
    candidates = []
    for h, hand_event in enumerate(hand):
        for t, tool_event in enumerate(tool):
            if (hand_event["type"], hand_event["door"]) != (tool_event["type"], tool_event["door"]):
                continue
            if hand_event["type"] == "counter_visit":
                can_match = _overlap(hand_event, tool_event, min_visit_s)
            else:
                can_match = _apart(hand_event, tool_event) <= max_time_difference_s
            if can_match:
                candidates.append((_apart(hand_event, tool_event), h, t))
    match_of: dict[int, int] = {}
    taken = set()
    for _, h, t in sorted(candidates):
        if h not in match_of and t not in taken:
            match_of[h] = t
            taken.add(t)
    return match_of


def _apart(hand: dict, tool: dict) -> float:
    """Seconds between two events. Rounded so that 12.1 and 10.1 are exactly 2 apart."""
    apart = abs(hand["start_s"] - tool["start_s"])
    if hand["end_s"] is not None:
        apart = (apart + abs(hand["end_s"] - tool["end_s"])) / 2
    return round(apart, 3)


def _overlap(hand: dict, tool: dict, min_visit_s: float) -> bool:
    end_s = hand["start_s"] + min_visit_s if hand["end_s"] is None else hand["end_s"]
    return round(min(end_s, tool["end_s"]) - max(hand["start_s"], tool["start_s"]), 3) > 0


def _length_difference(hand: dict, tool: dict) -> float | None:
    if hand["end_s"] is None or hand["cut_off"] or tool["cut_off"]:
        return None
    return round((tool["end_s"] - tool["start_s"]) - (hand["end_s"] - hand["start_s"]), 2)


def _order(event: dict) -> tuple:
    """Time order that does not depend on the order in the file."""
    end_s = event["start_s"] if event["end_s"] is None else event["end_s"]
    return (event["start_s"], end_s, event["type"], event["door"] or "",
            event.get("track_id", 0), event.get("note") or "", event.get("row", 0))


# The chosen minute

def _within_minute(event: dict, duration_s: float, min_visit_s: float) -> dict | None:
    """The event as far as it falls in the minute, or None. A visit reaching an edge is cut off."""
    start_s, end_s = event["start_s"], event["end_s"]
    if event["type"] != "counter_visit":
        return event if 0 <= start_s <= duration_s else None
    known_end_s = start_s + min_visit_s if end_s is None else end_s
    if known_end_s <= 0 or start_s >= duration_s:
        return None
    return {**event, "start_s": max(start_s, 0.0), "end_s": None if end_s is None else min(end_s, duration_s),
            "cut_off": start_s <= 0 or (end_s is not None and end_s >= duration_s)}


def _with_clip_time(event: dict, clip_start_s: float) -> dict:
    tenths = round((event["start_s"] + clip_start_s) * 10)
    minutes, rest = divmod(abs(tenths), 600)
    return {**event, "clip_time": f"{'-' if tenths < 0 else ''}{minutes}:{rest / 10:04.1f}"}


# A saved comparison

def comparison_problem(comparison: dict, report: dict) -> str | None:
    """Why this comparison cannot be shown with this report, or None if it can."""
    try:
        used = [m["tool"] for m in comparison["matches"]] + comparison["false"]
        used = [(e["type"], e["door"], e["start_s"], e["end_s"], e["cut_off"], e["track_id"]) for e in used]
        totals = [comparison[kind]["tool"] for kind in ("entries", "exits", "counter_visits")]
        for kind in ("entries", "exits", "counter_visits"):
            [comparison[kind][column] for column in ("hand", "matched", "missed", "false")]
    except (KeyError, TypeError):
        return "is not a comparison made by compare.py"
    known = [(e["direction"], e["door"], e["time_s"], None, False, e["track_id"]) for e in report["events"]]
    known += [("counter_visit", None, v["start_s"], v["end_s"], v["cut_off"], v["track_id"]) for v in report["visits"]]
    if sorted(used, key=str) != sorted(known, key=str) or totals != [
            report[kind] for kind in ("entries", "exits", "counter_visits")]:
        return "was made from a different report"
    return None


# The hand-count table

def read_hand_count(path: str | Path, doors: list[str], clip_start_s: float) -> tuple[list[dict], list[str]]:
    """The table's events, in seconds from the start of the minute, and its notes on the whole count.

    Raises ValueError naming every row that is unclear.
    """
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")   # how Excel on Windows saves a plain CSV
    # Row numbers as a spreadsheet shows them
    rows = [(number, [cell.strip() for cell in cells])
            for number, cells in enumerate(csv.reader(io.StringIO(text, newline="")), 1)]
    rows = [(number, cells) for number, cells in rows if any(cells) and not cells[0].startswith("#")]
    if not rows:
        raise ValueError(f"{path} has no events.")

    headings = [cell.lower() for cell in rows[0][1]]
    start, end, offset_s = _time_columns(headings, path, clip_start_s)

    events, notes, problems = [], [], []
    for number, cells in rows[1:]:
        try:
            if any(cells[len(headings):]):
                raise ValueError("there are more cells than headings. Put quotes round a note that has a comma in it")
            row = dict.fromkeys(headings, "") | dict(zip(headings, cells))
            if row["event"].lower() == "note":
                if not row["note"] or row["door"] or row[start] or row[end]:
                    raise ValueError("a note about the whole count needs text in the note column and nothing else")
                notes.append(row["note"])
            else:
                events.append({**_read_event(row, start, end, offset_s, doors), "row": number,
                               "note": row["note"] or None})
        except ValueError as problem:
            problems.append(f"  row {number}: {problem}")
    if problems:
        raise ValueError(f"Please correct {path}:\n" + "\n".join(problems))
    if not events:
        raise ValueError(f"{path} has no events.")
    return events, notes


def _time_columns(headings: list[str], path: str | Path, clip_start_s: float) -> tuple[str, str, float]:
    """The start and end headings, and how many seconds to take off to count from the minute."""
    choices = {"minute": 0, "clip": clip_start_s}
    used = [origin for origin in choices if {f"start_in_{origin}", f"end_in_{origin}"} & set(headings)]
    expected = [*COLUMNS, *(f"{edge}_in_{origin}" for origin in used for edge in ("start", "end"))]
    if len(used) != 1 or sorted(filter(None, headings)) != sorted(expected):
        raise ValueError(
            f"The first row of {path} must have these headings, separated by commas:\n"
            "  event,door,start_in_minute,end_in_minute,note   if times count from the start of the chosen minute\n"
            "  event,door,start_in_clip,end_in_clip,note       if times count from the start of the whole clip")
    return f"start_in_{used[0]}", f"end_in_{used[0]}", choices[used[0]]


def _read_event(row: dict, start: str, end: str, offset_s: float, doors: list[str]) -> dict:
    kind = EVENT_TYPES.get(_plain(row["event"]))
    if kind is None:
        raise ValueError(f'the event is "{row["event"]}". It must be entry, exit, visit or note')

    if kind == "counter_visit":
        if row["door"]:
            raise ValueError("a counter visit has no door. Leave the door empty")
        door = None
    else:
        name = _plain(row["door"])
        door = {_plain(d): d for d in doors}.get(f"door_{name}" if name.isdigit() else name)
        if door is None:
            raise ValueError(f'the door is "{row["door"]}". It must be one of {", ".join(doors)}')
        if row[end]:
            raise ValueError(f"only counter visits have an end time. Leave {end} empty")

    if not row[start]:
        raise ValueError(f"{start} is empty. Every event needs a start time")
    start_s = _seconds(row[start], start) - offset_s
    end_s = _seconds(row[end], end) - offset_s if row[end] else None
    if end_s is not None and end_s <= start_s:
        raise ValueError(f"{end} must be after {start}")
    return {"type": kind, "door": door, "start_s": round(start_s, 3),
            "end_s": None if end_s is None else round(end_s, 3), "cut_off": False}


def _plain(name: str) -> str:
    return "_".join(name.lower().split())


def _seconds(text: str, column: str) -> float:
    found = TIME.fullmatch(text)
    if not found:
        raise ValueError(f'{column} is "{text}". Write seconds, such as 65.5, or minutes and seconds, such as 1:05.5')
    sign, minutes, seconds = found.groups()
    return (-1 if sign else 1) * (int(minutes or 0) * 60 + float(seconds))
