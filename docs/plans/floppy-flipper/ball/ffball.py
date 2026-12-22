#!/usr/bin/env python3
"""Floppy Flipper: a host-side visual study of the rolling ball (plan 7, P4).

A STUDY, not an asset pipeline and not a renderer. It draws every candidate
ball the plan names, at the three cards' sizes, and lays the frames out so the
question "does frame n+1 look like frame n rolled forward" can be answered by
LOOKING. BALL-STUDY.md beside it is what was seen. Nothing here measures the
8088: frame counts and bytes are computed, speed on the machine is not.

    python3 docs/plans/floppy-flipper/ball/ffball.py     # writes everything

Deterministic (no random numbers, no clock), numpy + Pillow only, about ten
seconds. Outputs, all beside this file:

    sheet-<skin>.png           every frame, VGA size, x6 wide and x7.2 tall
    cards-<skin>.png           twelve frames as VGA, CGA and Hercules, on a
                               dark and a light floor each
    strip-<skin>.png           ten consecutive displayed frames at each speed
    roll-<skin>-<t>.gif        the ball crossing a floor at each speed, with
    roll-<skin>-<t>-noblur.gif and without the blur regime
    over-table.gif, -N.png     the probe over the real Event Horizon art
                               (../art/eh-vga-plate.png; skipped if absent)
    extra-*.png                the comparisons the study's choices rest on
    stats.txt                  the computed figures BALL-STUDY.md quotes

GEOMETRY. World units are VGA/CGA pixels. A 320x200 screen fills a 4:3 tube,
so a pixel is ASPECT = 1.2 times as tall as wide and a round ball 16 pixels
wide is 13.3 lines tall: the box is 16 x 13. On Hercules one world pixel is
two pixels and a Hercules pixel is 1.55 times as tall as wide, so the same
ball is 32 x 21. "Physical" lengths below are in pixel WIDTHS.

THE THREE TECHNIQUES (plan 7.3).
  A  pole frames    The pattern is a function of latitude about one axis, so
                    the orientation is a unit vector, the pole. Rolling a
                    distance d along v turns the pole by d/R about the
                    horizontal axis across v. Frames are N pole directions
                    (a Fibonacci lattice on the sphere); the shown frame is
                    the nearest.
  B  live texture   A 64x64 map that wraps both ways (a torus). Pixel (x,y)
                    shows map[v(y)+oy, u(x)+ox]; u and v are the arc length
                    from the centre, R*asin(x/R), in texels, and 64 texels are
                    one circumference, so the pattern's period IS the
                    circumference. (ox,oy) is exact.
  C  texture phases B with (ox,oy) rounded to a 16x16 grid: 256 frames, one
                    step every 4 texels = 3.14 pixels of travel.
  blur              above a speed threshold (on at 16 pixels a frame, off
                    below 13), a frame chosen by direction only: 8 directions
                    x 3 variants. The pattern is averaged along the travel and
                    drawn as streaks, with a comb tail of up to 4 pixels
                    behind the ball. The box is 20 x 16 and is drawn OFFSET
                    toward the tail (blur_hot()). The variants differ line by
                    line and are shown in a shuffled order, never the same one
                    twice running, so the regime shimmers but has no phase.

COLOUR. A skin is 4 materials x 4 shades = 16 palette entries (VGA 64-79),
index = material*4 + shade. THE SHADE OF A PIXEL NEVER CHANGES: it is a fixed
map of the disc (light from the upper left, a dark limb, one highlight), and
only the material under it moves. That is what keeps the ball a sphere, and it
is also what makes technique B one OR per pixel. CGA and Hercules are
reductions through hand-set tables below, each with a black outline ring so
the ball separates from a light floor.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ASPECT = 1.2                # VGA/CGA pixel: height over width
HASPECT = 1.55              # Hercules pixel: height over width
SPEEDS = [1, 2, 4, 6, 8, 12, 16, 24]      # world pixels per displayed frame
BW, BH, BR = 16, 13, 8.0    # the VGA/CGA box and the ball's radius in pixels
HW, HH, HR = 32, 21, 16.0   # the Hercules box
MAPP = 64                   # texels round the ball (B and C)
TEX = MAPP / (2 * math.pi * BR)           # texels per pixel of travel
NPOLE = 128                 # pole frames (A)
NPH = 16                    # phases per axis (C)
NBLUR = 8                   # blur directions
NVAR = 3                    # variants of each, shown in a shuffled order
BLUR_E = 4.0                # blur stretch: the tail, in pixels, behind the ball
BBW, BBH = 20, 16           # the blur box (VGA/CGA), drawn OFFSET toward the tail
HBW, HBH = 40, 26           # the Hercules blur box
BLUR_ON, BLUR_OFF = 16.0, 13.0            # the regime's hysteresis, pixels/frame
SS = 6                      # supersampling for coverage and area sampling
LIGHT = np.array([-0.50, -0.62, 0.60])
LIGHT = LIGHT / np.linalg.norm(LIGHT)

FONT = ImageFont.load_default(size=13)
FONTB = ImageFont.load_default(size=16)


# --------------------------------------------------------------------------
# colour helpers
# --------------------------------------------------------------------------
def dac(*v):
    """VGA DAC values (0-63 a gun) to 8-bit RGB."""
    return tuple(int(round(x * 255 / 63)) for x in v)


CGA = np.array([(0, 0, 0), (85, 255, 255), (255, 85, 255), (255, 255, 255)], dtype=np.uint8)
K, C, M, Wh = 0, 1, 2, 3


# --------------------------------------------------------------------------
# geometry: which sphere point each (sub)pixel of a box shows
# --------------------------------------------------------------------------
class Geo:
    """A box of W x H pixels showing a ball of radius R (in pixels), pixel
    height/width = aspect. With d and e the disc's trailing half is stretched
    by e pixels against the unit direction of travel d, for the blur frames;
    centre is then where in the box the ball's centre sits."""

    def __init__(self, W, H, R, aspect, d=None, e=0.0, centre=None, ss=SS):
        self.W, self.H, self.R, self.aspect, self.ss = W, H, R, aspect, ss
        hx, hy = (W / 2, H / 2) if centre is None else centre
        self.centre = (hx, hy)
        xs = ((np.arange(W * ss) + 0.5) / ss - hx) / R
        ys = ((np.arange(H * ss) + 0.5) / ss - hy) * aspect / R
        X, Y = np.meshgrid(xs, ys)
        if d is not None and e > 0:
            X, Y = self._squeeze(X, Y, d, e)
        r2 = X * X + Y * Y
        self.inside = r2 <= 1.0
        Z = np.sqrt(np.clip(1 - r2, 0, 1))
        self.n = np.stack([X, Y, Z], -1)             # sub-sample normals
        cov = self.inside.reshape(H, ss, W, ss).mean((1, 3))
        self.cov = cov
        self.mask = cov >= 0.5
        # pixel-centre normals (clamped to the sphere) for shading and for B
        cx = ((np.arange(W) + 0.5) - hx) / R
        cy = ((np.arange(H) + 0.5) - hy) * aspect / R
        PX, PY = np.meshgrid(cx, cy)
        if d is not None and e > 0:
            PX, PY = self._squeeze(PX, PY, d, e)
        s = np.sqrt(PX * PX + PY * PY)
        f = np.where(s > 0.985, 0.985 / np.maximum(s, 1e-9), 1.0)
        PX, PY = PX * f, PY * f
        self.pn = np.stack([PX, PY, np.sqrt(np.clip(1 - PX * PX - PY * PY, 0, 1))], -1)
        m = self.mask
        pad = np.pad(m, 1)
        self.ring = m & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
        self.light = self._light()
        self.shade = self._shade()

    def _squeeze(self, X, Y, d, e):
        """Box coordinates -> disc coordinates for a stretched blur frame: the
        TRAILING half of the disc is drawn e pixels longer, the leading half
        is left round."""
        par = X * d[0] + Y * d[1]
        sh = np.where(par < 0, par * (1 - self.R / (self.R + e)), 0.0)
        return X - d[0] * sh, Y - d[1] * sh

    def _light(self):
        """The fixed lighting scalar of each pixel (never rotates)."""
        n = self.pn
        dif = (n * LIGHT).sum(-1)
        h = LIGHT + np.array([0, 0, 1.0])
        h = h / np.linalg.norm(h)
        spec = np.clip((n * h).sum(-1), 0, 1) ** 60
        return dif + 0.25 * n[..., 2] + 3.0 * spec

    def _shade(self):
        """Four fixed shade levels. 0 the shadow crescent, 3 the glint. The
        cuts are quantiles of the light over the disc, set to the proportions
        of the hand-drawn VGA map (SHADE_ART), so a disc of any size or
        stretch is shaded alike."""
        lv = self.light
        inside = lv[self.mask]
        cuts = np.quantile(inside, [0.09, 0.34, 0.965])
        return np.where(self.mask, np.digitize(lv, cuts), 0)

    def area(self, mat_sub, nm=4):
        """Sub-sample materials -> per-pixel share of each material."""
        H, W, ss = self.H, self.W, self.ss
        out = np.zeros((H, W, nm))
        ins = self.inside
        for m in range(nm):
            out[..., m] = ((mat_sub == m) & ins).reshape(H, ss, W, ss).sum((1, 3))
        return out


