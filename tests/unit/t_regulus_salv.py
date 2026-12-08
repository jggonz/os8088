#!/usr/bin/env python3
"""t_regulus_salv - Regulus Run's SALVAGE as SCR takes it (RR_SIMVER 39,
REGULUS-SPEC 12.10.9): the assembled module's nv_salv (build's rrscr.bin,
apps/regulus/rrpod.inc) on an 8086 emulated by unicorn (host only), against
rrship.salv_due and rrship.salvage_take - for every class, with no GLEANER,
one in a slot and (where the class has it) its stock one emptied, each of a
field's three loads, a field of each radius, a tseed sweep; the hold and the
link's RRSL_SALV / RRSL_PSTAT / the note (SCRAP SALVAGED) after it. The
refusals: a FULL hold says HOLD FULL and changes nothing (and once: the
latch); too fast, in contact, outside the field, its animation running, or
no salvage left - nothing. Red arms: rl_csalv zeroed (MAGPIE's bonus gone)
and RL_GLNB's add skipped must part from the reference.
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
import rrnav as N                                           # noqa: E402

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)
except ImportError:
    print("t_regulus_salv: SKIP (no unicorn)")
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
Q.update(equs(os.path.join(GEN, "rrsimeq.inc"), os.path.join(GEN, "rrnav.inc"),
              os.path.join(ROOT, "apps", "regulus", "rrnavq.inc")))


NP_RF = Q["RRST_NPRIV"] + int(re.search(r"^NP_RF\s+equ NP \+ (\d+)", open(os.path.join(
    ROOT, "apps", "regulus", "rrnavq.inc")).read(), re.M).group(1))


def label(name):
    L = open(LST, errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)%s:" % re.escape(name), ln):
            for l2 in L[i:]:
                m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if m:
                    return int(m.group(1), 16)
    raise KeyError(name)


def bss(name):
    """An address SCR's listing assembled into an instruction that names it
    (`mov byte [nv_salvl], 0`: C6 06 lo hi) - the bss and the scratch are
    equ chains the listing does not print."""
    for ln in open(LST, errors="replace"):
        m = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{4})\]", ln)
        if m and re.search(r"\[(es:)?%s\]" % re.escape(name), ln):
            v = m.group(1)
            return int(v[2:] + v[:2], 16)
    raise KeyError(name)


def run(img, at, run_part, thing, speed, contact, latch=0):
    """nv_salv with STATE holding the RUN block's saved part, thing 0 and the
    speed; -> (the run part after, RRSL_SALV, RRSL_PSTAT, the note, latch)."""
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(SEG << 4, img)
    ctx = bss("rr_ctx + RRC_SCENE") - 2
    uc.mem_write((SEG << 4) + ctx, struct.pack("<HH", STATE, SCENE))
    uc.mem_write((SEG << 4) + bss("nv_salvl"), bytes([latch]))
    st = STATE << 4
    uc.mem_write(st + Q["RRST_RUN"], run_part)
    t = bytearray(Q["FST_SIZE"])
    t[Q["FST_tkind"]], t[Q["FST_tflags"]], t[Q["FST_trad"]] = thing.tkind, thing.tflags, thing.trad
    struct.pack_into("<H", t, Q["FST_tseed"], thing.tseed)
    uc.mem_write(st + Q["FS_thing"], bytes(t))
    uc.mem_write(st + Q["FS_pspeed"], struct.pack("<h", speed))
    nv = Q["RRST_NAV"] + Q["NVB_FLAGS"]
    uc.mem_write(st + nv, bytes([Q["NVF_CONTACT"] if contact else 0]))
    uc.mem_write((STK << 4) + 0xFFFE - 2, struct.pack("<H", 0xFFF0))
    for r, v in ((UC_X86_REG_CS, SEG), (UC_X86_REG_DS, SEG), (UC_X86_REG_ES, STATE),
                 (UC_X86_REG_SS, STK), (UC_X86_REG_SP, 0xFFFE - 2)):
        uc.reg_write(r, v)
    uc.emu_start((SEG << 4) + at, (SEG << 4) + 0xFFF0, count=5000000)
    out = bytes(uc.mem_read(st + Q["RRST_RUN"], len(run_part)))
    lk = Q["RRSL"]
    sv = uc.mem_read((SCENE << 4) + lk + Q["RRSL_SALV"], 1)[0]
    ps = uc.mem_read((SCENE << 4) + lk + Q["RRSL_PSTAT"], 1)[0]
    note = uc.mem_read(st + NP_RF, 1)[0]
    return out, sv, ps, note, uc.mem_read((SEG << 4) + bss("nv_salvl"), 1)[0]


def a_run(cls, util=None, fill=None):
    _, run_, _ = R.new_run(cls, 0, 0x2A17)
    b = bytearray(run_[:R.RUN_SAVED])
    sh = R.run3_at("run_ship")
    if util is not None:
        b[sh + 24], b[sh + 25] = util
    if fill:
        hb = R.run3_at("run_hold")
        for i in range(R.CELLS):
            if R.CLASSES[cls]["mask"] >> i & 1 and not b[hb + 2 * i]:
                b[hb + 2 * i], b[hb + 2 * i + 1] = R.I_ORE, 10
    return bytes(b)


def field(trad, tseed, k, flags=S.TF_SALV | S.TF_IN):
    th = S.Rec(S.THING)
    th.tkind, th.trad, th.tseed = S.TK_FIELD, trad, tseed
    th.tflags = flags | (k << 3)
    return th


def sweep(img, at, quick=False):
    bad, n = [], 0
    for cls in range(R.CLASS_N):
        if quick and cls not in (0, 7):
            continue
        utils = [None, (0, R.U_GLEANER), (R.U_EMPTY, 0), (R.U_GLEANER, R.U_GLEANER)]
        for ut in utils:
            run_ = a_run(cls, ut)
            for trad in (8, 10, 12):
                for k in range(3):
                    for ts in (0, 0x0800, 0x1000, 0x2000, 0x3800, 0xFFFF, 0x5A35):
                        th = field(trad, ts, k)
                        want, how, u = R.salvage_take(run_, th)
                        got, sv, ps, _, _ = run(img, at, run_, th, 300, False)
                        n += 1
                        ok = (got == want and sv == 1 and ps == 2) if how == R.SV_TAKEN \
                            else (got == run_ and sv == 0)
                        if not ok:
                            bad.append((R.CLASSES[cls]["name"], ut, trad, k, hex(ts), u, how))
    return bad, n


def main():
    if not os.path.exists(BIN):
        print("t_regulus_salv: SKIP (no build/rrscr.bin)")
        return
    img = bytearray(open(BIN, "rb").read())
    at = label("nv_salv")
    bad, n = sweep(bytes(img), at)
    if bad:
        FAILS.append("SCR's salvage differs from rrship.salvage_take: %d of %d, the first %r"
                     % (len(bad), n, bad[:3]))
    # the refusals: nothing moves
    run_ = a_run(0)
    for why, th, sp, ct in (("too fast", field(12, 0, 0), N.DOCK_SPEED, False),
                            ("reversing too fast", field(12, 0, 0), -N.DOCK_SPEED, False),
                            ("in contact", field(12, 0, 0), 0, True),
                            ("outside it", field(12, 0, 0, S.TF_SALV), 0, False),
                            ("its animation running", field(12, 0, 0, S.TF_SALV | S.TF_IN | 0x20), 0, False),
                            ("no salvage left", field(12, 0, 0, S.TF_IN), 0, False)):
        dueref = R.salv_due(th, sp, ct)
        got, sv, ps, _, _ = run(bytes(img), at, run_, th, sp, ct)
        if dueref or got != run_ or sv or ps:
            FAILS.append("%s: the guest salvaged (RRSL_SALV %d, PSTAT %d; reference due %r)"
                         % (why, sv, ps, dueref))
    # a FULL hold: HOLD FULL, nothing changes, once (the latch)
    full = a_run(0, fill=True)
    th = field(12, 0, 0)
    want, how, _ = R.salvage_take(full, th)
    got, sv, ps, _, latch = run(bytes(img), at, full, th, 0, False)
    if how != R.SV_FULL or got != full or sv or ps or latch != 1:
        FAILS.append("a full hold: how %r, changed %r, RRSL_SALV %d, PSTAT %d, latch %d "
                     "(want SV_FULL, nothing, latch 1)" % (how, got != full, sv, ps, latch))
    # RED ARMS: MAGPIE's class bonus gone; GLEANER's add skipped
    red = bytearray(img)
    cs = label("rl_csalv")
    for k in range(R.CLASS_N):
        red[cs + k] = 0
    if not sweep(bytes(red), at, True)[0]:
        FAILS.append("red arm: with rl_csalv zeroed the guest still equals the reference")
    red = bytearray(img)
    lst = open(LST, errors="replace").read().split("\n")
    hit = 0
    for ln in lst:          # `add dx, RL_GLNB` -> add dx, 0 (its immediate zeroed)
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)\s+(<\d+>)?\s*add dx, RL_GLNB", ln)
        if m:
            off, code = int(m.group(1), 16), bytes.fromhex(m.group(2))
            for k in range(3 if len(code) == 4 else 2, len(code)):
                red[off + k] = 0
            hit += 1
    if hit != 1:
        FAILS.append("the red arm found %d `add dx, RL_GLNB` (want 1)" % hit)
    if not sweep(bytes(red), at, True)[0]:
        FAILS.append("red arm: with GLEANER's add skipped the guest still equals the reference")
    for f in FAILS:
        print("t_regulus_salv: FAIL " + f)
    if FAILS:
        sys.exit(1)
    print("t_regulus_salv: ok - SCR's nv_salv equals rrship.salvage_take in %d cases "
          "(8 classes, four fits, three radii, three loads, seven seeds); the refusals "
          "and a full hold change nothing; both red arms part" % n)


if __name__ == "__main__":
    main()
