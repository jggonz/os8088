#!/usr/bin/env python3
"""rrpanel.py - Regulus Run's cockpit: the art SOURCE and its converter
(docs/REGULUS-SPEC.md 13; docs/plans/completed/REGULUS-COMBAT-PLAN.md 3.2, 3.4).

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
TS_ROUTE = 7           # the POWER ROUTING (REGULUS-SPEC 19.2): SHD BAL WPN off
                       # RRSX_ROUTE, the active one INVERSE (a cell with bit 7
                       # set draws inverted: 13.4) - URGENT (13.3)
TS_GAUGE = 11          # THE SHARED GAUGE's label (13.3.1, RR_ABI 45): JMP DRW HOT CHG
TS_CRED, TS_SYS, TS_CARGO = 8, 9, 10   # the status strip (13.2): the run's
                       # credits, "SYSTEM - PLACE", the hold's load
TS_JUMP = 12           # THE FUEL INSTRUMENTS (13.3.2, RR_ABI 50): the JUMP
                       # tank's pips - RRSX_JCAP cells, the first RRSX_JFUEL
                       # filled (RP_PIPF), the rest empty outlines (RP_PIPE)
RP_PIPF, RP_PIPE = 0x7B, 0x7C   # a pip's cell codes (past 'z': no letter's)
TS_UTIL0, TS_UTIL1 = 13, 14     # THE UTILITY LAMPS (13.3.4, RR_ABI 79): a slot's
                       # lamp - RRSX_UTIL's nibble: its label, INVERSE when
                       # LIT - URGENT (13.3), each in a little well either
                       # side of the scanner's top
TS_TIER = 15           # THE TARGET'S TIER (13.3, 2026-12-13): "T0".."T7" and "TS" (END, 8),
                       # right in the TARGET well beside the name - FLT's
                       # FS_etier off STATE (NAV's scan reads it so), only
                       # with a SHIP targeted (vid_tgt); blank otherwise
ULAMP = ("   ", "MNT", "JAM", "BRN", "THS", "RPV")   # (rrsim RRUL_*)


def util_cells(nib):
    """A lamp's three cells (rrvidhud vid_format's TS_UTIL0/1): its label
    by bits 0-2 (blank past the table), bit 7 set on each when LIT (bit 3)."""
    lab = ULAMP[nib & 7] if nib & 7 < len(ULAMP) else "   "
    return [ord(c) | (0x80 if nib & 8 and nib & 7 else 0) for c in lab]


def ammo_text(gun, alt, flares, n):
    """TS_AMMO's cells (13.3; rrvidhud vid_format's TS_AMMO, 2026-12-16):
    the GUN mount's rounds "R<n>" when it is fed (RRSX_PAMMO, 0FFh on
    energy: none), the ALT's "M<d>" ("-" on energy, shown only with no fed
    gun: the owner's "take the space of M"), the flares "F<d>" - a digit
    each, 9 at most - joined by spaces, squeezed out when that passes the
    field's n cells, and the R as well when that still does (the 320-pixel
    screens' 7: "R37M2F5", "240M2F5"; Hercules' 10 has room for them all)."""
    dig = lambda v: '-' if v == 0xFF else str(min(v, 9))
    t = []
    if gun != 0xFF:
        t.append('R%d' % gun)
    if gun == 0xFF or alt != 0xFF:
        t.append('M' + dig(alt))
    t.append('F' + dig(flares))
    a = ' '.join(t)
    if len(a) > n:
        a = ''.join(t)
    if len(a) > n:
        a = a[1:]
    return a.ljust(n)


def pips_cells(jfuel, jcap, low, n=None):
    """TS_JUMP's cells (13.3.2): jcap pips to the field's n cells, the first
    jfuel filled; F1's RRFU_JLOW a '!' in the cell after the last pip
    when the field has one (VID's vid_fstrip, .f3s)."""
    n = JPIPS if n is None else n
    c = min(jcap, n)
    out = [RP_PIPF if k < jfuel else RP_PIPE for k in range(c)]
    if low and c < n:
        out.append(ord('!'))
    return out
# a bar's source is the INSTRUMENT block's offset of its value; its maximum
# follows it (rrabi.inc RRSI_*). VID's copy (vid_iv) is the block, the NOTE
# and RRSX (13.1.1), then the words VID DERIVES from them at RP_DV: dw the
# HIT lamp (RRSX_PFLASH not 0), dw 1; dw the player's ARMOUR, dw its maximum;
# dw the target's, dw its maximum (RRSX_PARM, RRSX_EARM: RR_ABI 41). The
# SHARED GAUGE's bar (RR_ABI 45) is RRSX_GVAL against 255, read by VID's bar
# straight out of RRSX as the armour's are (no derived word): its source
# number RP_DV + 12 names it
RRSX_SIZE = 38         # (28 with the fuel cells, 36 with RRSX_LNAME: RR_ABI 50;
                       # 38 with RRSX_UTIL and RRSX_UNOTE: RR_ABI 79)
RP_DV = 40 + 22 + RRSX_SIZE
ARMOUR_MAX = 192        # rrsim ARMOUR_MAX: the gauge's full scale
SRC = {"speed": 4, "energy": 8, "shield": 12, "hull": 16, "eshield": 20, "ehull": 24,
       "hit": RP_DV, "armour": RP_DV + 4, "earmour": RP_DV + 8, "gauge": RP_DV + 12,
       "subspace": RP_DV + 16}     # (RR_ABI 50: RRSX_SFUEL against 255, as the gauge)
JPIPS = 12             # the JUMP field's cells: the most pips the cockpit draws
TEXTLEN = {TS_RANGE: 6, TS_NAME: 8, TS_MSG: 20, TS_FPS: 4,      # each <= RP_TEXTMAX (22)
           TS_AMMO: 7, TS_LOCK: 4, TS_WARN: 4, TS_ROUTE: 18,
           TS_CRED: 8, TS_SYS: 20, TS_CARGO: 7, TS_GAUGE: 3, TS_JUMP: JPIPS,
           TS_UTIL0: 3, TS_UTIL1: 3, TS_TIER: 2}
TEXTLEN_HERC = {TS_ROUTE: 21, TS_CRED: 7, TS_AMMO: 10}


def textlen(layout, src):
    return (TEXTLEN_HERC if layout == "herc" else {}).get(src, TEXTLEN[src])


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
# the PIPS (13.3.2): two glyphs past the font's 64, for the cell codes
# RP_PIPF and RP_PIPE (vid_sglyph maps them to entries 64 and 65)
SFONT_PIPS = ("... ### ### ### ...", "... ### #.# ### ...")
# ...and Hercules' 8x8 pair (VIDH's own: the kernel's glyphs stop at 95)
PIPS8 = ((0, 0x7E, 0x7E, 0x7E, 0x7E, 0x7E, 0x7E, 0),
         (0, 0x7E, 0x42, 0x42, 0x42, 0x42, 0x7E, 0))


def sfont_rows(ch):
    """A character's six rows as 4-bit nibbles (bit 3 the cell's left pixel)."""
    o = ord(ch) & 0x7F
    if o in (RP_PIPF, RP_PIPE):
        g = SFONT_PIPS[o - RP_PIPF]
    else:
        o = ord(chr(o).upper())
        g = SFONT.get(chr(o) if 32 <= o < 96 else "?")
    rows = [sum(8 >> k for k, c in enumerate(r) if c == "#") for r in g.split()]
    return rows + [0]


def sfont_bytes():
    """rp_sfont: 66 glyphs x 3 bytes - rows 0/1, 2/3, 4/5 as high/low nibbles:
    32..95, then the two pips (RP_PIPF, RP_PIPE)."""
    out = bytearray()
    for o in list(range(32, 96)) + [RP_PIPF, RP_PIPE]:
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
            ("mag", ("orange", "black")), ("inv", ("black", "cyan")),
            ("fail", ("red2", "black"))],
}
# (REGULUS-SPEC 15.5.1, 2026-12-12) an ALARM note's combo - SAVE FAILED, RUN
# SAVE FAILED: RED where there is one (CGA's red is its colour 2, the
# palette's magenta, the cockpit's `red`), REVERSE on the 1bpp Hercules - VID's
# RP_CFH / RP_CFC / RP_CFP
FAIL_COMBO = {"herc": "inv", "cga": "mag", "p16": "fail"}
# the scanner's dot: front (the enemy ahead of the nose) and back, as rows of
# pixels ('#'), coloured. Hercules distinguishes them by SHAPE (solid, ring),
# CGA by shape and colour.
# Then (RR_ABI 95, REGULUS-SPEC 13.5.1) a CARGO POD's, front and back: a
# PLUS ahead and its four corners behind - a shape of its own on every
# adapter; white on CGA (the scope's own lines are cyan, and a pod dead
# behind sits on their cross), cyan in mode 0Dh (its scope is green). VID
# takes a pod's at +16 (RRSIF_POD).
DOTS = {
    "herc": [(["######", "######", "######"], 1), (["######", "#....#", "######"], 1),
             (["..##..", "######", "..##.."], 1), (["##..##", "......", "##..##"], 1)],
    "cga": [(["###", "###", "###"], 3), (["###", "#.#", "###"], 2),
            ([".#.", "###", ".#."], 3), (["#.#", "...", "#.#"], 3)],
    "p16": [(["###", "###", "###"], "yellow"), (["###", "#.#", "###"], "red2"),
            ([".#.", "###", ".#."], "cyan"), (["#.#", "...", "#.#"], "cyan")],
}


