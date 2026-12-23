#!/usr/bin/env python3
"""Floppy Flipper's SHELL art (docs/FLIPPER-SPEC.md 55): a table's picture for
the desktop window, and the window's dot font. Host only, deterministic: it
reads the table's own art in the repository and asks nothing of anybody.

    python3 tools/ffshart.py --inc build/ffshart.inc     # the shell's include
    python3 tools/ffshart.py --png DIR                   # previews, to LOOK at
    python3 tools/ffshart.py --selfcheck
    python3 tools/ffshart.py --fake IN.FFT OUT.FFT "NAME" N [--light]   # a PREVIEW table

THE PICTURE is one a desktop, because a pixel is a different shape on each
and a reduction made here beats anything the guest could do to one picture:

  vga   144 x 208, the desktop's sixteen colours, four planes (what
        OSAPI_GFX_BLITP takes): the upper display and the black hole, cut out
        of the table's own picture. Nearest colour, NO dither - the hole on
        black reads as a poster, and a dithered one packs half as well. An
        EGA shows the same picture with every fourth row left out.
  herc  160 x 152, one bit: the same cut, to the Hercules's pixel (1.55 tall),
        dithered (Atkinson) from a contrast-stretched grey.
  cga   192 x 96, one bit: the HOLE ALONE. At 2.4-tall pixels the display's
        lettering is six rows of mud, so the cut leaves it out and the window
        says the name itself.

tools/fftable.py calls shots() and files each as an FFC_SHOT chunk, last in
the table file. `--fake` rewrites those chunks and the name in a copy of a
table file: the two extra tables a PREVIEW of the list needs. Nothing ships
one.
"""
import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import os88lz                                    # noqa: E402

PLAN = ROOT / "docs/plans/floppy-flipper"
SRC = PLAN / "art/eh-vga.png"                    # 320 x 600, a pixel 1 : 1.2

# the desktop's sixteen colours (the EGA's, which mode 12h keeps)
EGA = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170),
       (170, 85, 0), (170, 170, 170), (85, 85, 85), (85, 85, 255), (85, 255, 85),
       (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)]

CUT_FULL = (58, 148, 242, 372)                   # the upper display and the hole
CUT_HOLE = (62, 212, 238, 388)                   # the hole alone
# card: (the cut, width, rows). The rows follow from the cut and the pixel:
# VGA's is square, the Hercules's 1.552 tall (720 x 348 on 4 : 3), the CGA's 2.4
PIC = {"vga": (CUT_FULL, 144, 208), "herc": (CUT_FULL, 160, 152), "cga": (CUT_HOLE, 192, 96)}
PIC_MAX = 160 * 192 // 2                         # FFSH_BUFSZ holds this and a read


def _source(variant):
    from PIL import Image, ImageOps
    im = Image.open(SRC).convert("RGB")
    assert im.size == (320, 600)
    if variant:                                  # a preview table: not this one
        r, g, b = im.split()
        if variant == 1:                         # greens, mirrored
            im = ImageOps.mirror(Image.merge("RGB", (b, r, g)))
        else:                                    # blues, turned over
            im = ImageOps.flip(Image.merge("RGB", (g, b, r)))
    return im


def _cut(im, card, variant):
    from PIL import Image
    box, w, h = PIC[card]
    if variant:
        box = CUT_HOLE if card == "cga" else (62, 190, 238, 404)
        if variant == 1:
            box = (320 - box[2], box[1], 320 - box[0], box[3])
        else:
            box = (box[0], 600 - box[3], box[2], 600 - box[1])
    return im.crop(box).resize((w, h), Image.LANCZOS)


def _nearest(c, cache={}):
    k = (c[0] >> 1, c[1] >> 1, c[2] >> 1)
    if k not in cache:
        cache[k] = min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(EGA[i], c)))
    return cache[k]


def vga_pixels(im):
    """-> rows of 0..15: nearest of the sixteen, a little brighter first."""
    from PIL import ImageEnhance
    im = ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(1.1)).enhance(1.2)
    px = im.load()
    return [[_nearest(px[x, y]) for x in range(im.width)] for y in range(im.height)]


def planar(rows):
    w = len(rows[0])
    assert w % 8 == 0
    out = bytearray()
    for p in range(4):
        for r in rows:
            for x in range(0, w, 8):
                b = 0
                for i in range(8):
                    b = (b << 1) | ((r[x + i] >> p) & 1)
                out.append(b)
    return bytes(out)


