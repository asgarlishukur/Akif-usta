"""Live production status in Telegram for episodes produced from a Claude session (R-100..R-106).

    python -m akif.telegram_status PLAN.yaml [--note "..."] [--fail "..."] [--dry-run]

One pinned message per episode, edited in place, plus one short message when a new stage starts or something fails.
Everything shown is read from the episode's own files (plan, credit ledger, clip checks, final folder), so running it
twice changes nothing. A Telegram problem never stops production: the exit code is always 0 (R-105).

The bot token comes from TELEGRAM_BOT_TOKEN or from a private file outside the repo (~/.config/akif/telegram_token).
It is never printed: request errors contain the URL, so only the error type is logged. The chat id and message id are
kept next to the ledger in private storage, never in the repo.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Callable

import requests
import yaml

Api = Callable[[str, dict], dict]
TAKES_MAX = 2   # like akif.episode.ledger: after this many bad takes the clip needs the owner
BAKU = timezone(timedelta(hours=4))
ICON = {"todo": "▫️", "run": "⏳", "retake": "🔄", "done": "✅", "fail": "❌"}
TOKEN_FILE = Path.home() / ".config" / "akif" / "telegram_token"
SHARED = Path(os.environ.get("AKIF_TELEGRAM_DIR", "/mnt/project-files/akif-usta/telegram"))   # private: owner's chat, open questions
NO_TOKEN = ("TELEGRAM IS OFF, the owner sees nothing: this session has no bot token. Put it into ~/.config/akif/telegram_token "
            "(see the project memory, telegram-status), then run the step again.")


def http_api(token: str) -> Api:
    def call(method: str, params: dict) -> dict:
        try:
            return requests.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=20).json()
        except (requests.RequestException, ValueError) as e:
            return {"ok": False, "description": type(e).__name__}   # str(e) would contain the token
    return call


def token() -> str | None:
    t = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not t and TOKEN_FILE.exists():
        t = TOKEN_FILE.read_text().strip()
    return t or None


def _json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _num(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def final_dir(plan: dict, root: Path) -> Path:
    return (root / plan["work"]).parent / plan.get("final", "final")   # same place as `akif.episode finish`


def clip_states(plan: dict, root: Path) -> dict[str, str]:
    """todo / run (requested) / retake (repeated by itself) / check (made, being checked) / done / fail, for every clip.

    fail means production cannot go on by itself: the allowed takes are used up. Anything repaired automatically is retake.
    """
    ledger = _json(root / plan["ledger"], [])
    last = {str(e["clip"]): e for e in ledger}   # the newest take of a clip is its last entry
    out = {}
    for clip in map(str, plan["order"]):
        e = last.get(clip)
        if use := plan.get("clips", {}).get(clip, {}).get("use"):   # reuses an existing take: nothing to generate
            name = Path(use).stem
        else:
            name = f"{clip}-v{e['take']}" if e else ""
        if not name:
            out[clip] = "todo"
        elif not use and e["state"] != "DONE":
            again = e["state"] == "FAILED" or sum(str(x["clip"]) == clip for x in ledger) > 1
            out[clip] = "retake" if again else "run"
        else:
            qc = _json(root / plan["work"] / f"{name}.json", {})
            review = qc.get("review") or {}
            verdict = review.get("verdict") or qc.get("verdict")                     # the review wins over the machine
            if qc.get("qa") and not review and verdict == "PASS":                    # since D-86 the machine alone never passes a clip
                verdict = "LOOK"
            if verdict == "FIX" and not review.get("fixed"):
                verdict = "LOOK"
            made = sum(str(x["clip"]) == clip and x["state"] == "DONE" for x in ledger)
            bad = "done" if plan.get("accept_flaws") else "fail" if made >= TAKES_MAX else "retake"
            out[clip] = {"PASS": "done", "FIX": "done", "RETAKE": bad, "FAIL": bad}.get(verdict, "check")
    return out


def credits(plan: dict, root: Path) -> tuple[float, float]:
    """(spent, reserved). A refused request counts only what the provider really kept.

    `credits_before` in the plan: approved credits spent before this ledger existed (reference pictures).
    """
    ledger = _json(root / plan["ledger"], [])
    spent = plan.get("credits_before", 0) + sum(e.get("credits") or 0 for e in ledger if e["state"] in ("DONE", "FAILED"))
    held = sum(e.get("credits") or 0 for e in ledger if e["state"] not in ("DONE", "FAILED"))
    return spent, held


def working(plan: dict, root: Path) -> str | None:
    """Why the episode is being worked on right now (`akif.episode start`, closed by `deliver`), free re-edits included."""
    r = _json(root / Path(plan["ledger"]).parent / "round.json", {})
    return (r.get("why") or "iş gedir") if r.get("open") else None


def stages(plan: dict, root: Path) -> list[tuple[str, str, str]]:
    """[(label, state, note)]"""
    clips = clip_states(plan, root)
    total, done = len(clips), sum(v == "done" for v in clips.values())
    lines = plan.get("lines", {})
    voices = sum((root / v["file"]).exists() for v in lines.values())
    final = _json(final_dir(plan, root) / "final.json", {})
    formats = [f for f in ("16x9", "9x16") if (final_dir(plan, root) / f"{plan['id']}-{f}.mp4").exists()]
    checks = final.get("checks", {})
    built = bool(formats) and set(checks) <= set(formats) and final.get("ok") is True
    redo = working(plan, root) if built else None            # a finished file that is being changed again does not wait for the owner
    if built:
        clips = dict.fromkeys(clips, "done")
        done = total
    started = any(v != "todo" for v in clips.values())
    if done == total:
        c_state, note = "done", f"{total}/{total}"
    else:
        bad = [c for c, v in clips.items() if v == "fail"]
        now = [f"{word}: {', '.join(cs)}" for word, want in (("çəkilir", "run"), ("təkrar", "retake"), ("yoxlanılır", "check"))
               if (cs := [c for c, v in clips.items() if v == want])]
        c_state = "run" if started and not (bad and not now) else "fail" if bad else "todo"
        note = f"{done}/{total}" + "".join(f", {x}" for x in now) + (f", alınmadı: {', '.join(bad)}" if bad else "")
    if redo:
        built = False
    fixing = not built and any(checks.get(f, {}).get("ok") is False for f in formats)
    m_state = "done" if built else "retake" if fixing else "run" if done == total else "todo"
    return [
        ("Ssenari", "done" if plan.get("approved") else "run", ""),
        ("Səslər", "done" if lines and voices == len(lines) else "run", "" if voices == len(lines) else f"{voices}/{len(lines)}"),
        ("Video kliplər", c_state, note),
        ("Montaj, outro", m_state, "yoxlamadan keçmədi, düzəldilir" if fixing else redo or ""),
        ("Final video: sənin təsdiqin", "run" if built else "todo", "baxmağını gözləyir" if built else ""),
    ]


def render(plan: dict, root: Path, note: str = "", fail: str = "", now: datetime | None = None) -> str:
    clips = clip_states(plan, root)
    st = stages(plan, root)
    if st[3][1] == "done":
        clips = dict.fromkeys(clips, "done")
    icon = {**ICON, "check": "🔍"}
    spent, held = credits(plan, root)
    L = [f"🎬 <b>{escape(plan['title'])}</b>", ""]
    L += [f"{ICON[s]} {escape(label)}{' — ' + escape(n) if n else ''}" for label, s, n in st]
    L += ["", " ".join(f"{icon[s]}{escape(c)}" for c, s in clips.items()), "",
          f"💳 Kredit: {_num(spent)} / {_num(plan['cap_credits'] + plan.get('credits_before', 0))}" + (f" (gözləyən {_num(held)})" if held else "")]
    if note:
        L.append(f"📝 {escape(note)}")
    if fail:
        L.append(f"❌ {escape(fail[:300])}")
    L += ["", f"Yeniləndi: {(now or datetime.now(BAKU)).astimezone(BAKU):%d.%m %H:%M} (Bakı)"]
    return "\n".join(L)


def find_chat(api: Api) -> str | None:
    """The owner's chat: exactly one private chat must have pressed Start, otherwise nobody is chosen."""
    r = api("getUpdates", {"allowed_updates": ["message"], "timeout": 0})
    chats = {str(m["chat"]["id"]) for u in r.get("result", []) if (m := u.get("message"))
             and m["chat"].get("type") == "private" and str(m.get("text", "")).strip().startswith("/start")}
    return chats.pop() if len(chats) == 1 else None


