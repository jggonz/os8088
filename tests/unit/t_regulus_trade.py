#!/usr/bin/env python3
"""t_regulus_trade - Regulus Run's TRADE host model (REGULUS-SPEC 28 in
docs/REGULUS-SPEC.md, wave C0: 28.3-28.8 the roles, prices and trade
records, 28.11 contraband, 28.12 surface markets) holds its contract (the
row `t_regulus_trade`).

Host only, nothing built: `rrship.tradecheck` over galaxies 1..N (default
120; `rrship.py tradecheck` sweeps 2,000) -

  * RULE 3 exact over the thirteen goods, every surface market a seller and
    a buyer; no node WANTS what it produces, NEEDS what a backward
    neighbour makes, or is MADE NEARBY away from a settlement; no stock at a
    DEMANDS node's other stations; every market station has a role for
    every good it may deal in; no open market for contraband where banned;
    no source beside a back room buying the good; station_faction
    regenerates the generator's;
  * the BACK ROOM's odds by law, the sting's and the docking scan's shares
    (exact over the key space), the EV band and its monotonicity, the
    sting's range and rise with the lot; the scan's standing floor; the
    hidden cell's skips (the find, takecargo/ifcargo, the breach, pinch,
    lose, the lot taken last);
  * the settled shares, LAND offered at every settled planet and no other,
    the place classes and the arrival shares, the surface market's goods;
  * the policies: the STAY bound, the rotation's unrecovered drops, LYING
    LOW, the smuggler's EV signs;
  * RED ARMS: every rule broken in turn (rrship.TRADE_REDS) must FAIL.

    python3 tests/unit/t_regulus_trade.py [--seeds N]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrship as R                                          # noqa: E402

N = 120
if "--seeds" in sys.argv:
    N = int(sys.argv[sys.argv.index("--seeds") + 1])

ok, M = R.tradecheck(N, policy_n=min(N, 40))
check(ok, "tradecheck over galaxies 1-%d passes" % N,
      why="REGULUS-SPEC 28.8, 28.11.13, 28.12.8: the trade model's contract", got=M)
for k in ("br_ev", "dock_share", "settled", "drops", "smuggle_ev"):
    check(k in M, "tradecheck measures %s" % k, got=sorted(M))
for red in R.TRADE_REDS:
    rok, _ = R.tradecheck(30, red=red, quiet=True, policy_n=12)
    check(not rok, "red arm %s FAILS the check" % red,
          why="a check that passes with its rule broken tests nothing")
done("t_regulus_trade")
