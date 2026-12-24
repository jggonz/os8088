#!/usr/bin/env python3
"""OUT THE BACK: the surf table cut through the sea like an aquarium (a PLANNING picture, no asset pipeline).

    python3 docs/plans/floppy-flipper/surf/outtheback.py [outdir]      # writes out/outtheback*.{json,png}

Above the waterline (line W) the ball falls, below it it floats up; Juno sits astride her board in the middle and her
fins kick both ways. HOW IT IS PAINTED: every still thing is drawn as PIXEL ART, straight into palette indices, by the
class Art: a shape (a distance field), a ramp, a tone, a dark outline. Nothing is matched to a palette afterwards, so a
material never borrows another's colours. Rule of the picture: ONLY WHAT IS SOLID HAS A DARK OUTLINE.
Places are (world x, world line); inside a figure they are true units from its own origin.
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import surfkit as S  # noqa: E402

K, E, C, T = S.K, S.E, S.C, S.T
TAU, sin, cos = math.tau, math.sin, math.cos

W = 308                                                 # the waterline
HZ = 262                                                # the horizon
PL, PR, PY = 108, 212, 336                              # the fins' pivots
BD = 9                                                  # the banner hangs this much lower than its numbers
NAME = "outtheback"

COMMON = [("black", [(0, 0, 0)]),
          ("ink", [(22, 16, 40)]),
          ("wall", [(44, 52, 78), (92, 108, 138), (148, 168, 194), (206, 222, 236), (255, 255, 255)]),
          ("skin", [(104, 46, 44), (168, 88, 62), (218, 136, 92), (246, 182, 132), (255, 220, 178)]),
          ("hair", [(120, 72, 30), (188, 128, 48), (236, 190, 92), (255, 238, 164)]),
          ("fin", [(172, 78, 8), (236, 140, 12), (255, 200, 24), (255, 238, 96)]),
          ("vest", [(106, 18, 50), (180, 34, 62), (238, 74, 76), (255, 144, 124)]),
          ("rock", [(46, 34, 46), (86, 64, 66), (134, 102, 88), (182, 146, 112), (222, 192, 148)]),
          ("sky", [(52, 126, 214), (92, 168, 238), (140, 204, 250), (188, 228, 254), (226, 244, 255)]),
          ("deep", [(3, 12, 38), (5, 26, 66), (6, 46, 98), (8, 72, 132), (12, 104, 160), (26, 140, 182), (66, 180, 198),
                    (126, 216, 212), (196, 246, 230)]),
          ("weed", [(14, 52, 44), (30, 96, 54), (86, 152, 58), (172, 212, 88)]),
          ("pink", [(255, 120, 150)])]
TOP = [("az", [(16, 66, 168), (26, 86, 188), (38, 106, 202)]),
       ("sun", [(255, 214, 120), (255, 244, 190)]),
       ("beak", [(224, 120, 60), (255, 170, 96)]),
       ("grass", [(116, 172, 66), (190, 220, 104)]),
       ("wood", [(74, 48, 46), (126, 86, 66), (178, 130, 92), (220, 180, 132)]),
       ("cloud", [(158, 186, 222), (192, 212, 238), (238, 246, 254)])]
LOW = [("abyss", [(1, 3, 14), (2, 7, 24), (4, 15, 40), (9, 29, 60)]),
       ("coral", [(92, 16, 70), (172, 36, 96), (240, 88, 120), (255, 168, 160)]),
       ("orange", [(150, 54, 20), (228, 104, 32), (255, 176, 84)]),
       ("viol", [(56, 28, 104), (108, 62, 168), (178, 132, 224)]),
       ("pearl", [(196, 176, 222), (240, 226, 236)])]
# ramps made of other ramps' colours
MIX = {"skyall": [("az", 0), ("az", 1), ("az", 2), ("sky", 0), ("sky", 1), ("sky", 2), ("sky", 3), ("sky", 4)],
       "skylow": [("sky", 0), ("sky", 1), ("sky", 2), ("sky", 3), ("sky", 4)],
       "cumulus": [("sky", 2), ("cloud", 0), ("cloud", 1), ("sky", 4), ("wall", 4)],
       "cumlow": [("sky", 2), ("wall", 3), ("sky", 4), ("wall", 4)],
       "cream": [("rock", 2), ("rock", 4), ("hair", 3), ("wall", 4)],
       "white": [("wall", 1), ("wall", 2), ("wall", 3), ("wall", 4)],
       "wetrock": [("ink", 0), ("rock", 0), ("wall", 0), ("rock", 1), ("rock", 2), ("rock", 3), ("rock", 4)],
       "reef": [("deep", 0), ("deep", 1), ("wall", 0), ("deep", 3), ("wall", 1), ("deep", 6)],
       "reeflow": [("abyss", 0), ("abyss", 1), ("deep", 1), ("viol", 0), ("wall", 0), ("wall", 1), ("deep", 6)],
       "sea": [("deep", 0), ("deep", 1), ("deep", 2), ("deep", 3), ("deep", 4), ("deep", 5), ("deep", 6), ("deep", 7), ("deep", 8)],
       "sealow": [("abyss", 0), ("abyss", 1), ("abyss", 2), ("deep", 1), ("deep", 2), ("deep", 3), ("deep", 4)],
       "sand": [("rock", 2), ("rock", 3), ("rock", 4), ("hair", 3), ("skin", 4)],
       "navy": [("ink", 0), ("deep", 1), ("deep", 2), ("deep", 3)],
       "teal": [("deep", 3), ("deep", 5), ("deep", 6), ("deep", 7)],
       "eyew": [("wall", 2), ("wall", 3), ("wall", 4)],
       "whale": [("ink", 0), ("deep", 0), ("deep", 1), ("wall", 0), ("deep", 3), ("wall", 1), ("wall", 2)]}


def ramp(name):
    if name in MIX:
        return np.array([E.RAMP0[n] + k for n, k in MIX[name]], np.int16)
    n = len(E.R[name])
    return np.arange(E.RAMP0[name], E.RAMP0[name] + n, dtype=np.int16)


# ================================================================= shapes: a box round it, and a distance ==
class Sh:
    def __init__(self, box, f):
        self.box, self.f = box, f

    def __or__(self, o):
        a, b = self.box, o.box
        return Sh((min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])), lambda X, Y: np.minimum(self.f(X, Y), o.f(X, Y)))

    def __sub__(self, o):
        return Sh(self.box, lambda X, Y: np.maximum(self.f(X, Y), -o.f(X, Y)))

    def __and__(self, o):
        return Sh(self.box, lambda X, Y: np.maximum(self.f(X, Y), o.f(X, Y)))


def ell(x, y, a, b=None, rot=0.0):
    b = a if b is None else b
    r = max(a, b)
    c, s = cos(math.radians(rot)), sin(math.radians(rot))
    return Sh((x - r, y - r, x + r, y + r),
              lambda X, Y: E.sd_ell((X - x) * c + (Y - y) * s, -(X - x) * s + (Y - y) * c, (0, 0), a, b))


def cap(pts, r):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return Sh((min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r), lambda X, Y: E.sd_pline(X, Y, pts) - r)


def taper(a, b, ra, rb):
    r = max(ra, rb)

    def f(X, Y):
        vx, vy = b[0] - a[0], b[1] - a[1]
        t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
        return np.hypot(X - a[0] - t * vx, Y - a[1] - t * vy) - (ra + (rb - ra) * t)
    return Sh((min(a[0], b[0]) - r, min(a[1], b[1]) - r, max(a[0], b[0]) + r, max(a[1], b[1]) + r), f)


def poly(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return Sh((min(xs), min(ys), max(xs), max(ys)), lambda X, Y: E.sd_poly(X, Y, pts))


def curve(pts, n=6, closed=True):
    m, out = len(pts), []
    for i in range(m if closed else m - 1):
        g = (lambda j: pts[j % m]) if closed else (lambda j: pts[min(max(j, 0), m - 1)])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t
                                    + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t ** 3) for q in (0, 1)))
    if not closed:
        out.append(pts[-1])
    return out


def blob(*pts, n=6):
    return poly(curve(pts, n))


def strand(pts, r0, r1, n=6):
    """A line that tapers along a curve."""
    P = curve(pts, n, False)
    m = len(P) - 1
    s = None
    for i in range(m):
        q = taper(P[i], P[i + 1], r0 + (r1 - r0) * i / m, r0 + (r1 - r0) * (i + 1) / m)
        s = q if s is None else s | q
    return s


def box(x0, y0, x1, y1, r=0.0):
    return Sh((x0, y0, x1, y1), lambda X, Y: E.sd_box(X, Y, x0 + r, y0 + r, x1 - r, y1 - r) - r)


# ==================================================================================== the pixel painter ==
class Art:
    """A sheet of palette indices over the world rectangle (x0, y0)-(x1, y1); 0 is clear."""

    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.w, self.h = x0, y0, x1 - x0, y1 - y0
        self.ix = np.zeros((self.h, self.w), np.int16)
        self.names, self.touch = {}, np.zeros((self.h, self.w), bool)
        self.at(0, 0)

    def at(self, x, line, sc=1.0, rot=0.0, flip=False):
        self.o = (x, line * E.ASPECT, sc, math.radians(rot), -1 if flip else 1)
        return self

    def grid(self, b, pad):
        ox, oy, sc, a, fl = self.o
        c, s = cos(a), sin(a)
        P = [(ox + sc * (fl * x * c - y * s), oy + sc * (fl * x * s + y * c)) for x in (b[0], b[2]) for y in (b[1], b[3])]
        pad += 1.5
        i0 = max(0, int(math.floor(min(p[0] for p in P) - pad)) - self.x0)
        i1 = min(self.w, int(math.ceil(max(p[0] for p in P) + pad)) - self.x0)
        j0 = max(0, int(math.floor((min(p[1] for p in P) - pad) / E.ASPECT)) - self.y0)
        j1 = min(self.h, int(math.ceil((max(p[1] for p in P) + pad) / E.ASPECT)) - self.y0)
        if i1 <= i0 or j1 <= j0:
            return None
        X, Y = np.meshgrid((np.arange(2 * i0, 2 * i1) + 0.5) / 2 + self.x0, ((np.arange(2 * j0, 2 * j1) + 0.5) / 2 + self.y0) * E.ASPECT)
        X, Y = (X - ox) / sc, (Y - oy) / sc
        return (slice(j0, j1), slice(i0, i1)), (X * c + Y * s) * fl, -X * s + Y * c

    def put(self, sh, rp, v=0.5, out=0.0, line="ink", lit=0.0, fall=6.0, dith=0.0, name=None, clip=None, under=False, mask=None):
        """Fill `sh` with ramp `rp` at tone v (0..1, or fn(X, Y) in the figure's own units). lit: how much the edge
        turned to the light is lighter and the far one darker, over `fall` units. out: a dark outline, units. dith: 0
        hard bands, 1 dithered. mask: fn(X, Y) -> bool, where it may go (true units of the figure). name: remember this shape; clip: paint only inside a remembered one."""
        g = self.grid(sh.box, out * self.o[2])
        if g is None:
            return self
        sl, X, Y = g
        d = sh.f(X, Y).astype(np.float32) * self.o[2]
        half = lambda q: q.reshape(q.shape[0] // 2, 2, q.shape[1] // 2, 2).mean((1, 3))                    # noqa: E731
        t = np.broadcast_to(np.asarray(v(X, Y) if callable(v) else v, np.float32), d.shape)
        if lit:
            gy, gx = np.gradient(d, 0.6, 0.5)
            n = np.hypot(gx, gy) + 1e-6
            t = t + lit * (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n * np.clip(1 + d / fall, 0, 1)
        r = ramp(rp)
        m = half(E.aa(d)) > 0.5
        old = self.ix[sl]
        b = S.bayer(m.shape, (slice(sl[0].start + self.y0, None), slice(sl[1].start + self.x0, None))) - 0.5
        q = np.clip(np.floor(half(t) * (len(r) - 1) + 0.5 + b * dith), 0, len(r) - 1).astype(int)
        ok = np.ones(m.shape, bool)
        if clip:
            for nm in clip.split("+"):
                ok &= self.names[nm][sl]
        if under:
            ok &= old == 0
        if mask:
            ok &= half(mask(X, Y).astype(np.float32)) > 0.5
        if out:
            o = (half(E.aa(d - out * self.o[2])) > 0.5) & ok
            old[o] = ramp(line)[0]
            self.touch[sl] |= o
        old[m & ok] = r[q][m & ok]
        self.touch[sl] |= m & ok
        if name:
            k = np.zeros(self.ix.shape, bool)
            k[sl] = m & ok
            self.names[name] = k
        return self

    def dot(self, x, y, rp, k):
        """One pixel, at figure units."""
        ox, oy, sc, a, fl = self.o
        px, py = ox + sc * (fl * x * cos(a) - y * sin(a)), (oy + sc * (fl * x * sin(a) + y * cos(a))) / E.ASPECT
        i, j = int(math.floor(px)) - self.x0, int(math.floor(py)) - self.y0
        if 0 <= i < self.w and 0 <= j < self.h:
            self.ix[j, i] = ramp(rp)[k]
            self.touch[j, i] = True

    def text(self, x, y, s, rp, k, font=None, sx=1, sy=1, centre=False):
        m = E.scale_mask(E.text_mask(s, font or E.F3), sx, sy)
        if centre:
            x -= m.shape[1] // 2
        j, i = int(y) - self.y0, int(x) - self.x0
        v = self.ix[j:j + m.shape[0], i:i + m.shape[1]]
        m = m[:v.shape[0], :v.shape[1]]
        v[m] = ramp(rp)[k]
        self.touch[j:j + m.shape[0], i:i + m.shape[1]] |= m

    def field(self, mask, rp, v, dith=1.0, sl=None):
        """Whole-sheet painting at world resolution: mask and v are arrays of the sheet's (or window's) shape."""
        r = ramp(rp)
        sl = sl or (slice(0, self.h), slice(0, self.w))
        b = S.bayer(v.shape, (slice(sl[0].start + self.y0, None), slice(sl[1].start + self.x0, None))) - 0.5
        q = np.clip(np.floor(v * (len(r) - 1) + 0.5 + b * dith), 0, len(r) - 1).astype(int)
        self.ix[sl][mask] = r[q][mask]

    def sprite(self, t, name, keep=None):
        px = self.ix.copy()
        if keep is not None:
            px[~keep] = 0
        ys, xs = np.nonzero(px)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        t.sprites[name] = dict(x=int(self.x0 + x0), y=int(self.y0 + y0), px=px[y0:y1, x0:x1].astype(np.uint8))


def facets(X, Y, cell, seed=0, sx=1.0, sy=1.0):
    """Broken rock: (a tone of its own for each lump, 0..1; how near its edge, 0 at the edge; which side of the lump, -1 lit .. 1)."""
    x, y = X / cell / sx, Y / cell / sy
    i, j = np.floor(x), np.floor(y)
    d1, d2 = np.full(X.shape, 9.0), np.full(X.shape, 9.0)
    val, side = np.zeros(X.shape), np.zeros(X.shape)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            px = i + a + 0.5 + (S.hash2(i + a, j + b, seed) - 0.5) * 0.9
            py = j + b + 0.5 + (S.hash2(i + a, j + b, seed + 5) - 0.5) * 0.9
            d = np.hypot(x - px, y - py)
            m = d < d1
            d2 = np.where(m, d1, np.minimum(d2, d))
            val = np.where(m, S.hash2(i + a, j + b, seed + 9), val)
            side = np.where(m, (x - px) * 0.6 + (y - py) * 0.9, side)
            d1 = np.where(m, d, d1)
    return val, d2 - d1, np.clip(side * 1.6, -1, 1)


# ============================================================================================= Juno ==
def juno_head(A, gaze=(0, 0.3), lid=0.45, brow=(0, 0), mouth="flat", cheeks=None, tilt=0, wet=False):
    """Her head, its centre at the painter's origin. gaze -1..1; lid 0 open .. 1 shut; brow: lift of each."""
    # the ponytail's stub, and hair behind
    A.put(blob((9, -24), (13, -35), (19, -40), (20, -34), (27, -37), (25, -30), (31, -29), (24, -23), (16, -18)), "hair", 0.55, 1.2, lit=0.4, fall=5)
    A.put(cap([(11, -26), (17, -22)], 2.2), "vest", 0.6, 1.0, lit=0.3)
    A.put(blob((-23, -6), (-23, -20), (-12, -30), (6, -31), (20, -23), (24, -8), (24, 6), (20, 14), (15, 8), (-15, 8), (-20, 15), (-24, 6)), "hair", 0.25, 1.2)
    for s in (-1, 1):                                                                # ears
        A.put(ell(21.5 * s, 2, 4, 5.5), "skin", 0.5 if s < 0 else 0.3, 1.1, lit=0.2)
        A.put(ell(21.5 * s, 2.5, 1.6, 3), "skin", 0.25)
    wide = 4.5 if mouth == "puff" else 0
    face = blob((-20, -8), (-18, -20), (-7, -26), (7, -26), (18, -20), (20, -8), (19.5 + wide, 7), (13 + wide, 18), (5, 23), (-5, 23), (-13 - wide, 18), (-19.5 - wide, 7))
    A.put(face, "skin", 0.78, 1.2, name="face")
    A.put(blob((22, -20), (13, -14), (15, 0), (13, 10), (5, 19), (-6, 24), (10, 28), (26, 20)), "skin", 0.52, clip="face")   # the side in shade
    A.put(blob((-19, -14), (-15, -20), (-12, -14), (-14, -2), (-18, 2)), "skin", 1.0, clip="face")
    A.put(blob((-22, -26), (22, -26), (20, -12), (10, -13.5), (2, -11), (-8, -13), (-19, -11)), "skin", 0.45, clip="face")          # the fringe's shadow
    if cheeks:
        for s in (-1, 1):
            A.put(ell(16 * s, 10, 6, 4.6), cheeks[0], cheeks[1], clip="face")
    # eyes
    for s, br in ((-1, brow[0]), (1, brow[1])):
        ex, ey = 8.6 * s, -1.0
        A.put(ell(ex, ey, 6.3, 5.4), "skin", 0.25, clip="face")
        A.put(ell(ex, ey + 0.4, 5.6, 4.9), "eyew", 1.0 if s < 0 else 0.6, clip="face", name="eye%d" % s)
        gx, gy = ex + gaze[0] * 3.0, ey + 0.4 + gaze[1] * 2.6
        A.put(ell(gx, gy, 2.9, 3.1), "deep", 0.5, clip="eye%d" % s)
        A.put(ell(gx, gy, 1.5, 1.7), "ink", 0, clip="eye%d" % s)
        A.dot(gx - 1.5, gy - 1.6, "wall", 4)
        top = ey - 5.2 + lid * 9.4                                                    # the lid: a flat, unimpressed line
        A.put(box(ex - 7, ey - 6.4, ex + 7, top) & ell(ex, ey, 6.3, 5.6), "skin", 0.62 if s < 0 else 0.5, clip="face")
        A.put(cap([(ex - 5.6 * 1.05, top + 0.4), (ex + 5.6 * 1.05, top + 0.4)], 0.75), "ink", 0, clip="face")
        A.put(strand([(ex - 6.0, -10.2 - br), (ex, -11.4 - br * 1.3), (ex + 6.0, -10.2 - br)], 1.3, 1.1), "hair", 0.0)
    # zinc, freckles, mouth
    A.put(blob((-7.4, 5.4), (-3, 3.2), (0, 1.0), (3, 3.2), (7.4, 5.4), (7.6, 8.2), (3.6, 9.4), (0, 10.2), (-3.6, 9.4), (-7.6, 8.2)), "white", 1.0, name="zinc")
    A.put(strand([(-1.4, 9.2), (0, 9.9), (1.6, 9.2)], 0.4, 0.4), "wall", 0.4)
    A.put(blob((1, 4), (9, 4), (9, 10), (0, 11), (3, 7.6)), "white", 0.68, clip="zinc")
    for x, y in ((-15, 6), (-12, 9), (-16.5, 9.5), (-11.6, 5.4), (12, 6), (15, 8.6), (11.4, 9.8), (16.6, 5.4)):
        A.dot(x, y, "skin", 1)
    if mouth == "flat":
        A.put(cap([(-5.4, 14.8), (4.6, 14.8)], 0.8), "skin", 0.0)
        A.dot(-6.6, 15.6, "skin", 0)
        A.put(cap([(-2, 17.6), (2, 17.6)], 0.5), "skin", 0.25)
    elif mouth == "smirk":
        A.put(cap([(-5, 15.6), (3, 15.2), (7, 12.6)], 0.8), "skin", 0.0)
        A.put(cap([(-2, 18), (3, 17.8)], 0.5), "skin", 0.25)
    elif mouth == "side":
        A.put(cap([(-6, 14), (0, 15.2), (4, 15.8)], 0.8), "skin", 0.0)
    elif mouth == "puff":
        A.put(ell(0, 15.6, 3.0, 2.2), "skin", 0.0)
        A.put(ell(0, 15.6, 1.4, 0.8), "vest", 0.8)
    elif mouth == "o":
        A.put(ell(0, 15.6, 3.0, 2.6), "skin", 0.0)
    elif mouth == "grin":
        A.put(blob((-8, 12), (0, 14), (8, 11.6), (5, 18), (-2, 19), (-6, 17)), "skin", 0.0, name="grin")
        A.put(blob((-8, 12), (0, 14), (8, 11.6), (6, 15), (-5, 15.4)), "wall", 1.0, clip="grin")
    # the fringe, bleached at the ends
    A.put(blob((-21, -2), (-23, -16), (-13, -29), (4, -30.5), (18, -23), (22, -10), (20.5, -1), (17, -11), (13, -16.5), (9, -12), (3, -17), (-3, -11.6),
               (-8, -17), (-14, -11), (-17, -12)), "hair", 0.62, 1.1, name="fringe")
    A.put(blob((-18, -20), (-10, -27), (0, -28.5), (-3, -24), (-12, -20), (-19, -10)), "hair", 1.0, clip="fringe")
    A.put(blob((8, -30), (24, -22), (24, 0), (18, -10), (14, -19)), "hair", 0.33, clip="fringe")
    for p in ([(-4, -28), (-9, -21), (-14, -13)], [(3, -29), (3, -22), (-3, -13)], [(6, -28), (12, -22), (17, -12)]):
        A.put(strand(p, 0.7, 0.4), "hair", 0.33, clip="fringe")


