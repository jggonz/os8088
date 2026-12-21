#!/usr/bin/env python3
"""t_regulus_ait - Regulus Run's COMBAT BY TIER (REGULUS-SPEC 26.2-26.4,
RR_SIMVER 61) as ASSEMBLED in FLT (apps/regulus/rrflt.asm in a private
tree's rrflt.bin) equal the reference, tools/rrsim.py, BYTE FOR BYTE, on an
8086 emulated by unicorn (the row `regulus-ait-exact`).

Host only, no MartyPC. FLT's tick (fl_sim, entered by label: DS = STATE,
ES = the module) against rrsim.tick, the simulation's block and the NAV
block compared after EVERY tick, for fights flown by rrsim's ttk policies
(26.5) from a pending spawn record - so FLT's own fl_tspawn takes the
enemy at its tier, zeroing the pressure, the commitment and the parked
count:

  * every tier 0..7 flown ENGAGE (PRESSURE in and leaking, the COMMITMENT,
    TURN AND FIGHT's draw out of BREAK and EVADE, the flee line behind the
    resolve - a raider at tiers 0 and 7) and PARK (the parked count and
    the three answers: BORESIGHT at tiers 2-3, STRAFE at 4-6, STANDOFF at
    7), bolt-armed enemies at tiers 4+ (the LATERAL lead on the player's
    held turn), the tier's fire cone and missile chance;
  * each rule is SEEN in the reference over those flights (a turn-back
    taken, a parked answer flown, a lateral lead aimed, a flee), so a
    flight that never reached a rule does not pass for its proof;
  * RED ARMS, the image doctored at the table it reads: fs_ait's resolve,
    commit_t, turnback, park_t and lead bytes zeroed must each part a
    flight that uses them - the row can fail;
  * (RR_SIMVER 67, REGULUS-SPEC 26.13) THE TIER'S SKILL: fs_tskill is
    rrsim.TIER_SKILL; a beam that would hit MISSED under evade_ch (its
    draw) is seen, with the player moving and with a turn held (the jink);
    RED ARMS: fs_tskill's ev_max zeroed (no miss at all), its ev_sh made 15
    (the evasion term off: the base alone) and its duty made 0xFF (no trim)
    each part a flight;
  * (RR_SIMVER 73, REGULUS-SPEC 26.15) THE PERK JINK: flights with the
    player's PSP_JINK equal the reference (the evasion term x4); RED ARM:
    the reference at x2 parts from the guest;
  * (RR_SIMVER 74, REGULUS-SPEC 26.16) COMBAT BALANCE PASS 2: flights at
    tiers 4-7 with the player's ROUTING held BAL, SHD and WPN equal the
    reference - FRACTIONAL DAMAGE (fl_dmgt), the doubled and HELD
    extension, the shield delay's step by routing, the player's pitch x1.25
    (x1.5 at 74; RR_SIMVER 75);
  * (RR_SIMVER 77, REGULUS-SPEC 26.18) THE TAIL RULE: the heavies' flights
    (every CASES row) equal the reference with a TAILED ship seen to hold
    its ATTACK; RED ARM: the reference with RR_SIMVER 75's rules (TAIL_RULE
    off) parts a heavy's flight from the guest. (RR_SIMVER 80, 26.19) THE
    SLOW SHIP FIGHTS: a slow ship's close CIRCLE seen turning to ATTACK;
    RED ARM: RR_SIMVER 78's rules (SLOW_RULE off) part a flight. THE
    END TIER S: END flights (a spawn whose ship byte carries SPAWN_END)
    equal the reference - etier 8, the row's own profile over the spawn's,
    no flee; RED ARMS: fs_tscale's S row doctored to tier 7's, and the
    reference reading the bit as nothing (SPAWN_END 0), each part one;
    RED ARMS, the reference's rule taken out, each part a flight from the
    guest: the carry (FRAC_CARRY), the hit's scaling (FRAC_RULE), the
    doubling (EXT_RULE), the hold (EXT_HELD - and with it off TURN AND
    FIGHT is seen again: under the hold no tier's row reaches it, its
    commitment outlasting the break's turn, 26.16), the step by routing
    (ROUTE_DSTEP 3 3 3), the pitch (PITCH_RULE), and the pitch at 74's
    x1.5 (PITCH_MASK 1: the guest's own mask is 75's).

    python3 tests/unit/t_regulus_ait.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrsim as S                                           # noqa: E402
from t_regulus_flee import Flt                              # noqa: E402

N = S.SHIP_NAMES.index
# (fit band, fit index, enemy, profile, tier, seed, policy, ticks)
CASES = [
    ("EARLY", 0, "fighter", 0, 0, 3, "ENGAGE", 2500),
    ("EARLY", 1, "raider", 2, 0, 5, "ENGAGE", 4000),
    ("EARLY", 1, "talon", 0, 1, 2, "ENGAGE", 2500),
    ("EARLY", 0, "prowler", 0, 2, 4, "PARK", 2500),
    ("EARLY", 0, "picket", 0, 1, 1, "JOUST", 2500),    # (67: evasion at speed, a jink)
    ("MID", 1, "cutter", 0, 3, 3, "PARK", 2500),
    ("MID", 0, "jalopy", 1, 3, 6, "ENGAGE", 2500),
    ("MID", 1, "frigate", 1, 4, 2, "ENGAGE", 2500),
    ("MID", 0, "gunship", 1, 4, 7, "PARK", 2500),
    ("LATE", 1, "picket", 0, 5, 1, "PARK", 2500),
    ("LATE", 0, "magpie", 2, 6, 3, "ENGAGE", 2500),
    ("LATE", 1, "warden", 1, 6, 5, "PARK", 2500),
    ("END", 1, "frigate", 0, 7, 4, "PARK", 2500),
    ("END", 0, "raider", 2, 7, 2, "ENGAGE", 3000),
    ("END", 1, "bigbox", 0, 7, 6, "ENGAGE", 2500),
    ("MID", 0, "gunship", 1, 4, 2, "ENGAGE", 2500),    # (RR_SIMVER 76: the cases above
]                                                       # aim two LATERAL leads, this a third)
# (RR_SIMVER 73, REGULUS-SPEC 26.15) the perk JINK flown: the player's block
# with PSP_JINK, its evasion term << JINK_SH (x4) in both
JINKS = [
    ("EARLY", 0, "picket", 0, 1, 1, "JOUST", 2500, True),
    ("MID", 0, "prowler", 0, 3, 2, "JOUST", 2500, True),
]
# (RR_SIMVER 74, REGULUS-SPEC 26.16) COMBAT BALANCE PASS 2: (..., jink, the
# player's ROUTING held)
PASS2 = [
    ("MID", 0, "picket", 0, 4, 1, "ENGAGE", 2500, False, S.ROUTE_BAL),
    ("MID", 1, "prowler", 0, 5, 2, "ENGAGE", 2500, False, S.ROUTE_SHD),
    ("LATE", 0, "cutter", 0, 6, 3, "ENGAGE", 2500, False, S.ROUTE_WPN),
    ("LATE", 1, "fighter", 0, 7, 1, "JOUST", 2500, False, S.ROUTE_SHD),
    ("MID", 1, "prowler", 0, 6, 2, "ENGAGE", 2500, False, S.ROUTE_BAL),   # (the hold's
]                                       # red arm: two turn-backs in its extension)


# (RR_SIMVER 77, REGULUS-SPEC 26.18) THE END TIER: (band, fit, enemy, the
# spawn's profile - the row's own is flown -, 'S', seed, policy, ticks)
ENDS = [
    ("LATE", 0, "talon", 0, "S", 3, "ENGAGE", 3000),
    ("END", 1, "raider", 0, "S", 2, "ENGAGE", 3000),
    ("MID", 0, "gunship", 2, "S", 5, "ENGAGE", 3000),
    ("END", 0, "picket", 1, "S", 1, "PARK", 2500),
]


class Seen(object):
    """What the reference did over the flights: the rules exercised."""

    def __init__(self):
        self.turn = self.park = self.lat = self.flee = self.evade = 0
        self.miss = self.miss_mv = self.miss_jink = 0
        self.modes = set()
        self.tiers = set()
        self.tail = self.ahold = 0      # (26.18) TAILED decisions
        self.catk = 0                   # (26.19) a SLOW ship's CIRCLE -> ATTACK


def flight(img, labels, case, seen=None):
    """-> what differs or None, the ref state"""
    band, fi, enemy, prof, tier, seed, policy, n = case[:8]
    fit = S.ttk_fits()[band][fi]
    f = Flt(img, labels)
    st = S._new_player(fit, seed)
    if case[8:] and case[8]:            # (26.15) the perk JINK
        st.pstat.profile |= S.PSP_JINK
    if case[9:]:                        # (26.16) the ROUTING held
        st.proute = case[9]
    d = S.draw(st)
    end = tier == "S"                   # (26.18) an END ship: SPAWN_END
    S.spawn_record(st, N(enemy) | (S.SPAWN_END if end else 0), prof,
                   ((d - 128) * 12, ((d & 15) - 8) * 40, 4000), 0, 7 if end else tier)
    f.put(st)                           # the record PENDING: both take it
    bot = S.Bot(1)
    lat0 = S.LEAD_RULE
    keep = S.evaded

    def evaded(st, inp):                # (67) count the reference's misses
        m = keep(st, inp)
        if m and seen is not None:
            seen.miss += 1
            seen.miss_mv += bool(st.pspeed)
            seen.miss_jink += bool(st.pspeed and inp & 0x0F)
        return m
    S.evaded = evaded
    try:
        return _flight(f, st, fit, bot, enemy, tier, seed, policy, n, seen, lat0)
    finally:
        S.evaded = keep


def _flight(f, st, fit, bot, enemy, tier, seed, policy, n, seen, lat0):
    for i in range(n):
        inp = S.ttk_input(st, policy, bot) if st.flags & S.SF_ENEMY else 0
        ai0 = st.ai
        t0 = st.ai_timer
        tl = (st.flags & S.SF_ENEMY and st.cyc % 3 == 2 and st.T[2] < 0
              and S.slower(st))         # (a phase-2 decision ahead, TAILED)
        nb = sum(1 for b in st.bolt if b.life)
        S.tick(st, inp)
        f.tick(inp)
        if seen is not None and st.flags & S.SF_ENEMY:
            a = S.ait_row(st)
            seen.tiers.add(st.etier)
            if ai0 in (S.AI_BREAK, S.AI_EVADE) and st.ai == S.AI_ATTACK and st.hit_age < st.prof.hit_mem:
                seen.turn += 1
            if a.park_t and st.ppark >= a.park_t and a.park_mode:
                seen.park += 1
                seen.modes.add(a.park_mode)
            if st.ai == S.AI_FLEE and ai0 != S.AI_FLEE:
                seen.flee += 1
            if st.ai == S.AI_EVADE and ai0 != S.AI_EVADE:
                seen.evade += 1
            if tl and ai0 == st.ai:     # (26.18) the clock held, tailed
                seen.tail += 1
                seen.ahold += st.ai == S.AI_ATTACK and st.ai_timer == t0
            if (ai0 == S.AI_CIRCLE and st.ai == S.AI_ATTACK and t0 > 1
                    and S.slower(st) and st.estat.turn_k >= S.HEAVY_K):  # (26.19)
                seen.catk += 1
            if (a.lead and inp & 0x0F and st.events & S.EV_E_BOLT
                    and sum(1 for b in st.bolt if b.life) > nb):
                seen.lat += 1
        bad = f.differs(st, i)
        if bad:
            return "%s v %s t%s s%d %s: %s" % (fit["name"], enemy, tier, seed, policy, bad), st
        if st.result:
            break
    assert S.LEAD_RULE == lat0
    return None, st


def tsv_problems(img, labels):
    """(RR_SIMVER 70, REGULUS-SPEC 26.14) FLT's fl_tsv, entered by label,
    against rrsim.tier_scaled for every tier, every stepped field and v 0..
    300 (and the hull and shield rows' to 2,000 by 7s) -> the failures."""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_DI
    from t_regulus_flee import MOD, STATE, STK, RET
    from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DS,
                                   UC_X86_REG_ES, UC_X86_REG_SP, UC_X86_REG_SS)
    import struct
    f = Flt(img, labels)
    mu = f.mu
    bad = []
    for fld in S.TS_STEPPED:
        vs = list(range(301)) + (list(range(301, 2001, 7)) if fld < 2 else [])
        for t in range(S.TIER_MAX + 1):
            for v in vs:
                mu.reg_write(UC_X86_REG_SS, STK)
                mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
                mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
                for r, x in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, STATE), (UC_X86_REG_ES, MOD),
                             (UC_X86_REG_AX, v),
                             (UC_X86_REG_SI, labels["fs_tscale"] + 4 * t + fld),
                             (UC_X86_REG_DI, labels["fs_tscale"] + fld)):
                    mu.reg_write(r, x)
                mu.emu_start((MOD << 4) + labels["fl_tsv"], (MOD << 4) + RET, count=20000)
                g, w = mu.reg_read(UC_X86_REG_AX), S.tier_scaled(v, t, fld)
                if g != w:
                    bad.append("field %d tier %d v %d: guest %d, rrsim %d" % (fld, t, v, g, w))
    return bad