def mono_pixels(im):
    """-> rows of 0/1: a stretched grey, then Atkinson's dither (it leaves
    the blacks black, which a table lit from inside wants)."""
    from PIL import ImageEnhance, ImageOps
    g = ImageOps.autocontrast(im.convert("L"), cutoff=1)
    g = g.point(lambda v: int(255 * ((v / 255.0) ** 0.8)))
    g = ImageEnhance.Contrast(g).enhance(1.3)
    w, h = g.size
    p = [[g.getpixel((x, y)) for x in range(w)] for y in range(h)]
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            old = p[y][x]
            new = 255 if old >= 128 else 0
            out[y][x] = 1 if new else 0
            e = (old - new) // 8
            for dx, dy in ((1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)):
                if 0 <= x + dx < w and y + dy < h:
                    p[y + dy][x + dx] += e
    return out


def pack1(rows):
    w = len(rows[0])
    assert w % 8 == 0
    out = bytearray()
    for r in rows:
        for x in range(0, w, 8):
            b = 0
            for i in range(8):
                b = (b << 1) | r[x + i]
            out.append(b)
    return bytes(out)


def pixels(card, variant=0):
    im = _cut(_source(variant), card, variant)
    return vga_pixels(im) if card == "vga" else mono_pixels(im)


def shots(variant=0):
    """-> {card: (width, rows, the chunk's bytes)}."""
    out = {}
    for card in PIC:
        rows = pixels(card, variant)
        data = planar(rows) if card == "vga" else pack1(rows)
        assert len(data) <= PIC_MAX
        out[card] = (len(rows[0]), len(rows), data)
    return out


# --------------------------------------------------------------------------
# the shell's include: the display's own 5 x 7 font, and the sizes
# --------------------------------------------------------------------------
def font_rows():
    """The display's font (tools/ffdmd.py holds the drawing): 59 glyphs,
    ' ' to 'Z', seven bytes each, a row's five dots in bits 4..0."""
    import ffdmd
    return [list(ffdmd.glyph(chr(32 + i))) for i in range(ffdmd.FONT_N)]


def include():
    f = font_rows()
    lines = ["; GENERATED by tools/ffshart.py - the shell's art (FLIPPER-SPEC 57)",
             "FSA_NGLYPH  equ %d" % len(f),
             "; the display's 5 x 7 font, ' ' up: seven rows a character, bits 4..0",
             "fsa_font:"]
    for i, rows in enumerate(f):
        lines.append("    db " + ", ".join("%2d" % v for v in rows) + " ; " + chr(32 + i))
    for card, (_, w, h) in PIC.items():
        lines.append("FSA_%s_W equ %d" % (card.upper(), w))
        lines.append("FSA_%s_H equ %d" % (card.upper(), h))
    lines.append("FSA_PICMAX  equ %d" % PIC_MAX)
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# a preview table
# --------------------------------------------------------------------------
def _abi():
    import fftable
    return fftable.A


def fake(src, dst, name, variant, light=False):
    """`light`: the head and the pictures alone - a table that can be LISTED
    and shown and not played, so three of them fit a 360KB disk beside the
    package."""
    A = _abi()
    b = bytearray(Path(src).read_bytes())
    n = struct.unpack_from("<H", b, A["FFT_NCHUNK"])[0]
    ents = [A["FFT_DIR"] + i * A["FFD_SIZE"] for i in range(n)]
    mine = [e for e in ents if b[e] == A["FFC_SHOT"]]
    assert len(mine) == 3 and mine == ents[-3:], "the pictures are not the file's last chunks"
    cut = min(struct.unpack_from("<I", b, e + A["FFD_OFF"])[0] for e in mine)
    if light:
        cut = struct.unpack_from("<H", b, A["FFT_HEADLEN"])[0]
    del b[cut:]
    nm = name.encode()[:15]
    b[A["FFT_NAME"]:A["FFT_NAME"] + 16] = nm + bytes(16 - len(nm))
    pics = shots(variant)
    K = {A["FFK_VGA"]: "vga", A["FFK_CGA"]: "cga", A["FFK_HERC"]: "herc"}
    for e in mine:
        w, h, data = pics[K[b[e + A["FFD_CARD"]]]]
        b += bytes(-len(b) % 1024)
        z = os88lz.compress(data, os88lz.LZ4)
        flags = A["FFDF_LZ4"]
        if len(z) >= len(data):
            z, flags = data, 0
        struct.pack_into("<BIHHHH", b, e + A["FFD_FLAGS"], flags, 0, 0, 0, 0, 0)
        b[e + A["FFD_FLAGS"]] = flags
        struct.pack_into("<IHHHH", b, e + A["FFD_OFF"], len(b), len(z), len(data), w, h)
        b += z
    Path(dst).write_bytes(bytes(b))
    print("ffshart: %s: '%s', %d bytes" % (dst, name, len(b)))


