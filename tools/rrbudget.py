#!/usr/bin/env python3
"""rrbudget.py - Regulus Run's module BUDGET GATE (docs/REGULUS-SPEC.md 2).

    python3 tools/rrbudget.py --spine build/regulus.bin build/rrvid.bin ...

Reads the header of every module (apps/regulus/rrabi.inc: 'RRM1', id, abi,
slot, nverbs, image, bss) and the spine's own header, prints one table - the
module, its image + bss, its slot's budget and the percentage - and exits
non-zero when

  * a module's image + bss passes 90% of its slot (it warns from 75%);
  * a module's IMAGE leaves the loader less than RR_LOAD_ROOM bytes of its
    slot (the slot is the read buffer, apps/os88pinto.inc);
  * the spine's image + bss passes RR_SPINE_MAX (12KB);
  * a module's abi differs from the spine's, its header is not a module's, or
    the file's length is not the image its header claims;
  * a module's listing shows a direct far call - a kernel cell: every kernel
    call is the spine's (REGULUS-SPEC 3);
  * the images ONE MACHINE caches - every module, paragraph-rounded, but of
    the ALTERNATE slots (ALT_SLOTS: slot V's VID, VIDC and VP, slot W2's four
    R3D builds, which rr_mapid picks between) only the pair one MACHINE loads
    (MACHINES), the dearest of them - pass RR_CACHE_KB, or that is over 64KB,
    the one segment the cache is (REGULUS-SPEC 7.4).

`make regulus` runs it before the package is stitched, so nothing over budget
is ever packed. The numbers it checks against are read out of rrabi.inc, so
there is one place they are written.
"""
import argparse
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ABI_INC = os.path.join(ROOT, "apps", "regulus", "rrabi.inc")
RED, WARN = 90.0, 75.0
SLOT_NAMES = ("V", "W1", "W2", "M1", "S", "X1", "X2")
# Slots whose modules are ALTERNATES - one per machine, picked at the door by
# the spine's rr_mapid - so the module cache holds only one of them. A slot
# whose occupants a machine loads in turn (M1's mode modules) is not here.
# The bound is the largest of each set, which no machine pairs (VID's is with
# R3D, R3DH or R3DC, VP's with R3DP): safe by at most the difference, and one
# line.
ALT_SLOTS = ("V", "W2")
# ...and the pairs of them a machine loads (REGULUS-SPEC 7.4's table: the
# door's rr_r3id names the set): a lone Hercules VIDH and R3DH, a Hercules
# beside a colour card VIDH and R3D, the CGA VIDC and R3DC, a VGA or an EGA
# VP and R3DP. An alternate no pair names falls back to the largest-of-each
# bound, which is safe (it pairs what no machine loads).
MACHINES = (("lone Hercules", ("rrvid", "rr3dk")),
            ("Hercules + colour", ("rrvid", "rr3dh")),
            ("CGA", ("rrvidc", "rr3dc")),
            ("VGA, EGA", ("rrvp", "rr3dp")))


def equs(path=ABI_INC):
    """{name: int} for every plain `NAME equ <number>` in rrabi.inc."""
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^(\w+)\s+equ\s+(0x[0-9A-Fa-f]+|\d+)\s*(;.*)?$", line)
        if m:
            out[m.group(1)] = int(m.group(2), 0)
    return out


def module(path, k):
    """(row, problems) for one module binary."""
    b = open(path, "rb").read()
    name = os.path.basename(path)
    bad = []
    if len(b) < 16 or b[:4] != b"RRM1":
        return None, ["%s: not a module (no 'RRM1' at offset 0)" % name]
    mid, abi, slot, nverbs = b[4], b[5], b[6], b[7]
    image, bss, _ds, ctx = struct.unpack_from("<HHHH", b, 8)
    if image != len(b):
        bad.append("%s: header says image = %d and the file is %d bytes"
                   % (name, image, len(b)))
    if abi != k["RR_ABI"]:
        bad.append("%s: abi %d, rrabi.inc's RR_ABI is %d - rebuild it"
                   % (name, abi, k["RR_ABI"]))
    if slot >= len(SLOT_NAMES):
        return None, bad + ["%s: slot %d does not exist" % (name, slot)]
    if nverbs < 4:
        bad.append("%s: %d verbs; INIT, EXIT, INFO and SELFTEST at least"
                   % (name, nverbs))
    if not 16 + 2 * nverbs <= ctx <= image:
        bad.append("%s: its context block (offset %d) is outside its image"
                   % (name, ctx))
    cap = k["RRS_%s_KB" % SLOT_NAMES[slot]] * 1024
    used = image + bss
    pct = 100.0 * used / cap
    if pct > RED:
        bad.append("%s: %d bytes is %.1f%% of slot %s's %d - over the 90%% "
                   "line. Split it (docs/plans/REGULUS-PLAN.md 4.7)"
                   % (name, used, pct, SLOT_NAMES[slot], cap))
    if image + k["RR_LOAD_ROOM"] > cap:
        bad.append("%s: an image of %d leaves the loader less than %d bytes "
                   "of slot %s (the slot is its read buffer)"
                   % (name, image, k["RR_LOAD_ROOM"], SLOT_NAMES[slot]))
    lst = os.path.splitext(path)[0] + ".lst"
    if os.path.exists(lst):
        # a direct far CALL (opcode 9A) is a kernel cell: a module's only
        # far call is the indirect one through its context block (FF /3)
        far = re.compile(r"^\s*\d+\s+[0-9A-F]{8}\s+9A[0-9A-F]{8}\s.*\bcall\b")
        for line in open(lst, encoding="utf-8", errors="replace"):
            if far.match(line):
                bad.append("%s: calls the kernel - `%s`"
                           % (name, " ".join(line.split()[3:])))
    return (name[:-4] if name.endswith(".bin") else name,
            "0x%02X" % mid, SLOT_NAMES[slot], image, bss, used, cap, pct), bad


