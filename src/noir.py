"""Flat 2D night-story art: dark frames, one warm light, soft grain and small captions."""
from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from src import render

W, H, FPS = render.W, render.H, render.FPS
PAD = 1.14  # art is drawn a little larger than the frame so the camera can move
SS = 2      # supersampling for smooth edges
SHOTS = ("house", "window", "face", "tawa", "hands", "moon", "eyes", "door", "lamp", "phone", "clock", "earth")
PEOPLE = ("grandma", "woman", "man", "child")
TIMES = ("night", "dawn")
PLATES = ("roti", "empty", "flipped", "none")
SKIN, SKIN_DARK, SILHOUETTE = (146, 92, 64), (110, 66, 46), (7, 9, 16)


class Canvas:
    """Draws in 1080x1920 coordinates on a supersampled image."""

    def __init__(self, top, bottom):
        self.k = PAD * SS
        size = (round(W * self.k), round(H * self.k))
        column = Image.new("RGB", (1, 256))
        for y in range(256):
            column.putpixel((0, y), tuple(int(a + (b - a) * y / 255) for a, b in zip(top, bottom)))
        self.img = column.resize(size, Image.BILINEAR)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def pts(self, values):
        return [v * self.k for v in values]

    def ellipse(self, cx, cy, rx, ry, fill, outline=None, width=0):
        self.d.ellipse(self.pts((cx - rx, cy - ry, cx + rx, cy + ry)), fill=fill, outline=outline,
                       width=round(width * self.k))

    def rect(self, x0, y0, x1, y1, fill, radius=0):
        self.d.rounded_rectangle(self.pts((x0, y0, x1, y1)), radius * self.k, fill=fill)

    def poly(self, points, fill):
        self.d.polygon([(x * self.k, y * self.k) for x, y in points], fill=fill)

    def line(self, points, fill, width):
        self.d.line([(x * self.k, y * self.k) for x, y in points], fill=fill, width=round(width * self.k), joint="curve")

    def arc(self, cx, cy, rx, ry, start, end, fill, width):
        self.d.arc(self.pts((cx - rx, cy - ry, cx + rx, cy + ry)), start, end, fill=fill, width=round(width * self.k))

    def glow(self, cx, cy, radius, colour, strength):
        small = (self.img.width // 16, self.img.height // 16)
        mask = Image.new("L", small, 0)
        k = self.k / 16
        ImageDraw.Draw(mask).ellipse(((cx - radius) * k, (cy - radius) * k, (cx + radius) * k, (cy + radius) * k),
                                     fill=strength)
        mask = mask.filter(ImageFilter.GaussianBlur(radius * k / 3)).resize(self.img.size, Image.BILINEAR)
        self.img.paste(Image.new("RGB", self.img.size, colour), (0, 0), mask)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def done(self) -> Image.Image:
        return self.img.resize((round(W * PAD), round(H * PAD)), Image.LANCZOS)


def tree(c, x, y, scale, colour):
    rng = random.Random(4)
    c.poly([(x - 28 * scale, y), (x - 14 * scale, y - 380 * scale), (x + 14 * scale, y - 380 * scale),
            (x + 28 * scale, y)], colour)
    for dx in (-110, 110):
        c.line([(x, y - 230 * scale), (x + dx * scale, y - 370 * scale)], colour, 18 * scale)
    for _ in range(46):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0, 1) ** 0.5
        c.ellipse(x + math.cos(a) * r * 190 * scale, y - 450 * scale + math.sin(a) * r * 170 * scale,
                  48 * scale, 48 * scale, colour)


def plate(c, x, y, state):
    c.ellipse(x, y + 26, 205, 58, (12, 10, 10, 190))
    if state == "flipped":
        c.ellipse(x, y, 195, 56, (60, 52, 48))
        c.ellipse(x, y - 12, 140, 34, (190, 148, 66))
        return
    c.ellipse(x, y, 205, 60, (196, 154, 70))
    c.ellipse(x, y - 4, 165, 45, (158, 116, 46))
    if state == "roti":
        roti(c, x, y - 8, 150, 40)
    elif state == "empty":
        c.arc(x - 20, y - 6, 110, 24, 190, 320, (232, 224, 208), 9)


