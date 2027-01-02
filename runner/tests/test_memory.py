"""Production memory (D-86): lessons, compulsory preflight, PASS / FIX / FAIL review, learning, costs. Free: no provider, no model download."""
import copy
import json
import re
from pathlib import Path

import pytest
import yaml

np = pytest.importorskip("numpy")

from akif.episode import costs as C, memory as M, preflight as F, qc as Q, review as R  # noqa: E402
from akif.episode.__main__ import main, state  # noqa: E402
from akif.episode.ledger import Blocked, Ledger, key  # noqa: E402
from akif.episode.plan import Plan  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SERIES = ROOT / "series" / "akif-usta"
MEM = M.load(SERIES)
CFG = yaml.safe_load((ROOT / "config/episode.yaml").read_text())

TAIL = ('\n\nThe spoken language is Azerbaijani, everyday Baku speech, exactly as recorded in @Audio1, never Turkish.\nMECHANIC, shot 1, from 0.5 to 2.0 s: "Bunu kim düzəltdi?"\n\n'
        "Lip movements match these words precisely and stop when each line ends. Everyone else keeps his mouth closed, but stays alive: he breathes and blinks. "
        "Copy the audio from @Audio1 as is.")
GOOD = ("A scene in the yard. Only these two people. The mechanic stands on the LEFT, the apprentice on the RIGHT, one oil smudge on the cheek and nothing on the nose.\n\n"
        "SHOT 1 (0-3 s): the mechanic, medium close-up, the camera moving slowly in.\nSHOT 2 (3-6 s): both, a wide shot, the camera travelling slowly sideways." + TAIL)
# the decisive sentences of prompts that really failed, and of the ones that repaired them
RISE_BAD = ("Then the air suspension fires: the whole body of the SUV shoots up in one strong, smooth push and stops high, with a small soft bounce. The wheel stays on the ground, "
            "a big dark gap opens above the tyre. The heavy cake rides up with the bonnet, past their noses, above their heads.")
RISE_GOOD = ("AT THE START the SUV lies on its belly as in the low reference. AT THE END OF SHOT 1 it stands at its normal height. The whole body of the SUV rises evenly, front and rear together, "
             "slowly. The wheels stay on the ground. The cake stays on the same spot of the bonnet.")


CARD = {
    "purpose": "Two mechanics find out who has repaired the door", "story": [0, 6], "after": None, "before": None, "several_shots": "a test of the cut inside a clip", "setting": "in the repair yard", "map": "yard",
    "light": {"source": "soft daylight", "from": "gate", "weather": "dry"},
    "things": {"AKIF_USTA": {"kind": "person", "call": "the mechanic", "at": [4.6, 4], "faces": "SEYMUR", "pose": "standing at the bench", "left": "on the bench", "right": "empty", "clothes": "grey flat cap"},
               "SEYMUR": {"kind": "person", "call": "the apprentice", "at": [5.4, 4], "faces": "AKIF_USTA", "pose": "standing upright", "left": "hanging", "right": "hanging",
                          "clothes": "white t-shirt, one oil smudge on the cheek and nothing on the nose"}},
    "shots": [{"from": 0, "to": 3, "size": "medium close-up", "left": "AKIF_USTA", "right": "SEYMUR",
               "camera": {"at": [4.8, 1.5], "height": "at eye level", "aims": [5, 4], "lens": 50, "focus": "AKIF_USTA", "background": "the yard softly blurred", "move": "moving in", "speed": "slowly"}},
              {"from": 3, "to": 6, "size": "wide shot", "left": "AKIF_USTA", "right": "SEYMUR", "behind": ["akif_garage"],
               "camera": {"at": [5.3, 0], "height": "at eye level", "aims": [5, 4], "lens": 35, "focus": "SEYMUR", "background": "the yard softly blurred", "move": "travelling sideways", "speed": "slowly"}}],
    "beats": [{"from": 0, "to": .5, "who": ["AKIF_USTA"], "does": "the mechanic turns to the apprentice"}, {"from": .5, "to": 3, "who": ["AKIF_USTA"], "does": "the mechanic asks and waits"},
              {"from": 3, "to": 6, "who": ["SEYMUR"], "does": "the apprentice looks away, caught"}],
    "lines": {"1": {"to": 1.9, "feeling": "warm and sly", "pace": "slowly", "looks_at": "SEYMUR", "others": {"SEYMUR": "blinks and looks at the floor"}}}, "sounds": []}


