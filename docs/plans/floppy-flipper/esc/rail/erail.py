#!/usr/bin/env python3
"""ESCAPEMENT, where the ramp's rail and the siding become one: the original and six other ways to build it.

    python3 docs/plans/floppy-flipper/esc/rail/erail.py            # out/*.png, choose.html, sizes on the screen
    python3 .../erail.py --write timbers DIR                       # one option's escapement.json and .png, whole, in DIR

OPTIONS ONLY. The table's own painter (../../clockwork/tower/escapement.py) and card painter (../ecards.py) are imported
and run with this one part replaced; neither file and nothing they wrote is touched.

ONE GEOMETRY, THREE CARDS. geometry() gives each option as lines and outlines in true units (x, line * 1.2), from the
roads in layouts.json. paint() lays them on the VGA's plate with that painter's metals, strokes() on the CGA's and the
Hercules's with ecards.py's pens. The roads never move: only what they are laid on.

THE PALETTE DOES NOT MOVE EITHER. The wheels' colours are fitted to the pixels that show, so a sleeper more or less
would change every wheel on the table by a hair. The original's fits are kept and used again (Frozen), so an option
differs from the original inside its own box and nowhere else, and all moving colours are the same numbers.
"""
import base64
import contextlib
import io
import json
import math
import os
import sys
import zlib

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ecards as EC  # noqa: E402

S, E, TK, C, A, G = EC.S, EC.E, EC.TK, EC.S.C, EC.A, EC.G
rc = E.rc
OUT = os.path.join(HERE, "out")
BOX = (160, 236, 230, 336)                                 # all that any option may touch, world pixels
JY = EC.RJ[1]                                              # where the two roads are one, true units
SID = [("original", "As it is", "The original, for comparison."),
       ("timbers", "Long timbers", "Seven long sleepers lie across both roads and turn, evenly, from the ramp's angle to the points'. A brass nose where the inner wires meet."),
       ("wheel", "Long timbers over the wheel", "The same timbers, and in the floor under them a wheel that the owl's great wheel drives. It turns with the rest."),
       ("plate", "Copper plate", "The junction is one riveted sheet of copper, with the wires laid on it. Its lower lip is the siding's mouth."),
       ("branch", "The siding gives way", "The ramp's road runs through unbroken. The siding is a lesser road, in copper wire, and each of its sleepers starts where one of the ramp's ends."),
       ("quadrant", "The quadrant", "The two roads meet on a toothed wheel of blued iron, and the rod from the levers takes hold of its rim."),
       ("horn", "The horn", "There is one railway. The siding is a copper horn let into its side.")]
NAMES = [s[0] for s in SID]


# ================================================================= the roads, as lines
def line_(n, off):
    return np.array(EC.smooth(n, off))


UL, UR, SL = line_("up", -G), line_("up", G), line_("siding", -G)
at_y = lambda q, y: np.interp(-np.asarray(y, float), -q[:, 1], q[:, 0])        # noqa: E731  (all of them climb)


def outer(flare=5.5, soft=50.0):
    """The siding's right-hand wire: open at the mouth, and brought without a corner on to the ramp's by the points."""
    q = line_("siding", lambda s: G + flare * max(0.0, 1 - s / 13.0) ** 1.6)
    w = np.clip((q[:, 2] - soft) / (q[-1, 2] - soft), 0, 1)
    w = w * w * (3 - 2 * w)
    q[:, 0] = q[:, 0] * (1 - w) + at_y(UR, q[:, 1]) * w
    return q


SR = outer()
_k = np.argmin(np.hypot(SL[:, 0][:, None] - UR[:, 0], SL[:, 1][:, None] - UR[:, 1]) + 99 * (SL[:, 1][:, None] < 340), 0)
_d = np.hypot(SL[_k, 0] - UR[:, 0], SL[_k, 1] - UR[:, 1]) + 99 * (UR[:, 1] < 340)
NOSE = tuple(UR[_d.argmin(), :2])                                              # where the inner wires meet
U_FOOT, S_FOOT = EC.RL["up"][0], EC.RL["siding"][0]


def above(q, y):
    return [tuple(p[:2]) for p in q if p[1] <= y]


def below(q, y):
    return [tuple(p[:2]) for p in q if p[1] >= y]


def span(q, lo, hi):
    return [tuple(p[:2]) for p in q if lo <= p[1] <= hi]


def tie(yc, slope, left=None, right=None, over=0.9):
    """A sleeper through the middle of the bed at yc, falling `slope` a unit across, from wire to wire and a little past."""
    left, right = UL if left is None else left, SR if right is None else right
    xl, xr = at_y(left, yc), at_y(right, yc)
    xm = (xl + xr) / 2
    for _ in range(12):
        xl, xr = at_y(left, yc + slope * (xl - xm)), at_y(right, yc + slope * (xr - xm))
    k = over / math.hypot(1, slope)
    return ((xl - k, yc + slope * (xl - k - xm)), (xr + k, yc + slope * (xr + k - xm)))


def road_ties(n, s0, s1, pitch=9.0, over=0.9):
    """A road's own sleepers, as the original has them: 4.5, 13.5 ... from its foot."""
    d, a, b = EC.smooth(n, 0.0), EC.smooth(n, -G - over), EC.smooth(n, G + over)
    out, s = [], 4.5
    while s < s1:
        if s >= s0:
            i = min(range(len(d)), key=lambda k: abs(d[k][2] - s))
            out.append((a[i][:2], b[i][:2]))
        s += pitch
    return out


MOUTH = [(198.4, 378), (198.7, 391), (203, 394), (211, 392.5), (219, 387.5), (220.8, 381), (218.5, 373.5), (208, 374)]
FAN = [(374.7, -0.03), (365.5, -0.07), (356.2, -0.11), (347.0, -0.155), (337.8, -0.20), (328.6, -0.245), (319.6, -0.285)]