def hand(A, x, y, rot, thumb=1, v=0.72):
    o = A.o
    ox, oy, sc, a, fl = o
    A.o = (ox + sc * (fl * x * cos(a) - y * sin(a)), oy + sc * (fl * x * sin(a) + y * cos(a)), sc, a + math.radians(rot), fl)
    A.put(blob((-5, -4), (1, -5.4), (7, -4.6), (9.4, -1), (9, 3.4), (3, 5), (-5, 4)), "skin", v, 1.1, lit=0.22, fall=4)
    for q in (-2.2, 0.6, 3.2):
        A.put(cap([(4.4, q), (9, q + 0.3)], 0.35), "skin", 0.25)
    A.put(taper((-1, -3 * thumb), (4, -6.6 * thumb), 2.2, 1.7), "skin", v, 0.8, lit=0.2)
    A.o = o


def vest_cloth(A, sh, v=0.62, name="vest", out=1.2):
    A.put(sh, "vest", v, out, lit=0.26, fall=7, name=name)


def juno_sit(A, pose="chin", bob=0, **face):
    """Juno astride her board, facing us. Origin: the waterline under her."""
    o = A.at(160, W + bob).o
    # the board, nose towards us
    bd = blob((-20, -26), (20, -26), (28, -12), (25, 6), (12, 17), (0, 20), (-12, 17), (-25, 6), (-28, -12))
    A.put(bd, "cream", 0.86, 1.3, lit=0.18, fall=5, name="board")
    A.put(bd - blob((-17, -28), (17, -28), (24, -12), (21, 3.6), (10, 13), (0, 15.4), (-10, 13), (-21, 3.6), (-24, -12)), "teal", 0.45, clip="board")
    A.put(blob((8, -30), (30, -26), (30, 10), (8, 20), (15, 0)), "cream", 0.5, clip="board", dith=0.6)
    A.put(box(-1.6, -26, 1.6, 21), "vest", 0.66, clip="board")
    A.put(box(-7, -26, -5, 21) | box(5, -26, 7, 21), "teal", 0.5, clip="board")
    # legs: over the board's rails, knees out, shins into the water
    for s in (-1, 1):
        sh = 0.72 if s < 0 else 0.56
        A.put(taper((52 * s, -17), (52 * s, 34), 9.4, 6.4), "skin", sh - 0.12, 1.2, lit=0.28, fall=8)
        A.put(taper((14 * s, -15), (50 * s, -21), 13.5, 11.4), "skin", sh, 1.2, lit=0.30, fall=10, name="thigh")
        A.put(ell(51 * s, -22, 6, 5), "skin", sh + 0.2, clip="thigh")
        A.put(blob((8 * s, -32), (28 * s, -34), (36 * s, -30), (39 * s, -18), (36 * s, -5), (26 * s, -1), (8 * s, 0)), "navy", 0.7 if s < 0 else 0.45, 1.2, lit=0.25, name="short")
        A.put(cap([(35 * s, -31), (38 * s, -18), (35 * s, -4)], 1.3), "wall", 0.75, clip="short")
    # the vest: three sizes too large
    neck = taper((0, -84), (0, -70), 8.5, 9)
    A.put(neck, "skin", 0.36, 1.2)
    body = blob((-12, -77), (12, -77), (27, -70), (31, -50), (33, -26), (31, -12), (18, -9), (4, -11), (-14, -8), (-31, -12), (-33, -28), (-30, -52), (-27, -70))
    far = pose != "up"
    vest_cloth(A, body)
    A.put(blob((10, -80), (30, -72), (36, -20), (20, -6), (8, -9), (17, -30), (12, -52)), "vest", 0.32, clip="vest")
    for p in ([(-26, -20), (-14, -24), (-4, -20)], [(22, -18), (12, -24), (4, -34)], [(-20, -40), (-10, -36), (0, -38)], [(24, -46), (14, -44), (8, -50)]):
        A.put(strand(p, 1.2, 0.3), "vest", 0.0 if p[0][0] > 0 else 0.34, clip="vest")
    A.put(strand([(-24, -58), (-18, -62), (-12, -60)], 1.3, 0.3), "vest", 1.0, clip="vest")
    A.put(strand([(-12, -76), (-6, -71), (0, -69.6), (6, -71), (12, -76)], 1.9, 1.9), "wall", 0.75, 0.8)            # the collar
    # a print on the chest: a small sun over two waves, washed out
    A.put(ell(0, -50, 7.5) - box(-10, -49, 10, -40), "hair", 1.0, clip="vest")
    A.put(cap(curve([(-10, -46), (-5, -48), (0, -46), (5, -48), (10, -46)], 5, False), 1.0) | cap(curve([(-10, -42), (-5, -44), (0, -42), (5, -44), (10, -42)], 5, False), 1.0), "wall", 0.76, clip="vest")

    def sleeve(a, b, s):
        A.put(taper(a, b, 10.0, 12.0), "vest", 0.64 if s < 0 else 0.42, 1.2, lit=0.28, fall=8, name="sl")
        ux, uy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        e = (b[0] + ux * 7.4, b[1] + uy * 7.4)
        A.put(cap([(e[0] - uy * 14, e[1] + ux * 14), (e[0] + uy * 14, e[1] - ux * 14)], 1.5), "wall", 0.75, clip="sl")
    if pose == "chin":                                      # bored: her chin on her fist, her elbow on her knee
        sleeve((-25, -64), (-37, -42), -1)
        sleeve((25, -64), (38, -44), 1)
        A.put(taper((41, -36), (50, -26), 5.4, 4.6), "skin", 0.5, 1.2, lit=0.2)
        hand(A, 52, -23, 60, 1, 0.6)
        A.put(taper((-42, -32), (-19, -72), 5.8, 4.6), "skin", 0.72, 1.2, lit=0.25)
        A.at(160 - 1, W + bob - 86.5, sc=1.1, rot=-5)
        juno_head(A, **face)
        A.o = o
        hand(A, -17, -79, -20, -1, 0.75)
    elif pose == "knees":                                   # both hands on her knees
        for s in (-1, 1):
            sleeve((25 * s, -64), (39 * s, -44), s)
            A.put(taper((42 * s, -36), (51 * s, -26), 5.4, 4.6), "skin", 0.72 if s < 0 else 0.5, 1.2, lit=0.2)
            hand(A, 53 * s, -24, 90 - 26 * s, -s, 0.75 if s < 0 else 0.6)
        A.at(160, W + bob - 88, sc=1.1)
        juno_head(A, **face)
        A.o = o
    elif pose == "reach":                                   # leaning after a ball that is leaving, not very far
        sleeve((25, -64), (38, -44), 1)
        A.put(taper((41, -36), (50, -26), 5.4, 4.6), "skin", 0.5, 1.2, lit=0.2)
        hand(A, 52, -23, 60, 1, 0.6)
        A.at(160 - 4, W + bob - 87, sc=1.1, rot=-7)
        juno_head(A, **face)
        A.o = o
        sleeve((-25, -64), (-44, -58), -1)
        A.put(taper((-54, -56), (-76, -60), 5.4, 4.2), "skin", 0.75, 1.2, lit=0.25)
        hand(A, -80, -61, 186, -1, 0.8)


# ======================================================================================== the sky ==
def lines(a):
    return a / E.ASPECT


def paint_sky(P):
    X, Y = E.XW, E.YW
    y = lines(Y)
    v = np.clip(y / HZ, 0, 1)
    n = S.fnoise(X, Y * 2.2, 90, 5) - 0.5
    P.field(y < 200, "skyall", np.clip(0.02 + 0.92 * v ** 1.05 + 0.05 * n, 0, 1), 0.9)
    P.field((y >= 200) & (y < HZ + 6), "skylow", np.clip((0.02 + 0.92 * v ** 1.05 + 0.05 * n - 3 / 7) / (4 / 7), 0, 1), 0.9)


def cloud(P, x, line, sc, puffs, base=0.0, rp="cumulus", flip=False):
    """A cumulus: puffs (x, y, r), the far ones first; a flat, blue foot."""
    P.at(x, line, sc, flip=flip)
    for px, py, r in puffs:
        q = ell(px, py, r, r * 0.92) & box(-200, -200, 200, base)
        P.put(q, rp, lambda X, Y, r=r, py=py: 0.70 - 0.5 * np.clip((Y - py) / r, -0.5, 1) + 0.10 * (S.noise(X * sc + x, Y * sc, 7, 3) - 0.5), lit=0.42, fall=r * 0.8, dith=0.7)
    P.at(0, 0)


BIG = [(-34, -10, 14), (30, -12, 15), (-18, -24, 17), (14, -28, 19), (0, -40, 15), (-44, -4, 9), (44, -5, 10), (-26, -8, 13), (24, -7, 13), (-8, -13, 17), (9, -11, 15), (52, -2, 6)]
SMALL = [(-16, -5, 8), (14, -6, 9), (0, -11, 12), (-6, -4, 8), (8, -3, 8), (24, -2, 5)]


def paint_clouds(P):
    cloud(P, 176, 176, 1.25, BIG)
    cloud(P, 262, 128, 0.9, BIG, flip=True)
    cloud(P, 122, 122, 0.8, SMALL)
    cloud(P, 214, 92, 0.75, SMALL, flip=True)
    cloud(P, 18, 92, 0.9, SMALL)
    # the far bank along the horizon
    for q in ((112, 262, 0.8, SMALL), (206, 262, 1.0, SMALL), (236, 262, 0.7, BIG), (150, 262, 0.5, BIG), (292, 262, 0.9, SMALL)):
        cloud(P, *q, rp="cumlow")


def headland(P):
    """The cliff, and on it the lighthouse: far away, so no dark outline."""
    edge = [(-4, 112), (16, 108), (40, 112), (70, 119), (91, 123), (97, 129), (91, 140), (94, 158), (84, 176), (88, 196), (78, 214), (82, 236), (72, 252), (78, 268), (-4, 268)]
    sh = poly([(a, b * 1.2) for a, b in edge])

    def rock(X, Y):
        xx = X + 9 * np.sin(Y / 23) + 5 * np.sin(Y / 9)
        v, e, s = facets(xx, Y, 15, 4, 0.8, 2.1)
        strata = 0.10 * np.sin((Y + 5 * np.sin(X / 17)) / 4.2)
        far = np.clip((lines(Y) - 110) / 160, 0, 1)
        return 0.62 + 0.30 * (v - 0.5) - 0.24 * s + strata - 0.45 * (e < 0.10) - 0.25 * (X > 78 - 0.05 * Y) - 0.10 * far
    P.put(sh, "cliffy", rock, 0.9, line="farline", lit=0.18, fall=5, dith=0.5, name="cliff")
    # turf, hanging over the edge
    def turf(X, Y):
        lim = 112 + 0.11 * np.clip(X, 0, 100) + 5.0 * S.noise(X, X * 0, 6, 2) + 3 * S.noise(X, X * 0, 2.5, 8)
        return lines(Y) < lim + 1
    P.put(sh, "turf", lambda X, Y: 0.55 + 0.8 * (S.noise(X, Y, 5, 12) - 0.4) + 0.2 * (X < 60), clip="cliff", mask=turf, dith=0.6)
    P.put(sh, "cliffy", 0.05, clip="cliff", mask=lambda X, Y: turf(X, Y - 2.0) & ~turf(X, Y))
    # a path and a cottage
    P.at(28, 111)
    P.put(box(-11, -10, 11, 0), "white", 0.95, 0.8, line="farline")
    P.put(box(3, -10, 11, 0), "white", 0.5)
    P.put(poly([(-13, -9), (-8, -17), (9, -17), (13, -9)]), "vest", 0.62, 0.8, line="farline")
    P.put(poly([(3, -9), (5, -17), (9, -17), (13, -9)]), "vest", 0.3)
    P.put(box(-7, -7, -3, -3) | box(5, -6, 8, 0), "deep", 0.4)
    # the lighthouse
    P.at(76, 121)
    tw = poly([(-9, 0), (-6.4, -52), (6.4, -52), (9, 0)])
    P.put(tw, "white", 1.0, 0.9, line="farline", name="tower")
    for k in range(3):
        P.put(box(-12, -48 + 17 * k, 12, -39 + 17 * k), "vest", 0.62, clip="tower")
    P.put(poly([(2, 0), (2.4, -52), (8, -52), (10, 0)]), "white", 0.62, clip="tower", mask=lambda X, Y: ((Y + 48) % 17 > 9))
    P.put(poly([(2, 0), (2.4, -52), (8, -52), (10, 0)]), "vest", 0.34, clip="tower", mask=lambda X, Y: ((Y + 48) % 17 <= 9))
    P.put(box(-2.2, -30, 0.8, -25) | box(-2.2, -9, 1.2, 0), "ink", 0)
    P.put(box(-9, -55.5, 9, -52), "wall", 0.1, 0)
    P.put(box(-5, -66, 5, -55), "hair", 1.0, 0.9, line="farline", name="glass")
    P.put(box(-0.6, -66, 0.6, -55) | box(3, -66, 5, -55), "hair", 0.45, clip="glass")
    P.put(poly([(-7, -65), (0, -74), (7, -65)]), "vest", 0.5, 0.9, line="farline")
    P.put(poly([(1, -65), (0, -74), (7, -65)]), "vest", 0.25)
    P.put(cap([(0, -74), (0, -79)], 0.5), "wall", 0.2)
    P.put(cap([(-9, -58.5), (9, -58.5)], 0.4), "wall", 0.1)
    P.at(0, 0)


