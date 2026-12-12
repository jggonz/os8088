#!/usr/bin/env python3
"""rrtables.py - Regulus Run's shared tables (REGULUS-PLAN 3, COMBAT-PLAN 3-5).

    python3 tools/rrtables.py --selfcheck
    python3 tools/rrtables.py --emit DIR        # NASM .inc files for R3D/VID/FLT
    python3 tools/rrtables.py --dump            # human-readable summary

Standard library only. THIS FILE IS NORMATIVE: the assembly copies the
tables it emits byte for byte (SIN, RECIP and RANGE as RECIPES R3D makes
the tables from at its first INIT, held here to the tables: guest_tables,
REGULUS-SPEC 11.4.1), and tools/rrrender.py / tools/rrsim.py import
them. Every table is generated here once; a rule the guest must COMPUTE (not
look up) is written beside the function that computes it, with its rounding.

Units used everywhere (the specification)
-----------------------------------------
  range r        unsigned 16-bit, HALF-METRES. 150 m = 300, 12 km = 24000.
  tangent        "normalised view units": tan(angle off the view axis) x 4096
                 (4.12 fixed point). Adapter independent; the simulation
                 works only in these.
  s2.14          signed unit-vector components x 16384 (basis, light).
  scale S        RANGE table entry: tangent per lattice unit x 2^19 (u16).
  fx16, fy16     focal length in 1/16 pixel per tangent unit (u16).
  F7             focal length x 128 = fx16 << 3 (u16, must stay < 65536).
  P              pixels-per-lattice-unit in 1/1024 px = hi16(S * F7), MUL
                 (unsigned 16x16, high word = floor(S*F7 / 65536)). The
                 tables assert P < 32768, so P is a legal IMUL operand.

View space is x right, y DOWN, z forward (right-handed); the eye looks along
+z. Model space has the same axes, the nose on +z (rrmodel.py).
"""
import argparse
import math
import os
import sys

# =====================================================================
# Tunables - the levers of COMBAT-PLAN 2 and 5. Change here, nowhere else.
# =====================================================================

# The size curve: the REF_LATTICE ship's length as a fraction of the view
# HEIGHT at the three ranges that define it (COMBAT-PLAN 5.2). The owner's
# third tuning (2026-12-05, after the first flights: fights sit at 200-800 m,
# and the second curve was nearly flat there): four anchors, a third of the
# view at 1 km, and 12 km is an approach rather than a fight.
CEIL_FRAC = 1.0 / 2     # at R_BUMP (150 m): the largest a ship is ever drawn
CLOSE_FRAC = 1.0 / 3    # at R_CLOSE (1 km)
FIGHT_FRAC = 1.0 / 4    # at R_FIGHT (2.5 km)
FLOOR_FRAC = 1.0 / 8    # at R_STRETCH (12 km) and beyond: the definition floor

TAN_V = 0.40            # vertical half-angle of every view, as a tangent
R_BUMP = 300            # 150 m: nothing is nearer (half-metres)
R_CLOSE = 2000          # 1 km: where nearly every fight is inside
R_FIGHT = 5000          # 2.5 km: end of the fight band
R_STRETCH = 24000       # 12 km: the definition floor is reached here
REF_LATTICE = 30        # the reference ship length in lattice units (-15..15)
FIGHT_SHIFT = 3         # fight-band step: 8 half-metres (4 m)
STRETCH_SHIFT = 8       # stretch-band step: 256 half-metres (128 m)

# Level of detail by apparent size: the ship's REF_LATTICE length in pixels
# of view height (fy). A LOCKED target never drops below mid (COMBAT-PLAN 5.2).
LOD_NEAR_MIN_FRAC = 0.12   # near while the reference length >= 12% of view height
LOD_MID_MIN_FRAC = 0.05    # mid while >= 5%, far below

# Shading: d = shade normal (length ~15) . light-in-object-space (length 128),
# so d is in about [-1920, 1920]; idx = clamp((d + 2048) >> 6, 0, 63) and the
# shade is SHADE_RAMP[idx]. Half-Lambert so every face of a lit ship differs.
SHADE_AMBIENT = 0.10
SHADE_GAMMA = 1.0

HERC_GAMMA = 1.0        # Hercules dither level = HERC_Q * round(16/HERC_Q * lum ** HERC_GAMMA)
HERC_Q = 4              # levels in quarters: 0, 25, 50, 75, 100% - clean at small sizes
CGA_LEVELS = (0, 4, 8, 12, 16)   # dither levels a CGA ink may use (of 16)

RECIP_MAX = 256         # no edge is taller (rrrender selfcheck proves it per model)
# Dust (rrrender.advance, COMBAT-PLAN 4.12): tuned by eye in flight
DUST_LAYK = [40, 52, 68, 88, 112, 144, 184, 240]   # forward gain by layer (far .. near):
#   a packet that flew `move` half-metres pushes a layer-L particle out by
#   move * LAYK[L] / 65536 of its distance from the centre; a fighter cruises
#   at 10-30 half-metres a frame (rrsim pspeed * ticks >> 8)
DUST_TURN_MAX = 2048                         # |angle| a packet: 1/32 turn
DUST_CEN = 256                               # 4 px: converging dust respawns
DUST_SEED0 = 0xACE1
DX16_MAX = 4096         # |dx16| of an edge is below this (8 dx16 is an IMUL operand)

# =====================================================================
# Fixed-point helpers (the host side's own; the guest copies tables)
# =====================================================================


def rnd(x):
    """Round half away from zero (host table generation only)."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def hi16(a, b):
    """High word of a 16x16 product, as DX after IMUL/MUL: floor(a*b/65536)."""
    return (a * b) >> 16


def idiv_trunc(a, b):
    """8086 IDIV: quotient truncated toward zero."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


