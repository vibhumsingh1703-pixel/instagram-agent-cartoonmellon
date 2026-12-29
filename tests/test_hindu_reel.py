import json
from pathlib import Path

from src import hindu_reel


def test_channel_always_selects_hindu_theme():
    assert hindu_reel.choose_hindu_genre([], hour=14) == "mythology"
    assert hindu_reel.choose_hindu_genre([{"genre": "mythology"}], hour=14) == "history"
    assert hindu_reel.choose_hindu_genre([{"genre": "history"}, {"genre": "horror"}], hour=14) == "mythology"
    assert hindu_reel.choose_hindu_genre([{"genre": "mythology"}], hour=19) == "horror"


def test_curated_topic_queue_is_hindu_only_and_has_multiple_pillars():
    topics = json.loads((Path(__file__).parents[1] / "data/topics.json").read_text(encoding="utf-8"))["topics"]
    assert topics
    assert {topic["genre"] for topic in topics} == set(hindu_reel.KINDS)
    pillars = {topic["pillar"] for topic in topics}
    assert {"Ramayana", "Mahabharata", "Bhagavad Gita", "Puranas"}.issubset(pillars)
    assert all(topic.get("hook") and topic.get("idea") for topic in topics)


def test_story_writer_uses_planned_subject_and_accuracy_rules(monkeypatch):
    captured = {}

    class Response:
        status_code = 200
        ok = True

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps({
                "title": "धर्म का प्रश्न",
                "caption": "एक प्रश्न। कहानी, चित्र और वॉइसओवर AI की सहायता से बनाए गए हैं। #CartoonMellon",
                "source_note": "Mahabharata tradition",
                "spiritual_takeaway": "धर्म का निर्णय सरल नहीं होता।",
                "scenes": [{"line": "धर्म का मार्ग कभी-कभी कठिन क्यों होता है?"}] * 4
            }, ensure_ascii=False)}]}}]}

    def fake_post(url, **kwargs):
        captured["prompt"] = kwargs["json"]["contents"][0]["parts"][0]["text"]
        return Response()

    monkeypatch.setattr(hindu_reel.requests, "post", fake_post)
    monkeypatch.setattr(hindu_reel.reel, "validate", lambda story: story)
    story = hindu_reel.write_hindu_story("mythology", [], None, "Draupadi's question in the royal court")
    assert story["genre"] == "mythology"
    assert "Draupadi's question in the royal court" in captured["prompt"]
    assert "Never invent a Sanskrit shloka" in captured["prompt"]
    assert "cinematic animated sequence" in captured["prompt"]
