"""Write, voice, animate and publish one Hindi story reel."""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from src import agent, cinema, devotion, noir, render, stage2d, toy3d, viral_research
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
GENRES = {
    "horror": "a family-friendly Indian village mystery with a chill ending; no gore, no death shown",
    "mythology": "a respectful retelling of a well-known Puranic or epic tale, faithful to the traditional story",
    "town": "an 'In this town' tale, entirely in English; the first line and the title begin with 'In this town'; it is about a snowy little town with one strange rule, told by a boy called Milo who lives there, with his friend Ruby, the neighbour Mr. Hale or Grandpa Otis when the story needs them; always call people by these names (in the story, hero is Milo, friend is Ruby, adult is Mr. Hale, elder is Grandpa Otis); never mention blocks, plastic, toys, any game or brand",
    "science": "a surprising science fact told as a mini story; use only well-established textbook science and no health advice",
    "trending": "a light everyday what-if or relatable comedy inspired by a current harmless trend; no news, politics or real people",
}


# GitHub often starts crons late, so early ones wait for the slot and later ones are backups.
SCHEDULE_SLOTS = {"40 7 * * *": "15:00", "30 8 * * *": "15:00", "30 9 * * *": "15:00",
                  "10 12 * * *": "19:30", "0 13 * * *": "19:30", "55 13 * * *": "19:30",
                  "10 14 * * *": "19:30", "25 14 * * *": "19:30"}
BUILD_SECONDS = 2400  # roughly how long writing, voicing and drawing a reel takes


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


HANUMAN = ("Hanuman", "हनुमान")  # these reels are uploaded by hand, with Instagram music


def is_manual(idea: str | None) -> bool:
    return any(term in (idea or "") for term in HANUMAN)


