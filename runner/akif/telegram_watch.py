"""Five-minute watch over a running episode, reported to the owner's Telegram (D-83).

    python -m akif.telegram_watch PLAN            loop: check every 5 minutes until the episode is ready
    python -m akif.telegram_watch PLAN --once     one check

All well: one plain success message; the previous plain success message is deleted once the new one is out.
A problem: its own message, never deleted, updated in place while it lasts, and a separate message when it is solved.
The watch repairs nothing itself and spends nothing: on a NEW problem the loop ends with exit code 3 and prints it, so the
producing session repairs it and starts the watch again.

Nobody has to start it by hand: every step of `akif.episode` calls `ensure()`, which starts it in the background when none is
running (`--stay`: it then keeps going after a new problem, and the next step prints the open problems).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import yaml

from .telegram_notify import questions
from .telegram_status import BAKU, Api, _json, final_dir, http_api, owner_chat, stages, token

EVERY = 300
# Minutes. Real requests took 1-4 minutes and checks a few; these are clearly longer.
UNSENT, GENERATING, UNCHECKED, IDLE = 5, 12, 15, 20
READY, NEW_PROBLEM = 0, 3


def _time(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def ready(plan: dict, root: Path) -> bool:
    return stages(plan, root)[3][1] == "done"


def problems(plan: dict, root: Path, now: float) -> dict[str, str]:
    """{key: text for the owner}. Only what the episode's own files prove."""
    if ready(plan, root):
        return {}
    ledger = _json(root / plan["ledger"], [])
    last = {str(e["clip"]): e for e in ledger}
    work = root / plan["work"]
    out: dict[str, str] = {}
    for clip, e in last.items():
        name = f"{clip}-v{e['take']}"
        if e["state"] == "RESERVED" and now - _time(e["reserved_at"]) > UNSENT * 60:
            out[f"unsent {name}"] = f"Klip {clip}: sorğu hazırlanıb, amma göndərilməyib"
        elif e["state"] == "SENT" and now - _time(e["sent_at"]) > GENERATING * 60:
            out[f"stalled {name}"] = f"Klip {clip}: çəkiliş {GENERATING} dəqiqədən çoxdur bitmir"
        elif e["state"] == "DONE" and now - _time(e["done_at"]) > UNCHECKED * 60:
            qc = _json(work / f"{name}.json", {})
            if not qc or ((qc.get("qa") or qc.get("verdict") == "LOOK") and not qc.get("review")):
                out[f"unchecked {name}"] = f"Klip {clip}: çəkilib, amma yoxlanması yubanır"
    if not out:
        base = work.parent
        files = [root / plan["ledger"], *(p for d in (work, root / plan.get("takes", "takes"), final_dir(plan, root), base)
                                          if d.is_dir() for p in d.iterdir() if p.is_file() and not p.name.startswith("telegram"))]
        newest = max(map(_mtime, files), default=0.0)
        if newest and now - newest > IDLE * 60:
            out["idle"] = f"{IDLE} dəqiqədən çoxdur irəliləyiş görünmür"
    return out


def check(api: Api, plan: dict, root: Path, now: float | None = None, log=print) -> list[str]:
    """One check. Returns the keys of problems that were not known before."""
    now = time.time() if now is None else now
    folder = root / Path(plan["ledger"]).parent
    store = folder / "telegram_watch.json"
    st = _json(store, {})
    chat = owner_chat(api, _json(folder / "telegram.json", {}).get("chat") or st.get("chat"))
    found = problems(plan, root, now)
    asked = questions(plan["id"])
    if asked:                    # waiting for the owner is not a fault of the production
        found.pop("idle", None)
    known: dict = st.setdefault("open", {})
    new = [k for k in found if k not in known]
    if not chat:
        log("telegram: no owner chat yet (press Start in the bot)")
        return new
    st["chat"] = chat
    clock = datetime.fromtimestamp(now, BAKU).strftime("%H:%M")
    title = escape(plan["title"][:60])

    def save():
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(st, ensure_ascii=False))

    def send(text: str, quiet: bool = False) -> int | None:
        r = api("sendMessage", {"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_notification": quiet})
        if not r.get("ok"):
            log(f"telegram: send failed ({str(r.get('description'))[:80]})")
            return None
        return r["result"]["message_id"]

    for k in [k for k in known if k not in found]:
        if send(f"🔧 <b>{title}</b>\nHəll olundu: {escape(known[k]['text'])}. İstehsal davam edir."):
            del known[k]
            save()
    for k, text in found.items():
        body = f"⚠️ <b>{title}</b>\nProblem: {escape(text)}. Həll edilir."
        if k in new:
            if mid := send(body):
                known[k] = {"text": text, "message": mid, "since": clock}
                save()
        else:
            api("editMessageText", {"chat_id": chat, "message_id": known[k]["message"], "parse_mode": "HTML",
                                    "text": f"{body}\nBaşlayıb: {known[k]['since']}, son yoxlama: {clock}"})
    if not found and not known:
        now_at = next((f"{label}{' — ' + n if n else ''}" for label, s, n in stages(plan, root) if s != "done"), "hazırdır")
        text = (f"❓ {clock} · {title}\nCavabını gözləyirəm: " + escape("; ".join(q["text"] for q in asked.values())) if asked
                else f"✅ {clock} · {title}\nHər şey qaydasındadır. {escape(now_at)}")
        if mid := send(text, quiet=True):
            old, st["success"] = st.get("success"), mid   # only the plain success message is ever deleted
            save()
            if old:
                api("deleteMessage", {"chat_id": chat, "message_id": old})
    return new


