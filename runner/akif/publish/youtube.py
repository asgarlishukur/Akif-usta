"""YouTube publishing (R-130..R-133, R-295). Development uses MockYouTube; the real uploader refuses to start
until config/youtube.yaml is enabled and OAuth secrets exist. Private only; duplicate uploads are prevented by
the Worker (one job per platform + file sha256) and an interrupted upload resumes its saved session."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import yaml

from akif.storage.store import sha256_file

ROOT = Path(__file__).resolve().parents[3]


class NotConfigured(RuntimeError):
    pass


class Uploader(Protocol):
    def start(self, path: Path, meta: dict) -> str: ...                  # returns resumable session id
    def resume(self, session: str, path: Path) -> dict: ...              # {"video_id"}
    def set_thumbnail(self, video_id: str, image: Path) -> None: ...


@dataclass
class MockYouTube:
    """Simulates the resumable upload protocol. fail_after_start=True simulates a crash mid-upload."""
    fail_after_start: bool = False
    uploads: dict = field(default_factory=dict)
    thumbs: dict = field(default_factory=dict)
    simulated: bool = True

    def start(self, path, meta):
        if meta.get("privacy") != "private":
            raise ValueError("mock refuses non-private uploads")
        sid = f"mock-session-{sha256_file(path)[:10]}"
        self.uploads.setdefault(sid, {"meta": meta, "done": False, "calls": 0})
        if self.fail_after_start:
            self.fail_after_start = False
            raise ConnectionError("simulated network drop")
        return sid

    def resume(self, session, path):
        u = self.uploads[session]
        u["calls"] += 1
        u["done"] = True
        return {"video_id": f"mock_{session[-10:]}"}

    def set_thumbnail(self, video_id, image):
        self.thumbs[video_id] = str(image)


def real_uploader(cfg_path: Path | None = None, env: dict | None = None) -> Uploader:
    p = cfg_path or ROOT / "config" / "youtube.yaml"
    if not p.exists():
        raise NotConfigured("YouTube is not connected (config/youtube.yaml missing): mock only")
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    env = env if env is not None else os.environ
    if not cfg.get("enabled") or not all(env.get(cfg[k]) for k in ("client_id_env", "client_secret_env", "refresh_token_env")):
        raise NotConfigured("YouTube OAuth not configured")
    raise NotConfigured("real YouTube upload is implemented after the owner connects the account (R-295)")


def publish(client, uploader: Uploader, production_id: str, fmt: str, video: Path, meta: dict, thumbnail: Path | None = None) -> dict:
    """client: Worker API (call(path, body)). Idempotent: a finished job is never uploaded again."""
    if meta.get("privacy", "private") != "private":
        raise ValueError("only private uploads (R-130)")
    sha = sha256_file(video)
    job = client.call("/api/publish/create", {"production_id": production_id, "platform": "youtube", "format": fmt,
                                              "file_sha256": sha, "metadata": meta})["job"]
    claim = client.call("/api/publish/claim", {"id": job["id"]})
    if not claim["ok"]:
        return {"status": "skipped", "state": claim["job"]["state"]}
    session = claim["job"].get("upload_session")
    try:
        if not session:
            session = uploader.start(video, {**meta, "privacy": "private"})
            client.call("/api/publish/session", {"id": job["id"], "upload_session": session})
        res = uploader.resume(session, video)
        if thumbnail:
            uploader.set_thumbnail(res["video_id"], thumbnail)
    except Exception as e:  # noqa: BLE001
        client.call("/api/publish/result", {"id": job["id"], "ok": False, "error": type(e).__name__})
        return {"status": "failed", "error": type(e).__name__, "resumable": bool(session)}
    r = client.call("/api/publish/result", {"id": job["id"], "ok": True, "external_id": res["video_id"]})
    return {"status": r["state"], "video_id": res["video_id"], "simulated": getattr(uploader, "simulated", False)}
