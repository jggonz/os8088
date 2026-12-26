#!/usr/bin/env python3
"""ESCAPEMENT's music box, five other ways: OPTIONS, not the table.

    python3 docs/plans/floppy-flipper/esc/box/boxes.py [KEY ...]     # out/KEY.json, KEY.npz (default: all)

../../clockwork/tower/escapement.py is imported and not changed: three of its painters (musicbox, barrel,
song_lamps) are replaced for one build, and the four walls of the box are left to the option. Everything
else is painted by the same code in the same order, so a plate differs from the table's only round the box.
BOXES.md says what each is and what it costs.

THE COLOURS. The box lies in lines 236 to 320, on screen with either end of the table, so it may use the 48
common art colours and the common moving ones, which are all taken: `barrel` has five and `songs` three, as
before. All five of `barrel` are ONE history seen at five times (PHASES): a pin, the shade behind it, then
brass. A pixel's index is its place in the turn, so the same five also ring the comb's teeth as a pin goes
by, and turn a wheel. What drives the box, and the wheels under it, are on the big wheels' own four.
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "clockwork", "tower"))
import escapement as M  # noqa: E402

E, TK, C, K, TAU, ASP = M.E, M.TK, M.C, M.K, M.TAU, M.ASP
rc, T, lines, slide, solid, rivet, bar = M.rc, M.T, M.lines, M.slide, M.solid, M.rivet, M.bar
LA, LB, H, W = M.LA, M.LB, M.H, M.W
OUT = os.path.join(HERE, "out")
NIGHT = (0.004, 0.004, 0.010)


# ------------------------------------------------------------------ the box's own plane --
def at(u, w):
    """A place on the box, u along it and w down it (true units), as (world x, line)."""
    a, b = u / LA, w / LB
    return (42 + 72 * a + 10 * b, 266 + (-25.2 * a + 56.4 * b) / ASP)


class Sheet:
    """A window of the master with the box's coordinates: put() paints where a mask is."""
    def __init__(self, t, pad=16, clip=True):
        self.t, self.sl = t, E.bwin(M.BOX, pad)
        self.X, self.Y = E.XM[self.sl], E.YM[self.sl]
        a, b = M.boxframe(self.sl)
        self.u, self.w = a * LA, b * LB
        self.d = E.sd_poly(self.X, self.Y, lines(M.BOX)) - 2.0         # the walls are 2 thick: this is what the ball meets
        self.on = self.d < 0 if clip else np.ones(self.d.shape, bool)

    def put(self, m, c, k=1.0, cover=True):
        m = m if m.dtype != bool else m.astype(np.float32)
        self.t.paint(self.sl, m * self.on * k, c, cover=cover)

    def fld(self, d, ramp, top, bevel=1.2, lo=0.05, hi=1.0, line=0.8, k=1.0):
        """A piece of metal from its field, in its dark line."""
        self.put(E.aa(d - line), NIGHT, k)
        self.put(E.aa(d), C.shade(d, bevel, ramp, top, lo, hi), k)

    def box(self, u0, w0, u1, w1, r=0.0):
        return E.sd_box(self.u, self.w, u0 + r, w0 + r, u1 - r, w1 - r) - r


def cast(t, S, by=(10, 15), soft=9.0, k=0.85, d=None):
    """The weight of a thing on the floor: a tight dark line where it stands, and the shadow it throws."""
    d = S.d if d is None else d
    out = d > -1
    t.paint(S.sl, k * np.clip(1 - slide(d, *by) / soft, 0, 1) * out, NIGHT)
    t.paint(S.sl, 0.9 * np.clip(1 - d / 2.6, 0, 1) * out, NIGHT)


def floor_back(t, S, d):
    """The slate as it was, where d < 0: for what an option takes away."""
    m = d < 0
    t.rgb[S.sl][m] = t.floor0[S.sl][m]
    w = _world(S.sl)
    t.lab[w][m[::2, ::2]] = 0
    t.cover[S.sl][m] = 0


def _world(sl):
    return (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))


def silk(S, u0, w0, u1, w1, sun, r_sun=5.4, stars=True, dark=1.0, rays=12.5, r=1.0, arch=None):
    """The lining: ruby silk in folds, a rising sun, two stars. All of it shaded from the edge it hangs under."""
    u, w = S.u, S.w
    d = arch if arch is not None else S.box(u0, w0, u1, w1, r)
    S.put(E.aa(d - 0.9), NIGHT)
    f = 0.40 + 0.24 * np.sin(u * 0.80 + 0.6 * np.sin(w * 0.45)) + 0.05 * np.sin(u * 2.3)
    f = f * (0.55 + 0.45 * np.clip(-d / 4.5, 0, 1)) * dark
    S.put(E.aa(d), rc("ruby", np.clip(f, 0, 0.78)))
    ox, oy = u - sun[0], w - sun[1]
    q, th = np.hypot(ox, oy), np.arctan2(oy, ox)
    n = 22
    ray = (np.abs(np.mod(th * n / TAU, 1) - 0.5) < np.interp(q, [r_sun, rays + 3], [0.40, 0.08])) & (q < rays + 3 * (np.mod(np.floor(th * n / TAU), 2) == 0)) & (q > r_sun + 0.8)
    S.put(ray & (d < -0.6), rc("brass", np.clip(0.80 - 0.018 * q, 0, 1)))
    S.put((q < r_sun + 0.8) & (d < -0.3), rc("brass", 0.18))
    S.put((q < r_sun) & (d < -0.3), rc("brass", np.clip(0.80 - 0.055 * (ox + oy + r_sun * 0.4), 0.2, 0.97)))
    if stars:
        for su in (u0 + 8.5, u1 - 8.5):
            s_ = np.hypot(u - su, w - (w0 + w1) / 2 + 1.2)
            m = s_ < 1.8 + 2.3 * np.abs(np.cos(2.5 * np.arctan2(w - (w0 + w1) / 2 + 1.2, u - su))) ** 3
            S.put(m & (d < -0.6), rc("brass", 0.78))
    return d


