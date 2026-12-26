"""The places in the town. Each builder returns a Set: fixed geometry, light, sky and drifting specks."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw

from . import engine as E

TAU = 2 * math.pi
# the landmark wall and planet bands get one of these per story, so no two stories look alike
PALETTES = (
    ("#ff5d5d", "#ff9f43", "#ffd93d", "#63d471", "#47b5ff", "#9b7bff"),
    ("#4b2fbf", "#7446e0", "#a066f2", "#cf8cf5", "#ff9fdc", "#ffd1ec"),
    ("#0b7a8f", "#12a5a0", "#3fcfae", "#8ee8b0", "#ffe27a", "#ffb84d"),
    ("#c81e4a", "#ee3f5f", "#ff6f6f", "#ff9a76", "#ffc48c", "#ffe8b0"),
    ("#123a8c", "#1f66c9", "#2f9be8", "#63c9f5", "#b4ecff", "#ffffff"),
)


@dataclass
class Set:
    static: E.Batch
    light: dict
    sky: tuple                      # (top colour, lower colour, stars)
    lamps: list = field(default_factory=list)
    vignette: float = 0.3
    specks: tuple = ("#ffffff", 14, 0.11, 0.55)   # colour, how many, size, opacity
    tint: tuple = (1.0, 1.0, 1.0)


def sky_picture(width: int, height: int, top, low, stars: bool, seed: int = 7) -> np.ndarray:
    k = np.clip(np.linspace(0, 1, height) * 1.9, 0, 1)[:, None] ** 1.15
    colours = np.array(E.rgb(top)) * (1 - k) + np.array(E.rgb(low)) * k
    picture = np.repeat(colours[:, None, :], width, axis=1)
    if stars:
        rnd = random.Random(seed)
        image = Image.fromarray(picture.astype(np.uint8))
        d = ImageDraw.Draw(image)
        for _ in range(260):
            x, y, r = rnd.uniform(0, width), rnd.uniform(0, height), rnd.choice((1.0, 1.4, 1.4, 2.2, 3.0))
            shade = rnd.randint(150, 255)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(shade, shade, 255))
        return np.asarray(image, np.uint8).copy()
    return picture.astype(np.uint8)


def _planks(base: str, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    image = Image.new("RGB", (1024, 1024), base)
    d = ImageDraw.Draw(image)
    colour = E.rgb(base)
    step = 1024 / 16
    for i in range(16):
        shade = rnd.uniform(0.92, 1.07)
        d.rectangle([i * step, 0, (i + 1) * step, 1024], fill=tuple(min(255, int(v * shade)) for v in colour))
        d.line([(i * step, 0), (i * step, 1024)], fill=tuple(int(v * 0.66) for v in colour), width=4)
        y = rnd.uniform(0, 400)
        while y < 1024:
            d.line([(i * step, y), ((i + 1) * step, y)], fill=tuple(int(v * 0.7) for v in colour), width=3)
            y += rnd.uniform(300, 600)
    return image


def _stones(base: str, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    colour = E.rgb(base)
    image = Image.new("RGB", (1024, 1024), tuple(int(v * 0.7) for v in colour))
    d = ImageDraw.Draw(image)
    for row in range(12):
        offset = (row % 2) * 64
        for col in range(-1, 9):
            x, y, shade = col * 128 + offset, row * 86, rnd.uniform(0.9, 1.1)
            d.rounded_rectangle([x + 4, y + 4, x + 124, y + 82], radius=12,
                                fill=tuple(min(255, int(v * shade)) for v in colour))
    return image


class _Builder:
    def __init__(self, M: E.Materials, seed: int, palette) -> None:
        self.M, self.batch, self.rnd = M, E.Batch(), random.Random(seed)
        self.palette = palette
        self.lamps: list = []

    def mat(self, colour, glow=0.0, shine=0.05, cast=True):
        return self.M.add(colour, glow=glow, shine=shine, cast=cast)

    def add(self, mesh, material, pos=(0, 0, 0), rot=None, size=None):
        m = E.move(*pos)
        if rot is not None:
            m = E.chain(m, rot)
        if size is not None:
            m = E.chain(m, E.scale(*size))
        self.batch.add(mesh, material, m)

    def box(self, material, pos, size, r=0.08, rot=None, seg=2):
        self.add(E.box(round(size[0], 3), round(size[1], 3), round(size[2], 3), r, seg), material, pos, rot)

    def ball(self, material, pos, size):
        size = (size, size, size) if isinstance(size, (int, float)) else size
        self.add(E.sphere(10, 14), material, pos, None, size)

    def can(self, material, pos, bottom, top, height, rot=None, sides=16):
        self.add(E.cylinder(round(bottom, 3), round(top, 3), round(height, 3), sides), material, pos, rot)

    def ground(self, material, x0, x1, z0, z1, y=0.0):
        self.batch.add(E.quad((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)), material)

    def lamp(self, pos, colour, radius, strength):
        self.lamps.append((*pos, *(v / 255 * strength for v in E.rgb(colour)), radius))

    # -- larger pieces ------------------------------------------------

    def house(self, x, z, wall, roof, turn=0.0, size=1.0, lit=False):
        base = E.chain(E.move(x, 0, z), E.rot_y(turn), E.scale(size))

        def put(mesh, material, px, py, pz):
            self.batch.add(mesh, material, E.chain(base, E.move(px, py, pz)))

        walls, top = self.mat(wall), self.mat(roof)
        put(E.box(4.4, 3.2, 3.4, 0.14), walls, 0, 1.6, 0)
        put(E.gable(5.0, 2.0, 4.0), top, 0, 3.12, 0)
        put(E.box(0.5, 1.2, 0.5, 0.06), top, 1.3, 4.6, -0.5)
        put(E.box(0.98, 1.7, 0.14, 0.05), self.mat("#8a5636"), -0.95, 0.85, 1.72)
        glass = self.mat("#ffd66b", 0.95) if lit else self.mat("#9fd8f5", 0.3, 0.5)
        frame = self.mat("#ffffff")
        for px, py in ((0.9, 1.5), (-1.0, 2.55), (0.9, 2.55)):
            put(E.box(1.04, 0.84, 0.1, 0.04), frame, px, py, 1.71)
            put(E.box(0.86, 0.66, 0.08, 0.02), glass, px, py, 1.76)
            put(E.box(0.07, 0.66, 0.05, 0.01), frame, px, py, 1.81)

    def tree(self, x, z, size=1.0, leaf="#4cbf5f"):
        self.can(self.mat("#8a5a36"), (x, 0, z), 0.3 * size, 0.24 * size, 1.9 * size)
        leaves = self.mat(leaf)
        for dx, dy, r in ((0, 2.55, 1.05), (-0.6, 2.1, 0.7), (0.62, 2.15, 0.72)):
            self.ball(leaves, (x + dx * size, dy * size, z), r * size)

    def pine(self, x, z, size=1.0, leaf="#2f8f55"):
        self.can(self.mat("#6f4a30"), (x, 0, z), 0.26 * size, 0.2 * size, 1.0 * size)
        leaves = self.mat(leaf)
        for y, r, h in ((0.8, 1.45, 1.7), (1.8, 1.12, 1.5), (2.75, 0.78, 1.3)):
            self.can(leaves, (x, y * size, z), r * size, 0.0, h * size, sides=12)

    def lamp_post(self, x, z, lit=False):
        iron = self.mat("#e6e8ee" if not lit else "#3a3648")
        self.can(iron, (x, 0, z), 0.1, 0.08, 4.4)
        self.box(iron, (x - 0.35 * (1 if x > 0 else -1), 4.42, z), (0.9, 0.12, 0.2), 0.05)
        head = x - 0.7 * (1 if x > 0 else -1)
        self.box(self.mat("#fff2c0", 0.95 if lit else 0.3), (head, 4.3, z), (0.4, 0.16, 0.26), 0.06)
        if lit:
            self.lamp((head, 3.9, z + 0.4), "#ffd98a", 8, 0.75)

    def string_lights(self, z, y, lit=False):
        wire = self.mat("#d9dbe4" if not lit else "#2b2740", cast=False)
        bulb = self.mat("#ffe9a0" if lit else "#ffffff", 0.95 if lit else 0.55, cast=False)
        xs = [-11 + i * 1.25 for i in range(19)]

        def at(x):
            return y - 0.75 * (1 - ((x % 7.5) / 3.75 - 1) ** 2)

        for a, b in zip(xs, xs[1:]):
            dx, dy = b - a, at(b) - at(a)
            self.box(wire, ((a + b) / 2, (at(a) + at(b)) / 2, z), (math.hypot(dx, dy), 0.04, 0.04), 0.01,
                     E.rot_z(math.atan2(dy, dx)), 1)
        for x in xs:
            self.ball(bulb, (x, at(x) - 0.28, z), (0.24, 0.29, 0.24))

    def wall(self, z, gate=True, height=5.4, half=40.0):
        """The town's landmark: a tall striped wall with a guarded gate."""
        colours = self.palette
        band = height / len(colours)
        spans = ((-half, -3.4), (3.4, half)) if gate else ((-half, half),)
        for x0, x1 in spans:
            for i, colour in enumerate(colours):
                self.box(self.mat(colour), ((x0 + x1) / 2, height - band * (i + 0.5), z), (x1 - x0, band, 0.9), 0.03,
                         None, 1)
            self.box(self.mat("#f4f4f8"), ((x0 + x1) / 2, height + 0.14, z), (x1 - x0, 0.28, 1.15), 0.08, None, 1)
        if not gate:
            return
        white = self.mat("#f4f4f8")
        for x in (-3.4, 3.4):
            self.box(white, (x, height / 2 + 0.3, z), (0.7, height + 0.6, 1.3), 0.12)
        self.box(white, (0, height + 0.45, z), (7.4, 1.0, 1.2), 0.2)
        self.box(self.mat(colours[0], 0.3), (0, height + 0.45, z + 0.64), (3.6, 0.5, 0.1), 0.05)
        red, pale = self.mat("#e8383f"), self.mat("#ffffff")
        for i in range(12):
            self.box(red if i % 2 else pale, (-2.9 + i * 0.52, 1.5, z + 0.7), (0.52, 0.22, 0.18), 0.02, None, 1)
        self.box(self.mat("#3db8ff"), (-3.9, 1.1, z + 1.1), (0.9, 2.2, 0.9), 0.14)
        self.box(self.mat("#fbfbfd"), (-3.9, 2.4, z + 1.1), (1.15, 0.4, 1.15), 0.14)

    def cloud(self, x, y, z, size=1.0):
        white = self.mat("#ffffff", 0.55, cast=False)
        for dx, dy, r in ((0, 0, 1.3), (-1.25, -0.25, 0.85), (1.3, -0.2, 0.95), (0.35, 0.45, 0.9)):
            self.ball(white, (x + dx * size, y + dy * size, z), (r * size, r * size * 0.62, r * size * 0.5))

    def frames(self, z, spots, wood="#8a5530"):
        frame = self.mat(wood)
        for i, (x, y, w, h) in enumerate(spots):
            self.box(frame, (x, y, z), (w, h, 0.14), 0.05)
            self.box(self.mat(self.palette[(i * 2 + 1) % len(self.palette)], 0.2), (x, y, z + 0.08),
                     (w - 0.3, h - 0.3, 0.04), 0.012)

    def finish(self, **kw) -> Set:
        return Set(self.batch, kw.pop("light"), kw.pop("sky"), self.lamps, **kw)


