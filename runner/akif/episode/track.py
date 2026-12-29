"""Do two things move together? Follows hand-given boxes through a clip (free, local): a cake on a bonnet, the front and the rear of a car.

Boxes are x,y,w,h in the 1280x720 picture at the first second. Give `ground` (a still spot next to the car) and its movement, the
camera's, is taken out.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import picture as P


def follow(fr: list[np.ndarray], box: tuple[float, float, float, float]) -> np.ndarray:
    """Centre of the box in every frame: median movement of the points inside it."""
    import cv2
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]
    x, y, w, h = box
    out = [np.array([x + w / 2, y + h / 2])]
    lk = dict(winSize=(31, 31), maxLevel=4)
    for a, b in zip(g, g[1:]):
        cx, cy = out[-1]
        m = np.zeros_like(a)
        cv2.rectangle(m, (int(cx - w / 2), int(cy - h / 2)), (int(cx + w / 2), int(cy + h / 2)), 255, -1)
        p = cv2.goodFeaturesToTrack(a, 60, .01, 4, mask=m)
        step = np.zeros(2)
        if p is not None:
            q, s, _ = cv2.calcOpticalFlowPyrLK(a, b, p, None, **lk)
            r, t, _ = cv2.calcOpticalFlowPyrLK(b, a, q, None, **lk)
            ok = (s[:, 0] == 1) & (t[:, 0] == 1) & (np.linalg.norm(r - p, axis=2)[:, 0] < 1)
            if ok.any():
                step = np.median((q - p)[ok][:, 0], axis=0)
        out.append(out[-1] + step)
    return np.array(out)


def together(clip: str | Path, start: float, end: float, boxes: dict[str, tuple], frames=P.frames) -> dict:
    """Movement of every box and, per pair, how far they drift apart as a share of the first box's width."""
    fr = frames(clip)[int(start * P.FPS):int(end * P.FPS) + 1]
    path = {k: follow(fr, b) for k, b in boxes.items()}
    base = path.pop("ground", None)
    move = {k: (p - p[0]) - (base - base[0] if base is not None else 0) for k, p in path.items()}
    names, out = list(move), {"up_px": {k: round(float(-m[-1, 1]), 1) for k, m in move.items()},
                              "fastest_px_per_s": {k: round(float(np.abs(np.diff(np.convolve(m[:, 1], np.ones(5) / 5, "valid"))).max(initial=0) * P.FPS), 1) for k, m in move.items()}}
    out["apart"] = {f"{a}-{b}": round(float(np.linalg.norm(move[a] - move[b], axis=1).max() / boxes[a][2]), 3) for i, a in enumerate(names) for b in names[i + 1:]}
    return out
