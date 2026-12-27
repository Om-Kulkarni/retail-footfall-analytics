import pytest

from footfall.reps import count_reps, joint_angle


def test_right_angle_and_straight_line():
    assert joint_angle((0, 1), (0, 0), (1, 0)) == pytest.approx(90.0)
    assert joint_angle((-1, 0), (0, 0), (1, 0)) == pytest.approx(180.0)


def test_zero_length_segment_is_an_error():
    with pytest.raises(ValueError):
        joint_angle((0, 0), (0, 0), (1, 0))


def test_counts_full_reps_only():
    # three clean squats: 170 -> 80 -> 170
    series = [170, 150, 100, 80, 100, 150, 170] * 3
    assert count_reps(series, low=90, high=160) == 3


def test_half_rep_does_not_count():
    assert count_reps([170, 120, 100, 120, 170], low=90, high=160) == 0


def test_noise_around_the_threshold_does_not_add_reps():
    series = [170, 85, 95, 85, 95, 85, 170]
    assert count_reps(series, low=90, high=160) == 1


def test_bad_thresholds():
    with pytest.raises(ValueError):
        count_reps([1, 2, 3], low=100, high=100)
