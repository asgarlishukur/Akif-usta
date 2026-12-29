"""YouTube publishing (R-130..R-133, R-295). Tests and CI use MockYouTube; the real uploader refuses to start
until config/youtube.yaml is enabled and OAuth secrets exist. Private only: any other privacy is refused and the
status YouTube reports back is checked. Duplicate uploads are prevented by the job list (the Worker, or LocalJobs:
one job per platform + file sha256) and an interrupted upload resumes its saved session.

    python -m akif.publish.youtube VIDEO --production ID --format long --meta META.json --jobs JOBS.json [--dry-run]

META.json: {title, description, tags, privacy: private}. JOBS.json lives in private storage, never in the repo.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

import requests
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


API = "https://www.googleapis.com/upload/youtube/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CHUNK = 8 * 1024 * 1024                       # a multiple of 256 KB, as the protocol requires
SECRETS_FILE = Path.home() / ".config" / "akif" / "youtube.json"   # chmod 600, outside the repo


class YouTubeError(RuntimeError):
    """Carries only a short reason: responses and request URLs can hold tokens or the upload session."""


class NotPrivate(YouTubeError):
    pass


def _reason(r) -> str:
    try:
        e = r.json().get("error")
        word = e if isinstance(e, str) else (e.get("errors") or [{}])[0].get("reason") or e.get("status")
    except (ValueError, AttributeError, IndexError):
        word = None
    return f"HTTP {r.status_code} {word or ''}".strip()


def _check_private(meta: dict) -> None:
    if meta.get("privacy") != "private":
        raise ValueError("only private uploads (R-130)")


@dataclass
class YouTube:
    """Resumable upload with the youtube.upload scope only. It can upload; it cannot list, change or delete videos."""
    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    refresh_token: str = field(repr=False)
    cfg: dict = field(default_factory=dict)
    http: requests.Session = field(default_factory=requests.Session, repr=False)
    sleep: Callable[[float], None] = time.sleep
    simulated: bool = False
    _access: str | None = field(default=None, repr=False)

    def _send(self, method: str, url: str, **kw):
        try:
            return self.http.request(method, url, timeout=300, allow_redirects=False, **kw)
        except requests.RequestException as e:
            raise YouTubeError(f"network {type(e).__name__}") from None    # str(e) would contain the URL

    def login(self) -> None:
        r = self._send("POST", TOKEN_URL, data={"client_id": self.client_id, "client_secret": self.client_secret,
                                                "refresh_token": self.refresh_token, "grant_type": "refresh_token"})
        if r.status_code != 200:
            raise YouTubeError(f"login {_reason(r)}")
        self._access = r.json()["access_token"]

    def _auth(self) -> dict:
        if not self._access:
            self.login()
        return {"Authorization": f"Bearer {self._access}"}

    def body(self, meta: dict) -> dict:
        _check_private(meta)
        return {"snippet": {"title": meta["title"], "description": meta.get("description", ""), "tags": meta.get("tags", []),
                            "categoryId": str(self.cfg.get("category_id", "23"))},
                "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": bool(self.cfg.get("made_for_kids", False)),
                           "containsSyntheticMedia": bool(self.cfg.get("contains_synthetic_media", True))}}

    def start(self, path: Path, meta: dict) -> str:
        body = self.body(meta)
        r = self._send("POST", f"{API}/videos", params={"uploadType": "resumable", "part": "snippet,status", "notifySubscribers": "false"},
                       headers={**self._auth(), "Content-Type": "application/json; charset=UTF-8",
                                "X-Upload-Content-Length": str(path.stat().st_size), "X-Upload-Content-Type": "video/mp4"},
                       data=json.dumps(body, ensure_ascii=False).encode())
        if r.status_code != 200 or not r.headers.get("Location"):
            raise YouTubeError(f"start {_reason(r)}")
        return r.headers["Location"]

    def resume(self, session: str, path: Path) -> dict:
        """Always asks YouTube first what it already has, so a finished upload is recognised and never sent again."""
        total = path.stat().st_size
        fails, pos, ask = 0, 0, True
        with path.open("rb") as f:
            while True:
                if ask:
                    data, rng = b"", f"bytes */{total}"
                else:
                    f.seek(pos)
                    data = f.read(CHUNK)
                    rng = f"bytes {pos}-{pos + len(data) - 1}/{total}"
                try:
                    r = self._send("PUT", session, headers={**self._auth(), "Content-Type": "video/mp4", "Content-Range": rng}, data=data)
                except YouTubeError:
                    r = None
                if r is not None and r.status_code in (200, 201):
                    return self._result(r.json())
                if r is not None and r.status_code == 308:
                    new = int(r.headers["Range"].rsplit("-", 1)[1]) + 1 if r.headers.get("Range") else 0
                    if ask or new > pos:
                        fails = 0 if new > pos else fails
                        pos, ask = new, False
                        continue
                elif r is not None and r.status_code == 401:
                    self._access = None
                elif r is not None and r.status_code == 404:
                    raise YouTubeError("session expired: check YouTube Studio before a new upload")
                elif r is not None and r.status_code not in (500, 502, 503, 504):
                    raise YouTubeError(f"upload {_reason(r)}")
                fails += 1
                if fails > 5:
                    raise YouTubeError("upload interrupted, run again to resume")
                self.sleep(2 ** fails)
                ask = True

    @staticmethod
    def _result(v: dict) -> dict:
        sn, st = v.get("snippet", {}), v.get("status", {})
        return {"video_id": v["id"], "privacy": st.get("privacyStatus"), "upload_status": st.get("uploadStatus"),
                "channel_id": sn.get("channelId"), "channel_title": sn.get("channelTitle"), "title": sn.get("title")}

    def set_thumbnail(self, video_id: str, image: Path) -> None:
        kind = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
        r = self._send("POST", f"{API}/thumbnails/set", params={"videoId": video_id, "uploadType": "media"},
                       headers={**self._auth(), "Content-Type": kind}, data=image.read_bytes())
        if r.status_code != 200:
            raise YouTubeError(f"thumbnail {_reason(r)}")


def real_uploader(cfg_path: Path | None = None, env: dict | None = None, secrets_file: Path | None = None) -> YouTube:
    p = cfg_path or ROOT / "config" / "youtube.yaml"
    if not p.exists():
        raise NotConfigured("YouTube is not connected (config/youtube.yaml missing): mock only")
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not cfg.get("enabled") or cfg.get("default_privacy") != "private":
        raise NotConfigured("YouTube is switched off, or its default privacy is not private")
    env = os.environ if env is None else env
    f = secrets_file or SECRETS_FILE
    saved = json.loads(f.read_text()) if f.exists() else {}
    keys = [str(env.get(cfg[k]) or saved.get(cfg[k]) or "").strip() for k in ("client_id_env", "client_secret_env", "refresh_token_env")]
    if not all(keys):
        raise NotConfigured("YouTube OAuth not configured")
    return YouTube(*keys, cfg=cfg)


class LocalJobs:
    """The Worker's publish-job rules (worker/src/control/publish.ts) in one private JSON file, for uploads made from a
    Claude session. The file holds upload sessions, so it must stay outside the repo."""

    def __init__(self, path: Path):
        self.path = Path(path).resolve()
        if self.path.is_relative_to(ROOT):
            raise ValueError("the job file must be in private storage, not in the repo")
        self.jobs = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.jobs, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def call(self, path: str, b: dict) -> dict:
        if path == "/api/publish/create":
            jid = f"{b['platform']}_{b['file_sha256']}"
            dup = jid in self.jobs
            if not dup:
                self.jobs[jid] = {"id": jid, **b, "state": "READY", "upload_session": None, "attempts": 0, "external_id": None}
                self._save()
            return {"ok": True, "duplicate": dup, "job": dict(self.jobs[jid])}
        job = self.jobs[b["id"]]
        out: dict = {"ok": True}
        if path == "/api/publish/claim":
            out["ok"] = job["state"] in ("READY", "UPLOADING", "PUBLISH_FAILED") and job["attempts"] < 5
            if out["ok"]:
                job.update(state="UPLOADING", attempts=job["attempts"] + 1)
            out["job"] = dict(job)
        elif path == "/api/publish/session":
            job["upload_session"] = b["upload_session"]
        elif path == "/api/publish/result":
            job.update(state="WAITING_FOR_MANUAL_PUBLICATION" if b["ok"] else "PUBLISH_FAILED", error=b.get("error"),
                       external_id=b.get("external_id") or job["external_id"])
            if b["ok"]:
                job["upload_session"] = None
            out["state"] = job["state"]
        else:
            raise ValueError(path)
        self._save()
        return out


def publish(client, uploader: Uploader, production_id: str, fmt: str, video: Path, meta: dict, thumbnail: Path | None = None) -> dict:
    """client: Worker API (call(path, body)). Idempotent: a finished job is never uploaded again."""
    if meta.get("privacy", "private") != "private":
        raise ValueError("only private uploads (R-130)")
    sha = sha256_file(video)
    job = client.call("/api/publish/create", {"production_id": production_id, "platform": "youtube", "format": fmt,
                                              "file_sha256": sha, "metadata": meta})["job"]
    claim = client.call("/api/publish/claim", {"id": job["id"]})
    if not claim["ok"]:
        return {"status": "skipped", "state": claim["job"]["state"], "video_id": claim["job"].get("external_id")}
    session = claim["job"].get("upload_session")
    try:
        if not session:
            session = uploader.start(video, {**meta, "privacy": "private"})
            client.call("/api/publish/session", {"id": job["id"], "upload_session": session})
        res = uploader.resume(session, video)
    except Exception as e:  # noqa: BLE001
        err = str(e) if isinstance(e, YouTubeError) else type(e).__name__
        client.call("/api/publish/result", {"id": job["id"], "ok": False, "error": err})
        return {"status": "failed", "error": err, "resumable": bool(session)}
    # The video exists now: record it first, so that nothing below can lead to a second upload.
    r = client.call("/api/publish/result", {"id": job["id"], "ok": True, "external_id": res["video_id"]})
    out = {"status": r["state"], **res, "simulated": getattr(uploader, "simulated", False)}
    if res.get("privacy", "private") != "private":
        raise NotPrivate(f"video {res['video_id']} is not private, make it private in YouTube Studio now")
    if thumbnail:
        try:
            uploader.set_thumbnail(res["video_id"], thumbnail)
        except Exception as e:  # noqa: BLE001
            out["thumbnail_error"] = str(e) if isinstance(e, YouTubeError) else type(e).__name__
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="akif.publish.youtube")
    ap.add_argument("video", type=Path)
    ap.add_argument("--production", required=True)
    ap.add_argument("--format", choices=["long", "short"], default="long")
    ap.add_argument("--meta", type=Path, required=True)
    ap.add_argument("--jobs", type=Path, required=True)
    ap.add_argument("--thumbnail", type=Path)
    ap.add_argument("--dry-run", action="store_true", help="check the keys and the metadata, send no video")
    a = ap.parse_args(argv)
    meta = json.loads(a.meta.read_text(encoding="utf-8"))
    yt = real_uploader()
    if a.dry_run:
        body = yt.body(meta)
        yt.login()
        print(json.dumps({"login": "ok", "bytes": a.video.stat().st_size, "body": body}, ensure_ascii=False, indent=1))
        return 0
    r = publish(LocalJobs(a.jobs), yt, a.production, a.format, a.video, meta, a.thumbnail)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] == "WAITING_FOR_MANUAL_PUBLICATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
