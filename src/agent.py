from __future__ import annotations

import base64
import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
TZ_NAME = os.getenv("INSTAGRAM_TIMEZONE", "Asia/Kolkata")
TZ = ZoneInfo(TZ_NAME)
INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME", "cartoonmellon").strip().lstrip("@")
GRAPH_VERSION = os.getenv("INSTAGRAM_GRAPH_VERSION", "v27.0")
GRAPH_ROOT = f"https://graph.facebook.com/{GRAPH_VERSION}"
REPOSITORY = os.getenv("GITHUB_REPOSITORY", "vibhumsingh1703-pixel/instagram-agent-cartoonmellon")
BRANCH = os.getenv("GITHUB_REF_NAME", "main")
TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-4.1-mini")
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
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
    if not INSTAGRAM_ACCESS_TOKEN:
        missing.append("INSTAGRAM_ACCESS_TOKEN")
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))



def resolve_instagram_user_id() -> str:
    """Resolve the professional Instagram account shared with this Unified Login app."""
    result = meta_request(
        "GET",
        "me/assigned_instagram_accounts",
        params={"fields": "id,username"},
    )
    accounts = result.get("data", [])
    matches = [
        account for account in accounts
        if str(account.get("username", "")).casefold() == INSTAGRAM_USERNAME.casefold()
    ]
    if len(matches) != 1:
        available = ", ".join(
            f"@{account.get('username', 'unknown')} ({account.get('id', 'no id')})"
            for account in accounts
        ) or "none"
        raise RuntimeError(
            f"Expected exactly one shared Instagram account named @{INSTAGRAM_USERNAME}; "
            f"found {len(matches)}. Accounts returned: {available}"
        )
    account_id = str(matches[0].get("id", "")).strip()
    if not account_id:
        raise RuntimeError("Meta returned the expected Instagram account without an ID.")
    configured_id = os.getenv("INSTAGRAM_USER_ID", "").strip()
    if configured_id and configured_id != account_id:
        raise RuntimeError(
            "INSTAGRAM_USER_ID does not match the account ID returned by Meta. "
            "Remove the stale secret or update it to the verified account ID."
        )
    print(f"Verified Meta Unified Login account: @{INSTAGRAM_USERNAME} ({account_id})")
    return account_id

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
    png_bytes = base64.b64decode(image_b64)
    temp_path = destination.with_suffix(".png")
    temp_path.write_bytes(png_bytes)
    with Image.open(temp_path) as source:
        source = source.convert("RGB")
        width, height = source.size
        target_height = min(height, int(width * 5 / 4))
        top = max(0, (height - target_height) // 2)
        source = source.crop((0, top, width, top + target_height))
        source.save(destination, format="JPEG", quality=92, optimize=True)
    temp_path.unlink(missing_ok=True)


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


def meta_request(method: str, endpoint: str, **kwargs) -> dict:
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {INSTAGRAM_ACCESS_TOKEN}"
    response = requests.request(
        method, f"{GRAPH_ROOT}/{endpoint.lstrip('/')}", headers=headers, timeout=60, **kwargs
    )
    if not response.ok:
        try:
            detail = response.json().get("error", {}).get("message", response.text[:800])
        except ValueError:
            detail = response.text[:800]
        raise RuntimeError(f"Instagram API {response.status_code}: {detail}")
    return response.json()


def publish_instagram_post(instagram_user_id: str, caption: str, media_url: str) -> dict:
    created = meta_request(
        "POST",
        f"{instagram_user_id}/media",
        data={"image_url": media_url, "caption": caption},
    )
    container_id = created.get("id")
    if not container_id:
        raise RuntimeError("Instagram API did not return a media container ID.")

    status = None
    for _ in range(12):
        status_result = meta_request(
            "GET", container_id, params={"fields": "status_code,status"}
        )
        status = status_result.get("status_code")
        if status == "FINISHED":
            break
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram media container ended with status {status}.")
        time.sleep(5)
    if status != "FINISHED":
        raise RuntimeError(f"Instagram media container was not ready; last status: {status}.")

    published = meta_request(
        "POST",
        f"{instagram_user_id}/media_publish",
        data={"creation_id": container_id},
    )
    if not published.get("id"):
        raise RuntimeError("Instagram API did not confirm a published media ID.")
    return {"container_id": container_id, "media_id": published["id"]}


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
    instagram_user_id = resolve_instagram_user_id()
    today = datetime.now(TZ).date().isoformat()
    ledger = read_json(LEDGER_FILE, {"published_dates": []})
    if today in ledger.get("published_dates", []):
        print(f"Already published a post for {today}; skipping duplicate.")
        return

    state = read_json(STORY_FILE, {
        "series_title": None, "episode": 0, "premise": None, "continuity": [], "updated_at": None
    })
    episode = generate_episode(state)
    stamp = datetime.now(TZ).strftime("%Y%m%d")
    image_path = MEDIA_DIR / f"cartoonmellon-{stamp}-episode-{episode['episode']}.jpg"
    generate_image(episode["image_prompt"], image_path)
    media_url = git_publish_media(image_path)
    time.sleep(5)
    result = publish_instagram_post(instagram_user_id, episode["caption"], media_url)

    write_json(STORY_FILE, {
        "series_title": episode["series_title"],
        "episode": episode["episode"],
        "premise": episode["premise"],
        "continuity": (state.get("continuity", []) + [episode["continuity"]])[-5:],
        "updated_at": datetime.now(TZ).isoformat(),
    })
    ledger.setdefault("published_dates", []).append(today)
    ledger["published_dates"] = ledger["published_dates"][-45:]
    commit_state()

    print(json.dumps({
        "account": "cartoonmellon",
        "series": episode["series_title"],
        "episode": episode["episode"],
        "instagram_result": result,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
