"""The technical card of one clip (D-87): state of the scene, camera, second-by-second actions, dialogue, physics, continuity.

The card is the source of the prompt: `prompt()` writes it, nobody types it. Because positions are points on the fixed map of the place
(`series/<id>/memory/places.yaml`), the code can compute who stands left or right for this camera, which side of a car is seen, whether the
camera has crossed the line and whether the clip begins where the one before it ended. The map is a sketch: it holds order and
direction, not metres. Format and example: docs/EPISODE_PIPELINE.md.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import yaml

HALF_VIEW = {24: 37, 28: 33, 35: 27, 50: 20, 85: 12}                          # degrees to each side, by lens (16:9)
FIXED = ("call", "short", "ref", "kind", "words")                                      # what a thing is; everything else is its state
STATE = {"person": ("at", "faces", "pose", "left", "right", "clothes"), "car": ("at", "faces", "height", "bonnet", "doors", "windows", "engine"), "prop": ()}
PLACED = ("at", "faces", "pose", "left", "right", "in", "rests_on")                 # may change in a time jump, the rest may not
LIGHT = ("source", "from", "weather")
CAMERA = ("at", "height", "aims", "lens", "focus", "background", "move", "speed")
SPEAKS = r"\b(?:says?|talks?|speaks?|whispers?|answers?|replies|mutters?|shouts?|asks?)\b"
# words in an action that need a physics entry of that kind
NEEDS = {"liquid": r"\b(?:pours?|spills?|sips?|drips?|splash\w*)\b", "air": r"\b(?:smoke|steam|wind|exhaust|dust)\b", "lift": r"\b(?:lift platform|two-post lift|car lift|jack)\b",
         "tow": r"\btow(?:s|ing|ed)?\b[^.]{0,40}\brope\b|\btow rope\b"}
CHECKED_FIRST = ("suspension", "lift", "tow")                                 # difficult car mechanics: looked up before a credit is spent
COUNT = {2: "two", 3: "three", 4: "four", 5: "five"}


class CardError(ValueError):
    pass


def places(series: Path) -> dict:
    return yaml.safe_load((series / "memory" / "places.yaml").read_text())["places"]


def listed(x) -> list:
    return x if isinstance(x, list) else [] if x in (None, "") else [x]


# ---------- shape: is everything written down? ----------

def shape(card: dict, scene: dict, maps: dict) -> list[str]:
    """What is missing. Only a complete card is computed any further."""
    out = [f"card.{k} is missing" for k in ("purpose", "story", "setting", "map", "light", "things", "shots", "beats", "sounds") if k not in card]
    out += [f"card.{k}: write the clip, or null when there is none" for k in ("after", "before") if k not in card]
    if out:
        return out
    if card["map"] not in maps:
        return [f"card.map: unknown place {card['map']}, choose from {', '.join(maps)}"]
    if scene.get("location") and scene["location"] not in maps[card["map"]]["references"]:
        out.append(f"card.map {card['map']} is not the place of the reference {scene['location']}")
    out += [f"card.light.{k} is missing" for k in LIGHT if not card["light"].get(k)]
    for n, t in card["things"].items():
        if t.get("kind") not in STATE:
            out.append(f"card.things.{n}.kind: person, car or prop")
            continue
        out += [f"card.things.{n}.{k} is missing" for k in ("call", *STATE[t["kind"]]) if t.get(k) in (None, "")]
        if t["kind"] == "prop" and sum(k in t for k in ("at", "rests_on", "in")) != 1:
            out.append(f"card.things.{n}: exactly one of at (a point), rests_on (THING.part) or in (PERSON.right)")
    for i, s in enumerate(card["shots"], 1):
        out += [f"card.shots {i}: {k} is missing" for k in ("from", "to", "size", "camera") if k not in s]
        out += [f"card.shots {i}: camera.{k} is missing" for k in CAMERA if s.get("camera", {}).get(k) in (None, "")]
        if not any(s.get(k) for k in ("left", "right", "centre")):
            out.append(f"card.shots {i}: who is on the left, right or in the centre of the picture")
        if s.get("camera", {}).get("lens", 35) not in HALF_VIEW:
            out.append(f"card.shots {i}: lens is one of {', '.join(map(str, HALF_VIEW))} mm")
    for i, b in enumerate(card["beats"], 1):
        out += [f"card.beats {i}: {k} is missing" for k in ("from", "to", "does") if b.get(k) in (None, "")]
    return out


# ---------- state ----------

def start(card: dict) -> dict:
    s = {f"{n}.{k}": v for n, t in card["things"].items() for k, v in t.items() if k not in FIXED}
    return s | {f"light.{k}": v for k, v in card["light"].items()}


def apply(state: dict, change: dict) -> dict:
    """A thing is in one place only: a new hand, surface or point ends the old one."""
    s = dict(state)
    for k, v in change.items():
        n, _, f = k.rpartition(".")
        if f in ("at", "rests_on", "in"):
            for g in ("rests_on", "in", "at"):
                if g != f:
                    s.pop(f"{n}.{g}", None)
        s[k] = v
    return s


def at_second(card: dict, t: float) -> dict:
    s = start(card)
    for b in card["beats"]:
        if b["to"] <= t + 1e-6:
            s = apply(s, b.get("set", {}))
    return s


def end(card: dict) -> dict:
    return at_second(card, math.inf)


def point(name, card: dict, state: dict, place: dict, seen: tuple = ()) -> tuple[float, float] | None:
    """Where a thing, a landmark or a point is on the map."""
    if isinstance(name, (list, tuple)):
        return float(name[0]), float(name[1])
    if name in place["landmarks"]:
        return tuple(map(float, place["landmarks"][name]["at"]))
    n = str(name).split(".")[0]
    if n in seen or n not in card["things"]:
        return None
    for k in ("at", "rests_on", "in"):
        if f"{n}.{k}" in state:
            return point(state[f"{n}.{k}"], card, state, place, (*seen, n))
    return None


def cross(a, b) -> float:
    return a[0] * b[1] - a[1] * b[0]


def minus(a, b) -> tuple[float, float]:
    return a[0] - b[0], a[1] - b[1]


def turn(d, v) -> float:
    """Degrees from direction d to v; plus is to the right of the picture."""
    return -math.degrees(math.atan2(cross(d, v), d[0] * v[0] + d[1] * v[1]))


def between(a, b, p, reach: float = .2) -> bool:
    """Is p on the line of sight from a to b?"""
    d = minus(b, a)
    k = ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / max(d[0] ** 2 + d[1] ** 2, 1e-9)
    return .05 < k < .95 and math.dist(p, (a[0] + k * d[0], a[1] + k * d[1])) < reach


# ---------- the locks ----------

def near(a, b, reach: float) -> bool:
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return math.dist(a, b) <= reach
    return " ".join(str(a).lower().split()) == " ".join(str(b).lower().split())


def join(old: dict, new: dict, cfg: dict) -> list[str]:
    """CONTINUITY LOCK: every difference between the end of one clip and the start of the next needs a reason (`continuity`)."""
    out, why = [], new.get("continuity", {})
    a, b = end(old), start(new)
    same_place, jump = old["map"] == new["map"], len(str(new.get("jump", ""))) >= 10

    def ask(k: str, x, y):
        if len(str(why.get(k, ""))) < 10:
            out.append(f"{k}: «{x}» at the end of the clip before, «{y}» here. Keep it, or give the reason in card.continuity")

    for n in sorted({*old["things"], *new["things"]}):
        x, y = old["things"].get(n), new["things"].get(n)
        if x and y:
            for k in ("call", "ref", "kind"):
                if k == "ref" and set(listed(x.get(k))) & set(listed(y.get(k))):
                    continue
                if x.get(k) != y.get(k):
                    ask(f"{n}.{k}", x.get(k), y.get(k))
            for k in sorted({q.split(".", 1)[1] for q in (*a, *b) if q.startswith(n + ".")}):
                if k in PLACED and (jump or k in ("at", "faces") and not same_place):
                    continue
                p, q = a.get(f"{n}.{k}"), b.get(f"{n}.{k}")
                if not near(p, q, cfg["same_spot"]):
                    ask(f"{n}.{k}", p, q)
        elif same_place and not jump:
            ask(n, "there" if x else "not there", "there" if y else "not there")
    for k in LIGHT:
        if same_place and not jump and not near(a[f"light.{k}"], b[f"light.{k}"], 0):
            ask(f"light.{k}", a[f"light.{k}"], b[f"light.{k}"])
    return out


def view(shot: dict, card: dict, place: dict) -> dict:
    """What this camera sees: degrees from the middle of the picture for every thing, the side of the cars, the movements."""
    st, c = at_second(card, shot["from"]), shot["camera"]
    cam, aim = point(c["at"], card, st, place), point(c["aims"], card, st, place)
    if not aim or not cam:
        raise CardError(f"shot from {shot['from']} s: the camera or its target is not on the map")
    if math.dist(cam, aim) < 1e-6:
        raise CardError(f"shot from {shot['from']} s: the camera stands on its own target")
    d, out = minus(aim, cam), {"cam": cam, "dir": minus(aim, cam), "angle": {}, "cars": {}, "moves": []}
    for n, t in card["things"].items():
        p = point(n, card, st, place)
        if p and math.dist(p, cam) > 1e-6:
            out["angle"][n] = turn(d, minus(p, cam))
        nose = point(st.get(f"{n}.faces"), card, st, place) if t["kind"] == "car" else None
        if nose and p:
            nose = minus(nose, p)
            k = turn(nose, minus(cam, p))                                    # where the camera is, seen from the driver's seat
            side = "front" if abs(k) < 20 else "rear" if abs(k) > 160 else "RIGHT side" if k > 0 else "LEFT side"
            w = cross(nose, d)
            slant = w / max(math.hypot(*nose) * math.hypot(*d), 1e-9)          # 0: the car stands along the line of sight
            ends = "almost straight away from us" if nose[0] * d[0] + nose[1] * d[1] > 0 else "almost straight towards us"
            out["cars"][n] = {"side": side, "nose": None if side in ("front", "rear") else f"to the {'RIGHT' if w > 0 else 'LEFT'} of the picture" if abs(slant) > .35 else ends}
    for b in card["beats"]:
        if shot["from"] - 1e-6 <= b["from"] < shot["to"] - 1e-6:
            was = at_second(card, b["from"])
            for k, v in b.get("set", {}).items():
                n, _, f = k.rpartition(".")
                p, q = (point(n, card, was, place), point(v, card, was, place)) if f == "at" else (None, None)
                if p and q and math.dist(p, q) > .3:
                    m = minus(q, p)
                    out["moves"].append({"thing": n, "to": "RIGHT" if cross(m, d) > .15 * math.hypot(*d) * math.hypot(*m) else
                                         "LEFT" if cross(m, d) < -.15 * math.hypot(*d) * math.hypot(*m) else None, "way": m, "beat": b, "was": was})
    return out


def line_side(shot: dict, pair: list, card: dict, place: dict) -> int:
    st = at_second(card, shot["from"])
    a, b, c = (point(x, card, st, place) for x in (*pair, shot["camera"]["at"]))
    if not (a and b and c):
        return 0
    v = cross(minus(b, a), minus(c, a)) / max(math.dist(a, b) * math.dist(a, c), 1e-6)
    return 0 if abs(v) < .08 else 1 if v > 0 else -1


def camera_lock(card: dict, place: dict, before: dict | None) -> list[str]:
    """Is the picture possible on this map, and does it stay on one side of the line (180 degrees)?"""
    out, seen, went = [], None, {}
    people = [n for n, t in card["things"].items() if t["kind"] == "person"]
    pair = card.get("line") or (people[:2] if len(people) > 1 else None)
    w, h = place["size"]
    if before and before["map"] == card["map"] and not card.get("jump"):
        old, last = view(before["shots"][-1], before, place), before["shots"][-1]
        went = {m["thing"]: m["to"] for m in old["moves"] if m["to"]}
        if pair and all(p in before["things"] or p in place["landmarks"] for p in pair):
            seen = line_side(last, pair, before, place) or None
    for i, s in enumerate(card["shots"], 1):
        v, c, free = view(s, card, place), s["camera"], len(str(s.get("crosses", ""))) >= 10
        for p in [v["cam"]] + ([point(c["to"], card, start(card), place)] if c.get("to") else []):
            if not p or not (0 <= p[0] <= w and 0 <= p[1] <= h):
                out.append(f"shot {i}: the camera stands outside the place")
        named = {n: side for side in ("left", "centre", "right") for n in listed(s.get(side))}
        half = HALF_VIEW[c["lens"]]
        for n in named:
            if n not in v["angle"]:
                out.append(f"shot {i}: {n} is in the picture but not on the map")
            elif abs(v["angle"][n]) > half + 8 and n != s.get("foreground"):
                out.append(f"shot {i}: this camera does not see {n} ({abs(v['angle'][n]):.0f} degrees off the middle, a {c['lens']} mm lens shows {half})")
            p = point(n, card, at_second(card, s["from"]), place)
            for l, m in place["landmarks"].items():
                if p and m.get("solid") and n in v["angle"] and between(v["cam"], p, m["at"]):
                    out.append(f"shot {i}: {m['call']} stands between the camera and {n}")
        rank = {"left": 0, "centre": 1, "right": 2}
        for a in named:
            for b in named:
                if rank[named[a]] < rank[named[b]] and a in v["angle"] and b in v["angle"] and v["angle"][a] > v["angle"][b] + 3:
                    out.append(f"shot {i}: from this camera {a} stands to the RIGHT of {b}, the card says {named[a]} and {named[b]}")
        missing = [n for n in people if n not in named and n not in listed(s.get("out"))]
        if missing:
            out.append(f"shot {i}: {', '.join(missing)}: in the picture (left, centre, right) or not (out)?")
        for l in listed(s.get("behind")):
            if l not in place["landmarks"]:
                out.append(f"shot {i}: {l} is not a landmark of this place")
            elif abs(turn(v["dir"], minus(place["landmarks"][l]["at"], v["cam"]))) > half + 12:
                out.append(f"shot {i}: {l} cannot be behind them, it is outside this camera's view")
        if pair and (side := line_side(s, pair, card, place)):
            if seen and side != seen and not free:
                out.append(f"shot {i}: the camera crosses the line between {pair[0]} and {pair[1]}, left and right would swap. Move it, or give the reason in `crosses`")
            seen = side
        for m in v["moves"]:
            if m["to"] and went.get(m["thing"]) not in (None, m["to"]) and not free:
                out.append(f"shot {i}: {m['thing']} moves to the {m['to']} of the picture, before it moved to the {went[m['thing']]}")
            if m["to"]:
                went[m["thing"]] = m["to"]
    return out


def physics_lock(card: dict, place: dict, cfg: dict) -> list[str]:
    out, things, given = [], card["things"], card.get("physics", [])
    kinds = {p.get("kind") for p in given}
    for i, p in enumerate(given, 1):
        if p.get("of") not in things or not p.get("kind"):
            out.append(f"card.physics {i}: kind and of (a thing of the card) are needed")
        if p.get("kind") in CHECKED_FIRST and len(str(p.get("verified", ""))) < 40:
            out.append(f"card.physics {i}: {p.get('kind')} is difficult car mechanics. Look up how it really moves and write it in `verified` (range, speed, what stays on the ground)")
        if p.get("kind") not in ("suspension",) and len(str(p.get("how", ""))) < 15:
            out.append(f"card.physics {i}: `how` it moves, touches or falls")
    st = start(card)
    for b in [{"from": 0, "to": 0, "set": {}}, *card["beats"]]:
        was, st = st, apply(st, b.get("set", {}))
        span = f"{b['from']:g}-{b['to']:g} s"
        for k, v in b.get("set", {}).items():
            n, _, f = k.rpartition(".")
            if n not in things:
                out.append(f"beat {span}: {k} is not a thing of the card")
                continue
            if things[n]["kind"] == "car" and f == "height":
                if "suspension" not in kinds:
                    out.append(f"beat {span}: {n} changes its height, card.physics needs an entry of the kind suspension")
                if b["to"] - b["from"] < cfg["rise_min"]:
                    out.append(f"beat {span}: air suspension needs at least {cfg['rise_min']} s, this is a jump")
            if things[n]["kind"] == "car" and f == "at" and not isinstance(v, str):
                p, q, nose = point(n, card, was, place), point(v, card, was, place), point(was.get(f"{n}.faces"), card, was, place)
                if nose and p and q:
                    m, d = minus(q, p), minus(nose, p)
                    c = (m[0] * d[0] + m[1] * d[1]) / max(math.hypot(*m) * math.hypot(*d), 1e-6)
                    if abs(c) < .7:
                        out.append(f"beat {span}: {n} would slide sideways, a car rolls along its nose")
                    elif c < 0 and not b.get("reverse"):
                        out.append(f"beat {span}: {n} rolls backwards. Write `reverse: true` if that is meant")
            if things[n]["kind"] == "prop" and f in ("in", "rests_on", "at"):
                hands = {str(x).split(".")[0] for x in (was.get(f"{n}.in"), v if f == "in" else None) if x} & {t for t in things if things[t]["kind"] == "person"}
                if not hands & set(listed(b.get("who"))):
                    out.append(f"beat {span}: {n} changes its place, but nobody in `who` holds or takes it")
        full: dict[str, str] = {}
        for n, t in things.items():
            if t["kind"] != "prop":
                continue
            w = st.get(f"{n}.in") or st.get(f"{n}.rests_on")
            if w and str(w).split(".")[0] not in {**things, **place["landmarks"]}:
                out.append(f"beat {span}: {n} is at {w}, which is not in the card")
            if (w := st.get(f"{n}.in")) and str(w).endswith((".left", ".right")):
                if w in full:
                    out.append(f"beat {span}: {full[w]} and {n} are in the same hand ({w})")
                full[w] = n
    text = " ".join(b["does"] for b in card["beats"])
    out += [f"the actions contain «{m[0]}»: card.physics needs an entry of the kind {k}" for k, p in NEEDS.items() if k not in kinds and (m := re.search(p, text, re.I))]
    return list(dict.fromkeys(out))


def action_lock(card: dict, seconds: float, cfg: dict) -> list[str]:
    out, b, shots = [], card["beats"], card["shots"]
    if not b or b[0]["from"] or abs(b[-1]["to"] - seconds) > .05 or any(abs(x["to"] - y["from"]) > .05 for x, y in zip(b, b[1:])):
        out.append(f"the actions do not cover the {seconds:g} s without gaps: " + ", ".join(f"{x['from']:g}-{x['to']:g}" for x in b))
    for x in b:
        n = x["to"] - x["from"]
        if not cfg["beat_min"] <= n <= cfg["beat_max"]:
            out.append(f"action {x['from']:g}-{x['to']:g} s: {n:.1f} s, one action takes {cfg['beat_min']}-{cfg['beat_max']} s; split it or join it")
        if any(x["from"] < s["to"] - .05 and x["to"] > s["to"] + .05 for s in shots):
            out.append(f"action {x['from']:g}-{x['to']:g} s runs over a cut")
        out += [f"action {x['from']:g}-{x['to']:g} s: {w} is not a thing of the card" for w in listed(x.get("who")) if w not in card["things"]]
    a, z = card["story"]
    if z <= a:
        out.append("card.story: [first second, last second] in the finished story")
    return out


def dialogue_lock(card: dict, scene: dict, lines: list[dict], spoken: list[dict]) -> list[str]:
    """Who speaks when, how, to whom, and what the others do meanwhile."""
    out, cast, notes = [], scene.get("characters", []), card.get("lines", {})
    out += [f"card.lines.{i}: the plan has no such line in this clip" for i in notes if i not in {l["id"] for l in lines}]
    long = {r["id"]: r for r in spoken}
    for l in lines:
        n = notes.get(l["id"])
        if not n:
            out.append(f"card.lines.{l['id']}: to (second), feeling, pace, looks_at, others")
            continue
        out += [f"card.lines.{l['id']}.{k} is missing" for k in ("to", "feeling", "pace", "looks_at") if n.get(k) in (None, "")]
        if n.get("to") and abs(n["to"] - long[l["id"]]["to"]) > .2:
            out.append(f"card.lines.{l['id']}.to: the recording ends at {long[l['id']]['to']} s, not {n['to']}")
        if n.get("looks_at") and n["looks_at"] != "lens" and n["looks_at"] not in card["things"]:
            out.append(f"card.lines.{l['id']}.looks_at: a thing of the card, or lens")
        for c in cast:
            if c == l["who"]:
                continue
            r = str(n.get("others", {}).get(c, ""))
            if len(r) < 10:
                out.append(f"card.lines.{l['id']}.others.{c}: the silent reaction")
            elif re.search(SPEAKS, r, re.I):
                out.append(f"card.lines.{l['id']}.others.{c}: «{r}» makes a silent person speak")
        s = next((s for s in card["shots"] if s["from"] <= l["at"] < s["to"]), None)
        if s and l["who"] not in [x for k in ("left", "centre", "right") for x in listed(s.get(k))] and len(str(n.get("unseen", ""))) < 10:
            out.append(f"{l['id']}: {l['who']} speaks but is not in the picture (reason in `unseen`)")
    return out


def cast_lock(card: dict, scene: dict) -> list[str]:
    """The card and the attached references name the same people and things."""
    people = {n for n, t in card["things"].items() if t["kind"] == "person"}
    refs = {r for t in card["things"].values() for r in listed(t.get("ref"))}
    out = []
    if people != set(scene.get("characters", [])):
        out.append(f"people of the card and of the references differ: {', '.join(sorted(people ^ set(scene.get('characters', []))))}")
    if miss := refs - set(scene.get("vehicles", [])):
        out.append(f"references named in the card but not attached: {', '.join(sorted(miss))}")
    if more := set(scene.get("vehicles", [])) - refs - {card.get("last_frame")} - set(card.get("extra_refs", {})):
        out.append(f"attached references that belong to nothing in the card: {', '.join(sorted(more))}")
    return out


def neighbours(cards: dict[str, dict], clip: str) -> tuple[str | None, list[str]]:
    a = cards[clip].get("after")
    return (a if a in cards else None), [c for c, k in cards.items() if c != clip and k.get("after") == clip]


def inherit(cards: dict[str, dict], clip: str, seen: tuple = ()) -> dict:
    """What the card leaves out continues from the clip before: things listed with `{}` or with some keys only."""
    card = cards[clip]
    a = card.get("after")
    if a not in cards or not isinstance(card.get("things"), dict):
        return card
    if clip in seen:
        raise CardError(f"`after` goes round in a circle: {' > '.join((*seen, clip))}")
    old = inherit(cards, a, (*seen, clip))
    if not all(k in old for k in ("things", "light", "beats", "map")):
        return card
    last, things = end(old), {}
    for n, t in card["things"].items():
        t = t or {}
        if n in old["things"]:
            keep = {k: v for k, v in old["things"][n].items() if k in FIXED} | {k.split(".", 1)[1]: v for k, v in last.items() if k.startswith(n + ".")}
            if set(t) & {"at", "rests_on", "in"}:
                keep = {k: v for k, v in keep.items() if k not in ("at", "rests_on", "in")}
            if old["map"] != card.get("map"):
                keep.pop("at", None)
            t = keep | t
        things[n] = t
    light = {k.split(".", 1)[1]: v for k, v in last.items() if k.startswith("light.")} | (card.get("light") or {}) if old["map"] == card.get("map") else card.get("light", {})
    return card | {"things": things, "light": light, "setting": card.get("setting", old["setting"] if old["map"] == card.get("map") else None)}


def check(cards: dict[str, dict], clip: str, scene: dict, lines: list[dict], spoken: list[dict], maps: dict, cfg: dict) -> list[str]:
    """Everything that is wrong with one card, on its own and next to its neighbours. `cards` are the inherited cards of the plan."""
    card = cards[clip]
    if out := shape(card, scene, maps):
        return out
    before, after = neighbours(cards, clip)
    ok = lambda c: c and not shape(cards[c], {}, maps)
    try:
        old = cards[before] if ok(before) else None
        out = cast_lock(card, scene) + action_lock(card, scene["duration"], cfg) + camera_lock(card, maps[card["map"]], old)
        out += physics_lock(card, maps[card["map"]], cfg) + dialogue_lock(card, scene, lines, spoken)
        if old:
            out += [f"{before} > {clip}: {x}" for x in join(old, card, cfg)]
        for c in after:
            if ok(c):
                out += [f"{clip} > {c}: {x}" for x in join(card, cards[c], cfg)]
        return out
    except CardError as e:
        return [str(e)]
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        return [f"the card cannot be computed ({type(e).__name__}: {e}); compare it with the example in docs/EPISODE_PIPELINE.md"]


def stamp(cards: dict[str, dict], clip: str) -> str:
    """Changes when the card or one of its neighbours changes: a passed preflight then no longer counts."""
    a, b = neighbours(cards, clip)
    return hashlib.sha256(json.dumps([cards.get(c) for c in (clip, a, *b)], sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


# ---------- the prompt ----------

def words(card: dict, n: str, k: str, v) -> str:
    return str(card["things"][n].get("words", {}).get(v, v) if isinstance(v, str) else v)


def name(card: dict, x: str) -> str:
    n, _, part = str(x).partition(".")
    t = card["things"].get(n, {})
    c = t.get("short") or t.get("call") or str(x).replace("_", " ")
    return f"{part.replace('_', ' ')} of {c}" if part else c


def cap(t: str) -> str:
    return t[:1].upper() + t[1:]


def holds(card: dict, st: dict, n: str) -> str:
    """Both hands, in words; a prop in a hand is written there."""
    out = []
    for h in ("left", "right"):
        p = next((q for q in card["things"] if st.get(f"{q}.in") == f"{n}.{h}"), None)
        out.append(f"{h} hand " + (f"holding {name(card, p)}" if p else str(st.get(f"{n}.{h}", "empty"))))
    return ", ".join(out)


def describe(card: dict, st: dict, only: set[str] | None = None) -> list[str]:
    """The state in sentences. `only`: just the things and keys that have changed."""
    out = []
    for n, t in card["things"].items():
        keys = [k for k in (q.split(".", 1)[1] for q in st if q.startswith(n + ".")) if only is None or f"{n}.{k}" in only]
        touched = only is not None and any(k.startswith(n + ".") or str(st.get(k)).startswith(n + ".") for k in only)
        if only is not None and not touched:
            continue
        bits = []
        if t["kind"] == "person":
            bits += [str(st[f"{n}.pose"])] if "pose" in keys else []
            bits += [str(st[f"{n}.clothes"])] if "clothes" in keys and st[f"{n}.clothes"] != "as in the references" else []
            f = st.get(f"{n}.faces")
            bits += [f"facing {name(card, f)}"] if "faces" in keys and isinstance(f, str) else []
            if only is not None or holds(card, st, n) != "left hand hanging, right hand hanging":      # the usual is not worth words
                bits.append(holds(card, st, n))
        else:
            if "rests_on" in keys:
                bits.append(f"on the {name(card, st[f'{n}.rests_on'])}")
            if "in" in keys:
                w, _, part = str(st[f"{n}.in"]).partition(".")
                bits.append(f"in the {part.replace('_', ' ')}{' hand' if part in ('left', 'right') else ''} of {name(card, w)}")
            for k in keys:
                if k not in ("at", "rests_on", "in", "faces"):
                    v, plain = words(card, n, k, st[f"{n}.{k}"]), str(st[f"{n}.{k}"])
                    if v != plain or only is not None or plain not in ("closed", "normal"):          # the usual is not worth words
                        bits.append(v if v != plain else f"{k} {v}")
        if bits:
            out.append(f"{cap(t['call'])}: {', '.join(bits)}.")
    return out


def prompt(card: dict, scene: dict, lines: list[dict], place: dict) -> str:
    """The scene text for the provider, written from the card. Wording that repaired a fault before is built in."""
    L, T = card["light"], card["things"]
    cast = [n for n in T if T[n]["kind"] == "person"]
    first, last = start(card), end(card)
    changed = {k for k in last if last[k] != first.get(k) and not k.endswith(".at")}
    p = [f"{'An' if scene['duration'] in (8, 11) else 'A'} {scene['duration']:g}-second scene from a warm neighbourhood comedy, 16:9, {card['setting']}. {card['purpose'].rstrip('.')}.",
         f"Light: {L['source']}, coming from {place['landmarks'].get(L['from'], {}).get('call', L['from'])}, {L['weather']}; it stays the same in every shot.",
         "AT THE START. " + " ".join(describe(card, first))]
    if changed:
        p.append("AT THE END. " + " ".join(describe(card, last, changed)))
    if cast:
        p.append("He is alone, nobody else is in the picture." if len(cast) == 1 else f"Only these {COUNT.get(len(cast), len(cast))} people. Nobody changes his side of the picture during a shot.")
    p.append("")
    for i, s in enumerate(card["shots"], 1):
        c, v = s["camera"], view(s, card, place)
        head = "ONE CONTINUOUS SHOT" if len(card["shots"]) == 1 else f"SHOT {i}"
        pos = [f"{name(card, n)} {w}" for k, w in (("left", "on the LEFT"), ("centre", "in the centre"), ("right", "on the RIGHT")) for n in listed(s.get(k))]
        t = [f"{head} ({s['from']:g}-{s['to']:g} s): {s['size']}, the camera {c['height']}, {c['speed']} {c['move']}, {c['lens']} mm lens, focus on {name(card, c['focus'])}, {c['background']}.",
             cap(", ".join(pos)) + "."]
        if b := listed(s.get("behind")):
            t.append(f"Behind them: {', '.join(place['landmarks'][x]['call'] for x in b)}.")
        named = [n for k in ("left", "centre", "right") for n in listed(s.get(k))]
        for n, car in v["cars"].items():
            if n in named or abs(v["angle"].get(n, 180)) <= HALF_VIEW[c["lens"]]:
                t.append(f"We see {name(card, n)} from the {car['side']}." if car["nose"] is None else f"We see the {car['side']} of {name(card, n)}, its nose points {car['nose']}.")
        t += [f"({b['from']:g}-{b['to']:g} s) {cap(b['does'].rstrip('.'))}." for b in card["beats"] if s["from"] - .05 <= b["from"] < s["to"] - .05]
        t += [f"{cap(name(card, m['thing']))} moves towards the {m['to']} of the picture." for m in v["moves"] if m["to"]]
        p.append(" ".join(t))
    if ph := physics_words(card):
        p += ["", "PHYSICS. " + " ".join(ph)]
    if lines:
        p += ["", "The spoken language is Azerbaijani, everyday Baku speech, exactly as recorded in @Audio1, never Turkish."]
        for l in lines:
            n = card.get("lines", {}).get(l["id"], {})
            k = next((i for i, s in enumerate(card["shots"], 1) if s["from"] <= l["at"] < s["to"]), 1)
            look = n.get("looks_at")
            p.append(f"{cap(name(card, l['who']))}, shot {k}, from {l['at']:g} to {n.get('to')} s, {n.get('feeling')}, {n.get('pace')}, looking {'into the lens' if look == 'lens' else 'at ' + name(card, look)}: \"{l['text']}\"")
            p += [f"Meanwhile {name(card, c)}: {r.rstrip('.')}, mouth closed." for c, r in n.get("others", {}).items() if c in T and c not in listed(card["shots"][k - 1].get("out"))]
        p += ["", "Lip movements match these words precisely and stop when each line ends. Only the one who speaks moves his lips; everyone else keeps his mouth closed, but stays alive: he breathes, "
                  "blinks and follows the action with his eyes. Between the lines nobody moves the lips as in speech. No music, no other voices, no on-screen text, no logos added. Copy the audio from @Audio1 as is."]
    else:
        p += ["", "Nobody speaks. Everyone keeps his mouth closed, but stays alive: he breathes, blinks and follows the action with his eyes. No music, no voices, no on-screen text, no logos added."]
    return "\n".join([*p, *[f"- {x}" for x in card.get("never", [])]])


def physics_words(card: dict) -> list[str]:
    """PHYSICS LOCK in the words that have worked."""
    out, T, moved = [], card["things"], {k.rpartition(".")[0] for b in card["beats"] for k in b.get("set", {}) if k.endswith((".at", ".height"))}
    for q in card.get("physics", []):
        c = name(card, q["of"])
        if q["kind"] == "suspension":
            out.append(f"The whole body of {c} moves evenly and gradually, front and rear together and level, and ends at its normal height, no higher. Its wheels stay on the ground.")
        if q.get("how"):
            out.append(f"{cap(c)}: {q['how'].rstrip('.')}.")
    for n, t in T.items():
        if t["kind"] == "car" and any(k == f"{n}.at" for b in card["beats"] for k in b.get("set", {})):
            out.append(f"The wheels of {name(card, n)} stay on the ground and turn in the direction it rolls, at the same speed.")
        on = t.get("rests_on")
        if t["kind"] == "prop" and on and not any(k.startswith(n + ".") and k.endswith((".at", ".rests_on", ".in")) for b in card["beats"] for k in b.get("set", {})):
            base, _, part = str(on).partition(".")
            out.append(f"{cap(name(card, n))} stays on the same spot of the {part.replace('_', ' ') or 'surface'}" + (" and moves only together with it, at the same speed; it never slides or floats." if base in moved else " and does not move."))
    if any(t["kind"] != "person" for t in T.values()):
        out.append("Nothing appears, disappears or changes its shape or size.")
    return out


# ---------- a sketch for the eye ----------

def sketch(card: dict, place: dict, out: Path) -> None:
    """The map from above: people, cars and things at the start, the camera of every shot with its field of view."""
    import cv2
    import numpy as np
    w, h = place["size"]
    k = 900 / max(w, h)
    img = np.full((int(h * k) + 80, int(w * k) + 80, 3), 250, np.uint8)
    xy = lambda p: (int(p[0] * k) + 40, int((h - p[1]) * k) + 40)
    put = lambda t, p, c: cv2.putText(img, t.encode("ascii", "replace").decode(), (p[0] + 9, p[1] + 4), cv2.FONT_HERSHEY_SIMPLEX, .45, c, 1, cv2.LINE_AA)
    for n, l in place["landmarks"].items():
        cv2.circle(img, xy(l["at"]), 5, (190, 190, 190), -1)
        put(n, xy(l["at"]), (150, 150, 150))
    st = start(card)
    for n, t in card["things"].items():
        if p := point(n, card, st, place):
            col = {"person": (40, 40, 220), "car": (30, 30, 30), "prop": (0, 140, 230)}[t["kind"]]
            cv2.circle(img, xy(p), 11 if t["kind"] == "car" else 7, col, -1)
            f = point(st.get(f"{n}.faces"), card, st, place)
            if f and math.dist(f, p) > 1e-6:
                d = minus(f, p)
                cv2.arrowedLine(img, xy(p), xy((p[0] + d[0] / math.hypot(*d) * .8, p[1] + d[1] / math.hypot(*d) * .8)), col, 2)
            put(n, xy(p), col)
    for i, s in enumerate(card["shots"], 1):
        v, col = view(s, card, place), [(200, 90, 0), (0, 130, 0), (170, 0, 170), (0, 130, 130)][(i - 1) % 4]
        a = math.atan2(v["dir"][1], v["dir"][0])
        for g in (-1, 1):
            b = a + g * math.radians(HALF_VIEW[s["camera"]["lens"]])
            cv2.line(img, xy(v["cam"]), xy((v["cam"][0] + 2.2 * math.cos(b), v["cam"][1] + 2.2 * math.sin(b))), col, 2, cv2.LINE_AA)
        put(f"CAMERA {i}", xy(v["cam"]), col)
    cv2.imwrite(str(out), img)
