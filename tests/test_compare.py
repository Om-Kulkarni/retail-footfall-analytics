"""Hand-count comparison: a report and a hand-count table in, comparison out.

Every event here is made up. Unless a test says otherwise, the clip's chosen part lasts 60 s,
starts at 1:00 in the clip, and hand-count times are seconds from the start of that minute.
"""
import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest

from footfall.compare import build_comparison, comparison_problem

ROOT = Path(__file__).parent.parent
SETTINGS = {"start_s": 60, "visit": {"min_s": 3.0}, "comparison": {"max_time_difference_s": 2.0}}
IN_MINUTE = "event,door,start_in_minute,end_in_minute,note"
IN_CLIP = "event,door,start_in_clip,end_in_clip,note"


def crossing(direction, door, time_s, track_id=1):
    return {"door": f"door_{door}", "direction": direction, "time_s": time_s, "track_id": track_id}


def tool_visit(start_s, end_s, track_id=1, cut_off_start=False, cut_off_end=False):
    return {"start_s": start_s, "end_s": end_s, "length_s": round(end_s - start_s, 2),
            "cut_off": cut_off_start or cut_off_end, "cut_off_start": cut_off_start,
            "cut_off_end": cut_off_end, "track_id": track_id}


def made_up_report(events=(), visits=()):
    return {"video": "made-up", "duration_s": 60.0, "doors": {"door_1": {}, "door_2": {}, "door_3": {}},
            "entries": sum(e["direction"] == "entry" for e in events),
            "exits": sum(e["direction"] == "exit" for e in events), "counter_visits": len(visits),
            "events": list(events), "visits": list(visits)}


@pytest.fixture
def compare(tmp_path):
    def run(hand_rows, events=(), visits=(), header=IN_MINUTE):
        table = tmp_path / "hand_count.csv"
        table.write_text("\n".join([header, *hand_rows]) + "\n", encoding="utf-8")
        return build_comparison(SETTINGS, made_up_report(events, visits), table)
    return run


def counts(hand, tool, matched, missed, false):
    return {"hand": hand, "tool": tool, "matched": matched, "missed": missed, "false": false}


def pairs(comparison):
    return sorted((m["hand"]["start_s"], m["tool"]["start_s"]) for m in comparison["matches"])


# Entries and exits

def test_matched_missed_and_false_are_counted_separately_for_entries_and_exits(compare):
    result = compare(["entry,1,10", "entry,1,30", "exit,2,20"],
                     [crossing("entry", 1, 10.5), crossing("exit", 2, 20.4), crossing("exit", 3, 45)])
    assert result["entries"] == counts(hand=2, tool=1, matched=1, missed=1, false=0)
    assert result["exits"] == counts(hand=1, tool=2, matched=1, missed=0, false=1)


@pytest.mark.parametrize("event", [
    crossing("entry", 2, 10),        # wrong door
    crossing("exit", 1, 10),         # wrong direction
    crossing("entry", 1, 12.01),     # just outside 2 seconds
    crossing("entry", 1, 7.99),
])
def test_a_different_door_direction_or_time_does_not_match(compare, event):
    result = compare(["entry,1,10"], [event])
    assert result["matches"] == []
    assert len(result["missed"]) == len(result["false"]) == 1


@pytest.mark.parametrize("hand, tool", [(10, 12), (10, 8), (10.1, 12.1), (4.35, 6.35), (8.1, 6.1)])
def test_exactly_two_seconds_apart_matches(compare, hand, tool):
    assert compare([f"entry,1,{hand}"], [crossing("entry", 1, tool)])["entries"]["matched"] == 1


def test_two_candidates_for_one_event_the_closer_matches(compare):
    result = compare(["entry,1,10"], [crossing("entry", 1, 8.5), crossing("entry", 1, 10.5)])
    assert pairs(result) == [(10, 10.5)]
    assert [e["start_s"] for e in result["false"]] == [8.5]


def test_the_closest_pair_in_the_whole_set_matches_first(compare):
    # Taken in file order, 10 would claim 11.5 and leave 11.6 with nothing.
    result = compare(["entry,1,10", "entry,1,11.6"], [crossing("entry", 1, 11.5)])
    assert pairs(result) == [(11.6, 11.5)]
    assert [e["start_s"] for e in result["missed"]] == [10]


def test_exact_ties_are_settled_the_same_way_in_any_order(compare):
    hand = ["entry,1,10.1", "entry,1,12.1", "entry,1,14.1"]
    tool = [crossing("entry", 1, 11.1, 5), crossing("entry", 1, 13.1, 6), crossing("entry", 1, 13.1, 7)]
    for h, t in itertools.product(itertools.permutations(hand), itertools.permutations(tool)):
        result = compare(h, t)
        assert [(m["hand"]["start_s"], m["tool"]["track_id"]) for m in result["matches"]] == [
            (10.1, 5), (12.1, 6), (14.1, 7)]


