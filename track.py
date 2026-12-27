"""Run person detection and tracking over the chosen part of a clip and save the tracks.

    python track.py --config configs/meva-cafe.yaml

Frame 0 in the tracks file is the first frame of the chosen part, not of the whole clip.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO

from footfall.config import load_config
from footfall.io import write_tracks
from footfall.video import read_frames, video_info


def track_frame(model: YOLO, frame, frame_idx: int, cfg: dict, **options) -> list[dict]:
    """Find and follow people in the next frame. Returns one tracks-file row per person."""
    settings = {
        "tracker": cfg["tracker"],
        "classes": [cfg["person_class_id"]],
        "conf": cfg["conf"],
        "imgsz": cfg["imgsz"],
        **options,
    }
    boxes = model.track(frame, persist=True, verbose=False, **settings)[0].boxes
    if boxes is None or boxes.id is None:
        return []
    return [
        {
            "frame": frame_idx,
            "track_id": tid,
            "x1": round(xyxy[0], 1),
            "y1": round(xyxy[1], 1),
            "x2": round(xyxy[2], 1),
            "y2": round(xyxy[3], 1),
            "conf": round(conf, 3),
        }
        for xyxy, tid, conf in zip(boxes.xyxy.tolist(), boxes.id.int().tolist(), boxes.conf.tolist())
    ]


def run(config_path: str) -> Path:
    cfg = load_config(config_path)
    video = cfg["video"]
    info = video_info(video)
    if not Path(cfg["weights"]).exists():
        raise SystemExit(f"Cannot find {cfg['weights']}. See SETUP.md for how to get the weights.")
    model = YOLO(cfg["weights"])

    rows: list[dict] = []
    for frame_idx, frame in enumerate(read_frames(video, cfg["start_s"], cfg["frames"])):
        rows += track_frame(model, frame, frame_idx, cfg)

    # Only the clip's file name, because this file is published and a full path is private.
    meta = {"video": Path(video).name, "start_s": cfg["start_s"], **info, "frames": cfg["frames"]}
    out = Path(cfg["tracks_out"])
    write_tracks(rows, out, meta)
    print(f"{cfg['frames']} frames tracked on {model.predictor.device}, saved to {out}")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
