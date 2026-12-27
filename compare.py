"""Compare the report with a hand count of the same minute.

    python compare.py                                   the published report
    python compare.py --report outputs/report.json      the report of your own tracks

The comparison is saved as comparison.json beside the report, and the hand count is read from
results/hand_count.csv unless --hand-count says otherwise.
How to fill in the hand-count table is in examples/README.md. The shape of the file this writes
is described in footfall/compare.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from footfall.compare import build_comparison
from footfall.config import load_config
from footfall.io import read_json, write_json

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    parser.add_argument("--report", type=Path, default=Path("results/report.json"))
    parser.add_argument("--hand-count", type=Path, default=Path("results/hand_count.csv"))
    parser.add_argument("--out", type=Path, help="default: comparison.json beside the report")
    args = parser.parse_args()

    if not args.report.exists():
        sys.exit(f"No report at {args.report}. Run report.py first.")
    if not args.hand_count.exists():
        sys.exit(f"No hand count at {args.hand_count}. See examples/README.md for how to make one.")
    report = read_json(args.report)
    try:
        comparison = build_comparison(load_config(args.config), report, args.hand_count)
    except ValueError as problem:
        sys.exit(str(problem))
    out = args.out or args.report.with_name("comparison.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(comparison, out)

    columns = ["hand", "tool", "matched", "missed", "false"]
    print(f"{'':16}" + "".join(f"{c:>9}" for c in columns))
    for name in ("entries", "exits", "counter_visits"):
        print(f"{name.replace('_', ' '):16}" + "".join(f"{comparison[name][c]:>9}" for c in columns))
    if comparison["left_out"]:
        rows = ", ".join(str(e["row"]) for e in comparison["left_out"])
        print(f"Left out, outside the chosen minute: row {rows}. If that is a surprise, check whether the "
              "times count from the start of the minute or of the clip.")
    print(f"Every unmatched event is listed in {out}")
