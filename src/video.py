"""Real character movement: an open image-to-video model (Wan 2.2) running on a free Hugging Face Space.

The free graphics time is small (a few minutes a day, more with an HF_TOKEN), so callers animate the most
important shots first and stop at the first refusal. A shot without a clip keeps its moving camera.
"""
from __future__ import annotations

import io
import os
import shutil
from pathlib import Path

import cv2
from PIL import Image

SPACE = "zerogpu-aoti/wan2-2-fp8da-aoti-faster"
SECONDS = 2.5  # shorter clips use less of the free allowance, so more shots can move


class OutOfTime(RuntimeError):
    """The free graphics allowance is used up, or the service cannot be reached."""


def connect():
    try:
        from gradio_client import Client

        token = os.getenv("HF_TOKEN") or None
        if not token:
            return Client(SPACE, verbose=False)
        try:
            return Client(SPACE, token=token, verbose=False)
        except TypeError:  # older gradio_client releases
            return Client(SPACE, hf_token=token, verbose=False)
    except Exception as exc:  # the client raises many unrelated types
        raise OutOfTime(f"Video service unavailable: {type(exc).__name__}: {exc}") from exc


def animate(client, picture: Path, action: str, destination: Path) -> Path:
    from gradio_client import handle_file

    prompt = (f"{action}. Natural, smooth, lifelike body movement with weight and timing; the person blinks and "
              "breathes. Faces, costume, hands and background stay consistent. Cinematic 3D animated film.")
    try:
        job = client.submit(input_image=handle_file(str(picture)), prompt=prompt, duration_seconds=SECONDS,
                            api_name="/generate_video")
        video = job.result(timeout=240)[0]
        shutil.copy(video["video"] if isinstance(video, dict) else video, destination)
    except Exception as exc:
        raise OutOfTime(f"No clip: {type(exc).__name__}: {str(exc)[:200]}") from exc
    return destination


def frames(clip: str) -> tuple[list[Image.Image], float]:
    capture = cv2.VideoCapture(clip)
    rate = capture.get(cv2.CAP_PROP_FPS) or 16.0
    pictures = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        pictures.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
    capture.release()
    return pictures, rate


def sample(clip: str) -> bytes | None:
    """The middle and last moments side by side, for the quality check."""
    pictures, _ = frames(clip)
    if len(pictures) < 8:
        return None
    pair = [pictures[len(pictures) // 2], pictures[-1]]
    sheet = Image.new("RGB", (pair[0].width * 2, pair[0].height))
    for i, picture in enumerate(pair):
        sheet.paste(picture, (i * pair[0].width, 0))
    buffer = io.BytesIO()
    sheet.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def moment(pictures: list[Image.Image], rate: float, t: float, seconds: float) -> Image.Image:
    """The frame at time t: slow the clip a little to fill the line, then rest on its last frame."""
    length = (len(pictures) - 1) / rate
    speed = max(0.75, min(1.0, length / max(seconds, 0.1)))
    position = min(len(pictures) - 1.0, t * speed * rate)
    low = int(position)
    high = min(low + 1, len(pictures) - 1)
    return Image.blend(pictures[low], pictures[high], position - low) if high != low else pictures[low]
