"""Speech measurements: where the approved recording sits in a generated clip, and piecewise re-placing without touching the voice."""
from __future__ import annotations

import difflib
import hashlib
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

from akif.crop.detect import CACHE

SR = 16000
HOP = 160           # 10 ms


def pcm(path: str | Path, sr: int = SR, ch: int = 1) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.float32)
    return x.reshape(-1, ch).copy() if ch > 1 else x.copy()


def level(x: np.ndarray, hop: int = HOP, sr: int = SR) -> np.ndarray:
    """RMS per 10 ms, in dB."""
    hop = int(hop * sr / SR)
    n = len(x) // hop
    return 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-6)


ASR = "sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12"     # Apache-2.0, knows spoken Azerbaijani, times every letter
ASR_SHA = "e7c4e54ee4c4c47829cc6667d5d00ed8ea7bef1dcfeef0fce766f77752a2726c"


@lru_cache(1)
def _asr():
    import sherpa_onnx
    d = CACHE / "asr" / ASR
    if not (d / "model.int8.onnx").exists():
        import tarfile
        import urllib.request
        d.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{ASR}.tar.bz2", timeout=300) as r, \
                tarfile.open(fileobj=r, mode="r|bz2") as t:
            t.extractall(d.parent, filter="data")
    if hashlib.sha256((d / "model.int8.onnx").read_bytes()).hexdigest() != ASR_SHA:
        raise RuntimeError("speech model checksum mismatch: refusing to use it")
    return sherpa_onnx.OfflineRecognizer.from_omnilingual_asr_ctc(model=str(d / "model.int8.onnx"), tokens=str(d / "tokens.txt"), num_threads=4)


# the model sometimes writes a short Azerbaijani line in Arabic letters
PLAIN = dict(zip("بەسدۆنمىشقاغترلگحكجپزوهےیآئ", "besdonmisqagtrlghkcpzuheiae")) | dict(zip("əıöüğşçx", "eiougsch")) | dict(
    zip("абвгдежзийклмнопрстуфхцчшщыэюяөүғқһҹәғ", "abvgdejziyklmnoprstufhccssieuaoughhceg"))


def letters(x: np.ndarray, pad: float = 0.2) -> list[tuple[str, float]]:
    """(letter, second) of everything said. Spelling is reduced to plain letters: this compares sounds, it does not write text."""
    r = _asr()
    s = r.create_stream()
    k = int(pad * SR)
    s.accept_waveform(SR, np.pad(x, (k, k)))
    r.decode_stream(s)
    return [(c, round(max(0.0, t - pad), 3)) for tok, t in zip(s.result.tokens, s.result.timestamps) for c in [PLAIN.get(tok.lower(), tok.lower())]]


def match(line: list, clip: list, start: float, length: float, slack: float = 1.2) -> dict:
    """Pairs the letters of a recording with those heard in the clip around `start`: likeness and (line second, clip second) word starts."""
    a = [(c, t) for c, t in line if c.strip()]
    b = [(c, t) for c, t in clip if c.strip() and start - slack <= t <= start + length + slack]
    m = difflib.SequenceMatcher(None, "".join(c for c, _ in a), "".join(c for c, _ in b), autojunk=False)
    blocks = [k for k in m.get_matching_blocks() if k.size >= 2]
    pairs = [(a[k.a + i][1], b[k.b + i][1]) for k in blocks for i in range(k.size)]
    hit = sum(k.size for k in blocks) / max(len(a), 1)
    starts, new = [], True
    for c, t in line:
        if not c.strip():
            new = True
        elif new:
            starts.append(t)
            new = False
    return {"likeness": round(hit, 2), "pairs": pairs, "words": starts}


def best_match(x: np.ndarray, clip: list, start: float, in_track: list) -> dict:
    """The recogniser mishears short lines now and then: it hears the recording alone and between its neighbours, the better one counts."""
    n = len(x) / SR
    near = [(c, round(t - start, 3)) for c, t in in_track if start - .05 <= t <= start + n + .05]
    return max((match(k, clip, start, n) for k in (letters(x), near)), key=lambda m: m["likeness"])


def speech_span(x: np.ndarray, floor: float = -44) -> tuple[float, float]:
    on = np.where(level(x) > floor)[0] / 100
    return (float(on[0]), float(on[-1]) + .01) if len(on) else (0.0, len(x) / SR)


