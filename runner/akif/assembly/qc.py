"""Export validation and final technical QC (R-260). Creative QC stays with the owner."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def probe_full(path: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels,pix_fmt",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-300:])
    return json.loads(p.stdout)


def validate_export(path: Path, expect: dict) -> dict:
    """expect: {width, height, fps, duration_ms (optional), tolerance_ms, lufs, lufs_tol, max_black_ms}"""
    info = probe_full(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    issues, m = [], {}
    if not v:
        issues.append("no_video")
    if not a:
        issues.append("no_audio")
    if v:
        m["size"] = [v["width"], v["height"]]
        num, den = map(int, v["r_frame_rate"].split("/"))
        m["fps"] = round(num / den, 3)
        if [v["width"], v["height"]] != [expect["width"], expect["height"]]:
            issues.append("wrong_size")
        if abs(m["fps"] - expect.get("fps", m["fps"])) > 0.01:
            issues.append("wrong_fps")
        if v.get("pix_fmt") != "yuv420p":
            issues.append("pix_fmt_not_yuv420p")
    m["duration_ms"] = int(float(info["format"]["duration"]) * 1000)
    if expect.get("duration_ms") is not None and abs(m["duration_ms"] - expect["duration_ms"]) > expect.get("tolerance_ms", 120):
        issues.append("duration_mismatch")
    # loudness + black frames in one decode pass
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-vf", "blackdetect=d=0.5:pix_th=0.08",
                        "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    lu = re.search(r"Summary:[\s\S]*?I:\s+(-?[\d.]+|-inf) LUFS", p.stderr)
    m["integrated_lufs"] = None if not lu or lu.group(1) == "-inf" else float(lu.group(1))
    if a and (m["integrated_lufs"] is None or abs(m["integrated_lufs"] - expect.get("lufs", -16)) > expect.get("lufs_tol", 2)):
        issues.append("loudness_off_target")
    blacks = [(float(x), float(y)) for x, y in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", p.stderr)]
    m["black_ms"] = int(sum(y - x for x, y in blacks) * 1000)
    if m["black_ms"] > expect.get("max_black_ms", 600):
        issues.append("black_frames")
    return {"ok": not issues, "issues": issues, "metrics": m}
