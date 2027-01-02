"""The technical card of one clip (D-87): state of the scene, camera, second-by-second actions, dialogue, physics, continuity.

The card is the source of the prompt: `prompt()` writes it, nobody types it. Because positions are points on the fixed map of the place
(`series/<id>/memory/places.yaml`), the code can compute who stands left or right for this camera, which side of a car is seen, whether the
camera has crossed the line and whether the clip begins where the one before it ended. The map is a sketch: it holds order and
direction, not surveyed metres (`metres` of a place is a rough scale for bodies). Format and example: docs/EPISODE_PIPELINE.md.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import yaml

HALF_VIEW = {24: 37, 28: 33, 35: 27, 50: 20, 85: 12}                          # degrees to each side, by lens (16:9)
FIXED = ("call", "short", "ref", "kind", "words", "letters", "unseen", "known")                                      # what a thing is; everything else is its state
STATE = {"person": ("at", "faces", "pose", "left", "right", "clothes"), "car": ("at", "faces", "height", "bonnet", "doors", "windows", "engine"), "bike": ("at", "faces", "engine"), "prop": ()}
PLACED = ("at", "faces", "pose", "left", "right", "in", "rests_on")                 # may change in a time jump, the rest may not
LIGHT = ("source", "from", "weather")
CAMERA = ("at", "height", "aims", "lens", "focus", "background", "move", "speed")
SPEAKS = r"\b(?:says?|talks?|speaks?|whispers?|answers?|replies|mutters?|shouts?|asks?)\b"
# words in an action that need a physics entry of that kind
NEEDS = {"liquid": r"\b(?:pours?|spills?|sips?|drips?|splash\w*)\b", "air": r"\b(?:smoke|steam|wind|exhaust|dust)\b", "lift": r"\b(?:lift platform|two-post lift|car lift|jack)\b",
         "tow": r"\btow(?:s|ing|ed)?\b[^.]{0,40}\brope\b|\btow rope\b"}
CHECKED_FIRST = ("suspension", "lift", "tow")                                 # difficult car mechanics: looked up before a credit is spent
FIXED_CAMERA = ("fixed", "standing still")                                     # card.camera.move: allowed with a reason in `why` (D-89)
# parts of a car in the CAR'S OWN left and right (driver's seat), metres from its middle: forward, to its right
PARTS = {"right_headlight": (2.3, .62), "left_headlight": (2.3, -.62), "right_wing": (1.9, .8), "left_wing": (1.9, -.8), "engine": (1.7, 0), "bonnet": (1.5, 0), "grille": (2.37, 0),
         "driver_door": (.1, -.87), "windscreen": (.7, 0), "boot": (-1.8, 0)}
SIDED = {"right_headlight": "headlight", "left_headlight": "headlight", "right_wing": "front wing", "left_wing": "front wing"}
VEHICLES = ("car", "bike")                                                    # a bike (motorcycle, with or without a sidecar) rolls and is seen like a car, without doors and bonnet
BIKE_HALF = (1.15, .75)                                                        # old motorcycle with a sidecar, about 2.4 x 1.6 m
CAR_HALF = (2.37, .87)                                                         # half length and half width of an ordinary car, metres
SCREEN_SIDE = r"\b(?:headlights?|headlamps?|wings?|mirrors?)\b[^.]{0,40}\b(?:LEFT|RIGHT|left|right) of the picture|(?i:\b(?:left|right) (?:front )?(?:headlight|headlamp|wing|mirror)s?\b)"
WORN = ("head", "neck", "shoulders")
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
            out.append(f"card.things.{n}.kind: person, car, bike or prop")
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
    n, _, part = str(name).partition(".")
    if n in seen or n not in card["things"]:
        return None
    if part in PARTS and card["things"][n]["kind"] == "car":
        c, nose = point(n, card, state, place, seen), point(state.get(f"{n}.faces"), card, state, place, (*seen, n))
        if c and nose and math.dist(c, nose) > 1e-6:
            d, k = minus(nose, c), 1 / place.get("metres", 1)
            u = (d[0] / math.hypot(*d), d[1] / math.hypot(*d))
            f, r = PARTS[part]
            return c[0] + k * (f * u[0] + r * u[1]), c[1] + k * (f * u[1] - r * u[0])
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


def last_look(shot: dict, card: dict, place: dict) -> tuple:
    """Camera point and direction when the shot ends (`to`, `aims_to`)."""
    st, c = at_second(card, shot["to"]), shot["camera"]
    cam, aim = point(c.get("to", c["at"]), card, st, place), point(c.get("aims_to", c["aims"]), card, st, place)
    return cam, minus(aim, cam)


def face_lock(card: dict, lines: list[dict], place: dict) -> list[str]:
    """Whoever speaks has his face towards the camera: found by the first animatic, no card had noticed it (D-89)."""
    out, m = [], card.get("lines", {})
    for l in lines:
        s = next((s for s in card["shots"] if s["from"] <= l["at"] < s["to"]), None)
        n = l["who"]
        if not s or n not in card["things"] or n not in [x for k in ("left", "centre", "right") for x in listed(s.get(k))] or m.get(l["id"], {}).get("unseen"):
            continue
        till, c, away = float(m.get(l["id"], {}).get("to") or s["to"]), s["camera"], []
        for t in (till, min((b["to"] for b in card["beats"] if b["to"] >= till), default=till)):              # a turn planned in the same action counts
            st = at_second(card, t)
            p, f, cam = point(n, card, st, place), point(st.get(f"{n}.faces"), card, st, place), point(c["at"], card, st, place)
            away.append(abs(turn(minus(f, p), minus(cam, p))) if p and f and cam and math.dist(p, f) > 1e-6 else 0)
        if (a := min(away)) > 105:
            out.append(f"{l['id']}: {n} speaks with the back of the head to the camera ({a:.0f} degrees away from it). Move him, the one he looks at, or the camera")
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
        nose = point(st.get(f"{n}.faces"), card, st, place) if t["kind"] in VEHICLES else None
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


def line_side(shot: dict, pair: list, card: dict, place: dict, last: bool = False) -> int:
    """`last`: where the camera is when the shot ends, that is what the next clip has to fit."""
    st = at_second(card, shot["to" if last else "from"])
    a, b, c = (point(x, card, st, place) for x in (*pair, shot["camera"].get("to") if last and shot["camera"].get("to") else shot["camera"]["at"]))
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
            seen = line_side(last, pair, before, place, True) or None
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
            elif abs(v["angle"][n]) > half + 8 and n != s.get("foreground") and n not in listed(s.get("enters")):
                out.append(f"shot {i}: this camera does not see {n} ({abs(v['angle'][n]):.0f} degrees off the middle, a {c['lens']} mm lens shows {half})")
            p = point(n, card, at_second(card, s["from"]), place)
            for l, m in place["landmarks"].items():
                if p and m.get("solid") and n in v["angle"] and between(v["cam"], p, m["at"]):
                    out.append(f"shot {i}: {m['call']} stands between the camera and {n}")
        rank = {"left": 0, "centre": 1, "right": 2}
        for a in named:
            for b in named:
                if {a, b} & set(listed(s.get("enters"))):
                    continue
                if rank[named[a]] < rank[named[b]] and a in v["angle"] and b in v["angle"] and v["angle"][a] > v["angle"][b] + 3:
                    out.append(f"shot {i}: from this camera {a} stands to the RIGHT of {b}, the card says {named[a]} and {named[b]}")
        for n in listed(s.get("enters")):
            c1, d1 = last_look(s, card, place)
            if (p := point(n, card, at_second(card, s["to"]), place)) and (a := abs(turn(d1, minus(p, c1)))) > half:
                out.append(f"shot {i}: {n} enters, but at the end of the shot he is still outside the picture ({a:.0f} degrees, the lens shows {half})")
            if n not in named:
                out.append(f"shot {i}: {n} enters, on which side of the picture does he stop (left, centre, right)?")
        for n in listed(s.get("out")):                                       # what the prompt never mentions must not be in the camera's view
            p, st = point(n, card, at_second(card, s["from"]), place), at_second(card, s["from"])
            hidden = p and any(m != n and (q := point(m, card, st, place)) and between(v["cam"], p, q, .25 / place.get("metres", 1)) for m in people)
            if n in v["angle"] and abs(v["angle"][n]) < half - 1 and not hidden:
                out.append(f"shot {i}: {n} is called `out`, but this camera sees the place where he stands ({v['angle'][n]:+.0f} degrees, the lens shows {half})")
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
            if things[n]["kind"] in VEHICLES and f == "at" and not isinstance(v, str):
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


def in_picture(card: dict) -> set[str]:
    """People some shot of the clip shows. The others keep their place in the world state, but the prompt never names them."""
    seen = {n for s in card["shots"] for k in ("left", "centre", "right") for n in listed(s.get(k))}
    return {n for n, t in card["things"].items() if t["kind"] == "person" and (n in seen or not all(n in listed(s.get("out")) for s in card["shots"]))}


def fixed_camera(card: dict) -> bool:
    return bool(card.get("shots")) and all(s.get("camera", {}).get("move") in FIXED_CAMERA for s in card["shots"])


def direction_lock(card: dict) -> list[str]:
    """One generation = one continuous shot; the camera moves only for a reason, and stands still only for a reason (D-89)."""
    out = []
    if len(card["shots"]) > 1 and len(str(card.get("several_shots", ""))) < 10:
        out.append(f"{len(card['shots'])} shots in one generation. Make one clip per shot and cut in the edit, or give the reason in card.several_shots")
    for i, s in enumerate(card["shots"], 1):
        if s["camera"]["move"] in FIXED_CAMERA and len(str(s["camera"].get("why", ""))) < 10:
            out.append(f"shot {i}: a fixed camera needs its reason in camera.why (what the viewer should watch instead)")
    return out


def world_lock(cards: dict[str, dict], clip: str, objects: dict | None, place: dict) -> list[str]:
    """WORLD STATE LOCK: one id per object for the whole episode, one look, one place, and the car's own sides (D-89)."""
    card, out = cards[clip], []
    if objects is None:
        out.append("plan.objects is missing: a unique id for every person, car and thing of the episode")
    else:
        out += [f"{n}: no id in plan.objects" for n in card["things"] if n not in objects]
        same = {}
        for n, i in objects.items():
            if i in same:
                out.append(f"plan.objects: {same[i]} and {n} have the same id {i}")
            same[i] = n
    for c, k in cards.items():                                                  # not only the neighbour: the whole episode
        for n in set(card["things"]) & set(k.get("things") or {}):
            for f in ("kind", "call"):
                if c != clip and k["things"][n].get(f) not in (None, card["things"][n].get(f)):
                    out.append(f"{n}.{f}: «{card['things'][n].get(f)}» here, «{k['things'][n].get(f)}» in clip {c}: one object has one description")
    texts = [b["does"] for b in card["beats"]] + [str(x) for x in card.get("never", [])] + [v for t in card["things"].values() for v in (*t.values(), *t.get("words", {}).values()) if isinstance(v, str)] + [v for b in card["beats"] for v in b.get("set", {}).values() if isinstance(v, str)]
    for t in texts:
        if m := re.search(SCREEN_SIDE, t):
            out.append(f"«{m[0]}»: write the car's own part, e.g. {{SEDAN.right_headlight}}; the code works out on which side of the picture this camera sees it")
        for r in re.findall(r"\{([^}]*)\}", t):
            n, _, part = r.partition(".")
            if n not in card["things"] or part and part not in PARTS:
                out.append(f"{{{r}}}: no such thing or part")
    m = place.get("metres", 1)
    for t in sorted({0.0, *(b["to"] for b in card["beats"])}):                  # solid bodies
        st = at_second(card, t)
        spot = {n: p for n, x in card["things"].items() if x["kind"] != "prop" and (p := point(n, card, st, place)) and not str(st.get(f"{n}.at")) in card["things"]}
        for a in spot:
            for b in spot:
                ka, kb = card["things"][a]["kind"], card["things"][b]["kind"]
                if a < b and ka == kb == "person" and (d := math.dist(spot[a], spot[b]) * m) < .4:
                    out.append(f"at {t:g} s {a} and {b} stand {d:.1f} m apart, inside each other")
                if a < b and ka in VEHICLES and kb in VEHICLES and (d := math.dist(spot[a], spot[b]) * m) < half_size(card, a)[1] + half_size(card, b)[1]:
                    out.append(f"at {t:g} s the cars {a} and {b} are {d:.1f} m apart, inside each other")
                if ka == "person" and kb in VEHICLES and inside(spot[a], b, card, st, place, .05):
                    out.append(f"at {t:g} s {a} stands inside {b}")
    st = start(card)
    for i, s in enumerate(card["shots"], 1):
        for k in ("at", "to"):
            c = point(s["camera"].get(k), card, st, place) if s["camera"].get(k) else None
            for n, x in card["things"].items():
                if c and x["kind"] in VEHICLES and inside(c, n, card, st, place, .1):
                    out.append(f"shot {i}: the camera stands inside {n}")
                if c and x["kind"] == "person" and (p := point(n, card, at_second(card, s["from"] if k == "at" else s["to"]), place)) and math.dist(c, p) * m < .35:
                    out.append(f"shot {i}: the camera stands where {n} stands")
    return list(dict.fromkeys(out))


