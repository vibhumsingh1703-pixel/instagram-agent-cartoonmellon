"""Write, voice, animate and publish one Hindi story reel."""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from src import agent, noir, render, stage2d, viral_research
from src.town3d import cast, film, props, score, text, world
from src.trend_research import research_instagram_trends

LEDGER = agent.ROOT / "data/reels.json"
TOPICS = agent.ROOT / "data/topics.json"
OUTPUT = agent.ROOT / "out"
SEQUENCE = ("horror", "town", "science", "trending")  # mythology is paused until its deity art is accurate
TTS_MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts")
# Narrator per reel type: Mako (extended voice library) for In this town, Algenib for facts, Charon for Hindi stories.
VOICES = {"town": "en-us-mako", "science": "Algenib"}
DEFAULT_VOICE = "Charon"
TTS_STYLE = ("A deep-voiced male storyteller: energetic, dramatic and full of emotion, with suspense, "
             "wonder and punchy emphasis that follow the meaning of the line. Brisk pace, with a clear pause between lines.")
TOWN_STYLE = ("A young, lively English narrator telling a viral story: fast, playful and dramatic, leaning into every "
              "surprise, with only very short pauses between lines.")
GENRES = {
    "horror": "a family-friendly Indian village mystery with something magical or monstrous in it (a cursed object, a friendly-scary creature, a secret power) and a chill ending; no gore, no death shown",
    "mythology": "a respectful retelling of a well-known Puranic or epic tale, faithful to the traditional story",
    "town": ("an 'In this town' tale, entirely in English; the title begins with 'In this town'; a bright, colourful "
             "town with one magical rule (magic pills, superpowers, monsters, a magic sword, portals, curses, wishes), "
             "told in first person by Milo, a boy who lives there; name everyone; never mention blocks, plastic, toys, "
             "any game or brand"),
    "science": "a surprising science fact told as a mini story; use only well-established textbook science and no health advice",
    "trending": "a light what-if comedy with a magical twist (a pill, a superpower, a tiny monster, a talking object), inspired by a current harmless trend; no news, politics or real people",
}


# GitHub often starts crons late, so early ones wait for the slot and later ones are backups.
SCHEDULE_SLOTS = {"40 7 * * *": "15:00", "30 8 * * *": "15:00", "30 9 * * *": "15:00",
                  "10 12 * * *": "19:30", "0 13 * * *": "19:30", "55 13 * * *": "19:30",
                  "10 14 * * *": "19:30", "25 14 * * *": "19:30"}
BUILD_SECONDS = 600  # roughly how long writing, voicing and drawing a reel takes


def slot_key(now: datetime, schedule_cron: str | None = None) -> str:
    """Key a run by the time it was due, even when GitHub starts it hours late."""
    clock = SCHEDULE_SLOTS.get(schedule_cron or "")
    day = now.date()
    if clock is None:
        minutes = now.hour * 60 + now.minute
        clock = min(("15:00", "19:30"), key=lambda value: abs(
            minutes - (int(value[:2]) * 60 + int(value[3:]))
        ))
    else:
        minute, hour = (int(v) for v in schedule_cron.split()[:2])
        due = now.astimezone(timezone.utc).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due - now > timedelta(hours=1):
            due -= timedelta(days=1)
        day = due.astimezone(now.tzinfo).date()
    return f"{day.isoformat()}-{clock}"


def wait_seconds(now: datetime, slot: str) -> float:
    """How long an early run should sleep so the reel goes out at its slot."""
    due = datetime.strptime(slot, "%Y-%m-%d-%H:%M").replace(tzinfo=now.tzinfo)
    return max(0.0, (due - now).total_seconds() - BUILD_SECONDS)


def _insight_values(payload: dict) -> dict:
    """Normalize Meta's media-insights response into simple metric/value pairs."""
    values = {}
    for item in payload.get("data", []):
        name = item.get("name")
        if not name:
            continue
        if "total_value" in item:
            value = item["total_value"].get("value")
        else:
            points = item.get("values") or []
            value = points[-1].get("value") if points else None
        if value is not None:
            values[name] = value
    return values


