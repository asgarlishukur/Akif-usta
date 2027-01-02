"""The technical card (D-87): every lock of the owner's protocol is shown to catch its fault. Free: no provider, no model download."""
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

pytest.importorskip("numpy")

from akif.episode import card as K, memory as M, review as R  # noqa: E402
from akif.episode.__main__ import main  # noqa: E402
from akif.episode.ledger import Blocked  # noqa: E402
from akif.episode.plan import Plan, PlanError  # noqa: E402
from test_memory import CARD, CFG, MEM, SERIES, edit, ep, generate, reviewed  # noqa: E402,F401

MAPS = K.places(SERIES)
LINES = [{"id": "1", "at": .5, "who": "AKIF_USTA", "file": "x", "text": "Bunu kim düzəltdi?"}]
SPOKEN = [{"id": "1", "from": .5, "to": 1.9}]
CAR = {"kind": "car", "ref": ["LOW", "TALL"], "call": "the black SUV", "at": [6.5, 7], "faces": [4, 7], "height": "low", "bonnet": "closed", "doors": "closed", "windows": "closed", "engine": "off"}
CAKE = {"kind": "prop", "call": "the cake", "rests_on": "SUV.bonnet"}


def card(**k):
    return copy.deepcopy(CARD) | k


def faults(c, others=None, scene=None, lines=LINES, spoken=SPOKEN, seconds=6, objects=None, cuts=None):
    cast = [n for n, t in c["things"].items() if t["kind"] == "person"]
    refs = [r for t in c["things"].values() for r in K.listed(t.get("ref"))]
    cards = {"A": c, **(others or {})}
    return K.check(cards, "A", {"characters": cast, "vehicles": refs, "duration": seconds, **(scene or {})}, lines, spoken, MAPS, CFG["card"], objects or {n: f"ID-{n}" for k in cards.values() for n in k["things"]}, cuts)


def rise(**k):
    c = card(physics=[{"kind": "suspension", "of": "SUV", "verified": "approved clip: 2.4 s from the low to the normal reference, tyres on the ground"}])
    c["things"] |= {"SUV": copy.deepcopy(CAR), "CAKE": dict(CAKE)}
    c["beats"][2] = c["beats"][2] | {"set": {"SUV.height": "normal"}} | k
    return c


def test_a_complete_card_passes():
    assert faults(card()) == [] and faults(rise()) == []


@pytest.mark.parametrize("path", ["light", "map", "sounds", "after", "things.SEYMUR.left", "things.SEYMUR.clothes", "shots.0.camera.lens", "shots.0.camera.background", "beats.1.does", "light.from"])
def test_nothing_may_be_left_out(path):
    c = card()
    d, *rest = [c], *path.split(".")
    x = c
    for k in rest[:-1]:
        x = x[int(k)] if k.isdigit() else x[k]
    del x[rest[-1]]
    assert any(rest[-1] in f for f in faults(c))


def test_the_example_in_the_guide_is_a_card_that_passes():
    s = yaml.safe_load((SERIES.parents[1] / "docs/shot-card-example.yaml").read_text())
    lines = [{"id": "5-kamil", "at": 5.9, "who": "KAMIL", "file": "x", "text": "Bunu kim düzəltdi?"}]
    assert faults(s["card"], scene={"vehicles": s["vehicles"]}, lines=lines, spoken=[{"id": "5-kamil", "to": 7.06}], seconds=s["duration"]) == []
    lessons = [l for l in MEM["problems"] if M.applies(l["when"], M.tags(s | {"prompt": (t := K.prompt(s["card"], s, lines, MAPS["yard"]))}, MEM["tags"]))]
    from akif.episode import preflight as F
    assert {"suspension-front-only", "prop-leaves-its-place"} <= {l["id"] for l in lessons} and F.lint(s | {"prompt": t}, lessons) == []


