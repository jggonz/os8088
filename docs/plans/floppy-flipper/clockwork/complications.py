#!/usr/bin/env python3
"""COMPLICATIONS (a PLANNING file, no asset pipeline): a gold pocket watch, open, the size of a table.

    OPENBLAS_NUM_THREADS=1 python3 docs/plans/floppy-flipper/clockwork/complications.py [--look DIR]

The dial is the upper half: white enamel you roll on, two blued hands on one arbor for flippers. The
movement is the lower half: a grey mainplate in perlage (the floor), silver bridges in Geneva stripes
(the walls), gilt wheels turning in wells let into the floor. Everything is painted in the order it is
stacked: velvet, tools, case, dial, plate, wells, wheels, bridges, then the labels that carry a run.
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import math  # noqa: E402
import sys  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clockkit as C  # noqa: E402

K, E, TAU = C.K, C.E, C.TAU
A = E.ASPECT

RAMPS = [
    ("black", [(0, 0, 0)]),
    ("enamel", [(74, 62, 58), (112, 98, 88), (150, 134, 118), (184, 169, 150), (210, 197, 178), (229, 219, 202), (245, 239, 222),
                (253, 250, 240)]),
    ("gold", [(30, 14, 8), (64, 34, 14), (102, 60, 22), (142, 90, 32), (182, 126, 46), (216, 166, 74), (240, 202, 116),
              (253, 232, 170), (255, 250, 226)]),
    ("wall", [(16, 18, 26), (44, 48, 58), (78, 83, 94), (116, 121, 130), (154, 158, 163), (190, 192, 193), (220, 220, 216),
              (240, 239, 233), (255, 255, 253)]),
    ("floor", [(24, 27, 38), (36, 41, 54), (50, 56, 70), (65, 72, 86), (82, 89, 102), (100, 107, 119)]),
    ("hand", [(12, 12, 66), (26, 36, 138), (56, 82, 214), (140, 172, 255)]),
    ("blue", [(4, 20, 52), (10, 58, 116), (34, 118, 184), (150, 214, 246)]),
    ("velvet", [(4, 5, 18), (8, 9, 32), (13, 15, 48), (20, 23, 66), (30, 34, 88), (44, 50, 112)]),
    ("dusk", [(40, 36, 58), (66, 60, 82), (98, 90, 108), (138, 128, 138)]),
    ("umber", [(38, 20, 26), (66, 34, 32), (100, 56, 44)]),
    ("ruby", [(46, 0, 14), (112, 4, 32), (188, 18, 54), (255, 92, 116)]),
]

# ------------------------------------------------------------------ the layout (world x, line) --
DIAL, RD = (160, 152), 140.0                           # the dial's inner rim, true units
PLATE, RP = (160, 446), 142.0                          # the movement's
CASE = 14.0                                            # how wide the gold is
NECK = (124, 196)
SUBS = dict(moon=(102, 206), heart=(160, 211), secs=(218, 206))
BARREL, CENTRE = (66, 402), (152, 418)
BAL, RB = (224, 402.5), 28.0
DISP1, DISP2 = (96, 86), (96, 462)
PIVL, PIVR = (110, 540), (210, 540)
NUM = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]


def pol(c, r, deg):
    """The place r true units from c at `deg` on the glass (0 right, 90 down)."""
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a) / A)


def wwin(sl):
    """The world window under a master window."""
    return (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))


def bayer(sl):
    ys, xs = np.arange(sl[0].start, sl[0].stop), np.arange(sl[1].start, sl[1].stop)
    return E.BAYER4[(ys % 4)[:, None], (xs % 4)[None]]


def mix(a, b, k):
    return a + (b - a) * np.asarray(k)[..., None]


def arc_fill(X, Y, pts, r):
    return E.sd_pline(X, Y, [E.T(p) for p in pts]) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


class Watch(C.Clock):
    """The kit's Clock, with shade that raised things throw on what turns below them, and labels."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.sh = np.zeros((E.MH, E.MW), np.float32)

    def cast(self, sl, d, by=(3.0, 4.0), soft=3.5, a=0.62):
        """d's shadow (a distance field on sl), on the art and on everything that moves under it."""
        jy, jx = int(round(by[1] / E.DY)), int(round(by[0] / E.DX))
        q = np.pad(d, ((jy, 0), (jx, 0)), mode="edge")[:d.shape[0], :d.shape[1]]
        s = a * np.clip(0.5 - q / (2 * soft), 0, 1)
        np.maximum(self.sh[sl], s, out=self.sh[sl])
        self.paint(sl, s, (0, 0, 0.03))

    def compile(self, verbose=True):
        for j in self.jobs.values():
            items = []
            for win, fn, free, over in j["items"]:
                if over or not self.sh[win].any():
                    items.append((win, fn, free, over))
                    continue
                s = 1 - np.round(self.sh[win] * 4)[..., None] / 4

                def g(X, Y, k, fn=fn, s=s):
                    rgb, a = fn(X, Y, k)
                    return rgb * s, a
                items.append((win, g, free, over))
            j["items"] = items
        super().compile(verbose)

    def index(self, gain=1.0):
        """The hands' own blues are kept for the hands: in the dark they turn green and nothing else may."""
        keep = E.PAL_LAB.copy()
        a = E.RAMP0["hand"]
        E.PAL_LAB[a:a + len(E.R["hand"])] = 9
        out = super().index(gain)
        E.PAL_LAB[:] = keep
        return out

    def lab_ok(self, w):
        return (self.cover_w()[w] < 0.5) & (self.lab[w] == 0)

    def bridge(self, sl, d, finish="geneva", ramp="wall", top=0.66, bevel=2.6, angle=-0.6, amp=0.10, pitch=11.0):
        """A raised bridge: shadow, black line, polished bevel, stripes, and a fine line inside the bevel."""
        X, Y = E.XM[sl], E.YM[sl]
        self.cast(sl, d)
        self.paint(sl, np.where(d < 0.8, 1, 0) * E.aa(d - 0.9), (0.01, 0.01, 0.03), cover=True)
        t = np.full(X.shape, top, np.float32)
        if finish == "geneva":
            t += C.geneva(X, Y, pitch=pitch, angle=angle, amp=amp)
        gy, gx = np.gradient(d, E.DY, E.DX)
        n = np.hypot(gx, gy) + 1e-6
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n
        edge = np.clip(0.58 + 0.62 * lit, 0.16, 1.0)
        k = np.clip((-d - bevel) / 0.6 + 0.5, 0, 1)
        v = np.where(np.abs(-d - bevel - 0.6) < 0.5, t * 0.70, t) * k + edge * (1 - k)
        self.paint(sl, E.aa(d), E.rc(ramp, np.clip(v, 0, 1)), cover=True)


# ===================================================================== velvet, and what lies on it
def velvet(t, rng):
    X, Y = E.XM, E.YM
    n1, n2 = E.fbm(rng, 90, 4), E.fbm(rng, 5, 2)
    fold = np.sin((X * 0.8 + Y * 0.55) / 21 + 5 * n1)
    v = 0.42 + 0.20 * fold + 0.30 * (n1 - 0.5) + 0.20 * (n2 - 0.5) - 0.12 * Y / E.YM.max()
    t.rgb[:] = E.rc("velvet", v)


def flat_tool(t, sl, d, ramp, v, lift=1.0):
    """A thing lying on the velvet, in shadow: one soft light, a dark line, no sparkle."""
    q = np.pad(d, ((5, 0), (5, 0)), mode="edge")[:-5, :-5]
    t.paint(sl, 0.6 * np.clip(0.5 - q / 6, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.7), (0.01, 0.01, 0.04))
    t.paint(sl, E.aa(d), C.shade(d, 1.6, ramp, v, 0.05, 0.92))


def tools(t):
    # -- the loupe, at the left of the hinge: a black cup, a brass ring, a lens with the room in it
    c = (40, 298)
    sl = E.bwin([c], 38)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - E.T(c)[0], Y - E.T(c)[1]
    r = np.hypot(x, y)
    flat_tool(t, sl, r - 29, "dusk", 0.18 + 0.10 * np.cos(np.arctan2(y, x) * 28) * (r > 24))
    t.paint(sl, E.aa(np.abs(r - 21.5) - 2.2), E.rc("gold", np.clip(0.30 - 0.30 * (x * 0.55 + y * 0.83) / 22, 0.05, 0.75)))
    lens = E.rc("velvet", np.clip(0.25 + 0.45 * (x * 0.5 + y * 0.8) / 19 + 0.25 * (r / 19) ** 3, 0, 1))
    t.paint(sl, E.aa(r - 19), lens)
    gl = np.maximum(np.hypot(x + 2, y + 2) - 15.5, 13.0 - np.hypot(x, y))
    t.paint(sl, E.aa(np.maximum(gl, np.abs(np.arctan2(y, x) + 2.2) * 14 - 8)), E.rc("blue", 0.9), 0)
    t.paint(sl, E.aa(np.hypot((x - 7) * 0.8, y - 9) - 3.2) * 0.5, E.rc("dusk", 0.9))
    # -- tweezers, right of the hinge: two arms closing on a loose ruby
    tip, tail = (222, 311), (322, 288)
    sl = E.bwin([tip, tail], 16)
    X, Y = E.XM[sl], E.YM[sl]
    a, b = E.T(tip), E.T(tail)
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    u = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
    s = ((X - a[0]) * u[0] + (Y - a[1]) * u[1]) / ln
    q = -(X - a[0]) * u[1] + (Y - a[1]) * u[0]
    w = 1.0 + 3.6 * np.clip(s, 0, 1) ** 0.8
    gap = 0.9 + 5.4 * np.sin(np.clip(s, 0, 1) * 2.4) ** 1.2
    d = np.where(s < 0, np.hypot((s * ln), q) - 0.6, np.abs(np.abs(q) - gap) - w * 0.6)
    grip = 0.10 * np.sign(np.sin(s * ln * 1.6)) * (np.abs(s - 0.42) < 0.11)
    flat_tool(t, sl, d, "dusk", 0.62 + grip)
    t.jewel(pol(tip, 5.0, 170), 2.4)
    # -- a dish of screws, bottom left
    c = (20, 578)
    sl = E.bwin([c], 34)
    X, Y = E.XM[sl], E.YM[sl]
    r = np.hypot(X - E.T(c)[0], Y - E.T(c)[1])
    flat_tool(t, sl, r - 25, "gold", 0.36)
    t.paint(sl, E.aa(r - 21), E.rc("umber", 0.5 - 0.5 * ((X - c[0]) + (Y - c[1] * A)) / 60))
    t.paint(sl, E.aa(np.abs(r - 21) - 0.6) * 0.8, E.rc("gold", 0.12))
    for k, (dx, dy, an, sr) in enumerate(((-9, -5, 0.3, 3.4), (3, -9, 1.2, 3.0), (9, 1, 2.2, 3.4), (-3, 3, 0.9, 3.8), (-11, 8, 1.9, 2.8),
                                          (6, 10, 0.1, 3.0), (-2, 13, 2.7, 2.6))):
        t.screw((c[0] + dx, c[1] + dy / A), sr, "blue" if k % 3 else "dusk", an)
    # -- a screwdriver, bottom right: a knurled brass handle and a thin blade
    a, b = (252, 592), (318, 560)
    sl = E.bwin([a, b], 14)
    X, Y = E.XM[sl], E.YM[sl]
    pa, pb = E.T(a), E.T(b)
    ln = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    u = ((pb[0] - pa[0]) / ln, (pb[1] - pa[1]) / ln)
    s = (X - pa[0]) * u[0] + (Y - pa[1]) * u[1]
    q = -(X - pa[0]) * u[1] + (Y - pa[1]) * u[0]
    flat_tool(t, sl, np.maximum(np.abs(q) - 1.4 - 0.5 * (s < 5), np.maximum(-s, s - 30)), "dusk", 0.7)
    flat_tool(t, sl, np.maximum(np.abs(q) - 5.6 + 1.2 * (np.abs(s - 44) < 1.6), np.maximum(26 - s, s - 90)), "gold",
              0.40 + 0.10 * np.sign(np.sin(s * 2.1)) * (s > 47) - 0.030 * q)
    # -- two spare hands in the top corners, laid by
    for c, way in (((22, 18), 1), ((298, 18), -1)):
        sl = E.bwin([c], 24)
        X, Y = E.XM[sl], E.YM[sl]
        x, y = (X - E.T(c)[0]) * way, Y - E.T(c)[1]
        if way > 0:                                                   # a watch key
            d = np.minimum(np.abs(np.hypot(x + 5, y + 5) - 6.5) - 1.8, E.sd_seg(x, y, (0, 0), (13, 13)) - 1.7)
            d = np.minimum(d, np.minimum(E.sd_seg(x, y, (9, 9), (13, 5)), E.sd_seg(x, y, (12, 12), (16, 8))) - 1.2)
        else:                                                         # a little wheel
            d = C.Gear((c[0], c[1]), 14, 2.0, spokes=4).field(X, Y, 0)
        flat_tool(t, sl, d, "gold", 0.34)


