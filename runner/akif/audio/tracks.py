"""Non-destructive multitrack audio model (R-220..R-224).

Honesty rules:
- A provider that returns one mixed file gives ORIGINAL_MIX with source MIXED_AUDIO and nothing else.
  Character tracks are never invented from it; only a separator (optional, R-223) can derive SEPARATED_STEM.
- Volume change of one character on MIXED_AUDIO can only be a window gain: it also changes the background
  under that line, and the plan says so.
"""
from __future__ import annotations

import copy
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from akif.regen import ffmpeg

ROOT = Path(__file__).resolve().parents[3]
SOURCES = {"MIXED_AUDIO", "ISOLATED", "SEPARATED_STEM", "REPLACEMENT", "UPLOAD", "ROOM_TONE_BUILT", "LIBRARY"}


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "audio.yaml").read_text(encoding="utf-8"))


def track_for(character: dict, episode_order: list[str], cfg: dict) -> str:
    """character: {code, scope}. episode_order: episode character ids in order of first line."""
    code = character.get("code")
    if character.get("scope", "PERMANENT") == "PERMANENT":
        return cfg["character_tracks"].get(code, "OTHER_CHARACTERS")
    cid = character.get("id", code)
    if cid in episode_order:
        i = episode_order.index(cid)
        if i < len(cfg["customer_tracks"]):
            return cfg["customer_tracks"][i]
    return "OTHER_CHARACTERS"


@dataclass
class Track:
    name: str
    path: str
    source: str
    gain_db: float = 0.0
    offset_ms: int = 0
    muted: bool = False

    def __post_init__(self):
        if self.source not in SOURCES:
            raise ValueError(f"unknown source {self.source}")


@dataclass
class Manifest:
    """Audio of one scene version. original is never modified; edits create a new manifest."""
    version_id: str
    tracks: dict[str, Track] = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)

    @classmethod
    def from_provider(cls, version_id: str, mixed_path: str, stems: dict[str, str] | None = None, cfg: dict | None = None) -> "Manifest":
        cfg = cfg or load_config()
        m = cls(version_id, {"ORIGINAL_MIX": Track("ORIGINAL_MIX", mixed_path, "MIXED_AUDIO")})
        for name, p in (stems or {}).items():   # only when a provider really returns separate stems
            if name not in cfg["tracks"] or name == "ORIGINAL_MIX":
                raise ValueError(f"unknown track {name}")
            m.tracks[name] = Track(name, p, "ISOLATED")
        return m

    @property
    def isolated_dialogue(self) -> list[str]:
        return [n for n, t in self.tracks.items() if n.endswith("_VOICE") or n.startswith("CUSTOMER_") or n == "OTHER_CHARACTERS"]

    @property
    def source_kind(self) -> str:
        return "MIXED_AUDIO" if not self.isolated_dialogue else "MULTITRACK"

    def plan_volume(self, track: str, db: float, window_ms: tuple[int, int] | None = None) -> dict:
        """How a per-character volume change can be done on this manifest."""
        if track in self.tracks and not self.tracks[track].muted:
            return {"method": "track_gain", "track": track, "db": db, "affects_background": False}
        if window_ms is None:
            return {"method": None, "blocked": "needs_line_window", "affects_background": True}
        return {"method": "window_gain", "track": "ORIGINAL_MIX", "db": db, "window_ms": list(window_ms),
                "affects_background": True, "note": "MIXED_AUDIO: background under this line changes too"}

    def with_track(self, name: str, path: str, source: str, note: str = "", **kw) -> "Manifest":
        """Returns a NEW manifest (non-destructive); history keeps what was replaced."""
        new = copy.deepcopy(self)
        prev = new.tracks.get(name)
        new.tracks[name] = Track(name, path, source, **kw)
        new.history.append({"track": name, "replaced": prev.path if prev else None, "by": path, "source": source, "note": note})
        return new

    def restore_original(self) -> "Manifest":
        new = Manifest(self.version_id, {"ORIGINAL_MIX": copy.deepcopy(self.tracks["ORIGINAL_MIX"])}, copy.deepcopy(self.history))
        new.history.append({"track": "*", "restored": "ORIGINAL_MIX"})
        return new

    def to_json(self) -> str:
        return json.dumps({"version_id": self.version_id, "source_kind": self.source_kind,
                           "tracks": {n: t.__dict__ for n, t in self.tracks.items()}, "history": self.history},
                          ensure_ascii=False, sort_keys=True)


