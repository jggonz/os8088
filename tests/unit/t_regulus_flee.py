#!/usr/bin/env python3
"""t_regulus_flee - Regulus Run's RUNNER IS HELD (REGULUS-SPEC 17.8.4,
RR_SIMVER 58) as ASSEMBLED in FLT (apps/regulus/rrflt.asm in a private
tree's rrflt.bin) equal the reference, tools/rrsim.py, BYTE FOR BYTE, on an
8086 emulated by unicorn (the row `regulus-flee-exact`).

Host only, no MartyPC. FLT's tick (fl_sim, entered by label: DS = STATE,
ES = the module) against rrsim.tick, the simulation's block and the NAV
block compared after EVERY tick:

  * the reference's own rule first: rrsim.flee_selfcheck (the quarter
    line, a charged runner chased at a fixed 1 km does not jump, its
    countdown paused, a peaceful leave not held, and its red arm);
  * CHASES (rrsim's bot on a hostile spawn in a system flight, the raider
    profile): gunship v raider s5 - held ~650 ticks inside 2.5 km, then
    it opens the range and jumps (RES_E_ESCAPED) beyond ESCAPE_HU;
    fighter v lantern s2 and raider v raider s9 - killed while held;
  * BY HAND (a Skirmish block written as decide's inputs, the player
    passive): a charged runner at 1 km held while inside and jumping once
    past ESCAPE_HU; a provoked civil that does not fight (SF_PROV, no
    SPAWN_FIGHTS) jumping at 1 km at once; one that fights held;
  * every jump the reference makes in these is at a range >= ESCAPE_HU but
    the peaceful one's;
  * RED ARM: fd_flee's `cmp word [SC_r], FESCAPE_HU` doctored to compare
    with 0 (never held) must part a chase - the row can fail.

    python3 tests/unit/t_regulus_flee.py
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
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from t_regulus_civil import spawn_rec                       # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16             # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS,  # noqa: E402
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SP,
                               UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, STK = 0x1000, 0x3000, 0x5000, 0x7000
RET = 0xFFF0
NAVB = K["RRST_NAV"]
# (player, enemy, seed, ticks after the spawn, the end wanted)
CHASES = (("gunship", "raider", 5, 4700, S.RES_E_ESCAPED),    # (RR_SIMVER 62: the
#   tier-0 raider at 40% of its hull is killed by the fighter now; the
#   gunship's chase still lets it go, beyond 2.5 km)
          ("fighter", "lantern", 2, 2400, S.RES_WON),
          ("raider", "raider", 9, 2900, S.RES_WON))   # (RR_SIMVER 61: s7's
#   raider, PRESSED no more once held, is never killed - 26.3; s9 is)


class Flt(object):
    """rrflt.bin at MOD, its context block naming STATE and SCENE (no
    instruction hook: a chase is thousands of ticks)."""

    def __init__(self, img, labels):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        mu.mem_write((MOD << 4) + RET, b"\x90")
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        mu.mem_write((MOD << 4) + ctx, struct.pack("<HH", STATE, SCENE))
        self.L = labels

    def tick(self, inp):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, STATE),
                     (UC_X86_REG_ES, MOD), (UC_X86_REG_AX, inp)):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + self.L["fl_sim"], (MOD << 4) + RET, count=2000000)

    def put(self, st):
        self.mu.mem_write(STATE << 4, S.pack(st))
        self.mu.mem_write((STATE << 4) + NAVB, bytes(st.nav))

    def differs(self, st, i):
        a = bytes(self.mu.mem_read(STATE << 4, S.STATE_SIZE))
        b = bytes(self.mu.mem_read((STATE << 4) + NAVB, len(st.nav)))
        w = S.pack(st) + bytes(st.nav)
        g = a + b
        if g == w:
            return None
        at = next(j for j in range(len(w)) if w[j] != g[j])
        return ("tick %d: byte %d differs (guest %02X, rrsim %02X; AI %s timer %d, range %d)"
                % (i, at, g[at], w[at], S.AI_NAMES[st.ai], st.ai_timer, st.range))


def chase(img, labels, case):
    """-> (what differs or None, the ref state, ticks held, the range at the
    jump or None)"""
    player, enemy, seed, n, _ = case
    f = Flt(img, labels)
    st = S.new_system(player, seed)
    f.put(st)
    rec = spawn_rec(enemy, seed, 0, None)
    bot = S.Bot(1)
    held, jr = 0, None
    for i in range(S.SYS_SPAWN_T + n):
        if i == S.SYS_SPAWN_T:
            S.apply_event(st, S.EVT_SPAWN, rec)
            f.mu.mem_write((STATE << 4) + NAVB, bytes(st.nav))
        inp = bot(st) if st.flags & S.SF_ENEMY else S.cruise_input(st)
        r0 = st.range
        ev = S.tick(st, inp)
        f.tick(inp)
        if st.flags & S.SF_ENEMY and st.ai == S.AI_FLEE and S.flee_held(st, st.range):
            held += 1
        if ev & S.EV_E_JUMP:
            jr = min(r0, st.range)
        bad = f.differs(st, i)
        if bad:
            return bad, st, held, jr
        if st.result:
            break
    return None, st, held, jr


def skirm(img, labels, frozen=True, seed=5, n=300):
    """SETUP's SKIRMISH in a system (RR_SIMVER 60, REGULUS-SPEC 18.26.5):
    FLT's own set-up (fl_tick on a scenario RRSNF_SET | NEW | SYS | SKIRM,
    KITE v PICKET) against rrsim.new_system(enemy=...), then `n` ticks, then
    the result WON poked on both and three ticks more: a flight with
    SF_SKIRM FREEZES (the enemy stays, the result stands), one without it
    (`frozen` False: the flag cleared on both after the set-up) dissolves.
    -> what differs or None, the ref state"""
    f = Flt(img, labels)
    nav = bytearray(S.nvb()["SIZE"])
    nav[1] = 0x5A                   # (NAV's: the set-up leaves it alone)
    f.mu.mem_write((STATE << 4) + NAVB, bytes(nav))
    fl = K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"] | K["RRSNF_SKIRM"]
    f.mu.mem_write((STATE << 4) + K["RRST_SCEN"],
                   struct.pack("<BBHBB", S.player_class("kite"), S.enemy_byte("picket"),
                               seed, fl, 0))
    mu = f.mu
    mu.reg_write(UC_X86_REG_SS, STK)
    mu.reg_write(UC_X86_REG_SP, 0xFF00 - 4)
    mu.mem_write((STK << 4) + 0xFF00 - 4, struct.pack("<HH", RET, MOD))
    for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_AX, 0)):
        mu.reg_write(r, v)
    mu.emu_start((MOD << 4) + labels["fl_tick"], (MOD << 4) + RET, count=2000000)
    st = S.new_system("kite", seed, nav=nav, enemy="picket")
    bad = f.differs(st, -1)
    if bad or not st.flags & S.SF_ENEMY:
        return bad or "rrsim's set-up spawned nothing", st
    if not frozen:
        st.flags &= ~S.SF_SKIRM & 0xFF
        f.put(st)
    bot = S.Bot(1)
    for i in range(n + 3):
        if i == n:
            st.result = S.RES_WON
            f.put(st)
        inp = bot(st) if st.flags & S.SF_ENEMY and not st.result else 0
        S.tick(st, inp)
        f.tick(inp)
        bad = f.differs(st, i)
        if bad:
            return bad, st
    return None, st


def by_hand(img, labels, flags, disp, n=1500):
    """A Skirmish block as rrsim.flee_selfcheck's _runner: a raider below
    its line, AI_FLEE, its drive charged, 1 km dead ahead; the player
    passive. -> (what differs or None, the ref state, the tick it jumped,
    the range then)"""
    f = Flt(img, labels)
    st = S._runner(2000, (S._runner(2000, 1).estat.hull_max >> 2) - 1, flags=flags, disp=disp)
    f.put(st)
    for i in range(n):
        r0 = st.range
        ev = S.tick(st, 0)
        f.tick(0)
        bad = f.differs(st, i)
        if bad:
            return bad, st, None, None
        if ev & S.EV_E_JUMP:
            return None, st, i, min(r0, st.range)
    return None, st, None, None


def main():
    import os88build
    import t_regulus_save as TS
    t0 = time.time()
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrflt.bin"), "rb").read()
    L = TS.mapped("apps/regulus/rrflt.asm", ["apps", "apps/regulus",
                                             os.path.join(t.dir, "rrgen")], img)
    bad = S.flee_selfcheck()
    check(not bad, "rrsim's flee_selfcheck: the raider flees below a quarter; a charged runner "
          "chased at 1 km does not jump, its countdown paused; a peaceful leave is not held; "
          "its red arm bites", "REGULUS-SPEC 17.8.4: %s" % bad)
    for case in CHASES:
        b, st, held, jr = chase(img, L, case)
        ok = b is None and st.result == case[4] and held > 0
        check(ok, "%s v %s s%d: the sim's block and the NAV block equal rrsim after every tick; "
              "held %d ticks inside ESCAPE_HU, %s" % (case[0], case[1], case[2], held,
                                                       S.RES_NAMES[st.result]),
              "REGULUS-SPEC 17.8.4: %s" % (b or "the end %s, held %d (want %s, held)"
                                            % (S.RES_NAMES[st.result], held,
                                               S.RES_NAMES[case[4]])))
        if jr is not None:
            check(jr >= S.ESCAPE_HU, "%s v %s s%d: the runner jumped at %d hu, beyond ESCAPE_HU"
                  % (case[0], case[1], case[2], jr), "REGULUS-SPEC 17.8.4: inside 2.5 km")
    b, st = skirm(img, L)
    check(b is None and st.result == S.RES_WON and st.flags & S.SF_ENEMY
          and st.flags & S.SF_SKIRM,
          "SETUP's SKIRMISH: FLT's set-up of SYS | SKIRM (KITE v PICKET) is "
          "rrsim.new_system(enemy=)'s, 300 ticks equal, and the fight's end FROZEN "
          "(the result stands, the enemy stays: flags %02X)" % st.flags,
          "REGULUS-SPEC 18.26.5: %s" % (b or "result %d flags %02X" % (st.result, st.flags)))
    b, st = skirm(img, L, frozen=False)
    check(b is None and st.result == S.RES_NONE and not st.flags & S.SF_ENEMY,
          "the control: the same flight without SF_SKIRM DISSOLVES at its end on both sides",
          "REGULUS-SPEC 12.8: %s" % (b or "result %d flags %02X" % (st.result, st.flags)))
    # RED ARM: fl_dissolves' FSF_SKIRM test made against 0 - the guest
    # dissolves a skirmish rrsim freezes
    pat = b"\xF6\x06" + struct.pack("<H", S.offs_of("flags")) + bytes([S.SF_SKIRM])
    at = [i for i in range(L["fl_dissolves"], L["fl_dissolves"] + 16) if img.startswith(pat, i)]
    if check(len(at) == 1, "fl_dissolves' test byte [FS_flags], FSF_SKIRM found once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 4] = 0
        check(skirm(bytes(red), L)[0] is not None,
              "RED ARM: FLT dissolving a skirmish's end parts from rrsim",
              "if not, the freeze is checked by nothing")
    for flags, disp, want, what in (
            (S.SF_ENEMY, 2, "out", "a hostile runner at 1 km"),
            (S.SF_ENEMY | S.SF_PROV, S.SPAWN_CIVIL | 2, "now", "a provoked civil that does not fight"),
            (S.SF_ENEMY | S.SF_PROV, S.SPAWN_CIVIL | S.SPAWN_FIGHTS, "out",
             "a provoked civil that fought, running")):
        b, st, at, jr = by_hand(img, L, flags, disp)
        if b is None and want == "now":
            ok = at is not None and at < 3 and jr < S.ESCAPE_HU
        elif b is None:
            ok = at is not None and jr >= S.ESCAPE_HU
        else:
            ok = False
        check(ok, "%s: equal rrsim every tick, jumped at tick %s, %s hu (%s)"
              % (what, at, jr, "at once, inside 2.5 km" if want == "now" else "past ESCAPE_HU"),
              "REGULUS-SPEC 17.8.4: %s" % (b or "jumped at %r, %r hu" % (at, jr)))
    # RED ARM: fd_flee's range test against FESCAPE_HU made against 0 (never
    # held) must part a chase
    pat = b"\x81\x3E"
    imm = struct.pack("<H", S.ESCAPE_HU)
    at = [i for i in range(L["fd_flee"], L["fd_end"])
          if img.startswith(pat, i) and img[i + 4:i + 6] == imm]
    if check(len(at) == 1, "fd_flee's cmp word [SC_r], FESCAPE_HU found once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 4:at[0] + 6] = b"\x00\x00"
        rb = chase(bytes(red), L, CHASES[0])[0]
        check(rb is not None, "RED ARM: FLT never holding the runner parts a chase",
              "if not, the hold is checked by nothing")
        if rb:
            print("t_regulus_flee: red arm (never held): %s" % rb)
    print("t_regulus_flee: %.0f s" % (time.time() - t0))
    done("t_regulus_flee")


if __name__ == "__main__":
    main()
