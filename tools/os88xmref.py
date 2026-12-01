#!/usr/bin/env python3
"""os88xmref.py - the host reference of XMASTREE's room compositor.

docs/XMASTREE-SPEC.md 3 (row map), 4.1 (sprite record), 4.2 (room base
buffer), 4.7 (pictures) and 7 (compose order), modelled PIXEL BY PIXEL and
independently of the assembly's structure (apps/xmastree/xt_draw.inc), so a
disagreement between the two is a finding about one of them. The contract
of each routine is ~/Repos/xmastree-logs/XR-API.md / xt.h.

It also owns the guest fixture's script: the synthetic data (a base with a
recognisable pattern, sprites including a 240x272 tree, pictures, a glass
mask) are FORMULAS that tests/xmdraw/xmdraw.c evaluates identically, and the
scene list is generated into tests/xmdraw/xmdscript.h from SCENES below.

    os88xmref.py selftest            row map properties (+ os88xmart.py if present)
    os88xmref.py header [-o FILE]    write the fixture's script header
    os88xmref.py check-header        the committed header is current
    os88xmref.py expect DIR          write XDnn.BIN expected bands into DIR
    os88xmref.py compare DIR         compare the guest's XDnn.BIN files in DIR

Standard library only.
"""
import os
import sys

ROOM_W, ROOM_H, STRIDE = 448, 336, 56
PLANE = STRIDE * ROOM_H                 # 18,816: the base's plane pitch
ROWS = (336, 245, 217, 140)             # VGA/VESA, EGA, Hercules, CGA
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HEADER = os.path.join(ROOT, "tests", "xmdraw", "xmdscript.h")

# the band core's 2x2 mono patterns (apps/breadxt/draw.inc _bx_mono):
# bit0 (even x, even y), bit1 (odd x, even y), bit2 (even x, odd y), bit3 (odd x, odd y)
BX_MONO = (0, 0, 0, 0, 0, 0, 9, 7, 6, 0, 15, 15, 15, 15, 15, 15)


# ---------------------------------------------------------------- row map
def rowmap(rows, src=ROOM_H):
    """XMASTREE-SPEC 3.3 as written: t = (d*2*src/2... ) round-half-down,
    s = t when t == d (mod 2), else t + 1 unless that passes the last row
    or fails to exceed s(d-1), then t - 1."""
    out = []
    for d in range(rows):
        t = (d * 2 * src + src) // (2 * rows)
        if (t ^ d) & 1:
            if t + 1 > src - 1 or (out and t + 1 <= out[-1]):
                s = t - 1
            else:
                s = t + 1
        else:
            s = t
        out.append(s)
    return out


def rowinv(rows, src=ROOM_H):
    m = rowmap(rows, src)
    inv = []
    d = 0
    for r in range(src):
        while d < rows and m[d] < r:
            d += 1
        inv.append(d)
    return inv


def rowmap_check(rows):
    m = rowmap(rows)
    assert len(m) == rows
    for d, s in enumerate(m):
        assert s % 2 == d % 2, (rows, d, s)
        assert 0 <= s < ROOM_H, (rows, d, s)
        if d:
            assert s > m[d - 1], (rows, d, s)
    inv = rowinv(rows)
    for r in range(ROOM_H):
        d = inv[r]
        assert d == rows or m[d] >= r
        assert d == 0 or m[d - 1] < r
    return m


# ---------------------------------------------------- synthetic data (== C)
def base_byte(k, r, c):
    return (r * 7 + c * 13 + k * 61 + (r >> 2) * (c >> 1)) & 255


SPRITES = (                             # name, wb, h, seed
    ("tree", 30, 272, 1),
    ("orn", 4, 32, 2),
    ("tiny", 1, 5, 3),
    ("wide", 56, 12, 4),
    ("odd", 3, 40, 5),
)
PICS = (("thumb", 16, 96, 7), ("small", 3, 10, 8))
GLASS = (64, 40, 8, 80)                 # x, y, wb, h (logical)


def spr_opaque(wb, h, seed, x, y):
    w = wb * 8
    half = (y * (w >> 1)) // h + 1
    cx = w >> 1
    if x < cx - half or x >= cx + half:
        return 0
    if (y & 7) == 3 and ((x ^ seed) & 15) == 5:
        return 0
    return 1


def spr_plane(k, seed, x, y):
    return ((x * 3 + y * 5 + k * 7 + seed) >> 2) & 1


