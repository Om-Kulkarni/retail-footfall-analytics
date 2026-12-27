"""What the demo video shows and when, with made-up reports. Needs no video or image packages."""
from itertools import groupby

import pytest

from footfall.demo import comparison_problem, gif_frames, page_position, storyboard

CFG = {"doors": {"door_1": {"a": [0.6, 0.4], "b": [0.8, 0.5]}, "door_2": {"a": [0.3, 0.3], "b": [0.4, 0.3]}},
       "visit": {"min_s": 3.0}}
CLIP = {"width": 1920, "height": 1080, "fps": 30, "frames": 1800}


def crossing(time_s, direction="entry", door="door_1", track_id=1):
    return {"door": door, "direction": direction, "time_s": time_s, "track_id": track_id}


def visit(start_s, end_s, cut_start=False, cut_end=False, track_id=9):
    return {"start_s": start_s, "end_s": end_s, "length_s": round(end_s - start_s, 2),
            "cut_off": cut_start or cut_end, "cut_off_start": cut_start, "cut_off_end": cut_end, "track_id": track_id}


def report(events=(), visits=()):
    count = {d: sum(e["direction"] == d for e in events) for d in ("entry", "exit")}
    return {"events": list(events), "visits": list(visits), "duration_s": 60.0,
            "entries": count["entry"], "exits": count["exit"], "counter_visits": len(visits)}


REPORTS = {
    "an entry and a full visit": report([crossing(20.0)], [visit(25.0, 45.0)]),
    "nothing at all": report(),
    "no entries": report([crossing(20.0, "exit")], [visit(25.0, 45.0)]),
    "no visits": report([crossing(20.0)]),
    "only cut-off visits": report([crossing(20.0)], [visit(0.0, 8.0, cut_start=True), visit(50.0, 59.97, cut_end=True)]),
    "one visit all minute": report([], [visit(0.0, 59.97, cut_start=True, cut_end=True)]),
    "both at the same time": report([crossing(20.0)], [visit(5.0, 20.0)]),
    "almost together": report([crossing(20.0)], [visit(5.0, 20.4)]),
    "at the very start and end": report([crossing(0.0)], [visit(50.0, 59.9)]),
}
every_report = pytest.mark.parametrize("numbers", REPORTS.values(), ids=REPORTS)


def shots(numbers, part="annotated"):
    return [s for s in storyboard(numbers, CFG, CLIP) if s.part == part]


def paused(numbers):
    """The frame of each pause, and its caption."""
    return list(dict.fromkeys((s.source, s.caption) for s in shots(numbers) if s.speed == 0))


def seconds(shots_):
    return len(shots_) / 30


# The whole video

@every_report
def test_five_parts_in_order_with_the_agreed_lengths(numbers):
    board = storyboard(numbers, CFG, CLIP)
    parts = [(name, seconds(list(group))) for name, group in groupby(board, key=lambda s: s.part)]
    assert [name for name, _ in parts] == ["title", "original", "annotated", "dashboard", "hand count"]
    length = dict(parts)
    assert (length["title"], length["original"], length["dashboard"]) == (5, 5, 10)
    assert 35 <= length["annotated"] <= 45
    assert 5 <= length["hand count"] <= 10
    assert 60 <= seconds(board) <= 75


@every_report
def test_captions_stay_long_enough_to_read_at_three_words_a_second(numbers):
    for (_, caption), group in groupby(storyboard(numbers, CFG, CLIP), key=lambda s: (s.part, s.caption)):
        if caption:
            assert len(caption.split()) / 3 <= seconds(list(group)), caption


def test_the_original_plays_from_the_start_at_real_speed():
    assert [s.source for s in shots(REPORTS["nothing at all"], "original")] == list(range(150))
    assert {s.speed for s in shots(REPORTS["nothing at all"], "original")} == {1}


# The annotated part

@every_report
def test_the_whole_minute_is_shown_in_order_at_the_speed_it_says(numbers):
    annotated = shots(numbers)
    steps = [(b.source - a.source, a.speed) for a, b in zip(annotated, annotated[1:])]
    assert annotated[0].source == 0 and annotated[-1].source >= 1797
    assert all(0 <= step <= max(1, speed + 1) for step, speed in steps)
    for speed, group in groupby(annotated, key=lambda s: s.speed):
        group = list(group)
        moved = group[-1].source - group[0].source + 1
        assert speed == 0 and moved == 1 or abs(moved - speed * len(group)) <= max(speed, 1)


def test_slows_then_pauses_as_the_entry_counts():
    annotated = shots(REPORTS["no visits"])
    assert paused(REPORTS["no visits"]) == [(600, "An entry at door 1. The count goes up by one.")]
    slow = {s.source for s in annotated if s.speed == 0.5}
    assert min(slow) == 570 and max(slow) == 629