def refresh_scores(ledger: dict) -> None:
    """Refresh public engagement and available Reel Insights for recent posts."""
    for entry in [r for r in ledger["reels"][-20:] if r.get("media_id")]:
        try:
            data = agent.meta_request("GET", entry["media_id"], params={"fields": "like_count,comments_count"})
            entry["likes"] = data.get("like_count", 0)
            entry["comments"] = data.get("comments_count", 0)
            entry["score"] = entry["likes"] + 3 * entry["comments"]
        except (RuntimeError, requests.RequestException) as exc:
            print(f"Could not read engagement for {entry['media_id']}: {type(exc).__name__}")
        try:
            insights = agent.meta_request(
                "GET", f"{entry['media_id']}/insights",
                params={"metric": "views,reach,shares,saved,total_interactions"}
            )
            entry["insights"] = _insight_values(insights)
            entry["insights_checked_at"] = datetime.now(agent.TZ).isoformat()
        except (RuntimeError, requests.RequestException) as exc:
            print(f"Reel Insights unavailable for {entry['media_id']}: {type(exc).__name__}")
        try:
            watch = agent.meta_request(
                "GET", f"{entry['media_id']}/insights",
                params={"metric": "ig_reels_avg_watch_time,ig_reels_video_view_total_time"}
            )
            entry.setdefault("insights", {}).update(_insight_values(watch))
        except (RuntimeError, requests.RequestException) as exc:
            print(f"Watch-time Insights unavailable for {entry['media_id']}: {type(exc).__name__}")


def choose_genre(reels: list[dict]) -> str:
    """Follow the fixed sequence, then start again."""
    if not reels:
        return SEQUENCE[0]
    last = reels[-1]["genre"]
    return SEQUENCE[(SEQUENCE.index(last) + 1) % len(SEQUENCE)]


def next_topic(reels: list[dict], today: str, genre: str) -> dict | None:
    """Return the first planned topic that is still in date and not yet posted."""
    used = {r.get("idea") for r in reels}
    topics = agent.read_json(TOPICS, {"topics": []})["topics"]
    return next((t for t in topics if t["genre"] == genre and t["idea"] not in used and t["until"] >= today), None)


HOOKS = ("HOOKS: one hook at the start is not enough. Write 4 to 5 hooks spread through the whole reel (roughly the "
         "first line, then every 2-3 lines, and one just before the end). Each opens a new question: a surprise, a "
         "broken rule, a secret, a danger or a 'but then...'. The story must answer what it raises; never fake it. "
         'Mark those scenes "hook": true. ')


def town_fields() -> str:
    """What the 3D town needs for every scene."""
    people = "; ".join(f"{key} = {v['name']}, {v['about']}" for key, v in cast.CAST.items())
    return (
        "Also return palette: 6 bright #rrggbb colours for the town's landmark wall and planet, fitting this story. "
        "THE PICTURES MUST SHOW THE SCRIPT: every scene draws exactly what its line says. For every scene also return: "
        "set (" + ", ".join(world.SETS) + "); shot (" + ", ".join(film.SHOTS) + "; never the same twice in a row); "
        "people (0-3 of {who, do, face}; who is one of: " + people + "; do is one of " + ", ".join(cast.ACTIONS)
        + "; face is one of " + ", ".join(cast.FACES) + "); props (0-3 of {item, color, text for a sign, mood "
        "happy/angry/sleepy for creatures, open true for a door or chest that opens}; item is one of "
        + ", ".join(props.ITEMS) + "); pill (a punchy on-screen label of 1-3 words such as THE RULE or DAY 7, on most "
        "scenes, not all); pill_color (" + ", ".join(text.PILLS) + "); bubble (only when a character speaks aloud, "
        "under 8 words); fx (" + ", ".join(film.FX) + "); fx_color; music (" + ", ".join(film.MUSIC) + "); sfx ("
        + ", ".join(film.SFX) + "). Scene 1 uses set planet (no people; give pill and pill2) or aerial, to show the "
        "whole world. Whenever the line says I, my or me, milo is in people. Use at least 4 different sets, include a magical item or creature in at least half the scenes, "
        "and use prop or face shots for reveals. ")


