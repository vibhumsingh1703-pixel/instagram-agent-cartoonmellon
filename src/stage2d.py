"""Flat 2D scenes built from the script: a place, the people in it, what they do and what the line mentions."""
from __future__ import annotations

import math
import random

from src import noir, render

Canvas, Layer, arrive, bob, sway = noir.Canvas, noir.Layer, noir.arrive, noir.bob, noir.sway

SETTINGS = ("bedroom", "kitchen", "living_room", "classroom", "office", "lab", "shop", "courtyard",
            "village_street", "city_street", "station", "rooftop", "forest", "field", "river", "mountains",
            "sky", "space", "plain")
TIMES = ("day", "evening", "night")
CAMERAS = ("wide", "medium", "close", "push", "pan_left", "pan_right")
AGES = ("child", "adult", "elder")
GENDERS = ("female", "male")
POSES = ("stand", "sit", "lie", "walk", "run", "jump", "point", "wave", "think", "cheer", "hold", "reach")
MOODS = ("neutral", "happy", "sad", "shocked", "scared", "angry", "sleepy", "thinking")
PLACES = ("left", "center", "right", "top_left", "top", "top_right", "front")
SIZES = {"small": 90, "medium": 150, "large": 250}
MOTIONS = ("none", "float", "shake", "spin", "bounce", "rise", "fall", "pulse", "slide_in", "swing", "orbit", "grow")
FLOOR = 1230  # where people and furniture stand
SPOT = {"left": (250, 1090), "center": (540, 1090), "right": (830, 1090), "top_left": (260, 560),
        "top": (540, 500), "top_right": (820, 560), "front": (540, 1215)}
INK = (26, 20, 22)


def colour(value, default):
    """'#rrggbb' from the story, or the default."""
    try:
        text = str(value).lstrip("#")
        if len(text) != 6:
            return default
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return default


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


# ---------------------------------------------------------------- places

def backdrop(setting: str, time: str, seed: int) -> tuple[Canvas, list[Layer]]:
    rng = random.Random(seed)
    sky_top, sky_low = {"day": ((88, 150, 214), (190, 220, 238)), "evening": ((70, 60, 120), (238, 156, 110)),
                        "night": ((10, 14, 34), (38, 52, 96))}[time]
    lit = {"day": 1.0, "evening": 0.78, "night": 0.56}[time]
    shade = lambda c: tuple(int(v * lit) for v in c)
    parts: list[Layer] = []
    indoor = {"bedroom": (150, 124, 156), "kitchen": (176, 132, 96), "living_room": (112, 140, 140),
              "classroom": (170, 164, 128), "office": (128, 142, 164), "lab": (150, 172, 180),
              "shop": (168, 118, 108), "plain": (64, 52, 62)}

    def window(c, x, y, w=250, h=300):
        c.rect(x - 14, y - 14, x + w + 14, y + h + 14, shade((110, 76, 52)), 8)
        c.rect(x, y, x + w, y + h, mix(sky_top, sky_low, 0.5))
        if time == "night":
            c.ellipse(x + w * 0.7, y + h * 0.28, 28, 28, (214, 222, 240))
        c.line([(x + w / 2, y), (x + w / 2, y + h)], shade((110, 76, 52)), 10)
        c.line([(x, y + h / 2), (x + w, y + h / 2)], shade((110, 76, 52)), 10)

    if setting in indoor:
        wall = mix(indoor[setting], tuple(rng.randrange(60, 200) for _ in range(3)), 0.22)
        c = Canvas(shade(mix(wall, (0, 0, 0), 0.25)), shade(wall))
        c.rect(0, 1150, 1080, 1920, shade((112, 76, 54)))
        for x in range(-100, 1200, 150):
            c.line([(x, 1150), (x * 1.7 - 380, 1920)], shade((92, 62, 44)), 6)
        side = rng.choice((70, 720))
        if setting != "plain":
            window(c, side, rng.randrange(400, 470))
        other = 760 if side == 70 else 80
        if setting == "bedroom":
            c.rect(other, 430, other + 240, 610, shade((226, 196, 140)), 10)
            c.ellipse(other + 120, 520, 52, 52, shade((206, 104, 96)))
        elif setting == "kitchen":
            for y in (500, 660):
                c.rect(other - 10, y, other + 260, y + 18, shade((100, 66, 44)))
                for i in range(3):
                    c.rect(other + 10 + i * 82, y - 90 + i % 2 * 20, other + 68 + i * 82, y, shade((196, 188, 172)), 14)
        elif setting in ("living_room", "office"):
            c.rect(other, 440, other + 250, 640, shade((88, 60, 48)), 6)
            c.poly([(other + 20, 620), (other + 100, 500), (other + 180, 620)], shade((96, 140, 120)))
            c.ellipse(other + 190, 490, 26, 26, shade((240, 204, 110)))
        elif setting == "classroom":
            c.rect(180, 380, 900, 720, shade((46, 82, 66)), 10)
            for i in range(4):
                c.line([(230, 450 + i * 60), (230 + rng.randrange(260, 600), 450 + i * 60)], (206, 214, 204, 120), 8)
        elif setting == "lab":
            c.rect(other - 10, 620, other + 270, 640, shade((90, 98, 112)))
            for i, tint in enumerate(((96, 190, 160), (220, 130, 130), (120, 150, 220))):
                c.ellipse(other + 40 + i * 90, 590, 34, 32, shade(tint))
                c.rect(other + 28 + i * 90, 510, other + 52 + i * 90, 570, shade((200, 214, 220)), 8)
        elif setting == "shop":
            for y in (420, 560, 700):
                c.rect(90, y, 990, y + 16, shade((96, 60, 46)))
                for x in range(120, 960, 110):
                    c.rect(x, y - rng.randrange(60, 100), x + 72, y,
                           shade(tuple(rng.randrange(90, 220) for _ in range(3))), 8)
        elif setting == "plain":
            c.glow(540, 800, 620, mix(wall, (255, 220, 160), 0.5), 120)
        if time != "day":
            c.glow(540, 620, 520, (230, 170, 100), 70)
        return c, parts

    if setting == "space":
        c = Canvas((4, 5, 16), (20, 14, 44))
        for _ in range(170):
            c.ellipse(rng.randrange(1080), rng.randrange(1920), 3, 3, (220, 224, 240, rng.randrange(90, 220)))
        return c, parts

    c = Canvas(sky_top, sky_low)
    if time == "night":
        for _ in range(70):
            c.ellipse(rng.randrange(1080), rng.randrange(900), 2.5, 2.5, (220, 224, 240, 170))
    orb = (rng.choice((190, 890)), rng.randrange(230, 330))
    c.glow(*orb, 170, (255, 224, 170) if time != "night" else (130, 144, 190), 100)
    c.ellipse(*orb, 62, 62, (255, 232, 170) if time != "night" else (204, 212, 232))
    if time != "night" or setting == "sky":
        for i in range(3):
            x, y = rng.randrange(100, 900), 320 + i * 130 + rng.randrange(60)
            cloud = (255, 255, 255, 190) if time == "day" else (250, 200, 190, 130)
            parts.append(Layer(lambda l, x=x, y=y, cloud=cloud: [l.ellipse(x + dx, y + dy, rx, ry, cloud)
                                                                 for dx, dy, rx, ry in ((0, 0, 90, 40), (60, -20, 60, 40),
                                                                                        (-60, 8, 56, 30))],
                               lambda t, p, i=i: {"dx": t * (14 + i * 7)}))
    if setting == "sky":
        return c, parts

    ground = {"city_street": (84, 84, 92), "station": (108, 104, 100), "rooftop": (128, 100, 92),
              "forest": (40, 72, 52), "field": (98, 140, 62), "river": (90, 130, 68), "mountains": (100, 122, 96),
              "courtyard": (164, 122, 88), "village_street": (150, 116, 84)}[setting]
    if setting in ("mountains", "field", "river"):
        for i in range(3):
            x = i * 420 - 80 + rng.randrange(-60, 60)
            peak = rng.randrange(620, 800) if setting == "mountains" else rng.randrange(820, 900)
            c.poly([(x - 300, 1000), (x + 120, peak), (x + 520, 1000)], shade((92, 104, 130) if i % 2 else (78, 92, 118)))
            if setting == "mountains":
                c.poly([(x + 60, peak + 62), (x + 120, peak), (x + 182, peak + 62)], shade((236, 240, 248)))
    if setting in ("city_street", "rooftop", "station"):
        x = -40
        while x < 1080:
            w, h = rng.randrange(150, 250), rng.randrange(250, 560)
            c.rect(x, 1010 - h, x + w, 1010, shade((66, 70, 98)) if rng.random() < 0.5 else shade((86, 80, 104)))
            for wy in range(1040 - h, 970, 74):
                for wx in range(x + 24, x + w - 40, 62):
                    on = time != "day" and rng.random() < 0.4
                    c.rect(wx, wy, wx + 28, wy + 36, (242, 196, 110) if on else shade((140, 160, 196)))
            x += w + 14
    if setting in ("village_street", "courtyard"):
        for x in (-60, 340, 760):
            h, tint = rng.randrange(280, 400), rng.choice(((190, 120, 92), (206, 178, 130), (130, 150, 160)))
            c.rect(x, 1020 - h, x + 320, 1020, shade(tint))
            c.poly([(x - 30, 1020 - h), (x + 160, 900 - h), (x + 350, 1020 - h)], shade((120, 70, 56)))
            c.rect(x + 40, 1020 - h + 80, x + 130, 1020 - h + 170,
                   (244, 190, 100) if time != "day" else shade((90, 70, 66)))
            c.rect(x + 180, 860, x + 260, 1020, shade((86, 54, 40)))
    if setting == "forest":
        for i in range(11):
            x = i * 108 - 30 + rng.randrange(-30, 30)
            if 330 < x < 750:
                h = rng.randrange(200, 300)
            else:
                h = rng.randrange(380, 620)
            parts.append(Layer(lambda l, x=x, h=h: (l.rect(x - 14, 1040 - h * 0.3, x + 14, 1050, shade((74, 50, 40))),
                                                    [l.poly([(x - 120 + j * 20, 1040 - h * (0.22 + j * 0.24)),
                                                             (x, 1040 - h * (0.62 + j * 0.24)),
                                                             (x + 120 - j * 20, 1040 - h * (0.22 + j * 0.24))],
                                                            shade((34 + j * 10, 82 + j * 10, 62))) for j in range(3)]),
                               sway((x, 1040), 0.9, 1.4, i)))
    c.rect(0, 1000, 1080, 1920, shade(ground))
    if setting == "river":
        c.rect(0, 1010, 1080, 1140, shade((70, 130, 180)))
        parts.append(Layer(lambda l: [l.line([(x, 1040 + x % 3 * 30), (x + 70, 1040 + x % 3 * 30)],
                                             (220, 236, 250, 150), 7) for x in range(-200, 1200, 170)],
                           lambda t, p: {"dx": t * 36}))
    elif setting == "city_street":
        for x in range(40, 1080, 220):
            c.rect(x, 1360, x + 110, 1384, shade((230, 220, 150)))
    elif setting == "station":
        c.rect(0, 1010, 1080, 1060, shade((60, 56, 56)))
        c.line([(0, 1030), (1080, 1030)], shade((170, 170, 176)), 10)
    elif setting == "rooftop":
        c.rect(0, 1000, 1080, 1036, shade((150, 120, 108)))
    elif setting in ("field", "forest", "mountains"):
        for _ in range(60):
            x, y = rng.randrange(1080), rng.randrange(1050, 1800)
            c.line([(x, y), (x + rng.randrange(-8, 9), y - 26)], shade(mix(ground, (210, 230, 120), 0.4)), 5)
    return c, parts


