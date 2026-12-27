"""Entries and exits by door: made-up tracks and settings in, report out.

Unless a test says otherwise, the picture is 1000 x 500 at 25 frames per second, there is one
door line at y=300 from x=100 to x=900 with the room below it, and people are 100 px tall. The
buffer is then 10 px, so a person is clear of the line above y=290 or below y=310.
"""
import pytest

from footfall.io import write_tracks
from footfall.report import build_report

DOOR = {"door_1": {"a": [0.1, 0.6], "b": [0.9, 0.6]}}


def person(frame, x, y, height=100, width=40):
    """One tracked position, given by where the feet are."""
    return {"frame": frame, "x1": x - width / 2, "y1": y - height, "x2": x + width / 2, "y2": y}


def path(*feet, start=0, step=1):
    """Positions `step` frames apart, one for each (x, y)."""
    return [person(start + i * step, x, y) for i, (x, y) in enumerate(feet)]


@pytest.fixture
def report_for(tmp_path):
    def run(tracks, doors=DOOR, width=1000, height=500, fps=25):
        rows = [{"track_id": tid, "conf": 0.9, **p} for tid, positions in tracks.items() for p in positions]
        tracks_file = tmp_path / "tracks.csv"
        write_tracks(rows, tracks_file, {"video": "made-up", "width": width, "height": height,
                                         "fps": fps, "frames": 1500})
        return build_report({
            "tracks_out": str(tracks_file),
            "doors": doors,
            "counter_zone": [[0.0, 0.0], [0.01, 0.0], [0.01, 0.01]],   # out of everyone's way
            "crossing": {"buffer_box_heights": 0.10, "max_gap_s": 1.0, "min_height_to_width": 2.2},
            "visit": {"min_s": 3.0, "max_absence_s": 2.0, "clip_edge_s": 2.0},
        })
    return run


def directions(report):
    return [e["direction"] for e in report["events"]]


def test_an_entry_and_an_exit_are_listed_and_totalled(report_for):
    report = report_for({
        7: path((500, 280), (500, 320), start=50),
        8: path((600, 320), (600, 280), start=100),
    })
    assert report["events"] == [
        {"door": "door_1", "direction": "entry", "time_s": 2.02, "track_id": 7},   # frame 50.5
        {"door": "door_1", "direction": "exit", "time_s": 4.02, "track_id": 8},
    ]
    assert (report["entries"], report["exits"]) == (1, 1)
    assert report["doors"] == {"door_1": {"entries": 1, "exits": 1}}
    assert report["tracks"] == 2


def test_nothing_is_called_unique(report_for):
    assert "unique" not in str(report_for({1: path((500, 280), (500, 320))}))


TWO_DOORS = {"left": {"a": [0.1, 0.6], "b": [0.4, 0.6]}, "right": {"a": [0.6, 0.6], "b": [0.9, 0.6]}}


def test_one_track_using_two_doors_counts_once_at_each(report_for):
    # in on the left, across the room, out on the right
    report = report_for({1: path((200, 280), (200, 320), (450, 340), (750, 320), (750, 280))}, TWO_DOORS)
    assert [(e["door"], e["direction"]) for e in report["events"]] == [("left", "entry"), ("right", "exit")]
    assert report["doors"] == {"left": {"entries": 1, "exits": 0}, "right": {"entries": 0, "exits": 1}}
    assert (report["entries"], report["exits"]) == (1, 1)


def test_events_are_in_time_order_across_doors(report_for):
    report = report_for({
        1: path((200, 280), (200, 320), start=60),
        2: path((750, 280), (750, 320), start=20),
    }, TWO_DOORS)
    assert [e["track_id"] for e in report["events"]] == [2, 1]


# The buffer on each side of the line

@pytest.mark.parametrize("ys", [
    (280, 295, 305, 295, 305, 295),        # hovering on the line, never clear on the far side
    (280, 295, 305, 295, 280),             # over the line, then back out the way they came
    (320, 305, 295, 305, 320),             # the same from inside
    (280, 295, 280),                       # into the buffer and back without reaching the line
    (280, 295, 305),                       # last seen in the buffer
    (280, 290, 300, 310),                  # stops exactly on the edge of the buffer
])
def test_not_getting_clear_on_the_other_side_is_nothing(report_for, ys):
    assert report_for({1: path(*[(500, y) for y in ys])})["events"] == []


def test_in_quickly_out_and_in_again_is_two_entries_and_one_exit(report_for):
    report = report_for({1: path(*[(500, y) for y in (280, 320, 280, 320)])})
    assert directions(report) == ["entry", "exit", "entry"]