DAY = {"sun": (-0.5, 0.78, 0.55), "sun_col": (0.60, 0.57, 0.51), "sky_col": (0.55, 0.61, 0.74),
       "ground_col": (0.45, 0.43, 0.42), "shadow": 0.72, "shadow_radius": 17.0}
NIGHT = {"sun": (0.45, 0.7, 0.55), "sun_col": (0.22, 0.27, 0.45), "sky_col": (0.36, 0.40, 0.66),
         "ground_col": (0.22, 0.21, 0.32), "shadow": 0.7, "shadow_radius": 17.0}
INDOOR = {"sun": (0.35, 0.72, 0.62), "sun_col": (0.42, 0.37, 0.30), "sky_col": (0.66, 0.62, 0.58),
          "ground_col": (0.50, 0.42, 0.34), "shadow": 0.62, "shadow_radius": 14.0}
HOUSES = (("#fbf7ef", "#ea4b4b"), ("#ffe3a3", "#3fae6a"), ("#d8ecff", "#f29a2e"), ("#ffd9e4", "#7a5ad6"),
          ("#e2f7d8", "#2f8fd8"))


def street(M, seed, palette, night=False) -> Set:
    b = _Builder(M, seed, palette)
    b.ground(b.mat("#6d6c86" if night else "#9d9ea8"), -40, 40, -60, 40)
    walk = b.mat("#8f8dab" if night else "#ececf1")
    for side in (-1, 1):
        b.ground(walk, *sorted((side * 5.4, side * 40)), -60, 40, 0.02)
        b.box(walk, (side * 5.35, 0.06, -10), (0.3, 0.14, 100), 0.05, None, 1)
    dash = b.mat("#b7b4cc" if night else "#c9cad2", cast=False)
    for i in range(14):
        b.ground(dash, -0.07, 0.07, 9 - i * 2.4, 10 - i * 2.4, 0.015)
    b.wall(-24.0)
    for i, (x, z, turn) in enumerate(((-8.3, -5.5, 0.55), (8.4, -7.0, -0.55), (-7.6, -15.0, 0.4), (7.8, -16.5, -0.4),
                                      (-14, -11, 0.5), (14, -13, -0.5), (-9, 3.5, 0.9), (9.2, 2.0, -0.9))):
        wall, roof = HOUSES[(i + seed) % len(HOUSES)]
        b.house(x, z, "#6b6390" if night and i % 2 else wall, roof, turn, 1.0, lit=night)
    for x, z in ((-5.9, -9.5), (6.0, -11), (-6.4, -20), (6.2, -20.5), (-11.5, -2), (11.5, -3)):
        b.tree(x, z, b.rnd.uniform(0.85, 1.1), "#2e7d66" if night else "#4cbf5f")
    b.tree(5.9, -2.6, 0.62, "#ff9fc8")
    for x, z in ((-4.9, -6), (4.9, -13), (-4.9, -18)):
        b.lamp_post(x, z, night)
    b.string_lights(-4.0, 8.1, night)
    b.string_lights(-13.0, 8.7, night)
    if night:
        b.ball(b.mat("#fff6cf", 1.0, cast=False), (5.5, 15, -45), 2.0)
        return b.finish(light=NIGHT, sky=("#070b33", "#3b3a86", True), vignette=0.45,
                        specks=("#ffe9a0", 16, 0.09, 0.8))
    for x, y, z in ((-9, 13.5, -42), (10, 11.5, -46), (1, 16, -50)):
        b.cloud(x, y, z, 1.7)
    for x, r in ((-17, 9), (4, 7), (18, 10)):
        b.ball(b.mat("#86d68a", cast=False), (x, -3.5, -52), (r * 1.6, r * 0.9, r))
    return b.finish(light=DAY, sky=("#1b5fc4", "#a8d8fb", False), vignette=0.26)