def drum(t, S, u0, u1, bc, r, pitch=2.6, ends="copper", spindle=(6, 70)):
    """The barrel, lying along u: turned brass, two end plates and an arbor. Its pins are works()."""
    u, w = S.u, S.w
    z = np.clip((w - bc) / r, -1, 1)
    d = S.box(u0, bc - r, u1, bc + r)
    S.put(np.clip(1 - (S.box(u0, bc - r + 3, u1 + 1, bc + r + 4)) / 3, 0, 1), NIGHT, 0.8)
    a = S.box(spindle[0], bc - 1.4, spindle[1], bc + 1.4)
    S.put(E.aa(a - 0.8), NIGHT)
    S.put(E.aa(a), rc("wall", np.clip(0.66 - 0.32 * (w - bc), 0.05, 0.95)))
    v = 0.46 - 0.34 * z - 0.20 * z ** 2 + 0.30 * np.exp(-((z + 0.45) / 0.15) ** 2) + 0.03 * np.sin(u * 2.4)
    S.put(E.aa(d - 0.8), NIGHT)
    S.put(E.aa(d), rc("brass", np.clip(v, 0.04, 0.96)))
    for e in (u0 - 0.6, u1 + 0.6):
        p = S.box(e - 1.4, bc - r - 1.4, e + 1.4, bc + r + 1.4)
        zz = np.clip((w - bc) / (r + 1.4), -1, 1)
        S.put(E.aa(p - 0.7), NIGHT)
        S.put(E.aa(p), rc(ends, np.clip(0.50 - 0.40 * zz - 0.16 * zz ** 2 + 0.36 * np.exp(-((zz + 0.45) / 0.16) ** 2), 0.05, 1)))
    t.works = dict(u0=u0, u1=u1, bc=bc, r=r, pitch=pitch)


def comb(t, S, w0, w1, u0=None, u1=None, base=3.4, long_=0.0):
    """The comb: one tooth for each ring of pins, longer to the bass, ground from one plate of steel."""
    q = t.works
    u0, u1 = q["u0"] + 1.6 if u0 is None else u0, q["u1"] - 1.4 if u1 is None else u1
    u, w = S.u, S.w
    f = np.clip((u - u0) / (u1 - u0), 0, 1)
    tip = w0 + long_ * f
    on = (u > u0) & (u < u1)
    S.put((on & (w > tip - 0.9) & (w < w1 + 0.8)), NIGHT)
    cu = np.mod(u - u0, q["pitch"])
    S.put(on & (w > tip) & (w < w1) & (cu < q["pitch"] * 0.62), rc("wall", np.clip(0.66 - 0.045 * (w - tip) - 0.12 * (cu > q["pitch"] * 0.4), 0.05, 0.9)))
    b = S.box(u0 - 1.2, w1 - base, u1 + 1.2, w1 + 0.4)
    S.put(E.aa(b), rc("wall", np.clip(0.60 - 0.12 * (w - w1 + base), 0.05, 0.9)))
    for k in range(3):
        c = u0 + (u1 - u0) * (0.12 + 0.38 * k)
        S.put(np.hypot(u - c, w - w1 + base / 2) < 1.0, rc("blue", 0.35))
    q.update(cu0=u0, cu1=u1, tip=w0, long_=long_)


BODY, SHADE = 0.44, 0.08


def works(t, gears=(), sprocket=None):
    """The moving part. An index is a place in the turn: pin at 0, its shade at 1, brass at 2 to 4. The run is the
    table's own `barrel`: five colours, five frames, 150 ms; it stands still when no song plays."""
    q = t.works
    prof = [tuple(255 * c) for c in (rc("brass", 1.0), rc("brass", SHADE), rc("brass", BODY - 0.05), rc("brass", BODY), rc("brass", BODY + 0.04))]
    i = t.run("barrel", 5, [[prof[(p + f) % 5] for p in range(5)] for f in range(5)], 150)
    w_ = (slice(236, 322), slice(36, 160))
    X, Y = E.XW[w_], E.YW[w_]
    a, b = M.boxframe((slice(236, 322), slice(36, 160)), "w")
    u, w = a * LA, b * LB
    z = np.clip((w - q["bc"]) / q["r"], -1, 1)
    phi = np.arcsin(z)
    col = np.clip(np.floor((u - q["u0"] - 1.6) / q["pitch"]).astype(int), 0, 63)
    first = np.random.default_rng(12).integers(0, 5, 64)
    sung = np.random.default_rng(29).random(64) < 0.66                    # not every ring has a pin on this side
    turn = 1.45 * 5 / math.pi                                             # places a radian: a ring's pins stand a little under half a turn apart
    place = np.floor(phi * turn).astype(int)
    m = (u > q["u0"] + 1.6) & (u < q["u1"] - 1.4) & (np.abs(z) < 0.9) & (np.mod(u - q["u0"] - 1.6, q["pitch"]) < q["pitch"] * 0.50) & sung[col]
    lab = np.zeros(X.shape, int)
    lab[m] = i + np.mod(first[col] - place, 5)[m]
    # a tooth rings when its pin comes to it
    f = np.clip((u - q["cu0"]) / (q["cu1"] - q["cu0"]), 0, 1)
    tip = q["tip"] + q["long_"] * f
    last = int(math.floor(0.95 * math.pi / 2 * turn)) + 1
    r = (u > q["cu0"]) & (u < q["cu1"]) & (w > tip) & (w < tip + 1.7) & (np.mod(u - q["cu0"], q["pitch"]) < q["pitch"] * 0.62) & sung[col]
    lab[r] = i + np.mod(first[col] - last, 5)[r]
    for (gu, gw, gr, half) in gears:                                      # a wheel seen on its edge
        zz = (w - gw) / gr
        g = (np.abs(u - gu) < half) & (np.abs(zz) < 1)
        lab[g] = i + np.mod(-np.floor(np.arcsin(np.clip(zz, -1, 1)) * 3.2 * 5 / math.pi).astype(int), 5)[g]
    free = t.lab[w_] == 0
    free &= ~t.overhead[w_] if t.overhead is not None else True
    v = t.lab[w_]
    v[(lab > 0) & free] = lab[(lab > 0) & free]


