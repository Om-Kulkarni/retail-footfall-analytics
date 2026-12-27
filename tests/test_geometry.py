from footfall.geometry import crossing_direction, point_in_polygon, segments_cross

A, B = (0.0, 10.0), (20.0, 10.0)  # horizontal line at y=10


def test_crossing_detected_both_ways():
    assert segments_cross((5, 5), (5, 15), A, B)
    assert segments_cross((5, 15), (5, 5), A, B)


def test_no_crossing_when_step_stays_on_one_side():
    assert not segments_cross((5, 2), (6, 8), A, B)


def test_no_crossing_when_step_misses_the_segment_ends():
    assert not segments_cross((30, 5), (30, 15), A, B)


def test_direction_labels():
    assert crossing_direction(A, B, (5, 5), (5, 15)) == "entry"
    assert crossing_direction(A, B, (5, 15), (5, 5)) == "exit"


def test_landing_on_the_line_counts_once():
    # lands exactly on the line, then continues: only one of the two steps may count
    first = segments_cross((5, 5), (5, 10), A, B)
    second = segments_cross((5, 10), (5, 15), A, B)
    assert first != second


def test_point_in_polygon():
    square = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert point_in_polygon((5, 5), square)
    assert not point_in_polygon((15, 5), square)
    assert not point_in_polygon((5, -1), square)