def scene(prompt=GOOD, **k):
    return {"prompt": prompt, "duration": 6, "characters": ["AKIF_USTA", "SEYMUR"], "speakers": ["AKIF_USTA"], "dialogue_audio": "d/a", **k}


def lessons(s, retake=False):
    have = M.tags(s, MEM["tags"], retake)
    return [l for l in MEM["problems"] if M.applies(l["when"], have)]


# ---------- the registry ----------

def test_every_problem_has_all_nine_facts():
    ids = [p["id"] for p in MEM["problems"]]
    assert len(set(ids)) == len(ids) >= 30
    for p in MEM["problems"]:
        for k in ("problem", "where", "cause", "fix", "result", "rule", "check", "when", "status"):
            assert p.get(k), (p["id"], k)
        assert p["scope"] in ("general", "series") or p["scope"] == "episode" and p["episode"], p["id"]
        assert "good_prompt" in p and "bad_prompt" in p, p["id"]
        assert p["cause"]["known"] in ("yes", "likely", "no") and p["status"] in ("PROVEN", "UNPROVEN", "REJECTED"), p["id"]
        for r in p.get("forbid", []) + [x for q in p.get("require", []) for x in q["any"]]:
            re.compile(r)
        for f in p.get("failed_fixes", []):
            assert f not in p["rule"], p["id"]                      # what did not work is never the rule
    for v in MEM["tags"].values():
        re.compile(v)
    known = set(MEM["tags"]) | {"always", "people", "two_people", "speakers", "two_speakers", "silent", "vehicles", "multi_shot", "retake", "AKIF_USTA", "SEYMUR"}
    for x in [*MEM["problems"], *MEM["criteria"]]:
        assert {t for w in x["when"] for t in w.split("+")} <= known, x["id"]


def test_criteria_name_real_gates_and_say_what_no_machine_can_check():
    code = "".join((ROOT / "runner/akif/episode" / f).read_text() for f in ("qc.py", "review.py"))
    for c in MEM["criteria"]:
        assert c["how"] in ("auto", "eye", "owner") and c["level"] in ("clip", "episode")
        assert all(f'"{g}"' in code for g in c.get("gates", [])), c["id"]
    assert {c["cat"] for c in MEM["criteria"]} == {"characters", "vehicles", "dialogue", "camera", "edit", "card"}
    assert [c for c in MEM["criteria"] if c["how"] == "owner"] and [c for c in MEM["criteria"] if c["how"] == "eye"]


def test_a_good_prompt_never_breaks_the_lesson_it_belongs_to():
    for p in MEM["problems"]:
        for r in p.get("forbid", []):
            assert not re.search(r, p["good_prompt"] or "", re.I), (p["id"], r)


# ---------- before the generation ----------

def test_only_matching_lessons_are_used():
    plain, rise = {l["id"] for l in lessons(scene())}, {l["id"] for l in lessons(scene(GOOD + RISE_GOOD, vehicles=["A", "B"]))}
    assert not {"suspension-front-only", "prop-leaves-its-place", "steering-wheel-wrong-person", "rushed-sequence", "laugh-added-later"} & plain
    assert {"suspension-front-only", "vehicle-state-needs-reference", "prop-leaves-its-place"} <= rise
    assert len(plain) < len(MEM["problems"]) * .6


@pytest.mark.parametrize("text, lesson", [
    (RISE_BAD, "suspension-front-only"), (RISE_BAD, "prop-leaves-its-place"), (RISE_BAD, "vehicle-state-needs-reference"),
    ("The driver's door is open. The camera slowly travels backwards past the door frame while he talks.", "door-frame-wipe"),
    ("The foreground glides past the camera.", "extra-person"), ("The mechanic is completely serious.", "charm-lost"),
    ("Then the cat appears on the bench.", "things-appear-late"), ("At 1.2 s he raises the left eyebrow.", "artificial-acting"),
    ("The apprentice stands still, he does not move at all.", "silent-people-frozen"), ("A drone view.", "flying-camera")])
