"""Export the detector to ONNX.

    python export.py --config configs/meva-cafe.yaml

Writes the .onnx file next to the weights. Its input has a fixed size, `onnx_input` in the
settings, so that ONNX and PyTorch are given exactly the same picture in the benchmark.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO

from footfall.config import load_config


def run(config_path: str) -> str:
    cfg = load_config(config_path)
    if not Path(cfg["weights"]).exists():
        raise SystemExit(f"Cannot find {cfg['weights']}. See SETUP.md for how to get the weights.")
    path = YOLO(cfg["weights"]).export(format="onnx", imgsz=cfg["benchmark"]["onnx_input"], simplify=True)
    print(f"exported {path}")
    return str(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    run(parser.parse_args().config)
