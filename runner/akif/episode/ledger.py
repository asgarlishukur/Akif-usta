"""Credit ledger of one episode: the Operation Gateway order for generations that a Claude session sends through MCP.

    reserve (cap, no doubles, retake rule) -> sent (request id, saved before waiting) -> done / failed

Every step is on disk before the next one starts. A request whose outcome is unknown blocks its clip until somebody looks:
it is never sent again by itself.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path


class Blocked(RuntimeError):
    pass


def key(params: dict) -> str:
    return hashlib.sha256(json.dumps(params, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Ledger:
    def __init__(self, path: str | Path, cap: float, takes_max: int = 2):
        self.path, self.cap, self.takes_max = Path(path), float(cap), takes_max
        self.ops: list[dict] = json.loads(self.path.read_text()) if self.path.exists() else []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(self.ops, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def spent(self) -> float:
        """Finished operations at their real price, open ones at their quote."""
        return sum(o["credits"] for o in self.ops if o["state"] != "FAILED" or o["credits"])

    def left(self) -> float:
        return self.cap - self.spent()

    def takes(self, clip: str) -> list[dict]:
        return [o for o in self.ops if o["clip"] == clip and o["state"] == "DONE"]

    def reserve(self, clip: str, params: dict, quote: float, model: str, reason: str = "") -> dict:
        if quote is None or quote <= 0:
            raise Blocked("no price quote: ask the provider for the price first")
        if params.get("model") != model:
            raise Blocked(f"model {params.get('model')} is not the approved {model}")
        k = key(params)
        for o in self.ops:
            if o["clip"] == clip and o["state"] in ("RESERVED", "SENT"):
                raise Blocked(f"clip {clip}: an operation is still open ({o['state']}, {o.get('request_id')}); find out what happened to it first")
            if o["key"] == k and o["state"] == "DONE":
                raise Blocked(f"clip {clip}: exactly this request was already generated ({o['file']})")
        n = len(self.takes(clip))
        if n >= self.takes_max:
            raise Blocked(f"clip {clip}: {n} takes made, no more are allowed")
        if n and not reason:
            raise Blocked(f"clip {clip}: a retake needs the reason and a changed request")
        if self.spent() + quote > self.cap + 1e-9:
            raise Blocked(f"cap: {self.spent():g} spent + {quote:g} is more than {self.cap:g} credits")
        o = {"clip": clip, "take": n + 1, "key": k, "credits": float(quote), "quote": float(quote), "state": "RESERVED", "reason": reason,
             "reserved_at": _now()}
        self.ops.append(o)
        self._save()
        return o

    def _open(self, clip: str, state: tuple) -> dict:
        o = next((o for o in reversed(self.ops) if o["clip"] == clip and o["state"] in state), None)
        if not o:
            raise Blocked(f"clip {clip}: no {'/'.join(state)} operation")
        return o

    def sent(self, clip: str, request_id: str) -> dict:
        o = self._open(clip, ("RESERVED",))
        o |= {"state": "SENT", "request_id": request_id, "sent_at": _now()}
        self._save()
        return o

    def done(self, clip: str, file: str, credits: float | None = None) -> dict:
        o = self._open(clip, ("SENT",))
        o |= {"state": "DONE", "file": file, "credits": float(o["quote"] if credits is None else credits), "done_at": _now()}
        self._save()
        return o

    def failed(self, clip: str, credits: float, why: str) -> dict:
        """The provider refused or broke down. `credits` is what it really kept (0 after a refund)."""
        o = self._open(clip, ("RESERVED", "SENT"))
        o |= {"state": "FAILED", "credits": float(credits), "why": why, "done_at": _now()}
        self._save()
        return o


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
