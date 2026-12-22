from src import reel


def test_validate_replaces_unknown_art():
    story = {"title": "t", "caption": "c", "scenes": [{"line": "नमस्ते", "background": "x", "characters": ["y"]}] * 4}
    scene = reel.validate(story)["scenes"][0]
    assert scene["background"] == "village_night" and scene["characters"] == ["man"]


def test_genres_follow_the_sequence_and_repeat():
    reels, seen = [], []
    for _ in range(len(reel.SEQUENCE) + 1):
        seen.append(reel.choose_genre(reels))
        reels.append({"genre": seen[-1]})
    assert seen == [*reel.SEQUENCE, reel.SEQUENCE[0]]


def test_planned_topics_match_the_genre_and_are_used_once():
    first = reel.next_topic([], "2026-12-22", "horror")
    assert first["genre"] == "horror"
    assert reel.next_topic([{"idea": first["idea"]}], "2026-12-22", "horror") is None
    assert reel.next_topic([], "2027-02-01", "horror") is None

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
