#!/usr/bin/env python3
"""rrprops.py - Regulus Run's PROP models: costs, contact sheets, turntables
(docs/plans/REGULUS-PROPS.md; NAV-PLAN 9.5).

    python3 tools/rrprops.py report [NAME ...]            the catalogue's numbers
    python3 tools/rrprops.py sheets --out DIR [NAME ...]  a contact sheet a model an adapter
    python3 tools/rrprops.py turn --out DIR [NAME ...]    a turntable strip + GIF a model an adapter
    python3 tools/rrprops.py overview --out DIR           every model at one scale, an adapter
    python3 tools/rrprops.py all --out DIR                the three above

A NAME is a prop under apps/regulus/models/props/ or a built-in model
(fighter, gunship, raider, station) for comparison; none = every prop.

Host side and stdlib only. It draws through tools/rrrender.py (normative)
and never changes it: the cost is COUNTED by wrapping rrrender.polygon - a
drawn face (one that passes the cull) is one polygon, a span one row - and
priced with the measured unit costs of REGULUS-SPEC 6.4:

    cycles = OBJ + faces x POLY + rows x ROW       (OBJ 19k, POLY 5k, ROW 430)

The prediction is the mesh's own R3D draw, not the present or the erase.
"""
import argparse
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as T    # noqa: E402
import rrmodel as RM    # noqa: E402
import rrrender as R    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PROP_DIR = os.path.join(HERE, "..", "apps", "regulus", "models", "props")
BUILTIN = ["fighter", "gunship", "raider", "station"]
OBJ, POLY, ROW = 19000, 5000, 430

# The catalogue: what a generator needs that the geometry cannot say.
# class: station (station-like: DOCK, BIG at the dock), ship, rock
# (planet-like up close), gate, small (a pod, a beacon: drawn at a ship's
# scale, small on the lattice). scale: where it is judged and costed.
CATALOGUE = {
    #  name        class      kind      faction style  role
    "station":   ("station", "STATION", "civil",      "the first station (built-in)"),
    "fighter":   ("ship",    "-",       "pirate",     "Dart (built-in)"),
    "gunship":   ("ship",    "-",       "guard",      "Brick (built-in)"),
    "raider":    ("ship",    "-",       "pirate",     "Pincer (built-in)"),
}


def _load_catalogue():
    """A prop's .rrm carries its catalogue line as a comment:
        # prop: CLASS KIND STYLE | role words"""
    if not os.path.isdir(PROP_DIR):
        return
    for fn in sorted(os.listdir(PROP_DIR)):
        if not fn.endswith(".rrm"):
            continue
        for line in open(os.path.join(PROP_DIR, fn)):
            if line.startswith("# prop:"):
                a, _, role = line[7:].partition("|")
                c, k, st = a.split()
                CATALOGUE[fn[:-4]] = (c, k, st, role.strip())
                break


_load_catalogue()


def props():
    return sorted(n for n in CATALOGUE if n not in BUILTIN)


_cache = {}


def model(name):
    if name not in _cache:
        d = R.MODEL_DIR if name in BUILTIN else PROP_DIR
        _cache[name] = RM.compile_file(os.path.join(d, name + ".rrm"))
    return _cache[name]


def klass(name):
    return CATALOGUE.get(name, ("ship",))[0]


# ---------------------------------------------------------------- counting

class Count:
    polys = 0
    rows = 0


_poly = R.polygon


def _counting_polygon(fr, pts, ink):
    Count.polys += 1
    n0 = len(fr.spans)
    _poly(fr, pts, ink)
    Count.rows += len(fr.spans) - n0


R.polygon = _counting_polygon


def big_g(adapter):
    """REGULUS-SPEC 17.9's dock growth: g 4 (x1.125) on CGA and Hercules, 8 on
    the planar card."""
    return 8 if adapter == "planar16" else 4


