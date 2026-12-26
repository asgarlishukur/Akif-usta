"""Face rig built from the 478 landmarks of a single still. Pixels stay the original ones; only geometry moves.

Two things cannot come from a pure warp and get their own layer: the closing eyelid and the inside of the mouth.
"""
from __future__ import annotations

import cv2
import numpy as np

IU = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
IL = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
OU = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291]
OL = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291]
RINGS_U = [[62, 183, 42, 41, 38, 12, 268, 271, 272, 407, 292], [76, 184, 74, 73, 72, 11, 302, 303, 304, 408, 306]]
RINGS_L = [[62, 96, 89, 179, 86, 15, 316, 403, 319, 325, 292], [76, 77, 90, 180, 85, 16, 315, 404, 320, 307, 306]]
EYES = [  # upper lid, lower lid, crease above the lid, iris (centre + 4 rim), brow
    ([33, 246, 161, 160, 159, 158, 157, 173, 133], [33, 7, 163, 144, 145, 153, 154, 155, 133],
     [33, 247, 30, 29, 27, 28, 56, 190, 133], [468, 469, 470, 471, 472], [70, 63, 105, 66, 107, 46, 53, 52, 65, 55]),
    ([362, 398, 384, 385, 386, 387, 388, 466, 263], [362, 382, 381, 380, 374, 373, 390, 249, 263],
     [362, 414, 286, 258, 257, 259, 260, 467, 263], [473, 474, 475, 476, 477], [336, 296, 334, 293, 300, 285, 295, 282, 283, 276]),
]
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150,
        136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]

NEUTRAL = dict(open=0., wide=1., teeth=0., tongue=0., lip_bite=0., mouth=1.,   # mouth=0 keeps the source mouth
               smile=0., sneer=0., brow_l=0., brow_r=0., frown=0., lid_l=1., lid_r=1., squint=0., gaze_x=0., gaze_y=0.)


