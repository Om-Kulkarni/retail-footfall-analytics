"""Counter visits: made-up tracks and settings in, report out.

Unless a test says otherwise, the picture is 1000 x 500 at 25 frames per second and the clip
lasts 1501 frames, so its last frame is at 60 s. The counter zone runs from x=400 to x=600 and
from y=350 to the bottom of the picture. A stay from frame 500 to frame 575 lasts 3 seconds.
"""
from pathlib import Path

import pytest

from footfall.config import load_config
from footfall.io import write_tracks
from footfall.report import build_report

ZONE = [[0.4, 0.7], [0.6, 0.7], [0.6, 1.0], [0.4, 1.0]]
CAFE_SETTINGS = Path(__file__).parent.parent / "configs" / "meva-cafe.yaml"
IN, OUT = (500, 400), (300, 400)
LAST = 1500


def stay(first, last, foot=IN):
    """Someone standing still, seen in every frame from first to last, both included."""
    x, y = foot
    return [{"frame": f, "x1": x - 20, "y1": y - 100, "x2": x + 20, "y2": y} for f in range(first, last + 1)]


@pytest.fixture
def report_for(tmp_path):
    def run(tracks, width=1000, height=500, fps=25, frames=LAST + 1, **settings):
        rows = [{"track_id": tid, "conf": 0.9, **p} for tid, positions in tracks.items() for p in positions]
        tracks_file = tmp_path / "tracks.csv"
        write_tracks(rows, tracks_file, {"video": "made-up", "width": width, "height": height,
                                         "fps": fps, "frames": frames})
        return build_report({
            "doors": {"door_1": {"a": [0.1, 0.1], "b": [0.2, 0.1]}},   # out of everyone's way
            "counter_zone": ZONE,
            "crossing": {"buffer_box_heights": 0.10, "max_gap_s": 1.0, "min_height_to_width": 2.2},
            "visit": {"min_s": 3.0, "max_absence_s": 2.0, "clip_edge_s": 2.0},
            **settings,
            "tracks": str(tracks_file),
        })
    return run


def spans(report):
    return [(v["start_s"], v["end_s"]) for v in report["visits"]]


def test_a_visit_is_listed_with_its_start_end_and_length(report_for):
    report = report_for({7: stay(400, 499, OUT) + stay(500, 600) + stay(601, 700, OUT)})
    assert report["counter_visits"] == 1
    assert report["average_visit_s"] == 4.0
    [visit] = report["visits"]
    assert (visit["track_id"], visit["start_s"], visit["end_s"], visit["length_s"]) == (7, 20.0, 24.0, 4.0)


def test_no_visits_gives_an_empty_list_and_no_average(report_for):
    for tracks in ({}, {1: stay(500, 700, OUT)}):
        report = report_for(tracks)
        assert (report["counter_visits"], report["average_visit_s"], report["visits"]) == (0, None, [])


def test_visits_are_in_time_order_and_averaged(report_for):
    report = report_for({1: stay(900, 1000), 2: stay(200, 400), 3: stay(300, 450)})   # 4, 8 and 6 s
    assert [v["track_id"] for v in report["visits"]] == [2, 3, 1]
    assert (report["counter_visits"], report["average_visit_s"]) == (3, 6.0)


# The 3 second minimum

@pytest.mark.parametrize("last, visits", [(574, 0), (575, 1), (576, 1)])
def test_a_visit_lasts_at_least_three_seconds(report_for, last, visits):
    assert report_for({1: stay(500, last)})["counter_visits"] == visits


def test_the_short_stays_of_two_tracks_are_not_added_together(report_for):
    assert report_for({1: stay(500, 550), 2: stay(551, 601)})["visits"] == []


# Absences. The person is last in the zone at frame 600; frame 650 is exactly 2 seconds later.

@pytest.mark.parametrize("seen_outside", [True, False])
@pytest.mark.parametrize("back_at, expected", [
    (649, [(20.0, 30.0)]),
    (650, [(20.0, 30.0)]),
    (651, [(20.0, 24.0), (26.04, 30.0)]),
])
def test_an_absence_of_up_to_two_seconds_stays_in_the_visit(report_for, seen_outside, back_at, expected):
    away = stay(601, back_at - 1, OUT) if seen_outside else []
    report = report_for({1: stay(500, 600) + away + stay(back_at, 750)})
    assert spans(report) == expected