def half_size(card: dict, n: str) -> tuple[float, float]:
    return BIKE_HALF if card["things"][n]["kind"] == "bike" else CAR_HALF


def inside(p, car: str, card: dict, st: dict, place: dict, slack: float) -> bool:
    c, nose = point(car, card, st, place), point(st.get(f"{car}.faces"), card, st, place)
    if not c or not nose or math.dist(c, nose) < 1e-6:
        return False
    d, q, m = minus(nose, c), minus(p, c), place.get("metres", 1)
    u = (d[0] / math.hypot(*d), d[1] / math.hypot(*d))
    l, w = half_size(card, car)
    return abs(q[0] * u[0] + q[1] * u[1]) * m < l - slack and abs(cross(u, q)) * m < w - slack


def edit_lock(card: dict, cuts: list[tuple[float, float]] | None, seconds: float) -> list[str]:
    """EDIT LOCK: what the story needs is inside the piece the edit uses. `keep: [a, b]` = the seconds of an action that count, `keep: false` = only a handle."""
    if not cuts:
        return []
    out = []
    for a, z in cuts:
        if z > seconds + .01:
            out.append(f"the edit uses {a:g}-{z:g} s, the clip is only {seconds:g} s long")
    for b in card["beats"]:
        k = b.get("keep", [b["from"], b["to"]])
        if k is False:
            continue
        if not any(a <= k[0] + .06 and z >= k[1] - .06 for a, z in cuts):
            out.append(f"action {b['from']:g}-{b['to']:g} s («{b['does'][:50]}»): {k[0]:g}-{k[1]:g} s are needed, the edit shows only {', '.join(f'{a:g}-{z:g}' for a, z in cuts)} s")
    return out


