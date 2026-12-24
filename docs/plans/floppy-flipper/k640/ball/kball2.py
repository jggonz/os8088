#!/usr/bin/env python3
"""Second round: the balls that are palette PROGRAMS as well as pictures.

    python3 kball2.py       out2/ : the phosphor and the bit of 640K
    (../../nocarrier/ball/nball.py uses this file for NO CARRIER's faces)

It imports kball.py (the first round, unchanged) for the sampling, the marks
that stay upright, the blur and the pictures. What is new is THE GLOW: a ball's
16 palette entries (VGA 64-79) are written while it rolls, as a lamp's are.

    glow = {idle: {ms, frames}, flare: {ms, frames}}      one pair for each state

A frame is 16 colours. Idle runs round for ever; flare is played once from the
moment of a hit, over the idle, and hands back. That is ../../retro/rckit.py's
run and event, so the engine's cycles need one thing new: "play once, now".
"""
import base64
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kball as B  # noqa: E402

F, K, C, M, W = B.F, B.K, B.C, B.M, B.W
OUT = os.path.join(HERE, "out2")
HZ = 35                         # images a second
HIT_MS = 2000 / HZ              # a flare steps every other image


def ramp(stops, v):
    """Brightness 0..1 -> a colour along [(at, rgb), ...]."""
    v = min(max(v, 0.0), 1.0)
    for (a, p), (b, q) in zip(stops, stops[1:]):
        if v <= b:
            f = (v - a) / (b - a)
            return tuple(int(round(p[k] + (q[k] - p[k]) * f)) >> 2 << 2 for k in range(3))
    return stops[-1][1]


def steps(cols, v):
    """Brightness 0..1 -> one of a card's own colours: [(below, colour), ...]."""
    return next(c for lim, c in cols if v < lim)


