from src import noir, reel


def test_every_shot_draws():
    for shot in noir.SHOTS:
        assert noir.scene_art({"shot": shot}).size[0] > noir.W


def test_unknown_shot_falls_back():
    scene = {"line": "x", "shot": "rocket", "who": "robot"}
    story = {"title": "t", "caption": "c", "scenes": [dict(scene) for _ in range(4)]}
    first = reel.validate(story)["scenes"][0]
    assert first["shot"] == "house" and "who" not in first