# ============================================================================== the case
def case_shadow(t):
    for c, r in ((DIAL, RD), (PLATE, RP)):
        sh = np.hypot(E.XM - E.T(c)[0] - 6, E.YM - E.T(c)[1] - 9) - (r + CASE)
        t.paint(E.FULL, 0.80 * np.clip(0.5 - sh / 18, 0, 1), (0, 0, 0.02))


def ring_phase(X, Y, c, r0, rep, tw):
    """Where in the room this bit of polished gold looks: round the case, and across its curve."""
    th = np.arctan2(Y - E.T(c)[1], X - E.T(c)[0])
    q = (np.hypot(X - E.T(c)[0], Y - E.T(c)[1]) - r0) / CASE
    return th / TAU * rep + tw * (q - 0.5) ** 2


def case(t, S):
    """Two gold cases joined by a hinge. S collects (window, mask, phase) for the run of reflections."""
    X, Y = E.XM, E.YM
    # -- the shoulders: two gold straps from case to case, their backs hollowed like a lyre
    sl = E.mwin(70, 254, 250, 342)
    x, y = X[sl], Y[sl]
    u = np.abs(x - 160)
    d = np.maximum(34 - u, u - (47 + 0.020 * (y - 298 * A) ** 2 * 0.62))
    d = np.maximum(d, np.maximum(258 * A - y, y - 338 * A))
    for c, r in ((DIAL, RD), (PLATE, RP)):
        d = np.maximum(d, r + 2 - np.hypot(x - E.T(c)[0], y - E.T(c)[1]))
    t.cast(sl, d, a=0.7)
    t.paint(sl, E.aa(d - 0.9), (0, 0, 0.02))
    v = 0.52 + 0.30 * np.sin((u - 36) * 0.62 + 0.8) - 0.12 * np.sign(x - 160)
    t.paint(sl, E.aa(d), C.shade(d, 1.8, "gold", v))
    # -- the hinge: knuckles in a row either side of the neck
    for x0, x1 in ((90, NECK[0] - 5), (NECK[1] + 5, 230)):
        sl = E.mwin(x0 - 3, 284, x1 + 3, 312)
        x, y = X[sl], Y[sl]
        cy, rr = 298 * A, 11.0
        d = np.maximum(np.abs(y - cy) - rr, np.maximum(x0 - x, x - x1))
        t.cast(sl, d, a=0.7)
        u = (y - cy) / rr
        v = 0.50 - 0.42 * u + 0.45 * np.exp(-((u + 0.45) / 0.16) ** 2) + 0.18 * np.exp(-((u - 0.72) / 0.12) ** 2)
        kn = (x - x0) % 9.67
        v = np.where(kn < 0.8, 0.02, np.where(kn < 1.7, v + 0.12, np.where(kn > 9.0, v * 0.7, v)))
        t.paint(sl, E.aa(d - 0.9), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(d), E.rc("gold", v), cover=True)
    # -- the rings themselves
    for n, (c, r) in enumerate(((DIAL, RD), (PLATE, RP))):
        q = np.hypot(X - E.T(c)[0], Y - E.T(c)[1])
        cut = np.ones(X.shape, bool)
        if n == 0:                                                    # the gate at VI
            cut &= ~((np.abs(X - 160) < 36) & (Y > E.T(c)[1]))
        else:                                                         # the way in, and the drain
            cut &= ~((np.abs(X - 160) < 36) & (Y < E.T(c)[1]))
            cut &= ~((np.abs(X - 160) < 25) & (Y > E.T(c)[1]))
        th = np.arctan2(Y - E.T(c)[1], X - E.T(c)[0])
        lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83)                # +1 at the upper left
        u = q - r
        d = np.maximum(-u, u - CASE)
        d = np.where(cut, d, np.maximum(d, 1))
        t.paint(E.FULL, E.aa(d - 0.9) * cut, (0, 0, 0.02), cover=True)
        v = np.where(u < 1.6, 0.93 - 0.10 * lit,                       # the lip: what the ball rolls on
                     np.where(u < 3.4, 0.42 - 0.34 * lit,
                              np.where(u < 4.2, 0.10, np.where(u < 11.6, 0.55, np.where(u < 12.4, 0.92, 0.36 + 0.44 * lit)))))
        t.paint(E.FULL, E.aa(d) * cut, E.rc("gold", v), cover=True)
        band = (u > 4.4) & (u < 11.4) & cut
        S.append((band, ring_phase(X, Y, c, r + 1, 3, 0.9) + 0.37 * n))
        t.paint(E.FULL, 0.30 * np.clip(1 + u / 9, 0, 1) * (u < 0) * np.clip(0.35 + lit, 0, 1), (0.05, 0.03, 0.02))   # the rim's shade
    # -- the ends of the cut rings: a polished ball on each
    for c, r, w, up in ((DIAL, RD, 36, 0), (PLATE, RP, 36, 1), (PLATE, RP, 25, 0)):
        yy = E.T(c)[1] + (-1 if up else 1) * math.sqrt((r + 7) ** 2 - w * w)
        for s in (-1, 1):
            p = (160 + s * (w + 2.5), yy / A)
            sl = E.bwin([p], 10)
            d = E.sd_circle(X[sl], Y[sl], E.T(p), 5.6)
            t.cast(sl, d, by=(2, 3), soft=2)
            g = np.clip(0.62 - 0.62 * ((X[sl] - p[0]) * 0.55 + (Y[sl] - p[1] * A) * 0.83) / 5.6, 0, 1)
            t.paint(sl, E.aa(d - 0.9), (0, 0, 0.02), cover=True)
            t.paint(sl, E.aa(d), E.rc("gold", g ** 0.9), cover=True)


def gate_xii(t):
    """The way in: a slot through the gold under the crown, with a sprung steel flap across it."""
    sl = E.mwin(142, 18, 178, 44)
    X, Y = E.XM[sl], E.YM[sl]
    r = np.hypot(X - 160, Y - E.T(DIAL)[1])
    d = np.maximum(np.abs(X - 160) - 10.5, np.maximum(RD + 0.4 - r, r - RD - CASE + 1.5))
    t.paint(sl, E.aa(d - 1.2), E.rc("gold", 0.95))
    t.paint(sl, E.aa(d), E.rc("gold", np.clip(0.02 + 0.012 * (r - RD), 0, 1)))
    f = np.maximum(np.abs(X - 160) - 10.5, np.abs(r - RD - 1.4) - 1.1)
    t.paint(sl, E.aa(f - 0.6), (0, 0, 0.02))
    t.paint(sl, E.aa(f), E.rc("wall", 0.85))
    t.cover[sl] *= d > 0.5
    return sl, d

def neck(t):
    """The way between the halves: a brushed gilt floor and two steel walls."""
    sl = E.mwin(NECK[0], 262, NECK[1], 334)
    X, Y = E.XM[sl], E.YM[sl]
    dd = np.hypot(X - 160, Y - E.T(DIAL)[1]) - RD - 0.5
    pp = np.hypot(X - 160, Y - E.T(PLATE)[1]) - RP - 0.5
    d = np.maximum(-dd, -pp)
    a, b = (X - 160 + Y) / 9.0 % 1 - 0.5, (X - 160 - Y) / 9.0 % 1 - 0.5     # hobnails: rows of little pyramids
    v = np.where(np.abs(a) > np.abs(b), np.where(a < 0, 0.36, 0.17), np.where(b < 0, 0.30, 0.22))
    v = np.where(np.maximum(np.abs(a), np.abs(b)) > 0.44, 0.08, v) + 0.05 * np.cos((X - 160) / 12)
    t.paint(sl, E.aa(d), E.rc("gold", v))
    for s in (-1, 1):                                                 # the walls' shade on it
        t.paint(sl, E.aa(d) * 0.6 * np.clip(1 - (36 - s * (160 - X) * 1.0) / 9, 0, 1), (0.02, 0.01, 0.0))
    t.paint(sl, (np.abs(dd) < 0.9) * 1.0, E.rc("gold", 0.75))
    t.paint(sl, (np.abs(pp) < 0.9) * 1.0, E.rc("gold", 0.62))
    for x in (NECK[0] - 1.5, NECK[1] + 1.5):
        q = [(x, 267), (x, 327)]
        w = E.bwin(q, 8)
        t.metal(w, E.sd_seg(E.XM[w], E.YM[w], E.T(q[0]), E.T(q[1])) - 2.3, top=0.80)


