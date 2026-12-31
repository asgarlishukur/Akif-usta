"""One episode from the approved script to the finished video. Guide: docs/EPISODE_PIPELINE.md

    python -m akif.episode status    PLAN                 what is done, what comes next, credits left
    python -m akif.episode start     PLAN --why "..."     first step of every work round, free re-edits too: status and 5-minute watch
    python -m akif.episode board     PLAN                 all technical cards: continuity, camera, physics, actions, dialogue, story time (D-87)
    python -m akif.episode card      PLAN CLIP            one card: faults, the prompt written from it, the state for the next clip, a sketch of the map
    python -m akif.episode preflight PLAN CLIP            compulsory: canon, lessons, golden examples, prompt, physics, dialogue (D-86)
    python -m akif.episode request   PLAN CLIP            the checked request (JSON) for the price quote and the generation
    python -m akif.episode reserve   PLAN CLIP --quote 11 [--reason "..."] [--owner-ok "..."]   needs a passed preflight; cap, doubles, retake rule
    python -m akif.episode sent      PLAN CLIP --id REQUEST_ID               right after sending
    python -m akif.episode done      PLAN CLIP --file take.mp4 [--credits 11]
    python -m akif.episode failed    PLAN CLIP --credits 0 --why "..."
    python -m akif.episode check     PLAN CLIP            quality gates, pictures and the review sheet
    python -m akif.episode compare   PLAN CLIP            the new take next to the old one
    python -m akif.episode track     PLAN CLIP --from 0 --to 2.8 --box cake=600,300,90,80 --box bonnet=...   do things move together?
    python -m akif.episode verdict   PLAN CLIP PASS|FIX|FAIL                 closes the filled review sheet and writes the memory
    python -m akif.episode fixed     PLAN CLIP --how "..." --result "..."    the free repair of a FIX is done and looked at
    python -m akif.episode feedback  PLAN CLIP PASS|FIX|FAIL --criterion ID --text "..."   the owner's own words about a clip
    python -m akif.episode lessons   PLAN                 what this episode taught, what is still open
    python -m akif.episode scope     PLAN J-007 general|episode [--rule "..."]   is this lesson for every episode or only for this story?
    python -m akif.episode costs     PLAN                 planned against real credits
    python -m akif.episode finish    PLAN                 cut, sound, 16:9, outro, final checks, review sheet of the whole video
    python -m akif.episode deliver   PLAN                 closes the final sheet: only then may the owner see the video

It calls no provider and publishes nothing. After each step that changes something the owner's Telegram status is updated
(akif.telegram_status); without a bot token, or when Telegram fails, the step works the same.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys

import yaml

from . import card as K, costs as C, memory as M, preflight as F, review as R
from ..outro import OutroBlocked
from ..regen.references import ReferenceBlocked as RefError
from .. import telegram_notify, telegram_status
from ..telegram_status import update as telegram
from ..telegram_watch import ensure
from .ledger import Blocked, Ledger, key
from .plan import Plan, PlanError


CHANGES = ("start", "preflight", "reserve", "sent", "done", "failed", "check", "verdict", "fixed", "feedback", "finish")


def state(plan: Plan, led: Ledger, clips=None) -> list[dict]:
    rows = []
    for c in clips or plan.d.get("order", plan.clips):
        n, row = len(led.takes(c)), {"clip": c, "takes": len(led.takes(c)), "next": "generate"}
        if any(o["clip"] == c and o["state"] in ("RESERVED", "SENT") for o in led.ops):
            row["next"] = "wait"
        elif n or plan.clips[c].get("use"):
            r = json.loads(plan.report(c).read_text()) if plan.report(c).exists() else None
            v = r and (r.get("review", {}).get("verdict") or ("LOOK" if r.get("qa") else r["verdict"]))       # the machine alone never says PASS
            again = "retake" if n < led.takes_max else "out of takes"
            row |= {"next": {None: "check", "LOOK": "review", "RETAKE": again, "FAIL": again, "PASS": "ready",
                             "FIX": "ready" if r and r.get("review", {}).get("fixed") else "fix"}[v], "verdict": v}
        rows.append(row)
    return rows


def permit(plan: Plan, led: Ledger, clip: str, params: dict, owner_ok: str | None) -> None:
    """What has to be true before a credit is reserved (D-86), on top of the ledger's own rules."""
    f = plan.file(plan.d.get("work", "work")) / f"{clip}.preflight.json"
    p = json.loads(f.read_text()) if f.exists() else None
    if not p:
        raise Blocked(f"clip {clip}: run preflight first")
    if not p["ok"]:
        raise Blocked(f"clip {clip}: the preflight is not passed")
    if p["key"] != key(params):
        raise Blocked(f"clip {clip}: the request changed after the preflight, run it again")
    if p["digest"] != M.digest(plan.series):
        raise Blocked(f"clip {clip}: the canon or the memory changed after the preflight, run it again")
    if p.get("card") != K.stamp(plan.cards(), clip):
        raise Blocked(f"clip {clip}: its card or a neighbour's card changed after the preflight, run it again")
    old = [clip] if led.takes(clip) or plan.clips[clip].get("use") else [r] if (r := plan.clips[clip].get("replaces")) else []
    if not old and (t := plan.twins(clip)):
        raise Blocked(f"clip {clip}: {', '.join(t)} already shows this moment. Write `replaces: {t[0]}` in the plan, then both are compared")
    for c in old:
        row = state(plan, led, [c])[0]
        if row["next"] in ("check", "review"):
            raise Blocked(f"clip {c}: check and judge the existing take before another one is paid for")
        if row["next"] in ("ready", "fix") and not owner_ok:
            raise Blocked(f"clip {c}: the existing take is {row['verdict']}. Use it, repair it for free, or quote the owner's order with --owner-ok")