def rope(P, pts, r=2.7):
    """A thick white rope: a rail of this table."""
    Q = [(a, b * 1.2) for a, b in pts]
    s = cap(Q, r)

    def tw(X, Y):
        d, st, side = E.pline_stn(X, Y, Q)
        u = (st / 7.0 + side * d / (3.2 * r)) % 1.0
        return 0.92 - 0.75 * np.clip(np.abs(u - 0.5) * 2 - 0.55, 0, 1) / 0.45 - 0.35 * np.clip(-side * d / r, 0, 1)
    P.put(s, "ropey", tw, 1.1)


def plane(P):
    """The biplane, and its banner's frame: display 1 is the banner."""
    P.at(0, BD)
    P.put(cap([(238, 26 * 1.2), (252, 37 * 1.2), (262, 40 * 1.2)], 0.4) | cap([(238, 50 * 1.2), (252, 37 * 1.2)], 0.4), "ink", 0)
    s = box(97, 8 * 1.2, 239, 68 * 1.2, 2)
    wav = blob(*[(a, b * 1.2) for a, b in ((97, 9), (132, 7), (168, 9), (204, 7), (239, 9), (240, 38), (239, 67), (204, 69), (168, 67), (132, 69), (97, 67), (96, 38))])
    P.put(wav, "cream", lambda X, Y: 0.86 + 0.13 * np.sin(X / 11 + 0.6), 1.2, dith=0.5, name="cloth")
    P.put(s, "vest", 0.62, clip="cloth", mask=lambda X, Y: (np.floor((X + Y) / 7) % 2 == 0) & ((np.abs(lines(Y) - 38) > 26.4) | (np.abs(X - 168) > 66)))
    P.put(box(102.6, 12.6 * 1.2, 233.4, 63.4 * 1.2, 1), "ink", 0)
    P.put(cap([(238.5, 9 * 1.2), (238.5, 67 * 1.2)], 1.6), "wood", 0.7, 1.0, lit=0.3, fall=2)
    P.at(284, 40 + BD)
    P.put(poly([(-24, -3), (-31, -13), (-25, -13), (-15, -4)]), "vest", 0.45, 1.1, lit=0.2)                          # the tail
    P.put(cap([(-27, -1), (-17, -1)], 1.6), "vest", 0.7, 1.0)
    P.put(blob((-26, -3), (-8, -8), (8, -9), (18, -7), (20, 0), (17, 6), (4, 8), (-12, 4), (-26, 0)), "vest", 0.62, 1.2, lit=0.34, fall=6)
    P.put(cap([(-22, -1), (12, 1)], 0.9), "wall", 0.95)
    P.put(cap([(-1, 8), (-3, 14)], 0.8) | cap([(6, 8), (6, 14)], 0.8), "wall", 0.1)
    P.put(ell(1, 15, 3.6), "ink", 0)
    P.put(ell(1, 15, 1.4), "wall", 0.7)
    for x in (-6, 9):
        P.put(cap([(x, -20), (x + 2, 7)], 0.6), "wood", 0.3)
    P.put(ell(-5, -10.5, 4.4, 4.6), "skin", 0.7, 1.0, lit=0.2)                                                      # the pilot
    P.put(ell(-5.4, -12.6, 4.6, 3.4), "rock", 0.35, 0.8)
    P.put(ell(-2.6, -10.6, 1.8), "eyew", 1.0, 0.7)
    P.put(strand([(-8, -7), (-15, -9), (-21, -5), (-27, -8)], 1.7, 0.8), "hair", 1.0, 0.8)
    P.put(box(-10, -22.5, 14, -19, 1.5), "fin", 0.75, 1.1, lit=0.25, fall=2)
    P.put(box(-9, 4.6, 13, 7.6, 1.5), "fin", 0.6, 1.1, lit=0.25, fall=2)
    P.put(ell(20, -1, 2.6, 5), "wall", 0.6, 1.0, lit=0.3)
    P.at(0, 0)


def pier(P):
    """Planks, piles and a boy: solid, so outlined."""
    P.at(0, 0)
    for x, lean in ((268, -2), (296, 1)):                                                                            # the piles
        P.put(taper((x + lean, 160 * 1.2), (x, 338 * 1.2), 4.8, 5.4), "pile", lambda X, Y, x=x: 0.62 - 0.10 * (X - x) + 0.12 * np.sin(Y / 3 + S.noise(X * 2, Y / 6, 4, 3) * 6) - 0.35 * (lines(Y) > 286), 1.2, name="pile%d" % x)
        P.put(box(x - 8, 292 * 1.2, x + 8, W * 1.2 + 4), "weed", lambda X, Y: 0.2 + 0.7 * S.noise(X, Y, 3, 5), clip="pile%d" % x, mask=lambda X, Y: lines(Y) > 293 + 6 * S.noise(X, Y * 0, 3, 7))
    P.put(cap([(268, 178 * 1.2), (296, 230 * 1.2)], 1.8) | cap([(296, 178 * 1.2), (268, 230 * 1.2)], 1.8), "pile", 0.4, 1.0)
    P.put(cap([(262, 238 * 1.2), (302, 238 * 1.2)], 2.6), "pile", 0.55, 1.0, lit=0.25, fall=3)
    # the hut at the pier's end: ices
    P.at(292, 152)
    P.put(box(-17, -42, 24, 0), "teal", 0.62, 1.2, name="hut")
    P.put(box(-17, -42, 24, 0), "teal", 0.30, clip="hut", mask=lambda X, Y: (X + 60) % 6 < 1)
    P.put(box(-12, -31, 20, -14), "ink", 0, clip="hut")
    P.put(box(-10, -29, 18, -16), "rock", 0.15, clip="hut")
    P.put(box(-13, -15, 22, -12), "wood", 0.9, 0.8)
    for k, (cx, rp, v) in enumerate(((-4, "pink", 0), (3, "hair", 1.0), (10, "weed", 1.0))):                              # three cones in the window
        P.put(poly([(cx - 2.6, -20), (cx + 2.6, -20), (cx, -14)]), "rock", 0.75)
        P.put(ell(cx, -21.6, 3.2), rp, v)
    P.put(cap([(11, -44), (11, -72)], 0.9), "wall", 0.8, 0.9)
    aw = poly([(-21, -31), (-16, -44), (24, -44), (26, -31)])
    P.put(aw, "wall", 1.0, 1.2, name="awn")
    P.put(aw, "vest", 0.62, clip="awn", mask=lambda X, Y: ((X + 70 + (Y + 44) * -0.30 * np.sign(3 - X)) % 11 < 5.5))
    P.put(aw, "vest", 0.2, clip="awn", mask=lambda X, Y: (Y > -33.5) & (np.floor((X + 70) / 5.5) % 2 == 0))
    P.at(0, 0)
    P.put(box(232, 151 * 1.2, 330, 160 * 1.2, 1), "wood", lambda X, Y: 0.70 + 0.35 * (S.hash2(np.floor(X / 11), 0 * X, 3) - 0.5) - 0.16 * ((lines(Y) - 151) / 9), 1.2, name="deck")
    P.put(box(232, 151 * 1.2, 330, 160 * 1.2), "wood", 0.0, clip="deck", mask=lambda X, Y: (X % 11 < 1) | (lines(Y) > 158.6))
    P.put(box(232, 151 * 1.2, 330, 152.2 * 1.2), "wood", 1.0, clip="deck")
    # the boy
    P.at(243, 152)
    P.put(taper((-3, -3), (-7, 14), 3.8, 2.6), "skin", 0.45, 1.1, lit=0.25, fall=3)
    P.put(taper((2, -3), (0, 16), 3.8, 2.6), "skin", 0.65, 1.1, lit=0.25, fall=3)
    P.put(blob((-9, 13), (-4, 13), (-4, 17), (-11, 17)) | blob((-2, 15), (3, 15), (3, 19), (-5, 19)), "vest", 0.35, 0.9)
    P.put(blob((-6, -7), (8, -8), (9, 0), (-5, 1)), "navy", 0.9, 1.1)
    P.put(blob((-4, -22), (6, -22), (9, -8), (-4, -6)), "fin", 0.8, 1.1, lit=0.3, name="tee")
    P.put(box(-8, -17, 12, -14.5), "wall", 1.0, clip="tee")
    P.put(ell(-0.5, -28, 6.6, 6.4), "skin", 0.72, 1.1, lit=0.25, fall=5)
    P.dot(-4.5, -28, "ink", 0)
    P.dot(-4.5, -26.8, "ink", 0)
    P.dot(-3, -24, "skin", 0)
    P.put(blob((-13, -31), (-6, -33), (-5, -39), (3, -40), (6, -33), (12, -30), (0, -29.4)), "hair", 0.8, 1.1, lit=0.3, fall=3)
    P.put(cap([(-6, -33), (5.6, -33)], 0.8), "vest", 0.5)
    P.put(cap([(1, -18), (-7, -13)], 2.2), "skin", 0.6, 1.0)
    P.put(cap([(-4, -11), (-24, -34)], 0.8), "wood", 0.85, 0.8)
    P.at(0, 0)
    P.put(cap([(219, 124 * 1.2), (219, 238 * 1.2)], 0.28), "wall", 1.0)                                               # his line
    P.put(ell(219, 222 * 1.2, 3.4, 4.2), "vest", 0.7, 1.0, lit=0.3, fall=3)
    P.put(ell(219, 224.4 * 1.2, 3.4, 2.0) & box(210, 223 * 1.2, 230, 230 * 1.2), "wall", 1.0)
    P.put(cap(curve([(219, 238 * 1.2), (219.4, 244 * 1.2), (216.4, 247 * 1.2), (213.4, 244 * 1.2)], 5, False), 0.9), "wall", 0.7, 0.8)


BEAK = (56, 158)


def pelican(P):
    """On his post. His bill is a flipper; it is drawn by bill()."""
    P.at(0, 0)
    P.put(taper((33, 196 * 1.2), (33, 316 * 1.2), 7.5, 8.5), "pile", lambda X, Y: 0.66 - 0.07 * (X - 33) + 0.14 * np.sin(X * 2.1 + S.noise(X * 2, Y / 7, 4, 3) * 5), 1.3, name="post")
    P.put(ell(33, 196 * 1.2, 8, 2.8), "pile", 0.95, 1.2)
    P.put(ell(33, 196 * 1.2, 4.6, 1.4), "pile", 0.6)
    P.put(box(20, 214 * 1.2, 46, 219 * 1.2), "ropey", lambda X, Y: 0.9 - 0.6 * ((X * 0.6 + Y) % 3.4 < 1.0), clip="post")
    P.at(34, 194)
    for x in (-6, 5):                                                                                               # orange feet, webbed: fins, more or less
        P.put(poly([(x - 1, -4), (x + 1.5, -4), (x + 8, 3), (x - 5, 3)]), "fin", 0.45, 1.1, lit=0.2)
    P.put(blob((-26, 2), (-18, -14), (-6, -10), (-10, -2)), "white", 0.6, 1.2)                                        # tail
    P.put(blob((-19, -10), (-17, -30), (-4, -40), (10, -38), (16, -24), (12, -7), (0, -2), (-12, -3)), "white", 0.97, 1.3, lit=0.14, fall=9, name="body")
    P.put(blob((0, 0), (14, -6), (18, -24), (12, -20), (4, -9)), "white", 0.6, clip="body")
    P.put(blob((-20, -9), (-19, -28), (-8, -36), (3, -30), (5, -18), (-6, -8), (-20, 0)), "white", 0.72, 1.1, lit=0.2, fall=6, name="wing")
    for k in range(4):
        P.put(strand([(-4 + 2.4 * k, -30 + 3.6 * k), (-9 + 1.4 * k, -18 + 2 * k), (-19, -8 + 2.2 * k)], 1.0, 0.8), "wall", 0.25 if k else 0.5, clip="wing")
    P.put(blob((-20, -8), (-12, -13), (-6, -8), (-19, 1)), "wall", 0.0, clip="wing")
    neck = strand([(6, -30), (15, -42), (10, -54), (15, -62)], 7.0, 5.6)
    P.put(neck, "white", 0.95, 1.2, lit=0.18, fall=6, name="neck")
    P.put(strand([(12, -30), (20, -43), (15, -54), (20, -60)], 2.6, 2.0), "white", 0.62, clip="neck")
    P.put(ell(17, -48, 10, 9.6), "white", 1.0, 1.2, lit=0.18, fall=7, name="head")
    P.put(blob((9, -55), (2, -62), (7, -61), (6, -66), (13, -57)), "hair", 0.75, 1.0)
    P.put(ell(21, -47.4, 4.6, 3.6), "beak", 1.0, clip="head")
    P.put(ell(19.6, -49.4, 3.2), "eyew", 1.0, 0.7)
    P.put(ell(20.6, -48.8, 1.6), "ink", 0)
    P.put(box(15, -54, 25, -50.4), "white", 0.66, clip="head", mask=lambda X, Y: np.hypot(X - 19.6, Y + 49.4) < 4.2)
    P.put(cap([(16, -50.2), (23.6, -50.2)], 0.6), "ink", 0)
    P.at(0, 0)


def bill(X, Y, c, tip):
    """The pelican's bill as a flipper: a long horn-coloured blade with a hooked nail, and a soft pouch under it."""
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    n = math.hypot(vx, vy)
    ux, uy = vx / n, vy / n
    s, q = (X - c[0]) * ux + (Y - c[1]) * uy, -(X - c[0]) * uy + (Y - c[1]) * ux
    f = np.clip(s / n, 0, 1)
    top = np.maximum(np.abs(q + 1.0) - (4.6 - 1.9 * f), np.maximum(-s - 4, s - n - 2))
    top = np.maximum(top, 0.7 * (s - n) + np.abs(q + 0.4) - 1.6)
    bag = 11.5 * np.clip(np.sin(np.pi * np.clip(f * 0.92 + 0.08, 0, 1)), 0, 1) ** 0.8
    pouch = np.where((s > -3) & (s < n - 1), np.maximum(q - 1 - bag, -q), 9.0)
    d = np.minimum(top, pouch)
    fin, sk = E.R["fin"], E.R["skin"]
    rgb = np.where((q < 1.4)[..., None], np.where((q < -1.6)[..., None], fin[3], fin[2]), np.where((q > 7.5 * np.sin(np.pi * f))[..., None], sk[2], sk[3]))
    rgb = np.where(((np.abs(q - 1.4) < 0.7) & (s > -2))[..., None], fin[0], rgb)
    rgb = np.where(((s > n - 3) & (q < 1.6))[..., None], E.R["vest"][2], rgb)
    rgb = np.where(((q > 2.4) & (np.abs((s + q * 0.6) % 8 - 4) < 0.6))[..., None], sk[1], rgb)
    return d, rgb


def gull(A, wing, x=0, line=0):
    """A gull seen from below and before, gliding: wing -1 (down) .. 1 (up)."""
    A.at(x, line)
    for s in (-1, 1):
        t = -8 * wing
        A.put(blob((3 * s, -3), (12 * s, -6 + t * 0.7), (20 * s, -4 + t), (31 * s, 2 + t * 1.5), (33 * s, 4 + t * 1.5), (20 * s, 4 + t * 0.9), (9 * s, 4 + t * 0.2), (3 * s, 4)), "white", 1.0 if s < 0 else 0.70, 1.2, lit=0.12, name="w")
        A.put(blob((24 * s, -4 + t * 1.2), (36 * s, 0 + t * 1.6), (35 * s, 8 + t * 1.5), (26 * s, 4 + t * 1.2)), "wall", 0.0, clip="w")
        A.put(blob((8 * s, 1 + t * 0.2), (22 * s, 1 + t), (25 * s, 6 + t), (8 * s, 6)), "wall", 0.5, clip="w")
    A.put(blob((-5, 6), (0, 3), (5, 6), (4, 13), (-4, 13)), "white", 0.65, 1.1)
    A.put(ell(0, 2, 6, 8.6), "white", 1.0, 1.2, lit=0.2, fall=5)
    A.put(ell(0, -6, 5.0, 4.6), "white", 1.0, 1.2, lit=0.15)
    A.put(poly([(-2.4, -5), (2.4, -5), (0, 0.6)]), "fin", 0.45, 0.8)
    A.dot(-3, -6.6, "ink", 0)
    A.dot(2.6, -6.6, "ink", 0)


def perched(A, x, line, k=0):
    """A gull who has found somewhere to stand."""
    A.at(x, line)
    for q in (-2, 3):
        A.put(cap([(q, -6), (q, 0)], 0.7), "fin", 0.45, 0.6)
        A.put(cap([(q - 3, 0), (q + 1, 0)], 0.8), "fin", 0.45, 0.6)
    A.put(blob((-9, -17), (-3, -21), (8, -17), (19, -9), (10, -6), (-2, -5), (-9, -10)), "white", 1.0, 1.2, lit=0.15, fall=5)
    A.put(blob((-2, -17), (8, -17), (20, -9), (23, -7), (8, -8), (-1, -11)), "wall", 0.5, 0.8)
    A.put(blob((12, -13), (24, -8), (25, -6), (13, -8)), "wall", 0.0)
    hx = -9 - 2 * k
    A.put(blob((hx - 5, -26), (hx, -31), (hx + 5, -27), (hx + 6, -20), (hx + 2, -14), (hx - 2, -17), (hx - 4, -22)), "white", 1.0, 1.2, lit=0.15, fall=5)
    A.put(blob((hx - 5, -26), (hx - 12, -23.5), (hx - 11, -21.6), (hx - 4, -22)), "fin", 0.55, 0.8)
    A.put(ell(hx - 1.4, -26, 1.0, 1.2), "ink", 0)