def patched_skill(img, labels, field, value):
    """The image with every tier's `field` in fs_tskill set to `value`."""
    red = bytearray(img)
    at = labels["fs_tskill"] + S.TS_SKILL.index(field)
    for t in range(S.TIER_MAX + 1):
        red[at + 4 * t] = value
    return bytes(red)


def patched(img, labels, field, value=0):
    """The image with every tier's `field` in fs_ait set to `value`."""
    red = bytearray(img)
    at = labels["fs_ait"] + S.AIT_FIELDS.index(field)
    for t in range(S.TIER_MAX + 1):
        red[at + 8 * t] = value
    return bytes(red)


def main():
    import os88build
    import t_regulus_save as TS
    t0 = time.time()
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrflt.bin"), "rb").read()
    L = TS.mapped("apps/regulus/rrflt.asm", ["apps", "apps/regulus",
                                             os.path.join(t.dir, "rrgen")], img)
    check(img[L["fs_ait"]:L["fs_ait"] + 8 * len(S.AIT)] == bytes(v for r in S.AIT for v in r),
          "FLT's fs_ait is rrsim.AIT, %d bytes" % (8 * len(S.AIT)),
          "REGULUS-SPEC 26.2: the table is emitted, never typed twice")
    check(img[L["fs_tscale"]:L["fs_tscale"] + 4 * len(S.TIER_SCALE)]
          == bytes(v for r in S.TIER_SCALE for v in r),
          "FLT's fs_tscale is rrsim.TIER_SCALE (wave A2, 26.6)")
    check(img[L["fs_tskill"]:L["fs_tskill"] + 4 * len(S.TIER_SKILL)]
          == bytes(v for r in S.TIER_SKILL for v in r),
          "FLT's fs_tskill is rrsim.TIER_SKILL (RR_SIMVER 67, 26.13)")
    check(img[L["fs_tstep"]:L["fs_tstep"] + 4 * len(S.TIER_STEP)]
          == bytes(v for r in S.TIER_STEP for v in r),
          "FLT's fs_tstep is rrsim.TIER_STEP (RR_SIMVER 70, 26.14)")
    # THE TIER'S MINIMUM STEP (RR_SIMVER 70, 26.14): fl_tsv is tier_scaled
    # for every tier, field and v; RED ARM: fs_tstep zeroed (the step's
    # rank gone) parts it - a tier-7 2-damage beam among the failures
    tb = tsv_problems(img, L)
    check(not tb, "FLT's fl_tsv is rrsim.tier_scaled (every tier, hull/shield, v 0-300 "
          "and the hull rows to 2,000): %d differ %s" % (len(tb), tb[:3]),
          "REGULUS-SPEC 26.14: the guest's minimum step is the reference's")
    red = bytearray(img)
    red[L["fs_tstep"]:L["fs_tstep"] + 4 * len(S.TIER_STEP)] = bytes(4 * len(S.TIER_STEP))
    tb = tsv_problems(bytes(red), L)
    raw = (2 * S.TIER_SCALE[7][0]) >> 6     # (RR_SIMVER 74, 26.16: the step is
    check(any(x.startswith("field 0 tier 7 v 2: guest %d, rrsim %d"   # hull's and
                           % (raw, S.tier_scaled(2, 7, 0))) for x in tb),  # shield's)
          "RED ARM: fs_tstep zeroed in the image parts fl_tsv from tier_scaled (%d differ: a "
          "tier-7 hull of 2 %d, not %d)" % (len(tb), raw, S.tier_scaled(2, 7, 0)),
          "if not, the step is checked by nothing")
    seen = Seen()
    for case in CASES:
        b, st = flight(img, L, case, seen)
        check(b is None, "%s %d v %s t%d s%d %s: both blocks equal rrsim after every tick "
              "(%d ticks, %s)" % (case[0], case[1], case[2], case[4], case[5], case[6], st.tick,
                                  S.RES_NAMES[st.result]),
              "REGULUS-SPEC 26.2-26.4, 12.2: FLT's fl_decide / fl_efire / fl_dmge are rrsim's: %s"
              % b)
    print("t_regulus_ait: seen - turn-backs %d, parked decisions %d (modes %s), lateral leads %d, "
          "flees %d, evades %d" % (seen.turn, seen.park, sorted(seen.modes), seen.lat, seen.flee,
                                   seen.evade))
    check(seen.tiers == set(range(S.TIER_MAX + 1)), "every tier flown: %s" % sorted(seen.tiers))
    # (RR_SIMVER 74, 26.16) THE EXTENSION HELD: no turn-back in a BREAK's
    # extension, and every tier with a turnback (3-7) commits to a state
    # for longer than the break's turn - so none is seen here; the PASS2
    # red arm below (EXT_HELD off) is where TURN AND FIGHT is flown
    check(seen.turn == 0, "TURN AND FIGHT under the held extension: %d turn-backs (none: the "
          "commitment outlasts the break's turn at every tier with a turnback)" % seen.turn)
    check(seen.modes == {S.PM_BORESIGHT, S.PM_STRAFE, S.PM_STANDOFF},
          "every PARK answer flown: %s (%d decisions answered)" % (sorted(seen.modes), seen.park))
    check(seen.lat >= 3, "the LATERAL lead aimed: %d bolts fired at a turning player" % seen.lat)
    check(seen.flee >= 1, "the flee line taken under pressure: %d" % seen.flee)
    check(seen.evade >= 1, "EVADE drawn under pressure: %d" % seen.evade)
    print("t_regulus_ait: seen - beams missed %d (the player moving %d, turning %d)"
          % (seen.miss, seen.miss_mv, seen.miss_jink))
    check(seen.miss >= 5 and seen.miss_mv >= 3 and seen.miss_jink >= 1,
          "THE MISS seen (26.13): %d beams that would hit missed, %d with the player moving, "
          "%d turning" % (seen.miss, seen.miss_mv, seen.miss_jink))
    # (RR_SIMVER 73, 26.15) THE PERK JINK: FLT's evasion term << FJINK_SH
    # is rrsim's << JINK_SH; RED ARM: the reference at x2 (RR_SIMVER 72's)
    # parts from the guest's x4
    js = Seen()
    for case in JINKS:
        b, st = flight(img, L, case, js)
        check(b is None, "JINK %s v %s t%d s%d %s: both blocks equal rrsim after every tick (%d "
              "ticks, %s)" % (case[0], case[2], case[4], case[5], case[6], st.tick,
                              S.RES_NAMES[st.result]), "26.15: FLT's fl_miss is evade_ch: %s" % b)
    check(js.miss_mv >= 3, "JINK: %d beams missed a moving player" % js.miss_mv,
          "a JINK flight that never missed proves nothing about the shift")
    keep = S.JINK_SH
    S.JINK_SH = 1
    try:
        parted = [c for c in JINKS if flight(img, L, c)[0] is not None]
    finally:
        S.JINK_SH = keep
    check(parted, "RED ARM: the reference's JINK at x2 parts %d of %d JINK flights from the "
          "guest's x%d" % (len(parted), len(JINKS), 1 << S.JINK_SH),
          "if not, the guest's JINK shift is checked by nothing")
    # RED ARMS: the image's table doctored where FLT reads it
    eng = [c for c in CASES if c[6] == "ENGAGE"]
    for field, cases, what in (
            ("resolve", eng, "the PRESSURE gate on EVADE and the flee line"),
            ("commit_t", eng, "the COMMITMENT"),
            ("park_t", [c for c in CASES if c[6] == "PARK" and c[4] >= 2], "the park answers"),
            ("lead", [c for c in CASES if c[4] >= 4], "the lateral lead")):
        red = patched(img, L, field)
        parted = [c for c in cases if flight(red, L, c)[0] is not None]
        check(parted, "RED ARM: fs_ait's %s zeroed in the image parts %d of %d flights (%s)"
              % (field, len(parted), len(cases), what),
              "if not, %s is checked by nothing" % what)
    # RED ARMS (67): fs_tskill doctored - no miss at all, the evasion term
    # off (ev_sh 15: the base alone), no duty trim
    beam = [c for c in CASES if c[2] in ("picket", "prowler", "raider", "fighter")]
    for field, value, cases, what in (
            ("ev_max", 0, beam, "THE MISS"),
            ("ev_sh", 15, [c for c in beam if c[6] != "PARK"], "the EVASION term"),
            ("duty", 0xFF, [c for c in CASES if c[4] <= 2], "the duty trim")):
        red = patched_skill(img, L, field, value)
        parted = [c for c in cases if flight(red, L, c)[0] is not None]
        check(parted, "RED ARM: fs_tskill's %s made %d in the image parts %d of %d flights (%s)"
              % (field, value, len(parted), len(cases), what),
              "if not, %s is checked by nothing" % what)
    # (RR_SIMVER 74, REGULUS-SPEC 26.16) COMBAT BALANCE PASS 2: the flights
    # equal, then each rule taken out of the REFERENCE parts one from the
    # guest
    for case in PASS2:
        b, st = flight(img, L, case)
        check(b is None, "PASS 2 %s %d v %s t%d s%d %s %s: both blocks equal rrsim after every "
              "tick (%d ticks, %s)" % (case[0], case[1], case[2], case[4], case[5], case[6],
                                       S.ROUTE_NAMES[case[9]], st.tick, S.RES_NAMES[st.result]),
              "26.16: FLT's fl_dmgt, fl_tspawn's doubling, fl_decide's hold, the routed "
              "delay and the pitch are rrsim's: %s" % b)
    for nm, val, cases, what in (
            ("FRAC_CARRY", False, PASS2, "the damage carry"),
            ("FRAC_RULE", False, PASS2, "the hit's scaling"),
            ("EXT_RULE", False, PASS2, "the extension doubled"),
            ("EXT_HELD", False, PASS2, "the extension held"),
            ("ROUTE_DSTEP", (3, 3, 3), [c for c in PASS2 if c[9] != S.ROUTE_BAL],
             "the shield delay's step by routing"),
            ("PITCH_RULE", False, PASS2, "the pitch x1.25"),
            ("PITCH_MASK", 1, PASS2, "the pitch x1.25, not 74's x1.5")):
        keep = getattr(S, nm)
        setattr(S, nm, val)
        tb = Seen()
        try:
            parted = [c for c in cases if flight(img, L, c, tb)[0] is not None]
        finally:
            setattr(S, nm, keep)
        check(parted, "RED ARM: the reference without %s (%s %r) parts %d of %d PASS 2 flights "
              "from the guest" % (what, nm, val, len(parted), len(cases)),
              "if not, %s is checked by nothing" % what)
        if nm == "EXT_HELD":
            check(tb.turn >= 1, "TURN AND FIGHT flown with the hold off: %d turn-backs" % tb.turn,
                  "the hold's red arm must reach the draw it gates")
    # RED ARM (A2): fs_tscale's hull scale of every tier made the formula's -
    # the spawn's hull is the table's, so the flights part
    red = bytearray(img)
    for t, row in enumerate(S.TIER_SCALE_FORMULA):
        red[L["fs_tscale"] + 4 * t] = row[0]
    parted = [c for c in CASES if flight(bytes(red), L, c)[0] is not None]
    check(len(parted) >= len(CASES) - 2, "RED ARM: fs_tscale's hull rows doctored to the old "
          "formula part %d of %d flights (the TIER SCALE)" % (len(parted), len(CASES)),
          "if not, the tier scale is checked by nothing")
    # (RR_SIMVER 77, REGULUS-SPEC 26.18) THE TAIL RULE: seen in the CASES'
    # flights (a TAILED ship's ATTACK clock held - its extension's hold is
    # gone, 26.19), and RR_SIMVER 75's rules in the reference part a flight
    # from the guest. (RR_SIMVER 80, 26.19) THE SLOW SHIP FIGHTS: a slow
    # ship's CIRCLE seen turning to ATTACK inside break_r x 8, and RR_SIMVER
    # 78's rules (SLOW_RULE off) part a flight
    print("t_regulus_ait: seen - tailed decisions %d (ATTACK held %d); a slow ship's CIRCLE "
          "turned to ATTACK %d" % (seen.tail, seen.ahold, seen.catk))
    check(seen.ahold >= 1 and seen.catk >= 1, "THE TAIL RULE and THE SLOW SHIP flown: a tailed "
          "ATTACK's clock held %d times, a slow ship's close CIRCLE turned to ATTACK %d times"
          % (seen.ahold, seen.catk),
          "a flight set that never reached the rule does not pass for its proof")
    for nm, what in (("TAIL_RULE", "RR_SIMVER 75's rules"), ("SLOW_RULE", "RR_SIMVER 78's rules")):
        keep = getattr(S, nm)
        setattr(S, nm, False)
        try:
            parted = [c for c in CASES if flight(img, L, c)[0] is not None]
        finally:
            setattr(S, nm, keep)
        check(parted, "RED ARM: the reference with %s (%s off) parts %d of %d flights from the "
              "guest" % (what, nm, len(parted), len(CASES)),
              "if not, %s is checked by nothing" % nm)
    # THE END TIER S: END flights equal the reference (etier 8, the row's
    # own profile, no flee); RED ARMS: fs_tscale's S row made tier 7's in
    # the image, and the reference reading SPAWN_END as nothing
    es = Seen()
    for case in ENDS:
        b, st = flight(img, L, case, es)
        check(b is None and st.etier == S.TIER_END
              and st.prof.attack_r == S.PROFILES[S.ENEMY_SHIPS[case[2]]["profile"]]["attack_r"]
              and st.prof.flee_shift == 0,
              "END %s v %s s%d %s: both blocks equal rrsim after every tick (%d ticks, %s), at "
              "the END tier %d, its row's own profile, no flee" % (case[0], case[2], case[5],
                                                                   case[6], st.tick,
                                                                   S.RES_NAMES[st.result],
                                                                   st.etier),
              "26.18: FLT's fl_tspawn reads SPAWN_END as rrsim's take_spawn: %s" % b)
    check(es.tiers == {S.TIER_END}, "the END flights flown at S alone: %s" % sorted(es.tiers))
    red = bytearray(img)
    red[L["fs_tscale"] + 4 * S.TIER_END:L["fs_tscale"] + 4 * S.TIER_END + 4] = bytes(
        S.TIER_SCALE[S.TIER_MAX])
    parted = [c for c in ENDS if flight(bytes(red), L, c)[0] is not None]
    check(len(parted) == len(ENDS), "RED ARM: fs_tscale's S row made tier 7's in the image parts "
          "%d of %d END flights (the END tier read)" % (len(parted), len(ENDS)),
          "if not, the S row is read by nothing")
    parted = [c for c in CASES if flight(bytes(red), L, c)[0] is not None]
    check(not parted, "...and no ordinary flight (%d parted): the S row is the END spawns' "
          "alone" % len(parted))
    S.END_RULE = False                  # (the bit read as nothing)
    try:
        parted = [c for c in ENDS if flight(img, L, c)[0] is not None]
    finally:
        S.END_RULE = True
    check(len(parted) == len(ENDS), "RED ARM: the reference reading SPAWN_END as nothing parts "
          "%d of %d END flights from the guest" % (len(parted), len(ENDS)),
          "if not, the END bit is checked by nothing")
    print("t_regulus_ait: %.0f s" % (time.time() - t0))
    done("t_regulus_ait")


if __name__ == "__main__":
    main()