def test_a_lost_track_and_time_outside_make_one_absence(report_for):
    # last in the zone at 600, lost, seen outside at 630, lost, back at 660
    report = report_for({1: stay(500, 600) + stay(630, 630, OUT) + stay(660, 760)})
    assert len(report["visits"]) == 2


def test_a_short_absence_counts_towards_the_length(report_for):
    # 1 s, away for 1.6 s, then 1 s more: 3.6 s in all
    report = report_for({1: stay(500, 525) + stay(526, 564, OUT) + stay(565, 590)})
    assert [v["length_s"] for v in report["visits"]] == [3.6]


def test_time_outside_after_the_last_moment_in_the_zone_is_not_part_of_the_visit(report_for):
    assert report_for({1: stay(500, 574) + stay(575, 700, OUT)})["visits"] == []


def test_short_stays_with_long_absences_between_are_not_visits(report_for):
    report = report_for({1: stay(500, 550) + stay(610, 660) + stay(720, 770)})
    assert report["visits"] == []


# Visits cut off by the clip. Frame 50 is exactly 2 seconds after the first frame, and frame 1450
# exactly 2 seconds before the last.

def cut_offs(report):
    for v in report["visits"]:
        assert v["cut_off"] == (v["cut_off_start"] or v["cut_off_end"])
    return [(v["cut_off_start"], v["cut_off_end"]) for v in report["visits"]]


@pytest.mark.parametrize("first, last, expected", [
    (0, 200, (True, False)),
    (49, 200, (True, False)),
    (50, 200, (True, False)),
    (51, 200, (False, False)),
    (1200, LAST, (False, True)),
    (1200, 1451, (False, True)),
    (1200, 1450, (False, True)),
    (1200, 1449, (False, False)),
    (0, LAST, (True, True)),
    (50, 1450, (True, True)),
])
def test_in_the_zone_within_two_seconds_of_the_clips_start_or_end_is_cut_off(report_for, first, last, expected):
    assert cut_offs(report_for({1: stay(first, last)})) == [expected]


def test_seen_outside_between_the_clips_start_or_end_and_the_visit_is_not_cut_off(report_for):
    assert cut_offs(report_for({1: stay(0, 0, OUT) + stay(30, 200)})) == [(False, False)]
    assert cut_offs(report_for({1: stay(1200, 1470) + stay(LAST, LAST, OUT)})) == [(False, False)]
    # outside at both ends of a track that spans the whole clip
    assert cut_offs(report_for({1: stay(0, 9, OUT) + stay(10, 1490) + stay(1491, LAST, OUT)})) == [(False, False)]


def test_another_track_seen_outside_makes_no_difference(report_for):
    assert cut_offs(report_for({1: stay(30, 200), 2: stay(0, 29, OUT)})) == [(True, False)]


def test_a_brief_absence_during_a_cut_off_visit_leaves_it_cut_off(report_for):
    # in the zone at the start and the end, stepping out for a second after and before
    report = report_for({
        1: stay(0, 20) + stay(21, 44, OUT) + stay(45, 200),
        2: stay(1300, 1455) + stay(1456, 1479, OUT) + stay(1480, LAST),
    })
    assert cut_offs(report) == [(True, False), (False, True)]
    assert spans(report) == [(0.0, 8.0), (52.0, 60.0)]


def test_in_the_zone_at_the_clips_edge_then_lost_before_the_visit_is_cut_off(report_for):
    # in the zone for half a second at the clip's edge, lost for 2.1 s, then a visit; and the same at the end
    assert cut_offs(report_for({1: stay(0, 12) + stay(65, 225)})) == [(True, False)]
    assert cut_offs(report_for({1: stay(1275, 1435) + stay(1488, LAST)})) == [(False, True)]


@pytest.mark.parametrize("outside", [13, 40, 64])
def test_seen_outside_between_the_clips_edge_and_the_visit_is_a_full_visit(report_for, outside):
    assert cut_offs(report_for({1: stay(0, 12) + stay(outside, outside, OUT) + stay(65, 225)})) == [(False, False)]
    late = stay(1275, 1435) + stay(LAST - outside, LAST - outside, OUT) + stay(1488, LAST)
    assert cut_offs(report_for({1: late})) == [(False, False)]


def test_only_being_seen_outside_separates_a_visit_from_the_clips_edge(report_for):
    lost = report_for({1: stay(0, 100) + stay(200, 300) + stay(1400, LAST)})
    assert cut_offs(lost) == [(True, True), (True, True), (True, True)]
    seen = report_for({1: stay(0, 100) + stay(150, 150, OUT) + stay(200, 300) + stay(350, 350, OUT) + stay(1400, LAST)})
    assert cut_offs(seen) == [(True, False), (False, False), (False, True)]