# ---------------------------------------------------------------- people

def looks(person: dict, seed: int) -> dict:
    rng = random.Random(f"{person.get('name')}{seed}")
    age, female = person.get("age", "adult"), person.get("gender") == "female"
    top = colour(person.get("top"), rng.choice(((196, 80, 70), (66, 126, 170), (90, 150, 104), (210, 150, 60),
                                                (140, 96, 160))))
    return {"top": top, "bottom": colour(person.get("bottom"), mix(top, (20, 20, 40), 0.55)),
            "hair": (206, 204, 204) if age == "elder" else colour(person.get("hair"), (34, 24, 22)),
            "skin": rng.choice(((198, 140, 100), (172, 116, 80), (214, 160, 118), (150, 98, 70))),
            "female": female, "age": age, "size": {"child": 0.76, "adult": 1.0, "elder": 0.95}[age]}


def person_layers(person: dict, x: float, seed: int, order: int) -> list[Layer]:
    """One jointed figure: legs, body, two arms, a head with a face that blinks and talks."""
    look = looks(person, seed)
    pose, mood = person.get("pose", "stand"), person.get("mood", "neutral")
    s, skin, top, bottom, hair = look["size"], look["skin"], look["top"], look["bottom"], look["hair"]
    sit, lie = pose == "sit", pose == "lie"
    floor = FLOOR if not lie else FLOOR + 10
    hip = floor - (160 if sit else 230) * s
    shoulder = hip - 210 * s
    head_y = shoulder - 105 * s
    moving = pose in ("walk", "run")
    pace = 10.0 if pose == "run" else 6.5

    def body_move(t, p):
        if pose == "walk" or pose == "run":
            start = -360 if x < 540 else 360
            k = render.ease(min(1.0, t / 2.4))
            return {"dx": start * (1 - k), "dy": -abs(math.sin(t * pace)) * (26 if pose == "run" else 14)}
        if pose == "jump":
            phase = (t % 1.3) / 1.3
            return {"dy": 26 * math.sin(phase / 0.18 * math.pi) if phase < 0.18
                    else -170 * math.sin((phase - 0.18) / 0.82 * math.pi)}
        if pose == "cheer":
            return {"dy": -abs(math.sin(t * 7)) * 34}
        if mood == "scared":
            return {"dx": math.sin(t * 32) * 5}
        if mood == "shocked":
            return {"dy": -46 * math.sin(min(1.0, t / 0.45) * math.pi)}
        return {"dy": math.sin(t * 2.2 + order) * 5}

    def tipped(t, p):
        """Sleepers are the standing figure turned on its side."""
        return {"pivot": (x, floor - 200 * s), "angle": -88 + math.sin(t * 1.6) * 1.2}

    def joined(move):
        def motion(t, p):
            own = move(t, p) if move else {}
            whole = body_move(t, p)
            own["dx"] = own.get("dx", 0) + whole.get("dx", 0)
            own["dy"] = own.get("dy", 0) + whole.get("dy", 0)
            return tipped(t, p) if lie and not move else own
        return motion

    def layer(draw, move=None):
        return Layer(draw, tipped if lie else joined(move))

    out: list[Layer] = []
    for side in (-1, 1):
        def leg(c, side=side):
            lx = x + side * 42 * s
            if sit:
                c.line([(lx, hip), (lx + side * 56 * s, hip + 46 * s), (lx + side * 56 * s, floor)], bottom, 54 * s)
                c.ellipse(lx + side * 66 * s, floor, 40 * s, 20 * s, INK)
            else:
                c.line([(lx, hip), (lx, floor - 10)], bottom, 56 * s)
                c.ellipse(lx + side * 10 * s, floor, 40 * s, 22 * s, INK)
        swing = (lambda t, p, side=side: {"pivot": (x, hip), "angle": math.sin(t * pace) * side * 24}) \
            if moving else None
        out.append(layer(leg, swing))

    def torso(c):
        flare = 112 if look["female"] else 82
        c.poly([(x - 82 * s, shoulder), (x + 82 * s, shoulder), (x + flare * s, hip + 26 * s),
                (x - flare * s, hip + 26 * s)], top)
        c.ellipse(x, shoulder + 16 * s, 84 * s, 34 * s, top)
        c.rect(x - 22 * s, shoulder - 34 * s, x + 22 * s, shoulder + 6, skin, 12)
        if look["female"]:
            c.line([(x - 70 * s, shoulder + 10), (x + 40 * s, hip)], mix(top, (255, 255, 255), 0.35), 26 * s)
    out.append(layer(torso))

    for side in (-1, 1):
        sx = x + side * 80 * s
        pivot = (sx, shoulder + 20 * s)
        lead = side == (1 if x <= 540 else -1)  # the arm nearer the middle of the frame does the talking
        raise_to, wag, rate = 8, 3, 1.8
        if pose == "point" and lead:
            raise_to, wag = 98, 2
        elif pose == "reach":
            raise_to, wag = 82, 4
        elif pose == "wave" and lead:
            raise_to, wag, rate = 146, 20, 9
        elif pose == "cheer" or (pose == "jump"):
            raise_to, wag, rate = 154, 10, 8
        elif pose == "think" and lead:
            raise_to, wag = -52, 2
        elif pose == "hold":
            raise_to, wag = 46, 2
        elif moving:
            raise_to, wag, rate = 6, 34, pace
        elif mood == "angry":
            raise_to, wag, rate = 30, 14, 11
        elif mood in ("shocked", "scared"):
            raise_to, wag, rate = 56, 5, 20

        def arm(c, sx=sx, side=side):
            sy = shoulder + 20 * s
            c.line([(sx, sy), (sx + side * 14 * s, sy + 88 * s)], top, 42 * s)
            c.line([(sx + side * 14 * s, sy + 88 * s), (sx + side * 18 * s, sy + 164 * s)], skin, 30 * s)
            c.ellipse(sx + side * 18 * s, sy + 176 * s, 24 * s, 26 * s, skin)

        def move(t, p, side=side, raise_to=raise_to, wag=wag, rate=rate, pivot=pivot):
            k = render.ease(min(1.0, t / 0.7))
            back = -14 * math.sin(math.pi * min(1.0, t / 0.22)) if t < 0.22 and raise_to > 40 else 0
            return {"pivot": pivot, "angle": -side * (raise_to * k + back + math.sin(t * rate + side) * wag)}
        out.append(layer(arm, move))

    def head(c):
        if look["female"]:
            c.ellipse(x, head_y + 14 * s, 108 * s, 118 * s, hair)
            c.rect(x - 104 * s, head_y, x + 104 * s, head_y + 122 * s, hair, 40 * s)
        c.ellipse(x, head_y, 90 * s, 100 * s, skin)
        for side in (-1, 1):
            c.ellipse(x + side * 90 * s, head_y + 6 * s, 15 * s, 22 * s, skin)
        c.ellipse(x, head_y - 62 * s, 94 * s, 52 * s, hair)
        c.ellipse(x - 56 * s, head_y - 40 * s, 40 * s, 44 * s, hair)
        if look["female"] and look["age"] == "child":
            for side in (-1, 1):
                c.ellipse(x + side * 108 * s, head_y + 60 * s, 26 * s, 46 * s, hair)
        if look["age"] == "elder":
            for side in (-1, 1):
                c.ellipse(x + side * 36 * s, head_y + 4 * s, 30 * s, 26 * s, None, INK, 5)
            c.line([(x - 6 * s, head_y + 2 * s), (x + 6 * s, head_y + 2 * s)], INK, 5)

    def face(c, eyes_shut=False):
        ey = head_y + 4 * s
        for side in (-1, 1):
            ex = x + side * 36 * s
            tilt = {"angry": -11, "sad": 10, "scared": 9, "thinking": 0}.get(mood, 0) * s
            lift = 36 * s if mood in ("shocked", "scared") else 28 * s
            c.line([(ex - side * 20 * s, ey - lift - tilt), (ex + side * 20 * s, ey - lift + tilt * 0.3 -
                    (14 * s if mood == "thinking" and side == 1 else 0))], INK, 8 * s)
            if eyes_shut or mood == "sleepy" or lie:
                c.line([(ex - 16 * s, ey), (ex + 16 * s, ey)], INK, 7 * s)
            else:
                big = 1.35 if mood in ("shocked", "scared") else 1.0
                c.ellipse(ex, ey, 17 * s * big, 19 * s * big, (250, 246, 238))
                c.ellipse(ex, ey + 2, 10 * s, 12 * s, INK)
                c.ellipse(ex + 4, ey - 3, 3.5 * s, 3.5 * s, (255, 255, 255))

    def mouth(c, open_by):
        my = head_y + 50 * s
        if open_by is not None:
            c.ellipse(x, my, 22 * s, max(4, open_by * 20 * s), (112, 40, 40))
        elif mood == "happy":
            c.arc(x, my - 16 * s, 32 * s, 28 * s, 25, 155, INK, 8 * s)
        elif mood in ("sad", "angry"):
            c.arc(x, my + 22 * s, 28 * s, 24 * s, 208, 332, INK, 8 * s)
        elif mood in ("shocked", "scared"):
            c.ellipse(x, my + 4, 18 * s, 24 * s, (112, 40, 40))
        else:
            c.line([(x - 22 * s, my), (x + 22 * s, my)], INK, 8 * s)

    nod = lambda t, p: {"pivot": (x, shoulder), "angle": math.sin(t * 1.9 + order) * 2.6}
    out.append(layer(head, nod))
    out.append(layer(face, nod))
    talks = order == 0 and mood in ("neutral", "happy", "angry", "thinking") and not lie
    if talks:
        for step, gap in enumerate((0.25, 0.65, 1.0)):
            out.append(layer(lambda c, gap=gap: mouth(c, gap),
                             lambda t, p, step=step: {**nod(t, p), "show": int(t * 9 + math.sin(t * 5) * 1.5) % 3 == step}))
    else:
        out.append(layer(lambda c: mouth(c, None), nod))
    if not lie and mood != "sleepy":
        def lids(c):
            for side in (-1, 1):
                c.ellipse(x + side * 36 * s, head_y + 4 * s, 26 * s, 27 * s, skin)
                c.line([(x + side * 36 * s - 16 * s, head_y + 6 * s), (x + side * 36 * s + 16 * s, head_y + 6 * s)],
                       INK, 7 * s)
        out.append(layer(lids, lambda t, p: {**nod(t, p), "show": noir.blinking(t + order)}))
    if mood == "sad":
        out.append(layer(lambda c: c.ellipse(x + 46 * s, head_y + 30 * s, 8 * s, 13 * s, (130, 196, 250)),
                         lambda t, p: {"dy": (t % 1.2) * 55 * s}))
    if lie or mood == "sleepy":
        for i in range(3):
            def zed(c, i=i):
                zx, zy, w = x + 90 + i * 55, (floor - 330 if lie else head_y - 130) - i * 62, 18 + i * 7
                c.line([(zx, zy), (zx + w, zy), (zx, zy + w), (zx + w, zy + w)], (236, 240, 255), 9)
            out.append(Layer(zed, lambda t, p, i=i: {"dy": -(t * 40 % 50), "show": (t * 1.6) % 4 > i}))
    return out