def crown(t):
    """The bow and the winding crown. Its flutes are painted, then given to a run."""
    X, Y = E.XM, E.YM
    sl = E.mwin(96, 0, 224, 34)
    x, y = X[sl], Y[sl]
    dc = np.hypot(x - 160, y - E.T(DIAL)[1]) - RD - CASE
    d = np.abs(np.hypot((x - 160) * 0.92, y - 2) - 46) - 4.0          # the bow
    v = 0.52 - 0.5 * (np.hypot((x - 160) * 0.92, y - 2) - 46) / 4 * np.sign(160 - x + 0.1) * 0.7
    t.cast(sl, d)
    t.paint(sl, E.aa(d - 0.9) * (dc > 0), (0, 0, 0.02))
    t.paint(sl, E.aa(d) * (dc > 0), E.rc("gold", v))
    # the pendant tube, then the crown
    for hw, y0, y1, r in ((17, 20, 34, 2), (27, 3, 21, 4)):
        d = E.sd_box(x, y, 160 - hw + r, y0 + r, 160 + hw - r, y1 - r) - r
        u = (x - 160) / hw
        t.cast(sl, d)
        v = 0.55 - 0.45 * u + 0.5 * np.exp(-((u + 0.45) / 0.16) ** 2) - 0.25 * np.exp(-((u + 0.85) / 0.12) ** 2)
        t.paint(sl, E.aa(d - 0.9) * (dc > -1), (0, 0, 0.02))
        t.paint(sl, E.aa(d) * (dc > -1), E.rc("gold", v))


# ============================================================================== the dial
def roman_d(X, Y, c, s, h, angle, bold=1.22):
    """A Roman numeral's distance field: thick and thin strokes with serifs, its foot toward the arbor."""
    wid = {"I": 0.33, "V": 0.74, "X": 0.74}
    tot = sum(wid[q] for q in s) * h
    x0, y0, an = X - E.T(c)[0], Y - E.T(c)[1], math.radians(angle)
    x, y = x0 * math.cos(an) + y0 * math.sin(an), -x0 * math.sin(an) + y0 * math.cos(an)
    d = np.full(X.shape, 1e3, np.float32)
    at = -tot / 2
    for q in s:
        w = wid[q] * h
        m, a, b = at + w / 2, -h / 2, h / 2
        thick, thin, e, sf = h * 0.078 * bold, h * 0.034 * bold, w * 0.34, h * 0.13

        def seg(p, r, k):
            return E.sd_seg(x, y, p, r) - k
        d = np.minimum(d, {"I": lambda: seg((m, a), (m, b), thick),
                           "V": lambda: np.minimum(seg((m - e, a), (m, b), thick), seg((m + e, a), (m, b), thin)),
                           "X": lambda: np.minimum(seg((m - e, a), (m + e, b), thick), seg((m + e, a), (m - e, b), thin))}[q]())
        for yy, xs in ((a, [m] if q == "I" else [m - e, m + e]), (b, [m] if q == "I" else [] if q == "V" else [m - e, m + e])):
            for px in xs:
                d = np.minimum(d, seg((px - sf, yy), (px + sf, yy), thin))
        at += w
    return np.maximum(d, np.abs(y) - h / 2 - 0.5)


def enamel(t, rng):
    """White enamel: warm, almost flat, a soft light at the upper left, a vignette, hairline crazing."""
    X, Y = E.XM, E.YM
    c = E.T(DIAL)
    r = np.hypot(X - c[0], Y - c[1])
    m = r < RD + 0.6
    v = 6.05 + 0.95 * np.clip(1 - np.hypot(X - c[0] + 46, Y - c[1] + 62) / 92, 0, 1) - 2.0 * np.clip((r - 126) / 16, 0, 1) ** 1.6
    v -= 0.55 * np.clip((X - c[0] + Y - c[1]) / 200, 0, 1) ** 2
    pts = rng.random((260, 2)) * (2 * RD) - RD                        # crazing: the edges between cells
    d1 = np.full(X.shape, 1e9, np.float32)
    d2 = d1.copy()
    wx, wy = X + 7 * (E.fbm(rng, 24, 2) - 0.5), Y + 7 * (E.fbm(rng, 24, 2) - 0.5)
    for p in pts:
        q = np.hypot(wx - c[0] - p[0], wy - c[1] - p[1])
        d2 = np.where(q < d1, d1, np.minimum(d2, q))
        d1 = np.minimum(d1, q)
    fade = np.clip((E.fbm(rng, 60, 2) - 0.44) * 6, 0, 1)
    v -= 0.62 * np.clip(1 - (d2 - d1) / 0.55, 0, 1) * fade
    t.paint(E.FULL, m * 1.0, E.rc("enamel", v / 7))


