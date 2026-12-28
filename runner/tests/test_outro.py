"""Signature outro: iris timing, approval gate, automatic adding to an episode."""
import copy
import math
import subprocess
from pathlib import Path

import pytest

from akif import outro
from akif.regen.ffmpeg import MediaError, available, run

REPO = outro.load(Path(__file__).resolve().parents[2] / "series" / "akif-usta" / "outro.yaml")
# The iris tools stay tested with their own config: the outro in use may have no iris.
TRACK = [[3.21, 0.308, 0.235], [3.63, 0.32, 0.24], [3.87, 0.376, 0.205], [4.12, 0.425, 0.185], [4.45, 0.464, 0.215],
         [4.79, 0.474, 0.295], [5.12, 0.477, 0.33], [5.46, 0.485, 0.35], [5.75, 0.495, 0.365], [5.96, 0.498, 0.37]]
CFG = {"id": "OUTRO_TEST", "status": "PENDING", "fps": 24, "segments": [{"start": 0.0, "end": 3.2083}, {"start": 3.2083, "end": 6.0}],
       "iris": {"approach": [3.75, 5.1], "shut": [4.95, 6.3], "radius": 0.45, "feather_px": 5}, "click_at": 5.9, "loudness_lufs": -14,
       "aspects": {"16:9": {"size": [1920, 1080], "face_track": TRACK}, "9:16": {"size": [1080, 1920], "radius": 0.52, "face_track": TRACK}},
       "masters": {}}
pytestmark = pytest.mark.skipif(not available(), reason="ffmpeg missing")


def clip(path, size, seconds):
    run(["-f", "lavfi", "-i", f"color=white:s={size}:r=24:d={seconds}", "-f", "lavfi", "-i", f"sine=440:d={seconds}",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)])
    return path


def frame(path, t):
    """Grey 64x64 picture at time t."""
    return subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-vf", "scale=64:64,format=gray",
                           "-f", "rawvideo", "-"], capture_output=True, check=True).stdout


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    d = tmp_path_factory.mktemp("outro")
    cfg = copy.deepcopy(CFG)
    cfg["aspects"] = {"16:9": {"size": [320, 180], "face_track": [[3, 0.5, 0.45]]},
                      "9:16": {"size": [180, 320], "face_track": [[3, 0.6, 0.45]], "crop_x": [0.4, 0.6]}}
    raw = clip(d / "raw.mp4", "640x360", 6)
    cfg["masters"] = {}
    for a in cfg["aspects"]:
        f = outro.build(cfg, raw, d / f"o{a[0]}.mp4", a)
        cfg["masters"][a] = {"file": f.name, "sha256": outro.content_hash(f)}
    cfg["status"] = "APPROVED"
    return d, cfg, raw


@pytest.mark.parametrize("aspect", ["16:9", "9:16"])
def test_iris_closes_around_the_face_and_ends_black(made, aspect):
    d, cfg, _ = made
    f, i = d / cfg["masters"][aspect]["file"], cfg["iris"]
    assert abs(outro._info(f)["duration"] - outro.length(cfg)) < 0.06
    face = int(0.45 * 64) * 64 + 32
    before, held, after = frame(f, i["approach"][0] - 0.1), frame(f, 5.0), frame(f, outro.shut_at(cfg, aspect) + 0.05)
    assert min(before) > 200
    assert held[face] > 200 and held[0] < 30 and held[-1] < 30
    assert max(after) < 30


def test_repo_outro_is_blocked_until_the_owner_approves(made):
    if REPO["status"] == "APPROVED":
        assert set(REPO["masters"]) == {"16:9", "9:16"}
        return
    with pytest.raises(outro.OutroBlocked, match="not APPROVED"):
        outro.append(REPO, made[0], made[2], made[0] / "x.mp4")


def test_append_picks_shape_and_never_adds_twice(made):
    d, cfg, _ = made
    for size in ("640x360", "360x640"):
        ep = clip(d / f"ep{size}.mp4", size, 2)
        out = outro.append(cfg, d, ep, d / f"final{size}.mp4")
        got = outro._info(out)
        assert f"{got['w']}x{got['h']}" == size and abs(got["duration"] - 2 - outro.length(cfg)) < 0.15
        assert min(frame(out, 1.5)) > 200 and max(frame(out, 2 + outro.shut_at(cfg, "16:9") + 0.05)) < 30
        with pytest.raises(outro.OutroBlocked, match="already"):
            outro.append(cfg, d, out, d / "twice.mp4")


