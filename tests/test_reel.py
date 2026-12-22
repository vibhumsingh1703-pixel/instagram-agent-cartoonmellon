import random

from src import reel


def test_validate_replaces_unknown_art():
    story = {"title": "t", "caption": "c", "scenes": [{"line": "नमस्ते", "background": "x", "characters": ["y"]}] * 4}
    scene = reel.validate(story)["scenes"][0]
    assert scene["background"] == "village_night" and scene["characters"] == ["man"]


def test_every_genre_is_tried_before_repeating():
    assert reel.choose_genre([{"genre": "horror"}], random.Random(0)) == "mythology"
