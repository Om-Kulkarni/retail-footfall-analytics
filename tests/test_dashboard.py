"""What the dashboard shows for a given report, comparison and tracks. No Streamlit needed."""
from pathlib import Path

import pytest

from footfall.analytics import Position
from footfall.dashboard import (clock, compare_command, comparison_rows, door_rows, floor_time, main_numbers,
                                time_ticks, unmatched, visit_rows)


def visit(start_s, end_s, at_start=False, at_end=False):
    return {"start_s": start_s, "end_s": end_s, "length_s": round(end_s - start_s, 2), "track_id": 7,
            "cut_off": at_start or at_end, "cut_off_start": at_start, "cut_off_end": at_end}


def make_report(visits=(), events=(), average=None):
    def count(direction, door=None):
        return sum(e["direction"] == direction and door in (None, e["door"]) for e in events)
    return {"duration_s": 60.0, "entries": count("entry"), "exits": count("exit"),
            "doors": {d: {"entries": count("entry", d), "exits": count("exit", d)} for d in ("door_1", "door_2")},
            "events": list(events), "counter_visits": len(visits), "average_visit_s": average,
            "visits": list(visits)}


# Main numbers

def test_main_numbers_in_order():
    events = [{"door": "door_1", "direction": "entry", "time_s": 5.0, "track_id": 1},
              {"door": "door_2", "direction": "entry", "time_s": 6.0, "track_id": 2},
              {"door": "door_2", "direction": "exit", "time_s": 9.0, "track_id": 3}]
    report = make_report([visit(0, 14.3, at_start=True), visit(20, 25.6)], events, average=5.6)
    assert [(n["value"], n["label"]) for n in main_numbers(report)] == [
        ("2", "came in"), ("1", "went out"), ("2", "counter visits"), ("6 s", "average time at the counter")]
    assert main_numbers(report)[3]["note"] == "from 1 full visit; cut-off visits left out"


def test_one_visit_is_singular():
    assert main_numbers(make_report([visit(20, 25)], average=5.0))[2]["label"] == "counter visit"


@pytest.mark.parametrize("visits, reason", [
    ([], "there were no counter visits"),
    ([visit(0, 14, at_start=True), visit(50, 60, at_end=True)], "every visit was cut off"),
])
def test_no_average_says_why(visits, reason):
    average = main_numbers(make_report(visits))[3]
    assert average["value"] == "No average"
    assert average["note"] == reason


# Visit bars

def test_visits_are_numbered_and_placed_along_the_minute():
    first, second = visit_rows(make_report([visit(6, 12), visit(30, 45)]))
    assert (first["name"], first["left"], first["width"], first["label"]) == ("Visit 1", 0.1, 0.1, "6 s")
    assert (second["name"], second["left"], second["width"], second["label"]) == ("Visit 2", 0.5, 0.25, "15 s")
    assert not first["cut_off"]


def test_cut_off_visits_are_at_least_and_never_rounded_up():
    row, = visit_rows(make_report([visit(0, 14.9, at_start=True)]))
    assert row["cut_off"]
    assert row["label"] == "at least 14 s"


def test_full_visits_are_rounded_to_the_nearest_second():
    assert [r["label"] for r in visit_rows(make_report([visit(10, 14.5), visit(10, 14.4)]))] == ["5 s", "4 s"]


@pytest.mark.parametrize("start_s, end_s, side", [(0, 14, "after"), (45, 60, "before"), (0, 60, "inside")])
def test_bar_label_goes_where_there_is_room(start_s, end_s, side):
    assert visit_rows(make_report([visit(start_s, end_s)]))[0]["label_side"] == side


# Doors

def test_every_door_has_a_row_even_without_events():
    events = [{"door": "door_2", "direction": "exit", "time_s": 15.0, "track_id": 3}]
    one, two = door_rows(make_report(events=events))
    assert (one["name"], one["total"], one["marks"]) == ("Door 1", "0 in, 0 out", [])
    assert (two["name"], two["total"]) == ("Door 2", "0 in, 1 out")
    assert two["marks"] == [{"direction": "exit", "at": 0.25, "detail": "Exit at door 2, 0:15.0"}]


# Time axis

def test_minute_has_a_mark_every_ten_seconds():
    ticks = time_ticks(60.0)
    assert [label for _, label in ticks] == ["0:00", "0:10", "0:20", "0:30", "0:40", "0:50", "1:00"]
    assert ticks[3][0] == 0.5


