#!/usr/bin/env python3
"""t_regulus_podlist - Regulus Run's SYSTEM'S PODS as SCR keeps them (RR_ABI
104, REGULUS-SPEC 19.10.5): the assembled module's nv_plist (build's
rrscr.bin, apps/regulus/rrpod.inc) on an 8086 emulated by unicorn (host
only), against rrship.pods_sync - random lists (0 to 6 entries, IN or OUT,
of HERE or another POI, ejects' groups and kills' tiers), the area's two
things (a pod an entry names, a pod none does, a debris field, empty), the
loot records an eject's group holds, and HERE a POI or open space: the RUN
block's saved part after it (the list, the loot records' HERE) and the
link's RRSL_PODB (the pod put back) must be the reference's, byte for byte.
Then the life of one pod: ejected at a station, the area left (OUT), the
area found again (put back, IN, its group HERE), picked up (dropped from the
list); a seventh pod drops the oldest. Red arm: step 1's count cut to one
entry must part from the reference.
"""
import os
import random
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
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_SP, UC_X86_REG_SS, UC_X86_REG_FLAGS)
except ImportError:
    print("t_regulus_podlist: SKIP (no unicorn)")
    sys.exit(0)

BIN, LST = os.path.join(ROOT, "build", "rrscr.bin"), os.path.join(ROOT, "build", "rrscr.lst")
GEN = os.path.join(ROOT, "build", "rrgen")
SEG, STATE, SCENE, STK = 0x1000, 0x3000, 0x5000, 0x9000
FAILS = []


def equs(*files):
    q = {}
    for f in files:
        for ln in open(f, errors="replace"):
            m = re.match(r"^\s*(\w+)\s+equ\s+(0x[0-9A-Fa-f]+|\d+)\b", ln)
            if m:
                q.setdefault(m.group(1), int(m.group(2), 0))
    return q


import rrprobe                                              # noqa: E402
Q = dict(rrprobe.K)
Q.update(equs(os.path.join(GEN, "rrsimeq.inc"), os.path.join(GEN, "rrnav.inc")))


def label(name):
    L = open(LST, errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)%s:" % re.escape(name), ln):
            for l2 in L[i:]:
                m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if m:
                    return int(m.group(1), 16)
    raise KeyError(name)


def ctx_at():
    for ln in open(LST, errors="replace"):
        m = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{4})\]", ln)
        if m and "[rr_ctx + RRC_SCENE]" in ln:
            v = m.group(1)
            return int(v[2:] + v[:2], 16) - 2
    raise KeyError("rr_ctx")


def thing(tkind, tloot=0, tseed=0, tsrc=0):
    t = bytearray(Q["FST_SIZE"])
    t[Q["FST_tkind"]], t[Q["FST_tloot"]], t[Q["FST_tsrc"]] = tkind, tloot, tsrc
    struct.pack_into("<H", t, Q["FST_tseed"], tseed)
    return bytes(t)


def run(img, at, run_part, here, things):
    """nv_plist with STATE holding the RUN block's saved part, NAV's HERE and
    the two things -> (the run part after, RRSL_PODB's four bytes, CF)."""
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(SEG << 4, img)
    uc.mem_write((SEG << 4) + ctx_at(), struct.pack("<HH", STATE, SCENE))
    st = STATE << 4
    uc.mem_write(st + Q["RRST_RUN"], run_part)
    uc.mem_write(st + Q["RRST_NAV"] + Q["NVB_HERE"], bytes([here]))
    uc.mem_write(st + Q["FS_thing"], b"".join(things))
    uc.mem_write((STK << 4) + 0xFFFE - 2, struct.pack("<H", 0xFFF0))
    for r, v in ((UC_X86_REG_CS, SEG), (UC_X86_REG_DS, SEG), (UC_X86_REG_ES, STATE),
                 (UC_X86_REG_SS, STK), (UC_X86_REG_SP, 0xFFFE - 2)):
        uc.reg_write(r, v)
    uc.emu_start((SEG << 4) + at, (SEG << 4) + 0xFFF0, count=500000)
    out = bytes(uc.mem_read(st + Q["RRST_RUN"], len(run_part)))
    pb = bytes(uc.mem_read((SCENE << 4) + Q["RRSL"] + Q["RRSL_PODB"], 4))
    return out, pb, uc.reg_read(UC_X86_REG_FLAGS) & 1


