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
  * the spine's image + bss passes RR_SPINE_MAX (16KB);
  * a module's abi differs from the spine's, its header is not a module's, or
    the file's length is not the image its header claims;
  * a module's listing shows a direct far call - a kernel cell: every kernel
    call is the spine's (REGULUS-SPEC 3);
  * THE MODULE CACHE cannot hold what a machine needs (REGULUS-SPEC 7.4).
    The spine's module directory (rr_mdir, found through the debug block's
    RRDB_MDIR) gives every module's class - PIN or KEEP, and whether it is
    one of its slot's ALTERNATES - and this tool then DOES WHAT THE DOOR
    DOES (rr_cfill, rr_croom, rr_cevict: the same first-fit over the cache
    rows in the directory's order, the same eviction and closing up) for
    every MACHINE - the pairs of alternates the door picks together
    (MACHINES below: VIDC only with the CGA's renderer, VIDH with the
    Hercules ones, VP with the planar one). It fails when a
    PIN module is not held after the fill, when a KEEP module could not be
    brought in by a miss (every other KEEP image evicted), or when a cache
    row is over 64KB, the one segment it is; and it PRINTS A FORECAST when a
    KEEP module does not fit beside the rest, which is the day eviction and
    the return door start being exercised;
  * the launch claim and the spine pass CEILING_KB, what the game may claim
    on the machine the owner named (REGULUS-SPEC 2);
  * (a WARNING, not a failure) one machine's spare room in the cache is
    under CACHE_SPARE_KB: headroom for the modules still to come.
  * THE ART (--art, REGULUS-SPEC 13.5) is not the file tools/rrface.py
    writes, or does not fit TABLES with the loader's room: it is read there
    by op_into, and the segment is its read buffer.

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
SLOT_NAMES = ("V", "W1", "W2", "M1", "S", "X1", "X2", "M2", "M3")
SEG_NAMES = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
# What the game may claim (REGULUS-SPEC 2): MEASURED on the machine the owner
# named - 640KB, kern_big, SOUND.DRV (no Sound Blaster buffers), HDD.DRV,
# ETHER.DRV and JOYSTICK.DRV loaded (QEMU, 2026-12-06): an arena of 544KB,
# 40.5KB of drivers, so 504KB free once the kernel's purgeable caches are
# shed and 472.5KB with its 31.5KB directory read-ahead kept. The ceiling is
# that 504 less the read-ahead whole (32) and a margin of 32 for what the
# measurement did not have (a mounted hard disk volume's FAT window, a
# Sound Blaster's buffers). The launch claim and the spine over it fail the
# build.
CEILING_KB = 440
# Room one machine's cache should keep for the modules still to come: a
# warning under it (the per-adapter video split, portraits, NAV's growth,
# the system generator). 24KB since RR_ABI 17 (the owner, 2026-12-06: the
# rows are sized so that every machine keeps it).
CACHE_SPARE_KB = 24
# THE MACHINES: the alternates the door picks TOGETHER (regulus.asm rr_fly;
# REGULUS-SPEC 7.4's table), by RRM_* name. The cache is simulated for these
# and not for every product of the slots' alternates, which would pair what
# no machine loads (VIDC with a Hercules renderer) and gate the build on it.
# An alternate no machine here names is still simulated, with every
# alternate of the other slots - safe, and a prompt to add its machine.
MACHINES = (("lone Hercules", ("RRM_VID", "RRM_R3DH")),
            ("Hercules + colour", ("RRM_VID", "RRM_R3D")),
            ("CGA", ("RRM_VIDC", "RRM_R3DC")),
            ("VGA, EGA", ("RRM_VP", "RRM_R3DP")))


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


def mdir(b, k):
    """The spine's module directory: [(id, slot, part row, class)]."""
    off = k["RR_DBG_OFF"]
    at, = struct.unpack_from("<H", b, off + k["RRDB_MDIR"])
    n = b[off + k["RRDB_NMOD"]]
    return [tuple(b[at + 4 * i:at + 4 * i + 4]) for i in range(n)]


class Cache(object):
    """The module cache as the spine runs it (regulus.asm rr_cfill, rr_croom,
    rr_cevict, rr_cdrop): rows that fill upward, first fit, and a KEEP image
    evicted least recently loaded first, its row closed up over it."""

    def __init__(self, caps):
        self.caps = list(caps)              # paragraphs a row
        self.rows = [[] for _ in caps]      # [id, paras, stamp, keep]
        self.clock = 0
        self.evicted = 0

    def top(self, r):
        return sum(e[1] for e in self.rows[r])

    def held(self, mid):
        return any(e[0] == mid for row in self.rows for e in row)

    def evict(self, but):
        best = None
        for r, row in enumerate(self.rows):
            for e in row:
                if e[3] and e[0] != but and (best is None
                                             or e[2] <= best[1][2]):
                    best = (r, e)
        if best is None:
            return False
        self.rows[best[0]].remove(best[1])  # (closed up: a row is a list)
        self.evicted += 1
        return True

    def store(self, mid, paras, keep, may_evict):
        while True:
            for r, cap in enumerate(self.caps):
                if cap - self.top(r) >= paras:
                    self.clock += 1
                    self.rows[r].append([mid, paras, self.clock, keep])
                    return True
            if not (may_evict and self.evict(mid)):
                return False

    def fill(self, mods, want=None):
        """rr_cfill: `mods` is this machine's directory rows in order,
        (id, paras, keep). -> the ids not held afterwards."""
        for mid, paras, keep in mods:
            if not self.held(mid):
                self.store(mid, paras, keep, not keep or mid == want)
        return [m[0] for m in mods if not self.held(m[0])]


def cache_check(k, dirs, images, names):
    """-> (lines to print, failures). `images`: {id: image bytes} of the
    modules handed to this run; `names`: {id: name}."""
    import itertools
    out, bad = [], []
    caps = [k["RR_CACHE%d_KB" % r] * 64 for r in range(k["RR_NCROW"])]
    for r, c in enumerate(caps):
        if c > 64 * 64:
            bad.append("RR_CACHE%d_KB is %d: a cache row is one segment, "
                       "64KB at most (REGULUS-SPEC 7.4)" % (r, c // 64))
    rows = [(mid, slot, cls) for mid, slot, _row, cls in dirs
            if mid in images]
    if not rows:
        return out, bad
    alts = {}
    for mid, slot, cls in rows:
        if cls & k["RRMC_ALT"]:
            alts.setdefault(slot, []).append(mid)
    slots = sorted(alts)
    worst_spare = None
    out.append("rrbudget: module cache: %d rows, %s KB; by machine (one "
               "alternate a slot):" % (len(caps), " + ".join(
                   str(c // 64) for c in caps)))
    known = [(label, frozenset(k[n] for n in pair)) for label, pair in MACHINES]
    named = frozenset().union(*[ids for _label, ids in known])
    picks = []
    for pick in itertools.product(*[alts[s] for s in slots]):
        label = [lb for lb, ids in known if ids == frozenset(pick)]
        if label:
            picks.append((pick, label[0] + ": "))
        elif not set(pick) <= named:
            picks.append((pick, "(no machine names it) "))
    for pick, label in picks:
        mine = [(mid, (images[mid] + 15) // 16, bool(cls & k["RRMC_KEEP"]))
                for mid, slot, cls in rows
                if not cls & k["RRMC_ALT"] or mid in pick]
        tag = label + (" + ".join(names[m] for m in pick)
                       or "(no alternates)")
        c = Cache(caps)
        out_ids = c.fill(mine)
        used = [c.top(r) * 16 for r in range(len(caps))]
        free = [caps[r] * 16 - used[r] for r in range(len(caps))]
        spare = sum(free)
        worst_spare = spare if worst_spare is None else min(worst_spare,
                                                            spare)
        out.append("rrbudget:   %-33s %s = %6d of %d (%.1f%%), spare %d, "
                   "largest image that still fits %d"
                   % (tag, " + ".join("%5d" % u for u in used), sum(used),
                      sum(caps) * 16, 100.0 * sum(used) / (sum(caps) * 16),
                      spare, max(free)))
        for mid, paras, keep in mine:
            if mid in out_ids and not keep:
                bad.append("the module cache: on %s the PIN module %s (%d "
                           "bytes) is not held after the door's fill - raise "
                           "a cache row (REGULUS-SPEC 7.4)"
                           % (tag, names[mid], paras * 16))
        for mid in out_ids:
            if any(m[0] == mid and m[2] for m in mine):
                out.append("rrbudget:   FORECAST on %s: the KEEP module %s "
                           "does not fit beside the rest - a load of it is a "
                           "MISS, an eviction and a return door"
                           % (tag, names[mid]))
        # a miss must always be answerable: every KEEP module, wanted alone
        for mid, paras, keep in mine:
            if not keep:
                continue
            c2 = Cache(caps)
            c2.fill(mine)
            if not c2.held(mid):
                c2.fill(mine, want=mid)
            if not c2.held(mid):
                bad.append("the module cache: on %s the KEEP module %s (%d "
                           "bytes) cannot be brought in even with every "
                           "other KEEP image evicted - raise a cache row "
                           "(REGULUS-SPEC 7.4)" % (tag, names[mid],
                                                   paras * 16))
    if worst_spare is not None and worst_spare < CACHE_SPARE_KB * 1024:
        out.append("rrbudget:   WARNING: the tightest machine has %d bytes "
                   "of cache to spare, under the %d KB kept for the modules "
                   "still to come" % (worst_spare, CACHE_SPARE_KB))
    return out, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spine", help="build/regulus.bin")
    ap.add_argument("--art", help="the ART part (tools/rrface.py --art)")
    ap.add_argument("--props", help="the PROPS part (tools/rrmodel.py props)")
    ap.add_argument("modules", nargs="*", help="module binaries")
    a = ap.parse_args()
    k = equs()
    rows, bad = [], []
    dirs = []
    if a.spine:
        r, b = spine(a.spine, k)
        bad += b
        if r:
            rows.append(r)
            dirs = mdir(open(a.spine, "rb").read(), k)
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
    images = {int(mid, 16): image for name, mid, slot, image, bss, used, cap,
              pct in rows if name != "spine"}
    names = {int(mid, 16): name for name, mid, slot, image, bss, used, cap,
             pct in rows if name != "spine"}
    if dirs:
        for mid in images:
            if mid not in [d[0] for d in dirs]:
                bad.append("%s: id 0x%02X is in no row of the spine's module "
                           "directory (rr_mdir)" % (names[mid], mid))
        lines, b = cache_check(k, dirs, images, names)
        for line in lines:
            print(line)
        bad += b
    if a.art:
        art = open(a.art, "rb").read()
        cap = k["RR_TABLES_KB"] * 1024
        print("rrbudget: the ART %d bytes, into TABLES' %d with the "
              "loader's %d" % (len(art), cap, k["RR_LOAD_ROOM"]))
        if art[:4] != b"RRA\x01" or len(art) < 6 or struct.unpack_from(
                "<H", art, k["RRA_SIZE"])[0] != len(art):
            bad.append("%s: not the ART (no 'RRA', 1, or RRA_SIZE is not "
                       "its length)" % a.art)
        if len(art) + k["RR_LOAD_ROOM"] > cap:
            bad.append("the ART: %d bytes leaves the loader less than %d of "
                       "TABLES (the segment is its read buffer; "
                       "REGULUS-SPEC 13.5)" % (len(art), k["RR_LOAD_ROOM"]))
    if a.props:
        pr = open(a.props, "rb").read()
        cap = k["RRP_KB"] * 1024
        n = pr[k["RRP_COUNT"]] if len(pr) > 8 else 0
        big = max((struct.unpack_from("<H", pr, k["RRP_DIR"] + k["RRPD_SIZE"] * i
                                      + k["RRPD_LEN"])[0] for i in range(n)), default=0)
        print("rrbudget: the PROPS %d bytes (%d props, the largest %d of the "
              "guest slot's %d), into MODELS' %d at %d with the loader's %d"
              % (len(pr), n, big, k["RRP_GUEST"], cap, k["RRP_OFF"], k["RR_LOAD_ROOM"]))
        if pr[:4] != b"RRP\x01" or len(pr) < 8 or struct.unpack_from(
                "<H", pr, k["RRP_SIZE"])[0] != len(pr) or pr[k["RRP_ID0"]] != k["RRP_FIRST"]:
            bad.append("%s: not the PROPS (no 'RRP', 1, RRP_SIZE is not its "
                       "length, or the first id is not RRP_FIRST)" % a.props)
        if len(pr) + k["RR_LOAD_ROOM"] > cap:
            bad.append("the PROPS: %d bytes leaves the loader less than %d of "
                       "MODELS' %d above RRP_OFF (REGULUS-SPEC 11.6)"
                       % (len(pr), k["RR_LOAD_ROOM"], cap))
        if big > k["RRP_GUEST"]:
            bad.append("the PROPS: a %d-byte model, over R3D's %d-byte guest "
                       "slot" % (big, k["RRP_GUEST"]))
        if k["RRP_OFF"] + cap != k["RR_MODELS_KB"] * 1024:
            bad.append("RRP_OFF + RRP_KB is not MODELS' end")
    kb = sum(k["RRS_%s_KB" % s] for s in SLOT_NAMES) + sum(
        k["RR_%s_KB" % s] for s in SEG_NAMES)
    ckb = sum(k["RR_CACHE%d_KB" % r] for r in range(k["RR_NCROW"]))
    print("rrbudget: launch claim %d KB (%d of slots and shared segments, "
          "%d of module cache), plus the spine; ceiling %d KB"
          % (kb + ckb, kb, ckb, CEILING_KB))
    if kb + ckb + k["RR_SPINE_MAX"] // 1024 > CEILING_KB:
        bad.append("the launch claim and the spine are %d KB, over the %d "
                   "KB the game may claim (REGULUS-SPEC 2)"
                   % (kb + ckb + k["RR_SPINE_MAX"] // 1024, CEILING_KB))
    for line in bad:
        print("rrbudget: FAIL %s" % line, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
