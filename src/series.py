"""Horror series told in parts: one part each evening, with the same faces from part to part."""
from __future__ import annotations

import json

import requests

from src import agent, cinema

FOLDER = agent.ROOT / "data/series"
STYLE = ("Photoreal cinematic horror film still, lifelike skin with pores and sweat, path traced: soft shadows, "
         "ambient occlusion, subsurface scattering, normal-mapped detail in cloth, mud walls and stone, varied surface "
         "roughness, Fresnel rim light, volumetric moonlight and firelight, true reflections and caustics on water, "
         "Indian village, deep shadows with teal night and amber flame, shallow depth of field, vertical composition. "
         "Rich black, dark teal, earthy brown and warm amber grade, subtle film grain and drifting particles, not cartoon, "
         "no plastic skin, no heavy glow. No gore, no wounds, no blood. No text, no letters, no watermark, no border.")


CAST = FOLDER / "cast"  # the channel's permanent characters and their portraits


def cast() -> dict:
    return json.loads((CAST / "cast.json").read_text(encoding="utf-8"))


def load(name: str) -> dict:
    return json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))


def next_part(reels: list[dict]) -> str:
    """The first part not yet posted, as 'series:<name>:<number>', or 'series:new'."""
    used = {r.get("idea") for r in reels}
    for path in sorted(FOLDER.glob("s*.json")):
        for number in range(1, len(load(path.stem)["parts"]) + 1):
            if f"series:{path.stem}:{number}" not in used:
                return f"series:{path.stem}:{number}"
    return "series:new"


def check_series(data: dict) -> dict:
    parts, looks = data.get("parts") or [], cast()
    data["looks"] = looks  # nobody new is ever introduced
    if not (data.get("title") and 3 <= len(parts) <= 4):
        raise ValueError("The series is incomplete.")
    for part in parts:
        scenes = part.get("scenes") or []
        if not (part.get("caption") and 14 <= len(scenes) <= 22):
            raise ValueError("A part has the wrong number of shots.")
        if sum(bool(s.get("hook")) for s in scenes) < 5:
            raise ValueError("A part has fewer than five hooks.")
        if not 700 <= sum(len(str(s.get("line", ""))) for s in scenes) <= 1700:
            raise ValueError("A part is too short or too long.")
        for scene in scenes:
            if not (str(scene.get("line", "")).strip() and str(scene.get("picture", "")).strip()):
                raise ValueError("A shot is missing its line or picture.")
            scene["cast"] = [c for c in scene.get("cast") or [] if c in looks][:2]
            scene["move"] = scene.get("move") if scene.get("move") in cinema.MOVES else "push_in"
            scene["effect"] = scene.get("effect") if scene.get("effect") in cinema.EFFECTS else "dust"
    return data


def write_new(reels: list[dict]) -> str:
    """Ask the story model for the next series and save it."""
    example = load("s01")
    titles = [load(p.stem)["title"] for p in sorted(FOLDER.glob("s*.json"))]
    prompt = (
        "Write a new, original Hindi horror series inspired by Indian village folklore, in Devanagari, as JSON with "
        "exactly the same structure as the example. 3 or 4 parts, 17 or 18 shots per part, each spoken line one "
        "sentence of 40-75 characters. Every part opens with a hook, has at least 6 shots marked hook=true spread "
        "through it (a new shock, clue or twist about every 12 seconds) and ends on a cliffhanger that names the next "
        "part; the last part resolves it with a final twist. Each picture (English, 20-35 words) must show exactly "
        "what its line says, and motion is the body action over three seconds. looks fixes each recurring person's "
        "face and clothing; cast lists at most two of those keys. No gore, death shown, harm to children, self-harm, "
        "black-magic instructions, religion or community blamed, or real people. "
        "Each part's caption is in ENGLISH: a curiosity question, the series name and part number, two short lines "
        "using search words such as Hindi horror story and Indian village ghost story, the AI disclosure and exactly "
        "five hashtags including #RaatKeKisse. THE CAST IS FIXED: the only people in any line or picture are the ones in this list, with these exact faces "
        "and clothes; never add, rename or redesign a person (spirits are played by these same faces or stay unseen): "
        + json.dumps(cast(), ensure_ascii=False) + ". The first line of every part is a short, bold, frightening "
        "statement of immediate danger, pictured as the most frightening close-up of that part. Reveal gradually, give "
        "a new clue every few seconds and let the last part's ending echo the first image. Do not reuse these stories: "
        + json.dumps(titles, ensure_ascii=False) + "\nExample (structure and quality only):\n"
        + json.dumps({**example, "parts": example["parts"][:1]}, ensure_ascii=False)
    )
    for _ in range(3):
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{agent.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": agent.GEMINI_API_KEY},
            json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                  "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}},
            timeout=240,
        )
        try:
            response.raise_for_status()
            data = check_series(json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"]))
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
            print(f"::warning::New series rejected: {exc}")
            continue
        name = f"s{len(titles) + 1:02d}"
        data["id"] = name
        (FOLDER / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return f"series:{name}:1"
    raise RuntimeError("No usable new series.")


def story(idea: str, reels: list[dict]) -> dict:
    """The part to post, ready for the picture director."""
    if idea == "series:new":
        idea = write_new(reels)
    _, name, number = idea.split(":")
    data = load(name)
    part = data["parts"][int(number) - 1]
    return {"genre": "horror", "idea": idea, "title": f"{data['title']} भाग {number}", "caption": part["caption"],
            "scenes": [{"line": s["line"], "hook": bool(s.get("hook")), "picture": s["picture"]} for s in part["scenes"]],
            "shots": part["scenes"], "looks": cast(), "style": STYLE, "portraits": str(CAST)}
