import json
import subprocess
import wave
from pathlib import Path

import pytest

from src import cinema, devotion, hindu_reel, series


def test_the_first_series_meets_the_rules():
    data = series.check_series(series.load("s01"))
    assert len(data["parts"]) == 4
    for part in data["parts"]:
        assert sum(s["hook"] for s in part["scenes"]) >= 5 and part["scenes"][0]["hook"]


def test_parts_are_posted_in_order():
    assert series.next_part([]) == "series:s01:1"
    assert series.next_part([{"idea": "series:s01:1"}]) == "series:s01:2"
    assert series.next_part([{"idea": f"series:s01:{n}"} for n in (1, 2, 3, 4)]) == "series:new"


def test_a_part_that_cannot_be_drawn_is_not_replaced_by_strangers(monkeypatch):
    monkeypatch.setattr(hindu_reel, "prebuilt", lambda idea: None)  # never read the live saved reel
    monkeypatch.setattr(hindu_reel.cinema, "direct", lambda story: story)
    with pytest.raises(RuntimeError):
        hindu_reel.make_story("horror", [], None, "series:s01:1")


def test_every_series_uses_the_same_cast():
    data = series.load("s01")
    data["looks"] = {"stranger": "someone new"}
    data["parts"][0]["scenes"][0]["cast"] = ["stranger", "raghu"]
    checked = series.check_series(data)
    assert checked["looks"] == series.cast()
    assert checked["parts"][0]["scenes"][0]["cast"] == ["raghu"]
    assert series.story("series:s01:2", [])["portraits"] == str(series.CAST)


def test_written_shots_are_drawn_without_a_director(monkeypatch, tmp_path):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "b")
    monkeypatch.setattr(cinema.agent, "ROOT", tmp_path)
    buffer = __import__("io").BytesIO()
    cinema.Image.new("RGB", (86, 153), (40, 60, 80)).save(buffer, "PNG")
    monkeypatch.setattr(cinema, "paint", lambda *a: buffer.getvalue())
    monkeypatch.setattr(cinema, "check", lambda *a: (True, "", {}))

    def offline():
        raise cinema.video.OutOfTime("offline")

    monkeypatch.setattr(cinema.video, "connect", offline)
    story = series.story("series:s01:1", [])
    story["portraits"] = str(tmp_path / "faces")
    drawn = cinema.direct(story)
    assert cinema.ready(drawn) and len(drawn["scenes"]) == 17
    assert (tmp_path / "faces/raghu.png").exists()


def test_horror_sound_covers_the_reel(tmp_path):
    devotion.music("horror", 5.0, tmp_path / "bed.wav", [0.0, 2.5])
    with wave.open(str(tmp_path / "bed.wav")) as audio:
        assert audio.getnframes() / audio.getframerate() >= 5.0


def test_a_reviewed_render_is_posted_as_it_is(monkeypatch, tmp_path):
    files = {"out/reel.json": json.dumps({"idea": "series:s01:1", "title": "t", "caption": "c", "genre": "horror",
                                          "scenes": [{"line": "क"}]}).encode(), "out/reel.mp4": b"video"}
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.setattr(hindu_reel, "_preview", files.get)
    monkeypatch.setattr(hindu_reel.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0})())
    monkeypatch.setattr(hindu_reel.reel, "OUTPUT", tmp_path)
    story = hindu_reel.make_story("horror", [], None, "series:s01:1")
    hindu_reel.reel.build(story, tmp_path / "reel.mp4", voiced=True)
    assert (tmp_path / "reel.mp4").read_bytes() == b"video"
    assert hindu_reel.prebuilt("series:s01:2") is None


def test_captions_are_english_with_five_hashtags():
    for part in series.load("s01")["parts"]:
        caption = part["caption"]
        assert caption.count("#") == 5 and "AI-generated" in caption
        assert sum(c.isascii() for c in caption) / len(caption) > 0.9


def test_the_scariest_face_opens_the_reel(tmp_path):
    scenes = [{"image": "a", "picture": "a door"}, {"image": "b", "picture": "mud", "hook": True},
              {"image": "c", "picture": "an old woman with glowing white eyes"},
              {"image": "d", "picture": "a priest with glowing eyes", "hook": True}]
    assert cinema.scariest(scenes) == "c"  # never the closing twist
    assert cinema.scariest([scenes[0], scenes[1], scenes[3]]) == "b"
    frame = cinema.Image.new("RGB", (86, 153), (120, 40, 40))
    frame.save(tmp_path / "face.png")
    clip = tmp_path / "reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=1080x1920:r=30:d=1",
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-shortest", "-pix_fmt", "yuv420p", str(clip)], check=True)
    cinema.cold_open([{"image": str(tmp_path / "face.png"), "picture": "x"}], clip, seconds=1.0)
    seconds = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)],
                             capture_output=True, text=True, check=True).stdout
    assert 1.9 < float(seconds) < 2.2


def test_free_movement_is_spent_on_people_at_hooks_first():
    shots = [{"cast": []}, {"cast": ["raghu"]}, {"cast": [], "hook": True}, {"cast": ["amma"], "hook": True}]
    assert cinema.movement_order(shots) == [3, 1]