# =====================================================================
# THE SHIPS' MATERIALS (REGULUS-SPEC 13.2.1): seams, bolts and each ship's
# surfaces. Same shape as MATERIALS; a TEXTURED material is (name, None,
# tex, base) - its pixel at (x, y) is tex(x & 7, y & 7)'s material, or base's
# where tex answers None. THE 8x8 TILE RULE: every material is an 8x8 tile on
# the screen's grid on every adapter, so the run-entry composer
# (apps/regulus/rrckp.asm) fills any span from eight rows of card bytes.
# =====================================================================
SHIPMATS = [
    ("seamK",  "black",   (0x00, 0x00, 0x00, 0x00), (0, 0, 0)),
    ("seamW",  "grey3",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("seamC",  "cyan",    (0xFF, 0xFF, 0xFF, 0xFF), (1, 1, 0)),
    ("seamM",  "red2",    (0xFF, 0xFF, 0xFF, 0xFF), (2, 2, 0)),
    ("boltW",  "grey3",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("patch",  "grey2",   (0xEE, 0xBB, 0xEE, 0xBB), (0, 3, 10)),
    ("w3P",    "grey2",   (0xAA, 0x44, 0xAA, 0x11), (0, 3, 6)),
    ("w3R",    "orange",  (0x88, 0x22, 0x88, 0x22), (0, 2, 6)),
    ("w3D",    "orange",  (0xFF, 0xFF, 0xFF, 0xFF), (2, 2, 0)),
    ("k3P",    "grey3",   (0x80, 0x00, 0x08, 0x00), (0, 3, 3)),
    ("k3E",    "white",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("m3P",    "red1",    (0xEE, 0xBB, 0xEE, 0xBB), (0, 2, 10)),
    ("m3A",    "grey1",   (0xFF, 0xDD, 0xFF, 0x77), (0, 3, 12)),
    ("p3P",    "violet1", (0x00, 0x00, 0x00, 0x00), (0, 2, 4)),
    ("p3S",    "violet2", (0xFF, 0xFF, 0xFF, 0xFF), (2, 2, 0)),
    ("a3P",    "green1",  (0x88, 0x22, 0x88, 0x22), (0, 1, 6)),
    ("a3B",    "grey2",   (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("a3H",    "yellow",  (0xFF, 0xFF, 0xFF, 0xFF), (3, 3, 0)),
    ("l3P",    "steel1",  (0x00, 0x00, 0x00, 0x00), (0, 1, 2)),
    ("l3R",    "cyan",    (0xFF, 0xFF, 0xFF, 0xFF), (1, 1, 0)),
    ("l3L",    "green2",  (0xFF, 0xFF, 0xFF, 0xFF), (1, 1, 0)),
    ("g3A",    "orange",  (0xAA, 0x55, 0xAA, 0x55), (0, 2, 8)),
    ("g3B",    "grey2",   (0x00, 0x44, 0x00, 0x11), (0, 3, 4)),
    ("g3C",    "violet2", (0xFF, 0x00, 0xFF, 0x00), (0, 1, 10)),
    # each ship's canopy-frame base (the ship's on every adapter: factions
    # colour the NPC ships, never the cockpit - the owner, revision 4)
    ("w3F",    "grey1",   (0x88, 0x00, 0x88, 0x00), (0, 3, 5)),
    ("k3F",    "grey3",   (0x80, 0x00, 0x00, 0x00), (0, 3, 2)),
    ("m3F",    "grey1",   (0xFF, 0x99, 0xFF, 0x99), (0, 2, 10)),
    ("p3F",    "violet1", (0x00, 0x22, 0x00, 0x88), (0, 2, 4)),
    ("a3F",    "green1",  (0xCC, 0xCC, 0x33, 0x33), (0, 3, 8)),
    ("l3F",    "steel1",  (0x00, 0x00, 0x00, 0x00), (0, 1, 2)),
    ("g3F",    "orange",  (0x44, 0x00, 0x11, 0x00), (0, 2, 5)),
]
for _row in SHIPMATS:
    MATERIALS.append(_row)
    MAT[_row[0]] = len(MATERIALS) - 1

SHIPS = ("wren", "kite", "corsair", "mastiff", "pilgrim", "atlas", "lantern", "magpie")
# rrship.py's class order (WREN 0 .. MAGPIE 7) is this tuple's: the composer
# is handed RRSN_PLAYER and takes the ship row of that number


def _tex(kind):
    """A ship's SEAM texture over its surfaces, 8x8-periodic (the tile rule;
    revision 5's WREN, MASTIFF and MAGPIE tiles)."""
    return {
        "drip": lambda x, y: "seamK" if y == 0 else ("w3D" if x == 5 and y in (1, 2, 3) else None),
        "plate": lambda x, y: "seamK" if (x == 0 and y < 8) or y == 0 else None,
        "diag": lambda x, y: "p3S" if (x + y) % 8 == 0 else None,
        "hband": lambda x, y: "a3B" if y % 4 == 0 else ("seamK" if y % 4 == 1 else None),
        "vrib": lambda x, y: "l3R" if x == 0 else None,
        "blocks": lambda x, y: "seamK" if y == 0 or x == 0 else "g3A",
        None: lambda x, y: None,
    }[kind]


SHIP3 = {   # P: the panel faces' base, F: the canopy frame's, tex: the seams
    "wren":    dict(P="w3P", F="w3F", tex="drip"),
    "kite":    dict(P="k3P", F="k3F", tex=None),
    "corsair": dict(P="frame2", F="frame", tex=None),
    "mastiff": dict(P="m3P", F="m3F", tex="plate"),
    "pilgrim": dict(P="p3P", F="p3F", tex="diag"),
    "atlas":   dict(P="a3P", F="a3F", tex="hband"),
    "lantern": dict(P="l3P", F="l3F", tex="vrib"),
    "magpie":  dict(P="g3B", F="g3F", tex="blocks"),
}
# the textured surfaces: "P.ship" (the panels' faces) and "F.ship" (the
# canopy metal and the struts) - the layout draws SLOT_P / SLOT_F and the
# composer maps them through the picked ship's row
TEXMAT = {}
for _s in SHIPS:
    for _k in ("P", "F"):
        MATERIALS.append(("%s.%s" % (_k, _s), None, _tex(SHIP3[_s]["tex"]), SHIP3[_s][_k]))
        MAT["%s.%s" % (_k, _s)] = len(MATERIALS) - 1
SLOT_P, SLOT_F = 254, 255       # what the layout draws its surfaces in
SURFACES = ({MAT[n] for n in ("frame", "frame2", "console", "strut", "glass", "star")}
            | {MAT[n] for n, *_ in SHIPMATS}
            | {MAT["%s.%s" % (k, s)] for s in SHIPS for k in "PF"} | {SLOT_P, SLOT_F})


# =====================================================================
# the canvas: a material a pixel, and a RECORD of the drawing as the
# composer's ops (REGULUS-SPEC 13.2.1): every outermost call is one op -
# RECT, or its pixels as spans
# =====================================================================
def _mi(m):
    return MAT[m] if isinstance(m, str) else m


class Canvas:
    def __init__(self, w, h, view):
        self.w, self.h, self.view = w, h, view
        self.px = [bytearray(w) for _ in range(h)]
        self.ops = []           # ("rect", x, y, w, h, m) | ("pix", m, {(x, y)})
        self._d = 0
        self._pix = None
        self.mask = None        # a guard's snapshot of where art may land
        self.tgrid = 4

    def _begin(self):
        if self._d == 0:
            self._pix = {}
        self._d += 1

    def _end(self):
        self._d -= 1
        if self._d == 0:
            by = {}
            for (x, y), m in self._pix.items():
                by.setdefault(m, []).append((x, y))
            for m, pts in by.items():
                self.ops.append(("pix", m, pts))
            self._pix = None

    def _set(self, x, y, mi):
        if 0 <= x < self.w and 0 <= y < self.h:
            if self.mask is not None and not self.mask[y][x]:
                return
            self.px[y][x] = mi
            if self._pix is not None:
                self._pix[(x, y)] = mi

    def put(self, x, y, m):
        self._begin()
        self._set(int(x), int(y), _mi(m))
        self._end()

    def rect(self, x, y, w, h, m):
        mi = _mi(m)
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        whole = self.mask is None or all(all(self.mask[yy][x0:x1]) for yy in range(y0, y1))
        if whole and self._d == 0:
            for yy in range(y0, y1):
                self.px[yy][x0:x1] = bytes((mi,)) * (x1 - x0)
            self.ops.append(("rect", x0, y0, x1 - x0, y1 - y0, mi))
            return
        self._begin()
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                self._set(xx, yy, mi)
        self._end()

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
        self._begin()
        mi = _mi(m)
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        e = dx + dy
        while True:
            self._set(x0, y0, mi)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * e
            if e2 >= dy:
                e += dy
                x0 += sx
            if e2 <= dx:
                e += dx
                y0 += sy
        self._end()

    def poly(self, pts, m):
        """Even-odd fill sampled at pixel centres."""
        self._begin()
        mi = _mi(m)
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
                    self._set(x, y, mi)
        self._end()

    def ellipse(self, cx, cy, rx, ry, m, ring=False):
        """A filled ellipse, or (ring) its one-pixel outline."""
        self._begin()
        mi = _mi(m)
        if ring:
            n = int(4 * (rx + ry))
            for i in range(n):
                t = 2 * math.pi * i / n
                self._set(round(cx + rx * math.cos(t)), round(cy + ry * math.sin(t)), mi)
        else:
            for y in range(-ry, ry + 1):
                hw = rx * math.sqrt(max(0.0, 1 - (y / (ry + 0.5)) ** 2))
                for x in range(int(round(-hw)), int(round(hw)) + 1):
                    self._set(cx + x, cy + y, mi)
        self._end()

    def text(self, x, y, s, m, small=False):
        """A STENCIL: the ink of a string, in the small font (SFONT) or the
        in-tree 8x8 preview face - art, not an instrument."""
        self._begin()
        mi = _mi(m)
        g8 = None if small else font()
        for k, ch in enumerate(s):
            if small:
                rows = sfont_rows(ch)[:5]
                for r, bits in enumerate(rows):
                    for q in range(4):
                        if bits >> (3 - q) & 1:
                            self._set(x + 4 * k + q, y + r, mi)
            else:
                rows = g8.get(ord(ch.upper()), [0] * 8)
                for r, bits in enumerate(rows):
                    for q in range(8):
                        if bits >> (7 - q) & 1:
                            self._set(x + 8 * k + q, y + r, mi)
        self._end()

    def mirror(self, n0):
        """The ops since n0 again, mirrored left for right (x -> w - 1 - x):
        one MIRROR op for the composer when every pixel of it may land
        (the guard), else drawn as ops of their own."""
        W = self.w
        mops = []
        for op in self.ops[n0:]:
            if op[0] == "rect":
                _, x, y, w, h, m = op
                mops.append(("rect", W - x - w, y, w, h, m))
            else:
                mops.append(("pix", op[1], [(W - 1 - x, y) for x, y in op[2]]))
        ok = True
        if self.mask is not None:
            for op in mops:
                cells = ([(xx, yy) for yy in range(op[2], op[2] + op[4])
                          for xx in range(op[1], op[1] + op[3])] if op[0] == "rect" else op[2])
                if not all(self.mask[yy][xx] for xx, yy in cells):
                    ok = False
                    break
        if ok:
            for op in mops:
                if op[0] == "rect":
                    _, x, y, w, h, m = op
                    for yy in range(y, y + h):
                        self.px[yy][x:x + w] = bytes((m,)) * w
                else:
                    for xx, yy in op[2]:
                        self.px[yy][xx] = op[1]
            self.ops.append(("mirror", n0))
            return
        for op in mops:
            if op[0] == "rect":
                self.rect(*op[1:])
            else:
                self._begin()
                for xx, yy in op[2]:
                    self._set(xx, yy, op[1])
                self._end()

    def copypx(self, x, y, xs, ys):
        """The pixel at (xs, ys) copied to (x, y): a well's cut corner."""
        self.put(x, y, self.px[ys][xs])

    class _Guard:
        def __init__(self, c):
            self.c = c

        def __enter__(self):
            self.c.mask = [[v in SURFACES for v in r] for r in self.c.px]
            return self.c

        def __exit__(self, *a):
            self.c.mask = None

    def guard(self):
        """Ship art may only land on SURFACES: never on a well, a bevel edge,
        a rim, a gauge or a label's ground."""
        return Canvas._Guard(self)


# =====================================================================
# THE ART. Each layout draws its cockpit (the surfaces in SLOT_P / SLOT_F)
# and returns (instruments, labels); then the SHIP's art goes on it,
# guarded. Coordinates are pixels and rows of its own screen.
# The owner's approved layout (2026-12-07, the cockpit mock-ups' revision 2
# "combined3"): status strip (CGA, VGA) / bevelled bow wells (Hercules),
# the message line clear of the panels, the lower panels 8 px (Hercules 16)
# in, OWN's bars down 4 and the HIT lamp under a gap, TGT mirroring OWN,
# ARMOUR a third gauge, the POWER ROUTING three fields, FPS off the panel.
# =====================================================================
LO_INSET, HERC_INSET = 8, 16
SYS_W = 20      # "NAME8 - NAME8": 19 characters at most, 20 cells
STRIP_LO = ((40, "CR", 48, 8), (120, None, 120, SYS_W), (216, "CGO", 232, 7))
STRIP_H = ((152, "CR", 176, 7), (280, None, 280, SYS_W), (488, "CGO", 520, 7))
FPS_AT = {"lo": (296, 1), "herc": (680, 4)}
# THE FUEL INSTRUMENTS (13.3.2, RR_ABI 50; the owner's placement C, 2026-12-07):
# either side of the message line, on its rows - JMP and the jump tank's pips
# on the left, SUB and the subspace bar on the right. Per form: the left well
# (x0, x1; the right one is its mirror about the screen's middle), the rows,
# the JMP label's x and the pips' (JPIPS cells), the SUB label's x and the
# bar's x and length. The wells are the SHIP's (fuel_lo, fuel_herc): its
# shape, its trim; the instruments and the labels' places are the form's
FUEL = {"lo": dict(wl=(4, 73), rows=(141, 151), jlab=8, jx=24, slab=250, sx=266, slen=46),
        "herc": dict(wl=(120, 263), rows=(244, 257), jlab=128, jx=160, slab=464, sx=496,
                     slen=96)}


def herc_layout(c):
    W, H = c.w, c.h
    vx, vy, vw, vh = c.view
    inst, labels = [], []
    ins = HERC_INSET
    c.rect(0, 0, W, H, "console")
    n0 = len(c.ops)
    c.poly([(0, 0), (vx - 14, 0), (vx - 14, 40), (0, 96)], "glass")
    c._begin()
    for sx, sy_ in ((14, 10), (52, 22), (88, 8), (30, 48), (101, 31), (64, 60), (9, 79)):
        if sy_ < 96 - sx * 56 / (vx - 14):
            c._set(sx, sy_, MAT["star"])
    c._end()
    c.mirror(n0)
    # the canopy bow across the top, and the frame round the view
    c.rect(vx - 14, 0, vw + 28, vy, SLOT_F)
    c.hline(vx - 14, vx + vw + 13, 0, "hilite")
    c.rect(vx - 14, vy, 14, vh + 16, SLOT_F)
    c.rect(vx + vw, vy, 14, vh + 16, SLOT_F)
    c.rect(vx - 14, vy + vh, vw + 28, 16, SLOT_F)
    c.vline(vx - 14, 0, vy + vh + 15, "hilite")
    c.vline(vx + vw + 13, 0, vy + vh + 15, "shade")
    c.frame(vx - 1, vy - 1, vw + 2, vh + 2, "rim")
    c.frame(vx - 3, vy - 3, vw + 6, vh + 6, "shade")
    for x, y in ((vx - 9, vy + 6), (vx + vw + 6, vy + 6),
                 (vx - 9, vy + vh - 8), (vx + vw + 6, vy + vh - 8)):
        c.rect(x, y, 3, 2, "rivet")
    sy = vy + vh + 16
    c.hline(0, W - 1, sy, "hilite")
    c.hline(0, W - 1, sy + 1, "mid")
    # the side consoles: a portrait, the HIT lamp under a gap (OWN), three
    # gauges SHD ARM HUL
    gy0, gy1 = 176, 222
    ty0 = 122
    for side, (srcs, title) in enumerate(((("shield", "armour", "hull"), "OWN"),
                                          (("eshield", "earmour", "ehull"), "TGT"))):
        bx = 16 if side == 0 else W - 16 - 104
        c.bevel(bx - 6, ty0 - 22, 116, gy1 - ty0 + 42, SLOT_P, "hilite", "shade")
        c.bevel(bx + 32, ty0 - 18, 40, 12, "well", "hilite", "shade", sunken=True)
        labels.append((bx + 40, ty0 - 16, "norm", title))
        px, py = PORTRAIT_AT["herc"][side]
        c.frame(px - 1, py - 1, 50, 46, "rim")
        c.rect(px, py, 48, 44, "well")
        if side == 0:
            c.rect(px - 1, py + 48, 50, 3, "well")
            inst.insert(0, dict(type=IT_HBAR, src=SRC["hit"], x=px - 1, y=py + 48, len=50, h=3,
                                fill="lampon", track="lampoff"))
        for k in range(3):
            gx = bx + 8 + k * 32
            c.bevel(gx - 4, gy0 - 2, 24, gy1 - gy0 + 5, "well", "hilite", "shade", sunken=True)
            inst.append(dict(type=IT_VBAR, src=SRC[srcs[k]], x=gx, y=gy0, len=gy1 - gy0 + 1,
                             w=2, fill=("solid", "half", "seg")[k], track="vtrack"))
            labels.append((gx, gy1 + 8, "norm", ("SHD", "ARM", "HUL")[k]))
    # the main console
    cy0 = sy + 4
    mx = vx + vw // 2 - 10 * 8
    c.bevel(mx - 8, cy0, 176, 14, "well", "shade", "hilite", sunken=False)
    c.frame(mx - 7, cy0 + 1, 174, 12, "shade")
    inst.append(dict(type=IT_TEXT, src=TS_MSG, x=mx, y=cy0 + 3, combo="norm"))
    # THE FUEL INSTRUMENTS (13.3.2): the wells are the ship's (fuel_herc)
    f = FUEL["herc"]
    assert f["rows"] == (cy0, cy0 + 13), "the fuel wells are the message well's rows"
    labels.append((f["jlab"], cy0 + 3, "norm", "JMP"))
    inst.append(dict(type=IT_TEXT, src=TS_JUMP, x=f["jx"], y=cy0 + 3, combo="norm"))
    labels.append((f["slab"], cy0 + 3, "norm", "SUB"))
    inst.append(dict(type=IT_HBAR, src=SRC["subspace"], x=f["sx"], y=cy0 + 4, len=f["slen"],
                     h=6, fill="solid", track="track"))
    # the left block: speed, energy, the power routing
    lx, ly = 24 + ins, cy0 + 28     # (cy0 + 26 until the fuel wells: RR_ABI 50)
    c.bevel(lx - 12, ly - 14, 248, 72, SLOT_P, "hilite", "shade")
    ly0 = ly - 6
    for k, (nm, src, fill) in enumerate((("SPD", "speed", "solid"), ("NRG", "energy", "half"))):
        y = ly0 + k * 20
        labels.append((lx, y + 2, "norm", nm))
        c.bevel(lx + 30, y - 1, 196, 14, "well", "hilite", "shade", sunken=True)
        inst.append(dict(type=IT_HBAR, src=SRC[src], x=lx + 32, y=y + 2, len=192, h=8,
                         fill=fill, track="track"))
    y = ly0 + 40
    labels.append((lx, y + 2, "norm", "PWR"))
    c.bevel(lx + 30, y - 1, 196, 14, "well", "hilite", "shade", sunken=True)
    inst.insert(1, dict(type=IT_TEXT, src=TS_ROUTE, x=lx + 40, y=y + 2, combo="norm"))
    # the scanner
    scx, scy = vx + vw // 2, cy0 + 62
    ry = 36
    rx = int(round(ry / 0.644))
    c.ellipse(scx, scy, rx + 12, ry + 8, SLOT_P)
    c.ellipse(scx, scy, rx + 12, ry + 8, "hilite", ring=True)
    c.ellipse(scx, scy, rx + 6, ry + 4, "scope")
    c.ellipse(scx, scy, rx + 6, ry + 4, "shade", ring=True)
    c.ellipse(scx, scy, rx, ry, "ring", ring=True)
    c.ellipse(scx, scy, rx // 2, ry // 2, "ring", ring=True)
    c._begin()
    for x in range(scx - rx, scx + rx + 1, 4):
        c._set(x, scy, MAT["tick"])
    for y in range(scy - ry, scy + ry + 1, 3):
        c._set(scx, y, MAT["tick"])
    c._end()
    c.rect(scx - 1, scy - 1, 3, 3, "tick")
    inst.append(dict(type=IT_SCAN, src=0, x=scx, y=scy, len=rx, ry=ry))
    # THE UTILITY LAMPS (13.3.4, RR_ABI 79): a sunken well each side of the
    # scanner's top, in the bay between the blocks - URGENT (after ROUTE)
    for k, lx_ in enumerate(ULAMP_AT["herc"]):
        c.bevel(lx_ - 3, cy0 + 16, 30, 12, "well", "hilite", "shade", sunken=True)
        inst.insert(1, dict(type=IT_TEXT, src=(TS_UTIL0, TS_UTIL1)[k], x=lx_, y=cy0 + 18,
                            combo="norm"))
    # the right block: the target, the readout
    tx, ty = 464 - ins, cy0 + 18    # (cy0 + 12 until the fuel wells: RR_ABI 50)
    c.formbox = (tx - 12, ty - 4, 248, 86)      # THE COMPACT SCAN's box (form_box)
    c.bevel(*c.formbox, SLOT_P, "hilite", "shade")
    c.bevel(tx - 4, ty + 2, 232, 16, "well", "hilite", "shade", sunken=True)
    labels.append((tx + 8, ty + 6, "norm", "TARGET"))
    inst.append(dict(type=IT_TEXT, src=TS_NAME, x=tx + 8 + 9 * 8, y=ty + 6, combo="norm"))
    c.bevel(tx - 4, ty + 26, 232, 16, "well", "hilite", "shade", sunken=True)
    labels.append((tx + 8, ty + 30, "norm", "RANGE"))
    inst.append(dict(type=IT_TEXT, src=TS_RANGE, x=tx + 8 + 9 * 8, y=ty + 30, combo="norm"))
    # THE TIER (13.3, 2026-12-13): two cells right in the TARGET well, 12 px
    # in from its right edge as TARGET is from its left
    inst.append(dict(type=IT_TEXT, src=TS_TIER, x=tx + 228 - 12 - 2 * 8, y=ty + 6,
                     combo="norm"))
    c.bevel(tx - 4, ty + 48, 232, 14, "well", "hilite", "shade", sunken=True)
    inst.append(dict(type=IT_TEXT, src=TS_AMMO, x=tx + 8, y=ty + 51, combo="norm"))
    inst.insert(1, dict(type=IT_TEXT, src=TS_LOCK, x=tx + 96, y=ty + 51, combo="norm"))
    inst.insert(1, dict(type=IT_TEXT, src=TS_WARN, x=tx + 176, y=ty + 51, combo="norm"))
    c.bevel(tx - 4, ty + 64, 232, 12, "well", "hilite", "shade", sunken=True)
    # THE SHARED GAUGE (13.3.1, RR_ABI 45): its label, then its bar
    inst.append(dict(type=IT_TEXT, src=TS_GAUGE, x=tx + 8, y=ty + 66, combo="norm"))
    inst.append(dict(type=IT_HBAR, src=SRC["gauge"], x=tx + 40, y=ty + 67, len=176, h=6,
                     fill="solid", track="track"))
    # the freed outer strips
    for x0 in (0, W - ins):
        c.rect(x0, ly - 14, ins, 72, "console")
    # the bow: bevelled wells for credits, the system and the place, cargo
    # (arrangement B), each at its field's widest value
    for k, (x, lab, fx, n) in enumerate(STRIP_H):
        w = 8 * ((len(lab) + 1 if lab else 0) + n)
        c._wells = getattr(c, "_wells", []) + [(x, w)]
        if lab:
            labels.append((x, 4, "norm", lab))
        inst.append(dict(type=IT_TEXT, src=(TS_CRED, TS_SYS, TS_CARGO)[k], x=fx, y=4, combo="norm"))
    inst.append(dict(type=IT_TEXT, src=TS_FPS, x=FPS_AT["herc"][0], y=FPS_AT["herc"][1],
                     combo="norm"))
    return inst, labels


def herc_wells(c, ship):
    """Arrangement B's bevelled wells (rows 2-13), in the ship's shape."""
    shp = {"wren": "patch", "kite": "chev", "mastiff": "bolt", "pilgrim": "cut", "atlas": "plain",
           "lantern": "plain", "corsair": "plain", "magpie": None}[ship]
    for k, (x, w) in enumerate(c._wells):
        shape = shp or ("cut", "chev", "bolt")[k % 3]
        if shape == "chev":
            c._begin()
            for y in range(2, 14):
                d = 6 - (y - 2) // 2
                for xx in range(x - 6 - d, x + w + 6 + d):
                    c._set(xx, y, MAT["well"])
            c._end()
            c.line(x - 12, 2, x - 6, 13, "k3E")
            c.line(x + w + 11, 2, x + w + 5, 13, "k3E")
            continue
        c.bevel(x - 6, 2, w + 12, 12, "well", "shade", "hilite", sunken=False)
        c.frame(x - 5, 3, w + 10, 10, "shade")
        if shape == "cut":
            for xx, yy in ((x - 6, 2), (x - 5, 2), (x - 6, 3), (x + w + 5, 2), (x + w + 4, 2),
                           (x + w + 5, 3), (x - 6, 13), (x - 5, 13), (x - 6, 12), (x + w + 5, 13),
                           (x + w + 4, 13), (x + w + 5, 12)):
                c.copypx(xx, yy, xx - 1 if xx < x else xx + 1, yy)
        elif shape == "bolt":
            c.frame(x - 8, 1, w + 16, 14, "seamK")
            for xx in (x - 16, x + w + 11):
                c.rect(xx, 4, 5, 5, "boltW")
                c.rect(xx + 2, 7, 3, 2, "seamK")
        elif shape == "patch":
            for xx in (x - 14, x + w + 7):
                c.rect(xx, 2, 7, 12, "patch")
                c.frame(xx, 2, 7, 12, "seamK")
                c.put(xx + 3, 4, "rivet")
                c.put(xx + 3, 10, "rivet")
        else:
            for xx in (x - 10, x + w + 7):
                c.rect(xx, 6, 2, 2, "rivet")


def fuel_herc(c, ship):
    """THE FUEL WELLS on Hercules (13.3.2), in the shape of the ship's bow
    wells (herc_wells), with its trim in the console band beside them (rows
    242-257, out to the screen's edge). The labels are the layout's."""
    W = c.w
    r0, r1 = FUEL["herc"]["rows"]
    shp = {"wren": "patch", "kite": "chev", "mastiff": "bolt", "pilgrim": "cut", "atlas": "plain",
           "lantern": "plain", "corsair": "plain", "magpie": None}[ship]
    (l0, l1), _ = fuel_wells("herc", W)
    with c.guard():                    # the band out to the edge, both sides
        n0 = len(c.ops)
        if ship == "atlas":
            for x in range(0, l0 - 12, 16):
                c.rect(x, r0 + 2, 8, 10, "a3H")
        elif ship == "lantern":
            c.hline(0, l0 - 10, r0 + 7, "l3R")
            for x in range(0, l0 - 10, 8):
                c.vline(x, r0 + (5 if x % 32 else 3), r0 + (9 if x % 32 else 11), "l3R")
        elif ship == "kite":
            for x in range(4, l0 - 16, 12):
                c.line(x, r0 + 2, x + 5, r0 + 7, "k3E")
                c.line(x + 5, r0 + 7, x, r0 + 12, "k3E")
        elif ship == "pilgrim":
            c.rect(16, r0 + 2, 30, 10, "p3S")
            c.rect(60, r0 + 2, 14, 10, "p3S")
        elif ship == "mastiff":
            c.rect(0, r0 - 1, l0 - 2, r1 - r0 + 3, "m3A")
            c.hline(0, l0 - 3, r0 - 1, "seamM")
            for x in range(6, l0 - 24, 20):
                c.rect(x, r0 + 4, 5, 5, "boltW")
                c.rect(x + 2, r0 + 7, 3, 2, "seamK")
        elif ship == "wren":
            c.rect(40, r0 + 3, 18, 8, "w3R")
            for x in (12, 76, 100):
                c.rect(x, r0 + 5 + (x % 3), 3, 2, "rivet")
        elif ship == "magpie":
            c.rect(20, r0 + 1, 36, 12, "g3A")
            c.frame(20, r0 + 1, 36, 12, "seamK")
            c.rect(66, r0 + 2, 30, 10, "g3C")
            c.frame(66, r0 + 2, 30, 10, "seamK")
        else:                          # CORSAIR: a row of rivets
            for x in range(8, l0 - 12, 24):
                c.rect(x, r0 + 6, 3, 2, "rivet")
        c.mirror(n0)
    for k, (x0, x1) in enumerate(fuel_wells("herc", W)):
        w, h = x1 - x0 + 1, r1 - r0 + 1
        shape = shp or ("cut", "bolt")[k]
        if shape == "chev":
            c._begin()
            for y in range(r0, r1 + 1):
                d = 6 - (y - r0) // 2
                for xx in range(x0 - d, x1 + d + 1):
                    c._set(xx, y, MAT["well"])
            c._end()
            c.line(x0 - 12, r0, x0 - 5, r1, "k3E")
            c.line(x1 + 12, r0, x1 + 5, r1, "k3E")
            continue
        c.bevel(x0, r0, w, h, "well", "shade", "hilite", sunken=False)
        c.frame(x0 + 1, r0 + 1, w - 2, h - 2, "shade")
        if shape == "cut":
            for xx, yy in ((x0, r0), (x0 + 1, r0), (x0, r0 + 1), (x1, r0), (x1 - 1, r0),
                           (x1, r0 + 1), (x0, r1), (x0 + 1, r1), (x0, r1 - 1), (x1, r1),
                           (x1 - 1, r1), (x1, r1 - 1)):
                c.copypx(xx, yy, xx - 2 if xx < x0 + 4 else xx + 2, yy)
        elif shape == "bolt":
            c.frame(x0 - 2, r0 - 1, w + 4, h + 2, "seamK")
            for xx in (x0 - 10, x1 + 6):
                c.rect(xx, r0 + 4, 5, 5, "boltW")
                c.rect(xx + 2, r0 + 7, 3, 2, "seamK")
        elif shape == "patch":
            for xx in (x0 - 8, x1 + 2):
                c.rect(xx, r0, 7, h, "patch")
                c.frame(xx, r0, 7, h, "seamK")
                c.put(xx + 3, r0 + 2, "rivet")
                c.put(xx + 3, r1 - 2, "rivet")
        else:
            for xx in (x0 - 5, x1 + 4):
                c.rect(xx, r0 + 6, 2, 2, "rivet")


def ship_herc(c, ship):
    W, H = c.w, c.h
    vx, vy, vw, vh = c.view
    E = vx - 14
    with c.guard():
        n0 = len(c.ops)
        for side in (0,):           # (side 1 is side 0 MIRRORED: Canvas.mirror)
            def X(x):
                return x if side == 0 else W - 1 - x
            if ship == "corsair":
                st = [(X(E), 32), (X(E), 50), (X(0), 112), (X(0), 90)]
                c.poly(st, SLOT_F)
                c.line(*st[0], *st[3], "hilite")
                c.line(*st[1], *st[2], "shade")
            elif ship == "wren":    # a bent strut, a welded plate, a crack in the glass
                st = [(X(E), 34), (X(E), 50), (X(60), 74), (X(0), 112), (X(0), 92), (X(60), 60)]
                c.poly(st, "w3P")
                c.line(X(E), 34, X(60), 60, "hilite")
                c.line(X(60), 60, X(0), 92, "hilite")
                c.line(X(E), 50, X(60), 74, "shade")
                c.line(X(60), 74, X(0), 112, "shade")
                px0 = min(X(50), X(74))
                c.rect(px0, 56, 25, 22, "patch")
                c.frame(px0, 56, 25, 22, "seamK")
                for dx, dy in ((3, 3), (20, 3), (3, 18), (20, 18)):
                    c.put(px0 + dx, 56 + dy, "rivet")
                pts = [(16, 6), (28, 16), (24, 22), (38, 30), (44, 28)]
                for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                    c.line(X(x0), y0, X(x1), y1, "seamW")
            elif ship == "kite":    # two thin struts, all glass
                for y0 in (36, 46):
                    c.poly([(X(E), y0), (X(E), y0 + 3), (X(0), y0 + 63), (X(0), y0 + 60)], "k3E")
            elif ship == "mastiff":  # a massive strut, a row of bolts
                st = [(X(E), 18), (X(E), 62), (X(0), 126), (X(0), 78)]
                c.poly(st, "m3A")
                c.line(*st[0], *st[3], "hilite")
                c.line(*st[1], *st[2], "shade")
                for k in range(6):
                    x = 10 + 20 * k
                    y = 102 - x * 62 // 122
                    c.rect(min(X(x), X(x + 4)), y - 2, 5, 5, "boltW")
                    c.rect(min(X(x + 2), X(x + 4)), y + 1, 3, 2, "seamK")
            elif ship == "pilgrim":  # strut + a horizontal mullion: a cab window
                st = [(X(E), 32), (X(E), 50), (X(0), 112), (X(0), 90)]
                c.poly(st, "p3P")
                for k in range(0, 140, 6):
                    c.line(X(k), 112 - k * 62 // 122, X(k + 8), 90 - (k + 8) * 58 // 122, "p3S")
                c.line(*st[0], *st[3], "hilite")
                c.line(*st[1], *st[2], "shade")
                c.rect(min(X(0), X(E - 1)), 30, E, 4, "p3S")
                c.hline(X(0), X(E - 1), 30, "hilite")
                c.text(min(X(20), X(60)), 40, "PG-07", "p3S")
            elif ship == "atlas":    # a heavy beam with straight hazard bands
                st = [(X(E), 22), (X(E), 60), (X(0), 122), (X(0), 82)]
                c.poly(st, "a3P")
                for k in range(0, E, 16):
                    c._begin()
                    for kk in range(8):
                        x = k + kk
                        for y in range(122 - x * 62 // 122 - 38, 122 - x * 62 // 122 - 1):
                            c._set(X(x), y, MAT["a3H"])
                    c._end()
                c.line(*st[0], *st[3], "hilite")
                c.line(*st[1], *st[2], "shade")
            elif ship == "lantern":  # a fan of thin ribs: a sensor dome's lattice
                for yb in (24, 56, 88, 118):
                    c.line(X(E), 40, X(0), yb, "l3R")
                    c.line(X(E), 41, X(0), yb + 1, "l3R")
                c.ellipse(X(E), 40, 70, 46, "l3R", ring=True)
                for k in range(0, E, 8):
                    c.vline(X(k), 0, 3 if k % 32 else 6, "l3R")
                c.ellipse(X(40), 50, 10, 7, "seamK")
                c.ellipse(X(40), 50, 10, 7, "l3R", ring=True)
                c.ellipse(X(40), 50, 4, 3, "l3L", ring=True)
            elif ship == "magpie":   # strut + a grapple claw on a cable
                st = [(X(E), 32), (X(E), 50), (X(0), 112), (X(0), 90)]
                c.poly(st, "g3A")
                c.line(*st[0], *st[3], "hilite")
                c.line(*st[1], *st[2], "shade")
                c.rect(min(X(70), X(96)), 52, 27, 14, "g3C")
                c.frame(min(X(70), X(96)), 52, 27, 14, "seamK")
                cx = 40
                c.vline(X(cx), 0, 30, "seamW")
                c.line(X(cx), 30, X(cx - 9), 40, "seamW")
                c.line(X(cx), 30, X(cx + 9), 40, "seamW")
                c.line(X(cx - 9), 40, X(cx - 5), 45, "seamW")
                c.line(X(cx + 9), 40, X(cx + 5), 45, "seamW")
                c.rect(min(X(cx - 2), X(cx + 2)), 28, 5, 3, "seamW")
        c.mirror(n0)
        # the console's free strips beside the lower blocks
        for x0 in (0, W - 10):
            if ship == "atlas":
                for y in range(250, 340, 8):
                    c.rect(x0, y, 10, 4, "a3H")
            elif ship == "mastiff":
                for y in range(252, 340, 14):
                    c.rect(x0 + 3, y, 5, 5, "boltW")
            elif ship == "pilgrim":
                for y in range(248, 344, 6):
                    c.line(x0, y, x0 + 9, y + 9, "p3S")
            elif ship == "lantern":
                for y in range(248, 344, 4):
                    c.hline(x0 + 2, x0 + (8 if y % 16 == 0 else 5), y, "l3R")
            elif ship == "kite":
                for y in range(252, 340, 12):
                    c.line(x0 + 1, y, x0 + 5, y + 4, "k3E")
                    c.line(x0 + 5, y + 4, x0 + 1, y + 8, "k3E")
    with c.guard():          # the bow, between and round the wells
        if ship == "atlas":
            for x in range(vx - 14, vx + vw + 14, 16):
                c.rect(x, 3, 8, 10, "a3H")
        elif ship == "lantern":
            c.hline(vx - 14, vx + vw + 13, 8, "l3R")
            for x in range(vx - 14, vx + vw + 14, 8):
                c.vline(x, 6 if x % 32 else 4, 10 if x % 32 else 12, "l3R")
        elif ship == "kite":
            c.hline(vx - 14, vx + vw + 13, 13, "k3E")
        elif ship == "pilgrim":
            for x0 in (vx - 10, 236, 444, 580):
                c.rect(x0, 3, 30 if x0 > 200 else 14, 10, "p3S")
        elif ship == "mastiff":
            c.hline(vx - 14, vx + vw + 13, 14, "seamM")
        elif ship == "wren":
            c.rect(250, 3, 18, 9, "w3R")
            c.rect(458, 4, 14, 7, "w3R")
            for x in (132, 236, 448, 590):
                c.rect(x, 5 + (x % 3), 3, 2, "rivet")
        elif ship == "magpie":
            c.rect(238, 2, 30, 12, "g3A")
            c.frame(238, 2, 30, 12, "seamK")
            c.rect(446, 3, 36, 10, "g3C")
            c.frame(446, 3, 36, 10, "seamK")
    herc_wells(c, ship)
    fuel_herc(c, ship)


def lo_layout(c):
    W, H = c.w, c.h
    vx, vy, vw, vh = c.view
    inst, labels = [], []
    ins = LO_INSET
    c.rect(0, 0, W, H, "console")
    # the canopy frame: the top strip and the posts either side of the view
    # (reading (ii): no white highlight on row 0, the strip's text centred)
    c.rect(0, 0, W, vy, SLOT_F)
    c.rect(0, 0, vx, vy + vh + 1, SLOT_F)
    c.rect(vx + vw, 0, W - vx - vw, vy + vh + 1, SLOT_F)
    for x in (104, 272):
        c.rect(x, 3, 2, 2, "rivet")
    c.frame(vx - 1, vy - 1, vw + 2, vh + 2, "rim")
    # the posts: OWN left, TGT right (its mirror, note 6 C), a portrait, the
    # HIT lamp under a gap (OWN), three gauges S A H
    g0, g1 = 60, 115
    ty0 = 22
    for side, srcs in enumerate((("shield", "armour", "hull"), ("eshield", "earmour", "ehull"))):
        bx = 0 if side == 0 else vx + vw + 1
        lx = 4 if side == 0 else vx + vw + 8
        c.bevel(bx, ty0 - 14, vx - 1, 118 - ty0 + 26, SLOT_P, "hilite", "shade")
        labels.append((4 if side == 0 else vx + vw + 4, ty0 - 12, ("white", "mag")[side],
                       ("OWN", "TGT")[side]))
        px, py = PORTRAIT_AT["lo"][side]
        c.frame(px - 1, py - 1, 26, 30, "shade")
        c.rect(px, py, 24, 28, "well")
        if side == 0:
            c.rect(px - 1, py + 31, 26, 3, "well")
            inst.insert(0, dict(type=IT_HBAR, src=SRC["hit"], x=px - 1, y=py + 31, len=26, h=3,
                                fill="lampon", track="lampoff"))
        for k, f in enumerate(("cyan", "white", "segw")):
            gx = lx + k * 8
            c.bevel(gx - 1, g0 - 1, 6, g1 - g0 + 3, "well", "shade", "hilite")
            inst.append(dict(type=IT_VBAR, src=SRC[srcs[k]], x=gx, y=g0, len=g1 - g0 + 1, w=1,
                             fill=f, track="vtrack"))
        c.rect(lx - 1, g1 + 3, 22, 7, "well")
        c.text(lx, g1 + 4, "S A H", "seamC", small=True)
    # the sill
    sy = vy + vh + 1
    c.hline(0, W - 1, sy + 1, "hilite")
    c.hline(0, W - 1, sy + 2, "mid")
    for side in (0, 1):
        c.rect(0 if side == 0 else vx + vw + 1, sy + 1, 31, 1, "hilite")
    # the message line (note 2 A: the text a row up, the blocks two down)
    mx = vx + vw // 2 - 10 * 8
    c.rect(mx - 4, sy + 4, 168, 11, "well")
    c.frame(mx - 4, sy + 4, 168, 11, "shade")
    inst.append(dict(type=IT_TEXT, src=TS_MSG, x=mx, y=sy + 5, combo="white"))
    # THE FUEL INSTRUMENTS (13.3.2): on the message well's rows; the wells
    # and the labels are the ship's art (fuel_lo)
    f = FUEL["lo"]
    assert f["rows"] == (sy + 4, sy + 14), "the fuel wells are the message well's rows"
    assert f["wl"][1] < mx - 4 and W - 1 - f["wl"][1] > mx + 163
    inst.append(dict(type=IT_STEXT, src=TS_JUMP, x=f["jx"], y=sy + 7, combo="white"))
    inst.append(dict(type=IT_HBAR, src=SRC["subspace"], x=f["sx"], y=sy + 7, len=f["slen"],
                     h=5, fill="white", track="track"))
    # the left block, 8 px in: speed, energy, the power routing
    ly = sy + 20
    c.bevel(ins, ly - 3, 112, 41, SLOT_P, "hilite", "shade")
    for k, (nm, src, fill) in enumerate((("SPD", "speed", "white"), ("NRG", "energy", "mag"))):
        y = ly + k * 12
        labels.append((ins + 4, y + 1, "cyan", nm))
        c.rect(ins + 31, y, 76, 10, "well")
        c.frame(ins + 31, y, 76, 10, "shade")
        inst.append(dict(type=IT_HBAR, src=SRC[src], x=ins + 32, y=y + 2, len=72, h=6,
                         fill=fill, track="track"))
    labels.append((ins + 4, ly + 25, "cyan", "PWR"))
    c.rect(ins + 31, ly + 24, 76, 10, "well")
    inst.insert(1, dict(type=IT_STEXT, src=TS_ROUTE, x=ins + 32, y=ly + 26, combo="cyan"))
    # the scanner (two down with the blocks)
    scx, scy = vx + vw // 2, ly + 18
    ry = 18
    rx = int(round(ry / 0.833))
    c.ellipse(scx, scy, rx + 6, ry + 4, SLOT_P)
    c.ellipse(scx, scy, rx + 6, ry + 4, "hilite", ring=True)
    c.ellipse(scx, scy, rx + 3, ry + 2, "scope")
    c.ellipse(scx, scy, rx, ry, "ring", ring=True)
    c.ellipse(scx, scy, rx // 2, ry // 2, "ring", ring=True)
    c.hline(scx - rx, scx + rx, scy, "tick")
    c.vline(scx, scy - ry, scy + ry, "tick")
    inst.append(dict(type=IT_SCAN, src=0, x=scx, y=scy, len=rx, ry=ry))
    # THE UTILITY LAMPS (13.3.4, RR_ABI 79): a well each side of the
    # scanner's top, in the bay between the blocks - URGENT (after ROUTE)
    for k, lx_ in enumerate(ULAMP_AT["lo"]):
        c.rect(lx_ - 1, ly - 3, 13, 7, "well")
        inst.insert(1, dict(type=IT_STEXT, src=(TS_UTIL0, TS_UTIL1)[k], x=lx_, y=ly - 2,
                            combo="cyan"))
    # the right block, 8 px in: the target, the readout
    tx = 208 - ins
    c.formbox = (tx - 4, ly - 3, 116, 41)       # THE COMPACT SCAN's box (form_box)
    c.bevel(*c.formbox, SLOT_P, "hilite", "shade")
    c.rect(tx, ly, 108, 10, "well")
    to = c.tgrid
    inst.append(dict(type=IT_TEXT, src=TS_NAME, x=tx + to, y=ly + 1, combo="mag"))
    c.rect(tx, ly + 12, 108, 10, "well")
    labels.append((tx + to, ly + 13, "cyan", "RNG"))
    inst.append(dict(type=IT_TEXT, src=TS_RANGE, x=tx + to + 4 * 8, y=ly + 13, combo="white"))
    # THE TIER (13.3, 2026-12-13): two cells right in the TARGET well, 4 px
    # in from its right edge - byte aligned at 4 and 8 px a byte alike
    inst.append(dict(type=IT_TEXT, src=TS_TIER, x=tx + 108 - 4 - 2 * 8, y=ly + 1, combo="mag"))
    c.rect(tx, ly + 25, 108, 10, "well")
    # (2026-12-16) the AMMO field 7 cells (the GUN's rounds: ammo_text), so
    # the three after it 8 px right (a text's x a multiple of 8: VP's
    # bytes), WARN's end 4 px short of the well's
    inst.append(dict(type=IT_STEXT, src=TS_AMMO, x=216 - ins, y=ly + 27, combo="white"))
    inst.insert(1, dict(type=IT_STEXT, src=TS_LOCK, x=248 - ins, y=ly + 27, combo="cyan"))
    inst.insert(1, dict(type=IT_STEXT, src=TS_WARN, x=296 - ins, y=ly + 27, combo="mag"))
    # THE SHARED GAUGE (13.3.1, RR_ABI 45): between LOCK and the warning
    inst.append(dict(type=IT_STEXT, src=TS_GAUGE, x=264 - ins, y=ly + 27, combo="cyan"))
    inst.append(dict(type=IT_HBAR, src=SRC["gauge"], x=278 - ins, y=ly + 28, len=16, h=4,
                     fill="white", track="track"))
    # the freed outer strips: the console, with a bolted edge
    for x0 in (0, W - ins):
        c.rect(x0, ly - 3, ins, 41, "console")
        c.vline(x0 + (ins - 1 if x0 == 0 else 0), ly - 3, ly + 37, "shade")
        for yy in range(ly + 1, ly + 36, 10):
            c.rect(x0 + ins // 2 - 1, yy, 2, 2, "rivet")
    c.hline(0, W - 1, H - 1, "shade")
    # the status strip's fields: CR and CGO labelled in the art (cyan, the
    # small font), the values VID's; the wells are the ship's (strip_lo)
    for k, (x, lab, fx, n) in enumerate(STRIP_LO):
        inst.append(dict(type=IT_STEXT, src=(TS_CRED, TS_SYS, TS_CARGO)[k], x=fx, y=1,
                         combo="white"))
    inst.append(dict(type=IT_STEXT, src=TS_FPS, x=FPS_AT["lo"][0], y=FPS_AT["lo"][1],
                     combo="cyan"))
    return inst, labels


def strip_lo(c, ship):
    W = c.w
    shp = {"wren": "patch", "kite": "chev", "mastiff": "bolt", "pilgrim": "cut",
           "atlas": "rect", "lantern": "rect", "magpie": None, "corsair": "rect"}[ship]
    with c.guard():         # between the wells first, so the wells cut it
        if ship == "atlas":
            for x in range(0, W, 8):
                c.rect(x, 1, 4, 5, "a3H")
        elif ship == "lantern":
            c.hline(0, W - 1, 3, "l3R")
            for x in range(0, W, 8):
                c.vline(x, 2, 4, "l3R")
        elif ship == "kite":
            for k in range(3):
                for xx in (84 + 8 * k, 235 - 8 * k):
                    s = 1 if xx < 160 else -1
                    c.line(xx, 1, xx + 3 * s, 3, "k3E")
                    c.line(xx + 3 * s, 3, xx, 5, "k3E")
        elif ship == "wren":
            for x in (8, 24, 86, 106, 262, 281):
                c.put(x, 3 if x % 3 else 2, "rivet")
            c.rect(94, 1, 12, 5, "w3R")
            c.rect(270, 2, 9, 4, "w3R")
        elif ship == "pilgrim":
            for x0 in (2, 80, 256):
                c.rect(x0, 1, 30, 5, "p3S")
        elif ship == "mastiff":
            c.hline(0, W - 1, 6, "seamM")
        elif ship == "magpie":
            c.rect(84, 1, 24, 6, "g3A")
            c.frame(84, 1, 24, 6, "seamK")
            c.rect(258, 0, 28, 7, "g3C")
            c.line(4, 1, 30, 5, "seamW")
    for k, (x, lab, fx, n) in enumerate(STRIP_LO):
        x0, x1 = x - 2, fx + 4 * n + 1
        r0, r1 = 0, 6
        s = shp or ("cut", "chev", "bolt", "patch")[k % 4]
        if s == "chev":
            c._begin()
            for y in range(r0, r1 + 1):
                d = 3 - (y - r0) // 2
                for xx in range(x0 - d, x1 + d + 1):
                    c._set(xx, y, MAT["well"])
            c._end()
        else:
            c.rect(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "well")
            if s == "cut":
                for xx, yy, n_ in ((x0, r0, x0 - 1), (x1, r0, x1 + 1), (x0, r1, x0 - 1),
                                   (x1, r1, x1 + 1)):
                    c.copypx(xx, yy, n_, yy)
            elif s == "bolt":
                for xx in (x0 - 5, x1 + 2):
                    c.rect(xx, 2, 3, 3, "boltW")
                    c.put(xx + 2, 4, "seamK")
            elif s == "patch":
                for xx in (x0 - 3, x1 + 1):
                    c.rect(xx, r0, 3, r1 - r0 + 1, "patch")
                    c.put(xx + 1, 1, "rivet")
                    c.put(xx + 1, 5, "rivet")
        if lab:
            c.text(x, 1, lab, "seamC", small=True)


def fuel_wells(form, W):
    """The two fuel wells' (x0, x1): the left, then its mirror."""
    x0, x1 = FUEL[form]["wl"]
    return ((x0, x1), (W - 1 - x1, W - 1 - x0))


def fuel_lo(c, ship):
    """THE FUEL WELLS on 320x200 (13.3.2), in the ship's own shape - the same
    vocabulary as its status strip's wells (strip_lo) - with their labels,
    stencilled in the small font. Drawn after the ship's guarded trim, so
    the wells cut it."""
    W = c.w
    f = FUEL["lo"]
    r0, r1 = f["rows"]
    for side, (x0, x1) in enumerate(fuel_wells("lo", W)):
        out = x0 if side == 0 else x1          # the well's OUTER end
        if ship == "kite":                     # a wedge: wide at the top
            c._begin()
            for y in range(r0, r1 + 1):
                d = 2 - (y - r0) // 3
                for xx in range(x0 - d, x1 + d + 1):
                    c._set(xx, y, MAT["well"])
            c._end()
            c.line(x0 - 2, r0, x0 + 1, r1, "k3E")
            c.line(x1 + 2, r0, x1 - 1, r1, "k3E")
            continue
        c.rect(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "well")
        if ship == "pilgrim":                  # cut corners, a stencil frame
            c.frame(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "p3S")
            for xx, yy, n_ in ((x0, r0, x0 - 1), (x1, r0, x1 + 1), (x0, r1, x0 - 1),
                               (x1, r1, x1 + 1)):
                c.copypx(xx, yy, n_, yy)
        elif ship == "mastiff":                # bolted into the armour
            c.frame(x0 - 1, r0 - 1, x1 - x0 + 3, r1 - r0 + 3, "seamK")
            bx = out - 4 if side == 0 else out + 2
            for yy in (r0 + 1, r1 - 3):
                c.rect(bx, yy, 3, 3, "boltW")
                c.put(bx + 2, yy + 2, "seamK")
        elif ship == "wren":                   # welded on: a patch plate
            px = out - 3 if side == 0 else out + 1
            c.rect(px, r0, 3, r1 - r0 + 1, "patch")
            c.put(px + 1, r0 + 1, "rivet")
            c.put(px + 1, r1 - 1, "rivet")
            c.frame(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "seamK")
        elif ship == "lantern":                # a cyan lens rim
            c.frame(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "l3R")
        elif ship == "atlas":                  # a hazard collar at the outer end
            hx = out - 3 if side == 0 else out + 1
            for yy in range(r0, r1 + 1, 4):
                c.rect(hx, yy, 3, min(2, r1 - yy + 1), "a3H")
            c.frame(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "shade")
        elif ship == "magpie":                 # salvaged: one well of each panel
            c.frame(x0, r0, x1 - x0 + 1, r1 - r0 + 1, ("g3A", "g3C")[side])
        else:                                  # CORSAIR: the standard issue
            c.frame(x0, r0, x1 - x0 + 1, r1 - r0 + 1, "shade")
            rx = out - 3 if side == 0 else out + 2
            c.put(rx, r0 + 2, "rivet")
            c.put(rx, r1 - 2, "rivet")
    c.text(f["jlab"], r0 + 3, "JMP", "seamC", small=True)
    c.text(f["slab"], r0 + 3, "SUB", "seamC", small=True)


def ship_lo(c, ship):
    """Ship SHAPES in the free places of the fixed layout: the shoulders
    round the fuel wells beside the message line (rows 140 and 152-153, and
    the ends), the 8-px insets, the foot. Guarded; then the fuel wells
    (fuel_lo) and the status strip (strip_lo) in the ship's shapes."""
    W = c.w
    (l0, l1), (q0, q1) = fuel_wells("lo", W)
    r0, r1 = FUEL["lo"]["rows"]
    with c.guard():
        if ship == "wren":                     # rust and a crack
            c.rect(30, r1 + 1, 14, 2, "w3R")
            c.rect(258, r0 - 1, 9, 1, "w3R")
            c.line(q0 + 4, r1 + 2, q0 + 28, r1 + 1, "seamK")
            c.line(q0 + 28, r1 + 1, q0 + 42, r1 + 2, "seamK")
            c.rect(120, 195, 12, 4, "w3R")
            c.rect(262, 195, 20, 3, "w3R")
            c.rect(2, 160, 4, 10, "w3R")
        elif ship == "kite":                   # its wing, under each wedge
            for s in (0, 1):
                X = (lambda x: x) if s == 0 else (lambda x: W - 1 - x)
                c.poly([(X(0), r1 + 1), (X(l1 + 2), r1 + 1), (X(l1 - 10), r1 + 3), (X(0), r1 + 3)],
                       "k3P")
                c.line(X(l1 + 2), r1 + 1, X(l1 - 10), r1 + 2, "k3E")
            for k in range(5):
                x = 20 + 12 * k
                c.line(x, 195, x + 3, 197, "k3E")
                c.line(x + 3, 197, x, 198, "k3E")
                x2 = W - 1 - x
                c.line(x2, 195, x2 - 3, 197, "k3E")
                c.line(x2 - 3, 197, x2, 198, "k3E")
        elif ship == "mastiff":                # the armour band the wells bolt into
            for x0 in (0, q0 - 2):
                c.rect(x0, r0 - 1, l1 + 3, r1 - r0 + 4, "m3A")
            c.hline(0, W - 1, r0 - 1, "seamM")
            for x0 in (2, W - 6):
                for y in range(158, 194, 9):
                    c.rect(x0, y, 3, 3, "boltW")
            c.rect(0, 195, W, 4, "m3A")
            for x in range(4, W, 16):
                c.rect(x, 195, 3, 3, "boltW")
        elif ship == "pilgrim":                # stencil stripes under the wells
            for x0, x1 in ((l0, l1), (q0, q1)):
                for x in range(x0, x1 - 1, 6):
                    c.line(x, r1 + 1, x + 2, r1 + 2, "p3S")
            for x in range(0, W, 6):
                c.line(x, 195, x + 3, 198, "p3S")
            for x0 in (1, W - 7):
                for y in range(156, 192, 6):
                    c.rect(x0, y, 6, 3, "p3S")
        elif ship == "atlas":                  # hazard bands under the wells
            for x0, x1 in ((0, l1 + 2), (q0 - 2, W)):
                for x in range(x0, x1, 8):
                    c.rect(x, r1 + 1, 4, 2, "a3H")
            for x in range(0, W, 8):
                c.rect(x, 195, 4, 4, "a3H")
            for x0 in (0, W - 8):
                for y in range(154, 195, 8):
                    c.rect(x0, y, 8, 4, "a3H")
        elif ship == "lantern":                # a rib comb under the lenses
            for x0, x1 in ((l0, l1), (q0, q1)):
                for x in range(x0, x1 + 1, 4):
                    c.vline(x, r1 + 1, r1 + (2 if x % 16 == x0 % 16 else 1), "l3R")
            for x in range(0, W, 4):
                c.vline(x, 196 if x % 16 else 195, 198, "l3R")
        elif ship == "magpie":                 # mismatched plates, a grapple
            c.rect(0, r0 - 1, l1 + 3, r1 - r0 + 4, "g3A")
            c.rect(q0 - 2, r0 - 1, W - q0 + 2, r1 - r0 + 4, "g3C")
            c.line(q1 - 8, r1 + 2, q0 + 6, r1 + 2, "seamW")
            c.line(q0 + 6, r1 + 2, q0 + 2, r1 + 1, "seamW")
            c.rect(0, 195, 40, 4, "g3A")
            c.rect(140, 196, 40, 3, "g3C")
            c.rect(260, 195, 30, 4, "g3B")
    fuel_lo(c, ship)
    strip_lo(c, ship)


LAYOUTS = {"herc": herc_layout, "lo": lo_layout}
SHIPART = {"herc": ship_herc, "lo": ship_lo}


def in_block(i, box):
    """An instrument under THE COMPACT SCAN - the panel's CONSOLE form, which
    takes the lower console's RIGHT block alone (the owner: "nav/non-
    viewfinder scans only take the right panel"; REGULUS-SPEC 17.12): its
    first pixel inside the block's box (form_box). The target's name and
    range, the readout row (the rounds, LOCK, the warning, the shared gauge)
    - whatever the art puts there, so a field added to the block is counted
    out with it. The left block (SPD, NRG, PWR) stays live under no form."""
    x, y, w, h = box
    return x <= i["x"] < x + w and y <= i["y"] < y + h


def blocks_last(inst, box):
    """The URGENT ones first (HIT, ROUTE, then the two the form covers, WARN
    and LOCK, last of them), then the rest, the block's instruments LAST:
    VID's round robin skips the block by counting RP_NBLOCK fewer while the
    compact scan is up (RRSI_CONS), and its urgent pass RP_NUNDER fewer. A
    change of WARN or LOCK - a lock, a missile - closes a fight's form
    (NAV), so they are never drawn over it."""
    u, rest = inst[:NURGENT], inst[NURGENT:]
    assert all(i["type"] == IT_HBAR or i["src"] in (TS_ROUTE, TS_WARN, TS_LOCK, TS_UTIL0,
                                                     TS_UTIL1) for i in u)
    u = sorted(u, key=lambda i: in_block(i, box))           # (stable: HIT, the lamps, ROUTE)
    assert [in_block(i, box) for i in u] == [False] * (NURGENT - RP_NUNDER) + [True] * RP_NUNDER, \
        "the urgent ones under the compact scan are the last RP_NUNDER"
    assert sorted(i["src"] for i in u[-RP_NUNDER:]) == sorted((TS_WARN, TS_LOCK)), \
        "VID's vid_dfill counts WARN and LOCK out by their sources"
    out = u + [i for i in rest if not in_block(i, box)] + [i for i in rest if in_block(i, box)]
    assert sum(in_block(i, box) for i in rest) == RP_NBLOCK, \
        ("RP_NBLOCK: the instruments in the right block", sum(in_block(i, box) for i in rest))
    # THE SHARED GAUGE is the LAST TWO, its label then its bar: VID looks at
    # them by place whenever RRSX_GAUGE / GVAL move (vid_kgauge, 13.3.1)
    assert [(i["type"] in (IT_TEXT, IT_STEXT) and i["src"] == TS_GAUGE) for i in out[-2:]] \
        == [True, False] and out[-1]["type"] == IT_HBAR and out[-1]["src"] == SRC["gauge"], \
        "the shared gauge's label and bar are the layout's last two (vid_kgauge)"
    # THE OWN WELL (13.3, 2026-12-18): VID looks at OWN's SHD and HUL gauges
    # by place in every pass their values moved (vid_own) - RP_OWN and
    # RP_OWN + 2 on every layout, never under the compact scan
    assert [(i["type"], i["src"]) for i in out[RP_OWN:RP_OWN + 3:2]] == \
        [(IT_VBAR, SRC["shield"]), (IT_VBAR, SRC["hull"])] and \
        not any(in_block(i, box) for i in out[RP_OWN:RP_OWN + 3]), \
        "OWN's SHD and HUL are the layout's RP_OWN and RP_OWN + 2 (vid_own)"
    return out


RP_MAXINST = 28        # VID's instrument caches (vid_ic: RP_CACHE bytes each);
                       # 28 with the utility lamps (RR_ABI 79)
                       # 26 with the fuel instruments (RR_ABI 50)
def form_box(fam):
    """THE COMPACT SCAN's box (REGULUS-SPEC 17.12): the right block's bevel,
    the same on every ship and adapter of the layout (one LAYOUT, art per
    ship: 13.2.1) -> (x, y, w, h) in pixels. NAV draws in 8-pixel bytes:
    form_bytes."""
    at = set()
    for a in FAMILY[fam]:
        for s_ in SHIPS:
            c, _, _ = build(a, s_)
            at.add(c.formbox)
    assert len(at) == 1, (fam, at)
    return at.pop()


def form_bytes(fam):
    """form_box in NAV's terms: (the first 8-pixel byte, the first row, bytes,
    rows) - every byte the bevel touches, so the save under it is whole."""
    x, y, w, h = form_box(fam)
    return x // 8, y, (x + w - 1) // 8 - x // 8 + 1, h


RP_NBLOCK = 6          # (6 with the TIER, 2026-12-13; 7 while the form took both blocks: SPD and NRG are
                       # the left block's, live under the compact scan now)
RP_NUNDER = 2          # WARN and LOCK: the urgent ones the form covers
RP_OWN = 6             # OWN's SHD gauge's place, HUL two on (vid_own, 13.3)
PORTRAIT_AT = {"herc": ((48, 120), (624, 120)), "lo": ((4, 22), (292, 22))}
# VP's vid_pblit masks a portrait's first and last bytes from the FIRST
# portrait's phase (mode 0Dh: 8 pixels a byte) and takes its width for a
# whole number of bytes: the two must share the phase
assert PORTRAIT_AT["lo"][0][0] & 7 == PORTRAIT_AT["lo"][1][0] & 7, "portraits' phase (rrvp vid_pblit)"
NURGENT = 6            # HIT, the two utility lamps, ROUTE, WARN, LOCK: looked
                       # at every pass (13.3; the lamps RR_ABI 79)
ULAMP_AT = {"lo": (128, 184), "herc": (280, 408)}   # the lamps' text x (a byte's)


# =====================================================================
# conversion: a material -> the card's pixel. THE 8x8 TILE RULE: a
# material's pixel at (x, y) depends on (x & 7, y & 7) alone, on every
# adapter - _pv is handed nothing else - so a material IS eight rows of
# card bytes (tile()), and the composer fills a span from them
# =====================================================================
def _cga_choice(m):
    name, role, _hp, pin = MATERIALS[m]
    return pin if pin is not None else RT.CGA_CHOICE[RT.ROLE[role]]


def patmat(fam, pname):
    """A bar's pattern (PATS) as a material of its own: an instrument's
    resting state (an empty bar on its track) is art like the rest."""
    name = "pat.%s.%s" % (fam, pname)
    if name not in MAT:
        MATERIALS.append((name, "PAT", fam, pname))
        MAT[name] = len(MATERIALS) - 1
    return name


def _pv(adapter, m, x, y):
    name, role, a, b = MATERIALS[m]
    if role is None:                    # textured: a seam, or the base
        t = a(x, y)
        return _pv(adapter, MAT[t] if t else MAT[b], x, y)
    if role == "PAT":
        if (a == "herc") != (adapter == "herc"):
            return 0
        pat = PATS[adapter][b]
        if adapter == "p16":
            return RT.ROLE[pat[y & 3]]
        if adapter == "herc":
            return (pat[y & 3] >> (7 - x)) & 1
        return (pat[y & 3] >> (6 - 2 * (x & 3))) & 3
    if adapter == "herc":
        return (a[y & 3] >> (7 - x)) & 1
    if adapter == "cga":
        c0, c1, lev = _cga_choice(m)
        return c1 if RT.BAYER4[y & 3][x & 3] < lev else c0
    return RT.ROLE[role]


_PVC = {}


def pixel_value(adapter, m, x, y):
    """What the card holds for material m at (x, y): the 8x8 tile's pixel."""
    k = (adapter, m, x & 7, y & 7)
    v = _PVC.get(k)
    if v is None:
        v = _PVC[k] = _pv(adapter, m, x & 7, y & 7)
    return v


def tile(adapter, m):
    """A material as the composer holds it: Hercules 8 bytes (a row each),
    the CGA 16 (two a row), mode 0Dh 32 (plane 0's eight rows, then 1's...)."""
    if adapter == "p16":
        out = bytearray(32)
        for y in range(8):
            for x in range(8):
                v = pixel_value(adapter, m, x, y)
                for p in range(4):
                    if v >> p & 1:
                        out[p * 8 + y] |= 0x80 >> x
        return bytes(out)
    bpp = ADAPTERS[adapter]["bpp"]
    ppb = 8 // bpp
    out = bytearray(8 * bpp)
    for y in range(8):
        for x in range(8):
            out[y * bpp + x // ppb] |= pixel_value(adapter, m, x, y) << (8 - bpp * (x % ppb + 1))
    return bytes(out)


def resolver(ship):
    sp = (MAT["P." + ship], MAT["F." + ship])
    return lambda m: sp[m - SLOT_P] if m >= SLOT_P else m


def card_rows(adapter, c):
    """[row][byte]: the screen in card byte order (no banks), every row.
    For p16, four lists of rows (one per plane)."""
    A = ADAPTERS[adapter]
    res = resolver(c.ship)
    tiles = {}

    def t(m):
        if m not in tiles:
            tiles[m] = tile(adapter, res(m))
        return tiles[m]
    if adapter == "p16":
        planes = [[bytearray(A["stride"]) for _ in range(c.h)] for _ in range(4)]
        for y in range(c.h):
            r = c.px[y]
            for p in range(4):
                pr = planes[p][y]
                for xb in range(A["stride"]):
                    b = 0
                    for q in range(8):
                        if t(r[xb * 8 + q])[p * 8 + (y & 7)] & (0x80 >> q):
                            b |= 0x80 >> q
                    pr[xb] = b
        return planes
    bpp = A["bpp"]
    ppb = 8 // bpp
    rows = []
    for y in range(c.h):
        r = bytearray(A["stride"])
        src = c.px[y]
        for x in range(c.w):
            tb = t(src[x])[(y & 7) * bpp + ((x & 7) // ppb)]
            sh = 8 - bpp * (x % ppb + 1)
            r[x // ppb] |= tb & (((1 << bpp) - 1) << sh)
        rows.append(r)
    return rows


def logical_rows(c, adapter="p16"):
    """p16: a role a pixel, every row (what instrument_values draws into)."""
    res = resolver(c.ship)
    return [bytearray(pixel_value(adapter, res(m), x, y) for x, m in enumerate(c.px[y]))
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


# the rows up UP and ROW look at (rrckp.asm ck_rset), in order: twelve, not
# 1..32 - the composer's encoder makes its run-entry time about 3x shorter
# for 1-5% more resident bytes (measured: CGA worst 2007 -> 2115, mode 0Dh
# 4014 -> 4192, Hercules 4523 -> 4565)
RSET = (1, 2, 3, 4, 5, 6, 7, 8, 12, 16, 24, 32)


UBAND = 8              # the UP candidates' band: rows a mask serves


def encode(rows, keep_out=None, umask=None, chosen=None):
    """The op stream (module docstring). keep_out = (byte x0, x1, row y0, y1)
    inclusive: bytes the stream must SKIP whatever they hold (the view).
    apps/regulus/rrckp.asm ck_enc is this function, decision for decision -
    the guest's stream is this one byte for byte (reguluscockpit checks).
    umask: [band] -> the RSET rows (bit i: RSET[i]) ROW and UP look at in
    that band of UBAND rows (None: all); chosen: {band: bits} each ROW's and
    UP's r is ORed into (ck_family: the masks are what the eight ships
    chose)."""
    out = bytearray()
    nrows = len(rows)
    y = 0
    while y < nrows:
        row = rows[y]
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
        same = [r for i, r in enumerate(RSET) if y - r >= 0 and rows[y - r] == row
                and (umask is None or umask[y // UBAND] >> i & 1)]
        if same:                    # ROW / ROWS: the whole row as one r rows up
            r = same[0]
            if chosen is not None:
                chosen[y // UBAND] = chosen.get(y // UBAND, 0) | 1 << RSET.index(r)
            k = 1
            while y + k < nrows and k < 255 and rows[y + k] == rows[y + k - r]:
                k += 1
            if k >= 2:
                out += bytes((0xFF, 0x80 | r, k))
                y += k
            else:
                out += bytes((0xFF, r))
                y += 1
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
            for i, r in enumerate(RSET):
                if y - r < 0:
                    continue
                if umask is not None and not umask[y // UBAND] >> i & 1:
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
                if chosen is not None:
                    chosen[y // UBAND] = chosen.get(y // UBAND, 0) | 1 << RSET.index(best_r)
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
        y += 1
    return bytes(out)


def decode(stream, stride, nrows):
    """rrvid.asm vid_art, in Python: the stream onto a zeroed card."""
    rows = [bytearray(stride) for _ in range(nrows)]
    p = 0
    y = 0
    while y < nrows:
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
                if b == 0xFF:       # ROW, or ROWS: r | 80h, then the count
                    assert x == 0
                    cnt = 1
                    if r & 0x80:
                        r &= 0x7F
                        cnt = stream[p]
                        p += 1
                    for _ in range(cnt - 1):
                        rows[y][:] = rows[y - r]
                        y += 1
                    n = stride
                rows[y][x:x + n] = rows[y - r][x:x + n]
            x += n
            assert x <= stride, "an op crossed a row's end"
        y += 1
    return rows, p


# =====================================================================
# building one adapter's cockpit for one ship
# =====================================================================
def build(adapter, ship="corsair"):
    A = ADAPTERS[adapter]
    fam = A["layout"]
    c = Canvas(A["w"], A["h"], A["view"])
    c.tgrid = 8 if adapter == "p16" else 4      # an instrument's text grid
    c.ship = ship
    inst, labels = LAYOUTS[fam](c)
    SHIPART[fam](c, ship)
    inst = blocks_last(inst, c.formbox)
    k = [n for n, i in enumerate(inst) if i["type"] in (IT_TEXT, IT_STEXT)
         and i["src"] == TS_NAME]
    assert len(k) == 1 and inst[k[0] + 1]["src"] == TS_RANGE, \
        "VID's vid_aimnm wants RANGE right after TARGET (REGULUS-SPEC 13.3)"
    assert inst[k[0] + 2]["src"] == TS_TIER and inst[k[0] + 2]["type"] == IT_TEXT, \
        "the TIER right after RANGE: a new contact's three in three looks (13.3)"
    t, n = inst[k[0] + 2], inst[k[0]]
    ppb = {1: 8, 2: 4, 4: 8}[A["bpp"]]
    assert t["x"] % ppb == 0 and t["y"] == n["y"], "the TIER on the name's row, byte aligned"
    assert t["x"] >= n["x"] + 8 * 8, \
        "the TIER a cell clear of a ship's 7-cell name (8-cell names show no tier)"
    # the instruments' resting state is part of the art: empty bars on
    # their tracks (a field's blank cells are its well's black already)
    ppx = 8 if fam == "herc" else 4
    for i in inst:
        if i["type"] == IT_HBAR:
            c.rect(i["x"], i["y"], i["len"], i["h"], patmat(fam, i["track"]))
        elif i["type"] == IT_VBAR:
            c.rect(i["x"], i["y"], i["w"] * ppx, i["len"], patmat(fam, i["track"]))
    vx, vy, vw, vh = A["view"]
    c.rect(vx, vy, vw, vh, "void")              # the view is the renderer's
    return c, inst, labels


def view_keep_out(adapter):
    A = ADAPTERS[adapter]
    vx, vy, vw, vh = A["view"]
    ppb = 8 // min(A["bpp"], 8) if A["bpp"] < 4 else 8
    return (vx // ppb, (vx + vw - 1) // ppb, vy, vy + vh - 1)


_FONT = []


def font():
    """A PREVIEW face (the guest draws with the kernel's own glyphs, copied
    through OSAPI_FONT_GLYPHS; this one is in the tree so a preview needs
    no ROM): apps/excitebike/art/font.txt, ASCII 32..95. The ships' 8x8
    stencils (PILGRIM's "PG-07") are art in this face."""
    if _FONT:
        return _FONT[0]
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
    _FONT.append(g)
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
# THE COMPOSER'S OPS (REGULUS-SPEC 13.2.1): the recorded drawing as the
# run-entry part holds it - rrckp.asm ck_raster draws them, in order, as
# spans of a material's tile:
#   00                                   END
#   01 dw x, dw y, dw w, dw h, db m      RECT
#   02 db m, dw y0, db n, dw x0, dw x1, (n - 1) x (db dx0, db dx1)
#                                        SPANS: a run a row, n rows, each
#                                        row's ends moved by signed bytes
#   03 db m, dw y, db k, k x (dw x0, db len - 1)
#                                        RUNS: k runs on one row
#   04 db m, dw x, dw y, db n, (n + 1) / 2 x db
#                                        PATH: a pixel, then n steps to a
#                                        neighbour, two a byte (high nibble
#                                        first): (dx + 1) x 3 + (dy + 1)
#   05 db m, dw x, dw y, db w - 1, db h - 1
#                                        RECTS: a rectangle of at most 256
#   06 db k, db dx, db dy               REPEAT: the op before, k more times,
#                                        each dx, dy (signed) on from the last
#   07 db m, dw y0, db n, dd x0, dd x1, dd dx0, dd dx1
#                                        TRAP: n rows, a run each from the
#                                        high word of x0 to x1's, 16.16,
#                                        each row adding dx0 and dx1
#   08 dw back                           MIRROR: the ops from back bytes
#                                        before this one again, every span
#                                        mirrored (x -> width - 1 - x)
# m is the part's material number; 254 / 255 the ship's panel / frame.
# =====================================================================
CK_END, CK_RECT, CK_SPANS, CK_RUNS, CK_PATH, CK_RECTS, CK_REP, CK_TRAP, CK_MIRR = range(9)


def _paths(pts):
    """The pixels in the order they were drawn, cut wherever a step is not
    to one of the eight neighbours: PATH ops (a ring, a line, a stencil)."""
    out = []
    cur = [pts[0]]
    for p in pts[1:]:
        dx, dy = p[0] - cur[-1][0], p[1] - cur[-1][1]
        if max(abs(dx), abs(dy)) == 1 and len(cur) < 256:
            cur.append(p)
        else:
            out.append(cur)
            cur = [p]
    out.append(cur)
    return out


def _fit16(xs, lo, hi):
    """16.16 (x0, dx): the high word of x0 + j x dx is xs[j] on every row."""
    from fractions import Fraction as F
    if lo is None:
        dx = F(0)
    else:
        dx = (lo + hi) / 2
    x0 = max(xs[j] - j * dx for j in range(len(xs)))
    dxf = round(dx * 65536)
    for x0f in (math.ceil(x0 * 65536), math.ceil(x0 * 65536) + 1):
        if all((x0f + j * dxf) >> 16 == xs[j] for j in range(len(xs))):
            return x0f & 0xFFFFFFFF, dxf & 0xFFFFFFFF
    return None


TRAP_MIN = 11       # rows a TRAP must cover to be fewer bytes than SPANS'


def _traps(m, chain):
    """A chain of rows (a run each) -> TRAPs where both edges are straight
    (some 16.16 line's high word on every row) for TRAP_MIN rows or more,
    SPANS between."""
    from fractions import Fraction as F
    out = []
    pend = []

    def flush():
        if len(pend) >= 2:
            out.append((CK_SPANS, m, pend[0][0], [r for _, r in pend]))
        elif pend:
            out.append((CK_RUNS, m, pend[0][0], [pend[0][1]]))
        pend.clear()
    i = 0
    while i < len(chain):
        bounds = [[None, None], [None, None]]     # an edge's dx interval (lo, hi)
        j = i + 1
        while j < len(chain) and j - i < 255:
            ok = True
            for e in (0, 1):
                lo, hi = bounds[e]
                xb = chain[j][1][e]
                for a_ in range(i, j):
                    xa = chain[a_][1][e]
                    d = j - a_
                    l1, h1 = F(xb - xa - 1, d), F(xb + 1 - xa, d)
                    lo = l1 if lo is None or l1 > lo else lo
                    hi = h1 if hi is None or h1 < hi else hi
                if not lo < hi:
                    ok = False
                    break
                bounds[e] = [lo, hi]
            if not ok:
                break
            j += 1
        fit = None
        while j - i >= TRAP_MIN:
            seg = chain[i:j]
            fa = _fit16([r[0] for _, r in seg], *bounds[0])
            fb = _fit16([r[1] for _, r in seg], *bounds[1])
            if fa and fb:
                fit = (fa, fb)
                break
            j -= 1
        if fit:
            flush()
            (a0, ad), (b0, bd) = fit
            out.append((CK_TRAP, m, chain[i][0], j - i, a0, b0, ad, bd))
            i = j
        else:
            pend.append(chain[i])
            i += 1
    flush()
    return out


def compile_ops(ops, base=0):
    """Canvas.ops -> the composer's op list (tuples, canvas material ids).
    A drawing call's pixels become RECT, SPANS and RUNS, or PATHs in the
    order they were drawn - whichever is fewer bytes."""
    out = []
    marks = {op[1] - base for op in ops if op[0] == "mirror"}
    for n, op in enumerate(ops):
        if n in marks:
            out.append(("MARK", n))
        if op[0] == "mirror":
            out.append((CK_MIRR, op[1] - base))
            continue
        if op[0] == "rect":
            out.append((CK_RECT,) + op[1:])
            continue
        a = _compile_runs(op)
        b = [(CK_PATH, op[1], pth) for pth in _paths(op[2])]
        mn = lambda m: 0    # noqa: E731
        out += b if len(serialise(b, mn)) < len(serialise(a, mn)) else a
    return repeats(out)


def _compile_runs(op):
    out = []
    if True:
        _, m, pts = op
        rows = {}
        for x, y in pts:
            rows.setdefault(y, []).append(x)
        runs = {}
        for y, xs in rows.items():
            xs.sort()
            rr = []
            s = p = xs[0]
            for x in xs[1:]:
                if x == p + 1:
                    p = x
                    continue
                rr.append((s, p))
                s = p = x
            rr.append((s, p))
            runs[y] = rr
        ys = sorted(runs)
        # a full rectangle: one RECT
        if (len(ys) == ys[-1] - ys[0] + 1 and all(len(runs[y]) == 1 for y in ys)
                and len({runs[y][0] for y in ys}) == 1):
            x0, x1 = runs[ys[0]][0]
            out.append((CK_RECT, x0, ys[0], x1 - x0 + 1, len(ys), m))
            return out
        chain = []

        def flush_chain():
            if len(chain) >= 2:
                out.extend(_traps(m, chain))
            elif chain:
                y, r = chain[0]
                out.append((CK_RUNS, m, y, [(a, min(a + 255, r[1])) for a in range(r[0], r[1] + 1, 256)]))
            chain.clear()
        for y in ys:
            rr = runs[y]
            if len(rr) == 1:
                if chain and (chain[-1][0] != y - 1 or len(chain) == 255
                              or abs(rr[0][0] - chain[-1][1][0]) > 127
                              or abs(rr[0][1] - chain[-1][1][1]) > 127):
                    flush_chain()
                chain.append((y, rr[0]))
                continue
            flush_chain()
            rr = [(a, min(a + 255, b)) for x0_, b in rr for a in range(x0_, b + 1, 256)]
            for k in range(0, len(rr), 255):
                out.append((CK_RUNS, m, y, rr[k:k + 255]))
        flush_chain()
    return out


def _shift(op, dx, dy):
    k = op[0]
    if k == CK_TRAP:
        return (k, op[1], op[2] + dy, op[3], (op[4] + (dx << 16)) & 0xFFFFFFFF,
                (op[5] + (dx << 16)) & 0xFFFFFFFF) + op[6:]
    if k == CK_RECT:
        return (k, op[1] + dx, op[2] + dy) + op[3:]
    if k == CK_PATH:
        return (k, op[1], [(x + dx, y + dy) for x, y in op[2]])
    if k == CK_SPANS:
        return (k, op[1], op[2] + dy, [(a + dx, b + dx) for a, b in op[3]])
    return (k, op[1], op[2] + dy, [(a + dx, b + dx) for a, b in op[3]])


def _origin(op):
    k = op[0]
    if k == CK_TRAP:
        return op[4] >> 16, op[2]
    if k == CK_RECT:
        return op[1], op[2]
    if k == CK_PATH:
        return op[2][0]
    return op[3][0][0], op[2]


def repeats(ops):
    """Runs of ops that are one op shifted by a constant step: REPEAT."""
    out = []
    i = 0
    while i < len(ops):
        op = ops[i]
        j = i + 1
        if op[0] in ("MARK", CK_MIRR):
            out.append(op)
            i += 1
            continue
        if j < len(ops) and ops[j][0] == op[0]:
            (x0, y0), (x1, y1) = _origin(op), _origin(ops[j])
            dx, dy = x1 - x0, y1 - y0
            if -128 <= dx < 128 and -128 <= dy < 128 and (dx or dy):
                while (j < len(ops) and j - i < 256 and ops[j][0] == op[0]
                       and ops[j] == _shift(op, dx * (j - i), dy * (j - i))):
                    j += 1
        if j - i >= 2:
            out.append(op)
            out.append((CK_REP, j - i - 1, dx, dy))
            i = j
        else:
            out.append(op)
            i += 1
    return out


def serialise(ops, mnum):
    """The op tuples -> bytes, materials through mnum (canvas id -> part's)."""
    b = bytearray()
    at = {}
    for op in ops:
        k = op[0]
        if k == "MARK":
            at[op[1]] = len(b)
        elif k == CK_MIRR:
            b += struct.pack("<BH", k, len(b) - at[op[1]])
        elif k == CK_REP:
            b += struct.pack("<BBbb", k, op[1], op[2], op[3])
        elif k == CK_TRAP:
            b += struct.pack("<BBHBIIII", k, mnum(op[1]), *op[2:])
        elif k == CK_RECT and op[3] <= 256 and op[4] <= 256:
            _, x, y, w, h, m = op
            b += struct.pack("<BBHHBB", CK_RECTS, mnum(m), x, y, w - 1, h - 1)
        elif k == CK_RECT:
            _, x, y, w, h, m = op
            b += struct.pack("<BHHHHB", k, x, y, w, h, mnum(m))
        elif k == CK_SPANS:
            _, m, y0, rr = op
            b += struct.pack("<BBHBHH", k, mnum(m), y0, len(rr), rr[0][0], rr[0][1])
            for (a0, a1), (b0, b1) in zip(rr, rr[1:]):
                b += struct.pack("<bb", b0 - a0, b1 - a1)
        elif k == CK_PATH:
            _, m, pts = op
            b += struct.pack("<BBHHB", k, mnum(m), pts[0][0], pts[0][1], len(pts) - 1)
            st = [(q[0] - p[0] + 1) * 3 + (q[1] - p[1] + 1) for p, q in zip(pts, pts[1:])]
            st += [0] * (len(st) & 1)
            b += bytes((st[i] << 4) | st[i + 1] for i in range(0, len(st), 2))
        else:
            _, m, y, rr = op
            b += struct.pack("<BBHB", k, mnum(m), y, len(rr))
            for x0, x1 in rr:
                assert x1 - x0 < 256
                b += struct.pack("<HB", x0, x1 - x0)
    b.append(CK_END)
    return bytes(b)


def _draw_one(blob, p, ox, oy, span, mres):
    """One op at blob[p] (not END, not REPEAT), shifted by (ox, oy) -> the
    next op's offset. rrckp.asm ck_op is this."""
    k = blob[p]
    if k == CK_RECT:
        x, y, ww, hh, m = struct.unpack_from("<HHHHB", blob, p + 1)
        for yy in range(y + oy, y + oy + hh):
            span(yy, x + ox, x + ox + ww - 1, mres(m))
        return p + 10
    if k == CK_RECTS:
        m, x, y, ww, hh = struct.unpack_from("<BHHBB", blob, p + 1)
        for yy in range(y + oy, y + oy + hh + 1):
            span(yy, x + ox, x + ox + ww, mres(m))
        return p + 8
    if k == CK_SPANS:
        m, y0, n, x0, x1 = struct.unpack_from("<BHBHH", blob, p + 1)
        p += 9
        x0 += ox
        x1 += ox
        y0 += oy
        span(y0, x0, x1, mres(m))
        for j in range(1, n):
            d0, d1 = struct.unpack_from("<bb", blob, p)
            p += 2
            x0 += d0
            x1 += d1
            span(y0 + j, x0, x1, mres(m))
        return p
    if k == CK_PATH:
        m, x, y, n = struct.unpack_from("<BHHB", blob, p + 1)
        p += 7
        x += ox
        y += oy
        span(y, x, x, mres(m))
        for j in range(n):
            v = blob[p + j // 2]
            v = v >> 4 if j % 2 == 0 else v & 15
            x += v // 3 - 1
            y += v % 3 - 1
            span(y, x, x, mres(m))
        return p + (n + 1) // 2
    if k == CK_TRAP:
        m, y, n, x0, x1, d0, d1 = struct.unpack_from("<BHBIIII", blob, p + 1)
        x0 += ox << 16
        x1 += ox << 16
        for j in range(n):
            span(y + oy + j, ((x0 >> 16) ^ 0x8000) - 0x8000, ((x1 >> 16) ^ 0x8000) - 0x8000, mres(m))
            x0 = (x0 + d0) & 0xFFFFFFFF
            x1 = (x1 + d1) & 0xFFFFFFFF
        return p + 21
    assert k == CK_RUNS, k
    m, y, n = struct.unpack_from("<BHB", blob, p + 1)
    p += 5
    for j in range(n):
        x0, ln = struct.unpack_from("<HB", blob, p)
        p += 3
        span(y + oy, x0 + ox, x0 + ox + ln, mres(m))
    return p


def ck_draw(blob, px, mres):
    """rrckp.asm's raster in Python: an op list onto a material canvas px
    (mres: the part's material number -> a canvas id, the ship's slots
    resolved). -> the bytes it took."""
    h, w = len(px), len(px[0])

    def span(y, x0, x1, m):
        if 0 <= y < h:
            a, b = max(0, x0), min(w, x1 + 1)
            if b > a:
                px[y][a:b] = bytes((m,)) * (b - a)
    p = 0
    last = None
    mir = [False]

    def mspan(y, x0, x1, m):
        if mir[0]:
            x0, x1 = w - 1 - x1, w - 1 - x0
        span0(y, x0, x1, m)
    span0 = span
    span = mspan            # noqa: F841
    while blob[p] != CK_END:
        if blob[p] == CK_MIRR:
            back, = struct.unpack_from("<H", blob, p + 1)
            q = p - back
            mir[0] = True
            l2 = None
            while q < p:
                if blob[q] == CK_REP:
                    n, dx, dy = struct.unpack_from("<Bbb", blob, q + 1)
                    for j in range(1, n + 1):
                        _draw_one(blob, l2, dx * j, dy * j, mspan, mres)
                    q += 4
                    continue
                l2 = q
                q = _draw_one(blob, q, 0, 0, mspan, mres)
            mir[0] = False
            p += 3
            continue
        if blob[p] == CK_REP:
            n, dx, dy = struct.unpack_from("<Bbb", blob, p + 1)
            for j in range(1, n + 1):
                _draw_one(blob, last, dx * j, dy * j, span0, mres)
            p += 4
            continue
        last = p
        p = _draw_one(blob, p, 0, 0, span0, mres)
    return p + 1


FAMILY = {"lo": ("cga", "p16"), "herc": ("herc",)}


def cull_view(ops, view):
    """THE VIEW IS NEVER DRAWN (the composer's occlusion culling): R3D owns
    it and the canvas starts black there, so a rectangle over it becomes the
    up to four outside it, a drawing call loses its pixels in it, and the
    view's own clearing goes. Mirror ops keep pointing at their group."""
    vx, vy, vw, vh = view
    out, at = [], {}
    for n, op in enumerate(ops):
        at[n] = len(out)
        if op[0] == "mirror":
            out.append(("mirror", at[op[1]]))
            continue
        if op[0] == "rect":
            _, x, y, w, h, m = op
            if m == MAT["void"] and (x, y, w, h) == (vx, vy, vw, vh):
                continue
            if x + w <= vx or x >= vx + vw or y + h <= vy or y >= vy + vh:
                out.append(op)
                continue
            y0, y1 = max(y, vy), min(y + h, vy + vh)
            if y < vy:
                out.append(("rect", x, y, w, vy - y, m))
            if x < vx:
                out.append(("rect", x, y0, vx - x, y1 - y0, m))
            if x + w > vx + vw:
                out.append(("rect", vx + vw, y0, x + w - vx - vw, y1 - y0, m))
            if y + h > vy + vh:
                out.append(("rect", x, vy + vh, w, y + h - vy - vh, m))
            continue
        pts = [(px, py) for px, py in op[2]
               if not (vx <= px < vx + vw and vy <= py < vy + vh)]
        if pts:
            out.append(("pix", op[1], pts))
    return out


def ck_family(fam):
    """THE RUN-ENTRY PART's data for one layout family: the layout's ops
    (one list for the CGA and mode 0Dh alike), each ship's ops and slots,
    and every material's tile for each adapter of the family. Returns
    (the parts' pieces, per adapter the host's stream for each ship)."""
    adapters = FAMILY[fam]
    built = {}
    for ship in SHIPS:
        for a in adapters:
            built[(a, ship)] = build(a, ship)
            c = built[(a, ship)][0]
            c.ops = cull_view(c.ops, c.view)
    # the layout's ops are the first ones every ship records alike
    c0 = built[(adapters[0], SHIPS[0])][0]
    lay_n = None
    for ship in SHIPS:
        for a in adapters:
            c = built[(a, ship)][0]
            n = 0
            while n < min(len(c.ops), len(c0.ops)) and c.ops[n] == c0.ops[n]:
                n += 1
            lay_n = n if lay_n is None else min(lay_n, n)
    # ...and the last two (the resting bars and the view's clearing) are a
    # TAIL every ship ends with: kept per ship so the order holds
    used = set()
    for (a, ship), (c, _, _) in built.items():
        for op in c.ops:
            if op[0] != "mirror":
                used.add(op[-1] if op[0] == "rect" else op[1])
    for ship in SHIPS:
        used.add(MAT["P." + ship])
        used.add(MAT["F." + ship])
    used.discard(SLOT_P)
    used.discard(SLOT_F)
    mats = sorted(used)
    assert len(mats) < SLOT_P
    mnum = lambda m: m if m >= SLOT_P else mats.index(m)     # noqa: E731
    layout = compile_ops(c0.ops[:lay_n])
    lay_blob = serialise(layout, mnum)
    ships = {}
    for ship in SHIPS:
        c = built[(adapters[0], ship)][0]
        for a in adapters[1:]:
            assert built[(a, ship)][0].ops == c.ops, "one LO list serves the CGA and mode 0Dh"
        ships[ship] = serialise(compile_ops(c.ops[lay_n:], lay_n), mnum)
    tiles = {a: b"".join(tile(a, m) for m in mats) for a in adapters}
    streams = {}
    umasks = {}
    for a in adapters:
        # THE ROW MASKS: the RSET rows any ship's ROW or UP chose, a band of
        # UBAND rows (and a plane) at a time - the guest looks at those
        # alone, and since every ship's choice is among them the streams do
        # not move (asserted below: each ship's stream with the masks is the
        # one without). ROW takes the FIRST equal row of the list, and the
        # one a ship took is in its band's mask, so no nearer one is missed
        nb = (ADAPTERS[a]["h"] + UBAND - 1) // UBAND
        np_ = 4 if a == "p16" else 1
        ch = [dict() for _ in range(np_)]
        for ship in SHIPS:
            c = built[(a, ship)][0]
            rr = card_rows(a, c)
            for p in range(np_):
                encode(rr[p] if a == "p16" else rr, view_keep_out(a), chosen=ch[p])
        umasks[a] = [[ch[p].get(b, 0) for b in range(nb)] for p in range(np_)]
    for ship in SHIPS:
        slots = (mats.index(MAT["P." + ship]), mats.index(MAT["F." + ship]))
        for a in adapters:
            c, inst, labels = built[(a, ship)]
            # THE CHECK: the part's bytes, drawn as the guest draws them, are
            # the Canvas's picture - so nothing in the art is outside a
            # material's 8x8 tile (the tile rule, enforced)
            mres = lambda k: mats[slots[k - SLOT_P]] if k >= SLOT_P else mats[k]  # noqa: E731
            pxs = [bytearray(c.w) for _ in range(c.h)]
            assert ck_draw(lay_blob, pxs, mres) == len(lay_blob)
            assert ck_draw(ships[ship], pxs, mres) == len(ships[ship])
            res = resolver(ship)
            want = [bytearray(res(v) for v in r) for r in c.px]
            assert pxs == want, (a, ship, "the composer's ops do not draw the art")
            if a == "p16":
                planes = card_rows(a, c)
                st = b"".join(encode(planes[p], view_keep_out(a), umasks[a][p]) for p in range(4))
                assert st == b"".join(encode(planes[p], view_keep_out(a)) for p in range(4))
            else:
                st = encode(card_rows(a, c), view_keep_out(a), umasks[a][0])
                assert st == encode(card_rows(a, c), view_keep_out(a)), \
                    (a, ship, "the UP masks moved the stream")
            streams[(a, ship)] = st
    return dict(mats=mats, layout=lay_blob, ships=ships, tiles=tiles, umasks=umasks, slots={
        s: (mats.index(MAT["P." + s]), mats.index(MAT["F." + s])) for s in SHIPS}), streams, built


def db_lines(label, data):
    L = ["%s:" % label]
    for i in range(0, len(data), 24):
        L.append("    db " + ", ".join(str(b) for b in data[i:i + 24]))
    return L


def emit_ck(outdir, fam, part, streams):
    """build/rrgen/rrck<l|h>.inc: the run-entry part's data (rrckp.asm), and
    the host's streams beside it (rrck-<adapter>-<ship>.bin) for the row
    that holds the guest's to them byte for byte."""
    adapters = FAMILY[fam]
    L = ["; GENERATED by tools/rrpanel.py --emit - do not edit, do not commit",
         "; the cockpits' ART as the composer's ops (REGULUS-SPEC 13.2.1): the %s family"
         % fam, "%define CK_RSET " + ", ".join(str(r) for r in RSET),
         "CK_NMAT equ %d" % len(part["mats"]), "CK_UBAND equ %d" % UBAND,
         "CK_NSHIP equ %d" % len(SHIPS)]
    for a in adapters:
        L += db_lines("ck_tiles_%s" % a, part["tiles"][a])
        L.append("ck_umask_%s:                     ; the ROW masks, a plane's bands"
                 " (encode)" % a)
        for pl in part["umasks"][a]:
            for i in range(0, len(pl), 12):
                L.append("    dw " + ", ".join(str(v) for v in pl[i:i + 12]))
    L.append("ck_ships:                           ; dw the ops, db P, db F")
    for s in SHIPS:
        L.append("    dw ck_ops_%s" % s)
        L.append("    db %d, %d" % part["slots"][s])
    L += db_lines("ck_layout", part["layout"])
    for s in SHIPS:
        L += db_lines("ck_ops_%s" % s, part["ships"][s])
    for a in adapters:
        L.append("CK_MAX_%s equ %d" % (a.upper(), max(len(streams[(a, s)]) for s in SHIPS)))
    path = os.path.join(outdir, "rrck%s.inc" % ("h" if fam == "herc" else "l"))
    with open(path + ".tmp", "w") as f:
        f.write("\n".join(L) + "\n")
    os.replace(path + ".tmp", path)
    for (a, s), st in streams.items():
        with open(os.path.join(outdir, "rrck-%s-%s.bin" % (a, s)), "wb") as f:
            f.write(st)


# =====================================================================
# the include rrvid.asm assembles (REGULUS-SPEC 13.2)
# =====================================================================
RPH_SIZE = 40


def rrship_mod():
    import rrship
    return rrship


def _ship_classes():
    """rrship's classes, in its order (the hold's cells: the CGO field)."""
    import rrship
    assert [c["name"].lower() for c in rrship.CLASSES] == list(SHIPS)
    return rrship.CLASSES


def emit(outdir):
    os.makedirs(outdir, exist_ok=True)
    L = ["; GENERATED by tools/rrpanel.py --emit - do not edit, do not commit",
         "; the cockpit art and instrument layout per adapter (REGULUS-SPEC 13)",
         "RP_NBLOCK equ %d" % RP_NBLOCK, "RP_NUNDER equ %d" % RP_NUNDER,
         "RP_OWN equ %d" % RP_OWN,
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
         "TS_ROUTE equ %d" % TS_ROUTE, "TS_GAUGE equ %d" % TS_GAUGE,
         "RP_DV equ %d" % RP_DV, "RP_ARMMAX equ %d" % ARMOUR_MAX,
         "%define RP_HCAP " + ", ".join(str(bin(c["mask"]).count("1")) for c in _ship_classes()),
         "%define RP_PCAP " + ", ".join(str(bin(rrship_mod().hold_mask(k, (rrship_mod().U_PANNIER, 0))).count("1"))
                                        for k in range(len(_ship_classes()))),
         "RP_UPANNIER equ %d" % rrship_mod().U_PANNIER,
         "TS_CRED equ %d" % TS_CRED, "TS_SYS equ %d" % TS_SYS,
         "TS_CARGO equ %d" % TS_CARGO, "TS_JUMP equ %d" % TS_JUMP,
         "TS_UTIL0 equ %d" % TS_UTIL0, "TS_UTIL1 equ %d" % TS_UTIL1,
         "TS_TIER equ %d" % TS_TIER,
         "RP_PIPF equ 0x%02X" % RP_PIPF, "RP_PIPE equ 0x%02X" % RP_PIPE,
         "%define RP_PIPG8 " + ", ".join(str(b) for g in PIPS8 for b in g),
         "RP_MAXINST equ %d" % RP_MAXINST, "RP_TEXTMAX equ 22"]
    sizes = {}
    ck = {}
    for fam in ("lo", "herc"):
        part, streams, built = ck_family(fam)
        emit_ck(outdir, fam, part, streams)
        ck[fam] = (part, streams, built)
        for a in FAMILY[fam]:
            sizes[a] = {s_: len(streams[(a, s_)]) for s_ in SHIPS}
    L.append("%ifndef VID_P16                     ; VID's (VP assembles rp_p16 alone)")
    for adapter, fmt in (("herc", 1), ("cga", 2)):
        # one format a build (REGULUS-SPEC 13): VIDH Hercules', VIDC the CGA's
        L.append("%ifndef VIDB_CGA" if adapter == "herc" else "%else")
        A = ADAPTERS[adapter]
        c, inst, labels = ck[A["layout"]][2][(adapter, "corsair")]
        for s_ in SHIPS:
            stream = ck[A["layout"]][1][(adapter, s_)]
            rows = card_rows(adapter, ck[A["layout"]][2][(adapter, s_)][0])
            dec, used = decode(stream, A["stride"], A["h"])
            assert used == len(stream) and dec == rows, (adapter, s_)
        pfx = "rp_" + adapter
        pnames = list(PATS[adapter])
        cnames = [n for n, _ in COMBOS[adapter]]
        scan = [i for i in inst if i["type"] == IT_SCAN][0]
        sbx, sby, sbw, sbh = scan_box(adapter, scan)
        assert sbw * sbh <= SCAN_SAVE, (adapter, sbw, sbh)
        ppb = 8 // A["bpp"]
        L.append("RP_ABUF equ %d                 ; the ART buffer: the largest ship's stream"
                 % max(sizes[adapter].values()))
        L.append("RP_SCANB equ %d                ; vid_scan: the scanner's box, its bytes"
                 % (sbw * sbh))
        fx, fy = FPS_AT[A["layout"]]
        ppb_ = 8 // A["bpp"]
        L.append("RP_FPSX equ %d                   ; the FPS cells: x, row, bytes, rows" % fx)
        L.append("RP_FPSY equ %d" % fy)
        L.append("RP_FPSB equ %d" % ((fx + 4 * (8 if adapter == "herc" else 4) - 1) // ppb_ - fx // ppb_ + 1))
        L.append("RP_FPSR equ %d" % (8 if adapter == "herc" else 6))
        L.append("%s:" % pfx)
        L.append("    dw 0, %s_inst, %s_lab, %s_pat, %s_cmb, %s_dot" % ((pfx,) * 5))
        L.append("    dw %d, %d, %d, %d" % (sbx, sby, sbw, sbh))
        L.append("    db %d, %d, %d, %d" % (len(inst), {8: 3, 4: 2}[ppb], A["bpp"], A["stride"]))
        L.append("    dw %d, %d" % A["view"][:2])
        pa = PORTRAIT_AT[A["layout"]]
        L.append("    dw %d, %d, %d, %d, %d, %s" % (NURGENT, pa[0][0], pa[0][1], pa[1][0], pa[1][1],
                                                 "0" if adapter == "herc" else "rp_sfont"))
        assert len(inst) <= RP_MAXINST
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
                rec = (t, i["src"], i["x"], i["y"], textlen(A["layout"], i["src"]),
                       cnames.index(i["combo"]), 0, 0)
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
        L.append("RP_CF%s equ %d               ; an ALARM note's combo (15.5.1)"
                 % (adapter[0].upper(), cnames.index(FAIL_COMBO[adapter])))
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
    L.append("%endif")
    L.append("%else")
    # mode 0Dh (VP, REGULUS-SPEC 8.3, 13): the same records; the art is four
    # plane streams one after another (rrvp.asm expands each with the map
    # mask and read map select on its plane), patterns and combinations are
    # roles, a dot's fill is its role
    adapter = "p16"
    A = ADAPTERS[adapter]
    c, inst, labels = ck["lo"][2][(adapter, "corsair")]
    # an instrument's text sits on an 8-pixel byte here and the LO layout
    # places it there (c.tgrid); a label is at any pixel (rrvp.asm vid_text
    # shifts it: vp_tsh)
    pfx = "rp_p16"
    pnames = list(PATS[adapter])
    cnames = [n for n, _ in COMBOS[adapter]]
    scan = [i for i in inst if i["type"] == IT_SCAN][0]
    sbx, sby, sbw, sbh = scan_box(adapter, scan)
    assert 4 * sbw * sbh <= SCAN_SAVE_P16, (adapter, sbw, sbh)
    L.append("RP_ABUF equ %d                 ; the ART buffer: the largest ship's four planes"
             % max(sizes[adapter].values()))
    L.append("RP_SCANB equ %d                ; vid_scan: the scanner's box, four planes"
             % (4 * sbw * sbh))
    fx, fy = FPS_AT["lo"]
    L.append("RP_FPSX equ %d" % fx)
    L.append("RP_FPSY equ %d" % fy)
    L.append("RP_FPSB equ %d" % ((fx + 15) // 8 - fx // 8 + 1))
    L.append("RP_FPSR equ 6")
    L.append("%s:" % pfx)
    L.append("    dw 0, %s_inst, %s_lab, %s_pat, %s_cmb, %s_dot" % ((pfx,) * 5))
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
            rec = (t, i["src"], i["x"], i["y"], textlen("lo", i["src"]),
                   cnames.index(i["combo"]), 0, 0)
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
    L.append("RP_CFP equ %d               ; an ALARM note's combo (15.5.1)"
             % cnames.index(FAIL_COMBO[adapter]))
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
    L.append("%endif")
    for a_ in ("cga", "p16", "herc"):
        L.append("; sizes %s: " % a_ + ", ".join("%s %d" % kv for kv in sizes[a_].items()))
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
            ehull=(0, 1), hit=(0, 1), armour=(0, 1), earmour=(0, 1), gauge=(0, 255),
            subspace=(0, 255), text=" " * 24, dot=None)
SAMPLE = dict(speed=(1900, 3100), energy=(260, 400), shield=(55, 180), hull=(120, 120),
              eshield=(20, 160), ehull=(70, 120), range=3460, name="GUNSHIP",
              msg="TARGET SHIELDS LOW", fps="12.5", dot=(0.45, -0.3, True),
              hit=(1, 1), ammo=ammo_text(0xFF, 2, 5, 7), lock="LO..", warn="MSL!", route="SHD",
              armour=(150, 192), earmour=(96, 192), gauge=(160, 255), glab="JMP",
              subspace=(160, 255), jump=(3, 6))


def pips(held, cap):
    """The JUMP field's characters (rrvidhud vid_format's TS_JUMP)."""
    cap = min(cap, JPIPS)
    return "".join(chr(RP_PIPF if k < held else RP_PIPE) for k in range(cap))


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
             RP_DV: "hit", RP_DV + 4: "armour", RP_DV + 8: "earmour", RP_DV + 12: "gauge",
             RP_DV + 16: "subspace"}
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
                    TS_ROUTE: s.get("route", "BAL"), TS_GAUGE: s.get("glab", "   "),
                    TS_JUMP: pips(*s.get("jump", (0, 0))), TS_CRED: "CR 120", TS_SYS: "SOL - HIGHDOCK",
                    TS_CARGO: "0/6", TS_UTIL0: s.get("u0", "MNT"),
                    TS_UTIL1: s.get("u1", "JAM"), TS_TIER: s.get("tier", "T5")}.get(i["src"], "")
            text = text[:textlen(ADAPTERS[adapter]["layout"], i["src"])].ljust(textlen(ADAPTERS[adapter]["layout"], i["src"]))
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
        g = (PIPS8[o - RP_PIPF] if o in (RP_PIPF, RP_PIPE)
             else glyphs.get(o if 32 <= o < 96 else 63, [0] * 8))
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


def report(sizes):
    """Every build: each ship's RESIDENT art (its stream: VID's buffer holds
    the picked ship's) per adapter, worst and average (REGULUS-SPEC 13.2.1)."""
    print("rrpanel: resident art by ship (bytes): " + " ".join("%7s" % s[:7].upper() for s in SHIPS)
          + "    worst  average")
    for a in ("cga", "p16", "herc"):
        v = [sizes[a][s] for s in SHIPS]
        print("rrpanel:   %-4s" % a + " " * 25 + " ".join("%7d" % n for n in v)
              + "  %7d  %7d" % (max(v), sum(v) // len(v)))


def selfcheck():
    sizes = emit(os.path.join(ROOT, "build", "rrgen"))
    report(sizes)
    print("rrpanel: selfcheck PASS - every ship's art is its ops drawn in 8x8 tiles, "
          "every stream decodes to its card")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--emit", metavar="DIR")
    ap.add_argument("--png", metavar="DIR", nargs="?", const=os.path.join(ROOT, "build", "rrpanel"))
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.emit:
        s = emit(a.emit)
        report(s)
    if a.png:
        previews(a.png)
    if a.selfcheck:
        selfcheck()
    if not (a.emit or a.png or a.selfcheck):
        ap.print_help()


if __name__ == "__main__":
    main()
