#!/usr/bin/env python3
"""rrecon.py - REGULUS RUN'S CREDITS ECONOMY, MEASURED (docs/plans/completed/REGULUS-CREDITS-PLAN.md).

A TESTING TOOL, never shipped, and a MEASUREMENT: it moves no balance
number. Instruments over the game's own host models:

  census   the BOARDS a "path player" docks at, structurally: the cheapest
           forward path home -> REGULUS (path_of), every station of every
           system on it, its board as rrmsn.Run.board rolls it (rolled once
           a run, 24.9.1), every offer's PAY exactly (rrmsn.pay), the
           in-system offers and the cross-system ones whose step 1 lands
           on the path ahead (within the header's lane limit). What a
           player is OFFERED, many galaxies a second - and the cap-4 rules
           (cap_pick: 'fair' the BUILT one, 24.9.4; 'row', 'stn', 'mix'
           round 1's candidates) compared on the same boards.
  play     THE PATH PLAYER, flown whole on rrplay's Run (the real stations,
           talks, fights, salvage, pods, markets): it docks at every
           station on the path, takes every in-system offer and every
           cross offer whose destination is on its path ahead, flies their
           steps, visits every POI (arrival events, sites), works every
           wreck and belt, and carries ONE STACK of a moderate good from a
           system that makes it to the next one that wants it. Every
           credit is LEDGERED by source per system and closes against the
           bank; every REWARD is valued at its resale where it is got
           (round 2: an item booked to missions, encounters, pods or
           salvage as it enters the hold - attr()). `--frac 0.75` is the
           75% player (each mission, POI, salvage and trade taken with
           that chance); the boards are capped as built (24.9.4) unless
           `--nocap`; `--stacks N` carries N trade stacks.
           IMMORTAL by design (a measurement of income, not of survival):
           a death is COUNTED and the ship patched up; jump and sub fuel a
           station did not sell is bought at the base unit price, counted.
           ROUND 3 (2026-12-14): `--honest` fights every interception and
           pays no parley, `--buy` outfits as it goes (END_ORDER), `--goods
           N` carries N DIFFERENT goods (sold where wanted, else dumped at
           TRADED), `--pilot person-c` fires missiles conservatively
           (rrplay.ConservePilot), `--cls 5 --bribe` the ATLAS trader;
           `--old-step` the guest before REGULUS-SPEC 23.5.5.1, `--nomsn`
           no missions. The look-ahead reads rrship.gal_trade's demands.
  prices   the OUTFIT ladder: upgrade grades, weapons by shop tier, at the
           station price levels (rrship.up_price, item_price's level)
  slots    (round 2, A.2) the arrival rolls and the records fired on the
           path's systems, with the pool as loaded and as if the mission
           region took no room in it
  meets    (REGULUS-SPEC 23.18.7) the MEETINGS on the path: a meeting
           waiting at a place or offered on a board before THE GUARANTEED
           MEETING, and where the guarantee meets one (a fresh slot, and a
           slot with the three encounter pilots met); `play` reports the
           meetings a path player HAD (`--nopg`: the run before it)
  report   the tables of the plan from `play` / `census` JSON, and the
           END STATE (12.7.5.3) each run's worth at REGULUS buys

    python3 tools/rrecon.py census [-n 1000] [--json F]
    python3 tools/rrecon.py play [-n 100] [--frac 1.0] [--nocap] [--stacks 1] [-j 4] [--json F]
    python3 tools/rrecon.py slots [-n 100]
    python3 tools/rrecon.py meets [-n 100]
    python3 tools/rrecon.py prices
    python3 tools/rrecon.py report F.json [G.json ...]
    python3 tools/rrecon.py --selfcheck
"""
import argparse
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rrgal as G       # noqa: E402
import rrnav as N       # noqa: E402
import rrship as SH     # noqa: E402
import rrmsn as M       # noqa: E402
import rrplay as P      # noqa: E402

CLS = 0                         # WREN: the first run's class
CAP0 = M.BOARD_CAP              # (24.9.4) the built cap, 4
CAP = 4                         # the owner's proposal: a system's boards post at most 4
# "a moderate good": the legal goods of mid value (ITEMS value 60..150) -
# ALLOYS 60, MACHINES 90, MEDICINE 120, CIRCUITS 150 (the thirteen run
# ICE 15 .. GUN PARTS 300; the median, BOOTLEG 140, is contraband)
MODERATE = (SH.I_ALLOYS, SH.I_MACHINES, SH.I_MEDICINE, SH.I_CIRCUITS)
CACHE = os.path.join(ROOT, 'build', 'rrecon', 'fights.json')


# ---------------------------------------------------------------- the path
def path_of(g):
    """THE PATH PLAYER's route: home -> REGULUS by FORWARD lanes only (each
    one lane nearer REGULUS: never a detour), the cheapest in jump fuel
    (rrgal.cost_ab), ties to the lowest summed danger tier, then node id
    -> [node]"""
    to = G.hops(g, g['regulus'])
    best = {g['regulus']: ((0, 0), [g['regulus']])}
    for d in range(1, to[g['home']] + 1):
        for i in sorted(n for n in range(len(g['nodes'])) if to.get(n) == d):
            c = []
            for j in g['nodes'][i]['nb']:
                if to.get(j) == d - 1 and j in best:
                    (f, t), p = best[j]
                    c.append(((f + G.cost_ab(g, i, j), t + g['nodes'][i]['tier']), [i] + p))
            if c:
                best[i] = min(c, key=lambda x: (x[0], x[1]))
    return best[g['home']][1]


def stations_of(sy):
    return [i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_STATION]


