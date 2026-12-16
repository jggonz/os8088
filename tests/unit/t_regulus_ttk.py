#!/usr/bin/env python3
"""t_regulus_ttk - Regulus Run's TIME TO KILL measure (docs/REGULUS-SPEC.md
26.5, wave A0) measures what it says, on the host (the row `regulus-ttk`).

Host only, no build, no emulator. `rrsim.py ttk` is the instrument every
combat balance is read off, so this row holds the instrument itself:

  * `new_state` from a SHIP RECORD (rrship's dict: class, parts, upgrades,
    utilities) flies exactly the stat block rrship.derive_ship makes of the
    record, and the record's utilities' tick kinds (ship_putil) - for every
    band's fit in rrsim.ttk_fits;
  * a fight is a function of its arguments: the same matchup and seed twice
    gives the same ticks, result and damage; another seed does not;
  * the POLICIES do what they say: PARK holds the player's speed at 0
    (after the brake), JOUST at its top speed, PASSIVE never fires (the
    enemy's hull and shield untouched);
  * THE GREEN ARM (wave A1, RR_SIMVER 61; A2, 62): with the AI tier table
    on, the exploit rule HOLDS at MID, LATE and END, pooled and class by
    class; the tier scale puts every band's median and 90th inside the
    acceptance table (MEETS; flown by the reference pilot - 26.17's PERSON
    since 2026-12-14, 26.12's HUMAN before; MID, LATE and END re-targeted by
    the combat balance pass, 26.15); and
    a red arm - the MID tiers' rows read as today's (AIT_OFF) - fails MID
    alone, END untouched;
  * THE PERSON (26.17) is the default reference pilot (factor PERSON_K),
    the BOT and the HUMAN still there; a KITE turning x1.92 (pitch 2.4x) makes the PERSON
    overshoot more and win OV_WON points fewer fights - RED ARM: the BOT on
    the same fits loses nothing (it brakes on the target to the tick);
  * THE HUMAN REFERENCE PILOT (26.12) is DAMPED: across
    0.15-0.35 s of lag (HUMAN_LAG 6..13 ticks) it finishes every EARLY fight
    (no timeout), its input word changes at most once in HUMAN_GAP ticks,
    and the BOT pilot is still there at HUMAN_K; RED ARM: the undamped lag
    probe (LAG, 26.11's sketch) at 0.33 s oscillates and caps out;
  * THE RED ARM, the check's own: under today's AI (RR_SIMVER 60's - no AI
    tier table, or with it AIT_RULE off) the exploit rule FAILS at MID, LATE
    and END: parking is not punished, and the check can see it;
  * THE OWNER'S MINUTE (RR_SIMVER 81, 26.5.1): a FLINT graded up the
    ladder (rrsim.ttk_ladder: EARLY stock, MID 2, LATE 4, END 5), the rack
    carried between fights, fights EARLY, MID and LATE in TTK_MINUTE's
    40-90 human s on the median and an END fight in 15-40 (three a battle);
    RED ARM: the LATE fights un-graded run over 90; the bands' own table
    (MEETS) re-targeted to the minute (MID and LATE 25-90, END 10-45);
  * COMBAT BALANCE PASS 1 (RR_SIMVER 73, 26.15): TIER_SKILL holds its rules
    (the duty trim monotone, a base miss at every tier, the evasion live) -
    RED ARM: RR_SIMVER 72's table is refused; UPGRADES HELP - each of TURN,
    SPEED and RATE+POWER at grade 3 wins more, loses less or takes less
    of a MID fight than a stock WREN's (rrsim's balance bench), TURN keeps
    the enemy on screen longer, and SHIELD CAPACITY and JINK buy time under
    fire (PASSIVE); RED ARM: RR_SIMVER 72's SPEED grades do not help a MID
    fight by that measure where the grades built do (RR_SIMVER 78; a won
    gap of 8-10 points until 77).

    python3 tests/unit/t_regulus_ttk.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402

SEEDS = 6                   # rrsim.TTK_CHECK_SEEDS: the check's own count
MIN_SEEDS = 6               # (RR_SIMVER 81) THE OWNER'S MINUTE's chains a fit (CARRY_N fights each)
LATE_BANDS = ["MID", "LATE", "END"]
# (RR_SIMVER 77, REGULUS-SPEC 26.18) the bands whose exploit the AI tier
# table is what punishes: not END - its NIMBLE rosters at the END tier kill
# a parked player under any AI table (AIT_RULE off: END's PARK still lost
# most of its fights), so its red arm has no exploit left to show
RED_BANDS = ["MID", "LATE"]
GREEN_BANDS = ["MID", "LATE", "END"]     # (A1 held MID and END; A2's tier
                                    # scale lengthened LATE's fights enough)
# the time targets each band MEETS, in human seconds, flown by the reference
# pilot (26.17's PERSON; 26.12's HUMAN until 2026-12-14): every band's median and 90th (26.15: the combat
# balance pass re-targeted MID, LATE and END - an upgraded fit's fight is
# decided, not outlasted - and LATE and END meet theirs)
MEETS = {"EARLY": ("med", "p90"), "MID": ("med", "p90"), "LATE": ("med", "p90"),
         "END": ("med", "p90")}


def fly(fit, row, prof, tier, seed, policy, n):
    """`n` ticks of a ttk fight -> the state (rrsim.ttk_fight's loop, the
    state kept)."""
    st = S._new_player(fit, seed)
    d = S.draw(st)
    S.spawn_record(st, row, prof, ((d - 128) * 12, ((d & 15) - 8) * 40, 4000), 0, tier)
    S.take_spawn(st)
    bot = S.Bot(1)
    hist = []
    st.fired = 0
    for _ in range(n):
        if st.result:
            break
        S.tick(st, S.ttk_input(st, policy, bot))
        hist.append(st.pspeed)
        if st.events & (S.EV_P_BEAM | S.EV_P_BOLT) or st.events2 & S.EV2_P_MSL:
            st.fired += 1
    return st, hist


UP_ROWS = ("picket", "prowler", "raider", "lantern")
UP_TIERS = (3, 4)
UP_SEEDS = 4
UP_WON = 10                 # points of won share an upgrade must add...
UP_DMG = 5                  # ...or points of the pool's damage it must save
UP_RATE = 0.9               # PASSIVE: the share of the pool taken a minute x this...
UP_EHIT = 15                # ...or points of the enemy's beam shots that hit
UP_SCR = 10                 # TURN5 (the old TURN3, 12.7.5.3): points of the fight the enemy is on screen


OV_ROWS = ("picket", "prowler", "raider", "lantern")     # (26.17) the overshoot probe
OV_TIERS = (3,)
OV_SEEDS = 3
OV_WON = 20                 # points of won share the fast turn costs the PERSON


UP_TTD = 36 * 120           # PASSIVE fights: two minutes at most
UP_ARMS = ("TURN5", "SPEED5", "RATE5+PWR5")     # judged on the fight (ENGAGE)
UP_GUARDS = ("SHLD CAP5", "JINK")               # judged on the time bought (PASSIVE)


HV_ROWS = ("gunship", "frigate", "atlas", "warden")     # (26.18) the tail rule's floor
HV_TIERS = (5, 6, 7)
HV_SEEDS = 3
HV_CAP = 36 * 180           # three minutes a fight: a rate, not a result
HV_FLOOR = 5.0              # shots a minute (measured: RR_SIMVER 75 3.8, 76 6.5, 80 9.5)
HV_AWAY = 70.0              # (26.19) % of a fight the player may sit behind a heavy
                            # (measured at 80: WREN 60.5, KITE 60.9; RR_SIMVER 78's
                            # rules 77.2, 94.9)


def heavy_bench(cls="WREN"):
    """(26.18) the heavies against a stock `cls`, PERSON-flown, at HV_TIERS,
    pooled -> rrsim.bal_sum (efpm: every mount's shots a minute; away: the
    share of the ticks the player was behind the heavy, 26.19)"""
    out = S.bal_run([(cls, S.bal_fit(cls), False)], HV_ROWS, HV_TIERS, HV_SEEDS,
                    min(4, os.cpu_count() or 1), "ENGAGE", HV_CAP)
    return S.bal_sum([o for v in out.values() for o in v])


def heavy_fire():
    """(26.18) the heavies' fire at a stock WREN: shots a minute, pooled"""
    return heavy_bench()["efpm"]


