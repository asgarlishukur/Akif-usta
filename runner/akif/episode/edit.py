"""The finished episode from checked clips: cut, rewind, dialogue on the lips, sounds, room tone, 16:9 and full-frame 9:16, outro.

The clips' own sound is never used: the approved recordings are laid where the lips are. Free, only FFmpeg and NumPy.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import picture as P, sound as S
from .plan import Plan, PlanError

SR = 48000
FPS = P.FPS
PICTURE = 1          # raise it when the way a picture is made changes
WIDE, TALL = (1920, 1080), (1080, 1920)


def timeline(plan: Plan, reports: dict[str, dict]) -> dict:
    """Frames of every shot and seconds of every line. Dialogue may run over a cut (J and L cuts) but never over another line."""
    t, shots, says = 0, [], []
    for s in plan.d["edit"]:
        if "rewind" in s:
            n = round(s["rewind"] * FPS)
            shots.append({"id": s.get("id", "rewind"), "at": t, "n": n, "rewind": True, **({"whoosh": True} if s.get("whoosh") else {})})
            t += n
            continue
        a, b = round(s["in"] * FPS), round(s["out"] * FPS)
        if b > round(reports[s["clip"]]["seconds"] * FPS):
            raise PlanError(f"edit {s['id']}: the clip ends before {s['out']} s")
        shots.append({"id": s["id"], "clip": s["clip"], "from": a, "n": b - a, "at": t, "x": s.get("x"), "light": s.get("light")})
        for l in reports[s["clip"]]["lines"]:
            if l["id"] in s.get("say", []):
                p = s.get("place", {}).get(l["id"], l["place"])
                says.append({"id": l["id"], "who": l["who"], "place": p, "at": round(p[0][2] - a / FPS + t / FPS, 4), "n": round(p[-1][2] + p[-1][3] - p[0][2], 3)})
        t += b - a
    said = {(x["id"]) for x in says}
    missing = [l for s in plan.d["edit"] for l in s.get("say", []) if l not in said]
    if missing:
        raise PlanError(f"lines without a place: {missing}")
    used = {s["clip"] for s in shots if "clip" in s}          # a cut moved past the start of a line must not lose the line in silence
    lost = [l for c in sorted(used) for l in plan.d.get("clips", {}).get(c, {}).get("lines", {}) if l not in said and l not in plan.d.get("unsaid", [])]
    if lost:
        raise PlanError(f"approved lines nobody says in the edit: {lost}. Add them to `say`, or to `unsaid` when the owner took them out")
    says.sort(key=lambda x: x["at"])
    for p, q in zip(says, says[1:]):
        if q["at"] < p["at"] + p["n"] - 0.12:
            raise PlanError(f"{p['id']} and {q['id']} talk over each other")
    if says and max(x["at"] + x["n"] for x in says) > t / FPS + .02:
        raise PlanError("the last line runs over the end of the story")
    return {"frames": t, "seconds": t / FPS, "shots": shots, "says": says}


# ---------- sound ----------

def relay(sr: int = SR, down: bool = False) -> np.ndarray:
    """One click of an indicator relay, synthesised."""
    t = np.arange(int(.03 * sr)) / sr
    r = np.random.default_rng(int(down))
    return ((np.sin(2 * np.pi * (1400 if down else 1900) * t) * .6 + r.normal(0, .4, len(t))) * np.exp(-t * 220) * .12).astype(np.float32)


def rewind_sound(before: np.ndarray, sr: int = SR, speed: int = 3, seconds: float = 1.0) -> np.ndarray:
    n = int(seconds * sr)
    t = np.arange(n) / sr
    z = before[::-1][::speed][:n]
    z = np.pad(z, (0, n - len(z)))
    hiss = np.convolve(np.random.default_rng(3).normal(0, 1, n), np.ones(6) / 6, "same")
    wob = np.sin(2 * np.pi * (500 * t + 450 * t * t)) * (.5 + .5 * np.sin(2 * np.pi * 22 * t))
    return (z * .35 + (.05 * hiss + .035 * wob) * np.minimum(1, np.minimum(t / .05, (seconds - t) / .08))).astype(np.float32)


def whoosh_sound(sr: int = SR, seconds: float = 1.0) -> np.ndarray:
    """A clear "fshhh": air that rises, rushes past and falls away."""
    n = int(seconds * sr)
    t = np.arange(n) / n
    x = np.fft.rfft(np.random.default_rng(5).normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1 / sr)
    out = np.zeros(n)
    for c in range(8):                              # bands that take over from each other: the pitch of the air goes up, then down
        hz = 350 * 2 ** (c * .6)
        band = np.fft.irfft(x * np.exp(-.5 * (np.log2(np.maximum(f, 1) / hz) / .45) ** 2), n)
        k = 7 * np.sin(np.pi * t) ** 1.3
        out += band / np.sqrt((band ** 2).mean()) * np.exp(-.5 * ((k - c) / .9) ** 2)
    out *= np.minimum(1, np.minimum(t / .12, (1 - t) / .18)) * (.45 + .55 * np.sin(np.pi * t))
    return (out / np.abs(out).max() * .6).astype(np.float32)


def room(n: int, db: float, sr: int = SR) -> np.ndarray:
    b = np.cumsum(np.random.default_rng(1).normal(0, 1, n + 9600))
    b -= np.convolve(b, np.ones(2400) / 2400, "same")
    b = b[4800:4800 + n]
    return (b / np.sqrt((b * b).mean()) * 10 ** (db / 20)).astype(np.float32)


def mix(plan: Plan, tl: dict) -> np.ndarray:
    n = round(tl["seconds"] * SR)
    out, cache = np.zeros(n + SR, np.float32), {}
    for s in tl["says"]:
        if s["id"] not in cache:
            cache[s["id"]] = S.lay(S.pcm(plan.file(plan.d["lines"][s["id"]]["file"]), SR), s["place"], SR)[0]
        y = cache[s["id"]].copy()
        a = int(s["at"] * SR)
        if a < 0:
            y, a = y[-a:], 0
        m = min(len(y), len(out) - a)
        out[a:a + m] += y[:m]
    out = out[:n]
    v = out[np.abs(out) > .02]
    if len(v):
        out *= .1 / np.sqrt((v ** 2).mean())
    at = {s["id"]: s["at"] / FPS for s in tl["shots"]}
    for fx in plan.d.get("sounds", []):
        t0 = at[fx["shot"]] + fx["at"]
        if fx["kind"] == "relay":
            for k in range(fx["times"]):
                g = 10 ** (fx.get("db", 0) / 20) * (1 if k < fx.get("loud", 1) else .45)
                for down, dt in ((False, 0), (True, .36)):
                    c, a = relay(down=down) * 1.6 * g, int((t0 + k * .72 + dt) * SR)
                    if a + len(c) < n:
                        out[a:a + len(c)] += c
        elif fx["kind"] == "file":
            y = S.pcm(plan.file(fx["file"]), SR)[int(fx.get("from", 0) * SR):]
            y = y[:int(fx["seconds"] * SR)] if "seconds" in fx else y
            k = min(int(fx.get("fade", .05) * SR), len(y) // 2)
            y = y * 10 ** (fx.get("db", 0) / 20)
            y[:k] *= np.linspace(0, 1, k)
            y[-k:] *= np.linspace(1, 0, k)
            a = int(t0 * SR)
            m = min(len(y), n - a)
            out[a:a + m] += y[:m]
        else:
            raise PlanError(f"unknown sound {fx['kind']}")
    for s in tl["shots"]:
        if s.get("rewind"):
            a = round(s["at"] / FPS * SR)
            r = rewind_sound(out[:a], seconds=s["n"] / FPS)
            if s.get("whoosh"):
                r = r + whoosh_sound(seconds=s["n"] / FPS)[:len(r)]
            out[a:a + len(r)] += r
    return out + room(n, plan.cfg["edit"]["room_tone_db"])


def loud(x: np.ndarray, path: Path, lufs: float) -> None:
    raw = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-"]
    err = subprocess.run([a for a in raw if a != "-nostdin"] + ["-af", "ebur128", "-f", "null", "-"], input=x.tobytes(), capture_output=True).stderr.decode()
    g = lufs - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1])
    for _ in range(2):          # the limiter takes a little back: measure once more and correct
        p = subprocess.run([a for a in raw if a != "-nostdin"] + ["-af", f"volume={g:.2f}dB,alimiter=limit=0.8:level=false:attack=3:release=60,ebur128", "-ac", "2",
                           "-c:a", "pcm_s16le", str(path)], input=x.tobytes(), capture_output=True, check=True).stderr.decode()
        g += lufs - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", p)[-1])


# ---------- 9:16 ----------

def window(shot: dict, rep: dict, half: float = 202.5) -> np.ndarray:
    """Centre x of the full-frame vertical crop for every frame of a shot: on the speaker, still unless he moves, gliding when the talk
    changes sides inside one take. `x` in the plan wins: one centre, or [second in the clip, centre] points for the time they cover."""
    a, n = shot["from"], shot["n"]
    if isinstance(shot.get("x"), (int, float)):
        return np.full(n, float(shot["x"]))
    cx = {}
    for i, f in enumerate(rep["faces"]):
        for fr, b in zip(f["frames"], f["boxes"]):
            cx.setdefault(fr, []).append((f["who"], b[0] + b[2] / 2, b[3], i))
    edges = [a, *[round(c * FPS) for c in rep["cuts"] if a < round(c * FPS) < a + n], a + n]
    target = np.full(n, np.nan)
    for lo, hi in zip(edges, edges[1:]):
        near = [l for l in rep["lines"] if l["from"] * FPS < hi and l["to"] * FPS > lo]
        for fr in range(lo, hi):
            faces = cx.get(fr, [])
            if not faces:
                continue
            l = min(near, key=lambda l: max(l["from"] * FPS - fr, fr - l["to"] * FPS, 0), default=None)
            hit = [f for f in faces if l and f[0] == l["who"]]
            target[fr - a] = (hit or [max(faces, key=lambda f: f[2])])[0][1]
        seg = target[lo - a:hi - a]
        ok = ~np.isnan(seg)
        seg[:] = np.interp(np.arange(len(seg)), np.where(ok)[0], seg[ok]) if ok.any() else P.W / 2
        if np.ptp(np.percentile(seg, [3, 97])) < 70:           # small sway: the window stands still
            seg[:] = np.median(seg)
    if shot.get("x"):                                          # points by hand: automatic again outside their time
        pts, t = np.array(shot["x"], float), (a + np.arange(n)) / FPS
        on = (t >= pts[0, 0] - .5 / FPS) & (t <= pts[-1, 0] + .5 / FPS)
        target[on] = np.interp(t[on], pts[:, 0], pts[:, 1])
    return np.clip(_smooth(target, edges, a), half, P.W - half)


def _smooth(c: np.ndarray, edges: list[int], a: int, sigma: float = 7) -> np.ndarray:
    k = np.exp(-.5 * (np.arange(-21, 22) / sigma) ** 2)
    k /= k.sum()
    out = c.copy()
    for lo, hi in zip(edges, edges[1:]):
        s = c[lo - a:hi - a]
        if len(s):
            out[lo - a:hi - a] = np.convolve(np.pad(s, 21, mode="edge"), k, "valid")
    return out


# ---------- picture ----------

def _writer(path: Path, size: tuple) -> subprocess.Popen:
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-",
                             "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(path)], stdin=subprocess.PIPE)


def _tape(img: np.ndarray, k: int) -> np.ndarray:
    """Old video tape look for the rewind."""
    import cv2
    s = max(3, img.shape[1] // 270)
    x = np.dstack([np.roll(img[..., 0], -s, 1), img[..., 1], np.roll(img[..., 2], s, 1)]).astype(np.float32)
    g = x.mean(2, keepdims=True)
    x = (g + (x - g) * .55 - 128) * 1.1 + 128
    r = np.random.default_rng(k)
    noise = cv2.resize(r.normal(0, 14, (img.shape[0] // 2, img.shape[1] // 2)).astype(np.float32), (img.shape[1], img.shape[0]))
    x += noise[..., None]
    y = int((k * 97) % img.shape[0])
    x[y:y + img.shape[0] // 40] += 60
    return np.clip(x, 0, 255).astype(np.uint8)


def flare(img: np.ndarray, i: int, n: int, light: dict | None) -> np.ndarray:
    """A lamp's colour fills the picture at the start (`in` seconds) or the end (`out` seconds) of a shot: a cut hidden in the light."""
    if not light:
        return img
    a = max(1 - i / (light["in"] * FPS) if light.get("in") else 0, 1 - (n - 1 - i) / (light["out"] * FPS) if light.get("out") else 0)
    if a <= 0:
        return img
    a = a * a * (3 - 2 * a)
    glow = np.array(light.get("rgb", [255, 150, 40])[::-1], np.float32)
    x = img.astype(np.float32)
    x += (glow - x) * a * .55 + glow * a * .75            # light adds to the picture before it covers it
    return np.clip(x * (1 - a ** 4) + glow * a ** 4, 0, 255).astype(np.uint8)


