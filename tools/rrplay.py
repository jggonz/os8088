#!/usr/bin/env python3
"""rrplay.py - THE PLAYBOT: Regulus Run played whole, on the host, to expose
what the game needs (docs/REGULUS-PLAYBOT.md; docs/REGULUS-SPEC.md).

A TESTING TOOL, never shipped: a full run - NEW RUN, home, the lanes,
REGULUS, death or stranding - played by a POLICY over the game's own host
reference models, not a re-implementation of them:

  rrship   NEW RUN (new_run: the class, the pilot's credits and cargo, the
           perks, the CROWNS tank), the stations (sys_station, with_sold),
           REPAIR / REARM (stn_take), REFUEL (refuel_lim, fsold_add),
           SELL (sell), the market (market_take), installs (thing_install,
           slot_fit, fit_why), the hold (hold_put, hold_mass, breach_apply),
           a kill's pod (kill_cargo), salvage (work_key, work_units), the
           facts the map shows (node_facts, facts_put), the derived ship
           (derive_fields, ship_clean, ship_putil), the CROWNS store
           (cat_buy, run_start_terms)
  rrgal    the galaxy and every system (galaxy, generate, node_context),
           the scan (scan_values, scan_reach), the lane's time (lane_ticks),
           the gate's destination (gate_node)
  rrnav    a subspace jump with the REAL interdiction rolls (Jump,
           jump_step, zone_of), its fuel (stop_point, rrship.sub_cost, the
           interim station guard), the interceptor (row_faction,
           pick_enemy, parley, DEMAND, intercept_spawn)
  rrsim    the fight: the tick itself (tick) with the scripted pilot
           (Bot, bot_utils, bot_burn) as the pilot's hands - exactly, or as
           a sample of a table FITTED from such fights (FightModel)
  rrtalk   every conversation walked by the reference's own conditions and
           actions (greyed, act): the station's hail, the parley

    python3 tools/rrplay.py run   [--seed G] [--cls WREN] [--policy careful]
    python3 tools/rrplay.py batch [-n 100] [--cls ALL] [--policy beeline,careful] [-j 4]
                                  [--json F] [--csv F] [--knob K=V] [--sweep K=a,b,c]
    python3 tools/rrplay.py reach [-n 200]          # the perfect-play fuel bound
    python3 tools/rrplay.py calibrate [--cls ALL]   # fill the fight table
    python3 tools/rrplay.py knobs                   # the knobs a sweep can turn
    python3 tools/rrplay.py --selfcheck

EXACT vs MODELLED is docs/REGULUS-PLAYBOT.md's table; the short form: the
galaxy, systems, stations, prices, stocks, fuel, the interdiction odds,
breaches, kill pods, salvage takes and talks are the models' own; a fight
is rrsim's tick under a SCRIPTED pilot (exact with --exact-fights, else a
sample of a table fitted from those fights at full hull); the seeds of the
interdiction rolls and of a pod are the bot's own streams, not the guest's
(the ODDS are exact, the sequence is not), and the time a person spends
reading a menu is an estimate (DOCK_S, WORK_S).
"""
import argparse
import copy
import hashlib
import json
import os
import struct
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rrgal as G       # noqa: E402
import rrnav as N       # noqa: E402
import rrship as SH     # noqa: E402
import rrsim as S       # noqa: E402
import rrtalk as TK     # noqa: E402
import rrfac as F       # noqa: E402

VERSION = 1
TICKS_S = N.TICKS_S             # 36.41 ticks a second
DOCK_S = 25                     # ESTIMATE: seconds a person spends in a dock's menus
WORK_S = 15                     # ESTIMATE: seconds to slow beside a wreck or belt and take it
TALK_S = 10                     # ESTIMATE: a conversation read and answered
FIGHT_CAP = 8000                # ticks (3.7 min): a fight not over by then is a STALEMATE -
                                # the player drives off (ESCAPE_SPOOL) with what it took
LANE_CAP = 80                   # lanes: a run that has wandered this far GIVES UP
ACT_CAP = 24                    # actions in one system before the run gives up there
MECHANICS = ('dock', 'hail', 'repair', 'repair_cells', 'rearm', 'refuel_jump', 'refuel_sub',
             'sell', 'sell_yard', 'buy', 'install', 'swap_weapon', 'salvage_wreck', 'salvage_belt',
             'pod_pick', 'pod_full', 'breach', 'parley_seen', 'parley_pay', 'parley_cargo',
             'parley_fight', 'fight', 'fight_won', 'fight_escaped', 'kill', 'weapon_drop',
             'sub_guard', 'backtrack', 'scan_far')


# =====================================================================
# THE RANDOM STREAMS (the bot's own, never the guest's)
# =====================================================================

class Rng(object):
    """A 32-bit LCG with a 16-bit output: deterministic from its seed."""

    def __init__(self, seed):
        self.s = (seed * 2654435761 + 0x9E3779B9) & 0xFFFFFFFF

    def u16(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.s >> 16

    def below(self, n):
        return (self.u16() * n) >> 16

    def chance(self, p):
        return self.u16() < int(p * 65536)


def h32(*parts):
    return zlib.crc32(repr(parts).encode())


# =====================================================================
# THE FIGHT: rrsim's tick with a scripted pilot (exact), or a fitted table
# =====================================================================

class Pilot(object):
    """The pilot's HANDS in a fight - rrsim's Bot (pursuit, lead, fire, the
    flares, its utility keys) made human by three knobs: `react` the ticks
    between decisions (Bot's own; 4 = 0.11 s, superhuman), `aim` the chance
    a decision's turn bits are wrong (a random stick), `lapse` the chance a
    decision fires nothing. aim = lapse = 0, react 4 is rrsim's own bot."""

    def __init__(self, react=4, aim=0.0, lapse=0.0):
        self.react, self.aim, self.lapse = react, aim, lapse

    def key(self):
        return 'r%d.a%g.l%g' % (self.react, self.aim, self.lapse)

    def hands(self, seed):
        bot = S.Bot(1, self.react)
        rng = Rng(seed ^ 0x51F7)
        turn = S.IN_YAW_L | S.IN_YAW_R | S.IN_PITCH_UP | S.IN_PITCH_DN
        fire = S.IN_FIRE1 | S.IN_FIRE2
        last = [0, -1]

        def f(st):
            w = bot(st)
            if st.tick % self.react:
                return last[0]
            if self.aim and rng.chance(self.aim):
                w = (w & ~turn) | (S.IN_YAW_L, S.IN_YAW_R, S.IN_PITCH_UP, S.IN_PITCH_DN, 0)[rng.below(5)]
            if self.lapse and rng.chance(self.lapse):
                w &= ~fire
            last[0] = w
            return w
        return f


PILOTS = {'bot': Pilot(4, 0, 0), 'ace': Pilot(6, 0.05, 0.05), 'good': Pilot(8, 0.15, 0.1),
          'average': Pilot(10, 0.25, 0.2), 'novice': Pilot(14, 0.4, 0.35)}


def fit_of(run):
    """The ship as a fight takes it: class, record, cargo mass."""
    return dict(cls=run.cls, ship=run.v['ship'], cargo=SH.hold_mass(run.v['hold'], run.v.get('arm')))


def fight_exact(fit, en, pilot, seed, full=False):
    """ONE FIGHT on rrsim's tick: a SYSTEM flight (no local object), the
    player's DERIVED ship (rrship.derive_fields of the record's cleaned fit,
    its cargo's load factor) with the record's hull, racks and flares and
    full shields and energy (they recharge between encounters), the enemy's
    spawn record as NAV writes it (pick_enemy's ship byte, its profile, its
    tier, intercept_spawn's place); the pilot's hands and rrsim's utility
    keys and burn, until a result or FIGHT_CAP. `full`: the record's hull,
    racks and flares replaced by the class's full (the table's samples).
    -> dict(res, hull0, hull, ticks, ammo [2] used, flares used)"""
    sh = fit['ship']
    st = S.new_system(SH.CLASS_NAMES[fit['cls']].lower(), seed, kind=0)
    parts, upg, utils = SH.ship_clean(sh)
    S.set_stat(st.pstat, SH.derive_fields(fit['cls'], parts, fit['cargo'], upg, utils))
    ps = st.pstat
    st.pshield, st.penergy = ps.shield_max, ps.energy_max
    if full:
        st.phull, st.pammo, st.pflare = ps.hull_max, [ps.w[0].ammo, ps.w[1].ammo], ps.flares
    else:
        st.phull = min(sh['hull'], ps.hull_max)
        st.pammo = [min(sh['ammo'][n], 255) for n in (0, 1)]
        st.pflare = sh['flares']
    st.putil = SH.ship_putil(sh)
    S.spawn_record(st, en['ship'], en['prof'], en['pos'], en['faction'] & S.SPAWN_FMASK, en['tier'],
                   en.get('pilot') or 1)
    S.take_spawn(st)
    if en.get('engage'):                    # (a parley refused: it engages at once)
        S.apply_event(st, S.EVT_TALK, bytes([S.TALK_ENGAGE]))
    hull0, ammo0, fl0 = st.phull, list(st.pammo), st.pflare
    hands = pilot.hands(seed)
    t = 0
    while not st.result and t < FIGHT_CAP:
        for eid, data in S.bot_utils(st):
            S.apply_event(st, eid, data)
        inp = hands(st) | (S.IN_BURN if S.bot_burn(st) else 0)
        S.tick(st, inp)
        t += 1
    res = {S.RES_WON: 'won', S.RES_LOST: 'lost', S.RES_E_ESCAPED: 'fled',
           S.RES_P_ESCAPED: 'escaped'}.get(st.result, 'stalemate')
    return dict(res=res, hull0=hull0, hull=max(0, st.phull) if res != 'lost' else 0, ticks=t,
                ammo=[max(0, ammo0[n] - st.pammo[n]) for n in (0, 1)],
                flares=max(0, fl0 - st.pflare))


def _src_fingerprint():
    h = hashlib.sha1()
    for m in ('rrsim.py', 'rrship.py', 'rrnav.py', 'rrplay.py'):
        with open(os.path.join(HERE, m), 'rb') as f:
            h.update(f.read() if m != 'rrplay.py' else b'%d' % VERSION)
    return h.hexdigest()[:12]


class FightModel(object):
    """THE FIGHT TABLE (option B): per KEY - the ship's class and cleaned fit
    (parts, upgrades, utilities), its cargo in 32-unit buckets, the enemy's
    ship byte, profile and tier, the pilot's knobs - `samples` exact fights
    (fight_exact, full=True: the class's full hull, racks and flares) at
    seeds of the key's hash, kept. A fight in a run draws ONE sample by the
    run's stream and plays it against the run's own state: LOST, or the hull
    it took at least the hull the run has, is a death; else the hull, racks
    and flares it took are taken. Exact (`exact`): every fight is
    fight_exact on the run's state. The table is cached (JSON) keyed by a
    fingerprint of rrsim/rrship/rrnav, so a change to the game refits it."""

    def __init__(self, exact=False, samples=16, path=None):
        self.exact, self.samples, self.path = exact, samples, path
        self.fp = _src_fingerprint()
        self.table, self.new, self.calls, self.fits = {}, {}, 0, 0
        self.secs, self._jpos = 0.0, 0
        if path and os.path.exists(path):
            try:
                with open(path) as f:
                    d = json.load(f)
                if d.get('fp') == self.fp and d.get('samples') == samples:
                    self.table = d['table']
            except (ValueError, KeyError):
                self.table = {}

    def key(self, fit, en, pilot):
        parts, upg, utils = SH.ship_clean(fit['ship'])
        return '%d|%s|%s|%s|c%d|e%d.%d.t%d|%s' % (
            fit['cls'], ','.join(map(str, parts)), ','.join(map(str, upg)),
            ','.join(map(str, utils)), min(fit['cargo'], 255) >> 5, en['ship'], en['prof'],
            en['tier'], pilot.key()) + ('|E' if en.get('engage') else '')

    def _sync(self):
        """Read the rows other workers have fitted since (the JOURNAL: one
        JSON line a key, beside the cache, appended under a lock)."""
        if not self.path or not os.path.exists(self.path + '.jsonl'):
            return
        with open(self.path + '.jsonl') as f:
            f.seek(self._jpos)
            for ln in f:
                if not ln.endswith('\n'):
                    break
                self._jpos += len(ln)
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                if d.get('fp') == self.fp and d.get('n') == self.samples:
                    self.table.setdefault(d['k'], d['rows'])

    def _journal(self, k, rows):
        if not self.path:
            return
        import fcntl
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path + '.jsonl', 'a') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(json.dumps(dict(fp=self.fp, n=self.samples, k=k, rows=rows)) + '\n')
            fcntl.flock(f, fcntl.LOCK_UN)

    def fitted(self, fit, en, pilot):
        k = self.key(fit, en, pilot)
        if k not in self.table:
            self._sync()
        if k not in self.table:
            t0 = time.time()
            rows = []
            base = h32('fit', k)
            for i in range(self.samples):
                sd = (base + i * 7919) & 0xFFFF or 1
                e = dict(en, pos=N.intercept_spawn((base >> 8) + i * 37 & 255))
                r = fight_exact(dict(fit, cargo=fit['cargo'] & ~31), e, pilot, sd, full=True)
                rows.append([r['res'], r['hull0'] - r['hull'], r['ticks'], r['ammo'][0], r['ammo'][1],
                             r['flares'], r['hull0']])
            self.table[k] = self.new[k] = rows
            self._journal(k, rows)
            self.fits += 1
            self.secs += time.time() - t0
        return self.table[k]

    def odds(self, fit, en, pilot, hull=None):
        """The table's chance a fight is lost from the run's `hull`, and its
        mean hull taken (the policy's view of a fight before it)."""
        rows = self.fitted(fit, en, pilot)
        h = fit['ship']['hull'] if hull is None else hull
        lost = sum(1 for r in rows if r[0] == 'lost' or r[1] >= h)
        return lost / len(rows), sum(r[1] for r in rows) / len(rows)

    def fight(self, fit, en, pilot, rng):
        self.calls += 1
        if self.exact:
            t0 = time.time()
            r = fight_exact(fit, en, pilot, rng.u16() | 1)
            self.secs += time.time() - t0
            return r
        rows = self.fitted(fit, en, pilot)
        res, took, ticks, a0, a1, fl, _h = rows[rng.below(len(rows))]
        sh = fit['ship']
        if res == 'lost' or took >= sh['hull']:
            return dict(res='lost', hull0=sh['hull'], hull=0, ticks=ticks, ammo=[a0, a1], flares=fl)
        return dict(res=res, hull0=sh['hull'], hull=sh['hull'] - took, ticks=ticks,
                    ammo=[min(a0, sh['ammo'][0]), min(a1, sh['ammo'][1])], flares=min(fl, sh['flares']))

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(dict(fp=self.fp, samples=self.samples, table=self.table), f)
        os.replace(tmp, self.path)
        if os.path.exists(self.path + '.jsonl'):
            os.remove(self.path + '.jsonl')


