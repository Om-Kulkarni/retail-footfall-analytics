"""Which parts of each frame get blurred: tracks and settings in, areas out. No video needed."""
from footfall.analytics import Position
from footfall.blur import areas_to_blur, areas_with_people

SIZE = {"width": 1000, "height": 500, "fps": 10, "frames": 40}
SETTINGS = {
    "head_box_heights": 0.25,
    "head_box_widths": 0.5,
    "cut_off_box_heights": 0.4,
    "margin": 0.1,
    "steady_s": 0.0,
    "extend_s": 0.5,
}


def person(frames, x=400, y=100, w=100, h=400, dx=0):
    """A track of one box that moves `dx` pixels to the right per frame."""
    return [Position(f, x + dx * f, y, x + dx * f + w, y + h) for f in frames]


def blurred(tracks, frame, **changes):
    return areas_to_blur(tracks, SIZE, SETTINGS | changes)[frame]


def covers(areas, x, y):
    return any(a.x1 <= x <= a.x2 and a.y1 <= y <= a.y2 for a in areas)


def test_the_top_of_a_box_is_covered_across_its_whole_width():
    areas = blurred({1: person(range(40))}, 20)
    assert len(areas) == 1
    for x in (400, 450, 500):          # someone leaning has their head at one side of the box
        for y in (100, 199):
            assert covers(areas, x, y)
    assert not covers(areas, 450, 300)  # the body stays visible


def test_a_box_cut_short_is_covered_deeper_because_the_head_fills_more_of_it():
    areas = blurred({1: person(range(40), w=200, h=200)}, 20)
    assert covers(areas, 500, 199)
    assert not covers(areas, 500, 250)


def test_a_box_that_runs_off_the_bottom_of_the_frame_is_covered_deeper():
    areas = blurred({1: person(range(40), y=297, h=200)}, 20)   # the frame ends at 500
    assert covers(areas, 450, 376)
    assert not covers(areas, 450, 380)


def test_overlapping_people_are_both_covered():
    areas = blurred({1: person(range(40)), 2: person(range(40), x=440, y=130)}, 20)
    assert covers(areas, 410, 110) and covers(areas, 535, 225)


def test_a_gap_in_a_track_is_filled_along_the_way():
    seen = [f for f in range(40) if not 10 <= f <= 30]
    areas = blurred({1: person(seen, x=100, dx=10)}, 20)
    assert covers(areas, 300, 100) and covers(areas, 400, 199)
    assert not covers(areas, 200, 150)


def test_a_track_is_covered_a_little_before_it_starts_and_after_it_ends():
    tracks = {1: person(range(15, 25))}
    assert not blurred(tracks, 9) and blurred(tracks, 10)
    assert blurred(tracks, 29) and not blurred(tracks, 30)


def test_the_extra_cover_follows_someone_who_is_moving_and_someone_who_stops():
    tracks = {1: person(range(15, 25), dx=20)}   # x is 700 when first seen, 880 when last seen
    before, after = blurred(tracks, 10), blurred(tracks, 29)
    assert covers(before, 600, 150) and covers(before, 800, 150)   # still walking, or standing
    assert covers(after, 1080, 150) and covers(after, 880, 150)


def test_someone_seen_once_is_covered_before_and_after():
    tracks = {1: person([20])}
    assert blurred(tracks, 15) and blurred(tracks, 25)


def test_a_box_that_briefly_shrinks_or_jumps_does_not_uncover_the_head():
    boxes = person(range(40))
    boxes[20] = Position(20, 460, 100, 500, 500)
    assert covers(blurred({1: boxes}, 20, steady_s=0.1), 405, 150)


def test_times_are_in_seconds_so_the_frame_rate_does_not_matter():
    faster = SIZE | {"fps": 20, "frames": 80}
    areas = areas_to_blur({1: person(range(30, 50))}, faster, SETTINGS)
    assert not areas[19] and areas[20] and areas[59] and not areas[60]


def test_whole_people_are_covered_through_gaps_when_they_are_left_out_of_the_room_picture():
    seen = [f for f in range(5, 35) if f != 20]
    areas = areas_with_people({1: person(seen)}, SIZE, SETTINGS)
    for frame in (1, 5, 20, 38):
        assert covers(areas[frame], 450, 100) and covers(areas[frame], 450, 500)
