"""Draws one frame of the annotated video: the picture on the left, the side panel on the right.

    video = AnnotatedVideo(cfg, report, tracks, clip)
    image = video.draw(frame, number)

`number` is the frame's place in the chosen minute. It alone decides the boxes, counts and timers, so a
frame can be held or slowed down in the output without changing what it shows.
"""
from __future__ import annotations

import unicodedata
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .analytics import Tracks
from .config import to_pixels
from .markers import Box, markers_by_frame, place_labels
from .panel import NONE_YET, Panel, panel_at

WIDTH, HEIGHT = 1920, 1080
PICTURE_WIDTH = 1456             # the rest is the side panel
EDGE = 36                        # space between the panel's text and its sides
ROWS = 8                         # events listed at once

# Colours are red, green, blue
BACKGROUND, WHITE = (18, 20, 24), (255, 255, 255)
PERSON, DOOR, COUNTER = (235, 238, 242), (244, 114, 48), (0, 184, 148)
SOFT, MUTED, RULE = (215, 218, 222), (160, 166, 174), (56, 60, 68)

# The first font found is used. Pillow's own font is the last resort, so it always works.
FONTS = {
    "strong": ["seguisb.ttf", "DejaVuSans-Bold.ttf", "HelveticaNeue.ttc", "arialbd.ttf", "LiberationSans-Bold.ttf"],
    "plain": ["segoeui.ttf", "DejaVuSans.ttf", "HelveticaNeue.ttc", "arial.ttf", "LiberationSans-Regular.ttf"],
}


@lru_cache(maxsize=None)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    for name in FONTS[weight]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def letters(text: str, weight: str) -> str:
    """The text without accents if only Pillow's own font was found, because it has none."""
    if font(weight, 20).getname() != ImageFont.load_default(20).getname():
        return text
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def fitted(text: str, weight: str, size: int, width: float) -> ImageFont.FreeTypeFont:
    """That font, made smaller if the text would not fit the width."""
    while size > 10 and font(weight, size).getlength(text) > width:
        size -= 1
    return font(weight, size)


@lru_cache(maxsize=1000)
def pill(text: str, size: int, dot: tuple | None, fill: tuple) -> np.ndarray:
    """A rounded label with its transparency as a fourth channel. Shapes are drawn larger, then shrunk."""
    pad, lead = round(size * 0.5), round(size * 0.85) if dot else 0
    width = round(font("strong", size).getlength(text)) + 2 * pad + lead
    height = round(size * 1.6)
    k = 4
    big = Image.new("RGBA", (width * k, height * k), fill + (0,))
    shapes = ImageDraw.Draw(big)
    shapes.rounded_rectangle([0, 0, width * k - 1, height * k - 1], size * 0.4 * k, fill=fill + (225,))
    if dot:
        r = size * 0.27 * k
        x, y = (pad + size * 0.27) * k, height * k / 2
        shapes.ellipse([x - r, y - r, x + r, y + r], fill=dot + (255,))
    label = big.resize((width, height), Image.Resampling.LANCZOS)
    ImageDraw.Draw(label).text((pad + lead, height / 2), text, font=font("strong", size), fill=WHITE + (255,), anchor="lm")
    return np.array(label)


def paste(image: np.ndarray, label: np.ndarray, x: float, y: float) -> None:
    """Put a label on the picture. It must fit."""
    x, y = round(x), round(y)
    height, width = label.shape[:2]
    part = image[y:y + height, x:x + width]
    alpha = label[..., 3:].astype(np.float32) / 255
    part[:] = np.rint(part * (1 - alpha) + label[..., 2::-1] * alpha).astype(np.uint8)


def lines(image: np.ndarray, points: list, colour: tuple, width: int, closed: bool = False) -> None:
    fine = np.round(np.array(points, float) * 16).astype(np.int32)   # cv2 takes sixteenths of a pixel
    cv2.polylines(image, [fine], closed, colour[::-1], width, cv2.LINE_AA, shift=4)


