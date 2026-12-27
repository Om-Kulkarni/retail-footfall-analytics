"""Make the annotated video: markers, door lines, the counter zone, and live counts beside the picture.

    python annotate.py --config configs/meva-cafe.yaml

Uses the blurred minute from blur.py, the published tracks and their report. Needs ffmpeg.
"""
from __future__ import annotations

import argparse
import shutil
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path

import cv2

from footfall.config import load_config
from footfall.draw import HEIGHT, WIDTH, AnnotatedVideo
from footfall.io import read_json, read_meta, read_tracks
from footfall.video import read_frames, save_video, video_info

WORKERS = 5   # processor cores to use


def load(config_path: str) -> tuple[dict, dict, AnnotatedVideo]:
    """The settings, the clip's details and the video to draw, after checking that the files belong together."""
    cfg = load_config(config_path)
    tracks_file, blurred = Path(cfg["tracks"]), Path(cfg["blur"]["video_out"])
    report = tracks_file.with_name("report.json")
    for needed, how in ((tracks_file, "track.py"), (report, "report.py"), (blurred, "blur.py")):
        if not needed.exists():
            raise SystemExit(f"Cannot find {needed}. Run {how} first.")
    tracks, clip, numbers = read_tracks(tracks_file), read_meta(tracks_file), read_json(report)
    if (numbers["frames"], numbers["tracks"]) != (clip["frames"], len(tracks)):
        raise SystemExit(f"{report} was not made from {tracks_file}. Run report.py again.")
    info = video_info(str(blurred))
    if any(clip[key] != value for key, value in info.items()):
        raise SystemExit(f"{blurred} does not match {tracks_file}. Run blur.py again.")
    return cfg, clip, AnnotatedVideo(cfg, numbers, tracks, clip)


def run(config_path: str) -> None:
    if not shutil.which("ffmpeg"):
        raise SystemExit("Cannot find ffmpeg, which saves the video. Install it and try again.")
    cfg, clip, video = load(config_path)
    out = Path(cfg["annotated"]["video_out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = enumerate(read_frames(cfg["blur"]["video_out"], 0, clip["frames"]))
    ffmpeg = save_video(out, WIDTH, HEIGHT, clip["fps"], quality=16, cores=WORKERS)
    with ThreadPoolExecutor(WORKERS) as pool:
        while batch := list(islice(frames, 30)):   # a few at a time, to keep memory use low
            for image in pool.map(lambda item: video.draw(item[1], item[0]), batch):
                ffmpeg.stdin.write(image.tobytes())
    ffmpeg.stdin.close()
    if ffmpeg.wait() != 0:
        raise SystemExit("ffmpeg could not save the video. Its message is above.")
    print(f"Annotated video saved to {out}")


if __name__ == "__main__":
    cv2.setNumThreads(1)   # the frames are already shared out between cores
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
