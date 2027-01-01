"""Automatic reference attachment: every request carries its masters, or the scene is blocked."""
import copy
import re
from collections import defaultdict
from pathlib import Path

import pytest

from akif.regen.identity import load_registry, permanent
from akif.regen.references import ReferenceBlocked, build_request, load_references

SERIES = Path(__file__).resolve().parents[2] / "series" / "akif-usta"
REFS, CHARS = load_references(SERIES), load_registry(SERIES)


class _Ids(defaultdict):
    def get(self, key, default=None):
        return f"id:{key}"


IDS = {"images": _Ids(), "audio": _Ids(), "video": _Ids()}


def build(**scene):
    return build_request(REFS, CHARS, IDS, {"prompt": "They talk.", "duration": 10, **scene})


def test_garage_dialogue_gets_all_masters_in_order():
    out = build(characters=["AKIF_USTA", "SEYMUR"], speakers=["AKIF_USTA"], location="AKIF_GARAGE_INTERIOR")
    p = out["params"]
    assert out["attached"] == {"images": ["akif/sheet", "akif/expressions", "seymur/sheet", "garage/layout"],
                               "audio": ["akif/voice"], "video": []}
    assert [m["role"] for m in p["medias"]] == ["image_references"] * 4 + ["audio_references"]
    assert p["medias"][3]["value"] == "id:garage/layout" and "@Image4 shows the layout" in p["prompt"]
    assert (p["model"], p["resolution"], p["aspect_ratio"]) == ("muse_video_2_0", "720p", "16:9")
    assert p["prompt"].endswith("They talk.")


def test_no_character_names_in_header():
    head = build(characters=[c for c in permanent(CHARS)], location="AKIF_GARAGE_INTERIOR")["params"]["prompt"]
    for c in CHARS["permanent"]:
        assert c["display_name"] not in head and c["code"] not in head


def test_shared_image_is_attached_once():
    out = build(characters=["ELOVSET"], vehicles=["ELI_VAZ_2107"], location="YAGLI_DONGE_EXTERIOR", view="right_unit")
    assert out["attached"]["images"] == ["elovset/sheet", "eli/vaz2107"]
    assert "also the facades" in out["params"]["prompt"]


def test_outdated_rent_sign_is_corrected_only_where_visible():
    note = "ƏLİ USTA"
    assert note in build(location="YAGLI_DONGE_EXTERIOR", view="facade")["params"]["prompt"]
    assert note not in build(location="YAGLI_DONGE_EXTERIOR", view="gate_inside")["params"]["prompt"]


def test_dialogue_track_replaces_voice_samples_and_previous_clip_is_attached():
    out = build(characters=["AKIF_USTA", "SEYMUR"], speakers=["AKIF_USTA", "SEYMUR"], allow_two_speakers=True,
                dialogue_audio="scene/dialogue", previous_clip="job-1")
    assert out["attached"]["audio"] == ["scene/dialogue"]
    assert out["params"]["medias"][-1] == {"role": "video_references", "value": "job-1"}


def test_golden_clip_is_optional_and_follows_the_previous_clip():
    out = build(characters=["AKIF_USTA"], previous_clip="job-1", style_reference="GOLDEN_REFERENCE_01")
    assert out["attached"]["video"] == ["job-1", "id:golden/01_silent"]
    assert "@Video2 is a quality reference" in out["params"]["prompt"]
    assert build(characters=["AKIF_USTA"])["attached"]["video"] == []


@pytest.mark.parametrize("scene, why", [
    ({"location": "YAGLI_DONGE_AERIAL"}, "RETIRED"),
    ({"characters": ["RAUF"]}, "not a permanent character"),
    ({"characters": ["ELOVSET"], "speakers": ["ELOVSET"]}, "no approved voice"),
    ({"characters": ["AKIF_USTA", "SEYMUR"], "speakers": ["AKIF_USTA", "SEYMUR"]}, "one speaker per clip"),
    ({"speakers": ["SEYMUR"]}, "every speaker"),
    ({"location": "YAGLI_DONGE_EXTERIOR", "view": "drone"}, "unknown view"),
    ({"vehicles": ["LADA"]}, "no such vehicle"),
    ({"duration": 48}, "outside 4-30s"),
])
def test_blocked_scenes(scene, why):
    with pytest.raises(ReferenceBlocked, match=why):
        build(**scene)


def test_missing_provider_id_blocks():
    with pytest.raises(ReferenceBlocked, match="akif/sheet"):
        build_request(REFS, CHARS, {"images": {}}, {"prompt": "x", "duration": 5, "characters": ["AKIF_USTA"]})


def test_registry_is_public_safe_and_covers_every_permanent_character():
    text = (SERIES / "references.yaml").read_text()
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-|https?://", text)      # no provider ids or links
    assert {r["character"] for r in REFS["references"].values() if r["kind"] == "character"} == set(permanent(CHARS))


