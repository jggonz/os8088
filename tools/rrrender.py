#!/usr/bin/env python3
"""rrrender.py - Regulus Run's reference renderer (COMBAT-PLAN 4).

    python3 tools/rrrender.py --selfcheck
    python3 tools/rrrender.py scene FILE.json --adapter herc|cga|planar16 [--png OUT] [--bin OUT]
    python3 tools/rrrender.py sheet --out DIR

Standard library only. THIS FILE IS NORMATIVE for the integer rasteriser:
R3D's three raster cores must produce these compose bytes exactly. Every
rounding rule is the code below; the comment beside each step names the 8086
instruction whose result it reproduces.

The scene (a Python dict; JSON for the CLI)
-------------------------------------------
    {
      "objects": [            # lattice meshes, at most two (the ship, a station)
        {"model": NAME or a compiled model (rrmodel.compile_file),
         "level": 0|1|2,                        # near, mid, far
         "centre": [x, y, z],                   # view space, HALF-METRES, int16
         "basis": [[Xx,Xy,Xz],[Yx,Yy,Yz],[Zx,Zy,Zz]],   # model axes in view, s2.14
         "range": r}                            # half-metres, u16 (the sim's length)
      ],
      "light": [x, y, z],       # view space, s2.14, pointing TOWARD the light
      "backdrop": None or       # one disc kind (COMBAT-PLAN 4.11)
        {"kind": "sun",    "dir": [x,y,z] s2.14, "radius": tangent 4.12, "mat": m, "shade": s}
        {"kind": "planet", "dir", "radius", "mat", "shade",
                           "night": [ox, oy] (s.7 of the radius), "nightmat", "nightshade"}
        {"kind": "nebula", "blobs": [{"dir", "radius", "mat", "shade"}, ... up to 6]}
      "dust":  [[x, y, mat, shade], ...],              # view pixels
      "lines": [[x0, y0, x1, y1, mat, shade], ...],    # view pixels
    }
View space: x right, y DOWN, z forward. Materials are names or ids
(rrtables.MAT).

Output (Frame)
--------------
    buf     the compose buffer: 1bpp (MSB = leftmost pixel) or 2bpp (pixel 0 in
            bits 7-6, CGA palette 1), stride = geometry["stride"]; for planar16
            a LOGICAL buffer, 4 bits a pixel, high nibble = the even pixel,
            stride w/2
    spans   [(row, x0, x1, colour_or_ink)] every span written, in order
    dirty   [(xbyte0, row0, xbyte1, row1)] byte-aligned rectangles, exclusive
            ends, at most 8; plus `dots`: [(row, xbyte)] for dust
"""
import argparse
import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as T   # noqa: E402
import rrmodel as RM   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(HERE, "..", "apps", "regulus", "models")
Z_MIN = 16             # an object or disc nearer than this along z is not drawn
MAX_DIRTY = 8

_models = {}


def model(name_or_model):
    if isinstance(name_or_model, dict):
        return name_or_model
    if name_or_model not in _models:
        _models[name_or_model] = RM.compile_file(os.path.join(MODEL_DIR, name_or_model + ".rrm"))
    return _models[name_or_model]


def _mat(m):
    return T.MAT[m] if isinstance(m, str) else m


# =====================================================================
# The compose target
# =====================================================================