def geometry(name):
    """What an option is made of. wires, soft wires, ties: lines. sheets: (outline, kind). nose: an outline."""
    g = dict(wires=[], dull=[], ties=[], sheets=[], nose=None, studs=[], disc=None, mouth=MOUTH, foot=74.0)
    nose = [NOSE] + below(UR, NOSE[1])[::-1]
    nose = [NOSE] + sorted(span(UR, NOSE[1], 377), key=lambda p: p[1]) + sorted(span(SL, NOSE[1], 377), key=lambda p: -p[1])
    if name in ("timbers", "wheel"):
        g["ties"] = road_ties("up", 0, 72) + [tie(y, m) for y, m in FAN]
        g["wires"] = [UL, below(UR, NOSE[1] - 1), below(SL, NOSE[1] - 1), SR]
        g["nose"] = nose
    elif name == "plate":
        g["ties"] = road_ties("up", 0, 72)
        m = 5.4
        L, R = line_("up", -G - m), np.array(SR)
        R = R.copy()
        R[:, 0] += m
        top, bot = JY + 3.0, 377.0
        left = [p for p in L if top + 2 <= p[1] <= bot]
        right = [p for p in R if top - 1 <= p[1] <= 371]
        g["sheets"] = [([tuple(p[:2]) for p in left[::-1]][::-1] + [tuple(p[:2]) for p in right[::-1]] + [(221.6, 379), (220, 387.5), (211.5, 393), (203, 394.4), (199.2, 392), (198.4, 380), (196, 378.2)], "plate")]
        g["mouth"] = None
        g["wires"] = [UL, below(UR, NOSE[1] - 1), below(SL, NOSE[1] - 1), SR]
        g["nose"] = nose
        L2, R2 = line_("up", -G - 3.3), SR
        for y in (369, 358, 347, 336, 325):
            g["studs"].append((at_y(L2, y), y))
            g["studs"].append((at_y(R2, y - 4) + 3.6, y - 4))
    elif name == "branch":
        up = road_ties("up", 0, 136)
        g["ties"] = [t for t in up if t[0][1] > JY + 2]
        side = EC.smooth("siding", 0.0)
        g["low"] = []
        for a, b in g["ties"]:                             # each of the siding's begins where one of the ramp's ends
            x0, y0 = b
            if y0 > 377 or y0 < 330:
                continue
            i = min(range(len(side)), key=lambda k: abs(side[k][1] - y0))
            ux, uy = side[i][3] if len(side[i]) > 3 else 0, 0
            j = min(i + 6, len(side) - 1)
            ux, uy = side[j][0] - side[i - 6 if i > 5 else 0][0], side[j][1] - side[i - 6 if i > 5 else 0][1]
            q = math.hypot(ux, uy)
            nx, ny = -uy / q, ux / q
            t = np.arange(0, 40, 0.25)
            px, py = x0 + nx * t, y0 + ny * t
            hit = np.nonzero(px > at_y(SR, py))[0]
            if len(hit) and t[hit[0]] > 2.0:
                e = t[hit[0]] + 2.0
                g["low"].append(((x0 - 1.0 * nx, y0 - 1.0 * ny), (x0 + nx * e, y0 + ny * e)))
        g["wires"] = [UL, UR]
        g["dull2"] = [SR, below(SL, NOSE[1] + 1)]
    elif name == "quadrant":
        g["ties"] = road_ties("up", 0, 78)
        g["disc"] = (186.2, 338.5, 21.0)
        g["wires"] = [UL, below(UR, NOSE[1] - 1), below(SL, NOSE[1] - 1), SR]
        g["nose"] = nose
        t = [tie(y, m) for y, m in FAN[:1]]
        g["ties"] += t
    elif name == "horn":
        up = road_ties("up", 0, 136)
        g["ties"] = [t for t in up if t[0][1] > JY + 2]
        g["wires"] = [UL, below(UR, 352), above(UR, 326)]
        g["mouth"] = None
        inner = span(UR, 326, 372)                           # its throat is the ramp's own right-hand wire
        edge = [(at_y(SR, y) + 1.2, y) for y in np.arange(320, 366, 2.0)]
        g["horn"] = [tuple(p) for p in sorted(inner, key=lambda p: p[1])] + [(197.6, 384), (198.6, 391.5), (204, 393.6), (212, 391.0), (219.6, 385.0), (222.4, 377.0), (219.5, 370.5)] + edge[::-1]
    return g


# ============================================================================= the VGA
def third(N=None, turn=None):
    """The wheel under the timbers: of the great wheel's own cut, in mesh with it, on the side where the rails meet."""
    ow = S.wheel((254, 284), 32, 2.6, "brass", way=-1)
    return S.dress(ow.drive(N or WHEEL[0], turn or WHEEL[1], ramp="brass"))


SHADE = 0.62
BED = (0.4, 2)
SMALL = False                                              # draw it on the CGA and the Hercules too? It muddies the junction there: no
WHEEL = (20, 180.0)                                        # its teeth, and where it stands from the great wheel: degrees, 180 is left


@contextlib.contextmanager
def fitted(name):
    """The table's two painters with one option in the place of their own junction, and put back after."""
    keep = S.rail, S.siding_mouth, S.ticker, S.lip, EC.rail, EC.siding_mouth, EC.cut_away
    if name != "original":
        S.rail, S.siding_mouth = paint(name), lambda t: None
        floor, rail = strokes(name)
        EC.rail, EC.siding_mouth = rail, lambda: floor + chevrons()
    if name == "wheel":
        g, big = third(), {}

        def ticker(t, sl, d, gears, light, *a, **k):
            if gears[-1][0].c[0] == 254:                   # the hole behind the owl's side grows a third lobe, with a third wheel in it
                w = E.mwin(140, 236, 318, 362)
                f = np.full(E.XM.shape, 99.0, np.float32)
                f[sl] = d
                c = E.T(g.c)
                f = np.minimum(f, np.hypot(E.XM - c[0], E.YM - c[1]) - g.tip - 3.0)[w]
                big[id(d)] = (w, f)
                sl, d, gears = w, f, [(g, 0.48)] + gears
            return keep[2](t, sl, d, gears, light, *a, **k)

        def lip(t, sl, d, *a, **k):
            sl, d = big.get(id(d), (sl, d))
            return keep[3](t, sl, d, *a, **k)
        S.ticker, S.lip = ticker, lip

        def cut_away(gs, pad=2.8, extra=()):
            if SMALL and any(q.c[0] == 254 for q in gs):
                return keep[6](gs + [g], pad, extra) + EC.wheel(g)
            return keep[6](gs, pad, extra)
        EC.cut_away = cut_away
    try:
        yield
    finally:
        S.rail, S.siding_mouth, S.ticker, S.lip, EC.rail, EC.siding_mouth, EC.cut_away = keep


