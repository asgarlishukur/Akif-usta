"""Audio -> mouth track. Rhubarb (MIT) gives language-independent mouth cues, loudness decides how wide they open."""
from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

# Rhubarb cue -> mouth shape. `open` is a fraction of face height.
SHAPES = {
    "X": dict(open=.000, wide=1.00, teeth=0., tongue=0.), "A": dict(open=.000, wide=.99, teeth=0., tongue=0.),
    "B": dict(open=.026, wide=1.04, teeth=1., tongue=0.), "C": dict(open=.052, wide=1.02, teeth=1., tongue=.3),
    "D": dict(open=.088, wide=1.00, teeth=1., tongue=.5), "E": dict(open=.052, wide=.88, teeth=.7, tongue=.3),
    "F": dict(open=.028, wide=.76, teeth=.2, tongue=0.), "G": dict(open=.016, wide=1.00, teeth=1., tongue=0.),
    "H": dict(open=.050, wide=1.01, teeth=1., tongue=.8),
}
CH = ("open", "wide", "teeth", "tongue")


def to_wav(src: Path, dst: Path, start: float, dur: float, rate: int = 48000) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start}", "-t", f"{dur}", "-i", str(src), "-vn", "-ac", "1",
                    "-ar", str(rate), "-c:a", "pcm_s16le", str(dst)], check=True)
    return dst


def read_wav(p: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768, w.getframerate()


def loudness(x: np.ndarray, rate: int, n: int, fps: int) -> np.ndarray:
    """Per-frame 0..1 loudness, normalised to the speaker's own loud syllables."""
    hop = rate / fps
    pad = np.concatenate([x, np.zeros(int(hop * 3))])
    r = np.array([np.sqrt(np.mean(pad[max(0, int((i - .5) * hop)):max(1, int((i + 1.0) * hop))] ** 2) + 1e-10)
                  if i * hop < len(x) else 1e-5 for i in range(n)])
    db = 20 * np.log10(r)
    top = np.percentile(db[db > -60], 92) if (db > -60).any() else 0.
    return np.clip((db - (top - 26)) / 26, 0, 1)


def cues(wav: Path, rhubarb: str) -> list[dict]:
    r = subprocess.run([rhubarb, "-q", "-r", "phonetic", "-f", "json", "--extendedShapes", "GHX", str(wav)],
                       check=True, capture_output=True, text=True)
    return json.loads(r.stdout)["mouthCues"]


def mouth_track(cs: list[dict], env: np.ndarray, fps: int, lead: float = .045, gain: float = 1.) -> dict[str, np.ndarray]:
    n = len(env)
    sub = 4
    t = (np.arange(n * sub) + .5) / (fps * sub) + lead
    e = np.interp(np.arange(n * sub) / sub, np.arange(n), env)
    raw = np.zeros((n * sub, 4))
    raw[:, 1] = 1
    for c in cs:
        s = SHAPES[c["value"]]
        m = (t >= c["start"]) & (t < c["end"])
        raw[m] = [s[k] for k in CH]
    quiet = e < .16                                             # the recogniser keeps moving in short pauses, the mouth must not
    raw[quiet] = [0, 1, 0, 0]
    raw[:, 0] *= (.62 + .75 * e) * gain
    k = np.exp(-.5 * (np.arange(-8, 9) / 2.6) ** 2)
    k /= k.sum()
    sm = np.stack([np.convolve(np.pad(raw[:, i], 8, mode="edge"), k, "valid") for i in range(4)], 1)
    out = sm.reshape(n, sub, 4).mean(1)
    return {c: out[:, i] for i, c in enumerate(CH)}