def buoy(A, x, line, rot):
    A.at(x, line, rot=rot)
    for a, b in (((-8, -14), (-4, -40)), ((8, -14), (4, -40)), ((-6, -26), (6, -26))):
        A.put(cap([a, b], 1.1), "wall", 0.45, 1.0)
    A.put(blob((-5, -20), (-4, -30), (0, -33), (4, -30), (5, -20)), "hair", 0.6, 1.1, lit=0.45, fall=4)
    A.put(ell(0, -18.5, 1.8), "wall", 0.1, 0.8)
    A.put(box(-5, -44, 5, -39, 1.5), "wall", 0.5, 1.1, lit=0.3)
    A.put(ell(0, -46, 3.4, 3.6), "vest", 0.8, 1.1, lit=0.3)
    A.put(blob((-13, -14), (13, -14), (15, -4), (13, 8), (0, 12), (-13, 8), (-15, -4)), "vest", 0.62, 1.3, lit=0.34, fall=8, name="can")
    A.put(box(-20, -6, 20, 0), "wall", 1.0, clip="can")
    A.put(blob((4, -16), (18, -16), (18, 14), (2, 14), (9, -2)), "vest", 0.30, clip="can")
    A.put(box(7, -6, 20, 0), "wall", 0.5, clip="can")
    A.put(cap([(-9, -11), (-10, -8)], 0.9), "vest", 1.0, clip="can")


# ==================================================================================== under the water ==
def wallx(y, side):
    if side < 0:
        a = np.interp(y, [296, 306, 330, 352, 380, 424, 470, 520, 552, 580, 606, 625, 641], [30, 43, 46, 36, 20, 11, 10, 14, 24, 46, 76, 100, 118])
        return a + 5 * (S.noise(y * 1.2, y * 0, 13, 3) - 0.5) + 3 * (S.noise(y * 1.2, y * 0, 5, 7) - 0.5)
    a = np.interp(y, [306, 330, 352, 380, 424, 470, 500, 530, 556, 580, 606, 625, 641], [281, 283, 294, 306, 311, 311, 306, 300, 292, 276, 250, 232, 218])
    return a - 5 * (S.noise(y * 1.2, y * 0, 13, 13) - 0.5) - 3 * (S.noise(y * 1.2, y * 0, 5, 17) - 0.5)


def reef_walls(P):
    ys = np.arange(298, 642, 2.0)
    for side in (-1, 1):
        xs = wallx(ys, side)
        ed = -6 if side < 0 else 326
        ok = ys >= (298 if side < 0 else 304)
        sh = poly([(ed, ys[ok][0] * 1.2)] + [(float(a), b * 1.2) for a, b in zip(xs[ok], ys[ok])] + [(ed, 641 * 1.2)])

        def tone(X, Y, hi=0.0):
            v, e, s = facets(X + 6 * np.sin(Y / 19), Y, 17, 21, 1.0, 0.8)
            v2, e2, s2 = facets(X, Y, 6, 5)
            return 0.52 + 0.24 * (v - 0.5) - 0.26 * s - 0.10 * s2 - 0.35 * (e < 0.10) + hi
        mix = lambda X, Y: S.hash2(np.floor(X), np.floor(Y / 1.2), 6)                                               # noqa: E731
        P.put(sh, "wetrock", tone, 1.4, lit=0.30, fall=5, dith=0.5)
        P.put(sh, "reef", tone, 0, lit=0.30, fall=5, dith=0.5, mask=lambda X, Y: lines(Y) > 316 + 40 * mix(X, Y))
        P.put(sh, "reeflow", lambda X, Y: tone(X, Y, 0.10 - 0.36 * np.clip((lines(Y) - 540) / 100, 0, 1)), 0, lit=0.28, fall=5, dith=0.5, mask=lambda X, Y: lines(Y) >= 424)


def sandbank(P):
    """The shore side of the neck: a bar of sand the piles stand in, a bucket, and a crab who is waiting."""
    P.at(0, 0)
    sh = blob(*[(a, b * 1.2) for a, b in ((332, 296), (312, 299), (294, 303), (280, 311), (270, 322), (268, 332), (276, 341), (292, 349), (306, 360), (332, 372))])

    def tone(X, Y):
        l_ = lines(Y)
        rip = 0.10 * np.sin((l_ * 1.6 + X * 0.35 + 5 * S.noise(X, Y, 17, 3)) * 0.9)
        return 0.80 + rip + 0.24 * (S.fnoise(X, Y, 9, 4) - 0.5) - 0.5 * np.clip((l_ - 316) / 34, 0, 1)
    P.put(sh, "sand", tone, 1.4, lit=0.22, fall=6, dith=0.6, name="bank")
    P.put(sh, "wetsand", lambda X, Y: 1.0 - 0.75 * np.clip((lines(Y) - W) / 52, 0, 1) ** 0.8 + 0.12 * (S.fnoise(X, Y, 7, 4) - 0.5) + 0.05 * np.sin((lines(Y) * 1.6 + X * 0.35) * 0.9), clip="bank", dith=0.9, lit=0.12, fall=5,
          mask=lambda X, Y: lines(Y) > W + 2)
    P.at(312, 302)
    P.put(poly([(-6, -13), (6, -13), (4.4, 0), (-4.4, 0)]), "fin", 0.75, 1.1, lit=0.25)
    P.put(ell(0, -13, 6, 1.6), "fin", 0.2, 0.8)
    P.at(0, 0)


def crab(A, x, line, snap):
    """He bursts beach balls."""
    A.at(x, line)
    for s in (-1, 1):
        for k in range(3):
            A.put(strand([(6 * s, 1), ((12 + 2 * k) * s, -3 + 2 * k), ((14 + 2 * k) * s, 4 + 1.2 * k)], 1.1, 0.7, 3), "vest", 0.4, 0.7)
        A.put(strand([(7 * s, -3), (14 * s, -7), (13 * s, -13)], 1.6, 1.8, 3), "vest", 0.55, 0.9)
        o = 0.5 + 0.9 * snap
        A.put(blob((11 * s, -12), (9 * s - o * s, -19), (12 * s, -23), (12.6 * s, -17)) | blob((13 * s, -12), (18 * s + o * s, -18), (16 * s, -23), (13.6 * s, -17)), "vest", 0.72, 1.0, lit=0.25, fall=3)
    A.put(blob((-9, -1), (-6, -6), (0, -7.4), (6, -6), (9, -1), (5, 4), (-5, 4)), "vest", 0.66, 1.2, lit=0.35, fall=5)
    for s in (-1, 1):
        A.put(cap([(2.6 * s, -6), (3 * s, -10)], 0.6), "vest", 0.4, 0.6)
        A.put(ell(3 * s, -11, 2.0), "eyew", 1.0, 0.7)
        A.dot(3 * s - 0.6, -11, "ink", 0)
    A.put(cap([(-3, 0.6), (0, -0.4), (3, 0.6)], 0.5), "vest", 0.0)


def urchin(P, x, line, r, seed=0):
    P.at(x, line)
    s = None
    for k in range(17):
        a = TAU * k / 17 + float(S.hash2(k, seed)) * 0.2
        q = taper((0, 0), (r * 1.9 * cos(a), r * 1.9 * sin(a)), 1.3, 0.35)
        s = q if s is None else s | q
    P.put(s, "urch", 0.45, 0.8)
    P.put(ell(0, 0, r), "urch", 0.55, 0.6, lit=0.5, fall=r)
    P.put(ell(-r * 0.3, -r * 0.4, 1.0), "pink", 0)
    P.at(0, 0)


def coral_fan(P, x, line, h, rp="coral", v=0.6, seed=1, lean=0, out=0.9, depth=4):
    """Branching coral."""
    P.at(x, line)
    segs = []

    def grow(px, py, a, ln, r, k):
        qx, qy = px + ln * sin(a), py - ln * cos(a)
        segs.append(taper((px, py), (qx, qy), r, max(0.9, r * 0.8)))
        if k:
            n = 2 + (S.hash2(px * 3.1, py * 1.7, seed) > 0.6)
            for i in range(int(n)):
                j = (i - (n - 1) / 2) * 0.80 + (float(S.hash2(qx, i + qy, seed)) - 0.5) * 0.4
                grow(qx, qy, a + j, ln * 0.80, max(0.9, r * 0.74), k - 1)
    grow(0, 0, lean, h * 0.30, h * 0.05 + 0.9, depth - 1)
    s = segs[0]
    for q in segs[1:]:
        s = s | q
    P.put(s, rp, lambda X, Y: v + 0.35 * np.clip(-Y / h, 0, 1) - 0.1, out, lit=0.25, fall=3)
    P.at(0, 0)


def brain(P, x, line, r, rp, v=0.55, seed=0):
    """A dome of brain coral."""
    P.at(x, line)

    def tone(X, Y):
        d1, d2 = S.cells(X + 40, Y * 1.2 + 90, 5.0, seed)
        return v + 0.16 * np.cos(d1 * 9) - 0.25 * (Y + r * 0.5) / r
    P.put(ell(0, 0, r, r * 0.8) & box(-r, -r, r, r * 0.35), rp, tone, 1.1, lit=0.35, fall=r * 0.7)
    P.at(0, 0)


def shelves(P):
    """Sand lies on what steps the walls have: pale, and the light finds it."""
    P.at(0, 0)
    for pts in (((-4, 560), (20, 566), (48, 577), (82, 585), (112, 596), (128, 603), (118, 609), (92, 604), (60, 599), (30, 592), (-4, 588)),
                ((324, 566), (300, 572), (274, 579), (246, 586), (222, 594), (208, 601), (220, 606), (248, 602), (276, 596), (324, 592))):
        sh = blob(*[(a, b * 1.2) for a, b in pts])
        P.put(sh, "bluesand", lambda X, Y: 0.60 + 0.4 * (S.fnoise(X, Y, 11, 4) - 0.5) + 0.08 * np.sin(X / 2.6 + Y / 3) - 0.5 * np.clip((np.abs(X - 160) < 60) * (1 - np.abs(X - 160) / 60) * 1.2, 0, 1),
              1.3, lit=0.25, fall=6, dith=0.7)


def sponge(P, x, line, rp, n=4, h=26, seed=1):
    """Tube sponges."""
    for k in range(n):
        a = (k - (n - 1) / 2)
        q = h * (0.65 + 0.45 * float(S.hash2(k, seed)))
        P.at(x, line)
        P.put(taper((a * 4, 2), (a * 7.4, -q), 3.2, 4.4), rp, 0.55, 1.1, lit=0.35, fall=4)
        P.put(ell(a * 7.4, -q - 1.6, 3.4, 1.8), rp, 0.0)
    P.at(0, 0)


def telly(P):
    """Display 2's cabinet: a set off a boat, hung from fishing floats."""
    P.at(0, 0)
    for a, b in (((88, 432), (76, 409)), ((250, 432), (262, 407))):
        P.put(cap([(a[0], a[1] * 1.2), (b[0], b[1] * 1.2)], 0.7), "ropey", 0.7, 0.8)
    for x, l, r in ((76, 402, 9), (262, 400, 9.6)):
        P.at(x, l)
        P.put(ell(0, 0, r), "glassy", 0.45, 1.2, lit=0.4, fall=8, name="fl")
        P.put(cap([(-r, -3), (r, 4)], 0.5) | cap([(-r, 5), (r, -5)], 0.5) | cap([(-3, -r), (3, r)], 0.5), "ropey", 0.6, clip="fl")
        P.put(ell(-3, -3.6, 2.2, 1.6), "wall", 1.0, clip="fl")
    P.at(0, 0)
    P.put(cap([(150, 428 * 1.2), (132, 408 * 1.2)], 0.7) | cap([(158, 428 * 1.2), (184, 410 * 1.2)], 0.7), "wall", 0.6, 0.8)                                        # its aerial
    for x, l in ((132, 408), (184, 410)):
        P.put(ell(x, l * 1.2, 1.8), "wall", 0.8, 0.8)
    P.put(blob((140, 430 * 1.2), (146, 425 * 1.2), (162, 425 * 1.2), (168, 430 * 1.2)), "wall", 0.2, 1.0, lit=0.3)
    P.put(box(84, 426 * 1.2, 254, 486 * 1.2, 7), "tele", lambda X, Y: 0.62 + 0.18 * np.sin((Y + 3 * np.sin(X / 23) + 4 * S.noise(X / 6, Y, 5, 9)) / 1.9), 1.5, lit=0.35, fall=4, name="set")
    P.put(box(90, 429.4 * 1.2, 230, 482.6 * 1.2, 6), "ink", 0, clip="set")
    P.put(box(91.4, 430.4 * 1.2, 228.6, 481.6 * 1.2, 5) - box(94.6, 431.4 * 1.2, 225.4, 480.6 * 1.2, 2), "wall", 0.45, clip="set", lit=0.35, fall=1.5)
    for l in (441, 456):
        P.at(242, l)
        P.put(ell(0, 0, 6.4), "wall", 0.4, 1.1, lit=0.5, fall=4)
        P.put(cap([(0, 0), (2.4, -4)] if l < 450 else [(0, 0), (-3.4, -3)], 0.9), "ink", 0)
    P.at(0, 0)
    P.put(box(234, 466 * 1.2, 251, 480 * 1.2), "ink", 0, clip="set", mask=lambda X, Y: (np.floor(Y) % 3 == 0))
    for x0, n, sd in ((86, 9, 2), (200, 6, 5), (246, 5, 8)):                                                        # weed on its lid
        for k in range(n):
            x = x0 + k * 2.6
            h = 6 + 9 * float(S.hash2(k, x0, sd))
            P.put(strand([(x, 427 * 1.2), (x + 2, 427 * 1.2 - h * 0.5), (x - 1.5, 427 * 1.2 - h)], 1.2, 0.5), "weed", 0.35 + 0.5 * float(S.hash2(x, k, 3)), 0.6)
    # legs, splayed; and the surf log hangs beneath
    for a, b in (((104, 487), (98, 499)), ((234, 487), (241, 499))):
        P.put(taper((a[0], a[1] * 1.2), (b[0], b[1] * 1.2), 2.6, 1.5), "tele", 0.5, 1.1, lit=0.3)


LOGX = [124, 146, 168, 190, 212]


def surflog(P):
    P.at(0, 0)
    for x in (120, 216):
        P.put(cap([(x, 487 * 1.2), (x, 498 * 1.2)], 0.6), "ropey", 0.6, 0.7)
    P.put(blob(*[(a, b * 1.2) for a, b in ((108, 500), (124, 496), (170, 497), (214, 495), (229, 500), (228, 516), (212, 520), (166, 518), (122, 521), (107, 515))]), "tele",
          lambda X, Y: 0.45 + 0.25 * np.sin((Y + 5 * S.noise(X / 7, Y, 5, 2)) / 1.4), 1.3, lit=0.3, fall=3)
    for x in LOGX:                                                                                                  # five burnt rounds: a gull, a pearl, a ride, the eel, the bell
        P.put(ell(x + 0.5, 508.2 * 1.2, 9.4), "rock", 0.12, 0.9)
        P.put(ell(x + 0.5, 508.2 * 1.2, 9.4) - ell(x + 1.2, 509 * 1.2, 9.2), "ink", 0)


GLYPH = {"gull": ("0000000000", "1100000011", "0111001110", "0001111000", "0000110000", "0000000000"),
         "pearl": ("0011110000", "0110111000", "0101111000", "0111111000", "0011110000"),
         "ride": ("0001111000", "0011001100", "0110000100", "1100011000", "1110000000", "1111111111"),
         "eel": ("0111000000", "1101100011", "0011100110", "0000111100", "0000011000"),
         "bell": ("0001100000", "0011110000", "0011110000", "0111111000", "1111111100", "0001100000")}


def log_lamps(t, P):
    i = t.lamprun("log", 5, [(255, 255, 255), (255, 190, 220), (130, 236, 255), (150, 255, 130), (255, 214, 60)], off=[(112, 84, 76)] * 5, ms=700,
                  pattern=[[1, 0, 1, 0, 0], [1, 0, 1, 0, 0], [1, 0, 1, 0, 0], [1, 0, 0, 0, 0], [1, 0, 1, 0, 0], [1, 0, 1, 0, 1], [1, 0, 0, 0, 1]])
    for k, nm in enumerate(GLYPH):
        g = np.array([[c == "1" for c in r] for r in GLYPH[nm]])
        y, x = 508 - g.shape[0] // 2, LOGX[k] - 5
        t.lab[y:y + g.shape[0], x:x + 10][g] = i + k


def clam(A, gape):
    """The giant clam: gape 0 shut .. 1 open, a pearl in the violet."""
    A.at(74, 566)
    wd, n = 40, 5

    def zig(x):
        return 5.2 * np.cos(np.clip(x / wd, -1, 1) * math.pi * n) * np.clip(1.15 - np.abs(x / wd), 0, 1)

    def shell(k):
        """k -1 the upper valve, 1 the lower: its rim is the zigzag, its back a scalloped bow."""
        def f(X, Y):
            u = np.clip(X / wd, -1, 1)
            back = 21 * np.clip(1 - u * u, 0, 1) ** 0.5 * (1 + 0.10 * np.cos(u * math.pi * n)) + 1
            d1 = (Y * k - back) * 0.8
            d2 = (zig(X) - Y) * k * 0.72
            return np.maximum(np.maximum(d1, d2), np.abs(X) - wd)
        return Sh((-wd - 2, -30, wd + 2, 30), f)

    def ribs(k, v):
        def f(X, Y):
            u = X / wd / np.clip(1.12 - 0.014 * np.abs(Y), 0.6, 1.2)
            return v + 0.30 * np.cos(u * math.pi * n) * k * -1 - 0.010 * Y + 0.10 * np.sin(np.hypot(X, Y * 1.6) / 1.7) - 0.18 * (u > 0.45)
        return f
    if not gape:
        A.put(shell(1), "shell", ribs(1, 0.42), 1.4, lit=0.22, fall=5, dith=0.4)
        A.put(shell(-1), "shell", ribs(-1, 0.60), 1.4, lit=0.30, fall=6, dith=0.4)
        return
    # open: the upper valve stands up behind, and shows its lining
    h, m = 41 * gape + 3, 7

    def fan(X, Y):
        a = np.arctan2(-(Y - 6) * 40 / h, X)
        r = np.hypot(X, (Y - 6) * 40 / h)
        return np.maximum((r - 38 - 3.4 * np.cos(a * 2 * m - math.pi)) * min(1, h / 40), Y - 8)

    def lining(X, Y):
        a = np.arctan2(-(Y - 6) * 40 / h, X)
        r = np.hypot(X, (Y - 6) * 40 / h)
        return 0.16 + 0.60 * np.clip(r / 38, 0, 1) - 0.20 * np.cos(a * 2 * m) + 0.10 * (X < 0) - 0.35 * np.clip((r - 33) / 3, 0, 1) * 0
    f = Sh((-46, -h - 8, 46, 10), fan)
    A.put(f, "shell", 0.75, 1.4, name="fan", lit=0.35, fall=3)
    A.put(Sh(f.box, lambda X, Y: fan(X, Y) + 3.0), "nacre", lining, clip="fan", dith=0.5)
    A.put(cap([(-34, 1), (34, 1)], 7.5), "viol", 0.0, clip=None, mask=lambda X, Y: Y < 6)
    z = [(x, float(zig(x)) * 0.7 - 2.5) for x in np.linspace(-35, 35, 36)]
    A.put(cap(z, 5.2), "viol", 0.5, 1.0, lit=0.4, fall=4)
    A.put(cap([(a, b - 3) for a, b in z], 1.0), "viol", 1.0)
    if gape > 0.6:
        A.put(ell(0, -13.5, 9.2), "pearl", 0.75, 1.2, lit=0.9, fall=9)
        A.put(ell(-3.2, -17, 2.4), "wall", 1.0)
        A.put(ell(3, -9.6, 3.4, 2.4), "coral", 1.0)
    A.put(shell(1), "shell", ribs(1, 0.42), 1.4, lit=0.22, fall=5, dith=0.4)