def test_unmatched_events_say_where_to_find_them(compare):
    result = compare(["exit,2,5.5,,behind the pillar"], [crossing("entry", 3, 42.25, 17)])
    assert result["missed"] == [{"type": "exit", "door": "door_2", "start_s": 5.5, "end_s": None,
                                 "cut_off": False, "clip_time": "1:05.5", "row": 2,
                                 "note": "behind the pillar"}]
    assert result["false"] == [{"type": "entry", "door": "door_3", "start_s": 42.25, "end_s": None,
                                "cut_off": False, "clip_time": "1:42.2", "track_id": 17}]


# Counter visits

def test_visits_match_when_their_spans_overlap(compare):
    result = compare(["visit,,10,20", "visit,,30,35"], visits=[tool_visit(18, 26), tool_visit(40, 45, 2)])
    assert result["counter_visits"] == counts(hand=2, tool=2, matched=1, missed=1, false=1)
    assert pairs(result) == [(10, 18)]


@pytest.mark.parametrize("start, end, matched", [(15, 20, 0), (14.99, 20, 1), (5, 10, 0), (5, 10.01, 1)])
def test_spans_that_only_touch_do_not_overlap(compare, start, end, matched):
    assert compare(["visit,,10,15"], visits=[tool_visit(start, end)])["counter_visits"]["matched"] == matched


def test_one_visit_split_in_two_by_the_tool_matches_the_closer_half_only(compare):
    result = compare(["visit,,10,30"], visits=[tool_visit(10, 14, 1), tool_visit(15, 30, 2)])
    assert result["matches"][0]["tool"]["track_id"] == 2
    assert [e["track_id"] for e in result["false"]] == [1]


def test_overlapping_visits_by_different_people_match_their_closest(compare):
    # A long visit overlaps the short one inside it, but the ends show which is which.
    result = compare(["visit,,9,41", "visit,,20,26"], visits=[tool_visit(20.5, 26), tool_visit(10, 40, 2)])
    assert pairs(result) == [(9, 10), (20, 20.5)]


@pytest.mark.parametrize("start, end, matched", [
    (5, 25, 1),       # already there in the tool's results
    (12.9, 25, 1),    # a visit lasts at least 3 s, so 10 to 13 is covered
    (13, 25, 0),
    (4, 10, 0),
])
def test_a_visit_with_no_end_time_covers_the_shortest_possible_visit(compare, start, end, matched):
    result = compare(["visit,,10"], visits=[tool_visit(start, end)])
    assert result["counter_visits"]["matched"] == matched


def test_unmatched_visits_say_where_to_find_them(compare):
    result = compare(["visit,,10,20,in a red coat"], visits=[tool_visit(50, 60, 4, cut_off_end=True)])
    assert result["missed"] == [{"type": "counter_visit", "door": None, "start_s": 10, "end_s": 20,
                                 "cut_off": False, "clip_time": "1:10.0", "row": 2, "note": "in a red coat"}]
    assert result["false"] == [{"type": "counter_visit", "door": None, "start_s": 50, "end_s": 60,
                                "cut_off": True, "clip_time": "1:50.0", "track_id": 4}]


# Visit lengths

def test_the_typical_length_difference_is_the_middle_one_whichever_way_it_goes(compare):
    result = compare(["visit,,5,10", "visit,,20,25", "visit,,40,50"],
                     visits=[tool_visit(5, 9), tool_visit(20, 25.5, 2), tool_visit(41, 47, 3)])
    assert [m["length_difference_s"] for m in result["matches"]] == [-1.0, 0.5, -4.0]
    assert result["visit_length"] == {"typical_difference_s": 1.0, "visits": 3}


@pytest.mark.parametrize("hand, tool", [
    ("visit,,10", tool_visit(10, 20)),                          # no end time
    ("visit,,10,20", tool_visit(1, 20, cut_off_start=True)),    # cut off in the tool's results
    ("visit,,50,75", tool_visit(50, 57)),                       # runs past the end of the minute
    ("visit,,-5,20", tool_visit(3, 20)),                        # began before the minute
])
def test_lengths_are_not_compared_for_cut_off_visits_or_missing_ends(compare, hand, tool):
    result = compare([hand], visits=[tool])
    assert result["matches"][0]["length_difference_s"] is None
    assert result["visit_length"] == {"typical_difference_s": None, "visits": 0}


# The edges of the chosen minute

