"""Azerbaijani titles, descriptions, hashtags, tags and episode numbering (R-120..R-123, R-290).
Template based (no paid model). Rules: natural language, the punchline is never in the title, no clickbait lies,
no AI wording in public text (the platform disclosure flag is set separately)."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "metadata.yaml").read_text(encoding="utf-8"))


def az_upper(s: str) -> str:
    """Azerbaijani upper case: i -> İ, ı -> I (Python's str.upper gets i wrong)."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def az_lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def titles(ep: dict, fmt: str = "short", history: list[str] | None = None, cfg: dict | None = None) -> list[str]:
    """ep: {n, title, situation, object, character, question} (Azerbaijani). 3-4 distinct options."""
    cfg = cfg or load_config()
    n = cfg["numbering"][fmt].format(n=ep["n"])
    obj, who, sit = ep.get("object", ""), ep.get("character", "Akif Usta"), ep.get("situation", "")
    cands = [
        f"{ep['title']} | {cfg['series_name']} {n}",
        f"{who} və {obj}" if obj else "",
        f"{sit}" if sit else "",
        f"{ep['question']}" if ep.get("question") else "",
    ]
    out, used = [], {az_lower(t) for t in (history or [])}
    lim = cfg["title_max"][fmt]
    for t in cands:
        t = _clean(t)
        if not t or len(t) > lim or az_lower(t) in used or az_lower(t) in {az_lower(x) for x in out}:
            continue
        if ep.get("punchline") and az_lower(ep["punchline"]) in az_lower(t):
            continue                                  # never give the joke away
        out.append(t)
    return out[:4]


def description(ep: dict, fmt: str = "short", cfg: dict | None = None) -> str:
    cfg = cfg or load_config()
    s = [ep.get("hook", ""), ep.get("conflict", ""), ep.get("tease", "")]
    if ep.get("question"):
        s.append(ep["question"])
    text = " ".join(_clean(x) for x in s if x)
    return text + "\n\n" + " ".join(cfg["hashtags"][fmt])


def tags(ep: dict, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    t = list(cfg["base_tags"]) + [x for x in ep.get("tags", []) if x]
    seen, out = set(), []
    for x in t:
        if az_lower(x) not in seen:
            seen.add(az_lower(x))
            out.append(x)
    while sum(len(x) for x in out) + len(out) > 480:   # YouTube tag budget ~500 chars
        out.pop()
    return out


def check_public_text(text: str, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    return [w for w in cfg["banned_public_words"] if re.search(rf"(?<![\w]){re.escape(az_lower(w))}(?![\w])", az_lower(text))]


def publish_metadata(ep: dict, fmt: str, history: list[str] | None = None, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    ts = titles(ep, fmt, history, cfg)
    d = description(ep, fmt, cfg)
    issues = check_public_text(" ".join(ts) + " " + d, cfg)
    return {"titles": ts, "description": d, "tags": tags(ep, cfg), "privacy": "private",
            "contains_synthetic_media": cfg["disclosure"]["youtube_contains_synthetic_media"],
            "episode_label": cfg["numbering"][fmt].format(n=ep["n"]), "issues": issues}


def thumbnail_texts(ep: dict, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    lo, hi = cfg["thumbnail"]["text_words"]
    raw = [ep.get("object", ""), ep.get("thumb_hint", ""), ep.get("title", "")]
    out = []
    for r in raw:
        w = r.split()
        if lo <= len(w) <= hi:
            out.append(az_upper(r) + ("?" if r and not r.endswith(("?", "!")) else ""))
        elif len(w) > hi:
            out.append(az_upper(" ".join(w[:hi])) + "…")
    return [x for i, x in enumerate(out) if x and x not in out[:i]][:3]