def night_street(M, seed, palette) -> Set:
    return street(M, seed, palette, night=True)


def aerial(M, seed, palette) -> Set:
    b = _Builder(M, seed, palette)
    b.ground(b.mat("#9fe07c"), -70, 70, -70, -2.0)
    b.ground(b.mat("#f0eff4"), -70, 70, -2.0, 70)
    road = b.mat("#8e909c")
    b.ground(road, -2.4, 2.4, -70, 70, 0.02)
    for z in (-16, 13):
        b.ground(road, -70, 70, z - 1.7, z + 1.7, 0.015)
    b.wall(-2.0, True, 3.0, 60)
    spots = [(x, z) for x in (-24, -16, -8.5, 8.5, 16, 24) for z in (-30, -22, -9, 6, 19, 27)]
    for i, (x, z) in enumerate(spots):
        if b.rnd.random() < 0.3:
            continue
        wall, roof = HOUSES[(i + seed) % len(HOUSES)]
        b.house(x + b.rnd.uniform(-1.2, 1.2), z + b.rnd.uniform(-1.2, 1.2), wall, roof,
                b.rnd.choice((0, 1.57, -1.57, 3.14)), b.rnd.uniform(0.85, 1.1))
    for _ in range(46):
        x, z = b.rnd.uniform(-30, 30), b.rnd.uniform(-32, 30)
        if abs(x) > 4 and abs(z + 2) > 2.5:
            b.tree(x, z, b.rnd.uniform(0.55, 0.9), b.rnd.choice(("#4cbf5f", "#6fd06a", "#ff9fc8", "#3fa85a")))
    for x, z in ((-3.2, 4), (3.2, 9), (-3.2, -9), (3.2, -12), (-3.2, 18)):
        b.lamp_post(x, z)
    light = {**DAY, "shadow_radius": 38.0, "ao_radius": 0.9}
    return b.finish(light=light, sky=("#3f86d8", "#bfe4fb", False), vignette=0.22, specks=("#ffffff", 8, 0.2, 0.5))


