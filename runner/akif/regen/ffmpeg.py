"""Free local media operations with FFmpeg (R-168). Audio-only changes never re-encode the video stream."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

SR = 48000  # working sample rate for all intermediate WAV files


class MediaError(RuntimeError):
    pass


def available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def run(args: list[str]) -> str:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise MediaError(p.stderr[-800:])
    return p.stderr


@dataclass
class Probe:
    duration_ms: int
    has_video: bool
    has_audio: bool


def probe(path: str | Path) -> Probe:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise MediaError(f"probe failed: {p.stderr[-300:]}")
    d = json.loads(p.stdout)
    types = [s.get("codec_type") for s in d.get("streams", [])]
    return Probe(int(round(float(d["format"]["duration"]) * 1000)), "video" in types, "audio" in types)


def video_stream_hash(path: str | Path) -> str:
    """sha256 of the encoded video packets (stream copy, no decode): equal hash = untouched frames."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise MediaError(out.stderr[-300:])
    m = re.search(r"SHA256=([0-9a-f]{64})", out.stdout)
    if not m:
        raise MediaError("no video stream hash")
    return m.group(1)


def extract_audio(video: str | Path, out_wav: str | Path) -> Path:
    if not probe(video).has_audio:
        raise MediaError("source has no audio stream")
    run(["-i", str(video), "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out_wav)])
    return Path(out_wav)


def to_wav(src: str | Path, out_wav: str | Path) -> Path:
    run(["-i", str(src), "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out_wav)])
    return Path(out_wav)


def read_pcm(path: str | Path) -> tuple[int, bytes]:
    with wave.open(str(path), "rb") as w:
        return w.getframerate(), w.readframes(w.getnframes())


def trim_silence(src: str | Path, out: str | Path, threshold_db: float = -45) -> Path:
    """Removes leading and trailing silence of a take (natural pauses inside are kept)."""
    f = (f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:start_silence=0,"
         f"areverse,silenceremove=start_periods=1:start_threshold={threshold_db}dB:start_silence=0,areverse")
    run(["-i", str(src), "-af", f, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    return Path(out)


def mean_volume_db(src: str | Path, start_ms: int | None = None, end_ms: int | None = None) -> float | None:
    args = []
    if start_ms is not None:
        args += ["-ss", f"{start_ms / 1000:.3f}"]
    if end_ms is not None:
        args += ["-to", f"{end_ms / 1000:.3f}"]
    err = run([*args, "-i", str(src), "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", err)
    if not m or m.group(1) == "-inf":
        return None
    return float(m.group(1))


def speech_bounds_ms(src: str | Path, threshold_db: float = -40, min_silence: float = 0.05) -> tuple[int, int] | None:
    """First and last non-silent instant (onset/offset of speech) in a file."""
    total = probe(src).duration_ms
    err = run(["-i", str(src), "-af", f"silencedetect=noise={threshold_db}dB:d={min_silence}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    onset = 0.0
    offset = total / 1000
    if starts and starts[0] <= 0.001 and ends:
        onset = ends[0]
    trailing_open = len(starts) > len(ends) or (ends and starts and starts[-1] > ends[-1])
    trailing_to_end = bool(ends) and abs(ends[-1] * 1000 - total) <= 25 and starts and starts[-1] > onset
    if trailing_open or trailing_to_end:
        offset = starts[-1]
    if offset <= onset:
        return None
    return int(onset * 1000), int(offset * 1000)


def silences_ms(src: str | Path, threshold_db: float = -40, min_silence: float = 0.25) -> list[tuple[int, int]]:
    """Speech-free regions (room tone candidates)."""
    total = probe(src).duration_ms
    err = run(["-i", str(src), "-af", f"silencedetect=noise={threshold_db}dB:d={min_silence}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    out = []
    for i, a in enumerate(starts):
        b = ends[i] if i < len(ends) else total / 1000
        out.append((max(0, int(a * 1000)), int(b * 1000)))
    return out


def atempo(src: str | Path, out: str | Path, tempo: float) -> Path:
    run(["-i", str(src), "-af", f"atempo={tempo:.5f}", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    return Path(out)


def fit_length(src: str | Path, out: str | Path, length_ms: int) -> Path:
    """Pads with silence or cuts the tail so the take is exactly length_ms long."""
    run(["-i", str(src), "-af", f"apad=whole_dur={length_ms / 1000:.3f},atrim=end={length_ms / 1000:.3f}",
         "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    return Path(out)


def gain(src: str | Path, out: str | Path, db: float, start_ms: int | None = None, end_ms: int | None = None) -> Path:
    vol = f"volume={db:.2f}dB"
    if start_ms is not None and end_ms is not None:
        vol += f":enable='between(t,{start_ms / 1000:.3f},{end_ms / 1000:.3f})'"
    run(["-i", str(src), "-af", vol, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    return Path(out)


def denoise(src: str | Path, out: str | Path) -> Path:
    run(["-i", str(src), "-af", "afftdn=nf=-25", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    return Path(out)


def quietest_gap(src: str | Path, gaps_ms: list[tuple[int, int]], min_len_ms: int = 300) -> tuple[int, int] | None:
    """Room tone source: the quietest gap between dialogue lines (no speech)."""
    best = None
    for a, b in gaps_ms:
        if b - a < min_len_ms:
            continue
        v = mean_volume_db(src, a, b)
        v = -200.0 if v is None else v
        if best is None or v < best[0]:
            best = (v, a, b)
    return (best[1], best[2]) if best else None


def splice(orig: str | Path, take: str | Path, out: str | Path, start_ms: int, end_ms: int, fade_ms: int,
           room_tone: tuple[int, int] | None) -> Path:
    """
    Replaces [start, end] of `orig` with `take` (already fitted to end-start). Outside the window the original samples
    are copied bit-exactly. Inside, the original is muted (with short fades) and the take is laid over a looped
    room-tone bed taken from a speech-free gap of the same recording (mixed-track case).
    """
    s, e, f = start_ms / 1000, end_ms / 1000, max(fade_ms, 1) / 1000
    length = e - s
    # duck = 1 outside [s-f, e+f], 0 inside [s, e], linear ramps in between
    duck = f"volume='min(1,max(0,max({s:.4f}-t,t-{e:.4f})/{f:.4f}))':eval=frame"
    inputs = ["-i", str(orig), "-i", str(take)]
    layers = f"[0:a]{duck}[base];[1:a]afade=t=in:d={f:.4f},afade=t=out:st={max(0.0, length - f):.4f}:d={f:.4f},adelay={start_ms}:all=1[tk]"
    mixin = "[base][tk]"
    n = 2
    if room_tone:
        a, b = room_tone[0] / 1000, room_tone[1] / 1000
        inputs += ["-i", str(orig)]
        layers += (f";[2:a]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,atrim=0:{length + 2 * f:.4f},"
                   f"afade=t=in:d={f:.4f},afade=t=out:st={length + f:.4f}:d={f:.4f},adelay={max(0, start_ms - fade_ms)}:all=1[rt]")
        mixin += "[rt]"
        n = 3
    graph = f"{layers};{mixin}amix=inputs={n}:normalize=0:duration=first[mix]"
    run([*inputs, "-filter_complex", graph, "-map", "[mix]", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    # The duck expression is evaluated per audio frame: restore the untouched regions sample-exactly.
    _restore_outside(orig, out, start_ms - fade_ms - 50, end_ms + fade_ms + 50)
    return Path(out)


def _restore_outside(orig: str | Path, edited: str | Path, start_ms: int, end_ms: int) -> None:
    sr, a = read_pcm(orig)
    sr2, b = read_pcm(edited)
    if sr != sr2:
        raise MediaError("sample rate mismatch")
    bps = 2
    i0 = max(0, int(start_ms * sr / 1000)) * bps
    i1 = min(len(a), int(end_ms * sr / 1000) * bps)
    n = min(len(a), len(b))
    merged = a[:i0] + b[i0:i1] + a[i1:n]
    with wave.open(str(edited), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(bps)
        w.setframerate(sr)
        w.writeframes(merged)


def add_sfx(orig: str | Path, sfx: str | Path, out: str | Path, at_ms: int, gain_db: float = 0.0) -> Path:
    """Lays a sound effect over the scene audio at `at_ms` (length of the scene unchanged)."""
    run(["-i", str(orig), "-i", str(sfx), "-filter_complex",
         f"[1:a]aformat=sample_rates={SR}:channel_layouts=mono,volume={gain_db:.2f}dB,adelay={max(0, at_ms)}:all=1[fx];[0:a][fx]amix=inputs=2:normalize=0:duration=first[m]",
         "-map", "[m]", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(out)])
    return Path(out)


def remux(video: str | Path, audio: str | Path, out: str | Path) -> Path:
    """New audio on the ORIGINAL video stream (stream copy: frames are not re-encoded)."""
    run(["-i", str(video), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-shortest", "-movflags", "+faststart", str(out)])
    return Path(out)


def trim_video(src: str | Path, out: str | Path, start_ms: int, end_ms: int) -> Path:
    """Frame-accurate trim (DURATION correction). This one re-encodes video by necessity; content is unchanged."""
    run(["-ss", f"{start_ms / 1000:.3f}", "-to", f"{end_ms / 1000:.3f}", "-i", str(src), "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
         "-c:a", "aac", "-b:a", "192k", str(out)])
    return Path(out)


def loudnorm_json(stderr: str) -> dict:
    """Parse the loudnorm print_format=json block; some ffmpeg builds log more lines after it."""
    return json.JSONDecoder().raw_decode(stderr[stderr.rfind("{"):])[0]
