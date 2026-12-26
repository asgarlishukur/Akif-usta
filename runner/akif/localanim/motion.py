"""Turns a shot spec into per-frame face and pose values: idle life + speech accents + the director's keyframes."""
from __future__ import annotations

import numpy as np

from .face import NEUTRAL
from .scene import POSE

EMOTIONS = {   # reusable presets: offsets added to the neutral face, scaled by a 0..1 key
    "worried": dict(brow_l=.35, brow_r=.35, frown=.8, lid_l=.06, lid_r=.06, smile=-.5),
    "surprised": dict(brow_l=.9, brow_r=.9, lid_l=.14, lid_r=.14),
    "suspicious": dict(brow_l=.7, brow_r=-.35, lid_l=-.12, lid_r=-.24, squint=.7, frown=.3),
    "sheepish": dict(brow_l=.5, brow_r=.5, smile=.9, squint=.3),
    "angry": dict(brow_l=-.6, brow_r=-.6, frown=1., squint=.6, smile=-.4),
    "pleased": dict(smile=1., squint=.6, brow_l=.2, brow_r=.2),
}


def ease(keys: list, t: np.ndarray) -> np.ndarray:
    """[[time, value], ...] with smooth in/out between keys."""
    k = np.array(sorted(keys), float)
    if len(k) == 1:
        return np.full_like(t, k[0, 1])
    i = np.clip(np.searchsorted(k[:, 0], t, "right") - 1, 0, len(k) - 2)
    x = np.clip((t - k[i, 0]) / np.maximum(1e-6, k[i + 1, 0] - k[i, 0]), 0, 1)
    return k[i, 1] + (k[i + 1, 1] - k[i, 1]) * (x * x * (3 - 2 * x))


def drift(rng: np.random.Generator, t: np.ndarray, base: float) -> np.ndarray:
    return sum(a * np.sin(2 * np.pi * base * f * t + rng.uniform(0, 6.283)) for a, f in ((.55, 1), (.3, 2.3), (.15, 4.1)))


def lowpass(x: np.ndarray, sigma: float) -> np.ndarray:
    r = int(sigma * 3) + 1
    k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    return np.convolve(np.pad(x, r, mode="edge"), k / k.sum(), "valid")


def blinks(rng: np.random.Generator, n: int, fps: int, fixed: list[float], auto: bool) -> np.ndarray:
    lid = np.ones(n)
    times = list(fixed)
    t = rng.uniform(1.2, 2.6)
    while auto and t < n / fps - .3:
        if all(abs(t - f) > .8 for f in fixed):
            times.append(t)
        t += rng.uniform(1.9, 4.2)
    for s in times:
        i = int(round(s * fps))
        for j, v in enumerate((.55, .05, .12, .50, .82, .96)):
            if 0 <= i + j < n:
                lid[i + j] = min(lid[i + j], v)
    return lid


def build(shot: dict, n: int, fps: int, env: np.ndarray, mouth: dict | None, seed: int) -> list[tuple[dict, dict]]:
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fps
    f = {k: np.full(n, float(v)) for k, v in NEUTRAL.items()}
    p = {k: np.full(n, float(v)) for k, v in POSE.items()}
    life = float(shot.get("life", 1.))
    p["roll"] += drift(rng, t, .16) * 1.0 * life
    p["yaw"] += drift(rng, t, .13) * 2.0 * life
    p["pitch"] += drift(rng, t, .19) * 1.2 * life
    p["sway"] += drift(rng, t, .11) * .010 * life
    p["breath"] += (np.sin(2 * np.pi * .27 * t + rng.uniform(0, 6)) * .5 + .5) * .012 * life
    f["gaze_x"] += np.round(drift(rng, t, .45) * 1.4) * .12 * life     # tiny darts, not a glide
    if mouth is None:
        f["mouth"][:] = 0
    else:
        for k in ("open", "wide", "teeth", "tongue"):
            f[k] = mouth[k].copy()
        fast, slow = lowpass(env, 1.6), lowpass(env, 9)
        beat = np.clip(fast - slow, -.3, .6) * float(shot.get("accent", 1.))
        p["pitch"] += lowpass(beat, 1.2) * 11                 # nod on stressed syllables
        p["head_y"] += lowpass(beat, 1.2) * .035
        p["roll"] += lowpass(beat * np.sign(drift(rng, t, .5)), 2.5) * 5
        p["breath"] += slow * .012
        for s in ("l", "r"):
            f["brow_" + s] += np.clip(lowpass(beat, 2.) * 1.7, -.1, .8)
    for name, keys in (shot.get("emotions") or {}).items():
        w = ease(keys, t)
        for k, v in EMOTIONS[name].items():
            f[k] += w * v
    for k, keys in (shot.get("keys") or {}).items():
        if k in ("mouth", "zoom", "focus_x", "focus_y"):
            (f if k in f else p)[k] = ease(keys, t)
        elif k in f:
            f[k] += ease(keys, t)
        elif k in p:
            p[k] += ease(keys, t)
        else:
            raise ValueError(f"unknown channel {k}")
    lid = blinks(rng, n, fps, shot.get("blinks") or [], bool(shot.get("auto_blink", True)))
    for s in ("l", "r"):
        f["lid_" + s] = np.minimum(f["lid_" + s], 1.2) * lid
    p["roll_lag"] = np.concatenate([np.full(2, p["roll"][0]), p["roll"][:-2]]) if n > 2 else p["roll"]
    for k, lim in dict(yaw=13, pitch=11, roll=12).items():     # beyond this the still has no pixels to show
        p[k] = lim * np.tanh(p[k] / lim)
    for k, lim in dict(gaze_x=1, gaze_y=1, brow_l=1.1, brow_r=1.1).items():
        f[k] = np.clip(f[k], -lim, lim)
    f["open"] = np.clip(f["open"], 0, .13)
    return [({k: float(v[i]) for k, v in f.items()}, {k: float(v[i]) for k, v in p.items()}) for i in range(n)]
