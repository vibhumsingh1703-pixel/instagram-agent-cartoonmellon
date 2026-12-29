"""Hindu scripture and spirituality editorial wrapper for the existing Reel renderer.

This keeps the existing publishing, scheduling, rendering and free/offline voice pipeline,
while replacing the random genre rotation with a curated Hindu wisdom topic queue.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime

import requests

from src import cinema, noir, reel, series

EDITORIAL_BRIEF = """
CartoonMellon is a respectful, accessible Hindi storytelling channel about Hindu wisdom.
Its subjects are exclusively the Ramayana, Mahabharata, Bhagavad Gita, Puranas, Upanishadic
ideas, bhakti traditions and related Hindu spiritual teachings. Tell the story vividly,
then make the spiritual or ethical meaning clear without preaching.
"""

KINDS = ("mythology", "history", "horror")
reel.SEQUENCE = KINDS
reel.GENRES["history"] = "an accurate Hindi telling of an episode of Hindu history"
reel.GENRES["horror"] = "a spooky but family-friendly Hindi retelling of an Indian folk legend"
BRIEFS = {
    "history": """
CartoonMellon is a respectful Hindi storytelling channel about Hindu culture. This reel is HISTORY: temples,
rulers, saints and builders. State only well-established facts; mark anything that is tradition with
'कहा जाता है'. Celebrate courage and craft. Never attack or blame any religion, community or present-day group,
no political messaging, no battle gore.
""",
    "horror": """