def cast_lock(card: dict, scene: dict) -> list[str]:
    """The card and the attached references name the same people and things."""
    people = in_picture(card)
    refs = {r for t in card["things"].values() if not t.get("unseen") for r in listed(t.get("ref"))}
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


def check(cards: dict[str, dict], clip: str, scene: dict, lines: list[dict], spoken: list[dict], maps: dict, cfg: dict, objects: dict | None = None,
          cuts: list | None = None) -> list[str]:
    """Everything that is wrong with one card, on its own and next to its neighbours. `cards` are the inherited cards of the plan,
    `objects` the ids of the plan, `cuts` the pieces the edit takes from this clip."""
    card = cards[clip]
    if out := shape(card, scene, maps):
        return out
    before, after = neighbours(cards, clip)
    ok = lambda c: c and not shape(cards[c], {}, maps)
    try:
        old = cards[before] if ok(before) else None
        out = cast_lock(card, scene) + action_lock(card, scene["duration"], cfg) + camera_lock(card, maps[card["map"]], old)
        out += direction_lock(card) + world_lock(cards, clip, objects, maps[card["map"]]) + edit_lock(card, cuts, scene["duration"])
        out += physics_lock(card, maps[card["map"]], cfg) + dialogue_lock(card, scene, lines, spoken) + face_lock(card, lines, maps[card["map"]])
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


