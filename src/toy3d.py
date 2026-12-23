"""Simple animated low-poly 3D for "In this town" reels: soft-lit block people in a snowy town."""
from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from src import render

W, H, FPS = render.W, render.H, render.FPS
RW, RH = 1350, 2400  # drawn larger, then scaled down for smooth edges
STAGES = ("street_sunset", "street_day", "forest_night", "room")
SHOTS = ("wide", "medium", "close", "follow", "high")
CAST = ("hero", "friend", "adult", "elder")
MOODS = ("neutral", "happy", "sad", "worried", "angry", "shocked")
ACTIONS = ("idle", "walk", "talk", "point", "run")
LOOKS = {
    "hero": dict(coat=(40, 160, 92), legs=(40, 58, 88), hat=(228, 70, 60), scarf=(246, 204, 66), hand=(200, 46, 46),
                 hair=(86, 50, 34), size=1.0),
    "friend": dict(coat=(240, 190, 60), legs=(60, 68, 150), hat=(236, 112, 160), scarf=(240, 236, 228),
                   hand=(232, 120, 170), hair=(150, 84, 44), size=0.9),
    "adult": dict(coat=(52, 120, 180), legs=(34, 48, 78), hat=(92, 56, 40), scarf=None, hand=(240, 200, 150),
                  hair=(78, 48, 34), size=1.15),
    "elder": dict(coat=(236, 148, 50), legs=(74, 74, 84), hat=(150, 118, 100), scarf=(214, 214, 214),
                  hand=(240, 200, 150), hair=(200, 200, 204), size=1.05),
}
SKIN = (246, 206, 150)
THEMES = {
    "street_sunset": dict(top=(96, 116, 176), bottom=(250, 214, 196), ground=(232, 230, 236), sun=(255, 224, 160),
                          light=(1.04, 0.94, 0.86), shade=(0.56, 0.58, 0.76)),
    "street_day": dict(top=(110, 170, 236), bottom=(216, 236, 252), ground=(240, 244, 250), sun=(255, 246, 214),
                       light=(1.03, 1.0, 0.95), shade=(0.62, 0.68, 0.82)),
    "forest_night": dict(top=(22, 28, 62), bottom=(62, 74, 126), ground=(92, 112, 168), sun=(214, 226, 255),
                         light=(0.74, 0.76, 0.94), shade=(0.32, 0.36, 0.60)),
    "room": dict(top=(238, 228, 208), bottom=(232, 218, 194), ground=(176, 122, 78), sun=None,
                 light=(1.04, 0.98, 0.9), shade=(0.64, 0.58, 0.60)),
}


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def rot_x(p, angle, pivot):
    y, z = p[1] - pivot[1], p[2] - pivot[2]
    c, s = math.cos(angle), math.sin(angle)
    return (p[0], pivot[1] + y * c - z * s, pivot[2] + y * s + z * c)


def rot_y(p, angle, pivot):
    x, z = p[0] - pivot[0], p[2] - pivot[2]
    c, s = math.cos(angle), math.sin(angle)
    return (pivot[0] + x * c + z * s, p[1], pivot[2] - x * s + z * c)


