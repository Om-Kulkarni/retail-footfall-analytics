import pytest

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


CAFE_ZONE = [(180, 1000), (180, 840), (224, 746), (375, 746), (375, 1000)]   # reaches the bottom of a 1000 px picture


@pytest.mark.parametrize("p", [
    (300, 1000),                # on the bottom edge
    (180, 900), (375, 900),     # on the left and right edges
    (300, 746),                 # on the top edge
    (202, 793),                 # on the sloping edge
    (180, 1000), (375, 1000), (224, 746),   # corners
])
def test_the_edge_of_a_zone_is_inside(p):
    assert point_in_polygon(p, CAFE_ZONE)
    assert point_in_polygon(p, CAFE_ZONE[::-1])


@pytest.mark.parametrize("p", [
    (300, 1000.1),              # below the picture
    (179.9, 1000), (375.1, 1000), (100, 1000),   # level with the bottom edge, but beside it
    (179.9, 900), (375.1, 900), (300, 745.9),
    (100, 746), (400, 746),     # level with the top edge
    (180, 746), (180, 839.9),   # in the corner cut off by the sloping edge
])
def test_just_past_the_edge_of_a_zone_is_outside(p):
    assert not point_in_polygon(p, CAFE_ZONE)
    assert not point_in_polygon(p, CAFE_ZONE[::-1])
