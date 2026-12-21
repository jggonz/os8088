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


# --- RESULT's VIEW (REGULUS-SPEC 18.22.2): a scene by the ending alone -------
# sh_rscene (rrshl.asm), bit for bit. The ENDING: a run's sh_rend 1..4
# (KILLED, REGULUS, STRANDED, ADRIFT) as 0..3, else a fight's sh_rres 0..4
# (FIGHT OVER, YOU WON, DESTROYED, ENEMY ESCAPED, CONTACT LOST) as 4..8
RS_SHIP, RS_DRIFT, RS_WRECK, RS_DYSON, RS_GATE = range(5)
RS_NAMES = ("SHIP", "DRIFT", "WRECK", "DYSON", "GATE")
RESULT_SCENE = [RS_WRECK, RS_DYSON, RS_GATE, RS_DRIFT,
                RS_SHIP, RS_SHIP, RS_WRECK, RS_SHIP, RS_SHIP]
ENDINGS = ("KILLED", "REGULUS", "STRANDED", "ADRIFT",
           "FIGHT OVER", "YOU WON", "DESTROYED", "ENEMY ESCAPED", "CONTACT LOST")
RSF_WRECK, RSF_FIELD, RSF_DRIFT = 1, 2, 4      # the wreck, not the hull; the
SCENE_FLAGS = [0, RSF_DRIFT, RSF_WRECK | RSF_FIELD | RSF_DRIFT, 0, 0]   # fields; adrift
WRECK_MODEL = 21                # rrmodel's "wreck" (a prop: the guest slot)
WRECK_DIST = 150                # half-metres: nearer than the title's ship
ROLL_ANG = 24                   # the tilt about the view axis, 256ths of a turn
ROLL_S, ROLL_C = SINT[ROLL_ANG], SINT[64 - ROLL_ANG]
DUST_ROLL = 96                  # RRSC_ROLL a packet: the dust wheels, adrift
# the templates' records: one for both layouts (inside Hercules' narrower
# view: 0.556 across, 0.4 down in tangent)
TPL_BD = {
    RS_DYSON: dict(kind="dyson", dir=(0.25, -0.14, 1), radius=1050, night=(40, 120)),
    RS_GATE: dict(kind="gate", dir=(0.0, -0.02, 1), radius=1500, night=(0, 127)),
}
# the wreck's two debris fields by layout: cx, cy, rx, ry, seed, n, tick
# (SHL's clock), ink0, ink1, hot, roll (rrrender's field records)
FIELD_HOT = 4 * 8 + 0           # rrsim INK_FD_HOT[3]: embers cooling
FIELDS = {"lo": [(128, 64, 64, 42, 0x5A17, 16, FIELD_HOT), (196, 36, 30, 18, 0x2B3C, 10, 0xFF)],
          "herc": [(224, 104, 112, 68, 0x5A17, 16, FIELD_HOT), (344, 58, 52, 30, 0x2B3C, 10, 0xFF)]}


def result_index(rend, rres):
    return rend - 1 if rend else 4 + rres


def tpl_bd(sc):
    d = TPL_BD[sc]
    return {"kind": d["kind"], "dir": R.unit(d["dir"]), "radius": d["radius"],
            "night": list(d["night"]), "variant": 0, "mat": "sun", "shade": 7}


def result_scene(rend, rres, cls, tick, adapter):
    """SHL's RESULT packet (sh_rscene) for a run's ending `rend` (0: a fight's,
    `rres`), the player's class `cls`, at SHL's tick `tick`."""
    sc_id = RESULT_SCENE[result_index(rend, rres)]
    f = SCENE_FLAGS[sc_id]
    ang = (tick >> 2 if f & RSF_DRIFT else tick >> 1) & 255
    bs = basis(ang)
    dist = SH_DIST
    if f & RSF_DRIFT:
        bs = [[(v[0] * ROLL_C >> 14) - (v[1] * ROLL_S >> 14),
               (v[0] * ROLL_S >> 14) + (v[1] * ROLL_C >> 14), v[2]] for v in bs]
    if f & RSF_WRECK:
        dist = WRECK_DIST
    sc = {"objects": [{"model": WRECK_MODEL if f & RSF_WRECK else class_model(cls), "level": 0,
                       "centre": (0, 0, dist), "basis": bs, "range": dist}],
          "light": LIGHT, "motion": {"move": 0, "roll": DUST_ROLL} if f & RSF_DRIFT else {"move": 3}}
    if sc_id == RS_SHIP:
        sc["backdrop"] = planet_bd(adapter)
    elif sc_id in TPL_BD:
        sc["backdrop"] = tpl_bd(sc_id)
    if "backdrop" in sc:
        sc["bdkeep"] = True             # (a template is never kept: 11.3.5)
    if f & RSF_FIELD:
        sc["fields"] = [[cx, cy, rx, ry, seed, n, (tick >> 1) & 255, 3 * 8 + 0, 0 * 8 + 4, hot, 0]
                        for cx, cy, rx, ry, seed, n, hot in FIELDS[lay(adapter)]]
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


