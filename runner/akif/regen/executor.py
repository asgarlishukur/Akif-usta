"""Runs one READY correction claimed from the Control Worker (R-165..R-189).

Implemented (free, local): replace_segment_upload, segment_tempo, gain, denoise, sfx_mix, trim, timing_shift
(restore happens in the Control Worker, no media work).
Provider-dependent (not executable yet): replace_segment_tts, higgsfield_audio_only, lipsync_local, local_video_edit,
shot_regen / full_regen (manual Higgsfield generation by the owner). These fail as BLOCKED with the reason; they are
never retried automatically and never switched to another paid path by themselves.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from . import ffmpeg
from .providers import ProviderMissing, Registry, TakeRequest
from .replace import CorrectionBlocked, Result, Seg, replace_dialogue
from .storage import Storage

PROVIDER_DEPENDENT = {"replace_segment_tts", "higgsfield_audio_only", "lipsync_local", "local_video_edit", "shot_regen", "full_regen"}


def _register(ctl, asset: dict, status: str = "DRAFT") -> str:
    ctl.call("/api/assets/register", {**asset, "status": status})
    return asset["id"]


def execute(ctl, storage: Storage, reg: Registry, correction_id: str, work: Path,
            fetch_upload: Callable[[dict, Path], Path] | None = None) -> dict:
    claim = ctl.call("/api/corrections/claim", {"id": correction_id})
    if claim.get("action") != "run":
        return {"status": claim.get("action"), "state": claim.get("state")}
    c, base = claim["correction"], claim["base"]
    segs = [Seg.from_dict(s) for s in claim["segments"]]
    method, params, limits = c["method"], c["params"], reg.limits
    work = Path(work) / correction_id
    work.mkdir(parents=True, exist_ok=True)
    try:
        if method in PROVIDER_DEPENDENT and not (method == "replace_segment_tts" and reg.allow_simulated):
            raise ProviderMissing(f"{method} needs an external provider or a manual Higgsfield generation")
        video = storage.get(base["video_asset_id"], work) if base.get("video_asset_id") and storage.exists(base["video_asset_id"]) else None
        audio = storage.get(base["audio_asset_id"], work) if base.get("audio_asset_id") and storage.exists(base["audio_asset_id"]) else None
        if video is None:
            raise CorrectionBlocked("source_video_unavailable")
        targets = [s for s in segs if s.idx in c["segment_idx"]]
        new_segments = [dict(s) for s in claim["segments"]]
        new_video_asset = None

        if method in ("replace_segment_upload", "replace_segment_tts"):
            takes: dict[int, Path] = {}
            if method == "replace_segment_upload":
                if not fetch_upload:
                    raise ProviderMissing("upload fetcher not configured")
                rec = fetch_upload(params.get("upload_file") or {}, work)
                if len(targets) != 1:
                    raise CorrectionBlocked("one_recording_per_line", {"lines": [t.idx for t in targets]})
                takes[targets[0].idx] = rec
            else:
                prov = reg.audio_provider()
                for t in targets:
                    takes[t.idx] = prov.synthesize(TakeRequest(t.text, t.character_id, t.end_ms - t.start_ms, emotion=params.get("emotion"),
                                                               direction=params.get("direction"), tempo=params.get("tempo"), instruction=c.get("instruction")), work)
            res = replace_dialogue(video, segs, takes, work, limits, audio=audio)
            for s in new_segments:
                if s["idx"] in takes:
                    s["source"] = "upload" if method == "replace_segment_upload" else "replacement"
        elif method in ("segment_tempo", "timing_shift"):
            orig = ffmpeg.to_wav(audio, work / "orig_src.wav") if audio else ffmpeg.extract_audio(video, work / "orig_src.wav")
            takes = {}
            for t in targets:
                cut = work / f"cut_{t.idx}.wav"
                ffmpeg.run(["-ss", f"{t.start_ms / 1000:.3f}", "-to", f"{t.end_ms / 1000:.3f}", "-i", str(orig), "-c:a", "pcm_s16le", str(cut)])
                if method == "segment_tempo":
                    tempo = float(params.get("tempo", 1.0))
                    if abs(tempo - 1) > limits["max_tempo_change"] + 1e-9:
                        raise CorrectionBlocked("timing_mismatch", {"tempo": tempo})
                    takes[t.idx] = ffmpeg.atempo(cut, work / f"tempo_{t.idx}.wav", tempo)
                else:
                    shift = int(params.get("shift_ms", 0))
                    pad = f"adelay={shift}:all=1" if shift > 0 else f"atrim=start={-shift / 1000:.3f}"
                    takes[t.idx] = work / f"shift_{t.idx}.wav"
                    ffmpeg.run(["-i", str(cut), "-af", pad, "-c:a", "pcm_s16le", str(takes[t.idx])])
            # the new rhythm only has to fit its own window; fit_take pads/cuts silence
            loose = {**limits, "duration_fit_ms": 10 ** 6}
            res = replace_dialogue(video, segs, takes, work, loose, audio=audio)
        elif method in ("gain", "denoise"):
            orig = ffmpeg.to_wav(audio, work / "orig.wav") if audio else ffmpeg.extract_audio(video, work / "orig.wav")
            out = work / "fixed.wav"
            if method == "gain":
                rng = (targets[0].start_ms, targets[-1].end_ms) if targets else (None, None)
                ffmpeg.gain(orig, out, float(params.get("gain_db", 3)), *rng)
            else:
                ffmpeg.denoise(orig, out)
            preview = ffmpeg.remux(video, out, work / "scene_preview.mp4")
            res_report = {"video_stream_unchanged": ffmpeg.video_stream_hash(video) == ffmpeg.video_stream_hash(preview)}
            res = Result(out, preview, res_report)
        elif method == "sfx_mix":
            orig = ffmpeg.to_wav(audio, work / "orig.wav") if audio else ffmpeg.extract_audio(video, work / "orig.wav")
            if not storage.exists(params.get("sfx_asset_id", "")):
                raise CorrectionBlocked("needs_sfx_file")
            sfx = storage.get(params["sfx_asset_id"], work)
            out = work / "fixed.wav"
            ffmpeg.add_sfx(orig, sfx, out, int(params.get("at_ms", 0)), float(params.get("gain_db", 0)))
            preview = ffmpeg.remux(video, out, work / "scene_preview.mp4")
            res = Result(out, preview, {"video_stream_unchanged": ffmpeg.video_stream_hash(video) == ffmpeg.video_stream_hash(preview)})
        elif method == "trim":
            p = ffmpeg.probe(video)
            start = int(params.get("trim_start_ms", 0))
            end = p.duration_ms - int(params.get("trim_end_ms", 0))
            if end - start < 500:
                raise CorrectionBlocked("too_short")
            vid = ffmpeg.trim_video(video, work / "trimmed.mp4", start, end)
            new_video_asset = _register(ctl, storage.put(vid, "video"))
            aud = ffmpeg.extract_audio(vid, work / "trimmed.wav")
            res = Result(aud, vid, {"trim": [start, end], "video_reencoded": True})
            new_segments = [{**s, "start_ms": max(0, s["start_ms"] - start), "end_ms": min(end, s["end_ms"]) - start}
                            for s in new_segments if s["end_ms"] > start and s["start_ms"] < end]
        else:
            raise CorrectionBlocked("unsupported_method", {"method": method})

        audio_asset = _register(ctl, storage.put(res.audio_wav, "audio"))
        lips_ok = all(v.get("ok", True) for v in (res.report.get("lipsync") or {}).values())
        has_lines = bool(res.report.get("lipsync"))
        label = f"{c['kind'].lower()} correction" + ("" if lips_ok else " (audio timing check failed: listen before approving)")
        if has_lines:  # R-224: audio timing passing is never reported as visual lip-sync
            label += " · lip-sync: human review"
            res.report["visual_lipsync"] = "HUMAN_REVIEW_REQUIRED"
        version = {"label": label, "audio_asset_id": audio_asset,
                   "duration_ms": ffmpeg.probe(res.video).duration_ms if res.video else base.get("duration_ms"),
                   "tracks": [{"track": "mixed", "asset_id": audio_asset, "source": "replacement"}],
                   "segments": new_segments, "params": {"method": method, "report": res.report}, "credits": 0, "azn": 0}
        if new_video_asset:
            version["video_asset_id"] = new_video_asset
        done = ctl.call("/api/corrections/complete", {"id": correction_id, "version": version})
        try:  # Telegram must never stop the workflow
            ctl.call("/api/telegram/scene-card", {"version_id": done["version_id"]})
        except Exception:  # noqa: BLE001
            pass
        return {"status": "review", "version_id": done["version_id"], "report": res.report}
    except CorrectionBlocked as e:
        ctl.call("/api/corrections/fail", {"id": correction_id, "error": e.code, "blocked": True})
        return {"status": "blocked", "reason": e.code, "alternatives": e.alternatives, "detail": e.detail}
    except ProviderMissing as e:
        ctl.call("/api/corrections/fail", {"id": correction_id, "error": "provider_missing", "blocked": True})
        return {"status": "blocked", "reason": "provider_missing", "detail": str(e)}
    except Exception as e:  # noqa: BLE001 - recorded, never retried automatically
        ctl.call("/api/corrections/fail", {"id": correction_id, "error": f"error: {e}"[:300]})
        return {"status": "failed", "error": str(e)}
