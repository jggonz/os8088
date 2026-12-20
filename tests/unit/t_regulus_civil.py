#!/usr/bin/env python3
"""t_regulus_civil - Regulus Run's CIVIL SHIPS (REGULUS-SPEC 22.15) as
ASSEMBLED in FLT (apps/regulus/rrflt.asm in a private tree's rrflt.bin)
equal the reference, tools/rrsim.py, BYTE FOR BYTE, on an 8086 emulated by
unicorn (the row `regulus-civil-exact`).

Host only, no MartyPC. FLT's tick (fl_sim, entered by label: DS = STATE,
ES = the module) against rrsim.tick, the simulation's block and the NAV
block compared after EVERY tick, over rrsim.system_fight's flights with a
CIVIL spawn (the recordings tests/regulus/civil-*.rrc fly the same):

  * PASS: a liner and a FEDS prowler cruise past the player, who never
    fires - AI_CIVIL, nothing fired, no lock, SF_CIVIL to the end;
  * FLEES: the player opens fire on a liner (SPAWN_FIGHTS clear) - the
    provocation (SF_PROV, AI_FLEE with LEAVE_T), its spool and its jump;
  * FIGHTS: on a GORSE mattock and a KLANG talon at tier 3 (SPAWN_FIGHTS)
    - AI_APPROACH, RRST_FIGHTS counted at the provocation (and not at the
    spawn), and the fight it then flies;
  * the racks' refill (fl_reload, a COMBAT rule): rrsim.reload against
    FLT's beside a civil ship and beside a hostile one;
  * the instructions a tick (mean, worst) of a civil ship against the same
    hull spawned HOSTILE (22.15.7: a civil ship never costs more), printed;
  * a TALK'S HURT (RR_SIMVER 55, 12.12): fl_hlink against rrsim.apply_hurt
    - the link's RRSL_HURT taken, the state and the ring's EVT_HURT equal;
  * A CIVIL SHIP KILLED (RR_SIMVER 59, 22.15.8): fl_field against
    rrsim.field_born over seeds, tiers and dispositions - the kill's pod's
    tloot LOOT_KILL | the tier, LOOT_CIVIL with SPAWN_CIVIL in edisp; its
    `or al, FLOOT_CIVIL` made a nop must part it;
  * RED ARMS: fl_hurt's floor made a nop must part a hull at its last
    point; the spawn's `mov byte [FS_ai], FAI_CIVIL` doctored to
    FAI_APPROACH must part a PASS flight; the provocation's `jz` made a
    `jmp` (never provoked) must part a FLEES flight - the row can fail.

    python3 tests/unit/t_regulus_civil.py
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS,  # noqa: E402
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SP,
                               UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, STK = 0x1000, 0x3000, 0x5000, 0x7000
RET = 0xFFF0
NAVB = K["RRST_NAV"]
FIRE = S.SYS_SPAWN_T + 60
TICKS = S.SYS_SPAWN_T + 1400
# (player, enemy, seed, tier, (fights, fire tick) - None: a HOSTILE spawn)
CASES = (("fighter", "liner", 3, 0, (0, None), "PASS"),
         ("fighter", "prowler", 5, 0, (1, None), "PASS"),
         ("fighter", "liner", 3, 0, (0, FIRE), "FLEES"),
         ("fighter", "mattock", 3, 3, (1, FIRE), "FIGHTS"),
         ("fighter", "talon", 7, 3, (1, FIRE), "FIGHTS"))


class Flt(object):
    """rrflt.bin at MOD, its context block naming STATE and SCENE."""

    def __init__(self, img, labels):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        mu.mem_write((MOD << 4) + RET, b"\x90")
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        mu.mem_write((MOD << 4) + ctx, struct.pack("<HH", STATE, SCENE))
        self.L = labels
        self.n = 0
        mu.hook_add(UC_HOOK_CODE, self._count)

    def _count(self, uc, addr, size, ud):
        self.n += 1

    def near(self, at, ax=0):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, STATE),
                     (UC_X86_REG_ES, MOD), (UC_X86_REG_AX, ax)):
            mu.reg_write(r, v)
        n0 = self.n
        mu.emu_start((MOD << 4) + at, (MOD << 4) + RET, count=2000000)
        return self.n - n0

    def put(self, st):
        self.mu.mem_write(STATE << 4, S.pack(st))
        self.mu.mem_write((STATE << 4) + NAVB, bytes(st.nav))

    def got(self, n):
        return bytes(self.mu.mem_read(STATE << 4, S.STATE_SIZE)), \
            bytes(self.mu.mem_read((STATE << 4) + NAVB, n))

    def word(self, off):
        return struct.unpack("<H", bytes(self.mu.mem_read((STATE << 4) + off, 2)))[0]


def spawn_rec(enemy, seed, tier, civil):
    """system_fight's spawn record (rrsim), the tier in the faction byte."""
    en = S.SHIP_NAMES.index(enemy)
    prof = S.ENEMY_SHIPS[enemy]["profile"]
    pos = N.intercept_spawn((seed * 149 + 71) & 255)
    if civil:
        prof = S.SPAWN_CIVIL | (S.SPAWN_FIGHTS if civil[0] else 2)
        pos = (N.CIV_X, 0, N.CIV_Z)
    return struct.pack(S.SPAWN_FMT, 1, en, prof, tier << S.SPAWN_TSH, *pos, N.pilot_for(0, 0))


