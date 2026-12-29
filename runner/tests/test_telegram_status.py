"""Telegram production status: what it shows, one edited message, and it never stops production or leaks the token."""
import json

import pytest
import requests
import yaml

from akif import telegram_status as ts

PLAN = {"id": "ep", "title": "BMW <15 il>", "approved": "yes", "cap_credits": 71, "order": ["2B", "1"], "work": "prod/work", "final": "final",
        "ledger": "prod/ledger.json", "lines": {"a": {"file": "a.wav"}}}


class FakeTelegram:
    def __init__(self, chats=(42,)):
        self.calls, self.chats, self.edit = [], chats, {"ok": True}

    def __call__(self, method, params):
        self.calls.append((method, params))
        if method == "getUpdates":
            return {"ok": True, "result": [{"message": {"chat": {"id": c, "type": "private"}, "text": "/start"}} for c in self.chats]}
        if method == "editMessageText":
            return self.edit
        return {"ok": True, "result": {"message_id": 7}}

    def names(self):
        return [m for m, _ in self.calls]


@pytest.fixture
def ep(tmp_path):
    (tmp_path / "a.wav").touch()
    for d in ("prod", "prod/work", "prod/final"):
        (tmp_path / d).mkdir()
    (tmp_path / "plan.yaml").write_text(yaml.safe_dump(PLAN))
    return tmp_path


def ledger(ep, *rows):
    (ep / "prod/ledger.json").write_text(json.dumps([{"clip": c, "take": t, "state": s, "credits": cr} for c, t, s, cr in rows]))


def test_clip_states_and_credits(ep):
    assert ts.clip_states(PLAN, ep) == {"2B": "todo", "1": "todo"}
    ledger(ep, ("2B", 1, "DONE", 11))
    (ep / "prod/work/2B-v1.json").write_text('{"verdict": "LOOK"}')
    assert ts.clip_states(PLAN, ep)["2B"] == "check"
    (ep / "prod/work/2B-v1.json").write_text('{"verdict": "LOOK", "review": {"verdict": "PASS"}}')
    ledger(ep, ("2B", 1, "DONE", 11), ("1", 1, "SENT", 6))
    assert ts.clip_states(PLAN, ep) == {"2B": "done", "1": "run"} and ts.credits(PLAN, ep) == (11, 6)
    (ep / "prod/work/2B-v1.json").write_text('{"verdict": "RETAKE"}')
    assert ts.clip_states(PLAN, ep)["2B"] == "retake"
    ledger(ep, ("2B", 1, "FAILED", 0))
    assert ts.clip_states(PLAN, ep)["2B"] == "retake"
    ledger(ep, ("2B", 1, "FAILED", 0), ("2B", 2, "SENT", 11))
    assert ts.clip_states(PLAN, ep)["2B"] == "retake" and ts.credits(PLAN, ep) == (0, 11)


def test_clip_that_reuses_a_take_needs_no_generation(ep):
    plan = PLAN | {"clips": {"1": {"use": "takes/2B-v1.mp4"}}}
    (ep / "prod/work/2B-v1.json").write_text('{"verdict": "PASS"}')
    assert ts.clip_states(plan, ep) == {"2B": "todo", "1": "done"}


def test_final_waits_for_the_owner_only_when_both_formats_pass(ep):
    ledger(ep, ("2B", 1, "DONE", 11), ("1", 1, "DONE", 6))
    for f in ("16x9", "9x16"):
        (ep / f"prod/final/ep-{f}.mp4").touch()
    (ep / "prod/final/final.json").write_text(json.dumps({"ok": False, "checks": {"16x9": {"ok": True}, "9x16": {"ok": False}}}))
    assert [s for _, s, _ in ts.stages(PLAN, ep)][3:] == ["retake", "todo"]
    (ep / "prod/final/final.json").write_text(json.dumps({"ok": True, "checks": {}}))
    assert [s for _, s, _ in ts.stages(PLAN, ep)] == ["done"] * 4 + ["run"]
    (ep / "prod/final/ep-9x16.mp4").unlink()                    # horizontal only (D-84)
    (ep / "prod/final/final.json").write_text(json.dumps({"ok": True, "checks": {"16x9": {"ok": True}}}))
    assert [s for _, s, _ in ts.stages(PLAN, ep)] == ["done"] * 4 + ["run"]


def test_one_pinned_message_is_edited_and_unchanged_status_is_silent(ep):
    tg = FakeTelegram()
    assert ts.sync(tg, PLAN, ep)
    assert tg.names() == ["getUpdates", "sendMessage", "pinChatMessage"]
    assert "BMW &lt;15 il&gt;" in tg.calls[1][1]["text"]
    ts.sync(tg, PLAN, ep)
    assert len(tg.calls) == 3
    ledger(ep, ("2B", 1, "SENT", 11))
    ts.sync(tg, PLAN, ep)
    assert tg.names()[3:] == ["editMessageText", "sendMessage"]   # new stage: edit + one short message
    ledger(ep, ("2B", 1, "DONE", 11))
    ts.sync(tg, PLAN, ep)
    assert tg.names()[5:] == ["editMessageText"]                  # same stage: silent edit only


def test_automatic_retake_is_no_alarm_but_used_up_takes_are(ep):
    tg = FakeTelegram()
    ledger(ep, ("2B", 1, "SENT", 11))
    ts.sync(tg, PLAN, ep)
    ledger(ep, ("2B", 1, "DONE", 11))
    (ep / "prod/work/2B-v1.json").write_text('{"verdict": "RETAKE"}')
    ts.sync(tg, PLAN, ep)
    assert tg.names()[-1] == "editMessageText" and "❌" not in tg.calls[-1][1]["text"] and "🔄2B" in tg.calls[-1][1]["text"]
    ledger(ep, ("2B", 1, "DONE", 11), ("2B", 2, "DONE", 11))
    (ep / "prod/work/2B-v2.json").write_text('{"verdict": "RETAKE"}')
    ts.sync(tg, PLAN, ep)
    assert tg.names()[-1] == "sendMessage" and "❌" in tg.calls[-1][1]["text"]


def test_credits_spent_before_the_ledger_count_in_spend_and_cap(ep):
    ledger(ep, ("2B", 1, "DONE", 18))
    assert "Kredit: 21 / 71" in ts.render(PLAN | {"cap_credits": 68, "credits_before": 3}, ep)


def test_deleted_message_is_replaced(ep):
    tg = FakeTelegram()
    ts.sync(tg, PLAN, ep)
    ledger(ep, ("2B", 1, "SENT", 11))
    tg.edit = {"ok": False, "description": "Bad Request: message to edit not found"}
    assert ts.sync(tg, PLAN, ep)
    assert tg.names()[-3:] == ["editMessageText", "sendMessage", "pinChatMessage"]


@pytest.mark.parametrize("chats", [(), (1, 2)])
def test_unclear_owner_gets_nothing(ep, chats):
    tg = FakeTelegram(chats)
    assert not ts.sync(tg, PLAN, ep)
    assert tg.names() == ["getUpdates"]


def test_network_error_never_stops_production_or_prints_the_token(ep, monkeypatch, capsys):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET-TOKEN")

    def boom(url, **_):
        raise requests.ConnectionError(url)
    monkeypatch.setattr(requests, "post", boom)
    assert ts.main([str(ep / "plan.yaml")]) == 0
    assert ts.main([str(ep / "missing.yaml")]) == 0
    assert "SECRET" not in capsys.readouterr().out
