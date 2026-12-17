"""Tests for config.yaml loading, NewsService, and one-shot run_agent workflow."""

from unittest.mock import MagicMock, patch

from src.config import AppConfig, load_yaml_config, validate_runtime_config
from src.services.news_service import NewsService


def test_load_yaml_config_and_validate() -> None:
    yaml_cfg = load_yaml_config()
    assert yaml_cfg["weather"]["city"] == "Chennai"
    assert yaml_cfg["news"]["indian"]["max_articles"] == 2
    assert yaml_cfg["news"]["international"]["max_articles"] == 2
    assert yaml_cfg["execution"]["send_on_run"] is True

    app_cfg = AppConfig()
    errors = validate_runtime_config(yaml_cfg, app_cfg)
    assert errors == []


def test_news_service_deduplicates_and_limits() -> None:
    cfg = AppConfig()
    cfg.gnews_api_key = "dummy_key"
    service = NewsService(cfg)

    in_resp = MagicMock()
    in_resp.raise_for_status.return_value = None
    in_resp.json.return_value = {
        "articles": [
            {"title": "IN 1", "description": "D1", "url": "https://ex.com/1", "publishedAt": "2026-12-17", "source": {"name": "S1"}},
            {"title": "IN 2", "description": "D2", "url": "https://ex.com/2", "publishedAt": "2026-12-17", "source": {"name": "S2"}},
        ]
    }
    world_resp = MagicMock()
    world_resp.raise_for_status.return_value = None
    world_resp.json.return_value = {
        "articles": [
            {"title": "IN 1", "description": "Dup", "url": "https://ex.com/1", "publishedAt": "2026-12-17", "source": {"name": "S1"}},
            {"title": "W 1", "description": "WD1", "url": "https://ex.com/w1", "publishedAt": "2026-12-17", "source": {"name": "WS1"}},
            {"title": "W 2", "description": "WD2", "url": "https://ex.com/w2", "publishedAt": "2026-12-17", "source": {"name": "WS2"}},
        ]
    }

    with patch("src.services.news_service.requests.get", side_effect=[in_resp, world_resp]):
        res = service.fetch_indian_and_international()

    assert len(res["indian"]) == 2
    assert len(res["international"]) == 2
    assert {a.url for a in res["international"]} == {"https://ex.com/w1", "https://ex.com/w2"}
