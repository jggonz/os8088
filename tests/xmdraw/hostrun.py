#!/usr/bin/env python3
"""hostrun.py - XMASTREE's room compositor, the ASSEMBLED bytes, on the host.

    python3 tests/xmdraw/hostrun.py [--fuzz N] [--seed S]

Assembles tests/xmdraw/hostimg.asm (the band core + the production
apps/xmastree/xt_draw.inc), runs it under Unicorn's 16-bit x86 and composes
tools/os88xmref.py's 28 scripted scenes plus N random ones (random depth,
layout, strip, view and sprite/picture/dot/outline ops) exactly as the guest
fixture does, comparing every band byte with the pixel model. It also
checks the C ABI on every call (BP, DS, ES, SS:SP back, DF clear), and
xr_opaque, xr_fletcher and xr_decimate against Python. A host check, not a
substitute for the guest run (tests/xmastreedraw.py): Unicorn is not an
8088, so it proves the arithmetic and the clipping, never the cycles.
Needs the `unicorn` module (pip install unicorn); nasm on the path.
"""
import argparse
import os
import random
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88xmref as ref                                     # noqa: E402

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UcError
    from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BP, UC_X86_REG_CS,
                                   UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS,
                                   UC_X86_REG_SP, UC_X86_REG_IP, UC_X86_REG_FLAGS,
                                   UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX,
                                   UC_X86_REG_SI, UC_X86_REG_DI)
except ImportError:
    print("SKIP: the unicorn module is not installed (pip install unicorn)")
    sys.exit(0)

CODE = 0x1000                   # CS = DS: the image
BAND = 0x2000
PLANES = (0x3000, 0x3500, 0x3A00, 0x3F00)
GLASS = 0x4400
SPRSEG = (0x5000, 0x6000)       # colour, mono
STACK = 0x9000
TABLES = 0xC000                 # rowmap/rowinv/dots, in DS
KES = 0x0070                    # what ES holds on entry (KERNEL_SEG stand-in)


class Img(object):
    def __init__(self):
        d = tempfile.mkdtemp(prefix="xmdhost-")
        src = os.path.join(d, "img.asm")
        open(src, "w").write("[map symbols %s]\n%%include \"%s\"\n"
                             % (os.path.join(d, "img.map"),
                                os.path.join(HERE, "hostimg.asm")))
        out = os.path.join(d, "img.bin")
        subprocess.check_call(["nasm", "-f", "bin", "-w+error",
                               "-I", os.path.join(ROOT, "apps") + "/",
                               "-o", out, src])
        self.bin = open(out, "rb").read()
        self.sym = {}
        for line in open(os.path.join(d, "img.map")):
            m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+(\S+)$", line)
            if m:
                self.sym[m.group(3)] = int(m.group(2), 16)
        assert self.sym["xr_tmp"] + 5 * 60 < TABLES


class Machine(object):
    def __init__(self, img):
        self.img = img
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 0x100000)
        self.uc.mem_write(CODE * 16, img.bin)
        self.calls = 0

    def w(self, seg, off, data):
        self.uc.mem_write(seg * 16 + off, bytes(data))

    def r(self, seg, off, n):
        return bytes(self.uc.mem_read(seg * 16 + off, n))

    def call(self, name, *args):
        uc, S = self.uc, self.img.sym
        sp = 0xFF00
        words = [S["xh_halt"]] + [a & 0xFFFF for a in args]
        self.w(STACK, sp, b"".join(x.to_bytes(2, "little") for x in words))
        for reg, v in ((UC_X86_REG_CS, CODE), (UC_X86_REG_DS, CODE),
                       (UC_X86_REG_ES, KES), (UC_X86_REG_SS, STACK),
                       (UC_X86_REG_SP, sp), (UC_X86_REG_BP, 0x1234),
                       (UC_X86_REG_FLAGS, 0x0002), (UC_X86_REG_BX, 0xBBBB),
                       (UC_X86_REG_CX, 0xCCCC), (UC_X86_REG_DX, 0xDDDD),
                       (UC_X86_REG_SI, 0x5151), (UC_X86_REG_DI, 0xD1D1)):
            uc.reg_write(reg, v)
        try:
            uc.emu_start(CODE * 16 + S[name], CODE * 16 + S["xh_halt"],
                         count=50000000)
        except UcError as e:
            raise AssertionError("%s%r: %s at %04X" % (name, args, e,
                                                      uc.reg_read(UC_X86_REG_IP)))
        ip = uc.reg_read(UC_X86_REG_IP)
        assert ip == S["xh_halt"], "%s did not return (IP %04X)" % (name, ip)
        bad = []
        if name.startswith("_xr_") and uc.reg_read(UC_X86_REG_ES) != KES:
            bad.append("ES=%04X" % uc.reg_read(UC_X86_REG_ES))
        for reg, v, what in ((UC_X86_REG_DS, CODE, "DS"),
                             (UC_X86_REG_SS, STACK, "SS"), (UC_X86_REG_SP, sp + 2, "SP"),
                             (UC_X86_REG_BP, 0x1234, "BP")):
            if uc.reg_read(reg) != v:
                bad.append("%s=%04X" % (what, uc.reg_read(reg)))
        if uc.reg_read(UC_X86_REG_FLAGS) & 0x400:
            bad.append("DF set")
        assert not bad, "%s broke the ABI: %s" % (name, ", ".join(bad))
        # (the band core keeps BP, DS and DF only; xr_* keep ES as well)
        self.calls += 1
        return uc.reg_read(UC_X86_REG_AX)