def helps(e, st0):
    """An agility or weapon upgrade's fight (ENGAGE) against the stock
    one's: more won, fewer lost, or less of the pool taken. (RR_SIMVER 78:
    with the LURCHER at 100 the stock WREN loses under UP_WON points of its
    MID fights - 9% - so NONE lost, where the stock loses some, is as far
    as fewer lost can go: SPEED5 loses 0%, its won share level with the
    stock's, the rest the runners it does not catch. At 79, the LURCHER at
    60, the stock loses 16% again and SPEED5 0%: the plain step holds; the
    floor is kept for a stock that loses little.)"""
    return (e["won"] >= st0["won"] + UP_WON
            or e["lost"] <= max(0, st0["lost"] - UP_WON) < st0["lost"]
            or e["dmg"] <= st0["dmg"] - UP_DMG)


def buys_time(e, st0):
    """A shield or evasion upgrade (PASSIVE, the enemy's time to kill):
    the share of the pool taken a minute at most UP_RATE of the stock's, or
    the enemy's beams hitting UP_EHIT points less often (JINK's own term:
    bolts and missiles are not beams)."""
    return e["rate"] <= st0["rate"] * UP_RATE or e["ehit"] <= st0["ehit"] - UP_EHIT


def upgrade_effects(names=None, policy="ENGAGE"):
    """rrsim's balance bench (26.15) at MID: the WREN with a FLINT, alone and
    with each upgrade at grade 3 -> {name: rrsim.bal_sum}. PASSIVE: the
    enemy's time to kill it (capped at UP_TTD ticks)."""
    fits = [f for f in S.bal_fits("wren") if names is None or f[0] in names]
    if names is not None:
        fits = [S.bal_fits("wren")[0]] + fits
    out = S.bal_run(fits, UP_ROWS, UP_TIERS, UP_SEEDS, min(4, os.cpu_count() or 1), policy,
                    UP_TTD if policy == "PASSIVE" else S.TTK_CAP)
    return {n: S.bal_sum([o for r in UP_ROWS for t in UP_TIERS for o in out[(n, r, t)]])
            for n, _f, _j in fits}


