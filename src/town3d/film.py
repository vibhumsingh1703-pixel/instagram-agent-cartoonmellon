"""The director: turns each scripted scene into camera moves, blocking, effects and captions."""
from __future__ import annotations

import math
import os
import random
import re
import subprocess
import tempfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image

from . import cast, engine as E, props, text, world

WIDTH, HEIGHT, FPS = 1080, 1920, 30
ASPECT = WIDTH / HEIGHT
FOV = 32.0
HALF = math.tan(math.radians(FOV) / 2)
TAU = 2 * math.pi

# shot: (height of the view at the subject, height of the point looked at, camera pitch, camera yaw)
SHOTS = {"wide": (16.0, 3.2, 0.21, 0.0), "medium": (11.0, 3.0, 0.14, 0.0), "close": (7.2, 3.9, 0.07, 0.0),
         "face": (4.6, 4.45, 0.02, 0.0), "low": (12.0, 3.5, -0.13, 0.12), "high": (13.0, 2.2, 0.62, 0.0),
         "side": (11.0, 3.0, 0.14, 0.55), "prop": (5.0, 2.0, 0.22, 0.0)}
FX = ("none", "sparkles", "glow", "smoke", "confetti", "rain", "flash", "shake", "embers", "dark")
MUSIC = ("bright", "wonder", "mystery", "tense")
SFX = ("none", "whoosh", "pop", "ding", "boom", "knock", "roar", "magic", "sparkle", "sword", "riser", "crack",
       "heartbeat", "gasp")

COLOURS = {"red": "#ff4040", "green": "#3fd062", "blue": "#3a8bff", "yellow": "#ffd23f", "orange": "#ff8c2e",
           "purple": "#9b5cff", "pink": "#ff6fb5", "white": "#ffffff", "black": "#241c30", "gold": "#f7c933",
           "silver": "#cfd6e4", "cyan": "#4fe3ff", "brown": "#8a5a36", "grey": "#9a9ca8", "gray": "#9a9ca8"}
ITEM_WORDS = {"medicine": "pill", "capsule": "pill", "tablet": "pill", "vial": "potion", "blade": "sword",
              "staff": "wand", "stick": "wand", "throne": "crown", "ball": "orb", "globe": "orb", "gem": "crystal",
              "diamond": "crystal", "gate": "portal", "vortex": "portal", "treasure": "chest", "envelope": "letter",
              "note": "letter", "scroll": "letter", "diary": "book", "present": "gift", "parcel": "gift",
              "board": "sign", "wanted": "poster", "watch": "clock", "timer": "clock", "screen": "phone",
              "gold": "coins", "money": "coins", "pit": "hole", "tunnel": "hole", "cat": "pet", "dog": "pet",
              "creature": "monster", "beast": "monster", "demon": "monster", "spirit": "ghost", "lamp": "lantern",
              "jar": "bottle", "candles": "cake", "taxi": "car", "truck": "car"}
WHO_WORDS = {"mr. hale": "hale", "mr hale": "hale", "mayor": "hale", "teacher": "hale", "grandpa": "otis",
             "grandpa otis": "otis", "grandfather": "otis", "mom": "mum", "mother": "mum", "father": "dad",
             "sister": "nia", "friend": "ruby", "hero": "milo", "narrator": "milo", "the stranger": "stranger",
             "girl": "zara", "boy": "theo"}


