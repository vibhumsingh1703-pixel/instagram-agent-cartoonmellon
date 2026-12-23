from src import toy3d


def test_every_stage_and_shot_renders():
    for stage in toy3d.STAGES:
        background = toy3d.sky(toy3d.THEMES[stage], stage)
        objects, flats = toy3d.scenery(stage, 1)
        for shot in toy3d.SHOTS:
            scene = {"stage": stage, "shot": shot, "people": ["hero", "friend"], "action": "walk"}
            assert toy3d.frame(scene, background, objects, flats, stage, 0.5, 0.5).size == (toy3d.W, toy3d.H)
