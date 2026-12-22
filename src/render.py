"""Flat 2D cartoon renderer for CartoonMellon reels (1080x1920, 30 fps)."""
from __future__ import annotations

import math
import random
import subprocess
import wave
from array import array
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS, RATE = 1080, 1920, 30, 44100
INK = (25, 17, 14)
GROUND = 1500
BACKGROUNDS = ("village_night", "heaven", "snow_town", "riverbank", "room", "space")
CHARACTERS = ("grandma", "man", "woman", "child", "shadow", "deity", "block_boy", "block_girl")
SKIES = {
    "village_night": ((14, 17, 40), (104, 58, 74)),
    "heaven": ((36, 34, 62), (240, 217, 160)),
    "snow_town": ((66, 130, 220), (196, 228, 255)),
    "riverbank": ((24, 22, 56), (160, 82, 74)),
    "room": ((30, 36, 62), (48, 54, 84)),
    "space": ((6, 8, 26), (34, 30, 86)),
}


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def font(size: int) -> ImageFont.FreeTypeFont:
    for path in ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
                 "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise RuntimeError("No Devanagari font is installed.")


def shape(d, box, fill, radius=None):
    if radius is None:
        d.ellipse(box, fill=fill, outline=INK, width=7)
    else:
        d.rounded_rectangle(box, radius, fill=fill, outline=INK, width=7)


def background(name: str, seed: int) -> Image.Image:
    rng = random.Random(seed)
    top, bottom = SKIES[name]
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = min(1, y / GROUND)
        d.line((0, y, W, y), fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    if name in ("village_night", "riverbank", "heaven", "space"):
        for _ in range(60):
            x, y, r = rng.randrange(W), rng.randrange(800), rng.choice((2, 3, 5))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(240, 220, 150))
        shape(d, (770, 190, 950, 370), (216, 218, 228))
    if name == "village_night":
        for x, top_y in ((-60, 620), (170, 880), (690, 880), (900, 620)):
            shape(d, (x, top_y, x + 250, GROUND), (92, 72, 60), 4)
            d.polygon((x - 25, top_y, x + 20, top_y - 60, x + 230, top_y - 60, x + 275, top_y),
                      fill=(62, 48, 42), outline=INK, width=7)
            shape(d, (x + 90, top_y + 120, x + 165, top_y + 210), (238, 205, 120), 4)
    elif name == "heaven":
        for r in (420, 700, 980):
            d.ellipse((540 - r, 1100 - r, 540 + r, 1100 + r), outline=(232, 214, 165), width=4)
        shape(d, (250, 760, 830, 1420), (190, 158, 82), 40)
        d.line((540, 800, 540, 1420), fill=(250, 232, 180), width=10)
        for x, y in ((290, 830), (580, 830), (290, 1040), (580, 1040)):
            shape(d, (x, y, x + 210, y + 160), (170, 140, 72), 6)
    elif name == "snow_town":
        for i, colour in enumerate(((214, 62, 62), (246, 190, 40), (52, 164, 96), (70, 110, 214))):
            x = i * 280 - 20
            shape(d, (x, 900 + (i % 2) * 90, x + 240, GROUND), colour, 8)
            d.polygon((x - 30, 900 + (i % 2) * 90, x + 120, 740 + (i % 2) * 90, x + 270, 900 + (i % 2) * 90),
                      fill=(250, 252, 255), outline=INK, width=7)
    elif name == "riverbank":
        d.rectangle((0, 1150, W, GROUND), fill=(36, 40, 72))
        for _ in range(25):
            x, y = rng.randrange(W), rng.randrange(1180, 1450)
            d.line((x, y, x + 90, y), fill=(120, 110, 150), width=5)
    elif name == "space":
        shape(d, (90, 560, 420, 890), (214, 120, 70))
        d.arc((10, 660, 500, 790), 0, 180, fill=(240, 214, 150), width=16)
        shape(d, (790, 880, 960, 1050), (80, 150, 220))
    else:
        for x in (90, 760):
            shape(d, (x, 560, x + 230, 850), (16, 20, 44), 10)
            d.line((x + 115, 560, x + 115, 850), fill=INK, width=7)
    floor = {"snow_town": (236, 244, 252), "heaven": (104, 100, 128)}.get(name, (58, 44, 36))
    d.rectangle((0, GROUND, W, H), fill=floor)
    d.line((0, GROUND, W, GROUND), fill=INK, width=8)
    return img


