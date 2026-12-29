"""Faces and lips of a clip, frame by frame (free, local, CPU): who is where, how far the mouth is open, whose face it is.

Models are fetched on demand, checked by sha256 and never committed: YuNet (MIT), SFace (Apache-2.0), MediaPipe face mesh (Apache-2.0).
"""
from __future__ import annotations

import hashlib
import urllib.request
import zipfile
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from akif.crop.detect import CACHE, ensure_model

MODELS = {
    "sface.onnx": ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
                   "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
    "fl.task": ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
                "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
}
UP, LOW, LEFT, RIGHT = (13, 81, 311), (14, 178, 402), 78, 308       # inner lips
BROW, CHIN = 9, 152


def model(name: str) -> Path:
    url, sha = MODELS[name]
    p = CACHE / name
    if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != sha:
        CACHE.mkdir(parents=True, exist_ok=True)
        data = urllib.request.urlopen(url, timeout=120).read()
        if hashlib.sha256(data).hexdigest() != sha:
            raise RuntimeError(f"{name}: checksum mismatch, refusing to use it")
        p.write_bytes(data)
    return p


@lru_cache(1)
def _mesh():
    from ai_edge_litert.interpreter import Interpreter
    i = Interpreter(model_content=zipfile.ZipFile(model("fl.task")).read("face_landmarks_detector.tflite"), num_threads=2)
    i.allocate_tensors()
    out = i.get_output_details()
    return i, i.get_input_details()[0]["index"], out[0]["index"], out[1]["index"]


@lru_cache(1)
def _sface():
    import cv2
    return cv2.FaceRecognizerSF.create(str(model("sface.onnx")), "")


def mesh(img, face) -> tuple[np.ndarray, float]:
    """478 points in picture pixels and the model's own confidence. `face` is a YuNet row (box, five points, score)."""
    import cv2
    x, y, w, h = face[:4]
    re, le = np.array(face[4:6]), np.array(face[6:8])
    a = np.degrees(np.arctan2(le[1] - re[1], le[0] - re[0]))
    s = 256 / (max(w, h) * 1.5)
    M = cv2.getRotationMatrix2D((float(x + w / 2), float(y + h / 2)), float(a), float(s))
    M[:, 2] += 128 - np.array([x + w / 2, y + h / 2])
    crop = cv2.warpAffine(img, M, (256, 256), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    i, inp, pts, conf = _mesh()
    i.set_tensor(inp, (cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)[None] / 255).astype(np.float32))
    i.invoke()
    p = i.get_tensor(pts).reshape(-1, 3)[:, :2]
    inv = cv2.invertAffineTransform(M)
    return p @ inv[:, :2].T + inv[:, 2], float(i.get_tensor(conf).ravel()[0])


def mouth_open(p: np.ndarray) -> float:
    """Gap between the inner lips as a share of the face height (brow to chin)."""
    gap = np.mean([np.linalg.norm(p[a] - p[b]) for a, b in zip(UP, LOW)])
    return float(gap / np.linalg.norm(p[BROW] - p[CHIN]))


def embed(img, face) -> np.ndarray:
    r = _sface()
    v = r.feature(r.alignCrop(img, np.asarray(face, np.float32))).ravel().copy()
    return v / np.linalg.norm(v)


@dataclass
class Person:
    """One face followed through one shot."""
    frames: list[int] = field(default_factory=list)
    boxes: list[tuple] = field(default_factory=list)
    mouth: list[float] = field(default_factory=list)
    vecs: list[np.ndarray] = field(default_factory=list)
    code: str | None = None
    score: float = 0.0

    def height(self) -> float:
        return float(np.median([b[3] for b in self.boxes]))


def follow(frames: list, cuts: list[int], every: int = 1, score_min: float = 0.6, embed_every: int = 6) -> list[Person]:
    """Detects and follows every face; a cut always starts new people."""
    import cv2
    h, w = frames[0].shape[:2]
    det = cv2.FaceDetectorYN.create(str(ensure_model()), "", (w, h), score_min)
    people, live = [], []
    for n in range(0, len(frames), every):
        if any(n - every < c <= n for c in cuts):
            live = []
        _, faces = det.detect(frames[n])
        taken = set()
        for f in sorted(faces if faces is not None else [], key=lambda f: -f[3]):
            if f[3] < h * 0.06:
                continue
            c = np.array([f[0] + f[2] / 2, f[1] + f[3] / 2])
            best = min((p for p in live if id(p) not in taken and n - p.frames[-1] <= 12),
                       key=lambda p: np.linalg.norm(c - _centre(p.boxes[-1])), default=None)
            if best is None or np.linalg.norm(c - _centre(best.boxes[-1])) > 0.7 * f[3]:
                best = Person()
                people.append(best)
                live.append(best)
            pts, conf = mesh(frames[n], f)
            taken.add(id(best))
            best.frames.append(n)
            best.boxes.append(tuple(float(v) for v in f[:4]))
            best.mouth.append(mouth_open(pts) if conf > 0.5 else float("nan"))
            if (len(best.frames) - 1) % embed_every == 0:
                best.vecs.append(embed(frames[n], f))
    return [p for p in people if len(p.frames) * every >= 8]


def _centre(b) -> np.ndarray:
    return np.array([b[0] + b[2] / 2, b[1] + b[3] / 2])


def biggest(img) -> np.ndarray:
    """The largest face of a reference picture (enlarged when small, so that the detector sees it)."""
    import cv2
    k = 900 / max(img.shape[:2])
    img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    det = cv2.FaceDetectorYN.create(str(ensure_model()), "", (img.shape[1], img.shape[0]), 0.6)
    _, f = det.detect(img)
    if f is None:
        raise ValueError("no face in the reference picture")
    return embed(img, max(f, key=lambda r: r[2] * r[3]))


def name(people: list[Person], masters: dict[str, list[np.ndarray]]) -> None:
    """Best matching character per person, by the mean likeness of its pictures."""
    for p in people:
        s = {c: float(np.mean([max(float(v @ m) for m in ms) for v in p.vecs])) for c, ms in masters.items()}
        p.code = max(s, key=s.get)
        p.score = s[p.code]
