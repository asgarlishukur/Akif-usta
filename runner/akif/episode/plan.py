"""One episode = one private plan file. Nothing about a story lives in the code.

The plan names the lines (approved recordings), the clips (scene files for the request builder), the temporary people and cars
of the episode and the cut. Paths are relative to the plan file. See docs/EPISODE_PIPELINE.md.
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import yaml

from . import card as K
from ..regen.identity import load_registry
from ..regen.references import build_request, load_references

ROOT = Path(__file__).resolve().parents[3]


_SEEN: dict = {}
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def read(p: Path) -> dict:
    """A YAML file, parsed once for each version of it: a long episode reads every card hundreds of times."""
    f = p.stat()
    k = (str(p), f.st_mtime_ns, f.st_size)
    if k not in _SEEN:
        _SEEN[k] = pickle.dumps(yaml.load(p.read_text(), _LOADER))
    return pickle.loads(_SEEN[k])


class PlanError(ValueError):
    pass


class Plan:
    def __init__(self, path: str | Path, root: Path = ROOT):
        self.path, self.root = Path(path).resolve(), root
        self.dir = self.path.parent
        self.d = read(self.path)
        self.series = root / "series" / self.d["series"]
        self.cfg = yaml.safe_load((root / "config" / "episode.yaml").read_text())
        self.check()

    def file(self, p: str) -> Path:
        return (self.dir / p).resolve()

    @property
    def clips(self) -> dict:
        return self.d["clips"]

    def scene(self, clip: str) -> dict:
        c = self.clips[clip]
        if "scene" not in c:                    # finished footage without a request, e.g. a piece of another take
            from .picture import info
            return {"prompt": "", "characters": c.get("characters", []), "duration": info(self.raw(clip))["duration"]}
        s = read(self.file(c["scene"]))           # JSON or YAML
        if "card" in s:
            if s.get("prompt"):
                raise PlanError(f"clip {clip}: the prompt is written from the card, remove `prompt` from the scene file")
            s["card"] = self.cards()[clip]
            place = self.places()
            if not K.shape(s["card"], s, place):
                s["camera_fixed"] = K.fixed_camera(s["card"])
                s["no_close"] = sorted(set(s.get("characters", [])) - {x["camera"]["focus"] for x in s["card"]["shots"]} - set(s.get("speakers", [])))
            s["prompt"] = "" if K.shape(s["card"], s, place) else self.words(clip, s, place)
        return s

    def places(self) -> dict:
        """The fixed map of the series, plus what only this episode needs (`temporary.places`): a new place, or one more reference of a known one."""
        maps = K.places(self.series)
        for n, p in self.d.get("temporary", {}).get("places", {}).items():
            old = maps.get(n, {})
            maps[n] = {**old, **p, "references": [*old.get("references", []), *p.get("references", [])], "landmarks": {**old.get("landmarks", {}), **p.get("landmarks", {})}}
        return maps

    def words(self, clip: str, s: dict, place: dict) -> str:
        try:
            return K.prompt(s["card"], s, self.lines(clip), place[s["card"]["map"]])
        except (KeyError, TypeError, ValueError, AttributeError):       # the preflight names what is wrong with the card
            return ""

    def cards(self) -> dict[str, dict]:
        """The technical cards of all clips that have one, completed with what continues from the clip before (D-87)."""
        raw = {}
        for c, v in self.clips.items():
            if "scene" in v and self.file(v["scene"]).exists() and (k := read(self.file(v["scene"])).get("card")):
                raw[c] = k
        try:
            return {c: K.inherit(raw, c) for c in raw}
        except K.CardError as e:
            raise PlanError(str(e)) from None

    def cuts(self, clip: str) -> list[tuple[float, float]]:
        """The pieces of this clip the edit shows."""
        return [(s["in"], s["out"]) for s in self.d["edit"] if s.get("clip") == clip]

    def without_card(self) -> list[str]:
        """Clips that still have to be generated and have no card."""
        cards, out = self.cards(), []
        for c in self.d.get("order", self.clips):
            if c not in cards:
                try:
                    self.raw(c)
                except PlanError:
                    out.append(c)
        return out

    def seconds(self) -> int:
        return sum(self.scene(c)["duration"] for c in self.clips)

    def lines(self, clip: str) -> list[dict]:
        out = [{"id": i, "at": float(at), "who": self.d["lines"][i]["who"], "file": str(self.file(self.d["lines"][i]["file"])),
                "text": self.d["lines"][i].get("text", ""), "planned": self.d["lines"][i].get("seconds")} for i, at in self.clips[clip].get("lines", {}).items()]
        return sorted(out, key=lambda l: l["at"])

    def raw(self, clip: str) -> Path:
        """The take the edit uses: `use` in the plan, else the newest one that did not fail and did not lose the comparison (D-86)."""
        if u := self.clips[clip].get("use"):
            return self.file(u)
        takes = sorted(self.file(self.d.get("takes", "takes")).glob(f"{clip}-v*.mp4"), key=lambda p: int(p.stem.rsplit("-v", 1)[1]))
        if not takes:
            raise PlanError(f"clip {clip}: no take yet")
        for t in reversed(takes):
            r = self.file(self.d.get("work", "work")) / f"{t.stem}.json"
            v = json.loads(r.read_text()).get("review", {}) if r.exists() else {}
            if v.get("verdict") not in ("FAIL", "RETAKE") and v.get("kept") != "old":
                return t
        return takes[-1]

    def older(self, clip: str) -> Path | None:
        """What this take has to beat: the take before it, or the clip it replaces (`replaces: <clip>` in the plan)."""
        now = self.raw(clip)
        if r := self.clips[clip].get("replaces"):
            return self.raw(r)
        if self.clips[clip].get("use"):              # chosen by hand from finished footage
            return None
        name, _, n = now.stem.rpartition("-v")
        return now.with_name(f"{name}-v{int(n) - 1}.mp4") if name and n.isdigit() and int(n) > 1 and now.with_name(f"{name}-v{int(n) - 1}.mp4").exists() else None

    def twins(self, clip: str) -> list[str]:
        """Other clips that already show one of this clip's lines: the same moment under another name. A running line of the story
        that is really said twice is declared in the plan: `repeats: [other clip]`."""
        text = lambda c: {" ".join(l["text"].lower().split()) for l in self.lines(c)} - {""}
        out = []
        for c in self.clips:
            if c != clip and c not in map(str, self.clips[clip].get("repeats", [])) and text(c) & text(clip):
                try:
                    self.raw(c)
                    out.append(c)
                except PlanError:
                    pass
        return out

    def journal(self) -> Path:
        """The private journal shared by all episodes, else one next to the ledger."""
        p = self.file(self.d.get("journal", self.cfg["memory"]["journal"]))
        return p if p.parent.exists() else self.file(self.d.get("ledger", "ledger.json")).with_name("production-journal.json")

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
            if (r := d["clips"][s["clip"]].get("replaces")) and r not in d["clips"]:
                raise PlanError(f"clip {s['clip']}: replaces unknown clip {r}")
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
