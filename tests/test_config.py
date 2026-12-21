import json
from pathlib import Path


def test_brand_config_targets_creator_account_and_meta_api():
    config = json.loads(Path("config/brand.json").read_text(encoding="utf-8"))
    assert config["account"] == "cartoonmellon"
    assert config["account_type"] == "creator"
    assert config["timezone"] == "Asia/Kolkata"
    assert config["publishing_provider"] == "meta_instagram_login_api"


def test_publication_ledger_starts_empty():
    ledger = json.loads(Path("data/published.json").read_text(encoding="utf-8"))
    assert ledger["published_dates"] == []


def test_agent_has_no_metricool_dependency():
    source = Path("src/agent.py").read_text(encoding="utf-8")
    assert "METRICOOL_API_TOKEN" not in source
    assert "media_publish" in source
    assert "INSTAGRAM_ACCESS_TOKEN" in source