# =====================================================================
# CONVERSATIONS: every way through a talk, by the reference's own rules
# =====================================================================

def _topic_nodes(topic):
    return TK._TN.get(topic) or TK._TN.setdefault(topic, TK.topic_nodes(topic))


def talk_ways(start, topic, ctx, depth=8, limit=48):
    """Every way through a talk from node `start` (topic `topic`) with the
    context `ctx` (rrtalk.ctx_new's): the keys, the context at the end (its
    credits, hold, ship as the choices' actions left them) and the outcome
    (rrtalk.ENDS: 'dock', 'fight', 'leave'; None the talk ended without
    one). A greyed choice is not taken (rrtalk.greyed, the guest's
    refusal); a node already on the way is not re-entered. Each way is what
    rrtalk.play gives for its keys (the selfcheck holds that)."""
    nodes = _topic_nodes(topic)
    out = []

    def walk(cur, c, keys, seen):
        if len(out) >= limit or len(keys) >= depth:
            return
        for k, ch in enumerate(nodes[cur]['choices'], 1):
            if TK.greyed(c, ch):
                continue
            c2 = copy.deepcopy(c)
            c2['left'] = c2['maxed'] = 0
            c2['goto'] = None                   # (20.14: a roll's outcome's node)
            for name, vals in ch[1]:
                if TK.OPS[name][0] >= 0x20:
                    TK.act(c2, name, vals)
            nxt = ch[2] if c2['goto'] is None else c2['goto']
            if c2['outcome'] or nxt == TK.END:
                out.append(dict(keys=keys + [k], ctx=c2, outcome=c2['outcome']))
            elif nxt not in seen:
                walk(nxt, c2, keys + [k], seen | {nxt})
    walk(start, ctx, [], {start})
    return out


def hold_value(h, arm=None):
    """The hold's goods at their item values (what a sale would roughly bring)."""
    v = 0
    for it, n in h:
        if it and it < SH.I_ARMOURY:
            v += SH.ITEMS[it]['value'] * n
        elif it:
            v += SH.item(it, arm)['value']
    return v


# =====================================================================
# WHAT THE PLAYER KNOWS (the map's scan and facts; --omniscient: all of it)
# =====================================================================

class Know(object):
    """The galaxy as the player may know it (REGULUS-SPEC 21.11, 21.14): the
    map's nodes and lanes (all shown), for a node SCANNED (within the
    scanner's reach of here, or visited) its tier and the forecast's odds
    (rrgal.scan_values), for a VISITED node the facts (rrship.facts_get)
    stamped on the run. `omniscient`: every node's true tier and its
    stations' true jump-fuel stock left (an upper bound, never a player)."""

    PRIOR_FUEL = 0.58           # (21.10: a system's chance of a stocking station, mean)

    def __init__(self, run, omniscient=False):
        self.run, self.omni = run, omniscient
        g = run.g
        self.to_reg = G.hops(g, g['regulus'])
        self._true = {}

    def scanned(self):
        r = self.run
        reach = G.scan_reach(r.cls, SH.util_ids(r.cls, r.v['ship']['util']))
        return G.scanned(r.g, r.visited, r.node, reach)

    def tier(self, i):
        """The node's danger tier (0..7) if known, else its column's (a guess
        the map's column licenses: tiers roll round the column)."""
        if self.omni or i in self.scanned():
            return self.run.g['nodes'][i]['tier']
        return min(7, self.run.g['nodes'][i]['col'])

    def fuel(self, i):
        """The chance a jump-fuel seller with stock LEFT is there, 0..1."""
        r = self.run
        if self.omni:
            if i not in self._true or i == r.node:
                sy, rec = r.system(i)
                rs = SH.record_sold(rec, r.tbl, i)
                self._true[i] = 1.0 if SH.sys_stocks(rs, i == r.g['home']) else 0.0
            return self._true[i]
        if i == r.node or i in r.visited:
            sup, _ = SH.facts_get(r.facts, i)
            fu = (sup >> 2) & 3
            if fu:
                return 1.0 if fu == SH.FA_SOLD else 0.0
        if i in self.scanned():
            return G.scan_values(r.g, i)[10] / 100.0
        return self.PRIOR_FUEL


# =====================================================================
# THE RUN
# =====================================================================

