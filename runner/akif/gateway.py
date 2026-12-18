"""Runner side of the Operation Gateway.

Every paid or credit-consuming action MUST go through `run_operation`. The order is fixed:
begin (idempotency + budget reservation) -> submitting -> provider.submit -> submitted(request id)
-> provider.wait -> store result (R2) -> succeed(actual cost).
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from .client import Control


class Provider(Protocol):
    name: str

    def submit(self, params: dict) -> str: ...            # returns provider request id; the only call that can cost money
    def poll(self, request_id: str) -> "PollResult": ...


@dataclass
class PollResult:
    state: str                     # PENDING | SUCCEEDED | FAILED | UNKNOWN
    output: Any = None
    actual: dict = field(default_factory=dict)  # {"AZN": x, "CREDIT": y} when the provider reports it
    charged: str = "none"          # for FAILED: none | full | unknown


@dataclass
class Outcome:
    action: str                    # done | cached | paused | needs_human | wait
    op_id: str
    asset_id: str | None = None
    detail: dict = field(default_factory=dict)


def idem_key(*parts: Any) -> str:
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def run_operation(ctl: Control, provider: Provider, *, key: str, kind: str, month: str, params: dict,
                  store: Callable[[Any], str], est_azn: float = 0.0, est_credits: float = 0.0,
                  production_id: str | None = None, step_id: str | None = None, scene_id: str | None = None,
                  week_id: str | None = None, model: str | None = None,
                  poll_every: float = 10.0, poll_timeout: float = 1800.0) -> Outcome:
    b = ctl.call("/api/ops/begin", {"idem_key": key, "kind": kind, "month": month, "production_id": production_id,
                                    "step_id": step_id, "scene_id": scene_id, "week_id": week_id, "provider": provider.name,
                                    "model": model, "params": params, "est_azn": est_azn, "est_credits": est_credits})
    op = b["op_id"]
    act = b["action"]
    if act == "cached":
        return Outcome("cached", op, b.get("result_asset_id"))
    if act in ("paused", "needs_human", "wait"):
        return Outcome(act, op, detail=b)
    if act == "run":
        if not ctl.call("/api/ops/submitting", {"op_id": op}).get("ok"):
            return Outcome("wait", op)
        try:
            req_id = provider.submit(params)
        except Exception as e:  # noqa: BLE001 - we cannot know whether the provider billed us
            ctl.call("/api/ops/fail", {"op_id": op, "error": f"submit: {e}"[:500], "charged": "unknown"})
            return Outcome("needs_human", op, detail={"error": str(e)})
        ctl.call("/api/ops/submitted", {"op_id": op, "provider_request_id": req_id})
    elif act == "poll":
        req_id = b["provider_request_id"]
    else:
        raise RuntimeError(f"unexpected gateway action {act}")

    deadline = time.time() + poll_timeout
    while True:
        r = provider.poll(req_id)
        if r.state == "SUCCEEDED":
            asset_id = store(r.output)     # persisted BEFORE the checkpoint is written
            ctl.call("/api/ops/succeed", {"op_id": op, "result_asset_id": asset_id, "actual": r.actual})
            return Outcome("done", op, asset_id, {"actual": r.actual})
        if r.state == "FAILED":
            ctl.call("/api/ops/fail", {"op_id": op, "error": str(r.output)[:500], "charged": r.charged})
            return Outcome("needs_human" if r.charged == "unknown" else "failed", op, detail={"error": r.output})
        if r.state == "UNKNOWN" or time.time() > deadline:
            # Leave it SUBMITTED: the next runner polls the same request id again, it never re-sends.
            return Outcome("wait", op, detail={"provider_request_id": req_id})
        time.sleep(poll_every)