# =====================================================================
# Sine: SIN[i] = sin(2*pi*i/256) in s2.14; cos(i) = SIN[(i + 64) & 255]
# =====================================================================

SIN = [rnd(16384 * math.sin(2 * math.pi * i / 256)) for i in range(256)]


def sin8(i):
    return SIN[i & 255]


def cos8(i):
    return SIN[(i + 64) & 255]


# =====================================================================
# Edge reciprocals: RECIP[dy] = round(32768 / dy) for 2 <= dy <= RECIP_MAX;
# RECIP[0] = RECIP[1] = 0 (a one-row edge never steps). A legal IMUL operand
# (RECIP[2] = 16384): the slope is one signed multiply (rrrender edge_slope).
# =====================================================================

RECIP = [0, 0] + [rnd(32768 / dy) for dy in range(2, RECIP_MAX + 1)]

# =====================================================================
# Range -> scale (COMBAT-PLAN 5). Two zones, one lookup:
#
#   if r < R_BUMP:  r = R_BUMP
#   if r < R_FIGHT: i = (r - R_BUMP) >> FIGHT_SHIFT
#   else:           i = N_FIGHT + min((r - R_FIGHT) >> STRETCH_SHIFT, N_STRETCH)
#   S = RANGE[i]
#
# The curve (apparent REF_LATTICE length as a fraction of view height) is one
# smooth monotone function of r through SIZE_ANCHORS, evaluated at each
# step's midpoint; beyond R_STRETCH it is FLOOR_FRAC, and the last entry
# (index N_FIGHT + N_STRETCH) IS it.
# =====================================================================

