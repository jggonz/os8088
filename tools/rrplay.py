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
           actions (greyed, act): the station's hail, the parley, a mission's
           offer and steps, an encounter's and a site's talk
  rrmsn    MISSIONS (24): the station's BOARD, an offer's pay and place, the
           LOG (accept, advance, lapse, depart, abandon), STANDING
  rrenc    the run's POOL (ram_load over the shipped pack), THE ARRIVAL
           EVENT (poi_entry, fire_values, fire_spawn), a record's talk
  rrsite   SITES (22): entry, found at an anchor, arrive, take_spent - the
           FUEL CACHE among them
  rrship   (and since 2026-12-13) TRADE by role on the run's block
           (here_market, here_deal, here_surface), contraband (dock_scanned,
           scan_apply, backroom_sale), OUTFIT's upgrades (outfit_take), the
           skim (skim_take), STRANDED's facts (strand_facts), the perks'
           start (run_start_terms) and the store (cat_buy)
  rrgal    (and) the award (meta_award: KEEPSAKE, MEMORIAL FUND), site_enter

    python3 tools/rrplay.py run   [--seed G] [--cls WREN] [--policy competent]
    python3 tools/rrplay.py campaign [-n 20] [--runs 3] [--policy 'novice competent'] [-j 4]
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
import rrmsn as M       # noqa: E402

VERSION = 4                     # (3: FIGHT_CAP 8000 -> 30000, the credits plan's round 3;
                                # 4: the missile rack in the fight table's key, RR_SIMVER 79)
TICKS_S = N.TICKS_S             # 36.41 ticks a second
DOCK_S = 25                     # ESTIMATE: seconds a person spends in a dock's menus
WORK_S = 15                     # ESTIMATE: seconds to slow beside a wreck or belt and take it
TALK_S = 10                     # ESTIMATE: a conversation read and answered
FIGHT_CAP = 30000               # ticks (13.7 min): a fight not over by then is a STALEMATE -
                                # the player drives off (ESCAPE_SPOOL) with what it took.
                                # (2026-12-14, REGULUS-CREDITS-PLAN round 3: 8,000 - 3.7 min -
                                # until then, and it was the BOT giving up: a stock WREN
                                # flown by the PERSON hands wins tier 5-7 fights at full hull
                                # in 8,000-19,000 ticks, so 8,000 called a fight being won a
                                # stalemate - most of round 2's "fled/escaped")
STEP_EATS = False               # (a MEASUREMENT knob, REGULUS-CREDITS-PLAN round 3) True: the
                                # guest before 23.5.5.1 - an ARRIVE step used up its place's
                                # encounter (rrplay modelled both firing until then)
END_TRIES = 3                   # the END MISSION's fight not won this often: the run STALLS
LANE_CAP = 80                   # lanes: a run that has wandered this far GIVES UP
ACT_CAP = 40                    # actions in one system before the run gives up there
MECHANICS = (
    # stations and the ship
    'dock', 'hail', 'barred', 'repair', 'repair_cells', 'rearm', 'refuel_jump', 'refuel_sub',
    'sell', 'sell_yard', 'buy', 'install', 'swap_weapon', 'upgrade', 'drive_upgrade',
    # fuel
    'sub_short', 'dry_out', 'adrift', 'gas_cloud', 'tanker', 'fuel_pirate', 'skim',
    # trade (28)
    'trade_buy', 'trade_sell', 'trade_made', 'trade_wanted', 'trade_needed', 'land', 'surface_sell',
    'surface_buy', 'dock_scan', 'seized', 'backroom', 'sting', 'contra_buy', 'intel_buy',
    # missions (24)
    'board', 'msn_take', 'msn_step', 'msn_done', 'msn_failed', 'msn_lapsed', 'msn_abandon',
    'regulus_sys',
    # encounters (23)
    'event', 'fight-event', 'hail-event', 'civil-event',
    # salvage, pods, breaches
    'salvage_wreck', 'salvage_belt', 'pod_pick', 'pod_full', 'breach',
    # fights
    'parley_seen', 'parley_pay', 'parley_cargo', 'parley_fight', 'fight', 'flee', 'fight_won',
    'fight_escaped', 'kill', 'weapon_drop', 'civil_seen',
    # the map
    'backtrack', 'scan_far', 'detour')


class Used(dict):
    """run.used: a mechanic's count, 0 for one never touched"""

    def __missing__(self, k):
        return 0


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

    def hands(self, seed, flee=False):
        """`flee`: THE FLIGHT - the same stick turned AWAY (yaw and pitch
        swapped), the throttle open, no fire: the player running for
        rrsim's break range (RES_P_ESCAPED). MODELLED: nobody scripted a
        flight for the guest; the tick that judges it is exact."""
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
            if flee:
                t = w & turn
                w &= ~(turn | fire | S.IN_THR_DN)
                w |= S.IN_THR_UP
                w |= (S.IN_YAW_R if t & S.IN_YAW_L else 0) | (S.IN_YAW_L if t & S.IN_YAW_R else 0)
                w |= (S.IN_PITCH_DN if t & S.IN_PITCH_UP else 0) | (S.IN_PITCH_UP if t & S.IN_PITCH_DN else 0)
                if not t & (S.IN_YAW_L | S.IN_YAW_R):
                    w |= S.IN_YAW_L         # (dead ahead: turn off the line)
            last[0] = w
            return w
        return f


class HumanPilot(Pilot):
    """rrsim's HUMAN REFERENCE PILOT (REGULUS-SPEC 26.12: the lag, the
    prediction, the hysteresis and the input rate fitted to the owner's
    recordings) as the hands - `aim` and `lapse` a rookie's errors on top
    (a decision's stick wrong, its fire missed), drawn each `react` ticks"""

    def __init__(self, aim=0.0, lapse=0.0, react=12):
        Pilot.__init__(self, react, aim, lapse)

    def key(self):
        return 'H.a%g.l%g' % (self.aim, self.lapse)

    def make(self):
        return S.Human()

    def hands(self, seed, flee=False):
        hum = self.make()
        base = Pilot.hands(self, seed, flee)          # (the flight's stick: the bot's turned)
        rng = Rng(seed ^ 0x6A11)
        turn = S.IN_YAW_L | S.IN_YAW_R | S.IN_PITCH_UP | S.IN_PITCH_DN
        fire = S.IN_FIRE1 | S.IN_FIRE2
        last = [0, -1]

        def f(st):
            if flee:
                return base(st)
            w = hum(st)
            if st.tick // self.react != last[1]:
                last[1] = st.tick // self.react
                last[0] = 0
                if self.aim and rng.chance(self.aim):
                    last[0] |= 1
                if self.lapse and rng.chance(self.lapse):
                    last[0] |= 2
            if last[0] & 1:
                w = (w & ~turn) | S.IN_YAW_L
            if last[0] & 2:
                w &= ~fire
            return w
        return f


class PersonPilot(HumanPilot):
    """rrsim's PERSON (REGULUS-SPEC 26.17: key presses held over ticks, a
    person's reaction, the ship as the deadband, only what the screen shows -
    so a fast turn OVERSHOOTS) as the hands; `aim` and `lapse` as HumanPilot's"""

    def key(self):
        return 'P.a%g.l%g' % (self.aim, self.lapse)

    def make(self):
        return S.Person()


def conserve_input(st, inp):
    """(REGULUS-CREDITS-PLAN round 3) A CONSERVATIVE player's missiles and
    flares on top of any hands: the ALT (a missile) only when it is likely
    to LAND - the enemy has no flare left (its flares decoy DECOY_E/256 of
    what chases it) - or to FINISH the fight (the enemy's shield + hull at
    most the rack's rounds x the missile's damage), and never the rack's
    last round but for a finish (a reserve); a flare only when an enemy
    missile is actually inbound (within 1,200 hu, not decoyed: rrsim's bot's
    own test) - not whenever one is in the air"""
    if inp & S.IN_FIRE2:
        w = st.pstat.w[1]
        if w.kind & 7 == S.WK_MSL:
            finish = st.ehull + st.eshield <= w.dmg * st.pammo[1]
            if not (finish or (not st.eflare and st.pammo[1] > 1)):
                inp &= ~S.IN_FIRE2
    if inp & S.IN_FLARE:
        if not any(b.life and b.flags & S.FK_MSL and b.flags & S.FK_ENEMY and not b.flags & S.FK_DECOY
                   and max(abs(b.pos[c] >> 8) for c in range(3)) < 1200 for b in st.bolt):
            inp &= ~S.IN_FLARE
    return inp


class ConservePilot(Pilot):
    """Any pilot's hands with conserve_input's missile and flare discipline"""

    def __init__(self, base):
        Pilot.__init__(self, base.react, base.aim, base.lapse)
        self.base = base

    def key(self):
        return self.base.key() + '.C'

    def hands(self, seed, flee=False):
        f = self.base.hands(seed, flee)
        return lambda st: conserve_input(st, f(st))


PILOTS = {'bot': Pilot(4, 0, 0), 'ace': Pilot(6, 0.05, 0.05), 'good': Pilot(8, 0.15, 0.1),
          'average': Pilot(10, 0.25, 0.2), 'novice': Pilot(14, 0.4, 0.35),
          'human': HumanPilot(), 'rookie': HumanPilot(0.1, 0.15),
          'person': PersonPilot(), 'greenhorn': PersonPilot(0.1, 0.15)}
PILOTS['person-c'] = ConservePilot(PILOTS['person'])     # (round 3: missiles when they land)


def fit_of(run):
    """The ship as a fight takes it: class, record, cargo mass."""
    return dict(cls=run.cls, ship=run.v['ship'], cargo=SH.hold_mass(run.v['hold'], run.v.get('arm')),
                jink=SH.has_perk(run.blk, SH.PK_JINK))      # (15.10.3: the perk JINK)


def fight_exact(fit, en, pilot, seed, full=False, alt=None):
    """ONE FIGHT on rrsim's tick: a SYSTEM flight (no local object), the
    player's DERIVED ship (rrship.derive_fields of the record's cleaned fit,
    its cargo's load factor) with the record's hull, racks and flares and
    full shields and energy (they recharge between encounters), the enemy's
    spawn record as NAV writes it (pick_enemy's ship byte, its profile, its
    tier, intercept_spawn's place); the pilot's hands and rrsim's utility
    keys and burn, until a result or FIGHT_CAP. `full`: the record's hull,
    racks and flares replaced by the class's full (the table's samples);
    `alt` (RR_SIMVER 79) the ALT rack's rounds over that - the table keys a
    MISSILE rack by what is left in it (alt_left), so a player who fired
    both missiles flies the next fight without them until a REARM.
    -> dict(res, hull0, hull, ticks, ammo [2] used, flares used)"""
    sh = fit['ship']
    st = S.new_system(SH.CLASS_NAMES[fit['cls']].lower(), seed, kind=0)
    parts, upg, utils = SH.ship_clean(sh)
    d = SH.derive_fields(fit['cls'], parts, fit['cargo'], upg, utils)
    if fit.get('jink'):                     # (RR_SIMVER 72) the block's PSP_JINK, as
        d['profile'] = d.get('profile', 0) | S.PSP_JINK     # rrship.derive_ship sets it
    S.set_stat(st.pstat, d)
    ps = st.pstat
    st.pshield, st.penergy = ps.shield_max, ps.energy_max
    if full:
        st.phull, st.pammo, st.pflare = ps.hull_max, [ps.w[0].ammo, ps.w[1].ammo], ps.flares
        if alt is not None:
            st.pammo[1] = min(alt, st.pammo[1])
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
    hands = pilot.hands(seed, flee=en.get('flee'))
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

    JUDGE = 6                   # samples a policy's look at a fight is fitted from

    def __init__(self, exact=False, samples=16, path=None):
        self.exact, self.samples, self.path = exact, samples, path
        self.judge = min(samples, self.JUDGE)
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

    @staticmethod
    def alt_left(fit):
        """(RR_SIMVER 79; the owner: "a full rack each fight is not the real
        state") the ALT rack's rounds as the run holds them when the alt is
        a MISSILE mount - the fight table's key and the sample's start - or
        None (a beam, a gun's rounds: the class's full, as before)"""
        f = SH.mount_now(dict(cls=fit['cls'], ship=fit['ship']), SH.PS_ALT)
        if not f or SH.WEAPONS[f[0]]['form'] != SH.WT_MSL:
            return None
        return min(fit['ship']['ammo'][1], 255)

    def key(self, fit, en, pilot):
        parts, upg, utils = SH.ship_clean(fit['ship'])
        a = self.alt_left(fit)
        return ('a%d|' % a if a is not None else '') + '%d|%s|%s|%s|c%d|e%d.%d.t%d|%s' % (
            fit['cls'], ','.join(map(str, parts)), ','.join(map(str, upg)),
            ','.join(map(str, utils)), min(fit['cargo'], 255) >> 5, en['ship'], en['prof'],
            en['tier'], pilot.key()) + ('|E' if en.get('engage') else '') + (
            '|J' if fit.get('jink') else '') + ('|F' if en.get('flee') else '')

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

    def fitted(self, fit, en, pilot, n=None):
        n = n or self.samples
        k = self.key(fit, en, pilot) + ('|n%d' % n if n != self.samples else '')
        if k not in self.table:
            self._sync()
        if k not in self.table:
            t0 = time.time()
            rows = []
            base = h32('fit', k)
            for i in range(n):
                sd = (base + i * 7919) & 0xFFFF or 1
                e = dict(en, pos=N.intercept_spawn((base >> 8) + i * 37 & 255))
                r = fight_exact(dict(fit, cargo=fit['cargo'] & ~31), e, pilot, sd, full=True,
                                alt=self.alt_left(fit))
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
        rows = self.fitted(fit, en, pilot, self.judge)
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

def _ftalks():
    """rrtalk.faction_talks(), read once a process (it parses the talks)"""
    if 'ft' not in _ENC:
        _ENC['ft'] = TK.faction_talks()
    return _ENC['ft']


def talk_start(name):
    """(topic, start node) of a talk of the topic store by name (rrtalk's
    TOPIC and START, which read the talks: once a name a process)"""
    if ('s', name) not in _ENC:
        _ENC[('s', name)] = (TK.TOPIC(name), TK.START(name))
    return _ENC[('s', name)]


def _topic_nodes(topic):
    return TK._TN.get(topic) or TK._TN.setdefault(topic, TK.topic_nodes(topic))


def talk_ways(start, topic, ctx, depth=8, limit=48, nodes=None, share=()):
    """Every way through a talk from node `start` (topic `topic`) with the
    context `ctx` (rrtalk.ctx_new's): the keys, the context at the end (its
    credits, hold, ship as the choices' actions left them) and the outcome
    (rrtalk.ENDS: 'dock', 'fight', 'leave'; None the talk ended without
    one). A greyed choice is not taken (rrtalk.greyed, the guest's
    refusal); a node already on the way is not re-entered. Each way is what
    rrtalk.play gives for its keys (the selfcheck holds that). `nodes`: a
    set's chunk's nodes (an encounter's or a mission's talk, enc_nodes)
    instead of a topic's; `share`: objects every way shares rather than
    copies (the galaxy)."""
    if nodes is None:
        nodes = _topic_nodes(topic)
    out = []
    memo0 = {id(x): x for x in share}

    def walk(cur, c, keys, seen):
        if len(out) >= limit or len(keys) >= depth:
            return
        for k, ch in enumerate(nodes[cur]['choices'], 1):
            if TK.greyed(c, ch):
                continue
            c2 = copy.deepcopy(c, dict(memo0))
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
# THE CONTENT: REGULUS.ENC's pack, the run's POOL, a record's talk
# (rrenc's own builder and roll - the guest's bytes, not a copy)
# =====================================================================

_ENC = {}


def _enc_fingerprint():
    h = hashlib.sha1()
    for m in ('rrenc.py', 'rrtalk.py', 'rrmsn.py', 'rrtext.py'):
        with open(os.path.join(HERE, m), 'rb') as f:
            h.update(f.read())
    d = os.path.join(ROOT, 'apps', 'regulus', 'art', 'encounters')
    for fn in sorted(os.listdir(d)):
        if fn.endswith('.txt'):
            with open(os.path.join(d, fn), 'rb') as f:
                h.update(fn.encode() + f.read())
    return h.hexdigest()[:12]


def enc_pack(cache=True):
    """REGULUS.ENC's bytes as the build ships them (rrenc.ship_pack, ~3 s),
    cached in build/rrplay/enc-<fingerprint>.bin: the encounter texts and
    the builders fingerprinted, so a content change rebuilds it."""
    if 'raw' in _ENC:
        return _ENC['raw']
    import rrenc as E
    path = os.path.join(ROOT, 'build', 'rrplay', 'enc-%s.bin' % _enc_fingerprint())
    raw = None
    if cache and os.path.exists(path):
        with open(path, 'rb') as f:
            raw = f.read()
    if raw is None:
        raw = E.ship_pack()
        if cache:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + '.tmp', 'wb') as f:
                f.write(raw)
            os.replace(path + '.tmp', path)
    _ENC['raw'] = raw
    return raw


def run_pool(gseed, g, known):
    """THE RUN'S POOL (rrenc.ram_load: the run-start roll over the shipped
    pack, RUN_BUDGET, the pilots known) -> [record dict + 'raw' its 16
    bytes, 'name' a mission header's NAME]. A pure function of the galaxy
    and `known`: what the guest loads for this run."""
    import rrenc as E
    raw = enc_pack()
    ld = E.ram_load(gseed, g, raw, E.RUN_BUDGET, known)
    pool, nth = [], {}
    for pi, r in enumerate(ld['pool']):
        x = dict(r, raw=bytes(E.pool_rec(ld, pi)))      # (23.20: out of its segment)
        if r['trig'] == E.TRIG_MISSION:
            k = nth.get(r['set'], 0)
            nth[r['set']] = k + 1
            try:
                x['name'] = E.set_by(r['set'])['msns'][k]['name']
            except (StopIteration, IndexError, KeyError):
                x['name'] = 'SET%d.%d' % (r['set'], k)
        pool.append(x)
    return pool


def enc_nodes(sid, chunk):
    """The packed nodes of set `sid`'s chunk `chunk` - what a record's
    (ER_CHUNK, ER_NODE) names: rrenc.set_talks, chunk_talks and chunk_ids,
    each node through rrtalk.node_bytes / read_node as the guest reads it."""
    k = ('n', sid, chunk)
    if k not in _ENC:
        import rrenc as E
        if ('c', sid) not in _ENC:
            _ENC[('c', sid)] = E.chunk_talks(E.set_talks(E.set_by(sid)))
        ch = _ENC[('c', sid)]
        talks = ch[chunk] if chunk < len(ch) else []
        ids = E.chunk_ids(talks)
        _ENC[k] = {ids[(t['name'], nd['name'])]: TK.read_node(TK.node_bytes(t, nd, ids), 0)
                   for t in talks for nd in t['nodes']}
    return _ENC[k]