def _room(M, seed, palette, wall, floor, side="", plank_seed=1):
    b = _Builder(M, seed, palette)
    picture = M.picture(("planks", floor), lambda: _planks(floor, plank_seed), cast=False, shine=0.1)
    b.batch.add(E.quad((-14, 0, -6), (14, 0, -6), (14, 0, 34), (-14, 0, 34)), picture)
    paint = b.mat(wall)
    b.box(paint, (0, 5.2, -6.3), (20, 10.4, 0.6), 0.02, None, 1)
    for s in (-1, 1):
        b.box(b.mat(side or wall), (s * 9.9, 5.2, 8), (0.6, 10.4, 30), 0.02, None, 1)
    trim = b.mat("#ffffff")
    b.box(trim, (0, 0.2, -5.95), (19.4, 0.4, 0.14), 0.04, None, 1)
    return b


def _table(b, x, z, w=2.6, top="#ffffff", leg="#9a6438", h=1.7):
    b.box(b.mat(top), (x, h, z), (w, 0.2, 1.5), 0.07)
    wood = b.mat(leg)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.box(wood, (x + sx * (w / 2 - 0.2), h / 2, z + sz * 0.55), (0.18, h, 0.18), 0.04)


def home(M, seed, palette) -> Set:
    b = _room(M, seed, palette, "#fbecc2", "#d99a58")
    b.frames(-5.95, ((-3.3, 6.0, 1.7, 1.4), (-0.6, 6.7, 1.3, 1.8), (1.9, 5.9, 1.8, 1.3)))
    b.box(b.mat("#c98a3f"), (-7.0, 1.3, -5.2), (3.6, 2.6, 1.4), 0.1)
    b.box(b.mat("#ffffff"), (-7.0, 2.7, -5.2), (3.8, 0.24, 1.6), 0.07)
    b.box(b.mat("#f4f6fa", 0.1, 0.4), (6.7, 2.2, -5.0), (2.2, 4.4, 1.7), 0.18)
    b.box(b.mat("#9aa0ad"), (5.95, 2.6, -4.1), (0.12, 1.3, 0.1), 0.04)
    _table(b, -5.6, -1.4)
    b.box(b.mat("#c2503f"), (8.4, 1.6, -1.0), (1.8, 3.2, 3.4), 0.3)
    b.can(b.mat("#c97a4a"), (3.9, 0, -5.0), 0.45, 0.6, 1.0)
    for dx, dy, r in ((0, 1.65, 0.7), (-0.4, 1.35, 0.45), (0.45, 1.4, 0.5)):
        b.ball(b.mat("#3fae5f"), (3.9 + dx, dy, -5.0), r)
    b.can(b.mat("#4a3a34", cast=False), (0, 9.0, -2), 0.04, 0.04, 3.0)
    b.can(b.mat("#ffb03a", 0.5, cast=False), (0, 8.4, -2), 1.0, 0.45, 0.7)
    b.ball(b.mat("#fff2b0", 1.0, cast=False), (0, 8.35, -2), 0.3)
    b.lamp((0, 7.6, -0.5), "#ffd58a", 13, 0.5)
    return b.finish(light=INDOOR, sky=("#1b5fc4", "#8cc6f5", False), vignette=0.42, specks=("#fff2c8", 10, 0.07, 0.6))


