from src import noir, reel, stage2d


def test_every_place_pose_and_item_draws():
    for i, setting in enumerate(stage2d.SETTINGS):
        stage2d.backdrop(setting, stage2d.TIMES[i % 3], i)
    canvas = noir.Canvas((0, 0, 0), (9, 9, 9))
    for item in stage2d.ITEMS:
        stage2d.draw_prop(canvas, item, 540, 700, 120)


def test_scene_is_built_from_the_script_and_moves():
    story = {"title": "t", "caption": "c", "cast": [{"name": "Meera", "age": "child", "gender": "female"}],
             "scenes": [{"line": f"line {i}", "setting": "kitchen", "time": "night",
                         "people": [{"name": "Meera", "pose": pose, "mood": "happy", "place": "left"}],
                         "props": [{"item": "cat", "place": "right", "motion": "bounce"},
                                   {"item": "odd", "place": "top", "shapes": [{"kind": "rect", "v": [-9, -9, 9, 9]},
                                                                             {"kind": "polygon", "v": ["x"]}]}]}
                        for i, pose in enumerate(("sit", "lie", "run", "wave"))]}
    for scene in reel.validate(story)["scenes"]:
        assert scene["people"][0]["age"] == "child"
        base, parts = noir.scene_layers(scene, 3)
        assert noir.compose(base, parts, 0.2, 0.1).tobytes() != noir.compose(base, parts, 1.5, 0.6).tobytes()


def test_objects_stay_off_faces():
    person = {"name": "a", "age": "adult", "pose": "stand"}
    scene = {"props": [{"item": "phone", "place": "center"}, {"item": "stove", "place": "bottom", "size": "large"}]}
    for prop, x, y, size, behind, still in stage2d.arrange(scene, [(person, 540)]):
        assert x != 540 and y + size <= stage2d.FLOOR + 1
    held = stage2d.arrange(scene, [({**person, "pose": "hold"}, 540)])[0]
    assert held[1] == 540 and held[2] > 800