class PMsn(M.Run):
    """rrmsn.Run as a talk's context carries it: a talk's ways each copy the
    LOG, the stations' records and the sites - never the pool or the galaxy."""

    def __deepcopy__(self, memo):
        c = copy.copy(self)
        c.m, c.sites, c.bmask = bytearray(self.m), bytearray(self.sites), bytearray(self.bmask)
        c.said = list(self.said)
        c.pending = copy.deepcopy(self.pending)
        return c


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
        if i == r.node or i in r.visited or r.intel[i] & G.IN_STATS:   # (25.2.1: HEARD too)
            f = SH.facts_get(r.facts, i)            # (None: no record yet)
            fu = (f[0] >> 2) & 3 if f else 0
            if fu:
                return 1.0 if fu == SH.FA_SOLD else 0.0
        if i in self.scanned():         # (15.10.4: FUEL ATLAS - truer odds)
            return G.scan_values(r.g, i, atlas=bool(SH.run_upf(r.blk) & SH.UPF_ATLAS))[10] / 100.0
        return self.PRIOR_FUEL


# =====================================================================
# THE RUN
# =====================================================================

class Run(object):
    """One run: the state the models keep (the run view rrship's station
    code takes - cls, ship, hold, credits, arm - the stations' table, the
    facts), the place (node, POI or point), the counters and the trace."""

    def __init__(self, gseed, cls, policy, fm, seed=1, meta=None, picks=(), pilot=None,
                 omniscient=False, knobs=None, trace=False, bg=0, missions=True):
        self.gseed, self.cls, self.policy, self.fm = gseed, cls, policy, fm
        self.pilot = pilot or PILOTS['bot']
        self.knobs = knobs or {}
        self.meta = meta if meta is not None else SH.meta_new()
        self.picks, self.bg = tuple(picks), bg
        self.g, blk, rec = SH.new_run(cls, bg, gseed, self.meta, picks=picks)
        # THE RUN BLOCK (rrship/rrgal's own layout): the models that read a
        # RUN block (the trade engine, the skim, the award) read THIS one -
        # the stations' records, the trade records and the stamps live here;
        # the ship, hold, credits and counters are written in by sync()
        self.blk = bytearray(blk)
        v = SH.run_view(blk)
        self.v = dict(cls=cls, ship=v['ship'], hold=v['hold'], credits=v['credits'] +
                      self.knobs.get('credits_add', 0), arm=v['arm'], spare=v['spare'])
        self.jlevel = self.blk[SH.run3_at('run_perks') + 3]     # (15.10.4: the run's level)
        self.rng = Rng(h32('run', gseed, cls, policy.name, seed))
        self.facts = bytes(SH.FACTS_BYTES)
        self.vmap = {}                  # node -> WHERE YOU HAVE BEEN bits (RRRN_VMAP)
        self.sites = self.knobs.get('sites', 1) != 0     # (22: the systems' SITES)
        self._gen, self.anchors = {}, {}
        self.missions = missions
        o = SH.run3_at('run_msn')
        self.pool = run_pool(gseed, self.g, SH.run_known(self.meta, bg)) if missions else []
        self.msn = PMsn(self.g, gseed, self.pool, block=bytearray(self.blk[o:o + M.MSN_BYTES]),
                        sites=bytearray(self.blk[SH.run3_at('run_sites'):SH.run3_at('run_sites') + 80]),
                        here=self.g['home'], rec=bytearray(rec))
        self.msn.con = SH.has_perk(self.blk, SH.PK_CON)
        self.pguar = self.blk[SH.run3_at('run_pguar')]     # (23.18.7) the guaranteed meeting
        if self.knobs.get('pg', 1) == 0:                    # (the knob: the run before it)
            self.pguar = self.blk[SH.run3_at('run_pguar')] = 0
        self.pgsel = 0                  # RRRN_PGSEL: its card | its POI << 3
        self.pmeet = 0                  # (23.18) RRRN_PMEET: the pilots met this run
        self.meets = []                 # ...each meeting had: (node, card, 'enc'|'msn', guaranteed)
        self.mlog = []                  # the missions' story: (event, name, detail)
        self.mpay = 0
        self.node, self.prev = self.g['home'], None
        self.visited = {self.node}
        self.know = Know(self, omniscient)
        self.ticks, self.est_s, self.lanes, self.kills, self.jumps = 0, 0.0, 0, 0, 0
        self.used = Used(dict.fromkeys(MECHANICS, 0))
        self.kdrops = []                    # (tier, item) a kill pod's, in order (12.7.5.6)
        self.fights, self.cols, self.sys_log = [], [], []
        self.bought, self.wanted = {}, {}
        self.trace = trace
        self.end = self.end_why = None
        self._sys = {}
        self.spent = dict(fuel=0, repair=0, rearm=0, market=0, fit=0, parley=0, talk=0, fines=0,
                          goods=0, crowns_kit=0)
        self.earned = dict(sell=0, talk=0, goods=0, salvage=0)
        # (2026-12-13, the mission fuel pass) THE JUMP FUEL LEDGER, in units:
        # bought at a station, granted by a MISSION's talk (an offer's or a
        # step's), by any other talk (an event, a site, a hail), burnt on
        # lanes - the run's and each column's (jfcol[col])
        self.jfl = dict(buy=0, msn=0, other=0, lanes=0)
        self.jfcol = {}
        self.salvage_cr, self._mdone, self.end_tries = 0, 0, 0
        self.intel = [0] * 32
        self.trades = []                # (node, good, units, CR paid, CR got)
        self.held = {}                  # good -> [units, CR paid] (what the hold cost)
        self.seen_bids = {}             # good -> {(node, poi): the bid a market showed}
        self.min_cr = self.v['credits']

    # --- the RUN block ------------------------------------------------------
    @property
    def tbl(self):
        """run_stns (rrship.stnrec_*): the stations' and places' run records"""
        a = SH.run3_at('run_stns')
        return bytes(self.blk[a:a + SH.STNREC_BYTES])

    @tbl.setter
    def tbl(self, t):
        a = SH.run3_at('run_stns')
        self.blk[a:a + SH.STNREC_BYTES] = t

    def _bm(self):
        a = SH.run3_at('run_bmask')
        return a, a + SH.BMASK_BYTES

    def msn_in(self):
        """the mission model reads the block's stations and taken rows"""
        a, b = self._bm()
        self.msn.stns, self.msn.bmask = self.tbl, bytearray(self.blk[a:b])
        self.msn.here = self.node
        self.msn.rec = bytearray(self.system(self.node)[1])
        self.msn.vis = self.vmap.get(self.node, 0)
        self.msn.at = getattr(self, 'atpoi', None)  # (24.4.4.2) NAV's HERE

    def msn_out(self, m=None):
        """...and writes them back (m: a talk's copy of the model, adopted)"""
        if m is not None and m is not self.msn:
            self.msn.m, self.msn.sites, self.msn.bmask = m.m, m.sites, m.bmask
            self.msn.stns, self.msn.pending, self.msn.talk_slot = m.stns, m.pending, m.talk_slot
            self.msn.said = m.said
        a, b = self._bm()
        self.tbl = self.msn.stns
        self.blk[a:b] = self.msn.bmask

    def stand(self, f):
        return M.stand(self.msn.m, f) if 1 <= f <= 6 else 0

    def stands(self):
        return bytes(self.msn.m[M.O_STAND:M.O_STAND + 6])

    def sync(self, won=False):
        """The bot's state into the RUN block, as the guest keeps it: HERE,
        the lanes (RRRN_JUMPS), kills, the systems visited, the ship, the
        credits, the hold, the armoury, the mission block, REGULUS."""
        b = self.blk
        b[SH.run3_at('run_node')] = self.node
        vis = 0
        for i in self.visited:
            vis |= 1 << i
        struct.pack_into('<HHI', b, SH.run3_at('run_kills'), min(self.kills, 0xFFFF),
                         min(self.lanes, 0xFFFF), vis)
        a = SH.run3_at('run_ship')
        b[a:a + SH.SHIP_SIZE] = SH.ship_pack(self.sh)
        struct.pack_into('<I', b, SH.run3_at('run_credits'), max(0, min(SH.CR_MAX, self.v['credits'])))
        a = SH.run3_at('run_hold')
        b[a:a + 2 * SH.CELLS] = SH.hold_bytes(TK._cells(dict(hold=self.v['hold'])))
        if self.v.get('arm'):
            a = SH.run3_at('run_armoury')
            b[a:a + SH.ARM_SIZE * SH.ARMOURY_N] = SH.armoury_bytes(self.v['arm'])
        a = SH.run3_at('run_msn')
        b[a:a + M.MSN_BYTES] = self.msn.m
        for n, w in self.vmap.items():              # (17.12.1.4) WHERE YOU HAVE BEEN
            struct.pack_into('<H', b, SH.run3_at('run_vmap') + 2 * n, w & 0xFFFF)
        if won:
            fl, = struct.unpack_from('<H', b, SH.run3_at('run_flags'))
            struct.pack_into('<H', b, SH.run3_at('run_flags'), fl | G.RUNF_REGULUS)
        return b

    def stamp(self, node, rec):
        """NAV's fa_stamp at an arrival: the node's MARKET KEY and the stamps
        beside it (run_mkey, run_mkind, run_mnear, run_mplan - as rrgal.new_run
        stamps the home), so the trade engine (rrship.here_trade) reads it"""
        b = self.blk
        a = SH.run3_at('run_mkey') + 2 * node
        if struct.unpack_from('<H', b, a)[0] & SH.MK_VALID:
            return
        struct.pack_into('<H', b, a, SH.market_key(rec))
        b[SH.run3_at('run_mkind') + node] = SH.market_kinds(rec)
        b[SH.run3_at('run_mnear') + node] = SH.market_near(rec)
        b[SH.run3_at('run_mplan') + node] = SH.market_plan(rec)

    # --- the models' views -------------------------------------------------
    def set_record(self, i, rec):
        """HERE's record as NAV holds it: the generated one with its SITES
        appended (rrsite.enter / found), the dict rrnav flies re-read off it"""
        sy = G.parse_record(bytes(rec))
        ds = self.knobs.get('danger_scale')
        if ds is not None:
            sy['danger'] = min(255, int(sy['danger'] * ds))
            for z in sy['zones']:
                z['danger'] = min(255, int(z['danger'] * ds))
        self._sys[i] = (sy, bytes(rec))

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
        if self.sites:                              # (22.9) THE ENTRY: loud sites known,
            if self.node not in self._gen:          # the known ones appended
                self._gen[self.node] = rec
            rec2, blk2, anc = G.site_enter(bytes(self.blk), self._gen[self.node], self.node)
            self.blk = bytearray(blk2)
            self.anchors[self.node] = anc
            self.set_record(self.node, rec2)
            sy, rec = self.system(self.node)
        self.stamp(self.node, rec)                  # (NAV's fa_stamp, fa_back: 28.18.5)
        for j in SH.back_pend(self.blk, self.node):
            self.stamp(j, self.system(j)[1])
        self.facts = SH.facts_put(self.facts, self.node,
                                  SH.node_facts(rec, self.tbl, self.node, self.home()))
        self.chart()
        s = self.snap()
        self.cols.append(dict(col=nd['col'], tier=nd['tier'], **s))
        self.sys_log.append(dict(node=self.node, name=nd['name'], col=nd['col'], tier=nd['tier'],
                                 fac=F.WORDS[nd['faction']] if nd['faction'] < len(F.WORDS) else '?',
                                 inn=s, acts=[], fights=0))
        if not start:                               # (24.7) a lane's arrival: a counted
            self.msn_in()                           # mission loses a lane, at 0 LAPSED
            self.msn.arrive()
            self.msn_out()
            self.msn_said()
        if not start and self.node == self.g['regulus']:
            self.used['regulus_sys'] += 1
            if not self.end_active():               # (no END MISSION to fly: the old win)
                self.finish('regulus', 'REGULUS reached')
            return
        self.strand_test()

    def chart(self):
        """(25.2.1) ISKRA'S MAP - NAV's fa_chart at the arrival and the launch
        (rrship.chart_ahead): every neighbour not visited TOLD its facts and
        prices, IN_PEND ones stamped as in_resolve stamps them, so the map's
        facts (Know.fuel) read the truth there. Another pilot: nothing."""
        if self.bg != SH.CHART_BG:
            return
        ia = G.run_at('run_intel')
        b = bytearray(self.sync())
        for j in range(32):
            b[ia + j] |= self.intel[j]
        b2, _owed = SH.chart_ahead(bytes(b), self.node)
        for j in range(32):
            if b2[ia + j] & G.IN_PEND:
                sy, rec = self.system(j)
                self.stamp(j, rec)
                self.facts = SH.facts_put(self.facts, j, SH.node_facts(rec, self.tbl, j, self.home()))
            got = b2[ia + j] & ~G.IN_PEND & 0xFF
            self.intel[j] |= got
            self.blk[ia + j] |= got

    def strand_test(self):
        """THE STRANDED TEST (27.7, rrnav.stranded on rrship.strand_facts -
        NAV's nv_watch): the jump tank under the least lane out, every POI
        here been at, and no station with the units short left that the
        bank can pay for -> the run ends STRANDED"""
        if self.sh['jfuel'] >= G.cmin(self.g, self.node):
            return False
        sy, rec = self.system(self.node)
        f = SH.strand_facts(self.g, bytes(self.sync()), SH.record_sold(rec, self.tbl, self.node), self.node)

        class _NV(object):
            flags, jfuel = N.NVF_FUEL, self.sh['jfuel']
        if N.stranded(_NV(), f):
            nd = self.g['nodes'][self.node]
            self.finish('stranded', 'no jump fuel, none for sale, nothing left to look at (col %d tier %d)'
                        % (nd['col'], nd['tier']))
            return True
        return False

    def unvisited(self):
        """POIs here not yet been at (run_vmap): what still holds off STRANDED"""
        sy, _ = self.system(self.node)
        vm = self.vmap.get(self.node, 0)
        return [i for i in range(len(sy['pois'])) if not vm >> i & 1]

    def no_lane(self):
        """The tank short of every lane on (27.7): STRANDED when no station
        here has jump fuel left, BROKE when one has and the bank cannot pay
        for a unit; else the policy goes on (it can still buy)"""
        if self.sh['jfuel'] >= G.cmin(self.g, self.node):
            self.used['lane_refused'] += 1
            return
        self.used['lane_refused'] += 1
        if self.strand_test():
            left = [i for i in self.stations() if not self.station_plain(i)['svc'] & SH.SVC_JFUEL
                    and self.station_plain(i).get('jrem', 0) > 0]
            if left:                        # (stock there, the bank short of a unit)
                nd = self.g['nodes'][self.node]
                self.end = None
                self.finish('broke', 'broke: no credits for jump fuel (col %d tier %d)' % (nd['col'], nd['tier']))

    def end_active(self):
        """Slot 6's END MISSION is in the log (25.4: given at NEW RUN)"""
        return self.missions and M.active(self.msn.m, M.END_SLOT)

    def finish(self, why, detail):
        if self.end is None:
            self.end, self.end_why = why, detail
            if self.sys_log:
                self.sys_log[-1]['out'] = self.snap()
                self.sys_log[-1]['why'] = detail

    def in_system(self):
        for _ in range(ACT_CAP):
            if self.end is not None or self.strand_test():
                return
            a = self.policy.next_action(self)
            kind = a[0]
            if kind == 'gate':
                if self.sh['jfuel'] < G.cost_ab(self.g, self.node, a[1]):
                    self.no_lane()          # (the gate refuses: 18.20.1 - not an end
                    if self.end is not None:    # unless nothing here can fix it)
                        return
                    continue
                self.go_gate(a[1])
                return
            if kind in ('dock', 'work', 'visit', 'skim', 'land'):
                self.travel(a[1])
                if self.end is None and self.here == a[1]:
                    self.at_poi(a[1], docking=kind == 'dock')
                    if self.end is not None:
                        return
                    if kind == 'dock':
                        self.dock(a[1])
                    elif kind == 'work':
                        self.work(a[1])
                    elif kind == 'skim':
                        self.skim(a[1])
                    elif kind == 'land':
                        self.land(a[1])
            elif kind == 'abandon':
                self.abandon(a[1], a[2] if len(a) > 2 else 'policy')
            else:
                self.finish(a[1] if len(a) > 2 else 'gave_up', a[-1])
                return
        self.finish('gave_up', 'no way on from %s' % self.g['nodes'][self.node]['name'])

    # --- a subspace jump with the real interdiction ---------------------------
    def travel(self, dest):
        """Fly here -> POI `dest`: jump_step's own ticks and rolls; the sub
        fuel spent along the ease (17.8.1). A jump past the tank STARTS
        (17.8.2) - the policy decided to take it - and DROPS OUT where the
        tank runs dry: THE ROLL (rrnav.fuel_roll: drift, the gas cloud,
        distress and its beacon). An interception is a fight (or a parley,
        or a flight), then the jump again from where it dropped out."""
        if self.here == dest:
            return
        sy, _ = self.system(self.node)
        grace = 0
        for _ in range(12):
            cost, n = self.leg_cost(dest)
            if self.sh['sfuel'] < cost:
                self.used['sub_short'] += 1
                self.note('SUB FUEL TOO LOW for %s (%d of %d)' % (sy['pois'][dest]['name'],
                                                                  self.sh['sfuel'], cost))
            self.jumps += 1
            j = N.Jump(sy, list(self.P), dest, self.rng.u16() or 1, grace,
                       odds=N.odds_byte(self.cls, self.sh['util']))   # (WARHORN, HUSH)
            s0 = self.sh['sfuel']
            ev = None
            dry = False
            while ev is None:
                ev = j.tick()
                if s0 < cost and ev is None and (cost * (j.f >> 1)) >> 15 >= s0:
                    dry = True                  # (17.8.2) the tank at 0 short of arrival
                    break
            spent = cost if ev and ev[0] == 'arrive' else (cost * (j.f >> 1)) >> 15
            self.sh['sfuel'] = max(0, s0 - spent)
            self.ticks += N.JT_SPOOL + j.t + N.JT_DROP
            self.P = list(j.P)
            self.here = None
            if dry:
                self.sh['sfuel'] = 0
                self.dry_out(sy)
                if self.end is not None:
                    return
                grace = N.SEG_GRACE
                continue
            if ev[0] == 'arrive':
                self.here = dest
                return
            self.intercept(sy, ev, j)
            if self.end is not None:
                return
            grace = N.SEG_GRACE
            self.ticks += N.CHARGE_T

    def dry_out(self, sy):
        """17.8.2's DROP-OUT: one draw against the system's density and tier
        (rrnav.fuel_roll) - DRIFT ends the run ADRIFT (paid as a death); the
        GAS CLOUD's talk fills the tank; DISTRESS lights the beacon: under
        rrnav.tanker_odds THE TANKER (sub fuel at tanker_x the station's
        unit, as far as the bank goes), else THE PIRATE (FUEL's pirate_row:
        a fight, its kill pfuel + draw units of sub fuel)."""
        self.used['dry_out'] += 1
        o = N.fuel_roll(self.rng.u16() & 255, sy)
        self.note('DROP-OUT: %s' % o.upper())
        if o == N.FO_DRIFT:
            self.used['adrift'] += 1
            self.finish('adrift', 'ADRIFT: lost in subspace (col %d tier %d)' % (
                self.g['nodes'][self.node]['col'], sy['tier'] + 1))
            return
        if o == N.FO_GAS:
            self.used['gas_cloud'] += 1
            self.sh['sfuel'] = self.scap()
            self.est_s += TALK_S
            return
        self.est_s += TALK_S
        if (self.rng.u16() & 255) < N.tanker_odds(sy):
            self.used['tanker'] += 1
            unit = SH.FUEL['price_s'] * SH.FUEL['tanker_x']
            n = SH.afford(self.v['credits'], self.scap(), unit)
            self.v['credits'] -= n * unit
            self.spent['fuel'] += n * unit
            self.sh['sfuel'] = n
            self.ticks += SH.FUEL['tanker_t']
            self.note('TANKER: +%dS (%dCR)' % (n, n * unit))
            return
        self.used['fuel_pirate'] += 1
        w, fac, slot, prof = SH.FUEL['pirate_row']
        en = self.enemy(fac, 0, prof, slot)
        rec = self.fight_rec(en, sy, 'beacon')
        r = self.do_fight(en, rec)
        if r == 'won':
            self.sh['sfuel'] = min(self.scap(), SH.FUEL['pfuel'] +
                                   ((self.rng.u16() & 255) * SH.FUEL['pfuel_n'] >> 8))

    def enemy(self, fac, ship=0, prof=1, slot=1):
        """An interceptor or a record's ship: the hull row given, else the
        faction's ladder (rrnav.pick_enemy) at HERE's tier; its pilot
        (pilot_for); its place (intercept_spawn) - the bot's own seed"""
        sy, _ = self.system(self.node)
        tier = sy['tier']
        seed = self.rng.u16() | 1
        if not 1 <= fac < F.F_N:
            fac = F.F_SCW
        sb = ship if ship else N.pick_enemy(fac, tier, slot, seed)
        return dict(ship=sb, prof=prof & 3, tier=tier, faction=fac, pos=N.intercept_spawn(seed & 255),
                    pilot=N.pilot_for(fac, seed), slot=slot,
                    name=S.SHIP_NAMES[sb & S.SPAWN_CMASK] if (sb & S.SPAWN_CMASK) < len(S.SHIP_NAMES) else '?')

    def fight_rec(self, en, sy, why):
        fac = en['faction']
        return dict(col=self.g['nodes'][self.node]['col'], tier=sy['tier'], faction=fac,
                    fname=N.FACTIONS[fac] if fac < len(N.FACTIONS) else '?', enemy=en['name'],
                    zone=0, parley=False, why=why)

    def intercept(self, sy, ev, j):
        _, zi, row, r3 = ev
        fac = N.row_faction(row, sy)
        tier = sy['tier']
        ship = N.pick_enemy(fac, tier, row[2], j.seed)
        par = N.parley(fac, row[2], j.seed)
        en = dict(ship=ship, prof=row[3], tier=tier, faction=fac, pos=N.intercept_spawn(r3),
                  pilot=N.pilot_for(fac, j.seed), slot=row[2],
                  name=S.SHIP_NAMES[ship & S.SPAWN_CMASK] if (ship & S.SPAWN_CMASK) < len(S.SHIP_NAMES) else '?')
        rec = dict(col=self.g['nodes'][self.node]['col'], tier=tier, faction=fac,
                   fname=N.FACTIONS[fac] if fac < len(N.FACTIONS) else '?', enemy=en['name'],
                   zone=zi, parley=bool(par), why='intercept')
        if row[3] & S.SPAWN_CIVIL:          # (RR_SIMVER 49, REGULUS-SPEC 22.15.5)
            self.used['civil_seen'] += 1    # CIVIL_NOT_TARGET:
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
        self.do_fight(en, rec, flee=self.policy.on_intercept(self, en) == 'flee')

    def do_fight(self, en, rec, flee=False):
        """A fight (or a FLIGHT: the hands turn away and run for ESCAPE range
        - rrsim's player escape, 'escaped') on rrsim's tick or the table;
        its hull, racks and flares taken; breaches; a kill's pod -> the
        result word ('lost' ends the run)"""
        sy, _ = self.system(self.node)
        if flee:
            en = dict(en, flee=True)
            self.used['flee'] += 1
        self.sys_log[-1]['fights'] += 1
        self.used['fight'] += 1
        r = self.fm.fight(fit_of(self), en, self.pilot, self.rng)
        self.ticks += r['ticks']
        rec.update(res=r['res'], took=r['hull0'] - r['hull'], ticks=r['ticks'], flee=bool(flee))
        self.fights.append(rec)
        self.note('%s %s %s t%d (%s): %s, hull %d->%d, %.0f s' % (
            'FLEE' if flee else 'FIGHT', rec['fname'], en['name'], en['tier'] + 1, rec.get('why', ''),
            r['res'], r['hull0'], r['hull'], r['ticks'] / TICKS_S))
        if r['res'] == 'lost':
            self.finish('killed', 'killed by %s %s (col %d tier %d)' % (rec['fname'], en['name'],
                                                                      rec['col'], en['tier'] + 1))
            return 'lost'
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
            ship = en['ship']
            model = S.ENEMY_SHIPS[S.SHIP_NAMES[ship & S.SPAWN_CMASK]]["model"] if (ship & S.SPAWN_CMASK) < len(S.SHIP_NAMES) else None
            it, n = SH.kill_cargo(self.rng.u16(), SH.LOOT_KILL | min(en['tier'], 7), model)
            self.kdrops.append((min(en['tier'], 7), it))
            if it >= SH.I_ARMOURY or SH.ITEMS[it]['flags'] & SH.ITF_WEAPON:
                self.used['weapon_drop'] += 1
            if self.policy.pick_pod(self, it, n):
                self.put(it, n, 'pod')
        elif r['res'] in ('escaped', 'stalemate'):
            self.used['fight_escaped'] += 1
        return r['res']

    def parley_ways(self, fac, tier):
        _, par = _ftalks()[fac if fac < F.F_N else F.F_SCW]
        c = TK.ctx_new(credits=self.v['credits'], hold=list(self.v['hold']), cls=self.cls,
                       ship=copy.deepcopy(self.sh), arm=self.v.get('arm'), v=[N.DEMAND[tier], 0],
                       docked=False, jfuel=self.sh['jfuel'],
                       # (20.14) the roll's dice and mods: the run's own
                       gseed=self.gseed, here=self.node, jumps=self.lanes,
                       kills=self.kills, tier=tier)
        return talk_ways(par, 'PARLEY', c)

    # --- a talk: any record's, by the reference's own ops -----------------------
    def talk_ctx(self, docked, **kw):
        sh = self.sh
        sy, _ = self.system(self.node)
        c = TK.ctx_new(credits=self.v['credits'], hold=list(self.v['hold']), cls=self.cls,
                       ship=copy.deepcopy(sh), arm=self.v.get('arm'), docked=docked,
                       jfuel=sh['jfuel'], sfuel=sh['sfuel'], jcap=self.jcap(), scap=self.scap(),
                       mask=self.mask(), hdmg=sh['hdmg'], gal=self.g, gseed=self.gseed,
                       here=self.node, visited=set(self.visited), intel=list(self.intel),
                       jumps=self.lanes, kills=self.kills, tier=sy['tier'], msn=self.msn,
                       hull_max=self.hull_max(), putil=SH.ship_putil(sh))
        c.update(kw)
        return c

    def jf_add(self, k, n):
        """The jump fuel ledger: n units under k, the run's and the column's"""
        self.jfl[k] += n
        col = self.g['nodes'][self.node]['col']
        d = self.jfcol.setdefault(col, dict(buy=0, msn=0, other=0, lanes=0))
        d[k] += n

    def talk_apply(self, c, kind=None):
        """A way's context back into the run: the bank, the hold, the
        armoury, the ship and both tanks, a HURT in flight (% of the hull,
        never the last point: rrsim.apply_hurt's rule, MODELLED), the intel,
        the mission model"""
        gain = c['credits'] - self.v['credits']
        if gain > 0:
            self.earned['talk'] += gain
        elif gain < 0:
            self.spent['talk'] += -gain
        self.v['credits'] = c['credits']
        self.v['hold'] = TK._cells(c)
        if c.get('arm'):
            self.v['arm'] = c['arm']
        sh = c['ship']
        jf0 = self.sh['jfuel']
        sh['jfuel'] = max(0, min(self.jcap(), c.get('jfuel', sh['jfuel'])))
        if sh['jfuel'] > jf0:               # (the ledger: a grant, by whose talk)
            mine = kind in ('offer', 'step')
            self.jf_add('msn' if mine else 'other', sh['jfuel'] - jf0)
            if mine:
                self.note('MISSION FUEL +%dJ' % (sh['jfuel'] - jf0))
        sh['sfuel'] = max(0, min(self.scap(), c.get('sfuel', sh['sfuel'])))
        if c.get('outcome') == 'fillsub':
            sh['sfuel'] = self.scap()
        if not c.get('docked') and c['hurt'][0]:
            sh['hull'] = max(1, sh['hull'] - self.hull_max() * c['hurt'][0] // 100)
        self.v['ship'] = sh
        if c.get('intel') is not None:
            self.intel = list(c['intel'])
        if c.get('msn') is not None:
            self.msn_out(c['msn'])
        new = c.get('pmeet', 0) & ~self.pmeet   # (23.18) `unlock`: the card MET
        if new:
            self.pmeet |= new
            for card in range(1, 8):
                if new >> card & 1:
                    pg = bool(self.pguar & G.PG_USED and self.pgsel & 7 == card)
                    self.meets.append((self.node, card, kind, pg))
                    self.used['pilot_met'] += 1

    def run_talk(self, kind, ways, apply=True):
        """The policy picks a way (on_talk) -> the way (applied) or None"""
        if not ways:
            return None
        w = ways[self.policy.on_talk(self, kind, ways)]
        self.est_s += TALK_S
        if apply:
            self.talk_apply(w['ctx'], kind)
        return w

    # --- a place: its mission steps and its arrival event ------------------------
    def at_poi(self, poi, docking=False):
        """Arrived at POI `poi` (17.8's ARRIVE): the mission steps placed here
        fire (24.6), then THE ARRIVAL EVENT (rrenc.poi_entry: the pool's
        record waiting here, rolled once a place - the WHERE YOU HAVE BEEN
        bit); a station's own business is its DOCK. (23.5.5.1, 2026-12-14) An
        ARRIVE step fired here pre-empts the roll (NAV's ne_entry asks the log
        first) and, when a record waits here (poi_entry), keeps the bit
        clear: the place's encounter waits for the next arrival; nothing
        waiting (a mission site, a miss), the bit is set at once (2026-12-15)"""
        import rrenc as E
        self.atpoi = poi                # (24.4.4.2) NAV's HERE, for the log's
        fired = 0                       # steps placed where the player stands
        if not docking:
            fired = self.fire_steps(poi, docked=False)
        if self.end is not None:
            return
        if self.sites:
            self.site_here(poi)
            if self.end is not None:
                return
        vm = self.vmap.get(self.node, 0)
        if fired and STEP_EATS:                 # (the guest before 2026-12-14: the step
            self.vmap[self.node] = vm | (1 << poi)  # pre-empted the roll AND the arrival
            return                              # set the bit - the encounter used up)
        pi = None
        if not (vm >> poi) & 1 and self.pool:
            sy, rec = self.system(self.node)
            nd = self.g['nodes'][self.node]
            p = sy['pois'][poi]
            verb = None
            if p['kind'] == N.K_PLANET:
                verb = E.place_verb(p, self.settled(poi))
            pi = E.poi_entry(self.gseed, self.node, poi, p, nd['faction'], sy['tier'], self.pool,
                             vm, pois=sy['pois'], verb=verb, pg=(self.pguar, self.pgsel, self.pmeet))
        if not E.arrival_sets_bit(fired, pi is not None):   # (23.5.5.1: the step pre-empted
            return                              # the record waiting; it is still to come)
        if pi is not None and not fired:
            if E.place_class(p) == N.K_BEACON - 1:  # (23.4.3.1, 2026-12-16) A BEACON'S
                r = self.pool[pi]               # encounter: an interception at the
                short = r['trig'] == E.TRIG_SHORT and E.short_kept(  # stand-off (ne_arm
                    self.gseed, self.node, poi, p)  # armed it), else AT the beacon, held -
                self.used['beacon_intercept' if short else 'beacon_here'] += 1  # one fire
            self.fire_record(pi, poi)           # either way, modelled at the arrival
        self.vmap[self.node] = self.vmap.get(self.node, 0) | (1 << poi)

    def site_here(self, poi):
        """SITES at an arrival (22.9, 22.10): a HIDDEN site anchored at this
        POI FOUND (rrsite.found: known, appended); a site POI ARRIVED at
        (rrsite.arrive: VISITED - a FIGHT's ship, a talk's site: its talk
        walked by rrtalk's ops, TF_TAKEN (flag 15) spending it; a take
        site's content by the salvage key, rrship.work_take)"""
        import rrsite as RS
        sy, rec = self.system(self.node)
        anc = self.anchors.get(self.node) or []
        if any(a == poi for _, a in anc):
            rec2, blk2, ids = RS.found(bytes(self.blk), rec, self.node, poi, anc)
            if ids:
                self.blk = bytearray(blk2)
                self.set_record(self.node, rec2)
                self.used['site_found'] += len(ids)
                self.note('FOUND %d site(s) at %s' % (len(ids), sy['pois'][poi]['name']))
                sy, rec = self.system(self.node)
        p = sy['pois'][poi]
        if p['kind'] in N.BODIES or not p.get('aux', 0) & 15 or p['kind'] == N.K_STATION:
            return
        kind = p['aux'] & 15
        rec2, blk2, spawn = RS.arrive(bytes(self.blk), rec, self.node, poi, self.rng.u16())
        self.blk = bytearray(blk2)
        self.set_record(self.node, rec2)
        self.used['site_visit'] += 1
        name = RS.KINDS.get(kind, ('?',))[0]
        if spawn == 'FIGHT':
            self.used['site_fight'] += 1
            en = self.enemy(sy['faction'] or F.F_SCW, 0, 1)
            self.do_fight(en, self.fight_rec(en, sy, 'site'),
                          flee=self.policy.on_intercept(self, en) == 'flee')
            return
        if kind in RS.TALK_OF:
            t = RS.TALK_OF[kind]
            c = self.talk_ctx(False, run=bytearray(self.blk), place=p['name'])
            tp, st0 = talk_start(t)
            ways = talk_ways(st0, tp, c, share=(self.g,))
            w = self.run_talk('site', ways)
            self.note('SITE %s at %s: %s' % (name, p['name'], 'taken' if w and w['ctx']['flags'] >> 15 & 1
                                                 else (w and w['outcome']) or 'left'))
            if w is not None:
                if isinstance(w['ctx'].get('run'), (bytes, bytearray)):
                    self.blk = bytearray(w['ctx']['run'])
                if w['ctx']['flags'] >> 15 & 1:         # (TF_TAKEN: nv_sitet)
                    self.used['site_take'] += 1
                    if kind == RS.K_FUEL:
                        self.used['fuel_cache'] += 1
                    rec2, blk2 = RS.take_spent(bytes(self.blk), self.system(self.node)[1], self.node, poi)
                    self.blk = bytearray(blk2)
                    self.set_record(self.node, rec2)
                if w['outcome'] == 'fight':
                    en = self.enemy(sy['faction'] or F.F_SCW, 0, 1)
                    self.do_fight(en, self.fight_rec(en, sy, 'site'))
        elif kind in RS.TAKE_KINDS and self.policy.take_site(self, kind):
            blk2, how, n, pod = SH.work_take(bytes(self.sync()), p['kind'], sy['seed'], poi)
            if how == SH.SV_TAKEN:
                v = SH.run_view(blk2)
                self.v['hold'] = v['hold']
                a = SH.run3_at('run_stns')
                self.blk[a:a + SH.STNREC_BYTES] = blk2[a:a + SH.STNREC_BYTES]
                rec2, blk3 = RS.take_spent(bytes(self.blk), rec, self.node, poi)
                self.blk = bytearray(blk3)
                self.set_record(self.node, rec2)
                self.used['site_take'] += 1
                it = SH.WORK_ITEM[p['kind']]
                self.salvage_cr += n * SH.ITEMS[it]['value']
                self.note('SITE %s at %s: %d %s' % (name, p['name'], n, SH.ITEMS[it]['name']))

    def settled(self, poi):
        """(28.12) a settled planet: the trade model's own test"""
        return SH.settled_sys(bytes(self.sync()), self.system(self.node)[1], poi)

    def fire_record(self, pi, poi):
        """THE FIRE of pool record `pi` at POI `poi` (23.5, 23.16): its V0 and
        V1 (rrenc.fire_values, the standing's nudge), its spawn
        (fire_spawn: a HOLD turned HOSTILE by a bad standing), its talk
        walked by rrtalk's ops (talk_ways over the set's chunk), and its
        ship fought when it comes to that (SP_FIGHT, or the talk's 'fight')"""
        import rrenc as E
        r = self.pool[pi]
        if r.get('pilot') and E.fire_quiet(E.ERS_PILOT, (E.set_card(r['set']) << E.MEET_SHIFT),
                                           self.pmeet):
            self.used['meet_quiet'] += 1    # (23.18: a pilot met already - nothing)
            return
        sy, _ = self.system(self.node)
        nd = self.g['nodes'][self.node]
        holder = nd['faction']
        v0, v1 = E.fire_values(r, sy['tier'], holder, self.stand)
        sp, host = E.fire_spawn(r, holder, self.stand, self.gseed, self.node, poi, self.lanes)
        fac = r.get('sfac') or holder
        self.used['event'] += 1
        kinds = ('event', 'fight-event', 'hail-event', 'civil-event', 'civil-fight', 'item-event')
        self.used[kinds[sp] if sp < len(kinds) else 'event'] += 1
        name = 'set %d rec %d' % (r['set'], r.get('k', 0))
        out = None
        if not host and r.get('node', 0xFF) != 0xFF:
            ways = talk_ways(r['node'], None, self.talk_ctx(False, v=[v0, v1], sfac=fac if fac <= 6 else 0,
                                                              spk=2),
                             nodes=enc_nodes(r['set'], r['chunk']), share=(self.g,))
            w = self.run_talk('event', ways)
            out = w and w['outcome']
            self.note('EVENT %s at %s: %s' % (name, sy['pois'][poi]['name'], out or 'talked'))
        if sp in (E.SP_FIGHT, E.SP_CIVFIGHT) or out == 'fight' or host:
            en = self.enemy(fac, r.get('ship', 0), r.get('prof', 1))
            self.do_fight(en, self.fight_rec(en, sy, 'event'),
                          flee=self.policy.on_intercept(self, en) == 'flee')

    # --- missions (REGULUS-SPEC 24; rrmsn.Run on the run's pool) ---------------
    def msn_said(self):
        for s in self.msn.said:
            self.note(s)
            if s == M.SAID[M.FAILED]:
                self.used['msn_failed'] += 1
                self.mlog.append(('failed', '', ''))
            elif s == M.SAID[M.LAPSED]:
                self.used['msn_lapsed'] += 1
                self.mlog.append(('lapsed', '', ''))
        self.msn.said = []

    def msn_name(self, k):
        e = M.entry(self.msn.m, k)
        return self.pool[e['hdr']].get('name', '?') if e['hdr'] < len(self.pool) else '?'

    def step_place(self, k):
        """Slot k's step as the bot flies to it -> (node, POI or None, docked).
        A step on HERE's node not yet RESOLVED is resolved now (STN's ms_res,
        NAV's ne_mhere: rrmsn.here_poi over HERE's record and its bits); a
        FIXED step (25.4) its MS_MODEL; a MISSION SITE's POI its ANCHOR
        (rrsite.anchor_of: the body the site is placed NEAR - MODELLED, the
        bot's record carries no site POI); a DOCK any station of the node
        (the giver's own when it says so)."""
        m = self.msn.m
        e = M.entry(m, k)
        st = self.msn.step(e['hdr'], e['step'])
        if st['kind'] == M.MS_DOCK:
            return e['tnode'], (None if e['tpoi'] == 0xFF else e['tpoi']), True
        if e['tnode'] != self.node:
            return e['tnode'], None, False
        b = k * M.ML_SIZE
        if st['mflags'] & M.MF_FIXED:
            return e['tnode'], st['model'], False
        if not e['state'] & M.MLS_RES or e['state'] & M.MLS_ANY:
            self.msn_in()
            p = self.msn.here_poi(e['tnode'], e['tpoi'], st, k)
            if p is None:
                sy, _ = self.system(self.node)
                p = e['tpoi'] % max(1, len(sy['pois']))
            m[b + M.ML_TPOI] = p
            m[b + M.ML_STATE] = (e['state'] | M.MLS_RES) & ~M.MLS_ANY & 255
            return e['tnode'], p, False
        if e['state'] & M.MLS_SITE:
            import rrsite as RS
            seed = struct.unpack_from('<H', self.msn.sites, RS.GEN_BYTES + (e['tpoi'] & 7) * RS.RT_BYTES + 4)[0]
            return e['tnode'], RS.anchor_of(self.system(self.node)[1], RS.K_MSN, seed), False
        return e['tnode'], e['tpoi'], False

    def mission_targets(self):
        """What the log asks the player to fly to: [(slot, node, POI|None,
        docked)] - the END MISSION's (slot 6) last."""
        out = []
        for k in range(M.LOG_N):
            if M.active(self.msn.m, k):
                out.append((k,) + self.step_place(k))
        return sorted(out, key=lambda x: x[0] == M.END_SLOT)

    def fire_steps(self, poi, docked):
        """The log's steps placed at this POI (or, docked, this station) fire
        (24.6): the step's talk walked by rrtalk's mission ops on rrmsn's
        model (canmsn, mstep, givecargo, rep ...), its ship fought (a KILL
        or GONE step's: rrmsn.ship_gone), the talk's end (talk_end)."""
        for k in range(M.LOG_N):
            if self.end is not None or not M.active(self.msn.m, k):
                continue
            node, p, dk = self.step_place(k)
            if node != self.node or dk != docked:
                continue
            if dk:
                sy, _ = self.system(self.node)
                st = self.msn.step(M.entry(self.msn.m, k)['hdr'], M.entry(self.msn.m, k)['step'])
                if p is not None and p != poi:
                    continue
                if p is None and 1 <= st['sfac'] <= 6 and sy['pois'][poi].get('faction', 0) != st['sfac']:
                    continue
            elif p != poi:
                continue
            self.fire_step(k, poi)
            if not docked:              # (NAV's ne_mfind: ONE step an arrival, the
                return 1                # first in the log - 23.5.5.1)
        return 0

    def fire_step(self, k, poi):
        import rrenc as E
        m = self.msn.m
        e = M.entry(m, k)
        h = self.msn.header(e['hdr'])
        st = self.msn.step(e['hdr'], e['step'])
        sy, _ = self.system(self.node)
        nd = self.g['nodes'][self.node]
        gfac = self.g['nodes'][e['gnode']]['faction']
        fac = st['sfac']
        if fac == M.SFAC_RIVAL:
            fac = M.rival_of(h, gfac)
        elif fac == M.SFAC_GIVER or not fac:
            fac = gfac or nd['faction']
        name = self.msn_name(k)
        m[k * M.ML_SIZE + M.ML_STATE] |= M.MLS_FIRED
        self.used['msn_step'] += 1
        self.msn.talk_slot = k
        out = None
        if st['node'] != 0xFF:
            self.msn_in()
            c = self.talk_ctx(bool(st['kind'] == M.MS_DOCK), v=[e['pay'], M.scale(h['v1'], nd['tier'])],
                              sfac=fac if fac <= 6 else 0, spk=1 if st['kind'] == M.MS_DOCK else 2,
                              place=sy['pois'][poi]['name'])
            ways = talk_ways(st['node'], None, c, nodes=enc_nodes(e['set'], st['chunk']), share=(self.g,))
            w = self.run_talk('step', ways)
            out = w and w['outcome']
            if w is not None:
                self.msn.talk_slot = k
                self.msn.talk_end(w['ctx'])
        self.note('MISSION %s step %d at %s: %s' % (name, e['step'], sy['pois'][poi]['name'],
                                                   out or ('advanced' if M.active(self.msn.m, k) else 'ended')))
        ship = st['spawn'] in (E.SP_FIGHT, E.SP_CIVFIGHT) or out == 'fight'
        if ship and M.active(self.msn.m, k) and M.entry(self.msn.m, k)['step'] == e['step']:
            en = self.enemy(fac, st['ship'], st['prof'])
            r = self.do_fight(en, self.fight_rec(en, sy, 'end' if k == M.END_SLOT else 'mission'),
                              flee=k != M.END_SLOT and self.policy.on_intercept(self, en) == 'flee')
            if self.end is not None:
                return
            if st['mflags'] & (M.MF_KILL | M.MF_GONE):
                self.msn.ship_gone(k, r == 'won')
            if k == M.END_SLOT and r != 'won':      # (25.8: re-placed, fought again - a
                self.end_tries += 1                 # fight the hands cannot win ends it)
                if self.end_tries >= END_TRIES:
                    self.finish('stalled', 'the END MISSION\'s fight not won in %d tries (%s %s t%d)' % (
                        END_TRIES, F.WORDS[fac] if fac < len(F.WORDS) else '?', en['name'], en['tier'] + 1))
                    return
        self.msn.talk_slot = None
        self.msn_said()
        self.mission_settle(k, e, name)

    def mission_settle(self, k, e, name):
        """After a step: DONE (the slot freed and the done count moved), or
        on to its next step; slot 6 DONE at the star is THE WIN (25.8)"""
        if M.active(self.msn.m, k):
            return
        done = self.msn.m[M.O_MDONE]
        if k == M.END_SLOT:
            self.sync(won=True)
            self.finish('regulus', 'REGULUS reached: the END MISSION flown')
            return
        if getattr(self, '_mdone', 0) < done:
            self._mdone = done
            self.used['msn_done'] += 1
            self.mpay += e['pay']
            self.mlog.append(('done', name, e['pay']))
            self.note('MISSION DONE: %s (%d CR)' % (name, e['pay']))

    def abandon(self, k, why):
        """THE PLAYER'S ABANDON (24.7, 15.10.3: CONTRACTOR costs standing)"""
        if not M.active(self.msn.m, k) or k == M.END_SLOT:
            return
        name = self.msn_name(k)
        c = dict(hold=list(self.v['hold']))
        self.msn.abandon(k, c)
        self.v['hold'] = TK._cells(c)
        self.used['msn_abandon'] += 1
        self.mlog.append(('abandoned', name, why))
        self.note('ABANDON %s (%s)' % (name, why))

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
    def station(self, poi):
        sy, rec = self.system(self.node)
        st = SH.sys_station(rec, poi + 1, self.node, self.g['home'], self.stands(), run=bytes(self.sync()))
        return SH.with_sold(st, SH.fsold_get(self.tbl, self.node, poi))

    def station_plain(self, poi):
        """the station's record without HERE's trade (services, fuel left,
        prices): what the system map and a policy's look-ahead read"""
        sy, rec = self.system(self.node)
        st = SH.sys_station(rec, poi + 1, self.node, self.g['home'], self.stands())
        return SH.with_sold(st, SH.fsold_get(self.tbl, self.node, poi))

    def law(self):
        return SH.law_level(SH.cache_node(self.blk, self.node))

    def dock(self, poi, start=False):
        sy, _ = self.system(self.node)
        fac = sy['pois'][poi].get('faction', 0)
        if not start and 1 <= fac <= 6 and not M.dock_ok(self.stand(fac)):
            self.used['barred'] += 1        # (24.10) a BARRED faction's station refuses
            self.note('BARRED at %s' % sy['pois'][poi]['name'])
            return
        st = self.station(poi)
        self.used['dock'] += 1
        self.est_s += DOCK_S
        fl = SH.stnrec_get(self.tbl, self.node, poi)[0]
        if not start:                       # (28.11.6) THE DOCKING SCAN
            law = self.law()
            if SH.dock_scanned(self.gseed, self.node, poi, self.lanes, law, self.stand(fac), fac,
                               SH.has_perk(self.blk, SH.PK_SMUG)):
                self.used['dock_scan'] += 1
                h, fine, units, s2, said = SH.scan_apply(self.v['hold'], self.cls, self.sh['util'], fac,
                                                         law, self.stand(fac))
                if units:
                    self.used['seized'] += 1
                    self.v['hold'] = h
                    paid = min(fine, self.v['credits'])
                    self.v['credits'] -= paid
                    self.spent['fines'] += paid
                    if 1 <= fac <= 6:
                        M.rep(self.msn.m, fac, s2 - self.stand(fac))
                    self.note('SCANNED: %s, fine %d' % (said, fine))
        if not start and not fl & SH.RRFS_GREET:
            hail, _ = _ftalks()[fac if fac < F.F_N else 0]
            hail += (st['seed'] % F.HAILS)          # (APPROXIMATE: the guest's hash picks one of three)
            c = self.talk_ctx(True, name=sy['pois'][poi]['name'][:8], sfac=fac if fac <= 6 else 0, spk=1)
            ways = [w for w in talk_ways(hail, 'HAILS', c, share=(self.g,)) if w['outcome'] == 'dock']
            self.used['hail'] += 1
            if not ways:
                self.note('HAIL at %s: no way to dock' % sy['pois'][poi]['name'])
                return
            self.run_talk('hail', ways)
        self.tbl = SH.stnrec_put(self.tbl, self.node, poi, flags=(fl | SH.RRFS_LIVE | SH.RRFS_GREET))
        self.fire_steps(poi, docked=True)
        if self.end is not None:
            return
        d = Dock(self, poi, self.station(poi))
        self.policy.at_dock(self, d)
        self.facts = SH.facts_put(self.facts, self.node,
                                  SH.node_facts(self.system(self.node)[1], self.tbl, self.node, self.home()))
        self.min_cr = min(self.min_cr, self.v['credits'])

    def work(self, poi):
        """THE SALVAGE KEY at a wreck or a belt (rrship.work_take's rule on
        the bot's own state: the place's key, its units - a wreck's SCRAP
        with the salvage bonus, a belt's ROCK - into the hold WHOLE or not
        at all, the place WORKED)."""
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
        self.salvage_cr += n * SH.ITEMS[SH.WORK_ITEM[kind]]['value']
        self.note('SALVAGE %s: %d %s' % (sy['pois'][poi]['name'], n, SH.ITEMS[SH.WORK_ITEM[kind]]['name']))

    def skim(self, poi):
        """SKIMMING A GAS GIANT (27.12): rrship.skim_take on the RUN block -
        the pass's units into the sub tank, the passes counted, DRY at the
        limit"""
        sy, _ = self.system(self.node)
        self.est_s += WORK_S
        blk, how, n = SH.skim_take(bytes(self.sync()), sy['seed'], poi, self.sh['sfuel'], self.scap())
        a = SH.run3_at('run_stns')
        self.blk[a:a + SH.STNREC_BYTES] = blk[a:a + SH.STNREC_BYTES]
        a, b = self._bm()
        self.blk[a:b] = blk[a:b]
        if n:
            self.sh['sfuel'] += n
            self.used['skim'] += 1
            self.note('SKIM %s: +%dS' % (sy['pois'][poi]['name'], n))

    def giants(self):
        """The gas giants here not skimmed dry: [poi]"""
        sy, _ = self.system(self.node)
        return [i for i, p in enumerate(sy['pois']) if SH.is_giant(p)
                and not SH.stnrec_get(self.tbl, self.node, i)[0] & SH.RRFS_WORKED]

    def land(self, poi):
        """A SURFACE MARKET (28.12): sell what the settlement wants
        (here_surface, surface_sale, surface_deal) and buy what it sells when
        the policy wants it"""
        self.est_s += DOCK_S
        self.used['land'] += 1
        self.policy.at_surface(self, Surface(self, poi))

    def go_gate(self, node):
        gates = self.gates()
        if node not in gates:
            self.finish('gave_up', 'no gate to node %d' % node)
            return
        self.travel(gates[node])
        if self.end is not None or self.here != gates[node]:
            return
        self.at_poi(gates[node])
        if self.end is not None or not self.policy.leave_ok(self):
            return
        c = G.cost_ab(self.g, self.node, node)     # (REGULUS-SPEC 27.3)
        if self.sh['jfuel'] < c:
            self.finish('stranded', 'at the gate with no jump fuel')
            return
        if self.lanes >= LANE_CAP:
            self.finish('gave_up', 'wandered %d lanes' % self.lanes)
            return
        self.sys_log[-1]['out'] = self.snap()
        self.msn_in()                               # (24.7) a departure: every
        self.msn.depart()                           # IN-SYSTEM mission FAILS
        self.msn_out()
        self.msn_said()
        self.sh['jfuel'] -= c
        self.jf_add('lanes', c)
        lo = SH.mount_now(self.v, 1)                # (RR_SIMVER 85, 12.7.11.2)
        if lo and lo[0] == SH.W_LODESTONE and self.sh['ammo'][1] < lo[2]:
            self.sh['ammo'][1] += 1                 # LODESTONE's round back a jump
        ln = G.lane_len(self.g, self.node, node)
        self.ticks += G.lane_ticks(ln)
        self.lanes += 1
        if node in self.visited:
            self.used['backtrack'] += 1
        self.prev, self.node = self.node, node
        self.atpoi = None               # (24.4.4.2: no POI of the new node yet)
        self.visited.add(node)
        sy, _ = self.system(node)
        back = {G.gate_node(self.g, node, p['name']): i for i, p in enumerate(sy['pois'])
                if p['kind'] == N.K_GATE}
        self.here = back[self.prev]
        self.vmap[node] = self.vmap.get(node, 0) | (1 << self.here)     # (the entry gate: no roll)
        self.P = list(N.ppos(sy['pois'][self.here]))
        self.arrive()
        if self.end is None:
            self.pg_lane()

    def pg_lane(self):
        """(REGULUS-SPEC 23.18.7, AMENDED) THE GUARANTEED MEETING at a lane's
        arrival (NAV's ne_pg, rrenc.pg_lane): D reached, a pilot drawn
        uniformly among the meetings left and a place for it in the system -
        an encounter's POI (at_poi's poi_entry, pg_entry) or a mission's
        station board (rrmsn.Run.board) - to be FOUND, nothing fired here"""
        import rrenc as E
        if not self.pool or not 1 <= self.pguar <= 31:
            return
        _, rec = self.system(self.node)
        dist = G.hops(self.g, self.g['regulus'])[self.node]
        self.pguar, self.pgsel = E.pg_lane(self.pguar, self.pgsel, self.gseed, self.node, dist,
                                           self.pool, self.pmeet, bytes(rec), self.here)
        self.blk[SH.run3_at('run_pguar')] = self.pguar
        self.blk[SH.run3_at('run_pgsel')] = self.pgsel
        if self.pguar & G.PG_USED:
            self.used['pg_board' if self.pguar & G.PG_BOARD else
                      ('pg_placed' if self.pgsel else 'pg_spent')] += 1

    # --- the end ---------------------------------------------------------------
    # --- what the player has SEEN of markets (the screens, nothing hidden) -------
    def seen_market(self, dock):
        for it, m in dock.goods().items():
            if m['bid']:
                self.seen_bids.setdefault(it, {})[(self.node, dock.poi)] = m['bid']

    def best_seen(self, it):
        """The best bid the player has SEEN for `it` at a station within two
        lanes of here (what a docked market showed - prices move, so it is
        a memory, not a promise)"""
        hp = G.hops(self.g, self.node)
        b = [v for (n, p), v in self.seen_bids.get(it, {}).items() if hp.get(n, 9) <= 2 and n != self.node]
        return max(b) if b else 0

    def hold_contra(self):
        return any(it in SH.CONTRA for it, n in self.v['hold'] if n)

    def free_cells(self):
        m = self.mask()
        return sum(1 for c, (it, n) in enumerate(self.v['hold']) if not it and m >> c & 1
                   and not self.sh['hdmg'] >> c & 1)

    # --- trade accounting (what a good cost, what it fetched) -------------------
    def trade_bought(self, it, q, cr, role):
        self.spent['goods'] += cr
        self.used['trade_buy'] += 1
        if it in SH.CONTRA:
            self.used['contra_buy'] += 1
        h = self.held.setdefault(it, [0, 0])
        h[0] += q
        h[1] += cr
        self.trades.append((self.node, SH.ITEMS[it]['name'], -q, cr, role))

    def trade_sold(self, it, q, cr, role):
        """q units of `it` sold for cr: the profit against what they cost
        (the hold's average; salvage and pods cost nothing)"""
        h = self.held.get(it)
        cost = 0
        if h and h[0]:
            k = min(q, h[0])
            cost = h[1] * k // h[0]
            h[0] -= k
            h[1] -= cost
        self.earned['goods'] += cr
        self.used['trade_sell'] += 1
        if role is not None:
            self.used[('trade_made', 'trade_made', 'trade_made', 'trade_sell', 'trade_wanted',
                       'trade_needed')[role]] += 1
        self.trades.append((self.node, SH.ITEMS[it]['name'], q, cr, cost))

    # --- the end ---------------------------------------------------------------
    def crowns(self):
        """THE AWARD (rrgal.meta_award on the run's block: the systems, the
        lanes, the kills, REGULUS, the EFFECTS' bonus - KEEPSAKE's - and
        MEMORIAL FUND's)"""
        return G.meta_award(bytes(self.sync(won=self.end == 'regulus')))

    def result(self):
        nd = self.g['nodes'][self.node]
        mins = self.ticks / TICKS_S / 60 + self.est_s / 60
        prof = sum(cr - cost for _, _, q, cr, cost in self.trades if q > 0)
        return dict(gseed=self.gseed, cls=SH.CLASS_NAMES[self.cls], policy=self.policy.name,
                    card=self.bg, pilot=self.pilot.key(), end=self.end, why=self.end_why, col=nd['col'],
                    tier=nd['tier'], lanes=self.lanes, systems=len(self.visited),
                    hops=G.hops(self.g)[self.g['regulus']], kills=self.kills,
                    fights=self.fights, ticks=self.ticks, minutes=round(mins, 2),
                    crowns=self.crowns(), used=dict(self.used), cols=self.cols, bought=self.bought,
                    wanted=self.wanted, spent=self.spent, earned=self.earned,
                    credits=self.v['credits'], min_cr=self.min_cr,
                    picks=[SH.CATALOGUE[SH.PERK_IDS[p - 1]]['name'] for p in self.picks if p],
                    jlevel=self.jlevel, trade_profit=prof, salvage=self.salvage_cr,
                    msn_pay=self.mpay, mlog=self.mlog, jfl=self.jfl, jfcol=self.jfcol,
                    pmeet=self.pmeet, meets=self.meets, pguar=self.pguar,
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
            r.jf_add('buy', ja)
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
        """The market's stock -> [(k, item, price)] (trade goods at their
        role's ask: rrship.with_trade)"""
        if not self.offers(SH.SVC_MARKET):
            return []
        return [(k, it, SH.item_price(self.st, it)) for k, it in enumerate(self.st['stock'])]

    def refresh(self):
        self.st = self.run.station(self.poi)

    # -- TRADE (28.17-28.18: the price engine on the RUN block) ------------------
    def goods(self):
        """What this station's market shows of the thirteen trade goods ->
        {good: dict(role, stock, capleft, ask, bid, need)} (rrship.here_market
        through sys_station's with_trade) - what the screen says, nothing
        hidden"""
        return dict(self.st.get('trade') or {})

    def deal(self, it, delta):
        """A deal's record (rrship.here_deal: the station's trade record,
        the need spent or the stock taken) on the run's block"""
        r = self.run
        sy, rec = r.system(r.node)
        r.blk = bytearray(SH.here_deal(bytes(r.sync()), rec, self.poi, it, delta))
        self.refresh()

    def sell_goods(self, keep=(), want=None):
        """Sell the stacks that are for sale (not mission cargo, not a
        keepsake) and not in `keep` (item ids); `want(it, unit_bid)` says
        whether a trade good is worth selling here (None: everything) ->
        credits gained. A trade good sells at its bids unit by unit (the
        need spent: rrship.sell's trade_sale) and its deal is recorded."""
        r = self.run
        if not (self.offers(SH.SVC_MARKET) or self.st.get('yard')):
            return 0
        got = 0
        for i in range(len(r.v['hold'])):
            it, n = r.v['hold'][i]
            if not it or it in keep:
                continue
            tr = self.st.get('trade') or {}
            if it in tr:
                if not tr[it]['bid'] or (want is not None and not want(it, tr[it]['bid'])):
                    continue
            before = r.v['credits']
            cr, h, ok = SH.sell(r.v['credits'], r.v['hold'], i, self.st, r.v.get('arm'))
            if ok:
                if it >= SH.I_ARMOURY:
                    arm = list(r.v['arm'])
                    arm[it - SH.I_ARMOURY] = SH.ARM_EMPTY
                    r.v['arm'] = arm
                q = n - (h[i][1] if h[i][0] == it else 0)
                r.v.update(credits=cr, hold=h)
                gain = cr - before
                got += gain
                if it in tr and q:
                    self.deal(it, q)
                    r.trade_sold(it, q, gain, tr[it]['role'])
                else:
                    r.used['sell_yard' if (self.st.get('yard') and it == SH.I_SCRAP) else 'sell'] += 1
                    r.earned['sell'] += gain
        if got:
            r.note('SELL +%dCR' % got)
        return got

    def buy_goods(self, it, q):
        """BUY q units of trade good `it` at its ask (market_take: the stock
        left, the hold's room, the bank) and record the deal -> units"""
        r = self.run
        tr = self.st.get('trade') or {}
        if it not in tr or not tr[it]['stock'] or it not in self.st['stock']:
            return 0
        k = self.st['stock'].index(it)
        q = min(q, SH.market_max(r.v, self.st, k))
        if q <= 0 or not SH.market_entry(r.v, self.st, k, q)[0]:
            return 0
        p = SH.item_price(self.st, it)
        r.v = SH.market_take(r.v, self.st, k, q)
        self.deal(it, -q)
        r.trade_bought(it, q, q * p, tr[it]['role'])
        r.note('BUY %d %s at %d (%s)' % (q, SH.ITEMS[it]['name'], p, SH.ROLE_SAY[tr[it]['role']]))
        return q

    def back_room(self):
        """(28.11.3) Does this station have a BACK ROOM, not lying low?"""
        r = self.run
        nd = dict(SH.cache_node(r.blk, r.node), sseed=G.mix(r.gseed, r.node))
        sts = [i for i in r.stations()]
        k = sts.index(self.poi) if self.poi in sts else 0
        if k > 2:
            return False
        fac = SH.station_faction(nd, k)
        return SH.ifback(r.tbl, r.node, self.poi, SH.back_room(r.gseed, r.node, k, fac, r.law()))

    def backroom_sell(self, it, lot=1):
        """THE BACK ROOM (28.11.3: rrship.backroom_sale, the guest's own
        rule): contraband `it` sold a lot at a time - a DEAL or a FLUSH paid,
        a STING fined (the station lies low) -> credits net"""
        r = self.run
        sy, _ = r.system(r.node)
        fac = sy['pois'][self.poi].get('faction', 0)
        got = 0
        r.used['backroom'] += 1
        while SH.hold_units(r.v['hold'], it) and self.back_room():
            tbl = SH.trade_tbl(r.blk)
            cap = SH.br_capleft(tbl, r.node, self.poi, it, r.lanes)
            if not cap:
                break
            u = min(lot, cap, SH.hold_units(r.v['hold'], it))
            net = max(0, SH.trade_get(tbl, r.node, self.poi, it, r.lanes))
            x = SH.backroom_sale(r.gseed, r.node, self.poi, r.lanes, net, u, it, r.law(),
                                 self.st['level'], fac in SH.CONTRA[it]['wants'],
                                 SH.has_perk(r.blk, SH.PK_SMUG))
            r.v['hold'] = SH.hold_take(r.v['hold'], it, u, r.v.get('arm'))[0]
            if x['out'] == 'sting':
                fine = min(x['fine'], r.v['credits'])
                r.v['credits'] -= fine
                r.spent['fines'] += fine
                r.tbl = SH.lie_low(r.tbl, r.node, self.poi)
                r.used['sting'] += 1
                r.trade_sold(it, u, 0, None)
                r.note('BACK ROOM STING: %d %s lost, fine %d' % (u, SH.ITEMS[it]['name'], fine))
                return got - fine
            r.v['credits'] += x['cr']
            got += x['cr']
            r.trade_sold(it, u, x['cr'], None)
            try:                            # (the record a back room's sales spend)
                r.blk = bytearray(SH.here_deal(bytes(r.sync()), r.system(r.node)[1], self.poi, it, u))
            except StopIteration:
                pass
        if got:
            r.note('BACK ROOM +%dCR' % got)
        return got

    # -- MISSIONS: the station's BOARD (24.9) ------------------------------------
    def board(self):
        """THE BOARD (rrmsn.Run.board: rolled once a run, a taken row gone):
        -> [dict(o (the offer), name, type, pay, dest node, hops, lanes
        limit, in-system, back)] - what the board's rows and {Dn} say"""
        r = self.run
        if not r.missions or self.st['poi'] == SH.NO_POI:
            return []
        sy, _ = r.system(r.node)
        sfac = sy['pois'][self.poi].get('faction', 0)
        r.msn_in()
        dry = not SH.sys_stocks(SH.record_sold(r.system(r.node)[1], r.tbl, r.node), r.home())
        r.msn.pguar, r.msn.pgsel, r.msn.pmeet = r.pguar, r.pgsel, r.pmeet   # (23.18.7)
        offers = r.msn.board(r.node, self.poi, sfac, dry)
        r.msn_out()
        out = []
        hp = G.hops(r.g, r.node)
        for o in offers:
            h = r.msn.header(o['hdr'])
            out.append(dict(o=o, name=r.pool[o['hdr']].get('name', '?'), type=M.TYPES[h['type']][0],
                            pay=o['pay'], dest=o['tnode'], hops=hp.get(o['tnode'], 9),
                            limit=h['limit'], insys=not h['scope'] & M.SC_CROSS, back=o['back'],
                            steps=h['steps']))
        if out:
            r.used['board'] += 1
        return out

    def take(self, b):
        """TAKE a board offer: the offer's own talk walked (its canmsn,
        mission, givecargo ... - rrtalk's ops on rrmsn's model) by a way
        that accepts it -> True when the log took it"""
        r = self.run
        o = b['o']
        h = r.msn.header(o['hdr'])
        if r.msn.can(o['hdr']) or h['node'] == 0xFF:
            return False
        sy, _ = r.system(r.node)
        sfac = sy['pois'][self.poi].get('faction', 0)
        r.msn_in()
        r.msn.pending = o
        n0 = M.count(r.msn.m)
        c = r.talk_ctx(True, v=[o['pay'], o['v1']], sfac=sfac if sfac <= 6 else 0, spk=1,
                       poi=self.poi, place=r.msn.offer_place(o, self.poi),
                       name=sy['pois'][self.poi]['name'][:8])
        ways = [w for w in talk_ways(h['node'], None, c, nodes=enc_nodes(r.pool[o['hdr']]['set'], h['chunk']),
                                     share=(r.g,))
                if M.count(w['ctx']['msn'].m) > n0]
        if not ways:
            r.msn.pending = None
            return False
        r.run_talk('offer', ways)
        r.msn.pending = None
        r.used['msn_take'] += 1
        r.mlog.append(('taken', b['name'], '%s %d CR -> %s' % (b['type'], b['pay'],
                                                            r.g['nodes'][b['dest']]['name'])))
        r.note('MISSION TAKEN: %s (%s, %d CR, %s)' % (b['name'], b['type'], b['pay'],
                                                     'here' if b['dest'] == r.node else
                                                     r.g['nodes'][b['dest']]['name']))
        r.msn_said()
        return True

    # -- OUTFIT (19.18.11: outfit_take's rules) -----------------------------------
    def upgrade(self, sl, stat):
        """A grade of `stat` on slot `sl` (OUTFIT's UPGRADE row: the price
        up_price, the cap, the minimum step) -> True when bought"""
        r = self.run
        if not self.offers(SH.SVC_OUTFIT):
            return False
        row = (SH.O_UP, stat)
        if row not in SH.outfit_rows(r.v, self.st, sl):
            return False
        ok, why, _ = SH.outfit_entry(r.v, self.st, sl, row)
        if not ok:
            if why.startswith('NEED'):
                nm = '%s %s' % (SH.SL_LABEL[sl], SH.up_words(sl, stat << 4)[1])
                r.wanted[nm] = r.wanted.get(nm, 0) + 1
            return False
        before = r.v['credits']
        r.v = SH.outfit_take(r.v, self.st, sl, row)
        r.spent['fit'] += before - r.v['credits']
        r.used['drive_upgrade' if sl == SH.SL_DRIVE else 'upgrade'] += 1
        nm = '%s %s' % (SH.SL_LABEL[sl], SH.up_words(sl, stat << 4)[1])
        r.bought[nm] = r.bought.get(nm, 0) + 1
        r.note('UPGRADE %s (%dCR)' % (nm, before - r.v['credits']))
        return True

    def buy(self, k):
        r = self.run
        it = self.st['stock'][k]
        p = SH.item_price(self.st, it)
        ok, why, _ = SH.market_entry(r.v, self.st, k)
        if not ok:
            if why.startswith('NEED'):
                r.wanted[SH.ITEMS[it]['name']] = r.wanted.get(SH.ITEMS[it]['name'], 0) + 1
            return False
        if why == SH.MKT_NOFIT:             # (19.18.7: WILL NOT FIT THIS SHIP - a player
            r.used['wont_fit'] += 1         # reads the warning and does not buy)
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
        mount `sl` by OUTFIT's FIT row (rrship.outfit_take: the fee, what was
        there into that cell), then the old one SOLD here if it can be."""
        r = self.run
        if not self.offers(SH.SVC_OUTFIT) or SH.fit_why(r.v, sl, it):
            return False
        cell = next((i for i, (x, n) in enumerate(r.v['hold']) if x == it), None)
        if cell is None:
            return False
        row = (SH.O_FIT, cell)
        if not SH.outfit_entry(r.v, self.st, sl, row)[0]:
            return False
        before = r.v['credits']
        r.v = SH.outfit_take(r.v, self.st, sl, row)
        r.spent['fit'] += before - r.v['credits']
        r.used['swap_weapon'] += 1
        wid = SH.item(it, r.v.get('arm'))['part'] if it < SH.I_ARMOURY else r.sh['parts'][sl]
        r.note('FIT %s on %s' % (SH.WEAPONS[r.sh['parts'][sl]]['name'] if r.sh['parts'][sl] < SH.W_N else wid,
                                 SH.SL_LABEL[sl]))
        old = r.v['hold'][cell][0]
        if old:
            self.sell_cell(cell)
        return True

    def sell_cell(self, i):
        r = self.run
        it = r.v['hold'][i][0]
        before = r.v['credits']
        cr, h, ok = SH.sell(r.v['credits'], r.v['hold'], i, self.st, r.v.get('arm'))
        if ok:
            if it >= SH.I_ARMOURY:
                arm = list(r.v['arm'])
                arm[it - SH.I_ARMOURY] = SH.ARM_EMPTY
                r.v['arm'] = arm
            r.v.update(credits=cr, hold=h)
            r.earned['sell'] += cr - before
            r.used['sell'] += 1


class Surface(object):
    """A SETTLED PLANET's surface market (28.12): rrship.here_surface on the
    run's block - the one good it SELLS (its own, made) and the one it WANTS"""

    def __init__(self, run, poi):
        self.run, self.poi = run, poi

    def goods(self):
        r = self.run
        return SH.here_surface(bytes(r.sync()), r.system(r.node)[1], self.poi)

    def sell(self, it):
        r = self.run
        q = SH.hold_units(r.v['hold'], it)
        cr, q = SH.surface_sale(bytes(r.sync()), r.system(r.node)[1], self.poi, it, q)
        if not q:
            return 0
        r.v['hold'] = SH.hold_take(r.v['hold'], it, q, r.v.get('arm'))[0]
        r.v['credits'] += cr
        r.blk = bytearray(SH.surface_deal(bytes(r.sync()), r.system(r.node)[1], self.poi, it, q))
        r.used['surface_sell'] += 1
        r.trade_sold(it, q, cr, SH.R_T)
        r.note('SURFACE SELL %d %s +%dCR' % (q, SH.ITEMS[it]['name'], cr))
        return cr

    def buy(self, it, q):
        r = self.run
        m = self.goods()[it]
        if not m['ask'] or not m['stock']:
            return 0
        q = min(q, m['stock'], r.v['credits'] // m['ask'],
                SH.hold_room(r.v['hold'], r.v.get('arm'), r.mask(), r.sh['hdmg'], it))
        if q <= 0:
            return 0
        r.v['hold'] = SH.hold_put(r.v['hold'], r.mask(), r.sh['hdmg'], it, q)[0]
        r.v['credits'] -= q * m['ask']
        r.blk = bytearray(SH.surface_deal(bytes(r.sync()), r.system(r.node)[1], self.poi, it, -q))
        r.used['surface_buy'] += 1
        r.trade_bought(it, q, q * m['ask'], SH.R_P)
        r.note('SURFACE BUY %d %s at %d' % (q, SH.ITEMS[it]['name'], m['ask']))
        return q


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
    hands = 'bot'                       # the fight's hands unless --pilot says (PILOTS)

    def __init__(self, mistakes=0.0, risk=0.5, hands=None):
        self.mistakes, self.risk = mistakes, risk
        if hands:
            self.hands = hands

    def slip(self, run):
        return self.mistakes and run.rng.chance(self.mistakes)

    # -- the lane ---------------------------------------------------------------
    def choose_lane(self, run):
        k = run.know
        nb = run.g['nodes'][run.node]['nb']
        nb = [j for j in nb if G.cost_ab(run.g, run.node, j) <= run.sh['jfuel']] or nb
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

    def on_intercept(self, run, en):
        """'fight' or 'flee' (the hands turn and run: rrsim's escape)"""
        return 'fight'

    def at_surface(self, run, surf):
        """A settled planet's market (28.12): sell what it wants"""
        for it, m in surf.goods().items():
            if m['bid'] and SH.hold_units(run.v['hold'], it):
                surf.sell(it)

    def pick_pod(self, run, it, n):
        return True

    def leave_ok(self, run):
        """At the gate (its arrival event fired): take the lane now?"""
        return True

    def take_site(self, run, kind):
        """R at a site's wreck or rock: take its content?"""
        return True

    def scavenge(self, run):
        """Short of every lane and nothing for sale here: look at what has
        not been looked at (a hidden FUEL CACHE is found at its anchor, an
        event may give fuel; 27.7 holds STRANDED off till every POI is
        visited) -> ('visit', poi) or None"""
        if run.sh['jfuel'] >= G.cmin(run.g, run.node) or self.stocking(run):
            return None
        sy, _ = run.system(run.node)
        un = [i for i in run.unvisited() if sy['pois'][i]['kind'] != N.K_STATION]
        un = un or run.unvisited()
        if not un:
            return None
        p = min(un, key=lambda i: (run.leg_cost(i)[0], i))
        run.used['scavenge'] += 1
        return ('dock' if sy['pois'][p]['kind'] == N.K_STATION else 'visit', p)

    # -- between runs: the CROWNS store (15.10) -----------------------------------
    META_WANT = ()                      # catalogue names, in the order bought
    PERK_WANT = ()                      # perks, in the order picked

    def meta_shop(self, meta, rng=None):
        """Spend CROWNS between runs (rrship.cat_buy) -> (META, [bought])"""
        got = []
        for name in self.META_WANT:
            i = SH._CAT_AT[name]
            meta2, why = SH.cat_buy(meta, i)
            if why == 0:
                meta = meta2
                got.append(name)
            elif why == 3:
                break                   # (saving up for it: the order is the plan)
        return meta, got

    def meta_picks(self, meta):
        """The run's perks: owned ones by PERK_WANT, as many as META's slots"""
        out = []
        for name in self.PERK_WANT:
            k = SH.perk_id(name)
            if meta['perks_owned'] >> k & 1 and len(out) < SH.meta_pslots(meta):
                out.append(k + 1)
        return tuple(out)

    def endgame(self, run):
        """At REGULUS with the END MISSION in the log (25.4, 25.8): fly to its
        step's place (the approach's fights, the star) -> an action or None"""
        if run.node != run.g['regulus'] or not run.end_active():
            return None
        node, p, dk = run.step_place(M.END_SLOT)
        if node != run.node:
            return None
        if p is None:
            return None
        return ('dock' if dk else 'visit', p)

    # -- shared helpers ---------------------------------------------------------------
    def stocking(self, run):
        """Stations here with jump fuel left, nearest (sub cost) first."""
        out = []
        for i in run.stations():
            st = run.station_plain(i)
            if not st['svc'] & SH.SVC_JFUEL and st.get('jrem', 0) > 0:
                out.append(i)
        return sorted(out, key=lambda i: (run.leg_cost(i)[0], i))

    def nearest_station(self, run, need=0):
        st = [i for i in run.stations() if not need or not run.station_plain(i)['svc'] & need]
        return min(st, key=lambda i: (run.leg_cost(i)[0], i)) if st else None


class Beeline(Policy):
    """THE GREEDY BEELINE: the fewest lanes to REGULUS, always. In a system:
    dock where jump fuel is sold when the tank is short of full, else at a
    station only when the sub tank cannot reach the gate; at a dock it
    sells its goods, fills both tanks, repairs only below half; it fights
    every interception, takes every pod, never salvages or buys."""

    name = 'beeline'

    def next_action(self, run):
        a = self.endgame(run) or self.scavenge(run)
        if a:
            return a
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

    def __init__(self, mistakes=0.0, risk=0.3, w_tier=4.0, w_fuel=30.0, salvage=True, outfit=True,
                 hands=None):
        Policy.__init__(self, mistakes, risk, hands)
        self.w_tier, self.w_fuel, self.salvage, self.outfit = w_tier, w_fuel, salvage, outfit

    def lane_score(self, run, j):
        k = run.know
        after = run.sh['jfuel'] - G.cost_ab(run.g, run.node, j)     # (27.3.1: units, the
        s = 10.0 * k.to_reg[j] + self.w_tier * k.tier(j) * (1.0 - self.risk)   # map's digits)
        if j == run.g['regulus']:
            return -1e9
        pf = k.fuel(j)
        if after < G.cmin(run.g, j):        # (no lane on from j without buying there)
            s += self.w_fuel * 4 * (1 - pf)
        elif after < G.cmin(run.g, j) + 2:
            best = max((k.fuel(m) for m in run.g['nodes'][j]['nb'] if m != run.node), default=0)
            s += self.w_fuel * (1 - pf) * (1 - best)
        if j in run.visited:
            s += 8 if pf < 1.0 else 2
        return s

    def choose_lane(self, run):
        nb = run.g['nodes'][run.node]['nb']
        ok = [j for j in nb if G.cost_ab(run.g, run.node, j) <= run.sh['jfuel']] or nb
        if self.slip(run):
            return ok[run.rng.below(len(ok))]
        return min(ok, key=lambda j: (self.lane_score(run, j), j))

    def next_action(self, run):
        a = self.endgame(run) or self.scavenge(run)
        if a:
            return a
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


class Human(Careful):
    """A PLAUSIBLE PLAYER (the owner's brief: "a 'fun' playthrough, not a
    'min-maxed' one"): sees only what the screens show, uses every system
    the game has, and makes mistakes at its `mistakes` rate. On top of the
    careful player's routing and dock routine it

      * takes MISSIONS off the boards it docks at (some, not all: what it
        can plausibly do - a destination within `reach` lanes, at most
        `max_msn` at once, HUNTs only with the appetite) and flies their
        steps; lets one lapse or ABANDONS one it cannot finish;
      * TRADES on what it has SEEN: buys a good where it is MADE HERE or
        MADE NEARBY when a station it has docked at (or the INTEL page)
        pays more, sells where the bid beats what the good cost; lands on a
        settled planet that wants what it carries; uses a BACK ROOM for
        contraband when it carries some (`smuggle` its appetite for buying
        any);
      * keeps `fuel_margin` units of jump fuel past the next lane when it
        can (a novice's 0 is how first runs strand), skims a gas giant
        when the sub tank is low, flies a leg past its sub tank only by
        mistake or with no station left (the drop-out roll);
      * FLEES an interception it reads as lost (`flee` the loss chance
        that makes it run) and pays a parley it cannot win;
      * buys upgrades, guns and utilities with the bank past its reserve;
      * between runs spends its CROWNS (META_WANT's order) and picks perks.

    Presets (POLICIES): `novice` - a first WREN run: careless, no fuel
    margin, takes missions it should not, trades blind; `competent` - a
    practised player: a fuel margin, missions on its way, trade on what it
    has seen, flees a bad fight."""

    name = 'human'
    # (the CROWNS balance pass 1, REGULUS-SPEC 15.10: a ship now and then
    # between the perks and upgrades - the owner's "roughly 1 ship and 1
    # upgrade/perk per run" - the campaign still flies its --cls)
    META_WANT = ('RESERVE CAN', 'JUMP TANK I', 'KITE', 'STARTER PURSE', 'NEST EGG', 'PERK SLOT 2',
                 'PILGRIM', 'JUMP TANK II', 'CONTRACTOR', 'CORSAIR', 'FUEL ATLAS', 'HAGGLER',
                 'MAGPIE', 'JUMP TANK III', 'WIDE HOLD', 'MEMORIAL I', 'LANTERN', 'JINK',
                 'RESERVE II', 'ATLAS', 'PERK SLOT 3', 'HARDPOINT', 'PORT FRIENDS', 'MASTIFF',
                 'SMUGGLER', 'KEEPSAKE', 'MEMORIAL II')
    PERK_WANT = ('RESERVE CAN', 'NEST EGG', 'CONTRACTOR', 'HAGGLER', 'JINK', 'WIDE HOLD',
                 'HARDPOINT', 'PORT FRIENDS', 'SMUGGLER', 'KEEPSAKE')

    def __init__(self, mistakes=0.05, risk=0.4, w_tier=4.0, w_fuel=30.0, salvage=True, outfit=True,
                 missions=True, max_msn=2, reach=2, hunt=0.5, trade=True, trade_frac=0.5,
                 margin=1.25, smuggle=0.0, fuel_margin=1, flee=0.4, skim=True, land=True,
                 docks=2, meta=None, perks=None, hands='person', tanks=2, forward=True):
        Careful.__init__(self, mistakes, risk, w_tier, w_fuel, salvage, outfit, hands)
        self.tanks = tanks
        self.forward = bool(forward)    # (2026-12-13) FORWARD FIRST routing (0: the old)
        self.missions, self.max_msn, self.reach, self.hunt = missions, max_msn, reach, hunt
        self.trade, self.trade_frac, self.margin, self.smuggle = trade, trade_frac, margin, smuggle
        self.fuel_margin, self.flee, self.skim, self.land, self.docks = fuel_margin, flee, skim, land, docks
        if meta:
            self.META_WANT = tuple(meta)
        if perks:
            self.PERK_WANT = tuple(perks)

    # -- the lane: REGULUS, bent toward the log's destinations ------------------------
    def fuel_reach(self, run, j, t, depth, came):
        """The chance, by what the map shows (Know.fuel: the scan's odds, a
        seen system's facts), that jump fuel is bought within `depth` more
        lanes of landing at j with `t` units - the plan a player makes
        looking at the galaxy map's digits and FUEL SOLD"""
        pf = run.know.fuel(j)
        if pf >= 0.99 or not depth:
            return pf
        best = 0.0
        for m in run.g['nodes'][j]['nb']:
            c = G.cost_ab(run.g, j, m)
            if m != came and c <= t:
                best = max(best, self.fuel_reach(run, m, t - c, depth - 1, j))
        return pf + (1 - pf) * best

    def lane_score(self, run, j):
        k = run.know
        if j == run.g['regulus']:
            return -1e9
        c = G.cost_ab(run.g, run.node, j)
        s = 10.0 * k.to_reg[j] + self.w_tier * k.tier(j) * (1.0 - self.risk)
        depth = 2 if self.fuel_margin >= 1 else 1
        s += self.w_fuel * 4 * (1 - self.fuel_reach(run, j, run.sh['jfuel'] - c, depth, run.node))
        if j in run.visited:
            s += 8 if k.fuel(j) < 1.0 else 2
        for kk, node, p, dk in run.mission_targets():
            if kk == M.END_SLOT or node == run.node:
                continue
            h = G.hops(run.g, j).get(node, 9)
            s += 5.0 * h - 5.0 * G.hops(run.g, run.node).get(node, 9)    # (closer: cheaper)
        return s

    SELLS_P = 0.75                  # (Know.fuel) a system counted as a fuel source ahead
    AHEAD = 3                       # lanes of the road ahead the reserve looks along

    def dry_reserve(self, run, j):
        """(2026-12-13, the owner: "if it CAN save up for dry spots ahead?
        That is the play intent") THE RESERVE: the jump fuel the road ahead
        of j needs - the cheapest forward lane at each step (fewer hops to
        REGULUS) summed until a system the map says sells (Know.fuel >=
        SELLS_P), up to AHEAD lanes; 0 at a seller or REGULUS"""
        g, k = run.g, run.know
        need, n = 0, j
        for _ in range(self.AHEAD):
            if n == g['regulus'] or k.fuel(n) >= self.SELLS_P:
                return need
            fw = [m for m in g['nodes'][n]['nb'] if k.to_reg[m] < k.to_reg[n]]
            if not fw:
                return need
            m = min(fw, key=lambda m: (G.cost_ab(g, n, m), -k.fuel(m), m))
            need += G.cost_ab(g, n, m)
            n = m
        return need

    def detour_ok(self, run, cost, rejoin):
        """A detour of `cost` units (out and back to the road) is taken only
        when the tank after it still covers the road ahead's RESERVE from
        `rejoin` plus `fuel_margin` - and never when the road ahead of HERE
        is already beyond the tank (a risky road: no detour at all)"""
        if self.dry_reserve(run, run.node) > run.sh['jfuel']:
            return False
        return run.sh['jfuel'] - cost >= self.dry_reserve(run, rejoin) + self.fuel_margin

    def choose_lane(self, run):
        """FORWARD FIRST (2026-12-13): a lane toward REGULUS (fewer hops) is
        always a candidate; a SIDE or BACK lane only as a detour the tank
        can afford over the road's RESERVE (detour_ok: the lane, and the
        reserve from where it lands). Short of both (nothing forward
        affordable), any affordable lane, scored - the fuel term then finds
        the likeliest seller. A competent player (fuel_margin >= 1) also
        takes a lane only when it can leave the system it lands in again
        (the tank after it covers that node's cheapest lane) or the map SAYS
        fuel is sold there"""
        nb = run.g['nodes'][run.node]['nb']
        ok = [j for j in nb if G.cost_ab(run.g, run.node, j) <= run.sh['jfuel']] or nb
        if self.slip(run):
            return ok[run.rng.below(len(ok))]
        if self.forward:
            here = run.know.to_reg[run.node]
            fwd = [j for j in ok if run.know.to_reg[j] < here]
            side = [j for j in ok if j not in fwd and
                    self.detour_ok(run, G.cost_ab(run.g, run.node, j), j)]
            if fwd or side:
                run.used['detour'] += bool(side) and not fwd
                ok = fwd + side
        if self.fuel_margin >= 1:
            safe = [j for j in ok if j == run.g['regulus'] or run.know.fuel(j) >= 0.99 or
                    run.sh['jfuel'] - G.cost_ab(run.g, run.node, j) >= G.cmin(run.g, j)]
            ok = safe or ok
        return min(ok, key=lambda j: (self.lane_score(run, j), j))

    # -- in a system ------------------------------------------------------------------
    def next_action(self, run):
        a = self.endgame(run) or self.scavenge(run)
        if a:
            return a
        if not hasattr(run, '_hu') or run._hu[0] != run.node:
            run._hu = (run.node, set())
        done = run._hu[1]
        # 1. the log's steps placed in this system
        for k, node, p, dk in run.mission_targets():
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
                cost = run.leg_cost(p)[0]
                if cost <= run.sh['sfuel'] or self.slip(run):
                    return ('visit', p)
        # 2. what cannot be finished goes (a competent player abandons; a novice lets it lapse)
        if self.mistakes < 0.1:
            for k, node, p, dk in run.mission_targets():
                if k == M.END_SLOT:
                    continue
                e = M.entry(run.msn.m, k)
                h = G.hops(run.g, run.node).get(node, 9)
                if (1 <= e['lanes'] <= 253 and h > e['lanes']) or (e['lanes'] == M.ML_INSYS and node != run.node):
                    return ('abandon', k, 'out of reach')
        # 3. the careful routine: fuel, repair, salvage, selling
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
        if self.fuel_margin >= 1 and run.sh['jfuel'] < run.jcap() and not self.stocking(run):
            # (a dry system, the tank not full: look round the bodies - a hidden
            # FUEL CACHE is found at its anchor, 22.9; an event may give fuel)
            sy, _ = run.system(run.node)
            gate = min(run.gates().values(), key=lambda g_: run.leg_cost(g_)[0])
            for p in sorted(run.unvisited(), key=lambda i: (run.leg_cost(i)[0], i)):
                if sy['pois'][p]['kind'] not in (N.K_PLANET, N.K_BELT, N.K_BEACON) or ('x', p) in done:
                    continue
                if run.leg_cost(p)[0] + run.leg_cost(gate, N.ppos(sy['pois'][p]))[0] + 2 <= run.sh['sfuel']:
                    done.add(('x', p))
                    run.used['explore'] += 1
                    return ('visit', p)
        if self.skim and run.sh['sfuel'] < run.scap() // 2:
            for gi in run.giants():
                if ('s', gi) not in done and run.leg_cost(gi)[0] <= run.sh['sfuel']:
                    done.add(('s', gi))
                    return ('skim', gi)
        if self.salvage:
            for poi, kind in run.works():
                if ('w', poi) in done:
                    continue
                cost = run.leg_cost(poi)[0]
                if cost + 6 <= run.sh['sfuel'] and run.leg_risk(poi) <= 25 * (1 + self.risk):
                    done.add(('w', poi))
                    return ('work', poi)
        # 4. the markets: a look at a station or two (boards, prices), a settlement
        ndock = sum(1 for x in done if isinstance(x, int))
        if ndock < self.docks:
            for s in sorted(run.stations(), key=lambda i: (run.leg_cost(i)[0], i)):
                if s in done or run.station_plain(s)['svc'] & SH.SVC_MARKET:
                    continue
                if run.leg_cost(s)[0] + 4 <= run.sh['sfuel']:
                    done.add(s)
                    return ('dock', s)
        if self.land and self.trade and run.hold_goods_value() > 0:
            for p in self.settlements(run):
                if ('l', p) not in done and run.leg_cost(p)[0] + 4 <= run.sh['sfuel']:
                    done.add(('l', p))
                    return ('land', p)
        # 5. the gate
        nxt = self.choose_lane(run)
        gate = run.gates()[nxt]
        if run.sh['sfuel'] < run.leg_cost(gate)[0] + 2:
            s = self.nearest_station(run)
            if s is not None and s not in done:
                done.add(s)
                return ('dock', s)
            for gi in run.giants():
                if ('s', gi) not in done:
                    done.add(('s', gi))
                    return ('skim', gi)
        return ('gate', nxt)

    def reserve(self, run, dock):
        """Credits held back for fuel before gear: `tanks` jump tanks and a sub
        tank at this station's prices, and RESERVE_CR (a practised player
        knows a WREN's next tank is the run: two; a novice one)"""
        p = dock.prices()
        return self.RESERVE_CR + self.tanks * run.jcap() * p['j'] + run.scap() * p['s']

    def leave_ok(self, run):
        """Not with an IN-SYSTEM mission's step still to fly here (24.7: the
        lane would FAIL it) - unless it was tried already"""
        for k, node, p, dk in run.mission_targets():
            e = M.entry(run.msn.m, k)
            if k != M.END_SLOT and e['lanes'] == M.ML_INSYS and node == run.node:
                key = ('m', k, e['step'], p)
                if not hasattr(run, '_hu') or key not in run._hu[1]:
                    return False
        return True

    def mission_station(self, run, k):
        st = run.msn.step(M.entry(run.msn.m, k)['hdr'], M.entry(run.msn.m, k)['step'])
        sy, _ = run.system(run.node)
        c = [i for i in run.stations() if not 1 <= st['sfac'] <= 6
             or sy['pois'][i].get('faction', 0) == st['sfac']]
        return min(c, key=lambda i: (run.leg_cost(i)[0], i)) if c else None

    def settlements(self, run):
        sy, _ = run.system(run.node)
        return [i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_PLANET and run.settled(i)]

    # -- the dock ---------------------------------------------------------------------
    def at_dock(self, run, dock):
        run.seen_market(dock)
        dock.sell_goods(want=lambda it, bid: self.worth_selling(run, it, bid))
        if self.smuggle or run.hold_contra():
            for it in list(SH.CONTRA):
                if SH.hold_units(run.v['hold'], it) and dock.back_room() and self.risk >= 0.3:
                    dock.backroom_sell(it, 1)
        if not self.slip(run):
            dock.refuel()
        if not self.slip(run):
            dock.repair()
        dock.rearm(keep=self.reserve(run, dock))
        if self.missions:
            self.take_missions(run, dock)
        if self.outfit:
            self.shop(run, dock)
            self.upgrades(run, dock)
        if self.trade:
            self.buy_goods(run, dock)
        dock.refuel()

    def worth_selling(self, run, it, bid):
        h = run.held.get(it)
        if not h or not h[0]:
            return True                 # (salvage, a pod, a gift: whatever it fetches)
        avg = h[1] / h[0]
        if run.rng.chance(self.mistakes):
            return True                 # (sold in a hurry)
        return bid >= avg * 1.05 or run.free_cells() == 0

    def take_missions(self, run, dock):
        b = dock.board()
        for x in sorted(b, key=lambda x: -x['pay']):
            if M.count(run.msn.m) >= self.max_msn:
                break
            if not self.wants_offer(run, x, dock):
                continue
            dock.take(x)

    def wants_offer(self, run, x, dock=None):
        if self.slip(run):
            return True                 # (took it without reading it)
        if x['type'] == 'HUNT' and not run.rng.chance(self.hunt * (0.5 + self.risk)):
            return False
        if x['hops'] > self.reach:
            return False
        if x['limit'] and x['hops'] + 1 > x['limit']:
            return False
        if x['dest'] == run.node or not self.forward:
            if x['dest'] != run.node and run.know.to_reg[x['dest']] > run.know.to_reg[run.node] + 1:
                return False            # (it goes the wrong way)
            return True
        # (2026-12-13) FORWARD FIRST: a mission off the forward way is a
        # DETOUR (detour_ok): a BACKWARD one (deeper than here) its way
        # twice, a SIDE one its way and the lane on - less the refund a
        # backward one pays at its end (24.4.1.4) - the tank counted as this
        # dock will fill it (what it still sells)
        here, there = run.know.to_reg[run.node], run.know.to_reg[x['dest']]
        if there < here:
            return True
        way = G.route_cost(run.g, run.node, x['dest'])[0]
        cost = way + (way if there > here else G.cmin(run.g, x['dest']))
        cost -= M.BACK_JF if there > here else 0
        fill = min(dock.jfuel_left(), run.jcap() - run.sh['jfuel']) if dock else 0
        run.sh['jfuel'] += fill
        try:
            return self.detour_ok(run, cost, run.node)
        finally:
            run.sh['jfuel'] -= fill

    def upgrades(self, run, dock):
        """A grade on the gun or the drive when the bank allows past the reserve"""
        if not dock.offers(SH.SVC_OUTFIT):
            return
        reserve = self.reserve(run, dock) * 1.5
        for sl, stat in ((SH.SL_GUN, SH.UP_POWER), (SH.SL_GUN, SH.UP_RATE), (SH.SL_DRIVE, SH.UPD_TURN),
                         (SH.SL_SHIELD, SH.UPS_CAPACITY), (SH.SL_DRIVE, SH.UPD_SPEED)):
            if run.v['credits'] - SH.up_price(dock.st, 1) < reserve:
                return
            row = (SH.O_UP, stat)
            if row in SH.outfit_rows(run.v, dock.st, sl):
                ok, why, new = SH.outfit_entry(run.v, dock.st, sl, row)
                if ok and new >= reserve:
                    dock.upgrade(sl, stat)

    def buy_goods(self, run, dock):
        """Buy a good MADE HERE or MADE NEARBY when the player has SEEN a
        better bid for it (a market docked at, the INTEL page) - or, a
        novice, on the word MADE HERE alone"""
        g = dock.goods()
        if not g:
            return
        budget = (run.v['credits'] - self.reserve(run, dock)) * self.trade_frac
        if budget <= 0:
            return
        best = None
        for it, m in g.items():
            if not m['stock'] or not m['ask'] or m['role'] not in (SH.R_P, SH.R_R):
                continue
            if it in SH.CONTRA and not (self.smuggle and run.rng.chance(self.smuggle)):
                continue
            seen = run.best_seen(it)
            if seen:
                gain = seen / m['ask']
            elif self.mistakes >= 0.1 and m['role'] == SH.R_P:
                gain = self.margin          # (a novice: MADE HERE must be cheap)
            else:
                continue
            if gain >= self.margin and (best is None or gain > best[0]):
                best = (gain, it, m)
        if best:
            gain, it, m = best
            q = min(m['stock'], int(budget // m['ask']))
            if q > 0:
                dock.buy_goods(it, q)

    def at_surface(self, run, surf):
        g = surf.goods()
        for it, m in g.items():
            if m['bid'] and SH.hold_units(run.v['hold'], it) and self.worth_selling(run, it, m['bid']):
                surf.sell(it)
        for it, m in g.items():
            seen = run.best_seen(it)
            if m['ask'] and m['stock'] and seen and seen >= m['ask'] * self.margin:
                surf.buy(it, max(1, int(max(0, run.v['credits'] - 400) * self.trade_frac // m['ask'])))

    # -- fights -----------------------------------------------------------------------
    def on_intercept(self, run, en):
        if self.mistakes >= 0.1:            # (a novice panics now and then, else fights)
            return 'flee' if run.rng.chance(self.mistakes) else 'fight'
        if en['tier'] < 2:
            return 'fight'                  # (an early tier: not worth a thought)
        lose, _ = run.fm.odds(fit_of(run), en, run.pilot)
        if lose <= self.flee:
            return 'fight'
        lf, _ = run.fm.odds(fit_of(run), dict(en, flee=True), run.pilot)   # (a loaded hold
        return 'flee' if lf < lose else 'fight'                         # is slow: 19.3)

    def on_talk(self, run, kind, ways):
        return max(range(len(ways)), key=lambda i: (way_score(run, ways[i], self.risk), -i))


def way_score(run, w, risk=0.4):
    """A way through a talk as a player weighs it: what it leaves in the
    bank, the hold and the tanks, a mission step taken (or its pay), less a
    mission failed and a fight not wanted"""
    c = w['ctx']
    s = c['credits'] + hold_value(TK._cells(c))
    s += 90 * (c.get('jfuel', 0) - run.sh['jfuel']) + 2 * (c.get('sfuel', 0) - run.sh['sfuel'])
    m = c.get('msn')
    if m is not None:
        s += 400 * (m.m[M.O_MDONE] - run.msn.m[M.O_MDONE])
        for k in range(M.LOG_N):
            a0, a1 = M.active(run.msn.m, k), M.active(m.m, k)
            if a1 and not a0:
                s += 200                    # (taken)
            elif a0 and a1 and M.entry(m.m, k)['step'] > M.entry(run.msn.m, k)['step']:
                s += 150                    # (a step on)
        s -= 300 * sum(1 for x in m.said if x == M.SAID[M.FAILED])
    if w['outcome'] == 'fight':
        s -= 300 * (1.0 - risk)
    return s


def _hold_goods_value(self):
    return sum(SH.ITEMS[it]['value'] * n for it, n in self.v['hold']
               if it and it < SH.I_ARMOURY and not SH.ITEMS[it]['flags'] & (SH.ITF_KEEP | SH.ITF_MISSION))


Run.hold_goods_value = _hold_goods_value

# (the CROWNS balance pass 1, REGULUS-SPEC 15.10.7: each store plan holds
# every catalogue entry, ships among them, so a campaign measures the runs to
# own everything; a run 1 of either buys a ship and one or two items)
NOVICE = dict(mistakes=0.15, risk=0.6, max_msn=3, reach=3, hunt=0.8, fuel_margin=0, trade_frac=0.6,
              docks=1, skim=False, smuggle=0.0, w_fuel=15.0, hands='greenhorn', tanks=1,
              meta=('STARTER PURSE', 'NEST EGG', 'KITE', 'RESERVE CAN', 'JUMP TANK I', 'PILGRIM',
                    'PERK SLOT 2', 'HAGGLER', 'CORSAIR', 'JUMP TANK II', 'WIDE HOLD', 'MAGPIE', 'JINK',
                    'MEMORIAL I', 'LANTERN', 'JUMP TANK III', 'FUEL ATLAS', 'ATLAS', 'CONTRACTOR',
                    'PORT FRIENDS', 'RESERVE II', 'MASTIFF', 'PERK SLOT 3', 'SMUGGLER', 'KEEPSAKE',
                    'HARDPOINT', 'MEMORIAL II'),
              perks=('NEST EGG', 'RESERVE CAN', 'HAGGLER', 'WIDE HOLD', 'JINK'))
COMPETENT = dict(mistakes=0.03, risk=0.35, max_msn=2, reach=2, hunt=0.4, fuel_margin=1, flee=0.35,
                 docks=2, skim=True, smuggle=0.15, w_fuel=30.0, hands='person', tanks=2,
                 meta=('JUMP TANK I', 'RESERVE CAN', 'PILGRIM', 'JUMP TANK II', 'PERK SLOT 2', 'CORSAIR',
                       'FUEL ATLAS', 'JUMP TANK III', 'CONTRACTOR', 'LANTERN', 'RESERVE II', 'STARTER PURSE',
                       'MEMORIAL I', 'MAGPIE', 'JINK', 'KITE', 'PERK SLOT 3', 'ATLAS', 'HAGGLER', 'KEEPSAKE',
                       'HARDPOINT', 'MASTIFF', 'NEST EGG', 'WIDE HOLD', 'PORT FRIENDS', 'SMUGGLER',
                       'MEMORIAL II'),
                 perks=('RESERVE CAN', 'CONTRACTOR', 'JINK', 'HAGGLER', 'KEEPSAKE', 'NEST EGG'))
POLICIES = {'beeline': Beeline, 'careful': Careful, 'human': Human,
            'novice': lambda **kw: Human(**dict(NOVICE, **kw)),
            'competent': lambda **kw: Human(**dict(COMPETENT, **kw))}


def _split_policies(specs):
    """Policy specs may also be separated by COMMAS ('competent,careful'):
    a comma token that carries '=' and no ':' is a keyword of the spec
    before it ('careful:mistakes=0.1,risk=0.8'), any other starts a new
    spec. -> the specs."""
    out = []
    for spec in specs:
        for tok in spec.split(','):
            tok = tok.strip()
            if not tok:
                continue
            if out and '=' in tok and ':' not in tok and ':' in out[-1]:
                out[-1] += ',' + tok
            else:
                out.append(tok)
    return out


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


def _k_upg(v):
    """(12.7.5.3) the five grades' price ladder x v / 100 (and the worth
    that follows it)"""
    base = getattr(SH, '_UP_PRICE0', SH.UP_PRICE)
    SH._UP_PRICE0 = base
    SH.UP_PRICE = tuple(max(1, x * int(v) // 100) for x in base)
    SH.UP_WORTH = tuple(sum(SH.UP_PRICE[:g]) for g in range(SH.UP_GRADE_MAX + 1))


def _k_fuel(name):
    def f(v):
        SH.FUEL[name] = int(v)
    return f


def _k_mod(mod, name):
    def f(v):
        setattr(mod, name, int(v))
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
    'jhome': (_k_fuel('jhome'), 'jump fuel units at each of the home\'s other stations (rrship FUEL jhome, 2)'),
    'jamt_lo': (_k_fuel('jamt_lo'), 'a stocking station\'s least jump fuel units (rrship FUEL jamt_lo, 1)'),
    'perk_jfuel': (_k_fuel('perk_jfuel'), 'RESERVE CAN\'s jump fuel (rrship FUEL perk_jfuel, 1)'),
    'upg': (_k_upg, '% the upgrade PRICE LADDER (rrship UP_PRICE, 12.7.5.3) scaled by'),
    'back_mult': (_k_mod(M, 'BACK_MULT'), 'x a backward mission\'s pay (rrmsn BACK_MULT, 2)'),
    'con_pay': (_k_mod(M, 'CON_PAY'), 'CONTRACTOR\'s pay %% (rrmsn CON_PAY, 125)'),
    'sites': (None, '0: the systems carry no SITES (run-level; 1 as shipped)'),
    'danger_scale': (None, 'x every zone\'s and system\'s interdiction danger (run-level)'),
    'credits_add': (None, '+ CR at the run\'s start (run-level)'),
    'pg': (None, '0: no GUARANTEED MEETING (REGULUS-SPEC 23.18.7; run-level, 1 as shipped)'),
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


def campaign_seed(gseed, i):
    """Run i of a campaign's galaxy: a new galaxy each run (NEW RUN rolls one)"""
    return gseed if i == 0 else (h32('campaign', gseed, i) & 0xFFFF) or 1


def meta_after(meta, award, end):
    """THE END OF A RUN in META (rrship.run_end's counting): the award paid,
    the run counted, a death (killed, stranded, adrift, broke, gave up) or
    a win, the tutorial seen"""
    m = dict(meta)
    m['pts'] = min(0xFFFF, m['pts'] + award)
    m['runs'] = min(0xFFFF, m['runs'] + 1)
    key = 'wins' if end == 'regulus' else 'deaths'
    m[key] = min(0xFFFF, m[key] + 1)
    m['last'] = award
    m['mflags'] |= SH.MF_TUTOR
    return m


def run_card(cards, gseed, i):
    """(REGULUS-SPEC 26.18) the pilot CARD a run flies: None or 0 VANCE (every
    run, as before), 'all' the six in turn - the galaxy and the run's index -
    so a campaign's END fights are every pilot's, or a card's number"""
    if cards == 'all':
        return (gseed + i) % SH.PILOT_N
    return int(cards or 0)


def run_job(job):
    """One job (a worker's): job = (gseed, cls, policy spec, pilot (None:
    the policy's hands), omni, knobs, trace, meta jtank level, runs (a
    CAMPAIGN of this many runs: META carried - the CROWNS earned spent by
    the policy between runs, its perks picked - each run a new galaxy),
    missions) -> ([result a run], new table rows)."""
    gseed, cls, pspec, pilot, omni, knobs, trace, jlevel = job[:8]
    runs = job[8] if len(job) > 8 else 1
    missions = job[9] if len(job) > 9 else True
    cards = job[10] if len(job) > 10 else None
    meta = SH.meta_new()
    if jlevel:
        meta = dict(meta, store=bytes([jlevel]) + bytes(meta['store'][1:]))
    out = []
    for i in range(runs):
        pol = make_policy(pspec)
        bought = []
        if i:
            meta, bought = pol.meta_shop(meta)
        picks = pol.meta_picks(meta)
        t0 = time.time()
        gs = campaign_seed(gseed, i)
        bg = run_card(cards, gseed, i)
        if bg:                          # (26.18) the card flown is a pilot MET
            meta = dict(meta, bg_unlocked=meta['bg_unlocked'] | 1 << bg)
        r = Run(gs, cls, pol, _FM, meta=meta, picks=picks, pilot=PILOTS[pilot or pol.hands],
                omniscient=omni, knobs=knobs, trace=trace, missions=missions, bg=bg)
        try:
            res = r.play()
        except Exception as e:      # a model refusing the bot's state is a FINDING, not a crash
            import traceback
            r.finish('error', '%s: %s' % (type(e).__name__, e))
            res = r.result()
            res['traceback'] = traceback.format_exc()[-800:]
        res['wall'] = time.time() - t0
        res.update(campaign=gseed, run_i=i, crowns_before=meta['pts'], meta_bought=bought,
                   meta_owned=[SH.CATALOGUE[k]['name'] for k in range(SH.CAT_N)
                               if SH.CATALOGUE[k]['kind'] != SH.CK_SHIP and SH.cat_owned(meta, k)])
        meta = meta_after(meta, res['crowns'], res['end'])
        out.append(res)
    new = dict(_FM.new)
    _FM.new.clear()
    return out, new


def _stream(path, rs):
    if path:
        with open(path, 'a') as f:
            for r in rs:
                f.write(json.dumps(r) + '\n')


def batch(seeds, classes, policies, pilot=None, omni=False, knobs=None, jobs=1, exact=False,
          samples=16, cache=None, trace=False, jlevel=0, progress=False, runs=1, missions=True,
          stream=None, cards=None):
    """Every (policy, class, galaxy) job, serially or on `jobs` workers ->
    (results, wall seconds). `stream`: a file each job's results are
    appended to as JSON lines the moment it ends (a long batch stopped
    part-way keeps what it did)."""
    knobs = dict(knobs or {})
    work = [(s, c, p, pilot, omni, knobs, trace, jlevel, runs, missions, cards)
            for p in policies for c in classes for s in seeds]
    if missions:
        enc_pack()                      # (built once, before the workers fork)
    t0 = time.time()
    out = []
    if jobs <= 1:
        _worker_init(knobs, exact, samples, cache)
        for w in work:
            out.append(run_job(w))
            _stream(stream, out[-1][0])
        fm = _FM
    else:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(jobs, _worker_init, (knobs, exact, samples, cache)) as pool:
            for k, x in enumerate(pool.imap_unordered(run_job, work, chunksize=1), 1):
                out.append(x)
                _stream(stream, x[0])
                if progress and (k % max(1, len(work) // 10) == 0 or k == len(work)):
                    sys.stderr.write('  rrplay: %d/%d jobs, %.0f s\n' % (k, len(work), time.time() - t0))
        fm = FightModel(exact, samples, cache)
        fm._sync()
    for _, new in out:
        fm.table.update(new)
    if not exact:
        fm.save()
    res = [r for rs, _ in out for r in rs]
    order = {w[:3]: k for k, w in enumerate(work)}        # (the work's order, whatever finished first)
    res.sort(key=lambda r: (order.get((r.get('campaign', r['gseed']), SH.CLASS_NAMES.index(r['cls']), r['policy']), 0),
                            r.get('run_i', 0)))
    return res, time.time() - t0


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
    fl = [f for f in fs if f.get('flee')]
    W('  fled %d times (%d got away, %d died); by cause: %s' % (
        len(fl), sum(1 for f in fl if f['res'] in ('escaped', 'stalemate', 'fled')),
        sum(1 for f in fl if f['res'] == 'lost'),
        ', '.join('%s %d' % (w, sum(1 for f in fs if f.get('why') == w))
                  for w in ('intercept', 'event', 'mission', 'beacon'))))
    fsec = [f['ticks'] / TICKS_S for f in fs if 'ticks' in f]
    if fsec:
        fsec.sort()
        W('  a fight lasts %.0f s median, %.0f s at the 90th percentile; hull lost %.1f a fight' % (
            fsec[len(fsec) // 2], fsec[int(len(fsec) * 0.9)],
            sum(f['took'] for f in fs if 'took' in f) / len(fsec)))
    W('')
    W('INCOME (mean per run: where the money came from)')
    inc = dict(missions=sum(r.get('msn_pay', 0) for r in results) / n,
               trade_profit=sum(r.get('trade_profit', 0) for r in results) / n,
               salvage=sum(r.get('salvage', 0) for r in results) / n,
               sales=sum(r['earned'].get('sell', 0) for r in results) / n,
               talks=sum(r['earned'].get('talk', 0) - r.get('msn_pay', 0) for r in results) / n)
    tot = sum(max(0, v) for v in inc.values()) or 1
    W('  ' + '  '.join('%s %.0f (%.0f%%)' % (k2, v, 100.0 * max(0, v) / tot) for k2, v in inc.items()))
    W('  (missions: pay of missions DONE; trade_profit: goods sold less what they cost; salvage:')
    W('   the units taken at their value; sales: everything else sold - salvage, pods, starting cargo)')
    W('')
    W('MISSIONS (mean per run)')
    mk = ('msn_take', 'msn_done', 'msn_failed', 'msn_lapsed', 'msn_abandon', 'msn_step', 'board')
    W('  ' + '  '.join('%s %.2f' % (k2[4:] if k2.startswith('msn_') else k2,
                                   sum(r['used'].get(k2, 0) for r in results) / n) for k2 in mk))
    names = {}
    for r in results:
        for ev, nm, _ in r.get('mlog') or []:
            if nm:
                x = names.setdefault(nm, [0, 0, 0])
                x[('taken', 'done', 'abandoned').index(ev) if ev in ('taken', 'done', 'abandoned') else 0] += 1
    W('  most taken (taken/done/abandoned): ' + ', '.join(
        '%s %d/%d/%d' % (nm, x[0], x[1], x[2]) for nm, x in sorted(names.items(), key=lambda kv: -kv[1][0])[:8]))
    W('')
    W('FUEL (runs that met it)')
    fk = ('sub_short', 'dry_out', 'gas_cloud', 'tanker', 'fuel_pirate', 'adrift', 'skim', 'lane_refused')
    W('  ' + '  '.join('%s %d' % (k2, sum(1 for r in results if r['used'].get(k2))) for k2 in fk))
    W('  stranded %.1f%%  adrift %.1f%%  broke %.1f%%  (fuel deaths %.1f%%)' % (
        _pct(sum(1 for r in results if r['end'] == 'stranded'), n),
        _pct(sum(1 for r in results if r['end'] == 'adrift'), n),
        _pct(sum(1 for r in results if r['end'] == 'broke'), n),
        _pct(sum(1 for r in results if r['end'] in ('stranded', 'adrift', 'broke')), n)))
    jr = [r for r in results if r.get('jfl')]
    if jr:                              # (the mission fuel pass) the jump fuel
        m = len(jr)                     # ledger, units a run: where it came from
        W('  jump fuel a run: bought %.2f, missions %.2f, other talks %.2f; lanes burnt %.2f' % tuple(
            sum(r['jfl'][k2] for r in jr) / m for k2 in ('buy', 'msn', 'other', 'lanes')))
        for col in (0, 1, 2):           # ...and in each of the first three columns
            rc = [r['jfcol'].get(col, r['jfcol'].get(str(col))) for r in jr]
            rc = [x for x in rc if x]
            if rc:
                W('    col %d (%d runs there): bought %.2f, missions %.2f, other %.2f; lanes %.2f' % (
                    col, len(rc), *(sum(x[k2] for x in rc) / len(rc) for k2 in ('buy', 'msn', 'other', 'lanes'))))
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


def end_report(results):
    """(REGULUS-SPEC 26.18) THE END FIGHTS by pilot card: the runs that met one,
    the runs that won through REGULUS, and every END fight fought (the fight
    record's why 'end') by its result - won, killed (a death), stalemate (the
    FIGHT_CAP: a timeout), escaped or fled"""
    L = ['THE END FIGHTS BY PILOT (the END MISSION\'s fights, every try)']
    L.append('  %-6s %5s %7s %6s %7s %6s %6s %6s %6s %8s' % (
        'pilot', 'runs', 'reached', 'won', 'fights', 'won', 'died', 't/o', 'other', 'med s'))
    rows = {}
    for r in results:
        c = r.get('card', 0)
        x = rows.setdefault(c, dict(runs=0, reach=0, win=0, res=[], ticks=[]))
        x['runs'] += 1
        fs = [f for f in r.get('fights') or [] if f.get('why') == 'end']
        x['reach'] += bool(fs)
        x['win'] += r['end'] == 'regulus'
        x['res'] += [f['res'] for f in fs]
        x['ticks'] += [f['ticks'] for f in fs]
    for c in sorted(rows):
        x = rows[c]
        n = len(x['res'])
        k = lambda *v: sum(1 for q in x['res'] if q in v)
        tk = sorted(x['ticks'])
        L.append('  %-6s %5d %7d %6d %7d %6d %6d %6d %6d %8.0f' % (
            SH.PILOTS[c]['name'][:6] if c < len(SH.PILOTS) else c, x['runs'], x['reach'], x['win'],
            n, k('won'), k('lost'), k('stalemate'), n - k('won', 'lost', 'stalemate'),
            tk[len(tk) // 2] / TICKS_S if tk else 0))
    L.append('')
    return '\n'.join(L)


def campaign_report(results, runs):
    """THE CAMPAIGN: run by run (the first a fresh pilot's, each later one
    with what the CROWNS before it bought)"""
    L = []
    W = L.append
    W('CAMPAIGN: RUN BY RUN (META carried: the CROWNS a run earned spent before the next)')
    W('  %-14s %-8s %3s %5s %6s %6s %6s %6s %6s %5s %5s %6s %6s %5s %6s' % (
        'policy', 'ship', 'run', 'n', 'win%', 'kill%', 'strd%', 'adrf%', 'other', 'col', 'lanes',
        'crowns', 'bank0', 'msns', 'trade'))
    grp = {}
    for r in results:
        grp.setdefault((r['policy'], r['cls'], r.get('run_i', 0)), []).append(r)
    for (p, c, i), rs in sorted(grp.items()):
        m = len(rs)
        e = lambda *x: _pct(sum(1 for r in rs if r['end'] in x), m)
        W('  %-14s %-8s %3d %5d %5.1f%% %5.1f%% %5.1f%% %5.1f%% %5.1f%% %5.1f %5.1f %6.0f %6.0f %5.2f %6.0f' % (
            p[:14], c, i + 1, m, e('regulus'), e('killed'), e('stranded'), e('adrift'),
            100 - e('regulus', 'killed', 'stranded', 'adrift'), sum(r['col'] for r in rs) / m,
            sum(r['lanes'] for r in rs) / m, sum(r['crowns'] for r in rs) / m,
            sum(r.get('crowns_before', 0) for r in rs) / m,
            sum(r['used'].get('msn_done', 0) for r in rs) / m, sum(r.get('trade_profit', 0) for r in rs) / m))
    W('')
    W('  what the CROWNS bought before each run (count of campaigns), and the perks flown:')
    for (p, c, i), rs in sorted(grp.items()):
        if not i:
            continue
        b, pk = {}, {}
        for r in rs:
            for x in r.get('meta_bought') or []:
                b[x] = b.get(x, 0) + 1
            for x in r.get('picks') or []:
                pk[x] = pk.get(x, 0) + 1
        W('  %-14s %-8s run %d: bought %s; perks %s' % (
            p[:14], c, i + 1, ', '.join('%s x%d' % kv for kv in sorted(b.items(), key=lambda kv: -kv[1])) or 'nothing',
            ', '.join('%s x%d' % kv for kv in sorted(pk.items(), key=lambda kv: -kv[1])) or 'none'))
    W('')
    return '\n'.join(L)


def trace_text(res):
    L = ['run: galaxy %04X %s %s pilot %s -> %s (%s)' % (res['gseed'], res['cls'], res['policy'],
                                                          res['pilot'], res['end'].upper(), res['why']),
         '  %d lanes, %d systems, %d kills, %d ticks, ~%.1f min, %d CROWNS' % (
             res['lanes'], res['systems'], res['kills'], res['ticks'], res['minutes'], res['crowns'])]
    if res.get('picks') or res.get('run_i'):
        L.append('  run %d of a campaign; perks %s; CROWNS before %d; upgrades owned %s' % (
            res.get('run_i', 0) + 1, ', '.join(res.get('picks') or []) or 'none', res.get('crowns_before', 0),
            ', '.join(res.get('meta_owned') or []) or 'none'))
    L.append('  income: missions %d CR, trade profit %d CR, salvage %d CR; spent fuel %d, repair %d, rearm %d, '
             'fit %d, goods %d, fines %d' % (res.get('msn_pay', 0), res.get('trade_profit', 0),
                                             res.get('salvage', 0), res['spent']['fuel'], res['spent']['repair'],
                                             res['spent']['rearm'], res['spent']['fit'],
                                             res['spent'].get('goods', 0), res['spent'].get('fines', 0)))
    if res.get('jfl'):
        j = res['jfl']
        L.append('  jump fuel: bought %d, missions %d, other talks %d; lanes burnt %d' % (
            j['buy'], j['msn'], j['other'], j['lanes']))
    if res.get('traceback'):
        L.append('  ERROR: ' + res['traceback'].replace('\n', '\n  '))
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
    every route, any stops, unlimited credits, a node's stations and its
    guaranteed FUEL CACHE (27.6) refilling the tank up to their whole stock
    (sold-out kept), no fuel from events, missions or perks. -> lanes or None."""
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
            if g['nodes'][i]['jcache']:     # (27.6) the guaranteed FUEL CACHE site
                n += SH.FUEL['jcache']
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

    # 0. policy lists split on commas without eating a spec's keywords
    chk(_split_policies(['competent,careful']) == ['competent', 'careful'] and
        _split_policies(['careful:mistakes=0.1,risk=0.8,competent']) ==
        ['careful:mistakes=0.1,risk=0.8', 'competent'], '--policy a,b is two policies')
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
    _, par = _ftalks()[fac]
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
            if r.end is None and r.node == dry[0]:
                # (27.7: STRANDED only once every POI here has been at)
                chk(not r.strand_test() or not r.unvisited(), 'galaxy %d: not stranded with POIs unvisited' % gs)
                r.vmap[r.node] = (1 << len(r.system(r.node)[0]['pois'])) - 1
                r.strand_test()
                chk(r.end == want, 'galaxy %d: a lane on %d jump fuel into a dry system, all of it seen -> %s'
                    % (gs, jf, r.end))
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
    # 8. MISSIONS: the board is rrmsn's; an offer TAKEN through its own talk is
    #    in the log at the pay rrmsn.pay gave it; the END MISSION is in slot 6
    taken = 0
    for gs in range(1, 30):
        r = Run(gs, SH.CORSAIR, make_policy('competent'), fm)
        chk(M.active(r.msn.m, M.END_SLOT), 'galaxy %d: the END MISSION in slot 6 at the start (25.4)' % gs)
        r.here = r.stations()[0]
        r.arrive(start=True)
        for poi in r.stations():
            d = Dock(r, poi, r.station(poi))
            for b in d.board():
                o = b['o']
                h = r.msn.header(o['hdr'])
                x = M.in_hash(gs, M.in_hash(gs, M.w_board(r.node, poi, o['row'])))  # (board's x, offer's hash)
                want = M.pay(h['v0'], r.g['nodes'][r.node]['tier'], (x & 255) >> 5, o['back'], r.msn.con)
                chk(o['pay'] == want, 'an offer\'s pay is rrmsn.pay\'s (%s)' % b['name'])
                n0 = M.count(r.msn.m)
                if d.take(b):
                    k = next(k for k in range(M.PLAYER_N) if M.active(r.msn.m, k)
                             and M.entry(r.msn.m, k)['hdr'] == o['hdr'])
                    chk(M.count(r.msn.m) == n0 + 1 and M.entry(r.msn.m, k)['pay'] == o['pay'],
                        'TAKEN through its talk: in the log at its pay (%s)' % b['name'])
                    chk(all(x['o']['hdr'] != o['hdr'] for x in d.board()),
                        'a taken offer is off the board (24.9.1)')
                    taken += 1
        if taken >= 6:
            break
    chk(taken >= 6, 'six offers taken through their talks (%d)' % taken)
    # 9. TRADE: a good bought is the engine's deal - the stock left falls by
    #    the units, the bank by their asks (rrship.here_market / here_deal)
    bought = 0
    for gs in range(1, 40):
        r = Run(gs, SH.CORSAIR, make_policy('competent'), fm)
        r.v['credits'] = 5000
        r.here = r.stations()[0]
        r.arrive(start=True)
        for poi in r.stations():
            d = Dock(r, poi, r.station(poi))
            for it, m in d.goods().items():
                if m['stock'] >= 2 and m['ask'] and it not in SH.CONTRA:
                    cr0 = r.v['credits']
                    q = d.buy_goods(it, 2)
                    chk(q == 2 and d.goods()[it]['stock'] == m['stock'] - 2 and cr0 - r.v['credits'] == 2 * m['ask'],
                        'galaxy %d: 2 %s bought: stock %d -> %d, %d CR' % (gs, SH.ITEMS[it]['name'], m['stock'],
                                                                         d.goods()[it]['stock'], cr0 - r.v['credits']))
                    bought += 1
                    break
        if bought >= 4:
            break
    chk(bought >= 4, 'four goods bought at home markets')
    # 10. PERKS AND UPGRADES: the run's start is rrship.run_start_terms'; the
    #     award is rrgal.meta_award's (MEMORIAL FUND I: x110/100)
    meta = dict(SH.meta_new(), perks_owned=(1 << SH.PK_CAN) | (1 << SH.PK_JINK), perk_slots=2)
    meta['store'] = bytes([1, SH.UPF_MEM1]) + bytes(14)
    r = Run(0x2A17, SH.WREN, make_policy('competent'), fm, meta=meta, picks=(SH.PK_CAN + 1, SH.PK_JINK + 1))
    chk(r.sh['jfuel'] == SH.FUEL['perk_jfuel'], 'RESERVE CAN: the run starts with %d jump fuel' % SH.FUEL['perk_jfuel'])
    chk(r.jcap() == SH.jtank_of(SH.WREN, 1), 'JUMP TANK I: the tank one unit bigger')
    # (the mission fuel pass) THE LEDGER: a step talk's `give JFUEL 1` lands
    # in the tank and under `msn`, said MISSION FUEL +1J; an event's under
    # `other`; RED: a mission's grant booked as `other`
    j0, n0 = r.sh['jfuel'], dict(r.jfl)
    r.talk_apply(r.talk_ctx(True, jfuel=j0 + 1), 'step')
    chk(r.sh['jfuel'] == j0 + 1 and r.jfl['msn'] == n0['msn'] + 1 and r.jfl['other'] == n0['other'],
        'the ledger: a mission step\'s grant is MISSION fuel (%r)' % r.jfl)
    r.talk_apply(r.talk_ctx(True, jfuel=j0 + 2), 'event')
    chk(r.jfl['other'] == n0['other'] + 1 and r.jfl['msn'] == n0['msn'] + 1,
        'the ledger: an event\'s grant is not (%r)' % r.jfl)
    # (2026-12-13) FORWARD FIRST: a detour only over the road's RESERVE -
    # RED: the reserve ignored (a detour on the last unit)
    pol = r.policy
    rs = pol.dry_reserve(r, r.node)
    r.sh['jfuel'] = rs + pol.fuel_margin + 3
    chk(pol.detour_ok(r, 3, r.node), 'a detour the tank covers over the reserve (%d) is taken' % rs)
    r.sh['jfuel'] = rs + pol.fuel_margin + 2
    chk(not pol.detour_ok(r, 3, r.node), 'a detour that eats the reserve (%d) is refused' % rs)
    r.sh['jfuel'] = j0
    chk(fit_of(r)['jink'] and not fit_of(Run(0x2A17, SH.WREN, make_policy('competent'), fm))['jink'],
        'JINK reaches the fight (PSP_JINK)')
    r.lanes, r.kills = 3, 2
    r.visited |= set(r.g['nodes'][r.node]['nb'][:2])
    base = G.META_SYS * len(r.visited) + G.META_JUMP * 3 + G.META_KILL * 2
    chk(r.crowns() == base * 110 // 100, 'MEMORIAL FUND I: the award x110/100 (%d)' % r.crowns())
    m2, got = make_policy('novice').meta_shop(dict(SH.meta_new(), pts=700))
    chk(got and all(SH.cat_owned(m2, SH._CAT_AT[x]) for x in got) and
        m2['pts'] == 700 - sum(SH.CATALOGUE[SH._CAT_AT[x]]['price'] for x in got),
        'the CROWNS store: what a policy buys is rrship.cat_buy\'s, paid (%s)' % got)
    want = sorted(e['name'] for e in SH.CATALOGUE if e['kind'] != SH.CK_SHIP or e['arg'])
    chk(all(sorted(make_policy(p).META_WANT) == want for p in ('novice', 'competent', 'human')),
        'every store plan holds every catalogue entry once, the ships among them (15.10.7)')
    # 11. FUEL AND COMBAT: a flight from a fight runs for rrsim's escape; a
    #     jump past the sub tank drops out and rolls (17.8.2)
    en = dict(ship=N.pick_enemy(4, 3, 1, 77), prof=1, tier=3, faction=4, pos=N.intercept_spawn(31), pilot=1)
    fl = fight_exact(dict(cls=SH.WREN, ship=SH.ship_fresh(SH.WREN), cargo=0), dict(en, flee=True),
                     PILOTS['human'], 13)
    chk(fl['res'] == 'escaped', 'an empty WREN flees a tier-4 FEDS ship: %s' % fl['res'])
    rolls = 0
    for gs in range(1, 12):
        r = Run(gs, SH.WREN, make_policy('beeline'), fm)
        r.here = r.stations()[0]
        sy, _ = r.system(r.node)
        r.P = list(N.ppos(sy['pois'][r.here]))
        r.arrive(start=True)
        far = max(range(len(sy['pois'])), key=lambda i: r.leg_cost(i)[0])
        r.sh['sfuel'] = 0
        r.travel(far)
        rolls += r.used['dry_out'] > 0
        chk(r.used['dry_out'] > 0 or r.end is not None, 'galaxy %d: a jump on an empty tank drops out' % gs)
    chk(rolls >= 8, 'the drop-out rolled (%d of 11)' % rolls)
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
    ap.add_argument('cmd', nargs='?', default='run', choices=('run', 'batch', 'campaign', 'reach', 'calibrate',
                                                              'knobs'))
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--seed', type=lambda x: int(x, 0), default=0x2A17, help='galaxy seed (run)')
    ap.add_argument('-n', type=int, default=50, help='galaxies 1..n (batch, reach)')
    ap.add_argument('--first', type=int, default=1, help='first galaxy seed (batch, reach)')
    ap.add_argument('--cls', default='WREN', help='class name(s) or ALL')
    ap.add_argument('--policy', default='careful', help="policy spec(s): 'careful', 'beeline:mistakes=0.1'")
    ap.add_argument('--pilot', default=None, choices=sorted(PILOTS),
                    help="the fight hands (default: the policy's - novice greenhorn, competent and human person (26.17), else bot)")
    ap.add_argument('--runs', type=int, default=3, help='campaign: runs in sequence, META carried')
    ap.add_argument('--no-missions', action='store_true', help='no mission pool (the old playbot\'s game)')
    ap.add_argument('--omniscient', action='store_true', help='the policy sees hidden state (an upper bound)')
    ap.add_argument('--exact-fights', action='store_true', help="every fight on rrsim's tick")
    ap.add_argument('--samples', type=int, default=16, help='fights a table key is fitted from')
    ap.add_argument('--cache', default=os.path.join(ROOT, 'build', 'rrplay', 'fights.json'))
    ap.add_argument('--jlevel', type=int, default=0, help='the CROWNS jump tank level (0..4)')
    ap.add_argument('-j', type=int, default=1, help='worker processes')
    ap.add_argument('--knob', action='append', help='NAME=VALUE (python3 tools/rrplay.py knobs)')
    ap.add_argument('--sweep', help='NAME=v1,v2,... : the batch once a value, a gradient table')
    ap.add_argument('--json', help='every run summary as JSON')
    ap.add_argument('--stream', help='each job\'s runs appended to this file as JSON lines as it ends')
    ap.add_argument('--cards', default='all', help='the pilot card a run flies: all (the six '
                    'in turn, so every pilot\'s END is flown; 26.18) or a card 0-5 (0 VANCE)')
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
    pols = _split_policies(pols)
    knobs = _knobs(a.knob)
    if a.cmd == 'run':
        res, wall = batch([a.seed], classes[:1], pols[:1], a.pilot, a.omniscient, knobs, 1,
                          a.exact_fights, a.samples, a.cache, True, a.jlevel, missions=not a.no_missions)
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
        pil = PILOTS[a.pilot or 'bot']
        for c in classes:
            fit = dict(cls=c, ship=SH.ship_fresh(c), cargo=0)
            for e in range(S.ENEMY_N):
                for prof in range(3):
                    for t in range(8):
                        fm.fitted(fit, dict(ship=e, prof=prof, tier=t, faction=3, pos=(0, 0, 0)), pil)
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
                              a.samples, a.cache, False, a.jlevel, runs=a.runs if a.cmd == 'campaign' else 1,
                              missions=not a.no_missions)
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
    camp = a.cmd == 'campaign'
    res, wall = batch(seeds, classes, pols, a.pilot, a.omniscient, knobs, a.j, a.exact_fights,
                      a.samples, a.cache, a.trace, a.jlevel, progress=True, runs=a.runs if camp else 1,
                      missions=not a.no_missions, stream=a.stream, cards=a.cards)
    if a.trace:
        for r in res:
            print(trace_text(r))
    title = '%s%s, pilot %s%s%s' % ('CAMPAIGN of %d runs, ' % a.runs if camp else '',
                                    'exact fights' if a.exact_fights else 'fight table', a.pilot or 'the policy\'s',
                                  ', OMNISCIENT' if a.omniscient else '',
                                  ', knobs ' + json.dumps(knobs) if knobs else '')
    print(report(res, title, wall))
    if camp:
        print(campaign_report(res, a.runs))
    print(end_report(res))
    print('  (%.3f s a run on the host, %d runs; %d workers)' % (sum(r['wall'] for r in res) / max(1, len(res)),
                                                              len(res), a.j))
    write_outputs(res, a.json, a.csv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