def block(center, size, colour, bevel=0.12):
    """Faces of a box with chamfered edges, which catch the light and look soft."""
    cx, cy, cz = center
    half = (size[0] / 2, size[1] / 2, size[2] / 2)
    b = min(bevel, min(half) * 0.8)

    def point(signs, full):
        return tuple(c + signs[i] * (half[i] if i == full else half[i] - b) for i, c in enumerate((cx, cy, cz)))

    faces = []
    for axis in range(3):
        u, v = [i for i in range(3) if i != axis]
        for s in (-1, 1):
            ring = []
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                signs = [0, 0, 0]
                signs[axis], signs[u], signs[v] = s, su, sv
                ring.append(point(signs, axis))
            faces.append(ring)
    for a, c_ in ((0, 1), (0, 2), (1, 2)):  # edge strips
        other = 3 - a - c_
        for sa in (-1, 1):
            for sc in (-1, 1):
                lo, hi = [0, 0, 0], [0, 0, 0]
                lo[a], lo[c_], lo[other] = sa, sc, -1
                hi[a], hi[c_], hi[other] = sa, sc, 1
                faces.append([point(lo, a), point(hi, a), point(hi, c_), point(lo, c_)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                faces.append([point((sx, sy, sz), 0), point((sx, sy, sz), 1), point((sx, sy, sz), 2)])
    mid = (cx, cy, cz)
    return [(f, colour, mid) for f in faces]


def cone(x, y, z, radius, height, colour, sides=9):
    top = (x, y + height, z)
    ring = [(x + radius * math.cos(i * 2 * math.pi / sides), y, z + radius * math.sin(i * 2 * math.pi / sides))
            for i in range(sides)]
    mid = (x, y + height * 0.3, z)
    return [([ring[i], ring[(i + 1) % sides], top], colour, mid) for i in range(sides)]


def tree(x, z, scale):
    faces = block((x, 0.6 * scale, z), (0.35 * scale, 1.2 * scale, 0.35 * scale), (74, 50, 40), 0.04)
    for level, (radius, base) in enumerate(((1.5, 0.9), (1.2, 1.8), (0.85, 2.7))):
        faces += cone(x, base * scale, z, radius * scale, 1.5 * scale, (38 + level * 6, 86 + level * 8, 66))
    return faces


def house(x, z, colour, width=4.0):
    faces = block((x, 1.5, z), (width, 3.0, 3.2), colour, 0.05)
    half, front, back = width / 2 + 0.3, z + 1.9, z - 1.9
    left, right, peak_f, peak_b = (x - half, 3.0, front), (x + half, 3.0, front), (x, 4.9, front), (x, 4.9, back)
    mid = (x, 3.3, z)
    snow = (244, 247, 252)
    faces += [([left, right, peak_f], colour, mid),
              ([left, peak_f, peak_b, (x - half, 3.0, back)], snow, mid),
              ([right, (x + half, 3.0, back), peak_b, peak_f], snow, mid)]
    faces += block((x + width * 0.22, 4.5, z), (0.5, 1.1, 0.5), (140, 62, 50), 0.05)
    decor = block((x, 0.95, z + 1.66), (0.9, 1.9, 0.12), (104, 56, 40), 0.03)
    for side in (-1, 1):
        decor += block((x + side * width * 0.28, 1.7, z + 1.66), (0.9, 0.9, 0.1), (255, 224, 150), 0.02)
    return faces, decor


def disc(center, rx, ry, n=14, start=0.0, end=2 * math.pi):
    return [(center[0] + rx * math.cos(start + (end - start) * i / (n - 1)),
             center[1] + ry * math.sin(start + (end - start) * i / (n - 1)), center[2]) for i in range(n)]


def stroke(points, width):
    """A thick 3D polyline as quads facing the camera plane."""
    quads = []
    for a, b in zip(points, points[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.0
        ox, oy = -dy / n * width / 2, dx / n * width / 2
        quads.append([(a[0] + ox, a[1] + oy, a[2]), (b[0] + ox, b[1] + oy, b[2]),
                      (b[0] - ox, b[1] - oy, b[2]), (a[0] - ox, a[1] - oy, a[2])])
    return quads


def face_marks(head, mood, talking, t):
    """Flat decals on the front of the head: dot eyes, brows and mouth."""
    x, y, z = head
    ink, white = (38, 28, 24), (255, 255, 255)
    marks = []
    blink = (t % 3.3) < 0.13
    for side in (-1, 1):
        ex, ey = x + side * 0.2, y + 0.05
        if blink:
            marks += [(q, ink) for q in stroke([(ex - 0.09, ey, z), (ex + 0.09, ey, z)], 0.035)]
        else:
            size = 1.35 if mood == "shocked" else 1.0
            marks.append((disc((ex, ey, z), 0.075 * size, 0.1 * size), ink))
            marks.append((disc((ex + 0.025, ey + 0.035, z + 0.002), 0.024, 0.028, 8), white))
        tilt = {"angry": -0.08, "worried": 0.07, "sad": 0.08, "shocked": 0.02}.get(mood, 0.0)
        lift = 0.27 if mood == "shocked" else 0.22
        inner, outer = (ex - side * 0.11, ey + lift + tilt, z), (ex + side * 0.11, ey + lift - tilt * 0.4, z)
        marks += [(q, ink) for q in stroke([inner, outer], 0.045)]
    my = y - 0.22
    if talking:
        marks.append((disc((x, my, z), 0.09, 0.025 + 0.07 * abs(math.sin(t * 12)), 14), (120, 50, 46)))
    elif mood == "happy":
        marks += [(q, ink) for q in stroke(disc((x, my + 0.07, z), 0.16, 0.11, 9, math.pi * 1.15, math.pi * 1.85), 0.04)]
    elif mood == "sad":
        marks += [(q, ink) for q in stroke(disc((x, my - 0.09, z), 0.14, 0.09, 9, math.pi * 0.2, math.pi * 0.8), 0.04)]
    elif mood == "worried":
        wave = [(x - 0.15 + i * 0.05, my + (0.025 if i % 2 else -0.025), z) for i in range(7)]
        marks += [(q, ink) for q in stroke(wave, 0.035)]
    elif mood == "shocked":
        marks.append((disc((x, my, z), 0.07, 0.09), (110, 46, 42)))
    else:
        marks += [(q, ink) for q in stroke([(x - 0.11, my, z), (x + 0.11, my, z)], 0.04)]
    if mood == "sad":
        drop = (t * 0.25) % 0.22
        marks += [(q, (110, 190, 245)) for q in stroke([(x + 0.24, y - 0.08 - drop, z), (x + 0.24, y - 0.2 - drop, z)],
                                                       0.055)]
    return marks


def person(kind, x, z, t, mood="neutral", action="idle", facing=0.0):
    """Return the body parts of one block person, posed for time t, plus face decals."""
    look = LOOKS[kind]
    moving = action in ("walk", "run")
    speed = 9.0 if action == "run" else 6.0
    swing = math.sin(t * speed) * (0.75 if action == "run" else 0.5) if moving else 0.0
    bob = abs(math.sin(t * speed)) * 0.08 if moving else math.sin(t * 2.2 + x) * 0.018
    parts = []  # (order, faces)
    for side in (-1, 1):
        hip = (side * 0.27, 1.3, 0.0)
        angle = swing * side
        leg = block((side * 0.27, 0.69, 0), (0.5, 1.2, 0.55), look["legs"], 0.09)
        leg += block((side * 0.27, 0.13, 0.05), (0.54, 0.26, 0.68), (58, 40, 34), 0.09)
        parts.append((0, [([rot_x(p, angle, hip) for p in f], c, rot_x(m, angle, hip)) for f, c, m in leg]))
    parts.append((1, block((0, 1.97 + bob, 0), (1.15, 1.34, 0.66), look["coat"], 0.15)))
    for side in (-1, 1):
        shoulder = (side * 0.8, 2.45 + bob, 0.0)
        angle = -swing * side + math.sin(t * 1.7 + side) * 0.03
        if action == "point" and side == 1:
            angle = -1.35 * render.ease(min(1, t / 0.6))
        if action == "talk" and side == 1:
            angle = -0.45 - math.sin(t * 5) * 0.18
        arm = block((side * 0.82, 2.04 + bob, 0), (0.44, 1.02, 0.5), look["coat"], 0.11)
        arm += block((side * 0.82, 1.45 + bob, 0), (0.46, 0.3, 0.52), look["hand"], 0.11)
        parts.append((2, [([rot_x(p, angle, shoulder) for p in f], c, rot_x(m, angle, shoulder)) for f, c, m in arm]))
    nod = math.sin(t * 1.9 + z) * 0.02
    head_y = 3.17 + bob + nod
    if look["scarf"]:
        scarf = block((0, 2.62 + bob, 0.04), (0.92, 0.22, 0.82), look["scarf"], 0.1)
        sway = math.sin(t * speed * 0.5) * (0.12 if moving else 0.03)
        scarf += block((0.26 + sway * 0.4, 2.2 + bob, 0.42 + sway * 0.3), (0.26, 0.72, 0.1), look["scarf"], 0.04)
        parts.append((3, scarf))
    parts.append((4, block((0, head_y, 0), (0.98, 0.94, 0.86), SKIN, 0.2)))
    hair = []
    for side in (-1, 1):
        hair += block((side * 0.52, head_y + 0.02, -0.06), (0.14, 0.66, 0.6), look["hair"], 0.06)
    hair += block((0, head_y + 0.02, -0.46), (0.98, 0.84, 0.16), look["hair"], 0.07)
    parts.append((3.5, hair))
    hat = block((0, head_y + 0.56, 0), (1.08, 0.36, 0.96), look["hat"], 0.16)
    if kind != "adult":
        hat += block((0, head_y + 0.41, 0), (1.14, 0.17, 1.0), (246, 246, 250), 0.07)
        hat += block((0.05, head_y + 0.86 + math.sin(t * 3) * 0.015, 0), (0.32, 0.3, 0.32), (250, 250, 253), 0.13)
    parts.append((5, hat))
    marks = face_marks((0, head_y, 0.437), mood, action == "talk", t + x)

    size = look["size"]

    def place(p):
        p = (x + p[0] * size, p[1] * size, z + p[2] * size)
        return rot_y(p, facing, (x, 0, z))

    placed = [(order, [([place(p) for p in f], c, place(m)) for f, c, m in faces]) for order, faces in parts]
    front = rot_y((0, 0, 1), facing, (0, 0, 0))
    return {"centre": (x, 2.0 * size, z), "parts": placed, "front": front, "head": place((0, head_y, 0.43)),
            "marks": [([place(p) for p in q], c) for q, c in marks]}


class Camera:
    def __init__(self, pos, target, lens=1.9):
        self.pos, self.lens = pos, lens
        self.forward = unit(sub(target, pos))
        self.right = unit(cross(self.forward, (0, 1, 0)))
        self.up = cross(self.right, self.forward)

    def view(self, p):
        d = sub(p, self.pos)
        return (dot(d, self.right), dot(d, self.up), dot(d, self.forward))

    def screen(self, points):
        """Project a polygon, clipping whatever is behind the camera."""
        pts, near = [self.view(p) for p in points], 0.3
        clipped = []
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            if a[2] >= near:
                clipped.append(a)
            if (a[2] >= near) != (b[2] >= near):
                k = (near - a[2]) / (b[2] - a[2])
                clipped.append(tuple(a[j] + (b[j] - a[j]) * k for j in range(3)))
        if len(clipped) < 3:
            return None
        f = self.lens * RW
        return [(RW / 2 + x / z * f, RH * 0.5 - y / z * f) for x, y, z in clipped]


def paint(d, camera, faces, theme, sun_dir):
    visible = []
    for points, colour, mid in faces:
        normal = unit(cross(sub(points[1], points[0]), sub(points[2], points[0])))
        centre = tuple(sum(p[i] for p in points) / len(points) for i in range(3))
        if dot(normal, sub(centre, mid)) < 0:
            normal = (-normal[0], -normal[1], -normal[2])
        to_eye = sub(camera.pos, centre)
        if dot(normal, to_eye) <= 0:
            continue
        lit = max(0.0, dot(normal, sun_dir)) * 0.85 + max(0.0, normal[1]) * 0.15
        shade = tuple(theme["shade"][i] + (theme["light"][i] - theme["shade"][i]) * min(1.0, lit * 1.15) for i in range(3))
        visible.append((dot(to_eye, to_eye), points, tuple(min(255, int(colour[i] * shade[i])) for i in range(3))))
    for _, points, fill in sorted(visible, key=lambda v: -v[0]):
        polygon = camera.screen(points)
        if polygon:
            d.polygon(polygon, fill=fill, outline=fill)


def scenery(stage, seed):
    """Static objects and flat ground details for one stage."""
    rng = random.Random(seed)
    objects, flats = [], []  # object: (centre, faces, decor)
    if stage.startswith("street"):
        for z, colour in ((-20, (226, 196, 150)),):
            faces, decor = house(0, z, colour, 5.0)
            objects.append(((0, 2, z), faces, decor))
        colours = ((150, 190, 170), (180, 160, 200), (222, 150, 130), (130, 170, 200))
        for i, z in enumerate((-14, -7, 0)):
            for side in (-1, 1):
                faces, decor = house(side * 8.0, z, colours[(i + (side > 0)) % 4])
                objects.append(((side * 8.0, 2, z), faces, decor))
        for side in (-1, 1):
            for z in (-10, -3):
                objects.append(((side * 4.2, 1.5, z), block((side * 4.2, 1.5, z), (0.16, 3.0, 0.16), (50, 44, 52), 0.03)
                                + block((side * 4.2, 3.1, z), (0.42, 0.42, 0.42), (255, 222, 140), 0.1), []))
            flats.append(([(side * 1.7, 0, -18), (side * 3.0, 0, -18), (side * 3.0, 0, 14), (side * 1.7, 0, 14)],
                          (-10, -10, -14)))
        flats.append(([(-1.5, 0, -18), (1.5, 0, -18), (1.5, 0, 14), (-1.5, 0, 14)], (-28, -30, -30)))
    elif stage == "forest_night":
        for _ in range(34):
            x, z = rng.uniform(-13, 13), rng.uniform(-24, 2)
            if abs(x) > 3.0:
                objects.append(((x, 2, z), tree(x, z, rng.uniform(0.9, 1.5)), []))
        for i in range(14):
            x, z = (0.35 if i % 2 else -0.05), 2.2 - i * 0.9
            flats.append(([(x, 0, z), (x + 0.28, 0, z), (x + 0.28, 0, z + 0.45), (x, 0, z + 0.45)], (-26, -30, -40)))
    else:  # room
        objects.append(((0, 2, -4), block((0, 3, -4.4), (14, 6, 0.3), (226, 214, 190), 0.02), []))
        for x in (-2.8, 2.8):
            objects.append(((x, 2.8, -4), block((x, 2.9, -4.18), (1.7, 1.7, 0.1), (110, 78, 56), 0.02),
                            block((x, 2.9, -4.1), (1.45, 1.45, 0.06), (150, 200, 240), 0.01)))
        objects.append(((3.6, 0.8, -2.4), block((3.6, 0.8, -2.4), (2.0, 1.6, 1.0), (150, 96, 62), 0.08), []))
        for i in range(-6, 7):
            flats.append(([(i, 0, -4.2), (i + 0.06, 0, -4.2), (i + 0.06, 0, 8), (i, 0, 8)], (-40, -30, -22)))
    return objects, flats


def sky(theme, stage):
    column = Image.new("RGB", (1, 256))
    for y in range(256):
        k = min(1.0, y / 140)
        column.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip(theme["top"], theme["bottom"])))
    img = column.resize((RW, RH), Image.BILINEAR)
    if theme["sun"]:
        glow = Image.new("L", (RW // 10, RH // 10), 0)
        g = ImageDraw.Draw(glow)
        cx, cy = (27, 34) if stage == "forest_night" else (108, 46)
        g.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=110)
        glow = glow.filter(ImageFilter.GaussianBlur(8))
        ImageDraw.Draw(glow).ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=255)
        img.paste(theme["sun"], (0, 0), glow.resize((RW, RH), Image.BICUBIC))
    return img


def direct(scene, progress, t):
    """Choose who stands where and where the camera is: every move has a reason."""
    stage, shot = scene.get("stage", "street_sunset"), scene.get("shot", "medium")
    cast = scene.get("people") or ["hero"]
    mood, action = scene.get("mood", "neutral"), scene.get("action", "idle")
    e = render.ease(progress)
    travel = t * (1.9 if action == "run" else 1.0) if action in ("walk", "run") else 0.0
    people = []
    if shot == "follow":  # walk away from the camera
        z = 2.0 - travel - (0 if travel else e)
        for i, kind in enumerate(cast[:2]):
            people.append(person(kind, -0.8 + i * 1.6 if len(cast) > 1 else 0, z, t, mood, "walk", math.pi))
        camera = Camera((1.2 - e * 0.8, 5.0, z + 9.5), (0, 1.6, z - 2.5))
    else:
        base_z = -1.2 + min(travel, 3.0) * 0.6
        spots = [(0.0, 0.0)] if len(cast) == 1 else [(-1.15, 0.28), (1.15, -0.28)]
        for i, (kind, (x, turn)) in enumerate(zip(cast[:2], spots)):
            people.append(person(kind, x, base_z, t, mood if i == 0 else "neutral", action if i == 0 else "idle", turn))
        look_y = 3.05 * LOOKS[cast[0]]["size"]
        fx = spots[0][0]
        if shot == "close":  # push in: the face carries the line
            camera = Camera((fx + 0.9 - e * 0.5, look_y + 0.25, base_z + 5.4 - e * 1.2), (fx, look_y - 0.35, base_z))
        elif shot == "wide":  # slow approach: reveal the town
            camera = Camera((1.5 - e * 1.5, 5.6 - e * 1.4, 17.0 - e * 4.0), (0, 2.6, base_z - 4))
        elif shot == "high":  # look down: small and alone
            camera = Camera((-2.5 + e * 1.8, 10.5 - e * 1.0, 10.0), (0, 1.0, base_z - 0.5))
        else:
            camera = Camera((-1.2 + e * 1.4, 3.6, base_z + 11.0 - e * 1.2), (0, 2.25, base_z))
    return camera, people


def frame(scene, background, objects, flats, stage, t, progress):
    theme = THEMES[stage]
    camera, people = direct(scene, progress, t)
    img = background.copy()
    d = ImageDraw.Draw(img)
    sun_dir = unit((-0.3, 0.6, 0.75))
    ground = camera.screen([(-60, 0, -60), (60, 0, -60), (60, 0, 40), (-60, 0, 40)])
    if ground:
        d.polygon(ground, fill=theme["ground"])
    for points, delta in flats:
        polygon = camera.screen(points)
        if polygon:
            tint = theme["ground"]
            d.polygon(polygon, fill=tuple(max(0, min(255, tint[i] + delta[i])) for i in range(3)))
    shadow = Image.new("L", (RW // 6, RH // 6), 0)
    sd = ImageDraw.Draw(shadow)
    for p in people:
        x, _, z = p["centre"]
        ring = camera.screen([(x + 0.3 + 1.0 * math.cos(a * math.pi / 8), 0.01, z - 0.2 + 0.55 * math.sin(a * math.pi / 8))
                              for a in range(16)])
        if ring:
            sd.polygon([(px / 6, py / 6) for px, py in ring], fill=110)
    img.paste(tuple(int(c * 0.45) for c in theme["ground"]), (0, 0),
              shadow.filter(ImageFilter.GaussianBlur(5)).resize((RW, RH), Image.BILINEAR))
    d = ImageDraw.Draw(img)
    everything = [("scene", o) for o in objects] + [("person", p) for p in people]

    def depth(item):
        centre = item[1][0] if item[0] == "scene" else item[1]["centre"]
        return camera.view(centre)[2]

    for kind, item in sorted(everything, key=depth, reverse=True):
        if kind == "scene":
            if camera.view(item[0])[2] < 1.0:
                continue
            paint(d, camera, item[1], theme, sun_dir)
            if item[2]:
                paint(d, camera, item[2], theme, sun_dir)
            continue
        facing_us = dot(item["front"], sub(camera.pos, item["head"])) > 0
        parts = sorted(item["parts"], key=lambda part: (part[0] if facing_us else -part[0]))
        # legs first, then the body and arms by distance, then scarf, head and hat on top
        body = [p for p in item["parts"] if p[0] in (0, 1, 2)]
        body.sort(key=lambda part: -camera.view(part[1][0][2])[2])
        upper = [p for p in parts if p[0] > 2]
        upper.sort(key=lambda part: part[0] if facing_us else {3: 4.5, 3.5: 4.8, 4: 4, 5: 6}[part[0]])
        for order, faces in body + upper:
            paint(d, camera, faces, theme, sun_dir)
            if order == 4 and facing_us:
                for quad, colour in item["marks"]:
                    polygon = camera.screen(quad)
                    if polygon:
                        d.polygon(polygon, fill=colour)
    return img.resize((W, H), Image.LANCZOS)


# Each town reel gets its own street layout, colour of light and snowfall.
TINTS = ((1.0, 1.0, 1.0), (1.06, 0.97, 0.90), (0.90, 0.99, 1.10), (1.04, 0.94, 1.06))


def render_video(scenes: list[dict], title: str, durations: list[float], destination: Path, number: int = 1):
    tint = TINTS[number % len(TINTS)]
    grade = [min(255, int(v * channel)) for channel in tint for v in range(256)]
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "21", "-pix_fmt", "yuv420p", str(destination)], stdin=subprocess.PIPE)
    mask = Image.new("L", (W // 8, H // 8), 185)
    ImageDraw.Draw(mask).ellipse((-30, -10, W // 8 + 30, H // 8 + 10), fill=255)
    vignette = mask.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR).convert("RGB")
    rng = random.Random(number)
    snow = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(2, 6), rng.uniform(70, 170)) for _ in range((70, 25, 130)[number % 3])]
    clock = 0.0
    for index, (scene, seconds) in enumerate(zip(scenes, durations)):
        stage = scene.get("stage") if scene.get("stage") in STAGES else "street_sunset"
        scene = dict(scene, stage=stage)
        background = sky(THEMES[stage], stage)
        objects, flats = scenery(stage, 11 + number)
        words = scene["line"].split()
        chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)]
        frames = max(1, round(seconds * FPS))
        for n in range(frames):
            t = n / FPS
            img = ImageChops.multiply(frame(scene, background, objects, flats, stage, t, n / frames), vignette).point(grade)
            if stage != "room":
                d = ImageDraw.Draw(img)
                now = clock + t
                for x, y, r, speed in snow:
                    px, py = (x + math.sin(now + y) * 24) % W, (y + now * speed) % H
                    d.ellipse((px - r, py - r, px + r, py + r), fill=(244, 246, 255))
            if index == 0 and t < 1.6:
                render.title_card(img, title)
            render.caption(img, chunks[min(len(chunks) - 1, int(n / frames * len(chunks)))], (255, 214, 60), "town")
            proc.stdin.write(img.tobytes())
        clock += seconds
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg could not encode the video.")
