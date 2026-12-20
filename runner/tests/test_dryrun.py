"""Media dry run end to end on synthetic clips (CI). The same pipeline was run on real local footage (report in
project files); this keeps it from breaking."""
import json
from pathlib import Path

import pytest

from akif.regen import ffmpeg

pytestmark = pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")


def test_dryrun_media_pipeline(tmp_path, monkeypatch):
    from akif import dryrun
    from akif.crop import detect
    monkeypatch.setattr(detect, "available", lambda: False)        # no model download in CI
    clips = []
    for i, f in enumerate([220, 440, 330]):
        p = tmp_path / f"c{i}.mp4"
        ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=3", "-f", "lavfi",
                    "-i", f"aevalsrc='if(between(t,0.3,2.5),0.25*sin(2*PI*{f}*t),0)':s=48000:d=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p)])
        clips.append({"id": f"C{i}", "path": str(p), "subtitles": [{"start_ms": 300, "end_ms": 2000, "text": "Ayə, bu nədir?"}]})
    take = tmp_path / "take.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "aevalsrc='if(between(t,0.1,2.3),0.2*sin(2*PI*880*t),0)':s=48000:d=2.5", "-c:a", "pcm_s16le", str(take)])
    scene = {"episode": "T1", "scene": "T1_SC01", "characters": [{"code": "AKIF_USTA", "position": "centre", "speaks": True}],
             "start_state": "a", "end_state": "b", "dialogue": {"line": "Ayə!"}}
    cfg = {"episode": {"id": "T1", "scenes": [scene], "meta": {"n": 1, "title": "Test", "object": "köhnə nasos"}},
           "clips": clips, "correction": {"video": clips[0]["path"], "take": str(take), "segments": [[0, 2900, "AKIF_USTA"]], "replace": 0}}
    r = dryrun.run(cfg, tmp_path / "out")
    st = r["steps"]
    assert st["packages"]["ok"] == 1 and st["footage_receipt"]["clips"] == 3
    assert st["selective_correction"]["video_stream_unchanged"] is True
    assert st["selective_correction"]["visual_lipsync"] == "HUMAN_REVIEW_REQUIRED"
    assert st["assembly"]["qc"]["ok"], st["assembly"]
    assert "wrong_size" not in st["adaptive_crop"]["qc"]["issues"]
    assert st["adaptive_crop"]["warnings"] == ["no_subject_detected_use_manual"]
    assert st["publish_simulation"] == {"first": "failed", "recovered": "WAITING_FOR_MANUAL_PUBLICATION", "duplicate_attempt": "skipped", "simulated": True}
    assert json.loads((tmp_path / "out" / "dryrun_report.json").read_text())["mode"].startswith("DRY RUN")