def scene(name, r, yaw, pitch, roll=0, level=0, big=None, light=None):
    o = {"model": model(name), "level": level, "centre": (0, 0, r),
         "basis": R.euler_basis(yaw, pitch, roll), "range": r}
    if big:
        o["big"] = True
        o["grow"] = big
    sc = {"objects": [o], "light": light or R.DEFAULT_LIGHT}
    if big:
        sc["navx"] = {}                     # RRSOL_BIG is read under RRSF_NAVX
    return sc


def draw(name, adapter, r, yaw, pitch, roll=0, level=0, big=None, sub=None):
    sc = scene(name, r, yaw, pitch, roll, level, big)
    if sub:
        sc["navx"] = dict(sc.get("navx") or {}, sub=sub)
    Count.polys = Count.rows = 0
    fr = R.render(sc, adapter)
    return fr, Count.polys, Count.rows


def cost(polys, rows):
    return OBJ + polys * POLY + rows * ROW


# the poses a cost is averaged over: 16 yaws x 3 pitches x a roll
POSES = [(y * 16, p, 0 if p != 24 else 20) for y in range(16) for p in (-24, 8, 40)]


def where(name):
    """(range, level, big) the model is JUDGED at: a station at the dock
    (150 m, grown), a ship at 1 km (where nearly every fight is), a rock, a
    gate or a small thing at 150 m (the nearest it is ever drawn)."""
    c = klass(name)
    if c == "ship":
        return 2000, 0
    return 300, 0


def stats(name, adapter, r=None, level=0, big=None):
    """-> (mean cycles, worst cycles, mean faces, mean rows, worst pose)"""
    if r is None:
        r, level = where(name)
    if big is None:
        big = big_g(adapter) if klass(name) == "station" else None
    tot = []
    for yaw, pitch, roll in POSES:
        _, p, w = draw(name, adapter, r, yaw, pitch, roll, level, big)
        tot.append((cost(p, w), p, w, (yaw, pitch, roll)))
    n = len(tot)
    worst = max(tot)
    return (sum(t[0] for t in tot) / n, worst[0], sum(t[1] for t in tot) / n,
            sum(t[2] for t in tot) / n, worst[3])


# ---------------------------------------------------------------- pictures

def write_png(path, w, h, rows):
    R.write_png(path, w, h, rows)


def blank(w, h, c=(48, 48, 56)):
    return [bytearray(bytes(c) * w) for _ in range(h)]


def paste(canvas, rows, x, y):
    for i, r in enumerate(rows):
        if 0 <= y + i < len(canvas):
            canvas[y + i][x * 3:x * 3 + len(r)] = r


# a 3x5 font for labels (digits, capitals, a few marks)
FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100",
    "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
    "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    " ": "000000000000000", ".": "000000000000010", "/": "001001010100100", "-": "000000111000000",
    ":": "000010000010000", "%": "101001010100101", "+": "000010111010000",
}