def shop(M, seed, palette) -> Set:
    b = _room(M, seed, palette, "#fbe6b5", "#cf8f50")
    wood = b.mat("#9a5f30")
    for y in (2.6, 4.1, 5.6):
        b.box(wood, (-3.6, y, -5.6), (6.2, 0.22, 0.95), 0.05)
        b.box(wood, (3.9, y, -5.6), (4.4, 0.22, 0.95), 0.05)
        for i in range(7):
            b.ball(b.mat("#e79a3c", 0.05, 0.2), (-6.2 + i * 0.87, y + 0.37, -5.5), (0.4, 0.28, 0.32))
        for i in range(5):
            colour = palette[(i + int(y)) % len(palette)]
            b.can(b.mat(colour, 0.35, 0.6), (2.2 + i * 0.85, y + 0.11, -5.55), 0.26, 0.26, 0.55)
            b.can(b.mat(colour, 0.35, 0.6), (2.2 + i * 0.85, y + 0.66, -5.55), 0.09, 0.09, 0.24)
    b.box(b.mat("#b9783f"), (-6.0, 0.95, -2.2), (4.2, 1.9, 1.5), 0.1)
    b.box(b.mat("#ffffff"), (-6.0, 2.0, -2.2), (4.4, 0.24, 1.7), 0.07)
    b.frames(-5.95, ((0.2, 6.9, 1.5, 1.3),))
    b.lamp((0, 7.4, 0), "#ffd58a", 13, 0.5)
    return b.finish(light=INDOOR, sky=("#1b5fc4", "#8cc6f5", False), vignette=0.42, specks=("#fff2c8", 10, 0.07, 0.6))


def bedroom(M, seed, palette) -> Set:
    b = _room(M, seed, palette, "#b7bcd6", "#a49ba6", plank_seed=4)
    wood = b.mat("#8a5a3c")
    b.box(wood, (-4.6, 0.55, -3.2), (3.4, 0.9, 5.0), 0.12)
    b.box(wood, (-4.6, 1.5, -5.6), (3.5, 2.9, 0.34), 0.14)
    b.box(b.mat("#f6f4fa"), (-4.6, 1.18, -3.2), (3.2, 0.5, 4.8), 0.2)
    b.box(b.mat("#d8344f"), (-4.6, 1.42, -2.35), (3.3, 0.36, 3.2), 0.16)
    b.box(b.mat("#ffffff"), (-4.6, 1.64, -4.75), (2.3, 0.44, 1.0), 0.2)
    b.box(wood, (4.5, 0.85, -4.9), (1.7, 1.7, 1.4), 0.1)
    b.can(b.mat("#5a4a6a"), (4.5, 1.7, -4.9), 0.3, 0.14, 0.9)
    b.can(b.mat("#ffe9ae", 0.92, cast=False), (4.5, 2.5, -4.9), 0.78, 0.45, 0.85)
    b.lamp((4.3, 3.0, -3.9), "#ffcf7a", 9, 0.85)
    b.frames(-5.95, ((0.4, 6.0, 1.7, 1.4), (3.0, 6.9, 1.2, 1.7)))
    sky, frame = b.mat("#101a52", 1.0), b.mat("#e8e6f2")
    b.box(frame, (-3.0, 6.0, -5.95), (2.9, 2.7, 0.16), 0.06)
    b.box(sky, (-3.0, 6.0, -5.84), (2.5, 2.3, 0.06), 0.02)
    b.ball(b.mat("#fff6cf", 1.0), (-2.5, 6.5, -5.78), (0.36, 0.36, 0.08))
    for x, y in ((-3.8, 6.6), (-3.4, 5.4), (-2.2, 5.3), (-3.0, 6.1)):
        b.ball(b.mat("#ffffff", 1.0), (x, y, -5.79), 0.05)
    b.box(frame, (-3.0, 6.0, -5.78), (0.1, 2.3, 0.05), 0.01)
    light = {"sun": (0.5, 0.65, 0.55), "sun_col": (0.20, 0.23, 0.36), "sky_col": (0.47, 0.49, 0.66),
             "ground_col": (0.32, 0.30, 0.40), "shadow": 0.6, "shadow_radius": 13.0}
    return b.finish(light=light, sky=("#0b1140", "#2b2f70", True), vignette=0.55, specks=("#cfd8ff", 8, 0.06, 0.6))