def scene_fields(genre: str) -> str:
    """What the drawing code needs for every scene."""
    if genre == "town":
        return town_fields()
    return (
        "THE PICTURES MUST SHOW THE SCRIPT. Each scene is drawn from your description, so for every line pick the "
        "place where it happens, who is there, what they are doing and feeling, and draw every important thing the "
        "line mentions. Never fill a scene with something the line does not talk about, and make neighbouring scenes "
        "look different. Also return cast: a list of the story's people, each {name, age (" + ", ".join(stage2d.AGES)
        + "), gender (" + ", ".join(stage2d.GENDERS) + "), top and bottom (clothes colour as #rrggbb), hair (#rrggbb)}. "
        "For every scene also return: caption (the same line written in Roman letters, Hinglish); setting (one of "
        + ", ".join(stage2d.SETTINGS) + "); time (" + ", ".join(stage2d.TIMES) + "); camera (" + ", ".join(stage2d.CAMERAS)
        + "; vary it); people (0-2 of {name from cast, pose (" + ", ".join(stage2d.POSES) + "), mood ("
        + ", ".join(stage2d.MOODS) + "), place (left, center, right)}; the person acting comes first); props (1-4 of "
        "{item, place (" + ", ".join(stage2d.PLACES) + "), size (small, medium, large), motion ("
        + ", ".join(stage2d.MOTIONS) + "), color (optional #rrggbb)}). item is one of " + ", ".join(stage2d.ITEMS)
        + ". If something important is not in that list, give it a new item name plus shapes: 4-20 objects "
        "{kind (ellipse, rect, polygon or line), v, color (#rrggbb)} drawn back to front in a box from -100 to 100 "
        "with y pointing down; ellipse v = [cx, cy, radius_x, radius_y], rect v = [x0, y0, x1, y1], polygon and line "
        "v = [x1, y1, x2, y2, ...]. Make such drawings clear and recognisable. ")


def pending_part(reels: list[dict]) -> dict | None:
    """The town reel that ended on PART 2?, if its second half has not been posted."""
    last = next((r for r in reversed(reels) if r.get("genre") == "town"), None)
    return last if last and last.get("part") == 1 and last.get("lines") else None


def story_prompt(genre: str, reels: list[dict], trends: str | None, idea: str | None = None,
                 previous: dict | None = None) -> str:
    best = sorted(reels, key=lambda r: r.get("score", 0), reverse=True)[:3]
    language = "simple English only, with no Hindi" if genre == "town" else "Hindi (Devanagari)"
    size = ("14-17 items, each with line: one short spoken sentence of 4-12 words; 850-1100 characters spoken in total"
            if genre == "town" else
            "10-12 items, each with line: one spoken sentence of 5-12 words; 600-850 characters spoken in total")
    part = ""
    if previous:
        part = ("This is PART 2. Part 1 ended on a cliffhanger; its title was " + json.dumps(previous["title"])
                + " and it said: " + json.dumps(previous["lines"], ensure_ascii=False) + ". Continue from that exact "
                "moment with the same people and rule, open by reminding viewers what happened in one gripping line, "
                "and give a satisfying ending. ")
    elif genre == "town":
        part = "This is part 1 of 2: end on a real cliffhanger that part 2 will resolve. "
    return (
        f"Write one Instagram reel story in {language}: {GENRES[genre]}. Original wording, no copyrighted characters. "
        f"Give every person a fitting proper name. Return JSON: title (max 6 words), caption ({language} hook, one "
        "genuine question about the story, the line 'Story, art and voiceover are AI-assisted', 3-5 relevant "
        f"hashtags), scenes ({size}). " + part + HOOKS + scene_fields(genre)
        + "Follow Instagram monetization and recommendation rules: no engagement bait (never ask to comment a word, "
        "like, share, tag or follow), no clickbait, gore, self-harm, hate, sexual content, real people, medical or "
        "financial claims. Pills and potions in stories are clearly magical, never real medicine. Make the plot, "
        "setting and twists clearly different from earlier ones. Do not repeat these titles: "
        + json.dumps([r["title"] for r in reels[-30:]], ensure_ascii=False)
        + ". Best performing so far: " + json.dumps([r["title"] for r in best], ensure_ascii=False)
        + "\nThe first line must be a scroll-stopping hook of at most 10 words. "
        + ("" if previous else f"Build the story on this planned topic: {idea}. " if idea else
           "Build the story on a theme, season, festival or format that is trending now, using the hints below; "
           "skip hints about news, politics, sport results, brands or real people. ")
        + (f"\nTrend hints (inspiration only):\n{trends}" if trends else "")
    )


