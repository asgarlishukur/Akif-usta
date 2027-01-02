"""Planned against real credits of one episode, and where the difference went."""
from __future__ import annotations


def table(plan, led, state: dict[str, str]) -> dict:
    """state: clip -> PASS / FIX / FAIL / None. A take counts as not used when no shot of the cut comes from it (or from a retouched copy)."""
    made = [c for c in plan.clips if not plan.clips[c].get("use") or led.takes(c)]
    planned = plan.d.get("planned_credits")
    used = [plan.raw(s["clip"]).stem for s in plan.d["edit"] if "clip" in s and _has_take(plan, s["clip"])]
    rows = []
    for c in made:
        t = led.takes(c)
        if t:
            rows.append({"clip": c, "takes": len(t), "credits": sum(o["credits"] for o in t), "wasted": sum(o["credits"] for o in t if not any(u == (f := o["file"].removesuffix(".mp4")) or u.startswith(f + "-") for u in used)),
                         "first_take": len(t) == 1 and state.get(c) in ("PASS", "FIX")})
    before, spent = float(plan.d.get("credits_before", 0)), led.spent()
    out = {"planned": planned, "estimate": sum(plan.scene(c)["duration"] for c in made), "cap": led.cap, "spent": spent + before, "left": led.left(), "clips": rows,
           "wasted": sum(r["wasted"] for r in rows), "first_take_share": round(sum(r["first_take"] for r in rows) / len(rows), 2) if rows else None}
    out["open_clips"] = [c for c in made if not any(o["clip"] == c and o["state"] != "FAILED" for o in led.ops)]          # a reserved clip is already in `spent`
    out["to_come"] = sum(plan.scene(c)["duration"] for c in out["open_clips"])
    return out


def _has_take(plan, clip: str) -> bool:
    try:
        return plan.raw(clip).exists()
    except ValueError:
        return False


def show(c: dict) -> str:
    plan = f"{c['planned']:g}" if c["planned"] is not None else f"not written in the plan (one take of every clip: about {c['estimate']:g})"
    out = [f"planned {plan} · spent {c['spent']:g} · cap {c['cap']:g} · left {c['left']:g}" + (f" · still to generate about {c['to_come']:g}" if c["to_come"] else "")]
    if c["planned"] and c["spent"] > c["planned"]:
        out.append(f"OVER THE PLAN by {c['spent'] - c['planned']:g}")
    if c["to_come"] > c["left"]:
        out.append("THE REST DOES NOT FIT UNDER THE CAP: ask the owner before the next clip")
    out += [f"  {r['clip']}: {r['takes']} take(s), {r['credits']:g} credits" + (f", {r['wasted']:g} not used" if r["wasted"] else "") for r in c["clips"]]
    if c["first_take_share"] is not None:
        out.append(f"good at the first take: {c['first_take_share']:.0%} of the clips · credits for footage that is not used: {c['wasted']:g}")
    return "\n".join(out)
