"""Small Streamlit dashboard over the report and tracks.

    streamlit run src/footfall/dashboard.py

Needs the `dashboard` extra and a finished run (footfall.track then footfall.report).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import streamlit as st

from footfall.config import load_config
from footfall.io import read_meta, read_tracks

st.set_page_config(page_title="Footfall analytics", layout="wide")
cfg = load_config("configs/demo.yaml")
report_path = Path(cfg["tracks_out"]).with_name("report.json")

st.title("Retail footfall and dwell time")
if not report_path.exists():
    st.warning("No report yet. Run `python -m footfall.track` and `python -m footfall.report` first.")
    st.stop()

report = json.loads(report_path.read_text())
c1, c2, c3, c4 = st.columns(4)
c1.metric("In", report["line"]["in"])
c2.metric("Out", report["line"]["out"])
c3.metric("Tracks", report["tracks"])
c4.metric("Duration (s)", report["duration_s"])
st.caption("Unique people is an upper bound. The tracker gives a returning person a new ID.")

st.subheader("Dwell time by zone")
for name, z in report["zones"].items():
    st.write(f"**{name}**: {z['visits']} visits, {z['unique_visitors']} visitors, "
             f"median {z['median_s']} s, max {z['max_s']} s")

st.subheader("Where people stood")
meta = read_meta(cfg["tracks_out"])
tracks = read_tracks(cfg["tracks_out"])
xs = np.array([p[1] for pts in tracks.values() for p in pts])
ys = np.array([p[2] for pts in tracks.values() for p in pts])
heat, _, _ = np.histogram2d(ys, xs, bins=(36, 64), range=[[0, meta["height"]], [0, meta["width"]]])
st.image(heat / max(heat.max(), 1), clamp=True, use_container_width=True)