def place(line: np.ndarray, m: dict, slow: float = 1.12, fast: float = 0.94, end: float | None = None) -> list[list[float]]:
    """[from, to, second in the clip, length there] for every word group: each word starts where the lips start it.

    A word may be spoken up to 6 % faster or 12 % slower than recorded (pitch untouched): the owner does not want speech that is
    audibly sped up (D-81). What is left becomes a pause.
    `end` = the end of the clip: a last word that would run over it is spoken a little faster, together with the words before it."""
    p = np.array(m["pairs"], float)
    s0, s1 = speech_span(line)
    to = lambda t: float(np.interp(t, p[:, 0], p[:, 1]) + (t - np.clip(t, p[0, 0], p[-1, 0])))
    d = p[:, 1] - p[:, 0]
    jumps = [float(q[0]) - .02 for q, k in zip(p[1:], np.diff(d)) if k > .09]        # a pause the actor added inside a run of words
    cut = [s0] + sorted({t for t in [*m["words"][1:], *jumps] if t - s0 > .1})
    keep = [cut[0]]
    for t in cut[1:]:                              # very short words stay with the word before
        if t - keep[-1] >= .22 and s1 - t >= .15:
            keep.append(t)
    out, clock = [], -1.0
    for a, b in zip(keep, [*keep[1:], s1]):
        at = max(to(a), clock)
        last = max([t for t in p[:, 0] if a <= t < b - .02], default=b)       # the pause after a word is not part of its pace
        pace = (to(last) - at) / (last - a) if last - a > .12 else (to(b) - at) / (b - a)
        n = float((b - a) * np.clip(pace, fast, slow))
        out.append([round(a, 3), round(b, 3), round(at, 3), round(n, 3)])
        clock = at + n
    out[0][0], out[-1][1] = max(0.0, s0 - .04), min(len(line) / SR, s1 + .08)
    out[0][2] -= s0 - out[0][0]
    out[0][3] += s0 - out[0][0]
    out[-1][3] += out[-1][1] - s1
    if end and (over := out[-1][2] + out[-1][3] - end) > 0:
        k = next((i for i in range(len(out) - 1, -1, -1) if over <= .12 * (end + over - out[i][2])), 0)
        z = (end - out[k][2]) / (end + over - out[k][2])
        for q in out[k:][::-1]:
            q[2], q[3] = out[k][2] + (q[2] - out[k][2]) * z, q[3] * z
    return [[round(float(v), 3) for v in q] for q in out]


def stretch(x: np.ndarray, n: int, sr: int) -> np.ndarray:
    """Exactly n samples long, same pitch."""
    if abs(n / max(len(x), 1) - 1) < .015:
        return np.pad(x, (0, max(0, n - len(x))))[:n]
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", f"apad=pad_dur=0.2,rubberband=tempo={len(x) / n:.5f}:pitchq=quality",
                        "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(p.stdout, np.float32)
    return np.pad(y, (0, max(0, n - len(y))))[:n].copy()


def lay(line: np.ndarray, pieces: list, sr: int) -> tuple[np.ndarray, float]:
    """The whole line re-timed to the lips as one sound, and the second in the clip where it starts. Neighbouring pieces cross-fade."""
    t0 = pieces[0][2]
    out, f = np.zeros(int((pieces[-1][2] + pieces[-1][3] - t0 + .1) * sr), np.float32), int(.012 * sr)
    for a, b, at, n in pieces:
        k = int(n * sr)
        extra = f if b < len(line) / sr - .02 else 0       # a little of what follows, for the cross-fade
        x = line[int(a * sr):int(b * sr) + extra]
        y = stretch(x, k + extra, sr)
        g = min(f, len(y) // 3)
        y[:g] *= np.sqrt(np.linspace(0, 1, g))
        y[-g:] *= np.sqrt(np.linspace(1, 0, g))
        i = int((at - t0) * sr)
        y = y[:len(out) - i]
        out[i:i + len(y)] += y
    return out, t0


def leftovers(clip: np.ndarray, busy: list[tuple[float, float]], floor: float = -38, least: float = 0.15) -> list[tuple[float, float]]:
    """Loud sound outside the spoken lines: stray voices or music made by the model. Free to fix, the edit never uses that sound."""
    on = level(clip) > floor
    for a, b in busy:
        on[max(0, int((a - .15) * 100)):int((b + .2) * 100)] = False
    idx, out = np.where(on)[0], []
    for i in idx:
        if out and i - out[-1][1] <= 8:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [(a / 100, b / 100) for a, b in out if (b - a) / 100 >= least]