def frame(t, sl, d, q, cover=False):
    """A window's gold frame, let INTO the floor so the ball rolls over it: lit at the lower right."""
    t.paint(sl, E.aa(d - 0.5), E.rc("gold", 0.02), cover=cover)
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = -(gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
    t.paint(sl, E.aa(d), E.rc("gold", np.where(-d < 1.7, 0.56 + 0.40 * lit, 0.66 + 0.16 * lit)), cover=cover)
    t.paint(sl, E.aa(q), E.rc("gold", 0.0), cover=cover)


def dial(t, rng, LB):
    X, Y = E.XM, E.YM
    c = E.T(DIAL)
    enamel(t, rng)
    r, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    # -- the minute track: two gold hairlines and sixty strokes, five-minute ones a baton
    step = TAU / 60
    s = ((th + step / 2) % step - step / 2) * r
    t.paint(E.FULL, E.aa(np.abs(r - 136.8) - 0.5), E.rc("gold", 0.42))
    t.paint(E.FULL, ((np.abs(s) < 0.6) & (r > 132) & (r < 136.8)) * 1.0, E.rc("gold", 0.30))
    for k in range(12):
        p = pol(DIAL, 135.2, 30 * k)
        sl = E.bwin([p], 9)
        x, y, an = X[sl] - E.T(p)[0], Y[sl] - E.T(p)[1], math.radians(30 * k)
        u, w = x * math.cos(an) + y * math.sin(an), -x * math.sin(an) + y * math.cos(an)
        d = np.maximum(np.abs(u) - 3.0, np.abs(w) - 2.2)
        t.paint(sl, 0.45 * np.clip(1 - np.maximum(np.maximum(np.abs(u - 1), np.abs(w - 1)) - 2.4, 0) / 3, 0, 1) * (d > 0), (0.2, 0.12, 0.05))
        t.paint(sl, E.aa(d - 0.6), E.rc("gold", 0.10))
        LB["baton"].append((sl, d < -0.1, w * math.sin(an + 2.2) - 0.0))
        t.paint(sl, E.aa(d), C.shade(d, 1.0, "gold", 0.8))
    # -- numerals, painted here and lit by their own run
    for k, s_ in enumerate(NUM):
        a = 30 * k - 90
        p = pol(DIAL, 119.0, a)
        sl = E.bwin([p], 24)
        d = roman_d(X[sl], Y[sl], p, s_, 19.5, 30 * k)
        t.paint(sl, E.aa(d), (0.02, 0.02, 0.05))
        LB["num"].append((sl, d, p, s_))
    # -- the date window's frame
    x0, y0 = DISP1
    sl = E.mwin(x0 - 9, y0 - 8, x0 + 137, y0 + 56)
    d = E.sd_box(X[sl], Y[sl], x0 - 1, (y0 - 1) * A, x0 + 129, (y0 + 49) * A) - 3.2
    q = E.sd_box(X[sl], Y[sl], x0 - 1, (y0 - 1) * A, x0 + 129, (y0 + 49) * A)
    t.paint(sl, E.aa(d - 1.6), E.rc("enamel", 0.62))
    frame(t, sl, d, q)
    # -- the signature, and the maker's flourish round it
    t.text(161, 71, "OS8088", E.rc("enamel", 0.0) * 0.35, E.F5, centre=True)
    # -- the arbor's boss
    sl = E.bwin([DIAL], 14)
    d = E.sd_circle(X[sl], Y[sl], c, 9.5)
    t.paint(sl, 0.45 * np.clip(1 - np.maximum(E.sd_circle(X[sl], Y[sl], (c[0] + 1.5, c[1] + 2), 9.5), 0) / 5, 0, 1), (0.25, 0.16, 0.08))
    t.paint(sl, E.aa(d - 0.7), E.rc("gold", 0.0))
    t.paint(sl, E.aa(d), C.shade(d, 1.6, "gold", C.brushed(X[sl], Y[sl], c, 0.62)))


def sunk(t, c, r, inner=None, ramp="enamel", v=0.90):
    """A sub-dial let into the enamel: a turned gold edge, the step's shade at the upper left."""
    sl = E.bwin([c], r + 7)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - E.T(c)[0], Y - E.T(c)[1]
    q = np.hypot(x, y)
    lit = -(x * 0.55 + y * 0.83) / (q + 1e-6)
    t.paint(sl, E.aa(q - r - 2.4), E.rc("enamel", 0.62 + 0.38 * -lit))         # the enamel falls away
    t.paint(sl, E.aa(np.abs(q - r) - 1.2), E.rc("gold", np.clip(0.55 - 0.42 * lit, 0.1, 1)))
    if inner:
        inner(sl, X, Y, x, y, q)
    else:
        t.paint(sl, E.aa(q - r + 1.0), E.rc(ramp, v + 0 * q))
    t.paint(sl, 0.55 * np.clip(1 - (r - 1 - q) / 5.0, 0, 1) * (q < r - 0.9) * np.clip(lit + 0.25, 0, 1), (0.14, 0.09, 0.06))
    return sl


def moon(t, LB):
    c, R = SUBS["moon"], 24.0
    cx, cy = E.T(c)

    def inside(sl, X, Y, x, y, q):
        t.paint(sl, E.aa(q - R + 1.0), E.rc("gold", np.clip(0.60 + 0.16 * np.cos(q * 2.1) * 0.5 + 0.18 * -(x + y) / 40, 0, 1)))
        sky = np.maximum(q - R + 3.4, y - 7.5)                        # the window: a half round, two humps in it
        for s in (-1, 1):
            sky = np.maximum(sky, 9.0 - np.hypot(x - s * 11.6, y - 11.0))
        t.paint(sl, E.aa(sky - 1.0), E.rc("gold", 0.08))
        t.paint(sl, E.aa(sky), E.rc("velvet", 0.80 - 0.5 * (y + 22) / 30))
        LB["sky"] = (sl, sky)
        for k in range(9):                                            # the age of the moon, engraved below
            an = math.radians(28 + k * 15.5)
            t.paint(sl, E.aa(E.sd_seg(x, y, (17.0 * math.cos(an), 17.0 * math.sin(an)), (20.4 * math.cos(an), 20.4 * math.sin(an))) - 0.4),
                    E.rc("gold", 0.12))
    sl = sunk(t, c, R, inside)
    for dx, dy in ((-16, -4), (-13, -11), (-5, -17), (6, -17), (14, -10), (17, -3), (-17, 3), (12, -14), (-9, -14), (17, 3)):
        t.px(int(cx + dx), int((cy + dy) / A), E.rc("velvet" if (dx * dy) % 3 else "enamel", 1.0))
    mc, mr, F = (cx, cy - 6.5), 9.6, 40
    phase = [1.0] * 10 + [1.0 - k / 8 for k in range(1, 9)] + [k / 26 for k in range(22)]

    def fn(X, Y, k):
        x, y = X - mc[0], Y - mc[1]
        q = np.hypot(x, y)
        w = np.sqrt(np.clip(mr * mr - y * y, 0, None))
        lit = np.clip(0.5 + (x - w * (1 - 2 * phase[k])) / 1.6, 0, 1)
        f = 0.90 - 0.10 * (x + y) / mr
        day = E.rc("gold", np.clip(f, 0, 1))
        dark = E.rc("velvet", 0.62 + 0.10 * (q > mr - 1.2))
        return mix(dark, day, lit), E.aa(q - mr)
    sl, sky = LB["sky"]
    free = np.zeros((E.H, E.W), bool)
    free[wwin(sl)] = sky.reshape(sky.shape[0] // 2, 2, sky.shape[1] // 2, 2).mean((1, 3)) < 0.3
    x0, y0 = int(mc[0]) - 6, int(mc[1] / A) - 2                       # her face: engraved, so it does not move
    for ink, rows in ((0.20, ["#..#....#..#", ".##......##.", ".....#......", ".....#......", ".....##.....", "............", "...#....#...", "....####...."]),
                      (0.62, ["", "", "", ".#........#.", "#.#......#.#"])):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == "#":
                    t.px(x0 + i, y0 + j, E.rc("gold", ink))
                    free[y0 + j, x0 + i] = False
    t.animate("moon", E.bwin([(mc[0], mc[1] / A)], mr + 2), fn, F, 9, 260, kind="state", free=free)


def seconds(t, LB, n):
    c, R = SUBS["secs"], 24.0

    def inside(sl, X, Y, x, y, q):
        t.paint(sl, E.aa(q - R + 1.0), E.rc("enamel", np.where(q > 16.6, 0.80 + 0.07 * np.sign(np.cos(q * 3.0)), 6 / 7)))
        th = np.arctan2(y, x)
        for m, r0, r1, w in ((60, 21.0, 22.6, 0.36), (12, 19.4, 22.6, 0.6)):
            s = ((th + TAU / m / 2) % (TAU / m) - TAU / m / 2) * q
            t.paint(sl, ((np.abs(s) < w) & (q > r0) & (q < r1)) * 0.9, (0.05, 0.05, 0.08))
        t.paint(sl, E.aa(np.abs(q - 17.6) - 0.35) * 0.8, E.rc("gold", 0.40))
    sl = sunk(t, c, R, inside)
    w = wwin(sl)
    X, Y = E.XW[w], E.YW[w]
    x, y = X - E.T(c)[0], Y - E.T(c)[1]
    q, th = np.hypot(x, y), np.arctan2(y, x) + TAU / 4
    k = np.round(th / TAU * n).astype(int) % n
    s = ((th * n / TAU + 0.5) % 1 - 0.5) * TAU / n * q
    m = (np.abs(s) < 0.78) & (q < 17.0) & (q > 2.2)
    LB["sec"] = (w, m, k)
    t.paint(E.bwin([c], 5), E.aa(E.sd_circle(E.XM[E.bwin([c], 5)], E.YM[E.bwin([c], 5)], E.T(c), 2.7)), E.rc("blue", 0.30))
    t.paint(E.bwin([c], 5), E.aa(E.sd_circle(E.XM[E.bwin([c], 5)], E.YM[E.bwin([c], 5)], E.T(c), 1.0)), E.rc("gold", 0.95))


def heart(t):
    """The open heart: the escapement, beating at the bottom of a hole in the dial."""
    c, R = SUBS["heart"], 26.0
    esc = C.Gear((160, 215.5), 12, 2.7, ramp="wall", spokes=4, teeth="escape", hub=3.6, rim=2.2, jewel=2.0, top=0.72)

    def inside(sl, X, Y, x, y, q):
        t.paint(sl, E.aa(q - R + 1.0), E.rc("floor", np.clip(0.18 + 1.0 * C.perlage(X, Y, 6.5), 0, 1)))
        d = E.sd_circle(X, Y, E.T(esc.c), esc.tip + 1.5)
        t.paint(sl, E.aa(d) * (q < R - 1), E.rc("floor", 0.0) * 0.6)
    sl = sunk(t, c, R, inside)
    X, Y = E.XM[sl], E.YM[sl]
    ins = np.hypot(X - E.T(c)[0], Y - E.T(c)[1]) < R - 1.6
    free = np.zeros((E.H, E.W), bool)
    free[wwin(sl)] = ins.reshape(ins.shape[0] // 2, 2, ins.shape[1] // 2, 2).mean((1, 3)) > 0.6
    # the anchor: rocks once a tick, its pallets dropping between the teeth
    pv = E.T((160, 194.0))
    ticks, per = 6, 8
    ang = []
    for k in range(ticks):
        s = 1 if k % 2 else -1
        ang += [s * 0.17] * 5 + [s * 0.02, -s * 0.21, -s * 0.15]

    def anchor(X, Y, k):
        a = ang[k]
        x, y = X - pv[0], Y - pv[1]
        x, y = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        d = np.minimum(E.sd_pline(x, y, [(-12.5, 11.5), (-11, 5.5), (0, 0.5), (11, 5.5), (12.5, 11.5)]) - 1.7, np.hypot(x, y) - 3.4)
        d = np.minimum(d, E.sd_seg(x, y, (0, 0), (0, -9)) - 1.0)
        rgb = C.shade(d, 1.0, "gold", 0.78)
        for s in (-1, 1):                                             # ruby pallets
            p = E.sd_seg(x, y, (s * 12.4, 9.0), (s * 12.6, 12.6)) - 1.5
            rgb = mix(rgb, E.rc("ruby", 0.85), E.aa(p))
            d = np.minimum(d, p)
        rgb = rgb * E.aa(d)[..., None]
        rgb, al = C.jewel_over(X, Y, pv, 1.7, rgb, np.maximum(E.aa(d), 0.8 * E.aa(d - 0.8)))
        return rgb, al
    t.animate("anchor", E.bwin([(160, 194.0)], 19), anchor, ticks * per, 6, 55, free=free)
    t.train("heart", [esc], C.ticking(3), n=6, ms=55, teeth=6, shadow=False, free=free)


# ========================================================================== the movement
def pearl(X, Y, p=11.0):
    """Perlage: rows of overlapping polished discs, each with a bright fan, a dark one and a crisp edge."""
    val, best = np.zeros(X.shape, np.float32), np.full(X.shape, -1e9, np.float32)
    h = p * 0.80
    for dj in (-1, 0, 1):
        j = np.floor(Y / h) + dj
        for di in (-1, 0, 1):
            i = np.floor(X / p - 0.5 * (j % 2)) + di
            x, y = X - (i + 0.5 * (j % 2) + 0.5) * p, Y - (j + 0.5) * h
            q = np.hypot(x, y) / (p * 0.62)
            o = j * 4096 + i
            m = (q < 1) & (o > best)
            th = np.arctan2(y, x)
            v = 0.05 * np.cos(2 * (th + 0.98)) - 0.26 * (q > 0.84) + 0.15 * (np.abs(q - 0.72) < 0.12) * np.clip(-np.cos(th - 0.98) * 1.6, -0.4, 1) + 0.06 * (q < 0.2)
            val, best = np.where(m, v, val), np.where(m, o, best)
    return val


def floor_plate(t):
    X, Y = E.XM, E.YM
    c = E.T(PLATE)
    r = np.hypot(X - c[0], Y - c[1])
    v = 0.56 + pearl(X, Y) - 0.0009 * (X - c[0] + Y - c[1])
    v = np.where(np.abs(r - (RP - 4)) < 0.5, 0.15, np.where(np.abs(r - (RP - 5)) < 0.5, 0.85, v))
    t.paint(E.FULL, E.aa(r - RP - 0.5), E.rc("floor", np.clip(v, 0, 1)))


def well(t, circles, extra=None):
    """Recesses milled through the plate, their edges polished: where the wheels run."""
    sl = E.bwin([c for c, _ in circles], max(r for _, r in circles) + 6)
    X, Y = E.XM[sl], E.YM[sl]
    d = np.full(X.shape, 1e3, np.float32)
    for c, r in circles:
        d = smin(d, E.sd_circle(X, Y, E.T(c), r), 5.0)
    inside = np.hypot(X - E.T(PLATE)[0], Y - E.T(PLATE)[1]) < RP - 6
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = -(gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)     # the far wall takes the light
    t.paint(sl, E.aa(d - 2.2) * inside, E.rc("wall", 0.36 + 0.42 * lit))
    t.paint(sl, E.aa(d) * inside, E.rc("floor", np.clip(0.10 + 0.5 * C.perlage(X, Y, 7), 0, 1)) * 0.8)
    t.paint(sl, 0.65 * np.clip(1 + (d) / 7, 0, 1) * (d < 0) * np.clip(-lit + 0.2, 0, 1) * inside, (0, 0, 0.02))
    return d


GLYPH = {                                                             # capitals as strokes: x right, y down, 0..1 tall
    "C": (0.80, [[(0.78, 0.17), (0.62, 0.03), (0.38, 0.0), (0.14, 0.16), (0.03, 0.5), (0.14, 0.84), (0.38, 1.0), (0.62, 0.97), (0.78, 0.83)]]),
    "O": (0.90, [[(0.45, 0), (0.17, 0.13), (0.03, 0.5), (0.17, 0.87), (0.45, 1), (0.73, 0.87), (0.87, 0.5), (0.73, 0.13), (0.45, 0)]]),
    "M": (1.00, [[(0.08, 1), (0.14, 0), (0.50, 0.85), (0.86, 0), (0.92, 1)]]),
    "P": (0.70, [[(0.10, 1), (0.10, 0), (0.46, 0), (0.64, 0.12), (0.64, 0.42), (0.46, 0.54), (0.10, 0.54)]]),
    "L": (0.62, [[(0.10, 0), (0.10, 1), (0.58, 1), (0.58, 0.88)]]),
    "I": (0.30, [[(0.15, 0), (0.15, 1)]]),
    "A": (0.86, [[(0.04, 1), (0.43, 0), (0.82, 1)], [(0.20, 0.64), (0.66, 0.64)]]),
    "T": (0.76, [[(0.38, 0), (0.38, 1)], [(0.03, 0.12), (0.03, 0), (0.73, 0), (0.73, 0.12)]]),
    "N": (0.88, [[(0.10, 1), (0.10, 0), (0.78, 1), (0.78, 0)]]),
    "S": (0.68, [[(0.60, 0.16), (0.44, 0.0), (0.18, 0.03), (0.06, 0.22), (0.18, 0.44), (0.50, 0.56), (0.62, 0.78), (0.48, 0.97), (0.20, 1.0), (0.05, 0.84)]]),
}


def arc_text(t, c, r, a0, s, h, colour, light, wid=0.62, gap=0.24):
    """Letters engraved round a circle: middle at angle a0, their feet toward the centre."""
    tot = sum(GLYPH[q][0] + gap for q in s) * h - gap * h
    at = -tot / 2
    for q in s:
        w, strokes = GLYPH[q]
        a = math.radians(a0) + (at + w * h / 2) / r
        p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a) / A)
        sl = E.bwin([p], h)
        X, Y = E.XM[sl] - E.T(p)[0], E.YM[sl] - E.T(p)[1]
        an = a + math.pi / 2
        x, y = X * math.cos(an) + Y * math.sin(an), -X * math.sin(an) + Y * math.cos(an)
        d = np.minimum.reduce([E.sd_pline(x, y, [((u - w / 2) * h, (v - 0.5) * h) for u, v in k]) for k in strokes])
        t.paint(sl, E.aa(np.roll(np.roll(d, 1, 0), 1, 1) - wid) * 0.7, light)
        t.paint(sl, E.aa(d - wid), colour)
        at += (w + gap) * h


def engraving(t):
    """What is cut into the plate: the name, in gold, along the lane that goes round the balance."""
    arc_text(t, PLATE, 133.6, -45, "COMPLICATIONS", 8.4, E.rc("gold", 0.90), E.rc("floor", 0.0) * 0.6, 0.64, 0.26)


def curl(x, y, c, r, a0, way, turns=1.6, w=0.62):
    """One engraved tendril: a spiral that thickens as it opens."""
    px, py = x - c[0], y - c[1]
    q, th = np.hypot(px, py) + 1e-6, way * np.arctan2(py, px)
    out = np.full(x.shape, 1e3, np.float32)
    for k in range(int(turns) + 2):
        a = (th - a0) % TAU + TAU * k
        rr = r * np.clip(1 - a / (TAU * turns), 0, 1)
        out = np.minimum(out, np.where(a < TAU * turns, np.abs(q - rr) - w * (0.5 + 0.7 * rr / r), 1e3))
    return np.minimum(out, q - 1.0)


def finger(t):
    """The third wheel's bridge: a silver finger from under the cock to the pinion at the right."""
    a, m, b = E.T((203, 451)), E.T(t.gears[3].c), E.T(t.gears[4].c)
    sl = E.bwin([(203, 451), t.gears[3].c, t.gears[4].c], 18)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_pline(X, Y, E.fillet([a, m, b], 20)[0]) - 5.6
    for p, r in ((m, 9.0), (b, 8.6)):
        d = smin(d, E.sd_circle(X, Y, p, r), 5)
    t.bridge(sl, d, bevel=1.9, pitch=9)
    t.jewel(t.gears[4].c, 2.6, cover=True)


def movement(t, LB):
    X, Y = E.XM, E.YM
    floor_plate(t)
    # ---- the train: every wheel gilt, every pinion steel, all in mesh
    m = 2.6
    G = dict(ramp="gold", top=0.66)
    barrel = C.Gear(BARREL, 32, m, **G)
    cen = C.Gear(CENTRE, 32, m, spokes=4, **G)
    bx, by, cx, cy = *E.T(BARREL), *E.T(CENTRE)
    dist = math.hypot(cx - bx, cy - by)
    side = (32 + 12) * m / 2 + 0.25
    base = math.degrees(math.atan2(cy - by, cx - bx))
    p1 = barrel.drive(12, base + math.degrees(math.acos(dist / 2 / side)), ramp="wall")
    ang = math.degrees(math.atan2(cy - E.T(p1.c)[1], cx - p1.c[0]))
    cen = p1.drive(32, ang, spokes=4, **G)
    third = cen.drive(24, 27, spokes=3, **G)
    p3 = third.drive(12, 24, ramp="wall")
    w3 = p3.drive(24, 104, spokes=3, jewel=2.6, **G)
    p2 = barrel.drive(12, 116, ramp="wall")
    w2 = p2.drive(24, 74, spokes=3, jewel=2.6, **G)
    p4 = barrel.drive(12, -50, ramp="wall")
    w4 = p4.drive(16, -6, spokes=2, jewel=2.2, **G)
    p5 = w4.drive(12, 14, ramp="wall")
    gears = [barrel, p1, cen, third, p3, w3, p2, w2, p4, w4, p5]
    t.gears = gears
    well(t, [(g.c, g.tip + 2.5) for g in gears])
    engraving(t)
    t.train("train", gears, C.turning(8, 4), n=16, ms=60, teeth=6, shadow=False)
    # ---- the balance
    sl = E.bwin([BAL], RB + 12)
    d = E.sd_circle(X[sl], Y[sl], E.T(BAL), RB + 3.0)
    t.paint(sl, E.aa(d), E.rc("floor", np.clip(0.06 + 0.4 * C.perlage(X[sl], Y[sl], 7), 0, 1)) * 0.7)
    sw = C.swinging(0.36, 24)
    LB["swing"] = sw
    t.animate("balance", E.bwin([BAL], RB + 4), C.balance(BAL, RB, "gold", 3, sw), 24, 19, 50)
    ring = np.abs(E.sd_circle(X[sl], Y[sl], E.T(BAL), RB + 4.6)) - 1.8
    t.cast(sl, ring, by=(2, 3), soft=2.5, a=0.5)
    t.paint(sl, E.aa(ring - 0.8), (0, 0, 0.03), cover=True)
    t.paint(sl, E.aa(ring), C.shade(ring, 1.2, "wall", 0.90, 0.15), cover=True, wall=True)
    finger(t)
    cock(t)
    barrel_bridge(t)
    aprons(t)
    pads(t, LB)
    # ---- the ruby in the middle: the biggest cap jewel in the world, and it kicks
    c = cen.c
    sl = E.bwin([c], 18)
    x, y = X[sl] - E.T(c)[0], Y[sl] - E.T(c)[1]
    q = np.hypot(x, y)
    t.cast(sl, q - 11, soft=3)
    t.paint(sl, E.aa(q - 12), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(q - 11), E.rc("gold", np.clip(0.62 - 0.42 * (x * 0.55 + y * 0.83) / 11, 0, 1)), cover=True)
    t.paint(sl, E.aa(q - 8.3), E.rc("gold", 0.08), cover=True)
    g = np.clip(0.45 + 0.6 * (x * 0.5 + y * 0.7) / 8, 0, 1)
    t.paint(sl, E.aa(q - 7.5), E.rc("ruby", g), cover=True)
    LB["bump"] = (sl, q)
    # ---- the second window
    x0, y0 = DISP2
    sl = E.mwin(x0 - 10, y0 - 9, x0 + 138, y0 + 58)
    q = E.sd_box(X[sl], Y[sl], x0 - 1, (y0 - 1) * A, x0 + 129, (y0 + 49) * A)
    t.paint(sl, E.aa(q - 5.4), E.rc("floor", 0.05), cover=True)
    frame(t, sl, q - 4.2, q, cover=True)


def cock(t):
    """The balance cock: an engraved foot, an arm to the staff, and the endstone in its cap."""
    sl = E.mwin(178, 386, 248, 460)
    X, Y = E.XM[sl], E.YM[sl]
    b = E.T(BAL)
    P = [(191, 439), (198, 430), (208, 423), (216, 409), (224, 402), (228, 411), (222, 427), (223, 438), (217, 448), (201, 451)]
    d = E.sd_poly(X, Y, E.fillet([E.T(p) for p in P] + [E.T(P[0])], 9, 6)[0][:-1])
    d = smin(d, E.sd_circle(X, Y, b, 9.4), 5.0)
    t.bridge(sl, d, finish=None, ramp="gold", top=0.75, bevel=1.7)
    e = np.minimum.reduce([curl(X, Y, (202, 439 * A), 8.6, 5.6, 1), curl(X, Y, (214.5, 436 * A), 7.2, 2.4, -1)])
    for k in range(4):                                                # a leaf up the arm: ribs off one stem
        q = (212.4 + 2.8 * k, (427.0 - 4.6 * k) * A)
        for sx, sy in ((-3.4, -1.6), (1.4, 4.0)):
            e = np.minimum(e, E.sd_seg(X, Y, q, (q[0] + sx, q[1] + sy)) - 0.5)
    e = np.minimum(e, E.sd_seg(X, Y, (210.8, 430.0 * A), (221.4, 412.0 * A)) - 0.45)
    t.paint(sl, E.aa(e - 0.0) * E.aa(d + 2.6), E.rc("gold", 0.16))
    ee = np.roll(np.roll(e, 2, 0), 1, 1)
    t.paint(sl, E.aa(ee) * (e > 0.5) * E.aa(d + 2.6) * 0.8, E.rc("gold", 1.0))
    t.screw((208, 447.2), 2.6, "blue", 0.7, cover=True)
    q = np.hypot(X - b[0], Y - b[1])
    t.paint(sl, E.aa(q - 6.4), E.rc("wall", np.clip(0.75 - 0.4 * ((X - b[0]) * 0.55 + (Y - b[1]) * 0.83) / 6, 0, 1)), cover=True)
    t.jewel(BAL, 3.4, cover=True)


def barrel_bridge(t):
    """The great silver bridge at the left: ratchet, click and the lettering."""
    sl = E.mwin(4, 318, 128, 452)
    X, Y = E.XM[sl], E.YM[sl]
    P = [(0, 318), (112, 318), (121, 332), (119, 352), (106, 372), (99, 392), (102, 412), (97, 430), (81, 436), (62, 432),
         (42, 432), (28, 442), (0, 446)]
    pts, _ = E.fillet([E.T(p) for p in P], 16, 6)
    d = E.sd_poly(X, Y, pts)
    d = np.maximum(d, np.hypot(X - 160, Y - E.T(PLATE)[1]) - RP + 1.6)
    t.bridge(sl, d, amp=0.17, pitch=12.5)
    t.wall[sl] = np.maximum(t.wall[sl], E.aa(d))
    LBL = [("OS8088", 93, 351, E.F5), ("27 JEWELS", 86, 361, E.F3)]
    for s, x, y, f in LBL:
        t.text(x + 1, y + 1, s, E.rc("wall", 1.0), f, a=0.8, centre=True)
        t.text(x, y, s, E.rc("gold", 0.18), f, centre=True)
    for p, a in (((111, 337), 0.6), ((91, 425), 2.0), ((29, 432), 1.2)):
        t.screw(p, 3.9, "blue", a, cover=True)


def pads(t, LB):
    """The barrel shot: three ruby push-pieces standing out of the bridge's edge. Each hit winds a click."""
    X, Y = E.XM, E.YM
    LB["pads"] = []
    for x, y, a in ((101.5, 384, 6), (101.5, 396, -3), (103.0, 408, -10)):
        sl = E.bwin([(x, y)], 11)
        an = math.radians(a)
        px, py = X[sl] - x, Y[sl] - y * A
        u, w = px * math.cos(an) + py * math.sin(an), -px * math.sin(an) + py * math.cos(an)
        stem = E.sd_box(u, w, -5, -1.6, 0, 1.6)
        d = np.minimum(stem, E.sd_box(u, w, -1.2, -5.0, 3.4, 5.0) - 0.4)
        t.cast(sl, d, by=(2, 2.6), soft=2)
        t.paint(sl, E.aa(d - 0.9), (0, 0, 0.02), cover=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.0, "gold", 0.86), cover=True, wall=True)
        LB["pads"].append((sl, E.sd_box(u, w, 0.9, -3.9, 3.0, 3.9)))


