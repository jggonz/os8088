#!/usr/bin/env python3
"""t_regulus_drop - Regulus Run's KILL POD DROP as SCR holds it (A5,
REGULUS-SPEC 19.10.3): the assembled module's nv_kcargo (build's
rrscr.bin, apps/regulus/rrpod.inc) equals rrship.kill_cargo - one thing the
dead ship carries at its tier's odds (its two weapons and, from the tier it
is fitted, its utility: 19.10.3.1), SCEPTRE at tier 5 up, CORONA and
LODESTONE at tier 5 up (19.10.3.3, RR_SIMVER 85), else the cargo -
for every hull row, every tier and a sweep of seeds, on an 8086 emulated by
unicorn (host only); the sweep must see a MANTLE dropped. Red arms:
rl_kdrop zeroed in the image, rl_kutil's tiers made 0FFh (the utility never
a candidate), the reference without the utility (rrship.UTIL_DROP), the
reference without the rares (RARE_RULE) and the guest's rare d doctored -
each must part; the sweep must see both rares, never under RARE_TIER.

And the POD SCAN's line (REGULUS-SPEC 17.12.3): nv_pline equals
rrship.pod_lines' text - '4 FOD  4T  100CR', the count, the label, the mass
and the value - for every item and every count up to its stack. Red arm:
rl_ival zeroed.

And THE DEBRIS FIELD's scan and the LOCAL scan's RANGE (17.12.5): nv_flive
equals rrship.field_lines (LOADS left, SCRAP to expect) for every class,
four utility fits, three radii, every loads-taken count and a seed sweep,
a field with no salvage left too (red arm: rl_csalv zeroed); nv_hrng equals
rrnav.here_range for a local object's range sweep and a body's su.

And WHAT A BREACH LOST (19.5.2): nv_brnote's text in the link's RRSL_LOSS
equals rrship.breach_note for every item and count, an empty section and
two sections in a frame. Red arm: rl_ilab blanked.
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


_UC = {}                # one Unicorn per image (the red arms' are a few)


def run(img, at, ax, bx, di=0, regs=False):
    # ONE INSTANCE PER IMAGE, reused: a fresh Uc for each of the sweeps' tens
    # of thousands of calls re-translated the routine every time, and that -
    # not the routine - was nearly all of the row's 6 CPU minutes. Each call
    # still starts from what a fresh instance had: SEG's whole 64KB written
    # (the image, then zeroes) and STK's whole 64KB zeroed, which is all a
    # near routine with DS = ES = SEG and SS = STK can reach
    img = bytes(img)
    uc = _UC.get(img)
    if uc is None:
        if len(_UC) > 8:
            _UC.clear()
        uc = _UC[img] = Uc(UC_ARCH_X86, UC_MODE_16)
        uc.mem_map(0, 0x100000)
    uc.mem_write(SEG << 4, img + bytes(0x10000 - len(img)))
    uc.mem_write(STK << 4, bytes(0x10000))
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
F_LOADS, F_SCRAP = (int(re.search(r"^RRT_F_%s equ (\d+)" % k, open(os.path.join(
    ROOT, "build", "rrgen", "rrtext.inc")).read(), re.M).group(1)) for k in ("LOADS", "SCRAP"))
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


STATE, STK2 = 0x3000, 0x9000
GEN = os.path.join(ROOT, "build", "rrgen")


def equs(*files):
    q = {}
    for f in files:
        for ln in open(f, errors="replace"):
            m = re.match(r"^\s*(\w+)\s+equ\s+(0x[0-9A-Fa-f]+|\d+)\b", ln)
            if m:
                q.setdefault(m.group(1), int(m.group(2), 0))
    return q


def bss(name):
    """An address SCR's listing assembled into an instruction naming it."""
    for ln in open(LST, errors="replace"):
        m = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{4})\]", ln)
        if m and re.search(r"\[(es:)?%s\]" % re.escape(name), ln):
            v = m.group(1)
            return int(v[2:] + v[:2], 16)
    raise KeyError(name)


