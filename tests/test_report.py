"""End-to-end check of tracks.csv -> KPIs with synthetic tracks, no video or model needed."""
from footfall.io import read_tracks, write_tracks
from footfall.report import build_report

W, H, FPS = 1000, 500, 25


def box(frame, tid, foot_x, foot_y):
    return {"frame": frame, "track_id": tid, "x1": foot_x - 20, "y1": foot_y - 100,
            "x2": foot_x + 20, "y2": foot_y, "conf": 0.9}


def make_cfg(tracks_path):
    return {
        "tracks_out": str(tracks_path),
        "line": {"a": [0.1, 0.6], "b": [0.9, 0.6], "cooldown_frames": 15},
        "zones": {"counter": {"polygon": [[0.6, 0.1], [0.95, 0.1], [0.95, 0.5], [0.6, 0.5]]}},
        "dwell": {"min_dwell_s": 1.0, "max_gap_frames": 10},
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
    write_tracks(rows, path, {"video": "synthetic", "width": W, "height": H, "fps": FPS, "frames": 50})

    tracks = read_tracks(path)
    assert set(tracks) == {1, 2}
    assert tracks[2][0] == (0, 800.0, 200.0)   # foot point is the bottom centre of the box

    report = build_report(make_cfg(path))
    assert report["line"] == {"in": 1, "out": 0}
    assert report["zones"]["counter"]["visits"] == 1
    assert report["zones"]["counter"]["max_s"] == 2.0
    assert report["tracks"] == 2