def smooth(a: float, b: float, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class FaceRig:
    def __init__(self, img: np.ndarray, pts: np.ndarray):
        self.img, self.p = img, pts.astype(np.float32)
        p = self.p
        self.fh = float(np.linalg.norm(p[152] - p[10]))
        r = p[263] - p[33]
        self.u = r / np.linalg.norm(r)                         # along the eyes
        self.v = np.array([-self.u[1], self.u[0]], np.float32)  # down the face
        c = p[OVAL].mean(0)
        ring = c + (p[OVAL] - c) * 1.38
        x0, y0 = np.floor(ring.min(0) - 8).astype(int)
        x1, y1 = np.ceil(ring.max(0) + 8).astype(int)
        h, w = img.shape[:2]
        self.roi = (max(0, x0), max(0, y0), min(w, x1), min(h, y1))
        self.o = np.array(self.roi[:2], np.float32)
        self.src = np.vstack([p, ring]).astype(np.float32) - self.o
        self.n = len(p)
        from scipy.spatial import Delaunay
        tri = Delaunay(self.src + np.random.default_rng(1).normal(0, 1e-3, self.src.shape)).simplices
        # Inner-mouth triangles are dropped: that area is painted by the mouth layer.
        ins = set(IU) | set(IL)
        self.tri = np.array([t for t in tri if not set(t.tolist()) <= ins], np.int32)
        self.mc = (p[IU].mean(0) + p[IL].mean(0)) / 2
        d = (p - self.mc) @ np.stack([self.u, self.v], 1) / self.fh
        self.jaw_w = smooth(-.01, .10, d[:, 1]) * (1 - smooth(.22, .42, np.abs(d[:, 0])))
        self.lips = sorted(set(sum(RINGS_U + RINGS_L, IU + IL + OU + OL)))
        self.base = img[self.roi[1]:self.roi[3], self.roi[0]:self.roi[2]]
        gap = np.linalg.norm(p[IU] - p[IL], axis=1).max() / self.fh
        self.src_gap = float(gap)
        self._teeth_colour()
        g = np.random.default_rng(3).normal(0, 1, self.base.shape[:2]).astype(np.float32)
        self.grain = cv2.GaussianBlur(g, (0, 0), 1.0) * 6        # keeps synthetic skin from looking airbrushed

    def _teeth_colour(self) -> None:
        """Take tooth colour from the still when teeth are visible, else a dull off-white scaled by skin brightness."""
        m = np.zeros(self.base.shape[:2], np.uint8)
        cv2.fillPoly(m, [np.int32(np.vstack([self.p[IU], self.p[IL][::-1]]) - self.o)], 1)
        px = self.base[m > 0].astype(np.float32)
        skin = float(self.base[tuple(np.int32(self.p[4] - self.o)[::-1])].mean())
        self.tooth = np.array([150, 172, 184], np.float32) * np.clip(skin / 150, .75, 1.15)
        if len(px) > 50 and self.src_gap > .02:
            lum = px.mean(1)
            sat = (px.max(1) - px.min(1)) / (px.max(1) + 1)
            sel = px[(lum > np.percentile(lum, 70)) & (sat < .5)]
            if len(sel) > 20 and sel.mean() > 85:
                self.tooth = sel.mean(0)

    # --- geometry -----------------------------------------------------------------------------------------------
    def targets(self, a: dict) -> np.ndarray:
        p, u, v, fh = self.p, self.u, self.v, self.fh
        d = np.zeros_like(p)
        k = a["mouth"]
        jaw = a["open"] * .72
        d += self.jaw_w[:, None] * v * fh * jaw * k
        # lips, defined on the midline of the closed mouth
        mid = (p[IU] + p[IL]) / 2
        half = max(1e-3, float(np.abs((mid - self.mc) @ u).max()))
        t = ((mid - self.mc) @ u) / half
        prof = 1 - np.abs(t) ** 2.4
        m2 = mid + np.outer(((mid - self.mc) @ u) * (a["wide"] - 1), u) - np.outer(np.abs(t) ** 1.6 * a["smile"] * .045 * fh, v)
        up = m2 - np.outer(prof * (a["open"] * .26 + a["sneer"] * .02) * fh, v)
        lo = m2 + np.outer(prof * (a["open"] * .74 - a["lip_bite"] * .012) * fh, v)
        du, dl = (up - p[IU]) * k, (lo - p[IL]) * k
        du[0] = dl[0] = (du[0] + dl[0]) / 2
        du[-1] = dl[-1] = (du[-1] + dl[-1]) / 2
        for idx, disp, f in [(IU, du, 1.), (IL, dl, 1.), (RINGS_U[0], du, .95), (RINGS_U[1], du, .9), (OU, du, .82),
                             (RINGS_L[0], dl, .98), (RINGS_L[1], dl, .94), (OL, dl, .88)]:
            d[idx] = disp * f
        self._follow(d, np.setdiff1d(np.arange(self.n), self.lips), OU + OL[1:-1], .05)
        for q in (4, 1, 2, 98, 327, 168, 6, 197, 195, 5, 94):
            d[q] *= .15
        # cheeks rise with a smile
        for q in (205, 425, 50, 280, 187, 411):
            d[q] -= v * fh * .018 * a["smile"]
        for (U, L, C, I, B), side in zip(EYES, ("r", "l")):
            eh = float(np.linalg.norm(p[U[4]] - p[L[4]]))
            b = a["brow_" + side]
            arch = np.array([.8, 1., 1., .9, .75] * 2)
            d[B] -= np.outer(arch * b * .05 * fh, v)
            inner = [107, 55, 66, 65] if side == "r" else [336, 285, 296, 295]
            s = 1 if side == "r" else -1
            d[inner] += v * fh * .02 * a["frown"] + u * s * fh * .012 * a["frown"]
            d[C[1:-1]] -= v * fh * .016 * b
            wide = max(0., a["lid_" + side] - 1)
            d[U[1:-1]] -= np.outer(np.sin(np.linspace(0, np.pi, 9))[1:-1] * wide * eh, v)
            d[L[1:-1]] -= np.outer(np.sin(np.linspace(0, np.pi, 9))[1:-1] * a["squint"] * .22 * eh, v)
        # forehead and lid skin follow the brows softly; eye openings and creases stay as set above
        brows = EYES[0][4] + EYES[1][4]
        fixed = set(brows) | set(self.lips) | {i for e in EYES for part in e[:4] for i in part}
        rest = np.array([i for i in range(self.n) if i not in fixed and (p[i] - self.mc) @ v < -.25 * fh])
        self._follow(d, rest, brows, .07)
        out = self.src.copy()
        out[:self.n] += d
        return out

    def _follow(self, d: np.ndarray, rest: np.ndarray, ctl: list[int], sigma: float) -> None:
        p = self.p
        g = np.exp(-((p[rest][:, None] - p[ctl][None]) ** 2).sum(2) / (2 * (sigma * self.fh) ** 2))
        w = g.max(1)[:, None]
        d[rest] = d[rest] * (1 - w) + (g[..., None] * d[ctl][None]).sum(1) / (g.sum(1)[:, None] + 1e-6) * w

    @staticmethod
    def _raster(dst: np.ndarray, src: np.ndarray, tri: np.ndarray, shape, mx: np.ndarray, my: np.ndarray) -> np.ndarray:
        """Write the source coordinates of every triangle into mx/my. Returns the covered mask."""
        idx = np.full(shape, -1, np.int32)
        sh = 4
        q = np.round(dst * (1 << sh)).astype(np.int32)
        for i, t in enumerate(tri):
            cv2.fillConvexPoly(idx, q[t], i, cv2.LINE_8, sh)
        yy, xx = np.nonzero(idx >= 0)
        k = idx[yy, xx]
        A = np.concatenate([dst[tri], np.ones((len(tri), 3, 1), np.float32)], 2).astype(np.float64)
        det = np.linalg.det(A)
        A[np.abs(det) < 1e-2] = np.eye(3)
        M = np.linalg.solve(A, src[tri].astype(np.float64))     # (T,3,2)
        P = np.stack([xx, yy, np.ones_like(xx)], 1).astype(np.float64)
        uv = np.einsum("ni,nij->nj", P, M[k])
        lo, hi = src[tri].min(1)[k] - 1, src[tri].max(1)[k] + 1
        uv = np.clip(uv, lo, hi)
        mx[yy, xx], my[yy, xx] = uv[:, 0], uv[:, 1]
        return idx >= 0

    # --- pixels -------------------------------------------------------------------------------------------------
    def render(self, a: dict) -> np.ndarray:
        """Animated copy of the face ROI (BGR uint8)."""
        a = {**NEUTRAL, **a}
        dst = self.targets(a)
        h, w = self.base.shape[:2]
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        mx, my = gx.copy(), gy.copy()
        self._raster(dst, self.src, self.tri, (h, w), mx, my)
        out = cv2.remap(self.base, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if abs(a["gaze_x"]) + abs(a["gaze_y"]) > .02:
            for e in EYES:
                self._gaze(out, dst, e, a)
        if a["mouth"] > .5:
            out = self._mouth(out, dst, a)
        for e, side in zip(EYES, ("r", "l")):
            if a["lid_" + side] < .985:
                out = self._lid(out, dst, e, float(a["lid_" + side]))
        return out

    def _mouth(self, out: np.ndarray, dst: np.ndarray, a: dict) -> np.ndarray:
        up, lo = dst[IU], dst[IL]
        gap = float(np.linalg.norm(up[5] - lo[5]))
        S = 4                                                   # supersampled patch, so thin openings stay clean
        c0 = np.floor(np.minimum(up, lo).min(0) - 6).astype(int)
        c1 = np.ceil(np.maximum(up, lo).max(0) + 6).astype(int)
        W, H = (c1 - c0) * S
        f = lambda q: np.round((q - c0) * S).astype(np.int32)  # noqa: E731
        poly = f(np.vstack([up, lo[::-1]]))
        mask = np.zeros((H, W), np.uint8)
        cv2.fillPoly(mask, [poly], 255, cv2.LINE_AA)
        if gap < .8:                                            # closed: only the dark lip line
            line = np.zeros((H, W), np.uint8)
            cv2.polylines(line, [f((up + lo) / 2)], False, 255, max(1, int(.006 * self.fh * S)), cv2.LINE_AA)
            mask = np.maximum(mask, line)
        inner = np.empty((H, W, 3), np.float32)
        inner[:] = (22, 20, 44)
        fh, u, v = self.fh, self.u, self.v
        if a["tongue"] > 0:
            tc = lo[5] - v * fh * .012 * a["tongue"]
            cv2.ellipse(inner, tuple(int(x) for x in f(tc)), (int(.075 * fh * S), int(.03 * fh * S * (1 + a["tongue"]))),
                        float(np.degrees(np.arctan2(u[1], u[0]))), 0, 360, (62, 62, 128), -1, cv2.LINE_AA)
        if a["teeth"] > 0:
            self._teeth(inner, up, f, c0, S, a["teeth"])
        # soft shadow from the lips and towards the corners
        dist = cv2.distanceTransform((mask > 127).astype(np.uint8), cv2.DIST_L2, 3)
        inner *= (.45 + .55 * np.clip(dist / (.02 * fh * S), 0, 1))[..., None]
        inner = cv2.GaussianBlur(inner, (0, 0), .0045 * fh * S)
        mask = cv2.GaussianBlur(mask, (0, 0), .8 * S)
        w, h = c1 - c0
        inner = cv2.resize(inner, (int(w), int(h)), interpolation=cv2.INTER_AREA)
        al = cv2.resize(mask, (int(w), int(h)), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
        x, y = c0
        dst_patch = out[y:y + h, x:x + w].astype(np.float32)
        out[y:y + h, x:x + w] = np.clip(dst_patch * (1 - al) + inner * al, 0, 255).astype(np.uint8)
        return out

    def _teeth(self, inner: np.ndarray, up: np.ndarray, f, c0, S: int, amount: float) -> None:
        """Upper teeth belong to the skull. When the still shows them they are reused, otherwise a plain row is drawn."""
        fh, u, v = self.fh, self.u, self.v
        if self.src_gap > .03:
            su, sl = self.src[IU], self.src[IL]
            a0, a1 = su + (sl - su) * .10, su + (sl - su) * .86
            half = lambda q: float(np.linalg.norm(q[-1] - q[0]))  # noqa: E731
            k = half(up) / half(su)
            d0 = up - v * fh * .004
            d1 = d0 + (a1 - a0) * min(1.1, max(.8, k)) * amount
            S_, D_ = np.vstack([a0, a1]), (np.vstack([d0, d1]) - c0) * S
            n = len(IU)
            tri = np.array([t for i in range(1, n - 2) for t in ((i, i + 1, n + i), (i + 1, n + i + 1, n + i))], np.int32)
            H, W = inner.shape[:2]
            mx, my = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
            cov = self._raster(D_.astype(np.float32), S_.astype(np.float32), tri, (H, W), mx, my)
            tex = cv2.remap(self.base, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            al = cv2.GaussianBlur(cov.astype(np.float32), (0, 0), .006 * fh * S)[..., None]
            al = np.clip(al * 2 - 1, 0, 1)
            inner[:] = inner * (1 - al) + tex * al
            return
        t = np.linspace(-1, 1, 11)
        half = np.linalg.norm(up[-1] - up[0]) / 2
        c = (up[0] + up[-1]) / 2
        sag = float((up[5] - c) @ v)
        top = c + np.outer(t * half * .8, u) + np.outer(sag * (1 - t ** 2) - .012 * fh, v)
        bot = top + np.outer(.034 * fh * amount * (1 - .35 * t ** 2) + .012 * fh, v)
        cv2.fillPoly(inner, [f(np.vstack([top, bot[::-1]]))], tuple(float(x) for x in self.tooth * .85), cv2.LINE_AA)

    def _gaze(self, out: np.ndarray, dst: np.ndarray, eye, a: dict) -> None:
        """Slide the iris inside the eye opening; lids and eye corners stay where they are."""
        U, L, _, I, _ = eye
        c = dst[I[0]]
        r = float(np.mean([np.linalg.norm(self.src[i] - self.src[I[0]]) for i in I[1:]])) * 1.2
        sh = np.clip(np.hypot(a["gaze_x"], a["gaze_y"]), 0, 1) * .5 * r
        dr = self.u * a["gaze_x"] + self.v * a["gaze_y"]
        s = dr / (np.linalg.norm(dr) + 1e-6) * sh
        x0, y0 = np.maximum(0, np.floor(np.minimum(dst[U].min(0), dst[L].min(0)) - 4).astype(int))
        x1, y1 = np.ceil(np.maximum(dst[U].max(0), dst[L].max(0)) + 4).astype(int)
        patch = out[y0:y1, x0:x1].copy()
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        rho = np.hypot(xx - c[0] - s[0], yy - c[1] - s[1]) / r
        w = 1 - smooth(1.0, 2.3, rho).astype(np.float32)        # full shift on the iris, eased out over the white
        o = np.array([x0, y0], np.float32)
        moved = cv2.remap(patch, np.float32(xx - x0 - s[0] * w), np.float32(yy - y0 - s[1] * w), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        m = np.zeros(patch.shape[:2], np.uint8)
        cv2.fillPoly(m, [np.round((np.vstack([dst[U], dst[L][::-1]]) - o) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        m = cv2.GaussianBlur(m, (0, 0), 1.2).astype(np.float32)[..., None] / 255
        out[y0:y1, x0:x1] = np.clip(patch * (1 - m) + moved * m, 0, 255).astype(np.uint8)

    def lid_colour(self, eye) -> np.ndarray:
        """9 colours across the eye, read from the skin just above the crease and cleaned of lash and brow pixels."""
        U, _, C, _, B = eye
        c, bl = self.src[C], self.src[B[5:]]
        px = cv2.GaussianBlur(self.base, (0, 0), .006 * self.fh)
        rows = []
        for t in (-.25, .1, .22, .34):
            q = []
            for i in range(9):
                k = np.clip((i - 1) / 6 * 4, 0, 4)
                e = bl[int(k)] * (1 - k % 1) + bl[min(4, int(k) + 1)] * (k % 1)
                q.append(c[i] + (e - c[i]) * t if t > 0 else c[i] + (self.src[U[i]] - c[i]) * -t)
            q = np.round(np.array(q)).astype(int)
            rows.append(px[q[:, 1], q[:, 0]].astype(np.float32))
        r = np.stack(rows)                                      # (4, 9, 3)
        order = np.argsort(r.mean(2), 0)
        pick = np.take_along_axis(r, order[2:3, :, None], 0)[0]  # second brightest of the four
        pad = np.vstack([pick[1:2]] * 2 + [pick[1:-1]] + [pick[-2:-1]] * 3)[:11]
        lum = pad.mean(1)
        pad = np.where((lum < np.median(lum) * .82)[:, None], np.median(pad, 0), pad)
        return cv2.GaussianBlur(pad[1:10], (1, 5), 1.2)

    def _lid(self, out: np.ndarray, dst: np.ndarray, eye, openness: float) -> np.ndarray:
        """Eyelid layer drawn over the untouched eye, from the crease to the moving lash line."""
        U, L, C, _, _ = eye
        shut = 1 - openness
        eh = float(np.linalg.norm(dst[L[4]] - dst[U[4]]))
        ends = np.sin(np.linspace(0, np.pi, 9)) ** .5
        low = dst[L] + np.outer(ends * .10 * eh + .03 * eh, self.v)
        lash = dst[U] * openness + low * (1 - openness)
        crease = dst[C] + (lash - dst[U]) * .10
        n = 9
        D = np.vstack([crease, lash])
        x0, y0 = np.maximum(0, np.floor(D.min(0) - 6).astype(int))
        x1, y1 = np.ceil(D.max(0) + 8).astype(int)
        shape = (y1 - y0, x1 - x0)
        o = np.array([x0, y0], np.float32)
        # Lid texture: the still has none, so its colour is taken from the clean skin between crease and brow.
        tri = np.array([t for i in range(n - 1) for t in ((i, i + 1, n + i), (i + 1, n + i + 1, n + i))], np.int32)
        uvs = np.array([[i / (n - 1) * 100, r * 100] for r in (0, 1) for i in range(n)], np.float32)
        mx, my = np.zeros(shape, np.float32), np.zeros(shape, np.float32)
        cov = self._raster(D - o, uvs, tri, shape, mx, my)
        s_, t_ = np.clip(mx / 100, 0, 1), np.clip(my / 100, 0, 1)      # across the eye, crease -> lash line
        shade = (.93 + .09 * np.sin(np.pi * s_)) * (1.02 - .15 * t_ ** 2)
        cols = self.lid_colour(eye)
        skin = np.stack([np.interp(s_, np.linspace(0, 1, 9), cols[:, k]) for k in range(3)], 2) * shade[..., None] + self.grain[:shape[0], :shape[1], None]
        mask = np.zeros(shape, np.uint8)
        cv2.fillPoly(mask, [np.round((np.vstack([crease, lash[::-1]]) - o) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        al = cv2.GaussianBlur(np.where(cov, mask, 0).astype(np.uint8), (0, 0), .8).astype(np.float32) / 255
        al *= (smooth(0, .35, t_) * smooth(0, .07, s_) * smooth(0, .07, 1 - s_)).astype(np.float32) * min(1., shut * 5)
        lashes = np.zeros(shape, np.uint8)
        cv2.polylines(lashes, [np.round((lash - o) * 16).astype(np.int32)], False, 255, max(1, round(.0055 * self.fh)), cv2.LINE_AA, 4)
        lm = cv2.GaussianBlur(lashes, (0, 0), .9).astype(np.float32) / 255 * min(1., shut * 2.5) * .75
        patch = out[y0:y1, x0:x1].astype(np.float32)
        patch = patch * (1 - al[..., None]) + skin * al[..., None]
        patch = patch * (1 - lm[..., None]) + np.array([28, 30, 42], np.float32) * lm[..., None]
        out[y0:y1, x0:x1] = np.clip(patch, 0, 255).astype(np.uint8)
        return out