def text(canvas, x, y, s, scale=2, c=(220, 220, 220)):
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for i, bit in enumerate(g):
            if bit == "1":
                for dy in range(scale):
                    for dx in range(scale):
                        yy, xx = y + (i // 3) * scale + dy, x + (i % 3) * scale + dx
                        if 0 <= yy < len(canvas) and 0 <= xx * 3 < len(canvas[0]):
                            canvas[yy][xx * 3:xx * 3 + 3] = bytes(c)
        x += 4 * scale


def frame_cell(fr, cw, ch, zoom=1):
    """The centre cw x ch view pixels of a frame, at the adapter's aspect x zoom."""
    sx, sy = fr.g["png_scale"]
    x0, y0 = (fr.w - cw) // 2, (fr.h - ch) // 2
    return R.frame_rows(fr, (x0, y0, cw, ch), (sx * zoom, sy * zoom))


SHEET_POSES = [("3/4 front", 150, 14, 0), ("side", 64, 6, 0), ("3/4 rear", -36, 26, 20),
               ("top", 32, 60, 0), ("head-on", 128, 4, 0)]


_edge = {}


def edge_pose(name):
    if name not in _edge:
        _edge[name] = _edge_pose(name)
    return _edge[name]


def _edge_pose(name):
    """The worst pose: the least area of lit pixels at the judged range (CGA),
    over 32 yaws x 9 pitches."""
    r, lev = where(name)
    best = None
    for y in range(0, 256, 8):
        for p in range(-64, 65, 16):
            fr, _, _ = draw(name, "cga", r, y, p, 0, lev)
            a = sum(1 for i in range(len(fr.buf)) for k in range(4) if fr.buf[i] >> (2 * k) & 3)
            if best is None or a < best[0]:
                best = (a, y, p)
    return ("edge-on", best[1], best[2], 0)


def sheet(name, adapter, out):
    g = T.ADAPTERS[adapter]
    r0, _ = where(name)
    big = big_g(adapter) if klass(name) == "station" else None
    cols = [("near %s" % ("dock" if big else "150M" if r0 == 300 else "1KM"), r0, 0, big),
            ("near 1KM", 2000, 0, None), ("mid 2.5KM", 5000, 1, None), ("far 12KM", 24000, 2, None),
            ("far 12KM X3", 24000, 2, None)]
    if r0 == 2000:
        cols[1] = ("near 150M", 300, 0, None)
    poses = SHEET_POSES + [edge_pose(name)]
    sx, sy = g["png_scale"]
    cw, ch = g["w"] // 2, g["h"] * 5 // 8
    zc = (cw // 3, ch // 3)
    ts = 2 * sx
    gap, top, left = 6, 8 + 12 * ts, 34 * ts
    W = left + len(cols) * (cw * sx + gap) + gap
    H = top + len(poses) * (ch * sy + gap) + gap
    cv = blank(W, H)
    text(cv, 6, 4, "%s  %s" % (name, adapter), ts)
    for ci, (lab, r, lev, bg) in enumerate(cols):
        text(cv, left + gap + ci * (cw * sx + gap), 8 + 6 * ts, lab, ts)
    for ri, pose in enumerate(poses):
        text(cv, 4, top + gap + ri * (ch * sy + gap) + 8, pose[0], ts)
        for ci, (lab, r, lev, bg) in enumerate(cols):
            fr, _, _ = draw(name, adapter, r, pose[1], pose[2], pose[3], lev, bg)
            rows = frame_cell(fr, *(zc if "X3" in lab else (cw, ch)), zoom=3 if "X3" in lab else 1)
            paste(cv, rows, left + gap + ci * (cw * sx + gap), top + gap + ri * (ch * sy + gap))
    p = os.path.join(out, "sheet_%s_%s.png" % (name, adapter))
    write_png(p, W, H, [bytes(r) for r in cv])
    return p


# ---------------------------------------------------------------- the turntable

def vf_sub(g):
    """The viewfinder's sub-window (REGULUS-SPEC 17.12; rrexact's): 176 x 120
    on Hercules, 96 x 72 on the others, centred."""
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    sw, sh = (176, 120) if g["fmt"] == "1bpp" else (96, 72)
    return [((g["w"] - sw) // ppb // 2) & ~1, ((g["h"] - sh) // 2) & ~3, sw // ppb, sh]


TURN_N = 12
TURN_PITCH = 20


def turn_frames(name, adapter, n=TURN_N, pitch=TURN_PITCH):
    """The viewfinder's turning model: 150 m, near level, the window's size."""
    g = T.ADAPTERS[adapter]
    sub = vf_sub(g)
    ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]
    x0, y0, w, h = sub[0] * ppb, sub[1], sub[2] * ppb, sub[3]
    out = []
    for k in range(n):
        fr, _, _ = draw(name, adapter, 300, 256 * k // n, pitch, 0, 0, None, sub)
        out.append([[fr.rgb(x, y) for x in range(x0, x0 + w)] for y in range(y0, y0 + h)])
    return out, g["png_scale"]


def scale_img(img, sx, sy):
    rows = []
    for r in img:
        line = []
        for c in r:
            line.extend([tuple(c)] * sx)
        rows.extend([line] * sy)
    return rows


def gif(path, frames, delay=12):
    """Frames: lists of rows of (r, g, b). A GIF89a, looping, LZW by hand."""
    pal = []
    idx = {}
    for f in frames:
        for r in f:
            for c in r:
                if c not in idx:
                    idx[c] = len(pal)
                    pal.append(c)
    assert len(pal) <= 256, len(pal)
    bits = max(1, (len(pal) - 1).bit_length())
    size = 1 << bits
    H, W = len(frames[0]), len(frames[0][0])
    out = bytearray(b"GIF89a" + struct.pack("<HH", W, H) + bytes([0x80 | (bits - 1), 0, 0]))
    for c in pal + [(0, 0, 0)] * (size - len(pal)):
        out += bytes(c)
    out += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\x00\x00\x00"
    mcs = max(2, bits)
    for f in frames:
        out += b"\x21\xF9\x04\x04" + struct.pack("<H", delay) + b"\x00\x00"
        out += b"\x2C" + struct.pack("<HHHH", 0, 0, W, H) + b"\x00"
        data = _lzw([idx[c] for r in f for c in r], mcs)
        out += bytes([mcs])
        for i in range(0, len(data), 255):
            out += bytes([len(data[i:i + 255])]) + data[i:i + 255]
        out += b"\x00"
    out += b"\x3B"
    with open(path, "wb") as fh:
        fh.write(out)


def _lzw(px, mcs):
    clear, eoi = 1 << mcs, (1 << mcs) + 1
    out = bytearray()
    acc = nb = 0

    def put(code, width):
        nonlocal acc, nb
        acc |= code << nb
        nb += width
        while nb >= 8:
            out.append(acc & 255)
            acc >>= 8
            nb -= 8

    def reset():
        return {(i,): i for i in range(clear)}, eoi + 1, mcs + 1
    table, nxt, width = reset()
    put(clear, width)
    w = ()
    for p in px:
        wc = w + (p,)
        if wc in table:
            w = wc
            continue
        put(table[w], width)
        if nxt < 4096:
            table[wc] = nxt
            nxt += 1
            if nxt > (1 << width) and width < 12:
                width += 1
        else:
            put(clear, width)
            table, nxt, width = reset()
        w = (p,)
    if w:
        put(table[w], width)
    put(eoi, width)
    if nb:
        out.append(acc & 255)
    return bytes(out)


def turn(name, adapter, out):
    """The GIF: the viewfinder's pose (pitch +20, from below, as rrexact's
    NV sub rows). The strip: that row, and a second from above (pitch -24)."""
    frames, (sx, sy) = turn_frames(name, adapter)
    big = [scale_img(f, sx, sy) for f in frames]
    gif(os.path.join(out, "turn_%s_%s.gif" % (name, adapter)), big)
    above = [scale_img(f, sx, sy) for f in turn_frames(name, adapter, pitch=-24)[0]]
    h, w = len(big[0]), len(big[0][0])
    gap = 4
    cv = blank(TURN_N * (w + gap) + gap, 2 * h + 3 * gap)
    for row, fs in enumerate((big, above)):
        for k, f in enumerate(fs):
            paste(cv, [bytes(b for c in r for b in c) for r in f], gap + k * (w + gap),
                  gap + row * (h + gap))
    p = os.path.join(out, "turn_%s_%s.png" % (name, adapter))
    write_png(p, len(cv[0]) // 3, len(cv), [bytes(r) for r in cv])
    return p


def popping(name, adapter, n=96, pitch=TURN_PITCH):
    """Pixels that change between consecutive fine turntable steps, the worst
    step against the median: a face popping in draw order shows as one step
    far above its neighbours. -> (median, worst, worst step)."""
    g = T.ADAPTERS[adapter]
    prev = None
    ch = []
    for k in range(n + 1):
        fr, _, _ = draw(name, adapter, 300, 256 * k // n, pitch, 0, 0)
        b = bytes(fr.buf)
        if prev is not None:
            ch.append((sum(1 for a, c in zip(prev, b) if a != c), k))
        prev = b
    s = sorted(c for c, _ in ch)
    return s[len(s) // 2], max(ch)[0], max(ch)[1]


# ---------------------------------------------------------------- overview

def overview(names, adapter, out, r=2000):
    g = T.ADAPTERS[adapter]
    sx, sy = g["png_scale"]
    cw, ch = g["w"] // 3, g["h"] // 2
    poses = [SHEET_POSES[0], SHEET_POSES[1], SHEET_POSES[3]]
    gap, top, left = 6, 6, 6
    per = 4
    cols = per * len(poses)
    nrow = -(-len(names) // per)
    W = left + cols * (cw * sx + gap)
    H = top + nrow * (ch * sy + gap + 14)
    cv = blank(W, H)
    for i, n in enumerate(names):
        rr, cc = divmod(i, per)
        y = top + rr * (ch * sy + gap + 14)
        text(cv, left + cc * len(poses) * (cw * sx + gap), y, n, 2)
        for pi, pose in enumerate(poses):
            fr, _, _ = draw(n, adapter, r, pose[1], pose[2], pose[3], 0)
            paste(cv, frame_cell(fr, cw, ch), left + (cc * len(poses) + pi) * (cw * sx + gap), y + 14)
    p = os.path.join(out, "overview_%s.png" % adapter)
    write_png(p, W, H, [bytes(rw) for rw in cv])
    return p


# ---------------------------------------------------------------- report

def report(names):
    lines = []
    hdr = ("| model | class | near h/f/v | mid h/f/v | far h/f/v | radius | bytes | judged at "
           "| CGA mean/worst k | Herc mean/worst k | VGA mean/worst k | faces drawn | rows (CGA) |")
    lines.append(hdr)
    lines.append("|" + "---|" * (hdr.count("|") - 1))
    for n in names:
        m = model(n)
        lv = ["%d/%d/%d" % (len(L["hulls"]), len(L["faces"]), len(L["verts"])) for L in m["levels"]]
        r, _ = where(n)
        at = ("dock" if klass(n) == "station" else "1 km" if r == 2000 else "150 m")
        cs = []
        for ad in ("cga", "herc", "planar16"):
            st = stats(n, ad)
            cs.append(st)
        lines.append("| %s | %s | %s | %s | %s | %d | %d | %s | %d/%d | %d/%d | %d/%d | %.1f | %.0f |" % (
            n, klass(n), lv[0], lv[1], lv[2], m["radius"], len(RM.model_bytes(m)), at,
            cs[0][0] / 1000, cs[0][1] / 1000, cs[1][0] / 1000, cs[1][1] / 1000,
            cs[2][0] / 1000, cs[2][1] / 1000, cs[0][2], cs[0][3]))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("report", "sheets", "turn", "overview", "all", "pop"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=None)
    ap.add_argument("--adapter", action="append")
    a = ap.parse_args()
    names = a.names or props()
    ads = a.adapter or ["herc", "cga", "planar16"]
    if a.out:
        os.makedirs(a.out, exist_ok=True)
    if a.cmd == "report":
        print(report(names))
    if a.cmd == "pop":
        for n in names:
            for ad in ads:
                print("%-10s %-8s median %d worst %d (step %d)" % ((n, ad) + popping(n, ad)))
    if a.cmd in ("sheets", "all"):
        for n in names:
            for ad in ads:
                print("wrote", sheet(n, ad, a.out))
    if a.cmd in ("turn", "all"):
        for n in names:
            for ad in ads:
                print("wrote", turn(n, ad, a.out))
    if a.cmd in ("overview", "all"):
        allm = (a.names or (BUILTIN + props()))
        for ad in ads:
            print("wrote", overview(allm, ad, a.out))


if __name__ == "__main__":
    main()