def test_places_follow_the_canon_and_claim_no_metres():
    canon = (SERIES / "canon/locations.md").read_text()
    refs = yaml.safe_load((SERIES / "references.yaml").read_text())["references"]
    for p in MAPS.values():
        assert all(refs[r]["status"] == "APPROVED" for r in p["references"])
        assert all(0 <= v <= p["size"][i] for l in p["landmarks"].values() for i, v in enumerate(l["at"]))
    y = {k: v["at"] for k, v in MAPS["yard"]["landmarks"].items()}
    assert "SLESAR | **AKİF USTA" in canon and y["slesar"][0] < y["akif_garage"][0] < y["eli_usta"][0]       # back row, left to right
    assert y["kraska"][1] > y["kulshitel"][1] > y["oil_change"][1] and y["canteen"][0] > y["gate"][0] > y["guard_booth"][0]
    g = {k: v["at"] for k, v in MAPS["garage"]["landmarks"].items()}
    assert g["lift_post_left"][0] < g["pit"][0] < g["lift_post_right"][0]                                      # the pit runs between the posts


# ---------- camera and the 180 degree line ----------

def test_left_and_right_are_computed_from_the_map():
    c = card()
    c["shots"][0] |= {"left": "SEYMUR", "right": "AKIF_USTA"}
    assert any("stands to the RIGHT of" in f for f in faults(c))


def test_the_camera_may_not_cross_the_line_without_a_reason():
    c = card()
    c["shots"][1] |= {"left": "SEYMUR", "right": "AKIF_USTA", "behind": []}
    c["shots"][1]["camera"] |= {"at": [5, 4.8]}
    assert any("crosses the line" in f for f in faults(c))
    c["shots"][1]["crosses"] = "the camera walks around them in the picture"
    assert faults(c) == []


def test_a_camera_that_cannot_see_the_scene_is_found():
    c = card()
    c["shots"][0]["camera"]["aims"] = "canteen"
    assert any("does not see AKIF_USTA" in f for f in faults(c))
    c = card()
    c["shots"][1]["behind"] = ["gate"]
    assert any("gate cannot be behind" in f for f in faults(c))


def test_a_tree_in_front_of_the_camera_is_found():
    c = card()
    for n in c["things"]:
        c["things"][n]["at"][1] = 6
    c["things"]["AKIF_USTA"]["at"][0], c["things"]["SEYMUR"]["at"][0] = 4.9, 5.6
    for s in c["shots"]:
        s["camera"]["aims"] = [5, 6]
    assert any("big tree" in f and "between the camera and AKIF_USTA" in f for f in faults(c))


def test_a_clip_with_other_cuts_than_planned_is_marked():
    assert R.cut_issues(card(), [3.1]) == []
    a, b = R.cut_issues(card(), [4.2])
    assert "planned at 3 s is not there" in a["text"] and "nobody planned" in b["text"]


def test_the_visible_side_of_a_car_is_written_into_the_prompt():
    c = rise()
    c["shots"][1]["right"] = ["SEYMUR", "SUV"]
    v = K.view(c["shots"][1], c, MAPS["yard"])["cars"]["SUV"]
    assert v == {"side": "LEFT side", "nose": "to the LEFT of the picture"}                 # nose to the left wall, seen from the gate
    assert "the LEFT side of the black SUV, its nose points to the LEFT" in K.prompt(c, {"duration": 6}, LINES, MAPS["yard"])


def test_a_car_that_faces_the_camera_gets_no_left_or_right_nose():
    c = rise()
    x, y = c["things"]["SUV"]["at"]
    c["things"]["SUV"]["faces"] = [x, 0]
    c["shots"][1]["camera"] |= {"at": [x + 1.5, y - 3], "aims": [x + 1, y]}
    assert K.view(c["shots"][1], c, MAPS["yard"])["cars"]["SUV"]["nose"] == "almost straight towards us"


def test_the_prompt_leaves_out_what_the_picture_does_not_show():
    c, usual = card(), "left hand hanging, right hand hanging"
    c["things"]["SEYMUR"] |= {"left": "hanging", "right": "hanging"}
    assert usual not in K.prompt(c, {"duration": 6}, LINES, MAPS["yard"]).split("AT THE END")[0]
    said = K.prompt(c, {"duration": 6}, LINES, MAPS["yard"]).count("Meanwhile")
    for s in c["shots"]:
        s["out"] = ["SEYMUR", "AKIF_USTA"]
    assert K.prompt(c, {"duration": 6}, LINES, MAPS["yard"]).count("Meanwhile") < said


