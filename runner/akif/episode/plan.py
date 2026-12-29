"""One episode = one private plan file. Nothing about a story lives in the code.

The plan names the lines (approved recordings), the clips (scene files for the request builder), the temporary people and cars
of the episode and the cut. Paths are relative to the plan file. See docs/EPISODE_PIPELINE.md.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from ..regen.identity import load_registry
from ..regen.references import build_request, load_references

ROOT = Path(__file__).resolve().parents[3]


class PlanError(ValueError):
    pass


class Plan:
    def __init__(self, path: str | Path, root: Path = ROOT):
        self.path, self.root = Path(path).resolve(), root
        self.dir = self.path.parent
        self.d = yaml.safe_load(self.path.read_text())
        self.series = root / "series" / self.d["series"]
        self.cfg = yaml.safe_load((root / "config" / "episode.yaml").read_text())
        self.check()

    def file(self, p: str) -> Path:
        return (self.dir / p).resolve()

    @property
    def clips(self) -> dict:
        return self.d["clips"]

    def scene(self, clip: str) -> dict:
        return json.loads(self.file(self.clips[clip]["scene"]).read_text())

    def seconds(self) -> int:
        return sum(self.scene(c)["duration"] for c in self.clips)

    def lines(self, clip: str) -> list[dict]:
        out = [{"id": i, "at": float(at), "who": self.d["lines"][i]["who"], "file": str(self.file(self.d["lines"][i]["file"])),
                "text": self.d["lines"][i].get("text", "")} for i, at in self.clips[clip].get("lines", {}).items()]
        return sorted(out, key=lambda l: l["at"])

    def raw(self, clip: str) -> Path:
        """The take the edit uses: `use` in the plan, else the newest one."""
        if u := self.clips[clip].get("use"):
            return self.file(u)
        takes = sorted(self.file(self.d.get("takes", "takes")).glob(f"{clip}-v*.mp4"), key=lambda p: int(p.stem.rsplit("-v", 1)[1]))
        if not takes:
            raise PlanError(f"clip {clip}: no take yet")
        return takes[-1]

    def report(self, clip: str) -> Path:
        return self.file(self.d.get("work", "work")) / f"{self.raw(clip).stem}.json"

    def check(self) -> None:
        d = self.d
        for k in ("id", "series", "cap_credits", "lines", "clips", "edit"):
            if k not in d:
                raise PlanError(f"plan: {k} is missing")
        for c, v in d["clips"].items():
            for l in v.get("lines", {}):
                if l not in d["lines"]:
                    raise PlanError(f"clip {c}: unknown line {l}")
        for s in d["edit"]:
            if "rewind" in s:
                continue
            if s["clip"] not in d["clips"]:
                raise PlanError(f"edit {s['id']}: unknown clip {s['clip']}")
            if not 0 <= s["in"] < s["out"]:
                raise PlanError(f"edit {s['id']}: bad in/out")
            for l in s.get("say", []):
                if l not in d["clips"][s["clip"]].get("lines", {}):
                    raise PlanError(f"edit {s['id']}: line {l} is not in clip {s['clip']}")

    def masters(self) -> dict[str, list]:
        """Face vectors of the approved pictures, for the identity gate."""
        import cv2
        from .faces import biggest
        out = {}
        for code, files in self.d["faces"].items():
            out[code] = [biggest(cv2.imread(str(self.file(f)))) for f in files]
        return out

    def build(self, clip: str) -> dict:
        """The checked provider request. Raises when a reference is missing, unapproved or not uploaded."""
        s, refs, people = self.scene(clip), load_references(self.series), load_registry(self.series)
        t = self.d.get("temporary", {})             # this episode only, never written into the canon
        people["permanent"] = [*people["permanent"], *t.get("characters", [])]
        refs["references"] = {**refs["references"], **t.get("references", {})}
        ids: dict = {}
        for f in self.d["ids"]:
            for kind, m in json.loads(self.file(f).read_text()).items():
                if isinstance(m, dict):
                    ids.setdefault(kind, {}).update(m)
        for r in s.get("vehicles", []) + s.get("characters", []):
            for v in refs["references"].get(r, {}).get("images", []) if r in refs["references"] else []:
                if v["key"] not in ids.get("images", {}):
                    raise PlanError(f"clip {clip}: upload {v['key']} first")
        if s.get("dialogue_audio") and s["dialogue_audio"] not in ids.get("audio", {}):
            raise PlanError(f"clip {clip}: upload {s['dialogue_audio']} first")
        return build_request(refs, people, ids, s)["params"]