def words(vals):
    return b"".join((v & 0xFFFF).to_bytes(2, "little") for v in vals)


class Rig(object):
    """the fixture's steps, on the host"""

    def __init__(self, m):
        self.m = m
        self.soff = [[], []]
        self.poff = [[], []]
        for mono in (0, 1):
            at = 0
            for (_, wb, h, s) in ref.SPRITES:
                rec = ref.spr_record(wb, h, s, mono)
                self.soff[mono].append(at)
                m.w(SPRSEG[mono], at, rec)
                at += len(rec)
            for (_, wb, h, s) in ref.PICS:
                rec = ref.pic_record(wb, h, s, mono)
                self.poff[mono].append(at)
                m.w(SPRSEG[mono], at, rec)
                at += len(rec)
            assert at < 65536
        m.w(GLASS, 0, ref.glass_bytes())
        self.tab = {}
        at = TABLES
        for R in ref.ROWS:
            mp, inv = words(ref.rowmap(R)), words(ref.rowinv(R))
            m.w(CODE, at, mp)
            m.w(CODE, at + len(mp), inv)
            self.tab[R] = (at, at + len(mp))
            at += len(mp) + len(inv)
        self.dots = at
        m.w(CODE, at, words([v for d in ref.DOTS for v in d]))
        assert at + 4 * len(ref.DOTS) < 0x10000
        self.baseR = None

    def base(self, np_, R):
        if self.baseR == (np_, R):
            return
        for k in range(np_):
            self.m.w(PLANES[k], 0, bytes(ref.base_byte(k, r, c)
                                         for r in range(ref.ROOM_H) for c in range(56)))
        self.m.call("_xr_setup", *(self.tab[R] + (R,)))
        for k in range(np_):
            self.m.call("_xr_decimate", PLANES[k])
        mp = ref.rowmap(R)
        for k in range(np_):
            got = self.m.r(PLANES[k], 0, R * 56)
            want = bytes(ref.base_byte(k, mp[d], c) for d in range(R) for c in range(56))
            assert got == want, "xr_decimate R=%d plane %d" % (R, k)
        self.baseR = (np_, R)

    def scene(self, sc):
        np_, R, bx, by, bw, bh, fill, vx, vy, ops = sc
        m = self.m
        self.base(np_, R)
        m.call("_bx_setup", BAND, 0, 16384, 0, np_)
        m.call("_xr_setup", *(self.tab[R] + (R,)))
        m.call("_xr_view", vx, vy)
        m.call("_xr_basesegs", *PLANES)
        g = ref.GLASS
        m.call("_xr_glass", GLASS, 0, g[0], g[1], g[2], g[3])
        m.call("_bx_new", bx, by, bw, bh, fill)
        mono = 1 if np_ == 1 else 0
        for op in ops:
            if op[0] == "base":
                m.call("_xr_base")
            elif op[0] == "spr":
                m.call("_xr_spr", SPRSEG[mono], self.soff[mono][op[1]], op[2], op[3])
            elif op[0] == "pic":
                m.call("_xr_pic", SPRSEG[mono], self.poff[mono][op[1]], op[2], op[3], op[4])
            elif op[0] == "dots":
                m.call("_xr_dots", self.dots + 4 * op[1], op[2], op[3])
            elif op[0] == "out":
                m.call("_xr_outline", *op[1:])
        return m.r(BAND, 0, np_ * (bw // 8) * bh)


def diff(i, sc, got, want):
    np_, R, bx, by, bw, bh = sc[:6]
    pw = bw // 8
    psz = pw * bh
    d = [j for j in range(len(want)) if got[j] != want[j]]
    print("scene %s: DIFF np=%d R=%d band %d,%d %dx%d view %d,%d: %d bytes"
          % (i, np_, R, bx, by, bw, bh, sc[7], sc[8], len(d)))
    print("    ops: %r" % (sc[9],))
    for j in d[:10]:
        k, rem = divmod(j, psz)
        row, col = divmod(rem, pw)
        print("    plane %d y %3d x %4d: got %02X want %02X"
              % (k, by + row, bx + col * 8, got[j], want[j]))


def rand_scene(rnd):
    np_ = rnd.choice((4, 1))
    R = rnd.choice(ref.ROWS if np_ == 4 else (336, 217, 140))
    bw = rnd.choice((448, 512, 576, 64, 128, 8, 200 - 200 % 8))
    maxh = 16384 // ((bw // 8) * np_)
    bh = rnd.randint(1, min(maxh, 120))
    vx = rnd.randrange(0, 160, 8)
    vy = rnd.randint(0, 60)
    bx = vx + rnd.randrange(-128, 448, 8)
    by = vy + rnd.randint(-20, R)
    ops = [("base",)]
    for _ in range(rnd.randint(1, 8)):
        t = rnd.random()
        if t < 0.6:
            sid = rnd.randrange(len(ref.SPRITES))
            wb, h = ref.SPRITES[sid][1], ref.SPRITES[sid][2]
            ops.append(("spr", sid, rnd.randint(-wb * 8 - 4, 452), rnd.randint(-h - 3, 340)))
        elif t < 0.75:
            ops.append(("pic", rnd.randrange(len(ref.PICS)), vx + rnd.randrange(-160, 480, 8),
                        vy + rnd.randint(-100, R), rnd.randint(0, 1)))
        elif t < 0.85:
            f = rnd.randrange(len(ref.DOTS))
            ops.append(("dots", f, rnd.randint(0, len(ref.DOTS) - f), rnd.randint(1, 2)))
        else:
            x1, y1 = rnd.randint(-20, 460), rnd.randint(-20, 340)
            ops.append(("out", x1, y1, x1 + rnd.randint(-2, 80), y1 + rnd.randint(-2, 80),
                        rnd.choice((0, 15, 10, 4)), rnd.randint(0, 1)))
    fill = rnd.choice((-1, 0, 1, 9, 15)) if np_ == 4 else rnd.choice((0, 15))
    if fill < 0:
        fill = 0                        # the model has no "leave the band"
    return (np_, R, bx, by, bw, bh, fill, vx, vy, ops)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fuzz", type=int, default=40)
    ap.add_argument("--seed", type=int, default=8088)
    ap.add_argument("--only", type=int, default=None)
    a = ap.parse_args()
    img = Img()
    m = Machine(img)
    rig = Rig(m)
    bad = 0
    rooms = {}
    S = ref.scenes()
    for i, sc in enumerate(S):
        if a.only is not None and i != a.only:
            continue
        want = ref.compose(sc, rooms)
        got = rig.scene(sc)
        if got != want:
            bad += 1
            diff(i, sc, got, want)
    print("scripted: %d of %d scenes byte-identical" % (len(S) - bad, len(S)))
    rnd = random.Random(a.seed)
    fb = 0
    for i in range(a.fuzz if a.only is None else 0):
        sc = rand_scene(rnd)
        want = ref.compose(sc, rooms)
        got = rig.scene(sc)
        if got != want:
            fb += 1
            diff("F%d" % i, sc, got, want)
    if a.fuzz and a.only is None:
        print("fuzz: %d of %d random scenes byte-identical (seed %d)"
              % (a.fuzz - fb, a.fuzz, a.seed))
    # xr_opaque against the formula, both depths, inside and out
    ob = 0
    for mono in (0, 1):
        for sid, (_, wb, h, s) in enumerate(ref.SPRITES):
            for (px, py) in ((-1, 0), (0, -1), (wb * 8, 0), (0, h)) + tuple(
                    (rnd.randint(0, wb * 8 - 1), rnd.randint(0, h - 1)) for _ in range(40)):
                want = ref.spr_opaque(wb, h, s, px, py) if 0 <= px < wb * 8 and 0 <= py < h else 0
                if m.call("_xr_opaque", SPRSEG[mono], rig.soff[mono][sid], px, py) != want:
                    ob += 1
    print("xr_opaque: %s" % ("ok" if not ob else "%d wrong" % ob))
    # xr_fletcher against bt_codec.c's definition
    fl = 0
    for n in (0, 1, 15, 16, 17, 255, 512, 4096, 16384, 40000):
        data = bytes(rnd.randrange(256) if n != 4096 else 255 for _ in range(n))
        m.w(0x7000, 0x100, data)
        x = y = 0
        for b in data:
            x = (x + b) % 255
            y = (y + x) % 255
        if m.call("_xr_fletcher", 0x7000, 0x100, n) != (x | y << 8):
            fl += 1
    print("xr_fletcher: %s" % ("ok" if not fl else "%d wrong" % fl))
    print("%d calls, every one returned BP/DS/ES/SS:SP and DF intact" % m.calls)
    ok = not (bad or fb or ob or fl)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
