"""Quality gates of one generated clip. Free and local; numbers come from clips the owner approved or rejected (see `config/episode.yaml`).

FAIL  = generate again (a fault the edit cannot repair)
LOOK  = the machine is not sure: the reviewing Claude session decides from the pictures it saves next to the report. It is never
        the last word: every mark gets its own answer in the review sheet (`review.py`)
FREE  = a fault, but the edit repairs it at no cost
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import faces as F, picture as P, sound as S


def assign(people: list[F.Person], masters: dict, floor: float) -> None:
    """Names every person; two people seen at the same time never get the same name. Unsure (profile, far) = no name."""
    pairs = []
    for i, p in enumerate(people):
        for code, ms in masters.items():
            pairs.append((max(float(v @ m) for v in p.vecs for m in ms), i, code))
    done: dict[int, str] = {}
    for s, i, code in sorted(pairs, reverse=True):
        if i in done or s < floor:
            continue
        mine = set(people[i].frames)
        if any(c == code and mine & set(people[j].frames) for j, c in done.items()):
            continue
        done[i] = code
        people[i].code, people[i].score = code, round(s, 2)


def series(p: F.Person, n: int) -> np.ndarray:
    m = np.full(n, np.nan)
    m[p.frames] = p.mouth
    return m


def sync(mouth: np.ndarray, speech: np.ndarray, a: int, b: int, reach: int = 8) -> tuple[int, float, float]:
    """Frames by which the lips run late (+) or early (-), likeness there, likeness as it is."""
    n, ok = len(mouth), ~np.isnan(mouth)
    m = np.interp(np.arange(n), np.where(ok)[0], mouth[ok])
    idx, r = np.arange(max(a, 0), min(b, n)), []
    for k in range(-reach, reach + 1):
        j = idx + k
        g = (j >= 0) & (j < n)
        g[g] &= ok[j[g]]
        x, y = speech[idx[g]], m[j[g]]
        r.append(float(np.corrcoef(x, y)[0, 1]) if g.sum() > .7 * len(idx) and x.std() > 0 and y.std() > 0 else -1.0)
    k = int(np.argmax(r))
    return k - reach, r[k], r[reach]


def silent_motion(mouth: np.ndarray, busy: list[tuple[float, float]], limit: float, win: int = 15) -> list[tuple[float, float]]:
    """Seconds in which a mouth opens and closes as in speech although this person has no line. A smile is one slow change: the
    slope is taken out, and the mouth has to change direction at least twice."""
    n, hit = len(mouth), []
    m = mouth.copy()
    for a, b in busy:
        m[max(0, int((a - .2) * P.FPS)):int((b + .25) * P.FPS) + 1] = np.nan
    for i in range(0, n - win + 1):
        w = m[i:i + win]
        if np.isnan(w).any():
            continue
        s = np.convolve(w, np.ones(3) / 3, "valid")
        t = np.arange(len(s))
        r = s - np.polyval(np.polyfit(t, s, 1), t)
        d = np.sign(np.diff(s)[np.abs(np.diff(s)) > limit / 4])
        if r.std() > limit and (np.diff(d) != 0).sum() >= 2:
            hit.append(i)
    out: list[list[int]] = []
    for i in hit:
        if out and i <= out[-1][1] + 6:
            out[-1][1] = i + win
        else:
            out.append([i, i + win])
    return [(round(a / P.FPS, 2), round(b / P.FPS, 2)) for a, b in out]


def resting(mouth: np.ndarray, speech: np.ndarray, a: int, b: int, limit: float, win: int = 13) -> list[tuple[float, float]]:
    """Moments inside a line where the voice goes on but the speaker's mouth has stopped (half a second and more)."""
    out: list[list[int]] = []
    for i in range(max(0, a), min(b, len(mouth)) - win + 1):
        w = mouth[i:i + win]
        if not np.isnan(w).any() and w.std() < limit and (speech[i:i + win] > -34).mean() >= .8:
            if out and i <= out[-1][1]:
                out[-1][1] = i + win
            else:
                out.append([i, i + win])
    return [(round(x / P.FPS, 2), round(y / P.FPS, 2)) for x, y in out]