def moray(A, k):
    """Three holes in the right-hand wall; k: how far he is out of the middle one, 0..3."""
    for x, l, r in ((286, 506, 11), (294, 541, 13), (268, 574, 10)):
        A.at(x, l)
        A.put(ell(0, 0, r, r * 0.95), "abyss", 0.0, 1.0, line="viol")
        A.put(ell(0, 0, r, r * 0.95) - ell(1.4, 2, r, r * 0.95), "reeflow", 0.55)
    if k:
        A.at(294, 541)
        L = [0, 9, 20, 27][k]
        neck = strand([(4, 1), (-L * 0.45, 3), (-L * 0.8, -2), (-L, -4)], 8.4, 7.0)
        A.put(neck, "eel", 0.55, 1.3, lit=0.32, fall=8, name="eel")
        for q in range(9):
            A.put(ell(-L * 0.9 + q * 5.0, -2 + 4.4 * sin(q * 2.2), 1.4), "eel", 0.12, clip="eel")
        A.o = (294 - L, 541 * 1.2 - 4, 1.0, 0.0, 1)
        op = k == 3
        A.put(blob((8, 8), (-4, 9 + 3 * op), (-16, 6 + 5 * op), (-15, 3 + 3 * op), (0, 1)), "eel", 0.4, 1.2, lit=0.2)
        if op:
            A.put(poly([(-15, 0), (4, 0), (0, 5), (-14, 7)]), "vest", 0.2)
        A.put(blob((9, -8), (0, -10), (-9, -8), (-19, -3), (-19, 1), (-8, 3), (8, 4)), "eel", 0.62, 1.2, lit=0.3, fall=6)
        for q in range(4):
            A.put(poly([(-17 + 4 * q, 0.5), (-14.6 + 4 * q, 0.5), (-15.6 + 4 * q, 3.6)]), "wall", 1.0)
        A.put(ell(-7, -5, 3.4), "fin", 1.0, 0.9)
        A.put(ell(-8, -4.8, 1.3, 1.7), "ink", 0)
        A.put(box(-11, -9.4, -3, -6.2), "eel", 0.4, clip=None, mask=lambda X, Y: np.hypot(X + 7, Y + 5) < 3.9)
        A.dot(-17.4, -2.6, "ink", 0)


def anemone(A, x, line, r, rp, ph, seed=0):
    """Tentacles that sway; ph 0..1."""
    A.at(x, line)
    A.put(blob((-r * 0.7, 0), (r * 0.7, 0), (r * 0.9, r * 0.8), (-r * 0.9, r * 0.8)), rp, 0.2, 1.1, lit=0.2)
    for row, m in ((0, 7), (1, 8)):
        for i in range(m):
            a = (i + 0.5 * row) / (m - 1) * 2 - 1 if m > 1 else 0
            a = max(-1.05, min(1.05, a))
            sway = 2.6 * sin(TAU * (ph + 0.13 * i))
            h = r * (1.25 - 0.5 * a * a) * (1 - 0.32 * row)
            bx, tx = a * r * 0.62, a * r * 1.25 + sway
            A.put(strand([(bx, 1 + 2 * row), ((bx + tx) / 2 + a * 2, -h * 0.55), (tx, -h)], 2.0, 1.5, 4), rp, 0.42 + 0.22 * row, 0.8, lit=0.25, fall=3)
            A.put(ell(tx, -h, 1.9), rp, 1.0)


def kelp(A, ph, xs, foot, tops):
    for j, (x, h) in enumerate(zip(xs, tops)):
        A.at(x, foot)
        n = int(h / 12)
        pt = [(5.5 * sin(TAU * (ph - k * 0.16 + j * 0.3)) * (k / n) ** 0.7 + k * 0.4, -12 * k) for k in range(n + 1)]
        A.put(strand(pt, 1.7, 0.9, 3), "weed", 0.33, 0.8)
        for k in range(1, n + 1):
            s = 1 if (k + j) % 2 else -1
            px, py = pt[k]
            dr = 2.4 * sin(TAU * (ph - k * 0.16 - 0.1 + j * 0.3))
            A.put(blob((px, py), (px + s * 6, py - 5), (px + s * 13 + dr, py - 5 + s * dr * 0.4), (px + s * 7, py + 0.5)), "weed", 0.5 + 0.12 * ((k * 7 + j) % 3), 0.8, lit=0.3, fall=3)
            A.put(ell(px + s * 1.6, py, 1.7), "weed", 1.0)


def whale_lids(A, k):
    """The eye in the dark. k 0 shut .. 4 wide open, looking up."""
    A.at(170, 610)
    op = [0, 0.30, 0.5, 0.82, 1.0][k]
    hw, hh = 34, 15
    if op:
        up, dn = -hh * op, hh * 0.72 * op
        sh = blob((-hw, 1), (-hw * 0.6, up * 0.8), (0, up * 1.12), (hw * 0.6, up * 0.8), (hw, 1), (hw * 0.55, dn), (0, dn * 1.2), (-hw * 0.55, dn))
        A.put(sh, "ink", 0, 1.4, line="abyss", name="eye")
        A.put(sh, "gold", 0.35, clip="eye")
        g = -3.0 * op
        A.put(ell(0, g, 17), "eyeb", 0.35, clip="eye")
        A.put(ell(0, g, 17), "eyeb", lambda X, Y: 0.62 + 0.38 * np.cos(np.arctan2(Y - g, X) * 14) * (np.hypot(X, Y - g) > 8), clip="eye")
        A.put(ell(0, g, 7.8), "ink", 0, clip="eye")
        A.put(ell(-5, g - 5.4, 3.0, 2.4), "wall", 1.0, clip="eye")
        A.put(ell(4.4, g + 4.6, 1.5), "wall", 0.5, clip="eye")
        A.put(strand([(-hw, 1), (-hw * 0.6, up * 0.8), (0, up * 1.12), (hw * 0.6, up * 0.8), (hw, 1)], 1.6, 1.6), "abyss", 1.0)
    else:
        A.put(strand([(-hw, -1), (-hw * 0.5, 4), (0, 5.6), (hw * 0.5, 4), (hw, -1)], 1.5, 1.5), "ink", 0)
        A.put(strand([(-hw, -3.5), (-hw * 0.5, 1.6), (0, 3.2), (hw * 0.5, 1.6), (hw, -3.5)], 0.9, 0.9), "abyss", 1.0)


def deep_whale(P):
    """He lies across the whole foot of the table; one takes him for the dark."""
    P.at(170, 610)
    sh = blob((-190, 40), (-120, 2), (-60, -26), (0, -34), (70, -28), (130, 0), (190, 40), (0, 70))

    def tone(X, Y):
        wr = 0.10 * np.cos((np.hypot(X / 1.7, Y - 2) - 20) / 1.9) * (np.hypot(X / 1.7, Y) > 21) * (np.hypot(X / 1.7, Y) < 42)
        return 0.56 + 1.5 * wr + 0.3 * (S.fnoise(X + 200, Y, 14, 6) - 0.5) - 0.006 * np.abs(X)
    P.put(sh, "whalelow", tone, 0, lit=0.3, fall=9, dith=0.7, mask=lambda X, Y: ~P_solid(P, X + 170, Y + 610 * 1.2))
    for x, y, r in ((-44, -14, 3.4), (-52, -9, 2.6), (-38, -21, 2.4), (52, -13, 3.2), (60, -6, 2.4), (45, -20, 2.2), (-61, -2, 2.2)):
        P.put(ell(x, y, r), "reeflow", 0.62, 0.8, line="abyss")
        P.put(ell(x, y, r * 0.45), "abyss", 0)
    P.at(0, 0)


def P_solid(P, X, Y):
    j = np.clip((Y / 1.2).astype(int), 0, 639)
    i = np.clip(X.astype(int), 0, 319)
    return P.touch[j, i]


# ============================================================================ what comes and goes ==
def fin(X, Y, c, tip):
    """One of her fins, as a flipper: an ankle, a heel in a strap, a ribbed foot, a long blade that spreads to a cleft tip."""
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    n = math.hypot(vx, vy)
    ux, uy = vx / n, vy / n
    s, q = (X - c[0]) * ux + (Y - c[1]) * uy, (-(X - c[0]) * uy + (Y - c[1]) * ux) * (1 if ux > 0 else -1)
    f = np.clip(s / n, 0, 1)
    half = 6.2 + 1.2 * np.sin(np.clip(s / 14, 0, 1) * np.pi) + 6.4 * E.smooth(0.30, 1.0, f)
    end = n + 2.0 - 3.2 * np.clip(1 - np.abs(q) / 5.0, 0, 1) - 0.012 * q * q
    d = np.maximum(np.abs(q) - half, np.maximum(-s, s - end))
    d = np.minimum(d, np.hypot(s, q) - 6.6)
    a = E.R["fin"]
    edge = np.abs(q) - half
    t = np.full(X.shape, 2)
    t = np.where(q < -half * 0.30, 3, t)                                                                          # lit above, darker below
    t = np.where(q > half * 0.45, 1, t)
    bl = s > n * 0.40
    for m in (-0.50, 0.0, 0.50):
        t = np.where(bl & (np.abs(q - half * m) < 0.55) & (s < end - 3), 0, t)
    t = np.where(bl & (edge > -1.5), np.where(q < 0, 3, 0), t)
    t = np.where((s > 5) & (s < n * 0.40) & (np.abs((s - 5) % 4 - 2) < 0.55) & (np.abs(q) < half - 1.5), 1, t)         # the foot's ribs
    rgb = a[t]
    h = np.hypot(s, q)
    k = E.R["skin"]
    rgb = np.where((h < 4.8)[..., None], np.where((q < -0.5)[..., None], k[3], k[2]), rgb)
    rgb = np.where(((h >= 4.8) & (h < 5.8) & (s < 4))[..., None], a[0], rgb)
    return d, rgb


def juno_stand(A, x, line):
    """For once she stands up. Origin: under her feet."""
    o = A.at(x, line).o
    for s in (1, -1):                                                                                            # the fins, splayed
        A.put(poly([(5 * s, -9), (13 * s, -9), (38 * s, -2), (41 * s, 6), (26 * s, 9), (3 * s, 0)]), "fin", 0.70 if s < 0 else 0.5, 1.3, lit=0.25, fall=4, name="f")
        for a, b in (((13 * s, -6), (37 * s, 0.5)), ((10 * s, -4), (31 * s, 5))):
            A.put(cap([a, b], 0.6), "fin", 0.0, clip="f")
        A.put(taper((9 * s, -52), (9 * s, -9), 9.0, 5.6), "skin", 0.68 if s < 0 else 0.5, 1.2, lit=0.3, fall=8)
        A.put(ell(9 * s, -29, 4.6, 4), "skin", 0.95 if s < 0 else 0.7)
        A.put(ell(8.6 * s, -6, 6.4, 4.4), "fin", 0.6, 1.1, lit=0.3)
        A.put(ell(8.6 * s, -9, 4.6, 2.2), "skin", 0.5)
    A.put(blob((-20, -64), (20, -64), (22, -44), (20, -36), (3, -37), (0, -44), (-3, -37), (-20, -36), (-22, -44)), "navy", 0.6, 1.2, lit=0.3, fall=6, name="short")
    A.put(box(-24, -40.5, 24, -38.6), "wall", 0.75, clip="short")
    for s in (-1, 1):                                                                                            # arms out, for the balance of it
        b = (45, -112) if s > 0 else (-47, -96)
        h = (72, -124) if s > 0 else (-73, -84)
        A.put(taper(b, h, 5.4, 4.2), "skin", 0.72 if s < 0 else 0.55, 1.2, lit=0.25)
        n = math.degrees(math.atan2(h[1] - b[1], h[0] - b[0]))
        hand(A, h[0] + 3 * cos(math.radians(n)), h[1] + 3 * sin(math.radians(n)), n, -s, 0.78)
        A.put(taper((23 * s, -110), b, 10, 11.5), "vest", 0.64 if s < 0 else 0.45, 1.2, lit=0.28, fall=8)
    A.put(taper((0, -132), (0, -116), 8.5, 9), "skin", 0.36, 1.2)
    vest_cloth(A, blob((-12, -123), (12, -123), (25, -116), (27, -96), (30, -72), (29, -54), (16, -51), (0, -54), (-14, -50), (-30, -55), (-31, -74), (-27, -98), (-25, -116)))
    A.put(blob((10, -126), (30, -118), (36, -66), (20, -48), (8, -52), (17, -76), (12, -98)), "vest", 0.32, clip="vest")
    for p in ([(-26, -64), (-14, -68), (-4, -64)], [(22, -62), (12, -68), (4, -78)]):
        A.put(strand(p, 1.2, 0.3), "vest", 0.34 if p[0][0] < 0 else 0.0, clip="vest")
    A.put(strand([(-12, -122), (-6, -117), (0, -115.6), (6, -117), (12, -122)], 1.9, 1.9), "wall", 0.75, 0.8)
    A.put(ell(0, -96, 7.5) - box(-10, -95, 10, -86), "hair", 1.0, clip="vest")
    for q in (-92, -88):
        A.put(cap(curve([(-10, q), (-5, q - 2), (0, q), (5, q - 2), (10, q)], 5, False), 1.0), "wall", 0.76, clip="vest")
    A.o = (o[0], o[1] - 134, 1.1, 0.03, 1)
    juno_head(A, gaze=(0.2, 0.0), lid=0.34, brow=(1, 2), mouth="smirk")


def juno_dunk(A, blue=False):
    """She has put her head under to see where it went."""
    A.at(76, W)
    A.put(blob((-16, -6), (22, -6), (20, 8), (11, 14), (-9, 14), (-17, 8)), "vest", 0.5, 1.2, lit=0.2)
    A.put(taper((1, 6), (1, 22), 8, 8), "skin", 0.45, 1.2)
    A.at(77, W + 33, sc=0.98, rot=176)
    juno_head(A, gaze=(0.1, -0.85), lid=0.12, brow=(2, 2), mouth="puff", cheeks=("deep", 0.6) if blue else ("pink", 0))


def big_whale(A):
    """The Big One, up. Seen from the side and a little below, three quarters of him still in the water."""
    A.at(160, W)
    head = blob((-190, 90), (-176, 34), (-140, 8), (-90, -8), (-30, -14), (40, -13), (100, -6), (140, 10), (156, 34), (150, 62), (120, 90))
    def skin_(X, Y):
        return 0.60 + 0.24 * (S.fnoise(X + 300, Y * 1.4, 21, 8) - 0.5) - 0.0055 * (Y + 10) + 0.12 * np.exp(-((Y + 4 + 0.0006 * (X - 10) ** 2) / 5) ** 2)
    A.put(head, "whale2", skin_, 1.6, lit=0.24, fall=13, dith=0.6, name="hd")
    lip = curve([(158, 30), (110, 36), (50, 40), (-10, 48), (-46, 58), (-70, 74), (-80, 92)], 8, False)
    A.put(poly(lip + [(-80, 120), (170, 120), (170, 30)]), "pleat", lambda X, Y: 0.70 + 0.30 * np.cos((Y - 36 + 0.0022 * (X - 158) ** 2 * -0.6) * 0.95) - 0.004 * np.maximum(0, Y - 50), clip="hd", dith=0.4)
    A.put(cap(lip, 1.7), "ink", 0, clip="hd")
    A.put(cap([(a - 1, b - 2.4) for a, b in lip], 0.8), "whale2", 1.0, clip="hd")
    # his eye, and the look in it
    A.put(blob((-104, 42), (-92, 26), (-70, 21), (-48, 27), (-38, 42), (-50, 55), (-72, 60), (-94, 54)), "whale2", 0.28, clip="hd", lit=0.3)
    A.put(blob((-96, 42), (-86, 31), (-70, 27), (-54, 32), (-45, 42), (-56, 51), (-71, 55), (-87, 51)), "ink", 0, clip="hd", name="ey")
    A.put(ell(-68, 40, 13.5), "eyeb", lambda X, Y: 0.60 + 0.36 * np.cos(np.arctan2(Y - 40, X + 68) * 13) * (np.hypot(X + 68, Y - 40) > 7), clip="ey")
    A.put(ell(-66.6, 38, 6.4), "ink", 0, clip="ey")
    A.put(ell(-71, 34.6, 2.6, 2.2), "wall", 1.0, clip="ey")
    A.put(blob((-100, 42), (-88, 26), (-70, 21), (-52, 27), (-42, 40), (-56, 35), (-71, 34), (-86, 36)), "whale2", 0.52, clip="hd", lit=0.3)
    A.put(strand([(-98, 43), (-86, 36), (-71, 34), (-56, 35), (-43, 41)], 1.3, 1.3), "ink", 0, clip="hd")
    for p in ([(-94, 60), (-74, 66), (-52, 62)], [(-90, 66), (-74, 71), (-56, 68)], [(-34, 30), (-29, 42), (-33, 52)]):
        A.put(strand(p, 1.1, 0.4), "whale2", 0.18, clip="hd")
    for x, y, r in ((22, 6, 4.4), (30, 11, 3.6), (15, 12, 3.4), (24, 15, 3.0), (106, 8, 4.0), (113, 14, 3.2), (100, 15, 2.8), (-128, 22, 3.8), (-121, 28, 3.0), (134, 24, 3.0)):
        A.put(ell(x, y, r), "white", 0.7, 0.9, lit=0.5, fall=3)
        A.put(ell(x + 0.4, y + 0.3, r * 0.42), "ink", 0)
    for k, (x, y) in enumerate(((58, 2), (66, 8), (74, 3), (50, 9), (84, 10), (-8, 4), (-18, 10))):
        A.put(ell(x, y, 2.4 - 0.2 * (k % 3)), "whale2", 0.85, clip="hd", lit=0.4, fall=2)
    # white water where the sea falls off him
    for k in range(46):
        a = k / 45
        x = -166 + 334 * a
        y = 10 + 0.0030 * x * x * (1.05 if x > 0 else 0.9) + 5 * sin(k * 2.4)
        if abs(x) > 96:
            A.put(ell(x, y + 14, 7 + 4 * float(S.hash2(k, 2)), 5 + 3 * float(S.hash2(k, 7))), "white", 0.85, 0, lit=0.3, fall=5)


