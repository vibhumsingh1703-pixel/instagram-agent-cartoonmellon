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
cases = [(f"ours{n}s", make(f"ours{n}", "-i", str(src), "-t", str(n))) for n in (40, 45, 50, 55, 59)]
cases += [(f"plain{n}s", make(f"plain{n}", "-f", "lavfi", "-i", f"testsrc=s=720x1280:r=30:d={n}", "-f", "lavfi", "-i",
                             f"sine=d={n}")) for n in (59, 75, 89)]
for name, video in cases:
    container = agent.meta_request("POST", f"{user}/media", data={"media_type": "REELS", "upload_type": "resumable",
                                                                    "caption": "test"})["id"]
    r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{agent.GRAPH_VERSION}/{container}",
                      headers={"Authorization": f"OAuth {agent.INSTAGRAM_ACCESS_TOKEN}", "offset": "0",
                               "file_size": str(video.stat().st_size)}, data=video.read_bytes(), timeout=300)
    print("RESULT", name, video.stat().st_size, r.status_code, r.text[:150])
