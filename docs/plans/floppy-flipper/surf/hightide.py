#!/usr/bin/env python3
"""HIGH TIDE: concept art for a surf table (a PLANNING file, no asset pipeline). See ../../FLOPPY-FLIPPER-SURF.md, 4.

THE TIDE. Every pixel of the beach that is not a thing is numbered by its HEIGHT (a band of shore() a dozen lines
deep) and by its own texture (three tones). tide() says what colour a height is at a moment: dry, wet, under a
sheet of water, foam. One number, the front of the water, does all of it: the wave that runs up, the sand it leaves
dark, the moat that fills (it is only low ground), the whole beach going under. Nothing is redrawn.

    OPENBLAS_NUM_THREADS=1 python3 hightide.py [outdir]
"""
import math
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import surfkit as S  # noqa: E402

K, E, C, T, TAU = S.K, S.E, S.C, S.T, S.TAU
INK = (0.06, 0.04, 0.12)
SUN = np.array((0.80, 0.60))                                   # the way a shadow falls, true units

COMMON = [("black", [(0, 0, 0)]),
          ("ink", [(20, 14, 38)]),
          ("wall", [(48, 56, 84), (104, 118, 146), (164, 178, 198), (216, 226, 232), (255, 255, 255)]),
          ("wood", [(66, 38, 30), (118, 74, 46), (170, 118, 72), (214, 170, 116), (244, 218, 172)]),
          ("sand", [(104, 66, 52), (156, 108, 72), (202, 154, 98), (234, 194, 132), (255, 230, 176)]),
          ("skin", [(134, 62, 56), (204, 120, 96), (242, 176, 142), (255, 212, 180), (255, 238, 218)]),
          ("burn", [(196, 58, 56), (236, 98, 80), (250, 140, 112)]),
          ("red", [(116, 12, 40), (206, 32, 44), (255, 92, 70)]),
          ("blue", [(14, 24, 84), (20, 62, 158), (34, 122, 224), (112, 194, 255)]),
          ("teal", [(0, 74, 92), (0, 138, 142), (64, 202, 184)]),
          ("yellow", [(196, 108, 16), (255, 184, 32), (255, 234, 120)]),
          ("shade", [(96, 78, 118), (136, 106, 130), (176, 138, 138)]),
          ("rock", [(46, 38, 60), (88, 76, 98), (138, 122, 134), (194, 178, 176)]),
          ("green", [(30, 90, 56), (112, 166, 62)]),
          ("lip", [(255, 238, 196)])]
TOP = [("pink", [(176, 48, 104), (244, 112, 150), (255, 190, 200)]),
       ("plank", [(84, 72, 82), (138, 120, 120), (188, 168, 156), (228, 212, 194)]),
       ("orange", [(188, 66, 12), (255, 128, 28), (255, 184, 96)]),
       ("deep", [(4, 48, 98), (8, 84, 136)])]
LOW = [("straw", [(142, 96, 34), (206, 156, 62), (246, 208, 108), (255, 240, 170)]),
       ("lime", [(24, 118, 92), (60, 176, 122), (146, 220, 158)]),
       ("cloth", [(150, 150, 184), (206, 206, 222), (240, 240, 240)]),
       ("case", [(120, 40, 24), (186, 76, 36), (232, 126, 60)])]
NB, NB2, NV = 20, 15, 3                                        # heights in the common lines, in the low zone; textures
P = lambda x, y: (float(x), float(y) * E.ASPECT)               # noqa: E731  (px, line) -> true


# ------------------------------------------------------------------------------------ drawing ----
def rot(X, Y, c, deg):
    a = math.radians(deg)
    x, y = X - c[0], Y - c[1]
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def limb(X, Y, a, b, ra, rb):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / max(1e-6, vx * vx + vy * vy), 0, 1)
    return np.hypot(X - a[0] - t * vx, Y - a[1] - t * vy) - (ra + (rb - ra) * t)


def rbox(x, y, hw, hh, r=1.0):
    return E.sd_box(x, y, -hw + r, -hh + r, hw - r, hh - r) - r


def union(*d):
    o = d[0]
    for q in d[1:]:
        o = np.minimum(o, q)
    return o


def blend(a, b, k=4.0):
    """A smooth union: flesh, not pipes."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def curve(pts, n=8):
    """A smooth line through true points (Catmull-Rom)."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = (np.array(q, float) for q in p[i - 1:i + 3])
        for k in range(n):
            f = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)))
    return out + [tuple(map(float, pts[-1]))]


def rgb255(c):
    return np.array(c, np.float32) / 255.0