def test_changed_master_is_refused(made):
    d, cfg, raw = made
    bad = copy.deepcopy(cfg)
    bad["masters"]["16:9"]["sha256"] = "0" * 64
    with pytest.raises(outro.OutroBlocked, match="approved"):
        outro.append(bad, d, raw, d / "x.mp4")


def test_short_raw_clip_is_refused(made):
    d, cfg, _ = made
    with pytest.raises(MediaError, match="shorter"):
        outro.build({**cfg, "status": "PENDING"}, clip(d / "short.mp4", "320x180", 3), d / "y.mp4", "16:9")


@pytest.mark.parametrize("aspect", ["16:9", "9:16"])
def test_iris_never_steps_or_stops(aspect):
    """Every frame of the closing is smaller than the one before, and the speed changes gradually."""
    plan = outro.iris_plan(CFG, aspect, CFG["aspects"][aspect]["face_track"])
    fps, t0 = CFG["fps"], CFG["iris"]["approach"][0]
    r = [p[2] for p in plan]
    first, last = int(t0 * fps) + 3, next(i for i, x in enumerate(r) if x <= 0)
    steps = [r[i] - r[i + 1] for i in range(first, last)]
    assert outro.shut_at(CFG, aspect) < CFG["click_at"] and min(steps) > 2          # always moving, by more than two pixels a frame
    jumps = [abs(b - a) for a, b in zip(steps, steps[1:])]
    assert max(jumps) < 0.35 * max(steps)


def test_mask_edge_is_soft_and_subpixel():
    row = lambda r: outro.mask_frame(100, 60, 50, 30, r, 3)[30 * 100:31 * 100]
    a, b = row(20.0), row(20.25)
    assert a[50] == 255 and a[0] == 0 and len(set(a)) > 4      # not a hard black-and-white edge
    assert sum(b) > sum(a)                                     # a quarter pixel already changes the picture
    assert a == a[::-1]


def test_iris_follows_the_face():
    track = [[3.0, 0.4, 0.5], [4.5, 0.5, 0.48], [6.0, 0.55, 0.47]]
    plan = outro.iris_plan(CFG, "16:9", track)
    xs = [p[0] / 1920 for p in plan[72:]]
    assert xs[0] == pytest.approx(0.4) and xs[36] == pytest.approx(0.5) and xs[-1] == pytest.approx(0.55, abs=0.01)
    assert all(0 <= b - a < 0.01 for a, b in zip(xs, xs[1:]))


def test_every_rendered_frame_closes_further(made):
    """Reads the finished file back: no repeated or skipped circle between two neighbouring frames."""
    d, cfg, _ = made
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(d / cfg["masters"]["16:9"]["file"]), "-vf", "format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    size = 320 * 180
    light = [sum(raw[i:i + size]) for i in range(0, len(raw), size)]
    assert len(light) == round(outro.length(cfg) * cfg["fps"])
    first, last = int(4.3 * cfg["fps"]), int(outro.shut_at(cfg, "16:9") * cfg["fps"]) - 2
    want = [math.pi * max(p[2], 0) ** 2 for p in outro.iris_plan(cfg, "16:9", cfg["aspects"]["16:9"]["face_track"])]
    for i in range(first, last):
        assert light[i + 1] < light[i], f"frame {i + 1} repeats"
    mid = int(5.2 * cfg["fps"])                          # whole circle inside the picture: the area follows the plan
    for i in range(mid, last):
        assert light[i] / 255 == pytest.approx(want[i], rel=0.2, abs=60)


def test_vertical_window_glides_to_the_second_speaker(made):
    """crop_x points: the window starts on one side of the first shot and ends on the other, without a jump."""
    d, cfg, _ = made
    raw = d / "halves.mp4"                                   # a white line that stands still in the middle of the raw picture
    run(["-f", "lavfi", "-i", "color=black:s=640x360:r=24:d=6", "-f", "lavfi", "-i", "sine=440:d=6",
         "-vf", "drawbox=x=310:w=20:h=360:color=white:t=fill", "-pix_fmt", "yuv420p", "-shortest", str(raw)])
    moving = copy.deepcopy(cfg)
    moving["aspects"]["9:16"]["crop_x"] = [[[0.0, 0.6], [0.5, 0.6], [1.5, 0.4], [3.0, 0.4]], 0.5]
    out = outro.build({**moving, "status": "PENDING"}, raw, d / "glide.mp4", "9:16")
    rows = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-t", "2", "-vf", "format=gray,crop=180:2:0:20", "-f", "rawvideo", "-"],
                          capture_output=True, check=True).stdout
    bright = [[x for x in range(180) if rows[i + x] > 128] for i in range(0, len(rows), 360)]
    xs = [sum(b) / len(b) for b in bright]                   # centre of the line in every frame
    assert xs[0] < 60 and xs[-1] > 110
    steps = [b - a for a, b in zip(xs, xs[1:])]
    assert -0.6 <= min(steps) and max(steps) <= 9, steps


