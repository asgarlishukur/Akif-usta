"""Deploy-time Telegram connection script (.github/scripts/telegram_setup.py) with a fake Telegram API."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("telegram_setup", Path(__file__).resolve().parents[2] / ".github" / "scripts" / "telegram_setup.py")
ts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ts)


class FakeTelegram:
    def __init__(self, updates, hook=""):
        self.updates, self.hook, self.calls = updates, hook, []

    def __call__(self, method, params):
        self.calls.append(method)
        if method == "getMe":
            return {"ok": True}
        if method == "getWebhookInfo":
            return {"ok": True, "result": {"url": self.hook}}
        if method == "getUpdates":
            return {"ok": not self.hook, "result": self.updates}
        if method == "setWebhook":
            assert params["secret_token"] == "s" and params["allowed_updates"] == ["message", "callback_query"]
            self.hook = params["url"]
            return {"ok": True}
        raise AssertionError(method)


def start(chat, text="/start", kind="private"):
    return {"message": {"chat": {"id": chat, "type": kind}, "text": text}}


def test_detects_the_single_owner_and_sets_the_webhook():
    tg = FakeTelegram([start(42), start(42), start(7, kind="group"), start(9, text="hi")])
    r = ts.setup(tg, "https://w.example", "s", None)
    assert r["owner"] == "42" and r["owner_detected"] is True
    assert tg.hook == "https://w.example/telegram/webhook"


def test_refuses_when_two_people_sent_start():
    with pytest.raises(ts.SetupError):
        ts.setup(FakeTelegram([start(1), start(2)]), "https://w.example", "s", None)


def test_refuses_when_nobody_sent_start():
    with pytest.raises(ts.SetupError):
        ts.setup(FakeTelegram([]), "https://w.example", "s", None)


def test_redeploy_keeps_existing_owner_and_webhook():
    tg = FakeTelegram([], hook="https://w.example/telegram/webhook")
    r = ts.setup(tg, "https://w.example", "s", None)
    assert r["owner"] is None and r["webhook_was_set"] is True and "getUpdates" not in tg.calls


def test_main_never_prints_secrets(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(ts, "http_api", lambda token: FakeTelegram([start(42)]))
    out = tmp_path / "owner"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:SECRET")
    monkeypatch.setenv("WORKER_URL", "https://hidden.workers.dev")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s")
    monkeypatch.setenv("OWNER_CHAT_ID_FILE", str(out))
    monkeypatch.delenv("OWNER_CHAT_ID", raising=False)
    assert ts.main() == 0
    printed = capsys.readouterr().out
    assert "SECRET" not in printed and "hidden" not in printed and "42" not in printed
    assert out.read_text() == "42"