def test_events_outside_the_minute_are_left_out_and_listed(compare):
    result = compare(["entry,1,-1", "entry,1,0", "entry,1,60", "exit,1,61", "visit,,-20,-5", "visit,,70,80"],
                     [crossing("entry", 1, 0.5), crossing("exit", 1, 59.5)])
    assert result["entries"] == counts(hand=2, tool=1, matched=1, missed=1, false=0)
    assert result["exits"] == counts(hand=0, tool=1, matched=0, missed=0, false=1)
    assert result["counter_visits"] == counts(0, 0, 0, 0, 0)
    assert [(e["type"], e["start_s"]) for e in result["left_out"]] == [
        ("counter_visit", -20), ("entry", -1), ("exit", 61), ("counter_visit", 70)]


@pytest.mark.parametrize("hand, span", [
    ("visit,,50,75", (50, 60)),
    ("visit,,50,60", (50, 60)),
    ("visit,,-5,20", (0, 20)),
    ("visit,,0,20", (0, 20)),
    ("visit,,-5,90", (0, 60)),
    ("visit,,-1", (0, None)),       # lasts at least 3 s, so it reaches into the minute
])
def test_a_visit_running_over_an_edge_is_kept_as_cut_off(compare, hand, span):
    [visit] = compare([hand])["missed"]
    assert (visit["start_s"], visit["end_s"], visit["cut_off"]) == (*span, True)


@pytest.mark.parametrize("hand", ["visit,,-10,0", "visit,,60,70", "visit,,60", "visit,,-3"])
def test_a_visit_that_only_touches_the_minute_is_left_out(compare, hand):
    result = compare([hand])
    assert (result["counter_visits"]["hand"], len(result["left_out"])) == (0, 1)


def test_nothing_in_the_output_is_an_accuracy_figure(compare):
    text = json.dumps(compare(["entry,1,10", "visit,,20,30"], [crossing("entry", 1, 10)], [tool_visit(20, 30)]))
    assert not any(word in text.lower() for word in ("accuracy", "precision", "recall", "percent", "%"))


# The hand-count table

def test_times_can_be_given_from_the_start_of_the_clip_or_the_minute(compare):
    in_minute = compare(["entry,1,5.5", "visit,,20,31"], header=IN_MINUTE)
    in_clip = compare(["entry,1,65.5", "visit,,80,91"], header=IN_CLIP)
    assert in_clip["missed"] == in_minute["missed"]


@pytest.mark.parametrize("written, seconds", [("0:05", 5), ("0:05.5", 5.5), ("00:42", 42), ("7", 7), (" 7.25 ", 7.25)])
def test_times_can_be_seconds_or_minutes_and_seconds(compare, written, seconds):
    assert compare([f"entry,1,{written}"])["missed"][0]["start_s"] == seconds


def test_a_table_filled_in_by_hand_need_not_be_tidy(compare):
    result = compare(["# watched twice, at half speed", "", "Entry,Door 1,5", "EXIT,door_2,6,,", ",,,,",
                      "Counter visit,,0:10,0:20,", "visit,,30"], header="Event, Door ,start_in_minute,end_in_minute,note")
    assert [(e["type"], e["door"], e["row"]) for e in result["missed"]] == [
        ("entry", "door_1", 4), ("exit", "door_2", 5), ("counter_visit", None, 7), ("counter_visit", None, 8)]


def test_notes_about_the_whole_count_are_passed_on(compare):
    result = compare(["note,,,,\"Watched twice, at half speed\"", "entry,1,5,,unsure"], [crossing("entry", 1, 5)])
    assert result["notes"] == ["Watched twice, at half speed"]
    assert result["matches"][0]["hand"]["note"] == "unsure"


@pytest.mark.parametrize("row, problem", [
    ("enter,1,5", '"enter"'),
    ("entry,,5", "door"),
    ("entry,4,5", "door_1, door_2, door_3"),
    ("visit,1,5,9", "door"),
    ("entry,1,", "start"),
    ("entry,1,five", '"five"'),
    ("entry,1,1:75", '"1:75"'),
    ("entry,1,1:05:00", '"1:05:00"'),
    ("entry,1,nan", '"nan"'),
    ("entry,1,5,9", "end"),
    ("visit,,9,5", "after"),
    ("visit,,9,9", "after"),
    ("visit,,5,9,tall, in blue", "quotes"),
    ("note,,,,", "note"),
    ("note,,5,,late", "note"),
])
def test_a_bad_row_is_named_with_what_is_wrong(compare, row, problem):
    with pytest.raises(ValueError) as error:
        compare(["entry,1,1", row])
    assert "row 3" in str(error.value) and problem in str(error.value)


def test_every_bad_row_is_named_at_once(compare):
    with pytest.raises(ValueError, match=r"(?s)row 2.*row 4"):
        compare(["entry,9,1", "entry,1,1", "exit,1,?"])


