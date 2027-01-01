"""The review sheet of one clip (D-86): PASS, FIX or FAIL, criterion by criterion.

`check` writes the sheet with what the machine measured. The session looks at the pictures and writes for every criterion what
it saw. `verdict` accepts the sheet only when nothing is left open: a criterion nobody looked at stays UNCHECKED and blocks a PASS,
and one sentence for everything is refused. What neither the machine nor the session can judge (hearing, humour) is always
reported to the owner as not checked.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import yaml

from . import memory as M
from .ledger import Blocked

RESULTS = ("PASS", "FIX", "FAIL")
RANK = {"PASS": 0, "FIX": 1, "FAIL": 2}
HOW = """# Review sheet. Look at the contact sheet, the lip strips and single frames of the clip, then fill in:
#   result: PASS, FIX (free edit or sound work repairs it) or FAIL (generate again). Leave UNCHECKED what you did not look at.
#   seen:   what you saw and at which second, for this criterion only.
#   Only for FIX and FAIL: second (the exact second of the fault), cause, known (yes / likely / no; never guess an unknown cause into a fact),
#   repair (how it can be put right).
"""


def file_sha(f: Path) -> str:
    """The picture and sound of a film, whatever its container says: the shared folder adds an origin stamp to an mp4 after it is written."""
    d = Path(f).read_bytes()
    i, media = 0, []
    while i + 16 <= len(d) and d[4:8] == b"ftyp":
        n = int.from_bytes(d[i:i + 4], "big")
        n = int.from_bytes(d[i + 8:i + 16], "big") if n == 1 else n or len(d) - i
        if n < 8:
            break
        if d[i + 4:i + 8] == b"mdat":
            media.append(d[i:i + n])
        i += n
    return hashlib.sha256(b"".join(media) or d).hexdigest()[:16]


def template(criteria: list[dict], tags: set[str], issues: list[dict], level: str, sha: str, against: str | None, planned: list[dict] | None = None) -> dict:
    """`planned`: what the card (or the cut) promised, moment by moment. Each moment is a row of its own under its criterion."""
    rows, marks = [], [i for i in issues if i["level"] != "FREE"]
    for c in criteria:
        if c["level"] != level or not M.applies(c["when"], tags):
            continue
        if c.get("planned"):
            rows += [{"id": f"{c['id']}: {q['at']}", "crit": c["id"], "text": f"{c['text']}. {q['text']}", "how": "eye", "result": "UNCHECKED", "seen": ""} for q in planned or [] if q["crit"] == c["id"]]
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
        if r["result"] in ("FIX", "FAIL") and (not re.search(r"\d", str(r.get("second", ""))) or len(str(r.get("repair", "")).strip()) < 10):
            bad.append(f"{r['id']}: a {r['result']} needs `second` (when exactly) and `repair` (how to put it right)")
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
            "faults": _faults(sheet["criteria"]),
            "passed": sorted({_crit(r) for r in sheet["criteria"] if r["result"] == "PASS"} - {_crit(r) for r in sheet["criteria"] if r["result"] != "PASS"}),
            "waved": [m["machine"] for r in sheet["criteria"] for m in r.get("marks", []) if m["level"] == "FAIL" and m["result"] == "PASS"],
            "unchecked": [r["text"] for r in sheet["criteria"] if r["result"] == "UNCHECKED"]}


def _crit(r: dict) -> str:
    return r.get("crit", r["id"])


def _faults(rows: list[dict]) -> list[dict]:
    """One fault per criterion: several moments of the same kind are told together."""
    out: dict[str, dict] = {}
    for r in rows:
        if r["result"] not in ("FIX", "FAIL"):
            continue
        new = {"criterion": _crit(r), "result": r["result"], "problem": r["seen"], "cause": f"{r['cause']} (known: {_known(r['known'])})", "second": str(r["second"]), "repair": r["repair"]}
        if old := out.get(_crit(r)):
            new = {k: old[k] if old[k] == new[k] else max(old[k], new[k], key=RANK.get) if k == "result" else f"{old[k]} | {new[k]}" for k in new}
        out[_crit(r)] = new
    return list(out.values())


def _known(v) -> str:
    return {"True": "yes", "False": "no"}.get(str(v), str(v))


# ---------- the clip against its card ----------

def planned(card: dict, near: dict[str, str]) -> list[dict]:
    """What this clip has to show, second by second. near: {"before" / "after": take of the neighbour, when it exists}."""
    from . import card as K
    first, last = K.start(card), K.end(card)
    rows = [{"crit": "start-frame", "at": "first frame", "text": " ".join(K.describe(card, first))}]
    rows += [{"crit": "action-map", "at": f"{b['from']:g}-{b['to']:g} s", "text": b["does"]} for b in card["beats"]]
    changed = {k for k in last if last[k] != first.get(k)}
    rows.append({"crit": "end-frame", "at": "last frame", "text": " ".join(K.describe(card, last, changed)) if changed else "Unchanged"})
    rows += [{"crit": "frame-by-frame", "at": f"{a:g}-{b:g} s", "text": w} for a, b, w in windows(card)]
    return rows + [{"crit": "neighbour", "at": f"{k} {v}", "text": f"Compare with {v}"} for k, v in near.items()]


def cut_issues(card: dict, cuts: list[float], reach: float = .3) -> list[dict]:
    want, out = [s["from"] for s in card["shots"][1:]], []
    out += [f"the cut planned at {w:g} s is not there" + (f", the nearest one is at {min(cuts, key=lambda c: abs(c - w)):g} s" if cuts else "") for w in want if not any(abs(w - c) <= reach for c in cuts)]
    out += [f"a cut at {c:g} s that nobody planned" for c in cuts if not any(abs(w - c) <= 2 * reach for w in want)]
    return [{"level": "LOOK", "gate": "cuts", "text": t} for t in out]


def windows(card: dict) -> list[tuple[float, float, str]]:
    """Moments where physics is at work: these are looked at frame by frame."""
    out = []
    for b in card["beats"]:
        k = [x for x in b.get("set", {}) if x.endswith((".at", ".height", ".in", ".rests_on", ".doors", ".bonnet"))]
        if k:
            out.append((b["from"], b["to"], "Moves: " + ", ".join(k)))
    return out


def clip_pictures(clip: Path, cuts: list[float], card: dict, near: dict[str, Path], out: Path) -> list[str]:
    """<take>.beats.jpg one row per action, <take>.fast.jpg every frame of the difficult moments, <take>.joins.jpg against the neighbours, <take>.last.png."""
    import cv2
    import numpy as np
    from . import picture as P
    fr, made = P.frames(clip), []

    def cell(x, text, w=384):
        x = cv2.resize(x, (w, w * 9 // 16), interpolation=cv2.INTER_AREA)
        cv2.putText(x, text, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, .55, (0, 255, 255), 2)
        return x

    def save(rows, kind):
        wide = max(len(r) for r in rows)
        rows = [np.hstack(r + [np.zeros_like(r[0])] * (wide - len(r))) for r in rows]
        f = out.with_name(f"{out.name}.{kind}.jpg")
        cv2.imwrite(str(f), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
        made.append(str(f))

    save([[cell(fr[i], f"{b['from']:g}-{b['to']:g} | {i / P.FPS:.2f}") for i in np.linspace(b["from"] * P.FPS + 1, min(b["to"] * P.FPS, len(fr)) - 2, 5).astype(int)] for b in card["beats"]], "beats")
    spans = [(a, b) for a, b, _ in windows(card)] + ([q] if (q := fastest(fr, cuts)) else [])
    step = 1 if sum(b - a for a, b in spans) <= 6 else 2                      # long movements: every second frame
    rows = []
    for a, b in spans:
        c = [cell(fr[i], f"{i / P.FPS:.2f}", 240) for i in range(int(a * P.FPS), min(int(b * P.FPS), len(fr)), step)]
        rows += [c[i:i + 12] for i in range(0, len(c), 12)]
    if rows:
        save(rows, "fast")
    side = []
    for k, f in near.items():
        o = P.frames(f)
        pair = [cell(o[-2], f"{f.stem} END", 960), cell(fr[1], f"{clip.stem} START", 960)] if k == "before" else [cell(fr[-2], f"{clip.stem} END", 960), cell(o[1], f"{f.stem} START", 960)]
        side.append(pair)
    if side:
        save(side, "joins")
    cv2.imwrite(str(out.with_name(f"{out.name}.last.png")), fr[-2])
    return made


def fastest_of(clip: Path, cuts: list[float]) -> tuple[float, float] | None:
    from . import picture as P
    return fastest(P.frames(clip, 320, 180), cuts)


def fastest(fr: list, cuts: list[float], seconds: float = 1.0) -> tuple[float, float] | None:
    """The second with the most movement between two cuts."""
    import cv2
    import numpy as np
    from . import picture as P
    g = [cv2.resize(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32) for x in fr]
    d = np.array([np.abs(a - b).mean() for a, b in zip(g, g[1:])])
    for c in cuts:
        d[max(0, int(c * P.FPS) - 2):int(c * P.FPS) + 2] = 0
    n = int(seconds * P.FPS)
    if len(d) <= n:
        return None
    i = int(np.argmax(np.convolve(d, np.ones(n), "valid")))
    return round(i / P.FPS, 2), round((i + n) / P.FPS, 2)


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

def cut_rows(tl: dict) -> list[dict]:
    """Every cut of the finished video gets its own answer."""
    return [{"crit": "continuity", "at": f"{b['at'] / 24:.1f} s", "text": f"{a['id']} > {b['id']}"} for a, b in zip(tl["shots"], tl["shots"][1:])]


def cut_pictures(video: Path, tl: dict, out: Path) -> list[dict]:
    """The last and the first picture around every cut, side by side, and how far the colours jump."""
    import cv2
    import numpy as np
    from . import picture as P
    fr, cells, jump = P.frames(video, 640, 360), [], []
    for a, b in zip(tl["shots"], tl["shots"][1:]):
        k = b["at"]
        if k + 3 >= len(fr):
            continue
        pair = [fr[k - 3].copy(), fr[k + 3].copy()]
        lab = [cv2.cvtColor(x, cv2.COLOR_BGR2LAB).astype(np.float32).reshape(-1, 3).mean(0) for x in pair]
        if not (a.get("rewind") or b.get("rewind") or (a.get("light") or {}).get("out") is not None or (b.get("light") or {}).get("in")):
            jump.append({"at": round(k / P.FPS, 1), "cut": f"{a['id']} > {b['id']}", "light": round(float(lab[1][0] - lab[0][0]) / 2.55, 1),
                         "tint": round(float(np.hypot(*(lab[1][1:] - lab[0][1:]))), 1)})
        for x, t in zip(pair, (f"{k / P.FPS:.1f} {a['id']}", b["id"])):
            cv2.putText(x, t.encode("ascii", "replace").decode(), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 255, 255), 2)
        cells.append(np.hstack(pair))
    if cells:
        cells += [np.zeros_like(cells[0])] * (len(cells) % 2)
        cv2.imwrite(str(out), np.vstack([np.hstack(cells[i:i + 2]) for i in range(0, len(cells), 2)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return jump


def episode_issues(plan, tl: dict, reports: dict, result: dict | None = None, jumps: list[dict] = ()) -> list[dict]:
    """What can be measured on the cut as a whole."""
    e, out = plan.cfg["edit"], []

    def add(gate: str, text: str):
        out.append({"level": "LOOK", "gate": gate, "text": text})

    for s in tl["says"]:
        for a, b, _, n in s["place"]:
            if b - a > .15 and n / (b - a) < e["rushed"]:
                add("pace", f"{s['id']}: {a:.1f}-{b:.1f} s of the recording is sped up by {1 - n / (b - a):.0%}")
    want = plan.d.get("story_seconds", e["story_seconds"])                      # the length approved for this episode (D-92)
    if abs(tl["seconds"] - want) > .05:
        add("length", f"the story is {tl['seconds']:.2f} s, approved are {want} s plus the outro")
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
    for j in jumps:
        if abs(j["light"]) >= e["light_jump"] or j["tint"] >= e["tint_jump"]:
            add("colour", f"{j['cut']} at {j['at']} s: brightness {j['light']:+.0f} %, tint {j['tint']:.0f}")
    if result:
        out += [{"level": "FAIL", "gate": "length", "text": f"{k}: {c}"} for k, c in result["checks"].items() if not c["ok"]]
        out += [{"level": "FAIL", "gate": "dialogue", "text": f"{d['id']}: {d['off_ms']} ms off, match {d['match']}"} for d in result["dialogue"]
                if abs(d["off_ms"]) > e["tolerance_ms"] or d["match"] <= .8]
    return out
