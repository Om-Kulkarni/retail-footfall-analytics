"""The report script: which tracks file it reads, where it saves, and what it says."""
import json
import subprocess
import sys
from pathlib import Path

import yaml

from footfall.io import write_tracks

ROOT = Path(__file__).parent.parent
SETTINGS = {
    "tracks": "results/tracks.csv",
    "tracks_out": "outputs/tracks.csv",
    "doors": {"door_1": {"a": [0.1, 0.6], "b": [0.9, 0.6]}},
    "counter_zone": [[0.0, 0.0], [0.01, 0.0], [0.01, 0.01]],
    "crossing": {"buffer_box_heights": 0.10, "max_gap_s": 1.0, "min_height_to_width": 2.2},
    "visit": {"min_s": 3.0, "max_absence_s": 2.0, "clip_edge_s": 2.0},
}


def save_tracks(path, people):
    """`people` tracks, each walking down through the door line."""
    rows = [{"frame": i, "track_id": tid, "x1": 480, "y1": 180 + 5 * i, "x2": 520, "y2": 280 + 5 * i, "conf": 0.9}
            for tid in range(people) for i in range(10)]
    write_tracks(rows, path, {"video": "made-up", "width": 1000, "height": 500, "fps": 25, "frames": 100})


def run_script(folder, *args):
    (folder / "settings.yaml").write_text(yaml.safe_dump(SETTINGS))
    return subprocess.run([sys.executable, str(ROOT / "report.py"), "--config", "settings.yaml", *args],
                          cwd=folder, capture_output=True, text=True)


def test_reads_the_published_tracks_and_says_only_where_the_report_went(tmp_path):
    save_tracks(tmp_path / "results/tracks.csv", people=3)

    done = run_script(tmp_path)

    assert json.loads((tmp_path / "results/report.json").read_text())["entries"] == 3
    assert done.stdout.replace("\\", "/") == "Report saved to results/report.json\n"
    assert done.stderr == ""


def test_other_tracks_get_their_own_report_beside_them(tmp_path):
    save_tracks(tmp_path / "results/tracks.csv", people=3)
    save_tracks(tmp_path / "outputs/tracks.csv", people=1)

    run_script(tmp_path, "--tracks", "outputs/tracks.csv")

    assert json.loads((tmp_path / "outputs/report.json").read_text())["entries"] == 1
    assert not (tmp_path / "results/report.json").exists()


def test_missing_tracks_give_a_clear_message(tmp_path):
    done = run_script(tmp_path)
    assert done.returncode != 0
    assert "Cannot find" in done.stderr and "track.py" in done.stderr
    assert "Traceback" not in done.stderr


def test_saved_files_have_the_same_bytes_on_every_operating_system(tmp_path):
    save_tracks(tmp_path / "results/tracks.csv", people=1)
    run_script(tmp_path)
    saved = sorted((tmp_path / "results").iterdir())
    assert [f.name for f in saved] == ["report.json", "tracks.csv", "tracks.meta.json"]
    for f in saved:
        assert b"\r" not in f.read_bytes()
        assert f.read_bytes().endswith(b"\n")
