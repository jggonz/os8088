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
      "objects": [            # lattice meshes, at most two (the ship, a station);
                              # None holds a place (slot) and draws nothing
        {"model": NAME or a compiled model (rrmodel.compile_file),
         "level": 0,                            # (one mesh a model, RR_ABI 188:
                                                #  read and written as 0)
         "centre": [x, y, z],                   # view space, HALF-METRES, int16
         "basis": [[Xx,Xy,Xz],[Yx,Yy,Yz],[Zx,Zy,Zz]],   # model axes in view, s2.14
         "range": r}                            # half-metres, u16 (the sim's length)
      ],
      "light": [x, y, z],       # view space, s2.14, pointing TOWARD the light
      "backdrop": None or       # one disc kind (COMBAT-PLAN 4.11)
        {"kind": "sun",    "dir": [x,y,z] s2.14, "radius": tangent 4.12, "mat": m, "shade": s}
        {"kind": "planet", "dir", "radius", "mat", "shade",
                           "night": [nx, ny] (the night side's screen direction,
                           away from the light, s.7), "nightmat", "nightshade"}
      every disc is an N-gon through polygon() (disc_verts), radii <= DISC_RMAX
        {"kind": "nebula", "blobs": [{"dir", "radius", "mat", "shade"}, ... up to 6]}
      "dust":  [[x, y, layer], ...],     # 1/64 view px from the centre, layer 0..7
      "motion": {"move", "yaw", "pitch", "roll"},     # since the last packet
      "dseed": s,                        # the dust generator, 0 = scatter
      "lines": [[x0, y0, x1, y1, mat, shade], ...],    # view pixels
      "interlace": False,       # RRSF_ILACE: the backdrop's discs on EVEN view
                                # rows only, a sun's flare whole (REGULUS-SPEC
                                # 11.3.1); its box listed interlaced, a 5-tuple
      "shipkeep": False,        # RRSF_SHIP: a mesh's rows KEPT and replayed at
                                # its new centre (ship_keep; render's `state`)
      "facet": False,           # RRSF_FACET: the backdrop's FACET_KINDS (a
                                # nebula's blobs) with fewer sides, rrtables
                                # DISC_NRY_FACET (REGULUS-SPEC 5.3, RRO_FACET)
      "flash": [f0, f1],        # RRSC_FLASH by object (packet order): non-zero
                                # draws its every visible face in FLASH_INK
      "marks": [[x0, y0, x1, y1, kind, ink], ...],    # RRSC_MARK, at most 4:
                                # missiles and flares as a few pixels (marks)
      "seq": s,                 # RRSC_SEQ: a flare's twinkle reads it
      "fields": [[cx, cy, rx, ry, seed, n, tick, ink0, ink1, hot], ...],
                                # RRSC_FIELD, at most 2 (RRSF_FIELD): DEBRIS
                                # FIELDS, each n points of R3D's own table
                                # (field_pieces); hot the embers' ink, 0FFh none
    }
A packet's dust is STATE: R3D draws advance(scene), the scene with its dust
stepped (and writes the new dust and seed back into the packet).
View space: x right, y DOWN, z forward. Materials are names or ids
(rrtables.MAT).

Output (Frame)
--------------
    buf     the compose buffer: 1bpp (MSB = leftmost pixel) or 2bpp (pixel 0 in
            bits 7-6, CGA palette 1), stride = geometry["stride"]; for planar16
            a LOGICAL buffer, 4 bits a pixel, high nibble = the even pixel,
            stride w/2; planes(fr) is what R3D leaves on the card (the
            hidden page's view, REGULUS-SPEC 8.3), byte for byte
    spans   [(row, x0, x1, colour_or_ink)] every span written, in order
    dirty   [(xbyte0, row0, xbyte1, row1)] byte-aligned rectangles, exclusive
            ends: the backdrop's and the objects' (dirty_list, at most 6) -
            an INTERLACED box (x0, r0, x1, r1, 1): rows r0, r0 + 2 .. r1 - 1;
            `ldirty` the lines' pieces (line_dirty, at most 128); plus `dots`:
            [(row, xbyte)], this frame's dust and debris pieces (at most
            DK_MAX), then last frame's
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as T   # noqa: E402
import rrmodel as RM   # noqa: E402
import rrbdtpl as BT   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(HERE, "..", "apps", "regulus", "models")
Z_MIN = 16             # an object or disc nearer than this along z is not drawn
MAX_DIRTY = 6          # the slots' rectangles (rrabi RRD_MAXRECT holds 22)
MAX_LDIRTY = 136       # the lines' and marks' pieces (rrabi RRD_MAXLRECT)

_models = {}


def model_name(mid):
    """A model id -> its name: R3D's own (MODEL_IDS, 0..4), a PROP
    (rrmodel.PROP_IDS, 16 up: REGULUS-SPEC 11.6), or None (not drawn)."""
    if 0 <= mid < len(MODEL_IDS):
        return MODEL_IDS[mid]
    if mid in RM.PROP_EMPTY:            # (an empty PROPS row draws nothing:
        return None                     # R3D's own model, its own id - P1)
    return RM.PROP_IDS.get(mid)


def model_id(name):
    """A model's name -> its id (the inverse of model_name)."""
    if name in MODEL_IDS:
        return MODEL_IDS.index(name)
    return {v: k for k, v in RM.PROP_IDS.items()}[name]


def model(name_or_model):
    """A compiled model by name, by id, or as given. A PROP (16 up) is
    apps/regulus/models/props/NAME.rrm - drawn exactly as a built-in: R3D
    converts its guest slot's copy as INIT does its own (11.6)."""
    if isinstance(name_or_model, dict):
        return name_or_model
    if isinstance(name_or_model, int):
        name_or_model = model_name(name_or_model)
    if name_or_model not in _models:
        d = MODEL_DIR if name_or_model not in RM.PROP_IDS.values() else None
        _models[name_or_model] = RM.compile_file(
            os.path.join(d, name_or_model + ".rrm") if d else RM.prop_path(name_or_model))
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
        self.lace = False        # INTERLACE (draw_backdrop under the packet's
                                 # flag): a span on an odd view row is not drawn
        self.ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[self.fmt]   # pixels a card byte
        self._box = None
        self.krec = None         # THE SHIP KEPT (ship_keep): a mesh's rows as
        self.kbytes = 0          # drawn, while one is recorded, and R3D's bytes
        self.kink = None         # (the face's TRUE ink, while it flashes)
        self.bdrec = None        # KEEP (11.3.5): the backdrop record this
                                 # frame's page holds, drawn or kept; None:
                                 # nothing a later frame may keep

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
        if row < 0 or row >= self.h or (self.lace and row & 1):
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

    def pdot(self, x, y, ink, on):
        """1bpp: the pixel lit or black (the lead pip's bars, 13.7) - not
        recorded as a dot"""
        if not (0 <= x < self.w and 0 <= y < self.h):
            return
        self._grow(y, x, x + 1)
        i, m = y * self.stride + (x >> 3), 0x80 >> (x & 7)
        self.buf[i] = self.buf[i] | m if on else self.buf[i] & ~m & 0xFF
        self.spans.append((y, x, x + 1, ink))

    def planes(self):
        """planar16: the view as the card holds it - four planes (bit p of a
        pixel's role in plane p), w/8 bytes a row, bit 7 leftmost - one
        bytes object a plane, rows in order. R3D draws this into the hidden
        page at the view's place, and every byte of the view is written
        exactly as here (everything outside the frame's items is black)."""
        assert self.fmt == "planar16"
        wb = self.w // 8
        out = [bytearray(wb * self.h) for _ in range(4)]
        for y in range(self.h):
            row = self.buf[y * self.stride:(y + 1) * self.stride]
            for x in range(self.w):
                v = row[x >> 1]
                c = v & 15 if x & 1 else v >> 4
                if c:
                    m = 0x80 >> (x & 7)
                    i = y * wb + (x >> 3)
                    for p in range(4):
                        if c >> p & 1:
                            out[p][i] |= m
        return [bytes(o) for o in out]

    def card(self, vy=16, vxb=17, bank=0x2000, row=90):
        """1bpp: the view as a HERCULES PAGE holds it (REGULUS-SPEC 8.4) - a
        list of (offset in the page, the view row's bytes), row y of the view
        at screen row VY + y: bank (VY + y) & 3 at 2000h each, (VY + y) >> 2
        rows of 90 bytes in, from the view's card byte VXB. R3DH draws these
        bytes, every one of them, into the hidden page (page 0 at B000:0, page
        1 at B800:0 - the same offsets), as planes() is planar16's."""
        assert self.fmt == "1bpp"
        out = []
        for y in range(self.h):
            s = vy + y
            out.append(((s & 3) * bank + (s >> 2) * row + vxb,
                        bytes(self.buf[y * self.stride:(y + 1) * self.stride])))
        return out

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

# A model is seen ALONG ITS EYE LINE (REGULUS-SPEC 11.3.4, 2026-12-07): its
# axes turned the shortest way that brings it to the view's centre (the
# frame rrsim.night_vec and fd_roll use) before the weak-perspective
# projection - which projects along the view's AXIS, so a model yawed or
# pitched across the view turned with it, in the plane (up to 21 degrees)
# and in depth (the off-axis angle). The turn is a pair of reflections:
#     u = (E + z) / |E + z|,  E the eye line, = (p f, (1 + w) f) with p =
#         (tx, ty) / 4096 (project_centre's quotients), w = sqrt(1 + |p|^2),
#         f = 1 / sqrt(2 w (w + 1)) - a table by |p| (TURN_F, TURN_G: f and
#         (1 + w) f, s.8 and s.7, by q = (max + (min >> 2) + (min >> 3)) >> 7
#         of |tx|, |ty|, 1/32 a bin, the last one past |p| = 2);
#     B' = B - 2 u (u . B), its z negated
# in bytes: u s.7, B's high bytes (s.6), d = u . B >> 6 (s.7, clamped),
# B'[k] = B[k] - 2 u[k] d (s.14), B'z = 2 u.z d - B.z. Six byte multiplies an
# axis. The LIGHT is not turned and lo is the untouched basis's: a turn
# keeps every dot product, so the shading is the world's already. Skipped -
# the basis as it is - when the turn moves no vertex by a pixel:
# max(|tx|, |ty|) rx16 < 65536 (|p| r < 1 px; 2026-12-07: a fight's frames
# skipped 8% -> 24%, the snap where it engages 1.1 -> 1.3 px median, most of
# it the byte turn's own rounding), so a model at the centre is drawn
# exactly as before.
TURN = True            # host-only: False is the red arm (the view's axis)
TURN_N = 64            # |p| bins of 1/32 (|p| ~ max + 3/8 min): under 2 (63 degrees)


def _turn_tabs():
    F, G = [], []
    for i in range(TURN_N):
        q = (i + 0.5) / 32.0
        w = math.sqrt(1 + q * q)
        f = 1 / math.sqrt(2 * w * (w + 1))
        F.append(int(math.floor(f * 256 + 0.5)))
        G.append(min(127, int(math.floor((1 + w) * f * 128 + 0.5))))
    return F, G


TURN_F, TURN_G = _turn_tabs()


def _cl8(v):
    return max(-128, min(127, v))


def mesh_turn(B, tx, ty, rx16):
    """The basis B turned to the model's eye line (above): -> the turned
    axes, or B itself when the turn is under a pixel."""
    m, n = max(abs(tx), abs(ty)), min(abs(tx), abs(ty))
    if m * rx16 < 65536:
        return B
    i = min((m + (n >> 2) + (n >> 3)) >> 7, TURN_N - 1)
    u = [_cl8((tx * TURN_F[i]) >> 13), _cl8((ty * TURN_F[i]) >> 13), TURN_G[i]]
    out = []
    for v in B:
        d = u[0] * (v[0] >> 8) + u[1] * (v[1] >> 8) + u[2] * (v[2] >> 8)
        d = max(-8192, min(8191, d)) >> 6
        out.append([v[0] - 2 * u[0] * d, v[1] - 2 * u[1] * d, 2 * u[2] * d - v[2]])
        assert all(-32768 <= k < 32768 for k in out[-1]), (B, tx, ty, out)
    return out

LIV_OWN = 3            # R3D's own ships 0..2 take a livery (r3_xform; 11.6.3)


def livery_of(obj):
    """THE LIVERY (REGULUS-SPEC 11.6.3): an object's material map, or None
    (as authored) - a prop's, or R3D's own ship's (RRMDL 0..2, drawn through
    the guest slot); r3_gload maps the faces as it converts the copy."""
    k = obj.get("livery", 0)
    if not k:
        return None
    mo = obj["model"]
    assert not isinstance(mo, dict), "a liveried object names its model"
    mid = mo if isinstance(mo, int) else model_id(mo)
    if LIV_OWN <= mid < len(MODEL_IDS):
        return None
    return RM.livery_map(k)


def _mid(obj):
    mo = obj["model"]
    return mo if isinstance(mo, int) else None if isinstance(mo, dict) else model_id(mo)


def guest_held(objects, i):
    """(REGULUS-SPEC 11.6.3.1, R3D's r3_gprop) True when the scene's OTHER
    object than objects[i] is a PROP (an id past R3D's own; None is no
    object, and FLT's EMPTY 0FFh no prop): ONE guest slot, the prop's - so a
    liveried ship of R3D's own (0..2) draws AS AUTHORED that frame."""
    for j, p in enumerate(objects):
        if j != i and p is not None:
            m = _mid(p)
            if m is not None and len(MODEL_IDS) <= m < 0xFF:
                return True
    return False


def guest_peer(o0, o1):
    """(REGULUS-SPEC 11.6.3.1, R3D's r3_gpeer) True when object 1 is a PROP
    and object 0 - drawn (the caller checks it is in view) - is a prop of
    another id or livery: object 0 keeps the one guest slot, object 1 is
    culled for the frame."""
    if o0 is None or o1 is None:
        return False
    m0, m1 = _mid(o0), _mid(o1)
    prop = lambda m: m is not None and len(MODEL_IDS) <= m < 0xFF
    return (prop(m0) and prop(m1)
            and (m0, o0.get("livery", 0)) != (m1, o1.get("livery", 0)))


def mesh_transform(obj, g):
    """-> dict with screen vertices, or None if culled. Exact integer rules."""
    t = _mesh_transform(obj, g)
    if t is not None:
        lm = livery_of(obj)
        if lm:
            t["lmap"] = lm
    return t


def _mesh_transform(obj, g):
    m = model(obj["model"])
    L = m["levels"][0]              # (one mesh a model: RR_ABI 188)
    if obj.get("persp"):
        return persp_transform(obj, L, g)
    pc = project_centre(obj["centre"], g)
    if pc is None:
        return None
    cx16, cy16 = pc
    tx = T.idiv_trunc(obj["centre"][0] * 4096, obj["centre"][2])   # project_centre's
    ty = T.idiv_trunc(obj["centre"][1] * 4096, obj["centre"][2])
    S = T.scale_for_range(obj["range"])
    big = bool(obj.get("big"))              # RRSOL_BIG (REGULUS-SPEC 17.9): a
    if big:                                 # LARGE object - its scale grown by
        S += (S >> 5) * obj.get("grow", 0)  # g/32 (x1.25: g = 8), its x in
        assert S < 65536, S                 # 1/128 px (R3D's patched xform)
    Px = T.hi16(S, g["F7x"])                 # MUL: floor(S*F7/65536), < 32768
    Py = T.hi16(S, g["F7y"])
    rx16 = (L["radius"] * Px) >> 6           # bounding radius, 1/16 px
    ry16 = (L["radius"] * Py) >> 6
    w8, h8 = g["w"] * 8, g["h"] * 8
    if cx16 + rx16 < -w8 or cx16 - rx16 >= w8 or cy16 + ry16 < -h8 or cy16 - ry16 >= h8:
        return None
    B0 = obj["basis"]
    B = mesh_turn(B0, tx, ty, rx16) if TURN else B0     # its eye line (above)
    # one lattice step in 1/256 px (IMUL high word); a vertex sums three
    # exact multiples k*s, which R3D builds by repeated addition
    # (BIG: x a lattice step in 1/128 px, hi16(B, Px >> 1), and SAR 3 below:
    # y stays 1/256, a station's height being under 128 rows on every view)
    sx = [T.hi16(B[i][0], Px >> 1 if big else Px) for i in range(3)]
    sy = [T.hi16(B[i][1], Py) for i in range(3)]
    xo, yo = g["w"] << 7, g["h"] >> 1
    sv = []
    for v in L["verts"]:
        X = v[0] * sx[0] + v[1] * sx[1] + v[2] * sx[2]      # 1/256 px, a word
        Y = v[0] * sy[0] + v[1] * sy[1] + v[2] * sy[2]
        assert -32768 <= X < 32768 and -32768 <= (cy16 & 15) * 16 + 128 + Y < 32768, (X, Y, cy16)
        vx16 = cx16 + (X >> (3 if big else 4))              # SAR 4 (BIG: SAR 3)
        # x kept at 1/256 px (24-bit, absolute in the view); y rounded to a
        # row: R3D adds (cy16 SAR 4) + h/2 to the high byte of
        # ((cy16 & 15) << 4) + 128 + Y, which is this exactly
        sv.append((vx16, (vx16 << 4) + xo, ((cy16 * 16 + Y + 128) >> 8) + yo))
    zt = [B[i][2] >> 4 for i in range(3)]          # SAR 4
    lt = obj.get("light") or (0, 0, -16384)
    lo = [(lt[0] * B0[i][0] + lt[1] * B0[i][1] + lt[2] * B0[i][2]) >> 20 for i in range(3)]
    kp = None if big else dict(sx=sx, sy=sy, c=(cx16, cy16))    # (ship_keep)
    return dict(L=L, sv=sv, zt=zt, lo=lo, kp=kp)


# =====================================================================
# THE SHIP'S OUTLINE KEPT (REGULUS-SPEC 11.3.6; the packet's RRSF_SHIP)
# =====================================================================
# A ship slides across the view far more than it changes shape, and its
# polygons' set-up costs R3D as much as their rows. Under RRSF_SHIP a mesh
# drawn in full is RECORDED - each face's ink and its rows' spans (R3D keeps
# the SEGMENTS that make them: the rows between two edge events, as r3p_seg
# is entered) - and the next frame may REPLAY the record at the ship's new
# centre instead of transforming, culling and scanning it: the same rows,
# moved by whole pixels, clipped by the view as any span is. A frame replays
# when (ship_keep)
#   - the slot's record is of this model, level and livery;
#   - (it may be replayed frame after frame: the move is against the
#     RECORD, so the error does not add);
#   - the object is not PERSP nor LARGE (a hit FLASH is an ink swap, as
#     ever: the record holds the true inks, and a flashing frame - drawn
#     in full or replayed - puts FLASH_INK down in their place);
#   - each axis's lattice step on the screen - sx[i] and sy[i], 1/256 px:
#     the TURNED basis (mesh_turn's: what the eye sees) scaled for the
#     range - is within SHIP_THR // ext[i] of the record's: the axis's
#     farthest lattice point has moved SHIP_THR / 256 px at most (an axis
#     of no extent, ext[i] = 0, is not asked) - and a record's FIRST replay
#     allows SHIP_FIRST times that: a ship turning fast is then drawn in
#     full every second frame and not every frame, its record one frame
#     old and up to SHIP_FIRST * SHIP_THR / 256 px out;
#   - a record cut by the view's bottom is not moved UP (the rows below the
#     view were never made).
# The move: dx = (cx16 - the record's + 8) >> 4, dy likewise. Its box is the
# record's vertices' box moved (ship_box). A record the bytes do not hold
# (SHIP_KBUF: SHIP_FACE a face, SHIP_SEG a segment, a face's to end) is no record.
# Every build keeps: the 1bpp and 2bpp cores and the planar card's alike.
SHIP_THR = 384         # 1/256 px: an axis tip's move a replay allows
SHIP_FACE, SHIP_SEG = 2, 14     # R3D's record: bytes a face, a segment
SHIP_KBUF = 512        # ...and what one slot's record holds (R3_KBUF)
SHIP_FIRST = 2         # ...times this for a record's first replay (R3_KFIRST)
SHIP_REPLAYS = 1 << 30  # frames in a row one record is replayed for: no limit
                       # in R3D (the move is against the RECORD, so the error
                       # does not add); rrlook's keepN panes set one, to look