def check(clip: str | Path, lines: list[dict], masters: dict, seconds: float, cfg: dict, out: str | Path | None = None, fixed: bool = False) -> dict:
    """lines: [{id, who, file, at}] as sent. masters: {code: [face vectors]}.
    fixed: the card plans a camera that stands still, so a still picture is no fault (D-89)."""
    issues: list[dict] = []

    def add(level: str, gate: str, text: str):
        issues.append({"level": level, "gate": gate, "text": text})

    i = P.info(clip)
    if (i["w"], i["h"]) != (P.W, P.H) or abs(i["fps"] - P.FPS) > .01 or not i["audio"] or abs(i["duration"] - seconds) > .25:
        add("FAIL", "technical", f"unexpected file: {i}")
    fr = P.frames(clip)
    n, cut = len(fr), P.cuts(fr)
    # A calm face before a planned fixed camera: the codec itself repeats up to five frames. Longer runs are a freeze.
    if P.repeats(fr, 6 if fixed else 1) > cfg["repeats_max"]:
        add("FAIL", "technical", "frozen or repeated frames")

    voice = S.pcm(clip)
    db = np.clip(S.level(voice), -50, -12)
    speech = np.array([db[int(k / P.FPS * 100):int((k + 1) / P.FPS * 100) + 1].max(initial=-50) for k in range(n)])
    people = F.follow(fr, cut)
    assign(people, masters, cfg["name_floor"])

    said = S.letters(voice)
    mixed = np.zeros(int(seconds * S.SR) + S.SR * 2, np.float32)
    for l in lines:
        x = S.pcm(l["file"])
        k = int(l["at"] * S.SR)
        mixed[k:k + len(x)] += x[:len(mixed) - k]
    track = S.letters(mixed)
    done, busy = [], []
    for l in lines:
        x = S.pcm(l["file"])
        m = S.best_match(x, said, l["at"], track)
        if m["likeness"] < cfg["words_min"]:
            add("FAIL" if m["likeness"] < cfg["words_fail"] else "LOOK", "speech",
                f"{l['id']}: only {m['likeness']:.0%} of the recording's sounds were recognised in the clip; the lips may form other words")
        put = S.place(x, m, end=seconds) if len(m["pairs"]) > 3 else [[0.0, len(x) / S.SR, l["at"], len(x) / S.SR]]
        a, b = put[0][2], put[-1][2] + put[-1][3]
        busy.append((a, b))
        off = []
        for t, c in m["pairs"]:
            q = next((q for q in reversed(put) if q[0] <= t), put[0])
            off.append(abs(q[2] + (t - q[0]) * q[3] / (q[1] - q[0]) - c))
        fa, fb = int(a * P.FPS), int(np.ceil(b * P.FPS))
        seen = []
        for p in people:
            seg = series(p, n)[fa:fb]
            if np.isnan(seg).mean() < .5:
                seen.append((float(np.nanstd(seg)), float(np.nanmean(seg)), p))
        rec = {"id": l["id"], "who": l["who"], "from": round(a, 2), "to": round(b, 2), "words": m["likeness"],
               "worst_ms": round(1000 * float(np.percentile(off, 95))) if off else None, "place": put}
        if off and rec["worst_ms"] > cfg["fit_ms"]:
            add("LOOK", "lips", f"{l['id']}: a word stays {rec['worst_ms']} ms off the lips after fitting")
        moving = [s for s in seen if s[0] >= cfg["mouth_moving"]]
        if not seen:
            add("LOOK", "lips", f"{l['id']}: no clear face while the line is spoken")
        elif not moving:
            sure = any(s[2].code == l["who"] and s[2].score >= .6 for s in seen)      # in profile the lips cannot be measured
            add("FAIL" if sure else "LOOK", "lips", f"{l['id']}: no moving lips measured while the line is spoken")
        else:
            act, _, sp = max(moving, key=lambda s: s[0])
            right = next((s for s in moving if s[2].code == l["who"]), None)
            if right:
                act, _, sp = right
            elif sp.code:
                add("FAIL", "lips", f"{l['id']}: {sp.code} moves the lips instead of {l['who']}")
            else:
                add("LOOK", "lips", f"{l['id']}: the speaker's face was not recognised")
            others = [s[2].code or "somebody" for s in moving if s[2] is not sp and s[0] > cfg["listener_share"] * act]
            if others:
                add("LOOK", "silent", f"{l['id']}: {', '.join(others)} also moves the lips")
            k, best, now = sync(series(sp, n), speech, max(fa - 8, sp.frames[0]), min(fb + 8, sp.frames[-1]))
            rec |= {"speaker": sp.code, "activity": round(act * 100, 1), "lag_ms": round(k * 1000 / P.FPS), "r": round(best, 2), "r_now": round(now, 2)}
            if abs(k) * 1000 / P.FPS > cfg["lag_look_ms"] and best > .45 and best - now > .25:
                add("LOOK", "lips", f"{l['id']}: lips may be {k * 1000 / P.FPS:+.0f} ms off")
            for x, y in resting(series(sp, n), speech, fa, fb, cfg["mouth_rests"]):
                add("LOOK", "lips", f"{l['id']}: the voice goes on at {x:.1f}-{y:.1f} s, but the mouth has stopped")
            if act > 0 and (h := sp.height() / P.H) < cfg["speaker_face_min"]:
                add("LOOK", "framing", f"{l['id']}: the speaker's face is small ({h:.0%} of the height)")
        done.append(rec)

    for a, b in S.leftovers(voice, busy):
        add("FREE", "speech", f"extra sound at {a:.1f}-{b:.1f} s (the edit does not use the clip's sound)")
    quiet = []
    for p in people:
        mine = [(r["from"], r["to"]) for r in done if p.code in (None, r["who"])]      # a face without a name may be anybody
        for a, b in silent_motion(series(p, n), mine, cfg["silent_moving"]):
            quiet.append({"who": p.code, "from": a, "to": b})
            add("LOOK", "silent", f"{p.code or 'somebody'} moves the lips at {a:.1f}-{b:.1f} s without a line")

    identity = {}
    for code in masters:
        s = [p.score for p in people if p.code == code]
        identity[code] = max(s) if s else None
        if not s:
            add("LOOK", "identity", f"{code}: no frame shows a face the machine recognises")
        elif max(s) < cfg["identity_min"].get(code, cfg["identity_min"]["default"]):
            add("LOOK", "identity", f"{code}: likeness only {max(s):.2f}")

    boxes: dict[int, list] = {}
    for p in people:
        for f, b in zip(p.frames, p.boxes):
            boxes.setdefault(f, []).append(b)
    cam = P.camera(fr, cut, boxes)
    for s in cam:
        sec = s["to"] - s["from"]
        net = (s["shift"] + abs(s["zoom"])) / max(sec, .1)
        s["net"] = round(net, 4)
        if sec >= 1.5 and net < cfg["camera_min"] and not fixed:
            add("LOOK", "camera", f"{s['from']}-{s['to']} s: the camera hardly travels")
        if s["travel"] / max(sec, .1) > cfg["camera_max"]:
            add("LOOK", "camera", f"{s['from']}-{s['to']} s: the camera flies")

    levels = {x["level"] for x in issues}
    rep = {"qa": 2, "clip": Path(clip).name, "verdict": "FAIL" if "FAIL" in levels else "LOOK" if "LOOK" in levels else "PASS", "seconds": round(n / P.FPS, 2),
           "cuts": [round(c / P.FPS, 3) for c in cut], "lines": done, "identity": identity, "silent": quiet, "camera": cam, "issues": issues,
           "faces": [{"who": p.code, "score": p.score, "frames": p.frames, "boxes": [[round(v) for v in b] for b in p.boxes]} for p in people]}
    if out:
        sheet(fr, cut, Path(out).with_suffix(".jpg"))
        strips(fr, people, done, speech, Path(out).with_suffix(".lips.jpg"))
    return rep


