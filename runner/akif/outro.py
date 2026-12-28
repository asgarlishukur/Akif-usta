"""The signature outro: iris-out built with FFmpeg (no generation credits) and automatic adding to finished episodes.

    python -m akif.outro build  --config ../series/<id>/outro.yaml --raw clip.mp4 --out DIR [--click click.wav]
    python -m akif.outro append --config ../series/<id>/outro.yaml --masters DIR --episode ep.mp4 --out final.mp4

`append` refuses to run until the owner approved the outro (status + sha256 in the config) and never adds it twice.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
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


def iris_radius(iris: dict, far: float, held: float) -> str:
    """Radius over time: from the corners to a circle around the face, a short hold, then shut."""
    def ease(a: float, b: float) -> str:
        x = f"clip((T-{a})/{b - a:.4f},0,1)"
        return f"({x}*{x}*(3-2*{x}))"
    return (f"({far:.1f}-({far - held:.1f})*{ease(iris['start'], iris['catch'])}"
            f"-{held + 4:.1f}*{ease(iris['hold'], iris['close'])})")


def _iris_graph(cfg: dict, aspect: str, face: tuple[float, float], total: float) -> str:
    """Adds the iris to [cut] and names the result [v]. The mask is drawn at half size and scaled up."""
    w, h = cfg["aspects"][aspect]["size"]
    mw, mh = w // 2, h // 2
    cx, cy = face[0] * mw, face[1] * mh
    far = max(((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 for x in (0, mw) for y in (0, mh)) + 4
    r = iris_radius(cfg["iris"], far, cfg["iris"]["radius"] * min(mw, mh))
    return (f"color=black:s={mw}x{mh}:r={cfg['fps']}:d={total:.4f},format=gray,"
            f"geq=lum='255*clip(({r}-hypot(X-{cx:.1f},Y-{cy:.1f}))/2,0,1)',scale={w}:{h}:flags=bilinear[m];"
            f"[cut][m]alphamerge[masked];color=black:s={w}x{h}:r={cfg['fps']}:d={total:.4f}[bg];"
            f"[bg][masked]overlay=shortest=1:format=auto,format=yuv420p[v]")


def _loudness(path: Path) -> float:
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", run(["-i", str(path), "-af", "ebur128", "-f", "null", "-"]))[-1])


def build(cfg: dict, raw: str | Path, out: str | Path, aspect: str, click: str | Path | None = None) -> Path:
    """Cuts the raw clip, closes the iris on the cat's face and levels the sound. No speed changes."""
    src, a = _info(raw), cfg["aspects"][aspect]
    w, h = a["size"]
    total, out = length(cfg), Path(out)
    if cfg["segments"][-1]["end"] > src["duration"] + 0.05:
        raise MediaError("the raw clip is shorter than the planned segments")
    if not src["audio"]:
        raise MediaError("the raw clip has no sound")
    if not cfg["iris"]["start"] < cfg["iris"]["catch"] <= cfg["iris"]["hold"] < cfg["iris"]["close"] <= total:
        raise MediaError("iris times are out of order or outside the outro")
    vertical = w * src["h"] < h * src["w"]
    cw = round(src["h"] * w / h / 2) * 2 if vertical else src["w"]
    parts, face = [], tuple(a["face"])
    for i, s in enumerate(cfg["segments"]):
        crop = ""
        if vertical:
            x = min(max(a["crop_x"][i] * src["w"] - cw / 2, 0), src["w"] - cw)
            crop = f"crop={cw}:{src['h']}:{x:.0f}:0,"
            face = ((a["face"][0] * src["w"] - x) / cw, a["face"][1])      # the last segment holds the cat
        d = s["end"] - s["start"]
        parts.append(f"[0:v]trim={s['start']}:{s['end']},setpts=PTS-STARTPTS,{crop}scale={w}:{h}:flags=lanczos,setsar=1,fps={cfg['fps']}[v{i}];"
                     f"[0:a]atrim={s['start']}:{s['end']},asetpts=PTS-STARTPTS,aresample={SR},aformat=channel_layouts=stereo,"
                     f"afade=t=in:d=0.012,afade=t=out:st={d - 0.012:.4f}:d=0.012[a{i}]")
    n = len(cfg["segments"])
    graph = ";".join(parts) + ";" + "".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[cut][snd];" + _iris_graph(cfg, aspect, face, total)
    inputs = ["-i", str(raw)]
    if click:
        inputs += ["-i", str(click)]
        ms = int(cfg["click_at"] * 1000)
        graph += f";[1:a]aresample={SR},aformat=channel_layouts=stereo,adelay={ms}:all=1[ck];[snd][ck]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        graph += ";[snd]anull[a]"
    tmp = out.with_suffix(".tmp.mkv")
    try:
        run([*inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{total:.4f}", *VIDEO, "-c:a", "pcm_s16le", str(tmp)])
        level = _loudness(tmp)
        gain = cfg["loudness_lufs"] - level if level > -60 else 0.0
        run(["-i", str(tmp), "-map", "0", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.8:level=false", *AUDIO,
             "-movflags", "+faststart", str(out)])
    finally:
        tmp.unlink(missing_ok=True)
    return out


def approved_master(cfg: dict, masters: str | Path, aspect: str) -> Path:
    if cfg["status"] != "APPROVED":
        raise OutroBlocked(f"{cfg['id']}: status is {cfg['status']}, not APPROVED")
    m = cfg.get("masters", {}).get(aspect)
    if not m:
        raise OutroBlocked(f"{cfg['id']}: no approved {aspect} file")
    path = Path(masters) / m["file"]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != m["sha256"]:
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
        for aspect in cfg["aspects"]:
            f = build(cfg, args.raw, Path(args.out) / f"{cfg['id']}_{aspect.replace(':', 'x')}.mp4", aspect, args.click)
            print(aspect, f.name, hashlib.sha256(f.read_bytes()).hexdigest())
    except (OutroBlocked, MediaError) as e:
        raise SystemExit(f"BLOCKED: {e}")


if __name__ == "__main__":
    main()