def lamps(t, places, r=7.2, bez=1.4, ramp="wall"):
    """The three songs' lamps, the table's own pictures, where this option has them."""
    i = t.lamprun("songs", 3, [(255, 206, 90), (255, 84, 62), (96, 224, 160)], [(56, 38, 16), (56, 14, 18), (14, 48, 44)],
                  [[1, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1], [0, 0, 1]], 420)
    for k, c in enumerate(places):
        w = E.bwin([c], 11, "w")
        x, y = E.XW[w] - c[0], E.YW[w] - c[1] * ASP
        M.insert(t, w, np.hypot(x, y) - r, i + k, bez, ramp)
        if k == 0:
            m = (np.abs(np.hypot(x, y) - 4.6) < 0.6) | ((np.abs(x) < 0.6) & (y < 0.5) & (y > -3.6)) | ((np.abs(y) < 0.7) & (x > 0) & (x < 3.0))
        elif k == 1:
            m = (np.abs(y - 2.6) < 1.1) & (np.abs(x) < 4.2) | ((y < 1.6) & (y > -3.8 + 2.4 * np.abs(np.mod(x + 5.2, 3.4) - 1.7)) & (np.abs(x) < 4.4))
        else:
            q = (x + y) / 1.414, (x - y) / 1.414
            m = (np.abs(q[0]) < 2.9 * np.sqrt(np.clip(1 - (q[1] / 5.0) ** 2, 0, 1))) & (np.abs(q[0]) > 0.45) | ((np.abs(q[0]) < 0.5) & (q[1] < -4) & (q[1] > -6))
        t.lab[w][m] = 0
        t.stamp(w[1].start, w[0].start, m, (0.02, 0.012, 0.015), cover=True)


OLD = ((72, 317.5), (96, 310.5), (119.5, 303.5))                         # where the table has them


def sole_edge(t, S, d, tone="iron", k=0.8):
    """The lamplight along the edge of a flush plate, over whatever shadow lies on it."""
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
    t.paint(S.sl, k * E.aa(np.abs(d + 0.7) - 0.6) * (S.d > 1.2), rc(tone, np.clip(0.62 + 0.22 * lit, 0, 1)))


def flush_iron(t, S, d, edge=True, v=0.36, tone="iron"):
    """An iron plate let into the slate, flush with it: the slate is cut to it, with a joint of shade."""
    out = S.d > -0.5
    t.paint(S.sl, E.aa(d - 1.1) * out, NIGHT)
    val = v + 0.5 * C.perlage(S.X, S.Y, 6.5) + 0.05 * (t.n3[S.sl] - 0.5)
    t.paint(S.sl, E.aa(d) * out, rc(tone, np.clip(val, 0, 1)))
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)
    if edge:
        t.paint(S.sl, E.aa(np.abs(d + 0.7) - 0.55) * out, rc(tone, np.clip(0.68 + 0.26 * lit, 0, 1)))


def bolt(t, u, w, r=2.1, ramp="iron"):
    x, y = at(u, w)
    s2 = E.bwin([(x, y)], r + 4)
    q = np.hypot(E.XM[s2] - x, E.YM[s2] - y * ASP)
    t.paint(s2, E.aa(q - r - 1.3), NIGHT)
    rivet(t, x, y, r, ramp, cover=False, k=0.95)