FIGHT_STEP = 1 << FIGHT_SHIFT
STRETCH_STEP = 1 << STRETCH_SHIFT
N_FIGHT = -(-(R_FIGHT - R_BUMP) // FIGHT_STEP)
N_STRETCH = -(-(R_STRETCH - R_FIGHT) // STRETCH_STEP)
VIEW_TAN_H = 2 * TAN_V                      # view height in tangent units


def _bisect(fn, lo, hi):
    """The root of a monotone fn on [lo, hi] (deterministic: 200 halvings)."""
    flo = fn(lo)
    for _ in range(200):
        mid = (lo + hi) / 2
        if (fn(mid) > 0) == (flo > 0):
            lo, flo = mid, fn(mid)
        else:
            hi = mid
    return (lo + hi) / 2


SIZE_ANCHORS = ((R_BUMP, CEIL_FRAC), (R_CLOSE, CLOSE_FRAC),
                (R_FIGHT, FIGHT_FRAC), (R_STRETCH, FLOOR_FRAC))


def _pchip(xs, ys):
    """Monotone cubic (Fritsch-Carlson) through the points: no overshoot, no
    kink at an anchor."""
    n = len(xs)
    h = [xs[k + 1] - xs[k] for k in range(n - 1)]
    d = [(ys[k + 1] - ys[k]) / h[k] for k in range(n - 1)]
    m = [d[0]] + [0.0 if d[k - 1] * d[k] <= 0 else
                  3 * (h[k - 1] + h[k]) / ((2 * h[k] + h[k - 1]) / d[k - 1]
                                           + (h[k] + 2 * h[k - 1]) / d[k])
                  for k in range(1, n - 1)] + [d[-1]]

    def f(x):
        k = max(0, min(n - 2, sum(1 for v in xs[1:-1] if x >= v)))
        t = (x - xs[k]) / h[k]
        return ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[k]
                + (t ** 3 - 2 * t ** 2 + t) * h[k] * m[k]
                + (-2 * t ** 3 + 3 * t ** 2) * ys[k + 1]
                + (t ** 3 - t ** 2) * h[k] * m[k + 1])
    return f


_size_ll = _pchip([math.log(r) for r, _ in SIZE_ANCHORS],
                  [math.log(f) for _, f in SIZE_ANCHORS])


def size_frac(r):
    """Apparent REF_LATTICE length as a fraction of view height (float model):
    a monotone cubic through SIZE_ANCHORS in log range and log size."""
    r = max(r, R_BUMP)
    if r >= R_STRETCH:
        return FLOOR_FRAC
    return math.exp(_size_ll(math.log(r)))


def _scale_of_frac(f):
    return rnd(f * VIEW_TAN_H / REF_LATTICE * (1 << 19))


RANGE = ([_scale_of_frac(size_frac(R_BUMP + i * FIGHT_STEP + FIGHT_STEP / 2))
          for i in range(N_FIGHT)]
         + [_scale_of_frac(size_frac(R_FIGHT + j * STRETCH_STEP + STRETCH_STEP / 2))
            for j in range(N_STRETCH)]
         + [_scale_of_frac(FLOOR_FRAC)])


def range_index(r):
    r = max(int(r), R_BUMP)
    if r < R_FIGHT:
        return (r - R_BUMP) >> FIGHT_SHIFT
    return N_FIGHT + min((r - R_FIGHT) >> STRETCH_SHIFT, N_STRETCH)


def scale_for_range(r):
    return RANGE[range_index(r)]


def apparent_radius(r, rlat):
    """The simulation's apparent radius of an object of lattice radius rlat,
    in tangent units (4.12): (S * rlat) >> 7. What you see is what you hit."""
    return (scale_for_range(r) * rlat) >> 7


def lod_for(S, fy16, locked=False):
    """0 near, 1 mid, 2 far, by the reference length's share of view height.
    Compared in integers: len_px16 = (S * REF_LATTICE * fy16) >> 19 against
    view_h16 * frac (precomputed per adapter as LOD thresholds)."""
    h_tan = S * REF_LATTICE / (1 << 19)
    frac = h_tan / VIEW_TAN_H
    lev = 0 if frac >= LOD_NEAR_MIN_FRAC else 1 if frac >= LOD_MID_MIN_FRAC else 2
    return min(lev, 1) if locked else lev


# =====================================================================
# Discs (rrrender.disc_verts): a disc is drawn as a regular N-gon through the
# mesh rasteriser, N by its radius in ROWS: DISC_N(ry). DISC_SIN8[N][i], i =
# 0..N/4, is round(256 sin(2 pi i / N)) - a quarter turn, the other three
# are its mirrors (the cosine is the same table read backward).
# =====================================================================

DISC_NS = (8, 12, 16)                   # by ry: < 10, < 24, else (an edge is a
DISC_NRY = (10, 24)                     # segment of R3D's walk: ~1,000 cycles)


# THE FACET OPTION (REGULUS-SPEC 5.3, RRO_FACET; the packet's RRSF_FACET): a
# backdrop kind that opts in (rrrender.FACET_KINDS, R3D's r3_fckind - a
# nebula's blobs) is drawn with these limits instead - fewer sides, an edge a
# segment of R3D's walk (~1,000 cycles). Not a planet's: it did not look right
# there (the owner, 2026-12-07). Each under 128: R3D patches a byte immediate.
DISC_NRY_FACET = (24, 48)


def DISC_N(ry, facet=False):
    for n, lim in zip(DISC_NS, DISC_NRY_FACET if facet else DISC_NRY):
        if ry < lim:
            return n
    return DISC_NS[-1]


DISC_SIN8 = {n: [rnd(256 * math.sin(2 * math.pi * i / n)) for i in range(n // 4 + 1)]
             for n in DISC_NS}

# A PLANET's N-gon is TURNED so that a vertex points at its light
# (rrrender.planet_verts, REGULUS-SPEC 17.9): its vertices at 2 pi (k + d /
# DISC_Q) / N, d 0..DISC_Q - 1 - a sixteenth of a vertex's step, 2.8 degrees
# at N = 8, 1.4 at N = 16. DISC_SINQ[N][j], j = 0..N DISC_Q / 4, is round(256
# sin(2 pi j / (N DISC_Q))): DISC_SIN8 is every DISC_Q-th entry of it. The
# light's angle is DISC_ANG's: an octant and DISC_ATAN, round(atan(q / 64)
# 128 / pi), q = 0..64 - 0..255 a turn.
DISC_Q = 16
DISC_SINQ = {n: [rnd(256 * math.sin(2 * math.pi * j / (n * DISC_Q))) for j in range(n * DISC_Q // 4 + 1)]
             for n in DISC_NS}
DISC_ATAN = [rnd(math.atan(q / 64) * 128 / math.pi) for q in range(65)]


def disc_ang(s, c):
    """The angle, 0..255 a turn, whose sine is s's way and cosine c's: the
    smaller of |s|, |c| over the larger, << 6, ROUNDED (+ the larger >> 1,
    one DIV - floored, the s.7 vector's own jitter and the floor's together
    stepped the turn two sub-steps in one frame at 2.5 degrees a frame),
    DISC_ATAN, then the octant and the quadrant; 0 for (0, 0)."""
    a_s, a_c = abs(s), abs(c)
    if a_s <= a_c:
        a = DISC_ATAN[((a_s << 6) + (a_c >> 1)) // a_c] if a_c else 0
    else:
        a = 64 - DISC_ATAN[((a_c << 6) + (a_s >> 1)) // a_s]
    if c < 0:
        a = 128 - a
    if s < 0:
        a = -a
    return a & 255


# =====================================================================
# Shade ramp
# =====================================================================


def _shade_ramp():
    out = []
    for idx in range(64):
        d = idx * 64 + 32 - 2048
        c = max(-1.0, min(1.0, d / 1920.0))
        i = ((c + 1) / 2) ** SHADE_GAMMA
        i = SHADE_AMBIENT + (1 - SHADE_AMBIENT) * i
        out.append(max(0, min(7, int(i * 8))))
    return out


SHADE_RAMP = _shade_ramp()


def shade_of(d):
    return SHADE_RAMP[max(0, min(63, (d + 2048) >> 6))]


# =====================================================================
# Regulus-16: the palette of roles. VGA DAC 6-bit RGB. A role's INDEX is the
# pixel value in mode 0Dh: black is 0 and white 15, so a plain byte written to
# all four planes (the graphics controller at rest, REGULUS-SPEC 8.3) is white.
# =====================================================================

ROLES = [
    ("black",       (0, 0, 0)),
    ("grey1",       (17, 18, 21)),
    ("grey2",       (31, 32, 35)),
    ("grey3",       (46, 47, 49)),
    ("violet2",     (45, 26, 60)),
    ("steel1",      (10, 18, 33)),
    ("steel2",      (24, 37, 56)),
    ("red1",        (36, 5, 5)),
    ("red2",        (60, 14, 10)),
    ("orange",      (63, 36, 6)),
    ("yellow",      (63, 60, 22)),
    ("green1",      (5, 28, 9)),
    ("green2",      (20, 57, 22)),
    ("cyan",        (18, 56, 62)),
    ("violet1",     (24, 9, 36)),
    ("white",       (63, 63, 63)),      # 15: a byte written to all four planes
]
ROLE = {n: i for i, (n, _) in enumerate(ROLES)}
DAC = [rgb for _, rgb in ROLES]

# The fixed 16 of an EGA in a 200-line mode (and the CGA's RGBI), 6-bit.
RGBI = [(0, 0, 0), (0, 0, 42), (0, 42, 0), (0, 42, 42), (42, 0, 0), (42, 0, 42),
        (42, 21, 0), (42, 42, 42), (21, 21, 21), (21, 21, 63), (21, 63, 21),
        (21, 63, 63), (63, 21, 21), (63, 21, 63), (63, 63, 21), (63, 63, 63)]


def _nearest_rgbi(rgb):
    best = None
    for i, c in enumerate(RGBI):
        d = (2 * (rgb[0] - c[0]) ** 2 + 4 * (rgb[1] - c[1]) ** 2 + (rgb[2] - c[2]) ** 2)
        if best is None or d < best[0]:
            best = (d, i)
    return best[1]


EGA_INDEX = [_nearest_rgbi(rgb) for rgb in DAC]
# EGA 200-line attribute palette register value: bit4 = I, bit2 = R, bit1 = G, bit0 = B
EGA_PALREG = [((i >> 3) << 4) | (((i >> 2) & 1) << 2) | (((i >> 1) & 1) << 1) | (i & 1)
              for i in EGA_INDEX]

# CGA mode 4, palette 1 high intensity (BIOS colour select 30h): 8-bit RGB
CGA_RGB = [(0, 0, 0), (85, 255, 255), (255, 85, 255), (255, 255, 255)]


def lum6(rgb):
    return (0.30 * rgb[0] + 0.59 * rgb[1] + 0.11 * rgb[2]) / 63.0


# =====================================================================
# Materials: a face carries one; the frame gives it a shade 0..7.
# RAMP[m][s] is the Regulus-16 role drawn for material m at shade s.
# =====================================================================

MATERIALS = [
    # name      shade 0 .. 7
    ("hull",    "grey1 grey2 grey2 grey2 grey3 grey3 white white"),
    ("dark",    "black grey1 grey1 grey1 grey2 grey2 grey2 grey3"),
    ("steel",   "steel1 steel1 steel1 steel2 steel2 steel2 grey3 grey3"),
    ("red",     "red1 red1 red1 red2 red2 red2 red2 red2"),
    ("glow",    "orange orange yellow yellow yellow yellow white white"),
    ("glass",   "steel1 steel2 steel2 cyan cyan cyan white white"),
    ("green",   "green1 green1 green1 green2 green2 green2 green2 white"),
    ("violet",  "violet1 violet1 violet1 violet2 violet2 violet2 violet2 white"),
    ("sun",     "orange yellow yellow yellow white white white white"),
    ("night",   "black black black grey1 grey1 steel1 steel1 steel1"),
    ("beam",    "cyan cyan cyan cyan cyan cyan white white"),
    ("dust",    "grey1 grey1 grey2 grey2 grey3 grey3 white white"),
]
MAT = {n: i for i, (n, _) in enumerate(MATERIALS)}
NMAT = len(MATERIALS)
RAMP = [[ROLE[w] for w in s.split()] for _, s in MATERIALS]

BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def _herc_level(role):
    return HERC_Q * rnd(16 / HERC_Q * lum6(DAC[role]) ** HERC_GAMMA)


def _herc_pattern(level):
    out = []
    for r in range(4):
        b = 0
        for x in range(8):
            if BAYER4[r][x & 3] < level:
                b |= 0x80 >> x
        out.append(b)
    return out


def _cga_choice(role):
    """(c0, c1, level): the CGA two-colour dither nearest the role's colour.
    Distance: 6*dLum^2 + dR^2 + dG^2 + dB^2 on 0..1 floats; ties -> lowest
    (error, c0, c1, level) tuple."""
    t = [v / 63.0 for v in DAC[role]]
    tl = 0.30 * t[0] + 0.59 * t[1] + 0.11 * t[2]
    best = None
    for c0 in range(4):
        for c1 in range(c0, 4):
            for lev in CGA_LEVELS:
                if c0 == c1 and lev:
                    continue
                m = [(CGA_RGB[c0][k] * (16 - lev) + CGA_RGB[c1][k] * lev) / 16 / 255 for k in range(3)]
                ml = 0.30 * m[0] + 0.59 * m[1] + 0.11 * m[2]
                e = 6 * (ml - tl) ** 2 + sum((m[k] - t[k]) ** 2 for k in range(3))
                key = (round(e, 9), c0, c1, lev)
                if best is None or key < best:
                    best = key
    return best[1], best[2], best[3]


def _cga_pattern(c0, c1, level):
    out = []
    for r in range(4):
        b = 0
        for x in range(4):
            c = c1 if BAYER4[r][x] < level else c0
            b |= c << (6 - 2 * x)
        out.append(b)
    return out


# CGA reductions pinned by hand where the nearest-colour search loses a
# material's identity (it maps every dark role to a black/white dither, so red,
# steel and grey would all read the same). Unpinned roles take the search.
CGA_PIN = {
    "grey1":   (0, 3, 8),
    "grey2":   (0, 3, 12),
    "grey3":   (3, 3, 0),
    "white":   (3, 3, 0),
    "steel1":  (0, 1, 8),
    "steel2":  (0, 1, 12),
    "red1":    (0, 2, 8),
    "red2":    (2, 2, 0),
    "orange":  (2, 3, 8),
    "yellow":  (2, 3, 12),
    "green1":  (0, 1, 4),
    "green2":  (0, 1, 8),
    "cyan":    (1, 3, 8),
    "violet1": (0, 2, 4),
    "violet2": (1, 2, 8),
}

HERC_LEVEL = [_herc_level(i) for i in range(16)]

# Hercules has one colour, so a material whose identity is its HUE gets a
# TEXTURE instead of an ordered dither. Engines ("glow") are orange and yellow,
# which round to 75-100% - as bright as a lit nose - and a ship's facing then
# does not read. As horizontal scanlines (the dither level's share of the four
# rows, at least one and at most two) the engines are a grille no hull face
# can be. Patterns by row & 3.
HERC_TEXTURE = {"glow": lambda level: [0xFF, 0x00, 0xFF if level >= 8 else 0x00, 0x00]}
CGA_CHOICE = [CGA_PIN.get(ROLES[i][0]) or _cga_choice(i) for i in range(16)]

# Ink tables, indexed by ink = material * 8 + shade.
INK_P16 = [RAMP[m][s] for m in range(NMAT) for s in range(8)]                  # 1 byte
INK_HERC = [(HERC_TEXTURE[MATERIALS[m][0]] if MATERIALS[m][0] in HERC_TEXTURE else _herc_pattern)
            (HERC_LEVEL[RAMP[m][s]]) for m in range(NMAT) for s in range(8)]             # 4 bytes
INK_CGA = [_cga_pattern(*CGA_CHOICE[RAMP[m][s]]) for m in range(NMAT) for s in range(8)]  # 4 bytes


# Dot colours: what a POINT or a LINE writes (a dithered ink would break a
# one-pixel line into dots). 1bpp: 1 if the ink's dither level > 0. 2bpp: the
# dither's second colour if its level > 0, else its first. planar16: the role.
DOT_HERC = [1 if HERC_LEVEL[RAMP[m][s]] > 0 else 0 for m in range(NMAT) for s in range(8)]
DOT_CGA = [(lambda c: c[1] if c[2] else c[0])(CGA_CHOICE[RAMP[m][s]])
           for m in range(NMAT) for s in range(8)]


def ink(mat, shade):
    return mat * 8 + shade


# THE GUNS' TRACER INK (REGULUS-SPEC 12.7.10.3, the owner 2026-12-08: "Cyan
# plus streak on CGA"): beam, shade 1 - cyan on mode 0Dh and lit on Hercules
# like shade 0, the beams' - whose CGA dot is pinned to the pure CYAN (1)
# where the cyan role's dither would give a line white. No line, mark or
# field used shade 1 before (the beams and NAV's marks are shade 0, the
# galaxy's lanes 2), and a FACE fills through INK_CGA, not this table
INK_TRACER = ink(MAT["beam"], 1)
DOT_CGA[INK_TRACER] = 1


# =====================================================================
# Adapter geometry records (COMBAT-PLAN 3.1). Data, not code: D3 tunes them.
# =====================================================================

def _geom(name, fmt, screen, view, origin, aspect, png_scale):
    w, h = view
    fy = (h / 2) / TAN_V
    fx = fy / aspect                       # aspect = pixel width / height
    fx16, fy16 = rnd(fx * 16), rnd(fy * 16)
    bpp = {"1bpp": 1, "2bpp": 2, "planar16": 4}[fmt]
    # planar16 draws on the CARD (REGULUS-SPEC 8.3): its stride is the card's
    stride = w * bpp // 8 if fmt != "planar16" else screen[0] // 8
    return dict(name=name, fmt=fmt, screen=screen, w=w, h=h, origin=origin,
                stride=stride, fx16=fx16, fy16=fy16, F7x=fx16 << 3, F7y=fy16 << 3,
                aspect=aspect, png_scale=png_scale)


ADAPTERS = {
    "herc": _geom("herc", "1bpp", (720, 348), (448, 208), (136, 8), (4 / 3) * 348 / 720, (2, 3)),
    "cga": _geom("cga", "2bpp", (320, 200), (256, 128), (32, 8), (4 / 3) * 200 / 320, (5, 6)),
    "planar16": _geom("planar16", "planar16", (320, 200), (256, 128), (32, 8),
                      (4 / 3) * 200 / 320, (5, 6)),
}


def max_P(geom):
    return hi16(max(RANGE), max(geom["F7x"], geom["F7y"]))


# =====================================================================
# Self-check
# =====================================================================


def selfcheck():
    assert len(SIN) == 256 and SIN[0] == 0 and SIN[64] == 16384 and SIN[192] == -16384
    for i in range(256):
        assert SIN[i] == -SIN[(i + 128) & 255]
    assert RECIP[2] == 16384 and RECIP[256] == 128 and len(RECIP) == RECIP_MAX + 1
    check_recipes()                     # (REGULUS-SPEC 11.4.1: R3D makes them)
    # the disc limits are byte immediates R3D compares (and the facet's patches)
    assert all(0 < v < 128 for v in DISC_NRY + DISC_NRY_FACET)
    assert list(DISC_NRY_FACET) == sorted(DISC_NRY_FACET)
    assert len(RANGE) == N_FIGHT + N_STRETCH + 1
    for a, b in zip(RANGE, RANGE[1:]):
        assert a >= b, "range table must be monotone non-increasing"
    assert max(RANGE) < 65536 and min(RANGE) > 0
    assert range_index(0) == 0 and range_index(65535) == len(RANGE) - 1
    for r in (R_BUMP, R_FIGHT - 1, R_FIGHT, R_STRETCH, 65535):
        assert 0 <= range_index(r) < len(RANGE)
    for g in ADAPTERS.values():
        assert g["F7x"] < 65536 and g["F7y"] < 65536, g["name"]
        P = max_P(g)
        assert P < 32768, (g["name"], P)
        r16 = (26 * P) >> 6
        assert r16 <= 16383, (g["name"], r16)
        assert g["w"] % 16 == 0
        # R3D's multiples (r3_mult): 15 lattice steps + 8 fit a signed word
        assert 15 * ((16384 * P) >> 16) + 8 < 32768, (g["name"], P)
    assert len(INK_P16) == NMAT * 8 and all(0 <= c < 16 for c in INK_P16)
    assert all(len(p) == 4 for p in INK_HERC + INK_CGA)
    assert all(0 <= x < 16 for x in EGA_INDEX)
    assert all(DISC_SIN8[n][0] == 0 and DISC_SIN8[n][-1] == 256 and n % 4 == 0 for n in DISC_NS)
    assert all(DISC_SINQ[n][i * DISC_Q] == DISC_SIN8[n][i] for n in DISC_NS for i in range(n // 4 + 1))
    assert SHADE_RAMP == sorted(SHADE_RAMP) and SHADE_RAMP[0] == 0 and SHADE_RAMP[-1] == 7
    # the floor and the fight end, as fractions of view height
    fc = RANGE[0] * REF_LATTICE / (1 << 19) / VIEW_TAN_H
    fh = RANGE[range_index(R_FIGHT)] * REF_LATTICE / (1 << 19) / VIEW_TAN_H
    ff = RANGE[-1] * REF_LATTICE / (1 << 19) / VIEW_TAN_H
    assert abs(fc - CEIL_FRAC) < 0.01 and abs(fh - FIGHT_FRAC) < 0.01 \
        and abs(ff - FLOOR_FRAC) < 0.002, (fc, fh, ff)
    # the float curve: monotone, and C1 at R_FIGHT (no visible knee)
    prev = None
    for r in range(R_BUMP, R_STRETCH + 1, 4):
        f = size_frac(r)
        assert prev is None or f <= prev + 1e-12, r
        prev = f
    e = 1.0
    dl = (size_frac(R_FIGHT) - size_frac(R_FIGHT - e)) / e
    dr = (size_frac(R_FIGHT + e) - size_frac(R_FIGHT)) / e
    assert abs(dl - dr) < 0.02 * abs(dl), (dl, dr)
    print("rrtables: selfcheck ok (%d range entries, %d materials, P max %s)"
          % (len(RANGE), NMAT, ", ".join("%s %d" % (k, max_P(g)) for k, g in ADAPTERS.items())))


# =====================================================================
# The RECIPES R3D's image carries instead of four smooth tables
# (REGULUS-SPEC 11.4.1). SIN, RECIP and RANGE above stay the authority;
# what the image holds is how the guest makes them at its first INIT, and
# guest_tables() is that making step for step - emit() refuses to write
# rrtables.inc unless it gives the tables exactly.
# =====================================================================

SINQ_N = 65                     # SIN's first quarter, entries 0..64
RANGE_N = len(RANGE)


def d2_stream(vals):
    """r3_d2's input for `vals` (N words): dw v0, dw v1 - v0, then N signed
    bytes - the second differences s[k] = d[k+1] - d[k], k < N - 2, and two
    zeros (the loop reads one a store, the last two never used)."""
    n = len(vals)
    d = [vals[k + 1] - vals[k] for k in range(n - 1)]
    s = [d[k + 1] - d[k] for k in range(n - 2)] + [0, 0]
    assert all(-128 <= x < 128 for x in s), "a second difference past a byte"
    return (bytes([vals[0] & 255, (vals[0] >> 8) & 255, d[0] & 255, (d[0] >> 8) & 255])
            + bytes(x & 255 for x in s))


def d2_at(n):
    """Where the stream of an n-word table starts inside it: at its tail,
    2n - (n + 4) - the in-place decode reads every byte before it stores
    over it (REGULUS-SPEC 11.4.1)."""
    return n - 4


def _d2_run(mem, si, di, n):
    """r3_d2 on a bytearray, in the guest's order: lodsw, xchg ax,bx; lodsw,
    xchg ax,dx; n x {stosw bx; add bx,dx; lodsb; cbw; add dx,ax}."""
    def lodsw(p):
        return mem[p] | mem[p + 1] << 8
    bx = lodsw(si)
    dx = lodsw(si + 2)
    si += 4
    for _ in range(n):
        mem[di], mem[di + 1] = bx & 255, bx >> 8
        di += 2
        bx = (bx + dx) & 0xFFFF
        b = mem[si]
        si += 1
        dx = (dx + (b - 256 if b & 128 else b)) & 0xFFFF
    return di


def recipe_regions():
    """{name: bytes} - rr_sin, rr_recip, rr_range as the image holds them
    (rr_range's head zeros: the guest lays r3_tgen there)."""
    q = d2_stream(SIN[:SINQ_N])
    sin = bytes(d2_at(SINQ_N)) + q
    sin += bytes(512 - len(sin))
    rng = d2_stream(RANGE)
    return {"rr_sin": sin, "rr_recip": bytes(2 * (RECIP_MAX + 1)),
            "rr_range": bytes(d2_at(RANGE_N)) + rng}


def guest_tables(reg=None):
    """The guest's r3_tgen + r3_d2, step for step, on the regions as the
    image holds them -> (SIN, RECIP, RANGE, FIELD_COS) as word/byte lists."""
    reg = reg or recipe_regions()
    sin, rcp, rng = (bytearray(reg[k]) for k in ("rr_sin", "rr_recip", "rr_range"))
    # (RECIP[0] = RECIP[1] = 0: the image's zeros, two STOSWs in the guest)
    for dy in range(2, RECIP_MAX + 1):
        q = ((65536 // dy) + 1) >> 1                    # mov dx,1; xor ax,ax; div; inc; shr
        rcp[2 * dy], rcp[2 * dy + 1] = q & 255, q >> 8
    di = _d2_run(sin, d2_at(SINQ_N), 0, SINQ_N)        # the quarter, in place
    si = 2 * 63
    for _ in range(63):                                 # SIN[65..127] = SIN[63..1]
        sin[di], sin[di + 1] = sin[si], sin[si + 1]
        di += 2
        si -= 2
    for si in range(0, 256, 2):                         # SIN[128..255] = -SIN[0..127]
        v = (-(sin[si] | sin[si + 1] << 8)) & 0xFFFF
        sin[di], sin[di + 1] = v & 255, v >> 8
        di += 2

    def sw(b, i):
        v = b[2 * i] | b[2 * i + 1] << 8
        return v - 65536 if v & 0x8000 else v
    fcos = []
    for k in range(256):                                # imul 127; add 8192; >> 14
        fcos.append((sw(sin, (k + 64) & 255) * 127 + 8192) >> 14)
    _d2_run(rng, d2_at(RANGE_N), 0, RANGE_N)            # last: over r3_tgen
    return ([sw(sin, i) for i in range(256)],
            [sw(rcp, i) & 0xFFFF for i in range(RECIP_MAX + 1)],
            [sw(rng, i) & 0xFFFF for i in range(RANGE_N)], fcos)


def check_recipes():
    g_sin, g_rcp, g_rng, _fc = guest_tables()
    assert g_sin == SIN, "rrtables: the guest's sine is not SIN"
    assert g_rcp == RECIP, "rrtables: the guest's reciprocals are not RECIP"
    assert g_rng == RANGE, "rrtables: the guest's range table is not RANGE"


# =====================================================================
# NASM emission
# =====================================================================


def _rows(label, kind, vals, per=16, fmt="%d"):
    out = ["%s:" % label]
    for i in range(0, len(vals), per):
        out.append("    %s %s" % (kind, ", ".join(fmt % v for v in vals[i:i + per])))
    return out


def emit(d):
    os.makedirs(d, exist_ok=True)
    hdr = ["; GENERATED by tools/rrtables.py - do not edit.", ""]
    L = list(hdr)
    L += ["RR_R_BUMP       equ %d" % R_BUMP, "RR_R_FIGHT      equ %d" % R_FIGHT,
          "RR_R_STRETCH    equ %d" % R_STRETCH, "RR_FIGHT_SHIFT  equ %d" % FIGHT_SHIFT,
          "RR_STRETCH_SHIFT equ %d" % STRETCH_SHIFT, "RR_N_FIGHT      equ %d" % N_FIGHT,
          "RR_N_STRETCH    equ %d" % N_STRETCH, "RR_RECIP_MAX    equ %d" % RECIP_MAX,
          "RR_NMAT         equ %d" % NMAT,
          "RR_DISC_N0      equ %d" % DISC_NS[0], "RR_DISC_RY0     equ %d" % DISC_NRY[0],
          "RR_DISC_N1      equ %d" % DISC_NS[1], "RR_DISC_RY1     equ %d" % DISC_NRY[1],
          "RR_DISC_FRY0    equ %d" % DISC_NRY_FACET[0], "RR_DISC_FRY1    equ %d" % DISC_NRY_FACET[1],
          "RR_DISC_N2      equ %d" % DISC_NS[2], "RR_DISC_Q       equ %d" % DISC_Q,
          "RR_DUST_TURN    equ %d" % DUST_TURN_MAX, "RR_DUST_CEN     equ %d" % DUST_CEN,
          "RR_DUST_SEED0   equ 0x%04X" % DUST_SEED0, ""]
    for n, i in MAT.items():
        L.append("RRMAT_%-8s equ %d" % (n.upper(), i))
    L.append("")
    # (REGULUS-SPEC 11.4.1) SIN, RECIP and RANGE as their RECIPES: R3D's first
    # INIT on an image makes them in place (r3_tabs); refused unless the
    # guest's steps give the tables exactly
    check_recipes()
    reg = recipe_regions()
    L += ["RR_SINQ_N       equ %d" % SINQ_N, "RR_SINQ_S       equ %d" % d2_at(SINQ_N),
          "RR_RANGE_N      equ %d" % RANGE_N, "RR_RANGE_S      equ %d" % d2_at(RANGE_N), ""]
    L += ["rr_sin:                         ; the first quarter, second differences at its tail",
          "    times RR_SINQ_S db 0"]
    L += _rows("rr_sinq", "db", list(reg["rr_sin"][d2_at(SINQ_N):2 * SINQ_N]))[1:]
    L += ["    times 512 - 2 * RR_SINQ_N db 0", "rr_recip:                       ; made: (65536 / dy + 1) >> 1",
          "    times 2 * (RR_RECIP_MAX + 1) db 0",
          "rr_range:                       ; its head: the includer's RR_RANGE_HEAD",
          "%ifmacro RR_RANGE_HEAD 0", "    RR_RANGE_HEAD", "%endif",
          "%if $ - rr_range > RR_RANGE_S",
          " %error \"rrtables: RR_RANGE_HEAD reaches rr_range's stream\"", "%endif",
          "    times RR_RANGE_S - ($ - rr_range) db 0"]
    L += _rows("rr_ranges", "db", list(reg["rr_range"][d2_at(RANGE_N):]))[1:]
    for n in DISC_NS:                   # (rr3d: r3_dverts reads by N)
        L += _rows("rr_dsin%d" % n, "dw", DISC_SIN8[n])
    for n in DISC_NS:                   # (rr3d: r3_pverts, a planet's turned N-gon)
        L += _rows("rr_dsinq%d" % n, "dw", DISC_SINQ[n])
    L += _rows("rr_datan", "db", DISC_ATAN)
    L += _rows("rr_shade", "db", SHADE_RAMP)
    L += _rows("rr_dust_layk", "dw", DUST_LAYK)
    import rrbdtpl                      # (REGULUS-SPEC 11.7) the template kinds'
    L += [""] + rrbdtpl.emit_lines()    # op lists: R3D's r3_tpl reads them
    with open(os.path.join(d, "rrtables.inc"), "w") as f:
        f.write("\n".join(L) + "\n")
    # R3D's 1bpp and 2bpp raster cores are TWO rows, row & 1 (rr3d.asm, THE
    # RASTER CORES): a pattern that does not repeat every two rows would
    # draw rows 2 and 3 with rows 0 and 1's bytes, so it is refused here
    for name, pats in (("INK_HERC", INK_HERC), ("INK_CGA", INK_CGA)):
        bad = [i for i, p in enumerate(pats) if p[0] != p[2] or p[1] != p[3]]
        if bad:
            raise SystemExit("rrtables: %s ink(s) %s repeat every four rows, "
                             "not two - R3D's cores have two phases" % (name, bad))
    # R3D's inks, by format: R3D is built once a format (REGULUS-SPEC 11.5)
    # and defines RRINK_FMT to its RRF_* (bit 0 1bpp, bit 1 2bpp, bit 2
    # planar), so each build carries its own tables alone. rr_wht_*: twice the
    # core an ink's faces run when the clamping one would (0), rr_whf_* the
    # clamp-free one (2): +4 for an ink whose rows 0 and 1 are FFh - a WHITE
    # one, which runs a core of its own (r3_kink)
    L = list(hdr)
    L += ["%ifndef RRINK_FMT", "%define RRINK_FMT 7", "%endif", "%if RRINK_FMT & 4"]
    L += _rows("rr_ink_p16", "db", INK_P16, per=8)
    L += ["%endif", "%if RRINK_FMT & 1"]
    # an ink as R3D reads it: rows 0 and 1, two bytes (its rows 2 and 3 are
    # the same - refused above otherwise - so R3D keeps the two alone)
    L += _rows("rr_ink_herc", "db", [b for p in INK_HERC for b in p[:2]], per=16, fmt="0x%02X")
    # the dots as R3D reads them, a SOLID byte (r3_dsol: 1bpp 0 / FFh, 2bpp
    # c * 55h - the build's own, so INIT makes nothing; the size pass)
    L += _rows("rr_dot_herc", "db", [0xFF * c for c in DOT_HERC], per=8, fmt="0x%02X")
    L += _rows("rr_wht_herc", "db", [4 if p[0] == p[1] == 0xFF else 0 for p in INK_HERC], per=16)
    L += _rows("rr_whf_herc", "db", [6 if p[0] == p[1] == 0xFF else 2 for p in INK_HERC], per=16)
    L += ["%endif", "%if RRINK_FMT & 2"]
    L += _rows("rr_ink_cga", "db", [b for p in INK_CGA for b in p[:2]], per=16, fmt="0x%02X")
    L += _rows("rr_dot_cga", "db", [0x55 * c for c in DOT_CGA], per=8, fmt="0x%02X")
    L += _rows("rr_wht_cga", "db", [4 if p[0] == p[1] == 0xFF else 0 for p in INK_CGA], per=16)
    L += _rows("rr_whf_cga", "db", [6 if p[0] == p[1] == 0xFF else 2 for p in INK_CGA], per=16)
    L += ["%endif"]
    with open(os.path.join(d, "rrinks.inc"), "w") as f:
        f.write("\n".join(L) + "\n")
    L = list(hdr)                   # VP's (REGULUS-SPEC 8.3): the palettes alone
    L += _rows("rr_pal_dac", "db", [c for rgb in DAC for c in rgb], per=12)
    L += _rows("rr_pal_ega", "db", EGA_PALREG)
    with open(os.path.join(d, "rrpal.inc"), "w") as f:
        f.write("\n".join(L) + "\n")
    L = list(hdr)
    L.append("; geometry record: w, h, stride, origin x, origin y, fx16, fy16, F7x, F7y")
    for k, g in ADAPTERS.items():
        L.append("rr_geom_%s: dw %d, %d, %d, %d, %d, %d, %d, %d, %d" % (
            k, g["w"], g["h"], g["stride"], g["origin"][0], g["origin"][1],
            g["fx16"], g["fy16"], g["F7x"], g["F7y"]))
    with open(os.path.join(d, "rrgeom.inc"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("rrtables: wrote rrtables.inc, rrinks.inc, rrpal.inc, rrgeom.inc in", d)


def dump():
    for k, g in ADAPTERS.items():
        print("%-9s view %dx%d stride %d fx16 %d fy16 %d  P max %d" % (
            k, g["w"], g["h"], g["stride"], g["fx16"], g["fy16"], max_P(g)))
    print("curve: ceiling C %.4f, K %.1f, stretch q %.3f" % (CEIL_C, CEIL_K, STRETCH_Q))
    for r in (300, 1000, 2000, 3000, 5000, 8000, 12000, 24000):
        S = scale_for_range(r)
        print("r %5d (%5.2f km): S %5d  ref length %.3f of view height" % (
            r, r / 2000, S, S * REF_LATTICE / (1 << 19) / VIEW_TAN_H))
    print("role  name     DAC          EGA herc cga(c0,c1,lev)")
    for i, (n, rgb) in enumerate(ROLES):
        print("%2d    %-8s %-12s %2d  %2d   %s" % (i, n, rgb, EGA_INDEX[i], HERC_LEVEL[i], CGA_CHOICE[i]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--emit", metavar="DIR")
    ap.add_argument("--dump", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
    if a.emit:
        emit(a.emit)
    if a.dump:
        dump()
    if not (a.selfcheck or a.emit or a.dump):
        ap.print_help()


if __name__ == "__main__":
    main()
