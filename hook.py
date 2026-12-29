import subprocess, shutil
from pathlib import Path
from src import reel, video

out = Path("/tmp/parts"); out.mkdir(exist_ok=True)
subprocess.run(["git", "fetch", "-q", "origin", "preview"], check=True)
art = "out/art/tmpr8gv_70n"
def grab(n):
    path = out / f"shot{n}.png"
    path.write_bytes(subprocess.run(["git", "show", f"FETCH_HEAD:{art}/shot{n}.png"], capture_output=True, check=True).stdout)
    return path

line = "आधी रात... अम्मा दरवाज़े के बाहर भी खड़ी है, और अंदर भी! ग़लत कुंडी खोली... तो सुबह कभी नहीं होगी!"
style = reel.HORROR_STYLE + " This is the opening hook: bold, urgent, forceful, gripping from the very first word, brisk pace."
for model in reel.TTS_MODELS:
    try:
        print("RESULT voice", reel.speak(line, out / "hook.wav", model, reel.VOICES.get("horror", reel.DEFAULT_VOICE), style=style))
        break
    except Exception as exc:
        print("RESULT voice failed", exc)

moves = {14: "The old woman behind the window bars slowly leans closer, tilts her head and her smile widens, eyes glowing",
         15: "The blue flame leaps and flickers; the young man's eyes widen, he breathes hard and slowly pulls back",
         16: "The young man slowly pushes the door open, looks up in terror and swallows"}
try:
    client = video.connect()
    for n, action in moves.items():
        video.animate(client, grab(n), action, out / f"clip{n}.mp4")
        print("RESULT clip", n)
except video.OutOfTime as exc:
    print("RESULT no more clips", exc)

def git(*a, data=None):
    return subprocess.run(["git", "-c", "user.name=bot", "-c", "user.email=bot@example.com", *a], input=data,
                          capture_output=True, text=True, check=True).stdout.strip()
rows = "".join(f"100644 blob {git('hash-object', '-w', str(p))}\t{p.name}\n" for p in out.iterdir() if p.suffix != ".png")
git("push", "-qf", "origin", git("commit-tree", git("mktree", data=rows), "-m", "hook parts") + ":refs/heads/hookparts")
