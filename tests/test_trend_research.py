from __future__ import annotations

import unittest
from unittest.mock import Mock

import requests

from src.trend_research import research_instagram_trends


class TrendResearchTests(unittest.TestCase):
    def test_collects_public_rss_items_without_api_key(self):
        response = Mock()
        response.content = b"""<?xml version="1.0"?><rss><channel>
        <item><title>Animated short film trend</title><link>https://example.org/story</link>
        <pubDate>Mon, 21 Dec 2026 10:00:00 GMT</pubDate>
        <description>Creators discuss visual storytelling.</description></item>
        </channel></rss>"""
        response.raise_for_status.return_value = None
        session = Mock()
        session.get.return_value = response

        result = research_instagram_trends(session)

        self.assertIn("Animated short film trend", result)
        self.assertIn("https://example.org/story", result)
        self.assertIn("not verified Instagram engagement metrics", result)
        self.assertEqual(session.get.call_count, 3)

    def test_returns_none_when_all_feeds_fail(self):
        session = Mock()
        session.get.side_effect = requests.RequestException("offline")
        self.assertIsNone(research_instagram_trends(session))

    def test_skips_invalid_feed_and_uses_valid_feed(self):
        bad = Mock()
        bad.content = b"not xml"
        bad.raise_for_status.return_value = None
        good = Mock()
        good.content = b"<rss><channel><item><title>Fresh cartoon idea</title></item></channel></rss>"
        good.raise_for_status.return_value = None
        session = Mock()
        session.get.side_effect = [bad, good, requests.RequestException("offline")]

        result = research_instagram_trends(session)

        self.assertIn("Fresh cartoon idea", result)


if __name__ == "__main__":
    unittest.main()
