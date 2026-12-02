#!/usr/bin/env python3
"""xmsynth.py - SYNTHETIC packs and decoration banks for the runtime lane.

    python3 tests/xmrt/xmsynth.py OUTDIR [REALPACKS]

A throwaway stand-in for the art lane's tools/os88xmpack.py, written only so
the pack reader (apps/xmastree/xt_pack.c) and the compose loop can be driven
end to end before the real art lands. It writes, to XMASTREE-SPEC 4.1-4.6:

  XTDECC.BIN / XTDECR.BIN   the colour decoration bank's two parts (4.3):
                            sprites below / from XT_SPR_BANK2 (xt_ids.h, else
                            17): flames (0..8), bauble (def 1), gift (20),
                            cat (24), wreath (25)
  XTDECM.BIN                the mono bank, every sprite
  XMBASE.XPK                room 1 "Kyiv" + tree 1 "Classic Fir", colour
  XMROOM1.XPK               room 4 "London" (fireplace), colour
  XMMONO.XPK                rooms 1, 4 and tree 1, mono
  bad-damaged/XMROOM1.XPK   one byte flipped inside London's record
  bad-stamp/XMROOM1.XPK     another build's content stamp
  real-damaged/, real-stamp/ the art lane's real XMROOM1.XPK (REALPACKS),
                            London's record flipped / another build's stamp

The pictures are deliberately plain (flat colours, a window, a fireplace, a
triangle tree) - recognisable on the glass, not art. Runtime lane; never part
of `make` beyond the slice's test disk.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import os88lz as lz  # noqa: E402

W, H, WB = 448, 336, 56


def ids_value(name, default):
    """a #define out of the generated apps/xmastree/xt_ids.h, else `default`"""
    path = os.path.join(HERE, "..", "..", "apps", "xmastree", "xt_ids.h")
    try:
        for line in open(path):
            f = line.split()
            if len(f) >= 3 and f[0] == "#define" and f[1] == name:
                return int(f[2], 0)
    except OSError:
        pass
    return default


STAMP = ids_value("XT_CONTENT_STAMP", 0x5854)
BANK2 = ids_value("XT_SPR_BANK2", 17)       # xt.h's default until xt_ids.h says
KEY = None


def fletcher16(b):
    a = s = 0
    for x in b:
        a = (a + x) % 255
        s = (s + a) % 255
    return (s << 8) | a


# ------------------------------------------------------------ pictures
def planes_of(pix, w, h):
    """pix[y][x] colour index -> 4 planes, plane-major, bit 7 leftmost"""
    wb = w // 8
    out = bytearray(4 * wb * h)
    for k in range(4):
        for y in range(h):
            for xb in range(wb):
                v = 0
                for i in range(8):
                    if (pix[y][xb * 8 + i] >> k) & 1:
                        v |= 0x80 >> i
                out[k * wb * h + y * wb + xb] = v
    return bytes(out)


def mono_of(pix, w, h, light=lambda c: c in (7, 9, 10, 11, 12, 13, 14, 15)):
    wb = w // 8
    out = bytearray(wb * h)
    for y in range(h):
        for xb in range(wb):
            v = 0
            for i in range(8):
                c = pix[y][xb * 8 + i]
                on = light(c)
                if c in (6, 8, 2, 4):           # mid tones: a 2x2 checker
                    on = ((xb * 8 + i) + y) & 1 == 0
                if on:
                    v |= 0x80 >> i
            out[y * wb + xb] = v
    return bytes(out)


def checker(x, y, a, b):
    return a if (x + y) & 1 == 0 else b


GLASS = (264, 40, 16, 120)  # x, y, wb, h  (x a multiple of 8)