def character(d, kind: str, x: float, t: float, talking: bool, landed: float):
    """Draw one puppet with its feet on the ground. `landed` drives follow-through wobble."""
    wobble = math.sin(landed * 18) * math.exp(-landed * 4) * 28 if landed >= 0 else 0
    breathe = math.sin(t * 2.4 + x) * 7
    hop = 0.0
    if 0 <= t < 0.2:  # anticipation: crouch before rising
        hop = math.sin(t / 0.2 * math.pi) * 30
    elif 0.2 <= t < 0.7:
        hop = -math.sin(ease((t - 0.2) / 0.5) * math.pi) * 80
    y = GROUND + 40 + hop
    block = kind.startswith("block")
    skin = {"deity": (112, 140, 176), "shadow": (18, 16, 26)}.get(kind, (176, 122, 88))
    cloth = {"grandma": (232, 228, 218), "man": (64, 126, 104), "woman": (190, 62, 70), "child": (240, 178, 50),
             "shadow": (90, 96, 108), "deity": (202, 160, 56), "block_boy": (50, 110, 214),
             "block_girl": (222, 70, 130)}[kind]
    scale = 0.75 if kind == "child" else 1.0
    s = lambda v: v * scale
    radius = 6 if block else 55
    for side in (-1, 1):
        shape(d, (x + side * s(60) - s(40), y - s(190), x + side * s(60) + s(40), y), INK if block else skin, radius)
    body_top = y - s(560) + breathe
    shape(d, (x - s(150), body_top, x + s(150), y - s(160)), cloth, 8 if block else 90)
    for side in (-1, 1):
        swing = wobble * side + math.sin(t * 2 + side) * 10
        sx, sy = x + side * s(150), body_top + s(70)
        hx, hy = sx + side * s(55) + swing, sy + s(230)
        if talking and side == 1:
            hx, hy = sx + s(120) + swing, sy + s(40)
        d.line((sx, sy, hx, hy), fill=INK, width=int(s(66)))
        d.line((sx, sy, hx, hy), fill=cloth, width=int(s(50)))
        shape(d, (hx - s(36), hy - s(36), hx + s(36), hy + s(36)), skin, 6 if block else 36)
    cy = body_top - s(130) + breathe * 0.5
    head = (x - s(150), cy - s(165), x + s(150), cy + s(150))
    if kind == "woman":
        shape(d, (x - s(185), cy - s(200), x + s(185), cy + s(190)), (28, 20, 22), 140)
    shape(d, head, skin, 30 if block else 150)
    if kind == "grandma":
        d.chord(head, 180, 360, fill=(236, 236, 232), outline=INK, width=7)
        shape(d, (x - s(70), cy - s(225), x + s(70), cy - s(140)), (236, 236, 232), 45)
    elif kind in ("man", "child", "woman"):
        d.chord(head, 195, 345, fill=(28, 20, 22), outline=INK, width=7)
    elif kind == "deity":
        d.polygon((x - s(120), cy - s(115), x, cy - s(330), x + s(120), cy - s(115)), fill=(224, 184, 70), outline=INK, width=7)
        shape(d, (x - s(24), cy - s(200), x + s(24), cy - s(152)), (150, 46, 52))
    elif block:
        for i in range(-2, 3):
            d.polygon((x + i * 60 - 48, cy - 130, x + i * 60 + wobble * 0.4, cy - 235, x + i * 60 + 48, cy - 130),
                      fill=(246, 204, 66) if kind == "block_boy" else (70, 40, 90), outline=INK, width=6)
    blink = (t + x / 300) % 3.1 < 0.12
    for side in (-1, 1):
        ex, ey = x + side * s(62), cy - s(10)
        if kind == "shadow":
            d.ellipse((ex - 16, ey - 16, ex + 16, ey + 16), fill=(245, 245, 255))
            continue
        if blink:
            d.line((ex - s(30), ey, ex + s(30), ey), fill=INK, width=8)
        else:
            shape(d, (ex - s(34), ey - s(28), ex + s(34), ey + s(28)), (255, 255, 255))
            d.ellipse((ex - s(13), ey - s(13), ex + s(13), ey + s(13)), fill=INK)
        d.line((ex - s(34), ey - s(55) - side * 8, ex + s(34), ey - s(55) + side * 8), fill=INK, width=9)
        if kind == "grandma":
            d.ellipse((ex - 55, ey - 55, ex + 55, ey + 55), outline=INK, width=8)
    if kind != "shadow":
        mouth = (10 + 24 * abs(math.sin(t * 13))) if talking else 6
        shape(d, (x - s(40), cy + s(70), x + s(40), cy + s(70) + s(mouth)), (110, 44, 40), int(s(10)))