def spout(A, k):
    A.at(74, W - 4)
    for j, (dx, h, r) in enumerate(((0, 92, 6), (-7, 74, 5), (8, 78, 5))):
        A.put(strand([(0, 4), (dx * 0.5, -h * 0.5), (dx * 1.6, -h)], 2.5, r), "white", 0.80, 0, lit=0.45, fall=5)
    for j in range(17):
        a = j / 16 * math.pi
        rr = 20 + 5 * float(S.hash2(j, k))
        A.put(ell(-rr * cos(a) * 1.25, -92 - rr * sin(a) * 0.8 + 6 + 3 * k, 6.5 + 3 * float(S.hash2(j, k, 3))), "white", 0.86, 0, lit=0.5, fall=6)
    for j in range(16):
        A.put(ell((float(S.hash2(j, k, 5)) - 0.5) * 84, -20 - 78 * float(S.hash2(j, k, 6)), 1.2), "wall", 1.0)


def crest(A, k):
    """The third wave: it walks to the right; its lip throws. k: which way its foam lies."""
    A.at(0, W, 1.3)
    back = [(-104, 6), (-88, 0), (-66, -9), (-44, -23), (-22, -40), (0, -53), (18, -58), (31, -55), (39, -47)]
    face = [(41, -39), (35, -41), (30, -35), (30, -22), (37, -10), (52, -2), (72, 2), (86, 6)]
    body = poly(curve(back + face, 6, False))

    def glass(X, Y):
        str_ = np.sin((X * 0.55 + Y * 0.9 + 9 * S.noise(X, Y, 19, 4) + k * 2.2) * 0.62)
        return 0.62 - 0.0052 * (Y + 30) + 0.10 * str_ + 0.26 * np.exp(-((X - 24) / 13) ** 2 - ((Y + 40) / 16) ** 2)
    A.put(body, "sea", glass, 1.4, lit=0.20, fall=8, dith=0.5, name="wv")
    for q in range(4):                                                                                             # its face, drawn up into the lip
        A.put(strand([(60 - 8 * q, 2 - q), (37 - 6 * q, -10 - 4 * q), (27 - 5 * q, -28 - 5 * q), (28 - 7 * q, -48 - 1.5 * q)], 0.5, 1.4), "sea", 0.95 - 0.06 * q, clip="wv")
    top = curve([(-52, -17), (-22, -39), (0, -52), (18, -57), (31, -54), (40, -46), (42, -37)], 6, False)
    A.put(cap(top, 2.8), "white", 0.98, 0.9, lit=0.1)
    A.put(cap([(a - 0.5, b + 3.4) for a, b in top[8:]], 1.6), "wall", 0.70, clip="wv")
    for j in range(20):
        a = j / 19
        i = int(a * (len(top) - 1))
        r = 2.2 + 3.6 * a * (0.6 + 0.8 * float(S.hash2(j, k)))
        A.put(ell(top[i][0] + 2 * (float(S.hash2(j, k, 4)) - 0.5), top[i][1] + 1.5, r), "white", 0.88, 0, lit=0.55, fall=4)
    for j in range(15):
        A.put(ell(36 + 26 * float(S.hash2(j, k, 5)), -50 + 34 * float(S.hash2(j, k, 6)) ** 1.4, 0.9 + 1.0 * float(S.hash2(j, k, 7))), "wall", 1.0)
    for j in range(9):                                                                                             # spray blown back off it
        A.put(ell(-24 + 40 * float(S.hash2(j, k, 8)), -58 - 12 * float(S.hash2(j, k, 9)), 1.0), "wall", 1.0)
    for j in range(16):
        x = 34 + 54 * j / 15
        A.put(ell(x, 1 + 0.05 * (x - 34), 3.6 + 2 * float(S.hash2(j, k, 11)), 2.8), "white", 0.95, 0, lit=0.3, fall=3)


def fish(A, x, y, sc=1.0, face=-1, rp="silver", v=0.7, rot=0):
    o = A.o
    A.o = (o[0] + x, o[1] + y, sc, math.radians(rot), face * -1)
    A.put(poly([(5, 0), (10, -3.6), (8.6, 0), (10, 3.6)]), rp, v - 0.2, 0.7)
    A.put(blob((-7, 0), (-3, -3.2), (3, -2.6), (6.4, 0), (3, 2.6), (-3, 3.2)), rp, v, 0.8, lit=0.45, fall=3)
    A.dot(-4.4, -0.6, "ink", 0)
    A.o = o


def shoal(A, face, k):
    A.at(60, 40)
    for j in range(17):
        a, r = j * 2.4, 5.6 * math.sqrt(j)
        x, y = r * cos(a) * 1.75 + 2 * sin(k * 2 + j), r * sin(a) * 0.95 + 1.6 * cos(k * 2 + j * 1.3)
        fish(A, x, y, 0.92, face, "silver", 0.45 + 0.5 * ((j + 2 * k) % 4 == 0) + 0.12 * (j % 2), 7 * sin(j + k * 2))


def flatball(A, k=0):
    """What is left of one."""
    A.at(24, 20, 1.25, rot=-9)
    A.put(blob((-15, 5), (-15, 0), (-10, -5), (-4, -3), (1, -7), (7, -6), (10, -1), (15, 1), (16, 5), (8, 8), (-7, 8)), "white", 1.0, 1.2, lit=0.3, fall=5, name="fb")
    for a, b, rp, v in ((-13, -7, "vest", 0.66), (-2, 3, "fin", 0.8), (8, 13, "sky", 0.0)):
        A.put(blob((a - 1, 10), (a + 1, -9), (b - 1, -9), (b + 1, 10)), rp, v, clip="fb")
    A.put(strand([(-13, 1), (-6, 3), (0, 0), (5, 3), (13, 3)], 0.6, 0.6), "wall", 0.25, clip="fb")
    A.put(cap([(-4, -3), (-3, 2)], 0.5) | cap([(9, -2), (6, 2)], 0.5), "wall", 0.25, clip="fb")
    A.put(cap([(2, -7), (3, -10)], 1.0), "wall", 1.0, 0.8)


def bubble(A, r):
    A.at(10, 10)
    A.put(ell(0, 0, r) - ell(0, 0, r - 1.2), "deep", 0.92)
    A.put(ell(-r * 0.35, -r * 0.35, max(0.8, r * 0.24)), "wall", 1.0)


def ring(A, k):
    """What a bobbing ball does to the surface."""
    A.at(30, 12)
    a = 13 + 3.5 * k
    A.put(ell(0, 0, a, 3.6 + 0.6 * k) - ell(0, 0.4, a - 2.4, 2.0 + 0.6 * k), "white", 1.0)
    A.put(ell(0, 0, a - 5, 1.6), "deep", 0.95)


def splash(A, k):
    A.at(40, 40)
    for j in range(13):
        a = (j / 12 - 0.5) * 2
        h = (18 + 12 * float(S.hash2(j, 3))) * (1 - 0.45 * a * a) * (0.7 + 0.5 * k)
        A.put(strand([(a * 9, 2), (a * 15, -h * 0.7), (a * (21 + 5 * k), -h * (0.95 - 0.2 * k))], 2.2, 0.7), "white", 0.95, 0, lit=0.2)
        A.put(ell(a * (24 + 5 * k), -h - 3 + 4 * k * abs(a), 1.3), "wall", 1.0)
    A.put(ell(0, 2, 20, 3.4), "white", 1.0, 0, lit=0.2)


# =========================================================================================== displays ==
def dots():
    """Pairs of 64 x 24 pictures: the banner's, and the television's."""
    F5, D, X = E.F5, K.dots, K.dot_text

    def wave(d, x0, h, w, v=15, fill=6):
        for i in range(-w, w + 1):
            y = 21 - h * (0.5 + 0.5 * cos(math.pi * i / w))
            for r in range(int(round(y)), 22):
                if 0 <= x0 + i < 64:
                    d[r, x0 + i] = v if r - y < 1 else fill
        return d

    def swell(d, y, v=9, a=1.4, n=16):
        for i in range(64):
            d[int(round(y + a * sin(TAU * i / n))), i] = v
        return d
    out = []
    a = X(D(), 32, 2, "OUT THE", 11, F5, True)
    X(a, 32, 11, "BACK", 15, F5, True)
    swell(swell(a, 21, 8), 22, 5, 1.0, 11)
    a[11:18, 3:17] = 0
    b = X(D(), 32, 1, "1,250,000", 15, F5, True)
    b[9, 2:62] = 5
    X(b, 2, 12, "BALL 1", 9)
    X(b, 38, 12, "SET 2", 9)
    for i in range(3):
        wave(b, 12 + 20 * i, 3 + (i == 2) * 1, 7, 12 if i < 2 else 5, 4 if i < 2 else 2)
    out.append((a, b))
    a = X(D(), 32, 1, "A SET", 15, F5, True)
    for x, h, w, v in ((9, 5, 8, 8), (26, 7, 9, 10), (49, 13, 13, 15)):
        wave(a, x, h, w, v, 5)
    b = X(D(), 32, 2, "WAIT", 9, F5, True)
    X(b, 32, 12, "FOR THE THIRD", 15, None, True)
    b[20, 6:58:2] = 6
    out.append((a, b))
    a = X(D(), 32, 1, "UNDER", 11, F5, True)
    X(a, 32, 11, "IT FALLS UP", 15, None, True)
    for i, x in enumerate((8, 20, 32, 44, 56)):
        for q in range(3):
            a[20 + q, x - q:x + q + 1] = 12 - 3 * q
    b = X(D(), 4, 2, "AIR", 15, F5)
    X(b, 40, 4, "PEARL", 9)
    for i in range(8):
        cx, on = 6 + 7 * i, i < 3
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                if 1.7 < math.hypot(dx, dy) < 2.9 or (on and math.hypot(dx, dy) <= 1.8):
                    b[17 + dy, cx + dx] = (13 if on else 4)
    out.append((a, b))
    a = X(D(), 32, 1, "A RIDE", 15, F5, True)
    for i in range(64):
        y = 21 - 11 * math.exp(-((i - 26) / 13) ** 2)
        a[int(y):24, i] = 5
        a[int(y), i] = 13
    a[10:12, 37:44] = 15
    a[7:10, 40] = 15
    b = X(D(), 32, 2, "500,000", 15, F5, True)
    X(b, 32, 13, "AND RISING", 10, None, True)
    b[21, 4:60] = 4
    b[21, 4:44] = 13
    out.append((a, b))
    a = X(D(), 32, 2, "KICK IT", 15, F5, True)
    for i in range(5):
        for q in range(4):
            a[13 + q, 48 - 9 * i - q] = a[19 - q, 48 - 9 * i - q] = 15 - 2 * i
    b = X(D(), 32, 2, "IT DRIFTS", 9, None, True)
    X(b, 32, 11, "GOING", 15, F5, True)
    out.append((a, b))
    a = X(D(), 32, 3, "HE IS UP", 15, F5, True)
    X(a, 32, 14, "ALL PAYS 5X", 10, None, True)
    b = D()
    for i in range(64):                                                                                            # a tail, going down
        for q in range(24):
            x, y = i - 32, q - 13
            if (abs(x) < 26 and -9 + abs(abs(x) - 17) * 0.32 < y < -3 + 0.10 * abs(x) - (abs(x) < 3) * 0 and not (abs(x) < 3 and y < -5)) or (abs(x) < 3 + 0.5 * max(0, y + 2) and -4 < y < 7):
                b[q, i] = 13
    swell(swell(b, 20, 10), 22, 6, 1.0, 9)
    out.append((a, b))
    a = X(D(), 32, 1, "POP", 15, F5, True)
    X(a, 32, 12, "THAT IS THREE", 9, None, True)
    b = X(D(), 32, 2, "FLAT", 15, F5, True)
    for k in range(6):                                                                                             # an eye, opening
        cx = 6 + 10.4 * k
        for dx in range(-4, 5):
            h = 3.2 * min(1.0, k / 4 + 0.05) * (1 - (dx / 4.6) ** 2)
            for q in range(-3, 4):
                if abs(q) <= h:
                    b[17 + q, int(cx + dx)] = 2 if abs(dx) < 2 and k else (13 if k < 4 else 5)
    out.append((a, b))
    return [p[0] for p in out], [p[1] for p in out]


# =================================================================================== the storyboard's help ==
def along(names, pts, loop, step=0.14, ox=0, oy=0):
    """A thing that moves along [(dx, dy, sec) ...] while its poses `names` take turns: cast entries."""
    out, k = [], 0
    while k * step < loop - 1e-6:
        a = k * step
        q = [p for p in pts if p[2] <= a + 1e-6][-1]
        n = next((p for p in pts if p[2] > a + 1e-6), q)
        f = 0 if n is q else (a - q[2]) / (n[2] - q[2])
        out.append((names[k % len(names)], round(q[0] + (n[0] - q[0]) * f + ox), round(q[1] + (n[1] - q[1]) * f + oy), round(a, 3), round(min(loop, a + step), 3)))
        k += 1
    return out


# ========================================================================================= the build ==
MIX.update({"cliffy": [("rock", 1), ("rock", 2), ("rock", 3), ("rock", 4), ("skin", 4), ("hair", 3)],
            "turf": [("weed", 1), ("weed", 2), ("grass", 0), ("grass", 1)],
            "farline": [("wall", 0)],
            "urch": [("ink", 0), ("vest", 0), ("wall", 1), ("pink", 0)],
            "wetsand": [("deep", 3), ("deep", 4), ("deep", 5), ("deep", 6), ("deep", 7), ("deep", 8), ("skin", 4)],
            "bluesand": [("deep", 3), ("deep", 4), ("deep", 5), ("deep", 6), ("deep", 7), ("deep", 8)],
            "ropey": [("rock", 1), ("rock", 3), ("rock", 4), ("wall", 3), ("wall", 4)],
            "pile": [("rock", 0), ("rock", 1), ("rock", 2), ("rock", 3), ("rock", 4)],
            "glassy": [("weed", 0), ("weed", 1), ("deep", 6), ("deep", 7), ("deep", 8)],
            "tele": [("rock", 0), ("orange", 0), ("rock", 2), ("orange", 1), ("orange", 2)],
            "shell": [("viol", 0), ("wall", 1), ("pearl", 0), ("pearl", 1), ("wall", 4)],
            "nacre": [("viol", 0), ("coral", 1), ("coral", 2), ("coral", 3), ("pearl", 1), ("wall", 4)],
            "eel": [("weed", 0), ("weed", 1), ("weed", 2), ("weed", 3), ("hair", 3)],
            "whale2": [("ink", 0), ("deep", 1), ("wall", 0), ("deep", 3), ("wall", 1), ("wall", 2), ("wall", 3)],
            "pleat": [("wall", 0), ("wall", 1), ("wall", 2), ("wall", 3), ("sky", 4)],
            "silver": [("deep", 3), ("wall", 1), ("wall", 2), ("deep", 8), ("wall", 4)],
            "sunny": [("fin", 2), ("sun", 0), ("fin", 3), ("sun", 1), ("wall", 4)],
            "whalelow": [("abyss", 0), ("abyss", 1), ("abyss", 2), ("abyss", 3), ("wall", 0)],
            "gold": [("fin", 0), ("fin", 1), ("fin", 2)],
            "eyeb": [("fin", 0), ("fin", 1), ("fin", 2), ("fin", 3)]})


class Back(S.Surf):
    def index(self, gain=0.0):
        return super().index(0.0)

    def colours(self, ix, zone=None):
        tab = np.array(E.TABLE + [(0, 0, 0)] * (64 - len(E.TABLE)), np.float32)
        if zone == "low":
            tab[48:48 + len(self.low_art)] = self.low_art
        return tab[ix % 64] / 255.0

    def arts(self, group, arts, n, ms, kind="cycle", zone=None, flat=True, free=None):
        """A moving thing whose frames are Art sheets, all over one window."""
        a = arts[0]
        self.zone = zone
        win = E.mwin(a.x0, a.y0, a.x0 + a.w, a.y0 + a.h)
        pics = [(E.up(self.colours(q.ix, zone)), E.up((q.ix > 0).astype(np.float32))) for q in arts]

        un = np.zeros((a.h, a.w), bool)                                 # one flat colour behind all it may cover: fewer
        for q in arts:                                                  # different histories, so nothing is left behind
            un |= q.ix > 0
        if flat:
            v = self.rgb[win]
            u2, v0 = E.up(un), v.copy()
            for j in np.nonzero(u2.any(1))[0]:                          # ... line by line, so that no patch shows
                near = slice(max(0, j - 9), j + 10)
                c, cnt = np.unique(v0[near][u2[near]], axis=0, return_counts=True)
                v[j][u2[j]] = c[cnt.argmax()]

        def fn(X_, Y_, k):
            rgb, al = pics[k]
            return rgb, al
        self.animate(group, win, fn, len(arts), n, ms, kind, free=free)
        self.zone = None