# ---------------------------------------------------------------- things

def draw_prop(c: Canvas, item: str, x: float, y: float, s: float, tint=None):
    """Draw one object centred on (x, y), s being half its size."""
    def P(dx, dy):
        return x + dx * s, y + dy * s

    def E(dx, dy, rx, ry, fill, outline=None, width=0):
        c.ellipse(*P(dx, dy), rx * s, ry * s, fill, outline, width * s)

    def R(x0, y0, x1, y1, fill, radius=0.0):
        c.rect(*P(x0, y0), *P(x1, y1), fill, radius * s)

    def G(points, fill):
        c.poly([P(*p) for p in points], fill)

    def L(points, fill, width):
        c.line([P(*p) for p in points], fill, width * s)

    wood, dark, white, red = (146, 98, 62), (44, 36, 42), (240, 236, 228), (206, 72, 62)
    gold, blue, green, grey = (232, 184, 84), (74, 130, 196), (86, 150, 92), (150, 154, 166)
    if item == "phone":
        R(-0.55, -1, 0.55, 1, dark, 0.18), R(-0.45, -0.82, 0.45, 0.74, tint or blue, 0.08), E(0, 0.86, 0.08, 0.08, grey)
    elif item == "clock":
        E(0, 0, 1, 1, wood), E(0, 0, 0.86, 0.86, white)
        L([(0, 0), (0, -0.66)], dark, 0.08), L([(0, 0), (0.45, 0.25)], dark, 0.1), E(0, 0, 0.09, 0.09, red)
    elif item == "alarm_clock":
        E(-0.6, -0.7, 0.34, 0.3, red), E(0.6, -0.7, 0.34, 0.3, red), E(0, 0.05, 0.85, 0.85, red)
        E(0, 0.05, 0.64, 0.64, white), L([(0, 0.05), (0, -0.4)], dark, 0.1), L([(0, 0.05), (0.35, 0.05)], dark, 0.1)
        L([(-0.6, 0.75), (-0.8, 1)], dark, 0.12), L([(0.6, 0.75), (0.8, 1)], dark, 0.12)
    elif item == "bed":
        R(-1.5, 0.15, 1.5, 0.6, wood, 0.1), R(-1.6, -0.55, -1.35, 0.95, wood, 0.06), R(1.35, -0.05, 1.55, 0.95, wood, 0.06)
        R(-1.4, -0.08, -0.7, 0.2, white, 0.12), R(-0.75, -0.02, 1.4, 0.34, tint or (120, 110, 190), 0.14)
    elif item == "sofa":
        R(-1.4, -0.6, 1.4, 0.4, tint or (150, 82, 90), 0.3), R(-1.55, 0.05, 1.55, 0.7, tint or (170, 96, 102), 0.25)
        R(-1.4, 0.7, -1.2, 0.95, dark), R(1.2, 0.7, 1.4, 0.95, dark)
    elif item == "table":
        R(-1.4, -0.25, 1.4, 0.02, wood, 0.06), R(-1.15, 0, -0.95, 1, wood), R(0.95, 0, 1.15, 1, wood)
    elif item == "chair":
        R(-0.55, -1, -0.35, 1, wood, 0.05), R(-0.55, 0.05, 0.6, 0.25, wood, 0.05), R(0.4, 0.2, 0.56, 1, wood)
    elif item == "plate":
        E(0, 0, 1.1, 0.38, grey), E(0, -0.05, 0.85, 0.27, white)
    elif item == "roti":
        E(0, 0, 1, 0.55, (214, 170, 110)), E(-0.2, -0.05, 0.55, 0.3, (228, 190, 128))
        for dx, dy in ((-0.5, 0.1), (0.3, -0.2), (0.5, 0.18), (-0.1, 0.25), (0.05, -0.1)):
            E(dx, dy, 0.1, 0.06, (140, 90, 50))
    elif item == "food":
        E(0, 0.45, 1.2, 0.35, grey), E(-0.4, 0.15, 0.5, 0.35, gold), E(0.3, 0.05, 0.55, 0.42, red), E(0.05, 0.3, 0.4, 0.22, green)
    elif item in ("cup", "tea"):
        R(-0.6, -0.4, 0.5, 0.8, tint or white, 0.22), E(0.6, 0.15, 0.3, 0.36, None, tint or white, 0.14)
        for dx in (-0.3, 0.15):
            L([(dx, -0.6), (dx + 0.12, -0.82), (dx, -1.05)], (236, 236, 240, 150), 0.08)
    elif item == "glass_water":
        G([(-0.6, -0.9), (0.6, -0.9), (0.45, 0.9), (-0.45, 0.9)], (206, 228, 244, 150))
        G([(-0.53, -0.25), (0.53, -0.25), (0.45, 0.85), (-0.45, 0.85)], (96, 164, 224, 220))
    elif item == "ice":
        for dx, dy in ((-0.55, 0.3), (0.45, 0.35), (-0.05, -0.45)):
            R(dx - 0.45, dy - 0.42, dx + 0.45, dy + 0.42, (188, 226, 246), 0.14), L([(dx - 0.25, dy - 0.2), (dx + 0.05, dy - 0.25)], white, 0.08)
    elif item == "pot":
        E(0, 0.2, 0.95, 0.75, tint or (166, 90, 60)), R(-0.55, -0.75, 0.55, -0.45, tint or (146, 76, 50), 0.08)
    elif item == "stove":
        R(-1.2, 0.1, 1.2, 0.95, grey, 0.1), E(0, 0.1, 0.75, 0.14, dark)
        for dx in (-0.35, 0, 0.35):
            G([(dx - 0.18, 0.05), (dx, -0.55), (dx + 0.18, 0.05)], (250, 160, 60))
    elif item == "fire":
        for k, fill in ((1.0, (222, 80, 40)), (0.68, (250, 156, 50)), (0.36, (255, 226, 130))):
            G([(-0.7 * k, 0.8), (-0.45 * k, 0.8 - 1.0 * k), (-0.15 * k, 0.8 - 0.75 * k), (0.05 * k, 0.8 - 1.75 * k),
               (0.45 * k, 0.8 - 0.8 * k), (0.72 * k, 0.8)], fill)
    elif item == "lamp":
        c.glow(*P(0, -0.3), 1.9 * s, (255, 190, 100), 110)
        E(0, -0.35, 0.18, 0.5, (255, 196, 90)), E(0, -0.2, 0.09, 0.28, (255, 244, 200))
        G([(-0.9, 0.2), (0.9, 0.2), (0.5, 0.7), (-0.5, 0.7)], (140, 72, 40))
    elif item == "bulb":
        c.glow(*P(0, -0.2), 1.9 * s, (255, 224, 130), 130)
        E(0, -0.25, 0.65, 0.68, (255, 232, 140)), R(-0.32, 0.35, 0.32, 0.85, grey, 0.08)
        L([(-0.18, 0.35), (-0.08, -0.15), (0.08, -0.15), (0.18, 0.35)], (200, 140, 40), 0.06)
    elif item == "fan":
        E(0, 0, 0.2, 0.2, dark)
        for a in (0, 2.1, 4.2):
            L([(0, 0), (math.cos(a), math.sin(a))], (120, 90, 70), 0.26)
    elif item in ("tv", "laptop", "computer"):
        R(-1.2, -0.85, 1.2, 0.55, dark, 0.1), R(-1.05, -0.7, 1.05, 0.4, tint or (90, 160, 210), 0.05)
        R(-0.15, 0.55, 0.15, 0.8, grey), R(-1.3 if item == "laptop" else -0.6, 0.78, 1.3 if item == "laptop" else 0.6, 0.95, grey, 0.05)
    elif item == "book":
        G([(-1.2, -0.55), (0, -0.3), (0, 0.75), (-1.2, 0.5)], white), G([(1.2, -0.55), (0, -0.3), (0, 0.75), (1.2, 0.5)], (224, 218, 208))
        for dy in (-0.15, 0.08, 0.3):
            L([(-1.0, dy - 0.12), (-0.2, dy + 0.04)], grey, 0.06), L([(1.0, dy - 0.12), (0.2, dy + 0.04)], grey, 0.06)
        L([(-1.25, 0.55), (0, 0.82), (1.25, 0.55)], tint or red, 0.12)
    elif item == "calendar":
        R(-0.9, -0.85, 0.9, 0.95, white, 0.1), R(-0.9, -0.85, 0.9, -0.35, red, 0.1)
        for i in range(4):
            for j in range(3):
                R(-0.68 + i * 0.37, -0.15 + j * 0.33, -0.45 + i * 0.37, 0.05 + j * 0.33, grey)
    elif item in ("paper", "letter"):
        R(-0.75, -1, 0.75, 1, white, 0.06)
        for i in range(6):
            L([(-0.5, -0.65 + i * 0.27), (0.5 - (i % 3) * 0.15, -0.65 + i * 0.27)], grey, 0.06)
    elif item == "envelope":
        R(-1, -0.65, 1, 0.65, white, 0.08), L([(-1, -0.6), (0, 0.12), (1, -0.6)], (180, 170, 160), 0.08), E(0, 0.12, 0.16, 0.16, red)
    elif item == "pen":
        L([(-0.7, 0.7), (0.6, -0.6)], tint or blue, 0.24), G([(-0.95, 0.95), (-0.82, 0.58), (-0.58, 0.82)], dark), L([(0.6, -0.6), (0.8, -0.8)], gold, 0.24)
    elif item == "bag":
        E(0, -0.45, 0.42, 0.42, None, dark, 0.14), R(-0.8, -0.45, 0.8, 0.95, tint or (178, 82, 70), 0.3), R(-0.5, 0.2, 0.5, 0.7, (0, 0, 0, 40), 0.15)
    elif item == "box":
        R(-0.9, -0.55, 0.9, 0.9, (188, 138, 86), 0.06), R(-0.98, -0.75, 0.98, -0.45, (210, 162, 106), 0.05), R(-0.13, -0.75, 0.13, 0.9, (226, 196, 140))
    elif item == "gift":
        R(-0.85, -0.35, 0.85, 0.9, tint or red, 0.08), R(-0.95, -0.55, 0.95, -0.25, tint or red, 0.06)
        R(-0.14, -0.55, 0.14, 0.9, gold), E(-0.27, -0.7, 0.26, 0.18, gold), E(0.27, -0.7, 0.26, 0.18, gold)
    elif item == "key":
        E(-0.55, 0, 0.45, 0.45, None, gold, 0.2), L([(-0.1, 0), (0.95, 0)], gold, 0.2), L([(0.6, 0), (0.6, 0.38)], gold, 0.18), L([(0.92, 0), (0.92, 0.45)], gold, 0.18)
    elif item == "door":
        R(-0.75, -1.4, 0.75, 1, (90, 56, 36), 0.05), R(-0.62, -1.27, 0.62, 1, wood, 0.03), E(0.38, 0, 0.09, 0.09, gold)
    elif item == "window":
        R(-1, -1, 1, 1, wood, 0.05), R(-0.86, -0.86, 0.86, 0.86, (40, 60, 112)), L([(0, -0.86), (0, 0.86)], wood, 0.1), L([(-0.86, 0), (0.86, 0)], wood, 0.1)
    elif item == "mirror":
        E(0, -0.1, 0.72, 1.0, gold), E(0, -0.1, 0.6, 0.86, (176, 206, 224)), L([(-0.3, -0.45), (0.05, -0.7)], white, 0.09), R(-0.4, 0.85, 0.4, 1, gold, 0.05)
    elif item == "ladder":
        L([(-0.5, -1.4), (-0.7, 1)], wood, 0.14), L([(0.5, -1.4), (0.7, 1)], wood, 0.14)
        for i in range(6):
            L([(-0.55, -1.1 + i * 0.4), (0.55, -1.1 + i * 0.4)], wood, 0.1)
    elif item == "bicycle":
        for dx in (-0.85, 0.85):
            E(dx, 0.4, 0.55, 0.55, None, dark, 0.11)
        L([(-0.85, 0.4), (-0.2, -0.3), (0.45, -0.3), (0.05, 0.4), (-0.85, 0.4)], red, 0.11), L([(0.05, 0.4), (-0.3, -0.5)], red, 0.11), L([(0.85, 0.4), (0.4, -0.65), (0.65, -0.7)], dark, 0.11)
    elif item in ("car", "bus"):
        body = tint or (red if item == "car" else gold)
        R(-1.5, -0.1 if item == "car" else -0.8, 1.5, 0.55, body, 0.22)
        if item == "car":
            G([(-0.9, -0.05), (-0.55, -0.65), (0.5, -0.65), (0.95, -0.05)], body)
        for i in range(2 if item == "car" else 4):
            x0 = -0.55 + i * 0.55 if item == "car" else -1.3 + i * 0.68
            R(x0, -0.52, x0 + 0.44, -0.12, (190, 220, 244), 0.06)
        for dx in (-0.9, 0.9):
            E(dx, 0.6, 0.32, 0.32, dark), E(dx, 0.6, 0.13, 0.13, grey)
    elif item == "train":
        R(-1.6, -0.75, 1.6, 0.55, tint or blue, 0.2), R(-1.6, 0.1, 1.6, 0.3, white)
        for i in range(5):
            R(-1.4 + i * 0.6, -0.55, -0.98 + i * 0.6, -0.12, (206, 230, 248), 0.06)
        for dx in (-1.1, -0.4, 0.4, 1.1):
            E(dx, 0.65, 0.22, 0.22, dark)
    elif item in ("airplane", "rocket"):
        if item == "airplane":
            R(-1.3, -0.22, 1.2, 0.22, white, 0.22), G([(-0.1, 0), (-0.6, 0.95), (-0.15, 0.95), (0.55, 0)], grey), G([(-1.25, -0.1), (-1.35, -0.75), (-0.95, -0.75), (-0.7, -0.1)], red)
        else:
            G([(-0.45, 0.6), (-0.8, 1.05), (-0.45, 1.0)], red), G([(0.45, 0.6), (0.8, 1.05), (0.45, 1.0)], red)
            E(0, 0, 0.48, 1.15, white), E(0, -0.3, 0.24, 0.24, blue), G([(-0.3, 0.95), (0, 1.6), (0.3, 0.95)], (250, 170, 60))
    elif item == "tree":
        R(-0.15, 0.2, 0.15, 1.1, (104, 70, 48)), E(0, -0.35, 0.85, 0.7, green), E(-0.55, 0.05, 0.55, 0.45, (70, 130, 80)), E(0.55, 0.05, 0.55, 0.45, (100, 164, 100))
    elif item in ("plant", "flower"):
        G([(-0.5, 0.35), (0.5, 0.35), (0.36, 1), (-0.36, 1)], (180, 100, 66)), L([(0, 0.35), (0, -0.4)], green, 0.11), E(-0.3, 0, 0.3, 0.14, green), E(0.3, -0.15, 0.3, 0.14, green)
        if item == "flower":
            for i in range(6):
                E(0.34 * math.cos(i * math.pi / 3), -0.55 + 0.34 * math.sin(i * math.pi / 3), 0.24, 0.24, tint or (236, 120, 160))
            E(0, -0.55, 0.2, 0.2, gold)
    elif item in ("house", "school", "shop_building"):
        R(-1, -0.2, 1, 1, tint or (206, 172, 128)), G([(-1.2, -0.15), (0, -1.1), (1.2, -0.15)], (146, 76, 60))
        R(-0.22, 0.35, 0.22, 1, (100, 62, 44), 0.05), R(-0.78, 0.1, -0.42, 0.45, (250, 214, 130)), R(0.42, 0.1, 0.78, 0.45, (250, 214, 130))
    elif item == "mountain":
        G([(-1.5, 1), (0, -1), (1.5, 1)], (96, 106, 134)), G([(-0.42, -0.44), (0, -1), (0.42, -0.44), (0.15, -0.55), (-0.1, -0.4)], white)
    elif item == "cloud":
        for dx, dy, rx, ry in ((0, 0, 0.8, 0.5), (-0.65, 0.18, 0.5, 0.32), (0.65, 0.15, 0.55, 0.36)):
            E(dx, dy, rx, ry, tint or white)
    elif item == "sun":
        c.glow(*P(0, 0), 2.0 * s, (255, 200, 90), 130), E(0, 0, 0.7, 0.7, (255, 214, 90))
        for i in range(10):
            a = i * math.pi / 5
            L([(0.86 * math.cos(a), 0.86 * math.sin(a)), (1.15 * math.cos(a), 1.15 * math.sin(a))], (255, 204, 90), 0.1)
    elif item == "moon":
        c.glow(*P(0, 0), 1.8 * s, (130, 150, 200), 110), E(0, 0, 0.85, 0.85, (214, 218, 232))
        for dx, dy, r in ((-0.3, -0.25, 0.18), (0.3, 0.2, 0.24), (-0.1, 0.42, 0.11)):
            E(dx, dy, r, r, (182, 186, 204))
    elif item == "star":
        G([((1 if i % 2 == 0 else 0.45) * math.cos(-math.pi / 2 + i * math.pi / 5),
            (1 if i % 2 == 0 else 0.45) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)], tint or (255, 216, 90))
    elif item in ("earth", "planet"):
        c.glow(*P(0, 0), 1.7 * s, (60, 110, 190), 120), E(0, 0, 1, 1, tint or (52, 108, 180))
        if item == "earth":
            E(-0.3, -0.3, 0.42, 0.27, green), E(0.25, 0.25, 0.3, 0.48, green), E(0.5, -0.4, 0.18, 0.14, green)
        else:
            E(0, 0, 1.55, 0.3, None, (214, 190, 140), 0.1)
    elif item == "telescope":
        L([(-0.8, 0), (0.8, -0.65)], dark, 0.42), E(0.85, -0.68, 0.2, 0.28, blue), L([(0, -0.25), (-0.5, 1)], wood, 0.12), L([(0, -0.25), (0.5, 1)], wood, 0.12)
    elif item == "atom":
        for a in (0, math.pi / 3, -math.pi / 3):
            pts = [(1.1 * math.cos(i / 18 * math.pi) * math.cos(a) - 0.42 * math.sin(i / 18 * math.pi) * math.sin(a),
                    1.1 * math.cos(i / 18 * math.pi) * math.sin(a) + 0.42 * math.sin(i / 18 * math.pi) * math.cos(a)) for i in range(37)]
            L(pts, (150, 206, 244), 0.06)
        E(0, 0, 0.24, 0.24, red)
    elif item == "dna":
        for i in range(9):
            yy, dx = -1 + i * 0.25, 0.55 * math.sin(i * 0.8)
            L([(-dx, yy), (dx, yy)], grey, 0.07), E(dx, yy, 0.13, 0.13, red), E(-dx, yy, 0.13, 0.13, blue)
    elif item == "brain":
        for dx, dy, r in ((-0.45, -0.1, 0.55), (0.1, -0.35, 0.6), (0.55, 0, 0.5), (0, 0.2, 0.6), (-0.4, 0.3, 0.4)):
            E(dx, dy, r, r, (232, 140, 160))
        L([(-0.6, -0.1), (-0.2, -0.3), (0.05, 0.05), (0.4, -0.2), (0.7, 0.1)], (188, 96, 120), 0.09), L([(0.2, 0.55), (0.35, 0.95)], (232, 140, 160), 0.22)
    elif item == "heart":
        E(-0.42, -0.25, 0.52, 0.52, tint or red), E(0.42, -0.25, 0.52, 0.52, tint or red), G([(-0.9, -0.02), (0, 0.95), (0.9, -0.02), (0, -0.3)], tint or red)
    elif item == "bone":
        L([(-0.65, 0.4), (0.65, -0.4)], white, 0.28)
        for dx, dy in ((-0.82, 0.3), (-0.6, 0.62), (0.82, -0.3), (0.6, -0.62)):
            E(dx, dy, 0.22, 0.22, white)
    elif item == "eye":
        E(0, 0, 1.2, 0.65, white), E(0, 0, 0.46, 0.46, tint or (96, 140, 180)), E(0, 0, 0.22, 0.22, dark), E(0.14, -0.14, 0.09, 0.09, white)
    elif item == "magnet":
        c.arc(*P(0, -0.1), 0.7 * s, 0.7 * s, 180, 360, red, 0.4 * s), R(-0.7, -0.1, -0.3, 0.55, red), R(0.3, -0.1, 0.7, 0.55, red), R(-0.7, 0.55, -0.3, 0.95, grey), R(0.3, 0.55, 0.7, 0.95, grey)
    elif item == "thermometer":
        R(-0.2, -1.1, 0.2, 0.55, white, 0.2), E(0, 0.7, 0.38, 0.38, red), R(-0.08, -0.45, 0.08, 0.65, red)
    elif item == "drop":
        G([(0, -1), (0.55, 0.15), (-0.55, 0.15)], (96, 172, 236)), E(0, 0.32, 0.6, 0.6, (96, 172, 236)), E(-0.22, 0.22, 0.13, 0.18, (200, 232, 255))
    elif item == "lightning":
        G([(0.2, -1.2), (-0.55, 0.15), (-0.05, 0.15), (-0.3, 1.2), (0.6, -0.25), (0.08, -0.25), (0.55, -1.2)], (255, 224, 80))
    elif item == "ball":
        E(0, 0, 0.9, 0.9, tint or red), c.arc(*P(0, 0), 0.9 * s, 0.4 * s, 0, 180, white, 0.14 * s), E(-0.35, -0.38, 0.18, 0.14, (255, 255, 255, 160))
    elif item == "kite":
        G([(0, -1), (0.65, -0.2), (0, 0.6), (-0.65, -0.2)], tint or red), L([(0, -1), (0, 0.6)], gold, 0.06), L([(-0.65, -0.2), (0.65, -0.2)], gold, 0.06), L([(0, 0.6), (0.3, 1.0), (0.05, 1.35)], white, 0.05)
    elif item == "balloon":
        E(0, -0.35, 0.65, 0.8, tint or red), G([(-0.1, 0.55), (0.1, 0.55), (0, 0.4)], tint or red), L([(0, 0.55), (0.15, 0.95), (-0.05, 1.35)], white, 0.05)
    elif item == "umbrella":
        c.arc(*P(0, 0), 0.6 * s, 0.6 * s, 180, 360, tint or red, 0.6 * s), L([(0, -0.1), (0, 0.85), (0.22, 0.95)], dark, 0.09)
    elif item in ("cat", "dog"):
        fur = tint or ((90, 86, 96) if item == "cat" else (176, 120, 70))
        E(0.1, 0.35, 0.75, 0.55, fur), E(-0.5, -0.25, 0.48, 0.45, fur), L([(0.75, 0.35), (1.15, -0.1), (1.0, -0.45)], fur, 0.2)
        if item == "cat":
            G([(-0.95, -0.4), (-0.85, -0.95), (-0.55, -0.62)], fur), G([(-0.45, -0.62), (-0.12, -0.95), (-0.05, -0.4)], fur)
        else:
            E(-0.92, -0.2, 0.17, 0.38, (130, 84, 50)), E(-0.08, -0.2, 0.17, 0.38, (130, 84, 50))
        for dx in (-0.66, -0.34):
            E(dx, -0.3, 0.07, 0.09, dark)
        E(-0.5, -0.08, 0.09, 0.07, dark)
        for dx in (-0.35, 0.05, 0.45):
            R(dx, 0.7, dx + 0.17, 1.0, fur, 0.06)
    elif item == "cow":
        E(0.15, 0, 0.95, 0.6, white), E(0.35, -0.15, 0.35, 0.25, dark), E(-0.85, -0.45, 0.42, 0.45, white), E(-0.9, -0.25, 0.3, 0.2, (236, 170, 170))
        L([(-1.1, -0.8), (-1.2, -1.05)], gold, 0.12), L([(-0.65, -0.8), (-0.5, -1.05)], gold, 0.12), E(-1.0, -0.55, 0.06, 0.08, dark), E(-0.72, -0.55, 0.06, 0.08, dark)
        for dx in (-0.55, -0.15, 0.45, 0.85):
            R(dx - 0.09, 0.4, dx + 0.09, 1.05, white, 0.04)
    elif item == "bird":
        E(0, 0, 0.6, 0.42, tint or blue), E(0.48, -0.28, 0.3, 0.3, tint or blue), G([(0.72, -0.34), (1.1, -0.24), (0.72, -0.14)], gold), E(0.55, -0.34, 0.06, 0.06, dark)
        G([(-0.25, -0.1), (-0.95, -0.75), (0.2, -0.15)], (120, 170, 226)), G([(-0.5, 0.05), (-1.15, 0.0), (-0.55, 0.28)], tint or blue)
    elif item == "fish":
        E(0.1, 0, 0.8, 0.45, tint or (240, 150, 70)), G([(-0.6, 0), (-1.15, -0.45), (-1.15, 0.45)], tint or (240, 150, 70)), E(0.55, -0.08, 0.09, 0.09, dark)
    elif item == "question":
        c.arc(*P(0, -0.45), 0.45 * s, 0.45 * s, 165, 75, gold, 0.24 * s), L([(0.14, -0.06), (0, 0.15), (0, 0.45)], gold, 0.24), E(0, 0.85, 0.15, 0.15, gold)
    elif item == "exclaim":
        L([(0, -0.95), (0, 0.3)], red, 0.34), E(0, 0.8, 0.2, 0.2, red)
    elif item == "idea_cloud":
        E(0, -0.2, 1.25, 0.8, white), E(-0.7, 0.75, 0.18, 0.14, white), E(-0.95, 1.05, 0.1, 0.08, white)
    elif item == "music":
        for dx, dy in ((-0.6, 0.5), (0.5, 0.25)):
            E(dx, dy, 0.28, 0.22, gold), L([(dx + 0.24, dy), (dx + 0.24, dy - 1.1), (dx + 0.6, dy - 0.85)], gold, 0.11)
    elif item == "bell":
        E(0, -0.2, 0.55, 0.62, gold), G([(-0.55, -0.2), (-0.85, 0.6), (0.85, 0.6), (0.55, -0.2)], gold), E(0, 0.75, 0.2, 0.18, (190, 140, 60))
    elif item == "cake":
        R(-1, 0, 1, 0.9, (226, 150, 170), 0.12), R(-0.7, -0.5, 0.7, 0.05, (250, 214, 180), 0.12)
        for dx in (-0.35, 0, 0.35):
            R(dx - 0.05, -0.85, dx + 0.05, -0.5, white), E(dx, -0.98, 0.07, 0.13, (255, 190, 70))
    else:  # something without a drawing: a spark keeps the eye moving
        G([(0, -1), (0.22, -0.22), (1, 0), (0.22, 0.22), (0, 1), (-0.22, 0.22), (-1, 0), (-0.22, -0.22)], tint or gold)