def write_story(genre: str, reels: list[dict], trends: str | None, idea: str | None = None,
                previous: dict | None = None) -> dict:
    """Ask for a story, and ask again if it comes back broken or short of hooks."""
    prompt = story_prompt(genre, reels, trends, idea, previous)
    problem = ""
    for draft in range(3):
        story = ask_gemini(prompt + problem)
        try:
            story = validate(story, genre)
            hooks = sum(bool(s.get("hook")) for s in story["scenes"])
            if draft < 2 and hooks < 4:
                raise ValueError(f"Only {hooks} scenes are hooks; write 4 to 5.")
            if draft < 2 and genre == "town" and len(story["scenes"]) < 12:
                raise ValueError("Too few scenes; write 14 to 17.")
            return story
        except ValueError as exc:
            if draft == 2:
                raise
            problem = f"\nYour last draft was rejected: {exc} Fix that."
    raise RuntimeError("No story.")


def ask_gemini(prompt: str) -> dict:
    for attempt in range(5):
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{agent.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": agent.GEMINI_API_KEY},
            json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                  "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0}},
            timeout=90,
        )
        if response.status_code not in (429, 500, 502, 503) or attempt == 4:
            break
        time.sleep(30 * (attempt + 1))
    if not response.ok:
        raise RuntimeError(f"Gemini story generation failed (HTTP {response.status_code}).")
    return json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])


def validate(story: dict, genre: str = "") -> dict:
    scenes = story.get("scenes") or []
    if not (story.get("title") and story.get("caption") and 4 <= len(scenes) <= 20):
        raise ValueError("Story is incomplete.")
    for scene in scenes:
        if not str(scene.get("line", "")).strip():
            raise ValueError("A scene has no line.")
        for text in ("line", "caption"):
            if scene.get(text):
                scene[text] = re.sub(r"(?i)block[ _-]?(boy|girl)", lambda m: "Milo" if m[1].lower() == "boy" else "Ruby",
                                     str(scene[text]))
        if genre == "town":
            continue
        if scene.get("background") not in render.BACKGROUNDS:
            scene["background"] = "village_night"
        for key, allowed in (("who", noir.PEOPLE), ("time", noir.TIMES), ("plate", noir.PLATES)):
            if scene.get(key) not in allowed:
                scene.pop(key, None)
        if scene.get("shot") not in noir.SHOTS:
            scene["shot"] = "house"
        scene["characters"] = [c for c in scene.get("characters", []) if c in render.CHARACTERS][:2] or ["man"]
    if genre == "town":
        story["scenes"] = scenes = [film.normalize(scene) for scene in scenes]
    named = {str(p.get("name")): p for p in story.get("cast") or [] if isinstance(p, dict)}
    for scene in scenes:
        if "setting" not in scene:
            continue
        people = [p for p in scene.get("people") or [] if isinstance(p, dict)]
        scene["people"] = [{**named.get(str(p.get("name")), {}), **p} for p in people]
        for person in scene["people"]:  # an unknown age or gender must not stop the drawing
            if person.get("age") not in stage2d.AGES:
                person["age"] = "adult"
        scene["props"] = [p for p in scene.get("props") or [] if isinstance(p, dict)]
    if sum(len(s["line"]) for s in scenes) > (1500 if genre == "town" else 1100):
        raise ValueError("Story is too long.")
    return story