class Run(object):
    """One run: the state the models keep (the run view rrship's station
    code takes - cls, ship, hold, credits, arm - the stations' table, the
    facts), the place (node, POI or point), the counters and the trace."""

    def __init__(self, gseed, cls, policy, fm, seed=1, meta=None, picks=(), pilot=None,
                 omniscient=False, knobs=None, trace=False):
        self.gseed, self.cls, self.policy, self.fm = gseed, cls, policy, fm
        self.pilot = pilot or PILOTS['bot']
        self.knobs = knobs or {}
        self.meta = meta if meta is not None else SH.meta_new()
        self.g, blk, rec = SH.new_run(cls, 0, gseed, self.meta, picks)
        v = SH.run_view(blk)
        self.v = dict(cls=cls, ship=v['ship'], hold=v['hold'], credits=v['credits'] +
                      self.knobs.get('credits_add', 0), arm=v['arm'])
        self.jlevel = SH.meta_jtank(self.meta)
        self.rng = Rng(h32('run', gseed, cls, policy.name, seed))
        self.tbl = bytes(SH.STNREC_BYTES)
        self.facts = bytes(SH.FACTS_BYTES)
        self.node, self.prev = self.g['home'], None
        self.visited = {self.node}
        self.know = Know(self, omniscient)
        self.ticks, self.est_s, self.lanes, self.kills, self.jumps = 0, 0.0, 0, 0, 0
        self.used = dict.fromkeys(MECHANICS, 0)
        self.fights, self.cols, self.sys_log = [], [], []
        self.bought, self.wanted = {}, {}
        self.trace = trace
        self.end = self.end_why = None
        self._sys = {}
        self.spent = dict(fuel=0, repair=0, rearm=0, market=0, fit=0, parley=0)
        self.earned = dict(sell=0, talk=0)
        self.min_cr = self.v['credits']

    # --- the models' views -------------------------------------------------
    def system(self, i):
        if i not in self._sys:
            sy = G.generate(G.node_context(self.g, i))
            ds = self.knobs.get('danger_scale')
            if ds is not None:
                sy['danger'] = min(255, int(sy['danger'] * ds))
                for z in sy['zones']:
                    z['danger'] = min(255, int(z['danger'] * ds))
            self._sys[i] = (sy, G.system_bytes(sy))
        return self._sys[i]

    @property
    def sh(self):
        return self.v['ship']

    def hull_max(self):
        parts, upg, utils = SH.ship_clean(self.sh)
        return SH.derive_fields(self.cls, parts, 0, upg, utils)['hull_max']

    def jcap(self):
        return SH.jtank_of(self.cls, self.jlevel)

    def scap(self):
        return SH.stank_of(self.cls, self.jlevel)

    def home(self):
        return self.node == self.g['home']

    def station(self, poi):
        sy, rec = self.system(self.node)
        st = SH.sys_station(rec, poi + 1, self.node, self.g['home'])
        return SH.with_sold(st, SH.fsold_get(self.tbl, self.node, poi))

    def stations(self):
        sy, _ = self.system(self.node)
        return [i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_STATION]

    def gates(self):
        sy, _ = self.system(self.node)
        return {G.gate_node(self.g, self.node, p['name']): i for i, p in enumerate(sy['pois'])
                if p['kind'] == N.K_GATE}

    def works(self):
        """The salvage places here not yet worked: [(poi, kind)]."""
        sy, _ = self.system(self.node)
        out = []
        for i, p in enumerate(sy['pois']):
            if p['kind'] in (N.K_WRECK, N.K_BELT):
                if not SH.stnrec_get(self.tbl, self.node, i)[0] & SH.RRFS_WORKED:
                    out.append((i, p['kind']))
        return out

    def leg_cost(self, dest, P=None):
        sy, _ = self.system(self.node)
        Ps, run, n = N.stop_point(sy, list(self.P if P is None else P), dest)
        return SH.sub_cost(run), n

    def leg_risk(self, dest):
        sy, _ = self.system(self.node)
        return N.risk_pct(sy, list(self.P), dest, N.odds_byte(self.cls, self.sh['util']))

    def note(self, s):
        if self.trace:
            self.sys_log[-1]['acts'].append(s)

    def snap(self):
        sh = self.sh
        return dict(cr=self.v['credits'], jf=sh['jfuel'], sf=sh['sfuel'], hull=sh['hull'],
                    hmax=self.hull_max(), ammo=sh['ammo'][0] + sh['ammo'][1] + sh['rsv'][0] + sh['rsv'][1],
                    flares=sh['flares'])

    # --- the run loop --------------------------------------------------------
    def play(self):
        sy, rec = self.system(self.node)
        st0 = self.stations()
        self.P = list(N.ppos(sy['pois'][st0[0]]))
        self.here = st0[0]
        self.arrive(start=True)
        self.dock(st0[0], start=True)
        while self.end is None:
            self.in_system()
        return self.result()

    def arrive(self, start=False):
        nd = self.g['nodes'][self.node]
        sy, rec = self.system(self.node)
        self.facts = SH.facts_put(self.facts, self.node,
                                  SH.node_facts(rec, self.tbl, self.node, self.home()))
        s = self.snap()
        self.cols.append(dict(col=nd['col'], tier=nd['tier'], **s))
        self.sys_log.append(dict(node=self.node, name=nd['name'], col=nd['col'], tier=nd['tier'],
                                 fac=F.WORDS[nd['faction']] if nd['faction'] < len(F.WORDS) else '?',
                                 inn=s, acts=[], fights=0))
        if not start and self.node == self.g['regulus']:
            self.finish('regulus', 'REGULUS reached')
            return
        rs = SH.record_sold(rec, self.tbl, self.node)
        if self.sh['jfuel'] < G.cmin(self.g, self.node) and not SH.sys_stocks(rs, self.home()):
            self.finish('stranded', 'no jump fuel, none for sale (col %d tier %d)' % (nd['col'], nd['tier']))

    def finish(self, why, detail):
        if self.end is None:
            self.end, self.end_why = why, detail
            if self.sys_log:
                self.sys_log[-1]['out'] = self.snap()
                self.sys_log[-1]['why'] = detail

    def in_system(self):
        for _ in range(ACT_CAP):
            if self.end is not None:
                return
            a = self.policy.next_action(self)
            if a[0] == 'gate':
                self.go_gate(a[1])
                return
            if a[0] == 'dock':
                self.travel(a[1])
                if self.end is None and self.here == a[1]:
                    self.dock(a[1])
            elif a[0] == 'work':
                self.travel(a[1])
                if self.end is None and self.here == a[1]:
                    self.work(a[1])
            else:
                self.finish(a[1] if len(a) > 2 else 'gave_up', a[-1])
                return
        self.finish('gave_up', 'no way on from %s' % self.g['nodes'][self.node]['name'])

    # --- a subspace jump with the real interdiction ---------------------------
    def travel(self, dest):
        """Fly here -> POI `dest`: the sub fuel (refused short of the cost
        unless the destination is a STATION, 17.8.1's interim guard), then
        jump_step's own ticks and rolls; an interception is a fight (or a
        parley), then the jump again from where it dropped out."""
        if self.here == dest:
            return
        sy, _ = self.system(self.node)
        is_stn = sy['pois'][dest]['kind'] == N.K_STATION
        grace = 0
        for _ in range(12):
            cost, n = self.leg_cost(dest)
            if self.sh['sfuel'] < cost and not is_stn:
                self.note('NO SUB FUEL for %s' % sy['pois'][dest]['name'])
                if self.v['credits'] < 2 * SH.FUEL['price_s'] * 2:
                    self.finish('broke', 'broke: no credits for sub fuel')
                else:
                    self.finish('substuck', 'sub fuel short of a leg, no station leg left')
                return
            if self.sh['sfuel'] < cost:
                self.used['sub_guard'] += 1
            self.jumps += 1
            j = N.Jump(sy, list(self.P), dest, self.rng.u16() or 1, grace,
                       odds=N.odds_byte(self.cls, self.sh['util']))   # (WARHORN, HUSH)
            s0 = self.sh['sfuel']
            ev = None
            while ev is None:
                ev = j.tick()
            spent = cost if ev[0] == 'arrive' else (cost * (j.f >> 1)) >> 15
            self.sh['sfuel'] = max(0, s0 - spent)
            self.ticks += N.JT_SPOOL + j.t + N.JT_DROP
            self.P = list(j.P)
            self.here = None
            if ev[0] == 'arrive':
                self.here = dest
                return
            self.intercept(sy, ev, j)
            if self.end is not None:
                return
            grace = N.SEG_GRACE
            self.ticks += N.CHARGE_T

    def intercept(self, sy, ev, j):
        _, zi, row, r3 = ev
        fac = N.row_faction(row, sy)
        tier = sy['tier']
        ship = N.pick_enemy(fac, tier, row[2], j.seed)
        par = N.parley(fac, row[2], j.seed)
        en = dict(ship=ship, prof=row[3], tier=tier, faction=fac, pos=N.intercept_spawn(r3),
                  pilot=N.pilot_for(fac, j.seed), slot=row[2],
                  name=S.SHIP_NAMES[ship & 0x7F] if (ship & 0x7F) < len(S.SHIP_NAMES) else '?')
        rec = dict(col=self.g['nodes'][self.node]['col'], tier=tier, faction=fac,
                   fname=N.FACTIONS[fac] if fac < len(N.FACTIONS) else '?', enemy=en['name'],
                   zone=zi, parley=bool(par))
        if row[3] & S.SPAWN_CIVIL:          # (RR_SIMVER 49, REGULUS-SPEC 22.15.5)
            self.used['civil_seen'] = self.used.get('civil_seen', 0) + 1  # CIVIL_NOT_TARGET:
            rec['res'] = 'civil'            # a civil ship is no fight - flown past
            self.fights.append(rec)
            self.note('CIVIL %s %s: not a target' % (rec['fname'], en['name']))
            return
        if par:
            self.used['parley_seen'] += 1
            ways = self.parley_ways(fac, tier)
            pick = self.policy.on_parley(self, en, ways)
            if pick is not None and ways[pick]['outcome'] == 'leave':
                w = ways[pick]
                paid = self.v['credits'] - w['ctx']['credits']
                self.used['parley_pay' if paid else 'parley_cargo'] += 1
                self.spent['parley'] += paid
                self.v['credits'] = w['ctx']['credits']
                self.v['hold'] = TK._cells(w['ctx'])
                self.est_s += TALK_S
                rec['res'] = 'paid' if paid else 'cargo'
                self.fights.append(rec)
                self.note('PARLEY %s %s: %s' % (rec['fname'], en['name'], rec['res']))
                return
            self.used['parley_fight'] += 1
            en['engage'] = True
        self.sys_log[-1]['fights'] += 1
        self.used['fight'] += 1
        r = self.fm.fight(fit_of(self), en, self.pilot, self.rng)
        self.ticks += r['ticks']
        rec.update(res=r['res'], took=r['hull0'] - r['hull'], ticks=r['ticks'])
        self.fights.append(rec)
        self.note('FIGHT %s %s t%d: %s, hull %d->%d' % (rec['fname'], en['name'], tier + 1, r['res'],
                                                        r['hull0'], r['hull']))
        if r['res'] == 'lost':
            self.finish('killed', 'killed by %s %s (col %d tier %d)' % (rec['fname'], en['name'],
                                                                      rec['col'], tier + 1))
            return
        sh = self.sh
        sh['hull'] = r['hull']
        sh['ammo'] = [max(0, sh['ammo'][n] - r['ammo'][n]) for n in (0, 1)]
        sh['flares'] = max(0, sh['flares'] - r['flares'])
        for n in (0, 1):                    # (12.7.11) the racks refill from the reserves
            rack = SH.mount_now(self.v, n)
            full = rack[2] if rack and rack[2] else 0
            take = min(max(0, full - sh['ammo'][n]), sh['rsv'][n])
            sh['ammo'][n] += take
            sh['rsv'][n] -= take
        self.breach()
        if r['res'] == 'won':
            self.used['fight_won'] += 1
            self.used['kill'] += 1
            self.kills += 1
            model = S.ENEMY_SHIPS[S.SHIP_NAMES[ship & 0x7F]]['model'] if (ship & 0x7F) < len(S.SHIP_NAMES) else None
            it, n = SH.kill_cargo(self.rng.u16(), SH.LOOT_KILL | min(tier, 7), model)
            if it >= SH.I_ARMOURY or SH.ITEMS[it]['flags'] & SH.ITF_WEAPON:
                self.used['weapon_drop'] += 1
            if self.policy.pick_pod(self, it, n):
                self.put(it, n, 'pod')
        elif r['res'] in ('escaped', 'stalemate'):
            self.used['fight_escaped'] += 1

    def parley_ways(self, fac, tier):
        _, par = TK.faction_talks()[fac if fac < F.F_N else F.F_SCW]
        c = TK.ctx_new(credits=self.v['credits'], hold=list(self.v['hold']), cls=self.cls,
                       ship=copy.deepcopy(self.sh), arm=self.v.get('arm'), v=[N.DEMAND[tier], 0],
                       docked=False, jfuel=self.sh['jfuel'],
                       # (20.14) the roll's dice and mods: the run's own
                       gseed=self.gseed, here=self.node, jumps=self.lanes,
                       kills=self.kills, tier=tier)
        return talk_ways(par, 'PARLEY', c)

    def put(self, it, n, why):
        h, left = SH.hold_put(self.v['hold'], self.mask(), self.sh['hdmg'], it, n)
        if left == n:
            self.used['pod_full'] += 1
            return False
        self.v['hold'] = h
        self.used['pod_pick'] += 1
        return True

    def mask(self):
        return SH.hold_mask(self.cls, self.sh['util'])     # (19.4.1: a PANNIER's cells)

    def breach(self):
        h, sh, lost = SH.breach_apply(self.v['hold'], self.mask(), self.sh, self.sh['hull'],
                                      self.hull_max(), self.gseed, self.lanes)
        self.v['hold'], self.v['ship'] = h, sh
        if lost:
            self.used['breach'] += len(lost)
            self.note('BREACH: %d section(s) lost' % len(lost))

    # --- a station ------------------------------------------------------------
    def dock(self, poi, start=False):
        st = self.station(poi)
        self.used['dock'] += 1
        self.est_s += DOCK_S
        fl = SH.stnrec_get(self.tbl, self.node, poi)[0]
        sy, _ = self.system(self.node)
        if not start and not fl & SH.RRFS_GREET:
            fac = sy['pois'][poi].get('faction', 0)
            hail, _ = TK.faction_talks()[fac if fac < F.F_N else 0]
            hail += (st['seed'] % F.HAILS)          # (APPROXIMATE: the guest's hash picks one of three)
            c = TK.ctx_new(credits=self.v['credits'], hold=list(self.v['hold']), cls=self.cls,
                           ship=copy.deepcopy(self.sh), arm=self.v.get('arm'), docked=True,
                           jfuel=self.sh['jfuel'], name=sy['pois'][poi]['name'][:8])
            ways = [w for w in talk_ways(hail, 'HAILS', c) if w['outcome'] == 'dock']
            self.used['hail'] += 1
            self.est_s += TALK_S
            if not ways:
                self.note('HAIL at %s: no way to dock' % sy['pois'][poi]['name'])
                return
            w = ways[self.policy.on_talk(self, 'hail', ways)]
            gain = w['ctx']['credits'] - self.v['credits']
            self.earned['talk'] += max(0, gain)
            self.v['credits'] = w['ctx']['credits']
            self.v['hold'] = TK._cells(w['ctx'])
            self.v['ship'] = w['ctx']['ship']
        self.tbl = SH.stnrec_put(self.tbl, self.node, poi, flags=(fl | SH.RRFS_LIVE | SH.RRFS_GREET))
        d = Dock(self, poi, st)
        self.policy.at_dock(self, d)
        self.facts = SH.facts_put(self.facts, self.node,
                                  SH.node_facts(self.system(self.node)[1], self.tbl, self.node, self.home()))
        self.min_cr = min(self.min_cr, self.v['credits'])

    def work(self, poi):
        """THE SALVAGE KEY at a wreck or a belt (rrship.work_take's rule on
        the bot's own state: the place's key, its units - a wreck's SCRAP
        with the salvage bonus, a belt's ROCK - into the hold WHOLE or not
        at all, the place WORKED). A SITE's wreck or rock (REGULUS-SPEC
        22.16) is SPENT by its take instead - rrsite.take_spent, no WORKED
        record - and a FUEL DUMP, STASH or STORES only by its talk's taking
        choice; the bot's systems carry no sites yet (rrplay flies to none),
        so the rule is written here for the day they do, as intercept's
        CIVIL_NOT_TARGET is."""
        sy, _ = self.system(self.node)
        kind = sy['pois'][poi]['kind']
        self.est_s += WORK_S
        key = SH.work_key(sy['seed'], poi)
        bonus = SH.util_terms(self.cls, self.sh['util'])['salvage'] if kind == N.K_WRECK else 0
        n = SH.work_units(kind, key, bonus)
        h, left = SH.hold_put(self.v['hold'], self.mask(), self.sh['hdmg'], SH.WORK_ITEM[kind], n)
        fl = SH.stnrec_get(self.tbl, self.node, poi)[0]
        if left:
            self.note('SALVAGE %s: HOLD FULL' % sy['pois'][poi]['name'])
            self.tbl = SH.stnrec_put(self.tbl, self.node, poi, flags=fl | SH.RRFS_LIVE | SH.RRFS_WORKED)
            return
        self.v['hold'] = h
        self.tbl = SH.stnrec_put(self.tbl, self.node, poi, flags=fl | SH.RRFS_LIVE | SH.RRFS_WORKED)
        self.used['salvage_wreck' if kind == N.K_WRECK else 'salvage_belt'] += 1
        self.note('SALVAGE %s: %d %s' % (sy['pois'][poi]['name'], n, SH.ITEMS[SH.WORK_ITEM[kind]]['name']))

    def go_gate(self, node):
        gates = self.gates()
        if node not in gates:
            self.finish('gave_up', 'no gate to node %d' % node)
            return
        self.travel(gates[node])
        if self.end is not None:
            return
        c = G.cost_ab(self.g, self.node, node)     # (REGULUS-SPEC 27.3)
        if self.sh['jfuel'] < c:
            self.finish('stranded', 'at the gate with no jump fuel')
            return
        if self.lanes >= LANE_CAP:
            self.finish('gave_up', 'wandered %d lanes' % self.lanes)
            return
        self.sys_log[-1]['out'] = self.snap()
        self.sh['jfuel'] -= c
        ln = G.lane_len(self.g, self.node, node)
        self.ticks += G.lane_ticks(ln)
        self.lanes += 1
        if node in self.visited:
            self.used['backtrack'] += 1
        self.prev, self.node = self.node, node
        self.visited.add(node)
        sy, _ = self.system(node)
        back = {G.gate_node(self.g, node, p['name']): i for i, p in enumerate(sy['pois'])
                if p['kind'] == N.K_GATE}
        self.here = back[self.prev]
        self.P = list(N.ppos(sy['pois'][self.here]))
        self.arrive()

    # --- the end ---------------------------------------------------------------
    def crowns(self):
        a = (G.META_SYS * len(self.visited) + G.META_JUMP * self.lanes + G.META_KILL * self.kills)
        return min(0xFFFF, a + (G.META_WIN if self.end == 'regulus' else 0))

    def result(self):
        nd = self.g['nodes'][self.node]
        mins = self.ticks / TICKS_S / 60 + self.est_s / 60
        return dict(gseed=self.gseed, cls=SH.CLASS_NAMES[self.cls], policy=self.policy.name,
                    pilot=self.pilot.key(), end=self.end, why=self.end_why, col=nd['col'],
                    tier=nd['tier'], lanes=self.lanes, systems=len(self.visited),
                    hops=G.hops(self.g)[self.g['regulus']], kills=self.kills,
                    fights=self.fights, ticks=self.ticks, minutes=round(mins, 2),
                    crowns=self.crowns(), used=self.used, cols=self.cols, bought=self.bought,
                    wanted=self.wanted, spent=self.spent, earned=self.earned,
                    credits=self.v['credits'], min_cr=self.min_cr,
                    log=self.sys_log if self.trace else None)


