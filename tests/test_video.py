"""Saving a video and reading its details back. Skipped where ffmpeg or OpenCV is not installed."""
import shutil

import pytest

pytest.importorskip("cv2")
from footfall.video import save_video, video_info  # noqa: E402


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
@pytest.mark.parametrize("fps", [30.0, 25.0, 12.5, 29.97, 30000 / 1001, 24000 / 1001, 60000 / 1001])
def test_a_saved_video_has_exactly_the_frame_rate_it_was_given(tmp_path, fps):
    ffmpeg = save_video(tmp_path / "made-up.mp4", 64, 48, fps, quality=30, cores=1)
    ffmpeg.communicate(bytes(64 * 48 * 3) * 10)
    assert ffmpeg.returncode == 0
    assert video_info(str(tmp_path / "made-up.mp4")) == {"width": 64, "height": 48, "fps": fps}