def test_prompts_that_failed_before_are_blocked(text, lesson):
    s = scene(GOOD + "\n" + text, vehicles=["CAR"])
    assert any(b.startswith(f"[{lesson}]") for b in F.lint(s, lessons(s)))


def test_missing_words_are_named_and_the_repaired_prompt_passes():
    s = scene("SHOT 1 (0-6 s): the two friends side by side, medium close-up, the camera moving in.")
    assert {"people-swap-sides", "silent-lips-move", "extra-smudge", "extra-person", "turkish-speech"} <= {b[1:].split("]")[0] for b in F.lint(s, lessons(s))}
    s = scene(GOOD + "\n" + RISE_GOOD, vehicles=["LOW", "TALL"])
    assert F.lint(s, lessons(s)) == []


def test_shots_are_read_and_held_against_the_clip():
    cut = M.shots(GOOD)
    assert [(c["from"], c["to"], c["size"]) for c in cut] == [(0, 3, "medium_close"), (3, 6, "wide")]
    assert F.staging(scene(), CFG["preflight"]) == ([], [])
    p = "".join(f"SHOT {i + 1} ({i * 2}-{i * 2 + 2} s): a face, medium close-up, the camera moving in.\n" for i in range(3))
    assert any("three medium_close" in b for b in F.staging(scene(p), CFG["preflight"])[0])
    assert any("without gaps" in b for b in F.staging(scene(GOOD, duration=8), CFG["preflight"])[0])
    assert any("no timed shots" in b for b in F.staging(scene("just a scene"), CFG["preflight"])[0])


def test_dialogue_has_to_fit_calmly():
    line = lambda **k: {"id": "l", "file": "x", "at": .5, "text": "Bunu kim düzəltdi?", **k}
    cfg = CFG["preflight"]
    assert F.syllables("Bunu kim düzəltdi?") == 6
    assert F.dialogue(scene(), [line()], cfg, lambda f: 1.4)[0] == []
    assert "rushed" in F.dialogue(scene(), [line()], cfg, lambda f: .9)[0][0]
    assert any("over the cut" in b for b in F.dialogue(scene(), [line(at=2.4)], cfg, lambda f: 1.4)[0])
    assert any("after it" in b for b in F.dialogue(scene(), [line(at=4.7)], cfg, lambda f: 1.4)[0])
    assert any("approved words" in b for b in F.dialogue(scene(), [line(text="Başqa söz")], cfg, lambda f: 1.4)[0])
    assert any("between them" in b for b in F.dialogue(scene(), [line(), line(id="m", at=1.95)], cfg, lambda f: 1.4)[0])


# ---------- the review ----------

def sheet(issues=(), tags=("always", "people", "speakers"), against=None):
    s = R.template(MEM["criteria"], set(tags), list(issues), "clip", "s", against)
    for i, r in enumerate(s["criteria"]):
        if r["result"] == "UNCHECKED" and "marks" not in r:
            r |= {"result": "PASS", "seen": f"looked at frames of point {i}, all right"}
    return s


def test_nothing_unchecked_is_ever_a_pass():
    s = R.template(MEM["criteria"], {"always", "people"}, [], "clip", "s", None)
    with pytest.raises(Blocked, match="UNCHECKED"):
        R.judge(s, "PASS", "s")
    assert R.judge(sheet(), "PASS", "s")["verdict"] == "PASS"
    with pytest.raises(Blocked, match="another file"):
        R.judge(sheet(), "PASS", "other")


def test_one_sentence_for_everything_is_refused():
    s = sheet()
    for r in s["criteria"]:
        if r["how"] == "eye":
            r["seen"] = "frames, lips and faces viewed, excellent"
    with pytest.raises(Blocked, match="same sentence"):
        R.judge(s, "PASS", "s")


def test_every_machine_mark_needs_its_own_answer():
    marks = [{"level": "LOOK", "gate": "silent", "text": "X moves the lips at 0.8-6.0 s without a line"}, {"level": "FAIL", "gate": "lips", "text": "Y moves the lips instead of X"}]
    s = sheet(marks)
    with pytest.raises(Blocked, match="0.8-6.0"):
        R.judge(s, "PASS", "s")
    for r in s["criteria"]:
        for m in r.get("marks", []):
            m |= {"result": "PASS", "seen": f"a slow smile, {m['level']}"}
    with pytest.raises(Blocked, match="instead of X"):               # overruling a machine FAIL takes the evidence in full
        R.judge(s, "PASS", "s")
    next(m for r in s["criteria"] for m in r.get("marks", []) if m["level"] == "FAIL")["seen"] = "frames 1.2-2.0 s: X speaks behind the glass, Y only smiles with closed lips"
    v = R.judge(s, "PASS", "s")
    assert v["waved"] == ["Y moves the lips instead of X"]           # and is told to the owner


