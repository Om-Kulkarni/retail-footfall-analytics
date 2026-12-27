"""Rep counting from a joint-angle signal (stretch goal: fitness and pose jobs).

The pose model is the part that still has to be wired in (MediaPipe or ultralytics pose).
This module is the logic that sits behind it: angle maths plus a hysteresis counter that
does not count noise around a threshold as extra reps.
"""
from __future__ import annotations

import math


def joint_angle(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    """Angle at b in degrees, between the segments b->a and b->c. Range 0 to 180."""
    v1 = (a[0] - b[0], a[1] - b[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        raise ValueError("zero-length segment")
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def count_reps(angles: list[float], low: float, high: float) -> int:
    """Count reps in an angle series, for example knee angle in a squat.

    A rep is one trip down below `low` and back up above `high`. Values between the two
    thresholds change nothing, which is what stops jitter from adding reps.
    """
    if low >= high:
        raise ValueError("low must be smaller than high")
    reps = 0
    went_low = False
    for angle in angles:
        if angle <= low:
            went_low = True
        elif angle >= high and went_low:
            reps += 1
            went_low = False
    return reps
