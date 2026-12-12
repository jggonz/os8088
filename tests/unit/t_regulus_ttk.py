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
    class; the tier scale puts EARLY's and END's median and 90th and MID's
    median inside the acceptance table (at HUMAN_K, fitted 1.44 in 26.11); and
    a red arm - the MID tiers' rows read as today's (AIT_OFF) - fails MID
    alone, END untouched;
  * THE RED ARM, the check's own: under today's AI (RR_SIMVER 60's - no AI
    tier table, or with it AIT_RULE off) the exploit rule FAILS at MID, LATE
    and END: parking is not punished, and the check can see it.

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
LATE_BANDS = ["MID", "LATE", "END"]
GREEN_BANDS = ["MID", "LATE", "END"]     # (A1 held MID and END; A2's tier
                                    # scale lengthened LATE's fights enough)
# (wave A2, RR_SIMVER 62) the time targets each band MEETS today, in human
# seconds (26.10): EARLY's and END's median and 90th, MID's median - MID's
# 90th and LATE's are the misses reported to the owner (26.10)
MEETS = {"EARLY": ("med", "p90"), "MID": ("med",), "END": ("med", "p90")}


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
    # --- THE RED ARM: today's AI fails the exploit rule at MID and up -------
    keep = getattr(S, "AIT_RULE", None)
    if keep is not None:
        S.AIT_RULE = False
    try:
        out = S.ttk_run(SEEDS, LATE_BANDS, ("ENGAGE", "PARK"))
    finally:
        if keep is not None:
            S.AIT_RULE = keep
    for band in LATE_BANDS:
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
        med, p90 = e["med"] * S.HUMAN_K, e["p90"] * S.HUMAN_K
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
    med = S.ttk_summary(S._ttk_key_band(old)[("EARLY", "ENGAGE")])["med"] * S.HUMAN_K
    check(med > S.TTK_TARGET["EARLY"]["med"][1], "RED ARM: the old tier formula's EARLY median "
          "%.0f human s is over %d" % (med, S.TTK_TARGET["EARLY"]["med"][1]),
          "if not, the time targets are met by something other than the table")
    # --- and a row zeroed for ONE band fails that band alone (26.5)
    S.AIT_OFF = (3, 4)
    try:
        one = S.ttk_run(SEEDS, ["MID", "END"], ("ENGAGE", "PARK"))
    finally:
        S.AIT_OFF = ()
    check(exploit_fails(one, "MID") and not exploit_fails(one, "END"),
          "RED ARM: the MID tiers' AIT rows read as today's fail MID's exploit rule (%s) and "
          "leave END's alone (%s)" % ((S.ttk_exploit("MID", one) or ["passes"])[0],
                                      (S.ttk_exploit("END", one) or ["passes"])[0]),
          "26.5: a band's verdict is its own tiers' rows")
    print("t_regulus_ttk: %.0f s" % (time.time() - t0))
    done("t_regulus_ttk")


if __name__ == "__main__":
    main()
