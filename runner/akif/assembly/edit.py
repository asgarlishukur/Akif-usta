"""Local FFmpeg scene assembly for the 16:9 master (R-260, R-261).

Input is an edit list (dict, usually from JSON). Rules that protect the comedy rhythm:
- Only dead air at the very start/end of a clip is trimmed, and never inside a `keep` range.
  Pauses inside a clip (timing, reactions) are never touched.
- Default transition is a hard cut. `fade` exists but is opt-in per clip.
- A reaction pause (`hold_after_ms`) freezes the last frame; the room-tone bed fills the audio.
Originals are only read; every output is a new file.
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from akif.regen import ffmpeg
from akif.assembly import subtitles as subs


@dataclass
class Clip:
    id: str
    path: str
    in_ms: int = 0
    out_ms: int | None = None
    trim_dead_air: bool = True
    keep: list[list[int]] = field(default_factory=list)   # clip-relative ranges never trimmed
    transition: str = "cut"                                 # cut | fade (into this clip)
    transition_ms: int = 0
    hold_after_ms: int = 0
    subtitles: list[dict] = field(default_factory=list)     # clip-relative {start_ms,end_ms,text,speaker}


@dataclass
class Edit:
    episode: str
    clips: list[Clip]
    size: tuple[int, int] = (1920, 1080)
    fps: int = 24
    max_dead_air_ms: int = 350          # dead air longer than this at clip edges is cut down to it
    music: dict | None = None           # {path, db, duck: bool, fade_out_ms}
    room_tone: dict | None = None       # {path, db}
    sfx: list[dict] = field(default_factory=list)   # {path, at_ms (timeline), db}
    loudness_lufs: float = -16.0
    subtitles: bool = True

    @classmethod
    def from_dict(cls, d: dict) -> "Edit":
        d = dict(d)
        d["clips"] = [Clip(**c) for c in d["clips"]]
        if "size" in d:
            d["size"] = tuple(d["size"])
        return cls(**d)


def _speech_bounds_in(path: str, in_ms: int, out_ms: int, work: Path, tag: str) -> tuple[int, int] | None:
    if not ffmpeg.probe(path).has_audio:
        return None
    w = work / f"sb_{tag}.wav"
    ffmpeg.run(["-ss", f"{in_ms / 1000:.3f}", "-to", f"{out_ms / 1000:.3f}", "-i", path, "-vn", "-ac", "1", "-ar", str(ffmpeg.SR),
                "-c:a", "pcm_s16le", str(w)])
    return ffmpeg.speech_bounds_ms(w)


def resolve_cuts(e: Edit, work: Path) -> list[dict]:
    """Final in/out per clip after dead-air trimming. Returns [{id, in_ms, out_ms, trimmed_head, trimmed_tail}]."""
    out = []
    for c in e.clips:
        p = ffmpeg.probe(c.path)
        src_out = min(c.out_ms or p.duration_ms, p.duration_ms)
        if src_out - c.in_ms < 200:
            raise ffmpeg.MediaError(f"clip {c.id} too short or out of range")
        a, b = c.in_ms, src_out
        if c.trim_dead_air:
            sb = _speech_bounds_in(c.path, c.in_ms, src_out, work, c.id)
            if sb:
                head_cut = max(0, sb[0] - e.max_dead_air_ms)
                tail_keep = sb[1] + e.max_dead_air_ms
                # keep ranges are clip-relative to in_ms: never cut into them
                for k0, k1 in c.keep:
                    head_cut = min(head_cut, max(0, k0))
                    tail_keep = max(tail_keep, k1)
                a = c.in_ms + head_cut
                b = min(src_out, c.in_ms + tail_keep)
        out.append({"id": c.id, "in_ms": a, "out_ms": b, "trimmed_head": a - c.in_ms, "trimmed_tail": src_out - b})
    return out


def _clip_chain(i: int, c: Clip, cut: dict, e: Edit, has_audio: bool) -> tuple[str, str]:
    w, h = e.size
    d = (cut["out_ms"] - cut["in_ms"]) / 1000
    v = (f"[{i}:v]trim=start={cut['in_ms'] / 1000:.3f}:duration={d:.3f},setpts=PTS-STARTPTS,"
         f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={e.fps},format=yuv420p,settb=AVTB")
    if c.hold_after_ms:
        v += f",tpad=stop_mode=clone:stop_duration={c.hold_after_ms / 1000:.3f},settb=AVTB"
    v += f"[v{i}]"
    total = d + c.hold_after_ms / 1000
    if has_audio:
        a = (f"[{i}:a]atrim=start={cut['in_ms'] / 1000:.3f}:duration={d:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
             f"aformat=channel_layouts=stereo,apad=whole_dur={total:.3f}[a{i}]")
    else:
        a = f"anullsrc=r=48000:cl=stereo,atrim=duration={total:.3f}[a{i}]"
    return v, a


def render_picture_and_dialogue(e: Edit, cuts: list[dict], out: Path) -> tuple[Path, list[int]]:
    """Joins clips (video + their own audio). Returns the file and each clip's start on the timeline (ms)."""
    args, chains, durs = [], [], []
    for i, (c, cut) in enumerate(zip(e.clips, cuts)):
        args += ["-i", c.path]
        v, a = _clip_chain(i, c, cut, e, ffmpeg.probe(c.path).has_audio)
        chains += [v, a]
        durs.append(cut["out_ms"] - cut["in_ms"] + c.hold_after_ms)
    starts, cur_v, cur_a, t = [0], "[v0]", "[a0]", durs[0]
    for i in range(1, len(e.clips)):
        c = e.clips[i]
        if c.transition == "fade" and c.transition_ms > 0:
            td = min(c.transition_ms, durs[i - 1] // 2, durs[i] // 2)
            off = t - td
            chains.append(f"{cur_v}[v{i}]xfade=transition=fade:duration={td / 1000:.3f}:offset={off / 1000:.3f}[xv{i}]")
            chains.append(f"{cur_a}[a{i}]acrossfade=d={td / 1000:.3f}[xa{i}]")
            starts.append(off)
            t = off + durs[i]
        else:
            chains.append(f"{cur_v}{cur_a}[v{i}][a{i}]concat=n=2:v=1:a=1[cv{i}][xa{i}]")
            chains.append(f"[cv{i}]settb=AVTB[xv{i}]")
            starts.append(t)
            t += durs[i]
        cur_v, cur_a = f"[xv{i}]", f"[xa{i}]"
    ffmpeg.run([*args, "-filter_complex", ";".join(chains), "-map", cur_v, "-map", cur_a,
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(e.fps),
                "-c:a", "pcm_s16le", str(out)])
    return out, starts


def mix_audio(e: Edit, picture: Path, out_wav: Path, work: Path) -> Path:
    """Dialogue bus + room tone bed + music (ducked under dialogue) + SFX, then loudness normalisation."""
    dur = ffmpeg.probe(picture).duration_ms / 1000
    args = ["-i", str(picture)]
    chains = ["[0:a]aformat=channel_layouts=stereo,asplit=2[dlg][key]"]
    mix = ["[dlg]"]
    n = 1
    if e.room_tone:
        args += ["-stream_loop", "-1", "-i", e.room_tone["path"]]
        chains.append(f"[{n}:a]aformat=channel_layouts=stereo,atrim=duration={dur:.3f},volume={e.room_tone.get('db', -30)}dB[rt]")
        mix.append("[rt]")
        n += 1
    if e.music:
        args += ["-stream_loop", "-1", "-i", e.music["path"]]
        fo = e.music.get("fade_out_ms", 1500) / 1000
        chains.append(f"[{n}:a]aformat=channel_layouts=stereo,atrim=duration={dur:.3f},volume={e.music.get('db', -18)}dB,"
                      f"afade=t=out:st={max(0.0, dur - fo):.3f}:d={fo:.3f}[mus]")
        if e.music.get("duck", True):
            chains.append("[mus][key]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[mduck]")
            mix.append("[mduck]")
        else:
            chains.append("[key]anullsink")
            mix.append("[mus]")
        n += 1
    else:
        chains.append("[key]anullsink")
    for j, s in enumerate(e.sfx):
        args += ["-i", s["path"]]
        chains.append(f"[{n}:a]aformat=channel_layouts=stereo,adelay={int(s['at_ms'])}:all=1,volume={s.get('db', 0)}dB[sfx{j}]")
        mix.append(f"[sfx{j}]")
        n += 1
    chains.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=first[pre]")
    pre = work / "premix.wav"
    ffmpeg.run([*args, "-filter_complex", ";".join(chains), "-map", "[pre]", "-ar", "48000", "-c:a", "pcm_s16le", "-t", f"{dur:.3f}", str(pre)])
    return _loudnorm(pre, out_wav, e.loudness_lufs)


def _loudnorm(src: Path, out: Path, lufs: float) -> Path:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(src), "-af", f"loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    j = json.loads(p.stderr[p.stderr.rfind("{"):])
    if j["input_i"] in ("-inf", "inf"):
        ffmpeg.run(["-i", str(src), "-c:a", "pcm_s16le", str(out)])
        return out
    f = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:"
         f"measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    ffmpeg.run(["-i", str(src), "-af", f, "-ar", "48000", "-c:a", "pcm_s16le", str(out)])
    return out


def timeline_subtitles(e: Edit, cuts: list[dict], starts: list[int]) -> list[subs.Line]:
    """Clip-relative subtitle times -> timeline times, dropping lines that were trimmed away."""
    out = []
    for c, cut, st in zip(e.clips, cuts, starts):
        shift = cut["in_ms"] - c.in_ms
        for s in c.subtitles:
            a, b = s["start_ms"] - shift, s["end_ms"] - shift
            if b <= 0 or a >= cut["out_ms"] - cut["in_ms"] + c.hold_after_ms:
                continue
            out.append(subs.Line(st + max(0, a), st + b, s["text"], s.get("speaker")))
    return out


def assemble(edit: dict | Edit, out_dir: Path, work: Path) -> dict:
    """Builds master_clean.mp4 (no burned subtitles), master_subs.mp4 (if enabled) and the timeline JSON."""
    e = edit if isinstance(edit, Edit) else Edit.from_dict(edit)
    out_dir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    cuts = resolve_cuts(e, work)
    pic, starts = render_picture_and_dialogue(e, cuts, work / "picture.mkv")
    audio = mix_audio(e, pic, work / "mix.wav", work)
    clean = out_dir / f"{e.episode}_master_clean.mp4"
    ffmpeg.run(["-i", str(pic), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", "-shortest", str(clean)])
    lines = timeline_subtitles(e, cuts, starts)
    res = {"master_clean": str(clean), "cuts": cuts, "starts_ms": starts, "subtitles": [l.__dict__ for l in lines]}
    if e.subtitles and lines:
        ass = subs.write_ass(lines, "landscape", work / "landscape.ass")
        res["master_subs"] = str(burn_subtitles(clean, ass, out_dir / f"{e.episode}_master_subs.mp4"))
    (out_dir / f"{e.episode}_timeline.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def burn_subtitles(video: Path, ass: Path, out: Path, font_dir: str | None = None) -> Path:
    fd = font_dir or subs.load_config()["font_dir"]
    esc = str(ass).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    ffmpeg.run(["-i", str(video), "-vf", f"subtitles='{esc}':fontsdir='{fd}'", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(out)])
    return out