def spr_ink(seed, x, y):
    return ((x + y * 3 + seed) >> 1) & 1


def spr_record(wb, h, seed, mono):
    """SPEC 4.1: db wb, db flags, dw h, rows of mask + planes (or ink)."""
    out = bytearray((wb, 1 if mono else 0, h & 255, h >> 8))
    for y in range(h):
        mask = bytearray(wb)
        planes = [bytearray(wb) for _ in range(1 if mono else 4)]
        for c in range(wb):
            for b in range(8):
                x = c * 8 + b
                if not spr_opaque(wb, h, seed, x, y):
                    continue
                bit = 0x80 >> b
                mask[c] |= bit
                if mono:
                    if spr_ink(seed, x, y):
                        planes[0][c] |= bit
                else:
                    for k in range(4):
                        if spr_plane(k, seed, x, y):
                            planes[k][c] |= bit
        out += mask
        for p in planes:
            out += p
    return bytes(out)


def pic_byte(k, seed, r, c):
    return ((r * 9 + c * 5 + k * 17 + seed) ^ (c << 2)) & 255


def pic_record(wb, h, seed, mono):
    out = bytearray((wb, 0, h & 255, h >> 8))
    for k in range(1 if mono else 4):
        for r in range(h):
            for c in range(wb):
                out.append(pic_byte(k, seed, r, c))
    return bytes(out)


def glass_bit(x, y):
    return 1 if ((x * 3 + y * 5) % 7) < 4 else 0


def glass_bytes():
    gx, gy, wb, h = GLASS
    out = bytearray()
    for y in range(h):
        for c in range(wb):
            v = 0
            for b in range(8):
                if glass_bit(c * 8 + b, y):
                    v |= 0x80 >> b
            out.append(v)
    return bytes(out)


DOTS = ((64, 40), (65, 41), (70, 50), (127, 119), (126, 118), (100, 80),
        (63, 60), (128, 60), (90, 39), (90, 120), (80, 100), (111, 77),
        (72, 44), (99, 101), (120, 64), (66, 115))

# ---------------------------------------------------------------- scenes
# (np, R, band x, y, w, h, fill, view x, y, [ops])
#   ("base",) ("spr", id, lx, ly) ("pic", id, dx, dy, mapped)
#   ("dots", first, n, size) ("out", x1, y1, x2, y2, colour, dashed)
SPR = {s[0]: i for i, s in enumerate(SPRITES)}
PIC = {p[0]: i for i, p in enumerate(PICS)}


def _sweep(sid, y0, step=9):
    """one sprite at every shift 0..7 along a row"""
    return [("spr", sid, 8 + i * step + i, y0 + (i & 1)) for i in range(8)]


def scenes():
    sc = []
    for np_ in (4, 1):
        for R in ROWS:
            if np_ == 1 and R == 245:
                continue                # EGA is colour
            bw = 448
            maxh = 16384 // ((bw // 8) * np_)
            h = min(64, maxh)
            # 1: top strip of a room at (16, 24): base, tree, ornaments, dots
            ops = [("base",), ("spr", SPR["tree"], 104, 8),
                   ("spr", SPR["orn"], 33, 20), ("spr", SPR["orn"], -5, 2),
                   ("spr", SPR["orn"], 430, -9), ("spr", SPR["wide"], 3, 30),
                   ("spr", SPR["odd"], 211, 33), ("dots", 0, len(DOTS), 2),
                   ("out", 30, 18, 70, 52, 15, 0), ("out", -4, 5, 500, 40, 10, 1)]
            sc.append((np_, R, 16, 24, bw, h, 1 if np_ == 4 else 0, 16, 24, ops))
            # 2: a strip from the middle: sprites crossing its top and bottom
            y = 24 + R // 3
            ops = [("base",), ("spr", SPR["tree"], 104, 8)] + _sweep(SPR["orn"], 100) + \
                  _sweep(SPR["odd"], 130, 11) + _sweep(SPR["tiny"], 115, 5) + \
                  [("spr", SPR["wide"], 7, 118), ("dots", 0, len(DOTS), 1),
                   ("out", 100, 90, 180, 200, 0, 1)]
            sc.append((np_, R, 16, y, bw, min(40, maxh), 2 if np_ == 4 else 15, 16, 24, ops))
            # 3: a band wider than the room (chrome beside it) at the right
            # edge: nothing may land outside the room rect
            bw3 = 576
            maxh3 = 16384 // ((bw3 // 8) * np_)
            ops = [("base",), ("spr", SPR["orn"], 440, 300), ("spr", SPR["orn"], 444, 310),
                   ("spr", SPR["wide"], 1, 305), ("spr", SPR["odd"], -20, 296),
                   ("spr", SPR["tiny"], 447, 320), ("spr", SPR["tree"], 400, 120),
                   ("out", 430, 290, 460, 340, 15, 0),
                   ("pic", PIC["small"], 96, 24 + R - 30, 0)]
            sc.append((np_, R, 16 - 64, 24 + R - 36, bw3, min(36, maxh3),
                       9 if np_ == 4 else 0, 16, 24, ops))
            # 4: pictures, unmapped and mapped, partly outside the strip
            ops = [("pic", PIC["thumb"], 40, 0, 1), ("pic", PIC["thumb"], 200, 30, 0),
                   ("pic", PIC["small"], 0, 56, 0), ("pic", PIC["small"], 440, 60, 1)]
            sc.append((np_, R, 0, 40, 448, min(48, maxh), 3 if np_ == 4 else 15, 16, 24, ops))
    return sc


