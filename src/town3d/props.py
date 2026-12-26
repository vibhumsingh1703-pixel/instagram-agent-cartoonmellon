"""Things in the story: magic items, monsters and everyday objects.

Every builder adds meshes around its own origin (the object stands on y = 0, facing +Z) and may
return lights and particles for the frame as (points, sprites), in world space.
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from . import engine as E
from .text import font, fitted_lines

E_ = E.move
TAU = 2 * math.pi


def _at(matrix, x=0.0, y=0.0, z=0.0):
    return tuple((matrix @ (x, y, z, 1.0))[:3])


def _dot(matrix, x, y, z, radius, colour, alpha=0.8, additive=True, hard=False):
    return (*_at(matrix, x, y, z), radius * float(abs(matrix[1, 1]) or 1), *E.rgb(colour), alpha, float(additive),
            float(hard))


def _lamp(matrix, x, y, z, colour, radius=4.0, strength=0.7):
    return (*_at(matrix, x, y, z), *(v / 255 * strength for v in E.rgb(colour)), radius)


class Kit:
    """Shorthand for adding shapes under one transform."""

    def __init__(self, batch: E.Batch, materials: E.Materials, matrix) -> None:
        self.batch, self.M, self.matrix = batch, materials, matrix

    def mat(self, colour, glow=0.0, shine=0.08):
        return self.M.add(colour, glow=glow, shine=shine)

    def _put(self, mesh, material, pos, rot=None, size=None):
        m = E.chain(self.matrix, E.move(*pos))
        if rot is not None:
            m = E.chain(m, rot)
        if size is not None:
            m = E.chain(m, E.scale(*size))
        self.batch.add(mesh, material, m)

    def box(self, material, pos, size, r=0.08, rot=None, seg=2):
        self._put(E.box(round(size[0], 3), round(size[1], 3), round(size[2], 3), r, seg), material, pos, rot)

    def ball(self, material, pos, size, rot=None):
        size = (size, size, size) if isinstance(size, (int, float)) else size
        self._put(E.sphere(), material, pos, rot, size)

    def can(self, material, pos, bottom, top, height, rot=None, sides=18):
        self._put(E.cylinder(round(bottom, 3), round(top, 3), round(height, 3), sides), material, pos, rot)

    def ring(self, material, pos, radius, tube, rot=None):
        self._put(E.torus(round(radius, 3), round(tube, 3)), material, pos, rot)

    def tri(self, material, a, b, c):
        self.batch.add(E.triangle(a, b, c), material, self.matrix)


def _sparkle(matrix, t, colour, n=10, spread=1.0, height=1.5, seed=3, size=0.09):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        phase = (t * rnd.uniform(0.25, 0.6) + rnd.random()) % 1
        a = rnd.uniform(0, TAU) + t * 0.6
        r = spread * rnd.uniform(0.35, 1.0)
        out.append(_dot(matrix, math.cos(a) * r, phase * height + 0.1, math.sin(a) * r * 0.6, size, colour,
                        math.sin(phase * math.pi)))
    return out


# ---------------------------------------------------------------- magic

def pill(k: Kit, t, colour, o):
    main = colour or "#ff4fa3"
    bob = 0.12 * math.sin(t * 2.4)
    m = E.chain(k.matrix, E.move(0, 0.9 + bob, 0), E.rot_z(0.75), E.rot_y(t * 1.4))
    j = Kit(k.batch, k.M, m)
    j.can(j.mat(main, 0.45, 0.4), (0, 0, 0), 0.34, 0.34, 0.46)
    j.ball(j.mat(main, 0.45, 0.4), (0, 0.46, 0), 0.34)
    j.can(j.mat("#ffffff", 0.45, 0.4), (0, -0.46, 0), 0.34, 0.34, 0.46)
    j.ball(j.mat("#ffffff", 0.45, 0.4), (0, -0.46, 0), 0.34)
    return ([_lamp(k.matrix, 0, 0.9, 0.5, main, 4.5, 0.55)],
            [_dot(k.matrix, 0, 0.9 + bob, -0.2, 1.3, main, 0.35)] + _sparkle(k.matrix, t, "#fff4b0", 9, 1.0, 1.9))


def potion(k: Kit, t, colour, o):
    liquid = colour or "#46e08a"
    glass, cork = k.mat("#dff6ff", 0.1, 0.6), k.mat("#a9713d")
    k.ball(k.mat(liquid, 0.55, 0.5), (0, 0.55, 0), (0.55, 0.52, 0.55))
    k.can(glass, (0, 0.98, 0), 0.19, 0.19, 0.4)
    k.ring(glass, (0, 1.38, 0), 0.2, 0.05, E.rot_x(math.pi / 2))
    k.can(cork, (0, 1.38, 0), 0.15, 0.18, 0.2)
    k.ball(k.mat("#ffffff", 0.8), (-0.2, 0.75, 0.46), (0.08, 0.14, 0.04))
    bubbles = [_dot(k.matrix, 0.12 * math.sin(i * 2.1 + t * 3), 1.6 + ((t * 0.5 + i / 6) % 1) * 1.2, 0, 0.09,
                    liquid, 0.8 * (1 - (t * 0.5 + i / 6) % 1)) for i in range(6)]
    return [_lamp(k.matrix, 0, 0.8, 0.5, liquid, 4, 0.55)], [_dot(k.matrix, 0, 0.6, 0, 1.1, liquid, 0.28)] + bubbles


def sword(k: Kit, t, colour, o):
    glow = colour or "#5fd7ff"
    hover = 0.0 if o.get("held") else 0.15 + 0.1 * math.sin(t * 2)
    m = E.chain(k.matrix, E.move(0, hover, 0), E.rot_z(-0.22 if o.get("held") else 0.0))
    j = Kit(k.batch, k.M, m)
    blade, gold, grip = j.mat(glow, 0.6, 0.6), j.mat("#f4c542", 0.12, 0.5), j.mat("#5a3424")
    j.box(blade, (0, 1.95, 0), (0.3, 1.9, 0.09), 0.03)
    j.can(blade, (0, 2.88, 0), 0.19, 0.0, 0.36, sides=4)
    j.box(j.mat("#ffffff", 1.0), (0, 1.95, 0.055), (0.05, 1.8, 0.01), 0.004)
    j.box(gold, (0, 0.96, 0), (1.0, 0.17, 0.22), 0.07)
    j.can(grip, (0, 0.34, 0), 0.11, 0.11, 0.56)
    j.ball(gold, (0, 0.26, 0), 0.17)
    j.ball(j.mat("#e23b6d", 0.5, 0.6), (0, 0.96, 0.13), 0.1)
    return ([_lamp(m, 0, 2.0, 0.5, glow, 5, 0.65)],
            [_dot(m, 0, 1.2 + i * 0.3, 0, 0.5, glow, 0.17) for i in range(6)] + _sparkle(m, t, glow, 8, 0.7, 3.0, 8))


def wand(k: Kit, t, colour, o):
    glow = colour or "#ffd84d"
    m = E.chain(k.matrix, E.rot_z(-0.5 + 0.1 * math.sin(t * 3)))
    j = Kit(k.batch, k.M, m)
    j.can(j.mat("#6b3f2a", 0, 0.3), (0, 0.1, 0), 0.08, 0.06, 1.35)
    star = j.mat(glow, 0.9)
    for i in range(5):
        a = math.radians(90 + 72 * i)
        tip = (math.cos(a) * 0.36, 1.66 + math.sin(a) * 0.36, 0)
        left = (math.cos(a - 0.628) * 0.15, 1.66 + math.sin(a - 0.628) * 0.15, 0.06)
        right = (math.cos(a + 0.628) * 0.15, 1.66 + math.sin(a + 0.628) * 0.15, 0.06)
        j.tri(star, left, tip, right)
        j.tri(star, (0, 1.66, 0.09), left, right)
    return [_lamp(m, 0, 1.7, 0.4, glow, 4, 0.6)], [_dot(m, 0, 1.66, 0.1, 0.8, glow, 0.35)] + _sparkle(
        E.chain(m, E.move(0, 1.1, 0)), t, glow, 12, 0.8, 1.2, 5)


def crown(k: Kit, t, colour, o):
    gold = k.mat(colour or "#f7c933", 0.18, 0.6)
    k.can(gold, (0, 0.1, 0), 0.62, 0.68, 0.34)
    for i in range(6):
        a = TAU * i / 6 + 0.3
        k.can(gold, (math.cos(a) * 0.6, 0.42, math.sin(a) * 0.6), 0.16, 0.0, 0.42, sides=8)
        k.ball(k.mat(("#e23b6d", "#41c7ff", "#54d96a")[i % 3], 0.5, 0.6),
               (math.cos(a) * 0.66, 0.27, math.sin(a) * 0.66), 0.09)
    return [], _sparkle(k.matrix, t, "#fff0a0", 7, 0.9, 1.3, 4)


def orb(k: Kit, t, colour, o):
    glow = colour or "#b56bff"
    k.can(k.mat("#6b4a2e"), (0, 0, 0), 0.55, 0.3, 0.45)
    k.ball(k.mat(glow, 0.75, 0.6), (0, 1.0, 0), 0.58)
    k.ball(k.mat("#ffffff", 0.9), (-0.2, 1.22, 0.5), (0.09, 0.13, 0.05))
    pulse = 0.3 + 0.1 * math.sin(t * 3)
    return [_lamp(k.matrix, 0, 1.0, 0.8, glow, 5.5, 0.7)], [_dot(k.matrix, 0, 1.0, 0, 1.5, glow, pulse)] + _sparkle(
        k.matrix, t, glow, 10, 1.1, 2.2, 6)


def crystal(k: Kit, t, colour, o):
    glow = colour or "#4fe3ff"
    material = k.mat(glow, 0.55, 0.7)
    for x, z, h, lean in ((0, 0, 1.6, 0), (-0.45, 0.1, 1.0, 0.4), (0.45, 0.05, 1.15, -0.35)):
        m = E.chain(k.matrix, E.move(x, 0, z), E.rot_z(lean))
        k.batch.add(E.cylinder(0.26, 0.3, h * 0.72, 6), material, m)
        k.batch.add(E.cylinder(0.3, 0.0, h * 0.34, 6), material, E.chain(m, E.move(0, h * 0.72, 0)))
    return [_lamp(k.matrix, 0, 1.0, 0.8, glow, 5, 0.65)], [_dot(k.matrix, 0, 0.9, 0.2, 1.3, glow, 0.22)]


def egg(k: Kit, t, colour, o):
    shell = colour or "#f6e7c8"
    wobble = math.sin(t * 9) * 0.09 * (1 if (t % 2.0) > 1.1 else 0)
    m = E.chain(k.matrix, E.rot_z(wobble))
    j = Kit(k.batch, k.M, m)
    j.ball(j.mat(shell, 0.05, 0.35), (0, 0.82, 0), (0.62, 0.84, 0.62))
    spot = j.mat("#8f5ad6", 0.2)
    for x, y, z in ((0.3, 1.15, 0.45), (-0.34, 0.75, 0.5), (0.18, 0.45, 0.55), (-0.1, 1.42, 0.34)):
        j.ball(spot, (x, y, z), (0.13, 0.15, 0.07))
    nest = k.mat("#8a5a2b")
    k.ring(nest, (0, 0.14, 0), 0.62, 0.16, E.rot_x(math.pi / 2))
    k.ring(nest, (0, 0.3, 0), 0.54, 0.1, E.rot_x(math.pi / 2 + 0.1))
    return [_lamp(k.matrix, 0, 1.0, 0.9, "#ffd9a0", 3, 0.35)], _sparkle(k.matrix, t, "#ffe9a8", 6, 0.9, 1.8, 2)


def portal(k: Kit, t, colour, o):
    glow = colour or "#8a5cff"
    centre = (0, 2.9, 0)
    k.ring(k.mat(glow, 0.8, 0.5), centre, 2.2, 0.26)
    k.ring(k.mat("#ffffff", 0.9), centre, 1.93, 0.07)
    k.can(k.mat(E.rgb(glow), 0.95), (0, 2.9, -0.2), 1.92, 1.92, 0.05, E.rot_x(math.pi / 2), 36)
    swirl = []
    for i in range(70):
        arm, f = i % 3, (i / 70 + t * 0.18) % 1
        a = f * 7 + arm * TAU / 3 + t * 2.2
        r = 1.85 * (1 - f)
        swirl.append(_dot(k.matrix, math.cos(a) * r, 2.9 + math.sin(a) * r, 0.15, 0.1 + 0.16 * (1 - f),
                          "#ffffff" if arm == 0 else glow, 0.75 * f + 0.15))
    swirl.append(_dot(k.matrix, 0, 2.9, 0.1, 0.8, "#ffffff", 0.55))
    return [_lamp(k.matrix, 0, 2.9, 1.2, glow, 8, 0.8)], swirl + _sparkle(k.matrix, t, glow, 16, 2.6, 5.0, 9, 0.12)


def chest(k: Kit, t, colour, o):
    wood, gold = k.mat(colour or "#8d4f27"), k.mat("#f4c542", 0.15, 0.5)
    k.box(wood, (0, 0.5, 0), (1.9, 1.0, 1.2), 0.08)
    opened = min(1.0, max(0.0, (t - 0.6) / 0.6)) if o.get("open") else 0.0
    lid = E.chain(k.matrix, E.move(0, 1.0, -0.6), E.rot_x(-1.9 * opened), E.move(0, 0.2, 0.6))
    j = Kit(k.batch, k.M, lid)
    j.box(wood, (0, 0, 0), (1.94, 0.46, 1.24), 0.2)
    for x in (-0.66, 0.66):
        j.box(gold, (x, 0.02, 0), (0.17, 0.5, 1.28), 0.04)
        k.box(gold, (x, 0.5, 0), (0.17, 1.02, 1.24), 0.04)
    k.box(gold, (0, 0.82, 0.63), (0.34, 0.4, 0.1), 0.04)
    if not opened:
        return [], _sparkle(k.matrix, t, "#ffe27a", 6, 1.2, 1.9, 7)
    k.box(k.mat("#ffd84d", 0.85), (0, 1.0, 0), (1.6, 0.14, 0.9), 0.05)
    return ([_lamp(k.matrix, 0, 1.7, 0.3, "#ffdd66", 6, 0.9 * opened)],
            [_dot(k.matrix, 0, 1.4, 0, 1.7, "#ffd84d", 0.45 * opened)] + _sparkle(k.matrix, t, "#fff0a0", 18, 1.2,
                                                                                3.2, 11))


def key(k: Kit, t, colour, o):
    gold = k.mat(colour or "#f4c542", 0.25, 0.7)
    m = E.chain(k.matrix, E.move(0, 0.3 + 0.08 * math.sin(t * 2.5), 0), E.rot_y(0.3 * math.sin(t * 1.7)))
    j = Kit(k.batch, k.M, m)
    j.ring(gold, (0, 1.2, 0), 0.34, 0.1)
    j.can(gold, (0, 0.05, 0), 0.09, 0.09, 0.86)
    for y, w in ((0.1, 0.34), (0.34, 0.25)):
        j.box(gold, (w / 2, y, 0), (w, 0.13, 0.11), 0.03)
    return [_lamp(m, 0, 0.9, 0.5, "#ffd84d", 3, 0.45)], [_dot(m, 0, 0.9, 0, 0.8, "#ffd84d", 0.2)] + _sparkle(
        m, t, "#fff0a0", 7, 0.7, 1.6, 12)


def door(k: Kit, t, colour, o):
    wood, frame, gold = k.mat(colour or "#8a2f36"), k.mat("#5b3b2a"), k.mat("#f4c542", 0.2, 0.6)
    for x in (-1.6, 1.6):
        k.box(frame, (x, 3.1, 0), (0.36, 6.2, 0.6), 0.08)
    k.box(frame, (0, 6.3, 0), (3.56, 0.4, 0.6), 0.1)
    opened = min(1.0, max(0.0, (t - 0.8) / 1.2)) if o.get("open") else 0.0
    glow = k.mat("#fff2b8", 0.97)
    if opened:
        k.box(glow, (0, 3.05, -0.2), (2.84, 6.0, 0.05), 0.01)
    leaf = E.chain(k.matrix, E.move(-1.42, 0, 0.05), E.rot_y(-1.7 * opened), E.move(1.42, 0, 0))
    j = Kit(k.batch, k.M, leaf)
    j.box(wood, (0, 3.05, 0), (2.82, 6.02, 0.22), 0.07)
    for x in (-0.66, 0.66):
        for y, h in ((1.55, 2.0), (4.35, 2.5)):
            j.box(j.mat(colour or "#a53b43"), (x, y, 0.13), (1.05, h, 0.08), 0.05)
    j.ball(gold, (1.05, 2.9, 0.24), 0.17)
    if not opened:
        return [], []
    return ([_lamp(k.matrix, 0, 3.0, 0.8, "#ffedb0", 8, 0.9 * opened)],
            [_dot(k.matrix, 0, 3.0, 0.2, 3.0, "#ffedb0", 0.25 * opened)])


def book(k: Kit, t, colour, o):
    cover, page = k.mat(colour or "#7a2f8f", 0.1), k.mat("#fbf2dc", 0.15)
    m = E.chain(k.matrix, E.move(0, 0.5 + 0.1 * math.sin(t * 2), 0), E.rot_x(0.75))
    j = Kit(k.batch, k.M, m)
    for side in (-1, 1):
        j.box(cover, (side * 0.56, 0, 0), (1.12, 0.14, 1.44), 0.05, E.rot_z(side * 0.16))
        j.box(page, (side * 0.53, 0.12, 0), (1.0, 0.11, 1.32), 0.04, E.rot_z(side * 0.16))
        for i in range(5):
            j.box(j.mat("#8a7f99"), (side * 0.54, 0.19 + side * 0.0, -0.45 + i * 0.22), (0.7, 0.012, 0.05), 0.004,
                  E.rot_z(side * 0.16))
    return [_lamp(m, 0, 0.8, 0, "#ffe9a8", 3.5, 0.55)], _sparkle(m, t, "#ffe27a", 14, 0.9, 2.0, 13)


def letter(k: Kit, t, colour, o):
    paper = k.mat(colour or "#fbf0d6", 0.1)
    m = E.chain(k.matrix, E.move(0, 0.55, 0), E.rot_z(0.06 * math.sin(t * 3)))
    j = Kit(k.batch, k.M, m)
    j.box(paper, (0, 0, 0), (1.3, 0.88, 0.07), 0.03)
    fold = j.mat("#e7d5ae")
    j.tri(fold, (-0.63, 0.42, 0.045), (0, -0.06, 0.045), (0.63, 0.42, 0.045))
    j.ball(j.mat("#d62f3f", 0.25, 0.4), (0, 0.0, 0.06), (0.16, 0.16, 0.06))
    return [], _sparkle(m, t, "#fff0a0", 5, 0.9, 0.9, 14)


def cake(k: Kit, t, colour, o):
    icing, base = k.mat(colour or "#f7a8c4", 0.08), k.mat("#fbeed8", 0.06)
    k.can(k.mat("#e9e9ef", 0, 0.3), (0, 0, 0), 1.55, 1.55, 0.14, sides=30)
    k.can(base, (0, 0.14, 0), 1.3, 1.3, 0.68, sides=30)
    k.can(icing, (0, 0.82, 0), 0.92, 0.92, 0.48, sides=30)
    k.ring(icing, (0, 0.82, 0), 1.25, 0.09, E.rot_x(math.pi / 2))
    flames, lit = [], not o.get("out")
    for i in range(10):
        a = TAU * i / 10
        x, z = math.cos(a) * 0.66, math.sin(a) * 0.66
        k.can(k.mat(("#ff6b8b", "#59c8ff", "#8ee06a", "#ffc83d")[i % 4], 0.2), (x, 1.3, z), 0.055, 0.055, 0.5, sides=8)
        if lit:
            flick = 0.02 * math.sin(t * 17 + i * 1.7)
            k.ball(k.mat("#ffe24a", 1.0), (x, 1.93 + flick, z), (0.07, 0.13 + flick, 0.07))
            flames.append(_dot(k.matrix, x, 1.93, z, 0.26, "#ffbf3a", 0.5))
    return ([_lamp(k.matrix, 0, 2.3, 0.4, "#ffca5c", 4.5, 0.6)] if lit else []), flames


def pancakes(k: Kit, t, colour, o):
    k.can(k.mat("#eef0f5", 0, 0.4), (0, 0, 0), 0.95, 1.05, 0.1, sides=30)
    for i in range(4):
        k.can(k.mat("#c9842f" if i % 2 else "#dc9a3d"), (0.03 * math.sin(i * 3), 0.1 + i * 0.17, 0), 0.72, 0.72, 0.15)
    k.box(k.mat("#ffe36b", 0.2), (0, 0.84, 0), (0.3, 0.13, 0.3), 0.04, E.rot_y(0.5))
    return [], []


def gift(k: Kit, t, colour, o):
    wrap, ribbon = k.mat(colour or "#3fb6e8"), k.mat("#ffd23f", 0.15, 0.4)
    k.box(wrap, (0, 0.6, 0), (1.3, 1.2, 1.3), 0.08)
    k.box(wrap, (0, 1.27, 0), (1.42, 0.28, 1.42), 0.07)
    k.box(ribbon, (0, 0.7, 0), (0.24, 1.43, 1.45), 0.02)
    k.box(ribbon, (0, 0.7, 0), (1.45, 1.43, 0.24), 0.02)
    for side in (-1, 1):
        k.ring(ribbon, (side * 0.24, 1.6, 0), 0.22, 0.07, E.rot_z(side * 0.5))
    return [], _sparkle(k.matrix, t, "#fff0a0", 7, 1.2, 2.1, 15)


def _text_picture(text: str, ink: str, paper: str, size=(512, 320)) -> Image.Image:
    image = Image.new("RGB", size, paper)
    d = ImageDraw.Draw(image)
    d.rectangle([14, 14, size[0] - 15, size[1] - 15], outline=ink, width=10)
    face, lines = fitted_lines(text.upper(), size[0] - 70, size[1] - 60, start=110)
    step = face.size * 1.12
    y = size[1] / 2 - step * (len(lines) - 1) / 2
    for line in lines:
        d.text((size[0] / 2, y), line, font=face, fill=ink, anchor="mm")
        y += step
    return image


def sign(k: Kit, t, colour, o):
    words = str(o.get("text") or "NO ENTRY")[:40]
    paper = colour or "#fdf0c9"
    post = k.mat("#7a5236")
    k.box(post, (0, 1.0, -0.1), (0.24, 2.0, 0.2), 0.04)
    k.box(post, (0, 2.85, -0.06), (3.0, 1.94, 0.12), 0.05)
    picture = k.M.picture(("sign", words, paper), lambda: _text_picture(words, "#2a1c33", paper), glow=0.2, cast=False)
    k.batch.add(E.quad((-1.42, 3.74, 0.02), (1.42, 3.74, 0.02), (1.42, 1.96, 0.02), (-1.42, 1.96, 0.02)), picture,
                k.matrix)
    return [], []


def _wanted(kind: str) -> Image.Image:
    image = Image.new("RGB", (320, 420), "#f3e3bd")
    d = ImageDraw.Draw(image)
    d.rectangle([10, 10, 309, 409], outline="#5a3a22", width=8)
    d.text((160, 55), "WANTED" if kind == "wanted" else "MISSING", font=font(58), fill="#4a2a18", anchor="mm")
    d.rounded_rectangle([75, 110, 245, 290], radius=46, fill="#8a4fd0")
    for x in (122, 198):
        d.ellipse([x - 26, 160, x + 26, 212], fill="white")
        d.ellipse([x - 10, 176, x + 10, 196], fill="#1a1022")
    d.arc([110, 205, 210, 270], 20, 160, fill="#1a1022", width=10)
    d.text((160, 350), "?  ?  ?", font=font(52), fill="#b32b2b", anchor="mm")
    return image


def poster(k: Kit, t, colour, o):
    kind = "missing" if "miss" in str(o.get("text", "")).lower() else "wanted"
    picture = k.M.picture(("poster", kind), lambda: _wanted(kind), glow=0.15, cast=False)
    k.box(k.mat("#7a5236"), (0, 1.65, -0.08), (1.6, 2.06, 0.08), 0.02)
    k.batch.add(E.quad((-0.74, 2.62, 0.0), (0.74, 2.62, 0.0), (0.74, 0.68, 0.0), (-0.74, 0.68, 0.0)), picture, k.matrix)
    return [], []


def clock(k: Kit, t, colour, o):
    rim, paper, ink = k.mat(colour or "#d9463b", 0.1, 0.4), k.mat("#fdf8ea", 0.3), k.mat("#2a2233")
    turn = E.rot_x(math.pi / 2)
    k.can(rim, (0, 1.5, -0.2), 1.3, 1.3, 0.34, turn, 36)
    k.can(paper, (0, 1.5, 0.02), 1.1, 1.1, 0.14, turn, 36)
    for i in range(12):
        a = TAU * i / 12
        k.ball(ink, (math.sin(a) * 0.9, 1.5 + math.cos(a) * 0.9, 0.18), 0.06)
    for length, speed, width in ((0.8, 3.2, 0.07), (0.55, 0.27, 0.11)):
        a = t * speed
        m = E.chain(k.matrix, E.move(0, 1.5, 0.2), E.rot_z(-a))
        k.batch.add(E.box(width, length, 0.05, 0.02, 1), ink, E.chain(m, E.move(0, length / 2 - 0.05, 0)))
    k.ball(rim, (0, 1.5, 0.24), 0.11)
    return [], []


def phone(k: Kit, t, colour, o):
    m = E.chain(k.matrix, E.move(0, 0.75, 0), E.rot_z(0.04 * math.sin(t * 25) * ((t % 1.4) < 0.5)))
    j = Kit(k.batch, k.M, m)
    j.box(j.mat(colour or "#23222c", 0, 0.5), (0, 0, 0), (0.78, 1.4, 0.13), 0.1)
    j.box(j.mat("#79e0ff", 0.92), (0, 0.02, 0.07), (0.66, 1.18, 0.012), 0.004)
    for i, w in enumerate((0.46, 0.34, 0.42)):
        j.box(j.mat("#1c3a56", 0.9), (0, 0.3 - i * 0.2, 0.082), (w, 0.07, 0.005), 0.002)
    return [_lamp(m, 0, 0, 0.6, "#79e0ff", 3, 0.5)], [_dot(m, 0, 0, 0.2, 0.9, "#79e0ff", 0.18)]


def mirror(k: Kit, t, colour, o):
    gold = k.mat(colour or "#e9b949", 0.12, 0.6)
    k.box(gold, (0, 0.2, 0), (1.3, 0.4, 0.8), 0.1)
    k.box(gold, (0, 2.7, -0.06), (2.4, 4.6, 0.2), 0.5, seg=3)
    k.box(k.mat("#bfe8ff", 0.75, 0.8), (0, 2.7, 0.07), (2.0, 4.2, 0.04), 0.012)
    k.box(k.mat("#ffffff", 0.95), (-0.45, 3.4, 0.1), (0.16, 1.6, 0.01), 0.004, E.rot_z(-0.5))
    return [_lamp(k.matrix, 0, 2.8, 1.0, "#9fdcff", 5, 0.5)], _sparkle(k.matrix, t, "#d8f4ff", 10, 1.5, 4.8, 16)


def ring_item(k: Kit, t, colour, o):
    m = E.chain(k.matrix, E.move(0, 0.8 + 0.1 * math.sin(t * 2.3), 0), E.rot_y(t * 1.6))
    j = Kit(k.batch, k.M, m)
    j.ring(j.mat(colour or "#f7c933", 0.35, 0.7), (0, 0, 0), 0.46, 0.11)
    j.ball(j.mat("#47e6c1", 0.7, 0.8), (0, 0.6, 0), (0.2, 0.17, 0.2))
    return [_lamp(k.matrix, 0, 0.9, 0.6, "#47e6c1", 3.5, 0.5)], _sparkle(k.matrix, t, "#c8fff0", 9, 0.8, 1.7, 17)


def balloon(k: Kit, t, colour, o):
    bob = 0.2 * math.sin(t * 1.6)
    k.ball(k.mat(colour or "#ff4757", 0.1, 0.6), (bob * 0.4, 3.2 + bob, 0), (0.6, 0.74, 0.6))
    k.can(k.mat("#f4f4f4"), (0, 0, 0), 0.015, 0.015, 2.5 + bob, sides=6)
    return [], []


def bottle(k: Kit, t, colour, o):
    glass = colour or "#7fd6ff"
    k.can(k.mat(glass, 0.35, 0.7), (0, 0, 0), 0.42, 0.42, 0.95)
    k.ball(k.mat(glass, 0.35, 0.7), (0, 0.95, 0), (0.42, 0.22, 0.42))
    k.can(k.mat(glass, 0.35, 0.7), (0, 1.05, 0), 0.15, 0.15, 0.36)
    k.can(k.mat("#a9713d"), (0, 1.41, 0), 0.18, 0.18, 0.16)
    k.ball(k.mat("#fff6c2", 1.0), (0.08 * math.sin(t * 2), 0.55 + 0.1 * math.sin(t * 3), 0.3), 0.14)
    return [_lamp(k.matrix, 0, 0.6, 0.6, "#fff0a8", 3, 0.4)], [_dot(k.matrix, 0, 0.55, 0.3, 0.55, "#fff0a8", 0.45)]


def lantern(k: Kit, t, colour, o):
    glow, iron = colour or "#ffb340", k.mat("#2c2632", 0, 0.4)
    k.box(iron, (0, 0.08, 0), (0.8, 0.16, 0.8), 0.04)
    k.box(k.mat(glow, 0.9), (0, 0.6, 0), (0.6, 0.86, 0.6), 0.12)
    for x in (-0.33, 0.33):
        for z in (-0.33, 0.33):
            k.box(iron, (x, 0.6, z), (0.07, 0.95, 0.07), 0.02)
    k.can(iron, (0, 1.08, 0), 0.52, 0.16, 0.3, sides=4)
    k.ring(iron, (0, 1.5, 0), 0.16, 0.035)
    return [_lamp(k.matrix, 0, 0.7, 0.6, glow, 5, 0.75)], [_dot(k.matrix, 0, 0.6, 0.3, 1.0, glow, 0.25)]


def coins(k: Kit, t, colour, o):
    gold = k.mat(colour or "#f7c933", 0.3, 0.7)
    rnd = random.Random(21)
    for _ in range(34):
        r, a = rnd.random() ** 0.6 * 1.1, rnd.uniform(0, TAU)
        y = max(0.04, (1.1 - r) * 0.55 * rnd.random() + 0.04)
        k.can(gold, (math.cos(a) * r, y, math.sin(a) * r * 0.7), 0.24, 0.24, 0.08,
              E.chain(E.rot_x(rnd.uniform(-0.4, 0.4)), E.rot_z(rnd.uniform(-0.4, 0.4))), 14)
    return [_lamp(k.matrix, 0, 1.2, 0.6, "#ffd84d", 3.5, 0.4)], _sparkle(k.matrix, t, "#fff5b8", 8, 1.2, 1.2, 22)


def hole(k: Kit, t, colour, o):
    k.can(k.mat("#120b08", 1.0), (0, 0.0, 0), 1.25, 1.25, 0.03, sides=30)
    rim = k.mat("#7b5334")
    rnd = random.Random(31)
    for i in range(13):
        a = TAU * i / 13
        k.box(rim, (math.cos(a) * 1.35, 0.1, math.sin(a) * 1.35), (0.5, rnd.uniform(0.18, 0.36), 0.36), 0.1,
              E.rot_y(-a + 1.57))
    return [], []


# ---------------------------------------------------------------- creatures

def monster(k: Kit, t, colour, o):
    """A big friendly-scary creature; `mood` can be happy, angry or sleepy."""
    body = colour or "#7b4fd6"
    mood = o.get("mood", "happy")
    skin = k.mat(body, 0.04)
    dark = k.mat(tuple(int(v * 0.72) for v in E.rgb(body)))
    white, black = k.mat("#ffffff", 0.3, 0.5), k.mat("#160f20", 0, 0.6)
    horn = k.mat("#ffe6b0", 0.1, 0.4)
    breathe = 0.05 * math.sin(t * 3)
    roar = max(0.0, math.sin(min(1.0, max(0.0, t - 0.4) / 0.8) * math.pi)) if mood == "angry" else 0.0

    for side in (-1, 1):
        k.box(dark, (side * 0.85, 0.42, 0.1), (0.9, 0.84, 1.1), 0.3)
        for i in (-1, 0, 1):
            k.ball(horn, (side * 0.85 + i * 0.25, 0.14, 0.66), (0.11, 0.1, 0.14))
    k.box(skin, (0, 2.3 + breathe, 0), (3.2, 3.3 + breathe, 2.3), 1.0, seg=4)
    k.box(k.mat(tuple(min(255, int(v * 1.25 + 30)) for v in E.rgb(body))), (0, 1.55, 0.75), (1.9, 1.4, 0.95), 0.45,
          seg=3)
    for side in (-1, 1):
        swing = 0.25 * math.sin(t * 2.2 + side) + (1.7 * roar)
        arm = E.chain(k.matrix, E.move(side * 1.65, 2.8, 0.1), E.rot_z(side * (0.35 + swing)))
        j = Kit(k.batch, k.M, arm)
        j.box(skin, (0, -0.75, 0), (0.72, 1.6, 0.8), 0.33)
        j.ball(dark, (0, -1.6, 0.05), 0.46)
        k.can(horn, (side * 0.95, 3.75, 0), 0.3, 0.0, 0.95, E.rot_z(-side * 0.45), 12)
        blink = (t % 3.4) < 0.12 or mood == "sleepy"
        x = side * 0.62
        if blink:
            k.box(black, (x, 3.0, 1.2), (0.6, 0.09, 0.1), 0.04)
        else:
            k.ball(white, (x, 3.0, 1.02), (0.45, 0.48, 0.3))
            k.ball(black, (x + 0.05 * math.sin(t), 2.98, 1.3), (0.2, 0.23, 0.08))
            k.ball(k.mat("#ffffff", 1.0), (x + 0.09, 3.08, 1.37), 0.07)
        if mood == "angry":
            k.box(black, (x, 3.55, 1.14), (0.85, 0.16, 0.16), 0.06, E.rot_z(side * 0.42))
    opening = 0.45 + 0.55 * roar if mood == "angry" else 0.42
    k.box(black, (0, 2.0, 1.1), (1.55, opening, 0.22), 0.1)
    for i in range(5):
        x = -0.6 + i * 0.3
        k.can(white, (x, 2.0 + opening / 2 + 0.02, 1.22), 0.11, 0.0, 0.26, E.rot_x(math.pi), 8)
        if i in (1, 3):
            k.can(white, (x, 2.0 - opening / 2 - 0.02, 1.22), 0.11, 0.0, 0.22, None, 8)
    return [], []


def shadow(k: Kit, t, colour, o):
    """A tall shadow creature with glowing eyes."""
    skin, eye = k.mat("#1b1430", 0.1), k.mat(colour or "#ffe14a", 1.0)
    sway = 0.14 * math.sin(t * 1.4)
    for y, w, h in ((0.8, 1.8, 1.7), (2.3, 1.6, 1.8), (3.8, 1.9, 1.7), (5.2, 1.5, 1.4)):
        x = sway * y / 4
        k.box(skin, (x, y, -0.1), (w, h, 1.2), 0.55, seg=3)
    for side in (-1, 1):
        k.can(skin, (side * 0.55 + sway, 5.6, 0), 0.3, 0.0, 1.1, E.rot_z(-side * 0.55), 8)
        arm = E.chain(k.matrix, E.move(side * 0.95 + sway, 4.1, 0), E.rot_z(side * (0.55 + 0.18 * math.sin(t * 2))))
        j = Kit(k.batch, k.M, arm)
        j.box(skin, (0, -1.3, 0), (0.45, 2.8, 0.5), 0.22)
        for i in (-1, 0, 1):
            j.can(skin, (i * 0.17, -2.65, 0), 0.09, 0.0, 0.6, E.rot_x(math.pi), 6)
        k.ball(eye, (side * 0.36 + sway * 1.3, 5.3, 0.62), (0.22, 0.13, 0.1), E.rot_z(side * 0.35))
    mist = [_dot(k.matrix, math.sin(i * 2.4 + t) * 1.4, 0.4 + (i % 4) * 0.5, 0.4, 0.8, "#2b1c4d", 0.45, False)
            for i in range(10)]
    glows = [_dot(k.matrix, side * 0.36 + sway * 1.3, 5.3, 0.8, 0.45, colour or "#ffe14a", 0.5) for side in (-1, 1)]
    return [], mist + glows


def dragon(k: Kit, t, colour, o):
    body = colour or "#2fbf71"
    skin, belly = k.mat(body, 0.04), k.mat("#ffe39a")
    horn, black = k.mat("#fff0c8", 0.1), k.mat("#160f20", 0, 0.6)
    flap = 0.45 * math.sin(t * 4)
    k.ball(skin, (0, 1.7, -0.3), (1.35, 1.3, 1.6))
    k.ball(belly, (0, 1.45, 0.55), (0.95, 0.98, 0.9))
    for side in (-1, 1):
        k.box(skin, (side * 0.85, 0.45, 0.35), (0.65, 0.9, 0.95), 0.28)
        wing = E.chain(k.matrix, E.move(side * 0.95, 2.6, -0.7), E.rot_z(side * flap))
        j = Kit(k.batch, k.M, wing)
        membrane = j.mat(tuple(int(v * 0.75) for v in E.rgb(body)), 0.08)
        points = [(0, 0), (1.3, 1.6), (2.9, 1.2), (2.3, 0.3), (2.7, -0.5), (1.6, -0.3), (1.5, -1.2), (0.4, -0.6)]
        for a, b in zip(points[1:], points[2:]):
            j.tri(membrane, (0, 0, 0), (side * a[0], a[1], 0), (side * b[0], b[1], 0))
        j.box(skin, (side * 0.72, 0.85, 0), (0.22, 2.1, 0.22), 0.09, E.rot_z(-side * 0.68))
    for i, (y, z, r) in enumerate(((2.75, 0.25, 0.7), (3.35, 0.55, 0.62), (3.9, 0.75, 0.58))):
        k.ball(skin, (0.08 * math.sin(t * 2 + i), y, z), r)
    head = E.chain(k.matrix, E.move(0.14 * math.sin(t * 1.6), 4.5, 0.95), E.rot_z(0.08 * math.sin(t * 1.9)))
    h = Kit(k.batch, k.M, head)
    h.box(skin, (0, 0, 0), (1.5, 1.2, 1.25), 0.45, seg=3)
    h.box(skin, (0, -0.25, 0.75), (1.05, 0.65, 0.8), 0.28, seg=3)
    for side in (-1, 1):
        h.ball(h.mat("#ffffff", 0.3), (side * 0.38, 0.2, 0.55), (0.27, 0.3, 0.2))
        h.ball(black, (side * 0.38, 0.2, 0.74), (0.1, 0.17, 0.05))
        h.ball(black, (side * 0.24, -0.14, 1.16), 0.075)
        h.can(horn, (side * 0.45, 0.5, -0.15), 0.19, 0.0, 0.75, E.rot_z(-side * 0.4), 10)
        h.ball(skin, (side * 0.82, 0.3, -0.2), (0.14, 0.34, 0.24))
    for i in range(6):
        f = i / 6
        k.ball(skin, (1.0 + f * 1.8 + 0.1 * math.sin(t * 2 + i), 0.8 - f * 0.45, -0.9 + f * 1.0), 0.55 - f * 0.4)
    puffs = []
    if o.get("mood") == "angry":
        for i in range(26):
            f = (t * 1.3 + i / 26) % 1
            puffs.append(_dot(head, math.sin(i * 3.1) * f * 0.7, -0.45 + math.cos(i * 2.3) * f * 0.5, 1.3 + f * 2.6,
                              0.18 + f * 0.6, "#ffb02e" if f < 0.6 else "#ff5a1f", 0.8 * (1 - f)))
    return ([_lamp(head, 0, -0.4, 2.2, "#ff8a2a", 5, 0.8)] if puffs else []), puffs


def ghost(k: Kit, t, colour, o):
    skin, black = k.mat(colour or "#eef4ff", 0.45), k.mat("#231a3a")
    bob = 0.25 * math.sin(t * 2)
    k.ball(skin, (0, 3.0 + bob, 0), (1.0, 1.05, 0.9))
    k.can(skin, (0, 1.4 + bob, 0), 1.2, 0.98, 1.65, sides=24)
    for i in range(10):
        a = TAU * i / 10
        k.ball(skin, (math.cos(a) * 0.95, 1.4 + bob + 0.1 * math.sin(t * 5 + i), math.sin(a) * 0.95), 0.3)
    for side in (-1, 1):
        k.ball(black, (side * 0.34, 3.1 + bob, 0.85), (0.16, 0.25, 0.08))
        k.ball(skin, (side * 1.15, 2.3 + bob + 0.15 * math.sin(t * 3 + side), 0.2), (0.28, 0.42, 0.28),
               E.rot_z(side * 0.8))
    k.ball(black, (0, 2.6 + bob, 0.9), (0.17, 0.22, 0.07))
    return [_lamp(k.matrix, 0, 2.6, 1.4, "#cfe0ff", 4, 0.4)], [_dot(k.matrix, 0, 2.6 + bob, 0, 2.2, "#bcd2ff", 0.16)]


def pet(k: Kit, t, colour, o):
    """A small creature: a cat-like friend."""
    body = colour or "#ff9f43"
    skin, black, white = k.mat(body), k.mat("#1a1224", 0, 0.6), k.mat("#fff7ea")
    hop = 0.14 * abs(math.sin(t * 4))
    k.box(skin, (0, 0.62 + hop, -0.2), (0.95, 0.8, 1.15), 0.36, seg=3)
    k.box(skin, (0, 1.38 + hop, 0.25), (1.2, 0.98, 0.95), 0.4, seg=3)
    k.ball(white, (0, 1.2 + hop, 0.66), (0.34, 0.22, 0.12))
    for side in (-1, 1):
        k.can(skin, (side * 0.4, 1.78 + hop, 0.25), 0.22, 0.0, 0.46, E.rot_z(-side * 0.25), 8)
        k.ball(black, (side * 0.26, 1.47 + hop, 0.71), (0.11, 0.15, 0.06))
        k.ball(k.mat("#ffffff", 1.0), (side * 0.26 + 0.04, 1.52 + hop, 0.77), 0.04)
        for z in (0.2, -0.6):
            k.box(skin, (side * 0.3, 0.18, z), (0.27, 0.42, 0.3), 0.12)
    for i in range(5):
        k.ball(skin, (0.1 * math.sin(t * 5 + i), 0.8 + i * 0.2 + hop, -0.82 - 0.1 * math.sin(i / 2)), 0.17 - i * 0.012)
    return [], []


def car(k: Kit, t, colour, o):
    paint, glass = k.mat(colour or "#2f8fe8", 0.02, 0.5), k.mat("#bfe6ff", 0.25, 0.7)
    tyre, hub = k.mat("#24222a"), k.mat("#d9dbe2", 0, 0.5)
    k.box(paint, (0, 1.0, 0), (4.2, 1.1, 2.1), 0.45, seg=3)
    k.box(paint, (-0.35, 1.9, 0), (2.4, 0.95, 1.95), 0.38, seg=3)
    k.box(glass, (-0.35, 1.94, 0.02), (2.1, 0.66, 2.0), 0.25)
    for x in (-1.35, 1.35):
        for z in (-1.0, 1.0):
            turn = E.rot_x(math.pi / 2)
            k.can(tyre, (x, 0.55, z - 0.2), 0.55, 0.55, 0.4, turn, 20)
            k.can(hub, (x, 0.55, z + (0.21 if z > 0 else -0.27)), 0.24, 0.24, 0.06, turn, 14)
    k.box(k.mat("#fff4bd", 0.8), (2.08, 1.05, 0.6), (0.1, 0.24, 0.4), 0.04)
    return [], []


ITEMS = {
    "pill": pill, "potion": potion, "sword": sword, "wand": wand, "crown": crown, "orb": orb, "crystal": crystal,
    "egg": egg, "portal": portal, "chest": chest, "key": key, "door": door, "book": book, "letter": letter,
    "cake": cake, "pancakes": pancakes, "gift": gift, "sign": sign, "poster": poster, "clock": clock,
    "phone": phone, "mirror": mirror, "ring": ring_item, "balloon": balloon, "bottle": bottle, "lantern": lantern,
    "coins": coins, "hole": hole, "car": car, "monster": monster, "shadow": shadow, "dragon": dragon,
    "ghost": ghost, "pet": pet,
}
# How big each thing is (width, height), for placing it and framing the camera on it.
SIZES = {
    "pill": (1.2, 1.8), "potion": (1.3, 1.6), "sword": (1.1, 3.2), "wand": (1.0, 2.0), "crown": (1.5, 0.9),
    "orb": (1.3, 1.6), "crystal": (1.5, 1.7), "egg": (1.6, 1.7), "portal": (5.0, 5.4), "chest": (2.0, 1.6),
    "key": (0.9, 1.6), "door": (3.6, 6.5), "book": (2.3, 1.3), "letter": (1.3, 1.1), "cake": (3.1, 2.1),
    "pancakes": (2.1, 1.0), "gift": (1.5, 1.8), "sign": (3.0, 3.8), "poster": (1.6, 2.7), "clock": (2.6, 2.8),
    "phone": (0.8, 1.5), "mirror": (2.4, 5.0), "ring": (1.1, 1.6), "balloon": (1.2, 4.0), "bottle": (0.9, 1.6),
    "lantern": (0.9, 1.6), "coins": (2.3, 0.9), "hole": (3.0, 0.4), "car": (4.3, 2.4), "monster": (4.6, 4.8),
    "shadow": (3.6, 6.4), "dragon": (6.0, 5.2), "ghost": (2.6, 4.2), "pet": (1.3, 2.0),
}
HANDHELD = ("pill", "potion", "sword", "wand", "crown", "orb", "egg", "key", "book", "letter", "gift", "phone",
            "ring", "bottle", "lantern", "cake", "pancakes", "crystal", "pet")
CREATURES = ("monster", "shadow", "dragon", "ghost")


def build(batch: E.Batch, materials: E.Materials, name: str, matrix, t: float, colour=None, options=None):
    """Add one thing and return its (lights, particles)."""
    maker = ITEMS.get(name)
    if maker is None:
        return [], []
    return maker(Kit(batch, materials, matrix), t, colour, options or {})