def _beat(path: Path, plan: dict) -> Path:
    return path.parent / Path(plan["ledger"]).parent / "telegram_watch.beat"


def _read_beat(beat: Path) -> tuple[float, str]:
    """(last sign of life, id of the watch that gave it). Kept as text: on the shared folder touch() does not renew the file time."""
    d = _json(beat, {})
    return (float(d.get("at", 0)), str(d.get("by", ""))) if isinstance(d, dict) else (0.0, "")


def _write_beat(beat: Path, at: float, by: str) -> None:
    beat.parent.mkdir(parents=True, exist_ok=True)
    beat.write_text(json.dumps({"at": at, "by": by}))


def ensure(path: str | Path, spawn=subprocess.Popen, now: float | None = None) -> bool:
    """Starts the background watch unless one has checked in lately. True when it was started. Never raises (R-105)."""
    try:
        path, now = Path(path).resolve(), time.time() if now is None else now
        plan = yaml.safe_load(path.read_text())
        beat, me = _beat(path, plan), uuid.uuid4().hex
        if not token() or ready(plan, path.parent) or now - _read_beat(beat)[0] < EVERY * 1.5:
            return False
        _write_beat(beat, now, me)
        spawn([sys.executable, "-m", "akif.telegram_watch", str(path), "--stay", "--id", me], cwd=Path(__file__).resolve().parents[1], start_new_session=True,
              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception as e:
        print(f"telegram watch: {type(e).__name__}, not started", file=sys.stderr)
        return False


def main(argv: list[str] | None = None, sleep=time.sleep, clock=time.time) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--stay", action="store_true", help="go on after a new problem (background use)")
    ap.add_argument("--id", help=argparse.SUPPRESS)
    ap.add_argument("--minutes", type=float, default=115, help="the loop ends after this long; start it again if still producing")
    a = ap.parse_args(argv)
    t = token()
    if not t:
        print("telegram: no bot token, watch not started")
        return 0
    me, first = a.id or uuid.uuid4().hex, True
    api, path, end = http_api(t), Path(a.plan), clock() + a.minutes * 60

    def log(m):
        print(m, file=sys.stderr, flush=True)

    while True:
        began = clock()
        try:
            plan = yaml.safe_load(path.read_text())
            at, by = _read_beat(_beat(path, plan))
            if by != me and clock() - at < EVERY * 1.5 and (a.id or not first):   # started by hand = takes over from the running one
                print("another watch is running for this episode, this one ends")
                return 0
            _write_beat(_beat(path, plan), clock(), me)
            first = False
            new = check(api, plan, path.parent, clock(), log)
            if new and not a.stay:
                print("NEW PROBLEM: " + "; ".join(new) + ". Repair it, then start the watch again.")
                return NEW_PROBLEM
            if ready(plan, path.parent):
                print("episode ready, watch finished")
                return READY
        except Exception as e:   # R-105: a failed check never stops anything, the next one tries again
            log(f"telegram watch: {type(e).__name__}")
        if a.once:
            return 0
        if clock() >= end:
            print("watch time is over: start it again if the episode is still in production")
            return 0
        sleep(max(1.0, EVERY - (clock() - began)))


if __name__ == "__main__":
    raise SystemExit(main())
