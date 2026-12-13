#!/usr/bin/env python3
"""t_regulus_play - Regulus Run's PLAYBOT (tools/rrplay.py,
docs/REGULUS-PLAYBOT.md): the host tool that plays whole runs over the game's
reference models to show what the balance needs. Not shipped software, so
nothing here reads the build; it holds the tool to the models it claims to
use:

  * `rrplay.selfcheck()` - a fight on rrsim's tick is deterministic and ends
    in a known result; the fight table fits and its odds read what it holds;
    every way through a parley `talk_ways` finds is what `rrtalk.play` gives
    for its keys, one PAYS exactly the demand, a broke player with no cargo
    can only fight; a whole run is deterministic and leaves home; a lane on
    the last lane's jump fuel into a system with nothing for sale STRANDS
    (18.20.1) and the same lane on two lanes' fuel does not; a knob scales
    and restores; the perfect-play bound finds a route;
  * a small BATCH (two galaxies, two classes, both policies, a fitted table
    of two samples, no cache) gives the same results run serially and on two
    workers, every run ends with a known reason, and the report carries its
    sections;
  * RED ARMS: the stranded rule made always-stocked (`rrship.sys_stocks` ->
    True) fails the selfcheck's fuel proof; a talk whose greying is lost
    (`rrtalk.greyed` -> None) lets a broke player 'pay', and the selfcheck
    sees it; a trade deal never recorded, a mission log that never has
    room and MEMORIAL FUND's factor lost each fail it (the new systems'
    rules are the models', not the playbot's); a mission talk's jump fuel
    booked as any other talk's fails the ledger's proof; a detour that
    ignores the road ahead's jump fuel reserve fails the routing proof;
  * a CAMPAIGN of two runs carries META: run 2 starts with run 1's CROWNS
    less what the store sold it.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import json                                                 # noqa: E402
import rrplay as P                                          # noqa: E402
import rrship as SH                                         # noqa: E402
import rrtalk as TK                                         # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as M                                           # noqa: E402

check(P.selfcheck(quiet=True), "rrplay.selfcheck() passes",
      "the playbot's proofs: fights, the table, talks, runs, the fuel rule, knobs")

ENDS = ("regulus", "killed", "stranded", "substuck", "gave_up", "broke", "adrift", "stalled")
seeds = [3, 6]                  # (RR_SIMVER 61: galaxy 5's careful WREN dies in its first
#   fight now - the AI tier table at tier 0, REGULUS-SPEC 26.3 - which is a run,
#   not a fault; 6 leaves home in all four)
kw = dict(samples=2, cache=None)
one, _ = P.batch(seeds, [SH.WREN, SH.CORSAIR], ["beeline", "careful"], jobs=1, **kw)
two, _ = P.batch(seeds, [SH.WREN, SH.CORSAIR], ["beeline", "careful"], jobs=2, **kw)
strip = lambda rs: json.dumps([dict(r, wall=0) for r in rs], sort_keys=True)
eq(len(one), 8, "the batch ran every (galaxy, class, policy)")
check(strip(one) == strip(two), "a batch on two workers is the serial batch",
      "runs are deterministic from their seeds whatever the process")
for r in one:
    check(r["end"] in ENDS, "run %04X %s %s ends with a known reason" % (r["gseed"], r["cls"], r["policy"]),
          got=r["end"])
    check(r["lanes"] >= 1 and r["cols"] and r["crowns"] > 0,
          "run %04X %s %s left home and earned CROWNS" % (r["gseed"], r["cls"], r["policy"]))
txt = P.report(one, "t_regulus_play")
for sec in ("WIN RATE", "TOP REASONS", "RESOURCES ON ARRIVAL", "MONEY", "FIGHTS", "MECHANICS USED"):
    check(sec in txt, "the report has its %s section" % sec)

# RED ARM 1: every system stocks jump fuel - the stranded proof must fail
real = SH.sys_stocks
SH.sys_stocks = lambda rec, home=False: True
try:
    check(not P.selfcheck(quiet=True), "RED: a sys_stocks that always says YES fails the selfcheck",
          "the stranded proof reads the game's rule, not its own")
finally:
    SH.sys_stocks = real

# RED ARM 2: a talk's greying lost - a broke player can 'pay', the selfcheck sees it
real_g = TK.greyed
TK.greyed = lambda c, ch: None
try:
    check(not P.selfcheck(quiet=True), "RED: rrtalk.greyed lost fails the selfcheck",
          "talk_ways takes only the choices the guest would let a player take")
finally:
    TK.greyed = real_g

# RED ARMS 3-5: the new systems' rules are the models', not the playbot's
for what, mod, name, fake in (
        ("a trade deal never recorded (rrship.here_deal a no-op)", SH, "here_deal", lambda run, *a, **k: run),
        ("the mission log never has room (rrmsn.free_slot)", M, "free_slot", lambda m: None),
        ("MEMORIAL FUND's factor lost (rrgal.award_pcts)", G, "award_pcts", lambda b: (G.META_EFX, 100))):
    real = getattr(mod, name)
    setattr(mod, name, fake)
    try:
        check(not P.selfcheck(quiet=True), "RED: %s fails the selfcheck" % what)
    finally:
        setattr(mod, name, real)

# RED ARM 6 (the mission fuel pass): a mission talk's jump fuel booked as
# any other talk's (the ledger's kind lost) fails the selfcheck's ledger proof
real_a = P.Run.talk_apply
P.Run.talk_apply = lambda self, c, kind=None: real_a(self, c, None)
try:
    check(not P.selfcheck(quiet=True), "RED: a mission's jump fuel booked as another talk's fails the selfcheck")
finally:
    P.Run.talk_apply = real_a

# RED ARM 7 (2026-12-13, FORWARD FIRST): a detour taken on the last unit
# (the road ahead's reserve ignored) fails the selfcheck's routing proof
real_d = P.Human.detour_ok
P.Human.detour_ok = lambda self, run, cost, rejoin: run.sh['jfuel'] >= cost
try:
    check(not P.selfcheck(quiet=True), "RED: a detour that ignores the road's reserve fails the selfcheck")
finally:
    P.Human.detour_ok = real_d

# a CAMPAIGN carries META: run 2's CROWNS before it are run 1's award
camp, _ = P.batch([6], [SH.WREN], ["competent"], jobs=1, runs=2, **kw)
eq(len(camp), 2, "a campaign of 2 runs gives 2 results")
eq(camp[1]["crowns_before"], camp[0]["crowns"] - sum(SH.CATALOGUE[SH._CAT_AT[x]]["price"]
                                                    for x in camp[1]["meta_bought"]),
   "run 2 starts with run 1's CROWNS less what the store sold it")

check(P.selfcheck(quiet=True), "the selfcheck passes again with the rules restored")
done("t_regulus_play")
