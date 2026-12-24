#!/usr/bin/env python3
"""ESCAPEMENT: the tower table whose flippers work the points (../../../completed/FLOPPY-FLIPPER-CLOCKWORK.md, 11.1).

    python3 docs/plans/floppy-flipper/clockwork/tower/escapement.py [OUTDIR]

A PLANNING file. 320 x 640, painted from layouts.json. Warm brass and lamplight on a blue-black iron
tower. From the top: the clock, a drum the ball runs round, with the city in its glass; the pendulum;
the music box, an oak cabinet, and the owl, with the rail's points between them; and the gear floor over the drain.

What is done here beside the kit:
  * depths(): every place where the iron floor is cut away is ONE picture of wheels, drawn in all its
    frames with the shadow of the floor's edge on it, and handed to the compiler. The same wheels are
    painted still where a colour of the zone may not go.
  * pick(): a thing with poses (the owl's eyes, the cuckoo, a trapdoor) is painted in few flat colours
    and its pixels are grouped by their exact history, so that no pose leaves a ghost of another.
  * index(): each part of the plate says which ramps it may use, so a scene that turns the sky blue
    cannot turn a wheel blue with it.
  * mood(): a scene is a function of a COLOUR. Art and moving colours go through the same one.
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import base64  # noqa: E402
import contextlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import towerkit as TK  # noqa: E402

C, E, K, TAU = TK.C, TK.E, TK.K, TK.TAU
Gear = TK.Gear
W, H, ASP = 320, 640, E.ASPECT
SEED = 8088
rc = E.rc

COMMON = [
    ("black", [(0, 0, 0)]),
    ("iron", [(8, 10, 19), (14, 18, 31), (22, 28, 45), (33, 42, 62), (49, 61, 84), (74, 89, 113), (110, 127, 149)]),
    ("wall", [(38, 44, 62), (84, 98, 124), (130, 148, 176), (180, 196, 218), (224, 234, 246), (255, 255, 255)]),
    ("brass", [(26, 14, 8), (54, 32, 13), (92, 59, 20), (136, 93, 31), (182, 133, 48), (220, 176, 82), (246, 218, 138), (255, 245, 204)]),
    ("copper", [(38, 13, 11), (78, 29, 19), (126, 51, 30), (176, 83, 49), (222, 128, 82), (252, 186, 140)]),
    ("verd", [(10, 34, 36), (22, 68, 66), (52, 114, 104), (122, 178, 156)]),
    ("oak", [(22, 13, 13), (42, 25, 20), (68, 42, 28), (100, 64, 40), (140, 94, 58)]),
    ("amber", [(96, 38, 6), (186, 88, 10), (250, 166, 38), (255, 228, 132)]),
    ("ruby", [(70, 8, 20), (170, 24, 38), (246, 92, 78)]),
    ("blue", [(14, 26, 66), (26, 56, 124), (62, 110, 190), (150, 196, 240)]),
]
TOP = [
    ("sky", [(24, 26, 78), (42, 40, 106), (70, 50, 128), (110, 62, 138), (158, 80, 136), (206, 104, 118), (240, 142, 98), (254, 190, 108), (255, 234, 166)]),
    ("city", [(30, 22, 50), (58, 42, 80), (96, 66, 104)]),
    ("opal", [(150, 104, 100), (206, 154, 122), (244, 208, 158), (255, 240, 208)]),
]
LOW = [
    ("deep", [(13, 9, 10), (28, 18, 14), (46, 30, 18), (68, 45, 23), (88, 60, 30)]),
    ("under", [(11, 14, 22), (24, 30, 45), (45, 56, 76)]),
    ("rust", [(34, 14, 12), (72, 30, 20)]),
    ("moss", [(20, 50, 46)]),
    ("ash", [(19, 19, 23), (39, 39, 43), (64, 63, 65), (94, 91, 89), (134, 129, 121)]),
]
CN = [n for n, _ in COMMON]
PLAIN = ["black", "iron", "wall", "brass", "copper", "oak", "amber"]   # what a floor or a rail may be made of


def T(p):
    return E.T(p)


def lines(pts):
    return [T(p) for p in pts]


def slide(d, dx, dy):
    """A field moved right and down by master pixels: a shape's shadow."""
    p = np.pad(d, ((dy, 0), (dx, 0)), mode="edge")
    return p[:d.shape[0], :d.shape[1]]


def norm(f):
    gy, gx = np.gradient(f, E.DY, E.DX)
    return f / np.maximum(np.hypot(gx, gy), 0.35)


def arc(c, r, a0, a1, n=24):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)) / ASP) for k in range(n + 1)]