def shade_from_art(art):
    return np.array([[0 if ch == '.' else int(ch) for ch in row] for row in art])


# The VGA/CGA shade map, hand-set from the computed one (extra-shade.png shows
# both). '.' is outside the disc.
SHADE_ART = [
    "....22222211....",
    "...2222222221...",
    "..222222222211..",
    ".22233222222211.",
    "2223332222222110",
    "2222322222222110",
    "2222222222221110",
    "2222222222211100",
    "1222222222111100",
    ".11222221111100.",
    "..111111111000..",
    "...1111110000...",
    "....10000000....",
]


# --------------------------------------------------------------------------
# skins
# --------------------------------------------------------------------------
class Skin:
    name = ""
    tech = "A"
    pal = None              # 16 RGB, index = material*4 + shade
    cga = None              # 16 (even, odd) CGA colour pairs
    herc = None             # 16 Hercules tones, 0 black .. 4 white

    def __init__(self):
        self.pal = np.array(self.pal, dtype=np.uint8)


class Probe(Skin):
    """The station's survey probe: a titanium shell, a glowing equatorial
    band, a red lens on one pole and a dark vent on the other."""
    name = "probe"
    #      limb/shadow      dark             lit              glint
    pal = [dac(9, 11, 16), dac(24, 28, 36), dac(40, 45, 52), dac(60, 62, 63),     # 0 shell
           dac(4, 30, 38), dac(8, 48, 56), dac(30, 62, 63), dac(58, 63, 63),      # 1 band (glows)
           dac(24, 3, 8), dac(46, 6, 14), dac(63, 20, 24), dac(63, 52, 50),       # 2 lens
           dac(3, 3, 6), dac(9, 9, 14), dac(16, 16, 22), dac(34, 34, 40)]         # 3 vent, lens rim
    cga = [(K, C), (C, C), (C, C), (Wh, Wh),
           (C, Wh), (Wh, Wh), (Wh, Wh), (Wh, Wh),
           (K, M), (M, M), (M, M), (Wh, M),
           (K, K), (K, M), (K, M), (K, M)]
    herc = [2, 3, 4, 4,
            0, 0, 0, 0,
            1, 2, 2, 4,
            0, 0, 0, 1]

    def material(self, dot):
        m = np.zeros(dot.shape, dtype=int)
        m[np.abs(dot) < 0.20] = 1
        m[dot > 0.72] = 3
        m[dot > 0.84] = 2
        m[dot < -0.86] = 3
        return m


class Planet(Skin):
    """A banded gas giant. The two hemispheres differ on purpose: a pattern
    that looks the same upside down repeats every half turn and aliases at
    half the speed."""
    name = "planet"
    pal = [dac(22, 14, 8), dac(44, 34, 20), dac(58, 50, 34), dac(63, 62, 54),     # 0 cream zone
           dac(18, 8, 3), dac(40, 20, 7), dac(56, 32, 12), dac(63, 54, 36),       # 1 orange belt
           dac(10, 3, 3), dac(24, 8, 6), dac(38, 14, 10), dac(56, 36, 28),        # 2 dark belt
           dac(6, 10, 20), dac(16, 26, 40), dac(28, 42, 54), dac(54, 60, 63)]     # 3 polar hood
    cga = [(M, Wh), (Wh, Wh), (Wh, Wh), (Wh, Wh),
           (K, M), (M, Wh), (M, Wh), (Wh, Wh),
           (K, M), (M, M), (M, M), (M, Wh),
           (K, C), (C, C), (C, C), (C, Wh)]
    herc = [2, 4, 4, 4,
            1, 2, 2, 3,
            0, 0, 1, 2,
            2, 3, 3, 4]

    def material(self, dot):
        edges = [-0.80, -0.50, -0.16, 0.08, 0.40, 0.74]
        mats = np.array([2, 1, 2, 0, 1, 0, 3])
        return mats[np.digitize(dot, edges)]