def picture_key(plan: Plan, tl: dict, reports: dict, kind: str) -> str:
    """What the finished picture depends on. The same key means only the sound has changed."""
    clips = sorted({s["clip"] for s in tl["shots"] if "clip" in s})
    h = hashlib.sha256(json.dumps([PICTURE, kind, tl["shots"], [reports[c]["faces"] for c in clips] if kind == "9x16" else None], sort_keys=True).encode())
    for c in clips:
        h.update(plan.raw(c).read_bytes())
    return h.hexdigest()


def pictures(plan: Plan, tl: dict, reports: dict, out: Path, keep: Path, kinds: tuple) -> tuple[dict[str, Path], dict[str, str]]:
    """The rendered picture of every format; an unchanged picture is taken from the last finished story."""
    keys, memo = {k: picture_key(plan, tl, reports, k) for k in kinds}, keep / "picture.json"
    was, pics = json.loads(memo.read_text()) if memo.exists() else {}, {}
    for k in kinds:
        old = keep / f"{plan.d['id']}-{k}-story.mp4"
        if was.get(k) == keys[k] and old.exists():
            pics[k] = Path(shutil.copyfile(old, out / f"picture-{k}.mp4"))
    if todo := [k for k in kinds if k not in pics]:
        with ThreadPoolExecutor(2) as pool:
            pics |= {k: f for r in pool.map(lambda k: render(plan, tl, reports, out, (k,)), todo) for k, f in r.items()}
    return pics, keys


