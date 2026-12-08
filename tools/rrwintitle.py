#!/usr/bin/env python3
"""rrwintitle.py - Regulus Run's WINDOWED TITLE, drawn from code (REGULUS-SPEC 15.11).

The desktop window the package opens before its fullscreen bracket is ONE
PICTURE: a space scene, the game's name and the line PRESS ENTER, put down in
one blit (OSAPI_GFX_BLITP on a VGA or an EGA, OSAPI_GFX_BLIT1 on the 1bpp
adapters). This program is that picture's SOURCE (CLAUDE.md, "Treat artwork as
source"): there is no image-generation service in the build, so the scene is
rendered deterministically from the game's OWN assets -

  * the ships and the station: apps/regulus/models/*.rrm through
    tools/rrmodel.py (the near level), flat-shaded with rrtables' material
    ramps and the Regulus-16 roles' DAC colours, exactly the inks R3D uses;
  * the planet, the sun and the nebula: the backdrop kinds' look (a lit disc
    with a night side, a sun with its glow, soft violet blobs), in the same
    roles' colours;
  * the lettering: the cockpit's panel font (apps/excitebike/art/font.txt,
    rrpanel.py's), each font pixel a block, slanted, with a keyline;
  * the stars: a fixed LCG.

THREE COMPOSITIONS are kept (the owner picks; switching is the one constant
COMPOSITION below, and the build follows it):

  A  "the limb"    - the CORSAIR (the default ship) banking over a planet's
                     lit limb, two raiders far off, a small sun
  B  "the station" - the orbital station against a violet nebula, a CORSAIR
                     leaving it, the sun in the corner
  C  "the giant"   - a ringed gas giant's crescent filling the right half,
                     the CORSAIR small against it, the name at the left

Each composition is rendered three ways (REGULUS-SPEC 15.11.2):

  C  COLOUR, 320 x 192, the desktop's sixteen colours as FOUR PLANES
     (OSAPI_GFX_BLITP's layout: every row of plane 0, then plane 1, 2, 3) -
     the VGA's and the EGA's
  T  MONO TALL, 320 x 192, 1bpp - the Hercules', the MCGA's, a VESA desktop's
     (OSAPI_GFX_BLITP refuses one)
  S  MONO SHORT, 320 x 88, 1bpp - a 640 x 200 desktop's (the CGA's), whose
     pixels are 2.4 times taller than wide

Mono is EXPLICIT art, not the colour rounded: an ordered dither of the
scene's luminance, every ship edge a white line over it, the name white on a
black keyline. Grey never reaches a 1bpp adapter.

THE PART (REGULUS-SPEC 15.11.3): a 16-byte head, then the bits -

    +0  db 'RW'       the signature
    +2  db kind       'C', 'T' or 'S'
    +3  db 1          the version
    +4  dw size       the part's bytes, head included (op_into's CX)
    +6  dw w, h       pixels
    +10 dw stride     bytes a row (a plane's row on 'C')
    +12 dw pstep      a plane's bytes (stride * h) on 'C', 0 on a 1bpp one
    +14 dw 0
    +16 the bits

    python3 tools/rrwintitle.py --emit DIR       # DIR/rrwtc.bin rrwtt.bin rrwts.bin
    python3 tools/rrwintitle.py --png DIR [--all] # previews (the wired one, or A B C)
    python3 tools/rrwintitle.py --sizes           # raw and lz4 bytes of each
    python3 tools/rrwintitle.py --selfcheck
"""
import argparse
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrmodel as M           # noqa: E402
import rrtables as T          # noqa: E402

# THE ONE CONSTANT the owner's pick changes (A, B or C): the composition
# `make` builds into REGULUS.O88
COMPOSITION = "A"

# the three pictures: kind, width, height, planes (the SHORT one is the CGA's
# 640 x 200, whose pixel is 2.4 times taller than wide: the scene is the same
# 1.0 x 0.6, so it stands about a tenth taller there)
PICS = (("C", 320, 192, 4), ("T", 320, 192, 1), ("S", 320, 88, 1))
SCENE_H = 0.6                  # the scene's height in widths (320 x 192)
SS = 4                         # supersampling, each axis
HEAD = 16
FONT = os.path.join(ROOT, "apps", "excitebike", "art", "font.txt")
MODELS = os.path.join(ROOT, "apps", "regulus", "models")

