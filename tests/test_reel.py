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
    first = reel.next_topic([], "2026-12-22", "mythology")
    assert first["genre"] == "mythology"
    assert reel.next_topic([{"idea": first["idea"]}], "2026-12-22", "mythology")["idea"] != first["idea"]
    assert reel.next_topic([], "2029-01-01", "mythology") is None


def test_a_hand_upload_reel_does_not_stall_the_queue(tmp_path, monkeypatch):
    ledger, posted = {"reels": []}, []
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("SCHEDULE_CRON", raising=False)
    monkeypatch.setattr(reel, "OUTPUT", tmp_path)
    monkeypatch.setattr(reel.agent, "require_secrets", lambda: None)
    monkeypatch.setattr(reel.agent, "resolve_instagram_user_id", lambda: "1")
    monkeypatch.setattr(reel.agent, "read_json", lambda path, default: ledger if path == reel.LEDGER else {
        "topics": [{"genre": "mythology", "idea": idea, "until": "2099-01-01"}
                   for idea in ("Hanuman leaps", "Hanuman again", "Bharata waits")]})
    monkeypatch.setattr(reel, "choose_genre", lambda reels: "mythology")
    monkeypatch.setattr(reel, "research_instagram_trends", lambda: None)
    monkeypatch.setattr(reel.viral_research, "research", lambda user, genre: "")
    monkeypatch.setattr(reel, "write_story", lambda *a: {"title": "t", "caption": "c", "scenes": []})
    monkeypatch.setattr(reel, "build", lambda story, video, voiced: video.write_bytes(b"v"))
    monkeypatch.setattr(reel, "publish", lambda *a: posted.append(a) or "media")
    monkeypatch.setattr(reel, "record", lambda book, entry: book["reels"].append(entry))
    reel.main()
    assert [r["idea"] for r in ledger["reels"]] == ["Hanuman leaps", "Bharata waits"]
    assert len(posted) == 1 and (tmp_path / "hanuman_publish_pack/reel.mp4").exists()


def test_whole_story_uses_one_voice_request(tmp_path, monkeypatch):
    calls = []

    def fake(text, path, model, voice):
        assert voice == "Charon"
        calls.append(model)
        if model == reel.TTS_MODELS[0]:
            raise RuntimeError("limit")
        return 10.0

    monkeypatch.setattr(reel, "speak", fake)
    monkeypatch.setattr(reel, "find_pauses", lambda path: [4.8])
    voices, durations = reel.narrate(["aaaa", "bbbb"], tmp_path, "mythology")
    assert calls == list(reel.TTS_MODELS[:2])
    assert len(voices) == 1 and durations[0] == 4.8


def test_daily_schedule_triggers_have_distinct_slots():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    now = datetime(2026, 12, 22, 19, 31, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert reel.slot_key(now, "30 9 * * *") == "2026-12-22-15:00"
    for retry in ("55 13 * * *", "10 14 * * *", "25 14 * * *"):
        assert reel.slot_key(now, retry) == "2026-12-22-19:30"
    assert reel.slot_key(now, None) == "2026-12-22-19:30"


def test_manual_slot_uses_nearest_scheduled_time():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("Asia/Kolkata")
    assert reel.slot_key(datetime(2026, 12, 22, 15, 10, tzinfo=tz)) == "2026-12-22-15:00"
    assert reel.slot_key(datetime(2026, 12, 22, 19, 40, tzinfo=tz)) == "2026-12-22-19:30"


def test_narrate_falls_back_to_offline_espeak_after_gemini_limits(tmp_path, monkeypatch):
    calls = []
    def fail_gemini(text, path, model, voice):
        calls.append(model)
        raise RuntimeError("quota exhausted")
    monkeypatch.setattr(reel, "speak", fail_gemini)
    def fake_run(command, **kwargs):
        if command[0] == "espeak-ng":
            from pathlib import Path
            Path(command[command.index("-w") + 1]).write_bytes(b"fake wav")
            return type("Result", (), {"stdout": "", "stderr": ""})()
        if command[0] == "ffprobe":
            return type("Result", (), {"stdout": "2.5", "stderr": ""})()
        raise AssertionError(command)
    monkeypatch.setattr(reel.subprocess, "run", fake_run)
    voices, durations = reel.narrate(["यह एक कहानी है", "और यह उसका अंत है"], tmp_path, "mythology")
    assert calls == list(reel.TTS_MODELS)
    assert len(voices) == 2 and durations == [2.75, 2.75]


def test_early_runs_wait_for_their_slot():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from src import reel
    early = datetime(2026, 12, 24, 13, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
    slot = reel.slot_key(early, "40 7 * * *")
    assert slot == "2026-12-24-15:00"
    assert reel.wait_seconds(early, slot) == 90 * 60 - reel.BUILD_SECONDS
    assert reel.wait_seconds(early.replace(hour=16), slot) == 0


def test_a_refused_upload_is_sent_by_link(monkeypatch, tmp_path):
    calls = []

    def meta(method, path, **kwargs):
        calls.append((path, kwargs.get("data")))
        return {"id": "box", "status_code": "FINISHED"}

    refused = type("R", (), {"ok": False, "status_code": 400, "text": "no"})()
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setattr(reel.agent, "meta_request", meta)
    monkeypatch.setattr(reel.requests, "post", lambda *a, **k: refused)
    monkeypatch.setattr(reel.time, "sleep", lambda s: None)
    monkeypatch.setattr(reel, "host", lambda video: "https://example/reel.mp4")
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    assert reel.publish("u", "c", video, True) == "box"
    assert any(data and data.get("video_url") == "https://example/reel.mp4" for _, data in calls)
