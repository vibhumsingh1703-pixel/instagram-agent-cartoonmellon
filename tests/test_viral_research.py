from src import viral_research


class Reply:
    def __init__(self, ok, data=None):
        self.ok, self.data, self.status_code, self.text = ok, data or {}, 200 if ok else 400, "no"

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


class Instagram:
    def get(self, url, **kwargs):
        if url.endswith("ig_hashtag_search"):
            return Reply(True, {"data": [{"id": "1"}]})
        return Reply(True, {"data": [{"media_type": "VIDEO", "like_count": 9, "caption": "A door knocks\nmore"},
                                     {"media_type": "IMAGE", "like_count": 99, "caption": "still"}]})


def test_hooks_come_from_reels_only():
    hooks = viral_research.instagram_hooks("u", "town", Instagram())
    assert hooks and all("A door knocks" in line and "still" not in line for line in hooks)


def test_unavailable_sources_never_stop_a_reel():
    class Refused:
        def get(self, url, **kwargs):
            if "news" in url:
                raise viral_research.requests.ConnectionError()
            return Reply(False)

    assert viral_research.instagram_hooks("u", "town", Refused()) == []
    assert viral_research.news_notes(Refused()) == []