# ---------- continuity ----------

def pair(**change):
    """A second clip that goes on from the first and changes something."""
    b = card(after="A", story=[6, 12])
    b["things"] = {"AKIF_USTA": {}, "SEYMUR": dict(change)}
    b["lines"] = {}
    return K.inherit({"A": card(), "B": b}, "B")


def test_the_next_clip_starts_where_the_last_one_ended():
    a = card()
    a["beats"][2]["set"] = {"SEYMUR.pose": "sitting on a tyre"}
    b = card(after="A", story=[6, 12]) | {"things": {"AKIF_USTA": {}, "SEYMUR": {}}}
    b.pop("light")
    b = K.inherit({"A": a, "B": b}, "B")
    assert b["things"]["SEYMUR"]["pose"] == "sitting on a tyre" and b["light"] == a["light"] and faults(a, {"B": b}) == []


@pytest.mark.parametrize("change, word", [({"at": [3, 4]}, "SEYMUR.at"), ({"right": "holding a wrench"}, "SEYMUR.right"), ({"clothes": "blue shirt"}, "SEYMUR.clothes"), ({"faces": "gate"}, "SEYMUR.faces")])
def test_nothing_changes_between_clips_without_a_reason(change, word):
    b = pair(**change)
    assert any(f.startswith("A > B") and word in f for f in faults(card(), {"B": b}))
    b["continuity"] = {word: "a day has passed and he has changed"}
    assert not any(word in f for f in faults(card(), {"B": b}))


def test_things_and_light_do_not_come_and_go():
    b = pair()
    b["light"] = b["light"] | {"from": "canteen"}
    b["things"] = {"AKIF_USTA": b["things"]["AKIF_USTA"]}
    out = faults(card(), {"B": b})
    assert any("light.from" in f for f in out) and any("SEYMUR: «there»" in f for f in out)
    b["jump"] = "the next morning at the same place"                  # time may move people and light, never clothes
    assert not any("light" in f for f in faults(card(), {"B": b}))


def test_the_direction_of_a_movement_goes_on_over_the_cut():
    def drive(x0, x1, nose, **k):
        c = card(**k)
        c["things"]["SUV"] = CAR | {"at": [x0, 7], "faces": nose, "height": "normal"}
        c["beats"][2] = c["beats"][2] | {"set": {"SUV.at": [x1, 7]}}
        return c
    a = drive(3, 7, "car_wash")
    assert faults(a) == []
    b = drive(7, 3, "kulshitel", after="A", story=[6, 12], continuity={"SUV.faces": "it has turned round in the meantime"})
    assert any("moves to the LEFT of the picture, before it moved to the RIGHT" in f for f in K.camera_lock(b, MAPS["yard"], a))


# ---------- physics ----------

@pytest.mark.parametrize("change, word", [
    (lambda c: c.pop("physics"), "kind suspension"), (lambda c: c["physics"][0].pop("verified"), "Look up how it really moves"),
    (lambda c: c["beats"].__setitem__(2, c["beats"][2] | {"does": "the old mechanic pours tea"}), "kind liquid"),
    (lambda c: c["beats"].__setitem__(2, c["beats"][2] | {"set": {"SUV.at": [6.5, 3]}}), "slide sideways"),
    (lambda c: c["beats"].__setitem__(2, c["beats"][2] | {"set": {"SUV.at": [8.5, 7]}}), "rolls backwards"),
    (lambda c: c["beats"].__setitem__(2, c["beats"][2] | {"who": [], "set": {"CAKE.in": "SEYMUR.right"}}), "nobody in `who`"),
    (lambda c: c["things"].update(KEY={"kind": "prop", "call": "a key", "in": "SEYMUR.left"}, NUT={"kind": "prop", "call": "a nut", "in": "SEYMUR.left"}), "same hand")])
def test_impossible_physics_is_stopped(change, word):
    c = rise()
    change(c)
    assert any(word in f for f in faults(c)), faults(c)