def test_a_fault_needs_its_cause_and_decides_the_verdict():
    s = sheet(tags=("always", "vehicles"))
    r = next(r for r in s["criteria"] if r["id"] == "wheels")
    r |= {"result": "FAIL", "seen": "the wheel floats at 3.2 s"}
    with pytest.raises(Blocked, match="cause"):
        R.judge(s, "FAIL", "s")
    r |= {"cause": "unknown", "known": False}
    with pytest.raises(Blocked, match="second"):
        R.judge(s, "FAIL", "s")
    r |= {"second": 3.2, "repair": "write the contact with the ground into the card"}
    with pytest.raises(Blocked, match="says FAIL"):
        R.judge(s, "PASS", "s")
    f = R.judge(s, "FAIL", "s")["faults"]
    assert f == [{"criterion": "wheels", "result": "FAIL", "problem": "the wheel floats at 3.2 s", "cause": "unknown (known: no)", "second": "3.2",
                  "repair": "write the contact with the ground into the card"}]


def test_a_new_take_has_to_beat_the_old_one():
    s = sheet(against="A-v1.mp4")
    with pytest.raises(Blocked, match="Unsure means old"):
        R.judge(s, "PASS", "s")
    s["compare"] |= {"better": "old", "why": "the old rise is slower and the cake stays where it stands"}
    assert R.judge(s, "PASS", "s")["kept"] == "old"


def test_hearing_and_humour_are_reported_as_not_checked():
    s = R.template(MEM["criteria"], {"always"}, [], "episode", "s", None)
    for i, r in enumerate(s["criteria"]):
        if r["how"] == "eye":
            r |= {"result": "PASS", "seen": f"watched the whole video for point {i}"}
    assert len(R.judge(s, "PASS", "s")["unchecked"]) == sum(c["how"] == "owner" and c["level"] == "episode" for c in MEM["criteria"])
    next(r for r in s["criteria"] if r["how"] == "owner")["result"] = "PASS"
    with pytest.raises(Blocked, match="only the owner"):
        R.judge(s, "PASS", "s")


# ---------- lips ----------

def test_talking_without_a_voice_is_found_a_smile_is_not():
    t = np.arange(96) / 24
    talk, smile = np.full(96, .02), .02 + .03 * np.clip((t - 1) / 1.5, 0, 1)
    talk[36:66] += .02 * np.sin(2 * np.pi * 4 * t[36:66])
    assert Q.silent_motion(talk, [], CFG["qc"]["silent_moving"]) and not Q.silent_motion(smile, [], CFG["qc"]["silent_moving"])
    assert not Q.silent_motion(talk, [(1.4, 2.8)], CFG["qc"]["silent_moving"])           # his own line


def test_a_mouth_that_stops_before_the_voice_is_found():
    t = np.arange(96) / 24
    m, loud = .03 + .02 * np.sin(2 * np.pi * 4 * t), np.full(96, -20.)
    assert Q.resting(m, loud, 0, 90, CFG["qc"]["mouth_rests"]) == []
    m[62:] = .016
    (a, b), = Q.resting(m, loud, 0, 90, CFG["qc"]["mouth_rests"])
    assert 2.4 < a < 2.8 and b > 3.4


