"""Higgsfield package generator: one copyable message, canon rules enforced."""
from akif.packages.generator import build, build_episode, load_context

CTX = load_context()

BASE = {
    "episode": "EP01", "scene": "EP01_SC03", "duration_s": 10,
    "location": {"description": "inside the small car-repair shop, a silver sedan raised on a red two-post lift", "ref": "reference/paket/I1.png"},
    "characters": [
        {"code": "AKIF_USTA", "position": "left of centre, under the car", "action": "He wipes his hands on the rag and looks up.", "speaks": True},
        {"code": "SEYMUR", "position": "right of centre, half a step behind", "action": "He holds an old water pump with both hands."},
    ],
    "start_state": "car on the lift, the short mechanic under it holding a torch",
    "end_state": "the short mechanic points the torch at the pump",
    "camera": {"size": "medium two-shot", "angle": "eye level", "movement": "slow push-in"},
    "acting": "He freezes for a beat, then shakes his head once.", "expressions": "eyebrows up, half smile",
    "dialogue": {"line": "Ayə, bu nasos təzə deyil ki!"},
    "negatives": ["no third person by the lift"],
}


def test_single_copyable_message_with_everything():
    p = build(BASE, CTX)
    assert p.ok, p.blockers
    m = p.message
    for s in ["EP01", "EP01_SC03", "10 san", "Muse Video 2.0", "16:9", "10 kredit", "PROMPT:", "Ayə, bu nasos təzə deyil ki!",
              "reference/akif-sheet-v2.png", "9:16 crop", "keeps his mouth closed", "no on-screen text", "Yenidən generasiya"]:
        assert s in m, s
    assert p.expected_credits == 10
    assert len(m) < 4096


def test_names_never_in_prompt_and_turkish_flagged():
    bad = {**BASE, "acting": "Akif freezes, Seymur smiles."}
    p = build(bad, CTX)
    assert not p.ok and any(b.startswith("character_name_in_prompt") for b in p.blockers)
    tr = {**BASE, "dialogue": {"line": "Tamam abi, şimdi bakalım"}}
    assert any(b.startswith("turkish_words_in_dialogue") for b in build(tr, CTX).blockers)


def test_one_speaker_and_approved_refs_only():
    two = {**BASE, "characters": [dict(c, speaks=True) for c in BASE["characters"]]}
    assert "more_than_one_speaker" in build(two, CTX).blockers
    alex = {**BASE, "characters": BASE["characters"] + [{"code": "ALEXANDER_DMITRIEV", "position": "in the doorway"}]}
    reg = {**CTX["registry"], "ALEXANDER_DMITRIEV": {**CTX["registry"]["ALEXANDER_DMITRIEV"], "visual_refs": {"status": "PENDING"}}}
    assert "visual_reference_not_approved:ALEXANDER_DMITRIEV" in build(alex, {**CTX, "registry": reg}).blockers


def test_continuity_between_scenes_and_temporary_customer():
    cust = {"code": "CUSTOMER_01", "prompt_description": "a slim man of about 40 with a moustache in a navy jacket", "display_name": "Rauf", "aliases": ["rauf"]}
    s1 = {**BASE, "scene": "EP01_SC01"}
    s2 = {**BASE, "scene": "EP01_SC02", "start_state": "something else", "temporary_characters": [cust],
          "characters": [{"code": "CUSTOMER_01", "position": "centre", "speaks": True}], "dialogue": {"line": "Usta, maşın hazırdır?"}}
    pk = build_episode([s1, s2], CTX)
    assert pk[0].ok and "continuity_start_state_differs_from_previous_end_state" in pk[1].blockers
    s2["start_state"] = s1["end_state"]
    pk = build_episode([s1, s2], CTX)
    assert pk[1].ok, pk[1].blockers
    assert "Rauf" not in pk[1].message.split("PROMPT:")[1].split("Replika")[0]