def test_a_jump_is_not_a_suspension():
    c = rise()
    c["beats"] = [*c["beats"][:2], {"from": 3, "to": 3.8, "who": ["SEYMUR"], "does": "the car rises", "set": {"SUV.height": "normal"}}, {"from": 3.8, "to": 6, "who": ["SEYMUR"], "does": "he stares"}]
    assert any("this is a jump" in f for f in faults(c))


def test_the_prompt_carries_the_wording_that_worked():
    t = K.prompt(rise(), {"duration": 6}, LINES, MAPS["yard"])
    for w in ("front and rear together", "wheels stay on the ground", "normal height", "the same spot of the bonnet", "AT THE START", "AT THE END", "Only these two people", "Lip movements match", "never Turkish"):
        assert w in t
    assert "SEYMUR" not in t and "AKIF" not in t                      # no character names in a prompt


# ---------- actions and dialogue ----------

@pytest.mark.parametrize("change, word", [
    (lambda c: c["beats"].pop(1), "without gaps"), (lambda c: c["beats"][1].update(to=4) or c["beats"][2].update({"from": 4}), "over a cut"),
    (lambda c: c["lines"]["1"].update(to=3.4), "the recording ends at 1.9"), (lambda c: c["lines"]["1"]["others"].clear(), "the silent reaction"),
    (lambda c: c["lines"]["1"]["others"].update(SEYMUR="whispers something back"), "makes a silent person speak"), (lambda c: c["lines"].clear(), "card.lines.1"),
    (lambda c: c["lines"]["1"].pop("feeling"), "feeling"), (lambda c: c["shots"][0].update(left=None, out="AKIF_USTA"), "is not in the picture")])
def test_actions_and_lines_are_planned_to_the_second(change, word):
    c = card()
    change(c)
    assert any(word in f for f in faults(c)), faults(c)


# ---------- the card inside the pipeline ----------

def test_without_a_card_no_clip_is_generated(ep, capsys):
    edit(ep.parent / "A.json", lambda d: d.update(prompt="SHOT 1 (0-6 s): a scene, the camera moving", card=None))
    edit(ep.parent / "A.json", lambda d: d.pop("card"))
    with pytest.raises(SystemExit):
        main(["preflight", str(ep), "A"])
    assert "no technical card" in capsys.readouterr().out


def test_the_whole_episode_is_planned_before_the_first_credit(ep, capsys):
    (ep.parent / "B.json").write_text(json.dumps({"prompt": "x", "duration": 5, "characters": []}))
    edit(ep, lambda d: d["clips"].update(B={"scene": "B.json"}))
    with pytest.raises(SystemExit):
        main(["preflight", str(ep), "A"])
    assert "clips without a technical card: B" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["board", str(ep)])


def test_a_prompt_beside_the_card_is_refused(ep):
    edit(ep.parent / "A.json", lambda d: d.update(prompt="something typed by hand"))
    with pytest.raises(PlanError, match="written from the card"):
        Plan(ep).scene("A")


def test_a_changed_neighbour_makes_the_preflight_worthless(ep):
    s = json.loads((ep.parent / "A.json").read_text())
    s["card"] |= {"after": "A", "story": [6, 12], "things": {"AKIF_USTA": {}, "SEYMUR": {}}}
    (ep.parent / "B.json").write_text(json.dumps(s))
    edit(ep, lambda d: d["clips"].update(B={"scene": "B.json", "lines": {"1": .5}}))
    main(["board", str(ep)])
    assert (ep.parent / "work/B.map.jpg").exists()
    main(["preflight", str(ep), "A"])
    edit(ep.parent / "B.json", lambda d: d["card"].update(purpose="another story"))
    with pytest.raises(SystemExit, match="neighbour's card changed"):
        main(["reserve", str(ep), "A", "--quote", "6"])


