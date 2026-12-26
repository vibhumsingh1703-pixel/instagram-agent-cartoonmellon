"""Fonts and on-screen words: one-word captions, label pills and speech bubbles."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_FILE = Path(__file__).resolve().parents[2] / "assets/fonts/Montserrat.ttf"
NAVY = (27, 20, 58)
PILLS = {"purple": (201, 165, 255), "green": (148, 214, 122), "yellow": (255, 214, 66), "red": (255, 92, 92),
         "orange": (255, 158, 66), "white": (255, 255, 255), "pink": (255, 160, 205), "blue": (130, 200, 255)}


@lru_cache(maxsize=64)
def font(size: int, weight: int = 900) -> ImageFont.FreeTypeFont:
    face = ImageFont.truetype(str(FONT_FILE), size)
    try:
        face.set_variation_by_axes([weight])
    except (OSError, ValueError):
        pass  # a build of FreeType without variable fonts still draws the regular weight
    return face


def _width(face, text: str) -> float:
    return face.getbbox(text)[2] - face.getbbox(text)[0]


def fitted_lines(text: str, width: int, height: int, start: int = 100):
    """The largest font at which `text` fits the box, and the lines to draw."""
    words = text.split() or [""]
    for size in range(start, 17, -6):
        face, lines = font(size), [words[0]]
        for word in words[1:]:
            if _width(face, f"{lines[-1]} {word}") <= width:
                lines[-1] = f"{lines[-1]} {word}"
            else:
                lines.append(word)
        if len(lines) * size * 1.12 <= height and all(_width(face, line) <= width for line in lines):
            return face, lines
    return face, lines


@lru_cache(maxsize=1024)
def caption(word: str, max_width: int = 900) -> Image.Image:
    """One spoken word, white with a thick dark outline."""
    size = 82
    while size > 40 and _width(font(size, 800), word) > max_width:
        size -= 6
    face, stroke = font(size, 800), max(6, size // 10)
    left, top, right, bottom = face.getbbox(word, stroke_width=stroke)
    pad = 18
    image = Image.new("RGBA", (int(right - left) + 2 * pad, int(bottom - top) + 2 * pad), (0, 0, 0, 0))
    shadow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((pad - left, pad - top + 5), word, font=face, fill=(0, 0, 0, 120),
                                stroke_width=stroke, stroke_fill=(0, 0, 0, 120))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(5)))
    ImageDraw.Draw(image).text((pad - left, pad - top), word, font=face, fill=(255, 255, 255, 255),
                               stroke_width=stroke, stroke_fill=(18, 12, 30, 255))
    return image


def _bubble_box(size, radius, fill, tail: float | None = None) -> Image.Image:
    """A rounded label with a navy edge and a soft drop shadow, drawn smooth."""
    s, border = 3, 7
    w, h = size
    extra = 26 if tail is not None else 0
    canvas = Image.new("RGBA", ((w + 40) * s, (h + 40 + extra) * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    x0, y0, x1, y1 = 20 * s, 16 * s, (20 + w) * s, (16 + h) * s
    shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shade).rounded_rectangle([x0, y0 + 9 * s, x1, y1 + 9 * s], radius=radius * s, fill=(10, 6, 30, 110))
    canvas.alpha_composite(shade.filter(ImageFilter.GaussianBlur(5 * s)))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius * s, fill=(*NAVY, 255))
    if tail is not None:
        tx = x0 + (x1 - x0) * tail
        d.polygon([(tx - 26 * s, y1 - 6 * s), (tx + 26 * s, y1 - 6 * s), (tx - 6 * s, y1 + 28 * s)], fill=(*NAVY, 255))
    d.rounded_rectangle([x0 + border * s, y0 + border * s, x1 - border * s, y1 - border * s],
                        radius=max(1, radius - border) * s, fill=(*fill, 255))
    if tail is not None:
        tx = x0 + (x1 - x0) * tail
        d.polygon([(tx - 15 * s, y1 - 9 * s), (tx + 15 * s, y1 - 9 * s), (tx - 5 * s, y1 + 13 * s)], fill=(*fill, 255))
    return canvas.resize((canvas.width // s, canvas.height // s), Image.LANCZOS)


@lru_cache(maxsize=256)
def pill(text: str, colour: str = "purple") -> Image.Image:
    """A short bold label such as THE RULE or DAY 7."""
    text = text.upper()
    size = 54
    while size > 30 and _width(font(size), text) > 780:
        size -= 4
    face = font(size)
    width, height = int(_width(face, text)) + 70, int(size * 1.75)
    image = _bubble_box((width, height), height // 2, PILLS.get(colour, PILLS["purple"]))
    ImageDraw.Draw(image).text((20 + width / 2, 16 + height / 2), text, font=face, fill=NAVY, anchor="mm")
    return image


@lru_cache(maxsize=128)
def bubble(text: str, tail: float = 0.2) -> Image.Image:
    """What a character says, in a white speech bubble."""
    face, lines = fitted_lines(text, 720, 170, start=48)
    step = int(face.size * 1.2)
    width = int(max(_width(face, line) for line in lines)) + 76
    height = step * len(lines) + 38
    image = _bubble_box((width, height), min(40, height // 2), (255, 255, 255), tail)
    d = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        d.text((20 + width / 2, 16 + 19 + step * i + step / 2), line, font=face, fill=NAVY, anchor="mm")
    return image
