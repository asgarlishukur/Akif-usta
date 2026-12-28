"""Signature outro: iris timing, approval gate, automatic adding to an episode."""
import copy
import hashlib
import subprocess
from pathlib import Path

import pytest

from akif import outro
from akif.regen.ffmpeg import MediaError, available, run

CFG = outro.load(Path(__file__).resolve().parents[2] / "series" / "akif-usta" / "outro.yaml")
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
    cfg["aspects"] = {"16:9": {"size": [320, 180], "face": [0.5, 0.45]},
                      "9:16": {"size": [180, 320], "face": [0.6, 0.45], "crop_x": [0.4, 0.6]}}
    raw = clip(d / "raw.mp4", "640x360", 6)
    cfg["masters"] = {}
    for a in cfg["aspects"]:
        f = outro.build(cfg, raw, d / f"o{a[0]}.mp4", a)
        cfg["masters"][a] = {"file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    cfg["status"] = "APPROVED"
    return d, cfg, raw


@pytest.mark.parametrize("aspect", ["16:9", "9:16"])
def test_iris_closes_around_the_face_and_ends_black(made, aspect):
    d, cfg, _ = made
    f, i = d / cfg["masters"][aspect]["file"], cfg["iris"]
    assert abs(outro._info(f)["duration"] - outro.length(cfg)) < 0.06
    face = int(0.45 * 64) * 64 + 32
    before, held, after = frame(f, i["start"] - 0.1), frame(f, (i["catch"] + i["hold"]) / 2), frame(f, i["close"] + 0.05)
    assert min(before) > 200
    assert held[face] > 200 and held[0] < 30 and held[-1] < 30
    assert max(after) < 30


def test_repo_outro_is_blocked_until_the_owner_approves(made):
    if CFG["status"] == "APPROVED":
        assert set(CFG["masters"]) == {"16:9", "9:16"}
        return
    with pytest.raises(outro.OutroBlocked, match="not APPROVED"):
        outro.append(CFG, made[0], made[2], made[0] / "x.mp4")


def test_append_picks_shape_and_never_adds_twice(made):
    d, cfg, _ = made
    for size in ("640x360", "360x640"):
        ep = clip(d / f"ep{size}.mp4", size, 2)
        out = outro.append(cfg, d, ep, d / f"final{size}.mp4")
        got = outro._info(out)
        assert f"{got['w']}x{got['h']}" == size and abs(got["duration"] - 2 - outro.length(cfg)) < 0.15
        assert min(frame(out, 1.5)) > 200 and max(frame(out, 2 + cfg["iris"]["close"] + 0.05)) < 30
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
        outro.build(cfg, clip(d / "short.mp4", "320x180", 3), d / "y.mp4", "16:9")