# The globe's map, 64 x 32 texels pole to pole, drawn as coast polygons in
# (longitude, latitude) and rasterised; the torus map is it and its mirror
# image below it, so the ball can roll over a pole and come back.
LAND = [
    # North America
    [(-168, 66), (-156, 71), (-125, 70), (-95, 72), (-80, 73), (-62, 60), (-55, 52), (-66, 44),
     (-76, 35), (-81, 25), (-90, 29), (-97, 26), (-97, 18), (-88, 15), (-83, 9), (-78, 8),
     (-86, 13), (-95, 16), (-105, 20), (-110, 24), (-117, 32), (-124, 40), (-124, 48),
     (-135, 58), (-150, 60), (-165, 55)],
    # Greenland
    [(-55, 82), (-25, 83), (-20, 72), (-40, 60), (-52, 66)],
    # South America
    [(-80, 10), (-62, 11), (-50, 2), (-35, -6), (-39, -18), (-48, -27), (-58, -38), (-66, -46),
     (-70, -54), (-74, -50), (-72, -35), (-70, -18), (-81, -5)],
    # Africa
    [(-17, 21), (-10, 30), (-5, 36), (10, 37), (22, 32), (33, 31), (43, 12), (51, 11), (40, -5),
     (40, -16), (33, -27), (26, -34), (18, -34), (12, -17), (9, 2), (-8, 5), (-17, 13)],
    # Europe and Asia
    [(-10, 37), (-9, 43), (-2, 44), (-4, 48), (3, 51), (8, 54), (6, 58), (5, 62), (14, 68),
     (28, 71), (45, 68), (70, 73), (105, 77), (140, 73), (170, 69), (180, 66), (178, 62),
     (162, 58), (156, 52), (142, 54), (135, 44), (128, 36), (122, 31), (120, 23), (108, 20),
     (108, 11), (103, 8), (100, 13), (97, 17), (92, 22), (87, 21), (80, 12), (77, 8), (73, 18),
     (67, 24), (57, 26), (52, 17), (44, 13), (35, 28), (36, 36), (27, 37), (23, 40), (15, 38),
     (12, 44), (3, 43), (-2, 37)],
    # Australia
    [(114, -22), (122, -17), (131, -12), (137, -16), (142, -11), (146, -19), (153, -27),
     (150, -37), (141, -38), (132, -32), (116, -34)],
    # the islands that survive 5.6 degrees a texel
    [(130, 32), (141, 36), (142, 44), (139, 40)],
    [(44, -13), (50, -15), (47, -25), (44, -22)],
    [(96, 5), (105, -6), (115, -8), (118, 2), (110, 1)],
    [(131, -1), (141, -3), (150, -7), (141, -9)],
    [(167, -46), (174, -37), (178, -38), (172, -44)],
]
DESERT = [
    [(-17, 15), (-17, 30), (35, 31), (58, 26), (52, 15), (38, 14)],          # Sahara, Arabia
    [(48, 30), (48, 46), (110, 47), (104, 36), (76, 32), (62, 26)],          # central Asia
    [(118, -20), (118, -31), (142, -32), (144, -21)],                        # Australia
    [(-118, 28), (-118, 42), (-102, 42), (-100, 28)],                        # the American west
    [(14, -19), (14, -29), (24, -29), (24, -19)],                            # Kalahari
    [(-72, -20), (-72, -50), (-66, -50), (-66, -20)],                        # Andes, Patagonia
]
def globe_map(P=MAPP):
    """The torus map as material numbers: 0 ocean, 1 land, 2 desert, 3 ice.
    P x P; rows 0..P/2-1 are north pole to south pole."""
    k = 8
    w, h = P * k, (P // 2) * k

    def poly_mask(polys):
        im = Image.new("L", (w, h), 0)
        dr = ImageDraw.Draw(im)
        for p in polys:
            dr.polygon([((lo + 180) / 360 * w, (90 - la) / 180 * h) for lo, la in p], fill=255)
        return np.asarray(im, dtype=float) / 255.0

    def down(a):
        return a.reshape(P // 2, k, P, k).mean((1, 3))

    land = down(poly_mask(LAND)) >= 0.40
    desert = down(poly_mask(DESERT)) >= 0.5
    lat = 90 - (np.arange(P // 2) + 0.5) * 180 / (P // 2)
    lon = -180 + (np.arange(P) + 0.5) * 360 / P
    LO, LA = np.meshgrid(lon, lat)
    half = np.zeros((P // 2, P), dtype=int)
    half[land] = 1
    half[land & desert] = 2
    half[land & (LA > 68)] = 3                                  # tundra reads as ice
    half[(LA > 80) | (LA < -73 + 4 * np.sin(np.radians(LO * 3)))] = 3
    half[(LA > 59) & (LA < 84) & (LO > -58) & (LO < -18) & land] = 3   # Greenland
    # A texel is 0.8 of a pixel and less toward the limb, so anything a texel
    # or two across twinkles as the ball turns. Two passes of a 3x3 majority
    # (wrapping east-west) leave only shapes a ball of 16 pixels can carry.
    for _ in range(2):
        pad = np.pad(half, ((1, 1), (0, 0)), mode="edge")
        pad = np.concatenate([pad[:, -1:], pad, pad[:, :1]], axis=1)
        votes = np.zeros(half.shape + (4,), dtype=int)
        for dy in range(3):
            for dx in range(3):
                w = 2 if (dy == 1 and dx == 1) else 1
                votes[np.arange(P // 2)[:, None], np.arange(P)[None, :],
                      pad[dy:dy + P // 2, dx:dx + P]] += w
        half = votes.argmax(-1)
    return np.vstack([half, half[::-1]])


class Globe(Skin):
    """An Earth-like planet through a torus map (B and C)."""
    name = "globe"
    tech = "B"
    pal = [dac(2, 6, 22), dac(5, 18, 44), dac(12, 32, 58), dac(46, 58, 63),       # 0 ocean
           dac(4, 14, 5), dac(10, 34, 10), dac(22, 50, 16), dac(50, 62, 40),      # 1 land
           dac(18, 12, 4), dac(40, 30, 12), dac(56, 46, 22), dac(63, 60, 44),     # 2 desert
           dac(18, 22, 32), dac(40, 46, 54), dac(58, 60, 62), dac(63, 63, 63)]    # 3 ice, cloud
    cga = [(K, C), (C, C), (C, C), (C, Wh),
           (K, M), (M, M), (M, M), (M, Wh),
           (K, M), (M, Wh), (M, Wh), (Wh, Wh),
           (C, Wh), (Wh, Wh), (Wh, Wh), (Wh, Wh)]
    herc = [0, 1, 1, 2,
            2, 4, 4, 4,
            2, 3, 3, 4,
            3, 4, 4, 4]

    def __init__(self):
        super().__init__()
        self.map = globe_map(MAPP)


# --------------------------------------------------------------------------
# rendering: materials -> palette indices
# --------------------------------------------------------------------------
def pick(geo, skin, share):
    """Per-pixel material shares -> a palette index, by area majority. The
    shade is the pixel's own, so only the material ever changes."""
    m = share.argmax(-1)
    return np.where(geo.mask, m * 4 + geo.shade, 255).astype(np.uint8)


def pole_frame(geo, skin, pole):
    dot = (geo.n * pole).sum(-1)
    return pick(geo, skin, geo.area(skin.material(dot)))


def fib_poles(n):
    """n directions spread evenly over the sphere."""
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    r = np.sqrt(1 - z * z)
    ph = i * math.pi * (3 - math.sqrt(5))
    return np.stack([r * np.cos(ph), r * np.sin(ph), z], -1)


def roll_pole(p, dx, dy, R=BR):
    """Turn the pole for a roll of (dx, dy) physical pixels."""
    d = math.hypot(dx, dy)
    if d == 0:
        return p
    tx, ty = dx / d, dy / d
    th = d / R
    par = p[0] * tx + p[1] * ty
    perp = -p[0] * ty + p[1] * tx
    par2 = par * math.cos(th) + p[2] * math.sin(th)
    z2 = -par * math.sin(th) + p[2] * math.cos(th)
    q = np.array([par2 * tx - perp * ty, par2 * ty + perp * tx, z2])
    return q / np.linalg.norm(q)


def bulge(geo, P=MAPP):
    """The lookup of technique B: texel offsets of each pixel from the centre,
    the arc length R*asin(x/R) along each axis."""
    n = geo.pn
    k = P / (2 * math.pi)
    return np.arcsin(np.clip(n[..., 0], -1, 1)) * k, np.arcsin(np.clip(n[..., 1], -1, 1)) * k


def bulge_lon(geo, P=MAPP):
    """The other lookup tried: true longitude/latitude of a globe seen from
    over its equator. Exact for a roll along x, wrong for one along y."""
    n = geo.pn
    k = P / (2 * math.pi)
    return np.arctan2(n[..., 0], n[..., 2]) * k, np.arcsin(np.clip(n[..., 1], -1, 1)) * k


def tex_frame(geo, skin, ox, oy, lookup=bulge, tmap=None):
    """Technique B: one point sample of the map per pixel."""
    tmap = skin.map if tmap is None else tmap
    P = tmap.shape[0]
    u, v = lookup(geo, P)
    m = tmap[np.floor(v + oy).astype(int) % P, np.floor(u + ox).astype(int) % P]
    return np.where(geo.mask, m * 4 + geo.shade, 255).astype(np.uint8)


def tex_share(geo, skin, ox, oy, tmap=None):
    """The map through the same lookup, area-sampled (for blur and Hercules)."""
    tmap = skin.map if tmap is None else tmap
    P = tmap.shape[0]
    k = P / (2 * math.pi)
    u = np.arcsin(np.clip(geo.n[..., 0], -1, 1)) * k
    v = np.arcsin(np.clip(geo.n[..., 1], -1, 1)) * k
    m = tmap[np.floor(v + oy).astype(int) % P, np.floor(u + ox).astype(int) % P]
    return geo.area(m)


def blur_hot(k, W=BBW, H=BBH, R=BR, hh=BH / 2):
    """Where the ball's centre sits in blur box k. The box is only 4 pixels
    wider and 3 lines taller than the ball, so it is drawn offset toward the
    tail: the centre is R from the leading side. Every offset is a whole
    number of bytes across (0 or 4 pixels), and the disc lands on the same
    pixels as in an ordinary frame."""
    a = 2 * math.pi * k / NBLUR
    dx, dy = math.cos(a), math.sin(a)
    hx = W - R if dx > 0.3 else R
    hy = H - hh if dy > 0.3 else (hh if dy < -0.3 else (H - 2 * hh) // 2 + hh)
    return hx, hy


def blur_geo(k, W=BBW, H=BBH, R=BR, aspect=ASPECT, e=BLUR_E, hh=BH / 2):
    a = 2 * math.pi * k / NBLUR
    d = (math.cos(a), math.sin(a))
    return Geo(W, H, R, aspect, d=d, e=e, centre=blur_hot(k, W, H, R, hh)), d


def jitter(a, b):
    """A fixed pseudo-random number in 0..1 for each integer in a, salted by
    b. Integer arithmetic only, so it is the same on every host."""
    h = (np.asarray(a).astype(np.int64) + 1000) * 7919 + b * 104729 + 12345
    h = (h * 2654435761) % 4294967296
    h = h ^ (h >> 15)
    h = (h * 2246822519) % 4294967296
    return ((h >> 8) % 4096) / 4096.0


def streak(geo, skin, d, share, v=0):
    """Material shares of a blur frame -> palette indices, as STREAKS. A
    16-entry palette has no blends, so a pixel cannot show the average; each
    2-pixel line along the travel instead takes ONE material, the lines
    sharing them out roughly in proportion (a golden-ratio threshold a line,
    drifting slowly along it so a streak has ends; the shares are sharpened
    first so the commonest material keeps most lines and the frame stays a
    ball). The tail, the part of the stretched disc behind the round ball, is
    a comb of every other 1-pixel line.

    v picks one of NVAR variants of the same frame. What differs is drawn
    from jitter(), independently for every line: where each streak ends (up
    to 5 pixels either way), a nudge to its threshold (so a line near a
    boundary changes material), how long each tooth of the comb is, and the
    size of the glint. No two lines move together, so a run of variants shimmers
    and cannot read as a turn in either direction."""
    H, W = geo.H, geo.W
    sc = geo.R / BR                                   # Hercules is twice the size
    hx, hy = geo.centre
    x = (np.arange(W) + 0.5) - hx
    y = ((np.arange(H) + 0.5) - hy) * geo.aspect
    X, Y = np.meshgrid(x, y)
    par = (X * d[0] + Y * d[1]) / sc
    perp = (-X * d[1] + Y * d[0]) / sc
    line = np.floor(perp / 2.2 + 0.5).astype(int)
    slip = (jitter(line, v) - 0.5) * 10.0
    wob = (jitter(line, v + 80) - 0.5) * 0.10
    t = (line * 0.6180339887 + 0.31 + wob + 0.020 * (par + slip)) % 1.0
    sh = share / np.maximum(share.sum(-1, keepdims=True), 1e-9)
    sh = sh ** 1.6
    sh = sh / np.maximum(sh.sum(-1, keepdims=True), 1e-9)
    m = np.minimum((np.cumsum(sh, -1) < t[..., None]).sum(-1), 3)
    shade = geo.shade
    if v % NVAR == 1:                                 # the glint shrinks to its core
        core = geo.light >= geo.light[geo.mask].max() - 1e-9
        shade = np.where((shade == 3) & ~core, 2, shade)
    idx = np.where(geo.mask, m * 4 + shade, 255)
    tooth = np.floor(perp / 1.1 + 0.5).astype(int)
    edge = np.sqrt(np.clip(BR ** 2 - perp ** 2, 0, None))
    reach = 4.5 * jitter(tooth, v + 40) - 0.5         # a tooth is 0 to 4 pixels long
    gone = (par < -(edge - 1.0)) & ((tooth & 1 == 1) | (par < -(edge + reach)))
    return np.where(gone, 255, idx).astype(np.uint8)


def blur_frames_pole(skin, W=BBW, H=BBH, R=BR, aspect=ASPECT, e=BLUR_E, hh=BH / 2):
    """Blur frames for a pole skin: the pattern averaged over a whole turn
    about the roll axis, the pole tumbling end over end (the liveliest case).
    Returns, for each direction, (geo, d, [NVAR frames])."""
    out = []
    for k in range(NBLUR):
        geo, d = blur_geo(k, W, H, R, aspect, e, hh)
        share = np.zeros((H, W, 4))
        nturn = 48
        for j in range(nturn):
            th = 2 * math.pi * (j + 0.5) / nturn
            pole = np.array([d[0] * math.cos(th), d[1] * math.cos(th), math.sin(th)])
            share += geo.area(skin.material((geo.n * pole).sum(-1)))
        out.append((geo, d, [streak(geo, skin, d, share, v) for v in range(NVAR)]))
    return out


def blur_frames_tex(skin, W=BBW, H=BBH, R=BR, aspect=ASPECT, e=BLUR_E, hh=BH / 2):
    """Blur frames for the map: the map averaged along the travel over most of
    a turn, from a fixed place. Returns as blur_frames_pole()."""
    P = skin.map.shape[0]
    span = P * 0.75
    out = []
    for k in range(NBLUR):
        geo, d = blur_geo(k, W, H, R, aspect, e, hh)
        share = np.zeros((H, W, 4))
        nstep = 48
        for j in range(nstep):
            t = ((j + 0.5) / nstep - 0.5) * span
            share += tex_share(geo, skin, P * 0.5 + d[0] * t, P * 0.25 + d[1] * t)
        out.append((geo, d, [streak(geo, skin, d, share, v) for v in range(NVAR)]))
    return out


# --------------------------------------------------------------------------
# reductions
# --------------------------------------------------------------------------
def cga_frame(geo, skin, idx):
    """The CGA reduction of a VGA frame: each of the 16 entries becomes a pair
    of CGA colours on a checker, and the disc's edge ring is black."""
    H, W = idx.shape
    yy, xx = np.mgrid[0:H, 0:W]
    par = (xx + yy) & 1
    tab = np.array(skin.cga)
    safe = np.where(idx == 255, 0, idx)
    out = tab[safe, par]
    out = np.where(geo.ring, K, out)
    return np.where(idx == 255, 255, out).astype(np.uint8)


def herc_levels(H, W):
    """The five fixed Hercules tones, 0 black .. 4 white, as 1-bit patterns."""
    yy, xx = np.mgrid[0:H, 0:W]
    return np.stack([np.zeros((H, W), bool), (xx % 2 == 0) & (yy % 2 == 0), (xx + yy) % 2 == 0,
                     ~((xx % 2 == 1) & (yy % 2 == 1)), np.ones((H, W), bool)])


def herc_frame(geo, skin, share):
    """A Hercules frame from material shares at Hercules size."""
    return herc_idx(geo, skin, np.where(geo.mask, share.argmax(-1) * 4 + geo.shade, 255))


def herc_idx(geo, skin, idx):
    """Palette indices at Hercules size -> 1 bit: each of the 16 (material,
    shade) pairs is one of five fixed tones; the disc's edge ring is black
    (the disc's, not the frame's: a blur frame's comb keeps its teeth)."""
    safe = np.where(idx == 255, 0, idx)
    lev = np.array(skin.herc)[safe]
    pat = herc_levels(geo.H, geo.W)
    yy, xx = np.mgrid[0:geo.H, 0:geo.W]
    bit = pat[lev, yy, xx].astype(np.uint8)
    bit = np.where(geo.ring, 0, bit)
    return np.where(idx != 255, bit, 255).astype(np.uint8)


HPAL = np.array([(0, 0, 0), (255, 255, 255)], dtype=np.uint8)


# --------------------------------------------------------------------------
# image helpers
# --------------------------------------------------------------------------
def mag(a, sx, sy):
    """Nearest-neighbour magnify by (sx, sy), which need not be whole."""
    H, W = a.shape[:2]
    yi = np.minimum((np.arange(int(round(H * sy))) / sy).astype(int), H - 1)
    xi = np.minimum((np.arange(int(round(W * sx))) / sx).astype(int), W - 1)
    return a[yi][:, xi]


def label(img, xy, text, fill=(220, 220, 230), font=None):
    ImageDraw.Draw(img).text(xy, text, fill=fill, font=font or FONT)


def save(img, name):
    path = os.path.join(HERE, name)
    img.save(path, optimize=True)
    return path


FLOOR_DARK = np.array((26, 30, 52), dtype=np.uint8)       # a mid-dark station floor
FLOOR_LIGHT = np.array((150, 160, 185), dtype=np.uint8)


def flat(W, H, c):
    return np.broadcast_to(np.asarray(c, dtype=np.uint8), (H, W, 3)).copy()


def cga_floor(W, H, light):
    yy, xx = np.mgrid[0:H, 0:W]
    if not light:
        return CGA[np.zeros((H, W), dtype=int)]
    return CGA[np.where((xx + yy) & 1, C, Wh)]


def herc_floor(W, H, light):
    yy, xx = np.mgrid[0:H, 0:W]
    if not light:
        return HPAL[np.zeros((H, W), dtype=int)]
    return HPAL[((xx + yy) & 1)]


def cell(idx, pal, floor, sx, sy, pad=2):
    """A frame over a floor with a margin, magnified."""
    H, W = idx.shape
    f = floor(W + 2 * pad, H + 2 * pad) if callable(floor) else flat(W + 2 * pad, H + 2 * pad, floor)
    sub = f[pad:pad + H, pad:pad + W]
    m = idx != 255
    sub[m] = pal[idx[m]]
    return mag(f, sx, sy)


# --------------------------------------------------------------------------
# the ball as the game would hold it: frames plus an orientation
# --------------------------------------------------------------------------
class Ball:
    """All of one skin's frames, at VGA and Hercules size, and the state
    machine that picks one."""

    def __init__(self, skin, tech):
        self.skin, self.tech = skin, tech
        self.geo = Geo(BW, BH, BR, ASPECT)
        if SHADE_ART is not None:
            self.geo.shade = shade_from_art(SHADE_ART)
        self.hgeo = Geo(HW, HH, HR, HASPECT)
        g = self.geo
        if tech == "A":
            self.poles = fib_poles(NPOLE)
            self.frames = [pole_frame(g, skin, p) for p in self.poles]
            make = blur_frames_pole
        else:
            self.poles = None
            self.frames = None
            if tech == "C":
                st = MAPP // NPH
                self.frames = [[tex_frame(g, skin, i * st, j * st) for i in range(NPH)]
                               for j in range(NPH)]
            make = blur_frames_tex
        # blur[k][v]: direction k (0 = right, clockwise on screen), variant v
        bl = make(skin)
        self.bgeo = [g2 for g2, d, fr in bl]
        self.blur = [fr for g2, d, fr in bl]
        self.bhot = [(int(g2.centre[0]), int(g2.centre[1])) for g2 in self.bgeo]
        hb = make(skin, W=HBW, H=HBH, R=HR, aspect=HASPECT, e=2 * BLUR_E, hh=HH / 2)
        self.hblur = [[herc_idx(g2, skin, f) for f in fr] for g2, d, fr in hb]
        self.reset()

    def reset(self):
        self.pole = np.array([0.55, -0.45, 0.70])
        self.pole /= np.linalg.norm(self.pole)
        self.ox, self.oy = MAPP * 0.5, MAPP * 0.25        # the equator, Africa up front
        self.blurred = False
        self.bvar, self.lfsr = 0, 0xACE1
        self.hot = (BW // 2, BH // 2)

    def advance(self, dx, dy_lines):
        """Roll by a world step (pixels, lines)."""
        dy = dy_lines * ASPECT
        if self.tech == "A":
            self.pole = roll_pole(self.pole, dx, dy)
        else:
            self.ox -= dx * TEX
            self.oy -= dy * TEX
        self.dir = math.atan2(dy, dx)
        self.speed = math.hypot(dx, dy)

    def index(self):
        """Which stored frame the state shows (A: 0..N-1, C: (j, i))."""
        if self.tech == "A":
            return int(np.argmax(self.poles @ self.pole))
        st = MAPP // NPH
        return (int(round(self.oy / st)) % NPH, int(round(self.ox / st)) % NPH)

    def frame(self, exact=False):
        """The VGA frame for the current state. exact: the unquantised image
        (A with endless frames; for B that is the only kind)."""
        if self.tech == "A":
            if exact:
                return pole_frame(self.geo, self.skin, self.pole)
            return self.frames[self.index()]
        if self.tech == "B" or exact:
            return tex_frame(self.geo, self.skin, self.ox, self.oy)
        j, i = self.index()
        return self.frames[j][i]

    def shown(self, blur=True):
        """The frame the game would show after advance(): a blur frame above
        the threshold, with hysteresis. Sets self.hot, where the ball's centre
        is in that frame's box. A blur frame's variant is stepped by one or
        two (a 16-bit shift register picks), so the same variant never shows
        twice running and the order has no direction."""
        self.hot = (BW // 2, BH // 2)
        if blur:
            if self.speed >= BLUR_ON:
                self.blurred = True
            elif self.speed < BLUR_OFF:
                self.blurred = False
            if self.blurred:
                k = int(round(self.dir / (2 * math.pi / NBLUR))) % NBLUR
                bit = self.lfsr & 1
                self.lfsr = (self.lfsr >> 1) ^ (0xB400 if bit else 0)
                self.bvar = (self.bvar + 1 + bit) % NVAR
                self.hot = self.bhot[k]
                return self.blur[k][self.bvar]
        return self.frame()


# --------------------------------------------------------------------------
# outputs
# --------------------------------------------------------------------------
def out_sheet(ball):
    """Every frame at VGA size, x6 / x7.2, on the dark floor; blur frames last."""
    skin = ball.skin
    sx, sy = 6, 7.2
    if ball.tech == "A":
        frames = ball.frames
        cols = 16
        title = "%s - technique A, %d pole frames (16x13), then %d blur frames (%dx%d)" % (
            skin.name, len(frames), NBLUR * NVAR, BBW, BBH)
    else:
        frames = [f for row in ball.frames for f in row]
        cols = 16
        title = "%s - technique C, %dx%d phases = %d frames (16x13; B shows the same pixels " \
                "at any offset), then %d blur frames (%dx%d)" % (
                    skin.name, NPH, NPH, len(frames), NBLUR * NVAR, BBW, BBH)
    c0 = cell(frames[0], skin.pal, FLOOR_DARK, sx, sy)
    ch, cw = c0.shape[:2]
    rows = (len(frames) + cols - 1) // cols
    b0 = cell(ball.blur[0][0], skin.pal, FLOOR_DARK, sx, sy)
    bh, bw = b0.shape[:2]
    brow = NVAR
    W = max(cols * cw, 8 * bw) + 8
    Himg = 24 + rows * ch + 24 + brow * bh + 60
    img = Image.new("RGB", (W, Himg), tuple(int(v) for v in FLOOR_DARK))
    label(img, (6, 4), title, font=FONTB)
    for i, f in enumerate(frames):
        c = cell(f, skin.pal, FLOOR_DARK, sx, sy)
        img.paste(Image.fromarray(c), (4 + (i % cols) * cw, 24 + (i // cols) * ch))
    y0 = 24 + rows * ch
    label(img, (6, y0 + 4), "blur frames: a column for each direction of travel (right, then "
          "clockwise on screen), a row for each variant")
    for k in range(NBLUR):
        for v in range(NVAR):
            c = cell(ball.blur[k][v], skin.pal, FLOOR_DARK, sx, sy)
            img.paste(Image.fromarray(c), (4 + k * bw, y0 + 24 + v * bh))
    # the palette
    y1 = y0 + 24 + brow * bh + 4
    label(img, (6, y1 + 8), "palette 64-79:")
    for i in range(16):
        x = 110 + i * 34 + (i // 4) * 10
        ImageDraw.Draw(img).rectangle([x, y1 + 2, x + 30, y1 + 30],
                                      fill=tuple(int(v) for v in skin.pal[i]))
    return save(img, "sheet-%s.png" % skin.name)


def twelve(ball):
    """Twelve representative states: a roll to the right, then one down."""
    ball.reset()
    st = []
    for i in range(12):
        if ball.tech == "A":
            st.append(ball.pole.copy())
        else:
            st.append((ball.ox, ball.oy))
        if i < 7:
            ball.advance(5, 0)
        else:
            ball.advance(0, 5 / ASPECT)
    return st


def herc_of(ball, state):
    skin, hg = ball.skin, ball.hgeo
    if ball.tech == "A":
        share = hg.area(skin.material((hg.n * state).sum(-1)))
    else:
        share = tex_share(hg, skin, state[0], state[1])
    return herc_frame(hg, skin, share)


def vga_of(ball, state):
    if ball.tech == "A":
        return pole_frame(ball.geo, ball.skin, state)
    return tex_frame(ball.geo, ball.skin, state[0], state[1])


def out_cards(ball):
    skin = ball.skin
    states = twelve(ball)
    rows = [("VGA 16x13, dark floor", "v", False), ("VGA, light floor", "v", True),
            ("CGA 16x13, black floor", "c", False), ("CGA, cyan/white floor", "c", True),
            ("Hercules 32x21, black floor", "h", False), ("Hercules, half-tone floor", "h", True)]
    sx, sy = 8, 9.6
    hsx, hsy = 4, 4 * HASPECT
    cw = int((BW + 4) * sx)
    chs = []
    cells = []
    for name, kind, light in rows:
        line = []
        for s in states:
            if kind == "v":
                c = cell(vga_of(ball, s), skin.pal, FLOOR_LIGHT if light else FLOOR_DARK, sx, sy)
            elif kind == "c":
                f = cga_frame(ball.geo, skin, vga_of(ball, s))
                c = cell(f, CGA, lambda w, h, L=light: cga_floor(w, h, L), sx, sy)
            else:
                f = herc_of(ball, s)
                c = cell(f, HPAL, lambda w, h, L=light: herc_floor(w, h, L), hsx, hsy, pad=4)
            line.append(c)
        cells.append(line)
        chs.append(max(c.shape[0] for c in line))
    W = 12 * (cw + 4) + 8
    bl = []
    for k in (0, 1, 2, 5):
        bl.append(cell(ball.blur[k][0], skin.pal, FLOOR_DARK, 6, 7.2, pad=1))
        bl.append(cell(cga_frame(ball.bgeo[k], skin, ball.blur[k][0]), CGA,
                       lambda w, h: cga_floor(w, h, False), 6, 7.2, pad=1))
        bl.append(cell(ball.hblur[k][0], HPAL, lambda w, h: herc_floor(w, h, False), 3, 3 * HASPECT,
                       pad=2))
    blh = max(c.shape[0] for c in bl)
    Himg = 26 + sum(h + 22 for h in chs) + blh + 26
    img = Image.new("RGB", (W, Himg), (16, 16, 20))
    yb = Himg - blh - 4
    label(img, (6, yb - 20), "blur frames for travel right, down-right, down and up-left: VGA, CGA, "
          "Hercules of each")
    xb = 4
    for c in bl:
        img.paste(Image.fromarray(c), (xb, yb))
        xb += c.shape[1] + 6
    label(img, (6, 4), "%s - twelve frames (seven of a roll right, five of a roll down) on each "
          "card, true aspect" % skin.name, font=FONTB)
    y = 26
    for (name, kind, light), line, h in zip(rows, cells, chs):
        label(img, (6, y + 2), name)
        for i, c in enumerate(line):
            img.paste(Image.fromarray(c), (4 + i * (cw + 4), y + 20))
        y += h + 22
    return save(img, "cards-%s.png" % skin.name)


def out_strip(balls):
    """Ten consecutive displayed frames at each speed, rolling right. One
    block per technique; A also gets the exact (unquantised) ball beside it,
    and the last rows are the blur regime as the game would show it."""
    skin = balls[0].skin
    sx, sy = 6, 7.2
    cw, ch = int((BW + 2) * sx), int(round((BH + 2) * sy))
    blocks = []
    for b in balls:
        if b.tech == "A":
            blocks.append((b, False, "A: %d pole frames" % NPOLE))
            blocks.append((b, True, "A, exact pole (what endless frames would show)"))
        else:
            blocks.append((b, False, "B: live texture (exact offset)" if b.tech == "B"
                           else "C: %d phases" % (NPH * NPH)))
    lw = 150
    gap = 16
    W = lw + len(blocks) * (10 * cw + gap)
    nrows = len(SPEEDS) + 2
    Himg = 44 + nrows * (ch + 4) + 8
    rows = [(v, False) for v in SPEEDS] + [(16, True), (24, True)]
    bcw = int(BBW * sx)
    bch = int(round(BBH * sy))
    Himg += 2 * (bch - ch)
    img = Image.new("RGB", (W, Himg), (12, 12, 16))
    label(img, (6, 4), "%s - 10 consecutive displayed frames per speed, rolling RIGHT "
          "(read each row left to right)" % skin.name, font=FONTB)
    for bi, (b, exact, name) in enumerate(blocks):
        label(img, (lw + bi * (10 * cw + gap), 24), name)
    y = 44
    for ri, (v, blur) in enumerate(rows):
        deg = math.degrees(v / BR)
        label(img, (6, y + 8), "%d px/frame" % v, font=FONTB)
        label(img, (6, y + 30), "%.0f deg of turn a frame" % deg)
        label(img, (6, y + 46), "%d px/s at 35 fps" % (v * 35))
        if blur:
            label(img, (6, y + 62), "BLUR REGIME", fill=(255, 210, 90))
            label(img, (6, y + 78), "7 frames: one direction,")
            label(img, (6, y + 94), "3 variants, shuffled")
        for bi, (b, exact, name) in enumerate(blocks):
            if blur and exact:
                continue
            b.reset()
            for i in range(7 if blur else 10):
                b.advance(v, 0)
                x = lw + bi * (10 * cw + gap)
                if blur:
                    c = cell(b.shown(True), skin.pal, FLOOR_DARK, sx, sy, pad=0)
                    img.paste(Image.fromarray(c), (x + i * (bcw + 6), y))
                else:
                    c = cell(b.frame(exact=exact), skin.pal, FLOOR_DARK, sx, sy, pad=1)
                    img.paste(Image.fromarray(c), (x + i * cw, y))
        y += (bch if blur else ch) + 4
    return save(img, "strip-%s.png" % skin.name)


# ---- the animated strips ---------------------------------------------------
GW, GH = 320, 100
GSX, GSY = 3, 3.6
G_FLOOR = [(14, 16, 30), (20, 23, 42), (26, 30, 54), (34, 40, 70), (10, 11, 20), (48, 58, 96)]
G_TEXT = [(235, 235, 245), (255, 210, 90), (150, 156, 180)]


def gif_floor():
    """A dark station floor: plates, seams, a few bolts and one hazard line.
    Indices into G_FLOOR."""
    f = np.full((GH, GW), 1, dtype=np.uint8)
    yy, xx = np.mgrid[0:GH, 0:GW]
    f[((xx // 40 + yy // 25) & 1) == 0] = 2
    f[(yy % 25 == 0) | (xx % 40 == 0)] = 0
    f[(yy % 25 == 1) & (xx % 40 > 1)] = 3
    for by in range(4, GH, 25):
        for bx in range(4, GW, 40):
            f[by, bx] = 5
            f[by + 17, bx + 32] = 5
    f[86:88, :] = np.where((xx[86:88] // 6) & 1, 5, 4)
    f[:13, :] = 4
    return f


def gif_passes():
    """The scripted passes: a list of (label, [(x, y_lines), ...])."""
    out = []
    for v in SPEEDS:
        x0 = -BW
        n = (GW + 2 * BW) // v + 1
        if v == 1:
            x0, n = 120, 72                # a slow pass need not cross the strip
        elif v == 2:
            x0, n = 80, 72
        path = [(x0 + i * v, 52.0) for i in range(n)]
        reps = 1 if v < 12 else 2
        out.append(("%2d px/frame  %3d px/s" % (v, v * 35), path * reps))
    # a diagonal, down and to the right, at about 6 pixels a frame
    n = 62
    out.append(("diagonal, 6 px/frame", [(-8 + i * 5.5, 22 + i * 1.05) for i in range(n)]))
    n = 40
    out.append(("diagonal, 10 px/frame", [(330 - i * 9.0, 20 + i * 1.9) for i in range(n)]))
    # a lob: fast, slowing over the top, fast again (crosses the blur threshold)
    path = []
    x, y, vx, vy = 6.0, 92.0, 11.0, -10.0
    while x < GW + 10 and len(path) < 200:
        path.append((x, y))
        x += vx
        y += vy
        vy += 0.7
        if y > 92:
            y, vy = 92, -abs(vy) * 0.78
    out.append(("a lob (speed varies)", path))
    # a curve: a wide S at steady speed
    path = []
    for i in range(80):
        t = i / 79
        path.append((10 + 300 * t, 52 + 30 * math.sin(t * 2 * math.pi * 1.5)))
    out.append(("a curve, about 4-6 px/frame", path))
    return out


def out_gif(ball, blur, name, keep=None):
    skin = ball.skin
    pal = list(G_FLOOR) + [tuple(int(v) for v in c) for c in skin.pal] + list(G_TEXT)
    nb = len(G_FLOOR)
    tw, tk, tg = nb + 16, nb + 17, nb + 18
    flatpal = [v for c in pal for v in c] + [0] * (768 - 3 * len(pal))
    floor = gif_floor()
    OW, OH = int(GW * GSX), int(GH * GSY)
    yi = np.minimum((np.arange(OH) / GSY).astype(int), GH - 1)
    xi = np.minimum((np.arange(OW) / GSX).astype(int), GW - 1)
    frames = []
    kept = {}
    tech = dict(A="pole frames", B="live texture", C="256 phases")[ball.tech]
    head = "%s / %s / %s" % (skin.name, tech, "blur above %g px/frame" % BLUR_ON if blur
                             else "no blur frames")
    textcache = {}
    ball.reset()
    fno = 0
    for lab, path in gif_passes():
        px, py = path[0]
        ball.blurred = False
        for (x, y) in path:
            xr, yr = int(round(x)), int(round(y))
            dx, dy = xr - px, yr - py
            if abs(dx) > GW // 2:                    # a repeat of the pass: no roll
                dx, dy = 0, 0
            px, py = xr, yr
            ball.advance(dx, dy)
            f = ball.shown(blur)
            scene = floor.copy()
            H, W = f.shape
            x0, y0 = xr - ball.hot[0], yr - ball.hot[1]
            xa, ya = max(x0, 0), max(y0, 0)
            xb, yb = min(x0 + W, GW), min(y0 + H, GH)
            if xa < xb and ya < yb:
                sub = f[ya - y0:yb - y0, xa - x0:xb - x0]
                dst = scene[ya:yb, xa:xb]
                m = sub != 255
                dst[m] = sub[m] + nb
            big = scene[yi][:, xi]
            key = (lab, ball.blurred and blur)
            if key not in textcache:
                lay = []
                for txt, xy, font in ((head, (8, 3), FONT), (lab, (8, 21), FONTB),
                                      ("BLUR FRAMES" if key[1] else "", (300, 21), FONTB)):
                    t = Image.new("L", (OW, 44), 0)
                    ImageDraw.Draw(t).text(xy, txt, fill=255, font=font)
                    lay.append(np.asarray(t) > 110)
                textcache[key] = lay
            lay = textcache[key]
            top = big[:44]
            top[lay[0]] = tg
            top[lay[1]] = tw
            top[lay[2]] = tk
            im = Image.fromarray(big, "P")
            im.putpalette(flatpal)
            frames.append(im)
            if keep and fno in keep:
                kept[fno] = im.convert("RGB")
            fno += 1
    path = os.path.join(HERE, name)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=30, loop=0,
                   optimize=False, disposal=1)
    return path, len(frames), kept


# ---- the comparisons -------------------------------------------------------
def out_extra_size(skins):
    """16x13 against 16x14, a probe frame and a globe frame, true aspect."""
    img = Image.new("RGB", (1290, 250), (12, 12, 16))
    label(img, (6, 4), "16x13 (left of each pair) against 16x14, x10 wide / x12 tall; "
          "a true circle is 16 x 13.33", font=FONTB)
    x = 8
    for skin in skins:
        for H in (13, 14):
            g = Geo(BW, H, BR, ASPECT)
            if skin.tech == "A":
                p = np.array([0.55, -0.45, 0.70])
                f = pole_frame(g, skin, p / np.linalg.norm(p))
            else:
                f = tex_frame(g, skin, MAPP * 0.5, MAPP * 0.25)
            c = cell(f, skin.pal, FLOOR_DARK, 10, 12)
            img.paste(Image.fromarray(c), (x, 30))
            label(img, (x, 34 + c.shape[0]), "16x%d" % H)
            x += c.shape[1] + 6
        x += 14
    return save(img, "extra-size.png")


def out_extra_map(globe):
    """The globe's torus map, and the two lookups tried."""
    pal = globe.pal
    mp = globe.map
    k = 6
    img = Image.new("RGB", (64 * k + 16 + 12 * 110, 64 * k + 60), (12, 12, 16))
    label(img, (6, 4), "the 64x64 torus map (materials at shade 2); rows 0-31 pole to pole, "
          "32-63 the mirror", font=FONTB)
    a = pal[mp * 4 + 2]
    img.paste(Image.fromarray(mag(a, k, k)), (8, 28))
    g = Geo(BW, BH, BR, ASPECT)
    x0 = 64 * k + 24
    for r, (lk, nm) in enumerate([(bulge, "u=asin(x), v=asin(y)  (chosen)"),
                                  (bulge_lon, "u=atan2(x,z), v=asin(y)  (true globe from the equator)")]):
        for mode, yoff in (("roll right", 0), ("roll down", 100)):
            y = 28 + r * 200 + yoff
            label(img, (x0, y), "%s - %s, 4 px a frame" % (nm, mode))
            for i in range(10):
                ox = MAPP * 0.5 - (i * 4 * TEX if mode == "roll right" else 0)
                oy = MAPP * 0.25 - (i * 4 * TEX if mode == "roll down" else 0)
                f = tex_frame(g, globe, ox, oy, lookup=lk)
                c = cell(f, pal, FLOOR_DARK, 5, 6, pad=1)
                img.paste(Image.fromarray(c), (x0 + i * 94, y + 18))
    return save(img, "extra-globe-map.png")


def out_extra_shade(ball):
    g = Geo(BW, BH, BR, ASPECT)
    grey = np.array([(20, 20, 24), (90, 90, 100), (170, 170, 180), (255, 255, 255)], dtype=np.uint8)
    img = Image.new("RGB", (460, 190), (12, 12, 16))
    label(img, (6, 4), "the fixed shade map: computed (left), used (right)", font=FONTB)
    for i, sh in enumerate([g.shade, ball.geo.shade]):
        idx = np.where(g.mask, sh, 255).astype(np.uint8)
        c = cell(idx, grey, (60, 20, 20), 12, 14.4, pad=1)
        img.paste(Image.fromarray(c), (8 + i * 226, 28))
    return save(img, "extra-shade.png")


# ---- the case a pole skin cannot show ----------------------------------------
def out_extra_pole_axis(ball):
    """A pole skin is a function of latitude about its pole, so a pole lying
    ALONG the roll axis (across the travel, in the table's plane) is turned
    about itself and the picture cannot change. Rows: the pole on the axis,
    then tilted off it by 15, 30, 45 and 90 degrees; 12 frames at 4 px/frame."""
    skin = ball.skin
    sx, sy = 6, 7.2
    cw, ch = int((BW + 2) * sx), int(round((BH + 2) * sy))
    rows = [(0, "pole ON the roll axis"), (15, "15 degrees off it"), (30, "30 degrees off it"),
            (45, "45 degrees off it"), (90, "90: end over end")]
    lw = 190
    img = Image.new("RGB", (lw + 12 * cw + 8, 44 + len(rows) * (ch + 4) + 6), (12, 12, 16))
    label(img, (6, 4), "%s - rolling RIGHT at 4 px/frame, 12 frames; the roll axis is vertical on "
          "screen. The pole starts on it, or tilted off it" % skin.name, font=FONTB)
    label(img, (lw, 24), "exact pole (128 stored frames can only do worse)")
    for ri, (deg, name) in enumerate(rows):
        y = 44 + ri * (ch + 4)
        label(img, (6, y + 8), name, font=FONTB)
        a = math.radians(deg)
        frac = 1 - math.cos(a)
        if 0 < deg < 90:
            label(img, (6, y + 30), "%.1f%% of all poles are" % (100 * frac))
            label(img, (6, y + 46), "this close to the axis or closer")
        # tilt toward the viewer and a little along the travel, off every axis
        pole = np.array([math.sin(a) * 0.5, -math.cos(a), math.sin(a) * 0.866])
        for i in range(12):
            c = cell(pole_frame(ball.geo, skin, pole), skin.pal, FLOOR_DARK, sx, sy, pad=1)
            img.paste(Image.fromarray(c), (lw + i * cw, y))
            pole = roll_pole(pole, 4, 0)
    return save(img, "extra-pole-axis.png")


# ---- the probe over the real table -------------------------------------------
PLATE = os.path.join(HERE, "..", "art", "eh-vga-plate.png")
# What ehlayout.py's LAYOUTS["glass"] said when this was written; read from
# there when it can be, so a moved framing is followed.
TABLE_FALLBACK = dict(framings=[("TOP", 0), ("HOLE", 150), ("LOWER", 290), ("BASE", 400)], dot=2)


def table_layout():
    """The glass layout out of ../ehlayout.py, without leaving a .pyc there."""
    import importlib.util
    import sys
    path = os.path.join(HERE, "..", "ehlayout.py")
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("ehlayout_for_ffball", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        L = mod.LAYOUTS["glass"]
        return dict(framings=list(L["framings"]), dot=L.get("dot", 2))
    except Exception:                                # absent or mid-edit: use the note above
        return TABLE_FALLBACK
    finally:
        sys.dont_write_bytecode = old


def plate_displays(plate):
    """The displays' rectangles, found IN THE PLATE: the only pixels it has in
    the display shades (80-95). The art and ehlayout.py are edited by other
    hands and can be a step apart; the picture is what the ball is drawn on."""
    mask = (plate >= 80) & (plate <= 95)
    rows = np.flatnonzero(mask.any(1))
    out = []
    if len(rows):
        for run in np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1):
            cols = np.flatnonzero(mask[run[0]:run[-1] + 1].any(0))
            out.append((int(cols[0]), int(run[0]), int(cols[-1]) + 1, int(run[-1]) + 1))
    return out


def light_display(plate, rect, lines, dot, invert):
    """Fill a display's rectangle with a LIT picture, in the display shades
    (palette 80-95): the plate's displays are dark, and a lit one is the
    harder floor for the ball. The picture is a stand-in, not the game's."""
    x0, y0, x1, y1 = rect
    dw, dh = (x1 - x0) // dot, (y1 - y0) // dot
    t = Image.new("L", (dw, dh), 0)
    d = ImageDraw.Draw(t)
    f = ImageFont.load_default(size=max(8, dh // 2 - 3))
    for i, txt in enumerate(lines):
        d.text((2, i * (dh // 2) - 1), txt, fill=255, font=f)
    on = np.asarray(t) > 110
    yy, xx = np.mgrid[0:dh, 0:dw]
    if invert:                                       # the lower half as a lit block
        on = np.where(yy >= dh // 2, ~on, on)
    edge = (yy == 0) | (yy == dh - 1) | (xx == 0) | (xx == dw - 1)
    dots = np.where(on, 95, np.where(edge, 86, 81)).astype(np.uint8)
    plate[y0:y0 + dh * dot, x0:x0 + dw * dot] = np.repeat(np.repeat(dots, dot, 0), dot, 1)


def polyline(points, step):
    """Positions along a polyline every `step` PHYSICAL pixels (a line is
    ASPECT of them), as (x, y_lines)."""
    out, carry = [], 0.0
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        seg = math.hypot(xb - xa, (yb - ya) * ASPECT)
        t = carry
        while t <= seg:
            out.append((xa + (xb - xa) * t / seg, ya + (yb - ya) * t / seg))
            t += step
        carry = t - seg
    return out


TABLE_PASSES = [
    # (framing, name, polyline in world pixels and lines, still: (speed, x, y))
    ("HOLE", "across the accretion disk", [(34, 322), (104, 300), (150, 286), (200, 292), (266, 312)],
     (8, 172, 288)),
    ("HOLE", "up the right orbit lane", [(282, 352), (282, 144)], (8, 282, 250)),
    ("HOLE", "across the lit scanner display", [(66, 236), (120, 196), (176, 172), (232, 146)],
     (8, 150, 184)),
    ("BASE", "across the lit helm display", [(56, 436), (110, 468), (160, 492), (246, 474)],
     (8, 150, 488)),
    ("BASE", "through the flipper zone", [(30, 466), (56, 522), (118, 552), (160, 562),
                                           (202, 550), (252, 500)], (8, 130, 556)),
]


def table_plate(skin):
    """The table's plate with both displays lit, its palette with the skin in
    64-79, and the layout; None if the art is not there or not as expected."""
    if not os.path.exists(PLATE):
        return None
    im = Image.open(PLATE)
    if im.mode != "P" or im.size != (320, 600):
        return None
    plate = np.asarray(im).copy()
    L = table_layout()
    rects = plate_displays(plate)
    words = [(["LOCK 2", "SCAN"], False), (["1250000", "BALL 2"], True)]
    for rect, (lines, inv) in zip(rects, words):
        light_display(plate, rect, lines, L["dot"], inv)
    pal = im.getpalette()
    pal = pal + [0] * (768 - len(pal))
    for i in range(16):
        pal[3 * (64 + i):3 * (64 + i) + 3] = [int(v) for v in skin.pal[i]]
    return plate, pal, L


RIM_SPOTS = [(86, 468), (150, 548), (268, 560), (40, 512), (150, 496), (118, 462), (150, 290),
             (134, 296), (282, 300), (24, 250), (146, 558), (240, 520), (84, 244), (206, 212)]


def out_extra_rim(ball):
    """The one palette-free tweak tried for the table: the disc's edge ring
    never brighter than shade 1. Top row as shipped, bottom row with it, the
    ball set down on the hardest floors (rails, lamps, lit displays, the disk)."""
    got = table_plate(ball.skin)
    if got is None:
        return None
    plate, pal, L = got
    rgb = np.array(pal, dtype=np.uint8).reshape(256, 3)
    g = ball.geo
    dark = Geo(BW, BH, BR, ASPECT)
    dark.shade = np.where(g.ring & (g.shade > 1), 1, g.shade)
    rows = []
    for geo in (g, dark):
        row = []
        for i, (x, y) in enumerate(RIM_SPOTS):
            f = pole_frame(geo, ball.skin, ball.poles[(i * 37) % NPOLE])
            sc = plate[y - 14:y + 14, x - 16:x + 16].copy()
            sub = sc[8:8 + BH, 8:8 + BW]
            m = f != 255
            sub[m] = f[m] + 64
            row.append(mag(rgb[sc], 5, 6))
        rows.append(np.hstack(row))
    a = np.vstack(rows)
    img = Image.new("RGB", (a.shape[1], a.shape[0] + 22), (12, 12, 16))
    label(img, (6, 3), "the probe on the table's hardest floors: as shipped (top), and with the edge "
          "ring held to shade 1 (bottom)")
    img.paste(Image.fromarray(a), (0, 22))
    return save(img, "extra-rim.png")


def out_over_table(ball):
    """The probe rolling over the real Event Horizon art, if it is there."""
    got = table_plate(ball.skin)
    if got is None:
        return None
    plate, pal, L = got
    rgb = np.array(pal, dtype=int).reshape(256, 3)
    used = [i for i in range(64)]                    # caption colours out of the table's own

    def near(c):
        return used[int(np.argmin(((rgb[used] - np.array(c)) ** 2).sum(-1)))]

    c_text, c_dim, c_back = near((255, 255, 255)), near((120, 140, 180)), near((0, 0, 0))
    frm = dict((n, y) for n, y in L["framings"])
    CAP = 26
    OW, OH = 320 * 3, int(200 * 3.6)
    yi = np.minimum((np.arange(OH) / 3.6).astype(int), 199)
    xi = np.arange(OW) // 3
    frames, stills, caps = [], [], {}
    for fname, pname, pts, (sv, sx_, sy_) in TABLE_PASSES:
        top = frm.get(fname, 0)
        view = plate[top:top + 200]
        for v in (4, 8, 12):
            path = polyline(pts, v)
            if v == 4:                               # the slow pass: the middle of the path
                path = path[len(path) // 5:len(path) - len(path) // 5]
            ball.reset()
            px, py = int(round(path[0][0])), int(round(path[0][1]))
            best = None
            for (x, y) in path:
                xr, yr = int(round(x)), int(round(y))
                ball.advance(xr - px, yr - py)
                px, py = xr, yr
                f = ball.shown(True)
                scene = view.copy()
                H, W = f.shape
                x0, y0 = xr - ball.hot[0], yr - top - ball.hot[1]
                xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + W, 320), min(y0 + H, 200)
                if xa < xb and ya < yb:
                    sub = f[ya - y0:yb - y0, xa - x0:xb - x0]
                    dst = scene[ya:yb, xa:xb]
                    m = sub != 255
                    dst[m] = sub[m] + 64
                big = np.full((CAP + OH, OW), c_back, dtype=np.uint8)
                big[CAP:] = scene[yi][:, xi]
                key = (fname, pname, v)
                if key not in caps:
                    t = Image.new("L", (OW, CAP), 0)
                    ImageDraw.Draw(t).text((8, 4), "%s framing: %s, %d px/frame" % (fname, pname, v),
                                           fill=255, font=FONTB)
                    caps[key] = np.asarray(t) > 110
                big[:CAP][caps[key]] = c_text
                pim = Image.fromarray(big, "P")
                pim.putpalette(pal)
                frames.append(pim)
                if v == sv:
                    dist = math.hypot(x - sx_, (y - sy_) * ASPECT)
                    if best is None or dist < best[0]:
                        best = (dist, pim)
            if v == sv:
                stills.append(best[1])
    path = os.path.join(HERE, "over-table.gif")
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=30, loop=0,
                   optimize=False, disposal=1)
    for i, st in enumerate(stills[:1] + stills[2:]):  # the disk, both displays, the flippers
        st.convert("RGB").save(os.path.join(HERE, "over-table-%d.png" % (i + 1)), optimize=True)
    # the orbit lane's still is the least interesting: it goes in as number 5
    stills[1].convert("RGB").save(os.path.join(HERE, "over-table-5.png"), optimize=True)
    return path, len(frames)



# ---- computed figures ------------------------------------------------------
def stats(balls):
    L = []
    L.append("COMPUTED figures (ffball.py). Bytes are raw pixels in the box; no masks, no\n"
             "pre-shifted copies, no index tables. Nothing here is a speed on the 8088.\n")
    vga = BW * BH
    cga = (BW // 4) * BH
    her = (HW // 8) * HH
    bv, bc, bh = BBW * BBH, (BBW // 4) * BBH, (HBW // 8) * HBH
    L.append("box bytes a frame:  VGA %dx%d = %d   CGA %d   Hercules %dx%d = %d" % (
        BW, BH, vga, cga, HW, HH, her))
    L.append("blur box bytes:     VGA %dx%d = %d   CGA %d   Hercules %dx%d = %d\n" % (
        BBW, BBH, bv, bc, HBW, HBH, bh))
    for nm, n in (("A pole frames", NPOLE), ("C texture phases", NPH * NPH)):
        L.append("%-18s %3d frames: VGA %6d  CGA %6d  Hercules %6d" % (nm, n, n * vga, n * cga, n * her))
        L.append("%-18s with 4 pre-shifted copies (5 bytes wide): CGA %6d  Hercules %6d" % (
            "", n * 4 * (BW // 4 + 1) * BH, n * 4 * (HW // 8 + 1) * HH))
    L.append("%-18s map %dx%d = %d bytes + two %d-entry lookups; no frames" % (
        "B live texture", MAPP, MAPP, MAPP * MAPP, BW))
    L.append("%-18s %3d frames: VGA %6d  CGA %6d  Hercules %6d\n" % (
        "blur frames", NBLUR * NVAR, NBLUR * NVAR * bv, NBLUR * NVAR * bc, NBLUR * NVAR * bh))
    L.append("turn of the ball a displayed frame (circumference %.1f px):" % (2 * math.pi * BR))
    for v in SPEEDS:
        d = math.degrees(v / BR)
        L.append("  %2d px/frame = %5.1f deg; a pattern that repeats every half turn sees %5.1f"
                 " of 180" % (v, d, d))
    L.append("")
    # how often a stored frame changes at 1 px/frame
    for b in balls:
        if b.tech == "B":
            continue
        for dname, (dx, dy) in (("right", (1, 0)), ("down", (0, 1 / ASPECT)), ("diagonal", (0.8, 0.5))):
            b.reset()
            last, runs, run = None, [], 0
            for i in range(2000):
                b.advance(dx, dy)
                k = b.index()
                if k != last and last is not None:
                    runs.append(run)
                    run = 0
                run += 1
                last = k
            step = math.hypot(dx, dy * ASPECT)
            runs = np.array(runs[1:]) * step
            L.append("%-7s %s rolling %-8s: a new frame every %.2f px on average "
                     "(shortest %.1f, longest %.1f)" % (b.skin.name, b.tech, dname, runs.mean(),
                                                        runs.min(), runs.max()))
    with open(os.path.join(HERE, "stats.txt"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    return "\n".join(L)


def main():
    probe, planet, globe = Probe(), Planet(), Globe()
    bp, bl = Ball(probe, "A"), Ball(planet, "A")
    bb, bc = Ball(globe, "B"), Ball(globe, "C")
    out_extra_size([probe, planet, globe])
    out_extra_map(globe)
    out_extra_shade(bp)
    out_extra_pole_axis(bp)
    for b in (bp, bl, bc):
        out_sheet(b)
        out_cards(b)
    out_strip([bp])
    out_strip([bl])
    out_strip([bb, bc])
    print(stats([bp, bl, bc]))
    for b in (bp, bl, bb, bc):
        for blur in (True, False):
            nm = "roll-%s-%s%s.gif" % (b.skin.name, b.tech, "" if blur else "-noblur")
            p, n, _ = out_gif(b, blur, nm)
            print("%s: %d frames, %d bytes" % (nm, n, os.path.getsize(p)))
    out_extra_rim(bp)
    got = out_over_table(bp)
    if got is None:
        print("over-table.gif: skipped, ../art/eh-vga-plate.png is not there as a 320x600 "
              "indexed picture")
    else:
        print("over-table.gif: %d frames, %d bytes" % (got[1], os.path.getsize(got[0])))


if __name__ == "__main__":
    main()
