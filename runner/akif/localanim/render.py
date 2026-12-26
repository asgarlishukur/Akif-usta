"""Shot spec (YAML) -> MP4. Offline, deterministic, sources are opened read-only.

python -m akif.localanim.render SPEC --root ASSET_DIR --models MODEL_DIR --rhubarb BIN --out OUT.mp4 [--height 720]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import os
import socket
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import cv2
import numpy as np
import yaml

from . import lipsync, motion
from .analysis import analyse
from .scene import Scene

RATE = 48000
_S: dict = {}


class NetworkBlocked(RuntimeError):
    pass


def block_network() -> None:
    """Any outgoing connection from the render process is a bug: stop at once instead of reaching a paid API."""
    def deny(*a, **k):
        raise NetworkBlocked("local animation must not use the network")
    socket.socket.connect = deny            # type: ignore[method-assign]
    socket.socket.connect_ex = deny         # type: ignore[method-assign]
    socket.create_connection = deny         # type: ignore[assignment]


def _inside(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    if not p.is_relative_to(root.resolve()):
        raise ValueError(f"path leaves the asset folder: {rel}")
    return p


def _init(paths, models, cache) -> None:
    cv2.setNumThreads(1)
    block_network()
    _S["a"] = {k: Scene(analyse(p, models, cache)) for k, p in paths.items()}


def _job(a):
    key, face, pose, size = a
    return _S["a"][key].frame(face, pose, size)[:, :, ::-1].tobytes()


def plan(spec: dict, root: Path, rhubarb: str, tmp: Path):
    """Everything except pixels: per-frame values for all shots and the finished soundtrack."""
    fps = int(spec.get("fps", 24))
    frames, sound = [], []
    rng = np.random.default_rng(5)
    for i, sh in enumerate(spec["shots"]):
        n = int(round(float(sh["duration"]) * fps))
        ns = int(n / fps * RATE)
        x = np.zeros(ns, np.float32)
        mouth, env = None, np.zeros(n)
        if sh.get("audio"):
            a = sh["audio"]
            at = float(a.get("at", 0))
            wav = lipsync.to_wav(_inside(root, a["file"]), tmp / f"{i}.wav", float(a.get("start", 0)), float(a["length"]), RATE)
            y, _ = lipsync.read_wav(wav)
            fade = int(.012 * RATE)
            y = y.copy()
            y[:fade] *= np.linspace(0, 1, fade)
            y[-fade:] *= np.linspace(1, 0, fade)
            o = int(at * RATE)
            y = y[:ns - o]
            x[o:o + len(y)] = y
            if sh.get("talk", True):
                cs = [{**c, "start": c["start"] + at, "end": c["end"] + at} for c in lipsync.cues(wav, rhubarb)]
                env = lipsync.loudness(x, RATE, n, fps)
                mouth = lipsync.mouth_track(cs, env, fps, gain=float(sh.get("mouth_gain", 1.)))
        tone = np.cumsum(rng.normal(0, 1, ns)).astype(np.float32)
        tone -= np.convolve(tone, np.ones(2001) / 2001, "same")
        x += tone / (np.abs(tone).max() + 1e-6) * .006           # quiet room tone, so silent shots are not dead
        sound.append(x)
        frames += [(sh["image"], f, p) for f, p in motion.build(sh, n, fps, env, mouth, int(sh.get("seed", i + 1)))]
    return fps, frames, np.concatenate(sound)


def render(spec_path: Path, root: Path, models: Path, rhubarb: str, out: Path, height: int = 720, workers: int | None = None,
           cache: Path | None = None) -> dict:
    t0 = time.time()
    spec = yaml.safe_load(spec_path.read_text())
    size = (height * 16 // 9, height)
    workers = workers or os.cpu_count() or 2
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cache = cache or tmp / "cache"
        fps, frames, snd = plan(spec, root, rhubarb, tmp)
        paths = {s["image"]: _inside(root, s["image"]) for s in spec["shots"]}
        for p in paths.values():
            analyse(p, models, cache)                            # once, before the workers start
        t1 = time.time()
        with wave.open(str(tmp / "a.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
            w.writeframes((np.clip(snd, -1, 1) * 32767).astype(np.int16).tobytes())
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(fps),
               "-i", "-", "-i", str(tmp / "a.wav")]
        af = "[1:a]loudnorm=I=-16:TP=-1.5:LRA=11[a]"
        if spec.get("music"):
            m = spec["music"]
            cmd += ["-ss", str(m.get("start", 0)), "-i", str(_inside(root, m["file"]))]
            af = (f"[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,asplit[v][k];[2:a]volume={m.get('gain_db', -14)}dB[m];"
                  "[m][k]sidechaincompress=threshold=0.05:ratio=3[mm];[v][mm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9[a]")
        cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", str(RATE), "-t", f"{len(frames) / fps:.4f}",
                "-movflags", "+faststart", str(out)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        digest = hashlib.sha256()
        with mp.get_context("spawn").Pool(workers, _init, (paths, models, cache)) as pool:
            for raw in pool.imap(_job, ((k, f, p, size) for k, f, p in frames), chunksize=4):
                digest.update(raw)
                ff.stdin.write(raw)
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ffmpeg failed")
    t2 = time.time()
    return {"frames": len(frames), "fps": fps, "seconds": round(len(frames) / fps, 2), "size": list(size), "workers": workers,
            "prepare_s": round(t1 - t0, 1), "render_s": round(t2 - t1, 1), "ms_per_frame": round((t2 - t1) * 1000 / len(frames)),
            "frames_sha256": digest.hexdigest(), "cost_azn": 0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    for a in ("--root", "--models", "--out"):
        ap.add_argument(a, type=Path, required=True)
    ap.add_argument("--rhubarb", required=True)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--workers", type=int)
    ap.add_argument("--cache", type=Path)
    block_network()
    print(json.dumps(render(**{("spec_path" if k == "spec" else k): v for k, v in vars(ap.parse_args()).items()}), indent=1))