def ref(run_part, here, things):
    """rrship.pods_sync for these things -> (the run part, RRSL_PODB, CF)."""
    pods = [(t[Q["FST_tloot"]], struct.unpack_from("<H", t, Q["FST_tseed"])[0], t[Q["FST_tsrc"]])
            for t in things if t[Q["FST_tkind"]] == S.TK_POD]
    empty = any(t[Q["FST_tkind"]] == 0 for t in things)
    out, req = R.pods_sync(run_part, here, pods, empty)
    pb = bytes(4) if req is None else struct.pack("<BHB", req[0], req[1], req[2])
    return out, pb, int(req is not None)


def a_run():
    _, run_, _ = R.new_run(0, 0, 0x2A17)
    return bytes(run_[:R.RUN_SAVED])


def rnd_case(rnd, base):
    b = bytearray(base)
    here = rnd.choice([0, 1, 3, 3, 3, 7, 15, 0xFF])
    ids = []
    for _ in range(rnd.randrange(R.POD_LIST_N + 1)):
        if rnd.random() < 0.5:
            ids.append((rnd.randrange(1, 4), 0, 0))
        else:
            ids.append((R.LOOT_KILL | rnd.randrange(8), rnd.choice([0x1234, 0xBEEF, rnd.randrange(65536)]),
                        rnd.choice([0, 1, 2, 30, 48])))
    ents = [(t, rnd.choice([here & 15, here & 15, 1, 5]), rnd.random() < 0.5, src, sd)
            for t, sd, src in ids]
    b = bytearray(R._pods_put(bytes(b), ents))
    lo = R.run3_at("run_loot")
    for k in range(R.LOOT_N):
        if rnd.random() < 0.4:
            fl = rnd.choice([R.LF_LIVE | R.LF_POD, R.LF_LIVE | R.LF_POD | R.LF_HERE, R.LF_LIVE, 0])
            b[lo + 4 * k:lo + 4 * k + 4] = bytes((0, R.I_ORE, 3, fl | rnd.randrange(1, 4) << R.LF_GSH))
    things = []
    for _ in range(S.TH_N):
        c = rnd.random()
        if c < 0.3 and ids:
            t, sd, src = rnd.choice(ids)
            things.append(thing(S.TK_POD, t, sd, src))
        elif c < 0.5:
            things.append(thing(S.TK_POD, rnd.randrange(1, 4)) if rnd.random() < 0.5
                          else thing(S.TK_POD, R.LOOT_KILL | 2, rnd.randrange(65536), 31))
        elif c < 0.6:
            things.append(thing(S.TK_FIELD, 0xFF, 0x55AA, 1))
        else:
            things.append(thing(0))
    return bytes(b), here, things


def sweep(img, at, n=3000, seed=7):
    rnd = random.Random(seed)
    base = a_run()
    bad = []
    for _ in range(n):
        run_, here, things = rnd_case(rnd, base)
        want = ref(run_, here, things)
        got = run(img, at, run_, here, things)
        if got != want:
            bad.append((here, R.pods_list(run_), [t.hex() for t in things],
                        R.pods_list(got[0]), R.pods_list(want[0]), got[1:], want[1:]))
    return bad, n