def sheet(fr: list, cut: list[int], out: Path, cols: int = 5) -> None:
    """The clip at a glance: evenly spaced frames with their time."""
    import cv2
    k = sorted({int(v) for v in np.linspace(2, len(fr) - 3, 20)})
    cells = []
    for i in k:
        x = cv2.resize(fr[i], (480, 270), interpolation=cv2.INTER_AREA)
        cv2.putText(x, f"{i / P.FPS:.1f}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, .7, (0, 255, 255), 2)
        cells.append(x)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    cv2.imwrite(str(out), np.vstack([np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def strips(fr: list, people: list, lines: list[dict], speech: np.ndarray, out: Path) -> None:
    """The mouth of the speaker in every second frame of a line, with the loudness as a bar underneath."""
    import cv2
    rows = []
    for l in lines:
        a, b = max(0, int((l["from"] - .2) * P.FPS)), min(len(fr), int((l["to"] + .25) * P.FPS))
        near = [p for p in people if len(set(p.frames) & set(range(a, b))) > .4 * (b - a)]
        p = next((q for q in near if q.code == l["who"]), max(near, key=lambda q: np.nanstd(series(q, len(fr))[a:b]), default=None))
        if p is None:
            continue
        at, row = dict(zip(p.frames, p.boxes)), []
        for i in range(a, b, 2):
            if i not in at:
                continue
            x, y, w, h = at[i]
            c = fr[i][max(0, int(y + .5 * h)):int(y + 1.1 * h), max(0, int(x)):int(x + w)]
            if not c.size:
                continue
            c = cv2.resize(c, (76, 60))
            bar = np.zeros((22, 76, 3), np.uint8)
            bar[:, :int(76 * (speech[i] + 50) / 38)] = (80, 200, 80)
            cv2.putText(bar, f"{i / P.FPS:.2f}", (2, 16), cv2.FONT_HERSHEY_SIMPLEX, .42, (255, 255, 255), 1)
            row.append(np.vstack([c, bar]))
        for j in range(0, len(row), 20):
            part = row[j:j + 20] + [np.zeros((82, 76, 3), np.uint8)] * (20 - len(row[j:j + 20]))
            rows.append(np.hstack(part))
    if rows:
        cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