def render(plan: Plan, tl: dict, reports: dict, out: Path, kinds: tuple = ("16x9", "9x16")) -> dict[str, Path]:
    import cv2
    files = {k: out / f"picture-{k}.mp4" for k in kinds}
    w = {k: _writer(files[k], WIDE if k == "16x9" else TALL) for k in kinds}
    back = {k: [] for k in w}            # small copies of what the viewer has just seen, for the rewind
    has_rewind = any(s.get("rewind") for s in tl["shots"])

    def put(k: str, img: np.ndarray, keep: bool):
        if keep:
            back[k].append(cv2.resize(img, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
        w[k].stdin.write(img.tobytes())

    for s in tl["shots"]:
        if s.get("rewind"):
            for k in w:
                seq = back[k][::-1]
                for i in range(s["n"]):
                    img = cv2.resize(seq[min(int(i * len(seq) / s["n"]), len(seq) - 1)], WIDE if k == "16x9" else TALL, interpolation=cv2.INTER_CUBIC)
                    if s.get("whoosh"):           # the picture rushes past: blur along the way, strongest in the middle
                        b = 1 + int(img.shape[1] * .09 * np.sin(np.pi * (i + .5) / s["n"]))
                        img = cv2.blur(img, (b, 1))
                    put(k, _tape(img, i), False)
                back[k] = []
            has_rewind = False
            continue
        fr = P.frames(plan.raw(s["clip"]))[s["from"]:s["from"] + s["n"]]
        cx = window(s, reports[s["clip"]])
        for i, (img, x) in enumerate(zip(fr, cx)):
            img = flare(img, i, s["n"], s.get("light"))
            if "16x9" in w:
                put("16x9", cv2.resize(img, WIDE, interpolation=cv2.INTER_LANCZOS4), has_rewind)
            if "9x16" not in w:
                continue
            z = 1920 / P.H
            M = np.array([[z, 0, 540 - x * z], [0, z, 0]], np.float32)
            t = cv2.warpAffine(img, M, TALL, flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
            soft = cv2.GaussianBlur(t, (0, 0), 1.6)
            put("9x16", cv2.addWeighted(t, 1.35, soft, -.35, 0), has_rewind)
    for k, p in w.items():
        p.stdin.close()
        if p.wait():
            raise RuntimeError(f"encoder {k} failed")
    return files


def finish(plan: Plan, out: Path) -> dict:
    """Everything after the clips. Returns the finished files and the final checks; raises instead of delivering a broken episode."""
    from ..assembly.qc import validate_export
    from ..outro import append, load
    out.mkdir(parents=True, exist_ok=True)
    keep, tmp = out, tempfile.TemporaryDirectory()        # the project folder is a slow network drive: work on the local disk
    out = Path(tmp.name)
    reports = {s["clip"]: json.loads(plan.report(s["clip"]).read_text()) for s in plan.d["edit"] if "clip" in s}
    tl = timeline(plan, reports)
    if want := plan.d.get("story_seconds"):
        if abs(tl["seconds"] - want) > 1 / FPS:
            raise PlanError(f"the cut is {tl['seconds']:.2f} s, the plan says {want}")
    kinds = tuple(plan.d.get("formats") or plan.cfg["edit"]["formats"])
    if "16x9" not in kinds or set(kinds) - {"16x9", "9x16"}:
        raise PlanError(f"formats: 16x9 is the master, 9x16 is optional, not {list(kinds)}")
    loud(mix(plan, tl), out / "sound.wav", plan.cfg["edit"]["lufs"])
    pics, keys = pictures(plan, tl, reports, out, keep, kinds)
    name, res = plan.d["id"], {"files": {}, "checks": {}, "timeline": tl}
    outro = load(plan.series / "outro.yaml")

    def one(k: str) -> None:
        pic = pics[k]
        story, final, phone = out / f"{name}-{k}-story.mp4", out / f"{name}-{k}.mp4", out / f"{name}-{k}-telefon.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(pic), "-i", str(out / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "256k", str(story)], check=True)
        append(outro, plan.file(plan.d["outro_masters"]), story, final)
        w, h = (1280, 720) if k == "16x9" else (720, 1280)
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(final), "-vf", f"scale={w}:{h}:flags=lanczos", "-c:v", "libx264", "-profile:v", "main",
                        "-preset", "medium", "-crf", "24", "-maxrate", "1400k", "-bufsize", "2800k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                        "-movflags", "+faststart", str(phone)], check=True)
        size = WIDE if k == "16x9" else TALL
        total = tl["seconds"] + sum(s["end"] - s["start"] for s in outro["segments"])
        c = validate_export(final, {"width": size[0], "height": size[1], "fps": FPS, "duration_ms": round(total * 1000), "lufs": plan.cfg["edit"]["lufs"],
                                    "lufs_tol": 1.5, "max_black_ms": 900})
        res["files"][k], res["files"][k + "-phone"], res["checks"][k] = str(final), str(phone), c
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, pics))
    res["dialogue"] = heard(plan, tl, Path(res["files"]["16x9"]))
    res["ok"] = all(c["ok"] for c in res["checks"].values()) and all(abs(d["off_ms"]) <= plan.cfg["edit"]["tolerance_ms"] and d["match"] > .8 for d in res["dialogue"])
    for f in res["files"].values():
        shutil.copyfile(f, keep / Path(f).name)
    for k in pics:
        shutil.copyfile(out / f"{name}-{k}-story.mp4", keep / f"{name}-{k}-story.mp4")
    (keep / "picture.json").write_text(json.dumps(keys))
    res["files"] = {k: str(keep / Path(f).name) for k, f in res["files"].items()}
    tmp.cleanup()
    (keep / "final.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    return res


def heard(plan: Plan, tl: dict, final: Path) -> list[dict]:
    """Listens to the finished file: every approved line must be there, at the lips."""
    # re-timed speech has to be compared at the rate it was made: the time stretcher answers differently at another rate
    low = lambda y: y[:len(y) // 3 * 3].reshape(-1, 3).mean(1)
    x, out = low(S.pcm(final, SR)), []
    for s in tl["says"]:
        y = low(S.lay(S.pcm(plan.file(plan.d["lines"][s["id"]]["file"]), SR), s["place"], SR)[0])
        a = max(0, int((s["at"] - .3) * S.SR))
        seg = x[a:a + len(y) + int(.6 * S.SR)]
        c = np.correlate(seg, y, "valid")
        e = np.sqrt(np.convolve(seg ** 2, np.ones(len(y)), "valid") * (y ** 2).sum()) + 1e-9
        k = int((c / e).argmax())
        out.append({"id": s["id"], "off_ms": round(((a + k) / S.SR - s["at"]) * 1000), "match": round(float((c / e)[k]), 2)})
    return out
