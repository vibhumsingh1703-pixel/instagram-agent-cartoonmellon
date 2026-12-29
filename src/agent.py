from __future__ import annotations
import io, json, os, subprocess, time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo
import requests
from dotenv import load_dotenv
from PIL import Image
from src.trend_research import research_instagram_trends

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
TZ = ZoneInfo(os.getenv("INSTAGRAM_TIMEZONE", "Asia/Kolkata"))
INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME", "raatkekisse._.__").strip().lstrip("@")
GRAPH_VERSION = os.getenv("INSTAGRAM_GRAPH_VERSION", "v27.0")
GRAPH_ROOT = f"https://graph.facebook.com/{GRAPH_VERSION}"
REPOSITORY = os.getenv("GITHUB_REPOSITORY", "vibhumsingh1703-pixel/instagram-agent-cartoonmellon")
BRANCH = os.getenv("GITHUB_REF_NAME", "main")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
STORY_FILE, LEDGER_FILE, MEDIA_DIR = ROOT / "data/story_state.json", ROOT / "data/published.json", ROOT / "media"


def read_json(path: Path, default: dict) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def require_secrets() -> None:
    missing = [name for name, value in (("GEMINI_API_KEY", GEMINI_API_KEY), ("INSTAGRAM_ACCESS_TOKEN", INSTAGRAM_ACCESS_TOKEN)) if not value]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))


def resolve_instagram_user_id() -> str:
    result = meta_request("GET", "me/assigned_instagram_accounts", params={"fields": "id,username"})
    accounts = result.get("data", [])
    matches = [a for a in accounts if str(a.get("username", "")).casefold() == INSTAGRAM_USERNAME.casefold()]
    if len(matches) != 1:
        available = ", ".join(f"@{a.get('username', 'unknown')} ({a.get('id', 'no id')})" for a in accounts) or "none"
        raise RuntimeError(f"Expected exactly one shared Instagram account named @{INSTAGRAM_USERNAME}; found {len(matches)}. Accounts returned: {available}")
    account_id = str(matches[0].get("id", "")).strip()
    if not account_id:
        raise RuntimeError("Meta returned the expected Instagram account without an ID.")
    configured_id = os.getenv("INSTAGRAM_USER_ID", "").strip()
    if configured_id and configured_id != account_id:
        raise RuntimeError("INSTAGRAM_USER_ID does not match the account ID returned by Meta. Remove the stale secret or update it.")
    print(f"Verified Meta Unified Login account: @{INSTAGRAM_USERNAME} ({account_id})")
    return account_id


def generate_episode(state: dict, trend_research: str | None = None) -> dict:
    system = (
        "You are the head writer for CartoonMellon, an Instagram page for original AI-generated short stories. "
        "Write original family-friendly microfiction with a powerful opening, vivid concise storytelling, emotional stakes "
        "and a strong cliffhanger. Do not imitate any living author or existing franchise. Never use copyrighted characters, "
        "brands or recognizable fictional universes. Return valid JSON with keys series_title, premise, episode, caption, "
        "image_prompt, continuity. caption must be ready to publish, 100-180 words, include a natural "
        "'Comment NEXT if you want the next part' CTA, and 3-6 relevant hashtags. image_prompt describes one vertical 4:5 "
        "cinematic cartoon illustration of the key moment, with consistent character details, no words, lettering, watermark, "
        "logos or collage. continuity records facts."
    )
    user = (
        "Continue this story state. If there is no active series or the current episode is 5, invent a fresh five-part "
        "original story. Otherwise continue the same series and preserve established facts. Keep it clear to a new reader. "
        "State:\n" + json.dumps(state, ensure_ascii=False) + "\n" +
        ("Current public trend research (use as inspiration only; do not copy content):\n" + trend_research + "\n" if trend_research else "") +
        "Return JSON only. episode should be 1-5."
    )
    response = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
        json={"systemInstruction": {"parts": [{"text": system}]},
              "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}},
        timeout=90,
    )
    if not response.ok:
        try:
            detail = response.json().get("error", {}).get("message", response.text[:500])
        except ValueError:
            detail = response.text[:500]
        raise RuntimeError(f"Gemini story generation failed (HTTP {response.status_code}): {detail}")
    try:
        payload = json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Gemini returned an invalid or empty story response.") from exc
    required = {"series_title", "premise", "episode", "caption", "image_prompt", "continuity"}
    if not required.issubset(payload):
        raise ValueError("Story generator returned an incomplete episode.")
    if not isinstance(payload["caption"], str) or len(payload["caption"].strip()) < 40:
        raise ValueError("Generated caption was too short.")
    if not isinstance(payload["image_prompt"], str) or len(payload["image_prompt"].strip()) < 20:
        raise ValueError("Generated image prompt was too short.")
    payload["episode"] = 1 if not state.get("series_title") or int(state.get("episode") or 0) >= 5 else int(state.get("episode") or 0) + 1
    return payload


