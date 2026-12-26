"""Layers (background, person, held object) and the body/head/camera motion that bends them. Pure function of its inputs."""
from __future__ import annotations

import cv2
import numpy as np

from .analysis import Analysis
from .face import OVAL, FaceRig, smooth

POSE = dict(yaw=0., pitch=0., roll=0., head_x=0., head_y=0., sway=0., breath=0., shrug=0., roll_lag=0.,
            lift=0., prop_x=0., prop_roll=0., prop_scale=0., zoom=1.04, cam_x=0., cam_y=0., focus_x=.5, focus_y=.45)


def pull_push(img: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Fill unknown pixels from their surroundings, coarse to fine. Enough for backgrounds that are out of focus."""
    c, w = [img.astype(np.float32) * known[..., None]], [known.astype(np.float32)]
    while min(c[-1].shape[:2]) > 4:
        s = (max(1, c[-1].shape[1] // 2), max(1, c[-1].shape[0] // 2))
        c.append(cv2.resize(c[-1], s, interpolation=cv2.INTER_AREA))
        w.append(cv2.resize(w[-1], s, interpolation=cv2.INTER_AREA))
    out = c[-1] / (w[-1][..., None] + 1e-6)
    for i in range(len(c) - 2, -1, -1):
        up = cv2.resize(out, (c[i].shape[1], c[i].shape[0]), interpolation=cv2.INTER_CUBIC)
        k = np.clip(w[i], 0, 1)[..., None]
        out = np.where(k > 1e-3, c[i] / (w[i][..., None] + 1e-6), 0) * k + up * (1 - k)
    return np.clip(out, 0, 255)


def fill_background(img: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """Pull-push deep inside the hole; near its rim edges such as posts are continued (Telea), since only the rim is ever seen."""
    out = pull_push(img, 1 - hole).astype(np.uint8)
    h, w = hole.shape
    s = (w // 2, h // 2)
    sm, mk = cv2.resize(img, s, interpolation=cv2.INTER_AREA), (cv2.resize(hole, s, interpolation=cv2.INTER_LINEAR) > 0).astype(np.uint8)
    deep = cv2.erode(mk, np.ones((81, 81), np.uint8), borderValue=1)
    sm = np.where(deep[..., None] > 0, cv2.resize(out, s, interpolation=cv2.INTER_AREA), sm).astype(np.uint8)
    t = cv2.resize(cv2.GaussianBlur(cv2.inpaint(sm, mk & (1 - deep), 9, cv2.INPAINT_TELEA), (0, 0), 1.5), (w, h), interpolation=cv2.INTER_CUBIC)
    k = cv2.GaussianBlur(hole, (0, 0), 2)[..., None]
    k = np.maximum(k, hole[..., None])
    return (img * (1 - k) + t * k).astype(np.uint8)


def fill_nearest(img: np.ndarray, known: np.ndarray, sigma: float) -> np.ndarray:
    """Every unknown pixel takes the closest known one: cloth under a held object stays cloth-coloured."""
    _, lab = cv2.distanceTransformWithLabels((~known).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(known)
    lut = np.zeros((lab.max() + 1, 3), np.uint8)
    lut[lab[ys, xs]] = img[ys, xs]
    return cv2.GaussianBlur(lut[lab], (0, 0), sigma)


class Scene:
    def __init__(self, a: Analysis):
        img, al, prop = a.image, a.alpha, a.prop
        self.h, self.w = img.shape[:2]
        grow = lambda m, k: cv2.dilate(m, np.ones((k, k), np.uint8))  # noqa: E731
        person = np.maximum(al, prop)
        self.bg = fill_background(img, grow((person > .02).astype(np.float32), 7))
        k = person[..., None]
        fg = np.where(k > .35, (img - (1 - k) * self.bg) / np.maximum(k, .35), img)
        self.fg = np.clip(fg, 0, 255).astype(np.uint8)          # colours without the old background in the hair
        self.has_prop = bool(prop.max() > .5)
        if self.has_prop:
            hole = grow((prop > .03).astype(np.float32), 9)
            ua = pull_push(np.repeat(al[..., None], 3, 2) * 255, 1 - hole)[..., 0] / 255
            ua = np.where(hole > 0, smooth(.35, .65, ua), al).astype(np.float32)
            skin_free = (hole == 0) & (al > .97)
            under = fill_nearest(cv2.medianBlur(self.fg, 41), cv2.erode(skin_free.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0, 3)
            k = cv2.GaussianBlur(hole, (0, 0), 1.5)[..., None]
            k = np.where(prop[..., None] > .03, 1, k * (hole[..., None] > 0))
            self.body = (self.fg * (1 - k) + under * k).astype(np.uint8)
            self.body_a = (ua * 255).astype(np.uint8)
            self.prop_a = (prop * 255).astype(np.uint8)
            ys, xs = np.nonzero(prop > .5)
            self.pc = np.array([xs.mean(), ys.mean()], np.float32)
        else:
            self.body, self.body_a = self.fg, (al * 255).astype(np.uint8)
        self.rig = FaceRig(self.body, a.pts)
        p, r = a.pts, self.rig
        self.fh, self.u, self.v = r.fh, r.u, r.v
        self.chin = p[152]
        self.pivot = self.chin + self.v * .32 * self.fh
        self.hc = p[OVAL].mean(0) - self.v * .10 * self.fh

    # --- displacement fields, source pixels -----------------------------------------------------------------------
    def _body(self, X: np.ndarray, q: dict) -> np.ndarray:
        fh, u, v = self.fh, self.u, self.v
        rel = X - self.chin
        up, lat = -(rel @ v) / fh, np.abs(rel @ u) / fh
        head = smooth(-.42, .0, up) * (1 - (1 - smooth(-.1, .15, up)) * smooth(.5, .9, lat))
        c = X - self.hc
        e2 = ((c @ u) / (.66 * fh)) ** 2 + ((c @ v) / (.88 * fh)) ** 2
        loose = smooth(.8, 1.9, e2)                             # hair and hat rim trail behind the skull a little
        th = np.radians(q["roll"] * (1 - loose) + q["roll_lag"] * loose)
        d = X - self.pivot
        cs, sn = np.cos(th) - 1, np.sin(th)
        D = np.stack([cs * d[..., 0] - sn * d[..., 1], sn * d[..., 0] + cs * d[..., 1]], -1) * head[..., None]
        dome = np.clip(1 - e2, 0, 1)[..., None]                 # features slide over a rounded head: a small real turn
        D = D + dome * (u * np.radians(q["yaw"]) * .46 * fh + v * np.radians(q["pitch"]) * .46 * fh)
        D = D + head[..., None] * (u * q["head_x"] * fh + v * q["head_y"] * fh)
        rise = smooth(0, 1, (self.h - X[..., 1]) / max(1., self.h - self.chin[1]))
        D[..., 0] += rise * q["sway"] * fh
        D[..., 1] -= rise * q["breath"] * fh
        sh = smooth(.30, .62, lat) * smooth(-1.25, -.55, up) * (1 - smooth(-.05, .35, up))
        sh = sh * smooth(0, .16 * self.h, self.h - X[..., 1])      # the cut edge of the picture stays put
        D[..., 1] -= sh * q["shrug"] * .16 * fh
        return D

    def _prop(self, X: np.ndarray, q: dict) -> np.ndarray:
        w = smooth(0, .17 * self.h, self.h - X[..., 1])[..., None]    # forearms stretch, they stay attached off-frame
        d = X - self.pc
        th = np.radians(q["prop_roll"])
        k = 1 + q["prop_scale"]
        D = np.stack([(k * np.cos(th) - 1) * d[..., 0] - k * np.sin(th) * d[..., 1],
                      k * np.sin(th) * d[..., 0] + (k * np.cos(th) - 1) * d[..., 1]], -1)
        D = D + np.array([q["prop_x"] + q["sway"] * .6, -q["lift"] - q["breath"] * .7]) * self.fh
        return D * w

    # --- one frame ------------------------------------------------------------------------------------------------
    def frame(self, face: dict, pose: dict, size: tuple[int, int]) -> np.ndarray:
        q = {**POSE, **pose}
        W, H = size
        tex = self.body.copy()
        x0, y0, x1, y1 = self.rig.roi
        tex[y0:y1, x0:x1] = self.rig.render(face)
        s = max(W / self.w, H / self.h)
        g = 8
        gx, gy = np.meshgrid(np.arange(0, W + g, g, dtype=np.float64), np.arange(0, H + g, g, dtype=np.float64))
        o = np.stack([gx, gy], -1)
        foc = np.array([q["focus_x"] * self.w, q["focus_y"] * self.h])

        def cam(z: float, par: float) -> np.ndarray:
            half = np.array([W, H]) / (2 * z * s)
            c = foc + (np.array([self.w, self.h]) / 2 - foc) / z    # zoom towards the focus point
            c = c + np.array([q["cam_x"], q["cam_y"]]) * self.fh * par
            c = np.clip(c, half + 1, np.array([self.w, self.h]) - half - 1) if (half * 2 < [self.w, self.h]).all() else c
            return c + (o - np.array([W, H]) / 2) / (z * s)

        def warp(img, Y, field, interp):
            X = Y.copy()
            if field:
                for _ in range(5):
                    X = Y - field(X, q)
            m = cv2.resize(X.astype(np.float32), (X.shape[1] * g, X.shape[0] * g), interpolation=cv2.INTER_LINEAR)
            sh = (g - 1) / 2                                     # cv2.resize aligns pixel centres, the grid starts at 0
            M = np.float32([[1, 0, -sh], [0, 1, -sh]])
            m = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            return [cv2.remap(i, m, None, f, borderMode=cv2.BORDER_REPLICATE) for i, f in zip(img, interp)]

        Y = cam(q["zoom"], 1.)
        bg, = warp([self.bg], cam(1 + (q["zoom"] - 1) * .72, .45), None, [cv2.INTER_LINEAR])
        col, a = warp([tex, self.body_a], Y, self._body, [cv2.INTER_CUBIC, cv2.INTER_LINEAR])
        out = _over(bg, col, a)
        if self.has_prop:
            col, a = warp([self.fg, self.prop_a], Y, self._prop, [cv2.INTER_CUBIC, cv2.INTER_LINEAR])
            out = _over(out, col, a)
        blur = cv2.GaussianBlur(out, (0, 0), 1.1)
        return cv2.addWeighted(out, 1.35, blur, -.35, 0)


def _over(b: np.ndarray, f: np.ndarray, a: np.ndarray) -> np.ndarray:
    a3 = cv2.merge([a, a, a])
    return cv2.add(cv2.multiply(f, a3, scale=1 / 255), cv2.multiply(b, 255 - a3, scale=1 / 255))
