"""Blur every face in the chosen minute, and make a blurred picture of the room.

    python blur.py --config configs/meva-cafe.yaml

Anything published must be made from these two files, never from the original clip.
Needs ffmpeg to save the video.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path

import cv2
import numpy as np

from footfall.blur import Area, areas_to_blur, areas_with_people
from footfall.config import load_config, to_pixels
from footfall.io import read_meta, read_tracks
from footfall.video import read_frames, video_info

WORKERS = 5           # processor cores to use
ROOM_EVERY = 5        # the room picture is made from every 5th frame
ROOM_MIN_FRAMES = 2   # fewer clear views of a spot than this are not trusted


def blur_part(out: np.ndarray, original: np.ndarray, shape: np.ndarray, cell: float) -> None:
    """Blur inside a shape (corner points, in pixels) and fade out just beyond it.

    The part is first shrunk until each `cell` is one pixel, which throws the detail away for good.
    """
    height, width = original.shape[:2]
    fade = max(2, round(0.4 * cell))
    x1, y1 = np.floor(shape.min(axis=0)).astype(int) - 2 * fade
    x2, y2 = np.ceil(shape.max(axis=0)).astype(int) + 2 * fade
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(width, x2), min(height, y2)
    if x2 <= x1 or y2 <= y1:
        return
    part = original[y1:y2, x1:x2]
    size = (x2 - x1, y2 - y1)
    small = cv2.resize(part, (max(1, round(size[0] / cell)), max(1, round(size[1] / cell))),
                       interpolation=cv2.INTER_AREA)
    smooth = cv2.resize(cv2.GaussianBlur(small, (0, 0), 0.7), size, interpolation=cv2.INTER_CUBIC)

    # Grow the shape before softening its edge, so everything inside it stays fully blurred.
    mask = np.zeros((size[1], size[0]), np.uint8)
    corners = np.round(shape - (x1, y1)).astype(np.int32)
    cv2.fillPoly(mask, [corners], 255)
    cv2.polylines(mask, [corners], True, 255, 2 * fade)
    weight = cv2.blur(mask, (2 * fade - 1, 2 * fade - 1)).astype(np.float32)[..., None] / 255
    out[y1:y2, x1:x2] = np.rint(out[y1:y2, x1:x2] * (1 - weight) + smooth * weight).astype(np.uint8)


def blur_frame(frame: np.ndarray, heads: list[Area], fixed: list[np.ndarray], settings: dict) -> np.ndarray:
    fixed_cell = settings["fixed_cell"] * frame.shape[0]
    parts = [(fixed_cell, shape) for shape in fixed]
    for a in heads:
        cell = max(3.0, min(a.x2 - a.x1, a.y2 - a.y1) / settings["cells"])
        parts.append((cell, np.array([(a.x1, a.y1), (a.x2, a.y1), (a.x2, a.y2), (a.x1, a.y2)])))
    out = frame.copy()
    # Strongest last, so a small, distant head in front of a large one does not weaken its blur.
    for cell, shape in sorted(parts, key=lambda part: part[0]):
        blur_part(out, frame, shape, cell)
    return out


def room_picture(frames: np.ndarray, hidden: list[list[Area]]) -> np.ndarray:
    """The usual colour of each spot when nobody tracked is on it and it is not blurred, or over all
    frames if that hardly ever happens. Made from blurred frames, so it cannot bring a face back."""
    count, height, width = frames.shape[:3]
    clear = np.ones((count, height, width), bool)
    for i, areas in enumerate(hidden):
        for b in areas:
            clear[i, max(0, int(b.y1)):max(0, int(b.y2) + 1), max(0, int(b.x1)):max(0, int(b.x2) + 1)] = False
    clear[:, clear.sum(axis=0) < ROOM_MIN_FRAMES] = True
    room = np.empty((height, width, 3), np.uint8)
    for y in range(height):
        row = frames[:, y].astype(np.uint16)
        row[~clear[:, y]] = 999                    # sorts after every real colour
        middle = (clear[:, y].sum(axis=0) - 1) // 2
        room[y] = np.sort(row, axis=0)[middle, np.arange(width)]
    return room


def save_video(path: Path, width: int, height: int, fps: float) -> subprocess.Popen:
    """Start ffmpeg, which takes the frames one by one. The colours are marked so players agree."""
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{width}x{height}", "-r", f"{fps:g}", "-i", "-", "-an",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "14",
         "-preset", "medium", "-threads", str(WORKERS), "-pix_fmt", "yuv420p", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-movflags", "+faststart", str(path)],
        stdin=subprocess.PIPE)


def run(config_path: str) -> None:
    cfg = load_config(config_path)
    settings = cfg["blur"]
    if not shutil.which("ffmpeg"):
        raise SystemExit("Cannot find ffmpeg, which saves the blurred video. Install it and try again.")
    if not Path(cfg["tracks"]).exists():
        raise SystemExit(f"Cannot find {cfg['tracks']}. Run track.py first.")
    tracks, clip = read_tracks(cfg["tracks"]), read_meta(cfg["tracks"])
    info = video_info(cfg["video"])
    wanted = {**info, "start_s": cfg["start_s"], "frames": cfg["frames"]}
    if any(clip[key] != value for key, value in wanted.items()):
        raise SystemExit(f"{cfg['tracks']} was not made from this part of {cfg['video']}. Run track.py again.")

    width, height = clip["width"], clip["height"]
    heads = areas_to_blur(tracks, clip, settings)
    fixed = [np.array(to_pixels(points, width, height)) for points in settings["fixed_areas"].values()]
    people = areas_with_people(tracks, clip, settings)

    video_out, room_out = Path(settings["video_out"]), Path(settings["room_out"])
    video_out.parent.mkdir(parents=True, exist_ok=True)
    room_out.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = save_video(video_out, width, height, clip["fps"])
    kept = []
    frames = enumerate(read_frames(cfg["video"], cfg["start_s"], cfg["frames"]))
    with ThreadPoolExecutor(WORKERS) as pool:
        while batch := list(islice(frames, 30)):   # a few at a time, to keep memory use low
            for i, done in pool.map(lambda item: (item[0], blur_frame(item[1], heads[item[0]], fixed, settings)), batch):
                ffmpeg.stdin.write(done.tobytes())
                if i % ROOM_EVERY == 0:
                    kept.append(done)
    ffmpeg.stdin.close()
    if ffmpeg.wait() != 0:
        raise SystemExit("ffmpeg could not save the blurred video. Its message is above.")
    room = room_picture(np.stack(kept), [a + b for a, b in zip(people[::ROOM_EVERY], heads[::ROOM_EVERY])])
    cv2.imwrite(str(room_out), blur_frame(room, [], fixed, settings))
    print(f"Blurred minute saved to {video_out}\nBlurred room picture saved to {room_out}")


if __name__ == "__main__":
    cv2.setNumThreads(1)   # the frames are already shared out between cores
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
