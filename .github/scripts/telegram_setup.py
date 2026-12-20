"""Connects the Telegram bot to the deployed Control Worker (runs inside GitHub Actions only).

Security (public repo, public logs): the bot token, the chat id and the Worker URL are never printed.
The owner's chat id is detected once from the bot's pending updates: the owner sends /start to the new bot
before the first deploy; exactly one private chat must have done so, otherwise nothing is configured.
Writes the detected chat id to the file given by OWNER_CHAT_ID_FILE (the workflow stores it as a Worker secret).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from typing import Callable

Api = Callable[[str, dict], dict]


def http_api(token: str) -> Api:
    def call(method: str, params: dict) -> dict:
        data = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in params.items()}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:   # Telegram returns JSON errors with 4xx codes
            return json.loads(e.read() or b'{"ok":false}')
    return call


class SetupError(RuntimeError):
    pass


def detect_owner(api: Api) -> str:
    r = api("getUpdates", {"allowed_updates": ["message"], "timeout": 0})
    if not r.get("ok"):
        raise SetupError("getUpdates failed (is a webhook already set by someone else?)")
    chats = {str(u["message"]["chat"]["id"]) for u in r.get("result", [])
             if u.get("message", {}).get("chat", {}).get("type") == "private"
             and str(u["message"].get("text", "")).strip().startswith("/start")}
    if len(chats) != 1:
        raise SetupError(f"expected exactly one private /start chat, found {len(chats)}: send /start to the bot from your own account and run again")
    return chats.pop()


def setup(api: Api, worker_url: str, secret: str, owner_chat_id: str | None) -> dict:
    me = api("getMe", {})
    if not me.get("ok"):
        raise SetupError("bot token rejected by Telegram")
    hook = f"{worker_url.rstrip('/')}/telegram/webhook"
    info = api("getWebhookInfo", {}).get("result", {})
    already = info.get("url") == hook
    owner = owner_chat_id or (None if already else detect_owner(api))
    r = api("setWebhook", {"url": hook, "secret_token": secret, "allowed_updates": ["message", "callback_query"], "drop_pending_updates": True})
    if not r.get("ok"):
        raise SetupError("setWebhook failed")
    if api("getWebhookInfo", {}).get("result", {}).get("url") != hook:
        raise SetupError("webhook not active after setWebhook")
    return {"owner": owner, "owner_detected": owner is not None and not owner_chat_id, "webhook_was_set": already}


def main() -> int:
    token, url, secret = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("WORKER_URL", ""), os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
    if not (token and url and secret):
        print("Telegram setup skipped: bot token or worker url missing.")
        return 0
    try:
        res = setup(http_api(token), url, secret, os.environ.get("OWNER_CHAT_ID") or None)
    except SetupError as e:
        print(f"Telegram setup failed: {e}")
        return 1
    if res["owner"] and os.environ.get("OWNER_CHAT_ID_FILE"):
        with open(os.environ["OWNER_CHAT_ID_FILE"], "w") as f:
            f.write(res["owner"])
    print("Telegram webhook active." + (" Owner chat detected." if res["owner_detected"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
