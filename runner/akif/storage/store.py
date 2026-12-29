"""Content-addressed asset store with a local backend (dev/tests) and an R2 backend (S3 API) that stays OFF
until the owner approves R2 (R-250..R-252, D-47).

Guarantees:
- key = <category prefix>/<sha256><ext>: the same bytes are stored once (duplicate detection).
- every download is verified against its sha256 (integrity).
- protected categories and APPROVED assets are never deleted or overwritten.
- cleanup only plans by default (dry run); it never touches protected or approved assets.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parents[3]
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
EP_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


class StorageError(RuntimeError):
    pass


class ProtectedAsset(StorageError):
    pass


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "storage.yaml").read_text(encoding="utf-8"))


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Backend(Protocol):
    def head(self, key: str) -> dict | None: ...
    def put_file(self, key: str, path: Path, meta: dict) -> None: ...
    def get_file(self, key: str, dest: Path) -> Path: ...
    def delete(self, key: str) -> None: ...
    def list(self, prefix: str) -> list[str]: ...


class LocalBackend:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _p(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise StorageError("key escapes storage root")
        return p

    def head(self, key):
        p = self._p(key)
        if not p.exists():
            return None
        m = p.with_name(p.name + ".meta.json")
        return {"size": p.stat().st_size, **(json.loads(m.read_text()) if m.exists() else {})}

    def put_file(self, key, path, meta):
        p = self._p(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".part")
        shutil.copyfile(path, tmp)
        tmp.replace(p)                       # atomic: a crash never leaves a half file under the real key
        p.with_name(p.name + ".meta.json").write_text(json.dumps(meta, sort_keys=True))

    def get_file(self, key, dest):
        shutil.copyfile(self._p(key), dest)
        return dest

    def delete(self, key):
        p = self._p(key)
        p.unlink(missing_ok=True)
        p.with_name(p.name + ".meta.json").unlink(missing_ok=True)

    def list(self, prefix):
        base = self.root / prefix
        if not base.exists():
            return []
        return sorted(str(x.relative_to(self.root)) for x in base.rglob("*") if x.is_file() and not x.name.endswith((".meta.json", ".part")))


# ---- R2 (S3 API, AWS Signature V4, region "auto") ---------------------------------------------------------

def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def sigv4_headers(method: str, host: str, path: str, query: str, headers: dict, payload_sha: str, key_id: str, secret: str,
                  region: str, now: dt.datetime, service: str = "s3") -> dict:
    """Returns headers incl. Authorization. Pure function (tested against the AWS documented example)."""
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    day = amz_date[:8]
    h = {k.lower(): str(v).strip() for k, v in headers.items()}
    h.update({"host": host, "x-amz-date": amz_date, "x-amz-content-sha256": payload_sha})
    signed = ";".join(sorted(h))
    canon_headers = "".join(f"{k}:{h[k]}\n" for k in sorted(h))
    canon = "\n".join([method, quote(path, safe="/~"), query, canon_headers, signed, payload_sha])
    scope = f"{day}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canon.encode()).hexdigest()])
    k = _sign(_sign(_sign(_sign(("AWS4" + secret).encode(), day), region), service), "aws4_request")
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    out = {k2: v for k2, v in h.items() if k2 != "host"}
    out["authorization"] = f"AWS4-HMAC-SHA256 Credential={key_id}/{scope}, SignedHeaders={signed}, Signature={sig}"
    return out


class R2Backend:
    """Never constructed unless config r2.enabled is true AND credentials exist (both set by the owner)."""

    def __init__(self, cfg: dict, env: dict | None = None):
        env = env if env is not None else os.environ
        r2 = cfg["r2"]
        if r2.get("enabled") is not True:
            raise StorageError("R2 is disabled (config/storage.yaml r2.enabled=false): owner approval required (R-252)")
        try:
            self.endpoint = env[r2["endpoint_env"]].rstrip("/")
            self.key_id, self.secret = env[r2["key_id_env"]], env[r2["secret_env"]]
        except KeyError as e:
            raise StorageError(f"R2 credential missing: {e.args[0]}") from None
        self.bucket = r2["bucket"]
        self.host = self.endpoint.split("://", 1)[1]

    def _req(self, method: str, key: str, body: bytes | None = None, extra: dict | None = None, query: str = "", stream_to: Path | None = None):
        import requests
        path = f"/{self.bucket}/{key}" if key else f"/{self.bucket}"
        payload_sha = hashlib.sha256(body or b"").hexdigest()
        hdrs = sigv4_headers(method, self.host, path, query, extra or {}, payload_sha, self.key_id, self.secret, "auto", dt.datetime.now(dt.timezone.utc))
        url = f"{self.endpoint}{quote(path, safe='/~')}" + (f"?{query}" if query else "")
        r = requests.request(method, url, data=body, headers=hdrs, timeout=300, stream=stream_to is not None)
        if stream_to is not None and r.ok:
            with open(stream_to, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        return r

    def head(self, key):
        r = self._req("HEAD", key)
        if r.status_code == 404:
            return None
        if not r.ok:
            raise StorageError(f"R2 HEAD failed: {r.status_code}")   # no URL/secret in the message
        return {"size": int(r.headers.get("content-length", 0)), **{k[11:]: v for k, v in r.headers.items() if k.lower().startswith("x-amz-meta-")}}

    def put_file(self, key, path, meta):
        body = Path(path).read_bytes()   # clips are ~5-15 MB; multipart only needed above 5 GB
        extra = {f"x-amz-meta-{k}": str(v) for k, v in meta.items()}
        r = self._req("PUT", key, body, extra)
        if not r.ok:
            raise StorageError(f"R2 PUT failed: {r.status_code}")

    def get_file(self, key, dest):
        r = self._req("GET", key, stream_to=dest)
        if not r.ok:
            raise StorageError(f"R2 GET failed: {r.status_code}")
        return dest

    def delete(self, key):
        r = self._req("DELETE", key)
        if not r.ok and r.status_code != 404:
            raise StorageError(f"R2 DELETE failed: {r.status_code}")

    def list(self, prefix):
        r = self._req("GET", "", query=f"list-type=2&prefix={quote(prefix, safe='')}")
        if not r.ok:
            raise StorageError(f"R2 LIST failed: {r.status_code}")
        return re.findall(r"<Key>([^<]+)</Key>", r.text)


# ---- Asset store -----------------------------------------------------------------------------------------

@dataclass
class Stored:
    key: str
    sha256: str
    size: int
    category: str
    duplicate: bool


class AssetStore:
    def __init__(self, backend: Backend, cfg: dict | None = None):
        self.b = backend
        self.cfg = cfg or load_config()

    @classmethod
    def from_config(cls, cfg: dict | None = None, env: dict | None = None) -> "AssetStore":
        cfg = cfg or load_config()
        if cfg["backend"] == "r2":
            return cls(R2Backend(cfg, env), cfg)
        return cls(LocalBackend(ROOT / cfg["local"]["root"]), cfg)

    def key_for(self, category: str, sha: str, ext: str, episode: str | None = None) -> str:
        if category not in self.cfg["categories"]:
            raise StorageError(f"unknown category {category}")
        if not SHA_RE.match(sha):
            raise StorageError("bad sha256")
        prefix = self.cfg["categories"][category]
        if "{episode}" in prefix:
            if not episode or not EP_RE.match(episode):
                raise StorageError("episode id required")
            prefix = prefix.format(episode=episode)
        ext = ext if re.match(r"^\.[a-z0-9]{1,5}$", ext or "") else ""
        return f"{prefix}/{sha}{ext}"

    def put(self, path: Path, category: str, episode: str | None = None, meta: dict | None = None) -> Stored:
        path = Path(path)
        sha = sha256_file(path)
        key = self.key_for(category, sha, path.suffix.lower(), episode)
        existing = self.b.head(key)
        if existing is not None:           # same bytes already stored: no second copy, no overwrite
            return Stored(key, sha, existing.get("size", path.stat().st_size), category, True)
        m = {"sha256": sha, "category": category, "status": "DRAFT", **(meta or {})}
        self.b.put_file(key, path, m)
        return Stored(key, sha, path.stat().st_size, category, False)

    def get(self, key: str, dest: Path) -> Path:
        self.b.get_file(key, dest)
        want = Path(key).stem.split(".")[0]
        if SHA_RE.match(want) and sha256_file(dest) != want:
            dest.unlink(missing_ok=True)
            raise StorageError(f"integrity check failed for {key}")
        return dest

    def is_protected(self, category: str, status: str | None) -> bool:
        return category in self.cfg["protected"] or status == "APPROVED"

    def delete(self, key: str, category: str, status: str | None) -> None:
        if self.is_protected(category, status):
            raise ProtectedAsset(f"{category}/{status} assets are never deleted")
        self.b.delete(key)

    def plan_cleanup(self, assets: list[dict], today: dt.date | None = None) -> dict:
        """assets: [{key, category, status, created (ISO date), selected: bool}] -> what may be removed.
        Only DRAFT, unselected, unprotected assets older than the policy. Nothing is deleted here."""
        today = today or dt.date.today()
        days = self.cfg["cleanup"]["draft_unselected_days"]
        remove, keep = [], []
        for a in assets:
            age = (today - dt.date.fromisoformat(a["created"][:10])).days
            ok = (not self.is_protected(a["category"], a.get("status")) and a.get("status", "DRAFT") == "DRAFT"
                  and not a.get("selected") and age >= days)
            (remove if ok else keep).append(a["key"])
        return {"remove": remove, "keep": keep, "dry_run": True}

    def apply_cleanup(self, plan: dict, assets: list[dict], confirm: bool = False) -> list[str]:
        if not confirm:
            return []
        by_key = {a["key"]: a for a in assets}
        done = []
        for k in plan["remove"]:
            a = by_key[k]
            self.delete(k, a["category"], a.get("status"))   # re-checks protection
            done.append(k)
        return done
