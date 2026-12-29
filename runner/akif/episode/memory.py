"""Production memory (D-86): what went wrong before, why, what repaired it, and which of it matters for this scene.

Two layers, read together:
- the series registry in the repo (`series/<id>/memory/`): curated lessons, quality criteria, golden examples;
- the journal, one private JSON file shared by all episodes: written by the pipeline itself after every verdict, repair and
  remark of the owner, so nothing depends on somebody remembering to write it down.
A repair becomes a rule only after a later take has shown that it works. What failed stays listed as failed.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import time
from pathlib import Path

import yaml


def norm(prompt: str) -> str:
    return " ".join(prompt.lower().split())


def sha(prompt: str) -> str:
    return hashlib.sha256(norm(prompt).encode()).hexdigest()[:16]


def load(series: Path) -> dict:
    d = series / "memory"
    p = yaml.safe_load((d / "problems.yaml").read_text())
    return {"tags": p["tags"], "problems": p["problems"], "criteria": yaml.safe_load((d / "quality.yaml").read_text())["criteria"],
            "golden": yaml.safe_load((d / "golden.yaml").read_text())["golden"]}


def sources(series: Path) -> list[Path]:
    """Everything a session has to know before it generates."""
    return [*sorted((series / "canon").glob("*.md")), *sorted((series / "memory").glob("*.yaml")), series / "references.yaml", series / "characters.yaml"]


def digest(series: Path) -> str:
    h = hashlib.sha256()
    for f in sources(series):
        if f.name != "CHANGELOG.md":
            h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:12]


def tags(scene: dict, patterns: dict[str, str], retake: bool = False) -> set[str]:
    """What this scene contains, so that only the matching lessons apply."""
    t = {"always"} | {k for k, v in patterns.items() if re.search(v, scene["prompt"], re.I)}
    cast, speakers = scene.get("characters", []), scene.get("speakers", [])
    t |= set(cast)
    for name, on in {"people": cast, "two_people": len(cast) > 1, "speakers": speakers, "two_speakers": len(speakers) > 1, "silent": set(cast) - set(speakers),
                     "vehicles": scene.get("vehicles"), "multi_shot": len(shots(scene["prompt"])) > 1, "retake": retake}.items():
        if on:
            t.add(name)
    return t


def concerns(lesson: dict, episode: str) -> bool:
    """A rule about one story stays with that story. In the journal nothing is general before somebody has said so (`scope`)."""
    return lesson.get("scope", "episode") != "episode" or lesson.get("episode") == episode


def applies(when: list[str], have: set[str]) -> bool:
    """One entry is enough; `a+b` needs both."""
    return any(set(w.split("+")) <= have for w in when)


SIZES = (("over_shoulder", r"over (?:the |his |her )?(?:[\w-]+'s )?(?:left |right )?shoulder"), ("two_shot", r"two-shot|both in one picture"), ("medium_wide", r"medium wide|medium-wide"),
         ("wide", r"\bwide\b|full shot"), ("medium_close", r"medium close-up"), ("close", r"close-up|\bclose on\b"), ("medium", r"medium shot|\bmedium\b"))


def shots(prompt: str) -> list[dict]:
    """The timed shots of a prompt: `SHOT 2 (2.4-5.8 s): ...`."""
    out = []
    for m in re.finditer(r"(?:SHOT \d+|ONE CONTINUOUS SHOT) ?\((\d+(?:\.\d+)?) ?[-–] ?(\d+(?:\.\d+)?) ?s\):?(.*?)(?=\n(?:SHOT \d|\n)|\Z)", prompt, re.S):
        text = m[3].strip()
        size = min(((k.start(), i, n) for i, (n, p) in enumerate(SIZES) if (k := re.search(p, text, re.I))), default=(0, 0, None))[2]
        out.append({"from": float(m[1]), "to": float(m[2]), "size": size, "text": text})
    return out


class Journal:
    """The part of the memory that writes itself."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.read()

    def read(self) -> None:
        self.d = json.loads(self.path.read_text()) if self.path.exists() else {"entries": [], "good": [], "episodes": {}}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=1))
        os.replace(tmp, self.path)

    @property
    def entries(self) -> list[dict]:
        return self.d["entries"]

    def open(self, episode: str, clip: str | None = None) -> list[dict]:
        return [e for e in self.entries if e["episode"] == episode and e["status"] == "OPEN" and clip in (None, e["clip"])]

    def problem(self, **e) -> dict:
        """A new problem. `rule` stays empty until a repair has worked."""
        self.read()                                   # another thread may have written in the meantime
        same = next((x for x in self.entries if x["status"] == "OPEN" and all(x[k] == e[k] for k in ("episode", "clip", "criterion"))), None)
        if same and same["take"] == e["take"]:
            same.update(e)
        elif same:                                    # the same fault again: what was tried did not help
            if same.get("change"):
                same["failed_fixes"].append(same.pop("change"))
            same["takes"] = sorted({*same.get("takes", [same["take"]]), e["take"]})
            same["bad"].append({"take": e["take"], "sha": e["sha"], "prompt": e["prompt"]})
            same |= {"problem": e["problem"], "cause": e["cause"], "take": e["take"], "sha": e["sha"], "prompt": e["prompt"]}
        else:
            n = 1 + max([int(x["id"].split("-")[1]) for x in self.entries], default=0)
            same = {"id": f"J-{n:03}", "status": "OPEN", "at": _now(), "failed_fixes": [], "rule": None, "good_prompt": None, "result": None,
                    "bad": [{"take": e["take"], "sha": e["sha"], "prompt": e["prompt"]}], **e}
            self.entries.append(same)
        self._save()
        return same

    def change(self, id: str, text: str) -> None:
        self.read()
        next(e for e in self.entries if e["id"] == id)["change"] = text
        self._save()

    def solved(self, id: str, how: str, result: str, prompt: str | None) -> None:
        self.read()
        e = next(e for e in self.entries if e["id"] == id)
        e |= {"status": "WORKED", "fix": how, "rule": how, "result": result, "good_prompt": prompt, "solved_at": _now()}
        e.pop("change", None)
        self._save()

    def scope(self, id: str, scope: str, rule: str | None) -> dict | None:
        """general: a rule for every episode, in words without this story. episode: only this story."""
        self.read()
        e = next((e for e in self.entries if e["id"] == id), None)
        if e:
            e |= {"scope": scope} | ({"rule": rule} if rule else {})
            self._save()
        return e

    def good(self, episode: str, clip: str, tags: set[str], prompt: str, file: str) -> None:
        """A clip that passed with its first request: the next scene of this kind starts from its prompt."""
        self.read()
        self.d["good"] = [g for g in self.d["good"] if (g["episode"], g["clip"]) != (episode, clip)]
        self.d["good"].append({"episode": episode, "clip": clip, "tags": sorted(tags), "prompt": prompt, "file": file, "at": _now()})
        self._save()

    def costs(self, episode: str, row: dict) -> None:
        self.read()
        self.d["episodes"][episode] = row
        self._save()

    def failed_prompt(self, prompt: str, near: float) -> tuple[dict, float] | None:
        """The failed prompt that this one repeats, word for word or almost."""
        p, best = norm(prompt), None
        for e in self.entries:
            for b in e["bad"]:
                if b["sha"] == sha(prompt):
                    return e, 1.0
                q = norm(b["prompt"] or "")
                m = difflib.SequenceMatcher(None, p.split(), q.split(), autojunk=False)
                if q and m.quick_ratio() >= near and (r := m.ratio()) >= near and (not best or r > best[1]):
                    best = (e, r)
        return best


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