def screen(card: dict, place: dict, shot: dict) -> dict[str, str]:
    """The car's own parts in the words of this picture: its RIGHT headlight is on the LEFT when we stand in front of it."""
    v, st, out = view(shot, card, place), at_second(card, shot["from"]), {}
    for n in v["cars"]:
        for a, b in (("right_headlight", "left_headlight"), ("right_wing", "left_wing")):
            x, y = (turn(v["dir"], minus(point(f"{n}.{p}", card, st, place), v["cam"])) for p in (a, b))
            for p, first in ((a, x < y), (b, y < x)):
                out[f"{n}.{p}"] = f"{SIDED[p]} on the {'LEFT' if first else 'RIGHT'} of the picture"
    return out


def fill(card: dict, text) -> str:
    """{SEDAN.right_headlight} in a text becomes what the viewer sees."""
    return re.sub(r"\{([^}]*)\}", lambda m: "the " + card.get("_said", {}).get(m[1], m[1]) if m[1] in card.get("_said", {}) else name(card, m[1]), str(text))


def name(card: dict, x: str) -> str:
    if x in card.get("_said", {}):
        return f"{card['_said'][x]}" + (f" of {name(card, x.split('.')[0])}" if sum(t["kind"] in VEHICLES for t in card["things"].values()) > 1 else "")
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
                bits.append(f"{'on' if part in WORN else 'in'} the {part.replace('_', ' ')}{' hand' if part in ('left', 'right') else ''} of {name(card, w)}")
            for k in keys:
                if k not in ("at", "rests_on", "in", "faces"):
                    v, plain = words(card, n, k, st[f"{n}.{k}"]), str(st[f"{n}.{k}"])
                    if v != plain or only is not None or plain not in ("closed", "normal"):          # the usual is not worth words
                        bits.append(v if v != plain else f"{k} {v}")
        if bits:
            out.append(fill(card, f"{cap(t['call'])}: {', '.join(bits)}."))
    return out


