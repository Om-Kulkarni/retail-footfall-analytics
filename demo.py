"""Make the demo video and the GIF for the README. Both are silent.

    python demo.py --config configs/meva-cafe.yaml

Uses the blurred minute, the tracks and their report, the hand-count comparison, and a picture of the
dashboard. Needs ffmpeg. SETUP.md gives the steps. What is shown and when is worked out in footfall/demo.py.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from itertools import groupby, islice
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

import annotate
from footfall.compare import comparison_problem
from footfall.dashboard import comparison_rows
from footfall.demo import GIF_FPS, Shot, gif_frames, page_position, storyboard
from footfall.draw import (BACKGROUND, COUNTER, DOOR, EDGE, HEIGHT, MUTED, PICTURE_WIDTH, RULE, SOFT, WHITE, WIDTH,
                           AnnotatedVideo, fitted, font, letters, paste, pill)
from footfall.io import read_json
from footfall.video import read_frames, save_video

WORKERS = 5                 # processor cores to use
CAPTION_TOP = 946           # captions go below this, where the annotated video is empty
CAPTION_SIZE, CAPTION_LINE = 52, 60
DRAFT_RED = (200, 30, 45)
MIN_PAGE_WIDTH = 1600       # a narrower picture of the dashboard would look soft
GIF_TOP = 40                # empty rows left out of the GIF
GIF_CAPTION = "Live counts of entries, exits and counter visits."
GIF_END_S = 1.0             # hold the last frame this long before the GIF starts again


def wrapped(text: str, width: float) -> tuple[list[str], int]:
    """The text on one or two even lines, and the letter size that makes it fit."""
    size = CAPTION_SIZE
    words = text.split()
    while size > 20:
        length = font("strong", size).getlength
        if length(text) <= width:
            return [text], size
        pairs = [(" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words))]
        if pairs:
            best = min(pairs, key=lambda pair: max(map(length, pair)))
            if max(map(length, best)) <= width:
                return list(best), size
        size -= 2
    return [text], size


@lru_cache(maxsize=None)
def caption_bar(text: str, width: int) -> np.ndarray:
    """The dark bar at the bottom with a caption in its middle. Colours are blue, green, red."""
    image = Image.new("RGB", (width, HEIGHT - CAPTION_TOP), BACKGROUND)
    d = ImageDraw.Draw(image)
    lines, size = wrapped(letters(text, "strong"), width - 2 * EDGE)
    middle = (HEIGHT - CAPTION_TOP) / 2 - (len(lines) - 1) * CAPTION_LINE / 2
    for n, line in enumerate(lines):
        d.text((width / 2, middle + n * CAPTION_LINE), line, font=font("strong", size), fill=WHITE, anchor="mm")
    return np.array(image)[..., ::-1]


def speed_text(speed: float) -> str:
    return {0: "Paused", 0.5: "Half speed", 1: "Real speed"}.get(speed, f"{speed:g}x speed")


class Demo:
    def __init__(self, settings: dict, video: AnnotatedVideo, comparison: dict, page: np.ndarray, draft: bool):
        self.settings, self.video, self.draft = settings, video, draft
        self.page = page
        self.title, self.table = self._title(), self._table(comparison)
        self.original_panel = self._original_panel()

    def draw(self, shot: Shot, frame: np.ndarray | None) -> np.ndarray:
        """The finished 1920x1080 image. `frame` is needed only by the two parts that show footage."""
        if shot.part == "title":
            image = self.title.copy()
        elif shot.part == "original":
            image = self._footage(self._original(frame), shot.caption, speed_text(shot.speed))
        elif shot.part == "annotated":
            image = self._footage(self.video.draw(frame, shot.source), shot.caption, speed_text(shot.speed))
        elif shot.part == "dashboard":
            image = self._scrolled(page_position(shot.source / self.video.fps))
            image[CAPTION_TOP:] = caption_bar(shot.caption, WIDTH)
        else:
            image = self.table.copy()
            image[CAPTION_TOP:] = caption_bar(shot.caption, WIDTH)
        self.mark_draft(image, WIDTH if shot.part in ("dashboard", "hand count", "title") else PICTURE_WIDTH)
        return image

    def draw_gif(self, number: int, frame: np.ndarray) -> np.ndarray:
        image = self.video.draw(frame, number)
        image[CAPTION_TOP:, :PICTURE_WIDTH] = caption_bar(GIF_CAPTION, PICTURE_WIDTH)
        self.mark_draft(image, PICTURE_WIDTH)
        return image[GIF_TOP:]

    def mark_draft(self, image: np.ndarray, right: int) -> None:
        if self.draft:
            mark = pill("MADE-UP NUMBERS", 40, None, DRAFT_RED)
            paste(image, mark, right - EDGE - mark.shape[1], 50)

    def _footage(self, image: np.ndarray, caption: str, speed: str) -> np.ndarray:
        """Caption below the picture and speed above it, so neither covers anything."""
        image[CAPTION_TOP:, :PICTURE_WIDTH] = caption_bar(caption, PICTURE_WIDTH)
        paste(image, pill(speed, 40, None, RULE), EDGE, 50)
        return image

    # The parts

    def _title(self) -> np.ndarray:
        image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
        d = ImageDraw.Draw(image)
        title, subtitle = letters(self.settings["title"], "strong"), letters(self.settings["subtitle"], "plain")
        d.rectangle([WIDTH / 2 - 60, 350, WIDTH / 2, 358], fill=DOOR)
        d.rectangle([WIDTH / 2, 350, WIDTH / 2 + 60, 358], fill=COUNTER)
        d.text((WIDTH / 2, 470), title, font=fitted(title, "strong", 130, WIDTH - 200), fill=WHITE, anchor="mm")
        d.text((WIDTH / 2, 610), subtitle, font=fitted(subtitle, "plain", 56, WIDTH - 160), fill=SOFT, anchor="mm")
        for n, line in enumerate(self.settings["credit"]):
            d.text((WIDTH / 2, 930 + 46 * n), line, font=font("plain", 32), fill=MUTED, anchor="mm")
        return np.array(image)[..., ::-1]

    def _original(self, frame: np.ndarray) -> np.ndarray:
        """The blurred clip exactly where the annotated video has it, so that the markings appear on it."""
        image = np.empty((HEIGHT, WIDTH, 3), np.uint8)
        image[:] = BACKGROUND[::-1]
        width, height = self.video.size
        top = self.video.top
        image[top:top + height, :width] = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
        image[:, PICTURE_WIDTH:] = self.original_panel
        return image

    def _original_panel(self) -> np.ndarray:
        width = WIDTH - PICTURE_WIDTH
        image = Image.new("RGB", (width, HEIGHT), BACKGROUND)
        d = ImageDraw.Draw(image)
        d.text((EDGE, 84), "The original clip", font=font("strong", 36), fill=WHITE, anchor="ls")
        for n, line in enumerate(reversed(self.settings["credit"])):
            d.text((EDGE, HEIGHT - 40 - 28 * n), line, font=fitted(line, "plain", 19, width - 2 * EDGE), fill=MUTED,
                   anchor="ls")
        return np.array(image)[..., ::-1]

    def _scrolled(self, position: float) -> np.ndarray:
        """The part of the dashboard in view, moved by fractions of a pixel so that it scrolls smoothly."""
        top = position * max(0, self.page.shape[0] - CAPTION_TOP)
        image = np.empty((HEIGHT, WIDTH, 3), np.uint8)
        move = np.float32([[1, 0, 0], [0, 1, -top]])
        image[:CAPTION_TOP] = cv2.warpAffine(self.page, move, (WIDTH, CAPTION_TOP), flags=cv2.INTER_LINEAR,
                                             borderMode=cv2.BORDER_REPLICATE)
        return image

    def _table(self, comparison: dict) -> np.ndarray:
        image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
        d = ImageDraw.Draw(image)
        left, right = 160, WIDTH - 160
        d.text((left, 210), "Checked against a hand count", font=font("strong", 64), fill=WHITE, anchor="ls")
        columns = [860 + 225 * n for n in range(5)]      # right-hand edge of each
        for x, name in zip(columns, ("By hand", "Tool", "Matched", "Missed", "False")):
            d.text((x, 350), name, font=font("plain", 44), fill=SOFT, anchor="rs")
        for n, (name, *counts) in enumerate(comparison_rows(comparison)):
            y = 390 + 160 * n
            d.line([left, y, right, y], fill=RULE, width=2)
            d.text((left, y + 105), name, font=font("strong", 52), fill=WHITE, anchor="ls")
            for x, value in zip(columns, counts):
                d.text((x, y + 110), str(value), font=fitted(str(value), "strong", 76, 190), fill=WHITE, anchor="rs")
        return np.array(image)[..., ::-1]


def read_page(path: Path, comparison_path: Path) -> np.ndarray:
    """The picture of the dashboard, as wide as the video."""
    how = ("With streamlit run dashboard.py open, run\n"
           f"  python screenshot.py {path.as_posix()} --width 1000 --scale 2")
    if not path.exists():
        raise SystemExit(f"Cannot find a picture of the dashboard at {path}. {how}")
    if path.stat().st_mtime < comparison_path.stat().st_mtime:
        raise SystemExit(f"{path} is older than {comparison_path}, so it does not show it. {how}")
    page = np.array(Image.open(path).convert("RGB"))[..., ::-1]
    if page.shape[1] < MIN_PAGE_WIDTH:
        raise SystemExit(f"{path} is only {page.shape[1]} pixels wide, too few to read. {how}")
    height = round(page.shape[0] * WIDTH / page.shape[1])
    return cv2.resize(page, (WIDTH, height), interpolation=cv2.INTER_AREA)


def read_comparison(path: Path, report: dict, draft: bool) -> dict:
    if not path.exists():
        raise SystemExit(f"Cannot find the hand-count comparison at {path}. Run compare.py first.")
    try:
        comparison = read_json(path)
    except ValueError:
        raise SystemExit(f"{path} cannot be read. Run compare.py again.")
    if problem := comparison_problem(comparison, report):
        raise SystemExit(f"{path} {problem}. Run compare.py again.")
    if not draft and "made-up" in str(comparison).lower():
        raise SystemExit(f"{path} says it is made up. Use the real one, or add --draft to mark the video.")
    return comparison


def with_frames(shots: list[Shot], path: str) -> Iterator[tuple[Shot, np.ndarray | None]]:
    """Each shot with its frame of footage, if it shows any. Frames are read in order, never by jumping."""
    for part, group in groupby(shots, key=lambda shot: shot.part):
        group = list(group)
        if part not in ("original", "annotated"):
            yield from ((shot, None) for shot in group)
            continue
        numbered = enumerate(read_frames(path, 0, group[-1].source + 1))
        number, frame = next(numbered)
        for shot in group:
            while number < shot.source:
                number, frame = next(numbered)
            yield shot, frame


def save(process: subprocess.Popen, images: Iterator[np.ndarray], path: Path) -> None:
    for image in images:
        process.stdin.write(image.tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise SystemExit(f"ffmpeg could not save {path}. Its message is above.")
    print(f"Saved {path}, {path.stat().st_size / 1e6:.1f} MB")


def in_parallel(draw, items: Iterator) -> Iterator[np.ndarray]:
    items = iter(items)
    with ThreadPoolExecutor(WORKERS) as pool:
        while batch := list(islice(items, 30)):   # a few at a time, to keep memory use low
            yield from pool.map(lambda item: draw(*item), batch)


def start_gif(path: Path, width: int) -> subprocess.Popen:
    """Start ffmpeg, which picks the GIF's 256 colours from all its frames."""
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{WIDTH}x{HEIGHT - GIF_TOP}", "-r", str(GIF_FPS), "-i", "-",
         "-vf", f"scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen[p];"
                "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
         "-final_delay", str(round(GIF_END_S * 100)), str(path)], stdin=subprocess.PIPE)


