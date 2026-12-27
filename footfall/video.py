"""Reading the chosen part of the clip."""
from __future__ import annotations

from collections.abc import Iterator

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
    """Yield `count` frames starting at `start_s`. Stops with a message if the video is too short.

    Earlier frames are skipped one by one, because jumping straight to a time can land on the
    wrong frame in some videos.
    """
    skip = round(start_s * video_info(path)["fps"])
    cap = cv2.VideoCapture(path)
    try:
        for _ in range(skip):
            cap.grab()
        for done in range(count):
            ok, frame = cap.read()
            if not ok:
                raise SystemExit(f"{path} ended after {done} of the {count} frames wanted from {start_s} s.")
            yield frame
    finally:
        cap.release()
