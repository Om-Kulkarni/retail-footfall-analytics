"""Speed results: how a run is summed up, which run is published, and what is said about skipped rows."""
import pytest

from footfall.speed import best_setup, device_problem, differences, middle_run, summarise_run, to_markdown, without_paths


def test_a_run_is_summed_up_by_its_frame_times():
    # 20 frames: 1 ms, 2 ms ... 20 ms. They add up to 210 ms, so 20 frames take 0.21 s.
    run = summarise_run([float(ms) for ms in range(20, 0, -1)])

    assert run["fps"] == pytest.approx(95.238, abs=0.001)
    assert run["p50_ms"] == 10.0  # half the frames took this long or less
    assert run["p95_ms"] == 19.0  # 19 of the 20 frames took this long or less


def test_the_middle_run_is_the_one_with_the_middle_fps_kept_whole():
    slow = {"fps": 10.0, "p50_ms": 90.0, "p95_ms": 95.0}
    middle = {"fps": 20.0, "p50_ms": 55.0, "p95_ms": 300.0}
    fast = {"fps": 30.0, "p50_ms": 30.0, "p95_ms": 60.0}

    assert middle_run([middle, fast, slow]) == middle
    assert middle_run([fast, slow, middle]) == middle


def test_an_even_number_of_runs_has_no_middle():
    with pytest.raises(ValueError, match="odd"):
        middle_run([{"fps": 1.0}, {"fps": 2.0}])


def test_a_row_on_the_device_it_asked_for_has_no_problem():
    assert device_problem("gpu", "gpu") is None
    assert device_problem("cpu", "cpu") is None


def test_a_row_that_quietly_ran_on_the_cpu_is_a_problem_with_a_plain_reason():
    reason = device_problem("gpu", "cpu")

    assert "CPU" in reason and "graphics card" in reason
    assert "SETUP.md" in reason


def ok(setup, fps, **extra):
    return {"setup": setup, "status": "ok", "device": "cpu", "fps": fps, "p50_ms": 12.34, "p95_ms": 56.78, **extra}


def skipped(setup, reason="No graphics card was found."):
    return {"setup": setup, "status": "skipped", "reason": reason}


def test_the_best_setup_is_the_fastest_one_that_was_not_skipped():
    assert best_setup([ok("pytorch-cpu", 5.0), ok("onnx-cpu", 9.0), skipped("onnx-gpu")]) == "onnx-cpu"


def test_there_is_no_best_setup_when_every_row_was_skipped():
    assert best_setup([skipped("pytorch-gpu"), skipped("onnx-gpu")]) is None


def test_the_table_shows_the_device_used_and_never_a_number_for_a_skipped_row():
    table = to_markdown([
        ok("pytorch-cpu", 5.04, device="Some CPU"),
        skipped("onnx-gpu", "No graphics card was found."),
        ok("full-pipeline", 4.0, device="Some CPU", detector="pytorch-cpu"),
    ])

    assert table.splitlines() == [
        "| Setup | Ran on | FPS | p50 ms | p95 ms |",
        "|---|---|---|---|---|",
        "| Detection, PyTorch on CPU | Some CPU | 5.0 | 12.3 | 56.8 |",
        "| Detection, ONNX on GPU | skipped: No graphics card was found. | | | |",
        "| Full pipeline, PyTorch on CPU | Some CPU | 4.0 | 12.3 | 56.8 |",
    ]


def test_rows_alike_in_input_and_precision_have_no_differences():
    same = {"input_shape": [1, 3, 384, 640], "precision": "float32", "conf": 0.3}
    assert differences([ok("pytorch-cpu", 5.0, **same), ok("onnx-cpu", 9.0, **same), skipped("onnx-gpu")]) == []


def test_any_difference_between_rows_is_stated():
    rows = [
        ok("pytorch-cpu", 5.0, input_shape=[1, 3, 384, 640], precision="float32", conf=0.3),
        ok("onnx-cpu", 9.0, input_shape=[1, 3, 640, 640], precision="float32", conf=0.3),
    ]
    assert differences(rows) == ["input_shape differs: pytorch-cpu [1, 3, 384, 640], onnx-cpu [1, 3, 640, 640]"]


def test_folders_are_left_out_of_reasons_because_results_are_public():
    assert without_paths(r'Load of "D:\Some Folder\me\model.onnx" failed') == 'Load of "model.onnx" failed'
    assert without_paths("Load of /home/me/work/model.onnx failed") == "Load of model.onnx failed"
    assert without_paths("weights/yolo26s.onnx not found") == "weights/yolo26s.onnx not found"


def test_a_reason_cannot_break_the_table():
    row = to_markdown([skipped("onnx-gpu", "one | two\nthree")]).splitlines()[-1]
    assert row == "| Detection, ONNX on GPU | skipped: one / two three | | | |"


def test_a_different_number_of_cpu_threads_is_stated_but_not_for_rows_on_the_graphics_card():
    same = {"input_shape": [1, 3, 384, 640], "precision": "float32", "conf": 0.3}
    rows = [
        ok("pytorch-cpu", 5.0, cpu_threads=14, **same),
        ok("onnx-cpu", 9.0, cpu_threads=8, **same),
        ok("onnx-gpu", 90.0, cpu_threads=None, **same),
    ]
    assert differences(rows) == ["cpu_threads differs: pytorch-cpu 14, onnx-cpu 8"]
