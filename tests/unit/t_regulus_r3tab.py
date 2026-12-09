#!/usr/bin/env python3
"""t_regulus_r3tab - R3D MAKES its smooth tables at its first INIT
(REGULUS-SPEC 11.4.1): each of the four ASSEMBLED builds (build/rr3dh.bin,
rr3dc, rr3dp, rr3dk) run under unicorn's 8086 gives tools/rrtables.py's
SIN, RECIP and RANGE and tools/rrrender.py's FIELD_COS, byte for byte.

Host only, no MartyPC. Every build's image is loaded at MOD and:

  * the image SHIPS none of the four: rr_recip and r3_fcos are zeros,
    rr_sin and rr_range hold the recipes rrtables.recipe_regions() emits
    (rr_range's head R3D's own r3_tgen) - the bytes the disk carries;
  * INIT (r3_init, entered FAR as the spine does) on that image leaves
    rr_sin, rr_recip, rr_range and r3_fcos equal to the host's tables, and
    r3_conv set;
  * a SECOND INIT on the image the first left does not make them again
    (the image is resident, REGULUS-SPEC 7.4: a table byte doctored between
    the two survives the second) and leaves the four tables as they were;
  * rrtables.guest_tables (the model the build's emit is refused without)
    agrees with the guest;
  * RED ARMS: a byte of rr_range's stream flipped, and r3_tgen's rounding
    `inc ax` made a `nop` (RECIP truncated, not rounded), must each be seen.

    python3 tests/unit/t_regulus_r3tab.py
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrrender as R                                        # noqa: E402
import rrtables as T                                        # noqa: E402

try:
    from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_16
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_IP)
except ImportError:
    print("t_regulus_r3tab: SKIP (no unicorn: python3 -m pip install unicorn)")
    sys.exit(0)

BUILDS = ("rr3dh", "rr3dc", "rr3dp", "rr3dk")
MOD, STK = 0x1000, 0x7000
RETSEG, RETOFF = 0x9000, 0x0010
LABELS = ("r3_init", "r3_tabs", "r3_tgen", "r3_conv", "r3_fcos",
          "rr_sin", "rr_recip", "rr_range")
EMIT = re.compile(r"^\s*\d+\s+([0-9A-F]{8})\s+\S")
LAB = re.compile(r"^\s*\d+\s+(?:[0-9A-F]{8}\s+\S+\s+)?(?:<\d+>\s*)?([A-Za-z_][A-Za-z_0-9]*):")


def labels(lst):
    """{label: offset} for LABELS out of a NASM listing (a label alone on its
    line takes the next emitting line's address; the last one listed)."""
    out, want = {}, []
    for raw in open(lst, encoding="latin-1"):
        m = LAB.match(raw)
        if m and m.group(1) in LABELS:     # (the last: r3_tgen's macro is
            want.append(m.group(1))        # listed defined, then expanded)
        e = EMIT.match(raw)
        if e and want:
            for k in want:
                out[k] = int(e.group(1), 16)
            want = []
    return out


def init(mu):
    """r3_init entered FAR (it ends in r3_ok's RETF), DS = the module."""
    mu.reg_write(UC_X86_REG_SS, STK)
    mu.reg_write(UC_X86_REG_SP, 0xFF00 - 4)
    mu.mem_write((STK << 4) + 0xFF00 - 4, struct.pack("<HH", RETOFF, RETSEG))
    for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, 0x5000)):
        mu.reg_write(r, v)
    mu.emu_start((MOD << 4) + L["r3_init"], (RETSEG << 4) + RETOFF, count=20000000)