# the desktop's sixteen colours (os88api.inc CBLACK..CWHITE), 0..255
EGA = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0),
       (170, 0, 170), (170, 85, 0), (170, 170, 170), (85, 85, 85),
       (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85),
       (255, 85, 255), (255, 255, 85), (255, 255, 255)]
BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def role_rgb(name):
    """a Regulus-16 role's DAC colour (6-bit) as 0..255 floats"""
    r = T.DAC[[n for n, _ in T.ROLES].index(name)]
    return tuple(c * 255.0 / 63.0 for c in r)


# ---------------------------------------------------------------------------
# the font: the panel's 5x7 (ASCII 32..95)
# ---------------------------------------------------------------------------
def load_font():
    g, cur, rows = {}, None, []
    with open(FONT) as f:
        for ln in f:
            ln = ln.rstrip("\n")
            if ln.startswith("glyph"):
                if cur is not None:
                    g[cur] = rows
                cur, rows = int(ln.split()[1]), []
            elif cur is not None and len(ln) == 8 and set(ln) <= set(".#"):
                rows.append(ln)
    if cur is not None:
        g[cur] = rows
    return g


# ---------------------------------------------------------------------------
# a canvas: RGB floats at the supersampled size, plus the overlays the mono
# pictures draw crisp (ship edges)
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, w, h):
        import numpy as np
        self.np = np
        self.w, self.h = w, h
        self.W, self.H = w * SS, h * SS
        self.rgb = np.zeros((self.H, self.W, 3))
        self.edges = []        # (x0, y0, x1, y1) in picture pixels
        self.sx = self.W        # a scene unit across, in canvas pixels
        self.sy = self.H / SCENE_H

    def grid(self):
        np = self.np
        ys, xs = np.mgrid[0:self.H, 0:self.W]
        return (xs + 0.5) / self.sx, (ys + 0.5) / self.sy

    def over(self, col, alpha):
        """composite a colour (3,) or (H,W,3) with alpha (H,W) in 0..1"""
        np = self.np
        a = np.clip(alpha, 0, 1)[..., None]
        self.rgb = self.rgb * (1 - a) + np.asarray(col, dtype=float) * a

    def add(self, col, amount):
        np = self.np
        self.rgb = self.rgb + np.asarray(col, dtype=float) * np.clip(amount, 0, None)[..., None]

    def polygon(self, pts, col):
        from PIL import Image, ImageDraw
        np = self.np
        im = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(im).polygon([(x * self.sx, y * self.sy) for x, y in pts], fill=255)
        self.over(col, np.asarray(im, dtype=float) / 255.0)

    def down(self):
        """the picture-sized RGB (a box filter over SS x SS)"""
        np = self.np
        r = np.clip(self.rgb, 0, 255)
        return r.reshape(self.h, SS, self.w, SS, 3).mean(axis=(1, 3))


# ---------------------------------------------------------------------------
# the scene's pieces
# ---------------------------------------------------------------------------
def lcg(seed):
    s = seed & 0xFFFFFFFF
    while True:
        s = (s * 1103515245 + 12345) & 0xFFFFFFFF
        yield (s >> 8) / float(1 << 24)