def speak(text: str, destination: Path, model: str, voice: str) -> float:
    """Voice one line with a prebuilt Gemini voice and return its length."""
    for attempt in range(6):
        response = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/interactions",
            headers={"x-goog-api-key": agent.GEMINI_API_KEY},
            json={"model": model,
                  "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                                                           "annotations": [{"type": "speech_metadata",
                                                           "style": TOWN_STYLE if voice in ("en-us-mako", "Puck") else TTS_STYLE}]}]}],
                  "response_format": {"type": "audio"},
                  "generation_config": {"speech_config": [{"voice": voice}]}},
            timeout=180,
        )
        if response.ok or attempt == 5 or "per day" in response.text:
            break
        time.sleep(20 * (attempt + 1))
    print(f"Voice model: {model}")
    if not response.ok:
        raise RuntimeError(f"Gemini voice failed (HTTP {response.status_code}): {response.text[:400]}")
    audio = [c["data"] for step in response.json().get("steps", []) for c in step.get("content", []) if c.get("data")]
    if not audio:
        raise RuntimeError("Gemini voice returned no audio.")
    destination.write_bytes(base64.b64decode(audio[-1]))
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                            str(destination)], capture_output=True, text=True, check=True)
    return float(probe.stdout)


def scene_durations(lines: list[str], total: float, pauses: list[float]) -> list[float]:
    """Cut one narration into scenes at the pause nearest to where each line should end."""
    size = sum(len(line) for line in lines)
    cuts, done = [0.0], 0
    for line in lines[:-1]:
        done += len(line)
        expected = total * done / size
        near = [p for p in pauses if abs(p - expected) < 1.5 and p > cuts[-1] + 0.8]
        cut = min(near, key=lambda p: abs(p - expected)) if near else max(expected, cuts[-1] + 0.8)
        cuts.append(cut)
    cuts.append(max(total + 0.6, cuts[-1] + 0.8))
    return [b - a for a, b in zip(cuts, cuts[1:])]


