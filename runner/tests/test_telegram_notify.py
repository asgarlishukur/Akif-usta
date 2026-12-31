"""Start and question messages: they arrive for a brand-new episode, once, and a waiting question is never reported as "all well"."""
import json

import pytest
import yaml

from akif import telegram_notify as n, telegram_status as ts, telegram_watch as w


class Fake:
    def __init__(self):
        self.calls, self.down, self.start = [], False, []

    def __call__(self, method, p):
        if self.down:
            return {"ok": False, "description": "ConnectionError"}
        if method == "getUpdates":
            return {"ok": True, "result": self.start}
        self.calls.append((method, p))
        return {"ok": True, "result": {"message_id": len(self.calls)}}

    def texts(self):
        return [p.get("text", "") for _, p in self.calls]


@pytest.fixture
def tg(monkeypatch):
    fake = Fake()
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET")
    monkeypatch.setattr(ts, "http_api", lambda t: fake)
    return fake


def owner():
    ts.SHARED.mkdir(parents=True, exist_ok=True)
    (ts.SHARED / "owner.json").write_text('{"chat": "42"}')


def test_owner_chat_is_remembered_for_new_episodes(tg):
    tg.start = [{"message": {"chat": {"id": 42, "type": "private"}, "text": "/start"}}]
    assert ts.owner_chat(tg) == "42"
    tg.start = []                                     # Telegram forgot /start
    assert ts.owner_chat(tg) == "42" and n.started(tg, "Yeni iş") and tg.calls[0][1]["chat_id"] == "42"


def test_question_rings_once_and_is_marked_answered(tg):
    owner()
    args = ["ask", "k", "Hansı səs <1>?", "--option", "Aslan", "--option", "Saleh", "--episode", "ep"]
    assert n.main(args) == 0 and n.main(args) == 0
    assert len(tg.calls) == 1 and "Hansı səs &lt;1&gt;?" in tg.texts()[0] and "• Saleh" in tg.texts()[0]
    assert "disable_notification" not in tg.calls[0][1] and list(n.questions("ep")) == ["k"] and not n.questions("other")
    tg.down = True
    assert n.main(["answered", "k"]) == 1 and n.questions()
    tg.down = False
    assert n.main(["answered", "k", "--answer", "Aslan"]) == 0 and not n.questions()
    assert tg.calls[-1][0] == "editMessageText" and "☑️ Cavablandı: Aslan" in tg.texts()[-1]


def test_undelivered_question_is_reported_and_not_marked_as_asked(tg, capsys):
    owner()
    tg.down = True
    assert n.main(["ask", "k", "Sual?"]) == 1 and "NOT DELIVERED" in capsys.readouterr().out and not n.questions()


def test_no_token_is_said_loudly(capsys):
    assert n.main(["started", "x"]) == 1 and "TELEGRAM IS OFF" in capsys.readouterr().out


def test_watch_says_it_waits_for_an_answer(tg, tmp_path):
    owner()
    plan = {"id": "ep", "title": "Ep", "approved": "yes", "cap_credits": 5, "order": ["1"], "work": "p/work", "ledger": "p/ledger.json", "lines": {}}
    (tmp_path / "p/work").mkdir(parents=True)
    (tmp_path / "p/ledger.json").write_text("[]")
    later = (tmp_path / "p/ledger.json").stat().st_mtime + 3600
    n.ask(tg, "k", "Davam edim?", episode="ep")
    assert w.check(tg, plan, tmp_path, later) == [] and "Cavabını gözləyirəm: Davam edim?" in tg.texts()[-1]
    n.answered(tg, "k")
    assert w.check(tg, plan, tmp_path, later) == ["idle"]


def test_start_message_goes_out_once_per_round_and_is_retried(tg, tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    from akif.episode import __main__ as m
    monkeypatch.setattr(m, "ensure", lambda p: False)
    monkeypatch.setattr(m, "telegram", lambda *a, **k: None)
    owner()
    plan = tmp_path / "plan.yaml"
    plan.write_text(yaml.safe_dump({"id": "ep", "title": "Ep", "series": "s", "cap_credits": 5, "lines": {}, "clips": {}, "edit": [], "ledger": "p/ledger.json"}))
    monkeypatch.setattr(m, "Plan", lambda p: type("P", (), {"d": yaml.safe_load(plan.read_text()), "clips": {}, "file": lambda self, f: tmp_path / f})())
    tg.down = True
    m.main(["start", str(plan), "--why", "çəkiliş"])
    tg.down = False
    m.main(["start", str(plan), "--why", "çəkiliş"])
    assert [t for t in tg.texts() if "İş başladı" in t] and json.loads((tmp_path / "p/round.json").read_text())["told"] is True
    assert "çəkiliş" in tg.texts()[0]