def life(img, at):
    """One eject's pod through the list's whole life."""
    b = bytearray(a_run())
    lo = R.run3_at("run_loot")
    b[lo:lo + 4] = bytes((0, R.I_ORE, 5, R.LF_LIVE | R.LF_POD | R.LF_HERE | 1 << R.LF_GSH))
    pod = thing(S.TK_POD, 1)
    run_, pb, cf = run(img, at, bytes(b), 2, [pod, thing(0)])      # ejected at POI 2
    if R.pods_list(run_) != [(1, 2, True, 0, 0)] or cf:
        FAILS.append("an eject's pod at POI 2 is not listed IN: %r" % R.pods_list(run_))
    run_, pb, cf = run(img, at, run_, 0xFF, [thing(0), thing(0)])   # a jump: gone
    if R.pods_list(run_) != [(1, 2, False, 0, 0)] or cf:
        FAILS.append("the area left: the entry is not OUT: %r" % R.pods_list(run_))
    run_ = bytearray(run_)
    run_[lo + 3] &= ~R.LF_HERE & 0xFF                               # (here_sweep's)
    run_, pb, cf = run(img, at, bytes(run_), 2, [thing(0), thing(0)])   # back at POI 2
    if not cf or pb != bytes((1, 0, 0, 0)) or R.pods_list(run_) != [(1, 2, True, 0, 0)] \
            or not run_[lo + 3] & R.LF_HERE:
        FAILS.append("back at POI 2: the pod is not put back (CF %d, RRSL_PODB %s, %r, HERE %d)"
                     % (cf, pb.hex(), R.pods_list(run_), run_[lo + 3] & R.LF_HERE))
    run2, _, cf = run(img, at, run_, 2, [pod, thing(0)])            # it stands
    if run2 != run_ or cf:
        FAILS.append("the pod standing again: the list moved: %r" % R.pods_list(run2))
    run3, _, cf = run(img, at, run_, 2, [thing(0), thing(0)])       # picked up
    if R.pods_list(run3) or cf:
        FAILS.append("the pod picked up: still listed: %r" % R.pods_list(run3))
    full = bytes(a_run())
    for k in range(R.POD_LIST_N + 1):                               # seven: the oldest dropped
        full = run(img, at, full, k % 3, [thing(S.TK_POD, R.LOOT_KILL, 0x100 + k, 30), thing(0)])[0]
        full = run(img, at, full, 0xFF, [thing(0), thing(0)])[0]
    got = [e[4] for e in R.pods_list(full)]
    if got != [0x100 + k for k in range(1, R.POD_LIST_N + 1)]:
        FAILS.append("seven pods: want the first dropped, got seeds %r" % [hex(g) for g in got])


def sref(run_part, things):
    """rrship.here_sweep for these things -> the run part."""
    return R.here_sweep(run_part, {t[Q["FST_tloot"]] for t in things if t[Q["FST_tkind"]] == S.TK_POD})


def ssweep(img, at, n=3000, seed=11):
    """nv_psweep against rrship.here_sweep (Q111: a record whose pod neither
    stands nor is listed is FREED)."""
    rnd = random.Random(seed)
    base = a_run()
    bad = []
    freed = kept = 0
    for _ in range(n):
        run_, here, things = rnd_case(rnd, base)
        want = sref(run_, things)
        got = run(img, at, run_, here, things)[0]
        if got != want:
            bad.append((R.pods_list(run_), [t.hex() for t in things], got.hex(), want.hex()))
        lo = R.run3_at("run_loot")
        for k in range(R.LOOT_N):
            if run_[lo + 4 * k + 3] & R.LF_LIVE and not want[lo + 4 * k + 3]:
                freed += 1
            elif want[lo + 4 * k + 3] & R.LF_LIVE:
                kept += 1
    return bad, n, freed, kept