def test_the_entry_at_the_widest_door_is_chosen_and_the_earliest_of_those():
    numbers = report([crossing(5.0, door="door_2"), crossing(20.0), crossing(40.0), crossing(2.0, "exit")])
    assert [source for source, _ in paused(numbers)] == [600]


def test_the_longest_full_visit_is_chosen_and_paused_while_its_timer_still_shows():
    numbers = report([], [visit(0.0, 30.0, cut_start=True), visit(31.0, 35.0), visit(36.0, 48.0)])
    assert paused(numbers) == [(1439, "This counter visit ends after 12 s.")]


def test_with_only_cut_off_visits_the_longest_one_seen_to_end_or_start_is_used():
    assert paused(report([], [visit(0.0, 8.7, cut_start=True), visit(56.0, 59.97, cut_end=True)])) == [
        (260, "This counter visit lasted at least 8 s.")]
    assert paused(report([], [visit(30.0, 59.97, cut_end=True)])) == [
        (990, "After 3 s at the counter, a visit counts.")]


def test_nothing_to_pause_at_means_no_pause():
    assert paused(REPORTS["nothing at all"]) == []
    assert paused(REPORTS["no entries"]) == [(1349, "This counter visit ends after 20 s.")]


def test_moments_that_coincide_each_get_their_own_pause():
    assert [source for source, _ in paused(REPORTS["almost together"])] == [600, 611]
    assert len(paused(REPORTS["both at the same time"])) == 2


def test_cut_off_visits_are_explained_only_when_there_are_some():
    def said(numbers):
        return " ".join(dict.fromkeys(s.caption for s in shots(numbers)))
    assert "left out of the average" in said(REPORTS["only cut-off visits"])
    assert "average" not in said(REPORTS["an entry and a full visit"])
    assert "timer" not in said(REPORTS["no visits"])


# The GIF

def test_the_gif_shows_the_count_before_and_after_the_entry():
    frames = gif_frames(REPORTS["no visits"], CFG, CLIP)
    assert frames[0] < 600 - 30 and frames[-1] > 600 + 30
    assert frames == sorted(frames)


@pytest.mark.parametrize("numbers, moment", [
    (report([crossing(20.0, "exit")], [visit(25.0, 45.0)]), 600),
    (report([], [visit(25.0, 45.0)]), 840),            # a visit counts once it has lasted 3 s
    (report([crossing(0.5)]), 15), (report([crossing(59.9)]), 1797)])
def test_the_gif_falls_back_to_another_count_that_changes_and_stays_in_the_minute(numbers, moment):
    frames = gif_frames(numbers, CFG, CLIP)
    assert 0 <= frames[0] < moment <= frames[-1] <= 1799


def test_there_is_a_gif_even_when_nothing_happens():
    assert gif_frames(report(), CFG, CLIP)


# The dashboard

def test_the_page_starts_at_the_top_ends_at_the_bottom_and_never_goes_back():
    places = [page_position(n / 30) for n in range(300)]
    assert places[0] == 0 and places[-1] == 1
    assert places == sorted(places)
    assert places.count(0) >= 60 and places.count(0.5) >= 60 and places.count(1) >= 90   # still long enough to read


# The comparison must belong to the report

def comparison(numbers, matched):
    """A made-up comparison in which the first `matched` tool events were also counted by hand."""
    tool = [{"type": e["direction"], "door": e["door"], "start_s": e["time_s"], "end_s": None, "cut_off": False,
             "track_id": e["track_id"]} for e in numbers["events"]]
    tool += [{"type": "counter_visit", "door": None, "start_s": v["start_s"], "end_s": v["end_s"],
              "cut_off": v["cut_off"], "track_id": v["track_id"]} for v in numbers["visits"]]
    return {"matches": [{"hand": {}, "tool": e} for e in tool[:matched]], "false": tool[matched:], "missed": [],
            **{kind: {"hand": 0, "tool": numbers[kind], "matched": 0, "missed": 0, "false": 0}
               for kind in ("entries", "exits", "counter_visits")}}


@pytest.mark.parametrize("matched", [0, 1, 2])
def test_a_comparison_made_from_this_report_is_accepted(matched):
    numbers = REPORTS["an entry and a full visit"]
    assert comparison_problem(comparison(numbers, matched), numbers) is None


def test_a_comparison_made_from_another_report_is_refused_even_with_the_same_totals():
    numbers = REPORTS["an entry and a full visit"]
    other = report([crossing(21.0)], [visit(25.0, 45.0)])
    assert "different report" in comparison_problem(comparison(other, 1), numbers)
    assert "different report" in comparison_problem(comparison(report(), 0), numbers)


def test_a_file_that_is_not_a_comparison_is_refused():
    assert "not a comparison" in comparison_problem({"entries": 3}, report())
    assert "not a comparison" in comparison_problem([], report())