def colour_of(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", value):
        return value
    return COLOURS.get(value)


def _who(value) -> str | None:
    key = str(value or "").strip().lower()
    if key in cast.CAST:
        return key
    return WHO_WORDS.get(key)


def _item(value) -> str | None:
    key = re.sub(r"[^a-z ]", " ", str(value or "").lower()).strip()
    if key in props.ITEMS:
        return key
    words = key.split()
    for word in reversed(words):
        for candidate in (word, word.rstrip("s"), ITEM_WORDS.get(word), ITEM_WORDS.get(word.rstrip("s"))):
            if candidate in props.ITEMS:
                return candidate
    return None


def normalize(scene: dict) -> dict:
    """Make any scene the writer returns safe to draw: unknown choices fall back to sensible ones."""
    out = {"line": str(scene.get("line", "")).strip(), "hook": bool(scene.get("hook"))}
    out["set"] = scene.get("set") if scene.get("set") in world.SETS else "street"
    out["shot"] = scene.get("shot") if scene.get("shot") in SHOTS else "medium"
    people, seen = [], set()
    for entry in scene.get("people") or []:
        entry = entry if isinstance(entry, dict) else {"who": entry}
        who = _who(entry.get("who"))
        if who is None or who in seen:
            continue
        seen.add(who)
        people.append({"who": who, "do": entry.get("do") if entry.get("do") in cast.ACTIONS else "idle",
                       "face": entry.get("face") if entry.get("face") in cast.FACES else "smile"})
    if "milo" not in seen and len(people) < 3 and re.search(r"\b(I|my|me)\b", out["line"]):
        doing = "hold" if re.search(r"(?i)\b(sword|pill|potion|wand|key|book)\b", out["line"]) else "idle"
        people.insert(0, {"who": "milo", "do": doing, "face": "smile"})
    out["people"] = [] if out["set"] == "planet" else people[:3]
    things = []
    for entry in scene.get("props") or []:
        entry = entry if isinstance(entry, dict) else {"item": entry}
        item = _item(entry.get("item"))
        if item is None:
            continue
        things.append({"item": item, "color": colour_of(entry.get("color")), "text": str(entry.get("text") or "")[:40],
                       "mood": entry.get("mood") if entry.get("mood") in ("happy", "angry", "sleepy") else "happy",
                       "open": bool(entry.get("open")),
                       "size": entry.get("size") if entry.get("size") in ("small", "large") else "medium"})
    out["props"] = things[:3]
    for key in ("pill", "pill2"):
        value = re.sub(r"\s+", " ", str(scene.get(key) or "")).strip()
        out[key] = value[:22] if value.lower() not in ("", "none", "null") else ""
    out["pill_color"] = scene.get("pill_color") if scene.get("pill_color") in text.PILLS else "purple"
    bubble = re.sub(r"\s+", " ", str(scene.get("bubble") or "")).strip()
    out["bubble"] = bubble[:64] if bubble.lower() not in ("", "none", "null") else ""
    out["fx"] = scene.get("fx") if scene.get("fx") in FX else "none"
    out["fx_color"] = colour_of(scene.get("fx_color"))
    out["music"] = scene.get("music") if scene.get("music") in MUSIC else "wonder"
    out["sfx"] = scene.get("sfx") if scene.get("sfx") in SFX else "none"
    return out


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


@lru_cache(maxsize=8)
def _vignette(strength: float, tint: tuple) -> np.ndarray:
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    r = np.sqrt(((x - WIDTH / 2) / (WIDTH * 0.72)) ** 2 + ((y - HEIGHT * 0.52) / (HEIGHT * 0.62)) ** 2)
    k = np.clip((r - 0.42) / 0.75, 0, 1)
    fade = 1 - strength * k * k * (3 - 2 * k)
    return (fade[..., None] * np.array(tint, np.float32) * 256).astype(np.uint16)


def _paste(frame: Image.Image, image: Image.Image, x: float, y: float, scale: float = 1.0, alpha: float = 1.0):
    """Stamp an overlay centred on (x, y)."""
    if scale <= 0.02 or alpha <= 0.02:
        return
    if abs(scale - 1) > 0.005:
        image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))), Image.BILINEAR)
    if alpha < 0.995:
        image = image.copy()
        image.putalpha(image.getchannel("A").point(lambda a: int(a * alpha)))
    frame.paste(image, (int(x - image.width / 2), int(y - image.height / 2)), image)


def _pop(age: float, length: float = 0.2) -> float:
    """Overshooting scale for things that appear."""
    if age >= length:
        return 1.0
    k = max(0.0, age / length)
    return 0.55 + 0.45 * k + 0.2 * math.sin(k * math.pi)