# --------------------------------------------------------------------------
# the phosphor
# --------------------------------------------------------------------------
class Phosphor2(B.Skin):
    """16 entries laid for light and not for shade:
        0 the rim        a thin ring of light in the glass's edge: it is what finds the ball
        1 2 glass        dark, and its lit lower right
        3 the glint      fixed
        4-11 the wires   eight bands counted from the spot to the far side
        12 the halo      round the spot
        13 14 the spot   edge and middle
        15 the bloom     the glass beside a wire"""
    name, no = "phosphor2", 3
    title = "PHOSPHOR, ALIGHT"
    kind, art = "glass", B.GLASS_ART
    pal = {s: [(0, 0, 0)] * 16 for s in B.STATES}
    spark = (15, 8, 14)
    #      rim glass lit glint  wires               halo spot     bloom
    rest = [.50, .10, .20, .93] + [.72] * 8 + [.50, .86, 1.0, .33]
    struck = [.90, .55, .66, 1.0] + [1.0] * 8 + [1.0, 1.0, 1.0, .88]
    tau = [.13, .06, .07, .10] + [.20] * 8 + [.16, .2, .2, .11]
    VGA = [(0, (3, 6, 18)), (.2, (14, 36, 104)), (.42, (28, 104, 220)), (.72, (92, 204, 255)), (.9, (212, 246, 255)), (1, (255, 255, 255))]
    HOT = [(0, (18, 4, 2)), (.2, (84, 20, 8)), (.42, (214, 60, 14)), (.72, (255, 150, 48)), (.9, (255, 236, 170)), (1, (255, 255, 255))]
    ink = dict(mono=lambda v: B.G12[min(11, int(v ** .65 * 12))],
               cga=lambda v: steps([(.40, B.CG[2]), (.85, B.CG[1]), (9, B.CG[3])], v),
               ega=lambda v: steps([(.16, B.EG[0]), (.30, B.EG[1]), (.55, B.EG[3]), (.86, B.EG[11]), (9, B.EG[15])], v),
               vga=lambda v: ramp(Phosphor2.VGA, v), turbo=lambda v: ramp(Phosphor2.HOT, v))
    cga = [(C, C), (M, M), (M, M), (W, W)] + [(C, C)] * 8 + [(K, K), (W, W), (W, W), (M, M)]
    herc = [4, 0, 0, 4] + [4] * 8 + [0, 4, 4, 0]
    idle_kind = "swell"

    def idle(self, state):
        n, ms = 12, 100
        if state == "turbo":
            ms = 60
        out = []
        # In four colours a breath would be one jump of the whole ball from
        # cyan to white; there a white spark runs the length of the wires.
        kind = "wave" if state == "cga" else self.idle_kind
        for f in range(n):
            lv = list(self.rest)
            lag = dict(wave=1.0, breath=0.0, swell=0.3)[kind]
            for g in range(8):
                lv[4 + g] += .15 * math.cos(2 * math.pi * (f / n - g / 8 * lag))
            if kind != "wave":
                a = math.cos(2 * math.pi * (f / n - .5 * lag))
                lv[0] += .06 * a
                lv[15] += .06 * a
            if state == "turbo":
                lv = [min(1, v * 1.08 + .03) for v in lv]
            out.append([self.ink[state](v) for v in lv])
        return dict(ms=ms, frames=out)

    def flare(self, state):
        out = []
        for f in range(8):
            t = f * HIT_MS / 1000
            out.append([self.ink[state](r + (s - r) * math.exp(-max(0, t - .02) / q))
                        for r, s, q in zip(self.rest, self.struck, self.tau)])
        return dict(ms=HIT_MS, frames=out)

    def __init__(self):
        self.pals = {}
        for s in B.STATES:
            self.pals[s] = np.array([self.ink[s](v) for v in self.rest], np.uint8)
        self.pal = self.pals["vga"]

    def mat(self, n, p):
        """0 glass, 1 halo, 2 wire, 3 spot: what the blur averages."""
        d = n @ p
        m = np.zeros(d.shape, int)
        w = np.abs(d) < 0.14
        for q in (p, -p):
            u, v = B.local(n, q)
            w |= (n @ q > 0) & (np.minimum(np.abs(u), np.abs(v)) < 1.0)
        m[w] = 2
        u, v = B.local(n, p)
        r = np.hypot(u, v)
        m[r < 4.9] = 1
        m[r < 3.5] = 3
        return m

    def index(self, geo, p):
        share = geo.area(self.mat(geo.n, p))
        share[..., 2] *= 1.25                                # a wire never breaks
        m = np.where(geo.mask, share.argmax(-1), -1)
        th = np.arccos(np.clip(geo.pn @ p, -1, 1))
        band = np.clip((th - .55) / (math.pi - .55) * 8, 0, 7.99).astype(int)
        lit = np.pad(m >= 2, 1)
        near = lit[:-2, 1:-1] | lit[2:, 1:-1] | lit[1:-1, :-2] | lit[1:-1, 2:]
        s = geo.shade
        o = np.where(s == 2, 2, 1)
        o = np.where(near, 15, o)
        o = np.where(geo.ring, 0, o)
        o = np.where(m == 1, 12, o)
        o = np.where(m == 2, 4 + band, o)
        o = np.where((s == 3) & (m != 3), 3, o)
        sub = B.local(geo.pn, p)
        o = np.where(m == 3, np.where(np.hypot(*sub) < 2.3, 14, 13), o)
        return np.where(geo.mask, o, 255).astype(np.uint8)

    def blur_index(self, geo, d, idx):
        """ffball's streaks (material x 4 + shade) in this ball's own entries:
        a streak's band goes by how far along the travel it is."""
        m, s = idx // 4, idx % 4
        yy, xx = np.mgrid[0:geo.H, 0:geo.W]
        par = (xx - geo.centre[0]) * d[0] + (yy - geo.centre[1]) * geo.aspect * d[1]
        band = np.clip((par / geo.R + 1.3) / 2.4 * 8, 0, 7.99).astype(int)
        o = np.choose(np.minimum(m, 3), [np.choose(s, [0, 15, 2, 3]), np.full(s.shape, 15), 4 + band, np.full(s.shape, 13)])
        return np.where(idx == 255, 255, o).astype(np.uint8)