def ratchet(t, LB):
    """On the bridge: the steel ratchet wheel, creeping a tooth at a time under its click."""
    c = BARREL
    g = C.Gear((64, 401), 24, 2.35, ramp="wall", way=1, teeth="ratchet", hub=5.5, top=0.60)
    t.shadow(g.c, g.tip, a=0.7)
    X, Y = E.XM, E.YM
    sl = E.bwin([g.c], g.tip + 3)
    t.paint(sl, E.aa(E.sd_circle(X[sl], Y[sl], E.T(g.c), g.tip + 1.6)), E.rc("wall", 0.10))
    mot = [0.0] * 5 + [0.3, 0.62, 0.92]

    def fn(x, y, k):
        rgb, a = g.draw(x, y, mot[k])
        r = np.hypot(x - E.T(g.c)[0], y - E.T(g.c)[1])
        th = np.arctan2(y - E.T(g.c)[1], x - E.T(g.c)[0])
        snail = 0.60 + 0.26 * np.cos(2 * (th + 0.9) + r * 0.10) ** 3 + 0.05 * np.cos(r * 1.7 + th * 3)
        body = r < g.root - 2.2
        rgb = np.where(body[..., None], E.rc("wall", np.clip(snail, 0, 1)), rgb)
        for q, v in ((8.6, 0.25), (g.root - 2.6, 0.20)):
            rgb = mix(rgb, E.rc("wall", v), E.aa(np.abs(r - q) - 0.45))
        sq = np.maximum(np.abs(x - E.T(g.c)[0]), np.abs(y - E.T(g.c)[1])) - 3.4
        rgb = mix(rgb, E.rc("wall", 0.08), E.aa(sq - 0.8))
        rgb = mix(rgb, E.rc("wall", 0.88), E.aa(sq))
        return rgb, a
    t.animate("ratchet", sl, fn, 8, 6, 90, over=True)
    # the click and its blued spring, still
    p, q = (89, 381), (82.5, 387)
    w = E.bwin([(74, 370), (100, 394)], 6)
    x, y = X[w], Y[w]
    d = np.minimum(E.sd_seg(x, y, E.T(p), E.T(q)) - 2.0, E.sd_circle(x, y, E.T(p), 4.2))
    LB["click"] = (w, d)


