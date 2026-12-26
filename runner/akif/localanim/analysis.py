"""Automatic analysis of one approved still: face landmarks, person matte, held-prop mask.

No manual rigging: the only input is the picture. Results are cached by content hash, the source file is read-only.
Models (all Apache-2.0, run on CPU): MediaPipe Face Landmarker, MediaPipe Selfie Multiclass Segmenter,
Depth Anything V2 Small.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

VERSION = 7
HAIR, BODY_SKIN, FACE_SKIN, CLOTHES, OTHER = 1, 2, 3, 4, 5


@dataclass
class Analysis:
    image: np.ndarray          # BGR uint8
    pts: np.ndarray            # (478, 2) landmark pixels
    alpha: np.ndarray          # person matte, float32 0..1
    prop: np.ndarray           # held object + hands + forearms, float32 0..1 (zeros when there is none)


def guided(guide: np.ndarray, mask: np.ndarray, r: int, eps: float) -> np.ndarray:
    """Grey guided filter: snaps a coarse mask to image edges (hair, fingers)."""
    g = cv2.cvtColor(guide, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    box = lambda x: cv2.blur(x, (2 * r + 1, 2 * r + 1))  # noqa: E731
    mg, mm = box(g), box(mask)
    a = (box(g * mask) - mg * mm) / (box(g * g) - mg * mg + eps)
    return np.clip(box(a) * g + box(mm - a * mg), 0, 1)


def depth_map(img: np.ndarray, model: Path) -> np.ndarray:
    """Relative depth (bigger = nearer), Depth Anything V2 Small."""
    import onnxruntime as ort
    s = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    x = cv2.resize(img, (518, 518), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255
    x = (x - np.float32([.485, .456, .406])) / np.float32([.229, .224, .225])
    d = np.squeeze(s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0])
    return cv2.resize(d, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)


def near_mask(img: np.ndarray, depth: np.ndarray, person: np.ndarray, skin: np.ndarray, chin_y: float) -> np.ndarray:
    """Whatever is held in front of the torso (any object, no training per object) plus the hands and forearms."""
    h, w = depth.shape
    zone = (person > .8)
    zone[:min(h, int(chin_y + .04 * h))] = False
    if zone.sum() < 500:
        return np.zeros((h, w), np.float32)
    d = depth[zone]
    lo, hi = np.percentile(d, [1, 99.5])
    q = np.uint8(np.clip((d - lo) / (hi - lo + 1e-6), 0, 1) * 255)
    t = lo + cv2.threshold(q, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0] / 255 * (hi - lo)
    low = np.zeros((h, w), bool)
    low[min(h - 1, int(chin_y + .18 * h)):] = True
    # Nothing is held when the torso is flat or when no hands are visible below the neck.
    if d[d > t].mean() < 1.2 * d[d <= t].mean() or ((skin > .5) & low).sum() < .01 * h * w:
        return np.zeros((h, w), np.float32)
    m = ((depth > t) & zone).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = [i for i in range(1, n) if st[i, 4] > .004 * h * w]
    if not keep:
        return np.zeros((h, w), np.float32)
    m = np.isin(lab, keep)
    top = int(np.nonzero(m.any(1))[0][0])
    arms = skin > .5
    arms[:max(top, int(chin_y + .15 * h))] = False
    m = (m | arms).astype(np.float32)
    return np.clip((guided(img, m, 4, 1e-4) - .15) / .7, 0, 1)


def analyse(path: str | Path, models: str | Path, cache: str | Path | None = None) -> Analysis:
    path = Path(path)
    raw = path.read_bytes()
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"not an image: {path}")
    key = hashlib.sha256(raw + repr(VERSION).encode()).hexdigest()[:24]
    f = Path(cache) / f"{key}.npz" if cache else None
    if f and f.exists():
        z = np.load(f)
        return Analysis(img, z["pts"], z["alpha"].astype(np.float32) / 255, z["prop"].astype(np.float32) / 255)

    import mediapipe as mp                                    # heavy, optional dependency
    from mediapipe.tasks.python import BaseOptions, vision as v
    h, w = img.shape[:2]
    mpi = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img[:, :, ::-1]))
    with v.FaceLandmarker.create_from_options(v.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(Path(models) / "face_landmarker.task")),
            min_face_detection_confidence=.3)) as lm:
        faces = lm.detect(mpi).face_landmarks
    if not faces:
        raise ValueError(f"no face found: {path.name}")
    pts = np.array([(q.x * w, q.y * h) for q in faces[0]], np.float32)
    with v.ImageSegmenter.create_from_options(v.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=str(Path(models) / "selfie_multiclass_256x256.tflite")),
            output_confidence_masks=True)) as seg:
        m = [np.squeeze(c.numpy_view()).astype(np.float32).copy() for c in seg.segment(mpi).confidence_masks]
    person = np.clip((1 - m[0] - .15) / .7, 0, 1)
    alpha = np.clip((guided(img, person, 10, 2e-4) - .06) / .88, 0, 1)
    solid = cv2.erode((person > .9).astype(np.uint8), np.ones((25, 25), np.uint8))
    alpha = np.maximum(alpha, cv2.GaussianBlur(solid.astype(np.float32), (0, 0), 3))
    skin = np.clip((guided(img, m[BODY_SKIN], 5, 1e-4) - .2) / .6, 0, 1)
    prop = near_mask(img, depth_map(img, Path(models) / "depth_anything_v2_vits.onnx"), person, skin, float(pts[152, 1]))
    # Hair keeps its soft edge; cloth and skin outlines are made crisp so no old background travels with them.
    hair = cv2.GaussianBlur(cv2.dilate((m[HAIR] > .3).astype(np.float32), np.ones((31, 31), np.uint8)), (0, 0), 8)
    crisp = np.clip((alpha - .38) / .34, 0, 1)
    alpha = alpha * hair + crisp * (1 - hair)
    if f:
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(f, pts=pts, alpha=(alpha * 255).astype(np.uint8), prop=(prop * 255).astype(np.uint8))
        z = np.load(f)
        alpha, prop = z["alpha"].astype(np.float32) / 255, z["prop"].astype(np.float32) / 255
    return Analysis(img, pts, alpha, prop)