def roti(c, x, y, rx, ry):
    rng = random.Random(9)
    c.ellipse(x, y, rx, ry, (214, 170, 108))
    c.ellipse(x - rx * 0.12, y - ry * 0.14, rx * 0.68, ry * 0.66, (228, 188, 126))
    for _ in range(22):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.1, 0.85)
        s = rng.uniform(0.04, 0.11)
        c.ellipse(x + math.cos(a) * r * rx, y + math.sin(a) * r * ry, rx * s, ry * s, (164, 108, 52, 200))


def hand(c, x, y, facing=1, bangles=True):
    c.poly([(x - facing * 430, y - 90), (x - facing * 80, y - 46), (x - facing * 80, y + 48),
            (x - facing * 430, y + 60)], (178, 172, 164))
    c.ellipse(x, y, 90, 62, SKIN)
    for i in range(4):
        yy = y - 44 + i * 31
        c.rect(min(x + facing * 30, x + facing * 150), yy - 14, max(x + facing * 30, x + facing * 150), yy + 14,
               SKIN if i % 2 else (138, 86, 60), 14)
    c.rect(min(x - facing * 40, x + facing * 50), y - 84, max(x - facing * 40, x + facing * 50), y - 46, SKIN, 18)
    if bangles:
        for dx, colour in ((-92, (58, 140, 82)), (-112, (170, 46, 44))):
            c.line([(x + facing * dx, y - 52), (x + facing * dx, y + 52)], colour, 16)


def face(c, who):
    cx, cy = 540, 760
    hair = {"grandma": (214, 210, 204), "woman": (22, 16, 18), "man": (20, 15, 14), "child": (26, 18, 16)}[who]
    cloth = {"grandma": (198, 194, 186), "woman": (126, 38, 46), "man": (52, 74, 92), "child": (170, 112, 40)}[who]
    if who in ("grandma", "woman"):
        c.ellipse(cx, cy - 20, 330, 390, cloth)
        c.poly([(cx - 330, cy - 20), (cx + 330, cy - 20), (cx + 390, cy + 640), (cx - 390, cy + 640)], cloth)
    else:
        c.rect(cx - 330, cy + 270, cx + 330, cy + 700, cloth, 150)
    c.rect(cx - 80, cy + 190, cx + 80, cy + 330, SKIN_DARK, 30)
    c.ellipse(cx, cy - 20, 222, 292, hair)
    c.ellipse(cx, cy + 28, 198, 252, SKIN)
    c.ellipse(cx, cy + 60, 150, 190, (156, 100, 70))
    if who in ("man", "child"):
        c.poly([(cx - 205, cy - 60), (cx - 150, cy - 280), (cx + 40, cy - 320), (cx + 215, cy - 160),
                (cx + 190, cy - 70), (cx + 90, cy - 180), (cx - 110, cy - 150)], hair)
    else:
        c.arc(cx, cy + 20, 190, 236, 200, 340, hair, 30)
    for side in (-1, 1):
        ex = cx + side * 88
        c.arc(ex, cy - 6, 66, 42, 200, 340, (52, 32, 26), 12)
        c.ellipse(ex, cy + 6, 44, 23, (228, 220, 208))
        c.ellipse(ex, cy + 6, 21, 21, (50, 28, 20))
        c.ellipse(ex, cy + 6, 10, 10, (8, 5, 5))
        c.ellipse(ex + 7, cy - 1, 5, 5, (255, 244, 222))
        c.arc(ex, cy + 2, 46, 28, 195, 345, (60, 36, 28), 9)
        c.arc(ex, cy + 14, 50, 30, 30, 150, SKIN_DARK, 6)
        if who == "grandma":
            c.arc(cx + side * 104, cy + 130, 40, 74, 110 if side > 0 else 0, 180 if side > 0 else 70, SKIN_DARK, 6)
    c.line([(cx + 4, cy + 20), (cx - 24, cy + 106), (cx + 2, cy + 120), (cx + 28, cy + 108)], SKIN_DARK, 9)
    c.ellipse(cx, cy + 172, 56, 17, (96, 46, 40))
    c.line([(cx - 56, cy + 170), (cx + 56, cy + 170)], (64, 28, 26), 7)
    if who in ("grandma", "woman"):
        c.ellipse(cx, cy - 94, 17, 17, (168, 30, 34))
        c.ellipse(cx - 30, cy + 110, 7, 7, (224, 184, 84))
    if who == "man":
        c.arc(cx, cy + 186, 88, 48, 200, 340, hair, 22)