def test_longer_clips_get_no_more_marks():
    assert [label for _, label in time_ticks(300.0)] == ["0:00", "1:00", "2:00", "3:00", "4:00", "5:00"]


def test_clock_carries_into_the_next_minute():
    assert clock(59.96, tenths=True) == "1:00.0"


# Heatmap

CLIP = {"width": 1000, "height": 500, "fps": 10.0, "frames": 100}
AREA = {"floor": [[0, 0], [1, 0], [1, 1], [0, 1]], "leave_out": {}, "cell": 0.1, "smooth": 0.0}


def standing(x, y, frames):
    """A box whose foot point is at x, y."""
    return [Position(f, x - 20, y - 100, x + 20, y) for f in range(frames)]


def test_heatmap_is_seconds_at_each_spot():
    grid = floor_time({1: standing(250, 150, 30), 2: standing(250, 150, 10)}, CLIP, AREA)
    assert (len(grid), len(grid[0])) == (5, 10)      # square cells, a tenth of the width
    assert grid[1][2] == pytest.approx(4.0)
    assert sum(map(sum, grid)) == pytest.approx(4.0)


def test_feet_on_the_bottom_and_right_edges_are_counted():
    grid = floor_time({1: standing(1000, 500, 10)}, CLIP, AREA)
    assert grid[4][9] == pytest.approx(1.0)


def test_only_the_open_floor_is_covered():
    area = {**AREA, "floor": [[0.3, 0], [1, 0], [1, 1], [0.3, 1]],
            "leave_out": {"table": [[0.6, 0.0], [0.8, 0.0], [0.8, 1.0], [0.6, 1.0]]}}
    tracks = {1: standing(150, 250, 10), 2: standing(450, 250, 10), 3: standing(650, 250, 10)}
    grid = floor_time(tracks, CLIP, area)
    assert grid[2][4] == pytest.approx(1.0)
    assert sum(map(sum, grid)) == pytest.approx(1.0)


def test_smoothing_spreads_time_but_not_off_the_floor():
    area = {**AREA, "smooth": 0.1, "floor": [[0.4, 0], [1, 0], [1, 1], [0.4, 1]]}
    grid = floor_time({1: standing(450, 250, 10)}, CLIP, area)
    assert grid[2][4] > grid[2][5] > grid[2][6] > 0
    assert all(row[x] == 0 for row in grid for x in range(4))


def test_heatmap_does_not_depend_on_resolution_or_frame_rate():
    small = floor_time({1: standing(450, 250, 10)}, CLIP, {**AREA, "smooth": 0.1})
    clip = {"width": 2000, "height": 1000, "fps": 20.0, "frames": 200}
    large = floor_time({1: standing(900, 500, 20)}, clip, {**AREA, "smooth": 0.1})
    assert sum(large, []) == pytest.approx(sum(small, []))


def test_nobody_tracked_gives_an_empty_heatmap():
    assert sum(map(sum, floor_time({}, CLIP, {**AREA, "smooth": 0.1}))) == 0


# Comparison

def counts(hand, tool, matched):
    return {"hand": hand, "tool": tool, "matched": matched, "missed": hand - matched, "false": tool - matched}


def make_comparison(**changes):
    return {"entries": counts(3, 2, 2), "exits": counts(1, 1, 1), "counter_visits": counts(2, 3, 2),
            "visit_length": {"typical_difference_s": 0.45, "visits": 2}, "missed": [], "false": [],
            "left_out": [], **changes}


def test_comparison_table_rows():
    assert comparison_rows(make_comparison()) == [
        ("Entries", 3, 2, 2, 1, 0), ("Exits", 1, 1, 1, 0, 0), ("Counter visits", 2, 3, 2, 0, 1)]


def test_unmatched_events_are_named_with_their_time():
    comparison = make_comparison(
        missed=[{"type": "entry", "door": "door_2", "start_s": 38.24, "end_s": None}],
        false=[{"type": "counter_visit", "door": None, "start_s": 4.0, "end_s": 9.0}])
    assert unmatched(comparison) == {"missed": ["entry at door 2, 0:38.2"], "false": ["counter visit from 0:04.0"]}


@pytest.mark.parametrize("report, command", [
    ("results/report.json", "python compare.py"),
    ("outputs/report.json", "python compare.py --report outputs/report.json"),
    ("my runs/report.json", 'python compare.py --report "my runs/report.json"'),
])
def test_the_advice_compares_the_report_on_the_page(report, command):
    assert compare_command(Path(report)) == command