def fly(img, labels, case, ticks=TICKS):
    """-> (what differs or None, the tick, the ref state, [instructions a
    tick with the ship present], [RRST_FIGHTS after the spawn's tick, and
    at the end])"""
    player, enemy, seed, tier, civil, _ = case
    f = Flt(img, labels)
    st = S.new_system(player, seed)
    f.put(st)
    rec = spawn_rec(enemy, seed, tier, civil)
    fights = K["RRST_FIGHTS"]
    ins, fat = [], []
    bot = S.Bot(1)
    for i in range(ticks):
        if i == S.SYS_SPAWN_T:
            S.apply_event(st, S.EVT_SPAWN, rec)
            f.mu.mem_write((STATE << 4) + NAVB, bytes(st.nav))
        fire = civil and civil[1] is not None and i >= civil[1]
        inp = (bot(st) if st.flags & S.SF_ENEMY and st.ai != S.AI_HOLD
               and (not st.flags & S.SF_CIVIL or not civil or fire)
               else S.cruise_input(st))
        S.tick(st, inp)
        n = f.near(labels["fl_sim"], inp)
        if st.flags & S.SF_ENEMY:
            ins.append(n)
        if i == S.SYS_SPAWN_T:
            fat.append(f.word(fights))      # (the spawn's tick)
        a, b = f.got(len(st.nav))
        if a != S.pack(st) or b != bytes(st.nav):
            w = S.pack(st) + bytes(st.nav)
            g = a + b
            at = next(j for j in range(len(w)) if w[j] != g[j])
            return ("tick %d: byte %d differs (guest %02X, rrsim %02X; AI %s, flags %02X)"
                    % (i, at, g[at], w[at], S.AI_NAMES[st.ai], st.flags)), i, st, ins, fat
    return None, ticks, st, ins, fat + [f.word(fights)]


def reload_case(img, labels, flags):
    """fl_reload against rrsim.reload beside a ship of `flags` (a run, its
    ship's reserves 9 and 9, the racks emptied) -> what differs or None"""
    f = Flt(img, labels)
    st = S.new_system("fighter", 1)
    st.flags |= flags
    st.pammo = [0, 0]
    f.put(st)
    blk = bytearray(f.mu.mem_read(STATE << 4, 10240))
    blk[K["RRST_SCEN"] + K["RRSN_FLAGS"]] |= K["RRSNF_RUN"]
    sh = K["RRST_RUN"] + K["RRRN_SHIP"]
    blk[sh + K["RRSH_SET"]] = 1
    blk[sh + K["RRSH_CLASS"]] = f.mu.mem_read((MOD << 4) + labels["fl_sp"], 1)[0]
    blk[sh + K["RRSH_RSV"]:sh + K["RRSH_RSV"] + 4] = struct.pack("<HH", 9, 9)
    f.mu.mem_write(STATE << 4, bytes(blk))
    want, _ = S.reload(st, [9, 9])
    f.near(labels["fl_reload"])
    got = bytes(f.mu.mem_read((STATE << 4) + K["RRST_RUN"] + K["RRRN_SHIP"] + K["RRSH_RSV"], 4))
    moved = got != struct.pack("<HH", 9, 9)
    if moved != (want is not None):
        return "flags %02X: FLT %s, rrsim %s" % (flags, "refilled" if moved else "did not",
                                                 "refills" if want is not None else "does not")
    return None


# THE TALK'S HURT (RR_SIMVER 55, REGULUS-SPEC 12.12): (hull, shields, the
# link's hull %, shields %) - the floor, the clamp, a ship at its last point
HURTS = ((120, 150, 10, 0), (120, 150, 100, 100), (5, 0, 30, 50), (1, 20, 100, 0),
         (0, 20, 50, 0), (120, 3, 0, 100), (60, 75, 200, 255), (2, 150, 1, 1))