# ======================================================================= A  SEATED ==
def a_box(t):
    """The same box, seated: an iron sole let into the slate, its lamps in the same casting, a gland for its shaft."""
    S = Sheet(t, 26)
    u, w, X, Y, d = S.u, S.w, S.X, S.Y, S.d
    # the sole: flush, chamfered, and one piece with an apron that holds the lamps
    q = np.maximum(np.abs(u - LA / 2) - LA / 2 - 7.5, np.abs(w - LB / 2) - LB / 2 - 7.5)
    q = np.maximum(q, (np.abs(u - LA / 2) + np.abs(w - LB / 2)) * 0.7071 - (LA / 2 + LB / 2 + 6.0) * 0.7071 - 1.0)
    ap = E.sd_pline(X, Y, lines([(70, 317.0), (96, 310.0), (119.5, 303.2)])) - 11.4
    sole = np.minimum(q, ap)
    flush_iron(t, S, sole, v=0.47)
    cast(t, S, (9, 13), 8.0, 0.74)
    sole_edge(t, S, sole)
    for uu, ww in ((-4.6, -1.5), (-4.6, 27), (-4.6, LB + 1.5), (LA + 4.8, -1.5), (24, -4.8), (54, -4.8), (LA + 4.8, 48)):
        bolt(t, uu, ww, 1.8, "brass")
    # the case: old bronze over oak. Bright only where the lamp catches an edge
    S.put(E.aa(d - 0.2), NIGHT)
    S.put(E.aa(d), C.shade(d, 1.7, "brass", 0.30 + 0.06 * (t.n3[S.sl] - 0.5), 0.02, 0.66))
    inn = d + 4.2
    S.put(E.aa(np.abs(inn) - 0.5), NIGHT)
    S.put(E.aa(inn + 0.5), M.oak(t, X, Y, u, w, 0.42, S.sl))
    silk(S, 4.2, 3.6, LA - 4.2, 18.0, (LA / 2, 17.0))
    S.put(np.abs(w - 20.2) < 0.9, rc("brass", 0.42))
    for k in range(5):
        S.put((np.abs(w - 20.2) < 1.3) & (np.abs(u - 12 - 13 * k) < 2.4), rc("brass", 0.62 - 0.12 * (w - 20.2)))
    well = S.box(4.0, 22.4, LA - 4.0, 44.6, 0.6)
    S.put(E.aa(well - 0.6), NIGHT)
    S.put(E.aa(well), rc("brass", np.clip(0.17 + 0.05 * np.sin(u * 2.2) * np.sin(w * 1.9) + 0.006 * (w - 24) * 1.0, 0, 1)))
    S.put(np.clip(1 - (w - 22.4) / 5.0, 0, 1) * (well < 0), NIGHT, 0.75)
    S.put(np.clip(1 - (u - 4.0) / 4.0, 0, 1) * (well < 0), NIGHT, 0.6)
    drum(t, S, 13.0, 61.0, 31.6, 6.7)
    comb(t, S, 39.2, 45.0)
    S.fld(S.box(65.2, 23.6, 70.4, 39.6, 0.5), "brass", 0.24, 0.9)
    # the front: walnut, one line of inlay
    fr = w > 46.4
    S.put(fr & (inn < 0), M.oak(t, X, Y, u, w, 0.44 - 0.012 * (w - 46.4), S.sl))
    S.put((np.abs(w - 46.6) < 0.7) & (inn < 0), NIGHT)
    S.put((np.abs(E.sd_box(u, w, 8, 49.8, LA - 8, 54.4)) < 0.40) & (inn < 0), rc("brass", 0.50))
    for k in range(-2, 3):
        e = np.abs(u - LA / 2 - 11 * k) * 0.62 + np.abs(w - 52.1)
        S.put((e < 2.1) & (inn < 0), rc("ruby" if k % 2 == 0 else "brass", 0.62))
    for cx, cy in ((0, 0), (LA, 0), (0, LB), (LA, LB)):
        k = np.abs(u - cx) + np.abs(w - cy)
        S.put((k < 9.6) & (d < -0.4), NIGHT)
        S.put((k < 8.6) & (d < -0.4), rc("brass", np.clip(0.52 - 0.02 * k - 0.004 * (u + w - 60), 0, 1)))
        S.put(np.hypot(u - cx - (2.4 if cx == 0 else -2.4), w - cy - (2.4 if cy == 0 else -2.4)) < 1.1, rc("brass", 0.92))
    # the gland the drive comes in by
    S.on[:] = True
    gx, gy = at(LA + 2.4, 35.5)
    g = E.sd_box((X - gx) * 0.985 + (Y - gy * ASP) * 0.17, -(X - gx) * 0.17 + (Y - gy * ASP) * 0.985, -2.0, -6.0, 2.2, 6.0) - 0.6
    S.fld(g, "copper", 0.44, 1.2)


