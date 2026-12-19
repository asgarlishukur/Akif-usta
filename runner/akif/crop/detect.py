"""Face detection + simple tracking for Adaptive Crop (R-210, R-214).

Detector: OpenCV YuNet (MIT, OpenCV Zoo). Tested 2026-12-19 on our stylised frames: found every human face,
incl. profiles and small faces in wide shots, with false hits on props below score 0.7 (threshold 0.8).
Haar cascades missed or misplaced half of them. MediaPipe needs libEGL (fails headless), so it is not used.
The cat has no reliable free detector: use manual boxes / keyframes for him.
Tracks are anonymous; mapping track -> character is given by the owner or by a simple left/right rule.
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from akif.crop.plan import load_config

CACHE = Path(os.environ.get("AKIF_CACHE", Path.home() / ".cache" / "akif"))


def available() -> bool:
    try:
        import cv2  # noqa: F401
        return True
    except ImportError:
        return False


def ensure_model(cfg: dict | None = None) -> Path:
    d = (cfg or load_config())["detector"]
    p = CACHE / "yunet_2023mar.onnx"
    if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == d["sha256"]:
        return p
    CACHE.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(d["url"], timeout=60).read()
    if hashlib.sha256(data).hexdigest() != d["sha256"]:
        raise RuntimeError("face model checksum mismatch: refusing to use it")
    p.write_bytes(data)
    return p


@dataclass
class Track:
    id: int
    points: list[tuple[int, tuple[float, float, float, float]]] = field(default_factory=list)

    @property
    def mean_x(self) -> float:
        return sum(b[0] + b[2] / 2 for _, b in self.points) / len(self.points)


def detect(video: Path, cfg: dict | None = None) -> tuple[tuple[int, int], int, list[tuple[int, list]]]:
    """Returns (size, duration_ms, [(t_ms, [(x, y, w, h, score), ...])]) sampled at detector.sample_fps."""
    import cv2
    cfg = cfg or load_config()
    d = cfg["detector"]
    cap = cv2.VideoCapture(str(video))
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    nframes = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    det = cv2.FaceDetectorYN.create(str(ensure_model(cfg)), "", (W, H), d["score_min"])
    every = max(1, round(fps / d["sample_fps"]))
    out, i = [], 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % every == 0:
            _, faces = det.detect(frame)
            out.append((int(i * 1000 / fps), [(float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[-1]))
                                               for f in (faces if faces is not None else [])]))
        i += 1
    cap.release()
    return (W, H), int(nframes * 1000 / fps), out


def track(samples: list[tuple[int, list]], max_jump: float = 0.6, max_gap_ms: int = 1500) -> list[Track]:
    """Greedy association by centre distance (relative to face size). Short-lived tracks (<3 hits) are dropped."""
    tracks: list[Track] = []
    nid = 0
    for t, faces in samples:
        used = set()
        for (x, y, w, h, _s) in sorted(faces, key=lambda f: -f[2] * f[3]):
            cx, cy = x + w / 2, y + h / 2
            best, bd = None, None
            for tr in tracks:
                if tr.id in used or t - tr.points[-1][0] > max_gap_ms:
                    continue
                px, py, pw, ph = tr.points[-1][1]
                dist = ((px + pw / 2 - cx) ** 2 + (py + ph / 2 - cy) ** 2) ** 0.5 / max(pw, w)
                if dist <= max_jump and (bd is None or dist < bd):
                    best, bd = tr, dist
            if best is None:
                best = Track(nid)
                nid += 1
                tracks.append(best)
            best.points.append((t, (x, y, w, h)))
            used.add(best.id)
    return [tr for tr in tracks if len(tr.points) >= 3]


def map_tracks(tracks: list[Track], left_to_right: list[str] | None = None, explicit: dict[int, str] | None = None) -> dict:
    """track -> character. explicit wins; otherwise characters are assigned by mean x order (owner confirms)."""
    if explicit:
        return {name: tr.points for tr in tracks for tid, name in explicit.items() if tr.id == tid}
    order = sorted(tracks, key=lambda tr: tr.mean_x)
    names = left_to_right or [f"T{tr.id}" for tr in order]
    return {n: tr.points for n, tr in zip(names, order)}