def run_state(img, at, state, ds_poke=()):
    """A routine with STATE (rr_ctx's) = `state` (offset -> bytes), DI = OUT
    -> the bytes at OUT."""
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(SEG << 4, img)
    ctx = bss("rr_ctx + RRC_STATE")
    uc.mem_write((SEG << 4) + ctx, struct.pack("<H", STATE))
    for off, b in ds_poke:
        uc.mem_write((SEG << 4) + off, b)
    for off, b in state:
        uc.mem_write((STATE << 4) + off, b)
    uc.mem_write((STK2 << 4) + 0xFFFE - 2, struct.pack("<H", 0xFFF0))
    for r, v in ((UC_X86_REG_CS, SEG), (UC_X86_REG_DS, SEG), (UC_X86_REG_ES, STATE),
                 (UC_X86_REG_SS, STK2), (UC_X86_REG_SP, 0xFFFE - 2), (UC_X86_REG_DI, OUT)):
        uc.reg_write(r, v)
    uc.emu_start((SEG << 4) + at, (SEG << 4) + 0xFFF0, count=200000)
    return bytes(uc.mem_read((SEG << 4) + OUT, 32))


SCENE = 0x5000


def brnotes(img, at, Q):
    """nv_brnote (19.5.2) against rrship.breach_note for every bare item and
    count, an empty section and two sections in a frame: the text it leaves
    in SCENE's RRSL_LOSS -> the mismatches."""
    bad = []
    cases = [(2, 0, 0), (1, 0, 0)] + [(1, it, n) for it in range(1, R.ITEM_N) if R.ITEMS[it]
                                      for n in range(1, R.ITEMS[it]['stack'] + 1)]
    # (2026-12-14) a MISSION CRATE, I_MSN0 + slot, read as CRATE (nv_ibare):
    # its note said '1     LOST' with item 0's blank label; and the one id
    # between the crates and the armoury, which no item is
    cases += [(1, R.I_MSN0 + s, 1) for s in range(R.MSN_SLOTS)]
    for k, it, n in cases:
        uc = Uc(UC_ARCH_X86, UC_MODE_16)
        uc.mem_map(0, 0x100000)
        uc.mem_write(SEG << 4, img)
        uc.mem_write((SEG << 4) + bss("rr_ctx + RRC_SCENE"), struct.pack("<H", SCENE))
        uc.mem_write((SEG << 4) + bss("nv_brlost"), bytes([k]))
        uc.mem_write((SEG << 4) + bss("nv_brloss"), bytes([it, n]))
        uc.mem_write((STK2 << 4) + 0xFFFE - 2, struct.pack("<H", 0xFFF0))
        for r, v in ((UC_X86_REG_CS, SEG), (UC_X86_REG_DS, SEG), (UC_X86_REG_ES, STATE),
                     (UC_X86_REG_SS, STK2), (UC_X86_REG_SP, 0xFFFE - 2)):
            uc.reg_write(r, v)
        uc.emu_start((SEG << 4) + at, (SEG << 4) + 0xFFF0, count=20000)
        got = bytes(uc.mem_read((SCENE << 4) + Q["RRSL"] + Q["RRSL_LOSS"], 20))
        want = R.breach_note([(0, it, n)] * k).encode() + b"\0"
        if not got.startswith(want) or len(want) > 20:
            bad.append((k, it, n, got, want))
    return bad


