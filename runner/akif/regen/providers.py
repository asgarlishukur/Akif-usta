"""Provider-independent interfaces for audio correction (R-181, R-190).

Nothing here talks to a paid service. Real providers are added later behind the same interfaces, each with an
`estimate()` that returns the maximum price (or None = UNKNOWN) and only after the owner approves them.
Status of every capability comes from config/regen.yaml; an UNVERIFIED capability is never used automatically.
"""
from __future__ import annotations

import importlib.util
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import yaml

from . import ffmpeg


@dataclass
class Estimate:
    unit: str | None              # "AZN" | "CREDIT" | None (free)
    max_amount: float | None      # None = UNKNOWN price
    paid: bool

    @property
    def price_status(self) -> str:
        if not self.paid:
            return "FREE"
        return "UNKNOWN" if self.max_amount is None else "KNOWN"


@dataclass
class TakeRequest:
    text: str
    character_id: str
    target_ms: int                # duration of the line being replaced
    language: str = "az"          # natural Baku Azerbaijani; never Turkish pronunciation
    emotion: str | None = None
    direction: str | None = None  # up | down
    tempo: float | None = None
    voice_ref_asset_ids: list[str] = field(default_factory=list)
    instruction: str | None = None


class AudioProvider(Protocol):
    name: str
    capability: str               # key in regen.yaml capabilities
    simulated: bool               # True = test double, never used for production output

    def estimate(self, req: TakeRequest) -> Estimate: ...
    def synthesize(self, req: TakeRequest, out_dir: Path) -> Path: ...


class Separator(Protocol):
    name: str

    def available(self) -> bool: ...
    def separate(self, mixed: Path, out_dir: Path) -> dict[str, Path]: ...   # {"vocals": path, "background": path}


class ProviderMissing(RuntimeError):
    """No verified provider can do this; the caller reports it, it never falls back to a guess."""


class MockAudioProvider:
    """Free test double: a tone with the requested length. Marked simulated; the executor refuses it in production."""
    name = "mock-audio"
    capability = "audio_tts"
    simulated = True

    def __init__(self, freq: int = 330):
        self.freq = freq
        self.calls = 0

    def estimate(self, req: TakeRequest) -> Estimate:
        return Estimate(None, 0.0, paid=False)

    def synthesize(self, req: TakeRequest, out_dir: Path) -> Path:
        self.calls += 1
        out = out_dir / f"mock_take_{self.calls}.wav"
        ffmpeg.run(["-f", "lavfi", "-i", f"sine=frequency={self.freq}:sample_rate={ffmpeg.SR}:duration={req.target_ms / 1000:.3f}",
                    "-af", "volume=-12dB", "-ac", "1", "-c:a", "pcm_s16le", str(out)])
        return out


class NullSeparator:
    name = "none"

    def available(self) -> bool:
        return False

    def separate(self, mixed: Path, out_dir: Path) -> dict[str, Path]:
        raise ProviderMissing("no dialogue separation tool installed")


class DemucsSeparator:
    """Open-source (MIT) source separation. Evaluated, not installed: heavy (PyTorch, ~1-2 GB), CPU-slow on Actions.
    Used only when installed AND regen.yaml marks separation_demucs as VERIFIED after a quality test."""
    name = "demucs"

    def available(self) -> bool:
        return importlib.util.find_spec("demucs") is not None and shutil.which("ffmpeg") is not None

    def separate(self, mixed: Path, out_dir: Path) -> dict[str, Path]:  # pragma: no cover - needs the optional dependency
        import subprocess
        subprocess.run(["python", "-m", "demucs", "--two-stems=vocals", "-o", str(out_dir), str(mixed)], check=True)
        base = out_dir / "htdemucs" / mixed.stem
        return {"vocals": base / "vocals.wav", "background": base / "no_vocals.wav"}


@dataclass
class Registry:
    capabilities: dict
    limits: dict
    audio: dict[str, AudioProvider] = field(default_factory=dict)
    separator: Separator = field(default_factory=NullSeparator)
    allow_simulated: bool = False         # tests only

    @classmethod
    def from_yaml(cls, path: str | Path, **kw) -> "Registry":
        c = yaml.safe_load(Path(path).read_text())
        return cls(c["capabilities"], c["limits"], **kw)

    def status(self, cap: str) -> str:
        return self.capabilities.get(cap, {}).get("status", "UNAVAILABLE")

    def audio_provider(self) -> AudioProvider:
        for p in self.audio.values():
            if p.simulated and not self.allow_simulated:
                continue
            if p.simulated or self.status(p.capability) == "VERIFIED":
                return p
        raise ProviderMissing("no verified audio-generation provider (audio_tts is not connected)")

    def usable_separator(self) -> Separator | None:
        if self.status("separation_demucs") == "VERIFIED" and self.separator.available():
            return self.separator
        return None