ITEMS = ("phone", "clock", "alarm_clock", "bed", "sofa", "table", "chair", "plate", "roti", "food", "cup", "glass_water",
         "ice", "pot", "stove", "fire", "lamp", "bulb", "fan", "tv", "laptop", "computer", "book", "calendar", "paper",
         "envelope", "pen", "bag", "box", "gift", "key", "door", "window", "mirror", "ladder", "bicycle", "car", "bus",
         "train", "airplane", "rocket", "tree", "plant", "flower", "house", "mountain", "cloud", "sun", "moon", "star",
         "earth", "planet", "telescope", "atom", "dna", "brain", "heart", "bone", "eye", "magnet", "thermometer",
         "drop", "lightning", "ball", "kite", "balloon", "umbrella", "cat", "dog", "cow", "bird", "fish", "question",
         "exclaim", "idea_cloud", "music", "bell", "cake")


def draw_shapes(c: Canvas, shapes: list, x: float, y: float, s: float):
    """Anything the library lacks, drawn by the story writer in a -100..100 box."""
    def at(px, py):
        return x + max(-140, min(140, float(px))) / 100 * s, y + max(-140, min(140, float(py))) / 100 * s

    for shape in shapes[:24]:
        try:
            kind, fill = shape.get("kind"), colour(shape.get("color"), (220, 210, 196))
            values = [float(v) for v in shape.get("v", [])]
            if kind == "ellipse":
                cx, cy = at(values[0], values[1])
                c.ellipse(cx, cy, abs(values[2]) / 100 * s, abs(values[3]) / 100 * s, fill)
            elif kind == "rect":
                (x0, y0), (x1, y1) = at(values[0], values[1]), at(values[2], values[3])
                c.rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), fill, 8)
            elif kind in ("polygon", "line") and len(values) >= 4:
                points = [at(values[i], values[i + 1]) for i in range(0, len(values) - 1, 2)]
                if kind == "line":
                    c.line(points, fill, max(4.0, s * 0.07))
                elif len(points) >= 3:
                    c.poly(points, fill)
        except (TypeError, ValueError, IndexError, AttributeError):
            continue  # one malformed shape must not stop the reel


