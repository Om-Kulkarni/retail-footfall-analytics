"""The published results can be made again, exactly, from the published tracks and hand count."""
import hashlib
import json
from pathlib import Path

from footfall.compare import build_comparison
from footfall.config import load_config
from footfall.io import write_json
from footfall.report import build_report

ROOT = Path(__file__).parents[1]
RESULTS = ROOT / "results"


def published(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def settings():
    cfg = load_config(ROOT / "configs/meva-cafe.yaml")
    cfg["tracks"] = str(RESULTS / "tracks.csv")
    return cfg


def test_the_published_tracks_give_exactly_the_published_report(tmp_path):
    write_json(build_report(settings()), tmp_path / "report.json")
    assert (tmp_path / "report.json").read_bytes() == (RESULTS / "report.json").read_bytes()


def test_the_published_counts():
    report = published("report.json")
    assert (report["entries"], report["exits"], report["counter_visits"]) == (2, 4, 3)


def test_the_report_and_tracks_have_not_changed_since_the_first_run():
    for name, fingerprint in published("first-run.json")["sha256"].items():
        if name.startswith("results/"):
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == fingerprint, name


def test_the_published_hand_count_gives_exactly_the_published_comparison(tmp_path):
    comparison = build_comparison(settings(), published("report.json"), RESULTS / "hand_count.csv")
    write_json(comparison, tmp_path / "comparison.json")
    assert (tmp_path / "comparison.json").read_bytes() == (RESULTS / "comparison.json").read_bytes()


def test_the_published_files_have_the_same_line_endings_on_every_system():
    for file in (f for f in RESULTS.iterdir() if f.suffix in (".json", ".csv")):
        assert b"\r" not in file.read_bytes(), file.name