def school(M, seed, palette) -> Set:
    b = _room(M, seed, palette, "#dff0e0", "#d7a86a", plank_seed=6)

    def chalk():
        image = Image.new("RGB", (512, 256), "#1f6b4a")
        d = ImageDraw.Draw(image)
        rnd = random.Random(3)
        for y in (60, 110, 160, 205):
            x = 50
            while x < 330:
                w = rnd.randint(30, 80)
                d.line([(x, y), (x + w, y + rnd.randint(-3, 3))], fill="#e8f7ee", width=7)
                x += w + 22
        d.ellipse([370, 60, 470, 160], outline="#ffe27a", width=7)
        d.polygon([(420, 72), (455, 140), (385, 140)], outline="#ffffff")
        return image

    b.box(b.mat("#8a5a36"), (0, 5.4, -5.95), (9.4, 4.4, 0.16), 0.08)
    picture = M.picture("chalkboard", chalk, glow=0.1, cast=False)
    b.batch.add(E.quad((-4.4, 7.35, -5.84), (4.4, 7.35, -5.84), (4.4, 3.45, -5.84), (-4.4, 3.45, -5.84)), picture)
    for x in (-6.2, 6.2):
        for z in (-3.6, -0.4):
            _table(b, x, z, 2.4, "#e9b878", "#8f8f9d", 1.45)
    b.frames(-5.95, ((-7.4, 6.2, 1.6, 2.0), (7.4, 6.2, 1.6, 2.0)))
    return b.finish(light=INDOOR, sky=("#2b74d0", "#a8d8fb", False), vignette=0.36, specks=("#ffffff", 8, 0.06, 0.5))


def forest(M, seed, palette) -> Set:
    b = _Builder(M, seed, palette)
    b.ground(b.mat("#4f9a62"), -40, 40, -55, 40)
    b.ground(b.mat("#b9a070"), -2.6, 2.6, -55, 40, 0.02)
    for _ in range(62):
        x = b.rnd.choice((-1, 1)) * b.rnd.uniform(4.6, 17)
        z = b.rnd.uniform(-34, 3)
        b.pine(x, z, b.rnd.uniform(1.1, 2.1), b.rnd.choice(("#2f8f66", "#247a5c", "#3aa56b")))
    for _ in range(11):
        b.pine(b.rnd.uniform(-9, 9), b.rnd.uniform(-44, -30), b.rnd.uniform(1.6, 2.6), "#1f6a58")
    for x, z, s in ((-3.6, -3.5, 1.0), (3.9, -2.2, 0.75), (-4.4, 1.0, 0.55), (3.4, -7, 1.3), (-3.2, -10, 0.9)):
        b.can(b.mat("#f7ecd8"), (x, 0, z), 0.22 * s, 0.17 * s, 0.9 * s)
        b.ball(b.mat("#ef4b4b", 0.2, 0.3), (x, 1.0 * s, z), (0.66 * s, 0.44 * s, 0.66 * s))
        for dx, dz in ((0.25, 0.5), (-0.35, 0.3), (0.05, 0.62)):
            b.ball(b.mat("#ffffff", 0.3), (x + dx * s, 1.22 * s, z + dz * s), 0.09 * s)
    rock = b.mat("#8b8d9c")
    for _ in range(14):
        x = b.rnd.choice((-1, 1)) * b.rnd.uniform(2.9, 6)
        b.box(rock, (x, 0.2, b.rnd.uniform(-16, 3)), (b.rnd.uniform(0.5, 1.3), b.rnd.uniform(0.35, 0.8), 0.8), 0.3,
              E.rot_y(b.rnd.uniform(0, 3)))
    light = {"sun": (-0.4, 0.75, 0.5), "sun_col": (0.45, 0.47, 0.42), "sky_col": (0.46, 0.60, 0.66),
             "ground_col": (0.30, 0.34, 0.36), "shadow": 0.7, "shadow_radius": 17.0, "fog": ("#4f8f98", 30, 75)}
    return b.finish(light=light, sky=("#123a5e", "#5aa6a0", False), vignette=0.46, specks=("#d8ff8a", 22, 0.09, 0.9))


