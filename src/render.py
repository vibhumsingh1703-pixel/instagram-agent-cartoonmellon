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


def font(size: int, text: str = "") -> ImageFont.FreeTypeFont:
    latin = ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",) if text.isascii() else ()
    for path in latin + ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
                 "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise RuntimeError("No Devanagari font is installed.")


def shape(d, box, fill, radius=None):
    if radius is None:
        d.ellipse(box, fill=fill, outline=INK, width=7)
    else:
        d.rounded_rectangle(box, radius, fill=fill, outline=INK, width=7)


def star(d, x, y, r, fill=(232, 196, 92)):
    points = [(x + (r if i % 2 == 0 else r * 0.45) * math.sin(i * math.pi / 5),
               y - (r if i % 2 == 0 else r * 0.45) * math.cos(i * math.pi / 5)) for i in range(10)]
    d.polygon(points, fill=fill, outline=INK, width=3)


def glow(img, x, y, r, colour, strength=170):
    mask = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(mask).ellipse(((x - r) // 4, (y - r) // 4, (x + r) // 4, (y + r) // 4), fill=strength)
    img.paste(Image.new("RGB", (W, H), colour), (0, 0), mask.filter(ImageFilter.GaussianBlur(r // 10)).resize((W, H)))


def cloud(d, x, y, r, fill=(92, 90, 112)):
    for dx, dy, k in ((-1.25, 0.25, 0.75), (1.25, 0.25, 0.75), (0, -0.2, 1.1)):
        cx, cy, q = x + dx * r, y + dy * r, k * r
        shape(d, (cx - q, cy - q, cx + q, cy + q), fill)
        for a in range(200, 345, 20):
            px, py = cx + q * 0.78 * math.cos(math.radians(a)), cy + q * 0.78 * math.sin(math.radians(a))
            d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=(205, 196, 176))
        d.arc((cx - q * 0.45, cy - q * 0.35, cx + q * 0.45, cy + q * 0.55), 180, 360, fill=(178, 170, 160), width=14)


def block(d, box, fill, depth=34):
    """A soft-lit toy block: front, lit top and shaded side."""
    x0, y0, x1, y1 = box
    top = tuple(min(255, int(c * 1.22 + 20)) for c in fill)
    side = tuple(int(c * 0.68) for c in fill)
    d.polygon((x0, y0, x0 + depth, y0 - depth, x1 + depth, y0 - depth, x1, y0), fill=top, outline=INK, width=4)
    d.polygon((x1, y0, x1 + depth, y0 - depth, x1 + depth, y1 - depth, x1, y1), fill=side, outline=INK, width=4)
    d.rectangle(box, fill=fill, outline=INK, width=4)


def background(name: str, seed: int) -> Image.Image:
    rng = random.Random(seed)
    top, bottom = SKIES[name]
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = min(1, y / GROUND)
        d.line((0, y, W, y), fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    if name == "heaven":
        glow(img, 540, 1150, 760, (255, 232, 170), 235)
        d = ImageDraw.Draw(img)
        for a in range(195, 350, 19):
            dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
            for k in range(330, 1700, 34):
                d.ellipse((540 + dx * k - 4, 1100 + dy * k - 4, 540 + dx * k + 4, 1100 + dy * k + 4), fill=(226, 214, 178))
        for r in (430, 720, 1010):
            d.ellipse((540 - r, 1100 - r, 540 + r, 1100 + r), outline=(214, 198, 160), width=4)
    if name in ("village_night", "riverbank", "space", "heaven"):
        for _ in range(45):
            x, y = rng.randrange(W), rng.randrange(620)
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(226, 226, 236))
    if name == "heaven":
        for x, y, r in ((90, 180, 30), (230, 260, 24), (370, 170, 28), (720, 150, 22), (860, 290, 26), (990, 200, 40),
                        (680, 480, 24), (760, 580, 22)):
            star(d, x, y, r)
        moon = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(moon)
        md.ellipse((150, 330, 290, 470), fill=255)
        md.ellipse((192, 306, 326, 440), fill=0)
        img.paste((226, 206, 160), (0, 0), moon)
        d = ImageDraw.Draw(img)
        block_fill = (196, 164, 84)
        shape(d, (235, 780, 845, 1420), block_fill, 26)
        d.chord((235, 700, 845, 900), 180, 360, fill=block_fill, outline=INK, width=7)
        for x in (285, 570):
            for y in (860, 1045, 1230):
                shape(d, (x, y, x + 225, y + 150), (176, 144, 72), 8)
                for k in range(x + 25, x + 215, 32):
                    d.ellipse((k - 4, y + 71, k + 4, y + 79), fill=(248, 232, 180))
        shape(d, (490, 690, 590, 790), (214, 180, 92))
        shape(d, (522, 722, 558, 758), (130, 52, 56))
    elif name in ("village_night", "riverbank"):
        glow(img, 540, 280, 220, (150, 150, 190), 120)
        d = ImageDraw.Draw(img)
        shape(d, (445, 185, 635, 375), (214, 217, 230))
        for x, y, r in ((500, 250, 20), (565, 305, 13)):
            d.ellipse((x - r, y - r, x + r, y + r), fill=(176, 180, 198))
        if name == "village_night":
            d.polygon((420, 1500, 660, 1500, 610, 960, 470, 960), fill=(66, 50, 44))
            for x, y, w in ((-40, 620, 350), (770, 620, 350), (60, 940, 300), (720, 940, 300)):
                shape(d, (x, y, x + w, GROUND), (94, 74, 62), 4)
                d.polygon((x - 30, y, x + 25, y - 65, x + w - 25, y - 65, x + w + 30, y), fill=(60, 47, 42), outline=INK, width=7)
                shape(d, (x + 60, y + 130, x + 150, y + 240), (15, 18, 40), 4)
                shape(d, (x + w - 120, y + 290, x + w - 30, GROUND), (44, 28, 22), 4)
                glow(img, x + w - 165, y + 320, 95, (255, 206, 120), 150)
                d = ImageDraw.Draw(img)
                shape(d, (x + w - 182, y + 295, x + w - 148, y + 345), (244, 214, 140), 6)
        else:
            d.rectangle((0, 1150, W, GROUND), fill=(36, 40, 72))
            for _ in range(25):
                x, y = rng.randrange(W), rng.randrange(1180, 1450)
                d.line((x, y, x + 90, y), fill=(120, 110, 150), width=5)
    elif name == "snow_town":
        for i, colour in enumerate(((214, 62, 62), (246, 190, 40), (52, 164, 96), (70, 110, 214))):
            x, y = i * 280 - 30, 900 + (i % 2) * 90
            block(d, (x, y, x + 220, GROUND), colour)
            block(d, (x - 20, y - 70, x + 240, y), (240, 246, 255))
            block(d, (x + 60, y + 100, x + 150, y + 210), (255, 226, 120), 14)
        glow(img, 540, 1080, 420, (255, 236, 120), 190)
        d = ImageDraw.Draw(img)
        for x in (250, 780):
            block(d, (x, 620, x + 60, GROUND), (58, 40, 104))
        block(d, (220, 560, 870, 640), (232, 190, 70))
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


def toy(d, kind, x, y, breathe, wobble, talking, t):
    boy = kind == "block_boy"
    shirt = (52, 116, 224) if boy else (226, 72, 132)
    skin, hair = (240, 190, 148) if boy else (172, 112, 80), (250, 208, 62) if boy else (48, 44, 92)
    for side in (-1, 1):
        block(d, (x + side * 72 - 62, y - 230, x + side * 72 + 62, y - 40), (34, 44, 96))
        block(d, (x + side * 72 - 68, y - 50, x + side * 72 + 68, y), (240, 244, 250))
    top = y - 520 + breathe
    block(d, (x - 145, top, x + 145, y - 230), shirt)
    d.polygon((x, top + 60, x + 48, top + 130, x, top + 200, x - 48, top + 130), fill=(255, 196, 60), outline=INK, width=4)
    block(d, (x - 150, y - 262, x + 150, y - 228), (232, 186, 66), 20)
    for side in (-1, 1):
        lift = (130 if talking and side == 1 else 0) + wobble
        block(d, (x + side * 215 - 55, top + 30 - lift * 0.3, x + side * 215 + 55, top + 210 - lift), shirt)
        block(d, (x + side * 215 - 55, top + 210 - lift, x + side * 215 + 55, top + 285 - lift), skin)
    cy = top - 165 + breathe * 0.5
    block(d, (x - 135, cy - 130, x + 135, cy + 130), skin, 46)
    block(d, (x - 148, cy - 165, x + 148, cy - 90), hair, 50)
    for i in range(-2, 3):
        d.polygon((x + i * 56 - 34, cy - 92, x + i * 56 + 34, cy - 92, x + i * 56 + wobble * 0.4, cy - 30), fill=hair, outline=INK, width=4)
    for side in (-1, 1):
        ex = x + side * 58
        if (t + x / 300) % 3.1 < 0.12:
            d.line((ex - 30, cy + 15, ex + 30, cy + 15), fill=INK, width=8)
        else:
            d.ellipse((ex - 34, cy - 14, ex + 34, cy + 44), fill=(255, 255, 255), outline=INK, width=6)
            d.ellipse((ex - 17, cy - 2, ex + 17, cy + 32), fill=(196, 122, 40) if boy else (40, 170, 190))
            d.ellipse((ex - 7, cy + 4, ex + 5, cy + 16), fill=(255, 255, 255))
        d.line((ex - 32, cy - 34 - side * 9, ex + 32, cy - 34 + side * 9), fill=INK, width=10)
    mouth = 10 + 24 * abs(math.sin(t * 13)) if talking else 8
    d.rounded_rectangle((x - 36, cy + 68, x + 36, cy + 68 + mouth), 6, fill=(110, 44, 40), outline=INK, width=5)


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
    if block:
        return toy(d, kind, x, y, breathe, wobble, talking, t)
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
        shape(d, (hx - s(36), hy - s(36), hx + s(36), hy + s(36)), skin, 36)
        if kind == "deity":
            for jx, jy in ((sx, sy), ((sx + hx) / 2, (sy + hy) / 2)):
                shape(d, (jx - 26, jy - 26, jx + 26, jy + 26), skin)
            ux, uy = sx + side * 190, sy - 70 + wobble
            d.line((sx, sy, ux, uy), fill=INK, width=62)
            d.line((sx, sy, ux, uy), fill=skin, width=46)
            shape(d, (ux - 32, uy - 32, ux + 32, uy + 32), skin)
            if side == -1:
                star(d, ux, uy - 85, 62)
            else:
                shape(d, (ux - 30, uy - 120, ux + 30, uy - 30), (240, 232, 214))
        if kind == "grandma" and side == -1:
            shape(d, (hx - 46, hy + 30, hx + 46, hy + 140), (246, 218, 140), 14)
            d.polygon((hx - 64, hy + 34, hx, hy - 14, hx + 64, hy + 34), fill=(92, 80, 44), outline=INK, width=6)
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
    if kind in ("grandma", "man", "woman", "deity"):
        d.line((x, cy + s(5), x - s(14), cy + s(48), x + s(14), cy + s(50)), fill=INK, width=6)
        for i in range(-6, 7):
            bx, by = x + i * s(19), body_top + s(95) - (i * i) * s(2.6)
            shape(d, (bx - s(13), by - s(13), bx + s(13), by + s(13)), (224, 184, 70) if kind == "deity" else (104, 46, 36))
    if kind == "grandma":
        for side in (-1, 1):
            d.arc((x + side * s(95) - s(35), cy + s(20), x + side * s(95) + s(35), cy + s(120)), 100 if side < 0 else 0,
                  180 if side < 0 else 80, fill=INK, width=5)
    if kind != "shadow":
        mouth = (10 + 24 * abs(math.sin(t * 13))) if talking else 6
        shape(d, (x - s(40), cy + s(70), x + s(40), cy + s(70) + s(mouth)), (110, 44, 40), int(s(10)))


def spotlight(cx: int, cy: int) -> Image.Image:
    """One bright area per shot; everything else falls into shade."""
    mask = Image.new("L", (W // 4, H // 4), 105)
    ImageDraw.Draw(mask).ellipse(((cx - 430) // 4, (cy - 620) // 4, (cx + 430) // 4, (cy + 620) // 4), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(45)).resize((W, H)).convert("RGB")


def caption(img: Image.Image, words: str, accent=(255, 214, 40), style: str = ""):
    d = ImageDraw.Draw(img)
    size, y, base, edge = 88, 1400, (255, 255, 255), 10
    if style == "town":
        words, size, y = words.upper(), 96, 1150
    elif style:
        size, y, base, edge = 76, 1360, (246, 238, 220), 6
    f = font(size, words)
    parts = words.split()
    total = d.textlength(words, font=f)
    if total > W - 160:
        f = font(int(size * (W - 160) / total), words)
        total = d.textlength(words, font=f)
    x = (W - total) / 2
    key = max(range(len(parts)), key=lambda i: len(parts[i]))
    for i, word in enumerate(parts):
        d.text((x, y), word, font=f, fill=accent if i == key else base, stroke_width=edge, stroke_fill=(0, 0, 0))
        x += d.textlength(word + " ", font=f)


def title_card(img: Image.Image, title: str):
    d = ImageDraw.Draw(img)
    words, lines = title.split(), [""]
    f = font(110, title)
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
        picture = scene.get("image")
        base = Image.open(picture).convert("RGB") if picture else background(scene["background"], index)
        cast = [] if picture else scene["characters"][:2]
        xs = [300, 780] if len(cast) == 2 else [540]
        light = spotlight(xs[0], 1050)
        words = scene["line"].split()
        chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)]
        frames = max(1, round(seconds * FPS))
        pull_back = index == len(scenes) - 1
        close = index % 3 == 1 and not picture
        name = scene["background"]
        accent = {"village_night": (255, 82, 72), "heaven": (150, 232, 190)}.get(name, (255, 214, 40))
        front = None
        if name == "heaven" and not picture:
            front = Image.new("RGBA", (W, H))
            fd = ImageDraw.Draw(front)
            for cx, cy, r in ((90, 1640, 170), (990, 1640, 170), (540, 1720, 190)):
                cloud(fd, cx, cy, r)
        if name in ("snow_town", "heaven"):
            light = spotlight(xs[0], 1050).point(lambda v: 190 + v * 65 // 255)
        for n in range(frames):
            t = n / FPS
            img = base.copy()
            d = ImageDraw.Draw(img)
            for i, (kind, x) in enumerate(zip(cast, xs)):
                character(d, kind, x, t, talking=i == 0 and n < frames - 6, landed=t - 0.7)
            if front:
                img.paste(front, (int(math.sin(t * 0.8) * 14), 0), front)
            if not picture:
                img = ImageChops.multiply(img, light)
            progress = ease(n / frames)
            zoom = 1.14 - 0.12 * progress if pull_back else 1.02 + 0.12 * progress
            if close:
                zoom *= 1.55 if len(cast) == 1 else 1.3
            cw, ch = W / zoom, H / zoom
            left, top = (W - cw) / 2, (H - ch) * 0.55
            if close:
                left, top = min(W - cw, max(0, xs[0] - cw / 2)), min(H - ch, 960 - ch / 2)
            img = img.resize((W, H), Image.BILINEAR, box=(left, top, left + cw, top + ch))
            if index == 0 and t < 1.5:
                title_card(img, title)
            caption(img, chunks[min(len(chunks) - 1, int(n / frames * len(chunks)))], accent,
                    scene.get("style", "") if picture else "")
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
