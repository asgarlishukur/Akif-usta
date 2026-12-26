"""Gateway-compatible adapter. Same Provider protocol as every other provider, always zero cost, off by default."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable

from ..gateway import PollResult

NAME = "local_animation"
ESTIMATE = {"est_azn": 0.0, "est_credits": 0.0}


class ProviderDisabled(RuntimeError):
    pass


class LocalAnimationProvider:
    name = NAME

    def __init__(self, config: dict, render: Callable[..., dict], *, root: Path, models: Path, rhubarb: str, out_dir: Path):
        self.enabled = config.get("enabled") is True
        self.config, self._render = config, render
        self.root, self.models, self.rhubarb, self.out_dir = Path(root), Path(models), rhubarb, Path(out_dir)

    def _need_enabled(self) -> None:
        if not self.enabled:
            raise ProviderDisabled("local_animation is disabled in config/local_animation.yaml")

    def submit(self, params: dict) -> str:
        """No external request: the id is the content hash of the job, so a repeated job is the same job."""
        self._need_enabled()
        raw = json.dumps(params, sort_keys=True, ensure_ascii=False)
        rid = hashlib.sha256(raw.encode()).hexdigest()[:32]
        self.out_dir.mkdir(parents=True, exist_ok=True)
        (self.out_dir / f"{rid}.json").write_text(raw)
        return rid

    def poll(self, request_id: str) -> PollResult:
        self._need_enabled()
        job, out = self.out_dir / f"{request_id}.json", self.out_dir / f"{request_id}.mp4"
        zero = {"AZN": 0.0, "CREDIT": 0.0}
        if out.exists():
            return PollResult("SUCCEEDED", out, zero)
        if not job.exists():
            return PollResult("FAILED", "unknown local job", charged="none")
        tmp = out.with_suffix(".part.mp4")
        try:
            self._render(spec_path=Path(json.loads(job.read_text())["spec"]), root=self.root, models=self.models, rhubarb=self.rhubarb,
                         out=tmp, height=int(self.config.get("height", 1080)), workers=self.config.get("workers"))
        except Exception as e:  # noqa: BLE001 - reported as failed, never handed over to another provider
            tmp.unlink(missing_ok=True)
            return PollResult("FAILED", f"local render: {e}", charged="none")
        tmp.replace(out)
        return PollResult("SUCCEEDED", out, zero)