class Fig:
    """A drawing in a master window, each part held to the colours of its own material."""
    def __init__(self, t, win):
        self.t, self.win = t, win
        self.X, self.Y = E.XM[win], E.YM[win]
        self.rgb = np.zeros(self.X.shape + (3,), np.float32)
        self.a = np.zeros(self.X.shape, np.float32)
        self.m = np.zeros(self.X.shape, np.uint8)

    def lay(self, a, c, mat=None):
        """Paint a coverage a; mat: the ramps the colour may come from (None: what is there keeps its own)."""
        a = np.clip(a, 0, 1)
        self.rgb += (np.asarray(c, np.float32) - self.rgb) * a[..., None]
        if mat:
            self.m[a > 0.45] = self.t.mat_id(mat)
            self.a = np.maximum(self.a, a)

    def part(self, d, c, mat, out=1.25, k=0.30, bev=5.0, line=INK, clip=None):
        """A solid thing from its distance field: a dark outline, lit from the upper left."""
        gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
        n = np.hypot(gx, gy) + 1e-6
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n * np.clip(1 + d / bev, 0, 1)
        g = 1 if clip is None else clip
        if out:
            self.lay(E.aa(d - out) * g, line, mat)
        col = np.asarray(c, np.float32)
        col = np.clip(col * (1 + k * lit[..., None]) + 0.10 * k * np.clip(lit, 0, 1)[..., None], 0, 1)
        self.lay(E.aa(d) * g, col, mat)

    def ink(self, d, c=INK, a=1.0, mat=None):
        self.lay(E.aa(d) * a * (self.a > 0.3), c, mat)

    def cast(self, fn, h, a=1.0, step=1.5):
        """The hard shadow of fn(X, Y) -> distance, a thing h true units high, on the sand: exclusive colours."""
        d = None
        for s in np.arange(0, h + 0.1, step):
            q = fn(self.X - SUN[0] * s, self.Y - SUN[1] * s)
            d = q if d is None else np.minimum(d, q)
        n = 0.30 + 0.5 * S.noise(self.X, self.Y, 5, 71)
        self.lay(E.aa(d) * a, E.rc("shade", n), ("shade",))

    def plate(self):
        """Onto the table for good."""
        t, w = self.t, self.win
        t.rgb[w] += (self.rgb - t.rgb[w]) * self.a[..., None]
        on = self.a > 0.45
        t.mat[w][on] = self.m[on]

    def sprite(self, name):
        t, w = self.t, self.win
        h, wd = self.X.shape[0] // 2, self.X.shape[1] // 2
        al = self.a.reshape(h, 2, wd, 2).mean((1, 3))
        w3 = self.a[..., None] + 1e-6
        small = ((self.rgb * w3).reshape(h, 2, wd, 2, 3).sum((1, 3)) / w3.reshape(h, 2, wd, 2, 1).sum((1, 3))).astype(np.float32)
        m = self.m.reshape(h, 2, wd, 2).max((1, 3))
        px = t.match(small, m, 0.45)
        px = np.where(al > 0.5, np.where(px == 0, 1, px), 0).astype(np.uint8)
        t.sprites[name] = dict(x=w[1].start // 2, y=w[0].start // 2, px=px)


class Tide(S.Surf):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.mat = np.zeros((E.MH, E.MW), np.uint8)
        self.mats = {}

    def mat_id(self, ramps):
        ramps = (ramps,) if isinstance(ramps, str) else tuple(ramps)
        return self.mats.setdefault(ramps, len(self.mats) + 1)

    def ids(self, ramps):
        """[(palette index, rgb)] of some ramps, wherever they live."""
        out = [(1, E.TABLE[1])]
        for r in ramps:
            n = len(E.R[r])
            i0 = E.RAMP0[r]
            out += [(i0 + k, tuple(255 * E.R[r][k])) for k in range(n)]
        return out

    def match(self, small, m, gain):
        """World-resolution rgb and material -> palette indices."""
        out = np.zeros(m.shape, np.uint8)
        keep = E.PAL_LAB
        for ramps, i in self.mats.items():
            q = m == i
            if not q.any():
                continue
            js, xs = np.where(q)
            y0, y1, x0, x1 = js.min() // 4 * 4, js.max() + 1, xs.min() // 4 * 4, xs.max() + 1
            t = self.ids(ramps)
            E.PAL_LAB = E.oklab(np.array([c for _, c in t], np.float32) / 255.0)
            v = np.array([k for k, _ in t], np.uint8)[E.quantise(small[y0:y1, x0:x1], gain)]
            s = (slice(y0, y1), slice(x0, x1))
            out[s][q[s]] = v[q[s]]
        E.PAL_LAB = keep
        return out

    def index(self, gain=0.45):
        m = self.mat[::2, ::2]
        out = self.match(E.reduce2(self.rgb), m, gain)
        out[(out == 0)] = 1
        for k in range(3):                                      # his sunburn is alive (run "sore"): it can throb
            s = (out == E.RAMP0["burn"] + k) & (m == self.mat_id(("skin", "burn")))
            s[:T.LOW0] = False
            out[s] = self.runs["sore"]["start"] + k
        out[self.lab > 0] = self.lab[self.lab > 0]
        for name, y0, y1 in (("top", 0, T.TOP1), ("low", T.LOW0, self.h)):
            for r, cols in (TOP if name == "top" else LOW):
                j = E.RAMP0[r]
                bad = np.isin(self.mat, [i for q, i in self.mats.items() if r in q]).any(1)[::2]
                assert not bad[:y0].any() and not bad[y1:].any(), "%s used out of the %s lines" % (r, name)
        z = self.lab >= T.BANK
        assert not z[T.TOP1:T.LOW0].any(), "zoned colours in the common lines"
        return out

    def flipper_frames(self, q, n=5):
        """As the kit's, but held to the fin's own ramps, so the blue does not break up."""
        c, out = E.T(q["piv"]), []
        for k in range(n):
            a = math.radians(q["rest"] + (q["up"] - q["rest"]) * k / (n - 1))
            tip = (c[0] + q["len"] * math.cos(a), c[1] + q["len"] * math.sin(a))
            F = Fig(self, E.bwin([q["piv"], (tip[0], tip[1] / E.ASPECT)], 20))
            q["fig"](F, c, tip)
            F.sprite("_f")
            s = self.sprites.pop("_f")
            out.append((s["x"], s["y"], s["px"]))
        return out


# --------------------------------------------------------------------------------- the ground ----
def shore(X, Y):
    """The beach's height, as the line (0..640) the sea would have to come to: it slants down to the right."""
    y = Y / E.ASPECT
    return (y - 13 * (X - 160) / 160 - 5 * np.sin(X / 33 + 0.6) - 2.6 * np.sin(X / 13 + 2) - 7 * (S.noise(X, Y, 46, 5) - 0.5)
            - 3 * (S.noise(X, Y, 15, 6) - 0.5))


EDGE = np.concatenate([np.linspace(172, 202, 3), np.linspace(202, 398, NB - 3)[1:], [420, 446]])   # the bands' limits
EDGE2 = np.linspace(398, 662, NB2 + 1)
SEA0 = 172.0
WAVE = 50.0                                                    # lines from crest to crest
MS, NF = 80, 80                                                # the loop is 6.4 s: four waves
TIDE = dict(half=(250, 90), low=(212, 46), high=(322, 68), evening=(232, 60), spring=(760, 0))      # the line, and how far a wave runs
SETS = (1.0, 0.24, 0.40, 0.18)                                 # one big one in four


def bump(t):
    """A wave's run up the beach and back; t in waves since it broke."""
    if t < 0 or t > 3.1:
        return 0.0
    return math.sin(math.pi / 2 * min(1, t / 1.0)) if t < 1.0 else 0.5 + 0.5 * math.cos(math.pi * (t - 1.0) / 2.1)


def front(scene, f, n=NF):
    """Where the water's edge is at frame f, and whether it is coming."""
    L, A = TIDE[scene]
    at = lambda u: L + A * max(a * bump((u - i) % 4) for i, a in enumerate(SETS))        # noqa: E731
    u = 4.0 * (f % n) / n
    return at(u), at((u + 0.04) % 4) > at(u)


NOON = dict(dry=[(230, 188, 126), (244, 208, 148), (251, 220, 162)], wet=[(150, 108, 84), (172, 130, 100), (198, 164, 136)],
            clear=(118, 220, 202), mid=(38, 188, 196), deep=(6, 112, 170), net=(214, 255, 238), foam=(255, 255, 255), back=(170, 226, 226))


def swell(p, v, near):
    """What a crest does to the water: (white, dark). p: 0 at the crest, growing seaward behind it. near 0..1: breaking."""
    lip = min(1.0, max(0.0, 1.5 - 1.5 * p / (0.12 + 0.10 * near)))
    lace = max(0.0, 1 - abs(p - 0.16) / (0.14 + 0.26 * near)) * (0.05 + 1.15 * v * v) * (0.35 + 0.65 * near)
    dark = max(0.0, 1 - abs(p - 0.90) / 0.13)
    return min(1, lip * (0.35 + 0.75 * max(v, near)) + 0.75 * lace), dark


def sea_fn(scene):
    L = TIDE[scene][0]

    def fn(p, v):
        p = (p + (L % WAVE) / WAVE) % 1.0
        c = K.grad([NOON["deep"], (14, 146, 186), NOON["mid"], (104, 222, 212)], 0.04 + 0.72 * v)
        w, d = swell(p, v, 0.70 if scene != "spring" else 0.2)
        c = K.lerp(c, (4, 84, 142), 0.62 * d)
        c = K.lerp(c, (120, 232, 220), 0.40 * max(0, 1 - abs(p - 0.34) / 0.2) * (0.3 + v))
        return mood(scene, K.lerp(c, NOON["foam"], w))
    return fn


def tide_colour(scene, c, v, f, edge, coming, since):
    """The colour of ground at height c (a line), texture v 0..1, frame f."""
    L, A = TIDE[scene]
    j = v * 2
    dry = K.grad(NOON["dry"], v)
    wet = K.grad(NOON["wet"], v)
    u = 4.0 * f / NF
    if c >= edge:                                              # bare
        g = max(0.0, 1 - abs((u - c / 210) % 1.0 - 0.5) / 0.22)  # a warm breath of air going over the dry sand
        dry = K.lerp(dry, (255, 250, 214), 0.20 * g * (0.4 + v))
        if since is None:
            return dry
        return K.lerp(wet, dry, min(0.5, 0.05 + 0.16 * since))
    dd, sd = edge - c, L - c                                   # how far behind the edge; how far below the still tide
    w = K.lerp(wet, NOON["clear"], min(1, 0.42 + dd / 30))
    if sd > -10:
        w = K.lerp(w, NOON["mid"], min(1, (sd + 10) / 34))
    if sd > 24:
        w = K.lerp(w, NOON["deep"], min(0.72 if scene != "spring" else 0.34, (sd - 24) / 110))
    w = K.lerp(w, NOON["net"], (0, 0.10, 0.52)[int(round(j))])
    w = K.lerp(w, (0, 96, 140), 0.16 if j < 0.5 else 0)
    white = 0.0
    if sd > 0:
        s, d = swell((u - (c - L) / WAVE) % 1.0, v, math.exp(-sd / 55) if scene != "spring" else 0.55)
        w = K.lerp(w, (4, 92, 146), 0.5 * d)
        white = s
    if coming:
        white = max(white, 1.0 if dd < 14 else math.exp(-(dd - 14) / 17) * (0.10 + 1.0 * v * v))
    elif sd < 6:
        white = max(white, 0.85 * math.exp(-max(0, dd - 5) / 4))
        s = max(0.0, math.cos(TAU * (c / 40 + u * 1.5))) ** 5   # threads of foam going back down
        white = max(white, s * (0.10 + 0.85 * v))
    return K.lerp(w, NOON["foam"] if j else (206, 234, 242), min(1, white))


def tide_frames(scene, edges, n=NF, reach=None):
    """The program of one strip of heights. reach(f) -> (edge, coming) replaces the tide's own (an event)."""
    at = reach or (lambda f: front(scene, f, n))
    mid = (edges[1:] + edges[:-1]) / 2
    fr = [at(f) for f in range(n)]
    last = [None] * len(mid)
    out = []
    for lap in range(2):                                       # twice round, so that the loop closes
        for f, (e, up) in enumerate(fr):
            row = []
            for k, c in enumerate(mid):
                w = edges[k + 1] - edges[k]
                if e > c:
                    last[k] = lap * n + f
                since = None if last[k] is None else (lap * n + f - last[k]) * 4.0 / NF
                for j in range(NV):
                    a = tide_colour(scene, c, j / (NV - 1), f, e, up, since)
                    if abs(e - c) < w / 2:                     # the edge stands in this band: a share of each
                        g = 0.5 + (e - c) / w
                        g = min(1.0, max(0.0, (g - 0.2) / (0.3 if up else 0.7)))
                        b0 = tide_colour(scene, e - 0.01, j / (NV - 1), f, e, up, since)
                        b1 = tide_colour(scene, e + 0.01, j / (NV - 1), f, e, up, since)
                        a = K.lerp(b1, b0, g)
                    row.append(mood(scene, a))
            if lap:
                out.append(row)
    return out if len({tuple(map(tuple, r)) for r in out}) > 1 else out[:1]


# --------------------------------------------------------------------------------- the light ----
def mood(scene, c):
    r, g, b = c
    if scene == "evening":
        l_ = 0.3 * r + 0.59 * g + 0.11 * b
        d = 1 - l_ / 255                                        # the lights go gold, the darks violet
        r, g, b = r * 1.0 + 6 + 30 * d, g * 0.83 - 4 * d, b * 0.60 + 14 + 44 * d
    elif scene == "high":
        r, g, b = r * 0.93, g * 0.97, b * 1.0 + 4
    elif scene == "spring":
        r, g, b = r * 0.92, g * 1.0, b * 1.04 + 4
    return tuple(min(255.0, max(0.0, q)) for q in (r, g, b))


DROWN = dict(high=dict(rock=0.45, shade=0.45, lip=0.3), spring=dict(rock=0.6, shade=0.92, green=0.4, lip=0.85), half=dict(rock=0.25), low={}, evening={})


def art_for(scene, ramps):
    out = []
    for name, cols in ramps:
        k = DROWN[scene].get(name, 0)
        for c in cols:
            l_ = (0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255
            c = K.lerp(c, K.grad([(0, 60, 104), (10, 120, 160), (90, 206, 206)], l_), k)
            out.append(E.dac(mood(scene, c)))
    return out


def scenes(t):
    n = len(t.pad_)
    for sid, label, note in (("half", "half tide", "noon, and coming in"), ("low", "low water", "the pools and the wreck are bare"),
                             ("high", "high water", "the moat is full"), ("evening", "evening", "going out, gold"),
                             ("spring", "spring tide", "all of it")):
        com = art_for(sid, COMMON)
        com += [(0, 0, 0)] * (T.ART - len(com)) + art_for(sid, TOP)
        sea = t.runs["sea"]
        fn = sea_fn(sid)
        fr = [[tuple(np.clip(fn((f / 20 - (k + 0.5) / 14) % 1, j / 3), 0, 255)) for k in range(14) for j in range(4)] for f in range(20)]
        runs = dict(sea=(fr, sea["ms"]), beach=(tide_frames(sid, EDGE), MS), beach2=(tide_frames(sid, EDGE2), MS),
                    creek=(creek_frames(sid), 100))
        for r in ("umb", "sore"):
            runs[r] = ([[mood(sid, c) for c in q] for q in t.runs[r]["frames"]], t.runs[r]["ms"])
        t.scene(sid, label, note, runs=runs, art=com, art_low=art_for(sid, LOW))


def creek_frames(scene):
    deep = dict(high=0.55, spring=1.0, half=0.15).get(scene, 0)
    way = -1 if scene in ("high", "spring") else 1
    out = []
    for f in range(12):
        row = []
        for k in range(6):
            p = (way * f / 12 - (k + 0.5) / 6) % 1.0
            for v in (0, 1):
                c = K.lerp((26, 150, 170), (110, 220, 206), 0.25 + 0.5 * v)
                c = K.lerp(c, (240, 255, 250), (0.15 + 0.75 * v) * max(0, 1 - p / 0.3))
                c = K.lerp(c, (10, 104, 140), 0.5 * max(0, 1 - abs(p - 0.75) / 0.2))
                c = K.lerp(c, K.lerp((26, 156, 194), (60, 188, 206), v), deep)
                row.append(mood(scene, c))
        out.append(row)
    return out


# ------------------------------------------------------------------------------- the water's edges ----
def waters(t):
    """The sea, the beach and the creek: whatever has no material."""
    free = lambda sl: t.mat[::2, ::2][sl] == 0                                            # noqa: E731
    CR = [(22, 646), (18, 590), (24, 540), (19, 480), (23, 430), (16, 380), (18, 344), (40, 322), (84, 318), (104, 296), (108, 268), (118, 250), (122, 234)]
    t.creek = curve([P(*q) for q in CR], 8)
    cs = E.wwin(0, 200, 150, 640)
    X, Y = E.XW[cs], E.YW[cs]
    d, s = E.pline_st(X, Y, t.creek)
    wob = 9.5 + 3.0 * (S.noise(X, Y, 24, 31) - 0.5) * 2 + 9 * E.smooth(300, 238, Y / 1.2)
    v = np.clip(1.5 * S.caustic(X, Y, 10, 9) + 0.25 * S.noise(X, Y * 0.4, 4, 3) - 0.1, 0, 1)
    ch = (d < wob) & free(cs) & (Y > 1.2 * 230 + 8 * S.noise(X, Y, 9, 77))
    y = Y / 1.2                                                # near the sea it breaks up into threads, over the sand
    sd = E.pline_stn(X, Y, t.creek)[2] * d
    k = np.abs(((sd / 7.5 + 1.5 * S.noise(s, sd * 0.3, 26, 12) + 0.5 * S.noise(s, sd, 9, 13)) % 1) - 0.5)
    ch &= k < np.interp(y, [236, 300, 318, 326], [0.10, 0.24, 0.40, 9])
    i = t.run("creek", 12, creek_frames("half"), 100)
    b = S.bayer(X.shape, cs) - 0.5
    ph = np.floor(((s / 34 + 0.10 * (d / wob) ** 2) * 6 + b * 0.9)).astype(int) % 6
    t.label(cs, ch, i + ph * 2 + np.clip(np.floor(v * 1.4 + b * 0.9 + 0.2), 0, 1).astype(int))
    creek = np.zeros(t.lab.shape, bool)
    creek[cs] = ch
    bank = np.zeros(t.lab.shape, np.float32)
    bank[cs] = np.clip(1 - np.abs(d - wob - 2) / 2.5, 0, 1)

    X, Y = E.XW, E.YW
    c = shore(X, Y)
    for cx, cl, r0, r1, low in t.basins:                       # low ground: moats
        q = np.hypot(np.abs(X - cx) ** 1.0, Y - cl * 1.2)
        k = E.smooth(r1 + 3, r1 - 3, q) * E.smooth(r0 - 3, r0 + 3, q)
        back = 26 * E.smooth(-30, 60, Y - cl * 1.2) + 9 * (S.noise(X, Y, 12, 78) - 0.5)       # the water comes round to the back last
        c = np.where(k > 0.3, np.minimum(c, low + back + 14 * (1 - k)), c)
    net = S.caustic(X, Y, 17, 2)
    grain = S.fnoise(X, Y, 30, 3) - 0.5
    rip = S.ripple(X, Y, 6.5, 4)
    far = E.smooth(SEA0, 330, c)
    v = np.clip(0.34 + 0.78 * net - 0.22 * (1 - far) + 1.1 * grain + far * (0.30 * (rip - 0.35)) - 0.9 * bank, 0, 1)
    b = S.bayer(X.shape) - 0.5
    lines = np.arange(t.h)[:, None] * np.ones((1, 320))
    lv = np.clip(np.floor(v * (NV - 1) + 0.5 + b * 0.8), 0, NV - 1).astype(int)

    def bands(edges, m, i):
        u = np.interp(c, edges, np.arange(len(edges)))
        q = np.clip(np.floor(u + b * 0.30), 0, len(edges) - 2).astype(int)
        t.label(E.wwin(0, 0, 320, 640), m, i + q * NV + lv)
    nat = (t.mat[::2, ::2] == 0) & (t.lab == 0)
    i = t.run("beach", NB * NV, tide_frames("half", EDGE), MS)
    bands(EDGE, nat & (c >= SEA0) & (lines < T.LOW0), i)
    t.zone = "low"
    i = t.run("beach2", NB2 * NV, tide_frames("half", EDGE2), MS)
    bands(EDGE2, nat & (lines >= T.LOW0), i)
    t.zone = "top"
    sl = E.wwin(0, 0, 320, 200)
    X, Y = E.XW[sl], E.YW[sl]
    sea = nat[sl] & (c[sl] < SEA0)
    seg = S.noise(X, Y * 0.5, 58, 12)
    v = 0.52 * S.caustic(X, Y, 19, 2) + 0.55 * S.lace(X, Y, 11, 3) * E.smooth(0.42, 0.72, seg) + 0.35 * (S.fnoise(X, Y, 50, 7) - 0.3)
    v = np.where(t.seashade[sl], 0.0, np.where(t.wake[sl], 1.0, np.clip(v, 0, 1)))
    t.water("sea", sl, sea, c[sl] / WAVE, v, sea_fn("half"), 14, 4, frames=20, ms=80, blend=0.45)
    t.zone = None


# ------------------------------------------------------------------------------------- things ----
def pedalo(t):
    """A hire boat, in the shape of a swan, going nowhere, with a wake."""
    F = Fig(t, E.mwin(24, 134, 110, 196))
    X, Y = F.X, F.Y
    c = P(70, 166)
    G = E.mwin(0, 0, 320, 200)
    x, y = rot(E.XM[G], E.YM[G], c, 16)
    t.seashade |= _full(t, E.sd_ell(x - 7, y - 9, (0, 0), 24, 13) < 0)
    a = np.abs(np.abs(y) - 9 - 0.34 * (x - 6)) - 2.6 - 0.035 * x
    t.wake |= _full(t, (a < 0) & (x > 4) & (x < 88) & (S.lace(E.XM[G], E.YM[G], 6, 5) > 0.35))
    t.wake |= _full(t, (np.abs(y) < 5) & (x > 20) & (x < 60) & (S.lace(E.XM[G], E.YM[G], 5, 6) > 0.5))
    x, y = rot(X, Y, c, 16)
    F.part(union(E.sd_ell(x, y, (0, 0), 23, 13), limb(x, y, (18, 0), (29, 0), 5, 1)), (1, 1, 1), ("wall",), k=0.4)
    for s in (-1, 1):                                                                  # wings, folded
        F.part(E.sd_ell(x, y, (4, s * 9.5), 17, 4.6), E.rc("wall", 0.86), ("wall",), k=0.5, bev=3, out=0.8)
    F.part(rbox(x - 1, y, 9, 7, 2), E.rc("pink", 0.45), ("pink",), k=-0.3, out=0.8)
    for s, col in ((-1, "yellow"), (1, "blue")):                                       # two people, pedalling
        F.part(E.sd_ell(x, y, (3, s * 3.6), 3.8, 3.2), E.rc(col, 0.55), (col,), out=0.7)
        F.part(np.hypot(x - 1, y - s * 3.6) - 2.5, E.rc("wood", 0.3 + 0.3 * s), ("wood",), out=0.6)
    F.part(union(limb(x, y, (-17, 0), (-25, 4), 3.4, 3.2), limb(x, y, (-25, 4), (-31, 0), 3.2, 3.6)), (1, 1, 1), ("wall",), k=0.4)
    F.part(limb(x, y, (-34, -1), (-39, -2), 2.0, 0.9), E.rc("orange", 0.5), ("orange",), out=0.8)
    F.ink(np.hypot(x + 32, y + 2.6) - 0.8)
    F.plate()


def rope(t):
    """The sides of the sea: a line of floats. They are the wall there."""
    for side, x0 in ((-1, 6), (1, 314)):
        pts = [(x0 + 1.5 * math.sin(k * 0.9 + side), -4 + 17 * k) for k in range(8 if side > 0 else 14)]
        F = Fig(t, E.bwin(pts, 12))
        F.cast(lambda X, Y: E.sd_pline(X, Y, [P(*q) for q in pts]) - 1.0, 3)
        for k, (a, b_) in enumerate(zip(pts, pts[1:])):
            a, b_ = P(*a), P(*b_)
            m = lambda f: (a[0] + (b_[0] - a[0]) * f, a[1] + (b_[1] - a[1]) * f)          # noqa: E731
            F.part(E.sd_seg(F.X, F.Y, a, b_) - 1.0, E.rc("wood", 0.8), ("wood",), out=1.0)
            F.part(E.sd_seg(F.X, F.Y, m(0.25), m(0.75)) - 4.6, E.rc("red", 0.62) if k % 2 else E.rc("wall", 0.95), ("red",) if k % 2 else ("wall",))
            F.ink(np.abs((F.Y - m(0.5)[1])) - 0.5 + 99 * (E.sd_seg(F.X, F.Y, m(0.4), m(0.6)) > 4), (0, 0, 0.1), 0.45)
        F.plate()


def planks(F, x, y, d, w, ramp, mat, seed, v=0.62, nails=True):
    """Boards lying across y, each its own colour, with grain and gaps, where d < 0."""
    i = np.floor(y / w)
    r = S.hash2(i, 3.0, seed)
    g = S.noise(x * 0.22 + i * 31, y, 1.3, seed + 2)
    c = E.rc(ramp, np.clip(v + 0.30 * (r - 0.5) + 0.22 * (g - 0.5), 0, 1))
    F.part(d, c, mat, k=0.22, bev=2)
    f = (y / w) % 1.0
    F.ink(np.maximum(np.minimum(f, 1 - f) * w - 0.45, d + 0.8), E.rc(ramp, 0.02) * 0.8)
    F.ink(np.maximum(np.abs(f - 0.24) * w - 0.35, d + 1.0), E.rc(ramp, 1.0), 0.6)


def pier(t):
    """Planks from the right-hand side, out over the water, and a drop at the end."""
    F = Fig(t, E.mwin(140, 104, 320, 168))
    X, Y = F.X, F.Y
    a, b = P(156, 131), P(330, 121)
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ux, uy)
    x, y = ((X - a[0]) * ux + (Y - a[1]) * uy) / L, (-(X - a[0]) * uy + (Y - a[1]) * ux) / L
    d = np.maximum(np.abs(y) - 13.5, -x + 1.5 * (S.hash2(np.floor(y / 5), 1, 4) - 0.5))
    planks(F, y, x, d, 6.0, "plank", ("plank",), 21, 0.66)
    for s in (-1, 1):                                                                  # rails, on posts
        F.part(np.maximum(np.abs(y - s * 13.5) - 1.7, -x - 1), E.rc("wall", 0.86), ("wall",), k=0.3, bev=2)
        for k in range(0, 7):
            F.part(np.hypot(x - 4 - 27 * k, y - s * 13.5) - 3.6, E.rc("wall", 0.98), ("wall",), bev=4)
            F.ink(np.hypot(x - 4 - 27 * k, y - s * 13.5) - 1.0, E.rc("blue", 0.4), 1, ("blue", "wall"))
    F.plate()
    G = Fig(t, E.mwin(0, 0, 320, 200))                          # its shadow lies on the water: the sea's darkest texture
    X, Y = G.X - 13, G.Y - 15
    x, y = ((X - a[0]) * ux + (Y - a[1]) * uy) / L, (-(X - a[0]) * uy + (Y - a[1]) * ux) / L
    t.seashade |= _full(t, np.maximum(np.abs(y) - 15.5, -x) < 0)


def _full(t, m):
    o = np.zeros((t.h, 320), bool)
    o[:m.shape[0] // 2] = m[::2, ::2]
    return o


def barge(t):
    """The ice cream barge; its deck is display 1."""
    F = Fig(t, E.mwin(140, 0, 320, 110))
    X, Y = F.X, F.Y
    x0, x1, y0, y1 = 166, 312, 10 * 1.2, 82 * 1.2
    hull = lambda X_, Y_: np.minimum(rbox(X_ - 239, Y_ - 55, 73, 43, 10), E.sd_ell(X_, Y_, (166, 55), 20, 30))      # noqa: E731
    t.seashade |= _full(t, hull(E.XM[E.mwin(0, 0, 320, 200)] - 12, E.YM[E.mwin(0, 0, 320, 200)] - 13) < 0)
    d = hull(X, Y)
    F.part(d, E.rc("wall", 0.95), ("wall",), bev=4)
    F.part(d + 4, E.rc("pink", 0.55), ("pink",), k=0.2, bev=3, out=0.8)
    planks(F, X, Y - 3, d + 7, 6.5, "plank", ("plank",), 8, 0.7)
    # the awning, over the counter, scalloped
    aw = E.sd_box(X, Y, 172, 78, 308, 94 + 2.0 * np.sin(X * TAU / 17 * 1.0 + 1.5))
    st = np.floor((X - 172) / 8.5) % 2
    F.part(aw, np.where(st[..., None] > 0, E.rc("pink", 0.55), E.rc("wall", 1.0)), ("pink", "wall"), k=0.2, bev=5)
    F.ink(np.abs(Y - 80) - 0.5 + 99 * (aw > -1), (1, 1, 1), 0.5)
    # a great plaster cone, lying on the bow
    F.part(E.sd_poly(X, Y, [(158, 44), (158, 66), (134, 55)]), E.rc("wood", 0.74), ("wood",), k=0.3)
    for s in (-1, 1):
        q = np.abs(((X - 158) + s * (Y - 55)) % 5 - 2.5) - 0.4
        F.ink(np.maximum(q, E.sd_poly(X, Y, [(158, 44), (158, 66), (134, 55)]) + 1), E.rc("wood", 0.35), 0.8)
    F.part(np.hypot(X - 162, Y - 55) - 11.5, E.rc("pink", 0.95), ("pink", "wall"), k=0.35)
    F.part(np.hypot(X - 165, Y - 52) - 4.2, E.rc("red", 0.6), ("red",), k=0.6, out=0.8)
    F.plate()


def raft(t):
    """The swim raft, moored: a drum skin of canvas on a ring of barrels. A trampoline."""
    c = P(84, 66)
    F = Fig(t, E.bwin([(84, 66)], 44))
    X, Y = F.X, F.Y
    G = E.mwin(0, 0, 320, 200)
    t.seashade |= _full(t, np.hypot(E.XM[G] - c[0] - 11, E.YM[G] - c[1] - 12) < 31)
    r, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    for k in range(8):
        a = TAU * k / 8 + 0.2
        u = (c[0] + 27 * math.cos(a), c[1] + 27 * math.sin(a))
        F.part(np.hypot(X - u[0], Y - u[1]) - 7.5, E.rc("orange", 0.6), ("orange",), k=0.4)
    x, y = rot(X, Y, c, 12)
    planks(F, x, y, r - 28, 5.6, "plank", ("plank",), 5, 0.78)
    F.part(r - 20.5, E.rc("wall", 0.70), ("wall",), k=0.2)
    F.part(r - 18.5, E.rc("orange", 0.55 - 0.16 * np.cos(3 * r / 6)), ("orange",), k=0.25, out=0.8)
    for q in (13.0, 6.5):
        F.ink(np.abs(r - q) - 0.9, (1, 1, 1), 1, ("orange", "wall"))
    F.ink(r - 2.6, (1, 1, 1), 1, ("wall",))
    lac = np.maximum(np.abs(((th * 20 / TAU) % 1) - 0.5) * TAU / 20 * r - 0.6, np.abs(r - 21) - 2.0)
    F.ink(lac, E.rc("wall", 0.1), 1, ("wall",))
    F.plate()


def lifeguard(t):
    """The lifeguard's stand on the right, and his paddle's pivot. Red shorts, white cap, bored."""
    F = Fig(t, E.mwin(256, 164, 320, 260))
    X, Y = F.X, F.Y
    c = P(306, 192)
    F.cast(lambda X_, Y_: rbox(X_ - c[0], Y_ - c[1], 17, 18, 2), 20)
    planks(F, X, Y - c[1] - 1, rbox(X - c[0], Y - c[1], 17, 18, 2), 6, "wood", ("wood",), 11, 0.86)
    sh = (c[0] - 1, c[1] - 1)
    p = P(292, 206)
    F.part(limb(X, Y, (sh[0] + 8, sh[1] + 9), (sh[0] - 6, sh[1] + 11), 5.5, 5), E.rc("red", 0.55), ("red",))
    F.part(limb(X, Y, (sh[0] - 11, sh[1] + 1), (p[0] + 3, p[1] - 3), 4.2, 3.2), E.rc("skin", 0.36), ("skin",))
    F.part(E.sd_ell(X, Y, sh, 14, 7.5), E.rc("skin", 0.38), ("skin",), k=0.4)
    F.part(limb(X, Y, (sh[0] + 11, sh[1]), (sh[0] + 9, sh[1] + 12), 4, 3), E.rc("skin", 0.36), ("skin",))
    F.part(E.sd_ell(X, Y, (sh[0] - 1, sh[1] + 5), 7.5, 4), E.rc("red", 0.75), ("red",), k=0.3)                # cap's peak
    F.part(np.hypot(X - sh[0], Y - sh[1] + 1) - 8, E.rc("red", 0.72), ("red",), k=0.4)
    F.ink(np.hypot(X - sh[0], Y - sh[1] + 1) - 1.4, (1, 1, 1), 1, ("wall",))
    F.plate()


def rocks(t):
    """The pools: three basins in a tongue of rock, left. Low ground, so they are never dry."""
    F = Fig(t, E.mwin(0, 226, 122, 330))
    X, Y = F.X, F.Y
    blobs = [(6, 238, 15), (24, 240, 14), (44, 246, 18), (66, 254, 19), (22, 262, 20), (48, 270, 22), (76, 276, 19), (6, 284, 17), (30, 292, 17), (56, 296, 15), (8, 306, 12)]

    def d0(X_, Y_):
        d = None
        for x, y, r in blobs:
            q = np.hypot(X_ - x, Y_ - y * 1.2) - r
            d = q if d is None else blend(d, q, 5)
        return d + 5 * (S.noise(X_, Y_, 9, 40) - 0.5) + 2.5 * (S.noise(X_, Y_, 3.5, 41) - 0.5)
    F.cast(d0, 11)
    d = d0(X, Y)
    n = S.fnoise(X, Y, 11, 42)
    F.part(d, E.rc("rock", np.clip(0.30 + 1.0 * (n - 0.3), 0, 1)), ("rock",), k=0.7, bev=9)
    e1, e2 = S.cells(X, Y, 13, 44)
    F.ink(np.maximum((e2 - e1) * 13 - 1.3, d + 3), E.rc("rock", 0.0), 0.75)
    F.ink(np.maximum(np.abs((e2 - e1) * 13 - 2.4) - 0.6, d + 3) + 9 * (e1 < 0.2), E.rc("rock", 1.0), 0.5)
    w = S.noise(X, Y, 6, 45)
    F.lay(((d > -5.5) & (d < -0.6) & (w > 0.52)).astype(np.float32), E.rc("green", np.clip(w * 1.6 - 0.7, 0, 1)), ("green", "rock"))
    t.pools = [(31, 256, 14.5, 11.5), (62, 270, 16.5, 13), (28, 287, 13, 10)]
    for k, (x, y, rx, ry) in enumerate(t.pools):
        q = E.sd_ell(X, Y, P(x, y), rx, ry) + 3.0 * (S.noise(X, Y, 7, 50 + k) - 0.5)
        F.part(q - 2.2, E.rc("rock", 0.9), ("rock",), k=-0.6, out=0)
        v = np.clip(0.50 + 0.55 * S.caustic(X, Y, 8, 6 + k) - 0.05 * np.clip(q + 6, 0, 6) + 0.2 * (Y - y * 1.2) / ry, 0, 1)
        F.lay(E.aa(q), K_grad([(0, 74, 92), (0, 138, 142), (64, 202, 184), (150, 236, 224)], v), ("teal",))
        F.ink(np.maximum(np.abs(q + 0.4) - 0.8, -(Y - y * 1.2) - 2), (0.02, 0.10, 0.2), 0.8)
    beasts(F, t)
    F.plate()


def K_grad(stops, v):
    s = np.array(stops, np.float32) / 255
    v = np.clip(v, 0, 1) * (len(s) - 1)
    i = np.minimum(v.astype(int), len(s) - 2)
    return s[i] * (1 - (v - i))[..., None] + s[i + 1] * (v - i)[..., None]


def star(X, Y, c, r, a0, fat=0.42):
    x, y = X - c[0], Y - c[1]
    q, th = np.hypot(x, y), np.arctan2(y, x) - a0
    u = np.abs((th * 5 / TAU + 0.5) % 1 - 0.5) * 2                 # 0 on an arm, 1 between
    return (q - r * (fat + (1 - fat) * (1 - u) ** 1.7)) * 0.75


def beasts(F, t):
    X, Y = F.X, F.Y
    c = P(62, 270)
    F.part(star(X, Y, c, 13, 0.5), E.rc("red", 0.80), ("red", "yellow"), k=0.5)
    r, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0]) - 0.5
    for k in range(5):
        for q in (3, 5.6, 8.2):
            a = TAU * k / 5 + 0.5
            F.ink(np.hypot(X - c[0] - q * math.cos(a), Y - c[1] - q * math.sin(a)) - 0.8, E.rc("yellow", 1.0), 1, ("yellow",))
    c = P(31, 256)                                               # an anemone
    r, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    for r0, n, v in ((8.6, 14, 0.25), (6.2, 11, 0.6)):
        q = np.maximum(np.abs(((th * n / TAU + 0.2 * r0) % 1) - 0.5) * TAU / n * r - 1.15, np.abs(r - r0 * 0.6) - r0 * 0.4)
        F.part(q, E.rc("burn", v), ("burn", "red"), out=0.7, k=0.2)
    F.part(r - 2.6, E.rc("burn", 1.0), ("burn", "skin"), out=0.8)
    c = P(28, 287)                                               # a hermit crab: a whelk with legs
    for s in (-1, 1):
        for k in range(3):
            F.part(limb(X, Y, (c[0] + 2 * s, c[1] + k * 2), (c[0] + s * 8.5, c[1] + 1 + k * 3.4), 1.1, 0.6), E.rc("red", 0.8), ("red",), out=0.7)
    F.part(union(np.hypot(X - c[0], Y - c[1] + 1) - 5, limb(X, Y, (c[0], c[1] - 3), (c[0] + 3, c[1] - 8), 3.5, 0.5)), E.rc("wood", 0.85), ("wood",), k=0.5)
    F.ink(np.abs(np.hypot(X - c[0], Y - c[1] + 1) - 2.6) - 0.5, E.rc("wood", 0.3))