CartoonMellon is a Hindi storytelling channel about Hindu culture. This reel is a HORROR story from Indian
folklore such as Vikram and Betaal or an old local legend. Build dread with night, silence and mystery and end
with a chill or a riddle. Say clearly that it is a legend ('लोककथा के अनुसार'), never a proven event. Family
friendly: no gore, no death shown, no harm to children, no black-magic instructions, no real living people.
""",
}
reel.GENRES["mythology"] = (
    "a respectful, source-aware Hindi retelling of a Hindu epic, Puranic story or spiritual teaching"
)


EVENING = 17  # from this hour the run belongs to the 7:30 PM horror series
_next_topic = reel.next_topic


def choose_hindu_genre(_reels: list[dict], hour: int | None = None) -> str:
    """Evenings carry the horror series; afternoons take turns between scripture and history."""
    if (datetime.now(reel.agent.TZ).hour if hour is None else hour) >= EVENING:
        return "horror"
    last = next((r.get("genre") for r in reversed(_reels) if r.get("genre") in ("mythology", "history")), None)
    return "history" if last == "mythology" else "mythology"


def next_topic(reels: list[dict], today: str, genre: str, skip_manual: bool = False) -> dict | None:
    if genre == "horror":
        return {"genre": genre, "idea": series.next_part(reels)}
    return _next_topic(reels, today, genre, skip_manual)


def _preview(name: str) -> bytes | None:
    """A file from the branch where test renders are kept."""
    result = subprocess.run(["git", "show", f"FETCH_HEAD:{name}"], cwd=reel.agent.ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def prebuilt(idea: str) -> dict | None:
    """This part, if it was already rendered for review: post that exact file rather than drawing it again."""
    if os.getenv("DRY_RUN", "").lower() == "true":
        return None
    fetch = subprocess.run(["git", "fetch", "-q", "origin", "preview"], cwd=reel.agent.ROOT, capture_output=True)
    if fetch.returncode:
        return None
    note, video = _preview("out/reel.json"), _preview("out/reel.mp4")
    if not (note and video) or json.loads(note).get("idea") != idea:
        return None
    story = json.loads(note)
    reel.OUTPUT.mkdir(exist_ok=True)
    path = reel.OUTPUT / "prebuilt.mp4"
    path.write_bytes(video)
    name = idea.split(":")[1]
    for key in series.load(name)["looks"]:  # keep the same faces for the next parts
        face = _preview(f"data/series/{name}/{key}.png")
        if face:
            (series.FOLDER / name).mkdir(parents=True, exist_ok=True)
            (series.FOLDER / name / f"{key}.png").write_bytes(face)
    return {**story, "prebuilt": str(path)}


def keep_note(story: dict) -> dict:
    """Say which part a test render holds, so the evening run can post it."""
    if str(story.get("idea", "")).startswith("series:") and cinema.ready(story):
        reel.OUTPUT.mkdir(exist_ok=True)
        note = {"genre": "horror", "idea": story["idea"], "title": story["title"], "caption": story["caption"],
                "scenes": [{"line": s["line"]} for s in story["scenes"]]}
        (reel.OUTPUT / "reel.json").write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")
    return story


def make_story(genre: str, reels: list[dict], trends: str | None, idea: str | None = None) -> dict:
    if genre == "horror" and str(idea).startswith("series:"):
        ready = prebuilt(idea)
        if ready:
            return ready
        try:
            story = cinema.direct(series.story(idea, reels))
            if cinema.ready(story):
                return keep_note(story)
        except (RuntimeError, ValueError, KeyError, OSError, requests.RequestException) as exc:
            print(f"::warning::Series part unavailable: {exc}")
        # the part waits for the next evening; tonight gets a single legend instead
        spare = _next_topic(reels, datetime.now(reel.agent.TZ).date().isoformat(), "horror")
        idea = spare["idea"] if spare else "a new Indian village ghost legend"
        story = cinema.direct(write_hindu_story(genre, reels, trends, idea))
        return {**story, "idea": idea}
    return cinema.direct(write_hindu_story(genre, reels, trends, idea))


def write_hindu_story(genre: str, reels: list[dict], _trends: str | None,
                      idea: str | None = None) -> dict:
    """Generate one concise Hindi story, grounded in the planned Hindu topic."""
    recent_titles = [r.get("title", "") for r in reels[-40:]]
    genre = genre if genre in KINDS else "mythology"
    prompt = (
        BRIEFS.get(genre, EDITORIAL_BRIEF)
        + "\nCreate one original, standalone animated Instagram Reel script in Hindi (Devanagari). "
        + "Use this planned subject as the central subject, not merely as inspiration: "
        + (idea or "choose the next well-known Hindu scripture or spiritual teaching").strip()
        + ". Stay with this subject; no unrelated trends, science or generic comedy. "
        + "Write the title and every spoken line wholly in Devanagari, with no English letters (बेताल, not Betaal). "
        + "Return valid JSON with: title (2-6 words), caption (Hindi, 50-100 words, includes one thoughtful "
        + "audience question, the exact disclosure 'कहानी, चित्र और वॉइसओवर AI की सहायता से बनाए गए हैं।', "
        + "and 3-5 relevant hashtags), source_note (brief tradition/text family; do not invent chapter or verse), "
        + "spiritual_takeaway (one concise sentence), scenes (6-7 objects). Each scene must have line "
        + "(one spoken Hindi sentence, 6-14 words) and the scene fields required below. "
        + "The first spoken line must be a compelling question or curiosity hook; the final line should "
        + "resolve the story and lead naturally to its spiritual takeaway. Keep total spoken text under 480 "
        + "characters.\n"
        + reel.scene_fields("mythology")
        + "\nACCURACY RULES: Never invent a Sanskrit shloka, mantra, scripture quotation, chapter/verse "
        + "reference, genealogy, event or divine attribute. Do not put words in a deity's mouth as a direct "
        + "scriptural quotation. Prefer widely attested episodes and explain them in your own words. If "
        + "regional Ramayana or Puranic traditions differ, say 'एक प्रचलित परंपरा के अनुसार' or otherwise "
        + "make the variation clear. Do not present religious narrative as independently proven history. "
        + "Do not claim that every Hindu tradition interprets an episode identically. Avoid sectarian claims, "
        + "mockery, political messaging and sensational claims. Do not repeat these recent titles: "
        + json.dumps(recent_titles, ensure_ascii=False)
        + ".\nVISUAL DIRECTION: Treat the scenes as a cohesive cinematic animated sequence: varied close, "
        + "medium and wide shots; expressive but respectful faces; clear physical actions; Indian architecture, "
        + "landscapes, clothing and props appropriate to the described era and setting; warm sacred atmosphere "
        + "where suitable; consistent character appearance between scenes. Keep the art family-friendly and "
        + "avoid anachronistic objects. Never add extra limbs or weapons unless the described traditional form "
        + "calls for them. The current renderer has a defined scene vocabulary, so make each scene drawable "
        + "using the supplied setting, people, camera and props fields."
    )
    for attempt in range(5):
        try:
            response = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{reel.agent.GEMINI_MODEL}:generateContent",
                headers={"x-goog-api-key": reel.agent.GEMINI_API_KEY},
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.75},
                },
                timeout=90,
            )
        except requests.RequestException as exc:  # a slow reply must not end the run
            if attempt == 4:
                raise RuntimeError("Hindu story generation timed out.") from exc
            time.sleep(20)
            continue
        if response.status_code not in (429, 500, 502, 503) or attempt == 4:
            break
        time.sleep(30 * (attempt + 1))
    if not response.ok:
        raise RuntimeError(f"Hindu story generation failed (HTTP {response.status_code}).")
    try:
        story = json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("The story model returned invalid JSON.") from exc
    story["genre"] = genre
    story["source_note"] = str(story.get("source_note", "Traditional Hindu retelling"))[:180]
    story["spiritual_takeaway"] = str(story.get("spiritual_takeaway", ""))[:240]
    return reel.validate(story)


def main() -> None:
    # A manual test may ask for one of the three kinds; anything else follows the rotation.
    if os.getenv("GENRE") not in KINDS:
        os.environ.pop("GENRE", None)
    reel.choose_genre = choose_hindu_genre
    reel.next_topic = next_topic
    reel.write_story = make_story
    noir.SHOW_TEXT = False
    # Trends are intentionally excluded from subject selection for scripture-led content.
    reel.research_instagram_trends = lambda: None
    reel.viral_research.research = lambda _user_id, _genre: ""
    reel.main()


if __name__ == "__main__":
    main()
