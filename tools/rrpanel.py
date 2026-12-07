#!/usr/bin/env python3
"""rrpanel.py - Regulus Run's cockpit: the art SOURCE and its converter
(docs/REGULUS-SPEC.md 13; docs/plans/REGULUS-COMBAT-PLAN.md 3.2, 3.4).

    python3 tools/rrpanel.py --emit DIR      build/rrgen/rrpanel.inc (+ the planar asset)
    python3 tools/rrpanel.py --png DIR       previews: every adapter, with sample values
    python3 tools/rrpanel.py --selfcheck     decode every stream again and compare

THE ART IS THIS FILE. There is no painted bitmap: each layout below is a short
list of drawing calls (rectangles, polygons, lines, bevels, ellipses) in
MATERIALS, and a material names a Regulus-16 ROLE (tools/rrtables.py) - the
colour truth - and, separately, its HERCULES treatment: a hand-chosen 8x4
pattern, not a dither of the colour. The owner's main machine is a Hercules,
so the monochrome face is designed, not derived. CGA takes rrtables' role ->
(colour, colour, level) reduction (the same one the renderer's inks use) unless
a material pins its own, and the planar 16-colour asset is the role itself.

Two layouts, because the screens differ: HERC (720x348, the view 448x208 at
136,16) and LO (320x200, the view 256x128 at 32,8; CGA and mode 0Dh). Each
layout also declares its INSTRUMENTS (where VID draws a value) and its static
LABELS (drawn by VID at the mode set from the kernel's glyphs, so they are the
same face as the instruments).

The runtime asset is a byte stream VID expands straight onto the card at the
mode set, row by row in screen order (rrvid.asm vid_art). Four ops, none of
which crosses a row's end:

    00nnnnnn            LIT   n+1 literal bytes follow
    01nnnnnn b          FILL  n+1 copies of b
    10nnnnnn            SKIP  n+1 bytes left as they are (the mode set cleared
                              the card, so black costs nothing)
    11nnnnnn r          UP    n+1 (1..63) bytes copied from the same columns
                              r rows up
    11111111 r          ROW   at a row's start: the whole row is the row r up

Standard library only; deterministic - the same source gives the same bytes.
"""
import argparse
import math
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrtables as RT  # noqa: E402

# =====================================================================
# the adapters (must agree with rrvid.asm's vid_geo rows)
# =====================================================================
ADAPTERS = {
    "herc": dict(w=720, h=348, bpp=1, stride=90, view=(136, 16, 448, 208), layout="herc"),
    "cga": dict(w=320, h=200, bpp=2, stride=80, view=(32, 8, 256, 128), layout="lo"),
    "p16": dict(w=320, h=200, bpp=4, stride=40, view=(32, 8, 256, 128), layout="lo"),
}

