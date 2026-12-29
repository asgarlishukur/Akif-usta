"""Audio-only dialogue replacement (R-166..R-169) and lip-sync checks (R-170..R-172).

Keeps the original video stream (stream copy), every other line, ambience, SFX and music. Only the target
line's time window changes; outside it the samples are bit-identical to the original. Failures are explicit:
the caller gets a code and the alternatives, never a silently degraded result.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import ffmpeg


@dataclass
class Seg:
    idx: int
    character_id: str
    start_ms: int
    end_ms: int
    text: str = ""
    emotion: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "Seg":
        return cls(int(d["idx"]), d["character_id"], int(d["start_ms"]), int(d["end_ms"]), d.get("text", ""), d.get("emotion"))


class CorrectionBlocked(RuntimeError):
    """Clean correction is impossible. `code` maps to a Telegram explanation; alternatives follow the priority list."""

    ALTERNATIVES = {
        "timing_mismatch": ["new_take_matching_duration", "shot_regen", "full_regen"],
        "overlapping_dialogue": ["shot_regen", "full_regen"],
        "source_audio_unavailable": ["shot_regen", "full_regen"],
        "provider_missing": ["replace_segment_upload", "shot_regen", "full_regen"],
    }

    def __init__(self, code: str, detail: dict | None = None):
        super().__init__(code)
        self.code = code
        self.detail = detail or {}
        self.alternatives = self.ALTERNATIVES.get(code, ["shot_regen", "full_regen"])


@dataclass
class Result:
    audio_wav: Path
    video: Path | None
    report: dict = field(default_factory=dict)


def _overlaps(a: Seg, b: Seg) -> bool:
    return a.start_ms < b.end_ms and b.start_ms < a.end_ms


def gaps(segments: list[Seg], duration_ms: int) -> list[tuple[int, int]]:
    out, t = [], 0
    for s in sorted(segments, key=lambda s: s.start_ms):
        if s.start_ms > t:
            out.append((t, s.start_ms))
        t = max(t, s.end_ms)
    if t < duration_ms:
        out.append((t, duration_ms))
    return out


def fit_take(take: Path, target_ms: int, limits: dict, work: Path, tag: str) -> tuple[Path, dict]:
    """Correction priority 1-2: natural delivery first, then only minor timing corrections (never audible stretching)."""
    trimmed = ffmpeg.trim_silence(take, work / f"{tag}_trim.wav")
    d = ffmpeg.probe(trimmed).duration_ms
    rep = {"take_ms": d, "target_ms": target_ms, "tempo": 1.0}
    src = trimmed
    # Shorter by a little: pad (natural pause). Longer: never cut words, only a minor tempo change.
    need_tempo = d > target_ms + 20 or d < target_ms - limits["duration_fit_ms"]
    if need_tempo:
        ratio = d / target_ms
        if abs(ratio - 1) > limits["max_tempo_change"] + 1e-9:
            raise CorrectionBlocked("timing_mismatch", rep)
        src = ffmpeg.atempo(trimmed, work / f"{tag}_tempo.wav", ratio)
        rep["tempo"] = round(ratio, 4)
    return ffmpeg.fit_length(src, work / f"{tag}_fit.wav", target_ms), rep


def _outside_identical(orig: Path, edited: Path, windows: list[tuple[int, int]]) -> bool:
    sr, a = ffmpeg.read_pcm(orig)
    _, b = ffmpeg.read_pcm(edited)
    if len(a) != len(b):
        return False
    keep = bytearray(len(a))
    for s, e in windows:
        i0, i1 = max(0, int(s * sr / 1000)) * 2, min(len(a), int(e * sr / 1000) * 2)
        keep[i0:i1] = b"\x01" * (i1 - i0)
    # compare in chunks outside the edited windows
    i, n = 0, len(a)
    while i < n:
        j = i
        while j < n and keep[j] == 0:
            j += 1
        if a[i:j] != b[i:j]:
            return False
        while j < n and keep[j] == 1:
            j += 1
        i = j
    return True


def lipsync_check(orig_wav: Path, new_wav: Path, seg: Seg, limits: dict, work: Path) -> dict:
    """Audio timing of the new line vs the original line. This is NOT proof of visual lip-sync (R-224):
    equal speech start/end only means the new audio sits where the old audio was."""
    def window(src: Path, name: str) -> Path:
        out = work / name
        ffmpeg.run(["-ss", f"{seg.start_ms / 1000:.3f}", "-to", f"{seg.end_ms / 1000:.3f}", "-i", str(src), "-c:a", "pcm_s16le", str(out)])
        return out
    a = ffmpeg.speech_bounds_ms(window(orig_wav, f"ls_o_{seg.idx}.wav"))
    b = ffmpeg.speech_bounds_ms(window(new_wav, f"ls_n_{seg.idx}.wav"))
    tol = limits["timing_tolerance_ms"]
    if not a or not b:
        return {"ok": False, "reason": "no_speech_detected", "orig": a, "new": b}
    d_on, d_off = b[0] - a[0], b[1] - a[1]
    ok = abs(d_on) <= tol and abs(d_off) <= tol
    # R-224: three different things. Only (1) and (2) are measured here; (3) needs a human or a visual model.
    sync = {
        "duration": {"delta_ms": (b[1] - b[0]) - (a[1] - a[0])},
        "timeline": {"onset_delta_ms": d_on, "offset_delta_ms": d_off, "tolerance_ms": tol, "ok": ok},
        "visual_lipsync": "HUMAN_REVIEW_REQUIRED",
    }
    return {"ok": ok, "onset_delta_ms": d_on, "offset_delta_ms": d_off, "tolerance_ms": tol, "sync": sync,
            "visual_verified": False,
            "next_steps": [] if ok else ["adjust_delivery", "timing_shift", "new_take", "lipsync_local", "shot_regen", "full_regen"]}


def replace_dialogue(video: Path, segments: list[Seg], takes: dict[int, Path], work: Path, limits: dict,
                     audio: Path | None = None, stem_bed: Path | None = None) -> Result:
    """
    video: original scene (its video stream is reused untouched).
    takes: {segment idx: new recording}. audio: original mixed audio if stored separately (else taken from video).
    stem_bed: ambience+music+SFX without dialogue (Mode B or separated); when given, the take is laid on it instead of room tone.
    """
    work.mkdir(parents=True, exist_ok=True)
    by_idx = {s.idx: s for s in segments}
    targets = [by_idx[i] for i in takes]
    others = [s for s in segments if s.idx not in takes]
    if stem_bed is None and any(_overlaps(t, o) for t in targets for o in others if o.character_id != t.character_id):
        raise CorrectionBlocked("overlapping_dialogue")
    src_probe = ffmpeg.probe(video)
    if audio is None and not src_probe.has_audio:
        raise CorrectionBlocked("source_audio_unavailable")
    orig = ffmpeg.to_wav(audio, work / "orig.wav") if audio else ffmpeg.extract_audio(video, work / "orig.wav")
    duration = ffmpeg.probe(orig).duration_ms
    room = None
    if not stem_bed:
        # room tone: a speech-free stretch of the same recording (between lines, or pauses inside them)
        room = ffmpeg.quietest_gap(orig, gaps(segments, duration)) or ffmpeg.quietest_gap(orig, ffmpeg.silences_ms(orig), 200)
    fade = int(limits["crossfade_ms"])
    report: dict = {"segments": {}, "room_tone": room, "method": "stem_bed" if stem_bed else "room_tone_fill"}

    cur = orig
    for t in targets:
        # Mouth movements follow the ORIGINAL line: match its speech onset and length, not just the window.
        win = work / f"orig_win_{t.idx}.wav"
        ffmpeg.run(["-ss", f"{t.start_ms / 1000:.3f}", "-to", f"{t.end_ms / 1000:.3f}", "-i", str(orig), "-c:a", "pcm_s16le", str(win)])
        bounds = ffmpeg.speech_bounds_ms(win) or (0, t.end_ms - t.start_ms)
        speech, rep = fit_take(takes[t.idx], bounds[1] - bounds[0], limits, work, f"s{t.idx}")
        rep["orig_speech_ms"] = list(bounds)
        placed = work / f"s{t.idx}_placed.wav"
        ffmpeg.run(["-i", str(speech), "-af", f"adelay={bounds[0]}:all=1", "-ac", "1", "-ar", str(ffmpeg.SR), "-c:a", "pcm_s16le", str(placed)])
        fitted = ffmpeg.fit_length(placed, work / f"s{t.idx}_window.wav", t.end_ms - t.start_ms)
        # loudness: match the original line's level
        o_db = ffmpeg.mean_volume_db(orig, t.start_ms + bounds[0], t.start_ms + bounds[1])
        n_db = ffmpeg.mean_volume_db(speech)
        if o_db is not None and n_db is not None and abs(o_db - n_db) > limits["loudness_match_db"]:
            fitted = ffmpeg.gain(fitted, work / f"s{t.idx}_gain.wav", max(-12.0, min(12.0, o_db - n_db)))
            rep["gain_db"] = round(o_db - n_db, 2)
        out = work / f"mix_{t.idx}.wav"
        if stem_bed:
            # dialogue-free bed (ambience/SFX/music) for this window + the new line on top, then spliced in
            win = work / f"bed_{t.idx}.wav"
            ffmpeg.run(["-ss", f"{t.start_ms / 1000:.3f}", "-to", f"{t.end_ms / 1000:.3f}", "-i", str(stem_bed),
                        "-ac", "1", "-ar", str(ffmpeg.SR), "-c:a", "pcm_s16le", str(win)])
            combined = work / f"take_on_bed_{t.idx}.wav"
            ffmpeg.run(["-i", str(win), "-i", str(fitted), "-filter_complex", "[0:a][1:a]amix=inputs=2:normalize=0:duration=longest[m]",
                        "-map", "[m]", "-ac", "1", "-ar", str(ffmpeg.SR), "-c:a", "pcm_s16le", str(combined)])
            ffmpeg.splice(cur, ffmpeg.fit_length(combined, work / f"tob_fit_{t.idx}.wav", t.end_ms - t.start_ms), out, t.start_ms, t.end_ms, fade, None)
        else:
            ffmpeg.splice(cur, fitted, out, t.start_ms, t.end_ms, fade, room)
        report["segments"][t.idx] = rep
        cur = out

    windows = [(t.start_ms - fade - 50, t.end_ms + fade + 50) for t in targets]
    report["outside_windows_bit_identical"] = _outside_identical(orig, cur, windows)
    report["lipsync"] = {t.idx: lipsync_check(orig, cur, t, limits, work) for t in targets}
    out_video = None
    if src_probe.has_video:
        out_video = ffmpeg.remux(video, cur, work / "scene_preview.mp4")
        report["video_stream_unchanged"] = ffmpeg.video_stream_hash(video) == ffmpeg.video_stream_hash(out_video)
        report["duration_delta_ms"] = ffmpeg.probe(out_video).duration_ms - src_probe.duration_ms
    if not report["outside_windows_bit_identical"] or report.get("video_stream_unchanged") is False:
        raise CorrectionBlocked("verification_failed", report)   # never silently degrade approved material
    return Result(cur, out_video, report)
