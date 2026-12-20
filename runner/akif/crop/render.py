"""Renders a crop plan to a 1080x1920 portrait file with FFmpeg (R-111, R-112, R-116).

Mode A: the 9:16 window fills the canvas. Modes B/C/D: the window is scaled to the canvas width and placed on a
blurred, darkened copy of the same frame. Uniform scaling only: nothing is ever stretched.
The source master is only read. Re-render after a manual crop fix costs nothing (no AI generation).
"""
from __future__ import annotations

from pathlib import Path

from akif.crop.plan import Plan, load_config
from akif.regen import ffmpeg


def _cmds(p: Plan, start_ms: int, end_ms: int, fps: float, path: Path) -> Path:
    lines, f = [], 0
    while True:
        t = start_ms + f * 1000 / fps
        if t >= end_ms:
            break
        x, _, _ = p.at(int(t))
        lines.append(f"{(t - start_ms) / 1000:.4f} crop x {int(round(x))};")
        f += 1
    path.write_text("\n".join(lines) + "\n")
    return path


def render(src: Path, p: Plan, out: Path, work: Path, cfg: dict | None = None, ass: Path | None = None, font_dir: str | None = None) -> Path:
    cfg = cfg or load_config()
    OW, OH = cfg["output"]["width"], cfg["output"]["height"]
    W, H = p.src
    from akif.assembly.qc import probe_full
    vs = next(s for s in probe_full(src)["streams"] if s["codec_type"] == "video")
    num, den = map(int, vs["r_frame_rate"].split("/"))
    fps = num / den
    work.mkdir(parents=True, exist_ok=True)
    parts = []
    for k, seg in enumerate(p.segments):
        s, e, mode = seg["start_ms"], seg["end_ms"], seg["mode"]
        if e - s < 40:
            continue
        x0, cw, _ = p.at(s)
        cw_i = int(round(cw)) // 2 * 2
        cmd = _cmds(p, s, e, fps, work / f"seg{k}.cmd")
        crop = f"sendcmd=f='{cmd}',crop=w={cw_i}:h={H}:x={int(round(x0))}:y=0"
        if mode == "A":
            vf = f"[0:v]{crop},scale={OW}:{OH}:flags=lanczos,setsar=1[v]"
        else:
            fh = int(round(OW * H / cw_i)) // 2 * 2
            vf = (f"[0:v]split=2[bgsrc][fg];[bgsrc]scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},"
                  f"boxblur=24:2,eq=brightness=-0.12[bg];[fg]{crop},scale={OW}:{fh}:flags=lanczos[fgs];"
                  f"[bg][fgs]overlay=0:(H-h)/2-{int(OH * 0.04)},setsar=1[v]")
        part = work / f"part{k}.mp4"
        ffmpeg.run(["-ss", f"{s / 1000:.3f}", "-to", f"{e / 1000:.3f}", "-i", str(src), "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
                    "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(part)])
        parts.append(part)
    lst = work / "parts.txt"
    lst.write_text("".join(f"file '{q}'\n" for q in parts))
    joined = work / "joined.mp4" if ass else out
    ffmpeg.run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(joined)])
    if ass:
        from akif.assembly.edit import burn_subtitles
        burn_subtitles(joined, ass, out, font_dir)
    return out