def link(mapfile, tag="FFLK"):
    """The two words of the ENGINE the spine reads when a game is over - its
    score and the sitting's best - as offsets off the engine's own map.
    (Their place is the engine's header, FFE_*; until it names them there
    this is the build's way of not typing a number.)"""
    want = {"ffs_score": tag + "_SCORE", "ffe_hi": tag + "_HI"}
    got = {}
    for line in Path(mapfile).read_text().splitlines():
        t = line.split()
        if len(t) == 3 and t[2] in want:
            got[want[t[2]]] = int(t[0], 16)
    if len(got) != len(want):
        raise SystemExit("ffshart: %s does not name %s" % (mapfile, sorted(set(want.values()) - set(got))))
    return ("; GENERATED by tools/ffshart.py from the engine's map (FLIPPER-SPEC 57)\n"
            + "".join("%-11s equ 0x%04X\n" % kv for kv in sorted(got.items())))


def previews(outdir):
    from PIL import Image
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    zoom = {"vga": (3, 3), "herc": (3, 5), "cga": (3, 7)}     # near each pixel's shape
    for variant in (0, 1, 2):
        for card in PIC:
            rows = pixels(card, variant)
            w, h = len(rows[0]), len(rows)
            im = Image.new("RGB", (w, h))
            px = im.load()
            for y in range(h):
                for x in range(w):
                    px[x, y] = EGA[rows[y][x]] if card == "vga" else ((255,) * 3 if rows[y][x] else (0,) * 3)
            zx, zy = zoom[card]
            im.resize((w * zx, h * zy), Image.NEAREST).save(outdir / ("shot-%s-%d.png" % (card, variant)))
    print("ffshart: previews in %s" % outdir)


def selfcheck():
    bad = 0
    f = font_rows()
    if len(f) != 59 or any(len(r) != 7 or max(r) > 31 for r in f):
        print("ffshart: the font is not 59 glyphs of seven 5-bit rows")
        bad += 1
    if len({tuple(r) for r in f[1:]}) != 58:
        print("ffshart: two glyphs are the same drawing")
        bad += 1
    for card, (w, h, data) in shots().items():
        want = w * h // 2 if card == "vga" else w * h // 8
        z = len(os88lz.compress(data, os88lz.LZ4))
        print("ffshart: %-4s %3d x %3d  %5d bytes  %5d packed" % (card, w, h, len(data), z))
        if len(data) != want or w % 8:
            print("ffshart: %s: %d bytes, not %d" % (card, len(data), want))
            bad += 1
        lit = sum(bin(v).count("1") for v in data)
        if card != "vga" and not 0.10 < lit / (w * h) < 0.60:
            print("ffshart: %s is %d%% lit: mud or night" % (card, 100 * lit // (w * h)))
            bad += 1
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--inc", help="write the shell's include here")
    ap.add_argument("--png", help="write previews into this directory")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--link", nargs=3, metavar=("MAP", "MAP2", "OUT"),
                    help="the two engines' score words, off their maps, as an include")
    ap.add_argument("--fake", nargs=4, metavar=("IN", "OUT", "NAME", "N"),
                    help="a PREVIEW table: IN's copy under another name, picture N (1, 2)")
    ap.add_argument("--light", action="store_true", help="with --fake: no chunk a game reads")
    a = ap.parse_args()
    if a.selfcheck and selfcheck():
        sys.exit(1)
    if a.link:
        Path(a.link[2]).write_text(link(a.link[0]) + link(a.link[1], "FFLK2"))
    if a.inc:
        Path(a.inc).write_text(include())
    if a.png:
        previews(a.png)
    if a.fake:
        fake(a.fake[0], a.fake[1], a.fake[2], int(a.fake[3]), a.light)


if __name__ == "__main__":
    main()