def spline(pts, n=8):
    p = [np.array(q, float) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            f = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    return out + [tuple(p[-2])]


# ================================================================== the canvas ==
class Escapement(TK.Tower):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.n1, self.n2, self.n3 = (E.fbm(np.random.default_rng(SEED + q), b, o) for q, (b, o) in enumerate(((70, 5), (22, 4), (7, 3))))
        self.may = []                                                  # (world mask, ramps): what may be used where
        self.rich = [(40, 244, 126, 316), (0, 62, 48, 136), (109, 167, 136, 190), (266, 220, 320, 338), (224, 340, 290, 414), (311, 350, 320, 359), (268, 620, 292, 638), (36, 316, 132, 376)]

    def save(self, outdir):
        """And the plunger's poses, in the flippers' own form but opaque: `props`; how far the ball goes down on each: `ball_dy`."""
        idx = super().save(outdir)
        p = os.path.join(outdir, self.name + ".json")
        with open(p) as f:
            doc = json.load(f)
        doc["props"] = [dict(key="plunger", ball_dy=list(PULL) + [0],
                             poses=[dict(x=x, y=y, w=q.shape[1], h=q.shape[0], px=base64.b64encode(q.tobytes()).decode()) for x, y, q in plunger_poses(self, idx)])]
        with open(p, "w") as f:
            json.dump(doc, f, separators=(",", ":"))
        return idx

    def index(self, gain=0.9, w=(slice(None), slice(None))):
        """w: only that window of it, from a line and a column that are multiples of 4 (the dither's)."""
        full, rgb = np.zeros((H, W), bool), E.reduce2(self.rgb)[w] if w[0].stop is None else self.rgb[2 * w[0].start:2 * w[0].stop, 2 * w[1].start:2 * w[1].stop].reshape(w[0].stop - w[0].start, 2, w[1].stop - w[1].start, 2, 3).mean((1, 3))
        top, low = full.copy(), full.copy()
        top[:TK.TOP1], low[TK.LOW0:] = True, True
        a, b, c = self.pad_
        com = list(E.TABLE[:a])
        names = [g for g in E.GROUP[:a]]
        tabs = {"top": (com + list(E.TABLE[TK.ART:TK.ART + b]), names + [n for n, q in TOP for _ in q]),
                "low": (com + self.low_art, names + [n for n, q in LOW for _ in q])}
        out = np.zeros(rgb.shape[:2], np.uint8)
        keep = E.PAL_LAB
        cov = self.cover_w()[w]
        rich = full.copy()
        for x0, y0, x1, y1 in self.rich:
            rich[max(0, int(y0)):int(y1), max(0, int(x0)):int(x1)] = True
        for zone, mask, ramps in [(None, ~full, PLAIN), (None, rich, CN)] + self.may:
            tab, nm = tabs[zone or "top"]
            ok = [i for i, n in enumerate(nm) if n in ramps]
            ix = np.array([i if i < a else TK.ART + i - a for i in ok], np.uint8)
            E.PAL_LAB = E.oklab(np.array([tab[i] for i in ok], np.float32) / 255.0)
            bed = zone == "low" and mask is self.bedmask
            q = ix[E.quantise(rgb, 0.25 if bed else gain)]
            m = mask[w] & (cov < 0.4) if bed else mask[w].copy()
            if zone:
                m &= (top if zone == "top" else low)[w]
            out[m] = q[m]
        E.PAL_LAB = keep
        lab = self.lab[w]
        out[lab > 0] = lab[lab > 0]
        assert not (self.lab[TK.TOP1:TK.LOW0] >= TK.BANK).any()
        return out

    def screw(self, c, r=2.8, ramp="blue", angle=0.5, cover=False):
        super().screw(c, r, ramp, angle, cover)
        self.rich.append((c[0] - r - 1, c[1] - r, c[0] + r + 2, c[1] + r + 1))

    def poses(self, name, sl, frames, n, ms=400, kind="state", free=None, key=()):
        """frames: list of (rgb, alpha) over master window sl, over the finished art (covers too). Pixels are
        grouped by exact history (pick()); what never changes becomes art. key: colours too small to lose."""
        w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
        h, wd = w[0].stop - w[0].start, w[1].stop - w[1].start
        b = self.rgb[sl].copy()
        fr = np.array([(b * (1 - np.clip(a, 0, 1)[..., None]) + rgb * np.clip(a, 0, 1)[..., None]).reshape(h, 2, wd, 2, 3).mean((1, 3)) for rgb, a in frames])
        ok = self.lab[w] == 0
        if free is not None:
            ok &= free[w]
        sp = (fr.max(0) - fr.min(0)).max(-1)
        still = ok & (sp < 0.05)
        m2 = E.scale_mask(still, 2, 2)
        mean = np.repeat(np.repeat(fr[0], 2, 0), 2, 1)
        self.rgb[sl][m2] = mean[m2]
        mv = ok & ~still
        P = fr[:, mv].transpose(1, 0, 2)
        wt = np.ones(len(P))
        for c in key:
            wt[(np.abs(P - c).max(-1) < 0.2).any(1)] = 9.0
        lab, cen = pick(P, n, wt)
        i = self.run(name, len(cen), [[tuple(255 * c) for c in cen[:, k]] for k in range(len(frames))], ms, kind)
        self.lab[w][mv] = i + lab
        print("  %-10s %5d px, %d poses, %2d colours, rms %.3f" % (name, mv.sum(), len(frames), len(cen), np.sqrt(((P - cen[lab]) ** 2).mean())))
        return i


def pick(P, n, wt=None):
    """n real histories that stand best for all, k-medoids by greedy choice and swaps."""
    A = E.oklab(P.reshape(-1, 3)).reshape(len(P), -1) / math.sqrt(P.shape[1])
    idx = np.random.default_rng(SEED).permutation(len(A))[:1800]
    S = A[idx]
    wt = np.ones(len(S)) if wt is None else wt[idx]
    sq = (S ** 2).sum(1)
    D = np.maximum(sq[:, None] + sq[None] - 2 * S @ S.T, 0) * wt[:, None]
    med, near = [], np.full(len(S), 9.0, np.float32)
    for _ in range(min(n, len(S))):
        med.append(int(np.minimum(near[:, None], D).sum(0).argmin()))
        near = np.minimum(near, D[:, med[-1]])
    for _ in range(4):
        moved = False
        for k in range(len(med)):
            rest = D[:, med[:k] + med[k + 1:]].min(1)
            cost = np.minimum(rest[:, None], D).sum(0)
            c = int(cost.argmin())
            if cost[c] < cost[med[k]] - 1e-5:
                med[k], moved = c, True
        if not moved:
            break
    B = S[med]
    lab = ((A ** 2).sum(1)[:, None] - 2 * A @ B.T + (B ** 2).sum(1)[None]).argmin(1)
    return lab, P[idx[med]]


def pick_sets(P, n, wt):
    """The n sets of places (rows of 0 and 1) nearest to all the others."""
    u, inv = np.unique(P, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    cnt = np.bincount(inv, wt)
    D = np.abs(u[:, None] - u[None]).sum(-1) ** 1.5 * cnt[:, None]
    med, near = [], np.full(len(u), 99.0) * cnt
    for _ in range(min(n, len(u))):
        med.append(int(np.minimum(near[:, None], D).sum(0).argmin()))
        near = np.minimum(near, D[:, med[-1]])
    for _ in range(4):
        for k in range(len(med)):
            rest = D[:, med[:k] + med[k + 1:]].min(1)
            med[k] = int(np.minimum(rest[:, None], D).sum(0).argmin())
    D0 = np.abs(u[:, None] - u[None]).sum(-1)
    diff = np.abs(u[:, None] - u[None]) * cnt[:, None, None]                 # [set, stand-in, place]
    size = (u * cnt[:, None]).sum(0)
    row = np.arange(len(u))

    def cost(m):                                                            # no ONE place may come out badly
        m = np.array(m)
        return (((diff[row, m[D0[:, m].argmin(1)]]).sum(0) / size) ** 3).sum()
    best = cost(med)
    for _ in range(6):
        was = best
        for k in range(len(med)):
            for c in range(len(u)):
                q = cost(med[:k] + [c] + med[k + 1:])
                if q < best - 1e-9:
                    best, med[k] = q, c
        if best == was:
            break
    print("  pendulum: worst place %.0f%% out" % (100 * (diff[row, np.array(med)[D0[:, med].argmin(1)]].sum(0) / size).max()))
    return D0[:, med].argmin(1)[inv], u[med]


# --------------------------------------------------------------- small paint tools --
def solid(t, sl, d, ramp, top=0.6, bevel=1.3, cover=True, sh=0.55, by=(3, 5), soft=5.0, wall=False, lo=0.05, hi=1.0, out=0.8):
    """A raised thing from its distance field: shadow, dark line, bevelled metal."""
    if sh:
        t.paint(sl, sh * np.clip(1 - slide(d, *by) / soft, 0, 1), (0, 0, 0.02))
    if out:
        t.paint(sl, E.aa(d - out), (0.01, 0.01, 0.02), cover=cover, wall=wall)
    t.paint(sl, E.aa(d), C.shade(d, bevel, ramp, top, lo, hi), cover=cover, wall=wall)


def rivet(t, x, y, r=1.4, ramp="brass", cover=True, k=1.0):
    sl = E.bwin([(x, y)], r + 3)
    X, Y = E.XM[sl] - x, E.YM[sl] - y * ASP
    q = np.hypot(X, Y)
    t.paint(sl, E.aa(np.hypot(X - 0.6, Y - 0.8) - r - 0.4) * 0.75, (0, 0, 0.01), cover=cover)
    t.paint(sl, E.aa(q - r), rc(ramp, np.clip(0.66 - 0.42 * (X * 0.55 + Y * 0.83) / r, 0, 1)) * k, cover=cover)


def bar(t, a, b, r, ramp, top=0.6, cover=True, sh=0.5, bevel=None, wall=False):
    sl = E.bwin([a, b], r + 8)
    solid(t, sl, E.sd_seg(E.XM[sl], E.YM[sl], T(a), T(b)) - r, ramp, top, bevel or r * 0.95, cover, sh, wall=wall)


def feather(t, base, tip, w, ramp, v=(0.3, 0.62), bend=0.0, tipr=0.5, neck=0.6, point=False, sh=0.55, verd=0.0, cover=True, barb=0.05):
    """One plate of a feather (after ../minerva.py): vanes either side of a quill, a bevel, a shadow."""
    B, P = T(base), T(tip)
    ln = math.hypot(P[0] - B[0], P[1] - B[1])
    u = ((P[0] - B[0]) / ln, (P[1] - B[1]) / ln)
    sl = E.bwin([base, tip], w * 0.75 + abs(bend) + 6)
    X, Y = E.XM[sl], E.YM[sl]
    s = ((X - B[0]) * u[0] + (Y - B[1]) * u[1]) / ln
    q = -(X - B[0]) * u[1] + (Y - B[1]) * u[0] + bend * np.sin(math.pi * np.clip(s, 0, 1))
    k = np.clip((s - (1 - tipr)) / tipr, 0, 1.6)
    prof = (1 - np.clip(k, 0, 1) ** 1.25) if point else np.sqrt(np.clip(1 - k ** 2, 0, 1))
    hw = np.maximum(w / 2 * prof * (neck + (1 - neck) * E.smooth(0, 0.42, s)), 0.01)
    d = norm(np.maximum(np.abs(q) - hw, np.maximum(-s, s - 1) * ln))
    if sh:
        t.paint(sl, sh * np.clip(1 - slide(d, 2, 3) / 3.0, 0, 1) * (d > -2), (0.01, 0, 0.01), cover=False)
    side = -u[1] * C.LIGHT[0] + u[0] * C.LIGHT[1]
    e = np.clip(np.abs(q) / np.maximum(hw, 1), 0, 1)
    val = v[0] + (v[1] - v[0]) * np.clip(s, 0, 1) + 0.15 * side * np.sign(q) * (0.35 + 0.65 * e)
    val = val + barb * np.sin(TAU * (s * ln - np.abs(q) * 1.15) / 3.4)
    val = np.where(np.abs(q) < 0.5, val + 0.2, val)
    c = C.shade(d, 1.2, ramp, np.clip(val, 0, 1))
    if verd:
        g = np.clip((t.n2[sl] - 0.42) * 3 + 0.8 * (0.45 - s), 0, 1) * verd
        c = c * (1 - g[..., None]) + rc("verd", np.clip(val, 0, 1)) * g[..., None]
    t.paint(sl, E.aa(d - 0.8), (0.02, 0.01, 0.015), cover=cover)
    t.paint(sl, E.aa(d), c, cover=cover)


def oak(t, X, Y, u, w, v, sl):
    """Oak whose grain runs along u."""
    g = np.sin(w * 1.7 + 3.0 * t.n2[sl] + 1.5 * np.sin(u * 0.11)) * 0.10 + (t.n3[sl] - 0.5) * 0.25 + 0.06 * np.sin(w * 4.1 + u * 0.12)
    return rc("oak", np.clip(v + g, 0, 1))


# ======================================================== what is under the floor ==
def depths(t, group, sl, d, gears, frames=16, n=16, ms=90, ground=(0.010, 0.012, 0.022), move=None, edge=7.0):
    """The floor is cut away where d < 0 (window sl). gears: (Gear, light), back to front. They turn a
    quarter tooth a frame. move: world mask of where they may move (else they are painted, standing)."""
    X, Y = E.XM[sl], E.YM[sl]
    fr = np.empty((frames,) + X.shape + (3,), np.float32)
    fr[:] = np.array(ground, np.float32)
    fr *= 1 + 1.2 * (t.n2[sl] - 0.5)[..., None]
    for g, light in gears:
        c = T(g.c)
        w = E.bwin([g.c], g.tip + 7)
        a0, a1 = max(w[0].start, sl[0].start), min(w[0].stop, sl[0].stop)
        b0, b1 = max(w[1].start, sl[1].start), min(w[1].stop, sl[1].stop)
        if a1 - a0 < 4 or b1 - b0 < 4:
            continue
        sub = (slice(a0 - sl[0].start, a1 - sl[0].start), slice(b0 - sl[1].start, b1 - sl[1].start))
        GX, GY = X[sub], Y[sub]
        shd = 1 - 0.66 * np.clip(0.5 - (np.hypot(GX - c[0] - 2.2, GY - c[1] - 3.2) - g.root) / 5, 0, 1)
        g.see = 1.0
        for k in range(frames):
            rgb, a = g.draw(GX, GY, k / 4.0)
            v = fr[k][sub]
            v *= shd[..., None]
            v += (rgb * light - v) * np.clip(a, 0, 1)[..., None]
    if group is None:
        t.clear.append((sl, E.aa(d + 1.0), fr[0].copy()))                 # (as it is with no shadow on it: relight())
    lip = np.clip((-slide(d, 3, 6) - 0.5) / edge, 0.12, 1)[..., None]   # the shadow the floor's edge throws in
    fr *= lip
    a = E.aa(d)
    t.paint(sl, a, fr[0])
    if frames > 1:
        t.animate(group, sl, lambda X_, Y_, k: (fr[k], a), frames, n, ms, free=move)


def ticker(t, sl, d, gears, light, move=None, run="train", beat=(0, 1, 2, 3), ms=85):
    """depths(), for wheels that are to turn on few colours. run "works": eight, the quarters of a tooth and the
    quarters of an arm's spacing. run "train", the big wheels of the common lines, nine: four are the arms', which go on a
    whole tooth at a time, and five the teeth's (teeth()), which GLIDE a fifth of a tooth at a time: one speed (the owner's
    choice: ../../esc/teeth/)."""
    whole = run == "train"
    depths(t, None, sl, d, [(g, 0.62) for g, _ in gears] if whole else gears, 1, edge=3.0 if whole else 7.0)
    if run not in t.runs:
        on, off = tuple(255 * light * rc("brass", 0.68)), (4, 3, 5)
        edge = tuple(255 * light * rc("brass", 0.50))
        fr = []
        for tick in range(4):
            for q in range(5) if whole else beat:
                arms = [(TOOTHED if whole else on) if i == (tick + (q >= (3 if whole else 2))) % 4 else off for i in range(4)]
                fr.append(arms + [(TOOTH + (off, off))[(i - q) % 5] for i in range(5)] if whole else [edge if (i - q) % 4 in (1, 2) else off for i in range(4)] + arms)
        t.run(run, len(fr[0]), fr, 112 if whole else ms)
    i = t.runs[run]["start"]
    w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
    dw = d[::2, ::2]
    for k, (g, _) in enumerate(gears):
        x, y = E.XW[w] - g.c[0], E.YW[w] - g.c[1] * ASP
        r, turn = np.hypot(x, y), g.way * (np.arctan2(y, x) - g.off) / TAU
        t.wheels.append((run, g, sl, d, [q for q, _ in gears[k + 1:]]))
        if whole:                                                         # its teeth, for teeth(); those of the wheels over it are not its
            free = (dw < -0.8) & (True if move is None else move[w])
            for q, _ in gears[k + 1:]:
                free &= np.hypot(E.XW[w] - q.c[0], E.YW[w] - q.c[1] * ASP) > q.tip
            t.toothed.append((g, w, free & (r > g.root - 0.2) & (r < g.tip), r, turn))
        ok = dw < -0.5
        if move is not None:
            ok &= move[w]
        t.lab[w][ok & (r < g.tip) & (t.lab[w] >= i) & (t.lab[w] < i + t.runs[run]["n"])] = 0                                      # it lies over those before it
        rim = ok & (r > g.root + 0.2) & (r < g.tip)
        if not whole:
            t.lab[w][rim] = (i + np.floor(np.mod(turn * g.N + 0.5, 1) * 4).astype(int) % 4)[rim]
        if g.spokes:
            arm = ok & (r > g.hub + 0.3) & (r < g.root - g.rim)
            t.lab[w][arm] = (i + (0 if whole else 4) + np.floor(np.mod(turn * g.spokes + 0.125, 1) * 4).astype(int) % 4)[arm]


TOOTH, TOOTHED = ((60, 36, 14), (104, 72, 28), (142, 104, 46)), (112, 82, 32)  # a tooth's shaded side, its face, its lit edge; and their arms


DIM = 0.45


def relight(t):
    """A SHADOW DARKENS A WHEEL AND NEVER HIDES IT. The things over the floor have thrown theirs, on black iron, where a shadow may
    be black; on a wheel none is deeper than this share of its own light, and only a thing that lies over it takes it away."""
    for sl, a, clean in t.clear:
        a = a * ((t.cover[sl] < 0.5) | t.held[sl] & (t.cover[sl] == HELD))
        t.rgb[sl] = np.maximum(t.rgb[sl], clean * DIM * a[..., None])


def held(t):
    """Where a wheel of `train` reaches into the foot, and nothing lies over it: the foot's own wheels are kept off by a cover that is none."""
    return E.reduce2((t.held & (t.cover == HELD))[..., None].astype(np.float32))[..., 0] > 0.99


def teeth(t):
    """The big wheels' teeth, when every shadow has fallen on them: every one that nothing lies over is on the run."""
    relight(t)
    held_ = held(t)
    i = t.runs["train"]["start"] + 4
    t.things = (t.cover_w() > 0.3) & ~held_                               # (for whole(): what lies over a wheel)
    bare = ((t.cover_w() < 0.5) | held_) & (t.lab == 0)
    for g, w, m, r, turn in t.toothed:
        m = m & bare[w]
        t.lab[w][m] = (i + np.floor(np.mod(turn * g.N + 0.5, 1) * 5).astype(int) % 5)[m]
    t.cover[t.held & (t.cover == HELD)] = 1                               # (before the foot's colours are fitted)


def whole(t):
    """THE CHECK, on the finished picture: a wheel ends only at a THING. Tooth by tooth, every pixel of a wheel is on its run, or
    something is drawn over it: a thing, another wheel, the floor (its edge), or the pendulum's case. And its rim is nowhere darker
    than a shadow may make it."""
    lit, bad = lum(E.reduce2(t.rgb)), []
    clean = np.zeros((H, W))
    for sl, a, rgb in t.clear:
        w = tuple(slice(p.start // 2, p.stop // 2) for p in sl)
        clean[w] = np.maximum(clean[w], lum((rgb * a[..., None]).reshape(rgb.shape[0] // 2, 2, rgb.shape[1] // 2, 2, 3).mean((1, 3))))
    for run, g, sl, d, over in t.wheels:
        w = tuple(slice(p.start // 2, p.stop // 2) for p in sl)
        x, y = E.XW[w] - g.c[0], E.YW[w] - g.c[1] * ASP
        r, cell = np.hypot(x, y), np.floor(g.way * (np.arctan2(y, x) - g.off) / TAU * g.N + 0.5).astype(int) % g.N
        lab, own = t.lab[w], t.runs[run]
        on = (lab >= own["start"]) & (lab < own["start"] + own["n"])
        hid = t.things[w] | t.overhead[w] | (lab > 0) & ~on | (d[::2, ::2] > -1.2) | t.inside[w]
        for q in over:
            hid |= np.hypot(E.XW[w] - q.c[0], E.YW[w] - q.c[1] * ASP) < q.tip + 0.5
        tooth = (r > g.root + 0.4) & (r < g.tip - 0.4) & ~hid & ~on
        if g.spokes:                                                      # and its arms, which are on the run whole
            tooth |= (r > g.hub + 0.6) & (r < g.root - g.rim - 0.4) & ~hid & ~on
        rim = (r > g.root - 2.2) & (r < g.root - 0.6) & ~hid & (lit[w] < 0.8 * DIM * clean[w])
        for k in range(g.N):
            n = int((tooth & (cell == k)).sum()), int((rim & (cell == k)).sum())
            if n[0] > 2 or n[1] > 2:
                a = g.off + g.way * TAU * k / g.N
                bad.append("the wheel at (%.0f, %.0f), %d teeth: at (%.0f, %.0f) %d pixels of a tooth or an arm are not on the run and %d of the rim are black" % (
                    *g.c, g.N, g.c[0] + g.root * math.cos(a), g.c[1] + g.root * math.sin(a) / ASP, *n))
    return bad


STANDS = (((226, 612), "a spare: it lies on the apron, by the dividers"), ((242, 601), "a spare"),
          ((60, 597), "under the watch: it is geared to the bowl's rack, and turns when that does (`well`)"),
          ((45.7, 617.6), "the pinion between the two"))
DEEP = 0.15                                                             # the gear floor's lowest layer: at a tenth of a wheel's light, a shape and no more


@contextlib.contextmanager
def drawn(t):
    """Every wheel that is drawn, noted: t.all."""
    draw, t.all = TK.Gear.draw, {}

    def note(g, *a, **k):
        t.all[id(g)] = g
        return draw(g, *a, **k)
    TK.Gear.draw = note
    try:
        yield
    finally:
        TK.Gear.draw = draw


def standing(t):
    """THE OTHER CHECK: a wheel that is lit turns, or is in STANDS with a reason. One that turns is on `train` or `works` (whole() has
    those), or is animated; and of the gear floor's, all that can be seen of its teeth is on the run, but in the deep."""
    f, bad, left = t.runs["floor"], [], list(STANDS)
    on, free = (t.lab >= f["start"]) & (t.lab < f["start"] + f["n"]), ~t.things & ~t.overhead
    turns = {id(q[1]) for q in t.wheels} | {id(g) for g in t.animated}
    for k, (g, light) in enumerate(t.floor):
        turns.add(id(g))
        r = np.hypot(E.XW - g.c[0], E.YW - g.c[1] * ASP)
        m = (r > g.root) & (r < g.tip) & free & (on | (t.lab == 0))
        for q, _ in t.floor[k + 1:]:
            m &= np.hypot(E.XW - q.c[0], E.YW - q.c[1] * ASP) > q.tip
        if light > DEEP and m.sum() > 60 and (m & on).sum() < 0.5 * m.sum():
            bad.append("the gear floor's at (%.0f, %.0f): %d of the %d pixels one sees of its teeth stand" % (*g.c, (m & ~on).sum(), m.sum()))
    for c in [g.c for i, g in t.all.items() if i not in turns] + t.fixed:
        n = [q for q in left if math.hypot(q[0][0] - c[0], q[0][1] - c[1]) < 1.5]
        if n:
            left.remove(n[0])
        else:
            bad.append("the wheel at (%.1f, %.1f) stands, and STANDS does not say why" % tuple(c))
    return bad + ["STANDS has a wheel at %s, and there is none" % (q[0],) for q in left]


def wheel(c, N, m, ramp, way=1, off=0.0, arms=True, **kw):
    g = Gear(c, N, m, ramp, way=way, off=off, **kw)
    dress(g, arms)
    return g


def dress(g, arms=True):
    g.rim, g.hub = max(2.2, g.r * 0.15), max(2.6, g.r * 0.22)
    if arms and g.N % 4 == 0 and g.N >= 16:
        g.spokes = g.N // 4
    return g


def lip(t, sl, d, ramp="iron", w=2.4, v=0.62, every=None):
    """The rolled edge of a hole in the floor: flat, so not bright."""
    e = np.abs(d - w / 2) - w / 2
    gy, gx = np.gradient(d, E.DY, E.DX)
    lit = -(gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6)     # a hole: its far edge faces the light
    t.paint(sl, E.aa(e - 0.6) * 0.8, (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(e), rc(ramp, np.clip(v + 0.2 * lit, 0, 1)), cover=True)


# ====================================================================== the floor ==
CLOCK, RC = (222, 94), 56.0
PIV, PLEN, BOB, AMP = (226, 152), 76.0, 11.0, 0.5


def paint_floor(t):
    """Blue-black iron laid in courses, some plates plain, some chequered, some ruled; flat, so that things show."""
    x, y = np.meshgrid(np.arange(W), np.arange(H))
    PW, PH = 41, 33
    row = y // PH
    xs = x + (row % 2) * 21 + 6
    cx, ex, ey = xs // PW, xs % PW, y % PH
    kind = ((cx * 7 + row * 5 + (cx * row) % 3) % 5)
    v = np.where((cx * 3 + row * 7) % 4 == 0, 2.0, 1.45)
    tread = (kind == 1) | (kind == 4)
    u = (ex // 4 + ey // 3) % 2
    dash = np.where(u == 0, (ex % 4 == ey % 3) | (ex % 4 == ey % 3 + 1), (ex % 4 == 2 - ey % 3) | (ex % 4 == 3 - ey % 3))
    inn = (ex > 3) & (ex < PW - 3) & (ey > 3) & (ey < PH - 3)
    v = np.where(tread & inn & dash, v + 0.75, v)
    ruled = (kind == 2) & inn
    d = np.hypot(ex - PW / 2, (ey - PH / 2) * ASP)
    v = np.where(ruled & (np.abs(np.mod(d, 5.0) - 2.5) < 0.55), v + 0.75, v)       # turned on the lathe
    v = np.where((ey == 1) | (ex == 1), v + 0.8, v)
    v = np.where((ey == 0) | (ex == 0), 0.0, v)
    for rx, ry in ((4, 4), (PW - 4, 4), (4, PH - 4), (PW - 4, PH - 4)):
        v = np.where((ex == rx) & (ey == ry), 4.0, np.where((ex == rx) & (ey == ry + 1), 0.4, v))
    q = np.hypot(E.XW - CLOCK[0], E.YW - CLOCK[1] * ASP)                          # round the clock the lane is one smooth ring
    v = np.where(q < 92, np.where(np.abs(q - 90.5) < 1, 0.2, 1.3), v)
    glow = 0.9 * np.exp(-(np.hypot(E.XW - 150, E.YW - 300 * ASP) / 62) ** 2) + 0.5 * np.exp(-(np.hypot(E.XW - 70, E.YW - 200 * ASP) / 50) ** 2)
    c = rc("iron", np.clip((v + 0.8 * glow) / 6.0, 0, 1))
    w = np.clip(glow * 0.32, 0, 0.36)[..., None]
    c = c * (1 - w) + rc("oak", np.clip((v + glow) / 4.0, 0, 1)) * w
    t.rgb[:] = np.repeat(np.repeat(c, 2, 0), 2, 1)


def rings(t):
    """Five hair lines of brass let into the lane round the clock: a strike runs out along them."""
    t.zone = "top"
    dim = [tuple(255 * c for c in rc("brass", v)) for v in (0.27, 0.25, 0.23, 0.21, 0.19)]
    on = [(255, 250, 224), (255, 232, 160), (255, 204, 104), (240, 160, 60), (196, 112, 40)]
    fr = [[K.lerp(dim[k], on[k], 0.34 * max(0.0, 1 - abs(f - 2 * k - 2) / 3.0)) for k in range(5)] for f in range(16)]
    i = t.run("rings", 5, fr, 125)
    t.ringcols = (dim, on)
    q = np.hypot(E.XW - CLOCK[0], E.YW - CLOCK[1] * ASP)
    th = np.arctan2(E.YW - CLOCK[1] * ASP, E.XW - CLOCK[0])
    free = (t.cover_w() < 0.3) & (t.lab == 0) & (E.YW < 199 * ASP)
    for k, r in enumerate((61.5, 67, 72.5, 78, 83.5)):
        m = (np.abs(q - r) < 0.62) & free
        if k % 2:
            m = (np.abs(q - r) < 1.1) & free & (np.abs(((th * 60 / TAU) % 1) - 0.5) < 0.2)
        t.lab[m & (E.reduce2(t.case[..., None])[..., 0] > 2.5)] = i + k
    t.zone = None


# ====================================================================== the clock ==
def skyline(x):
    """The city's roofs as a height over the river for x from the dial's middle (true units)."""
    h = np.zeros(x.shape, np.float32)
    far = np.zeros(x.shape, np.float32)

    def box(o, c, w, top):
        np.maximum(o, np.where(np.abs(x - c) < w / 2, top, 0), out=o)

    def gable(o, c, w, e, r):
        np.maximum(o, np.where(np.abs(x - c) < w / 2, e + (r - e) * (1 - np.abs(x - c) / (w / 2)), 0), out=o)

    def dome(o, c, w, base, k=1.0):
        np.maximum(o, np.where(np.abs(x - c) < w / 2, base + k * np.sqrt(np.clip((w / 2) ** 2 - (x - c) ** 2, 0, None)), 0), out=o)
    for c, w, tp in ((-31, 7, 11), (-24, 6, 14), (-10, 7, 12), (-3, 6, 15), (5, 7, 12), (27, 7, 13), (33, 5, 10)):
        box(far, c, w, tp)
    box(far, 16, 11, 14), dome(far, 16, 10, 14, 1.2), box(far, 16, 2, 25), gable(far, 16, 1.8, 24, 29)
    gable(far, -17, 4.0, 14, 28), box(far, -17, 4, 14), gable(far, 29, 3.4, 12, 22)
    for c, w, e, r in ((-29, 8, 5, 9), (-20, 9, 6, 10), (-11, 7, 5, 8), (-3, 9, 6, 10.5), (7, 8, 5, 9), (24, 9, 5, 9), (32, 7, 6, 9)):
        gable(h, c, w, e, r)
        box(h, c - w * 0.28, 1.2, r + 0.8)
    dome(h, 15.5, 13, 1.5, 0.8)
    box(h, -7, 1.6, 16), box(h, 2, 1.6, 14)
    return h, far


R_GL, R_CH = 36.0, 47.0
ROMAN = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]


def dial(t):
    """The drum: a turning toothed rim, an iron hoop, the chapter ring, and the evening in the glass."""
    c = T(CLOCK)
    sl = E.bwin([CLOCK], RC + 16)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1]
    q, th = np.hypot(X, Y), np.arctan2(Y, X)
    # it stands tall: a long soft shadow, and warm light from its glass on the lane
    t.paint(sl, 0.62 * np.clip(1 - (np.hypot(X - 5, Y - 9) - RC) / 11, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(q - RC - 0.9), (0.01, 0.01, 0.02), cover=False)
    t.paint(sl, E.aa(q - RC + 0.2), rc("brass", np.clip(0.24 + 0.10 * -(np.cos(th) * 0.55 + np.sin(th) * 0.83), 0, 1)))
    g = Gear(CLOCK, 44, 2.4, ramp="brass", inner=R_CH + 2.0, top=0.86, dark=(0.10, 0.055, 0.025))
    t.zone = "top"
    t.animated.append(g)
    t.animate("clockrim", g.win(), lambda X_, Y_, k: g.draw(X_, Y_, k / 8.0), 8, 7, 70)
    t.zone = None
    # the hoop
    hoop = np.maximum(R_CH - q, q - (R_CH + 4.2))
    t.paint(sl, E.aa(hoop - 0.7), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(hoop), C.shade(hoop, 1.7, "wall", 0.42), cover=True)
    for k in range(24):
        a = (k + 0.5) * TAU / 24
        rivet(t, CLOCK[0] + (R_CH + 2.1) * math.cos(a), CLOCK[1] + (R_CH + 2.1) * math.sin(a) / ASP, 0.9, "brass")
    # the sky in the glass
    inside = q < R_CH + 0.4
    sx, sy = -11.0, 6.0                                                # the sun, going down
    s = np.hypot(X - sx, (Y - sy) * 1.15)
    hy = np.clip((Y + 34) / 44, 0, 1)
    v = 0.10 + 0.62 * hy ** 1.2 + 0.46 * np.exp(-s / 11.0) + 0.05 * (t.n2[sl] - 0.5)
    for x0, y0, a, b in ((-14, -19, 17, 1.7), (13, -12, 16, 1.5), (-9, -8, 14, 1.2), (17, -1, 13, 1.1), (8, -25, 11, 1.3)):     # bars of cloud, lit from below
        u = (X - x0) / a
        yy = (Y - y0 - 0.9 * np.sin(X * 0.3 + y0)) / (b * np.sqrt(np.clip(1 - u * u, 0.02, 1)))
        v = np.where((np.abs(u) < 1) & (np.abs(yy) < 1), v + 0.16 + 0.16 * yy, v)
    t.paint(sl, inside * 1.0, rc("sky", np.clip(v, 0, 1)), cover=True)
    t.paint(sl, E.aa(s - 4.2), rc("sky", 1.0))
    base = 17.0                                                         # the river's line
    h, far = skyline(X)
    up = base - Y
    warm = np.exp(-s / 13.0)
    t.paint(sl, np.clip((far - up) * 0.9 + 0.5, 0, 1) * (up > -0.5) * (q < R_GL), rc("city", 0.98) * 0.72 + rc("sky", 0.5 + 0.35 * warm) * 0.28)
    t.paint(sl, np.clip((h - up) * 0.9 + 0.5, 0, 1) * (up > -0.5) * (q < R_GL), rc("city", 0.42))
    riv = np.clip((Y - base) / 18, 0, 1)
    rip = np.sin(Y * 2.6 + np.sin(X * 0.3)) > 0.1
    v = 0.60 - 0.36 * riv + 0.10 * rip + 0.42 * np.exp(-((X - sx) / (3 + 0.25 * (Y - base))) ** 2) * (0.5 + 0.5 * rip)
    t.paint(sl, ((Y > base) & (q < R_GL)) * 1.0, rc("sky", np.clip(v, 0, 1)))
    ar = np.abs(np.mod(X + 4, 11) - 5.5)                                 # a bridge
    br = (Y > base - 0.6) & (Y < base + 6) & ((Y < base + 2.0) | (ar > 3.4 - 0.5 * np.clip(base + 4 - Y, 0, 2)))
    t.paint(sl, (br & (q < R_GL)) * 1.0, rc("city", 0.12))
    # the glass's iron: twelve small arches round the edge
    an = (np.mod(th / (TAU / 12) + 0.5, 1) - 0.5) * TAU / 12
    px, py = q * np.cos(an) - 31.0, q * np.sin(an)
    tr = np.where(px > -1, np.abs(np.hypot(px, py) - 7.4) - 0.30, 9)
    tr = np.where(px <= -1, np.abs(np.hypot(px, py) - 7.4) - 0.30, tr)
    t.paint(sl, E.aa(tr) * (q < R_GL) * (q > 23.4) * 0.75, rc("city", 0.55))
    # the chapter ring
    near = np.exp(-np.hypot(X - sx * 3, Y - 20) / 30)
    v = 0.52 + 0.22 * np.clip((Y + 30) / 60, 0, 1) + 0.42 * near - 0.10 * (np.abs(q - 41.5) > 4.6)
    t.paint(sl, (inside & (q > R_GL)) * 1.0, rc("opal", np.clip(v, 0, 1)))
    t.paint(sl, E.aa(np.abs(q - R_GL) - 0.9), rc("city", 0.1))
    mt = (np.abs(np.mod(th * 60 / TAU + 0.5, 1) - 0.5) * TAU / 60 * q < 0.42) & (q > 45.2) & (q < 47)
    t.paint(sl, mt * 0.8, rc("city", 0.1))
    for k in range(12):
        a = -math.radians(30 * k)                                       # from behind, the hours go round to the left
        t.roman((CLOCK[0] + 41.0 * math.sin(a), (c[1] - 41.0 * math.cos(a)) / ASP), ROMAN[k], 7.6, "city", 0.0, math.degrees(a), True, bold=2.0)
    # a gloss across the glass, and its inner edge in shade
    t.paint(sl, 0.30 * np.clip((q - 30) / 6, 0, 1) * (q < R_GL) * ((X * 0.55 + Y * 0.83) < 0), (0.05, 0.03, 0.12))
    m = np.hypot(E.XW - c[0], E.YW - c[1]) < R_CH + 0.2
    t.may.append(("top", m, ["black", "city", "opal"]))
    t.may.append(("top", np.hypot(E.XW - c[0], E.YW - c[1]) < R_GL - 0.6, ["black", "sky", "city"]))


HANDC = (12, 8, 22)


def spade(x, y, deg, length, neck, wide, back, r0=5.0):
    a = math.radians(deg)
    s, q = x * math.sin(a) - y * math.cos(a), np.abs(x * math.cos(a) + y * math.sin(a))
    stem = np.where((s > r0) & (s < neck + 2), 1.15, -9)
    leaf = np.where((s > neck) & (s < length), wide * np.interp((s - neck) / (length - neck), [0, 0.18, 0.40, 0.66, 1], [0.3, 0.86, 1, 0.55, 0.05]), -9)
    tail = np.where((s < -r0) & (s > -back), 1.0 + 0.9 * (-s > back - 3.6), -9)
    return q - np.maximum(np.maximum(stem, leaf), tail)


def hands(t):
    """The minute hand stands at twelve, art. The hour hand has the six places of a night, seven to twelve: under each its pixels
    know the two shades of evening they hide, so it is a whole hand in one place and nothing in the others. Twelve poses, so that a
    pose is an hour; from one to six there is no hand. Its last seven entries are spare."""
    c = T(CLOCK)
    sl = E.bwin([CLOCK], R_GL + 1, "w")
    x, y = E.XW[sl] - c[0], E.YW[sl] - c[1]
    ms = E.bwin([CLOCK], R_CH)
    X, Y = E.XM[ms] - c[0], E.YM[ms] - c[1]
    d = spade(X, Y, 0.0, 43, 31, 2.2, 0)
    small = E.reduce2(t.rgb)
    L = E.oklab(small[sl].reshape(-1, 3)).reshape(small[sl].shape)[..., 0]
    thr = np.tile(E.BAYER4, (H // 4 + 1, 81))[:H, :320][sl]
    mh = spade(x, y, 0.0, 43, 31, 2.2, 0) < 0.4
    taken = mh.copy()
    parts, cols, who = [], [], []
    for k in (0, 7, 8, 9, 10, 11):
        m = (spade(x, y, -30.0 * k, 27.5, 12, 4.3, 0, 6.0) < 0.05) & ~taken
        taken |= m
        v = L[m]
        o = np.argsort(v)
        half = len(o) // 2
        lo, hi = v[o[:half]].mean(), v[o[half:]].mean() + 1e-4
        f = ((v - lo) / (hi - lo) > 0.25 + 0.5 * thr[m]).astype(int)
        parts.append((m, len(cols) + f))
        cols += [small[sl][m][o[:half]].mean(0) * 255, small[sl][m][o[half:]].mean(0) * 255]
        who += [k, k]
    cols, who = cols + [(0, 0, 0)] * 7, who + [-1] * 7
    t.zone = "top"
    i = t.run("hand", len(cols), [[HANDC if w == p else tuple(q) for q, w in zip(cols, who)] for p in range(12)], 500, "state")
    t.zone = None
    for m, f in parts:
        v = t.lab[sl]
        v[m] = i + f
    t.paint(ms, E.aa(d - 0.2), np.array(HANDC) / 255.0)
    r = np.hypot(X, Y)
    t.paint(ms, E.aa(r - 6.0), (0.03, 0.02, 0.06))
    t.paint(ms, E.aa(r - 5.0), C.shade(r - 5.0, 1.5, "brass", C.brushed(X, Y, (0, 0), 0.6)))
    t.paint(ms, E.aa(r - 1.9), rc("ruby", np.clip(0.6 - 0.3 * (X + Y), 0, 1)))
    m = np.hypot(E.XW - c[0], E.YW - c[1]) < 6.4
    t.may.append(("top", m, CN))
    lab = np.hypot(x, y) < 6.0
    t.lab[sl][lab] = 0


def arch(t):
    """The riveted brass arch over the clock, and what is above and beside it: sky, and the roof's iron."""
    c = T(CLOCK)
    sl = E.mwin(0, 0, 320, 100)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - c[0], Y - c[1]
    q, th = np.hypot(x, y), np.arctan2(y, x)
    left = E.sd_poly(X, Y, lines([(-9, 71), (8, 70), (132, 62), (138.5, 66), (146, 52), (160, 38), (150, -9), (-9, -9)]))
    outside = ((q > 90) & (th < 0) & (th > math.radians(-160))) | ((left < 0) & (X > 132)) | ((X > 312) & (y < 6))
    v = 0.05 + 0.42 * np.clip(Y / 95, 0, 1) + 0.10 * (t.n1[sl] - 0.4)
    t.paint(sl, outside * 1.0, rc("sky", np.clip(v, 0, 1)), cover=True)
    rng = np.random.default_rng(5)
    for _ in range(46):
        sx, sy = int(rng.integers(136, 320)), int(rng.integers(0, 60))
        t.px(sx, sy, rc("opal", float(rng.uniform(0.5, 1.0))) if (math.hypot(sx - c[0], sy * ASP - c[1]) > 99) else t.rgb[sy * 2, sx * 2])
    m = np.zeros((H, W), bool)
    m[:100] = E.reduce2(np.pad((outside * 1.0)[..., None], ((0, E.MH - outside.shape[0]), (0, 0), (0, 0))))[:100, :, 0] > 0.5
    t.may.append(("top", m & (E.XW > 134), ["black", "sky", "city", "opal", "iron", "wall", "brass", "copper", "verd"]))
    # the roof's ribs, going up into the dark from the arch
    for a in (-22, -38, -54, -70, -90, -110, -126, -140):
        p0, p1 = arc(CLOCK, 96, a, a + 1, 1)[0], arc(CLOCK, 170, a, a + 1, 1)[0]
        s2 = E.mwin(134, 0, 320, 70)
        d = E.sd_seg(E.XM[s2], E.YM[s2], T(p0), T(p1)) - 1.7
        o2 = outside[:s2[0].stop, s2[1]]
        t.paint(s2, E.aa(d - 0.7) * o2, (0, 0, 0.03), cover=True)
        t.paint(s2, E.aa(d) * o2, C.shade(d, 1.4, "iron", 0.62), cover=True)
    for r in (116, 140):
        d = np.abs(q - r) - 1.2
        t.paint(sl, E.aa(d - 0.7) * outside * (X > 146), (0, 0, 0.03), cover=True)
        t.paint(sl, E.aa(d) * outside * (X > 146), C.shade(d, 1.0, "iron", 0.55), cover=True)
    # the arch itself: a band of brass, 9 thick, its inner edge the wall
    on = (y < 8) & ((X > 300) | (th < math.radians(-0)) ) & (th > math.radians(-163))
    d = np.where(on, np.maximum(88.2 - q, q - 98.0), 9)
    t.paint(sl, E.aa(d - 0.9), (0.01, 0.01, 0.02), cover=True, wall=True)
    lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83)
    prof = 0.52 + 0.10 * np.cos(3 * th + 0.6) + 0.34 * lit * np.where(q > 95.6, 1, 0) - 0.30 * lit * ((q > 91) & (q < 92.6)) - 0.12 * (np.abs(q - 95.3) < 0.5)
    t.paint(sl, E.aa(d), rc("brass", np.clip(prof, 0.05, 1)), cover=True, wall=True)
    t.arch_rivets = [arc(CLOCK, 94, a, a + 1, 1)[0] for a in np.arange(-158, 1, 9.0)]
    for p in t.arch_rivets:
        rivet(t, p[0], p[1], 1.25, "copper")


def cups(t):
    """Three bells seen from above, each on its post, with a ring of light round its lip."""
    t.zone = "top"
    i = t.lamprun("cups", 3, [(255, 214, 110), (255, 150, 90), (150, 236, 206)], [(92, 58, 22), (88, 40, 24), (24, 66, 62)],
                  [[1, 0, 0], [0.4, 0, 0], [0, 0, 1], [0, 0, 0.4], [0, 1, 0], [0, 0.4, 0]], 150)
    t.zone = None
    for n, (p, ramp) in enumerate(zip(CUPS, ("brass", "copper", "verd"))):
        c = T(p)
        sl = E.bwin([p], 26)
        X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1]
        q = np.hypot(X, Y)
        t.paint(sl, 0.75 * np.clip(1 - (np.hypot(X - 4, Y - 7) - 11.5) / 6, 0, 1), (0, 0, 0.02))
        d = q - 12.0
        t.paint(sl, E.aa(d - 0.8), (0.01, 0.01, 0.02), cover=True, wall=True)
        t.paint(sl, E.aa(d), C.shade(d, 1.5, "wall", 0.72), cover=True, wall=True)
        t.paint(sl, E.aa(q - 10.2), (0.02, 0.01, 0.02))
        dm = q - 7.4                                                    # the dome
        lit = -(X * 0.55 + Y * 0.83) / 7.4
        v = 0.50 + 0.42 * lit - 0.22 * (q / 7.4) ** 3 + 0.16 * (np.abs(q - 5.2) < 0.5) + 0.6 * np.exp(-((X + 2.6) ** 2 + (Y + 3.2) ** 2) / 2.2)
        t.paint(sl, E.aa(dm - 0.6), (0.02, 0.01, 0.01))
        t.paint(sl, E.aa(dm), rc(ramp, np.clip(v, 0.05, 1)))
        t.paint(sl, E.aa(q - 1.7), rc("brass", np.clip(0.7 + 0.4 * lit * 3, 0, 1)))
        w = E.bwin([p], 13, "w")
        qw = np.hypot(E.XW[w] - c[0], E.YW[w] - c[1])
        t.label(w, (qw > 7.9) & (qw < 10.3), i + n)


# ================================================================ the cuckoo's house ==
def chalet(t):
    """A carved chalet hung on the tower's wall: a gable of green copper shingles that stands out over the floor,
    oak below it, a works behind the round window, and a door in its side."""
    house = [(-4, 84), (8, 87), (35, 91), (35, 127), (8, 133), (-4, 133)]
    sl = E.mwin(0, 60, 52, 142)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines(house)) - 0.8
    t.paint(sl, 0.65 * np.clip(1 - slide(d, 6, 9) / 7, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.8), (0.01, 0.01, 0.02), cover=True, wall=True)
    e = np.mod(X, 6.5)
    v = 0.56 - 0.34 * (e < 0.8) + 0.12 * (e > 5.4)
    t.paint(sl, E.aa(d), oak(t, X, Y, Y, X, v, sl), cover=True, wall=True)
    # carved bargeboard along the foot
    ft = (133 - np.clip(X - 8, 0, 27) * 6 / 27) * ASP
    k2 = ft - Y
    sc = 4.4 + 1.8 * np.cos(X * TAU / 5.4)
    t.paint(sl, ((k2 < sc) & (d < 0)) * 1.0, rc("copper", np.clip(0.62 + 0.3 * (np.abs(k2 - sc + 0.8) < 0.8) - 0.2 * (k2 < 1), 0, 1)))
    # the round window
    p = CHWIN
    s2 = E.bwin([p], 13)
    X2, Y2 = E.XM[s2] - p[0], E.YM[s2] - p[1] * ASP
    q = np.hypot(X2, Y2)
    t.paint(s2, E.aa(q - 9.6), (0.01, 0.01, 0.02), cover=True)
    r = np.abs(q - 8.6) - 1.4
    t.paint(s2, E.aa(r), C.shade(r, 1.2, "brass", 0.78), cover=True)
    # the doorway
    s3 = E.mwin(20, 94, 37, 126)
    X3, Y3 = E.XM[s3], E.YM[s3]
    dw = E.sd_box(X3, Y3, 25.0, 103 * ASP, 34.4, 118 * ASP) - 0.6
    t.paint(s3, E.aa(dw - 1.8), rc("copper", 0.85), cover=True)
    t.paint(s3, E.aa(dw - 0.4), (0.01, 0.005, 0.01), cover=True)


CHWIN = (13, 113)


def gable(t):
    """The chalet's roof, over the wall and over the ball."""
    sl = E.mwin(0, 58, 56, 112)
    X, Y = E.XM[sl], E.YM[sl]
    before = t.rgb[sl].copy()
    ax, ay = 15.0, 73.5 * ASP
    slope = 0.92
    k = Y - ay - np.abs(X - ax) * slope                                    # down from the ridge, straight down the glass
    d = np.maximum(np.maximum(-k, k - 13.5) * 0.74, np.abs(X - ax) - 28)
    t.paint(sl, 0.7 * np.clip(1 - slide(d, 3, 12) / 5, 0, 1), (0, 0, 0.02))
    in_ = (k > 6) & (Y < 103 * ASP) & (X < 34)                              # the gable's face under it
    face = np.maximum(np.maximum(-k, Y - 99 * ASP), X - 35)
    t.paint(sl, E.aa(face) * in_, oak(t, X, Y, X, Y, 0.50 - 0.3 * (np.mod(Y, 6) < 0.8), sl), cover=True)
    q = np.hypot(X - ax, Y - 97 * ASP)
    t.paint(sl, ((q < 5.6) & (Y < 97.6 * ASP)) * 1.0, rc("brass", np.clip(0.5 + 0.5 * (np.mod(np.arctan2(Y - 97 * ASP, X - ax) * 14 / TAU, 1) > 0.5), 0, 1)), cover=True)
    t.paint(sl, (q < 2.2) * 1.0, rc("ruby", 0.8), cover=True)
    t.paint(sl, ((k > 13) & (k < 17)) * E.aa(face) * 0.6, (0, 0, 0.01))
    t.paint(sl, E.aa(d - 0.9), (0.01, 0.01, 0.02), cover=True)
    s = (X - ax) / 0.74
    v = np.zeros(X.shape, np.float32)
    for r in (2, 1, 0):
        u = np.mod(s + 3.5 * (r % 2), 7.0) - 3.5
        edge = 4.8 + 4.4 * r - 1.8 * (np.abs(u) / 3.5) ** 2
        m = k < edge
        g = 0.44 + 0.13 * (X < ax) + 0.22 * (k - 4.4 * r) / 4.6 - 0.45 * (np.abs(k - edge) < 0.7) - 0.25 * (np.abs(np.abs(u) - 3.5) < 0.45)
        v = np.where(m, g, v)
    v = np.where(k > 13.5 - 1.8, 0.96, v)
    t.paint(sl, E.aa(d), rc("verd", np.clip(v, 0, 1)), cover=True)
    # the ridge: a brass cap and a ball
    s2 = E.bwin([(15, 73)], 9)
    X2, Y2 = E.XM[s2] - ax, E.YM[s2] - ay
    b = np.minimum(np.hypot(X2, Y2 + 3.6) - 2.4, np.maximum(np.abs(X2) - 1.3, np.abs(Y2 + 0.5) - 3))
    solid(t, s2, b, "brass", 0.78, 1.2, sh=0)
    t.roofmask = (sl, np.abs(t.rgb[sl] - before).max(-1) > 0.02)


BIRD = (52, 110)


def cuckoo(t):
    """Four poses: shut, ajar, half out, right out on its lazy tongs with its beak open."""
    sl = E.mwin(20, 94, 66, 126)
    X, Y = E.XM[sl], E.YM[sl]
    cy = 110.5 * ASP
    DK = np.array((0.02, 0.01, 0.02))
    BL, BD, CR, RD, BR, OK, OH = (rc("blue", 0.72), rc("blue", 0.36), rc("brass", 0.95), rc("ruby", 0.95), rc("brass", 0.62), rc("oak", 0.95), rc("oak", 0.45))

    def bird(x0, gape):
        """Cuckoo in profile, facing right; x0 is its middle. Few flat colours."""
        x, y = X - x0, Y - cy
        rgb = np.zeros(X.shape + (3,), np.float32) + DK
        body = E.sd_ell(x, y, (-0.5, 1.8), 8.2, 5.4)
        head = np.hypot(x - 3.8, y + 4.0) - 4.6
        tail = np.maximum(np.abs(y - 1.5 + 0.5 * (x + 8)) - 1.8, np.maximum(x + 5, -x - 12))
        d = np.minimum(np.minimum(body, head), tail)
        bk = np.minimum(E.sd_poly(x, y, [(6.6, -7.4), (13.0, -6.6 - gape), (7.4, -3.4)]), E.sd_poly(x, y, [(7.0, -4.4), (12.0, -2.8 + gape), (6.4, -0.6)]))
        a = E.aa(np.minimum(d, bk) - 1.0)
        rgb = np.where((d < 0)[..., None], np.where(((x * 0.4 + y) < -1.0)[..., None], BL, BD), rgb)
        rgb = np.where(((d < 0) & (y > 1.6) & (x > -2.5 - 0.0 * y) & (body < -0.4) | ((d < 0) & (x > 4.4) & (y > -2.8)))[..., None], CR, rgb)
        wing = E.sd_ell(x, y, (-3.0, 1.6), 5.0, 2.6)
        rgb = np.where((np.abs(wing) < 0.5)[..., None], DK, np.where((wing < 0)[..., None], BL, rgb))
        rgb = np.where((bk < 0)[..., None], RD, rgb)
        eye = np.hypot(x - 4.9, y + 4.9)
        rgb = np.where((eye < 1.7)[..., None], CR, rgb)
        rgb = np.where((eye < 0.9)[..., None], DK, rgb)
        return rgb, a
    fr = []
    for k in range(4):
        rgb, al = np.zeros(X.shape + (3,), np.float32) + DK, np.zeros(X.shape, np.float32)

        def lay(c, a):
            nonlocal rgb, al
            rgb = np.where((a > 0.02)[..., None], c, rgb) if np.ndim(c) == 3 else np.where((a > 0.5)[..., None], np.asarray(c), rgb)
            al = np.maximum(al, a)
        door = E.sd_box(X, Y, 25.0, 103 * ASP, 34.4, 118 * ASP)
        lay(DK, (door < 0.4) * 1.0)
        if k >= 2:
            x1 = {2: 41.0, 3: 51.6}[k]
            z = np.abs(np.mod((X - 28) / 5.0, 2.0) - 1.0) * 5 - 2.5         # the lazy tongs
            tong = np.minimum(np.abs(Y - cy - 2 - z), np.abs(Y - cy - 2 + z)) - 0.8
            lay(BR, ((tong < 0) & (X > 28) & (X < x1 - 3)) * 1.0)
            c, a = bird(x1, 2.0 if k == 3 else 0.0)
            lay(c, a)
        if k <= 1:                                                         # two leaves, a heart cut in them
            w = 9.4 / 2 if k == 0 else 2.6
            for sg, x0 in ((1, 25.0), (-1, 34.4)):
                u = (X - x0) * sg
                m = (door < 0) & (u > 0) & (u < w)
                lay(np.where((np.abs(u - w + 0.4) < 0.45)[..., None], OH, OK), m * 1.0)
                lay(OH, (m & (np.abs(np.abs(Y - cy) - 5.4) < 0.5)) * 1.0)
            if k == 0:
                x, y = np.abs(X - 29.7), Y - cy + 1.5
                lay(RD, ((np.hypot(x - 1.2, y + 0.4) < 1.5) | ((y > -0.2) & (x + y * 0.9 < 2.8))) * 1.0)
            else:                                                          # an eye, waiting
                lay(CR, (np.hypot(X - 29.9, Y - cy + 3) < 1.3) * 1.0)
        fr.append((rgb, al))
    t.zone = "top"
    t.poses("cuckoo", sl, fr, 12, 220, key=(RD, CR))
    t.zone = None


# =============================================================== the pendulum's case ==
def drive(t):
    """The works between the clock and the pendulum: the wheels that turn the clock's rim, in a cut-away."""
    ring = Gear(CLOCK, 44, 2.4, way=1)
    a = ring.drive(20, 45, ramp="brass")
    b = ring.drive(16, 139, ramp="wall")
    c = ring.drive(12, 92, ramp="copper")
    a2 = a.drive(12, 88, ramp="wall")
    b2 = b.drive(20, 50, ramp="brass")
    for w in (a, b, c, a2, b2):
        dress(w)
    t.zone = "top"
    # below the clock: the pendulum's fan, and round each wheel that drives the rim
    cx, cy = T(CLOCK)
    p = T(PIV)
    x, y = E.XW - p[0], E.YW - p[1]
    r, an = np.hypot(x, y), np.abs(np.arctan2(x, y))
    t.swept = ((r > PLEN - BOB - 1) & (r < PLEN + BOB + 1) & (an < AMP)) | (np.hypot(np.abs(x) - PLEN * math.sin(AMP), y - PLEN * math.cos(AMP)) < BOB + 1) | ((r < PLEN) & (an < AMP + 3.0 / (r + 1)))
    t.case = np.full((E.MH, E.MW), 9.0, np.float32)
    s4 = E.mwin(128, 96, 320, 234)
    X, Y = E.XM[s4], E.YM[s4]
    fan = np.hypot(X - p[0], Y - p[1] + 2) - (PLEN + 15)
    ang = np.arctan2(X - p[0], Y - p[1] + 30)
    d = np.maximum(np.maximum(fan, (np.abs(ang) - 0.56) * np.hypot(X - p[0], Y - p[1] + 30)), 126 * ASP - Y)
    for w in (a, b, a2, b2):
        d = np.minimum(d, np.hypot(X - T(w.c)[0], Y - T(w.c)[1]) - w.tip - 3)
    d = np.maximum(d, X - 309)
    t.case[s4] = d
    ticker(t, s4, d, [(b2, 0.50), (a2, 0.50), (a, 0.52), (b, 0.52), (c, 0.55)], 0.52, (E.YW < 199 * ASP) & ~t.swept, "works", (0, 1, 2, 3), 85)
    lip(t, s4, d, "brass", 2.0, 0.34)
    t.zone = None
    # under the bells: each stands on the arbor of a wheel, and the wheels are geared together
    e = wheel(CUPS[0], 20, 2.6, "brass", way=-1)
    q0, q1 = T(CUPS[0]), T(CUPS[1])
    away, need = math.hypot(q1[0] - q0[0], q1[1] - q0[1]), (16 * 2.6 + 0.25, 12 * 2.6 + 0.25)
    turn = math.acos((need[0] ** 2 + away ** 2 - need[1] ** 2) / (2 * need[0] * away)) if away < sum(need) else 0.0
    f = dress(e.drive(12, math.degrees(math.atan2(q1[1] - q0[1], q1[0] - q0[0]) + turn)))
    fc = T(f.c)
    g = dress(f.drive(12, math.degrees(math.atan2(q1[1] - fc[1], q1[0] - fc[0]))))
    h = wheel(CUPS[2], 16, 2.6, "brass", way=1)
    s5 = E.mwin(8, 74, 156, 212)
    X5, Y5 = E.XM[s5], E.YM[s5]
    d5 = np.min([np.hypot(X5 - T(w.c)[0], Y5 - T(w.c)[1]) - w.tip - 2.6 for w in (e, f, g, h)], 0)
    d5 = np.maximum(d5, -E.sd_box(X5, Y5, 34, 98 * ASP, 65, 121.5 * ASP))       # the cuckoo keeps its piece of floor
    bird = (E.XW < 66) & (E.YW > 98 * ASP) & (E.YW < 122 * ASP)
    ticker(t, s5, d5, [(f, 0.5), (e, 0.5), (g, 0.5), (h, 0.5)], 0.5, move=~bird)
    lip(t, s5, d5, "iron", 2.4, 0.72)


CUPS = ((46, 156), (82, 104), (122, 178))


def pendulum(t):
    """Drawn to the layout's numbers: frame k is amp * sin(2 pi k / 24). It has eleven places. A pixel is known by
    WHICH places it is brass in; twenty-one such sets draw it whole everywhere, and each set's colour is what a lens
    lit from the upper left has there at that moment, so that the light stays put while the brass goes by."""
    p = T(PIV)
    w = E.wwin(150, 140, 294, 234)
    X, Y = E.XM[E.mwin(150, 140, 294, 234)], E.YM[E.mwin(150, 140, 294, 234)]
    on, lit = [], []
    for k in range(-6, 7):
        a = AMP * math.sin(TAU * k / 24)
        x, y = X - p[0], Y - p[1]
        x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        q = np.hypot(x, y - PLEN)
        rod = np.maximum(np.abs(x) - 2.0, np.maximum(4 - y, y - PLEN))
        d = np.minimum(rod, q - BOB)
        l2 = -((X - p[0] - PLEN * math.sin(a)) * 0.55 + (Y - p[1] - PLEN * math.cos(a)) * 0.83) / BOB
        v = np.where(q < BOB, 0.62 + 0.72 * l2, 0.70 - 0.10 * x)
        sh = (X.shape[0] // 2, 2, X.shape[1] // 2, 2)
        on.append((d < 0).reshape(sh).mean((1, 3)) > 0.5)
        lit.append(v.reshape(sh).mean((1, 3)))
    on, lit = np.array(on), np.array(lit)
    ground = np.array((0.012, 0.012, 0.026))
    m = on.any(0) & (t.cover_w()[w] < 0.5) & (t.lab[w] == 0)
    t.stamp(w[1].start, w[0].start, t.swept[w] & (t.cover_w()[w] < 0.5), ground)      # an even dark: no edge shows where it has been
    on[0], on[12], lit[0], lit[12] = on[1], on[11], lit[1], lit[11]         # the last place at each end is a pixel from the one before: one place
    P = on[:, m].T.astype(np.float32)
    wt = np.where(np.hypot(X - p[0], Y - p[1])[::2, ::2] < PLEN - BOB, 1.3, 1.0)      # the rod is thin: it cannot spare a pixel
    lab, cen = pick_sets(P, 21, wt[m])
    L = lit[:, m].T
    cols = np.zeros((len(cen), 13, 3))
    for k in range(len(cen)):
        for q in range(13):
            if cen[k][q] < 0.5:
                cols[k, q] = ground
            else:
                mm = (lab == k) & (P[:, q] > 0.5)
                cols[k, q] = rc("brass", np.clip(L[mm, q].mean() if mm.any() else 0.6, 0.3, 1))
    order = [6 + (k if k <= 6 else 12 - k if k <= 18 else k - 24) for k in range(24)]
    i = t.run("pendulum", len(cen), [[tuple(255 * c) for c in cols[:, q]] for q in order], 83)
    t.lab[w][m] = i + lab
    print("  pendulum   %5d px, %d colours, %.1f%% of its pixels right at every place" % (m.sum(), len(cen), 100 * (np.abs(P - cen[lab]).sum(1) < 0.5).mean()))


LEG = ((8.4, 4.2), (71.0, 86.0))                                        # a leg of the pendulum's case, true units from its pivot


def pend_top(t):
    """The bracket it hangs from: a cock of blued steel and brass between the clock and the case. And the case's two legs, just
    clear of where the bob goes: the wheels beside it go behind them."""
    p = T(PIV)
    sl = E.mwin(150, 146, 302, 228)
    for sg in (-1, 1):
        X, Y = (E.XM[sl] - p[0]) * sg, E.YM[sl] - p[1]
        q = E.sd_seg(X, Y, LEG[0], LEG[1])
        d = np.maximum(q - np.interp(Y, (LEG[0][1], LEG[1][1]), (1.3, 2.1)), t.case[sl] + 2.0)
        solid(t, sl, d, "iron", 0.66, 1.1, sh=0.45, by=(2, 3), soft=3)
        t.paint(sl, E.aa(q - 0.45) * (d < -0.3), rc("brass", 0.42), cover=True)
    x, y = np.abs(E.XW - p[0]), E.YW - p[1]
    t.inside = (y > LEG[0][1]) & (y < 60) & (x < LEG[0][0] + (y - LEG[0][1]) * (LEG[1][0] - LEG[0][0]) / (LEG[1][1] - LEG[0][1]))        # between them it is dark
    m = t.inside & ~t.swept & (t.cover_w() < 0.5)
    t.stamp(0, 0, m, (0.012, 0.012, 0.026), cover=True)
    sl = E.mwin(202, 138, 250, 162)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines([(210, 145), (242, 145), (234, 151), (231, 156), (221, 156), (218, 151)])) - 1.0
    solid(t, sl, d, "iron", 0.72, 1.4)
    for x in (213.5, 238.5):
        rivet(t, x, 147, 1.4)
    t.screw((PIV[0], PIV[1]), 3.0, "brass", 0.4, cover=True)


# ==================================================================== the music box ==
BOX = [(42, 266), (114, 246), (124, 292), (52, 314)]                    # what the ball meets (layouts.json's walls, 2 thick)
LA, LB = 76.3, 57.3                                                     # its sides, true units
TALL = 21.0                                                             # how tall its front stands, true units
STRAPS = (0.34, 0.66)                                                   # where along the front
MOUTH, SUN = 42.5, 18.5                                                 # along the lid: the mouth, under the rail's trapdoor, and the sun
SONGS = ((65.0, 301.5), (88.0, 294.5), (111.0, 287.5))                  # the songs' lamps, in its front
PADDLE = (33, 286)                                                      # the spinner on the drum's arbor: its left cheek, and the line of its middle
SCREW = ((146.0, 279.4), (123.2, 275.7))                                # the last of the line shaft, down to the gland
DRUM = (13.0, 62.0, 22.0, 5.4, 2.6)                                     # along the box from, to; down it; radius; from one ring of pins to the next
COMB = (DRUM[0] + 1.6, DRUM[1] - 1.4, 28.4)                             # from, to; down the box to the tips of its teeth
SUNG = np.random.default_rng(29).random(64) < 0.66                      # which rings have a pin on this side
FIRST = np.random.default_rng(12).integers(0, 5, 64)                    # and how far round each one's is
DARK = (0.004, 0.004, 0.010)


def boxframe(sl, grid="m"):
    """The box's own coordinates, true units: u along it, w from the lid's edge down its front."""
    X, Y = (E.XM[sl], E.YM[sl]) if grid == "m" else (E.XW[sl], E.YW[sl])
    o = T(BOX[0])
    e1, e2 = (72.0, -25.2), (10.0, 56.4)
    det = e1[0] * e2[1] - e1[1] * e2[0]
    x, y = X - o[0], Y - o[1]
    return (x * e2[1] - y * e2[0]) / det * LA, (e1[0] * y - e1[1] * x) / det * LB


def musicbox(t):
    """An oak cabinet, seen a little from above. The lid's lining is ruby silk, with a mouth in its edge under the rail's
    trapdoor: the ball goes in there. Then the drum and its comb; and a front, with the songs' lamps for its stops and two
    iron straps down to the floor. The drum's arbor comes out at the left (spinner()), the drive goes in at the right."""
    sl = E.bwin(BOX, 24)
    X, Y = E.XM[sl], E.YM[sl]
    u, w = boxframe(sl)
    d = E.sd_poly(X, Y, lines(BOX)) - 2.0
    on = d < 0

    def put(m, c, k=1.0):
        t.paint(sl, (m.astype(np.float32) if m.dtype == bool else m) * on * k, c, cover=True)

    def box(u0, w0, u1, w1, r=0.0):
        return E.sd_box(u, w, u0 + r, w0 + r, u1 - r, w1 - r) - r
    foot = lambda f: (52 + 72 * f, 314 - 22 * f)                          # noqa: E731  a place along the front's foot
    # ---- on the floor: the straps' feet, flush, and its shadow
    for f in STRAPS:
        x0, y0 = T(foot(f))
        tab = E.sd_box(X, Y, x0 - 3.6, y0 - 2, x0 + 3.6, y0 + 10.0) - 0.8
        t.paint(sl, 0.7 * np.clip(1 - slide(tab, 3, 4) / 3, 0, 1) * (d > 0), DARK)
        t.paint(sl, E.aa(tab - 0.9) * (d > 0), DARK)
        t.paint(sl, E.aa(tab) * (d > 0), C.shade(tab, 1.1, "iron", 0.74))
    t.paint(sl, 0.80 * np.clip(1 - slide(d, 13, 14) / 11.0, 0, 1) * (d > -1), DARK)
    t.paint(sl, 0.9 * np.clip(1 - d / 2.6, 0, 1) * (d > -1), DARK)
    for f in STRAPS:
        rivet(t, foot(f)[0], foot(f)[1] + 5.4, 1.7, "iron", cover=False)
    # ---- the oak: a sliver of its left side, the front, the plinth
    put(E.aa(d), DARK)
    A_, B_, C_, D_ = lines(BOX)
    Cu, Du = (C_[0], C_[1] - TALL), (D_[0], D_[1] - TALL)
    top = E.sd_poly(X, Y, [A_, B_, Cu, Du]) - 1.6
    front = E.sd_poly(X, Y, [Du, Cu, C_, D_]) - 1.4
    side = E.sd_poly(X, Y, [A_, Du, D_]) - 1.6
    h = Y - (314 * ASP - 26.4 * (X - 52) / 72.0)                          # above the front's foot: negative
    put(E.aa(side), oak(t, X, Y, Y, X, 0.16, sl))
    put(E.aa(front), oak(t, X, Y, X * 0.94 - Y * 0.34, h, 0.42 - 0.011 * (h + TALL), sl))
    put((front < 0) & (h > -1.6), oak(t, X, Y, X, h, 0.24, sl))
    put((front < 0) & (np.abs(h + 1.5) < 0.45), rc("oak", 0.85))
    put((front < 0) & (h < -TALL + 2.0), rc("oak", 0.95))                 # the lit lip of the top
    put((front < 0) & (np.abs(h + TALL - 2.5) < 0.5), DARK)
    # ---- the open top: a rim, and what is in it
    put(E.aa(top), oak(t, X, Y, u, w, 0.74, sl))
    put(E.aa(np.abs(top + 1.0) - 0.45), rc("brass", 0.52))
    put(E.aa(top + 2.9), DARK)
    body, on = on, on & (top + 3.4 < 0)
    lid = box(1.4, 1.6, LA - 1.4, 14.2, 0.2)
    put(E.aa(lid - 0.9), DARK)
    fold = 0.40 + 0.24 * np.sin(u * 0.80 + 0.6 * np.sin(w * 0.45)) + 0.05 * np.sin(u * 2.3)
    put(E.aa(lid), rc("ruby", np.clip(fold * (0.55 + 0.45 * np.clip(-lid / 4.5, 0, 1)) * 1.25, 0, 0.78)))
    ox, oy = u - SUN, w - 14.0                                            # the sun comes up on one side of the mouth
    q, th = np.hypot(ox, oy), np.arctan2(oy, ox) * 22 / TAU
    ray = (np.abs(np.mod(th, 1) - 0.5) < np.interp(q, [5.2, 14.0], [0.40, 0.08])) & (q < 11.0 + 3 * (np.mod(np.floor(th), 2) == 0)) & (q > 6.0)
    put(ray & (lid < -0.6), rc("brass", np.clip(0.80 - 0.018 * q, 0, 1)))
    put((q < 6.0) & (lid < -0.3), rc("brass", 0.18))
    put((q < 5.2) & (lid < -0.3), rc("brass", np.clip(0.80 - 0.055 * (ox + oy + 5.2 * 0.4), 0.2, 0.97)))
    for su, sw, k in ((59.0, 9.4, 0.86), (68.6, 6.6, 1.1)):               # and the stars go down on the other
        q, th = np.hypot(u - su, w - sw), np.arctan2(w - sw, u - su)
        put(q < k * (1.8 + 2.3 * np.abs(np.cos(2.5 * th)) ** 3), rc("brass", 0.78))
    put(np.abs(w - 14.8) < 0.8, rc("brass", 0.46))                        # its hinge
    put(w > 15.6, rc("brass", np.clip(0.13 + 0.04 * np.sin(u * 2.2) * np.sin(w * 1.9), 0, 1)))                              # the bedplate, in shade
    put(np.clip(1 - (w - 15.6) / 4.0, 0, 1) * (w > 15.6), DARK, 0.7)
    put(np.clip(1 - (u - 1.8) / 5.0, 0, 1) * (w > 15.6), DARK, 0.7)
    # ---- the drum: turned brass on an arbor, between two copper ends. Its pins are barrel()'s
    u0, u1, bc, r, pitch = DRUM
    z = np.clip((w - bc) / r, -1, 1)
    put(np.clip(1 - box(u0, bc - r + 3, u1 + 1, bc + r + 4) / 3, 0, 1), DARK, 0.8)
    a = box(6, bc - 1.4, 70, bc + 1.4)
    put(E.aa(a - 0.8), DARK)
    put(E.aa(a), rc("wall", np.clip(0.66 - 0.32 * (w - bc), 0.05, 0.95)))
    v = 0.46 - 0.34 * z - 0.20 * z ** 2 + 0.30 * np.exp(-((z + 0.45) / 0.15) ** 2) + 0.03 * np.sin(u * 2.4)
    put(E.aa(box(u0, bc - r, u1, bc + r) - 0.8), DARK)
    put(E.aa(box(u0, bc - r, u1, bc + r)), rc("brass", np.clip(v, 0.04, 0.96)))
    for e in (u0 - 0.6, u1 + 0.6):
        p = box(e - 1.4, bc - r - 1.4, e + 1.4, bc + r + 1.4)
        z = np.clip((w - bc) / (r + 1.4), -1, 1)
        put(E.aa(p - 0.7), DARK)
        put(E.aa(p), rc("copper", np.clip(0.50 - 0.40 * z - 0.16 * z ** 2 + 0.36 * np.exp(-((z + 0.45) / 0.16) ** 2), 0.05, 1)))
    # ---- the comb: a tooth for each ring of pins, all ground from one plate of steel
    c0, c1, tip = COMB
    end = 57.3 - TALL * 0.985 - 2.0
    teeth, cu = (u > c0) & (u < c1), np.mod(u - c0, pitch)
    put(teeth & (w > tip - 0.9) & (w < end + 0.8), DARK)
    put(teeth & (w > tip) & (w < end) & (cu < pitch * 0.62), rc("wall", np.clip(0.66 - 0.045 * (w - tip) - 0.12 * (cu > pitch * 0.4), 0.05, 0.9)))
    put(E.aa(box(c0 - 1.2, end - 2.6, c1 + 1.2, end + 0.4)), rc("wall", np.clip(0.60 - 0.12 * (w - end + 2.6), 0.05, 0.9)))
    for k in range(3):
        put(np.hypot(u - (c0 + (c1 - c0) * (0.12 + 0.38 * k)), w - end + 1.3) < 1.0, rc("blue", 0.35))
    # ---- the mouth: a hole into the box, as wide as a ball. Its far edge just ends in the dark; the near one has a thin lit
    # lip, which the ball rolls over. The hole itself is the rail's trapdoor's colours (barrel()): they open and shut as one
    on = body
    m = mouth(u, w)
    near = np.clip((w - 2.4) / 3.6, 0, 1)
    put(E.aa(m - 2.0) * (w > 2.0), DARK)
    put((m < 1.4) & (near > 0), rc("brass", 0.22 + 0.62 * near))
    put(E.aa(m), DARK)
    # ---- the straps, down the front
    for f in STRAPS:
        x0 = foot(f)[0]
        st = np.maximum(np.abs(X - x0) - 2.0, front + 0.2)
        put(E.aa(st - 0.8), DARK)
        put(E.aa(st), rc("iron", np.clip(0.60 - 0.12 * (X - x0), 0, 1)))
        for hh in (-TALL + 3.2, -3.0):
            rivet(t, x0, (314 * ASP - 26.4 * f + hh) / ASP, 1.1, "iron")
    put(E.aa(np.abs(front + 0.6) - 0.45) * (h > -TALL + 1), rc("brass", 0.38))
    # ---- where the drum's arbor comes out of the side: a brass boss
    on = np.ones(d.shape, bool)
    boss = np.maximum(np.hypot((u + 1.4) * 1.5, w - bc) - 4.4, u - 0.8)
    put(E.aa(boss - 0.8), DARK)
    put(boss < 0, C.shade(boss, 1.3, "brass", 0.56, 0.05, 1.0))
    drive_screw(t)


def mouth(u, w):
    """Its field: square at the far edge, round at the near corners."""
    return np.where(w < 3.4, np.maximum(np.abs(u - MOUTH) - 9.2, 0.3 - w), E.sd_box(u, w, MOUTH - 7.0, 0, MOUTH + 7.0, 4.2) - 2.2)


def along(X, Y):
    """The screw's own coordinates: a along it, from the bevel wheel; b across it, + is up; and its length."""
    A, B = T(SCREW[0]), T(SCREW[1])
    ln = math.hypot(B[0] - A[0], B[1] - A[1])
    ux, uy = (B[0] - A[0]) / ln, (B[1] - A[1]) / ln
    return (X - A[0]) * ux + (Y - A[1]) * uy, (X - A[0]) * uy - (Y - A[1]) * ux, ln


def drive_screw(t):
    """What drives the box: threaded steel, off the line shaft's bevel wheel, and the copper gland it goes in by."""
    sl = E.bwin([(120, 272), (149, 283)], 6)
    a, b, ln = along(E.XM[sl], E.YM[sl])
    rod = np.maximum(np.abs(b) - 3.0, np.maximum(-a, a - ln))
    t.paint(sl, E.aa(rod - 0.9), DARK, cover=True)
    t.paint(sl, E.aa(rod), rc("wall", np.clip(0.32 + 0.13 * b, 0.06, 0.72)), cover=True)
    t.paint(sl, E.aa(rod) * (np.mod(a + 0.8 * b, 5.0) < 1.6), DARK, cover=True)
    for c, half, r in ((ln - 0.6, 1.7, 7.4), (ln - 3.6, 1.6, 5.2)):
        g = E.sd_box(a, b, c - half, -r, c + half, r) - 0.4
        t.paint(sl, E.aa(g - 0.8), DARK, cover=True)
        t.paint(sl, E.aa(g), rc("copper", np.clip(0.48 + 0.055 * b + 0.30 * np.exp(-((b - 0.45 * r) / 1.1) ** 2), 0.05, 1)), cover=True)


def paddle():
    """The spinner's own pixels, by hand, for at this size a slope is a stair: a window, and in it how far along the axle a
    pixel is (0 to 8, the cheeks 0 and 8; -1: not on it) and which row of the wheel (-6 to 6). It rises a line every three
    columns, as the drum does, and leans a column to either side."""
    x0, y0 = PADDLE
    y, x = np.mgrid[y0 - 10:y0 + 11, x0 - 4:x0 + 14]
    i = x - x0 - np.where(y - y0 < -2, -1, np.where(y - y0 > 2, 1, 0))
    k = y - y0 + np.clip(i, 0, 8) // 3 - 1
    return (slice(y0 - 10, y0 + 11), slice(x0 - 4, x0 + 14)), np.where((i >= 0) & (i <= 8) & (np.abs(k) <= 6), i, -1), k


def spinner(t):
    """A paddle wheel across the alley, on the drum's own arbor and in the box's own space: it leans as the drum does. A
    bearing by the rail, two copper cheeks. It turns with the drum (barrel()), so a ball that goes by must turn the drum."""
    sl = E.mwin(24, 272, 48, 300)
    u, w = boxframe(sl)
    w = w - DRUM[2]
    big = lambda m: np.repeat(np.repeat(m, 2, 0), 2, 1)                   # noqa: E731
    win, i, k = paddle()
    ms = E.mwin(win[1].start, win[0].start, win[1].stop, win[0].stop)
    on = np.pad(i >= 0, 1)
    ring = (on[:-2, 1:-1] | on[2:, 1:-1] | on[1:-1, :-2] | on[1:-1, 2:]) & (i < 0)
    fall = np.pad(i >= 0, ((3, 0), (2, 0)))[:-3, :-2] | np.pad(i >= 0, ((2, 0), (1, 0)))[:-2, :-1]
    t.paint(ms, 0.55 * big(fall), DARK)
    for d, line, ramp, v in ((E.sd_box(u, w, -16.6, -1.0, -2.0, 1.0), 0.8, "wall", np.clip(0.72 - 0.28 * w, 0, 0.95)),
                             (E.sd_box(u, w, -15.8, -3.4, -15.2, 3.4) - 0.6, 0.8, "brass", np.clip(0.62 - 0.06 * w, 0, 1))):
        t.paint(sl, E.aa(d - line), DARK, cover=True)
        t.paint(sl, E.aa(d), rc(ramp, v), cover=True)
    t.paint(ms, big(ring).astype(np.float32), DARK, cover=True)
    t.paint(ms, big(i >= 0).astype(np.float32), rc("copper", big(np.clip(0.62 - 0.06 * k, 0, 1))), cover=True)


def barrel(t):
    """All that turns with the drum, in five colours that are ONE history at five times: a pin, the shade behind it, brass.
    A pixel's index is its place in the turn: so a tooth rings as its pin goes by, and the wheel at the drum's end and the
    spinner's blades are the same five. (The drive's screw is on the big wheels' own four: it never stops.)"""
    prof = [tuple(255 * c for c in rc("brass", v)) for v in (1.0, 0.08, 0.39, 0.44, 0.48)]
    i = t.run("barrel", 5, [[prof[(p + f) % 5] for p in range(5)] for f in range(5)], 150)
    win = (slice(236, 322), slice(36, 160))
    u, w = boxframe(win, "w")
    lab = np.zeros(u.shape, int)
    u0, u1, bc, r, pitch = DRUM
    turn = 1.45 * 5 / math.pi                                             # places a radian: a ring's pins stand a little under half a turn apart
    z = np.clip((w - bc) / r, -1, 1)
    ring = np.clip(np.floor((u - u0 - 1.6) / pitch).astype(int), 0, 63)
    m = (u > u0 + 1.6) & (u < u1 - 1.4) & (np.abs(z) < 0.9) & (np.mod(u - u0 - 1.6, pitch) < pitch * 0.50) & SUNG[ring]
    lab[m] = i + np.mod(FIRST[ring] - np.floor(np.arcsin(z) * turn).astype(int), 5)[m]
    c0, c1, tip = COMB
    m = (u > c0) & (u < c1) & (w > tip) & (w < tip + 1.7) & (np.mod(u - c0, pitch) < pitch * 0.62) & SUNG[ring]
    lab[m] = i + np.mod(FIRST[ring] - int(math.floor(0.95 * math.pi / 2 * turn)) - 1, 5)[m]
    z = (w - bc) / 5.6                                                    # the wheel at its end, on its edge
    m = (np.abs(u - 67.4) < 1.8) & (np.abs(z) < 1)
    lab[m] = i + np.mod(-np.floor(np.arcsin(np.clip(z, -1, 1)) * 3.2 * 5 / math.pi).astype(int), 5)[m]
    v = t.lab[win]
    m = (lab > 0) & (v == 0) & ~t.overhead[win]
    v[m] = lab[m]
    # the paddle wheel
    win, along_, k = paddle()
    m = (along_ > 0) & (along_ < 8)
    t.lab[win][m] = (i + np.mod(-np.floor(np.arcsin(np.clip(k / 6.5, -1, 1)) * 3.0 * 5 / math.pi + 0.5).astype(int), 5))[m]
    # the mouth: the trapdoor's own three colours. Shut, its brass; open, the dark, and a dim edge of the inside at the bottom
    win = (slice(244, 272), slice(66, 100))
    u, w = boxframe(win, "w")
    trap = t.runs["trapbox"]
    shut, open_ = (lum(np.array(f, np.float32)) for f in trap["frames"])
    m = mouth(u, w) < -0.2
    t.lab[win][m] = trap["start"] + int(open_.argmin())
    t.lab[win][m & (w > 5.0)] = trap["start"] + int(shut.argmin())
    # the gold in the screw's thread
    win = E.bwin([(120, 272), (149, 283)], 2, "w")
    a, b, ln = along(E.XW[win], E.YW[win])
    m = (np.abs(b) < 2.9) & (a > 0.5) & (a < ln - 5.6) & (np.mod(a + 0.8 * b, 5.0) < 1.6) & (t.lab[win] == 0)
    t.lab[win][m] = (t.runs["train"]["start"] + np.floor((b + 2.9) / 1.46).astype(int) % 4)[m]


# =========================================================================== the owl ==
OWLUP, OWLX = 20, 3                                                               # her numbers are the first layout's; she sits this much higher, and to the right
OX, OY = 296.5, 279.0                                                   # between her eyes
EYES = ((285.6, 280), (307.4, 280))
REYE = 8.6


def owl(t):
    """She leans out of her niche to look: her head is over the floor, her folded wing is the wall."""
    sl = E.mwin(240, 236, 320, 372)
    X, Y = E.XM[sl], E.YM[sl]
    niche = E.sd_poly(X, Y, lines([own(p) for p in ((330, 228), (312, 236), (286, 250), (284, 276), (288, 322), (312, 340), (330, 344))]))
    t.paint(sl, 0.6 * np.clip(1 - slide(niche, 4, 8) / 8, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(niche), rc("oak", np.clip(0.10 + 0.2 * (t.n2[sl] - 0.4) + 0.10 * (np.mod(Y, 8) < 0.8), 0, 1)), cover=True)
    # the head's shadow on the floor, well below it: she is above
    head = E.sd_ell(X, Y, (OX, OY * ASP), 26, 21.5)
    t.paint(sl, 0.62 * np.clip(1 - slide(head, 0, 22) / 7, 0, 1) * (niche > 0), (0, 0, 0.02))
    # body: an egg of small brass plates, rows over rows
    bx, by = 303.0, 322 * ASP
    body = np.maximum(E.sd_ell(X, Y, (bx, by), 20.5, 34.0), -E.sd_poly(X, Y, lines([(278, 250), (290, 274), (284, 300), (288, 346), (278, 350)])) * 0 - 99)
    t.paint(sl, E.aa(body - 1), (0.02, 0.01, 0.01), cover=True)
    row = np.floor((Y - by) / 5.6)
    val = np.full(X.shape, 0.2, np.float32)
    done = np.zeros(X.shape, bool)
    for dj in (-1, 0, 1):
        j = row + dj
        off = np.mod(j, 2) * 3.7
        cx = np.round((X - bx - off) / 7.4) * 7.4 + off + bx
        q = np.hypot(X - cx, (Y - by - j * 5.6) * 0.86) / 5.0
        m = (q < 1) & ~done & (Y > by + j * 5.6 - 3)
        v = 0.40 + 0.26 * q - 0.40 * (q > 0.88) + 0.22 * ((q > 0.66) & (q < 0.84)) - 0.05 * (X - cx)
        val = np.where(m, v, val)
        done |= m
    rnd = -((X - bx) * 0.55 + (Y - by) * 0.5) / 30.0
    t.paint(sl, E.aa(body), rc("brass", np.clip(val + 0.26 * rnd, 0, 1)), cover=True)
    # the wings: long copper feathers with verdigris, folded; the near one's edge is the wall
    for x0, y0, x1, y1, w, rp, v, vd in ((318, 300, 317.5, 354, 8.5, "copper", (0.30, 0.66), 0.3), (320, 298, 321, 346, 8.5, "copper", (0.34, 0.72), 0.3), (320, 294, 319.5, 324, 11, "brass", (0.34, 0.78), 0),
                                         (293, 300, 295.5, 355, 8.0, "copper", (0.26, 0.62), 0.3), (289.6, 298, 291.6, 348, 8.0, "copper", (0.34, 0.76), 0.3), (289.5, 292, 288.6, 322, 11, "brass", (0.36, 0.86), 0)):
        feather(t, (x0, y0), (x1, y1), w, rp, v, verd=vd, tipr=0.35, sh=0.7, barb=0.09)
    # the window in her breast
    p = (303, 321)
    s2 = E.bwin([p], 14)
    X2, Y2 = E.XM[s2] - p[0], E.YM[s2] - p[1] * ASP
    q = np.hypot(X2, Y2)
    t.paint(s2, E.aa(q - 10.4), (0.02, 0.01, 0.01), cover=True)
    r = np.abs(q - 9.0) - 1.4
    t.paint(s2, E.aa(r), C.shade(r, 1.3, "wall", 0.66), cover=True)
    t.paint(s2, E.aa(q - 7.6), (0.03, 0.012, 0.012), cover=True)
    # her perch and her feet
    bar(t, (290, 349), (322, 349), 2.2, "iron", 0.75)
    for fx in (297, 309):
        for dx in (-2.8, 0, 2.8):
            bar(t, (fx + dx * 0.4, 344), (fx + dx, 350.5), 1.35, "brass", 0.75, sh=0.0)
            sl4 = E.bwin([(fx + dx, 352)], 5)
            dd = E.sd_seg(E.XM[sl4], E.YM[sl4], T((fx + dx, 351)), T((fx + dx, 353.4))) - 0.8
            t.paint(sl4, E.aa(dd), rc("wall", 0.9), cover=True)
    # her other leg goes down the wall to the claw you play with
    for a, b in (((313.4, 354), (313.6, 374)), ((313.6, 374), (299, 393))):
        bar(t, a, b, 2.4, "brass", 0.62)
    for a in ((313.4, 359), (313.5, 364), (313.5, 369)):
        s4 = E.bwin([a], 6)
        d4 = E.sd_box(E.XM[s4], E.YM[s4], a[0] - 3.4, a[1] * ASP - 1.0, a[0] + 3.4, a[1] * ASP + 1.0)
        solid(t, s4, d4, "copper", 0.7, 0.8, sh=0)
    t.jewel((313.6, 374), 2.2, cover=True)
    owlhead(t, sl)


def raised(t, fn):
    """Run a painter whose numbers are the owl's old ones: OWLUP lines too low, OWLX too far left."""
    a = [t.rgb, t.cover, t.wall, t.lab]
    k = (2, 2, 2, 1)
    edge = [q[:, :OWLX * n].copy() for q, n in zip(a, k)]                    # what she has past the table's right side
    t.rgb, t.cover, t.wall, t.lab = (np.roll(q, (OWLUP * n, -OWLX * n), (0, 1)) for q, n in zip(a, k))
    fn(t)
    t.rgb, t.cover, t.wall, t.lab = (np.roll(q, (-OWLUP * n, OWLX * n), (0, 1)) for q, n in zip((t.rgb, t.cover, t.wall, t.lab), k))
    for q, e, n in zip((t.rgb, t.cover, t.wall, t.lab), edge, k):
        q[:, :OWLX * n] = e


def own(p):
    """A place on the table in the owl's own numbers."""
    return (p[0] - OWLX, p[1] + OWLUP)


def owlhead(t, sl):
    X, Y = E.XM[sl], E.YM[sl]
    before = t.rgb[sl].copy()
    # her crown is the wall the ball knocks on: a brass skullcap, its rim along the niche's top edge
    A, B = T(own((286, 250))), T(own((312, 236)))
    ln = math.hypot(B[0] - A[0], B[1] - A[1])
    ux, uy = (B[0] - A[0]) / ln, (B[1] - A[1]) / ln
    along, deep = (X - A[0]) * ux + (Y - A[1]) * uy, -(X - A[0]) * uy + (Y - A[1]) * ux      # deep > 0 is inside her
    for bx, by, tx, ty, w, rp, v, b in ((284, 274, 270, 262, 9, "copper", (0.22, 0.66), 2), (285, 277, 268.5, 267.5, 8.5, "brass", (0.3, 0.85), 2.5),
                                        (309, 268, 318.5, 243, 9, "copper", (0.2, 0.6), -2), (310, 268, 320, 247, 8, "brass", (0.3, 0.8), -2)):
        feather(t, (bx, by), (tx, ty), w, rp, v, bend=b, point=True, tipr=0.85, neck=0.8, sh=0.4)
    head = np.maximum(np.minimum(E.sd_ell(X, Y, (OX, OY * ASP), 25.4, 20.5), E.sd_seg(X, Y, (A[0] + 8, A[1] + 12), (B[0] + 6, B[1] + 12)) - 13), -deep - 1.8)
    t.paint(sl, E.aa(head - 0.9), (0.02, 0.01, 0.01), cover=True)
    ha = np.arctan2(Y - OY * ASP - 14, X - OX)
    t.paint(sl, E.aa(head), rc("copper", np.clip(0.30 + 0.14 * np.sin(ha * 34) - 0.012 * (X - OX) - 0.010 * (Y - OY * ASP), 0, 1)), cover=True)
    cap = np.maximum(np.maximum(-deep - 2.0, deep - 13.0 + 0.020 * (along - ln / 2) ** 2), np.maximum(-along - 2.0, along - ln - 9))
    t.paint(sl, E.aa(cap - 0.9), (0.02, 0.01, 0.01), cover=True)
    v = 0.86 - 0.032 * deep - 0.012 * np.abs(along - 13)
    t.paint(sl, E.aa(cap), rc("brass", np.clip(v, 0.1, 1)), cover=True)
    t.paint(sl, E.aa(np.abs(deep - 2.7) - 0.55) * E.aa(cap), rc("brass", 0.30), cover=True)
    for q0 in (4.4, 26.8):
        p = (A[0] + ux * q0 - uy * 5.6, A[1] + uy * q0 + ux * 5.6)
        rivet(t, p[0], p[1] / ASP, 1.1, "copper")
    p = (A[0] + ux * 15.6 - uy * 5.8, A[1] + uy * 15.6 + ux * 5.8)               # and a bell push in the middle of it
    q = np.hypot(X - p[0], Y - p[1])
    t.paint(sl, E.aa(q - 5.6), (0.02, 0.01, 0.01), cover=True)
    t.paint(sl, E.aa(np.abs(q - 4.5) - 0.8), rc("wall", np.clip(0.8 - 0.06 * (X - p[0] + Y - p[1]), 0, 1)), cover=True)
    t.paint(sl, E.aa(q - 3.4), rc("ruby", np.clip(0.75 - 0.12 * (X - p[0] + Y - p[1]), 0, 1)), cover=True)
    for c in EYES:
        cx, cy = T(c)
        q, th = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx)
        me = (X < OX) if c[0] < OX else (X >= OX)
        for r1, n, base, rp in ((15.6, 26, 0.34, "copper"), (12.4, 22, 0.46, "brass")):
            f = np.mod(th * n / TAU + (0.5 if rp == "brass" else 0), 1.0) - 0.5
            edge = r1 - 2.6 * (np.abs(f) * 2) ** 2
            v = base + 0.20 * -(np.cos(th) * 0.55 + np.sin(th) * 0.83) - 0.22 * f + 0.22 * (q > edge - 1.5)
            t.paint(sl, E.aa(q - edge - 0.7) * me, (0.03, 0.01, 0.01), cover=True)
            t.paint(sl, E.aa(q - edge) * me, rc(rp, np.clip(v, 0.02, 1)), cover=True)
        r = np.maximum(q - 10.3, 8.4 - q)
        t.paint(sl, E.aa(r - 0.5), (0.02, 0.01, 0.01), cover=True)
        t.paint(sl, E.aa(r), C.shade(r, 0.9, "wall", 0.55), cover=True)
        t.paint(sl, E.aa(q - 8.7), (0.02, 0.01, 0.01), cover=True)
    # brows, from the beak up into the tufts: they give her that look
    for sg, x1 in ((-1, 274.5), (1, 318.0)):
        feather(t, (OX + sg * 1.5, 278), (x1, 268.5), 5.6, "brass", (0.45, 0.88), bend=sg * 2.2, point=True, tipr=0.7, neck=0.8, sh=0.6)
    # beak: two facets of blued steel
    pts = [(OX, 278.5), (OX + 3.2, 283), (OX + 2.4, 288), (OX, 293), (OX - 2.4, 288), (OX - 3.2, 283)]
    d = E.sd_poly(X, Y, lines(pts)) - 0.4
    t.paint(sl, 0.6 * np.clip(1 - slide(d, 2, 3) / 3, 0, 1), (0, 0, 0))
    t.paint(sl, E.aa(d - 0.8), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(d), np.where((X < OX)[..., None], rc("wall", np.clip(0.95 - 0.02 * (Y - 278 * ASP), 0, 1)), rc("wall", np.clip(0.42 - 0.01 * (Y - 278 * ASP), 0, 1))), cover=True)
    t.owlmask = np.abs(t.rgb[sl] - before).max(-1) > 0.004


def gaze(t):
    """Six poses. 0 shut, 1 half, 2 at you, 3 up at the clock, 4 across at the box, 5 down-left at the ramp. Flat
    colours, whole pixels: a pixel's history is then which poses it is black in, and few colours tell them all."""
    w = (slice(266, 294), slice(272, 320))
    sl = (slice(532, 588), slice(544, 640))
    X, Y = E.XW[w], E.YW[w]
    look = [None, (0, 0.2), (0, 0.2), (-0.8, -4.0), (-4.4, 0.6), (-3.4, 3.8)]
    A0, A1, GL, LD, DK = rc("amber", 0.40), rc("amber", 0.70), rc("wall", 1.0), rc("copper", 0.62), np.array((0.02, 0.01, 0.01))
    fr = []
    for k, g in enumerate(look):
        rgb, al = np.zeros(X.shape + (3,), np.float32) + DK, np.zeros(X.shape, np.float32)
        for c in EYES:
            x, y = X - (round(c[0] * 2) / 2), Y - T(c)[1]
            q = np.hypot(x, y)
            if g:
                e = np.where((q > 7.1)[..., None], A0, A1)
                e = np.where((np.hypot(x - g[0], y - g[1]) < 4.1)[..., None], DK, e)
                e = np.where((np.hypot(x + 2.4, y + 2.6) < 1.3)[..., None], GL, e)    # the lamp's glint stays where it is
                if k == 1:
                    e = np.where((y < 0.4)[..., None], LD, e)
            else:
                e = np.zeros(X.shape + (3,), np.float32) + LD
                e = np.where((y >= 0.4)[..., None], rc("copper", 0.40), e)             # the lower lid, in shade
            m = q < 8.5
            rgb = np.where(m[..., None], e, rgb)
            al = np.where(m, 1.0, al)
        fr.append((np.repeat(np.repeat(rgb, 2, 0), 2, 1), E.scale_mask(al, 2, 2)))
    t.lab[w][np.any([a[::2, ::2] > 0 for _, a in fr], 0)] = 0             # (her eyes; the wheel beside her head goes on)
    t.poses("owl", sl, fr, 12, 700, key=(GL,))


# ========================================================================= the rails ==
GAUGE = 6.5


def rail_lines(L):
    r = {q["id"]: [T(p) for p in q["pts"]] for q in L["rails"]}
    j = r["up"][-1]
    up = r["up"]
    left, _ = E.fillet([up[-2]] + r["left"], 26)
    right, _ = E.fillet([up[-2]] + r["right"], 26)
    return dict(up=E.fillet(up, 26)[0], left=list(left), right=list(right), siding=E.fillet(r["siding"], 26)[0]), j


# ---- the roads as lines, and the place where the ramp's and the siding's become one: ecards.py draws from these too
def dense(P, step=0.8):
    """A line of points every `step`, with the way it goes at each: (x, y, s, ux, uy), true units."""
    out, acc = [], 0.0
    for a, b in zip(P, P[1:]):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        if ln < 1e-6:
            continue
        n = max(1, int(ln / step))
        for k in range(n):
            f = k / n
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, acc + ln * f, (b[0] - a[0]) / ln, (b[1] - a[1]) / ln))
        acc += ln
    e = out[-1]
    out.append((P[-1][0], P[-1][1], acc, e[3], e[4]))
    return out


RL, RJ = rail_lines(TK.layout("escapement"))
RD = {n: dense(p) for n, p in RL.items()}


def wire(n, off):
    """The wire `off` to the right of a rail's middle, its corners rounded: [(x, y true, s)]."""
    d = RD[n]
    ux = np.convolve(np.pad([p[3] for p in d], 4, mode="edge"), np.ones(9) / 9, "valid")
    uy = np.convolve(np.pad([p[4] for p in d], 4, mode="edge"), np.ones(9) / 9, "valid")
    q = np.hypot(ux, uy)
    o = off if not callable(off) else np.array([off(p[2]) for p in d])
    return [(p[0] - uy[i] / q[i] * (o if np.isscalar(o) else o[i]), p[1] + ux[i] / q[i] * (o if np.isscalar(o) else o[i]), p[2]) for i, p in enumerate(d)]


BELL = [(198.4, 378), (198.7, 391), (203, 394), (211, 392.5), (219, 387.5), (220.8, 381), (218.5, 373.5), (208, 374)]             # the siding's mouth, true units
FAN = [(374.7, -0.03), (365.5, -0.07), (356.2, -0.11), (347.0, -0.155), (337.8, -0.20), (328.6, -0.245), (319.6, -0.285)]       # the long timbers: where, and their fall


def junction():
    """Where two roads become one: seven long timbers across both, that turn from the ramp's angle to the points'; the four
    wires; and the nose, the solid brass where the two inner wires meet. All lines, in true units. The ramp's own sleepers
    lie below them. What is on the floor under it all is junction_bed()'s."""
    at_y = lambda q, y: np.interp(-np.asarray(y, float), -q[:, 1], q[:, 0])                                                 # noqa: E731  (all of them climb)
    UL, UR, SL = (np.array(wire(n, o)) for n, o in (("up", -GAUGE), ("up", GAUGE), ("siding", -GAUGE)))
    # the siding's right-hand wire: open at the mouth, and brought without a corner on to the ramp's by the points
    SR = np.array(wire("siding", lambda s: GAUGE + 5.5 * max(0.0, 1 - s / 13.0) ** 1.6))
    k = np.clip((SR[:, 2] - 50.0) / (SR[-1, 2] - 50.0), 0, 1)
    k = k * k * (3 - 2 * k)
    SR[:, 0] = SR[:, 0] * (1 - k) + at_y(UR, SR[:, 1]) * k
    # the inner wires meet where they are nearest
    k = np.argmin(np.hypot(SL[:, 0][:, None] - UR[:, 0], SL[:, 1][:, None] - UR[:, 1]) + 99 * (SL[:, 1][:, None] < 340), 0)
    d = np.hypot(SL[k, 0] - UR[:, 0], SL[k, 1] - UR[:, 1]) + 99 * (UR[:, 1] < 340)
    tip = tuple(UR[d.argmin(), :2])
    part = lambda q, lo, hi, up: sorted((tuple(p[:2]) for p in q if lo <= p[1] <= hi), key=lambda p: -p[1] if up else p[1])                    # noqa: E731

    def tie(yc, fall):
        """A sleeper through the middle of the bed at yc, from wire to wire and a little past."""
        xl, xr = at_y(UL, yc), at_y(SR, yc)
        xm = (xl + xr) / 2
        for _ in range(12):
            xl, xr = at_y(UL, yc + fall * (xl - xm)), at_y(SR, yc + fall * (xr - xm))
        k = 0.9 / math.hypot(1, fall)
        return (xl - k, yc + fall * (xl - k - xm)), (xr + k, yc + fall * (xr + k - xm))
    mid, a, b = wire("up", 0.0), wire("up", -GAUGE - 0.9), wire("up", GAUGE + 0.9)
    own = [min(range(len(mid)), key=lambda i: abs(mid[i][2] - s)) for s in np.arange(4.5, 72, 9.0)]                          # the ramp's, below the fan
    return dict(ties=[(a[i][:2], b[i][:2]) for i in own] + [tie(*q) for q in FAN], tip=tip,
                wires=[[tuple(p[:2]) for p in q if p[1] >= y] for q, y in ((UL, 0), (UR, tip[1] - 1), (SL, tip[1] - 1), (SR, 0))],
                nose=[tip] + part(UR, tip[1], 377, False) + part(SL, tip[1], 377, True))


JUNCTION = junction()


def junction_bed(t, sl, X, Y):
    """What lies under the junction, in its window: in the floor, a wheel the owl's great wheel drives (gearfloor() painted it);
    on the floor, the siding's mouth, a rounded bell of copper. Between the wires the wheel's rim is dimmer; its arms and teeth go
    round behind the timbers."""
    left, right = (np.interp(-Y, *zip(*[(-y, x) for x, y in JUNCTION["wires"][k]])) for k in (0, 3))
    bed = (Y > RJ[1] + 0.5) & (Y < 374) & (X > left) & (X < right)
    c = T(t.underwheel.c)
    t.paint(sl, 0.4 * bed * (np.hypot(X - c[0], Y - c[1]) < t.underwheel.tip + 1), (0.005, 0.005, 0.012))
    d = E.sd_poly(X, Y, BELL) - 1.0
    a = (X - 206) * 0.36 + (Y - 379) * 0.93
    t.paint(sl, E.aa(d - 0.9), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(d), rc("copper", np.clip(0.44 - 0.012 * a - 0.12 * (np.mod(a, 5) < 0.9) - 0.007 * (X - 206), 0.05, 0.7)), cover=True)
    t.paint(sl, E.aa(np.abs(d + 1.2) - 0.65) * (a > -3), rc("brass", 0.76), cover=True)


def rail(t, L):
    """Two brass wires on sleepers, over the floor. Above the points the two roads are drawn from their middles; below them,
    in the window w, all is JUNCTION's. The points and the trapdoors are poses."""
    R, j = rail_lines(L)
    X, Y = E.XM, E.YM
    f = {n: E.pline_stn(X, Y, R[n]) for n in ("up", "left", "right", "siding")}
    before = t.rgb.copy()
    dl, sl_, sdl = f["left"]
    dr, sr, sdr = f["right"]
    du, su, sdu = f["up"]
    dd, ss, sdd = f["siding"]
    lens = {n: sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(R[n], R[n][1:])) for n in R}
    ol, or_ = dl * sdl, dr * sdr                                         # + is the right-hand side going up
    cap = lambda s, n: (s > 0.02) & (s < lens[n] - 0.02)                 # noqa: E731
    lo = Y > j[1] + 0.5
    mine = lo & (np.abs(X - 188) < 40)                                   # the junction's, not the two roads'
    w = E.mwin(160, 258, 230, 384)
    Xw, Yw = X[w], Y[w]
    foot = Yw > 392                                                      # from there down it is the ramp's own road, unjoined
    ties = np.min([E.sd_seg(Xw, Yw, a, b) - 1.0 for a, b in JUNCTION["ties"]], 0)
    wires = np.min([E.sd_pline(Xw, Yw, q) - 1.05 for q in JUNCTION["wires"]], 0)
    # shadows on the floor
    shw = np.zeros(X.shape, np.float32)
    bed = lambda d, s: np.maximum(np.clip(1 - (np.abs(d - GAUGE) - 1.0) / 2.6, 0, 1),                                       # noqa: E731
                                  np.clip(1 - (np.abs(np.mod(s, 9.0) - 4.5) - 0.9) / 1.6, 0, 1) * (d < GAUGE + 1) * 0.7)
    for n in ("left", "right"):
        d, s, sd = f[n]
        shw = np.maximum(shw, bed(d, s) * (cap(s, n) & ~mine))
    here = np.maximum(np.clip(1 - wires / 2.6, 0, 1), 0.7 * np.clip(1 - ties / 1.6, 0, 1)) * lo[w]
    shw[w] = np.maximum(shw[w], np.where(Yw > 397, (bed(du, su) * cap(su, "up"))[w], here))
    shw = slide(shw, 7, 12)
    t.paint(E.FULL, 0.62 * shw * (t.wall < 0.5), (0, 0, 0.015))
    over = np.zeros(X.shape, bool)
    junction_bed(t, w, Xw, Yw)

    def stroke(sl, d, ramp, top, m, lo=0.05):
        t.paint(sl, E.aa(d - 0.75) * m, (0.02, 0.01, 0.01), cover=True)
        t.paint(sl, E.aa(d) * m, C.shade(d, 1.0, ramp, top, lo), cover=True)
        over[sl] |= m & (d < 0.6)
    # sleepers
    row = lambda d, s: np.maximum(np.abs(np.mod(s, 9.0) - 4.5) - 1.0, d - GAUGE - 2.0)                                      # noqa: E731
    for n in ("left", "right"):
        d, s, sd = f[n]
        stroke(E.FULL, row(d, s), "copper", 0.42, cap(s, n) & (d < GAUGE + 2.4) & ~mine & ((n == "left") | (dl > GAUGE)))
    stroke(w, np.where(foot, row(du, su)[w], ties), "copper", 0.42, (Yw > j[1] + 1.5) & (~foot | (du[w] < GAUGE + 2.4) & cap(su[w], "up")))
    # the nose
    d = E.sd_poly(Xw, Yw, JUNCTION["nose"]) - 1.0
    t.paint(w, E.aa(d - 0.75), (0.02, 0.01, 0.01), cover=True)
    t.paint(w, E.aa(d), rc("brass", 0.86), cover=True)
    over[w] |= d < 0.6
    # the wires. Where a branch's wire lies inside the OTHER branch's track it is a blade of the points
    inL, inR = (dl < GAUGE - 0.2), (dr < GAUGE - 0.2)
    toe = (Y < j[1] + 1) & (Y > 225 * ASP)
    bl0 = (np.abs(ol - GAUGE) - 1.5, (ol > 0) & inR & toe)               # set LEFT: the left road's right-hand wire is closed
    bl1 = (np.abs(or_ + GAUGE) - 1.5, (or_ < 0) & inL & toe)             # set RIGHT: the right road's left-hand wire
    for n, o, s, other in (("left", ol, sl_, inR), ("right", or_, sr, inL)):
        for sg in (-1, 1):
            stroke(E.FULL, np.abs(o - sg * GAUGE) - 1.05, "brass", 0.86, cap(s, n) & ~(other & toe) & ~((Y > j[1] + 1) & (np.abs(X - 188) < 40)), 0.2)
    stroke(w, np.where(foot, np.abs(du[w] - GAUGE) - 1.05, wires), "brass", 0.86, lo[w] & (~foot | cap(su[w], "up")), 0.2)
    rivet(t, JUNCTION["tip"][0] + 2.6, (JUNCTION["tip"][1] + 12.5) / ASP, 0.9, "copper", k=0.8)
    # stanchions
    for n, at in (("left", (28, 62, 96, 128, 168, 208, 248, 288, 328, 352)), ("right", (60, 92, 128, 156, 190, 230, 268, 306, 344))):
        P = R[n]
        for s0 in at:
            if s0 > lens[n] - 12:
                continue
            acc = 0
            for a, b in zip(P, P[1:]):
                ln = math.hypot(b[0] - a[0], b[1] - a[1])
                if acc + ln >= s0:
                    g = (s0 - acc) / ln
                    ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
                    for sg in (-1, 1):
                        p = (a[0] + ux * g * ln - uy * sg * (GAUGE + 0.2), (a[1] + uy * g * ln + ux * sg * (GAUGE + 0.2)) / ASP)
                        if 9 < p[0] < 311 and not (s0 < 40 and abs(p[0] - 188) < 40 and p[1] * ASP > j[1] - 1):
                            rivet(t, p[0], p[1], 2.0, "copper")
                    break
                acc += ln
    # what a ball on the floor goes under
    ov = np.abs(t.rgb - before).max(-1) > 0
    ov &= (np.min([np.where(cap(su, "up"), du, 99), np.where(cap(ss, "siding"), dd - 4, 99), dl, dr], 0) < GAUGE + 2.6) & over
    y = Y / ASP
    ov &= ~((np.abs(X - 191) < 20) & (y > 358)) & ~((y > 298) & (du > GAUGE + 2.2) & (X > 188) & (X < 226)) & ~((y > 468) & (X < 100)) & ~((X < 192) & (y < 54))
    hid = (np.abs(t.rgb[w] - before[w]).max(-1) > 0) & (t.cover[w] > 0.5)                                                   # no shaft turns on top of what covers it
    t.lab[tuple(slice(q.start // 2, q.stop // 2) for q in w)][hid.reshape(hid.shape[0] // 2, 2, hid.shape[1] // 2, 2).mean((1, 3)) > 0.5] = 0
    t.overhead = E.reduce2(np.repeat(ov[..., None], 1, 2).astype(np.float32))[..., 0] > 0.4
    t.railpix = E.reduce2(over[..., None].astype(np.float32))[..., 0] > 0.3
    t.blades = (bl0, bl1)
    t.railf = f
    t.railR = R


def points(t):
    """The switch, big: the road that is set shines, and the target on its lever points that way."""
    sl = E.mwin(136, 226, 224, 284)
    X, Y = E.XM[sl], E.YM[sl]
    # the lever's stand, on the floor beside the toe
    pv = (213, 254)
    bar(t, (189, 252), (205, 254), 1.1, "iron", 0.7, sh=0.0)
    s2 = E.bwin([pv], 14)
    q = np.hypot(E.XM[s2] - pv[0], E.YM[s2] - pv[1] * ASP)
    lit = -((E.XM[s2] - pv[0]) * 0.55 + (E.YM[s2] - pv[1] * ASP) * 0.83) / 9
    t.paint(s2, E.aa(q - 10.0), (0.01, 0.01, 0.02), cover=True)              # flush with the floor, so lit as a hole is
    t.paint(s2, E.aa(np.abs(q - 8.6) - 0.9), rc("wall", np.clip(0.48 - 0.16 * lit, 0, 1)), cover=True)
    t.paint(s2, E.aa(q - 7.8), (0.015, 0.012, 0.02), cover=True)
    fr = []
    for k in (0, 1):
        rgb, al = np.zeros(X.shape + (3,), np.float32), np.zeros(X.shape, np.float32)
        for i, (d, m) in enumerate(t.blades):
            d, m = d[sl], m[sl]
            hit = m & (d < 0.5)
            col = np.zeros(X.shape + (3,)) + (rc("brass", 0.98) if i == k else rc("brass", 0.16))
            rgb = np.where(hit[..., None], col, rgb)
            al = np.where(hit, 1.0, al)
        x, y = (X - pv[0]) * (1 if k == 0 else -1), Y - pv[1] * ASP       # an arrow in the lamp
        ar = np.minimum(np.maximum(np.abs(y) - 1.6, np.maximum(-x - 1, x - 5.5)), E.sd_poly(x, y, [(-6.2, 0), (-0.4, -5.0), (-0.4, 5.0)]))
        disc = np.hypot(x, y) < 7.6
        rgb = np.where(disc[..., None], np.where((ar < 0)[..., None], rc("amber", 1.0), rc("amber", 0.04) * 0.6), rgb)
        al = np.where(disc, 1.0, al)
        fr.append((rgb, al))
    t.poses("points", sl, fr, 4, 900)
    for d, m in t.blades:                                                  # the blades are rail: over the ball's head
        t.overhead |= E.reduce2(((d < 0.5) & m)[..., None].astype(np.float32))[..., 0] > 0.4


FALL = (290, 231)


def traps(t, L):
    """A plate between the wires. Shut, brass and a cross; open, a black hole with its leaves hanging. The right one
    drops the ball to the owl: the arrow that says so is let into the FLOOR below, half in the rail's shadow."""
    for name, rl in (("trapbox", "left"), ("trapclaw", "right")):
        q = next(r for r in L["rails"] if r["id"] == rl)["traps"][0]
        P = t.railR[rl]
        c = T((q["x"], q["y"]))
        best, u = 1e9, (1, 0)
        for a, b in zip(P, P[1:]):
            dd = float(E.sd_seg(np.array(c[0]), np.array(c[1]), a, b))
            if dd < best:
                ln = math.hypot(b[0] - a[0], b[1] - a[1])
                best, u = dd, ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
        sl = E.bwin([(q["x"], q["y"])], 22 if name == "trapbox" else 34)
        X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1]
        s, w = X * u[0] + Y * u[1], -X * u[1] + Y * u[0]
        if u[0] < 0:
            s, w = -s, -w                                                 # w + is down the glass
        plate = np.maximum(np.abs(s) - 10.0, np.abs(w) - 5.2)
        fr = []
        # shut
        ends = np.abs(s) > 6.2                                              # its two leaves: light where they hinge, a line where they meet
        rgb = np.where(ends[..., None], rc("brass", 0.84), np.zeros(X.shape + (3,)) + rc("brass", 0.58))
        rgb = np.where(((np.abs(s) < 0.6) | (np.abs(np.abs(s) - 6.2) < 0.4))[..., None], np.array((0.004, 0.0, 0.004)), rgb)
        fr.append((rgb, E.aa(plate)))
        # open: a hole in the track, no sleepers, and the two leaves hanging in it from either end
        rgb = np.zeros(X.shape + (3,), np.float32) + np.array((0.004, 0.0, 0.004))
        leaf = np.maximum(6.2 - np.abs(s), np.abs(w) - 9)
        rgb = np.where((leaf < 0)[..., None], rc("brass", 0.62), rgb)
        fr.append((rgb, E.aa(plate)))
        if name == "trapclaw":
            for k in (0, 1):
                rgb, al = fr[k]
                x, y = E.XM[sl] - FALL[0], E.YM[sl] - FALL[1] * ASP
                x, y = np.floor(x) + 0.5, y
                ar = np.minimum(np.maximum(np.abs(x) - 2.2, np.abs(y + 5) - 7.0), E.sd_poly(x, y, [(-7.0, 1.0), (7.0, 1.0), (0, 11.0)]))
                deep = y < -3.0                                            # the part the rail's shadow lies on
                col = np.where(deep[..., None], rc("amber", 0.36) if k else rc("oak", 0.10), rc("amber", 0.86) if k else rc("oak", 0.26))
                on = (ar < 0) & (plate > 1.5)
                fr[k] = (np.where(on[..., None], col, rgb), np.where(on, 1.0, al))
                edge = (ar >= 0) & (ar < 1.3) & (plate > 1.5) & (t.cover[sl] < 0.5)
                t.paint(sl, edge * 0.9, rc("iron", 0.66) if k else (0, 0, 0))
        t.poses(name, sl, fr, 3 if name == "trapbox" else 4, 1300)
        t.overhead[slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2)] |= E.scale_mask(plate < 0.3, 1, 1)[::2, ::2]


# ============================================================================= shafts ==
def shafts(t):
    """The line shaft that carries the drive up from the gear floor: a turning rod in a groove, with bevel
    wheels where it gives power away: to the box, to the owl, and to the clock's works above."""
    i = t.runs["train"]["start"]
    free = (t.cover_w() < 0.4) & (t.lab == 0)

    def rod(a, b, r=2.1):
        A, B = T(a), T(b)
        sl = E.bwin([a, b], 9)
        d = E.sd_seg(E.XM[sl], E.YM[sl], A, B)
        t.paint(sl, E.aa(d - 5.6) * (t.cover[sl] < 0.4), rc("iron", 0.62))
        t.paint(sl, E.aa(d - 4.6) * (t.cover[sl] < 0.4), (0.008, 0.01, 0.02))
        w = E.bwin([a, b], 6, "w")
        dw, s, side = E.pline_stn(E.XW[w], E.YW[w], [A, B])
        ph = np.floor((s * 0.30 + side * dw * 0.6)).astype(int) % 4
        t.label(w, (dw < r) & free[w] & (t.lab[w] == 0), (i + ph).astype(np.uint8))

    def bevel(c, r, ang, ramp="copper"):
        """A bevel wheel on edge, square to its shaft."""
        sl = E.bwin([c], r + 6)
        X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP
        a = math.radians(ang)
        s, q = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
        d = np.maximum(np.abs(s) - 2.6, np.abs(q) - r + 0.9 * (s + 2.6))
        solid(t, sl, d, ramp, 0.62, 1.0, cover=True, sh=0.5, by=(2, 3), soft=3)
        t.paint(sl, E.aa(d + 0.6) * (np.mod(q, 2.4) < 0.9), rc(ramp, 0.12), cover=True)

    def bearing(c, ang):
        sl = E.bwin([c], 10)
        X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP
        a = math.radians(ang)
        s, q = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
        d = E.sd_box(s, q, -2.6, -6.6, 2.6, 6.6)
        solid(t, sl, d, "iron", 0.72, 1.2, sh=0.4, by=(2, 3), soft=3)
        for g in (-4.6, 4.6):
            rivet(t, c[0] - g * math.sin(a), c[1] + g * math.cos(a) / ASP, 0.9)
    return rod, bevel, bearing


# ====================================================================== the gear floor ==
OPEN = [(8, 416), (30, 416), (44, 402), (140, 404), (152, 420), (236, 420), (250, 408), (286, 408), (300, 418), (312, 418), (312, 660), (8, 660)]


HELD = 0.75


def gearfloor(t):
    """Wheels three deep. Those wholly below line 424 turn on the foot's own colours. No wheel lies across that line but those on
    common ones: the great wheel, and what it drives, as far as the rail's sign on the right. None stands."""
    X, Y = E.XM, E.YM
    t.toothed, t.wheels, t.clear, t.fixed, t.animated = [], [], [], [], []
    great = wheel((86, 392), 32, 2.6, "brass", way=1)
    p1 = dress(great.drive(16, 8, ramp="brass"))
    p2 = dress(great.drive(12, 150, ramp="brass"))
    p3 = dress(great.drive(12, 197, ramp="brass"))
    r1 = dress(p1.drive(20, 70, ramp="brass"))                             # four more, one after another, to the right, behind the name and the rail's sign
    r2 = dress(r1.drive(20, 1, ramp="brass"))
    r3 = dress(r2.drive(16, -31, ramp="brass"))
    r4 = dress(r3.drive(12, 16, ramp="brass"))
    r4.spokes = 3                                                          # (four teeth to an arm, as they all have)
    ow = wheel((254, 284), 32, 2.6, "brass", way=-1)
    o2 = dress(ow.drive(16, 57, ramp="brass"))
    o3 = t.underwheel = dress(ow.drive(20, 180, ramp="brass"))             # and one under the rail, where two roads become one (junction_bed())
    t.owlgear = ow
    sl = E.mwin(0, 312, 320, 640)
    d = E.sd_poly(X[sl], Y[sl], lines(OPEN)) - 2
    c = T(great.c)
    d = np.minimum(d, np.hypot(X[sl] - c[0], Y[sl] - c[1]) - great.tip - 4)
    d = np.minimum(d, np.hypot(X[sl] - T(p1.c)[0], Y[sl] - T(p1.c)[1]) - p1.tip - 3)
    t.openf = (sl, d)
    lay = []
    movers = [(p2, 0.48), (p3, 0.48), (r1, 0.48), (r2, 0.48), (r4, 0.48), (r3, 0.48), (p1, 0.48), (great, 0.48)]
    for li, (m, sizes, ramps, light) in enumerate((
            (2.3, [8, 9, 10, 12, 16, 20], ["wall", "wall", "verd"], 0.13),
            (2.5, [8, 9, 10, 12, 16, 20, 24], ["brass", "wall", "copper", "brass"], 0.24),
            (3.0, [8, 9, 12, 12, 16, 16, 20, 24, 28], ["brass", "brass", "copper", "wall", "brass", "verd"], 0.44))):
        gs = TK.pack(lambda x, y: 404 < y < 640 and 6 < x < 314, 40 + li, m, sizes)
        rng = np.random.default_rng(90 + li)
        for g in gs:
            g.ramp = ramps[int(rng.integers(len(ramps)))]
            dress(g)
        lay.append([(g, light * (1.0 if g.ramp != "wall" else 0.85)) for g in gs])
    count = sum(len(q) for q in lay)
    low = [[q for q in L if q[0].c[1] - q[0].tip / ASP > 424.5] for L in lay]
    print("  gear floor: %d wheels turning, of %d packed: those that lie across line %d are left out" % (sum(len(q) for q in low), count, TK.LOW0))
    t.floor = [q for L in low for q in L]
    # 1: the whole floor, the foot's wheels moving
    t.zone = "low"
    depths(t, "floor", sl, d, t.floor, 16, 14, 110, move=(E.YW > 424 * ASP) & (np.min([np.hypot(E.XW - x, E.YW - y * ASP) - r for x, y, r in ((92, 524, 19), (246, 500, 17))], 0) > 0))
    t.zone = None
    # 2: the great wheel and its train, over those
    clr = np.zeros(X.shape, bool)
    for g, _ in movers:
        w = E.bwin([g.c], g.tip + 1.5)
        c = T(g.c)
        clr[w] |= np.hypot(X[w] - c[0], Y[w] - c[1]) < g.tip + 1.2
    t.cover[clr] = 0
    s3 = E.mwin(10, 312, 314, 466)
    f = np.full(X.shape, 9.0, np.float32)
    f[sl] = d
    circ = np.min([np.hypot(X[s3] - T(g.c)[0], Y[s3] - T(g.c)[1]) - g.tip - 0.8 for g, _ in movers], 0)
    ticker(t, s3, np.maximum(f[s3], circ), movers, 0.5)
    t.held = clr & (Y > 424 * ASP)                                         # where it reaches into the foot, the foot's wheels stay off it;
    t.cover[t.held] = HELD                                                # teeth() can tell this from what does lie over it
    # 3: the wheel behind the owl's side, and the two it drives
    s4 = E.mwin(140, 236, 318, 362)
    d4 = [np.hypot(X[s4] - T(g.c)[0], Y[s4] - T(g.c)[1]) - g.tip - room for g, room in ((ow, 3.5), (o2, 3), (o3, 3))]
    d4 = np.minimum(np.minimum(d4[0], d4[1]), np.maximum(d4[2], 163.0 - X[s4]))              # (the line shaft and what it drives keep their floor)
    ticker(t, s4, d4, [(o3, 0.48), (o2, 0.48), (ow, 0.48)], 0.5)
    lip(t, s4, d4, "iron", 2.4, 0.74)
    # the broken edge of the iron: a rolled lip
    lip(t, sl, d, "iron", 2.6, 0.78)
    m = np.zeros((H, W), bool)
    m[TK.LOW0:] = True
    m2 = E.reduce2(np.where(f < 0, 1.0, 0.0)[..., None])[..., 0] > 0.5
    t.bedmask = m & m2
    t.may.append(("low", t.bedmask, ["black", "deep", "under", "rust", "moss"]))


def _at(t, w):
    """The opening's field on another window."""
    if not hasattr(t, "_openfull"):
        t._openfull = np.full((E.MH, E.MW), 9.0, np.float32)
        t._openfull[t.openf[0]] = t.openf[1]
    return t._openfull[w]


def proud(t, L):
    """The two wheels that fling the ball: cast brass, bright, a hand's breadth above the rest."""
    t.zone = "low"
    gs = [Gear((92, 524), 12, 17 / 6.95, "brass", spokes=4, way=1, rim=3.2, hub=5.4, top=0.78, see=1.0),
          Gear((246, 500), 10, 15 / 5.95, "brass", spokes=5, way=-1, rim=3.0, hub=4.8, top=0.78, see=1.0)]
    for g in gs:
        c = T(g.c)
        sl = E.bwin([g.c], g.tip + 14)
        X, Y = E.XM[sl], E.YM[sl]
        t.paint(sl, 0.85 * np.clip(1 - (np.hypot(X - c[0] - 5, Y - c[1] - 8) - g.tip) / 8, 0, 1), (0, 0, 0.01))
        t.paint(sl, E.aa(np.hypot(X - c[0], Y - c[1]) - g.tip - 0.8), (0.012, 0.01, 0.014))
        t.animated.append(g)
        t.animate("fling", g.win(), lambda X_, Y_, k, g=g: g.draw(X_, Y_, k / 4.0), 24, 9, 45)
    t.zone = None
    m = np.zeros((H, W), bool)
    for g in gs:
        m |= np.hypot(E.XW - g.c[0], E.YW - g.c[1] * ASP) < g.tip + 1.5
        t.cover[E.bwin([g.c], g.root * 0.0 + 5.0)] = 0
    t.may.append(("low", m, CN + ["deep"]))
    t.proud = gs


# ======================================================================== lamps, words ==
def insert(t, w, d, i, bez=1.4, ramp="wall"):
    """A lens let into the floor: a lit bezel (art), then the run's own pixels. d: field on world window w."""
    t.lab[w][d < bez + 0.9] = 0
    gy, gx = np.gradient(d.astype(np.float32), ASP, 1.0)
    up = (gx * 0.55 + gy * 0.83) < 0
    t.stamp(w[1].start, w[0].start, (d >= 0) & (d < bez + 0.9), (0.01, 0.01, 0.02), cover=True)
    t.stamp(w[1].start, w[0].start, (d >= 0) & (d < bez) & up, rc(ramp, 0.34))
    t.stamp(w[1].start, w[0].start, (d >= 0) & (d < bez) & ~up, rc(ramp, 0.62))
    t.label(w, d < 0, i)


def wish_lamps(t):
    """Her wish: an owl's eye let into the floor, and a point toward the thing she wants."""
    i = t.lamprun("wish", 3, (255, 176, 40), (52, 28, 14), [[1, 0, 0], [0.5, 0, 0], [0, 1, 0], [0, 0.5, 0], [0, 0, 1], [0, 0, 0.5]], 260)
    for k, (c, ang) in enumerate((((150, 118), -18), ((140, 266), 180), ((139, 344), 176))):
        w = E.bwin([c], 18, "w")
        x, y = E.XW[w] - c[0], E.YW[w] - c[1] * ASP
        a = math.radians(ang)
        s, q = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        eye = np.hypot(x, y) - 7.6
        tip = E.sd_poly(s, q, [(3.4, -6.8), (15.5, 0), (3.4, 6.8)])
        insert(t, w, np.minimum(eye, tip), i + k)
        for m, c2 in (((np.abs(np.hypot(x, y) - 5.6) < 0.55), rc("oak", 0.1)), (np.hypot(x, y) < 3.0, (0.01, 0.01, 0.01)), (np.hypot(x + 1.2, y + 1.4) < 0.9, rc("wall", 0.95))):
            t.lab[w][m] = 0
            t.stamp(w[1].start, w[0].start, m, c2, cover=True)


def song_lamps(t):
    """Three songs, the stops in the box's front: a clock, a crown, a leaf."""
    i = t.lamprun("songs", 3, [(255, 206, 90), (255, 84, 62), (96, 224, 160)], [(56, 38, 16), (56, 14, 18), (14, 48, 44)],
                  [[1, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1], [0, 0, 1]], 420)
    for k, c in enumerate(SONGS):
        w = E.bwin([c], 11, "w")
        x, y = E.XW[w] - c[0], E.YW[w] - c[1] * ASP
        insert(t, w, np.hypot(x, y) - 7.2, i + k, 1.1, "brass")
        if k == 0:
            m = (np.abs(np.hypot(x, y) - 4.6) < 0.6) | ((np.abs(x) < 0.6) & (y < 0.5) & (y > -3.6)) | ((np.abs(y) < 0.7) & (x > 0) & (x < 3.0))
        elif k == 1:
            m = (np.abs(y - 2.6) < 1.1) & (np.abs(x) < 4.2) | ((y < 1.6) & (y > -3.8 + 2.4 * np.abs(np.mod(x + 5.2, 3.4) - 1.7)) & (np.abs(x) < 4.4))
        else:
            q = (x + y) / 1.414, (x - y) / 1.414
            m = (np.abs(q[0]) < 2.9 * np.sqrt(np.clip(1 - (q[1] / 5.0) ** 2, 0, 1))) & (np.abs(q[0]) > 0.45) | ((np.abs(q[0]) < 0.5) & (q[1] < -4) & (q[1] > -6))
        t.lab[w][m] = 0
        t.stamp(w[1].start, w[0].start, m, (0.02, 0.012, 0.015), cover=True)


def back_lamps(t):
    """Turn-backs you hold: three arrows that go round the wrong way."""
    t.zone = "low"
    i = t.lamprun("back", 3, (120, 206, 255), (16, 32, 60), [[1, 1, 1], [1, 1, 0], [1, 0, 0], [0, 0, 0], [1, 0, 0], [1, 1, 0]], 300)
    t.zone = None
    for k, c in enumerate(((134, 555), (160, 562), (186, 555))):
        w = E.bwin([c], 11, "w")
        x, y = E.XW[w] - c[0], E.YW[w] - c[1] * ASP
        q, th = np.hypot(x, y), np.degrees(np.arctan2(y, x))
        insert(t, w, q - 8.4, i + k, 1.4)
        m = (np.abs(q - 4.6) < 1.15) & ~((th > -175) & (th < -80)) | (E.sd_poly(x, y, [(1.2, -8.2), (1.2, -0.9), (-4.6, -4.6)]) < 0)
        t.lab[w][m] = 0
        t.stamp(w[1].start, w[0].start, m, (0.01, 0.015, 0.03), cover=True)


def _full(sl, a):
    o = np.zeros((E.MH, E.MW, 1), np.float32)
    o[sl] = a[..., None]
    return o


def key_walls(t, L):
    """Six winding keys stuck in the two walls: the bow stands out over the stone, the boss is what the ball hits,
    and the keyhole in it is the lamp. On the left, where the rail runs in front, each has a pointer beside it."""
    i = t.lamprun("keys", 6, (255, 196, 84), (74, 42, 20), [[1.0 if k % 3 == f else 0.0 for k in range(6)] for f in range(3)], 330)
    for w_ in L["walls"]:
        if w_["id"] != "key":
            continue
        a, b, n = w_["a"], w_["b"], w_["n"]
        out = -1 if a[0] < 160 else 1                                      # which way the stone is
        cy = (a[1] + b[1]) / 2 * ASP
        sl = E.bwin([a, b], 14)
        X, Y = E.XM[sl], E.YM[sl]
        ex = a[0] + out * 6.6
        bow = np.minimum(np.abs(np.hypot(X - ex, Y - cy + 4.1) - 2.9) - 1.2, np.abs(np.hypot(X - ex, Y - cy - 4.1) - 2.9) - 1.2)
        solid(t, sl, bow, "brass", 0.74, 1.0, sh=0.7, by=(2, 3), soft=3)
        d = E.sd_seg(X, Y, T(a), T(b)) - 4
        solid(t, sl, d, "brass", 0.66, 1.3, wall=True, sh=0.4)
        w = E.bwin([a, b], 6, "w")
        x, y = E.XW[w] - a[0], E.YW[w] - cy
        hole = np.minimum(np.hypot(x, y + 2.6) - 2.6, np.maximum(np.abs(x) - 0.9 - 0.16 * (y + 2), np.maximum(-y - 2, y - 5.4)))
        t.stamp(w[1].start, w[0].start, hole < 0.9, (0.02, 0.01, 0.01), cover=True)
        t.label(w, hole < 0, i + n)
        if out < 0:
            c = (33.5, cy / ASP)
            w = E.bwin([c], 9, "w")
            x, y = E.XW[w] - c[0], E.YW[w] - cy
            insert(t, w, E.sd_poly(x, y, [(-5.0, 0), (3.4, -4.6), (3.4, 4.6)]) - 0.6, i + n, 1.0)


# =============================================================== the signal frame ==
ENAMEL = ("ruby", "brass", "blue")
LEVERS = ((60, 359.45), (84, 355.85), (108, 352.25))                       # the middles of the three plates on its underside
SIGNS = ("""
...######..
...######..
...#....#..
...#....#..
...#....#..
.###..###..
.###..###..
""", """
##.......##
###########
#...###...#
#.#.###.#.#
#...#.#...#
.####.####.
..#######..
""", """
...#####...
..#..#..#..
.#...#...#.
.#...###.#.
.#.......#.
..#.....#..
...#####...
""")


def signals(t):
    """A railway lever frame, under the music box: an iron case with three enamel signs on its face, a lever
    for each with a lamp for its knob, and the coloured plate you hit below. Rodding runs from it to the points."""
    # the rodding, two rods and their cranks, over the floor's own shafts
    for off in (0.0, 3.4):
        P = [(119, 337 - off), (131, 325 - off), (167.4 - off, 325 - off), (167.4 - off, 275), (173, 267 - off)]
        sl = E.bwin(P, 6)
        d = E.sd_pline(E.XM[sl], E.YM[sl], lines(P)) - 0.75
        t.paint(sl, 0.5 * np.clip(1 - slide(d, 2, 3) / 2.5, 0, 1), (0, 0, 0.01))
        t.paint(sl, E.aa(d - 0.6), (0.01, 0.01, 0.02), cover=True)
        t.paint(sl, E.aa(d), rc("wall", 0.42), cover=True)
    for c in ((131.5, 323.4), (165.6, 323.4), (165.6, 276)):
        t.screw(c, 2.6, "brass", 0.5, cover=True)
    sl = E.mwin(36, 318, 134, 374)
    X, Y = E.XM[sl], E.YM[sl]
    body = E.sd_poly(X, Y, lines([(46, 346), (120, 334), (120, 347), (46, 358)])) - 2
    before = t.rgb[sl].copy()
    t.levermask = (sl, np.zeros(X.shape, bool))
    # the case
    solid(t, sl, body, "iron", 0.60, 1.6, wall=True, sh=0.75, by=(6, 9), soft=7)
    t.paint(sl, E.aa(np.abs(body + 0.9) - 0.75), rc("wall", np.clip(0.72 - 0.004 * (X - 60), 0, 1)), cover=True, wall=True)
    # the plates you hit
    for k, (x, y) in enumerate(LEVERS):
        d = E.sd_seg(X, Y, T((x - 7, y + 1.05)), T((x + 7, y - 1.05))) - 3
        solid(t, sl, d, ENAMEL[k], (0.80, 0.86, 0.72)[k], 1.2, wall=True, sh=0.6, by=(4, 6))
        t.paint(sl, E.aa(E.sd_seg(X, Y, T((x - 6, y + 0.4)), T((x + 6, y - 1.4))) - 0.5) * 0.8, rc("wall", 0.95), cover=True)
    for k, (x, y) in enumerate(LEVERS):                                    # signs, in whole pixels: white enamel, a coloured edge
        g = np.array([[c == "#" for c in r] for r in SIGNS[k].split()])
        x0, y0 = int(x) - 7, int(round(y)) - 14
        one = lambda n: np.ones((11 - 2 * n, 17 - 2 * n), bool)              # noqa: E731
        t.stamp(x0 - 1, y0 - 1, np.ones((13, 19), bool), (0.01, 0.01, 0.02), cover=True)
        t.stamp(x0, y0, one(0), rc(ENAMEL[k], (0.62, 0.75, 0.66)[k]), cover=True)
        t.stamp(x0 + 1, y0 + 1, one(1), rc("wall", 0.80), cover=True)
        t.stamp(x0 + 3, y0 + 2, g, (0.02, 0.02, 0.05), cover=True)
    for x, y in ((49, 351.8), (72.5, 348.0), (96.5, 344.2), (117.6, 341.0)):
        rivet(t, x, y, 1.1)


def lever_lamps(t):
    """A lever's lamp is the plate you hit and the edge of its sign: the whole of it lights."""
    i = t.lamprun("levers", 3, LIT, [(124, 22, 32), (112, 76, 28), (24, 48, 116)], [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 700)
    w = (slice(320, 372), slice(40, 130))
    for k, (x, y) in enumerate(LEVERS):
        d = E.sd_seg(E.XW[w], E.YW[w], T((x - 7, y + 1.05)), T((x + 7, y - 1.05))) - 2.9
        hi = E.sd_seg(E.XW[w], E.YW[w], T((x - 6, y + 0.3)), T((x + 6, y - 1.5))) - 0.45
        x0, y0 = int(x) - 7, int(round(y)) - 14
        rim = np.zeros((H, W), bool)
        rim[y0:y0 + 11, x0:x0 + 17] = True
        rim[y0 + 1:y0 + 10, x0 + 1:x0 + 16] = False
        t.label(w, rim[w] | (d < 0) & (hi > 0) & (E.YW[w] > (y0 + 11.6) * ASP), i + k)


LIT = [(255, 92, 72), (255, 214, 96), (112, 182, 255)]
RODDING = [(119, 335.3), (131, 323.3), (165.7, 323.3), (165.7, 275), (173, 265.3)]


def lever_arms(t):
    """Three poses: which of the arms is thrown over. Upright they are steel; the one that is over is in its colour.
    And seven for the rodding: still, and a pulse on its way to the points."""
    w = (slice(316, 352), slice(48, 134))
    X, Y = E.XW[w], E.YW[w]
    fr = []
    arm = []
    for x, y in LEVERS:
        fx, fy = x + 0.5, (y - 14.6) * ASP
        both = []
        for ang in (-90, -28):
            a = math.radians(ang)
            tx, ty = fx + 15.5 * math.cos(a), fy + 15.5 * math.sin(a)
            both.append((np.minimum(E.sd_seg(X, Y, (fx, fy), (tx, ty)) - 1.3, np.hypot(X - tx, Y - ty) - 3.4) < 0) & (np.hypot(X - fx, Y - fy) > 2.2))
        both[0] &= ~both[1]
        arm.append(both)
    dark = np.zeros(X.shape, bool)                                        # a slot of shade behind them, so that where one was is not a ghost
    for u, o in arm:
        dark |= u | o
    grown = dark.copy()
    for _ in range(1):
        grown[1:] |= dark[:-1]
        grown[:-1] |= dark[1:]
        grown[:, 1:] |= dark[:, :-1]
        grown[:, :-1] |= dark[:, 1:]
    free = t.cover_w()[w] < 0.5
    t.lab[w][grown & free] = 0
    ground = np.array((0.022, 0.028, 0.052))
    t.stamp(w[1].start, w[0].start, grown & free, ground, cover=True)
    for k in range(3):
        g = np.zeros(X.shape + (3,), np.float32) + ground
        for n, (u, o) in enumerate(arm):
            g[o if n == k else u] = np.array(LIT[n]) / 255.0 if n == k else rc("wall", 0.72)
        fr.append((np.repeat(np.repeat(g, 2, 0), 2, 1), E.scale_mask(dark, 2, 2) * 1.0))
    sl = (slice(w[0].start * 2, w[0].stop * 2), slice(w[1].start * 2, w[1].stop * 2))
    t.poses("arms", sl, fr, 6, 900, free=np.ones((H, W), bool))
    t.overhead[w] |= dark
    for x, y in LEVERS:
        rivet(t, x + 0.5, y - 14.6, 2.6, "brass")
    # the pulse: four lengths of the rod, brightest one after another
    w = (slice(258, 342), slice(112, 182))
    d, s, side = E.pline_stn(E.XW[w], E.YW[w], lines(RODDING))
    ln = sum(math.hypot(b[0] - a[0], (b[1] - a[1]) * ASP) for a, b in zip(RODDING, RODDING[1:]))
    base, hot = tuple(255 * rc("wall", 0.42)), (255, 250, 214)
    at = (1.2, 2.7, 4.2, 5.7)
    i = t.run("rods", 4, [[K.lerp(base, hot, max(0.0, 1 - abs(p - a) / 1.3) if p else 0.0) for a in at] for p in range(7)], 110, "state")
    m = (d < 2.5) & (s > 0.5) & (s < ln - 0.5) & (np.abs(d - 1.7) < 0.75) & ~t.railpix[w] & (t.lab[w] == 0)
    for c in ((131.5, 323.4), (165.6, 323.4), (165.6, 276)):
        m &= np.hypot(E.XW[w] - c[0], E.YW[w] - c[1] * ASP) > 3.2
    t.lab[w][m] = (i + np.clip(s / ln * 4, 0, 3.99).astype(int))[m]


WINDOWS = ((253.5, 455), (274.5, 455), (295.5, 455))
ROUTES = ("""
......#######..
......#######..
......#+++++#..
......#.....#..
......#.....#..
......#.....#..
......#.....#..
...####..####..
..####+.####+..
..###++.###++..
...++....++....
""", """
..#.........#..
..##+.....+##..
..###########..
.#+++##.##+++#.
.#+...#.#...+#.
.#+.#.###.#.+#.
.#+...#.#...+#.
..#+++###+++#..
..+####.####+..
...+#######+...
.....+++++.....
""", """
....#######....
..##+..+..+##..
..#....#....#..
.#+....#....+#.
.#.....#.....#.
.#+....####.+#.
.#...........#.
.#+.........+#.
..#.........#..
..##+..+..+##..
....#######....
""")


def dest(t):
    """The route indicator: part of display 2's own casting, which goes on past its shoulder and round three turned
    brass windows. In each an enamel in the lever's colour; behind the one the rail is set for there is a flame.
    A rod comes down to it from under the iron floor, as the frame's rodding goes to the points."""
    sl = E.mwin(226, 404, 314, 494)
    X, Y = E.XM[sl], E.YM[sl]
    # the rod and its gland in the floor's edge
    for x0 in (272.6, 276.4):
        r = np.maximum(np.abs(X - x0) - 0.8, np.maximum(410 * ASP - Y, Y - 438 * ASP))
        t.paint(sl, 0.6 * np.clip(1 - slide(r, 5, 5) / 3, 0, 1), (0, 0, 0.01))
        t.paint(sl, E.aa(r - 0.7), (0.01, 0.01, 0.02), cover=True)
        t.paint(sl, E.aa(r), rc("wall", np.clip(0.62 - 0.35 * (X - x0), 0, 1)), cover=True)
    for y0, w0, rp in ((411, 5.4, "iron"), (425, 3.6, "brass")):
        b = E.sd_box(X, Y, 274.5 - w0, y0 * ASP - 2.2, 274.5 + w0, y0 * ASP + 2.2) - 0.8
        solid(t, sl, b, rp, 0.72, 1.3, sh=0.5, by=(3, 4), soft=3)
    # the casting: the housing's shoulder carried on, three lobes, a scroll below that holds it up
    arm = E.sd_poly(X, Y, lines([(228, 427), (239, 428.6), (247, 435), (258, 439.5), (296, 439.5), (296, 470), (258, 470), (250, 474), (243, 481), (239, 490), (228, 490)]))
    d = np.minimum(arm, np.min([np.hypot(X - x, Y - y * ASP) - 12.8 for x, y in WINDOWS], 0))
    d = np.minimum(d, E.sd_ell(X, Y, (274.5, 439.5 * ASP), 13.5, 6.4))                                  # its crown
    bite = np.hypot(X - 250.5, Y - 484.5 * ASP) - 6.2                                                 # the scroll's eye
    d = np.maximum(d, -bite)
    t.paint(sl, 0.75 * np.clip(1 - slide(d, 7, 10) / 7, 0, 1) * (X > 240), (0, 0, 0.01))
    out = X > 233.5
    t.paint(sl, E.aa(d - 0.9) * out, (0, 0, 0.02), cover=True)
    v = np.clip(0.56 + 0.8 * C.perlage(X, Y, 6) - 0.0022 * (Y - 440 * ASP), 0, 1)
    t.paint(sl, E.aa(d) * out, C.shade(d, 1.9, "iron", v), cover=True)
    t.paint(sl, E.aa(np.abs(d + 2.6) - 0.5) * (X > 240.5) * (X < 262) * (Y < 446 * ASP), rc("brass", 0.60), cover=True)               # the gilt line the display's bezel has
    # the scroll: a brass volute
    th = np.arctan2(Y - 480.5 * ASP, X - 247.5)
    q = np.hypot(X - 247.5, Y - 480.5 * ASP)
    vol = np.abs(np.mod(q - 1.05 * (th + math.pi) / TAU * 3.4, 3.4) - 1.7) - 0.75
    vol = np.maximum(vol, q - 6.6)
    t.paint(sl, E.aa(q - 7.4), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(vol), rc("brass", np.clip(0.62 - 0.04 * (X - 247.5) - 0.05 * (Y - 480.5 * ASP), 0.15, 1)), cover=True)
    t.paint(sl, E.aa(q - 1.7), rc("brass", 0.95), cover=True)
    for x, y in ((243.5, 440), (264, 466.8), (285, 466.8), (264, 443.4), (285, 443.4)):
        t.screw((x, y), 1.7, "blue", 0.6, cover=True)
    # its name, on the crown
    m = E.text_mask("RAIL", E.F3)
    s2 = E.mwin(264, 432, 286, 442)
    solid(t, s2, E.sd_box(E.XM[s2], E.YM[s2], 266, 434.2 * ASP, 283, 440.8 * ASP) - 0.8, "brass", 0.60, 0.9, sh=0.3, by=(1, 2), soft=2)
    t.stamp(267, 435, m, (0.03, 0.02, 0.02), cover=True)
    t.rich.append((238, 430, 312, 474))
    # the windows
    t.zone = "low"
    i = t.lamprun("dest", 3, [(255, 126, 92), (255, 222, 120), (138, 204, 255)], [(62, 16, 22), (58, 38, 16), (16, 32, 76)], [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 700)
    t.zone = None
    INKS = [(0.50, 0.10, 0.13), (0.60, 0.40, 0.14), (0.14, 0.30, 0.66)]
    bay = np.tile(E.BAYER4, (H // 4 + 1, 81))[:H, :W]
    for k, (cx, cy) in enumerate(WINDOWS):
        q, th = np.hypot(X - cx, Y - cy * ASP), np.arctan2(Y - cy * ASP, X - cx)
        lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83)
        t.paint(sl, E.aa(q - 11.6), (0.01, 0.008, 0.01), cover=True)
        prof = np.where(q > 9.7, 0.62 + 0.40 * lit, 0.50 - 0.40 * lit) + 0.06 * np.cos(3 * th + 1.0)          # two turned steps
        t.paint(sl, E.aa(q - 11.0), rc("brass", np.clip(prof, 0.08, 1)), cover=True)
        t.paint(sl, E.aa(q - 8.8), (0.01, 0.008, 0.01), cover=True)
        w = E.bwin([(cx, cy)], 12, "w")
        x, y = E.XW[w] - cx, E.YW[w] - cy * ASP
        r = np.hypot(x, y)
        t.lab[w][r < 12] = 0
        glow = (r < 8.6) & ((r < 6.8) | ((r - 6.8) / 4.2 < 1 - bay[w]))                                 # brightest in the middle
        spill = (r >= 9.0) & (r < 10.0) & (bay[w] < 0.40) & (y > -2)                                     # and a little of it on the brass
        t.lab[w][glow | spill] = i + k
        t.stamp(w[1].start, w[0].start, (r < 8.6) & ~glow, np.array(INKS[k]) * 0.45, cover=True)
        g = ROUTES[k].split()
        x0, y0 = int(math.floor(cx - 7)), int(round(cy - 5.5))
        for j, row in enumerate(g):
            for n, ch in enumerate(row):
                if ch != ".":
                    t.lab[y0 + j, x0 + n] = 0
                    t.stamp(x0 + n, y0 + j, np.ones((1, 1), bool), (0.02, 0.015, 0.03) if ch == "#" else INKS[k], cover=True)
        a = np.degrees(np.arctan2(y, x))
        shine = (np.abs(r - 7.6) < 0.7) & (a > -165) & (a < -112)                                       # the lamp's light on the glass
        t.lab[w][shine] = 0
        t.stamp(w[1].start, w[0].start, shine, rc("wall", 0.80), cover=True)
        dot = (np.hypot(x + 3.6, y + 5.0) < 0.9)
        t.lab[w][dot] = 0
        t.stamp(w[1].start, w[0].start, dot, rc("wall", 1.0), cover=True)


# ========================================================================= the vane ==
VANE = (185, 189.5)


def vane(t):
    """A governor on a wire across the mice's run: four cups that spin when a ball goes by."""
    bar(t, (174, 190), (207, 190), 0.7, "brass", 0.62, sh=0.45)
    t.zone = "top"
    lit = [(255, 236, 170), (206, 158, 66), (122, 80, 28), (52, 32, 16), (52, 32, 16)]
    i = t.run("vane", 5, K.rotate([lit[-k % 5] for k in range(5)]), 70)
    t.zone = None
    w = E.bwin([VANE], 13, "w")
    x, y = E.XW[w] - VANE[0], E.YW[w] - VANE[1] * ASP
    q, th = np.hypot(x, y), np.arctan2(y, x)
    u = np.mod(th * 4 / TAU, 1) * 5
    m = (q < 10.6) & (E.YW[w] < 199 * ASP)
    cup = (q > 6.0) | (np.abs(np.mod(u, 1) - 0.5) * TAU / 20 * q < 0.8)
    t.stamp(w[1].start, w[0].start, (q < 11.4) & (E.YW[w] < 199 * ASP), (0.012, 0.012, 0.026), cover=True)
    t.lab[w][m] = 0
    t.lab[w][m & cup] = (i + np.floor(u).astype(int) % 5)[m & cup]
    s2 = E.bwin([VANE], 6)
    q = np.hypot(E.XM[s2] - VANE[0], E.YM[s2] - VANE[1] * ASP)
    t.lab[w][np.hypot(x, y) < 3.0] = 0
    solid(t, s2, q - 2.7, "ruby", 0.8, 1.2, sh=0)


# =================================================================== the night's work ==
JOBS = ((120, 533.5), (140, 526.5), (160, 524), (180, 526.5), (200, 533.5))
PICTURES = ("""
....#####....
..##.....##..
.#..####...#.
.#.#....#..#.
.#.#.##.#..#.
.#.#..#.#..#.
.#..#...#.#..
..#..###..#..
...##....#...
""", """
..##.........
.########....
.#########...
..##..#####..
..##.........
..##.........
..##.........
..##.........
.######......
""", """
.....#######.
.....#######.
.....#.....#.
.....#.....#.
.....#.....#.
...###...###.
..####..####.
..####..####.
...##....##..
""", """
.......###....
......#...#...
...####...##..
..######.####.
.##########.##
.#############
.############.
#..##...##....
#......##.....
.######.......
""", """
....#####....
..##..#..##..
.#....#....#.
.#....#....#.
#.....#.....#
.#....####.#.
.#.........#.
..##.....##..
....#####....
""")


def jobs(t):
    """The night's work: five pictures in an arc over the turn-backs. Each bulb is split in two, level:
    entries 0 to 4 are the lower halves, 5 to 9 the upper. A job begun lights the lower, a job done both."""
    sl = E.mwin(98, 500, 222, 584)
    X, Y = E.XM[sl], E.YM[sl]
    d = np.minimum(E.sd_pline(X, Y, lines(JOBS)) - 12.0, E.sd_pline(X, Y, lines([(134, 555), (160, 562), (186, 555)])) - 12.5)
    d = np.minimum(d, E.sd_poly(X, Y, lines([JOBS[0], JOBS[2], JOBS[4], (186, 555), (160, 562), (134, 555)])))
    d = np.minimum(d, E.sd_box(X, Y, 124, 505.6 * ASP, 196, 516 * ASP) - 1.5)
    t.paint(sl, E.aa(d - 0.8), (0.01, 0.01, 0.02), cover=True)
    v = 0.27 + 0.6 * C.perlage(X, Y, 6.5)
    e = np.abs(d + 1.5) - 0.6
    t.paint(sl, E.aa(d), rc("iron", np.clip(v, 0, 1)), cover=True)
    t.paint(sl, E.aa(e), rc("brass", 0.52), cover=True)
    word(t, 160, 508, "THE NIGHT'S WORK", "brass", 0.92, font=F3Q)
    t.zone = "low"
    on, off = [(110, 176, 255), (255, 96, 74), (120, 240, 170), (255, 170, 120), (255, 214, 96)], [(20, 34, 72), (66, 20, 22), (18, 52, 44), (70, 38, 26), (66, 46, 20)]
    i = t.lamprun("jobs", 10, on * 2, off * 2, [[1.0 if k % 5 <= f else 0.0 for k in range(10)] for f in range(-1, 5)], 420)
    t.zone = None
    for k, c in enumerate(JOBS):
        w = E.bwin([c], 12, "w")
        x, y = E.XW[w] - c[0], E.YW[w] - c[1] * ASP
        insert(t, w, np.hypot(x, y) - 8.9, i + k, 1.3)
        t.label(w, (t.lab[w] == i + k) & (y < 0), i + 5 + k)
        g = np.array([[ch == "#" for ch in r] for r in PICTURES[k].split()])
        x0, y0 = int(round(c[0] - g.shape[1] / 2)), int(round(c[1] - g.shape[0] / 2))
        t.lab[y0:y0 + g.shape[0], x0:x0 + g.shape[1]][g] = 0
        t.stamp(x0, y0, g, (0.01, 0.01, 0.02), cover=True)


F3Q = dict(E.F3)
F3Q["'"] = "010/010/000/000/000"


def ramp_arrow(t):
    """Two chevrons that climb the ramp, and three that lead from her claw to the siding's mouth."""
    i = t.run("climb", 3, [[K.lerp((14, 52, 54), (150, 255, 214), v) for v in p] for p in ((0.1, 0.2, 1), (0.2, 1, 0.4), (1, 0.4, 0.1), (0.4, 0.1, 0))], 130)
    w = E.wwin(166, 316, 246, 402)
    x, y = E.XW[w] - 191, E.YW[w] / ASP
    ok = (t.lab[w] == 0) & ~t.railpix[w]
    for k, y0 in ((1, 380), (2, 391)):                                    # below the end of the track, not under it
        t.label(w, (np.abs(y - y0 - np.abs(x) * 0.62) < 2.1) & (np.abs(x) < 9.0 + 0.8 * k) & ok, i + k)
    u = MOUTHWAY
    x, y = E.XW[w] - 206, E.YW[w] - 316 * ASP
    a, b = x * u[0] + y * u[1], np.abs(-x * u[1] + y * u[0])               # a: out of the mouth, b: off its line
    for k, a0 in enumerate((15.5, 27.0, 38.5)):
        t.label(w, (np.abs(a - a0 - b * 0.75) < 2.5) & (b < 7.6 + 0.8 * k) & ok, i + k)


def lane_arrows(t):
    """From the top flipper, up between the bells and round over the clock: six chevrons, the ramp's own three colours."""
    i = t.runs["climb"]["start"]
    P = [(86, 167), (103, 147), (118, 127), (130, 105), (142, 84), (159, 64), (184, 50)]
    for k, (a, b) in enumerate(zip(P, P[1:])):
        A, B = T(a), T(b)
        ln = math.hypot(B[0] - A[0], B[1] - A[1])
        u = ((B[0] - A[0]) / ln, (B[1] - A[1]) / ln)
        w = E.bwin([a], 12, "w")
        x, y = E.XW[w] - A[0], E.YW[w] - A[1]
        f, q = x * u[0] + y * u[1], np.abs(-x * u[1] + y * u[0])
        m = (np.abs(f + q * 0.75) < 2.3) & (q < 7.4) & (t.cover_w()[w] < 0.5)
        t.lab[w][m] = i + 2 - k % 3


MOUTHWAY = (0.495, 0.869)                                                 # from the siding's mouth to the middle of the claw's stroke


def ramp(t):
    """Its flared mouth: a tongue of copper that rises between two cheeks."""
    sl = E.mwin(146, 338, 238, 410)
    X, Y = E.XM[sl], E.YM[sl]
    y = Y / ASP
    d = E.sd_poly(X, Y, lines([(173, 350), (209, 350), (212, 378), (222, 399), (191, 403), (160, 399), (170, 378)]))
    v = np.clip((403 - y) / 52, 0, 1)
    band = 0.05 * (np.mod(y, 5) < 1)
    t.paint(sl, E.aa(d), rc("copper", np.clip(0.20 + 0.30 * v - band - 0.16 * np.clip((X - 191) / 24, 0, 1) + 0.10 * (t.n3[sl] - 0.5), 0, 1)), cover=True)
    t.paint(sl, E.aa(np.abs(d + 1.5) - 0.5) * (y > 397), rc("brass", 0.8))
    for x in (166, 191, 216):
        rivet(t, x, 400 if x != 191 else 401.4, 1.0, cover=False)
    # its far end drops away into the dark
    t.paint(sl, E.aa(d) * np.clip((362 - y) / 12, 0, 1) * 0.85, (0.01, 0.01, 0.02))


# ============================================================================ the rest ==
def stone(t):
    """The tower's own wall, down each side of the table: dressed blue stone, and an iron strap."""
    for x0, x1 in ((0, 8), (312, 320)):
        sl = E.mwin(x0, 66 if x0 == 0 else 86, x1, 640)
        X, Y = E.XM[sl], E.YM[sl]
        row = np.floor(Y / 19)
        e = np.mod(Y, 19)
        v = 0.40 + 0.16 * np.mod(np.sin(row * 7.7 + x0) * 99, 1) + (t.n1[sl] - 0.5) * 0.5 + 0.20 * (e < 1.6) - 0.34 * (e > 17.6)
        t.paint(sl, np.ones(v.shape), rc("iron", np.clip(v, 0, 1)), cover=True)


def spokes(t, c, r, hub, teeth):
    """A small wheel in a window, its teeth going round in the big wheels' own four colours."""
    i = t.runs["train"]["start"]
    sl = E.bwin([c], r + 3)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * ASP
    q = np.hypot(X, Y)
    t.paint(sl, E.aa(q - r - 0.4), (0.03, 0.012, 0.012), cover=True)
    t.paint(sl, E.aa(q - hub), C.shade(q - hub, 1.0, "brass", 0.72), cover=True)
    t.paint(sl, E.aa(q - hub * 0.35), (0.02, 0.01, 0.01), cover=True)
    w = E.bwin([c], r + 2, "w")
    x, y = E.XW[w] - c[0], E.YW[w] - c[1] * ASP
    q = np.hypot(x, y)
    m = (q < r) & (q > hub + 0.2)
    t.lab[w][m] = (i + np.floor(np.arctan2(y, x) * teeth * 4 / TAU + 0.5).astype(int) % 4)[m]


def wedge(t):
    """The small solid corner on the left: an iron bracket and the bolt that holds it."""
    sl = E.mwin(0, 426, 44, 474)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines([(4, 434), (8, 436), (24, 449), (8, 462), (4, 464)]))
    t.paint(sl, 0.75 * np.clip(1 - slide(d, 6, 9) / 7, 0, 1), (0, 0, 0.01))
    t.paint(sl, E.aa(d), rc("iron", np.clip(0.50 + C.perlage(X, Y, 6), 0, 1)), cover=True)
    t.screw((13.5, 449), 4.4, "brass", 0.6, cover=True)


GATE = ((8, 478), (34, 495))


def latch(t):
    """The gate that shuts the drop. Open, it hangs down flat against the wall; shut, it is a bright bar from the
    wall to the divider with a green lamp over it. It moves over an iron sill, so that no wheel shows through."""
    A, B = T(GATE[0]), T(GATE[1])
    ln = math.hypot(B[0] - A[0], B[1] - A[1])
    u = ((B[0] - A[0]) / ln, (B[1] - A[1]) / ln)
    sl = E.mwin(4, 456, 48, 516)
    X, Y = E.XM[sl], E.YM[sl]
    c = (25, 474)
    lamp = np.hypot(X - c[0], Y - c[1] * ASP)
    fold = E.sd_seg(X, Y, (12.4, A[1] + 2), (12.4, A[1] + 32)) - 3.6
    d = np.minimum(np.minimum(E.sd_seg(X, Y, A, B) - 4.2, fold), lamp - 9.4)
    d = np.maximum(d, 9.5 - X)
    t.paint(sl, E.aa(d - 0.9), (0.01, 0.01, 0.02), cover=True)
    sill = np.array((0.022, 0.020, 0.030))
    t.paint(sl, E.aa(d), sill, cover=True)
    t.paint(sl, E.aa(np.abs(lamp - 8.0) - 0.8), rc("wall", 0.50), cover=True)
    fr = []
    w = (slice(456, 516), slice(4, 48))
    X, Y = E.XW[w], E.YW[w]
    WH, MD, BR, DK = rc("wall", 1.0), rc("wall", 0.42), rc("brass", 0.80), np.array((0.01, 0.01, 0.02))
    ON, OFF, INK = np.array((0.38, 1.0, 0.50)), np.array((0.03, 0.12, 0.09)), np.array((0.01, 0.04, 0.03))
    x, y = X - c[0], Y - c[1] * ASP
    lamp = np.hypot(x, y)
    lock = np.minimum(E.sd_box(x, y, -3.6, -0.6, 3.6, 4.6), np.maximum(np.abs(np.hypot(x, y + 1.2) - 2.7) - 0.75, y + 0.6))
    t.stamp(w[1].start, w[0].start, (lamp < 7.3) & (lock < 0), INK, cover=True)
    for k in (0, 1):
        rgb, al = np.zeros(X.shape + (3,), np.float32) + sill, np.zeros(X.shape, np.float32)
        a, b = (A, B) if k else ((12.4, A[1] + 1), (12.4, A[1] + 1 + 30))
        q = E.sd_seg(X, Y, a, b)
        s = (X - a[0]) * (b[0] - a[0]) / ln + (Y - a[1]) * (b[1] - a[1]) / ln
        up = (X - a[0]) * u[1] - (Y - a[1]) * u[0] > -1.0                      # its upper edge
        g = np.where((np.mod(s + 1, 11.0) < 3.4)[..., None], BR, np.where(up[..., None], WH, MD)) if k else np.zeros(X.shape + (3,)) + MD
        r = 2.7 if k else 1.5
        rgb = np.where((q < r + (1.0 if k else 0))[..., None], np.where((q < r)[..., None], g, DK), rgb)
        m = (lamp < 7.3) & (lock >= 0)
        rgb = np.where(m[..., None], ON if k else OFF, rgb)
        al = np.where(m | (q < r + (1.0 if k else 0)), 1.0, al) * (X > 10)
        fr.append((np.repeat(np.repeat(rgb, 2, 0), 2, 1), E.scale_mask(al, 2, 2)))
    t.zone = "low"
    t.poses("latch", sl, fr, 5, 1500, key=(ON,))
    t.zone = None


# ======================================================================== the catch ==
CATCH, DIAL = (22, 606), (60, 597)                                         # where the ball sits, and the watch beside it
LANE = (10.0, 33.4)


def helix(X, Y, x0, y0, y1, r, turns, wire):
    """A thick coil spring from the side: (field of its near strands, of its far ones, light across a strand)."""
    p = (y1 - y0) / turns
    near, far = np.full(X.shape, 9.0, np.float32), np.full(X.shape, 9.0, np.float32)
    for k in range(int(turns) + 1):
        a = y0 + p * k
        if k < turns:
            near = np.minimum(near, E.sd_seg(X, Y, (x0 - r, a), (x0 + r, a + p * 0.55)) - wire)
        if k:
            far = np.minimum(far, E.sd_seg(X, Y, (x0 + r, a - p * 0.45), (x0 - r, a)) - wire * 0.8)
    return near, far


def catch(t):
    """What brings a lost ball back: ONE machine. A stone-lined well; in it a brass bowl on a spring, which rides a
    rack; the rack turns a pinion, the pinion a wheel, and on the wheel's arbor is a watch that is wound backwards."""
    sl = E.mwin(4, 546, 96, 640)
    X, Y = E.XM[sl], E.YM[sl]
    y_ = Y / ASP
    # the housing: an iron plate cut to lie under the guide wall
    case = E.sd_poly(X, Y, lines([(4, 652), (4, 555), (34, 553.5), (40, 558.5), (82, 580), (86, 588), (85, 603), (81, 612), (85, 621), (85, 652)])) - 1.0
    case = np.maximum(case, 9.4 - X)
    t.paint(sl, 0.75 * np.clip(1 - slide(case, 6, 8) / 7, 0, 1) * (t.wall[sl] < 0.4), (0, 0, 0.01))
    t.paint(sl, E.aa(case - 0.9) * (X > 9.8), (0.01, 0.01, 0.02), cover=True)
    v = 0.46 - 0.0026 * (Y - 560 * ASP) - 0.0012 * (X - 40) + 0.55 * C.perlage(X, Y, 7)
    t.paint(sl, E.aa(case), C.shade(case, 1.4, "iron", np.clip(v, 0, 1)), cover=True)
    t.paint(sl, E.aa(np.abs(case + 2.7) - 0.55) * (X > 36), rc("brass", 0.62), cover=True)
    t.may.append(("low", E.reduce2(_full(sl, E.aa(case - 0.9)))[..., 0] > 0.5, CN + ["ash"]))
    # the well: courses of dressed stone, lit from the upper left, going down into the dark
    top = 557.5 * ASP + 0.028 * (X - 21.7) ** 2
    lane = np.maximum(np.maximum(LANE[0] - X, X - LANE[1]), top - Y)
    t.paint(sl, E.aa(lane - 2.4) * (X > 9.4), rc("ash", np.clip(0.80 - 0.012 * (Y - top) + 0.2 * (np.mod(X, 7.8) < 6.9), 0.1, 1)), cover=True)   # its coping
    t.paint(sl, E.aa(lane - 0.7), (0.01, 0.01, 0.015), cover=True)
    dep = np.clip((y_ - 560) / 34, 0, 1)
    row = np.floor((Y - 3) / 9.4)
    e, u = np.mod(Y - 3, 9.4), np.mod(X + 6.2 * np.mod(row, 2) + 1.5, 12.4)
    tone = 0.62 + 0.14 * np.mod(np.sin(row * 7.7 + np.floor((X + 6.2 * np.mod(row, 2) + 1.5) / 12.4) * 3.1) * 99, 1) + 0.18 * (t.n3[sl] - 0.5)
    tone = np.where((e < 1.0) | (u < 0.9), 0.10, np.where((e < 1.9) | (u < 1.8), tone + 0.18, np.where(e > 8.4, tone - 0.14, tone)))
    tone = tone * (1 - 0.95 * dep) * (0.42 + 0.58 * np.clip((X - LANE[0]) / 13, 0, 1)) * np.clip((Y - top) / 7, 0.25, 1)
    t.paint(sl, E.aa(lane), rc("ash", np.clip(tone, 0, 1)), cover=True)
    # the guide rod on the left, the rack on the right
    rod = np.maximum(np.abs(X - 12.0) - 1.15, 562 * ASP - Y)
    t.paint(sl, E.aa(rod - 0.7), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(rod), rc("wall", np.clip((0.86 - 0.30 * (X - 11.2)) * (1 - 0.55 * dep), 0, 1)), cover=True)
    for y in (563, 584, 634):
        s2 = E.mwin(8, y - 3, 17, y + 4)
        solid(t, s2, E.sd_box(E.XM[s2], E.YM[s2], 10.4, y * ASP - 1.4, 13.8, y * ASP + 1.4) - 0.3, "brass", 0.7, 0.9, sh=0)
    rk = np.maximum(np.abs(X - 35.6) - 1.7, 563 * ASP - Y)
    slot = E.sd_box(X, Y, 33.2, 561 * ASP, 41.2, 650 * ASP) - 0.6
    t.paint(sl, E.aa(slot - 0.8), rc("iron", 0.72), cover=True)
    t.paint(sl, E.aa(slot), (0.012, 0.012, 0.02), cover=True)
    t.paint(sl, E.aa(rk), rc("brass", np.clip(0.80 - 0.18 * (X - 34.4), 0.2, 1)), cover=True)
    # the wheel under the watch, and the pinion that joins it to the rack
    c = T(DIAL)
    wheel_, pin = (c[0], c[1], 24, 18.6, 21.6), None
    a = math.radians(120)
    pin = (c[0] + 28.6 * math.cos(a), c[1] + 28.6 * math.sin(a), 10, 6.4, 9.4)
    t.fixed += [(q[0], q[1] / ASP) for q in (wheel_, pin)]
    for gx, gy, n, root, tip in (wheel_, pin):
        q = np.hypot(X - gx, Y - gy)
        t.paint(sl, 0.6 * np.clip(1 - (np.hypot(X - gx - 2.5, Y - gy - 3.5) - tip) / 4, 0, 1) * (case < -1), (0, 0, 0.01), cover=False)
        t.paint(sl, E.aa(q - tip - 0.8), (0.012, 0.012, 0.02), cover=True)
        t.paint(sl, E.aa(q - root), C.shade(q - root, 1.2, "brass" if n > 12 else "copper", C.brushed(X, Y, (gx, gy), 0.56)), cover=True)
    rivet(t, pin[0], pin[1] / ASP, 2.2, "wall")
    # the watch: a deep gilt bezel, engraved with the way it goes, and its crown and bow
    q, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83)
    bow = np.abs(np.hypot(X - c[0], (Y - c[1] + 24.2) * 1.05) - 4.4) - 1.0
    solid(t, sl, np.maximum(bow, Y - c[1] + 20.5), "brass", 0.8, 0.9, sh=0.4, by=(2, 3), soft=3)
    crown = E.sd_box(X, Y, c[0] - 3.6, c[1] - 20.6, c[0] + 3.6, c[1] - 15.6) - 0.6
    solid(t, sl, crown, "brass", 0.72, 1.0, sh=0.3, by=(2, 3), soft=3)
    t.paint(sl, E.aa(crown + 0.7) * (np.mod(X - c[0] + 0.6, 1.8) < 0.7), rc("brass", 0.25), cover=True)
    t.paint(sl, E.aa(q - 17.8), (0.01, 0.008, 0.01), cover=True)
    prof = np.where(q > 16.2, 0.60 + 0.40 * lit, np.where(q < 12.2, 0.44 - 0.36 * lit, 0.80 + 0.10 * lit))
    t.paint(sl, E.aa(q - 17.0), rc("brass", np.clip(prof, 0.10, 1)), cover=True)
    deg = np.degrees(th)
    eng = (np.abs(q - 14.2) < 1.0) & (deg > -58) | (np.abs(q - 14.2) < 1.0) & (deg < -150)                                     # the arrow, cut in the brass
    eng |= E.sd_poly(X - c[0], Y - c[1], [(16.8 * math.cos(-0.98), 16.8 * math.sin(-0.98)), (11.8 * math.cos(-0.98), 11.8 * math.sin(-0.98)), (14.0 * math.cos(-1.53), 14.0 * math.sin(-1.53))]) < 0
    t.paint(sl, eng * 1.0, rc("brass", 0.02), cover=True)
    t.paint(sl, E.aa(q - 11.6), (0.01, 0.01, 0.02), cover=True)
    # the plate, engraved and screwed on
    s3 = E.mwin(46, 616, 86, 636)
    b = E.sd_box(E.XM[s3], E.YM[s3], 50.5, 620.6 * ASP, 81.0, 631.8 * ASP) - 0.8
    solid(t, s3, b, "brass", 0.66, 1.2, sh=0.6, by=(2, 3), soft=3)
    bk = E.text_mask("BACK", E.F5)
    t.stamp(55, 624, bk, rc("brass", 1.0), cover=True)
    t.stamp(54, 623, bk, (0.10, 0.05, 0.03), cover=True)
    for x in (52.4, 79.4):
        rivet(t, x, 626.2, 1.1, "wall")
    for p in ((42.5, 563.5), (80.5, 583.5), (80, 607), (44, 634.5), (81, 635.5)):
        t.screw(p, 1.7, "blue", 0.6, cover=True)
    # the spring on its turned base
    s2 = E.mwin(12, 612, 33, 640)
    X2, Y2 = E.XM[s2], E.YM[s2]
    near, far = helix(X2, Y2, 22, 619.6 * ASP, 632 * ASP, 6.2, 3, 1.45)
    t.paint(s2, E.aa(far - 0.6), (0.01, 0.01, 0.02), cover=True)
    t.paint(s2, E.aa(far), rc("wall", 0.16), cover=True)
    t.paint(s2, E.aa(near - 0.7), (0.01, 0.01, 0.02), cover=True)
    t.paint(s2, E.aa(near), rc("wall", np.clip(0.74 - 0.055 * (X2 - 22) - 0.18 * near * (near > -0.7), 0.1, 1)), cover=True)
    for y0, y1, w0 in ((631.5, 634.0, 7.0), (634.0, 640.0, 9.6)):
        b = E.sd_box(X2, Y2, 22 - w0, y0 * ASP, 22 + w0, y1 * ASP) - 0.5
        k = (X2 - 22) / w0
        t.paint(s2, E.aa(b - 0.8), (0.01, 0.01, 0.02), cover=True)
        t.paint(s2, E.aa(b), rc("brass", np.clip(0.60 - 0.34 * k - 0.30 * k * k + 0.5 * np.exp(-((k + 0.45) / 0.16) ** 2) - 0.2 * (np.mod(Y2, 3.6) < 0.8), 0.05, 1)), cover=True)

    # ---- what moves, in whole pixels, each with one history
    w = (slice(546, 640), slice(4, 96))
    X, Y = E.XW[w], E.YW[w]
    ground = E.reduce2(t.rgb)[w]
    x, y = X - c[0], Y - c[1]
    q, deg = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    glass = q < 11.4
    ink = glass & (np.abs(np.mod(deg / 30 + 0.5, 1) - 0.5) * math.radians(30) * q < 0.62) & (q > 8.6) & (q < 10.4)
    hub = q < 2.1
    shine = glass & (np.abs(q - 8.0) < 0.6) & (deg > -168) & (deg < -118)
    ink &= np.minimum(np.abs(x), np.abs(y)) > 2                              # (the hand itself marks the quarters)
    t.stamp(w[1].start, w[0].start, ink, (0.03, 0.03, 0.08), cover=True)
    t.stamp(w[1].start, w[0].start, hub, rc("brass", 0.80), cover=True)
    t.stamp(w[1].start, w[0].start, shine, rc("wall", 0.90), cover=True)
    glass &= ~(ink & (np.minimum(np.abs(x), np.abs(y)) > 2) | hub | shine)
    hand = [np.abs(a) - np.where(b < 3.6, 1.05, np.where(b < 6.0, 2.5, 2.6 - (b - 6.0) * 0.62)) < 0 for a, b in ((x, -y), (y, -x), (x, y), (y, x))]    # up, left, down, right
    hand = [h & (b > 1.5) & (b < 10.0) & glass for h, b in zip(hand, (-y, -x, y, x))]
    cx, cy = X - CATCH[0], Y - CATCH[1] * ASP

    def bowl(up):
        v = cy + up * ASP
        r, a = np.hypot(cx, v), np.degrees(np.arctan2(v, cx))
        rim = np.hypot(np.abs(cx) - 9.9, v + 0.7) < 2.15
        body = (r > 8.3) & (r < 11.7) & (v > 0) & ~rim | (np.abs(cx) < 4.2) & (v > 10.5) & (v < 13.6)
        hi = body & (np.abs(r - 10.3) < 0.8) & (a > 98) & (a < 168) | rim & (cx * 0.55 / 9.9 * 0 + (np.abs(cx) - 9.9) * np.sign(cx) * 0.55 + (v + 0.7) * 0.83 < 0.2)
        return (rim | body) & ~hi, hi
    dn, up_ = bowl(0), bowl(12)
    near, far = helix(X, Y, 22, 606.4 * ASP, 619.6 * ASP, 6.2, 2, 1.3)
    mid = dn[0] & (np.abs(cx) < 8.2) & (cy > 1) & ((near < 0) | (far < 0))                              # where the stretched spring passes the place the bowl has left
    dn = (dn[0] & ~mid, dn[1])
    closed, raised_ = dn[0] | dn[1] | mid, up_[0] | up_[1]
    reach = (cy > -0.6) & (cy < 16.2) & ~closed & ~raised_ & (np.abs(cx) < 8.2)
    s_hi, s_lo = reach & (near < 0), reach & (far < 0) & ~(near < 0)
    jaw = np.abs(np.abs(cx) - 9.9 + np.clip((cy - 11) / 5, 0, 1) ** 2 * 2.4) < 1.5
    slack = jaw & (cy > 1.8) & (cy < 17.5) & ~closed & ~s_hi & ~s_lo
    # the lamp windows in the lining: little arches, each with a sill
    lampy = [563.5 + 8.0 * k for k in range(4)]
    side = np.zeros(X.shape, bool)
    step = np.zeros(X.shape, int)
    for k, y0 in enumerate(lampy):
        for x0 in (17.0, 30.0):
            f = np.minimum(np.hypot(X - x0, Y - y0 * ASP) - 1.7, np.maximum(np.abs(X - x0) - 1.7, np.abs(Y - y0 * ASP - 1.4) - 1.5))
            t.stamp(w[1].start, w[0].start, f < 1.1, rc("brass", 0.50 - 0.07 * k), cover=True)
            side |= f < 0.1
            step[f < 0.1] = (len(lampy) - 1 - k) % 3
    ground = E.reduce2(t.rgb)[w]
    teeth = np.zeros(X.shape, bool)
    odd = np.zeros(X.shape, bool)
    for gx, gy, n, root, tip in (wheel_, pin):
        q2 = np.hypot(X - gx, Y - gy)
        m = (q2 > root - 0.2) & (q2 < tip) & (q > 17.8)
        teeth |= m
        odd[m] = (np.mod(np.arctan2(Y - gy, X - gx) * n / TAU, 1) < 0.5)[m]
    m = (X > 37.2) & (X < 39.4) & (Y > 563 * ASP) & ~teeth
    teeth |= m
    odd[m] = (np.mod(Y / 5.05, 1) < 0.5)[m]
    WARM, COLD, DEAD, GLOW = np.array((1.0, 0.80, 0.42)), np.array((0.80, 0.93, 1.0)), np.array((0.13, 0.13, 0.16)), np.array((0.56, 0.84, 1.0))
    BLUED, DIM, DARK = np.array((0.05, 0.13, 0.46)), np.array((0.05, 0.08, 0.13)), np.array(E.dac(LOW[4][1][0])) / 255.0
    LO, HI = rc("brass", 0.60), rc("brass", 1.0)
    # where the bowl and its spring may be, the well is one dark: so nothing of them is left behind
    t.stamp(w[1].start, w[0].start, closed | raised_ | slack | s_hi | s_lo, DARK, cover=True)
    fr = []
    for k in range(7):
        g = ground.copy()
        al = np.zeros(X.shape, bool)

        def lay(m, c_):
            g[m] = c_
            al[m] = True
        lay(side, DIM)
        if 2 <= k <= 5:
            lay(side & (step == (k - 2) % 3), GLOW)
            lay(side & (step == (k - 3) % 3), GLOW * 0.42)
        for m in (slack, closed, raised_, s_hi, s_lo):
            lay(m, DARK)
        if k == 0:
            lay(slack, rc("brass", 0.52))
        elif k == 6:
            lay(up_[0], LO), lay(up_[1], HI), lay(s_hi, HI), lay(s_lo, LO), lay(mid, LO)
        else:
            lay(dn[0], LO), lay(dn[1], HI), lay(mid, LO)
        lay(teeth & (odd == (k in (3, 5))), rc("brass", 0.10))
        lay(teeth & (odd != (k in (3, 5))), rc("brass", 0.55))
        lay(glass, DEAD if k == 0 else COLD if 2 <= k <= 5 else WARM)
        lay(glass & hand[{2: 1, 3: 2, 4: 3}.get(k, 0)], np.array((0.26, 0.30, 0.42)) if k == 0 else BLUED)
        fr.append((np.repeat(np.repeat(g, 2, 0), 2, 1), E.scale_mask(al, 2, 2) * 1.0))
    t.welllamps = [WARM, COLD, GLOW, GLOW * 0.42, BLUED]
    t.zone = "low"
    t.poses("well", sl, fr, 16, 420)
    t.zone = None


# ==================================================================== what she hunts ==
MOUSE = """
.......DDDD...........
.KKK.DDLLLDD..........
.K.K.DLPPPPLD.........
.KKKDLPPPPPPLD........
..K.DLPPPPPPLD........
.DDDDLPPPPPPLDDD......
.DLLLLPPPPPPLLLLDD....
DLLLLLLPPPPLLLLLLLD...
DLLLLLLLLLLLL..LLLLD..
DLLLLLLLLLLLL.LLLLLLPP
DLLLLLLLLLLLL..LLLLLPP
DLLLLLLLLLLLLLLLLLLD..
DDLLLLLLLLLLLLLLDDD...
.DDLLLLLLLLDDDDD......
..DDLLPPLLDD..........
...DDDPPPD............
"""                                                                       # L fur, D fur in shade, P pink, K its key; the eye is what he stands on
TWITCH = ((8, 21), (7, 22), (11, 21), (12, 22), (12, 20), (13, 21))        # whiskers (row, column)


HOLES = (166, 188, 210)                                                 # row 0 of each mouse's window; its hole is the 16 rows from the next
AT, EDGE = 153, 159                                                     # his column 0, and the first column in front of the wood


def pillar(t):
    """Where they live: a turned oak pillar off a clock case, a brass ring between one hole and the next, a brass cap and
    foot; and the slate it stands on, screwed down, out over the edge of the pendulum's pit. In whole pixels of the
    table's own colours, by index, because a mouse is laid on it. Returns the index of the shelf before the holes."""
    x0, x1, y0, y1 = 143, 184, 150, 246
    g, dim = np.full((H, W), -1, np.int16), np.zeros((H, W), np.float32)
    I, O, B = (lambda k, n=n: E.RAMP0[n] + k for n in ("iron", "oak", "brass"))                                            # noqa: E741
    shelf = I(2)

    def rows(xa, xb, y, cs):
        for k, c in enumerate(cs):
            g[y + k, xa:xb + 1] = c

    def cols(x, ya, yb, cs):
        for k, c in enumerate(cs):
            g[ya:yb + 1, x + k] = c
    g[160:233, EDGE:177] = shelf
    for y in (160, 186, 208):                                             # a joint between one mouse and the next
        rows(EDGE, 176, y - 1, (I(0), I(3)))
    rows(EDGE, 176, 233, (I(0),))
    cols(177, 158, 214, (B(2), B(1), 0))                                  # the rolled brass edge of the pit
    g[215:234, 177] = I(0)                                                # below that it is floor again: a joint
    g[158, 166:178] = B(2)
    cols(150, 162, 231, [O(k) for k in (1, 3, 4, 4, 3, 3, 2, 1, 0)] + [I(0)])
    for y in (184, 206):                                                  # the rings
        for k, c in enumerate((5, 6, 4, 2)):
            cols(150, y + k, y + k, [B(q) for q in (c - 1, c, min(7, c + 1), c, c - 1, c - 1, max(0, c - 2), max(0, c - 3), 0)] + [I(0)])
    cap = ((149, 160, 6), (149, 160, 4), (150, 159, 2), (149, 160, 5), (150, 159, 3), (151, 158, 1))
    for y, turned in ((157, cap), (228, cap[2::-1] + cap[3:])):
        for j, (a, b, c) in enumerate(turned):
            for x in range(a, b + 1):
                g[y + j, x] = B(max(0, min(7, c - (x > a + 5) - (x > a + 8) + (x == a + 2))))
    for x, y in ((163, 162), (173, 162), (163, 230), (173, 230)):         # the slab's screws
        g[y, x], g[y, x + 1], g[y + 1, x], g[y + 1, x + 1] = I(6), I(4), I(4), I(0)
    dim[234:237, 151:164] = 0.5
    for y in HOLES:                                                       # clean dark arches, on their sides, open to the shelf
        inset = (3, 1, 1) + (0,) * 10 + (1, 1, 3)
        g[y, AT + 2:EDGE], g[y + 17, AT + 2:EDGE] = B(2), B(5)
        for j, q in enumerate(inset):
            g[y + 1 + j, AT - 1 + max(0, q - 1):AT + q] = B(2 if j < 2 else 5 if j > 13 else 3)
        for j, q in enumerate(inset):
            g[y + 1 + j, AT + q:EDGE] = 0
        g[y + 1:y + 17, EDGE] = shelf
    big = lambda m: np.repeat(np.repeat(m, 2, 0), 2, 1)                   # noqa: E731
    sl, w = E.mwin(x0, y0, x1, y1), (slice(y0, y1), slice(x0, x1))
    t.paint(sl, big(dim[w]), (0, 0, 0.02))
    t.paint(sl, big(g[w] >= 0).astype(np.float32), big(np.array(E.TABLE, np.float32)[np.maximum(g[w], 0)] / 255.0), cover=True)
    t.lab[w][g[w] >= 0] = 0
    t.shelf = g
    return shelf


def mice(t, L):
    """Three mice in the pillar. Each is five colours being written, so where he is not there his pixels must be what he
    stands on: he is cut where the wood ends. Behind that he is in the hole, ONE colour, black when he has gone; in front of
    it he stands on the shelf, and fur, shade, pink and whiskers are the shelf when he has gone. His eye is the shelf too.
    The poses: away, look, sniff, leap; and stir, when only what is in the hole can be seen."""
    for k in range(3):                                                    # (the entries first, in their place among the runs)
        t.zone = None if k else "top"                                     # the first is wholly above line 200
        t.run("mouse%d" % k, 5, [[(0, 0, 0)] * 5] * 5, 600, "state")
    shelf = pillar(t)
    fur, shade, hot, white = [tuple(255 * v for v in c) for c in ((0.72, 0.74, 0.80), (0.42, 0.44, 0.52), (1.0, 0.62, 0.62), (0.95, 0.97, 1.0))]
    s, back, dim = E.TABLE[shelf], tuple(0.91 * v for v in fur), tuple(0.34 * v for v in fur)
    poses = [[E.TABLE[0], s, s, s, s], [back, fur, shade, hot, s], [back, fur, shade, hot, white], [fur, white, fur, hot, white], [dim, s, s, s, s]]
    at = [(AT + i, j + 1, ch) for j, row in enumerate(MOUSE.split()) for i, ch in enumerate(row) if ch != "."] + [(AT + i, j + 1, "W") for j, i in TWITCH]
    for k, y0 in enumerate(HOLES):
        r = t.runs["mouse%d" % k]
        r["frames"] = [list(p) for p in poses]
        for n in range(5):
            (t.zpal[r["zone"]] if r["zone"] else t.pal)[r["start"] + n] = np.array(poses[0][n], np.float32)
        for x, j, ch in at:
            if x < EDGE:
                if ch == "D":
                    continue                                              # his outline, in there, is the dark
                n = 0
            else:
                n = " LDPW".index("D" if ch == "K" else ch)
            assert t.shelf[y0 + j, x] == (shelf if n else 0), "mouse %d stands on another colour at %d, %d" % (k, x, y0 + j)
            t.lab[y0 + j, x] = r["start"] + n


# ================================================================== the mouse run ==
LITTLE = """
......###....
.....#...#...
..####...##..
.######.####.
.#########.##
.############
#..##...##...
#............
.#####.......
"""


def mouserun(t):
    """Under the machine: a gnawed hole in its oak skirting; a brass speaking tube from it, up the wall behind the
    top flipper's guide; and the hinged copper lid the ball comes out of. The walls are painted after, over the tube."""
    # ---- the skirting: a board, its moulding, its end grain
    sl = E.mwin(4, 212, 60, 262)
    X, Y = E.XM[sl], E.YM[sl]
    d = np.maximum(E.sd_box(X, Y, 9, 224 * ASP, 47.5, 248.5 * ASP) - 0.8, 9.8 - X)
    t.paint(sl, 0.6 * np.clip(1 - slide(d, 4, 6) / 6, 0, 1), (0, 0, 0.01))
    t.paint(sl, E.aa(d - 0.9), (0.01, 0.008, 0.01), cover=True)
    t.paint(sl, E.aa(d), oak(t, X, Y, X, Y, 0.66 - 0.004 * (Y - 224 * ASP), sl), cover=True)
    k = Y - 223.6 * ASP
    prof = np.interp(k, [0, 1.2, 2.4, 3.4, 4.2, 5.4, 6.2], [0.95, 1.0, 0.70, 0.30, 0.75, 0.60, 0.12])
    t.paint(sl, E.aa(d) * (k < 6.2), rc("oak", prof), cover=True)
    # the hole: an arch that has been at the mercy of teeth
    ax, ay = 26.5, 240 * ASP
    th = np.arctan2(Y - ay, X - ax)
    bite = 0.9 * np.sin(th * 9 + 0.7) + 0.7 * np.sin(th * 17 + 2.0) + 0.5 * np.sin(Y * 1.3 + X)
    h = np.maximum(np.minimum(np.hypot(X - ax, Y - ay) - 12.4 - bite, np.maximum(np.abs(X - ax) - 12.4 - 0.7 * bite, ay - Y)), Y - 249.6 * ASP)
    t.paint(sl, E.aa(h - 2.6) * (d < 0), rc("brass", 0.60), cover=True)                    # bare wood where it is worn
    t.paint(sl, E.aa(h - 2.6) * (d < 0) * (np.mod(th * 21, 1.0) < 0.28), rc("oak", 0.72), cover=True)       # tooth marks
    inner = np.clip((-h - 0.2) / 3.0, 0, 1)
    t.paint(sl, E.aa(h - 0.3), (0.02, 0.012, 0.012), cover=True)
    t.paint(sl, E.aa(h), rc("oak", 0.42 * (1 - inner)) * (1 - 0.9 * inner)[..., None], cover=True)          # the thickness of the board, then nothing
    # what he has dropped, and the way he goes
    for x, y, c, r in ((16, 253, "amber", 1.5), (19.5, 255, "brass", 1.0), (41, 252.4, "amber", 1.7), (38, 255.6, "brass", 1.0), (44.5, 254.6, "brass", 0.9), (28.5, 252, "amber", 1.0)):
        s2 = E.bwin([(x, y)], 4)
        q = np.hypot(E.XM[s2] - x, E.YM[s2] - y * ASP) - r
        t.paint(s2, E.aa(q - 0.7), (0.01, 0.01, 0.01))
        t.paint(s2, E.aa(q), rc(c, 0.86))
    for x0, x1, y0, y1 in ((21, 24, 251, 262), (24.5, 27, 250.5, 259), (31, 31.5, 251, 263), (34, 33.5, 250.8, 258), (28, 29, 256, 266)):
        s2 = E.bwin([(x0, y0), (x1, y1)], 3)
        t.paint(s2, E.aa(E.sd_seg(E.XM[s2], E.YM[s2], T((x0, y0)), T((x1, y1))) - 0.35) * 0.7, rc("iron", 0.62))
    # ---- the tube: out of the skirting's top, up beside the wall, over to the lid
    P = [T(p) for p in ((14.4, 227), (14.4, 186), (15.2, 180), (18.0, 176), (20, 174))]
    s3 = E.mwin(4, 150, 40, 232)
    X, Y = E.XM[s3], E.YM[s3]
    dt, st, side = E.pline_stn(X, Y, P)
    r = 3.9
    t.paint(s3, 0.6 * np.clip(1 - slide(dt - r, 5, 7) / 5, 0, 1), (0, 0, 0.01))
    t.paint(s3, E.aa(dt - r - 0.9), (0.01, 0.008, 0.01), cover=True)
    z = side * dt / r                                                      # across it: -1 at its left, as you go up
    v = 0.56 - 0.40 * z - 0.18 * z * z + 0.55 * np.exp(-((z + 0.42) / 0.17) ** 2) + 0.14 * np.exp(-((z - 0.86) / 0.12) ** 2)
    t.paint(s3, E.aa(dt - r), rc("brass", np.clip(v, 0.05, 1)), cover=True)
    for y, wide in ((225.6, 6.0), (209.5, 5.2), (191, 5.2)):               # flanges, two bolts each
        b = E.sd_box(X, Y, 14.4 - wide, y * ASP - 1.7, 14.4 + wide, y * ASP + 1.7) - 0.5
        k = (X - 14.4) / wide
        t.paint(s3, E.aa(b - 0.8), (0.01, 0.008, 0.01), cover=True)
        t.paint(s3, E.aa(b), rc("copper", np.clip(0.66 - 0.34 * k + 0.35 * np.exp(-((k + 0.42) / 0.16) ** 2) - 0.10 * (Y - y * ASP), 0.05, 1)), cover=True)
    # a sight glass, to see him go by
    g = E.sd_box(X, Y, 14.4 - 0.6, 214.4 * ASP, 14.4 + 0.6, 220.6 * ASP) - 1.7
    t.paint(s3, E.aa(g - 1.3), rc("brass", 0.98), cover=True)
    t.paint(s3, E.aa(g - 0.3), (0.01, 0.01, 0.02), cover=True)
    t.paint(s3, E.aa(g), rc("blue", np.clip(0.62 - 0.05 * (Y - 214 * ASP), 0.1, 1)), cover=True)
    t.paint(s3, E.aa(np.maximum(np.abs(X - 13.6) - 0.45, np.abs(Y - 215.6 * ASP) - 1.8)), rc("wall", 1.0), cover=True)
    # ---- the mouth: a turned ring, a dark throat with light on its far lip, and the lid thrown back on its hinge
    c = T((20, 172))
    s4 = E.mwin(6, 150, 38, 186)
    X, Y = E.XM[s4] - c[0], E.YM[s4] - c[1]
    q, th = np.hypot(X, Y), np.arctan2(Y, X)
    lit = -(np.cos(th) * 0.55 + np.sin(th) * 0.83)
    on = X > -10.2
    t.paint(s4, 0.7 * np.clip(1 - (np.hypot(X - 3, Y - 4.5) - 11.4) / 5, 0, 1) * on, (0, 0, 0.01))
    t.paint(s4, E.aa(q - 12.2) * on, (0.01, 0.008, 0.01), cover=True)
    prof = np.where(q > 10.2, 0.60 + 0.40 * lit, 0.46 - 0.40 * lit)
    t.paint(s4, E.aa(q - 11.4) * on, rc("brass", np.clip(prof, 0.08, 1)), cover=True)
    t.paint(s4, E.aa(q - 8.6), rc("copper", np.clip(0.40 - 0.5 * lit - 0.12 * (8.6 - q), 0, 1)), cover=True)
    t.paint(s4, E.aa(np.hypot(X + 1.0, Y + 1.4) - 7.0), (0.008, 0.005, 0.008), cover=True)
    lid = E.sd_ell(X, Y, (0.6, -16.2), 10.2, 5.6)                           # seen from below and in front: an ellipse with an edge to it
    edge = E.sd_ell(X, Y, (0.6, -14.6), 10.2, 5.6)
    t.paint(s4, E.aa(np.minimum(lid, edge) - 0.9) * on, (0.01, 0.008, 0.01), cover=True)
    t.paint(s4, E.aa(edge) * on, rc("copper", np.clip(0.30 - 0.03 * X, 0, 1)), cover=True)
    t.paint(s4, E.aa(lid) * on, rc("copper", np.clip(0.66 - 0.030 * X - 0.045 * (Y + 16.2), 0.1, 1)), cover=True)
    ring = np.abs(E.sd_ell(X, Y, (0.6, -16.2), 7.0, 3.5)) - 0.5
    t.paint(s4, E.aa(ring), rc("copper", np.clip(0.40 + 0.06 * (Y + 16.2), 0, 1)), cover=True)
    t.paint(s4, E.aa(E.sd_ell(X, Y, (-3.6, -18.0), 2.6, 1.0)), rc("copper", 1.0), cover=True)
    for x in (-5.0, 5.0):                                                  # the hinge
        b = E.sd_box(X, Y, x - 2.0, -11.6, x + 2.0, -8.8) - 0.5
        t.paint(s4, E.aa(b - 0.8), (0.01, 0.008, 0.01), cover=True)
        t.paint(s4, E.aa(b), rc("brass", np.clip(0.80 - 0.20 * (Y + 11), 0.1, 1)), cover=True)
    t.paint(s4, E.aa(np.maximum(np.abs(X) - 3.0, np.abs(Y + 10.2) - 0.7)), rc("wall", 0.80), cover=True)
    # ---- the sign, on two chains from the rail
    x0, y0 = 48, 244
    s5 = E.mwin(40, 230, 72, 262)
    X, Y = E.XM[s5], E.YM[s5]
    b = E.sd_box(X, Y, x0, y0 * ASP, x0 + 17, (y0 + 13) * ASP)
    t.paint(s5, 0.6 * np.clip(1 - slide(b, 5, 7) / 5, 0, 1), (0, 0, 0.01))
    for x in (51.5, 61.5):
        for n in range(6):
            t.stamp(int(x) + (n % 2), y0 - 1 - 2 * n, np.ones((2, 1), bool), rc("brass", 0.88 if n % 2 else 0.60), cover=True)
        t.stamp(int(x), y0 - 1, np.ones((1, 2), bool), rc("brass", 0.95), cover=True)
    enamel(t, x0, y0, LITTLE, rc("wall", 0.82), rc("copper", 0.80))
    t.stamp(x0, y0, np.ones((1, 17), bool), rc("copper", 1.0), cover=True)
    t.stamp(x0, y0 + 12, np.ones((1, 17), bool), rc("copper", 0.5), cover=True)
    t.rich.append((44, 228, 68, 260)), t.rich.append((9, 210, 20, 224))


WAY_IN = (251.4, 258.7, 266.2, 303.4, 310.9)                             # the arrows' lines: each lies between two of the rail's sleepers


def run_arrows(t):
    """The way in, on the floor and half under the rail, as the ball goes: the point and one arm between the wires, the other
    arm out in the alley. The rail lies over them. The last ones follow it round, to the hole."""
    i = t.runs["climb"]["start"]
    for k, y0 in enumerate(WAY_IN):
        x0 = 21.5 + 0.0125 * max(0.0, 268.0 - y0) ** 2
        w = E.bwin([(x0, y0)], 13, "w")
        x, y = E.XW[w] - x0, E.YW[w] - y0 * ASP
        m = (np.abs(y - np.abs(x) * 0.66) < 1.75) & (np.abs(x) < 10.4) & ~t.railpix[w] & (t.cover_w()[w] < 0.5) & (t.lab[w] == 0)
        t.lab[w][m] = i + k % 3


def enamel(t, x0, y0, art, ground, edge):
    """A small enamel sign, in whole pixels: 17 by 13, a coloured edge, a black picture."""
    g = np.array([[c == "#" for c in r] for r in art.split()])
    h, w = g.shape[0] + 4, 17
    t.stamp(x0 - 1, y0 - 1, np.ones((h + 2, w + 2), bool), (0.01, 0.01, 0.02), cover=True)
    t.stamp(x0, y0, np.ones((h, w), bool), edge, cover=True)
    t.stamp(x0 + 1, y0 + 1, np.ones((h - 2, w - 2), bool), ground, cover=True)
    t.stamp(x0 + (w - g.shape[1]) // 2, y0 + 2, g, (0.02, 0.02, 0.05), cover=True)
    return x0 + (w - g.shape[1]) // 2, y0 + 2, g


def tail(t):
    """Somebody lives behind the lantern."""
    sl = E.mwin(264, 616, 296, 640)
    X, Y = E.XM[sl], E.YM[sl]
    base = 635 * ASP
    h = np.maximum(np.minimum(np.hypot(X - 284, Y - (base - 4)) - 5.0, np.maximum(np.abs(X - 284) - 5.0, np.abs(Y - base + 2) - 2)), Y - base)
    t.paint(sl, E.aa(h - 1.8), rc("oak", 0.95), cover=True)
    t.paint(sl, E.aa(h - 0.4), (0.0, 0.0, 0.0), cover=True)
    p = spline([(284, base - 3), (279, base - 1.6), (275, base - 3.4), (271.5, base - 6.5), (268.5, base - 4.0)], 8)
    t.paint(sl, E.aa(E.sd_pline(X, Y, p) - 0.85), rc("copper", 0.95), cover=True)


def lift(t):
    """The launching side, behind the long guide: an iron apron, and a chain that takes the ball up."""
    sl = E.mwin(196, 436, 320, 640)
    X, Y = E.XM[sl], E.YM[sl]
    P = [(312, 440), (308, 478), (294, 516), (262, 556), (207, 590.6), (200, 600), (206, 640), (330, 640), (330, 440)]
    d = E.sd_poly(X, Y, lines(P))
    t.paint(sl, 0.7 * np.clip(1 - slide(d, 0, 0) / 5, 0, 1) * 0.6, (0, 0, 0.01))
    v = 0.30 + 0.5 * C.perlage(X, Y, 8) + 0.10 * (t.n1[sl] - 0.5)
    t.paint(sl, E.aa(d), rc("iron", np.clip(v, 0, 1)), cover=True)
    g = E.sd_box(X, Y, 296.5, 486 * ASP, 313.0, 618 * ASP) - 1
    g = np.maximum(g, d + 2)
    t.paint(sl, E.aa(g - 1.6), rc("iron", 0.86), cover=True)
    t.paint(sl, E.aa(g), (0.012, 0.012, 0.02), cover=True)
    t.zone = "low"
    t.zone = None
    # a lead screw turns in the slot. Near the guide wall it is art, in the wall's shade: the wall goes OVER it
    shaft = np.maximum(np.abs(X - 304.6) - 2.6, np.maximum(484 * ASP - Y, Y - 607 * ASP))
    ph = np.mod((Y + 1.5 * (X - 304.6)) / 6.0, 1)
    t.paint(sl, E.aa(shaft - 0.8) * (g < 0), (0.005, 0.005, 0.01), cover=True)
    t.paint(sl, E.aa(shaft) * (g < 0), rc("brass", np.clip(0.36 - 0.10 * (X - 304.6) - 0.22 * (ph < 0.4), 0.04, 1)) * 0.7, cover=True)
    s2 = E.mwin(240, 584, 296, 640)                                     # the maker's lantern stands on the apron
    X2, Y2 = E.XM[s2], E.YM[s2]
    lx, ly = 262.0, 612 * ASP
    gl = np.exp(-(np.hypot(X2 - lx, Y2 - ly) / 17) ** 2)
    t.paint(s2, gl * 0.55 * E.aa(d[(slice(s2[0].start - sl[0].start, s2[0].stop - sl[0].start), slice(s2[1].start - sl[1].start, s2[1].stop - sl[1].start))]), rc("amber", 0.25))
    for f, rp, v in ((E.sd_box(X2, Y2, lx - 8, ly + 11, lx + 8, ly + 15) - 1, "brass", 0.6), (E.sd_poly(X2, Y2, [(lx - 8.5, ly - 10), (lx - 3, ly - 16), (lx + 3, ly - 16), (lx + 8.5, ly - 10)]) - 0.6, "brass", 0.7),
                     (np.abs(np.hypot(X2 - lx, (Y2 - ly + 17) * 0.8) - 5.0) - 0.8, "wall", 0.7)):
        solid(t, s2, f, rp, v, 1.2, sh=0.4)
    q = E.sd_box(X2, Y2, lx - 7, ly - 9.6, lx + 7, ly + 10)
    t.paint(s2, E.aa(q - 0.8), (0.01, 0, 0), cover=True)
    fl = np.hypot((X2 - lx) / (1 + 0.0 * Y2), (Y2 - ly - 2) * 0.62)
    t.paint(s2, E.aa(q), rc("amber", np.clip(1.05 - fl / 11, 0, 1)), cover=True)
    fl = np.hypot((X2 - lx) * (1.0 + 0.10 * np.clip(ly + 3 - Y2, 0, 9)), (Y2 - ly - 3) * 0.55)
    t.paint(s2, E.aa(fl - 3.4), rc("wall", 1.0), cover=True)
    for gx in (-7, 0, 7):
        t.paint(s2, E.aa(np.maximum(np.abs(X2 - lx - gx) - 0.7, q - 0.5)), rc("brass", 0.55 if gx else 0.35), cover=True)
    for p, n, m, rp, a0 in (((226, 612), 10, 1.75, "copper", 0.2), ((242, 601), 12, 1.75, "brass", 0.5)):     # spare wheels
        g = Gear(p, n, m, rp, off=a0, hub=2.4, top=0.62)
        t.shadow(p, g.tip, 0.7)
        rgb, al = g.draw(E.XM[g.win()], E.YM[g.win()], 0)
        t.paint(g.win(), al, rgb, cover=True)
    for a, b, r, rp in (((285, 562), (277, 590), 1.5, "brass"), ((285, 562), (291, 592), 1.5, "brass"), ((277, 590), (275.6, 597), 0.8, "wall"), ((291, 592), (292, 599), 0.8, "wall")):
        bar(t, a, b, r, rp, 0.8)                                           # and a pair of dividers
    s3 = E.bwin([(285, 562)], 8)
    solid(t, s3, np.hypot(E.XM[s3] - 285, E.YM[s3] - 562 * ASP) - 4.0, "brass", 0.75, 1.4, sh=0.4)
    rivet(t, 285, 562, 1.4, "wall")
    for px_, py_, w_ in ((226, 628, "OS8088"),):
        m = E.text_mask(w_, E.F3)
        s3 = E.mwin(px_ - 5, py_ - 4, px_ + m.shape[1] + 5, py_ + 9)
        b = E.sd_box(E.XM[s3], E.YM[s3], px_ - 3, (py_ - 2) * ASP, px_ + m.shape[1] + 3, (py_ + 7) * ASP)
        solid(t, s3, b, "brass", 0.55, 1.0, sh=0.4)
        t.stamp(px_, py_, m, (0.03, 0.02, 0.02), cover=True)
    t.may.append(("low", E.reduce2(_full(sl, E.aa(d - 1.0)))[..., 0] > 0.5, PLAIN))


def screw_turns(t):
    """The lead screw's thread, after the walls: four exact colours, clear of the guide wall and of its shade."""
    t.zone = "low"
    cols = [tuple(255 * c) for c in (rc("brass", 0.95), rc("brass", 0.66), rc("brass", 0.26), rc("brass", 0.48))]
    t.run("chain", 4, K.rotate(cols), 95)
    t.zone = None
    thread(t, (slice(484, 607), slice(299, 311)))


def thread(t, w):
    i = t.runs["chain"]["start"]
    X, Y = E.XW[w], E.YW[w]
    guide = E.sd_pline(X, Y, lines([(312, 440), (308, 478), (294, 516), (262, 556)]))
    ph = np.floor((Y + 1.5 * (X - 304.6)) / 1.8).astype(int) % 4
    m = (np.abs(X - 304.6) < 2.5) & (guide > 7.5)
    t.lab[w][m] = (i + ph)[m]


PULL = (0, 2, 4, 6, 8, 10, 12)                                          # how many lines down the cup is, a pose: at rest, and the sixths of a pull
JUMP = -3                                                               # and the last pose: let go, it flies past its rest
PLUNGE = (292, 600, 316, 640)                                           # where all of it happens


def plunger(t, dy=0):
    """The cup the ball waits in, on a spring; dy: so many lines down. The coil closes, and is drawn anew: when it
    is near shut a turn is two lines, one lit and one dark. The lead screw comes down with the cup."""
    s2 = E.mwin(290, 604 + min(dy, 0), 320, 640)
    X, Y = E.XM[s2], E.YM[s2]
    if not dy:
        s3 = E.mwin(290, 600, 320, 640)
        t.under = [q[s3].copy() for q in (t.rgb, t.cover)]
    elif dy > 0:
        shaft = np.maximum(np.abs(X - 304.6) - 2.6, np.maximum(604 * ASP - Y, Y - (607 + dy) * ASP))
        t.paint(s2, E.aa(shaft - 0.8), (0.005, 0.005, 0.01), cover=True)
    if dy < 8:
        t.coil((304.6, 613 + dy), (304.6, 634), 5.6, 6, "wall")
    else:
        y, x = np.mgrid[613 + dy:634, 298:312]
        n = 633 - y
        t.stamp(298, 613 + dy, np.ones(n.shape, bool), (0.01, 0.01, 0.02), cover=True)
        for a, b, v in ((299, 303, 0.86), (303, 307, 0.72), (307, 311, 0.50)):
            t.stamp(298, 613 + dy, (n % 2 == 0) & (x >= a) & (x < b), rc("wall", v), cover=True)
    d = E.sd_box(X, Y, 296.4, (607.5 + dy) * ASP, 312.8, (611 + dy) * ASP) - 0.6
    solid(t, s2, d, "brass", 0.8, 1.2)
    d = E.sd_box(X, Y, 294, 634 * ASP, 316, 640 * ASP)
    solid(t, s2, d, "iron", 0.7, 1.4)


def plunger_poses(t, idx):
    """[(x, line, the box's own pixels, opaque)]: PULL's and then JUMP's, in the plate's colours. The first IS the plate."""
    s2, out = E.mwin(290, 600, 320, 640), []
    x0, y0, x1, y1 = PLUNGE
    w = (slice(y0, y1), slice(x0, x1))
    keep = [q[s2].copy() for q in (t.rgb, t.cover)], t.lab[w].copy(), t.wall[s2].copy()
    for dy in PULL + (JUMP,):
        t.rgb[s2], t.cover[s2] = t.under
        t.lab[w] = keep[1]
        under = t.under
        plunger(t, dy)
        t.under = under
        t.lab[607 + min(dy, 0):y1, x0:x1] = 0
        thread(t, (slice(y0, 607 + dy), slice(299, 311)))
        out.append(t.index(w=w))
    (t.rgb[s2], t.cover[s2]), t.lab[w], t.wall[s2] = keep
    a = np.array(out)
    assert (a[0] == idx[w]).all(), "the plunger at rest is not the plate, at %s" % [(int(x) + x0, int(y) + y0) for y, x in np.argwhere(a[0] != idx[w])]
    ys, xs = np.nonzero((a != a[0]).any(0))
    x2, x3, y2, y3 = xs.min() // 4 * 4, -(-(xs.max() + 1) // 4) * 4, ys.min(), ys.max() + 1
    return [(int(x0 + x2), int(y0 + y2), q[y2:y3, x2:x3]) for q in a]


def shaft_mouth(t):
    """The drain: a well with a brass kerb, and no bottom."""
    sl = E.mwin(90, 596, 232, 640)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_ell(X, Y, (160, 648 * ASP), 58, 40)
    t.paint(sl, 0.8 * np.clip(1 - d / 16, 0, 1), (0, 0, 0.01))
    lip(t, sl, d, "brass", 2.6, 0.42)
    dep = np.clip(-d / 26, 0, 1)
    th = np.arctan2(Y - 648 * ASP, X - 160)
    lit = np.clip(0.55 + 0.45 * np.cos(th - 0.9), 0, 1)                     # its far side catches the lamps
    brick = (np.mod(-d, 6.5) < 1.0) | (np.abs(np.mod(th * 34 / TAU + 0.5 * np.mod(np.floor(-d / 6.5), 2), 1) - 0.5) < 0.05)
    c = rc("iron", np.clip((0.52 - 0.34 * brick) * lit * (1 - dep) ** 1.3 + 0.02, 0, 1))
    t.paint(sl, E.aa(d), c, cover=True)
    for dx in (-5.5, 5.5):                                                  # a ladder goes down it
        t.paint(sl, E.aa(np.abs(X - 160 - dx * (1 - 0.35 * dep)) - 0.8) * (d < -1) * (1 - dep), rc("brass", 0.42))
    t.paint(sl, (np.abs(X - 160) < 5.5 * (1 - 0.35 * dep)) * (np.mod(-d, 5.0) < 1.2) * (d < -1) * (1 - dep), rc("brass", 0.42))
    t.may.append(("low", E.reduce2(_full(sl, E.aa(d - 3.2)))[..., 0] > 0.5, CN + ["under", "deep"]))


def bezels(t, L):
    # display 1: an instrument panel let into the tower
    sl = E.mwin(0, 0, 150, 68)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines([(-4, -4), (142, -4), (142, 44), (134, 60.5), (8, 69), (-4, 70)]))
    t.paint(sl, 0.6 * np.clip(1 - slide(d, 4, 4) / 6, 0, 1), (0, 0, 0.02))
    t.paint(sl, E.aa(d - 0.9), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(d), oak(t, X, Y, X, Y, 0.62 - 0.2 * (np.mod(Y, 16) < 0.9), sl), cover=True)
    e = np.abs(d + 2.2) - 1.0
    t.paint(sl, E.aa(e), C.shade(e, 1.0, "brass", 0.62), cover=True)
    t.may.append(("top", E.reduce2(_full(sl, E.aa(d - 0.9)))[..., 0] > 0.5, PLAIN))
    bz = E.sd_box(X, Y, 5.0, 5.0 * ASP, 139.0, 58.4 * ASP)
    t.paint(sl, E.aa(bz - 0.9), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(bz), C.shade(bz, 1.8, "brass", 0.62), cover=True)
    q = E.sd_box(X, Y, 7.4, 7.5 * ASP, 136.6, 56.5 * ASP)
    t.paint(sl, E.aa(q), (0.01, 0.005, 0.01), cover=True)
    for x, y in ((3.6, 4), (3.6, 60)):
        t.screw((x, y), 2.0, "blue", 0.6, cover=True)
    # display 2: iron over the wheels
    sl = E.mwin(84, 420, 252, 504)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_poly(X, Y, lines([(97, 437), (103, 428), (120, 426), (216, 426), (233, 428), (239, 437), (239, 492), (233, 497), (103, 497), (97, 492)]))
    t.paint(sl, 0.5 * np.clip(1 - slide(d, 3, 4) / 5, 0, 1), (0, 0, 0.01))
    t.paint(sl, E.aa(d - 0.9), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(d), C.shade(d, 1.0, "iron", np.clip(0.52 + 0.8 * C.perlage(X, Y, 6), 0, 1)), cover=True)
    q = E.sd_box(X, Y, 101.6, 438.2 * ASP, 234.4, 489.8 * ASP)
    t.paint(sl, E.aa(q - 0.8), (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(q), C.shade(q, 1.4, "brass", 0.62), cover=True)
    q = E.sd_box(X, Y, 103.4, 439.5 * ASP, 232.6, 488.5 * ASP)
    t.paint(sl, E.aa(q), (0.01, 0.005, 0.01), cover=True)
    for x, y in ((100, 494), (236, 494), (100, 436), (236, 436)):
        t.screw((x, y), 1.9, "blue", 0.6, cover=True)
    t.may.append(("low", E.reduce2(_full(sl, E.aa(d - 0.9)))[..., 0] > 0.5, PLAIN))
    word(t, 168, 429, "ESCAPEMENT", "brass", 0.95, gap=3)


def word(t, x, y, s, ramp, v, gap=1, font=None):
    m = E.text_mask(s, font or E.F5, gap)
    x -= m.shape[1] // 2
    t.stamp(x + 1, y + 1, m, (0, 0, 0.02), cover=True)
    t.stamp(x, y, m, rc(ramp, v), cover=True)


def papers(t):
    """What the maker has left about, flat on the floor: her drawing, and sums in chalk."""
    o, u = (228, 357), (0.985, -0.17)                                       # a corner of the sheet, and which way it lies
    x, y = E.XW - o[0], E.YW - o[1] * ASP
    a, b = x * u[0] + y * u[1], -x * u[1] + y * u[0]
    SW, SH = 54, 50
    sheet = (a > 0) & (a < SW) & (b > 0) & (b < SH) & (a + b < SW + SH - 9)
    curl = (a + b >= SW + SH - 9) & (a > SW - 9) & (b > SH - 9) & (a + b < SW + SH - 4)
    sh = np.zeros((H, W), bool)
    sh[2:, 2:] = (sheet | curl)[:-2, :-2]
    c = lambda n, v: tuple(rc(n, v))                                         # noqa: E731
    t.stamp(0, 0, sh, (0, 0, 0.01), 0.6)
    t.stamp(0, 0, sheet, c("blue", 0.0))
    t.stamp(0, 0, sheet & (((np.mod(a, 9) < 0.9) & (np.mod(b, 3) < 1.1)) | ((np.mod(b, 9) < 0.9) & (np.mod(a, 3) < 1.1))), c("blue", 0.333))
    t.stamp(0, 0, curl, c("blue", 0.95))
    ln = c("blue", 0.98)
    cx, cy = 25.0, 17.0
    q = [np.hypot(a - cx + e, b - cy) for e in (6.6, -6.6)]
    draw = np.zeros((H, W), bool)
    for r in (6.0, 2.6):
        draw |= (np.abs(q[0] - r) < 0.55) | (np.abs(q[1] - r) < 0.55)
    draw |= (np.abs(np.hypot((a - cx) / 1.0, (b - cy - 1) * 1.15) - 15.0) < 0.6) & (b < cy + 8)
    draw |= (np.abs(np.hypot((a - cx) * 1.25, (b - cy - 17) * 0.8) - 13.4) < 0.7) & (b > cy + 8)
    for sg in (-1, 1):
        draw |= (np.abs(np.abs(a - cx) - 10 - (cy - 9 - b) * 0.7) < 0.7) & (b < cy - 8) & (b > 2) & (np.sign(a - cx) == sg)
    draw |= (np.abs(np.abs(a - cx) * 2.0 - (cy + 8 - b)) < 0.9) & (b > cy + 1) & (b < cy + 8)
    draw |= (np.abs(np.hypot(a - cx, b - cy - 17) - 4.6) < 0.55)
    draw |= (np.abs(a - 45.5) < 0.5) & (b > 6) & (b < 42) | (np.abs(a - 45.5) < 2) & ((np.abs(b - 6) < 0.5) | (np.abs(b - 42) < 0.5))
    draw |= (np.abs(a - cx) < 0.45) & (np.mod(b, 5) < 3)
    t.stamp(0, 0, draw & sheet, ln)
    for p in ((3.5, 3.5), (SW - 4, 3.5), (3.5, SH - 4)):
        rivet(t, o[0] + p[0] * u[0] - p[1] * u[1], (o[1] * ASP + p[0] * u[1] + p[1] * u[0]) / ASP, 1.5, "brass", cover=False)
    # chalk, on the plates left of the clock
    ch = tuple(rc("iron", 0.93))
    for x, y, w_ in ((104, 74, "44:12"), (104, 82, "3.66")):
        t.stamp(x, y, E.text_mask(w_, E.F3), ch, 0.95)
    t.stamp(104, 89, np.ones((1, 15), bool), ch, 0.7)


def displays(t):
    d1 = []
    for k in range(4):
        d = K.dots()
        K.dot_text(d, 32, 1, "ESCAPEMENT", 15, E.F3, True)
        d[8, 4:60] = 5
        K.dot_text(d, 32, 11, "SHE WANTS", 9, E.F3, True)
        K.dot_text(d, 32, 17, ("THE CLOCK", "THE BOX", "THE RAIL", "THE RAIL")[k], 15, E.F3, True)
        d1.append(d)
    d2 = []
    for k in range(4):
        d = K.dots()
        K.dot_text(d, 32, 2, "1,250,000", 15, E.F5, True)
        d[10, 2:62] = 5
        K.dot_text(d, 2, 12, "BALL 1", 11)
        K.dot_text(d, 39, 12, "BACK %d" % (1 + k % 3), 11)
        for x in range(12):
            d[19:22, 3 + 5 * x:6 + 5 * x] = 14 if x < 5 + k else 3
        d2.append(d)
    t.display(8, 8, d1, 900)
    t.display(104, 440, d2, 700)


def walls(t, L):
    X, Y = E.XM, E.YM
    for w in L["walls"]:
        if w["id"] in ("key", "latch") or (w["id"] or "").startswith("mouse") or w["a"][0] == 152:
            continue
        if tuple(w["a"]) in BOX and tuple(w["b"]) in BOX:
            continue                                                     # the cabinet's own edge: see musicbox()
        a, b, r = w["a"], w["b"], w["r"]
        if a[1] < 90 and a[0] > 136 and b[1] < 95 and w["r"] == 2:
            ramp = "brass"
        elif r == 1.5 or w["id"] == "box" or (a[1] > 240 and a[1] < 320 and a[0] < 130) or (80 < a[1] < 130 and a[0] < 40):
            ramp = "brass"
        else:
            ramp = "wall"
        if w["id"] == "lever":
            continue
        if w["id"] == "owl":
            ramp = "brass"
        if (a, b) in (([286, 250], [284, 276]),):
            continue                                                     # her head hangs over these two: see owl()
        for a, b in ([((8, 636), (8, 135)), ((8, 84), (8, 72))] if a[1] == 636 else [(a, b)]):             # (the chalet stands before it)
            sl = E.bwin([a, b], r + 6)
            d = E.sd_seg(X[sl], Y[sl], T(a), T(b)) - r
            t.metal(sl, d, ramp, r * 0.95, 0.773 if ramp == "wall" else 0.838, lo=0.12)


def posts(t):
    for p, r in (((8, 72), 3.2), ((34, 92), 2.6), ((34, 126), 2.6), ((288, 322), 2.8), ((160, 398), 3.2), ((222, 398), 3.2), ((173, 354), 2.8), ((209, 354), 2.8),
                 ((33, 494), 3.2), ((24, 449), 2.6), ((312, 354), 2.6)):
        s = E.bwin([p], r + 5)
        t.metal(s, E.sd_circle(E.XM[s], E.YM[s], T(p), r), "wall" if p[0] not in (33, 34) else "brass", r * 0.9, 0.95)


# ============================================================================== moods ==
def lum(c):
    return c @ np.array((0.30, 0.59, 0.11), np.float32)


def split(c, lo, mid, hi, keep=0.0):
    """A colour by its light: lo..mid..hi, keeping a share of its own hue."""
    v = lum(c)[..., None]
    g = np.where(v < 0.5, np.array(lo) + (np.array(mid) - np.array(lo)) * v * 2, np.array(mid) + (np.array(hi) - np.array(mid)) * (v - 0.5) * 2)
    return g * (1 - keep) + c * keep


def warm(c):
    """0..1: how much of a brass-and-flame colour it is."""
    return np.clip((c[..., 0] - c[..., 2]) / (c.max(-1) + 0.04) * 1.6 - 0.1, 0, 1)[..., None]


def m_king(c):
    w = warm(c)
    hot = np.clip(c * np.array((1.12, 0.72, 0.45)) + np.array((0.02, 0, 0)), 0, 1)
    cold = split(c, (0.01, 0.0, 0.02), (0.36, 0.12, 0.13), (1.0, 0.80, 0.60), 0.15)
    return hot * w + cold * (1 - w)


def m_green(c):
    w = warm(c)
    a = split(c, (0.0, 0.02, 0.06), (0.22, 0.52, 0.50), (0.90, 1.0, 0.94), 0.30)
    b = np.clip(c * np.array((0.60, 0.98, 1.05)) + np.array((0.0, 0.02, 0.05)), 0, 1)
    return a * w + b * (1 - w)


def m_back(c):
    w = warm(c) ** 1.4
    v = lum(c)[..., None]
    grey = split(c, (0.05, 0.03, 0.09), (0.47, 0.44, 0.54), (0.97, 0.95, 1.0), 0.0)
    return grey * (1 - 0.75 * w) + np.clip(c * 0.92 + 0.02, 0, 1) * 0.75 * w + 0 * v


def m_mid(c):
    v = lum(c)[..., None]
    dark = split(c, (0.0, 0.0, 0.02), (0.10, 0.17, 0.36), (0.80, 0.90, 1.0), 0.0)
    e = np.clip((v - 0.30) / 0.45, 0, 1) ** 1.2                          # what was bright is an edge of light
    gold = np.clip(c * 1.12, 0, 1)
    return dark * (1 - e) * 0.85 + (gold * 0.62 + dark * 0.45) * e


def m_edge(c):
    """Midnight, for the wheels in the dark: what little light a tooth had is moonlight on its edge."""
    e = np.clip((lum(c)[..., None] - 0.085) / 0.13, 0, 1) ** 1.3
    return np.array((0.005, 0.01, 0.035)) * (1 - e) + np.array((0.25, 0.36, 0.57)) * e


SKY = {
    "king": [(18, 4, 14), (44, 6, 20), (84, 12, 24), (132, 24, 24), (178, 44, 22), (216, 74, 22), (242, 116, 32), (255, 168, 62), (255, 224, 130)],
    "green": [(6, 22, 44), (10, 38, 62), (18, 60, 82), (30, 86, 100), (52, 116, 118), (88, 150, 140), (136, 186, 166), (188, 220, 192), (240, 252, 226)],
    "back": [(52, 40, 92), (78, 62, 120), (108, 90, 146), (138, 120, 168), (166, 150, 188), (190, 178, 206), (212, 204, 222), (232, 228, 240), (252, 250, 255)],
    "midnight": [(10, 22, 78), (18, 40, 116), (32, 66, 156), (56, 100, 194), (92, 138, 220), (134, 176, 238), (178, 208, 250), (216, 234, 255), (255, 255, 255)],
}
CITY = {"king": [(20, 4, 10), (50, 12, 16), (90, 28, 24)], "green": [(8, 20, 30), (16, 42, 54), (36, 74, 82)],
        "back": [(40, 30, 66), (76, 64, 104), (120, 106, 144)], "midnight": [(6, 10, 34), (16, 28, 74), (40, 62, 124)]}
OPAL = {"king": [(150, 60, 36), (206, 104, 48), (246, 164, 78), (255, 216, 140)], "green": [(84, 130, 122), (132, 180, 160), (190, 224, 196), (236, 250, 226)],
        "back": [(140, 128, 160), (180, 170, 196), (216, 208, 226), (246, 242, 252)], "midnight": [(232, 150, 44), (255, 192, 74), (255, 224, 130), (255, 248, 206)]}
SKYRUNS = ("hand",)
KEEPRUNS = ("wish", "songs", "back", "keys", "cups", "climb", "levers", "jobs", "dest")


def graded(t, sid, fn, speed=1.0):
    def art(cols):
        return [tuple(255 * v) for v in np.clip(fn(np.array(cols, np.float32) / 255.0), 0, 1)]
    a = art(E.TABLE[:TK.ART]) + list(SKY[sid]) + list(CITY[sid]) + list(OPAL[sid])
    runs = {}
    src = np.array(E.TABLE[TK.ART:TK.ART + 12], np.float32)              # sky and city: what the hour hand hides
    dst = np.array(a[TK.ART:TK.ART + 12], np.float32)
    for n, r in t.runs.items():
        if n in KEEPRUNS:
            continue
        f = np.array(r["frames"], np.float32)
        if n in SKYRUNS:                                                # glass follows the sky, not the room
            d = ((f[:, :, None] - src[None, None]) ** 2).sum(-1)
            w = 1 / (d + 30.0) ** 2
            g = (w[..., None] * dst).sum(2) / w.sum(2)[..., None]
            dark = (np.abs(f - np.array(HANDC)).sum(-1) < 6)
            g[dark] = HANDC if sid != "midnight" else (2, 4, 18)
            f = g
        else:
            f = np.clip((m_edge if sid == "midnight" and n in ("floor", "train", "works") else fn)(f / 255.0), 0, 1) * 255
        if n == "well":                                                   # its glass and its glow are lamps; its metal is lit as the room is
            q = np.array(r["frames"], np.float32)
            for c in t.welllamps:
                f = np.where((np.abs(q - 255 * np.asarray(c)).max(-1) < 2)[..., None], q, f)
        if n == "latch":
            q = np.array(r["frames"], np.float32)
            f = np.where((q[..., 1] > q[..., 0] + 90)[..., None], q, f)
        ms = r["ms"]
        if r["kind"] == "cycle" and speed != 1.0 and n != "pendulum":
            ms = max(30, int(r["ms"] / speed))
        runs[n] = ([[tuple(c) for c in q] for q in f], ms)
    return dict(runs=runs, art=a, art_low=art(t.low_art))


# A ball from the play model (tengine.js, scripted flips): x, line, seconds.
PATH = """
304,600,0 305.6,532.7,0.1 307.2,465.3,0.2 308,398,0.3 308,330.6,0.4 308,263.2,0.5 305.8,195.9,0.6 304,128.6,0.7 295.5,61.9,0.8 232,24,0.9 222.3,30.9,1
213.1,36.4,1.1 203.4,42.3,1.2 191.5,43.7,1.3 179.7,47.7,1.4 168,54.1,1.5 156.4,63.1,1.6 144.9,74.5,1.7 133.4,88.4,1.8 122,104.7,1.9 110.7,123.5,2
99.5,144.7,2.1 88.3,168.3,2.2 77.2,194.2,2.3 101.6,187.5,2.4 65.9,211,2.5 140.5,270,5 163.5,271.4,5.1 186.2,275.3,5.2 208.8,281.7,5.3 231.3,290.6,5.4
253.6,302,5.5 275.7,315.8,5.6 270.5,333.8,5.7 262.7,354.3,5.8 252,369.6,5.9 202.9,308.2,6 167.7,249.6,6.1 102,222.4,6.2 28.7,239.7,6.3 20,303.3,6.4
20,369.4,6.5 29.8,433.8,6.6 71.4,488.2,6.7 80.8,495.3,6.8 78.3,475.9,6.9 75.8,459.2,7 73.4,445.1,7.1 70.9,433.7,7.2 68.5,424.9,7.3 66,418.7,7.4
63.6,415.1,7.5 61.3,414,7.6 58.9,415.5,7.7 56.5,419.5,7.8 54.2,426.1,7.9 51.9,435.1,8 49.6,446.6,8.1 47.3,460.6,8.2 45,477,8.3 44.8,495,8.4
58.5,510,8.5 62.2,522.1,8.6 48.1,527.4,8.7 52,535.1,8.8 58.3,545.3,8.9 65.5,556.6,9 79.7,560.8,9.1 93.8,567.4,9.2 107.8,576.5,9.3 123.4,585.9,9.4
144.9,548,9.5 162.6,496.5,9.6 180.1,447.9,9.7 197.6,402.2,9.8 190.7,361.5,9.9 190.2,337.5,10 188.5,315.6,10.1 186.4,295.7,10.2 181.4,278.3,10.3
176.3,262.9,10.4 181.1,249.7,10.5 185.9,238.1,10.6 197.2,232.8,10.7 207.5,228.1,10.8 217.5,225.3,10.9 227.6,224.1,11 237.2,223,11.1 246.5,221.9,11.2
255.4,220.8,11.3 263.6,219.2,11.4 270.1,216,11.5 275.6,213.2,11.6 280,211,11.7 283.4,209.3,11.8 285.8,208.1,11.9 287.3,207.4,12 287.7,207.1,12.1
287.2,207.4,12.2 285.7,208.1,12.3 283.3,209.3,12.4 279.9,211,12.5 275.6,213.2,12.6 270.4,215.8,12.7 264.2,218.9,12.8 256.6,220.6,12.9 248.4,221.6,13
239.9,222.6,13.1 231.3,223.7,13.2 222.4,224.8,13.3 213.2,225.9,13.4 204.6,229.4,13.5 195.2,233.7,13.6 185.6,238.8,13.7 181.3,249.2,13.8
176.4,261.1,13.9 180.3,274.8,14 185.3,290,14.1 187.6,307.3,14.2 189.6,326.4,14.3 190.4,347.1,14.4 190.9,369.4,14.5 191.4,393.5,14.6 191.9,420,14.7
192.4,448.9,14.8 192.9,480.1,14.9 193.4,513.6,15 193.9,549.5,15.1 194.4,587.7,15.2 164.4,548.3,15.3 138,483.2,15.4 111.7,421.2,15.5 86.4,365.5,15.6
79.2,395.5,15.7 72,427.9,15.8 64.8,462.7,15.9 57.7,499.7,16 50.6,539.1,16.1 69.5,545.2,16.2 85.3,549.8,16.3 89.5,564.1,16.4 100.7,571.5,16.5
115.9,575.7,16.6 131,582.4,16.7 149.6,556.3,16.8 170,513.7,16.9 190.3,473.9,17 210.4,437,17.1 230.4,402.8,17.2 246.9,366.8,17.3 236.3,297.9,17.4
225.8,232.1,17.5 215.4,169.2,17.6 194.5,161.1,17.7 169.5,186.8,17.8 183.1,216.8,17.9 196.8,249.1,18
"""
FLIPS = [(2.35, 'left'), (5.89, 'right'), (9.4, 'left'), (9.94, 'right'), (11.94, 'left'), (12.8, 'left'), (13.49, 'left'), (15.21, 'right'), (16.71, 'left'), (17.28, 'right')]


def programme(t):
    t.scene("work", "The workshop", "Lamplight on brass, and the evening in the clock's glass.")
    t.scene("king", "Mountain King", "Embers and shadow. Everything runs faster.", **graded(t, "king", m_king, 1.4))
    t.scene("green", "Greensleeves", "A cold moon, green copper, and all of it slower.", **graded(t, "green", m_green, 0.75))
    t.scene("back", "Turning back", "The colour has gone out of everything but the brass.", **graded(t, "back", m_back))
    t.scene("midnight", "Midnight", "The tower is dark, the clock blazes, and the wheels are edged in light.", **graded(t, "midnight", m_mid))
    dim, on = t.ringcols
    fr = []
    for f in range(18):
        fr.append([K.lerp(dim[k], on[k], max(0.0, 1 - max(0, (f - 2 * k)) / 7.0) if f >= 2 * k else 0.0) for k in range(5)])
    t.event("strike", "The clock strikes", {"rings": (fr + [dim], 55)}, "A ring of light runs out round the clock.")
    q = t.runs["cuckoo"]["frames"]
    t.event("cuckoo", "Cuckoo", {"cuckoo": ([q[k] for k in (0, 1, 2, 3, 3, 3, 2, 1, 0)], 170)}, "Three wishes granted: the bird comes out.")
    r = t.runs["wish"]
    t.event("wishes", "Three wishes", {"wish": ([[r["on"][k] if (f % 3) == k or f > 8 and f % 2 else r["off"][k] for k in range(3)] for f in range(14)], 110)}, "The three lamps chase.")


# =============================================================================== build ==
def claw(X, Y, a, b):
    """Her foot: a jointed toe of brass, and a steel talon."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy
    f = ((X - a[0]) * vx + (Y - a[1]) * vy) / L2
    g = np.clip(f, 0, 1)
    ox, oy = X - a[0] - g * vx, Y - a[1] - g * vy
    lob = 0.7 * np.cos(np.clip(g, 0, 0.66) / 0.66 * TAU * 2)
    r = 6.0 - 2.4 * g + np.where(g < 0.66, lob * 0.8, 0)
    r = np.where(g > 0.66, 4.6 * np.clip(1.12 - (g - 0.66) / 0.34 * 0.42, 0, 2) * 0.96, r)
    d = np.hypot(ox, oy) - r
    lit = -(ox * 0.55 + oy * 0.83) / 5
    rgb = np.where((g > 0.66)[..., None], rc("wall", np.clip(0.66 + 0.5 * lit, 0.1, 1)), rc("brass", np.clip(0.58 + 0.5 * lit, 0.08, 1)))
    for j in (0.24, 0.45, 0.66):
        rgb = np.where((np.abs(g - j) < 0.014)[..., None], 0.03, rgb)
    h = np.hypot(X - a[0], Y - a[1])
    rgb = np.where((h < 3.2)[..., None], rc("ruby", 0.8), rgb)
    return d, np.where((h < 1.2)[..., None], rc("ruby", 0.2), rgb)


def pallet(X, Y, a, b):
    """The top flipper is a pallet out of an escapement: an arm of blued steel with a brass spine and a ruby at its beak."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
    ox, oy = X - a[0] - f * vx, Y - a[1] - f * vy
    d = np.hypot(ox, oy) - (6.6 - 3.0 * f)
    lit = -(ox * 0.55 + oy * 0.83) / 5
    rgb = rc("blue", np.clip(0.70 + 0.55 * lit, 0.15, 1))
    rgb = np.where((d > -1.3)[..., None], rc("wall", np.clip(0.72 + 0.6 * lit, 0.2, 1)), rgb)
    rgb = np.where(((np.hypot(ox, oy) < 1.1) & (f < 0.74))[..., None], rc("brass", 0.86), rgb)
    rgb = np.where((f > 0.80)[..., None], rc("ruby", np.clip(0.72 + 0.5 * lit, 0.2, 1)), rgb)
    rgb = np.where((np.abs(f - 0.80) < 0.022)[..., None], rc("brass", 0.95), rgb)
    h = np.hypot(X - a[0], Y - a[1])
    rgb = np.where((h < 4.4)[..., None], rc("brass", np.clip(0.72 - 0.08 * (X - a[0] + Y - a[1]), 0, 1)), rgb)
    return d, np.where((h < 1.6)[..., None], rc("brass", 0.05), rgb)


def flipper(X, Y, a, b):
    """Polished steel with a ruby rubber."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
    ox, oy = X - a[0] - f * vx, Y - a[1] - f * vy
    d = np.hypot(ox, oy) - (6.6 - 3.0 * f)
    lit = -(ox * 0.55 + oy * 0.83) / 5
    rgb = rc("wall", np.clip(0.80 + 0.5 * lit, 0.3, 1))
    rgb = np.where((d > -1.7)[..., None], rc("ruby", np.clip(0.62 + 0.6 * lit, 0.2, 1)), rgb)
    h = np.hypot(X - a[0], Y - a[1])
    rgb = np.where((h < 3.6)[..., None], rc("brass", np.clip(0.75 - 0.1 * (X - a[0] + Y - a[1]), 0, 1)), rgb)
    return d, np.where((h < 1.4)[..., None], rc("brass", 0.1), rgb)


def clear_under(t):
    """No wheel or shaft turns on top of what covers it."""
    for n in ("train", "works"):
        t.lab[(t.cover_w() > 0.5) & ~held(t) & (t.lab >= t.runs[n]["start"]) & (t.lab < t.runs[n]["start"] + t.runs[n]["n"]) & ((np.arange(H)[:, None] < TK.TOP1) | (n == "train"))] = 0


def build():
    t = Escapement("escapement", COMMON, TOP, LOW)
    with drawn(t):
        return paint(t)


def paint(t):
    t.title = "ESCAPEMENT"
    L = TK.layout("escapement")
    paint_floor(t)
    papers(t)
    gearfloor(t)
    drive(t)
    stone(t)
    rod, bevel, bearing = shafts(t)
    rod((156, 412), (156, 240))
    rod((156, 281), (118, 275))
    rod((156, 314), (178, 309.4))                                          # (it goes in under the junction, at its wheel's kerb)
    ramp(t)
    arch(t)
    bezels(t, L)
    lift(t)
    shaft_mouth(t)
    wedge(t)
    dial(t)
    chalet(t)
    cups(t)
    hands(t)
    musicbox(t)
    for c, a in (((156, 254), 90), ((156, 300), 90), ((156, 352), 90), ((156, 402), 90)):
        bearing(c, a)
    for c, r, a in (((156, 286), 7, 90), ((149, 279.6), 6, 188), ((156, 319), 7, 90), ((163, 312.5), 6, -13)):
        bevel(c, r, a)
    raised(t, owl)
    proud(t, L)
    plunger(t)
    tail(t)
    pend_top(t)
    mouserun(t)
    walls(t, L)
    posts(t)
    t.flush_walls()
    clear_under(t)
    screw_turns(t)
    spinner(t)
    key_walls(t, L)
    mice(t, L)
    signals(t)
    clear_under(t)
    lever_lamps(t)
    wish_lamps(t)
    song_lamps(t)
    jobs(t)
    dest(t)
    back_lamps(t)
    vane(t)
    rail(t, L)
    t.lab[t.overhead] = 0
    gable(t)
    points(t)
    traps(t, L)
    spokes(t, (303 + OWLX, 321 - OWLUP), 6.8, 2.6, 6)
    spokes(t, CHWIN, 6.8, 2.4, 6)
    raised(t, gaze)
    barrel(t)
    cuckoo(t)
    lever_arms(t)
    latch(t)
    catch(t)
    ramp_arrow(t)
    lane_arrows(t)
    teeth(t)
    run_arrows(t)
    rings(t)
    pendulum(t)
    displays(t)
    t.compile()
    bad = whole(t) + standing(t)
    assert not bad, "wheels that end at nothing, or stand:\n  " + "\n  ".join(bad)
    # she is above the floor too, and so is the cock the pendulum hangs from
    x, y = E.XW - PIV[0], E.YW / ASP
    t.overhead |= (y > 143) & (y < 157) & (np.abs(x) < 17 - np.clip(y - 146, 0, 9) * 1.1)
    s = (slice(236 - OWLUP, 372 - OWLUP), slice(240 + OWLX, 320))
    m = t.owlmask[::2, ::2][:, :80 - OWLX]
    t.overhead[s] |= m
    sl, m = t.levermask                                                     # and the levers stand over the gap behind their case
    t.overhead[sl[0].start // 2:sl[0].stop // 2, sl[1].start // 2:sl[1].stop // 2] |= m[::2, ::2]
    sl, m = t.roofmask
    t.overhead[sl[0].start // 2:sl[0].stop // 2, sl[1].start // 2:sl[1].stop // 2] |= m[::2, ::2]
    f = {q["name"]: q for q in L["flippers"]}
    t.flippers = [dict(key=n, piv=tuple(f[n]["piv"]), len=f[n]["len"], rest=f[n]["rest"], up=f[n]["rest"] + f[n]["swing"], r0=6.6, r1=3.4,
                       draw=dict(claw=claw, top=pallet).get(n, flipper)) for n in ("left", "right", "claw", "top")]
    programme(t)
    for n, y in (("The clock", 0), ("The pendulum", 100), ("The top flipper", 60), ("The mice", 130), ("The points", 220), ("The signals", 300), ("The gear floor", 440)):
        t.view(n, y)
    t.ball([[float(v) for v in p.split(",")] for p in PATH.split()])
    t.flips = FLIPS
    return t, L


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    t, L = build()
    idx = t.save(out)
    if len(sys.argv) > 1:
        np.save(os.path.join(out, "idx.npy"), idx)
        t.framings(idx, os.path.join(out, "fr.png"), sec=0.3)
        t.picture(t.with_flippers(idx), 0.3, sx=2).save(os.path.join(out, "whole.png"))
        K.overlay(t, idx, L, os.path.join(out, "over.png"), sx=3)
