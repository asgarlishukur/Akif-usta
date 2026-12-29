"""The review sheet of one clip (D-86): PASS, FIX or FAIL, criterion by criterion.

`check` writes the sheet with what the machine measured. The session looks at the pictures and writes for every criterion what
it saw. `verdict` accepts the sheet only when nothing is left open: a criterion nobody looked at stays UNCHECKED and blocks a PASS,
and one sentence for everything is refused. What neither the machine nor the session can judge (hearing, humour) is always
reported to the owner as not checked.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from . import memory as M
from .ledger import Blocked

RESULTS = ("PASS", "FIX", "FAIL")
RANK = {"PASS": 0, "FIX": 1, "FAIL": 2}
HOW = """# Review sheet. Look at the contact sheet, the lip strips and single frames of the clip, then fill in:
#   result: PASS, FIX (free edit or sound work repairs it) or FAIL (generate again). Leave UNCHECKED what you did not look at.
#   seen:   what you saw and at which second, for this criterion only.
#   cause, known (yes / likely / no): only for FIX and FAIL. Write "no" when the cause is unknown, never guess it into a fact.
"""


def file_sha(f: Path) -> str:
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()[:16]


def template(criteria: list[dict], tags: set[str], issues: list[dict], level: str, sha: str, against: str | None) -> dict:
    rows, marks = [], [i for i in issues if i["level"] != "FREE"]
    for c in criteria:
        if c["level"] != level or not M.applies(c["when"], tags):
            continue
        r = {"id": c["id"], "text": c["text"], "how": c["how"]}
        if c["how"] == "owner":
            r["result"] = "UNCHECKED"
        elif c["how"] == "auto" and not any(i["gate"] in c["gates"] for i in marks):
            r |= {"result": "PASS", "seen": "measured by the machine"}
        else:
            r |= {"result": "UNCHECKED", "seen": ""}
            if c["how"] == "auto":
                r["marks"] = [{"machine": i["text"], "level": i["level"], "result": "UNCHECKED", "seen": ""} for i in marks if i["gate"] in c["gates"]]
        rows.append(r)
    d = {"sha": sha, "criteria": rows}
    if against:
        d["compare"] = {"against": against, "better": "", "why": ""}
    return d


def write(path: Path, sheet: dict) -> bool:
    """Never overwrites answers about the same file."""
    if path.exists() and (yaml.safe_load(path.read_text()) or {}).get("sha") == sheet["sha"]:
        return False
    path.write_text(HOW + yaml.safe_dump(sheet, allow_unicode=True, sort_keys=False, width=180))
    return True


def judge(sheet: dict, verdict: str, sha: str, note_min: int = 15) -> dict:
    """The verdict that follows from the sheet, or Blocked with everything that is missing."""
    if sheet["sha"] != sha:
        raise Blocked("the review sheet belongs to another file: run check again")
    bad, notes, worst = [], [], "PASS"

    def answer(name: str, r: dict, needs: int = note_min) -> None:
        nonlocal worst
        if r["result"] not in RESULTS:
            bad.append(f"{name}: UNCHECKED")
            return
        if len(str(r.get("seen", "")).strip()) < needs:
            bad.append(f"{name}: write what you saw")
        notes.append(M.norm(str(r.get("seen", ""))))
        worst = max(worst, r["result"], key=RANK.get)

    for r in sheet["criteria"]:
        if r["how"] == "owner":
            if r["result"] != "UNCHECKED":
                bad.append(f"{r['id']}: only the owner can judge this, leave it UNCHECKED")
            continue
        if marks := r.get("marks"):
            for n, m in enumerate(marks, 1):                     # waving a machine FAIL through needs the evidence in full
                answer(f"{r['id']} mark {n} ({m['machine']})", m, 40 if m["level"] == "FAIL" and m["result"] == "PASS" else note_min)
            if all(m["result"] in RESULTS for m in marks):
                r["result"] = max((m["result"] for m in marks), key=RANK.get)
                r["seen"] = " | ".join(m["seen"] for m in marks if m["result"] == r["result"])
        elif r["how"] == "auto" and r["result"] == "PASS":
            continue
        else:
            answer(r["id"], r)
        if r["result"] in ("FIX", "FAIL") and (not str(r.get("cause", "")).strip() or str(r.get("known", "")) not in ("yes", "likely", "no", "True", "False")):
            bad.append(f"{r['id']}: a {r['result']} needs `cause` and `known: yes | likely | no`")
    if len(set(notes)) < len(notes):
        bad.append("the same sentence stands under several criteria: say for each one what you saw")
    c = sheet.get("compare")
    if c and verdict != "FAIL" and (c["better"] not in ("new", "old") or len(str(c["why"]).strip()) < 40):
        bad.append(f"compare with {c['against']}: better: new or old, and why (at least 40 letters, by criterion). Unsure means old")
    if verdict == "FAIL" and worst == "FAIL":                    # a clear failure needs no complete sheet: do not spend more time on it
        bad = [b for b in bad if "UNCHECKED" not in b]
    if bad:
        raise Blocked("the review is not finished:\n  - " + "\n  - ".join(bad))
    if verdict != worst:
        raise Blocked(f"the sheet says {worst}, not {verdict}")
    return {"verdict": verdict, "kept": c["better"] if c and verdict != "FAIL" else None,
            "faults": [{"criterion": r["id"], "result": r["result"], "problem": r["seen"], "cause": f"{r['cause']} (known: {_known(r['known'])})"}
                       for r in sheet["criteria"] if r["result"] in ("FIX", "FAIL")],
            "passed": [r["id"] for r in sheet["criteria"] if r["result"] == "PASS"],
            "waved": [m["machine"] for r in sheet["criteria"] for m in r.get("marks", []) if m["level"] == "FAIL" and m["result"] == "PASS"],
            "unchecked": [r["text"] for r in sheet["criteria"] if r["result"] == "UNCHECKED"]}


def _known(v) -> str:
    return {"True": "yes", "False": "no"}.get(str(v), str(v))


# ---------- old and new side by side ----------

def compare(old: Path, new: Path, reports: dict, out: Path) -> list[str]:
    """One picture with both versions at the same share of their length, and the measured differences."""
    import cv2
    import numpy as np
    from . import picture as P
    rows = []
    for f, name in ((old, "OLD"), (new, "NEW")):
        fr = P.frames(f, 640, 360)
        cells = []
        for i in np.linspace(2, len(fr) - 3, 12).astype(int):
            x = fr[i].copy()
            cv2.putText(x, f"{name} {i / P.FPS:.1f}", (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
            cells.append(x)
        rows += [np.hstack(cells[:6]), np.hstack(cells[6:])]
    cv2.imwrite(str(out), np.vstack([rows[0], rows[2], rows[1], rows[3]]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    text = []
    for name, r in reports.items():
        if r:
            text.append(f"{name}: " + ", ".join([f"identity {r['identity']}", f"worst word {max([l['worst_ms'] or 0 for l in r['lines']], default=0)} ms",
                                                 f"lips without a line {len(r.get('silent', []))}", f"marks {sum(i['level'] != 'FREE' for i in r['issues'])}"]))
    return text


# ---------- the finished video ----------

def episode_issues(plan, tl: dict, reports: dict, result: dict | None = None) -> list[dict]:
    """What can be measured on the cut as a whole."""
    e, out = plan.cfg["edit"], []

    def add(gate: str, text: str):
        out.append({"level": "LOOK", "gate": gate, "text": text})

    for s in tl["says"]:
        for a, b, _, n in s["place"]:
            if b - a > .15 and n / (b - a) < e["rushed"]:
                add("pace", f"{s['id']}: {a:.1f}-{b:.1f} s of the recording is sped up by {1 - n / (b - a):.0%}")
    if abs(tl["seconds"] - e["story_seconds"]) > .05:
        add("length", f"the story is {tl['seconds']:.2f} s, the series standard is {e['story_seconds']} s plus the outro")
    end = max((s["at"] + s["n"] for s in tl["says"]), default=0)
    if tl["seconds"] - end < e["last_silence"]:
        add("ending", f"only {tl['seconds'] - end:.2f} s between the last word and the outro")
    sizes = []
    for s in tl["shots"]:
        if s.get("rewind"):
            continue
        a, b = s["from"] / 24, (s["from"] + s["n"]) / 24
        rep = reports[s["clip"]]
        for lo, hi in zip([a, *[c for c in rep["cuts"] if a < c < b]], [*[c for c in rep["cuts"] if a < c < b], b]):
            h = max((sorted(x[3] for f, x in zip(p["frames"], p["boxes"]) if lo <= f / 24 < hi)[len([f for f in p["frames"] if lo <= f / 24 < hi]) // 2]
                     for p in rep["faces"] if any(lo <= f / 24 < hi for f in p["frames"])), default=0) / 720
            sizes.append((s["id"], (s["at"] / 24) + lo - a, "close" if h > .42 else "medium close" if h > .24 else "medium" if h > .13 else "wide"))
        for q in rep.get("silent", []):
            x, y = max(a, q["from"]), min(b, q["to"])
            if y - x > .3:
                add("silent", f"{s['id']}: {q['who'] or 'somebody'} moves the lips without a line at {s['at'] / 24 + x - a:.1f} s of the video")
    for x, y, z in zip(sizes, sizes[1:], sizes[2:]):
        if x[2] == y[2] == z[2] and x[2] in ("close", "medium close"):
            add("sizes", f"three {x[2]} pictures in a row from {x[1]:.1f} s ({x[0]}, {y[0]}, {z[0]})")
    if result:
        out += [{"level": "FAIL", "gate": "length", "text": f"{k}: {c}"} for k, c in result["checks"].items() if not c["ok"]]
        out += [{"level": "FAIL", "gate": "dialogue", "text": f"{d['id']}: {d['off_ms']} ms off, match {d['match']}"} for d in result["dialogue"]
                if abs(d["off_ms"]) > e["tolerance_ms"] or d["match"] <= .8]
    return out
