"""Small Streamlit dashboard over the report and tracks.

    streamlit run dashboard.py

Needs a finished run (track.py then report.py).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import streamlit as st

from footfall.config import load_config
from footfall.io import read_meta, read_tracks

st.set_page_config(page_title="Footfall analytics", layout="wide")
cfg = load_config("configs/meva-cafe.yaml")
report_path = Path(cfg["tracks_out"]).with_name("report.json")

st.title("Retail footfall and dwell time")
if not report_path.exists():
    st.warning("No report yet. Run `python track.py` and `python report.py` first.")
    st.stop()

report = json.loads(report_path.read_text())
c1, c2, c3, c4 = st.columns(4)
c1.metric("Entries", report["entries"])
c2.metric("Exits", report["exits"])
c3.metric("Tracks", report["tracks"])
c4.metric("Duration (s)", report["duration_s"])
st.caption("One person can produce several tracks. The tracker gives a returning person a new ID.")

st.subheader("Time at the counter")
average = report["average_visit_s"]
st.write(f"{report['counter_visits']} visits, " + ("no average" if average is None else f"average {average} s"))

st.subheader("Where people stood")
meta = read_meta(cfg["tracks_out"])
tracks = read_tracks(cfg["tracks_out"])
xs = np.array([p.foot[0] for pts in tracks.values() for p in pts])
ys = np.array([p.foot[1] for pts in tracks.values() for p in pts])
heat, _, _ = np.histogram2d(ys, xs, bins=(36, 64), range=[[0, meta["height"]], [0, meta["width"]]])
st.image(heat / max(heat.max(), 1), clamp=True, use_container_width=True)