def test_the_last_picture_of_the_approved_clip_is_asked_for(ep, capsys):
    generate(ep)
    reviewed(ep)
    main(["verdict", str(ep), "A", "PASS"])
    (ep.parent / "work/A-v1.last.png").write_bytes(b"x")
    s = json.loads((ep.parent / "A.json").read_text())
    s["card"] |= {"after": "A", "story": [6, 12], "things": {"AKIF_USTA": {}, "SEYMUR": {}}}
    (ep.parent / "B.json").write_text(json.dumps(s))
    edit(ep, lambda d: d["clips"].update(B={"scene": "B.json", "lines": {"1": .5}, "replaces": "A"}))
    with pytest.raises(SystemExit):
        main(["preflight", str(ep), "B"])
    assert "card.last_frame" in capsys.readouterr().out
    edit(ep.parent / "B.json", lambda d: d["card"].update(last_frame="this clip starts at another place, the picture would mislead"))
    main(["preflight", str(ep), "B"])


# ---------- after the generation ----------

def test_every_planned_moment_needs_its_own_answer():
    rows = R.planned(rise(), {"before": "Z-v1.mp4"})
    s = R.template(MEM["criteria"], {"always"}, [], "clip", "s", None, rows)
    ids = [r["id"] for r in s["criteria"] if "crit" in r]
    assert {"start-frame: first frame", "action-map: 0.5-3 s", "end-frame: last frame", "frame-by-frame: 3-6 s", "neighbour: before Z-v1.mp4"} <= set(ids)
    for i, r in enumerate(s["criteria"]):
        if r["result"] == "UNCHECKED":
            r |= {"result": "PASS", "seen": f"looked at the pictures of point {i}"}
    open_ = next(r for r in s["criteria"] if r["id"] == "action-map: 0.5-3 s")
    open_["result"] = "UNCHECKED"
    with pytest.raises(Blocked, match="action-map: 0.5-3 s: UNCHECKED"):
        R.judge(s, "PASS", "s")
    for r, t in ((open_, 1.4), (next(r for r in s["criteria"] if r["id"] == "action-map: 3-6 s"), 4)):
        r |= {"result": "FAIL", "seen": f"he does something else at {t}", "cause": "two actions at once", "known": "likely", "second": t, "repair": "split the action into two"}
    v = R.judge(s, "FAIL", "s")
    f, = v["faults"]
    assert f["criterion"] == "action-map" and "1.4" in f["second"] and "4" in f["second"] and "action-map" not in v["passed"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg missing")
def test_the_pictures_for_the_review_are_made(tmp_path):
    pytest.importorskip("cv2")
    for n in ("A-v1", "B-v1"):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=1280x720:r=24:d=6", "-pix_fmt", "yuv420p", str(tmp_path / f"{n}.mp4")], check=True)
    out = R.clip_pictures(tmp_path / "B-v1.mp4", [3.0], rise(), {"before": tmp_path / "A-v1.mp4"}, tmp_path / "B-v1")
    assert [Path(f).name for f in out] == ["B-v1.beats.jpg", "B-v1.fast.jpg", "B-v1.joins.jpg"] and all(Path(f).exists() for f in out) and (tmp_path / "B-v1.last.png").exists()
    tl = {"shots": [{"id": "a", "at": 0, "n": 72}, {"id": "b", "at": 72, "n": 72}]}
    j = R.cut_pictures(tmp_path / "A-v1.mp4", tl, tmp_path / "cuts.jpg")
    assert j[0]["at"] == 3.0 and (tmp_path / "cuts.jpg").exists() and R.cut_rows(tl)[0]["text"] == "a > b"


def test_a_lesson_about_one_story_stays_with_it(ep):
    assert M.concerns({"scope": "general"}, "x") and M.concerns({"scope": "episode", "episode": "x"}, "x")
    assert not M.concerns({"scope": "episode", "episode": "x"}, "y") and not M.concerns({"episode": "x"}, "y")
    cake = next(p for p in MEM["problems"] if p["id"] == "prop-leaves-its-place")
    assert cake["scope"] == "general" and "tort" not in cake["rule"].lower() and cake["cases"][0]["episode"] == "kirve"


def test_the_board_works_before_the_voices_are_recorded(tmp_path):
    from akif.episode import preflight as F
    cfg = {"syllables_max": 5.8, "line_tail": .2, "line_gap": .2, "speech_share": .75}
    line = {"id": "a", "at": 1.0, "who": "SEYMUR", "file": str(tmp_path / "a.wav"), "text": "Baxaq.", "planned": 0.8}
    block, _, rows = F.dialogue({"prompt": "Baxaq.", "duration": 5}, [line], cfg)
    assert rows[0]["to"] == 1.8
    assert block == ["a: no recording yet, 0.8 s is only the planned length"]          # still no credit without the real voice
    with pytest.raises(ValueError, match="planned length"):
        F.dialogue({"prompt": "Baxaq.", "duration": 5}, [line | {"planned": None}], cfg)


# ---------- one world, one shot, one edit (D-89) ----------

def garage(**k):
    """One shot, one car, two people: the shape every new clip has."""
    c = rise()
    del c["several_shots"], c["things"]["CAKE"]
    c["beats"][2].pop("set")
    c["physics"] = []
    c["shots"] = [c["shots"][1] | {"from": 0, "to": 6}]
    return c | k


def test_one_object_has_one_id_and_one_description():
    c = garage()
    ids = {n: f"ID-{n}" for n in c["things"]}
    assert not [f for f in faults(c, objects=ids) if "id" in f.split()]
    assert any("SUV: no id" in f for f in faults(c, objects={n: i for n, i in ids.items() if n != "SUV"}))
    assert any("have the same id" in f for f in faults(c, objects=ids | {"SUV": ids["SEYMUR"]}))
    other = garage(after="A")
    other["things"]["SUV"]["call"] = "the grey SUV"
    assert any("one object has one description" in f for f in faults(c, others={"B": other}))


def test_the_cars_own_side_is_kept_apart_from_the_side_of_the_picture():
    c = garage()
    x, y = c["things"]["SUV"]["at"]
    c["things"]["SUV"]["faces"] = [x, 0]                             # nose to the camera: the car's right is our left
    c["shots"][0]["camera"] |= {"at": [x, 0], "aims": [x, y]}
    assert "LEFT" in K.screen(c, MAPS["yard"], c["shots"][0])["SUV.right_headlight"]
    c["shots"][0]["camera"]["at"] = [x, y + 4]                       # from behind it changes sides, nobody has to remember it
    assert "RIGHT" in K.screen(c, MAPS["yard"], c["shots"][0])["SUV.right_headlight"]
    c = garage()
    c["beats"][0]["does"] = "the mechanic covers the left headlight"
    assert any("write the car's own part" in f for f in faults(c))
    c["beats"][0]["does"] = "the mechanic covers {SUV.rihgt_headlight}"
    assert any("no such thing or part" in f for f in faults(c))


def test_nobody_stands_inside_somebody_else():
    c = garage()
    c["things"]["SEYMUR"]["at"] = [c["things"]["AKIF_USTA"]["at"][0] + .02, 4]
    assert any("inside each other" in f for f in faults(c))
    c = garage()
    c["things"]["SEYMUR"]["at"] = list(c["things"]["SUV"]["at"])
    assert any("SEYMUR stands inside SUV" in f for f in faults(c))
    c = garage()
    c["shots"][0]["camera"]["at"] = list(c["things"]["AKIF_USTA"]["at"])
    assert any("the camera stands" in f for f in faults(c))


def test_somebody_called_out_may_not_stand_in_the_picture():
    c = garage()
    s = c["shots"][0]
    s |= {"left": [n for n in K.listed(s["left"]) if n != "AKIF_USTA"], "out": ["AKIF_USTA"]}
    assert any("AKIF_USTA is called `out`" in f for f in faults(c))


def test_the_speaker_shows_his_face():
    c = garage()
    assert not any("back of the head" in f for f in faults(c))
    c["things"]["AKIF_USTA"]["faces"] = [4.6, 9]
    assert any("back of the head" in f for f in faults(c))


def test_an_action_that_matters_is_inside_the_edit():
    c = garage()
    c["beats"][2]["keep"] = [4, 5.5]
    assert any("the edit shows only" in f for f in faults(c, cuts=[(0, 5)]))
    assert not any("the edit" in f for f in faults(c, cuts=[(0, 5.6)]))
    assert any("the clip is only" in f for f in faults(c, cuts=[(0, 7)]))
    c["beats"][2]["keep"] = False                                    # a handle for the cut, nobody will miss it
    assert not any("the edit" in f for f in faults(c, cuts=[(0, 4)]))


def test_one_generation_is_one_shot_and_a_fixed_camera_has_a_reason():
    c = card()
    del c["several_shots"]
    assert any("shots in one generation" in f for f in faults(c))
    c = garage()
    c["shots"][0]["camera"]["move"] = "fixed"
    assert any("a fixed camera needs its reason" in f for f in faults(c))
    c["shots"][0]["camera"]["why"] = "the joke is in the still faces"
    assert not any("fixed camera" in f for f in faults(c)) and K.fixed_camera(c)
    t = K.prompt(c, {"duration": 6}, LINES, MAPS["yard"])
    assert t.startswith("ONE CONTINUOUS SHOT") and "standing quietly on one spot" in t


def test_a_writing_on_a_thing_is_not_forbidden_text():
    c = garage()
    c["things"]["PLATE"] = {"kind": "prop", "call": "the engraved plate", "rests_on": "SUV.bonnet", "letters": "A.B. 2001"}
    t = K.prompt(c, {"duration": 6}, LINES, MAPS["yard"])
    assert "no on-screen text" not in t.lower() and "A.B. 2001" in t and "No subtitles or captions" in t


def ride(**k):
    c = card(**k)
    c["things"] |= {"BIKE": {"kind": "bike", "call": "the old motorcycle", "at": [6.5, 7], "faces": [4, 7], "engine": "running"}}
    return c


def test_a_motorcycle_rolls_like_a_car_and_needs_no_doors():
    c = ride()
    assert faults(c) == []
    c["beats"][2] = c["beats"][2] | {"set": {"BIKE.at": [6.5, 5.5]}}
    assert any("slide sideways" in f for f in faults(c))


def test_extras_and_hands_are_said_in_words():
    scene = {"characters": ["AKIF_USTA", "SEYMUR"], "vehicles": [], "duration": 6}
    one = lambda **k: (lambda c: c | {"shots": [c["shots"][1] | {"from": 0, "to": 6}]})(card(**k))
    c = one(crowd="a long queue of waiting people")
    text = K.prompt(c, scene, [], MAPS[c["map"]])
    assert "only in the background, softly blurred: a long queue of waiting people" in text and "Only these two people" not in text
    assert "Only two hands." in K.prompt(one(hands="Only two hands."), scene, [], MAPS[c["map"]])


def test_an_episode_may_bring_its_own_place(ep):
    p = Plan(ep)
    p.d.setdefault("temporary", {})["places"] = {"yard": {"references": ["DUSK_TEMP"]}, "street": {"size": [30, 14], "metres": 2, "references": ["STREET_TEMP"], "landmarks": {"wall": {"at": [20, 8], "call": "the wall"}}}}
    m = p.places()
    assert "DUSK_TEMP" in m["yard"]["references"] and "YAGLI_DONGE_EXTERIOR" in m["yard"]["references"] and m["yard"]["landmarks"]["tree"] and m["street"]["size"] == [30, 14]


def test_a_brief_card_sends_only_what_happens():
    c = card(brief="@Image1 is the view of the shot.")
    text = K.prompt(c, {"duration": 6}, LINES, PLACE) if "PLACE" in globals() else K.prompt(c, {"duration": 6}, LINES, K.places(SERIES)[c["map"]])
    assert "@Image1 is the view of the shot." in text and "SHOT 1" in text and "AT THE START" not in text
    assert all(l["text"] in text for l in LINES)


def test_a_planned_wordless_reaction_may_open_a_mouth():
    where = K.places(SERIES)[card()["map"]]
    plain = K.prompt(card(brief="x"), {"duration": 6}, LINES, where)
    text = K.prompt(card(brief="x", open_mouth="At 2-3 s the mechanic opens his mouth to answer but says nothing."), {"duration": 6}, LINES, where)
    assert "Only the speaker moves his lips" in plain
    assert "opens his mouth to answer but says nothing" in text and "Only the speaker talks" in text and "Only the speaker moves his lips" not in text