class Scene:
    """One cut of the film."""

    def __init__(self, M: E.Materials, story: dict, index: int, duration: float, words: list) -> None:
        self.M, self.index, self.duration, self.words = M, index, duration, words
        scenes = story["scenes"]
        self.spec = scenes[index]
        self.first, self.last = index == 0, index == len(scenes) - 1
        self.part = int(story.get("part", 1))
        seed = zlib.crc32(str(story.get("title", "")).encode("utf-8"))
        palette = [c for c in (colour_of(v) for v in story.get("palette") or []) if c]
        self.palette = tuple(palette[:6]) if len(palette) >= 4 else world.PALETTES[seed % len(world.PALETTES)]
        self.rnd = random.Random(seed + index * 977)
        self.set = world.SETS[self.spec["set"]](M, seed % 991, self.palette)
        top, low, stars = self.set.sky
        self.sky = world.sky_picture(WIDTH, HEIGHT, top, low, stars)
        self.pills = [p for p in (self.spec["pill"], self.spec["pill2"]) if p]
        if self.last and self.part == 1:
            self.pills = ["PART 2?"]
            self.spec = {**self.spec, "pill_color": "yellow"}
        elif self.first and self.part > 1 and not self.pills:
            self.pills = [f"PART {self.part}"]
        self._block()

    # -- blocking ---------------------------------------------------------

    def _block(self) -> None:
        """Decide where everyone and everything stands."""
        spec, people = self.spec, self.spec["people"]
        things = [dict(p) for p in spec["props"]]
        holder = next((p for p in people if p["do"] in ("hold", "drink", "reach", "fight", "float")), None)
        held = next((t for t in things if holder and t["item"] in props.HANDHELD), None)
        creature = next((t for t in things if t["item"] in props.CREATURES), None)
        large = next((t for t in things if t is not held and t["item"] in ("door", "portal", "mirror", "car")), None)
        feature = next((t for t in things if t["item"] == "sign" or t["item"] == "poster"), None)
        small = [t for t in things if t not in (held, creature, large, feature)]
        close_up = spec["shot"] == "prop" and things

        self.wide_needed = creature is not None
        n = len(people)
        if creature or large or (feature and n == 1):
            spots = {1: [(-1.9, 1.4)], 2: [(-2.1, 1.4), (2.1, 1.4)], 3: [(-2.6, 1.4), (2.6, 1.4), (0.0, 2.6)]}
        else:
            spots = {1: [(0.0, 0.0)], 2: [(-1.8, 0.0), (1.8, 0.0)], 3: [(0.0, 0.7), (-3.0, -1.4), (3.0, -1.4)]}
        if close_up:
            spots = {1: [(-1.2, -1.6)], 2: [(-2.1, -1.6), (2.1, -1.6)], 3: [(-2.9, -1.6), (2.9, -1.6), (0.0, -2.8)]}
        self.people = []
        for i, person in enumerate(people):
            x, z = spots[n][i]
            yaw = -0.09 * x if not (creature or large) else -0.06 * x
            entry = {**person, "x": x, "z": z, "yaw": yaw, "y": 0.0, "holding": None,
                     "size": cast.CAST[person["who"]].get("size", 1.0)}
            if person["do"] == "sleep" and spec["set"] == "bedroom":
                entry.update(x=-4.6, z=-1.6, y=2.0)
            if person["do"] in ("walk", "run"):
                entry["travel"] = 2.2 if person["do"] == "walk" else 4.5
            if held is not None and person is holder:
                entry["holding"] = held
            self.people.append(entry)

        self.things = []

        def place(thing, x, y, z, size, table=False):
            size *= {"small": 0.7, "large": 1.35}.get(thing["size"], 1.0)
            self.things.append({**thing, "x": x, "y": y, "z": z, "scale": size, "table": table})

        if creature:
            item = creature["item"]
            size = {"monster": 1.25, "shadow": 1.05, "dragon": 1.1, "ghost": 1.0}[item]
            if n:
                place(creature, 0.0 if n != 1 else 1.3, 0.0, -2.6, size)
            else:
                place(creature, 0.0, 0.0, -0.4, size)
        if large:
            behind = -3.2 if large["item"] != "car" else -2.6
            x = (1.0 if n == 1 else 0.0) + (-3.2 if large["item"] == "car" and n == 0 else 0.0) * 0.3
            place(large, x, 0.0, behind, 1.0)
        if feature:
            if n or creature or large:
                place(feature, 1.9 if n < 2 else 0.0, 0.0, 0.2 if n < 2 else -1.6, 0.9)
            else:
                place(feature, 0.0, 0.3, 0.0, 1.25)
        floating = ("pill", "potion", "sword", "wand", "orb", "crystal", "key", "ring", "book", "letter", "crown",
                    "phone", "bottle", "lantern")
        tabled = ("cake", "pancakes", "egg", "gift", "orb", "bottle", "lantern", "crown", "coins", "book")
        busy = bool(n or creature or large or feature)
        for i, thing in enumerate(small[:3]):
            item = thing["item"]
            width, height = props.SIZES[item]
            size = min(1.0, 2.0 / max(width, height * 0.7))
            if close_up:
                size = max(size, 0.85)
                x, z = (0.0 + i * 2.3 * (-1) ** i), 1.7 - 0.4 * i
            elif not busy:
                x, z, size = (i * 2.4 * (-1) ** (i + 1), 0.4, max(size, 0.95))
            elif n == 1 and not creature and not large:
                x, z = (1.9 if i != 1 else -1.9), 1.2
            elif n == 0:
                x, z = (i * 2.6 * (-1) ** (i + 1), 1.6)
            else:
                x, z = (0.0 if i == 0 else 2.4 * (-1) ** i), 2.0
            if item in tabled and spec["set"] != "aerial":
                place(thing, x, 1.75, z, size, table=True)
            elif item in floating:
                lift = 1.9 if close_up or not busy else (2.6 if n else 1.8)
                place(thing, x, lift, z, size)
            else:
                place(thing, x, 0.0, z, size)
        if spec["set"] == "aerial":
            for thing in self.things:
                thing.update(x=thing["x"] * 3 + 6.0, z=thing["z"] * 2 + 9.0, scale=thing["scale"] * 2.2)
        self.creature = creature
        self.subject = self.things[0] if self.things else None

    # -- camera -----------------------------------------------------------

    def camera(self, t: float) -> E.Camera:
        spec, p = self.spec, t / max(self.duration, 0.1)
        name = spec["set"]
        punch = 1 + (0.16 if self.first else 0.1) * (1 - ease(t / 0.28)) if (spec["hook"] or self.first) else 1.0
        push = self.index % 3 != 2
        zoom = (1.06 - 0.11 * ease(p) * 0.9 - 0.02 * p) if push else (0.93 + 0.09 * ease(p))
        shake = 0.0
        if spec["fx"] == "shake":
            shake = 0.16 * max(0.0, 1 - t / 0.9) + 0.025
        if name == "planet":
            d = 41.0 * zoom * punch
            return E.Camera((0, d * 0.17, d * 0.985), (0, -0.1, 0), FOV)
        if name == "aerial":
            d = 66.0 * zoom * punch
            yaw, pitch = 0.62 - 0.05 * p, 0.68
            target = np.array((0.0, 0.0, 4.0 - 7.0 * ease(p)))
            eye = target + d * np.array((math.sin(yaw) * math.cos(pitch), math.sin(pitch),
                                         math.cos(yaw) * math.cos(pitch)))
            return E.Camera(eye, target, FOV)

        shot = spec["shot"]
        if self.wide_needed and shot in ("face", "close"):
            shot = "medium"
        view, height, pitch, yaw = SHOTS[shot]
        x, z = 0.0, 0.0
        lead = self.people[0] if self.people else None
        if shot in ("face", "close") and lead:
            x, z = lead["x"], lead["z"]
            height *= lead["size"]
            height += lead["y"] - (0.55 * lead["size"] if lead["do"] == "sit" else 0)
            if lead["do"] == "float":
                height += 1.7
            if lead.get("holding") and shot == "close":
                height -= 0.6
        elif shot == "prop" and self.subject:
            thing = self.subject
            width, tall = props.SIZES[thing["item"]]
            width, tall = width * thing["scale"], tall * thing["scale"]
            x, z, height = thing["x"], thing["z"], thing["y"] + tall * 0.5
            view = max(tall * 2.0, width / ASPECT * 1.15, 4.0)
        elif shot in ("face", "close") and self.subject:
            thing = self.subject
            x, z, height = thing["x"], thing["z"], thing["y"] + props.SIZES[thing["item"]][1] * thing["scale"] * 0.55
        if shot not in ("face", "close", "prop"):
            half = max([abs(q["x"]) + 1.6 * q["size"] for q in self.people] or [0.0])
            top = 5.4
            for thing in self.things:
                width, tall = (v * thing["scale"] for v in props.SIZES[thing["item"]])
                half = max(half, abs(thing["x"]) + width / 2 * 0.85)
                top = max(top, thing["y"] + tall)
            view = max(view, min(half * 2 / ASPECT * 0.93, 19.0), top * 1.75)
            height += max(0.0, top - 5.4) * 0.45
            if any(q["do"] in ("float", "jump") for q in self.people):
                view, height = max(view, 13.5), height + 1.0
        distance = view / 2 / HALF * zoom * punch
        yaw += 0.05 * (p - 0.5) * (1 if self.index % 2 else -1)
        target = np.array((x, height, z))
        if shake:
            target += (shake * math.sin(t * 47), shake * math.cos(t * 61), 0)
        eye = target + distance * np.array((math.sin(yaw) * math.cos(pitch), math.sin(pitch),
                                            math.cos(yaw) * math.cos(pitch)))
        eye[1] = max(eye[1], 0.8)
        return E.Camera(eye, target, FOV)

    # -- one frame --------------------------------------------------------

    def _effects(self, t: float) -> tuple[list, list]:
        fx, colour = self.spec["fx"], self.spec["fx_color"]
        sprites, lamps = [], []
        rnd = random.Random(self.index * 131 + 7)
        source = self.subject
        sx, sy, sz = (source["x"], source["y"] + 1.0, source["z"]) if source else (0.0, 2.0, 1.0)
        if fx == "smoke":
            colours = [colour] if colour else ["#ff5d5d", "#47b5ff", "#63d471", "#ffd93d", "#b37bff"]
            for i in range(46):
                born = i * 0.045
                age = t - born
                if age < 0:
                    continue
                c = colours[i % len(colours)]
                dx = math.sin(i * 2.4) * min(age, 2.5) * 0.75
                y = sy + min(age * 2.1, 6.5) + math.sin(i) * 0.4
                sprites.append((sx + dx, y, sz + math.cos(i * 1.7) * 0.5, 0.35 + min(age, 1.6) * 0.65, *E.rgb(c),
                                0.8 * max(0.15, 1 - age / 4.5), 0.0, 0.0))
            lamps.append((sx, sy + 2, sz + 1.5, *(v / 255 * 0.6 for v in E.rgb(colours[0])), 8.0))
        elif fx in ("sparkles", "embers"):
            warm = colour or ("#ff8a2a" if fx == "embers" else "#fff2a8")
            for _ in range(46):
                x, z, phase, speed = rnd.uniform(-4.5, 4.5), rnd.uniform(-2.5, 3), rnd.random(), rnd.uniform(0.15, 0.4)
                k = (phase + t * speed) % 1
                sprites.append((x + 0.3 * math.sin(t * 2 + phase * 9), k * 7.5, z, rnd.uniform(0.07, 0.15),
                                *E.rgb(warm), math.sin(k * math.pi), 1.0, 0.0))
        elif fx == "confetti":
            colours = ("#ff5d5d", "#47b5ff", "#63d471", "#ffd93d", "#b37bff", "#ff8ad8")
            for i in range(110):
                x, z, phase, speed = rnd.uniform(-5, 5), rnd.uniform(-2.5, 3.5), rnd.random(), rnd.uniform(0.16, 0.32)
                k = (phase + t * speed) % 1
                sprites.append((x + 0.35 * math.sin(t * 3 + i), 9.5 * (1 - k), z, 0.09, *E.rgb(colours[i % 6]), 1.0,
                                0.0, 1.0))
        elif fx == "rain":
            for _ in range(170):
                x, z, phase = rnd.uniform(-7, 7), rnd.uniform(-4, 5), rnd.random()
                y = 11 * (1 - (phase + t * 1.3) % 1)
                for j in range(3):
                    sprites.append((x, y + j * 0.11, z, 0.035, 190.0, 215.0, 255.0, 0.55 - j * 0.12, 0.0, 1.0))
        elif fx == "glow":
            c = colour or "#ffd84d"
            sprites.append((sx, sy + 0.6, sz - 0.8, 3.2 + 0.25 * math.sin(t * 4), *E.rgb(c), 0.34, 1.0, 0.0))
            lamps.append((sx, sy + 1.0, sz + 1.6, *(v / 255 * 0.3 for v in E.rgb(c)), 8.0))
        return lamps, sprites

    def draw(self, t: float) -> np.ndarray:
        M, spec, home = self.M, self.spec, self.set
        batch = E.Batch()
        lamps, sprites = list(home.lamps), []
        if spec["set"] == "planet":
            spin = E.rot_y(t * 0.28 + 0.4)
            batch.extend(home.static, spin)
        else:
            batch.extend(home.static)

        for person in self.people:
            x, z = person["x"], person["z"]
            if "travel" in person:
                z += person["travel"] * (t / max(self.duration, 0.1) - 0.8)
            matrix = E.chain(E.move(x, person["y"], z), E.rot_y(person["yaw"]))
            if person["do"] == "sleep":
                matrix = E.chain(E.move(x, person["y"], z + 0.4), E.rot_x(-math.pi / 2))
            holding = None
            if person["holding"]:
                thing = person["holding"]

                def holding(b, at, thing=thing):
                    item = thing["item"]
                    width, tall = props.SIZES[item]
                    size = min(1.0, 1.7 / max(width, tall * 0.55))
                    if item == "sword":
                        at = E.chain(at, E.move(0.1, -0.5, 0), E.scale(0.95))
                    else:
                        at = E.chain(at, E.move(0, -0.85, 0.2), E.scale(size * 0.82))
                    light, dots = props.build(b, M, item, at, t, thing["color"],
                                              {**thing, "held": True})
                    lamps.extend(light)
                    sprites.extend(dots)

            cast.character(batch, M, person["who"], matrix, person["do"], person["face"], t, holding)
            if person["do"] == "sit":  # something to sit on
                batch.add(E.box(1.9, 1.1, 1.1, 0.2), M.add("#8a5a3c"), E.move(x, person["y"] + 0.55, z - 0.35))

        for thing in self.things:
            y = thing["y"]
            if thing["table"]:
                top = y - 0.12
                batch.add(E.cylinder(1.05, 1.05, 0.16, 24), M.add("#f7f4fb", shine=0.1),
                          E.move(thing["x"], top, thing["z"]))
                batch.add(E.cylinder(0.16, 0.14, round(top, 2), 10), M.add("#9a6438"), E.move(thing["x"], 0, thing["z"]))
                y += 0.05
            matrix = E.chain(E.move(thing["x"], y, thing["z"]), E.scale(thing["scale"]))
            light, dots = props.build(batch, M, thing["item"], matrix, t, thing["color"], thing)
            lamps.extend(light)
            sprites.extend(dots)

        more_lamps, more = self._effects(t)
        lamps.extend(more_lamps)
        sprites.extend(more)
        colour, count, size, opacity = home.specks
        rnd = random.Random(self.index + 5)
        spread = 30.0 if spec["set"] == "aerial" else 6.0
        for _ in range(count):
            x, y, z, phase = rnd.uniform(-spread, spread), rnd.uniform(0.3, 8), rnd.uniform(-4, 5), rnd.random() * TAU
            sprites.append((x + 0.35 * math.sin(t * 0.6 + phase), y + 0.3 * math.sin(t * 0.9 + phase), z, size,
                            *E.rgb(colour), opacity * (0.6 + 0.4 * math.sin(t * 1.8 + phase)), 1.0, 0.0))

        light = dict(home.light)
        if spec["fx"] == "dark":
            k = 1 - 0.62 * ease((t - 0.25) / 0.4)
            for key in ("sun_col", "sky_col", "ground_col"):
                light[key] = tuple(v * k for v in light[key])
        camera = self.camera(t)
        picture = E.render(batch, M, camera, self.sky, light, lamps[:14], sprites)

        fade = _vignette(home.vignette, home.tint)
        picture = np.minimum((picture.astype(np.uint16) * fade) >> 8, 255).astype(np.uint8)
        if spec["fx"] == "flash" and t < 0.35:
            picture = (picture + (255 - picture) * (1 - t / 0.35)).astype(np.uint8)
        frame = Image.fromarray(picture)
        self._overlay(frame, camera, t)
        return np.asarray(frame)

    def _overlay(self, frame: Image.Image, camera: E.Camera, t: float) -> None:
        spec = self.spec
        if spec["set"] == "planet" and len(self.pills) == 2:
            _paste(frame, text.pill(self.pills[0], spec["pill_color"]), WIDTH / 2, 260, _pop(t - 0.1))
            second = "green" if spec["pill_color"] != "green" else "red"
            _paste(frame, text.pill(self.pills[1], second), WIDTH / 2, 1600, _pop(t - 0.55))
        else:
            for i, label in enumerate(self.pills):
                start = 0.08 + i * min(0.7, self.duration * 0.35)
                if t >= start:
                    colour = spec["pill_color"] if i == 0 else ("yellow" if spec["pill_color"] != "yellow" else "white")
                    _paste(frame, text.pill(label, colour), WIDTH / 2, 262 + i * 112, _pop(t - start))
        if spec["bubble"] and t >= 0.15:
            image = text.bubble(spec["bubble"])
            x, y = WIDTH / 2, 560.0
            if self.people:
                speaker = self.people[-1]
                head = camera.project((speaker["x"], speaker["y"] + 5.5 * speaker["size"], speaker["z"]), WIDTH, HEIGHT)
                if head:
                    x = min(WIDTH - image.width / 2 - 20, max(image.width / 2 + 20, head[0] + image.width * 0.3))
                    y = min(900.0, max(480.0 if self.pills else 300.0, head[1] - image.height / 2 - 10))
            _paste(frame, image, x, y, _pop(t - 0.15))
        current = None
        for word, start, end in self.words:
            if start <= t:
                current = (word, start)
        if current:
            _paste(frame, text.caption(current[0]), WIDTH / 2, HEIGHT * 0.585, _pop(t - current[1], 0.13))