def hurt_case(img, labels, case):
    """fl_hlink against rrsim.apply_hurt: the link's RRSL_HURT taken (0 after),
    the state equal, the ring's records the EVT_HURT ring_events reads ->
    what differs or None"""
    hull, sh, hh, hs = case
    f = Flt(img, labels)
    st = S.new_system("fighter", 1)
    st.phull, st.pshield = hull, sh
    f.put(st)
    f.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_HURT"], bytes([hh, hs]))
    f.near(labels["fl_hlink"])
    want = []
    for kind, amt in ((S.HURT_HULL, hh), (S.HURT_SHIELD, hs)):
        if amt:
            S.apply_hurt(st, kind, amt)
            want.append((S.EVT_HURT, bytes([kind, amt])))
    seg = bytes(f.mu.mem_read(STATE << 4, K["RRST_REC"] + K["RRSR_DATA"] + 64))
    got = S.ring_events(seg).get(0, [])
    left = bytes(f.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_HURT"], 2))
    if f.got(0)[0] != S.pack(st):
        return "%r: hull %d shields %d, rrsim %d %d" % (case, f.word(S.offs_of("phull")),
                                                       f.word(S.offs_of("pshield")),
                                                       st.phull, st.pshield)
    if got != want:
        return "%r: the ring %r, rrsim %r" % (case, got, want)
    if left != b"\0\0":
        return "%r: RRSL_HURT left %r" % (case, left)
    return None


def kill_fields(img, labels):
    """fl_field (the kill: the field and its pod) against rrsim.field_born,
    edisp hostile and civil -> (what differs or None, cases, civil pods)"""
    n = civ = 0
    for seed in range(1, 41):
        for disp in (0, S.SPAWN_CIVIL | 3, S.SPAWN_CIVIL | S.SPAWN_FIGHTS | 6, 5):
            st = S.new_system("fighter", seed)
            S.apply_event(st, S.EVT_SPAWN, spawn_rec("liner", seed, seed & 7, None))
            st.edisp = disp
            st.etier = (seed * 3) & 7
            f = Flt(img, labels)
            f.put(st)
            S.field_born(st)
            f.near(labels["fl_field"])
            a, _b = f.got(len(st.nav))
            w = S.pack(st)
            if a[:len(w)] != w:
                at = next(j for j in range(len(w)) if w[j] != a[j])
                return ("seed %d edisp %02X: byte %d differs (guest %02X, rrsim %02X)"
                        % (seed, disp, at, a[at], w[at])), n, civ
            n += 1
            civ += any(t.tkind == S.TK_POD and t.tloot & S.LOOT_CIVIL for t in st.thing)
    return None, n, civ


def main():
    import os88build
    import t_regulus_save as TS
    t0 = time.time()
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrflt.bin"), "rb").read()
    L = TS.mapped("apps/regulus/rrflt.asm", ["apps", "apps/regulus",
                                             os.path.join(t.dir, "rrgen")], img)
    check(not S.civil_selfcheck(), "rrsim's civil_selfcheck: a civil spawn never fires, never "
          "locks, is no fight; fired on it flees or fights back; the racks refill beside it",
          "REGULUS-SPEC 22.15: the reference is wrong before the guest is compared")
    civ_ins, host_ins = [], []
    for case in CASES:
        bad, n, st, ins, fat = fly(img, L, case)
        kind = case[5]
        ok = bad is None
        if ok and kind == "PASS":
            ok = st.flags & S.SF_CIVIL and st.ai == S.AI_CIVIL and fat == [0, 0]
            bad = None if ok else "AI %s flags %02X fights %r" % (S.AI_NAMES[st.ai], st.flags, fat)
        elif ok and kind == "FLEES":
            ok = st.flags & S.SF_PROV and fat == [0, 0]
            bad = None if ok else "flags %02X fights %r" % (st.flags, fat)
        elif ok:
            ok = st.flags & S.SF_PROV and fat == [0, 1]
            bad = None if ok else "flags %02X fights %r" % (st.flags, fat)
        check(ok, "%s %s s%d t%d, %s: %d ticks, the sim's block and the NAV block equal rrsim "
              "after every tick (AI %s at the end)" % (case[0], case[1], case[2], case[3], kind, n,
                                                       S.AI_NAMES[st.ai]),
              "REGULUS-SPEC 22.15.2: %s" % bad)
        if kind == "PASS":
            civ_ins += ins
            hc = case[:4] + (None, "HOSTILE")
            hb, _, _, hins, _ = fly(img, L, hc)
            check(hb is None, "%s spawned HOSTILE: equal rrsim too" % case[1], hb or "")
            host_ins += hins
    for fl, what in ((S.SF_ENEMY | S.SF_CIVIL, "beside a civil ship"),
                     (S.SF_ENEMY, "beside a hostile"), (0, "with no ship")):
        rb = reload_case(img, L, fl)
        check(rb is None, "fl_reload %s as rrsim.reload (22.15.3: COMBAT)" % what, rb or "")
    for hc in HURTS:
        hb = hurt_case(img, L, hc)
        check(hb is None, "fl_hlink (hull %d, shields %d; hurt %d%%, drain %d%%) as "
              "rrsim.apply_hurt, the ring's EVT_HURT as ring_events reads it" % hc,
              "REGULUS-SPEC 12.12: %s" % hb)
    # (22.15.8) A CIVIL SHIP KILLED: the pod's LOOT_CIVIL
    kb, kn, kc = kill_fields(img, L)
    check(kb is None and kc, "fl_field as rrsim.field_born: %d kills, %d of them a civil ship's pod "
          "with LOOT_CIVIL (22.15.8)" % (kn, kc), "REGULUS-SPEC 22.15.8: %s" % kb)
    print("t_regulus_civil: the kill: %d fields, %d civil pods" % (kn, kc))
    pat = bytes([0x0C, S.LOOT_CIVIL])                   # or al, FLOOT_CIVIL
    at = [i for i in range(L["fl_field"], len(img)) if img.startswith(pat, i)][:1]
    if check(at, "fl_field's `or al, FLOOT_CIVIL` found", "no red arm"):
        red = bytearray(img)
        red[at[0]:at[0] + 2] = b"\x90\x90"
        rb = kill_fields(bytes(red), L)[0]
        check(rb is not None, "RED ARM: a civil kill's pod with no LOOT_CIVIL parts fl_field",
              "if not, it is checked by nothing")
    # RED ARM: the hull's floor (fl_hurt's `dec dx`) made a nop must part the
    # case that would take the last point
    at = [i for i in range(L["fl_hurt"], L["fl_tlink"]) if img[i] == 0x4A]
    if check(len(at) == 1, "fl_hurt's floor (dec dx) found once", "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0]] = 0x90
        rb = hurt_case(bytes(red), L, (1, 20, 100, 0))
        check(rb is not None, "RED ARM: fl_hurt with no floor parts a hull at its last point",
              "if not, a talk's never-lethal floor is checked by nothing")
        if rb:
            print("t_regulus_civil: red arm (hurt floor): %s" % rb)
    cm, cw = sum(civ_ins) // max(1, len(civ_ins)), max(civ_ins or [0])
    hm, hw = sum(host_ins) // max(1, len(host_ins)), max(host_ins or [0])
    print("t_regulus_civil: instructions a tick with the ship present: civil mean %d worst %d "
          "(%d ticks); the same hulls hostile mean %d worst %d (%d ticks)"
          % (cm, cw, len(civ_ins), hm, hw, len(host_ins)))
    check(cm <= hm, "a civil ship's tick costs no more than a hostile's on the mean (22.15.7)",
          "civil %d, hostile %d" % (cm, hm))
    # RED ARMS
    pat = b"\xC6\x06" + struct.pack("<H", S.offs_of("ai")) + bytes([S.AI_CIVIL])
    at = [i for i in range(len(img)) if img.startswith(pat, i)]
    if check(len(at) == 1, "the spawn's mov byte [FS_ai], FAI_CIVIL is in rrflt.bin once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 4] = S.AI_APPROACH
        rb = fly(bytes(red), L, CASES[0])[0]
        check(rb is not None, "RED ARM: a civil spawn made AI_APPROACH parts a PASS flight",
              "if not, AI_CIVIL is checked by nothing")
        if rb:
            print("t_regulus_civil: red arm (spawn): %s" % rb)
    pat = b"\xF6\x06" + struct.pack("<H", S.offs_of("flags")) + bytes([S.SF_CIVIL, 0x74])
    at = [i for i in range(len(img)) if img.startswith(pat, i)   # (RR_SIMVER 86: fd_flee's
          and not L["fd_flee"] <= i < L["fd_end"]]               # provoked-civil hold too)
    if check(len(at) == 1, "the provocation's test/jz is in rrflt.bin once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 5] = 0xEB
        rb = fly(bytes(red), L, CASES[2])[0]
        check(rb is not None, "RED ARM: the provocation never taken parts a FLEES flight",
              "if not, the provocation is checked by nothing")
        if rb:
            print("t_regulus_civil: red arm (provocation): %s" % rb)
    print("t_regulus_civil: %.0f s" % (time.time() - t0))
    done("t_regulus_civil")


if __name__ == "__main__":
    main()
