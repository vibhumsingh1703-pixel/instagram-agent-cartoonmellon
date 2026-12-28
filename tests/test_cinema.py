import io
import wave
from pathlib import Path

from PIL import Image

from src import characters, cinema, devotion, effects, motion

STORY = {"title": "t", "caption": "c", "scenes": [{"line": "एक"}, {"line": "दो"}, {"line": "तीन"}]}


def _png():
    buffer = io.BytesIO()
    Image.new("RGB", (86, 153), (200, 120, 40)).save(buffer, "PNG")
    return buffer.getvalue()


def _setup(monkeypatch, tmp_path, verdict):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "b")
    monkeypatch.setattr(cinema.agent, "ROOT", tmp_path)
    shot = {"picture": "Hanuman leaps", "cast": ["hanuman"], "move": "push_in", "effect": "dust"}
    monkeypatch.setattr(cinema, "plan", lambda story: {"deity": "hanuman", "shots": [dict(shot) for _ in range(3)]})
    monkeypatch.setattr(cinema, "paint", lambda *a: _png())
    monkeypatch.setattr(cinema, "check", verdict)

    def offline():
        raise cinema.video.OutOfTime("offline")

    monkeypatch.setattr(cinema.video, "connect", offline)


def test_checked_pictures_end_on_the_verse(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, lambda *a: (True, ""))
    story = cinema.direct(STORY)
    assert cinema.ready(story) and len(story["scenes"]) == 4
    assert story["scenes"][-1]["verse"] == characters.DEITIES["hanuman"][1]
    assert story["music"] == "heroic" and characters.DEITIES["hanuman"][1] in story["caption"]


def test_rejected_pictures_are_never_used(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, lambda *a: (False, "extra arm"))
    assert cinema.direct(STORY) == STORY


def test_a_check_that_cannot_run_blocks_the_picture(monkeypatch, tmp_path):
    def broken(*a):
        raise RuntimeError("limit")

    _setup(monkeypatch, tmp_path, broken)
    assert not cinema.ready(cinema.direct(STORY))


def test_every_deity_has_a_look_for_the_closing_shot():
    for key in characters.DEITIES:
        assert key in characters.LOOKS or key in ("gita", "devi")


def test_music_is_as_long_as_the_reel(tmp_path):
    for mood in [*devotion.MOODS, "silent"]:
        devotion.music(mood, 3.0, tmp_path / "bed.wav")
        with wave.open(str(tmp_path / "bed.wav")) as audio:
            assert audio.getnframes() / audio.getframerate() >= 3.0


def test_camera_stays_inside_the_picture():
    image = Image.new("RGB", (cinema.W, cinema.H), (10, 200, 10))
    for move in cinema.MOVES:
        for p in (0.0, 1.0):
            assert cinema.frame_of(image, move, p, 0.0).getpixel((0, 0)) == (10, 200, 10)


def test_water_only_changes_below_the_horizon():
    picture = Image.new("RGB", (cinema.W, cinema.H), (30, 60, 120))
    picture.paste((220, 180, 90), (0, 0, cinema.W, 900))
    surface = effects.Surface(picture, water_top=0.6, light=(0.5, 0.2))
    wet = surface.water(surface.picture, 1.0)
    assert wet.getpixel((10, 100)) == surface.picture.getpixel((10, 100))
    assert wet.tobytes() != surface.picture.tobytes()
    assert surface.air(surface.relight(0.5), 0.5).size == (cinema.W, cinema.H)


def test_nonsense_water_and_light_positions_are_ignored():
    assert cinema._hints({"water_top": 0.1, "light": [3, "a"]}) == {}
    assert cinema._hints({"water_top": 0.7, "light": [0.5, 0.2]}) == {"water_top": 0.7, "light": (0.5, 0.2)}


def test_a_used_up_allowance_stops_at_the_first_refusal(monkeypatch, tmp_path):
    calls = []

    def refuse(*a):
        calls.append(a)
        raise RuntimeError("you have used up your daily free allocation of 10,000 neurons")

    _setup(monkeypatch, tmp_path, lambda *a: (True, ""))
    monkeypatch.setattr(cinema, "paint", refuse)
    assert cinema.direct(STORY) == STORY and len(calls) == 1


def test_shots_get_a_second_pose_when_switched_on(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, lambda *a: (True, ""))
    monkeypatch.setattr(cinema, "POSE_SWITCHING", True)
    story = cinema.direct(STORY)
    assert all(Path(s["pose"]).exists() for s in story["scenes"])


def test_a_recomposed_second_pose_is_dropped():
    dark, light = Image.new("RGB", (96, 170), (0, 0, 0)), Image.new("RGB", (96, 170), (255, 255, 255))
    assert motion.alike(dark, dark) and not motion.alike(dark, light)


def test_the_figure_moves_between_poses():
    first = Image.new("RGB", (200, 300), (20, 20, 20))
    second = first.copy()
    first.paste((230, 200, 90), (60, 100, 110, 160))
    second.paste((230, 200, 90), (72, 100, 122, 160))
    poses = motion.Poses(first, second)
    middle = poses.at(0.5)
    assert middle.tobytes() not in (first.tobytes(), second.tobytes())
    assert motion.weight(0) == 0 and motion.weight(1.2) == 1


def test_history_has_no_verse_and_gets_clips(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path, lambda *a: (True, ""))
    monkeypatch.setattr(cinema.video, "connect", lambda: object())
    monkeypatch.setattr(cinema.video, "animate", lambda client, path, action, destination: destination)
    monkeypatch.setattr(cinema.video, "sample", lambda clip: _png())
    story = cinema.direct({**STORY, "genre": "history"})
    assert len(story["scenes"]) == 3 and all(s["clip"] for s in story["scenes"])
    assert story["caption"] == "c" and story["music"] == "heroic"


def test_no_free_video_time_keeps_the_pictures(monkeypatch, tmp_path):
    def refuse():
        raise cinema.video.OutOfTime("quota")

    _setup(monkeypatch, tmp_path, lambda *a: (True, ""))
    monkeypatch.setattr(cinema.video, "connect", refuse)
    story = cinema.direct(STORY)
    assert cinema.ready(story) and not any("clip" in s for s in story["scenes"])
