import random

from src import reel


def test_validate_replaces_unknown_art():
    story = {"title": "t", "caption": "c", "scenes": [{"line": "नमस्ते", "background": "x", "characters": ["y"]}] * 4}
    scene = reel.validate(story)["scenes"][0]
    assert scene["background"] == "village_night" and scene["characters"] == ["man"]


def test_every_genre_is_tried_before_repeating():
    assert reel.choose_genre([{"genre": "horror"}], random.Random(0)) == "mythology"


def test_planned_topics_are_used_once_and_expire():
    first = reel.next_topic([], "2026-12-22")
    assert first["genre"] == "horror"
    assert reel.next_topic([{"idea": first["idea"]}], "2026-12-22")["genre"] == "town"
    assert reel.next_topic([], "2027-02-01") is None


def test_one_voice_model_for_the_whole_reel(tmp_path, monkeypatch):
    calls = []

    def fake(line, path, model):
        calls.append(model)
        if model == reel.TTS_MODELS[0] and line == "b":
            raise RuntimeError("limit")
        return 1.0

    monkeypatch.setattr(reel, "speak", fake)
    reel.narrate(["a", "b"], tmp_path)
    assert calls[-2:] == [reel.TTS_MODELS[1]] * 2


def test_genre_always_switches():
    reels = [{"genre": g, "score": 1} for g in reel.GENRES] + [{"genre": "horror", "score": 99}]
    assert all(reel.choose_genre(reels, random.Random(i)) != "horror" for i in range(30))
