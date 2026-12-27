"""Who gets a marker in the annotated video, and where their label goes, with made-up tracks."""
from footfall.analytics import Position
from footfall.markers import Box, markers_by_frame, place_labels

CLIP = {"width": 1000, "height": 500, "fps": 10, "frames": 60}
SETTINGS = {
    "no_marker_areas": {"sofa": [[0.1, 0.2], [0.3, 0.6]]},   # x 100 to 300, y 100 to 300
    "steady_s": 1.0, "smooth_s": 0.0, "fill_gap_s": 0.5, "min_marker_s": 0.5,
}


def still(frames, x1, y1, x2, y2):
    return [Position(f, x1, y1, x2, y2) for f in frames]


def shown(tracks, **changes):
    """Track ID -> frames in which it has a marker."""
    result = {}
    for frame, boxes in enumerate(markers_by_frame(tracks, CLIP, SETTINGS | changes)):
        for track_id in boxes:
            result.setdefault(track_id, []).append(frame)
    return result


def test_someone_sitting_has_no_marker_and_everyone_else_has():
    sitting, standing = still(range(60), 150, 150, 250, 280), still(range(60), 600, 100, 700, 400)
    assert shown({1: sitting, 2: standing}) == {2: list(range(60))}


def test_people_in_front_of_and_behind_a_seat_keep_their_marker():
    in_front = still(range(60), 150, 150, 250, 450)
    behind = still(range(60), 150, 60, 250, 280)
    assert set(shown({1: in_front, 2: behind})) == {1, 2}


def test_someone_who_gets_up_gets_a_marker():
    up = still(range(30), 150, 150, 250, 280) + still(range(30, 60), 500, 100, 600, 400)
    assert shown({1: up})[1] == list(range(30, 60))


def test_a_box_that_jumps_for_a_moment_does_not_make_the_marker_flicker():
    sitting = still(range(60), 150, 150, 250, 280)
    sitting[30] = Position(30, 150, 150, 250, 320)
    standing = still(range(60), 150, 150, 250, 450)
    standing[30] = Position(30, 150, 150, 250, 280)
    assert shown({1: sitting, 2: standing}) == {2: list(range(60))}


def test_short_gaps_are_filled_and_long_ones_are_not():
    seen = [f for f in range(40) if not 10 <= f < 14 and not 20 <= f < 30]
    boxes = [Position(f, 500 + f, 100, 600 + f, 400) for f in seen]
    assert shown({1: boxes})[1] == [*range(20), *range(30, 40)]
    assert markers_by_frame({1: boxes}, CLIP, SETTINGS)[12][1] == Box(512, 100, 612, 400)


def test_a_box_seen_only_for_a_moment_gets_no_marker():
    assert shown({1: still(range(10, 14), 500, 100, 600, 400)}) == {}
    assert shown({1: still(range(10, 15), 500, 100, 600, 400)}) == {1: list(range(10, 15))}


def test_smoothing_evens_out_jitter_without_lagging_behind():
    boxes = [Position(f, 300 + 5 * f + (-1) ** f * 3, 100, 400 + 5 * f, 400) for f in range(60)]
    x1 = [frame[1].x1 for frame in markers_by_frame({1: boxes}, CLIP, SETTINGS | {"smooth_s": 0.2})]
    assert all(abs(x1[f] - (300 + 5 * f)) < 1.01 for f in range(5, 55))


def overlap(a, b):
    return min(a.x2, b.x2) > max(a.x1, b.x1) and min(a.y2, b.y2) > max(a.y1, b.y1)


def placed(frames, taken=()):
    return place_labels(frames, lambda frame, track_id: (80, 20), Box(0, 0, 1000, 500), list(taken))


def test_a_label_sits_above_its_marker():
    label = placed([{1: Box(400, 100, 500, 400)}])[0][1]
    assert label.x1 == 410 and label.x2 == 490 and 70 < label.y2 < 100


def test_labels_do_not_cover_each_other_or_fixed_labels():
    crowd = {i: Box(400 + 15 * i, 100 + 5 * i, 500 + 15 * i, 400) for i in range(5)}
    fixed = Box(420, 60, 500, 90)
    labels = [*placed([crowd], [fixed])[0].values(), fixed]
    assert len(labels) == 6
    assert not any(overlap(a, b) for i, a in enumerate(labels) for b in labels[:i])


def test_labels_stay_inside_the_picture():
    label = placed([{1: Box(-5, 2, 40, 400)}])[0][1]
    assert label.x1 >= 0 and label.y1 >= 0


def test_a_label_does_not_jump_back_and_forth():
    """Two people a hair apart: which is nearer the camera changes in every frame."""
    frames = [{1: Box(400, 100, 500, 400 + f % 2), 2: Box(420, 100, 520, 400.5)} for f in range(20)]
    assert len({(round(labels[1].x1), round(labels[1].y1)) for labels in placed(frames)}) == 1


def test_a_label_moved_aside_goes_back_once_its_usual_place_has_been_free_for_a_while():
    alone = {1: Box(400, 100, 500, 400)}
    frames = [alone] * 5 + [{**alone, 0: Box(400, 100, 500, 400)}] * 5 + [alone] * 40
    # Track 0 arrives second, so it is the one that moves aside. Then track 1 leaves.
    frames = [{i: box for i, box in frame.items() if not (n >= 10 and i == 1)} | ({0: alone[1]} if n >= 10 else {})
              for n, frame in enumerate(frames)]
    tops = [round(labels[0].y1) for labels in placed(frames)[5:]]
    usual = round(placed([alone])[0][1].y1)
    assert usual not in tops[:20]          # not at once, in case someone is only passing
    assert tops[-1] == usual
    assert len(set(tops)) == 2             # one move, not several