def header_text():
    L = []
    L.append("/* xmdscript.h - GENERATED by tools/os88xmref.py header. Do not edit.")
    L.append(" * The guest fixture's synthetic data and scene list; the host model")
    L.append(" * (os88xmref.py) composes the same scenes and compares the bands. */")
    L.append("#define XD_NSPR %d" % len(SPRITES))
    L.append("static const int xd_spr[] = {%s};  /* wb, h, seed */" %
             ", ".join("%d, %d, %d" % s[1:] for s in SPRITES))
    L.append("#define XD_NPIC %d" % len(PICS))
    L.append("static const int xd_pic[] = {%s};" % ", ".join("%d, %d, %d" % p[1:] for p in PICS))
    L.append("static const int xd_glass[] = {%d, %d, %d, %d};" % GLASS)
    L.append("#define XD_NDOTS %d" % len(DOTS))
    L.append("static int xd_dots[] = {%s};" % ", ".join("%d, %d" % d for d in DOTS))
    for R in ROWS:
        L.append("static const int xd_map%d[] = {%s};" % (R, ", ".join(map(str, rowmap(R)))))
        L.append("static const int xd_inv%d[] = {%s};" % (R, ", ".join(map(str, rowinv(R)))))
    L.append("#define XD_OP_END 0")
    L.append("#define XD_OP_BASE 1")
    L.append("#define XD_OP_SPR 2")
    L.append("#define XD_OP_PIC 3")
    L.append("#define XD_OP_DOTS 4")
    L.append("#define XD_OP_OUT 5")
    L.append("#define XD_SCENE 99")
    codes = {"base": 1, "spr": 2, "pic": 3, "dots": 4, "out": 5}
    words = []
    S = scenes()
    for s in S:
        np_, R, bx, by, bw, bh, fill, vx, vy, ops = s
        words += [99, np_, R, bx, by, bw, bh, fill, vx, vy]
        for op in ops:
            words += [codes[op[0]]] + list(op[1:])
        words.append(0)
    words.append(0)
    L.append("#define XD_NSCENES %d" % len(S))
    L.append("static const int xd_script[] = {")
    for i in range(0, len(words), 16):
        L.append("    " + ", ".join(map(str, words[i:i + 16])) + ",")
    L.append("};")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- the model
class Band(object):
    def __init__(self, np_, x, y, w, h, fill):
        assert x % 8 == 0 and w % 8 == 0
        self.np, self.x, self.y, self.w, self.h = np_, x, y, w, h
        self.pw = w // 8
        self.psz = self.pw * h
        assert self.psz * np_ <= 16384
        self.b = bytearray(self.psz * np_)
        if fill >= 0:
            self.fill(x, y, x + w - 1, y + h - 1, fill)

    def setpx(self, x, y, k, v):
        lx, ly = x - self.x, y - self.y
        if not (0 <= lx < self.w and 0 <= ly < self.h):
            return
        i = k * self.psz + ly * self.pw + (lx >> 3)
        bit = 0x80 >> (lx & 7)
        if v:
            self.b[i] |= bit
        else:
            self.b[i] &= ~bit & 255

    def colour_px(self, x, y, c):
        """a pixel in colour c as the band core inks it (mono: 2x2 pattern)"""
        if self.np == 4:
            for k in range(4):
                self.setpx(x, y, k, (c >> k) & 1)
        else:
            pat = BX_MONO[c & 15]
            self.setpx(x, y, 0, (pat >> ((y & 1) * 2 + (x & 1))) & 1)

    def fill(self, x1, y1, x2, y2, c):
        for y in range(max(y1, self.y), min(y2, self.y + self.h - 1) + 1):
            for x in range(max(x1, self.x), min(x2, self.x + self.w - 1) + 1):
                self.colour_px(x, y, c)

    def dots(self, x1, y1, x2, y2, step, c):
        if y1 == y2:
            for x in range(x1, x2 + 1, step):
                self.colour_px(x, y1, c)
        else:
            for y in range(y1, y2 + 1, step):
                self.colour_px(x1, y, c)


