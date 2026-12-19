"""Local, free command line for one audio-only line replacement (no Control Worker, no network).

python -m akif.regen.cli --video scene.mp4 --take new_line.wav --segments '[[0,2300,"A"],[2600,4540,"B"],[4860,5550,"A"]]' --replace 1 --out out/
Prints a JSON report: video stream hash before/after, bit-identical check outside the window, lip-sync timing.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from . import ffmpeg
from .replace import CorrectionBlocked, Seg, replace_dialogue


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--take", required=True)
    ap.add_argument("--segments", required=True, help='JSON list of [start_ms, end_ms, character]')
    ap.add_argument("--replace", type=int, required=True, help="index of the line to replace")
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=str(Path(__file__).resolve().parents[3] / "config" / "regen.yaml"))
    a = ap.parse_args()
    segs = [Seg(i, c, s, e) for i, (s, e, c) in enumerate(json.loads(a.segments))]
    limits = yaml.safe_load(Path(a.config).read_text())["limits"]
    out = Path(a.out)
    try:
        res = replace_dialogue(Path(a.video), segs, {a.replace: Path(a.take)}, out, limits)
    except CorrectionBlocked as e:
        print(json.dumps({"status": "blocked", "reason": e.code, "alternatives": e.alternatives, "detail": e.detail}, default=str, indent=1))
        return 2
    report = {"status": "ok", "preview": str(res.video), "video_hash_before": ffmpeg.video_stream_hash(a.video),
              "video_hash_after": ffmpeg.video_stream_hash(res.video) if res.video else None, **res.report}
    print(json.dumps(report, default=str, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
