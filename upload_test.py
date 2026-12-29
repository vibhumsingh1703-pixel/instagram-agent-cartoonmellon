import json, subprocess
from pathlib import Path
from src import agent, reel
subprocess.run(["git", "fetch", "-q", "origin", "preview"], check=True)
video = Path("/tmp/reel.mp4")
video.write_bytes(subprocess.run(["git", "show", "FETCH_HEAD:out/reel.mp4"], capture_output=True, check=True).stdout)
note = json.loads(subprocess.run(["git", "show", "FETCH_HEAD:out/reel.json"], capture_output=True, check=True).stdout)
reel.publish(agent.resolve_instagram_user_id(), note["caption"], video, True)
print("RESULT live upload code ok")
