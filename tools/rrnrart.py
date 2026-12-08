#!/usr/bin/env python3
"""rrnrart.py - Regulus Run's NEW RUN pages' ART (REGULUS-SPEC 15.10):
SHL's own 1bpp glyphs the pages add - the panels' edges, the marks (tick,
padlock, pointers), the 16 x 16 ICONS (2 x 2 glyphs), the classes' small
SILHOUETTES (3 x 2 glyphs, rrrender's own frames thresholded: made here,
the host converter, so the guest draws eight ships in a list without R3D)
and the locked pilots' shared SILHOUETTE (3 x 4). No imports of rrtitle:
rrtitle.OWN appends NR_OWN, so the glyph numbers are one table.

An own glyph is drawn by sh_run in a colour slot's ink and paper like a
font glyph, at the row's scale; on a Hercules row of 13 scanlines (SH_TALL)
its LAST glyph row repeats below it, so every edge that runs down a panel
has row 7 lit and the icons are drawn to stretch there.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# the panels' edges: lines through the cell's row 3 and column 3 (bit 10h)
_H, _V = 0xFF, 0x10
MARKS = [
    ("NTL", [0, 0, 0, 0x1F, _V, _V, _V, _V]),       # a panel's corners,
    ("NTR", [0, 0, 0, 0xF0, _V, _V, _V, _V]),
    ("NBL", [_V, _V, _V, 0x1F, 0, 0, 0, 0]),
    ("NBR", [_V, _V, _V, 0xF0, 0, 0, 0, 0]),
    ("NH", [0, 0, 0, _H, 0, 0, 0, 0]),             # its top and foot,
    ("NV", [_V] * 8),                              # its sides
    ("TICK", [0x01, 0x03, 0x06, 0x8C, 0xD8, 0x70, 0x20, 0x00]),
    ("NCOIN", [0x3C, 0x7E, 0xE7, 0xDF, 0xE7, 0x7E, 0x3C, 0x00]),   # the coin, row 7 clear (TALL rows)
    ("LOCK", [0x18, 0x24, 0x24, 0x7E, 0x66, 0x66, 0x7E, 0x00]),
    ("RPT", [0x10, 0x18, 0x1C, 0x1E, 0x1C, 0x18, 0x10, 0x00]),
    ("LPT", [0x08, 0x18, 0x38, 0x78, 0x38, 0x18, 0x08, 0x00]),
    ("BOX", [0x00, 0x7E, 0x42, 0x42, 0x42, 0x42, 0x7E, 0x00]),   # an empty perk slot
]

# THE ICONS, 16 x 16 (the prototypes' art, newrun-proto lib.py): '3' the
# outline and '1' the detail are ink, '2' the fill and '.' paper
ICONS = {
    "shield": """
................
...3333333333...
..3..........3..
..3.11111111.3..
..3.13333331.3..
..3.13....31.3..
..3.13....31.3..
..3.13....31.3..
..3.13....31.3..
...3.13..31.3...
...3.13..31.3...
....3.1331.3....
.....3.11.3.....
......3..3......
.......33.......
................""",
    "flare": """
................
.............33.
............3..3
...........3..13
..........3..13.
.........3..13..
........3..13...
.......3..13....
.......3.13.....
......3.13......
.....3313.......
....3333........
...3.3.33.......
..3...3..3......
.........3......
................""",
    "aim": """
................
.......33.......
.......33.......
....3333333.....
...3...3...3....
..3....3....3...
..3....1....3...
333311.3.113333.
..3....1....3...
..3....3....3...
...3...3...3....
....3333333.....
.......33.......
.......33.......
................
................""",
    "mantle": """
................
.....333333.....
...33......33...
..3..........3..
.3............3.
.3.....33.....3.
3.....3333.....3
3....333333....3
3...13333331...3
3....111111....3
.3....1111....3.
.3............3.
..3..........3..
...33......33...
.....333333.....
................""",
    "hold": """
................
...3333..3333...
...3..3..3..3...
...3113..3113...
...3333..3333...
................
.3333.3333.3333.
.3..3.3..3.3..3.
.3113.3113.3113.
.3333.3333.3333.
................
..33333333333...
..3.........3...
..31111111113...
..33333333333...
................""",
    "coins": """
................
................
.....333333.....
...33......33...
...3........3...
...1331..1331...
...1113333111...
...3311111133...
...3........3...
...1331..1331...
...1113333111...
...3311111133...
...3........3...
...1331..1331...
.....111111.....
................""",
    "tank": """
................
.....333333.....
....3......3....
...3.111111.3...
...3.133331.3...
...3.13..31.3...
...3.13..31.3...
...3.111111.3...
...3.1....1.3...
...3.1....1.3...
...3.111111.3...
...3.1....1.3...
...3........3...
....3......3....
.....111111.....
................""",
    "pslot": """