def character_history(versions: list[dict], track: str) -> list[dict]:
    """versions: [{id, parent_id, tracks: {name: {path, source}}}] oldest first -> versions where this track changed."""
    out, last = [], None
    for v in versions:
        t = (v.get("tracks") or {}).get(track)
        key = (t or {}).get("path")
        if key != last:
            out.append({"version_id": v["id"], "path": key, "source": (t or {}).get("source")})
            last = key
    return out


def mixdown(m: Manifest, out_wav: Path, use_original_when_no_edits: bool = True) -> Path:
    """Sums active tracks. With only ORIGINAL_MIX the bytes are copied through (no generation loss)."""
    active = [t for t in m.tracks.values() if not t.muted]
    if use_original_when_no_edits and [t.name for t in active] == ["ORIGINAL_MIX"] and active[0].gain_db == 0 and active[0].offset_ms == 0:
        ffmpeg.run(["-i", active[0].path, "-ac", "1", "-ar", str(ffmpeg.SR), "-c:a", "pcm_s16le", str(out_wav)])
        return out_wav
    args, chains = [], []
    for i, t in enumerate(active):
        args += ["-i", t.path]
        chains.append(f"[{i}:a]aresample={ffmpeg.SR},aformat=channel_layouts=mono,adelay={max(0, t.offset_ms)}:all=1,volume={t.gain_db}dB[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(active))) + f"amix=inputs={len(active)}:normalize=0:duration=longest[m]"
    ffmpeg.run([*args, "-filter_complex", ";".join(chains + [mix]), "-map", "[m]", "-c:a", "pcm_s16le", str(out_wav)])
    return out_wav


@dataclass
class QC:
    ok: bool
    issues: list[str]
    metrics: dict


def quality_check(wav: Path, cfg: dict | None = None) -> QC:
    """Automatic audio checks: loudness, true peak, clipping, long silence (R-222)."""
    q = (cfg or load_config())["qc"]
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(wav), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    lufs = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", tail)
    peak = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    metrics = {"integrated_lufs": float(lufs.group(1)) if lufs and lufs.group(1) != "-inf" else None,
               "true_peak_db": float(peak.group(1)) if peak and peak.group(1) != "-inf" else None}
    issues = []
    if metrics["integrated_lufs"] is None:
        issues.append("silent")
    elif abs(metrics["integrated_lufs"] - q["integrated_lufs"]["target"]) > q["integrated_lufs"]["tolerance"]:
        issues.append("loudness_off_target")
    if metrics["true_peak_db"] is not None and metrics["true_peak_db"] > q["true_peak_max_db"]:
        issues.append("true_peak_too_high")
    sr, pcm = ffmpeg.read_pcm(wav)
    import array
    a = array.array("h", pcm)
    full = sum(1 for x in a if x >= 32767 or x <= -32768)
    metrics["clip_ratio"] = full / max(1, len(a))
    if metrics["clip_ratio"] > q["clip_sample_ratio"]:
        issues.append("clipping")
    longest = max((e - s for s, e in ffmpeg.silences_ms(wav, -50, 0.5)), default=0)
    metrics["longest_silence_ms"] = longest
    if longest > q["max_silence_ms"]:
        issues.append("long_silence")
    return QC(not issues, issues, metrics)


def normalize(src: Path, out: Path, lufs: float = -16.0, tp: float = -1.5) -> Path:
    """Two-pass loudnorm (measured, then linear) so speech dynamics are not pumped."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(src), "-af", f"loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    j = json.loads(p.stderr[p.stderr.rfind("{"):])
    f = (f"loudnorm=I={lufs}:TP={tp}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
         f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    ffmpeg.run(["-i", str(src), "-af", f, "-ar", str(ffmpeg.SR), "-c:a", "pcm_s16le", str(out)])
    return out
