#!/usr/bin/env python3
"""os88mwart: Music Wire's pictures, made on the host (SPEC.md 147.6).

    python3 tools/os88mwart.py --icon32 docs/muswire/design/muswire-icon-32.png \
        --out build/mwart.inc [--png DIR]
    python3 tools/os88mwart.py --selfcheck

The retro-face method (.claude/skills/retro-face, tools/os88cdart.py, whose
helpers this imports): every picture the window draws that is not a filled
rectangle or a glyph of the system font is DEFINED here - ASCII art or a
shape function - and emitted as an asm include, so the same run writes the
same bytes and `make` needs nothing but python3 (and Pillow for the one
picture that is the selected design's own PNG, as tools/os88mwicon.py does).
The design is docs/muswire/design/, the owner's mockups.

Three ROW SCALES, one per layout (muswire.asm's MWL_*):
  F  FULL    VGA/VESA   16-pixel rows: 9x9 stars, 12x12 source icons, 22x22
                        transport disks
  M  MID     EGA/Herc   12-pixel rows on taller pixels: the same widths,
                        rows merged (rows_every ORs the rows it merges, so a
                        1-pixel stroke never vanishes)
  C  COMPACT CGA        10-pixel rows on 2.4:1 pixels: 7x4 stars, 14x8 disks

What is emitted, and for which primitive:
  STARS, SOURCE ICONS  BYTE-GRID BAND RECORDS (`db rows, bytes`, then rows x
                       bytes, bit 7 leftmost, 1 = PAPER - pre-inverted, so
                       mwdraw.inc's mw_bblit ANDs each byte straight into a
                       row's band at a column on the byte grid: no shift, no
                       merge, ~40 cycles a byte on the 8088). The stars come
                       as six whole STRIPS a layout - 0..5 filled of five, at
                       the layout's pitch - so a row's rating is one record,
                       not five pictures; the icons sit at x 8 of a source row
  TRANSPORT DISKS      OSAPI_ICON_DRAW tiles (16 wide, <= 16 rows): per size
                       the disk's MASK and RING, per glyph its GLYPH rows on
                       the same tiling - mwdraw.inc composes ring|glyph (up),
                       glyph alone on a dark disk (pressed) or ring|dithered
                       glyph (greyed, 1bpp) into one record a tile
  MAGNIFIER, DROP      OSAPI_ICON_DRAW records whose mask is their own ink
  NOTE32               the detail strip's 32x32 picture, BLIT1 rows (stride
                       4, bit 7 leftmost, 1 = PAPER - os88gfx.inc's polarity,
                       so one pen paints it on any display)
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from os88cdart import blank, from_art, rows_every, outline, write_png  # noqa


# =============================================================================
# STARS (SPEC.md 147.3's rating, 0..10 -> 0..5 stars)
# =============================================================================
STAR_F = from_art([
    "....#....",
    "...###...",
    "...###...",
    "#########",
    ".#######.",
    "..#####..",
    "..#####..",
    ".###.###.",
    ".##...##.",
])
STAR_C = from_art([
    "...#...",
    "#######",
    ".#####.",
    ".##.##.",
])
STAR_C_O = from_art([
    "...#...",
    "###.###",
    ".#...#.",
    ".##.##.",
])


def stars():
    f = STAR_F
    o = outline(f)
    m = rows_every(f, 7)
    mo = outline(m)
    return {"F": (f, o), "M": (m, mo), "C": (STAR_C, STAR_C_O)}


# =============================================================================
# SOURCE ICONS (the mockup's left column), 12x12
# =============================================================================
SRC = {
    "search": [
        "..####......",
        ".#....#.....",
        "#......#....",
        "#......#....",
        "#......#....",
        "#......#....",
        ".#....#.....",
        "..####.#....",
        ".......##...",
        "........##..",
        ".........##.",
        "..........##",
    ],
    "down": [
        "....####....",
        "....#..#....",
        "....#..#....",
        "....#..#....",
        ".####..####.",
        "..#......#..",
        "...#....#...",
        "....#..#....",
        ".....##.....",
        "............",
        "############",
        "############",
    ],
    "star": None,                       # the outlined star, made below
    "sparkle": [
        ".....#......",
        ".....#......",
        "....#.#.....",
        "....#.#.....",
        "..##...##...",
        "##.......##.",
        "..##...##...",
        "....#.#.....",
        "....#.#..#..",
        ".....#..###.",
        ".....#...#..",
        "............",
    ],
    "plus": [
        "............",
        "....####....",
        "....#..#....",
        "....#..#....",
        ".####..####.",
        ".#........#.",
        ".#........#.",
        ".####..####.",
        "....#..#....",
        "....#..#....",
        "....####....",
        "............",
    ],
    "die": [
        "############",
        "#..........#",
        "#.##....##.#",
        "#.##....##.#",
        "#..........#",
        "#....##....#",
        "#....##....#",
        "#..........#",
        "#.##....##.#",
        "#.##....##.#",
        "#..........#",
        "############",
    ],
    "note": [
        "....#######.",
        "....#######.",
        "....#.....#.",
        "....#.....#.",
        "....#.....#.",
        "....#.....#.",
        "....#.....#.",
        "..###...###.",
        ".####..####.",
        ".####..####.",
        "..##....##..",
        "............",
    ],
    "folder": [
        "............",
        ".####.......",
        "#....#......",
        "#.....######",
        "#..........#",
        "#..........#",
        "#..........#",
        "#..........#",
        "#..........#",
        "############",
        "............",
        "............",
    ],
}
SRC_ORDER = ("search", "down", "star", "sparkle", "plus", "die", "note",
             "folder")


def big_star():
    """An 11x11 star, outlined, in a 12x12 cell."""
    b = blank(12, 12)
    cx, cy = 5.5, 6.2
    pts = []
    for i in range(10):
        r = 6.0 if i % 2 == 0 else 2.5
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    from os88cdart import fill_poly
    fill_poly(b, pts)
    return outline(b)


def src_icons():
    out = {}
    for k in SRC_ORDER:
        f = big_star() if k == "star" else from_art(SRC[k])
        out[k] = {"F": f, "M": rows_every(f, 9)}
    return out


# =============================================================================
# THE TRANSPORT - three raised disks, |<<  >  >>|
# =============================================================================
DISK = {"F": (22, 22), "M": (22, 18), "C": (16, 9)}
GLYPH_H = {"F": 9, "M": 7, "C": 5}


def disk(w, h):
    m = blank(w, h)
    for y in range(h):
        for x in range(w):
            dx = (x + 0.5 - w / 2.0) / (w / 2.0)
            dy = (y + 0.5 - h / 2.0) / (h / 2.0)
            if dx * dx + dy * dy <= 1.0:
                m[y][x] = 1
    return m, outline(m)


def tri(h, w, right=True):
    """A filled triangle h rows tall, w wide, pointing right (or left)."""
    b = blank(w, h)
    half = (h - 1) / 2.0
    for y in range(h):
        n = int(round(w * (1 - abs(y - half) / (half + 1.0))))
        n = max(1, n)
        for x in range(n):
            b[y][x if right else w - 1 - x] = 1
    return b


def hcat(*parts, gap=0):
    h = max(len(p) for p in parts)
    rows = [[] for _ in range(h)]
    for i, p in enumerate(parts):
        off = (h - len(p)) // 2
        pw = len(p[0])
        for y in range(h):
            src = p[y - off] if 0 <= y - off < len(p) else [0] * pw
            rows[y] += src + ([0] * gap if i < len(parts) - 1 else [])
    return rows


def glyph(kind, s):
    h = GLYPH_H[s]
    w = (h + 1) // 2 + (1 if s != "C" else 0)
    bar = [[1, 1] if s != "C" else [1] for _ in range(h)]
    if kind == "play":
        return tri(h, w + 2, True)
    if kind == "pause":                 # the player's || (SPEC.md 147.11)
        gap = [[0] * (2 if s != "C" else 1) for _ in range(h)]
        return hcat(bar, gap, bar)
    if kind == "prev":
        return hcat(bar, tri(h, w, False), tri(h, w, False))
    return hcat(tri(h, w, True), tri(h, w, True), bar)


def centre(dst_w, dst_h, src, nudge=0):
    b = blank(dst_w, dst_h)
    x0 = (dst_w - len(src[0])) // 2 + nudge
    y0 = (dst_h - len(src)) // 2
    for y, row in enumerate(src):
        for x, v in enumerate(row):
            if v:
                b[y0 + y][x0 + x] = 1
    return b


def tiles(b):
    """Cut a bitmap into OSAPI_ICON_DRAW tiles: 16 wide, <= 16 rows each.
    Answers [(dx, dy, rows-as-words)]."""
    h, w = len(b), len(b[0])
    out = []
    for ty in range(0, h, 16):
        for tx in range(0, w, 16):
            words = []
            for y in range(ty, min(h, ty + 16)):
                v = 0
                for x in range(tx, min(w, tx + 16)):
                    if b[y][x]:
                        v |= 0x8000 >> (x - tx)
                words.append(v)
            out.append((tx, ty, words))
    return out


def transport():
    out = {}
    for s, (w, h) in DISK.items():
        mask, ring = disk(w, h)
        g = {}
        for k in ("prev", "play", "next", "pause"):
            nudge = 1 if k == "play" else 0
            g[k] = centre(w, h, glyph(k, s), nudge)
            for y in range(h):          # the glyph inside the disk, always
                for x in range(w):
                    if g[k][y][x] and not mask[y][x]:
                        raise SystemExit("os88mwart: %s %s glyph leaves the "
                                         "disk" % (s, k))
        out[s] = (mask, ring, g)
    return out


# =============================================================================
# THE SEARCH FIELD'S MAGNIFIER, THE COMPACT CHOOSER'S DROP ARROW
# =============================================================================
MAG_C = from_art([
    ".###.....",
    "#...#....",
    "#...#....",
    ".###.##..",
    "......##.",
])
DROP = from_art([
    "#######",
    ".#####.",
    "..###..",
    "...#...",
])


def note32(path):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.size != (32, 32):
        sys.exit("os88mwart: %s is %dx%d, not 32x32" % ((path,) + im.size))
    b = blank(32, 32)
    for y in range(32):
        for x in range(32):
            px = im.getpixel((x, y))
            if px == (0, 0, 0):
                b[y][x] = 1
            elif px not in ((255, 255, 255), (255, 0, 255)):
                sys.exit("os88mwart: %s (%d,%d) is %r - only black, white and "
                         "the #FF00FF key" % (path, x, y, px))
    return b


# =============================================================================
# EMIT
# =============================================================================
def words(b):
    out = []
    for row in b:
        v = 0
        for x, px in enumerate(row[:16]):
            if px:
                v |= 0x8000 >> x
        out.append(v)
    return out


def dw(ws):
    return "    dw " + ", ".join("0x%04X" % w for w in ws)


def blit_rec(name, b):
    """A byte-grid band record, 1 = PAPER (the band's polarity)."""
    nb = (len(b[0]) + 7) // 8
    out = ["%s:" % name, "    db %d, %d" % (len(b), nb)]
    for row in b:
        bs = []
        for xb in range(nb):
            v = 0xFF
            for x in range(8):
                xx = xb * 8 + x
                if xx < len(row) and row[xx]:
                    v &= ~(0x80 >> x) & 0xFF
            bs.append(v)
        out.append("    db " + ", ".join("0x%02X" % v for v in bs))
    return out


def strip(f, o, n, pitch):
    """Five stars at `pitch`: the first n filled, the rest outlined."""
    h, w = len(f), len(f[0])
    b = blank(pitch * 4 + w, h)
    for k in range(5):
        src = f if k < n else o
        for y in range(h):
            for x in range(w):
                if src[y][x]:
                    b[y][k * pitch + x] = 1
    return b


PITCH = {"F": 10, "M": 10, "C": 8}


def icon_rec(name, b):
    ws = words(b)
    return ["%s:" % name, "    db 1, %d" % len(b), dw(ws), dw(ws)]


def emit(icon32):
    st = stars()
    si = src_icons()
    tp = transport()
    L = ["; GENERATED by tools/os88mwart.py - do not edit (SPEC.md 147.6)", ""]
    for s in "FMC":
        f, o = st[s]
        L.append("mwa_stars_%s:" % s)
        L.append("    dw " + ", ".join("mwa_st%d_%s" % (n, s)
                                       for n in range(6)))
        for n in range(6):
            L += blit_rec("mwa_st%d_%s" % (n, s), strip(f, o, n, PITCH[s]))
        L.append("MWA_STARH_%s equ %d" % (s, len(f)))
    for s in "FM":
        L.append("mwa_src_%s:" % s)
        L.append("    dw " + ", ".join("mwa_si_%s_%s" % (k, s)
                                       for k in SRC_ORDER))
        for k in SRC_ORDER:
            L += blit_rec("mwa_si_%s_%s" % (k, s), si[k][s])
        L.append("MWA_SIH_%s equ %d" % (s, len(si["note"][s])))
    for i, k in enumerate(SRC_ORDER):
        L.append("MWI_%s equ %d" % (k.upper(), i))
    for s in "FMC":
        mask, ring, g = tp[s]
        w, h = DISK[s]
        L.append("MWA_DW_%s equ %d" % (s, w))
        L.append("MWA_DH_%s equ %d" % (s, h))
        # per size: the tile count, then each tile's dx, dy, rows, mask, ring
        mt, rt = tiles(mask), tiles(ring)
        L.append("mwa_disk_%s:" % s)
        L.append("    db %d" % len(mt))
        for (tx, ty, mw_), (_, _, rw) in zip(mt, rt):
            L.append("    db %d, %d, %d" % (tx, ty, len(mw_)))
            L.append(dw(mw_))
            L.append(dw(rw))
        for k in ("prev", "play", "next", "pause"):
            L.append("mwa_g%s_%s:" % (k, s))
            for (_, _, gw) in tiles(g[k]):
                L.append(dw(gw))
    L += icon_rec("mwa_mag_F", si["search"]["F"])
    L += icon_rec("mwa_mag_M", si["search"]["M"])
    L += icon_rec("mwa_mag_C", MAG_C)
    L += icon_rec("mwa_drop_C", DROP)
    n = note32(icon32)
    L.append("mwa_note32:")
    for row in n:
        bs = []
        for xb in range(4):
            v = 0
            for x in range(8):
                if not row[xb * 8 + x]:         # 1 = PAPER
                    v |= 0x80 >> x
            bs.append(v)
        L.append("    db " + ", ".join("0x%02X" % v for v in bs))
    return "\n".join(L) + "\n", st, si, tp, n


def selfcheck(icon32):
    bad = 0
    st = stars()
    for s, (f, o) in st.items():
        for y in range(len(f)):
            for x in range(len(f[0])):
                if o[y][x] and not f[y][x]:
                    print("star %s: the outline leaves the star" % s)
                    bad = 1
        if sum(map(sum, o)) >= sum(map(sum, f)):
            print("star %s: the outline is not lighter than the fill" % s)
            bad = 1
        if len(f[0]) > 16:
            print("star %s wider than a bits record" % s)
            bad = 1
    for k, v in src_icons().items():
        for s, b in v.items():
            if len(b[0]) != 12 or sum(map(sum, b)) == 0:
                print("source icon %s %s is not 12 wide and inked" % (k, s))
                bad = 1
    for s, (mask, ring, g) in transport().items():
        for k, b in g.items():
            if sum(map(sum, b)) < 4:
                print("transport %s %s is nearly empty" % (s, k))
                bad = 1
    if icon32:
        n = note32(icon32)
        if not 100 < sum(map(sum, n)) < 900:
            print("note32 has %d ink pixels" % sum(map(sum, n)))
            bad = 1
    print("os88mwart: selfcheck %s" % ("FAILED" if bad else "ok"))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icon32")
    ap.add_argument("--out")
    ap.add_argument("--png", help="a directory: one preview PNG a picture")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        sys.exit(selfcheck(a.icon32))
    if not a.out or not a.icon32:
        ap.error("--out and --icon32 are wanted")
    text, st, si, tp, n = emit(a.icon32)
    with open(a.out, "w") as f:
        f.write(text)
    if a.png:
        os.makedirs(a.png, exist_ok=True)
        for s, (f, o) in st.items():
            write_png(os.path.join(a.png, "stars3-%s.png" % s),
                      strip(f, o, 3, PITCH[s]), 6)
        for k, v in si.items():
            for s, b in v.items():
                write_png(os.path.join(a.png, "src-%s-%s.png" % (k, s)), b, 6)
        for s, (mask, ring, g) in tp.items():
            for k, b in g.items():
                comp = [[1 if (ring[y][x] or b[y][x]) else 0
                         for x in range(len(b[0]))] for y in range(len(b))]
                write_png(os.path.join(a.png, "tp-%s-%s.png" % (k, s)), comp, 6)
        write_png(os.path.join(a.png, "note32.png"), n, 4)


if __name__ == "__main__":
    main()