# =====================================================================
# THE ART AND THE TABLES (build/rrgen/rrtitle.inc, SHL's)
# =====================================================================
ROLE = T.ROLE
# COLOUR SLOTS: the title page's attributes name a SLOT 0..15 (its low
# nibble, SHPF_MAP), and each card has a map: CGA (ink, paper) 0..3,
# Hercules lit or not, mode 0Dh a role a VGA and one an EGA (whose own 16
# would turn violet1 or steel1 dark grey: REGULUS-SPEC 15.9.3)
SLOTS = [  # name, CGA ink/paper, Herc ink/paper, VGA ink/paper, EGA ink/paper
    ("BLANK", (0, 0), (0, 0), ("black", "black"), ("black", "black")),
    ("LAB", (1, 0), (1, 0), ("grey3", "black"), ("grey3", "black")),
    ("NAME", (3, 0), (1, 0), ("cyan", "black"), ("cyan", "black")),
    ("VAL", (3, 0), (1, 0), ("white", "black"), ("white", "black")),
    ("NODE", (1, 0), (1, 0), ("green2", "black"), ("green2", "black")),
    ("SEL", (0, 1), (0, 1), ("black", "cyan"), ("black", "cyan")),
    ("FKEY", (3, 1), (1, 0), ("cyan", "violet1"), ("white", "violet2")),
    ("FWORD", (0, 1), (0, 1), ("grey3", "violet1"), ("black", "violet2")),
    ("CYAN", (1, 0), (1, 0), ("cyan", "black"), ("cyan", "black")),
    ("EDGE", (1, 0), (1, 0), ("steel2", "black"), ("steel2", "black")),
    ("COIN", (3, 0), (1, 0), ("yellow", "black"), ("yellow", "black")),
    ("BAR0", (1, 0), (1, 0), ("green2", "black"), ("green2", "black")),
    ("BAR1", (1, 0), (1, 0), ("yellow", "black"), ("yellow", "black")),
    ("BAR2", (1, 0), (1, 0), ("orange", "black"), ("orange", "black")),
    ("BAR3", (1, 0), (1, 0), ("red2", "black"), ("red2", "black")),    # (CGA: the pages'
                                    # danger is BAROFF's magenta instead, sh_red, 15.8.5)
    ("BAROFF", (2, 0), (1, 0), ("grey1", "black"), ("grey1", "black")),
]
SLOT = {n: i for i, (n, *_r) in enumerate(SLOTS)}
# THE TITLE'S RAMP (SHA_RAMP): the ink by glyph row; Hercules greys rows 5-7
RAMP_CGA = [3, 3, 3, 1, 1, 2, 2, 2]
RAMP_P16 = ["white", "yellow", "yellow", "orange", "orange", "red2", "red2", "red2"]
RAMP_HERC = [0, 0, 0, 0, 0, 1, 1, 1]          # 1: the row greyed (55h / AAh)

# SHL'S OWN GLYPHS (SHA_OWN, a character below 80h): 8 rows, bit 7 left
OWN = [
    ("BB", [0, 0xEE, 0xEE, 0xEE, 0xEE, 0xEE, 0, 0]),         # a bar cell: both segments lit,
    ("BU", [0, 0xE0, 0xE0, 0xE0, 0xE0, 0xEE, 0, 0]),         # the left one,
    ("UU", [0, 0, 0, 0, 0, 0xEE, 0, 0]),                     # neither (a dash each)
    ("COIN", [0x3C, 0x7E, 0xE7, 0xDF, 0xDF, 0xE7, 0x7E, 0x3C]),  # the CROWNS' coin
    ("CL", [0x07] + [0x04] * 7),                             # the card's corner, left,
    ("HL", [0xFF] + [0] * 7),                                # its top and foot,
    ("CR", [0xE0] + [0x20] * 7),                             # its corner, right,
    ("LE", [0x04] * 8),                                      # its left side,
    ("RE", [0x20] * 8),                                      # its right
    ("PTL", [0x7F] + [0x40] * 7),                            # NO PILOT's frame
    ("PT", [0xFF] + [0] * 7),
    ("PTR", [0xFE] + [0x02] * 7),
    ("PL", [0x40] * 8),
    ("PR", [0x02] * 8),
    ("PBL", [0x40] * 6 + [0x7F, 0]),
    ("PB", [0] * 6 + [0xFF, 0]),
    ("PBR", [0x02] * 6 + [0xFE, 0]),
]
OWNI = {n: i for i, (n, _g) in enumerate(OWN)}

CROWN = [            # 15 x 13: Y gold, O shade, B band, P pearl, G gem, R ruby
    ".P.....P.....P.",
    "PYP...PYP...PYP",
    ".Y.....Y.....Y.",
    ".YY...YYY...YY.",
    ".YYY.YYYYY.YYY.",
    ".YYYYYYYYYYYYY.",
    ".YYYYYYYYYYYYY.",
    ".YYYYYYYYYYYYY.",
    "..OOOOOOOOOOO..",
    ".BBBBBBBBBBBBB.",
    ".BBGBBBRBBBGBB.",
    ".BBBBBBBBBBBBB.",
    ".OOOOOOOOOOOOO.",
]
CROWN_COL = {"p16": dict(Y="yellow", O="orange", B="orange", P="white", G="cyan", R="red2"),
             "cga": dict(Y=3, O=2, B=2, P=1, G=1, R=3),
             "herc": dict(Y=1, O=0, B=1, P=1, G=0, R=0)}

# THE LAYOUT (cells and scanlines): the view's frame, the title centred
# between it and the card (equal gaps, REGULUS-SPEC 15.9.1), the card's
# border rows one scanline each, its rows (Hercules': TALL, 11 scanlines -
# the portrait's 44 rows unbroken), the foot bar
# (REGULUS-SPEC 15.8.6) a PADDED row's down byte: SH_TALL | SH_PAD | 9 - a
# scanline of each cell's paper, then the glyphs at TALL 8
SH_PAD = 0x40
PAD9 = 0x80 | SH_PAD | 9
LAYOUT = {
    "lo": dict(W=320, cells=40, view=(32, 8, 256, 128), ty=139, tsc=(2, 2), cx=1, cbt=157,
               c0=158, cp=8, ch=8, cbb=190, fy=191, nfy=192, nfd=1, pcells=3, prow0=2, ny=9, by0=18, bp=8,
               px=4, foot=40),
    "herc": dict(W=720, cells=90, view=(136, 16, 448, 208), ty=237, tsc=(4, 3), cx=24, cbt=272,
                 c0=273, cp=11, ch=11, cbb=317, fy=320, nfy=320, nfd=PAD9, pcells=6, prow0=0, ny=20, by0=30, bp=8,
                 px=17, foot=64),
}
STAT_BARS = [("SPD", 0), ("TRN", 1), ("SHD", 2), ("HUL", 3), ("ARM", 4), ("HLD", 7)]
TT_CROWN, TT_PORT = 0x80, 0x81


def nr_own():
    """(REGULUS-SPEC 15.10) NEW RUN's own glyphs after the title's: rrnrart's
    marks, icons, ship silhouettes and the shared portrait (SIL: on 320 x
    200 it is these glyphs in slot BAROFF, its pixels the tile's would be)"""
    import rrnrart as ART
    return ART.nr_own()


def ad_lay(ad):
    return LAYOUT["herc" if ad == "herc" else "lo"]


