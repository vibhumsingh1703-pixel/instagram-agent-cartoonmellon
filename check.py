import json, subprocess
from pathlib import Path
from src import agent, reel
subprocess.run(["git", "fetch", "-q", "origin", "preview"], check=True)
def show(n): return subprocess.run(["git", "show", f"FETCH_HEAD:{n}"], capture_output=True, check=True).stdout
video = Path("/tmp/reel.mp4"); video.write_bytes(show("out/reel.mp4"))
reel.publish(agent.resolve_instagram_user_id(), json.loads(show("out/reel.json"))["caption"], video, True)
print("RESULT accepted", video.stat().st_size)