def test_circle_follows_the_face_inside_a_moving_window(made):
    """The window glides during the last shot: the circle must still sit on the face, not where the window was."""
    d, cfg, _ = made
    raw = d / "white.mp4"
    run(["-f", "lavfi", "-i", "color=white:s=640x360:r=24:d=6", "-f", "lavfi", "-i", "sine=440:d=6", "-pix_fmt", "yuv420p", "-shortest", str(raw)])
    moving = copy.deepcopy(cfg)
    moving["aspects"]["9:16"].update(face_track=[[3.0, 0.5, 0.45]], crop_x=[0.5, [[3.0, 0.4], [4.5, 0.45], [6.0, 0.45]]])
    out = outro.build({**moving, "status": "PENDING"}, raw, d / "follow.mp4", "9:16")
    row = subprocess.run(["ffmpeg", "-v", "error", "-ss", "5.5", "-i", str(out), "-frames:v", "1", "-vf", "format=gray,crop=180:2:0:144",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout[:180]
    lit = [x for x in range(180) if row[x] > 128]
    face = 90 + (0.5 - 0.45) * 640 * 320 / 360               # the face is right of the window's centre
    assert abs((lit[0] + lit[-1]) / 2 - face) < 3


@pytest.mark.parametrize("aspect", ["16:9", "9:16"])
def test_outro_without_iris_runs_live_to_the_end(made, aspect):
    """One shot, no iris: the last frame is still the full picture and no face track is needed."""
    d, cfg, raw = made
    plain = {k: v for k, v in cfg.items() if k != "iris"} | {"segments": [{"start": 0.0, "end": 6.0}]}
    plain["aspects"] = {"16:9": {"size": [320, 180]}, "9:16": {"size": [180, 320], "crop_x": [[[0.0, 0.5], [6.0, 0.45]]]}}
    out = outro.build({**plain, "status": "PENDING"}, raw, d / f"plain{aspect[0]}.mp4", aspect)
    assert abs(outro._info(out)["duration"] - 6) < 0.06
    assert min(frame(out, 5.9)) > 200


def test_approved_outro_is_locked_and_files_are_never_overwritten(tmp_path):
    out = tmp_path / "OUTRO_TEST_16x9.mp4"
    with pytest.raises(outro.OutroBlocked, match="locked"):
        outro.build({**CFG, "status": "APPROVED"}, "raw.mp4", out, "16:9")
    out.write_bytes(b"master")
    with pytest.raises(outro.OutroBlocked, match="never overwritten"):
        outro.build(CFG, "raw.mp4", out, "16:9")
    assert out.read_bytes() == b"master"


def test_append_never_writes_over_a_master(made, tmp_path):
    raw, ep = made[0], tmp_path / "ep.mp4"
    clip(ep, "640x360", 1)
    out = tmp_path / "OUTRO_TEST_16x9.mp4"
    out.write_bytes(b"master")
    with pytest.raises(outro.OutroBlocked, match="masters folder"):
        outro.append({**CFG, "status": "APPROVED"}, tmp_path, ep, out)
    assert out.read_bytes() == b"master"


def test_origin_label_from_the_storage_does_not_matter_but_other_media_does(made):
    d, cfg, raw = made
    f = d / cfg["masters"]["16:9"]["file"]
    b = f.read_bytes()
    labelled = d / "labelled.mp4"                       # an extra box, like the origin label the storage writes
    labelled.write_bytes(b + (24).to_bytes(4, "big") + b"uuid" + b"\1" * 16)
    assert outro.content_hash(labelled) == cfg["masters"]["16:9"]["sha256"] != outro.content_hash(raw)


def test_repo_masters_name_both_shapes():
    if REPO["status"] == "APPROVED":
        assert all(len(m["sha256"]) == 64 and m["file"].endswith(".mp4") for m in REPO["masters"].values())
