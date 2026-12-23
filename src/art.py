"""AI illustrations from Cloudflare Workers AI (free daily allowance). Falls back to drawn art."""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path

import requests
from PIL import Image

from src import render

MODEL = "@cf/black-forest-labs/flux-1-schnell"
STYLES = {
    "horror": ("cinematic stylised 3D animated film still, expressive oversized eyes, detailed skin and woven fabric, "
            "Indian village, warm oil-lamp key light against deep blue moonlight, dramatic shadows, shallow depth of field"),
    "mythology": ("cinematic stylised 3D animated film still, expressive oversized eyes, detailed skin and woven fabric, "
            "Indian village, warm oil-lamp key light against deep blue moonlight, dramatic shadows, shallow depth of field"),
    "town": ("soft-lit 3D render of original matte toy people with cube heads, simple black dot eyes, small drawn mouth, "
             "block arms and legs, knitted pom-pom hats and scarves, snowy low-poly town with pine trees, pastel sky, "
             "bright clean colours, close cinematic camera"),
    "science": ("minimal flat 2D night-time storybook art, very dark background, one warm-lit subject, simple shapes, "
                "soft grain and vignette, lots of empty space"),
    "trending": ("cinematic stylised 3D animated film still, expressive oversized eyes, detailed skin and woven fabric, "
            "Indian village, warm oil-lamp key light against deep blue moonlight, dramatic shadows, shallow depth of field"),
}


def prompt_for(scene: dict, look: str, genre: str) -> str:
    return (f"{scene.get('visual') or scene['line']}. {STYLES.get(genre, STYLES['trending'])}. "
            f"Character notes: {look}. Main subject centred with space at the sides, no text, no letters, "
            "no logos, no watermark.")[:2000]


def vertical(data: bytes, destination: Path) -> None:
    """Crop the model's square picture to 9:16 and scale it to reel size."""
    image = Image.open(io.BytesIO(data)).convert("RGB")
    width = min(image.width, round(image.height * render.W / render.H))
    left = (image.width - width) // 2
    image.crop((left, 0, left + width, image.height)).resize((render.W, render.H), Image.LANCZOS).save(destination)


def illustrate(story: dict, genre: str, work: Path) -> None:
    """Attach one picture to every scene, or none at all so the reel keeps one style."""
    account, token = os.getenv("CLOUDFLARE_ACCOUNT_ID"), os.getenv("CLOUDFLARE_API_TOKEN")
    if not (account and token):
        print("::warning::AI art is off: add CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN.")
        return
    paths = []
    try:
        for i, scene in enumerate(story["scenes"]):
            response = requests.post(
                f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}",
                headers={"Authorization": f"Bearer {token}"},
                json={"prompt": prompt_for(scene, story.get("look", ""), genre), "steps": 6}, timeout=180)
            response.raise_for_status()
            paths.append(work / f"art{i}.png")
            vertical(base64.b64decode(response.json()["result"]["image"]), paths[-1])
    except (requests.RequestException, KeyError, ValueError, OSError) as exc:
        print(f"::warning::AI art failed, using drawn art: {type(exc).__name__}: {str(exc)[:200]}")
        return
    for scene, path in zip(story["scenes"], paths):
        scene["image"], scene["style"] = str(path), genre
    print(f"AI art: {len(paths)} pictures")