def light_shafts(X, Y):
    """How much sun comes down here, 0..1, and where along the shimmer."""
    dep = np.maximum(0, Y - W * 1.2)
    u = X - 0.42 * dep
    b = S.noise(u, u * 0, 23, 31) * 0.7 + S.noise(u, u * 0, 9, 33) * 0.45
    return np.clip((b - 0.52) * 2.6, 0, 1) * np.clip(1 - dep / 260, 0, 1) ** 0.8, u


FLAP = ["gull0", "gull1", "gull2", "gull1"]


def story(t):
    still = ["buoy", "gull0", "gull1", "gull2"]
    rock = along(["buoy", "buoyr"], [(0, 0, 0)], 2.4, 0.6)
    t.panel("Waiting for one", "Juno's fins are your flippers, and they are in the middle of the table. Above her, sky. Below her, reef.", 190,
            ball=[(135, 304, 0), (136, 302, 0.6), (137, 304, 1.2), (136, 306, 1.8), (135, 304, 2.4)], sec=0.3, cast=along(["ring0", "ring1"], [(105, 299, 0)], 2.4, 0.3) + rock + along(FLAP, [(20, 205, 0), (52, 196, 2.4)], 2.4) +
            along(["shoall0", "shoall1"], [(196, 326, 0), (166, 330, 2.4)], 2.4), hide=still + ["left2"], led=0)
    t.panel("Up is the sky", "Kick up, and it flies: gulls, a pelican whose beak is a flipper, a boy's hook. What goes up falls back to her.", 19,
            ball=[(134, 226, 0), (126, 170, 0.35), (122, 128, 0.7), (128, 112, 0.95), (150, 122, 1.3), (168, 160, 1.7), (172, 226, 2.2)], sec=0.62, trail=4, up=("left2",),
            cast=along(FLAP, [(76, 72, 0), (108, 64, 2.2)], 2.2) + along(FLAP, [(188, 92, 0), (150, 100, 2.2)], 2.2) + along(FLAP[1:], [(160, 62, 0), (196, 66, 2.2)], 2.2) + [("junoup", 0, -5)], hide=still + ["juno"], led=0)
    t.panel("Down is the reef", "Under water a beach ball floats. It rises beneath her, and the same fin kicks it back down, to the clam.", 296,
            ball=[(188, 408, 0), (160, 384, 0.4), (138, 362, 0.8), (100, 379, 1.0), (50, 397, 1.25), (43, 440, 1.6), (48, 505, 2.2)], sec=1.05, trail=4, up=("left!",),
            cast=[("dunk", 0, 0)] + along(["shoalr0", "shoalr1"], [(172, 352, 0), (200, 372, 1.2), (196, 352, 2.4)], 2.4), hide=still + ["juno"], led=2)
    t.panel("It falls up", "Down here everything comes back up. Take the pearl, and mind her breath: eight bubbles, and then it goes flat.", 440,
            ball=[(74, 548, 0), (66, 512, 0.6), (52, 470, 1.3), (60, 430, 2.0)], sec=0.75, trail=3,
            cast=along(["pearl"], [(80, 530, 0), (74, 494, 0.6), (60, 452, 1.3), (68, 412, 2.0)], 2.0) + along(["bub1"], [(90, 540, 0), (88, 440, 2.0)], 2.0) + along(["bub0"], [(40, 520, 0), (44, 420, 2.0)], 2.0) +
            along(["bub2"], [(196, 560, 0), (200, 470, 2.0)], 2.0), hold=dict(clam=3, breath=5, eye=1, moray=4), led=2)
    n = 1.8
    t.panel("The third wave", "Two small, then a big one. Kick the ball onto its shoulder and it rides the crest all the way to the pier.", 134,
            ball=[(166, 238, 0), (248, 238, n)], sec=0.9, trail=4, up=("right",),
            cast=along(["junoride"], [(0, -6, 0), (0, -9, n / 2), (0, -4, n)], n) + along(["crest0", "crest1"], [(150, 0, 0), (232, 0, n)], n, 0.12) + along(["perch0", "perch0", "perch1", "perch0"], [(2, 7, 0), (2, 4, n / 2), (2, 9, n)], n), hide=still + ["juno"], led=3)
    t.panel("Drifting off", "Leave it bobbing and the sea takes it: urchins to the left, a crab to the right. Her fin is just too short.", 196, scene="gold",
            ball=[(92, 300, 0), (76, 304, 0.8), (66, 300, 1.6), (64, 302, 2.2)], sec=1.3, up=("left",),
            cast=[("junoside", 0, 0)] + along(["ring0", "ring1"], [(62, 297, 0), (46, 297, 0.8), (36, 297, 1.6), (34, 297, 2.2)], 2.2, 0.2) + rock, hide=still + ["juno"], led=4)
    t.panel("Something is awake", "Every ball that goes flat sinks to him, and the eye opens a little more.", 440, scene="deep",
            sec=1.1,
            cast=along(["flat"], [(154, 492, 0), (138, 532, 1.1), (150, 568, 2.4)], 2.4, 0.2) + along(["bub0"], [(172, 520, 0), (178, 440, 2.4)], 2.4) + along(["bub1"], [(140, 516, 0), (144, 430, 2.4)], 2.4),
            hold=dict(clam=0, breath=8, eye=3, moray=0), led=6)
    t.panel("The Big One", "When it is wide open, he comes up. The sea lifts, everything pays five times, and Juno, for once, stands.", 154,
            ball=[(222, 292, 0), (238, 232, 0.5), (252, 206, 0.8), (266, 232, 1.1), (278, 288, 1.6), (252, 226, 2.0), (222, 292, 2.4)], sec=0.7, trail=3,
            cast=along(["spout0", "spout1"], [(0, -7, 0)], 2.4, 0.15) + [("whale", 0, -7), ("junostand", 6, -6)], hide=still + ["juno", "left", "right", "left2"], led=5)


MOOD = {
    "squall": dict(sky=[(40, 50, 66), (52, 64, 80), (66, 80, 96), (84, 100, 114), (108, 126, 138), (136, 154, 162), (166, 182, 186), (198, 210, 210)],
                   cloud=[(70, 82, 98), (104, 118, 132), (168, 180, 186)],
                   sea=[(4, 14, 24), (8, 24, 38), (12, 40, 56), (18, 58, 74), (26, 80, 94), (46, 106, 116), (84, 142, 146), (142, 186, 184), (206, 228, 224)],
                   all=lambda c: K.lerp(tuple(v * f for v, f in zip(c, (0.80, 0.86, 0.90))), K.grad([(0, 0, 0), (200, 214, 222)], sum(c) / 765), 0.34)),
    "gold": dict(sky=[(54, 44, 116), (88, 58, 134), (130, 74, 144), (184, 90, 136), (232, 118, 110), (252, 158, 96), (255, 200, 116), (255, 234, 166)],
                 cloud=[(178, 96, 132), (236, 142, 130), (255, 224, 176)],
                 sea=[(12, 10, 42), (22, 20, 76), (30, 40, 116), (38, 66, 148), (66, 96, 168), (126, 122, 164), (214, 154, 132), (255, 204, 126), (255, 242, 190)],
                 all=lambda c: tuple(min(255, v * f + g) for v, f, g in zip(c, (1.02, 0.82, 0.66), (8, 2, 14)))),
    "deep": dict(sky=[(4, 6, 26), (6, 10, 38), (8, 18, 54), (12, 30, 74), (18, 46, 96), (26, 66, 116), (42, 92, 138), (72, 128, 164)],
                 cloud=[(16, 34, 78), (34, 62, 110), (92, 134, 176)],
                 sea=[(0, 2, 12), (2, 6, 28), (4, 14, 48), (6, 26, 72), (8, 46, 100), (12, 88, 138), (24, 160, 184), (80, 236, 226), (196, 255, 244)],
                 all=lambda c: tuple(v * f + g for v, f, g in zip(c, (0.62, 0.66, 0.88), (6, 10, 26))))}


def moods(t):
    """The whole light changes: sky and cloud by the list, everything blue by how bright it is, the rest through a filter."""
    lum = lambda c: c[0] * 0.30 + c[1] * 0.59 + c[2] * 0.11                                                          # noqa: E731
    base = [tuple(c) for c in E.TABLE]
    dp = [lum(base[i]) for i in ramp("sea")]
    sk = {int(i): k for k, i in enumerate(ramp("skyall"))}
    cl = {int(i): k for k, i in enumerate(ramp("cloud"))}
    t.scene("noon", "Noon", "Hard sun")
    for sid, label, note in (("squall", "A squall", "The gulls sit down; the lamp is lit"), ("gold", "Gold", "The last good hour"), ("deep", "The deep", "He is on his way up")):
        m = MOOD[sid]

        def f(c, m=m):
            w = min(1.0, max(0.0, (c[2] - c[0] - 24) / 50.0))
            q = float(np.interp(lum(c), dp, range(len(dp))))
            i = min(int(q), len(dp) - 2)
            return K.lerp(m["all"](c), K.lerp(m["sea"][i], m["sea"][i + 1], q - i), w)
        art = [m["sky"][sk[i]] if i in sk else m["cloud"][cl[i]] if i in cl else f(c) for i, c in enumerate(base)]
        art[0] = (0, 0, 0)
        runs = {}
        for nm, r in t.runs.items():
            fr = [[f(c) for c in q] for q in r["frames"]]
            ms = r["ms"]
            if nm == "beam":
                on = {"squall": 1.25, "gold": 1.0, "deep": 1.4}[sid]
                s0 = [m["sky"][2], m["sky"][3]]
                fr = []
                for q in r["frames"]:
                    row = []
                    for k, c in enumerate(q):
                        b0 = E.TABLE[ramp("skyall")[2 + k % 2]]
                        a = max(0.0, min(1.0, (c[0] - b0[0]) / (255.0 - b0[0]) * on))
                        row.append(K.lerp(s0[k % 2], (255, 248, 206), a))
                    fr.append(row)
            elif nm == "wind":
                fr = [[K.lerp(m["sky"][2 + k % 2], m["cloud"][2], max(0.0, (c[0] - E.TABLE[ramp("skyall")[2 + k % 2]][0]) / 200.0)) for k, c in enumerate(q)] for q in r["frames"]]
                ms = int(ms * dict(squall=0.4, gold=1.3, deep=1.3)[sid])
            elif r["kind"] == "lamp" or nm in ("eye",):
                fr = r["frames"]
            elif nm == "rays":
                fr = [[m["sky"][1] if c[2] > c[0] else K.lerp(m["sky"][1], c, dict(squall=0.12, gold=1.0, deep=0.25)[sid]) for c in q] for q in r["frames"]]
            elif nm in ("sea", "line"):
                ms = int(ms * dict(squall=0.62, gold=1.2, deep=1.4)[sid])
            runs[nm] = (fr, ms)
        t.scene(sid, label, note, runs, art, art_low=[f(c) for c in t.low_art])


def happenings(t):
    """One-shots."""
    r = t.runs
    white = lambda fr, k: [K.lerp(c, (255, 255, 255), k) for c in fr]                                                # noqa: E731
    dark = lambda fr, k: [K.lerp(c, (0, 0, 0), k) for c in fr]                                                       # noqa: E731
    ln, un, sea = r["line"]["frames"], r["under"]["frames"], r["sea"]["frames"]
    t.event("splash", "A ball goes through the surface", {"line": ([white(ln[k % len(ln)], a) for k, a in enumerate((0.9, 0.7, 0.8, 0.5, 0.6, 0.3, 0.15))], 70),
                                                          "under": ([white(un[k % len(un)], a) for k, a in enumerate((0.5, 0.35, 0.2, 0.1))], 80)}, "Foam along the line, light below it")
    t.event("set", "A set comes through", {"sea": ([white(sea[(2 * k) % len(sea)], 0.32 * max(0, sin(k * 0.52)) ** 2) for k in range(24)], 60)}, "The swells close up and whiten")
    cl = r["clam"]["frames"]
    t.event("clam", "The clam opens", {"clam": ([cl[0], cl[2], cl[4], white(cl[4], 0.35), cl[4], white(cl[4], 0.2), cl[4], cl[4], cl[4], cl[2], cl[0]], 170)}, "Pearl, or air")
    lg = r["log"]
    t.event("page", "A full page of the log", {"log": ([[lg["on"][(k + q) % 5] if (k + q) % 2 else (255, 255, 255) for k in range(5)] for q in range(12)], 80),
                                               "bulbs": ([[r["bulbs"]["on"][(k + q) % 7] for k in range(7)] for q in range(16)], 60)}, "A better board")
    ey = r["eye"]["frames"]
    t.event("wake", "The eye opens", {"eye": ([ey[0], ey[1], ey[2], ey[1], ey[2], ey[3], ey[4], ey[4], ey[4], ey[4], ey[3], ey[1]], 160),
                                      "kelp": ([dark(q, 0.5) for q in r["kelp"]["frames"]], 60)}, "Everything down there goes quiet")
    bm = r["beam"]["frames"]
    t.event("lamp", "The lighthouse flashes", {"beam": ([white(bm[0], 0.8 if k % 2 == 0 else 0.0) for k in range(8)], 70)}, "Jackpot")


def demo(t):
    """Sixteen seconds: up, down, up, a drift that is caught, and the ride."""
    q = [(136, 303, 0), (137, 301, 0.5), (136, 304, 0.9), (130, 240, 1.15), (124, 170, 1.45), (120, 122, 1.75), (112, 88, 2.0), (138, 104, 2.25), (170, 124, 2.5), (176, 118, 2.62),
         (178, 180, 3.0), (170, 260, 3.35), (164, 312, 3.6), (162, 352, 3.9), (160, 366, 4.1), (152, 350, 4.5), (140, 338, 4.8), (148, 372, 5.0), (240, 412, 5.4), (276, 470, 5.8), (240, 530, 6.2),
         (180, 566, 6.6), (120, 552, 7.0), (78, 548, 7.4), (74, 546, 8.0), (66, 500, 8.6), (50, 450, 9.2), (62, 398, 9.8), (110, 356, 10.3), (152, 322, 10.7), (166, 304, 11.0),
         (150, 303, 11.6), (118, 304, 12.3), (108, 303, 12.6), (120, 262, 12.8), (160, 236, 13.1), (190, 244, 13.4), (212, 240, 13.9), (234, 242, 14.4), (246, 262, 14.7), (226, 290, 15.0),
         (200, 303, 15.4), (160, 304, 16.0), (136, 303, 16.6)]
    t.ball(q)
    t.flips = [(0.9, "left"), (4.8, "left"), (12.6, "left"), (2.2, "left2")]


def top_life(t, solid, P):
    """What moves up there: the sun's rays, the lighthouse's beam, the propeller, bulbs along the pier, balls in the pouch."""
    X, Y = E.XW, E.YW
    # the beam: it turns, so what one sees of it is its length. A place d along it is lit while cos(angle) > d
    cx, cy = 76, 121 * 1.2 - 60.5
    dx, dy = X - cx, Y - cy
    r = np.abs(dx) / 74
    side = dx < 0
    m = (np.abs(dy) < 1.6 + 0.13 * np.abs(dx)) & (np.abs(dx) > 6.5) & (r < 1) & ~solid & (P.ix < 64)
    skyix = np.isin(P.ix, ramp("skyall"))
    m &= skyix
    m &= (np.abs(dy) < 0.6 + 0.10 * np.abs(dx)) | (S.bayer(X.shape) < 0.5)
    b = S.bayer(X.shape)
    k = np.clip(np.floor(r * 6 + (b - 0.5) * 0.9), 0, 5).astype(int) + 6 * side
    v = np.isin(P.ix, ramp("skyall")[3:]).astype(int)
    fr = []
    for f in range(24):
        a = cos(TAU * f / 24)
        row = []
        for q in range(12):
            d = (q % 6 + 0.5) / 6
            on = max(0.0, min(1.0, ((-a if q >= 6 else a) - d) * 5 + 0.5)) * (0.85 - 0.45 * d)
            for w in (0, 1):
                row.append(K.lerp(E.TABLE[ramp("skyall")[2 + w]], (255, 250, 214), on * 0.78))
        fr.append(row)
    i = t.run("beam", 24, fr, 110)
    t.label(E.wwin(0, 0, 320, 640), m, i + k * 2 + v)
    # bulbs from the hut to the boy's post
    n = 7
    i = t.lamprun("bulbs", n, [(255, 236, 130), (255, 120, 110), (130, 240, 170), (120, 210, 255), (255, 236, 130), (255, 150, 220), (130, 240, 170)], ms=160,
                  pattern=[[1.0 if (k + f) % 3 else 0.15 for k in range(n)] for f in range(3)])
    for k in range(n):
        x, l = BULBS[k]
        t.lab[(np.hypot(X - x, Y - l * 1.2) < 2.8)] = i + k


BULBS = [(260.5 + 9 * k, 155.8) for k in range(7)]


def wind(t, solid, P):
    """High cloud, drawn out thin and going by: two colours of sky, lightened as the wind goes through them."""
    X, Y = E.XW, E.YW
    sk = ramp("skyall")
    y = lines(Y)
    st = S.fnoise(X * 0.32 + Y * 0.16, Y * 1.5 - X * 0.10, 11, 41)
    m = (st > 0.50 + 0.10 * (S.bayer(X.shape) - 0.5) + 0.16 * np.abs(y - 100) / 60) & (y > 62) & (y < 190) & ~solid & (t.lab == 0) & np.isin(P.ix, sk[2:5])
    v = (P.ix >= sk[3]).astype(int)
    k = np.floor((X / 96 + 0.5 * S.noise(X, Y, 40, 3)) * 7 + S.bayer(X.shape) * 0.9).astype(int) % 7
    fr = []
    for f in range(14):
        row = []
        for q in range(7):
            p = ((f / 14) - (q + 0.5) / 7) % 1.0
            a = 0.16 + 0.44 * max(0.0, 1 - abs(p - 0.4) / 0.4) ** 1.2
            row += [K.lerp(E.TABLE[sk[2 + w]], (236, 246, 255), a) for w in (0, 1)]
        fr.append(row)
    i = t.run("wind", 14, fr, 190)
    t.label(E.wwin(0, 0, 320, 640), m, i + k * 2 + v)