class PhosphorWave(Phosphor2):
    name, title, idle_kind = "phosphor2w", "PHOSPHOR, RUNNING", "wave"


# --------------------------------------------------------------------------
# the bit
# --------------------------------------------------------------------------
def cells(u, v, rows, cw=1.0, ch=F.ASPECT, ink="#"):
    """A mark drawn as a character is, in cells of one pixel by one line."""
    r = rows.split()
    h, w = len(r), len(r[0])
    i, j = np.floor(u / cw + w / 2).astype(int), np.floor(v / ch + h / 2).astype(int)
    ok = (i >= 0) & (i < w) & (j >= 0) & (j < h)
    g = np.array([[c == ink for c in row] for row in r])
    return ok & g[np.clip(j, 0, h - 1), np.clip(i, 0, w - 1)]


ZERO = dict(
    tall=".######. ######## ##....## ##....## ##....## ##....## ##....## ######## .######.",
    slash=".######. ######## ##...%## ##..%%## ##.%%.## ##%%..## ##%...## ######## .######.",
    rom=".######. ##....## ##...%## ##..%%## ##.%%.## ##%%..## ##%...## ##....## .######.",
    dot=".######. ######## ##....## ##.%%.## ##.%%.## ##.%%.## ##....## ######## .######.")
ONE = "..###. .####. #####. ..###. ..###. ..###. ..###. ###### ######"


class Bit2(B.Bit):
    name, no, zero = "bit2", 4, "slash"
    slash = 1                   # the slash is the other half's colour; on Hercules it is ink
    title = "THE BIT"
    #      0 the 0's shell                   1 the 1's shell                   2 the 0                   3 the 1
    HOT = dict(vga=[(255, 120, 20), (255, 236, 96)], ega=[B.EG[12], B.EG[14]], cga=[B.CG[2], B.CG[1]], mono=[B.G12[6], B.G12[2]])

    def mat(self, n, p):
        u, v = B.local(n, p)
        a, b = B.local(n, -p)
        m = np.where(n @ p > 0, 0, 1)
        m[cells(u, v, ZERO[self.zero], 1.06, 1.24)] = 2
        m[cells(u, v, ZERO[self.zero], 1.06, 1.24, "%")] = self.slash
        m[cells(a, b, ONE, 1.16, 1.22)] = 3
        return m

    def idle(self, state):
        p = self.pals["vga" if state == "turbo" else state]
        return dict(ms=1000, frames=[[tuple(int(x) for x in c) for c in p]])

    def flare(self, state):
        """Struck, the digits light: the 0 goes hot, the 1 goes gold, and both
        cool. The shells never move, so the ball keeps its shape."""
        st = "vga" if state == "turbo" else state
        p = self.pals[st].astype(float)
        zero, one = self.HOT[st]
        soft = st == "vga"
        out = []
        for k in range(6):
            f = [1, 1, .72, .48, .28, .12][k]
            q = p.copy()
            for i in range(1, 4):
                for base, hot in ((8, zero), (12, one)):
                    q[base + i] = p[base + i] + (np.array(hot) - p[base + i]) * f if soft else (hot if f > .4 else p[base + i])
            out.append([tuple(int(x) for x in c) for c in q])
        return dict(ms=HIT_MS, frames=out)


class BitRom(Bit2):
    name, zero = "bit-rom", "rom"


class BitDot(Bit2):
    name, zero = "bit-dot", "dot"


class BitTall(Bit2):
    name, zero = "bit-tall", "tall"


