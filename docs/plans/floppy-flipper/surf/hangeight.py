#!/usr/bin/env python3
"""HANG EIGHT: the octopus table (FLOPPY-FLIPPER-SURF.md, section 7), painted with surfkit.py.

    OPENBLAS_NUM_THREADS=1 python3 hangeight.py [outdir]

Ocho lies at the foot of a tide pool. His arms are the table's rails and end in its flippers. Three canvases move:
  skin   9 places along an arm x (shade, flesh, light, freckle): waves of colour run from his head to his tips
  floor  8 places in the light x 5 depths: the net of sunlight over the sand, everywhere; shade is a depth too
  surf   12 x 4, lines 0-150 only: the sea over the reef's edge, and its steps down into the pool
The head has six tones of its own (low zone), and the eyes are poses. Everything he wears or that comes and goes is a sprite.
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
TAU = 2 * math.pi
A = E.ASPECT
INK = np.array((26, 10, 38), np.float32) / 255
LX, LY, LZ = -0.50, -0.62, 0.60                                              # toward the sun

COMMON = [("black", [(0, 0, 0)]),
          ("ink", [(26, 10, 38), (58, 26, 72)]),
          ("wall", [(70, 58, 104), (124, 122, 164), (176, 190, 214), (222, 234, 240), (255, 255, 255)]),
          ("pink", [(104, 20, 76), (164, 36, 98), (216, 66, 124), (246, 116, 152), (255, 172, 186), (255, 220, 216)]),
          ("violet", [(48, 26, 104), (82, 50, 154), (124, 86, 200), (172, 138, 236), (216, 194, 255)]),
          ("orange", [(134, 38, 22), (204, 78, 26), (246, 128, 44), (255, 178, 84), (255, 222, 150)]),
          ("sand", [(112, 74, 62), (178, 130, 92), (228, 192, 136), (255, 238, 196)]),
          ("brass", [(76, 42, 22), (138, 86, 30), (204, 146, 50), (250, 212, 112)]),
          ("green", [(12, 66, 60), (28, 122, 78), (92, 188, 72), (190, 240, 90)]),
          ("rust", [(102, 26, 30), (176, 58, 34), (228, 106, 54), (255, 172, 112)]),
          ("yellow", [(214, 128, 0), (255, 196, 20), (255, 238, 110)]),
          ("blue", [(18, 58, 136), (40, 124, 216), (134, 208, 255)]),
          ("red", [(158, 18, 38), (240, 52, 52)])]
TOP = [("deep", [(4, 52, 104), (8, 92, 150), (24, 140, 186), (92, 204, 220), (190, 242, 244)]),
       ("board", [(150, 96, 60), (214, 172, 116), (248, 226, 176), (255, 248, 226), (0, 128, 130), (24, 188, 176), (120, 232, 206)]),
       ("enamel", [(20, 40, 96), (36, 74, 156), (238, 236, 226), (198, 196, 192)])]
LOW = [("den", [(18, 16, 58), (30, 30, 88), (46, 54, 124), (68, 88, 158)]),
       ("pot", [(24, 74, 110), (48, 130, 160), (130, 206, 208), (232, 252, 240)]),
       ("eye", [(120, 60, 10), (206, 132, 20), (255, 206, 70), (255, 250, 224)]),
       ("disk", [(22, 22, 30), (54, 54, 68), (100, 102, 120), (236, 226, 200)])]


# ================================================================== small tools ==
def curve(pts, step=3.0):
    """A smooth line through (x, line) points: true units, evenly dense (Catmull-Rom)."""
    P = [np.array(E.T(p)) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        n = max(2, int(np.hypot(*(c - b)) / step))
        for k in range(n):
            u = k / n
            out.append(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    out.append(P[-2])
    return np.array(out)


def along(X, Y, P):
    """Nearest point of the line P: distance, arc length there, side (+1 right of the way), way (ux, uy), total length."""
    best = np.full(X.shape, 1e9, np.float32)
    s, sd = np.zeros(X.shape, np.float32), np.ones(X.shape, np.float32)
    ux, uy = s.copy(), s.copy()
    acc = 0.0
    for a, b in zip(P, P[1:]):
        v = b - a
        ln = float(np.hypot(*v)) or 1e-6
        f = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / (ln * ln), 0, 1)
        d = np.hypot(X - a[0] - f * v[0], Y - a[1] - f * v[1])
        m = d < best
        best = np.where(m, d, best)
        s = np.where(m, acc + f * ln, s)
        sd = np.where(m, np.where(-(X - a[0]) * v[1] + (Y - a[1]) * v[0] >= 0, 1.0, -1.0), sd)
        ux, uy = np.where(m, v[0] / ln, ux), np.where(m, v[1] / ln, uy)
        acc += ln
    return best, s, sd, ux, uy, acc


def lit(d, r=5.0):
    """-1..1: how a rounded edge of width r, given by its distance field, faces the sun."""
    gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
    n = np.hypot(gx, gy) + 1e-6
    return (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n * np.clip(1 + d / r, 0, 1)


def lit2(d, r):
    """lit() on the world's grid."""
    gy, gx = np.gradient(d.astype(np.float32), A, 1.0)
    return (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / (np.hypot(gx, gy) + 1e-6) * np.clip(1 + d / r, 0, 1)


def slide(d, dx, dy):
    """The field d moved right and down by true units: for shadows."""
    j, i = int(round(dy / E.DY)), int(round(dx / E.DX))
    o = np.full(d.shape, 99.0, np.float32)
    o[j:, i:] = d[:d.shape[0] - j, :d.shape[1] - i]
    return o


def shade_of(t, sl, d, by=(3, 4), a=1.0):
    """A thing's crisp cast shadow: a depth of the floor where the floor is water, a darkening where it is art."""
    q = E.aa(slide(d, *by)) * a
    w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
    h, wd = q.shape
    np.maximum(t.sh[w], q.reshape(h // 2, 2, wd // 2, 2).mean((1, 3)), out=t.sh[w])
    t.paint(sl, q * 0.42 * (d > 0), (0.10, 0.03, 0.22))


def solid(t, sl, d, rgb, by=(3, 4), line=1.2, cover=True, sh=1.0):
    """Anything raised: shadow, dark line, colour."""
    if sh:
        shade_of(t, sl, d, by, sh)
    t.paint(sl, E.aa(d - line), INK, cover=cover)
    t.paint(sl, E.aa(d), rgb, cover=cover)
    w = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
    h, wd = d.shape
    t.lab[w][E.aa(d - line).reshape(h // 2, 2, wd // 2, 2).mean((1, 3)) > 0.5] = 0


def wpaint(t, w, m, c):
    """Whole world pixels of one art colour, over anything."""
    m2 = E.scale_mask(m, 2, 2)
    sl = (slice(w[0].start * 2, w[0].stop * 2), slice(w[1].start * 2, w[1].stop * 2))
    c = np.asarray(c, np.float32)
    if c.ndim == 3:
        c = np.repeat(np.repeat(c, 2, 0), 2, 1)[m2]
    t.rgb[sl][m2] = c
    t.cover[sl][m2] = 1
    t.lab[w][m] = 0


# ======================================================================= his skin ==
MOOD = {  # dark, flesh, light, gleam; freckle; then how the wave changes it
    "calm": [(108, 24, 34), (190, 62, 36), (240, 122, 58), (255, 192, 128)],
    "blush": [(140, 14, 66), (232, 48, 92), (255, 122, 140), (255, 214, 206)],
    "white": [(116, 116, 160), (196, 200, 222), (246, 248, 252), (255, 255, 255)],
    "dark": [(40, 10, 30), (84, 22, 34), (132, 42, 38), (190, 84, 60)],
    "cream": [(176, 88, 44), (248, 186, 104), (255, 230, 170), (255, 250, 226)],
    "ochre": [(120, 66, 18), (208, 142, 36), (250, 200, 80), (255, 238, 160)],
    "night": [(34, 16, 66), (76, 40, 108), (134, 84, 150), (206, 176, 220)],
    "reefa": [(104, 20, 76), (200, 58, 118), (250, 130, 160), (255, 214, 214)],
    "reefb": [(48, 26, 104), (110, 76, 186), (168, 134, 234), (216, 194, 255)]}


def skin(mood):
    """fn(p, tone, freckle): p = 0..1 the place in the wave now passing."""
    def fn(p, v, spot):
        g = lambda m, q=v: K.grad(MOOD[m], q)                                                         # noqa: E731
        w = 0.5 + 0.5 * math.cos(TAU * p)
        if mood == "calm":
            c = K.lerp(g("calm"), g("cream"), 0.20 * max(0, w * 1.6 - 0.6))
            return K.lerp(c, (120, 22, 40), 0.62) if spot else c
        if mood == "night":
            c = K.lerp(g("night"), (90, 130, 230), 0.25 * w)
            return (90, 220, 230) if spot and w > 0.5 else (52, 60, 140) if spot else c
        if mood == "blush":
            c = K.lerp(g("calm"), g("blush"), min(1, 1.5 * w))
            c = K.lerp(c, (255, 236, 220), max(0, w * 4 - 3.2))
            return K.lerp(c, (255, 226, 160), 0.6) if spot else c
        if mood == "white":
            c = K.lerp(g("white"), g("night"), 0.16 * (1 - w))
            return K.lerp(c, (120, 130, 184), 0.55) if spot else c
        if mood == "hunt":
            q = p % 1
            c = g("cream") if q < 0.34 else g("dark") if q > 0.45 else g("calm")
            return K.lerp(c, (255, 120, 20), 0.75) if spot else c
        if mood == "rings":
            c = K.lerp(g("ochre"), g("cream"), 0.4 * w)
            return K.lerp((20, 60, 190), (110, 240, 255), min(1, 1.5 * w)) if spot else c
        k = int(p * 9 + 0.01)                                            # hiding: he is the reef, a patch at a time
        c = g("reefa" if k in (0, 1, 4, 5, 6) else "reefb")
        return K.lerp(c, (255, 200, 120), 0.6) if spot else c
    return fn


NP, NH = 9, 6
TONES, HTONES = (0.06, 0.40, 0.74), (0.0, 0.22, 0.44, 0.66, 0.90)


def skin_frames(mood, n, tones, frames=18, waves=1, still=False):
    fn = skin(mood)
    return [[tuple(fn(((k + 0.5) / n - (0 if still else waves * f / frames)) % 1, v, sp)) for k in range(n) for v, sp in [(q, 0) for q in tones] + [(0.5, 1)]]
            for f in range(frames)]


WAVE = 92.0                                                                  # true units from crest to crest along an arm
HEAD_S = 74.0                                                                # an arm's wave starts this far from the crown


def field_arm(X, Y, P, r0, r1, power=0.85):
    d, s, side, ux, uy, L = along(X, Y, P)
    r = r0 + (r1 - r0) * np.clip(s / L, 0, 1) ** power
    return d, s, side, ux, uy, L, r


class Pad:
    """A sheet for sprites: the same painters as on the table, but his skin is the art's rust (or another ramp)."""
    def __init__(self, ramp="rust", height=640):
        self.rgb, self.al = np.zeros((height, 320, 3), np.float32), np.zeros((height, 320), bool)
        self.ramp = ramp

    def wp(self, w, m, c):
        c = np.asarray(c, np.float32)
        self.rgb[w][m] = c[m] if c.ndim == 3 else c
        self.al[w][m] = True

    def skin(self, w, m, ph, k, s=None):
        lt = np.where(S.bayer(m.shape, w) < 0.40, 1.0, 0.667)                   # between two of the art's colours: what the canvas has
        self.wp(w, m, E.rc(self.ramp, np.choose(np.minimum(k, 3), [np.zeros(m.shape), np.full(m.shape, 0.40), lt, np.full(m.shape, 0.08)])))

    def cut(self, w, m):
        self.al[w][m] = False

    def sprite(self, t, name, gain=0.0, zone=None):
        ys, xs = np.where(self.al)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        nc, nt, nl = t.pad_
        ids = list(range(1, nc)) + (list(range(T.ART, T.ART + (nt if zone == "top" else nl))) if zone else [])
        cols = [E.TABLE[i] if not (zone == "low" and i >= T.ART) else t.low_art[i - T.ART] for i in ids]
        keep = E.PAL_LAB
        E.PAL_LAB = E.oklab(np.array(cols, np.float32) / 255.0)
        a = self.rgb[y0:y1, x0:x1]
        q = E.quantise(np.pad(a, ((0, -a.shape[0] % 4), (0, -a.shape[1] % 4), (0, 0)), mode="edge"), gain)[:a.shape[0], :a.shape[1]]
        E.PAL_LAB = keep
        t.sprites[name] = dict(x=int(x0), y=int(y0), px=np.where(self.al[y0:y1, x0:x1], np.array(ids, np.uint8)[q], 0).astype(np.uint8))
        return name


def arm(t, pts, r0, r1, s0=0.0, under=1, shadow=True, by=(3.0, 4.0), power=0.85, hole=0, cream=0.80, root=0):
    """One arm in whole pixels: rounded, freckled, wet, with its suckers along the side `under` (+1 right of the way out).
    hole: it comes out of the dark over this many units."""
    pad = isinstance(t, Pad)
    P = curve(pts)
    w = E.bwin(pts, max(r0, r1) + 18, "w")
    X, Y = E.XW[w], E.YW[w]
    if shadow and not pad:
        d, s, side, ux, uy, L, r = field_arm(X - by[0], Y - by[1], P, r0, r1, power)
        q = (d < r + 0.4).astype(np.float32)
        np.maximum(t.sh[w], q, out=t.sh[w])
        sl = (slice(w[0].start * 2, w[0].stop * 2), slice(w[1].start * 2, w[1].stop * 2))
        t.paint(sl, np.repeat(np.repeat(q, 2, 0), 2, 1) * 0.50, (0.10, 0.03, 0.22))
        lit_ = (t.lab[w] >= t.skin0) & (t.lab[w] < t.skin0 + NP * 4) & (q > 0)      # his shade on another arm of his own
        k = (t.lab[w] - t.skin0) % 4
        t.lab[w][lit_ & (k > 0)] -= k[lit_ & (k > 0)].astype(np.uint8)
    d, s, side, ux, uy, L, r = field_arm(X, Y, P, r0, r1, power)
    if hole:                                                                   # the hole he comes out of: a crust, and the dark
        q = E.sd_ell(X, Y, (P[1][0], P[1][1]), r0 + 4.5, r0 + 3.5) + (S.noise(X, Y, 6, int(L)) - 0.5) * 3
        wpaint(t, w, q < 4.6, INK)
        wpaint(t, w, q < 3.4, E.rc("pink", np.clip(0.60 - 0.45 * lit2(q, 99), 0, 1)))
        wpaint(t, w, q < 0.6, INK)
        d = np.where(s < 1.5, 99, d)
    if root > 8:
        d = np.where(s < 0.7, 99, d)
    u = np.clip(d / r, 0, 1)
    nx, ny = -uy * side * u, ux * side * u
    l_ = nx * LX + ny * LY + np.sqrt(np.clip(1 - u * u, 0, 1)) * LZ
    body = d < r
    b = S.bayer(X.shape, w) - 0.5
    tone = np.clip(0.13 + 1.08 * l_, 0, 1)
    k = np.clip(np.floor(tone * 3 + b * 0.45), 0, 2).astype(int)
    q = side * d * under
    pit = np.maximum(9.0, r * 2.1)
    for row, off in ((-0.44, 0.0), (0.04, 0.5), (-0.10, 0.23)):                                # freckles: rings, two rows, by turns
        c = (np.floor(s / pit - off) + 0.5 + off) * pit
        h = S.hash2(np.floor(s / pit - off), 3 + 7 * off, 4)
        rr = np.hypot(s - c, q - row * r)
        big = np.clip(r * 0.36, 1.4, 4.4) * (0.30 + 0.85 * h) * (0.55 if off == 0.23 else 1)
        k = np.where(body & (rr < big) & ((rr > big - 1.6) | (big < 2.1)) & (h > 0.18) & (r > 3), 3, k)
    ph = np.floor((s + s0) / WAVE * NP + b * 0.9).astype(int) % NP
    wp(t, w, (d < r + 1.25) & (s >= root), INK)
    m = body.copy()
    strip = body & (q > r * 0.40)                                              # the pale underside and the suckers
    m &= ~strip
    wp(t, w, strip, np.where((tone > 0.42)[..., None], E.rc("orange", cream), E.rc("pink", 0.42)))
    sp = np.maximum(4.0, r * 0.86)
    pr = np.arange(0, L + 1, 0.5)                                              # suckers sit closer as he thins
    rr_ = r0 + (r1 - r0) * np.clip(pr / L, 0, 1) ** power
    cnt = np.concatenate([[0], np.cumsum(0.5 / np.maximum(4.0, rr_ * 0.86))])[:-1]
    f = np.interp(s, pr, cnt)
    c = s + (np.floor(f) + 0.5 - f) * sp
    rad = np.clip(sp * 0.44, 1.5, 4.2)
    rr = np.hypot(s - c, q - r * 0.74)
    wp(t, w, (rr < rad + 0.9) & (d < r + 1.8) & (q > 0) & (s >= root * 0.8), E.rc("rust", 0.10))
    wp(t, w, (rr < rad) & (d < r + 1.1) & (q > 0), E.rc("sand", 1.0))
    wp(t, w, (rr < rad) & (rr > rad - 1.1) & (d < r + 1.1) & (q > 0) & (l_ < 0.5) & (r > 6), E.rc("pink", 0.80))
    wp(t, w, (np.hypot(s - c - 0.3, q - r * 0.74 - 0.3) < rad * 0.45) & (r > 5.0), E.rc("pink", 0.45))
    if pad:
        t.skin(w, m, ph, k)
    else:
        t.lab[w][m] = (t.skin0 + ph * 4 + k)[m]
        t.cover[w[0].start * 2:w[0].stop * 2, w[1].start * 2:w[1].stop * 2][E.scale_mask(m, 2, 2)] = 1
    g = body & (l_ > 0.92) & (S.noise(s, s * 0 + L, 9, 2) > 0.42) & (q < r * 0.36) & (r > 2.5)      # wet: a broken line of light
    wp(t, w, g, E.rc("sand", 1.0))
    if hole:
        wp(t, w, (d < r + 1.25) & (s + 3 * b < 4), INK)
        wp(t, w, body & (s < 10) & ((X.astype(int) + (Y / A).astype(int)) % 2 == 0), INK)
    return P


def wp(t, w, m, c):
    (t.wp if isinstance(t, Pad) else lambda *a: wpaint(t, *a))(w, m, c)


# ===================================================================== the layout ==
LEFT = [(-14, 97), (40, 101), (100, 100), (146, 94), (166, 82), (180, 70)]               # under the sign's rock, right to the reef's crest
LWALL = [(20, 101), (16, 116), (26, 134), (66, 148), (72, 158), (56, 169), (34, 180), (25, 196), (23, 224), (22, 252), (26, 272), (40, 290), (74, 299), (78, 309), (62, 320),
         (36, 331), (23, 348), (21, 374), (20, 396), (20, 416), (16, 440), (15, 480), (13, 520), (13, 560), (22, 600), (40, 640)]
RWALL = [(300, 88), (292, 104), (282, 122), (254, 140), (246, 152), (256, 166), (271, 178), (277, 196), (277, 226), (284, 250), (286, 270), (254, 286), (244, 298), (256, 311),
         (274, 317), (290, 322), (296, 366), (292, 376), (300, 396), (304, 420), (304, 450), (306, 480), (307, 520), (307, 560), (298, 600), (280, 640)]
FINS = {  # key: pivot, length, rest, up, look
    "left": ((104, 545), 46, 25, -27, "main"), "right": ((216, 545), 46, 155, 207, "main"),
    "left2": ((17, 485), 36, 33, -24, "lime"), "right2": ((303, 485), 36, 147, 204, "tartan"),
    "left3": ((27, 402), 40, 25, -28, "duck"), "right3": ((292, 384), 42, 155, 208, "frog"),
    "left4": ((29, 262), 42, 24, -28, "pink"), "right4": ((277, 246), 42, 156, 208, "orange")}
ARMS = {  # key: points out from the head, thick at the root, at the end, the side its suckers are on, where its wave starts
    "left": ([(132, 622), (92, 622), (65, 603), (53, 567), (52, 531), (60, 509), (75, 509), (87, 527), (104, 545)], 12.5, 7.4, 1, HEAD_S),
    "right": ([(188, 622), (228, 622), (255, 603), (267, 567), (268, 531), (260, 509), (245, 509), (233, 527), (216, 545)], 12.5, 7.4, -1, HEAD_S),
    "left2": ([(120, 636), (66, 637), (26, 620), (7, 584), (3, 540), (4, 506), (17, 485)], 11, 6.6, 1, HEAD_S + 14),
    "right2": ([(200, 636), (254, 637), (294, 620), (313, 584), (317, 540), (316, 506), (303, 485)], 11, 6.6, -1, HEAD_S + 14),
    "left3": ([(44, 310), (18, 318), (8, 340), (9, 366), (8, 388), (27, 402)], 8.6, 6.6, 1, 470.0),
    "right3": ([(306, 466), (313, 444), (308, 424), (313, 402), (292, 384)], 8.6, 6.6, -1, 300.0),
    "left4": ([(44, 156), (20, 164), (9, 186), (11, 212), (8, 240), (29, 262)], 8.6, 6.6, 1, 700.0),
    "right4": ([(292, 292), (311, 276), (314, 240), (313, 190), (312, 146), (299, 122), (285, 140), (289, 172), (290, 212), (277, 246)], 9.0, 6.4, -1, 620.0)}
BOARD = ((206, 114), (254, 6))                                               # tail, nose
URCH = [(146, 176, 12.5), (204, 192, 13.5), (152, 222, 12.0)]
STAR = (86, 214)


def ground(t):
    """The reef, and the floor's field: t.fl < 0 on the floor (whole pixels, true units)."""
    lw, rw = curve(LWALL, 5), curve(RWALL, 5)
    top = [(-14, 100 * A), (-14, -20), (334, -20), (334, 74 * A)]
    poly = top + [tuple(p) for p in rw] + [tuple(p) for p in lw[::-1]]
    X, Y = E.XW, E.YW
    fl = E.sd_poly(X + (S.noise(X, Y, 15, 7) - 0.5) * 5, Y + (S.noise(X, Y, 15, 8) - 0.5) * 5, poly) + (S.noise(X, Y, 11, 5) - 0.5) * 3.2
    t.fl = fl
    big = np.repeat(np.repeat(fl, 2, 0), 2, 1)
    big = (big + np.roll(big, 1, 0) + np.roll(big, 1, 1) + np.roll(np.roll(big, 1, 0), 1, 1)) / 4
    XM, YM = E.XM, E.YM
    # three corals grow over it, each its own way: star coral (violet), brain coral (pink), knobs (orange)
    kind = S.fnoise(XM + 40, YM, 74, 21, 2) + 0.05 * (S.noise(XM, YM, 7, 6) - 0.5)
    a1, a2 = S.cells(XM, YM, 7.4, 3)
    b1, b2 = S.cells(XM + 4 * S.noise(XM, YM, 9, 1), YM, 12, 9)
    wv = S.fnoise(XM, YM, 15, 11, 2)
    maze = np.abs(((wv * 6.5) % 1.0) - 0.5) * 2
    H1 = 2.2 * np.clip(1.1 - a1 * 1.7, 0, 1) - 2.6 * (a1 < 0.17)
    H2 = 2.6 * E.smooth(0.15, 0.6, maze)
    H3 = 4.4 * np.sqrt(np.clip(1 - b1 * b1 * 1.7, 0, 1))
    k1, k3 = kind < 0.44, kind > 0.60
    swell = 6 * S.noise(XM, YM, 26, 33)
    H = np.where(k1, H1, np.where(k3, H3, H2)) + swell + 5 * E.smooth(0, 8, big)
    gy, gx = np.gradient(H, E.DY, E.DX)
    v = 0.44 - 0.34 * (gx * -LX * 0.9 + gy * -LY)
    v = v - 0.24 * np.where(k1, a1 < 0.17, np.where(k3, np.clip(1 - (b2 - b1) * 5, 0, 1), maze < 0.22)) + 0.30 * np.clip(S.caustic(XM, YM, 26, 4, 3.4) - 0.25, 0, 1)
    v = v - 0.10 * E.smooth(8, 26, big)
    rock = np.where(k1[..., None], E.rc("violet", np.clip(v + 0.04, 0, 1)), np.where(k3[..., None], E.rc("orange", np.clip(v * 0.92, 0, 1)), E.rc("pink", np.clip(v * 0.90, 0, 1))))
    reef = big > 0
    full = E.FULL
    t.paint(full, E.aa(-big - 1.2), INK, cover=True)
    t.paint(full, E.aa(-big), rock, cover=True)
    # the lip: a crust of pale coral all along the edge, so that one sees what the ball meets
    lip = big - 5.4 - 1.4 * S.noise(XM, YM, 6, 31)
    lv = np.clip(0.62 + 0.42 * lit(-big, 1e6) * np.clip(1 - big / 4.5, 0, 1) + 0.18 * (np.clip(big / 5, 0, 1) - 0.5), 0.05, 1)
    t.paint(full, E.aa(lip - 0.9) * reef, E.rc("pink", 0.04))
    t.paint(full, E.aa(lip) * reef, np.where((S.noise(XM, YM, 7, 12) > 0.80)[..., None], E.rc("orange", lv), E.rc("pink", np.clip(lv * 0.92 + 0.10, 0, 1))))
    for k in (2, 4):                                                          # the reef's shade on the floor
        sh = np.full(fl.shape, 99.0, np.float32)
        sh[k:, k:] = -fl[:-k, :-k]
        t.sh = np.maximum(t.sh, (sh < 0.5).astype(np.float32))


# ------------------------------------------------------------------- coral, by kinds --
def brain(t, c, r, ramp="pink", seed=1):
    """A boulder of brain coral: a maze of ridges over a ball."""
    sl = E.bwin([c], r + 8)
    X, Y = E.XM[sl], E.YM[sl]
    x, y = X - c[0], Y - c[1] * A
    q = np.hypot(x, y) / r
    d = (q - 1) * r + (S.noise(X, Y, 11, seed) - 0.5) * r * 0.55 + (S.noise(X, Y, 5, seed) - 0.5) * 1.5
    z = np.sqrt(np.clip(1 - q * q, 0, 1))
    k = 1 / np.clip(0.45 + 0.55 * z, 0.4, 1)                                    # the pattern closes up toward the edge
    wv = S.noise(x * k + 60 + 30 * seed, y * k + 60, 7.5, seed) * 0.7 + S.noise(x * k + 90, y * k + 60, 4.0, seed + 3) * 0.3
    maze = np.abs(((wv * 4.6) % 1.0) - 0.5) * 2
    l_ = x / r * LX + y / r * LY + z * LZ
    v = 0.14 + 0.72 * np.clip(l_, 0, 1) + 0.10 - 0.30 * (maze < 0.34) + 0.10 * (maze > 0.7)
    solid(t, sl, d, E.rc(ramp, np.clip(v, 0, 1)), by=(3, 4))


def tubes(t, c, n, ramp="violet", seed=1, r=5.0, spread=11):
    rng = np.random.default_rng(seed)
    pts = sorted([(c[0] + rng.uniform(-spread, spread), c[1] + rng.uniform(-spread, spread) * 0.8, r * rng.uniform(0.7, 1.15)) for _ in range(n)], key=lambda p: p[1])
    for x, y, q in pts:
        sl = E.bwin([(x, y)], q + 8)
        X, Y = E.XM[sl], E.YM[sl]
        d = E.sd_seg(X, Y, (x, y * A), (x + 1.5, y * A + q * 1.6)) - q
        solid(t, sl, d, E.rc(ramp, np.clip(0.50 + 0.42 * lit(d, 4), 0, 1)), by=(2, 2))
        h = E.sd_ell(X, Y, (x, y * A), q * 0.80, q * 0.70)
        t.paint(sl, E.aa(h), E.rc(ramp, 0.95), cover=True)
        h = E.sd_ell(X, Y, (x + 0.2, y * A + 0.3), q * 0.52, q * 0.44)
        t.paint(sl, E.aa(h), E.rc("ink", 0.2), cover=True)


def branch(t, c, size, ramp="orange", seed=1, turn=-90, n=5):
    """Staghorn: a fan of round-ended branches with pale tips."""
    rng = np.random.default_rng(seed)
    segs = []

    def grow(p, a, ln, w, k):
        q = (p[0] + ln * math.cos(a), p[1] + ln * math.sin(a))
        segs.append((p, q, w, k))
        if k:
            for da in (-0.55, 0.45):
                grow(q, a + da + rng.uniform(-0.18, 0.18), ln * rng.uniform(0.62, 0.82), w * 0.80, k - 1)
    c_ = E.T(c)
    for j in range(n):
        grow(c_, math.radians(turn + (j - (n - 1) / 2) * 150 / n), size * 0.42, size * 0.085, 2)
    sl = E.bwin([c], size * 1.25 + 4)
    X, Y = E.XM[sl], E.YM[sl]
    d = np.full(X.shape, 99.0, np.float32)
    tip = d.copy()
    for a, b, w, k in segs:
        d = np.minimum(d, E.sd_seg(X, Y, a, b) - w)
        if not k:
            tip = np.minimum(tip, np.hypot(X - b[0], Y - b[1]) - w * 1.1)
    v = np.where(tip < 0, 0.98, 0.52) + 0.36 * lit(d, 2.4)
    solid(t, sl, d, E.rc(ramp, np.clip(v, 0, 1)), by=(2, 3), line=1.0)


def plates(t, c, r, ramp="orange", seed=1):
    """Table coral: a stack of frilled shelves, light at their rims."""
    for k, (dx, dy, f) in enumerate(((0, 0, 1.0), (-1.5, -2.5, 0.70), (-2.5, -4.5, 0.40))):
        p = (c[0] + dx, c[1] + dy)
        sl = E.bwin([p], r + 8)
        X, Y = E.XM[sl] - p[0], E.YM[sl] - p[1] * A
        th = np.arctan2(Y, X)
        rr = r * f * (1 + 0.09 * np.sin(th * 7 + seed + k) + 0.05 * np.sin(th * 13 + k))
        d = np.hypot(X, Y) - rr
        v = 0.42 + 0.10 * np.cos(np.hypot(X, Y) * 1.6) + 0.45 * np.clip(1 + d / 2.4, 0, 1) + 0.12 * lit(d, 9)
        solid(t, sl, d, E.rc(ramp, np.clip(v, 0, 1)), by=(2, 3))


def corals(t):
    brain(t, (6, 142), 15, "orange", 2)
    tubes(t, (34, 144), 6, "violet", 3, 4.8, 9)
    branch(t, (62, 162), 17, "orange", 24, -80)
    plates(t, (62, 304), 14, "orange", 4)
    tubes(t, (12, 306), 6, "violet", 5, 4.8, 9)
    branch(t, (5, 292), 20, "pink", 6, -70)
    brain(t, (272, 143), 12, "pink", 7)
    tubes(t, (258, 154), 5, "orange", 27, 4.4, 8)
    plates(t, (263, 299), 14, "violet", 8)
    brain(t, (302, 310), 12, "orange", 9)
    branch(t, (300, 108), 20, "orange", 10, -110)
    tubes(t, (300, 196), 5, "pink", 14, 3.8, 5)
    plates(t, (302, 232), 7, "orange", 15)
    tubes(t, (6, 424), 5, "orange", 11, 4.2, 6)
    tubes(t, (314, 484), 4, "violet", 12, 4.2, 6)
    branch(t, (4, 470), 17, "pink", 13, -60)


def litter(t):
    """What lies on the sand: weed, pebbles, small shells. Low things, no walls: the ball rolls over them."""
    rng = np.random.default_rng(12)
    for x, y, n, h in ((44, 240, 6, 15), (250, 214, 6, 14), (250, 288, 7, 15), (40, 400, 0, 0), (232, 402, 6, 14), (140, 300, 6, 14), (40, 132, 6, 13), (282, 440, 5, 14),
                       (38, 452, 6, 15), (128, 404, 5, 12), (116, 196, 5, 12), (236, 330, 0, 0), (262, 470, 5, 12)):
        w = E.bwin([(x, y)], h + 12, "w")
        X, Y = E.XW[w], E.YW[w]
        for k in range(n):
            bx, by = x + rng.uniform(-7, 7), y * A + rng.uniform(-3, 5)
            a = -math.pi / 2 + rng.uniform(-0.5, 0.7)
            pts = [(bx, by)]
            for j in range(4):
                a += rng.uniform(-0.45, 0.5)
                pts.append((pts[-1][0] + math.cos(a) * h / 4, pts[-1][1] + math.sin(a) * h / 4))
            d = E.sd_pline(X, Y, pts)
            np.maximum(t.sh[w], (E.sd_pline(X - 3, Y - 3, pts) < 1.2).astype(np.float32), out=t.sh[w])
            wpaint(t, w, d < 1.5, E.rc("green", 0.0))
            wpaint(t, w, d < 0.75, np.where(((Y - pts[-1][1]) < h * 0.4)[..., None], E.rc("green", 0.72), E.rc("green", 0.40)))
    fl = t.fl
    for k in range(150):
        x, y = rng.uniform(16, 304), rng.uniform(112, 560)
        if fl[int(y), int(x)] > -9 or t.lab[int(y), int(x)] or t.cover[int(y) * 2, int(x) * 2] > 0:
            continue
        r = rng.uniform(1.2, 2.7)
        w = E.bwin([(x, y)], 7, "w")
        X, Y = E.XW[w], E.YW[w]
        q = np.hypot((X - x) / 1.25, Y - y * A)
        np.maximum(t.sh[w], (np.hypot((X - x - 1.5) / 1.25, Y - y * A - 2) < r + 0.6).astype(np.float32), out=t.sh[w])
        rp = ("violet", "sand", "pink", "wall")[int(rng.integers(4))]
        wpaint(t, w, q < r + 0.7, E.rc(rp, 0.12))
        wpaint(t, w, q < r, np.where(((X - x) + (Y - y * A) < 0)[..., None], E.rc(rp, 0.92), E.rc(rp, 0.55)))


# ==================================================================== the things in the pool ==
def urchins(t):
    """Bumpers: a black star of spines with light running out along them (run "spine", 8 colours)."""
    ang = 30                                                                 # spines
    for j, (cx, cy, r) in enumerate(URCH):
        w = E.bwin([(cx, cy)], r + 12, "w")
        X, Y = E.XW[w] - cx, E.YW[w] - cy * A
        q, th = np.hypot(X, Y), np.arctan2(Y, X)
        f = np.abs((th * ang / TAU + 0.3 * j) % 1.0 - 0.5) * 2                   # 0 on a spine
        i = np.floor(th * ang / TAU + 0.3 * j)
        ln = r + 3 + 4.5 * S.hash2(i, i * 0, j + 3)
        hw = 1 - np.clip((q - r * 0.45) / (ln - r * 0.45), 0, 1)
        sp = (f < 0.10 + 0.72 * hw) & (q < ln)
        sh = np.zeros(sp.shape, np.float32)
        sh[3:, 3:] = sp[:-3, :-3]
        np.maximum(t.sh[w], sh, out=t.sh[w])
        out = sp.copy()
        out[1:] |= sp[:-1]
        out[:-1] |= sp[1:]
        out[:, 1:] |= sp[:, :-1]
        out[:, :-1] |= sp[:, 1:]
        wpaint(t, w, out, INK)
        t.lab[w][sp] = (t.spine0 + np.floor((q / 2.6 + (i % 2) * 2) % 8).astype(int))[sp]
        wpaint(t, w, sp & (f > 0.10 + 0.40 * hw) & (q < r), INK)
        b = q < r * 0.50
        z = X * LX + Y * LY
        wpaint(t, w, q < r * 0.50 + 1, INK)
        wpaint(t, w, b, np.where((z > 2.2)[..., None], E.rc("pink", 0.8), np.where((z > -1)[..., None], E.rc("violet", 0.55), E.rc("violet", 0.2))))
        t.lab[w][q < r * 0.24] = t.lamps0 + 5 + j


def star(t):
    """The sea-star: five arms to touch, each with its lamp."""
    c = STAR
    sl = E.bwin([c], 32)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * A
    q, th = np.hypot(X, Y) + 1e-6, np.arctan2(Y, X) + math.pi / 2 + 0.16
    k = np.round(th / (TAU / 5))
    da = th - k * TAU / 5 + 0.05 * np.sin(q / 5)
    al, ac = q * np.cos(da), q * np.sin(da)
    d = np.maximum(np.abs(ac) - (8.8 - 0.30 * al), al - 25) * 0.95
    d = np.minimum(np.where(al > 19.5, np.hypot(al - 19.5, ac) - 3.2, d), q - 8)
    v = 0.60 + 0.40 * lit(d, 5) - 0.08 * np.abs(ac) / 5
    dots = (np.hypot((al + 1.5) % 4.6 - 2.3, np.abs(ac) - (6.4 - 0.27 * al)) < 1.0) & (d < -1)
    solid(t, sl, d, E.rc("orange", np.clip(v, 0, 1)), by=(3, 4))
    t.paint(sl, dots * 1.0, E.rc("orange", 1.0))
    t.paint(sl, E.aa(q - 5.0), E.rc("orange", 0.26), cover=True)
    t.paint(sl, E.aa(q - 3.8), E.rc("orange", 0.95), cover=True)
    w = E.bwin([c], 32, "w")
    X, Y = E.XW[w] - c[0], E.YW[w] - c[1] * A
    q, th = np.hypot(X, Y) + 1e-6, np.arctan2(Y, X) + math.pi / 2 + 0.16
    k = np.round(th / (TAU / 5)).astype(int)
    da = th - k * TAU / 5
    m = (np.hypot(q * np.cos(da) - 12.6, q * np.sin(da) * 1.9) < 4.3)
    t.lab[w][m] = (t.lamps0 + k % 5)[m]


def shell(t, c, r, idx, turn=-90):
    """A scallop let into the sand: a lamp with ribs."""
    w = E.bwin([c], r + 5, "w")
    X, Y = E.XW[w] - c[0], E.YW[w] - c[1] * A
    a = math.radians(turn)
    s, n = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
    s = s + r * 0.7
    q, th = np.hypot(s, n), np.arctan2(n, s)
    rim = r * 1.55 * (1 + 0.06 * np.cos(th * 11)) * np.cos(np.clip(th, -1.2, 1.2)) ** 0.35
    d = np.where(np.abs(th) < 1.15, q - rim, 9)
    d = np.minimum(d, np.maximum(np.abs(n) - r * 0.42, np.abs(s) - 1.8))
    wpaint(t, w, d < 1.2, INK)
    rib = np.abs(np.sin(th * 5.5)) < 0.30
    m = d < 0
    t.lab[w][m] = idx
    wpaint(t, w, m & rib & (q > r * 0.4), E.rc("wall", 1.0))


def anemones(t):
    """The meadow: soft fingers with bulbs at their ends; a wave of light goes over them (run "spine")."""
    rng = np.random.default_rng(5)
    tufts = [(62, 346, 17, "orange"), (100, 340, 16, "pink"), (84, 366, 18, "green"), (122, 362, 14, "orange"), (52, 374, 12, "pink")]
    for x, y, r, rp in sorted(tufts, key=lambda p: p[1]):
        w = E.bwin([(x, y)], r + 16, "w")
        X, Y = E.XW[w], E.YW[w]
        q = np.hypot((X - x - 4) / 1.1, Y - y * A - 6) - r - 3
        np.maximum(t.sh[w], (q < 0).astype(np.float32), out=t.sh[w])
        foot = E.sd_ell(X, Y, (x, y * A + 5), r * 0.8, r * 0.62)
        wpaint(t, w, foot < 1.2, INK)
        wpaint(t, w, foot < 0, E.rc(rp, np.clip(0.42 - 0.02 * (X - x), 0, 1)))
        P = [(x + math.cos(a) * r * f, y * A + math.sin(a) * r * f * 0.72 - 3, a, f) for f, n in ((0.98, 15), (0.66, 11), (0.30, 6), (0, 1)) for a in np.arange(n) * TAU / n + f * 5]
        for bx, by, a, f in sorted(P, key=lambda p: p[1]):
            tx, ty = bx + math.cos(a) * f * 4 + 1.2 + rng.uniform(-1, 1), by - 5.5 + math.sin(a) * f * 3 + rng.uniform(-1, 1)
            ox, oy = x + (bx - x) * 0.5, y * A + (by - y * A) * 0.5
            d = E.sd_seg(X, Y, (ox, oy), (tx, ty)) - 1.5
            qb = np.hypot(X - tx, Y - ty)
            wpaint(t, w, (d < 1.0) | (qb < 3.4), E.rc(rp, 0.02))
            wpaint(t, w, d < 0, np.where((X < (ox + tx) / 2 + 0.3)[..., None], E.rc(rp, 0.72), E.rc(rp, 0.46)))
            i = t.spine0 + int((tx + 0.4 * ty) / 6.0) % 8
            m = qb < 2.5
            wpaint(t, w, m, E.rc(rp, 0.8))
            t.lab[w][m] = i
            wpaint(t, w, np.hypot(X - tx + 0.8, Y - ty + 0.8) < 0.8, E.rc("wall", 1.0))


def bottle(t):
    c, a = (170, 326), math.radians(-9)
    sl = E.bwin([c], 48)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * A
    s, n = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
    f = np.clip((s + 16) / 14, 0, 1)
    f = f * f * (3 - 2 * f)
    half = 6.0 + 7.6 * f
    d = np.maximum(np.abs(n) - half, np.abs(s) - 36)
    d = np.where(s > 30, np.maximum(np.hypot(np.maximum(s - 30, 0), np.maximum(np.abs(n) - 7.6, 0)) - 6, d), d)
    e = n / half
    v = 0.40 + 0.25 * e + 0.35 * np.clip(np.abs(e) * 3 - 2.1, 0, 1)
    rgb = E.rc("green", np.clip(v, 0, 1))
    rgb = np.where(((e > -0.62) & (e < -0.36) & (s > -10) & (s < 28))[..., None], E.rc("wall", 1.0), rgb)
    rgb = np.where(((e > -0.62) & (e < -0.36) & (s < -20))[..., None], E.rc("wall", 0.9), rgb)
    rgb = np.where(((e > 0.60) & (e < 0.74) & (s > -4) & (s < 24))[..., None], E.rc("green", 1.0), rgb)
    rgb = np.where((np.abs(s + 31) < 2.0)[..., None], E.rc("green", 0.95 - 0.5 * (e > 0.1)), rgb)
    lab = (np.abs(s - 13) < 9.5) & (e > -0.25) & (e < 0.55)
    rgb = np.where(lab[..., None], E.rc("sand", 0.95 - 0.2 * (np.abs(s - 13) > 8.4)), rgb)
    rgb = np.where((lab & (np.abs(n - 1.6) < 0.7) & (np.abs(s - 13) < 6.5))[..., None], E.rc("red", 0.6), rgb)
    solid(t, sl, d, rgb, by=(3, 4))


def cave(t):
    """The moray's front door."""
    w = (300, 344)
    sl = E.mwin(256, 306, 320, 378)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_ell(X, Y, (w[0] + 6, w[1] * A), 26, 25) + (S.noise(X, Y, 9, 3) - 0.5) * 5
    t.paint(sl, E.aa(d - 5.5), INK, cover=True)
    t.paint(sl, E.aa(d - 4.2), E.rc("violet", np.clip(0.55 - 0.45 * lit(d, 99) + 0.2 * (S.noise(X, Y, 4, 6) - 0.5), 0, 1)), cover=True)
    t.paint(sl, E.aa(d), E.rc("ink", np.clip(1.1 + d / 14, 0, 1)), cover=True)
    t.paint(sl, E.aa(d + 4), INK, cover=True)


def blowhole(t):
    c = (204, 274)
    sl = E.bwin([c], 26)
    X, Y = E.XM[sl], E.YM[sl]
    q = np.hypot(X - c[0], Y - c[1] * A) + (S.noise(X, Y, 7, 8) - 0.5) * 4
    d = np.maximum(q - 16, -99)
    v = 0.5 + 0.42 * lit(np.maximum(q - 16, 9.5 - q), 4)
    solid(t, sl, d, E.rc("violet", np.clip(v + 0.2 * (S.noise(X, Y, 3, 2) - 0.5), 0, 1)))
    t.paint(sl, E.aa(q - 9.5), INK, cover=True)
    w = E.bwin([c], 20, "w")
    qq = np.hypot(E.XW[w] - c[0], E.YW[w] - c[1] * A)
    t.lab[w][qq < 8] = (t.spine0 + np.floor(qq / 1.1).astype(int) % 8)[qq < 8]


def helmet(t):
    """Display 2: the faceplate of an old copper diving helmet, sunk to its collar in the sand."""
    x0, y0 = 96, 432
    sl = E.mwin(56, 394, 264, 508)
    X, Y = E.XM[sl], E.YM[sl]
    # side windows, half round the corner
    for sx in (-1, 1):
        c = (160 + sx * 84, 456 * A)
        q = E.sd_ell(X, Y, c, 13, 17)
        solid(t, sl, q, E.rc("brass", np.clip(0.55 + 0.45 * lit(q, 4), 0, 1)), by=(4, 5))
        h = E.sd_ell(X, Y, (c[0] + sx * 1.5, c[1]), 8, 11.5)
        t.paint(sl, E.aa(h - 1), INK, cover=True)
        t.paint(sl, E.aa(h), E.rc("blue", np.clip(0.35 - 0.05 * (X - c[0] + Y - c[1]), 0, 1)), cover=True)
        for o in (-4, 4):
            t.paint(sl, E.aa(np.maximum(np.abs(Y - c[1] - o) - 0.9, h)), E.rc("brass", 0.75), cover=True)
    dome = np.maximum(E.sd_ell(X, Y, (160, 470 * A), 80, 78), Y - 486 * A)
    nx, ny = (X - 160) / 80, (Y - 470 * A) / 78
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    v = 0.12 + 0.80 * np.clip(nx * LX + ny * LY + nz * LZ, 0, 1) + 0.12 * (S.fnoise(X, Y, 14, 4) - 0.5) * 2
    v = v + 0.30 * (np.abs(np.hypot((X - 132) / 1.8, Y - 412 * A) - 9) < 1.2) * (Y < 412 * A) * (X < 134)
    rgb = E.rc("brass", np.clip(v, 0, 1))
    ver = (S.fnoise(X, Y, 13, 9) + 0.10 * ny > 0.60)
    rgb = np.where(ver[..., None], E.rc("green", np.clip(v * 0.75 + 0.05, 0, 1)), rgb)
    solid(t, sl, dome, rgb, by=(5, 7))
    seam = np.abs(E.sd_ell(X, Y, (160, 470 * A), 66, 64)) - 0.6
    t.paint(sl, E.aa(np.maximum(seam, dome + 2)) * 0.8, E.rc("brass", 0.05), cover=True)
    for k in range(-5, 6):
        a = math.radians(-90 + k * 14)
        q = np.hypot(X - 160 - 73 * math.cos(a), Y - 470 * A - 71 * math.sin(a))
        t.paint(sl, E.aa(q - 2.3), INK, cover=True)
        t.paint(sl, E.aa(q - 1.6), E.rc("brass", 0.95), cover=True)
    # the lantern window on the crown, with its bars
    q = E.sd_ell(X, Y, (160, 416 * A), 15, 10)
    solid(t, sl, q - 3.0, E.rc("brass", np.clip(0.6 + 0.55 * lit(q - 3, 3), 0, 1)), by=(2, 3))
    t.paint(sl, E.aa(q - 0.8), INK, cover=True)
    t.paint(sl, E.aa(q), E.rc("blue", np.clip(0.5 - 0.05 * (X - 160) - 0.07 * (Y - 416 * A), 0, 1)), cover=True)
    for o in (-6, 0, 6):
        t.paint(sl, E.aa(np.maximum(np.abs(X - 160 - o) - 0.9, q)), E.rc("brass", 0.75), cover=True)
    # the collar, with its wing nuts
    col = E.sd_box(X, Y, 78, 485 * A, 242, 494 * A) - 2.0
    solid(t, sl, col, E.rc("brass", np.clip(0.60 + 0.5 * lit(col, 4) + 0.1 * (S.fnoise(X, Y, 9, 2) - 0.5), 0, 1)), by=(4, 5))
    for x in range(88, 240, 18):
        q = np.hypot(X - x, Y - 489.5 * A)
        t.paint(sl, E.aa(q - 3.4), INK, cover=True)
        t.paint(sl, E.aa(q - 2.5), E.rc("brass", np.clip(0.8 - 0.2 * (X - x + Y - 489.5 * A) / 2, 0, 1)), cover=True)
    # the window's ring
    b = E.sd_box(X, Y, x0 - 1, (y0 - 1) * A, x0 + 129, (y0 + 49) * A)
    ring = b - 5.5
    t.paint(sl, E.aa(ring - 1.4), INK, cover=True)
    t.paint(sl, E.aa(ring), E.rc("brass", np.clip(0.62 + 0.55 * lit(np.maximum(ring, -b), 2.8), 0, 1)), cover=True)
    t.paint(sl, E.aa(b), (0.02, 0.01, 0.03), cover=True)
    for x in (x0 - 3.5, x0 + 131.5):
        for y in (y0 + 5, y0 + 24, y0 + 43):
            q = np.hypot(X - x, Y - y * A)
            t.paint(sl, E.aa(q - 2.0), INK, cover=True)
            t.paint(sl, E.aa(q - 1.3), E.rc("brass", 0.95), cover=True)
    # who has moved in: barnacles, and weed on the collar
    for x, y, r in ((113, 419, 4.4), (122, 413, 3.4), (106, 425, 2.8), (207, 418, 4.0), (214, 424, 3.0)):
        q = np.hypot(X - x, Y - y * A)
        t.paint(sl, E.aa(q - r - 1), INK, cover=True)
        t.paint(sl, E.aa(q - r), E.rc("sand", np.clip(0.75 - 0.1 * (X - x + Y - y * A) + 0.2 * (np.sin(np.arctan2(Y - y * A, X - x) * 7) > 0.6), 0, 1)), cover=True)
        t.paint(sl, E.aa(q - r * 0.42), INK, cover=True)


def finlamps(t):
    """Six fins painted on stones under the helmet: the ones he has found are lit."""
    for k in range(6):
        c = (160 + (k - 2.5) * 23, 508)
        w = E.bwin([c], 15, "w")
        X, Y = E.XW[w] - c[0], E.YW[w] - c[1] * A
        st = E.sd_ell(X, Y, (0, 0), 10.2, 10.6)
        np.maximum(t.sh[w], (E.sd_ell(X, Y, (3, 4), 10.2, 10.6) < 0).astype(np.float32), out=t.sh[w])
        wpaint(t, w, st < 1.2, INK)
        wpaint(t, w, st < 0, E.rc("violet", np.clip(0.26 + 0.40 * lit2(st, 4), 0, 1)))
        y = Y + 7.6
        f = np.clip(y / 15, 0, 1)
        hw = 2.8 + 4.2 * E.smooth(0.25, 1, f)
        d = np.maximum(np.abs(X) - hw, np.maximum(-y, y - 15 + 1.8 * np.exp(-(X / 1.4) ** 2)))
        d = np.minimum(d, np.hypot(X, y - 1) - 3.0)
        wpaint(t, w, d < 0.9, INK)
        t.lab[w][d < 0] = t.fins0 + k


# ========================================================================= fins ==
def fin(look):
    """draw= for a flipper: a swim fin. Heel strap and pocket at the pivot, a blade that spreads, ribs, a soft notched tip."""
    PAL = dict(main=("yellow", 0.55, ("orange", 0.30), ("red", 0.9)), lime=("green", 0.95, ("green", 0.36), ("violet", 0.3)),
               pink=("pink", 0.62, ("pink", 0.16), ("violet", 0.35)), orange=("orange", 0.52, ("orange", 0.06), ("blue", 0.1)),
               duck=("blue", 0.62, ("blue", 0.02), ("yellow", 0.5)), frog=("ink", 0.75, ("wall", 0.18), ("ink", 0.0)), tartan=("red", 0.75, ("green", 0.20), ("green", 0.1)))
    ramp, base, rib, foot = PAL[look]

    def draw(X, Y, c, tip):
        vx, vy = tip[0] - c[0], tip[1] - c[1]
        L = math.hypot(vx, vy)
        ux, uy = vx / L, vy / L
        s, q = (X - c[0]) * ux + (Y - c[1]) * uy, -(X - c[0]) * uy + (Y - c[1]) * ux
        up = -1 if ux > 0 else 1                                                # which side of it is up on the glass
        f = np.clip(s / L, 0, 1)
        half = 6.6 + 6.0 * E.smooth(0.22, 1.0, f) - 1.0 * E.smooth(0.10, 0.28, f) * (1 - E.smooth(0.28, 0.5, f))
        end = L + 1.0 - 2.6 * np.exp(-(q / 2.6) ** 2) + 0.9 * np.cos(q / half * 3.0)
        d = np.maximum(np.abs(q) - half, np.maximum(-s - 6.6, s - end))
        d = np.where(s < 0, np.hypot(s, q) - 6.6, d)
        v = np.clip(base + 0.24 * (q * up / half) + 0.10 * (f - 0.5), 0, 1)
        rgb = E.rc(ramp, v)
        e = np.abs(q) / half
        if look == "tartan":
            a, b = (s % 8.5) / 8.5, ((q + 40) % 7.0) / 7.0
            rgb = np.where(((a < 0.36) ^ (b < 0.36))[..., None], E.rc("green", 0.42), np.where(((a < 0.36) & (b < 0.36))[..., None], E.rc("green", 0.0), rgb))
            rgb = np.where(((np.abs(a - 0.68) < 0.08) | (np.abs(b - 0.68) < 0.09))[..., None], E.rc("yellow", 0.8), rgb)
        elif look == "duck":
            x, y = (s - L * 0.70), q * up
            bd = np.minimum(E.sd_ell(x, y, (0.4, -1.6), 5.2, 3.5), np.hypot(x + 3.2, y - 2.8) - 2.7)
            bill = np.hypot((x + 6.4) / 1.6, y - 2.4) - 1.2
            rgb = np.where((np.abs(x) < 9.5)[..., None] & (d < -1.4)[..., None], E.rc("wall", 1.0), rgb)
            rgb = np.where((bd < 1.0)[..., None], E.rc("orange", 0.3), rgb)
            rgb = np.where((bd < 0)[..., None], E.rc("yellow", 0.75), rgb)
            rgb = np.where((bill < 0)[..., None], E.rc("red", 1.0), rgb)
            rgb = np.where((np.hypot(x + 3.8, y - 3.3) < 0.8)[..., None], INK, rgb)
        ribs = ((np.abs(e - 0.46) < 0.10) | ((np.abs(q) < 0.6) & (f > 0.55))) & (f > 0.36) & (s < end - 2.4)
        if look not in ("tartan", "duck"):
            rgb = np.where(ribs[..., None], E.rc(*rib), rgb)
        rgb = np.where(((e > 0.84) & (q * up > 0) & (f > 0.10))[..., None], E.rc(*rib), rgb)           # the shaded rail
        rgb = np.where(((e > 0.80) & (q * up < 0) & (s > 4))[..., None], E.rc(ramp if look != "frog" else "wall", 1.0 if look != "frog" else 0.42), rgb)     # and the lit one
        # the foot pocket: his tip is in it
        pk = np.hypot(s * 0.80 - 0.4, q) - 5.0
        rgb = np.where((pk < 1.1)[..., None], E.rc(*foot), rgb)
        rgb = np.where((pk < -0.4)[..., None], E.rc("rust", np.clip(0.62 - 0.11 * (X - c[0] + Y - c[1]) / 1.4, 0, 1)), rgb)
        rgb = np.where((np.hypot(X - c[0] + 1.6, Y - c[1] + 1.8) < 1.1)[..., None], E.rc("sand", 1.0), rgb)
        rgb = np.where(((np.abs(s - 6.6) < 1.1) & (e < 0.92))[..., None], E.rc(*foot), rgb)                   # the strap
        return d, np.clip(rgb, 0, 1)
    return draw


# ===================================================================== Ocho's head ==
HEAD = [(0, -39), (26, -36), (47, -23), (55, -5), (52, 13), (62, 34), (-62, 34), (-52, 13), (-55, -5), (-47, -23), (-26, -36)]       # from between his eyes, lines
HX, HY = 160, 611
EX, EY, REX, REY = 27.5, -7.5, 19.0, 17.0


def head(t, c=(HX, HY), z=1.0, tilt=0.0):
    """The big soft head, two bulges for eyes, freckles. On the table it is a canvas of 6 places x (5 tones, freckle)."""
    pad = isinstance(t, Pad)
    w = E.bwin([c], 74 * z + 6, "w")
    X0, Y0 = (E.XW[w] - c[0]) / z, (E.YW[w] - c[1] * A) / z
    X, Y = X0 * math.cos(tilt) + Y0 * math.sin(tilt), -X0 * math.sin(tilt) + Y0 * math.cos(tilt)
    dome = E.sd_poly(X, Y, [tuple(p) for p in curve(HEAD + [HEAD[0]], 4)][:-1])
    brow = [E.sd_ell(X, Y, (sg * EX, EY * A - 3), REX + 5.0, REY + 5.5) for sg in (-1, 1)]
    k = np.clip(5 - np.abs(np.minimum(*brow) - dome), 0, 9)
    d = np.minimum(dome, np.minimum(*brow)) - k * k / 20
    if not pad:
        q = np.zeros(d.shape, np.float32)
        q[4:, 4:] = (d[:-4, :-4] < 0)
        np.maximum(t.sh[w], q, out=t.sh[w])
    f = np.clip(-dome / 34, 0, 1)
    hz = 34 * np.sqrt(f * (2 - f))
    for b in brow:
        q = np.clip(-b / 13, 0, 1)
        hz = np.maximum(hz, 14 + 24 * np.sqrt(q * (2 - q)) * (b < 0)) * 0.6 + (hz + 10 * q) * 0.4
    for _ in range(2):
        hz = (hz + np.roll(hz, 1, 0) + np.roll(hz, -1, 0) + np.roll(hz, 1, 1) + np.roll(hz, -1, 1)) / 5
    gy, gx = np.gradient(hz, A / z, 1.0 / z)
    l_ = (-gx * LX - gy * LY + 0.85) / np.sqrt(gx * gx + gy * gy + 1.0)
    tone = np.clip(0.06 + 0.86 * l_ - 0.010 * np.clip(Y - 6, 0, 60), 0, 1)
    b = S.bayer(X.shape, w) - 0.5
    kk = np.clip(np.floor(tone * 5 + b * 0.7), 0, 4).astype(int)
    for x, y, r in ((1, -29, 4.8), (-13, -31, 3.2), (15, -29, 3.6), (0, -16, 3.2), (-7, -36, 1.8), (9, -36, 1.9), (-40, -21, 2.8), (43, -19, 3.0), (-30, -30, 2.2), (31, -30, 2.4),
                    (-50, 2, 2.4), (51, 2, 2.4), (-38, 19, 3.4), (40, 19, 3.0), (0, -5, 2.0), (-49, 14, 1.9), (49, 12, 1.8), (-24, 25, 2.2), (28, 26, 2.4)):
        rr = np.hypot(X - x, Y - y * A)
        kk = np.where((rr < r) & ((rr > r - 1.7) | (r < 2)), 5, kk)
    ph = np.floor((np.hypot(X * 0.95, Y + 40 * A)) / WAVE * NH + b * 0.9).astype(int) % NH
    wp(t, w, d < 1.4 / z, INK)
    m = d < 0
    if pad:
        t.wp(w, m, np.where((kk == 5)[..., None], E.rc(t.ramp, 0.12), E.rc(t.ramp, np.clip(kk / 4, 0, 1))))
    else:
        t.lab[w][m] = (t.head0 + ph * 6 + kk)[m]
    g = (np.abs(np.hypot(X / 1.25, Y + 2) - 34.0) < 1.0 / z) & (X < -10) & (X > -30) & (Y < -8) & (S.noise(X, Y, 5, 1) > 0.25) & m
    wp(t, w, g, E.rc("sand", 1.0))
    for sg in (-1, 1):
        wp(t, w, E.sd_ell(X, Y, (sg * EX, EY * A), REX, REY) < 1.3 / z, INK)


LIDS = dict(rust=("rust", 0.42, 0.72), pink=("pink", 0.60, 0.86), white=("wall", 0.62, 0.92), dark=("rust", 0.05, 0.35))


def face(p, c=(HX, HY), z=1.0, gaze=(0, 0), lid=0.30, slant=0.10, lids="rust", mouth="wry", small=1.0, low=0.0, tilt=0.0, eyes=(1, 1)):
    """His eyes and mouth on a pad. gaze: true units; lid: how far down, 0..1; slant > 0 is cross, < 0 is sorry; low: the lower lid."""
    w = E.bwin([c], 60 * z + 4, "w")
    X0, Y0 = (E.XW[w] - c[0]) / z, (E.YW[w] - c[1] * A) / z
    X, Y = X0 * math.cos(tilt) + Y0 * math.sin(tilt), -X0 * math.sin(tilt) + Y0 * math.cos(tilt)
    px = 1.0 / z
    rp, v0, v1 = LIDS[lids]
    for sg, op in zip((-1, 1), eyes):
        x, y = X - sg * EX, Y - EY * A
        q = E.sd_ell(X, Y, (sg * EX, EY * A), REX, REY)
        inn = q < 0
        gx, gy = gaze
        L = lid if op else 1.0
        ly = -REY + 2 * REY * L - slant * x * sg * 1.0 - 0.010 * x * x * (L < 0.9) + 1.0
        l2 = REY - 2 * REY * low + 0.012 * x * x
        f = np.where((y < ly + 5)[..., None], E.rc("wall", 0.55), E.rc("wall", 1.0))
        f = np.where((q > -2.0)[..., None] & (x + y > 0)[..., None], E.rc("wall", 0.75), f)
        iq = np.hypot(x - gx, y - gy)
        f = np.where((iq < 11.6 * small)[..., None], INK, f)
        th = np.arctan2(y - gy, x - gx)
        f = np.where((iq < 11.6 * small - 1.2 * px)[..., None], np.where((y - gy < -1)[..., None], E.rc("orange", 0.30), np.where((iq > 7.4 * small)[..., None] & (np.sin(th * 14) > 0.2)[..., None], E.rc("yellow", 0.4), E.rc("yellow", 0.62))), f)
        pu = np.hypot(np.maximum(np.abs(x - gx) - 4.4 * small, 0), y - gy) - 3.3 * small                                    # an octopus's pupil: a bar
        f = np.where((pu < 0)[..., None], INK, f)
        f = np.where((np.hypot(x - gx + 4.4, y - gy + 5.0) < 2.7)[..., None], E.rc("wall", 1.0), f)
        f = np.where((np.hypot(x - gx - 5.0, y - gy - 4.4) < 1.3)[..., None], E.rc("sand", 1.0), f)
        f = np.where((y < ly + 1.7 * px)[..., None], INK, f)
        f = np.where((y < ly)[..., None], np.where((x + 0.7 * y < -9)[..., None], E.rc(rp, v1), E.rc(rp, v0)), f)
        f = np.where(((np.abs(y - ly + 4.5 + 0.004 * x * x) < 0.7 * px) & (L > 0.25))[..., None], E.rc(rp, max(0, v0 - 0.3)), f)          # a fold in it: heavy
        f = np.where((y > l2 - 1.6 * px)[..., None], INK, f)
        f = np.where((y > l2)[..., None], E.rc(rp, v0), f)
        p.wp(w, inn, f)
    my = 17.5 * A
    if mouth == "wry":
        m = (np.abs(Y - (my + 2.0 - 0.10 * X - 0.016 * (X - 1) ** 2)) < 1.0) & (np.abs(X - 1) < 12)
        m |= np.hypot(X - 13.5, Y - (my - 2.6)) < 1.5
    elif mouth == "smile":
        m = (np.abs(Y - (my - 0.030 * X * X + 2.5)) < 1.1) & (np.abs(X) < 14)
        m |= (np.abs(np.abs(X) - 14) < 1.5) & (np.abs(Y - my + 3.5) < 1.5)
    elif mouth == "grin":
        a = np.maximum(-(Y - my + 4 + 0.012 * X * X), np.hypot(X / 1.55, Y - my + 4) - 10)
        p.wp(w, a < 1.2, INK)
        p.wp(w, a < 0, E.rc("red", 0.2))
        p.wp(w, (a < 0) & (Y > my + 1.5) & (np.hypot(X - 2, Y - my - 7) < 7), E.rc("pink", 0.65))
        return
    elif mouth == "o":
        a = E.sd_ell(X, Y, (0, my), 6.5, 6.0)
        p.wp(w, a < 1.3, INK)
        p.wp(w, a < -1, E.rc("red", 0.0))
        return
    else:
        m = (np.abs(Y - my + 0.25 * np.sin(X * 1.1) * 4) < 1.1) & (np.abs(X) < 10)
    p.wp(w, m, INK)


def den(t):
    """His hole: the sand breaks off at a crust, and under it is his own dark, with what he has collected."""
    sl = E.mwin(34, 556, 286, 640)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_ell(X, Y, (160, 644 * A), 116, 88) + (S.noise(X, Y, 14, 3) - 0.5) * 7
    t.paint(sl, E.aa(d - 5.8), INK, cover=True)
    t.paint(sl, E.aa(d - 4.6), E.rc("pink", np.clip(0.70 + 0.35 * lit(d - 5, 4) + 0.2 * (S.noise(X, Y, 4, 9) - 0.5), 0, 1)), cover=True)
    t.paint(sl, E.aa(d), INK, cover=True)
    a1, a2 = S.cells(X, Y, 13, 4)
    v = np.clip(-d / 60, 0, 1) * 0.9 + 0.35 * (0.5 - a1) - 0.35 * np.clip(1 - (a2 - a1) * 5, 0, 1)
    t.paint(sl, E.aa(d + 3), E.rc("den", np.clip(v, 0, 1)), cover=True)
    w = E.wwin(34, 560, 286, 640)
    X, Y = E.XW[w], E.YW[w]
    d = E.sd_ell(X, Y, (160, 644 * A), 116, 88)
    net = S.caustic(X, Y, 17, 7, 3.6)
    m = (d < -9) & (net > 0.34)
    t.lab[w][m] = (t.glim0 + (np.floor((X * 0.6 - Y) / 6 + 3 * S.noise(X, Y, 20, 5)).astype(int) % 8) + 8 * (net > 0.62))[m]


def treasures(t):
    """The collection: a teapot, a floppy disk, a pearl or two."""
    c = (87, 597)
    sl = E.bwin([c], 26)
    X, Y = E.XM[sl] - c[0], E.YM[sl] - c[1] * A
    h = np.abs(np.hypot(X + 12, Y) - 7) - 1.7
    solid(t, sl, h, E.rc("pot", 0.45), by=(2, 2))
    sp = E.sd_seg(X, Y, (8, 3), (19, -8)) - 2.6
    solid(t, sl, sp, E.rc("pot", np.clip(0.55 + 0.4 * lit(sp, 3), 0, 1)), by=(2, 2))
    b = E.sd_ell(X, Y, (0, 1), 13.5, 11)
    v = 0.50 + 0.5 * (X / 14 * LX + Y / 11 * LY) + 0.1 * np.sqrt(np.clip(1 - (X / 14) ** 2 - (Y / 11) ** 2, 0, 1))
    rgb = E.rc("pot", np.clip(v, 0, 1))
    fl = np.hypot(X - 1, Y - 2)
    pet = (fl < 6.2) & (np.cos(np.arctan2(Y - 2, X - 1) * 5) > -0.2)
    rgb = np.where(pet[..., None], E.rc("red", 1.0), rgb)
    rgb = np.where((fl < 2.2)[..., None], E.rc("yellow", 0.6), rgb)
    solid(t, sl, b, rgb, by=(2, 3))
    l_ = E.sd_ell(X, Y, (0, -9), 8, 3.4)
    solid(t, sl, l_, E.rc("pot", 0.72), by=(0, 1), sh=0)
    solid(t, sl, np.hypot(X, Y + 13.4) - 2.2, E.rc("yellow", 0.6), sh=0)
    # the disk he sits on when it rains: 5.25 inches of OS8088
    c, a = (234, 597), math.radians(12)
    sl = E.bwin([c], 26)
    X0, Y0 = E.XM[sl] - c[0], E.YM[sl] - c[1] * A
    X, Y = X0 * math.cos(a) + Y0 * math.sin(a), -X0 * math.sin(a) + Y0 * math.cos(a)
    b = E.sd_box(X, Y, -14, -14, 14, 14)
    rgb = E.rc("disk", np.where(b > -1.3, 0.66, 0.34))
    q = np.hypot(X, Y - 1)
    rgb = np.where((q < 5.2)[..., None], E.rc("disk", 0.0), rgb)
    rgb = np.where((q < 4.0)[..., None], E.rc("brass", 0.45), rgb)
    rgb = np.where((q < 2.4)[..., None], INK, rgb)
    rgb = np.where(((np.abs(X) < 1.3) & (Y > 7) & (Y < 12.5))[..., None], E.rc("brass", 0.4), rgb)
    rgb = np.where(((X > -12) & (X < 12) & (Y > -12.4) & (Y < -5.4))[..., None], E.rc("disk", 1.0), rgb)
    rgb = np.where(((X > -12) & (X < 12) & (Y > -12.4) & (Y < -11))[..., None], E.rc("red", 1.0), rgb)
    rgb = np.where(((np.abs(Y + 8.4) < 0.6) & (np.abs(X) < 9.5) & (np.sin(X * 2.4) > -0.3))[..., None], E.rc("blue", 0.0), rgb)
    solid(t, sl, b, rgb, by=(2, 3))


# ================================================================== sea and floor ==
def sea_colours(mood):
    P = {"low": [(0, 74, 124), (0, 124, 158), (60, 196, 196), (222, 252, 240)], "noon": [(0, 88, 158), (0, 146, 196), (74, 216, 214), (255, 255, 246)],
         "moon": [(6, 16, 62), (14, 38, 100), (52, 96, 164), (196, 214, 250)], "hunt": [(30, 18, 76), (52, 46, 120), (150, 96, 140), (255, 214, 160)], "gold": [(0, 84, 146), (0, 140, 178), (120, 214, 190), (255, 252, 226)]}[mood]

    def fn(p, v):
        c = K.grad(P, 0.04 + 0.90 * v)
        crest = max(0, 1 - p / 0.20)
        back = max(0, 1 - abs(p - 0.24) / 0.2)
        c = K.lerp(c, P[3], min(1, crest * (0.30 + 1.5 * v)))
        c = K.lerp(c, P[2], 0.6 * back * v)
        return K.lerp(c, P[0], 0.45 * max(0, 1 - abs(p - 0.88) / 0.16))
    return fn


FLOOR = {"low": [(10, 74, 104), (18, 142, 152), (58, 190, 178), (128, 220, 184), (206, 242, 204)],
         "noon": [(6, 80, 136), (8, 148, 186), (44, 204, 206), (138, 236, 210), (246, 252, 214)],
         "moon": [(8, 10, 44), (16, 34, 90), (28, 60, 124), (50, 94, 158), (112, 166, 216)],
         "hunt": [(26, 14, 62), (40, 48, 112), (54, 92, 142), (96, 146, 160), (246, 196, 120)],
         "gold": [(4, 60, 120), (4, 112, 160), (30, 160, 180), (120, 214, 190), (255, 246, 206)]}


def floor_colours(mood, dim=0.0):
    P = FLOOR[mood]
    hi = {"low": (255, 255, 240), "noon": (255, 255, 252), "moon": (216, 238, 255), "hunt": (255, 244, 190), "gold": (255, 255, 236)}[mood]

    def fn(p, v):
        c = K.grad(P, v)
        ray = max(0, 1 - abs((p + 0.5) % 1 - 0.5) / 0.20)
        c = K.lerp(c, hi, ray * ((0.10, 0.16, 0.26, 0.42, 1.0) if mood != "gold" else (0.25, 0.5, 0.65, 0.8, 1.0))[int(v * 4 + 0.5)])
        return K.lerp(K.lerp(c, P[max(0, int(v * 4 + 0.5) - 1)], 0.42 * max(0, 1 - abs(p - 0.52) / 0.34)), (20, 8, 40), dim)
    return fn


def waters(t):
    """The floor everywhere, and the surf over the top of it."""
    X, Y = E.XW, E.YW
    fl, H = t.fl, t.h
    rows = np.arange(H)[:, None]
    # how the floor lies: pale sand in the open, deeper by the walls, shade under things; the net of light is its top level
    lev = 0.52 + 0.75 * (S.fnoise(X, Y, 60, 3, 2) - 0.5) - 0.22 * E.smooth(-26, -4, fl)
    lev += 0.13 * np.exp(-((Y / A - 215) / 60) ** 2) - 0.13 * np.exp(-((Y / A - 352) / 48) ** 2)          # the urchins' pool is sand, the garden is weed
    lev += 0.16 * (S.ripple(X, Y, 7.0, 4, 14) - 0.35) * (S.noise(X, Y, 45, 6) > 0.45)
    lev += 0.12 * (S.noise(X, Y, 2.2, 5) > 0.88) - 0.14 * (S.noise(X, Y, 2.6, 15) > 0.90)
    lev = np.clip(lev, 0.25, 0.78)
    wx, wy = X + 10 * S.noise(X, Y, 24, 1), Y * 1.25 + 10 * S.noise(X, Y, 24, 2)
    d1, d2 = S.cells(wx, wy, 27, 6)
    e1, e2 = S.cells(wx, wy, 15, 26)
    calm = E.smooth(0.30, 0.62, S.fnoise(X, Y, 80, 77, 2))
    net = np.maximum(np.clip(1 - (d2 - d1) * (10.5 - 4.5 * calm), 0, 1), 0.72 * np.clip(1 - (e2 - e1) * 5.5, 0, 1) * (S.noise(X, Y, 34, 14) > 0.75 - 0.4 * calm))
    lev = np.where(net > 0.42, 1.0, np.where(net > 0.12, np.maximum(lev, 0.72), lev))
    lev = np.where(t.sh > 0.5, np.where(net > 0.5, 0.25, 0.0), lev)
    ph = 0.30 * (d2 - d1) + (0.55 * X + Y) / 120 + 0.9 * S.noise(X, Y, 60, 9)
    floor = (fl < 1.0) | (rows > 600)
    top = E.wwin(0, 0, 320, 200)
    t.zone = "top"
    XX, YY = X[top], Y[top]
    r = rows[:200]
    crest = 78 + 5 * np.sin(XX / 33) + 3 * np.sin(XX / 13 + 1)                 # where the sea trips over the reef
    y_ = YY / A
    past = np.clip((y_ - crest) / 66, 0, 1)                                    # 0 at the edge, 1 where the steps end
    ph1 = (YY + 6 * np.sin(XX / 47) + 11 * S.noise(XX, YY, 50, 8)) / np.where(past > 0, 44, 62)
    lace = S.lace(XX, YY, 11, 3, 0.45)
    # the steps it runs down: a bright lip and foam under each
    step = np.zeros(XX.shape, np.float32)
    for k, h in enumerate((0, 17, 35)):
        q = y_ - crest - h - 5 * (S.noise(XX, XX * 0, 23, 60 + k) - 0.5) * 2
        step = np.maximum(step, np.where(q > 0, np.exp(-q / 10) * (0.45 + 0.95 * lace), 0) * (1 - 0.10 * k))
        step = np.where((q < 0) & (q > -3.5), step * 0.2, step)
    lev1 = np.where(y_ < crest, 0.06 + 0.26 * S.caustic(XX, YY * 2.1, 26, 2, 2.6) + 0.20 * S.ripple(XX, YY, 8, 14, 16) + 0.85 * E.smooth(-16, 0, y_ - crest) * lace, 0.20 + step * 0.95 + 0.10 * lace * (1 - past))
    end = y_ - crest - 56 - 13 * (S.noise(XX, XX * 0, 38, 41) - 0.5) * 2 - 5 * (S.noise(XX, XX * 0, 13, 42) - 0.5) * 2      # the wash's last edge: foam, with holes in it
    lev1 = np.maximum(lev1, np.where(end < 0, np.exp(end / 7) * (0.35 + lace), 0))
    lev1 = lev1 - 0.45 * (t.sh[top] > 0.5)
    mask = (fl[top] < 1.0) | (y_ < 90)
    mask &= (end < 0) & ~((end > -20) & (lace < 0.2) & (S.noise(XX, YY, 9, 44) > 0.75 + end / 60))
    t.water("surf", top, mask, ph1, np.clip(lev1, 0, 1), sea_colours("low"), 16, 4, ms=80, blend=0.42)
    t.zone = None
    t.water("floor", E.wwin(0, 0, 320, H), floor, ph, lev, floor_colours("low"), 8, 5, ms=120, blend=0.45)


# ========================================================================= the top ==
def sign(t):
    """Display 1: a holed enamel beach sign on two old posts, standing in the surf."""
    x0, y0 = 24, 26
    sl = E.mwin(0, 0, 184, 112)
    X, Y = E.XM[sl], E.YM[sl]
    for x in (38, 138):
        d = E.sd_box(X, Y, x - 4.5, 2 * A, x + 4.5, 97 * A) - 1.5
        g = 0.42 + 0.25 * np.sin(X * 2.1 + 2 * S.noise(X, Y, 9, 2)) + 0.4 * lit(d, 4)
        solid(t, sl, d, E.rc("brass", np.clip(g * 0.72, 0, 1)), by=(5, 6))
    b = E.sd_box(X, Y, x0 - 9, (y0 - 14) * A, x0 + 137, (y0 + 55) * A) - 3.5
    v = np.where(b > -2.6, 0.30, 0.67 + 0.03 * lit(b + 2.6, 3))
    solid(t, sl, b, E.rc("enamel", v), by=(5, 7), line=1.4)
    f = E.sd_box(X, Y, x0 - 2, (y0 - 2) * A, x0 + 130, (y0 + 50) * A)
    t.paint(sl, E.aa(f - 1.8), E.rc("enamel", 0.30), cover=True)
    t.paint(sl, E.aa(f), (0.02, 0.01, 0.03), cover=True)
    t.text(x0 + 64, y0 - 10, "NO SURFING - OCTOPUS", E.rc("red", 0.9), centre=True, sx=1)
    for x, y, r in ((17, 17, 2.8), (158, 78, 4.6), (157, 17, 2.4), (18, 76, 3.0), (20, 44, 1.6)):
        q = np.hypot(X - x, Y - y * A) + (S.noise(X, Y, 3, 3) - 0.5) * 2.5
        t.paint(sl, E.aa(q - r - 1.6), E.rc("orange", 0.12), cover=True)
        t.paint(sl, E.aa(q - r), E.rc("brass", 0.05), cover=True)


def board_field(X, Y, a, b, half=15.0):
    a, b = np.array(E.T(a)), np.array(E.T(b))
    v = b - a
    L = float(np.hypot(*v))
    u = v / L
    s, n = (X - a[0]) * u[0] + (Y - a[1]) * u[1], -(X - a[0]) * u[1] + (Y - a[1]) * u[0]
    f = np.clip(s / L, 0, 1)
    hw = half * np.sqrt(np.clip(1 - np.abs(2 * f - 0.92) ** 2.6 * np.where(f > 0.46, 0.86, 1.02), 0, 1))
    d = np.maximum(np.abs(n) - hw, np.maximum(-s, s - L))
    return d, s, n, L, hw


def board_paint(X, Y, a, b, half=15.0):
    d, s, n, L, hw = board_field(X, Y, a, b, half)
    e = n / half
    c = E.rc("board", np.clip(0.42 - 0.10 * e + 0.05 * np.sin(s * 0.7), 0, 0.5))
    band = (np.abs(e) > 0.30) & (np.abs(e) < 0.62)
    c = np.where(band[..., None], E.rc("board", np.clip(0.84 - 0.12 * e, 0.66, 1)), c)
    c = np.where((np.abs(e) < 0.045)[..., None], E.rc("board", 0.05), c)
    c = np.where((np.abs(s - L * 0.20) < 4)[..., None] | (np.abs(s - L * 0.29) < 1.4)[..., None], E.rc("red", 0.9), c)
    c = np.where((d > -1.6)[..., None], E.rc("board", 0.48), c)
    return d, c, s, n, L


def rocks(t):
    """The crest of the reef: knuckles of coral the sea trips over, and the cleft with the board in it."""
    for x, y, r, rp, sd in ((302, 58, 21, "violet", 5), (4, 92, 14, "pink", 13), (38, 97, 9, "orange", 14), (138, 96, 10, "pink", 15), (150, 101, 6, "violet", 16), (172, 84, 13, "violet", 3), (188, 93, 8, "pink", 17),
                            (280, 82, 14, "pink", 6), (266, 92, 8, "orange", 18)):
        brain(t, (x, y), r, rp, sd)
    for x, y, r, rp, sd in CLEFT:
        brain(t, (x, y), r, rp, sd)


CLEFT = ((204, 88, 13, "orange", 8), (254, 84, 15, "violet", 4), (232, 101, 10, "pink", 9))


def boardpx(p):
    """The board, jammed in the cleft: a sprite, because it goes."""
    w = E.bwin(BOARD, 30, "w")
    sl = (slice(w[0].start * 2, w[0].stop * 2), slice(w[1].start * 2, w[1].stop * 2))
    d, c, s, n, L = board_paint(E.XM[sl], E.YM[sl], *BOARD)
    X, Y = E.XW[w], E.YW[w]
    d2 = board_field(X - 7, Y - 9, *BOARD)[0]
    p.wp(w, (d2 < 0) & ((X.astype(int) + (Y / A).astype(int)) % 2 == 0), E.rc("deep", 0.0))
    d, c = d[::2, ::2], c[::2, ::2]
    p.wp(w, d < 1.3, INK)
    p.wp(w, d < 0, c)
    for x, y, r, rp, sd in CLEFT + ((188, 93, 8, 0, 0),):
        p.cut(w, np.hypot(X - x, Y - y * A) < r + 1.4)


# ============================================================ those who come and go: sprites ==
def finpx(p, look, piv, ang, ln=42, foot=True):
    """A fin lying about, on a pad."""
    c = E.T(piv)
    a = math.radians(ang)
    w = E.bwin([piv], ln + 14, "w")
    d, rgb = fin(look)(E.XW[w], E.YW[w], c, (c[0] + ln * math.cos(a), c[1] + ln * math.sin(a)))
    p.wp(w, d < 1.0, INK)
    p.wp(w, d < 0, rgb)
    if not foot:                                                              # nobody in it: one looks into the pocket
        q = np.hypot(E.XW[w] - c[0], E.YW[w] - c[1])
        p.wp(w, q < 4.0, INK)


def sandpile(p, c, r, seed=1):
    """A drift of sand over what is half buried."""
    w = E.bwin([c], r * 2 + 8, "w")
    X, Y = E.XW[w] - c[0], E.YW[w] - c[1] * A
    d = E.sd_ell(X, Y, (0, 0), r * 1.35, r * 0.62) + (S.noise(X + 50, Y + 50, 6, seed) - 0.5) * 5
    v = np.clip(0.80 + 0.35 * lit2(d, 6) + 0.18 * (S.noise(X, Y, 2, 4) - 0.5), 0.2, 1)
    b = S.bayer(X.shape, w) - 0.5
    p.wp(w, (d + 7 * b < 0.5), E.rc("sand", 0.72))
    p.wp(w, d + 3 * b < -1, E.rc("sand", v))


def moray(p, out=1.0):
    """The eel at his door: olive and gold, all teeth."""
    k = 1 - out
    pts = [(312, 350), (290 + 10 * k, 356), (270 + 26 * k, 350), (252 + 34 * k, 340), (238 + 42 * k, 340)]
    P = curve(pts)
    w = E.bwin(pts, 34, "w")
    X, Y = E.XW[w], E.YW[w]
    d, s, side, ux, uy, L = along(X, Y, P)
    hx, hy = P[-1]
    f = s / L
    r = 12.5 + 1.0 * np.sin(f * 5)
    fin_ = (d < r + 5.5) & (side > 0) & (s < L - 12)
    wp(p, w, (d < r + 6.7) & (side > 0) & (s < L - 11), INK)
    wp(p, w, fin_, np.where((np.sin(s * 1.3) > -0.2)[..., None], E.rc("green", 0.5), E.rc("green", 0.15)))
    hd = np.minimum(d - r, E.sd_ell(X, Y, (hx + 2, hy - 1), 17, 14))
    # jaws: the upper one, and the lower dropped open
    up = E.sd_poly(X, Y, [(hx + 4, hy - 14), (hx - 12, hy - 12), (hx - 27, hy - 5), (hx - 29, hy - 1), (hx - 24, hy + 1), (hx + 2, hy + 3)]) - 1.6
    lo = E.sd_poly(X, Y, [(hx + 6, hy + 4), (hx - 6, hy + 11), (hx - 21, hy + 15), (hx - 22, hy + 18.5), (hx - 6, hy + 18), (hx + 8, hy + 13)]) - 1.4
    gap = E.sd_poly(X, Y, [(hx + 4, hy + 1), (hx - 22, hy), (hx - 20, hy + 16), (hx + 2, hy + 12)])
    body = np.minimum(np.minimum(hd, up), lo)
    wp(p, w, np.minimum(body, gap) < 1.3, INK)
    v = np.clip(0.62 + 0.42 * lit2(body, 9), 0, 1)
    c = E.rc("yellow", np.clip(v * 0.62, 0, 1))
    a1, a2 = S.cells(X, Y, 8.5, 3)
    c = np.where(((a2 - a1) > 0.20)[..., None], E.rc("green", np.clip(v * 0.80, 0, 1)), c)
    c = np.where((v < 0.42)[..., None], E.rc("green", 0.06), c)
    wp(p, w, body < 0, c)
    wp(p, w, (gap < 0) & (up > 0) & (lo > 0), np.where((X > hx - 7)[..., None], INK, E.rc("red", 0.25)))
    for x in range(-23, 1, 5):                                                    # teeth
        a = np.maximum(np.abs(X - hx - x) - 1.8 * (1 - (Y - hy - 0.5) / 5.5), np.maximum(hy + 0.0 - Y, Y - hy - 6))
        b = np.maximum(np.abs(X - hx - x + 1) - 1.7 * (1 - (hy + 13.5 - 0.35 * x * -0.2 - Y) / 5), np.maximum(hy + 8.5 - Y, Y - hy - 14))
        wp(p, w, a < 0, E.rc("wall", 1.0))
        if x < -3:
            wp(p, w, b < 0, E.rc("wall", 0.9))
    e = np.hypot(X - hx + 8, Y - hy + 8)
    wp(p, w, e < 5.6, INK)
    wp(p, w, e < 4.5, E.rc("yellow", 1.0))
    wp(p, w, np.hypot(X - hx + 9.4, Y - hy + 7.4) < 2.1, INK)
    wp(p, w, (Y < hy - 8.6 - 0.45 * (X - hx + 8)) & (e < 5.0), E.rc("green", 0.2))
    wp(p, w, np.hypot(X - hx + 24, Y - hy + 5.4) < 1.1, INK)


def crab(p, c, z=1.0):
    """A small red crab with designs on somebody's fin."""
    w = E.bwin([c], 26, "w")
    X, Y = E.XW[w] - c[0], E.YW[w] - c[1] * A
    legs = np.full(X.shape, 9.0)
    for sg in (-1, 1):
        for k in range(3):
            a = (sg * 6, 2 + k * 1.5)
            b = (sg * (14 + k), 1 + k * 4.0)
            legs = np.minimum(legs, np.minimum(E.sd_seg(X, Y, a, b), E.sd_seg(X, Y, b, (b[0] + sg * 1.5, b[1] + 5))) - 0.9)
        legs = np.minimum(legs, E.sd_seg(X, Y, (sg * 7, -2), (sg * 13, -8)) - 1.5)
    claws = np.minimum(E.sd_ell(X, Y, (-14, -12), 5.5, 4.4), E.sd_ell(X, Y, (14, -12), 5.5, 4.4))
    for sg in (-1, 1):
        claws = np.where((np.abs(Y + 14.5 - 0) < 2.6) & (np.abs(X - sg * 14) < 1.3), 3, claws)
    bd = E.sd_ell(X, Y, (0, 1), 10.5, 7.5)
    d = np.minimum(np.minimum(legs, claws), bd)
    wp(p, w, d < 1.2, INK)
    wp(p, w, d < 0, E.rc("red", np.clip(0.62 + 0.6 * lit2(d, 5), 0, 1)))
    wp(p, w, (bd < -1) & (Y > 3.5), E.rc("orange", 0.8))
    for sg in (-1, 1):
        e = np.hypot(X - sg * 3.6, Y + 8.5)
        wp(p, w, e < 3.4, INK)
        wp(p, w, e < 2.4, E.rc("wall", 1.0))
        wp(p, w, np.hypot(X - sg * 3.6 - 0.9, Y + 8.2) < 1.2, INK)


def clown(p, c, sg=1):
    w = E.bwin([c], 16, "w")
    X, Y = (E.XW[w] - c[0]) * sg, E.YW[w] - c[1] * A
    b = E.sd_ell(X, Y, (0, 0), 9, 5.6)
    tl = E.sd_poly(X, Y, [(-7, 0), (-14, -5.5), (-12.5, 0), (-14, 5.5)]) - 0.5
    f = E.sd_ell(X, Y, (-1, -5.5), 5, 2.6)
    d = np.minimum(np.minimum(b, tl), f)
    wp(p, w, d < 1.2, INK)
    wp(p, w, d < 0, E.rc("orange", np.clip(0.5 - 0.05 * Y, 0, 1)))
    wp(p, w, (d < 0) & ((np.abs(X - 3.4) < 1.4) | (np.abs(X + 3.4) < 1.2)), E.rc("wall", 1.0))
    wp(p, w, np.hypot(X - 6, Y + 1) < 1.3, INK)


def inkcloud(p):
    """What he keeps for emergencies."""
    rng = np.random.default_rng(4)
    w = E.wwin(84, 520, 240, 612)
    X, Y = E.XW[w], E.YW[w]
    B = [(160, 566, 23)] + [(160 + 34 * math.cos(a) * rng.uniform(0.6, 1.15), 566 + 16 * math.sin(a) * rng.uniform(0.7, 1.2), rng.uniform(9, 16)) for a in np.arange(12) * TAU / 12]
    d = np.full(X.shape, 99.0)
    v = np.zeros(X.shape)
    for x, y, r in B:
        q = np.hypot(X - x, Y - y * A) + (S.noise(X, Y, 5, 8) - 0.5) * 4 - r
        l_ = np.clip(-((X - x) * 0.5 + (Y - y * A) * 0.75) / r, -1, 1)
        v = np.where(q < 0, 0.38 + 0.42 * l_ * np.clip(1 + q / 9, 0, 1), v)
        d = np.minimum(d, q)
    b = S.bayer(X.shape, w) - 0.5
    wp(p, w, d < 1.4, E.rc("violet", 0.25))
    wp(p, w, d < 0, np.where(((v + 0.16 * b) > 0.60)[..., None], E.rc("violet", 0.50), np.where(((v + 0.2 * b) > 0.42)[..., None], E.rc("violet", 0.12), np.where(((v + 0.2 * b) > 0.24)[..., None], E.rc("ink", 0.9), INK))))
    for _ in range(26):
        a, f = rng.uniform(0, TAU), rng.uniform(1.15, 1.6)
        x, y, r = 160 + 52 * f * math.cos(a) * 0.9, 566 + 27 * f * math.sin(a), rng.uniform(0.8, 2.6)
        wp(p, w, np.hypot(X - x, Y - y * A) < r, INK)


def rider(t, p):
    """HANG EIGHT: he is on it. The board on the drop, a fin on every edge."""
    a, b = (50, 146), (292, 74)
    sl = E.mwin(20, 20, 316, 190)
    d, c, s, n, L = board_paint(E.XM[sl], E.YM[sl], a, b, 27.0)
    w = E.wwin(20, 20, 316, 190)
    d, c = d[::2, ::2], c[::2, ::2]
    X, Y = E.XW[w], E.YW[w]
    # its wake
    rng = np.random.default_rng(6)
    q = np.minimum(E.sd_seg(X, Y, (36, 156 * A), (270, 98 * A)) - 26, np.hypot(X - 44, (Y - 150 * A) * 1.1) - 34) + 8 * np.sin(X / 9) + (S.noise(X, Y, 8, 3) - 0.5) * 14
    la = S.lace(X, Y, 11, 5, 0.50) * E.smooth(2, -9, q) + 0.25 * E.smooth(-8, -22, q)
    b = S.bayer(X.shape, w) - 0.5
    p.wp(w, la + 0.1 * b > 0.16, E.rc("deep", 0.74))
    p.wp(w, la + 0.2 * b > 0.40, E.rc("deep", 1.0))
    p.wp(w, la + 0.2 * b > 0.66, E.rc("wall", 1.0))
    for _ in range(70):                                                           # spray off the tail
        a, f = rng.uniform(2.5, 4.6), rng.uniform(26, 62)
        x, y, r = 56 + f * math.cos(a) * 0.9, 146 * A + f * math.sin(a), rng.uniform(0.8, 2.6)
        p.wp(w, np.hypot(X - x, Y - y) < r, E.rc("wall", 1.0 if r > 1.4 else 0.8))
    thick = np.roll(np.roll(d, 5, 0), -1, 1)
    p.wp(w, thick < 1.2, INK)
    p.wp(w, thick < 0, E.rc("board", 0.55))
    p.wp(w, d < 1.2, INK)
    p.wp(w, d < 0, c)
    cx, cy = 190, 82
    R = (cx - 4, cy + 30)
    far = [([R, (142, 98), (116, 98), (96, 110)], "lime", 196), ([(cx + 20, cy + 26), (240, 92), (254, 82), (264, 72)], "frog", -24)]
    near = [([(cx - 24, cy + 24), (140, 118), (110, 138), (86, 146)], "duck", 150), ([(cx - 10, cy + 27), (156, 132), (142, 146), (130, 153)], "pink", 112), ([(cx + 1, cy + 27), (190, 128), (184, 140), (180, 146)], "tartan", 84),
            ([(cx + 12, cy + 27), (222, 124), (230, 132), (234, 138)], "orange", 58), ([(cx + 25, cy + 22), (240, 108), (256, 108), (268, 108)], "main", 16)]
    up_ = [([(cx + 24, cy + 14), (240, 74), (256, 56), (250, 38)], "main", -100)]
    for grp in (far, up_):
        for pts, lk, ang in grp:
            finpx(p, lk, pts[-1], ang, 32)
            arm(p, pts, 11, 5.2, 0, 1)
            finpx(p, lk, pts[-1], ang, 32)
    head(p, (cx, cy), 0.92, -0.10)
    for pts, lk, ang in near:
        arm(p, pts, 12, 5.4, 0, -1 if pts[-1][0] < 150 else 1, root=9)
        finpx(p, lk, pts[-1], ang, 34)
    face(p, (cx, cy), 0.92, (4, 1), 0.10, -0.10, mouth="grin", tilt=-0.10)


def sprites(t):
    # bare tips, for arms that have no fin yet: name "bare-<arm>"
    TIPS = {"left2": [(17, 485), (32, 492), (44, 502), (40, 512), (31, 508), (34, 502)], "right2": [(303, 485), (288, 492), (276, 502), (280, 512), (289, 508), (286, 502)],
            "left3": [(27, 402), (44, 408), (58, 402), (62, 392), (54, 387), (49, 393)], "right3": [(292, 384), (276, 391), (262, 386), (257, 376), (265, 370), (271, 376)],
            "left4": [(29, 262), (46, 268), (60, 262), (64, 252), (56, 247), (51, 253)], "right4": [(277, 246), (260, 253), (246, 248), (241, 238), (249, 232), (255, 238)]}
    for k, pts in TIPS.items():
        p = Pad()
        arm(p, pts, 6.8, 1.6, 0, ARMS[k][3], power=1.0, root=5)
        p.sprite(t, "bare-" + k)
    p = Pad()
    arm(p, [(29, 262), (48, 272), (66, 268), (80, 256), (92, 256), (96, 264), (90, 267)], 6.8, 1.8, 0, 1, power=1.0, root=5)
    p.sprite(t, "feel")
    p = Pad()
    finpx(p, "pink", (112, 280), -62, 44, False)
    sandpile(p, (111, 283), 15)
    p.sprite(t, "lost-pink")
    p = Pad()
    finpx(p, "frog", (232, 343), 163, 40, False)
    p.sprite(t, "lost-frog")
    for nm, o in (("eel", 1.0), ("eel-in", 0.0)):
        p = Pad()
        moray(p, o)
        p.sprite(t, nm)
    p = Pad()
    crab(p, (92, 126))
    p.sprite(t, "crab")
    for k, (c, sg) in enumerate((((74, 322), 1), ((132, 344), -1))):
        p = Pad()
        clown(p, c, sg)
        p.sprite(t, "fish%d" % k)
    p = Pad()
    inkcloud(p)
    p.sprite(t, "ink")
    t.sprites["ink"]["y"] -= 19
    for nm, kw in dict(calm=dict(gaze=(0, -3), lid=0.30), left=dict(gaze=(-6, -3), lid=0.28), right=dict(gaze=(6, -3), lid=0.28), up=dict(gaze=(1, -6), lid=0.16, slant=0.0),
                       sly=dict(gaze=(6, -2), lid=0.40, slant=0.30, lids="dark", mouth="smile"), blush=dict(gaze=(-4, 4), lid=0.36, slant=-0.22, lids="pink", mouth="smile", low=0.12),
                       fright=dict(gaze=(0, -7), lid=-0.05, slant=-0.12, lids="white", mouth="o", small=0.62), sleep=dict(gaze=(0, 0), lid=0.62, slant=-0.05),
                       wink=dict(gaze=(3, -2), lid=0.24, mouth="smile", eyes=(1, 0))).items():
        p = Pad()
        face(p, **kw)
        p.sprite(t, "face-" + nm)
    p = Pad()
    rider(t, p)
    p.sprite(t, "rider", zone="top")
    p = Pad()
    boardpx(p)
    p.sprite(t, "board", zone="top")
    t.cast = ["board", "face-calm", "eel", "crab", "fish0", "fish1"]


# ======================================================================= put together ==
def build(out):
    t = S.Surf("hangeight", COMMON, TOP, LOW)
    t.title = "HANG EIGHT"
    t.sh = np.zeros((t.h, 320), np.float32)
    t.rgb[:] = np.array((0.2, 0.7, 0.7), np.float32)
    t.skin0 = t.run("skin", NP * 4, skin_frames("calm", NP, TONES), 130)
    sp = [(120, 40, 170), (150, 66, 214), (196, 110, 240), (240, 170, 255), (255, 236, 255), (240, 170, 255), (196, 110, 240), (150, 66, 214)]
    t.spine0 = t.run("spine", 8, K.rotate(sp), 100)
    LON = [(255, 240, 150)] * 5 + [(255, 120, 190)] * 3 + [(255, 214, 90), (140, 255, 170), (255, 150, 120), (150, 230, 255)]
    pat = [[1.0 if k < 5 and k == f % 5 else 0.9 if 5 <= k < 8 and (k + f) % 3 == 0 else 0.85 if k >= 8 and (k + f // 2) % 4 == 0 else 0.15 for k in range(12)] for f in range(30)]
    t.lamps0 = t.lamprun("lamps", 12, LON, [(206, 92, 34)] * 5 + [(120, 56, 130)] * 3 + [K.lerp((150, 110, 130), c, 0.35) for c in LON[8:]], pat, 160)
    t.zone = "low"
    t.head0 = t.run("head", NH * 6, skin_frames("calm", NH, HTONES), 130)
    FL = [(255, 116, 170), (255, 150, 50), (190, 240, 90), (110, 200, 255), (150, 150, 190), (240, 52, 52)]
    t.fins0 = t.lamprun("fins", 6, FL, [K.lerp((66, 60, 130), c, 0.34) for c in FL], [[1.0 if k <= f // 3 else 0.1 for k in range(6)] for f in range(21)], 200)
    gl = [(40, 60, 140), (60, 100, 180), (110, 170, 230), (60, 100, 180), (40, 60, 140), (34, 44, 116), (30, 36, 104), (34, 44, 116)]
    t.glim0 = t.run("glim", 16, [a + [K.lerp(c, (190, 240, 255), 0.35) for c in a] for a in K.rotate(gl)], 140)
    t.zone = None
    ground(t)
    corals(t)
    sign(t)
    rocks(t)
    urchins(t)
    star(t)
    blowhole(t)
    anemones(t)
    bottle(t)
    cave(t)
    helmet(t)
    for c, i, a in (((206, 140), 8, -80), ((118, 242), 9, -120), ((226, 306), 10, -60), ((150, 384), 11, -90)):
        shell(t, c, 8.0, t.lamps0 + i, a)
    finlamps(t)
    litter(t)
    den(t)
    treasures(t)
    for k in ("right4", "left4", "left3", "right3", "left2", "right2", "left", "right"):
        p, r0, r1, un, s0 = ARMS[k]
        arm(t, p, r0, r1, s0, un, hole=0 if k in ("left", "right", "left2", "right2") else 16)
    head(t)
    t.flush_walls()
    displays(t)
    waters(t)
    light(t)
    t.flippers = [dict(key=k, piv=p, len=ln, rest=a, up=b, r0=6, r1=6, draw=fin(lk)) for k, (p, ln, a, b, lk) in FINS.items()]
    sprites(t)
    story(t)
    t.compile()
    idx = t.save(out)
    return t, idx


# ======================================================== the light, his moods, the displays ==
def tint(mood):
    """One function a mood: what the light does to an art colour."""
    def fn(c):
        c = np.array(c, np.float32)
        if c.sum() == 0:
            return (0, 0, 0)
        g = float(c @ np.array((0.30, 0.59, 0.11)))
        if mood == "noon":
            c = g + (c - g) * 1.12
            c = c * 1.05 + np.array((6, 4, 0)) + 0.10 * np.maximum(c - 150, 0)
        elif mood == "moon":
            c = g + (c - g) * 0.62
            c = c * np.array((0.42, 0.56, 0.90)) + np.array((2, 4, 16)) + np.maximum(g - 150, 0) * np.array((1.15, 0.95, 0.1))
        elif mood == "hunt":
            c = g + (c - g) * 0.95
            c = c * np.array((0.86, 0.62, 0.72)) + np.array((6, 0, 12)) + np.maximum(g - 150, 0) * np.array((0.40, 0.62, 0.05))
        elif mood == "gold":
            c = c * np.array((1.06, 0.95, 0.80)) + np.array((10, 4, 0)) + np.maximum(g - 190, 0) * np.array((0, 0.10, 0.55))
        elif mood == "hide":
            c = c * 0.98
        return tuple(np.clip(c, 0, 255))
    return fn


def light(t):
    arts = lambda m: ([tint(m)(c) for c in E.TABLE[:64]], [tint(m)(c) for c in t.low_art])           # noqa: E731

    def add(sid, label, note, m, sk, ms, still=False, fl=None):
        a, b = arts(m)
        wat = m if m in FLOOR else "low"
        runs = dict(skin=(skin_frames(sk, NP, TONES, still=still), ms), head=(skin_frames(sk, NH, HTONES, still=still), ms),
                    floor=(water_frames(floor_colours(wat), 8, 5), 120), surf=(water_frames(sea_colours(wat), 16, 4), 80))
        if m in ("moon", "hunt"):
            runs["spine"] = (K.rotate([(24, 40, 120), (30, 90, 170), (60, 200, 220), (190, 255, 250), (60, 200, 220), (30, 90, 170), (24, 40, 120), (18, 24, 90)]), 100)
        t.scene(sid, label, note, runs=runs, art=a, art_low=b)
    add("low", "Low water", "Morning. He is calm: freckled rust, with a slow warm wave from his head to his tips.", "low", "calm", 130)
    add("noon", "Noon", "High sun, the net of light at its hardest, and he is pleased with himself.", "noon", "blush", 90)
    add("moon", "Moonlight", "Blue water; his freckles glow, and so does the meadow.", "moon", "night", 110)
    add("hunt", "Hunting", "The sun goes down and he means it: stripes run out along every arm.", "hunt", "hunt", 60)
    add("hide", "Hiding", "Press nothing for three seconds and he is the reef.", "hide", "hide", 260)
    add("gold", "Hang eight", "The last light, the big set, all eight fins.", "gold", "rings", 70)

    def ev(eid, label, note, moods, ms, **more):
        """moods: [(mood, frames)]: his skin for that long, one after another."""
        k = {}
        for nm, n, tn in (("skin", NP, TONES), ("head", NH, HTONES)):
            fr = []
            for m, c in moods:
                f = skin_frames(m, n, tn)
                fr += [f[(len(fr) + q) % 18] for q in range(c)]
            k[nm] = (fr, ms)
        k.update(more)
        t.event(eid, label, k, note)
    ev("blush", "He blushes", "You did something good.", [("blush", 44)], 50)
    ev("fright", "He goes white", "The ball is near the drain.", [("white", 40), ("calm", 6)], 55)
    ev("rings", "Blue rings", "He means it.", [("rings", 44)], 50)
    base = t.runs["surf"]["frames"]
    t.event("splash", "A set comes in", dict(surf=([[K.lerp(c, (255, 255, 255), 0.75 * math.exp(-((f - 6 - 1.2 * (k // 4)) / 4.0) ** 2)) for k, c in enumerate(base[f % 16])] for f in range(34)], 60)), "White water all the way down the steps.")
    t.event("star", "Five arms", dict(lamps=([[(255, 255, 210) if (f + k) % 2 else (240, 120, 40) for k in range(5)] + [tuple(c) for c in t.runs["lamps"]["frames"][f][5:]] for f in range(16)], 70)), "The sea-star complete.")
    t.event("prick", "An urchin", dict(spine=([[K.lerp((90, 40, 170), (255, 255, 255), max(0, 1 - abs(f - k * 0.7) / 2.5)) for k in range(8)] for f in range(10)], 40)), "Light runs out along the spines.")
    t.event("ink", "Ink", dict(floor=([water_frames(floor_colours("low", 0.55 * math.sin(math.pi * min(1, f / 30))), 8, 5)[f % 8] for f in range(31)], 70)), "The whole pool goes dim for two seconds.")


def water_frames(fn, n, m):
    return [[tuple(np.clip(fn((f / n - (k + 0.5) / n) % 1, j / (m - 1)), 0, 255)) for k in range(n) for j in range(m)] for f in range(n)]


FINBITS = ["..###..", "..#.#..", "..###..", ".#####.", ".#.#.#.", ".#.#.#.", "##.#.##", "#..#..#", "###.###"]
OCTO = ["......#####.....", "....#########...", "...###########..", "...###########..", "...##..###..##..", "...##.#.##.#.#..", "...###########..", "....#########...", "..############..",
        ".##.##.##.##.##.", "##..#..#..#..##.", "#..##..#..##..#.", "...#..##...#...."]


def bits(d, x, y, rows, v=15):
    for j, r in enumerate(rows):
        for i, c in enumerate(r):
            if c == "#" and 0 <= y + j < 24 and 0 <= x + i < 64:
                d[y + j, x + i] = v
    return d


def displays(t):
    tx = lambda d, x, y, s_, v=15, f=E.F3, c=False: K.dot_text(d, x, y, s_, v, f, c)                    # noqa: E731

    def swell(d, y, a, ph, v=6):
        for x in range(64):
            h = y + a * math.sin(TAU * (x / 22 + ph))
            for j in range(24):
                if j >= h:
                    d[j, x] = max(d[j, x], v if j > h + 1 else 12)
        return d

    def feet(n):
        d = K.dots()
        tx(d, 32, 5, "1,250,000", 15, E.F5, True)
        for k in range(8):
            bits(d, 1 + k * 8, 15, FINBITS, 15 if k < n else 3)
        return d
    a = [K.dots() for _ in range(6)]
    swell(a[0], 19, 1.6, 0.1)
    bits(a[0], 0, 5, OCTO, 13)
    tx(a[0], 40, 2, "HANG", 15, E.F5, True), tx(a[0], 40, 10, "EIGHT", 15, E.F5, True)
    tx(a[1], 32, 3, "HE WANTS", 9, E.F3, True), tx(a[1], 32, 11, "THE STAR", 15, E.F5, True)
    tx(a[2], 32, 3, "THE MORAY", 9, E.F3, True), tx(a[2], 32, 11, "HAS ONE", 15, E.F5, True)
    tx(a[3], 32, 8, "INK", 15, E.F5, True)
    swell(a[4], 20, 1.8, 0.4)
    tx(a[4], 3, 1, "HANG", 15, E.F5), tx(a[4], 3, 10, "EIGHT", 15, E.F5), tx(a[4], 46, 2, "40", 11, E.F5)
    tx(a[5], 32, 3, "HAND OVER", 11, E.F5, True), tx(a[5], 32, 13, "HAND  X4", 15, E.F5, True)
    b = [feet(2), K.dots(), K.dots(), K.dots(), feet(8), feet(6)]
    tx(b[1], 32, 5, "POINTING", 12, E.F5, True), tx(b[1], 32, 14, "STAR X4", 15, E.F5, True)
    tx(b[2], 32, 1, "FROG FIN", 15, E.F5, True), tx(b[2], 32, 10, "MIND THE TEETH", 9, E.F3, True)
    tx(b[3], 32, 6, "INK - SAVED", 12, E.F3, True), tx(b[3], 32, 14, "TRY AGAIN", 15, E.F5, True)
    t.display(24, 26, a, 1500)
    t.display(96, 432, b, 1500)


def story(t):
    six = ["left2", "right2", "left3", "right3", "left4", "right4"]

    def eyes(*q):
        """His looks, one after another: (name, from, to) seconds of the ball's loop."""
        return [["face-" + n, 0, 0, a, b] for n, a, b in q]

    def no(*k, face=None, cast=(), hide=()):
        """The fins not yet found: their arms end in bare tips."""
        return dict(hide=list(k) + list(hide) + (["face-calm"] if face else []),
                    cast=[["bare-" + q, 0, 0] for q in k] + ((eyes(*face) if isinstance(face, tuple) else [["face-" + face, 0, 0]]) if face else []) + [[c, 0, 0] for c in cast])
    t.panel("Eight feet, two fins", "Ocho wants to surf. He has the board, a teapot, eight feet and two fins. Those two are your flippers.", 440, scene="low",
            ball=[(186, 500, 0), (152, 524, .45), (134, 540, .7), (112, 510, 1.2), (170, 478, 2.0)], sec=0.45, trail=2, led=0, **no(*six, face=(("up", 0, .3), ("left", .3, 1.2), ("up", 1.2, 9))))
    q = no(*[k for k in six if k != "left4"], cast=["feel", "lost-pink"])
    q["hide"].append("left4")
    t.panel("One in the sand", "Somebody lost a pink one. Knock it loose, and one of his arms comes feeling for it.", 146, scene="low", ball=[(196, 226, 0), (144, 256, .6), (190, 306, 1.2)], sec=0.6, trail=4, **q)
    t.panel("Now you have three", "He pulls it on, and from now on there is another flipper there, on your left key.", 122, scene="low", event="blush",
            ball=[(74, 246, 0), (132, 206, .4), (182, 156, .9), (196, 172, 1.1)], sec=0.45, trail=5, up=["left4"], **no(*[k for k in six if k != "left4"]))
    t.panel("He shows everything", "He wears his heart on his skin. When he hunts, stripes run out along every arm to the target.", 440, scene="hunt",
            ball=[(120, 528, 0), (110, 470, .8), (120, 528, 1.6)], sec=0.4, trail=3, led=1, up=["left"], **no("left3", "right3", "right4", face=(("left", 0, .3), ("sly", .3, 9))))
    q = no("right3", "left3", cast=["lost-frog", "eel"], hide=["eel"])
    t.panel("The moray has one", "The moray has the frogman's fin. He has no feet. It is the principle of the thing.", 270, scene="noon",
            ball=[(130, 404, 0), (182, 372, .5), (120, 396, 1.1)], sec=.5, trail=4, led=2, **q)
    t.panel("Hand over hand", "Catch it on one fin and pass it to the next: from the drain to the surf, and nobody drops it.", 226, scene="low", event="rings",
            ball=[(64, 392, 0), (160, 376, .3), (250, 370, .6), (234, 300, 1.0), (240, 236, 1.35), (150, 238, 1.75), (72, 248, 2.1), (120, 230, 2.4)], sec=1.12, trail=11, up=["right3", "right4"], led=5,
            hide=["eel"], cast=[["eel-in", 0, 0]])
    t.panel("Ink", "He goes white when he is about to lose it. Once a ball, he does something about it.", 440, scene="moon", event="fright",
            ball=[(160, 556, 0), (161, 548, .5), (160, 556, 1.0)], sec=.4, led=3, **no("left3", "right3", face="fright", cast=["ink"]))
    t.panel("Hang eight", "Eight fins and the board comes free. Forty seconds, and every flipper you have is a foot on it.", 0, scene="gold", cast=[["rider", 0, 0]], hide=["crab", "board"], led=4,
            ball=[(280, 58, 0), (290, 28, .45), (280, 58, .9)], sec=.35, trail=2)
    for n, y in (("THE SURF", 0), ("THE URCHIN POOL", 130), ("THE GARDEN", 280), ("OCHO", 440)):
        t.view(n, y)
    t.ball([(176, 500, 0), (134, 540, .8), (100, 440, 1.5), (52, 398, 2.1), (150, 330, 2.9), (238, 352, 3.4), (262, 388, 4.0), (160, 300, 4.7), (60, 268, 5.4), (146, 196, 6.1), (188, 214, 6.4),
            (166, 240, 6.7), (240, 252, 7.4), (206, 150, 8.1), (228, 118, 8.5), (120, 150, 9.3), (86, 200, 9.9), (60, 262, 10.5), (180, 330, 11.4), (270, 392, 12.2), (276, 470, 12.8), (250, 500, 13.2),
            (196, 552, 13.8), (160, 480, 14.5), (152, 560, 15.4), (160, 590, 15.7), (160, 540, 16.2), (176, 500, 16.8)])
    t.flips = [(.8, "left"), (2.1, "left3"), (4.0, "right3"), (5.4, "left4"), (7.4, "right4"), (10.5, "left4"), (12.2, "right3"), (13.8, "right")]


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
    t, idx = build(out)
    t.storyboard(idx, os.path.join(out, "hangeight-story.png"))
    t.whole(idx, os.path.join(out, "hangeight-whole.png"))
