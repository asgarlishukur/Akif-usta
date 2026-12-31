"""Messages the owner must not miss, for any piece of work, not only episodes (D-91).

    python -m akif.telegram_notify started  "What started" [--why "..."]
    python -m akif.telegram_notify ask      KEY "Question" [--option "A" --option "B"] [--about "Title"] [--episode ID] [--link URL]
    python -m akif.telegram_notify answered KEY [--answer "..."]
    python -m akif.telegram_notify open

`ask` rings, so the owner knows a question waits even when the Claude app sends no notification; asking the same KEY again sends
nothing new. `answered` marks that message. These messages are never deleted. All texts are Azerbaijani, written for the owner.
Telegram answers are not read: the owner answers in Claude. Exit code 1 = not delivered (work still goes on, R-105).
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from html import escape

from . import telegram_status as ts
from .telegram_status import BAKU, Api


def _state() -> dict:
    return ts._json(ts.SHARED / "questions.json", {})


def _save(state: dict) -> None:
    ts.SHARED.mkdir(parents=True, exist_ok=True)
    (ts.SHARED / "questions.json").write_text(json.dumps(state, ensure_ascii=False, indent=1))


def questions(episode: str | None = None) -> dict[str, dict]:
    """Open questions, of one episode or all."""
    return {k: q for k, q in _state().items() if episode is None or q.get("episode") == episode}


def _send(api: Api, text: str) -> int | None:
    chat = ts.owner_chat(api)
    r = api("sendMessage", {"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}) if chat else {}
    return r["result"]["message_id"] if r.get("ok") else None


def started(api: Api, title: str, why: str = "") -> bool:
    clock = datetime.now(BAKU).strftime("%H:%M")
    return bool(_send(api, f"🚀 <b>{escape(title)}</b>\nİş başladı, {clock}." + (f"\n{escape(why)}" if why else "")))


def _question(q: dict) -> str:
    L = [f"❓ <b>{escape(q.get('about') or 'Sənə sual var')}</b>", escape(q["text"])]
    L += [f"• {escape(o)}" for o in q.get("options", [])]
    return "\n".join(L)


def ask(api: Api, key: str, text: str, options: list[str] = (), about: str = "", episode: str | None = None, link: str = "") -> bool:
    state = _state()
    if key in state:
        return True
    q = {"text": text, "options": list(options), "about": about, "episode": episode}
    foot = f'\n\n<a href="{escape(link, quote=True)}">Cavabı Claude-da yaz</a>' if link else "\n\nCavabı Claude-da yaz."
    mid = _send(api, _question(q) + foot)
    if not mid:
        return False
    _save(state | {key: q | {"message": mid}})
    return True


def answered(api: Api, key: str, answer: str = "") -> bool:
    state = _state()
    q = state.get(key)
    if not q:
        return True
    r = api("editMessageText", {"chat_id": ts.owner_chat(api), "message_id": q["message"], "parse_mode": "HTML",
                                "text": _question(q) + "\n\n☑️ Cavablandı" + (f": {escape(answer)}" if answer else "")})
    if r.get("description") in ("ConnectionError", "Timeout", "ReadTimeout", "ConnectTimeout"):
        return False   # still open: try again later
    del state[key]
    _save(state)
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("started")
    s.add_argument("title")
    s.add_argument("--why", default="")
    s = sub.add_parser("ask")
    s.add_argument("key")
    s.add_argument("text")
    s.add_argument("--option", action="append", default=[])
    s.add_argument("--about", default="")
    s.add_argument("--episode")
    s.add_argument("--link", default="")
    s = sub.add_parser("answered")
    s.add_argument("key")
    s.add_argument("--answer", default="")
    sub.add_parser("open")
    a = ap.parse_args(argv)
    if a.cmd == "open":
        for k, q in questions().items():
            print(k, "|", q["text"])
        return 0
    t = ts.token()
    if not t:
        print(ts.NO_TOKEN)
        return 1
    try:
        api = ts.http_api(t)
        ok = (started(api, a.title, a.why) if a.cmd == "started" else answered(api, a.key, a.answer) if a.cmd == "answered"
              else ask(api, a.key, a.text, a.option, a.about, a.episode, a.link))
    except Exception as e:
        print(f"telegram: {type(e).__name__}")
        ok = False
    print("telegram: delivered" if ok else "TELEGRAM NOT DELIVERED: tell the owner in Claude and try again")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