def board(plan: Plan, cards: dict, work, only: list[str]) -> list[str]:
    """Checks the cards against the map, the physics, the dialogue and each other, and prints what is wrong. Free."""
    maps, faults, story = K.places(plan.series), [], []
    for c in only:
        s, lines = plan.scene(c), plan.lines(c)
        bad = K.check(cards, c, s, lines, F.dialogue(s | {"prompt": s["prompt"] or " "}, lines, plan.cfg["preflight"], F.spoken_seconds)[2], maps, plan.cfg["card"], plan.d.get("objects"), plan.cuts(c))
        k = cards[c]
        print(f"{'OK ' if not bad else 'BAD'} {c}: {k.get('purpose', '')} | story {k.get('story')} | after {k.get('after')} | {len(k.get('shots', []))} shots, {len(k.get('beats', []))} actions")
        print("".join(f"      - {b}\n" for b in bad), end="")
        faults += bad
        if not K.shape(k, s, maps):
            story.append((k["story"][0], k["story"][1], c))
            try:
                K.sketch(k, maps[k["map"]], work / f"{c}.map.jpg")
            except (KeyError, TypeError, ValueError):
                pass
    story.sort()
    for x, y in zip(story, story[1:]):
        if len(only) > 1 and x[1] > y[0] + .05:
            faults.append("story")
            print(f"BAD story: {x[2]} and {y[2]} fill the same seconds ({y[0]:g}-{x[1]:g} s)")
        elif len(only) > 1 and y[0] > x[1] + .05:
            print(f"    story: nothing is planned at {x[1]:g}-{y[0]:g} s")
    return faults


def neighbour_takes(plan: Plan, clip: str) -> dict:
    """The takes that stand before and after this clip in the story, as far as they exist."""
    a, b = K.neighbours(plan.cards(), clip)
    a = plan.cards()[clip].get("after") or a                 # footage without a card counts too
    out = {}
    for k, c in (("before", a), ("after", b[0] if b else plan.cards()[clip].get("before"))):
        if c in plan.clips:
            try:
                out[k] = plan.raw(c)
            except PlanError:
                pass
    return out


def learn(plan: Plan, clip: str, take, review: dict, prompt: str, first: bool) -> list[str]:
    """Writes what the verdict taught into the journal. Nobody has to remember it."""
    j, out = M.Journal(plan.journal()), []
    have, ep = M.tags(plan.scene(clip), M.load(plan.series)["tags"]), plan.d["id"]
    for e in j.open(ep, clip):
        if e["take"] != take and e["criterion"] in review["passed"]:
            j.solved(e["id"], e.get("change") or "the next take was right, nobody wrote down what was changed", f"take {take} passed this criterion", prompt)
            out.append(f"{e['id']}: solved, kept as a rule")
    for f in review["faults"]:
        e = j.problem(episode=ep, clip=clip, take=take, criterion=f["criterion"], result_was=f["result"], problem=f["problem"], cause=f["cause"],
                      tags=sorted(have), sha=M.sha(prompt), prompt=prompt, source="review", second=f["second"], repair_idea=f["repair"])
        out.append(f"{e['id']}: {f['criterion']} {f['result']}, open")
    if first and review["verdict"] == "PASS" and not review["faults"]:
        j.good(ep, clip, have, prompt, str(plan.raw(clip)))
    return out