................
.3333333333333..
.3...........1..
.3.....3.....1..
.3....3.3....1..
.3....3.3....1..
.3.3333.3333.1..
.3..3.....3..1..
.3...3...3...1..
.3...3.3.3...1..
.3..3.3.3.3..1..
.3..33...33..1..
.3...........1..
.1111111111111..
................
................""",
}
ICON_NAMES = list(ICONS)


def icon_glyphs(name):
    """An icon as four glyphs: top left, top right, bottom left, bottom right"""
    rows = [r for r in ICONS[name].strip("\n").split("\n")]
    assert len(rows) == 16 and all(len(r) == 16 for r in rows), name
    bit = [[1 if ch in "13" else 0 for ch in r] for r in rows]
    out = []
    for gy in (0, 8):
        for gx in (0, 8):
            out.append([sum(bit[gy + y][gx + x] << (7 - x) for x in range(8)) for y in range(8)])
    return out


# THE CLASSES' SILHOUETTES: rrrender's frame of each class (CGA geometry,
# the title's light, the yaw below), every lit pixel ink, cropped to its box
# and fitted into 24 x 16 (3 x 2 glyphs) by nearest sampling
SIL_W, SIL_H = 24, 16
SIL_YAW, SIL_DIST = 44, 700


def ship_bitmap(cls):
    import rrrender as R
    import rrtables as T
    import rrtitle as TT
    import rrship as SHIP
    g = T.ADAPTERS["cga"]
    sc = {"objects": [{"model": SHIP.CLASSES[cls]["model"], "level": 0, "centre": (0, 0, SIL_DIST),
                       "basis": TT.basis(SIL_YAW), "range": SIL_DIST}], "light": TT.LIGHT}
    fr = R.render(sc, g)
    pts = [(x, y) for y in range(g["h"]) for x in range(g["w"]) if fr.pixel(x, y)]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts) + 1
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts) + 1
    lit = set(pts)
    w, h = x1 - x0, y1 - y0
    k = max(w / (SIL_W - 4), h / (SIL_H - 2), 1.0)     # (a column of 4 clear before the name)
    ow, oh = min(SIL_W, int(w / k + 0.5)), min(SIL_H, int(h / k + 0.5))
    ox, oy = (SIL_W - 4 - ow) // 2, (SIL_H - oh) // 2
    fill = [[0] * SIL_W for _ in range(SIL_H)]
    for yy in range(oh):
        for xx in range(ow):
            sx, sy = x0 + int((xx + 0.5) * k), y0 + int((yy + 0.5) * k)
            fill[oy + yy][ox + xx] = 1 if (sx, sy) in lit else 0
    # the OUTLINE (a lit pixel with an unlit neighbour) and the inside
    # checkered: a silhouette that reads as a ship at 8 pixels a cell
    out = [[0] * SIL_W for _ in range(SIL_H)]
    for y in range(SIL_H):
        for x in range(SIL_W):
            if not fill[y][x]:
                continue
            edge = any(not (0 <= x + dx < SIL_W and 0 <= y + dy < SIL_H and fill[y + dy][x + dx])
                       for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            out[y][x] = 1 if edge or (x + y) % 2 == 0 else 0
    return out


def bitmap_glyphs(bm, cw, ch):
    """A bitmap of cw x ch cells as glyphs, row by row"""
    out = []
    for gy in range(ch):
        for gx in range(cw):
            out.append([sum(bm[8 * gy + y][8 * gx + x] << (7 - x) for x in range(8)) for y in range(8)])
    return out


def silhouette_bitmap():
    """The one shared placeholder: a head and shoulders, a '?' left blank in
    the head, 24 x 32 (3 x 4 glyphs) - mono, drawn in a dim slot"""
    w, h = 24, 32
    out = [[0] * w for _ in range(h)]
    cx = w / 2 - 0.5
    for y in range(h):
        for x in range(w):
            head = ((x - cx) / 6.0) ** 2 + ((y - 11) / 8.0) ** 2 <= 1
            sh = ((x - cx) / 11.5) ** 2 + ((y - 33) / 11.0) ** 2 <= 1
            out[y][x] = 1 if (head or sh) and (x + y) % 2 == 0 else 0
    q = [0x3C, 0x66, 0x06, 0x0C, 0x18, 0x00, 0x18, 0x00]   # a '?' cut out
    for r in range(8):
        for c in range(8):
            if q[r] >> (7 - c) & 1:
                out[7 + r][8 + c] = 0
    return out


def nr_own():
    """The glyphs NEW RUN adds to SHL's own (rrtitle.OWN's tail): [(name, rows)]"""
    out = list(MARKS)
    for n in ICON_NAMES:
        for k, g in enumerate(icon_glyphs(n)):
            out.append(("I_%s%d" % (n.upper(), k), g))
    import rrship as SHIP
    for c in range(SHIP.CLASS_N):
        for k, g in enumerate(bitmap_glyphs(ship_bitmap(c), 3, 2)):
            out.append(("S%d_%d" % (c, k), g))
    for k, g in enumerate(bitmap_glyphs(silhouette_bitmap(), 3, 4)):
        out.append(("SIL%d" % k, g))
    return out