def ship_thr(ext):
    return SHIP_THR // ext if ext else 0xFFFF


def ship_keep(k, t, g):
    """-> (dx, dy), the move that replays the kept record k as the mesh t
    (transformed, not PERSP), or None: drawn in full."""
    kp = t.get("kp")
    if (k is None or kp is None or k["used"] >= SHIP_REPLAYS or k["L"] is not t["L"]
            or k["lmap"] != t.get("lmap")):
        return None
    first = 1 if k["used"] else SHIP_FIRST
    for i in range(3):
        thr = ship_thr(t["L"]["ext"][i]) * first
        if abs(kp["sx"][i] - k["sx"][i]) > thr or abs(kp["sy"][i] - k["sy"][i]) > thr:
            return None
    dx = (kp["c"][0] - k["c"][0] + 8) >> 4
    dy = (kp["c"][1] - k["c"][1] + 8) >> 4
    if k["ext"][3] > g["h"] and dy < 0:
        return None
    return dx, dy


def ship_ext(t):
    """A mesh's vertices' extent in view pixels: mesh_box's, unclamped."""
    xs = [(s[1] + 128) >> 8 for s in t["sv"]]
    rs = [s[2] for s in t["sv"]]
    return (min(xs), min(rs), max(xs), max(rs))


def ship_box(e, g):
    """mesh_box of an extent (ship_ext's, moved)."""
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    x0, x1 = max(e[0] - BOX_MARGIN, 0), min(e[2] + BOX_MARGIN, g["w"])
    r0, r1 = max(e[1], 0), min(e[3], g["h"])
    if x0 >= x1 or r0 >= r1:
        return None
    return (x0 // ppb, r0, -(-x1 // ppb), r1)


def ship_record(t, spans, nbytes):
    """The record of a mesh just drawn in full, or None (too long)."""
    kp = t.get("kp")
    if kp is None or nbytes + SHIP_FACE > SHIP_KBUF:
        return None
    return dict(L=t["L"], lmap=t.get("lmap"), sx=kp["sx"], sy=kp["sy"], c=kp["c"],
                ext=ship_ext(t), spans=spans, used=0, nbytes=nbytes + SHIP_FACE)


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


FLASH_INK = 7          # hull, shade 7: solid white on all three formats


# =====================================================================
# A model in TRUE PERSPECTIVE (RRSOL_PERSP: the lanegate's ring, REGULUS-
# SPEC 11.3.3) - flown THROUGH, so its frame passes round the view
# =====================================================================

PERSP_K = 1129          # hu a lattice unit x 64 near: the sim's ring (rrsim
                        # RING_IN / RING_OUT: 300/17 hu, 64 x 17.65)
PERSP_ZN = 16           # the near plane, 1/64 lattice (~4 hu near)
PERSP_MODELS = ("lanegate",)   # the models drawn PERSP: rrsim's LB_RING
PERSP_MAXC = 4          # a PERSP model's face's corners at most: clipped,
                        # PERSP_MAXC + 5 (R3D's r3_pcA/r3_pcB, R3_PMAXC)
PERSP_MAXP = 48         # a face's points after persp_split (r3_pvb, R3_PMAXP)
PERSP_SPLIT = 11        # an edge's |dx16| >> 11, + 1: the pieces it is cut in
PERSP_XM = 4            # pixels: every span of a PERSP face lies within this
                        # of the view's sides (its corners are clamped a pixel
                        # past them, persp_proj, and an edge walks under 1.5 px
                        # past a corner, mesh_box), so R3D draws every PERSP
                        # face with the clamp-free core and its by-x tables
                        # carry PERSP_XM clamped entries past each side (R3_XM,
                        # REGULUS-SPEC 11.3.3.2); draw_mesh asserts it


def persp_k(r):
    """kk, the model's hu a lattice unit x 64 at range r: the size curve's
    own at the centre, (S r) >> 13 (S the RANGE table's: MUL, the 32-bit
    product shifted), until that falls under PERSP_K - near 1 km, where the
    curve meets the ring's true size - and PERSP_K inside it: the ring is
    drawn at its true size as the sim flies through it, and nothing pops
    where the rule changes."""
    return max(PERSP_K, (T.scale_for_range(r) * r) >> 13)


def persp_planes(g):
    """(TX, TY): the view's half-width and half-height plus a pixel, as
    tangents 4.12: ((w8 + 16) << 12) DIV fx16, likewise y."""
    return ((g["w"] * 8 + 16) << 12) // g["fx16"], ((g["h"] * 8 + 16) << 12) // g["fy16"]


def persp_f(V, k, TX, TY):
    """Plane k's value at V (1/64 lattice, view space), 32-bit: inside when
    >= 0. 0 the near plane z >= PERSP_ZN; 1..4 the view's sides with a
    pixel's margin: 4096 x <= TX z, -4096 x <= TX z, y likewise."""
    x, y, z = V
    if k == 0:
        return z - PERSP_ZN
    if k == 1:
        return TX * z - (x << 12)
    if k == 2:
        return TX * z + (x << 12)
    if k == 3:
        return TY * z - (y << 12)
    return TY * z + (y << 12)


def persp_cut(P, Q, a, b):
    """Where P..Q meets a plane, a = f(P) and b = f(Q) on opposite sides:
    |a| and |a| + |b| shifted right together until the sum is under 32768,
    t = (|a| << 14) DIV the sum (0..16384), each component P + ((Q - P) t)
    >> 14 (IMUL, the 32-bit product shifted: floor)."""
    ua, s = abs(a), abs(a) + abs(b)
    while s >= 32768:
        ua, s = ua >> 1, s >> 1
    t = (ua << 14) // s
    assert all(-32768 <= Q[c] - P[c] < 32768 for c in range(3)), (P, Q)
    return [P[c] + (((Q[c] - P[c]) * t) >> 14) for c in range(3)]


def persp_proj(V, g):
    """A view-space point (1/64 lattice, z near PERSP_ZN or more) -> a
    polygon vertex (vx16, x256, row): vx16 = IDIV(x fx16, z) - ONE IMUL and
    one IDIV an axis - clamped to +-(w8 + 16), the side plane's own extent
    (a cut point can lie a unit outside its plane - persp_cut's t is 14
    bits - and near the near plane a unit is pixels; a vertex inside every
    plane is never moved, and no quotient leaves a word: |x fx16| <= (w8 +
    16) z inside, and a unit out adds fx16 / z, asserted); vy16 likewise by
    fy16 and h8 + 16; row = ((vy16 + 8) >> 4) + h/2 (a mesh vertex's)."""
    xl, yl = g["w"] * 8 + 16, g["h"] * 8 + 16
    qx = T.idiv_trunc(V[0] * g["fx16"], V[2])
    qy = T.idiv_trunc(V[1] * g["fy16"], V[2])
    assert -32768 <= qx < 32768 and -32768 <= qy < 32768 and V[2] > 0, (V, qx, qy)
    vx, vy = min(max(qx, -xl), xl), min(max(qy, -yl), yl)
    return (vx, (vx << 4) + (g["w"] << 7), ((vy + 8) >> 4) + (g["h"] >> 1))


def persp_split(pts, g):
    """Every edge cut into n = (|dx16| >> PERSP_SPLIT) + 1 pieces, so each
    is an edge_slope operand (|dx16| < 4096; a stepping edge has dy >= 2,
    so its slope fits a word): the points P + IDIV(d j, n) in vx16 and in
    rows (truncated, so the rows stay monotone)."""
    out = []
    for i, P in enumerate(pts):
        Q = pts[(i + 1) % len(pts)]
        out.append(P)
        dx, dr = Q[0] - P[0], Q[2] - P[2]
        n = (abs(dx) >> PERSP_SPLIT) + 1
        for j in range(1, n):
            x = P[0] + T.idiv_trunc(dx * j, n)
            out.append((x, (x << 4) + (g["w"] << 7), P[2] + T.idiv_trunc(dr * j, n)))
    assert len(out) <= PERSP_MAXP, len(out)
    return out


def persp_transform(obj, L, g):
    """RRSOL_PERSP (REGULUS-SPEC 11.3.3): every vertex placed and projected
    on its own, so a model the eye is INSIDE draws round the view. In 1/64
    lattice (the model's own scale, so a ring 3 km off and one about the
    eye both fit a word):
      kk = persp_k(range); cl = IDIV(c << 12, kk) a component - the centre
        (culled when |c| >= 4 kk: |cl| under 16384, so every V below is a
        word; FLT's RING_PERSP keeps a ring inside that, selfcheck);
      V(v) = cl + (sum_i v_i (B[i] SAR 6)) SAR 2 a component (1/256
        lattice, the tables R3D's r3_mult makes, exact);
      each vertex's OUT mask (the persp_f planes it fails) and, when none,
        its projection; culled when one plane fails every vertex;
      zt = ((B[i] . cl) >> 14) SAR 4: the eye's line to the centre in the
        model's axes, 1/4 lattice - the hull order's plane bits read it as
        they read the view's axis (a PERSP model's split planes pass
        through its origin: selfcheck), and the faces' test (draw_mesh);
      its box the projections' (mesh_box) when no vertex is out, else the
        whole view - and then the clamping core.
    -> mesh_transform's dict, with "persp": the V, masks and planes."""
    c, B, r = obj["centre"], obj["basis"], obj["range"]
    kk = persp_k(r)
    if any(abs(x) >= kk << 2 for x in c):
        return None
    cl = [T.idiv_trunc(x << 12, kk) for x in c]
    b6 = [[B[i][k] >> 6 for k in range(3)] for i in range(3)]
    TX, TY = persp_planes(g)
    V, out, sv = [], [], []
    andm, orm = 31, 0
    for v in L["verts"]:
        P = [cl[k] + ((v[0] * b6[0][k] + v[1] * b6[1][k] + v[2] * b6[2][k]) >> 2) for k in range(3)]
        assert all(-32768 <= x < 32768 for x in P), P
        m = sum(1 << k for k in range(5) if persp_f(P, k, TX, TY) < 0)
        V.append(P)
        out.append(m)
        andm, orm = andm & m, orm | m
        sv.append(persp_proj(P, g) if not m else None)
    if andm:
        return None
    zt = [((B[i][0] * cl[0] + B[i][1] * cl[1] + B[i][2] * cl[2]) >> 14) >> 4 for i in range(3)]
    lt = obj.get("light") or (0, 0, -16384)
    lo = [(lt[0] * B[i][0] + lt[1] * B[i][1] + lt[2] * B[i][2]) >> 20 for i in range(3)]
    t = dict(L=L, sv=sv, zt=zt, lo=lo, g=g,
             persp=dict(V=V, out=out, TX=TX, TY=TY, clip=bool(orm)))
    if orm:
        ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
        t["box"], t["noclamp"] = (0, 0, -(-g["w"] // ppb), g["h"]), False
    else:
        t["box"], t["noclamp"] = mesh_box(t, g), mesh_noclamp(t, g)
    return t


def persp_poly(t, f):
    """A face of a PERSP model as polygon() takes it: its projections when
    no corner is out; [] when every corner fails one plane; else its
    corners in view space clipped in turn by the planes some corner fails
    (Sutherland-Hodgman, persp_cut) and projected; then its edges split
    (persp_split). [] when under three corners are left."""
    pp, g = t["persp"], t["g"]
    orm, andm = 0, 31
    for i in f["idx"]:
        orm, andm = orm | pp["out"][i], andm & pp["out"][i]
    if not orm:
        return persp_split([t["sv"][i] for i in f["idx"]], g)
    if andm:                        # every corner past one plane: none of it
        return []
    poly = [(pp["V"][i], i) for i in f["idx"]]  # (a place, its model vertex
    for k in range(5):                          # or None: a cut point)
        if not orm >> k & 1:        # (only the planes a corner fails: the
            continue                # rest cannot cut it - the cost, 11.3.3)
        fs = [persp_f(P, k, pp["TX"], pp["TY"]) for P, _ in poly]
        nxt = []
        for i, (P, ip) in enumerate(poly):
            j = (i + 1) % len(poly)
            Q, iq = poly[j]
            if fs[i] >= 0:
                nxt.append((P, ip))
            if (fs[i] >= 0) != (fs[j] >= 0):
                # an edge between two MODEL vertices is cut from the one
                # with the lower index, so the two faces that share it cut
                # it at ONE point (REGULUS-SPEC 11.3.3.2: R3D keeps the cut
                # for the second face, r3_pcutc)
                if ip is not None and iq is not None and iq < ip:
                    nxt.append((persp_cut(Q, P, fs[j], fs[i]), None))
                else:
                    nxt.append((persp_cut(P, Q, fs[i], fs[j]), None))
        poly = nxt
        if len(poly) < 3:
            return []
    return persp_split([persp_proj(P, g) for P, _ in poly], g)


def draw_mesh(fr, t, flash=False):
    """flash: a HIT FLASH (RRSC_FLASH, REGULUS-SPEC 11.1) - every visible
    face in FLASH_INK, the same polygons and order: an ink swap at draw
    time, never a second draw (R3D patches its ink sites, r3_drawfx).
    A PERSP model (persp_transform): a face is visible when cn . zt +
    4 (cn . v0) < 0, v0 its first corner - the eye's line to the face in
    1/4 lattice - and is drawn as persp_poly makes it."""
    L, sv, zt, lo = t["L"], t["sv"], t["zt"], t["lo"]
    lm = t.get("lmap")                  # a LIVERY (11.6.3): the face's material
    per = "persp" in t
    pb = None
    bits = 0
    for k, p in enumerate(L["planes"]):
        if p[0] * zt[0] + p[1] * zt[1] + p[2] * zt[2] < 0:
            bits |= 1 << k
    for h in L["order"][bits]:
        hull = L["hulls"][h]
        for f in L["faces"][hull["first"]:hull["first"] + hull["count"]]:
            cn = f["cn"]
            e = cn[0] * zt[0] + cn[1] * zt[1] + cn[2] * zt[2]
            if per:
                v0 = L["verts"][f["idx"][0]]
                e += 4 * (cn[0] * v0[0] + cn[1] * v0[1] + cn[2] * v0[2])
            if e >= 0:
                continue                              # back face or edge-on
            sn = f["sn"]
            shade = T.shade_of(sn[0] * lo[0] + sn[1] * lo[1] + sn[2] * lo[2])
            pts = persp_poly(t, f) if per else [sv[i] for i in f["idx"]]
            if pts and per:
                xs = [(p[1] + 128) >> 8 for p in pts]
                rs = [p[2] for p in pts]
                pb = pb or [min(xs), min(rs), max(xs), max(rs)]
                pb = [min(pb[0], min(xs)), min(pb[1], min(rs)), max(pb[2], max(xs)),
                      max(pb[3], max(rs))]
            if pts:
                n0 = len(fr.raw) if fr.raw is not None else 0
                fr.kink = T.ink(lm[f["mat"]] if lm else f["mat"], shade)
                polygon(fr, pts, FLASH_INK if flash else fr.kink)
                fr.kink = None
                if per and fr.raw is not None:      # R3D's margins (PERSP_XM)
                    assert all(x0 >= x1 or (x0 >= -PERSP_XM and x1 <= fr.w + PERSP_XM)
                               for _, x0, x1 in fr.raw[n0:]), "PERSP_XM"
    if per and t["persp"]["clip"]:
        # A CLIPPED PERSP object's box (REGULUS-SPEC 11.3.3.1): what its
        # drawn faces cover - their corners' px and rows, mesh_box's margin -
        # not the whole view. Made after the faces, so the erase and the
        # list are no bigger than the ring; the dust before them still
        # skips the whole view (persp_transform's box, _render's `live`)
        t["box"] = None if pb is None else px_box(t["g"], pb[0] - BOX_MARGIN, pb[1],
                                                  pb[2] + BOX_MARGIN, pb[3])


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
    if fr.krec is not None:             # (a KEPT ship's face: R3D's two bytes)
        fr.kbytes += SHIP_FACE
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
    seg = True                          # (a SEGMENT: the rows between two edge
    while y < ybot:                     # events - what R3D's r3p_seg runs)
        if y >= le.end:
            if not start(le, le.j, 1):
                break
            seg = True
        if y >= re_.end:
            if not start(re_, re_.j, -1):
                break
            seg = True
        if fr.krec is not None and y < fr.h:
            fr.kbytes += SHIP_SEG if seg else 0
            fr.krec.append((y, (le.x + 128) >> 8, (re_.x + 128) >> 8,
                            ink if fr.kink is None else fr.kink))
        seg = False
        if fr.raw is not None:
            fr.raw.append((y, (le.x + 128) >> 8, (re_.x + 128) >> 8))
        fr.span(y, (le.x + 128) >> 8, (re_.x + 128) >> 8, ink)
        le.x += le.dx
        re_.x += re_.dx
        y += 1
        if y >= fr.h:
            break


# =====================================================================
# Boxes (COMBAT-PLAN 4.10): every drawn item's dirty box, in card bytes
# =====================================================================

def px_box(g, x0, r0, x1, r1):
    """A box in view pixels [x0, x1) x [r0, r1), clamped to the view, to card
    bytes (x0 // ppb, r0, ceil(x1 / ppb), r1); None when empty."""
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    x0, x1 = max(x0, 0), min(x1, g["w"])
    r0, r1 = max(r0, 0), min(r1, g["h"])
    if x0 >= x1 or r0 >= r1:
        return None
    return (x0 // ppb, r0, -(-x1 // ppb), r1)


# =====================================================================
# Discs (COMBAT-PLAN 4.11). A disc is a regular N-gon drawn by polygon() - the
# mesh rasteriser, so R3D draws it with its fast cores - N by its radius in
# rows (rrtables.DISC_N). Its box is ANALYTIC: (cx - rx - DISC_MARGIN, cy -
# ry) to (cx + rx + DISC_MARGIN, cy + ry), a sun's twice the radii for its
# flare - known before a span is drawn, like a mesh's.
# =====================================================================

DISC_MARGIN = 2        # pixels: the edge walk's overshoot past a vertex (< 1.5)
DISC_RMAX = 127        # pixels and rows: the largest radius drawn (a planet's
                       # chord edges are radii, and an edge's 16 dx must stay
                       # under rrtables.DX16_MAX)


def disc_geom(d, g):
    """-> (cxp, cyp, rx, ry) in absolute view pixels, or None.
    rx = min((radius * fx16) >> 16, DISC_RMAX) (MUL high word), ry likewise
    by fy16; cxp = ((cx16 + 8) >> 4) + w/2."""
    pc = project_centre(d["dir"], g)
    if pc is None:
        return None
    rx = min((d["radius"] * g["fx16"]) >> 16, DISC_RMAX)
    ry = min((d["radius"] * g["fy16"]) >> 16, DISC_RMAX)
    if ry < 1 or rx < 1:
        return None
    cxp = ((pc[0] + 8) >> 4) + g["w"] // 2
    cyp = ((pc[1] + 8) >> 4) + g["h"] // 2
    if cxp + rx < 0 or cxp - rx >= g["w"] or cyp + ry < 0 or cyp - ry >= g["h"]:
        return None
    return cxp, cyp, rx, ry


def disc_sc(n, k):
    """(sin, cos) of vertex k of the N-gon, rrtables.DISC_SIN8 units (256 =
    1), by quadrant from the table's quarter turn."""
    q, t = n // 4, T.DISC_SIN8[n]
    if k <= q:
        return t[k], t[q - k]
    if k <= 2 * q:
        return t[2 * q - k], -t[k - q]
    if k <= 3 * q:
        return -t[k - 2 * q], -t[3 * q - k]
    return -t[n - k], t[k - 3 * q]


def disc_verts(cxp, cyp, rx, ry, facet=False):
    """The disc's N-gon, N = DISC_N(ry): vertex k at (-sin, -cos)(2 pi k / N)
    of the radii - the top first, then round to the LEFT: counter-clockwise
    on screen, a front face to polygon(). A quarter is worked out and
    mirrored, in 1/16 pixel:
        s[i] = (SIN8[i] * rx) >> 4,  c[i] = (SIN8[N/4 - i] * ry) >> 4   (MUL)
        S(k), C(k) = s, c of the quadrant's mirror index, with its signs
        x16 = cxp * 16 - S(k),  row = cyp + ((8 - C(k)) SAR 4)
    -> (N, [(x16, x16 << 4, row)]): polygon()'s (vx16, x256, row)."""
    n, s, c = disc_quarter(rx, ry, facet)
    out = []
    for k in range(n):
        S, C = disc_SC(n, s, c, k)
        x16 = cxp * 16 - S
        out.append((x16, x16 << 4, cyp + ((8 - C) >> 4)))
    return n, out


def disc_quarter(rx, ry, facet=False):
    """-> (N, s, c): the N-gon's quarter turn of products (disc_verts);
    facet: N by the FACET option's limits (rrtables DISC_NRY_FACET)."""
    n = T.DISC_N(ry, facet)
    q, t = n // 4, T.DISC_SIN8[n]
    return n, [(t[i] * rx) >> 4 for i in range(q + 1)], [(t[q - i] * ry) >> 4 for i in range(q + 1)]


def disc_SC(n, s, c, k):
    """Vertex k's (S, C), 1/16 pixel, from its quadrant's mirror (disc_verts)."""
    q = n // 4
    k %= n
    if k <= q:
        return s[k], c[k]
    if k <= 2 * q:
        return s[2 * q - k], -c[2 * q - k]
    if k <= 3 * q:
        return -s[k - 2 * q], -c[k - 2 * q]
    return -s[n - k], c[n - k]


def draw_disc(fr, d, g, facet=False):
    dg = disc_geom(d, g)
    if dg is None:
        return None
    ink = T.ink(_mat(d["mat"]), d.get("shade", 7))
    polygon(fr, disc_verts(*dg, facet=facet)[1], ink)
    return dg


def draw_sun(fr, d, g):
    dg = draw_disc(fr, d, g)
    if dg:
        cxp, cyp, rx, ry = dg
        ink = T.ink(_mat(d["mat"]), 7)
        lace, fr.lace = fr.lace, False      # the flare is never interlaced
        line(fr, cxp - 2 * rx, cyp, cxp + 2 * rx - 1, cyp, ink)        # the flare
        line(fr, cxp, cyp - 2 * ry, cxp, cyp + 2 * ry - 1, ink)
        fr.lace = lace


def planet_turn(n, nx, ny):
    """A planet's N-gon TURNED to its light (REGULUS-SPEC 17.9): the light's
    angle a = disc_ang(nx, ny) - the night vector (nx, ny) points away from
    it and vertex k sits at (-sin, -cos)(2 pi k / N), so the vertex toward
    the light has sine nx's way and cosine ny's - in steps of a sixteenth
    of a vertex, (a N) >> 4 = k_s * 16 + d -> (k_s, d): vertex k_s points at
    the light and every vertex is turned by d sixteenths of a step."""
    a = (T.disc_ang(nx, ny) * n) >> 4
    return a >> 4, a & (T.DISC_Q - 1)


def planet_quarter(rx, ry, n, d):
    """-> (A, B, C, D), a quarter of the turned N-gon's products, i = 0..N/4
    - 1, j = 16 i + d: A = (SINQ[j] rx) >> 4, B = (SINQ[NQ/4 - j] ry) >> 4,
    C = (SINQ[NQ/4 - j] rx) >> 4, D = (SINQ[j] ry) >> 4 (four MULs a vertex
    of the quarter: turned, the N-gon has no mirror, only its quarter turn)."""
    t, nq = T.DISC_SINQ[n], n * T.DISC_Q // 4
    js = [i * T.DISC_Q + d for i in range(n // 4)]
    return ([(t[j] * rx) >> 4 for j in js], [(t[nq - j] * ry) >> 4 for j in js],
            [(t[nq - j] * rx) >> 4 for j in js], [(t[j] * ry) >> 4 for j in js])


def planet_SC(n, pq, k):
    """Vertex k's (S, C) of the turned N-gon, 1/16 pixel: the quadrant u = k
    // (N/4) turns (A, B) by u quarter turns - (A, B), (C, -D), (-A, -B),
    (-C, D). d = 0 is disc_SC's N-gon exactly."""
    q = n // 4
    k %= n
    u, i = divmod(k, q)
    A, B, C, D = pq
    return [(A[i], B[i]), (C[i], -D[i]), (-A[i], -B[i]), (-C[i], D[i])][u]


def planet_verts(dg, n, pq):
    cxp, cyp = dg[0], dg[1]
    out = []
    for k in range(n):
        S, C = planet_SC(n, pq, k)
        x16 = cxp * 16 - S
        out.append((x16, x16 << 4, cyp + ((8 - C) >> 4)))
    return out


def draw_planet(fr, d, g, phased=False):
    """A planet is HALF LIT, the terminator straight through the centre at
    right angles to the light (the night vector gives the direction only):
    the N-gon - TURNED so that vertex k_s points at the light (planet_turn:
    to 1/16 of a vertex's step; until 2026-12-06 the light took the nearest
    vertex, so a roll turned the terminator in steps of 22.5 to 45 degrees)
    - cut through the two vertices a quarter turn either side of k_s and its
    centre (cxp * 16, cyp) - so no edge is longer than a radius - into two
    polygons, every pixel drawn once: the lit half, the arc k_s - N/4 .. k_s
    + N/4 and the centre, then the night half, the arc k_s + N/4 .. k_s +
    3N/4 and the centre."""
    dg = disc_geom(d, g)
    if dg is None:
        return
    n = T.DISC_N(dg[3])
    ks, dd = planet_turn(n, d["night"][0], d["night"][1])
    pq = planet_quarter(dg[2], dg[3], n, dd)
    v = planet_verts(dg, n, pq)
    q = n // 4
    lit = T.ink(_mat(d["mat"]), d.get("shade", 5))
    dark = T.ink(_mat(d.get("nightmat", "night")), d.get("nightshade", 0))
    c = (dg[0] * 16, dg[0] * 256, dg[1])
    ph = phase_of(d.get("phase", 0)) if phased else 0
    if ph == 0:
        polygon(fr, [v[(ks - q + j) % n] for j in range(2 * q + 1)] + [c], lit)
        polygon(fr, [v[(ks + q + j) % n] for j in range(2 * q + 1)] + [c], dark)
        return
    if ph == PHASE_FULL:                    # full: the whole disc lit
        polygon(fr, v, lit)
        return
    # GIBBOUS (ph > 0): the night half as today, then the LIT side over it - the
    # sun's half and the terminator's half-ellipse, one convex polygon; a
    # CRESCENT (ph < 0) the other way round: the lit half, then the dark side
    # over it. Every pixel of the disc once, and the half-ellipse's twice.
    t = abs(ph)
    if ph > 0:
        polygon(fr, [v[(ks + q + j) % n] for j in range(2 * q + 1)] + [c], dark)
        polygon(fr, [v[(ks - q + j) % n] for j in range(2 * q + 1)]
                + [phase_vtx(dg, n, pq, ks, ks + j, t) for j in range(q + 1, 3 * q)], lit)
    else:
        polygon(fr, [v[(ks - q + j) % n] for j in range(2 * q + 1)] + [c], lit)
        polygon(fr, [v[(ks + q + j) % n] for j in range(2 * q + 1)]
                + [phase_vtx(dg, n, pq, ks, ks + j, t) for j in range(3 * q + 1, 5 * q)], dark)


PHASE_FULL = 127       # RRSB_PHASE 127: the whole disc lit, one polygon
PHASE_RIM = 108        # a phase under -PHASE_RIM is drawn AS -PHASE_RIM: a NEW
                       # planet keeps a hairline crescent of limb. A dark disc
                       # on a black sky is no disc at all - the night ink is
                       # black on the CGA and a sparse dither on Hercules - so
                       # the limb is what shows the planet is there (17.9)


def phase_of(p):
    """RRSB_PHASE as R3D reads it: a signed byte, clamped to -PHASE_RIM."""
    p = p - 256 if p > 127 else p
    return max(-PHASE_RIM, p)


def phase_vtx(dg, n, pq, ks, k, t):
    """The TERMINATOR's point for vertex k (REGULUS-SPEC 17.9): the chord
    through vertices ks +- N/4 halves the disc; k's mirror across it is m =
    2 ks + N/2 - k, and the point is k pulled toward its mirror by the phase
    t = |RRSB_PHASE| (0..126) - the half-ellipse through the chord's ends whose
    other semi-axis is t/128 of the radius:
        S' = ((128 + t) S(k) + (128 - t) S(m)) SAR 8     (IMUL, ADD, SAR)
        C' likewise;  x16 = cxp * 16 - S',  row = cyp + ((8 - C') SAR 4)
    as disc_verts makes a vertex of (S, C) - of the TURNED N-gon (planet_SC),
    which is symmetric about vertex k_s's axis, so the mirror is a vertex."""
    sk, ck = planet_SC(n, pq, k)
    sm, cm = planet_SC(n, pq, 2 * ks + n // 2 - k)
    S_ = ((128 + t) * sk + (128 - t) * sm) >> 8
    C_ = ((128 + t) * ck + (128 - t) * cm) >> 8
    x16 = dg[0] * 16 - S_
    return (x16, x16 << 4, dg[1] + ((8 - C_) >> 4))


# THE FACET OPTION (REGULUS-SPEC 5.3, RRO_FACET; the packet's RRSF_FACET): the
# backdrop kinds that OPT IN to fewer sides (rrtables DISC_NRY_FACET) - R3D's
# r3_fckind, by RRBD_* kind. A planet does not (the owner, 2026-12-07: it did
# not look right on one); a kind added later opts in here and there.
TPL_KINDS = tuple(BT.KINDS)    # (REGULUS-SPEC 11.7) the TEMPLATE kinds
FACET_KINDS = ("nebula",) + TPL_KINDS   # FAST BACKDROPS: a template kind's
                                        # FAST ops, its discs with fewer sides


def draw_nebula(fr, d, g, facet=False):
    for blob in d["blobs"][:6]:
        draw_disc(fr, blob, g, facet)


def tpl_circle(dg):
    """A template's unit circle's box in view pixels, a pixel more each way
    (a line's end or a sub-disc's rounding reaches one past the radius):
    every point of every op list lies in it (tests/unit/t_regulus_bdtpl.py),
    so tpl_box's is never outside it."""
    cxp, cyp, rx, ry = dg
    return (cxp - rx - DISC_MARGIN - 1, cyp - ry - 1, cxp + rx + DISC_MARGIN + 1, cyp + ry + 2)


def tpl_box(bd, dg, facet=False):
    """A template's box in view pixels [x0, x1) x [r0, r1), or None (nothing
    drawn): the box of what its SELECTED ops draw as the night has turned
    them. Every point an op turns - a POLY's corners, a LINE's ends, a
    DISC's or a PLAN's centre less and plus 16 times its radii - is in
    1/16 pixel from the disc's centre; the box is the least and the most
    of them on each axis, each to its pixel ((v + 8) >> 4), DISC_MARGIN
    more each way across (the edge walk's overshoot) and a row more below.
    R3D's r3_tbox, which keeps every point it turned for the draw, and the
    points and the box themselves from frame to frame while the kind, the
    variant, the mask, the night's angle and the radii are the same. The
    unit circle's box (tpl_circle) is two to three times this for most
    kinds, and on a CGA a byte of it costs ~18 cycles to copy to the card
    and ~6 to erase (docs/plans/REGULUS-PERF-PLAN.md 7.4)."""
    M = tpl_frame(bd, dg)
    sel = BT.TPL_FAST if facet else BT.TPL_FULL
    xs, ys = [], []
    for o in BT.ops(BT.template(BD_KINDS[bd["kind"]], bd.get("variant", 0))):
        op, mask = o[0], o[1]
        if not mask & sel:
            continue
        if op in (BT.TPL_POLY, BT.TPL_LINE):
            for a, c in o[3]:
                sx, sy = tpl_point(M, a, c)
                xs.append(sx)
                ys.append(sy)
        else:
            sx, sy = tpl_point(M, *o[3])
            rx, ry = (o[4] * dg[2] + 32) >> 6, (o[4] * dg[3] + 32) >> 6
            if rx >= 1 and ry >= 1:         # (tpl_sub: under a pixel, not drawn)
                xs += [sx - 16 * rx, sx + 16 * rx]
                ys += [sy - 16 * ry, sy + 16 * ry]
    if not xs:
        return None
    return (dg[0] + ((min(xs) + 8) >> 4) - DISC_MARGIN, dg[1] + ((min(ys) + 8) >> 4),
            dg[0] + ((max(xs) + 8) >> 4) + DISC_MARGIN, dg[1] + ((max(ys) + 8) >> 4) + 1)


def backdrop_box(bd, g, facet=False):
    """The backdrop's dirty box (analytic, see above), or None. A TEMPLATE
    kind's (11.7) is tpl_box's: its op list's own, FULL or FAST (facet)."""
    if bd["kind"] in TPL_KINDS:
        dg = disc_geom(bd, g)
        if dg is None:
            return None
        b = tpl_box(bd, dg, facet)
        return px_box(g, *b) if b else None
    blobs = bd["blobs"][:6] if bd["kind"] == "nebula" else [bd]
    k = 2 if bd["kind"] == "sun" else 1
    b = None
    for d in blobs:
        dg = disc_geom(d, g)
        if dg is None:
            continue
        cxp, cyp, rx, ry = dg
        r = (cxp - k * rx - DISC_MARGIN, cyp - k * ry, cxp + k * rx + DISC_MARGIN, cyp + k * ry)
        b = r if b is None else (min(b[0], r[0]), min(b[1], r[1]), max(b[2], r[2]), max(b[3], r[3]))
    return px_box(g, *b) if b else None


def draw_backdrop(fr, bd, g, lace=False, phased=False, facet=False):
    """lace: INTERLACED (REGULUS-SPEC 11.3.1, the packet's RRSF_ILACE) - every
    disc's polygon spans on EVEN view rows only; a sun's flare whole.
    phased: a planet's RRSB_PHASE is drawn (a packet with RRSF_NAVX).
    facet: the packet's RRSF_FACET - a FACET_KINDS kind with fewer sides."""
    fr.lace = lace
    if bd["kind"] == "planet":
        draw_planet(fr, bd, g, phased)
    elif bd["kind"] in TPL_KINDS:
        draw_template(fr, bd, g, facet)
    else:
        draw = {"sun": draw_sun, "nebula": draw_nebula}[bd["kind"]]
        if facet and bd["kind"] in FACET_KINDS:
            draw(fr, bd, g, True)
        else:
            draw(fr, bd, g)
    fr.lace = False


# =====================================================================
# TEMPLATE kinds (REGULUS-SPEC 11.7): one interpreter over a kind's op list
# (tools/rrbdtpl.py, the bytes R3D reads too). The record is a sun's - blob 0
# places and scales it (R = its tangent, rx / ry the disc's pixels) - and
# RRSB_NIGHTX/Y turns it: the night's angle a (disc_ang, as a planet's) gives
# (s, c) = (sin a, cos a) out of DISC_SINQ[16] (256 = 1; 256 steps a turn),
# and once a frame
#     A = c rx,  B = s rx,  C = -s ry,  D = c ry               (IMUL)
# a template point (a, b) in 1/64 of R is then
#     Sx = (a A + b B + 512) SAR 10,  Sy = (a C + b D + 512) SAR 10
#     x16 = cxp * 16 + Sx,  row = cyp + ((Sy + 8) SAR 4)
# (four IMULs, the sums in 32 bits): b runs along the night, a across it.
# =====================================================================

def tpl_sin(ang):
    """sin of ang/256 of a turn, 256 = 1, from DISC_SINQ[16]'s quarter."""
    t = T.DISC_SINQ[16]
    q, j = (ang >> 6) & 3, ang & 63
    return (t[j], t[64 - j], -t[j], -t[64 - j])[q]


def tpl_frame(bd, dg):
    """-> (A, B, C, D) of the record's night and the disc's radii."""
    nx, ny = bd.get("night", (0, 0))
    a = T.disc_ang(nx, ny)
    s, c = tpl_sin(a), tpl_sin(a + 64)
    rx, ry = dg[2], dg[3]
    return c * rx, s * rx, -s * ry, c * ry


def tpl_point(M, a, b):
    A, B, C, D = M
    return (a * A + b * B + 512) >> 10, (a * C + b * D + 512) >> 10


def tpl_sub(dg, M, ab, r):
    """A DISC or PLAN op's own geometry (cxp, cyp, rx, ry): its centre to the
    pixel, its radii (r rx + 32) >> 6 - or None under a pixel."""
    sx, sy = tpl_point(M, *ab)
    rx, ry = (r * dg[2] + 32) >> 6, (r * dg[3] + 32) >> 6
    if rx < 1 or ry < 1:
        return None
    return dg[0] + ((sx + 8) >> 4), dg[1] + ((sy + 8) >> 4), rx, ry


def draw_template(fr, bd, g, facet=False):
    """A template kind (11.7): its op list in order, later over earlier.
    FAST BACKDROPS (facet, RRSF_FACET) picks the ops masked TPL_FAST and
    gives its discs the facet limits; a PLAN op is a planet's two halves
    (no phase), its own inks; lines and dots whole under the interlace."""
    dg = disc_geom(bd, g)
    if dg is None:
        return
    M = tpl_frame(bd, dg)
    sel = BT.TPL_FAST if facet else BT.TPL_FULL
    for o in BT.ops(BT.template(BD_KINDS[bd["kind"]], bd.get("variant", 0))):
        op, mask = o[0], o[1]
        if not mask & sel:
            continue
        if op == BT.TPL_POLY:
            pts = []
            for a, b in o[3]:
                sx, sy = tpl_point(M, a, b)
                x16 = dg[0] * 16 + sx
                pts.append((x16, x16 << 4, dg[1] + ((sy + 8) >> 4)))
            polygon(fr, pts, o[2])
        elif op == BT.TPL_LINE:
            (a0, b0), (a1, b1) = o[3]
            p0, p1 = tpl_point(M, a0, b0), tpl_point(M, a1, b1)
            lace, fr.lace = fr.lace, False
            line(fr, dg[0] + ((p0[0] + 8) >> 4), dg[1] + ((p0[1] + 8) >> 4),
                 dg[0] + ((p1[0] + 8) >> 4), dg[1] + ((p1[1] + 8) >> 4), o[2])
            fr.lace = lace
        else:
            sg = tpl_sub(dg, M, o[3], o[4])
            if sg is None:
                continue
            if op == BT.TPL_DISC:
                polygon(fr, disc_verts(*sg, facet=facet)[1], o[2])
                continue
            n = T.DISC_N(sg[3])
            ks, dd = planet_turn(n, *bd.get("night", (0, 0)))
            v = planet_verts(sg, n, planet_quarter(sg[2], sg[3], n, dd))
            q = n // 4
            c = (sg[0] * 16, sg[0] * 256, sg[1])
            polygon(fr, [v[(ks - q + j) % n] for j in range(2 * q + 1)] + [c], o[2][0])
            polygon(fr, [v[(ks + q + j) % n] for j in range(2 * q + 1)] + [c], o[2][1])


def lace_box(r):
    """An interlaced box (x0, r0, x1, r1) as the list holds it: its EVEN rows
    - (x0, r0e, x1, r0e + 2n - 1, 1), r0e the first even row, n of them (VID
    copies rows r0e, r0e + 2, ...); None when it holds no even row."""
    r0e = r[1] + (r[1] & 1)
    n = (r[3] - r0e + 1) // 2
    if n <= 0:
        return None
    return (r[0], r0e, r[2], r0e + 2 * n - 1, 1)


# =====================================================================
# Lines (COMBAT-PLAN 4.13): Bresenham, every pixel of the unclipped walk
# tested against the view. err starts at major >> 1. Its box is its two
# ends' (inclusive), clamped: selfcheck proves the walk never leaves it.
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


def line_box(ln, g):
    x0, y0, x1, y1 = ln[:4]
    return px_box(g, min(x0, x1), min(y0, y1), max(x0, x1) + 1, max(y0, y1) + 1)


# A line's dirty region is not its box - a diagonal's box is mostly black, and
# a shot's moves across the view, so last frame's and this frame's union is
# larger still - but its PIECES: the walk of n = max(|dx|, |dy|) steps cut at
# every K-th step, K = max(LINE_PIECE, ceil(n / LINE_MAXPIECE)). Piece j holds
# steps jK .. min(jK + K, n), the boundary point in both, and its box is those
# points' box: the walk is monotone in x and in y, so it is its two ends' box,
# px_box-clamped (None: outside the view; it keeps its place in the list).
# R3D records the boundary points as it walks, so a piece costs no extra walk
# - or, for a line wholly in the view (walked unrolled), reckons them: the
# minor coordinate at step i is the start's plus
# floor((i * dmin + dmaj - 1 - (dmaj >> 1)) / dmaj) (REGULUS-SPEC 11.3).
LINE_PIECE = 16
LINE_MAXPIECE = 8


def line_pieces(ln, g):
    x0, y0, x1, y1 = ln[:4]
    n = max(abs(x1 - x0), abs(y1 - y0))
    k = max(LINE_PIECE, (n + LINE_MAXPIECE - 1) // LINE_MAXPIECE)
    marks = set(range(0, n, k)) | {n}
    pts = [p for i, p in enumerate(line_points(x0, y0, x1, y1)) if i in marks]
    out = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:] or pts):
        out.append(px_box(g, min(ax, bx), min(ay, by), max(ax, bx) + 1, max(ay, by) + 1))
    return out


def line_pieces_reckoned(ln, g):
    """line_pieces for a line wholly in the view, as R3D's r3_lapc reckons
    them (REGULUS-SPEC 11.3): no walk, the minor coordinate at step i the
    start's plus floor((i dmin + dmaj - 1 - e0) / dmaj), e0 = dmaj >> 1,
    carried from boundary to boundary (i = jK) by K dmin = Q dmaj + R and a
    remainder. selfcheck proves it equals line_pieces."""
    x0, y0, x1, y1 = ln[:4]
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx, sy = (1 if x1 >= x0 else -1), (1 if y1 >= y0 else -1)
    ymaj = dy > dx
    dmaj, dmin = (dy, dx) if ymaj else (dx, dy)
    k = max(LINE_PIECE, (dmaj + LINE_MAXPIECE - 1) // LINE_MAXPIECE)
    q, r = divmod(k * dmin, dmaj)
    rem = dmaj - 1 - (dmaj >> 1)
    p, out = (x0, y0), []
    for j in range(-(-dmaj // k)):
        if j == -(-dmaj // k) - 1:
            n = (x1, y1)
        else:
            gain = q
            rem += r
            if rem >= dmaj:
                rem -= dmaj
                gain += 1
            n = (p[0] + sx * gain, p[1] + sy * k) if ymaj else (p[0] + sx * k, p[1] + sy * gain)
        out.append(px_box(g, min(p[0], n[0]), min(p[1], n[1]), max(p[0], n[0]) + 1, max(p[1], n[1]) + 1))
        p = n
    return out


def line_points(x0, y0, x1, y1):
    """line()'s walk, point by point (every step, in the view or not)."""
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x1 >= x0 else -1
    sy = 1 if y1 >= y0 else -1
    x, y = x0, y0
    if dx >= dy:
        err = dx >> 1
        for _ in range(dx + 1):
            yield x, y
            err -= dy
            if err < 0:
                y += sy
                err += dx
            x += sx
    else:
        err = dy >> 1
        for _ in range(dy + 1):
            yield x, y
            err -= dx
            if err < 0:
                x += sx
                err += dy
            y += sy


# =====================================================================
# MARKS (REGULUS-SPEC 11.1, 11.3): a missile or a flare as a few pixels in
# its ink's DOT colour, drawn after the lines, each one a PIECE of its own
# (its pixels' box) after the lines' - so it is erased and listed as a
# line's piece is, on every page. A shape is spans (dy, dx0, dx1) from the
# head (x0, y0): row y0 + dy, pixels [x0 + dx0, x0 + dx1). A missile adds
# one tail dot toward (x1, y1), at head + d, the delta clamped to
# +-MARK_TAIL each way. A flare TWINKLES: a '+' and a single bright dot, by
# ((seq >> 1) + its index) & 1, seq the packet's RRSC_SEQ. (Each span is a
# call of R3D's line span, so the shapes are few spans: a missile three
# calls, a flare three or one - cheaper than the line it replaced.)
# =====================================================================
MARK_TAIL = 2
MARK_SHAPES = {
    "msl": [(0, 0, 2), (1, 0, 2)],                  # yours: a 2x2 block
    "emsl": [(0, -1, 2), (1, 0, 1)],                # the enemy's: a bar, a dot under it
    "fl0": [(-1, 0, 1), (0, -1, 2), (1, 0, 1)],     # a flare: '+'
    "fl1": [(0, 0, 1)],                             # ...and its twinkle: one dot
    "pip": [(-1, -1, 2), (1, -1, 2)],               # the LEAD PIP (13.7): two
}                                                   # bars round its point, no tail
MK_FLARE, MK_ENEMY, MK_PIP = 2, 0x80, 4


def mark_shape(mk, j, seq):
    """-> (spans, tail dots) of mark j: [(row, x0, x1)], [(x, y)]."""
    x0, y0, x1, y1, kind = mk[:5]
    if kind & MK_FLARE:
        sh = MARK_SHAPES["fl%d" % (((seq >> 1) + j) & 1)]
        tail = []
    elif kind & MK_PIP:
        sh, tail = MARK_SHAPES["pip"], []
    else:
        sh = MARK_SHAPES["emsl" if kind & MK_ENEMY else "msl"]
        tdx = max(-MARK_TAIL, min(MARK_TAIL, x1 - x0))
        tdy = max(-MARK_TAIL, min(MARK_TAIL, y1 - y0))
        tail = [(x0 + tdx, y0 + tdy)]
    return [(y0 + dy, x0 + a, x0 + b) for dy, a, b in sh], tail


def mark_box(mk, j, seq, g):
    """A mark's piece: its pixels' box, px_box-clamped (None: off the view)."""
    spans, tail = mark_shape(mk, j, seq)
    xs = [a for _, a, _ in spans] + [x for x, _ in tail]
    xe = [b for _, _, b in spans] + [x + 1 for x, _ in tail]
    ys = [r for r, _, _ in spans] + [y for _, y in tail]
    return px_box(g, min(xs), min(ys), max(xe), max(ys) + 1)


def pip_ink_lit(fr, x0, y0):
    """(13.7) 1bpp: whether the lead pip's bars are lit - the ground's
    inverse at its point (r3_pipink)"""
    if not (0 <= x0 < fr.w and 0 <= y0 < fr.h):
        return True
    return bin(fr.buf[y0 * fr.stride + (x0 >> 3)]).count("1") < 4


def draw_mark(fr, mk, j, seq):
    spans, tail = mark_shape(mk, j, seq)
    ink = mk[5]
    if mk[4] & MK_PIP and fr.fmt == "1bpp":
        # (13.7, 2026-12-16) on 1bpp the pip's bars are the INVERSE of the
        # ground under its point (R3D's r3_pipink): black where the card
        # byte holding (x0, y0) has 4 lit pixels or more, else lit - lit
        # off the view - so it shows over a lit or dithered hull and over
        # black alike
        on = pip_ink_lit(fr, mk[0], mk[1])
        for r, a, b in spans:
            for x in range(a, b):
                fr.pdot(x, r, ink, on)
        return
    for r, a, b in spans:
        for x in range(a, b):
            fr.dot(x, r, ink, record=False)
    for x, y in tail:
        fr.dot(x, y, ink, record=False)


# =====================================================================
# THE DEBRIS FIELD (REGULUS-SPEC 12.10.7; RRSC_FIELD under RRSF_FIELD). The
# producer projects a field ONCE - its centre, its radii in pixels - and the
# renderer makes its pieces from a FIXED TABLE of 32 points, FIELD_PTS - no
# generator and no multiply a piece. A point is (ex, ey): ex = kx | sx << 7
# | shard << 6 | phase << 5 | ember << 4, ey = (16 + ky) | sy << 7 | plate
# << 5; kx and ky (0..15) a bin of a radius in 16 by its centre, inside the
# unit disc ((2k + 1)^2 summed <= 1024). The table is a WRECK, not a disc
# (RR_ABI 18): CLUSTERED - most points inside half the radius, denser
# toward the centre, two outliers at 0.7..0.9 (t 7, 23) - with PLATES at
# FIELD_PLATES_AT (any run of 16 holds three, any run of 6 at least one),
# EMBER dots at FIELD_EMBERS_AT near the centre, and the rest alternating
# dots and shards (made once by a seeded golden-angle spiral, radius r =
# 0.06 + 0.5 u^1.6; FIELD_PTS is the result, not the generator). A field's
# SEED picks the run and its mirror: points st, st + 1, ... (st = (seed & 7)
# * 2, at most FIELD_MAXN of them, so the run ends inside the table), seed
# bit 15 flipping x, bit 8 y. THE FIELD TURNS WITH THE VIEW (RR_ABI 20): the
# record's ROLL (0..255 a turn: where the world's up is on the view, FLT's
# ang256(-WY.x, WY.y)) turns the pattern round its centre, so R3D holds the
# table as POLAR points, FIELD_POLAR = (flags, r, a) - r 0..127 the unit
# disc, a 0..255 the angle from the view's right toward its UP - made from
# FIELD_PTS (u = +-(2kx + 1) 4 right, v = -+(2ky + 1) 4 up). A point: a' = a
# mirrored (x: 128 - a; y: -a), b = (a' + roll) & 255, rrx = (r rx) >> 7,
# rry = (r ry) >> 7, X = (rrx COS[b]) >> 7, Y = (rry COS[b - 64]) >> 7 (COS =
# FIELD_COS, 127 cos, shifts floored) and x = cx + X, y = cy - Y. R3D makes
# rrx, rry when the radii or the run change and X, Y when the roll or the
# mirror change too (two MULs a point each, never a frame with none moved);
# a point off the view draws nothing (its point still taken). The pieces'
# own shapes do not turn (a plate and a shard are rows of a card byte).
# What a point draws:
#   - a DOT: FIELD_DOTW (2) pixels from it in ink0 - an EMBER dot in the
#     record's hot ink instead while that is not FIELD_HOT_NONE - cut at its
#     byte's end;
#   - a SHARD: FIELD_TUMBLE[((tick >> 2) + 2 phase) & 3] = 3, 2, 1, 2 pixels
#     in ink1, cut at its byte's end (it turns every fourth tick);
#   - a PLATE: a chunk of hull, FIELD_PLR rows of the shape
#     field_plates()[((tick >> 3) + 2 phase) & 3] (it tumbles every eighth
#     tick), its top row in ink1 and the rest in ink0 (a lit edge over the
#     body), PLACED in the point's card byte - its left pixel (x & -ppb) +
#     min(x & pm, ppb - its width) - so a row is one byte; rows past the
#     view's bottom are not drawn.
# Each row of a piece is ONE BYTE of the dust's kind (`dots`): erased, listed
# and kept by page by the dust's code, R3D's records after the dust's, at most
# DK_MAX a frame between them - a POINT is taken only while at least
# FIELD_PLR records are left, so no piece is cut by the records; the pieces
# are drawn LAST, so a ship or a planet never hides debris in front.
# =====================================================================
FIELD_MAX = 2          # rrabi RRSC_MAXFIELD
FIELD_MAXN = 16        # rrabi RRSFD_MAXN
DK_MAX = 40            # rrabi RRD_MAXDUST // 2: the byte records of a frame
FIELD_TUMBLE = [3, 2, 1, 2]
FIELD_DOTW = 2
FIELD_HOT_NONE = 0xFF  # rrabi RRSFD_COLD: no embers
FIELD_PTS = [(0x04, 0x31), (0xC0, 0x90), (0xB2, 0x12), (0x62, 0x10), (0x81, 0x94), (0x80, 0x30),
             (0x22, 0x10), (0xE1, 0x9E), (0x83, 0x11), (0x11, 0x10), (0xA0, 0xB0), (0xE1, 0x11),
             (0x06, 0x13), (0x40, 0x94), (0xA0, 0x10), (0x61, 0x10), (0x00, 0xB4), (0xC1, 0x10),
             (0x32, 0x13), (0x63, 0x96), (0x86, 0x90), (0x03, 0x33), (0x20, 0x91), (0xED, 0x91),
             (0x01, 0x13), (0x12, 0x93), (0xA4, 0xB0), (0x63, 0x16), (0x02, 0x91), (0xC7, 0x92),
             (0x20, 0x13), (0x61, 0x91)]       # the bins; R3D's are FIELD_POLAR
FIELD_PLATES_AT = (0, 5, 10, 16, 21, 26)
FIELD_EMBERS_AT = (2, 9, 18, 25)
FIELD_NOROLL = 0       # a record without its roll (the view upright)


def _field_polar():
    """FIELD_PTS as R3D's polar table (= rr3d.asm r3_fpts, the selfcheck
    reads it): (flags, r, a) - flags plate 80h | shard 40h | phase 20h |
    ember 10h, r = min(127, round(|(u, v)|)), a = round(atan2(v, u) 128 /
    pi) & 255 for u = +-(2kx + 1) 4 (right), v = -+(2ky + 1) 4 (up)."""
    out = []
    for ex, ey in FIELD_PTS:
        u = (2 * (ex & 15) + 1) * 4 * (-1 if ex & 0x80 else 1)
        v = -(2 * (ey & 15) + 1) * 4 * (-1 if ey & 0x80 else 1)
        r = min(127, int(math.floor(math.hypot(u, v) + 0.5)))
        a = int(math.floor(math.atan2(v, u) * 128 / math.pi + 0.5)) & 255
        out.append(((0x80 if ey & 0x20 else 0) | (ex & 0x70), r, a))
    return out


FIELD_POLAR = _field_polar()
FIELD_COS = [int(math.floor(127 * math.cos(2 * math.pi * k / 256) + 0.5)) for k in range(256)]


def field_xy(fd, j):
    """Point j of a field's run -> (flags, x, y) on the view (12.10.7)."""
    cx, cy, rx, ry, seed = fd[:5]
    roll = fd[10] if len(fd) > 10 else FIELD_NOROLL
    fl, r, a = FIELD_POLAR[(seed & 7) * 2 + j]
    if seed & 0x8000:
        a = 128 - a
    if seed & 0x100:
        a = -a
    b = (a + roll) & 255
    X = (((r * rx) >> 7) * FIELD_COS[b]) >> 7
    Y = (((r * ry) >> 7) * FIELD_COS[(b - 64) & 255]) >> 7
    return fl, cx + X, cy - Y
# the plates' four tumble shapes (X drawn), by the card: the LO set (CGA, the
# planar card: 320 pixels across) 2 rows, the HI set (the Hercules' smaller
# pixels) 3 - every shape of a set the same rows (a row is a record: the
# rows are the plate's price); = rr3d.asm R3_FPLR and r3_fplm
FIELD_PLATE_LO = [["XXXX", "XXX."],
                  ["XXX.", ".XXX"],
                  [".XX.", "XXXX"],
                  ["XX..", ".XXX"]]
FIELD_PLATE_HI = [["XXXXXX", ".XXXXX", "..XX.."],
                  ["XXXX..", "XXXXXX", "...XX."],
                  ["..XX..", "XXXXXX", "XXXX.."],
                  ["XXX...", ".XXXX.", "...XXX"]]


def field_plates(fmt):
    """The plate shapes for a card format: [shape][row] = the row's pixels
    as a string (X drawn), every shape the same rows."""
    return FIELD_PLATE_HI if fmt == "1bpp" else FIELD_PLATE_LO


def field_plate_row(row, x, ppb):
    """A plate row's pixels, the plate PLACED in x's card byte: its left
    pixel (x & -ppb) + min(x & pm, ppb - the shape's width)."""
    w = max(i + 1 for i, ch in enumerate(row) if ch == "X")
    x0 = (x & -ppb) + min(x & (ppb - 1), ppb - w)
    return [x0 + i for i, ch in enumerate(row) if ch == "X"]


def field_plate_masks(fmt):
    """R3D's table of a plate's rows as card-byte masks: [shape][row][x & pm]
    (the 2bpp card two bits a pixel, bit 7 leftmost)."""
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[fmt]
    bpp = 8 // ppb
    out = []
    for s in field_plates(fmt):
        w = max(max(i + 1 for i, ch in enumerate(r) if ch == "X") for r in s)
        rows = []
        for r in s:
            ms = []
            for p in range(ppb):
                m = 0
                for x in field_plate_row(r, p, ppb):
                    m |= ((1 << bpp) - 1) << (8 - bpp * (x + 1))
                ms.append(m)
            rows.append(ms)
        out.append(rows)
    return out


def field_scale(r):
    """A radius's 16 offsets: ((2k + 1) r) >> 5 - R3D's sums, r 8.8 from r * 8 by r * 16."""
    return [((2 * k + 1) * (r & 255)) >> 5 for k in range(16)]


def field_pieces(fd, g, cap=DK_MAX):
    """A field record [cx, cy, rx, ry, seed, n, tick, ink0, ink1, hot, roll] ->
    its pieces on the view, in order, one per card byte: [(pixels, y, ink)]
    - the pixels of row y inside one card byte - in at most cap records (a
    point is taken only while FIELD_PLR records are left)."""
    cx, cy, rx, ry, seed, n, tick, i0, i1 = fd[:9]
    hot = fd[9] if len(fd) > 9 else FIELD_HOT_NONE
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    shp = field_plates(g["fmt"])
    plr = len(shp[0])
    t4, t8 = tick >> 2, tick >> 3
    out = []
    for j in range(min(n, FIELD_MAXN)):
        if cap - len(out) < plr:
            break
        fl, x, y = field_xy(fd, j)
        if not (0 <= x < g["w"] and 0 <= y < g["h"]):
            continue
        end = (x // ppb + 1) * ppb
        if fl & 0x80:
            s = shp[(t8 + ((fl >> 4) & 2)) & 3]
            for r, row in enumerate(s):
                if y + r >= g["h"]:
                    break
                out.append((field_plate_row(row, x, ppb), y + r, i1 if r == 0 else i0))
        elif fl & 0x40:
            n_ = FIELD_TUMBLE[(t4 + ((fl >> 4) & 2)) & 3]
            out.append((list(range(x, min(x + n_, end))), y, i1))
        else:
            ink_ = hot if fl & 0x10 and hot != FIELD_HOT_NONE else i0
            out.append((list(range(x, min(x + FIELD_DOTW, end))), y, ink_))
    return out


def draw_fields(fr, fields, g):
    """The fields' pieces after everything else, each pixel in its ink's DOT
    colour, each card byte one entry of `dots` - a field taking at most as
    many records as the frame's (the dust's first) leave under DK_MAX."""
    for fd in fields[:FIELD_MAX]:
        cap = DK_MAX - len(fr.dots)
        if cap <= 0:
            return
        for px, y, ink_ in field_pieces(fd, g, cap):
            for x in px:
                fr.dot(x, y, ink_, record=False)
            fr.dots.append((y, px[0] // fr.ppb))


# =====================================================================
# THE NAV EXTENSION (REGULUS-SPEC 17.9: a packet with RRSF_NAVX, the scene
# dict's "navx"): MARKERS round points of interest, the dust as STREAKS, a
# SUB-WINDOW; and two fields it unlocks - a planet's PHASE (draw_planet) and
# a LARGE object (mesh_transform's "big"). Without "navx" none of it is read.
#   "navx": {"markers": [[x, y, half, style, ink, tag], ...],   # at most 8
#            "streak": bool,                 # RRSNXF_STREAK
#            "sub": [xb, y, wb, h] or None}  # view bytes and rows; None/w 0:
#                                            # the whole view
# =====================================================================

NAVX_MAXMARK = 8       # rrabi RRSNX_MAXMARK
NM_GLARE, NM_SQUARE, NM_SELECT, NM_EDGE = 0, 1, 2, 3     # rrabi RRNM_*
STREAK_MAX = 12        # streaks at most (the first 12 particles: a jump's 12)
STREAK_LMAX = 64       # pixels: a longer step is no streak
# A marker's PIECES (17.9): a SMALL one (half under MARK_EDGE_HALF, and every
# GLARE) is one piece, its box - four pieces' fixed costs are dearer than its
# few bytes; a LARGE one is its EDGES, never its box (but on the planar card,
# where the box is cheaper: measured, 17.9.2) - so a square round a
# disc costs the disc nothing (the disc is erased, drawn and copied in its
# own slot, and the edges' pieces outside it are rows and 1-pixel columns).
MARK_EDGE_HALF = 24    # rr3dnav R3_MKEH
# CORNER TICKS (a build's choice, rr3dnav R3_MKTICK): a LARGE square drawn as
# its four corners, each an L of MARK_TICK_ARM(half) rows and its width in
# pixels; 0 is the full square (the default: measured, 17.9.1).
MARK_TICK = 0
MARK_PIECES = 5        # a marker's pieces at most (an EDGE's: four and its centre)
MARK_SLOTS = (NAVX_MAXMARK * MARK_PIECES + 7) // 8      # line slots the markers take
STREAK_SLOTS = (STREAK_MAX + 7) // 8                     # ...and the streaks (a piece each)


def mark_hwq(g):
    """A marker's half-width per row of half-height, 8.8: (fx16 << 8) // fy16
    (DIV, at the geometry) - square on the glass."""
    return (g["fx16"] << 8) // g["fy16"]


def mark_tick_arm(half):
    """CORNER TICKS: an arm's rows (its width is (arm * mark_hwq) >> 8)."""
    return (half >> 2) + 1


def _mark_geom(mk, g):
    x, y, half, style = mk[0], mk[1], mk[2], mk[3]
    q = mark_hwq(g)
    hw = (half * q) >> 8
    sel = style == NM_SELECT and half >= 4
    return x, y, half, style, q, hw, sel, ((2 * q) >> 8) if sel else 0


def marker_lines(mk, g, tick=None):
    """A MARKER (REGULUS-SPEC 17.9) as lines in its ink's DOT colour, each
    horizontal or vertical (R3D's line takes them by its row and column
    paths), and its box: -> ([(x0, y0, x1, y1)], (x0, r0, x1, r1) view
    pixels, exclusive ends). hw = (half * mark_hwq) >> 8 (MUL).
        GLARE   a 5-pixel plus: (x-1..x+1, y), (x, y-1..y+1)
        SQUARE  the outline of [x - hw, x + hw] x [y - half, y + half]: its
                top and bottom rows, and (half >= 2) its sides between them
        SELECT  SQUARE, and inside it (half >= 4) the square of hw - d,
                half - 2, d = (2 * mark_hwq) >> 8: doubled
        EDGE    SQUARE and its centre pixel (the selection, its centre pinned
                inside the view's border by NAV)
    With CORNER TICKS (tick, else MARK_TICK) a LARGE square (half >=
    MARK_EDGE_HALF) is its four corners instead: at each, the row from the
    corner aw pixels in and the column from the corner's next row a - 1 rows
    in, a = mark_tick_arm(half), aw = (a * mark_hwq) >> 8; SELECT's inner
    square likewise, with the same arms."""
    x, y, half, style, q, hw, sel, d = _mark_geom(mk, g)
    if style == NM_GLARE:
        return [(x - 1, y, x + 1, y), (x, y - 1, x, y + 1)], (x - 1, y - 1, x + 2, y + 2)
    tick = MARK_TICK if tick is None else tick
    ticks = tick and half >= MARK_EDGE_HALF
    a = mark_tick_arm(half)
    aw = (a * q) >> 8

    def sq(hw, h):
        if ticks:
            out = []
            for sy in (-1, 1):
                for sx in (-1, 1):
                    cx_, cy_ = x + sx * hw, y + sy * h
                    out.append((min(cx_, cx_ - sx * aw), cy_, max(cx_, cx_ - sx * aw), cy_))
                    out.append((cx_, min(cy_ - sy, cy_ - sy * (a - 1)), cx_, max(cy_ - sy, cy_ - sy * (a - 1))))
            return out
        out = [(x - hw, y - h, x + hw, y - h), (x - hw, y + h, x + hw, y + h)]
        if h >= 2:
            out += [(x - hw, y - h + 1, x - hw, y + h - 1), (x + hw, y - h + 1, x + hw, y + h - 1)]
        return out
    ln = sq(hw, half)
    if sel:
        ln += sq(hw - d, half - 2)
    elif style == NM_EDGE:
        ln.append((x, y, x, y))
    return ln, (x - hw, y - half, x + hw + 1, y + half + 1)


def draw_marker(fr, mk, g, tick=None):
    for x0, y0, x1, y1 in marker_lines(mk, g, tick)[0]:
        line(fr, x0, y0, x1, y1, mk[4])


def marker_box(mk, g):
    """A marker's box, px_box-clamped (None: off the view)."""
    return px_box(g, *marker_lines(mk, g)[1])


def marker_pieces(mk, g, tick=None):
    """A marker's PIECES, view pixels exclusive, each px_box-clamped (None:
    off the view, its place kept). A GLARE, a marker of half under
    MARK_EDGE_HALF, and every marker on the PLANAR card (a page erased a
    byte for eight pixels and nothing copied: four pieces cost more than the
    box - measured, 17.9.2): its box, one piece. Else its EDGES - t = 3 rows and
    e = d + 1 columns for SELECT's doubled square, else 1 and 1:
        top     (x - hw, y - half, x + hw + 1, y - half + t)
        bottom  (x - hw, y + half + 1 - t, x + hw + 1, y + half + 1)
        left    (x - hw, y - half + t, x - hw + e, y + half + 1 - t)
        right   (x + hw + 1 - e, y - half + t, x + hw + 1, y + half + 1 - t)
    and EDGE's centre (x, y, x + 1, y + 1). With CORNER TICKS the four are
    the corners' boxes instead - top-left (x - hw, y - half, x - hw + d + aw
    + 1, y - half + f + a + 1), f = 2 for SELECT else 0, the others its
    mirrors - and EDGE's centre."""
    x, y, half, style, q, hw, sel, d = _mark_geom(mk, g)
    if style == NM_GLARE or half < MARK_EDGE_HALF or g["fmt"] == "planar16":
        return [marker_box(mk, g)]
    tick = MARK_TICK if tick is None else tick
    if tick:
        a = mark_tick_arm(half)
        aw = (a * q) >> 8
        ex, ey = d + aw + 1, (2 if sel else 0) + a + 1
        out = [(x - hw, y - half, x - hw + ex, y - half + ey), (x + hw + 1 - ex, y - half, x + hw + 1, y - half + ey),
               (x - hw, y + half + 1 - ey, x - hw + ex, y + half + 1), (x + hw + 1 - ex, y + half + 1 - ey, x + hw + 1, y + half + 1)]
    else:
        t, e = (3, d + 1) if sel else (1, 1)
        out = [(x - hw, y - half, x + hw + 1, y - half + t), (x - hw, y + half + 1 - t, x + hw + 1, y + half + 1),
               (x - hw, y - half + t, x - hw + e, y + half + 1 - t), (x + hw + 1 - e, y - half + t, x + hw + 1, y + half + 1 - t)]
    if style == NM_EDGE:
        out.append((x, y, x + 1, y + 1))
    return [px_box(g, *b) for b in out]


def streak_lines(old, new, g):
    """The dust as STREAKS (RRSNXF_STREAK): particle j (the first STREAK_MAX)
    is a line in its layer's dust DOT colour from where it was (old, before
    advance) to where it is - when its layer is unchanged (a respawn draws a
    new one: 7 in 8 are told so), it moved OUTWARD on both axes (x0 >= 0 ? x1
    >= x0 : x1 <= x0, y likewise, 1/64 px: a respawn rarely does), both its
    ends in the view (the dust is, after every step: but past a change of
    the sub-window) and no farther than STREAK_LMAX pixels either way.
    Pixels as dust_pixel. ->
    [(x0, y0, x1, y1, layer)], the streaks drawn, in particle order - each
    drawn by line() from its LEFT end (x0 <= x1: the walk R3D's streak
    takes, rightward always). A streak's PIECE is ONE, its box (line_box): a streak is short (a jump's
    are 3 to 24 pixels on average) and a piece's fixed costs, not its bytes,
    were what a streak cost."""
    out = []
    for (X0, Y0, L0), (X1, Y1, L1) in zip(old[:STREAK_MAX], new[:STREAK_MAX]):
        if L0 != L1:
            continue
        if not (X1 >= X0 if X0 >= 0 else X1 <= X0) or not (Y1 >= Y0 if Y0 >= 0 else Y1 <= Y0):
            continue
        a, b = dust_pixel((X0, Y0), g), dust_pixel((X1, Y1), g)
        if not all(0 <= p_[0] < g["w"] and 0 <= p_[1] < g["h"] for p_ in (a, b)):
            continue        # (always in the view - but past a change of the sub-window)
        if abs(b[0] - a[0]) > STREAK_LMAX or abs(b[1] - a[1]) > STREAK_LMAX:
            continue
        out.append((a[0], a[1], b[0], b[1], L1))
    return out


def _slots(pieces):
    """Pieces flowed into line slots of LINE_MAXPIECE each (R3D packs them)."""
    return [pieces[i:i + LINE_MAXPIECE] for i in range(0, len(pieces), LINE_MAXPIECE)]


def sub_geom(g, sub):
    """The SUB-WINDOW's geometry (RRSNX_SUB*: x, w in view bytes, y, h in
    rows; REGULUS-SPEC 17.9): the same focal lengths, its own centre - R3D
    draws a packet there as in a view of that size whose row 0 is the view's
    row y and byte 0 its byte x. None: the whole view (w 0, or a window that
    does not fit: x + w past the view's bytes, y + h past its rows, y not a
    multiple of 4 - the Hercules banks', and the interlace's, parity)."""
    if not sub or not sub[2] or not sub[3]:
        return None
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    xb, y, wb, h = sub
    if xb + wb > g["w"] // ppb or y + h > g["h"] or y & 3:
        return None
    return dict(g, w=wb * ppb, h=h)


# =====================================================================
# Dust (COMBAT-PLAN 4.12): the classic screen-space star dust. Its state is
# in the packet - (x, y) in 1/64 view pixel from the view's centre and a
# layer 0..7 a particle - and R3D ADVANCES it, every packet it draws, by the
# motion the producer reports since its last packet:
#   move    half-metres flown forward (negative: backward): a layer-L particle
#           is pushed out (in) by about x * |move| * LAYK[L] / 65536, as
#           shifts (dust_shift)
#   yaw     1/65536 turn, nose to the right        (stars slide left)
#   pitch   1/65536 turn, nose up                  (stars slide down)
#   roll    1/65536 turn, right wing down          (stars turn anticlockwise)
# and a 16-bit cosmetic generator, seed 0 = scatter the field afresh. The
# whole step is advance(scene): integer rules, R3D's exactly.
# =====================================================================

DUST_LAYK, DUST_TURN_MAX = T.DUST_LAYK, T.DUST_TURN_MAX     # rrtables: R3D's too
DUST_CEN, DUST_SEED0 = T.DUST_CEN, T.DUST_SEED0


def dust_rng(s):
    """xorshift16 (7, 9, 8). Never 0 from a non-zero seed."""
    s ^= (s << 7) & 0xFFFF
    s ^= s >> 9
    s ^= (s << 8) & 0xFFFF
    return s


def dust_consts(g):
    """Per view: the turn gains KX = pi/2 * fx16, rounded - MUL by 25736
    (pi/2 * 16384), + 8192, >> 14 - and KY likewise (a turn's shift is then
    (angle * K) >> 12 in 1/64 px), the view's half-extents in 1/64 px
    (W32 = w * 32, H32 = h * 32)."""
    return dict(KX=(g["fx16"] * 25736 + 8192) >> 14, KY=(g["fy16"] * 25736 + 8192) >> 14,
                W32=g["w"] * 32, H32=g["h"] * 32)


def _clampa(a):
    return max(-DUST_TURN_MAX, min(DUST_TURN_MAX, a))


def dust_shift(move, layk):
    """The forward push of a layer, as SHIFTS (no multiply a particle): F =
    min(|move|, 255) * layk, its top three bits m = F >> (n - 3) (n its bit
    length) rounded to 1, 1.5 or 2 of 2^(n-17): the push is x >> a, plus
    x >> a >> 1 when b. -> (a, b), or None at rest. Within 20% of
    x * F / 65536."""
    F = min(abs(move), 255) * layk
    if F == 0:
        return None
    n = F.bit_length()
    m = F >> (n - 3) if n >= 3 else F << (3 - n)
    a = 17 - n
    if m == 4:
        return a, 0
    if m < 7:
        return a, 1
    return a - 1, 0


def dust_retire(sh):
    """Flying BACKWARD, a layer's retire threshold of 65536 a packet: twice
    its pull x >> a (+ x >> a >> 1 when b), 2^(17 - a) (x 1.5 when b),
    saturated at 0FFFFh - so the field stays as even as forward flight keeps
    it (a particle born uniformly and pushed out at rate k leaves an even
    field; pulled in at k, it must die at 2k for the same)."""
    a, b = sh
    if a <= 1:
        return 0xFFFF
    t = 0x8000 >> (a - 2)
    if b:
        t += t >> 1
    return min(t, 0xFFFF)


def advance(scene, adapter):
    """The packet R3D draws, after its dust step (a new dict; scene is not
    changed). No dust (or none asked for): the scene as it is."""
    g = T.ADAPTERS[adapter] if isinstance(adapter, str) else adapter
    dust = scene.get("dust") or []
    if not dust:
        return scene
    nx = scene.get("navx")
    if nx:                                  # the NAV extension (17.9): the dust
        g = sub_geom(g, nx.get("sub")) or g  # of a sub-window is its; STREAKS
        if nx.get("streak"):                # step the first STREAK_MAX alone
            k = min(len(dust), STREAK_MAX)  # and keep where they were
            a = advance(dict(scene, dust=dust[:k], navx=None), g)
            return dict(scene, dust=[list(p) for p in a["dust"]] + [list(p) for p in dust[k:]],
                        dseed=a["dseed"], dust_old=None if scene.get("dseed", 0) == 0
                        else [list(p) for p in dust[:k]])
    c = dust_consts(g)
    W32, H32 = c["W32"], c["H32"]
    w, h = g["w"], g["h"]
    mo = scene.get("motion") or {}
    move = mo.get("move", 0)
    sx = (_clampa(mo.get("yaw", 0)) * c["KX"]) >> 12        # IMUL, 32-bit SAR 12
    sy = (_clampa(mo.get("pitch", 0)) * c["KY"]) >> 12
    th = (_clampa(mo.get("roll", 0)) * 25736) >> 13         # pi * 8192: theta * 32768
    SH = [dust_shift(move, k) for k in DUST_LAYK]
    seed = scene.get("dseed", 0)
    out = []

    def spawn():
        nonlocal seed
        r1 = seed = dust_rng(seed)
        r2 = seed = dust_rng(seed)
        return r1, r2, ((r1 * (W32 * 2)) >> 16) - W32, ((r2 * (H32 * 2)) >> 16) - H32, (r1 ^ r2) & 7

    if seed == 0:
        seed = DUST_SEED0
        for _ in dust:
            _, _, x, y, L = spawn()
            out.append([x, y, L])
        return dict(scene, dust=out, dseed=seed)
    for x, y, L in dust:
        if SH[L]:
            a, b = SH[L]
            px_, py_ = x >> a, y >> a                      # SAR, floor
            if b:
                px_, py_ = px_ + (px_ >> 1), py_ + (py_ >> 1)
            if move > 0:
                x, y = x + px_, y + py_
            else:
                x, y = x - px_, y - py_
        if th:
            x, y = x + ((y * th + 16384) >> 15), y - ((x * th + 16384) >> 15)
        x -= sx
        y += sy
        px, py = (x >> 6) + w // 2, (y >> 6) + h // 2
        if move < 0 and 0 <= px < w and 0 <= py < h:
            # BACKWARD (REGULUS-SPEC 11.5.1): forward's mirror - a particle is
            # RETIRED at a rate of twice its layer's pull, 2^(17-a)(1 + b/2)
            # of 65536 a packet (the generator stepped for every one), or in
            # the centre's box, and comes back at one of the view's EDGES
            seed = dust_rng(seed)
            if seed < dust_retire(SH[L]) or \
                    (-DUST_CEN < x < DUST_CEN and -DUST_CEN < y < DUST_CEN):
                r1, r2, x, y, L = spawn()
                if r2 & 0x80:               # top or bottom: y in from the edge
                    y = H32 - 1 - (r1 & 63) if r2 & 0x40 else -H32 + (r1 & 63)
                else:                       # left or right: x
                    x = W32 - 1 - (r2 & 63) if r2 & 0x40 else -W32 + (r2 & 63)
            out.append([x, y, L])
            continue
        if px < 0 or px >= w or py < 0 or py >= h:
            r1, r2, nx, ny, L = spawn()
            # a TURN brought it out: it comes back on the side the turn is
            # bringing new sky from; anything else respawns anywhere
            if px < 0 and sx > 0:
                nx = W32 - 1 - (r2 & 63)
            elif px >= w and sx < 0:
                nx = -W32 + (r2 & 63)
            elif py < 0 and sy < 0:
                ny = H32 - 1 - (r1 & 63)
            elif py >= h and sy > 0:
                ny = -H32 + (r1 & 63)
            x, y = nx, ny
        out.append([x, y, L])
    return dict(scene, dust=out, dseed=seed)


def dust_pixel(p, g):
    return (p[0] >> 6) + g["w"] // 2, (p[1] >> 6) + g["h"] // 2


# =====================================================================
# The frame
# =====================================================================

NSLOT = 3              # the backdrop, objects 0 and 1 (packet order)


def _touch(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _inside(p, r):
    """Box p lies inside box r (a piece VID would copy twice)."""
    return r[0] <= p[0] and p[2] <= r[2] and r[1] <= p[1] and p[3] <= r[3]


def _pair(a, b, la=False, lb=False):
    """This frame's box and last frame's: their union when both exist and
    touch, else this frame's then last frame's. la, lb: each was drawn
    INTERLACED (the backdrop's slot alone); a union is interlaced only when
    both were, and an interlaced box is listed by lace_box."""
    if a and b and _touch(a, b):
        u = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
        return [r for r in [lace_box(u) if la and lb else u] if r]
    out = []
    for r, lc in ((a, la), (b, lb)):
        if r:
            r = lace_box(r) if lc else r
            if r:
                out.append(r)
    return out


def dirty_list(cur, prev, lace=False, place=False):
    """Slot by slot (backdrop, object 0, object 1): _pair of this frame's box
    and last frame's. At most 6 rectangles (rrabi RRD_RECT). lace / place:
    this frame's / last frame's backdrop box was interlaced (a 5-tuple),
    listed after every other rectangle."""
    out = []
    for s in range(3):
        out += _pair(cur[s], prev[s] if prev else None, lace and s == 0, place and s == 0)
    # the interlaced ones LAST (R3D keeps them aside: a line's piece is
    # tested against the others alone)
    return [r for r in out if len(r) == 4] + [r for r in out if len(r) == 5]


def line_dirty(cur, prev):
    """Line by line (0..7): this frame's pieces (line_pieces), then last
    frame's but one equal to this frame's piece at its place (a line that
    stands still is listed once). At most 2 * 8 * 8 = 128 rectangles (rrabi
    RRD_LRECT). render() drops a piece inside one of the slots' rectangles
    (dirty_list): it is copied with that rectangle."""
    out = []
    prev = prev or []
    for k in range(max(len(cur), len(prev))):
        a = cur[k] if k < len(cur) else []
        b = prev[k] if k < len(prev) else []
        out += [p for p in a if p]
        out += [p for j, p in enumerate(b) if p and not (j < len(a) and a[j] == p)]
    return out


# =====================================================================
# THE KEEP RULE and the dust's EXCLUSION box (REGULUS-SPEC 11.3.5, RR_ABI 42).
# A packet with RRSF_BDKEEP asks that a backdrop that has not changed is not
# erased, re-rastered or listed again: its page still holds it. It is KEPT
# when all of these hold, else drawn as ever:
#   - it is a SUN or a PLANET (one disc), not interlaced, in a packet with
#     no NAV extension and no debris fields;
#   - its record (kind, night, phase and its one blob: KEEP_REC bytes) is the
#     one this PAGE's last frame drew or kept with the flag (Frame.bdrec);
#   - its box is that frame's slot-0 box, byte for byte;
#   - neither frame has a line or a mark (their pieces may cross it), and no
#     object's box of either frame touches it.
# A frame without the flag leaves nothing to keep (bdrec None).
# RRSF_DUSTX: the dust keeps out of RRSC_DUSTX's box (view pixels) as out of
# a live box: art a producer put inside the view (the title's plate).
# =====================================================================
KEEP_REC = 18          # RRSB_BLOB + one RRSD_SIZE blob: what draws a sun or planet


def keep_rec(scene):
    """The bytes of the packet's backdrop a KEPT backdrop must match."""
    K = abi_equs()
    b = pack_scene({"backdrop": scene["backdrop"]})
    return bytes(b[K["RRSC_BD"]:K["RRSC_BD"] + KEEP_REC])


def keep_rule(scene, slots, lines, marks, lace, prev):
    """-> (keep, rec): rec the record a later frame may keep (None: none)."""
    bd = scene.get("backdrop")
    if not (scene.get("bdkeep") and bd and bd["kind"] in ("sun", "planet") and not lace
            and scene.get("navx") is None and not scene.get("fields")):
        return False, None
    rec = keep_rec(scene)
    if prev is None or prev.bdrec != rec or slots[0] is None or prev.slots[0] != slots[0]:
        return False, rec
    if lines or marks or prev.lpieces:
        return False, rec
    if any(b and _touch(slots[0], b) for b in list(slots[1:]) + list(prev.slots[1:])):
        return False, rec
    return True, rec


def kept_copy(fr, prev, box):
    """A kept backdrop's pixels: its page's, as `prev` left them in its box."""
    k = 4 if fr.fmt == "planar16" else 1           # buf bytes a card byte
    for r in range(box[1], box[3]):
        a, z = r * fr.stride + box[0] * k, r * fr.stride + box[2] * k
        fr.buf[a:z] = prev.buf[a:z]


def render(scene, adapter, prev=None, state=None):
    """Scene -> Frame, the scene AS GIVEN (R3D draws advance(scene)). `prev`:
    the previous Frame on the same page, whose boxes and dust R3D erased
    (they join the dirty list) - so COMPOSE starts black.
    A SUB-WINDOW (the scene's navx "sub", sub_geom): the scene is drawn as in
    a view of the window's size, and that frame put at the window's place in
    a black view, every rectangle of its lists moved there. R3D FORGETS its
    histories when the window changes (to one, from one, or another one) and
    clears COMPOSE black - on a page, the window's rectangle on both pages:
    the rest of the view is the panel's - so `prev` counts only when it was
    drawn in the same window.
    `state`: a dict the caller keeps from one frame to the NEXT DRAWN (not
    the page's last: `prev` is that) - what R3D itself remembers between
    frames, the kept ships (ship_keep). None: nothing is remembered, and
    every mesh is drawn in full."""
    g = T.ADAPTERS[adapter] if isinstance(adapter, str) else adapter
    nx = scene.get("navx")
    sg = sub_geom(g, nx.get("sub")) if nx is not None else None
    key = tuple(nx["sub"]) if sg else None
    if prev is not None and getattr(prev, "subkey", None) != key:
        prev = None                         # (the window changed: no history)
    if state is not None and state.get("subkey", key) != key:
        state.clear()                       # (...and no kept ship: r3_setgeom)
    if state is not None:
        state["subkey"] = key
    if sg is None:
        fr = _render(scene, g, prev, state)
        fr.subkey = None
        return fr
    inner = _render(scene, sg, prev.inner if prev is not None else None, state)
    fr = Frame(g)
    xb, y0 = nx["sub"][0], nx["sub"][1]
    if g["fmt"] == "planar16":
        xo, n = xb * 4, sg["w"] // 2
    else:
        xo, n = xb, nx["sub"][2]
    for r in range(sg["h"]):
        fr.buf[(y0 + r) * fr.stride + xo:(y0 + r) * fr.stride + xo + n] = \
            inner.buf[r * inner.stride:r * inner.stride + n]
    mv = lambda r: (r[0] + xb, r[1] + y0, r[2] + xb, r[3] + y0) + tuple(r[4:])   # noqa: E731
    fr.dirty = [mv(r) for r in inner.dirty]
    fr.ldirty = [mv(r) for r in inner.ldirty]
    fr.dots = [(r + y0, x + xb) for r, x in inner.dots]
    fr.dustdots = [(r + y0, x + xb) for r, x in inner.dustdots]
    fr.spans = [(r + y0, a + xb * fr.ppb, b + xb * fr.ppb, c) for r, a, b, c in inner.spans]
    fr.slots, fr.lpieces, fr.bdlace = inner.slots, inner.lpieces, inner.bdlace
    fr.inner, fr.subkey = inner, key
    return fr


def _render(scene, g, prev, state=None):
    fr = Frame(g)
    ks = None                               # THE SHIPS KEPT (ship_keep), a slot's
    if state is not None and scene.get("shipkeep") and scene.get("navx") is None:
        ks = state.setdefault("ship", [None, None])
    nx = scene.get("navx") or {}
    light = scene.get("light", (0, 0, -16384))
    marks = scene.get("marks", [])[:4]
    seq = scene.get("seq", 0)
    flash = list(scene.get("flash") or [0, 0]) + [0, 0]
    slots = [None] * NSLOT
    objs = []
    for i, o in enumerate(scene.get("objects", [])[:2]):
        if o is None:                       # a place held (R3D: a model it
            continue                        # does not carry is culled)
        o = dict(o, light=light)
        if o.get("livery") and guest_held(scene.get("objects", [])[:2], i):
            o["livery"] = 0                 # (11.6.3.1, r3_gprop: the slot the prop's)
        if i == 1 and slots[1] is not None and guest_peer(scene["objects"][0], o):
            continue                        # (11.6.3.1, r3_gpeer: object 0's slot)
        if scene.get("navx") is None:       # (RRSOL_BIG is read under RRSF_NAVX)
            o["big"] = False
        if o.get("persp") and any("persp" in t_ for _, t_ in objs):
            continue                        # (one PERSP object a frame: R3D's
        t = mesh_transform(o, g)            # buffers are one model's)
        if t:
            slots[1 + i] = t["box"] if "persp" in t else mesh_box(t, g)
            t["slot"] = 1 + i
            t["flash"] = bool(flash[i])
            t["keep"] = ks is not None and "persp" not in t
            t["replay"] = ship_keep(ks[i], t, g) if t["keep"] else None
            if t["replay"]:                 # (the record's box, moved)
                e, (dx, dy) = ks[i]["ext"], t["replay"]
                slots[1 + i] = ship_box((e[0] + dx, e[1] + dy, e[2] + dx, e[3] + dy), g)
            objs.append((o["range"], t))
    objs.sort(key=lambda p: -p[0])           # farther first (stable)
    bd = scene.get("backdrop")
    lace = bool(scene.get("interlace")) and bool(bd)
    if bd:
        slots[0] = backdrop_box(bd, g, bool(scene.get("facet")))
    lines = scene.get("lines", [])[:8]
    lpieces = [line_pieces(ln, g) for ln in lines]
    # 1. dust, skipping pixels inside a live box (the backdrop's, the objects')
    #    - or, as STREAKS (17.9), each a line from where it was, drawn first
    #    like the dust (the backdrop and the meshes over it), no dot at all
    p = fr.ppb
    live = [b for b in slots[:3] if b]
    if scene.get("dustx"):                  # (11.3.5) the EXCLUSION box: the
        xb = px_box(g, *scene["dustx"])     # dust keeps out of it as out of a
        if xb:                              # live box (a shell's art in the view)
            live.append(xb)
    keep, rec = keep_rule(scene, slots, lines, marks, lace, prev)
    streaks = []
    if nx.get("streak"):
        if scene.get("dust_old"):
            streaks = streak_lines(scene["dust_old"], scene.get("dust", []), g)
        for x0, y0, x1, y1, L in streaks:     # (walked from its LEFT end)
            if x0 > x1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            line(fr, x0, y0, x1, y1, T.ink(T.MAT["dust"], L))
    else:
        for d in scene.get("dust", []):
            x, y = dust_pixel(d, g)
            if not (0 <= x < g["w"] and 0 <= y < g["h"]):
                continue
            if any(b[0] * p <= x < b[2] * p and b[1] <= y < b[3] for b in live):
                continue
            fr.dot(x, y, T.ink(T.MAT["dust"], d[2]))
    # 2. backdrop, then meshes far to near; a KEPT backdrop (11.3.5) is not
    # erased, drawn nor listed: its page still holds it, as `prev` has it
    if keep:
        kept_copy(fr, prev, slots[0])
    elif bd:
        draw_backdrop(fr, bd, g, lace, scene.get("navx") is not None, bool(scene.get("facet")))
    fr.bdrec = rec
    fr.replays = 0
    for _, t in objs:
        if t["replay"]:                     # A KEPT SHIP: its record's rows, moved
            k, (dx, dy) = ks[t["slot"] - 1], t["replay"]
            for row, x0, x1, ink in k["spans"]:
                fr.span(row + dy, x0 + dx, x1 + dx, FLASH_INK if t["flash"] else ink)
            k["used"] += 1
            fr.replays += 1
            continue
        if t["keep"]:
            fr.krec, fr.kbytes = [], 0
        draw_mesh(fr, t, t["flash"])
        if t["keep"]:
            ks[t["slot"] - 1] = ship_record(t, fr.krec, fr.kbytes)
            fr.krec = None
        if "persp" in t and t["persp"]["clip"]:
            slots[t["slot"]] = t["box"]     # (the faces' box: draw_mesh)
    # 3. lines
    for ln in lines:
        x0, y0, x1, y1, m, s = ln
        line(fr, x0, y0, x1, y1, T.ink(_mat(m), s))
    # 4. marks: each a piece of its own after the lines' (the lines' eight
    # places are not padded: a mark's is the next one, R3D's r3_nln)
    for j, mk in enumerate(marks):
        draw_mark(fr, mk, j, seq)
        lpieces.append([mark_box(mk, j, seq, g)])
    # 5. (17.9) the streaks' pieces after the marks', ONE a streak (its box),
    # packed eight to a line slot; then the MARKERS, drawn after the marks,
    # their pieces (marker_pieces) packed likewise into the slots after
    lpieces += _slots([line_box(ln, g) for ln in streaks])
    mks = (nx.get("markers") or [])[:NAVX_MAXMARK]
    mp = []
    for mk in mks:
        draw_marker(fr, mk, g)
        mp += marker_pieces(mk, g)
    lpieces += _slots(mp)
    # 6. (12.10.7) the debris fields LAST, over everything (R3D's tail):
    # bytes of the dust's kind, listed after its dots, erased as they are
    draw_fields(fr, scene.get("fields") or [], g)
    fr.slots = slots
    fr.lpieces = lpieces
    # the box is interlaced - erased and copied on its even rows - but a
    # sun's, whose flare runs through every row
    fr.bdlace = lace and bd["kind"] in ("planet", "nebula")   # (a template's
                                            # lines run through every row too)
    if keep:                                # (slot 0 listed by neither frame)
        fr.dirty = dirty_list([None] + slots[1:], [None] + prev.slots[1:], False, False)
    else:
        fr.dirty = dirty_list(slots, prev.slots if prev else None, fr.bdlace,
                              prev.bdlace if prev else False)
    fr.ldirty = [p for p in line_dirty(lpieces, prev.lpieces if prev else None)
                 if not any(_inside(p, r) for r in fr.dirty if len(r) == 4)]
    fr.dustdots = list(fr.dots)
    fr.dots = fr.dots + (prev.dustdots if prev else [])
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

MODEL_IDS = ["fighter", "gunship", "raider", "station", "pod"]   # RRMDL_* order
# ("pod", RRMDL_POD 4 since RR_ABI 73: R3D's own copy of the PROP of that name)
BD_KINDS = {None: 0, "sun": 1, "planet": 2, "nebula": 3}
BD_KINDS.update(BT.KIND_ID)             # 4..14: the template kinds (11.7)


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
    """scene dict -> RRSC_XEND bytes (the packet and its extension, 11.1:
    the flash and the marks). flags defaults to RRSF_EXT (a producer owns
    the packet). Models by name (MODEL_IDS) or id."""
    K = abi_equs()
    b = bytearray(K["RRSC_XEND"])
    objs = scene.get("objects", [])[:K["RRSC_MAXOBJ"]]
    if scene.get("interlace"):
        flags |= K["RRSF_ILACE"]
    if scene.get("facet"):
        flags |= K["RRSF_FACET"]
    if scene.get("shipkeep"):               # the ships KEPT (11.3.6)
        flags |= K["RRSF_SHIP"]
    if scene.get("navx") is not None:       # the NAV extension: pack_navx's
        flags |= K["RRSF_NAVX"]             # bytes go at RRSNX (17.9)
    fields = (scene.get("fields") or [])[:K["RRSC_MAXFIELD"]]
    if fields:                              # the debris fields (12.10.7)
        flags |= K["RRSF_FIELD"]
    if scene.get("bdkeep"):                 # the backdrop KEPT (11.3.5)
        flags |= K["RRSF_BDKEEP"]
    if scene.get("dustx"):                  # the dust's EXCLUSION box (11.3.5)
        flags |= K["RRSF_DUSTX"]
        struct.pack_into("<4h", b, K["RRSC_DUSTX"], *scene["dustx"])
    b[K["RRSC_FLAGS"]] = flags
    b[K["RRSC_NOBJ"]] = len(objs)
    struct.pack_into("<H", b, K["RRSC_SEQ"], seq & 0xFFFF)
    struct.pack_into("<3h", b, K["RRSC_LIGHT"], *scene.get("light", (0, 0, -16384)))
    for i, o in enumerate(objs):
        p = K["RRSC_OBJ"] + i * K["RRSO_SIZE"]
        if o is None:                   # a place held, nothing drawn (R3D culls
            b[p + K["RRSO_MODEL"]] = 255    # a model it does not carry)
            continue
        mid = o["model"] if isinstance(o["model"], int) else model_id(o["model"])
        b[p + K["RRSO_MODEL"]] = mid
        assert not (o.get("big") and o.get("livery")), "a livery rides without RRSOL_BIG"
        assert 0 <= o.get("livery", 0) < 16
        b[p + K["RRSO_LEVEL"]] = (       # (no level bits: RR_ABI 188)
            K["RRSOL_BIG"] | (o.get("grow", 0) << K["RRSOL_GSH"]) if o.get("big") else
            (K["RRSOL_PERSP"] if o.get("persp") else 0) | o.get("livery", 0) << K["RRSOL_LSH"])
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
            b[p + K["RRSB_PHASE"]] = bd.get("phase", 0) & 255
        elif bd["kind"] in TPL_KINDS:           # its turn and its variant
            b[p + K["RRSB_NIGHTX"]] = bd["night"][0] & 255
            b[p + K["RRSB_NIGHTY"]] = bd["night"][1] & 255
            b[p + K["RRSB_VARIANT"]] = bd.get("variant", 0)
        for j, d in enumerate(blobs):
            q = p + K["RRSB_BLOB"] + j * K["RRSD_SIZE"]
            struct.pack_into("<3hH", b, q + K["RRSD_DIR"], *(list(d["dir"]) + [d["radius"]]))
            b[q + K["RRSD_INK"]] = _ink_of(d.get("mat", 0), d.get("shade", 5 if bd["kind"] == "planet" else 7))
    dust = scene.get("dust", [])[:K["RRSC_MAXDUST"]]
    lines = scene.get("lines", [])[:K["RRSC_MAXLINE"]]
    b[K["RRSC_NDUST"]] = len(dust)
    b[K["RRSC_NLINE"]] = len(lines)
    for j, (x, y, L) in enumerate(dust):
        struct.pack_into("<hhB", b, K["RRSC_DUST"] + j * K["RRSC_DUSTSZ"], x, y, L)
    mo = scene.get("motion") or {}
    struct.pack_into("<4hH", b, K["RRSC_MOVE"], mo.get("move", 0), mo.get("yaw", 0),
                     mo.get("pitch", 0), mo.get("roll", 0), scene.get("dseed", 0))
    for j, (x0, y0, x1, y1, m, s) in enumerate(lines):
        struct.pack_into("<4hB", b, K["RRSC_LINE"] + j * K["RRSC_LINESZ"], x0, y0, x1, y1, _ink_of(m, s))
    fl = list(scene.get("flash") or [0, 0])
    b[K["RRSC_FLASH"]], b[K["RRSC_FLASH"] + 1] = fl[0] & 255, fl[1] & 255
    marks = scene.get("marks", [])[:K["RRSC_MAXMARK"]]
    b[K["RRSC_NMARK"]] = len(marks)
    for j, (x0, y0, x1, y1, kind, ink_) in enumerate(marks):
        struct.pack_into("<4hBB", b, K["RRSC_MARK"] + j * K["RRSM_SIZE"], x0, y0, x1, y1, kind, ink_)
    b[K["RRSC_NFIELD"]] = len(fields)
    for j, fd in enumerate(fields):
        struct.pack_into("<2hBBHBBBBBB", b, K["RRSC_FIELD"] + j * K["RRSFD_SIZE"],
                         *(list(fd[:9]) + [fd[9] if len(fd) > 9 else FIELD_HOT_NONE,
                                             fd[10] if len(fd) > 10 else FIELD_NOROLL]))
    return bytes(b)


def pack_navx(scene):
    """The scene's navx as the RRSNX_SIZE bytes at RRSNX (REGULUS-SPEC 17.9)."""
    K = abi_equs()
    nx = scene.get("navx") or {}
    b = bytearray(K["RRSNX_SIZE"])
    mks = (nx.get("markers") or [])[:K["RRSNX_MAXMARK"]]
    b[K["RRSNX_NMARK"]] = len(mks)
    b[K["RRSNX_FLAGS"]] = K["RRSNXF_STREAK"] if nx.get("streak") else 0
    sub = nx.get("sub") or (0, 0, 0, 0)
    b[K["RRSNX_SUBX"]:K["RRSNX_SUBX"] + 4] = bytes(sub)
    for j, mk in enumerate(mks):
        x, y, half, style, ink_ = mk[:5]
        struct.pack_into("<hhBBBB", b, K["RRSNX_MARK"] + j * K["RRSNM_SIZE"], x, y, half, style,
                         ink_, mk[5] if len(mk) > 5 else 0)
    return bytes(b)


def unpack_navx(b):
    """RRSNX_SIZE bytes -> the scene's navx dict."""
    K = abi_equs()
    mks = [list(struct.unpack_from("<hhBBBB", b, K["RRSNX_MARK"] + j * K["RRSNM_SIZE"]))
           for j in range(min(b[K["RRSNX_NMARK"]], K["RRSNX_MAXMARK"]))]
    sub = list(b[K["RRSNX_SUBX"]:K["RRSNX_SUBX"] + 4])
    return {"markers": mks, "streak": bool(b[K["RRSNX_FLAGS"]] & K["RRSNXF_STREAK"]),
            "sub": sub if sub[2] else None}


def unpack_scene(b):
    """RRSC_SIZE bytes -> (scene dict, flags, seq, drawn). Inks come back as
    (material id, shade) pairs, which render() takes as well as names."""
    K = abi_equs()
    sc = {"light": list(struct.unpack_from("<3h", b, K["RRSC_LIGHT"])), "objects": [],
          "interlace": bool(b[K["RRSC_FLAGS"]] & K["RRSF_ILACE"]),
          "facet": bool(b[K["RRSC_FLAGS"]] & K["RRSF_FACET"]),
          "shipkeep": bool(b[K["RRSC_FLAGS"]] & K["RRSF_SHIP"])}
    for i in range(min(b[K["RRSC_NOBJ"]], K["RRSC_MAXOBJ"])):
        p = K["RRSC_OBJ"] + i * K["RRSO_SIZE"]
        bs = struct.unpack_from("<9h", b, p + K["RRSO_BASIS"])
        if model_name(b[p + K["RRSO_MODEL"]]) is None:
            sc["objects"].append(None)
            continue
        lv = b[p + K["RRSO_LEVEL"]]
        sc["objects"].append({
            "model": model_name(b[p + K["RRSO_MODEL"]]), "level": lv & K["RRSOL_LEV"],
            "big": bool(lv & K["RRSOL_BIG"]), "grow": (lv & K["RRSOL_GROW"]) >> K["RRSOL_GSH"],
            "persp": not lv & K["RRSOL_BIG"] and bool(lv & K["RRSOL_PERSP"]),
            "livery": 0 if lv & K["RRSOL_BIG"] else (lv & K["RRSOL_LIV"]) >> K["RRSOL_LSH"],
            "centre": list(struct.unpack_from("<3h", b, p + K["RRSO_CENTRE"])),
            "basis": [list(bs[0:3]), list(bs[3:6]), list(bs[6:9])],
            "range": struct.unpack_from("<H", b, p + K["RRSO_RANGE"])[0]})
    p = K["RRSC_BD"]
    kind = {v: k for k, v in BD_KINDS.items()}.get(b[p + K["RRSB_KIND"]])   # (R3D: past
    #                                       the last kind, none)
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
                                      nightmat=ni >> 3, nightshade=ni & 7, phase=sb(b[p + K["RRSB_PHASE"]]))
            elif kind in TPL_KINDS:
                sb = lambda v: v - 256 if v > 127 else v   # noqa: E731
                sc["backdrop"].update(night=[sb(b[p + K["RRSB_NIGHTX"]]), sb(b[p + K["RRSB_NIGHTY"]])],
                                      variant=b[p + K["RRSB_VARIANT"]])
    if len(b) >= K["RRSNX"] + K["RRSNX_SIZE"] and b[K["RRSC_FLAGS"]] & K["RRSF_NAVX"]:
        sc["navx"] = unpack_navx(b[K["RRSNX"]:K["RRSNX"] + K["RRSNX_SIZE"]])
    sc["dust"] = []
    for j in range(min(b[K["RRSC_NDUST"]], K["RRSC_MAXDUST"])):
        x, y, L = struct.unpack_from("<hhB", b, K["RRSC_DUST"] + j * K["RRSC_DUSTSZ"])
        sc["dust"].append([x, y, L])
    mv, yw, pt, rl, sd = struct.unpack_from("<4hH", b, K["RRSC_MOVE"])
    sc["motion"] = {"move": mv, "yaw": yw, "pitch": pt, "roll": rl}
    sc["dseed"] = sd
    sc["lines"] = []
    for j in range(min(b[K["RRSC_NLINE"]], K["RRSC_MAXLINE"])):
        x0, y0, x1, y1, i_ = struct.unpack_from("<4hB", b, K["RRSC_LINE"] + j * K["RRSC_LINESZ"])
        sc["lines"].append([x0, y0, x1, y1, i_ >> 3, i_ & 7])
    sc["seq"] = struct.unpack_from("<H", b, K["RRSC_SEQ"])[0]
    if len(b) >= K["RRSC_XEND"]:
        sc["flash"] = [b[K["RRSC_FLASH"]], b[K["RRSC_FLASH"] + 1]]
        sc["marks"] = [list(struct.unpack_from("<4hBB", b, K["RRSC_MARK"] + j * K["RRSM_SIZE"]))
                       for j in range(min(b[K["RRSC_NMARK"]], K["RRSC_MAXMARK"]))]
        if b[K["RRSC_FLAGS"]] & K["RRSF_FIELD"]:
            sc["fields"] = [list(struct.unpack_from("<2hBBHBBBBBB", b, K["RRSC_FIELD"] + j * K["RRSFD_SIZE"]))
                            for j in range(min(b[K["RRSC_NFIELD"]], K["RRSC_MAXFIELD"]))]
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
    K_ = abi_equs()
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
                    sc["dust"] = [[5 * 64, 5 * 64, 7], [-100 * 64, 60, 3]]
                    sc["lines"] = [[0, 0, 40, 17, "beam", 7]]
                    a = render(sc, ad)
                    b = render(sc, ad)
                    assert a.buf == b.buf and a.dirty == b.dirty and a.ldirty == b.ldirty
                    assert bbox(a) is not None
                    assert len(a.dirty) <= MAX_DIRTY and len(a.ldirty) <= MAX_LDIRTY
                    n += 1
    # 4. a mesh's box (mesh_box) holds every span it draws, at every range
    #    step's extremes, every sheet pose, every adapter, off every edge
    nb = nc = 0
    if have:
        # 4a: no edge of any model, at the nearest range on any adapter, is
        # taller than RECIP_MAX rows or wider than DX16_MAX (edge_slope's
        # operands): the bounding circle's diameter bounds both
        # ...and every PROP (11.6), GROWN as a local object is at the dock
        # (RRSOL_BIG, rrnav.BIG_G: any local object inside DOCK_HU)
        bigg = {"1bpp": 4, "2bpp": 4, "planar16": 8}
        for ship in SHEET_SHIPS + sorted(RM.PROP_IDS.values()):
            m = model(ship)
            for ad, g in T.ADAPTERS.items():
                Pm = T.max_P(g)
                for L in m["levels"]:
                    d16 = 2 * ((L["radius"] * Pm) >> 6) + 16
                    if ship not in SHEET_SHIPS and RM.prop_class(
                            RM.prop_path(ship)) != "ship":
                        d16 += (d16 >> 5) * bigg[g["fmt"]]  # (a SHIP-class prop is
                        # never a local object: the lancer, radius 22, grown on
                        # Hercules would pass DX16_MAX - it may not become one)
                    assert d16 < T.DX16_MAX and d16 // 16 + 1 < T.RECIP_MAX, (ship, ad, d16)
        for ship in SHEET_SHIPS + sorted(RM.PROP_IDS.values()):
            prop = ship not in SHEET_SHIPS
            for ad, g in T.ADAPTERS.items():
                for r in ((300, 2000, 24000) if prop else (300, 301, 2000, 5000, 24000)):
                    for pose in (SHEET_POSES[:3] if prop else SHEET_POSES + [("roll", 37, 90, 200)]):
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
    # 4c. RRSOL_PERSP (REGULUS-SPEC 11.3.3): the lanegate's ring flown
    #     through. kk steps no more than the size curve's own steps as the
    #     range falls (no pop where it hands over to PERSP_K); every hull lies on one side of every
    #     split plane THROUGH THE MODEL'S ORIGIN (the order reads the eye's
    #     point, zt, against them); and a passage - on axis, off it, through
    #     the frame, at every adapter's view - assembles every word (the
    #     transform's assert), keeps every edge an edge_slope operand
    #     (polygon's assert), every row inside the view but for the
    #     planes' pixel of margin, every span inside it when the clamp-free
    #     core may draw it (else within a view's width of it: no garbage),
    #     and inside its box
    np_ = 0
    for r in range(1, 40000):       # (the RANGE table's own steps, under 2%)
        assert abs(persp_k(r + 1) - persp_k(r)) * 50 <= persp_k(r), r
    assert persp_k(T.R_BUMP) == PERSP_K and persp_k(30000) > PERSP_K
    import rrsim                    # a ring nearer than RING_PERSP is never
    for r in range(1, rrsim.RING_PERSP):    # culled for its distance (|c| <=
        assert r < persp_k(r) << 2, r       # r < 4 kk: so |cl| < 16384)
    for nm in PERSP_MODELS:
        for L in model(nm)["levels"]:
            assert all(len(f["idx"]) <= PERSP_MAXC for f in L["faces"]), nm
            for pl in L["planes"]:
                for h in L["hulls"]:
                    d = [sum(pl[k] * L["verts"][v][k] for k in range(3)) for v in h["verts"]]
                    assert min(d) >= 0 or max(d) <= 0, (nm, L["name"], pl, h["name"])
        for ad, g in T.ADAPTERS.items():
            for ang in ((70, 5, 9), (64, 0, 0), (58, -7, 40), (72, 12, -100)):
                B = euler_basis(*ang)
                for cx, cy in ((0, 0), (110, 70), (-150, 40), (60, -140), (200, 200), (-300, 0)):
                    for z in (3000, 1200, 600, 330, 240, 170, 120, 80, 40, 10, 0, -40, -120):
                        rr = max(1, int((cx * cx + cy * cy + z * z) ** 0.5))
                        o = {"model": nm, "persp": True,
                             "centre": [cx, cy, z], "basis": [list(b) for b in B],
                             "range": rr, "light": [6000, -9000, -12000]}
                        t = mesh_transform(o, g)
                        if t is None:
                            continue
                        fr = Frame(g)
                        fr.raw = []
                        draw_mesh(fr, t)
                        for row, x0, x1 in fr.raw:
                            lo_, hi_ = (0, g["w"]) if t["noclamp"] else (-PERSP_XM, g["w"] + PERSP_XM)
                            assert -2 <= row < g["h"] + 2 and (x0 >= x1 or (
                                x0 >= lo_ and x1 <= hi_)), (nm, ad, ang, cx, cy, z, row, x0, x1)
                        bx = t["box"]
                        for row, x0, x1, _ in fr.spans:
                            assert bx and bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb \
                                and bx[1] <= row < bx[3], (nm, ad, ang, cx, cy, z, bx)
                        np_ += 1
    # 5. the SCENE packet round-trips - a PROP by id and by name too (11.6)
    for i, nm in RM.PROP_IDS.items():
        if i in RM.PROP_EMPTY:          # (P1: not drawn - R3D's own by name)
            assert model_name(i) is None and nm in MODEL_IDS
            continue
        assert model_name(i) == nm and (model_id(nm) == i or nm in MODEL_IDS)
        u = unpack_scene(pack_scene(ship_scene(i, 900, SHEET_POSES[1], 0)))[0]
        assert u["objects"][0]["model"] == nm
    assert model_name(16 + len(RM.PROP_IDS)) is None and model_name(len(MODEL_IDS)) is None
    assert unpack_scene(pack_scene(ship_scene(16 + len(RM.PROP_IDS), 900, SHEET_POSES[1])))[0]["objects"] == [None]
    # 5b. A LIVERY (11.6.3) round-trips in RRSO_LEVEL's bits 2-5 and changes
    # the inks of a prop's and a built-in ship's faces it maps, not the
    # station's (R3D's own 3 and 4 take none) - and not the polygons
    for nm, k in (("prowler", 4), ("fighter", 5), ("frigate", 6), ("prowler", 0)):
        sc = ship_scene(nm, 900, SHEET_POSES[1], 0)
        sc["objects"][0]["livery"] = k
        u = unpack_scene(pack_scene(sc))[0]
        assert u["objects"][0]["livery"] == k, (nm, k)
        a = render(dict(ship_scene(nm, 900, SHEET_POSES[1], 0)), "planar16")
        b = render(u, "planar16")
        mats = {f["mat"] for L in model(nm)["levels"] for f in L["faces"]}
        moved = any(RM.livery_map(k)[m] != m for m in mats)
        assert (a.buf != b.buf) == moved, (nm, k, moved)
    sc = ship_scene("station", 900, SHEET_POSES[1], 0)
    sc["objects"][0]["livery"] = 1
    assert render(sc, "cga").buf == render(ship_scene("station", 900, SHEET_POSES[1], 0), "cga").buf
    assert RM.livery_map(len(RM.LIVERY_FACTIONS) + 1) == list(range(T.NMAT))
    sc = ship_scene("raider", 1234, SHEET_POSES[2], 1, (40, -30))
    sc["objects"].append(dict(sc["objects"][0], model="station", range=4000, centre=(5, 6, 4000)))
    sc["backdrop"] = {"kind": "planet", "dir": [100, -200, 16000], "radius": 600, "mat": 2,
                      "shade": 5, "night": [40, -20], "nightmat": 9, "nightshade": 0}
    sc["dust"] = [[5, 5, 7], [-900, 1200, 2]]
    sc["motion"] = {"move": 40, "yaw": -300, "pitch": 77, "roll": 5}
    sc["dseed"] = 1234
    sc["lines"] = [[0, 0, 40, -17, 10, 7]]
    u = unpack_scene(pack_scene(sc, seq=7))
    assert u[1:3] == (1, 7) and u[0]["dust"] == sc["dust"] and u[0]["motion"] == sc["motion"]
    assert render(advance(u[0], "cga"), "cga").buf == render(advance(sc, "cga"), "cga").buf
    # 6. a line never leaves its box; a disc's spans never leave its box
    import random
    rnd_ = random.Random(7)
    nl = 0
    for ad, g in T.ADAPTERS.items():
        for _ in range(400):
            ln = [rnd_.randint(-60, g["w"] + 60), rnd_.randint(-60, g["h"] + 60),
                  rnd_.randint(-60, g["w"] + 60), rnd_.randint(-60, g["h"] + 60), "beam", 7]
            if rnd_.random() < 0.2:
                ln[3] = ln[1]
            elif rnd_.random() < 0.2:
                ln[2] = ln[0]
            if rnd_.random() < 0.1:
                ln[2] = ln[0] + rnd_.randint(-3, 3)
                ln[3] = ln[1] + rnd_.randint(-3, 3)
            fr = Frame(g)
            line(fr, ln[0], ln[1], ln[2], ln[3], 80)
            bx = line_box(ln, g)
            pcs = line_pieces(ln, g)
            assert 1 <= len(pcs) <= LINE_MAXPIECE, (ln, len(pcs))
            if (0 <= min(ln[0], ln[2]) and max(ln[0], ln[2]) < g["w"] and 0 <= min(ln[1], ln[3])
                    and max(ln[1], ln[3]) < g["h"] and ln[0] != ln[2] and ln[1] != ln[3]):
                assert line_pieces_reckoned(ln, g) == pcs, (ln, pcs)
            for row, x0, x1, _ in fr.spans:
                assert bx and bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb and bx[1] <= row < bx[3], (ln, bx)
                assert any(p and p[0] * fr.ppb <= x0 and x1 <= p[2] * fr.ppb and p[1] <= row < p[3]
                           for p in pcs), (ln, pcs, row, x0)
            nl += 1
        for kind in ("sun", "planet", "nebula") + TPL_KINDS:    # (11.7: the templates' box)
            for _ in range(60):
                d = {"dir": [rnd_.randint(-9000, 9000), rnd_.randint(-6000, 6000), 16384],
                     "radius": rnd_.randint(30, 2600), "mat": "sun", "shade": 7}
                bd = dict(d, kind=kind, night=[rnd_.randint(-127, 127), rnd_.randint(-127, 127)])
                if kind == "nebula":
                    bd = {"kind": kind, "blobs": [dict(d, dir=[d["dir"][0] + rnd_.randint(-900, 900),
                                                             d["dir"][1] + rnd_.randint(-900, 900), 16384],
                                                       radius=rnd_.randint(30, 900)) for _ in range(4)]}
                fr = Frame(g)
                fr.raw = []
                bd["variant"] = rnd_.randint(0, 3)
                fc_ = rnd_.random() < 0.5
                draw_backdrop(fr, bd, g, facet=fc_)
                bx = backdrop_box(bd, g, fc_)
                if kind in TPL_KINDS:       # (every edge inside the IMUL bounds:
                    assert all(x1 - x0 < T.DX16_MAX // 16 for _, x0, x1 in fr.raw)   # polygon)
                for row, x0, x1, _ in fr.spans:
                    assert bx and bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb and bx[1] <= row < bx[3], (bd, bx)
                nl += 1
    # 6b. a planet's TURNED N-gon (planet_turn): vertex k_s within a step and
    #     a half (DISC_Q of a vertex's) of the light's true angle; turned by 0
    #     it is disc_verts' N-gon; the light turned a degree at a time round a
    #     whole turn moves k_s * 16 + d by at most two steps (nothing jumps)
    for nn in T.DISC_NS:
        st = 2 * math.pi / (nn * T.DISC_Q)
        for nx in range(-127, 128, 3):
            for ny in range(-127, 128, 3):
                if abs(nx) + abs(ny) < 40:
                    continue
                ks_, dd = planet_turn(nn, nx, ny)
                e = (2 * math.pi * (ks_ + dd / T.DISC_Q) / nn - math.atan2(nx, ny)) % (2 * math.pi)
                assert min(e, 2 * math.pi - e) <= 1.5 * st + 2 * math.pi / 256, (nn, nx, ny, ks_, dd)
        for rx_, ry_ in ((5, 7), (40, 17), (127, 90), (64, 127)):
            if T.DISC_N(ry_) == nn:
                assert planet_verts((100, 80), nn, planet_quarter(rx_, ry_, nn, 0)) == \
                    disc_verts(100, 80, rx_, ry_)[1]
        prev = None
        for deg in range(361):
            r_ = math.radians(deg)
            ks_, dd = planet_turn(nn, int(round(127 * math.sin(r_))), int(round(127 * math.cos(r_))))
            a_ = ks_ * T.DISC_Q + dd
            if prev is not None:
                assert (a_ - prev) % (nn * T.DISC_Q) <= 2, (nn, deg, prev, a_)
            prev = a_
    # 7. dust: scattered inside the view; a long flight keeps every particle
    #    inside it, forward, backward and turning
    for ad, g in T.ADAPTERS.items():
        sc = {"dust": [[0, 0, 0]] * 32, "dseed": 0}
        for step in range(300):
            sc = advance(sc, ad)
            for p in sc["dust"]:
                x, y = dust_pixel(p, g)
                assert 0 <= x < g["w"] and 0 <= y < g["h"] and 0 <= p[2] < 8, (ad, step, p)
            ph = step // 50
            sc["motion"] = [{"move": 60}, {"move": -60}, {"yaw": 900}, {"pitch": -700, "roll": 300},
                            {"move": 200, "yaw": -2500, "roll": -4000}, {}][ph]
    # 8. INTERLACE (REGULUS-SPEC 11.3.1): a disc's pixels on even rows alone,
    #    exactly the whole disc's even rows; a sun's flare whole and its box
    #    not interlaced; the listed box holds every pixel the backdrop drew
    for ad, g in T.ADAPTERS.items():
        for kind in ("planet", "nebula", "sun"):
            bd = {"kind": "planet", "dir": unit((-0.1, 0.05, 1)), "radius": 900, "mat": "steel",
                  "night": [50, -30], "nightmat": "night", "nightshade": 1}
            if kind == "nebula":
                bd = {"kind": "nebula", "blobs": [{"dir": unit((0.1 * k, -0.04 * k, 1)),
                                                   "radius": 300 + 80 * k, "mat": "violet", "shade": k}
                                                  for k in range(4)]}
            elif kind == "sun":
                bd = {"kind": "sun", "dir": unit((0.1, -0.1, 1)), "radius": 260, "mat": "sun", "shade": 6}
            a = render({"backdrop": bd}, g)
            b = render({"backdrop": bd, "interlace": True}, g)
            for y in range(g["h"]):
                rb = [b.pixel(x, y) for x in range(g["w"])]
                if y & 1 == 0 and kind != "sun":
                    assert rb == [a.pixel(x, y) for x in range(g["w"])], (ad, kind, y)
                elif kind != "sun":
                    assert not any(rb), (ad, kind, y)
            r = b.dirty[0]
            if kind == "sun":
                assert b.dirty == a.dirty and len(r) == 4, (ad, b.dirty)
                continue
            assert len(r) == 5 and r[1] % 2 == 0 and (r[3] - r[1]) % 2 == 1, (ad, kind, r)
            for y in range(g["h"]):
                for x in range(g["w"]):
                    if b.pixel(x, y):
                        assert r[0] * b.ppb <= x < r[2] * b.ppb and r[1] <= y < r[3], (ad, kind, x, y)
    # 8b. THE FACET OPTION (REGULUS-SPEC 5.3): a nebula's blobs with fewer
    #     sides - every pixel inside the same analytic box, the N-gon at most
    #     the plain one's sides; a planet and a sun unchanged; the flag
    #     round-trips through the packet
    nf = 0
    for ad, g in T.ADAPTERS.items():
        for k0 in range(6):
            neb = {"kind": "nebula", "blobs": [{"dir": unit((0.06 * k - 0.1, 0.03 * k0 - 0.05, 1)),
                                                "radius": 150 + 160 * k0 + 60 * k, "mat": "violet",
                                                "shade": k} for k in range(4)]}
            a = render({"backdrop": neb}, g)
            b = render({"backdrop": neb, "facet": True}, g)
            assert b.dirty == a.dirty, (ad, k0)
            r = b.dirty[0]
            for y in range(g["h"]):
                for x in range(g["w"]):
                    if b.pixel(x, y):
                        assert r[0] * b.ppb <= x < r[2] * b.ppb and r[1] <= y < r[3], (ad, k0, x, y)
            for bl in neb["blobs"]:
                dg = disc_geom(bl, g)
                if dg:
                    assert T.DISC_N(dg[3], True) <= T.DISC_N(dg[3])
                    nf += T.DISC_N(dg[3], True) < T.DISC_N(dg[3])
        for bd in ({"kind": "planet", "dir": unit((-0.1, 0.05, 1)), "radius": 900, "mat": "steel",
                    "night": [50, -30], "nightmat": "night", "nightshade": 1},
                   {"kind": "sun", "dir": unit((0.1, -0.1, 1)), "radius": 260, "mat": "sun", "shade": 6}):
            a, b = render({"backdrop": bd}, g), render({"backdrop": bd, "facet": True}, g)
            assert all(a.pixel(x, y) == b.pixel(x, y) for y in range(g["h"])
                       for x in range(g["w"])), (ad, bd["kind"])
    assert nf, "the facet option drew no blob with fewer sides"
    sc_, fl_ = unpack_scene(pack_scene({"light": [0, 0, 128], "facet": True}))[:2]
    assert sc_["facet"] and fl_ & abi_equs()["RRSF_FACET"]
    # 9. THE NAV EXTENSION (REGULUS-SPEC 17.9): a marker's pixels inside its
    #    box; a phased planet's inside the backdrop's box, full = the N-gon,
    #    0 = the half disc, unread without NAVX; a streak at most 4 pieces; a
    #    LARGE object (x1.25, and x1.375) transforms on every view and its
    #    box holds it; a sub-window's frame is its inner frame put in place;
    #    the extension round-trips through its bytes
    nn = 0
    for ad, g in T.ADAPTERS.items():
        for _ in range(600):
            mk = [rnd_.randint(-60, g["w"] + 60), rnd_.randint(-60, g["h"] + 60),
                  rnd_.randint(0, 14) if rnd_.random() < 0.5 else rnd_.randint(0, 90),
                  rnd_.randint(0, 4), T.ink(T.MAT["beam"], 7), 0]
            for tick in (0, 1):
                fr = Frame(g)
                draw_marker(fr, mk, g, tick)
                bx = marker_box(mk, g)
                pcs = marker_pieces(mk, g, tick)
                assert 1 <= len(pcs) <= MARK_PIECES
                for row, x0, x1, _ in fr.spans:     # every pixel inside its box
                    assert bx and bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb and bx[1] <= row < bx[3], (mk, bx)
                    for xx in range(x0, x1):        # ...and inside a piece
                        assert any(p and p[0] * fr.ppb <= xx < p[2] * fr.ppb and p[1] <= row < p[3]
                                   for p in pcs), (mk, tick, pcs, row, xx)
                nn += 1
        # the lines' pieces a frame at most: two frames fit RRD_MAXLRECT
        assert 2 * (8 * LINE_MAXPIECE + 4 + STREAK_MAX + NAVX_MAXMARK * MARK_PIECES) <= K_["RRD_MAXLRECT"]
        for _ in range(200):
            bd = {"kind": "planet", "dir": [rnd_.randint(-6000, 6000), rnd_.randint(-4000, 4000), 16384],
                  "radius": rnd_.randint(30, 1100), "mat": "steel", "shade": 5, "nightmat": "night",
                  "night": [rnd_.randint(-127, 127), rnd_.randint(-127, 127)], "phase": rnd_.randint(-128, 127)}
            fr = Frame(g)
            draw_backdrop(fr, bd, g, False, True)
            bx = backdrop_box(bd, g)
            for row, x0, x1, _ in fr.spans:
                assert bx and bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb and bx[1] <= row < bx[3], (bd, bx)
            nn += 1
        bd = {"kind": "planet", "dir": unit((0.05, 0.02, 1)), "radius": 1024, "mat": "steel", "night": [40, 70]}
        a = render({"backdrop": dict(bd, phase=0)}, g)
        assert render({"backdrop": dict(bd, phase=0), "navx": {}}, g).buf == a.buf
        assert render({"backdrop": dict(bd, phase=90)}, g).buf == a.buf     # (no NAVX: not read)
        full = Frame(g)                     # (full: the TURNED N-gon, whole)
        dg_ = disc_geom(bd, g)
        nn_ = T.DISC_N(dg_[3])
        polygon(full, planet_verts(dg_, nn_, planet_quarter(dg_[2], dg_[3], nn_,
                                                            planet_turn(nn_, 40, 70)[1])),
                T.ink(_mat("steel"), 5))
        assert render({"backdrop": dict(bd, phase=127), "navx": {}}, g).buf == full.buf
        for _ in range(100):
            ln = [rnd_.randrange(g["w"]), rnd_.randrange(g["h"])]
            ln += [ln[0] + rnd_.randint(-STREAK_LMAX, STREAK_LMAX), ln[1] + rnd_.randint(-STREAK_LMAX, STREAK_LMAX)]
        for ship in SHEET_SHIPS:
            for grow in (8, 12):
                for off in ((0, 0), (200, 60), (-250, -90)):
                    o = dict(ship_scene(ship, 300, SHEET_POSES[1], 0, off)["objects"][0], big=True, grow=grow)
                    t = mesh_transform(dict(o, light=DEFAULT_LIGHT), g)
                    if t is None:
                        continue
                    fr = Frame(g)
                    draw_mesh(fr, t)
                    bx = mesh_box(t, g)
                    for row, x0, x1, _ in fr.spans:
                        assert bx[0] * fr.ppb <= x0 and x1 <= bx[2] * fr.ppb and bx[1] <= row < bx[3], (ship, ad)
                    nn += 1
        ppb = fr.ppb
        sub = [2, 8, 96 // ppb, 64]
        sc = dict(ship_scene("station", 300, SHEET_POSES[0]), navx={"sub": sub})
        a = render(sc, g)
        for y in range(g["h"]):
            for x in range(g["w"]):
                inside = sub[1] <= y < sub[1] + sub[3] and sub[0] * ppb <= x < (sub[0] + sub[2]) * ppb
                assert a.pixel(x, y) == (a.inner.pixel(x - sub[0] * ppb, y - sub[1]) if inside else 0)
        sc = dict(sc, navx={"markers": [[5, 6, 4, 1, 80, 3], [-5, 9, 6, 2, 81, 0]], "streak": True, "sub": sub})
        pk = pack_scene(sc) + bytes(K_["RRSNX"] - K_["RRSC_XEND"]) + pack_navx(sc)
        assert unpack_scene(pk)[0]["navx"] == {"markers": sc["navx"]["markers"], "streak": True, "sub": sub}
    # 9. THE DEBRIS FIELD (12.10.7): the points are inside the disc, none
    # alike, their classes where the table says, and are R3D's own table,
    # as are the plates' masks; every piece is one card byte near the
    # field's radii; the records stop at DK_MAX; the packet round trips
    assert len(set(FIELD_PTS)) == 32
    for t, (a, b_) in enumerate(FIELD_PTS):
        assert (2 * (a & 15) + 1) ** 2 + (2 * (b_ & 15) + 1) ** 2 <= 1024 \
            and b_ & 0x50 == 0x10 and bool(a & 0x20) == bool(t & 2)
        assert bool(b_ & 0x20) == (t in FIELD_PLATES_AT) and bool(a & 0x10) == (t in FIELD_EMBERS_AT)
        assert not ((b_ & 0x20 or a & 0x10) and a & 0x40) and not (b_ & 0x20 and a & 0x10)
    for st in range(0, 16, 2):
        assert sum(st <= t < st + 16 for t in FIELD_PLATES_AT) == 3
        assert sum(st <= t < st + 6 for t in FIELD_PLATES_AT) >= 1
    asm = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "regulus",
                            "rr3d.asm")).read()

    def asm_bytes(label):
        tb = asm[asm.index(label):]
        tb = tb[:tb.index("\n\n")]
        return [int(v.strip().rstrip("h"), 16) for ln in tb.split("\n")
                if " db " in ln for v in ln.split(";")[0].split("db", 1)[1].split(",")]
    assert asm_bytes("r3_fpts:") == [c for p_ in FIELD_POLAR for c in p_], "rr3d.asm r3_fpts is not FIELD_POLAR"
    # (REGULUS-SPEC 11.4.1: R3D MAKES r3_fcos from its sine at its first INIT -
    # rrtables.guest_tables's step, held to FIELD_COS here and by t_regulus_r3tab)
    assert FIELD_COS == [(T.SIN[(k + 64) & 255] * 127 + 8192) >> 14 for k in range(256)], \
        "FIELD_COS is not R3D's (SIN[k + 64] * 127 + 8192) >> 14"
    assert T.guest_tables()[3] == FIELD_COS, "rrtables.guest_tables' r3_fcos is not FIELD_COS"
    assert asm_bytes("r3_tnf:") == TURN_F and asm_bytes("r3_tng:") == TURN_G, \
        "rr3d.asm r3_tnf / r3_tng are not TURN_F / TURN_G"
    for seed in (0, 0x8000, 0x100, 0x8104):  # upright, the polar points are the bins to a
        for j in range(16):                 # pixel or two; a quarter turn is a quarter turn
            fd = [200, 100, 100, 100, seed, 16, 0, 0, 0, 255]
            _, x, y = field_xy(fd, j)
            ex, ey = FIELD_PTS[(seed & 7) * 2 + j]
            ex ^= (seed >> 8) & 0x80
            ey ^= (seed >> 1) & 0x80
            d = field_scale(100)
            assert abs(x - (200 - d[ex & 15] if ex & 0x80 else 200 + d[ex & 15])) <= 2
            assert abs(y - (100 - d[ey & 15] if ey & 0x80 else 100 + d[ey & 15])) <= 2
            _, x1, y1 = field_xy(fd + [64], j)    # the view's up turned to its left: (dx, dy) ->
            assert abs((x1 - 200) - (y - 100)) <= 2 and abs((y1 - 100) + (x - 200)) <= 2   # (dy, -dx)
    for fmt in ("1bpp", "2bpp", "planar16"):
        assert asm_bytes("; field_plate_masks %s\n" % fmt) == [m for s in field_plate_masks(fmt)
                                                              for r in s for m in r], \
            "rr3d.asm's plate masks (%s) are not field_plate_masks" % fmt
    nf = 0
    for ad in T.ADAPTERS:
        g = T.ADAPTERS[ad]
        ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
        plr = len(field_plates(g["fmt"])[0])
        for fd in ([128, 64, 60, 50, 0x1234, 16, 77, 4 * 8 + 4, 2 * 8 + 7, 4 * 8 + 2, 0],
                   [3, 120, 127, 127, 0, 32, 255, 1, 2, 255, 37], [g["w"] - 2, g["h"] - 2, 9, 7, 99, 7, 3, 9, 9, 3, 200],
                   [100, 50, 20, 17, 0xC105, 16, 200, 3 * 8, 4, 255, 128]):
            ps = field_pieces(fd, g)
            assert len(ps) <= DK_MAX
            for px, y, _ in ps:
                assert px and 0 <= px[0] and px[-1] < g["w"] and px[-1] // ppb == px[0] // ppb, (ad, fd)
                assert abs(px[0] - fd[0]) <= fd[2] + ppb and 0 <= y < g["h"] \
                    and abs(y - fd[1]) <= fd[3] + plr, (ad, fd)
                nf += 1
            assert len(field_pieces(fd, g, 5)) <= 5
            sc = {"objects": [], "light": DEFAULT_LIGHT, "fields": [fd, fd],
                  "dust": [[k * 64, k * 32, k & 7] for k in range(16)], "dseed": 7}
            fr = render(advance(sc, g), g)
            assert len(fr.dustdots) <= DK_MAX
            assert unpack_scene(pack_scene(sc))[0]["fields"] == [fd, fd]
    # a model is seen along its eye line (11.3.4); the view's axis is the
    # red arm
    nm, _, _ = models_hold()
    try:
        models_hold(red=True)
    except AssertionError:
        pass
    else:
        raise AssertionError("models_hold cannot fail: the view's axis passed it")
    n += nm
    print("rrrender: selfcheck ok (%d model renders, %d boxes proved, %d clamp-free, "
          "%d PERSP passages, %d line/disc boxes, %d NAV extension cases, %d field pieces, "
          "%.1fs)" % (n, nb, nc, np_, nl, nn, nf, time.time() - t0))


def models_hold(red=False, quiet=True):
    """A MODEL IS SEEN ALONG ITS EYE LINE (11.3.4, 2026-12-07): ships pitched
    and rolled against the world, a station at 150 m (the bump), 1 km and
    3 km and a gunship at 250 m, 750 m and 2.5 km on the nose, fixed in the
    world, then the view yawed and pitched by the ship's own axes through
    the whole view (the model crosses it): its drawn vertices, fitted to
    the centred drawing by a turn, a scale and a shift, are the centred
    drawing - turned in the plane by no more than the turn's own holonomy
    (a yaw then a pitch IS a small roll about the eye line, 0.6 |yaw x
    pitch|) and TOL degrees, with no depth turn (the fit's residual under
    RES pixels, rms) - and a ROLL turns it one for one. red: the view's axis
    (TURN off), which must fail. -> (views, worst turn, worst residual)."""
    global TURN
    TOL, RES = 2.5, 2.0                 # the pixels' own (an exact turn: 2.2, 0.94)

    def un(v):
        n = math.sqrt(sum(k * k for k in v))
        return [k / n for k in v]

    def rot(a, b, t):
        cs, sn = math.cos(math.radians(t)), math.sin(math.radians(t))
        return ([cs * a[k] + sn * b[k] for k in range(3)],
                [cs * b[k] - sn * a[k] for k in range(3)])

    def dev(a, b):
        return abs((a - b + 180) % 360 - 180)

    def fit(A, B):                      # B ~ s R(t) A + shift: (t degrees, rms px)
        ax = sum(a[0] for a in A) / len(A)
        ay = sum(a[1] for a in A) / len(A)
        bx = sum(b[0] for b in B) / len(B)
        by = sum(b[1] for b in B) / len(B)
        A = [(a[0] - ax, a[1] - ay) for a in A]
        B = [(b[0] - bx, b[1] - by) for b in B]
        c = sum(a[0] * b[0] + a[1] * b[1] for a, b in zip(A, B))
        d = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(A, B))
        t = math.atan2(d, c)
        sc = math.hypot(c, d) / max(1e-9, sum(a[0] ** 2 + a[1] ** 2 for a in A))
        cs, sn = math.cos(t) * sc, math.sin(t) * sc
        e = sum((cs * a[0] - sn * a[1] - b[0]) ** 2 + (sn * a[0] + cs * a[1] - b[1]) ** 2
                for a, b in zip(A, B))
        return math.degrees(t), math.sqrt(e / len(A))
    keep = TURN
    TURN = not red
    try:
        n, worst, wres = 0, -99.0, 0.0
        for ad in ("cga", "herc"):
            g = T.ADAPTERS[ad]
            hx = math.degrees(math.atan2(g["w"] / 2 - 12, g["fx16"] / 16.0))
            hy = math.degrees(math.atan2(g["h"] / 2 - 12, g["fy16"] / 16.0))
            for mdl, rngs in (("station", (300, 2000, 6000)), ("gunship", (500, 1500, 5000))):
                for fwd in ([0.3, 0.9, 0.4], [-0.5, 0.6, -0.6], [0.1, 0.2, 1.0]):
                    z = un(fwd)
                    up = [0.0, 0.0, 1.0] if abs(z[2]) < 0.9 else [1.0, 0.0, 0.0]
                    x0 = un([z[1] * up[2] - z[2] * up[1], z[2] * up[0] - z[0] * up[2],
                             z[0] * up[1] - z[1] * up[0]])
                    y0 = [x0[1] * z[2] - x0[2] * z[1], x0[2] * z[0] - x0[0] * z[2],
                          x0[0] * z[1] - x0[1] * z[0]]
                    A0 = un([0.6, 0.3, -0.2])           # the model's axes, in the world
                    A1 = un([A0[1] * 0.1 - A0[2] * 1.0, A0[2] * 0.7 - A0[0] * 0.1,
                             A0[0] * 1.0 - A0[1] * 0.7])
                    A2 = [A0[1] * A1[2] - A0[2] * A1[1], A0[2] * A1[0] - A0[0] * A1[2],
                          A0[0] * A1[1] - A0[1] * A1[0]]
                    for rng in rngs:
                        P = [rng * k for k in z]

                        def draw(roll, yaw, pitch):
                            x, y = rot(x0, y0, roll)
                            x, zz = rot(x, z, yaw)
                            y, zz = rot(y, zz, pitch)

                            def view(v):        # view space: x right, y DOWN, z ahead
                                return [sum(v[k] * x[k] for k in range(3)),
                                        -sum(v[k] * y[k] for k in range(3)),
                                        sum(v[k] * zz[k] for k in range(3))]
                            obj = {"model": mdl, "level": 0, "range": rng,
                                   "centre": [int(round(k)) for k in view(P)],
                                   "basis": [[int(round(16384 * k)) for k in view(a)]
                                             for a in (A0, A1, A2)]}
                            t = mesh_transform(obj, g)
                            if t is None:
                                return None
                            return [(v[0] / 16.0, v[2] * g["fx16"] / float(g["fy16"]))
                                    for v in t["sv"]]     # (square: x's pixels)
                        d0 = draw(0, 0, 0)
                        sgn = None
                        for roll in (0, 35, -70, 150):
                            dr = draw(roll, 0, 0)
                            a, _ = fit(d0, dr)
                            if roll:
                                if sgn is None:
                                    sgn = 1 if dev(a, roll) < dev(a, -roll) else -1
                                if not quiet and dev(a, sgn * roll) > TOL:
                                    print('  roll', ad, mdl, rng, roll, round(a, 2))
                                assert not quiet or dev(a, sgn * roll) <= TOL, (
                                    'a roll did not turn the model one for one', ad, mdl, rng, roll, a)
                            for yaw in range(-36, 37, 4):
                                for pitch in range(-24, 25, 4):
                                    if abs(yaw) > hx or abs(pitch) > hy:
                                        continue
                                    dv = draw(roll, yaw, pitch)
                                    if dv is None:
                                        continue
                                    hol = 0.6 * math.degrees(math.radians(abs(yaw)) *
                                                             math.radians(abs(pitch)))
                                    a, res = fit(dr, dv)
                                    e = dev(a, 0) - hol
                                    worst, wres = max(worst, e), max(wres, res)
                                    if not quiet and (e > TOL or res > RES):
                                        print('  past', ad, mdl, rng, fwd, roll, yaw, pitch,
                                              round(e, 2), round(res, 2))
                                    if quiet:
                                        assert e <= TOL and res <= RES, (
                                            'the model turned with the view', ad, mdl, rng, fwd,
                                            roll, yaw, pitch, round(e, 2), round(res, 2))
                                    n += 1
        if not quiet:
            print("models_hold: %d views, worst turn %.2f degrees past the holonomy, worst "
                  "residual %.2f px" % (n, worst, wres))
        return n, worst, wres
    finally:
        TURN = keep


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
