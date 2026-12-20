"""Asset storage interface. Production: private R2 (sha256 names, CLAUDE.md §3). Tests/dev: a local folder.
Large media never goes into the database or Git; the DB only gets the asset id."""
from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path
from typing import Protocol


class Storage(Protocol):
    def get(self, asset_id: str, work: Path) -> Path: ...
    def put(self, path: Path, kind: str) -> dict: ...     # {"id", "sha256", "r2_key", "kind"}
    def exists(self, asset_id: str) -> bool: ...


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class LocalStorage:
    """Content-addressed folder: same bytes = same asset (no duplicate copies)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _check(asset_id: str) -> str:
        # ids come from the database; never let one become a path or a glob pattern
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", asset_id or ""):
            raise ValueError("bad asset id")
        return asset_id

    def _path(self, asset_id: str) -> Path:
        self._check(asset_id)
        hits = list(self.root.glob(f"{asset_id}.*"))
        if not hits:
            raise FileNotFoundError(asset_id)
        return hits[0]

    def exists(self, asset_id: str) -> bool:
        try:
            self._check(asset_id)
        except ValueError:
            return False
        return bool(list(self.root.glob(f"{asset_id}.*")))

    def get(self, asset_id: str, work: Path) -> Path:
        return self._path(asset_id)

    def put(self, path: Path, kind: str) -> dict:
        sha = sha256_file(path)
        aid = f"a_{sha[:24]}"
        dst = self.root / f"{aid}{path.suffix}"
        if not dst.exists():
            shutil.copyfile(path, dst)
        return {"id": aid, "sha256": sha, "r2_key": f"media/{sha}{path.suffix}", "kind": kind}