# =====================================================================
# MATERIALS: name -> (Regulus-16 role, Hercules pattern by row & 3 (8 pixels,
# bit 7 leftmost), CGA pin (c0, c1, level of 16) or None = rrtables' choice)
# =====================================================================
MATERIALS = [
    ("void",    "black",   (0x00, 0x00, 0x00, 0x00), None),
    # the canopy frame: the heaviest metal, a fine 25% weave on Hercules
    ("frame",   "steel1",  (0x88, 0x00, 0x22, 0x00), (0, 1, 4)),
    ("frame2",  "steel2",  (0xAA, 0x00, 0xAA, 0x00), (0, 1, 8)),
    ("hilite",  "grey3",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("shade",   "black",   (0x00, 0x00, 0x00, 0x00), (0, 0, 0)),
    ("mid",     "grey2",   (0xAA, 0x55, 0xAA, 0x55), (0, 3, 8)),
    # the console: brushed, horizontal - one line in four on Hercules
    ("console", "grey1",   (0xFF, 0x00, 0x00, 0x00), (0, 3, 4)),
    ("strut",   "steel2",  (0xFF, 0x00, 0xFF, 0x00), (0, 1, 8)),
    ("well",    "black",   (0x00, 0x00, 0x00, 0x00), (0, 0, 0)),
    ("rim",     "white",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("rivet",   "grey3",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("scope",   "green1",  (0x00, 0x00, 0x00, 0x00), (0, 0, 0)),
    ("ring",    "green2",  (0xAA, 0x55, 0xAA, 0x55), (1, 1, 0)),
    ("tick",    "green2",  (0xFF, 0xFF, 0xFF, 0xFF), (1, 1, 0)),
    ("warn",    "red2",    (0xCC, 0x66, 0x33, 0x99), (0, 2, 16)),
    ("amber",   "orange",  (0xFF, 0xFF, 0xFF, 0xFF), (2, 2, 0)),
    ("glass",   "black",   (0x00, 0x00, 0x00, 0x00), (0, 0, 0)),
    ("star",    "grey2",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
]
MAT = {n: i for i, (n, *_) in enumerate(MATERIALS)}

# =====================================================================
# instruments (rrvid.asm reads these records; REGULUS-SPEC 13.3)
# =====================================================================
IT_HBAR, IT_VBAR, IT_TEXT, IT_SCAN, IT_STEXT = 1, 2, 3, 4, 5
TS_RANGE, TS_NAME, TS_MSG, TS_FPS, TS_AMMO, TS_LOCK, TS_WARN = 0, 1, 2, 3, 4, 5, 6
TS_ROUTE = 7           # the POWER ROUTING (REGULUS-SPEC 19.2, Wave H2): BAL,
                       # SHD or WPN off RRSX_ROUTE - beside the energy gauge
# a bar's source is the INSTRUMENT block's offset of its value; its maximum
# follows it (rrabi.inc RRSI_*). VID's copy (vid_iv) is the block, the NOTE
# and RRSX (13.1.1), then the words VID DERIVES from them at RP_DV: dw the
# HIT lamp (RRSX_PFLASH not 0), dw 1, its maximum
RP_DV = 40 + 22 + 20          # (RRSX_SIZE 20 since RR_ABI 37: RRSX_ROUTE)
SRC = {"speed": 4, "energy": 8, "shield": 12, "hull": 16, "eshield": 20, "ehull": 24,
       "hit": RP_DV}
TEXTLEN = {TS_RANGE: 6, TS_NAME: 8, TS_MSG: 20, TS_FPS: 4,      # each <= RP_TEXTMAX (22)
           TS_AMMO: 5, TS_LOCK: 4, TS_WARN: 4, TS_ROUTE: 3}
# THE SMALL FONT (REGULUS-SPEC 13.4): the readout's face on 320x200 (CGA and
# mode 0Dh), where the 8x8 glyphs are huge - a 3x5 glyph in a 4x6 cell, 32..95
# (lower case as upper). A cell is a CGA byte, half a mode 0Dh byte; Hercules
# keeps the 8x8 glyphs, which are its own small size at 720x348.
SFONT = {
    " ": "... ... ... ... ...", "!": ".#. .#. .#. ... .#.", '"': "#.# #.# ... ... ...",
    "#": "#.# ### #.# ### #.#", "$": ".## ##. .#. .## ##.", "%": "#.. ..# .#. #.. ..#",
    "&": ".#. #.# .#. #.# .##", "'": ".#. .#. ... ... ...", "(": "..# .#. .#. .#. ..#",
    ")": "#.. .#. .#. .#. #..", "*": "... #.# .#. #.# ...", "+": "... .#. ### .#. ...",
    ",": "... ... ... .#. #..", "-": "... ... ### ... ...", ".": "... ... ... ... .#.",
    "/": "..# ..# .#. #.. #..", "0": "### #.# #.# #.# ###", "1": ".#. ##. .#. .#. ###",
    "2": "### ..# ### #.. ###", "3": "### ..# .## ..# ###", "4": "#.# #.# ### ..# ..#",
    "5": "### #.. ### ..# ###", "6": "### #.. ### #.# ###", "7": "### ..# .#. .#. .#.",
    "8": "### #.# ### #.# ###", "9": "### #.# ### ..# ###", ":": "... .#. ... .#. ...",
    ";": "... .#. ... .#. #..", "<": "..# .#. #.. .#. ..#", "=": "... ### ... ### ...",
    ">": "#.. .#. ..# .#. #..", "?": "### ..# .#. ... .#.", "@": "### #.# #.# #.. ###",
    "A": ".#. #.# ### #.# #.#", "B": "##. #.# ##. #.# ##.", "C": ".## #.. #.. #.. .##",
    "D": "##. #.# #.# #.# ##.", "E": "### #.. ##. #.. ###", "F": "### #.. ##. #.. #..",
    "G": ".## #.. #.# #.# .##", "H": "#.# #.# ### #.# #.#", "I": "### .#. .#. .#. ###",
    "J": "..# ..# ..# #.# .#.", "K": "#.# #.# ##. #.# #.#", "L": "#.. #.. #.. #.. ###",
    "M": "#.# ### ### #.# #.#", "N": "##. #.# #.# #.# #.#", "O": ".#. #.# #.# #.# .#.",
    "P": "##. #.# ##. #.. #..", "Q": ".#. #.# #.# ##. .##", "R": "##. #.# ##. #.# #.#",
    "S": ".## #.. .#. ..# ##.", "T": "### .#. .#. .#. .#.", "U": "#.# #.# #.# #.# ###",
    "V": "#.# #.# #.# #.# .#.", "W": "#.# #.# ### ### #.#", "X": "#.# #.# .#. #.# #.#",
    "Y": "#.# #.# .#. .#. .#.", "Z": "### ..# .#. #.. ###", "[": "##. #.. #.. #.. ##.",
    "\\": "#.. #.. .#. ..# ..#", "]": ".## ..# ..# ..# .##", "^": ".#. #.# ... ... ...",
    "_": "... ... ... ... ###",
}


def sfont_rows(ch):
    """A character's six rows as 4-bit nibbles (bit 3 the cell's left pixel)."""
    o = ord(ch.upper())
    g = SFONT.get(chr(o) if 32 <= o < 96 else "?")
    rows = [sum(8 >> k for k, c in enumerate(r) if c == "#") for r in g.split()]
    return rows + [0]


def sfont_bytes():
    """rp_sfont: 64 glyphs x 3 bytes - rows 0/1, 2/3, 4/5 as high/low nibbles."""
    out = bytearray()
    for o in range(32, 96):
        r = sfont_rows(chr(o))
        out += bytes(((r[0] << 4) | r[1], (r[2] << 4) | r[3], (r[4] << 4) | r[5]))
    return bytes(out)

# bar and track patterns, card bytes by row & 3
PATS = {
    "herc": {
        "solid":  (0xFF, 0xFF, 0xFF, 0xFF),
        "rev":    (0xAA, 0x55, 0xAA, 0x55),     # REVERSE (the pattern after a
                                                # bar's fill: vid_kbar, N6)
        "seg":    (0xEE, 0xEE, 0xEE, 0xEE),     # a segmented bar: hull
        "half":   (0xFF, 0x00, 0xFF, 0xFF),     # energy: one line in four out
        "track":  (0x00, 0x00, 0x88, 0x00),
        "vtrack": (0x00, 0x18, 0x00, 0x00),     # a dotted spine up the gauge
        "lampon": (0xFF, 0xFF, 0xFF, 0xFF),     # the HIT lamp, lit...
        "lampoff": (0x00, 0x00, 0x00, 0x00),    # ...and dark
    },
    "cga": {
        "cyan":   (0x55, 0x55, 0x55, 0x55),
        "white":  (0xFF, 0xFF, 0xFF, 0xFF),
        "rev":    (0xCC, 0x33, 0xCC, 0x33),     # REVERSE: white checks
        "mag":    (0xAA, 0xAA, 0xAA, 0xAA),
        "segw":   (0xFC, 0xFC, 0xFC, 0xFC),
        "track":  (0x00, 0x00, 0x04, 0x00),
        "vtrack": (0x00, 0x14, 0x00, 0x00),
        "lampon": (0xAA, 0xAA, 0xAA, 0xAA),
        "lampoff": (0x00, 0x00, 0x00, 0x00),
    },
    # mode 0Dh: a Regulus-16 ROLE by row & 3 (the planar bar is a colour a
    # row: a pattern across a row would cost a mask a byte). The LO layout's
    # names, so its records serve both; "mag" is the target's colour, orange
    "p16": {
        "cyan":   ("cyan",) * 4,
        "white":  ("white",) * 4,
        "rev":    ("red2",) * 4,                 # REVERSE
        "mag":    ("orange",) * 4,
        "segw":   ("white", "white", "white", "grey1"),    # a segmented gauge
        "track":  ("black", "black", "grey1", "black"),
        "vtrack": ("black", "steel1", "black", "black"),
        "lampon": ("red2",) * 4,
        "lampoff": ("black",) * 4,
    },
}
# text colour combos: Hercules an XOR byte; CGA (fg, bg) 2-bit colours
COMBOS = {
    "herc": [("norm", 0x00), ("inv", 0xFF)],
    "cga": [("cyan", (1, 0)), ("white", (3, 0)), ("mag", (2, 0)), ("inv", (0, 1))],
    "p16": [("cyan", ("cyan", "black")), ("white", ("white", "black")),
            ("mag", ("orange", "black")), ("inv", ("black", "cyan"))],
}
# the scanner's dot: front (the enemy ahead of the nose) and back, as rows of
# pixels ('#'), coloured. Hercules distinguishes them by SHAPE (solid, ring),
# CGA by shape and colour.
DOTS = {
    "herc": [(["######", "######", "######"], 1), (["######", "#....#", "######"], 1)],
    "cga": [(["###", "###", "###"], 3), (["###", "#.#", "###"], 2)],
    "p16": [(["###", "###", "###"], "yellow"), (["###", "#.#", "###"], "red2")],
}


# =====================================================================
# the canvas
# =====================================================================
class Canvas:
    def __init__(self, w, h, view):
        self.w, self.h, self.view = w, h, view
        self.px = [bytearray(w) for _ in range(h)]

    def put(self, x, y, m):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = MAT[m]

    def rect(self, x, y, w, h, m):
        for yy in range(max(0, y), min(self.h, y + h)):
            for xx in range(max(0, x), min(self.w, x + w)):
                self.px[yy][xx] = MAT[m]

    def hline(self, x0, x1, y, m):
        self.rect(min(x0, x1), y, abs(x1 - x0) + 1, 1, m)

    def vline(self, x, y0, y1, m):
        self.rect(x, min(y0, y1), 1, abs(y1 - y0) + 1, m)

    def frame(self, x, y, w, h, m):
        self.hline(x, x + w - 1, y, m)
        self.hline(x, x + w - 1, y + h - 1, m)
        self.vline(x, y, y + h - 1, m)
        self.vline(x + w - 1, y, y + h - 1, m)

    def bevel(self, x, y, w, h, face, hi, lo, sunken=False):
        """A raised (or sunken) panel: the face, a light edge top and left,
        a dark edge bottom and right (swapped when sunken)."""
        if face:
            self.rect(x, y, w, h, face)
        a, b = (lo, hi) if sunken else (hi, lo)
        self.hline(x, x + w - 1, y, a)
        self.vline(x, y, y + h - 1, a)
        self.hline(x, x + w - 1, y + h - 1, b)
        self.vline(x + w - 1, y, y + h - 1, b)

    def line(self, x0, y0, x1, y1, m):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        e = dx + dy
        while True:
            self.put(x0, y0, m)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * e
            if e2 >= dy:
                e += dy
                x0 += sx
            if e2 <= dx:
                e += dx
                y0 += sy

    def poly(self, pts, m):
        """Even-odd fill sampled at pixel centres."""
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.h, int(math.ceil(max(ys))) + 1)):
            yc = y + 0.5
            xs = []
            for i in range(len(pts)):
                (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % len(pts)]
                if (ya <= yc < yb) or (yb <= yc < ya):
                    xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for x in range(int(math.ceil(xs[i] - 0.5)), int(math.ceil(xs[i + 1] - 0.5))):
                    if 0 <= x < self.w:
                        self.px[y][x] = MAT[m]

    def ellipse(self, cx, cy, rx, ry, m, ring=False):
        """A filled ellipse, or (ring) its one-pixel outline."""
        if ring:
            n = int(4 * (rx + ry))
            for i in range(n):
                t = 2 * math.pi * i / n
                self.put(round(cx + rx * math.cos(t)), round(cy + ry * math.sin(t)), m)
            return
        for y in range(-ry, ry + 1):
            hw = rx * math.sqrt(max(0.0, 1 - (y / (ry + 0.5)) ** 2))
            for x in range(int(round(-hw)), int(round(hw)) + 1):
                self.put(cx + x, cy + y, m)


# =====================================================================
# THE ART. Each layout draws its cockpit and returns (instruments, labels).
# Coordinates are pixels and rows of its own screen.
# =====================================================================
def herc_layout(c):
    W, H = c.w, c.h
    vx, vy, vw, vh = c.view
    inst, labels = [], []
    # --- the console and the side consoles: brushed metal everywhere -----
    c.rect(0, 0, W, H, "console")
    # --- side GLASS: the canopy's side panes above the side consoles, with
    #     a few fixed stars so they read as glass and not as a hole
    for side in (0, 1):
        def X(x):
            return x if side == 0 else W - 1 - x
        pane = [(X(0), 0), (X(vx - 14), 0), (X(vx - 14), 40), (X(0), 96)]
        c.poly(pane, "glass")
        for sx, sy in ((14, 10), (52, 22), (88, 8), (30, 48), (101, 31), (64, 60), (9, 79)):
            if sy < 96 - sx * 56 / (vx - 14):
                c.put(X(sx), sy, "star")
        # the canopy's side strut: a heavy diagonal from the bow down to
        # the sill, lit on its upper edge
        strut = [(X(vx - 14), 32), (X(vx - 14), 50), (X(0), 112), (X(0), 90)]
        c.poly(strut, "strut")
        c.line(X(vx - 14), 32, X(0), 90, "hilite")
        c.line(X(vx - 14), 50, X(0), 112, "shade")
    # --- the canopy bow across the top, and the frame round the view -----
    c.rect(vx - 14, 0, vw + 28, vy, "frame")
    c.hline(vx - 14, vx + vw + 13, 0, "hilite")
    for x in range(vx + 8, vx + vw - 8, 64):
        c.rect(x, 4, 3, 2, "rivet")
        c.rect(x + 1, 6, 2, 1, "shade")
    c.rect(vx - 14, vy, 14, vh + 16, "frame")
    c.rect(vx + vw, vy, 14, vh + 16, "frame")
    c.rect(vx - 14, vy + vh, vw + 28, 16, "frame")
    c.vline(vx - 14, 0, vy + vh + 15, "hilite")
    c.vline(vx + vw + 13, 0, vy + vh + 15, "shade")
    # the rim: one pixel all round the view, bright, then a shadow line
    c.frame(vx - 1, vy - 1, vw + 2, vh + 2, "rim")
    c.frame(vx - 3, vy - 3, vw + 6, vh + 6, "shade")
    for x, y in ((vx - 9, vy + 6), (vx + vw + 6, vy + 6),
                 (vx - 9, vy + vh - 8), (vx + vw + 6, vy + vh - 8)):
        c.rect(x, y, 3, 2, "rivet")
    # --- the sill: the console's lit front edge -------------------------
    sy = vy + vh + 16
    c.hline(0, W - 1, sy, "hilite")
    c.hline(0, W - 1, sy + 1, "mid")
    # --- side consoles: two vertical gauges each -------------------------
    # (Wave 7: a PORTRAIT above each pair, 48 x 44 at PORTRAIT_AT, and the
    # gauges 51 rows where they were 101; the OWN side's HIT lamp, 4 rows, under its
    # portrait - REGULUS-SPEC 13.5)
    gy0, gy1 = 172, 222                    # gauge rows (inclusive top, bottom)
    ty0 = 122                              # the panel's top was gy0 - 22 here
    for side, (names, srcs, title) in enumerate(((("SHD", "HUL"), ("shield", "hull"), "OWN"),
                                                (("SHD", "HUL"), ("eshield", "ehull"), "TGT"))):
        bx = 16 if side == 0 else W - 16 - 104
        c.bevel(bx - 6, ty0 - 22, 116, gy1 - ty0 + 42, "frame2", "hilite", "shade")
        c.bevel(bx + 32, ty0 - 18, 40, 12, "well", "hilite", "shade", sunken=True)
        labels.append((bx + 40, ty0 - 16, "norm", title))
        px, py = PORTRAIT_AT["herc"][side]
        c.frame(px - 1, py - 1, 50, 46, "rim")
        c.rect(px, py, 48, 44, "well")
        if side == 0:
            c.rect(px - 1, py + 46, 50, 4, "well")
            inst.insert(0, dict(type=IT_HBAR, src=SRC["hit"], x=px - 1, y=py + 46, len=50, h=4,
                                fill="lampon", track="lampoff"))
        for k in range(2):
            gx = bx + 8 + k * 56
            c.bevel(gx - 4, gy0 - 2, 32, gy1 - gy0 + 5, "well", "hilite", "shade", sunken=True)
            for t in range(0, gy1 - gy0 + 1, 25):     # quarter marks
                c.hline(gx - 10, gx - 6, gy1 - t, "rivet")
            inst.append(dict(type=IT_VBAR, src=SRC[srcs[k]], x=gx, y=gy0, len=gy1 - gy0 + 1,
                             w=3, fill=("solid", "seg")[k], track="vtrack"))
            labels.append((gx, gy1 + 8, "norm", names[k]))
    # --- the main console ---------------------------------------------
    cy0 = sy + 4
    # the message slot, under the view's centre
    mx = vx + vw // 2 - 10 * 8
    c.bevel(mx - 8, cy0, 176, 14, "well", "shade", "hilite", sunken=False)
    c.frame(mx - 7, cy0 + 1, 174, 12, "shade")
    inst.append(dict(type=IT_TEXT, src=TS_MSG, x=mx, y=cy0 + 3, combo="norm"))
    # the left block: speed and energy
    lx, ly = 24, cy0 + 26
    c.bevel(lx - 12, ly - 14, 248, 72, "frame2", "hilite", "shade")
    for k, (nm, src, fill) in enumerate((("SPD", "speed", "solid"), ("NRG", "energy", "half"))):
        y = ly + k * 28
        labels.append((lx, y + 2, "norm", nm))
        c.bevel(lx + 30, y - 1, 196, 14, "well", "hilite", "shade", sunken=True)
        for t in range(0, 193, 48):
            c.vline(lx + 32 + t, y + 13, y + 15, "rivet")
        inst.append(dict(type=IT_HBAR, src=SRC[src], x=lx + 32, y=y + 2, len=192, h=8,
                         fill=fill, track="track"))
    # THE POWER ROUTING (Wave H2, REGULUS-SPEC 19.2): under the energy gauge
    # it feeds, in the block's last free rows - three cells, BAL SHD WPN
    labels.append((lx, ly + 2 * 28 - 9, "norm", "PWR"))
    c.bevel(lx + 30, ly + 2 * 28 - 11, 32, 12, "well", "hilite", "shade", sunken=True)
    inst.append(dict(type=IT_TEXT, src=TS_ROUTE, x=lx + 32, y=ly + 2 * 28 - 9, combo="norm"))
    # the scanner: a bezel, the scope, rings and a cross
    scx, scy = vx + vw // 2, cy0 + 62
    ry = 36
    rx = int(round(ry / 0.644))
    c.ellipse(scx, scy, rx + 12, ry + 8, "frame2")
    c.ellipse(scx, scy, rx + 12, ry + 8, "hilite", ring=True)
    c.ellipse(scx, scy, rx + 6, ry + 4, "scope")
    c.ellipse(scx, scy, rx + 6, ry + 4, "shade", ring=True)
    c.ellipse(scx, scy, rx, ry, "ring", ring=True)
    c.ellipse(scx, scy, rx // 2, ry // 2, "ring", ring=True)
    for x in range(scx - rx, scx + rx + 1, 4):
        c.put(x, scy, "tick")
    for y in range(scy - ry, scy + ry + 1, 3):
        c.put(scx, y, "tick")
    c.rect(scx - 1, scy - 1, 3, 3, "tick")
    inst.append(dict(type=IT_SCAN, src=0, x=scx, y=scy, len=rx, ry=ry))
    # the right block: the target
    tx, ty = 464, cy0 + 12
    c.bevel(tx - 12, ty - 4, 248, 86, "frame2", "hilite", "shade")
    c.bevel(tx - 4, ty + 2, 232, 16, "well", "hilite", "shade", sunken=True)
    labels.append((tx + 8, ty + 6, "norm", "TARGET"))
    inst.append(dict(type=IT_TEXT, src=TS_NAME, x=tx + 8 + 9 * 8, y=ty + 6, combo="norm"))
    c.bevel(tx - 4, ty + 26, 232, 16, "well", "hilite", "shade", sunken=True)
    labels.append((tx + 8, ty + 30, "norm", "RANGE"))
    inst.append(dict(type=IT_TEXT, src=TS_RANGE, x=tx + 8 + 9 * 8, y=ty + 30, combo="norm"))
    # THE READOUT (Wave 7, REGULUS-SPEC 13.5) where the warning stripes were:
    # rounds and flares, the missile lock, the missile warning (the last two
    # URGENT: looked at every pass, after the HIT lamp)
    c.bevel(tx - 4, ty + 48, 232, 14, "well", "hilite", "shade", sunken=True)
    inst.append(dict(type=IT_TEXT, src=TS_AMMO, x=tx + 8, y=ty + 51, combo="norm"))
    inst.insert(1, dict(type=IT_TEXT, src=TS_LOCK, x=tx + 72, y=ty + 51, combo="norm"))
    inst.insert(1, dict(type=IT_TEXT, src=TS_WARN, x=tx + 176, y=ty + 51, combo="norm"))
    c.bevel(tx - 4, ty + 64, 96, 12, "well", "hilite", "shade", sunken=True)
    labels.append((tx, ty + 66, "norm", "FPS"))
    inst.append(dict(type=IT_TEXT, src=TS_FPS, x=tx + 32, y=ty + 66, combo="norm"))
    return inst, labels


def lo_layout(c):
    W, H = c.w, c.h
    vx, vy, vw, vh = c.view
    inst, labels = [], []
    c.rect(0, 0, W, H, "console")
    # the canopy frame: the top strip and the posts either side of the view
    c.rect(0, 0, W, vy, "frame")
    c.hline(0, W - 1, 0, "hilite")
    c.rect(0, 0, vx, vy + vh + 1, "frame")
    c.rect(vx + vw, 0, W - vx - vw, vy + vh + 1, "frame")
    for x in range(vx + 16, vx + vw, 56):
        c.rect(x, 3, 2, 2, "rivet")
    c.frame(vx - 1, vy - 1, vw + 2, vh + 2, "rim")
    # side gauges: own ship left, the target right - Wave 7: a PORTRAIT
    # above each pair (24 x 28 at PORTRAIT_AT, a frame round it) and the
    # gauges 63 rows where they were 97; the OWN side's HIT lamp, 4 rows, under its
    # portrait (REGULUS-SPEC 13.5)
    gy0, gy1 = 56, 118
    ty0 = 22                               # the panel's top was gy0 - 14 here
    for side, srcs in enumerate((("shield", "hull"), ("eshield", "ehull"))):
        bx = 0 if side == 0 else vx + vw + 1          # the post: 31 pixels
        lx = 4 if side == 0 else vx + vw + 4          # (byte aligned)
        c.bevel(bx, ty0 - 14, vx - 1, gy1 - ty0 + 26, "frame2", "hilite", "shade")
        labels.append((lx, ty0 - 12, ("white", "mag")[side], ("OWN", "TGT")[side]))
        px, py = PORTRAIT_AT["lo"][side]
        c.frame(px - 1, py - 1, 26, 30, "shade")
        c.rect(px, py, 24, 28, "well")
        if side == 0:
            c.rect(px - 1, py + 29, 26, 4, "well")
            inst.insert(0, dict(type=IT_HBAR, src=SRC["hit"], x=px - 1, y=py + 29, len=26, h=4,
                                fill="lampon", track="lampoff"))
        for k in range(2):
            gx = lx + k * 12
            c.bevel(gx - 1, gy0 - 1, 10, gy1 - gy0 + 3, "well", "shade", "hilite")
            inst.append(dict(type=IT_VBAR, src=SRC[srcs[k]], x=gx, y=gy0, len=gy1 - gy0 + 1, w=2,
                             fill=("cyan", "segw")[k], track="vtrack"))
    # the sill
    sy = vy + vh + 1
    c.hline(0, W - 1, sy + 1, "hilite")
    c.hline(0, W - 1, sy + 2, "mid")
    for side in (0, 1):
        x = 0 if side == 0 else vx + vw + 1
        c.rect(x, sy + 1, 31, 1, "hilite")
    # the message line
    mx = vx + vw // 2 - 10 * 8
    c.rect(mx - 4, sy + 4, 168, 11, "well")
    c.frame(mx - 4, sy + 4, 168, 11, "shade")
    inst.append(dict(type=IT_TEXT, src=TS_MSG, x=mx, y=sy + 6, combo="white"))
    # left block: speed, energy and the frame rate
    ly = sy + 18
    c.bevel(0, ly - 3, 112, 41, "frame2", "hilite", "shade")
    for k, (nm, src, fill) in enumerate((("SPD", "speed", "white"), ("NRG", "energy", "mag"))):
        y = ly + k * 12
        labels.append((4, y + 1, "cyan", nm))
        c.rect(31, y, 76, 10, "well")
        c.frame(31, y, 76, 10, "shade")
        inst.append(dict(type=IT_HBAR, src=SRC[src], x=32, y=y + 2, len=72, h=6,
                         fill=fill, track="track"))
    labels.append((4, ly + 25, "cyan", "FPS"))
    # an INSTRUMENT's text is on a card byte: 4 pixels on CGA, 8 on mode 0Dh
    # (c.tgrid), so its wells are placed round where the text can be. A
    # LABEL is at any pixel on mode 0Dh (rrvp.asm shifts it) and CGA's 4.
    fx = 36 if c.tgrid == 4 else 40
    c.rect(fx - 5, ly + 24, 40, 10, "well")
    inst.append(dict(type=IT_TEXT, src=TS_FPS, x=fx, y=ly + 25, combo="cyan"))
    # THE POWER ROUTING (Wave H2, REGULUS-SPEC 19.2): beside the frame rate,
    # under the energy gauge it feeds - the FPS row's free end, three cells
    c.rect(76, ly + 24, 32, 10, "well")
    inst.append(dict(type=IT_TEXT, src=TS_ROUTE, x=80, y=ly + 25, combo="white"))
    # the scanner
    scx, scy = vx + vw // 2, ly + 18
    ry = 18
    rx = int(round(ry / 0.833))
    c.ellipse(scx, scy, rx + 6, ry + 4, "frame2")
    c.ellipse(scx, scy, rx + 6, ry + 4, "hilite", ring=True)
    c.ellipse(scx, scy, rx + 3, ry + 2, "scope")
    c.ellipse(scx, scy, rx, ry, "ring", ring=True)
    c.ellipse(scx, scy, rx // 2, ry // 2, "ring", ring=True)
    c.hline(scx - rx, scx + rx, scy, "tick")
    c.vline(scx, scy - ry, scy + ry, "tick")
    inst.append(dict(type=IT_SCAN, src=0, x=scx, y=scy, len=rx, ry=ry))
    # right block: the target
    tx = 208
    c.bevel(tx - 4, ly - 3, W - tx + 4, 41, "frame2", "hilite", "shade")
    c.rect(tx, ly, 108, 10, "well")
    to = c.tgrid                    # the wells' text margin: 4, or 8
    inst.append(dict(type=IT_TEXT, src=TS_NAME, x=tx + to, y=ly + 1, combo="mag"))
    c.rect(tx, ly + 12, 108, 10, "well")
    labels.append((tx + to, ly + 13, "cyan", "RNG"))
    inst.append(dict(type=IT_TEXT, src=TS_RANGE, x=tx + to + 4 * 8, y=ly + 13, combo="white"))
    # THE READOUT (Wave 7, REGULUS-SPEC 13.5) where the warning stripes were,
    # in the SMALL FONT (4x6 cells, a CGA byte, half a mode 0Dh byte): rounds
    # and flares, the missile lock, the missile warning (the last two URGENT)
    c.rect(tx, ly + 25, 108, 10, "well")
    inst.append(dict(type=IT_STEXT, src=TS_AMMO, x=216, y=ly + 27, combo="white"))
    inst.insert(1, dict(type=IT_STEXT, src=TS_LOCK, x=240, y=ly + 27, combo="cyan"))
    inst.insert(1, dict(type=IT_STEXT, src=TS_WARN, x=288, y=ly + 27, combo="mag"))
    # the foot of the console
    c.hline(0, W - 1, H - 1, "shade")
    return inst, labels


LAYOUTS = {"herc": herc_layout, "lo": lo_layout}


def in_block(i):
    """An instrument in the lower console's LEFT or RIGHT block - what the
    panel's CONSOLE form covers (REGULUS-SPEC 17.12, N6): the speed and energy
    bars, the frame rate, the target's name and range, the rounds."""
    if i["type"] == IT_HBAR:
        return i["src"] in (SRC["speed"], SRC["energy"])
    return i["type"] in (IT_TEXT, IT_STEXT) and i["src"] in (TS_FPS, TS_NAME, TS_RANGE, TS_AMMO,
                                                         TS_ROUTE)


def blocks_last(inst):
    """The block instruments LAST (after the urgent ones, which stay first):
    VID's round robin then skips them by counting RP_NBLOCK fewer while the
    console form is up (RRSI_CONS). The urgent WARN and LOCK lie in the right
    block too: any change of theirs closes the console form (NAV)."""
    u, rest = inst[:NURGENT], inst[NURGENT:]
    out = u + [i for i in rest if not in_block(i)] + [i for i in rest if in_block(i)]
    assert sum(in_block(i) for i in rest) == RP_NBLOCK
    return out


RP_NBLOCK = 7          # (7 since Wave H2: TS_ROUTE in the left block)
# the portraits' places (tools/rrface.py ADP's "at": the assets are shifted to
# these screens' byte phases), own then the target's
PORTRAIT_AT = {"herc": ((48, 120), (624, 120)), "lo": ((4, 22), (292, 22))}
NURGENT = 3            # the first instruments: looked at every pass (13.3)


# =====================================================================
# conversion: the canvas -> the card's bytes
# =====================================================================
def _cga_choice(m):
    name, role, _hp, pin = MATERIALS[m]
    return pin if pin is not None else RT.CGA_CHOICE[RT.ROLE[role]]


def pixel_value(adapter, m, x, y):
    """What the card holds for material m at (x, y)."""
    name, role, hp, pin = MATERIALS[m]
    if adapter == "herc":
        return (hp[y & 3] >> (7 - (x & 7))) & 1
    if adapter == "cga":
        c0, c1, lev = _cga_choice(m)
        return c1 if RT.BAYER4[y & 3][x & 3] < lev else c0
    return RT.ROLE[role]


def logical_rows(c):
    """p16: a role a pixel, every row (what instrument_values draws into)."""
    return [bytearray(pixel_value("p16", m, x, y) for x, m in enumerate(c.px[y]))
            for y in range(c.h)]


def planes_of(rows, stride=40):
    """p16's logical rows -> four lists of card rows, a plane each."""
    planes = [[bytearray(stride) for _ in rows] for _ in range(4)]
    for y, r in enumerate(rows):
        for x, v in enumerate(r):
            for p in range(4):
                if v >> p & 1:
                    planes[p][y][x >> 3] |= 0x80 >> (x & 7)
    return planes


def card_rows(adapter, c):
    """[row][byte]: the screen in card byte order (no banks), every row.
    For p16, four lists of rows (one per plane)."""
    A = ADAPTERS[adapter]
    if adapter == "p16":
        planes = [[bytearray(A["stride"]) for _ in range(c.h)] for _ in range(4)]
        for y in range(c.h):
            for x in range(c.w):
                v = pixel_value(adapter, c.px[y][x], x, y)
                for p in range(4):
                    if v >> p & 1:
                        planes[p][y][x >> 3] |= 0x80 >> (x & 7)
        return planes
    bpp = A["bpp"]
    ppb = 8 // bpp
    rows = []
    for y in range(c.h):
        r = bytearray(A["stride"])
        for x in range(c.w):
            v = pixel_value(adapter, c.px[y][x], x, y)
            r[x // ppb] |= v << (8 - bpp * (x % ppb + 1))
        rows.append(r)
    return rows


def encode(rows, keep_out=None):
    """The op stream (module docstring). keep_out = (byte x0, x1, row y0, y1)
    inclusive: bytes the stream must SKIP whatever they hold (the view)."""
    out = bytearray()
    for y, row in enumerate(rows):
        n = len(row)
        x = 0
        lit = bytearray()

        def flush():
            while lit:
                k = min(64, len(lit))
                out.append(k - 1)
                out.extend(lit[:k])
                del lit[:k]

        def inview(xx):
            if keep_out is None:
                return False
            x0, x1, y0, y1 = keep_out
            return y0 <= y <= y1 and x0 <= xx <= x1
        same = [r for r in range(1, 33) if y - r >= 0 and rows[y - r] == row]
        if same:                    # ROW: the whole row as one r rows up
            out += bytes((0xFF, same[0]))
            continue
        while x < n:
            # SKIP: zeros (the cleared card) or the view
            z = 0
            while x + z < n and (row[x + z] == 0 or inview(x + z)) and z < 64:
                z += 1
            if inview(x) or z >= 2 or (z == 1 and not lit):
                flush()
                out.append(0x80 | (z - 1))
                x += z
                continue
            # UP: the same bytes some rows above
            best_u, best_r = 0, 0
            for r in range(1, 33):
                if y - r < 0:
                    continue
                k = 0
                while (x + k < n and k < 63 and not inview(x + k)
                       and rows[y - r][x + k] == row[x + k]):
                    k += 1
                if k > best_u:
                    best_u, best_r = k, r
            f = 0
            while x + f < n and f < 64 and row[x + f] == row[x] and not inview(x + f):
                f += 1
            if best_u >= 3 and best_u >= f:
                flush()
                out += bytes((0xC0 | (best_u - 1), best_r))
                x += best_u
            elif f >= 3:
                flush()
                out += bytes((0x40 | (f - 1), row[x]))
                x += f
            else:
                lit.append(row[x])
                x += 1
        flush()
    return bytes(out)


def decode(stream, stride, nrows):
    """rrvid.asm vid_art, in Python: the stream onto a zeroed card."""
    rows = [bytearray(stride) for _ in range(nrows)]
    p = 0
    for y in range(nrows):
        x = 0
        while x < stride:
            b = stream[p]
            p += 1
            k, n = b >> 6, (b & 63) + 1
            if k == 0:
                rows[y][x:x + n] = stream[p:p + n]
                p += n
            elif k == 1:
                rows[y][x:x + n] = bytes([stream[p]]) * n
                p += 1
            elif k == 2:
                pass
            else:
                r = stream[p]
                p += 1
                if b == 0xFF:       # ROW
                    assert x == 0
                    n = stride
                rows[y][x:x + n] = rows[y - r][x:x + n]
            x += n
            assert x <= stride, "an op crossed a row's end"
    return rows, p


# =====================================================================
# building one adapter
# =====================================================================
def build(adapter):
    A = ADAPTERS[adapter]
    c = Canvas(A["w"], A["h"], A["view"])
    c.tgrid = 8 if adapter == "p16" else 4      # an instrument's text grid
    inst, labels = LAYOUTS[A["layout"]](c)
    inst = blocks_last(inst)
    k = [n for n, i in enumerate(inst) if i["type"] in (IT_TEXT, IT_STEXT)
         and i["src"] == TS_NAME]
    assert len(k) == 1 and inst[k[0] + 1]["src"] == TS_RANGE, \
        "VID's vid_aimnm wants RANGE right after TARGET (REGULUS-SPEC 13.3)"
    vx, vy, vw, vh = A["view"]
    for y in range(vy, vy + vh):              # the view is the renderer's
        for x in range(vx, vx + vw):
            c.px[y][x] = 0
    return c, inst, labels


def view_keep_out(adapter):
    A = ADAPTERS[adapter]
    vx, vy, vw, vh = A["view"]
    ppb = 8 // min(A["bpp"], 8) if A["bpp"] < 4 else 8
    return (vx // ppb, (vx + vw - 1) // ppb, vy, vy + vh - 1)


def font():
    """A PREVIEW face (the guest draws with the kernel's own glyphs, copied
    through OSAPI_FONT_GLYPHS; this one is in the tree so a preview needs
    no ROM): apps/excitebike/art/font.txt, ASCII 32..95."""
    g, cur, body = {}, None, []
    with open(os.path.join(ROOT, "apps", "excitebike", "art", "font.txt")) as f:
        for raw in f.read().splitlines() + [""]:
            line = raw.rstrip()
            if line.startswith("#"):
                continue
            if not line.strip():
                if cur is not None and len(body) == 8:
                    g[cur] = [sum(1 << (7 - i) for i, ch in enumerate(r) if ch == "#") for r in body]
                cur, body = None, []
                continue
            if cur is None and line.startswith("glyph"):
                cur = int(line.split()[1])
            elif cur is not None:
                body.append(line)
    return g


def vbar_bytes(adapter, i):
    """A gauge's width: card bytes, but in PIXELS on mode 0Dh, whose gauge is
    a span a row like a bar's (the LO layout's gauges are CGA bytes, 4 pixels,
    and not on an 8-pixel byte)."""
    return i["w"] * 4 if adapter == "p16" else i["w"]


def scan_box(adapter, s):
    """The scanner's save box: bytes and rows a dot can ever touch."""
    A = ADAPTERS[adapter]
    ppb = 8 if adapter == "p16" else 8 // A["bpp"]
    dh = max(len(d[0]) for d in DOTS[adapter])
    dw = max(len(d[0][0]) for d in DOTS[adapter])
    px0 = s["x"] - s["len"] - dw
    px1 = s["x"] + s["len"] + dw + ppb      # (a dot's second byte, at the edge)
    py0 = s["y"] - s["ry"] - dh
    py1 = s["y"] + s["ry"] + dh
    return px0 // ppb, py0, px1 // ppb - px0 // ppb + 1, py1 - py0 + 1


# =====================================================================
# the include rrvid.asm assembles (REGULUS-SPEC 13.2)
# =====================================================================
RPH_SIZE = 40


def emit(outdir):
    os.makedirs(outdir, exist_ok=True)
    L = ["; GENERATED by tools/rrpanel.py --emit - do not edit, do not commit",
         "; the cockpit art and instrument layout per adapter (REGULUS-SPEC 13)",
         "RP_NBLOCK equ %d" % RP_NBLOCK,
         "RPH_ART equ 0", "RPH_INST equ 2", "RPH_LAB equ 4", "RPH_PAT equ 6",
         "RPH_CMB equ 8", "RPH_DOT equ 10", "RPH_SBX equ 12", "RPH_SBY equ 14",
         "RPH_SBW equ 16", "RPH_SBH equ 18", "RPH_NINST equ 20", "RPH_PPS equ 21",
         "RPH_BPP equ 22", "RPH_STRIDE equ 23", "RPH_VX equ 24", "RPH_VY equ 26",
         "RPH_NURG equ 28", "RPH_PX0 equ 30", "RPH_PY0 equ 32", "RPH_PX1 equ 34",
         "RPH_PY1 equ 36", "RPH_SFONT equ 38",
         "RPH_SIZE equ %d" % RPH_SIZE,
         "RPI_TYPE equ 0", "RPI_SRC equ 1", "RPI_X equ 2", "RPI_Y equ 4", "RPI_LEN equ 6",
         "RPI_AUX equ 8", "RPI_FILL equ 9", "RPI_TRACK equ 10", "RPI_SIZE equ 12",
         "IT_HBAR equ %d" % IT_HBAR, "IT_VBAR equ %d" % IT_VBAR,
         "IT_TEXT equ %d" % IT_TEXT, "IT_SCAN equ %d" % IT_SCAN,
         "IT_STEXT equ %d" % IT_STEXT,
         "TS_RANGE equ %d" % TS_RANGE, "TS_NAME equ %d" % TS_NAME,
         "TS_MSG equ %d" % TS_MSG, "TS_FPS equ %d" % TS_FPS,
         "TS_AMMO equ %d" % TS_AMMO, "TS_LOCK equ %d" % TS_LOCK, "TS_WARN equ %d" % TS_WARN,
         "TS_ROUTE equ %d" % TS_ROUTE,
         "RP_DV equ %d" % RP_DV,
         "RP_MAXINST equ 16", "RP_TEXTMAX equ 22"]
    sizes = {}
    L.append("%ifndef VID_P16                     ; VID's (VP assembles rp_p16 alone)")
    for adapter, fmt in (("herc", 1), ("cga", 2)):
        # one format a build (REGULUS-SPEC 13): VIDH Hercules', VIDC the CGA's
        L.append("%ifndef VIDB_CGA" if adapter == "herc" else "%else")
        A = ADAPTERS[adapter]
        c, inst, labels = build(adapter)
        rows = card_rows(adapter, c)
        # the instruments' resting state is part of the art: empty bars on
        # their tracks, blank text, no dot - what VID's caches start out as
        instrument_values(adapter, inst, ZERO, rows, {})
        stream = encode(rows, view_keep_out(adapter))
        dec, used = decode(stream, A["stride"], A["h"])
        assert used == len(stream) and dec == rows, adapter
        sizes[adapter] = len(stream)
        pfx = "rp_" + adapter
        pnames = list(PATS[adapter])
        cnames = [n for n, _ in COMBOS[adapter]]
        scan = [i for i in inst if i["type"] == IT_SCAN][0]
        sbx, sby, sbw, sbh = scan_box(adapter, scan)
        assert sbw * sbh <= SCAN_SAVE, (adapter, sbw, sbh)
        ppb = 8 // A["bpp"]
        L.append("%s:" % pfx)
        L.append("    dw %s_art, %s_inst, %s_lab, %s_pat, %s_cmb, %s_dot" % ((pfx,) * 6))
        L.append("    dw %d, %d, %d, %d" % (sbx, sby, sbw, sbh))
        L.append("    db %d, %d, %d, %d" % (len(inst), {8: 3, 4: 2}[ppb], A["bpp"], A["stride"]))
        L.append("    dw %d, %d" % A["view"][:2])
        pa = PORTRAIT_AT[A["layout"]]
        L.append("    dw %d, %d, %d, %d, %d, %s" % (NURGENT, pa[0][0], pa[0][1], pa[1][0], pa[1][1],
                                                 "0" if adapter == "herc" else "rp_sfont"))
        assert len(inst) <= 16
        L.append("%s_inst:" % pfx)
        for i in inst:
            t = i["type"]
            if t in (IT_HBAR, IT_VBAR):
                if t == IT_VBAR:
                    assert i["x"] % ppb == 0
                aux = i["h"] if t == IT_HBAR else i["w"]
                rec = (t, i["src"], i["x"], i["y"], i["len"], aux,
                       pnames.index(i["fill"]), pnames.index(i["track"]))
                if i["src"] == SRC["speed"]:    # NEGATIVE: the pattern after the fill
                    assert pnames[rec[6] + 1] == "rev", adapter
            elif t in (IT_TEXT, IT_STEXT):
                assert i["x"] % ppb == 0, (adapter, i)
                rec = (t, i["src"], i["x"], i["y"], TEXTLEN[i["src"]], cnames.index(i["combo"]), 0, 0)
            else:
                rec = (t, 0, i["x"], i["y"], i["len"], i["ry"], 0, 0)
            L.append("    db %d, %d\n    dw %d, %d, %d\n    db %d, %d, %d, 0" % rec)
        L.append("%s_lab:" % pfx)
        for x, y, cmb, text in labels:
            assert x % ppb == 0, (adapter, text)
            L.append("    dw %d, %d\n    db %d, %d, '%s'" % (x, y, cnames.index(cmb), len(text), text))
        L.append("    dw 0FFFFh")
        L.append("%s_pat:" % pfx)
        for n in pnames:
            L.append("    db %s    ; %s" % (", ".join("0x%02X" % b for b in PATS[adapter][n]), n))
        L.append("%s_cmb:" % pfx)
        for n, v in COMBOS[adapter]:
            if adapter == "herc":
                L.append("    db 0x%02X    ; %s" % (v, n))
            else:
                fg, bg = v
                t = []
                for nib in range(16):
                    b = 0
                    for k in range(4):
                        b |= (fg if nib >> (3 - k) & 1 else bg) << (6 - 2 * k)
                    t.append(b)
                L.append("    db %s    ; %s" % (", ".join("0x%02X" % b for b in t), n))
        L.append("%s_dot:" % pfx)
        for rows_, col in DOTS[adapter]:
            assert len(rows_) <= 5 and len(rows_[0]) <= ppb
            fill = {1: 0xFF, 2: (0x00, 0x55, 0xAA, 0xFF)[col]}[A["bpp"]]
            data = []
            for r in rows_:
                b = 0
                for k, ch in enumerate(r):
                    if ch == "#":
                        b |= ((1 << A["bpp"]) - 1) << (8 - A["bpp"] * (k + 1))
                data.append(b)
            data += [0] * (5 - len(data))
            L.append("    db %d, %d, 0x%02X, %s" % (len(rows_), len(rows_[0]), fill,
                                                     ", ".join("0x%02X" % b for b in data)))
        if adapter != "herc":
            L.append("rp_sfont:                           ; the small font (REGULUS-SPEC 13.4)")
            sf = sfont_bytes()
            for i in range(0, len(sf), 24):
                L.append("    db " + ", ".join("0x%02X" % b for b in sf[i:i + 24]))
        L.append("%s_art:" % pfx)
        for i in range(0, len(stream), 24):
            L.append("    db " + ", ".join(str(b) for b in stream[i:i + 24]))
    L.append("%endif")
    L.append("%else")
    # mode 0Dh (VP, REGULUS-SPEC 8.3, 13): the same records; the art is four
    # plane streams one after another (rrvp.asm expands each with the map
    # mask and read map select on its plane), patterns and combinations are
    # roles, a dot's fill is its role
    adapter = "p16"
    A = ADAPTERS[adapter]
    c, inst, labels = build(adapter)
    # an instrument's text sits on an 8-pixel byte here and the LO layout
    # places it there (c.tgrid); a label is at any pixel (rrvp.asm vid_text
    # shifts it: vp_tsh)
    lrows = logical_rows(c)
    instrument_values(adapter, inst, ZERO, lrows, {})
    planes = planes_of(lrows, A["stride"])
    pfx = "rp_p16"
    pnames = list(PATS[adapter])
    cnames = [n for n, _ in COMBOS[adapter]]
    scan = [i for i in inst if i["type"] == IT_SCAN][0]
    sbx, sby, sbw, sbh = scan_box(adapter, scan)
    assert 4 * sbw * sbh <= SCAN_SAVE_P16, (adapter, sbw, sbh)
    L.append("%s:" % pfx)
    L.append("    dw %s_art, %s_inst, %s_lab, %s_pat, %s_cmb, %s_dot" % ((pfx,) * 6))
    L.append("    dw %d, %d, %d, %d" % (sbx, sby, sbw, sbh))
    L.append("    db %d, %d, %d, %d" % (len(inst), 3, 1, A["stride"]))
    L.append("    dw %d, %d" % A["view"][:2])
    pa = PORTRAIT_AT["lo"]
    L.append("    dw %d, %d, %d, %d, %d, rp_sfont" % (NURGENT, pa[0][0], pa[0][1], pa[1][0], pa[1][1]))
    L.append("%s_inst:" % pfx)
    for i in inst:
        t = i["type"]
        if t in (IT_HBAR, IT_VBAR):
            aux = i["h"] if t == IT_HBAR else vbar_bytes(adapter, i)
            rec = (t, i["src"], i["x"], i["y"], i["len"], aux,
                   pnames.index(i["fill"]), pnames.index(i["track"]))
            if i["src"] == SRC["speed"]:    # NEGATIVE: the pattern after the fill
                assert pnames[rec[6] + 1] == "rev", adapter
        elif t in (IT_TEXT, IT_STEXT):
            assert i["x"] % 8 == 0, (adapter, i)
            rec = (t, i["src"], i["x"], i["y"], TEXTLEN[i["src"]], cnames.index(i["combo"]), 0, 0)
        else:
            rec = (t, 0, i["x"], i["y"], i["len"], i["ry"], 0, 0)
        L.append("    db %d, %d\n    dw %d, %d, %d\n    db %d, %d, %d, 0" % rec)
    L.append("rp_sfont:                           ; the small font (REGULUS-SPEC 13.4)")
    sf = sfont_bytes()
    for i in range(0, len(sf), 24):
        L.append("    db " + ", ".join("0x%02X" % b for b in sf[i:i + 24]))
    L.append("%s_lab:" % pfx)
    for x, y, cmb, text in labels:
        L.append("    dw %d, %d\n    db %d, %d, '%s'" % (x, y, cnames.index(cmb), len(text), text))
    L.append("    dw 0FFFFh")
    L.append("%s_pat:" % pfx)
    for n in pnames:
        L.append("    db %s    ; %s" % (", ".join(str(RT.ROLE[r]) for r in PATS[adapter][n]), n))
    L.append("%s_cmb:" % pfx)                 # db fg, bg
    for n, (fg, bg) in COMBOS[adapter]:
        L.append("    db %d, %d    ; %s" % (RT.ROLE[fg], RT.ROLE[bg], n))
    L.append("%s_dot:" % pfx)
    for rows_, col in DOTS[adapter]:
        assert len(rows_) <= 5 and len(rows_[0]) <= 8
        data = [sum(0x80 >> k for k, ch in enumerate(r) if ch == "#") for r in rows_]
        data += [0] * (5 - len(data))
        L.append("    db %d, %d, %d, %s" % (len(rows_), len(rows_[0]), RT.ROLE[col],
                                             ", ".join("0x%02X" % b for b in data)))
    L.append("%s_art:" % pfx)
    blob = bytearray()
    for p in range(4):
        st = encode(planes[p], view_keep_out(adapter))
        dec, used = decode(st, A["stride"], A["h"])
        assert used == len(st) and dec == planes[p], (adapter, p)
        blob += st
    for i in range(0, len(blob), 24):
        L.append("    db " + ", ".join(str(b) for b in blob[i:i + 24]))
    sizes["p16"] = len(blob)
    L.append("%endif")
    L.append("; sizes: " + ", ".join("%s %d" % kv for kv in sorted(sizes.items())))
    path = os.path.join(outdir, "rrpanel.inc")
    with open(path + ".tmp", "w") as f:
        f.write("\n".join(L) + "\n")
    os.replace(path + ".tmp", path)
    return sizes


# =====================================================================
# previews (and the instruments drawn the way VID draws them)
# =====================================================================
HERC_RGB = ((0, 0, 0), (255, 255, 255))
CGA_RGB = RT.CGA_RGB
DAC_RGB = [tuple(v * 255 // 63 for v in rgb) for rgb in RT.DAC]

SCAN_SAVE = 1408     # rrvid's vid_scan: the scanner's saved background
SCAN_SAVE_P16 = 1600  # rrvp's: four planes of it
ZERO = dict(speed=(0, 1), energy=(0, 1), shield=(0, 1), hull=(0, 1), eshield=(0, 1),
            ehull=(0, 1), hit=(0, 1), text=" " * 24, dot=None)
SAMPLE = dict(speed=(1900, 3100), energy=(260, 400), shield=(55, 180), hull=(120, 120),
              eshield=(20, 160), ehull=(70, 120), range=3460, name="GUNSHIP",
              msg="TARGET SHIELDS LOW", fps="12.5", dot=(0.45, -0.3, True),
              hit=(1, 1), ammo="M2 F5", lock="LO..", warn="MSL!", route="SHD")


def instrument_values(adapter, inst, s, rows, glyphs):
    """Draw the instruments into card rows the way rrvid.asm draws them."""
    A = ADAPTERS[adapter]
    p16 = adapter == "p16"
    ppb = 8 if p16 else 8 // A["bpp"]
    bpp = A["bpp"]
    pats = list(PATS[adapter].values())

    def setpx(x, y, v):
        if p16:                     # (logical rows: a role a pixel)
            rows[y][x] = v
            return
        b = x // ppb
        sh = 8 - bpp * (x % ppb + 1)
        mask = ((1 << bpp) - 1) << sh
        rows[y][b] = (rows[y][b] & ~mask) | ((v << sh) & mask)

    def patpx(p, x, y):
        if p16:
            return RT.ROLE[pats[p][y & 3]]
        b = pats[p][y & 3]
        sh = 8 - bpp * (x % ppb + 1)
        return (b >> sh) & ((1 << bpp) - 1)

    names = {4: "speed", 8: "energy", 12: "shield", 16: "hull", 20: "eshield", 24: "ehull",
             RP_DV: "hit"}
    for i in inst:
        t = i["type"]
        if t == IT_HBAR:
            v, m = s[names[i["src"]]]
            L = i["len"] * max(0, min(v, m)) // m if m else 0
            for y in range(i["y"], i["y"] + i["h"]):
                for x in range(i["x"], i["x"] + i["len"]):
                    p = PATS[adapter]
                    setpx(x, y, patpx(list(p).index(i["fill"]) if x < i["x"] + L
                                      else list(p).index(i["track"]), x, y))
        elif t == IT_VBAR:
            v, m = s[names[i["src"]]]
            L = i["len"] * max(0, min(v, m)) // m if m else 0
            p = list(PATS[adapter])
            for y in range(i["y"], i["y"] + i["len"]):
                fill = y >= i["y"] + i["len"] - L
                if p16:
                    for x in range(i["x"], i["x"] + vbar_bytes(adapter, i)):
                        setpx(x, y, patpx(p.index(i["fill"] if fill else i["track"]), x, y))
                    continue
                for xb in range(i["x"] // ppb, i["x"] // ppb + i["w"]):
                    rows[y][xb] = pats[p.index(i["fill"] if fill else i["track"])][y & 3]
        elif t in (IT_TEXT, IT_STEXT):
            r = s.get("range", 0)        # rrvidhud.inc vid_format's two forms
            rng = ("%d.%02dKM" % divmod(r // 20, 100) if r < 20000
                   else "%2d.%dKM" % divmod(r // 200, 10))
            text = s.get("text") or {TS_RANGE: rng,
                    TS_NAME: s["name"], TS_MSG: s["msg"].center(20), TS_FPS: s["fps"],
                    TS_AMMO: s["ammo"], TS_LOCK: s["lock"], TS_WARN: s["warn"],
                    TS_ROUTE: s.get("route", "BAL")}[i["src"]]
            text = text[:TEXTLEN[i["src"]]].ljust(TEXTLEN[i["src"]])
            if t == IT_STEXT:
                draw_stext(adapter, rows, i["x"], i["y"], text, i["combo"])
            else:
                draw_text(adapter, rows, i["x"], i["y"], text, i["combo"], glyphs)
        elif t == IT_SCAN and s["dot"]:
            dx, dy, front = s["dot"]
            spr, col = DOTS[adapter][0 if front else 1]
            px = i["x"] + int(dx * i["len"]) - len(spr[0]) // 2
            py = i["y"] + int(dy * i["ry"]) - len(spr) // 2
            if p16:
                col = RT.ROLE[col]
            for r, line in enumerate(spr):
                for k, ch in enumerate(line):
                    if ch == "#":
                        setpx(px + k, py + r, col)


def draw_text(adapter, rows, x, y, text, combo, glyphs):
    A = ADAPTERS[adapter]
    ppb = 8 // A["bpp"]
    cmb = dict(COMBOS[adapter])[combo]
    for k, ch in enumerate(text):
        o = ord(ch.upper())
        g = glyphs.get(o if 32 <= o < 96 else 63, [0] * 8)
        for r in range(8):
            bits = g[r]
            if adapter == "herc":
                rows[y + r][x // 8 + k] = bits ^ cmb
            elif adapter == "p16":
                fg, bg = cmb
                for q in range(8):
                    rows[y + r][x + k * 8 + q] = RT.ROLE[fg if bits >> (7 - q) & 1 else bg]
            else:
                fg, bg = cmb
                for q in range(8):
                    v = fg if bits >> (7 - q) & 1 else bg
                    xx = x + k * 8 + q
                    b = xx // ppb
                    sh = 8 - 2 * (xx % ppb + 1)
                    rows[y + r][b] = (rows[y + r][b] & ~(3 << sh)) | (v << sh)


def draw_stext(adapter, rows, x, y, text, combo):
    """The small font (sfont_rows): a 4x6 cell a character, opaque."""
    cmb = dict(COMBOS[adapter])[combo]
    fg, bg = cmb
    for k, ch in enumerate(text):
        g = sfont_rows(ch)
        for r in range(6):
            for q in range(4):
                on = g[r] >> (3 - q) & 1
                xx = x + 4 * k + q
                if adapter == "p16":
                    rows[y + r][xx] = RT.ROLE[fg if on else bg]
                else:
                    v = fg if on else bg
                    b = xx // 4
                    sh = 8 - 2 * (xx % 4 + 1)
                    rows[y + r][b] = (rows[y + r][b] & ~(3 << sh)) | (v << sh)


def write_png(path, w, h, rgb):
    raw = b"".join(b"\x00" + bytes(v for px in rgb[y] for v in px) for y in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def to_rgb(adapter, rows):
    A = ADAPTERS[adapter]
    bpp = A["bpp"]
    ppb = 8 // bpp
    pal = HERC_RGB if bpp == 1 else CGA_RGB
    out = []
    for r in rows:
        line = []
        for x in range(A["w"]):
            v = (r[x // ppb] >> (8 - bpp * (x % ppb + 1))) & ((1 << bpp) - 1)
            line.append(pal[v])
        out.append(line)
    return out


def view_fill(adapter, rgb):
    """Something in the view, so the preview reads as a cockpit."""
    vx, vy, vw, vh = ADAPTERS[adapter]["view"]
    col = (60, 60, 60) if adapter == "herc" else (0, 40, 60)
    for k in range(0, vw, max(8, vw // 16)):
        for y in range(vy, vy + vh, 3):
            rgb[y][vx + (k * 7919 + y * 31) % vw] = col


def scale(rgb, sx, sy):
    h = len(rgb)
    H = int(round(h * sy))
    return [[px for px in rgb[min(h - 1, int(Y / sy))] for _ in range(sx)] for Y in range(H)]


def previews(outdir):
    os.makedirs(outdir, exist_ok=True)
    glyphs = font()
    for adapter in ("herc", "cga"):
        A = ADAPTERS[adapter]
        c, inst, labels = build(adapter)
        rows = card_rows(adapter, c)
        for x, y, cmb, text in labels:
            draw_text(adapter, rows, x, y, text, cmb, glyphs)
        art = to_rgb(adapter, rows)
        instrument_values(adapter, inst, SAMPLE, rows, glyphs)
        rgb = to_rgb(adapter, rows)
        view_fill(adapter, rgb)
        if adapter == "herc":
            sy = 540 / 348
            write_png(os.path.join(outdir, "panel-herc.png"), 720, 540,
                      [row for row in scale(rgb, 1, sy)])
            write_png(os.path.join(outdir, "panel-herc-1x.png"), 720, 348, rgb)
            write_png(os.path.join(outdir, "panel-herc-art.png"), 720, 348, art)
        else:
            s = scale(rgb, 1, 2.4)
            s = [[px for px in row for _ in range(2)] for row in s]
            write_png(os.path.join(outdir, "panel-cga.png"), 640, 480, s)
            write_png(os.path.join(outdir, "panel-cga-1x.png"), 320, 200, rgb)
    # the colour source (16 colours) at both resolutions, and the planar asset
    for adapter, lay in (("herc", "herc"), ("p16", "lo")):
        A = ADAPTERS[adapter]
        c, inst, labels = build(adapter)
        rgb = [[DAC_RGB[RT.ROLE[MATERIALS[m][1]]] for m in row] for row in c.px]
        name = "panel-src-herc.png" if adapter == "herc" else "panel-p16.png"
        if adapter == "herc":
            write_png(os.path.join(outdir, name), 720, 540, scale(rgb, 1, 540 / 348))
        else:
            s = scale(rgb, 1, 2.4)
            write_png(os.path.join(outdir, name), 640, 480,
                      [[px for px in row for _ in range(2)] for row in s])
    print("rrpanel: previews in %s" % outdir)


def selfcheck():
    sizes = emit(os.path.join(ROOT, "build", "rrgen"))
    print("rrpanel: selfcheck PASS, streams %s" % sizes)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--emit", metavar="DIR")
    ap.add_argument("--png", metavar="DIR", nargs="?", const=os.path.join(ROOT, "build", "rrpanel"))
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.emit:
        s = emit(a.emit)
        print("rrpanel: %s" % ", ".join("%s %d bytes" % kv for kv in sorted(s.items())))
    if a.png:
        previews(a.png)
    if a.selfcheck:
        selfcheck()
    if not (a.emit or a.png or a.selfcheck):
        ap.print_help()


if __name__ == "__main__":
    main()
