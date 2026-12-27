"""Export the detector to ONNX.

    python export.py --config configs/meva-cafe.yaml

Writes the .onnx file next to the weights.
"""
from __future__ import annotations

import argparse

from ultralytics import YOLO

from footfall.config import load_config


def run(config_path: str) -> str:
    cfg = load_config(config_path)
    path = YOLO(cfg["weights"]).export(format="onnx", imgsz=cfg["imgsz"], simplify=True)
    print(f"exported {path}")
    return str(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
