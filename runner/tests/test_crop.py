"""Smart Adaptive Crop: planner logic (pure) + FFmpeg render on a synthetic 16:9 clip."""
from pathlib import Path

import pytest

from akif.crop import plan as P
from akif.crop.detect import Track, map_tracks, track
from akif.regen import ffmpeg

CFG = P.load_config()
W, H = 1280, 720
FACE = 160


def still(x, dur=10000, step=250):
    return [(t, (x, 200, FACE, FACE)) for t in range(0, dur + 1, step)]


def test_active_speaker_with_hold_no_ping_pong():
    subj = {"AKIF": still(250), "SEYMUR": still(900)}
    # Seymur interjects for 300 ms inside Akif's line: too short to switch
    dlg = [(0, 3000, "AKIF"), (3000, 3300, "SEYMUR"), (3300, 6000, "AKIF"), (6000, 10000, "SEYMUR")]
    p = P.plan((W, H), 10000, subj, dlg, cfg=CFG)
    assert set(p.focus[:60]) == {"AKIF"}
    assert p.focus[70] == "SEYMUR"
    switches = sum(1 for i in range(1, len(p.focus)) if p.focus[i] != p.focus[i - 1])
    assert switches == 1
    # Akif's face fully inside the 9:16 window, biased left of the right-side Shorts buttons
    x, cw, mode = p.at(1000)
    assert mode == "A" and abs(cw - H * 9 / 16) < 1
    assert x <= 250 and 250 + FACE <= x + cw * (1 - CFG["safe_zone"]["right"]) + 1
    assert P.check(p) == []


def test_reaction_beats_speaker_and_static_when_nobody_moves():
    subj = {"AKIF": still(250), "SEYMUR": still(900)}
    p = P.plan((W, H), 6000, subj, [(0, 6000, "AKIF")], reactions=[(3000, 5000, "SEYMUR")], cfg=CFG)
    assert p.focus[35] == "SEYMUR"
    xs = {round(w[0]) for w in p.windows[:25]}
    assert len(xs) == 1                       # locked static crop, no jitter


def test_smooth_follow_limits_speed():
    walk = [(t, (100 + t * 0.08, 200, FACE, FACE)) for t in range(0, 10001, 100)]   # walks 800 px in 10 s
    p = P.plan((W, H), 10000, {"SEYMUR": walk}, [(0, 10000, "SEYMUR")], cfg=CFG)
    vmax = CFG["max_pan_per_s"] * W * CFG["step_ms"] / 1000
    moves = [abs(p.windows[i][0] - p.windows[i - 1][0]) for i in range(1, len(p.windows))]
    assert max(moves) <= vmax + 1e-6
    assert p.windows[-1][0] > p.windows[0][0] + 300                # the camera did follow


def test_two_must_keep_subjects_fall_back_to_wider_mode_never_stretch():
    subj = {"AKIF": still(200)}
    prop = (650, 300, 200, 150)               # the pump in Seymur's hands must stay visible
    p = P.plan((W, H), 4000, subj, [(0, 4000, "AKIF")], must_keep=[(0, 4000, prop)], cfg=CFG)
    modes = {w[2] for w in p.windows}
    assert modes == {"B"} or modes == {"C"}
    assert any(w.startswith("fallback_mode_") for w in p.warnings)
    assert P.check(p, [(0, 4000, prop)]) == []
    for x, cw, mode in p.windows:            # exact aspect per mode
        assert abs(cw - min(W, H * CFG["modes"][mode])) < 1e-6


def test_manual_override_keyframes_and_no_subject_warning():
    p = P.plan((W, H), 3000, {}, override={"mode": "manual", "keyframes": [{"t_ms": 0, "cx": 0.2}, {"t_ms": 2000, "cx": 0.8}]}, cfg=CFG)
    assert p.at(0)[0] < p.at(1000)[0] < p.at(2000)[0]
    assert "manual_override" in p.warnings
    q = P.plan((W, H), 3000, {}, cfg=CFG)
    assert "no_subject_detected_use_manual" in q.warnings
    md = q.metadata(CFG)
    assert md["master_aspect"] == "1280:720" and md["keyframes"]


def test_tracker_and_left_to_right_mapping():
    samples = [(t, [(100 + t * 0.01, 200, 150, 150, 0.9), (900, 210, 140, 140, 0.95)]) for t in range(0, 2000, 250)]
    trs = track(samples)
    assert len(trs) == 2
    m = map_tracks(trs, ["AKIF", "SEYMUR"])
    assert m["AKIF"][0][1][0] < m["SEYMUR"][0][1][0]


@pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")
def test_render_portrait_modes_a_and_b(tmp_path):
    from akif.crop.render import render
    from akif.assembly.subtitles import Line, write_ass
    src = tmp_path / "m.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=4", "-f", "lavfi", "-i", "sine=f=300:d=4",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)])
    subj = {"AKIF": still(250, 4000), "SEYMUR": still(900, 4000)}
    p = P.plan((W, H), 4000, subj, [(0, 2000, "AKIF"), (2000, 4000, "SEYMUR")],
               must_keep=[(2000, 4000, (300, 300, 120, 100))], cfg=CFG)
    assert {s["mode"] for s in p.segments} >= {"A"}
    ass = write_ass([Line(200, 1800, "Ayə, bu nə işdir?")], "portrait", tmp_path / "p.ass")
    out = render(src, p, tmp_path / "short.mp4", tmp_path / "w", ass=ass)
    from akif.assembly.qc import validate_export
    rep = validate_export(out, {"width": 1080, "height": 1920, "fps": 24, "duration_ms": 4000, "tolerance_ms": 150, "lufs": -18, "lufs_tol": 8})
    assert "wrong_size" not in rep["issues"] and "duration_mismatch" not in rep["issues"], rep
    assert ffmpeg.probe(src).duration_ms == 4000      # master untouched
