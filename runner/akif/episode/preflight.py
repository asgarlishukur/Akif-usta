"""The compulsory check before a clip is generated (D-86). Free, and `reserve` refuses to work without it.

It reads the canon and the memory, picks the lessons and golden examples that fit this scene, and holds the prompt, the
references, the physics notes and the dialogue against them. Only matching lessons apply: the rules are never poured into
every prompt. What a machine cannot judge becomes a question that the scene file has to answer (`check.answers`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import card as K, memory as M
from .ledger import key

VOWELS = "aeəıioöuüAEƏIİOÖUÜ"


def syllables(text: str) -> int:
    return sum(c in VOWELS for c in text)


def letters(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.replace("I", "ı").replace("İ", "i").lower()).strip()


def spoken_seconds(path: str) -> float:
    from . import sound as S
    if not Path(path).exists():
        raise ValueError(f"{Path(path).name}: no recording yet. Write the planned length as `seconds` under this line in the plan")
    a, b = S.speech_span(S.pcm(path))
    return b - a


def dialogue(scene: dict, lines: list[dict], cfg: dict, seconds=spoken_seconds) -> tuple[list[str], list[str], list[dict]]:
    """Does every line fit its place, calmly?"""
    block, notes, rows = [], [], []
    text, cut = letters(scene["prompt"]), M.shots(scene["prompt"])
    for l in lines:
        if l.get("planned") and not Path(l["file"]).exists():      # the cards are checked before the voices are paid for
            n = float(l["planned"])
            block.append(f"{l['id']}: no recording yet, {n:g} s is only the planned length")
        else:
            n = seconds(l["file"])
        end, rate = l["at"] + n, syllables(l["text"]) / max(n, .1)
        rows.append({"id": l["id"], "from": round(l["at"], 2), "to": round(end, 2), "syllables_per_second": round(rate, 1)})
        if not l["text"]:
            block.append(f"{l['id']}: the plan has no text for this line")
            continue
        if letters(l["text"]) not in text:
            block.append(f"{l['id']}: the prompt does not contain the approved words «{l['text']}»")
        if rate > cfg["syllables_max"]:
            block.append(f"{l['id']}: {rate:.1f} syllables a second is rushed (at most {cfg['syllables_max']}): change the words or the recording, never the speed")
        if end + cfg["line_tail"] > scene["duration"]:
            block.append(f"{l['id']}: ends at {end:.2f} s, the clip needs {cfg['line_tail']} s after it and is {scene['duration']} s long")
        for s in cut:
            if s["from"] <= l["at"] < s["to"] and end > s["to"] + .15:
                block.append(f"{l['id']}: runs from {l['at']:.2f} to {end:.2f} s over the cut at {s['to']} s")
    for a, b in zip(rows, rows[1:]):
        if b["from"] < a["to"] + cfg["line_gap"]:
            block.append(f"{a['id']} and {b['id']}: only {b['from'] - a['to']:.2f} s between them, natural talk needs {cfg['line_gap']} s")
    share = sum(r["to"] - r["from"] for r in rows) / scene["duration"]
    if share > cfg["speech_share"]:
        notes.append(f"speech fills {share:.0%} of the clip: is there room for looks and reactions?")
    return block, notes, rows


def staging(scene: dict, cfg: dict) -> tuple[list[str], list[str]]:
    """Shot times and shot sizes."""
    block, notes, cut = [], [], M.shots(scene["prompt"])
    if not cut:
        block.append("the prompt has no timed shots: write «SHOT 1 (0-2.4 s): ...» or «ONE CONTINUOUS SHOT (0-5 s): ...»")
        return block, notes
    if cut[0]["from"] or abs(cut[-1]["to"] - scene["duration"]) > .05 or any(abs(a["to"] - b["from"]) > .05 for a, b in zip(cut, cut[1:])):
        block.append(f"the shot times do not cover the {scene['duration']} s without gaps: " + ", ".join(f"{s['from']:g}-{s['to']:g}" for s in cut))
    for i, s in enumerate(cut, 1):
        if not re.search(r"\bcamera\b|\bdolly|travell?ing", s["text"], re.I):
            block.append(f"shot {i}: no camera is written (its movement, or that it stands on one spot)")
        if s["size"] is None:
            notes.append(f"shot {i}: no shot size is written")
        if s["to"] - s["from"] < cfg["shot_min"]:
            block.append(f"shot {i}: {s['to'] - s['from']:.1f} s is too short to be read")
    for a, b, c in zip(cut, cut[1:], cut[2:]):
        if a["size"] and a["size"] == b["size"] == c["size"]:
            block.append(f"three {a['size']} shots in a row: use a wide, medium or over-the-shoulder view between them")
    return block, notes


def lint(scene: dict, lessons: list[dict]) -> list[str]:
    """Words that failed before must be gone, words that repaired the fault must be there."""
    out, prompt = [], scene["prompt"]
    for l in lessons:
        for p in l.get("forbid", []):
            if m := re.search(p, prompt, re.I):
                out.append(f"[{l['id']}] «{m[0]}» failed before. {l['rule']}")
        for r in l.get("require", []):
            if not any(re.search(p, prompt, 0 if r.get("case") else re.I) for p in r["any"]):
                out.append(f"[{l['id']}] missing in the prompt: {r['say']}")
        if len(scene.get("vehicles", [])) < l.get("vehicles_min", 0):
            out.append(f"[{l['id']}] {l['vehicles_min']} vehicle references are needed. {l['rule']}")
    return out


def questions(scene: dict, lessons: list[dict], open_: list[dict], last_frame: str | None = None) -> list[str]:
    """What only the session can judge: it has to be answered in writing, for this scene."""
    out, c = [], scene.get("check", {})
    answers = c.get("answers", {})
    given = scene.get("card", {}).get("last_frame", "")
    if last_frame and len(str(given)) < 20 and given not in scene.get("vehicles", []):
        out.append(f"card.last_frame: the approved clip before this one ends with {last_frame}. Upload that picture as a reference (its code here and in `vehicles`), or write why it does not help")
    for l in lessons:
        if l.get("ask") and not l.get("by_card") and len(str(answers.get(l["id"], ""))) < 20:
            out.append(f"check.answers.{l['id']}: {l['ask']}")
    given = [M.norm(str(v)) for v in answers.values()]
    if len(set(given)) < len(given):
        out.append("check.answers: the same answer stands under several questions; answer each one for this scene")
    for e in open_:
        if len(str(c.get("changes", {}).get(e["id"], ""))) < 20:
            out.append(f"check.changes.{e['id']}: take {e['take']} failed ({e['problem']}; cause: {e['cause']}). What is different now?")
    return out


def run(plan, clip: str, journal: M.Journal, retake: bool, seconds=spoken_seconds) -> dict:
    scene, mem, cfg = plan.scene(clip), M.load(plan.series), plan.cfg["preflight"]
    have = M.tags(scene, mem["tags"], retake)
    ep = plan.d["id"]
    lessons = [l for l in mem["problems"] if M.applies(l["when"], have) and M.concerns(l, ep)]
    cards, card, talk = plan.cards(), [], dialogue(scene, plan.lines(clip), cfg, seconds)
    if clip not in cards:
        card.append("this clip has no technical card (D-87): `card` in the scene file instead of a prompt")
    else:
        card += K.check(cards, clip, scene, plan.lines(clip), talk[2], K.places(plan.series), plan.cfg["card"], plan.d.get("objects"), plan.cuts(clip))
    if left := [c for c in plan.without_card() if c != clip]:
        card.append(f"clips without a technical card: {', '.join(left)}. Continuity is planned for the whole episode before the first credit")
    read = [str(f.relative_to(plan.root)) for f in relevant(plan.series, scene)]
    if not scene["prompt"]:                             # nothing to judge further before the card is complete
        return {"clip": clip, "ok": False, "key": None, "card": None, "digest": M.digest(plan.series), "tags": sorted(have), "block": card or ["there is no prompt"], "ask": [], "notes": [],
                "dialogue": [], "lessons": [], "learned": [], "golden": [], "good_prompts": [], "read": read}
    request = plan.build(clip)                          # raises for a missing, unapproved or unknown reference
    text, notes = scene["prompt"], []
    if len(text) > cfg["prompt_long"]:
        notes.append(f"the prompt has {len(text)} letters, the longest that worked had about 3300: leave out what the picture does not need")
    block = card + lint(scene, lessons)
    for part in (staging(scene, cfg), talk[:2]):
        block += part[0]
        notes += part[1]
    if hit := next((l for l in mem["problems"] if M.sha(text) in l.get("bad_sha", [])), None):
        block.append(f"[{hit['id']}] exactly this prompt failed before")
    if hit := journal.failed_prompt(text, cfg["same_prompt"]):
        block.append(f"[{hit[0]['id']}] {hit[1]:.1%} of this prompt is the one that failed ({hit[0]['problem']}): change what caused it")
    ask = questions(scene, lessons, journal.open(ep, clip), last_frame(plan, cards, clip))
    golden = sorted(((len(set(g["tags"]) & have), g) for g in mem["golden"]), key=lambda x: -x[0])
    good = sorted(((len(set(g["tags"]) & have), g) for g in journal.d["good"]), key=lambda x: -x[0])
    worked = [e for e in journal.entries if e["status"] == "WORKED" and M.concerns(e, ep) and len(set(e["tags"]) & have - {"always", "people", "speakers"}) >= 2]
    return {"clip": clip, "ok": not (block or ask), "key": key(request), "card": K.stamp(cards, clip) if clip in cards else None, "digest": M.digest(plan.series), "tags": sorted(have), "block": block, "ask": ask, "notes": notes,
            "dialogue": talk[2], "lessons": [{k: l[k] for k in ("id", "status", "rule")} for l in lessons] +
                       [{"id": f"{l['id']}, this episode only", "status": l["status"], "rule": c["rule"]} for l in lessons for c in l.get("cases", []) if c["episode"] == ep],
            "learned": [{k: e[k] for k in ("id", "problem", "rule")} for e in worked[-5:]], "golden": [g for n, g in golden[:3] if n],
            "good_prompts": [{"episode": g["episode"], "clip": g["clip"], "file": g["file"]} for n, g in good[:2] if n > 2],
            "read": read}


def last_frame(plan, cards: dict, clip: str) -> str | None:
    """The saved last picture of the clip before, once that clip is approved and the action goes on from it."""
    a = cards.get(clip, {}).get("after")
    if not a or a not in plan.clips or cards[clip].get("jump"):
        return None
    try:
        r = plan.report(a)
    except ValueError:                                  # not generated yet
        return None
    f = r.with_suffix(".last.png")
    return str(f) if f.exists() and json.loads(r.read_text()).get("review", {}).get("verdict") in ("PASS", "FIX") else None


def relevant(series: Path, scene: dict) -> list[Path]:
    """The canon files this scene depends on."""
    c = series / "canon"
    names = ["production-standard.md", "style.md"] + ["characters.md"] * bool(scene.get("characters")) + ["vehicles.md"] * bool(scene.get("vehicles")) + \
            ["locations.md"] * bool(scene.get("location")) + ["audio.md"] * bool(scene.get("speakers"))
    return [c / n for n in names if (c / n).exists()]


def show(r: dict) -> str:
    out = [f"PREFLIGHT {r['clip']}: {'OK, reserve may follow' if r['ok'] else 'BLOCKED'}", "", "Read now, before you change the prompt: " + ", ".join(r["read"]), "", "Lessons for this scene:"]
    out += [f"  - {l['id']}{'' if l['status'] == 'PROVEN' else ' (' + l['status'] + ')'}: {l['rule']}" for l in r["lessons"]]
    out += [f"  - {e['id']} (learned): {e['rule']}  [was: {e['problem']}]" for e in r["learned"]]
    out += ["", "Good examples:"] + [f"  - {g['id']} ({g['by']}): {g['what']}" for g in r["golden"]] + [f"  - prompt that worked at once: {g['episode']} {g['clip']}, {g['file']}" for g in r["good_prompts"]]
    out += ["", "Dialogue: " + ("; ".join(f"{d['id']} {d['from']}-{d['to']} s, {d['syllables_per_second']} syllables/s" for d in r["dialogue"]) or "none")]
    for title, k in (("Notes", "notes"), ("MUST BE REPAIRED", "block"), ("MUST BE ANSWERED in the scene file", "ask")):
        if r[k]:
            out += ["", f"{title}:"] + [f"  - {x}" for x in r[k]]
    return "\n".join(out)