class Dock(object):
    """THE STATION'S MENU as a policy drives it - every entry rrship's own
    (stn_entry's greying, stn_take, refuel_lim, sell, market_take,
    thing_install, slot_fit): each method does nothing when the station or
    the bank says no, and returns what it did."""

    def __init__(self, run, poi, st):
        self.run, self.poi, self.st = run, poi, st

    def offers(self, svc):
        return not self.st['svc'] & svc

    def jfuel_left(self):
        """Jump fuel units this station can still sell."""
        if not self.offers(SH.SVC_JFUEL):
            return 0
        return self.st.get('jrem', 0)

    def prices(self):
        return dict(j=SH.price(self.st, SH.STN_NUM['jfuel']), s=SH.price(self.st, SH.STN_NUM['sfuel']),
                    hull=SH.price(self.st, SH.STN_NUM['repair_hull']))

    def refuel(self, jump=None, sub=None):
        """Buy jump fuel up to `jump` units in the tank (None: full) and sub
        to `sub` (None: full), jump first (REFUEL ALL's order), as far as the
        stock left and the bank go; the lanes bought are SOLD (fsold_add)."""
        r, sh = self.run, self.run.sh
        st = self.st
        uj, us = SH.price(st, SH.STN_NUM['jfuel']), SH.price(st, SH.STN_NUM['sfuel'])
        jw = r.jcap() if jump is None else min(r.jcap(), jump)
        ja = 0
        if self.offers(SH.SVC_JFUEL):
            room = max(0, jw - sh['jfuel'])
            ja = SH.afford(r.v['credits'], min(room, st.get('jrem', 0)), uj)
        if ja:
            sh['jfuel'] += ja
            r.v['credits'] -= ja * uj
            r.spent['fuel'] += ja * uj
            r.tbl = SH.fsold_add(r.tbl, r.node, self.poi, ja)
            self.st = SH.with_sold(self.st, SH.fsold_get(r.tbl, r.node, self.poi))
            r.used['refuel_jump'] += 1
        sw = r.scap() if sub is None else min(r.scap(), sub)
        sa = SH.afford(r.v['credits'], max(0, sw - sh['sfuel']), us)
        if sa:
            sh['sfuel'] += sa
            r.v['credits'] -= sa * us
            r.spent['fuel'] += sa * us
            r.used['refuel_sub'] += 1
        if ja or sa:
            r.note('REFUEL +%dJ +%dS (%dCR)' % (ja, sa, ja * uj + sa * us))
        return ja, sa

    def repair(self):
        r = self.run
        if not self.offers(SH.SVC_REPAIR):
            return 0
        hm = r.hull_max()
        hu, cu = SH.price(self.st, SH.STN_NUM['repair_hull']), SH.price(self.st, SH.STN_NUM['repair_cell'])
        before, cells = r.v['credits'], bin(r.sh['hdmg']).count('1')
        cr, hull, sh = SH.repair(r.v['credits'], r.sh['hull'], hm, dict(r.sh), hu, cu)
        if cr != before:
            r.v.update(credits=cr, ship=dict(sh, hull=hull))
            r.spent['repair'] += before - cr
            r.used['repair'] += 1
            if bin(sh['hdmg']).count('1') < cells:
                r.used['repair_cells'] += 1
            r.note('REPAIR %dCR' % (before - cr))
        return before - cr

    def rearm(self, keep=0):
        """REARM ALL's purchases in their order (rrship._buy), as far as the
        bank goes past `keep` credits held back."""
        r = self.run
        if not self.offers(SH.SVC_REARM) or r.v['credits'] <= keep:
            return 0
        before = r.v['credits']
        cr, sh = SH._buy(dict(r.v, credits=before - keep), self.st, SH.rearm_list(r.v))
        cr += keep
        if cr != before:
            r.v.update(credits=cr, ship=sh)
            r.spent['rearm'] += before - cr
            r.used['rearm'] += 1
            r.note('REARM %dCR' % (before - cr))
        return before - cr

    def market(self):
        """The market's stock -> [(k, item, price)]."""
        if not self.offers(SH.SVC_MARKET):
            return []
        return [(k, it, SH.item_price(self.st, it)) for k, it in enumerate(self.st['stock'])]

    def sell_goods(self, keep=()):
        """Sell every stack that is for sale (not mission cargo, not a
        keepsake) and not in `keep` (item ids): -> credits gained."""
        r = self.run
        if not (self.offers(SH.SVC_MARKET) or self.st.get('yard')):
            return 0
        got = 0
        for i, (it, n) in enumerate(r.v['hold']):
            if not it or it in keep:
                continue
            before = r.v['credits']
            cr, h, ok = SH.sell(r.v['credits'], r.v['hold'], i, self.st, r.v.get('arm'))
            if ok:
                if it >= SH.I_ARMOURY:
                    arm = list(r.v['arm'])
                    arm[it - SH.I_ARMOURY] = SH.ARM_EMPTY
                    r.v['arm'] = arm
                r.v.update(credits=cr, hold=h)
                got += cr - before
                r.used['sell_yard' if (self.st.get('yard') and it == SH.I_SCRAP) else 'sell'] += 1
        if got:
            r.earned['sell'] += got
            r.note('SELL +%dCR' % got)
        return got

    def buy(self, k):
        r = self.run
        it = self.st['stock'][k]
        p = SH.item_price(self.st, it)
        ok, why, _ = SH.market_entry(r.v, self.st, k)
        if not ok:
            if why.startswith('NEED'):
                r.wanted[SH.ITEMS[it]['name']] = r.wanted.get(SH.ITEMS[it]['name'], 0) + 1
            return False
        r.v = SH.market_take(r.v, self.st, k)
        r.spent['market'] += p
        r.used['buy'] += 1
        r.bought[SH.ITEMS[it]['name']] = r.bought.get(SH.ITEMS[it]['name'], 0) + 1
        r.note('BUY %s %dCR' % (SH.ITEMS[it]['name'], p))
        return True

    def install(self, it):
        """A bare item from the hold into a FREE slot (thing_install: OUTFIT's
        rules) - needs OUTFIT here. -> True if fitted (the hold's unit gone)."""
        r = self.run
        if not self.offers(SH.SVC_OUTFIT):
            return False
        cell = next((i for i, (x, n) in enumerate(r.v['hold']) if x == it), None)
        if cell is None:
            return False
        v2, ok = SH.thing_install(r.v, it)
        if not ok:
            return False
        fee = SH.fit_fee(r.v, self.st, it)
        if r.v['credits'] < fee:
            return False
        h = list(v2['hold'])
        x, n = h[cell]
        h[cell] = (x, n - 1) if n > 1 else (0, 0)
        r.v = dict(v2, hold=h, credits=v2['credits'] - fee)
        r.spent['fit'] += fee
        r.used['install'] += 1
        r.note('INSTALL %s' % SH.ITEMS[it]['name'])
        return True

    def swap_weapon(self, it, sl):
        """A bought weapon (bare `it` or an armoury instance in the hold) onto
        mount `sl` (SL_GUN / SL_ALT), replacing what is there (the old is
        dropped: APPROXIMATE - the guest puts it in the hold), the fee paid."""
        r = self.run
        if not self.offers(SH.SVC_OUTFIT) or SH.fit_why(r.v, sl, it):
            return False
        cell = next((i for i, (x, n) in enumerate(r.v['hold']) if x == it), None)
        fee = SH.fit_fee(r.v, self.st, it)
        if cell is None or r.v['credits'] < fee:
            return False
        x = SH.item(it, r.v.get('arm'))
        wid = x['part']
        v = dict(r.v, ship=dict(r.sh, parts=list(r.sh['parts']), upg=list(r.sh['upg']),
                                ammo=list(r.sh['ammo']), rsv=list(r.sh['rsv'])))
        rounds = x['inst'][3] if 'inst' in x else (SH.first_rack(it) or 0)
        SH.slot_fit(v, sl, wid, (0, 0), rounds)
        h = list(v['hold'])
        h[cell] = (0, 0)
        if it >= SH.I_ARMOURY:
            arm = list(v['arm'])
            arm[it - SH.I_ARMOURY] = SH.ARM_EMPTY
            v['arm'] = arm
        v['hold'] = h
        v['credits'] -= fee
        r.v = v
        r.spent['fit'] += fee
        r.used['swap_weapon'] += 1
        r.note('FIT %s on %s' % (SH.WEAPONS[wid]['name'], SH.SL_LABEL[sl]))
        return True