class Frozen:
    """The table's two fitters, kept from the original's run and used again on what an option shows."""
    def __init__(self, keep=None):
        self.keep, self.new, self.i = keep, [], 0
        self.crisp, self.pick = TK.crisp, S.pick

    def __enter__(self):
        TK.crisp, S.pick = self.wrap(self.crisp), self.wrap(self.pick)
        return self

    def __exit__(self, *a):
        TK.crisp, S.pick = self.crisp, self.pick

    def wrap(self, fn):
        def fit(P, n, *a, **k):
            rows = [q.tobytes() for q in np.asarray(P, np.float32)]
            if self.keep is None:
                lab, cen = fn(P, n, *a, **k)
                self.new.append((dict(zip(rows, lab.tolist())), np.array(cen)))
                return lab, cen
            was, cen = self.keep[self.i]                   # a pixel that shows what it showed keeps its colour; a new one takes the nearest
            self.i += 1
            q = lambda Z: E.oklab(np.asarray(Z, np.float32).reshape(-1, 3)).reshape(len(Z), -1)                  # noqa: E731
            U, V = q(P), q(cen)
            lab = ((U ** 2).sum(1)[:, None] - 2 * U @ V.T + (V ** 2).sum(1)[None]).argmin(1)
            return np.array([was.get(b, k_) for b, k_ in zip(rows, lab)]), cen
        return fit