def fields(img, at, Q, quick=False):
    """nv_flive against rrship.field_lines -> the mismatches."""
    bad = []
    for cls in range(R.CLASS_N):
        if quick and cls not in (0, 7):
            continue
        for ut in (None, (0, R.U_GLEANER), (R.U_EMPTY, 0), (R.U_GLEANER, R.U_GLEANER)):
            _, run_, _ = R.new_run(cls, 0, 0x2A17)
            b = bytearray(run_[:R.RUN_SAVED])
            if ut is not None:
                sh = R.run3_at("run_ship")
                b[sh + 24], b[sh + 25] = ut
            run_ = bytes(b)
            for trad in (8, 10, 12):
                for ts in (0, 0x0800, 0x1000, 0x4000, 0x7800, 0xFFFF, 0x5A35):
                    for k in range(4):
                        for salv in (S.TF_SALV, 0):
                            th = S.Rec(S.THING)
                            th.tkind, th.trad, th.tseed = S.TK_FIELD, trad, ts
                            th.tflags = salv | (k << 3)
                            t = bytearray(Q["FST_SIZE"])
                            t[Q["FST_tkind"]], t[Q["FST_tflags"]] = th.tkind, th.tflags
                            t[Q["FST_trad"]] = trad
                            struct.pack_into("<H", t, Q["FST_tseed"], ts)
                            out = run_state(img, at, [(Q["RRST_RUN"], run_), (Q["FS_thing"], bytes(t))],
                                            [(bss("nv_podi"), b"\0")])
                            ld, sc = R.field_lines(run_, th)
                            want = b"%c%s\0%c%s\0" % (F_LOADS, ld.encode(), F_SCRAP, sc.encode())
                            if not out.startswith(want):
                                bad.append((cls, ut, trad, hex(ts), k, salv, out[:len(want)], want))
    return bad