def test_two_things_that_should_move_together_are_measured():
    cv2 = pytest.importorskip("cv2")
    from akif.episode.track import together
    r = np.random.default_rng(1)
    tex = [cv2.resize(r.integers(0, 255, (12, 12), np.uint8), (100, 100), interpolation=cv2.INTER_NEAREST) for _ in range(3)]

    def film(rear):
        out = []
        for i in range(25):
            g = np.full((720, 1280), 90, np.uint8)
            for x, y, k in ((200, 400 - i * 2, 0), (600, 400 - i * 2 * rear, 1), (1000, 600, 2)):
                g[int(y):int(y) + 100, x:x + 100] = tex[k]
            out.append(cv2.cvtColor(g, cv2.COLOR_GRAY2BGR))
        return out
    b = {"front": (200, 400, 100, 100), "rear": (600, 400, 100, 100), "ground": (1000, 600, 100, 100)}
    level, tilt = (together("x", 0, 1, b, lambda f: film(k)) for k in (1, .2))
    assert level["apart"]["front-rear"] < .05 < .3 < tilt["apart"]["front-rear"] and level["up_px"]["front"] == pytest.approx(48, abs=3)


# ---------- the whole loop on a plan ----------

@pytest.fixture
def ep(tmp_path, monkeypatch):
    refs = yaml.safe_load((SERIES / "references.yaml").read_text())
    keys = set(re.findall(r"key: ([\w/.-]+)", (SERIES / "references.yaml").read_text()))
    assert refs["references"]
    (tmp_path / "ids.json").write_text(json.dumps({"images": {k: f"id-{k}" for k in keys}, "audio": {"d/a": "id-a"}}))
    (tmp_path / "ep").mkdir()
    s = {k: v for k, v in scene().items() if k != "prompt"} | {"card": copy.deepcopy(CARD)}
    asks = [l["id"] for l in lessons(scene()) if l.get("ask")]
    s["check"] = {"answers": {i: f"answered for this scene, point number {n}" for n, i in enumerate(asks)}}
    (tmp_path / "ep/A.json").write_text(json.dumps(s))
    d = {"id": "t", "series": "akif-usta", "model": yaml.safe_load((SERIES / "references.yaml").read_text())["model"]["id"], "cap_credits": 20, "planned_credits": 6, "ids": ["../ids.json"],
         "faces": {}, "journal": "../shared/journal.json", "lines": {"1": {"who": "AKIF_USTA", "file": "1.wav", "text": "Bunu kim düzəltdi?"}},
         "clips": {"A": {"scene": "A.json", "lines": {"1": .5}}}, "objects": {"AKIF_USTA": "P1", "SEYMUR": "P2"}, "edit": [{"id": "a", "clip": "A", "in": 0, "out": 6}]}
    (tmp_path / "shared").mkdir()
    p = tmp_path / "ep/plan.yaml"
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(F, "spoken_seconds", lambda f: 1.4)
    monkeypatch.setattr(F.run, "__defaults__", (lambda f: 1.4,))
    return p


def edit(p, f):
    d = json.loads(p.read_text()) if p.suffix == ".json" else yaml.safe_load(p.read_text())
    f(d)
    p.write_text(json.dumps(d) if p.suffix == ".json" else yaml.safe_dump(d))


def generate(ep, clip="A", take=b"film", reason=None):
    main(["preflight", str(ep), clip])
    main(["reserve", str(ep), clip, "--quote", "6", *(["--reason", reason] if reason else [])])
    main(["sent", str(ep), clip, "--id", "r"])
    (ep.parent / "in.mp4").write_bytes(take)
    main(["done", str(ep), clip, "--file", str(ep.parent / "in.mp4")])


def reviewed(ep, clip="A", bad=None, better=None):
    """What `check` leaves behind, filled in like a careful session would."""
    p = Plan(ep)
    s = sheet(tags=tuple(M.tags(p.scene(clip), MEM["tags"])), against=(o := p.older(clip)) and o.name)
    s["sha"] = R.file_sha(p.raw(clip))
    for r in s["criteria"]:
        if r["id"] == bad:
            r |= {"result": "FAIL", "seen": "the mechanic's moustache is black at 2 s", "cause": "his moustache is not described", "known": "likely", "second": 2.0, "repair": "describe the moustache in the card"}
    if better:
        s["compare"] |= {"better": better, "why": "looked at both side by side, criterion by criterion, in the compare picture"}
        (ep.parent / "work" / f"{p.raw(clip).stem}.compare.jpg").write_bytes(b"x")
    rep = {"qa": 2, "verdict": "PASS", "seconds": 6, "cuts": [], "lines": [], "identity": {}, "issues": [], "faces": []}
    p.report(clip).write_text(json.dumps(rep))
    p.report(clip).with_suffix(".review.yaml").write_text(yaml.safe_dump(s, allow_unicode=True))
    return "FAIL" if bad else "PASS"