def wreck(t):
    """What is left of a boat, under the sand till low water."""
    F = Fig(t, E.mwin(168, 214, 316, 300))
    X, Y = F.X, F.Y
    c = P(238, 255)
    x, y = rot(X, Y, c, 14)
    hull = lambda x_, y_: np.abs(y_) - 19 * np.sqrt(np.clip(1 - np.clip((x_ + 6) / 50, -1, 1) ** 2, 0, 1)) + 40 * np.maximum(0, np.abs(x_ + 6) - 50)   # noqa: E731
    d = hull(x, y) * 0.8

    def shell(X_, Y_):
        a, b_ = rot(X_, Y_, c, 14)
        q = hull(a, b_) * 0.8
        return np.maximum(np.maximum(q, -q - 4), a - 26 - 5 * np.sin(b_ * 0.6))
    F.lay(E.aa(np.maximum(d, x - 33 + 4 * S.noise(X, Y, 5, 61))), E.rc("shade", 0.25 + 0.5 * S.noise(X, Y, 4, 60) + 0.02 * (y + 10)), ("shade",))
    F.cast(shell, 9)
    F.part(shell(X, Y), E.rc("rock", np.clip(0.55 + 0.5 * (S.noise(x * 0.3, y, 1.6, 62) - 0.5), 0, 1)) * (1.0, 0.86, 0.74), ("wood", "rock"), k=0.4, bev=2)
    for k in range(6):                                                                 # ribs, some broken off
        x0 = -46 + 14 * k
        h = 19 * math.sqrt(max(0, 1 - ((x0 + 6) / 50) ** 2))
        brk = (0, 0, 5, 0, 9, 14)[k]
        q = np.maximum(np.abs(x - x0 - 2.5 * np.cos(y / 12)) - 1.9, np.maximum(-y - h + 1, y - h + 1 + brk))
        F.part(q, E.rc("wood", 0.42 + 0.06 * (k % 2)), ("wood",), k=0.5, bev=2)
    F.part(np.maximum(np.abs(y) - 2.4, np.abs(x + 12) - 40), E.rc("wood", 0.55), ("wood",), k=0.4, bev=2)      # the keel
    q = np.hypot(x - 18, y - 6)                                                        # something that shines
    F.part(rbox(x - 17, y - 5, 7.5, 5.0, 1.5), E.rc("wood", 0.4), ("wood",), k=0.5)
    F.part(rbox(x - 17, y - 5, 5.6, 3.2, 1), E.rc("yellow", 0.4 + 0.6 * S.noise(X, Y, 2.0, 63)), ("yellow",), k=0.3, out=0.6)
    F.plate()


def castle(t):
    """The castle's ground: the moat is only low sand. Towers are sprites, so that they can be built and lost."""
    t.castle = c = P(170, 344)
    t.basins = [(170, 344, 41, 54, 318)]
    F = Fig(t, E.bwin([(170, 344)], 72))
    X, Y = F.X, F.Y
    x, y = X - c[0], Y - c[1]
    q4 = lambda x_, y_, r: (np.abs(x_) ** 3.2 + np.abs(y_) ** 3.2) ** (1 / 3.2) - r        # noqa: E731
    rough = 1.6 * (S.noise(X, Y, 6, 80) - 0.5)
    F.cast(lambda X_, Y_: q4(X_ - c[0], Y_ - c[1], 38) + 1.6 * (S.noise(X_, Y_, 6, 80) - 0.5), 10)
    grain = 0.10 * (S.noise(X, Y, 1.7, 81) - 0.5) + 0.10 * (S.noise(X, Y, 7, 82) - 0.5)
    F.part(q4(x, y, 39) + rough, E.rc("sand", 0.50 + grain), ("sand",), k=0.75, bev=6)                          # the mound's slope
    F.part(q4(x, y, 33) + rough * 0.6, E.rc("sand", 0.60 + grain), ("sand",), k=0.55, bev=3, out=0.7)
    m = np.abs(((np.where(np.abs(x) > np.abs(y), y, x)) / 9.0) % 1 - 0.5) * 9 - 1.9
    w = np.abs(q4(x, y, 28)) - 4.4
    F.part(w + 1.4, E.rc("sand", 0.42 + grain), ("sand",), k=0.3, bev=2, out=1.4)                                # the wall, and its teeth
    F.part(np.maximum(w, -np.maximum(m, q4(x, y, 28) * -1 + 0.2)), E.rc("sand", 0.80 + grain), ("sand",), k=0.5, bev=2, out=0.9)
    F.part(q4(x, y, 23.5), E.rc("sand", 0.38 + grain + 0.004 * (x + y)), ("sand",), k=-0.5, bev=4, out=0)      # the yard, in shade
    G = lambda X_, Y_: np.hypot(X_ - c[0], Y_ - c[1]) - 11                                                      # noqa: E731
    sh = np.min([G(X - SUN[0] * s, Y - SUN[1] * s) for s in range(0, 13, 2)], 0)
    F.lay(E.aa(np.maximum(sh, q4(x, y, 23))), E.rc("sand", 0.04), ("sand",))
    tower(F, c, 12.5, 0.80)
    for s in (-1, 1):                                                                  # a gate, and a lolly stick for a bridge
        F.part(np.hypot(x - s * 7, y - 30) - 4.2, E.rc("sand", 0.8), ("sand",), k=0.6)
    F.lay(E.aa(rbox(x, y - 30, 4.5, 6, 1)), E.rc("sand", 0.02), ("sand",))
    F.part(rbox(x, y - 45, 4.6, 14, 4.4), E.rc("wood", 0.92 + 0.12 * (S.noise(x * 3, y * 0.3, 2, 83) - 0.5)), ("wood",), k=0.3)
    F.ink(np.abs(x + 1) - 0.4 + 99 * (rbox(x, y - 45, 3, 11, 1) > 0), E.rc("wood", 0.6), 0.8)
    for a in np.linspace(0, TAU, 17)[:-1]:                                             # shells pressed into the slope
        if abs(a - TAU / 4) < 0.3:
            continue
        k = 36.0 / (abs(math.cos(a)) ** 3.2 + abs(math.sin(a)) ** 3.2) ** (1 / 3.2)
        F.part(np.hypot(x - k * math.cos(a), y - k * math.sin(a)) - 1.7, (1, 0.96, 0.9), ("wall", "skin"), out=0.7)
    F.plate()


