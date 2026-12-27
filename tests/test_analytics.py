import pytest

from footfall.analytics import (
    Position,
    summarize_visits,
    zone_dwell,
)

SQUARE = [(0.0, 0.0), (50.0, 0.0), (50.0, 50.0), (0.0, 50.0)]


def at(frame, x, y):
    """A person 100 px tall with their feet at (x, y)."""
    return Position(frame, x - 20, y - 100, x + 20, y)


def test_zone_dwell_seconds_and_filter():
    stay = [at(f, 25.0, 25.0) for f in range(50)]            # 50 frames inside at 25 fps = 2 s
    pass_by = [at(f, 25.0, 25.0) for f in range(5)]          # 0.2 s, below the 1 s minimum
    visits = zone_dwell({1: stay, 2: pass_by}, SQUARE, "counter", fps=25, min_dwell_s=1.0)
    assert len(visits) == 1
    assert visits[0].track_id == 1
    assert visits[0].seconds == pytest.approx(2.0)


def test_zone_dwell_merges_short_dropouts_but_splits_long_ones():
    inside = [at(f, 25.0, 25.0) for f in range(0, 30)]
    short_gap = inside + [at(f, 25.0, 25.0) for f in range(35, 60)]   # 5 frame dropout
    long_gap = inside + [at(f, 25.0, 25.0) for f in range(80, 110)]   # 50 frame dropout
    merged = zone_dwell({1: short_gap}, SQUARE, "z", fps=25, min_dwell_s=1.0, max_gap_frames=10)
    split = zone_dwell({1: long_gap}, SQUARE, "z", fps=25, min_dwell_s=1.0, max_gap_frames=10)
    assert len(merged) == 1
    assert len(split) == 2


def test_zone_dwell_leaving_and_returning_is_two_visits():
    pts = [at(f, 25.0, 25.0) for f in range(30)]
    pts += [at(f, 120.0, 120.0) for f in range(30, 60)]      # outside
    pts += [at(f, 25.0, 25.0) for f in range(60, 90)]
    visits = zone_dwell({1: pts}, SQUARE, "z", fps=25, min_dwell_s=1.0, max_gap_frames=10)
    assert len(visits) == 2


def test_zone_dwell_rejects_bad_fps():
    with pytest.raises(ValueError):
        zone_dwell({}, SQUARE, "z", fps=0)


def test_summary_and_empty_summary():
    assert summarize_visits([])["visits"] == 0
    visits = zone_dwell(
        {1: [at(f, 25.0, 25.0) for f in range(50)], 2: [at(f, 25.0, 25.0) for f in range(100)]},
        SQUARE, "z", fps=25, min_dwell_s=1.0,
    )
    s = summarize_visits(visits)
    assert s["visits"] == 2
    assert s["max_s"] == pytest.approx(4.0)