class Room(object):
    """the compositor's state: layout (rows), view, base, glass"""

    def __init__(self, np_, R):
        self.np, self.R = np_, R
        self.map, self.inv = rowmap(R), rowinv(R)
        self.vx = self.vy = 0
        base = [[base_byte(k, r, c) for r in range(ROOM_H) for c in range(STRIDE)]
                for k in range(np_)]
        self.base = [[pl[self.map[d] * STRIDE:(self.map[d] + 1) * STRIDE]
                      for d in range(R)] for pl in base]
        self.glass = glass_bytes()
        self.spr = [spr_record(wb, h, s, np_ == 1) for (_, wb, h, s) in SPRITES]
        self.pic = [pic_record(wb, h, s, np_ == 1) for (_, wb, h, s) in PICS]

    def inroom(self, band, x, y):
        return self.vx <= x < self.vx + ROOM_W and self.vy <= y < self.vy + self.R

    def op_base(self, band):
        for d in range(self.R):
            for c in range(STRIDE):
                for b in range(8):
                    x = self.vx + c * 8 + b
                    for k in range(self.np):
                        band.setpx(x, self.vy + d, k, (self.base[k][d][c] >> (7 - b)) & 1)

    def op_spr(self, band, sid, lx, ly):
        rec = self.spr[sid]
        wb, h = rec[0], rec[2] | rec[3] << 8
        ns = self.np + 1
        for d in range(self.R):
            sy = self.map[d] - ly
            if not 0 <= sy < h:
                continue
            row = 4 + sy * wb * ns
            for sx in range(wb * 8):
                c, b = sx >> 3, 0x80 >> (sx & 7)
                if not rec[row + c] & b:
                    continue
                x, y = self.vx + lx + sx, self.vy + d
                if not self.inroom(band, x, y):
                    continue
                for k in range(self.np):
                    band.setpx(x, y, k, 1 if rec[row + (k + 1) * wb + c] & b else 0)

    def op_pic(self, band, pid, dx, dy, mapped):
        rec = self.pic[pid]
        wb, h = rec[0], rec[2] | rec[3] << 8
        shown = (self.inv[h] if h < ROOM_H else self.R) if mapped else h
        for d in range(shown):
            r = self.map[d] if mapped else d
            for c in range(wb):
                for k in range(self.np):
                    v = rec[4 + k * wb * h + r * wb + c]
                    for b in range(8):
                        band.setpx(dx + c * 8 + b, dy + d, k, (v >> (7 - b)) & 1)

    def glass_at(self, x, y):
        gx, gy, wb, h = GLASS
        x, y = x - gx, y - gy
        if not (0 <= x < wb * 8 and 0 <= y < h):
            return 0
        return (self.glass[y * wb + (x >> 3)] >> (7 - (x & 7))) & 1

    def op_dots(self, band, first, n, size):
        for (px, py) in DOTS[first:first + n]:
            if not 0 <= py < ROOM_H:
                continue
            d0 = self.inv[py]
            for dyi in range(size):
                d = d0 + dyi
                if d >= self.R:
                    break
                for dxi in range(size):
                    lx = px + dxi
                    if not 0 <= lx < ROOM_W:
                        continue
                    if self.glass_at(lx, self.map[d]):
                        x, y = self.vx + lx, self.vy + d
                        if self.inroom(band, x, y):
                            band.colour_px(x, y, 15)

    def op_out(self, band, x1, y1, x2, y2, col, dashed):
        if y1 > y2 or y2 < 0 or y1 >= ROOM_H:
            return
        d1 = self.inv[max(y1, 0)]
        if d1 >= self.R:
            return
        d2 = self.R - 1 if y2 >= ROOM_H - 1 else self.inv[y2 + 1] - 1
        d2 = max(d2, d1)
        X1 = x1 if x1 >= 0 else (x1 & 1)
        X2 = min(x2, ROOM_W - 1)
        if X1 > X2:
            return

        def line(ax, ay, cx_, cy_):
            ax += self.vx; cx_ += self.vx; ay += self.vy; cy_ += self.vy
            if dashed:
                band.dots(ax, ay, cx_, cy_, 2, col)
            else:
                band.fill(ax, ay, cx_, cy_, col)
        if y1 >= 0:
            line(X1, d1, X2, d1)
        if y2 <= ROOM_H - 1:
            line(X1, d2, X2, d2)
        if x1 >= 0:
            line(x1, d1, x1, d2)
        if x2 <= ROOM_W - 1:
            line(x2, d1, x2, d2)