def tower(F, c, r, v=0.8, ramp="sand", hole=True):
    """A sand tower from straight above: crenels round a sunk floor."""
    X, Y = F.X, F.Y
    q, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    g = 0.12 * (S.noise(X, Y, 1.7, 84) - 0.5)
    n = 8
    gap = np.abs(((th * n / TAU + 0.25) % 1) - 0.5) * TAU / n * q - 1.7                 # the gaps between its teeth go right through
    e = np.maximum(q - r, -np.maximum(gap, r - 3.2 - q))
    F.part(q - r + 2.4, E.rc(ramp, v - 0.42 + g), (ramp,), k=0.3, bev=2, out=1.6)
    F.part(e, E.rc(ramp, v + 0.10 + g), (ramp,), k=0.55, bev=2.5, out=1.1)
    F.part(q - r + 5.2, E.rc(ramp, 0.42 + 0.02 * (X - c[0] + Y - c[1]) + g), (ramp,), k=-0.7, bev=2, out=0.9, line=E.rc(ramp, 0.1))
    if hole:
        F.part(np.hypot(X - c[0], Y - c[1]) - 1.6, E.rc(ramp, 0.0), (ramp,), out=0)


UMB = [(54, 358, 25, "blue"), (276, 326, 28, "teal"), (282, 398, 25, "yellow")]


def umbrellas(t):
    """Three discs that spin by palette. Bumpers. Six phases of a pair of stripes, two lights."""
    fr = []
    for f in range(12):
        row = []
        for k in range(6):
            p = (f / 12 - (k + 0.5) / 6) % 1.0
            g = min(1.0, max(0.0, 0.5 + (0.25 - abs(p - 0.5)) * 9))
            for s in (0, 1):
                row.append(K.lerp((255, 252, 244) if s else (196, 194, 226), (230, 40, 48) if s else (150, 20, 58), g))
        fr.append(row)
    i = t.run("umb", 12, fr, 150)
    t.umb = []
    for n, (x, y, r, col) in enumerate(UMB):
        c = P(x, y)
        F = Fig(t, E.bwin([(x, y)], r + 30))
        X, Y = F.X, F.Y
        th = np.arctan2(Y - c[1], X - c[0])
        sc = lambda X_, Y_, c=c, r=r: np.hypot(X_ - c[0], Y_ - c[1]) - r - 1.2 * np.abs(np.cos(8 * np.arctan2(Y_ - c[1], X_ - c[0]))) + 1    # noqa: E731
        F.cast(lambda X_, Y_: sc(X_ - 15, Y_ - 12), 3)
        q = np.hypot(X - c[0], Y - c[1])
        F.part(sc(X, Y), E.rc(col, 0.62), (col,), k=0.5, bev=3)
        F.part(q - r + 4.0, E.rc("wall", 0.9), ("wall",), out=0.8)
        F.plate()
        w = E.wwin(x - r - 2, y - r, x + r + 2, y + r)
        XX, YY = E.XW[w], E.YW[w]
        q, th = np.hypot(XX - c[0], YY - c[1]), np.arctan2(YY - c[1], XX - c[0])
        b = S.bayer(XX.shape, w) - 0.5
        lit = -((XX - c[0]) * 0.55 + (YY - c[1]) * 0.83) / r                          # a cone: one side to the sun
        seg = ((th * 8 / TAU) % 1.0 - 0.5) * 0.35                                     # each gore bellies a little
        s = (lit + seg + b * 0.35 > -0.10).astype(int)
        ph = np.floor((th * 8 / TAU) * 6 + n * 2 + b * 0.5).astype(int) % 6
        t.label(w, q < r - 4.6, i + ph * 2 + s)
        t.umb.append((c, r))
        F = Fig(t, E.bwin([(x, y)], 8))
        F.part(np.hypot(F.X - c[0], F.Y - c[1]) - 3.6, E.rc(col, 0.7), (col,), k=0.6)
        F.ink(np.hypot(F.X - c[0] + 1, F.Y - c[1] + 1.2) - 1.0, (1, 1, 1), 1, ("wall",))
        F.plate()
        t.lab[E.wwin(x - 6, y - 5, x + 6, y + 5)] *= ~(t.mat[::2, ::2][E.wwin(x - 6, y - 5, x + 6, y + 5)] == t.mat_id((col,))) | (q[(slice(y - 5 - w[0].start, y + 5 - w[0].start), slice(x - 6 - w[1].start, x + 6 - w[1].start))] > 4.8)


def log(t, pts, r0, r1, seed=1, h=9):
    """A log of driftwood: the walls. pts in (px, line)."""
    Q = [P(*p) for p in pts]
    F = Fig(t, E.bwin(pts, max(r0, r1) + 14))
    X, Y = F.X, F.Y

    def dist(X_, Y_):
        d, s = E.pline_st(X_, Y_, curve(Q, 6))
        ln = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(Q, Q[1:]))
        return d - (r0 + (r1 - r0) * s / ln) - 0.8 * np.sin(s / 7 + seed), d, s
    F.cast(lambda X_, Y_: dist(X_, Y_)[0], h)
    d, q, s = dist(X, Y)
    side = E.pline_stn(X, Y, curve(Q, 6))[2]
    g = S.noise(s * 0.16, side * q * 1.0 + 40, 1.3, seed)
    F.part(d, E.rc("wood", np.clip(0.72 + 0.5 * (g - 0.5), 0, 1)), ("wood",), k=0.55, bev=5)
    F.ink(np.maximum(np.abs(((side * q + 0.8 * np.sin(s / 11 + seed)) % 3.4) - 1.7) - 0.35, d + 1.5) + 9 * (S.noise(s * 0.1, q, 2, seed + 3) < 0.45), E.rc("wood", 0.15), 0.6)
    for k, e in ((0, Q[0]), (1, Q[-1])):
        rr = (r0, r1)[k]
        F.part(np.hypot(X - e[0], Y - e[1]) - rr * 0.72, E.rc("wood", 0.95), ("wood",), k=0.2, out=0.7)
        F.ink(np.abs(np.hypot(X - e[0], Y - e[1]) - rr * 0.34) - 0.35, E.rc("wood", 0.4))
    F.plate()


def grass(t, spots, seed=3):
    """Marram on the dunes: tufts of blades with their shadows."""
    rng = np.random.default_rng(seed)
    for x, y, n, L in spots:
        F = Fig(t, E.bwin([(x, y)], L + 10))
        X, Y = F.X, F.Y
        c = P(x, y)
        B = []
        for k in range(n):
            a = rng.uniform(0, TAU)
            ln = L * rng.uniform(0.6, 1.0)
            m = (c[0] + 0.55 * ln * math.cos(a), c[1] + 0.55 * ln * math.sin(a))
            e = (c[0] + ln * math.cos(a + 0.35), c[1] + ln * math.sin(a + 0.35))
            B.append((m, e, rng.uniform(0.2, 1)))
        for m, e, v in B:
            F.lay(E.aa(union(limb(X, Y, (c[0] + 4, c[1] + 4), (m[0] + 5, m[1] + 4), 1.3, 1.1), limb(X, Y, (m[0] + 5, m[1] + 4), (e[0] + 6, e[1] + 5), 1.1, 0.4))), E.rc("shade", 0.3), ("shade",))
        for m, e, v in B:
            F.part(union(limb(X, Y, c, m, 1.4, 1.2), limb(X, Y, m, e, 1.2, 0.4)), E.rc("green", v), ("green", "yellow") if v > 0.8 else ("green",), out=0.6, k=0.3, bev=2)
        F.plate()


def prints(t, pts, seed=2, size=1.0, bare=True):
    """A line of footprints; each a dark hollow with a lit far lip."""
    for k, (x, y, a) in enumerate(pts):
        F = Fig(t, E.bwin([(x, y)], 10))
        s = 1 if k % 2 else -1
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        c = P(x, y)
        c = (c[0] - sa * 3.6 * s, c[1] + ca * 3.6 * s)
        u, v = rot(F.X, F.Y, c, a)
        d = union(E.sd_ell(u, v, (1.6, 0), 3.0, 2.2), E.sd_ell(u, v, (-3.0, 0), 1.9, 1.6))
        F.lay(E.aa(np.where(d < 0, 9, d - 0.9)) * ((F.X - c[0]) * 0.6 + (F.Y - c[1]) * 0.8 > 0), E.rc("lip", 0), ("lip",))
        F.lay(E.aa(d), E.rc("shade", 0.75), ("shade",))
        F.plate()


def litter(t, spots, seed=9):
    """Shells, pebbles, a bit of weed: what makes sand a beach. spots: (x, line, kind)."""
    rng = np.random.default_rng(seed)
    for x, y, kind in spots:
        F = Fig(t, E.bwin([(x, y)], 12))
        X, Y = F.X, F.Y
        c = P(x, y)
        if kind == "shell":
            shell(F, c, 3.6, rng.uniform(0, 360), E.rc("skin", rng.uniform(0.6, 1)), ("skin", "wall"))
        elif kind == "stone":
            d = lambda X_, Y_: E.sd_ell(X_, Y_, c, 3.0, 2.2)                           # noqa: E731
            F.cast(d, 3)
            F.part(d(X, Y), E.rc("rock", rng.uniform(0.5, 1)), ("rock",), k=0.6)
        elif kind == "weed":
            for k in range(4):
                a = rng.uniform(0, TAU)
                q = [(c[0] + 3 * j * math.cos(a + 0.5 * math.sin(j + k)), c[1] + 3 * j * math.sin(a + 0.5 * math.sin(j + k))) for j in range(4)]
                F.part(E.sd_pline(X, Y, q) - 0.9, E.rc("green", 0.2 + 0.2 * k), ("green",), out=0.6)
        elif kind == "star":
            F.cast(lambda X_, Y_: star(X_, Y_, c, 9, x), 2)
            F.part(star(X, Y, c, 9, x), E.rc("red", 0.85), ("red", "yellow"), k=0.5)
            F.ink(np.hypot(X - c[0], Y - c[1]) - 1.0, E.rc("yellow", 1), 1, ("yellow",))
        F.plate()


def shell(F, c, r, deg, col, mat, lab=None):
    """A scallop."""
    x, y = rot(F.X, F.Y, c, deg)
    q, th = np.hypot(x, y + r * 0.6), np.arctan2(x, -(y + r * 0.6) * -1)
    d = np.maximum(np.hypot(x, y) - r - 0.5 * np.cos(th * 9), -(y + r * 0.75) - 0.0 * x)
    if lab is None:
        F.cast(lambda X_, Y_: np.hypot(X_ - c[0], Y_ - c[1]) - r, 2)
        F.part(d, col, mat, k=0.4)
        F.ink(np.maximum(np.abs(np.sin(th * 5)) * q / 5 - 0.35, d + 0.6), np.asarray(col) * 0.6)
    return d, th, q
# ------------------------------------------------------------------------------------- Floyd ----
FL, FR = (104, 540), (216, 540)                                # his ankles: the flippers' pivots
HIP, SHO = (169.0, 703.0), (122.0, 727.0)                      # true units from here on
KNL, KNR = (99.0, 677.0), (221.0, 676.0)


def fin(F, c, tip):
    """A swim fin on a foot seen from the sole: heel, strap, foot pocket, three ribs, a blade that spreads."""
    X, Y = F.X, F.Y
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    s = (X - c[0]) * ux + (Y - c[1]) * uy
    q = -(X - c[0]) * uy + (Y - c[1]) * ux
    f = np.clip((s - 8) / (L - 8), 0, 1)
    half = 6.6 + 6.2 * E.smooth(0.10, 1.0, f)
    d = np.maximum(np.abs(q) - half, np.maximum(-s + 1, s - L - 2.4 + 0.022 * q * q + 1.1 * np.cos(q * 1.15)))
    F.part(np.hypot((s + 1.5) / 1.12, q) - 6.6, E.rc("skin", 0.62), ("skin",), k=0.4)                            # the heel
    v = 0.70 - 0.16 * f + 0.10 * np.cos(q / half * 3.1)
    F.part(d, E.rc("blue", v), ("blue",), k=0.45, bev=3)
    web = np.abs(np.abs(q) - half * 0.40)
    F.ink(np.maximum(web - 0.6, 15 - s) + 99 * (s > L - 1), E.rc("blue", 0.02), 1)
    F.ink(np.maximum(np.abs(np.abs(q) - half + 1.7) - 0.75, 11 - s) + 99 * (s > L - 1), E.rc("blue", 1.0), 1)
    F.ink(np.maximum(np.abs(q) - 0.7, 17 - s) + 99 * (s > L - 2), E.rc("blue", 1.0), 1)
    pk = np.maximum(np.abs(q) - 6.4 + 0.02 * (s - 6) ** 2, np.abs(s - 9.5) - 7.5)
    F.part(pk, E.rc("blue", 0.30), ("blue",), k=0.5, bev=3, out=0.8)
    F.ink(np.maximum(np.abs(s - 6) - 0.6, np.abs(q) - 4.6), E.rc("blue", 1.0), 1)
    F.part(np.maximum(np.abs(s + 2.0) - 1.3, np.abs(q) - 7.2), E.rc("blue", 0.16), ("blue",), k=0.5, bev=1.5, out=0.6)   # the strap round the heel


def paddle(F, c, tip):
    """The lifeguard's: a varnished blade with a yellow end."""
    X, Y = F.X, F.Y
    vx, vy = tip[0] - c[0], tip[1] - c[1]
    L = math.hypot(vx, vy)
    s = ((X - c[0]) * vx + (Y - c[1]) * vy) / L
    q = (-(X - c[0]) * vy + (Y - c[1]) * vx) / L
    half = 2.6 + 5.0 * E.smooth(12, 26, s)
    d = np.maximum(np.abs(q) - half, np.maximum(-s - 4, s - L - 3 + 0.10 * q * q))
    F.part(d, E.rc("wood", 0.72 + 0.12 * np.cos(q * 1.6)), ("wood",), k=0.5, bev=3)
    F.part(np.maximum(d, L - 9 - s), E.rc("yellow", 0.62), ("yellow",), k=0.4, bev=3, out=0)
    F.ink(np.maximum(np.abs(q) - 0.5, 14 - s) + 99 * (d > -1.5), E.rc("wood", 0.2), 0.8)
    F.part(np.hypot(s, q) - 4.0, E.rc("skin", 0.45), ("skin",), k=0.4)


def towel(F):
    X, Y = F.X, F.Y
    x, y = rot(X, Y, (166, 712), -4)
    y = y + 1.3 * np.sin(x / 17)
    d = rbox(x, y + 1, 102, 45, 2)
    F.cast(lambda X_, Y_: rbox(*[q + o for q, o in zip(rot(X_, Y_, (166, 712), -4), (0, 1))], 102, 45, 2), 4)
    fr = np.maximum(np.abs(np.abs(x) - 105) - 4, np.abs(y + 1) - 44)                   # the fringe
    F.part(np.maximum(fr, np.abs((y / 3.2) % 1 - 0.5) * 3.2 - 0.9), E.rc("cloth", 0.9), ("cloth",), out=0.7, k=0.2)
    u = (x / 26.0) % 1.0
    terry = 0.10 * (S.noise(X, Y, 1.6, 90) - 0.5) + 0.12 * (S.noise(X, Y, 22, 91) - 0.5)
    w = (u < 0.5)
    thin = (np.abs(u - 0.58) < 0.025) | (np.abs(u - 0.92) < 0.025)
    F.part(d, np.where((w | thin)[..., None], E.rc("lime", 0.55 + terry * 2), E.rc("cloth", 0.88 + terry * 2)), ("lime", "cloth"), k=0.22, bev=3)
    for k in (-1, 1):
        F.ink(np.abs(np.abs(x) - 97) - 0.5 + 99 * (d > -1), E.rc("lime", 0.0), 0.8)