# ========================================================================= B  SUNK ==
def b_box(t):
    """Under the floor: the slate is cut and kerbed, and the box is DOWN THERE, on two pedestals over the tower's own
    wheels, which go round on both sides of it. Its lid leans back against the pit's far wall."""
    S = Sheet(t, 26)
    u, w, X, Y, d = S.u, S.w, S.X, S.Y, S.d
    # lugs, one casting with the kerb, that hold the lamps: flush
    lug = np.min([E.sd_seg(X, Y, T(p), T(at(p2, LB - 2))) - 10.6 for p, p2 in zip(OLD, (21, 47, 71))], 0)
    flush_iron(t, S, lug, v=0.45)
    cast(t, S, (5, 7), 5.0, 0.6)
    sole_edge(t, S, lug)
    # the kerb: iron, raised, its outer edge what the ball meets
    S.put(E.aa(d - 0.2), NIGHT)
    S.put(E.aa(d), C.shade(d, 1.7, "iron", 0.55 + 0.35 * C.perlage(X, Y, 6), 0.05, 1.0))
    pit = d + 4.6
    S.put(E.aa(pit), NIGHT)
    clip = S.on.copy()
    S.on = pit < 0
    # the bottom: wheels, as under the rest of the floor
    fl = np.maximum(pit, 10.0 - w)
    big = M.wheel(at(17.5, 49.0), 16, 2.6, "brass", way=1)
    two = M.dress(big.drive(16, math.degrees(math.atan2(-25.2, 72.0)) + 1.5, ramp="brass"))
    top_ = M.wheel(at(75, 22), 12, 2.6, "copper", way=1)
    M.ticker(t, S.sl, fl, [(top_, 0.6), (two, 0.6), (big, 0.6)], 0.52)
    t.paint(S.sl, 0.55 * np.clip(1 - (w - 10) / 6.0, 0, 1) * (fl < 0), NIGHT)
    # the far wall of the pit: the floor's own thickness, in iron and slate, dark
    face = w < 10.4
    S.put(face, rc("iron", np.clip(0.30 - 0.018 * w + 0.10 * (np.mod(u, 14) > 0.9), 0, 1)))
    S.put(np.clip(1 - (w - 3) / 4.5, 0, 1), NIGHT, 0.75)
    side = np.clip((u - (LA - 7.4)) / 0.6, 0, 1)
    S.put(side, rc("iron", np.clip(0.26 - 0.003 * w, 0, 1)))
    # what the box throws on the wheels
    S.put(np.clip(1 - S.box(15, 20, 65, 43.5) / 5, 0, 1), NIGHT, 0.70)
    # the lid, thrown back
    S.put(np.clip(1 - S.box(11, 7, 68, 21) / 4, 0, 1), NIGHT, 0.7)
    S.fld(S.box(9.0, 4.4, 67.0, 19.6, 0.8), "brass", 0.36, 1.3, 0.03, 0.76)
    silk(S, 11.0, 6.2, 65.0, 17.8, (38.0, 17.4), r_sun=5.0, rays=10.5, r=0.4)
    # the tray, on its pedestals
    for c in (13.4, 63.4):
        S.fld(S.box(c - 3.0, 20.6, c + 3.0, 44.4, 0.8), "iron", 0.60, 1.4)
        S.put(np.hypot(u - c, w - 42.2) < 1.2, rc("brass", 0.66))
    drum(t, S, 17.0, 60.0, 27.4, 6.6, spindle=(10, LA))
    comb(t, S, 34.8, 40.6, base=3.0)
    S.put(np.clip(1 + (pit + 3.0) / 3.0, 0, 1) * (u < 9), NIGHT, 0.5)
    S.on = clip
    # light on the kerb's near inner edge, and its bolts
    S.put((np.abs(pit - 0.5) < 0.45) & ((w > LB - 7) | (u > LA - 7)), rc("iron", 0.98))
    for uu, ww in ((1.0, 1.0), (LA / 2, 0.5), (LA - 1.0, 1.0), (1.0, LB - 1.0), (LA / 2, LB - 0.5), (LA - 1.0, LB - 1.0)):
        x, y = at(uu, ww)
        rivet(t, x, y, 1.5, "brass", k=0.8)
    t.rich.append((40, 244, 130, 318))


# ====================================================================== C  CABINET ==
HT = 18.5                                                                 # how tall its front stands, true units
FRONT = ((66.6, 302.0), (88.0, 295.3), (109.4, 288.8))


def c_box(t):
    """A cabinet, seen a little from above: an open top, a front, a sliver of its left side. The song lamps are the
    stops in its front, and two iron straps hold it to the floor."""
    S = Sheet(t, 24)
    u, w, X, Y, d = S.u, S.w, S.X, S.Y, S.d
    A_, B_, C_, D_ = (T(p) for p in M.BOX)
    Cu, Du = (C_[0], C_[1] - HT), (D_[0], D_[1] - HT)
    # tabs of the straps on the floor, flush
    for f in (0.335, 0.665):
        x0, y0 = 52 + 72 * f, (314 - 22 * f) * ASP
        tab = E.sd_box(X, Y, x0 - 4.2, y0 - 2, x0 + 4.2, y0 + 10.5) - 0.8
        t.paint(S.sl, 0.7 * np.clip(1 - slide(tab, 3, 4) / 3, 0, 1) * (d > 0), NIGHT)
        t.paint(S.sl, E.aa(tab - 0.9) * (d > 0), NIGHT)
        t.paint(S.sl, E.aa(tab) * (d > 0), C.shade(tab, 1.1, "iron", 0.74))
    cast(t, S, (13, 14), 11.0, 0.80)
    for f in (0.335, 0.665):
        rivet(t, 52 + 72 * f, 314 - 22 * f + 5.6, 1.8, "iron", cover=False)
    S.put(E.aa(d), NIGHT)
    top = E.sd_poly(X, Y, [A_, B_, Cu, Du]) - 1.6
    front = E.sd_poly(X, Y, [Du, Cu, C_, D_]) - 1.4
    side = E.sd_poly(X, Y, [A_, Du, D_]) - 1.6
    s = (X - 52) / 72.0                                                   # along the front
    h = Y - (314 * ASP - 26.4 * s)                                        # above its foot: negative
    grain = M.oak(t, X, Y, X * 0.94 - Y * 0.34, h, 0.40 - 0.012 * (h + HT), S.sl)
    S.put(E.aa(side), M.oak(t, X, Y, Y, X, 0.16, S.sl))
    S.put(E.aa(front), grain)
    S.put((front < 0) & (h > -3.4), M.oak(t, X, Y, X, h, 0.24, S.sl))                         # the plinth
    S.put((front < 0) & (np.abs(h + 3.6) < 0.5), NIGHT)
    S.put((front < 0) & (np.abs(h + 2.8) < 0.45), rc("oak", 0.85))
    S.put((front < 0) & (h < -HT + 2.4), rc("oak", 0.95))                                      # the lit lip of the top
    S.put((front < 0) & (np.abs(h + HT - 2.9) < 0.5), NIGHT)
    # the open top
    S.put(E.aa(top), M.oak(t, X, Y, u, w, 0.74, S.sl))
    inn = top + 3.4
    S.put(E.aa(np.abs(top + 1.0) - 0.45), rc("brass", 0.52))
    S.put(E.aa(inn - 0.5), NIGHT)
    keep = S.on.copy()
    S.on = keep & (inn < 0)
    wm = 57.3 - HT * 0.985                                                 # w of the open top's near edge
    silk(S, 1.4, 1.6, LA - 1.4, 14.6, (LA / 2, 14.0), r_sun=4.8, rays=10.5, r=0.2)
    S.put(np.abs(w - 15.4) < 0.8, rc("brass", 0.46))
    S.put(w > 16.2, rc("brass", np.clip(0.13 + 0.04 * np.sin(u * 2.2) * np.sin(w * 1.9), 0, 1)))
    S.put(np.clip(1 - (w - 16.2) / 4.0, 0, 1) * (w > 16.2), NIGHT, 0.7)
    S.put(np.clip(1 - (u - 1.8) / 5.0, 0, 1) * (w > 16.2), NIGHT, 0.7)
    drum(t, S, 13.0, 62.0, 23.4, 5.9)
    comb(t, S, 30.2, wm - 2.4, base=2.6)
    S.on = keep
    # straps, down the front
    for f in (0.335, 0.665):
        x0 = 52 + 72 * f
        st = np.maximum(np.abs(X - x0) - 2.6, front + 0.2)
        S.put(E.aa(st - 0.9), NIGHT)
        S.put(E.aa(st), rc("iron", np.clip(0.60 - 0.10 * (X - x0), 0, 1)))
        for hh in (-HT + 3.0, -3.0):
            rivet(t, x0, (314 * ASP - 26.4 * f + hh) / ASP, 1.2, "iron")
    for q in (np.abs(front + 0.6) - 0.45,):
        S.put(E.aa(q) * (h > -HT + 1), rc("brass", 0.38))
    S.on[:] = True
    gx, gy = at(LA + 1.6, 33.0)
    S.fld(np.hypot((X - gx) * 1.6, Y - gy * ASP) - 5.4, "copper", 0.46, 1.3)


