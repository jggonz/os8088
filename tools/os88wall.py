#!/usr/bin/env python3
"""os88wall.py - build the .WAL desktop wallpaper files (SPEC.md 136.2, 136.3).

    python3 tools/os88wall.py [-o build/wall] [--fmt lz4|lzb] [STEM ...]
    python3 tools/os88wall.py --check FILE...

Reads kernel/wallart/<stem>-c.png (512x512 = a 64x64 colour tile drawn 8x
enlarged, the 16 EGA/VGA palette colours) and <stem>-m.png (512x256 = a 64x32
black/white tile) and writes <NAME>.WAL, the file SPEC.md 136.2 pins. A block
that is not one flat colour, or a colour that is not exactly a palette entry,
is REFUSED (never quantised). A missing mono source is derived from the colour
tile by luminance and an ordered dither, and the tool says so.

--fmt wraps the result as a 'CZ' file (SPEC.md 20.13.5) when that is smaller,
as tools/cpwdat.py does CPWIDE.DAT. --check accepts packed or plain files.
Deterministic: same inputs, same bytes. Stdlib + PIL.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
ART = os.path.join(ROOT, "kernel", "wallart")

PALETTE = [0x000000, 0x0000AA, 0x00AA00, 0x00AAAA, 0xAA0000, 0xAA00AA,
           0xAA5500, 0xAAAAAA, 0x555555, 0x5555FF, 0x55FF55, 0x55FFFF,
           0xFF5555, 0xFF55FF, 0xFFFF55, 0xFFFFFF]
# stem, display name, file name
DESIGNS = [("bricks", "Bricks", "BRICKS.WAL"),
           ("weave", "Weave", "WEAVE.WAL"),
           ("circuit", "Circuit", "CIRCUIT.WAL"),
           ("floppy", "Floppies", "FLOPPIES.WAL"),
           ("waves", "Waves", "WAVES.WAL"),
           ("stone", "Stone", "STONE.WAL")]
SCALE = 8
CW, CH, MW, MH = 64, 64, 64, 32
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
HDR = 20


class WallError(Exception):
    pass


def sample(path, w, h, allowed):
    """The logical grid of a PNG: rows of colour values, one per 8x8 block."""
    from PIL import Image
    try:
        im = Image.open(path).convert("RGB")
    except OSError as e:
        raise WallError(f"{path}: {e}")
    if im.size != (w * SCALE, h * SCALE):
        raise WallError(f"{path}: {im.size[0]}x{im.size[1]}, expected "
                        f"{w * SCALE}x{h * SCALE}")
    px = im.load()
    rows = []
    for by in range(h):
        row = []
        for bx in range(w):
            c = px[bx * SCALE + 4, by * SCALE + 4]
            v = (c[0] << 16) | (c[1] << 8) | c[2]
            for j in range(SCALE):
                for i in range(SCALE):
                    d = px[bx * SCALE + i, by * SCALE + j]
                    if d != c:
                        raise WallError(
                            f"{path}: block ({bx},{by}) is not flat: "
                            f"#{v:06X} at its centre, "
                            f"#{(d[0] << 16) | (d[1] << 8) | d[2]:06X} at "
                            f"pixel ({i},{j})")
            if v not in allowed:
                raise WallError(f"{path}: block ({bx},{by}) is #{v:06X}, "
                                f"not a palette colour")
            row.append(v)
        rows.append(row)
    return rows


def lum(v):
    return (299 * (v >> 16) + 587 * ((v >> 8) & 255) + 114 * (v & 255)) // 1000


def mono_tile(lums):
    """SPEC.md 136.3.1's mono rule over a grid of luminances, one per colour
    pixel (lums[y][x], an even number of rows): two rows averaged to one and
    thresholded against the 4x4 Bayer matrix at the logical position. The
    one definition: derive_mono's, and tools/os88wimp.py's (136.12.7)."""
    out = []
    for y in range(len(lums) // 2):
        row = []
        for x in range(len(lums[0])):
            l = (lums[2 * y][x] + lums[2 * y + 1][x]) // 2
            row.append(1 if l > BAYER[y & 3][x & 3] * 16 + 8 else 0)
        out.append(row)
    return out


def derive_mono(crows):
    return mono_tile([[lum(v) for v in r[:MW]] for r in crows[:2 * MH]])


def rgb565(v):
    r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def build_wal(name, crows, mrows, palette=None):
    """palette: sixteen 24-bit RGB values -> flags bit 0 and 16 RGB565 words
    after the mono tile (SPEC.md 120.25); None is the EGA sixteen, flags 0."""
    nm = name.ljust(8)
    assert len(nm) == 8
    out = bytearray(b"WALP" + bytes([1, 1 if palette else 0, CW, CH, MW, MH]) + nm.encode("ascii")
                    + b"\0\0")
    for row in crows:
        idx = [PALETTE.index(v) for v in row]
        for i in range(0, CW, 2):
            out.append((idx[i] << 4) | idx[i + 1])
    for row in mrows:
        for i in range(0, MW, 8):
            b = 0
            for k in range(8):
                b = (b << 1) | row[i + k]
            out.append(b)
    if palette:
        if len(palette) != 16:
            raise WallError("a palette is sixteen colours")
        for v in palette:
            out += rgb565(v).to_bytes(2, "little")
    return bytes(out)


def build(stem, name, log=sys.stderr, palette=None):
    crows = sample(os.path.join(ART, f"{stem}-c.png"), CW, CH, set(PALETTE))
    mpath = os.path.join(ART, f"{stem}-m.png")
    if os.path.exists(mpath):
        m = sample(mpath, MW, MH, {0x000000, 0xFFFFFF})
        mrows = [[1 if v else 0 for v in r] for r in m]
    else:
        print(f"os88wall: {stem}: no mono source, mono tile derived from the "
              f"colour tile (luminance + Bayer dither)", file=log)
        mrows = derive_mono(crows)
    return build_wal(name, crows, mrows, palette)


def wrap(data, fmt):
    import os88lz
    z, _ = os88lz.cz_wrap(data, {"lz4": os88lz.LZ4, "lzb": os88lz.LZB}[fmt])
    return z


def unwrap(blob):
    if blob[:2] == b"CZ":
        import os88lz
        return os88lz.cz_unwrap(blob)
    return blob


def parse(blob):
    """Check every field of 136.2 on an unpacked file; return its parts."""
    if len(blob) < HDR:
        raise WallError(f"{len(blob)} bytes, shorter than the 20-byte header")
    if blob[:4] != b"WALP":
        raise WallError("magic is not 'WALP'")
    if blob[4] != 1:
        raise WallError(f"version {blob[4]}, expected 1")
    if blob[5] not in (0, 1):
        raise WallError(f"flags {blob[5]:#x}, expected 0 or 1 (a palette)")
    cw, ch, mw, mh = blob[6:10]
    if cw not in (8, 16, 32, 64) or mw not in (8, 16, 32, 64):
        raise WallError(f"width cw={cw} mw={mw} is not 8, 16, 32 or 64")
    if not 1 <= ch <= 64 or not 1 <= mh <= 64:
        raise WallError(f"height ch={ch} mh={mh} outside 1..64")
    name = blob[10:18]
    if any(not 0x20 <= b <= 0x7E for b in name):
        raise WallError("display name has a byte outside 20h..7Eh")
    if blob[18:20] != b"\0\0":
        raise WallError("reserved word is not 0")
    csz, msz = ch * cw // 2, mh * mw // 8
    psz = 32 if blob[5] else 0
    if HDR + csz + msz + psz > 2580:
        raise WallError(f"{HDR + csz + msz + psz} bytes: past WL_FMAX (2580), "
                        f"the largest file the reader takes (SPEC.md 136.2)")
    if len(blob) != HDR + csz + msz + psz:
        raise WallError(f"length {len(blob)}, the header's sum is "
                        f"{HDR + csz + msz + psz}")
    return dict(cw=cw, ch=ch, mw=mw, mh=mh, name=name.decode("ascii"),
                color=blob[HDR:HDR + csz],
                mono=blob[HDR + csz:HDR + csz + msz],
                palette=blob[HDR + csz + msz:] if psz else None)


def check(path):
    with open(path, "rb") as f:
        raw = f.read()
    return parse(unwrap(raw))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stems", nargs="*", help="designs to build (default all)")
    ap.add_argument("-o", "--outdir", default=os.path.join(ROOT, "build", "wall"))
    ap.add_argument("--fmt", choices=("lz4", "lzb"), default="",
                    help="wrap each file as 'CZ' (empty: plain)")
    ap.add_argument("--palette", metavar="RRGGBB,...",
                    help="sixteen colours: the file carries them as RGB565 "
                    "(flags bit 0, SPEC.md 120.25); the art is still read "
                    "as the EGA sixteen")
    ap.add_argument("--check", nargs="+", metavar="FILE",
                    help="validate .WAL files and exit")
    a = ap.parse_args()
    if a.check:
        bad = 0
        for p in a.check:
            try:
                w = check(p)
                print(f"os88wall: {p}: ok, {w['name'].strip()!r} "
                      f"{w['cw']}x{w['ch']} + {w['mw']}x{w['mh']}")
            except (WallError, OSError) as e:
                print(f"os88wall: {p}: {e}", file=sys.stderr)
                bad = 1
        return bad
    pal = None
    if a.palette:
        try:
            pal = [int(x, 16) for x in a.palette.split(",")]
        except ValueError:
            pal = []
        if len(pal) != 16:
            print("os88wall: --palette wants sixteen RRGGBB values",
                  file=sys.stderr)
            return 1
    want = a.stems or [d[0] for d in DESIGNS]
    unknown = [s for s in want if s not in [d[0] for d in DESIGNS]]
    if unknown:
        print(f"os88wall: unknown design {unknown}", file=sys.stderr)
        return 1
    os.makedirs(a.outdir, exist_ok=True)
    try:
        for stem, name, fn in DESIGNS:
            if stem not in want:
                continue
            data = build(stem, name, palette=pal)
            parse(data)
            out = wrap(data, a.fmt) if a.fmt else data
            tmp = os.path.join(a.outdir, fn + ".tmp")
            with open(tmp, "wb") as fh:
                fh.write(out)
            os.replace(tmp, os.path.join(a.outdir, fn))
            print(f"os88wall: {fn}: {len(data)} bytes"
                  + (f", {len(out)} packed" if a.fmt else ""))
    except (WallError, OSError) as e:
        print(f"os88wall: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
