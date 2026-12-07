#!/usr/bin/env python3
"""Generate SYSTEM/COFFEE.VGA raw 4bpp sprite sheet for Flying Coffee (SPEC.md 79.5.12).

Zero third-party imports for production builds (pure Python stdlib).
Outputs the uncompressed CF4 v1 binary; Makefile wraps it with tools/os88cz.py
into build/coffee.vga (transparent 'CZ' LZ4 container expanded by OSAPI_FILE_READ).

Usage:
    python3 drivers/saver/mkcoffeevga.py -o build/coffee.vga.raw
    python3 drivers/saver/mkcoffeevga.py --preview /tmp/preview.png
"""
import argparse
import struct
import sys

# Standard IBM EGA/VGA 16-colour indices (SPEC.md 5.4 / apps/os88api.inc)
PAL = {
    ".": 0,   # CBLACK    - sky / transparent background
    "B": 1,   # CBLUE     - deep cobalt mug shadow
    "G": 2,   # CGREEN
    "c": 3,   # CCYAN     - glass carafe edge / cool chrome tint
    "r": 4,   # CRED      - rich brewed coffee / red mug shadow
    "M": 5,   # CMAGENTA
    "b": 6,   # CBROWN    - coffee crema / warm roasted reflection
    "l": 7,   # CLGRAY    - brushed chrome midtone / wing feathers / steam
    "d": 8,   # CDGRAY    - chrome dark bevel / feather shadows / outlines
    "L": 9,   # CLBLUE    - bright cobalt diner mug body
    "g": 10,  # CLGREEN
    "C": 11,  # CLCYAN    - bright glass carafe specular highlight
    "R": 12,  # CLRED     - glowing red power LED / glossy red mug
    "m": 13,  # CLMAGENTA
    "Y": 14,  # CYELLOW   - warm gold rim / subtle LED highlight
    "W": 15,  # CWHITE    - chrome specular highlight / wing leading edge / steam
}

RGB = [
    (0x00, 0x00, 0x00), (0x00, 0x00, 0xAA), (0x00, 0xAA, 0x00), (0x00, 0xAA, 0xAA),
    (0xAA, 0x00, 0x00), (0xAA, 0x00, 0xAA), (0xAA, 0x55, 0x00), (0xAA, 0xAA, 0xAA),
    (0x55, 0x55, 0x55), (0x55, 0x55, 0xFF), (0x55, 0xFF, 0x55), (0x55, 0xFF, 0xFF),
    (0xFF, 0x55, 0x55), (0xFF, 0x55, 0xFF), (0xFF, 0xFF, 0x55), (0xFF, 0xFF, 0xFF),
]

MW, MH = 44, 32
GW, GH = 20, 20

# =============================================================================
# Winged Chrome Drip Coffee Maker (44 x 32, 3/4 view facing down-left)
# Gleaming stainless-steel/chrome housing + unobstructed glass carafe filled
# with steaming brewed coffee + glowing red power LED + sculpted feathered
# After Dark angel wings (UP, MID, DOWN).
# =============================================================================

