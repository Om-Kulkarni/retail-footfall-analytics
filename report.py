"""Write the report for a tracks file: entries and exits at each door, and counter visits.

    python report.py --config configs/meva-cafe.yaml
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from footfall.config import load_config
from footfall.report import build_report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    cfg = load_config(parser.parse_args().config)
    report = build_report(cfg)
    out = Path(cfg["tracks_out"]).with_name("report.json")
    out.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