def movement(name: str, x: float, y: float, order: int):
    phase = order * 1.3
    enter = 0.25 + order * 0.18

    def motion(t, p):
        k = render.ease(min(1.0, max(0.0, (t - enter) / 0.45)))
        pop = k + math.sin(max(0.0, t - enter - 0.45) * 15) * math.exp(-max(0.0, t - enter - 0.45) * 6) * 0.07 * (k == 1)
        move = {"pivot": (x, y), "sx": max(0.001, pop), "sy": max(0.001, pop), "show": t >= enter,
                "dy": math.sin(t * 1.8 + phase) * 4}
        if name == "float":
            move["dy"] = math.sin(t * 2.0 + phase) * 30
        elif name == "shake":
            move["dx"] = math.sin(t * 38) * 9
            move["angle"] = math.sin(t * 31) * 4
        elif name == "spin":
            move["angle"] = t * 80
        elif name == "bounce":
            move["dy"] = -abs(math.sin(t * 4.2 + phase)) * 80
        elif name == "rise":
            move["dy"] = 160 - 300 * render.ease(p)
        elif name == "fall":
            move["dy"] = -330 * (1 - min(1.0, (t / 1.1) ** 2)) - abs(math.sin(max(0, t - 1.1) * 12)) * \
                math.exp(-max(0, t - 1.1) * 6) * 40
        elif name == "pulse":
            move["sx"] = move["sy"] = max(0.001, pop * (1 + 0.14 * math.sin(t * 6)))
        elif name == "slide_in":
            move.update(sx=1, sy=1, show=True, dx=(-700 if x <= 540 else 700) * (1 - render.ease(t / 1.0)))
        elif name == "swing":
            move["pivot"], move["angle"] = (x, y - 150), math.sin(t * 3 + phase) * 14
        elif name == "orbit":
            move["dx"], move["dy"] = math.cos(t * 1.7 + phase) * 150, math.sin(t * 1.7 + phase) * 80
        elif name == "grow":
            move["sx"] = move["sy"] = max(0.001, 0.35 + 0.85 * render.ease(p))
        return move
    return motion