def prompt(card: dict, scene: dict, lines: list[dict], place: dict) -> str:
    """The scene text for the provider, written from the card. Wording that repaired a fault before is built in. People outside the
    picture and what they hold stay in the card: a prompt that names them brings them into the picture (D-89)."""
    seen = in_picture(card)
    away = {n for n, t in card["things"].items() if t["kind"] == "person" and n not in seen}
    st0, held = start(card), set()
    dark = {n for n, t in card["things"].items() if t["kind"] != "person" and t.get("unseen")}
    held |= dark
    for n, t in card["things"].items():
        if t["kind"] == "prop" and (str(st0.get(f"{n}.rests_on", "")).split(".")[0] in dark and not t.get("letters") or str(st0.get(f"{n}.in", "")).split(".")[0] in away and str(end(card).get(f"{n}.in", "")).split(".")[0] in away):
            held.add(n)
    full = card
    card = card | {"things": {n: t for n, t in card["things"].items() if n not in away | held}, "_said": screen(card, place, card["shots"][0])}
    if card.get("brief"):
        return brief(card, scene, lines)
    if len(card["shots"]) == 1:
        return one_shot(card, full, scene, lines, place)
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
        c, v = s["camera"], view(s, full, place)
        card["_said"] = screen(full, place, s)
        still = c["move"] in FIXED_CAMERA
        head = "ONE CONTINUOUS SHOT" if len(card["shots"]) == 1 else f"SHOT {i}"
        pos = [f"{name(card, n)} {w}" for k, w in (("left", "on the LEFT"), ("centre", "in the centre"), ("right", "on the RIGHT")) for n in listed(s.get(k))]
        t = [f"{head} ({s['from']:g}-{s['to']:g} s): {s['size']}, the camera {c['height']}, {'standing quietly on one spot' if still else c['speed'] + ' ' + c['move']}, {c['lens']} mm lens, focus on {name(card, c['focus'])}, {c['background']}.",
             cap(", ".join(pos)) + "."]
        if b := listed(s.get("behind")):
            t.append(f"Behind them: {', '.join(place['landmarks'][x]['call'] for x in b)}.")
        named = [n for k in ("left", "centre", "right") for n in listed(s.get(k))]
        for n, car in v["cars"].items():
            if n in named or abs(v["angle"].get(n, 180)) <= HALF_VIEW[c["lens"]]:
                t.append(f"We see {name(card, n)} from the {car['side']}." if car["nose"] is None else f"We see the {car['side']} of {name(card, n)}, its nose points {car['nose']}.")
        t += [f"({b['from']:g}-{b['to']:g} s) {cap(fill(card, b['does']).rstrip('.'))}." for b in card["beats"] if s["from"] - .05 <= b["from"] < s["to"] - .05]
        t += [f"{cap(name(card, m['thing']))} moves towards the {m['to']} of the picture." for m in v["moves"] if m["to"] and m["thing"] in T]
        p.append(" ".join(t))
    card["_said"] = screen(full, place, card["shots"][0])
    text = next((t["letters"] for t in T.values() if t.get("letters")), None)          # a text that belongs to the story is never forbidden
    no_text = f"no subtitles, no captions; the only writing in the picture is {text}, it stays exactly as in its reference" if text else "no on-screen text"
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
                  "blinks and follows the action with his eyes. Between the lines nobody moves the lips as in speech. " + f"No music, no other voices, {no_text}, no logos added. Copy the audio from @Audio1 as is."]
    else:
        p += ["", ("Nobody speaks. Everyone keeps his mouth closed, but stays alive: he breathes, blinks and follows the action with his eyes. " if cast else "") + f"No music, no voices, {no_text}, no logos added."]
    return "\n".join([*p, *[f"- {fill(card, x)}" for x in card.get("never", [])]])


