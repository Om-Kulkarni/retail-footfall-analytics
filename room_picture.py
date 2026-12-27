"""Make the grey picture of the room that goes behind the dashboard's heatmap.

    python room_picture.py --config configs/meva-cafe.yaml

Made only from the blurred minute saved by blur.py, so no face can come back. People who move
are averaged out. Look closely at the result before publishing it.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from footfall.blur import areas_to_blur, areas_with_people
from footfall.config import load_config, to_pixels
from footfall.io import read_meta, read_tracks
from footfall.video import read_frames

HARDLY = 1e-4   # weight of a spot with someone on it: used only where it is never clear
DARKEST, LIGHTEST = 75, 245   # low contrast, so the heatmap stands out


def soft_blur(picture: np.ndarray, area: np.ndarray, size: float) -> np.ndarray:
    """Blur inside an area and fade out beyond it."""
    mask = np.zeros(picture.shape, np.uint8)
    cv2.fillPoly(mask, [np.round(area).astype(np.int32)], 255)
    edge = round(2 * size)
    mask = cv2.dilate(mask, np.ones((2 * edge + 1, 2 * edge + 1), np.uint8))
    weight = cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), size)
    return picture * (1 - weight) + cv2.GaussianBlur(picture, (0, 0), size) * weight


def run(config_path: str) -> None:
    cfg = load_config(config_path)
    settings, video = cfg["room_picture"], cfg["blur"]["video_out"]
    if not Path(video).exists():
        raise SystemExit(f"Cannot find {video}. Run blur.py first.")
    tracks, clip = read_tracks(cfg["tracks"]), read_meta(cfg["tracks"])
    people = [a + b for a, b in zip(areas_with_people(tracks, clip, cfg["blur"]),
                                    areas_to_blur(tracks, clip, cfg["blur"]))]
    width = settings["width"]
    scale = width / clip["width"]
    height = round(clip["height"] * scale)
    every = max(1, round(settings["every_s"] * clip["fps"]))

    # The average of each spot over time, counting most when people are well away from it. The
    # gradual change in weight is what avoids hard edges where people were.
    total = np.zeros((height, width), np.float32)
    weights = np.zeros_like(total)
    for i, frame in enumerate(read_frames(video, 0, clip["frames"])):
        if i % every:
            continue
        grey = cv2.cvtColor(cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        clear = np.ones((height, width), np.uint8)
        for a in people[i]:
            x1, y1, x2, y2 = (max(0, round(v * scale)) for v in a)
            clear[y1:y2 + 1, x1:x2 + 1] = 0
        away = cv2.distanceTransform(clear, cv2.DIST_L2, 5) / (settings["fade"] * width)
        weight = np.clip(away, 0, 1) ** 2 + HARDLY
        total += weight * grey
        weights += weight
    room = total / weights

    for points in settings["extra_blur_areas"].values():
        room = soft_blur(room, np.array(to_pixels(points, width, height)), settings["extra_blur"] * width)
    room = DARKEST + room * (LIGHTEST - DARKEST) / 255
    out = Path(settings["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.rint(room).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"Room picture saved to {out}. Check it closely for faces before publishing it.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
