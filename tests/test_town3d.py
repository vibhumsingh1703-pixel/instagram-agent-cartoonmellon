from src import reel
from src.town3d import cast, film, props, score, world
from src.town3d import engine as E


def test_every_set_person_and_item_renders():
    M = E.Materials()
    for i, name in enumerate(world.SETS):
        story = {"title": "t", "scenes": [film.normalize({"line": "a b", "set": name, "people": [{"who": "milo"}]})]}
        assert film.Scene(M, story, 0, 1.0, []).set.static.verts, name
    batch = E.Batch()
    for who in cast.CAST:
        for action in cast.ACTIONS:
            cast.character(batch, M, who, E.identity(), action, "smile", 0.4)
    for item in props.ITEMS:
        props.build(batch, M, item, E.identity(), 1.2, None, {"open": True, "mood": "angry"})


def test_a_scene_becomes_a_picture():
    story = {"title": "t", "scenes": [film.normalize({
        "line": "Look!", "set": "bedroom", "shot": "medium", "people": [{"who": "Grandpa Otis", "do": "hold"}],
        "props": [{"item": "magic pill"}, {"item": "monster"}], "pill": "DAY 1", "bubble": "Run!"})]}
    picture = film.Scene(E.Materials(), story, 0, 1.0, [("look!", 0.0, 1.0)]).draw(0.6)
    assert picture.shape == (film.HEIGHT, film.WIDTH, 3) and picture.std() > 20


def test_bad_choices_from_the_writer_are_replaced():
    scene = film.normalize({"line": "x", "set": "mars", "shot": 3, "people": ["nobody", "ruby"],
                            "props": ["nothing", "glowing sword"], "fx": "boom"})
    assert scene["set"] == "street" and scene["shot"] == "medium" and scene["fx"] == "none"
    assert [p["who"] for p in scene["people"]] == ["ruby"] and [p["item"] for p in scene["props"]] == ["sword"]
    assert film.normalize(scene) == scene


def test_scenes_and_captions_follow_the_pauses():
    lines = ["one two", "three four", "five six"]
    silences = [(1.9, 2.3), (4.4, 4.8)]
    durations = reel.align_scenes(lines, 7.0, silences)
    assert len(durations) == 3 and abs(durations[0] - 2.24) < 0.01 and abs(durations[1] - 2.5) < 0.01
    words = reel.word_timings(lines, durations, silences)
    assert [w[0] for w in words[1]] == ["three", "four"] and words[1][0][1] < 0.2


def test_the_cliffhanger_is_followed_by_part_two():
    first = {"genre": "town", "part": 1, "title": "t", "lines": ["a"]}
    assert reel.pending_part([first, {"genre": "science"}]) is first
    assert reel.pending_part([first, {**first, "part": 2}]) is None
    assert "PART 2" in reel.story_prompt("town", [first], None, None, first)


def test_every_genre_asks_for_hooks_throughout():
    for genre in reel.SEQUENCE:
        assert "4 to 5 hooks" in reel.story_prompt(genre, [], None, "idea")


def test_soundtrack_covers_the_reel(tmp_path):
    scenes = [{"music": m, "sfx": "roar", "pill": "X", "hook": True} for m in film.MUSIC]
    score.soundtrack(scenes, [1.0] * len(scenes), tmp_path / "bed.wav")
    assert (tmp_path / "bed.wav").stat().st_size > 4 * 44100 * 2