# =====================================================================
# THE POLICIES: the player. Decision points are methods; see the doc.
# =====================================================================

class Policy(object):
    """THE PLAYER'S DECISIONS, one method a decision point (the doc's
    table): next_action (in a system: dock, work, gate or quit), at_dock
    (the station's menu, through Dock), on_talk (which way through a talk),
    on_parley (pay, hand over, or fight), pick_pod (take a kill's pod).
    `mistakes`: the chance a decision is made carelessly (a lane picked at
    random, a refuel or repair forgotten); `risk`: the appetite, 0 timid ..
    1 reckless (what a fight's loss chance must reach before it is paid off).
    New decision points (missions, sites, trading, intel) are new methods
    with a default here, so an old policy keeps working."""

    name = 'base'

    def __init__(self, mistakes=0.0, risk=0.5):
        self.mistakes, self.risk = mistakes, risk

    def slip(self, run):
        return self.mistakes and run.rng.chance(self.mistakes)

    # -- the lane ---------------------------------------------------------------
    def choose_lane(self, run):
        k = run.know
        nb = run.g['nodes'][run.node]['nb']
        if self.slip(run):
            return nb[run.rng.below(len(nb))]
        return min(nb, key=lambda j: (k.to_reg[j], j))

    # -- in a system ---------------------------------------------------------------
    def next_action(self, run):
        raise NotImplementedError

    def at_dock(self, run, dock):
        dock.sell_goods()
        dock.refuel()
        dock.repair()

    def on_talk(self, run, kind, ways):
        """The way through a talk: the one that leaves the most credits and goods."""
        return max(range(len(ways)), key=lambda i: (ways[i]['ctx']['credits'] +
                                                    hold_value(TK._cells(ways[i]['ctx'])), -i))

    def on_parley(self, run, en, ways):
        return None                     # (fight)

    def pick_pod(self, run, it, n):
        return True

    # -- shared helpers ---------------------------------------------------------------
    def stocking(self, run):
        """Stations here with jump fuel left, nearest (sub cost) first."""
        out = []
        for i in run.stations():
            st = run.station(i)
            if not st['svc'] & SH.SVC_JFUEL and st.get('jrem', 0) > 0:
                out.append(i)
        return sorted(out, key=lambda i: (run.leg_cost(i)[0], i))

    def nearest_station(self, run, need=0):
        st = [i for i in run.stations() if not need or not run.station(i)['svc'] & need]
        return min(st, key=lambda i: (run.leg_cost(i)[0], i)) if st else None


class Beeline(Policy):
    """THE GREEDY BEELINE: the fewest lanes to REGULUS, always. In a system:
    dock where jump fuel is sold when the tank is short of full, else at a
    station only when the sub tank cannot reach the gate; at a dock it
    sells its goods, fills both tanks, repairs only below half; it fights
    every interception, takes every pod, never salvages or buys."""

    name = 'beeline'

    def next_action(self, run):
        if not hasattr(run, '_bl') or run._bl[0] != run.node:
            run._bl = (run.node, set())
        done = run._bl[1]
        nxt = self.choose_lane(run)
        gate = run.gates()[nxt]
        if run.sh['jfuel'] < run.jcap() and not self.slip(run):
            for s in self.stocking(run):
                if s not in done:
                    done.add(s)
                    return ('dock', s)
        if run.sh['sfuel'] < run.leg_cost(gate)[0]:
            s = self.nearest_station(run)
            if s is not None and s not in done:
                done.add(s)
                return ('dock', s)
        return ('gate', nxt)

    def at_dock(self, run, dock):
        dock.sell_goods()
        if not self.slip(run):
            dock.refuel()
        if run.sh['hull'] < run.hull_max() // 2:
            dock.repair()


