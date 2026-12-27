"""Reading the chosen part of the clip, and saving videos."""
from __future__ import annotations

import subprocess
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

import cv2


def video_info(path: str) -> dict:
    """Size and frame rate of a video, or a clear message if it cannot be opened."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {path}. See data/README.md for how to get the clip.")
    info = {
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        "fps": cap.get(cv2.CAP_PROP_FPS) or 25.0,
    }
    cap.release()
    return info


def read_frames(path: str, start_s: float, count: int) -> Iterator:
    """Return `count` frames starting at `start_s`. Stops with a message if the video is too short.

    Earlier frames are skipped one by one, because jumping straight to a time can land on the
    wrong frame in some videos. They are skipped by this call, before the first frame is asked for.
    """
    skip = round(start_s * video_info(path)["fps"])
    cap = cv2.VideoCapture(path)
    for _ in range(skip):
        cap.grab()
    return _read(cap, path, start_s, count)


def _read(cap: cv2.VideoCapture, path: str, start_s: float, count: int) -> Iterator:
    try:
        for done in range(count):
            ok, frame = cap.read()
            if not ok:
                raise SystemExit(f"{path} ended after {done} of the {count} frames wanted from {start_s} s.")
            yield frame
    finally:
        cap.release()


def save_video(path: Path, width: int, height: int, fps: float, quality: int, cores: int) -> subprocess.Popen:
    """Start ffmpeg, which takes the frames one by one. The colours are marked so players agree.

    `quality` is ffmpeg's crf: lower looks better and makes a larger file.
    """
    # As a fraction, such as 30000/1001, because a rounded number would not read back the same.
    rate = Fraction(fps).limit_denominator(1_000_000)
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{width}x{height}", "-r", str(rate), "-i", "-", "-an",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", str(quality),
         "-preset", "medium", "-threads", str(cores), "-pix_fmt", "yuv420p", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-movflags", "+faststart", str(path)],
        stdin=subprocess.PIPE)