def journal(ep):
    return M.Journal(ep.parent.parent / "shared/journal.json").d


def test_no_credit_is_reserved_without_a_passed_preflight(ep, monkeypatch):
    with pytest.raises(SystemExit, match="run preflight first"):
        main(["reserve", str(ep), "A", "--quote", "6"])
    main(["preflight", str(ep), "A"])
    edit(ep.parent / "A.json", lambda d: d["card"].update(purpose="Two mechanics wonder"))
    with pytest.raises(SystemExit, match="request changed"):
        main(["reserve", str(ep), "A", "--quote", "6"])
    main(["preflight", str(ep), "A"])
    with monkeypatch.context() as m:
        m.setattr(M, "digest", lambda s: "new")
        with pytest.raises(SystemExit, match="canon or the memory changed"):
            main(["reserve", str(ep), "A", "--quote", "6"])
    main(["reserve", str(ep), "A", "--quote", "6"])


def test_open_questions_block_the_preflight(ep, capsys):
    edit(ep.parent / "A.json", lambda d: d["check"].update(answers={}))
    with pytest.raises(SystemExit):
        main(["preflight", str(ep), "A"])
    assert "MUST BE ANSWERED" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="not passed"):
        main(["reserve", str(ep), "A", "--quote", "6"])


def test_a_machine_pass_alone_is_not_ready(ep):
    generate(ep)
    p = Plan(ep)
    assert state(p, Ledger(ep.parent / "ledger.json", 20))[0]["next"] == "check"
    main(["preflight", str(ep), "A"])
    with pytest.raises(SystemExit, match="check and judge"):
        main(["reserve", str(ep), "A", "--quote", "6"])
    (ep.parent / "work").mkdir(exist_ok=True)
    reviewed(ep)
    assert state(p, Ledger(ep.parent / "ledger.json", 20))[0]["next"] == "review"
    main(["verdict", str(ep), "A", "PASS"])
    assert state(p, Ledger(ep.parent / "ledger.json", 20))[0]["next"] == "ready"
    assert journal(ep)["good"][0]["clip"] == "A"                     # a prompt that worked at once is kept as an example
    with pytest.raises(SystemExit, match="is PASS"):                 # approved footage is not paid for twice
        main(["reserve", str(ep), "A", "--quote", "6", "--reason", "nicer"])


def test_the_memory_writes_itself_from_failure_to_rule(ep, capsys):
    generate(ep)
    reviewed(ep, bad="clothes")
    main(["verdict", str(ep), "A", "FAIL"])
    e, = journal(ep)["entries"]
    assert e["status"] == "OPEN" and e["rule"] is None and e["criterion"] == "clothes" and "likely" in e["cause"]
    with pytest.raises(SystemExit):                                  # the same request again: no
        main(["preflight", str(ep), "A"])
    out = capsys.readouterr().out
    assert "exactly" in out or "100.0%" in out
    assert f"check.changes.{e['id']}" in out

    def repair(d):
        d["card"]["things"]["AKIF_USTA"]["clothes"] = "grey flat cap, the moustache is light grey like his beard and never black, his is thick, the other one is thin and brown, keep both faces apart"
        d["check"]["changes"] = {e["id"]: "both moustaches are described, colour by colour"}
    edit(ep.parent / "A.json", repair)
    generate(ep, take=b"film two", reason="moustache")
    assert reviewed(ep, better="new") == "PASS"
    main(["verdict", str(ep), "A", "PASS"])
    e, = journal(ep)["entries"]
    assert (e["status"], e["rule"]) == ("WORKED", "both moustaches are described, colour by colour") and "light grey" in e["good_prompt"] and len(e["bad"]) == 1
    # another episode of the same kind now gets the lesson, and may not send the failed prompt
    j = M.Journal(ep.parent.parent / "shared/journal.json")
    assert j.failed_prompt(e["bad"][0]["prompt"], .985)[1] == 1.0
    r = F.run(Plan(ep), "A", j, False)
    assert [x["id"] for x in r["learned"]] == [e["id"]]
    # another story gets it only after somebody has said that it is general
    edit(ep, lambda d: d.update(id="other"))
    assert F.run(Plan(ep), "A", j, False)["learned"] == []
    main(["scope", str(ep), e["id"], "general", "--rule", "features that could be mixed up are described person by person"])
    assert F.run(Plan(ep), "A", M.Journal(j.path), False)["learned"][0]["rule"].startswith("features")


