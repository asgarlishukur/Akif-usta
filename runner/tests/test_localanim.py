import socket
from pathlib import Path

import pytest
import yaml

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
pytest.importorskip("scipy")

from akif.gateway import run_operation  # noqa: E402
from akif.localanim import lipsync, motion, render  # noqa: E402
from akif.localanim.analysis import Analysis, near_mask  # noqa: E402
from akif.localanim.face import EYES, IL, IU, OL, OU, OVAL, RINGS_L, RINGS_U, FaceRig  # noqa: E402
from akif.localanim.provider import ESTIMATE, LocalAnimationProvider, ProviderDisabled  # noqa: E402
from akif.localanim.scene import Scene  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def fake_face():
    """A drawn face with landmarks at the right topological places."""
    img = np.full((360, 640, 3), (90, 110, 90), np.uint8)
    c = np.array([320., 150.])
    cv2.rectangle(img, (230, 270), (410, 360), (120, 60, 40), -1)
    cv2.ellipse(img, (320, 150), (80, 110), 0, 0, 360, (120, 150, 200), -1)
    rng = np.random.default_rng(0)
    a = rng.uniform(0, 2 * np.pi, 478)
    r = np.sqrt(rng.uniform(0, .75, 478))
    p = np.stack([c[0] + 80 * r * np.cos(a), c[1] + 110 * r * np.sin(a)], 1)
    for i, k in enumerate(OVAL):
        t = -np.pi / 2 + 2 * np.pi * i / len(OVAL)
        p[k] = c + [80 * np.cos(t), 110 * np.sin(t)]
    s = np.linspace(-1, 1, 11)
    for ring, sign, w, h in [(IU, -1, 24, 3), (IL, 1, 24, 3), (RINGS_U[0], -1, 25, 5), (RINGS_L[0], 1, 25, 5), (RINGS_U[1], -1, 27, 7),
                             (RINGS_L[1], 1, 27, 7), (OU, -1, 29, 9), (OL, 1, 29, 9)]:
        p[ring] = np.stack([320 + w * s, 210 + sign * h * (1 - s ** 2)], 1)
    q = np.linspace(-1, 1, 9)
    for (U, L, C, I, B), x in zip(EYES, (285, 355)):
        p[U] = np.stack([x + 16 * q, 130 - 8 * (1 - q ** 2)], 1)
        p[L] = np.stack([x + 16 * q, 130 + 8 * (1 - q ** 2)], 1)
        p[C[1:-1]] = np.stack([x + 16 * q[1:-1], 130 - 14 * (1 - q[1:-1] ** 2) - 2], 1)
        p[I] = [[x, 130], [x + 5, 130], [x, 125], [x - 5, 130], [x, 135]]
        p[B] = np.stack([np.tile(np.linspace(x - 18, x + 18, 5), 2), np.repeat([104, 109], 5)], 1)
        cv2.ellipse(img, (x, 130), (16, 8), 0, 0, 360, (240, 240, 240), -1)
        cv2.circle(img, (x, 130), 5, (20, 40, 60), -1)
    al = np.zeros((360, 640), np.float32)
    cv2.ellipse(al, (320, 150), (80, 110), 0, 0, 360, 1, -1)
    al[270:, 230:410] = 1
    return img, p.astype(np.float32), al


def test_rest_pose_keeps_the_original_pixels():
    img, p, _ = fake_face()
    r = FaceRig(img, p)
    x0, y0, x1, y1 = r.roi
    d = np.abs(r.render({"mouth": 0}).astype(int) - img[y0:y1, x0:x1])
    assert d.mean() < .3


def test_blink_covers_the_eye_and_leaves_the_rest_alone():
    img, p, _ = fake_face()
    r = FaceRig(img, p)
    a, b = r.render({"mouth": 0}), r.render({"mouth": 0, "lid_l": 0, "lid_r": 0})
    ey = (np.array([285, 130]) - r.roi[:2]).astype(int)
    assert a[ey[1], ey[0] + 9].min() > 200 and b[ey[1], ey[0] + 9].max() < 215
    chin = 240 - r.roi[1]
    assert np.array_equal(a[chin:], b[chin:])


def test_mouth_opens_with_the_open_value():
    img, p, _ = fake_face()
    r = FaceRig(img, p)
    gap = lambda o: np.linalg.norm(r.targets({**motion.NEUTRAL, "open": o})[IU[5]] - r.targets({**motion.NEUTRAL, "open": o})[IL[5]])  # noqa: E731
    assert gap(0) < 1e-3 < gap(.03) < gap(.08)