def paint(name):
    """-> escapement.py's rail(), with the junction built another way."""
    def rail(t, L_):
        g = geometry(name)
        R, j = S.rail_lines(L_)
        X, Y = E.XM, E.YM
        f = {n: E.pline_stn(X, Y, R[n]) for n in ("up", "left", "right", "siding")}
        before = t.rgb.copy()
        dl, sl_, sdl = f["left"]
        dr, sr, sdr = f["right"]
        du, su, sdu = f["up"]
        dd, ss, sdd = f["siding"]
        lens = {n: sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(R[n], R[n][1:])) for n in R}
        ol, or_ = dl * sdl, dr * sdr
        cap = lambda s, n: (s > 0.02) & (s < lens[n] - 0.02)                                                      # noqa: E731
        lo = Y > j[1] + 0.5
        near = np.abs(X - 188) < 40
        over = np.zeros(X.shape, bool)
        w = E.mwin(BOX[0], 258, BOX[2], 384)                                 # the junction's own window
        Xw, Yw = X[w], Y[w]
        seg = lambda q: E.sd_pline(Xw, Yw, [tuple(p[:2]) for p in q])                                              # noqa: E731
        ties = [E.sd_seg(Xw, Yw, a, b) - 1.0 for a, b in g["ties"]]
        wires = [seg(q) - 1.05 for q in g["wires"]]
        dull = [seg(q) - 0.75 for q in g["dull"]] + [seg(q) - 0.95 for q in g.get("dull2", ())]
        low = [E.sd_seg(Xw, Yw, a, b) - 0.9 for a, b in g.get("low", ())]
        up_low = Yw > j[1] + 0.5

        # ---- shadows on the floor: the two roads above as they were, and below by what is there
        shw = np.zeros(X.shape, np.float32)
        for n in ("left", "right"):
            d, s, sd = f[n]
            m = cap(s, n) & ~(lo & near)
            wr = np.clip(1 - (np.abs(d - G) - 1.0) / 2.6, 0, 1) * m
            ti = np.clip(1 - (np.abs(np.mod(s, 9.0) - 4.5) - 0.9) / 1.6, 0, 1) * (d < G + 1) * 0.7 * m
            shw = np.maximum(shw, np.maximum(wr, ti))
        one = np.zeros(Xw.shape, np.float32)
        for d in wires + dull:
            one = np.maximum(one, np.clip(1 - d / 2.6, 0, 1))
        for d in ties + low:
            one = np.maximum(one, 0.7 * np.clip(1 - d / 1.6, 0, 1))
        for q in [s[0] for s in g["sheets"]] + ([g["horn"]] if g.get("horn") else []):
            one = np.maximum(one, np.clip(1 - E.sd_poly(Xw, Yw, q) / 2.6, 0, 1))
        if g["disc"]:
            cx, cy, r = g["disc"]
            one = np.maximum(one, np.clip(1 - (np.hypot(Xw - cx, Yw - cy) - r) / 2.6, 0, 1))
        d, s, sd = f["up"]                                 # below the mouth nothing changes, its shadow neither
        foot = np.maximum(np.clip(1 - (np.abs(d - G) - 1.0) / 2.6, 0, 1), np.clip(1 - (np.abs(np.mod(s, 9.0) - 4.5) - 0.9) / 1.6, 0, 1) * (d < G + 1) * 0.7) * cap(s, "up")
        shw[w] = np.maximum(shw[w], np.where(Yw > 397, foot[w], one * up_low))
        dark = S.slide(shw, 7, 12)
        t.paint(E.FULL, 0.62 * dark * (t.wall < 0.5), (0, 0, 0.015))
        if name == "wheel":                                # its arms are colours that move, and a shadow is not: where one falls they stay dark
            ww = (slice(w[0].start // 2, w[0].stop // 2), slice(w[1].start // 2, w[1].stop // 2))
            i, n = t.runs["train"]["start"], t.runs["train"]["n"]
            q = dark[w].reshape(dark[w].shape[0] // 2, 2, dark[w].shape[1] // 2, 2).mean((1, 3)) > SHADE
            q &= (t.lab[ww] >= i) & (t.lab[ww] < i + n)
            t.lab[ww][q] = 0
            t.rgb[w][E.scale_mask(q, 2, 2)] = (0.012, 0.010, 0.016)
            bed = up_low & (Xw > at_y(UL, Yw)) & (Xw < at_y(SR, Yw)) & (Yw < 374)                 # between the wires it is dimmer: the timbers come first
            c = E.T(third().c)
            t.paint(w, BED[0] * bed * (np.hypot(Xw - c[0], Yw - c[1]) < third().tip + 1), (0.005, 0.005, 0.012))
            yy, xx = np.mgrid[ww]
            q = bed[::2, ::2] & (t.lab[ww] >= i) & (t.lab[ww] < i + n) & ([xx < 0, (xx + yy) % 2 == 0, xx >= 0][BED[1]])
            t.lab[ww][q] = 0
            t.rgb[w][E.scale_mask(q, 2, 2)] = (0.012, 0.010, 0.016)

        def stroke(sl, d, ramp, top, m, bev=1.0, lo_=0.05, hide=True):
            t.paint(sl, E.aa(d - 0.75) * m, (0.02, 0.01, 0.01), cover=True)
            t.paint(sl, E.aa(d) * m, C.shade(d, bev, ramp, top, lo_), cover=True)
            if hide:
                over[sl] |= m & (d < 0.6)

        # ---- the siding's mouth, on the floor
        if g["mouth"]:
            mouth(t, w, E.sd_poly(Xw, Yw, g["mouth"]) - 1.0, Xw, Yw)
        # ---- sheets, the wheel, the horn: under the wires
        for q, kind in g["sheets"]:
            d = E.sd_poly(Xw, Yw, q) - 0.6
            m = up_low
            t.paint(w, E.aa(d - 0.9) * m, (0.02, 0.01, 0.01), cover=True)
            v = 0.29 + 0.17 * (np.minimum(du[w], np.where(Yw < 379, dd[w], 9)) < 2.0) + 0.03 * (t.n3[w] - 0.5) - 0.06 * E.smooth(376, 392, Yw)
            v = np.where((np.mod(Yw - 0.36 * Xw, 5.0) < 0.9) & (Yw > 379 - 0.15 * (Xw - 206)), v - 0.13, v)       # the lip is ribbed, as the ramp's is
            t.paint(w, E.aa(d) * m, C.shade(d, 1.6, "copper", np.clip(v, 0, 1)), cover=True)
            rim = (np.abs(d + 1.4) < 0.7) & (Yw > 380)
            t.paint(w, rim * 0.95, rc("brass", 0.74), cover=True)
            over[w] |= (d < 0.6) & m
        if g["disc"]:
            quadrant(t, w, g["disc"], Xw, Yw, over)
        # ---- sleepers: the roads above, then ours
        for n in ("left", "right"):
            d, s, sd = f[n]
            m = cap(s, n) & (d < G + 2.4) & ~(lo & near)
            if n == "right":
                m &= dl > G
            stroke(E.FULL, np.maximum(np.abs(np.mod(s, 9.0) - 4.5) - 1.0, d - G - 2.0), "copper", 0.42, m)
        if low:
            stroke(w, np.min(low, 0), "copper", 0.30, up_low, lo_=0.0)
            for d in dull:
                stroke(w, d, "copper", 0.80, up_low, 0.9, 0.2)
        if ties:
            d = np.where(Yw > 392, np.maximum(np.abs(np.mod(su[w], 9.0) - 4.5) - 1.0, du[w] - G - 2.0), np.min(ties, 0))      # (from there down, the original's to the pixel)
            stroke(w, d, "copper", 0.42, up_low & (Yw > JY + 1.5) & ((Yw <= 392) | (du[w] < G + 2.4) & cap(su[w], "up")))
        if g.get("horn"):
            horn(t, w, g, Xw, Yw, over, du[w] * sdu[w], dd[w] * sdd[w])
        if not low:
            for d in dull:
                stroke(w, d, "brass", 0.38, up_low, 0.8, 0.12)
        if g["nose"]:
            d = E.sd_poly(Xw, Yw, g["nose"]) - 1.0
            t.paint(w, E.aa(d - 0.75), (0.02, 0.01, 0.01), cover=True)
            t.paint(w, E.aa(d), rc("brass", 0.86), cover=True)
            over[w] |= d < 0.6
        # ---- the points' wires and the two roads above, as they were
        inL, inR = (dl < G - 0.2), (dr < G - 0.2)
        toe = Y < j[1] + 1
        bl0 = (np.abs(ol - G) - 1.5, (ol > 0) & inR & toe & (Y > 225 * A))
        bl1 = (np.abs(or_ + G) - 1.5, (or_ < 0) & inL & toe & (Y > 225 * A))
        for n, (o, d, s, other) in dict(left=(ol, dl, sl_, inR), right=(or_, dr, sr, inL)).items():
            for sg in (-1, 1):
                blade = other & toe & (Y > 225 * A)
                stroke(E.FULL, np.abs(o - sg * G) - 1.05, "brass", 0.86, cap(s, n) & ~blade & ~((Y > j[1] + 1) & near), 1.0, 0.2)
        stroke(w, np.where(Yw > 392, np.abs(du[w] - G) - 1.05, np.min(wires, 0)), "brass", 0.86, up_low & ((Yw <= 392) | cap(su[w], "up")), 1.0, 0.2)
        for x, y in g["studs"]:
            S.rivet(t, x, y / A, 1.25, "copper", k=1.12)
        if g["nose"]:
            S.rivet(t, NOSE[0] + 2.6, (NOSE[1] + 12.5) / A, 0.9, "copper", k=0.8)
        # ---- stanchions
        for n, at in (("left", (28, 62, 96, 128, 168, 208, 248, 288, 328, 352)), ("right", (60, 92, 128, 156, 190, 230, 268, 306, 344))):
            P = R[n]
            for s0 in at:
                if s0 > lens[n] - 12:
                    continue
                acc = 0
                for a, b in zip(P, P[1:]):
                    ln = math.hypot(b[0] - a[0], b[1] - a[1])
                    if acc + ln >= s0:
                        h = (s0 - acc) / ln
                        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
                        for sg in (-1, 1):
                            p = (a[0] + ux * h * ln - uy * sg * (G + 0.2), (a[1] + uy * h * ln + ux * sg * (G + 0.2)) / A)
                            if 9 < p[0] < 311 and not (s0 < 40 and abs(p[0] - 188) < 40 and p[1] * A > JY - 1):
                                S.rivet(t, p[0], p[1], 2.0, "copper")
                        break
                    acc += ln
        # ---- what a ball on the floor goes under: the original's rule
        ov = np.abs(t.rgb - before).max(-1) > 0
        reach = np.min([np.where(cap(su, "up"), du, 99), np.where(cap(ss, "siding"), dd - 4, 99), dl, dr], 0) < G + 2.6
        if g["disc"]:
            cx, cy, r = g["disc"]
            reach |= np.hypot(X - cx, Y - cy) < r + 1
        ov &= reach & over
        y = Y / A
        ov &= ~((np.abs(X - 191) < 20) & (y > 358)) & ~((y > 298) & (du > G + 2.2) & (X > 188) & (X < 226)) & ~((y > 468) & (X < 100)) & ~((X < 192) & (y < 54))
        mine = (np.abs(t.rgb[w] - before[w]).max(-1) > 0) & (t.cover[w] > 0.5)                                    # no shaft turns on top of what covers it
        ww = (slice(w[0].start // 2, w[0].stop // 2), slice(w[1].start // 2, w[1].stop // 2))
        t.lab[ww][mine.reshape(mine.shape[0] // 2, 2, mine.shape[1] // 2, 2).mean((1, 3)) > 0.5] = 0
        t.overhead = E.reduce2(np.repeat(ov[..., None], 1, 2).astype(np.float32))[..., 0] > 0.4
        t.railpix = E.reduce2(over[..., None].astype(np.float32))[..., 0] > 0.3
        t.blades, t.railf, t.railR = (bl0, bl1), f, R
    return rail


def mouth(t, w, d, X, Y):
    """A rounded bell of copper, squared to the siding, whose lip lies on the floor."""
    a = (X - 206) * 0.36 + (Y - 379) * 0.93
    t.paint(w, E.aa(d - 0.9), (0.01, 0.01, 0.02), cover=True)
    v = np.clip(0.44 - 0.012 * a - 0.12 * (np.mod(a, 5) < 0.9) - 0.007 * (X - 206), 0.05, 0.7)
    t.paint(w, E.aa(d), rc("copper", v), cover=True)
    t.paint(w, E.aa(np.abs(d + 1.2) - 0.65) * (a > -3), rc("brass", 0.76), cover=True)


def quadrant(t, w, disc, X, Y, over):
    """A toothed wheel of blued iron with a brass rim, and the pin the points' rod takes."""
    cx, cy, r = disc
    x, y = X - cx, Y - cy
    q, th = np.hypot(x, y), np.arctan2(y, x)
    n = 26
    u = np.abs((th * n / S.TAU) % 1.0 - 0.5) * S.TAU / n * q
    root = r - 3.4
    d = np.minimum(q - root, np.maximum(q - r, u - 1.55))
    t.paint(w, E.aa(d - 1.0), (0.01, 0.008, 0.01), cover=True)
    t.paint(w, E.aa(d), C.shade(d, 1.0, "brass", 0.56), cover=True)
    lit = -(x * 0.55 + y * 0.83) / r
    t.paint(w, E.aa(q - root + 2.2), (0.01, 0.008, 0.01), cover=True)
    v = 0.34 + 0.10 * lit - 0.16 * (np.abs(q - 11.5) < 0.6) + 0.10 * (np.abs(q - 12.8) < 0.6)
    t.paint(w, E.aa(q - root + 3.0), rc("iron", np.clip(v + 0.05, 0, 1)), cover=True)
    over[w] |= d < 0.6
    for a in (118, 152, -62, -22):                                          # it is screwed to its plate where no wire runs
        S.rivet(t, cx + 13.4 * math.cos(math.radians(a)), (cy + 13.4 * math.sin(math.radians(a))) / A, 1.3, "brass")
    S.rivet(t, cx + 0.3, cy / A, 2.9, "brass")
    S.rivet(t, 173.6, 322.5 / A, 1.9, "brass")                              # the pin the levers' rod has always reached to


def horn(t, w, g, X, Y, over, ou, od):
    """A round copper pipe that opens into the side of the ramp's road, two brass collars, and a bell on the floor."""
    d = E.sd_poly(X, Y, g["horn"]) - 0.8
    t.paint(w, E.aa(d - 0.9), (0.02, 0.01, 0.01), cover=True)
    # across the horn, 0 at the ramp's wire and 1 at its outer edge: a round pipe, lit from the upper left
    k = np.clip((ou - G) / np.maximum((ou - G) + np.maximum(G + 1.2 - od, 0.3), 1), 0, 1)
    v = 0.30 + 0.62 * np.exp(-((k - 0.42) / 0.20) ** 2) + 0.12 * np.exp(-((k - 0.92) / 0.08) ** 2) - 0.20 * E.smooth(0.65, 1.0, k)
    bell = E.smooth(372, 388, Y - 0.25 * (X - 206))
    v = v * (1 - 0.55 * bell) + 0.10 * bell
    t.paint(w, E.aa(d), rc("copper", np.clip(v, 0.03, 1)), cover=True)
    t.paint(w, E.aa(np.abs(d + 1.2) - 0.8) * (Y > 368), rc("brass", 0.84), cover=True)
    for yy in (368, 336):                                                   # two brass collars
        c = np.abs(Y - yy - (-0.30) * (X - 200)) - 1.2
        t.paint(w, E.aa(np.maximum(c - 0.7, d)), (0.02, 0.01, 0.01), cover=True)
        t.paint(w, E.aa(np.maximum(c, d)), rc("brass", np.clip(0.55 + 0.4 * np.exp(-((k - 0.42) / 0.25) ** 2), 0, 1)), cover=True)
    over[w] |= d < 0.6


def build(name, keep=None):
    """The whole table with one option in it. -> (canvas, plate, the fits)."""
    with fitted(name), contextlib.redirect_stdout(io.StringIO()), Frozen(keep) as fz:
        t, _ = S.build()
        idx = t.index()
    return t, idx, fz.new


# ================================================================ the CGA and the Hercules
_rail, _mouth = EC.rail, EC.siding_mouth
_far = lambda q: all(p[1] * A <= JY + 1 or abs(p[0] - 188) > 40 for p in q)    # noqa: E731
W_TOP, T_TOP = [q for q in EC.WIRES if _far(q)], [q for q in EC.TIES if _far(q)]
px = lambda q: [(p[0], p[1] / A) for p in q]                                   # noqa: E731


def _sid(q):
    """Is this one of ecards.py's black beds of the siding?"""
    b = q[0][1]
    return b[0] > 165 and b[2] < 216 and b[1] > 250 and any(abs(b[3] - (p[1] / A + (EC.G + 1.0) / A)) < 1e-6 for p in EC.RL["siding"][:-1])


def strokes(name):
    """-> (what lies on the floor, rail() for ecards.py): one option with that file's pens."""
    g = geometry(name)
    floor, bed, soft = [], [], []
    clip = lambda q: px(sorted(q, key=lambda p: -p[1])) if len(q) else q                                            # noqa: E731
    if g["mouth"]:
        q = px(g["mouth"])
        floor += [(EC.poly(q, 2.0), 0, 0), (EC.poly(q, 1.0), ("row", 0, 2), 0.25), (EC.line(px(MOUTH[1:-1]), 0.9), 3, 1)]
    for q, _ in g["sheets"]:
        p = EC.poly(px(q), 0.6)
        bed += [(EC.grow(p, 1.4), 0, 0), (p, ("row", 0, 2), 0.25), (EC.edge(p, 1.3), 2, 1), (EC.line(px([(199.2, 392), (203, 394.4), (211.5, 393), (220, 387.5), (221.6, 379)]), 0.9), 3, 1)]
        bed += [(EC.circ(x, y / A, 1.1), 3, 1) for x, y in g["studs"]]
    if g["disc"]:
        cx, cy, r = g["disc"]
        n = 26

        def teeth(X, Y):
            q, th = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx)
            return np.maximum(np.minimum(q - r + 3.2, np.maximum(q - r, np.abs((th * n / S.TAU) % 1.0 - 0.5) * S.TAU / n * q - 1.35)), r - 5.2 - q)
        b = (cx - r - 1, (cy - r - 1) / A, cx + r + 1, (cy + r + 1) / A)
        bed += [(EC.circ(cx, cy / A, r + 1.4), 0, 0), ((teeth, b), 2, 1), (EC.ring(cx, cy / A, 11.0, 12.0), 1, 0.25), (EC.circ(cx, cy / A, 2.4), 3, 1),
                (EC.circ(173.6, 322.5 / A, 1.9), 3, 1)]
    if g.get("horn"):
        q = EC.poly(px(g["horn"]), 0.8)
        mid = [((at_y(UR, y) + at_y(SR, y)) / 2 + (0.4 if y < 365 else 0), y) for y in range(334, 386, 4)]
        soft += [(EC.grow(q, 1.4), 0, 0), (q, ("chk", 0, 2), 0.5), (EC.line(px(mid), 1.15), 2, 1), (EC.edge(q, 1.1), 2, 1)]
        soft += [(EC.line(px([(197.6, 384), (198.6, 391.5), (204, 393.6), (212, 391.0), (219.6, 385.0), (222.4, 377.0), (219.5, 370.5)]), 1.0), 3, 1)]
        for a, b in (((196.4, 370.4), (217.4, 364.0)), ((189.4, 340.2), (197.2, 337.6))):
            soft += [(EC.line(px([a, b]), 1.9), 0, 0), (EC.line(px([a, b]), 0.9), 3, 1)]

    def rail(under=False):
        if under:                                          # the black it lies in; the siding's stops short of the mouth
            foot = [p for p in EC.RD["siding"] if p[2] > 9.0][::10]
            return [q for q in _rail(True) if not _sid(q)] + [(EC.line(q, EC.G + 1.0), 0, 0) for q in EC.chunks([(p[0], p[1] / A) for p in foot], 3)]
        s = bed + [(EC.line(t, 0.62), 2, 1) for t in T_TOP] + [(EC.line(px(t), 0.62), 2, 1) for t in g["ties"] if t[0][1] < 392] + [(EC.line(t, 0.62), 2, 1) for t in EC.TIES if t[0][1] * A >= 392 and abs(t[0][0] - 188) < 30]
        s += [(EC.line(px(t), 0.62), 2, 0.5) for t in g.get("low", ())]
        for w in g.get("dull2", ()):
            s += [(EC.line(q, 1.5), 0, 0) for q in EC.chunks(clip(w))] + [(EC.line(q, 0.7), 2, 1) for q in EC.chunks(clip(w))]
        s += soft
        ws = W_TOP + [clip(w) for w in g["wires"] if len(w)]

        s += [(EC.line(q, 1.75), 0, 0) for w in ws for q in EC.chunks(w)] + [(EC.line(q, 1.0), 3, 1) for w in ws for q in EC.chunks(w)]
        if g["nose"]:
            s += [(EC.poly(px(g["nose"]), 0.9), 3, 1)]
        return s
    return floor, rail


def chevrons():
    """The three that lead from the owl's claw to the mouth: as ecards.py has them."""
    return _mouth()[3:]


def small(name, card):
    """-> (plate, cover) of one small card with the option in it."""
    over = {}
    with fitted(name):
        a = EC.ground(card, over=over)
    return a, over["over"]


# ==================================================================== looking, and the page
TABLE = os.path.join(HERE, "..", "..", "clockwork", "tower", "out", "escapement.json")
BALL = os.path.join(HERE, "..", "ball", "out", "esc-ball-earthshine.json")
CROP = (188, 432)                                          # the lines the page and the pictures have
PATCH = (148, 230, 236, 340)                               # and what differs, with room round it
FIRST = ("original", "timbers", "wheel")                   # what the owner is asked about; the rest are behind a button


def b64(a):
    return base64.b64encode(zlib.compress(np.ascontiguousarray(a, np.uint8).tobytes(), 9)).decode()


def un64(s):
    return np.frombuffer(zlib.decompress(base64.b64decode(s)), np.uint8)


def unblob(s):
    """../../sim/build_web.py's blobs, which the ball's file has."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "sim"))
    from build_web import unpack
    return np.frombuffer(bytes(unpack(base64.b64decode(s["z"]), s["n"])), np.uint8)


class Plate:
    """The table's own file: its colours at a time, in a look, with the points one way or the other."""
    def __init__(self):
        with open(TABLE) as f:
            self.d = json.load(f)
        self.raw = lambda q: np.frombuffer(base64.b64decode(q), np.uint8).reshape(-1, 3)                        # noqa: E731
        self.idx = un64(self.d["idx"]).reshape(640, 320)
        with open(BALL) as f:
            self.ball = json.load(f)

    def pal(self, look="work", sec=0.3, way=0, zone="top"):
        d, raw = self.d, self.raw
        q = next(s for s in d["scenes"] if s["id"] == look)
        p = raw(d["pal"]).copy()
        art = raw(q["art"]) if q["art"] else p[:64]
        p[:64] = art
        if zone == "low":
            p[48:64] = raw(q["art_low"] or d["low_art"])
        for n in d["runs"]:
            if n["zone"] in (None, zone):
                v = q["runs"].get(n["name"], n)
                k = int(sec * 1000 / v["ms"]) % len(v["frames"]) if d["kinds"][n["name"]] == "cycle" else way if n["name"] == "points" else 0
                p[n["start"]:n["start"] + n["n"]] = raw(v["frames"][k])
        p[64:80] = self.ball["pal"]
        return p

    def screen(self, idx, over, top, look="work", sec=0.3, way=0, balls=()):
        """A 320 x 200 screen as rgb. balls: (x, line, riding, frame)."""
        a = idx.copy()
        fr = unblob(self.ball["frames"]).reshape(-1, 13, 16)
        for x, y, riding, k in balls:
            x0, y0 = int(round(x)) - 8, int(round(y)) - 6
            m = fr[k] != 255
            if not riding:
                m &= ~over[y0:y0 + 13, x0:x0 + 16]
            a[y0:y0 + 13, x0:x0 + 16][m] = 64 + fr[k][m]
        a = a[top:top + 200]
        return self.pal(look, sec, way)[a]


def tube(rgb, z):
    from PIL import Image
    return Image.fromarray(rgb).resize((rgb.shape[1] * z, int(round(rgb.shape[0] * z * 1.2))), Image.NEAREST)


def table_sheet(tb, got, names, path):
    """Every option a row; idle, points right, Mountain King, a ball on each road, one under: whole screens."""
    from PIL import Image, ImageDraw
    cols = [("points left", dict()), ("points right", dict(way=1)), ("Mountain King", dict(look="king")), ("from the ramp", dict(balls=((188.3, 312, True, 20),))),
            ("from the siding", dict(balls=((199.5, 299, True, 71),), way=1)), ("under it, on the floor", dict(balls=((203, 279, False, 40), (173, 296, False, 12))))]
    w, h = 640, 480
    o = Image.new("RGB", (len(cols) * (w + 8) + 8, len(names) * (h + 34) + 8), (24, 26, 32))
    d = ImageDraw.Draw(o)
    for i, (n, title, _) in enumerate(q for q in SID if q[0] in names):
        for k, (what, kw) in enumerate(cols):
            x, y = 8 + k * (w + 8), 28 + i * (h + 34)
            o.paste(tube(tb.screen(got[n][0], got[n][1], 212, **kw), 2), (x, y))
            d.text((x + 2, y - 18), "%s: %s" % (title, what), fill=(240, 226, 190), font_size=15)
    o.quantize(256, dither=0).save(os.path.join(OUT, path), optimize=True)


def crops(tb, got, cards):
    from PIL import Image, ImageDraw
    z, bx = 6, (152, 232, 232, 340)
    w, h = (bx[2] - bx[0]) * z, int((bx[3] - bx[1]) * z * 1.2)
    rows = [("VGA", lambda n: tube(tb.screen(got[n][0], got[n][1], 200)[bx[1] - 200:bx[3] - 200, bx[0]:bx[2]], z)),
            ("VGA, a ball from the siding, points right", lambda n: tube(tb.screen(got[n][0], got[n][1], 200, way=1, balls=((197.5, 295, True, 71),))[bx[1] - 200:bx[3] - 200, bx[0]:bx[2]], z)),
            ("CGA", lambda n: EC.look(EC.CGA, cards[n, "cga"][0][0][bx[1]:bx[3], bx[0]:bx[2]], z)),
            ("Hercules", lambda n: EC.look(EC.HERC, cards[n, "herc"][0][0][int(bx[1] * EC.HY):int(bx[3] * EC.HY), bx[0] * 2:bx[2] * 2], z))]
    for f, use in (("crops-vga.png", rows[:2]), ("crops-cards.png", rows[2:])):
        o = Image.new("RGB", (len(NAMES) * (w + 8) + 8, len(use) * (h + 30) + 8), (24, 26, 32))
        d = ImageDraw.Draw(o)
        for j, (what, fn) in enumerate(use):
            for i, (n, title, _) in enumerate(SID):
                x, y = 8 + i * (w + 8), 26 + j * (h + 30)
                o.paste(fn(n).resize((w, h), Image.NEAREST), (x, y))
                d.text((x + 2, y - 18), "%s: %s" % (title, what), fill=(240, 226, 190), font_size=15)
        o.quantize(256, dither=0).save(os.path.join(OUT, f), optimize=True)


def wheel_sheet(tb, got, cards, tried):
    """The wheel's four places in every look; the other sizes; and what it does to the two small cards."""
    from PIL import Image, ImageDraw
    z, b = 4, (136, 236, 232, 326)
    w, h = (b[2] - b[0]) * z, int((b[3] - b[1]) * z * 1.2)
    train = next(q for q in tb.d["runs"] if q["name"] == "train")
    cells = []
    for q in tb.d["scenes"]:
        ms = q["runs"].get("train", train)["ms"]
        cells.append([("%s, place %d" % (q["label"], k + 1), tube(tb.screen(*got["wheel"], 200, look=q["id"], sec=(k + 0.1) * ms / 1000)[b[1] - 200:b[3] - 200, b[0]:b[2]], z)) for k in range(4)])
    cut = lambda c, a: EC.look(EC.CARDS[c], a[int(b[1] * EC.CARDS[c].sy):int(b[3] * EC.CARDS[c].sy), b[0] * EC.CARDS[c].sx:b[2] * EC.CARDS[c].sx], z)                  # noqa: E731
    cells.append([("no wheel", tube(tb.screen(*got["timbers"], 200)[b[1] - 200:b[3] - 200, b[0]:b[2]], z))] + [
        (t, tube(tb.screen(*tried[k], 200)[b[1] - 200:b[3] - 200, b[0]:b[2]], z)) for t, k in (("16 teeth", 16), ("20 teeth: this one", 20), ("24 teeth", 24))])
    cells.append([(t, cut(c, a)) for t, c, a in (("CGA without: this one", "cga", cards["wheel", "cga"][0][0]), ("CGA with it", "cga", tried["cga"]),
                                                    ("Hercules without: this one", "herc", cards["wheel", "herc"][0][0]), ("Hercules with it", "herc", tried["herc"]))])
    o = Image.new("RGB", (4 * (w + 8) + 8, len(cells) * (h + 26) + 8), (24, 26, 32))
    d = ImageDraw.Draw(o)
    for i, row in enumerate(cells):
        for k, (t, im) in enumerate(row):
            o.paste(im.resize((w, h), Image.NEAREST), (8 + k * (w + 8), 24 + i * (h + 26)))
            d.text((10 + k * (w + 8), 5 + i * (h + 26)), t, fill=(240, 226, 190), font_size=15)
    o.quantize(256, dither=0).save(os.path.join(OUT, "wheel.png"), optimize=True)


def page(tb, got, cards, costs):
    x0, y0, x1, y1 = PATCH
    c0, c1 = CROP
    h0, h1 = int(c0 * EC.HY), int(c1 * EC.HY)
    p0, p1 = int(y0 * EC.HY), int(y1 * EC.HY)
    bits = lambda a: b64(np.packbits(np.asarray(a).astype(bool)))                                               # noqa: E731
    opts = [dict(id=n, title=t, text=x, first=n in FIRST, cost=costs[n], idx=b64(got[n][0][y0:y1, x0:x1]), over=bits(got[n][1][y0:y1, x0:x1]),
                 cga=[b64(cards[n, "cga"][0][k][y0:y1, x0:x1]) for k in (0, 1)], cover=bits(cards[n, "cga"][1][y0:y1, x0:x1]),
                 herc=[bits(cards[n, "herc"][0][k][p0:p1, x0 * 2:x1 * 2]) for k in (0, 1)], hover=bits(cards[n, "herc"][1][p0:p1, x0 * 2:x1 * 2])) for n, t, x in SID]
    looks = []
    for q in tb.d["scenes"]:
        runs = [dict(at=n["start"], n=n["n"], ms=(q["runs"].get(n["name"], n))["ms"], k=len(n["frames"]), f=b64(np.stack([tb.raw(f) for f in q["runs"].get(n["name"], n)["frames"]])),
                     **(dict(way=1) if n["name"] == "points" else {})) for n in tb.d["runs"] if n["zone"] in (None, "top") and (tb.d["kinds"][n["name"]] == "cycle" or n["name"] == "points")]
        looks.append(dict(id=q["id"], label=q["label"], pal=b64(tb.pal(q["id"], 0)), runs=runs))
    B_ = tb.ball
    road = {k: [[round(a, 2), round(b / A, 2)] for a, b in EC.RL[k]] for k in ("up", "siding", "left", "right")}
    data = dict(crop=CROP, patch=PATCH, hy=EC.HY, hrow=[h0, h1], hpatch=[p0, p1], idx=b64(got["original"][0][c0:c1]), over=bits(got["original"][1][c0:c1]),
                cga=b64(cards["original", "cga"][0][0][c0:c1]), cover=bits(cards["original", "cga"][1][c0:c1]), herc=bits(cards["original", "herc"][0][0][h0:h1]), hover=bits(cards["original", "herc"][1][h0:h1]),
                opts=opts, looks=looks, cgapal=[EC.pal(EC.CGA, m).tolist() for m in range(5)], road=road,
                ball=dict(poles=B_["poles"], start=B_["start"], vga=b64(unblob(B_["frames"])), cga=b64(unblob(B_["cga"]["frames"])), herc=b64(unblob(B_["herc"]["frames"]))))
    with open(os.path.join(HERE, "choose.src.html")) as f:
        src = f.read()
    assert src.count("/*DATA*/null") == 1
    with open(os.path.join(HERE, "choose.html"), "w") as f:
        f.write(src.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))


def _vga(a):
    t, idx, new = build(*a)
    return a[0], idx, np.array(t.overhead), new


def _card(a):
    card = EC.CARDS[a[1]]
    p, cov = small(a[0], card)
    q = EC.draw(p.copy(), card, EC.points(1))
    return a, ((p, q), cov)


def _tried(v):
    """The wheel at another size, or drawn on a small card: to look at, not to choose from."""
    global WHEEL, SMALL
    k, keep = v
    if isinstance(k, str):
        SMALL = True
        return k, small("wheel", EC.CARDS[k])[0]
    WHEEL = (k, WHEEL[1] if k != 24 else 184.0)
    _, i, o, _ = _vga(("wheel", keep))
    return k, (i, o)


def lz4(a):
    sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "..", "tools"))
    import os88lz
    return len(os88lz.compress(np.ascontiguousarray(a, np.uint8).tobytes(), os88lz.LZ4))


def main():
    from concurrent.futures import ProcessPoolExecutor
    os.makedirs(OUT, exist_ok=True)
    tb = Plate()
    _, idx, over, keep = _vga(("original", None))
    assert (idx == tb.idx).all(), "escapement.json is not what escapement.py paints: run that first"
    got = {"original": (idx, over)}
    with ProcessPoolExecutor(4) as pool:
        cs = pool.map(_card, [(n, c) for c in ("herc", "cga") for n in NAMES])
        for n, i, o, _ in pool.map(_vga, [(n, keep) for n in NAMES[1:]]):
            got[n] = (i, o)
        cards = dict(cs)
        tried = dict(pool.map(_tried, [(k, None if isinstance(k, str) else keep) for k in (16, 24, "cga", "herc")]))
        tried[20] = got["wheel"]
    z = lambda a: len(zlib.compress(np.ascontiguousarray(a, np.uint8).tobytes(), 9))                             # noqa: E731
    if os.environ.get("RAIL_KEEP"):                         # (for whoever is working on the sheets and the page)
        import pickle
        with open(os.environ["RAIL_KEEP"], "wb") as f:
            pickle.dump((got, cards, tried), f)
    base, costs = None, {}
    bx = (slice(236, 340), slice(148, 236))
    print("%-9s %8s %8s %8s %8s %8s %8s %8s %8s" % ("", "changed", "zlib-9", "LZ4", "cover", "in box", "CGA LZ4", "Herc LZ4", "train"))
    for n in NAMES:
        i, o = got[n]
        d = i != idx
        assert not d.any() or (np.argwhere(d).min(0) >= (BOX[1], 150 if n == "wheel" else BOX[0])).all() and (np.argwhere(d).max(0) < (BOX[3] + 1, BOX[2])).all(), (n, np.argwhere(d).min(0), np.argwhere(d).max(0))
        v = [int(d.sum()), z(i), lz4(i), int(o.sum()), int(o[bx].sum()), EC.lz4(EC.CGA, cards[n, "cga"][0][0]), EC.lz4(EC.HERC, cards[n, "herc"][0][0])]
        base = base or v
        costs[n] = dict(vga=v[2] - base[2], cga=v[5] - base[5], herc=v[6] - base[6], cover=v[4] - base[4])
        at = next(q for q in tb.d["runs"] if q["name"] == "train")
        v.append(int(((i >= at["start"]) & (i < at["start"] + at["n"])).sum()))
        costs[n]["train"] = v[7] - base[7]
        print("%-9s" % n, " ".join("%8d" % q for q in v), "  against the original:", costs[n])
    table_sheet(tb, got, FIRST, "options.png")
    table_sheet(tb, got, [n for n in NAMES if n not in FIRST], "options-others.png")
    wheel_sheet(tb, got, cards, tried)
    crops(tb, got, cards)
    page(tb, got, cards, costs)


def write(name, out):
    """escapement.json and .png as the table's own painter writes them, with the option in."""
    os.makedirs(out, exist_ok=True)
    keep = _vga(("original", None))[3]
    with fitted(name), Frozen(keep):
        t, _ = S.build()
        t.save(out)


if __name__ == "__main__":
    if "--write" in sys.argv:
        write(*sys.argv[sys.argv.index("--write") + 1:][:2])
    else:
        main()
