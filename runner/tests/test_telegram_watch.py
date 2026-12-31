"""Five-minute watch: only the plain success message is replaced, problems stay, and a new problem hands over to the session."""
import json
import os

import pytest
import yaml

from akif import telegram_watch as w

T0 = w._time("2026-12-29T12:00:00Z")
PLAN = {"id": "ep", "title": "Ep", "approved": "yes", "cap_credits": 71, "order": ["1", "2"], "work": "prod/work", "takes": "prod/takes",
        "final": "final", "ledger": "prod/ledger.json", "lines": {}}


class Fake:
    def __init__(self):
        self.calls, self.n, self.down = [], 0, False

    def __call__(self, method, p):
        if self.down:
            return {"ok": False, "description": "ConnectionError"}
        self.n += 1
        self.calls.append((method, p.get("message_id"), p.get("text", "")))
        return {"ok": True, "result": {"message_id": self.n}}

    def take(self):
        out, self.calls = self.calls, []
        return out


@pytest.fixture
def ep(tmp_path):
    for d in ("prod/work", "prod/takes", "prod/final"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "prod/telegram.json").write_text('{"chat": "42"}')
    (tmp_path / "plan.yaml").write_text(yaml.safe_dump(PLAN))
    return tmp_path


def op(ep, state, clip="1", at=T0):
    (ep / "prod/ledger.json").write_text(json.dumps([{"clip": clip, "take": 1, "state": state, "credits": 5, "reserved_at": "2026-12-29T12:00:00Z",
                                                     "sent_at": "2026-12-29T12:00:00Z", "done_at": "2026-12-29T12:00:00Z"}]))
    os.utime(ep / "prod/ledger.json", (at, at))


def test_success_replaces_only_the_previous_success(ep):
    tg = Fake()
    op(ep, "SENT")
    w.check(tg, PLAN, ep, T0 + 60)
    assert [c[0] for c in tg.take()] == ["sendMessage"]
    w.check(tg, PLAN, ep, T0 + 360)
    a, b = tg.take()
    assert a[0] == "sendMessage" and "✅" in a[2] and b[:2] == ("deleteMessage", 1)   # new one first, then the old one goes


def test_problem_stays_and_is_solved_in_its_own_message(ep):
    tg = Fake()
    op(ep, "SENT")
    w.check(tg, PLAN, ep, T0 + 60)                                       # success, message 1
    assert w.check(tg, PLAN, ep, T0 + 800) == ["stalled 1-v1"]           # problem, message 2
    assert w.check(tg, PLAN, ep, T0 + 1100) == []                        # known: edited, not repeated
    calls = tg.take()
    assert [c[0] for c in calls] == ["sendMessage", "sendMessage", "editMessageText"] and "⚠️" in calls[1][2]
    op(ep, "DONE", at=T0 + 1150)
    (ep / "prod/work/1-v1.json").write_text('{"verdict": "PASS"}')
    w.check(tg, PLAN, ep, T0 + 1200)
    calls = tg.take()
    assert "🔧" in calls[0][2] and "✅" in calls[1][2]
    assert [c[1] for c in calls if c[0] == "deleteMessage"] == [1]       # never the problem message


@pytest.mark.parametrize("state,after,key", [("RESERVED", 400, "unsent 1-v1"), ("DONE", 1000, "unchecked 1-v1"), ("FAILED", 1300, "idle")])
def test_each_kind_of_stall_is_found(ep, state, after, key):
    op(ep, state)
    assert w.problems(PLAN, ep, T0 + 100) == {}
    assert list(w.problems(PLAN, ep, T0 + after)) == [key]


def test_telegram_down_loses_no_message(ep):
    tg = Fake()
    op(ep, "SENT")
    tg.down = True
    assert w.check(tg, PLAN, ep, T0 + 800, log=lambda m: None) == ["stalled 1-v1"]
    tg.down = False
    assert w.check(tg, PLAN, ep, T0 + 1100) == ["stalled 1-v1"] and "⚠️" in tg.take()[0][2]


def test_loop_hands_a_new_problem_to_the_session_and_ends_when_ready(ep, monkeypatch, capsys):
    tg, now = Fake(), [T0]
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET")
    monkeypatch.setattr(w, "http_api", lambda t: tg)
    op(ep, "SENT")
    run = lambda: w.main([str(ep / "plan.yaml")], sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])   # noqa: E731
    assert run() == w.NEW_PROBLEM and now[0] == T0 + 900                 # checks at 0, 5, 10, 15 minutes
    for f in ("16x9", "9x16"):
        (ep / f"prod/final/ep-{f}.mp4").touch()
    (ep / "prod/final/final.json").write_text('{"ok": true}')
    assert run() == w.READY
    assert "SECRET" not in "".join(capsys.readouterr())


def test_only_one_watch_runs_even_when_file_times_stand_still(ep, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET")
    op(ep, "SENT")
    started = []
    spawn = lambda cmd, **_: started.append(cmd)   # noqa: E731
    beat = ep / "prod/telegram_watch.beat"
    plan = ep / "plan.yaml"
    for minute in range(60):                        # a step every minute, a live watch beats every five
        now = T0 + minute * 60
        w.ensure(plan, spawn, now)
        if minute % 5 == 0:
            w._write_beat(beat, now, started[0][-1])
        os.utime(beat, (T0, T0))                   # the shared folder keeps the old file time
    assert len(started) == 1
    assert w.ensure(plan, spawn, T0 + 3 * 3600) and len(started) == 2   # the watch died: a new one starts


def test_surplus_watch_ends_and_a_manual_one_takes_over(ep, monkeypatch, capsys):
    tg, now = Fake(), [T0 + 60]
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET")
    monkeypatch.setattr(w, "http_api", lambda t: tg)
    op(ep, "SENT")
    beat = ep / "prod/telegram_watch.beat"
    w._write_beat(beat, now[0], "other")
    assert w.main([str(ep / "plan.yaml"), "--stay", "--id", "late"], sleep=lambda s: None, clock=lambda: now[0]) == 0
    assert not tg.calls and "another watch" in capsys.readouterr().out
    assert w.main([str(ep / "plan.yaml"), "--once"], clock=lambda: now[0]) == 0 and tg.calls and w._read_beat(beat)[1] != "other"
