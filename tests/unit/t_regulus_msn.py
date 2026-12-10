#!/usr/bin/env python3
"""t_regulus_msn - Regulus Run's MISSIONS (docs/REGULUS-SPEC.md 24): the host
reference (tools/rrmsn.py) and the pack's mission records (tools/rrenc.py).
regulus-msn-exact holds the guest to the same model.

Host only:

  * `rrmsn.py --selfcheck` passes (the records, the names, the rivals, pay
    and the one tier rule, standing, placement forward over 39 galaxies with
    the rare backward draw, the log's lanes, lapse, the in-system failure,
    the sweep, only ACTIVE missions counting, the talk's end);
  * the MISSIONS set builds: every mission's HEADER is followed by its
    MD_STEPS steps, the names sit at the set's end reversed, a pack holding
    the set reads back (pack_read: the names inside the set's length), every
    step talk passes decision 7's path rule;
  * the hold's FLAG test: no mission crate (232..238), EFFECTS or CRATE is
    trade goods; every mission crate is CRATE's row;
  * the RUN block holds RRRN_MSN at 650 for 80 bytes and the save is v14;
  * every shipped mission placed from every station of 4 galaxies: step 1
    placed forward unless the draw is under BACK_P, and its pay inside the
    tier's window;
  * RED ARMS, watched go red: a step talk with an END that passes no mstep
    is refused (and accepted with failend); a mission whose step count is 0
    is refused; a draw after a KILL step is refused; a name past 16 cells is
    refused; a pirate's takecargo taking a mission crate would be goods.
"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as M                                           # noqa: E402
import rrship as S                                          # noqa: E402

try:
    M.selfcheck()
    ok = True
except AssertionError as e:
    ok = str(e)
eq(ok, True, "rrmsn.py --selfcheck")

# ---- the set
raw, recs = E.build_set(E.MSN_SET, drafts=True)
trigs = [r['trig'] for r in recs]
k = 0
hdrs = []
while k < len(recs):
    if trigs[k] == E.TRIG_MISSION:
        n = recs[k]['msn']['steps']
        hdrs.append(k)
        eq(trigs[k + 1:k + 1 + n], [E.TRIG_STEP] * n, "a header's %d steps follow it" % n)
        k += 1 + n
    else:
        check(trigs[k] < E.TRIG_STEP, "a step lies after a header")
        k += 1
eq(len(hdrs), 5, "five missions in the set")
eq([M.name_of(raw, i) for i in range(5)],
   ["THE SPARE PUMP", "AUDITOR'S BAGS", "WANTED: 1 PIRATE", "THE DRY FEAST", "PREFERRED CLIENT"],
   "the names, at the set's end, reversed (24.2.2)")
check(raw[7] & M.SF_MSN, "the set carries SF_MSN")
for r in recs:
    check(not r['flags'] & E.EF_PLACED, "no mission record is EF_PLACED")
base = E.base_build()
pk = E.pack_build([E.base_set(base), raw])
rd = E.pack_read(pk)
eq(len(rd['sets'][1]['recs']), len(recs), "the pack reads the set back, names and all")

# ---- red arms: the pack's rules
def refused(sd, what):
    try:
        E.build_set(sd, drafts=True)
    except (ValueError, SystemExit):
        return
    check(False, "RED ARM passed: " + what)


bad = copy.deepcopy(E.MSN_SET)
bad['msns'][0]['steps'] = []
refused(bad, "a mission of 0 steps")
bad = copy.deepcopy(E.MSN_SET)
bad['msns'][2]['steps'][1]['where'] = 'near 2'
refused(bad, "a draw after a KILL step")
bad = copy.deepcopy(E.MSN_SET)
bad['msns'][0]['name'] = 'X' * 17
refused(bad, "a name past 16 cells")
bad = copy.deepcopy(E.MSN_SET)
bad['msns'][0]['steps'][0]['talk'] = 'MG1OFFER'
refused(bad, "a step talk with an END that passes no mstep (MG1OFFER's NOT TODAY)")
import rrtalk as R                                          # noqa: E402
ts = R.load(os.path.join(E.ENCDIR, 'missions.txt'))
t = [x for x in ts if x['name'] == 'MG1OFFER'][0]
check(M._talk_covers(t) is not None, "MG1OFFER reaches END with no mstep")
t['failend'] = True
eq(M.check_mission(dict(name='A', steps=[dict(kind=0, where=0, places=2, talk='MG1OFFER')]), ts),
   [], "...and failend says it is meant")

# ---- the hold's flag test (24.12)
for i in range(M.I_MSN0, M.I_MSN0 + M.LOG_N):
    check(not S.is_goods(i), "mission crate %d is not trade goods" % i)
    eq(S.ITEMS[i], S.ITEMS[S.I_CRATE], "mission crate %d is CRATE's row" % i)
check(not S.is_goods(S.I_EFFECTS) and not S.is_goods(S.I_CRATE), "EFFECTS and CRATE are not goods")
check(S.is_goods(S.I_FOOD), "FOOD is goods")
eq(S.hold_surrender([(M.I_MSN0, 1), (S.I_FOOD, 4)]), [(M.I_MSN0, 1), (0, 0)],
   "takecargo leaves a mission crate")
# RED ARM: the old range test would take it
check(0 < M.I_MSN0 and not (1 <= M.I_MSN0 <= 9), "the old 1..9 range never named a crate id")

# ---- the RUN block
eq(G.run_at('run_msn'), 650, "RRRN_MSN at 650")
eq(G.run_at('run_talkx') - G.run_at('run_msn'), 80, "...80 bytes")
eq(S.SL_VER, 15, "REGULUS.SAV v15 (RR_ABI 149: the talks' lasting costs)")

# ---- every shipped mission from every station of 4 galaxies
pool = [dict(set=3, raw=r['raw'] if 'raw' in r else E.record_bytes(r), name=r.get('name'))
        for r in recs]
nback = nall = 0
for seed in (3, 77, 1234, 40001):
    g = G.galaxy(seed)
    dep = M.depth(g)
    run = M.Run(g, seed, pool)
    for node in range(len(g['nodes'])):
        tier = g['nodes'][node]['tier']
        for pi in run.headers():
            for poi in range(3):
                x = M.in_hash(seed, M.w_board(node, poi, 0, 1))
                o = run.offer(pi, node, poi, x, tier)
                if o is None:
                    continue
                nall += 1
                nback += o['back']
                h = run.header(pi)
                lo = M.scale(h['v0'], tier) * 28 // 32
                hi = M.scale(h['v0'], tier) * 35 // 32 * (M.BACK_MULT if o['back'] else 1)
                check(lo <= o['pay'] <= hi, "the pay inside the tier's window", got=o['pay'])
                check(o['back'] == (dep[o['tnode']] > dep[node]), "backward means deeper")
check(nall > 500 and nback * 8 < nall, "most offers forward (%d of %d backward)" % (nback, nall))
done("t_regulus_msn")
