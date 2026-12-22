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