def record(ledger: dict, entry: dict) -> None:
    """Add a reel to the posting record and push it, so no later run repeats it."""
    ledger["reels"].append(entry)
    agent.write_json(LEDGER, ledger)
    subprocess.run(["git", "add", "data/reels.json", "data/series"], cwd=agent.ROOT, check=True)
    subprocess.run(["git", "-c", "user.name=github-actions[bot]", "-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                    "commit", "-m", f"Record reel {entry['slot']}"], cwd=agent.ROOT, check=True)
    subprocess.run(["git", "pull", "--rebase", "origin", agent.BRANCH], cwd=agent.ROOT, check=True)
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=agent.ROOT, check=True)


def next_topic(reels: list[dict], today: str, genre: str, skip_manual: bool = False) -> dict | None:
    """Return the first planned topic that is still in date and not yet posted."""
    used = {r.get("idea") for r in reels}
    topics = agent.read_json(TOPICS, {"topics": []})["topics"]
    return next((t for t in topics if t["genre"] == genre and t["idea"] not in used and t["until"] >= today
                 and not (skip_manual and is_manual(t["idea"]))), None)


def scene_fields(genre: str) -> str:
    """What the drawing code needs for every scene."""
    if genre == "town":
        return ("For every scene also return: stage (" + ", ".join(toy3d.STAGES) + "; use at least two); shot ("
                + ", ".join(toy3d.SHOTS) + "; never the same twice in a row, and the first is close); people (1-2 of "
                + ", ".join(toy3d.CAST) + "; hero is the narrator and comes first; include friend, adult or elder "
                "whenever the story involves someone else, so most scenes show two people); mood ("
                + ", ".join(toy3d.MOODS) + "); action (" + ", ".join(toy3d.ACTIONS) + "). THE PICTURES MUST SHOW THE "
                "SCRIPT: pick the stage where the line happens, the action it describes, and give props (1-3 of {item, "
                "place (" + ", ".join(toy3d.PLACES) + "), motion (" + ", ".join(toy3d.PROP_MOTIONS) + "), color "
                "(optional #rrggbb)}) for the things the line mentions. item is one of " + ", ".join(toy3d.ITEMS)
                + ". If something important is not listed, give it a new item name plus blocks: 2-12 boxes {v: [x, y, z, "
                "width, height, depth], color} with y up from the floor, the whole object about 2 units big. ")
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


def write_story(genre: str, reels: list[dict], trends: str | None, idea: str | None = None) -> dict:
    best = sorted(reels, key=lambda r: r.get("score", 0), reverse=True)[:3]
    language = "simple English only, with no Hindi" if genre == "town" else "Hindi (Devanagari)"
    prompt = (
        f"Write one standalone Instagram reel story in {language}: {GENRES[genre]}. Original wording, no "
        f"copyrighted characters. Give every person in the story a fitting proper name. Return JSON: title (max 6 words), caption ({language} hook, one genuine question about the story, "
        "the line 'Story, art and voiceover are AI-assisted', 3-5 relevant hashtags), scenes (6-7 items, each with line: one spoken sentence "
        f"of 6-14 words). The first line is a strong hook and the last is the twist. "
        + scene_fields(genre) +
        "Follow Instagram monetization and recommendation rules: no engagement bait (never ask to comment a word, like, "
        "share, tag or follow), no clickbait, gore, self-harm, hate, sexual content, real people, medical or financial "
        "claims. Make the plot, setting and twist clearly different from earlier ones. Total spoken text under 480 characters. Do not repeat these titles: "
        + json.dumps([r["title"] for r in reels[-30:]], ensure_ascii=False)
        + ". Best performing so far: " + json.dumps([r["title"] for r in best], ensure_ascii=False)
        + "\nThe first line must be a scroll-stopping hook of at most 10 words that opens a curiosity gap the story "
        "really answers. "
        + (f"Build the story on this planned topic: {idea}. " if idea else
           "Build the story on a theme, season, festival or format that is trending now, using the hints below; "
           "skip hints about news, politics, sport results, brands or real people. ")
        + (f"\nTrend hints (inspiration only):\n{trends}" if trends else "")
    )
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
    return validate(json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"]))


def validate(story: dict) -> dict:
    scenes = story.get("scenes") or []
    if not (story.get("title") and story.get("caption") and 4 <= len(scenes) <= 9):
        raise ValueError("Story is incomplete.")
    for scene in scenes:
        if not str(scene.get("line", "")).strip():
            raise ValueError("A scene has no line.")
        for text in ("line", "caption"):
            if scene.get(text):
                scene[text] = re.sub(r"(?i)block[ _-]?(boy|girl)", lambda m: "Milo" if m[1].lower() == "boy" else "Ruby",
                                     str(scene[text]))
        if scene.get("background") not in render.BACKGROUNDS:
            scene["background"] = "village_night"
        for key, allowed in (("who", noir.PEOPLE), ("time", noir.TIMES), ("plate", noir.PLATES)):
            if scene.get(key) not in allowed:
                scene.pop(key, None)
        if story.get("genre") == "town" or "stage" in scene:
            for key, allowed in (("stage", toy3d.STAGES), ("mood", toy3d.MOODS), ("action", toy3d.ACTIONS)):
                if scene.get(key) not in allowed:
                    scene[key] = allowed[0]
            scene["people"] = [c for c in scene.get("people", []) if c in toy3d.CAST][:2] or ["hero"]
            if story.get("genre") == "town" and scene.get("shot") not in toy3d.SHOTS:
                scene["shot"] = "medium"
        if "stage" not in scene and scene.get("shot") not in noir.SHOTS:
            scene["shot"] = "house"
        scene["characters"] = [c for c in scene.get("characters", []) if c in render.CHARACTERS][:2] or ["man"]
    cast = {str(p.get("name")): p for p in story.get("cast") or [] if isinstance(p, dict)}
    for scene in scenes:
        if "setting" not in scene:
            continue
        people = [p for p in scene.get("people") or [] if isinstance(p, dict)]
        scene["people"] = [{**cast.get(str(p.get("name")), {}), **p} for p in people]
        for person in scene["people"]:  # an unknown age or gender must not stop the drawing
            if person.get("age") not in stage2d.AGES:
                person["age"] = "adult"
        scene["props"] = [p for p in scene.get("props") or [] if isinstance(p, dict)]
    if sum(len(s["line"]) for s in scenes) > 700:
        raise ValueError("Story is too long.")
    return story


# slower and more hushed than the other reels
HORROR_STYLE = ("A deep-voiced male horror storyteller: hushed, slow and tense, with real fear and suspense, "
                "a clear pause between lines and a sharp rise on every shocking moment.")


def speak(text: str, destination: Path, model: str, voice: str, style: str = TTS_STYLE) -> float:
    """Voice one line with a prebuilt Gemini voice and return its length."""
    for attempt in range(6):
        response = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/interactions",
            headers={"x-goog-api-key": agent.GEMINI_API_KEY},
            json={"model": model,
                  "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                                                           "annotations": [{"type": "speech_metadata", "style": style}]}]}],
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


def narrate(lines: list[str], work: Path, genre: str) -> tuple[list[Path], list[float]]:
    """Prefer Gemini TTS, then use offline eSpeak so free-tier quotas cannot block publishing."""
    voice = work / "voice.wav"
    name = VOICES.get(genre, DEFAULT_VOICE)
    for model in TTS_MODELS:
        try:
            # the older backup model has no extended voices
            chosen = "Puck" if name == "en-us-mako" and "2.5" in model else name
            extra = {"style": HORROR_STYLE} if genre == "horror" else {}
            total = speak("\n\n".join(lines), voice, model, chosen, **extra)
            print(f"Narrator: {chosen}")
            return [voice], scene_durations(lines, total, find_pauses(voice))
        except (RuntimeError, requests.RequestException) as exc:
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
    if story.get("prebuilt"):
        shutil.copy(story["prebuilt"], destination)
        return
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if voiced:
            voices, durations = narrate([s["line"] for s in story["scenes"]], work, genre_of(story))
        else:
            voices, durations = [], [max(2.2, len(s["line"]) / 13) for s in story["scenes"]]
        cinematic = cinema.ready(story)
        if cinematic:
            try:
                cinema.render_video(story["scenes"], story["title"], durations, work / "video.mp4")
            except Exception as exc:  # never miss a slot over character movement
                print(f"::warning::Movement failed, rendering without it: {exc}")
                still = [{k: v for k, v in s.items() if k != "pose"} for s in story["scenes"]]
                cinema.render_video(still, story["title"], durations, work / "video.mp4")
        elif genre_of(story) == "town":
            toy3d.render_video(story["scenes"], story["title"], durations, work / "video.mp4", story.get("number", 1))
        else:  # every other story uses the flat 2D night style
            noir.render_video(story["scenes"], story["title"], durations, work / "video.mp4", story.get("number", 1))
        if not cinematic:
            render.sound_bed(durations, work / "bed.wav")
        else:
            accents = [sum(durations[:i]) for i, s in enumerate(story["scenes"]) if s.get("hook")]
            mood = "horror" if story.get("genre") == "horror" else story.get("music", "devotional")
            devotion.music(mood, sum(durations), work / "bed.wav", accents)
        command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(work / "video.mp4"), "-i", str(work / "bed.wav")]
        filters, labels, start = [], "[1:a]", 0.0
        for i, voice in enumerate(voices):
            command += ["-i", str(voice)]
            filters.append(f"[{i + 2}:a]adelay={int(start * 1000)}:all=1[a{i}]")
            labels += f"[a{i}]"
            start += durations[i]
        if voices:
            filters.append(f"{labels}amix=inputs={len(voices) + 1}:normalize=0[out]")
            command += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]"]
        command += ["-c:v", "copy", "-c:a", "aac", "-ar", "44100", "-b:a", "128k", "-shortest",
                    "-movflags", "+faststart", str(destination)]
        subprocess.run(command, check=True)
        if cinematic and story.get("genre") == "horror" and accents:
            try:
                cinema.cold_open(story["scenes"], destination)
            except Exception as exc:  # the reel is complete without it
                print(f"::warning::No cold open: {exc}")


def host(video: Path) -> str:
    """Put the video on a throwaway branch of this public repository and return its web link."""
    def git(*args: str, data: str | None = None) -> str:
        who = {"GIT_AUTHOR_NAME": "github-actions[bot]", "GIT_COMMITTER_NAME": "github-actions[bot]",
               "GIT_AUTHOR_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
               "GIT_COMMITTER_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com"}
        return subprocess.run(["git", *args], cwd=agent.ROOT, input=data, capture_output=True, text=True,
                              check=True, env={**os.environ, **who}).stdout.strip()

    blob = git("hash-object", "-w", str(video))
    tree = git("mktree", data=f"100644 blob {blob}\treel.mp4\n")
    commit = git("commit-tree", tree, "-m", "Video waiting to be posted")
    git("push", "-qf", "origin", f"{commit}:refs/heads/outbox")
    return f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{commit}/reel.mp4"


def publish(user_id: str, caption: str, video: Path, dry_run: bool) -> str:
    """Upload straight to Meta; if it refuses the upload, let it fetch the video by web link instead."""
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
        if attempt == 2:  # longer videos are often refused this way but accepted by link
            if not os.getenv("GITHUB_REPOSITORY"):
                raise RuntimeError(f"Reel upload failed (HTTP {upload.status_code}): {upload.text[:300]}")
            print("Direct upload refused; asking Instagram to fetch the video by link.")
            container = agent.meta_request("POST", f"{user_id}/media", data={
                "media_type": "REELS", "video_url": host(video), "caption": caption, "thumb_offset": "500"})["id"]
            break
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
        now = datetime.now(agent.TZ)
    ledger = agent.read_json(LEDGER, {"reels": []})
    if not dry_run and any(r["slot"] == slot for r in ledger["reels"]):
        print(f"Already posted for {slot}; skipping.")
        return
    refresh_scores(ledger)
    genre = (os.getenv("GENRE") if dry_run else "") or choose_genre(ledger["reels"])
    packed = any(r["slot"] == f"{slot}-manual" for r in ledger["reels"])  # one hand-upload pack per slot
    topic = next_topic(ledger["reels"], now.date().isoformat(), genre, skip_manual=packed)
    idea = topic["idea"] if topic else None
    brief = f"{idea}. Use this exact first line: {topic['hook']}" if topic and topic.get("hook") else idea
    trends = (research_instagram_trends() or "") + viral_research.research(user_id, genre)
    story = write_story(genre, ledger["reels"], trends or None, brief)
    story["genre"], story["number"] = genre, len(ledger["reels"]) + 1
    for scene in story["scenes"]:  # the run log shows what each line was drawn as
        print(json.dumps({k: v for k, v in scene.items() if k not in ("characters", "background")}, ensure_ascii=False))
    OUTPUT.mkdir(exist_ok=True)
    video = OUTPUT / "reel.mp4"
    if is_manual(idea):
        story["music"] = "silent"  # the named song is added in the Instagram app
    build(story, video, voiced=True)
    if is_manual(idea):
        # Meta's Reels Publishing API cannot select licensed Instagram music-library tracks.
        # Never publish a Hanuman Reel without the requested in-app audio: package it for
        # manual Instagram upload, where the exact licensed track can be selected.
        pack = OUTPUT / "hanuman_publish_pack"
        pack.mkdir(parents=True, exist_ok=True)
        (pack / "reel.mp4").write_bytes(video.read_bytes())
        (pack / "caption.txt").write_text(story["caption"].strip() + "\\n", encoding="utf-8")
        previous_hanuman = sum(
            1 for item in ledger["reels"]
            if is_manual(item.get("idea"))
        )
        tracks = ("Aasman Ko Chhu Kar Dekha", "Acha Lage Se - Phonk")
        selected_track = tracks[previous_hanuman % len(tracks)]
        instructions = (
            "HANUMAN JI REEL — MANUAL INSTAGRAM MUSIC STEP\\n\\n"
            f"Selected Instagram audio: {selected_track}\\n"
            "The other approved audio for the next Hanuman Ji Reel: "
            + tracks[(previous_hanuman + 1) % len(tracks)] + "\\n\\n"
            "1. Upload reel.mp4 as a Reel in the Instagram app.\\n"
            "2. Tap Add music and search the exact selected audio title above.\\n"
            "3. Select the official/available Instagram audio result; do not use an unlicensed external copy.\\n"
            "4. Keep the music lower than the Hindi narration so every spoken line remains clear.\\n"
            "5. Paste caption.txt, review the preview, then publish.\\n\\n"
            "The bot intentionally did NOT auto-publish this Hanuman Ji Reel because the Meta API "
            "cannot attach licensed Instagram music-library tracks. This prevents an audio-less "
            "or incorrectly scored Reel from going live."
        )
        (pack / "PUBLISH_INSTRUCTIONS.txt").write_text(instructions, encoding="utf-8")
        print(json.dumps({
            "status": "manual_instagram_audio_required",
            "title": story["title"],
            "audio": selected_track,
            "package": str(pack),
            "published": False
        }, ensure_ascii=False))
        if dry_run:
            return
        record(ledger, {"slot": f"{slot}-manual", "genre": genre, "idea": idea, "title": story["title"],
                        "manual": True, "score": 0, "published_at": now.isoformat()})
        return main()  # the slot still gets an automatic reel, from the next topic
    if cron and not dry_run:  # a reel that is ready early still goes out at its slot
        due = datetime.strptime(slot, "%Y-%m-%d-%H:%M").replace(tzinfo=agent.TZ)
        time.sleep(max(0.0, (due - datetime.now(agent.TZ)).total_seconds()))
    media_id = publish(user_id, story["caption"], video, dry_run)
    print(json.dumps({"genre": genre, "title": story["title"], "dry_run": dry_run}, ensure_ascii=False))
    if dry_run:
        return
    record(ledger, {"slot": slot, "genre": genre, "idea": story.get("idea", idea), "title": story["title"], "media_id": media_id,
                    "score": 0, "published_at": now.isoformat()})


if __name__ == "__main__":
    main()