BODY = [
    "............................................",  # 00
    "............................................",  # 01
    "............................................",  # 02
    "............................................",  # 03
    "............................................",  # 04
    "............................................",  # 05
    "..........ddddddddddddddddd.................",  # 06 top lid rim
    ".........dWWWWWWWWWWWWWWllld................",  # 07 chrome lid highlight
    "........dWWlllllllllllllllddd...............",  # 08 lid top
    "........dWllcccccccccccclldld...............",  # 09 metallic sheen strip
    "........dWddddddddddddddddlld...............",  # 10 lid hinge seam
    "........dWWllllllllllllllldld...............",  # 11 brew basket housing
    "........dWlldddddddddddddldld...............",  # 12 basket overhang + tower
    "........dWdd..dccccccd..dllld...............",  # 13 carafe collar + tower
    "........ddd..dCCWWWWcCd.dllld...............",  # 14 glass carafe lip
    "......dddd..dCWW..b.cCcdlllld...............",  # 15 handle top + coffee drip
    ".....dWllWddCWW......cCdlllld...............",  # 16 handle arch + glass
    "....dWldddWdCW..b..b..Cdlllld...............",  # 17 glass + coffee shimmer
    "....dWd...dCWbbbbbbbbbbdlllld...............",  # 18 coffee crema meniscus
    "....dWd...dCWbrrrrrrbbbdlllld...............",  # 19 rich brewed coffee
    "....dWd...dCWrrrrrrrrrbdlllld...............",  # 20 dark coffee body
    "....dWd...dCbrrrddddrrbdlllld...............",  # 21 deep roast shade
    ".....dWddd.dCbrrddrrrbd.lllld...............",  # 22 handle bottom + carafe
    "......dddd..dCCbrrrrbd..dllld...............",  # 23 carafe bottom curve
    "........dddddddddddddddddllld...............",  # 24 warming plate seam
    ".......dWWWWWWWWWWWWWWWWlllld...............",  # 25 chrome base bevel
    "......dWWlllllllllllllllllddd...............",  # 26 chrome base body
    "......dWlldddRYrldddllllldld................",  # 27 glowing red brew LED
    "......dWlllddRRdddllllllldld................",  # 28 red LED lower glow
    "......dWllllllllllllllllldd.................",  # 29 base lower lip
    ".......ddddddddddddddddddd..................",  # 30 base bottom edge
    "............................................",  # 31
]

# Sculpted feathered angel wings: rear wing behind body (cols 0..13),
# foreground wing cleanly rooted on the chrome side tower (cols 24..43) so the
# glass carafe stays 100% visible in every frame!

WING_UP = [
    ".......................................WW...",  # 00
    ".....................................dWWWW..",  # 01 primary feather tip 1
    "....................................dWWllWd.",  # 02
    "..WW...............................dWWlllW..",  # 03 rear wing + high arc
    ".dWWW.............................dWWllllWd.",  # 04 primary tip 2
    ".dWllWd..........................dWWlllllW..",  # 05
    "..dWllWdd.......................dWWlllllWWd.",  # 06 primary tip 3
    "...dWlllWd.....................dWWlllllllWd.",  # 07
    "....dWlllWd...................dWWllllldllWd.",  # 08 feather separation
    ".....ddWllWd.................dWWllllldllWd..",  # 09
    ".......dddd.................dWWllllldllWWd..",  # 10 primary tip 4
    "...........................dWWllllldlllWd...",  # 11
    "..........................dWWllllldlllWd....",  # 12
    ".........................dWWllllldlllWWd....",  # 13 primary tip 5
    "........................dWWllllldllllWd.....",  # 14
    ".......................dWWllllldlllWdd......",  # 15
    ".......................dWWllllldllWdd.......",  # 16
    ".......................dWllllldllWdd........",  # 17 wing shoulder root
    "........................dWllldllWdd.........",  # 18
    ".........................dWllWldd...........",  # 19
    "..........................dddddd............",  # 20
    "............................................",  # 21
    "............................................",  # 22
    "............................................",  # 23
    "............................................",  # 24
    "............................................",  # 25
    "............................................",  # 26
    "............................................",  # 27
    "............................................",  # 28
    "............................................",  # 29
    "............................................",  # 30
    "............................................",  # 31
]

WING_MID = [
    "............................................",  # 00
    "............................................",  # 01
    "............................................",  # 02
    "............................................",  # 03
    "............................................",  # 04
    "............................................",  # 05
    "............................................",  # 06
    "............................................",  # 07
    "..dWWWW.....................................",  # 08 rear wing gliding
    ".dWWlllWd.............................dWWWW.",  # 09 leading feather edge
    "dWWlllllWdd......................dddWWWWWllW",  # 10 outstretched span
    ".ddWlllWllWd..................ddWWWWllllllWW",  # 11
    "...dddWlllWd................dWWWWllllllllWld",  # 12
    "......ddddd................dWWllllllllllWWd.",  # 13
    "..........................dWWlllllldllllWd..",  # 14 feather notch 1
    ".........................dWWlllllldllllWWd..",  # 15
    "........................dWWlllllldllllWdd...",  # 16 feather notch 2
    ".......................dWWlllllldlllWWdd....",  # 17
    ".......................dWlllllldlllWWd......",  # 18 feather notch 3
    "........................dWlllldllWWdd.......",  # 19
    ".........................ddWWddlWddd........",  # 20
    "...........................ddddddd..........",  # 21
    "............................................",  # 22
    "............................................",  # 23
    "............................................",  # 24
    "............................................",  # 25
    "............................................",  # 26
    "............................................",  # 27
    "............................................",  # 28
    "............................................",  # 29
    "............................................",  # 30
    "............................................",  # 31
]

