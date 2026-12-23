from src import toy3d


def test_every_stage_and_shot_renders():
    for stage in toy3d.STAGES:
        background = toy3d.sky(toy3d.THEMES[stage], stage)
        objects, flats = toy3d.scenery(stage, 1)
        for shot in toy3d.SHOTS:
            scene = {"stage": stage, "shot": shot, "people": ["hero", "friend"], "action": "walk"}
            assert toy3d.frame(scene, background, objects, flats, stage, 0.5, 0.5).size == (toy3d.W, toy3d.H)


def test_actions_and_objects_change_the_picture():
    background = toy3d.sky(toy3d.THEMES["bedroom"], "bedroom")
    objects, flats = toy3d.scenery("bedroom", 1)

    def draw(**extra):
        scene = {"stage": "bedroom", "shot": "medium", "people": ["hero"], **extra}
        return toy3d.frame(scene, background, objects, flats, "bedroom", 1.0, 0.5).tobytes()

    for action in toy3d.ACTIONS:
        draw(action=action)
    for item in toy3d.ITEMS:
        draw(props=[{"item": item, "place": "right"}])
    assert draw(props=[{"item": "clock", "place": "above"}]) != draw()
    draw(props=[{"item": "odd", "blocks": [{"v": [0, 1, 0, 1, 1, 1], "color": "#ff0000"}, {"v": "x"}]}])
