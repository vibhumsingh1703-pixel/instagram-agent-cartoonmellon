"""The town's people: smooth blocky avatars with painted faces, clothes, hair and poses."""
from __future__ import annotations

import math
import zlib

from PIL import Image, ImageDraw

from . import engine as E

INK = (28, 22, 30)

# who: everything that makes one person recognisable. Names are what the story calls them.
CAST = {
    "milo": {"name": "Milo", "about": "the narrator, a curious boy in a red beanie", "skin": "#f3cda4",
             "style": "beanie", "hair": "#e23b3f", "top": "#12a594", "print": "bolt", "ink": "#ffd60a",
             "pants": "#23305c", "shoes": "#f4f4f6"},
    "ruby": {"name": "Ruby", "about": "Milo's brave best friend, a girl with a side ponytail", "skin": "#b9784c",
             "style": "ponytail", "hair": "#2a1a16", "bow": "#ff5fa2", "top": "#d6337c", "print": "stripe",
             "ink": "#ffffff", "pants": "#5b3aa8", "shoes": "#ff8fc0", "lashes": True},
    "mum": {"name": "Mum", "about": "Milo's mother", "skin": "#f0c49b", "style": "bun", "hair": "#6a3b22",
            "top": "#3f8f57", "print": "apron", "ink": "#fff4e2", "pants": "#4b4f7a", "shoes": "#c2554a",
            "lashes": True},
    "dad": {"name": "Dad", "about": "Milo's father", "skin": "#eec097", "style": "short", "hair": "#4a2a17",
            "top": "#2f6fd0", "print": "collar", "ink": "#ffffff", "pants": "#39404f", "shoes": "#6b4330",
            "size": 1.08},
    "hale": {"name": "Mr. Hale", "about": "the strict mayor in a dark suit", "skin": "#e8b98f", "style": "flat",
             "hair": "#191515", "top": "#1d2244", "print": "suit", "ink": "#d92f34", "pants": "#171b34",
             "shoes": "#1a1a20", "mustache": True, "size": 1.08},
    "otis": {"name": "Grandpa Otis", "about": "Milo's wise grandfather with glasses", "skin": "#eec39c",
             "style": "old", "hair": "#d9d9de", "top": "#e07b22", "print": "buttons", "ink": "#5b3414",
             "pants": "#6a5140", "shoes": "#4a3328", "glasses": True, "mustache": True},
    "zara": {"name": "Zara", "about": "a mysterious new girl with long hair", "skin": "#d79a6b", "style": "long",
             "hair": "#4b2a7a", "top": "#f3c216", "print": "heart", "ink": "#e23b3f", "pants": "#f2f2f4",
             "shoes": "#8a5cf0", "lashes": True},
    "theo": {"name": "Theo", "about": "a big confident boy with spiky hair", "skin": "#8f5a38", "style": "spiky",
             "hair": "#1c1210", "top": "#4cc35a", "print": "star", "ink": "#ffffff", "pants": "#2b3a66",
             "shoes": "#20232c", "size": 1.04},
    "nia": {"name": "Nia", "about": "Milo's little sister", "skin": "#f3cda4", "style": "pigtails",
            "hair": "#f2b632", "bow": "#3db8ff", "top": "#4ab4f0", "print": "star", "ink": "#ffd60a",
            "pants": "#e85d9a", "shoes": "#ffffff", "lashes": True, "size": 0.8},
    "stranger": {"name": "The Stranger", "about": "a hooded stranger nobody knows", "skin": "#c9b6a6",
                 "style": "hood", "hair": "#16131f", "top": "#241f36", "print": "moon", "ink": "#8ef0ff",
                 "pants": "#141220", "shoes": "#0f0e16", "size": 1.1},
}

FACES = ("smile", "happy", "neutral", "sad", "cry", "shocked", "scared", "angry", "smirk", "sleepy", "wow")
ACTIONS = ("idle", "talk", "walk", "run", "point", "wave", "cheer", "cry", "shocked", "scared", "hold", "sit",
           "sleep", "jump", "hug", "fight", "float", "drink", "knock", "think", "reach")