# ===================================================================== D  MOVEMENT ==
def d_box(t):
    """No cabinet. The barrel and its comb are an organ of the tower, on a cast bed bolted to the floor; the drive
    comes straight on to its arbor, and all that is left of the lid is a ruby sun rising behind the drum."""
    S = Sheet(t, 26)
    u, w, X, Y, d = S.u, S.w, S.X, S.Y, S.d
    # speaking pipes from the comb to the lamps, in the floor
    for p, uu in zip(OLD, (19, 45, 70)):
        q = E.sd_seg(X, Y, T(at(uu, LB - 3)), T(p)) - 2.2
        t.paint(S.sl, E.aa(q - 1.0), NIGHT)
        t.paint(S.sl, E.aa(q), C.shade(q, 1.8, "copper", 0.36, 0.0, 0.7))
    cast(t, S, (9, 13), 9.0, 0.88)
    # the bed: iron, cut away to the wheels below
    S.put(E.aa(d - 0.2), NIGHT)
    S.put(E.aa(d), C.shade(d, 1.8, "iron", 0.52 + 0.35 * C.perlage(X, Y, 6), 0.04, 1.0))
    hole = S.box(3.6, 3.4, LA - 3.6, LB - 3.4, 3.4)
    keep = S.on.copy()
    S.put(E.aa(hole - 1.1), rc("iron", 0.30))
    S.put(E.aa(hole - 0.2), NIGHT)
    S.on = keep & (hole < 0)
    big = M.wheel(at(70, 12), 20, 2.6, "brass", way=-1)
    two = M.wheel(at(4, 14), 20, 2.6, "brass", way=1)
    low = M.wheel(at(6, 56), 16, 2.6, "copper", way=-1)
    M.ticker(t, S.sl, hole, [(low, 0.6), (two, 0.6), (big, 0.6)], 0.5)
    # the ruby sun
    ox, oy = u - LA / 2, w - 26
    q, th = np.hypot(ox, oy), np.arctan2(oy, ox)
    S.on = keep
    sh = np.maximum(q - 22.0, w - 27)
    S.put(np.clip(1 - slide(sh, 5, 7) / 5, 0, 1) * (hole < 0), NIGHT, 0.7)
    S.fld(sh, "brass", 0.40, 1.5, 0.05, 0.9)
    silk(S, 0, 0, LA, 26, (LA / 2, 26), r_sun=8.6, rays=15.0, stars=False, arch=np.maximum(q - 19.8, w - 27))
    # the drum, big, on two pillow blocks
    S.put(np.clip(1 - S.box(9, 30, 66, 50) / 6, 0, 1) * (hole < 0), NIGHT, 0.7)
    for c in (7.6, 65.0):
        p = S.box(c - 3.6, 23.0, c + 3.6, 45.0, 1.4)
        S.fld(p, "iron", 0.62, 1.6)
        for ww in (25.6, 42.6):
            S.put(np.hypot(u - c, w - ww) < 1.4, NIGHT)
            S.put(np.hypot(u - c + 0.3, w - ww + 0.3) < 1.0, rc("wall", 0.6))
    S.fld(S.box(3, 49.0, LA - 3, 55.6, 0.6), "iron", 0.44, 1.3)                                  # the comb's bearer, right across
    drum(t, S, 13.0, 59.6, 33.6, 9.6, spindle=(5.6, LA + 1.5))
    comb(t, S, 44.6, 54.6, base=4.2, long_=1.4)
    for c in (7.6, 65.0):
        S.fld(S.box(c - 2.2, 30.4, c + 2.2, 36.8, 0.8), "brass", 0.52, 1.1)
    for uu, ww in ((1.6, 1.6), (LA - 1.6, 1.6), (1.6, LB - 1.6), (LA - 1.6, LB - 1.6), (LA / 2, 1.0)):
        x, y = at(uu, ww)
        rivet(t, x, y, 2.0, "iron", k=1.1)
    # the arbor's joint with the drive
    S.on[:] = True
    gx, gy = at(LA + 3.4, 34.4)
    S.fld(np.hypot((X - gx) * 1.35, Y - gy * ASP) - 6.6, "copper", 0.44, 1.5)
    S.put(E.aa(np.hypot((X - gx) * 1.35, Y - gy * ASP) - 2.4), rc("wall", 0.6))