def tables(mu):
    rd = lambda a, n: bytes(mu.mem_read((MOD << 4) + a, n))   # noqa: E731
    w = lambda b: list(struct.unpack("<%dh" % (len(b) // 2), b))  # noqa: E731
    sin = w(rd(L["rr_sin"], 512))
    rcp = [v & 0xFFFF for v in w(rd(L["rr_recip"], 2 * (T.RECIP_MAX + 1)))]
    rng = [v & 0xFFFF for v in w(rd(L["rr_range"], 2 * T.RANGE_N))]
    fc = [b - 256 if b & 128 else b for b in rd(L["r3_fcos"], 256)]
    return sin, rcp, rng, fc


def boot(img):
    mu = Uc(UC_ARCH_X86, UC_MODE_16)
    mu.mem_map(0, 1 << 20)
    mu.mem_write(MOD << 4, bytes(img))
    mu.mem_write((RETSEG << 4) + RETOFF, b"\x90")
    return mu


WANT = (T.SIN, T.RECIP, T.RANGE, R.FIELD_COS)
NAMES = ("SIN (rr_sin)", "RECIP (rr_recip)", "RANGE (rr_range)", "FIELD_COS (r3_fcos)")

check(T.guest_tables() == WANT, "rrtables.guest_tables gives SIN, RECIP, RANGE "
      "and FIELD_COS", "the model emit() holds the recipes to (REGULUS-SPEC 11.4.1)")
reg = T.recipe_regions()
for b in BUILDS:
    binp = os88build.at(os.path.join("build", b + ".bin"))
    lst = os88build.at(os.path.join("build", b + ".lst"))
    if not (os.path.exists(binp) and os.path.exists(lst)):
        print("t_regulus_r3tab: SKIP (no build/%s.bin/.lst: make regulus)" % b)
        sys.exit(0)
    img = open(binp, "rb").read()
    L = labels(lst)
    if not check(all(k in L for k in LABELS), "%s: the listing names %s" % (b, ", ".join(LABELS)),
                 got=sorted(L)):
        continue
    # 1 what the disk carries: the recipes, never the tables
    tg = L["r3_tgen"] - L["rr_range"]
    check(0 <= tg and L["r3_tabs"] < L["rr_sin"],
          "%s: r3_tgen lies in rr_range's head (at +%d), r3_tabs in the code" % (b, tg))
    got = {k: img[L[k]:L[k] + len(v)] for k, v in reg.items()}
    got["rr_range"] = got["rr_range"][:tg] + bytes(len(reg["rr_range"]) - tg)
    tail = T.d2_at(T.RANGE_N)
    want = dict(reg)
    want["rr_range"] = bytes(tail) + reg["rr_range"][tail:]
    gotr = img[L["rr_range"] + tail:L["rr_range"] + len(reg["rr_range"])]
    for k in ("rr_sin", "rr_recip"):
        check(got[k] == want[k], "%s: %s in the image is rrtables' recipe" % (b, k),
              got=got[k], want=want[k])
    check(gotr == reg["rr_range"][tail:], "%s: rr_range's stream in the image is "
          "rrtables' recipe" % b, got=gotr, want=reg["rr_range"][tail:])
    check(img[L["r3_fcos"]:L["r3_fcos"] + 256] == bytes(256) and img[L["r3_conv"]] == 0,
          "%s: r3_fcos ships as zeros and r3_conv clear" % b)
    # 2 INIT makes them
    mu = boot(img)
    try:
        init(mu)
    except UcError as e:
        check(False, "%s: r3_init ran to its RETF" % b, got=str(e))
        continue
    t1 = tables(mu)
    for g, w, n in zip(t1, WANT, NAMES):
        check(g == w, "%s: INIT made %s" % (b, n), "REGULUS-SPEC 11.4.1: the guest's "
              "table must be the host's, exactly", got=g, want=w)
    check(bytes(mu.mem_read((MOD << 4) + L["r3_conv"], 1)) == b"\x01",
          "%s: r3_conv set by the first INIT" % b)
    # 3 a second INIT on that image makes nothing (a doctored byte survives)
    a = (MOD << 4) + L["rr_recip"] + 2 * 100
    mu.mem_write(a, b"\x5A")
    init(mu)
    check(bytes(mu.mem_read(a, 1)) == b"\x5A", "%s: a second INIT made the tables "
          "again" % b, "once an IMAGE (r3_cvon), never at a resident door's INIT")
    mu.mem_write(a, bytes([T.RECIP[100] & 255]))
    check(tables(mu) == t1, "%s: the tables after a second INIT are the first's" % b)
    # 4 red arms: a stream byte, the rounding
    bad = bytearray(img)
    bad[L["rr_range"] + tail + 4 + 100] ^= 1
    mu = boot(bad)
    init(mu)
    check(tables(mu)[2] != T.RANGE, "%s: RED ARM: a flipped byte of rr_range's "
          "stream is seen" % b)
    seq = bytes.fromhex("F7F340D1E8")           # div bx; inc ax; shr ax, 1
    at = img.find(seq, L["r3_tgen"], L["r3_tgen"] + 64)
    if check(at > 0, "%s: r3_tgen's DIV, INC, SHR is in the image" % b, "no red arm"):
        bad = bytearray(img)
        bad[at + 2] = 0x90
        mu = boot(bad)
        init(mu)
        check(tables(mu)[1] != T.RECIP, "%s: RED ARM: RECIP truncated (no INC) is "
              "seen" % b)
done("t_regulus_r3tab")
