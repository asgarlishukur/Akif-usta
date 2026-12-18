"""Signed client for the Control Worker internal API. The only path from the runner to the database."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass

import requests


def sign(key: str, ts: str, body: str) -> str:
    return hmac.new(key.encode(), f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()


@dataclass
class Control:
    base_url: str
    key: str
    timeout: float = 30.0

    @classmethod
    def from_env(cls) -> "Control":
        return cls(os.environ["CONTROL_URL"].rstrip("/"), os.environ["RUNNER_HMAC_KEY"])

    def call(self, path: str, payload: dict | None = None) -> dict:
        body = json.dumps(payload or {}, ensure_ascii=False, separators=(",", ":"))
        ts = str(int(time.time()))
        last: Exception | None = None
        for attempt in range(4):  # network retries are safe: every endpoint is idempotent
            try:
                r = requests.post(f"{self.base_url}{path}", data=body.encode(), timeout=self.timeout,
                                  headers={"content-type": "application/json", "X-Ts": ts, "X-Sig": sign(self.key, ts, body)})
                if r.status_code >= 500:
                    raise RuntimeError(f"control {path}: HTTP {r.status_code}")
                data = r.json()
                if r.status_code != 200:
                    raise ControlError(path, r.status_code, data.get("error"))
                return data
            except ControlError:
                raise
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(2 ** attempt)
        raise RuntimeError(f"control {path} unreachable: {last}")


class ControlError(RuntimeError):
    def __init__(self, path: str, status: int, msg: str | None):
        super().__init__(f"{path}: {status} {msg}")
        self.status = status