def room_pix(rid):
    pix = [[0] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if y < 218:
                c = checker(x, y, 12, 7) if rid == 1 else checker(x, y, 3, 11)
            elif y < 222:
                c = 6
            else:
                c = checker(x, y, 6, 14)
                if (y - 222) % 24 == 0:
                    c = 6
            pix[y][x] = c
    gx, gy, gwb, gh = GLASS
    for y in range(gy - 4, gy + gh + 4):
        for x in range(gx - 4, gx + gwb * 8 + 4):
            pix[y][x] = 15
    for y in range(gy, gy + gh):
        for x in range(gx, gx + gwb * 8):
            sky = 9 if y < gy + 70 else 1
            c = checker(x, y, 11, 15) if y < gy + 40 else sky
            if y > gy + 80 and (x // 12) % 3 == 0 and y > gy + 80 + (x % 17):
                c = 8                           # a skyline
            pix[y][x] = c
    mx = gx + gwb * 4
    for y in range(gy, gy + gh):
        pix[y][mx - 1] = pix[y][mx] = 15        # mullion
    for x in range(gx, gx + gwb * 8):
        pix[gy + gh // 2][x] = pix[gy + gh // 2 + 1][x] = 15
    for y in range(gy + gh + 4, gy + gh + 8):  # the sill
        for x in range(gx - 12, gx + gwb * 8 + 12):
            pix[y][x] = 6
    if rid == 4:                                # the fireplace
        for y in range(144, 222):
            for x in range(32, 176):
                pix[y][x] = 4 if ((y // 6) + (x // 12)) % 2 else 6
        for y in range(144, 152):
            for x in range(24, 184):
                pix[y][x] = 6                   # mantel
        for y in range(180, 222):
            for x in range(72, 136):
                pix[y][x] = 0                   # the opening
    return pix


def glass_mask(rid):
    gx, gy, gwb, gh = GLASS
    out = bytearray(gwb * gh)
    pix = room_pix(rid)
    mx = gx + gwb * 4
    for y in range(gh):
        for xb in range(gwb):
            v = 0
            for i in range(8):
                x = gx + xb * 8 + i
                yy = gy + y
                if x in (mx - 1, mx) or y in (gh // 2, gh // 2 + 1):
                    continue
                if pix[yy][x] != 8:             # not behind the skyline
                    v |= 0x80 >> i
            out[y * gwb + xb] = v
    return bytes(out)


def room_meta(rid):
    m = bytearray(656)
    m[0] = rid
    m[1] = 1 if rid == 4 else 0                 # heat source
    m[2] = 1                                    # anchors
    m[3] = 2 if rid == 4 else 1                 # shelves
    struct.pack_into("<HH", m, 4, 300, 318)     # anchor: floor point under trunk
    if rid == 4:
        struct.pack_into("<HHHH", m, 16, 72, 180, 64, 42)
    gx, gy, gwb, gh = GLASS
    struct.pack_into("<HHBBH", m, 24, gx, gy, gwb, 0, gh)
    shelves = [(gx - 12, gx + gwb * 8 + 12, gy + gh + 4)]
    if rid == 4:
        shelves.append((24, 184, 144))
    for i, (x1, x2, y) in enumerate(shelves):
        struct.pack_into("<HHH", m, 32 + 6 * i, x1, x2, y)
    for cy in range(42):
        for cx in range(56):
            v = 1 if cy * 8 + 7 < 218 else 2 if cy * 8 >= 222 else 0
            x, y = cx * 8, cy * 8
            if gx - 4 <= x + 7 and x < gx + gwb * 8 + 4 and gy - 4 <= y + 7 and y < gy + gh + 4:
                v = 0
            if rid == 4 and 24 <= x + 7 and x < 184 and 144 <= y + 7 and y < 222:
                v = 0
            n = cy * 56 + cx
            m[68 + n // 4] |= v << ((n % 4) * 2)
    return bytes(m)


# ------------------------------------------------------------ sprites
def sprite(w, h, px, mono):
    """px(x, y) -> colour or None. A 4.1 record."""
    wb = (w + 7) // 8
    out = bytearray([wb, 1 if mono else 0]) + struct.pack("<H", h)
    for y in range(h):
        mask = bytearray(wb)
        pl = [bytearray(wb) for _ in range(4)]
        ink = bytearray(wb)
        for x in range(wb * 8):
            c = px(x, y) if x < w else None
            if c is None:
                continue
            mask[x // 8] |= 0x80 >> (x & 7)
            for k in range(4):
                if (c >> k) & 1:
                    pl[k][x // 8] |= 0x80 >> (x & 7)
            if c in (7, 9, 10, 11, 12, 14, 15) or (c in (2, 4, 6) and (x + y) & 1 == 0):
                ink[x // 8] |= 0x80 >> (x & 7)
        out += mask
        if mono:
            out += ink
        else:
            for k in range(4):
                out += pl[k]
    return bytes(out)


def tree_pix(x, y):
    w, h = 160, 240
    cx = 80
    if y >= 222:                                # the stand (rows >= 210 attach nothing)
        return 4 if abs(x - cx) < 22 else None
    if y >= 200:
        return 6 if abs(x - cx) < 8 else None
    # three tiers
    for top, bot, half in ((0, 80, 44), (50, 140, 62), (110, 200, 78)):
        if top <= y < bot:
            hw = half * (y - top) // (bot - top) + 4
            if abs(x - cx) <= hw:
                edge = hw - abs(x - cx)
                if bot - y < 6:
                    return 0 if (x + y) & 1 else 2   # shadow under the tier
                return 10 if edge < 3 and (y & 2) else 2
    return None


def tree_meta():
    w, h, gw, gh = 160, 240, 40, 60
    m = bytearray(26)
    m[0] = 1
    struct.pack_into("<HHHHH", m, 2, w, h, 80, 239, 210)
    m[12], m[13], m[14] = 1, 0, 0
    struct.pack_into("<HH", m, 16, 80, 2)
    m[24], m[25] = gw, gh
    bits = bytearray((gw * gh + 7) // 8)
    for cy in range(gh):
        for cx in range(gw):
            if tree_pix(cx * 4 + 2, cy * 4 + 2) in (2, 10, 0) and cy * 4 < 200:
                n = cy * gw + cx
                bits[n // 8] |= 1 << (n % 8)
    return bytes(m + bits)


def flame(w, h, f):
    def px(x, y):
        cx = w / 2 + (f - 1) * 1.5 * (1 - y / h)
        hw = (w / 2 - 1) * (y / h) ** 0.7
        if abs(x - cx) > hw or y < 2:
            return None
        inner = abs(x - cx) < hw * 0.45 and y > h * 0.35
        return 14 if inner else (12 if y > h * 0.2 else 4)
    return px


def disc(colour, r=7):
    def px(x, y):
        if y < 3:
            return 14 if 6 <= x <= 9 else None   # the hook
        dx, dy = x - 7.5, y - 9.5
        if dx * dx + dy * dy > r * r:
            return None
        if dx * dx + dy * dy > (r - 1) * (r - 1):
            return 0
        return 15 if (dx < -2 and dy < -2) else colour
    return px


def gift(wrap):
    cols = [(4, 14), (2, 12), (1, 14), (5, 15), (12, 10), (14, 4)][wrap]

    def px(x, y):
        if y < 6:
            return cols[1] if 10 <= x <= 21 and (y > 2 or abs(x - 16) > 2) else None
        if x == 0 or x == 31 or y == 6 or y == 31:
            return 0
        if 14 <= x <= 17 or 17 <= y <= 20:
            return cols[1]
        return cols[0]
    return px


def cat(coat, frame):
    body = 6 if coat == 0 else 8

    def px(x, y):
        tail = frame - 1
        if 30 <= x <= 37 and 10 + tail * 3 <= y <= 30 and abs(x - 33 - tail) < 3:
            return body
        if 4 <= x <= 32 and 16 <= y <= 31 and ((x - 18) / 15) ** 2 + ((y - 24) / 8) ** 2 <= 1:
            return body if y < 29 else 0
        if 2 <= x <= 16 and 4 <= y <= 18 and ((x - 9) / 7) ** 2 + ((y - 12) / 7) ** 2 <= 1:
            if y in (10, 11) and x in (6, 12):
                return 10 if frame != 2 else 0     # eyes (blink)
            return body
        if (x in (3, 4) and 1 <= y <= 6) or (x in (14, 15) and 1 <= y <= 6):
            return body
        return None
    return px


def wreath(var):
    def px(x, y):
        dx, dy = x - 15.5, y - 15.5
        d = dx * dx + dy * dy
        if d > 15 * 15 or d < 7 * 7:
            return None
        if 13 <= x <= 18 and y >= 24:
            return 12 if var == 0 else 14
        if (x * 7 + y * 3) % 11 == 0:
            return 12
        return 2 if (x + y) & 1 else 10
    return px


def bank(mono):
    sprs = []
    for size, (w, h) in enumerate(((32, 24), (48, 32), (64, 40))):
        for f in range(3):
            sprs.append(sprite(w, h, flame(w, h, f), mono))
    defs = []
    colours = [12, 9, 14, 10, 5, 11, 15, 4]
    spr0 = len(sprs)
    for c in colours:
        sprs.append(sprite(16, 18, disc(c), mono))
    defs.append((1, 0, 1 << 4, 0, 8, 1, spr0, 16, 18, 8, 1, 0, 0, 0))
    spr0 = len(sprs)
    for wrap in range(6):
        sprs.append(sprite(32, 32, gift(wrap), mono))
    defs.append((20, 1, 1 << 2, 0, 6, 1, spr0, 32, 32, 16, 31, 1, 0, 0))
    spr0 = len(sprs)
    for coat in range(2):
        for f in range(3):
            sprs.append(sprite(40, 32, cat(coat, f), mono))
    defs.append((24, 1, 1 << 2, 1, 2, 3, spr0, 40, 32, 18, 31, 1, 1, 0))
    spr0 = len(sprs)
    for v in range(2):
        sprs.append(sprite(32, 32, wreath(v), mono))
    defs.append((25, 1, 1 << 0, 0, 2, 1, spr0, 32, 32, 16, 16, 1, 2, 0))
    defs.sort()
    if mono:
        return bank_bytes(defs, sprs, 0)
    return bank_bytes(defs, sprs[:BANK2], 0), bank_bytes([], sprs[BANK2:], BANK2)


def bank_bytes(defs, sprs, first):
    """4.3: 'X','B', 1, ndefs, nsprites, defs_off, sprtab_off, icons_off;
    defs, sprtab (from sprite `first`), icons (FFFF: the sprite itself)."""
    hdr = 12
    defs_off = hdr
    spr_off = defs_off + 16 * len(defs)
    icons_off = spr_off + 2 * len(sprs)
    data_off = icons_off + 2 * len(defs)
    out = bytearray(b"XB" + bytes([1, len(defs)]) +
                    struct.pack("<HHHH", len(sprs), defs_off, spr_off, icons_off))
    for d in defs:
        out += struct.pack("<BBBBBBHBBBBBBH", *d)
    offs, blob = [], bytearray()
    for sp in sprs:
        offs.append(data_off + len(blob))
        blob += sp
    for o in offs:
        out += struct.pack("<H", o)
    out += b"\xff\xff" * len(defs)
    out += blob
    assert len(out) <= 65024, len(out)
    assert first == 0 or not defs
    return bytes(out)


# ------------------------------------------------------------ packs
def record(meta, chunks):
    packed = []
    for raw in chunks:
        p = lz.lz4_compress(raw, depth=64, parse="fast")
        assert lz.lz4_decompress(p, len(raw)) == raw
        packed.append(p)
    body = struct.pack("<HBB", len(meta), len(chunks), 0)
    for p, raw in zip(packed, chunks):
        body += struct.pack("<HH", len(p), len(raw))
    body += meta
    for p in packed:
        body += p
    assert len(body) + 2 <= 65024
    return struct.pack("<H", fletcher16(body)) + body


def pack(pid, entries, stamp=STAMP):
    """entries: [(kind, id, depth, record)]"""
    n = len(entries)
    sec = 1
    blob = bytearray()
    dirent = bytearray()
    for kind, rid, depth, rec in entries:
        dirent += struct.pack("<BBBBHH", kind, rid, depth, 0, sec, len(rec))
        pad = (-len(rec)) % 512
        blob += rec + bytes(pad)
        sec += (len(rec) + pad) // 512
    head = bytearray(b"XMPK" + bytes([1, pid]) + struct.pack("<HHHI", stamp, n, 0, 0)) + dirent
    head += bytes(512 - len(head))
    struct.pack_into("<H", head, 10, fletcher16(head))
    return bytes(head + blob)


def room_record(rid, mono):
    pix = room_pix(rid)
    chunks = [mono_of(pix, W, H)] if mono else [
        planes_of(pix, W, H)[k * WB * H:(k + 1) * WB * H] for k in range(4)]
    return record(room_meta(rid), chunks + [glass_mask(rid)])


def tree_record(mono):
    return record(tree_meta(), [sprite(160, 240, tree_pix, mono)])


def main():
    out = sys.argv[1]
    os.makedirs(os.path.join(out, "bad-damaged"), exist_ok=True)
    os.makedirs(os.path.join(out, "bad-stamp"), exist_ok=True)
    w = lambda name, data: open(os.path.join(out, name), "wb").write(data)
    decc, decr = bank(False)
    w("XTDECC.BIN", decc)
    w("XTDECR.BIN", decr)
    w("XTDECM.BIN", bank(True))
    w("XMBASE.XPK", pack(1, [(1, 1, 0, room_record(1, False)), (2, 1, 0, tree_record(False))]))
    lon = room_record(4, False)
    w("XMROOM1.XPK", pack(2, [(1, 4, 0, lon)]))
    w("XMMONO.XPK", pack(4, [(1, 1, 1, room_record(1, True)), (1, 4, 1, room_record(4, True)),
                             (2, 1, 1, tree_record(True))]))
    bad = bytearray(pack(2, [(1, 4, 0, lon)]))
    bad[512 + 700] ^= 0x40                       # inside London's meta/chunks
    w("bad-damaged/XMROOM1.XPK", bytes(bad))
    w("bad-stamp/XMROOM1.XPK", pack(2, [(1, 4, 0, lon)], stamp=STAMP ^ 0x0101))
    real = sys.argv[2] if len(sys.argv) > 2 else None
    if real:                                    # the art lane's real XMROOM1
        raw = bytearray(open(os.path.join(real, "XMROOM1.XPK"), "rb").read())
        n = struct.unpack_from("<H", raw, 8)[0]
        for i in range(n):                      # London's record, one byte flipped
            kind, rid, depth, _, sec, ln = struct.unpack_from("<BBBBHH", raw, 16 + 8 * i)
            if kind == 1 and rid == 4 and depth == 0:
                raw[sec * 512 + ln // 2] ^= 0x40
        os.makedirs(os.path.join(out, "real-damaged"), exist_ok=True)
        w("real-damaged/XMROOM1.XPK", bytes(raw))
        raw = bytearray(open(os.path.join(real, "XMROOM1.XPK"), "rb").read())
        struct.pack_into("<H", raw, 6, STAMP ^ 0x0101)
        struct.pack_into("<H", raw, 10, 0)
        struct.pack_into("<H", raw, 10, fletcher16(bytes(raw[:512])))
        os.makedirs(os.path.join(out, "real-stamp"), exist_ok=True)
        w("real-stamp/XMROOM1.XPK", bytes(raw))
    for name in sorted(os.listdir(out)):
        p = os.path.join(out, name)
        if os.path.isfile(p):
            print("%-14s %6d" % (name, os.path.getsize(p)))


if __name__ == "__main__":
    main()