def cave(M, seed, palette) -> Set:
    b = _Builder(M, seed, palette)
    b.ground(b.mat("#5b4660"), -30, 30, -30, 40)
    rocks = [b.mat(c) for c in ("#4c3a58", "#3e2f4c", "#5d4668")]
    for _ in range(95):
        where = b.rnd.random()
        if where < 0.5:
            x, y, z = b.rnd.uniform(-12, 12), b.rnd.uniform(0, 12), b.rnd.uniform(-12, -8)
        else:
            x, y, z = b.rnd.choice((-1, 1)) * b.rnd.uniform(6.4, 9.5), b.rnd.uniform(0, 11), b.rnd.uniform(-10, 4)
        s = b.rnd.uniform(1.6, 3.6)
        b.box(b.rnd.choice(rocks), (x, y, z), (s, s * b.rnd.uniform(0.6, 1.1), s * 0.8), s * 0.3,
              E.chain(E.rot_z(b.rnd.uniform(-0.6, 0.6)), E.rot_y(b.rnd.uniform(0, 1.5))))
    for _ in range(16):
        x = b.rnd.uniform(-9, 9)
        b.can(b.rnd.choice(rocks), (x, 10.5, b.rnd.uniform(-9, -3)), 0.0, b.rnd.uniform(0.4, 0.9),
              b.rnd.uniform(1.2, 3.0), sides=9)
    for i, (x, z, s) in enumerate(((-5.2, -5.5, 1.2), (4.9, -6.3, 1.5), (-6.0, -0.5, 0.8), (6.1, -1.6, 0.9),
                                   (0.8, -7.6, 0.9))):
        colour = ("#4fe3ff", "#c46bff", "#ff6bc0")[(i + seed) % 3]
        glow = b.mat(colour, 0.7, 0.6)
        for dx, lean, h in ((0, 0, 2.2), (-0.5, 0.45, 1.3), (0.5, -0.4, 1.5)):
            base = E.chain(E.move(x + dx * s, 0, z), E.rot_z(lean))
            b.batch.add(E.cylinder(0.28 * s, 0.3 * s, h * s * 0.72, 6), glow, base)
            b.batch.add(E.cylinder(0.3 * s, 0.0, h * s * 0.34, 6), glow, E.chain(base, E.move(0, h * s * 0.72, 0)))
        b.lamp((x, 1.8 * s, z + 1.0), colour, 7.5, 0.75)
    light = {"sun": (0.2, 0.8, 0.6), "sun_col": (0.30, 0.27, 0.36), "sky_col": (0.46, 0.40, 0.62),
             "ground_col": (0.28, 0.22, 0.34), "shadow": 0.6, "shadow_radius": 14.0}
    return b.finish(light=light, sky=("#08040f", "#22123a", False), vignette=0.55, specks=("#9fe8ff", 18, 0.08, 0.85))