def scene_art(scene: dict) -> Image.Image:
    shot, when, who = scene["shot"], scene.get("time", "night"), scene.get("who", "grandma")
    night = when == "night"
    if shot == "house":
        c = Canvas((10, 14, 34), (26, 34, 62))
        c.glow(250, 300, 190, (130, 140, 175), 100)
        c.ellipse(250, 300, 74, 74, (188, 194, 208))
        tree(c, 930, 1430, 1.35, SILHOUETTE)
        c.rect(130, 800, 780, 1430, (66, 60, 66))
        c.rect(105, 750, 805, 815, (46, 42, 50), 8)
        c.glow(345, 1040, 330, (214, 134, 62), 150)
        c.rect(200, 915, 490, 1175, (240, 178, 92))
        for i, x in enumerate((235, 305, 372, 440)):
            c.ellipse(x, 1055 + i % 2 * 14, 24, 26, (34, 18, 12))
            c.rect(x - 32, 1076 + i % 2 * 14, x + 32, 1175, (34, 18, 12), 28)
        for x in (272, 345, 418):
            c.line([(x, 915), (x, 1175)], (46, 28, 20), 9)
        c.rect(570, 1070, 710, 1430, (22, 18, 16))
        c.rect(0, 1425, 1080, 1920, (8, 10, 20))
    elif shot == "window":
        c = Canvas((30, 24, 22), (16, 14, 16))
        c.glow(540, 700, 760, (96, 86, 80), 110 if night else 170)
        c.rect(140, 260, 940, 1180, (52, 34, 24), 6)
        sky = Canvas((18, 28, 62), (70, 96, 142)) if night else Canvas((120, 138, 156), (196, 204, 212))
        if night:
            sky.ellipse(380, 440, 46, 46, (186, 200, 224))
        tree(sky, 800, 1150, 1.0, SILHOUETTE if night else (42, 50, 60))
        if scene.get("figure"):
            sky.ellipse(520, 800, 120, 145, SILHOUETTE)
            sky.rect(330, 920, 710, 1300, SILHOUETTE, 160)
        box = tuple(round(v * c.k) for v in (172, 292, 908, 1148))
        c.img.paste(sky.img.crop(box), box[:2])
        c.d = ImageDraw.Draw(c.img, "RGBA")
        for x in range(245, 900, 92):
            c.line([(x, 290), (x, 1150)], (18, 16, 20), 13)
        for y in (560, 840):
            c.line([(172, y), (908, y)], (18, 16, 20), 11)
        c.rect(95, 1150, 985, 1215, (86, 78, 74), 8)
        if scene.get("plate", "none") != "none":
            plate(c, 540, 1140, scene["plate"])
    elif shot == "face":
        c = Canvas((6, 5, 6), (20, 12, 8))
        c.glow(540, 900, 620, (104, 62, 30), 150)
        face(c, who)
        c.glow(540, 1420, 420, (214, 140, 56), 110)
        c.ellipse(540, 1420, 13, 40, (255, 218, 138))
    elif shot == "tawa":
        c = Canvas((18, 12, 10), (10, 8, 9))
        c.glow(540, 720, 520, (206, 82, 22), 165)
        c.ellipse(540, 720, 345, 325, (16, 13, 13))
        c.ellipse(540, 712, 318, 298, (38, 32, 30))
        roti(c, 540, 712, 222, 214)
        hand(c, 390, 520)
        c.ellipse(540, 1270, 320, 82, (132, 134, 140))
        c.ellipse(540, 1262, 272, 62, (168, 170, 176))
        if scene.get("plate") == "roti":
            roti(c, 540, 1250, 236, 56)
    elif shot == "hands":
        c = Canvas((6, 8, 18), (18, 10, 12))
        c.ellipse(700, 850, 470, 470, (28, 40, 68, 190))
        c.poly([(0, 1090), (1080, 990), (1080, 1920), (0, 1920)], (70, 30, 34, 225))
        hand(c, 690, 975, facing=-1, bangles=False)
        hand(c, 430, 940)
    elif shot == "moon":
        c = Canvas((8, 14, 24), (6, 8, 16))
        c.glow(540, 860, 720, (100, 122, 150), 140)
        c.ellipse(540, 860, 450, 450, (178, 180, 190))
        c.ellipse(470, 770, 270, 215, (190, 194, 206))
        rng = random.Random(2)
        for _ in range(34):
            a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.2, 0.9) * 420
            c.ellipse(540 + math.cos(a) * r, 860 + math.sin(a) * r, rng.uniform(12, 44), rng.uniform(10, 30),
                      (168, 140, 120, 150))
        for x, y, r in ((70, 760, 90), (110, 900, 70), (60, 1010, 105)):
            c.ellipse(x, y, r, r, SILHOUETTE)
    elif shot == "eyes":
        c = Canvas((14, 11, 10), (22, 27, 36))
        c.rect(0, 320, 1080, 420, (34, 24, 16))
        c.rect(0, 420, 1080, 1010, (3, 3, 6))
        c.ellipse(540, 880, 290, 110, (10, 10, 15))
        for x in (430, 650):
            c.glow(x, 730, 70, (170, 176, 190), 140)
            c.ellipse(x, 730, 34, 20, (236, 238, 232))
            c.ellipse(x, 730, 10, 10, (8, 8, 10))
        if scene.get("plate", "roti") != "none":
            plate(c, 540, 1190, scene.get("plate", "roti"))
    elif shot == "door":
        c = Canvas((14, 12, 14), (8, 8, 10))
        c.rect(250, 330, 830, 1440, (60, 38, 24), 10)
        c.rect(290, 370, 790, 1440, (16, 24, 48))
        c.glow(540, 780, 330, (80, 104, 160), 150)
        c.ellipse(560, 780, 100, 122, SILHOUETTE)
        c.poly([(400, 1440), (440, 930), (680, 930), (720, 1440)], SILHOUETTE)
        for x in (520, 600):
            c.ellipse(x, 776, 12, 8, (238, 240, 234))
        c.poly([(290, 370), (430, 440), (430, 1390), (290, 1440)], (84, 52, 30))
        c.ellipse(400, 920, 13, 13, (206, 164, 80))
        c.poly([(290, 1440), (790, 1440), (1000, 1920), (80, 1920)], (44, 34, 28))
    elif shot == "lamp":
        c = Canvas((8, 7, 9), (20, 13, 9))
        c.glow(540, 800, 640, (190, 108, 36), 175)
        c.ellipse(540, 790, 42, 118, (255, 190, 80))
        c.ellipse(540, 830, 22, 70, (255, 240, 190))
        c.poly([(290, 930), (790, 930), (690, 1060), (390, 1060)], (132, 66, 34))
        c.ellipse(540, 930, 250, 44, (164, 88, 44))
        c.rect(0, 1085, 1080, 1920, (24, 16, 14))
    elif shot == "phone":
        c = Canvas((7, 8, 14), (14, 12, 16))
        c.glow(540, 820, 620, (60, 104, 170), 150)
        c.rect(330, 400, 750, 1260, (20, 20, 26), 60)
        c.rect(356, 450, 724, 1200, (38, 60, 100), 36)
        for i in range(19):
            h = 30 + abs(math.sin(i * 1.7)) * 190
            c.rect(385 + i * 17, 820 - h / 2, 395 + i * 17, 820 + h / 2, (224, 232, 250), 5)
        c.ellipse(540, 1080, 56, 56, (200, 66, 60))
        hand(c, 330, 1180, bangles=False)
    elif shot == "clock":
        c = Canvas((10, 9, 12), (18, 13, 10))
        c.glow(540, 820, 620, (150, 112, 62), 140)
        c.ellipse(540, 820, 340, 340, (58, 38, 26))
        c.ellipse(540, 820, 296, 296, (214, 204, 184))
        for i in range(12):
            a = i * math.pi / 6
            c.line([(540 + math.sin(a) * 240, 820 - math.cos(a) * 240),
                    (540 + math.sin(a) * 276, 820 - math.cos(a) * 276)], (40, 30, 26), 12)
        c.line([(540, 820), (528, 590)], (30, 22, 20), 20)
        c.line([(540, 820), (398, 735)], (30, 22, 20), 26)
        c.ellipse(540, 820, 24, 24, (150, 46, 40))
    else:  # earth
        c = Canvas((5, 7, 18), (8, 9, 20))
        rng = random.Random(5)
        for _ in range(140):
            c.ellipse(rng.randrange(1080), rng.randrange(1920), 3, 3, (210, 214, 232, 160))
        c.glow(540, 860, 560, (52, 100, 180), 140)
        c.ellipse(540, 860, 320, 320, (44, 92, 160))
        for x, y, rx, ry in ((450, 760, 130, 85), (610, 920, 100, 150), (690, 720, 60, 44), (400, 1000, 70, 46)):
            c.ellipse(x, y, rx, ry, (72, 132, 92))
        c.arc(540, 860, 470, 180, 0, 360, (206, 190, 150, 150), 5)
        c.ellipse(1000, 895, 34, 34, (222, 214, 190))
    return c.done()


