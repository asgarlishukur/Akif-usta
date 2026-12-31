import pytest

from akif import telegram_status


@pytest.fixture(autouse=True)
def no_real_telegram(monkeypatch, tmp_path):
    """A session that has the real bot token must never message the owner from a test."""
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setattr(telegram_status, "TOKEN_FILE", tmp_path / "no-token")
    monkeypatch.setattr(telegram_status, "SHARED", tmp_path / "shared-telegram")