def gone(img, at, pl):
    """Q111 through nv_plist then nv_psweep: an eject's pod whose entry goes -
    the seventh pod, a lane - takes its loot records with it."""
    lo = R.run3_at("run_loot")
    b = bytearray(a_run())
    b[lo:lo + 4] = bytes((0, R.I_ORE, 5, R.LF_LIVE | R.LF_POD | R.LF_HERE | 1 << R.LF_GSH))
    run_ = run(img, pl, bytes(b), 2, [thing(S.TK_POD, 1), thing(0)])[0]
    run_ = run(img, at, run_, 2, [thing(S.TK_POD, 1), thing(0)])[0]
    if run_[lo + 3] != R.LF_LIVE | R.LF_POD | R.LF_HERE | 1 << R.LF_GSH:
        FAILS.append("Q111: a standing pod's record changed: %02x" % run_[lo + 3])
    left = run(img, pl, run_, 0xFF, [thing(0), thing(0)])[0]
    left = run(img, at, left, 0xFF, [thing(0), thing(0)])[0]
    if left[lo + 3] != R.LF_LIVE | R.LF_POD | 1 << R.LF_GSH:
        FAILS.append("Q111: a listed pod's record not kept (HERE off): %02x" % left[lo + 3])
    lane = R.pods_clear(left)
    lane = run(img, at, lane, 3, [thing(0), thing(0)])[0]
    if lane[lo:lo + 4] != bytes(4):
        FAILS.append("Q111: a lane's emptied list left the record LIVE: %s" % lane[lo:lo + 4].hex())
    full = left
    for k in range(R.POD_LIST_N):                                   # six more: the first dropped
        full = run(img, pl, full, 3 + k % 3, [thing(S.TK_POD, R.LOOT_KILL, 0x200 + k, 30), thing(0)])[0]
        full = run(img, at, full, 3 + k % 3, [thing(S.TK_POD, R.LOOT_KILL, 0x200 + k, 30), thing(0)])[0]
        if k < R.POD_LIST_N - 1 and full[lo:lo + 4] == bytes(4):
            FAILS.append("Q111: the record freed while its pod is still listed (pod %d)" % k)
    if 1 in [e[0] for e in R.pods_list(full)] or full[lo:lo + 4] != bytes(4):
        FAILS.append("Q111: the seventh pod dropped the eject's entry but not its record: %s %r"
                     % (full[lo:lo + 4].hex(), R.pods_list(full)))
    opn = run(img, at, bytes(b), 0xFF, [thing(0), thing(0)])[0]     # open space, left
    if opn[lo:lo + 4] != bytes(4):
        FAILS.append("Q111: an open-space pod's record outlived the area: %s" % opn[lo:lo + 4].hex())


def main():
    if not os.path.exists(BIN):
        print("t_regulus_podlist: SKIP (no build/rrscr.bin)")
        return
    img = bytearray(open(BIN, "rb").read())
    at = label("nv_plist")
    bad, n = sweep(bytes(img), at)
    if bad:
        FAILS.append("SCR's nv_plist differs from rrship.pods_sync: %d of %d, the first %r"
                     % (len(bad), n, bad[:2]))
    life(bytes(img), at)
    red = bytearray(img)        # step 1's `mov cx, RRPOD_N` -> 1
    hit = 0
    lst = open(LST, errors="replace").read().split("\n")
    for ln in lst:
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)\s+(<\d+>)?\s*mov cx, RRPOD_N\s*$", ln)
        if m:
            off = int(m.group(1), 16)
            red[off + 1:off + 3] = b"\x01\x00"
            hit += 1
    if hit != 1 or not sweep(bytes(red), at, 400, 3)[0]:
        FAILS.append("red arm: step 1 cut to one entry must part from the reference (%d found)" % hit)
    sw = label("nv_psweep")
    sbad, sn, freed, kept = ssweep(bytes(img), sw)
    if sbad:
        FAILS.append("SCR's nv_psweep differs from rrship.here_sweep: %d of %d, the first %r"
                     % (len(sbad), sn, sbad[:1]))
    if not freed or not kept:
        FAILS.append("the sweep's cases free %d records and keep %d: both must happen" % (freed, kept))
    gone(bytes(img), sw, at)
    red = bytearray(img)        # Q111's free -> HERE cleared only (the old rule)
    hit = 0
    for i, ln in enumerate(lst):
        if "(listed nowhere: no pod to see, freed)" in ln:
            off = int(re.match(r"\s*\d+ ([0-9A-F]{8}) ", ln).group(1), 16)
            h = next(int(re.match(r"\s*\d+ ([0-9A-F]{8}) ", l2).group(1), 16)
                     for l2 in lst[i + 1:] if "~RRLF_HERE" in l2)
            red[off:off + 2] = bytes((0xEB, h - off - 2))  # jmp short over the free, onto .h
            hit += 1
    if hit != 1 or not ssweep(bytes(red), sw, 400, 5)[0]:
        FAILS.append("red arm: nv_psweep without Q111's free must part from the reference (%d found)" % hit)
    for f in FAILS:
        print("t_regulus_podlist: FAIL " + f)
    if FAILS:
        sys.exit(1)
    print("t_regulus_podlist: ok - %d random cases, one pod's life, the oldest dropped, a red arm;"
          " nv_psweep %d cases (%d records freed, %d kept), Q111's ways out, a red arm"
          % (n, sn, freed, kept))


if __name__ == "__main__":
    main()