def generate_image(prompt: str, destination: Path) -> None:
    """Use Pollinations Classic: documented no-key, no-account, no-payment image generation."""
    url = f"https://image.pollinations.ai/prompt/{quote(prompt, safe='')}"
    for attempt in range(5):
        response = requests.get(url, params={"width": 768, "height": 960, "nologo": "true"},
                                headers={"Accept": "image/*"}, timeout=180)
        if response.ok or response.status_code < 429 or attempt == 4:
            break
        print(f"Image service busy (HTTP {response.status_code}); retrying.")
        time.sleep(60)
    if not response.ok:
        raise RuntimeError(f"Free image generation failed (HTTP {response.status_code}).")
    if not response.headers.get("Content-Type", "").lower().startswith("image/"):
        raise RuntimeError("Free image service did not return an image.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with Image.open(io.BytesIO(response.content)) as source:
            source = source.convert("RGB")
            width, height = source.size
            crop_height = min(height, int(width * 5 / 4))
            top = max(0, (height - crop_height) // 2)
            source.crop((0, top, width, top + crop_height)).save(destination, "JPEG", quality=90, optimize=True)
    except Exception as exc:
        raise RuntimeError("Free image service returned an unreadable image.") from exc


def git_publish_media(path: Path) -> str:
    if not os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Automatic public media hosting is configured for GitHub Actions only.")
    subprocess.run(["git", "add", str(path.relative_to(ROOT))], cwd=ROOT, check=True)
    subprocess.run(["git", "-c", "user.name=github-actions[bot]", "-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                    "commit", "-m", f"Add generated Instagram media {path.name}"], cwd=ROOT, check=True)
    subprocess.run(["git", "push", "origin", "HEAD"], cwd=ROOT, check=True)
    return f"https://raw.githubusercontent.com/{REPOSITORY}/{BRANCH}/{path.relative_to(ROOT).as_posix()}"


def meta_request(method: str, endpoint: str, **kwargs) -> dict:
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {INSTAGRAM_ACCESS_TOKEN}"
    response = requests.request(method, f"{GRAPH_ROOT}/{endpoint.lstrip('/')}", headers=headers, timeout=60, **kwargs)
    if not response.ok:
        try:
            detail = response.json().get("error", {}).get("message", response.text[:800])
        except ValueError:
            detail = response.text[:800]
        raise RuntimeError(f"Instagram API {response.status_code}: {detail}")
    return response.json()


def publish_instagram_post(instagram_user_id: str, caption: str, media_url: str, dry_run: bool = False) -> dict:
    created = meta_request("POST", f"{instagram_user_id}/media", data={"image_url": media_url, "caption": caption})
    container_id = created.get("id")
    if not container_id:
        raise RuntimeError("Instagram API did not return a media container ID.")
    status = None
    for _ in range(12):
        status_result = meta_request("GET", container_id, params={"fields": "status_code,status"})
        status = status_result.get("status_code")
        if status == "FINISHED":
            break
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram media container ended with status {status}.")
        time.sleep(5)
    if status != "FINISHED":
        raise RuntimeError(f"Instagram media container was not ready; last status: {status}.")
    if dry_run:
        return {"container_id": container_id}
    published = meta_request("POST", f"{instagram_user_id}/media_publish", data={"creation_id": container_id})
    if not published.get("id"):
        raise RuntimeError("Instagram API did not confirm a published media ID.")
    return {"container_id": container_id, "media_id": published["id"]}


def commit_state() -> None:
    subprocess.run(["git", "add", "data/story_state.json", "data/published.json"], cwd=ROOT, check=True)
    result = subprocess.run(["git", "-c", "user.name=github-actions[bot]", "-c",
                             "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                             "commit", "-m", "Update Instagram story continuity and publishing ledger"],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode == 0:
        subprocess.run(["git", "push", "origin", "HEAD"], cwd=ROOT, check=True)


def main() -> None:
    dry_run = os.getenv("DRY_RUN", "").lower() == "true"
    require_secrets()
    instagram_user_id = resolve_instagram_user_id()
    today = datetime.now(TZ).date().isoformat()
    ledger = read_json(LEDGER_FILE, {"published_dates": []})
    if not dry_run and today in ledger.get("published_dates", []):
        print(f"Already published a post for {today}; skipping duplicate.")
        return
    state = read_json(STORY_FILE, {"series_title": None, "episode": 0, "premise": None, "continuity": [], "updated_at": None})
    trend_research = research_instagram_trends()
    episode = generate_episode(state, trend_research)
    stamp = datetime.now(TZ).strftime("%Y%m%d")
    image_path = MEDIA_DIR / f"cartoonmellon-{stamp}-episode-{episode['episode']}{'-test' if dry_run else ''}.jpg"
    generate_image(episode["image_prompt"], image_path)
    media_url = git_publish_media(image_path)
    time.sleep(5)
    result = publish_instagram_post(instagram_user_id, episode["caption"], media_url, dry_run)
    if dry_run:
        print(json.dumps({"dry_run": "passed, nothing published", "caption": episode["caption"], "image": media_url}, ensure_ascii=False, indent=2))
        return
    write_json(STORY_FILE, {
        "series_title": episode["series_title"], "episode": episode["episode"], "premise": episode["premise"],
        "continuity": (state.get("continuity", []) + [episode["continuity"]])[-5:],
        "updated_at": datetime.now(TZ).isoformat(),
    })
    ledger.setdefault("published_dates", []).append(today)
    ledger["published_dates"] = ledger["published_dates"][-45:]
    write_json(LEDGER_FILE, ledger)
    commit_state()
    print(json.dumps({"account": "cartoonmellon", "series": episode["series_title"],
                      "episode": episode["episode"], "instagram_result": result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