def test_what_did_not_help_never_becomes_a_rule(tmp_path):
    j = M.Journal(tmp_path / "j.json")
    e = dict(episode="t", clip="A", criterion="wheels", problem="p", cause="c", tags=[], prompt="one two")
    a = j.problem(take="A-v1", sha="1", **e)
    j.change(a["id"], "more words about wheels")
    b = j.problem(take="A-v2", sha="2", **e)
    assert b["id"] == a["id"] and b["failed_fixes"] == ["more words about wheels"] and b["rule"] is None and b["status"] == "OPEN" and len(b["bad"]) == 2


def test_the_older_take_stays_when_the_new_one_is_not_better(ep):
    generate(ep)
    reviewed(ep)
    main(["verdict", str(ep), "A", "PASS"])
    edit(ep.parent / "A.json", lambda d: d["card"].update(setting="in the wide repair yard"))
    main(["preflight", str(ep), "A"])
    main(["reserve", str(ep), "A", "--quote", "6", "--reason", "x", "--owner-ok", "owner: try once more"])
    main(["sent", str(ep), "A", "--id", "r2"])
    (ep.parent / "in.mp4").write_bytes(b"two")
    main(["done", str(ep), "A", "--file", str(ep.parent / "in.mp4")])
    p = Plan(ep)
    assert p.raw("A").name == "A-v2.mp4" and p.older("A").name == "A-v1.mp4"
    reviewed(ep, better="old")
    (ep.parent / "work/A-v2.compare.jpg").unlink()
    with pytest.raises(SystemExit, match="run compare"):
        main(["verdict", str(ep), "A", "PASS"])
    reviewed(ep, better="old")
    main(["verdict", str(ep), "A", "PASS"])
    assert p.raw("A").name == "A-v1.mp4"
    c = C.table(p, Ledger(ep.parent / "ledger.json", 20), {"A": "PASS"})
    assert (c["spent"], c["wasted"], c["planned"], c["first_take_share"]) == (12, 6, 6, 0) and "OVER THE PLAN by 6" in C.show(c)


def test_the_same_moment_under_a_new_name_is_noticed(ep):
    generate(ep)
    edit(ep, lambda d: d["clips"].update(B={"scene": "A.json", "lines": {"1": .5}}))
    main(["preflight", str(ep), "B"])
    with pytest.raises(SystemExit, match="replaces: A"):
        main(["reserve", str(ep), "B", "--quote", "6"])


def test_the_owners_word_overturns_our_pass_and_is_remembered(ep):
    generate(ep)
    reviewed(ep)
    main(["verdict", str(ep), "A", "PASS"])
    main(["feedback", str(ep), "A", "FAIL", "--criterion", "physics", "--text", "the cake flies"])
    e, = journal(ep)["entries"]
    assert e["source"] == "owner" and e["missed_by_review"] and e["status"] == "OPEN"
    assert state(Plan(ep), Ledger(ep.parent / "ledger.json", 20))[0]["next"] == "retake"
    with pytest.raises(SystemExit, match="unknown criterion"):
        main(["feedback", str(ep), "A", "FAIL", "--criterion", "nope", "--text", "x"])


def test_a_fix_is_repaired_for_free_before_it_counts(ep):
    generate(ep)
    reviewed(ep)
    f = Plan(ep).report("A").with_suffix(".review.yaml")
    edit(f, lambda s: next(r for r in s["criteria"] if r["id"] == "clothes").update(result="FIX", seen="a second smudge on the nose", cause="the model adds it", known="likely", second="0-6", repair="paint it out in the edit"))
    main(["verdict", str(ep), "A", "FIX"])
    led = Ledger(ep.parent / "ledger.json", 20)
    assert state(Plan(ep), led)[0]["next"] == "fix"
    with pytest.raises(SystemExit, match="repair it for free"):
        main(["reserve", str(ep), "A", "--quote", "6", "--reason", "smudge"])
    main(["fixed", str(ep), "A", "--how", "smudge painted out frame by frame", "--result", "clean at 0-6 s"])
    assert state(Plan(ep), led)[0]["next"] == "ready" and journal(ep)["entries"][0]["status"] == "WORKED"


