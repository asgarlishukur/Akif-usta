"""Thumbnail candidates from approved frames (R-125..R-127): sharp, bright enough, a clear face if detectable,
spread over the video. No generation. Face detection is optional (crop.detect / OpenCV)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from akif.meta.metadata import load_config
from akif.regen import ffmpeg


def _frame_stats(video: Path, fps: float) -> list[dict]:
    """Per sampled frame: time, brightness (YAVG) and a sharpness proxy (edge density) via FFmpeg only."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(video), "-vf",
                        f"fps={fps},scale=320:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG,"
                        "edgedetect=low=0.1:high=0.3,signalstats,metadata=print:key=lavfi.signalstats.YAVG",
                        "-f", "null", "-"], capture_output=True, text=True)
    vals = re.findall(r"pts_time:([\d.]+)[\s\S]*?YAVG=([\d.]+)", p.stderr)
    out = []
    for i in range(0, len(vals) - 1, 2):
        t, y = float(vals[i][0]), float(vals[i][1])
        e = float(vals[i + 1][1])
        out.append({"t": t, "brightness": y, "sharpness": e})
    return out


def candidates(video: Path, out_dir: Path, n: int | None = None, faces: bool = True) -> list[dict]:
    cfg = load_config()["thumbnail"]
    n = n or cfg["candidates"]
    dur = ffmpeg.probe(video).duration_ms / 1000
    stats = _frame_stats(video, 2)
    face_at = {}
    if faces:
        try:
            from akif.crop import detect
            if detect.available():
                _, _, samples = detect.detect(video)
                for t_ms, fs in samples:
                    face_at[round(t_ms / 500) / 2] = max((w * h for _, _, w, h, _ in fs), default=0)
        except Exception:  # noqa: BLE001  face scoring is a bonus, never a blocker
            face_at = {}
    for s in stats:
        bright_ok = 1.0 if 50 <= s["brightness"] <= 200 else 0.3
        s["score"] = s["sharpness"] * bright_ok * (1 + min(1.0, face_at.get(round(s["t"] * 2) / 2, 0) / 40000))
        s["score"] *= 0.5 if s["t"] < 0.5 or s["t"] > dur - 0.5 else 1.0     # avoid first/last frames (cuts, fades)
    picked: list[dict] = []
    for s in sorted(stats, key=lambda x: -x["score"]):
        if all(abs(s["t"] - q["t"]) >= cfg["min_gap_s"] for q in picked):
            picked.append(s)
        if len(picked) >= n:
            break
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(sorted(picked, key=lambda x: x["t"])):
        f = out_dir / f"thumb_{i + 1:02d}_{s['t']:.1f}s.jpg"
        ffmpeg.run(["-ss", f"{s['t']:.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=1280:-2", "-q:v", "2", str(f)])
        s["path"] = str(f)
    return sorted(picked, key=lambda x: x["t"])
