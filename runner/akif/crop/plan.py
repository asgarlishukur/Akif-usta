"""Smart Adaptive Crop planner: pure logic, no video decoding (R-210..R-215).

Inputs per scene:
  subjects   {name: [(t_ms, (x, y, w, h)), ...]}  boxes in source pixels (detector tracks mapped to characters,
             or manual boxes; the cat and stylised faces may need manual boxes, R-214)
  dialogue   [(start_ms, end_ms, name)]            who speaks when
  reactions  [(start_ms, end_ms, name)]            reaction beats chosen by the editor
  must_keep  [(start_ms, end_ms, (x, y, w, h))]    hands, props, physical comedy that must stay in frame
  override   {"mode": "static"|"manual", "keyframes": [{"t_ms", "cx", "aspect_mode"}]}
Output: per-frame crop windows (x, w, mode) on the source plus warnings and R-115 metadata.
Characters are never stretched: every window keeps its exact aspect and is scaled uniformly.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
Box = tuple[float, float, float, float]


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "crop.yaml").read_text(encoding="utf-8"))


def _interp(track: list[tuple[int, Box]], t: int, max_gap_ms: int = 1500) -> Box | None:
    if not track:
        return None
    ts = [p[0] for p in track]
    i = bisect.bisect_left(ts, t)
    if i < len(ts) and ts[i] == t:
        return track[i][1]
    if i == 0:
        return track[0][1] if ts[0] - t <= max_gap_ms else None
    if i == len(ts):
        return track[-1][1] if t - ts[-1] <= max_gap_ms else None
    (t0, a), (t1, b) = track[i - 1], track[i]
    if t1 - t0 > 2 * max_gap_ms:
        return a if t - t0 <= max_gap_ms else (b if t1 - t <= max_gap_ms else None)
    k = (t - t0) / (t1 - t0)
    return tuple(a[j] + (b[j] - a[j]) * k for j in range(4))  # type: ignore[return-value]


def _active(intervals: list[tuple[int, int, str]], t: int) -> str | None:
    for s, e, n in intervals:
        if s <= t < e:
            return n
    return None


@dataclass
class Plan:
    src: tuple[int, int]
    duration_ms: int
    step_ms: int
    focus: list[str | None]
    windows: list[tuple[float, float, str]]          # (x, crop_w, mode) per step
    segments: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def at(self, t_ms: int) -> tuple[float, float, str]:
        i = min(len(self.windows) - 1, max(0, int(t_ms // self.step_ms)))
        a = self.windows[i]
        if i + 1 < len(self.windows) and self.windows[i + 1][2] == a[2] and self.windows[i + 1][1] == a[1]:
            k = (t_ms - i * self.step_ms) / self.step_ms
            return (a[0] + (self.windows[i + 1][0] - a[0]) * k, a[1], a[2])
        return a

    def metadata(self, cfg: dict) -> dict:
        """R-115 scene metadata."""
        return {"master_aspect": f"{self.src[0]}:{self.src[1]}", "segments": self.segments, "warnings": sorted(set(self.warnings)),
                "keyframes": [{"t_ms": i * self.step_ms, "x": round(w[0], 1), "w": round(w[1], 1), "mode": w[2]}
                              for i, w in enumerate(self.windows) if i == 0 or w != self.windows[i - 1]],
                "safe_zone": cfg["safe_zone"], "subtitle_position": "above_bottom_safe_zone"}


def crop_width(src_h: int, src_w: int, mode: str, cfg: dict) -> float:
    return min(src_w, src_h * cfg["modes"][mode])


def _choose_focus(subjects, dialogue, reactions, cfg, n, step) -> list[str | None]:
    raw = []
    for i in range(n):
        t = i * step
        f = _active(reactions, t) if cfg["reaction_priority"] else None
        f = f or _active(dialogue, t)
        if f is not None and _interp(subjects.get(f, []), t) is None:
            f = None   # speaker not visible: keep previous framing instead of hunting
        raw.append(f)
    # hysteresis: hold focus min_hold_ms, accept a new focus only if it lasts min_new_focus_ms
    hold, new_min = cfg["min_hold_ms"] // step, cfg["min_new_focus_ms"] // step
    out: list[str | None] = []
    cur, since = None, 0
    for i, f in enumerate(raw):
        if cur is None and f is not None:
            cur, since = f, i
        elif f is not None and f != cur:
            run = 1
            while i + run < n and raw[i + run] == f:
                run += 1
            if i - since >= hold and run >= new_min:
                cur, since = f, i
        out.append(cur)
    if out and out[0] is None:   # nobody speaks at the start: frame the biggest visible subject
        def area(name):
            b = _interp(subjects[name], 0)
            return b[2] * b[3] if b else 0
        first = max(subjects, key=area, default=None) if subjects else None
        out = [o if o is not None else first for o in out]
        # once the first real focus appears, earlier None steps keep 'first' (stable opening)
    return out


def plan(src: tuple[int, int], duration_ms: int, subjects: dict, dialogue=(), reactions=(), must_keep=(),
         override: dict | None = None, cfg: dict | None = None) -> Plan:
    cfg = cfg or load_config()
    W, H = src
    step = cfg["step_ms"]
    n = max(1, duration_ms // step + 1)
    override = override or {}
    warnings: list[str] = []

    if override.get("mode") == "manual":
        kfs = sorted(override["keyframes"], key=lambda k: k["t_ms"])
        wins = []
        for i in range(n):
            t = i * step
            j = max(0, bisect.bisect_right([k["t_ms"] for k in kfs], t) - 1)
            k = kfs[j]
            mode = k.get("aspect_mode", "A")
            cw = crop_width(H, W, mode, cfg)
            cx = k["cx"] * W
            if j + 1 < len(kfs) and kfs[j + 1].get("aspect_mode", "A") == mode and kfs[j + 1].get("ease", True):
                k2 = kfs[j + 1]
                r = (t - k["t_ms"]) / max(1, k2["t_ms"] - k["t_ms"])
                cx = (k["cx"] + (k2["cx"] - k["cx"]) * r) * W
            wins.append((min(max(0.0, cx - cw / 2), W - cw), cw, mode))
        p = Plan(src, duration_ms, step, [None] * n, wins, warnings=["manual_override"])
        p.segments = _segments(p)
        return p

    focus = _choose_focus(subjects, list(dialogue), list(reactions), cfg, n, step)
    if all(f is None for f in focus) and not must_keep:
        warnings.append("no_subject_detected_use_manual")

    # per focus segment: which aspect mode fits focus + must_keep + reaction partner
    seg_bounds = []
    for i in range(n):
        if i == 0 or focus[i] != focus[i - 1]:
            seg_bounds.append([i, i])
        seg_bounds[-1][1] = i
    wins: list[tuple[float, float, str]] = [(0.0, float(W), "D")] * n
    prev_cam = None
    for a, b in seg_bounds:
        name = focus[a]
        span = 0.0     # widest set of things that must be visible at the same moment
        for i in range(a, b + 1):
            t = i * step
            boxes = []
            fb = _interp(subjects.get(name, []), t) if name else None
            if fb:
                boxes.append(fb)
            boxes += [box for s, e, box in must_keep if s <= t < e]
            if boxes:
                span = max(span, max(x + w for x, _, w, _ in boxes) - min(x for x, _, _, _ in boxes))
        mode = next((m for m in cfg["fallback_order"] if crop_width(H, W, m, cfg) >= span * 1.08 or m == "D"), "D")
        if override.get("mode") == "static" or override.get("aspect_mode"):
            mode = override.get("aspect_mode", mode)
        cw = crop_width(H, W, mode, cfg)
        if mode != "A":
            warnings.append(f"fallback_mode_{mode}")
        # desired centre per step
        targets = []
        for i in range(a, b + 1):
            t = i * step
            fb = _interp(subjects.get(name, []), t) if name else None
            boxes = [fb] if fb else []
            boxes += [box for s, e, box in must_keep if s <= t < e]
            if boxes:
                l = min(x for x, _, _, _ in boxes)
                r = max(x + w for x, _, w, _ in boxes)
                c = (l + r) / 2
                if fb and fb[1] < cfg["headroom_min"] * H:
                    warnings.append("headroom_tight_in_source")
                if fb and (fb[1] + fb[3]) > (1 - cfg["safe_zone"]["bottom"]) * H and mode == "A":
                    warnings.append("face_in_bottom_safe_zone")
            else:
                c = targets[-1] if targets else (prev_cam + cw / 2 if prev_cam is not None else W / 2)
            targets.append(c)
        bias = cfg["subject_bias"] if mode == "A" else 0.5
        desired = [min(max(0.0, c - bias * cw), W - cw) for c in targets]
        static = override.get("mode") == "static" or (max(targets) - min(targets)) < cfg["static_threshold"] * W
        if static:
            xs = sorted(desired)
            cam = xs[len(xs) // 2]
            seg = [cam] * len(desired)
        else:
            seg = []
            cam = desired[0]
            dz = cfg["dead_zone"] * cw
            vmax = cfg["max_pan_per_s"] * W * step / 1000
            for d in desired:
                err = d - cam
                if abs(err) > dz:
                    move = (err - dz if err > 0 else err + dz) * cfg["follow_smoothing"] * 3
                    cam += max(-vmax, min(vmax, move))
                seg.append(min(max(0.0, cam), W - cw))
        # entering this segment: cut (default) or short pan from the previous camera
        if prev_cam is not None and cfg["switch_style"] == "pan" and abs(seg[0] - prev_cam) < cfg["pan_switch_max"] * cw:
            k = min(len(seg), 5)
            for j in range(k):
                seg[j] = prev_cam + (seg[j] - prev_cam) * (j + 1) / k
        for j, i in enumerate(range(a, b + 1)):
            wins[i] = (seg[j], cw, mode)
        prev_cam = seg[-1]
    p = Plan(src, duration_ms, step, focus, wins, warnings=warnings)
    p.segments = _segments(p)
    return p


def _segments(p: Plan) -> list[dict]:
    out = []
    for i, w in enumerate(p.windows):
        f = p.focus[i]
        if not out or out[-1]["mode"] != w[2] or out[-1]["focus"] != f:
            out.append({"start_ms": i * p.step_ms, "end_ms": i * p.step_ms, "mode": w[2], "focus": f})
        out[-1]["end_ms"] = min(p.duration_ms, (i + 1) * p.step_ms)
    return out


def check(p: Plan, must_keep=(), cfg: dict | None = None) -> list[str]:
    """Hard checks after planning: every must-keep box inside its window, no window outside the frame."""
    issues = []
    W, H = p.src
    for s, e, (x, y, w, h) in must_keep:
        for t in range(s, e, p.step_ms):
            cx, cw, _ = p.at(t)
            if x < cx - 1 or x + w > cx + cw + 1:
                issues.append(f"must_keep_cut_at_{t}")
                break
    for cx, cw, _ in p.windows:
        if cx < -0.5 or cx + cw > W + 0.5:
            issues.append("window_outside_frame")
            break
    return issues