def stars(cv, seed, n, keep=None):
    """n stars, a few of them bright with a cross; keep(u, v) False skips one"""
    np = cv.np
    r = lcg(seed)
    for i in range(n):
        u, v, b = next(r), next(r) * SCENE_H, next(r)
        if keep is not None and not keep(u, v):
            continue
        x, y = int(u * cv.sx), int(v * cv.sy)
        lev = 90 + 165 * b ** 2.2
        tint = (lev, lev, min(255.0, lev * 1.08)) if i % 5 else (lev, lev * 0.92, lev * 0.75)
        rad = SS // 2 if b < 0.85 else SS
        cv.rgb[max(0, y - rad):y + rad, max(0, x - rad):x + rad] = tint
        if b > 0.93:                                   # the bright ones' cross
            arm = 3 * SS
            cv.rgb[y - SS // 2:y + SS // 2, max(0, x - arm):x + arm] = np.maximum(
                cv.rgb[y - SS // 2:y + SS // 2, max(0, x - arm):x + arm], lev * 0.7)
            cv.rgb[max(0, y - arm):y + arm, x - SS // 2:x + SS // 2] = np.maximum(
                cv.rgb[max(0, y - arm):y + arm, x - SS // 2:x + SS // 2], lev * 0.7)


def nebula(cv, blobs):
    """soft blobs: (u, v, radius, colour, strength)"""
    np = cv.np
    X, Y = cv.grid()
    for u, v, rad, col, k in blobs:
        d2 = ((X - u) ** 2 + (Y - v) ** 2) / (rad * rad)
        cv.add(col, k * np.exp(-d2 * 2.2))


def sun(cv, u, v, rad, glow):
    np = cv.np
    X, Y = cv.grid()
    d = np.sqrt((X - u) ** 2 + (Y - v) ** 2)
    cv.add(role_rgb("orange"), 0.9 * np.exp(-(d / glow) ** 2 * 3))
    cv.add(role_rgb("yellow"), 0.8 * np.exp(-(d / (glow * 0.45)) ** 2 * 3))
    cv.over((255, 255, 240), (rad - d) * cv.sx / 1.5 + 0.5)


def planet(cv, u, v, rad, light, day, night, rim, bands=None, front=None):
    """a lit sphere: light (x, y, z) in view space TOWARD the light (y down,
    z into the screen); day/night roles' colours; rim the atmosphere's;
    bands: (frequency, depth) stripes of latitude (a gas giant)"""
    np = cv.np
    X, Y = cv.grid()
    dx, dy = (X - u) / rad, (Y - v) / rad
    r2 = dx * dx + dy * dy
    inside = r2 < 1.0
    nz = -np.sqrt(np.clip(1 - r2, 0, 1))           # toward the viewer: -z
    L = np.array(light, dtype=float)
    L = L / np.linalg.norm(L)
    lam = np.clip(dx * L[0] + dy * L[1] + nz * L[2], 0, 1)
    base = np.asarray(day, float)[None, None, :] * np.ones_like(X)[..., None]
    if bands:
        f, depth = bands
        lat = dy + 0.15 * dx
        s = 0.5 + 0.5 * np.sin(lat * f * math.pi)
        s2 = 0.5 + 0.5 * np.sin(lat * f * 2.7 * math.pi + 1.3)
        base = base * (1 - depth * (0.6 * s + 0.4 * s2))[..., None]
    col = base * (0.06 + 0.94 * lam ** 0.8)[..., None] + np.asarray(night, float) * (1 - lam)[..., None] * 0.5
    edge = np.clip((1.0 - np.sqrt(r2)) * rad * cv.sx / 1.2, 0, 1)
    cv.over(col, edge * inside)
    # the atmosphere: a thin lit rim, inside and just outside the limb
    rr = np.sqrt(r2)
    lit = np.clip(dx * L[0] + dy * L[1] + 0.35, 0, 1)
    halo = np.exp(-((rr - 1.0) / 0.035) ** 2) * lit
    cv.add(rim, 0.9 * halo)


def ring(cv, u, v, rad_in, rad_out, tilt, col, half):
    """a planet's ring: an ellipse band, its far (half = 0) or near half"""
    np = cv.np
    X, Y = cv.grid()
    dx, dy = (X - u), (Y - v) / tilt
    rr = np.sqrt(dx * dx + dy * dy)
    band = (rr > rad_in) & (rr < rad_out)
    side = (dy < 0) if half == 0 else (dy >= 0)
    t = (rr - rad_in) / (rad_out - rad_in)
    k = 0.55 + 0.45 * np.cos(t * 9.0)
    cv.over(col, (band & side) * k * 0.95)


def rot(yaw, pitch, roll):
    """yaw about y, pitch about x, roll about z, degrees: a 3x3 (rows)"""
    cy, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    Ry = [[cy, 0, sy_], [0, 1, 0], [-sy_, 0, cy]]
    Rx = [[1, 0, 0], [0, cp, -sp], [0, sp, cp]]
    Rz = [[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]

    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mul(Rz, mul(Rx, Ry))


_MCACHE = {}


def model(name):
    if name not in _MCACHE:
        _MCACHE[name] = M.compile_file(os.path.join(MODELS, name + ".rrm"), proof=False)["levels"][0]
    return _MCACHE[name]


def ship(cv, name, u, v, size, yaw, pitch, roll, light=(0.55, -0.55, -0.62), persp=60.0):
    """a model, flat-shaded as R3D shades it: every visible face its
    material's ramp at the shade the light gives it, far faces first. size =
    scene units a lattice unit; the eye persp lattice units in front"""
    L = model(name)
    R = rot(yaw, pitch, roll)
    V = [tuple(sum(R[i][k] * p[k] for k in range(3)) for i in range(3)) for p in L["verts"]]
    ln = math.sqrt(sum(c * c for c in light))
    Lt = [c / ln for c in light]

    def proj(p):
        k = persp / (persp + p[2])
        return (u + p[0] * size * k, v + p[1] * size * k * 1.0)
    faces = []
    for f in L["faces"]:
        N = f["N"]
        n = [sum(R[i][k] * N[k] for k in range(3)) for i in range(3)]
        nl = math.sqrt(sum(c * c for c in n)) or 1.0
        n = [c / nl for c in n]
        pts = [V[i] for i in f["idx"]]
        c = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
        eye = (0.0, 0.0, -persp)
        if sum(n[k] * (c[k] - eye[k]) for k in range(3)) >= 0:
            continue                                   # facing away
        lam = max(0.0, n[0] * Lt[0] + n[1] * Lt[1] + n[2] * Lt[2])
        shade = min(7, int(round(1 + 6 * lam)))
        role = T.ROLES[T.RAMP[f["mat"]][shade]][0]
        faces.append((c[2], [proj(p) for p in pts], role_rgb(role)))
    faces.sort(key=lambda t: -t[0])
    for _, pts, col in faces:
        cv.polygon(pts, col)
        for i in range(len(pts)):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % len(pts)]
            cv.edges.append((x0, y0, x1, y1))


# ---------------------------------------------------------------------------
# the compositions: each draws its scene on a canvas and says where the name
# and the prompt go (the scene's u, v of each line's centre)
# ---------------------------------------------------------------------------
def comp_a(cv):
    """A: the limb - the CORSAIR banking over a lit planet"""
    stars(cv, 0x5245, 170, keep=lambda u, v: (u - 0.30) ** 2 + (v - 1.06) ** 2 > 0.64 ** 2)
    sun(cv, 0.91, 0.30, 0.011, 0.09)
    planet(cv, 0.30, 1.06, 0.62, (0.75, -0.55, -0.25), role_rgb("steel2"),
           role_rgb("steel1"), role_rgb("cyan"))
    ship(cv, "raider", 0.17, 0.27, 0.0026, 70, -15, 10)
    ship(cv, "raider", 0.25, 0.22, 0.0020, 75, -12, 20)
    ship(cv, "fighter", 0.66, 0.36, 0.0105, 200, -40, -35)
    return (0.5, 0.085, 4), (0.5, 0.555)


def comp_b(cv):
    """B: the station - against a violet nebula, a CORSAIR leaving it"""
    nebula(cv, [(0.24, 0.30, 0.20, role_rgb("violet1"), 0.75),
                (0.40, 0.42, 0.14, role_rgb("violet2"), 0.35),
                (0.10, 0.46, 0.13, role_rgb("red1"), 0.6),
                (0.55, 0.20, 0.16, role_rgb("steel1"), 0.7)])
    stars(cv, 0x4252, 150)
    sun(cv, 0.93, 0.36, 0.012, 0.11)
    ship(cv, "station", 0.27, 0.35, 0.0115, 35, -30, -20)
    ship(cv, "gunship", 0.50, 0.27, 0.0030, 140, -35, 15)
    ship(cv, "fighter", 0.75, 0.37, 0.0085, 160, -18, 22)
    return (0.5, 0.085, 4), (0.5, 0.555)


def comp_c(cv):
    """C: the giant - a ringed gas giant's crescent, the CORSAIR against it"""
    stars(cv, 0x4343, 160, keep=lambda u, v: (u - 0.80) ** 2 + (v - 0.33) ** 2 > 0.30 ** 2)
    ring(cv, 0.80, 0.33, 0.36, 0.48, 0.28, role_rgb("grey3"), 0)
    planet(cv, 0.80, 0.33, 0.30, (-0.85, -0.25, 0.30), role_rgb("orange"),
           role_rgb("red1"), role_rgb("yellow"), bands=(7.0, 0.55))
    ring(cv, 0.80, 0.33, 0.36, 0.48, 0.28, role_rgb("grey3"), 1)
    ship(cv, "fighter", 0.17, 0.44, 0.0055, 120, -25, -30)
    return (0.34, 0.14, 3), (0.34, 0.26)


COMPS = {"A": comp_a, "B": comp_b, "C": comp_c}
NAME = "REGULUS RUN"
PROMPT = "PRESS ENTER"


# ---------------------------------------------------------------------------
# the lettering
# ---------------------------------------------------------------------------
def text_mask(text, bw, bh, slant, font):
    """the panel font, each pixel a bw x bh block, slanted: a list of rows of
    0/1 (the letters' cells, one blank column between)"""
    cols = 6 * len(text) - 1
    wpx = cols * bw + int(math.ceil(7 * bh * slant)) + 1
    rows = [[0] * wpx for _ in range(7 * bh)]
    for ci, ch in enumerate(text):
        g = font.get(ord(ch.upper()), font[32])
        for gy in range(7):
            for gx in range(5):
                if g[gy][gx + 1] != "#":
                    continue
                for yy in range(bh):
                    y = gy * bh + yy
                    off = int((7 * bh - 1 - y) * slant)
                    for xx in range(bw):
                        rows[y][(ci * 6 + gx) * bw + xx + off] = 1
    return rows


def dilate(rows, r=1):
    h, w = len(rows), len(rows[0])
    out = [[0] * (w + 2 * r) for _ in range(h + 2 * r)]
    for y in range(h):
        for x in range(w):
            if rows[y][x]:
                for dy in range(-r, r + 1):
                    for dx in range(-r, r + 1):
                        out[y + r + dy][x + r + dx] = 1
    return out


def lettering(pic, cx, cy, text, bw, bh, slant, font, fill, key, shadow=None, box=False):
    """crisp lettering onto pic (rows of a value each) centred at (cx, cy):
    the keyline (key), a drop shadow (shadow, 2 px down and right), the
    letters (fill(y, x) of the letters' own row and column)"""
    m = text_mask(text, bw, bh, slant, font)
    h, w = len(m), len(m[0])
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    H, W = len(pic), len(pic[0])

    def put(x, y, v):
        if 0 <= x < W and 0 <= y < H:
            pic[y][x] = v
    if box:                                            # a ground of its own
        for y in range(y0 - 3, y0 + h + 3):
            for x in range(x0 - 4, x0 + w + 4):
                put(x, y, key)
    k = dilate(m)
    if shadow is not None:
        for y in range(len(k)):
            for x in range(len(k[0])):
                if k[y][x]:
                    put(x0 - 1 + x + 2, y0 - 1 + y + 2, shadow)
    for y in range(len(k)):
        for x in range(len(k[0])):
            if k[y][x]:
                put(x0 - 1 + x, y0 - 1 + y, key)
    for y in range(h):
        for x in range(w):
            if m[y][x]:
                put(x0 + x, y0 + y, fill(y, h, x))
    return x0, y0, w, h


# ---------------------------------------------------------------------------
# the three pictures
# ---------------------------------------------------------------------------
def nearest(rgb):
    best, bi = None, 0
    for i, c in enumerate(EGA):
        d = (2 * (rgb[0] - c[0]) ** 2 + 4 * (rgb[1] - c[1]) ** 2 + 3 * (rgb[2] - c[2]) ** 2)
        if best is None or d < best:
            best, bi = d, i
    return bi


def quant_colour(img):
    """the scene to the desktop's sixteen: an ordered dither (Bayer 4x4) in
    RGB toward the nearest colour; the near-black stays black"""
    h, w = img.shape[0], img.shape[1]
    out = [[0] * w for _ in range(h)]
    spread = 70.0
    for y in range(h):
        for x in range(w):
            r, g, b = (float(c) for c in img[y, x])
            if 0.30 * r + 0.59 * g + 0.11 * b < 10:
                continue
            t = (BAYER4[y & 3][x & 3] + 0.5) / 16.0 - 0.5
            out[y][x] = nearest((r + t * spread, g + t * spread, b + t * spread))
    return out


def quant_mono(img):
    """luminance to 1bpp: an ordered dither, gamma lifted so the dark scene
    reads; the near-black stays black"""
    h, w = img.shape[0], img.shape[1]
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            r, g, b = (float(c) for c in img[y, x])
            lum = (0.30 * r + 0.59 * g + 0.11 * b) / 255.0
            if lum < 0.05:
                continue
            lum = lum * 0.8
            t = (BAYER4[y & 3][x & 3] + 0.5) / 16.0
            out[y][x] = 1 if lum > t else 0
    return out


def mono_edges(pic, edges, w, h, sx, sy):
    """every visible ship edge a white line (the mono pictures' line art)"""
    for x0, y0, x1, y1 in edges:
        ax, ay, bx, by = x0 * sx, y0 * sy, x1 * sx, y1 * sy
        n = int(max(abs(bx - ax), abs(by - ay))) + 1
        for i in range(n + 1):
            t = i / float(n)
            x, y = int(ax + (bx - ax) * t), int(ay + (by - ay) * t)
            if 0 <= x < w and 0 <= y < h:
                pic[y][x] = 1


def render(comp, kind):
    """(w, h, rows of values): colour indices on 'C', 0/1 on 'T' and 'S'"""
    font = load_font()
    _, w, h, _ = [p for p in PICS if p[0] == kind][0]
    cv = Canvas(w, h)
    (nu, nv, nb), (pu, pv) = COMPS[comp](cv)
    img = cv.down()
    sx, sy = float(w), h / SCENE_H                     # scene units -> pixels
    short = kind == "S"
    if kind == "C":
        pic = quant_colour(img)
        grad = [14, 14, 14, 14, 12, 12, 12, 4]         # yellow, light red, red

        def gfill(y, hh, x):
            return 15 if y == 0 else grad[min(7, y * 8 // hh)]
        lettering(pic, nu * sx, nv * sy, NAME, nb, 4, 0.25, font, gfill, 0, shadow=4)
        lettering(pic, pu * sx, pv * sy, PROMPT, 1, 1, 0.0, font,
                  lambda y, hh, x: 15, 0, box=True)
    else:
        pic = quant_mono(img)
        mono_edges(pic, cv.edges, w, h, sx, sy)
        lettering(pic, nu * sx, nv * sy, NAME, nb, 2 if short else 4, 0.25 if not short else 0.5,
                  font, lambda y, hh, x: 1, 0, shadow=0)
        lettering(pic, pu * sx, pv * sy, PROMPT, 1, 1, 0.0, font,
                  lambda y, hh, x: 1, 0, box=True)
    return w, h, pic


# ---------------------------------------------------------------------------
# the part's bytes, the previews
# ---------------------------------------------------------------------------
def pack(kind, w, h, pic):
    stride = (w + 7) // 8
    planes = 4 if kind == "C" else 1
    body = bytearray()
    for p in range(planes):
        for y in range(h):
            for b in range(stride):
                v = 0
                for k in range(8):
                    x = 8 * b + k
                    if x < w and ((pic[y][x] >> p) & 1 if planes == 4 else pic[y][x]):
                        v |= 0x80 >> k
                body.append(v)
    size = HEAD + len(body)
    head = struct.pack("<2sBBHHHHHH", b"RW", ord(kind), 1, size, w, h, stride,
                       stride * h if planes == 4 else 0, 0)
    return head + bytes(body)


def part_bytes(comp=None):
    """{kind: the part's bytes} for a composition (the wired one by default)"""
    comp = comp or COMPOSITION
    return {k: pack(k, *render(comp, k)) for k, _, _, _ in PICS}


CGA_PAR = 2.4                  # a 640 x 200 pixel's height over its width
HERC_PAR = 1.55                # a 720 x 348 one's (Hercules), EGA's 1.37


def preview(comp, kind, path, par=None, mono_ink=(255, 255, 255)):
    """the picture as the glass shows it: its pixels at their aspect, x2"""
    from PIL import Image
    w, h, pic = render(comp, kind)
    im = Image.new("RGB", (w, h))
    for y in range(h):
        for x in range(w):
            v = pic[y][x]
            im.putpixel((x, y), EGA[v] if kind == "C" else (mono_ink if v else (0, 0, 0)))
    par = par or (CGA_PAR if kind == "S" else 1.0)
    im = im.resize((w * 2, int(round(h * 2 * par))), Image.NEAREST)
    im.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--emit", metavar="DIR")
    ap.add_argument("--png", metavar="DIR")
    ap.add_argument("--all", action="store_true", help="--png and --sizes: A, B and C")
    ap.add_argument("--comp", choices=sorted(COMPS), help="this composition, not COMPOSITION")
    ap.add_argument("--sizes", action="store_true")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    comps = sorted(COMPS) if a.all else [a.comp or COMPOSITION]
    if a.emit:
        os.makedirs(a.emit, exist_ok=True)
        parts = part_bytes(a.comp)
        check(parts)
        for k, data in parts.items():
            out = os.path.join(a.emit, "rrwt%s.bin" % k.lower())
            old = open(out, "rb").read() if os.path.exists(out) else None
            if old != data:
                with open(out, "wb") as f:
                    f.write(data)
    if a.png:
        os.makedirs(a.png, exist_ok=True)
        for c in comps:
            preview(c, "C", os.path.join(a.png, "%s-vga.png" % c))
            preview(c, "C", os.path.join(a.png, "%s-ega.png" % c), par=640 / 350.0 * 3 / 4 * 1.0)
            preview(c, "T", os.path.join(a.png, "%s-herc.png" % c), par=HERC_PAR)
            preview(c, "S", os.path.join(a.png, "%s-cga.png" % c))
    if a.sizes:
        import os88lz
        for c in comps:
            tot = 0
            for k, data in part_bytes(c).items():
                z = len(os88lz.compress(data, os88lz.LZ4))
                tot += z
                print("%s %s: %6d bytes raw, %6d lz4" % (c, k, len(data), z))
            print("%s   : %6d lz4 in all" % (c, tot))
    if a.selfcheck:
        for c in sorted(COMPS):
            check(part_bytes(c))
        print("rrwintitle: selfcheck OK (A, B and C; COMPOSITION %s)" % COMPOSITION)
    return 0


def asm_equ(name):
    """an equate of the spine's (regulus.asm), which reads these parts"""
    import re
    src = open(os.path.join(ROOT, "apps", "regulus", "regulus.asm")).read()
    m = re.search(r"^%s\s+equ\s+(\d+)" % name, src, re.M)
    if not m:
        raise SystemExit("rrwintitle: regulus.asm has no %s" % name)
    return int(m.group(1))


def check(parts):
    """the parts as rr_wtget proves them, and their sizes the frame's
    (rr_wsize's RRW_WIDE, RRW_TALL, RRW_SHORT)"""
    want = {"C": ("RRW_WIDE", "RRW_TALL"), "T": ("RRW_WIDE", "RRW_TALL"),
            "S": ("RRW_WIDE", "RRW_SHORT")}
    for k, data in parts.items():
        sig, kind, ver, size, w, h, stride, pstep, _ = struct.unpack_from("<2sBBHHHHHH", data)
        planes = 4 if kind == ord("C") else 1
        bad = []
        if not (sig == b"RW" and ver == 1 and size == len(data) and chr(kind) == k):
            bad.append("the head")
        if not (stride == (w + 7) // 8 and w % 8 == 0 and 1 <= h <= 255):
            bad.append("the width or the rows")
        if size != HEAD + stride * h * planes or asm_equ("RRW_HEAD") != HEAD:
            bad.append("the size")
        if pstep != (stride * h if planes == 4 else 0) or pstep >= 16384:
            bad.append("the plane step")
        if (w, h) != tuple(asm_equ(n) for n in want[k]):
            bad.append("%dx%d is not the frame's %s x %s" % ((w, h) + want[k]))
        if bad:
            raise SystemExit("rrwintitle: part %s: %s" % (k, ", ".join(bad)))


if __name__ == "__main__":
    sys.exit(main())
