import pytest

from footfall.analytics import (
    count_line_crossings,
    summarize_visits,
    unique_people,
    zone_dwell,
)

A, B = (0.0, 100.0), (200.0, 100.0)
SQUARE = [(0.0, 0.0), (50.0, 0.0), (50.0, 50.0), (0.0, 50.0)]


def walk(x, y_start, y_end, f_start, steps):
    """A straight vertical walk: list of (frame, x, y)."""
    return [
        (f_start + i, x, y_start + (y_end - y_start) * i / (steps - 1))
        for i in range(steps)
    ]


def test_in_and_out_counts():
    tracks = {
        1: walk(50, 80, 120, 0, 10),    # crosses downward: in
        2: walk(80, 120, 80, 0, 10),    # crosses upward: out
        3: walk(120, 10, 40, 0, 10),    # never reaches the line
    }
    result = count_line_crossings(tracks, A, B)
    assert (result.in_count, result.out_count) == (1, 1)
    assert {e[1] for e in result.events} == {1, 2}


def test_jitter_on_the_line_counts_once():
    # one track bouncing across the line every frame
    pts = [(f, 100.0, 99.0 if f % 2 == 0 else 101.0) for f in range(10)]
    result = count_line_crossings({7: pts}, A, B, cooldown_frames=15)
    assert result.in_count + result.out_count == 1


def test_cooldown_expires():
    pts = [(0, 100.0, 90.0), (1, 100.0, 110.0), (40, 100.0, 90.0)]
    result = count_line_crossings({1: pts}, A, B, cooldown_frames=15, max_step_gap=50)
    assert (result.in_count, result.out_count) == (1, 1)


def test_long_gap_is_treated_as_id_switch_not_a_crossing():
    pts = [(0, 100.0, 90.0), (200, 100.0, 110.0)]
    result = count_line_crossings({1: pts}, A, B, max_step_gap=30)
    assert result.in_count + result.out_count == 0


def test_zone_dwell_seconds_and_filter():
    stay = [(f, 25.0, 25.0) for f in range(50)]            # 50 frames inside at 25 fps = 2 s
    pass_by = [(f, 25.0, 25.0) for f in range(5)]          # 0.2 s, below the 1 s minimum
    visits = zone_dwell({1: stay, 2: pass_by}, SQUARE, "counter", fps=25, min_dwell_s=1.0)
    assert len(visits) == 1
    assert visits[0].track_id == 1
    assert visits[0].seconds == pytest.approx(2.0)


def test_zone_dwell_merges_short_dropouts_but_splits_long_ones():
    inside = [(f, 25.0, 25.0) for f in range(0, 30)]
    short_gap = inside + [(f, 25.0, 25.0) for f in range(35, 60)]   # 5 frame dropout
    long_gap = inside + [(f, 25.0, 25.0) for f in range(80, 110)]   # 50 frame dropout
    merged = zone_dwell({1: short_gap}, SQUARE, "z", fps=25, min_dwell_s=1.0, max_gap_frames=10)
    split = zone_dwell({1: long_gap}, SQUARE, "z", fps=25, min_dwell_s=1.0, max_gap_frames=10)
    assert len(merged) == 1
    assert len(split) == 2


def test_zone_dwell_leaving_and_returning_is_two_visits():
    pts = [(f, 25.0, 25.0) for f in range(30)]
    pts += [(f, 120.0, 120.0) for f in range(30, 60)]      # outside
    pts += [(f, 25.0, 25.0) for f in range(60, 90)]
    visits = zone_dwell({1: pts}, SQUARE, "z", fps=25, min_dwell_s=1.0, max_gap_frames=10)
    assert len(visits) == 2


def test_zone_dwell_rejects_bad_fps():
    with pytest.raises(ValueError):
        zone_dwell({}, SQUARE, "z", fps=0)


def test_summary_and_empty_summary():
    assert summarize_visits([])["visits"] == 0
    visits = zone_dwell(
        {1: [(f, 25.0, 25.0) for f in range(50)], 2: [(f, 25.0, 25.0) for f in range(100)]},
        SQUARE, "z", fps=25, min_dwell_s=1.0,
    )
    s = summarize_visits(visits)
    assert s["visits"] == 2 and s["unique_visitors"] == 2
    assert s["max_s"] == pytest.approx(4.0)


def test_unique_people_ignores_flicker_tracks():
    tracks = {1: [(f, 0.0, 0.0) for f in range(30)], 2: [(0, 0.0, 0.0)] * 3}
    assert unique_people(tracks, min_frames=15) == 1