def exploit_fails(out, band):
    """-> whether the band's exploit rule fails (any line of ttk_exploit)."""
    return bool(S.ttk_exploit(band, out))


def main():
    t0 = time.time()
    fits = S.ttk_fits()
    # --- new_state from a ship record ---------------------------------------
    for band, fl in sorted(fits.items()):
        for fit in fl:
            st = S._new_player(fit, 1)
            want = R.derive_ship(fit)
            buf = bytearray()
            S._pack_into(buf, st.pstat, S.STAT)
            eq(bytes(buf), want, "%s %s: the stat block flown is rrship.derive_ship's of the "
               "record" % (band, fit["name"]),
               "REGULUS-SPEC 26.5: ttk measures the RUN's ships - a record's class, fit, "
               "upgrades and utilities, not a host preset")
            eq(st.putil, R.ship_putil(fit), "%s %s: its utilities' tick kinds" % (band, fit["name"]))
    w, c = fits["MID"][0], fits["MID"][1]
    check(S._new_player(w, 1).pstat.w[0].kind != S._new_player(fits["EARLY"][0], 1).pstat.w[0].kind
          or S._new_player(w, 1).pstat.w[0].cool != S._new_player(fits["EARLY"][0], 1).pstat.w[0].cool,
          "the MID fit's gun is not the EARLY fit's (the record's part is read)",
          "the control: a record whose parts were ignored would fly the stock gun everywhere")
    # --- determinism ---------------------------------------------------------
    a = S.ttk_fight(c, S.SHIP_NAMES.index("talon"), 0, 3, 5, "ENGAGE")
    b = S.ttk_fight(c, S.SHIP_NAMES.index("talon"), 0, 3, 5, "ENGAGE")
    d = S.ttk_fight(c, S.SHIP_NAMES.index("talon"), 0, 3, 6, "ENGAGE")
    eq(a, b, "a ttk fight twice from the same arguments is the same fight")
    check(a != d, "another seed is another fight", "the control for the line above")
    # --- the policies --------------------------------------------------------
    fighter = S.SHIP_NAMES.index("fighter")
    st, h = fly(fits["EARLY"][1], fighter, 0, 1, 3, "PARK", 900)
    check(h[-1] == 0 and all(v == 0 for v in h[200:]),
          "PARK: the player's speed held at 0 from the brake on (%d ticks, last %d)"
          % (len(h), h[-1]), "26.5: PARK is the bot with its throttle held to 0")
    st, h = fly(fits["EARLY"][1], fighter, 0, 1, 3, "JOUST", 900)
    check(max(h) == st.pstat.speed_max and h.count(st.pstat.speed_max) > len(h) // 2,
          "JOUST: the player at its top speed (%d) most of the fight" % st.pstat.speed_max)
    st, h = fly(fits["EARLY"][1], fighter, 0, 1, 3, "PASSIVE", 1500)
    check(st.fired == 0, "PASSIVE: never fires (%d ticks, %d with a shot)" % (len(h), st.fired),
          "26.5: PASSIVE measures the enemy's time to kill the player (TTD)")
    st, h = fly(fits["EARLY"][1], fighter, 0, 1, 3, "ENGAGE", 1500)
    check(st.fired > 0, "the control: ENGAGE fires (%d ticks with a shot)" % st.fired)
    # --- THE REFERENCE PILOT: the PERSON (26.17; 26.12's HUMAN before) ------
    eq(S.TTK_PILOT, "PERSON", "the ttk measure's default pilot is the PERSON",
       "26.17: key presses, a person's reaction, the ship as the deadband, the screen's "
       "knowledge - the owner, 2026-12-14: 'what we measure will have more value'")
    check(isinstance(S.ttk_pilot(), S.Person), "the PERSON pilot flies rrsim.Person")
    eq(S.ttk_k(), S.PERSON_K, "its seconds are a person's x PERSON_K (fitted through the bot)")
    S.TTK_PILOT = "BOT"
    try:
        eq(S.ttk_k(), S.HUMAN_K, "the BOT pilot (wave A0's ENGAGE) is still there, x HUMAN_K")
        check(isinstance(S.ttk_pilot(), S.Bot), "the BOT pilot flies rrsim.Bot")
        S.TTK_PILOT = "HUMAN"
        eq(S.ttk_k(), 1.0, "the HUMAN pilot (26.12) is still there, its seconds a person's")
        check(isinstance(S.ttk_pilot(), S.Human), "the HUMAN pilot flies rrsim.Human")
    finally:
        S.TTK_PILOT = "PERSON"
    # THE PERSON OVERSHOOTS A FAST TURN (26.17; the owner: KITE's turn grades
    # 'hurt my play because I would skip right past the entire enemy ship -
    # something the bot wasn't doing'): a KITE whose turn is x1.92 (pitch
    # 2.4x at RR_SIMVER 75's x1.25 - the level the owner met: RR_SIMVER 74's
    # grade 3 at x1.5) overshoots more and wins less than a stock KITE under
    # the PERSON; RED ARM: the BOT, flying the same fits, does not lose a fight
    tf = S.bal_fits("stock")[1:2]
    tf = tf + [("KITE x1.92", dict(tf[0][1], tscale=1.92, name="KITE x1.92"), False)]
    ov = {}
    for pil in ("PERSON", "BOT"):
        S.TTK_PILOT = pil
        try:
            o = S.bal_run(tf, OV_ROWS, OV_TIERS, OV_SEEDS, min(4, os.cpu_count() or 1))
        finally:
            S.TTK_PILOT = "PERSON"
        ov[pil] = {n: S.bal_sum([x for r in OV_ROWS for t in OV_TIERS for x in o[(n, r, t)]])
                   for n, _f, _j in tf}
    a, b = ov["PERSON"]["KITE"], ov["PERSON"]["KITE x1.92"]
    check(b["over"] >= 1.5 * a["over"] and b["won"] <= a["won"] - OV_WON,
          "PERSON: a KITE turning x1.92 (pitch 2.4x) overshoots %.0f a minute (stock %.0f) and wins %.0f%% "
          "(stock %.0f%%), on the ship %.0f%% of the fight (%.0f%%)" % (
              b["over"], a["over"], b["won"], a["won"], b["ontgt"], a["ontgt"]),
          "26.17: the reaction carries a fast turn past the ship, as it did the owner's")
    a, b = ov["BOT"]["KITE"], ov["BOT"]["KITE x1.92"]
    check(b["won"] >= a["won"] - OV_WON // 2,
          "RED ARM: the BOT flying the same KITE x1.92 wins %.0f%% (stock %.0f%%), on the ship "
          "%.0f%% (%.0f%%) - it brakes on the target to the tick" % (
              b["won"], a["won"], b["ontgt"], a["ontgt"]),
          "if the bot lost as much, the line above would not be the person's overshoot")
    # its input rate: the word changes at most once in HUMAN_GAP ticks
    hp, at, last, gaps = S.Human(), None, None, []
    st = S._new_player(fits["EARLY"][0], 3)
    d = S.draw(st)
    S.spawn_record(st, S.SHIP_NAMES.index("raider"), 2, ((d - 128) * 12, ((d & 15) - 8) * 40, 4000), 0, 0)
    S.take_spawn(st)
    for _ in range(1500):
        if st.result:
            break
        w = hp(st)
        if w != last:
            if at is not None:
                gaps.append(st.tick - at)
            at, last = st.tick, w
        S.tick(st, w)
    check(gaps and min(gaps) >= S.HUMAN_GAP, "HUMAN: the input word changes at most once in %d "
          "ticks (%d changes, the closest %d apart)" % (S.HUMAN_GAP, len(gaps) + 1, min(gaps or [0])),
          "26.12: a person's input rate - the recordings' 3.2-3.6 changes a second")
    # robust over 0.15-0.35 s of lag; the undamped probe is not (the red arm)
    keep_lag = S.HUMAN_LAG
    try:
        S.TTK_PILOT = "HUMAN"
        for lag in (6, 13):
            S.HUMAN_LAG = lag
            e = S.ttk_summary(S._ttk_key_band(S.ttk_run(SEEDS, ["EARLY"], ("ENGAGE",)))[
                ("EARLY", "ENGAGE")])
            check(e["tout"] == 0 and e["wonp"] >= 90, "HUMAN at %d ticks of lag (%.2f s): every EARLY "
                  "fight ends - %d timeouts of %d, won %.0f%%, median %.0f s" % (
                      lag, lag / 36.41, e["tout"], e["n"], e["wonp"], e["med"]),
                  "26.12: the damping (prediction, hysteresis, the input rate) holds across a "
                  "person's lag")
        S.HUMAN_LAG = 12
        S.TTK_PILOT = "LAG"
        e = S.ttk_summary(S._ttk_key_band(S.ttk_run(SEEDS, ["EARLY"], ("ENGAGE",)))[
            ("EARLY", "ENGAGE")])
        check(e["tout"] >= e["n"] // 4, "RED ARM: the UNDAMPED lag probe at 12 ticks (0.33 s) "
              "oscillates - %d of %d EARLY fights time out (median %.0f s)" % (
                  e["tout"], e["n"], e["med"]),
              "26.11-26.12: without the damping the delayed on/off steering does not converge; "
              "if this passes, the robustness line above proves nothing")
    finally:
        S.HUMAN_LAG = keep_lag
        S.TTK_PILOT = "PERSON"
    # --- THE RED ARM: today's AI fails the exploit rule at MID and up -------
    # (RR_SIMVER 77, 26.18: today's AI is RR_SIMVER 60's - no AI tier table
    # AND no tail rule: the tail rule alone punishes parking at MID - a parked
    # player is behind a heavy that turns rather than extends - PARK lost
    # 27% there with the AIT off, 8% with both off)
    keep = getattr(S, "AIT_RULE", None)
    if keep is not None:
        S.AIT_RULE = False
    S.TAIL_RULE = S.SLOW_RULE = False   # (26.19: and no slow ship's rule)
    try:
        out = S.ttk_run(SEEDS, RED_BANDS, ("ENGAGE", "PARK"))
    finally:
        S.TAIL_RULE = S.SLOW_RULE = True
        if keep is not None:
            S.AIT_RULE = keep
    for band in RED_BANDS:
        check(exploit_fails(out, band),
              "RED ARM: today's AI%s - parking is not punished at %s: %s" % (
                  " (AIT_RULE off)" if keep is not None else "", band,
                  (S.ttk_exploit(band, out) or ["nothing"])[0]),
              "26.5: the check must FAIL on the exploit it was written for, or it measures "
              "nothing")
    # --- THE GREEN ARM (wave A1, RR_SIMVER 61): with the AI tier table on,
    # parking no longer beats engaging - pooled and class by class
    green = S.ttk_run(SEEDS, ["EARLY"] + GREEN_BANDS, ("ENGAGE", "PARK"))
    g = S._ttk_key_band(green)
    for band, what in sorted(MEETS.items()):
        e = S.ttk_summary(g[(band, "ENGAGE")])
        tg = S.TTK_TARGET[band]
        med, p90 = e["med"] * S.ttk_k(), e["p90"] * S.ttk_k()
        if "med" in what:
            check(tg["med"][0] <= med <= tg["med"][1], "%s: the ENGAGE median %.0f human s is in "
                  "%d-%d (the tier scale, 26.10)" % (band, med, tg["med"][0], tg["med"][1]),
                  "REGULUS-SPEC 26.5's acceptance table: a minute early, today's mid, harder late")
        if "p90" in what:
            check(p90 <= tg["p90"], "%s: the ENGAGE 90th %.0f human s within %d" % (
                band, p90, tg["p90"]))
    for band in GREEN_BANDS:
        fails = S.ttk_exploit(band, green)
        check(not fails, "the AI tier table on: parking does not beat engaging at %s (%s)" % (
            band, fails[0] if fails else "every class"),
            "REGULUS-SPEC 26.3-26.4: a higher tier turns to fight and answers a parked ship")
    # RED ARM (A2): the tier rule's old formula in place of the table - the
    # early fights are long again and EARLY's median leaves its range
    keep_ts = S.TIER_SCALE
    S.TIER_SCALE = S.TIER_SCALE_FORMULA
    try:
        old = S.ttk_run(SEEDS, ["EARLY"], ("ENGAGE",))
    finally:
        S.TIER_SCALE = keep_ts
    med = S.ttk_summary(S._ttk_key_band(old)[("EARLY", "ENGAGE")])["med"] * S.ttk_k()
    check(med > S.TTK_TARGET["EARLY"]["med"][1], "RED ARM: the old tier formula's EARLY median "
          "%.0f human s is over %d" % (med, S.TTK_TARGET["EARLY"]["med"][1]),
          "if not, the time targets are met by something other than the table")
    # --- and a row zeroed for ONE band fails that band alone (26.5)
    S.AIT_OFF = (3, 4)
    S.TAIL_RULE = S.SLOW_RULE = False   # (26.18, 26.19: today's AI, as the arm above)
    try:
        one = S.ttk_run(SEEDS, ["MID", "END"], ("ENGAGE", "PARK"))
    finally:
        S.AIT_OFF = ()
        S.TAIL_RULE = S.SLOW_RULE = True
    check(exploit_fails(one, "MID") and not exploit_fails(one, "END"),
          "RED ARM: the MID tiers' AIT rows read as today's fail MID's exploit rule (%s) and "
          "leave END's alone (%s)" % ((S.ttk_exploit("MID", one) or ["passes"])[0],
                                      (S.ttk_exploit("END", one) or ["passes"])[0]),
          "26.5: a band's verdict is its own tiers' rows")
    # --- THE OWNER'S MINUTE (RR_SIMVER 81, REGULUS-SPEC 26.5.1) -----------
    # the FLINT up the ladder (ttk_ladder), the rack carried: EARLY, MID and
    # LATE about a minute, an END fight a third of a 1-2 minute battle
    def carried(fits, bands):
        out = S.ttk_carry(MIN_SEEDS, bands, fits=fits)
        return {b: S.ttk_summary(v)["med"] * S.ttk_k()
                for (b, pol), v in S._ttk_key_band(out).items() if pol == "ENGAGE"}
    mins = carried(S.ttk_ladder(), None)
    print("t_regulus_ttk: the owner's minute (the FLINT up the ladder, the rack carried): %s"
          % ", ".join("%s %.0f s" % (b, mins[b]) for b, _ in S.TTK_BANDS))
    lo, hi = S.TTK_MINUTE["band"]
    for b in ("EARLY", "MID", "LATE"):
        check(lo <= mins[b] <= hi, "the owner's minute: %s's carried median %.0f human s in %d-%d"
              % (b, mins[b], lo, hi), "the owner, 2026-12-16: about a minute all the way through")
    lo, hi = S.TTK_MINUTE["end"]
    check(lo <= mins["END"] <= hi, "the owner's minute: an END fight's carried median %.0f human s "
          "in %d-%d (three a battle: 1-2 minutes)" % (mins["END"], lo, hi))
    # RED ARM: the same ships un-graded at LATE (a stock FLINT at tiers 5-7)
    stock = S.ttk_ladder()
    stock["LATE"] = [dict(S._ttk_rec("WREN"), name="WREN"), dict(S._ttk_rec("CORSAIR"), name="CORSAIR")]
    red = carried(stock, ["LATE"])["LATE"]
    print("t_regulus_ttk: RED ARM: the LATE fights un-graded %.0f s" % red)
    check(red > S.TTK_MINUTE["band"][1], "RED ARM: the LATE fights flown un-graded take %.0f human s, "
          "over %d" % (red, S.TTK_MINUTE["band"][1]), "if not, the minute is not the ladder's")
    # --- COMBAT BALANCE PASS 1 (RR_SIMVER 73, REGULUS-SPEC 26.15) ----------
    ts = S.tier_skill_problems()
    check(not ts, "the tier's skill holds its rules: the duty trim monotone, a base miss "
          "at every tier, the evasion live (%s)" % (ts[0] if ts else "every tier"),
          "26.15: the owner - the later beams 'still need to [miss], if less'")
    old = [(0xF6, 80, 4, 208), (0xFE, 64, 4, 208), (0xFE, 48, 4, 192), (0xFF, 24, 5, 160),
           (0xFF, 12, 5, 144), (0xFF, 0, 5, 128), (0xFF, 0, 6, 112), (0xFF, 0, 6, 96)]
    check(any("never misses" in x for x in S.tier_skill_problems(old)),
          "RED ARM: RR_SIMVER 72's table (no base miss at tiers 5-7) is refused")
    # UPGRADES HELP (26.15): each combat upgrade at grade 3 moves a MID
    # fight - won share up, or the damage taken down - against the fast
    # rows; TURN also keeps the enemy on screen longer
    up = upgrade_effects(UP_ARMS)
    st0 = up["WREN.FLN"]
    for name in UP_ARMS:
        e = up[name]
        check(helps(e, st0),
              "UPGRADES HELP: %s at MID - won %.0f%% (stock %.0f%%), lost %.0f%% (%.0f%%), "
              "damage taken %.0f%% of the pool (%.0f%%)" % (
                  name, e["won"], st0["won"], e["lost"], st0["lost"], e["dmg"], st0["dmg"]),
              "26.15: 'upgrades need to help these fights, too - if they are not, then they "
              "themselves need tuning until they do'")
    pv = upgrade_effects(UP_GUARDS, "PASSIVE")
    for name in UP_GUARDS:
        e, p0 = pv[name], pv["WREN.FLN"]
        check(buys_time(e, p0),
              "UPGRADES HELP: %s at MID buys time - %.0f%% of the pool taken a minute under "
              "fire (stock %.0f%%), the enemy's beams hitting %.0f%% (%.0f%%)" % (
                  name, e["rate"], p0["rate"], e["ehit"], p0["ehit"]),
              "26.15: a shield or evasion upgrade is the time it buys to win the fight")
    check(up["TURN5"]["scr"] >= st0["scr"] + UP_SCR, "TURN5 keeps the enemy on screen: %.0f%% "
          "of the fight (stock %.0f%%)" % (up["TURN5"]["scr"], st0["scr"]),
          "26.15: 'turn rate is king'")
    keep = R.DRV_SPEED_DEN
    R.DRV_SPEED_DEN = 100               # (12.7.5.3: x (100 + 3g) / 100 - grade 5 the old +15%)
    try:
        red = upgrade_effects(("SPEED5",))
    finally:
        R.DRV_SPEED_DEN = keep
    e = red["SPEED5"]
    # (RR_SIMVER 74, 26.16: with the flatter tier curve the old grades move a
    # MID fight a little too - 62 -> 75% won - so the arm is the gap: the
    # grades built win UP_WON points more than RR_SIMVER 72's)
    # (RR_SIMVER 77, 26.18: with the tail rule and the PERSON's anticipation
    # together the gap is 9 points - 72% against 81%, stock 66% - so the arm
    # asked for 8 points, still over half the built grades' gain)
    # (RR_SIMVER 78, the LURCHER at 100: the won shares close up - 66% for
    # the old grades, 69% built and stock - and the built grades help by
    # losing none; so the arm is the check's own measure: the old grades do
    # NOT help - they still lose 6% - where the built ones do; at 79 the old
    # grades win 62% and lose 22%, the built 75% and 0%, stock 69% and 16%)
    # (RR_SIMVER 80, 26.16.2 and 26.19: the slower WREN and the slow heavy
    # that turns at it - the old grades win 56% and lose 25%, taking UP_DMG
    # less of the pool than stock (66%, 28%), the built 69% and 0%; so the
    # arm is the GAP in the lost share: the built grades lose UP_WON points
    # fewer than RR_SIMVER 72's, and help)
    check(e["lost"] >= up["SPEED5"]["lost"] + UP_WON and helps(up["SPEED5"], st0),
          "RED ARM: RR_SIMVER 72's SPEED grades (+5/10/15%%) do not help a MID fight where "
          "the grades built do - won %.0f%% lost %.0f%% against won %.0f%% lost %.0f%% "
          "(stock %.0f%%, %.0f%%)" % (e["won"], e["lost"], up["SPEED5"]["won"],
                                       up["SPEED5"]["lost"], st0["won"], st0["lost"]),
          "if the old grade helps as much, the check cannot tell an upgrade that helps")
    # (RR_SIMVER 77, REGULUS-SPEC 26.18) THE TAIL RULE: the heavies at the
    # late tiers SHOOT - a stock WREN flown by the PERSON, the gunship, the
    # frigate, the atlas and the warden at tiers 5-7 fire HV_FLOOR shots a
    # minute at least (every mount: beam, bolt, missile); RED ARM: RR_SIMVER
    # 75's rules (TAIL_RULE off) leave them under it - they flew away
    hv = heavy_fire()
    S.TAIL_RULE = S.SLOW_RULE = False   # (26.19: its successor out with it - the
    try:                                # slow heavy turns at you, and shoots)
        old = heavy_fire()
    finally:
        S.TAIL_RULE = S.SLOW_RULE = True
    print("t_regulus_ttk: the heavies' fire at tiers %s: %.1f shots a minute (RR_SIMVER 75's "
          "rules: %.1f)" % (list(HV_TIERS), hv, old))
    check(hv >= HV_FLOOR, "THE TAIL RULE: the heavies fire %.1f shots a minute at a stock WREN "
          "at tiers 5-7 (at least %.1f)" % (hv, HV_FLOOR),
          "26.18: a heavy with the player on its tail comes back round and shoots")
    check(old < HV_FLOOR, "RED ARM: RR_SIMVER 75's rules (TAIL_RULE, SLOW_RULE off) leave the heavies at "
          "%.1f shots a minute, under %.1f" % (old, HV_FLOOR),
          "if not, the floor tells nothing about the rule")
    # (RR_SIMVER 80, REGULUS-SPEC 26.19) THE SLOW SHIP FIGHTS: with a stock
    # WREN and a stock KITE on them the heavies at tiers 5-7 have the player
    # BEHIND them at most HV_AWAY % of the fight - they turn at it rather
    # than fly away; RED ARM: RR_SIMVER 78's rules (SLOW_RULE off) over it
    for cls in ("WREN", "KITE"):
        aw = heavy_bench(cls)["away"]
        S.SLOW_RULE = False
        try:
            aw0 = heavy_bench(cls)["away"]
        finally:
            S.SLOW_RULE = True
        print("t_regulus_ttk: a stock %s behind the heavies %.1f%% of the fight (RR_SIMVER 78's "
              "rules: %.1f%%)" % (cls, aw, aw0))
        check(aw <= HV_AWAY, "THE SLOW SHIP FIGHTS: a stock %s sits behind the heavies %.1f%% of "
              "the fight at tiers 5-7 (at most %.0f%%)" % (cls, aw, HV_AWAY),
              "26.19: a ship that cannot outrun the player turns to bring its guns round")
        check(aw0 > HV_AWAY, "RED ARM: RR_SIMVER 78's rules (SLOW_RULE off) leave a stock %s "
              "behind the heavies %.1f%% of the fight, over %.0f%%" % (cls, aw0, HV_AWAY),
              "if not, the ceiling tells nothing about the rule")
    print("t_regulus_ttk: %.0f s" % (time.time() - t0))
    done("t_regulus_ttk")


if __name__ == "__main__":
    main()