def owner_chat(api: Api, known: str | None = None) -> str | None:
    """The owner's chat, remembered for every later episode and session: Telegram itself forgets /start after a day."""
    saved = _json(SHARED / "owner.json", {}).get("chat")
    chat = known or saved or find_chat(api)
    if chat and chat != saved and not saved:
        try:
            SHARED.mkdir(parents=True, exist_ok=True)
            (SHARED / "owner.json").write_text(json.dumps({"chat": chat}))
        except OSError:
            pass
    return chat


def sync(api: Api, plan: dict, root: Path, note: str = "", fail: str = "", log=print) -> bool:
    store = root / Path(plan["ledger"]).parent / "telegram.json"
    state = _json(store, {})
    chat = owner_chat(api, state.get("chat"))
    if not chat:
        log("telegram: no owner chat yet (press Start in the bot)")
        return False
    text = render(plan, root, note, fail)
    body = re.sub(r"\nYeniləndi: .*$", "", text)
    st = stages(plan, root)
    stage = next((f"{ICON['run' if s == 'retake' else s]} {label}" for label, s, _ in st if s in ("run", "retake", "fail")), None)
    # ❌ rings only when production has stopped. A retake is part of the same stage: silent edit.
    ring = f"❌ {fail[:300]}" if fail else stage

    def save():
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(state))

    state["chat"] = chat
    base = {"chat_id": chat, "text": text, "parse_mode": "HTML"}
    if state.get("message") and state.get("body") != body:
        r = api("editMessageText", {**base, "message_id": state["message"]})
        why = str(r.get("description", ""))
        if "message to edit not found" in why:   # the owner deleted it: start a new one
            state.pop("message")
        elif not r.get("ok") and "not modified" not in why:
            log(f"telegram: edit failed ({why[:80]})")
            return False
    if not state.get("message"):
        r = api("sendMessage", base)
        if not r.get("ok"):
            log(f"telegram: send failed ({str(r.get('description'))[:80]})")
            return False
        state["message"] = r["result"]["message_id"]
        state["ring"] = ring   # the new message already rang
        save()
        if not api("pinChatMessage", {"chat_id": chat, "message_id": state["message"], "disable_notification": True}).get("ok"):
            log("telegram: pin failed")
    state["body"] = body
    save()
    if ring and ring != state.get("ring"):
        if api("sendMessage", {"chat_id": chat, "text": f"{plan['title'][:60]}\n{ring}"}).get("ok"):
            state["ring"] = ring
            save()
    return True


def update(path: str | Path, note: str = "", fail: str = "", log=print) -> None:
    """Brings the Telegram status of one episode up to date. Never raises (R-105)."""
    try:
        t = token()
        if not t:
            log(NO_TOKEN)
            return
        path = Path(path)
        ok = sync(http_api(t), yaml.safe_load(path.read_text()), path.parent, note, fail, log)
        log("telegram: status up to date" if ok else "telegram: status not sent")
    except Exception as e:
        log(f"telegram: {type(e).__name__}, status skipped")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("--note", default="", help="one line about what is happening now (Azerbaijani)")
    ap.add_argument("--fail", default="", help="production has stopped: what is needed from the owner (Azerbaijani)")
    ap.add_argument("--dry-run", action="store_true", help="print the message, send nothing")
    a = ap.parse_args(argv)
    if a.dry_run:
        path = Path(a.plan)
        print(render(yaml.safe_load(path.read_text()), path.parent, a.note, a.fail))
    else:
        update(a.plan, a.note, a.fail)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
