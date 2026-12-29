import json, subprocess
from pathlib import Path
import requests
from src import agent

subprocess.run(["git", "fetch", "-q", "origin", "preview"], check=True)
src = Path("/tmp/reel.mp4")
src.write_bytes(subprocess.run(["git", "show", "FETCH_HEAD:out/reel.mp4"], capture_output=True, check=True).stdout)
user = agent.resolve_instagram_user_id()
base = ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2",
        "-b:a", "128k", "-movflags", "+faststart"]
tiny = Path("/tmp/tiny.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=720x1280:r=30:d=10", "-f", "lavfi", "-i",
                "sine=d=10", *base, str(tiny)], check=True)
def make(name, *args):
    out = Path(f"/tmp/{name}.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, *base, str(out)], check=True)
    return out


test_picture = ["-f", "lavfi", "-i", "testsrc=s=720x1280:r=30:d=107"]
tone = ["-f", "lavfi", "-i", "sine=d=107"]
import time
sha = subprocess.run(["git", "rev-parse", "FETCH_HEAD"], capture_output=True, text=True, check=True).stdout.strip()
url = f"https://raw.githubusercontent.com/vibhumsingh1703-pixel/instagram-agent-cartoonmellon/{sha}/out/reel.mp4"
for attempt in range(2):
    container = agent.meta_request("POST", f"{user}/media", data={"media_type": "REELS", "video_url": url,
                                                                    "caption": "test"})["id"]
    for _ in range(36):
        status = agent.meta_request("GET", container, params={"fields": "status_code,status"})
        if status.get("status_code") != "IN_PROGRESS":
            break
        time.sleep(10)
    print("RESULT by-link", attempt, status)