def compose(scene, rooms):
    np_, R, bx, by, bw, bh, fill, vx, vy, ops = scene
    key = (np_, R)
    if key not in rooms:
        rooms[key] = Room(np_, R)
    room = rooms[key]
    room.vx, room.vy = vx, vy
    band = Band(np_, bx, by, bw, bh, fill)
    for op in ops:
        getattr(room, "op_" + op[0])(band, *op[1:])
    return bytes(band.b)


def expected():
    rooms = {}
    return [compose(s, rooms) for s in scenes()]


def compare(dirpath, verbose=True):
    bad = 0
    for i, (want, s) in enumerate(zip(expected(), scenes())):
        p = os.path.join(dirpath, "XD%02d.BIN" % i)
        if not os.path.exists(p):
            print("scene %2d: MISSING %s" % (i, p))
            bad += 1
            continue
        got = open(p, "rb").read()
        np_, R, bx, by, bw, bh = s[:6]
        if got == want:
            if verbose:
                print("scene %2d: ok   np=%d R=%3d band %4d,%3d %3dx%2d (%d bytes)"
                      % (i, np_, R, bx, by, bw, bh, len(got)))
            continue
        bad += 1
        pw = bw // 8
        psz = pw * bh
        diffs = [j for j in range(min(len(got), len(want))) if got[j] != want[j]]
        print("scene %2d: DIFF np=%d R=%d band %d,%d %dx%d: %d bytes differ (len %d/%d)"
              % (i, np_, R, bx, by, bw, bh, len(diffs), len(got), len(want)))
        for j in diffs[:12]:
            k, rem = divmod(j, psz)
            row, col = divmod(rem, pw)
            print("    plane %d row %3d (y %3d) col %2d (x %4d): got %02X want %02X"
                  % (k, row, by + row, col, bx + col * 8, got[j], want[j]))
    return bad


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "selftest":
        for R in ROWS:
            rowmap_check(R)
        assert rowmap(336) == list(range(336))
        for (_, wb, h, s) in SPRITES:
            assert (h - 1) * (wb * 4) < 65536 and wb <= 56
        sys.path.insert(0, HERE)
        try:
            import os88xmart
        except ImportError:
            print("selftest: row map ok for R = %s (os88xmart.py not here: not compared)"
                  % ", ".join(map(str, ROWS)))
            return 0
        for R in ROWS:
            assert os88xmart.rowmap(R) == rowmap(R), "os88xmart.rowmap(%d) differs" % R
        print("selftest: row map ok for R = %s, equal to os88xmart.rowmap"
              % ", ".join(map(str, ROWS)))
        return 0
    if cmd == "header":
        out = argv[argv.index("-o") + 1] if "-o" in argv else HEADER
        open(out, "w").write(header_text())
        print("wrote %s (%d scenes)" % (out, len(scenes())))
        return 0
    if cmd == "check-header":
        if open(HEADER).read() != header_text():
            print("%s is stale: run tools/os88xmref.py header" % HEADER)
            return 1
        return 0
    if cmd == "expect":
        d = argv[2]
        os.makedirs(d, exist_ok=True)
        for i, b in enumerate(expected()):
            open(os.path.join(d, "XD%02d.BIN" % i), "wb").write(b)
        return 0
    if cmd == "compare":
        bad = compare(argv[2])
        print("%d scene(s) differ" % bad if bad else "all %d scenes byte-identical"
              % len(scenes()))
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
