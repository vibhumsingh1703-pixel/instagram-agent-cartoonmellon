"""Hindu scripture and spirituality editorial wrapper for the existing Reel renderer.

This keeps the existing publishing, scheduling, rendering and free/offline voice pipeline,
while replacing the random genre rotation with a curated Hindu wisdom topic queue.
"""
from __future__ import annotations

import json
import os
import time

import requests

from src import cinema, reel

EDITORIAL_BRIEF = """
CartoonMellon is a respectful, accessible Hindi storytelling channel about Hindu wisdom.
Its subjects are exclusively the Ramayana, Mahabharata, Bhagavad Gita, Puranas, Upanishadic
ideas, bhakti traditions and related Hindu spiritual teachings. Tell the story vividly,
then make the spiritual or ethical meaning clear without preaching.
"""

reel.SEQUENCE = ("mythology",)
reel.GENRES["mythology"] = (
    "a respectful, source-aware Hindi retelling of a Hindu epic, Puranic story or spiritual teaching"
)


def choose_hindu_genre(_reels: list[dict]) -> str:
    """Scheduled content is always in the channel's Hindu spirituality theme."""
    return "mythology"


def write_hindu_story(genre: str, reels: list[dict], _trends: str | None,
                      idea: str | None = None) -> dict:
    """Generate one concise Hindi story, grounded in the planned Hindu topic."""
    recent_titles = [r.get("title", "") for r in reels[-40:]]
    prompt = (
        EDITORIAL_BRIEF
        + "\nCreate one original, standalone animated Instagram Reel script in Hindi (Devanagari). "
        + "Use this planned subject as the central subject, not merely as inspiration: "
        + (idea or "choose the next well-known Hindu scripture or spiritual teaching").strip()
        + ". Do not switch to horror, fantasy fiction, unrelated trends, science or generic comedy. "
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
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{reel.agent.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": reel.agent.GEMINI_API_KEY},
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.75},
            },
            timeout=90,
        )
        if response.status_code not in (429, 500, 502, 503) or attempt == 4:
            break
        time.sleep(30 * (attempt + 1))
    if not response.ok:
        raise RuntimeError(f"Hindu story generation failed (HTTP {response.status_code}).")
    try:
        story = json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("The story model returned invalid JSON.") from exc
    story["genre"] = "mythology"
    story["source_note"] = str(story.get("source_note", "Traditional Hindu retelling"))[:180]
    story["spiritual_takeaway"] = str(story.get("spiritual_takeaway", ""))[:240]
    return reel.validate(story)


def main() -> None:
    # Force the editorial theme even on manually-triggered dry runs.
    os.environ["GENRE"] = "mythology"
    reel.choose_genre = choose_hindu_genre
    reel.write_story = lambda *args: cinema.direct(write_hindu_story(*args))
    # Trends are intentionally excluded from subject selection for scripture-led content.
    reel.research_instagram_trends = lambda: None
    reel.viral_research.research = lambda _user_id, _genre: ""
    reel.main()


if __name__ == "__main__":
    main()
