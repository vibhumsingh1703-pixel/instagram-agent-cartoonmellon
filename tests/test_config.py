import json
from pathlib import Path


def test_brand_config_targets_creator_account():
    config = json.loads(Path("config/brand.json").read_text(encoding="utf-8"))
    assert config["account"] == "cartoonmellon"
    assert config["account_type"] == "creator"
    assert config["timezone"] == "Asia/Kolkata"


def test_publication_ledger_starts_empty():
    ledger = json.loads(Path("data/published.json").read_text(encoding="utf-8"))
    assert ledger["published_dates"] == []
