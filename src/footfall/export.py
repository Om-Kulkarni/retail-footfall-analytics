"""Export the detector to ONNX.

    python -m footfall.export --config configs/demo.yaml

Needs the `track` and `bench` extras. Writes the .onnx file next to the weights.
"""
from __future__ import annotations

import argparse

from .config import load_config


def run(config_path: str) -> str:
    from ultralytics import YOLO

    cfg = load_config(config_path)
    path = YOLO(cfg["weights"]).export(format="onnx", imgsz=cfg["imgsz"], simplify=True)
    print(f"exported {path}")
    return str(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/demo.yaml")
    run(parser.parse_args().config)