@pytest.mark.parametrize("header, problem", [
    ("event,door,start,end,note", "start_in_minute"),                 # which start?
    ("event,door,start_in_minute,end_in_clip,note", "end_in_minute"),    # mixed
    ("event,door,start_in_minute,start_in_clip,end_in_clip,note", "start_in_minute"),
    ("event,start_in_minute,end_in_minute", "door"),
])
def test_unclear_headings_are_refused(compare, header, problem):
    with pytest.raises(ValueError, match=problem):
        compare(["entry,1,5"], header=header)


def test_a_table_with_no_events_is_refused(compare):
    with pytest.raises(ValueError, match="no events"):
        compare(["note,,,,nothing yet"])


@pytest.mark.parametrize("encoding, note", [("utf-8-sig", "café"), ("cp1252", "café")])
def test_tables_saved_by_a_spreadsheet_can_be_read(tmp_path, encoding, note):
    table = tmp_path / "hand_count.csv"
    table.write_text(f"{IN_MINUTE}\r\nentry,1,5,,{note}\r\n", encoding=encoding, newline="")
    assert build_comparison(SETTINGS, made_up_report(), table)["missed"][0]["note"] == note


# A saved comparison must belong to the report it is shown with

EVENTS, VISITS = [crossing("entry", 1, 20)], [tool_visit(25, 45, track_id=9)]


@pytest.mark.parametrize("by_hand", [["exit,2,50"], ["entry,1,20"], ["entry,1,20", "visit,,25,45"]])
def test_a_comparison_made_from_this_report_is_accepted(compare, by_hand):
    assert comparison_problem(compare(by_hand, EVENTS, VISITS), made_up_report(EVENTS, VISITS)) is None


@pytest.mark.parametrize("events, visits", [
    ([crossing("entry", 1, 21)], VISITS),                   # the same totals, another time
    ([crossing("entry", 2, 20)], VISITS),                   # another door
    (EVENTS, [tool_visit(25, 44, track_id=9)]),
    (EVENTS, [tool_visit(25, 45, track_id=9, cut_off_end=True)]),
    ([], []),
])
def test_a_comparison_made_from_other_events_is_refused(compare, events, visits):
    comparison = compare(["entry,1,20"], events, visits)
    assert "different report" in comparison_problem(comparison, made_up_report(EVENTS, VISITS))


@pytest.mark.parametrize("content", [{"entries": 3}, []])
def test_a_file_that_is_not_a_comparison_is_refused(content):
    assert "not a comparison" in comparison_problem(content, made_up_report())


# The script

def run_script(*args, folder=ROOT):
    return subprocess.run([sys.executable, str(ROOT / "compare.py"), *map(str, args)],
                          cwd=folder, capture_output=True, text=True, encoding="utf-8")


def test_the_script_writes_the_comparison_for_the_documented_example(tmp_path):
    report, out = tmp_path / "report.json", tmp_path / "new" / "comparison.json"
    report.write_text(json.dumps(made_up_report([crossing("entry", 1, 4)])), encoding="utf-8")
    done = run_script("--report", report, "--hand-count", ROOT / "examples" / "hand_count.csv", "--out", out)
    assert done.returncode == 0, done.stderr
    assert b"\r" not in out.read_bytes()
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["entries"]["matched"] == 1
    assert result["left_out"] == []


def test_the_comparison_is_saved_beside_its_report(tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "outputs").mkdir()
    published = tmp_path / "results" / "comparison.json"
    published.write_text("the published one", encoding="utf-8")
    (tmp_path / "results" / "hand_count.csv").write_text(f"{IN_MINUTE}\nentry,1,4,,\n", encoding="utf-8")
    report = json.dumps(made_up_report([crossing("entry", 1, 4)]))
    for folder in ("results", "outputs"):
        (tmp_path / folder / "report.json").write_text(report, encoding="utf-8")
    config = ROOT / "configs" / "meva-cafe.yaml"

    done = run_script("--config", config, "--report", "outputs/report.json", folder=tmp_path)
    assert done.returncode == 0, done.stderr
    assert json.loads((tmp_path / "outputs" / "comparison.json").read_text(encoding="utf-8"))["entries"]["matched"] == 1
    assert published.read_text(encoding="utf-8") == "the published one"

    done = run_script("--config", config, folder=tmp_path)
    assert done.returncode == 0, done.stderr
    assert json.loads(published.read_text(encoding="utf-8"))["entries"]["matched"] == 1


def test_the_script_says_what_to_do_when_a_file_is_missing(tmp_path):
    report = tmp_path / "report.json"
    done = run_script("--report", report, "--out", tmp_path / "out.json")
    assert done.returncode != 0 and "report.py" in done.stderr and "Traceback" not in done.stderr
    report.write_text(json.dumps(made_up_report()), encoding="utf-8")
    done = run_script("--report", report, "--hand-count", tmp_path / "none.csv", "--out", tmp_path / "out.json")
    assert done.returncode != 0 and "examples/README.md" in done.stderr and "Traceback" not in done.stderr