WING_DOWN = [
    "............................................",  # 00
    "............................................",  # 01
    "............................................",  # 02
    "............................................",  # 03
    "............................................",  # 04
    "............................................",  # 05
    "............................................",  # 06
    "............................................",  # 07
    "............................................",  # 08
    "............................................",  # 09
    "............................................",  # 10
    "....dWWWdd..................................",  # 11 rear wing dipped
    "..dWWlllWWd.................................",  # 12
    ".dWWllllWWd..............dddd...............",  # 13
    "dWWllddWllWd............dWWWWWddd...........",  # 14 front wing shoulder
    "dWld...ddddd...........dWWllllWWWWdd........",  # 15
    ".dd....................dWllllllllWWWWd......",  # 16
    ".......................dWllllllllllWWWd.....",  # 17
    ".......................dWWlllllldlllWWWd....",  # 18 power-stroke curve
    "........................dWWllllldllllWWd....",  # 19
    ".........................ddWWllldllllWWld...",  # 20
    "...........................ddWllldllllWWld..",  # 21
    ".............................ddWWdllllWWld..",  # 22 separated feather tips
    "...............................dd.dllllWWd..",  # 23
    "...................................dlllWWld.",  # 24
    "....................................dllWWld.",  # 25
    ".....................................dlWWld.",  # 26
    ".....................................dWWld..",  # 27
    "......................................dWWd..",  # 28
    "......................................dWld..",  # 29
    ".......................................dd...",  # 30
    "............................................",  # 31
]


def compose_machine(wing):
    out = []
    for y in range(MH):
        assert len(BODY[y]) == MW and len(wing[y]) == MW
        row = []
        for x in range(MW):
            b = BODY[y][x]
            w = wing[y][x]
            if x < 16:
                ch = b if b != "." else w
            else:
                ch = w if w != "." else b
            row.append(ch)
        out.append("".join(row))
    return out


# =============================================================================
# Steaming Coffee Mugs (20 x 20, two vintage diner colourways x 2 steam frames)
# =============================================================================

STEAM_A = [
    "......W...l.........",  # 00
    ".....Wl..lW.........",  # 01
    "....lW....Wl........",  # 02
    ".....Wl..lW.........",  # 03
    "......W..W..........",  # 04
    ".....l....l.........",  # 05
]

STEAM_B = [
    "...l....W...........",  # 00
    "....W....Wl.........",  # 01
    ".....Wl..lW.........",  # 02
    "....lW..Wl..........",  # 03
    "....W....W..........",  # 04
    ".....l..l...........",  # 05
]

# Style A: Glossy Red Diner Mug
MUG_RED = [
    "...dddddddddd.......",  # 06 rim top
    "..dWWWWWWWWWWd......",  # 07 white ceramic lip
    ".dWWbbbbbbbbWWd.....",  # 08 hot coffee crema
    ".dWbrrrrrrrrbWdddd..",  # 09 coffee + handle top
    ".dRRWWWWWWWWWRdRRWd.",  # 10 glossy red body + handle
    ".dRRWWWRRRRRRRd..Wd.",  # 11 bright specular bar
    ".dRRWWWRRRRRrrd..Rd.",  # 12 shaded curve
    ".dRRWWRRRRRrrrd..Rd.",  # 13
    ".dRRWWRRRRRrrrdRRrd.",  # 14 handle bottom join
    ".dRRRRRRRRrrrrdddd..",  # 15
    ".dRRRRRRRrrrrrd.....",  # 16
    "..dRRRRrrrrrrd......",  # 17 lower taper
    "...drrrrrrrrd.......",  # 18 base shadow
    "....dddddddd........",  # 19 bottom edge
]