def test_scene_is_deterministic_and_does_not_touch_the_source():
    img, p, al = fake_face()
    before = img.copy()
    s = Scene(Analysis(img, p, al, np.zeros_like(al)))
    pose = dict(yaw=5., roll=4., breath=.01, zoom=1.1)
    a, b = s.frame({"open": .05, "teeth": 1}, pose, (640, 360)), s.frame({"open": .05, "teeth": 1}, pose, (640, 360))
    assert a.shape == (360, 640, 3) and np.array_equal(a, b) and np.array_equal(img, before)


def test_near_mask_needs_hands():
    img = np.full((200, 200, 3), 120, np.uint8)
    person = np.ones((200, 200), np.float32)
    depth = np.ones((200, 200), np.float32)
    depth[120:170, 60:140] = 3
    skin = np.zeros((200, 200), np.float32)
    assert near_mask(img, depth, person, skin, 40).max() == 0
    skin[130:170, 50:70] = 1
    m = near_mask(img, depth, person, skin, 40)
    assert m[145, 100] > .9 and m[60, 100] < .1


def test_mouth_is_closed_in_silence_even_when_cues_continue():
    env = np.r_[np.ones(24), np.zeros(24)]
    m = lipsync.mouth_track([{"start": 0, "end": 2, "value": "D"}], env, 24)
    assert m["open"][5:18].min() > .06 and m["open"][30:].max() < 1e-3


def test_motion_is_seeded_and_limited():
    sh = {"keys": {"yaw": [[0, 90]], "gaze_x": [[0, 9]]}, "emotions": {"surprised": [[0, 1]]}}
    a, b = (motion.build(sh, 48, 24, np.zeros(48), None, 3) for _ in range(2))
    assert a == b
    assert max(p["yaw"] for _, p in a) <= 13 and max(f["gaze_x"] for f, _ in a) <= 1
    with pytest.raises(ValueError):
        motion.build({"keys": {"nope": [[0, 1]]}}, 4, 24, np.zeros(4), None, 1)


def test_network_is_blocked(monkeypatch):
    for n in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, n, getattr(socket.socket, n), raising=False)
    monkeypatch.setattr(socket, "create_connection", socket.create_connection)
    render.block_network()
    with pytest.raises(render.NetworkBlocked):
        socket.create_connection(("example.com", 443))
    with socket.socket() as s, pytest.raises(render.NetworkBlocked):
        s.connect(("127.0.0.1", 9))


def test_spec_cannot_leave_the_asset_folder(tmp_path):
    with pytest.raises(ValueError):
        render._inside(tmp_path, "../secret.png")


class Ctl:
    def __init__(self):
        self.calls = []

    def call(self, path, body):
        self.calls.append((path, body))
        return {"op_id": "o1", "action": "run"} if path.endswith("begin") else {"ok": True}


def provider(tmp_path, cfg, fn):
    return LocalAnimationProvider(cfg, fn, root=tmp_path, models=tmp_path, rhubarb="x", out_dir=tmp_path / "out")


def test_disabled_in_the_repo_config(tmp_path):
    cfg = yaml.safe_load((REPO / "config/local_animation.yaml").read_text())
    with pytest.raises(ProviderDisabled):
        provider(tmp_path, cfg, lambda **k: {}).submit({"spec": "s"})


def test_gateway_run_costs_nothing_and_renders_once(tmp_path):
    n = []
    p = provider(tmp_path, {"enabled": True}, lambda **k: n.append(1) or k["out"].write_bytes(b"v"))
    for _ in range(2):
        ctl = Ctl()
        r = run_operation(ctl, p, key="k", kind="video", month="2026-12", params={"spec": "s"}, store=lambda o: o.name, **ESTIMATE)
        assert r.action == "done" and r.detail["actual"] == {"AZN": 0.0, "CREDIT": 0.0}
        assert ctl.calls[0][1]["est_azn"] == 0 and ctl.calls[0][1]["est_credits"] == 0
    assert len(n) == 1


def test_failure_stops_without_fallback(tmp_path):
    def boom(**k):
        raise RuntimeError("no face found")
    ctl = Ctl()
    r = run_operation(ctl, provider(tmp_path, {"enabled": True}, boom), key="k", kind="video", month="2026-12",
                      params={"spec": "s"}, store=lambda o: "a", **ESTIMATE)
    assert r.action == "failed"
    assert [c[0] for c in ctl.calls][-1] == "/api/ops/fail" and ctl.calls[-1][1]["charged"] == "none"