def test_expression_replaces_the_general_board():
    out = build(characters=["AKIF_USTA", "SEYMUR"], expression="AKIF_SMILE_01")
    assert out["attached"]["images"] == ["akif/sheet", "akif/smile", "seymur/sheet"]
    with pytest.raises(ReferenceBlocked, match="not in the shot"):
        build(characters=["SEYMUR"], expression="AKIF_SMILE_01")


def test_directing_standard_is_in_every_prompt():
    d = REFS["direction"]
    both = build(characters=["AKIF_USTA", "SEYMUR"])["params"]["prompt"]
    place_only = build(location="AKIF_GARAGE_INTERIOR")["params"]["prompt"]
    for rule in [d["camera"], *d["rules"]]:
        assert rule in both and rule in place_only
    for rule in d["characters"]["AKIF_USTA"]:
        assert rule in both and rule not in place_only


def test_each_character_is_described_once():
    """Repeated descriptions and long instructions crowd out the scene (D-71)."""
    cast = ["AKIF_USTA", "SEYMUR", "SHUPCHELNIK"]
    prompt = build(characters=cast, location="AKIF_TEA_CORNER_01", expression="AKIF_SMILE_01")["params"]["prompt"]
    for code in cast:
        assert prompt.count(permanent(CHARS)[code]["prompt_description"]) == 1
    assert "the same character" in prompt and "natural, understated acting" in prompt.lower()


@pytest.mark.parametrize("wording", ["SETUP 1: static medium two-shot.", "Filmed on a Tripod.", "The camera does\nnot move.",
                                     "Slow push-in, no orbit."])
def test_retired_camera_wording_blocks_the_scene(wording):
    with pytest.raises(ReferenceBlocked, match="retired camera wording"):
        build(prompt=wording)


def test_calm_expressions_replace_the_sheets_of_both_people_once_approved():
    refs = copy.deepcopy(REFS)
    both = {"characters": ["AKIF_USTA", "SEYMUR"], "expression": ["AKIF_CALM_01", "SEYMUR_CALM_01"]}
    for code in both["expression"]:
        refs["references"][code]["status"] = "APPROVED"
    out = build_request(refs, CHARS, IDS, {"prompt": "p", "duration": 6, **both})
    assert out["attached"]["images"] == ["akif/turnaround", "akif/master_face", "seymur/turnaround", "seymur/calm"]
    refs["references"]["AKIF_CALM_01"]["status"] = "PROPOSED"
    with pytest.raises(ReferenceBlocked, match="PROPOSED"):
        build_request(refs, CHARS, IDS, {"prompt": "p", "duration": 6, **both})


def test_one_expression_per_character():
    refs = copy.deepcopy(REFS)
    refs["references"]["AKIF_CALM_01"]["status"] = "APPROVED"
    with pytest.raises(ReferenceBlocked, match="already has"):
        build_request(refs, CHARS, IDS,
                      {"prompt": "p", "duration": 6, "characters": ["AKIF_USTA"], "expression": ["AKIF_SMILE_01", "AKIF_CALM_01"]})


def test_camera_exception_replaces_only_the_camera_rule():
    d = REFS["direction"]
    prompt = build(characters=["AKIF_USTA"], camera_exception="OUTRO_01")["params"]["prompt"]
    assert d["camera_exceptions"]["OUTRO_01"]["rule"] in prompt and d["camera"] not in prompt
    assert all(rule in prompt for rule in d["rules"])
    with pytest.raises(ReferenceBlocked, match="no approved camera exception"):
        build(characters=["AKIF_USTA"], camera_exception="SOMETHING_ELSE")


def test_start_frame_is_always_the_first_image():
    out = build(characters=["AKIF_USTA"], start_frame="outro/start_frame", expression="AKIF_CALM_01")
    assert out["attached"]["images"] == ["outro/start_frame", "akif/turnaround", "akif/master_face"]
    assert "@Image1 shows the approved opening picture. The shot opens directly on it" in out["params"]["prompt"]


def test_another_model_needs_the_owner():
    assert build(model="muse_video_2_0")["params"]["model"] == "muse_video_2_0"
    with pytest.raises(ReferenceBlocked, match="ask before changing the model"):
        build(model="wan2_7")


def test_an_earlier_take_of_the_scene_is_never_attached():
    with pytest.raises(ReferenceBlocked, match="mistakes come back"):
        build(take_reference="outro/take")


def test_brief_scene_sends_no_notes_and_an_extension_continues_the_clip_before():
    long = build(characters=["AKIF_USTA"], location="YAGLI_DONGE_EXTERIOR", view="facade")["params"]
    p = build(characters=["AKIF_USTA"], location="YAGLI_DONGE_EXTERIOR", view="facade", brief=True, extends="job-1")["params"]
    assert "DIRECTION" in long["prompt"] and "mode" not in long
    assert "DIRECTION" not in p["prompt"] and len(p["prompt"]) < len(long["prompt"]) / 2
    assert p["mode"] == "video_extend" and p["medias"][-1] == {"role": "video_references", "value": "job-1"}