def sweep(img, at, civs=(0, R.LOOT_CIVIL)):
    """(22.15.8: a CIVIL kill's pod, tloot's LOOT_CIVIL, too)"""
    bad = []
    models = sorted(R._MODEL_ROW) + [7]             # (7: no hull's model - the cargo)
    for m in models:
        for tier in range(8):
            for civ in civs:
                if civ and m not in models[:2] + [7]:   # (the civil row is the
                    continue                            # cargo's: three hulls)
                for ts in list(range(0, 2048, 23)) + list(range(2048, 65536, 251)) \
                        + [31 << 5, (31 << 5) | 1024, 5 << 5, (2 << 10) | (1 << 5),
                           30 << 5, (30 << 5) | 1024, (30 << 5) | 2048,     # (19.10.3.3:
                           (30 << 5) | 3072, (30 << 5) | 0xF400]:   # THE RARES) (19.10.3.1:
                    # bits 10 up, the candidate - mod 3 where a utility is one)
                    tl = R.LOOT_KILL | civ | tier
                    it, n = R.kill_cargo(ts, tl, m)
                    ax = run(img, at, ts, (m << 8) | tl)
                    if (ax & 0xFF, ax >> 8) != (it, n):
                        bad.append((m, tier, civ, ts, (ax & 0xFF, ax >> 8), (it, n)))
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
    # (22.15.8) A CIVIL KILL's cargo is GOOD loot: worth more on the mean
    # than a raider's, and the guest's civil row blinded parts the sweep
    def worth(tl):
        return sum(R.ITEMS[i]['value'] * n for i, n in (R.kill_cargo(ts, tl, 7) for ts in range(2048)))
    if not worth(R.LOOT_KILL | R.LOOT_CIVIL) > 2 * worth(R.LOOT_KILL):
        FAILS.append("a civil kill's cargo is not worth twice a raider's (%d, %d)"
                     % (worth(R.LOOT_KILL | R.LOOT_CIVIL), worth(R.LOOT_KILL)))
    red = bytearray(img)
    ki = label("rl_kitem")
    red[ki + 8:ki + 16] = red[ki:ki + 8]             # RED ARM: the civil row the raider's
    if not sweep(bytes(red), at, (R.LOOT_CIVIL,)):
        FAILS.append("red arm: with rl_kitem's civil row the raider's the guest still equals the reference")
    keep = R.CIVIL_MORE
    R.CIVIL_MORE = 0                                # RED ARM: the reference's count
    try:
        if not sweep(bytes(img), at, (R.LOOT_CIVIL,)):
            FAILS.append("red arm: the reference with CIVIL_MORE 0 still equals the guest")
    finally:
        R.CIVIL_MORE = keep
    drops = sum(1 for ts in range(2048) if R.kill_drop(R._MODEL_ROW and 1, 5, ts))
    if not drops:
        FAILS.append("no pod drops a weapon: the sweep proves nothing")
    # (19.10.3.1) THE UTILITY: the sweep met a MANTLE dropped, the guest's
    # rl_kutil blinded and the reference's rule switched off each part
    mi = R.util_item(R.U_MANTLE)
    nm = sum(1 for m in R._MODEL_ROW for tier in range(8) for ts in range(0, 65536, 251)
             if R.kill_cargo(ts, R.LOOT_KILL | tier, m)[0] == mi)
    if not nm:
        FAILS.append("no kill pod in the sweep holds a MANTLE: the utility's drop is untested")
    red = bytearray(img)
    ku = label("rl_kutil")
    for k in range(len(S.SHIP_NAMES)):
        red[ku + 2 * k] = 0xFF
    if not sweep(bytes(red), at):
        FAILS.append("red arm: with rl_kutil's tiers 0FFh the guest still equals the reference")
    R.UTIL_DROP = False
    try:
        if not sweep(bytes(img), at):
            FAILS.append("red arm: the reference with no utility drop still equals the guest")
    finally:
        R.UTIL_DROP = True
    # (19.10.3.3, RR_SIMVER 85) THE RARES: CORONA and LODESTONE each dropped
    # in the sweep at tier RARE_TIER up and never under it; the reference
    # without the rule (RARE_RULE) and the guest's `cmp al, RL_RARED` doctored
    # each part
    rare = {R.weapon_item(w): w for w in R.RARE_DROP}
    got = {}
    for m in R._MODEL_ROW:
        for tier in range(8):
            for ts in [(30 << 5) | (b << 10) for b in range(64)] + list(range(0, 65536, 97)):
                it = R.kill_cargo(ts, R.LOOT_KILL | tier, m)[0]
                if it in rare:
                    got.setdefault(rare[it], set()).add(tier)
    if set(got) != set(R.RARE_DROP) or min(min(v) for v in got.values()) < R.RARE_TIER:
        FAILS.append("the rares' drop: %r (want CORONA and LODESTONE, tier %d up)" % (got, R.RARE_TIER))
    R.RARE_RULE = False
    try:
        if not sweep(bytes(img), at, (0,)):
            FAILS.append("red arm: the reference with no rare drop still equals the guest")
    finally:
        R.RARE_RULE = True
    pat = bytes([0x3C, R.RARE_D, 0x72])             # cmp al, RL_RARED; jb
    k0 = img.find(pat, at)
    if k0 < 0 or k0 > at + 80:
        FAILS.append("nv_kcargo's `cmp al, RL_RARED` not found: no red arm")
    else:
        red = bytearray(img)
        red[k0 + 1] = R.RARE_D + 1              # (31: d 30 the cargo's)
        if not sweep(bytes(red), at, (0,)):
            FAILS.append("red arm: with the guest's rare d doctored it still equals the reference")
    kd = label("rl_kdrop")
    for k in range(len(S.SHIP_NAMES) * 8):          # RED ARM: the table zeroed (nibbles)
        img[kd + k] = 0
    if not sweep(bytes(img), at):
        FAILS.append("red arm: with rl_kdrop zeroed the guest still equals the reference")
    img = bytearray(open(BIN, "rb").read())        # (19.10.3.2) RED ARM: rl_kdch
    kc = label("rl_kdch")                           # the table before 2026-12-14
    for t in range(8):                              # (4 + ((t + 1) >> 1), mask 3)
        img[kc + t] = (4 + ((t + 1) >> 1)) << 2 | 3
    if not sweep(bytes(img), at):
        FAILS.append("red arm: with rl_kdch the old drop and count the guest still equals the reference")
    img = bytearray(open(BIN, "rb").read())        # (19.10.3.4) RED ARM: rl_kdch
    for t, c in enumerate((4, 4, 4, 3, 2, 2, 1, 1)):   # 19.10.3.2's falling chance
        img[kc + t] = c << 2 | R.KILL_MASK[t]
    if not sweep(bytes(img), at):
        FAILS.append("red arm: with rl_kdch 19.10.3.2's falling chance the guest still equals the reference")
    if list(R.DROP_CH) != [4, 4, 5, 5, 6, 6, 7, 7] or list(R.KILL_MASK) != [3, 3, 3, 1, 1, 1, 0, 0]:
        FAILS.append("the drop's chance or the cargo's count moved: DROP_CH / KILL_MASK are not "
                     "19.10.3.4's (4 4 5 5 6 6 7 7) / 19.10.3.2's (3 3 3 1 1 1 0 0)")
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
    # THE DEBRIS FIELD's scan and the LOCAL scan's RANGE (17.12.5)
    import rrprobe
    import rrnav as N
    Q = dict(rrprobe.K)
    Q.update(equs(os.path.join(GEN, "rrsimeq.inc")))
    img = bytearray(open(BIN, "rb").read())
    fl = label("nv_flive")
    bad = fields(bytes(img), fl, Q)
    if bad:
        FAILS.append("SCR's debris scan differs from rrship.field_lines: %d cases, the first %r"
                     % (len(bad), bad[:2]))
    red = bytearray(img)
    cs = label("rl_csalv")
    for k in range(R.CLASS_N):                      # RED ARM: MAGPIE's bonus gone
        red[cs + k] = 0
    if not fields(bytes(red), fl, Q, True):
        FAILS.append("red arm: with rl_csalv zeroed the debris scan still equals the reference")
    bn = label("nv_brnote")                         # WHAT A BREACH LOST (19.5.2)
    bad = brnotes(bytes(img), bn, Q)
    if bad:
        FAILS.append("SCR's breach note differs from rrship.breach_note: %d cases, the first %r"
                     % (len(bad), bad[:2]))
    red = bytearray(img)
    il = label("rl_ilab")
    for k in range(3, 3 * R.ITEM_N):               # RED ARM: the labels blanked
        red[il + k] = 0x20
    if not brnotes(bytes(red), bn, Q):
        FAILS.append("red arm: with rl_ilab blanked the breach note still equals the reference")
    pv, nf = label("nv_plive"), 0                   # (19.10.7) A FUEL POD's line
    for units in (1, 9, 10, 14, 20, 99, 100, 255):
        for tl in (S.LOOT_FUEL, S.LOOT_FUEL | 1):       # (| 1: the red arm - no fuel pod)
            t = bytearray(Q["FST_SIZE"])
            t[Q["FST_tkind"]], t[Q["FST_tloot"]] = S.TK_POD, tl
            t[Q["FST_tseed"]] = units
            out = run_state(bytes(img), pv, [(Q["FS_thing"], bytes(t))], [(bss("nv_podi"), b"\0")])
            want = b"%c" % F_CARGO + R.pod_lines(b"", S.LOOT_FUEL, units)[0].encode() + b"\0"
            if (tl == S.LOOT_FUEL) != out.startswith(want):
                FAILS.append("nv_plive, a fuel pod of %d (tloot %02X): %r (want %s%r)"
                             % (units, tl, out[:len(want)], "" if tl == S.LOOT_FUEL else "not ", want))
            nf += 1
    hr, nh = label("nv_hrng"), 0
    for lk in (0, 1):
        for v in (list(range(0, 2400, 7)) + [1998, 1999, 2000, 2001, 2199, 2200, 65535, 30000]
                  if lk else range(0, 8)):
            st = [(Q["FS_lkind"], bytes([lk]))]
            if lk:
                st.append((Q["FS_lrange"], struct.pack("<H", v)))
            out = run_state(bytes(img), hr, st, [] if lk else [(bss("nv_rsu"), struct.pack("<H", v))])
            want = N.here_range(lk, v if lk else 0, 0 if lk else v).encode() + b"\0"
            nh += 1
            if not out.startswith(want):
                FAILS.append("nv_hrng (lkind %d, %d): %r (want %r)" % (lk, v, out[:len(want)], want))
                break
    for f in FAILS:
        print("t_regulus_drop: FAIL " + f)
    if FAILS:
        sys.exit(1)
    print("t_regulus_drop: ok - SCR's nv_kcargo equals rrship.kill_cargo for %d hulls x 8 "
          "tiers, raider and civil (22.15.8), nv_pline equals rrship.pod_lines for every item and count, nv_flive "
          "rrship.field_lines, a fuel pod's nv_plive rrship.pod_lines, nv_hrng "
          "rrnav.here_range and nv_brnote rrship.breach_note; the red arms part"
          % len(R._MODEL_ROW))


if __name__ == "__main__":
    main()