# ---------------------------------------------------------------- video

def _render_scene(job) -> str:
    story, index, start_frame, frames, words, folder = job
    M = E.Materials()
    scene = Scene(M, story, index, frames / FPS, words)
    path = Path(folder) / f"scene-{index:02d}.mp4"
    encoder = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-threads", "2", str(path)], stdin=subprocess.PIPE)
    for frame in range(frames):
        encoder.stdin.write(scene.draw(frame / FPS).tobytes())
    encoder.stdin.close()
    if encoder.wait():
        raise RuntimeError(f"Encoding scene {index} failed.")
    return str(path)


def even_words(line: str, duration: float) -> list:
    """Word timings when the voice gives none: spread by word length."""
    words = spoken_words(line)
    weights = [len(w) + 2 for w in words]
    total, at, out = sum(weights) or 1, 0.0, []
    for word, weight in zip(words, weights):
        length = duration * 0.92 * weight / total
        out.append((word, at, at + length))
        at += length
    return out


def spoken_words(line: str) -> list[str]:
    """The captions for a line: one lower-case word at a time, keeping ? and !."""
    words = []
    for raw in line.split():
        word = re.sub(r"[^\w'?!-]", "", raw).strip("'-")
        if re.search(r"\w", word):
            words.append(word if word == "I" or word.startswith("I'") else word.lower())
    return words


def render_video(story: dict, durations: list[float], destination: Path, words: list | None = None,
                 workers: int | None = None) -> None:
    """Draw every scene (in parallel) and join them into one silent video."""
    story = {**story, "scenes": [normalize(s) for s in story["scenes"]]}
    if words is None:
        words = [even_words(s["line"], d) for s, d in zip(story["scenes"], durations)]
    edges = [0]
    total = 0.0
    for duration in durations:
        total += duration
        edges.append(round(total * FPS))
    E.library()  # compile once, before the workers start
    with tempfile.TemporaryDirectory() as folder:
        jobs = [(story, i, edges[i], edges[i + 1] - edges[i], words[i], folder) for i in range(len(durations))]
        count = workers or os.cpu_count() or 2
        with ProcessPoolExecutor(max_workers=count, mp_context=get_context("spawn")) as pool:
            parts = list(pool.map(_render_scene, jobs))
        listing = Path(folder) / "parts.txt"
        listing.write_text("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                        "-c", "copy", str(destination)], check=True)
