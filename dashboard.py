"""One page with the results: main numbers, counter visits, heatmap, doors and hand-count check.

    streamlit run dashboard.py                                  the published tracks
    streamlit run dashboard.py -- --tracks outputs/tracks.csv   your own run of track.py

Runs on this computer only. Reads the tracks, and report.json and comparison.json beside them.
What to show is worked out in footfall/dashboard.py; this file only draws it.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
from html import escape
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image

from footfall.compare import comparison_problem
from footfall.config import load_config
from footfall.dashboard import (clock, compare_command, comparison_rows, door_rows, floor_time, main_numbers,
                                time_ticks, unmatched, visit_rows)
from footfall.io import read_meta, read_tracks

HEAT_COLOURS = ["#9dc8f7", "#519ced", "#2370cd", "#0e3d7e"]   # light to dark: little time to much
DARKEST_SHARE = 0.6    # spots with this share of the longest time, or more, get the darkest colour

STYLE = """<style>
[data-testid="stHeader"] { display: none; }
[data-testid="stApp"] { background: #f6f7f8; }
[data-testid="stMainBlockContainer"] { max-width: 1440px; padding: 28px 40px 40px; }
.page { --ink: #191919; --soft: #666; --line: #e4e6e9; --visit: #00b894; --cut: #8adfcc;
  --entry: #f47230; --exit: #257de0; color: var(--ink); font: 16px/1.45 system-ui, "Segoe UI", sans-serif; }
.page * { box-sizing: border-box; }
.page p, .page h1, .page h2, .page ul { margin: 0; padding: 0; color: var(--ink); font-family: inherit; letter-spacing: 0; }
.page h1 { font-size: 28px; font-weight: 600; line-height: 1.3; }
.page h2 { font-size: 18px; font-weight: 600; line-height: 1.4; }
.page p.soft, .page .soft { color: var(--soft); font-size: 14px; }
.page p.sub { color: var(--soft); font-size: 16px; }
.grid { display: grid; gap: 20px; margin-top: 20px; }
.four { grid-template-columns: repeat(4, 1fr); }
.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.card { background: #fff; border-radius: 10px; padding: 20px 22px; min-width: 0; }
.card .value { font-size: 40px; font-weight: 600; line-height: 1.2; }
.card .value.words { font-size: 28px; line-height: 48px; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 18px; align-items: center; color: var(--soft); font-size: 14px; margin-top: 12px; }
.legend i, .mark { display: inline-block; width: 12px; height: 12px; }
.legend i { margin-right: 6px; vertical-align: -1px; border-radius: 3px; }
.entry { background: var(--entry); border-radius: 50% !important; }
.exit { background: var(--exit); border-radius: 1px !important; transform: rotate(45deg) scale(.88); }
.chart { position: relative; margin: 16px 16px 0 72px; padding-bottom: 28px; font-size: 14px; }
.chart.doors { margin-right: 96px; }
.row { position: relative; height: 36px; }
.name { position: absolute; left: -72px; top: 8px; line-height: 20px; color: var(--soft); white-space: nowrap; }
.total { position: absolute; left: calc(100% + 18px); top: 8px; line-height: 20px; white-space: nowrap; }
.tick { position: absolute; top: 0; bottom: 26px; border-left: 1px solid var(--line); }
.tick span { position: absolute; top: calc(100% + 4px); transform: translateX(-50%); color: var(--soft);
  font-variant-numeric: tabular-nums; }
.bar { position: absolute; top: 9px; height: 18px; border-radius: 4px; background: var(--visit); min-width: 3px; }
.bar.cut { background: var(--cut); }
.bar span { position: absolute; line-height: 18px; white-space: nowrap; color: var(--ink); }
.bar .after { left: calc(100% + 8px); } .bar .before { right: calc(100% + 8px); } .bar .inside { left: 8px; }
.at { position: absolute; width: 24px; height: 24px; margin-left: -12px; display: grid; place-items: center; }
.at .mark { box-shadow: 0 0 0 2px #fff; }
.at.in { top: 5px; } .at.out { top: 20px; }
.doors .row { height: 48px; } .doors .name, .doors .total { top: 14px; }
.tip:hover, .tip:focus { z-index: 2; outline: none; }
.tip:hover::after, .tip:focus::after { content: attr(data-tip); position: absolute; bottom: calc(100% + 4px); left: 0;
  background: #191919; color: #fff; border-radius: 6px; padding: 5px 10px; font-size: 13px; line-height: 18px;
  width: max-content; max-width: 240px; }
.tip.late:hover::after, .tip.late:focus::after { left: auto; right: 0; }
.room { display: block; width: 100%; border-radius: 8px; margin-top: 14px; }
.ramp { height: 10px; width: 160px; border-radius: 5px; }
.scroll { overflow-x: auto; }
.page table { width: 100%; border-collapse: collapse; margin: 10px 0 0; font-size: 16px; }
.page th, .page td { border: 0; border-bottom: 1px solid var(--line); padding: 8px 6px; text-align: right;
  font-variant-numeric: tabular-nums; color: var(--ink); }
.page th { font-weight: 400; color: var(--soft); font-size: 14px; }
.page th:first-child, .page td:first-child { text-align: left; padding-left: 0; }
.pending { display: inline-block; background: #eef0f2; border-radius: 6px; padding: 3px 10px; font-size: 14px; font-weight: 600; margin-top: 12px; }
.page code { white-space: nowrap; }
.gap { margin-top: 12px !important; }
.page details { margin-top: 20px; color: var(--soft); font-size: 14px; }
.page summary { cursor: pointer; }
@media (max-width: 860px) {
  [data-testid="stMainBlockContainer"] { padding: 20px 14px; }
  .grid { gap: 12px; margin-top: 12px; }
  .four { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .two { grid-template-columns: minmax(0, 1fr); }
  .card { padding: 16px; }
  .chart { margin-left: 60px; } .name { left: -60px; }
  .page table { font-size: 14px; } .page th { font-size: 13px; } .page th, .page td { padding: 8px 3px; }
}
@media (max-width: 520px) { .tick:nth-child(even) span { display: none; } }
</style>"""


def percent(share: float) -> str:
    return f"{100 * share:.2f}%"


def card(title: str, subtitle: str, body: str) -> str:
    return f'<section class="card"><h2>{title}</h2><p class="soft">{subtitle}</p>{body}</section>'


def ticks(duration_s: float) -> str:
    return "".join(f'<div class="tick" style="left:{percent(at)}"><span>{label}</span></div>'
                   for at, label in time_ticks(duration_s))


def tip(text: str, at: float) -> str:
    """Attributes for a note shown when a mark is pointed at or reached with the Tab key."""
    text = escape(text, quote=True)
    return f'data-tip="{text}" aria-label="{text}" role="img" tabindex="0"'


def numbers(report: dict) -> str:
    tiles = ""
    for n in main_numbers(report):
        words = "" if n["value"][0].isdigit() else " words"
        note = f'<p class="soft">{n["note"]}</p>' if n["note"] else ""
        tiles += f'<div class="card"><div class="value{words}">{n["value"]}</div><div>{n["label"]}</div>{note}</div>'
    return f'<div class="grid four">{tiles}</div>'


def visits(report: dict) -> str:
    rows = visit_rows(report)
    if not rows:
        return card("Time at the counter", "Each bar is one visit",
                    '<p class="gap">No one stayed at the counter long enough to count as a visit.</p>')
    bars = "".join(
        f'<div class="row"><span class="name">{r["name"]}</span>'
        f'<div class="bar tip {"cut" if r["cut_off"] else ""} {"late" if r["left"] > 0.5 else ""}" '
        f'style="left:{percent(r["left"])};width:{percent(r["width"])}" {tip(r["detail"], r["left"])}>'
        f'<span class="{r["label_side"]}">{r["label"]}</span></div></div>' for r in rows)
    legend = ""
    if any(r["cut_off"] for r in rows):
        legend = ('<div class="legend"><span><i style="background:var(--visit)"></i>Full visit</span>'
                  '<span><i style="background:var(--cut)"></i>Cut off by the start or end of the minute</span></div>')
    return card("Time at the counter", "Each bar is one visit",
                f'<div class="chart">{ticks(report["duration_s"])}{bars}</div>{legend}')


def doors(report: dict) -> str:
    rows = ""
    for door in door_rows(report):
        marks = "".join(
            f'<div class="at tip {"in" if m["direction"] == "entry" else "out"} {"late" if m["at"] > 0.5 else ""}" '
            f'style="left:{percent(m["at"])}" {tip(m["detail"], m["at"])}><i class="mark {m["direction"]}"></i></div>'
            for m in door["marks"])
        rows += (f'<div class="row"><span class="name">{escape(door["name"])}</span>{marks}'
                 f'<span class="total">{door["total"]}</span></div>')
    legend = ('<div class="legend"><span><i class="entry"></i>Entry</span><span><i class="exit"></i>Exit</span></div>')
    return card("Entries and exits by door", "Each mark is one crossing of the door line. Hovering in a doorway does not count",
                f'<div class="chart doors">{ticks(report["duration_s"])}{rows}</div>{legend}')


def heatmap_picture(tracks_path: Path, cfg: dict) -> str:
    """The room picture with the time spent drawn over it, as text a web page can show."""
    room = Image.open(cfg["room_picture"]["out"]).convert("RGB")
    grid = np.array(floor_time(read_tracks(tracks_path), read_meta(tracks_path), cfg["heatmap"]), np.float32)
    time = np.asarray(Image.fromarray(grid).resize(room.size, Image.Resampling.BICUBIC))
    level = np.clip(time / max(DARKEST_SHARE * float(grid.max()), 1e-6), 0, 1)
    colours = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in HEAT_COLOURS], np.float32)
    steps = np.linspace(0, 1, len(colours))
    heat = np.stack([np.interp(level, steps, colours[:, i]) for i in range(3)], axis=-1)
    cover = np.clip(level / 0.15, 0, 1)[..., None] * 0.88
    done = np.asarray(room, np.float32) * (1 - cover) + heat * cover
    file = io.BytesIO()
    Image.fromarray(np.rint(done).astype(np.uint8)).save(file, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(file.getvalue()).decode()


def heatmap(tracks_path: Path, cfg: dict) -> str:
    picture = heatmap_picture(tracks_path, cfg)
    return card(
        "Where people spent time", "Open customer floor only. The staff side of the counter, the seating and the tables are left out",
        f'<img class="room" src="{picture}" alt="Grey picture of the room, coloured where people stood longest">'
        f'<div class="legend"><span>Less time</span><div class="ramp" style="background:linear-gradient(90deg,'
        f'{",".join(HEAT_COLOURS)})"></div><span>More time</span></div>')


def hand_count(comparison: dict | None, report: dict, report_path: Path) -> str:
    command = f"<code>{escape(compare_command(report_path))}</code>"
    title = "Checked against a hand count"
    limits = ('<p class="soft gap">Limits: one minute of one clip, chosen because it tracks well. '
              'Too few events for an accuracy percentage. One person did the counting.</p>')
    if comparison is None:
        return card(title, "One person counts the same minute without seeing these results",
                    '<span class="pending">Pending</span><p class="gap">The hand count has not been added yet. '
                    f'The comparison will appear here after {command}.</p>' + limits)
    if problem := comparison_problem(comparison, report):
        return card(title, "One person counted the same minute before seeing the results",
                    '<span class="pending">Out of date</span><p class="gap">The saved '
                    f'comparison {problem}. Run {command} again.</p>' + limits)
    head = "".join(f"<th>{c}</th>" for c in ("", "By hand", "Tool", "Matched", "Missed", "False"))
    rows = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in comparison_rows(comparison))
    notes = ['Missed: only in the hand count. False: only in the tool\'s results.']
    length = comparison["visit_length"]
    if length["typical_difference_s"] is not None:
        count = length["visits"]
        notes.append(f"Visit lengths typically differ by {length['typical_difference_s']:.1f} s "
                     f"({count} full visit{'' if count == 1 else 's'} compared).")
    events = "".join(f"<li>{kind.capitalize()}: {escape('; '.join(found))}</li>"
                     for kind, found in unmatched(comparison).items() if found)
    events = f'<details><summary>Every missed and false event</summary><ul>{events}</ul></details>' if events else ""
    return card(title, "One person counted the same minute before seeing the results",
                f'<div class="scroll"><table><tr>{head}</tr>{rows}</table></div>'
                f'<p class="soft gap">{" ".join(notes)}</p>{limits}{events}')


def tables(report: dict) -> str:
    """The same events as plain tables, for anyone who cannot use the charts."""
    visits_ = "".join(f"<li>{escape(r['detail'])}</li>" for r in visit_rows(report))
    crossings = "".join(f"<li>{escape(m['detail'])}</li>" for d in door_rows(report) for m in d["marks"])
    return (f'<details><summary>Every visit, entry and exit as a list</summary>'
            f'<ul>{visits_}{crossings}</ul></details>')


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        stop(f"`{path.as_posix()}` cannot be read. Make it again.")


def stop(message: str) -> None:
    st.title("Café footfall")
    st.warning(message)
    st.stop()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    parser.add_argument("--tracks", help="tracks file to use instead of the published one")
    args = parser.parse_args()

    st.set_page_config(page_title="Café footfall", layout="wide")
    st.html(STYLE)
    cfg = load_config(args.config)
    tracks_path = Path(args.tracks or cfg["tracks"])
    report_path, comparison_path = tracks_path.with_name("report.json"), tracks_path.with_name("comparison.json")

    for needed in (tracks_path, tracks_path.with_suffix(".meta.json")):
        if not needed.exists():
            stop(f"Cannot find `{needed.as_posix()}`. Run `python track.py` to make a tracks file. "
                 "The published one comes with the repo.")
    if not report_path.exists():
        extra = f" --tracks {tracks_path.as_posix()}" if args.tracks else ""
        stop(f"There is no report yet. Run `python report.py{extra}`, then reload this page.")
    if not Path(cfg["room_picture"]["out"]).exists():
        stop(f"Cannot find the room picture `{cfg['room_picture']['out']}`. It comes with the repo. To make it "
             "again, run `python blur.py` and then `python room_picture.py`.")

    report = read_json(report_path)
    comparison = read_json(comparison_path) if comparison_path.exists() else None
    start_s = read_meta(tracks_path)["start_s"]
    st.html(
        '<div class="page"><h1>Café footfall</h1>'
        f'<p class="sub">One camera, {clock(start_s)} to {clock(start_s + report["duration_s"])} of the clip. '
        'Crossings are counted, not different people: someone who leaves and comes back counts again.</p>'
        f'{numbers(report)}'
        f'<div class="grid two">{visits(report)}{heatmap(tracks_path, cfg)}'
        f'{doors(report)}{hand_count(comparison, report, report_path)}</div>{tables(report)}</div>')


main()
