"""One episode from the approved script to the finished video. Guide: docs/EPISODE_PIPELINE.md

    python -m akif.episode status  PLAN                 what is done, what comes next, credits left
    python -m akif.episode request PLAN CLIP            the checked request (JSON) for the price quote and the generation
    python -m akif.episode reserve PLAN CLIP --quote 11 [--reason "..."]   before sending: cap, doubles, retake rule
    python -m akif.episode sent    PLAN CLIP --id REQUEST_ID               right after sending
    python -m akif.episode done    PLAN CLIP --file take.mp4 [--credits 11]
    python -m akif.episode failed  PLAN CLIP --credits 0 --why "..."
    python -m akif.episode check   PLAN CLIP            quality gates + pictures for the review
    python -m akif.episode verdict PLAN CLIP PASS|RETAKE --note "..."      the reviewer's decision on LOOK points
    python -m akif.episode finish  PLAN                 cut, sound, 16:9, 9:16, outro, final checks

It calls no provider and publishes nothing. After each step that changes something the owner's Telegram status is updated
(akif.telegram_status); without a bot token, or when Telegram fails, the step works the same.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys

from ..outro import OutroBlocked
from ..regen.references import ReferenceBlocked as RefError
from ..telegram_status import update as telegram
from .ledger import Blocked, Ledger
from .plan import Plan, PlanError


def state(plan: Plan, led: Ledger) -> list[dict]:
    rows = []
    for c in plan.d.get("order", plan.clips):
        n, row = len(led.takes(c)), {"clip": c, "takes": len(led.takes(c)), "next": "generate"}
        if any(o["clip"] == c and o["state"] in ("RESERVED", "SENT") for o in led.ops):
            row["next"] = "wait"
        elif n or plan.clips[c].get("use"):
            r = json.loads(plan.report(c).read_text()) if plan.report(c).exists() else None
            v = r and (r.get("review", {}).get("verdict") or r["verdict"])
            row |= {"next": {None: "check", "LOOK": "review", "RETAKE": "retake" if n < led.takes_max else "out of takes", "PASS": "ready"}[v], "verdict": v}
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("status", "request", "reserve", "sent", "done", "failed", "check", "verdict", "finish"):
        s = sub.add_parser(c)
        s.add_argument("plan")
        if c not in ("status", "finish"):
            s.add_argument("clip")
        for o, t, need in {"reserve": [("quote", float, True), ("reason", str, False)], "sent": [("id", str, True)],
                           "done": [("file", str, True), ("credits", float, False)], "failed": [("credits", float, True), ("why", str, True)],
                           "verdict": [("note", str, True)]}.get(c, []):
            s.add_argument(f"--{o}", type=t, required=need)
        if c == "verdict":
            s.add_argument("verdict", choices=["PASS", "RETAKE"])
    a = p.parse_args(argv)

    def tell(fail: str = "") -> None:
        telegram(a.plan, fail=fail, log=lambda m: print(m, file=sys.stderr))   # stdout stays the step's own output

    try:
        plan = Plan(a.plan)
        work, takes = plan.file(plan.d.get("work", "work")), plan.file(plan.d.get("takes", "takes"))
        led = Ledger(plan.file(plan.d.get("ledger", "ledger.json")), plan.d["cap_credits"])
        if a.cmd == "status":
            for r in state(plan, led):
                print(" ".join(f"{k}={v}" for k, v in r.items()))
            print(f"credits: {led.spent():g} used, {led.left():g} left of {led.cap:g}")
        elif a.cmd == "request":
            print(json.dumps(plan.build(a.clip), ensure_ascii=False, indent=1))
        elif a.cmd == "reserve":
            o = led.reserve(a.clip, plan.build(a.clip), a.quote, plan.d["model"], a.reason or "")
            print(f"reserved: clip {a.clip} take {o['take']}, {a.quote:g} credits, {led.left():g} left")
        elif a.cmd == "sent":
            led.sent(a.clip, a.id)
        elif a.cmd == "done":
            o = led._open(a.clip, ("SENT",))
            takes.mkdir(parents=True, exist_ok=True)
            f = takes / f"{a.clip}-v{o['take']}.mp4"
            if f.exists():
                raise Blocked(f"{f.name} already exists: takes are never overwritten")
            shutil.copyfile(a.file, f)
            led.done(a.clip, f.name, a.credits)
            (takes / f"{f.stem}.request.json").write_text(json.dumps(plan.build(a.clip), ensure_ascii=False, indent=1))
            print(f)
        elif a.cmd == "failed":
            led.failed(a.clip, a.credits, a.why)
        elif a.cmd == "check":
            from .qc import check
            work.mkdir(parents=True, exist_ok=True)
            s, out = plan.scene(a.clip), plan.report(a.clip)
            m = {c: v for c, v in plan.masters().items() if c in s["characters"]}
            r = check(plan.raw(a.clip), plan.lines(a.clip), m, s["duration"], plan.cfg["qc"], out)
            out.write_text(json.dumps(r, ensure_ascii=False))
            print(r["verdict"], json.dumps({k: r[k] for k in ("identity", "cuts")}))
            for l in r["lines"]:
                print("  ", {k: v for k, v in l.items() if k != "place"})
            for i in r["issues"]:
                print("  -", i["level"], i["gate"], i["text"])
        elif a.cmd == "verdict":
            f = plan.report(a.clip)
            r = json.loads(f.read_text())
            if r["verdict"] == "RETAKE" and a.verdict == "PASS" and any(i["gate"] == "technical" for i in r["issues"] if i["level"] == "FAIL"):
                raise Blocked("a technical failure cannot be waved through")
            f.write_text(json.dumps(r | {"review": {"verdict": a.verdict, "note": a.note}}, ensure_ascii=False))
        elif a.cmd == "finish":
            bad = [r for r in state(plan, led) if r["next"] != "ready"]
            if bad and not plan.d.get("accept_flaws"):
                raise Blocked("not ready: " + ", ".join(f"{r['clip']} ({r['next']})" for r in bad))
            from .edit import finish
            tell()
            r = finish(plan, work.parent / plan.d.get("final", "final"))
            print("READY FOR THE OWNER" if r["ok"] else "FINAL CHECK FAILED", json.dumps({k: r[k] for k in ("files", "checks", "dialogue")}, indent=1))
            if not r["ok"]:
                tell("Final yoxlamasından keçmədi, düzəldilir")
                raise SystemExit(1)
        if a.cmd not in ("status", "request"):
            tell()
    except (Blocked, PlanError, OutroBlocked, RefError) as e:
        raise SystemExit(f"BLOCKED: {e}")


if __name__ == "__main__":
    main()