# ---------------------------------------------------------------- the cap (proposal)
def cap_pick(rows, cap=CAP, rule='row'):
    """THE CAP-4 PROPOSAL: a system's boards together post at most `cap`
    offers. rows: [(station order, draw row, offer)] - every station's
    rolled board, in POI order. rule 'row' (proposed): ROW-MAJOR - every
    station's row 0 (its IN-SYSTEM row) first, then every station's row 1,
    then row 2 - so a 1-station system keeps its 3, a 2-station system 4
    (2 in-system, 2 cross), a 4-station system its four in-system rows;
    rule 'stn': STATION-MAJOR - the first station's three, then the next;
    rule 'mix': two in-system rows (row 0, POI order) then two cross rows
    (row 1, then 2) -> the kept rows"""
    if rule == 'fair':                  # (24.9.4, BUILT: rrmsn.board_quota's quotas)
        return [r for r in rows if r[1] < r[2]['quota']]
    if rule == 'row':
        order = sorted(rows, key=lambda r: (r[1], r[0]))
    elif rule == 'stn':
        order = sorted(rows, key=lambda r: (r[0], r[1]))
    elif rule == 'mix':
        ins = sorted([r for r in rows if r[1] == 0], key=lambda r: r[0])
        crs = sorted([r for r in rows if r[1] != 0], key=lambda r: (r[1], r[0]))
        order = ins[:cap // 2] + crs
        order += [r for r in ins[cap // 2:]]
    else:
        raise ValueError(rule)
    return order[:cap]


# ---------------------------------------------------------------- census
class Ctx(object):
    """One galaxy's mission context: the galaxy, the pool the run loads,
    a clean mission model (no log, no taken rows)"""

    def __init__(self, gseed, cls=CLS):
        self.gseed = gseed
        meta = SH.meta_new()
        self.g, blk, rec = SH.new_run(cls, 0, gseed, meta)
        self.pool = P.run_pool(gseed, self.g, SH.run_known(meta, 0))
        self.path = path_of(self.g)
        self._sys = {}

    def system(self, i):
        if i not in self._sys:
            sy = G.generate(G.node_context(self.g, i))
            self._sys[i] = (sy, G.system_bytes(sy))
        return self._sys[i]

    def boards(self, i):
        """every station of node i: [(station order, row, offer)] as rolled
        (24.9: rows 0..2; a row whose header has no place is absent)"""
        sy, rec = self.system(i)
        dry = not SH.sys_stocks(SH.record_sold(rec, bytes(SH.STNREC_BYTES), i), i == self.g['home'])
        out = []
        cap0, M.BOARD_CAP = M.BOARD_CAP, 0          # (the full boards: the cap is a prefix)
        try:
            bs = [(so, poi, M.Run(self.g, self.gseed, self.pool, here=i, rec=bytearray(rec)).board(
                i, poi, sy['pois'][poi].get('faction', 0), dry)) for so, poi in enumerate(stations_of(sy))]
        finally:
            M.BOARD_CAP = cap0
        run = M.Run(self.g, self.gseed, self.pool, here=i, rec=bytearray(rec))
        for so, poi, b in bs:
            q = M.board_quota(self.gseed, i, rec, poi, cap=CAP0)
            for o in b:
                o['quota'] = q
                o['poi'], o['scope'] = poi, run.header(o['hdr'])['scope']
                o['limit'] = run.header(o['hdr'])['limit']
                o['name'] = self.pool[o['hdr']].get('name', '?')
                out.append((so, o['row'], o))
        return out


def census_one(gseed, rules=('fair', 'row', 'mix')):
    """-> dict: the path, and per path system (the last, REGULUS, left out:
    its business is the END MISSION) the boards' offers - in-system pay,
    cross-on-path pay (credited where step 1 lands), the rest, and the same
    under each cap rule"""
    c = Ctx(gseed)
    path = c.path
    idx = {n: k for k, n in enumerate(path)}
    sysl = []
    for k, n in enumerate(path[:-1]):
        sy, _ = c.system(n)
        sysl.append(dict(node=n, col=c.g['nodes'][n]['col'], tier=c.g['nodes'][n]['tier'],
                         stations=len(stations_of(sy)), pois=len(sy['pois']), offers=0,
                         ins=0, cross=0, other=0, cap={r: [0, 0] for r in rules},
                         ins_n=0, cross_n=0, back_n=0, orig=0, all_orig=0, back_pay=0,
                         orig_cap={r: 0 for r in rules}, all_cap={r: 0 for r in rules}))
    for k, n in enumerate(path[:-1]):
        rows = c.boards(n)
        keep = {r: {id(x[2]) for x in cap_pick(rows, CAP, r)} for r in rules}
        s = sysl[k]
        s['offers'] = len(rows)
        for so, row, o in rows:
            t = o['tnode']
            if t == n:
                dest, kind = k, 'ins'
            elif t in idx and idx[t] > k and idx[t] < len(path) - 1 and \
                    (not o['limit'] or idx[t] - k + 1 <= o['limit']):
                dest, kind = idx[t], 'cross'
            else:
                dest, kind = None, 'other'
            s['all_orig'] += o['pay']
            for r in rules:
                if id(o) in keep[r]:
                    s['all_cap'][r] += o['pay']
            if o['back']:
                s['back_n'] += 1
                s['back_pay'] += o['pay']
            if dest is None:
                s['other'] += o['pay']
                continue
            sysl[dest][kind] += o['pay']
            s[kind + '_n'] += 1
            s['orig'] += o['pay']
            for r in rules:
                if id(o) in keep[r]:
                    s['orig_cap'][r] += o['pay']
                    sysl[dest]['cap'][r][0 if kind == 'ins' else 1] += o['pay']
    return dict(gseed=gseed, hops=len(path) - 1, path=path, systems=sysl)


# ---------------------------------------------------------------- the path player
# (round 3) the END STATE's stats as OUTFIT's rows: (slot, stat)
UP_ROW = dict(TURN=(SH.SL_DRIVE, SH.UPD_TURN), SPEED=(SH.SL_DRIVE, SH.UPD_SPEED),
              CAPACITY=(SH.SL_SHIELD, SH.UPS_CAPACITY), POWER=(SH.SL_GUN, SH.UP_POWER),
              RATE=(SH.SL_GUN, SH.UP_RATE), REGULATOR=(SH.SL_SHIELD, SH.UPS_REGULATOR),
              OUTPUT=(SH.SL_PLANT, SH.UPP_OUTPUT), STORE=(SH.SL_PLANT, SH.UPP_STORE))
BUY_RESERVE = 400               # (round 3) CR the buying player keeps past an upgrade
TIRED = 3                       # (round 3) systems a good is carried before it is dumped at TRADED
FUEL_KEEP = 2                   # (round 4) jump fuel units more the sensible flyer keeps the CR for
                                # (the lane after next: a system ahead may sell none and pay nothing)


class PathPolicy(P.Human):
    """THE PATH PLAYER (the brief): the path, every station, every
    in-system offer and every cross offer that lands on the path ahead,
    every POI, every wreck and belt, a trade stack of a moderate good. `frac`
    the share of those taken (0.75: the 75% player, each choice drawn once
    on the run's stream).

    ROUND 3 (the owner's play, 2026-12-14): `honest` - it FIGHTS every
    interception (never flees: "I can always win them") and never pays a
    parley (`bribe` False); `buy` - it OUTFITS as it goes, END_ORDER's next
    grade whenever the bank holds its price and BUY_RESERVE past it, so the
    upgrades feed back into the fights; `goods` - up to that many DIFFERENT
    goods carried at once (the owner's "buy medicine and circuits, sell
    medicine at B and circuits at C"), each sold where it is WANTED or
    NEEDED, else dumped at a TRADED bid after TIRED systems or at the last
    system before REGULUS. Round 2's player (`honest` False, no buying,
    one good) is the default.

    ROUND 4 (jump fuel at 400 CR): `fuel_first` (on with `honest`) - the
    SENSIBLE FLYER keeps the CR for the next lane's fuel short and
    FUEL_KEEP units more before it buys an upgrade or a trade good
    (fuel_reserve); without it the honest player stranded itself in the
    home system in one run in nine."""

    name = 'path'

    def __init__(self, frac=1.0, stacks=1, honest=False, bribe=None, buy=False, goods=1, fuel_first=None,
                 **kw):
        self.stacks = stacks
        P.Human.__init__(self, mistakes=0.0, risk=0.4, outfit=False, max_msn=M.PLAYER_N, reach=9,
                         hunt=1.0, trade=True, docks=99, skim=False, land=False, flee=0.35,
                         fuel_margin=1, hands='person', **kw)
        self.frac = frac
        self.honest, self.buy, self.goods = honest, buy, goods
        self.fuel_first = honest if fuel_first is None else fuel_first
        self.bribe = (not honest) if bribe is None else bribe
        self._pick = {}

    def on_parley(self, run, en, ways):
        if not self.bribe:
            return None                     # (fight: the owner pays no one off)
        return P.Human.on_parley(self, run, en, ways)

    def on_intercept(self, run, en):
        if self.honest and not self.bribe:
            return 'fight'                  # (the owner: "I can always win them")
        return P.Human.on_intercept(self, run, en)

    def outfit_buy(self, run, dock):
        """(round 3) END_ORDER's next grade while the bank holds its price
        and BUY_RESERVE (at the station's level) past it; a stat OUTFIT
        refuses (RATE on a cool too short, a cap) is passed over"""
        if not dock.offers(SH.SVC_OUTFIT):
            return
        lv = dock.st['level']
        keep = BUY_RESERVE * lv // 100 + self.fuel_reserve(run, dock)
        for st, g in END_ORDER:
            if run.grades.get(st, 0) >= g or st in run.no_up:
                continue
            if run.v['credits'] - SH.up_price(dock.st, g) < keep:
                return
            sl, stat = UP_ROW[st]
            c0 = run.v['credits']
            if dock.upgrade(sl, stat):
                run.grades[st] = g
                run.led_add('fit', c0 - run.v['credits'])
                run.led_add('n_up', 1)
            else:
                run.no_up.add(st)

    def fuel_reserve(self, run, dock):
        """(round 4) THE SENSIBLE FLYER: CR kept for the jump fuel the next
        lane still needs past the tank (at this station's unit) before any
        upgrade or trade good is bought - jump fuel is the run's first call
        on the bank (REGULUS-CREDITS-PLAN R4.4), and FUEL_KEEP units more"""
        if not self.fuel_first:
            return 0
        k = run.path.index(run.node)
        if k + 1 >= len(run.path):
            return 0
        short = max(0, G.cost_ab(run.g, run.node, run.path[k + 1]) - run.sh['jfuel'])
        return (short + FUEL_KEEP) * SH.price(dock.st, SH.STN_NUM['jfuel'])

    def picks(self, run, key):
        """the 75% player's choice, once a thing (stable on revisits)"""
        if self.frac >= 1.0:
            return True
        if key not in self._pick:
            self._pick[key] = run.rng.chance(self.frac)
        return self._pick[key]

    # -- the lane: the path, nothing else
    def choose_lane(self, run):
        k = run.path.index(run.node)
        return run.path[k + 1]

    def leave_ok(self, run):
        return True

    def next_action(self, run):
        if not hasattr(run, '_pp') or run._pp[0] != run.node:
            run._pp = (run.node, set())
        done = run._pp[1]
        sy, _ = run.system(run.node)
        # 1. the log's steps here (in-system first: a lane FAILS them)
        tg = sorted(run.mission_targets(), key=lambda x: M.entry(run.msn.m, x[0])['lanes'] != M.ML_INSYS)
        for k, node, p, dk in tg:
            if node != run.node or k == M.END_SLOT:
                continue
            key = ('m', k, M.entry(run.msn.m, k)['step'], p)
            if key in done:
                continue
            done.add(key)
            if dk:
                st = p if p is not None else self.mission_station(run, k)
                if st is not None:
                    return ('dock', st)
            elif p is not None:
                return ('visit', p)
        # 2. every station (its board, its market, repairs and fuel)
        for s in sorted(run.stations(), key=lambda i: (run.leg_cost(i)[0], i)):
            if s not in done:
                done.add(s)
                return ('dock', s)
        # 3. every wreck and belt worked
        for poi, kind in run.works():
            if ('w', poi) not in done:
                done.add(('w', poi))
                if self.picks(run, ('w', run.node, poi)):
                    return ('work', poi)
        # 4. every other POI looked at (arrival events, sites)
        for poi in sorted(run.unvisited(), key=lambda i: (run.leg_cost(i)[0], i)):
            if ('v', poi) in done or sy['pois'][poi]['kind'] == N.K_STATION:
                continue
            done.add(('v', poi))
            if self.picks(run, ('v', run.node, poi)):
                return ('visit', poi)
        # 5. a step placed here since (a step's talk moved it on): once more
        for k, node, p, dk in run.mission_targets():
            if node == run.node and k != M.END_SLOT and ('m', k, M.entry(run.msn.m, k)['step'], p) not in done:
                return self.next_action(run)
        # 6. the gate: jump fuel no station sold is bought at the base unit
        nxt = self.choose_lane(run)
        c = G.cost_ab(run.g, run.node, nxt)
        if run.sh['jfuel'] < c:
            n = c - run.sh['jfuel']
            run.sh['jfuel'] += n
            run.v['credits'] -= n * SH.FUEL['price_j']
            run.spent['fuel'] += n * SH.FUEL['price_j']
            run.led_add('jf_grant', n)
        return ('gate', nxt)

    def at_dock(self, run, dock):
        run.seen_market(dock)
        tr = dock.goods()
        k = run.path.index(run.node)
        last = k >= len(run.path) - 2
        keep = set()
        g0, s0 = run.earned['goods'], run.earned['sell']
        for pl in list(run.plans):
            it, paid, ahead, k0, units = pl
            if not SH.hold_units(run.v['hold'], it):
                run.plans.remove(pl)
                continue
            m = tr.get(it)
            wanted = m and m['role'] in (SH.R_D, SH.R_N) and m['bid']
            dump = self.goods > 1 and m and m['bid'] and (last or k - k0 >= TIRED)
            if not (wanted or dump):
                keep.add(it)
                continue
            c0 = run.v['credits']
            dock.sell_goods(keep=set(i for i, n in run.v['hold'] if i and i != it))
            got = run.v['credits'] - c0
            run.led_add('trade_got', got)
            run.led_add('trade_paid', paid)
            run.led_add('trades', 1)
            run.led_add('trade_dumped', 0 if wanted else 1)
            if run.led:
                run.led[-1].setdefault('tradelog', []).append((it, units, paid, got, k - k0, bool(wanted)))
            g0 += got
            run.plans.remove(pl)
        dock.sell_goods(keep=keep)
        run.led_add('enc_sell', run.earned['goods'] - g0 + run.earned['sell'] - s0)
        dock.refuel()
        dock.repair()
        dock.rearm()
        if self.buy:
            self.outfit_buy(run, dock)
        self.take_missions(run, dock)
        if len(run.plans) < self.goods:
            self.buy_plan(run, dock)
        dock.refuel()

    def buy_plan(self, run, dock):
        """A STACK of each moderate good MADE HERE (PRODUCES) that a system
        on the path ahead WANTS or NEEDS (the market model's roles: round
        3 reads them off rrship.gal_trade - the truth - where round 2 read
        the run block's, whose systems ahead had no market key stamped yet,
        so it saw the wrong wants), up to `goods` different goods held"""
        tr = dock.goods()
        k = run.path.index(run.node)
        held = {pl[0] for pl in run.plans}
        for it in MODERATE:
            if len(run.plans) >= self.goods:
                return
            m = tr.get(it)
            if it in held or not m or m['role'] != SH.R_P or not m['stock'] or not m['ask']:
                continue
            run.led_add('trade_opp', 1)
            if not self.picks(run, ('t', run.node, it)):
                continue
            ahead = None
            for j in run.path[k + 1:-1]:
                if any(r == it for r in run.wants_at(j)):
                    ahead = j
                    break
            if ahead is None:
                run.led_add('trade_nodest', 1)
                continue
            q = min(SH.ITEMS[it]['stack'] * self.stacks, m['stock'])
            if self.fuel_first:             # (round 4) the next lane's fuel first
                q = min(q, max(0, run.v['credits'] - self.fuel_reserve(run, dock)) // max(1, m['ask']))
                if q <= 0:
                    continue
            c0 = run.v['credits']
            got = dock.buy_goods(it, q)
            if got:
                run.plans.append((it, c0 - run.v['credits'], ahead, k, got))
                run.led_add('trade_bought', c0 - run.v['credits'])

    def take_missions(self, run, dock):
        if getattr(self, 'nomsn', False):
            return
        b = dock.board()
        k = run.path.index(run.node)
        ahead = {j: d for d, j in enumerate(run.path[k:-1])}
        for x in sorted(b, key=lambda x: -x['pay']):
            run.led_add('offers_seen', 1)
            if x['dest'] not in ahead:
                continue
            d = ahead[x['dest']]
            if x['limit'] and d + 1 > x['limit'] and d:
                continue
            if not self.picks(run, ('o', run.node, dock.poi, x['o']['row'])):
                continue
            if M.count(run.msn.m) >= M.PLAYER_N:
                run.led_add('log_full', 1)
                continue
            if dock.take(x):
                run.led_add('msn_taken', 1)
                run.led_add('offered_pay', x['pay'])

    def on_intercept(self, run, en):
        return P.Human.on_intercept(self, run, en)


LED_KEYS = ('msn', 'enc_talk', 'enc_sell', 'parley', 'fines', 'repair', 'rearm', 'fuel', 'trade_got',
            'trade_paid', 'trade_bought', 'trades', 'deaths', 'jf_grant', 'sf_grant', 'offers_seen',
            'msn_taken', 'offered_pay', 'log_full', 'msn_done', 'other_talk')


class PathRun(P.Run):
    """rrplay's Run for the path player: the path, the ledger per system,
    the cap (24.9's boards cut to CAP a system), IMMORTAL (a death counted,
    the hull made whole), its run ended on REGULUS's arrival"""

    def __init__(self, gseed, policy, fm, cls=CLS, **kw):
        P.Run.__init__(self, gseed, cls, policy, fm, **kw)
        self.path = path_of(self.g)
        self.plans = []                 # (good, paid, the node ahead that wants it, k bought, units)
        self.grades, self.no_up = {}, set()
        self._gt = None
        self.led = []
        self.credits0 = self.v['credits']
        self._booked = 0

    # -- the ledger
    def led_add(self, k, n):
        if self.led:
            self.led[-1][k] = self.led[-1].get(k, 0) + n

    def resale(self, hold=None):
        """the hold's goods at what a station here would pay (A.1): an
        item's value x STN_NUM sell % x this system's price level - the
        mission crates nothing (rrship.sell_price's rule without a
        station's own +-12% vary); EQUIPMENT (19.18.16.2) at a neutral
        standing's % of its value, no level"""
        lv = SH.STN_NUM['level'][min(7, self.g['nodes'][self.node]['tier'])]
        v = e = 0
        for it, n in (self.v['hold'] if hold is None else hold):
            if not it or SH.is_msn_item(it):
                continue
            x = SH.item(it, self.v.get('arm')) if it >= SH.I_ARMOURY else SH.ITEMS[it]
            if it >= SH.I_ARMOURY or SH.is_equip(it):
                e += x['value'] * (1 if it >= SH.I_ARMOURY else n)
            else:
                v += x['value'] * n
        return v * SH.STN_NUM['sell'] * lv // 10000 + e * SH.sell_eq({}) // 100

    def book(self, k, v):
        """an item value acquired, booked to source k (A.1)"""
        if v:
            self.led_add(k, v)
            if not k.endswith('_fuel'):     # (site_here nets the ITEMS booked inside it)
                self._booked += v

    def talk_apply(self, c, kind=None):
        gain = c['credits'] - self.v['credits']
        src = {'offer': 'msn', 'step': 'msn', 'event': 'enc', 'site': 'enc',
               'hail': 'enc'}.get(kind, 'other')
        if gain:
            self.led_add({'msn': 'msn', 'enc': 'enc_talk'}.get(src, 'other_talk'), gain)
        h0, j0, s0 = self.resale(), self.sh['jfuel'], self.sh['sfuel']
        P.Run.talk_apply(self, c, kind)
        self.book(src + '_items', self.resale() - h0)
        self.book(src + '_fuel', max(0, self.sh['jfuel'] - j0) * SH.FUEL['price_j']
                  + max(0, self.sh['sfuel'] - s0) * SH.FUEL['price_s'])

    def put(self, it, n, why):
        h0 = self.resale()
        r = P.Run.put(self, it, n, why)
        self.book('pods' if why == 'pod' else 'other_items', self.resale() - h0)
        return r

    def work(self, poi):
        h0 = self.resale()
        P.Run.work(self, poi)
        self.book('salvage', self.resale() - h0)

    def breach(self):
        """a fight's breaches (rrplay.breach): the cargo a breached cell held
        is LOST - booked as such (never income), so a site's fight does not
        read the loss as negative salvage in site_here's residual"""
        h0 = self.resale()
        P.Run.breach(self)
        self.book('breach_lost', self.resale() - h0)

    def site_here(self, poi):
        h0, b0 = self.resale(), self._booked
        P.Run.site_here(self, poi)
        self.book('salvage', self.resale() - h0 - (self._booked - b0))

    def arrive(self, start=False):
        nd = self.g['nodes'][self.node]
        sy, _ = self.system(self.node)
        self.close_sys()                    # (the system flown out of: everything to the lane)
        if self.node != self.g['regulus']:
            self.led.append(dict(node=self.node, col=nd['col'], tier=nd['tier'],
                                 stations=len(stations_of(sy)), pois=len(sy['pois']),
                                 cr_in=self.v['credits'], sp0=dict(self.spent), er0=dict(self.earned),
                                 us0=dict(self.used), held_in=self.resale()))
        P.Run.arrive(self, start)
        if not start and self.node == self.g['regulus']:
            self.finish('regulus', 'REGULUS reached')

    def close_sys(self):
        """the system's spending, out of rrplay's own counters"""
        if not self.led or 'cr_out' in self.led[-1]:
            return
        L = self.led[-1]
        for k in ('repair', 'rearm', 'fines', 'parley', 'fuel'):
            L[k] = L.get(k, 0) + self.spent[k] - L['sp0'][k]
        for k in ('fight', 'kill', 'fight_won', 'fight_escaped', 'flee', 'parley_pay', 'event',
                  'fight-event', 'hail-event', 'civil-event', 'site_visit', 'salvage_wreck',
                  'salvage_belt', 'pod_pick', 'msn_step', 'weapon_drop'):
            L['n_' + k] = self.used[k] - L['us0'].get(k, 0)
        L['cr_out'] = self.v['credits']
        del L['sp0'], L['er0'], L['us0']

    def finish(self, why, detail):
        if why in ('killed', 'adrift', 'stranded', 'broke'):
            self.led_add('deaths', 1)
            self.led_add('death_' + why, 1)
            self.sh['hull'] = self.hull_max()
            return
        self.close_sys()
        P.Run.finish(self, why, detail)

    def strand_test(self):
        return False

    def travel(self, dest):
        """sub fuel bought at the base unit where the tank is short (a
        station's REFUEL, as the player would have; never ADRIFT)"""
        if self.here != dest:
            cost, _ = self.leg_cost(dest)
            if self.sh['sfuel'] < cost:
                n = min(self.scap(), cost + 2) - self.sh['sfuel']
                if n > 0:
                    self.sh['sfuel'] += n
                    self.v['credits'] -= n * SH.FUEL['price_s']
                    self.spent['fuel'] += n * SH.FUEL['price_s']
                    self.led_add('sf_grant', n)
        P.Run.travel(self, dest)

    def mission_settle(self, k, e, name):
        d0 = self.mpay
        P.Run.mission_settle(self, k, e, name)
        if self.mpay != d0:
            self.led_add('msn_done', 1)

    # -- trade look-ahead (the market model's roles at a node on the path)
    def wants_at(self, j):
        """(round 3) the goods node j's stations WANT or NEED - the trade
        model's own demands (rrship.gal_trade), what the player finds on
        arrival. Round 2 read rrship.sys_station off the run block, where a
        system not yet arrived at has no market key stamped (21.15.4): the
        wrong goods (A.3's '84% unwanted ahead' was that)"""
        if self._gt is None:
            self._gt = SH.gal_trade(self.gseed)
        return list(self._gt['nodes'][j]['demands'])

    def wants_at_r2(self, j):
        """round 2's look-ahead (the run block's, unstamped ahead): kept for
        the comparison"""
        sy, rec = self.system(j)
        out = []
        blk = bytes(self.sync())
        for poi in stations_of(sy):
            st = SH.sys_station(rec, poi + 1, j, self.g['home'], self.stands(), run=blk)
            for it, m in (st.get('trade') or {}).items():
                if m['role'] in (SH.R_D, SH.R_N) and m['bid']:
                    out.append(it)
        return out


def play_one(job):
    """(gseed, frac, cap, stacks, samples) -> the run's ledger. cap 0: the
    boards uncapped (rrmsn.BOARD_CAP 0, the tree before 24.9.4)"""
    gseed, frac, cap, stacks, samples = job[:5]
    opt = job[5] if len(job) > 5 else {}
    global _FM
    if _FM is None:
        _FM = P.FightModel(False, samples, CACHE)
    M.BOARD_CAP = CAP0 if cap else 0
    pol = PathPolicy(frac, stacks=stacks, honest=opt.get('honest', False), bribe=opt.get('bribe'),
                     buy=opt.get('buy', False), goods=opt.get('goods', 1))
    pol.nomsn = opt.get('nomsn', False)
    P.STEP_EATS = opt.get('old_step', False)
    r = PathRun(gseed, pol, _FM, cls=opt.get('cls', CLS), pilot=P.PILOTS[opt.get('pilot', 'person')], seed=7,
                knobs=dict(pg=0) if opt.get('nopg') else None)
    t0 = time.time()
    try:
        r.play()
        err = None
    except Exception as e:          # (a model refusing the bot's state: reported)
        import traceback
        err = '%s: %s %s' % (type(e).__name__, e, traceback.format_exc()[-400:])
        r.close_sys()
    sysl = []
    for L in r.led:
        if 'cr_out' not in L:
            L['cr_out'] = r.v['credits']
            for k in ('sp0', 'er0', 'us0'):
                L.pop(k, None)
        sysl.append(L)
    return dict(gseed=gseed, frac=frac, cap=cap, stacks=stacks, opt=opt, grades=r.grades, end=r.end, err=err,
                path=r.path,
                hops=len(r.path) - 1, credits0=r.credits0, credits=r.v['credits'], systems=sysl,
                held=r.resale(), wall=round(time.time() - t0, 2), new=dict(_FM.new),
                pmeet=r.pmeet, meets=r.meets, pguar=r.pguar,
                pgsel=r.pgsel, kdrops=r.kdrops,
                pg=dict((k, r.used[k]) for k in ('pg_placed', 'pg_board', 'pg_spent', 'meet_quiet')))


_FM = None


def report_meets(res, title=''):
    """(REGULUS-SPEC 23.18.7) THE MEETINGS a path player had: the runs that
    met a locked pilot (RRRN_PMEET), how (an encounter, a mission step), and
    the guarantee's arm"""
    n = len(res)
    met = sum(1 for r in res if r.get('pmeet'))
    by = {}
    for r in res:
        for _nd, _card, kind, pgm in r.get('meets', ()):
            k = ('guaranteed ' if pgm else '') + kind
            by[k] = by.get(k, 0) + 1
    pg = {k: sum(r.get('pg', {}).get(k, 0) for r in res) for k in ('pg_placed', 'pg_board', 'pg_spent',
                                                                       'meet_quiet')}
    gm = sum(1 for r in res if any(m[3] for m in r.get('meets', ())))
    cards = {}
    for r in res:
        if r.get('pgsel'):
            nm = SH.PILOTS[r['pgsel'] & 7]['name']
            cards[nm] = cards.get(nm, 0) + 1
    print('\nMEETINGS (%s): %d of %d runs met a locked pilot (%.0f%%), %d met THE GUARANTEED one (%.0f%%); '
          'meetings by kind %s; the guarantee placed an encounter %d, a board row %d, spent %d; its pilot %s; '
          'quiet fires %d' % (title, met, n, 100.0 * met / max(1, n), gm, 100.0 * gm / max(1, n), by,
                              pg['pg_placed'], pg['pg_board'], pg['pg_spent'], cards, pg['meet_quiet']))


def report_rares(res, title=''):
    """(REGULUS-SPEC 19.10.3.3, RR_SIMVER 85) THE RARES AS LOOT: the runs
    whose kill pods held a CORONA or a LODESTONE (rrship.kill_drop), of the
    runs with a kill at RARE_TIER or more, and SCEPTRE's beside them"""
    rare = {SH.weapon_item(w): SH.WEAPONS[w]['name'] for w in SH.RARE_DROP}
    late = [r for r in res if any(t >= SH.RARE_TIER for t, _ in r.get('kdrops', ()))]
    got = [[rare[it] for _, it in r['kdrops'] if it in rare] for r in late]
    by = {}
    for g in got:
        for k in g:
            by[k] = by.get(k, 0) + 1
    sc = sum(1 for r in res for _, it in r.get('kdrops', ()) if it == SH.weapon_item(SH.W_SCEPTRE))
    nk = sum(1 for r in late for t, _ in r['kdrops'] if t >= SH.RARE_TIER)
    print('\nRARES (%s): %d of %d runs with a kill at tier %d+ had a rare in a kill pod (%.0f%%; %s); '
          'kills there %d (%.1f a run); SCEPTREs %d' % (title, sum(1 for g in got if g), len(late),
                                                        SH.RARE_TIER + 1, 100.0 * sum(1 for g in got if g)
                                                        / max(1, len(late)), by, nk, nk / max(1, len(late)), sc))


SOURCES = ('missions', 'encounters', 'pods', 'salvage', 'trade')


def attr(L):
    """(A.1) a system's income by SOURCE, every reward at its resale value
    where it was GOT (an item booked when it entered the hold, at what a
    station here would pay; fuel at the base unit): -> dict(missions,
    encounters (gross), pods, salvage, trade, costs (rearm, repair,
    parleys, fines), fuel)"""
    g = L.get
    return dict(missions=g('msn', 0) + g('msn_items', 0) + g('msn_fuel', 0),
                encounters=g('enc_talk', 0) + g('enc_items', 0) + g('enc_fuel', 0) + g('other_talk', 0)
                + g('other_items', 0) + g('other_fuel', 0),
                pods=g('pods', 0), salvage=g('salvage', 0),
                trade=g('trade_got', 0) - g('trade_paid', 0),
                costs=g('repair', 0) + g('rearm', 0) + g('parley', 0) + g('fines', 0),
                fuel=g('fuel', 0))


def sys_sums(L):
    """a system's ledger -> (missions, encounters net, trade profit, costs)"""
    msn = L.get('msn', 0)
    enc = L.get('enc_talk', 0) + L.get('enc_sell', 0) - L.get('parley', 0) - L.get('fines', 0) \
        - L.get('repair', 0) - L.get('rearm', 0) + L.get('other_talk', 0)
    trade = L.get('trade_got', 0) - L.get('trade_paid', 0)
    return msn, enc, trade, L.get('fuel', 0)


# ---------------------------------------------------------------- prices
def price_table():
    """the OUTFIT ladder at each tier's price level (STN_NUM level %; a
    station's own vary moves an ITEM +-12%, never an upgrade)"""
    lv = SH.STN_NUM['level']
    rows = []
    for t in range(8):
        st = dict(level=lv[t])
        g = [SH.up_price(st, k) for k in range(1, SH.UP_GRADE_MAX + 1)]
        rows.append(dict(tier=t, level=lv[t], g=g, to3=sum(g[:3]), to5=sum(g),
                         weapons=[(SH.WEAPONS[w]['name'], SH.WEAPONS[w]['value'] * lv[t] // 100)
                                  for w in SH.shop_weapons(t)]))
    return rows


IMPORTANT = (('DRIVE', 'TURN'), ('DRIVE', 'SPEED'), ('GUN', 'RATE'), ('GUN', 'POWER'), ('SHIELD', 'CAPACITY'))


def costs_at(level):
    """what the owner's milestones cost at a price level"""
    st = dict(level=level)
    g1 = SH.up_price(st, 1)
    to3 = sum(SH.up_price(st, k) for k in (1, 2, 3))
    top = sum(SH.up_price(st, k) for k in range(1, SH.UP_GRADE_MAX + 1))
    n = len(IMPORTANT)
    mid = 1500 * level // 100                   # SERPENTINE / ARBALEST / STARLING, value 1500
    fee = max(SH.SWAP_MIN, 1500 * SH.SWAP_PCT // 100)
    end = sum(SH.UP_PRICE[g - 1] for _, g in END_ORDER) * level // 100
    return dict(all_g1=n * g1, all_g3=n * to3, all_top=n * top, weapon_rp3=mid + fee + 2 * to3,
                weapon_top=mid + fee + n * top, end_state=end)


# ---------------------------------------------------------------- report
def _q(xs):
    if not xs:
        return (0, 0)
    return (statistics.mean(xs), statistics.median(xs))


def report_play(res, out=sys.stdout, title=''):
    """(A.1) per column and per jump, income by SOURCE (every reward at its
    resale value where it was got), the costs, the net and the shares; by
    station count; (A.3) the costs and the fights; the trades"""
    w = out.write
    ok = [r for r in res if not r['err']]
    w('## %s  (%d galaxies, %d errors)\n\n' % (title, len(ok), len(res) - len(ok)))
    bycol = {}
    for r in ok:
        for L in r['systems']:
            bycol.setdefault(L['col'], []).append((attr(L), L))
    m = statistics.mean
    w('| col | systems | missions | encounters (gross) | pods | salvage | trade | costs | NET mean / med | '
      'msn % | enc % | pods+salv % | trade % |\n|' + '---|' * 13 + '\n')
    for c in sorted(bycol):
        xs = bycol[c]
        A = {k: [x[0][k] for x in xs] for k in SOURCES + ('costs',)}
        net = [sum(x[0][k] for k in SOURCES) - x[0]['costs'] for x in xs]
        G_ = sum(max(0, sum(A[k])) for k in SOURCES) or 1
        w('| %d | %d | %.0f | %.0f | %.0f | %.0f | %.0f | %.0f | %.0f / %.0f | %.0f | %.0f | %.0f | %.0f |\n' % (
            (c, len(xs)) + tuple(m(A[k]) for k in SOURCES) + (m(A['costs']),) + _q(net) +
            (100 * sum(A['missions']) / G_, 100 * sum(A['encounters']) / G_,
             100 * (sum(A['pods']) + sum(A['salvage'])) / G_, 100 * max(0, sum(A['trade'])) / G_)))
    tot = {k: sum(attr(L)[k] for r in ok for L in r['systems']) for k in SOURCES + ('costs',)}
    G_ = sum(max(0, tot[k]) for k in SOURCES) or 1
    w('| all | | %s | **gross shares**: missions %.0f%%, encounters %.0f%%, pods %.0f%%, salvage %.0f%%, '
      'trade %.0f%%; costs = %.0f%% of gross |\n\n' % (
          ' | '.join('%.0f' % (tot[k] / max(1, len(ok))) for k in SOURCES), *[100 * max(0, tot[k]) / G_ for k in SOURCES],
          100 * tot['costs'] / G_))
    w('| jump k | cum. missions | cum. encounters | cum. pods+salvage | cum. trade | cum. costs | cum. NET mean / med '
      '| WORTH on arrival (bank + hold at resale) mean / med |\n|---|---|---|---|---|---|---|---|\n')
    for k in range(1, 11):
        rows = []
        for r in ok:
            if len(r['systems']) < k:
                continue
            a = [attr(L) for L in r['systems'][:k]]
            S_ = {q: sum(x[q] for x in a) for q in SOURCES + ('costs',)}
            L = r['systems'][k - 1]
            nxt = r['systems'][k] if len(r['systems']) > k else None
            worth = (nxt['cr_in'] + nxt['held_in']) if nxt else (r['credits'] + r['held'])
            rows.append((S_, worth))
        if len(rows) < max(3, len(ok) // 4):
            break
        net = [sum(x[0][q] for q in SOURCES) - x[0]['costs'] for x in rows]
        w('| %d (n=%d) | %.0f | %.0f | %.0f | %.0f | %.0f | %.0f / %.0f | %.0f / %.0f |\n' % (
            (k, len(rows), m(x[0]['missions'] for x in rows), m(x[0]['encounters'] for x in rows),
             m(x[0]['pods'] + x[0]['salvage'] for x in rows), m(x[0]['trade'] for x in rows),
             m(x[0]['costs'] for x in rows)) + _q(net) + _q([x[1] for x in rows])))
    w('\n| stations | systems | missions mean / med | encounters | pods+salvage | trade | costs | NET |\n'
      '|---|---|---|---|---|---|---|---|\n')
    bys = {}
    for r in ok:
        for L in r['systems']:
            bys.setdefault(min(4, L['stations']), []).append(attr(L))
    for st_ in sorted(bys):
        xs = bys[st_]
        w('| %s | %d | %.0f / %.0f | %.0f | %.0f | %.0f | %.0f | %.0f |\n' % (
            ('4+' if st_ == 4 else st_, len(xs)) + _q([x['missions'] for x in xs]) +
            (m(x['encounters'] for x in xs), m(x['pods'] + x['salvage'] for x in xs), m(x['trade'] for x in xs),
             m(x['costs'] for x in xs), m(sum(x[q] for q in SOURCES) - x['costs'] for x in xs))))
    # (A.3) the costs and what earns them
    w('\n| col | fights | kills | fled/escaped | parleys paid | deaths | rearm | repair | parley CR | events | '
      'pods value | encounter talks | salvage |\n|' + '---|' * 13 + '\n')
    for c in sorted(bycol):
        xs = [x[1] for x in bycol[c]]
        g = lambda k: m(L.get(k, 0) for L in xs)     # noqa: E731
        w('| %d | %.2f | %.2f | %.2f | %.2f | %.2f | %.0f | %.0f | %.0f | %.2f | %.0f | %.0f | %.0f |\n' % (
            c, g('n_fight'), g('n_kill'), g('n_fight_escaped'), g('n_parley_pay'), g('deaths'), g('rearm'),
            g('repair'), g('parley'), g('n_event'), g('pods'), g('enc_talk') + g('enc_items') + g('enc_fuel'),
            g('salvage')))
    tk = sum(L.get('msn_taken', 0) for r in ok for L in r['systems'])
    dn = sum(L.get('msn_done', 0) for r in ok for L in r['systems'])
    tl = [t for r in ok for L in r['systems'] for t in L.get('tradelog', [])]
    opp = sum(L.get('trade_opp', 0) for r in ok for L in r['systems'])
    nod = sum(L.get('trade_nodest', 0) for r in ok for L in r['systems'])
    dt = sum(L.get('deaths', 0) for r in ok for L in r['systems'])
    w('\nmissions taken %d, DONE %d (%.0f%%); deaths %d (%.2f a run); ends %s\n' % (
        tk, dn, 100.0 * dn / tk if tk else 0, dt, dt / max(1, len(ok)),
        {e: sum(1 for r in ok if r['end'] == e) for e in set(r['end'] for r in ok)}))
    if tl:
        w('trades: %d (%.2f a run); a trade %.1f units, paid %.0f, got %.0f, profit %.0f (%.0f a unit, %.0f%% '
          'of the stake), %.1f systems from buy to sale; %d systems MADE a moderate good with stock, %d of '
          'them had no WANTS ahead on the path\n' % (
              len(tl), len(tl) / max(1, len(ok)), m(t[1] for t in tl), m(t[2] for t in tl), m(t[3] for t in tl),
              m(t[3] - t[2] for t in tl), m((t[3] - t[2]) / max(1, t[1]) for t in tl),
              100 * m((t[3] - t[2]) / max(1, t[2]) for t in tl), m(t[4] for t in tl), opp, nod))
        bygood = {}
        for t in tl:
            bygood.setdefault(t[0], []).append(t[3] - t[2])
        w('by good: %s\n' % ', '.join('%s %d x %.0f' % (SH.ITEMS[i]['name'], len(v), m(v))
                                     for i, v in sorted(bygood.items())))
    w('\n')


def report_census(res, out=sys.stdout):
    w = out.write
    w('## census (%d galaxies): pay OFFERED on the path\n\n' % len(res))
    bycol, bys = {}, {}
    for r in res:
        for s in r['systems']:
            bycol.setdefault(s['col'], []).append(s)
            bys.setdefault(min(4, s['stations']), []).append(s)
    rules = list(res[0]['systems'][0]['cap'])
    w('| col | systems | stations mean | offers mean | in-system pay | cross-on-path pay | taken pay mean / med |'
      + ''.join(' cap4 %s |' % r for r in rules) + '\n|' + '---|' * (7 + len(rules)) + '\n')
    for c in sorted(bycol):
        xs = bycol[c]
        tot = [s['ins'] + s['cross'] for s in xs]
        w('| %d | %d | %.2f | %.2f | %.0f | %.0f | %.0f / %.0f |' % (
            (c, len(xs), statistics.mean(s['stations'] for s in xs), statistics.mean(s['offers'] for s in xs),
             statistics.mean(s['ins'] for s in xs), statistics.mean(s['cross'] for s in xs)) + _q(tot))
          + ''.join(' %.0f |' % statistics.mean(sum(s['cap'][r]) for s in xs) for r in rules) + '\n')
    w('\n| stations | systems | offers | posted pay (all offers) | takeable pay, by ORIGIN mean / med |'
      + ''.join(' cap4 %s (origin) |' % r for r in rules) + ' taken pay, by DESTINATION |'
      + ' backward offers / pay |\n|' + '---|' * (7 + len(rules)) + '\n')
    for k in sorted(bys):
        xs = bys[k]
        w('| %s | %d | %.2f | %.0f | %.0f / %.0f |' % (('4+' if k == 4 else k, len(xs),
                                                      statistics.mean(s['offers'] for s in xs),
                                                      statistics.mean(s['all_orig'] for s in xs)) +
                                                     _q([s['orig'] for s in xs]))
          + ''.join(' %.0f |' % statistics.mean(s['orig_cap'][r] for s in xs) for r in rules)
          + ' %.0f | %.2f / %.0f |\n' % (statistics.mean(s['ins'] + s['cross'] for s in xs),
                                         statistics.mean(s['back_n'] for s in xs),
                                         statistics.mean(s['back_pay'] for s in xs)))
    w('\n| jump k | cum. taken pay mean / med |' + ''.join(' cap4 %s |' % r for r in rules)
      + ' cum. POSTED pay (every offer, backward x3 included) | ...of it backward |'
      + ''.join(' POSTED cap4 %s |' % r for r in rules) + '\n|' + '---|' * (4 + 2 * len(rules)) + '\n')
    for k in range(1, 11):
        xs = [r for r in res if len(r['systems']) >= k]
        if len(xs) < len(res) // 4:
            break
        w('| %d (n=%d) | %.0f / %.0f |' % ((k, len(xs)) + _q([sum(s['ins'] + s['cross'] for s in r['systems'][:k])
                                                             for r in xs]))
          + ''.join(' %.0f |' % statistics.mean(sum(sum(s['cap'][ru]) for s in r['systems'][:k]) for r in xs)
                    for ru in rules)
          + ' %.0f | %.0f |' % (statistics.mean(sum(s['all_orig'] for s in r['systems'][:k]) for r in xs),
                               statistics.mean(sum(s['back_pay'] for s in r['systems'][:k]) for r in xs))
          + ''.join(' %.0f |' % statistics.mean(sum(s['all_cap'][ru] for s in r['systems'][:k]) for r in xs)
                    for ru in rules) + '\n')
    w('\n')


def report_prices(out=sys.stdout):
    w = out.write
    G_ = SH.UP_GRADE_MAX
    w('| tier | level %% | %s | 0 -> 3 | 0 -> %d | shop weapons (price at level) |\n|%s\n' % (
        ' | '.join('grade %d' % g for g in range(1, G_ + 1)), G_, '---|' * (G_ + 5)))
    for r in price_table():
        w('| %d | %d | %s | %d | %d | %s |\n' % (r['tier'], r['level'], ' | '.join(str(x) for x in r['g']),
                                              r['to3'], r['to5'], ', '.join('%s %d' % x for x in r['weapons'])))
    w('\n')


def afford(res, level_of_jump=None):
    """the first jump k at which the bank (no outfitting) covers each
    milestone, at the price level of the system it is in - per galaxy ->
    {milestone: [k or None]}"""
    out = {}
    for r in res:
        if r['err']:
            continue
        for ms in ('all_g1', 'all_g3', 'weapon_rp3', 'all_top', 'end_state', 'weapon_top'):
            got = None
            for k, L in enumerate(r['systems']):
                need = costs_at(SH.STN_NUM['level'][min(7, L['tier'])])[ms]
                # (on arrival at system k, with what systems 0..k-1 earned;
                # the bank as the ledger keeps it, the stake of a carried
                # stack included)
                if L['cr_in'] >= need:
                    got = k
                    break
            out.setdefault(ms, []).append(got)
    return out


# (12.7.5.3) THE OWNER'S END STATE at REGULUS for a path player: three
# upgrades maxed and one weapon upgrade maxed (TURN, SPEED, CAPACITY; POWER),
# a couple at grade 3 (RATE, the SHIELD's REGULATOR), everything else at
# least grade 2 (the PLANT's OUTPUT and STORE). END_ORDER is how a player
# who makes those choices buys: everything to grade 2, then the grade 3s,
# then the four on to grade 4 and to 5 - (stat, grade) a purchase
END_G5 = ('TURN', 'SPEED', 'CAPACITY', 'POWER')
END_G3 = ('RATE', 'REGULATOR')
END_G2 = ('OUTPUT', 'STORE')
END_ORDER = ([(st, g) for g in (1, 2) for st in END_G5 + END_G3 + END_G2] +
             [(st, 3) for st in END_G3 + END_G5] + [(st, 4) for st in END_G5] + [(st, 5) for st in END_G5])


def end_state(worth, level):
    """what END_ORDER's purchases `worth` buys at a price `level` % ->
    (purchases made, the grades reached {stat: g}, CR left)"""
    got, left = {}, worth
    n = 0
    for st, g in END_ORDER:
        p = SH.UP_PRICE[g - 1] * level // 100
        if p > left:
            break
        left -= p
        got[st] = g
        n += 1
    return n, got, left


def report_end(res, out=sys.stdout, title='', level=120):
    """(12.7.5.3) the END STATE each run's worth at REGULAR's arrival buys
    (no upgrade bought on the way, so none of its payback counted)"""
    w = out.write
    ok = [r for r in res if not r['err']]
    worth = sorted(r['credits'] + r['held'] for r in ok)
    tot = sum(SH.UP_PRICE[g - 1] for _, g in END_ORDER) * level // 100
    w('END STATE (%s, prices at level %d%%: the whole basket %d CR; worth at REGULUS mean %.0f, median %.0f): '
      '%d of %d runs buy all of it\n\n' % (title, level, tot, statistics.mean(worth), statistics.median(worth),
                                          sum(1 for x in worth if end_state(x, level)[0] == len(END_ORDER)),
                                          len(worth)))
    w('| quantile | worth | grades reached (TURN SPEED CAPACITY POWER / RATE REGULATOR / OUTPUT STORE) | CR left |\n'
      '|---|---|---|---|\n')
    for q, lab in ((0.1, '10%'), (0.25, '25%'), (0.5, 'median'), (0.75, '75%'), (0.9, '90%')):
        x = worth[min(len(worth) - 1, int(q * len(worth)))]
        n, got, left = end_state(x, level)
        w('| %s | %d | %s / %s / %s | %d |\n' % (lab, x, ' '.join(str(got.get(s_, 0)) for s_ in END_G5),
                                                 ' '.join(str(got.get(s_, 0)) for s_ in END_G3),
                                                 ' '.join(str(got.get(s_, 0)) for s_ in END_G2), left))
    w('\n')


def report_afford(res, out=sys.stdout, title=''):
    w = out.write
    a = afford(res)
    w('| milestone (%s) | median jump | 25%% | 75%% | never on the path |\n|---|---|---|---|---|\n' % title)
    for ms, xs in a.items():
        got = sorted(x for x in xs if x is not None)
        nv = sum(1 for x in xs if x is None)
        if got:
            q = statistics.quantiles(got, n=4) if len(got) > 1 else [got[0]] * 3
            w('| %s | %s | %.0f | %.0f | %d of %d |\n' % (ms, statistics.median(got), q[0], q[2], nv, len(xs)))
        else:
            w('| %s | - | - | - | %d of %d |\n' % (ms, nv, len(xs)))
    w('\n')


# ---------------------------------------------------------------- slots (A.2)
def slots_one(gseed):
    """(A.2) "are missions eating encounter locations?" - on the path's
    systems: the arrival roll's hits (rrenc.arrival_roll, a function of the
    place alone) and the POIs whose roll FIRES a record (rrenc.poi_entry
    over the run's pool), with the pool the run loads and with a pool rolled
    as if the mission region took no room in THE POOL's cap (POOL_MAX + its
    records) -> {'hits', 'fire', 'fire0', 'enc', 'enc0', 'msn'} sums"""
    import rrenc as E
    raw = P.enc_pack()
    _, d = E.pack_dir(raw)
    nm = sum(x['nrec'] for x in E.msn_dir(d))
    c = Ctx(gseed)
    known = SH.run_known(SH.meta_new(), 0)
    out = dict(sys=0, hits=0, fire=0, fire0=0, enc=0, enc0=0, msn=nm)
    pools = {}
    for tag, cap in (('', E.POOL_MAX), ('0', E.POOL_MAX + nm)):
        ld = E.ram_load(gseed, c.g, raw, E.RUN_BUDGET, known, cap=cap)
        pools[tag] = ld['pool']
        out['enc' + tag] = sum(1 for r in ld['pool'] if r['trig'] != E.TRIG_MISSION)
    for n in c.path[:-1]:
        sy, _ = c.system(n)
        nd = c.g['nodes'][n]
        out['sys'] += 1
        for i, p in enumerate(sy['pois']):
            if p['kind'] == N.K_GATE:
                continue
            out['hits'] += bool(E.arrival_roll(gseed, n, i, p, False, None)[0])
            for tag in ('', '0'):
                if E.poi_entry(gseed, n, i, p, nd['faction'], sy['tier'], pools[tag], 0,
                               pois=sy['pois']) is not None:
                    out['fire' + tag] += 1
    return out


MEET_KNOWN = (('a fresh slot', 0), ('ODA, MOREL and BRAKA met', (1 << 1) | (1 << 2) | (1 << 3)))


def meets_one(job):
    """(REGULUS-SPEC 23.18.7, AMENDED) THE MEETINGS on THE PATH, structurally -
    the path player's forward route home -> REGULUS (path_of), every POI of
    every path system arrived at (the gate a lane arrives through rolled with
    the gate's odds, 23.5.4), every station's board (24.9, capped as built):
    BEFORE, a meeting's ARRIVE waiting at a place (rrenc.poi_entry) and a
    meeting MISSION offered on a board; THE GUARANTEE (rrenc.pg_lane at each
    lane's arrival): its pilot, its kind, and whether it is FINDABLE - the
    encounter waiting at its POI (poi_entry with it) or the mission on its
    station's board. (gseed, bg_unlocked) -> dict"""
    import rrenc as E
    gseed, unl = job
    meta = dict(SH.meta_new(), bg_unlocked=1 | unl)
    g, blk, _ = SH.new_run(CLS, 0, gseed, meta)
    pool = P.run_pool(gseed, g, SH.run_known(meta, 0))
    path = path_of(g)
    to = G.hops(g, g['regulus'])
    out = dict(gseed=gseed, enc=0, msn=0, pg=None, card=0, found=False, pgd=blk[SH.run3_at('run_pguar')],
               places=0)
    pguar, pgsel = blk[SH.run3_at('run_pguar')], 0
    for k, n in enumerate(path[:-1]):
        sy = G.generate(G.node_context(g, n))
        rec = G.system_bytes(sy)
        nd = g['nodes'][n]
        thru = None
        if k:                                   # the gate arrived through
            thru = [i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_GATE
                    and G.gate_node(g, n, p['name']) == path[k - 1]][0]
            p0 = pguar
            pguar, pgsel = E.pg_lane(pguar, pgsel, gseed, n, to[n], pool, 0, rec, thru)
            if p0 != pguar and pguar & G.PG_USED and pgsel:
                out['pg'], out['card'] = 'board' if pguar & G.PG_BOARD else 'enc', pgsel & 7
                out['places'] = len(E.pg_places(pool[[c[0] for c in E.pg_cands(pool, 0)
                                                      if c[1] == pgsel & 7][0]], rec, thru, gseed, n))
        for i, p in enumerate(sy['pois']):
            pi = E.poi_entry(gseed, n, i, p, nd['faction'], sy['tier'], pool, 0, i == thru, pois=sy['pois'])
            if pi is not None and pool[pi].get('pilot'):
                out['enc'] += 1
            if E.poi_entry(gseed, n, i, p, nd['faction'], sy['tier'], pool, 0, i == thru, pois=sy['pois'],
                           pg=(pguar, pgsel, 0)) is not None and E.pg_entry((pguar, pgsel, 0), n, i, pool) \
                    is not None:
                out['found'] = True
        run = M.Run(g, gseed, pool, here=n, rec=bytearray(rec))
        dry = not SH.sys_stocks(SH.record_sold(rec, bytes(SH.STNREC_BYTES), n), n == g['home'])
        for poi in stations_of(sy):
            for o in run.board(n, poi, sy['pois'][poi].get('faction', 0), dry):
                if E.set_card(pool[o['hdr']]['set']):
                    out['msn'] += 1
            run.pguar, run.pgsel = pguar, pgsel
            if any(E.set_card(pool[o['hdr']]['set']) == pgsel & 7 for o in run.board(
                    n, poi, sy['pois'][poi].get('faction', 0), dry)) and pguar & G.PG_BOARD \
                    and pguar & G.PG_NODE == n:
                out['found'] = True
            run.pguar = run.pgsel = 0
    out['pguar'] = pguar
    return out


def report_meets_s(res, title):
    n = len(res)
    bef_e = sum(1 for r in res if r['enc'])
    bef = sum(1 for r in res if r['enc'] or r['msn'])
    pg_e = sum(1 for r in res if r['pg'] == 'enc')
    pg_b = sum(1 for r in res if r['pg'] == 'board')
    found = sum(1 for r in res if r['found'])
    cards = {}
    for r in res:
        if r['card']:
            nm = SH.PILOTS[r['card']]['name']
            cards[nm] = cards.get(nm, 0) + 1
    exp75 = sum((0.75 if r['pg'] == 'enc' else 0.75) for r in res if r['found']) / n
    print('MEETINGS ON THE PATH (%s, %d galaxies): BEFORE a meeting waits at a path place in %d (%.0f%%), one '
          'or a meeting mission offered on a path board in %d (%.0f%%); THE GUARANTEE an encounter at a random '
          'POI in %d, a mission on a station board in %d, none in %d; FINDABLE by a player who visits every POI '
          'and board in %d (%.0f%%) - one who takes each place with 75%% would find it in about %.0f%%; its '
          'pilot %s (places a pick from: mean %.1f) - D %s' % (
              title, n, bef_e, 100.0 * bef_e / n, bef, 100.0 * bef / n, pg_e, pg_b, n - pg_e - pg_b, found,
              100.0 * found / n, 100.0 * exp75, dict(sorted(cards.items())),
              sum(r['places'] for r in res) / max(1, pg_e + pg_b), sorted(set(r['pgd'] for r in res))))


# ---------------------------------------------------------------- selfcheck
def selfcheck():
    bad = []

    def chk(ok, what):
        print('  %s %s' % ('ok ' if ok else 'BAD', what))
        if not ok:
            bad.append(what)

    for gs in (1, 2, 3):
        c = Ctx(gs)
        p = c.path
        to = G.hops(c.g, c.g['regulus'])
        chk(p[0] == c.g['home'] and p[-1] == c.g['regulus'] and len(p) == to[c.g['home']] + 1
            and all(to[p[i + 1]] == to[p[i]] - 1 and p[i + 1] in c.g['nodes'][p[i]]['nb']
                    for i in range(len(p) - 1)),
            'galaxy %d: the path is forward, minimal in lanes, joined (%d lanes)' % (gs, len(p) - 1))
    # the pay rule is rrmsn's, and the offer carries it
    c = Ctx(4)
    rows = c.boards(c.path[1])
    def r_of(poi, row):
        x = M.in_hash(c.gseed, M.w_board(c.path[1], poi, row))
        return (M.in_hash(c.gseed, x) & 255) >> 5
    chk(rows and all(o['pay'] == M.pay(M.read_header(c.pool[o['hdr']]['raw'])['v0'],
                                       c.g['nodes'][c.path[1]]['tier'], r_of(o['poi'], r), o['back'])
                     for so, r, o in rows),
        'an offer\'s pay is rrmsn.pay(V0, the giver\'s tier, r, back) (%d offers)' % len(rows))
    # the cap keeps at most CAP, and every rule keeps the row-0s first where it says
    rows = [(s, r, (s, r)) for s in range(5) for r in range(3)]
    chk(all(len(cap_pick(rows, CAP, ru)) == CAP for ru in ('row', 'stn', 'mix')), 'cap_pick keeps CAP rows')
    chk([x[2] for x in cap_pick(rows, 4, 'row')] == [(0, 0), (1, 0), (2, 0), (3, 0)]
        and [x[2] for x in cap_pick(rows, 4, 'stn')] == [(0, 0), (0, 1), (0, 2), (1, 0)]
        and [x[2] for x in cap_pick(rows[:3], 4, 'row')] == [(0, 0), (0, 1), (0, 2)],
        'cap_pick: row-major, station-major, a 1-station system keeps its 3')
    # census is a pure function of the galaxy
    a, b = census_one(5), census_one(5)
    chk(a == b and a['systems'], 'census is deterministic')
    # the price ladder is rrship's
    st = dict(level=100)
    chk([SH.up_price(st, k) for k in range(1, SH.UP_GRADE_MAX + 1)] == list(SH.UP_PRICE)
        and SH.UP_GRADE_MAX == 5, 'the upgrade ladder is rrship.UP_PRICE at level 100 (12.7.5.3)')
    # the end state's arithmetic: a worth of exactly the basket buys all of it, a CR less does not
    tot = sum(SH.UP_PRICE[g - 1] for _, g in END_ORDER)
    chk(end_state(tot, 100)[0] == len(END_ORDER) and end_state(tot - 1, 100)[0] == len(END_ORDER) - 1
        and end_state(tot, 100)[1] == dict([(x, 5) for x in END_G5] + [(x, 3) for x in END_G3]
                                         + [(x, 2) for x in END_G2]), 'the END STATE basket (%d CR)' % tot)
    # one path run: the ledger CLOSES against the bank
    r = play_one((6, 1.0, 0, 1, 2))
    chk(r['err'] is None and r['end'] == 'regulus', 'a path run reaches REGULUS (%s %s)' % (r['end'], r['err']))
    if r['err'] is None:
        tot = sum(sum(sys_sums(L)[:3]) - L.get('fuel', 0) - L.get('fit', 0) for L in r['systems'])
        held = sum(L.get('trade_bought', 0) for L in r['systems']) - sum(L.get('trade_paid', 0)
                                                                         for L in r['systems'])
        chk(r['credits0'] + tot - held == r['credits'],
            'the ledger closes: %d + %d - %d (a stack in the hold) == %d' % (r['credits0'], tot, held, r['credits']))
        chk(all(L['cr_out'] - L['cr_in'] == sum(sys_sums(L)[:3]) - L.get('fuel', 0) - L.get('trade_bought', 0)
                + L.get('trade_paid', 0) - L.get('fit', 0) for L in r['systems']),
            'the ledger closes system by system')
    # the cap moves only boards: a capped run's boards hold at most CAP offers a system
    r2 = play_one((6, 1.0, 1, 1, 2))
    chk(r2['err'] is None and all(L.get('offers_seen', 0) <= CAP for L in r2['systems']),
        'cap 4 (24.9.4): no system shows more than 4 offers (%s)' % [L.get('offers_seen', 0) for L in r2['systems']])
    # (A.1) the attribution: items are booked where they are got
    a = [attr(L) for L in r2['systems']]
    chk(sum(x['pods'] + x['salvage'] for x in a) > 0 and all(x['salvage'] >= 0 for x in a),
        'items booked by source: pods + salvage %d CR' % sum(x['pods'] + x['salvage'] for x in a))
    # (A.1) red arm: the attribution with the hold valued at nothing books nothing
    class _Z(PathRun):
        def resale(self, hold=None):
            return 0
    pol = PathPolicy(1.0)
    rz = _Z(6, pol, _FM, pilot=P.PILOTS['person'], seed=7)
    rz.play()
    chk(sum(attr(L)['pods'] + attr(L)['salvage'] for L in rz.led) == 0,
        'RED ARM: the hold valued at nothing, no item is booked')
    # (round 3) the HONEST BUYING player: fights, pays no parley, outfits, two goods - the
    # ledger still closes (the outfit spend its own line)
    r3 = play_one((6, 1.0, 1, 1, 2, dict(honest=True, buy=True, goods=2, pilot='person-c')))
    if r3['err'] is None:
        tot = sum(sum(sys_sums(L)[:3]) - L.get('fuel', 0) - L.get('fit', 0) for L in r3['systems'])
        held = sum(L.get('trade_bought', 0) - L.get('trade_paid', 0) for L in r3['systems'])
        chk(r3['credits0'] + tot - held == r3['credits'] and sum(L.get('n_up', 0) for L in r3['systems'])
            and not sum(L.get('parley', 0) for L in r3['systems']),
            'round 3: the honest buying player closes its ledger, buys %d grades, pays no parley (%s)'
            % (sum(L.get('n_up', 0) for L in r3['systems']), r3['grades']))
    else:
        chk(False, 'round 3: the honest buying player ran (%s)' % r3['err'])
    # (round 3) the look-ahead reads the trade model: the run block's picture of a system
    # not yet arrived at (round 2's) differs from it - the red arm that made A.3's 84%
    rw = PathRun(6, PathPolicy(1.0), None, pilot=P.PILOTS['person'], seed=7)
    gt = SH.gal_trade(6)
    ok = all(sorted(rw.wants_at(j)) == sorted(gt['nodes'][j]['demands']) for j in rw.path[1:-1])
    red = sum(sorted(rw.wants_at_r2(j)) != sorted(gt['nodes'][j]['demands']) for j in rw.path[1:-1])
    chk(ok and red, 'wants_at is the trade model\'s demands; RED ARM: round 2\'s unstamped read differs '
        'at %d of %d path systems' % (red, len(rw.path) - 2))
    print('rrecon selfcheck: %s' % ('FAILED: %d' % len(bad) if bad else 'OK'))
    return not bad


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--selfcheck', action='store_true')
    sub = ap.add_subparsers(dest='cmd')
    a = sub.add_parser('census')
    a.add_argument('-n', type=int, default=1000)
    a.add_argument('--start', type=int, default=1)
    a.add_argument('-j', type=int, default=4)
    a.add_argument('--json')
    a = sub.add_parser('play')
    a.add_argument('-n', type=int, default=100)
    a.add_argument('--start', type=int, default=1)
    a.add_argument('--frac', type=float, default=1.0)
    a.add_argument('--nocap', action='store_true', help='the boards uncapped (before 24.9.4)')
    a.add_argument('--stacks', type=int, default=1, help='trade stacks (hold cells) carried')
    a.add_argument('--samples', type=int, default=4)
    a.add_argument('--honest', action='store_true', help='(round 3) fights every interception, pays no parley')
    a.add_argument('--bribe', action='store_true', help='(round 3) pays a parley it reads as lost (the ATLAS trader)')
    a.add_argument('--buy', action='store_true', help='(round 3) outfits as it goes, END_ORDER')
    a.add_argument('--goods', type=int, default=1, help='(round 3) different goods carried at once')
    a.add_argument('--cls', type=int, default=CLS, help='the class (0 WREN, 5 ATLAS)')
    a.add_argument('--pilot', default='person', help="the hands: 'person' (fires every lock), "
                   "'person-c' (round 3: missiles when they land, flares when one is inbound)")
    a.add_argument('--nomsn', action='store_true', help='(round 3) takes no mission')
    a.add_argument('--old-step', action='store_true', help='(round 3) the guest before 23.5.5.1: '
                   'a mission step uses up its place\'s encounter')
    a.add_argument('--nopg', action='store_true', help='(REGULUS-SPEC 23.18.7) no GUARANTEED MEETING: '
                   'the run before it')
    a.add_argument('-j', type=int, default=4)
    a.add_argument('--json')
    sub.add_parser('prices')
    a = sub.add_parser('slots')
    a.add_argument('-n', type=int, default=100)
    a.add_argument('-j', type=int, default=4)
    a = sub.add_parser('meets')
    a.add_argument('-n', type=int, default=100)
    a.add_argument('-j', type=int, default=4)
    a = sub.add_parser('report')
    a.add_argument('files', nargs='+')
    o = ap.parse_args(argv)
    if o.selfcheck:
        return 0 if selfcheck() else 1
    if o.cmd == 'census':
        seeds = range(o.start, o.start + o.n)
        import multiprocessing as mp
        P.enc_pack()
        with mp.get_context('fork').Pool(o.j) as pool:
            res = list(pool.imap(census_one, seeds, chunksize=4))
        report_census(res)
        if o.json:
            with open(o.json, 'w') as f:
                json.dump(dict(kind='census', res=res), f)
    elif o.cmd == 'play':
        seeds = range(o.start, o.start + o.n)
        P.enc_pack()
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        opt = dict(honest=o.honest, bribe=True if o.bribe else None, buy=o.buy, goods=o.goods, cls=o.cls,
                   pilot=o.pilot, nomsn=o.nomsn, old_step=o.old_step, nopg=o.nopg)
        jobs = [(s, o.frac, 0 if o.nocap else 1, o.stacks, o.samples, opt) for s in seeds]
        import multiprocessing as mp
        t0 = time.time()
        with mp.get_context('fork').Pool(o.j) as pool:
            res = []
            for k, r in enumerate(pool.imap_unordered(play_one, jobs), 1):
                res.append(r)
                if k % 10 == 0:
                    sys.stderr.write('  rrecon: %d/%d, %.0f s\n' % (k, len(jobs), time.time() - t0))
        fm = P.FightModel(False, o.samples, CACHE)
        for r in res:
            fm.table.update(r.pop('new', {}))
        fm.save()
        res.sort(key=lambda r: r['gseed'])
        title = '%s path player %d%%, %s, %d trade stack%s, %d good%s%s%s%s, %s' % (
            SH.CLASS_NAMES[o.cls], round(100 * o.frac), 'no cap' if o.nocap else 'cap 4 (24.9.4)', o.stacks,
            's' * (o.stacks > 1), o.goods, 's' * (o.goods > 1), ', honest' if o.honest else '',
            ', bribes' if o.bribe else '', ', buys' if o.buy else '', o.pilot) + (
            ', NO MISSIONS' if o.nomsn else '') + (', the old step rule' if o.old_step else '')
        report_play(res, title=title)
        report_afford(res, title=title)
        report_end(res, title=title)
        report_meets(res, title=title + (', NO GUARANTEE' if o.nopg else ''))
        report_rares(res, title=title)
        if o.json:
            with open(o.json, 'w') as f:
                json.dump(dict(kind='play', title=title, res=res), f)
    elif o.cmd == 'slots':
        import multiprocessing as mp
        P.enc_pack()
        with mp.get_context('fork').Pool(o.j) as pool:
            res = list(pool.imap(slots_one, range(1, o.n + 1)))
        S_ = {k: sum(r[k] for r in res) for k in res[0]}
        print('slots (%d galaxies, %d path systems): the mission region %d records; encounter records in '
              'the pool %.1f a run (%.1f were the missions to take no room); arrival hits %.2f a system, '
              'records fired %.2f (%.2f)' % (o.n, S_['sys'], res[0]['msn'], S_['enc'] / o.n, S_['enc0'] / o.n,
                                            S_['hits'] / S_['sys'], S_['fire'] / S_['sys'], S_['fire0'] / S_['sys']))
    elif o.cmd == 'meets':
        import multiprocessing as mp
        P.enc_pack()
        for title, unl in MEET_KNOWN:
            with mp.get_context('fork').Pool(o.j) as pool:
                res = list(pool.imap(meets_one, [(s, unl) for s in range(1, o.n + 1)]))
            report_meets_s(res, title)
    elif o.cmd == 'prices':
        report_prices()
        for t in (0, 2, 4, 7):
            print('level %d%%: %s' % (SH.STN_NUM['level'][t], costs_at(SH.STN_NUM['level'][t])))
        print('the END STATE basket (%s at 5, %s at 3, %s at 2): %d CR at level 100' % (
            ' '.join(END_G5), ' '.join(END_G3), ' '.join(END_G2), sum(SH.UP_PRICE[g - 1] for _, g in END_ORDER)))
    elif o.cmd == 'report':
        for fn in o.files:
            with open(fn) as f:
                d = json.load(f)
            if d['kind'] == 'census':
                report_census(d['res'])
            else:
                report_play(d['res'], title=d['title'])
                report_afford(d['res'], title=d['title'])
                report_end(d['res'], title=d['title'])
    else:
        ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