def brief(card: dict, scene: dict, lines: list[dict]) -> str:
    """The short scene text (audit of 2027-01-01): the pictures of the shots carry looks, sizes and places, the words only say what happens.
    `brief` = who is who and where, one or two sentences. Everything else of the card is still checked, but not sent."""
    T = card["things"]
    p = [f"A {scene['duration']:g}-second scene of one animated comedy film, 16:9, {card['setting']}, {card['light']['source']}. {fill(card, card['brief'])}", ""]
    for i, s in enumerate(card["shots"], 1):
        c = s["camera"]
        cut = "" if i == 1 and not scene.get("extends") else "hard cut, "
        move = "the camera rests on one spot" if c["move"] in FIXED_CAMERA else f"the camera {c['speed']} {c['move']}"
        does = " ".join(f"{b['from']:g}-{b['to']:g} s: {cap(fill(card, b['does']).rstrip('.'))}." for b in card["beats"] if s["from"] - .05 <= b["from"] < s["to"] - .05)
        who = ", ".join(f"{name(card, n)} on the {k.upper()}" for k in ("left", "right") for n in listed(s.get(k)) if T.get(n, {}).get("kind") == "person")
        p.append(f"SHOT {i} ({s['from']:g}-{s['to']:g} s), {cut}{s['size']}, {move}{', ' + who if who else ''}. {does}")
    p.append("")
    for l in lines:
        n = card["lines"][l["id"]]
        p.append(f"{l['at']:g}-{n['to']} s, {name(card, l['who'])} in Azerbaijani, {n['feeling']}: \"{l['text']}\"")
    if lines:
        silent = "Only the speaker moves his lips, everyone else keeps his mouth closed and listens."
        if card.get("open_mouth"):  # a planned wordless reaction: this mouth may open, but it says nothing
            silent = f"Only the speaker talks. {fill(card, card['open_mouth'])} Everyone else keeps his mouth closed and listens."
        p.append(f"Copy the audio from @Audio1 as is. Lip movements match these words precisely and stop when each line ends. {silent}")
    else:
        p.append("Nobody speaks, mouths closed.")
    p.append("No music, no captions.")
    return "\n".join([*p, *[fill(card, x) for x in card.get("never", [])]])