def aprons(t):
    """The two lower bridges: the case brings the ball to them, they bring it to the levers."""
    for s in (-1, 1):
        def mx(x):
            return 160 + s * (x - 160)
        P = [(300, 500), (278, 510), (214, 531.5), (217, 549), (206, 553), (190, 561), (187, 600), (320, 600)]
        pts = [E.T((mx(p[0]), p[1])) for p in P]
        sl = E.mwin(*((0, 494, 138, 600) if s < 0 else (182, 494, 320, 600)))
        X, Y = E.XM[sl], E.YM[sl]
        d = E.sd_poly(X, Y, pts)
        d = np.maximum(d, np.hypot(X - 160, Y - E.T(PLATE)[1]) - RP + 1.6)
        t.bridge(sl, d, angle=-0.6 if s < 0 else 0.6 + math.pi)
        t.wall[sl] = np.maximum(t.wall[sl], E.aa(d))
        t.screw((mx(262), 522.5), 3.2, "blue", 0.4 + s, cover=True)
        t.jewel((mx(232), 537), 3.0, cover=True)
        t.screw((mx(203), 561), 2.6, "blue", 1.4 - s, cover=True)


def drain(t):
    X, Y = E.XM, E.YM
    sl = E.mwin(134, 560, 186, 600)
    d = np.maximum(np.abs(X[sl] - 160) - 24.5, E.T(PLATE)[1] + RP - 4 - Y[sl])
    t.paint(sl, E.aa(d) * np.clip(1.15 - (Y[sl] - 566 * A) / 42, 0, 1) ** 1.2 * 0.9, (0.005, 0.005, 0.02))


# =============================================================================== the hands
def hand(length, ring, rr, w0, w1):
    """A Breguet hand: a slim taper, a hollow moon near the end, a needle point; a boss on the arbor."""
    def draw(X, Y, piv, tip):
        L = math.hypot(tip[0] - piv[0], tip[1] - piv[1])
        ux, uy = (tip[0] - piv[0]) / L, (tip[1] - piv[1]) / L
        s, q = (X - piv[0]) * ux + (Y - piv[1]) * uy, -(X - piv[0]) * uy + (Y - piv[1]) * ux
        f = np.clip(s / L, 0, 1)
        w = np.where(f < ring, w0 + (w1 - w0) * f / ring, w1 + (0.7 - w1) * (f - ring) / (1 - ring))
        shaft = np.maximum(np.abs(q) - w, np.maximum(-s, s - L))
        o = np.hypot(s - ring * L, q)
        d = np.minimum(shaft, o - rr)
        d = np.minimum(d, np.hypot(X - piv[0], Y - piv[1]) - 7.2)
        hole = rr * 0.52 - np.hypot(s - ring * L + rr * 0.12, q)
        d = np.maximum(d, hole)
        nx, ny = -uy, ux                                              # which side of the ridge takes the light
        side = np.sign(q) * -(nx * 0.55 + ny * 0.83)
        v = 0.62 + 0.34 * side * np.clip(np.abs(q) / 1.2, 0, 1)
        lit = -((X - piv[0] - ux * ring * L) * 0.55 + (Y - piv[1] - uy * ring * L) * 0.83) / rr
        v = np.where(o < rr, 0.55 + 0.42 * lit, v)
        h = np.hypot(X - piv[0], Y - piv[1])
        v = np.where(h < 7.2, 0.55 - 0.45 * ((X - piv[0]) * 0.55 + (Y - piv[1]) * 0.83) / 7.2, v)
        rgb = E.rc("hand", np.clip(v, 0.12, 1))
        rgb = np.where((h < 3.4)[..., None], E.rc("gold", np.clip(0.75 - 0.5 * ((X - piv[0]) + (Y - piv[1])) / 5, 0, 1)), rgb)
        return d, rgb
    return draw


def lever(X, Y, piv, tip):
    """A steel lever with a ruby edge and an inlay of the hands' blue, which glows when they do."""
    vx, vy = tip[0] - piv[0], tip[1] - piv[1]
    f = np.clip(((X - piv[0]) * vx + (Y - piv[1]) * vy) / (vx * vx + vy * vy), 0, 1)
    d = np.hypot(X - piv[0] - f * vx, Y - piv[1] - f * vy) - (6.8 - 3.1 * f)
    rgb = C.shade(d + 1.5, 1.4, "wall", 0.74)
    rgb = np.where((d > -1.5)[..., None], E.R["ruby"][-1], rgb)
    g = np.clip(((X - piv[0]) * vx + (Y - piv[1]) * vy) / (vx * vx + vy * vy), 0.24, 0.90)
    i = np.hypot(X - piv[0] - g * vx, Y - piv[1] - g * vy) - 1.25
    rgb = np.where((i < 0)[..., None], E.rc("hand", 0.62), rgb)
    h = np.hypot(X - piv[0], Y - piv[1])
    rgb = np.where((h < 3.6)[..., None], E.rc("wall", 0.15), np.asarray(rgb))
    return d, np.where((h < 2.7)[..., None], E.rc("gold", 0.85), rgb)


# ============================================================================ runs by hand
GOLDRUN = [(46, 22, 8), (92, 52, 18), (170, 116, 42), (228, 178, 86), (252, 220, 142), (255, 255, 240), (253, 228, 156),
           (206, 152, 66), (142, 90, 34), (84, 44, 16), (120, 72, 26), (196, 142, 60), (240, 198, 110), (214, 164, 76),
           (136, 86, 32), (78, 40, 14)]


def closed(stops, u):
    n = len(stops)
    u = (u % 1.0) * n
    i = int(u)
    return K.lerp(stops[i % n], stops[(i + 1) % n], u - i)


def sheen(n, sub, stops, way=1):
    return [[closed(stops, k / n - way * f / (n * sub)) for k in range(n)] for f in range(n * sub)]