class Frame:
    def __init__(self, geom):
        self.g = geom
        self.w, self.h, self.fmt = geom["w"], geom["h"], geom["fmt"]
        if self.fmt == "planar16":
            self.stride = self.w // 2
        else:
            self.stride = geom["stride"]
        self.buf = bytearray(self.stride * self.h)
        self.spans = []
        self.rects = []
        self.dots = []
        self.raw = None          # selfcheck: every unclamped span, when a list
        self.ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[self.fmt]   # pixels a card byte
        self._box = None

    # -- box tracking (one box per drawn item) --
    def begin(self):
        self._box = [None, None, None, None]

    def _grow(self, row, x0, x1):
        b = self._box
        if b is None:
            return
        b[0] = x0 if b[0] is None else min(b[0], x0)
        b[2] = x1 if b[2] is None else max(b[2], x1)
        b[1] = row if b[1] is None else min(b[1], row)
        b[3] = row + 1 if b[3] is None else max(b[3], row + 1)

    def end(self):
        b, self._box = self._box, None
        if b and b[0] is not None:
            p = self.ppb
            r = (b[0] // p, b[1], -(-b[2] // p), b[3])
            self.rects.append(r)
            return r
        return None

    # -- the span write: the core of all three raster cores --
    def span(self, row, x0, x1, ink):
        """Fill [x0, x1) of view row `row` with `ink` (an ink index), clamped."""
        if row < 0 or row >= self.h:
            return
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        if x0 >= x1:
            return
        self._grow(row, x0, x1)
        base = row * self.stride
        if self.fmt == "planar16":
            c = T.INK_P16[ink]
            self.spans.append((row, x0, x1, c))
            for x in range(x0, x1):
                self._p16(base, x, c)
            return
        self.spans.append((row, x0, x1, ink))
        if self.fmt == "1bpp":
            pat = T.INK_HERC[ink][row & 3]
            b0, b1 = x0 >> 3, (x1 - 1) >> 3
            m0 = 0xFF >> (x0 & 7)
            m1 = (0xFF << (7 - ((x1 - 1) & 7))) & 0xFF
        else:
            pat = T.INK_CGA[ink][row & 3]
            b0, b1 = x0 >> 2, (x1 - 1) >> 2
            m0 = 0xFF >> (2 * (x0 & 3))
            m1 = (0xFF << (2 * (3 - ((x1 - 1) & 3)))) & 0xFF
        buf = self.buf
        if b0 == b1:
            m = m0 & m1
            buf[base + b0] = (buf[base + b0] & ~m & 0xFF) | (pat & m)
            return
        buf[base + b0] = (buf[base + b0] & ~m0 & 0xFF) | (pat & m0)
        for b in range(b0 + 1, b1):
            buf[base + b] = pat
        buf[base + b1] = (buf[base + b1] & ~m1 & 0xFF) | (pat & m1)

    def _p16(self, base, x, c):
        i = base + (x >> 1)
        if x & 1:
            self.buf[i] = (self.buf[i] & 0xF0) | c
        else:
            self.buf[i] = (self.buf[i] & 0x0F) | (c << 4)

    def dot(self, x, y, ink, record=True):
        """A point or line pixel: the ink's DOT colour (rrtables.DOT_*)."""
        if not (0 <= x < self.w and 0 <= y < self.h):
            return
        self._grow(y, x, x + 1)
        base = y * self.stride
        if self.fmt == "planar16":
            c = T.INK_P16[ink]
            self._p16(base, x, c)
            self.spans.append((y, x, x + 1, c))
        elif self.fmt == "1bpp":
            i = base + (x >> 3)
            m = 0x80 >> (x & 7)
            self.buf[i] = (self.buf[i] & ~m & 0xFF) | (m if T.DOT_HERC[ink] else 0)
            self.spans.append((y, x, x + 1, ink))
        else:
            i = base + (x >> 2)
            sh = 6 - 2 * (x & 3)
            self.buf[i] = (self.buf[i] & ~(3 << sh) & 0xFF) | (T.DOT_CGA[ink] << sh)
            self.spans.append((y, x, x + 1, ink))
        if record:
            self.dots.append((y, x // self.ppb))

    def pixel(self, x, y):
        """Displayed colour index of a pixel (1bpp 0/1, 2bpp 0..3, planar16 role)."""
        base = y * self.stride
        if self.fmt == "1bpp":
            return (self.buf[base + (x >> 3)] >> (7 - (x & 7))) & 1
        if self.fmt == "2bpp":
            return (self.buf[base + (x >> 2)] >> (6 - 2 * (x & 3))) & 3
        v = self.buf[base + (x >> 1)]
        return v & 15 if x & 1 else v >> 4

    def rgb(self, x, y):
        c = self.pixel(x, y)
        if self.fmt == "1bpp":
            return (240, 236, 220) if c else (0, 0, 0)
        if self.fmt == "2bpp":
            return T.CGA_RGB[c]
        r, g, b = T.DAC[c]
        return (r * 255 // 63, g * 255 // 63, b * 255 // 63)


# =====================================================================
# Projection shared by meshes and discs
# =====================================================================

def project_centre(c, g):
    """View-space point (half-metres or s2.14: any unit) -> (cx16, cy16), the
    offset from the view centre in 1/16 pixel, or None when it is not drawn.
        skip if z < Z_MIN, or |x| >> 2 >= z, or |y| >> 2 >= z
        tx = IDIV(x * 4096, z)          truncated toward zero
        cx16 = (tx * fx16) >> 12        IMUL, 32-bit arithmetic shift (floor)
    """
    x, y, z = c
    if z < Z_MIN or (abs(x) >> 2) >= z or (abs(y) >> 2) >= z:
        return None
    tx = T.idiv_trunc(x * 4096, z)
    ty = T.idiv_trunc(y * 4096, z)
    return (tx * g["fx16"]) >> 12, (ty * g["fy16"]) >> 12


# =====================================================================
# Meshes (COMBAT-PLAN 4.2-4.5)
# =====================================================================

def mesh_transform(obj, g):
    """-> dict with screen vertices, or None if culled. Exact integer rules."""
    m = model(obj["model"])
    L = m["levels"][obj.get("level", 0)]
    pc = project_centre(obj["centre"], g)
    if pc is None:
        return None
    cx16, cy16 = pc
    S = T.scale_for_range(obj["range"])
    Px = T.hi16(S, g["F7x"])                 # MUL: floor(S*F7/65536), < 32768
    Py = T.hi16(S, g["F7y"])
    rx16 = (L["radius"] * Px) >> 6           # bounding radius, 1/16 px
    ry16 = (L["radius"] * Py) >> 6
    w8, h8 = g["w"] * 8, g["h"] * 8
    if cx16 + rx16 < -w8 or cx16 - rx16 >= w8 or cy16 + ry16 < -h8 or cy16 - ry16 >= h8:
        return None
    B = obj["basis"]
    sx = [T.hi16(B[i][0], Px) for i in range(3)]   # IMUL high word: 1/256 px a lattice step
    sy = [T.hi16(B[i][1], Py) for i in range(3)]

    def multiples(s, ext):
        # repeated addition: acc = 0x80 (byte) : 0 (word); each k adds
        # ((s & 15) << 4) to the byte and (s >> 4) + carry to the word.
        # Equivalent closed form: T[k] = (k*s + 8) >> 4; T[-k] = -T[k].
        t = {0: 0}
        for k in range(1, ext + 1):
            t[k] = (k * s + 8) >> 4
            t[-k] = -t[k]
        return t

    MX = [multiples(sx[i], L["ext"][i]) for i in range(3)]
    MY = [multiples(sy[i], L["ext"][i]) for i in range(3)]
    xo, yo = g["w"] << 7, g["h"] >> 1
    sv = []
    for v in L["verts"]:
        vx16 = cx16 + MX[0][v[0]] + MX[1][v[1]] + MX[2][v[2]]
        vy16 = cy16 + MY[0][v[0]] + MY[1][v[1]] + MY[2][v[2]]
        # x kept at 1/256 px (24-bit, absolute in the view); y rounded to a row
        sv.append((vx16, (vx16 << 4) + xo, ((vy16 + 8) >> 4) + yo))
    zt = [B[i][2] >> 4 for i in range(3)]          # SAR 4
    lt = obj.get("light") or (0, 0, -16384)
    lo = [(lt[0] * B[i][0] + lt[1] * B[i][1] + lt[2] * B[i][2]) >> 21 for i in range(3)]
    return dict(L=L, sv=sv, zt=zt, lo=lo)


BOX_MARGIN = 3         # pixels: a mesh's box is its VERTICES' box widened by this


def mesh_box(t, g):
    """A mesh's dirty box (COMBAT-PLAN 4.10): the bounding box of ALL its
    projected vertices, not of the spans drawn - R3D knows it before the
    raster and pays nothing a row for it. In view pixels:
        px  = (x256 + 128) >> 8 for every vertex
        x0  = min px - BOX_MARGIN,  x1 = max px + BOX_MARGIN   (x1 exclusive)
        r0  = min row,              r1 = max row               (r1 exclusive:
                                                    polygon() draws y < ybot)
    clamped to the view, then to card bytes: (x0 // ppb, r0, ceil(x1 / ppb),
    r1). None when empty. The margin covers the edge walk's overshoot: a
    RECIP entry rounded up steps at most a/4096 of 1/256 px a row too far
    (a = |dx16| < 4096) and the floor at most 1/256 more: under 1.5 px over
    the tallest edge any ship has (under 180 rows); selfcheck() proves the
    box holds every span over the sheet's poses."""
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    xs = [(s[1] + 128) >> 8 for s in t["sv"]]
    rs = [s[2] for s in t["sv"]]
    x0, x1 = max(min(xs) - BOX_MARGIN, 0), min(max(xs) + BOX_MARGIN, g["w"])
    r0, r1 = max(min(rs), 0), min(max(rs), g["h"])
    if x0 >= x1 or r0 >= r1:
        return None
    return (x0 // ppb, r0, -(-x1 // ppb), r1)


NOCLAMP_MARGIN = 4     # pixels: R3D's clamp-free core (r3c_free) draws a mesh


def mesh_noclamp(t, g):
    """True when every vertex's px is NOCLAMP_MARGIN inside the view's sides:
    then no span of the mesh can leave [0, w) (the edge walk overshoots a
    vertex by under 1.5 px, mesh_box), so R3D draws it with the core that
    does not clamp x. selfcheck() proves it over the sheet's poses."""
    xs = [(s[1] + 128) >> 8 for s in t["sv"]]
    return min(xs) >= NOCLAMP_MARGIN and max(xs) <= g["w"] - NOCLAMP_MARGIN


def draw_mesh(fr, t):
    L, sv, zt, lo = t["L"], t["sv"], t["zt"], t["lo"]
    bits = 0
    for k, p in enumerate(L["planes"]):
        if p[0] * zt[0] + p[1] * zt[1] + p[2] * zt[2] < 0:
            bits |= 1 << k
    for h in L["order"][bits]:
        hull = L["hulls"][h]
        for f in L["faces"][hull["first"]:hull["first"] + hull["count"]]:
            cn = f["cn"]
            if cn[0] * zt[0] + cn[1] * zt[1] + cn[2] * zt[2] >= 0:
                continue                              # back face or edge-on
            sn = f["sn"]
            shade = T.shade_of(sn[0] * lo[0] + sn[1] * lo[1] + sn[2] * lo[2])
            polygon(fr, [sv[i] for i in f["idx"]], T.ink(f["mat"], shade))


def edge_slope(dx16, dy):
    """1/256-pixel step a row (24-bit signed). dy == 1 never steps (0):
        m = (8 * dx16 * RECIP[dy]) >> 14    IMUL, then the 32-bit product
                                            shifted right 14 (floor)
    RECIP[dy] = round(32768 / dy), so m is dx16 * 16 / dy rounded toward
    minus infinity. Both operands are legal IMUL words because no edge is
    taller than RECIP_MAX rows or wider than DX16_MAX (selfcheck proves it for
    every model on every adapter at the nearest range); m then fits 16 bits
    signed: its high byte is the whole pixels, its low the 1/256."""
    assert 0 <= dy <= T.RECIP_MAX and abs(dx16) < T.DX16_MAX, (dx16, dy)
    return (8 * dx16 * T.RECIP[dy]) >> 14


def polygon(fr, pts, ink):
    """Convex polygon, counter-clockwise on screen (front face).
    pts: [(vx16, x256, row)]. Rows top <= y < bottom are drawn; pixel x is
    covered when xl <= x < xr, xl = (xL + 128) >> 8, xr = (xR + 128) >> 8.
    The top vertex is the FIRST with the least row; the left chain walks
    i+1, the right chain i-1."""
    n = len(pts)
    top = min(range(n), key=lambda i: (pts[i][2], i))
    ytop = pts[top][2]
    ybot = max(p[2] for p in pts)
    if ytop == ybot:
        return

    class Edge:
        __slots__ = ("i", "j", "x", "dx", "end")

    def start(e, i, step):
        # advance past horizontal edges; set up the edge from i to its neighbour
        for _ in range(n):
            j = (i + step) % n
            if pts[j][2] > pts[i][2]:
                e.i, e.j = i, j
                e.x = pts[i][1]
                e.dx = edge_slope(pts[j][0] - pts[i][0], pts[j][2] - pts[i][2])
                e.end = pts[j][2]
                return True
            if pts[j][2] < pts[i][2]:
                return False
            i = j
        return False

    le, re_ = Edge(), Edge()
    if not start(le, top, 1) or not start(re_, top, -1):
        return
    y = ytop
    while y < ybot:
        if y >= le.end and not start(le, le.j, 1):
            break
        if y >= re_.end and not start(re_, re_.j, -1):
            break
        if fr.raw is not None:
            fr.raw.append((y, (le.x + 128) >> 8, (re_.x + 128) >> 8))
        fr.span(y, (le.x + 128) >> 8, (re_.x + 128) >> 8, ink)
        le.x += le.dx
        re_.x += re_.dx
        y += 1
        if y >= fr.h:
            break


# =====================================================================
# Discs (COMBAT-PLAN 4.11)
# =====================================================================

def disc_geom(d, g):
    """-> (cxp, cyp, rx, ry) in absolute view pixels, or None.
    rx = (radius * fx16) >> 16, ry = (radius * fy16) >> 16 (MUL high word);
    cxp = ((cx16 + 8) >> 4) + w/2."""
    pc = project_centre(d["dir"], g)
    if pc is None:
        return None
    rx = (d["radius"] * g["fx16"]) >> 16
    ry = (d["radius"] * g["fy16"]) >> 16
    if ry < 1 or rx < 1:
        return None
    cxp = ((pc[0] + 8) >> 4) + g["w"] // 2
    cyp = ((pc[1] + 8) >> 4) + g["h"] // 2
    if cxp + rx < 0 or cxp - rx >= g["w"] or cyp + ry < 0 or cyp - ry >= g["h"]:
        return None
    return cxp, cyp, rx, ry


def disc_span(j, rx, ry):
    """Half-width of disc row j (-ry <= j < ry); k counts outward."""
    k = j if j >= 0 else -j - 1
    return (T.disc_u(ry, k) * rx + 128) >> 8


def draw_disc(fr, d, g):
    dg = disc_geom(d, g)
    if dg is None:
        return
    cxp, cyp, rx, ry = dg
    ink = T.ink(_mat(d["mat"]), d.get("shade", 7))
    for j in range(-ry, ry):
        hx = disc_span(j, rx, ry)
        fr.span(cyp + j, cxp - hx, cxp + hx, ink)
    return dg


def draw_sun(fr, d, g):
    fr.begin()
    dg = draw_disc(fr, d, g)
    if dg:
        cxp, cyp, rx, ry = dg
        ink = T.ink(_mat(d["mat"]), 7)
        line(fr, cxp - 2 * rx, cyp, cxp + 2 * rx - 1, cyp, ink)        # the flare
        line(fr, cxp, cyp - 2 * ry, cxp, cyp + 2 * ry - 1, ink)
    fr.end()


def draw_planet(fr, d, g):
    dg = disc_geom(d, g)
    if dg is None:
        return
    cxp, cyp, rx, ry = dg
    ox = (d["night"][0] * rx) >> 7            # IMUL, SAR 7
    oy = (d["night"][1] * ry) >> 7
    lit = T.ink(_mat(d["mat"]), d.get("shade", 5))
    dark = T.ink(_mat(d.get("nightmat", "night")), d.get("nightshade", 0))
    fr.begin()
    for j in range(-ry, ry):
        hx = disc_span(j, rx, ry)
        a, b = cxp - hx, cxp + hx
        jn = j - oy
        if -ry <= jn < ry:
            hn = disc_span(jn, rx, ry)
            c, e = cxp + ox - hn, cxp + ox + hn
        else:
            c = e = b
        row = cyp + j
        # lit | night | lit, left to right, each pixel once
        fr.span(row, a, min(b, c), lit)
        fr.span(row, max(a, c), min(b, e), dark)
        fr.span(row, max(a, e), b, lit)
    fr.end()


def draw_nebula(fr, d, g):
    fr.begin()
    for blob in d["blobs"][:6]:
        draw_disc(fr, blob, g)
    fr.end()


# =====================================================================
# Lines (COMBAT-PLAN 4.13): Bresenham, every pixel of the unclipped walk
# tested against the view. err starts at major >> 1.
# =====================================================================

def line(fr, x0, y0, x1, y1, ink):
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x1 >= x0 else -1
    sy = 1 if y1 >= y0 else -1
    x, y = x0, y0
    if dx >= dy:
        err = dx >> 1
        for _ in range(dx + 1):
            fr.dot(x, y, ink, record=False)
            err -= dy
            if err < 0:
                y += sy
                err += dx
            x += sx
    else:
        err = dy >> 1
        for _ in range(dy + 1):
            fr.dot(x, y, ink, record=False)
            err -= dx
            if err < 0:
                x += sx
                err += dy
            y += sy


# =====================================================================
# The frame
# =====================================================================

def _merge(rects):
    rects = list(rects)
    changed = True
    while changed:
        changed = False
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a, b = rects[i], rects[j]
                if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                    rects[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                    del rects[j]
                    changed = True
                    break
            if changed:
                break
    while len(rects) > MAX_DIRTY:
        best = None
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a, b = rects[i], rects[j]
                u = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                cost = ((u[2] - u[0]) * (u[3] - u[1]) - (a[2] - a[0]) * (a[3] - a[1])
                        - (b[2] - b[0]) * (b[3] - b[1]))
                if best is None or cost < best[0]:
                    best = (cost, i, j, u)
        _, i, j, u = best
        rects[i] = u
        del rects[j]
    return rects


def render(scene, adapter, prev=None):
    """Scene -> Frame. `prev`: the previous Frame on the same page, whose
    rectangles are erased (they join the dirty list) - COMPOSE starts black."""
    g = T.ADAPTERS[adapter] if isinstance(adapter, str) else adapter
    fr = Frame(g)
    light = scene.get("light", (0, 0, -16384))
    objs = []
    for o in scene.get("objects", [])[:2]:
        o = dict(o, light=light)
        t = mesh_transform(o, g)
        if t:
            objs.append((o["range"], t))
    objs.sort(key=lambda p: -p[0])           # farther first (stable)
    # Boxes are needed before the dust: draw objects into a scratch frame to
    # learn them is NOT how the guest does it - the guest knows each box from
    # its transformed vertices. Same rule: the box of the drawn spans.
    bd = scene.get("backdrop")
    order = []
    if bd:
        order.append(("bd", bd))
    for _, t in objs:
        order.append(("mesh", t))
    boxes = []
    scratch = Frame(g)
    for kind, it in order:
        if kind == "mesh":
            r = mesh_box(it, g)
        else:
            scratch.begin()
            {"sun": draw_sun, "planet": draw_planet, "nebula": draw_nebula}[it["kind"]](scratch, it, g)
            r = scratch.end()
        if r:
            boxes.append(r)
    for r in scratch.rects:
        if r not in boxes:
            boxes.append(r)
    p = fr.ppb
    # 1. dust, skipping pixels inside a live object's box
    for x, y, m, s in scene.get("dust", []):
        if any(b[0] * p <= x < b[2] * p and b[1] <= y < b[3] for b in boxes):
            continue
        fr.dot(x, y, T.ink(_mat(m), s))
    # 2. backdrop, then meshes far to near
    for kind, it in order:
        if kind == "mesh":
            draw_mesh(fr, it)
            r = mesh_box(it, g)
            if r:
                fr.rects.append(r)
        else:
            {"sun": draw_sun, "planet": draw_planet, "nebula": draw_nebula}[it["kind"]](fr, it, g)
    # 3. lines
    for x0, y0, x1, y1, m, s in scene.get("lines", []):
        fr.begin()
        line(fr, x0, y0, x1, y1, T.ink(_mat(m), s))
        fr.end()
    rects = fr.rects + (prev.rects if prev else [])
    fr.dirty = _merge(rects)
    fr.dots = sorted(set(fr.dots))
    return fr


# =====================================================================
# PNG (stdlib only)
# =====================================================================

def write_png(path, width, height, rows):
    """rows: list of bytes objects, each width*3 RGB bytes."""
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


def frame_rows(fr, crop=None, scale=None):
    """RGB rows of a frame (or a crop (x, y, w, h) of it) scaled by the
    adapter's pixel-aspect replication (sx, sy)."""
    sx, sy = scale or fr.g["png_scale"]
    x0, y0, cw, ch = crop or (0, 0, fr.w, fr.h)
    rows = []
    for y in range(y0, y0 + ch):
        r = bytearray()
        for x in range(x0, x0 + cw):
            c = bytes(fr.rgb(x, y)) if 0 <= x < fr.w and 0 <= y < fr.h else b"\x30\x30\x30"
            r += c * sx
        rows.extend([bytes(r)] * sy)
    return rows


def frame_png(fr, path, crop=None):
    rows = frame_rows(fr, crop)
    write_png(path, len(rows[0]) // 3, len(rows), rows)


# =====================================================================
# Scene helpers (host side; the guest's basis comes from the simulation)
# =====================================================================

def euler_basis(yaw, pitch, roll):
    """Model axes in view space, s2.14, from angles in 256ths of a turn:
    roll about the nose, then pitch (nose up positive), then yaw (nose to the
    right positive). Identity = the ship seen from behind, nose away."""
    import math
    a, b, c = (2 * math.pi * v / 256 for v in (yaw, pitch, roll))

    def rz(t):   # roll: about z
        return [[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]]

    def rx(t):   # pitch: nose (+z) toward -y (up)
        return [[1, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]]

    def ry(t):   # yaw: nose (+z) toward +x
        return [[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]]

    def mul(A, Bm):
        return [[sum(A[i][k] * Bm[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    R = mul(ry(a), mul(rx(b), rz(c)))      # columns = model axes in view space
    return [tuple(T.rnd(R[r][i] * 16384) for r in range(3)) for i in range(3)]


def unit(v):
    import math
    L = math.sqrt(sum(c * c for c in v))
    return tuple(T.rnd(c / L * 16384) for c in v)


DEFAULT_LIGHT = unit((-0.45, -0.75, -0.5))     # up, left, behind the viewer


# =====================================================================
# The SCENE packet (REGULUS-SPEC 11): the scene dict as the guest's bytes.
# The layout is read out of apps/regulus/rrabi.inc's RRSC_*/RRSO_*/... equs,
# so it is written in one place.
# =====================================================================

MODEL_IDS = ["fighter", "gunship", "raider", "station"]    # RRMDL_* order
BD_KINDS = {None: 0, "sun": 1, "planet": 2, "nebula": 3}


def abi_equs():
    import re
    out = {}
    path = os.path.join(HERE, "..", "apps", "regulus", "rrabi.inc")
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", line)
        if m:
            try:
                out[m.group(1)] = int(eval(m.group(2), {"__builtins__": {}}, out))
            except Exception:                               # noqa: BLE001
                pass
    return out


def _ink_of(m, s):
    return T.ink(_mat(m), s)


def pack_scene(scene, flags=1, seq=0):
    """scene dict -> RRSC_SIZE bytes. flags defaults to RRSF_EXT (a producer
    owns the packet). Models by name (MODEL_IDS) or id."""
    K = abi_equs()
    b = bytearray(K["RRSC_SIZE"])
    objs = scene.get("objects", [])[:K["RRSC_MAXOBJ"]]
    b[K["RRSC_FLAGS"]] = flags
    b[K["RRSC_NOBJ"]] = len(objs)
    struct.pack_into("<H", b, K["RRSC_SEQ"], seq & 0xFFFF)
    struct.pack_into("<3h", b, K["RRSC_LIGHT"], *scene.get("light", (0, 0, -16384)))
    for i, o in enumerate(objs):
        p = K["RRSC_OBJ"] + i * K["RRSO_SIZE"]
        mid = o["model"] if isinstance(o["model"], int) else MODEL_IDS.index(o["model"])
        b[p + K["RRSO_MODEL"]] = mid
        b[p + K["RRSO_LEVEL"]] = o.get("level", 0)
        struct.pack_into("<3h", b, p + K["RRSO_CENTRE"], *o["centre"])
        struct.pack_into("<9h", b, p + K["RRSO_BASIS"], *[c for ax in o["basis"] for c in ax])
        struct.pack_into("<H", b, p + K["RRSO_RANGE"], o["range"])
    bd = scene.get("backdrop")
    p = K["RRSC_BD"]
    if bd:
        b[p + K["RRSB_KIND"]] = BD_KINDS[bd["kind"]]
        blobs = bd["blobs"][:K["RRSB_MAXBLOB"]] if bd["kind"] == "nebula" else [bd]
        b[p + K["RRSB_NBLOB"]] = len(blobs)
        if bd["kind"] == "planet":
            b[p + K["RRSB_NIGHTX"]] = bd["night"][0] & 255
            b[p + K["RRSB_NIGHTY"]] = bd["night"][1] & 255
            b[p + K["RRSB_NIGHTINK"]] = _ink_of(bd.get("nightmat", "night"), bd.get("nightshade", 0))
        for j, d in enumerate(blobs):
            q = p + K["RRSB_BLOB"] + j * K["RRSD_SIZE"]
            struct.pack_into("<3hH", b, q + K["RRSD_DIR"], *(list(d["dir"]) + [d["radius"]]))
            b[q + K["RRSD_INK"]] = _ink_of(d["mat"], d.get("shade", 5 if bd["kind"] == "planet" else 7))
    dust = scene.get("dust", [])[:K["RRSC_MAXDUST"]]
    lines = scene.get("lines", [])[:K["RRSC_MAXLINE"]]
    b[K["RRSC_NDUST"]] = len(dust)
    b[K["RRSC_NLINE"]] = len(lines)
    for j, (x, y, m, s) in enumerate(dust):
        struct.pack_into("<hhB", b, K["RRSC_DUST"] + j * K["RRSC_DUSTSZ"], x, y, _ink_of(m, s))
    for j, (x0, y0, x1, y1, m, s) in enumerate(lines):
        struct.pack_into("<4hB", b, K["RRSC_LINE"] + j * K["RRSC_LINESZ"], x0, y0, x1, y1, _ink_of(m, s))
    return bytes(b)


def unpack_scene(b):
    """RRSC_SIZE bytes -> (scene dict, flags, seq, drawn). Inks come back as
    (material id, shade) pairs, which render() takes as well as names."""
    K = abi_equs()
    sc = {"light": list(struct.unpack_from("<3h", b, K["RRSC_LIGHT"])), "objects": []}
    for i in range(min(b[K["RRSC_NOBJ"]], K["RRSC_MAXOBJ"])):
        p = K["RRSC_OBJ"] + i * K["RRSO_SIZE"]
        bs = struct.unpack_from("<9h", b, p + K["RRSO_BASIS"])
        sc["objects"].append({
            "model": MODEL_IDS[b[p + K["RRSO_MODEL"]]], "level": b[p + K["RRSO_LEVEL"]],
            "centre": list(struct.unpack_from("<3h", b, p + K["RRSO_CENTRE"])),
            "basis": [list(bs[0:3]), list(bs[3:6]), list(bs[6:9])],
            "range": struct.unpack_from("<H", b, p + K["RRSO_RANGE"])[0]})
    p = K["RRSC_BD"]
    kind = {v: k for k, v in BD_KINDS.items()}[b[p + K["RRSB_KIND"]]]
    sc["backdrop"] = None
    if kind:
        blobs = []
        for j in range(b[p + K["RRSB_NBLOB"]]):
            q = p + K["RRSB_BLOB"] + j * K["RRSD_SIZE"]
            x, y, z, r = struct.unpack_from("<3hH", b, q + K["RRSD_DIR"])
            ink_ = b[q + K["RRSD_INK"]]
            blobs.append({"dir": [x, y, z], "radius": r, "mat": ink_ >> 3, "shade": ink_ & 7})
        if kind == "nebula":
            sc["backdrop"] = {"kind": kind, "blobs": blobs}
        else:
            sc["backdrop"] = dict(blobs[0], kind=kind)
            if kind == "planet":
                sb = lambda v: v - 256 if v > 127 else v   # noqa: E731
                ni = b[p + K["RRSB_NIGHTINK"]]
                sc["backdrop"].update(night=[sb(b[p + K["RRSB_NIGHTX"]]), sb(b[p + K["RRSB_NIGHTY"]])],
                                      nightmat=ni >> 3, nightshade=ni & 7)
    sc["dust"] = []
    for j in range(min(b[K["RRSC_NDUST"]], K["RRSC_MAXDUST"])):
        x, y, i_ = struct.unpack_from("<hhB", b, K["RRSC_DUST"] + j * K["RRSC_DUSTSZ"])
        sc["dust"].append([x, y, i_ >> 3, i_ & 7])
    sc["lines"] = []
    for j in range(min(b[K["RRSC_NLINE"]], K["RRSC_MAXLINE"])):
        x0, y0, x1, y1, i_ = struct.unpack_from("<4hB", b, K["RRSC_LINE"] + j * K["RRSC_LINESZ"])
        sc["lines"].append([x0, y0, x1, y1, i_ >> 3, i_ & 7])
    return (sc, b[K["RRSC_FLAGS"]], struct.unpack_from("<H", b, K["RRSC_SEQ"])[0],
            struct.unpack_from("<H", b, K["RRSC_DRAWN"])[0])


# =====================================================================
# The contact sheet
# =====================================================================

SHEET_SHIPS = ["fighter", "gunship", "raider", "station"]
SHEET_RANGES = [(300, "150 m"), (2000, "1 km"), (5000, "2.5 km"), (24000, "12 km")]
SHEET_POSES = [("3/4 front", 150, 14, 0), ("side", 64, 6, 0), ("3/4 rear", -36, 26, 20),
               ("head-on", 128, 4, 0)]


def ship_scene(name, r, pose, level=0, lat_off=(0, 0)):
    _, yaw, pitch, roll = pose
    return {"objects": [{"model": name, "level": level, "centre": (lat_off[0], lat_off[1], r),
                         "basis": euler_basis(yaw, pitch, roll), "range": r}],
            "light": DEFAULT_LIGHT}


def _blank(w, h, c=(48, 48, 56)):
    return [bytes(c) * w for _ in range(h)]


def _paste(canvas, rows, x, y):
    for i, r in enumerate(rows):
        line_ = canvas[y + i]
        canvas[y + i] = line_[:x * 3] + r + line_[x * 3 + len(r):]


def bbox(fr):
    xs, ys = [], []
    for y in range(fr.h):
        for x in range(fr.w):
            if fr.pixel(x, y):
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def sheet(out):
    os.makedirs(out, exist_ok=True)
    stats = []
    for ad, g in T.ADAPTERS.items():
        sx, sy = g["png_scale"]
        # crop: half the view, centred (the 150 m column shows the whole view)
        cw, ch = g["w"] // 2, g["h"] // 2
        cx0, cy0 = (g["w"] - cw) // 2, (g["h"] - ch) // 2
        cols = [("near", r, lab, 0) for r, lab in SHEET_RANGES] + \
               [("mid", 5000, "2.5 km mid", 1), ("far", 5000, "2.5 km far", 2)]
        for ship in SHEET_SHIPS:
            gap = 6
            W = len(cols) * (cw * sx + gap) + gap
            H = len(SHEET_POSES) * (ch * sy + gap) + gap
            canvas = _blank(W, H)
            for ri, pose in enumerate(SHEET_POSES):
                for ci, (lvn, r, lab, lev) in enumerate(cols):
                    fr = render(ship_scene(ship, r, pose, lev), g)
                    if r == 300:      # the whole view, decimated 2:1 to fit the cell
                        rows = []
                        for y in range(0, g["h"], 2):
                            rr = bytearray()
                            for x in range(0, g["w"], 2):
                                rr += bytes(fr.rgb(x, y)) * sx
                            rows.extend([bytes(rr)] * sy)
                    else:
                        rows = frame_rows(fr, (cx0, cy0, cw, ch))
                    _paste(canvas, rows, gap + ci * (cw * sx + gap), gap + ri * (ch * sy + gap))
                    if r == 5000:
                        b = bbox(fr)
                        stats.append((ad, ship, pose[0], lvn, (b[2] - b[0], b[3] - b[1]) if b else None))
            p = os.path.join(out, "sheet_%s_%s.png" % (ad, ship))
            write_png(p, W, H, canvas)
            print("wrote", p)
        # readability strip: every ship at 2.5 km and 12 km, near level, 2x more zoom
        zc = (g["w"] // 4, g["h"] // 4)
        zx, zy = (g["w"] - zc[0]) // 2, (g["h"] - zc[1]) // 2
        gap = 6
        W = 2 * len(SHEET_POSES) * (zc[0] * sx * 2 + gap) + gap
        H = len(SHEET_SHIPS) * (zc[1] * sy * 2 + gap) + gap
        canvas = _blank(W, H)
        for si, ship in enumerate(SHEET_SHIPS):
            ci = 0
            for r in (5000, 24000):
                for pose in SHEET_POSES:
                    fr = render(ship_scene(ship, r, pose), g)
                    rows = frame_rows(fr, (zx, zy) + zc, (sx * 2, sy * 2))
                    _paste(canvas, rows, gap + ci * (zc[0] * sx * 2 + gap), gap + si * (zc[1] * sy * 2 + gap))
                    ci += 1
        p = os.path.join(out, "read_%s.png" % ad)
        write_png(p, W, H, canvas)
        print("wrote", p)
    print("\napparent size at 2.5 km (bounding box of lit pixels, view pixels):")
    for s in stats:
        print("  %-9s %-8s %-10s %-4s %s" % s)
    return stats


# =====================================================================
# Self-check
# =====================================================================

def selfcheck():
    import time
    t0 = time.time()
    # 1. a square: rows and columns exactly as the rules say
    for ad in T.ADAPTERS:
        g = T.ADAPTERS[ad]
        fr = Frame(g)
        fr.begin()
        # (vx16, x256, row): a 16x8 px box at x 10..26, rows 20..28 (absolute)
        def P(x, y):
            vx16 = (x - g["w"] // 2) * 16
            return (vx16, (vx16 << 4) + (g["w"] << 7), y)
        polygon(fr, [P(10, 20), P(10, 28), P(26, 28), P(26, 20)], T.ink(T.MAT["hull"], 7))
        fr.end()
        b = bbox(fr)
        assert b == (10, 20, 26, 28), (ad, b)
        # reversed winding draws nothing
        fr2 = Frame(g)
        polygon(fr2, [P(10, 20), P(26, 20), P(26, 28), P(10, 28)], T.ink(T.MAT["hull"], 7))
        assert bbox(fr2) is None
    # 2. span writes equal a per-pixel model of the same ink
    g = T.ADAPTERS["cga"]
    fr = Frame(g)
    ink_ = T.ink(T.MAT["red"], 3)
    for x0, x1 in ((0, 1), (3, 9), (5, 6), (1, 255), (250, 300)):
        fr.span(5, x0, x1, ink_)
    for x in range(g["w"]):
        inside = any(a <= x < min(b, g["w"]) for a, b in ((0, 1), (3, 9), (5, 6), (1, 255), (250, 300)))
        pat = T.INK_CGA[ink_][5 & 3]
        want = (pat >> (6 - 2 * (x & 3))) & 3 if inside else 0
        assert fr.pixel(x, 5) == want, x
    # 3. every shipped model renders on every adapter, deterministically
    have = os.path.isdir(MODEL_DIR) and any(f.endswith(".rrm") for f in os.listdir(MODEL_DIR))
    n = 0
    if have:
        for ship in sorted(f[:-4] for f in os.listdir(MODEL_DIR) if f.endswith(".rrm")):
            for ad in T.ADAPTERS:
                for lev in (0, 1, 2):
                    sc = ship_scene(ship, 3000, SHEET_POSES[0], lev)
                    sc["backdrop"] = {"kind": "planet", "dir": unit((0.3, -0.2, 1)), "radius": 600,
                                      "mat": "steel", "shade": 5, "night": [40, 20]}
                    sc["dust"] = [[5, 5, "dust", 7], [100, 60, "dust", 3]]
                    sc["lines"] = [[0, 0, 40, 17, "beam", 7]]
                    a = render(sc, ad)
                    b = render(sc, ad)
                    assert a.buf == b.buf and a.dirty == b.dirty
                    assert bbox(a) is not None
                    assert len(a.dirty) <= MAX_DIRTY
                    n += 1
    # 4. a mesh's box (mesh_box) holds every span it draws, at every range
    #    step's extremes, every sheet pose, every adapter, off every edge
    nb = nc = 0
    if have:
        # 4a: no edge of any model, at the nearest range on any adapter, is
        # taller than RECIP_MAX rows or wider than DX16_MAX (edge_slope's
        # operands): the bounding circle's diameter bounds both
        for ship in SHEET_SHIPS:
            m = model(ship)
            for ad, g in T.ADAPTERS.items():
                Pm = T.max_P(g)
                for L in m["levels"]:
                    d16 = 2 * ((L["radius"] * Pm) >> 6) + 16
                    assert d16 < T.DX16_MAX and d16 // 16 + 1 < T.RECIP_MAX, (ship, ad, d16)
        for ship in SHEET_SHIPS:
            for ad, g in T.ADAPTERS.items():
                for r in (300, 301, 2000, 5000, 24000):
                    for pose in SHEET_POSES + [("roll", 37, 90, 200)]:
                        for off in ((0, 0), (r, 0), (-r, r // 3), (0, -r // 3), (r // 2, r // 5)):
                            sc = ship_scene(ship, r, pose, 0, off)
                            t = mesh_transform(dict(sc["objects"][0], light=sc["light"]), g)
                            if t is None:
                                continue
                            fr = Frame(g)
                            fr.raw = []
                            draw_mesh(fr, t)
                            bx = mesh_box(t, g)
                            for row, x0, x1, _ in fr.spans:
                                assert bx and bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb \
                                    and bx[1] <= row < bx[3], (ship, ad, r, pose, off, bx, row, x0, x1)
                            if mesh_noclamp(t, g):       # 4b: the clamp-free core is safe
                                for row, x0, x1 in fr.raw:
                                    assert x0 >= x1 or (0 <= x0 and x1 <= g["w"]), \
                                        (ship, ad, r, pose, off, row, x0, x1)
                                nc += 1
                            nb += 1
    # 5. the SCENE packet round-trips
    sc = ship_scene("raider", 1234, SHEET_POSES[2], 1, (40, -30))
    sc["objects"].append(dict(sc["objects"][0], model="station", range=4000, centre=(5, 6, 4000)))
    sc["backdrop"] = {"kind": "planet", "dir": [100, -200, 16000], "radius": 600, "mat": 2,
                      "shade": 5, "night": [40, -20], "nightmat": 9, "nightshade": 0}
    sc["dust"] = [[5, 5, 11, 7]]
    sc["lines"] = [[0, 0, 40, -17, 10, 7]]
    u = unpack_scene(pack_scene(sc, seq=7))
    assert u[1:3] == (1, 7)
    assert render(u[0], "cga").buf == render(sc, "cga").buf
    print("rrrender: selfcheck ok (%d model renders, %d boxes proved, %d clamp-free, %.1fs)"
          % (n, nb, nc, time.time() - t0))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    sp = ap.add_subparsers(dest="cmd")
    s = sp.add_parser("scene")
    s.add_argument("file")
    s.add_argument("--adapter", default="herc")
    s.add_argument("--png")
    s.add_argument("--bin")
    sh = sp.add_parser("sheet")
    sh.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
    if a.cmd == "scene":
        with open(a.file) as f:
            sc = json.load(f)
        fr = render(sc, a.adapter)
        print("compose crc32 %08X, %d spans, dirty %s, %d dots" % (
            zlib.crc32(bytes(fr.buf)) & 0xFFFFFFFF, len(fr.spans), fr.dirty, len(fr.dots)))
        if a.png:
            frame_png(fr, a.png)
        if a.bin:
            with open(a.bin, "wb") as f:
                f.write(fr.buf)
    elif a.cmd == "sheet":
        sheet(a.out)
    elif not a.selfcheck:
        ap.print_help()


if __name__ == "__main__":
    main()