def run(args: argparse.Namespace) -> None:
    if not shutil.which("ffmpeg"):
        raise SystemExit("Cannot find ffmpeg, which saves the video. Install it and try again.")
    cfg, clip, video = annotate.load(args.config)
    settings, report = cfg["demo"], video.report
    comparison_path = args.comparison or Path(cfg["tracks"]).with_name("comparison.json")
    comparison = read_comparison(comparison_path, report, args.draft)
    page = read_page(args.dashboard or Path(settings["dashboard"]), comparison_path)
    demo = Demo(settings, video, comparison, page, args.draft)

    out = args.out or Path(settings["out"])
    out.mkdir(parents=True, exist_ok=True)
    footage = cfg["blur"]["video_out"]

    wanted = gif_frames(report, cfg, clip)
    chosen = ((n, frame) for n, frame in enumerate(read_frames(footage, 0, wanted[-1] + 1)) if n in set(wanted))
    save(start_gif(out / "demo.gif", settings["gif_width"]), in_parallel(demo.draw_gif, chosen), out / "demo.gif")

    shots = storyboard(report, cfg, clip)
    process = save_video(out / "demo.mp4", WIDTH, HEIGHT, clip["fps"], quality=18, cores=WORKERS)
    save(process, in_parallel(demo.draw, with_frames(shots, footage)), out / "demo.mp4")
    print(f"The video lasts {len(shots) / clip['fps']:.1f} s")


if __name__ == "__main__":
    cv2.setNumThreads(1)   # the frames are already shared out between cores
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/meva-cafe.yaml")
    parser.add_argument("--comparison", type=Path, help="default: comparison.json beside the tracks file")
    parser.add_argument("--dashboard", type=Path, help="picture of the dashboard, made by screenshot.py")
    parser.add_argument("--out", type=Path, help="folder to save in")
    parser.add_argument("--draft", action="store_true", help="mark every frame MADE-UP NUMBERS")
    run(parser.parse_args())
