"""Picture measurements: frames, cuts, camera movement."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

W, H, FPS = 1280, 720, 24


def info(path: str | Path) -> dict:
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                                   "-of", "json", str(path)], capture_output=True, check=True).stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a, b = v["r_frame_rate"].split("/")
    return {"w": v["width"], "h": v["height"], "fps": int(a) / int(b), "duration": float(d["format"]["duration"]),
            "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def frames(path: str | Path, w: int = W, h: int = H) -> list[np.ndarray]:
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-an", "-vf", f"scale={w}:{h}:flags=area", "-pix_fmt", "bgr24",
                        "-f", "rawvideo", "-"], capture_output=True, check=True)
    n = w * h * 3
    return [np.frombuffer(p.stdout, np.uint8, n, i * n).reshape(h, w, 3) for i in range(len(p.stdout) // n)]


def cuts(fr: list[np.ndarray]) -> list[int]:
    """First frame of every new shot inside the clip."""
    import cv2
    g = [cv2.resize(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32) for x in fr]
    d = np.array([np.abs(a - b).mean() for a, b in zip(g, g[1:])])
    return [i + 1 for i in range(len(d)) if d[i] > 12 and d[i] > 4 * np.median(d[max(0, i - 8):i + 9])]


def camera(fr: list[np.ndarray], cut: list[int], boxes: dict[int, list] | None = None, step: int = 2) -> list[dict]:
    """Per shot: how far the background travels (share of the picture width), how much it grows, and depth parallax.

    `boxes` are face boxes per frame: the people themselves are masked out, so their movement is not taken for the camera's."""
    import cv2
    small = [cv2.cvtColor(cv2.resize(x, (640, 360), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in fr]
    out = []
    for a, b in zip([0, *cut], [*cut, len(fr)]):
        path, zoom, par, jerk = np.zeros(2), 0.0, 0.0, []
        travel = 0.0
        for i in range(a, b - step, step):
            m = np.full((360, 640), 255, np.uint8)
            for x, y, w, h in (boxes or {}).get(i, []):
                cv2.rectangle(m, (int((x - w) / 2), int((y - h * .5) / 2)), (int((x + 2 * w) / 2), 360), 0, -1)
            p = cv2.goodFeaturesToTrack(small[i], 400, .005, 7, mask=m)
            if p is None or len(p) < 12:
                continue
            q, s, _ = cv2.calcOpticalFlowPyrLK(small[i], small[i + step], p, None, winSize=(25, 25), maxLevel=4)
            s = s[:, 0] == 1
            M, inl = cv2.estimateAffinePartial2D(p[s], q[s], ransacReprojThreshold=1.5) if s.sum() > 8 else (None, None)
            if M is None:
                continue
            c = M[:, :2] @ np.array([320, 180]) + M[:, 2] - np.array([320, 180])
            path += c
            travel += float(np.hypot(*c))
            zoom += float(np.log(np.hypot(M[0, 0], M[1, 0])))
            flow = (q[s] - p[s])[:, 0]
            par += float(np.subtract(*np.percentile(np.linalg.norm(flow - np.median(flow, 0), axis=1), [80, 20])))
            jerk.append(np.hypot(*c))
        sec = (b - a) / FPS
        out.append({"from": round(a / FPS, 2), "to": round(b / FPS, 2), "shift": round(float(np.hypot(*path)) / 640, 3),
                    "travel": round(travel / 640, 3), "zoom": round(zoom, 3), "parallax": round(par / 640, 3),
                    "speed": round((travel / 640 + abs(zoom)) / max(sec, .1), 3)})
    return out


def repeats(fr: list[np.ndarray], run: int = 1) -> int:
    """Frames equal to the one before: judder or a frozen picture. Only runs of at least `run` equal frames count."""
    total = length = 0
    for a, b in zip(fr, fr[1:]):
        length = length + 1 if np.abs(a[::4, ::4].astype(np.int16) - b[::4, ::4]).mean() < 0.12 else 0
        total += run if length == run else length > run
    return total