# --------------------------------------------------------------------------
# a ball of any of these skins, in the engine's form
# --------------------------------------------------------------------------
class Ball2(B.Ball):
    """kball.Ball, for skins that may index their own way (index())."""

    def __init__(self, skin):
        own = hasattr(skin, "index")
        if not own:
            super().__init__(skin)
            if getattr(skin, "slash", 2) != 2:
                skin.slash = 2
                self.hframes = [F.herc_idx(self.hgeo, skin, B.frame(self.hgeo, skin, p)) for p in self.poles]
                hb = B.blurs(skin, W=F.HBW, H=F.HBH, R=F.HR, aspect=F.HASPECT, e=2 * F.BLUR_E, hh=F.HH / 2)
                self.hblur = [[F.herc_idx(g, skin, f) for f in fr] for g, fr in hb]
                skin.slash = 1
            return
        self.skin, self.tech = skin, "A"
        self.geo = B.tune(F.Geo(F.BW, F.BH, F.BR, F.ASPECT), skin)
        self.hgeo = B.tune(F.Geo(F.HW, F.HH, F.HR, F.HASPECT), skin)
        self.poles = F.fib_poles(F.NPOLE)
        self.frames = [skin.index(self.geo, p) for p in self.poles]
        self.cframes = [cga_own(skin, f) for f in self.frames]
        self.hframes = [herc_own(skin, skin.index(self.hgeo, p)) for p in self.poles]
        self.bgeo, self.blur, self.cblur = [], [], []
        for k, (g, fr) in enumerate(B.blurs(skin)):
            a = 2 * math.pi * k / F.NBLUR
            fr = [skin.blur_index(g, (math.cos(a), math.sin(a)), f) for f in fr]
            self.bgeo.append(g)
            self.blur.append(fr)
            self.cblur.append([cga_own(skin, f) for f in fr])
        self.bhot = [(int(g.centre[0]), int(g.centre[1])) for g in self.bgeo]
        self.hblur, self.hbhot = [], []
        for k, (g, fr) in enumerate(B.blurs(skin, W=F.HBW, H=F.HBH, R=F.HR, aspect=F.HASPECT, e=2 * F.BLUR_E, hh=F.HH / 2)):
            a = 2 * math.pi * k / F.NBLUR
            self.hblur.append([herc_own(skin, skin.blur_index(g, (math.cos(a), math.sin(a)), f)) for f in fr])
            self.hbhot.append((int(g.centre[0]), int(g.centre[1])))
        self.reset()


def cga_own(skin, idx):
    yy, xx = np.mgrid[0:idx.shape[0], 0:idx.shape[1]]
    return np.where(idx == 255, 255, np.array(skin.cga)[np.minimum(idx, 15), (xx + yy) & 1]).astype(np.uint8)


def herc_own(skin, idx):
    yy, xx = np.mgrid[0:idx.shape[0], 0:idx.shape[1]]
    return np.where(idx == 255, 255, F.herc_levels(*idx.shape)[np.array(skin.herc)[np.minimum(idx, 15)], yy, xx]).astype(np.uint8)


def glow_at(skin, state, t, since=99.0):
    """The 16 colours t seconds on, `since` seconds after a hit."""
    fl = skin.flare(state)
    k = int(since * 1000 / fl["ms"])
    if 0 <= k < len(fl["frames"]):
        return np.array(fl["frames"][k], np.uint8)
    i = skin.idle(state)
    return np.array(i["frames"][int(t * 1000 / i["ms"]) % len(i["frames"])], np.uint8)


# --------------------------------------------------------------------------
# the outputs
# --------------------------------------------------------------------------
GLOWS = ("mono", "cga", "ega", "vga", "turbo")
STARTS = [0, 33, 66, 83, 97, 115, 124, 133, 142, 150]         # the images of the GIF's journey at which it turns


def programs(skin, states=GLOWS):
    enc = lambda p: dict(ms=round(p["ms"], 2), frames=[base64.b64encode(np.array(f, np.uint8).tobytes()).decode()   # noqa: E731
                                                       for f in p["frames"]])
    return dict(start=64, n=16, states={s: dict(idle=enc(skin.idle(s)), flare=enc(skin.flare(s))) for s in states})