def test_time_is_when_the_line_is_crossed_not_when_the_buffer_is_cleared(report_for):
    # crosses halfway between frames 1 and 2, clears the buffer at frame 5
    report = report_for({1: path(*[(500, y) for y in (280, 295, 305, 306, 307, 320)])})
    assert [e["time_s"] for e in report["events"]] == [0.06]


def test_hovering_before_going_in_is_one_entry_timed_at_the_last_crossing(report_for):
    report = report_for({1: path(*[(500, y) for y in (280, 295, 305, 295, 305, 320)])})
    assert directions(report) == ["entry"]
    assert report["events"][0]["time_s"] == 0.14   # frame 3.5


@pytest.mark.parametrize("ys", [
    (320, 330, 340),            # first seen well inside
    (295, 305, 320),            # first seen in the buffer, outside the line
    (305, 320),                 # first seen in the buffer, inside the line
])
def test_first_seen_inside_or_in_the_buffer_is_not_an_entry(report_for, ys):
    assert report_for({1: path(*[(500, y) for y in ys])})["events"] == []


def test_first_seen_inside_then_out_and_back_is_an_exit_and_an_entry(report_for):
    report = report_for({1: path(*[(500, y) for y in (320, 280, 320)])})
    assert directions(report) == ["exit", "entry"]


def test_buffer_follows_the_current_box_height(report_for):
    # The buffer is 10 px at first. The box then grows to 200 px, so 15 px past is not yet clear.
    growing = [person(0, 500, 285, 100), person(1, 500, 315, 200, 80)]
    assert report_for({1: growing})["events"] == []
    assert directions(report_for({1: growing + [person(2, 500, 321, 200, 80)]})) == ["entry"]
    # The other way round: 15 px before the line is still in the buffer of a 200 px box.
    shrinking = [person(0, 500, 285, 200, 80), person(1, 500, 315, 100)]
    assert report_for({1: shrinking})["events"] == []


def test_buffer_is_measured_at_right_angles_to_a_sloping_line(report_for):
    # A 45 degree line: 12 px straight down is only 8.5 px from it, 16 px is 11.3 px.
    sloping = {"door_1": {"a": [0.4, 0.4], "b": [0.6, 0.8]}}   # (400, 200) to (600, 400)
    assert report_for({1: path((500, 280), (500, 312))}, sloping)["events"] == []
    assert directions(report_for({1: path((500, 280), (500, 316))}, sloping)) == ["entry"]


# The ends of the line. It stops at x=900.

@pytest.mark.parametrize("feet", [
    [(950, 280), (950, 320)],                                    # straight past the end
    [(850, 280), (950, 280), (950, 320), (850, 320)],            # round the end to the other side
    [(850, 280), (950, 280), (950, 320), (850, 320),
     (950, 320), (950, 280), (850, 280)],                        # round the end and back again
    [(850, 280), (950, 295), (950, 305), (850, 305), (850, 295),
     (850, 305), (850, 320)],                                    # round the end, then hovering
    [(850, 280), (850, 305), (950, 305), (950, 295), (850, 280)],  # through, then back round
])
def test_going_past_the_end_of_the_line_is_nothing(report_for, feet):
    assert report_for({1: path(*feet)})["events"] == []


def test_round_the_end_then_back_through_the_door_is_only_an_exit(report_for):
    report = report_for({1: path((850, 280), (950, 280), (950, 320), (850, 320), (850, 280))})
    assert directions(report) == ["exit"]


# Losing the track. At 25 frames per second, 25 frames is exactly 1 second.

@pytest.mark.parametrize("last_y", [280, 295, 305])   # clear, in the buffer, just over the line
@pytest.mark.parametrize("gap, expected", [(24, ["entry"]), (25, ["entry"]), (26, [])])
def test_lost_during_a_crossing(report_for, last_y, gap, expected):
    seen = path((500, 270), (500, last_y))
    assert directions(report_for({1: seen + path((500, 320), (500, 330), start=1 + gap)})) == expected


def test_time_of_a_crossing_during_a_loss_is_where_the_straight_path_meets_the_line(report_for):
    # lost at frame 0, back at frame 20; the line is a quarter of the way
    report = report_for({1: [person(0, 500, 280), person(20, 500, 360)]})
    assert [e["time_s"] for e in report["events"]] == [0.2]


def test_back_in_the_buffer_after_a_long_loss_has_no_side_yet(report_for):
    seen = path((500, 270), (500, 280))
    assert report_for({1: seen + path((500, 295), (500, 305), (500, 320), start=40)})["events"] == []


