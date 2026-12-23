from src import noir, reel


def test_every_shot_draws():
    for shot in noir.SHOTS:
        assert noir.scene_art({"shot": shot}).size[0] > noir.W


def test_unknown_shot_falls_back():
    scene = {"line": "x", "shot": "rocket", "who": "robot"}
    story = {"title": "t", "caption": "c", "scenes": [dict(scene) for _ in range(4)]}
    first = reel.validate(story)["scenes"][0]
    assert first["shot"] == "house" and "who" not in first


def test_story_scenes_move():
    for shot in noir.SHOTS:
        base, parts = noir.scene_layers({"shot": shot, "figure": True, "plate": "roti"})
        first, later = noir.compose(base, parts, 0.1, 0.02), noir.compose(base, parts, 1.3, 0.5)
        assert first.tobytes() != later.tobytes(), shot
