#!/usr/bin/env python3
"""t_regulus_salv - Regulus Run's SALVAGE KEY as SCR takes it (RR_SIMVER 39
and 40, REGULUS-SPEC 12.10.9, 12.10.10): the assembled module's nv_ksalv (R:
build's rrscr.bin, apps/regulus/rrpod.inc) on an 8086 emulated by unicorn
(host only), against rrship.salv_due and rrship.salvage_take - for every
class, with no GLEANER, one in a slot and (where the class has it) its stock
one emptied, a PANNIER fitted (19.4.1: its cells in SCR's hold), each of a field's three loads, a field of each radius, a tseed
sweep; the hold and the link's RRSL_SALV / RRSL_PSTAT / the note (SCRAP
SALVAGED) after it - and against rrship.work_take at a WRECK and a BELT on
offer (SCRAP with the bonus, ROCK without; the place WORKED in its run
record; RRSL_SALV SALV_LOCAL | WORK_POD by the place's key; SCRAP SALVAGED,
ROCK MINED), for every class and a sweep of system seeds and POIs; a worked
place says NOTHING TO TAKE and changes nothing. The refusals: a FULL
hold says HOLD FULL and changes nothing; too fast (TOO FAST TO SALVAGE), in
contact (ENEMY NEAR), outside the field's reach (TOO FAR TO SALVAGE), its
animation running (no note), no salvage left or nothing on offer (NOTHING TO
SALVAGE) change nothing (RR_SIMVER 46, 12.10.10.1: rrship.salv_pick; THE
REACH, the field's drawn radius, swept at its edge); outside a run NO HOLD. Red arms: rl_csalv zeroed
(MAGPIE's bonus gone) and RL_GLNB's add skipped must part from the
reference, and so must RL_WKBELT made the wreck's base and the reach
without the pieces' drift (the rule before RR_SIMVER 46).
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
import rrnavx                                               # noqa: E402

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
NAVSEG = 0x7000      # NAV beside SCR: SCR far-calls its exports (17.21.1)
NAVLST = os.path.join(ROOT, "build", "rrnav.lst")
NAV = {"img": None}  # a red arm's NAV, or None: build/rrnav.bin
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


LAST = {}


def run(img, at, run_part, thing, speed, contact, place=None, inrun=True, site=None):
    """nv_ksalv (R) with STATE holding the RUN block's saved part, thing 0 and
    the speed, and `place` (kind, system seed, POI): here, on offer, its
    record in the system record; -> (the run part after, RRSL_SALV,
    RRSL_PSTAT, the note)."""
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(SEG << 4, img)
    rrnavx.link(uc.mem_write, img, SEG, NAVSEG, os.path.join(ROOT, "build"), LST, NAV["img"])
    ctx = bss("rr_ctx + RRC_SCENE") - 2
    uc.mem_write((SEG << 4) + ctx, struct.pack("<HH", STATE, SCENE))
    st = STATE << 4
    uc.mem_write(st + Q["RRST_RUN"], run_part)
    uc.mem_write(st + Q["RRST_SCEN"] + Q["RRSN_FLAGS"], bytes([Q["RRSNF_RUN"] if inrun else 0]))
    if place is not None:
        kind, seed, poi = place
        sy = Q["RRST_SYS"]
        uc.mem_write(st + sy + 10, struct.pack("<H", seed))
        uc.mem_write(st + sy + 16 + 16 * poi + 5, bytes([kind]))
        uc.mem_write(st + sy + 16 + 16 * poi + 12, bytes([N.IA_SALVAGE]))
        uc.mem_write(st + Q["RRST_NAV"] + Q["NVB_HERE"], bytes([poi]))
        if site is not None:            # (22.16) a SITE there: byte 9 its kind, 11 its id
            uc.mem_write(st + sy + 16 + 16 * poi + 9, bytes([site[0]]))
            uc.mem_write(st + sy + 16 + 16 * poi + 11, bytes([site[1]]))
    t = bytearray(Q["FST_SIZE"])
    if thing is not None:
        t[Q["FST_tkind"]], t[Q["FST_tflags"]], t[Q["FST_trad"]] = thing.tkind, thing.tflags, thing.trad
        t[Q["FST_tage"]] = thing.tage
        struct.pack_into("<H", t, Q["FST_tseed"], thing.tseed)
        struct.pack_into("<H", t, Q["FST_trange"], thing.trange)
    uc.mem_write(st + Q["FS_thing"], bytes(t))
    uc.mem_write(st + Q["FS_pspeed"], struct.pack("<h", speed))
    nv = Q["RRST_NAV"] + Q["NVB_FLAGS"]
    uc.mem_write(st + nv, bytes([(Q["NVF_CONTACT"] if contact else 0)
                                 | (Q["NVF_OFFER"] if place is not None else 0)]))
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
    if place is not None:
        LAST["b9"] = uc.mem_read(st + Q["RRST_SYS"] + 16 + 16 * place[2] + 9, 1)[0]
        LAST["lost"] = uc.mem_read(st + Q["RRST_REC"] + Q["RRSR_FLAGS"], 1)[0] & Q["RRSRF_LOST"]
    return out, sv, ps, note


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


def field(trad, tseed, k, flags=S.TF_SALV | S.TF_IN, trange=0, tage=0):
    th = S.Rec(S.THING)
    th.tkind, th.trad, th.tseed = S.TK_FIELD, trad, tseed
    th.tflags = flags | (k << 3)
    th.trange, th.tage = trange, tage
    return th


def reach_sweep(img, at):
    """(RR_SIMVER 46, 12.10.10.1) THE REACH: R at the edge of a field's drawn
    radius - every radius, three ages, a step inside and at it - against
    rrship.salv_pick: the load taken inside, TOO FAR at it. -> the misses"""
    bad = []
    run_ = a_run(0)
    for trad in (8, 10, 12):
        for tage in (0, 101, 255):
            r = R.salv_reach(field(trad, 0, 0, tage=tage))
            for tr in (0, r - 1, r, r + 40):
                th = field(trad, 0x5A35, 0, S.TF_SALV, tr, tage)
                n, why = R.salv_pick([th], 0, False)
                got, sv, ps, note = run(img, at, run_, th, 0, False)
                ok = (sv == 1 and ps == 2 and note == N.RF_SALVAGED) if n == 0 \
                    else (got == run_ and sv == 0 and note == why)
                if not ok:
                    bad.append((trad, tage, tr, n, why, sv, note))
    return bad


def sweep(img, at, quick=False):
    bad, n = [], 0
    for cls in range(R.CLASS_N):
        if quick and cls not in (0, 7):
            continue
        utils = [None, (0, R.U_GLEANER), (R.U_EMPTY, 0), (R.U_GLEANER, R.U_GLEANER),
                 (R.U_PANNIER, 0)]          # (19.4.1: its cells take salvage first)
        for ut in utils:
            run_ = a_run(cls, ut, fill=ut == (R.U_PANNIER, 0))   # (its base full:
                                                                # the bay or HOLD FULL)
            for trad in (8, 10, 12):
                for k in range(3):
                    for ts in (0, 0x0800, 0x1000, 0x2000, 0x3800, 0xFFFF, 0x5A35):
                        th = field(trad, ts, k)
                        want, how, u = R.salvage_take(run_, th)
                        got, sv, ps, _ = run(img, at, run_, th, 300, False)
                        n += 1
                        ok = (got == want and sv == 1 and ps == 2) if how == R.SV_TAKEN \
                            else (got == run_ and sv == 0)
                        if not ok:
                            bad.append((R.CLASSES[cls]["name"], ut, trad, k, hex(ts), u, how))
    return bad, n


def sweep_work(img, at, quick=False):
    """R at a WRECK and a BELT on offer, against rrship.work_take: every
    class (quick: two), three fits, a sweep of system seeds and POIs; then R
    again at the same place: NOTHING TO TAKE, nothing changes."""
    bad, n = [], 0
    for cls in range(R.CLASS_N):
        if quick and cls not in (0, 7):
            continue
        for ut in (None, (0, R.U_GLEANER), (R.U_EMPTY, 0), (R.U_PANNIER, 0)):
            run_ = a_run(cls, ut, fill=ut == (R.U_PANNIER, 0))
            for kind in (N.K_WRECK, N.K_BELT):
                for seed in (0, 0x0102, 0x2A17, 0x8001, 0xFFFF):
                    for poi in (1, 5, 15):
                        want, how, u, pod = R.work_take(run_, kind, seed, poi)
                        got, sv, ps, note = run(img, at, run_, None, 0, False, (kind, seed, poi))
                        n += 1
                        if how == R.SV_FULL:        # (a PANNIER on a hull with
                            if got != run_ or sv or ps or note != N.RF_HOLDFULL:    # no room)
                                bad.append(("full", R.CLASSES[cls]["name"], ut, kind, note))
                            continue
                        wsv = S.SALV_LOCAL | (S.WORK_POD if pod else 0)
                        wnote = N.RF_MINED if kind == N.K_BELT else N.RF_SALVAGED
                        if not (how == R.SV_TAKEN and got == want and sv == wsv and ps == 2 and note == wnote):
                            bad.append((R.CLASSES[cls]["name"], ut, kind, hex(seed), poi, u, pod, sv, note))
                            continue
                        got2, sv2, ps2, note2 = run(img, at, got, None, 0, False, (kind, seed, poi))
                        if got2 != got or sv2 or ps2 or note2 != N.RF_NOSALV:
                            bad.append(("again", R.CLASSES[cls]["name"], kind, hex(seed), poi, note2))
    return bad, n


def sweep_site(img, at, quick=False):
    """(RR_ABI 116, REGULUS-SPEC 22.16) R at a SITE's wreck or rock - WRECKAGE,
    ORE SEAM, DERELICT, RICH VEIN, a generated id and a run-time one: the
    hold as rrship.work_take, NO run record written, the site SPENT
    (rrsite.take_spent: the table's state, the POI's flag), the segment
    LOST; then R again: NOTHING TO TAKE, nothing changes. -> (bad, n)"""
    import rrgal as G
    import rrsite as SI
    bad, n = [], 0
    stns = (G.run_at("run_stns"), G.run_at("run_tflags"))
    for cls in ((0, 7) if quick else range(R.CLASS_N)):
        run_ = a_run(cls)
        node = run_[G.run_at("run_node")]
        for sk, kind in ((SI.K_SALVAGE, N.K_WRECK), (SI.K_MINE, N.K_BELT),
                         (SI.K_DERELICT, N.K_WRECK), (SI.K_RICH, N.K_BELT)):
            for sid in (0, 2, SI.SITE_RUNTIME | 3):
                for seed, poi in ((0x2A17, 9), (0x8001, 14)):
                    want, how, u, pod = R.work_take(run_, kind, seed, poi)
                    want = bytearray(want)
                    want[stns[0]:stns[1]] = run_[stns[0]:stns[1]]   # no WORKED record
                    rec = bytearray(16 + 16 * (poi + 1))
                    o = 16 + 16 * poi
                    rec[o + 5], rec[o + 9], rec[o + 11], rec[o + 12] = kind, sk, sid, N.IA_SALVAGE
                    rec2, want2 = SI.take_spent(bytes(want), bytes(rec), node, poi)
                    got, sv, ps, note = run(img, at, run_, None, 0, False, (kind, seed, poi),
                                            site=(sk, sid))
                    n += 1
                    if not (how == R.SV_TAKEN and got == want2[:len(got)]
                            and LAST["b9"] == rec2[o + 9] and LAST["lost"]):
                        bad.append((R.CLASSES[cls]["name"], sk, sid, hex(seed), poi,
                                    LAST["b9"], bool(LAST["lost"]),
                                    next((i for i in range(len(got)) if got[i] != want2[i]), None)))
                        continue
                    got2, sv2, ps2, note2 = run(img, at, got, None, 0, False, (kind, seed, poi),
                                                site=(sk | SI.SITEF_SPENT, sid))
                    if got2 != got or sv2 or ps2 or note2 != N.RF_NOSALV:
                        bad.append(("again", sk, sid, note2))
    return bad, n


def main():
    if not os.path.exists(BIN):
        print("t_regulus_salv: SKIP (no build/rrscr.bin)")
        return
    img = bytearray(open(BIN, "rb").read())
    at = label("nv_ksalv")
    bad, n = sweep(bytes(img), at)
    if bad:
        FAILS.append("SCR's salvage differs from rrship.salvage_take: %d of %d, the first %r"
                     % (len(bad), n, bad[:3]))
    bad, nw = sweep_work(bytes(img), at)
    if bad:
        FAILS.append("SCR's wreck/belt differs from rrship.work_take: %d of %d, the first %r"
                     % (len(bad), nw, bad[:3]))
    bad, ns = sweep_site(bytes(img), at)
    if bad:
        FAILS.append("SCR's take at a SITE differs from rrship.work_take + rrsite.take_spent: "
                     "%d of %d, the first %r" % (len(bad), ns, bad[:3]))
    red = bytearray(img)    # (22.16) the site test's `jz .wk` made a jmp: WORKED as a place
    hit = 0
    lst0 = open(LST, errors="replace").read().split("\n")
    for i, ln in enumerate(lst0):
        if re.search(r"test byte \[es:SYP \+ bx \+ 9\], 15", ln):
            m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)", lst0[i + 1])
            if m and m.group(2).startswith("74") and "jz .wk" in lst0[i + 1]:
                red[int(m.group(1), 16)] = 0xEB
                hit += 1
    if hit != 1 or not sweep_site(bytes(red), at, True)[0]:
        FAILS.append("red arm: a site's take made a place's WORKED must part (%d found)" % hit)
    # the refusals: nothing moves
    run_ = a_run(0)
    for why, th, sp, ct, want in (
            ("too fast", field(12, 0, 0), N.DOCK_SPEED, False, N.RF_SFAST),
            ("reversing too fast", field(12, 0, 0), -N.DOCK_SPEED, False, N.RF_SFAST),
            ("in contact", field(12, 0, 0), 0, True, N.RF_SENEMY),
            ("outside it", field(12, 0, 0, S.TF_SALV, 192), 0, False, N.RF_SFAR),
            ("its animation running", field(12, 0, 0, S.TF_SALV | S.TF_IN | 0x20), 0, False, 0),
            ("no salvage left", field(12, 0, 0, S.TF_IN), 0, False, N.RF_NOSALV)):
        n_, wref = R.salv_pick([th], sp, ct)
        got, sv, ps, note = run(bytes(img), at, run_, th, sp, ct)
        if n_ is not None or wref != want or got != run_ or sv or ps or note != want:
            FAILS.append("%s: RRSL_SALV %d, PSTAT %d, note %d (want nothing taken and note %d; "
                         "rrship.salv_pick %r)" % (why, sv, ps, note, want, (n_, wref)))
    bad = reach_sweep(bytes(img), at)
    if bad:
        FAILS.append("the reach differs from rrship.salv_pick: %d cases, the first %r" % (len(bad), bad[:3]))
    # `mov cl, FFD_DRIFT` -> 8: the reach without the drift (TF_IN's) - in
    # NAV's nv_fsalvq now, which SCR far-calls (17.21.1), so NAV's image
    red = bytearray(open(os.path.join(ROOT, "build", "rrnav.bin"), "rb").read())
    lst = open(NAVLST, errors="replace").read().split("\n")
    hit = 0
    for ln in lst:
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)\s+(<\d+>)?\s*mov cl, FFD_DRIFT", ln)
        if m:
            red[int(m.group(1), 16) + 1] = 8
            hit += 1
    NAV["img"] = bytes(red)
    parted = hit == 1 and reach_sweep(bytes(img), at)
    NAV["img"] = None
    if not parted:
        FAILS.append("red arm: the reach without the pieces' drift must part (%d found)" % hit)
    got, sv, ps, note = run(bytes(img), at, run_, field(12, 0, 0), 0, False, inrun=False)
    if got != run_ or sv or ps or note != N.RF_NOHOLD:
        FAILS.append("outside a run: want NO HOLD and nothing (note %d)" % note)
    # a FULL hold: HOLD FULL, nothing changes - a field, a wreck, a belt
    full = a_run(0, fill=True)
    th = field(12, 0, 0)
    want, how, _ = R.salvage_take(full, th)
    got, sv, ps, note = run(bytes(img), at, full, th, 0, False)
    if how != R.SV_FULL or got != full or sv or ps or note != N.RF_HOLDFULL:
        FAILS.append("a full hold: how %r, changed %r, RRSL_SALV %d, PSTAT %d, note %d "
                     "(want SV_FULL, nothing, HOLD FULL)" % (how, got != full, sv, ps, note))
    for kind in (N.K_WRECK, N.K_BELT):
        how = R.work_take(full, kind, 0x2A17, 3)[1]
        got, sv, ps, note = run(bytes(img), at, full, None, 0, False, (kind, 0x2A17, 3))
        if how != R.SV_FULL or got != full or sv or ps or note != N.RF_HOLDFULL:
            FAILS.append("a full hold at kind %d: how %r, changed %r, note %d" % (kind, how, got != full, note))
    # RED ARM (19.4.1): PANNIER's cells never added to SCR's hold mask
    red = bytearray(img)
    hit = 0
    for ln in open(LST, errors="replace").read().split("\n"):
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F\[\]]+)\s+(<\d+>)?\s*or \[nv_pmsk\], ax", ln)
        if m:
            o, nb = int(m.group(1), 16), len(re.sub(r"[\[\]]", "", m.group(2))) // 2
            red[o:o + nb] = b"\x90" * nb
            hit += 1
    if hit != 1 or not sweep(bytes(red), at, True)[0]:
        FAILS.append("red arm: a PANNIER's cells left out of SCR's hold must part (%d found)" % hit)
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
    red = bytearray(img)    # `add al, RL_WKWRECK` -> RL_WKBELT: the wreck's base
    hit = 0
    for ln in lst:
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)\s+(<\d+>)?\s*add al, RL_WKWRECK", ln)
        if m:
            off, code = int(m.group(1), 16), bytes.fromhex(m.group(2))
            red[off + len(code) - 1] = R.WORK_BASE[N.K_BELT]
            hit += 1
    if hit != 1 or not sweep_work(bytes(red), at, True)[0]:
        FAILS.append("red arm: a wreck's base made the belt's must part (%d found)" % hit)
    for f in FAILS:
        print("t_regulus_salv: FAIL " + f)
    if FAILS:
        sys.exit(1)
    print("t_regulus_salv: ok - SCR's R equals rrship.salvage_take in %d cases "
          "(8 classes, five fits, three radii, three loads, seven seeds) and rrship.work_take "
          "at a wreck and a belt in %d (then NOTHING TO TAKE); the refusals and a full "
          "hold change nothing, each with its reason; the reach at its edge; at a SITE (22.16) "
          "the take SPENT and no run record in %d (then NOTHING TO TAKE); the six red arms "
          "part" % (n, nw, ns))


if __name__ == "__main__":
    main()