def cost(skin, state):
    """Colours that really change, as the DAC holds them (6 bits a gun)."""
    six = lambda f: np.array(f, int) >> 2                                        # noqa: E731
    dif = lambda a, b: int((six(a) != six(b)).any(-1).sum())                     # noqa: E731
    i, f = skin.idle(state), skin.flare(state)
    a = [dif(p, q) for p, q in zip(i["frames"], i["frames"][1:] + i["frames"][:1])]
    b = [dif(i["frames"][0], f["frames"][0])] + [dif(p, q) for p, q in zip(f["frames"], f["frames"][1:])] + [dif(f["frames"][-1], i["frames"][0])]
    return dict(idle_worst=max(a), idle_rate=sum(a) / (len(a) * i["ms"] / 1000), steps=1000 / i["ms"], flare_worst=max(b), flare_all=sum(b),
                flare_ms=f["ms"] * len(f["frames"]))


def big2(ball, state, t, since, k=5.0):
    """The ball now with its glow, one size for every card."""
    fl = np.array(B.FLOOR.get(state, B.FLOOR["vga"]), np.uint8)
    f = ball.pick({"CGA": "cga", "HERC": "herc"}.get(state, "vga"))[0]
    if state == "HERC":
        return F.cell(f, F.HPAL, fl, k / 2, k / 2 * F.HASPECT)
    return F.cell(f, F.CGA if state == "CGA" else glow_at(ball.skin, state, t, since), fl, k, k * 1.2, pad=1)


