import os
from pathlib import Path
import pytest

def test_config_defaults(monkeypatch):
    # Ensure environment variables are clear for defaults
    for env_k in ["TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_PHONE", "TELEGRAM_BOT_TOKEN", "MIN_GAP_SECONDS", "FRESHNESS_WINDOW_MINUTES", "DUPLICATE_WINDOW_HOURS", "BOT_PAUSED"]:
        monkeypatch.delenv(env_k, raising=False)

    from app.config import Config
    cfg = Config()

    assert cfg.telegram_bot_token is None
    assert cfg.min_gap_seconds == 30
    assert cfg.freshness_window_minutes == 10
    assert cfg.duplicate_window_hours == 24
    assert cfg.bot_paused is False
    assert cfg.dashboard_host == "127.0.0.1"
    assert cfg.dashboard_port == 8000
    assert Path(cfg.db_path).name == "dealbot.db"

def test_config_env_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("TELEGRAM_API_ID", "123456")
    monkeypatch.setenv("TELEGRAM_API_HASH", "test_hash_abc")
    monkeypatch.setenv("TELEGRAM_PHONE", "+919876543210")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:ABC-DEF_bot_token")
    monkeypatch.setenv("MIN_GAP_SECONDS", "15")
    monkeypatch.setenv("FRESHNESS_WINDOW_MINUTES", "5")
    monkeypatch.setenv("DUPLICATE_WINDOW_HOURS", "12")
    monkeypatch.setenv("BOT_PAUSED", "true")
    test_db = str(tmp_path / "custom.db")
    monkeypatch.setenv("DB_PATH", test_db)

    from app.config import Config
    cfg = Config()

    assert cfg.telegram_api_id == 123456
    assert cfg.telegram_api_hash == "test_hash_abc"
    assert cfg.telegram_phone == "+919876543210"
    assert cfg.telegram_bot_token == "123456:ABC-DEF_bot_token"
    assert cfg.min_gap_seconds == 15
    assert cfg.freshness_window_minutes == 5
    assert cfg.duplicate_window_hours == 12
    assert cfg.bot_paused is True
    assert cfg.db_path == Path(test_db)
