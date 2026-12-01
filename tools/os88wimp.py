#!/usr/bin/env python3
"""os88wimp: WALLIMP's host reference - a PNG or JPG made into a .WAL tile.

    python3 tools/os88wimp.py PICTURE -o X.WAL [--name NAME]
    python3 tools/os88wimp.py PICTURE --info

SPEC.md 136.12.7 is the rule and apps/wallimp/wallimp.asm the guest's
spelling of it; this is the same rule in Python, so the guest's DESKWALL.WAL
can be held to it byte for byte (136.12, testing). The picture is decoded by
tools/pixelsim.py - the decoders' own reference - with its transparent
ground at 170 (`-DPXP_BG=170`, the parts WALLIMP carries), at the scale the
guest picks; the tile is made by the additive box filter, PiXEL's 6 x 7 x 6
cube and its shipped plans (pixelsim.CUBE_PLANS, apps/pixel/pxplans.inc's
px_plcube), and the mono tile by tools/os88wall.py's mono_tile - the shipped
tiles' own rule.

What it refuses, it refuses with the guest's toast (136.12.9) and exit 1.
One difference is said rather than hidden: the guest's JPEG part declines a
scale whose MCU row does not fit its layout (pj_layout); this reference
offers every scale a progressive picture allows, so a picture wide enough to
meet that limit could pick a different scale here.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixelsim  # noqa: E402
import os88wall  # noqa: E402

FMAX_KB = 189               # three 64,512-byte claims (136.12.6 step 1)
FLAT_KB = 63                # a packed file is expanded into one claim
TILES = (8, 16, 32, 64)


class Refuse(Exception):
    pass


def kind_of(data):
    """The SIGNATURE, as wi_sniff: 0 a PNG, 1 a JPEG, None neither."""
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return 0
    if len(data) >= 8 and data[:3] == b"\xff\xd8\xff":
        return 1
    return None


def tile_width(sw):
    if sw >= 48:
        return 64
    if sw >= 24:
        return 32
    if sw >= 12:
        return 16
    return 8


def axis(L, n):
    """Each cell's sample positions (136.12.7)."""
    cells = []
    if L >= n:
        step = -(-L // (16 * n))
        for k in range(n):
            a, b = k * L // n, (k + 1) * L // n
            first = -(-a // step) * step
            cells.append(list(range(first, b, step)))
    else:
        for k in range(n):
            cells.append([(2 * k + 1) * L // (2 * n)])
    return cells


def q(v, k, d):
    t = v * k
    return t // 255 + (1 if (64 * (t % 255)) // 255 > d else 0)


def stem_name(path, name=None):
    s = name if name is not None else os.path.basename(path).split(".")[0]
    out = ""
    for ch in s.upper()[:8]:
        out += ch if 0x20 <= ord(ch) <= 0x7E else "_"
    return out.ljust(8)


def geometry(kind, data):
    """HEAD's size and the scale the guest picks: (sw, sh, s, cw)."""
    try:
        if kind:
            h = pixelsim.jpeg_header(data, len(data))
        else:
            h = pixelsim.png_header(data[:pixelsim.HEAD_MAX], len(data))
    except pixelsim.Refused as e:
        raise Refuse(refusal(e))
    sw, sh = h.w, h.h
    cw = tile_width(sw)
    s = 0
    if kind:
        smin = h.smin
        offered = [t for t in range(4)
                   if t >= smin and (sw >> t) and (sh >> t)]
        if not offered:
            raise Refuse("Picture not supported")
        fit = [t for t in offered if (sw >> t) >= cw]
        s = max(fit) if fit else min(offered)
    return sw, sh, s, cw


def refusal(e):
    code = e.args[0] if e.args else None
    if code == pixelsim.PXD_BIG:
        return "Picture too big"
    if code == getattr(pixelsim, "PXD_MEM", -1):
        return "Not enough memory"
    return "Picture not supported"


def convert(path, name=None, info=None):
    raw = open(path, "rb").read()
    data = raw
    if kind_of(raw) is None and raw[:2] == b"CZ" and len(raw) > 3 \
            and raw[3] == 0:
        data = os88wall.unwrap(raw)
        kb = -(-len(data) // 1024)  # the probe answers the EXPANDED size
        if kb > FLAT_KB:
            raise Refuse("Picture too big")
    elif -(-len(raw) // 1024) > FMAX_KB:
        raise Refuse("Picture too big")
    kind = kind_of(data)
    if kind is None:
        raise Refuse("Not a PNG or JPG")
    sw, sh, s, cw = geometry(kind, data)
    pixelsim.BG = 170
    try:
        p = pixelsim.decode(data, "JPG" if kind else "PNG", s if kind else None)
    except pixelsim.Refused as e:
        raise Refuse(refusal(e))
    Mw, Mh = sw >> s, sh >> s
    if Mh * cw >= 68 * Mw:
        ch, sr = 64, Mw * 64 // cw
        y0 = (Mh - sr) // 2
    else:
        ch = max(8, 8 * ((Mh * cw + 4 * Mw) // (8 * Mw)))
        sr, y0 = Mh, 0
    rows = {}
    for y, b in p.rows:
        rows[y] = b
    if p.rf == pixelsim.RF_RGB:
        def rgb(row, x):
            return row[3 * x], row[3 * x + 1], row[3 * x + 2]
    elif p.rf == pixelsim.RF_GREY:
        def rgb(row, x):
            return row[x], row[x], row[x]
    else:
        pal = p.pal

        def rgb(row, x):
            return pal[row[x]]
    xs, ys = axis(Mw, cw), axis(sr, ch)
    avg = []
    for cy in range(ch):
        line = []
        for cx in range(cw):
            n = len(xs[cx]) * len(ys[cy])
            sums = [0, 0, 0]
            for py in ys[cy]:
                row = rows[y0 + py]
                for x in xs[cx]:
                    c = rgb(row, x)
                    for i in range(3):
                        sums[i] += c[i]
            line.append(tuple((v + n // 2) // n for v in sums))
        avg.append(line)
    out = bytearray(b"WALP" + bytes([1, 0, cw, ch, cw, ch // 2]) +
                    stem_name(path, name).encode("ascii") + b"\0\0")
    lums = []
    for cy in range(ch):
        lrow = []
        for cx in range(0, cw):
            r, g, b = avg[cy][cx]
            d = pixelsim.BAYER8[cy & 7][cx & 7]
            c1, c2, t = pixelsim.CUBE_PLANS[(q(r, 5, d) * 7 + q(g, 6, d)) * 6
                                            + q(b, 5, d)]
            px = c2 if d < t else c1
            if cx & 1:
                out[-1] |= px
            else:
                out.append(px << 4)
            lrow.append((299 * r + 587 * g + 114 * b) // 1000)
        lums.append(lrow)
    for mrow in os88wall.mono_tile(lums):
        for i in range(0, cw, 8):
            v = 0
            for k in range(8):
                v = (v << 1) | mrow[i + k]
            out.append(v)
    if info is not None:
        info.update(kind="JPEG" if kind else "PNG", sw=sw, sh=sh, s=s,
                    Mw=Mw, Mh=Mh, cw=cw, ch=ch, y0=y0, sr=sr, rf=p.rf,
                    bytes=len(out))
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("picture")
    ap.add_argument("-o", "--output")
    ap.add_argument("--name", help="the tile's name (default: the stem)")
    ap.add_argument("--info", action="store_true",
                    help="print the geometry the guest would pick")
    a = ap.parse_args()
    info = {}
    try:
        wal = convert(a.picture, a.name, info)
    except Refuse as e:
        print(f"os88wimp: {a.picture}: {e}", file=sys.stderr)
        return 1
    if a.info:
        print(" ".join(f"{k}={v}" for k, v in info.items()))
    if a.output:
        with open(a.output, "wb") as f:
            f.write(wal)
    return 0


if __name__ == "__main__":
    sys.exit(main())