def one_shot(card: dict, full: dict, scene: dict, lines: list[dict], place: dict) -> str:
    """The short form for one continuous shot (D-89): every fact once, in the words of this picture. The rest stays in the card."""
    T, L, s, st = card["things"], card["light"], card["shots"][0], start(card)
    c, v = s["camera"], view(s, full, place)
    cast = [n for n in T if T[n]["kind"] == "person"]
    still = c["move"] in FIXED_CAMERA
    late = listed(s.get("enters"))
    p = [f"ONE CONTINUOUS SHOT (0-{scene['duration']:g} s), no cuts. {cap(s['size'])}, {card['setting']}, 16:9. The camera {c['height']}, {'standing quietly on one spot' if still else c['speed'] + ' ' + c['move']}, {c['lens']} mm lens, "
         f"focus on {name(card, c['focus'])}, {c['background']}. {cap(L['source'])}, {L['weather']}.", ""]
    for k, w in (("left", "On the LEFT"), ("centre", "In the centre"), ("right", "On the RIGHT")):
        for n in listed(s.get(k)):
            if n not in T:
                continue
            bits = []
            if T[n]["kind"] == "person":
                f, hands = st.get(f"{n}.faces"), holds(card, st, n)
                bits = [str(st[f"{n}.pose"])] + ([str(st[f"{n}.clothes"])] if st[f"{n}.clothes"] != "as in the references" else []) + \
                       [f"{T[q]['call']} {'on his ' + part.replace('_', ' ') if part in WORN else 'in his ' + part.replace('_', ' ')}" for q in T for who, _, part in [str(st.get(f"{q}.in", "")).partition(".")]
                        if who == n and part not in ("left", "right") and not T[q].get("known")] + ([f"facing {name(card, f)}"] if isinstance(f, str) and f in T else []) + ([hands] if hands != "left hand hanging, right hand hanging" else [])
            else:
                bits = looks(card, st, n)
                if n in v["cars"]:
                    g = v["cars"][n]
                    bits.append("seen from the front" if g["nose"] and "towards us" in g["nose"] else f"seen from the {g['side']}" if g["nose"] is None else f"we see its {g['side']}, its nose points {g['nose']}")
            p.append(f"{'Coming in later from the ' + w.split()[-1] if n in late else w}: {T[n]['call']}" + (", " + ", ".join(bits) if bits else "") + ".")
    for n, t in T.items():                                                     # what lies on something, and a car nobody named
        if t["kind"] in VEHICLES and n not in [x for k in ("left", "centre", "right") for x in listed(s.get(k))] and abs(v["angle"].get(n, 180)) <= HALF_VIEW[c["lens"]] + 8:
            p.append(f"{cap(t['call'])}: {', '.join(looks(card, st, n)) or 'standing there'}.")
        if t["kind"] == "prop" and n not in listed(s.get("centre")) and (st.get(f"{n}.rests_on") or st.get(f"{n}.at")) and not t.get("letters"):
            on = st.get(f"{n}.rests_on")
            if on in place["landmarks"]:
                p.append(f"{cap(t['call'])} is at {place['landmarks'][on]['call']}.")
                continue
            p.append(f"{cap(t['call'])}{' is there' if not on else ''}{' lies on the ' + name(card, on) if on and on.split('.')[-1] not in SIDED else ' is on the ' + name(card, on) if on else ''}" + (f", {', '.join(looks(card, st, n))}" if looks(card, st, n) else "") + ".")
    if b := listed(s.get("behind")):
        p.append(f"In the background: {', '.join(place['landmarks'][x]['call'] for x in b)}.")
    if card.get("hands"):                                                      # a close-up of somebody's hands: said in words, without the people's names
        p.append(card["hands"])
    elif card.get("crowd"):                                                      # extras of a queue or a market: they belong to the place, not to the cast
        p.append(f"{'Main people: only the ' + str(COUNT.get(len(cast), 'one')) + ' named above. ' if cast else ''}Extras, only in the background, softly blurred: {card['crowd'].rstrip('.')}. They keep their mouths closed.")
    else:
        p.append({0: "No people, no hands in the picture.", 1: "He is alone, nobody else is in the picture."}.get(len(cast), f"Only these {COUNT.get(len(cast), len(cast))} people."))
    moves = [f"{cap(name(card, m['thing']))} moves towards the {m['to']} of the picture." for m in v["moves"] if m["to"] and m["thing"] in T]
    p, moves = [fill(card, x) for x in p], list(dict.fromkeys(moves))
    p += ["", "WHAT HAPPENS"] + [f"{b['from']:g}-{b['to']:g} s: {cap(fill(card, b['does']).rstrip('.'))}." for b in card["beats"]] + moves
    if ph := physics_words(card):
        p += ["", " ".join(ph)]
    text = next((t["letters"] for t in T.values() if t.get("letters")), None)          # a text that belongs to the story is never forbidden
    no_text = f"No subtitles or captions. The writing {text}, belongs to the scene and stays exactly as in its reference" if text else "No subtitles or captions"
    p.append("")
    if lines:
        p.append("DIALOGUE in Azerbaijani, everyday Baku speech, never Turkish, exactly as recorded in @Audio1. Copy the audio from @Audio1 as is.")
        for l in lines:
            n = card.get("lines", {}).get(l["id"], {})
            look = n.get("looks_at")
            gaze = "into the lens" if look == "lens" else "at " + name(card, look) if look in T else f"past the {'LEFT' if v['angle'].get(look, 0) < 0 else 'RIGHT'} edge of the picture"
            p.append(f"{l['at']:g}-{n.get('to')} s, {name(card, l['who'])}, {n.get('feeling')}, {n.get('pace')}, looking {gaze}: \"{l['text']}\"")
            if quiet := [f"{name(card, k)} {r.rstrip('.')}" for k, r in n.get("others", {}).items() if k in T]:
                p.append(f"Meanwhile, mouth closed: {'; '.join(quiet)}.")
        p.append("Lip movements match these words precisely and stop when each line ends. Only the one who speaks moves his lips; everyone else keeps his mouth closed" + (", but stays alive: he breathes and blinks." if len(cast) > 1 else "."))
    elif cast:
        p.append("Nobody speaks. Everyone keeps his mouth closed, but stays alive: he breathes, blinks and follows the action with his eyes.")
    p.append(f"No music, no {'other ' if lines else ''}voices. {no_text}, no logos added.")
    return "\n".join([*p, *[f"- {fill(card, x)}" for x in card.get("never", [])]])


