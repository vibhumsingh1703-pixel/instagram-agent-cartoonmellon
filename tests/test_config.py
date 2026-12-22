import json
from pathlib import Path


def test_brand_config_targets_creator_account_and_meta_api():
    config = json.loads(Path("config/brand.json").read_text(encoding="utf-8"))
    assert config["account"] == "cartoonmellon"
    assert config["account_type"] == "creator"
    assert config["timezone"] == "Asia/Kolkata"
    assert config["publishing_provider"] == "meta_instagram_unified_login_api"


def test_publication_ledger_is_valid():
    ledger = json.loads(Path("data/published.json").read_text(encoding="utf-8"))
    assert isinstance(ledger["published_dates"], list)


def test_agent_uses_unified_login_graph_and_resolves_account():
    source = Path("src/agent.py").read_text(encoding="utf-8")
    assert "https://graph.facebook.com/" in source
    assert "me/assigned_instagram_accounts" in source
    assert "instagram_user_id}/media_publish" in source
    assert "graph.instagram.com" not in source


def test_agent_uses_free_generation_providers_not_openai():
    source = Path("src/agent.py").read_text(encoding="utf-8")
    workflow = Path(".github/workflows/daily.yml").read_text(encoding="utf-8")
    assert "generativelanguage.googleapis.com" in source
    assert "image.pollinations.ai" in source
    assert "GEMINI_API_KEY" in source
    assert "OPENAI_API_KEY" not in source
    assert "OPENAI_API_KEY" not in workflow


def test_agent_has_no_metricool_dependency():
    source = Path("src/agent.py").read_text(encoding="utf-8")
    assert "METRICOOL_API_TOKEN" not in source
    assert "media_publish" in source
    assert "INSTAGRAM_ACCESS_TOKEN" in source


def test_workflow_expressions_are_not_escaped():
    for workflow in Path(".github/workflows").glob("*.yml"):
        assert "\\${{" not in workflow.read_text(encoding="utf-8"), workflow.name