# things that stand on the floor, things a person can hold, and seats that belong under their user
GROUNDED = ("bed", "sofa", "table", "chair", "stove", "car", "bus", "train", "door", "tree", "house", "ladder",
            "bicycle", "box", "pot", "plant", "dog", "cat", "cow", "tv", "mountain")
HOLDABLE = ("phone", "book", "cup", "key", "envelope", "paper", "gift", "box", "roti", "lamp", "flower", "pen", "bag",
            "glass_water", "pot", "plate", "food", "bird", "fish", "ball", "clock", "cake")
SEATS = ("bed", "sofa", "chair")


def arrange(scene: dict, placed: list) -> list:
    """Decide where each object goes so that it never covers a face: (prop, x, y, size, behind, still)."""
    props = [p for p in scene.get("props", []) if isinstance(p, dict)][:5]
    air = sum(str(p.get("place", "top")).startswith("top") for p in props)
    people = {x: person for person, x in placed}
    used = set(people)
    holder = next(((person, x) for person, x in placed if person.get("pose") == "hold"), None)
    out = []
    for prop in props:
        item = prop.get("item")
        place = {"bottom": "front"}.get(prop.get("place"), prop.get("place"))
        place = place if place in SPOT else "top"
        size = SIZES.get(prop.get("size"), 150)
        x, y = SPOT[place]
        grounded = item in GROUNDED and prop.get("motion") not in ("float", "orbit", "rise", "fall", "spin")
        if holder and item in HOLDABLE and not place.startswith("top"):
            person, px = holder
            s = {"child": 0.76, "elder": 0.95}.get(person.get("age"), 1.0)
            out.append((prop, px, FLOOR - 340 * s, min(size, 90) * s, False, True))
            holder = None
            continue
        if place.startswith("top") and not grounded:
            if people:  # keep it above the heads
                y, size = 440, min(size, 130)
            out.append((prop, x, y, min(size, 140) if air > 1 else size, False, False))
            continue
        x = {"front": 540}.get(place, x if place in ("left", "center", "right") else 540)
        seat = item in SEATS and any(person.get("pose") in ("sit", "lie") for person in people.values())
        if seat:
            x = next(px for px, person in people.items() if person.get("pose") in ("sit", "lie"))
        elif x in used:
            free = [spot for spot in (830, 250, 540) if spot not in used]
            if not free:  # the floor is full, so it hangs above everyone
                out.append((prop, x, 420, min(size, 120), False, False))
                continue
            x = free[0]
        used.add(x)
        if people and x == 540 and len(people) > 1:
            size = min(size, 150)
        if grounded or seat:
            size = min(size, 170) if item not in ("bed", "sofa", "table", "car", "bus", "train") else size
            out.append((prop, x, FLOOR - size * 0.6 if item in ("bed", "sofa", "table", "car", "bus", "train")
                        else FLOOR - size, size, True, item in ("bed", "sofa", "table", "chair", "stove", "door")))
        else:
            out.append((prop, x, 980 if people else 900, size, False, False))
    return out


