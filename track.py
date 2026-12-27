"""Run person detection and tracking over the chosen part of a clip and save the tracks.

    python track.py --config configs/meva-cafe.yaml

Frame 0 in the tracks file is the first frame of the chosen part, not of the whole clip.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
from ultralytics import YOLO

from footfall.config import load_config
from footfall.io import write_tracks
from footfall.video import read_frames, video_info


def run(config_path: str) -> Path:
    cfg = load_config(config_path)
    video = cfg["video"]
    info = video_info(video)
    if not Path(cfg["weights"]).exists():
        raise SystemExit(f"Cannot find {cfg['weights']}. See SETUP.md for how to get the weights.")
    model = YOLO(cfg["weights"])

    writer = None
    annotated_out = cfg.get("annotated_out")
    if annotated_out:
        Path(annotated_out).parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(
            annotated_out, cv2.VideoWriter_fourcc(*"mp4v"), info["fps"], (info["width"], info["height"])
        )

    rows: list[dict] = []
    for frame_idx, frame in enumerate(read_frames(video, cfg["start_s"], cfg["frames"])):
        result = model.track(
            frame,
            persist=True,
            tracker=cfg["tracker"],
            classes=[cfg["person_class_id"]],
            conf=cfg["conf"],
            imgsz=cfg["imgsz"],
            verbose=False,
        )[0]
        boxes = result.boxes
        if boxes is not None and boxes.id is not None:
            for xyxy, tid, conf in zip(boxes.xyxy.tolist(), boxes.id.int().tolist(), boxes.conf.tolist()):
                rows.append(
                    {
                        "frame": frame_idx,
                        "track_id": tid,
                        "x1": round(xyxy[0], 1),
                        "y1": round(xyxy[1], 1),
                        "x2": round(xyxy[2], 1),
                        "y2": round(xyxy[3], 1),
                        "conf": round(conf, 3),
                    }
                )
        if writer is not None:
            writer.write(result.plot())
    if writer is not None:
        writer.release()

    meta = {"video": video, "start_s": cfg["start_s"], **info, "frames": cfg["frames"]}
    out = Path(cfg["tracks_out"])
    write_tracks(rows, out, meta)
    print(f"{cfg['frames']} frames, {len(rows)} detections written to {out}")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
