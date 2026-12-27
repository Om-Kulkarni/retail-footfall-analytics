"""Run person detection and tracking over a video and save the tracks.

    python -m footfall.track --config configs/demo.yaml

Needs the `track` extra (ultralytics and opencv). The weights download on first run.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .config import load_config
from .io import write_tracks


def run(config_path: str) -> Path:
    import cv2  # imported here so the analytics tests need no video libraries
    from ultralytics import YOLO

    cfg = load_config(config_path)
    video = cfg["video"]
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {video}. See data/README.md for where to get footage.")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.release()

    model = YOLO(cfg["weights"])
    stream = model.track(
        source=video,
        stream=True,
        persist=True,
        tracker=cfg["tracker"],
        classes=[cfg["person_class_id"]],
        conf=cfg["conf"],
        imgsz=cfg["imgsz"],
        verbose=False,
    )

    writer = None
    annotated_out = cfg.get("annotated_out")
    if annotated_out:
        Path(annotated_out).parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(annotated_out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))

    rows: list[dict] = []
    frames = 0
    for frame_idx, result in enumerate(stream):
        frames = frame_idx + 1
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

    meta = {"video": video, "width": width, "height": height, "fps": fps, "frames": frames}
    out = Path(cfg["tracks_out"])
    write_tracks(rows, out, meta)
    print(f"{frames} frames, {len(rows)} detections written to {out}")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/demo.yaml")
    run(parser.parse_args().config)