def layers(scene: dict, seed: int = 0):
    """Background and moving parts for one line of the script."""
    setting = scene.get("setting") if scene.get("setting") in SETTINGS else "plain"
    time = scene.get("time") if scene.get("time") in TIMES else "evening"
    canvas, parts = backdrop(setting, time, seed)
    people = [p for p in scene.get("people", []) if isinstance(p, dict)][:3]
    spots = {"left": 250, "center": 540, "right": 830}
    taken: list[str] = []
    placed = []
    for person in people:
        place = person.get("place") if person.get("place") in spots else "center"
        if place in taken:
            place = next(name for name in ("center", "left", "right") if name not in taken)
        taken.append(place)
        placed.append((person, spots[place]))

    things = []
    for order, (prop, x, y, size, behind, still) in enumerate(arrange(scene, placed)):
        item = prop.get("item")
        layer = Layer(lambda c, item=item, x=x, y=y, size=size, prop=prop:
                      draw_shapes(c, prop["shapes"], x, y, size) if prop.get("shapes")
                      else draw_prop(c, item, x, y, size, colour(prop.get("color"), None)),
                      None if still else movement(prop.get("motion", "none"), x, y, order))
        things.append((behind, layer))

    parts += [layer for big, layer in things if big]  # furniture sits behind people
    for order, (person, x) in enumerate(placed):
        parts += person_layers(person, x, seed, order)
    parts += [layer for big, layer in things if not big]
    return canvas.done(), parts


def focus(scene: dict) -> tuple[float, float]:
    """The point the camera moves towards: the first person's face, or the first object."""
    for person in scene.get("people", [])[:1]:
        x = {"left": 250, "center": 540, "right": 830}.get(person.get("place"), 540)
        return x, {"child": 760, "elder": 690}.get(person.get("age"), 670)
    for prop in scene.get("props", [])[:1]:
        return SPOT.get(prop.get("place"), (540, 700))
    return 540, 860

