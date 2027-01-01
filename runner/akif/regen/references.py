"""Builds the full reference attachment for a video request from a scene (D-62..D-64).

The provider does not remember earlier chats, so every request must carry its own references. This module picks them
from the series registry (`references.yaml`) and a private `key -> media id` file, and returns request params plus the
prompt header that says what each attachment is. It never calls a provider and never spends credits.

    python -m akif.regen.references --series ../series/<id> --ids <private.json> --scene scene.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from .identity import identity_block, load_registry, permanent


class ReferenceBlocked(ValueError):
    """The scene cannot be generated with its references: stop, never substitute."""


def load_references(series_dir: str | Path) -> dict:
    return yaml.safe_load((Path(series_dir) / "references.yaml").read_text())


def _approved(refs: dict, code: str, kind: str) -> dict:
    r = refs["references"].get(code)
    if r is None or r["kind"] != kind:
        raise ReferenceBlocked(f"{code}: no such {kind} reference")
    if r["status"] != "APPROVED":
        raise ReferenceBlocked(f"{code}: status is {r['status']}, not APPROVED. {r.get('reason', '')}".strip())
    return r


def _for_character(refs: dict, character: str) -> dict:
    for code, r in refs["references"].items():
        if r["kind"] == "character" and r["character"] == character:
            return _approved(refs, code, "character")
    raise ReferenceBlocked(f"{character}: no master reference registered")


def _id(ids: dict, group: str, key: str) -> str:
    media = ids.get(group, {}).get(key)
    if not media:
        raise ReferenceBlocked(f"{key}: no provider media id in the private {group} map")
    return media


def _direction(refs: dict, cast: list[str], prompt: str, exception: str | None = None, fixed: bool = False, no_close: list[str] = ()) -> list[str]:
    """The series' permanent directing standard: goes into every prompt; retired camera wording blocks the scene."""
    d = refs.get("direction")
    if not d:
        return []
    text = " ".join(prompt.lower().split())
    old = [p for p in d.get("retired_phrases", []) + ([] if fixed else d.get("fixed_phrases", [])) if p in text]
    if old:
        raise ReferenceBlocked(f"retired camera wording in the prompt: {', '.join(old)}")
    camera, people = d["camera_fixed"] if fixed and d.get("camera_fixed") else d["camera"], d.get("characters", {})
    people = {c: [*r, *([d["close"][c]] if c in d.get("close", {}) and c not in no_close else [])] for c, r in people.items()}
    if exception:
        e = d.get("camera_exceptions", {}).get(exception)
        if not e or e["status"] != "APPROVED":
            raise ReferenceBlocked(f"{exception}: no approved camera exception")
        camera, people = e["rule"], {**people, **e.get("characters", {})}
    rules = [camera] + d["rules"] + [r for code in cast for r in people.get(code, [])]
    return ["", "DIRECTION"] + [f"- {r}" for r in rules]


