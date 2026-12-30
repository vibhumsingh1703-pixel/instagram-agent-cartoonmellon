"""Cinematic 3D-style reels: checked AI stills (free Cloudflare allowance) brought to life by a moving camera.

direct() plans and draws the pictures. If anything is missing or fails its check, the story is returned
without pictures and the reel is drawn by the flat 2D renderer instead, so a slot is never missed and an
unchecked picture of a deity is never posted.
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from src import agent, devotion, effects, motion, render, video
from src.characters import DEITIES, LOOKS

W, H, FPS = render.W, render.H, 30
SIZE = (864, 1536)  # what the picture model draws
# The 4b model costs about a tenth of the 9b one, so two reels a day fit the free allowance.
FAST = "@cf/black-forest-labs/flux-2-klein-4b"
STYLE = ("Photoreal cinematic 3D animated feature film still, path traced: soft shadows, ambient occlusion, "
         "subsurface scattering in skin and ears, fine normal-mapped detail in fur, cloth, stone and gold, varied "
         "surface roughness, Fresnel rim light, volumetric light shafts, true reflections and caustics on any water, "
         "warm key light, shallow depth of field, rich realistic background, vertical composition. "
         "No text, no letters, no watermark, no border.")
# Off: switching between two drawn poses reads as the picture changing, not as a person moving.
POSE_SWITCHING = False
MOVES = ("push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down")
EFFECTS = ("petals", "dust", "embers", "rain", "snow", "fireflies", "none")


def _gemini(parts: list[dict], temperature: float) -> dict:
    for attempt in range(4):
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{agent.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": agent.GEMINI_API_KEY},
            json={"contents": [{"role": "user", "parts": parts}],
                  "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}},
            timeout=90,
        )
        if response.status_code not in (429, 500, 502, 503) or attempt == 3:
            break
        time.sleep(20 * (attempt + 1))
    if not response.ok:
        raise RuntimeError(f"Gemini failed (HTTP {response.status_code}).")
    return json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])


def plan(story: dict) -> dict:
    """Turn the narration into a shot list."""
    lines = [s["line"] for s in story["scenes"]]
    kind = {"history": "an episode of Hindu history", "horror": "a spooky Indian folk legend (eerie, never gory)"}.get(
        story.get("genre"), "a Hindu story")
    prompt = (
        f"You direct a short 3D animated film about {kind}. Title: " + story["title"]
        + ". Narration lines in order: " + json.dumps(lines, ensure_ascii=False)
        + ". Return JSON {deity, shots}. deity is whose story this mainly is, one of " + ", ".join(DEITIES)
        + ". shots has exactly one object per narration line: {picture: 25-45 words of English describing only "
        "what is visible: the action, expression, place, light and framing that show THIS line; cast: 0-2 keys of "
        "the people visible, from " + ", ".join(LOOKS) + "; move: one of " + ", ".join(MOVES) + "; effect: one of "
        + ", ".join(EFFECTS) + "; motion: the full-body action the figure performs over three seconds that acts out THIS "
        "line, such as walking forward, sitting down, kneeling, bowing, drawing a bow, running, turning, folding "
        "hands, offering something, in at most 25 words}. people: for each recurring person who has no key in the "
        "list, add {a_short_key: fixed 20-word description of face, age and clothing} and use that key in cast. The first shot is an extreme close-up of a face or a story object that makes the "
        "viewer curious. Alternate close and wide shots. Heroes look strong and confident. Use a key from the list "
        "for every person who has one; describe minor people (crowds, soldiers) inside picture. Choose the right "
        "age and exile or royal form for the moment. From the day Rama leaves Ayodhya until he returns (forest, "
        "Shabari, Hanuman, Lanka war) use rama_exile and lakshmana, never a crown or royal silk, and write that "
        "Sita in exile wears simple cloth. Follow the traditional account; no gore, no injury, no modern "
        "objects, and keep everyone modestly dressed."
    )
    result = _gemini([{"text": prompt}], 0.6)
    shots = result.get("shots") or []
    if len(shots) != len(lines) or not all(str(s.get("picture", "")).strip() for s in shots):
        raise ValueError("The shot list does not match the narration.")
    people = result.get("people") if isinstance(result.get("people"), dict) else {}
    result["looks"] = {**{str(k): str(v)[:300] for k, v in people.items()}, **LOOKS}
    for shot in shots:
        shot["cast"] = [c for c in shot.get("cast") or [] if c in result["looks"]][:2]
        shot["move"] = shot.get("move") if shot.get("move") in MOVES else "push_in"
        shot["effect"] = shot.get("effect") if shot.get("effect") in EFFECTS else "dust"
    result["deity"] = result.get("deity") if result.get("deity") in DEITIES else "rama"
    return result


def paint(prompt: str, model: str, references: list[bytes]) -> bytes:
    account, token = os.environ["CLOUDFLARE_ACCOUNT_ID"], os.environ["CLOUDFLARE_API_TOKEN"]
    fields = [("prompt", (None, prompt[:2000])), ("width", (None, str(SIZE[0]))), ("height", (None, str(SIZE[1]))),
              ("seed", (None, str(random.randrange(1, 10**9))))]
    fields += [(f"input_image_{i}", (f"ref{i}.png", data, "image/png")) for i, data in enumerate(references[:2])]
    response = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}",
                             headers={"Authorization": f"Bearer {token}"}, files=fields, timeout=240)
    if not response.ok:
        raise RuntimeError(f"Picture failed (HTTP {response.status_code}): {response.text[:200]}")
    return base64.b64decode(response.json()["result"]["image"])


def check(image: bytes, expected: str) -> tuple[bool, str, dict]:
    """A second model looks at the picture before it may be posted."""
    small = Image.open(io.BytesIO(image)).convert("RGB")
    small.thumbnail((768, 768))
    buffer = io.BytesIO()
    small.save(buffer, "JPEG", quality=88)
    verdict = _gemini([
        {"text": "You are a strict quality and respect checker for a Hindu devotional channel. The picture should "
                 "show: " + expected + ". Look closely. Return JSON {ok, reason, water_top, light}. water_top: only if open water fills the whole bottom of the picture with no person, animal or object in front of it, the height of its far edge as a fraction from the top (0 to 1), otherwise null. light: [x, y] fractions of the main visible light source or glow, or null. A god described with four or eight arms, or Ravana with ten heads, must have them and that is not a defect. ok is false if there is any of: "
                 "extra, missing or fused limbs or hands; extra or missing heads; a distorted face; text or "
                 "watermark; the same character twice; a wrong skin colour, head, weapon or attribute for a named "
                 "figure; a blade on a gada; a modern object; revealing dress; injury or gore; anything a devotee "
                 "would find disrespectful; or a picture that does not show what was described."},
        {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buffer.getvalue()).decode()}},
    ], 0.0)
    return verdict.get("ok") is True, str(verdict.get("reason", ""))[:200], _hints(verdict)


def _hints(verdict: dict) -> dict:
    """Keep only sensible water and light positions."""
    hints = {}
    water, light = verdict.get("water_top"), verdict.get("light")
    if isinstance(water, (int, float)) and 0.45 <= water <= 0.9:
        hints["water_top"] = float(water)
    if isinstance(light, list) and len(light) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in light):
        hints["light"] = (float(light[0]), float(light[1]))
    return hints


def checked_picture(prompt: str, expected: str, models: tuple[str, ...], references: list[bytes]) -> tuple[bytes, dict] | None:
    for model in models:
        try:
            image = paint(prompt, model, references)
            ok, reason, *hints = check(image, expected)
        except (RuntimeError, ValueError, KeyError, OSError, requests.RequestException) as exc:
            print(f"::warning::Picture attempt failed: {exc}")
            if "daily free allocation" in str(exc):
                raise RuntimeError("Cloudflare's free picture allowance is used up for today.") from exc
            continue
        if ok:
            return image, (hints[0] if hints else {})
        print(f"Picture rejected: {reason}")
    return None


def _reference(image: bytes) -> bytes:
    small = Image.open(io.BytesIO(image)).convert("RGB")
    small.thumbnail((512, 512))
    buffer = io.BytesIO()
    small.save(buffer, "PNG")
    return buffer.getvalue()


def direct(story: dict) -> dict:
    """Add a checked picture to every scene and end on the deity's verse, or leave the story unchanged."""
    if not (os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_API_TOKEN")):
        print("::warning::Cinematic pictures are off: Cloudflare secrets are missing.")
        return story
    try:
        written = story.get("shots")  # a series part comes with its shots already written
        planned = {"shots": written, "deity": "rama", "looks": story["looks"]} if written else plan(story)
        style = story.get("style", STYLE)
        genre = story.get("genre", "mythology")
        mood, verse = DEITIES[planned["deity"]]
        if genre != "mythology":  # history and legends do not end on a deity's verse
            mood, verse = {"history": "heroic", "horror": "solemn"}[genre], ""
        looks = planned.get("looks", LOOKS)
        folder = agent.ROOT / "out/art"
        folder.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir=folder))
        portraits: dict[str, bytes] = {}
        kept = Path(story["portraits"]) if story.get("portraits") else None  # same faces in every part
        # A portrait of each recurring character keeps the same face from shot to shot.
        for key in dict.fromkeys(c for shot in planned["shots"] for c in shot["cast"]):
            saved = (kept or agent.ROOT / "assets/characters") / f"{key}.png"
            if saved.exists():
                portraits[key] = _reference(saved.read_bytes())
                continue
            image = checked_picture(f"Character portrait, waist up, plain soft background: {looks[key]}. {style}",
                                    looks[key], (FAST, FAST), [])
            if image:
                portraits[key] = _reference(image[0])
                (folder / f"portrait-{key}.png").write_bytes(portraits[key])
                if kept:
                    kept.mkdir(parents=True, exist_ok=True)
                    (kept / f"{key}.png").write_bytes(portraits[key])
        shots = list(planned["shots"])
        if verse:
            god = planned["deity"] if planned["deity"] in LOOKS else {"gita": "krishna", "devi": "durga"}[planned["deity"]]
            shots.append({"picture": "majestic darshan, facing the viewer, golden divine light behind",
                          "cast": [god], "move": "push_in", "effect": "petals",
                          "motion": "raises the right hand in blessing, smiles and blinks slowly"})
        paths, spare, seen, poses = [], None, {}, {}
        frightening = (" (A horror film shot: eerie spirits, glowing eyes and frightening faces are intended and are not "
                       "disrespectful or a defect.)" if genre == "horror" else "")
        for i, shot in enumerate(shots):
            cast = "; ".join(looks[c] for c in shot["cast"])
            references = [portraits[c] for c in shot["cast"] if c in portraits]
            prompt = (shot["picture"] + ". " + (f"Characters: {cast}. " if cast else "")
                      + ("Keep each face and costume exactly as in the reference images. " if references else "")
                      + style)
            tries = (FAST, FAST) if written else (FAST, FAST, FAST)
            image = checked_picture(prompt, shot["picture"] + ". " + cast + frightening, tries, references)
            if image:
                path = folder / f"shot{i}.png"
                path.write_bytes(image[0])
                seen[path] = image[1]
                spare = path
                if POSE_SWITCHING:
                    try:
                        later = second_pose(image[0], str(shot.get("motion") or "eyes blink and the head tilts a little"),
                                            shot["picture"] + ". " + cast)
                    except RuntimeError as exc:  # a shot without movement is still a good shot
                        print(f"::warning::No movement for shot {i + 1}: {exc}")
                        later = None
                    if later:
                        poses[path] = folder / f"shot{i}-b.png"
                        poses[path].write_bytes(later)
            elif spare and i not in (0, len(shots) - 1) and paths.count(None) < max(1, len(shots) // 6):
                path = spare  # one weak shot may repeat the one before it
                paths.append(None)
            else:
                raise RuntimeError(f"No acceptable picture for shot {i + 1}.")
            paths.append(path)
        paths = [p for p in paths if p]
        clips = animate_shots(paths, shots, folder)
        scenes = [dict(s) for s in story["scenes"]]
        if verse:
            scenes.append({"line": " ".join(verse.split("\n")), "verse": verse})
        for scene, shot, path in zip(scenes, shots, paths):
            scene.update(image=str(path), move=shot["move"], effect=shot["effect"], **seen.get(path, {}))
            if path in poses:
                scene["pose"] = str(poses[path])
        for i, clip in clips.items():
            scenes[i]["clip"] = str(clip)
        story = {**story, "scenes": scenes, "music": mood,
                 "caption": (story["caption"].rstrip() + "\n\n" + verse).rstrip()}
        print(f"Cinematic pictures ready: {len(paths)} shots for {genre}, {len(clips)} with character movement.")
    except (RuntimeError, ValueError, KeyError, TypeError, OSError, requests.RequestException) as exc:
        print(f"::warning::Cinematic pictures unavailable, using the 2D style: {exc}")
    return story


def second_pose(image: bytes, change: str, expected: str) -> bytes | None:
    """The same shot a moment later, or None if it cannot be drawn safely."""
    prompt = ("Edit the reference image. Keep exactly the same characters, faces, costumes, background, lighting, "
              f"framing and camera. Only change this, by a small amount: {change}. {STYLE}")
    drawn = checked_picture(prompt, expected + ". Moment shown: " + change, (FAST, FAST), [_reference(image)])
    if drawn and motion.alike(Image.open(io.BytesIO(image)), Image.open(io.BytesIO(drawn[0]))):
        return drawn[0]
    return None


def animate_shots(paths: list[Path], shots: list[dict], folder: Path) -> dict[int, Path]:
    """Video clips for as many shots as the free time allows. Only shots with people, the hooks first."""
    clips: dict[int, Path] = {}
    try:
        client = video.connect()
        for i in movement_order(shots[:len(paths)]):
            path, shot = paths[i], shots[i]
            clip = video.animate(client, path, str(shot.get("motion") or "walks forward and blinks"),
                                 folder / f"shot{i}.mp4")
            moments = video.sample(str(clip))
            if not moments:
                continue
            ok, reason, *_ = check(moments, "two moments of one animated shot, side by side (the same character "
                                           "appearing once on each side is expected): " + shot["picture"])
            if ok:
                clips[i] = clip
            else:
                print(f"Clip rejected: {reason}")
    except (video.OutOfTime, RuntimeError, ValueError, KeyError, OSError, requests.RequestException) as exc:
        print(f"::warning::Character movement stopped after {len(clips)} shots: {exc}")
    return clips


def movement_order(shots: list[dict]) -> list[int]:
    """Which shots to animate: none without a person; the opening, then hooks, then the rest."""
    people = [i for i, s in enumerate(shots) if s.get("cast")]
    return sorted(people, key=lambda i: (i != 0, not shots[i].get("hook"), i))


def ready(story: dict) -> bool:
    return all(s.get("image") and Path(s["image"]).exists() for s in story["scenes"])


def camera(move: str, p: float) -> tuple[float, float, float]:
    """Zoom and centre (as fractions of the picture) at eased progress p."""
    zoom, x, y = 1.14, 0.5, 0.48
    if move == "push_in":
        zoom = 1.04 + 0.24 * p
        y = 0.48 - 0.05 * p
    elif move == "pull_out":
        zoom = 1.30 - 0.24 * p
        y = 0.43 + 0.05 * p
    elif move in ("pan_left", "pan_right"):
        zoom = 1.20
        x = 0.5 + (0.08 - 0.16 * p) * (1 if move == "pan_left" else -1)
    elif move in ("tilt_up", "tilt_down"):
        zoom = 1.20
        y = 0.5 + (0.08 - 0.16 * p) * (1 if move == "tilt_up" else -1)
    return zoom, x, y


def frame_of(image: Image.Image, move: str, p: float, t: float) -> Image.Image:
    zoom, x, y = camera(move, p)
    x += 0.004 * math.sin(t * 1.3)  # a slight hand-held float
    y += 0.003 * math.sin(t * 1.9)
    cw, ch = image.width / zoom, image.height / zoom
    left = max(0.0, min(image.width - cw, image.width * x - cw / 2))
    top = max(0.0, min(image.height - ch, image.height * y - ch / 2))
    return image.transform((W, H), Image.Transform.AFFINE, (cw / W, 0, left, 0, ch / H, top), Image.Resampling.BICUBIC)


def jolt(frame: Image.Image, t: float) -> Image.Image:
    """A sudden punch-in, shake and cold flash in the first third of a second of a hook."""
    if t >= 0.35:
        return frame
    k = 1 - t / 0.35
    zoom = 1 + 0.09 * k
    cw, ch = W / zoom, H / zoom
    left = min(W - cw, max(0.0, (W - cw) / 2 + 22 * k * math.sin(t * 95)))
    top = min(H - ch, max(0.0, (H - ch) / 2 + 16 * k * math.cos(t * 77)))
    frame = frame.transform((W, H), Image.Transform.AFFINE, (cw / W, 0, left, 0, ch / H, top), Image.Resampling.BICUBIC)
    if t < 0.12:
        frame = Image.blend(frame, Image.new("RGB", (W, H), (215, 235, 255)), 0.55 * (1 - t / 0.12))
    return frame


OPEN_SECONDS = 2.4


def scariest(scenes: list[dict]) -> str:
    """The most frightening picture to open on: glowing eyes, else a face at a hook. Never the closing twist."""
    later = scenes[1:-1]
    hooks = [s for s in later if s.get("hook")]
    pick = next((s for s in later if "glow" in str(s.get("picture", "")).lower() and "eye" in s["picture"].lower()), None)
    pick = pick or next((s for s in hooks if "face" in str(s.get("picture", "")).lower()), None)
    return (pick or (hooks[len(hooks) // 2] if hooks else scenes[0]))["image"]


def cold_open(scenes: list[dict], video_path: Path, seconds: float = OPEN_SECONDS) -> None:
    """Put a short silent-voiced flash of the scariest moment, with stings, in front of the finished reel."""
    face = load(scariest(scenes))
    shade = _shade()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18",
                                 "-pix_fmt", "yuv420p", str(work / "open.mp4")], stdin=subprocess.PIPE)
        total = round(seconds * FPS)
        for n in range(total):
            t = n / FPS
            zoom = 1.02 + 0.10 * t / seconds + (0.28 if t >= seconds * 0.55 else 0.0)  # snaps close half way
            cw, ch = W / zoom, H / zoom
            frame = face.transform((W, H), Image.Transform.AFFINE,
                                   (cw / W, 0, (W - cw) / 2, 0, ch / H, (H - ch) * 0.3), Image.Resampling.BICUBIC)
            frame = ImageChops.multiply(frame, shade)
            proc.stdin.write(jolt(frame, t if t < seconds * 0.55 else t - seconds * 0.55).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("ffmpeg could not encode the opening.")
        devotion.music("horror", seconds, work / "open.wav", [0.0, seconds * 0.55])
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(work / "open.mp4"), "-i", str(work / "open.wav"),
             "-i", str(video_path), "-filter_complex",
             f"[1:a]volume=1.6,aresample=44100,aformat=channel_layouts=mono,atrim=0:{seconds}[oa];"
             "[2:a]aresample=44100,aformat=channel_layouts=mono[ra];[0:v][oa][2:v][ra]concat=n=2:v=1:a=1[v][a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "7M",
             "-bufsize", "14M", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", str(work / "joined.mp4")], check=True)
        shutil.move(work / "joined.mp4", video_path)


def load(path: str) -> Image.Image:
    return fill(Image.open(path).convert("RGB"))


def fill(image: Image.Image) -> Image.Image:
    """Fill the reel frame and sharpen a little, since the picture is smaller than the video."""
    scale = max(W / image.width, H / image.height)
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    left, top = (image.width - W) // 2, (image.height - H) // 2
    return ImageEnhance.Sharpness(image.crop((left, top, left + W, top + H))).enhance(1.25)


def _speck(kind: str) -> tuple[Image.Image, int, float, float]:
    """One particle sprite, how many, and its sideways and downward speed in pixels per second."""
    colour, size, count, vx, vy = {
        "petals": ((255, 150, 60, 215), (26, 16), 26, 25, 130), "dust": ((255, 225, 170, 130), (9, 9), 55, 12, -18),
        "embers": ((255, 140, 50, 220), (10, 10), 45, 18, -120), "rain": ((200, 215, 255, 120), (3, 48), 130, -60, 1250),
        "snow": ((255, 255, 255, 200), (11, 11), 80, 20, 110), "fireflies": ((210, 255, 130, 230), (12, 12), 30, 15, -8),
    }[kind]
    sprite = Image.new("RGBA", (size[0] + 8, size[1] + 8))
    ImageDraw.Draw(sprite).ellipse((4, 4, 4 + size[0], 4 + size[1]), fill=colour)
    return sprite.filter(ImageFilter.GaussianBlur(1.6)), count, vx, vy


def particles(frame: Image.Image, kind: str, t: float, seed: int) -> None:
    if kind == "none":
        return
    sprite, count, vx, vy = _speck(kind)
    rng = random.Random(seed)
    for _ in range(count):
        depth = rng.uniform(0.45, 1.5)
        x = (rng.uniform(0, W) + vx * t * depth + 22 * math.sin(t * 1.7 + rng.uniform(0, 6))) % W
        y = (rng.uniform(0, H) + vy * t * depth) % H
        piece = sprite.resize((max(2, int(sprite.width * depth)), max(2, int(sprite.height * depth))))
        if kind == "petals":
            piece = piece.rotate(t * 90 * depth + x, expand=True)
        frame.paste(piece, (int(x), int(y)), piece)


def _shade() -> Image.Image:
    """Darker edges and foot so the subject stands out."""
    small = Image.new("L", (108, 192), 255)
    pixels = small.load()
    for y in range(192):
        for x in range(108):
            edge = math.hypot((x - 54) / 76, (y - 90) / 122)
            foot = max(0.0, (y - 128) / 64)
            pixels[x, y] = int(255 * max(0.35, 1 - 0.45 * max(0.0, edge - 0.55) - 0.35 * foot))
    return Image.merge("RGB", [small.resize((W, H), Image.Resampling.BILINEAR)] * 3)


def render_video(scenes: list[dict], title: str, durations: list[float], destination: Path) -> None:
    shade = _shade()
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "19", "-maxrate", "7M", "-bufsize", "14M", "-pix_fmt", "yuv420p", str(destination)], stdin=subprocess.PIPE)
    previous = None
    for index, (scene, seconds) in enumerate(zip(scenes, durations)):
        surface = effects.Surface(load(scene["image"]), scene.get("water_top"), scene.get("light"))
        moving = None
        if scene.get("pose"):
            moving = motion.Poses(surface.picture, effects.Surface(load(scene["pose"])).picture)
        frames = max(1, round(seconds * FPS))
        clip, rate = video.frames(scene["clip"]) if scene.get("clip") else ([], 0.0)
        for n in range(frames):
            t = n / FPS
            posed = moving.at(motion.weight(t)) if moving else None
            picture = surface.water(surface.relight(t, posed), t)
            if clip:  # the model has already moved the figure and the light
                picture = fill(video.moment(clip, rate, t, seconds))
                frame = frame_of(picture, "push_in", 0.25 * render.ease(n / frames), 0.0)
            else:
                frame = frame_of(picture, scene["move"], render.ease(n / frames), t)
            frame = ImageChops.multiply(surface.air(frame, t), shade)
            particles(frame, scene["effect"], t, index)
            if previous is not None and t < 0.2:  # quick dissolve from the last shot
                frame = Image.blend(previous, frame, t / 0.2)
            if scene.get("hook"):
                frame = jolt(frame, t)
            proc.stdin.write(frame.tobytes())
        previous = frame
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg could not encode the video.")
