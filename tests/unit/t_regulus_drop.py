#!/usr/bin/env python3
"""t_regulus_drop - Regulus Run's KILL POD DROP as SCR holds it (A5,
REGULUS-SPEC 19.10.3): the assembled module's nv_kcargo (build's
rrscr.bin, apps/regulus/rrpod.inc) equals rrship.kill_cargo - the dead
ship's weapon at its tier's odds, SCEPTRE at tier 5 up, else the cargo - for
every hull row, every tier and a sweep of seeds, on an 8086 emulated by
unicorn (host only). Red arm: rl_kdrop zeroed in the image, and the guest
must part from the reference.

And the POD SCAN's line (REGULUS-SPEC 17.12.3): nv_pline equals
rrship.pod_lines' text - '4 FOD  4T  100CR', the count, the label, the mass
and the value - for every item and every count up to its stack. Red arm:
rl_ival zeroed.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
    from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CS,
                                   UC_X86_REG_DI, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_IP,
                                   UC_X86_REG_SP, UC_X86_REG_SS)
except ImportError:
    print("t_regulus_drop: SKIP (no unicorn)")
    sys.exit(0)

BIN, LST = os.path.join(ROOT, "build", "rrscr.bin"), os.path.join(ROOT, "build", "rrscr.lst")
SEG, STK = 0x1000, 0x9000
FAILS = []


def label(name):
    """A label's offset in SCR's listing: its line, or the first line after
    it that carries an address."""
    L = open(LST, errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)%s:" % re.escape(name), ln):
            for l2 in L[i:]:
                m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if m:
                    return int(m.group(1), 16)
    raise KeyError(name)


def run(img, at, ax, bx, di=0, regs=False):
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(SEG << 4, img)
    uc.mem_write((STK << 4) + 0xFFFE - 2, struct.pack("<H", 0xFFF0))     # the return
    for r, v in ((UC_X86_REG_CS, SEG), (UC_X86_REG_DS, SEG), (UC_X86_REG_ES, SEG),
                 (UC_X86_REG_SS, STK), (UC_X86_REG_SP, 0xFFFE - 2), (UC_X86_REG_AX, ax),
                 (UC_X86_REG_BX, bx), (UC_X86_REG_DI, di)):
        uc.reg_write(r, v)
    uc.emu_start((SEG << 4) + at, (SEG << 4) + 0xFFF0, count=4000)
    if regs:
        return bytes(uc.mem_read((SEG << 4) + di, 32))
    return uc.reg_read(UC_X86_REG_AX)


OUT = 0xF000
F_CARGO = int(re.search(r"^RRT_F_CARGO equ (\d+)", open(os.path.join(
    ROOT, "build", "rrgen", "rrtext.inc")).read(), re.M).group(1))


def lines(img, at):
    """nv_pline for every item (a bare one) and count against
    rrship.pod_lines' format: -> the mismatches."""
    bad = []
    for it in range(1, R.ITEM_N):
        x = R.ITEMS[it]
        if x is None:
            continue
        for n in range(1, x['stack'] + 1):
            out = run(img, at, (n << 8) | it, 0, OUT, True)
            want = b"%c%d %s  %dT  %dCR\0" % (F_CARGO, n, x['label'].encode(), n * x['mass'],
                                             n * R.pod_value(it))
            if not out.startswith(want):
                bad.append((it, n, out[:len(want)], want))
    return bad


def sweep(img, at):
    bad = []
    models = sorted(R._MODEL_ROW) + [7]             # (7: no hull's model - the cargo)
    for m in models:
        for tier in range(8):
            for ts in list(range(0, 2048, 23)) + [31 << 5, (31 << 5) | 1024, 5 << 5]:
                it, n = R.kill_cargo(ts, R.LOOT_KILL | tier, m)
                ax = run(img, at, ts, (m << 8) | R.LOOT_KILL | tier)
                if (ax & 0xFF, ax >> 8) != (it, n):
                    bad.append((m, tier, ts, (ax & 0xFF, ax >> 8), (it, n)))
    return bad


def main():
    if not os.path.exists(BIN):
        print("t_regulus_drop: SKIP (no build/rrscr.bin)")
        return
    img = bytearray(open(BIN, "rb").read())
    at = label("nv_kcargo")
    bad = sweep(bytes(img), at)
    if bad:
        FAILS.append("SCR's drop differs from rrship.kill_cargo: %d cases, the first %r"
                     % (len(bad), bad[:3]))
    drops = sum(1 for ts in range(2048) if R.kill_drop(R._MODEL_ROW and 1, 5, ts))
    if not drops:
        FAILS.append("no pod drops a weapon: the sweep proves nothing")
    kd = label("rl_kdrop")
    for k in range(len(S.SHIP_NAMES) * 16):         # RED ARM: the table zeroed
        img[kd + k] = 0
    if not sweep(bytes(img), at):
        FAILS.append("red arm: with rl_kdrop zeroed the guest still equals the reference")
    img = bytearray(open(BIN, "rb").read())        # THE POD SCAN's line (17.12.3)
    pl = label("nv_pline")
    bad = lines(bytes(img), pl)
    if bad:
        FAILS.append("SCR's pod scan line differs from rrship.pod_lines: %d cases, the first %r"
                     % (len(bad), bad[:2]))
    iv = label("rl_ival")
    for k in range(2 * R.ITEM_N):                   # RED ARM: the values zeroed
        img[iv + k] = 0
    if not lines(bytes(img), pl):
        FAILS.append("red arm: with rl_ival zeroed the pod scan's line still equals the reference")
    for f in FAILS:
        print("t_regulus_drop: FAIL " + f)
    if FAILS:
        sys.exit(1)
    print("t_regulus_drop: ok - SCR's nv_kcargo equals rrship.kill_cargo for %d hulls x 8 "
          "tiers, nv_pline equals rrship.pod_lines for every item and count; both red arms "
          "part" % len(R._MODEL_ROW))


if __name__ == "__main__":
    main()