def test_a_long_loss_only_forgets_the_side_until_the_track_is_clear_again(report_for):
    seen = path((500, 270), (500, 280))
    report = report_for({1: seen + path((500, 320), (500, 280), start=40)})
    assert directions(report) == ["exit"]


def test_several_short_losses_in_a_slow_crossing_still_count(report_for):
    report = report_for({1: path((500, 280), (500, 295), (500, 305), (500, 320), step=20)})
    assert directions(report) == ["entry"]


def test_lost_while_going_round_the_end_is_nothing(report_for):
    assert report_for({1: [person(0, 950, 280), person(20, 950, 320)]})["events"] == []


# Hidden feet. A box 40 px wide must be at least 88 px tall to be used.

def cut_short(frame, x, y, height=80):
    """Someone whose legs are hidden, so the box ends above their real feet."""
    return person(frame, x, y, height)


def test_boxes_cut_short_beside_a_line_are_nothing_but_a_full_box_counts(report_for):
    ys = (280, 320, 280, 320)
    assert report_for({1: [cut_short(i, 500, y) for i, y in enumerate(ys)]})["events"] == []
    report = report_for({
        1: [cut_short(i, 500, y) for i, y in enumerate(ys)],
        2: path((600, 280), (600, 320)),
    })
    assert [(e["track_id"], e["direction"]) for e in report["events"]] == [(2, "entry")]


def test_a_box_cut_short_for_a_moment_does_not_look_like_an_exit(report_for):
    # inside throughout; the box shrinks and its bottom edge jumps above the line and back
    inside = path((500, 320), (500, 320))
    assert report_for({1: inside + [cut_short(2, 500, 280)] + path((500, 320), start=3)})["events"] == []


@pytest.mark.parametrize("height, expected", [(87, []), (88, ["entry"])])
def test_the_limit_is_2_2_times_as_tall_as_wide(report_for, height, expected):
    report = report_for({1: [person(0, 500, 280, height), person(1, 500, 320, height)]})
    assert directions(report) == expected


@pytest.mark.parametrize("back_at, expected", [(24, ["entry"]), (25, ["entry"]), (26, [])])
def test_feet_hidden_during_a_crossing_is_treated_like_a_loss(report_for, back_at, expected):
    hidden = [cut_short(f, 500, 295) for f in range(1, back_at)]
    report = report_for({1: [person(0, 500, 280)] + hidden + [person(back_at, 500, 320)]})
    assert directions(report) == expected


def test_a_loss_and_hidden_feet_together_make_one_gap(report_for):
    # hidden at frame 15 between two losses: neither is over a second, but together they are
    report = report_for({1: [person(0, 500, 280), cut_short(15, 500, 295), person(30, 500, 320)]})
    assert report["events"] == []


def test_hidden_feet_do_not_affect_counter_visits(tmp_path):
    rows = [{"track_id": 1, "conf": 0.9, **cut_short(f, 500, 400)} for f in range(100)]
    write_tracks(rows, tmp_path / "tracks.csv", {"video": "made-up", "width": 1000, "height": 500,
                                                 "fps": 25, "frames": 1500})
    report = build_report({
        "tracks_out": str(tmp_path / "tracks.csv"), "doors": DOOR,
        "counter_zone": [[0.4, 0.7], [0.6, 0.7], [0.6, 0.9], [0.4, 0.9]],
        "crossing": {"buffer_box_heights": 0.10, "max_gap_s": 1.0, "min_height_to_width": 2.2},
        "visit": {"min_s": 3.0, "max_absence_s": 2.0, "clip_edge_s": 2.0},
    })
    assert report["counter"]["visits"] == 1


def test_frame_rate_and_resolution_do_not_change_the_events(report_for):
    def walk(scale, fps):
        """Down through the line in 2 s, lost for 0.8 s on the way, then back out in 1 s."""
        def y(t):
            return 260 + 40 * t if t <= 2 else 340 - 80 * (t - 2)
        times = [f / fps for f in range(3 * fps + 1)]
        return [person(round(t * fps), 500 * scale, y(t) * scale, 100 * scale, 40 * scale)
                for t in times if not 0.6 < t < 1.4]

    small = report_for({1: walk(1, 10)}, fps=10)
    large = report_for({1: walk(2, 30)}, fps=30, width=2000, height=1000)
    assert small["events"] == large["events"] == [
        {"door": "door_1", "direction": "entry", "time_s": 1.0, "track_id": 1},
        {"door": "door_1", "direction": "exit", "time_s": 2.5, "track_id": 1},
    ]