def looks(card: dict, st: dict, n: str) -> list[str]:
    """The state of a car or a thing, without what is usual."""
    out = []
    for k in (q.split(".", 1)[1] for q in st if q.startswith(n + ".")):
        if k not in ("at", "rests_on", "in", "faces"):
            v, plain = words(card, n, k, st[f"{n}.{k}"]), str(st[f"{n}.{k}"])
            if v != plain or plain not in ("closed", "normal", "off"):
                out.append(v if v != plain else f"{k} {v}")
    return out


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
        if t["kind"] in VEHICLES and any(k == f"{n}.at" for b in card["beats"] for k in b.get("set", {})):
            out.append(f"The wheels of {name(card, n)} stay on the ground and turn in the direction it rolls, at the same speed.")
        on = t.get("rests_on")
        if t["kind"] == "prop" and on and not t.get("letters") and not any(k.startswith(n + ".") and k.endswith((".at", ".rests_on", ".in")) for b in card["beats"] for k in b.get("set", {})):
            base, _, part = str(on).partition(".")
            if base not in T:                                                  # it stands at a landmark, said above
                continue
            where = card["_said"][on].split(" on the ")[0] if on in card.get("_said", {}) else part.replace("_", " ") or "surface"
            out.append(f"{cap(name(card, n))} stays on the same spot of the {where}" + (" and moves only together with it, at the same speed; it never slides or floats." if base in moved else " and does not move."))
    if any(t["kind"] != "person" for t in T.values()):                       # said once, last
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
            col = {"person": (40, 40, 220), "car": (30, 30, 30), "bike": (90, 60, 30), "prop": (0, 140, 230)}[t["kind"]]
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
