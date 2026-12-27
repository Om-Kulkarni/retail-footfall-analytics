from __future__ import annotations

from pathlib import Path

import yaml

from .geometry import Point


def load_config(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def to_pixels(points: list[list[float]], width: int, height: int) -> list[Point]:
    """Scale normalised (0 to 1) points to pixel coordinates."""
    return [(p[0] * width, p[1] * height) for p in points]