def labels(t, S, LB):
    """Everything that is numbered by hand: after the walls, never over them."""
    I = {}
    # ---- light in the gold of the case
    n = 18
    I["case"] = t.run("case", n, sheen(n, 3, GOLDRUN), 85)
    th = np.tile(E.BAYER4, (E.H // 4 + 1, E.W // 4 + 1))[:E.H, :E.W]
    for band, ph in S:
        m = band.reshape(E.H, 2, E.W, 2).mean((1, 3)) > 0.6
        p = ph.reshape(E.H, 2, E.W, 2)[:, 0, :, 0]
        m &= t.lab == 0
        t.lab[m] = I["case"] + (np.floor(p * n + th).astype(int) % n)[m]
    # ---- the numerals, each with its light, and its glow on the enamel
    I["num"] = t.lamprun("numerals", 12, (255, 120, 20), (8, 8, 16), [[0.0] * 12], 1000)
    offs = []
    halo = []
    for sl, d, p, s in LB["num"]:
        w = wwin(sl)
        x, y = E.XW[w] - E.T(p)[0], E.YW[w] - E.T(p)[1]
        dd = d.reshape(d.shape[0] // 2, 2, d.shape[1] // 2, 2).mean((1, 3))
        g = np.clip(1.25 - np.maximum(dd, 0) / 5.5, 0, 1)
        r = np.hypot(E.XW[w] - E.T(DIAL)[0], E.YW[w] - E.T(DIAL)[1])
        m = (g > bayer(w)) & (dd > 0.9) & (r < 130) & (r > 104) & t.lab_ok(w)
        sm = t.rgb[sl].reshape(d.shape[0] // 2, 2, d.shape[1] // 2, 2, 3).mean((1, 3))
        off = np.median(sm[m], 0)
        m &= np.abs(sm - off).max(-1) < 0.035
        offs.append(tuple(255 * off))
        halo.append((w, m, dd < 0.12))
    offs = [E.TABLE[int(E.nearest(E.oklab(np.array([o], np.float32) / 255))[0])] for o in offs]
    I["halo"] = t.lamprun("halos", 12, (255, 206, 96), offs, [[0.0] * 12], 1000)
    for k, (w, m, core) in enumerate(halo):
        t.label(w, m, I["halo"] + k)
        t.label(w, core & (t.cover_w()[w] < 0.5), I["num"] + k)
    # ---- what else glows in the dark: the batons
    I["lume"] = t.run("lume", 2, [[(255, 236, 170), (196, 140, 54)]], 1000, "lamp")
    for sl, m, side in LB["baton"]:
        w = wwin(sl)
        mm = m.reshape(m.shape[0] // 2, 2, m.shape[1] // 2, 2).mean((1, 3)) > 0.5
        sd = side.reshape(m.shape[0] // 2, 2, m.shape[1] // 2, 2).mean((1, 3))
        t.label(w, mm & t.lab_ok(w), I["lume"] + (sd > 0.3))
    # ---- the seconds hand
    w, m, k = LB["sec"]
    n = LB["secn"]
    face = tuple(E.TABLE[E.tidx("enamel", 6)])
    I["sec"] = t.lamprun("seconds", n, (30, 52, 170), face, [[float(a == b) for a in range(n)] for b in range(n)], 400)
    t.label(w, m & (t.cover_w()[w] < 0.5), I["sec"] + k)
    # ---- the crown's flutes, foreshortened at the sides
    I["crown"] = t.run("crown", 6, crown_frames(), 160)
    sl = E.wwin(134, 4, 187, 20)
    x, y = E.XW[sl] - 160, E.YW[sl]
    m = (np.abs(x) < 25.5) & (y > 5.5) & (y < 18.6)
    u = np.arcsin(np.clip(x / 26, -1, 1)) / math.pi * 13
    t.label(sl, m, I["crown"] + (np.floor(u * 6) % 6).astype(int))
    # ---- the ruby that kicks
    I["ruby"] = t.run("ruby", 2, [[K.lerp((190, 16, 52), (255, 90, 110), v), K.lerp((255, 110, 130), (255, 236, 230), v)]
                                  for v in [0.5 - 0.5 * math.cos(TAU * f / 12) for f in range(12)]], 110, "lamp")
    sl, q = LB["bump"]
    w = wwin(sl)
    x, y = E.XW[w] - E.T(t.gears[2].c)[0], E.YW[w] - E.T(t.gears[2].c)[1]
    qq = np.hypot(x, y)
    t.lab[w][(qq < 5.2)] = I["ruby"]
    t.lab[w][np.hypot(x + 2.3, y + 2.9) < 1.7] = I["ruby"] + 1
    # ---- arrows up the neck, the five complications
    I["arrow"] = t.lamprun("arrows", 3, (255, 236, 160), (110, 68, 26), [[float(k == f) for k in range(3)] for f in (0, 1, 2, 2)], 130)
    for k in range(3):
        cy = 313 - 11 * k
        sl = E.wwin(150, cy - 6, 171, cy + 6)
        x, y = E.XW[sl] - 160, E.YW[sl] - cy * A
        t.label(sl, (np.abs(y - np.abs(x) * 0.7) < 1.9) & (np.abs(x) < 8.2), I["arrow"] + k)
    COMP = ["MOON", "CHRO", "RPTR", "CAL", "TOUR"]
    I["comp"] = t.lamprun("complications", 5, (255, 70, 84), (78, 8, 26), [[1, 0, 0, 0, 0], [1, 0, 0, 0, 0], [1, .1, 0, 0, 0], [1, 1, 0, 0, 0],
                                                                         [1, 1, 0, 0, 0], [1, .1, 0, 0, 0]], 220)
    for k, s in enumerate(COMP):
        p = (112 + 24 * k, 521)
        w = E.bwin([p], 8, "w")
        q = np.hypot(E.XW[w] - E.T(p)[0], E.YW[w] - E.T(p)[1])
        lit = (E.XW[w] - p[0]) * 0.55 + (E.YW[w] - p[1] * A) * 0.83
        t.stamp(w[1].start, w[0].start, (q < 5.8), E.rc("black", 0) * 0)
        t.stamp(w[1].start, w[0].start, (q < 5.2) & (lit < 0), E.rc("gold", 0.85))
        t.stamp(w[1].start, w[0].start, (q < 5.2) & (lit >= 0), E.rc("gold", 0.40))
        t.label(w, q < 3.6, I["comp"] + k)
    I["pads"] = t.lamprun("pads", 2, (255, 84, 96), (120, 10, 34), [[1, 0], [1, 0], [0, 1], [0, 1]], 170)
    for k, (sl, d) in enumerate(LB["pads"]):
        t.lab[wwin(sl)][d.reshape(d.shape[0] // 2, 2, d.shape[1] // 2, 2).mean((1, 3)) < 0.1] = I["pads"] + k % 2
    # ---- the click, over everything
    w, d = LB["click"]
    dd = d.reshape(d.shape[0] // 2, 2, d.shape[1] // 2, 2).mean((1, 3))
    t.lab[wwin(w)][dd < 0.9] = 0
    t.paint(w, E.aa(d - 0.8), (0, 0, 0.02))
    t.paint(w, E.aa(d), C.shade(d, 1.0, "gold", 0.7))
    t.screw((89, 381), 2.4, "blue", 0.3)
    return I


def crown_frames(sub=1):
    st = [(48, 24, 10), (120, 74, 26), (206, 154, 68), (255, 242, 200), (232, 188, 102), (142, 92, 34)]
    return [st]


# ================================================================================ displays
F5 = dict(E.F5)
F5.update({":": "0/0/1/0/1/0/0", "?": "01110/10001/00001/00110/00100/00000/00100", "'": "1/1/0/0/0/0/0", "J": "00111/00010/00010/00010/00010/10010/01100",
           "B": "11110/10001/10001/11110/10001/10001/11110", "Q": "01110/10001/10001/10001/10101/10010/01101"})


def displays(t):
    d1, d2 = [], []

    def clock(d, cx, cy, r, h, m, v=15):
        yy, xx = np.mgrid[0:24, 0:64]
        q = np.hypot(xx - cx, (yy - cy) * A)
        d[np.abs(q - r) < 0.62] = 9
        for k in range(12):
            a = TAU * k / 12
            d[int(round(cy + (r - 2.4) * math.sin(a) / A)), int(round(cx + (r - 2.4) * math.cos(a)))] = 6
        for a, l in ((h, r * 0.5), (m, r * 0.78)):
            for s in np.linspace(0, l, 24):
                d[int(round(cy - s * math.cos(a) / A)), int(round(cx + s * math.sin(a)))] = v
    for f in range(8):
        d = K.dots()
        if f < 6:
            K.dot_text(d, 44, 2, "STRIKE", 8, E.F3, centre=True)
            K.dot_text(d, 44, 9, "HALF PAST", 12, E.F3, centre=True)
            K.dot_text(d, 44, 16, "TEN", 15 if f % 2 == 0 else 9, F5, centre=True)
            clock(d, 12, 11.5, 11.0, TAU * 10.5 / 12, TAU * 30 / 60, 15 if f % 2 == 0 else 10)
        else:
            K.dot_text(d, 32, 1, "X STRUCK", 15, F5, centre=True)
            K.dot_text(d, 32, 11, "TEN CHIMES", 10, E.F3, centre=True)
            for k in range(10):
                d[18:22, 7 + 5 * k:10 + 5 * k] = 15 if k < (10 if f == 7 else 6) else 3
        d1.append(d)
    for f in range(6):
        d = K.dots()
        K.dot_text(d, 32, 1, "1,250,000", 15, F5, centre=True)
        d[9, 3:61] = 4
        K.dot_text(d, 3, 11, "BALL 2", 11, E.F3)
        K.dot_text(d, 38, 11, "WOUND", 11, E.F3)
        for k in range(15):                                           # the mainspring, uncoiling
            v = 15 if k < 11 - (f in (3, 4)) else 3
            d[18:22, 3 + 4 * k:6 + 4 * k] = v
        d2.append(d)
    t.display(*DISP1, d1, 520)
    t.display(*DISP2, d2, 420)


# ================================================================================== scenes
def lum(c):
    return (0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255.0


def lume_map(c):
    """Lights out: a trace of blue moonlight on whatever was bright; colour nearly gone."""
    v = lum(c)
    k = 0.03 + 0.165 * v ** 1.5
    return tuple(255 * k * m * (0.55 + 0.45 * q / 255) for m, q in zip((0.55, 0.85, 1.15), c))


def down_map(c):
    v = 255 * lum(c)
    out = [0.50 * q + 0.50 * v for q in c]
    return tuple(o * m * 0.56 for o, m in zip(out, (1.02, 0.92, 0.72)))


def warm_map(c):
    return tuple(min(255, q * m) for q, m in zip(c, (0.88, 0.71, 0.49)))


GREEN = (150, 255, 170)


def allart(fn, over):
    """The 64 colours through fn, the ball's 16 as they are, the display's 16 as `over` says."""
    art = [fn(c) for c in E.TABLE] + [(0, 0, 0)] * (64 - E.N_TABLE)
    ball = [K.lerp((14, 18, 30), (255, 255, 255), (k / 15.0) ** 1.1) for k in range(16)]
    return art + ball + [K.lerp(over[0], over[1], (k / 15.0) ** 1.2) for k in range(16)]


def scenes(t, I, LB):
    R = t.runs

    def through(fn, names, slow=1.0):
        return {n: ([[fn(c) for c in f] for f in R[n]["frames"]], int(R[n]["ms"] * slow)) for n in names if n in R}
    moving = [n for n in R if n not in ("numerals", "halos", "lume", "seconds")]
    n = LB["secn"]
    t.scene("day", "DAY", "Wound and in daylight: strike the numerals to tell the time the watch asks for.")
    # ---- lume
    art = allart(lume_map, ((2, 9, 8), GREEN))
    h0 = E.RAMP0["hand"]
    for k, c in enumerate(((10, 60, 34), (40, 150, 76), (110, 240, 130), (214, 255, 206))):
        art[h0 + k] = c
    runs = through(lume_map, moving)
    breathe = [0.84 + 0.16 * math.sin(TAU * f / 24) for f in range(24)]
    runs["numerals"] = ([[tuple(v * q for q in GREEN)] * 12 for v in breathe], 110)
    runs["halos"] = ([[tuple(v * q for q in (12, 54, 34))] * 12 for v in breathe], 110)
    runs["lume"] = ([[(130, 240, 150), (60, 150, 84)]], 1000)
    dk = lume_map(E.TABLE[E.tidx("enamel", 6)])
    runs["seconds"] = ([[GREEN if a == b else K.lerp(dk, GREEN, 0.25) if (b - a) % n == 1 else dk for a in range(n)] for b in range(n)], 400)
    runs["complications"] = ([[K.lerp((30, 2, 10), (255, 60, 80), p) for p in f] for f in ([1, 0, 0, 0, 0], [1, 1, 0, 0, 0], [1, 1, 1, 0, 0],
                             [1, 1, 1, 1, 0], [1, 1, 1, 1, 1], [0, 0, 0, 0, 0])], 260)
    runs["arrows"] = ([[K.lerp((4, 16, 12), GREEN, p) for p in f] for f in ([1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, 1])], 130)
    t.scene("lume", "LUME", "Lights out for Grande Sonnerie: aim by the glow of the numerals and the hands.", runs, art)
    # ---- run down
    runs = through(down_map, moving, 4)
    B = R["balance"]["frames"]
    runs["balance"] = ([[down_map(c) for c in B[k % 24]] for k in (0, 0, 1, 1, 0, 0, -1, -1)], 150)
    runs["halos"] = ([[down_map(c) for c in R["halos"]["frames"][0]]], 1000)
    face = down_map(E.TABLE[E.tidx("enamel", 6)])
    ink = down_map((30, 52, 170))
    runs["seconds"] = ([[ink if a == q else K.lerp(face, ink, 0.45) if a == e else face for a in range(n)]
                        for q, e in ((13, 13), (13, 13), (13, 14), (13, 13), (13, 13), (13, 13), (13, 14), (14, 13), (13, 13))], 170)
    runs["lume"] = ([[down_map(c) for c in R["lume"]["frames"][0]]], 1000)
    runs["numerals"] = ([[(14, 12, 12)] * 12], 1000)
    t.scene("rundown", "RUN DOWN", "The spring is spent: the balance barely stirs and every shot pays less until you wind it.", runs,
            allart(down_map, ((112, 102, 76), (24, 20, 16))))
    # ---- chiming
    runs = through(warm_map, moving)
    cs = R["case"]["n"]
    peak = []
    for f in range(cs * 2):
        row = []
        for k in range(cs):
            v = ((f / 2 - k) % cs) / cs
            g = max(0.0, 1 - v * 2.6) ** 1.6
            row.append(K.lerp((70, 34, 12), (255, 238, 176), g))
        peak.append(row)
    runs["case"] = (peak, 32)
    runs["halos"] = ([[K.lerp(warm_map(R["halos"]["off"][k]), (255, 196, 84), 0.35 + 0.35 * math.sin(TAU * (f / 24 - k / 12))) for k in range(12)]
                      for f in range(24)], 70)
    runs["seconds"] = through(warm_map, ["seconds"])["seconds"]
    t.scene("chime", "CHIMING", "The repeater is sounding the hour: rings of light run round the gold and every numeral pays double.", runs,
            allart(warm_map, ((236, 190, 120), (44, 14, 10))))
    # ---- events
    num, hal = [], []
    N0, H0 = (8, 8, 16), R["halos"]["off"]
    for f in range(44):
        p = f / 3.0
        g = [max(0.0, 1 - abs(p - k - 0.8) / (0.7 if p < k + 0.8 else 2.4)) for k in range(12)]
        num.append([K.lerp(N0, (255, 96, 20), v) for v in g])
        hal.append([K.lerp(H0[k], (255, 190, 70), v) for k, v in enumerate(g)])
    t.event("chime", "CHIME", {"numerals": (num, 60), "halos": (hal, 60)}, "A ring of light goes round the twelve numerals.")
    st = R["crown"]["frames"][0]
    cr = []
    for click in range(8):
        for s in (0, 0, 0, 0.35, 0.8, 1.1):
            u = click + s
            cr.append([closed(st, (k - u) / 6) for k in range(6)])
    t.event("crown", "WIND THE CROWN", {"crown": (cr, 45), "ratchet": ([f for f in R["ratchet"]["frames"]] * 6, 45)},
            "Eight clicks of the crown; the ratchet answers on the bridge.")
    num, hal = [], []
    for f in range(40):
        v = min(1, f / 3) * (1 if f < 26 else max(0, 1 - (f - 26) / 13)) * (0.86 + 0.14 * math.cos(TAU * f / 6))
        num.append([K.lerp(N0, (255, 96, 16), v)] * 12)
        hal.append([K.lerp(H0[k], (255, 214, 96), v) for k in range(12)])
    t.event("noon", "NOON", {"numerals": (num, 60), "halos": (hal, 60)}, "Twelve o'clock: every numeral lights at once.")


# ==================================================================================== the lot
def paint():
    t = Watch("complications", 600, RAMPS, led=[(244, 238, 222), (14, 16, 44)])
    t.title = "COMPLICATIONS"
    rng = np.random.default_rng(8088)
    S, LB = [], dict(num=[], baton=[], secn=18)
    velvet(t, rng)
    tools(t)
    case_shadow(t)
    crown(t)
    dial(t, rng, LB)
    moon(t, LB)
    seconds(t, LB, LB["secn"])
    heart(t)
    movement(t, LB)
    case(t, S)
    sl, d = gate_xii(t)
    S[0][0][sl] &= d > 1.2
    neck(t)
    drain(t)
    ratchet(t, LB)
    displays(t)
    t.flush_walls()
    t.compile()
    I = labels(t, S, LB)
    scenes(t, I, LB)
    t.view("THE DIAL", 0)
    t.view("THE GATE", 180)
    t.view("THE MOVEMENT", 320)
    t.view("THE LEVERS", 400)
    steel = dict(ramp="wall", rubber="ruby", r0=6.8, r1=3.7, len=42.5, draw=lever)
    t.flippers = [dict(key="left", piv=DIAL, len=74, rest=150, up=212, r0=9, r1=9, draw=hand(74, 0.66, 6.6, 3.1, 1.9)),
                  dict(key="right", piv=DIAL, len=92, rest=30, up=-32, r0=9, r1=9, draw=hand(92, 0.74, 5.8, 2.7, 1.6)),
                  dict(key="left2", piv=PIVL, rest=30, up=-28, **steel), dict(key="right2", piv=PIVR, rest=150, up=208, **steel)]
    demo(t)
    return t


class Path:
    """The demonstration ball: pieces of flight under one gravity, and rolls along the rim. True units inside."""

    def __init__(self, p, t=0.0):
        self.p, self.t, self.v = E.T(p), t, None
        self.out, self.hits = [(p[0], p[1], t)], []

    def fly(self, p, dur, g=230.0, dt=0.03):
        """To p in dur seconds; how it leaves is worked out from that, so every arc falls alike."""
        a, b = self.p, E.T(p)
        vx, vy = (b[0] - a[0]) / dur, (b[1] - a[1]) / dur - g * dur / 2
        n = max(2, int(round(dur / dt)))
        for k in range(1, n + 1):
            s = dur * k / n
            self.out.append((a[0] + vx * s, (a[1] + vy * s + g * s * s / 2) / A, self.t + s))
        self.p, self.t = b, self.t + dur
        return self

    def round(self, c, r, a0, a1, v0, g=230.0, dt=0.03):
        """Round a circle from angle a0 to a1 (degrees), starting at v0 units a second: slower up, faster down."""
        a, end, way = math.radians(a0), math.radians(a1), 1 if a1 > a0 else -1
        cx, cy = E.T(c)
        y0, e = math.sin(a) * r, v0 * v0
        while (end - a) * way > 0:
            v = math.sqrt(max(28.0 ** 2, e + 2 * g * 0.85 * (math.sin(a) * r - y0)))
            a += way * v / r * dt
            self.t += dt
            self.p = (cx + r * math.cos(a), cy + r * math.sin(a))
            self.out.append((self.p[0], self.p[1] / A, self.t))
        return self

    def hit(self, key):
        self.hits.append((round(self.t, 2), key))
        return self


def on_hand(deg, r, off=10.5):
    """Where a ball lies on a resting hand, r along it."""
    a = math.radians(deg)
    n = (math.sin(a), -math.cos(a)) if math.cos(a) > 0 else (-math.sin(a), math.cos(a))
    return (DIAL[0] + r * math.cos(a) + off * n[0], DIAL[1] + (r * math.sin(a) + off * n[1]) / A)


def demo(t):
    rim = RD - 9.5
    p = Path((160, 24)).fly((162, 44), 0.42).fly(on_hand(30, 62), 0.95).hit("right")
    p.fly(pol(DIAL, rim, -152), 0.62).round(DIAL, rim, -152, -62, 215).fly(on_hand(30, 74), 0.85).hit("right")
    p.fly(pol(DIAL, rim, -98), 0.55).fly(on_hand(150, 50), 1.00).hit("left")
    p.fly(pol(DIAL, rim, -40), 0.62).round(DIAL, rim, -40, 78, 110)
    p.fly((177, 292), 0.26).fly((153, 397), 0.64)                     # the gate, the neck, the ruby
    p.fly((113, 393), 0.38).fly((121, 446), 0.48).fly((74, 509), 0.62)   # the bridge's edge, over the plate
    p.fly((112, 526), 0.34).fly((131, 538), 0.22).hit("left2")
    p.fly(pol(PLATE, RP - 9.5, 19), 0.50).round(PLATE, RP - 9.5, 19, -68, 365)   # up the right, round the balance
    p.fly((175, 402), 0.50).fly((179, 446), 0.32).fly((184, 505), 0.34).fly((189, 537), 0.20).hit("right2")
    p.fly((127, 418), 0.50).fly((145, 318), 0.46).fly((128, 236), 0.46)  # past the ruby, up the neck
    p.fly((62, 158), 0.62).fly(on_hand(150, 58), 0.72).hit("left").fly((158, 40), 0.70)
    t.ball(p.out)
    t.flips = p.hits


if __name__ == "__main__":
    t = paint()
    out = sys.argv[sys.argv.index("--look") + 1] if "--look" in sys.argv else os.path.join(HERE, "out")
    idx = t.save(out)
    if "--look" in sys.argv:
        np.save(os.path.join(out, "idx.npy"), idx)
        f = t.with_flippers(idx)
        t.picture(f, 1.0, sx=3).save(os.path.join(out, "all.png"))
        a = [t.picture(f, 1.3, s["id"], sx=2) for s in t.scenes]
        im = C.K.Image.new("RGB", (sum(i.width for i in a) + 18, a[0].height))
        x = 0
        for i in a:
            im.paste(i, (x, 0))
            x += i.width + 6
        im.save(os.path.join(out, "scenes.png"))
        from PIL import ImageDraw
        im = t.picture(f, 1.0, sx=3).convert("RGB")
        d = ImageDraw.Draw(im)
        cov = t.cover_w()
        cov[455:517, 88:232] = 0                                      # the window is flat
        for (x, y, s_) in t.path:
            w = E.bwin([(x, y)], 9, "w")
            hit = ((np.hypot(E.XW[w] - x, E.YW[w] - y * A) < 6.8) & (cov[w] > 0.5)).any()
            d.ellipse([(x - 8) * 3, (y * A - 8) * 3, (x + 8) * 3, (y * A + 8) * 3], outline=(255, 0, 0) if hit else (0, 160, 60))
            if hit:
                print("solid at", x, y, s_)
        im.save(os.path.join(out, "path.png"))
        print("path", t.path[-1], t.flips)
        for n, (y0, y1) in enumerate(((0, 150), (130, 280), (250, 400), (330, 470), (440, 600))):
            t.picture(f, 1.0, sx=4, crop=(0, y0, 320, y1)).save(os.path.join(out, "crop%d.png" % n))