def body(F):
    """Everything of him that does not move: trunks, back, thighs, and the calves that stand up out of the picture."""
    X, Y = F.X, F.Y
    dx, dy = SHO[0] - HIP[0], SHO[1] - HIP[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    s = (X - HIP[0]) * ux + (Y - HIP[1]) * uy
    q = -(X - HIP[0]) * uy + (Y - HIP[1]) * ux                                          # -: the side toward the sea
    legs = lambda X_, Y_: union(limb(X_, Y_, (163, 700), KNL, 12.5, 8.5), limb(X_, Y_, (183, 698), KNR, 12.5, 8.5))        # noqa: E731
    back = lambda X_, Y_: union(limb(X_, Y_, HIP, (HIP[0] + dx * 0.45, HIP[1] + dy * 0.45), 17, 15.5), limb(X_, Y_, (HIP[0] + dx * 0.45, HIP[1] + dy * 0.45), SHO, 15.5, 19))   # noqa: E731
    sh = np.min([np.minimum(legs(X - SUN[0] * k, Y - SUN[1] * k), back(X - SUN[0] * k, Y - SUN[1] * k)) for k in range(0, 9, 2)], 0)
    F.lay(E.aa(sh) * 0.62, (0.10, 0.12, 0.32))
    # the thighs: pale above, burnt behind the knee
    for a, b, bx in (((163, 700), KNL, -1), ((183, 698), KNR, 1)):
        d = limb(X, Y, a, b, 12.5, 8.5)
        f = np.clip(((X - a[0]) * (b[0] - a[0]) + (Y - a[1]) * (b[1] - a[1])) / ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2), 0, 1.2)
        hot = E.smooth(0.50, 0.58, f + 0.10 * (S.noise(X, Y, 8, 92) - 0.5))
        F.part(d, E.rc("skin", 0.84) * (1 - hot[..., None]) + E.rc("burn", 0.62) * hot[..., None], ("skin", "burn"), k=0.42, bev=7)
    # the back: burnt, but for the ghost of a vest
    d = back(X, Y)
    e = blend(limb(X, Y, HIP, (HIP[0] + dx * 0.45, HIP[1] + dy * 0.45), 17, 15.5), limb(X, Y, (HIP[0] + dx * 0.45, HIP[1] + dy * 0.45), SHO, 15.5, 19), 3)
    vest = np.maximum(np.abs(q) - 13.2, s - L * 0.62)                                   # its body
    vest = np.minimum(vest, np.maximum(np.abs(np.abs(q) - 8.6) - 2.6, s - L - 14))         # its straps
    arm = np.hypot(s - L * 0.80, (np.abs(q) - 17.5)) - 7.5
    vest = np.maximum(vest, -arm)
    pale = E.aa(vest)[..., None]
    F.part(e, E.rc("burn", 0.40) * (1 - pale) + E.rc("skin", 0.90) * pale, ("skin", "burn"), k=0.42, bev=8)
    F.ink(np.maximum(np.abs(q) - 0.7, np.abs(s - 28) - 20), E.rc("skin", 0.38), 0.7)        # his spine
    for k in (-1, 1):
        F.ink(np.abs(np.hypot(s - 46, q - k * 9) - 6.5) - 0.6 + 99 * ((q * k < 6) | (s > 48)), E.rc("burn", 0.0) * 0.7, 0.8)
    b = (HIP[0] + dx * 0.42 + 3, HIP[1] + dy * 0.42 - 2)
    F.part(np.hypot(X - b[0], Y - b[1]) - 0, E.rc("skin", 1), ("skin",)) if False else None
    # the trunks
    tr = union(limb(X, Y, (HIP[0] - 5, HIP[1] + 3), (HIP[0] + 6, HIP[1] - 1), 17.5, 17.5), limb(X, Y, (163, 700), (143, 692), 14, 12.6), limb(X, Y, (177, 698), (194, 690), 14, 12.6))
    tr = np.maximum(tr, s - 14)
    n1, n2 = S.cells(X, Y, 11, 95)
    flower = n1 < 0.34 + 0.09 * np.cos(5 * np.arctan2(np.sin(X), np.cos(Y)))
    F.part(tr, np.where(flower[..., None], E.rc("yellow", 0.75), E.rc("red", 0.55)), ("red", "yellow"), k=0.45, bev=8)
    F.ink(np.maximum(n1 - 0.12, tr + 1.5), (1, 1, 1), 1, ("wall",))
    F.ink(np.abs(X - 175 - (Y - 700) * 0.15) - 0.6 + 99 * ((Y < 692) | (Y > 712) | (tr > -2)), E.rc("red", 0.0), 0.8)
    F.part(np.maximum(np.abs(s - 13) - 1.8, np.abs(q) - 17), E.rc("wall", 1.0), ("wall",), k=0.2, out=0.7)
    # the calves, standing up toward us: short, bright, each with a hard shadow on the thigh
    for (kx, ky), (ax, ay) in ((KNL, P(*FL)), (KNR, P(*FR))):
        F.lay(E.aa(limb(X, Y, (kx + 6, ky + 4), (ax + 8, ay + 6), 7, 6)) * 0.55, (0.12, 0.08, 0.30))
        F.part(limb(X, Y, (kx, ky), (ax, ay), 8.6, 6.4), E.rc("skin", 0.86), ("skin",), k=0.5, bev=6)
        F.part(limb(X, Y, (kx, ky + 1), (kx + (ax - kx) * 0.25, ky + (ay - ky) * 0.25), 6.5, 5.0), E.rc("burn", 0.75), ("burn", "skin"), out=0, k=0.3)
        for j in range(5):
            F.ink(E.sd_seg(X, Y, (ax - 4 + 2 * j, ay + 10 + (j % 2) * 4), (ax - 5 + 2 * j, ay + 13 + (j % 2) * 4)) - 0.35, E.rc("skin", 0.1), 0.7)


HEAD = (92.0, 735.0)


def arms(F, pose):
    X, Y = F.X, F.Y
    red, pale = E.rc("burn", 0.45), E.rc("skin", 0.62)
    if pose in ("read", "look"):
        A = [((113, 712), (84, 699), (62, 712)), ((133, 744), (104, 764), (70, 756))]
    elif pose == "alarm":
        A = [((113, 712), (92, 690), (68, 696)), ((133, 744), (112, 768), (80, 768))]
    else:                                                                              # afloat: holding on to both edges
        A = [((113, 712), (88, 697), (72, 676)), ((133, 744), (150, 768), (122, 772))]
    for (a, b, c) in A:
        F.lay(E.aa(union(limb(X, Y, (a[0] + 4, a[1] + 4), (b[0] + 4, b[1] + 4), 7, 6), limb(X, Y, (b[0] + 4, b[1] + 4), (c[0] + 4, c[1] + 4), 5.5, 4.4))) * 0.0, INK)
        F.part(union(limb(X, Y, a, b, 7.2, 5.6)), red, ("burn", "skin"), k=0.45, bev=6)
        F.part(limb(X, Y, b, c, 5.4, 4.0), pale, ("skin",), k=0.45, bev=5)
        dx, dy = c[0] - b[0], c[1] - b[1]
        n = math.hypot(dx, dy)
        dx, dy = dx / n, dy / n
        F.part(np.hypot(X - c[0] - 2 * dx, Y - c[1] - 2 * dy) - 5.2, E.rc("skin", 0.66), ("skin",), k=0.45)
        for j in range(-1, 3):                                                            # fingers
            e = (c[0] + 2 * dx - dy * 2.7 * (j - 0.5), c[1] + 2 * dy + dx * 2.7 * (j - 0.5))
            F.part(limb(X, Y, e, (e[0] + dx * (7.0 if j < 2 else 5), e[1] + dy * (7.0 if j < 2 else 5)), 1.6, 1.3), E.rc("skin", 0.68), ("skin",), out=0.8, k=0.4, bev=2)


def book(F, c, deg):
    X, Y = F.X, F.Y
    x, y = rot(X, Y, c, deg)
    F.part(rbox(x, y, 17.5, 13, 1.5), E.rc("yellow", 0.45), ("yellow",), k=0.4)
    for s in (-1, 1):
        d = rbox(x - s * 8.2, y, 7.8, 11.4, 1.0)
        F.part(d, E.rc("cloth", 1.0 - 0.10 * np.clip(3 - np.abs(x), 0, 3)), ("cloth", "wall"), k=0.15, out=0.6)
        F.ink(np.maximum(np.abs((y / 2.6) % 1 - 0.5) * 2.6 - 0.45, np.abs(x - s * 8.4) - 5.4 + 2.0 * S.hash2(np.floor(y / 2.6), s, 3)) + 99 * (np.abs(y) > 9), E.rc("wall", 0.32), 0.9)


def hat(F, c, deg=0, r=25.0):
    """A straw hat from above."""
    X, Y = F.X, F.Y
    x, y = rot(X, Y, c, deg)
    q, th = np.hypot(x, y), np.arctan2(y, x)
    w = 0.20 * np.cos(th * 34 + 5 * np.floor(q / 2.4)) * 0.6 + 0.12 * np.cos(q * TAU / 2.4)
    F.part(q - r - 0.8 * np.sin(th * 5 + 1) - 0.5 * np.cos(th * 26), E.rc("straw", 0.66 + w), ("straw",), k=0.45, bev=6)
    F.lay(E.aa(np.hypot(x - 3.5, y - 4) - r * 0.60) * 0.55, E.rc("straw", 0.0))
    F.part(q - r * 0.58, E.rc("red", 0.6), ("red",), k=0.4, bev=2, out=0.8)
    F.part(E.sd_ell(x, y, (-0.6, -0.8), r * 0.46, r * 0.46), E.rc("straw", 0.78 + w), ("straw",), k=0.5, bev=6, out=0.7)
    F.ink(np.abs(E.sd_seg(x, y, (-r * 0.22, 0), (r * 0.22, 0)) - 2.2) - 0.5, E.rc("straw", 0.1), 0.8)


def head_back(F, c, deg):
    """The back of his head: thin fair hair, a burnt neck, ears that stick out."""
    X, Y = F.X, F.Y
    x, y = rot(X, Y, c, deg)                                    # x: the way he faces
    F.part(limb(x, y, (-12, 0), (-34, 2), 9.0, 10.5), E.rc("burn", 0.40), ("burn",), k=0.4, bev=6, clip=x > -23)                    # the neck
    for s in (-1, 1):
        F.part(E.sd_ell(x, y, (-4, s * 17.5), 5.6, 5.0), E.rc("burn", 0.75), ("burn", "skin"), k=0.5)
        F.ink(np.abs(E.sd_ell(x, y, (-4, s * 17.5), 3.2, 2.7)) - 0.6, E.rc("burn", 0.0), 0.9)
    F.part(np.hypot(x / 1.04, y) - 16.5, E.rc("wood", 0.64 + 0.18 * np.cos(np.arctan2(y, x + 3) * 17)), ("wood",), k=0.5, bev=7)
    F.part(E.sd_ell(x, y, (-9, 0), 4.6, 5.4) + 1.2 * np.cos(np.arctan2(y, x + 3) * 7), E.rc("burn", 0.95), ("burn", "skin"), out=0, k=0.4)   # the bald place


def face(F, c, mood_, deg=0):
    """He has looked round. mood_: "look", "alarm", "float"."""
    X, Y = F.X, F.Y
    x, y = rot(X, Y, c, deg)                                    # y down his face, chin at +18
    F.part(limb(x, y, (8, 4), (34, 0), 9.5, 11), E.rc("burn", 0.40), ("burn",), k=0.4, bev=6, clip=x < 23)
    for s in (-1, 1):
        F.part(E.sd_ell(x, y, (s * 17.0, -1), 4.4, 5.8), E.rc("burn", 0.75), ("burn", "skin"), k=0.5)
        F.ink(np.abs(E.sd_ell(x, y, (s * 17.2, -1), 2.2, 3.2)) - 0.55, E.rc("burn", 0.0), 0.9)
    jaw = blend(E.sd_ell(x, y, (0, -3), 16.0, 15.5), E.sd_ell(x, y, (0, 9 + 2 * (mood_ == "alarm")), 11.0, 11.0), 4)
    hot = E.smooth(-0.2, 0.2, (S.noise(X, Y, 9, 97) - 0.45) + 0.02 * (y - 2))
    F.part(jaw, E.rc("skin", 0.72) * (1 - 0.0 * hot[..., None]), ("skin", "burn"), k=0.42, bev=8)
    for s in (-1, 1):                                            # burnt cheeks
        F.ink(E.sd_ell(x, y, (s * 9.6, 5.5), 5.0, 3.8), E.rc("burn", 0.80), 1, ("burn", "skin"))
    fringe = np.maximum(jaw + 0.0, y + 11.5 + 1.8 * np.cos(x * 1.25))
    F.part(fringe, E.rc("wood", 0.68 + 0.16 * np.cos(x * 1.9)), ("wood",), out=0.7, k=0.4, bev=4)
    big = 1.35 if mood_ == "alarm" else 1.0
    for s in (-1, 1):
        ex, ey = s * 6.6, -3.2
        F.part(E.sd_ell(x, y, (ex, ey), 5.0 * min(big, 1.16), 4.6 * big), (1, 1, 1), ("wall",), k=0.12, out=1.0)
        lk = dict(look=(1.8, -1.4), alarm=(0.8, -2.4), float=(0, 1.6))[mood_]
        F.ink(np.hypot(x - ex - lk[0], y - ey - lk[1]) - (1.9 if mood_ == "alarm" else 2.3), INK, 1)
        F.ink(np.hypot(x - ex - lk[0] + 0.8, y - ey - lk[1] + 0.9) - 0.6, (1, 1, 1), 1)
        lift = dict(look=2.4, alarm=1.4, float=3.4)[mood_]                                # inner ends up: worry
        by = -10.2 - 2.6 * (mood_ == "alarm")
        F.ink(E.sd_seg(x, y, (s * 11.0, by + lift), (s * 3.4, by - lift * 0.5)) - 1.15, E.rc("wood", 0.12), 1, ("wood",))
        if mood_ == "float":
            F.ink(np.maximum(E.sd_ell(x, y, (ex, ey), 5.0, 4.6), y - ey + 1.0), E.rc("skin", 0.5), 1, ("skin",))
            F.ink(np.abs(y - ey + 0.8) - 0.6 + 99 * (np.abs(x - ex) > 5), INK, 1)
    nose = union(limb(x, y, (0, -2), (0, 4.5), 2.6, 4.6), np.hypot(np.abs(x) - 3.4, y - 5.2) - 2.6)
    F.part(nose, E.rc("skin", 0.66), ("skin",), k=0.45, out=0.8)
    F.part(union(limb(x, y, (0, -1.5), (0, 4.0), 2.6, 4.0)), (1.0, 1.0, 1.0), ("wall",), k=0.22, out=0.0)             # zinc, a lot of it
    if mood_ == "alarm":
        F.part(E.sd_ell(x, y, (0, 14.2), 5.4, 4.8), E.rc("red", 0.0), ("red",), out=0.9, k=0)
        F.ink(np.maximum(E.sd_ell(x, y, (0, 14.2), 4.6, 4.0), y - 12.2), (1, 1, 1), 1, ("wall",))
        F.ink(E.sd_ell(x, y, (0, 17.0), 3.2, 1.6), E.rc("burn", 0.3), 1, ("burn",))
    elif mood_ == "look":
        F.ink(np.abs(y - 13.2 + 1.8 * np.cos((x - 1) * 0.42) - 0.8) - 0.75 + 99 * (np.abs(x - 1) > 5.2), E.rc("skin", 0.0), 1)
    else:
        F.ink(np.abs(y - 13.4 + 0.9 * np.sin(x * 1.1)) - 0.8 + 99 * (np.abs(x) > 6), E.rc("skin", 0.0), 1)


def floyds(t):
    """His head, arms and book: four pictures of them."""
    win = E.mwin(22, 540, 164, 640)
    F = Fig(t, win)
    arms(F, "read")
    book(F, (55, 733), 90)
    head_back(F, (HEAD[0] + 3, HEAD[1]), 180)
    hat(F, (HEAD[0] - 11, HEAD[1] - 0.5), 20, 19.5)
    F.sprite("read")
    F = Fig(t, win)
    arms(F, "look")
    book(F, (54, 733), 90)
    face(F, (HEAD[0] + 1, HEAD[1] - 3), "look", -14)
    hat(F, (HEAD[0] - 3, HEAD[1] - 25), -30, 16)
    F.sprite("look")
    F = Fig(t, win)
    book(F, (42, 742), 70)
    arms(F, "alarm")
    face(F, (HEAD[0] + 1, HEAD[1] - 3), "alarm", -8)
    F.sprite("alarm")
    F = Fig(t, win)
    arms(F, "float")
    face(F, (HEAD[0] + 1, HEAD[1] - 3), "float", -6)
    c = (HEAD[0] - 4, HEAD[1] - 21)                              # and a bit of weed on his head
    for k, e in enumerate(((-16, 2), (-9, 12), (13, 3), (18, 14))):
        F.part(limb(F.X, F.Y, c, (c[0] + e[0], c[1] + e[1]), 3.2, 1.4), E.rc("green", 0.3 + 0.2 * k), ("green",), out=0.8, k=0.4)
    F.sprite("float")
    F = Fig(t, E.mwin(40, 540, 120, 610))
    hat(F, (84, 690), 10, 21)
    F.sprite("hat")