# ---------------------------------------------------------------- faces

def _face(spec: dict, mood: str, blink: bool, open_mouth: bool) -> Image.Image:
    s = 2  # draw large, shrink for smooth lines
    width, height = 284 * s, 272 * s
    image = Image.new("RGB", (width, height), spec["skin"])
    d = ImageDraw.Draw(image)

    def box(cx, cy, rx, ry):
        return [(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s]

    def line(points, width_=9, colour=INK):
        pts = [(x * s, y * s) for x, y in points]
        d.line(pts, fill=colour, width=width_ * s, joint="curve")
        for x, y in (pts[0], pts[-1]):
            r = width_ * s / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=colour)

    def arc(cx, cy, rx, ry, start, end, width_=9):
        steps = 20
        line([(cx + rx * math.cos(math.radians(start + (end - start) * i / steps)),
               cy + ry * math.sin(math.radians(start + (end - start) * i / steps))) for i in range(steps + 1)], width_)

    eyes = (90, 194)
    closed_smile = mood == "happy"
    big = mood in ("shocked", "scared", "wow")
    lashes = spec.get("lashes")

    for side, x in zip((-1, 1), eyes):
        if closed_smile:
            arc(x, 134, 24, 20, 200, 340, 10)
        elif mood == "cry":
            arc(x, 108, 26, 18, 30, 150, 10)
        elif mood == "sleepy" or blink:
            line([(x - 22, 126), (x + 22, 126)], 9)
        elif big:
            d.ellipse(box(x, 124, 29, 33), fill="white", outline=INK, width=6 * s)
            r = 11 if mood == "scared" else 16
            d.ellipse(box(x, 127, r, r + 3), fill=INK)
            d.ellipse(box(x + 6, 120, 6, 6), fill="white")
        else:
            d.ellipse(box(x, 124, 17, 23), fill=INK)
            d.ellipse(box(x + 6, 115, 7, 7), fill="white")
            d.ellipse(box(x - 5, 135, 3, 3), fill="white")
            if mood == "smirk":
                d.rectangle(box(x, 104, 24, 14), fill=spec["skin"])
                line([(x - 21, 118), (x + 21, 118)], 8)
        if lashes and not closed_smile:
            line([(x + side * 16, 108), (x + side * 30, 98)], 6)
            line([(x + side * 19, 120), (x + side * 33, 115)], 5)

        # brows
        inner, outer = x - side * 24, x + side * 24
        if mood == "angry":
            line([(outer, 72), (inner, 96)], 11)
        elif mood in ("sad", "cry", "scared"):
            line([(outer, 92), (inner, 74)], 9)
        elif mood in ("shocked", "wow"):
            arc(x, 82, 26, 18, 215, 325, 9)
        elif mood == "smirk" and side == 1:
            line([(inner, 80), (outer, 68)], 9)
        else:
            arc(x, 96, 30, 16, 225, 315, 8)

    if spec.get("blush") or lashes or mood == "happy":
        for x in (58, 226):
            d.ellipse(box(x, 168, 24, 13), fill=_blend(spec["skin"], (255, 90, 120), 0.45))

    cx, cy = 142, 188
    red, tongue = (128, 26, 40), (244, 104, 122)
    if mood == "happy" or (open_mouth and mood in ("smile", "smirk", "neutral")):
        ry = 36 if mood == "happy" else 24
        d.chord(box(cx, cy - 8, 38, ry), 0, 180, fill=red, outline=INK, width=5 * s)
        d.ellipse(box(cx, cy - 8 + ry * 0.66, 19, ry * 0.3), fill=tongue)
    elif mood in ("shocked", "wow") or (mood == "cry"):
        rx, ry = (20, 27) if mood != "cry" else (25, 24)
        d.ellipse(box(cx, cy + 6, rx, ry), fill=red, outline=INK, width=5 * s)
        d.ellipse(box(cx, cy + 6 + ry * 0.5, rx * 0.6, ry * 0.3), fill=tongue)
    elif mood == "scared":
        line([(cx - 34, cy + 8), (cx - 17, cy - 3), (cx, cy + 8), (cx + 17, cy - 3), (cx + 34, cy + 8)], 8)
    elif mood in ("sad", "angry"):
        arc(cx, cy + 30, 34, 26, 225, 315, 10)
    elif mood == "smirk":
        line([(cx - 28, cy + 4), (cx + 6, cy + 8), (cx + 32, cy - 10)], 9)
    elif mood == "neutral":
        line([(cx - 24, cy + 2), (cx + 24, cy + 2)], 9)
    elif mood == "sleepy":
        d.ellipse(box(cx, cy + 2, 11, 9 if not open_mouth else 15), fill=red)
    else:
        arc(cx, cy - 18, 38, 28, 35, 145, 9)

    if mood == "cry":
        for x in eyes:
            d.rounded_rectangle([(x - 11) * s, 134 * s, (x + 11) * s, 248 * s], radius=11 * s, fill=(46, 160, 240))
            d.rounded_rectangle([(x - 5) * s, 142 * s, (x + 1) * s, 232 * s], radius=3 * s, fill=(150, 214, 255))
    if spec.get("mustache"):
        colour = spec["hair"]
        for side in (-1, 1):
            d.chord(box(cx + side * 24, cy - 20, 30, 17), 180, 360, fill=colour)
            d.ellipse(box(cx + side * 40, cy - 19, 14, 9), fill=colour)
    if spec.get("glasses"):
        for x in eyes:
            d.rounded_rectangle([(x - 40) * s, 90 * s, (x + 40) * s, 158 * s], radius=24 * s, outline=(60, 45, 40),
                                width=8 * s)
        line([(130, 116), (154, 116)], 8, (60, 45, 40))
    return image.resize((width // s, height // s), Image.LANCZOS)


def _blend(a, b, t):
    a, b = E.rgb(a), E.rgb(b)
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _star(d, cx, cy, r, colour):
    pts = []
    for i in range(10):
        a = math.radians(-90 + 36 * i)
        rr = r if i % 2 == 0 else r * 0.44
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=colour)


def _shirt(spec: dict) -> Image.Image:
    size = 512
    image = Image.new("RGB", (size, size), spec["top"])
    d = ImageDraw.Draw(image)
    ink, kind = spec.get("ink", "#ffffff"), spec.get("print")
    shade = _blend(spec["top"], (0, 0, 0), 0.2)
    if kind in ("bolt", "star", "heart", "moon", "stripe"):
        # hoodie details
        d.arc([150, -90, 362, 90], 0, 180, fill=shade, width=16)
        for x in (214, 298):
            d.line([(x, 70), (x, 190)], fill=ink, width=14)
            d.ellipse([x - 14, 182, x + 14, 212], fill=ink)
        d.rounded_rectangle([112, 392, 400, 540], radius=44, outline=shade, width=12)
    if kind == "bolt":
        d.polygon([(292, 196), (196, 330), (252, 330), (218, 448), (330, 290), (270, 290), (318, 196)], fill=ink)
    elif kind == "star":
        _star(d, 256, 300, 100, ink)
    elif kind == "heart":
        d.ellipse([160, 232, 264, 336], fill=ink)
        d.ellipse([248, 232, 352, 336], fill=ink)
        d.polygon([(166, 310), (346, 310), (256, 406)], fill=ink)
    elif kind == "moon":
        d.ellipse([166, 220, 346, 400], fill=ink)
        d.ellipse([214, 196, 394, 376], fill=spec["top"])
    elif kind == "stripe":
        d.rectangle([0, 262, size, 318], fill=ink)
        d.rectangle([0, 338, size, 362], fill=ink)
    elif kind == "suit":
        d.polygon([(166, 0), (346, 0), (256, 250)], fill="#f6f6f8")
        d.polygon([(236, 30), (276, 30), (292, 196), (256, 240), (220, 196)], fill=ink)
        d.polygon([(226, 0), (286, 0), (272, 44), (240, 44)], fill=ink)
        for side in (-1, 1):
            d.line([(256 + side * 96, 0), (256 + side * 8, 256)], fill=shade, width=22)
        for y in (330, 410):
            d.ellipse([240, y, 272, y + 32], fill="#c9a94a")
    elif kind == "apron":
        d.rounded_rectangle([104, 150, 408, 520], radius=30, fill=ink)
        for x in (150, 362):
            d.line([(x, 0), (x, 170)], fill=ink, width=26)
        d.rounded_rectangle([176, 318, 336, 420], radius=18, outline=_blend(ink, (0, 0, 0), 0.2), width=10)
    elif kind == "buttons":
        d.polygon([(186, 0), (326, 0), (256, 150)], fill="#f4ead8")
        d.line([(256, 148), (256, size)], fill=shade, width=16)
        for y in (200, 280, 360, 440):
            d.ellipse([268, y, 302, y + 34], fill=ink)
    elif kind == "collar":
        d.polygon([(160, 0), (256, 110), (200, 140), (130, 30)], fill=ink)
        d.polygon([(352, 0), (256, 110), (312, 140), (382, 30)], fill=ink)
        for y in (190, 280, 370, 450):
            d.ellipse([240, y, 272, y + 32], fill=ink)
    return image.resize((256, 256), Image.LANCZOS)


# ---------------------------------------------------------------- poses

def pose(action: str, t: float, phase: float = 0.0) -> dict:
    """Joint angles (radians) for an action at time t. Arms are (outwards, forwards)."""
    w = t + phase
    breathe = math.sin(w * 2.1)
    p = {"arm_l": [0.09 + 0.025 * breathe, 0.03], "arm_r": [0.09 + 0.025 * breathe, 0.03], "leg_l": 0.0,
         "leg_r": 0.0, "nod": 0.015 * breathe, "turn": 0.07 * math.sin(w * 0.9), "tilt": 0.0, "lift": 0.0,
         "lean": 0.0, "shake": 0.0, "spin": 0.0, "squash": 1.0}
    if action == "talk":
        p["arm_r"] = [0.3, 0.55 + 0.25 * math.sin(w * 4)]
        p["nod"] = 0.06 * math.sin(w * 6)
    elif action in ("walk", "run"):
        speed, reach = (7.0, 0.55) if action == "walk" else (11.0, 0.9)
        swing = math.sin(w * speed)
        p["leg_l"], p["leg_r"] = swing * reach, -swing * reach
        p["arm_l"], p["arm_r"] = [0.1, -swing * reach], [0.1, swing * reach]
        p["lift"] = abs(math.cos(w * speed)) * (0.12 if action == "walk" else 0.28)
        p["lean"] = 0.05 if action == "walk" else 0.2
    elif action == "point":
        p["arm_r"] = [0.2, 1.5 + 0.05 * math.sin(w * 5)]
        p["turn"] = -0.12
    elif action == "wave":
        p["arm_r"] = [2.45 + 0.35 * math.sin(w * 9), 0.1]
        p["tilt"] = 0.08
    elif action == "cheer":
        hop = abs(math.sin(w * 6))
        p["arm_l"], p["arm_r"] = [2.35 + 0.2 * hop, 0.15], [2.35 + 0.2 * hop, 0.15]
        p["lift"], p["squash"] = hop * 0.45, 1 + 0.03 * hop
    elif action == "cry":
        p["arm_l"], p["arm_r"] = [-0.25, 2.15], [-0.25, 2.15]
        p["nod"] = 0.2 + 0.05 * math.sin(w * 12)
        p["shake"] = 0.025 * math.sin(w * 26)
    elif action == "shocked":
        jump = max(0.0, math.sin(min(t, 0.45) / 0.45 * math.pi))
        p["arm_l"], p["arm_r"] = [1.0, 0.45], [1.0, 0.45]
        p["lift"], p["nod"] = jump * 0.6, -0.12
    elif action == "scared":
        p["arm_l"], p["arm_r"] = [-0.2, 1.25], [-0.2, 1.25]
        p["shake"] = 0.04 * math.sin(w * 34)
        p["lean"] = -0.07
    elif action == "hold":
        p["arm_l"], p["arm_r"] = [-0.12, 1.3 + 0.03 * breathe], [-0.12, 1.3 + 0.03 * breathe]
    elif action == "reach":
        stretch = min(1.0, t / 1.2)
        p["arm_r"] = [0.1, 1.9 * stretch]
        p["lean"] = 0.14 * stretch
    elif action == "sit":
        p["leg_l"] = p["leg_r"] = math.pi / 2
        p["arm_l"], p["arm_r"] = [0.1, 0.55], [0.1, 0.55]
    elif action == "sleep":
        p["turn"], p["nod"] = 0.0, 0.0
    elif action == "jump":
        cycle = (w % 0.9) / 0.9
        hop = math.sin(cycle * math.pi)
        p["lift"] = hop * 1.3
        p["arm_l"], p["arm_r"] = [1.9 * hop + 0.2, 0.2], [1.9 * hop + 0.2, 0.2]
        p["leg_l"], p["leg_r"] = 0.35 * hop, -0.2 * hop
    elif action == "hug":
        p["arm_l"], p["arm_r"] = [-0.35, 1.45], [-0.35, 1.45]
        p["tilt"] = 0.12
    elif action == "fight":
        swing = math.sin(w * 7)
        p["arm_r"] = [0.45, 1.5 + 0.8 * swing]
        p["arm_l"] = [0.55, 0.3]
        p["lean"] = 0.12 + 0.06 * swing
        p["leg_l"], p["leg_r"] = 0.25, -0.2
    elif action == "float":
        p["lift"] = 1.2 + 0.28 * math.sin(w * 2.4) + min(t, 1.5) * 0.45
        p["arm_l"], p["arm_r"] = [0.85 + 0.1 * breathe, 0.1], [0.85 + 0.1 * breathe, 0.1]
        p["leg_l"], p["leg_r"] = 0.12 + 0.08 * breathe, -0.05
        p["spin"] = 0.18 * math.sin(w * 1.3)
    elif action == "drink":
        sip = min(1.0, t / 0.8)
        p["arm_r"] = [-0.3, 2.1 * sip]
        p["nod"] = -0.22 * sip
    elif action == "knock":
        p["arm_r"] = [0.05, 1.55 + 0.3 * max(0.0, math.sin(w * 13)) * (1 if (w % 1.6) < 0.8 else 0)]
    elif action == "think":
        p["arm_r"] = [-0.35, 2.0]
        p["tilt"], p["turn"] = -0.14, 0.18
    return p


# ---------------------------------------------------------------- building

def character(batch: E.Batch, M: E.Materials, who: str, matrix, action: str = "idle", face: str = "smile",
              t: float = 0.0, holding=None) -> None:
    """Add one posed person, standing on the origin of `matrix` and facing +Z.

    `holding(batch, matrix)` draws whatever the person has in their hands.
    """
    spec = CAST.get(who, CAST["milo"])
    phase = (zlib.crc32(who.encode()) % 1000) / 160.0
    p = pose(action, t, phase)
    skin = M.add(spec["skin"], shine=0.06)
    top = M.add(spec["top"], shine=0.07)
    pants = M.add(spec["pants"], shine=0.05)
    shoe = M.add(spec["shoes"], shine=0.12)
    sole = M.add(_blend(spec["shoes"], (40, 40, 48), 0.55))
    cuff = M.add(_blend(spec["top"], (0, 0, 0), 0.14))

    size = spec.get("size", 1.0)
    root = E.chain(matrix, E.scale(size), E.move(p["shake"], p["lift"], 0), E.rot_y(p["spin"]))
    sitting = action == "sit"
    if sitting:
        root = E.chain(root, E.move(0, -0.55, 0))
    hips = E.chain(root, E.scale(1, p["squash"], 1))

    for side, angle in ((-1, p["leg_l"]), (1, p["leg_r"])):
        leg = E.chain(hips, E.move(side * 0.49, 1.9, 0), E.rot_x(-angle))
        batch.add(E.box(0.93, 1.6, 0.94, 0.15), pants, E.chain(leg, E.move(0, -0.77, 0)))
        batch.add(E.box(0.98, 0.34, 1.16, 0.14), shoe, E.chain(leg, E.move(0, -1.66, 0.09)))
        batch.add(E.box(1.0, 0.11, 1.19, 0.04, 1), sole, E.chain(leg, E.move(0, -1.845, 0.09)))
        batch.add(E.box(0.5, 0.05, 0.05, 0.02, 1), sole, E.chain(leg, E.move(0, -1.66, 0.68)))

    body = E.chain(hips, E.move(0, 1.9, 0), E.rot_x(p["lean"]), E.move(0, -1.9, 0))
    torso = E.chain(body, E.move(0, 2.84, 0))
    batch.add(E.box(1.96, 1.96, 1.1, 0.19, 3), top, torso)
    shirt = M.picture(("shirt", who), lambda: _shirt(spec), shine=0.05, cast=False)
    batch.add(E.panel(1.96, 1.96, 1.1, 0.19), shirt, torso)

    hand_points = []
    for side, (out, forward) in ((-1, p["arm_l"]), (1, p["arm_r"])):
        arm = E.chain(body, E.move(side * 1.45, 3.45, 0), E.rot_z(side * out), E.rot_x(-forward))
        batch.add(E.box(0.86, 1.34, 0.88, 0.2, 3), top, E.chain(arm, E.move(0, -0.4, 0)))
        batch.add(E.box(0.94, 0.2, 0.96, 0.08), cuff, E.chain(arm, E.move(0, -1.09, 0)))
        batch.add(E.box(0.74, 0.6, 0.76, 0.26, 3), skin, E.chain(arm, E.move(0, -1.47, 0)))
        hand_points.append((arm @ (0, -1.5, 0, 1))[:3])

    # head
    head = E.chain(body, E.move(0, 3.82, 0), E.rot_y(p["turn"]), E.rot_z(p["tilt"]), E.rot_x(p["nod"]),
                   E.move(0, 0.68, 0))
    batch.add(E.box(1.44, 1.38, 1.38, 0.36, 4), skin, head)
    blink = face not in ("happy", "cry") and ((t + phase) % 3.1) < 0.11
    talking = action == "talk" and int((t + phase) * 9) % 2 == 0
    picture = M.picture(("face", who, face, blink, talking), lambda: _face(spec, face, blink, talking),
                        shine=0.04, cast=False)
    batch.add(E.panel(1.44, 1.38, 1.38, 0.36, 0.008, 4), picture, head)
    _hair(batch, M, spec, head, t + phase)

    if holding is not None:
        middle = (hand_points[0] + hand_points[1]) / 2
        if action in ("fight", "drink", "reach", "point", "wave", "knock"):
            middle = hand_points[1]
        front = root[:3, :3] @ (0, 0.25, 0.55)
        front = front / size
        holding(batch, E.chain(E.move(*(middle + front)), E.rot_y(math.atan2(matrix[0, 2], matrix[2, 2]))))


def _hair(batch: E.Batch, M: E.Materials, spec: dict, head, t: float) -> None:
    style = spec.get("style", "short")
    hair = M.add(spec["hair"], shine=0.1)
    dark = M.add(_blend(spec["hair"], (0, 0, 0), 0.22))

    def add(mesh, material, x=0.0, y=0.0, z=0.0, extra=None):
        matrix = E.chain(head, E.move(x, y, z))
        batch.add(mesh, material, matrix if extra is None else E.chain(matrix, extra))

    if style == "beanie":
        add(E.box(1.54, 0.6, 1.48, 0.28, 3), hair, y=0.66)
        add(E.box(1.6, 0.3, 1.54, 0.12), hair, y=0.43)
        for i in range(-4, 5):
            add(E.box(0.05, 0.27, 0.04, 0.02, 1), dark, x=i * 0.155, y=0.43, z=0.775)
        bob = 0.03 * math.sin(t * 5)
        add(E.sphere(10, 14), M.add("#fff3e0"), y=1.08 + bob, extra=E.scale(0.22))
        return
    if style == "old":
        for side in (-1, 1):
            add(E.box(0.22, 0.62, 1.08, 0.1), hair, x=side * 0.7, y=0.24, z=-0.12)
        add(E.box(1.3, 0.2, 1.18, 0.09), hair, y=0.72, z=-0.08)
        add(E.box(1.4, 0.8, 0.24, 0.1), hair, y=0.18, z=-0.68)
        return
    if style == "hood":
        add(E.box(1.72, 0.42, 1.6, 0.2), hair, y=0.72)
        add(E.box(1.72, 1.6, 0.34, 0.16), hair, y=0.06, z=-0.72)
        for side in (-1, 1):
            add(E.box(0.24, 1.45, 1.55, 0.11), hair, x=side * 0.8, y=0.02)
        return

    add(E.box(1.52, 0.42, 1.46, 0.19, 3), hair, y=0.64)
    add(E.box(1.5, 0.96, 0.34, 0.15), hair, y=0.22, z=-0.64)
    if style == "flat":
        add(E.box(1.46, 0.28, 0.4, 0.13), hair, y=0.72, z=0.56, extra=E.rot_z(0.07))
    elif style == "spiky":
        for x, z, lean in ((-0.5, 0.35, 0.35), (0.0, 0.45, 0.0), (0.5, 0.35, -0.35), (-0.3, -0.2, 0.2),
                           (0.3, -0.2, -0.2)):
            add(E.cylinder(0.28, 0.0, 0.62, 10), hair, x=x, y=0.72, z=z,
                extra=E.chain(E.rot_z(lean), E.rot_x(0.2)))
    elif style == "bun":
        add(E.sphere(), hair, y=1.0, z=-0.3, extra=E.scale(0.42))
        add(E.box(1.5, 0.22, 0.3, 0.1), hair, y=0.6, z=0.6)
    elif style == "long":
        swing = 0.04 * math.sin(t * 2.2)
        add(E.box(1.56, 1.9, 0.36, 0.16), hair, y=-0.2, z=-0.66, extra=E.rot_z(swing))
        for side in (-1, 1):
            add(E.box(0.24, 1.55, 0.9, 0.11), hair, x=side * 0.76, y=-0.1, z=-0.14)
        add(E.box(1.46, 0.24, 0.3, 0.11), hair, y=0.56, z=0.62)
    elif style in ("ponytail", "pigtails"):
        bow = M.add(spec.get("bow", "#ff5fa2"), shine=0.15)
        add(E.box(1.48, 0.24, 0.3, 0.11), hair, y=0.57, z=0.61)
        swing = 0.14 * math.sin(t * 3.0)
        for side in ((1,) if style == "ponytail" else (-1, 1)):
            add(E.sphere(), bow, x=side * 0.82, y=0.42, extra=E.scale(0.2))
            add(E.sphere(), hair, x=side * 1.0, y=0.08, extra=E.chain(E.rot_z(side * (0.3 + swing)),
                                                                    E.scale(0.34, 0.52, 0.34)))