def spine(path, k):
    b = open(path, "rb").read()
    if b[:2] != b"O8":
        return None, ["%s: not a package image" % path]
    image, bss = struct.unpack_from("<HH", b, 8)
    bad = []
    if image != len(b):
        bad.append("spine: header says image = %d and the file is %d bytes"
                   % (image, len(b)))
    off = k["RR_DBG_OFF"]
    if b[off:off + 4] != b"RRDB":
        bad.append("spine: no debug block ('RRDB') at offset %d" % off)
    elif b[off + 4] != k["RR_ABI"]:
        bad.append("spine: built with abi %d, rrabi.inc says %d"
                   % (b[off + 4], k["RR_ABI"]))
    cap = k["RR_SPINE_MAX"]
    used = image + bss
    if used > cap:
        bad.append("spine: %d bytes of image + bss, over its %d" % (used, cap))
    return ("spine", "-", "-", image, bss, used, cap, 100.0 * used / cap), bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spine", help="build/regulus.bin")
    ap.add_argument("modules", nargs="*", help="module binaries")
    a = ap.parse_args()
    k = equs()
    rows, bad = [], []
    if a.spine:
        r, b = spine(a.spine, k)
        bad += b
        if r:
            rows.append(r)
    for p in a.modules:
        r, b = module(p, k)
        bad += b
        if r:
            rows.append(r)
    print("rrbudget: %-8s %-5s %-4s %7s %6s %7s %7s %6s"
          % ("module", "id", "slot", "image", "bss", "total", "budget", "used"))
    for name, mid, slot, image, bss, used, cap, pct in rows:
        mark = " RED" if pct > RED else (" warn" if pct >= WARN else "")
        print("rrbudget: %-8s %-5s %-4s %7d %6d %7d %7d %5.1f%%%s"
              % (name, mid, slot, image, bss, used, cap, pct, mark))
    kb = sum(k["RRS_%s_KB" % s] for s in SLOT_NAMES) + sum(
        k["RR_%s_KB" % s] for s in ("STATE", "SCENE", "COMPOSE", "TABLES",
                                    "MODELS"))
    need, alt, altp = 0, {}, {}
    for name, mid, slot, image, bss, used, cap, pct in rows:
        if name == "spine":
            continue
        para = (image + 15) // 16 * 16
        if slot in ALT_SLOTS:
            alt[slot] = max(alt.get(slot, 0), para)
            altp[name] = para
        else:
            need += para
    named = {n for _, pair in MACHINES for n in pair}
    ckb = k["RR_CACHE_KB"]
    if altp and set(altp) <= named:
        per = [(m, need + sum(altp.get(n, 0) for n in pair))
               for m, pair in MACHINES]
        for m, n in per:
            print("rrbudget:   cache, %-18s %6d (%.1f%%)"
                  % (m, n, 100.0 * n / (ckb * 1024)))
        need = max(n for _, n in per)
    else:
        need += sum(alt.values())
    print("rrbudget: module cache %d of %d bytes (%.1f%%) for one machine"
          % (need, ckb * 1024, 100.0 * need / (ckb * 1024)))
    if ckb > 64:
        bad.append("RR_CACHE_KB is %d: the cache is one segment, 64KB at "
                   "most (REGULUS-SPEC 7.4)" % ckb)
    if rows and need > ckb * 1024:
        bad.append("the module cache: one machine's modules are %d bytes, "
                   "over RR_CACHE_KB's %d - raise it (REGULUS-SPEC 7.4)"
                   % (need, ckb * 1024))
    print("rrbudget: launch claim %d KB (slots, shared segments and the "
          "%d KB module cache), plus the spine; ceiling 448 KB"
          % (kb + ckb, ckb))
    for line in bad:
        print("rrbudget: FAIL %s" % line, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
