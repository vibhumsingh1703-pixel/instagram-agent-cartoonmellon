from __future__ import annotations

import base64
import json
import os
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
TZ_NAME = os.getenv("METRICOOL_TIMEZONE", "Asia/Kolkata")
TZ = ZoneInfo(TZ_NAME)
USER_ID = os.getenv("METRICOOL_USER_ID", "6966252")
BLOG_ID = os.getenv("METRICOOL_BLOG_ID", "8781450")
METRICOOL_TOKEN = os.getenv("METRICOOL_API_TOKEN", "")
REPOSITORY = os.getenv("GITHUB_REPOSITORY", "vibhumsingh1703-pixel/instagram-agent-cartoonmellon")
BRANCH = os.getenv("GITHUB_REF_NAME", "main")
TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-4.1-mini")
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
API_ROOT = "https://app.metricool.com/api"
STORY_FILE = ROOT / "data" / "story_state.json"
LEDGER_FILE = ROOT / "data" / "published.json"
MEDIA_DIR = ROOT / "media"


def read_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def require_secrets() -> None:
    missing = []
    if not os.getenv("OPENAI_API_KEY"):
        missing.append("OPENAI_API_KEY")
    if not METRICOOL_TOKEN:
        missing.append("METRICOOL_API_TOKEN")
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))


def generate_episode(state: dict) -> dict:
    client = OpenAI()
    system = (
        "You are the head writer for CartoonMellon, an Instagram page for original AI-generated short stories. "
        "Write original family-friendly microfiction with a powerful opening, vivid concise storytelling, "
        "emotional stakes and a strong cliffhanger. Do not imitate any living author or existing franchise. "
        "Never use copyrighted characters, brands or recognizable fictional universes. Return valid JSON with "
        "keys series_title, premise, episode, caption, image_prompt, continuity. caption must be ready to publish, "
        "100-180 words, include a natural 'Comment NEXT if you want the next part' CTA, and 3-6 relevant hashtags. "
        "image_prompt describes one vertical 4:5 cinematic cartoon illustration of the key moment, with consistent "
        "character details, no words, no lettering, no watermark, no logos and no collage. continuity records facts."
    )
    user = (
        "Continue this story state. If there is no active series or the current episode is 5, invent a fresh "
        "five-part original story. Otherwise continue the same series and preserve established facts. "
        "Keep it clear to a new reader. State:\n" + json.dumps(state, ensure_ascii=False)
        + "\nReturn JSON only. episode should be 1-5."
    )
    response = client.chat.completions.create(
        model=TEXT_MODEL,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.9,
    )
    payload = json.loads(response.choices[0].message.content or "{}")
    required = {"series_title", "premise", "episode", "caption", "image_prompt", "continuity"}
    if not required.issubset(payload):
        raise ValueError("Story generator returned an incomplete episode.")
    if not isinstance(payload["caption"], str) or len(payload["caption"].strip()) < 40:
        raise ValueError("Generated caption was too short.")
    # Enforce continuity even if the language model proposes the wrong part number.
    expected_episode = 1 if not state.get("series_title") or int(state.get("episode") or 0) >= 5 else int(state.get("episode") or 0) + 1
    payload["episode"] = expected_episode
    return payload


def generate_image(prompt: str, destination: Path) -> None:
    result = OpenAI().images.generate(
        model=IMAGE_MODEL, prompt=prompt, size="1024x1536", quality="high", output_format="png"
    )
    image_b64 = result.data[0].b64_json
    if not image_b64:
        raise RuntimeError("Image generation returned no image data.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(base64.b64decode(image_b64))


def git_publish_media(path: Path) -> str:
    if not os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Automatic public media hosting is configured for GitHub Actions only.")
    subprocess.run(["git", "add", str(path.relative_to(ROOT))], cwd=ROOT, check=True)
    subprocess.run(
        ["git", "-c", "user.name=github-actions[bot]", "-c",
         "user.email=41898282+github-actions[bot]@users.noreply.github.com",
         "commit", "-m", f"Add generated Instagram media {path.name}"],
        cwd=ROOT, check=True,
    )
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=ROOT, check=True)
    return f"https://raw.githubusercontent.com/{REPOSITORY}/{BRANCH}/{path.relative_to(ROOT).as_posix()}"


def schedule_instagram_post(caption: str, media_url: str) -> dict:
    publication = datetime.now(TZ) + timedelta(minutes=20)
    body = {
        "publicationDate": {"dateTime": publication.strftime("%Y-%m-%dT%H:%M:%S"), "timezone": TZ_NAME},
        "text": caption,
        "providers": [{"network": "instagram"}],
        "media": [media_url],
        "saveExternalMediaFiles": True,
        "autoPublish": True,
        "instagramData": {"type": "POST", "isAiGenerated": True},
    }
    response = requests.post(
        f"{API_ROOT}/v2/scheduler/posts",
        params={"blogId": BLOG_ID, "userId": USER_ID},
        headers={"X-Mc-Auth": METRICOOL_TOKEN, "Content-Type": "application/json"},
        json=body,
        timeout=60,
    )
    if not response.ok:
        raise RuntimeError(f"Metricool scheduling failed ({response.status_code}): {response.text[:1000]}")
    try:
        return response.json()
    except ValueError:
        return {"response": response.text[:1000]}


def commit_state() -> None:
    subprocess.run(["git", "add", "data/story_state.json", "data/published.json"], cwd=ROOT, check=True)
    result = subprocess.run(
        ["git", "-c", "user.name=github-actions[bot]", "-c",
         "user.email=41898282+github-actions[bot]@users.noreply.github.com",
         "commit", "-m", "Update Instagram story continuity and publishing ledger"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode == 0:
        subprocess.run(["git", "push", "origin", "HEAD"], cwd=ROOT, check=True)


def main() -> None:
    require_secrets()
    today = datetime.now(TZ).date().isoformat()
    ledger = read_json(LEDGER_FILE, {"published_dates": []})
    if today in ledger.get("published_dates", []):
        print(f"Already scheduled a post for {today}; skipping duplicate.")
        return

    state = read_json(STORY_FILE, {
        "series_title": None, "episode": 0, "premise": None, "continuity": [], "updated_at": None
    })
    episode = generate_episode(state)
    stamp = datetime.now(TZ).strftime("%Y%m%d")
    image_path = MEDIA_DIR / f"cartoonmellon-{stamp}-episode-{episode['episode']}.png"
    generate_image(episode["image_prompt"], image_path)

    media_url = git_publish_media(image_path)
    time.sleep(5)
    result = schedule_instagram_post(episode["caption"], media_url)

    write_json(STORY_FILE, {
        "series_title": episode["series_title"],
        "episode": episode["episode"],
        "premise": episode["premise"],
        "continuity": (state.get("continuity", []) + [episode["continuity"]])[-5:],
        "updated_at": datetime.now(TZ).isoformat(),
    })
    ledger.setdefault("published_dates", []).append(today)
    ledger["published_dates"] = ledger["published_dates"][-45:]
    write_json(LEDGER_FILE, ledger)
    commit_state()

    print(json.dumps({
        "account": "cartoonmellon",
        "series": episode["series_title"],
        "episode": episode["episode"],
        "metricool_result": result,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