def pennant(t, free):
    def fn(X, Y, k):
        x, y = X - 304, Y - 97 * 1.2
        w = 2.0 * np.sin(TAU * (x / 15 - k / 8)) * np.clip(x / 8, 0, 1)
        h = 5.2 - 0.27 * x
        d = np.maximum(np.abs(y - w) - h, np.maximum(-x, x - 14))
        s = np.cos(TAU * (x / 15 - k / 8))
        c = np.where((s > 0)[..., None], E.R["fin"][3], E.R["fin"][1])
        c = np.where((d > -0.1)[..., None], E.R["ink"][0], c)
        return c, (d < 1.0).astype(np.float32)
    t.animate("pennant", E.mwin(300, 86, 320, 106), fn, 8, 6, 90, free=free)


def sun_rays(t, free):
    """Sixteen rays that turn; the sun itself stands still."""
    c = (38, 38 * 1.2)

    def fn(X, Y, k):
        r, a = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
        u = np.abs(((a / TAU * 12 + k / 8) % 1.0) - 0.5)
        lng = np.floor(a / TAU * 12 + k / 8) % 2
        far = 27 + 7 * lng
        on = (r > 21) & (r < far) & (u * r * TAU / 12 < 2.9 * (1 - (r - 21) / (far - 20)) + 0.4)
        col = np.where((r < 25)[..., None], np.array((255, 240, 170)) / 255, np.array((255, 214, 120)) / 255)
        return col, on.astype(np.float32)
    t.animate("rays", E.mwin(0, 0, 80, 76), fn, 8, 8, 110, free=free)

    def prop(X, Y, k):
        x, y = X - 306.4, Y - ((40 + BD) * 1.2 - 1)
        a = np.abs(x * 3.2 + 0 * y) < 2.6
        on = a & (np.abs(y) < 15)
        w = 0.5 + 0.5 * np.cos(TAU * (y / 11 + k / 4))
        return E.rc("wall", 0.55 + 0.45 * w), on & (np.abs(y) > 3)
    t.animate("prop", E.mwin(300, 24 + BD, 314, 60 + BD), prop, 4, 5, 50, free=free)


def build(out):
    t = Back(NAME, COMMON, TOP, LOW, height=640)
    X, Y = E.XW, E.YW
    y = lines(Y)
    P = Art(0, 0, 320, 640)
    paint_sky(P)
    P.at(38, 38)
    P.put(ell(0, 0, 18), "sunny", 0.9, 0, lit=0.5, fall=14)
    paint_clouds(P)
    P.field((y >= HZ) & (y < 424), "sea", np.where(y < W, 0.62 - 0.25 * (y - HZ) / (W - HZ), np.interp(y, [W, 330, 424], [0.72, 0.62, 0.42])) + 0.05 * (S.fnoise(X, Y, 50, 3) - 0.5), 0.8)
    P.field(y >= 424, "sealow", np.interp(y, [424, 500, 590, 640], [0.98, 0.90, 0.60, 0.20]) + 0.06 * (S.fnoise(X, Y, 50, 3) - 0.5), 0.9)
    P.touch[:] = False
    headland(P)
    plane(P)
    reef_walls(P)
    pier(P)
    sandbank(P)
    pelican(P)
    rope(P, [(3, 0), (3, 300)])
    rope(P, [(317, 0), (317, 100)])
    deep_whale(P)
    shelves(P)
    coral_fan(P, 22, 516, 34, "coral", 0.6, 1, 0.3)
    coral_fan(P, 300, 470, 30, "orange", 0.6, 4, -0.4)
    coral_fan(P, 306, 392, 26, "vest", 0.55, 7, -0.5)
    coral_fan(P, 22, 384, 28, "pink", 0, 3, 0.4)
    sponge(P, 12, 442, "fin", 3, 24, 4)
    sponge(P, 304, 432, "vest", 3, 22, 6)
    brain(P, 22, 572, 18, "orange", 0.55, 2)
    brain(P, 292, 584, 17, "coral", 0.5, 3)
    coral_fan(P, 246, 590, 34, "viol", 0.7, 5, 0.1)
    coral_fan(P, 116, 598, 24, "orange", 0.7, 9, -0.2)
    urchin(P, 46, 306, 5.5, 1)
    urchin(P, 53, 322, 6.5, 2)
    urchin(P, 44, 338, 5.0, 3)
    crab(P, 288, 302, 0.7)
    telly(P)
    surflog(P)
    for k in range(8):
        P.at(127 + 14.5 * k, 536 + 3 * sin(k * 1.3))
        r = 6.6 - 0.35 * k
        P.put(ell(0, 0, r), "deep", 0.12, 0)
        P.put(ell(0, 0, r + 1.1) - ell(0, 0, r - 0.2), "deep", 0.80)
        P.put(ell(-r * 0.35, -r * 0.4, r * 0.28), "wall", 1.0)
    P.at(0, 0)
    for x, l in BULBS:
        P.put(ell(x, l * 1.2, 2.8), "wall", 0.0, 0.8)
    # ---------------------------------------------------------------- things that move
    solid = P.touch.copy()
    t.rgb[:] = E.up(np.concatenate([t.colours(P.ix[:424]), t.colours(P.ix[424:], "low")]))
    box_ = (30, 512, 118, 600)
    t.arts("clam", [(lambda A, g: (clam(A, g), A)[1])(Art(*box_), g) for g in (0, 0, 0.45, 1.0, 1.0)], 15, 600, "state", "low")
    t.arts("moray", [(lambda A, g: (moray(A, g), A)[1])(Art(232, 490, 312, 590), g) for g in (0, 0, 0, 1, 3)], 13, 500, "state", "low")
    t.arts("eye", [(lambda A, g: (whale_lids(A, g), A)[1])(Art(130, 588, 212, 630), g) for g in (0, 1, 2, 3, 4)], 11, 500, "state", "low")

    def ane(ph):
        A = Art(100, 540, 260, 600)
        anemone(A, 140, 594, 13, "coral", ph)
        anemone(A, 204, 592, 12, "coral", ph + 0.5)
        return A
    t.arts("anemone", [ane(k / 8) for k in range(8)], 9, 130, zone="low")

    def kel(ph):
        A = Art(8, 424, 76, 548)
        kelp(A, ph, (24, 38, 50), 543, (108, 84, 60))
        return A
    t.arts("kelp", [kel(k / 10) for k in range(10)], 11, 120, zone="low")
    # her legs, and the board's belly, seen through the water
    L = Art(60, W - 2, 260, W + 50)
    L.at(160, W)
    L.put(blob((-26, -14), (26, -14), (25, 6), (12, 17), (0, 20), (-12, 17), (-25, 6)), "deep", 0.92, 1.3, line="deep", name="board")
    L.put(blob((26, -14), (25, 6), (12, 17), (0, 20), (-8, 18), (8, 12), (16, 0)), "deep", 0.78, clip="board")
    L.put(box(-2, -26, 2, 21), "vest", 0.66, clip="board")
    for q in (-1, 1):
        L.put(taper((52 * q, -17), (52 * q, 34), 9.4, 6.4), "skin", 0.75 if q < 0 else 0.5, 1.3, line="deep", name="leg")
        L.put(taper((55.5 * q if q > 0 else -48, -17), (55 * q if q > 0 else -50, 34), 4.6, 3), "skin", 0.5 if q < 0 else 0.25, clip="leg")
    src = E.up(t.colours(L.ix)) * np.array([0.80, 0.84, 0.86]) + np.array([0.0, 0.07, 0.17])
    al = E.up((L.ix > 0).astype(np.float32))
    lw = E.mwin(60, W - 2, 260, W + 50)

    def legs(X_, Y_, k):
        dep = Y_ - W * 1.2
        dx = 1.3 * np.sin(dep / 5.2 - TAU * k / 10) * np.clip(dep / 9, 0, 1) * np.clip((40 - dep) / 14, 0.25, 1)
        i = np.clip(np.arange(X_.shape[1])[None] + np.round(dx * 2).astype(int), 0, X_.shape[1] - 1)
        j = np.arange(X_.shape[0])[:, None]
        lamp = 1 + 0.17 * np.sin(dep / 3.4 + X_ / 9 - TAU * k / 10)
        return np.clip(src[j, i] * lamp[..., None], 0, 1), al[j, i] * (dep > 1)
    t.animate("legs", lw, legs, 10, 12, 110)
    gone = np.zeros((640, 320), bool)
    gone[W - 2:W + 50, 60:260] = L.ix > 0
    gone |= np.roll(gone, 2, 1) | np.roll(gone, -2, 1)
    # the waterline itself
    F = 12
    free = ~solid & ~gone

    def surf_y(x, k):
        return W * 1.2 + 1.7 * np.sin(TAU * (x / 80 - k / F)) + 0.9 * np.sin(TAU * (x / 32 + k / F) + 1)

    def meniscus(X_, Y_, k):
        q = Y_ - surf_y(X_, k)
        c = np.empty(X_.shape + (3,), np.float32)
        d = E.R["deep"]
        c[:] = d[4]
        c = np.where((q >= -1.5)[..., None], 1.0, c)
        c = np.where((q >= 1.0)[..., None], d[8], c)
        c = np.where((q >= 3.4)[..., None], d[7], c)
        c = np.where((q >= 6.0)[..., None], d[6], c)
        c = np.where(((q < -1.5) & (q > -3.6))[..., None], d[3], c)
        return c, ((q > -3.6) & (q < 8.4)).astype(np.float32)
    t.animate("line", E.mwin(0, W - 6, 320, W + 9), meniscus, F, 10, 90, free=free)
    t.zone = "top"
    sun_rays(t, ~solid)
    pennant(t, ~solid)
    t.zone = None
    t.compile()
    # the sea behind her: swells walking in
    sl = E.wwin(0, HZ, 320, W + 3)
    XX, YY = E.XW[sl], E.YW[sl]
    z = np.maximum(lines(YY) - HZ, 0.2)
    bend = 0.10 * np.sin(XX / 47 + 1) + 0.06 * np.sin(XX / 21) + 0.16 * (S.noise(XX, YY * 0, 60, 4) - 0.5)
    ph = 1.55 * np.log(z + 2.4) + bend
    tex = S.ripple(XX, YY * 1.0, 4.6, 3, 5) * np.clip(z / 14, 0.25, 1)
    lev = np.clip(0.15 + 0.85 * tex, 0, 1)

    def sea(p, v):
        c = K.grad([(8, 104, 168), (24, 156, 196), (140, 226, 224)], 0.10 + 0.8 * v)
        c = K.lerp(c, (6, 74, 140), 0.75 * max(0, 1 - abs(p - 0.86) / 0.16))
        c = K.lerp(c, (120, 226, 214), 0.75 * max(0, 1 - abs(p - 0.16) / 0.14))
        return K.lerp(c, (255, 255, 255), max(0, 1 - abs(p - 0.05) / 0.10) * (0.50 + 0.50 * v))
    t.water("sea", sl, ~solid[sl] & (lines(YY) >= HZ), ph, lev, sea, 12, 3, ms=110)
    # sun in the water
    sl = E.wwin(0, W - 2, 320, 640)
    XX, YY = E.XW[sl], E.YW[sl]
    s, u = light_shafts(XX, YY)
    net = S.caustic(XX, YY, 19, 5) * np.clip(1 - (YY - W * 1.2) / 150, 0, 1)
    dep = np.clip((lines(YY) - W) / 170, 0, 1)
    on = (np.maximum(s * 0.85, net * 0.95) > S.bayer(s.shape, sl) * 0.42 + 0.24) & ~gone[sl]

    def under(p, v):
        b = K.grad([(40, 158, 190), (14, 110, 164), (7, 62, 118)], v)
        hi = K.grad([(190, 248, 232), (90, 200, 210), (26, 130, 178)], v)
        q = max(0, 1 - abs(p - 0.3) / 0.3)
        return K.lerp(b, hi, q ** 1.3)
    t.water("under", sl, on & ~solid[sl], u / 74 + 0.25 * S.noise(XX, YY, 40, 9), dep, under, 10, 3, ms=120)
    t.zone = "low"
    log_lamps(t, P)
    t.zone = None
    breath = np.zeros((640, 320), np.int32)
    for k in range(8):
        cx, cy, r = 127 + 14.5 * k, 536 + 3 * sin(k * 1.3), 6.6 - 0.35 * k
        q = np.hypot(X - cx, Y - cy * 1.2)
        gl = np.hypot(X - cx + r * 0.35, Y - cy * 1.2 + r * 0.4) < r * 0.28
        breath[(q < r) & ~gl] = k + 1
    f8 = [[1.0 if k < n else 0.0 for k in range(8)] for n in (8, 7, 6, 5, 4, 3, 2, 1, 0)]
    i = t.lamprun("breath", 8, [(255, 110, 90), (255, 190, 80)] + [(150, 240, 250)] * 6, off=[(6, 40, 92)] * 8, pattern=f8, ms=900)
    t.lab[breath > 0] = i + breath[breath > 0] - 1
    t.zone = "top"
    top_life(t, solid, P)
    wind(t, solid, P)
    t.zone = None
    # ---------------------------------------------------------------- the cast
    keep = np.broadcast_to(np.arange(180, 380)[:, None] < W - 1, (200, 250))
    for nm, pose, f in (("juno", "chin", dict(gaze=(0.0, 0.3))), ("junoup", "knees", dict(gaze=(0.0, -0.9), lid=0.2, brow=(0, 3))),
                        ("junoside", "reach", dict(gaze=(-0.95, 0.2), lid=0.4, mouth="side"))):
        A = Art(40, 180, 290, 380)
        juno_sit(A, pose, **f)
        A.sprite(t, nm, keep)
    for nm, pose, f in (("junoride", "knees", dict(gaze=(0.95, 0.0), lid=0.3, brow=(0, 2), mouth="smirk")),):
        A = Art(40, 180, 290, 380)
        juno_sit(A, pose, **f)
        A.sprite(t, nm, keep)
    A = Art(40, 120, 290, 330)
    juno_stand(A, 160, 300)
    A.sprite(t, "junostand")
    for nm, b in (("dunk", False), ("dunkblue", True)):
        A = Art(20, W, 140, 420)
        juno_dunk(A, b)
        A.sprite(t, nm)
    A = Art(0, 250, 320, 400)
    big_whale(A)
    A.sprite(t, "whale")
    for k in (0, 1):
        A = Art(0, 160, 160, 330)
        spout(A, k)
        A.sprite(t, "spout%d" % k)
        A = Art(-150, W - 90, 150, W + 8)
        crest(A, k)
        A.sprite(t, "crest%d" % k, np.broadcast_to(np.arange(W - 90, W + 8)[:, None] < W + 1 + (np.arange(-150, 150)[None] * 7 % 3 == 0), A.ix.shape))
        for f, c in ((-1, "l"), (1, "r")):
            A = Art(0, 0, 120, 70)
            shoal(A, f, k)
            A.sprite(t, "shoal%s%d" % (c, k))
        A = Art(0, 0, 60, 24)
        ring(A, k)
        A.sprite(t, "ring%d" % k)
        A = Art(0, 0, 80, 50)
        splash(A, k)
        A.sprite(t, "splash%d" % k)
    A = Art(0, 0, 50, 40)
    flatball(A)
    A.sprite(t, "flat")
    for k, r in enumerate((2.4, 3.8, 5.4)):
        A = Art(0, 0, 20, 20)
        bubble(A, r)
        A.sprite(t, "bub%d" % k)
    A = Art(0, 0, 20, 20)
    A.at(10, 10).put(ell(0, 0, 5.6), "white", 0.85, 1.1, lit=0.9, fall=6)
    A.sprite(t, "pearl")
    px = np.zeros((14, 16), np.uint8)
    for a, b, c in t.ball_px():
        px[b + 7, a + 8] = c
    t.sprites["ball2"] = dict(x=-8, y=-7, px=px)
    for k, w in enumerate((0.8, 0.1, -0.6)):
        A = Art(0, 0, 90, 70)
        gull(A, w, 45, 34)
        A.sprite(t, "gull%d" % k)
    for k in (0, 1):
        A = Art(120, 130, 210, 200)
        perched(A, 156, 184, k)
        A.sprite(t, "perch%d" % k)
    for k, r in (("buoy", 5), ("buoyr", -7)):
        A = Art(210, 240, 280, 330)
        buoy(A, 240, 304, r)
        A.sprite(t, k, np.broadcast_to(np.arange(240, 330)[:, None] < W + 1, A.ix.shape))
    t.cast = ["juno", "buoy", ["gull0", 75, 58], ["gull1", 140, 78], ["gull2", 198, 62]]
    t.flippers = [dict(key="left", piv=(PL, PY), len=41, rest=12, up=-40, alt=58, r0=6, r1=6, draw=fin),
                  dict(key="right", piv=(PR, PY), len=41, rest=168, up=220, alt=122, r0=6, r1=6, draw=fin),
                  dict(key="left2", piv=BEAK, len=42, rest=34, up=-24, r0=5, r1=3, draw=bill)]
    d1, d2 = dots()
    t.display(104, 14 + BD, d1, 1600)
    t.display(96, 432, d2, 1600)
    moods(t)
    happenings(t)
    story(t)
    for nm, top in (("The sky", 0), ("Juno", 178), ("The shallows", 296), ("The reef", 440)):
        t.view(nm, top)
    demo(t)
    idx = t.save(out)
    t.whole(idx, os.path.join(out, NAME + "-whole.png"), sx=1)
    t.storyboard(idx, os.path.join(out, NAME + "-story.png"))


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out"))