def out_glow(ball, states, out, name, floor=None):
    """Rolling strips: at rest, slow, middle, fast, struck; then every state,
    struck on the fourth image."""
    n, cw, ch = 16, 108, 112
    rows = [("still, every 3rd image", .0001, 3, None, "vga"), ("2 px an image", 2, 1, None, "vga"), ("6 px", 6, 1, None, "vga"),
            ("12 px", 12, 1, None, "vga"), ("18 px: blur", 18, 1, None, "vga"), ("4 px, STRUCK on\nthe 4th image", 4, 1, 3, "vga")]
    rows += [("4 px, struck:\n" + dict(B.SAYS, turbo="VGA in Turbo").get(c, c), 4, 1, 3, c) for c in states if c != "vga"]
    img = B.sheet(150 + n * cw, 30 + len(rows) * ch)
    F.label(img, (6, 6), ball.skin.title + " - %d images running, 35 a second" % n, font=F.FONTB)
    for j, (say, sp, every, hit, st) in enumerate(rows):
        F.label(img, (6, 40 + j * ch), say)
        ball.reset()
        for i in range(n * every):
            ball.advance(.25 * sp, sp * .97 / F.ASPECT)
            if i % every == 0:
                B.paste(img, big2(ball, st, i / HZ, 99 if hit is None else (i - hit) / HZ if i >= hit else 99), 150 + i // every * cw, 28 + j * ch)
    B.save(img, name, out)


def out_zeros(out):
    """The zeros tried, with the first round's under them."""
    skins = [Bit2, BitRom, BitDot, BitTall, B.Bit]
    say = ["slash, heavy: CHOSEN", "slash, thin, as the ROM's", "dot", "tall and square, plain", "the first round's"]
    img = B.sheet(150 + 18 * 92, 30 + len(skins) * 96)
    F.label(img, (6, 6), "THE BIT'S ZERO: rolling right on VGA, then on the mono state and on Hercules", font=F.FONTB)
    for j, c in enumerate(skins):
        ball = Ball2(c())
        F.label(img, (6, 50 + j * 96), say[j])
        i = 0
        for st, sp, dx, dy, n in (("vga", 5, 1, .1, 11), ("mono", 5, .2, 1, 3), ("HERC", 5, .2, 1, 4)):
            ball.reset()
            for _ in range(n):
                ball.advance(sp * dx, sp * dy)
                f = ball.pick({"HERC": "herc"}.get(st, "vga"))[0]
                a = F.cell(f, F.HPAL if st == "HERC" else ball.skin.pals[st], np.array(B.FLOOR[st], np.uint8), 2.5 if st == "HERC" else 5, 2.5 * F.HASPECT if st == "HERC" else 6, pad=1)
                B.paste(img, a, 150 + i * 92, 28 + j * 96)
                i += 1
    B.save(img, "zeros.png", out)


def out_places(ball, out, name, t=0.5):
    """On the table, in all seven looks, at the dimmest and at a hit."""
    plate, k, w, hh = B.Plate(), 4, 44, 32
    looks = B.STATES + ("turbo", "CGA", "HERC")
    img = B.sheet(110 + 6 * (w * k + 4), 30 + len(looks) * 158)
    F.label(img, (6, 6), ball.skin.title + " on the table, at the dimmest of its idle; the last two columns 2 images after a hit", font=F.FONTB)
    for j, st in enumerate(looks):
        F.label(img, (6, 40 + j * 158), dict(B.SAYS, turbo="VGA, Turbo")[st].replace(", ", ",\n"))
        for i, (_, x, y) in enumerate(B.PLACES):
            ball.reset()
            ball.advance(0, 4 + 7 * i)
            if st in GLOWS:
                ball.skin.pals["_"] = glow_at(ball.skin, st, .6 if st != "turbo" else .36, 2 / HZ if i > 3 else 99)
                a = plate.view(x - w // 2, max(0, y - hh // 2), w, hh, st, .35).copy()
                f, hx, hy = ball.pick("vga", False)
                B.put(a, f, w // 2 - hx, y - max(0, y - hh // 2) - hy, ball.skin.pals.pop("_"))
            else:
                a = B.scene(plate, ball, x, y, w, hh, st, .35)
            B.paste(img, B.grow(a, k, st)[:154, :w * k], 110 + i * (w * k + 4), 28 + j * 158)
    B.save(img, name, out)


def journey(skin):
    """The glow over the GIF: struck at every turn of the path."""
    return lambda st, t: glow_at(skin, st, t / HZ, (t - max([s for s in STARTS if s <= t])) / HZ if t >= STARTS[1] else 99)


def one2(job):
    cls, tag = job
    ball = Ball2(cls())
    s = ball.skin
    out_glow(ball, GLOWS + ("CGA", "HERC"), OUT, "strip-%s.png" % tag)
    out_places(ball, OUT, "table-%s.png" % tag)
    B.out_gif(ball, B.Plate(), OUT, journey(s), "k640-ball-%s.gif" % tag)
    size = B.out_json(ball, OUT, "k640-ball-%s.json" % tag, dict(glow=programs(s)))
    own = hasattr(s, "index")
    return tag, size, {st: cost(s, st) for st in GLOWS}, B.sizes(ball, (lambda g, sk, f: cga_own(sk, np.asarray(f))) if own else None)


def main():
    os.makedirs(OUT, exist_ok=True)
    pts = B.path_points()
    legs = [i for i in range(1, len(pts) - 1) if abs((pts[i][0] - pts[i - 1][0]) - (pts[i + 1][0] - pts[i][0])) > .5]
    STARTS[:] = [0] + [b for a, b in zip([-9] + legs, legs) if b - a > 1]
    with ProcessPoolExecutor(4) as pool:
        z = pool.submit(out_zeros, OUT)
        got = list(pool.map(one2, [(Phosphor2, "phosphor"), (Bit2, "bit")]))
        z.result()
    with open(os.path.join(OUT, "cost.txt"), "w") as f:
        f.write("COMPUTED by kball2.py: colours that really change (6 bits a gun), at 114 clocks a colour.\n\n")
        for tag, size, co, sz in got:
            f.write("%s   json %d   engine chunk %s\n" % (tag, size, "  ".join("%s %d (zlib %d)" % ((c,) + v) for c, v in sz.items())))
            for st, c in co.items():
                f.write("  %-6s idle %4.1f steps/s, worst step %2d colours, %5.1f colours/s = %4.2f a 35 Hz frame, %5d clocks/s;"
                        "  a hit: worst step %2d (%d clocks), %3d colours over %d ms\n"
                        % (st, c["steps"], c["idle_worst"], c["idle_rate"], c["idle_rate"] / 35, c["idle_rate"] * 114,
                           c["flare_worst"], c["flare_worst"] * 114, c["flare_all"], c["flare_ms"]))
    print(open(os.path.join(OUT, "cost.txt")).read())


if __name__ == "__main__":
    main()