def build_request(refs: dict, characters: dict, ids: dict, scene: dict) -> dict:
    """Scene keys: prompt, duration, characters, speakers, vehicles, location, view, aspect_ratio,
    dialogue_audio (key of a finished dialogue track, replaces the voice samples),
    previous_clip (media or job id of the previous shot, for continuity), style_reference (code of a golden clip),
    expression (code, or list of codes with one per character, of approved expressions; each replaces the pictures of
    its character that it names),
    camera_fixed (the card's camera stands on one spot for a reason, D-89), no_close (people who have no close view in this shot),
    camera_exception (code of a camera rule the owner approved for this scene instead of the series standard),
    start_frame (image key of the still the owner approved as the opening picture; always sent as @Image1, unaltered),
    model (only to state it: another model than the series' one blocks the scene, D-74),
    brief (true = only the pictures and the scene text are sent: no notes, no standing directing rules; the card is still checked),
    extends (request id of a finished clip: the new part continues it, the answer holds only the new seconds),
    allow_two_speakers."""
    model = refs["model"]
    if scene.get("model", model["id"]) != model["id"]:
        raise ReferenceBlocked(f"{scene['model']}: the owner allows only {model['id']}; ask before changing the model")
    people = permanent(characters)
    cast, speakers = scene.get("characters", []), scene.get("speakers", [])
    duration, aspect = scene["duration"], scene.get("aspect_ratio", model["default_aspect"])

    if not model["duration"]["min"] <= duration <= model["duration"]["max"]:
        raise ReferenceBlocked(f"duration {duration}s is outside {model['duration']['min']}-{model['duration']['max']}s")
    if aspect not in model["aspects"]:
        raise ReferenceBlocked(f"aspect ratio {aspect} is not allowed")
    if not set(speakers) <= set(cast):
        raise ReferenceBlocked("every speaker must be in the shot's characters")
    if len(speakers) > 1 and not scene.get("allow_two_speakers"):
        raise ReferenceBlocked("one speaker per clip; two speakers need an explicit allow_two_speakers")

    images: list[tuple[str, str]] = []          # (key, what it is), one entry per distinct image
    notes: list[str] = []
    shown: set[str] = set()                     # characters already described next to an image

    def add(key: str, text: str) -> None:
        for i, (k, t) in enumerate(images):
            if k == key:
                images[i] = (k, f"{t}; also {text}")
                return
        images.append((key, text))

    if scene.get("start_frame"):
        add(scene["start_frame"], "the approved opening picture. The shot opens directly on it: same framing, poses, faces, "
                                  "clothes, light and background. Never mirror, redraw or rearrange it")
    wanted = scene.get("expression") or []
    faces: dict[str, dict] = {}                 # character -> its expression reference
    for code in [wanted] if isinstance(wanted, str) else wanted:
        e = _approved(refs, code, "expression")
        if e["character"] not in cast:
            raise ReferenceBlocked(f"{code}: its character is not in the shot")
        if e["character"] in faces:
            raise ReferenceBlocked(f"{code}: {e['character']} already has an expression reference")
        faces[e["character"]] = e

    for code in cast:
        if code not in people:
            raise ReferenceBlocked(f"{code}: not a permanent character")
        r = _for_character(refs, code)
        pictures = r["images"]
        if face := faces.get(code):
            replaced = [face["replaces"]] if isinstance(face["replaces"], str) else face["replaces"]
            pictures = [i for i in pictures if i["key"] not in replaced] + face["images"]
        for img in pictures:
            who = "the same character" if code in shown else people[code]["prompt_description"]
            add(img["key"], f"{who} ({img['use']})")
            shown.add(code)
        notes += r.get("notes", [])
    for code in scene.get("vehicles", []):
        r = _approved(refs, code, "vehicle")
        for img in r["images"]:
            add(img["key"], img["use"])
        notes += r.get("notes", [])
    if scene.get("location"):
        r = _approved(refs, scene["location"], "location")
        view = scene.get("view", r["default_view"])
        if view not in r["views"]:
            raise ReferenceBlocked(f"{scene['location']}: unknown view {view}, choose from {', '.join(r['views'])}")
        v = r["views"][view]
        add(v["key"], v["use"])                 # one view only: several room images make the model mix them
        notes += r.get("notes", [])
        if v.get("rented_sign"):
            notes.append(r["rented_sign_note"])

    audios: list[tuple[str, str]] = []
    if scene.get("dialogue_audio"):
        audios.append((scene["dialogue_audio"], "the finished dialogue. Copy the audio as is and match the lips to it"))
    else:
        for code in speakers:
            voice = _for_character(refs, code).get("voice", {})
            if voice.get("status") != "APPROVED":
                raise ReferenceBlocked(f"{code}: no approved voice reference")
            audios.append((voice["key"], f"the voice of {people[code]['prompt_description']}. Use only its timbre, not its words"))

    videos: list[tuple[str, str]] = []          # (media id, what it is)
    if scene.get("extends"):
        videos.append((scene["extends"], "the part before this one. Continue it: same people, clothes, things, light and look"))
    if scene.get("previous_clip"):
        videos.append((scene["previous_clip"], "the previous shot. Continue from its last moment with the same positions, clothes and light"))
    if scene.get("take_reference"):          # tested 2026-12-29: the model repeats the whole take, camera and framing included
        raise ReferenceBlocked("an earlier take of the same scene is copied as a whole, so its mistakes come back")
    if scene.get("style_reference"):
        v = _approved(refs, scene["style_reference"], "style")["video"]
        videos.append((_id(ids, "video", v["key"]), v["use"]))
    for name, items, limit in (("image", images, model["max_images"]), ("audio", audios, model["max_audios"]),
                               ("video", videos, model["max_videos"])):
        if len(items) > limit:
            raise ReferenceBlocked(f"{len(items)} {name} references, the model takes {limit}")

    head = ["REFERENCES"]
    head += [f"@Image{i} shows {text}." for i, (_, text) in enumerate(images, 1)]
    head += [f"@Audio{i} is {text}." for i, (_, text) in enumerate(audios, 1)]
    head += [f"@Video{i} is {text}." for i, (_, text) in enumerate(videos, 1)]
    if scene.get("brief"):
        head += ["Faces, body sizes and clothes stay exactly as in the references."]
    elif cast:
        head += ["Do not redesign anyone. Faces, proportions and clothes match the references in every frame.",
                 identity_block(characters, cast, described=True)]
    rules = _direction(refs, cast, scene["prompt"], scene.get("camera_exception"), bool(scene.get("camera_fixed")), scene.get("no_close", []))
    if not scene.get("brief"):
        head += [f"- {n}" for n in notes] + rules

    medias = [{"role": "image_references", "value": _id(ids, "images", k)} for k, _ in images]
    medias += [{"role": "audio_references", "value": _id(ids, "audio", k)} for k, _ in audios]
    medias += [{"role": "video_references", "value": v} for v, _ in videos]
    return {
        "params": {"model": model["id"], "duration": duration, "aspect_ratio": aspect, "resolution": model["resolution"],
                   **({"mode": "video_extend"} if scene.get("extends") else {}), "medias": medias, "prompt": "\n".join(head) + "\n\nSCENE\n" + scene["prompt"].strip()},
        "attached": {"images": [k for k, _ in images], "audio": [k for k, _ in audios], "video": [v for v, _ in videos]},
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--series", required=True)
    p.add_argument("--ids", required=True, help="private JSON: {images, audio, video: {key: id}}")
    p.add_argument("--scene", required=True)
    a = p.parse_args()
    try:
        out = build_request(load_references(a.series), load_registry(a.series),
                            json.loads(Path(a.ids).read_text()), json.loads(Path(a.scene).read_text()))
    except ReferenceBlocked as e:
        raise SystemExit(f"BLOCKED: {e}")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