def overlays() -> tuple[Image.Image, Image.Image]:
    """A vignette and a soft grain shared by every frame."""
    mask = Image.new("L", (W // 8, H // 8), 70)
    ImageDraw.Draw(mask).ellipse((-18, 8, W // 8 + 18, H // 8 - 32), fill=255)
    vignette = mask.filter(ImageFilter.GaussianBlur(24)).resize((W, H), Image.BILINEAR).convert("RGB")
    rng = random.Random(1)
    noise = Image.frombytes("L", (W // 6, H // 6), bytes(rng.randrange(236, 256) for _ in range((W // 6) * (H // 6))))
    grain = noise.filter(ImageFilter.GaussianBlur(0.7)).resize((W, H), Image.BICUBIC).convert("RGB")
    return vignette, grain


def caption(img: Image.Image, words: str, accent):
    d = ImageDraw.Draw(img)
    f = render.font(58, words)
    total = d.textlength(words, font=f)
    if total > W - 140:
        f = render.font(int(58 * (W - 140) / total), words)
        total = d.textlength(words, font=f)
    parts = words.split()
    key = max(range(len(parts)), key=lambda i: len(parts[i]))
    x = (W - total) / 2
    for i, word in enumerate(parts):
        d.text((x, 1340), word, font=f, fill=accent if i == key else (240, 236, 228), stroke_width=4,
               stroke_fill=(8, 6, 6))
        x += d.textlength(word + " ", font=f)


def title_card(img: Image.Image, title: str, number: int):
    d = ImageDraw.Draw(img)
    label = f"—  KAHANI NO. {number}  —"
    d.text((W / 2, 190), label, font=render.font(34, "a"), anchor="mm", fill=(170, 160, 148))
    size = 100
    while size > 50 and d.textlength(title, font=render.font(size, title)) > W - 120:
        size -= 6
    d.text((W / 2, 285), title, font=render.font(size, title), anchor="mm", fill=(236, 226, 208),
           stroke_width=4, stroke_fill=(20, 12, 8))


def render_video(scenes: list[dict], title: str, durations: list[float], destination: Path, number: int = 1):
    vignette, grain = overlays()
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "20", "-pix_fmt", "yuv420p", str(destination)], stdin=subprocess.PIPE)
    for index, (scene, seconds) in enumerate(zip(scenes, durations)):
        art = scene_art(scene)
        shade = ImageChops.multiply(vignette, grain)
        words = (scene.get("caption") or scene["line"]).split()
        chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)]
        accent = (240, 92, 76) if scene["shot"] in ("eyes", "door", "window") else (238, 176, 74)
        rng = random.Random(index)
        motes = [(rng.uniform(0, W), rng.uniform(200, 1500), rng.uniform(1.5, 3.5)) for _ in range(26)]
        frames = max(1, round(seconds * FPS))
        for n in range(frames):
            t = n / FPS
            progress = render.ease(n / frames)
            zoom = 1.11 - 0.09 * progress if index % 2 else 1.02 + 0.09 * progress
            cw, ch = art.width / zoom, art.height / zoom
            left, top = (art.width - cw) / 2, (art.height - ch) * 0.46
            img = art.resize((W, H), Image.BILINEAR, box=(left, top, left + cw, top + ch))
            img = ImageChops.multiply(img, shade)
            if scene["shot"] in ("face", "lamp", "tawa", "house"):  # flame flicker
                flicker = 0.955 + 0.03 * math.sin(t * 11) + 0.015 * math.sin(t * 27)
                img = img.point(lambda v, f=flicker: int(v * f))
            d = ImageDraw.Draw(img)
            for x, y, r in motes:
                px, py = x + math.sin(t + y) * 14, (y - t * 16) % 1500
                d.ellipse((px - r, py - r, px + r, py + r), fill=(120, 112, 104))
            if index == 0 and t < 2.6:
                title_card(img, title, number)
            caption(img, chunks[min(len(chunks) - 1, int(n / frames * len(chunks)))], accent)
            if t < 0.25:  # soft cut from black
                img = img.point(lambda v, f=0.35 + 2.6 * t: int(v * f))
            proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg could not encode the video.")