def castle(M, seed, palette) -> Set:
    b = _Builder(M, seed, palette)
    flags = M.picture("flagstones", lambda: _stones("#a8a5b8", 9), cast=False, shine=0.08)
    b.batch.add(E.quad((-14, 0, -8), (14, 0, -8), (14, 0, 34), (-14, 0, 34)), flags)
    wall = M.picture("castle-wall", lambda: _stones("#8d8aa6", 12), cast=False)
    b.batch.add(E.quad((-13, 13, -8), (13, 13, -8), (13, 0, -8), (-13, 0, -8)), wall)
    red, gold = b.mat("#b3243c"), b.mat("#f0c040", 0.2, 0.5)
    b.ground(red, -2.3, 2.3, -6.5, 34, 0.025)
    for x in (-2.35, 2.35):
        b.ground(gold, x - 0.09, x + 0.09, -6.5, 34, 0.035)
    stone = b.mat("#b9b6cc")
    for x in (-6.6, 6.6):
        for z in (-6.8, -1.4):
            b.can(stone, (x, 0, z), 0.7, 0.62, 10.5, sides=20)
            b.box(stone, (x, 0.3, z), (1.8, 0.6, 1.8), 0.12)
    for i, x in enumerate((-4.2, 4.2)):
        cloth = b.mat(palette[i * 2 % len(palette)])
        b.box(cloth, (x, 6.6, -7.8), (1.8, 4.2, 0.12), 0.04)
        b.batch.add(E.triangle((x - 0.9, 4.5, -7.74), (x + 0.9, 4.5, -7.74), (x, 3.5, -7.74)), cloth)
        b.ball(gold, (x, 6.8, -7.68), (0.45, 0.45, 0.1))
        b.box(gold, (x, 8.75, -7.75), (2.2, 0.18, 0.18), 0.07)
    b.box(gold, (0, 2.6, -7.0), (2.6, 4.4, 0.5), 0.4)
    b.box(red, (0, 2.8, -6.7), (1.8, 3.4, 0.2), 0.3)
    b.box(gold, (0, 1.1, -6.2), (2.6, 0.6, 1.5), 0.2)
    b.box(red, (0, 1.45, -6.1), (2.0, 0.24, 1.2), 0.1)
    for x in (-5.4, 5.4):
        b.can(b.mat("#3a2c34"), (x, 4.2, -5.6), 0.1, 0.24, 0.9)
        b.ball(b.mat("#ffb02e", 1.0, cast=False), (x, 5.4, -5.6), (0.28, 0.46, 0.28))
        b.lamp((x * 0.92, 5.4, -4.6), "#ff9d3c", 9, 0.75)
    light = {"sun": (0.3, 0.75, 0.6), "sun_col": (0.34, 0.31, 0.34), "sky_col": (0.52, 0.48, 0.62),
             "ground_col": (0.36, 0.30, 0.36), "shadow": 0.6, "shadow_radius": 14.0}
    return b.finish(light=light, sky=("#120d2c", "#3a2a66", True), vignette=0.48, specks=("#ffcf7a", 14, 0.07, 0.8))


def planet(M, seed, palette) -> Set:
    """The whole world at once, floating in space. Built around the origin so it can spin."""
    b = _Builder(M, seed, palette)
    radius = 6.0
    ball = E.sphere(40, 56)
    height = ball[..., 1].mean(axis=1)
    bands = [b.mat(colour, 0.06) for colour in reversed(palette)]
    top = height > 0.02
    index = np.clip((height * len(bands) / 1.001).astype(int), 0, len(bands) - 1)
    for i, material in enumerate(bands):
        chosen = ball[top & (index == i)]
        if len(chosen):
            b.batch.add(chosen, material, E.scale(radius))
    centre = ball[..., :3].mean(axis=1)
    land = (np.sin(centre[:, 0] * 5.1 + seed) + np.sin(centre[:, 1] * 6.3) + np.sin(centre[:, 2] * 4.4 + 2)) > 0.55
    b.batch.add(ball[~top & land], b.mat("#46b85a", 0.04), E.scale(radius))
    b.batch.add(ball[~top & ~land], b.mat("#2179d6", 0.08, 0.3), E.scale(radius))
    for i, colour in enumerate(palette[:5]):
        b.add(E.torus(radius + 0.08, 0.075, 96, 8), b.mat(colour, 0.35), (0, 0.32 - i * 0.14, 0), E.rot_x(math.pi / 2))
    for i in range(150):
        y = b.rnd.uniform(-0.92, 0.95)
        if abs(y) < 0.09:
            continue
        a, r = b.rnd.uniform(0, TAU), math.sqrt(1 - y * y)
        normal = np.array((r * math.cos(a), y, r * math.sin(a)))
        base = E.chain(E.move(*(normal * radius)), E.align_y(normal))
        if i % 3:
            wall = b.mat(b.rnd.choice(("#ffffff", "#ffe7b0", "#ffd6e4", "#d9efff")), 0.1)
            roof = b.mat(b.rnd.choice(("#e8404a", "#f59331", "#c33a9a", "#3f6fd8")), 0.1)
            b.batch.add(E.box(0.4, 0.34, 0.34, 0.04, 1), wall, E.chain(base, E.move(0, 0.17, 0)))
            b.batch.add(E.gable(0.48, 0.24, 0.44), roof, E.chain(base, E.move(0, 0.33, 0)))
        else:
            b.batch.add(E.sphere(7, 9), b.mat("#35b866", 0.1), E.chain(base, E.move(0, 0.26, 0), E.scale(0.19)))
    light = {"sun": (-0.55, 0.55, 0.62), "sun_col": (0.62, 0.58, 0.52), "sky_col": (0.50, 0.55, 0.74),
             "ground_col": (0.34, 0.33, 0.46), "shadow": 0.55, "shadow_radius": 8.0, "shadow_center": (0, 0, 0),
             "ao_radius": 0.5}
    return b.finish(light=light, sky=("#020a36", "#062a78", True), vignette=0.4, specks=("#ffffff", 0, 0.0, 0.0))


SETS = {"planet": planet, "aerial": aerial, "street": street, "night_street": night_street, "home": home,
        "bedroom": bedroom, "school": school, "shop": shop, "forest": forest, "cave": cave, "castle": castle}