# --------------------------------------------------------------------------- the other sprites ----
def crew(t):
    for k, (sx, sy) in enumerate(((-27, -27), (27, -27), (-27, 27), (27, 27))):               # the castle's towers
        c = (t.castle[0] + sx, t.castle[1] + sy)
        F = Fig(t, E.mwin(c[0] - 16, c[1] / 1.2 - 16, c[0] + 36, c[1] / 1.2 + 30))
        F.cast(lambda X, Y: np.hypot(X - c[0], Y - c[1]) - 12, 22)
        tower(F, c, 13.5, 0.84)
        F.sprite("tower%d" % k)
    c = (t.castle[0] - 27, t.castle[1] + 27)                                          # the bucket, over the third
    F = Fig(t, E.mwin(c[0] - 24, c[1] / 1.2 - 30, c[0] + 30, c[1] / 1.2 + 30))
    X, Y = F.X, F.Y
    b = (c[0] - 3, c[1] - 6)
    F.part(np.abs(np.hypot(X - b[0] - 12, Y - b[1] + 9) - 13) - 1.1 + 99 * (Y - b[1] + 9 > (X - b[0] - 12) * 0.9 + 6), E.rc("wall", 0.9), ("wall",), out=0.8)
    F.part(np.hypot(X - b[0], Y - b[1]) - 16.5, E.rc("blue", 0.62), ("blue",), k=0.6, bev=4)
    F.part(np.hypot(X - b[0] - 0.5, Y - b[1] - 0.5) - 13, E.rc("blue", 0.80), ("blue",), k=0.5, bev=3, out=0.7)
    F.part(star(X, Y, b, 9.5, -TAU / 4, 0.5), E.rc("yellow", 0.7), ("yellow",), k=0.3, out=0.7)
    F.sprite("bucket")
    for k in (0, 1):                                                                   # the flag on the keep
        F = Fig(t, E.bwin([(170, 344)], 40))
        X, Y = F.X, F.Y
        c = t.castle
        w = lambda x_: 2.4 * np.sin((x_ - c[0]) / 5.0 + 2.4 * k) * np.clip((x_ - c[0]) / 12, 0, 1)      # noqa: E731
        fl = lambda X_, Y_: np.maximum(np.abs(X_ - c[0] - 18) - 18, np.abs(Y_ - c[1] + 2 - w(X_)) - 10.5 + 0.27 * np.maximum(X_ - c[0], 0))        # noqa: E731
        F.lay(E.aa(fl(X - 9, Y - 9)), E.rc("shade", 0.1), ("shade", "sand"))
        F.part(fl(X, Y), E.rc("yellow", 0.62 + 0.18 * np.sin((X - c[0]) / 5.0 + 1.5 + 2.4 * k)), ("yellow",), k=0.4, bev=2)
        F.part(np.hypot(X - c[0] - 12, Y - c[1] + 2 - w(X)) - 4.6, E.rc("blue", 0.5), ("blue",), out=0, k=0.2)
        F.part(np.hypot(X - c[0], Y - c[1] + 1) - 2.6, E.rc("wood", 0.9), ("wood",), k=0.5)
        F.sprite("flag%d" % k)
    for k in (0, 1):                                                                   # the crab, with one of Floyd's sandals
        F = Fig(t, E.mwin(120, 250, 196, 316))
        X, Y = F.X, F.Y
        c = (158.0, 344.0)
        F.cast(lambda X_, Y_: E.sd_ell(X_, Y_, c, 13, 9), 5)
        for s in (-1, 1):
            for j in range(4):
                g = 2.4 * (1 if (j + k) % 2 else -1)
                a = (c[0] + s * 9, c[1] - 1 + j * 3.4)
                m = (c[0] + s * (17 + j % 2), c[1] - 5 + j * 5.0 + g)
                F.part(union(limb(X, Y, a, m, 1.7, 1.4), limb(X, Y, m, (m[0] + s * 4, m[1] + 6), 1.3, 0.5)), E.rc("red", 0.60), ("red",), out=0.8, k=0.4, bev=2)
        F.part(E.sd_ell(X, Y, c, 13, 9.2), E.rc("red", 0.72), ("red",), k=0.55, bev=6)
        F.ink(np.abs(E.sd_ell(X, Y, (c[0], c[1] - 6), 9, 4)) - 0.6 + 99 * (Y < c[1] - 6), E.rc("red", 0.1), 0.8)
        for s in (-1, 1):
            F.part(limb(X, Y, (c[0] + s * 4, c[1] - 7), (c[0] + s * 4.6, c[1] - 12), 1.2, 1.2), E.rc("red", 0.7), ("red",), out=0.7)
            F.part(np.hypot(X - c[0] - s * 4.8, Y - c[1] + 13) - 2.9, (1, 1, 1), ("wall",), out=0.8, k=0.1)
            F.ink(np.hypot(X - c[0] - s * 4.8 - 1.2, Y - c[1] + 13.4) - 1.3)
            F.part(limb(X, Y, (c[0] + s * 10, c[1] - 6), (c[0] + s * 13, c[1] - 16), 2.6, 2.4), E.rc("red", 0.65), ("red",), k=0.4)
        x, y = rot(X, Y, (c[0], c[1] - 31), 78 + 6 * k)                                 # the sandal, over its head
        F.part(blend(E.sd_ell(x, y, (7, 0), 9, 7), E.sd_ell(x, y, (-8, 0), 7, 5.6), 5), E.rc("teal", 0.55), ("teal",), k=0.4)
        F.part(np.maximum(blend(E.sd_ell(x, y, (7, 0), 9, 7), E.sd_ell(x, y, (-8, 0), 7, 5.6), 5) + 1.8, -9), E.rc("wood", 0.86), ("wood",), k=0.2, out=0.5)
        F.part(union(limb(x, y, (11, 0), (2, 6), 1.5, 1.5), limb(x, y, (11, 0), (2, -6), 1.5, 1.5)), E.rc("teal", 0.8), ("teal",), out=0.7)
        for s in (-1, 1):
            q = np.hypot(X - c[0] - s * 12.0, Y - c[1] + 20) - 5.6
            F.part(np.maximum(q, -(np.hypot(X - c[0] - s * 9.0, Y - c[1] + 24) - 3.0)), E.rc("red", 0.85), ("red",), k=0.5)
        F.sprite("crab%d" % k)
    surfers(t)
    for k in (0, 1):                                                                   # a gull on the wing, and its shadow far below
        F = Fig(t, E.mwin(20, 60, 90, 120))
        X, Y = F.X, F.Y
        c = (54.0, 104.0)
        gull(F, c, 24, k)
        F.sprite("gull%d" % k)
        F = Fig(t, E.mwin(20, 60, 90, 120))
        G = Fig(t, E.mwin(20, 60, 90, 120))
        gull(G, c, 24, k)
        F.lay(G.a, E.rc("shade", 0.2), ("shade",))
        F.sprite("gullshadow%d" % k)
    for k in range(3):                                                                 # a wave on the castle's wall: it goes up white
        F = Fig(t, E.mwin(100, 268, 246, 366))
        X, Y = F.X, F.Y
        rng = np.random.default_rng(40 + k)
        c = t.castle
        mass, drops = np.full(X.shape, 99.0), np.full(X.shape, 99.0)
        for j in range(30):
            a = math.pi * (0.94 + 1.12 * (j + 0.5) / 30)
            if 1.66 < a / math.pi < 1.90:                                              # where it has got in
                continue
            r = rng.uniform(40, 47)
            mass = np.minimum(mass, np.hypot(X - c[0] - r * math.cos(a), Y - c[1] - r * math.sin(a)) - rng.uniform(4.5, 8.5) * (0.75, 1.0, 0.7)[k])
        for j in range(16 + 10 * k):
            a = rng.uniform(math.pi * 0.98, math.pi * 2.02)
            r = rng.uniform(24 - 5 * k, 38) if j % 3 else rng.uniform(50, 56 + 4 * k)
            drops = np.minimum(drops, np.hypot(X - c[0] - r * math.cos(a), Y - c[1] - r * math.sin(a)) - rng.uniform(1.0, 3.0))
        F.part(mass, E.rc("wall", 0.96 + 0.08 * (S.noise(X, Y, 5, 98) - 0.5)), ("wall", "blue"), k=0.5, line=E.rc("blue", 0.66), out=1.0, bev=4)
        F.ink(np.maximum(np.abs(S.cells(X, Y, 9, 99)[0] - 0.45) - 0.05, mass + 2.5), E.rc("blue", 0.95), 0.8, ("wall", "blue"))
        F.part(drops, E.rc("wall", 1.0), ("wall", "blue"), k=0.3, line=E.rc("blue", 0.66), out=0.9, bev=3)
        F.sprite("spray%d" % k)
    c = (t.castle[0] + 27, t.castle[1] - 27)                                          # what is left of a tower the sea has been at
    F = Fig(t, E.mwin(c[0] - 18, c[1] / 1.2 - 18, c[0] + 30, c[1] / 1.2 + 24))
    X, Y = F.X, F.Y
    m = lambda X_, Y_: np.maximum(np.hypot(X_ - c[0], Y_ - c[1]) - 14 + 5 * (S.noise(X_, Y_, 7, 55) - 0.5), 9 - np.hypot(X_ - c[0] - 13, Y_ - c[1] + 13) + 3 * (S.noise(X_, Y_, 4, 56) - 0.5))      # noqa: E731
    F.cast(m, 6)
    F.part(m(X, Y), E.rc("sand", 0.42 + 0.2 * (S.noise(X, Y, 5, 57) - 0.5)), ("sand",), k=0.8, bev=8)
    F.part(np.maximum(np.abs(np.hypot(X - c[0], Y - c[1]) - 8) - 3, X - c[0] + (Y - c[1]) * -0.6 + 2), E.rc("sand", 0.72), ("sand",), k=0.5, bev=2, out=0.8)
    F.sprite("slump")
    for name, mat, v in (("sandal", "teal", 0.6),):                                   # things that float off
        F = Fig(t, E.mwin(40, 440, 80, 480))
        x, y = rot(F.X, F.Y, (60, 552), 60)
        d = blend(E.sd_ell(x, y, (7, 0), 9, 7), E.sd_ell(x, y, (-8, 0), 7, 5.6), 5)
        F.part(d, E.rc("teal", 0.55), ("teal",))
        F.part(d + 1.8, E.rc("wood", 0.86), ("wood",), k=0.2, out=0.5)
        F.part(union(limb(x, y, (11, 0), (2, 6), 1.5, 1.5), limb(x, y, (11, 0), (2, -6), 1.5, 1.5)), E.rc("teal", 0.85), ("teal",), out=0.7)
        F.sprite(name)
    F = Fig(t, E.mwin(40, 440, 90, 480))
    book(F, (64, 552), 25)
    F.sprite("book")


def gull(F, c, L, k, deg=20):
    X, Y = F.X, F.Y
    x, y = rot(X, Y, c, deg)
    for s in (-1, 1):
        m, e = (2 - 2 * k, s * L * 0.48), (10 + 3 * k, s * (L - 3 * k))
        w = union(limb(x, y, (0, 0), m, 4.6, 4.2), limb(x, y, m, e, 4.2, 1.2))
        F.part(w, E.rc("wall", 0.55), ("wall",), k=0.5, bev=3)
        F.part(limb(x, y, (m[0] + (e[0] - m[0]) * 0.6, m[1] + (e[1] - m[1]) * 0.6), e, 2.6, 1.2), E.rc("wall", 0.02), ("wall",), out=0)
    F.part(np.maximum(limb(x, y, (4, 0), (17, 0), 3.4, 5.0), x - 16), (1, 1, 1), ("wall",), k=0.3)
    F.part(E.sd_ell(x, y, (-1, 0), 11, 5.4), (1, 1, 1), ("wall",), k=0.4)
    F.part(limb(x, y, (-14, 0), (-20, 0), 1.8, 0.8), E.rc("yellow", 0.5), ("yellow",), out=0.8)
    F.part(np.hypot(x + 11.5, y) - 4.6, (1, 1, 1), ("wall",), k=0.4)
    for s in (-1, 1):
        F.ink(np.hypot(x + 13, y - s * 2.6) - 0.8)


SURF = [("a", "yellow", "red", 0), ("b", "red", "blue", 1), ("c", "teal", "yellow", 2)]


def surfers(t):
    """From straight above: a board, a crouch, arms out. The third always falls off."""
    def one(name, col, trunk, deg, lean, fall=0):
        F = Fig(t, E.mwin(50, 74, 140, 146))
        X, Y = F.X, F.Y
        c = (95.0, 132.0)
        x, y = rot(X, Y, c, deg)
        if fall < 2:
            b = np.maximum(np.abs(y) - 7.2 * np.sqrt(np.clip(1 - (np.clip(x + 1, -28, 28) / 28) ** 2, 0, 1)), np.abs(x + 1) - 28)
            F.part(b, E.rc(col, 0.75), (col,), k=0.5, bev=3)
            F.ink(np.maximum(np.abs(y) - 0.7, b + 2), (1, 1, 1), 1, ("wall",))
            F.ink(np.maximum(np.abs(np.abs(x + 1) - 17) - 1.4, b + 1.2), (1, 1, 1), 1, ("wall",))
        else:
            z, w = rot(X, Y, (c[0] - 26, c[1] - 6), deg + 50)
            b = np.maximum(np.abs(w) - 7.2 * np.sqrt(np.clip(1 - (np.clip(z + 1, -28, 28) / 28) ** 2, 0, 1)), np.abs(z + 1) - 28)
            F.part(b, E.rc("wall", 0.92), ("wall",), k=0.4, bev=3)                          # its underside, and its fins
            for s in (-1, 1):
                F.part(limb(z, w, (17, s * 2.5), (22, s * 3.5), 1.2, 0.7), E.rc(col, 0.4), (col,), out=0.5)
            F.part(limb(z, w, (22, 0), (26, 0), 1.2, 0.7), E.rc(col, 0.4), (col,), out=0.5)
        off = (0, 0) if not fall else ((3, 9), (8, 14))[fall - 1]
        x, y = x - off[0], y - off[1]
        if fall == 1:
            x, y = rot(x, y, (0, 0), 50)
        if fall < 2:
            for a, b_, r in (((-3, 0), (-12, 2 + lean), 2.9), ((4, 0), (12, -1 + lean), 2.9)):
                F.part(limb(x, y, a, b_, 3.4, 2.4), E.rc("skin", 0.45), ("skin",), k=0.4, bev=3)
            F.part(E.sd_ell(x, y, (0, 0), 7, 5.2), E.rc(trunk, 0.5), (trunk,), k=0.4)
            for a, b_ in (((-5, -4), (-15, -11)), ((5, -4), (16, -8 + 9 * (fall == 1)))):
                F.part(limb(x, y, a, b_, 2.6, 1.9), E.rc("skin", 0.42), ("skin",), k=0.4, bev=3)
            F.part(E.sd_ell(x, y, (0, -4), 8.4, 4.6), E.rc("skin", 0.45), ("skin",), k=0.4)
            F.part(np.hypot(x - 1, y + 5) - 4.7, E.rc("wood", 0.72 if name != "b" else 0.15), ("wood",), k=0.5)
        else:                                                                          # feet up, and a splash
            rng = np.random.default_rng(6)
            A = [(TAU * q / 15, rng.uniform(11, 15), rng.uniform(3.5, 6.5)) for q in range(15)] + [(rng.uniform(0, TAU), rng.uniform(20, 27), rng.uniform(1, 2.8)) for _ in range(14)]
            d = np.min([np.hypot(x - r * math.cos(a) * 1.2, y - r * math.sin(a)) - w for a, r, w in A], 0)
            F.part(d, E.rc("wall", 0.96), ("wall", "blue"), k=0.4, line=E.rc("blue", 0.7), out=0.8)
            for s in (-1, 1):
                F.part(limb(x, y, (s * 3, 4), (s * 7, -11), 3.4, 2.8), E.rc("skin", 0.5), ("skin",), k=0.4)
                F.part(E.sd_ell(x, y, (s * 8, -15), 3.4, 5.4), E.rc("skin", 0.8), ("skin",), k=0.4)
        F.sprite(name)
    one("surf_a", "yellow", "red", 28, 0)
    one("surf_b", "red", "blue", -24, 1)
    one("surf_c0", "teal", "yellow", 12, 0)
    one("surf_c1", "teal", "yellow", 30, 0, 1)
    one("surf_c2", "teal", "yellow", 30, 0, 2)