def spotlight(cx: int, cy: int) -> Image.Image:
    """One bright area per shot; everything else falls into shade."""
    mask = Image.new("L", (W // 4, H // 4), 105)
    ImageDraw.Draw(mask).ellipse(((cx - 430) // 4, (cy - 620) // 4, (cx + 430) // 4, (cy + 620) // 4), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(45)).resize((W, H)).convert("RGB")


def caption(img: Image.Image, words: str):
    d = ImageDraw.Draw(img)
    f = font(92)
    parts = words.split()
    total = d.textlength(words, font=f)
    if total > W - 120:
        f = font(int(92 * (W - 120) / total))
        total = d.textlength(words, font=f)
    x = (W - total) / 2
    for i, word in enumerate(parts):
        d.text((x, 1620), word, font=f, fill=(255, 214, 40) if i == len(parts) - 1 else (255, 255, 255),
               stroke_width=9, stroke_fill=(0, 0, 0))
        x += d.textlength(word + " ", font=f)


def title_card(img: Image.Image, title: str):
    d = ImageDraw.Draw(img)
    words, lines = title.split(), [""]
    f = font(110)
    for word in words:
        trial = (lines[-1] + " " + word).strip()
        if d.textlength(trial, font=f) > W - 180 and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    for i, line in enumerate(lines[:3]):
        d.text((W / 2, 440 + i * 145), line, font=f, anchor="mm", fill=(255, 214, 40), stroke_width=12, stroke_fill=(0, 0, 0))


def render_video(scenes: list[dict], title: str, durations: list[float], destination: Path):
    """Each scene: background, characters, line. Camera always pushes in (tension) or pulls back (reveal)."""
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "21", "-pix_fmt", "yuv420p", str(destination)], stdin=subprocess.PIPE)
    for index, (scene, seconds) in enumerate(zip(scenes, durations)):
        base = background(scene["background"], index)
        cast = scene["characters"][:2]
        xs = [540] if len(cast) == 1 else [300, 780]
        light = spotlight(xs[0], 1050)
        words = scene["line"].split()
        chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)]
        frames = max(1, round(seconds * FPS))
        pull_back = index == len(scenes) - 1
        for n in range(frames):
            t = n / FPS
            img = base.copy()
            d = ImageDraw.Draw(img)
            for i, (kind, x) in enumerate(zip(cast, xs)):
                character(d, kind, x, t, talking=i == 0 and n < frames - 6, landed=t - 0.7)
            img = ImageChops.multiply(img, light)
            progress = ease(n / frames)
            zoom = 1.14 - 0.12 * progress if pull_back else 1.02 + 0.12 * progress
            cw, ch = W / zoom, H / zoom
            left, top = (W - cw) / 2, (H - ch) * 0.55
            img = img.resize((W, H), Image.BILINEAR, box=(left, top, left + cw, top + ch))
            if index == 0 and t < 1.5:
                title_card(img, title)
            caption(img, chunks[min(len(chunks) - 1, int(n / frames * len(chunks)))])
            proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg could not encode the video.")


def sound_bed(durations: list[float], destination: Path):
    """Low drone, a whoosh on each cut, a thud on each landing and one silence before the last line."""
    rng = random.Random(7)
    total = int(sum(durations) * RATE)
    buf = [0.0] * total
    for i in range(total):
        t = i / RATE
        buf[i] = 0.045 * math.sin(2 * math.pi * 73 * t) + 0.03 * math.sin(2 * math.pi * 110 * t) * math.sin(t * 0.7)
    start = 0.0
    for seconds in durations:
        first = int(start * RATE)
        smooth = 0.0
        for i in range(int(0.35 * RATE)):
            if first + i < total:
                smooth += 0.12 * (rng.uniform(-1, 1) - smooth)
                buf[first + i] += smooth * 0.6 * math.sin(math.pi * i / (0.35 * RATE))
        land = first + int(0.7 * RATE)
        for i in range(int(0.25 * RATE)):
            if land + i < total:
                buf[land + i] += 0.35 * math.sin(2 * math.pi * 65 * i / RATE) * math.exp(-i / (0.06 * RATE))
        start += seconds
    last = int(sum(durations[:-1]) * RATE)
    for i in range(max(0, last - int(0.7 * RATE)), min(total, last)):
        buf[i] = 0.0
    with wave.open(str(destination), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(array("h", (int(max(-1, min(1, v)) * 32000) for v in buf)).tobytes())