# ====================================================================== E  STATION ==
BELT = ((156, 291), 7.6)


def e_box(t):
    """The rail's own: it is the pier the rail stands on. Two struts and a chute come down to it from the trapdoor,
    a belt off the line shaft crosses its side and turns the drum, and pipes go out of its foot to the lamps."""
    S = Sheet(t, 44)
    u, w, X, Y, d = S.u, S.w, S.X, S.Y, S.d
    t.works_belt = []
    for p, uu in zip(OLD, (19, 45, 70)):
        q = E.sd_seg(X, Y, T(at(uu, LB - 3)), T(p)) - 2.0
        t.paint(S.sl, E.aa(q - 1.0), NIGHT)
        t.paint(S.sl, E.aa(q), C.shade(q, 1.7, "brass", 0.30, 0.0, 0.66))
    # the old rod goes; a belt from a pulley on the line shaft comes instead, in a trough in the slate
    old = E.sd_seg(X, Y, T((150, 280)), T((118, 275))) - 6.6
    floor_back(t, S, np.where(X < 150, old, 9))
    P, r0 = T(BELT[0]), BELT[1]
    Q, r1 = T(at(LA - 7.0, 33.0)), 6.2
    trough = E.sd_seg(X, Y, P, Q) - 9.6
    t.paint(S.sl, E.aa(trough - 1.0) * (d > 0), rc("iron", 0.62))
    t.paint(S.sl, E.aa(trough) * (d > 0), (0.010, 0.011, 0.020))
    cast(t, S, (9, 13), 9.0, 0.88, None)
    # the case: dark oak in iron
    S.on = d < 0
    S.put(E.aa(d - 0.2), NIGHT)
    S.put(E.aa(d), C.shade(d, 1.9, "iron", 0.56 + 0.4 * C.perlage(X, Y, 6), 0.0, 1.0))
    inn = d + 5.0
    S.put(E.aa(inn - 0.5), NIGHT)
    keep = S.on.copy()
    S.on = keep & (inn < 0)
    S.put(E.aa(inn), M.oak(t, X, Y, u, w, 0.36, S.sl))
    silk(S, 3.4, 3.6, LA - 3.4, 19.2, (LA / 2, 18.4))
    S.put(np.abs(w - 20.4) < 0.8, rc("brass", 0.46))
    well = S.box(3.4, 21.4, LA - 3.4, 53.4, 0.6)
    S.put(E.aa(well), rc("oak", np.clip(0.10 + 0.14 * (np.mod(u, 9.0) > 0.9), 0, 1)))
    S.put(np.clip(1 - (w - 21.4) / 5.0, 0, 1) * (well < 0), NIGHT, 0.8)
    drum(t, S, 11.0, 58.6, 32.2, 7.6, spindle=(5, 72))
    comb(t, S, 41.2, 51.0, base=4.0, long_=1.2)
    S.on = keep
    for uu, ww in ((1.2, 1.2), (LA / 2, 0.6), (LA - 1.2, 1.2), (1.2, LB - 1.2), (LA / 3, LB - 0.6), (2 * LA / 3, LB - 0.6), (LA - 1.2, LB - 1.2), (0.6, LB / 2)):
        x, y = at(uu, ww)
        rivet(t, x, y, 1.5, "brass", k=0.75)
    # the belt and its two pulleys, over the side of the case
    S.on[:] = True
    vx, vy = Q[0] - P[0], Q[1] - P[1]
    ln = math.hypot(vx, vy)
    ux, uy = vx / ln, vy / ln
    a, b = (X - P[0]) * ux + (Y - P[1]) * uy, -(X - P[0]) * uy + (Y - P[1]) * ux
    rr = r0 + (r1 - r0) * np.clip(a / ln, 0, 1)
    run_ = (a > 0) & (a < ln)
    notch = np.maximum(np.abs(b) - rr - 1.6, np.maximum(-a, a - ln))
    t.paint(S.sl, E.aa(notch) * (d < 0) * (d > -6), (0.008, 0.008, 0.014), cover=True)
    for c, r in ((P, r0), (Q, r1)):
        q = np.hypot(X - c[0], Y - c[1])
        t.paint(S.sl, E.aa(q - r - 1.8), NIGHT, cover=True)
        t.paint(S.sl, E.aa(q - r + 0.6), C.shade(q - r + 0.6, 1.4, "copper", C.brushed(X, Y, c, 0.42)), cover=True)
        t.paint(S.sl, E.aa(q - 2.2), rc("wall", 0.55), cover=True)
    band = np.minimum(np.where(run_, np.abs(np.abs(b) - rr) - 1.1, 9), np.where(a <= 0, np.abs(np.hypot(X - P[0], Y - P[1]) - r0) - 1.1, 9))
    band = np.minimum(band, np.where(a >= ln, np.abs(np.hypot(X - Q[0], Y - Q[1]) - r1) - 1.1, 9))
    t.paint(S.sl, E.aa(band - 0.8), NIGHT, cover=True)
    t.paint(S.sl, E.aa(band), rc("oak", 0.72), cover=True)
    i, w_ = t.runs["train"]["start"], _world(S.sl)                          # their arms, on the big wheels' own four
    for c, r in ((P, r0), (Q, r1)):
        x, y = E.XW[w_] - c[0], E.YW[w_] - c[1]
        q = np.hypot(x, y)
        m = (q > 2.4) & (q < r - 1.6)
        t.lab[w_][m] = (i + np.floor(np.mod(np.arctan2(y, x) * 3 / TAU, 1) * 4).astype(int))[m]


