from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.trend_research import research_instagram_trends


class TrendResearchTests(unittest.TestCase):
    def test_missing_key_skips_research(self):
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": ""}):
            self.assertIsNone(research_instagram_trends())

    def test_returns_agent_output_text(self):
        response = Mock(output_text="  Recent story hooks to test.  ", id="resp_test")
        client = Mock()
        client.responses.create.return_value = response
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test-key"}), patch(
            "src.trend_research.Perplexity", return_value=client
        ):
            result = research_instagram_trends()
        self.assertEqual(result, "Recent story hooks to test.")
        client.responses.create.assert_called_once()
        self.assertEqual(client.responses.create.call_args.kwargs["effort"], "low")

    def test_api_failure_degrades_without_raising(self):
        client = Mock()
        client.responses.create.side_effect = RuntimeError("simulated provider failure")
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test-key"}), patch(
            "src.trend_research.Perplexity", return_value=client
        ):
            self.assertIsNone(research_instagram_trends())


if __name__ == "__main__":
    unittest.main()