class AnnotatedVideo:
    def __init__(self, cfg: dict, report: dict, tracks: Tracks, clip: dict):
        settings = cfg["annotated"]
        self.settings, self.report, self.fps = settings, report, clip["fps"]
        self.min_visit_s = cfg["visit"]["min_s"]
        self.size = (PICTURE_WIDTH, round(PICTURE_WIDTH * clip["height"] / clip["width"]))
        self.top = (HEIGHT - self.size[1]) // 2
        self.doors = {name: to_pixels([line["a"], line["b"]], *self.size) for name, line in cfg["doors"].items()}
        self.zone = to_pixels(cfg["counter_zone"], *self.size)

        scale = PICTURE_WIDTH / clip["width"]
        self.boxes = [{i: Box(*(corner * scale for corner in box)) for i, box in frame.items()}
                      for frame in markers_by_frame(tracks, clip, settings)]
        self.panels = [panel_at(report, n / self.fps, self.min_visit_s) for n in range(clip["frames"])]
        self.signs = {name: self._sign(name, *point) for name, point in settings["signs"].items()}
        self.labels = place_labels(self.boxes, self._label_size, Box(0, 0, *self.size), list(self.signs.values()))
        self.drawn_panel = (None, None)

    def draw(self, frame: np.ndarray, number: int) -> np.ndarray:
        """The finished 1920x1080 image for this frame of the chosen minute. Colours are blue, green, red."""
        state = self.panels[number]
        picture = cv2.resize(frame, self.size, interpolation=cv2.INTER_AREA)
        self._draw_places(picture, state)
        for track_id, box in self.boxes[number].items():
            self._draw_marker(picture, box, COUNTER if track_id in state.timers else PERSON)
        for track_id, place in self.labels[number].items():
            paste(picture, self._label(number, track_id), place.x1, place.y1)

        image = np.empty((HEIGHT, WIDTH, 3), np.uint8)
        image[:] = BACKGROUND[::-1]
        image[self.top:self.top + self.size[1], :PICTURE_WIDTH] = picture
        image[:, PICTURE_WIDTH:] = self._panel(state)
        self._draw_progress(image, state.progress)
        return image

    # The picture

    def _draw_places(self, picture: np.ndarray, state: Panel) -> None:
        """The counter zone, the door lines and their signs. A line is thicker just after it is crossed."""
        tinted = picture.copy()
        cv2.fillPoly(tinted, [np.round(self.zone).astype(np.int32)], COUNTER[::-1])
        cv2.addWeighted(tinted, 0.18, picture, 0.82, 0, dst=picture)
        lines(picture, self.zone, COUNTER, 3, closed=True)
        crossed = {event["door"] for event in state.new_events}
        for name, line in self.doors.items():
            width = 9 if name in crossed else 4
            lines(picture, line, WHITE, width + 4)
            lines(picture, line, DOOR, width)
        for name, place in self.signs.items():
            paste(picture, self._sign_image(name, name in crossed), place.x1, place.y1)

    def _draw_marker(self, picture: np.ndarray, box: Box, colour: tuple) -> None:
        width, height = self.size
        x1, y1, x2, y2 = max(box.x1, 2), max(box.y1, 2), min(box.x2, width - 3), min(box.y2, height - 3)
        arm = min(26, 0.25 * (x2 - x1))
        for x, y, right, down in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
            lines(picture, [(x + right * arm, y), (x, y), (x, y + down * arm)], colour, 4)

    def _label(self, number: int, track_id: int) -> np.ndarray:
        timer = self.panels[number].timers.get(track_id)
        return pill(f"{track_id}  ·  {timer}" if timer else str(track_id), 18, COUNTER if timer else PERSON, BACKGROUND)

    def _label_size(self, number: int, track_id: int) -> tuple[int, int]:
        height, width = self._label(number, track_id).shape[:2]
        return width, height

    def _sign_image(self, name: str, crossed: bool = False) -> np.ndarray:
        return pill(name.replace("_", " ").capitalize(), 16, COUNTER if name == "counter" else WHITE if crossed else DOOR,
                    DOOR if crossed else BACKGROUND)

    def _sign(self, name: str, x: float, y: float) -> Box:
        height, width = self._sign_image(name).shape[:2]
        x1, y1 = x * self.size[0] - width / 2, y * self.size[1] - height / 2
        return Box(x1, y1, x1 + width, y1 + height)

    # The side panel

    def _panel(self, state: Panel) -> np.ndarray:
        """The panel without its progress bar. Kept until something on it changes."""
        content = state._replace(progress=0, timers={})
        drawn = self.drawn_panel   # read once: frames are drawn side by side on several cores
        if drawn[0] != content:
            drawn = self.drawn_panel = (content, self._draw_panel(content))
        return drawn[1]

    def _draw_panel(self, state: Panel) -> np.ndarray:
        width = WIDTH - PICTURE_WIDTH
        inner = width - 2 * EDGE
        image = Image.new("RGB", (width, HEIGHT), BACKGROUND)
        d = ImageDraw.Draw(image)
        title = letters(self.settings["title"], "strong")
        d.text((EDGE, 84), title, font=fitted(title, "strong", 36, inner), fill=WHITE, anchor="ls")
        d.text((EDGE, 122), f"{state.clock} of {state.length}", font=font("plain", 24), fill=MUTED, anchor="ls")

        new = {event["direction"] for event in state.new_events}
        numbers = [(state.entries, "Entries", DOOR, "entry" in new), (state.exits, "Exits", DOOR, "exit" in new),
                   (state.counter_visits, "Counter visits", COUNTER, False),
                   (state.average, "Average at counter", COUNTER, False)]
        for k, (value, name, colour, is_new) in enumerate(numbers):
            x, y = EDGE + (k % 2) * (inner // 2 + 6), 196 + (k // 2) * 130
            d.rectangle([x, y, x + 5, y + 90], fill=colour)
            shade = colour if is_new else MUTED if value == NONE_YET else WHITE
            d.text((x + 20, y + 48), str(value), font=font("strong", 52), fill=shade, anchor="ls")
            d.text((x + 20, y + 84), name, font=fitted(name, "plain", 22, inner // 2 - 26), fill=MUTED, anchor="ls")

        d.line([EDGE, 466, width - EDGE, 466], fill=RULE, width=2)
        d.text((EDGE, 514), "Latest events", font=font("strong", 26), fill=WHITE, anchor="ls")
        for k, row in enumerate(state.rows[:ROWS]):
            y = 562 + k * 50
            image.paste(_dot(DOOR if row.kind == "door" else COUNTER), (EDGE, y - 14))
            d.text((EDGE + 26, y), row.clock, font=font("strong", 21), fill=WHITE, anchor="ls")
            d.text((EDGE + 82, y), row.text, font=fitted(row.text, "plain", 21, inner - 82), fill=SOFT, anchor="ls")
        for k, text in enumerate(reversed(self.settings["credit"])):
            d.text((EDGE, HEIGHT - 40 - 28 * k), text, font=fitted(text, "plain", 19, inner), fill=MUTED, anchor="ls")
        return np.array(image)[..., ::-1]

    @staticmethod
    def _draw_progress(image: np.ndarray, progress: float) -> None:
        left, right, y = PICTURE_WIDTH + EDGE + 4, WIDTH - EDGE - 4, 146
        lines(image, [(left, y), (right, y)], RULE, 8)
        lines(image, [(left, y), (left + progress * (right - left), y)], PERSON, 8)


@lru_cache(maxsize=None)
def _dot(colour: tuple) -> Image.Image:
    big = Image.new("RGB", (56, 56), BACKGROUND)
    ImageDraw.Draw(big).ellipse([2, 2, 53, 53], fill=colour)
    return big.resize((14, 14), Image.Resampling.LANCZOS)