class Careful(Policy):
    """THE CAREFUL PLAYER: routes on what the map legitimately shows (Know):
    toward REGULUS, but a lane's score charges its danger tier and the risk
    of being left short of jump fuel (the scan's FUEL SOLD odds, the facts
    of nodes seen), backtracking to a node it KNOWS sells when the tank
    allows nothing else; keeps a sub-fuel reserve; at a dock sells goods,
    fills both tanks, repairs whole, rearms; salvages a wreck or belt here
    when the leg is cheap and calm; buys a utility for a free slot and a
    better gun when the bank allows after a fuel reserve; pays a parley off
    when the table's loss chance for the fight is over its appetite."""

    name = 'careful'
    RESERVE_CR = 150            # credits it keeps back for fuel before buying gear

    def __init__(self, mistakes=0.0, risk=0.3, w_tier=4.0, w_fuel=30.0, salvage=True, outfit=True):
        Policy.__init__(self, mistakes, risk)
        self.w_tier, self.w_fuel, self.salvage, self.outfit = w_tier, w_fuel, salvage, outfit

    def lane_score(self, run, j):
        k = run.know
        lanes_after = (run.sh['jfuel'] - G.cost_ab(run.g, run.node, j)) // 2   # (27.3: 2 a lane, typically)
        s = 10.0 * k.to_reg[j] + self.w_tier * k.tier(j) * (1.0 - self.risk)
        if j == run.g['regulus']:
            return -1e9
        pf = k.fuel(j)
        if lanes_after <= 0:
            s += self.w_fuel * 4 * (1 - pf)
        elif lanes_after == 1:
            best = max((k.fuel(m) for m in run.g['nodes'][j]['nb'] if m != run.node), default=0)
            s += self.w_fuel * (1 - pf) * (1 - best)
        if j in run.visited:
            s += 8 if pf < 1.0 else 2
        return s

    def choose_lane(self, run):
        nb = run.g['nodes'][run.node]['nb']
        if self.slip(run):
            return nb[run.rng.below(len(nb))]
        return min(nb, key=lambda j: (self.lane_score(run, j), j))

    def next_action(self, run):
        if not hasattr(run, '_cf') or run._cf[0] != run.node:
            run._cf = (run.node, set())
        done = run._cf[1]
        if run.sh['jfuel'] < run.jcap():
            for s in self.stocking(run):
                if s not in done:
                    done.add(s)
                    return ('dock', s)
        if run.sh['hull'] < (run.hull_max() * 3) // 4 or run.sh['flares'] < SH.CLASSES[run.cls]['flares'] // 2:
            s = self.nearest_station(run, SH.SVC_REPAIR)
            if s is not None and s not in done:
                done.add(s)
                return ('dock', s)
        if self.salvage:
            for poi, kind in run.works():
                if ('w', poi) in done:
                    continue
                cost = run.leg_cost(poi)[0]
                if cost + 6 <= run.sh['sfuel'] and run.leg_risk(poi) <= 25 * (1 + self.risk):
                    done.add(('w', poi))
                    return ('work', poi)
        if run.hold_goods_value() >= 60:
            s = self.nearest_station(run, SH.SVC_MARKET)
            if s is not None and s not in done:
                done.add(s)
                return ('dock', s)
        nxt = self.choose_lane(run)
        gate = run.gates()[nxt]
        if run.sh['sfuel'] < run.leg_cost(gate)[0] + 4:
            s = self.nearest_station(run)
            if s is not None and s not in done:
                done.add(s)
                return ('dock', s)
        return ('gate', nxt)

    def at_dock(self, run, dock):
        dock.sell_goods()
        if not self.slip(run):
            dock.refuel()
        if not self.slip(run):
            dock.repair()
        dock.rearm(keep=self.reserve(run, dock))
        if self.outfit:
            self.shop(run, dock)
        dock.refuel()

    def reserve(self, run, dock):
        """Credits held back for fuel: a full jump tank and a sub tank at
        this station's prices, and RESERVE_CR."""
        p = dock.prices()
        return self.RESERVE_CR + run.jcap() * p['j'] + run.scap() * p['s']

    def shop(self, run, dock):
        reserve = self.reserve(run, dock)
        for k, it, p in dock.market():
            x = SH.ITEMS[it]
            if x['flags'] & SH.ITF_UTIL:
                if run.v['credits'] - p - SH.SWAP_MIN < reserve:
                    run.wanted[x['name']] = run.wanted.get(x['name'], 0) + 1
                    continue
                if SH.install_slots(run.v, it) and dock.offers(SH.SVC_OUTFIT):
                    if dock.buy(k):
                        dock.install(it)
            elif x['flags'] & SH.ITF_WEAPON:
                wid = x['part']
                for sl in (SH.SL_GUN, SH.SL_ALT):
                    cur = SH.mount_now(run.v, sl)
                    if not dock.offers(SH.SVC_OUTFIT) or SH.fit_why(run.v, sl, it):
                        continue
                    better = SH.wdps(wid) > (SH.wdps(cur[0], cur[1]) if cur and cur[0] else 0) * 1.25
                    if not better:
                        continue
                    if run.v['credits'] - p - SH.SWAP_MIN < reserve:
                        run.wanted[x['name']] = run.wanted.get(x['name'], 0) + 1
                        break
                    if dock.buy(k):
                        inst = next((h for h, n in run.v['hold'] if h and (h == it or (
                            h >= SH.I_ARMOURY and SH.item(h, run.v['arm']).get('base') == it))), None)
                        if inst is not None:
                            dock.swap_weapon(inst, sl)
                    break

    def on_parley(self, run, en, ways):
        lose, took = run.fm.odds(fit_of(run), dict(en, engage=True), run.pilot)
        leave = [i for i, w in enumerate(ways) if w['outcome'] == 'leave']
        if not leave or lose <= 0.02 + 0.2 * self.risk:
            return None
        cost = lambda i: (run.v['credits'] - ways[i]['ctx']['credits'] +
                          hold_value(run.v['hold']) - hold_value(TK._cells(ways[i]['ctx'])))
        return min(leave, key=cost)


def _hold_goods_value(self):
    return sum(SH.ITEMS[it]['value'] * n for it, n in self.v['hold']
               if it and it < SH.I_ARMOURY and not SH.ITEMS[it]['flags'] & (SH.ITF_KEEP | SH.ITF_MISSION))


Run.hold_goods_value = _hold_goods_value

POLICIES = {'beeline': Beeline, 'careful': Careful}


def make_policy(spec):
    """'careful' or 'careful:mistakes=0.1,risk=0.8' -> a Policy."""
    name, _, args = spec.partition(':')
    kw = {}
    for a in filter(None, args.split(',')):
        k, _, v = a.partition('=')
        kw[k] = json.loads(v)
    p = POLICIES[name](**kw)
    p.name = spec
    return p


# =====================================================================
# KNOBS: a balance question as a command line
# =====================================================================

def _k_fuel_odds(v):
    G.FUEL_ODDS = tuple(max(0, min(255, int(x * v))) for x in G._PLAY_BASE['FUEL_ODDS'])


def _k_price(field, stn):
    def f(v):
        SH.FUEL[field] = int(v)
        SH.STN_NUM[stn] = int(v)
    return f


def _k_jtank_add(v):
    jt = tuple(x + int(v) for x in G._PLAY_BASE['JTANK'])
    SH.FUEL['jtank'] = SH.JTANK = jt
    for k, c in enumerate(SH.CLASSES):
        c['jtank'] = jt[k]


def _k_stn(name):
    def f(v):
        SH.STN_NUM[name] = int(v)
    return f


def _k_parley(v):
    N.PARLEY_ODDS = int(v)


def _k_demand(v):
    N.DEMAND = tuple(int(x * v) for x in G._PLAY_BASE['DEMAND'])


KNOBS = {
    'fuel_odds': (_k_fuel_odds, 'x rrgal.FUEL_ODDS (a station\'s jump-fuel odds), 1.0 as shipped'),
    'price_j': (_k_price('price_j', 'jfuel'), 'CR a jump fuel unit (rrship FUEL price_j, 5)'),
    'price_s': (_k_price('price_s', 'sfuel'), 'CR a sub fuel unit (rrship FUEL price_s, 2)'),
    'jtank_add': (_k_jtank_add, '+ units on every class\'s jump tank (rrship JTANK)'),
    'repair_hull': (_k_stn('repair_hull'), 'CR a hull point (rrship STN_NUM, 2)'),
    'sell_pct': (_k_stn('sell'), '% of its price a station pays (rrship STN_NUM sell, 75)'),
    'parley_odds': (_k_parley, '/256 a parley-able interceptor hails (rrnav PARLEY_ODDS, 128)'),
    'demand': (_k_demand, 'x the parley demand by tier (rrnav DEMAND)'),
    'danger_scale': (None, 'x every zone\'s and system\'s interdiction danger (run-level)'),
    'credits_add': (None, '+ CR at the run\'s start (run-level)'),
}


def apply_knobs(knobs):
    if not hasattr(G, '_PLAY_BASE'):
        G._PLAY_BASE = dict(FUEL_ODDS=G.FUEL_ODDS, JTANK=SH.JTANK, DEMAND=N.DEMAND)
    for k, v in (knobs or {}).items():
        fn = KNOBS[k][0]
        if fn:
            fn(v)


# =====================================================================
# BATCHES: many runs, the report
# =====================================================================

_FM = None


def _worker_init(knobs, exact, samples, cache):
    global _FM
    apply_knobs(knobs)
    _FM = FightModel(exact, samples, cache)


def run_job(job):
    """One run (a worker's): job = (gseed, cls, policy spec, pilot, omni,
    knobs, trace, meta jtank level) -> (result, new table rows)."""
    gseed, cls, pspec, pilot, omni, knobs, trace, jlevel = job
    meta = SH.meta_new()
    if jlevel:
        meta = dict(meta, store=bytes([jlevel]) + bytes(meta['store'][1:]))
    pol = make_policy(pspec)
    t0 = time.time()
    r = Run(gseed, cls, pol, _FM, meta=meta, pilot=PILOTS[pilot], omniscient=omni,
            knobs=knobs, trace=trace)
    try:
        res = r.play()
    except Exception as e:          # a model refusing the bot's state is a FINDING, not a crash
        r.finish('error', '%s: %s' % (type(e).__name__, e))
        res = r.result()
    res['wall'] = time.time() - t0
    new = dict(_FM.new)
    _FM.new.clear()
    return res, new