# ---------- the finished video ----------

def test_the_cut_is_measured_as_a_whole(ep):
    face = lambda h: {"who": "X", "frames": list(range(48)), "boxes": [[0, 0, 50, h]] * 48}
    rep = {k: {"cuts": [], "faces": [face(250)], "silent": [{"who": "X", "from": .5, "to": 1.5}] if k == "c" else []} for k in "abc"}
    shots = [{"id": k, "clip": k, "from": 0, "n": 48, "at": i * 48} for i, k in enumerate("abc")]
    tl = {"seconds": 6, "shots": shots, "says": [{"id": "l", "at": 4, "n": 1.6, "place": [[0, 2, 1, 1.6]]}]}
    gates = {i["gate"] for i in R.episode_issues(Plan(ep), tl, rep)}
    assert gates == {"length", "pace", "ending", "sizes", "silent"}


def test_a_free_re_edit_shows_as_work_and_starts_the_watch_by_itself(ep, monkeypatch, tmp_path):
    from akif import telegram_status as T, telegram_watch as W
    d = yaml.safe_load(ep.read_text()) | {"title": "T", "approved": "owner", "work": "work", "ledger": "ledger.json", "order": ["A"]}
    ep.write_text(yaml.safe_dump(d))
    (ep.parent / "final").mkdir()
    (ep.parent / "final/t-16x9.mp4").write_bytes(b"x")
    (ep.parent / "final/final.json").write_text(json.dumps({"ok": True, "checks": {"16x9": {"ok": True}}}))
    assert T.stages(d, ep.parent)[4][1] == "run"                     # waits for the owner
    started = []
    monkeypatch.setattr(W, "token", lambda: "t")
    monkeypatch.setattr(W, "ensure", lambda p, f=W.ensure: f(p, lambda *a, **k: started.append(a)))
    monkeypatch.setattr("akif.episode.__main__.ensure", W.ensure)
    main(["start", str(ep), "--why", "tort səhnəsi düzəldilir"])
    assert T.stages(d, ep.parent)[3][1:] == ("run", "tort səhnəsi düzəldilir") and T.stages(d, ep.parent)[4][1] == "todo"
    main(["preflight", str(ep), "A"])
    assert len(started) == 1 and "--stay" in started[0][0]           # one watch, not one per step


# ---------- a new conversation finds all of this ----------

def test_a_new_session_is_led_to_the_memory():
    guide, skill = (ROOT / "CLAUDE.md").read_text(), (ROOT / ".claude/skills/akif-production/SKILL.md").read_text()
    for text in (guide, skill):
        assert "akif.episode board" in text and "docs/shot-card-example.yaml" in text
        assert "akif.episode preflight" in text and "memory/problems.yaml" in text and "akif.episode verdict" in text and "akif.episode feedback" in text
    assert skill.startswith("---\nname: akif-production\ndescription: ")
    for f in re.findall(r"`(series/akif-usta/memory/\w+\.yaml|docs/\w+\.md)`", guide + skill):
        assert (ROOT / f).exists(), f
    cmds = set(re.findall(r"akif\.episode (\w+)", guide + skill + (ROOT / "docs/EPISODE_PIPELINE.md").read_text()))
    code = (ROOT / "runner/akif/episode/__main__.py").read_text()
    assert all(f'"{c}"' in code for c in cmds), cmds


def test_a_stamp_in_the_container_does_not_make_a_film_another_film(tmp_path):
    def box(kind, body):
        return (len(body) + 8).to_bytes(4, "big") + kind + body
    a, b, c = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "c.mp4"
    a.write_bytes(box(b"ftyp", b"isom") + box(b"moov", b"index") + box(b"mdat", b"picture and sound"))
    b.write_bytes(box(b"ftyp", b"isom") + box(b"uuid", b"origin stamp") + box(b"moov", b"index") + box(b"mdat", b"picture and sound"))
    c.write_bytes(box(b"ftyp", b"isom") + box(b"moov", b"index") + box(b"mdat", b"picture and noise"))
    assert R.file_sha(a) == R.file_sha(b) != R.file_sha(c)
