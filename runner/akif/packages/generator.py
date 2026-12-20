"""Higgsfield scene package generator (R-270..R-272). Output: ONE copyable message per scene.

The scene plan (creative content) comes from the director/screenwriter step; this module only assembles it
with canon facts and checks the hard rules:
- one speaking character per clip; listeners keep their mouths closed (canon style.md)
- character names never appear in the English prompt (the model writes them on screen)
- only APPROVED references for every character in frame; a missing one blocks the package
- previous scene end_state == this scene start_state (continuity)
- dual-format framing clause (16:9 master, 9:16 crop, D-41) and safe area in every prompt
- natural Azerbaijani dialogue: Turkish markers are flagged
- expected credits from the observed price (historical, not a guarantee)
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def _y(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def load_context(series_dir: Path | None = None) -> dict:
    series_dir = series_dir or ROOT / "series" / "akif-usta"
    reg = _y(series_dir / "characters.yaml")
    return {"registry": {c["code"]: c for c in reg["permanent"]}, "language_rule": reg.get("language_rule", ""),
            "cfg": _y(ROOT / "config" / "packages.yaml"), "credits": _y(ROOT / "config" / "credits.yaml")}


@dataclass
class Package:
    episode: str
    scene: str
    ok: bool
    message: str
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    expected_credits: int | None = None
    references: dict = field(default_factory=dict)


def _names(registry: dict, temps: dict) -> list[str]:
    out = set()
    for c in list(registry.values()) + list(temps.values()):
        for n in [c.get("display_name", "")] + list(c.get("aliases", [])):
            n = n.strip().lower()
            if len(n) >= 4 and n not in {"usta", "cat"}:   # 'cat' is a normal English word in prompts
                out.add(n)
    return sorted(out, key=len, reverse=True)


def expected_credits(ctx: dict, seconds: int) -> int | None:
    key = ctx["cfg"]["default_model"]["price_key"]
    pr = ctx["credits"]["prices"].get(key)
    if not pr:
        return None
    return math.ceil(seconds / pr["seconds"]) * pr["per_generation"]


def _s(x: str) -> str:
    """Sentence: capital first letter, ends with a full stop."""
    x = x.strip()
    if not x:
        return ""
    x = x[0].upper() + x[1:]
    return x if x[-1] in ".!?\"" else x + "."


def build(plan: dict, ctx: dict | None = None, prev_end_state: str | None = None) -> Package:
    ctx = ctx or load_context()
    cfg, reg = ctx["cfg"], ctx["registry"]
    temps = {t["code"]: t for t in plan.get("temporary_characters", [])}
    blockers, warnings = [], []
    model = {**cfg["default_model"], **plan.get("model", {})}
    seconds = int(plan.get("duration_s", model["seconds"]))
    if seconds != model["seconds"]:
        warnings.append(f"duration {seconds}s differs from the tested {model['seconds']}s setting")

    in_frame = plan.get("characters", [])
    speakers = [c for c in in_frame if c.get("speaks")]
    if len(speakers) > 1:
        blockers.append("more_than_one_speaker")
    image_refs, audio_refs = [], []
    descs = []
    for c in in_frame:
        code = c["code"]
        if code in reg:
            r = reg[code]
            if r["visual_refs"]["status"] != "APPROVED":
                blockers.append(f"visual_reference_not_approved:{code}")
            else:
                image_refs.extend(r["visual_refs"].get("codes", []))
            desc = r["prompt_description"]
        elif code in temps:
            t = temps[code]
            desc = t["prompt_description"]
            if t.get("visual_ref"):
                image_refs.append(t["visual_ref"])
        else:
            blockers.append(f"unknown_character:{code}")
            continue
        descs.append((c, desc))
        if c.get("speaks"):
            if code in reg:
                vr = reg[code]["voice_refs"]
                if vr["status"] == "APPROVED":
                    audio_refs.extend(vr.get("codes", []))
                    if not vr.get("file_available"):
                        warnings.append(f"voice_ref_{code}_only_in_higgsfield (use the copy already uploaded there; not yet in our storage)")
                else:
                    warnings.append(f"no_approved_voice_reference:{code} (model voice will be used: test, do not assume)")
            elif code in temps and temps[code].get("voice_ref"):
                audio_refs.append(temps[code]["voice_ref"])
    loc = plan.get("location", {})
    if loc.get("ref"):
        image_refs.append(loc["ref"])
    seen = set()
    image_refs = [x for x in image_refs if not (x in seen or seen.add(x))]
    if len(image_refs) > model["max_image_refs"]:
        warnings.append(f"{len(image_refs)} image refs > {model['max_image_refs']} tested: keep speaker > other character > location")
        image_refs = image_refs[:model["max_image_refs"]]
    if len(audio_refs) > model["max_audio_refs"]:
        blockers.append("too_many_audio_refs")

    start = plan.get("start_state", "")
    if prev_end_state is not None and start.strip() != prev_end_state.strip():
        blockers.append("continuity_start_state_differs_from_previous_end_state")

    line = plan.get("dialogue", {}).get("line", "")
    low = line.lower()
    turkish = [w for w in cfg["turkish_markers"] if re.search(rf"\b\w*{re.escape(w)}\w*\b", low)]
    if turkish:
        blockers.append("turkish_words_in_dialogue:" + ",".join(turkish))

    # English prompt, one block (F2 reference-to-video shape)
    who = []
    for c, d in descs:
        pos = c.get("position", "")
        role = "He is the only one who speaks." if c.get("speaks") else "He keeps his mouth closed and only listens, breathing and blinking naturally."
        if reg.get(c["code"], {}).get("identity", {}).get("species") == "cat":
            role = "He makes only natural cat sounds, if any."
        who.append(f"{_s(f'{d}, {pos}')} {_s(c.get('action', ''))} {role}".replace("  ", " ").strip())
    cam = plan.get("camera", {})
    parts = [
        plan.get("style", "Stylised 3D caricature characters (head about 1.3x, normal adult bodies) in a photoreal, lived-in car-repair workshop; neutral cool overcast daylight; shallow depth of field, busy background softly blurred."),
        f"Location: {_s(loc.get('description', ''))}" if loc.get("description") else "",
        "Characters: " + " ".join(who),
        f"Start: {_s(start)}" if start else "",
        f"Camera: {cam.get('size', '')}, {cam.get('angle', '')}, {cam.get('movement', 'locked off')}.".replace(" ,", ""),
        f"Lighting: {plan.get('lighting', 'soft overcast daylight from the open gate, natural contrast')}.",
        f"Acting: {_s(plan.get('acting', ''))} Face: {_s(plan.get('expressions', ''))}".strip(),
        (f"Dialogue (Azerbaijani, natural Baku speech, the speaker only): \"{line}\"" if line else "No dialogue."),
        f"Sound: {plan.get('sound', 'workshop room tone, no music')}.",
        f"End: {_s(plan.get('end_state', ''))}" if plan.get("end_state") else "",
        f"Framing for 16:9 master and 9:16 crop: {cfg['safe_area']}.",
        "Avoid: " + "; ".join([cfg["always_negative"], *plan.get("negatives", [])]) + ".",
    ]
    prompt = " ".join(p for p in parts if p and not p.endswith(": "))
    prompt_wo_dialogue = prompt.replace(line, "") if line else prompt
    for n in _names(reg, temps):
        if re.search(rf"\b{re.escape(n)}\b", prompt_wo_dialogue.lower()):
            blockers.append(f"character_name_in_prompt:{n}")

    credits = expected_credits(ctx, seconds)
    ep, sc = plan["episode"], plan["scene"]
    speaker = speakers[0]["code"] if speakers else "—"
    msg = "\n".join([
        f"🎬 {ep} · {sc} · {seconds} san · danışan: {speaker}",
        f"Model: {model['name']} · {model['mode']} · {model['resolution']} · {model['aspect']}",
        f"Gözlənilən xərc: {credits if credits is not None else 'NAMƏLUM'} kredit (müşahidə olunan qiymət, zəmanət deyil)",
        f"Şəkil referansları: {', '.join(image_refs) or '—'}",
        f"Səs referansları: {', '.join(audio_refs) or '—'}",
        f"Əvvəlki səhnədən: {prev_end_state or start or '—'}",
        f"Növbəti səhnəyə: {plan.get('end_state', '—')}",
        "",
        "PROMPT:",
        prompt,
        "",
        f"Replika (dəqiq): {line or '—'}",
        "Yenidən generasiya şərtləri: " + ("; ".join(plan.get("regen_if", [])) or "yanlış danışan ağzı, personaj üzü dəyişib, türk tələffüzü, kadrdan çıxan baş/əl"),
    ])
    if len(msg) > cfg["telegram_max_chars"]:
        warnings.append("message_longer_than_telegram_limit")
    if blockers:
        msg = "⛔ Paket hazır deyil: " + ", ".join(blockers) + "\n\n" + msg
    return Package(ep, sc, not blockers, msg, blockers, warnings, credits, {"image": image_refs, "audio": audio_refs})


def build_episode(scenes: list[dict], ctx: dict | None = None) -> list[Package]:
    ctx = ctx or load_context()
    out, prev = [], None
    for s in scenes:
        p = build(s, ctx, prev)
        out.append(p)
        prev = s.get("end_state")
    return out