# Style B: Classic Cobalt & Gold-Rim Diner Mug
MUG_BLUE = [
    "...dddddddddd.......",  # 06 rim top
    "..dYYYYYYYYYYd......",  # 07 golden rim
    ".dYYbbbbbbbbYYd.....",  # 08 hot coffee crema
    ".dYbrrrrrrrrbYdddd..",  # 09 coffee + handle top
    ".dLLWWWWWWWWLLdLLWd.",  # 10 glossy cobalt body + handle
    ".dLLWWWLLLLLLLd..Wd.",  # 11 bright specular bar
    ".dLLWWWLLLLBBBd..Ld.",  # 12 shaded curve
    ".dLLWWLLLLBBBBd..Ld.",  # 13
    ".dLLWWLLLLBBBBdLLBd.",  # 14 handle bottom join
    ".dLLLLLLLLBBBBdddd..",  # 15
    ".dLLLLLLLBBBBBd.....",  # 16
    "..dLLLLBBBBBBd......",  # 17 lower taper
    "...dBBBBBBBBd.......",  # 18 base shadow
    "....dddddddd........",  # 19 bottom edge
]


def pack_planar_cm(grid, w, h):
    """Pack 4bpp grid into 4 column-major bitplanes (plane 0..3, col 0..cols-1, h rows)."""
    assert len(grid) == h
    cols = (w + 7) // 8
    out = bytearray()
    for plane in range(4):
        bit = 1 << plane
        for c in range(cols):
            x0 = c * 8
            for y in range(h):
                row = grid[y]
                assert len(row) == w
                b = 0
                for k in range(8):
                    x = x0 + k
                    if x < w and (PAL[row[x]] & bit):
                        b |= 0x80 >> k
                out.append(b)
    return bytes(out)


def build_raw():
    mframes = [compose_machine(w) for w in (WING_UP, WING_MID, WING_DOWN)]
    gframes = [
        STEAM_A + MUG_RED,
        STEAM_B + MUG_RED,
        STEAM_A + MUG_BLUE,
        STEAM_B + MUG_BLUE,
    ]
    mbytes = [pack_planar_cm(g, MW, MH) for g in mframes]
    gbytes = [pack_planar_cm(g, GW, GH) for g in gframes]
    mcols = (MW + 7) // 8
    gcols = (GW + 7) // 8
    mfrsz = mcols * MH * 4
    gfrsz = gcols * GH * 4
    hdr_sz = 16
    goff = hdr_sz + len(mbytes) * mfrsz
    hdr = struct.pack(
        "<4sBBBBBBHHH",
        b"CFP\x01",
        MW, MH, GW, GH,
        mcols, gcols,
        mfrsz, gfrsz, goff,
    )
    assert len(hdr) == hdr_sz
    raw = hdr + b"".join(mbytes) + b"".join(gbytes)
    return raw, mframes, gframes


def save_preview(path, mframes, gframes):
    from PIL import Image
    z = 6
    pad = 8
    w = (MW * 3 + GW * 4 + pad * 8)
    h = MH + 2 * pad
    im = Image.new("RGB", (w, h), (0, 0, 0))
    px = im.load()
    x0 = pad
    for grid in mframes:
        for y, row in enumerate(grid):
            for x, ch in enumerate(row):
                px[x0 + x, pad + y] = RGB[PAL[ch]]
        x0 += MW + pad
    y_off = pad + (MH - GH) // 2
    for grid in gframes:
        for y, row in enumerate(grid):
            for x, ch in enumerate(row):
                px[x0 + x, y_off + y] = RGB[PAL[ch]]
        x0 += GW + pad
    im.resize((w * z, h * z), Image.NEAREST).save(path)


def main():
    ap = argparse.ArgumentParser(description="Build raw 4bpp COFFEE.VGA sprite sheet")
    ap.add_argument("-o", "--output", help="output raw binary path")
    ap.add_argument("--preview", help="optional 6x zoomed PNG preview path")
    args = ap.parse_args()
    raw, mframes, gframes = build_raw()
    if args.output:
        with open(args.output, "wb") as f:
            f.write(raw)
    if args.preview:
        save_preview(args.preview, mframes, gframes)
    if not args.output and not args.preview:
        sys.stderr.write(f"raw size: {len(raw)} bytes\n")


if __name__ == "__main__":
    main()
