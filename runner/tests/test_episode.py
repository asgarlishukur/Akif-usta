"""Episode pipeline: ledger rules, dialogue placement, cut, vertical window, and a free end-to-end run on synthetic clips."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from akif.episode import sound as S  # noqa: E402
from akif.episode.__main__ import main, state  # noqa: E402
from akif.episode.edit import flare, heard, loud, mix, render, timeline, window  # noqa: E402
from akif.episode.ledger import Blocked, Ledger  # noqa: E402
from akif.episode.picture import cuts, frames, info  # noqa: E402
from akif.episode.plan import Plan, PlanError  # noqa: E402

ff = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg missing")
REQ = {"model": "m", "prompt": "a"}


def led(tmp_path, cap=20):
    return Ledger(tmp_path / "l.json", cap)


def test_ledger_never_passes_the_cap(tmp_path):
    l = led(tmp_path)
    l.reserve("1", REQ, 11, "m")
    with pytest.raises(Blocked, match="cap"):
        l.reserve("2", REQ, 10, "m")            # an open reservation counts
    l.sent("1", "r1")
    l.done("1", "f", 11)
    assert led(tmp_path).left() == 9            # survives a restart


def test_ledger_blocks_doubles_unknown_outcomes_and_wrong_model(tmp_path):
    l = led(tmp_path, 100)
    with pytest.raises(Blocked, match="approved"):
        l.reserve("1", {"model": "other"}, 1, "m")
    l.reserve("1", REQ, 5, "m")
    l.sent("1", "r1")
    with pytest.raises(Blocked, match="still open"):
        led(tmp_path, 100).reserve("1", REQ | {"prompt": "b"}, 5, "m", "x")
    l.done("1", "f")
    with pytest.raises(Blocked, match="already generated"):
        l.reserve("1", REQ, 5, "m", "again")
    with pytest.raises(Blocked, match="reason"):
        l.reserve("1", REQ | {"prompt": "b"}, 5, "m")
    l.reserve("1", REQ | {"prompt": "b"}, 5, "m", "lips wrong")
    l.sent("1", "r2")
    l.done("1", "g")
    with pytest.raises(Blocked, match="no more"):
        l.reserve("1", REQ | {"prompt": "c"}, 5, "m", "again")


def test_refund_gives_the_credits_back(tmp_path):
    l = led(tmp_path)
    l.reserve("1", REQ, 11, "m")
    l.failed("1", 0, "refused, refunded")
    assert l.left() == 20 and l.takes("1") == []
    l.reserve("1", REQ, 11, "m")                # the same request may run after a refunded failure


def speech(seed: int, seconds: float) -> "np.ndarray":
    """Speech-like noise bursts with a pause in the middle."""
    r, n = np.random.default_rng(seed), int(seconds * S.SR)
    x = np.zeros(n, np.float32)
    t = np.arange(n) / S.SR
    for a, b in ((.05, seconds / 2 - .15), (seconds / 2 + .15, seconds - .05)):
        i = (t > a) & (t < b)
        f = 200 + 900 * np.abs(np.sin(2 * np.pi * (1.3 + seed / 7) * t[i]))
        x[i] = .15 * np.sin(2 * np.pi * np.cumsum(f) / S.SR) * (.4 + .6 * np.abs(np.sin(9 * t[i]))) + r.normal(0, .01, i.sum())
    return x


def spoken(text: str, at: float, step: float = .1) -> list:
    """What the recogniser returns: every letter with its second."""
    return [(c, round(at + i * step, 3)) for i, c in enumerate(text)]


def test_words_start_where_the_lips_start_them():
    x = speech(1, 2)
    line = spoken("salam necesen usta", .05)                                # 1.75 s
    clip = spoken("salam ", 1.3) + spoken("necesen usta", 2.2)              # the actor paused 300 ms longer
    m = S.match(line, clip, 1.0, 2.0)
    assert m["likeness"] > .8 and len(m["words"]) == 3
    p = S.place(x, m)
    second = next(q for q in p if q[0] == pytest.approx(.65, abs=.03))
    assert second[2] == pytest.approx(2.2, abs=.06) and p[0][2] == pytest.approx(1.3, abs=.06)
    for q, r in zip(p, p[1:]):
        assert r[2] >= q[2] + q[3] - .002                                   # words never overlap
    for a, b, _, n in p[1:-1]:
        assert .84 <= n / (b - a) <= 1.26                                   # the voice is never rushed or dragged
    q = S.place(x, m, end=p[-1][2] + p[-1][3] - .05)
    assert q[-1][2] + q[-1][3] == pytest.approx(p[-1][2] + p[-1][3] - .05, abs=.003) and q[0] == p[0]
    assert S.match(line, spoken("tamam basqa bir sey", 1.3), 1.0, 2.0)["likeness"] < .35


@ff
def test_lay_keeps_the_recording_and_leftovers_are_found():
    x, h = speech(1, 2), S.SR
    y, t0 = S.lay(x, [[0, 1, 1.3, 1.0], [1, 2, 2.45, 1.0]], h)
    assert t0 == 1.3 and np.allclose(y[2000:h - 2000], x[2000:h - 2000]) and np.allclose(y[int(1.2 * h):int(2 * h)], x[int(1.05 * h):int(1.85 * h)])
    clip = np.zeros(6 * h, np.float32)
    clip[int(1.3 * h):int(1.3 * h) + len(y)] = y
    assert S.leftovers(clip, [(1.3, 3.5)]) == []
    clip[5 * h:5 * h + h // 2] = .2
    assert len(S.leftovers(clip, [(1.3, 3.5)])) == 1


def test_window_follows_the_speaker_and_stands_still_for_small_sway():
    box = lambda x: [x - 50, 200, 100, 120]
    rep = {"cuts": [2.0], "lines": [{"who": "A", "from": 0, "to": 1.9}, {"who": "B", "from": 2.1, "to": 4}],
           "faces": [{"who": "A", "frames": list(range(96)), "boxes": [box(500 + i % 9) for i in range(96)]},
                     {"who": "B", "frames": list(range(96)), "boxes": [box(800) for _ in range(96)]}]}
    c = window({"from": 0, "n": 96}, rep)
    assert np.ptp(c[:48]) < 1 and c[0] == pytest.approx(504, abs=3) and c[60] == pytest.approx(800, abs=1)
    assert window({"from": 0, "n": 4, "x": 10}, rep)[0] == 10
    c = window({"from": 0, "n": 96, "x": [[2.0, 300], [2.9, 300]]}, rep)       # by hand from the cut on, then the speaker again
    assert c[40] == pytest.approx(504, abs=3) and c[50] == pytest.approx(300, abs=1) and c[90] == pytest.approx(800, abs=1)


@pytest.fixture
def plan(tmp_path):
    import wave
    for k in (1, 2):
        with wave.open(str(tmp_path / f"{k}.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(S.SR)
            w.writeframes((speech(k, 2) * 32767).astype(np.int16).tobytes())
    (tmp_path / "takes").mkdir()
    (tmp_path / "work").mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=24:d=3", "-f", "lavfi", "-i", "smptebars=s=1280x720:r=24:d=3",
                    "-f", "lavfi", "-i", "sine=300:d=6", "-filter_complex", "[0][1]concat[v]", "-map", "[v]", "-map", "2:a", str(tmp_path / "takes/A-v1.mp4")], check=True)
    (tmp_path / "A.json").write_text(json.dumps({"duration": 6, "characters": ["X"]}))
    d = {"id": "t", "series": "akif-usta", "model": "m", "cap_credits": 10, "ids": [], "faces": {}, "lines": {"1": {"who": "X", "file": "1.wav"}, "2": {"who": "X", "file": "2.wav"}},
         "clips": {"A": {"scene": "A.json", "lines": {"1": .5, "2": 3.2}, "use": "takes/A-v1.mp4"}},
         "edit": [{"id": "hook", "clip": "A", "in": 3, "out": 5.5, "say": ["2"]}, {"rewind": .5}, {"id": "a", "clip": "A", "in": 0, "out": 5.5, "say": ["1", "2"]}],
         "sounds": [{"kind": "relay", "shot": "a", "at": 2.6, "times": 1}]}
    (tmp_path / "plan.yaml").write_text(yaml.safe_dump(d))
    rep = {"seconds": 6, "cuts": [3.0], "verdict": "LOOK", "faces": [], "issues": [], "lines": [
        {"id": "1", "who": "X", "from": .6, "to": 2.5, "place": [[0, 2, .6, 2]]}, {"id": "2", "who": "X", "from": 3.2, "to": 5.2, "place": [[0, 2, 3.2, 2]]}]}
    (tmp_path / "work/A-v1.json").write_text(json.dumps(rep))
    return tmp_path / "plan.yaml"


def test_a_lamp_hides_the_cut_only_at_its_edges():
    img = np.full((4, 4, 3), 60, np.uint8)
    out = {"out": .25, "rgb": [255, 150, 40]}
    assert (flare(img, 0, 48, out) == img).all() and (flare(img, 10, 48, None) == img).all()
    assert flare(img, 47, 48, out)[0, 0].tolist() == [40, 150, 255]          # BGR, fully covered on the last frame
    assert flare(img, 0, 48, {"in": .25})[0, 0].tolist() == [40, 150, 255]
    assert 60 < flare(img, 45, 48, out)[0, 0, 2] <= 255


@ff
def test_cut_sound_and_both_formats_end_to_end(plan, tmp_path):
    p, rep = Plan(plan), {"A": json.loads((tmp_path / "work/A-v1.json").read_text())}
    assert cuts(frames(p.raw("A"))) == [72]
    tl = timeline(p, rep)
    assert tl["frames"] == 60 + 12 + 132 and [round(s["at"], 2) for s in tl["says"]] == [.2, 3.6, 6.2]
    out = tmp_path / "o"
    out.mkdir()
    loud(mix(p, tl), out / "s.wav", -14)
    f = render(p, tl, rep, out)
    assert info(f["16x9"]) | {"audio": 0} == {"w": 1920, "h": 1080, "fps": 24, "duration": 8.5, "audio": 0}
    assert (info(f["9x16"])["w"], info(f["9x16"])["h"]) == (1080, 1920)
    for h in heard(p, tl, out / "s.wav"):
        assert abs(h["off_ms"]) <= 10 and h["match"] > .8


@ff
def test_review_gate_blocks_the_finish(plan, tmp_path):
    assert state(Plan(plan), Ledger(tmp_path / "x.json", 1))[0]["next"] == "review"
    with pytest.raises(SystemExit, match="not ready: A"):
        main(["finish", str(plan)])


@ff
def test_plan_errors_are_caught_before_anything_runs(plan, tmp_path):
    d = yaml.safe_load(plan.read_text())
    d["edit"][0]["say"] = ["nope"]
    plan.write_text(yaml.safe_dump(d))
    with pytest.raises(PlanError, match="nope"):
        Plan(plan)


@ff
def test_only_horizontal_is_made_unless_the_plan_asks(plan, tmp_path):
    from akif.episode.edit import finish
    p = Plan(plan)
    assert p.cfg["edit"]["formats"] == ["16x9"]
    p.d.pop("story_seconds", None)
    p.d["formats"] = ["9x16"]
    with pytest.raises(PlanError, match="16x9 is the master"):
        finish(p, tmp_path / "f")


def test_calibrated_gates_are_in_the_config():
    c = yaml.safe_load((Path(__file__).resolve().parents[2] / "config/episode.yaml").read_text())
    assert .0005 < c["qc"]["camera_min"] < .0034 and .006 < c["qc"]["mouth_moving"] < .016


def test_a_line_laid_by_hand_wins_over_the_measured_place():
    line = {"id": "l", "who": "X", "from": 1.0, "to": 2.0, "place": [[0, 1, 1.0, 1.0]]}
    shot = {"id": "s", "clip": "A", "in": 0, "out": 3, "say": ["l"], "place": {"l": [[0, .4, 1.5, .4], [.6, 1, 1.9, .4]]}}
    p = type("P", (), {"d": {"edit": [shot]}})()
    says = timeline(p, {"A": {"seconds": 4, "lines": [line]}})["says"]
    assert [(s["at"], s["n"]) for s in says] == [(1.5, .8)]


@ff
def test_an_approved_line_cannot_get_lost_in_the_edit(plan, tmp_path):
    """"Axirinci kimdi": the cut moved past the start of a line, the line fell out and every check stayed green."""
    p, rep = Plan(plan), {"A": json.loads((tmp_path / "work/A-v1.json").read_text())}
    p.d["edit"][2]["say"] = ["2"]
    with pytest.raises(PlanError, match="nobody says"):
        timeline(p, rep)
    p.d["unsaid"] = ["1"]
    assert len(timeline(p, rep)["says"]) == 2


@ff
def test_a_new_sound_does_not_render_the_picture_again(plan, tmp_path, monkeypatch):
    from akif.episode import edit as E
    p, rep, keep, out = Plan(plan), {"A": json.loads((tmp_path / "work/A-v1.json").read_text())}, tmp_path / "keep", tmp_path / "out"
    keep.mkdir(), out.mkdir()
    made = []
    monkeypatch.setattr(E, "render", lambda plan, tl, reports, o, kinds: made.append(kinds) or {k: o / k for k in kinds})
    tl = timeline(p, rep)
    _, keys = E.pictures(p, tl, rep, out, keep, ("16x9",))
    (keep / "picture.json").write_text(json.dumps(keys))
    (keep / "t-16x9-story.mp4").write_bytes(b"film")
    pics, _ = E.pictures(p, tl, rep, out, keep, ("16x9",))
    assert len(made) == 1 and pics["16x9"].read_bytes() == b"film"
    tl["shots"][0]["from"] += 1
    E.pictures(p, tl, rep, out, keep, ("16x9",))
    assert len(made) == 2


def test_a_running_line_and_a_reserved_clip(plan, tmp_path):
    from akif.episode import costs as C, plan as PL
    d = yaml.safe_load(plan.read_text())
    d["lines"] = {k: v | {"text": "Who is last?"} for k, v in d["lines"].items()}
    d["clips"]["B"] = {"scene": "A.json", "lines": {"2": 1}}
    plan.write_text(yaml.safe_dump(d))
    assert Plan(plan).twins("B") == ["A"]
    d["clips"]["B"]["repeats"] = ["A"]
    plan.write_text(yaml.safe_dump(d) + "\n")
    p = Plan(plan)
    assert p.twins("B") == []
    p.d["id"] = "changed"
    assert PL.read(plan)["id"] == "t"                                          # the cached copy is never handed out itself

    class Led:
        cap, ops = 10, [{"clip": "B", "state": "RESERVED"}]
        spent, left, takes = lambda s: 6, lambda s: 4, lambda s, c: []
    assert "B" not in C.table(p, Led(), {})["open_clips"]


def test_short_codec_repeats_are_no_freeze_in_a_fixed_shot():
    from akif.episode import picture as P
    a, b = np.zeros((40, 40, 3), np.uint8), np.full((40, 40, 3), 90, np.uint8)
    short, frozen = [a, b] + [a] * 6, [b] + [a] * 12           # five equal frames, eleven equal frames
    assert P.repeats(short) == 5 and P.repeats(short, 6) == 0
    assert P.repeats(frozen) == 11 and P.repeats(frozen, 6) == 11


def test_whoosh_rewind_is_louder_than_a_plain_one():
    import numpy as np
    from akif.episode import edit as E
    w = E.whoosh_sound(seconds=1.0)
    assert len(w) == E.SR and .5 < np.abs(w).max() <= .61
    assert np.abs(w[:200]).max() < .05 and np.abs(w[-200:]).max() < .05          # no click at either end
    mid, edge = (w[20000:28000] ** 2).mean(), (w[:4000] ** 2).mean()
    assert mid > 4 * edge