def crown_pixels(ad):
    """The crown, one title cell: lo 16 x 16, Hercules 32 x 24 (roles,
    CGA colours or lit)."""
    key = "p16" if ad == "vga" else ad
    src = CROWN[1:] if ad == "herc" else CROWN
    rows_out, sx, w = (24, 2, 32) if ad == "herc" else (16, 1, 16)
    n = len(src)
    idx = [min(n - 1, (i * n) // rows_out) for i in range(rows_out)]
    out = []
    for i in idx:
        line = []
        for ch in src[i]:
            v = 0 if ch == "." else CROWN_COL[key][ch]
            if isinstance(v, str):
                v = ROLE[v]
            line += [v] * sx
        line += [0] * (w - len(line))
        out.append(line)
    return out


def portrait_pixels(ad):
    """rrface's OWN_PILOT, `neutral` (its public frame_pixels), in the card's
    portrait cells: lo 24 x 32 (the 28 rows two down), Hercules 48 x 44."""
    import rrface as F
    p = [q for q in F.pilots() if q.name == F.OWN_PILOT][0]
    img = F.frame_pixels(p, {"vga": "p16", "cga": "cga", "herc": "herc"}[ad], "neutral")
    L = ad_lay(ad)
    w, h = 8 * L["pcells"], 4 * L["ch"]
    out = [[0] * w for _ in range(h)]
    for y, row in enumerate(img):
        for x, v in enumerate(row):
            out[y + L["prow0"]][x] = v
    return out


def tile_bytes(px, ad):
    """A tile's pixels (w x h, w a multiple of 8) in the card's own format,
    a scanline at a time: CGA 2 bits a pixel; Hercules 1; mode 0Dh four
    planes, plane 0 first, each w/8 bytes."""
    out = bytearray()
    for row in px:
        if ad == "cga":
            for x in range(0, len(row), 4):
                b = 0
                for k in range(4):
                    b = b << 2 | (row[x + k] & 3)
                out.append(b)
        elif ad == "herc":
            for x in range(0, len(row), 8):
                out.append(sum((1 << (7 - k)) for k in range(8) if row[x + k]))
        else:
            for pl in range(4):
                for x in range(0, len(row), 8):
                    out.append(sum((1 << (7 - k)) for k in range(8) if row[x + k] >> pl & 1))
    return bytes(out)


def tiles(ad):
    """[pixels] by tile id: 0 the crown, then the portrait's cells row by row,
    then (REGULUS-SPEC 15.10) NEW RUN's portraits, 3 x 4 cells of its grid
    each (rrnewrun.port_pixels): nr_tiles' ids"""
    L = ad_lay(ad)
    out = [crown_pixels(ad)]
    pp = portrait_pixels(ad)
    for r in range(4):
        for c in range(L["pcells"]):
            out.append([row[8 * c:8 * c + 8] for row in pp[r * L["ch"]:(r + 1) * L["ch"]]])
    out += nr_tiles(ad)[1]
    return out


NR_PORTS = tuple("%d" % c for c in range(SHIP.PILOT_N)) + ("S",)
                                # NEW RUN's portraits (REGULUS-SPEC 25.3): a
                                # MET pilot's own face by card, then the
                                # shared silhouette every pilot not met wears


def nr_tiles(ad):
    """NEW RUN's portrait tiles -> ({'0'..'5'|'S': first tile id}, [pixels]):
    a portrait the title's own (VANCE on 320 x 200) is the title's tiles; the
    silhouette off Hercules SHL's glyphs (SIL0..)"""
    import rrnewrun as N
    L = N.lay(ad)
    cw, ch = L["cw"], L["ch"]
    first, out = {}, []
    base = 1 + 4 * ad_lay(ad)["pcells"]
    for k in NR_PORTS:
        p, met = (1, False) if k == "S" else (int(k), True)
        px = N.port_pixels(ad, p, met)
        if p == 0 and met and px == portrait_pixels(ad):
            first[k] = 0x81
            continue
        if k == "S" and ad != "herc":       # (the glyphs SIL0.., checked below)
            import rrnrart as ART
            bm = ART.silhouette_bitmap()
            ink = {"cga": 2, "vga": ROLE["grey1"]}[ad]
            assert px == [[ink if v else 0 for v in row] for row in bm], ad
            first[k] = 0
            continue
        first[k] = 0x80 + base + len(out)
        for r in range(4):
            for c in range(3):
                out.append([row[cw * c:cw * c + cw] for row in px[r * ch:(r + 1) * ch]])
    assert base + len(out) <= 0x80, "a tile id is 80h + 0..7Fh"
    return first, out


def port_geom(ad):
    """A portrait tile's geometry (sh_tport, REGULUS-SPEC 15.9.8): the
    title's portrait cells across (pc) and its face's first row (oyt); NEW
    RUN's first portrait tile (nb, a tile id less 80h), the card of its first
    portrait (nf), its face's first row (oyn); the silhouette's first tile
    (sil, 0: none - the glyphs SIL0..)"""
    import rrnewrun as N
    L, NL = ad_lay(ad), N.lay(ad)
    first = nr_tiles(ad)[0]
    nr = sorted((v, int(k)) for k, v in first.items() if k != "S" and v > 0x81)
    nb = 1 + 4 * L["pcells"]
    assert nr[0][0] - 0x80 == nb
    for i, (v, k) in enumerate(nr):
        assert (v - 0x80 - nb) == 12 * i and k == nr[0][1] + i, (ad, nr)
    import rrface as F
    H = F.SIZE["herc" if ad == "herc" else "lo"][1]
    sil = first["S"] - 0x80 if first["S"] else 0
    assert not sil or sil == nb + 12 * len(nr)
    return dict(pc=L["pcells"], oyt=L["prow0"], nb=nb, nf=nr[0][1],
                oyn=(4 * NL["ch"] - H) // 2, sil=sil)


def port_compose(asset, planes, cols, idx, oy, wb, ch):
    """sh_tport, bit for bit: a portrait's tile made out of its RFA (the
    store's, rrface.art_asset at offset 0) - the base, its NEUTRAL frame's
    eyes and mouth over it, cell idx of cols across, the face from row oy;
    mode 0Dh's base sits at phase 4, so a tile byte is two nibbles"""
    nb, H = asset[0], asset[1]
    base = struct.unpack_from("<H", asset, 4)[0]
    ovs = [struct.unpack_from("<BBBBH", asset, 22 + 6 * asset[6 + k]) for k in (0, 1)]

    def raw(p, y, b):
        if y < 0 or y >= H or b >= nb:
            return 0
        for b0, y0, obn, h, off in ovs:
            if b0 <= b < b0 + obn and y0 <= y < y0 + h:
                return asset[off + (p * h + y - y0) * obn + b - b0]
        return asset[base + (p * H + y) * nb + b]
    c, r = idx % cols, idx // cols
    out = bytearray()
    for j in range(ch):
        y = r * ch + j - oy
        for p in range(planes):
            for k in range(wb):
                b = c * wb + k
                out.append((raw(p, y, b) << 4 | raw(p, y, b + 1) >> 4) & 255 if planes == 4
                           else raw(p, y, b))
    return bytes(out)


def port_tiles_check(ad, ts):
    """Every portrait tile of tiles(ad) is port_compose's out of its pilot's
    RFA (the title's VANCE, NEW RUN's cards by id), and the Hercules'
    silhouette sil_tile's"""
    import rrface as F
    import rrfac
    g = port_geom(ad)
    adp = {"vga": "p16", "cga": "cga", "herc": "herc"}[ad]
    planes = 4 if ad == "vga" else 1
    ids, rfa = F.by_id(), {}
    assert F.ADP[adp]["at"][0][0] % F.ADP[adp]["ppb"] == (4 if planes == 4 else 0)
    assert F.ADP[adp]["at"][1][0] % F.ADP[adp]["ppb"] == (4 if planes == 4 else 0)

    def check(t, pid, cols, idx, oy):
        px = ts[t]
        wb = len(px[0]) * (2 if ad == "cga" else 1) // 8
        if pid not in rfa:
            rfa[pid] = F.art_asset(ids[pid], adp, 0)
        got = port_compose(rfa[pid], planes, cols, idx, oy, wb, len(px))
        assert got == tile_bytes(px, ad), "sh_tport: %s tile %d is not its RFA's" % (ad, t)
    for i in range(4 * g["pc"]):
        check(1 + i, rrfac.P_VANCE, g["pc"], i, g["oyt"])
    end = g["sil"] or len(ts)
    for t in range(g["nb"], end):
        i = t - g["nb"]
        check(t, rrfac.P_VANCE + g["nf"] + i // 12, 3, i % 12, g["oyn"])
    if g["sil"]:
        assert len(ts) == g["sil"] + 12 and ad == "herc"
        for i in range(12):
            assert sil_tile(i) == tile_bytes(ts[g["sil"] + i], ad), \
                "sh_tport: the Hercules' silhouette tile %d is not SHL's glyphs'" % i
    else:
        assert len(ts) == end


def sil_tile(cell):
    """sh_tport's Hercules silhouette, bit for bit: tile cell (3 x 4 of 16 x
    13) out of SHL's glyphs SIL0.. (the 24 x 32 bitmap, three glyphs a row),
    a pixel twice across, row y the bitmap's (8 y) // 13, and the not-met
    checker (x + y even lit)"""
    own = [(n, bytes(g)) for n, g in OWN + nr_own()]
    i0 = [n for n, _g in own].index("SIL0")
    gl = b"".join(g for _n, g in own)
    dbl = [((n >> 3) & 1) * 0xC0 | ((n >> 2) & 1) * 0x30 | ((n >> 1) & 1) * 0x0C | (n & 1) * 3
           for n in range(16)]
    c, r = cell % 3, cell // 3
    out = bytearray()
    for j in range(13):
        y = r * 13 + j
        sy = y * 8 // 13
        b = gl[(i0 + (sy >> 3) * 3 + c) * 8 + (sy & 7)]
        m = 0xAA if y % 2 == 0 else 0x55
        out += bytes([dbl[b >> 4] & m, dbl[b & 15] & m])
    return bytes(out)


def class_bars(cls):
    b = SHIP.bars(cls)
    return [b[k] for _, k in STAT_BARS]


def emit(outdir):
    K = R.abi_equs()
    L = ['; rrtitle.inc - generated by tools/rrtitle.py --emit (REGULUS-SPEC 15.9). DO NOT EDIT.']
    for i, (n, *_r) in enumerate(SLOTS):
        L.append('TS_%s equ %d' % (n, i))
    for i, (n, _g) in enumerate(OWN + nr_own()):
        L.append('TG_%s equ %d' % (n, i))
    assert len(OWN + nr_own()) <= 0x80, "an own glyph is a character under 80h"
    for ad, tag in (("cga", "LO"), ("herc", "HE")):
        for k, v in nr_tiles(ad)[0].items():
            L.append('NRT_%s_%s equ %d' % (tag, k, v))
    L.append('%macro NRT_TAB 1        ; (25.3) the cards\' faces, then the silhouette')
    L.append('    db ' + ', '.join('NRT_%1_' + k for k in NR_PORTS))
    L.append('%endmacro')
    assert nr_tiles("cga")[0] == nr_tiles("vga")[0]
    for ad, tag in (("cga", "LO"), ("herc", "HE")):
        g = port_geom(ad)
        for k in ("pc", "oyt", "nb", "nf", "oyn", "sil"):
            L.append('SHT_%s_%s equ %d' % (tag, k.upper(), g[k]))
    L.append('TT_CROWN equ 80h')
    L.append('TT_PORT equ 81h')
    L.append('SHT_NCLASS equ %d' % SHIP.CLASS_N)
    L.append('SHT_NBAR equ %d' % len(STAT_BARS))
    L.append('SHT_KREC equ %d' % R.KEEP_REC)
    for n, v in (("WRECK", WRECK_MODEL), ("WDIST", WRECK_DIST), ("ROLL_S", ROLL_S),
                 ("ROLL_C", ROLL_C), ("DROLL", DUST_ROLL), ("F_WRECK", RSF_WRECK),
                 ("F_FIELD", RSF_FIELD), ("F_DRIFT", RSF_DRIFT)):
        L.append('SHR_%s equ %d' % (n, v))
    assert R.model_name(WRECK_MODEL) == "wreck"
    L.append('%macro RRTITLE_DATA 0     ; (the data: where SHL puts it)')

    def db(label, data, per=16):
        L.append('%s:' % label if label else '')
        data = list(data)
        for k in range(0, len(data), per):
            L.append('    db ' + ', '.join('%d' % v for v in data[k:k + per]))
    db('sh_cmcga', [(c[0] | c[1] << 2) for _n, c, _h, _v, _e in SLOTS])
    db('sh_cmherc', [((3 if h[0] else 0) | (3 if h[1] else 0) << 2) for _n, _c, h, _v, _e in SLOTS])
    db('sh_cmvga', [(ROLE[v[0]] | ROLE[v[1]] << 4) for _n, _c, _h, v, _e in SLOTS])
    db('sh_cmega', [(ROLE[e[0]] | ROLE[e[1]] << 4) for _n, _c, _h, _v, e in SLOTS])
    db('sh_rpcga', RAMP_CGA)
    db('sh_rpherc', RAMP_HERC)
    db('sh_rpp16', [ROLE[v] for v in RAMP_P16])
    db('sh_own', [b for _n, g in OWN + nr_own() for b in g])
    db('sh_cmdl', [class_model(c) for c in range(SHIP.CLASS_N)])
    db('sh_cbars', [v for c in range(SHIP.CLASS_N) for v in class_bars(c)])
    L.append('sh_slabs: db ' + ', '.join("'%s'" % n for n, _k in STAT_BARS))
    L.append('sh_croles: db ' + ', '.join("'%-8s'" % c['role'][:8] for c in SHIP.CLASSES))
    import rrface as F
    # NUL-padded to the 8-byte stride, never space-padded: sh_bstr copies to
    # the NUL, so a padding blank would carry TS_NAME onto the card where
    # licence_lines' name is the name's own cells and its blanks slot 0
    L.append("sh_pilot: db " + ", ".join(
        ", ".join(["'%s'" % n[:7]] + ["0"] * (8 - len(n[:7]))) for n in PILOT_NAMES))
    L.append("SH_PILOTB equ 8")
    for ad in ("lo", "herc"):
        b = R.pack_scene({"backdrop": planet_bd("herc" if ad == "herc" else "cga")})
        db('sh_tbd%s' % ad, b[K["RRSC_BD"]:K["RRSC_BD"] + R.KEEP_REC])
        L.append('sh_tdx%s: dw %s' % (ad, ', '.join('%d' % v for v in PLATE[ad])))
    # RESULT's view (18.22.2): the scene by ending, its flags, its records
    db('sh_rsk', RESULT_SCENE)
    db('sh_rsf', SCENE_FLAGS)
    rbd = {RS_SHIP: ('sh_tbdlo', 'sh_tbdherc'), RS_DYSON: ('sh_rbddyson',) * 2,
           RS_GATE: ('sh_rbdgate',) * 2}
    L.append('sh_rbd: dw ' + ', '.join('%s, %s' % rbd.get(s, (0, 0)) for s in range(len(RS_NAMES))))
    for s, n in ((RS_DYSON, 'dyson'), (RS_GATE, 'gate')):
        b = R.pack_scene({"backdrop": tpl_bd(s)})
        db('sh_rbd%s' % n, b[K["RRSC_BD"]:K["RRSC_BD"] + R.KEEP_REC])
    for ad, tag in (("lo", "lo"), ("herc", "he")):
        fb = R.pack_scene({"fields": [[cx, cy, rx, ry, seed, n, 0, 3 * 8 + 0, 0 * 8 + 4, hot, 0]
                                      for cx, cy, rx, ry, seed, n, hot in FIELDS[ad]]})
        db('sh_rfd%s' % tag, fb[K["RRSC_FIELD"]:K["RRSC_FIELD"] + 2 * K["RRSFD_SIZE"]])
    # THE TILES (15.9.8): the crown's alone, by card, and the Hercules'
    # silhouette; every PORTRAIT tile is made at its draw out of the pilot
    # store's RFA (sh_tport), proved here byte for byte against the tile
    for ad, tag in (("cga", "c"), ("herc", "h"), ("vga", "p")):
        ts = tiles(ad)
        db('sh_t%s0' % tag, tile_bytes(ts[0], ad))
        port_tiles_check(ad, ts)
    L.append('%endmacro')
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "rrtitle.inc")
    data = "\n".join(L) + "\n"
    if not os.path.exists(path) or open(path).read() != data:
        open(path, "w").write(data)
    print("rrtitle: %s" % path)


# =====================================================================
# THE PAGE, as SHL draws it (the host's model: tests/regulustitle.py holds
# the guest's glass to it pixel for pixel round the view and in the plate)
# =====================================================================
LIC_W = 15             # the card's text cells (SH_BOXT)
CHOICE_W = 14          # a choice's value (SH_CHW)
OWN_PILOT_NAME = None


PILOT_NAMES = [p["name"] for p in SHIP.PILOTS]  # the pilot of each BACKGROUND
                         # (rrship.BACKGROUNDS, one a card: REGULUS-SPEC 25.2)
assert len(PILOT_NAMES) == SHIP.BG_N


def _pilot(meta=None):
    """THE LAST RUN'S PILOT (H5, the owner: "per run, not per save slot ...
    when you don't have an active run, its the last one's pick, or the
    default for a brand new slot"): META's last_bg - a live run's own, NEW
    RUN writes it - out of range the default"""
    bg = meta["last_bg"] if meta else 0
    return PILOT_NAMES[bg if bg < SHIP.BG_N else 0]


def _cname(c):
    return SHIP.CLASSES[c]["name"][:8]


def licence_lines(n, why, rec, fwhy=0):
    """The LICENCE CARD's four lines (15.9; SHL's sh_tbox): each a list of
    (character, colour slot | SHA flags) of at most LIC_W cells, and the
    card's facts: (lines, pilot, cls, live, node). `why` rrship's SW_*,
    `rec` load_slot's record, `fwhy` the folder's (unused since RR_ABI 197:
    SW_ERR a slot whose read failed, SAVE NOT READ); SW_FILE a slot whose
    file is not read yet (19.7.4): SAVED."""
    A = lambda t, a: [(ch, a) for ch in t]          # noqa: E731
    L = [A("SLOT ", SLOT["LAB"]) + [(str(n), SLOT["LAB"])], [], [], []]
    pilot, cls, live, node = False, 0, False, b""
    if why in (SHIP.SW_BAD, SHIP.SW_ERR):
        L[1] = A("SAVE NOT READ" if why == SHIP.SW_ERR else "SLOT DAMAGED", SLOT["VAL"])
    elif why == SHIP.SW_EMPTY:
        L[1] = A("EMPTY", SLOT["VAL"])
        L[2] = A("NO PILOT", SLOT["LAB"] | SHA_DIM)
    elif why == SHIP.SW_FILE:           # (19.7.4) a file, not read yet
        L[1] = A("SAVED", SLOT["VAL"])
    else:
        pilot = True
        m, st = rec["meta"], rec["state"]
        L[0] += [(" ", 0)] + A(_pilot(m), SLOT["NAME"])
        cls = m["last_class"]
        if st == SHIP.SS_LIVE:
            sh = SHIP.ship_unpack(rec["run"][SHIP.run3_at("run_ship"):SHIP.run3_at("run_ship") + SHIP.SHIP_SIZE])
            cls = sh["cls"]
        if cls >= SHIP.CLASS_N:
            cls = 0
        if st == SHIP.SS_FRESH:
            L[1] = A("NEW PILOT", SLOT["VAL"])
            nu = bin(m["unlocked"] & ((1 << SHIP.CLASS_N) - 1)).count("1")
            L[2] = A("SHIPS ", SLOT["LAB"]) + A("%d/%d" % (nu, SHIP.CLASS_N), SLOT["VAL"])
        else:
            L[1] = A(_cname(cls).rstrip(), SLOT["VAL"]) + [(" ", 0)] + \
                A(SHIP.CLASSES[cls]["role"][:8].rstrip(), SLOT["LAB"])
            if st == SHIP.SS_LIVE:
                live = True
                import struct as _st
                node = rec["name"].split(b"\0")[0][:8]
                jumps, = _st.unpack_from("<H", rec["run"], SHIP.run3_at("run_jumps"))
                l2 = A("AT ", SLOT["LAB"]) + A(node.decode("latin-1"), SLOT["NODE"]) + [(" ", 0)]
                if len(l2) <= 10:
                    l2 += [(" ", 0)]
                L[2] = l2 + [("J", SLOT["LAB"])] + A("%d" % min(jumps, 999), SLOT["VAL"])
            else:
                L[2] = A("RUN: ", SLOT["LAB"]) + A({SHIP.SS_KILLED: "KILLED", SHIP.SS_WON: "REGULUS",
                                                     SHIP.SS_ABANDONED: "ABANDONED",
                                                     SHIP.SS_STRANDED: "STRANDED", SHIP.SS_ADRIFT: "ADRIFT"}[st], SLOT["VAL"])
        L[3] = [(OWNI["COIN"], SLOT["COIN"] | SHA_OWN), (" ", 0)] + A("%d" % m["pts"], SLOT["VAL"])
    out = []
    for ln in L:
        ln = (ln + [(" ", 0)] * LIC_W)[:LIC_W]
        out.append(ln)
    return out, pilot, cls, live, node


SHA_DIM, SHA_RAMP, SHA_OWN = 0x10, 0x20, 0x40
HINT = "|1-9| SLOT  |D| DELETE  |O| OPTIONS  |ESC| QUIT"


def foot_line(ad, msg=None, gen=False):
    """The FOOT BAR's cells (sh_f_thint): the hint's keys TS_FKEY, or a
    message, centred in the layout's foot cells."""
    t = "GENERATING..." if gen else (msg if msg is not None else HINT)
    n = ad_lay(ad)["foot"]
    vis = len(t.replace("|", ""))
    lp = (n - vis) // 2
    out = [(" ", SLOT["FWORD"])] * lp
    a = SLOT["FWORD"]
    for ch in t:
        if ch == "|":
            a = SLOT["FKEY"] if a == SLOT["FWORD"] else SLOT["FWORD"]
            continue
        out.append((ch, a))
    return out + [(" ", SLOT["FWORD"])] * (n - vis - lp)


def page_rows(ad, n, why, rec, fwhy=0, tsel=0, tsub=0, msg=None, gen=False):
    """SHL's title page as rows: [(y, first cell, (across, down), cells,
    band)] - band the attribute whose paper fills the row's band (a bar)."""
    L = ad_lay(ad)
    lines, pilot, cls, live, _node = licence_lines(n, why, rec, fwhy)
    rows = []
    tsx, tsy = L["tsc"]
    title = [(TT_CROWN, SHA_OWN), (" ", 0)] + [(ch, SLOT["VAL"] | SHA_RAMP) for ch in "REGULUS RUN"] + \
        [(" ", 0), (TT_CROWN, SHA_OWN)]
    rows.append((L["ty"], (L["cells"] - len(title) * tsx) // 2, (tsx, tsy), title, 0))
    cw = 2 + L["pcells"] + LIC_W
    edge = SLOT["EDGE"] | SHA_OWN
    bord = [(OWNI["CL"], edge)] + [(OWNI["HL"], edge)] * (cw - 2) + [(OWNI["CR"], edge)]
    rows.append((L["cbt"], L["cx"], (1, 0x81), bord, 0))
    rows.append((L["cbb"], L["cx"], (1, 0x81), bord, 0))
    pc = L["pcells"]
    for r in range(4):
        c = [(OWNI["LE"], edge)]
        for k in range(pc):
            if pilot:
                c.append((TT_PORT + r * pc + k, SHA_OWN))
            else:
                col = 0 if k == 0 else (2 if k == pc - 1 else 1)
                row = 0 if r == 0 else (2 if r == 3 else 1)
                if col == 1 and row == 1:
                    c.append(("?", SLOT["LAB"]) if r == 1 and k == pc // 2 else (" ", 0))
                else:
                    g = [["PTL", "PT", "PTR"], ["PL", None, "PR"], ["PBL", "PB", "PBR"]][row][col]
                    c.append((OWNI[g], SLOT["LAB"] | SHA_OWN))
        c += lines[r] + [(OWNI["RE"], edge)]
        if r <= 1:
            if r == 0:
                v = ("CONTINUE" if tsub == 0 else "ABANDON RUN") if live else "NEW RUN"
            else:
                v = "QUICK SKIRMISH"
            sel = tsel == r
            at = SLOT["SEL"] if sel else SLOT["VAL"]
            arr = sel and r == 0 and live
            c += [(ch, at) for ch in ("< " if arr else "  ") + v.ljust(CHOICE_W) + (" >" if arr else "  ")]
        down = (0x80 | L["ch"]) if L["ch"] != 8 else 1
        rows.append((L["c0"] + r * L["cp"], L["cx"], (1, down), c, 0))
    rows.append((L["fy"], (L["cells"] - L["foot"]) // 2, (1, PAD9), foot_line(ad, msg, gen), SLOT["FWORD"]))
    # the plate (in the view)
    rows.append((L["ny"], L["px"], (1, 1), [(" ", SLOT["SEL"])] + [(ch, SLOT["SEL"]) for ch in
                                                                 SHIP.CLASSES[cls]["name"][:8].ljust(8)], 0))
    b = class_bars(cls)
    for i, (lab, _k) in enumerate(STAT_BARS):
        c = [(ch, SLOT["LAB"]) for ch in lab] + [(" ", 0)]
        for k in range(4):
            lit = b[i] - 2 * k
            if lit <= 0:
                c.append((OWNI["UU"], SLOT["BAROFF"] | SHA_OWN))
            else:
                c.append((OWNI["BB"] if lit >= 2 else OWNI["BU"], (SLOT["BAR0"] + k) | SHA_OWN))
        rows.append((L["by0"] + i * L["bp"], L["px"], (1, 1), c, 0))
    return rows, cls


# =====================================================================
# NEW RUN's PAGES (REGULUS-SPEC 15.10, Wave H5): SHL's sh_pg_nr, one page of
# five steps - the heading where the title is, four card rows (the portrait's
# column, a blank, the line) and the foot bar, the plate as the title's.
# tests/regulusnewrun.py holds the guest's glass to newrun_rows.
# =====================================================================
NR_HEADS = ["THE EXCHANGE", "YOUR SHIP", "YOUR PILOT", "PERKS", "THE GALAXY"]
# (centred: a shorter heading blacks the ends of the longer one before it)
NR_FOOTS = ["|ENTER| ON  |ESC| BACK", "|< >| SHIP  |ENTER| TAKE  |ESC| BACK",
            "|< >| PILOT  |ENTER| TAKE  |ESC| BACK", "|ENTER| ON  |ESC| BACK",
            "|ENTER| LAUNCH  |ESC| BACK"]
NR_FOOT_DEBUG = "|0-F| SEED  |ENTER| LAUNCH  |ESC| BACK"
NR_LOCKED = "THE EXCHANGE UNLOCKS IT"
NR_NOPILOT = "NO PILOT HERE YET"
NR_STORE, NR_SHIP, NR_PILOT, NR_PERKS, NR_SEED = range(5)


def plate_rows(L, cls):
    """the plate in the view (15.9): the class's name and its bars"""
    rows = [(L["ny"], L["px"], (1, 1), [(" ", SLOT["SEL"])] + [(ch, SLOT["SEL"]) for ch in
                                                               SHIP.CLASSES[cls]["name"][:8].ljust(8)], 0)]
    b = class_bars(cls)
    for i, (lab, _k) in enumerate(STAT_BARS):
        c = [(ch, SLOT["LAB"]) for ch in lab] + [(" ", 0)]
        for k in range(4):
            lit = b[i] - 2 * k
            if lit <= 0:
                c.append((OWNI["UU"], SLOT["BAROFF"] | SHA_OWN))
            else:
                c.append((OWNI["BB"] if lit >= 2 else OWNI["BU"], (SLOT["BAR0"] + k) | SHA_OWN))
        rows.append((L["by0"] + i * L["bp"], L["px"], (1, 1), c, 0))
    return rows


def newrun_entry(step, cls, pil, ad):
    """(title, sub, lines) of the step's SHIPS entry in the card's form"""
    import rrtext as X
    kind = X.TOPICS["SHIPS"][1][step]
    i = cls if step == NR_SHIP else pil if step == NR_PILOT else 0
    return X.topic_page("SHIPS", kind, i, 1 if ad == "herc" else 0)


def newrun_rows(ad, step, cls=0, pil=0, pts=0, unlocked=1, seed=0x2A17, debug=False,
                msg=None, gen=False):
    """SHL's NEW RUN page as rows (page_rows' form): the step (NR_*), the
    class and the pilot chosen, the slot's CROWNS and unlock mask, the seed"""
    import rrtext as X
    L = ad_lay(ad)
    tsx, tsy = L["tsc"]
    rows = []
    hd = [(TT_CROWN, SHA_OWN), (" ", 0)] + [(ch, SLOT["VAL"] | SHA_RAMP) for ch in NR_HEADS[step]] + \
        [(" ", 0), (TT_CROWN, SHA_OWN)]
    rows.append((L["ty"], (L["cells"] - len(hd) * tsx) // 2, (tsx, tsy), hd, 0))
    title, sub, lines = newrun_entry(step, cls, pil, ad)
    A = lambda t, a: [(ch, a) for ch in t]          # noqa: E731
    W = X.unpack_topic(X.topic_bytes("SHIPS"))["widths"][1 if ad == "herc" else 0]
    locked = not (unlocked >> cls & 1)
    if step == NR_STORE:
        head = [(OWNI["COIN"], SLOT["COIN"] | SHA_OWN), (" ", 0)] + A("%d" % pts, SLOT["VAL"])
    elif step == NR_SEED:
        head = A(title, SLOT["LAB"]) + [(" ", 0)] + A("%04X" % seed, SLOT["VAL"])
        sub = ""
    else:
        head = A(title, SLOT["NAME"])
        if step == NR_SHIP and locked:
            head += [(" ", 0), (" ", 0)] + A("LOCKED ", SLOT["VAL"]) + \
                A("%d" % SHIP.CLASSES[cls]["unlock"], SLOT["VAL"]) + A(" CROWNS", SLOT["LAB"])
            sub = ""
    if sub:
        head += [(" ", 0), (" ", 0)] + A(sub, SLOT["LAB"])
    body = [head] + [A(t, SLOT["VAL"]) for t in (lines + [""] * 3)[:3]]
    pc = L["pcells"]
    down = (0x80 | L["ch"]) if L["ch"] != 8 else 1
    for r in range(4):
        c = []
        for k in range(pc):
            if step != NR_PILOT:
                c.append((" ", 0))
            elif pil < SHIP.BG_N:
                c.append((TT_PORT + r * pc + k, SHA_OWN))
            else:
                col = 0 if k == 0 else (2 if k == pc - 1 else 1)
                row = 0 if r == 0 else (2 if r == 3 else 1)
                if col == 1 and row == 1:
                    c.append(("?", SLOT["LAB"]) if r == 1 and k == pc // 2 else (" ", 0))
                else:
                    g = [["PTL", "PT", "PTR"], ["PL", None, "PR"], ["PBL", "PB", "PBR"]][row][col]
                    c.append((OWNI[g], SLOT["LAB"] | SHA_OWN))
        c.append((" ", 0))
        t = body[r]
        c += t + [(" ", 0)] * max(0, W - len(t))
        rows.append((L["c0"] + r * L["cp"], L["cx"], (1, down), c, 0))
    foot = msg if msg is not None else (NR_FOOT_DEBUG if step == NR_SEED and debug else NR_FOOTS[step])
    rows.append((L["nfy"], (L["cells"] - L["foot"]) // 2, (1, L["nfd"]), foot_line(ad, foot, gen),
                 SLOT["FWORD"]))
    rows += plate_rows(L, cls)
    return rows


def _cmap(ad, ega=False):
    """A colour slot -> (ink, paper) as card colours (CGA 0..3, Hercules 0/1,
    mode 0Dh roles)."""
    out = []
    for _n, c, h, v, e in SLOTS:
        if ad == "cga":
            out.append(c)
        elif ad == "herc":
            out.append(h)
        else:
            out.append((ROLE[(e if ega else v)[0]], ROLE[(e if ega else v)[1]]))
    return out


def render_page(ad, rows, font, ega=False):
    """The title page's pixels where SHL draws them: a dict (x, y) -> colour,
    every pixel outside the view's interior (black, the frame, the rows) and
    the plate's cells inside it. `font`: 64 glyphs of 8 bytes, ' '..'_' (the
    guest's own, TABLES'). Colours: CGA 0..3, Hercules 0/1, mode 0Dh roles."""
    L = ad_lay(ad)
    vx, vy, vw, vh = L["view"]
    W, H = L["W"], (348 if ad == "herc" else 200)
    cm = _cmap(ad, ega)
    ramp = {"cga": RAMP_CGA, "herc": RAMP_HERC, "vga": [ROLE[r] for r in RAMP_P16]}[ad]
    pix = {}
    for y in range(H):
        for x in range(W):
            if not (vx <= x < vx + vw and vy <= y < vy + vh):
                pix[(x, y)] = 0
    fink = cm[8][0]
    for x in range(vx - 1, vx + vw + 1):
        pix[(x, vy - 1)] = fink
        pix[(x, vy + vh)] = fink
    for y in range(vy, vy + vh):
        pix[(vx - 1, y)] = fink
        pix[(vx + vw, y)] = fink
    tl = tiles(ad)
    lit = (lambda v: 1 if v else 0) if ad == "herc" else (lambda v: v)
    for (y0, cx, (sx, sd), cells, band) in rows:
        if band:                            # (15.9) a bar's band: the row's
            pap = lit(cm[band & 15][1])     # whole height, a padded row's
            bh = (sd & 0x3F) if sd & 0x80 else 8 * sd   # paper scanline too
            for y in range(y0, y0 + bh):    # (15.8.6: the bar the screen's
                for x in range(W):          # width)
                    pix[(x, y)] = pap
        if sd & SH_PAD:                     # (15.8.6) the paper's scanline,
            for i, (ch, at) in enumerate(cells):    # then the glyphs below
                pap = lit(cm[at & 15][1])
                for xx in range(8 * sx):
                    pix[(cx * 8 + i * 8 * sx + xx, y0)] = pap
            y0, sd = y0 + 1, 0x80 | ((sd & 0x3F) - 1)
        tall = sd & 0x80
        h = (sd & 0x3F) if tall else 8 * sd
        x0 = cx * 8
        for i, (ch, at) in enumerate(cells):
            gx = x0 + i * 8 * sx
            if isinstance(ch, int) and ch >= 0x80:
                tp = tl[ch - 0x80]
                for yy in range(h):
                    for xx in range(8 * sx):
                        pix[(gx + xx, y0 + yy)] = tp[yy][xx]
                continue
            if isinstance(ch, int):
                g = OWN[ch][1]
            else:
                o = ord(ch.upper()) - 32
                g = font[o if 0 <= o < 64 else ord("?") - 32]
            ink, pap = cm[at & 15]
            for yy in range(h):
                gr = min(yy, 7) if tall else yy // sd
                if tall and yy >= 7 and (sd & 0x3F) <= 7:
                    continue
                bits = g[gr]
                ik = ink
                grey = bool(at & SHA_DIM)
                if at & SHA_RAMP:
                    if ad == "herc":
                        grey = grey or bool(ramp[gr])
                    else:
                        ik = ramp[gr]
                # the row's bits at the run's scale, then the checkerboard
                row = []
                for b in range(8):
                    row += [(bits >> (7 - b)) & 1] * sx
                if grey:
                    pat = 0x55 if gr % 2 == 0 else 0xAA
                    if ad == "cga" and sx == 1:     # (a CGA byte: 4 pixels; the
                        pass                         # mask is the 1bpp row's)
                    row = [v & ((pat >> (7 - (k % 8))) & 1) for k, v in enumerate(row)]
                for xx, v in enumerate(row):
                    pix[(gx + xx, y0 + yy)] = lit(ik) if v else lit(pap)
    return pix


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit")
    ap.add_argument("--png")
    a = ap.parse_args()
    ok = True
    if a.check:
        ok = check()
    if a.emit:
        emit(a.emit)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