def prompt_of(plan: Plan, clip: str) -> str:
    """The scene text as it was sent with the take in use."""
    f = plan.raw(clip)
    f = next((g for g in (f.with_suffix(".request.json"), f.with_name("-".join(f.stem.split("-")[:-1]) + ".request.json")) if g.exists()), None)
    return json.loads(f.read_text())["prompt"].split("\nSCENE\n", 1)[-1] if f else plan.scene(clip)["prompt"]


def boxes(items: list[str]) -> dict:
    return {k: tuple(float(x) for x in v.split(",")) for k, v in (i.split("=", 1) for i in items)}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("status", "start", "board", "card", "scope", "preflight", "request", "reserve", "sent", "done", "failed", "check", "compare", "track", "verdict", "fixed", "feedback", "lessons", "costs",
              "finish", "deliver"):
        s = sub.add_parser(c)
        s.add_argument("plan")
        if c == "scope":
            s.add_argument("entry")
            s.add_argument("scope", choices=("general", "episode"))
            s.add_argument("--rule")
        elif c not in ("status", "start", "board", "lessons", "costs", "finish", "deliver"):
            s.add_argument("clip")
        for o, t, need in {"reserve": [("quote", float, True), ("reason", str, False), ("owner-ok", str, False)], "sent": [("id", str, True)],
                           "done": [("file", str, True), ("credits", float, False)], "failed": [("credits", float, True), ("why", str, True)],
                           "track": [("from", float, True), ("to", float, True)], "start": [("why", str, True)], "fixed": [("how", str, True), ("result", str, True)],
                           "feedback": [("criterion", str, True), ("text", str, True)]}.get(c, []):
            s.add_argument(f"--{o}", type=t, required=need)
        if c in ("verdict", "feedback"):
            s.add_argument("verdict", choices=R.RESULTS)
        if c == "track":
            s.add_argument("--box", action="append", required=True)
    a = p.parse_args(argv)

    def verdicts() -> dict:
        return {r["clip"]: r.get("verdict") for r in state(plan, led, plan.clips)}

    def tell() -> None:
        telegram(a.plan, log=lambda m: print(m, file=sys.stderr))   # stdout stays the step's own output

    try:
        plan = Plan(a.plan)
        work, takes = plan.file(plan.d.get("work", "work")), plan.file(plan.d.get("takes", "takes"))
        led = Ledger(plan.file(plan.d.get("ledger", "ledger.json")), plan.d["cap_credits"])
        work_round = plan.file(plan.d.get("ledger", "ledger.json")).with_name("round.json")

        def note_round(open_: bool, why: str | None = None) -> None:
            old = json.loads(work_round.read_text()) if work_round.exists() else {}
            if old.get("open") != open_ or why:
                work_round.parent.mkdir(parents=True, exist_ok=True)
                work_round.write_text(json.dumps({"open": open_, "why": why or (old.get("why") if old.get("open") else None)}, ensure_ascii=False))

        def say_started() -> None:
            """Tells the owner once per round that work has begun. Not delivered = tried again at the next step (D-91)."""
            try:
                r = json.loads(work_round.read_text())
                if r.get("told"):
                    return
                t = telegram_status.token()
                if not t:
                    print(telegram_status.NO_TOKEN)
                elif telegram_notify.started(telegram_status.http_api(t), plan.d.get("title", plan.d["id"]), r.get("why") or ""):
                    work_round.write_text(json.dumps(r | {"told": True}, ensure_ascii=False))
            except Exception as e:   # R-105
                print(f"telegram: {type(e).__name__}, start message not sent", file=sys.stderr)

        if a.cmd in CHANGES:                    # whoever forgets `start` still gets the right status and the watch
            note_round(True, a.why if a.cmd == "start" else None)
            say_started()
            if ensure(a.plan):
                print("telegram: 5-minute watch started", file=sys.stderr)
            tell() if a.cmd in ("start", "check") else None
        if a.cmd == "status":
            for r in state(plan, led):
                print(" ".join(f"{k}={v}" for k, v in r.items()))
            print(f"credits: {led.spent():g} used, {led.left():g} left of {led.cap:g}")
        elif a.cmd in ("card", "board"):
            work.mkdir(parents=True, exist_ok=True)
            cards = plan.cards()
            if a.cmd == "card" and a.clip not in cards:
                raise Blocked(f"clip {a.clip}: no technical card")
            faults = board(plan, cards, work, [a.clip] if a.cmd == "card" else list(cards))
            if a.cmd == "card" and (s := plan.scene(a.clip))["prompt"]:
                print("\nPROMPT\n" + s["prompt"], "\nTHE NEXT CLIP STARTS WITH\n" + yaml.safe_dump(K.end(cards[a.clip]), allow_unicode=True, sort_keys=True, width=180), sep="\n")
            if a.cmd == "board" and (left := plan.without_card()):
                faults.append("no card")
                print("without a card:", ", ".join(left))
            if faults:
                raise SystemExit(1)
        elif a.cmd == "request":
            print(json.dumps(plan.build(a.clip), ensure_ascii=False, indent=1))
        elif a.cmd == "preflight":
            j = M.Journal(plan.journal())
            r = F.run(plan, a.clip, j, bool(led.takes(a.clip)))
            if r["ok"]:
                for id, text in plan.scene(a.clip).get("check", {}).get("changes", {}).items():
                    if any(e["id"] == id and e["status"] == "OPEN" for e in j.entries):
                        j.change(id, text)
            work.mkdir(parents=True, exist_ok=True)
            (work / f"{a.clip}.preflight.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
            print(F.show(r))
            if not r["ok"]:
                raise SystemExit(1)
        elif a.cmd == "reserve":
            params = plan.build(a.clip)
            permit(plan, led, a.clip, params, a.owner_ok)
            o = led.reserve(a.clip, params, a.quote, plan.d["model"], " · owner: ".join(x for x in (a.reason or "", a.owner_ok) if x))
            print(f"reserved: clip {a.clip} take {o['take']}, {a.quote:g} credits, {led.left():g} left")
            print(C.show(C.table(plan, led, verdicts())).split("\n  ")[0])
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
            r = check(plan.raw(a.clip), plan.lines(a.clip), m, s["duration"], plan.cfg["qc"], out, bool(s.get("camera_fixed")))
            if card := plan.cards().get(a.clip):
                r["issues"] += R.cut_issues(card, r["cuts"])
            out.write_text(json.dumps(r, ensure_ascii=False))
            print(r["verdict"], json.dumps({k: r[k] for k in ("identity", "cuts")}))
            for l in r["lines"]:
                print("  ", {k: v for k, v in l.items() if k != "place"})
            for i in r["issues"]:
                print("  -", i["level"], i["gate"], i["text"])
            mem, old = M.load(plan.series), plan.older(a.clip)
            planned = []
            if card:
                near = neighbour_takes(plan, a.clip)
                planned = R.planned(card, {k: f.name for k, f in near.items()})
                if q := R.fastest_of(plan.raw(a.clip), r["cuts"]):
                    planned.append({"crit": "frame-by-frame", "at": f"{q[0]:g}-{q[1]:g} s", "text": "The second with the most movement"})
                print("look at:", *R.clip_pictures(plan.raw(a.clip), r["cuts"], card, near, out.with_suffix("")), sep="\n  ")
            sheet = R.template(mem["criteria"], M.tags(s, mem["tags"]), r["issues"], "clip", R.file_sha(plan.raw(a.clip)), old and old.name, planned)
            R.write(out.with_suffix(".review.yaml"), sheet)
            print("fill in, then verdict:", out.with_suffix(".review.yaml"))
        elif a.cmd == "compare":
            old, new = plan.older(a.clip), plan.raw(a.clip)
            if not old:
                raise Blocked(f"clip {a.clip}: there is no older version")
            rep = {n: json.loads(f.read_text()) if (f := plan.report(a.clip).with_name(f"{v.stem}.json")).exists() else None for n, v in (("OLD", old), ("NEW", new))}
            out = work / f"{new.stem}.compare.jpg"
            print("\n".join([str(out), *R.compare(old, new, rep, out)]))
        elif a.cmd == "track":
            from .track import together
            r = together(plan.raw(a.clip), getattr(a, "from"), a.to, boxes(a.box))
            (work / f"{plan.raw(a.clip).stem}.track.json").write_text(json.dumps(r))
            print(json.dumps(r, indent=1))
        elif a.cmd == "verdict":
            f, take = plan.report(a.clip), plan.raw(a.clip)
            r = json.loads(f.read_text())
            if a.verdict != "FAIL" and any(i["gate"] == "technical" and i["level"] == "FAIL" for i in r["issues"]):
                raise Blocked("a technical failure cannot be waved through")
            sheet = f.with_suffix(".review.yaml")
            if not sheet.exists():
                raise Blocked("no review sheet: run check")
            if plan.older(a.clip) and a.verdict != "FAIL" and not (work / f"{take.stem}.compare.jpg").exists():
                raise Blocked(f"clip {a.clip}: there is an older version, run compare and look at both")
            v = R.judge(yaml.safe_load(sheet.read_text()), a.verdict, R.file_sha(take), plan.cfg["review"]["note_min"])
            said = learn(plan, a.clip, take.stem, v, prompt_of(plan, a.clip), len(led.takes(a.clip)) == 1)
            f.write_text(json.dumps(r | {"review": v}, ensure_ascii=False))
            print(f"{take.name}: {v['verdict']}" + (f", kept: {v['kept']}" if v["kept"] else ""), *said, *[f"not checked: {u}" for u in v["unchecked"]], sep="\n  ")
            if v["kept"] == "old":
                print("the older version stays in the cut" if not plan.clips[a.clip].get("replaces") else f"use clip {plan.clips[a.clip]['replaces']} in the edit, not {a.clip}")
        elif a.cmd == "fixed":
            f = plan.report(a.clip)
            r = json.loads(f.read_text())
            if r.get("review", {}).get("verdict") != "FIX":
                raise Blocked(f"clip {a.clip}: there is no open FIX")
            j = M.Journal(plan.journal())
            for e in j.open(plan.d["id"], a.clip):
                j.solved(e["id"], f"free repair in the edit: {a.how}", a.result, None)
            r["review"]["fixed"] = {"how": a.how, "result": a.result}
            f.write_text(json.dumps(r, ensure_ascii=False))
        elif a.cmd == "feedback":
            mem, take = M.load(plan.series), plan.raw(a.clip)
            if a.criterion not in {c["id"] for c in mem["criteria"]}:
                raise Blocked(f"unknown criterion {a.criterion}: " + ", ".join(c["id"] for c in mem["criteria"]))
            f = plan.report(a.clip)
            r = json.loads(f.read_text()) if f.exists() else None
            if a.verdict != "PASS":
                missed = bool(r and r.get("review", {}).get("verdict") == "PASS")
                e = M.Journal(plan.journal()).problem(episode=plan.d["id"], clip=a.clip, take=take.stem, criterion=a.criterion, result_was=a.verdict, problem=a.text, cause="(known: no)",
                                                      tags=sorted(M.tags(plan.scene(a.clip), mem["tags"])), sha=M.sha(prompt_of(plan, a.clip)), prompt=prompt_of(plan, a.clip), source="owner",
                                                      missed_by_review=missed)
                if r:
                    f.write_text(json.dumps(r | {"review": {"verdict": a.verdict, "kept": None, "owner": a.text}}, ensure_ascii=False))
                print(f"{e['id']}: open" + (", our own review had missed it" if missed else ""))
            else:
                M.Journal(plan.journal()).good(plan.d["id"], a.clip, M.tags(plan.scene(a.clip), mem["tags"]) | {"owner"}, prompt_of(plan, a.clip), str(take))
        elif a.cmd == "scope":
            e = M.Journal(plan.journal()).scope(a.entry, a.scope, a.rule)
            if not e:
                raise Blocked(f"{a.entry}: no such entry")
            print(f"{a.entry}: {a.scope}. {e['rule']}")
        elif a.cmd == "lessons":
            for e in M.Journal(plan.journal()).entries:
                if e["episode"] == plan.d["id"]:
                    print(f"{e['id']} {e['status']} ({e.get('scope', 'general or this episode only?')}) {e['clip']} [{e['criterion']}] {e['problem']} · cause: {e['cause']}" + (f" · rule: {e['rule']}" if e["rule"] else "") +
                          "".join(f" · did not help: {x}" for x in e["failed_fixes"]))
        elif a.cmd == "costs":
            print(C.show(C.table(plan, led, verdicts())))
        elif a.cmd == "finish":
            bad = [r for r in state(plan, led, dict.fromkeys([*plan.d.get("order", []), *(s["clip"] for s in plan.d["edit"] if "clip" in s)])) if r["next"] != "ready"]
            if bad and not plan.d.get("accept_flaws"):
                raise Blocked("not ready: " + ", ".join(f"{r['clip']} ({r['next']})" for r in bad))
            from .edit import finish
            tell()
            r = finish(plan, work.parent / plan.d.get("final", "final"))
            reports = {s["clip"]: json.loads(plan.report(s["clip"]).read_text()) for s in plan.d["edit"] if "clip" in s}
            pics = work.parent / plan.d.get("final", "final") / "final.cuts.jpg"
            issues = R.episode_issues(plan, r["timeline"], reports, r, R.cut_pictures(r["files"]["16x9"], r["timeline"], pics))
            print("every cut, side by side:", pics)
            sheet = work.parent / plan.d.get("final", "final") / "final.review.yaml"
            R.write(sheet, R.template(M.load(plan.series)["criteria"], {"always"}, issues, "episode", R.file_sha(r["files"]["16x9"]), None, R.cut_rows(r["timeline"])))
            for i in issues:
                print("  -", i["gate"], i["text"])
            print("watch it, fill in, then deliver:", sheet)
            print("CUT DONE" if r["ok"] else "FINAL CHECK FAILED", json.dumps({k: r[k] for k in ("files", "checks", "dialogue")}, indent=1))
            if not r["ok"]:
                tell()
                raise SystemExit(1)
        elif a.cmd == "deliver":
            out = work.parent / plan.d.get("final", "final")
            final = json.loads((out / "final.json").read_text())
            sheet = yaml.safe_load((out / "final.review.yaml").read_text())
            v = R.judge(sheet, "PASS", R.file_sha(final["files"]["16x9"]), plan.cfg["review"]["note_min"])
            j = M.Journal(plan.journal())
            if left := [e for e in j.open(plan.d["id"]) if any(s.get("clip") == e["clip"] for s in plan.d["edit"]) and plan.raw(e["clip"]).stem == e["take"]]:
                if not plan.d.get("accept_flaws"):
                    raise Blocked("open faults in clips of the cut: " + ", ".join(f"{e['id']} ({e['clip']}, {e['criterion']})" for e in left))
                print("tell the owner, known flaws:", *plan.d["accept_flaws"], sep="\n  - ")
            if new := [e["id"] for e in j.entries if e["episode"] == plan.d["id"] and e["status"] == "WORKED" and "scope" not in e]:
                raise Blocked(f"new lessons: {', '.join(new)}. Say for each one with `scope` whether it is for every episode or only for this story")
            c = C.table(plan, led, verdicts())
            j.costs(plan.d["id"], {k: c[k] for k in ("planned", "estimate", "cap", "spent", "wasted", "first_take_share")})
            clip_notes = {s["clip"]: json.loads(plan.report(s["clip"]).read_text()).get("review", {}) for s in plan.d["edit"] if "clip" in s}
            (out / "delivery.json").write_text(json.dumps({"review": v, "costs": c, "clips": clip_notes}, ensure_ascii=False, indent=1))
            note_round(False)
            print("READY FOR THE OWNER", final["files"]["16x9"])
            print("tell the owner, not checked by us:", *v["unchecked"], sep="\n  - ")
            if w := [f"{k}: {x}" for k, n in clip_notes.items() for x in n.get("waved", [])]:
                print("machine alarms that the review overruled:", *w, sep="\n  - ")
            print(C.show(c))
        if a.cmd not in ("status", "start", "board", "card", "scope", "request", "lessons", "costs", "compare", "track"):
            tell()
    except (Blocked, PlanError, OutroBlocked, RefError) as e:
        raise SystemExit(f"BLOCKED: {e}")


if __name__ == "__main__":
    main()