def e_over(t):
    """What comes down to the box from the rail: painted after the rail, over the floor and under nothing."""
    sl = E.mwin(36, 216, 132, 272)
    X, Y = E.XM[sl], E.YM[sl]
    before = t.rgb[sl].copy()

    def stroke(a, b, r, ramp, top, sh=True):
        d = E.sd_seg(X, Y, T(a), T(b)) - r
        if sh:
            t.paint(sl, 0.55 * np.clip(1 - slide(d, 7, 11) / 3.0, 0, 1), NIGHT)
        t.paint(sl, E.aa(d - 0.8), NIGHT, cover=True)
        t.paint(sl, E.aa(d), C.shade(d, r * 0.9, ramp, top), cover=True)
    B_ = at(LA - 9, 0.8)
    stroke((112.6, 228.6), B_, 1.9, "iron", 0.86)
    c0, c1 = at(37, 1.0), at(52, 1.0)
    for a, b in (((76.5, 229.5), c0), ((92.0, 228.5), c1)):
        stroke(a, b, 1.05, "brass", 0.80)
    for f in (0.28, 0.62):
        p = (76.5 + (c0[0] - 76.5) * f, 229.5 + (c0[1] - 229.5) * f)
        q = (92.0 + (c1[0] - 92.0) * f, 228.5 + (c1[1] - 228.5) * f)
        stroke(p, q, 0.8, "copper", 0.5, False)
    for p in (B_, c0, c1):
        rivet(t, p[0], p[1], 2.2, "iron" if p is B_ else "copper")
    m = np.abs(t.rgb[sl] - before).max(-1) > 0.25
    w = _world(sl)
    m = m[::2, ::2] & (t.cover[sl][::2, ::2] > 0.5)
    t.lab[w][m & ~t.railpix[w] & (t.lab[w] < 192)] = 0
    t.overhead[w] |= m & (E.YW[w] < 262 * ASP)


# --------------------------------------------------------------------- the build --
OPTIONS = {
    "a": dict(name="SEATED", box=a_box, lamps=OLD, gears=((67.8, 31.6, 7.4, 2.2),)),
    "b": dict(name="SUNK", box=b_box, lamps=OLD, gears=()),
    "c": dict(name="CABINET", box=c_box, lamps=FRONT, r=6.2, bez=1.2, ramp="brass", gears=((67.6, 23.4, 6.0, 1.8),)),
    "d": dict(name="MOVEMENT", box=d_box, lamps=OLD, gears=((70.6, 33.6, 10.5, 1.5),)),
    "e": dict(name="STATION", box=e_box, lamps=OLD, gears=(), after=e_over, nobevel=((156, 286), (149, 279.6))),
}
ORIG = {n: getattr(M, n) for n in ("musicbox", "barrel", "song_lamps", "walls", "paint_floor", "rail", "shafts")}
BOXWALLS = {(w["a"][0], w["a"][1], w["b"][0], w["b"][1]) for w in TK.layout("escapement")["walls"]
            if tuple(w["a"]) in M.BOX and tuple(w["b"]) in M.BOX}


def build(key):
    """The whole table with one option's box in it."""
    q = OPTIONS[key]
    try:
        def floor(t):
            ORIG["paint_floor"](t)
            t.floor0 = t.rgb.copy()

        def walls(t, L):
            ORIG["walls"](t, dict(L, walls=[w for w in L["walls"] if (w["a"][0], w["a"][1], w["b"][0], w["b"][1]) not in BOXWALLS]))

        def rail(t, L):
            ORIG["rail"](t, L)
            if q.get("after"):
                q["after"](t)
        def shafts(t):
            rod, bevel, bearing = ORIG["shafts"](t)
            gone = q.get("nobevel", ())
            return rod, (lambda c, r, a, **k: None if c in gone else bevel(c, r, a, **k)), bearing
        M.shafts = shafts
        M.paint_floor, M.walls, M.rail, M.musicbox = floor, walls, rail, q["box"]
        M.barrel = lambda t: works(t, q["gears"])
        M.song_lamps = lambda t: lamps(t, q["lamps"], q.get("r", 7.2), q.get("bez", 1.4), q.get("ramp", "wall"))
        return M.build()
    finally:
        for n, f in ORIG.items():
            setattr(M, n, f)


def main(keys):
    os.makedirs(OUT, exist_ok=True)
    for k in keys:
        t, L = M.build() if k == "o" else build(k)
        t.save(os.path.join(OUT, "plates", k))


if __name__ == "__main__":
    main(sys.argv[1:] or ["o"] + list(OPTIONS))
