#!/usr/bin/env python3
"""rrecon.py - REGULUS RUN'S CREDITS ECONOMY, MEASURED (docs/plans/REGULUS-CREDITS-PLAN.md).

A TESTING TOOL, never shipped, and a MEASUREMENT: it moves no balance
number. Two instruments over the game's own host models:

  census   the BOARDS a "path player" docks at, structurally: the cheapest
           forward path home -> REGULUS (path_of), every station of every
           system on it, its board as rrmsn.Run.board rolls it (rolled once
           a run, 24.9.1), every offer's PAY exactly (rrmsn.pay), the
           in-system offers and the cross-system ones whose step 1 lands
           on the path ahead (within the header's lane limit). What a
           player is OFFERED, many galaxies a second - and the cap-4 rules
           (cap_pick) compared on the same boards.
  play     THE PATH PLAYER, flown whole on rrplay's Run (the real stations,
           talks, fights, salvage, pods, markets): it docks at every
           station on the path, takes every in-system offer and every
           cross offer whose destination is on its path ahead, flies their
           steps, visits every POI (arrival events, sites), works every
           wreck and belt, and carries ONE STACK of a moderate good from a
           system that makes it to the next one that wants it. Every
           credit is LEDGERED by source (missions, encounters, trade,
           costs), per system; the ledger closes against the bank.
           `--frac 0.75` is the 75% player (each mission, POI, salvage and
           trade taken with that chance); `--cap 4` caps each system's
           boards to 4 posted offers (cap_pick's row-major rule).
           IMMORTAL by design (a measurement of income, not of survival):
           a death is COUNTED and the ship patched up; jump and sub fuel a
           station did not sell is bought at the base unit price, counted.
  prices   the OUTFIT ladder: upgrade grades, weapons by shop tier, at the
           station price levels (rrship.up_price, item_price's level)
  report   the tables of the plan from `play` / `census` JSON

    python3 tools/rrecon.py census [-n 1000] [--json F]
    python3 tools/rrecon.py play [-n 100] [--frac 1.0] [--cap 0] [-j 4] [--json F]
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
        for so, poi in enumerate(stations_of(sy)):
            run = M.Run(self.g, self.gseed, self.pool, here=i, rec=bytearray(rec))
            for o in run.board(i, poi, sy['pois'][poi].get('faction', 0), dry):
                o['poi'], o['scope'] = poi, run.header(o['hdr'])['scope']
                o['limit'] = run.header(o['hdr'])['limit']
                o['name'] = self.pool[o['hdr']].get('name', '?')
                out.append((so, o['row'], o))
        return out


def census_one(gseed, rules=('row', 'stn', 'mix')):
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
class PathPolicy(P.Human):
    """THE PATH PLAYER (the brief): the path, every station, every
    in-system offer and every cross offer that lands on the path ahead,
    every POI, every wreck and belt, one stack of a moderate good. `frac`
    the share of those taken (0.75: the 75% player, each choice drawn once
    on the run's stream). No outfitting: the bank is the measurement."""

    name = 'path'

    def __init__(self, frac=1.0, **kw):
        P.Human.__init__(self, mistakes=0.0, risk=0.4, outfit=False, max_msn=M.PLAYER_N, reach=9,
                         hunt=1.0, trade=True, docks=99, skim=False, land=False, flee=0.35,
                         fuel_margin=1, hands='person', **kw)
        self.frac = frac
        self._pick = {}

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
        plan = run.plan
        # sell everything but the plan's stack - and that where it is WANTED
        keep = {plan[0]} if plan and not (plan[0] in tr and tr[plan[0]]['role'] in (SH.R_D, SH.R_N)
                                         and tr[plan[0]]['bid']) else set()
        g0, s0 = run.earned['goods'], run.earned['sell']
        if plan and not keep and SH.hold_units(run.v['hold'], plan[0]):
            c0 = run.v['credits']
            dock.sell_goods(keep=set(i for i, n in run.v['hold'] if i and i != plan[0]))
            got = run.v['credits'] - c0
            run.led_add('trade_got', got)
            run.led_add('trade_paid', plan[1])
            run.led_add('trades', 1)
            g0 += got
            run.plan = None
        dock.sell_goods(keep=keep)
        run.led_add('enc_sell', run.earned['goods'] - g0 + run.earned['sell'] - s0)
        dock.refuel()
        dock.repair()
        dock.rearm()
        self.take_missions(run, dock)
        if run.plan is None:
            self.buy_plan(run, dock)
        dock.refuel()

    def buy_plan(self, run, dock):
        """ONE STACK of a moderate good MADE HERE (PRODUCES), when a system
        on the path ahead has a station that WANTS (DEMANDS or NEEDS) it -
        the market model's roles (rrship.sys_station's trade)"""
        tr = dock.goods()
        k = run.path.index(run.node)
        for it in MODERATE:
            m = tr.get(it)
            if not m or m['role'] != SH.R_P or not m['stock'] or not m['ask']:
                continue
            if not self.picks(run, ('t', run.node, it)):
                continue
            ahead = None
            for j in run.path[k + 1:-1]:
                if any(r == it for r in run.wants_at(j)):
                    ahead = j
                    break
            if ahead is None:
                continue
            q = min(SH.ITEMS[it]['stack'], m['stock'])
            c0 = run.v['credits']
            if dock.buy_goods(it, q):
                run.plan = (it, c0 - run.v['credits'], ahead)
                run.led_add('trade_bought', c0 - run.v['credits'])
                return

    def take_missions(self, run, dock):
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

    def __init__(self, gseed, policy, fm, cap=0, cap_rule='row', **kw):
        P.Run.__init__(self, gseed, CLS, policy, fm, **kw)
        self.path = path_of(self.g)
        self.plan = None
        self.cap, self.cap_rule = cap, cap_rule
        self.led = []
        self._caps = {}
        self.credits0 = self.v['credits']
        if cap:
            self._wrap_board()

    # -- the ledger
    def led_add(self, k, n):
        if self.led:
            self.led[-1][k] = self.led[-1].get(k, 0) + n

    def talk_apply(self, c, kind=None):
        gain = c['credits'] - self.v['credits']
        if gain:
            self.led_add({'offer': 'msn', 'step': 'msn', 'event': 'enc_talk', 'site': 'enc_talk',
                          'hail': 'enc_talk'}.get(kind, 'other_talk'), gain)
        P.Run.talk_apply(self, c, kind)

    def arrive(self, start=False):
        nd = self.g['nodes'][self.node]
        sy, _ = self.system(self.node)
        self.close_sys()                    # (the system flown out of: everything to the lane)
        if self.node != self.g['regulus']:
            self.led.append(dict(node=self.node, col=nd['col'], tier=nd['tier'],
                                 stations=len(stations_of(sy)), pois=len(sy['pois']),
                                 cr_in=self.v['credits'], sp0=dict(self.spent), er0=dict(self.earned)))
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
        L['cr_out'] = self.v['credits']
        del L['sp0'], L['er0']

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
        sy, rec = self.system(j)
        out = []
        blk = bytes(self.sync())
        for poi in stations_of(sy):
            st = SH.sys_station(rec, poi + 1, j, self.g['home'], self.stands(), run=blk)
            for it, m in (st.get('trade') or {}).items():
                if m['role'] in (SH.R_D, SH.R_N) and m['bid']:
                    out.append(it)
        return out

    # -- the cap
    def _wrap_board(self):
        run, orig = self, self.msn.board

        def board(node, poi, sfac, dry):
            got = orig(node, poi, sfac, dry)
            keep = run.cap_rows(node, dry)
            return [o for o in got if (poi, o['row']) in keep]
        self.msn.board = board

    def cap_rows(self, node, dry):
        """the (POI, row) a system's boards keep under the cap: every
        station's board as rolled (no log, nothing taken), cap_pick"""
        if node not in self._caps:
            sy, rec = self.system(node)
            rows = []
            for so, poi in enumerate(stations_of(sy)):
                m = M.Run(self.g, self.gseed, self.pool, here=node, rec=bytearray(rec))
                for o in m.board(node, poi, sy['pois'][poi].get('faction', 0), dry):
                    rows.append((so, o['row'], (poi, o['row'])))
            self._caps[node] = {x[2] for x in cap_pick(rows, self.cap, self.cap_rule)}
        return self._caps[node]


def play_one(job):
    gseed, frac, cap, rule, samples = job
    global _FM
    if _FM is None:
        _FM = P.FightModel(False, samples, CACHE)
    pol = PathPolicy(frac)
    r = PathRun(gseed, pol, _FM, cap=cap, cap_rule=rule, pilot=P.PILOTS['person'], seed=7)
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
            L.pop('sp0', None)
            L.pop('er0', None)
        sysl.append(L)
    return dict(gseed=gseed, frac=frac, cap=cap, rule=rule, end=r.end, err=err, path=r.path,
                hops=len(r.path) - 1, credits0=r.credits0, credits=r.v['credits'], systems=sysl,
                wall=round(time.time() - t0, 2), new=dict(_FM.new))


_FM = None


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
        g = [SH.up_price(st, k) for k in (1, 2, 3)]
        rows.append(dict(tier=t, level=lv[t], g1=g[0], g2=g[1], g3=g[2], to3=sum(g),
                         weapons=[(SH.WEAPONS[w]['name'], SH.WEAPONS[w]['value'] * lv[t] // 100)
                                  for w in SH.shop_weapons(t)]))
    return rows


IMPORTANT = (('DRIVE', 'TURN'), ('DRIVE', 'SPEED'), ('GUN', 'RATE'), ('GUN', 'POWER'), ('SHIELD', 'CAPACITY'))


def costs_at(level):
    """what the owner's milestones cost at a price level"""
    st = dict(level=level)
    g1 = SH.up_price(st, 1)
    to3 = sum(SH.up_price(st, k) for k in (1, 2, 3))
    n = len(IMPORTANT)
    mid = 1500 * level // 100                   # SERPENTINE / ARBALEST / STARLING, value 1500
    fee = max(SH.SWAP_MIN, 1500 * SH.SWAP_PCT // 100)
    return dict(all_g1=n * g1, all_g3=n * to3, weapon_g3=mid + fee + n * to3,
                weapon_rp3=mid + fee + 2 * to3)


# ---------------------------------------------------------------- report
def _q(xs):
    if not xs:
        return (0, 0)
    return (statistics.mean(xs), statistics.median(xs))


def report_play(res, out=sys.stdout, title=''):
    """per column and per jump: missions / encounters / trade / total, the
    shares, cumulative; and by station count"""
    w = out.write
    ok = [r for r in res if not r['err']]
    w('## %s  (%d galaxies, %d errors)\n\n' % (title, len(ok), len(res) - len(ok)))
    bycol = {}
    for r in ok:
        for L in r['systems']:
            bycol.setdefault(L['col'], []).append(sys_sums(L) + (L,))
    w('| col | systems | missions mean/med | encounters mean/med | trade mean/med | TOTAL mean/med | '
      'msn % | enc % | trade % | fuel spent | deaths/sys |\n|---|---|---|---|---|---|---|---|---|---|---|\n')
    for c in sorted(bycol):
        xs = bycol[c]
        ms, en, tr = [x[0] for x in xs], [x[1] for x in xs], [x[2] for x in xs]
        tot = [a + b + d for a, b, d in zip(ms, en, tr)]
        T = sum(ms) + sum(max(0, e) for e in en) + sum(max(0, t) for t in tr)
        w('| %d | %d | %.0f / %.0f | %.0f / %.0f | %.0f / %.0f | %.0f / %.0f | %.0f | %.0f | %.0f | %.0f | %.2f |\n'
          % ((c, len(xs)) + _q(ms) + _q(en) + _q(tr) + _q(tot) +
             (100 * sum(ms) / T if T else 0, 100 * sum(max(0, e) for e in en) / T if T else 0,
              100 * sum(max(0, t) for t in tr) / T if T else 0,
              statistics.mean(x[3] for x in xs), statistics.mean(x[4].get('deaths', 0) for x in xs))))
    # by jump: system k of the path (k = 0 home); cumulative earned BEFORE jump k
    w('\n| jump k | cum. missions | cum. encounters | cum. trade | cum. TOTAL mean / median | bank on arrival mean / median |\n'
      '|---|---|---|---|---|---|\n')
    for k in range(1, 11):
        cm, ce, ct, tt, bank = [], [], [], [], []
        for r in ok:
            if len(r['systems']) < k:
                continue
            s = [sys_sums(L) for L in r['systems'][:k]]
            cm.append(sum(x[0] for x in s))
            ce.append(sum(x[1] for x in s))
            ct.append(sum(x[2] for x in s))
            tt.append(cm[-1] + ce[-1] + ct[-1])
            bank.append(r['systems'][k - 1]['cr_out'])
        if len(tt) < max(3, len(ok) // 4):
            break
        w('| %d (n=%d) | %.0f | %.0f | %.0f | %.0f / %.0f | %.0f / %.0f |\n'
          % ((k, len(tt), statistics.mean(cm), statistics.mean(ce), statistics.mean(ct)) + _q(tt) + _q(bank)))
    # by station count
    w('\n| stations | systems | missions mean/med | encounters mean | trade mean | TOTAL mean |\n|---|---|---|---|---|---|\n')
    bys = {}
    for r in ok:
        for L in r['systems']:
            bys.setdefault(min(4, L['stations']), []).append(sys_sums(L))
    for s in sorted(bys):
        xs = bys[s]
        w('| %s | %d | %.0f / %.0f | %.0f | %.0f | %.0f |\n' % (
            '4+' if s == 4 else s, len(xs), *_q([x[0] for x in xs]), statistics.mean(x[1] for x in xs),
            statistics.mean(x[2] for x in xs), statistics.mean(x[0] + x[1] + x[2] for x in xs)))
    tk = sum(L.get('msn_taken', 0) for r in ok for L in r['systems'])
    dn = sum(L.get('msn_done', 0) for r in ok for L in r['systems'])
    lf = sum(L.get('log_full', 0) for r in ok for L in r['systems'])
    tr = sum(L.get('trades', 0) for r in ok for L in r['systems'])
    dt = sum(L.get('deaths', 0) for r in ok for L in r['systems'])
    w('\nmissions taken %d, DONE %d (%.0f%%), refused LOG FULL %d; trades %d (%.1f a run); deaths %d '
      '(%.2f a run); ends %s\n\n' % (tk, dn, 100.0 * dn / tk if tk else 0, lf, tr, tr / max(1, len(ok)),
                                     dt, dt / max(1, len(ok)),
                                     {e: sum(1 for r in ok if r['end'] == e) for e in set(r['end'] for r in ok)}))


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
    w('| tier | level % | grade 1 | grade 2 | grade 3 | 0 -> 3 | 5 x (0 -> 3) | shop weapons (price at level) |\n'
      '|---|---|---|---|---|---|---|---|\n')
    for r in price_table():
        w('| %d | %d | %d | %d | %d | %d | %d | %s |\n' % (r['tier'], r['level'], r['g1'], r['g2'], r['g3'],
                                                        r['to3'], 5 * r['to3'],
                                                        ', '.join('%s %d' % x for x in r['weapons'])))
    w('\n')


def afford(res, level_of_jump=None):
    """the first jump k at which the bank (no outfitting) covers each
    milestone, at the price level of the system it is in - per galaxy ->
    {milestone: [k or None]}"""
    out = {}
    for r in res:
        if r['err']:
            continue
        for ms in ('all_g1', 'all_g3', 'weapon_rp3', 'weapon_g3'):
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
    chk([SH.up_price(st, k) for k in (1, 2, 3)] == [200, 600, 1000] and SH.UP_GRADE_MAX == 3,
        'the upgrade ladder is 200 / 600 / 1000 at level 100 (UP_VALUE x (2g - 1))')
    # one path run: the ledger CLOSES against the bank
    r = play_one((6, 1.0, 0, 'row', 2))
    chk(r['err'] is None and r['end'] == 'regulus', 'a path run reaches REGULUS (%s %s)' % (r['end'], r['err']))
    if r['err'] is None:
        tot = sum(sum(sys_sums(L)[:3]) - L.get('fuel', 0) for L in r['systems'])
        held = sum(L.get('trade_bought', 0) for L in r['systems']) - sum(L.get('trade_paid', 0)
                                                                         for L in r['systems'])
        chk(r['credits0'] + tot - held == r['credits'],
            'the ledger closes: %d + %d - %d (a stack in the hold) == %d' % (r['credits0'], tot, held, r['credits']))
        chk(all(L['cr_out'] - L['cr_in'] == sum(sys_sums(L)[:3]) - L.get('fuel', 0) - L.get('trade_bought', 0)
                + L.get('trade_paid', 0) for L in r['systems']),
            'the ledger closes system by system')
    # the cap moves only boards: a capped run's boards hold at most CAP offers a system
    r2 = play_one((6, 1.0, CAP, 'row', 2))
    chk(r2['err'] is None and all(L.get('offers_seen', 0) <= CAP for L in r2['systems']),
        'cap 4: no system shows more than 4 offers (%s)' % [L.get('offers_seen', 0) for L in r2['systems']])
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
    a.add_argument('--cap', type=int, default=0)
    a.add_argument('--rule', default='row')
    a.add_argument('--samples', type=int, default=4)
    a.add_argument('-j', type=int, default=4)
    a.add_argument('--json')
    sub.add_parser('prices')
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
        jobs = [(s, o.frac, o.cap, o.rule, o.samples) for s in seeds]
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
        title = 'path player %d%%%s' % (round(100 * o.frac), ', cap %d (%s)' % (o.cap, o.rule) if o.cap else '')
        report_play(res, title=title)
        report_afford(res, title=title)
        if o.json:
            with open(o.json, 'w') as f:
                json.dump(dict(kind='play', title=title, res=res), f)
    elif o.cmd == 'prices':
        report_prices()
        for t in (0, 2, 4, 7):
            print('level %d%%: %s' % (SH.STN_NUM['level'][t], costs_at(SH.STN_NUM['level'][t])))
    elif o.cmd == 'report':
        for fn in o.files:
            with open(fn) as f:
                d = json.load(f)
            if d['kind'] == 'census':
                report_census(d['res'])
            else:
                report_play(d['res'], title=d['title'])
                report_afford(d['res'], title=d['title'])
    else:
        ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