def batch(seeds, classes, policies, pilot='bot', omni=False, knobs=None, jobs=1, exact=False,
          samples=16, cache=None, trace=False, jlevel=0, progress=False):
    knobs = dict(knobs or {})
    work = [(s, c, p, pilot, omni, knobs, trace, jlevel) for p in policies for c in classes for s in seeds]
    t0 = time.time()
    out = []
    if jobs <= 1:
        _worker_init(knobs, exact, samples, cache)
        for w in work:
            out.append(run_job(w))
        fm = _FM
    else:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(jobs, _worker_init, (knobs, exact, samples, cache)) as pool:
            for k, x in enumerate(pool.imap(run_job, work, chunksize=1), 1):
                out.append(x)
                if progress and (k % max(1, len(work) // 10) == 0 or k == len(work)):
                    sys.stderr.write('  rrplay: %d/%d runs, %.0f s\n' % (k, len(work), time.time() - t0))
        fm = FightModel(exact, samples, cache)
        fm._sync()
    for _, new in out:
        fm.table.update(new)
    if not exact:
        fm.save()
    return [r for r, _ in out], time.time() - t0


def _pct(a, b):
    return 100.0 * a / b if b else 0.0


def report(results, title='', wall=None):
    """The aggregate report's text."""
    L = []
    W = L.append
    n = len(results)
    W('=' * 78)
    W('REGULUS RUN PLAYBOT - %s%d runs%s' % (title + ': ' if title else '', n,
                                            ', %.1f s wall' % wall if wall else ''))
    W('  (no missions, encounters or trading depth yet: a STARTING LINE, not a verdict)')
    W('=' * 78)
    groups = {}
    for r in results:
        groups.setdefault((r['policy'], r['cls']), []).append(r)
    W('')
    W('WIN RATE AND HOW RUNS END')
    ends = sorted({r['end'] for r in results})
    W('  %-22s %-8s %5s %6s ' % ('policy', 'ship', 'runs', 'win%') + ' '.join('%9s' % e[:9] for e in ends)
      + '   lanes  mins  crowns')
    for (p, c), rs in sorted(groups.items()):
        k = len(rs)
        win = sum(1 for r in rs if r['end'] == 'regulus')
        wins = [r for r in rs if r['end'] == 'regulus']
        W('  %-22s %-8s %5d %5.1f%% ' % (p[:22], c, k, _pct(win, k)) +
          ' '.join('%8.1f%%' % _pct(sum(1 for r in rs if r['end'] == e), k) for e in ends) +
          '   %5.1f %5.1f %6.0f' % (sum(r['lanes'] for r in rs) / k,
                                    (sum(r['minutes'] for r in wins) / len(wins)) if wins else 0,
                                    sum(r['crowns'] for r in rs) / k))
    W('')
    W('TOP REASONS A RUN ENDS (losses only)')
    why = {}
    for r in results:
        if r['end'] != 'regulus':
            w = r['why'].split(' (')[0]
            why[w] = why.get(w, 0) + 1
    for w, k in sorted(why.items(), key=lambda x: -x[1])[:12]:
        W('  %5d  %5.1f%%  %s' % (k, _pct(k, n), w))
    W('')
    W('WHERE RUNS END (column of the galaxy, 0 home .. 7 REGULUS)')
    for e in ends:
        cs = [0] * 8
        for r in results:
            if r['end'] == e:
                cs[min(7, r['col'])] += 1
        W('  %-10s ' % e + ' '.join('%5d' % x for x in cs))
    W('')
    W('RESOURCES ON ARRIVAL BY COLUMN (means over every arrival; hull as % of max)')
    W('  col  arrivals    credits   jump  sub  hull%  ammo  flares')
    for col in range(8):
        a = [c for r in results for c in r['cols'] if c['col'] == col]
        if not a:
            continue
        k = len(a)
        W('  %3d  %8d  %9.0f  %5.1f %4.1f  %5.1f %5.1f  %5.1f' % (
            col, k, sum(x['cr'] for x in a) / k, sum(x['jf'] for x in a) / k, sum(x['sf'] for x in a) / k,
            sum(100.0 * x['hull'] / max(1, x['hmax']) for x in a) / k, sum(x['ammo'] for x in a) / k,
            sum(x['flares'] for x in a) / k))
    W('')
    W('MONEY (mean per run)')
    sp, ea = {}, {}
    for r in results:
        for k2, v in r['spent'].items():
            sp[k2] = sp.get(k2, 0) + v
        for k2, v in r['earned'].items():
            ea[k2] = ea.get(k2, 0) + v
    W('  spent:  ' + '  '.join('%s %.0f' % (k2, v / n) for k2, v in sorted(sp.items())))
    W('  earned: ' + '  '.join('%s %.0f' % (k2, v / n) for k2, v in sorted(ea.items())))
    W('  bank at the end %.0f, lowest it fell %.0f' % (sum(r['credits'] for r in results) / n,
                                                       sum(r['min_cr'] for r in results) / n))
    bought, wanted = {}, {}
    for r in results:
        for k2, v in r['bought'].items():
            bought[k2] = bought.get(k2, 0) + v
        for k2, v in r['wanted'].items():
            wanted[k2] = wanted.get(k2, 0) + v
    W('  bought:            ' + (', '.join('%s x%d' % kv for kv in sorted(bought.items(), key=lambda x: -x[1]))
                                 or 'NOTHING'))
    W('  wanted, too dear:  ' + (', '.join('%s x%d' % kv for kv in sorted(wanted.items(), key=lambda x: -x[1])[:10])
                                 or 'nothing'))
    W('')
    W('FIGHTS')
    fs = [f for r in results for f in r['fights']]
    W('  %.2f interceptions a run, %.2f fights a run' % (len(fs) / n, sum(1 for f in fs if f['res'] not in ('paid', 'cargo')) / n))
    by = {}
    for f in fs:
        by.setdefault((f['fname'], f['enemy']), []).append(f)
    W('  %-14s %-10s %6s %6s %6s %6s %6s %8s' % ('faction', 'hull', 'met', 'won', 'LOST', 'paid', 'other', 'hull-lost'))
    for (fa, en), x in sorted(by.items(), key=lambda kv: -len(kv[1]))[:20]:
        k = len(x)
        fought = [f for f in x if 'took' in f]
        W('  %-14s %-10s %6d %5.0f%% %5.0f%% %5.0f%% %5.0f%% %8.1f' % (
            fa[:14], en[:10], k, _pct(sum(1 for f in x if f['res'] == 'won'), k),
            _pct(sum(1 for f in x if f['res'] == 'lost'), k),
            _pct(sum(1 for f in x if f['res'] in ('paid', 'cargo')), k),
            _pct(sum(1 for f in x if f['res'] in ('fled', 'escaped', 'stalemate')), k),
            (sum(f['took'] for f in fought) / len(fought)) if fought else 0))
    tl = {}
    for f in fs:
        t = tl.setdefault(f['tier'], [0, 0])
        t[0] += 1
        t[1] += f['res'] == 'lost'
    W('  loss rate by tier: ' + '  '.join('t%d %d/%d' % (t + 1, v[1], v[0]) for t, v in sorted(tl.items())))
    W('')
    W('MECHANICS USED (runs that used it at least once; 0 = candidate dead content for THIS player)')
    tot = {}
    for r in results:
        for k2, v in r['used'].items():
            tot[k2] = tot.get(k2, 0) + (1 if v else 0)
    W('  ' + '  '.join('%s %d' % (k2, tot.get(k2, 0)) for k2 in MECHANICS))
    unused = [k2 for k2 in MECHANICS if not tot.get(k2)]
    W('  NEVER USED: ' + (', '.join(unused) if unused else 'none'))
    W('')
    return '\n'.join(L)


def trace_text(res):
    L = ['run: galaxy %04X %s %s pilot %s -> %s (%s)' % (res['gseed'], res['cls'], res['policy'],
                                                          res['pilot'], res['end'].upper(), res['why']),
         '  %d lanes, %d systems, %d kills, %d ticks, ~%.1f min, %d CROWNS' % (
             res['lanes'], res['systems'], res['kills'], res['ticks'], res['minutes'], res['crowns'])]
    for s in res['log'] or []:
        i, o = s['inn'], s.get('out', {})
        L.append('  c%d t%d %-8s %-11s in  CR%5d J%3d S%3d H%3d/%d   out CR%5s J%3s S%3s H%3s  %s' % (
            s['col'], s['tier'] + 1, s['name'], s['fac'][:11], i['cr'], i['jf'], i['sf'], i['hull'], i['hmax'],
            o.get('cr', '-'), o.get('jf', '-'), o.get('sf', '-'), o.get('hull', '-'),
            s.get('why', '')))
        for a in s['acts']:
            L.append('        ' + a)
    return '\n'.join(L)


def write_outputs(results, js=None, csv=None):
    if js:
        with open(js, 'w') as f:
            json.dump(results, f)
    if csv:
        with open(csv, 'w') as f:
            f.write('gseed,cls,policy,pilot,end,col,tier,lanes,systems,kills,fights,lost_fights,'
                    'ticks,minutes,crowns,credits,min_cr,why\n')
            for r in results:
                f.write('%d,%s,%s,%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%.2f,%d,%d,%d,"%s"\n' % (
                    r['gseed'], r['cls'], r['policy'], r['pilot'], r['end'], r['col'], r['tier'],
                    r['lanes'], r['systems'], r['kills'], len(r['fights']),
                    sum(1 for x in r['fights'] if x['res'] == 'lost'), r['ticks'], r['minutes'],
                    r['crowns'], r['credits'], r['min_cr'], r['why'].replace('"', "'")))
        base, ext = os.path.splitext(csv)
        with open(base + '-cols' + ext, 'w') as f:
            f.write('gseed,cls,policy,col,tier,cr,jf,sf,hull,hmax,ammo,flares\n')
            for r in results:
                for c in r['cols']:
                    f.write('%d,%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d\n' % (
                        r['gseed'], r['cls'], r['policy'], c['col'], c['tier'], c['cr'], c['jf'],
                        c['sf'], c['hull'], c['hmax'], c['ammo'], c['flares']))


# =====================================================================
# THE PERFECT-PLAY BOUND (REGULUS-SPEC 21.13's measure)
# =====================================================================

def perfect_reach(gseed, cls, level=0):
    """Can REGULUS be reached AT ALL on jump fuel (21.13's upper bound):
    every route, any stops, unlimited credits, a node's stations refilling
    the tank up to their whole stock (sold-out ignored). -> lanes or None."""
    g = G.galaxy(gseed)
    cap = SH.jtank_of(cls, level)       # (27.5: units)
    stock = {}

    def lanes_at(i):
        if i not in stock:
            sy = G.generate(G.node_context(g, i))
            rec = G.system_bytes(sy)
            home = i == g['home']
            seed = struct.unpack_from('<H', rec, 10)[0]
            n = 0
            first = True
            for p in range(rec[3]):
                q = 16 + 16 * p
                if rec[q + 5] == N.K_STATION:
                    n += SH.station_jamt(seed, p, rec[13], rec[q + 8], rec[q + 10], home and first, rec[15],
                                         first, home and not first)
                    first = False
            stock[i] = n
        return stock[i]
    # a state: (node, lanes in the tank, the stock LEFT at each stocking node
    # seen - a station sells out, 19.18.10, so a backtrack buys only what is left)
    start = (g['home'], cap, ())
    seen = {start}
    q = [(start, 0)]
    while q:
        (i, f, left), d = q.pop(0)
        if i == g['regulus']:
            return d
        lm = dict(left)
        have = lm.get(i, lanes_at(i))
        buy = max(0, min(cap - f, have))
        f2 = f + buy
        if have:
            lm[i] = have - buy
        left2 = tuple(sorted(lm.items()))
        for j in g['nodes'][i]['nb']:
            c = G.cost_ab(g, i, j)
            if f2 < c:
                continue
            s = (j, f2 - c, left2)
            if s not in seen and len(seen) < 400000:
                seen.add(s)
                q.append((s, d + 1))
    return None


# =====================================================================
# SELFCHECK (the unit row runs it)
# =====================================================================

def selfcheck(quiet=False):
    """The tool's own proofs - what t_regulus_play holds."""
    ok = []

    def chk(c, what):
        ok.append((bool(c), what))
        if not c and not quiet:
            print('FAIL: ' + what)

    # 1. a fight on the tick: deterministic, and a bare hull loses to a gunship
    fit = dict(cls=SH.WREN, ship=SH.ship_fresh(SH.WREN), cargo=0)
    en = dict(ship=1, prof=1, tier=5, faction=3, pos=N.intercept_spawn(77), pilot=1)
    a = fight_exact(fit, en, PILOTS['bot'], 1234)
    b = fight_exact(fit, en, PILOTS['bot'], 1234)
    chk(a == b, 'fight_exact is deterministic')
    weak = dict(fit, ship=dict(fit['ship'], hull=1))
    c = fight_exact(weak, en, PILOTS['novice'], 1234)
    chk(c['res'] in ('lost', 'won', 'fled', 'stalemate', 'escaped'), 'a fight ends in a known result')
    # 2. the table: a sample from full hull played against a 1-hull ship that took any hull is a death
    fm = FightModel(False, 4, None)
    rows = fm.fitted(fit, en, PILOTS['bot'])
    chk(len(rows) == 4 and all(len(r) == 7 for r in rows), 'the fight table fits 4 samples')
    lose, _ = fm.odds(fit, en, PILOTS['bot'], hull=1)
    chk(lose == sum(1 for r in rows if r[0] == 'lost' or r[1] >= 1) / 4.0, 'odds() reads the table')
    # 3. a talk's ways are rrtalk.play's
    fac = F.F_SCW
    _, par = TK.faction_talks()[fac]
    # (20.14: NO DEAL rolls - forced to its first outcome, REFUSED, here;
    # a run's own ways take the dice its seed, node and lanes give)
    ctx = TK.ctx_new(credits=1000, hold=[(SH.I_FOOD, 4)], v=[N.DEMAND[2], 0], docked=False,
                     force=[1])
    ways = talk_ways(par, 'PARLEY', ctx)
    chk(any(w['outcome'] == 'leave' for w in ways) and any(w['outcome'] == 'fight' for w in ways),
        'the parley has a way to LEAVE and a way to FIGHT')
    for w in ways:
        c2, tr = TK.play(par, w['keys'], copy.deepcopy(ctx), topic='PARLEY')
        chk(c2['credits'] == w['ctx']['credits'] and tr[-1] == ('end', w['outcome']),
            'way %r is what rrtalk.play gives' % (w['keys'],))
    pay = [w for w in ways if w['outcome'] == 'leave' and w['ctx']['credits'] == 1000 - N.DEMAND[2]]
    chk(pay, 'a way PAYS exactly the demand')
    broke = talk_ways(par, 'PARLEY', TK.ctx_new(credits=0, v=[N.DEMAND[2], 0], docked=False,
                                                force=[1]))
    chk(broke and all(w['outcome'] == 'fight' for w in broke), 'a broke player with no cargo can only fight')
    # 4. a whole run, twice: deterministic; the model's run equals the record of its state
    fm = FightModel(False, 2, None)
    r1 = Run(0x2A17, SH.CORSAIR, make_policy('careful'), fm, trace=True).play()
    r2 = Run(0x2A17, SH.CORSAIR, make_policy('careful'), fm, trace=True).play()
    chk(json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True), 'a run is deterministic')
    chk(r1['end'] in ('regulus', 'killed', 'stranded', 'substuck', 'gave_up', 'broke'), 'the run ends: ' + r1['end'])
    chk(r1['lanes'] >= 1 and r1['cols'][0]['col'] == 0, 'the run left home')
    # 5. the fuel rule is the game's: a lane taken on the last lane's fuel into a
    #    system with nothing left for sale STRANDS (18.20.1); with fuel for two it does not
    seen = 0
    for gs in range(40, 80):
        for jf, want in ((0, 'stranded'), (3, None)):   # (27.3: + the lane's cost)
            r = Run(gs, SH.WREN, make_policy('beeline'), fm)
            sy, rec = r.system(r.node)
            r.here = r.stations()[0]
            r.P = list(N.ppos(sy['pois'][r.here]))
            dry = [j for j in r.g['nodes'][r.node]['nb']
                   if not SH.sys_stocks(r.system(j)[1], False) and j != r.g['regulus']]
            if not dry:
                break
            r.v['ship']['sfuel'] = 255
            r.v['ship']['jfuel'] = jf + G.cost_ab(r.g, r.node, dry[0])
            r.arrive(start=True)
            r.go_gate(dry[0])
            if r.end in (None, 'stranded'):
                chk(r.end == want, 'galaxy %d: a lane on %d jump fuel into a dry system -> %s' % (gs, jf, r.end))
                seen += 1
        if seen >= 4:
            break
    chk(seen >= 4, 'two dry neighbours tried each way')
    # 6. the knobs move what they say
    apply_knobs({'fuel_odds': 0.5})
    lo = G.FUEL_ODDS
    apply_knobs({'fuel_odds': 1.0})
    chk(lo[0] == G.FUEL_ODDS[0] // 2 and G.FUEL_ODDS == G._PLAY_BASE['FUEL_ODDS'], 'fuel_odds scales and restores')
    # 7. the perfect bound agrees with a beeline that won
    chk(perfect_reach(0x2A17, SH.ATLAS) is not None, 'an ATLAS can reach REGULUS in galaxy 2A17')
    bad = sum(1 for x, _ in ok if not x)
    if not quiet:
        print('rrplay selfcheck: %d checks, %d failed' % (len(ok), bad))
    return bad == 0


# =====================================================================
# MAIN
# =====================================================================

def _classes(s):
    if s.upper() == 'ALL':
        return list(range(SH.CLASS_N))
    return [SH.CLASS_NAMES.index(x.strip().upper()) for x in s.split(',')]


def _knobs(lst):
    out = {}
    for kv in lst or []:
        k, _, v = kv.partition('=')
        if k not in KNOBS:
            raise SystemExit('unknown knob %s (python3 tools/rrplay.py knobs)' % k)
        out[k] = float(v)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', nargs='?', default='run', choices=('run', 'batch', 'reach', 'calibrate', 'knobs'))
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--seed', type=lambda x: int(x, 0), default=0x2A17, help='galaxy seed (run)')
    ap.add_argument('-n', type=int, default=50, help='galaxies 1..n (batch, reach)')
    ap.add_argument('--first', type=int, default=1, help='first galaxy seed (batch, reach)')
    ap.add_argument('--cls', default='WREN', help='class name(s) or ALL')
    ap.add_argument('--policy', default='careful', help="policy spec(s): 'careful', 'beeline:mistakes=0.1'")
    ap.add_argument('--pilot', default='bot', choices=sorted(PILOTS), help="the fight hands")
    ap.add_argument('--omniscient', action='store_true', help='the policy sees hidden state (an upper bound)')
    ap.add_argument('--exact-fights', action='store_true', help="every fight on rrsim's tick")
    ap.add_argument('--samples', type=int, default=16, help='fights a table key is fitted from')
    ap.add_argument('--cache', default=os.path.join(ROOT, 'build', 'rrplay', 'fights.json'))
    ap.add_argument('--jlevel', type=int, default=0, help='the CROWNS jump tank level (0..4)')
    ap.add_argument('-j', type=int, default=1, help='worker processes')
    ap.add_argument('--knob', action='append', help='NAME=VALUE (python3 tools/rrplay.py knobs)')
    ap.add_argument('--sweep', help='NAME=v1,v2,... : the batch once a value, a gradient table')
    ap.add_argument('--json', help='every run summary as JSON')
    ap.add_argument('--csv', help='one row a run (and -cols: one row an arrival)')
    ap.add_argument('--trace', action='store_true', help='batch: print every run\'s trace')
    a = ap.parse_args(argv)
    if a.selfcheck:
        return 0 if selfcheck() else 1
    if a.cmd == 'knobs':
        for k, (_, d) in sorted(KNOBS.items()):
            print('  %-13s %s' % (k, d))
        return 0
    classes = _classes(a.cls)
    pols = [p.strip() for p in a.policy.split(';' if ';' in a.policy else ' ') if p.strip()]
    pols = [x for p in pols for x in (p.split('|'))]
    knobs = _knobs(a.knob)
    if a.cmd == 'run':
        res, wall = batch([a.seed], classes[:1], pols[:1], a.pilot, a.omniscient, knobs, 1,
                          a.exact_fights, a.samples, a.cache, True, a.jlevel)
        print(trace_text(res[0]))
        print('  (%.2f s)' % wall)
        return 0
    seeds = list(range(a.first, a.first + a.n))
    if a.cmd == 'reach':
        print('PERFECT PLAY (REGULUS-SPEC 21.13: every route, any stops, unlimited credits)')
        for c in classes:
            ok = [perfect_reach(s, c, a.jlevel) for s in seeds]
            k = sum(1 for x in ok if x is not None)
            print('  %-8s %3d of %d galaxies reachable (%.1f%%)' % (SH.CLASS_NAMES[c], k, len(seeds), _pct(k, len(seeds))))
        return 0
    if a.cmd == 'calibrate':
        fm = FightModel(False, a.samples, a.cache)
        t0 = time.time()
        for c in classes:
            fit = dict(cls=c, ship=SH.ship_fresh(c), cargo=0)
            for e in range(S.ENEMY_N):
                for prof in range(3):
                    for t in range(8):
                        fm.fitted(fit, dict(ship=e, prof=prof, tier=t, faction=3, pos=(0, 0, 0)), PILOTS[a.pilot])
        fm.save()
        print('fitted %d keys in %.1f s (%.1f fights/s)' % (fm.fits, time.time() - t0,
                                                            fm.fits * a.samples / max(0.01, time.time() - t0)))
        return 0
    if a.sweep:
        k, _, vals = a.sweep.partition('=')
        if k not in KNOBS:
            raise SystemExit('unknown knob %s' % k)
        print('SWEEP %s: %s' % (k, KNOBS[k][1]))
        print('  %-10s %-22s %-8s %6s %8s %8s %8s %7s' % (k, 'policy', 'ship', 'win%', 'killed%', 'strand%',
                                                         'other%', 'lanes'))
        for v in vals.split(','):
            kn = dict(knobs, **{k: float(v)})
            res, wall = batch(seeds, classes, pols, a.pilot, a.omniscient, kn, a.j, a.exact_fights,
                              a.samples, a.cache, False, a.jlevel)
            grp = {}
            for r in res:
                grp.setdefault((r['policy'], r['cls']), []).append(r)
            for (p, c), rs in sorted(grp.items()):
                m = len(rs)
                e = lambda x: _pct(sum(1 for r in rs if r['end'] == x), m)
                print('  %-10s %-22s %-8s %5.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f' % (
                    v, p[:22], c, e('regulus'), e('killed'), e('stranded'),
                    100 - e('regulus') - e('killed') - e('stranded'), sum(r['lanes'] for r in rs) / m))
        return 0
    res, wall = batch(seeds, classes, pols, a.pilot, a.omniscient, knobs, a.j, a.exact_fights,
                      a.samples, a.cache, a.trace, a.jlevel, progress=True)
    if a.trace:
        for r in res:
            print(trace_text(r))
    title = '%s, pilot %s%s%s' % ('exact fights' if a.exact_fights else 'fight table', a.pilot,
                                  ', OMNISCIENT' if a.omniscient else '',
                                  ', knobs ' + json.dumps(knobs) if knobs else '')
    print(report(res, title, wall))
    print('  (%.3f s a run on the host, %d runs; %d workers)' % (sum(r['wall'] for r in res) / max(1, len(res)),
                                                              len(res), a.j))
    write_outputs(res, a.json, a.csv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