def find_pauses(audio: Path) -> list[float]:
    log = subprocess.run(["ffmpeg", "-i", str(audio), "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    starts = [float(v) for v in re.findall(r"silence_start: ([0-9.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: ([0-9.]+)", log)]
    return [(a + b) / 2 for a, b in zip(starts, ends)]


def find_silences(audio: Path) -> list[tuple[float, float]]:
    log = subprocess.run(["ffmpeg", "-i", str(audio), "-af", "silencedetect=noise=-35dB:d=0.12", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    starts = [float(v) for v in re.findall(r"silence_start: ([0-9.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: ([0-9.]+)", log)]
    return list(zip(starts, ends))


def voiced_spans(start: float, end: float, silences: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The parts of a stretch of narration where somebody is speaking."""
    spans, at = [], start
    for a, b in silences:
        if b <= at or a >= end:
            continue
        if a > at:
            spans.append((at, a))
        at = max(at, b)
    if at < end:
        spans.append((at, end))
    return spans


def align_scenes(lines: list[str], total: float, silences: list[tuple[float, float]]) -> list[float]:
    """Scene lengths for one narration: pick, in order, the pauses that best fit the amount of speech per line."""
    spoken = voiced_spans(0.0, total, silences)
    speech = sum(b - a for a, b in spoken) or total
    size = sum(len(line) for line in lines) or 1

    def moment(share: float) -> float:  # when this share of the speech has been said
        left = share * speech
        for a, b in spoken:
            if left <= b - a:
                return a + left
            left -= b - a
        return total

    expected, done = [], 0
    for line in lines[:-1]:
        done += len(line)
        expected.append(moment(done / size))
    # candidates: every pause (longer ones are likelier line breaks), or the estimate itself at a cost
    best = {0.0: (0.0, [])}
    for target in expected:
        choices = [(b - 0.06, -1.5 * min(b - a, 0.6)) for a, b in silences if abs(b - target) < 3.0 and 0 < a]
        choices.append((target, 1.5))
        step = {}
        for cut, bonus in choices:
            options = [(cost + (cut - target) ** 2 + bonus, path) for last, (cost, path) in best.items()
                       if cut > last + 0.6]
            if options:
                cost, path = min(options, key=lambda o: o[0])
                step[cut] = (cost, [*path, cut])
        if not step:
            cut = max(best) + 0.7
            step = {cut: (best[max(best)][0], [*best[max(best)][1], cut])}
        best = step
    cuts = [0.0, *min(best.values(), key=lambda v: v[0])[1]]
    cuts.append(max(total + 0.6, cuts[-1] + 0.8))
    return [b - a for a, b in zip(cuts, cuts[1:])]


def word_timings(lines: list[str], durations: list[float], silences: list[tuple[float, float]]) -> list[list]:
    """(word, start, end) for every caption, relative to its own scene."""
    result, start = [], 0.0
    for line, duration in zip(lines, durations):
        words = film.spoken_words(line)
        spans = voiced_spans(start, start + duration, silences) or [(start, start + duration)]
        speech = sum(b - a for a, b in spans)
        weights = [len(w) + 2 for w in words]
        total, said, timed = sum(weights) or 1, 0.0, []
        for word, weight in zip(words, weights):
            left = speech * said / total
            for a, b in spans:
                if left < b - a:
                    break
                left -= b - a
            said += weight
            timed.append((word, max(0.0, a + left - start), max(0.0, a + left - start) + speech * weight / total))
        result.append(timed)
        start += duration
    return result


def narrate(lines: list[str], work: Path, genre: str) -> tuple[list[Path], list[float]]:
    """Prefer Gemini TTS, then use offline eSpeak so free-tier quotas cannot block publishing."""
    voice = work / "voice.wav"
    name = VOICES.get(genre, DEFAULT_VOICE)
    for model in TTS_MODELS:
        try:
            # the older backup model has no extended voices
            chosen = "Puck" if name == "en-us-mako" and "2.5" in model else name
            total = speak("\n\n".join(lines), voice, model, chosen)
            print(f"Narrator: {chosen}")
            return [voice], scene_durations(lines, total, find_pauses(voice))
        except RuntimeError as exc:
            print(f"{model} unavailable, trying the next voice option: {exc}")

    # eSpeak NG is installed on the GitHub runner; it needs no API key or paid service.
    lang = "hi" if any(re.search(r"[\u0900-\u097F]", line) for line in lines) else "en-us"
    voices, durations = [], []
    for index, line in enumerate(lines):
        path = work / f"offline-voice-{index}.wav"
        subprocess.run(
            ["espeak-ng", "-v", lang, "-s", "158", "-a", "165", "-w", str(path), line],
            check=True, capture_output=True, text=True,
        )
        voices.append(path)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        )
        durations.append(float(probe.stdout) + 0.25)
    return voices, durations


def genre_of(story: dict) -> str:
    return story.get("genre", "horror")


def build(story: dict, destination: Path, voiced: bool) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if voiced:
            voices, durations = narrate([s["line"] for s in story["scenes"]], work, genre_of(story))
        else:
            voices, durations = [], [max(2.2, len(s["line"]) / 13) for s in story["scenes"]]
        if genre_of(story) == "town":
            lines = [s["line"] for s in story["scenes"]]
            words = None
            if len(voices) == 1:  # one narration: cut and caption it by its own pauses
                silences = find_silences(voices[0])
                durations = align_scenes(lines, sum(durations) - 0.6, silences)
                words = word_timings(lines, durations, silences)
            film.render_video(story, durations, work / "video.mp4", words)
            score.soundtrack(story["scenes"], durations, work / "bed.wav")
        else:  # every other story uses the flat 2D night style
            noir.render_video(story["scenes"], story["title"], durations, work / "video.mp4", story.get("number", 1))
            render.sound_bed(durations, work / "bed.wav")
        command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(work / "video.mp4"), "-i", str(work / "bed.wav")]
        filters, labels, start = [], "[1:a]", 0.0
        for i, voice in enumerate(voices):
            command += ["-i", str(voice)]
            filters.append(f"[{i + 2}:a]adelay={int(start * 1000)}:all=1[a{i}]")
            labels += f"[a{i}]"
            start += durations[i]
        if voices:
            filters.append(f"{labels}amix=inputs={len(voices) + 1}:normalize=0,alimiter=limit=0.95[out]")
            command += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]"]
        command += ["-c:v", "copy", "-c:a", "aac", "-ar", "44100", "-b:a", "128k", "-shortest",
                    "-movflags", "+faststart", str(destination)]
        subprocess.run(command, check=True)


def publish(user_id: str, caption: str, video: Path, dry_run: bool) -> str:
    """Upload straight to Meta (resumable upload), so no public hosting is needed."""
    for attempt in range(3):  # Meta sometimes fails a good upload; a fresh container usually works
        container = agent.meta_request("POST", f"{user_id}/media", data={
            "media_type": "REELS", "upload_type": "resumable", "caption": caption, "thumb_offset": "500"})["id"]
        upload = requests.post(
            f"https://rupload.facebook.com/ig-api-upload/{agent.GRAPH_VERSION}/{container}",
            headers={"Authorization": f"OAuth {agent.INSTAGRAM_ACCESS_TOKEN}", "offset": "0",
                     "file_size": str(video.stat().st_size)},
            data=video.read_bytes(), timeout=300,
        )
        if upload.ok:
            break
        if attempt == 2:
            raise RuntimeError(f"Reel upload failed (HTTP {upload.status_code}): {upload.text[:300]}")
        print(f"Upload failed (HTTP {upload.status_code}); trying again.")
        time.sleep(30)
    for _ in range(40):
        status = agent.meta_request("GET", container, params={"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            break
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram rejected the video: {status}.")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram did not finish processing the video.")
    if dry_run:
        return container
    return agent.meta_request("POST", f"{user_id}/media_publish", data={"creation_id": container})["id"]


def main() -> None:
    dry_run = os.getenv("DRY_RUN", "").lower() == "true"
    agent.require_secrets()
    user_id = agent.resolve_instagram_user_id()
    now = datetime.now(agent.TZ)
    cron = os.getenv("SCHEDULE_CRON", "").strip()
    slot = slot_key(now, cron or None)
    if cron and not dry_run and wait_seconds(now, slot):
        print(f"Waiting for the {slot} slot.")
        time.sleep(wait_seconds(now, slot))
        subprocess.run(["git", "pull", "--rebase", "origin", agent.BRANCH], cwd=agent.ROOT, check=True)
        sys.stdout.flush()  # start again so the newest code draws this reel
        os.execv(sys.executable, [sys.executable, "-m", "src.reel"])
    ledger = agent.read_json(LEDGER, {"reels": []})
    if not dry_run and any(r["slot"] == slot for r in ledger["reels"]):
        print(f"Already posted for {slot}; skipping.")
        return
    refresh_scores(ledger)
    genre = (os.getenv("GENRE") if dry_run else "") or choose_genre(ledger["reels"])
    previous = pending_part(ledger["reels"]) if genre == "town" else None
    topic = None if previous else next_topic(ledger["reels"], now.date().isoformat(), genre)
    idea = topic["idea"] if topic else None
    brief = f"{idea}. Use this exact first line: {topic['hook']}" if topic and topic.get("hook") else idea
    trends = (research_instagram_trends() or "") + viral_research.research(user_id, genre)
    story = write_story(genre, ledger["reels"], trends or None, brief, previous)
    story["genre"], story["number"] = genre, len(ledger["reels"]) + 1
    story["part"] = 2 if previous else 1
    for scene in story["scenes"]:  # the run log shows what each line was drawn as
        print(json.dumps({k: v for k, v in scene.items() if k not in ("characters", "background")}, ensure_ascii=False))
    OUTPUT.mkdir(exist_ok=True)
    video = OUTPUT / "reel.mp4"
    build(story, video, voiced=True)
    media_id = publish(user_id, story["caption"], video, dry_run)
    print(json.dumps({"genre": genre, "title": story["title"], "dry_run": dry_run}, ensure_ascii=False))
    if dry_run:
        return
    entry = {"slot": slot, "genre": genre, "idea": idea, "title": story["title"], "media_id": media_id, "score": 0,
             "published_at": now.isoformat()}
    if genre == "town":
        entry.update(part=story["part"], lines=[s["line"] for s in story["scenes"]])
    ledger["reels"].append(entry)
    agent.write_json(LEDGER, ledger)
    subprocess.run(["git", "add", "data/reels.json"], cwd=agent.ROOT, check=True)
    subprocess.run(["git", "-c", "user.name=github-actions[bot]", "-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                    "commit", "-m", f"Record reel {slot}"], cwd=agent.ROOT, check=True)
    subprocess.run(["git", "pull", "--rebase", "origin", agent.BRANCH], cwd=agent.ROOT, check=True)
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=agent.ROOT, check=True)


if __name__ == "__main__":
    main()
