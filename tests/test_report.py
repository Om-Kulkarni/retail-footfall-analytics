"""End-to-end check of a tracks file and settings -> report, with made-up tracks.
No video or model needed."""
from pathlib import Path

import pytest

from footfall.config import load_config
from footfall.io import read_tracks, write_tracks
from footfall.report import build_report

W, H, FPS = 1000, 500, 25
CAFE_SETTINGS = Path(__file__).parent.parent / "configs" / "meva-cafe.yaml"


def box(frame, tid, foot_x, foot_y):
    return {"frame": frame, "track_id": tid, "x1": foot_x - 20, "y1": foot_y - 100,
            "x2": foot_x + 20, "y2": foot_y, "conf": 0.9}


def save(rows, path, frames):
    write_tracks(rows, path, {"video": "synthetic", "width": W, "height": H, "fps": FPS, "frames": frames})


def make_cfg(tracks_path):
    return {
        "tracks_out": str(tracks_path),
        "doors": {"door_1": {"a": [0.1, 0.6], "b": [0.9, 0.6]}},
        "counter_zone": [[0.6, 0.1], [0.95, 0.1], [0.95, 0.5], [0.6, 0.5]],
        "crossing": {"buffer_box_heights": 0.10, "max_gap_s": 1.0, "min_height_to_width": 2.2},
        "visit": {"min_s": 1.0, "max_absence_s": 0.4},
    }


def test_round_trip_and_report(tmp_path):
    rows = []
    # person 1 walks in through the line (y from 250 to 350, line at y=300)
    for i in range(20):
        rows.append(box(i, 1, 500, 250 + i * 5))
    # person 2 stands at the counter for 2 seconds (50 frames)
    for i in range(50):
        rows.append(box(i, 2, 800, 200))
    path = tmp_path / "tracks.csv"
    save(rows, path, frames=50)

    tracks = read_tracks(path)
    assert set(tracks) == {1, 2}
    assert tracks[2][0] == (0, 780.0, 100.0, 820.0, 200.0)   # the whole box
    assert tracks[2][0].foot == (800.0, 200.0)              # its bottom centre

    report = build_report(make_cfg(path))
    assert report["doors"] == {"door_1": {"entries": 1, "exits": 0}}
    assert report["counter"]["visits"] == 1
    assert report["counter"]["max_s"] == 2.0
    assert report["tracks"] == 2


# A spot on each door line, as fractions of the frame
@pytest.mark.parametrize("door, x, y", [
    ("door_1", 0.72, 0.477),
    ("door_2", 0.515, 0.349),
    ("door_3", 0.372, 0.308),
])
def test_walking_down_through_a_cafe_door_is_an_entry_at_that_door_only(tmp_path, door, x, y):
    cfg = load_config(CAFE_SETTINGS)
    cfg["tracks_out"] = str(tmp_path / "tracks.csv")
    save([box(i, 1, x * W, y * H - 20 + 2 * i + 0.5) for i in range(21)], cfg["tracks_out"], frames=21)

    doors = build_report(cfg)["doors"]

    assert doors.pop(door) == {"entries": 1, "exits": 0}
    assert list(doors.values()) == [{"entries": 0, "exits": 0}] * 2


def test_standing_at_the_cafe_counter_for_four_seconds_is_a_visit(tmp_path):
    cfg = load_config(CAFE_SETTINGS)
    cfg["tracks_out"] = str(tmp_path / "tracks.csv")
    save([box(i, 1, 0.30 * W, 0.90 * H) for i in range(4 * FPS)], cfg["tracks_out"], frames=300)

    assert build_report(cfg)["counter"]["visits"] == 1