@pytest.mark.parametrize("first, last, visits", [
    (40, 114, 0),       # 2.96 s seen, though it would be 4.56 s from the clip's start
    (40, 115, 1),
    (1376, 1450, 0),    # the same at the end
    (1375, 1450, 1),
])
def test_a_cut_off_visit_needs_three_seconds_of_observed_time(report_for, first, last, visits):
    report = report_for({1: stay(first, last)})
    assert [v["length_s"] for v in report["visits"]] == [3.0] * visits


def test_cut_off_visits_are_counted_but_left_out_of_the_average(report_for):
    report = report_for({
        1: stay(0, 500),          # cut off at the start
        2: stay(600, 700),        # 4 s
        3: stay(800, 950),        # 6 s
        4: stay(1000, LAST),      # cut off at the end
    })
    assert (report["counter_visits"], report["average_visit_s"]) == (4, 5.0)


def test_no_average_when_every_visit_is_cut_off(report_for):
    report = report_for({1: stay(0, 500), 2: stay(1000, LAST), 3: stay(0, LAST)})
    assert (report["counter_visits"], report["average_visit_s"]) == (3, None)


# The café's own counter zone, in its real picture size

@pytest.mark.parametrize("x, y, visits", [
    (0.30, 0.90, 1),      # at the counter
    (0.30, 1.0, 1),       # so close that their feet are on the bottom edge of the picture
    (0.17, 0.90, 0),      # behind the counter
    (0.19, 0.78, 0),      # behind the sloping part of the counter
    (0.30, 0.73, 0),      # in the queue, further into the room
    (0.39, 0.90, 0),      # beside the zone
    (0.39, 1.0, 0),       # beside the zone, feet on the bottom edge
])
def test_only_standing_at_the_cafe_counter_is_a_visit(report_for, x, y, visits):
    cafe = load_config(CAFE_SETTINGS)
    report = report_for({1: stay(500, 700, (x * 1920, y * 1072))}, width=1920, height=1072,
                        counter_zone=cafe["counter_zone"], visit=cafe["visit"])
    assert report["counter_visits"] == visits


# Frame rate and resolution

@pytest.mark.parametrize("fps", [29.97, 30000 / 1001])
def test_limits_at_a_frame_rate_that_is_not_a_whole_number(report_for, fps):
    # 89 frames are 2.97 s and 90 are 3.003 s; 59 frames are 1.97 s and 60 are 2.002 s
    assert report_for({1: stay(500, 589)}, fps=fps)["visits"] == []
    assert [v["length_s"] for v in report_for({1: stay(500, 590)}, fps=fps)["visits"]] == [3.0]
    assert len(report_for({1: stay(500, 600) + stay(659, 760)}, fps=fps)["visits"]) == 1
    assert len(report_for({1: stay(500, 600) + stay(660, 760)}, fps=fps)["visits"]) == 2
    assert cut_offs(report_for({1: stay(59, 200)}, fps=fps)) == [(True, False)]
    assert cut_offs(report_for({1: stay(60, 200)}, fps=fps)) == [(False, False)]
    assert cut_offs(report_for({1: stay(1200, LAST - 59)}, fps=fps)) == [(False, True)]
    assert cut_offs(report_for({1: stay(1200, LAST - 60)}, fps=fps)) == [(False, False)]


def test_frame_rate_and_resolution_do_not_change_the_visits(report_for):
    def report(scale, fps):
        def seen(start_s, end_s, foot):
            return stay(start_s * fps, end_s * fps, (foot[0] * scale, foot[1] * scale))
        return report_for({
            1: seen(1, 5, IN) + seen(7, 9, IN) + seen(12, 16, IN),   # 2 s away, then 3 s away
            2: seen(20, 23, (500, 500)),                             # feet on the bottom edge
            3: seen(30, 32, IN),                                     # too short
            4: seen(50, 58, IN),
        }, width=1000 * scale, height=500 * scale, fps=fps, frames=60 * fps + 1)

    small, large = report(1, 10), report(2, 30)
    assert small["visits"] == large["visits"]
    assert spans(small) == [(1.0, 9.0), (12.0, 16.0), (20.0, 23.0), (50.0, 58.0)]
    assert cut_offs(small) == [(True, False), (True, False), (False, False), (False, True)]   # track 1 is lost, not outside
    assert small["average_visit_s"] == large["average_visit_s"] == 3.0
