#!/usr/bin/env python3
"""rrtitle.py - Regulus Run's FRONT SCREEN, the host's half (docs/REGULUS-SPEC.md
15.9, 19.7.1): what SHL's title puts in the view and round it, written once.

    python3 tools/rrtitle.py --emit DIR      # build/rrgen/rrtitle.inc: SHL's
                                             # static art and tables
    python3 tools/rrtitle.py --check         # the view's places hold (below)
    python3 tools/rrtitle.py --png DIR       # the page rendered (page()) per
                                             # adapter and state

THE VIEW (Layout A, the owner's choice): the selected slot's ship turning as
SHL's sh_scene makes it, a PLANET's limb along the view's bottom edge drawn
by R3D with RRSF_BDKEEP (11.3.5: drawn once a page, then kept), and the
class's NAME PLATE with six stat bars in the view's UPPER LEFT, kept clear of
the dust by RRSF_DUSTX. --check proves, with rrrender's own boxes, that the
ship's box - every class's model through a whole turn - never touches the
plate's nor the planet's, so R3D's erase never reaches either.

THE ART is SHL's own, small and static (15.9): 1bpp GLYPHS of SHL's (the
bars' segments, the coin, the card's edges, the empty portrait's frame)
drawn by sh_run in an attribute's colours like a font glyph, and TILES in
each adapter's own format (the crowns, the pilot's portrait) - a tile is one
cell of a row at the row's scale and height. The portrait is rrface.py's
OWN_PILOT, `neutral` frame, read through rrface's public functions; nothing
of the cockpit's ART pipeline is touched.
"""
import argparse
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rrtables as T          # noqa: E402
import rrrender as R          # noqa: E402
import rrship as SHIP         # noqa: E402

# --- sh_scene (rrshl.asm), bit for bit --------------------------------------
SH_DIST = 270
SH_TILT_S, SH_TILT_C = 5520, 15426
SH_NDUST = 16
LIGHT = (-7318, -12197, -8131)
SINT = [0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756,
        5139, 5520, 5897, 6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765, 9102, 9434,
        9760, 10080, 10394, 10702, 11003, 11297, 11585, 11866, 12140, 12406, 12665, 12916, 13160,
        13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978, 15137, 15286, 15426, 15557,
        15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384]
GEO = {"cga": "cga", "vga": "planar16", "herc": "herc"}


def sh_sin(a):
    a &= 255
    b = a & 0x7F
    if b > 64:
        b = 128 - b
    v = SINT[b]
    return -v if a & 0x80 else v


def m14(a, b):
    return (a * b) >> 14


def basis(ang):
    s, c = sh_sin(ang), sh_sin(ang + 64)
    return [[c, m14(s, SH_TILT_S), -m14(s, SH_TILT_C)],
            [0, SH_TILT_C, SH_TILT_S],
            [s, -m14(c, SH_TILT_S), m14(c, SH_TILT_C)]]


# --- the planet and the plate, by layout ------------------------------------
# (view vector, radius tangent 4.12; the mock-up's Layout A, NOTES Revision 2)
PLANET = {"lo": dict(dir=(-0.10, 0.80, 1), radius=2560),
          "herc": dict(dir=(-0.06, 0.485, 1), radius=1280)}
NIGHT = (70, 60)               # the night side down and right: the limb lit
PLANET_INK = ("steel", 5)
NIGHT_INK = ("night", 5)       # a dark steel night side (the mock-up's)
# the plate: view pixels x0, y0, x1, y1 (exclusive): the name's row and six
# bar rows, cell aligned (SHL's rows), with a pixel of margin
PLATE = {"lo": (0, 0, 72, 58), "herc": (0, 0, 120, 64)}


def lay(adapter):
    return "herc" if adapter == "herc" else "lo"


def planet_bd(adapter):
    p = PLANET[lay(adapter)]
    return {"kind": "planet", "dir": R.unit(p["dir"]), "radius": p["radius"],
            "mat": PLANET_INK[0], "shade": PLANET_INK[1], "night": list(NIGHT),
            "nightmat": NIGHT_INK[0], "nightshade": NIGHT_INK[1]}


def class_model(cls):
    return SHIP.CLASSES[cls]["model"]


def title_scene(cls, tick, adapter, planet=True, plate=True):
    """SHL's TITLE packet for the class `cls` at the tick counter `tick`
    (sh_scene: yaw (tick >> 1) & 255)."""
    sc = {"objects": [{"model": class_model(cls), "level": 0, "centre": (0, 0, SH_DIST),
                       "basis": basis((tick >> 1) & 255), "range": SH_DIST}],
          "light": LIGHT, "motion": {"move": 3}}
    if planet:
        sc["backdrop"] = planet_bd(adapter)
        sc["bdkeep"] = True
    if plate:
        sc["dustx"] = list(PLATE[lay(adapter)])
    return sc


def ship_boxes(adapter):
    """The ship's box (card bytes) for every model a class flies, a whole
    turn (every yaw step SHL makes): their union, and the planet's box."""
    g = T.ADAPTERS[GEO[adapter]]
    u = None
    for m in sorted({class_model(c) for c in range(SHIP.CLASS_N)}):
        for ang in range(256):
            sc = {"objects": [{"model": m, "level": 0, "centre": (0, 0, SH_DIST),
                               "basis": basis(ang), "range": SH_DIST}], "light": LIGHT}
            fr = R.render(sc, g)
            b = fr.slots[1]
            if b:
                u = b if u is None else (min(u[0], b[0]), min(u[1], b[1]), max(u[2], b[2]), max(u[3], b[3]))
    fr = R.render({"objects": [], "light": LIGHT, "backdrop": planet_bd(adapter)}, g)
    return u, fr.slots[0]


def check():
    bad = 0
    for ad in ("cga", "vga", "herc"):
        g = T.ADAPTERS[GEO[ad]]
        ship, pl = ship_boxes(ad)
        pb = R.px_box(g, *PLATE[lay(ad)])
        t1, t2 = R._touch(ship, pl), R._touch(ship, pb)
        print("%-4s ship %s planet %s plate %s: ship/planet %s, ship/plate %s"
              % (ad, ship, pl, pb, "TOUCH" if t1 else "clear", "TOUCH" if t2 else "clear"))
        bad += t1 + t2
    print("rrtitle: the view's places %s" % ("hold" if not bad else "FAIL"))
    return bad == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit")
    ap.add_argument("--png")
    a = ap.parse_args()
    ok = True
    if a.check:
        ok = check()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
