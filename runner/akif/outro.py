"""The signature outro: cut, optional iris-out and levels with FFmpeg (no generation credits), added to finished episodes.

    python -m akif.outro build  --config ../series/<id>/outro.yaml --raw clip.mp4 --out DIR [--click click.wav]
    python -m akif.outro append --config ../series/<id>/outro.yaml --masters DIR --episode ep.mp4 --out final.mp4

`append` refuses to run until the owner approved the outro (status + sha256 in the config) and never adds it twice.
Once approved, `build` is locked: every episode uses the same finished files, and those are never overwritten.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

import yaml

from .regen.ffmpeg import MediaError, run

SR = 48000
VIDEO = ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p"]
AUDIO = ["-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2"]


class OutroBlocked(ValueError):
    """The outro must not be added: stop, never fall back to an unapproved file."""


def load(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text())


def length(cfg: dict) -> float:
    return sum(s["end"] - s["start"] for s in cfg["segments"])


def _info(path: str | Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration:format_tags=comment",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if p.returncode:
        raise MediaError(p.stderr[-300:])
    d = json.loads(p.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if v is None:
        raise MediaError(f"{path}: no video stream")
    return {"w": v["width"], "h": v["height"], "duration": float(d["format"]["duration"]),
            "audio": any(s["codec_type"] == "audio" for s in d["streams"]),
            "comment": d["format"].get("tags", {}).get("comment", "")}


def _ease(u: float) -> float:
    """Smootherstep: starts and ends without a jerk (first and second derivative are zero)."""
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)


def iris_radius(iris: dict, far: float, around: float, t: float) -> float:
    """One continuous move: from outside the corners towards the face, slower around it, then shut.

    Two eased curves overlap in time, so the circle slows down around the face but never stands still.
    It passes zero with speed, so it does not end as a slowly dying dot."""
    a, b = iris["approach"], iris["shut"]
    return (far - (far - around) * _ease((t - a[0]) / (a[1] - a[0]))
            - around * 1.35 * _ease((t - b[0]) / (b[1] - b[0])))


def face_at(track: list, t: float) -> tuple[float, float]:
    """Face centre at time t from [time, x, y] key points (monotone smooth interpolation, no jumps)."""
    if t <= track[0][0]:
        return track[0][1], track[0][2]
    for p, q in zip(track, track[1:]):
        if t <= q[0]:
            i, j = track.index(p), track.index(q)
            before, after = track[max(i - 1, 0)], track[min(j + 1, len(track) - 1)]
            h = q[0] - p[0]
            u = (t - p[0]) / h
            out = []
            for k in (1, 2):
                slope = (q[k] - p[k]) / h
                m0 = (q[k] - before[k]) / (q[0] - before[0]) if (p[k] - before[k]) * slope > 0 or p is before else 0.0
                m1 = (after[k] - p[k]) / (after[0] - p[0]) if (after[k] - q[k]) * slope > 0 or q is after else 0.0
                out.append((2 * u**3 - 3 * u * u + 1) * p[k] + (u**3 - 2 * u * u + u) * h * m0
                           + (3 * u * u - 2 * u**3) * q[k] + (u**3 - u * u) * h * m1)
            return out[0], out[1]
    return track[-1][1], track[-1][2]


def mask_frame(w: int, h: int, cx: float, cy: float, r: float, soft: float) -> bytes:
    """Grey mask of a circle with a soft edge. Exact distance per pixel, so sub-pixel moves stay visible."""
    inner, outer = r - soft, r + soft
    if outer <= 0:
        return bytes(w * h)
    rows, black = [], bytes(w)
    for y in range(h):
        dy2 = (y + 0.5 - cy) ** 2
        if dy2 >= outer * outer:
            rows.append(black)
            continue
        xo = math.sqrt(outer * outer - dy2)
        x0, x1 = max(0, math.floor(cx - xo)), min(w, math.ceil(cx + xo))
        xi = math.sqrt(inner * inner - dy2) if inner > 0 and inner * inner > dy2 else 0.0
        i0, i1 = min(max(math.ceil(cx - xi), x0), x1), min(max(math.floor(cx + xi), x0), x1)
        if xi == 0:
            i0 = i1 = x1

        def edge(a: int, b: int) -> bytes:
            row = bytearray()
            for x in range(a, b):
                u = min(max((outer - math.sqrt((x + 0.5 - cx) ** 2 + dy2)) / (2 * soft), 0.0), 1.0)
                row.append(round(255 * u * u * (3 - 2 * u)))
            return bytes(row)

        rows.append(bytes(x0) + edge(x0, i0) + b"\xff" * (i1 - i0) + edge(i1, x1) + bytes(w - x1))
    return b"".join(rows)


def iris_plan(cfg: dict, aspect: str, track: list) -> list[tuple[float, float, float, float]]:
    """(centre x, centre y, radius, edge softness) in pixels for every frame of the outro."""
    w, h = cfg["aspects"][aspect]["size"]
    n, fps = round(length(cfg) * cfg["fps"]), cfg["fps"]
    corners = [(x, y) for x in (0, w) for y in (0, h)]
    far = max(math.dist((p[1] * w, p[2] * h), c) for p in track for c in corners) * 1.02 + 20
    around = cfg["aspects"][aspect].get("radius", cfg["iris"]["radius"]) * min(w, h)
    base = min(w, h) / 1080 * cfg["iris"]["feather_px"]
    rs = [iris_radius(cfg["iris"], far, around, i / fps) for i in range(n + 1)]
    out = []
    for i in range(n):
        x, y = face_at(track, i / fps)
        # the edge gets softer while it moves fast, like motion blur of a real shutter: no strobing at 24 fps
        out.append((x * w, y * h, rs[i], base + 0.3 * abs(rs[i + 1] - rs[i])))
    return out


def shut_at(cfg: dict, aspect: str) -> float:
    """Second at which the picture is fully black."""
    plan = iris_plan(cfg, aspect, cfg["aspects"][aspect]["face_track"])
    return next((i / cfg["fps"] for i, p in enumerate(plan) if p[2] + p[3] <= 0), math.inf)


def _write_mask(cfg: dict, aspect: str, track: list, path: Path) -> None:
    w, h = cfg["aspects"][aspect]["size"]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(cfg["fps"]),
                          "-i", "-", "-c:v", "ffv1", str(path)], stdin=subprocess.PIPE)
    white = b"\xff" * (w * h)
    for x, y, r, soft in iris_plan(cfg, aspect, track):
        open_ = all(math.dist((x, y), c) <= r - soft for c in ((0, 0), (w, 0), (0, h), (w, h)))
        p.stdin.write(white if open_ else mask_frame(w, h, x, y, r, soft))
    p.stdin.close()
    if p.wait():
        raise MediaError("could not write the iris mask")


def frozen(path: str | Path) -> list[float]:
    """Start times of frozen pictures (two or more equal frames) in a clip."""
    err = run(["-i", str(path), "-an", "-vf", "freezedetect=n=-65dB:d=0.06", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]


def _loudness(path: Path) -> float:
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", run(["-i", str(path), "-af", "ebur128", "-f", "null", "-"]))[-1])


def content_hash(path: str | Path) -> str:
    """sha256 of the picture and sound themselves. The file as a whole is no use here: the storage adds an origin label to it."""
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "hash"
        run(["-i", str(path), "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-f", "hash", "-hash", "sha256", str(out)])
        return out.read_text().strip().rsplit("=", 1)[-1].lower()


def build(cfg: dict, raw: str | Path, out: str | Path, aspect: str, click: str | Path | None = None) -> Path:
    """Cuts the raw clip, closes the iris on the moving face (only when the config has `iris`) and levels the sound.
    The video runs live, at its own speed, to the end: no stills, no held frames.
    crop_x (vertical only) is one centre per segment, or [second, centre] points when the window follows the speaker."""
    if cfg["status"] == "APPROVED":
        raise OutroBlocked(f"{cfg['id']} is approved and locked: use the finished files, never build it again")
    if Path(out).exists():
        raise OutroBlocked(f"{Path(out).name} already exists: outro files are never overwritten")
    src, a = _info(raw), cfg["aspects"][aspect]
    w, h = a["size"]
    total, out = length(cfg), Path(out)
    if cfg["segments"][-1]["end"] > src["duration"] + 0.05:
        raise MediaError("the raw clip is shorter than the planned segments")
    if not src["audio"]:
        raise MediaError("the raw clip has no sound")
    iris = cfg.get("iris")
    if iris:
        (a0, a1), (b0, b1) = iris["approach"], iris["shut"]
        if not a0 < b0 < a1 < b1:
            raise MediaError("the two iris moves must overlap")
        if shut_at(cfg, aspect) + 0.1 > total:
            raise MediaError("the circle must be shut at least 0.1 s before the end")
    vertical = w * src["h"] < h * src["w"]
    cw = round(src["h"] * w / h / 2) * 2 if vertical else src["w"]
    parts, track = [], a["face_track"] if iris else []
    for i, s in enumerate(cfg["segments"]):
        crop, wide = "", w
        if vertical and isinstance(a["crop_x"][i], list):
            # the vertical window glides with the speaker; cropped after enlarging, so it moves in fine steps
            wide = round(src["w"] * h / src["h"] / 2) * 2
            xs = [min(max(face_at([[p[0], p[1], 0] for p in a["crop_x"][i]], s["start"] + k / cfg["fps"])[0] * wide - w / 2, 0), wide - w)
                  for k in range(math.ceil((s["end"] - s["start"]) * cfg["fps"]) + 1)]
            if iris and s is cfg["segments"][-1]:        # the circle follows the face inside the moving window
                last = len(xs) - 1
                track = [[t, (x * wide - xs[min(max(round((t - s["start"]) * cfg["fps"]), 0), last)]) / w, y]
                         for t, x, y in ((k / cfg["fps"], *face_at(a["face_track"], k / cfg["fps"]))
                                         for k in range(round(s["start"] * cfg["fps"]), round(total * cfg["fps"]) + 1))]
            px = [round(x) for x in xs]         # a flat sum of steps: ffmpeg refuses more than 100 nested ifs
            glide = str(px[0]) + "".join(f"{q - p:+d}*gte(n,{k})" for k, (p, q) in enumerate(zip(px, px[1:]), 1) if p != q)
        elif vertical:
            x = min(max(a["crop_x"][i] * src["w"] - cw / 2, 0), src["w"] - cw)
            crop = f"crop={cw}:{src['h']}:{x:.0f}:0,"
            track = [[p[0], (p[1] * src["w"] - x) / cw, p[2]] for p in (a["face_track"] if iris else [])]      # the last segment holds the cat
        d = s["end"] - s["start"]
        parts.append(f"[0:v]trim={s['start']}:{s['end']},setpts=PTS-STARTPTS,{crop}scale={wide}:{h}:flags=lanczos,"
                     + (f"format=yuv444p,crop={w}:{h}:'{glide}':0," if wide != w else "") + f"setsar=1,fps={cfg['fps']}[v{i}];"
                     f"[0:a]atrim={s['start']}:{s['end']},asetpts=PTS-STARTPTS,aresample={SR},aformat=channel_layouts=stereo,"
                     f"afade=t=in:d=0.012,afade=t=out:st={d - 0.012:.4f}:d=0.012[a{i}]")
    n = len(cfg["segments"])
    same = f"settb=1/{cfg['fps']},setpts=N"      # one exact clock for picture and mask, or frames pair up wrongly and the circle steps
    graph = (";".join(parts) + ";" + "".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[cut][snd];")
    graph += (f"[1:v]{same},format=gray[m];[cut]{same},format=yuv420p[c];[c][m]alphamerge[masked];color=black:s={w}x{h}:r={cfg['fps']}:d={total:.4f},{same}[bg];"
             f"[bg][masked]overlay=shortest=1:format=auto,format=yuv420p[v]" if iris else "[cut]format=yuv420p[v]")
    tmp, mask = out.with_suffix(".tmp.mov"), out.with_suffix(".mask.mov")
    inputs = ["-i", str(raw), *(["-i", str(mask)] if iris else [])]
    if click:
        inputs += ["-i", str(click)]
        ms = int(cfg["click_at"] * 1000)
        graph += f";[{2 if iris else 1}:a]aresample={SR},aformat=channel_layouts=stereo,adelay={ms}:all=1[ck];[snd][ck]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        graph += ";[snd]anull[a]"
    try:
        if iris:
            _write_mask(cfg, aspect, track, mask)
        run([*inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{total:.4f}", *VIDEO, "-c:a", "pcm_s16le", str(tmp)])
        level = _loudness(tmp)
        gain = cfg["loudness_lufs"] - level if level > -60 else 0.0
        run(["-i", str(tmp), "-map", "0", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.8:level=false", *AUDIO,
             "-movflags", "+faststart", str(out)])
    finally:
        tmp.unlink(missing_ok=True)
        mask.unlink(missing_ok=True)
    return out


def approved_master(cfg: dict, masters: str | Path, aspect: str) -> Path:
    if cfg["status"] != "APPROVED":
        raise OutroBlocked(f"{cfg['id']}: status is {cfg['status']}, not APPROVED")
    m = cfg.get("masters", {}).get(aspect)
    if not m:
        raise OutroBlocked(f"{cfg['id']}: no approved {aspect} file")
    path = Path(masters) / m["file"]
    if not path.is_file() or content_hash(path) != m["sha256"]:
        raise OutroBlocked(f"{path.name}: missing, or not the file the owner approved")
    return path


def append(cfg: dict, masters: str | Path, episode: str | Path, out: str | Path) -> Path:
    """Adds the approved outro to the end of a finished episode; the vertical or horizontal file is picked by its shape."""
    ep, tag = _info(episode), f"outro={cfg['id']}"
    if tag in ep["comment"]:
        raise OutroBlocked("this episode already has the outro")
    if not ep["audio"]:
        raise MediaError("the episode has no sound")
    if Path(out).resolve() == Path(episode).resolve():
        raise MediaError("write the result to a new file")
    if Path(out).exists() and Path(out).resolve().parent == Path(masters).resolve():
        raise OutroBlocked("never write over a file in the masters folder")
    outro = approved_master(cfg, masters, "9:16" if ep["h"] > ep["w"] else "16:9")
    fit = (f"scale={ep['w']}:{ep['h']}:force_original_aspect_ratio=decrease:flags=lanczos,"
           f"pad={ep['w']}:{ep['h']}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={cfg['fps']},format=yuv420p")
    snd = f"aresample={SR},aformat=channel_layouts=stereo"
    run(["-i", str(episode), "-i", str(outro), "-filter_complex",
         f"[0:v]{fit}[v0];[1:v]{fit}[v1];[0:a]{snd}[a0];[1:a]{snd}[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
         "-map", "[v]", "-map", "[a]", *VIDEO, *AUDIO, "-metadata", f"comment={(ep['comment'] + ' ' + tag).strip()}",
         "-movflags", "+faststart", str(out)])
    return Path(out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    b, a = sub.add_parser("build"), sub.add_parser("append")
    for s in (b, a):
        s.add_argument("--config", required=True)
        s.add_argument("--out", required=True)
    b.add_argument("--raw", required=True)
    b.add_argument("--click")
    a.add_argument("--masters", required=True)
    a.add_argument("--episode", required=True)
    args = p.parse_args()
    cfg = load(args.config)
    try:
        if args.cmd == "append":
            print(append(cfg, args.masters, args.episode, args.out))
            return
        if frozen(args.raw):
            print("WARNING: frozen frames in the raw clip at", frozen(args.raw))
        for aspect in cfg["aspects"]:
            f = build(cfg, args.raw, Path(args.out) / f"{cfg['id']}_{aspect.replace(':', 'x')}.mp4", aspect, args.click)
            print(aspect, f.name, content_hash(f))
    except (OutroBlocked, MediaError) as e:
        raise SystemExit(f"BLOCKED: {e}")


if __name__ == "__main__":
    main()