# ---------------------------------------------------------------------------------- the dry end ----
def rug(t):
    """A tartan rug, and on it a transistor television: display 2."""
    F = Fig(t, E.mwin(56, 390, 264, 506))
    X, Y = F.X, F.Y
    c = P(161, 460)
    lay = lambda X_, Y_: rbox(rot(X_, Y_, c, 2.4)[0], rot(X_, Y_, c, 2.4)[1] + 0.8 * np.sin(X_ / 14), 92, 41, 2)             # noqa: E731
    low = (Y > 425 * 1.2)
    F.cast(lambda X_, Y_: np.maximum(lay(X_, Y_), 425.5 * 1.2 - Y_), 3)
    x, y = rot(X, Y, c, 2.4)
    n = 0.5 + 0.16 * ((np.floor(x) + np.floor(y)) % 2)
    a, b = (x / 24) % 1, (y / 24) % 1
    col = np.where(((a < 0.42) ^ (b < 0.42))[..., None], E.rc("red", 0.40 * n * 2), np.where(((a < 0.42) & (b < 0.42))[..., None], E.rc("red", 0.0), E.rc("red", 0.62 * n * 2)))
    col = np.where((np.abs(a - 0.71) < 0.028)[..., None] | (np.abs(b - 0.71) < 0.028)[..., None], E.rc("yellow", 0.6), col)
    F.part(np.maximum(lay(X, Y), 425.5 * 1.2 - Y), col, ("red", "yellow"), k=0.25, bev=2)
    x0, x1, y0, y1 = 88, 246, 432 * 1.2, 491 * 1.2
    box = lambda X_, Y_: rbox(X_ - (x0 + x1) / 2, Y_ - (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 7)                    # noqa: E731
    F.cast(lambda X_, Y_: np.maximum(box(X_, Y_), 432 * 1.2 - Y_), 13)
    F.part(box(X, Y), E.rc("case", 0.62 + 0.10 * np.cos(Y * 0.9 + 2 * S.noise(X, Y, 30, 6))), ("case",), k=0.5, bev=4)
    F.part(box(X, Y) + 3.2, E.rc("cloth", 0.95), ("cloth", "wall"), k=0.2, bev=2, out=0.7)
    F.part(rbox(X - 160, Y - 462 * 1.2, 67.5, 31.5, 4), E.rc("ink", 1.0), ("ink", "case"), k=0.0, out=0.8)
    for k, yy in enumerate((444, 460)):                                                 # two dials
        F.part(np.hypot(X - 236, Y - yy * 1.2) - 6.0, E.rc("wall", 0.72), ("wall",), k=0.6, bev=3)
        an = 0.8 + 1.7 * k
        F.ink(limb(X, Y, (236, yy * 1.2), (236 + 4.5 * math.cos(an), yy * 1.2 + 4.5 * math.sin(an)), 0.8, 0.8))
    for k in range(5):
        F.ink(np.maximum(np.abs(Y - (471 + 3 * k) * 1.2) - 0.8, np.abs(X - 236) - 5.0), E.rc("ink", 1), 0.9)
    F.plate()
    F = Fig(t, E.mwin(150, 392, 290, 436))                                             # the aerial, up and out over the sand
    a, b, c_ = P(196, 432), P(232, 410), P(170, 408)
    for e in (b, c_):
        F.cast(lambda X_, Y_, e=e: np.maximum(limb(X_ - 4, Y_ - 4, a, e, 0.8, 0.5), Y_ - 431 * 1.2), 1)
    for e in (b, c_):
        F.part(limb(F.X, F.Y, a, e, 1.1, 0.7), E.rc("wall", 0.95), ("wall",), out=0.9)
        F.part(np.hypot(F.X - e[0], F.Y - e[1]) - 2.0, E.rc("red", 0.8), ("red",), out=0.9)
    F.part(rbox(F.X - 196, F.Y - 433 * 1.2, 10, 4, 2), E.rc("wall", 0.3), ("wall",))
    F.plate()


def slings(t):
    """Left, a windbreak round nobody; right, a deck chair. Both throw a ball back."""
    F = Fig(t, E.mwin(44, 440, 130, 530))
    X, Y = F.X, F.Y
    Q = [P(69, 456), P(67, 486), P(89, 504)]
    F.cast(lambda X_, Y_: E.sd_pline(X_, Y_, Q) - 1.6, 17)
    d, s = E.pline_st(X, Y, Q)
    st = np.floor(s / 7.5) % 3
    c = np.where((st == 0)[..., None], E.rc("blue", 0.55), np.where((st == 1)[..., None], np.float32(1.0), E.rc("yellow", 0.55)))
    F.part(d - 3.2, c, ("blue", "wall", "yellow"), k=0.35, bev=3)
    F.ink(d - 0.45, E.rc("wall", 0.4), 0.5)
    for q in Q:
        F.part(np.hypot(X - q[0], Y - q[1]) - 4.4, E.rc("wood", 0.85), ("wood",), k=0.6)
        F.ink(np.hypot(X - q[0], Y - q[1]) - 1.4, E.rc("wood", 0.15))
    F.plate()
    F = Fig(t, E.mwin(218, 436, 316, 548))
    X, Y = F.X, F.Y
    c = P(265, 478)
    sh = lambda X_, Y_: rbox(*rot(X_, Y_, c, 24), 14.5, 24, 2)                            # noqa: E731
    F.cast(sh, 13)
    x, y = rot(X, Y, c, 24)
    for s in (-1, 1):
        F.part(limb(x, y, (s * 14.5, -25), (s * 14.5, 25), 2.2, 2.2), E.rc("wood", 0.78), ("wood",), k=0.5, bev=2)
    for yy in (-25, 24):
        F.part(limb(x, y, (-15.5, yy), (15.5, yy), 2.3, 2.3), E.rc("wood", 0.86), ("wood",), k=0.5, bev=2)
    sag = 0.28 * np.sin((y + 26) / 52 * math.pi * 1.6 + 0.6)
    st = np.floor((x + 14) / 5.6) % 2
    cv = np.where((st > 0)[..., None], np.clip(E.rc("red", 0.62) * (1 + sag)[..., None], 0, 1), np.clip(E.rc("wall", 0.92) * (1 + 0.5 * sag)[..., None], 0, 1))
    F.part(rbox(x, y, 12.6, 22, 1), cv, ("red", "wall"), k=0.2, bev=2)
    F.part(rbox(x, y + 14.5, 9, 5.5, 3), E.rc("blue", 0.7), ("blue",), k=0.5)                # a cushion
    F.plate()


def banks(t):
    """The sides of the beach: driftwood where it is wet, dune where it is dry."""
    log(t, [(4, 196), (9, 222), (5, 236)], 6, 5, 2, 8)
    log(t, [(314, 224), (308, 262), (313, 300)], 6, 5, 4, 10)
    log(t, [(316, 296), (311, 326), (316, 362)], 4.6, 5.6, 7, 9)
    log(t, [(2, 322), (4, 360), (1, 400)], 5, 4, 5, 6)
    F = Fig(t, E.mwin(270, 356, 320, 640))                                              # the dune: a long soft bank with a cut edge
    X, Y = F.X, F.Y
    pts = [P(*p) for p in ((322, 352), (312, 372), (308, 420), (315, 452), (313, 500), (304, 540), (290, 580), (278, 622), (266, 646), (330, 660))]
    f = lambda X_, Y_: E.sd_poly(X_, Y_, pts) + 3 * (S.noise(X_, Y_, 12, 33) - 0.5) + 2 * (S.noise(X_, Y_, 5, 34) - 0.5)     # noqa: E731
    F.part(f(X, Y), E.rc("sand", 0.86 + 0.22 * (S.noise(X, Y, 14, 35) - 0.5) + 0.14 * (S.noise(X, Y, 2, 36) - 0.5)), ("sand",), k=-0.45, bev=7, out=1.0, line=E.rc("sand", 0.0))
    F.ink(np.abs(f(X, Y) + 1.2) - 0.9, E.rc("sand", 1.0), 1)
    F.plate()
    grass(t, [(315, 386, 12, 15), (316, 436, 10, 13), (313, 520, 13, 16), (316, 566, 9, 12), (306, 604, 13, 17), (3, 566, 9, 12), (2, 612, 10, 13)])
    log(t, [(36, 456), (33, 498), (56, 523), (92, 535)], 4.4, 4.0, 3, 9)                  # the rails down to his feet
    log(t, [(272, 517), (254, 528), (230, 534)], 4.6, 4.0, 6, 8)


def coolbox(t):
    """Upside down, lid off: a scoop."""
    F = Fig(t, E.mwin(262, 410, 320, 490))
    X, Y = F.X, F.Y
    c = P(299, 440)
    sh = lambda X_, Y_: rbox(*rot(X_, Y_, c, -16), 17, 15, 3)                             # noqa: E731
    F.cast(sh, 12)
    x, y = rot(X, Y, c, -16)
    F.part(sh(X, Y), E.rc("blue", 0.58), ("blue",), k=0.5, bev=4)
    F.part(rbox(x, y, 13.5, 11.5, 2), (1, 1, 1), ("wall",), k=0.2, out=0.7)
    F.part(rbox(x, y, 11, 9, 2), E.rc("ink", 1.0), ("ink", "blue"), k=0, out=0.5)
    F.ink(np.maximum(rbox(x, y, 11, 9, 2), -(x + y * 0.8) + 4), E.rc("blue", 0.1), 1, ("ink", "blue"))
    F.plate()


def apron(t):
    """What Floyd brought, on the towel beside him, and who has come for it."""
    F = Fig(t, E.mwin(216, 556, 320, 640))
    X, Y = F.X, F.Y
    a = (238, 724)                                                                     # his lunch: a sandwich in paper
    x, y = rot(X, Y, a, 14)
    F.lay(E.aa(rbox(x - 4, y - 4, 16, 13, 1)) * 0.5, (0.10, 0.12, 0.32))
    F.part(rbox(x, y, 16, 12.5, 0.5) + 1.0 * np.sin(x * 0.7 + y), E.rc("cloth", 0.95 - 0.12 * (np.sin(x * 0.35 + y * 0.6) > 0.4)), ("cloth",), k=0.2)
    tri = E.sd_poly(x, y, [(-11, 8), (11, 8), (0, -9)])
    F.part(tri, E.rc("wood", 0.9), ("wood",), k=0.4, bev=2)
    F.part(np.maximum(np.abs(y - 6.0 - 0.8 * np.sin(x * 1.2)) - 1.5, np.abs(x) - 10), E.rc("green", 0.9), ("green",), out=0.5)
    F.ink(np.maximum(np.abs(y - 8.0) - 0.8, np.abs(x) - 9), E.rc("red", 0.8), 1, ("red",))
    for sx, dg in ((0, 74), (1, 96)):                                                  # one sandal, and where the other was
        if sx:
            continue
        x, y = rot(X, Y, (246, 694), dg)
        d = blend(E.sd_ell(x, y, (7, 0), 9, 7), E.sd_ell(x, y, (-8, 0), 7, 5.6), 5)
        F.lay(E.aa(blend(E.sd_ell(x - 3, y + 4, (7, 0), 9, 7), E.sd_ell(x - 3, y + 4, (-8, 0), 7, 5.6), 5)) * 0.5, (0.1, 0.12, 0.32))
        F.part(d, E.rc("teal", 0.55), ("teal",), k=0.4)
        F.part(d + 1.8, E.rc("wood", 0.86), ("wood",), k=0.2, out=0.5)
        F.part(union(limb(x, y, (11, 0), (2, 6), 1.5, 1.5), limb(x, y, (11, 0), (2, -6), 1.5, 1.5)), E.rc("teal", 0.85), ("teal",), out=0.7)
    F.plate()
    F = Fig(t, E.mwin(236, 560, 320, 640))                                              # a gull, standing, considering it
    X, Y = F.X, F.Y
    c = (283, 712)
    F.cast(lambda X_, Y_: E.sd_ell(*rot(X_, Y_, c, 18), (4, 0), 17, 7.5), 9)
    x, y = rot(X, Y, c, 18)
    for s in (-1, 1):
        F.part(limb(x, y, (0, s * 5), (-3, s * 9), 1, 0.8), E.rc("yellow", 0.4), ("yellow",), out=0.6)
    F.part(E.sd_ell(x, y, (4, 0), 16, 8), (1, 1, 1), ("wall",), k=0.4)
    F.part(np.maximum(E.sd_ell(x, y, (7, 0), 16, 7.4), 0 - x - 3 + 0.10 * y * y * 0), E.rc("wall", 0.52), ("wall",), k=0.5, bev=5, out=0.7)
    for s in (-1, 1):
        F.part(limb(x, y, (15, s * 3.4), (27, s * 1.2), 2.4, 0.9), E.rc("wall", 0.05), ("wall",), out=0.7)
    F.ink(np.abs(y) - 0.5 + 99 * ((x < 0) | (x > 17)), E.rc("wall", 0.1), 0.8)
    F.part(limb(x, y, (-17, 1), (-25, 3), 2.2, 1.0), E.rc("yellow", 0.55), ("yellow",), out=0.8)
    F.part(E.sd_ell(x, y, (-12, 0), 7.2, 6.2), (1, 1, 1), ("wall",), k=0.4)
    for s in (-1, 1):
        F.part(np.hypot(x + 14.5, y - s * 3.5) - 1.6, E.rc("yellow", 0.9), ("yellow",), out=0.4)
        F.ink(np.hypot(x + 14.8, y - s * 3.5) - 0.8)
    F.plate()


def title(t):
    """HIGH TIDE, written in the sand with a finger. The sea will have it."""
    F = Fig(t, E.mwin(90, 496, 232, 526))
    m = E.scale_mask(E.text_mask("HIGH TIDE", E.F5, 1), 4, 4)
    h, w = m.shape
    d = np.zeros(F.X.shape, bool)
    y0, x0 = 8, (F.X.shape[1] - w) // 2
    d[y0:y0 + h, x0:x0 + w] = m
    lip = np.roll(np.roll(d, 2, 0), 2, 1) & ~d
    F.lay(lip * 1.0, E.rc("lip", 0), ("lip",))
    F.lay(d * 1.0, E.rc("shade", 0.0), ("shade",))
    F.plate()


def fan_d(X, Y, c, r, deg):
    """A scallop, fanned out from its hinge at the foot."""
    x, y = rot(X, Y, c, deg)
    y = y - r * 0.95
    q, th = np.hypot(x, y), np.arctan2(x, -y)
    d = np.maximum(q - r * 1.72 - 0.7 * np.cos(th * 9), (np.abs(th) - 1.12) * q * 0.9)
    return np.minimum(d, rbox(x, y + 0.6, r * 0.42, 1.8, 0.6)), th, q


def fan(t, w, c, r, deg, i):
    d, th, q = fan_d(E.XW[w], E.YW[w], c, r, deg)
    rib = (np.abs(((th * 9 / TAU) % 1) - 0.5) * TAU / 9 * q < 0.62) & (q > r * 0.55)
    t.label(w, (d < 0.2) & ~rib, i)


def lamps(t):
    """Shells that glow, painted stones, eyes in the pools."""
    gold, rose, sea, white = (255, 236, 110), (255, 140, 130), (120, 255, 226), (255, 255, 235)

    def put(name, spots, on, off, pattern, ms=160):
        i = t.lamprun(name, len(spots), on, off, pattern, ms)
        for k, (x, y, r, deg) in enumerate(spots):
            c = P(x, y)
            F = Fig(t, E.bwin([(x, y)], r + 8))
            F.cast(lambda X, Y: fan_d(X, Y, c, r, deg)[0] - 1.4, 3)
            F.part(fan_d(F.X, F.Y, c, r, deg)[0] - 0.8, E.rc("wood", 0.42), ("wood",))
            F.plate()
            w = E.wwin(x - r - 3, y - r - 3, x + r + 3, y + r + 3)
            fan(t, w, c, r, deg, i + k)
    put("shells", [(118 + 26 * k, 409 + (4, 1, 0, 1, 4)[k], 7.2, -24 + 12 * k) for k in range(5)], [gold] * 5, (186, 146, 104),
        [[1.0 if j <= f % 6 else 0.0 for j in range(5)] for f in range(6)], 220)
    i = t.lamprun("eyes", 3, [sea, white, rose], [(20, 120, 130), (60, 150, 150), (120, 70, 90)], [[max(0.0, math.cos(TAU * (f / 9 - k / 3))) for k in range(3)] for f in range(9)], 170)
    for k, (x, y, rx, ry) in enumerate(t.pools):
        w = E.wwin(x - rx - 2, y - ry, x + rx + 2, y + ry)
        q = E.sd_ell(E.XW[w], E.YW[w], P(x, y), rx - 2.6, ry - 2.4)
        dots = (np.abs(q) < 0.7) & (S.noise(E.XW[w], E.YW[w], 3.4, 7) > 0.42)
        ok = t.mat[::2, ::2][w] == t.mat_id(("teal",))
        t.label(w, dots & ok, i + k)
    i = t.lamprun("build", 4, [gold] * 4, [(150, 96, 60)] * 4, [[1.0 if k == f % 4 else 0.0 for k in range(4)] for f in range(4)], 260)
    for k, (sx, sy) in enumerate(((-27, -27), (27, -27), (-27, 27), (27, 27))):               # a ring in the sand where each tower goes
        x, y = t.castle[0] + sx, (t.castle[1] + sy) / 1.2
        w = E.wwin(x - 14, y - 12, x + 14, y + 12)
        q = np.hypot(E.XW[w] - x, E.YW[w] - y * 1.2)
        t.label(w, (np.abs(q - 9.5) < 1.2) & (np.abs(((np.arctan2(E.YW[w] - y * 1.2, E.XW[w] - x) * 10 / TAU) % 1) - 0.5) < 0.30), i + k)
    t.zone = "low"
    put("home", [(289, 514, 5.0, 0), (51, 500, 5.0, 0)], [(255, 120, 90)] * 2, (150, 84, 84), [[1, 0], [0, 1]], 420)
    st = [(312.4, 482), (311.4, 497), (310.4, 512), (309.4, 527)]
    i = t.lamprun("staff", 4, [(120, 255, 200), (120, 220, 255), (255, 240, 120), (255, 110, 90)], None, [[1.0, 0, 0, 0], [1.0, 1.0, 0, 0], [1.0, 1.0, 0.25, 0], [1.0, 1.0, 1.0, 0]], 380)
    F = Fig(t, E.mwin(276, 452, 320, 540))                                              # the tide staff: how high it is, wherever you look
    a, b = P(313, 474), P(309, 534)
    F.cast(lambda X, Y: limb(X, Y, a, b, 5.8, 5.8), 8)
    F.part(limb(F.X, F.Y, a, b, 6.2, 6.2), E.rc("wall", 1.0), ("wall",), k=0.35, bev=3)
    F.plate()
    for k, (x, y) in enumerate(st):
        w = E.wwin(x - 8, y - 7, x + 8, y + 7)
        q = np.hypot(E.XW[w] - x, E.YW[w] - y * 1.2)
        t.label(w, q < 4.4, i + 3 - k)
    b = [c for c in dict(COMMON)["burn"]]
    t.run("sore", 3, [[K.lerp(c, (255, 96, 70), 0.30 * max(0, math.sin(TAU * f / 16)) ** 3) for c in b] for f in range(16)], 110)
    t.zone = "top"
    i = t.lamprun("bulbs", 4, [(255, 246, 170)] * 4, [(190, 120, 60)] * 4, [[1.0 if (k + f) % 4 in (0, 1) else 0.0 for k in range(4)] for f in range(4)], 140)
    for k in range(16):
        x, y = 178 + 8 * k, 14
        w = E.wwin(x - 2, y - 1, x + 2, y + 2)
        t.label(w, np.ones(E.XW[w].shape, bool), i + k % 4)
    i = t.lamprun("lane", 4, [(255, 210, 60)] * 4, [(150, 110, 92)] * 4, [[1.0 if k == f else 0.35 if k == (f + 1) % 4 else 0 for k in range(4)] for f in range(4)], 170)
    for k in range(4):
        x, y = 182 + 26 * k, 129.6 - 1.45 * k
        w = E.wwin(x - 8, y - 9, x + 8, y + 9)
        u, v = E.XW[w] - x, np.abs(E.YW[w] - y * 1.2)
        t.label(w, (np.abs(u - v * 0.8 + 3) < 2.2) & (v < 7), i + 3 - k)
    t.zone = None


# ------------------------------------------------------------------------------------ displays ----
def dots_wave(f, big=False):
    d = K.dots()
    for x in range(64):
        y = 17 + 1.6 * math.sin(x / 5.0 - f * 1.3) + (0 if not big else -7 * math.exp(-((x - 40 + 8 * f) / 9.0) ** 2))
        for r in range(24):
            if r >= y:
                d[r, x] = 15 if r - y < 1 else 5 if (x + r) % 3 else 8
    return d


def displays(t):
    def score(a, b, n=1250000):
        d = K.dots()
        K.dot_text(d, 32, 1, format(n, ","), 15, E.F5, True)
        d[10, 2:62] = 5
        K.dot_text(d, 32, 13, a, 9, E.F3, True)
        for k in range(10):
            d[20:23, 7 + 5 * k:11 + 5 * k] = 15 if k < b else 3
        return d

    def two(a, b, va=15, vb=11, wv=False):
        d = dots_wave(3) if wv else K.dots()
        if wv:
            d[:, :] = np.where(d > 0, np.minimum(d, 6), 0)
        K.dot_text(d, 32, 2, a, va, E.F5, True)
        K.dot_text(d, 32, 13, b, vb, E.F5 if len(b) < 11 else E.F3, True)
        return d
    lo = [score("BALL 1  X2", 3), two("INCOMING", "WAVE", 15, 15, True), two("BACKWASH", "RIDE IT", 15, 11), two("LOW TIDE", "3 POOLS"),
          two("TOWER 3", "OF 4"), two("HOLD", "THE WALL"), score("SURF CLUB", 6), two("SPRING", "TIDE")]
    hi = [two("HIGH TIDE", "BEACH", 15, 11)] * 6 + [two("ICES", "99 K", 15, 11), two("SPRING", "TIDE")]
    cone = K.dots()
    for r in range(9, 23):
        w = int((23 - r) * 0.42)
        cone[r, 11 - w:12 + w] = 9
    for r in range(1, 11):
        w = int(math.sqrt(max(0, 25 - (r - 6) ** 2)) * 1.2)
        cone[r, 11 - w:12 + w] = 15
    K.dot_text(cone, 42, 3, "ICES", 15, E.F5, True)
    K.dot_text(cone, 42, 14, "COLD", 9, E.F5, True)
    hi[6] = cone
    hi[0] = cone
    t.display(176, 20, hi, 900)
    t.display(96, 438, lo, 900)


# ------------------------------------------------------------------------------- the storyboard ----
def seventh(f):
    """The big one's edge, a frame of 60 ms: from the high tide's line to the towel and back out."""
    u = f / 40
    return 318 + 262 * (math.sin(math.pi / 2 * min(1, u / 0.42)) if u < 0.42 else 0.5 + 0.5 * math.cos(math.pi * (u - 0.42) / 0.58)), u < 0.42


def riding(scene, x, t0=0.0, t1=6.4, ahead=5, behind=13, edge_at=None, last=420):
    """The way a ball in the wash goes, taken from the very numbers that paint it: pushed ahead of the front, left
    where it turned, and carried back in the water that drains."""
    pts, y = [], None
    for k in range(int(round((t1 - t0) / 0.16)) + 1):
        s = t0 + 0.16 * k
        e, up = edge_at(s / 0.06) if edge_at else front(scene, s / 0.08)
        col = np.arange(150, 620, 1.0)
        c = shore(np.full(col.shape, float(x), np.float32), (col * E.ASPECT).astype(np.float32))
        edge = float(np.interp(e, c, col))
        want = edge + ahead if up else edge - behind
        y = want if y is None else max(y, want) if up else min(y, want)
        y = min(y, last)
        pts.append((x + 3 * math.sin(s * 1.7), y, round(s - t0, 2)))
    return pts


def story(t):
    F1 = [("flag%d" % (k % 2), 0, 0, 0.3 * k, 0.3 * k + 0.3) for k in range(9)]
    t.panel("A perfectly good spot", "Floyd came for some peace, a paperback and a tan. His swim fins are your flippers. Miss, and the ball lands on his sunburn.", 434,
            scene="low", sec=1.0, ball=[(150, 424, 0), (92, 468, 0.6), (98, 500, 1.0), (134, 528, 1.3), (232, 436, 2.1), (214, 414, 2.6)], trail=3, led=0,
            hide=["read"], cast=[("gullshadow%d" % (k // 3 % 2), -40 + 14 * k, 380 + 9 * k, 1.4 + 0.08 * k, 1.48 + 0.08 * k) for k in range(15)] + [("read", 0, 0, 0, 1.4), ("look", 0, 0, 1.4, 2.7)])
    t.panel("Here comes one", "Every so often a wave runs up the beach and shoves the ball down the table. The seventh is the big one.", 434,
            scene="high", event="seventh", sec=0.66, ball=riding("high", 146, 0, 2.4, ahead=9, edge_at=seventh, last=536), trail=2, led=1, up=("left",),
            hide=["read"], cast=[("look", 0, 0, 0, 0.5), ("alarm", 0, 0, 0.5, 2.5), ("hat", -26, -6, 0.5, 2.5)])
    t.panel("And back it goes", "Then it drains. Stay in the wet, and the backwash carries the ball (and a sandal) back up the table, for nothing.", 204,
            scene="half", sec=3.36, ball=riding("half", 231), trail=9, led=2,
            cast=[("sandal", 56, y - 456, 0.32 * k, 0.32 * k + 0.32) for k, (_, y, _) in enumerate(riding("half", 108, ahead=0, behind=9)[::2])])
    t.panel("Low water", "The tide goes out and shows what it was hiding: three pools, a wreck, and a crab with one of Floyd's sandals.", 204,
            scene="low", sec=4.6, ball=[(150, 210, 0), (118, 262, 0.6), (136, 300, 1.2), (222, 300, 1.8), (180, 224, 2.4)], trail=3, led=3,
            cast=[("crab%d" % (k % 2), 4 * k - 6, 6, 0.3 * k, 0.3 * k + 0.3) for k in range(9)], hide=["tower2", "tower3"])
    t.panel("Your castle", "Each good shot is a bucket of sand: four towers, a wall, a flag. The umbrellas spin when you hit them.", 262,
            scene="evening", event="spin", sec=0.35, ball=[(238, 300, 0), (236, 344, 0.35), (222, 392, 0.8), (90, 372, 1.6), (238, 300, 2.4)], trail=3, led=4, hide=["tower2", "tower3"],
            cast=[("tower2", 0, 0, 1.0, 2.5), ("bucket", 0, 0, 0, 1.0), ("bucket", -14, -14, 1.0, 1.4)])
    t.panel("Their sea", "High tide, and it wants the castle. Meet each wave in the moat to break it, or it takes a tower.", 256,
            scene="high", event="break", sec=1.05, ball=[(110, 420, 0), (104, 360, 0.5), (110, 312, 1.0), (150, 280, 1.4), (230, 300, 2.0), (228, 400, 2.5)], trail=3, led=5,
            hide=["tower1"], cast=[("slump", 0, 0)] + [("spray0", 0, 0, 0.75, 0.95), ("spray1", 0, 0, 0.95, 1.25), ("spray2", 0, 0, 1.25, 1.5)] + F1)
    t.panel("Out past the pier", "The top of the table: an ice cream barge, a raft that is a trampoline, and three surfers. That one always falls off.", 0,
            scene="half", sec=1.7, ball=[(300, 126, 0), (164, 131, 0.8), (120, 100, 1.2), (102, 86, 1.36), (132, 24, 1.9), (40, 24, 2.4)], trail=3, led=6,
            cast=[("surf_a", -62, 12), ("surf_b", -48, -90)] + [("surf_c%d" % k, 72, 66, 0.8 * k, 0.8 * k + 0.8) for k in range(3)])
    t.panel("Spring tide", "The last mode. The whole beach goes under, umbrellas and all, and Floyd floats off on his towel. Seven waves to hold.", 434,
            scene="spring", sec=2.0, ball=[(236, 430, 0), (222, 494, 0.7), (192, 528, 1.2), (186, 506, 2.0), (180, 430, 2.6)], trail=3, led=7, hide=["read"],
            cast=[("alarm", 0, 0, 0, 1.2), ("float", 0, 0, 1.2, 3), ("hat", -42, -20), ("sandal", -34, 146), ("book", -34, 8)], up=("right",))
    t.view("the sea", 0)
    t.view("the wet", 190)
    t.view("the castle", 270)
    t.view("Floyd", 434)
    t.ball([(300, 120, 0), (170, 128, 0.8), (100, 80, 1.3), (130, 200, 2.0), (112, 262, 2.6), (106, 340, 3.2), (98, 362, 3.8), (108, 290, 5.0), (118, 214, 6.4), (150, 296, 7.0), (240, 300, 7.5),
            (230, 380, 8.0), (250, 440, 8.4), (196, 500, 8.8), (190, 532, 9.0), (100, 400, 9.6), (90, 350, 9.9), (108, 280, 10.8), (120, 180, 12.0), (190, 190, 12.6), (236, 260, 13.0), (232, 400, 13.8), (150, 560, 14.8), (150, 590, 15.1)])


def events(t):
    sp = t.runs["umb"]["frames"]
    t.event("spin", "umbrella", {"umb": ([sp[(f * 2) % 12] for f in range(36)] + [sp[f % 12] for f in range(16)], 40)}, "a bumper spins")
    L = dict(high=300)

    def reach(f):
        u = f / 40
        return 300 + 92 * (math.sin(math.pi / 2 * min(1, u / 0.45)) if u < 0.45 else 0.5 + 0.5 * math.cos(math.pi * (u - 0.45) / 0.55)), u < 0.45
    t.event("break", "a wave on the wall", {"beach": (tide_frames("high", EDGE, 40, reach), 60)}, "high water")

    t.event("seventh", "the seventh wave", {"beach": (tide_frames("high", EDGE, 40, seventh), 60), "beach2": (tide_frames("high", EDGE2, 40, seventh), 60)}, "right to the towel")
    g = t.runs["shells"]
    b = t.runs["sore"]["frames"][0]
    t.event("ow", "the sunburn", {"sore": ([[K.lerp(c, (255, 250, 200), max(0, 1 - f / 14) * (f % 4 < 2)) for c in b] for f in range(18)], 60)}, "a lost ball lands on it")
    t.event("built", "a tower built", {"build": ([[t.runs["build"]["on"][0] if f % 2 else (255, 255, 255)] * 4 for f in range(12)], 80),
                                       "shells": ([[g["on"][0] if f % 2 else g["off"][0]] * 5 for f in range(12)], 80)}, "lamps")


def build():
    t = Tide("hightide", COMMON, TOP, LOW, led=[(14, 26, 24), (150, 255, 214)])
    t.title = "High Tide"
    t.ball_hues = [(255, 252, 240), (250, 36, 120), (255, 214, 30), (44, 60, 210)]
    t.rgb[:] = rgb255((246, 210, 148))
    t.seashade = np.zeros((t.h, 320), bool)
    t.wake = t.seashade.copy()
    pier(t), barge(t), raft(t), pedalo(t), rope(t)
    castle(t)
    prints(t, [(214 + 5 * math.sin(k), 410 - 9 * k, -100) for k in range(4)], 1)
    prints(t, [(262 - 6 * k, 420 - 1.5 * k, 190) for k in range(4)], 2)
    prints(t, [(116 + 2 * math.sin(k * 0.8), 306 + 12 * k, 88) for k in range(6)], 3)
    prints(t, [(66 + 5 * k, 446 - 13 * k, -70) for k in range(4)], 5)
    litter(t, [(236, 372, "shell"), (110, 392, "stone"), (78, 398, "shell"), (240, 288, "stone"), (150, 268, "stone"), (30, 402, "weed"), (140, 290, "weed"), (222, 306, "weed"), (92, 332, "stone"),
               (296, 306, "shell"), (48, 432, "stone"), (74, 452, "shell"), (196, 520, "shell"), (300, 424, "stone"), (148, 246, "star"), (208, 214, "shell"), (268, 220, "stone"), (130, 226, "shell")])
    rocks(t), wreck(t), umbrellas(t), lifeguard(t), banks(t), rug(t), slings(t), coolbox(t), title(t)
    F = Fig(t, E.mwin(40, 540, 320, 640))
    towel(F), body(F)
    F.plate()
    apron(t)
    lamps(t)
    displays(t)
    waters(t)
    floyds(t), crew(t)
    t.cast = ["read", "tower0", "tower1", "tower2", "tower3"]
    t.flippers = [dict(key="left", piv=FL, len=43, rest=22, up=-30, fig=fin), dict(key="right", piv=FR, len=43, rest=158, up=210, fig=fin),
                  dict(key="right2", piv=(292, 206), len=42, rest=152, up=206, fig=paddle)]
    t.flips = [(8.9, "right"), (3.6, "left")]
    scenes(t), events(t), story(t)
    return t


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    t = build()
    idx = t.save(out)
    t.storyboard(idx, os.path.join(out, "hightide-story.png"))
    t.whole(idx, os.path.join(out, "hightide-whole.png"))
    return t, idx


if __name__ == "__main__":
    main()
