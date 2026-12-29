"""Character identity blocks for prompts (R-160..R-164). Reads the canon registry; never writes names into prompts."""
from __future__ import annotations

from pathlib import Path

import yaml


def load_registry(series_dir: str | Path) -> dict:
    return yaml.safe_load((Path(series_dir) / "characters.yaml").read_text())


def permanent(reg: dict) -> dict[str, dict]:
    return {c["code"]: c for c in reg["permanent"]}


def for_sync(reg: dict) -> list[dict]:
    """Payload for /api/characters/sync. Reference status comes from canon only (PENDING unless approved)."""
    out = []
    for c in reg["permanent"]:
        out.append({"code": c["code"], "display_name": c["display_name"], "aliases": c.get("aliases", []),
                    "canon_status": c.get("canon_status", "PROPOSED"), "identity": c.get("identity", {}),
                    "visual_ref_status": c.get("visual_refs", {}).get("status", "PENDING"),
                    "voice_ref_status": c.get("voice_refs", {}).get("status", "PENDING"),
                    # file availability is never assumed: asset ids are attached only after the file is verified in storage
                    "voice_ref_asset_ids": []})
    return out


def missing_references(reg: dict, codes: list[str]) -> list[str]:
    """Characters in a shot whose visual reference is not approved: generation must not proceed with them (CLAUDE.md §4)."""
    p = permanent(reg)
    return [c for c in codes if c in p and p[c].get("visual_refs", {}).get("status") != "APPROVED"]


def identity_block(reg: dict, codes: list[str], temporary: list[dict] | None = None, described: bool = False) -> str:
    """English prompt block: descriptions (no names), height relations, language rule.

    described: the prompt already describes the permanent characters (next to their images), so do not repeat it."""
    p = permanent(reg)
    lines = []
    people = [p[c] for c in codes if c in p]
    for c in [] if described else people:
        lines.append(f"- {c['prompt_description']}.")
    for t in temporary or []:
        i = t.get("identity", {})
        desc = ", ".join(str(i[k]) for k in ("age", "gender", "build", "look", "clothing", "hair") if i.get(k))
        lines.append(f"- {desc} (same face, clothes and voice in every shot of this episode).")
    hs = [(c["prompt_description"].split(" with ")[0], c["identity"].get("height_cm")) for c in people if c.get("identity", {}).get("height_cm")]
    pairs = [(hs[i], hs[j]) for i in range(len(hs)) for j in range(i + 1, len(hs))]
    if len(hs) > 3:                                     # a chain by height says the same in fewer words
        by = sorted(hs, key=lambda x: x[1])
        pairs = list(zip(by, by[1:]))
    for (a, ha), (b, hb) in pairs:
        if ha != hb:
            tall, short, d = (a, b, ha - hb) if ha > hb else (b, a, hb - ha)
            lines.append(f"- Keep real proportions: {tall} is exactly {d} cm taller than {short} ({max(ha, hb)} cm vs {min(ha, hb)} cm).")
    if any(c.get("identity", {}).get("species") == "cat" for c in people):
        lines.append("- The cat only makes natural cat sounds, never words.")
    lines.append(f"- Speech: {reg['language_rule']}")
    return "\n".join(lines)
