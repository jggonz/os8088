#!/usr/bin/env python3
"""rrgal.py - Regulus Run, Phase 3: the host-side reference of SYSTEM
GENERATION and of the GALAXY (docs/plans/REGULUS-GALAXY-PLAN.md).

    python3 tools/rrgal.py --selfcheck [--seeds N]   generator + galaxy proofs
    python3 tools/rrgal.py system SEED [--tier T]    one generated system, dumped
    python3 tools/rrgal.py samples                   three systems and a galaxy
    python3 tools/rrgal.py stats [--seeds N]         rejection rate, cycles, sizes
    python3 tools/rrgal.py galaxy GSEED              one galaxy, dumped
    python3 tools/rrgal.py lane                      the wormspace options' costs
    python3 tools/rrgal.py pics --out DIR            every picture the plan cites

Standard library only. It IMPORTS tools/rrnav.py (and through it rrsim,
rrrender and rrtables) and changes none of them. A generated system is the
SAME dict rrnav.KESTREL is, so every proof rrnav has - the nudge, the six
squares, the jump, interception, nav_tick's record and replay - runs on it
unchanged, and `--selfcheck` runs them over N seeds.

STAGE 1 IS THE SYSTEM GENERATOR (the owner, 2026-12-06): systems are
generated in the game from a 16-bit seed, standalone - SETUP flies
"SYSTEM <seed>" before any galaxy exists. Stage 2, the galaxy, CONSUMES it:
galaxy seed + node -> system seed, and the node's tier, faction and gate
bearings ride in the generation CONTEXT.

Every routine here is the integer arithmetic NAV's 8086 code will do, one
rrsim LCG draw per random decision (rrnav.lcg), and counts its operations
through rrnav's Ops so `stats` prices a generation in cycles. The RULES are
data tables (TIERS, BANDS, PLANET_CLASSES, STATION_WORDS, ...) with neutral
placeholders; RULESET is the extension point the story/mission work fills.
"""
import argparse
import math
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrnav as N      # noqa: E402
from rrnav import C, priced    # noqa: E402

T, R, S = N.T, N.R, N.S

GENVER = 1              # the generator's version: byte 9 of the record head
#                         (0 = authored). A recording names it; a change to
#                         any table or step below that moves a byte of any
#                         seed's record is a new GENVER.
RULESET = 0             # the rule set (extension point): 0 = "what exists
#                         today". The story work adds rule sets as data.

# =====================================================================
# THE GENERATOR'S RANDOM STREAM: rrsim's LCG, one draw a decision
# =====================================================================


class Stream:
    """The LCG (rrsim.draw, rrnav.lcg): seed = seed * 25173 + 13849; a draw
    is the high byte. range(n) = (draw * n) >> 8: one MUL, no DIV."""

    def __init__(self, seed):
        self.seed = seed & 0xFFFF
        self.draws = 0

    def draw(self):
        self.seed, r = N.lcg(self.seed)
        self.draws += 1
        return r

    def range(self, n):
        C(mul=1, alu=1)
        return (self.draw() * n) >> 8

    def span(self, lo, hi):
        """lo..hi inclusive, one draw (hi - lo < 256 * k: the MUL's product)."""
        C(mul=1, alu=2)
        return lo + ((self.draw() * (hi - lo + 1)) >> 8)

    def chance(self, odds):
        """True with odds/256."""
        C(alu=1)
        return self.draw() < odds


def mix(a, b):
    """A seed from two words (the galaxy's node -> system seed): three LCG
    steps of a ^ (b * 40503). 2 MULs."""
    s = (a ^ ((b * 40503) & 0xFFFF)) & 0xFFFF
    for _ in range(3):
        s = (s * 25173 + 13849) & 0xFFFF
    C(mul=4, alu=6, mem=2)
    return s


# =====================================================================
# THE RULES, as data (neutral placeholders: what exists today)
# =====================================================================

# Orbital BANDS round the sun, su: a planet or the belt takes one band, so
# no two can collide radially; the gates' ring is outside the last.
BANDS = [(3000, 3800), (4600, 6400), (7400, 9200), (10200, 12000), (12800, 13800)]
GATE_R = (14600, 15400)
GATE_SEP = 40                   # 1/1024 turn: two gates' bearings at least (2,300 su apart at 14,600)
NEB_R = (17500, 20000)          # the nebula: far outside, clamped to +-16000

# A planet's size class: (r lo, r hi, materials it may wear, shade lo, hi),
# and which bands each class may sit in (bit per band).
PLANET_CLASSES = [
    dict(r=(10, 24), mats=('red', 'hull', 'steel'), shade=(3, 5), bands=0b00111),     # rock
    dict(r=(30, 60), mats=('steel', 'green', 'red'), shade=(4, 6), bands=0b11110),    # world
    dict(r=(80, 120), mats=('green', 'violet', 'steel'), shade=(4, 6), bands=0b11100),  # giant
]
SUN_R = (120, 170)
SUN_SHADE = (5, 7)

# TIERS: the danger gradient (the galaxy's column; SETUP's "SYSTEM <seed>"
# is tier 1). Every number a PLACEHOLDER in KESTREL's range; the story work
# replaces rows, it does not change the code that reads them.
#   planets lo..hi, stations lo..hi, odds (of 256) of a belt, a nebula, a
#   beacon, a wreck; dangers: open space, the belt ring, the gate lane, a
#   station's patrol disc, the inner disc; the encounter rows' tier shift
TIERS = [
    dict(pl=(3, 4), st=(2, 3), belt=160, neb=96, beacon=192, wreck=32,
         d_open=10, d_ring=64, d_lane=32, d_patrol=0, d_inner=4, shift=0),
    dict(pl=(3, 5), st=(2, 3), belt=192, neb=128, beacon=160, wreck=64,
         d_open=18, d_ring=90, d_lane=48, d_patrol=0, d_inner=6, shift=1),
    dict(pl=(2, 5), st=(1, 3), belt=192, neb=128, beacon=128, wreck=96,
         d_open=24, d_ring=100, d_lane=56, d_patrol=4, d_inner=8, shift=2),
    dict(pl=(2, 5), st=(1, 2), belt=208, neb=144, beacon=96, wreck=128,
         d_open=30, d_ring=112, d_lane=64, d_patrol=8, d_inner=10, shift=3),
    dict(pl=(2, 4), st=(1, 2), belt=224, neb=160, beacon=64, wreck=160,
         d_open=36, d_ring=124, d_lane=72, d_patrol=12, d_inner=14, shift=4),
    dict(pl=(2, 4), st=(1, 2), belt=224, neb=176, beacon=64, wreck=192,
         d_open=44, d_ring=136, d_lane=84, d_patrol=16, d_inner=18, shift=5),
    dict(pl=(1, 4), st=(1, 1), belt=240, neb=192, beacon=32, wreck=208,
         d_open=52, d_ring=148, d_lane=96, d_patrol=24, d_inner=24, shift=6),
    dict(pl=(1, 3), st=(1, 1), belt=240, neb=208, beacon=32, wreck=224,
         d_open=60, d_ring=160, d_lane=108, d_patrol=32, d_inner=32, shift=7),
]

# ENCOUNTER TABLES: KESTREL's three as the base rows (open, belt, lane);
# a tier moves 8 * shift of weight from row 0 (the fighter) to row 1 (the
# gunship). faction 0 in a row is "the system's own": the station
# faction placeholder (the galaxy's sector faction, later the RULES').
ENC_BASE = [
    [(128, 3, 0, 0), (96, 3, 2, 2), (32, 3, 1, 1), (0, 0, 0, 0)],      # open: pirates
    [(64, 3, 0, 0), (160, 3, 2, 2), (32, 3, 1, 1), (0, 0, 0, 0)],      # belt raiders
    [(96, 4, 0, 0), (32, 3, 2, 2), (128, 4, 1, 1), (0, 0, 0, 0)],      # lane: gunships
]
OWN_FACTIONS = (1, 2)           # station owners today (MERIDIAN, GORSE CO)

# PROPS: a local kind's model by (kind, variant). Today every row is the
# model KESTREL uses (MDL_MAX = 3: an id of 16 up draws as the station);
# docs/plans/REGULUS-PROPS.md's models replace the numbers, not the code.
KIND_MODEL = {
    N.K_STATION: (3, 3, 3, 3),
    N.K_BELT: (16, 16, 16, 16),
    N.K_GATE: (17, 17, 17, 17),
    N.K_BEACON: (18, 18, 18, 18),
    N.K_WRECK: (19, 19, 19, 19),
}

# NAMES: syllables, 32 of them (5 bits), 2 or 3 to a name, at most 8 letters
SYL = ['KA', 'VE', 'TOR', 'MI', 'SAL', 'RO', 'DU', 'NE', 'AR', 'IS', 'QUE', 'LO',
       'BRA', 'ZEN', 'OR', 'TA', 'VAN', 'EL', 'CY', 'MOR', 'HE', 'GAR', 'SE', 'NO',
       'RI', 'PAX', 'UL', 'DRA', 'TE', 'KOS', 'LYR', 'ON']
BLOCK = ('ASS', 'DIE', 'KIL', 'SEX', 'NAZ', 'RAP', 'MORON', 'KAKA', 'CACA', 'PIS', 'ARSE', 'TIT', 'CUN', 'FUK')   # never inside a name
STATION_WORDS = ['HIGHDOCK', 'REFINERY', 'OUTPOST', 'FOUNDRY', 'DEPOT', 'ANCHOR',
                 'SPINDLE', 'HAVEN', 'YARDS', 'MARKET', 'BASTION', 'LOCKSIDE',
                 'TERMINUS', 'WATCH', 'HOLDFAST', 'COURT']
BELT_WORDS = ['SHOALS', 'DRIFT', 'REEF', 'SCREE', 'SHALLOWS', 'TALUS', 'RUBBLE', 'SKERRY']
NEB_WORDS = ['THE VEIL', 'SHROUD', 'THE MIST', 'THE FOG', 'THE HAZE', 'PALL', 'GLOAM', 'MURK']
WRECK_WORDS = ['HULK', 'WRECK', 'DERELICT', 'CARCASS']

MAX_POI_GEN = 16                # rrnav.MAX_POI
MAX_ZONE_GEN = 6
MAX_TRIES = 8                   # attempts before the fallback layout

SEP_LOCAL = 1500                # su between two local objects (not attached)
SEP_BODY = 500                  # su between two bodies' stands
SEP_LB = 400                    # su from a body's stand to a local object


def stand(p):
    """A body's stop distance (rrnav.stop_point): r << 12 over its ceiling."""
    if p['kind'] == N.K_SUN:
        return (p['r'] << 12) // N.T_SUN_NEAR + 1
    if p['kind'] == N.K_PLANET:
        return (p['r'] << 12) // N.T_PLANET_NEAR + 1
    return 0


def isqrt(n):
    C(sqrt=1)
    return N.isqrt32(n)


def polar(rad, a):
    """(x, y) at radius rad, angle a (1/1024 turn): two table reads, 2 MULs."""
    a &= 1023
    c = N.cos10(a) if a <= 512 else N.cos10(1024 - a)
    s = N.sin10(a) if a <= 512 else -N.sin10(1024 - a)
    C(mul=2, alu=4)
    return (rad * c) >> 14, (rad * s) >> 14


def atan2_10(dx, dy):
    """The bearing of (dx, dy), 1/1024 turn: octant, one DIV, rrnav's table."""
    ax, ay = abs(dx), abs(dy)
    if ax == 0 and ay == 0:
        return 0
    C(div=1, alu=12)
    if ay <= ax:
        a = N.atan10((ay << 12) // ax) if ax else 0
    else:
        a = 256 - N.atan10((ax << 12) // ay)
    if dx < 0:
        a = 512 - a
    if dy < 0:
        a = -a
    return a & 1023


def make_name(st, taken=(), maxlen=8):
    """A pronounceable name: 2 syllables, a 1-in-4 third; not in `taken`,
    no blocked substring - else the next draws (deterministic)."""
    for _ in range(16):
        n = st.span(2, 3) if st.chance(64) else 2
        sy = [SYL[st.draw() >> 3] for _ in range(n)]
        s = ''.join(sy)
        C(mem=8 * n, alu=10)
        if sy[0] == sy[1] or len(s) > maxlen or s in taken or any(b in s for b in BLOCK):
            continue
        return s
    return 'X%04X' % st.seed


def pick_word(st, words, taken):
    i = st.range(len(words))
    for k in range(len(words)):
        w = words[(i + k) % len(words)]
        if w not in taken:
            return w
    return words[i][:6] + '%02d' % (st.draw() % 100)


def poi(name, kind, x, y, z, **k):
    return N.poi(name, kind, max(-16000, min(16000, x)), max(-16000, min(16000, y)),
                 max(-127, min(127, z)), **k)


# =====================================================================
# THE CONTEXT: what generation reads besides the seed
# =====================================================================

def context(sseed, tier=1, faction=0, name=None, gates=None, ruleset=RULESET):
    """A generation context. `gates`: [(bearing 1/1024 turn, name)] - the
    galaxy's lanes; None = SETUP's standalone system (one LANEGATE, or two).
    `name`: the system's (the galaxy's node name); None = from the seed."""
    return dict(seed=sseed & 0xFFFF, tier=tier, faction=faction, name=name, gates=gates,
                ruleset=ruleset)


# =====================================================================
# THE GENERATOR (NAV's rrgen, step for step)
# =====================================================================

def generate(ctx, stats=None):
    """ctx -> a system dict (rrnav.KESTREL's shape) plus 'genver', 'tier',
    'tries'. Constructive; the cheap checks reject an attempt and the NEXT
    attempt continues the same stream, so the result is still the seed's."""
    st = Stream(ctx['seed'])
    tries = 0
    while tries < MAX_TRIES:
        tries += 1
        sy = attempt(st, ctx, minimal=False)
        why = check(sy)
        if stats is not None:
            stats.setdefault('why', {})
            if why:
                stats['why'][why] = stats['why'].get(why, 0) + 1
        if not why:
            break
    else:
        sy = attempt(st, ctx, minimal=True)         # the fallback: proved safe
        why = check(sy)
        assert not why, why
    sy['tries'] = tries
    sy['draws'] = st.draws
    return sy


def attempt(st, ctx, minimal=False):
    tier = TIERS[min(ctx['tier'], len(TIERS) - 1)]
    pois, taken = [], set()
    gates = ctx['gates'] if ctx['gates'] is not None else None
    ngate = len(gates) if gates is not None else 1 + st.chance(64)
    # --- 0. the star: name, radius, shade
    sname = ctx['name'] or make_name(st, taken, maxlen=7)
    taken.add(sname)
    sun = poi(sname, N.K_SUN, 0, 0, 0, r=st.span(*SUN_R), mat='sun', shade=st.span(*SUN_SHADE))
    pois.append(sun)
    # --- 1. which bands: the planets' count, then a belt maybe
    lo, hi = tier['pl']
    nst_lo, nst_hi = tier['st']
    room = MAX_POI_GEN - 1 - ngate              # the sun and the gates
    npl = st.span(lo, hi)
    belt = st.chance(tier['belt']) and not minimal
    neb = st.chance(tier['neb']) and not minimal
    beacon = st.chance(tier['beacon']) and not minimal
    wreck = st.chance(tier['wreck']) and not minimal
    nst = min(st.span(nst_lo, nst_hi), npl)
    if minimal:
        npl, nst = 2, 1
    while npl + nst + belt + neb + beacon + wreck > room:   # the record's cap
        if wreck:
            wreck = False
        elif beacon:
            beacon = False
        elif neb:
            neb = False
        elif nst > 1:
            nst -= 1
        else:
            npl -= 1
    free = list(range(len(BANDS)))
    beltband = None
    if belt:                                    # the belt never takes band 0
        beltband = 1 + st.range(len(BANDS) - 1)
        free.remove(beltband)
        npl = min(npl, len(free))
        nst = min(nst, npl)
    # planets in distinct bands, inside out, each band drawn from what is free
    bands = []
    for _ in range(npl):
        b = free[st.range(len(free))]
        free.remove(b)
        bands.append(b)
    bands.sort()
    # --- 2. planets: a golden-angle walk with jitter; size class by band
    a = st.draw() << 2
    planets = []
    for b in bands:
        a = (a + 391 + st.span(0, 127) - 64) & 1023
        lo_, hi_ = BANDS[b]
        rad = st.span(lo_ >> 4, hi_ >> 4) << 4
        x, y = polar(rad, a)
        cls = [c for c in PLANET_CLASSES if c['bands'] >> b & 1]
        c = cls[st.range(len(cls))]
        r = st.span(*c['r'])
        mat = c['mats'][st.range(len(c['mats']))]
        z = st.span(0, 40) - 20
        nm = make_name(st, taken)
        taken.add(nm)
        planets.append(poi(nm, N.K_PLANET, x, y, z, r=r, mat=mat, shade=st.span(*c['shade']),
                           ia=N.IA_SCAN if r >= 80 or st.chance(128) else N.IA_LAND))
    # --- 3. stations: the first beside the planet nearest band 1 (home);
    #     each beside a distinct planet, ~2.5 r off at a drawn angle
    order = sorted(range(len(planets)), key=lambda i: abs(bands[i] - 1))
    hosts = sorted(order[:nst])
    home_host = order[0]
    stations = {}
    for i in hosts:
        p = planets[i]
        off = (p['r'] * 5 >> 1) + st.span(40, 120)
        dx, dy = polar(off, st.draw() << 2)
        w = pick_word(st, STATION_WORDS, taken)
        taken.add(w)
        fac = ctx['faction'] or OWN_FACTIONS[st.range(len(OWN_FACTIONS))]
        stations[i] = poi(w, N.K_STATION, p['x'] + dx, p['y'] + dy, p['z'] + st.span(0, 4) - 2,
                          ia=N.IA_DOCK, faction=fac, model=KIND_MODEL[N.K_STATION][0])
    # the record: sun; the home planet and its station first (nav_init
    # starts at the first local POI); the other planets, each followed by
    # its station (Tab steps record order: a station after its own planet)
    seq = [home_host] + [i for i in range(len(planets)) if i != home_host]
    for i in seq:
        pi = len(pois)
        pois.append(planets[i])
        if i in stations:
            s = dict(stations[i], parent=pi)
            pois.append(s)
    # --- 4. the belt: a ring zone round the sun, its POI in it
    if belt:
        lo_, hi_ = BANDS[beltband]
        x, y = polar((lo_ + hi_) >> 1, st.draw() << 2)
        w = pick_word(st, BELT_WORDS, taken)
        taken.add(w)
        pois.append(poi(w, N.K_BELT, x, y, 0, ia=N.IA_SALVAGE, model=KIND_MODEL[N.K_BELT][0]))
    # --- 5. a beacon and a wreck: between two bands, anywhere round
    for want, kind, words, ia in ((beacon, N.K_BEACON, None, N.IA_SCAN),
                                  (wreck, N.K_WRECK, WRECK_WORDS, N.IA_SALVAGE)):
        if not want:
            continue
        gap = st.range(len(BANDS) - 1)
        rad = (BANDS[gap][1] + BANDS[gap + 1][0]) >> 1
        x, y = polar(rad, st.draw() << 2)
        if words is None:
            w = 'BEACON %d' % st.span(1, 9)
        else:
            w = pick_word(st, words, taken)
        taken.add(w)
        pois.append(poi(w, kind, x, y, st.span(0, 20) - 10, ia=ia,
                        model=KIND_MODEL[kind][st.range(4)]))
    # --- 6. the nebula: far out, big, clamped into the record's square
    if neb:
        x, y = polar(st.span(NEB_R[0] >> 6, NEB_R[1] >> 6) << 6, st.draw() << 2)
        w = pick_word(st, NEB_WORDS, taken)
        taken.add(w)
        pois.append(poi(w, N.K_NEBULA, x, y, st.span(20, 80), r=6000, aux=st.range(4)))
    # --- 7. the gates: at their lanes' bearings (the galaxy), else drawn
    if gates is None:
        b0 = st.draw() << 2
        gl = [(b0, 'LANEGATE')] + [((b0 + 256 + (st.draw() << 1)) & 1023, 'FARGATE')] * (ngate - 1)
    else:                       # lanes closer than GATE_SEP apart are fanned out
        gl = sorted(gates)
        for k in range(1, len(gl)):
            if gl[k][0] - gl[k - 1][0] < GATE_SEP:
                gl[k] = (gl[k - 1][0] + GATE_SEP, gl[k][1])
        if len(gl) > 1 and (gl[0][0] + 1024 - gl[-1][0]) < GATE_SEP:
            gl[0] = ((gl[-1][0] + GATE_SEP) & 1023, gl[0][1])
    gate_at = []
    for bearing, gname in gl:
        rad = st.span(GATE_R[0] >> 4, GATE_R[1] >> 4) << 4
        x, y = polar(rad, bearing + st.span(0, 8) - 4)
        gate_at.append(len(pois))
        taken.add(gname)
        pois.append(poi(gname, N.K_GATE, x, y, st.span(0, 60) - 30, ia=N.IA_GATE,
                        model=KIND_MODEL[N.K_GATE][0]))
    # --- 8. zones, FIRST MATCH: the home patrol, the belt ring, the gate
    #     lane, the other stations' patrols, the inner disc
    home = next(i for i, p in enumerate(pois) if p['kind'] == N.K_STATION)
    hp = pois[pois[home]['parent']]
    zones = [dict(shape=(N.Z_DISC, hp['x'], hp['y'], 1500), danger=tier['d_patrol'], enc=0,
                  name=hp['name'][:4] + ' PATROL')]
    if belt:
        lo_, hi_ = BANDS[beltband]
        zones.append(dict(shape=(N.Z_RING, 0, lo_ - 300, hi_ + 300), danger=tier['d_ring'], enc=1,
                          name=pois[next(i for i, p in enumerate(pois) if p['kind'] == N.K_BELT)]['name']))
    zones.append(dict(shape=(N.Z_LANE, home, gate_at[0], 900), danger=tier['d_lane'], enc=2,
                      name='GATE LANE'))
    for i, p in enumerate(pois):
        if p['kind'] == N.K_STATION and i != home and len(zones) < MAX_ZONE_GEN - 1:
            q = pois[p['parent']]
            zones.append(dict(shape=(N.Z_DISC, q['x'], q['y'], 1800), danger=tier['d_patrol'] + 12,
                              enc=0, name=q['name'][:4] + ' PATROL'))
    zones.append(dict(shape=(N.Z_DISC, 0, 0, 3000), danger=tier['d_inner'], enc=0, name='INNER'))
    # --- 9. the encounter tables: the base rows, shifted by the tier
    encs = []
    for e in ENC_BASE:
        rows = [list(r) for r in e]
        mv = min(8 * tier['shift'], rows[0][0] - 32)
        rows[0][0] -= mv
        rows[1][0] += mv
        encs.append([tuple(r) for r in rows])
    C(mem=24, alu=24)
    return dict(name=sname, seed=ctx['seed'], light=0, pois=pois, zones=zones,
                danger=tier['d_open'], enc=0, encs=encs, genver=GENVER, tier=ctx['tier'],
                ruleset=ctx['ruleset'])


def check(sy):
    """The cheap checks NAV runs on an attempt -> '' or why it is refused.
    Pairs: O(n^2) with n <= 16, a root only past a box test."""
    ps = sy['pois']
    names = set()
    for p in ps:
        if p['name'] in names:
            return 'name'
        names.add(p['name'])
    if len(system_bytes(sy)) > 512:
        return 'size'
    for i, p in enumerate(ps):
        if p['kind'] == N.K_NEBULA:
            continue
        for j in range(i + 1, len(ps)):
            q = ps[j]
            if q['kind'] == N.K_NEBULA or p.get('parent') == j or q.get('parent') == i:
                continue
            bi, bj = p['kind'] in N.BODIES, q['kind'] in N.BODIES
            need = (stand(p) + stand(q) + SEP_BODY if bi and bj else
                    SEP_LOCAL if not bi and not bj else stand(p if bi else q) + SEP_LB)
            dx, dy = p['x'] - q['x'], p['y'] - q['y']
            dz = (p['z'] - q['z']) << N.ZSH
            C(mem=6, alu=10)
            if abs(dx) >= need or abs(dy) >= need:
                continue
            C(mul=3, alu=4)
            if dx * dx + dy * dy + dz * dz < need * need:
                return 'near %s %s' % (N.KIND_NAMES[p['kind']], N.KIND_NAMES[q['kind']])
    return ''


def system_bytes(sy):
    """rrnav.system_bytes, with GENVER in byte 9 and tier, faction and the
    rule set in bytes 13..15 (REGULUS-SPEC 17.2's zero bytes, proposed)."""
    b = bytearray(N.system_bytes(sy))
    b[9] = sy.get('genver', 0)
    b[13] = sy.get('tier', 0)
    b[14] = sy.get('faction', 0)
    b[15] = sy.get('ruleset', 0)
    return bytes(b)


def gen_cost(ctx):
    """(system, cycles) of one generation, the checks and retries included."""
    return priced(generate, ctx)


# =====================================================================
# PANEL TEXT for a generated POI (REGULUS-SPEC 17.12's entry, built at the
# panel's opening into RRSP_TEXT): a template by (kind, hash), expanded.
# =====================================================================

TEMPLATES = {
    N.K_SUN: [('STAR', ['CLASS', '{CLS}', 'PLANETS', '{NPL}'],
               '{NAME} BURNS {HUE}. ITS LIGHT REACHES {NPL} WORLDS AND A GREAT DEAL OF NOTHING.'),
              ('STAR', ['CLASS', '{CLS}', 'GATES', '{NGATE}'],
               'A {HUE} STAR. THE LANE CHARTS NAME IT {NAME}; THE CREWS WHO WORK HERE DO NOT CALL IT ANYTHING.')],
    N.K_PLANET: [('PLANET', ['ORBIT', 'BAND {BAND}', 'SIZE', '{SIZE}'],
                  '{NAME} IS A {SIZE} WORLD IN THE {BAND} BAND OF {STAR}. NOTHING ON THE SURVEY SAYS ANYONE LIVES THERE.'),
                 ('PLANET', ['ORBIT', 'BAND {BAND}', 'SIZE', '{SIZE}'],
                  'A {SIZE} WORLD. {STAR} SETS ON IT EVERY FEW HOURS AND NOBODY HAS WRITTEN DOWN WHY.')],
    N.K_STATION: [('STATION', ['OWNER', '{FACTION}', 'ORBITS', '{PARENT}'],
                   '{NAME} HANGS OFF {PARENT}. {FACTION} RUN THE LOCKS AND CHARGE FOR THE AIR.'),
                  ('STATION', ['OWNER', '{FACTION}', 'ORBITS', '{PARENT}'],
                   'A {FACTION} STATION OVER {PARENT}. THE DOCKMASTER WANTS YOUR NAME, YOUR CARGO AND YOUR PATIENCE.')],
    N.K_GATE: [('LANEGATE', ['LEADS TO', '{DEST}', 'TRANSIT', '{SECS} S'],
                'THE GATE HOLDS A LANE OPEN TO {DEST}. WHAT IS ON THE FAR SIDE IS NOT ON ANY CHART YOU OWN.')],
    N.K_BELT: [('BELT', ['ORBIT', 'BAND {BAND}', 'RISK', 'HIGH'],
                '{NAME}: ROCK AND ICE IN THE {BAND} BAND. RAIDERS LIKE IT FOR THE SAME REASON MINERS DO.')],
    N.K_NEBULA: [('NEBULA', ['SPAN', '{SPAN}K KM', 'SENSORS', 'POOR'],
                  '{NAME} IS DUST LIT FROM BEHIND BY {STAR}. SCANS INSIDE IT RETURN MOSTLY OPINIONS.')],
    N.K_BEACON: [('BEACON', ['SIGNAL', 'AUTOMATIC', 'AGE', '{AGE} YEARS'],
                  '{NAME} REPEATS A SURVEY CALL NOBODY ANSWERS. THE CODE IS OLDER THAN THE LANE.')],
    N.K_WRECK: [('WRECK', ['HULL', 'BROKEN', 'SALVAGE', 'POSSIBLE'],
                 'SOMETHING KILLED {NAME} A LONG WAY FROM {PARENT}. WHATEVER DID IT MAY STILL BE NEAR.')],
}
HUES = ['WHITE', 'YELLOW', 'ORANGE', 'RED', 'BLUE-WHITE', 'PALE']
CLASSES = ['G', 'K', 'M', 'F', 'A', 'K']
BAND_NAMES = ['INNER', 'NEAR', 'MIDDLE', 'OUTER', 'FAR']


def panel_text(sy, i, dest=None, secs=None):
    """-> (title, [(key, value)], paragraph): the entry NAV writes into
    RRSP_TEXT at a panel's opening. No per-system storage: a template by
    (kind, mix(seed, i)) and the record's own fields."""
    p = sy['pois'][i]
    h = mix(sy['seed'], i + 1)
    tpl = TEMPLATES[p['kind']]
    title, fields, para = tpl[(h >> 8) % len(tpl)]
    rad = isqrt(p['x'] * p['x'] + p['y'] * p['y'])
    band = next((k for k, (lo, hi) in enumerate(BANDS) if lo - 400 <= rad <= hi + 400), 4)
    par = sy['pois'][p['parent']]['name'] if p.get('parent') is not None else sy['pois'][0]['name']
    v = dict(NAME=p['name'], STAR=sy['pois'][0]['name'], PARENT=par,
             FACTION=N.FACTIONS[p['faction']] if p['faction'] else 'NOBODY',
             HUE=HUES[h % len(HUES)], CLS=CLASSES[h % len(CLASSES)],
             NPL=str(sum(1 for q in sy['pois'] if q['kind'] == N.K_PLANET)),
             NGATE=str(sum(1 for q in sy['pois'] if q['kind'] == N.K_GATE)),
             BAND=BAND_NAMES[band], SIZE='SMALL' if p['r'] < 30 else 'MIDDLING' if p['r'] < 80 else 'GIANT',
             DEST=dest or 'UNCHARTED', SECS=str(secs or 5), SPAN=str(p['r'] // 10),
             AGE=str(40 + (h & 127)))

    def ex(s):
        for k, val in v.items():
            s = s.replace('{%s}' % k, val)
        return s
    out = (ex(title), [(ex(fields[k]), ex(fields[k + 1])) for k in range(0, len(fields), 2)], ex(para))
    assert len(out[2]) <= 240 and all(len(k) + len(vv) <= 40 for k, vv in out[1]), out
    return out


def template_bytes():
    """The templates as the TEXT part would carry them: strings with a
    one-byte field code each, NUL-terminated."""
    n = 0
    for tl in TEMPLATES.values():
        for title, fields, para in tl:
            n += len(title) + 1 + sum(len(f) + 1 for f in fields) + len(para) + 1
    return n + 2 * sum(len(t) for t in TEMPLATES.values()) + 2 * len(TEMPLATES)


# =====================================================================
# THE GALAXY (stage 2): a seeded graph of nodes, each a system's context
# =====================================================================

GALVER = 1
G_COLS, G_ROWS, G_CELL = 8, 4, 32      # map units: 256 x 128
G_LANE_MAX = 60                         # map units: the longest extra lane
G_EXTRA = 96                            # odds of 256 an extra lane is tried
G_DEG = 4                               # gates in a system, at most
G_MINHOPS = 7
G_SECTORS = 4
SECTOR_FACTIONS = (1, 2, 4, 3)          # placeholders: MERIDIAN, GORSE CO, LANE GUARD, PIRATES


def lane_secs(length):
    """A lane's transit time from its map length: 3 s at 16 units, 8 s at 64."""
    return max(3, min(8, 3 + (length - 16) * 5 // 48))


def lane_ticks(length):
    """...as ticks (36.41 a second): 2 MULs."""
    return max(109, min(291, 109 + ((length - 16) * 182) // 48))


def _cross(a, b, c, d):
    """Do segments ab and cd cross (properly)? Integer cross products."""
    def o(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)
    C(alu=10, mem=8)
    if a in (c, d) or b in (c, d):
        return False
    if (max(a[0], b[0]) < min(c[0], d[0]) or max(c[0], d[0]) < min(a[0], b[0]) or
            max(a[1], b[1]) < min(c[1], d[1]) or max(c[1], d[1]) < min(a[1], b[1])):
        return False                        # the boxes miss: four compares
    C(mul=8, alu=24)
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _seg_dist2(p, a, b):
    """Squared distance of p from segment ab, integer (scaled)."""
    ax, ay = b[0] - a[0], b[1] - a[1]
    px, py = p[0] - a[0], p[1] - a[1]
    ll = ax * ax + ay * ay or 1
    t = max(0, min(ll, px * ax + py * ay))
    qx, qy = a[0] * ll + ax * t, a[1] * ll + ay * t
    C(mul=8, div=2, alu=12)
    return ((p[0] * ll - qx) ** 2 + (p[1] * ll - qy) ** 2) // (ll * ll)


def galaxy(gseed, stats=None):
    """gseed -> dict(nodes=[...], lanes=[(a, b, length)], home, regulus,
    tries). Deterministic: one stream; a refused layout (connectivity is
    guaranteed by construction - the refusals are the hop count and a
    lane passing too close to a node) continues the stream."""
    st = Stream(gseed ^ 0x5247)             # 'RG': not the same stream as a system's
    tries = 0
    while True:
        tries += 1
        g = _galaxy_attempt(st, gseed)
        why = _galaxy_check(g)
        if stats is not None and why:
            stats.setdefault('gwhy', {})
            stats['gwhy'][why] = stats['gwhy'].get(why, 0) + 1
        if not why:
            break
        assert tries < 64, why
    g['tries'] = tries
    g['draws'] = st.draws
    return g


def _galaxy_attempt(st, gseed):
    # --- 1. the cells: home in column 0, Regulus in the last; drop 2..6
    home_r, reg_r = st.range(G_ROWS), st.range(G_ROWS)
    cells = [(c, r) for c in range(G_COLS) for r in range(G_ROWS)]
    keep = set(cells)
    ndrop = st.span(2, 6)
    while ndrop:
        c, r = cells[st.range(len(cells))]
        if (c, r) in ((0, home_r), (G_COLS - 1, reg_r)) or (c, r) not in keep:
            continue
        keep.discard((c, r))
        ndrop -= 1
    nodes = []
    for c, r in cells:
        if (c, r) not in keep:
            continue
        x = c * G_CELL + st.span(5, G_CELL - 6)
        y = r * G_CELL + st.span(5, G_CELL - 6)
        nodes.append(dict(x=x, y=y, col=c, row=r, nb=[]))
    home = next(i for i, n in enumerate(nodes) if (n['col'], n['row']) == (0, home_r))
    reg = next(i for i, n in enumerate(nodes) if (n['col'], n['row']) == (G_COLS - 1, reg_r))
    n = len(nodes)

    def d2(i, j):
        dx, dy = nodes[i]['x'] - nodes[j]['x'], nodes[i]['y'] - nodes[j]['y']
        C(mul=2, alu=4, mem=4)
        return dx * dx + dy * dy
    # --- 2. Prim's tree over every pair: connected and planar (a Euclidean
    #     minimum spanning tree never crosses itself). n^2 squared lengths.
    intree, best, via = [False] * n, [1 << 30] * n, [-1] * n
    best[home] = 0
    lanes = []
    for _ in range(n):
        u = min((best[i], i) for i in range(n) if not intree[i])[1]
        C(alu=3 * n, mem=2 * n)
        intree[u] = True
        if via[u] >= 0:
            lanes.append((via[u], u))
        for v in range(n):
            if not intree[v]:
                dd = d2(u, v)
                if dd < best[v]:
                    best[v], via[v] = dd, u
    # --- 3. extra lanes: loops. Candidates shortest first, each tried with
    #     G_EXTRA odds, kept if it crosses nothing, passes no node and both
    #     ends have a free gate.
    deg = [0] * n
    for a, b in lanes:
        deg[a] += 1
        deg[b] += 1
    have = set(frozenset(l) for l in lanes)
    cand = sorted((d2(i, j), i, j) for i in range(n) for j in range(i + 1, n)
                  if d2(i, j) <= G_LANE_MAX * G_LANE_MAX and frozenset((i, j)) not in have)
    P = [(nd['x'], nd['y']) for nd in nodes]
    for _, i, j in cand:
        if deg[i] >= G_DEG or deg[j] >= G_DEG or not st.chance(G_EXTRA):
            continue
        if any(_cross(P[i], P[j], P[a], P[b]) for a, b in lanes):
            continue
        if any(_seg_dist2(P[k], P[i], P[j]) < 36 for k in range(n) if k not in (i, j)
               and min(P[i][0], P[j][0]) - 6 <= P[k][0] <= max(P[i][0], P[j][0]) + 6
               and min(P[i][1], P[j][1]) - 6 <= P[k][1] <= max(P[i][1], P[j][1]) + 6):
            continue
        lanes.append((i, j))
        deg[i] += 1
        deg[j] += 1
    for a, b in lanes:
        nodes[a]['nb'].append(b)
        nodes[b]['nb'].append(a)
    # --- 4. sectors: G_SECTORS seeded centres, nearest wins
    cen = [(st.range(256), st.range(128)) for _ in range(G_SECTORS)]
    names = set()
    for i, nd in enumerate(nodes):
        nd['sector'] = min(range(G_SECTORS), key=lambda k: (nd['x'] - cen[k][0]) ** 2 + (nd['y'] - cen[k][1]) ** 2)
        C(mul=2 * G_SECTORS, alu=6 * G_SECTORS)
        nd['tier'] = min(len(TIERS) - 1, nd['col'])
        nd['faction'] = SECTOR_FACTIONS[nd['sector']]
        nd['sseed'] = mix(gseed, i)
        # the node's name is the system's: its own stream, so the map can
        # name a node without generating its system
        nm = 'REGULUS' if i == reg else make_name(Stream(nd['sseed'] ^ 0x4E4D), names, maxlen=7)
        names.add(nm)
        nd['name'] = nm
    lens = [(a, b, isqrt(d2(a, b))) for a, b in lanes]
    return dict(seed=gseed, nodes=nodes, lanes=lens, home=home, regulus=reg, centres=cen)


def hops(g, a=None):
    """Breadth-first hop counts from node a (home by default)."""
    a = g['home'] if a is None else a
    dist = {a: 0}
    q = [a]
    while q:
        u = q.pop(0)
        for v in g['nodes'][u]['nb']:
            if v not in dist:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist


def _galaxy_check(g):
    if len(g['nodes']) < 24:
        return 'nodes'
    d = hops(g)
    if len(d) != len(g['nodes']):
        return 'connected'          # (cannot happen: the tree spans)
    if d[g['regulus']] < G_MINHOPS:
        return 'short'
    if any(len(nd['nb']) > G_DEG for nd in g['nodes']):
        return 'degree'
    return ''


def node_context(g, i):
    """The galaxy's node -> the system generator's context: the system seed,
    tier, faction, name, and one gate per lane at the lane's map bearing,
    named for where it goes."""
    nd = g['nodes'][i]
    gates = []
    for j in nd['nb']:
        o = g['nodes'][j]
        b = atan2_10(o['x'] - nd['x'], nd['y'] - o['y'])      # map y is down
        gates.append((b, ('>' + o['name'])[:8]))
    gates.sort()
    return context(nd['sseed'], tier=nd['tier'], faction=nd['faction'], name=nd['name'], gates=gates)


def galaxy_bytes(g):
    """The galaxy cache in the RUN block: 8 bytes a node (x, y, tier|sector,
    faction, 4 neighbours, 0xFF none) and the names, 8 each."""
    b = bytearray()
    for nd in g['nodes']:
        nb = nd['nb'] + [0xFF] * (4 - len(nd['nb']))
        b += bytes([nd['x'], nd['y'], nd['tier'] | nd['sector'] << 4, nd['faction']] + nb)
    for nd in g['nodes']:
        b += nd['name'].encode().ljust(8, b'\0')
    return bytes(b)


# =====================================================================
# THE RUN BLOCK (STATE's RRST_RUN, 5440..7167: 1,728 bytes)
# =====================================================================

RUN_LAYOUT = [
    ('run_magic', 2, "'RN'"),
    ('run_ver', 1, 'GALVER'),
    ('run_genver', 1, 'GENVER the run was started under'),
    ('run_gseed', 2, 'the galaxy seed'),
    ('run_node', 1, 'the node the player is in'),
    ('run_from', 1, 'the node the player came from (0xFF: home start)'),
    ('run_flags', 2, 'RUNF_*: alive, at Regulus, autosave owed'),
    ('run_clock', 4, 'ticks flown this run, 32 bits'),
    ('run_kills', 2, 'kills this run'),
    ('run_jumps', 2, 'lanes crossed'),
    ('run_visited', 4, 'a bit a node (32 nodes at most)'),
    ('run_known', 4, 'a bit a node: on the map'),
    ('run_ship', 16, 'the ship carried between systems: hull, shield, missiles, flares, cargo'),
    ('run_loot', 64, 'salvage and cargo slots (Phase 4 fills)'),
    ('run_hooks', 32, 'reserved: factions, missions, meta (Phases 4-6)'),
    ('run_nodes', 8 * 32, 'the galaxy cache: 8 bytes a node'),
    ('run_names', 8 * 32, 'the nodes\' names'),
    ('run_lane', 16, 'the lane in flight: from, to, ticks, tick, event seed'),
    ('run_stage', 512, 'the next system\'s record, generated during the lane'),
]
RUN_MAX = 7168 - 5440
RUN_SAVED = 'run_nodes'         # the save file holds the block up to this field (the cache regenerates)


def run_layout():
    out, at = [], 0
    for name, n, why in RUN_LAYOUT:
        out.append((name, at, n, why))
        at += n
    return out, at


# =====================================================================
# WORMSPACE (the lane transit): three options as NAV packets
# =====================================================================

LANE_SQ = 6             # W1's squares
LANE_INK = T.ink(T.MAT['violet'], 6)
LANE_INK2 = T.ink(T.MAT['beam'], 2)


def lane_frame(option, ad, k, nframes, dust, seed, old):
    """Frame k of nframes of option 'W1' (tunnel), 'W2' (streaks) or 'W3'
    (both). -> (scene, marks as frame_cost wants them, streak lines, dust,
    seed, old). Every square is a NAVX SQUARE marker; the vanishing point a
    GLARE - the arrival's sun direction (the view's centre), so nothing hops."""
    g = T.ADAPTERS[ad]
    w, h = g['w'], g['h']
    ph = (k * 64 // 2) & 255                    # a square's travel a frame: 1/8 of a slot
    # the bend: w/6 across, h/8 up, turning 3/256 of a turn a frame; it
    # straightens over the lane's last quarter, so the glare ends on the
    # nose - where the arrival's sun is drawn (no hop)
    env = min(256, ((nframes - 1 - k) << 10) // nframes)
    bx = (((T.sin8((40 + k * 3) & 255) * (w // 5)) >> 14) * env) >> 8
    by = (((T.cos8((40 + k * 3) & 255) * (h // 6)) >> 14) * env) >> 8
    marks = []
    nsq = {'W1': LANE_SQ, 'W2': 3, 'W3': 4}[option]
    hmax = h // 2 - 2
    for s in range(nsq):
        u = ((s + 1) << 8) - ph                  # depth in slots, 8.8
        if u <= 0:
            continue
        half = (3 << 8) * nsq // u if option != 'W2' else (2 << 8) * nsq // u
        if half > hmax or half < 2:
            continue
        # the tunnel BENDS: its axis is off the nose by the bend times the
        # square of the depth (a near square nearly on the nose, the far
        # end - the glare - furthest), the bend's direction turning slowly
        far = ((hmax - half) << 8) // hmax
        far = (far * far) >> 8
        x = w // 2 + ((bx * far) >> 8)
        y = h // 2 + ((by * far) >> 8)
        marks.append((x, y, half, N.MK_SQUARE, s))
    marks.append((w // 2 + bx, h // 2 + by, 1, N.MK_GLARE, 15))
    navx = [[x, y, half, st_, LANE_INK if st_ == N.MK_SQUARE and (i & 1) == 0 else
             LANE_INK2 if st_ == N.MK_SQUARE else N.INK_GLARE, i + 1]
            for i, (x, y, half, st_, _) in enumerate(marks)]
    streak = option in ('W2', 'W3')
    nd = 12 if option == 'W2' else 8
    lines = []
    if streak:
        dust, old, lines, seed = N.streaks(dust[:nd], g, 40, seed)
    else:
        a = R.advance({"dust": dust, "dseed": seed, "motion": {"move": 120}}, g)
        old, dust, seed = None, a["dust"], a["dseed"]
    sc = {"objects": [], "light": R.DEFAULT_LIGHT, "dust": dust, "dust_old": old, "lines": [],
          "navx": {"markers": navx, "streak": streak}, "backdrop": None}
    return sc, marks, lines, dust, seed, old


# What a marker costs the FRAME, MEASURED (REGULUS-SPEC 17.9.2, R3D's draw
# and VID's copy): a small one ~8.7 thousand (six +52k on the CGA, +48k on
# Hercules, +50k on VGA); a large one (half >= 24: its EDGES) that and
# 2 to 2.5 thousand a row of half over 16. rrnav.frame_cost's marker model
# prices a marker as its box, which a large one no longer is.
MK_SMALL = {'cga': 8700, 'herc': 8000, 'planar16': 8300}
MK_ROW = {'cga': 2500, 'herc': 2000, 'planar16': 2200}
MK_GLARE = 1500


def marker_cost(mk, ad):
    c = 0
    for (x, y, half, style, _) in mk:
        if style == N.MK_GLARE:
            c += MK_GLARE
        else:
            c += MK_SMALL[ad] + MK_ROW[ad] * max(0, half - 16)
    return c


def lane_frame_cost(fr, st, ln, mk, ad, ndust):
    c = N.frame_cost(fr, st, extra_lines=ln, nmark=(), ndust=ndust,
                     navframe=900 + 400 * len(mk), tickx=LANE_TICK * 2 - N.FIXED['ticks'] + 9000)
    m = marker_cost(mk, ad)
    c['lines'] += m
    c['total'] += m
    return c


LANE_TICK = 2600        # PREDICTED: NM_LANE's tick (a counter, the sway, a
#                         staged slice of the generator: see lane_gen_slice)


def lane_cost(option, ad, frames=16):
    g = T.ADAPTERS[ad]
    dust, seed, old = N.scatter(ad, 12), 0xACE1, None
    worst, tot = None, 0
    for k in range(frames):
        sc, mk, ln, dust, seed, old = lane_frame(option, ad, k, frames, dust, seed, old)
        fr, st = N.render(sc, ad)
        c = lane_frame_cost(fr, st, ln, mk, ad, len(dust))
        tot += c['total']
        if worst is None or c['total'] > worst['total']:
            worst = dict(c, k=k)
    return worst, tot // frames


# =====================================================================
# PICTURES
# =====================================================================

GPAL = {
    'cga': dict(bg=(0, 0, 0), lane=(85, 255, 255), dim=(85, 255, 255), node=(255, 255, 255),
                hot=(255, 85, 255), text=(255, 255, 255), sub=(85, 255, 255),
                tier=[(85, 255, 255)] * 4 + [(255, 85, 255)] * 4),
    'herc': dict(bg=(0, 0, 0), lane=(240, 236, 220), dim=(120, 118, 110), node=(240, 236, 220),
                 hot=(240, 236, 220), text=(240, 236, 220), sub=(240, 236, 220),
                 tier=[(240, 236, 220)] * 8),
    'planar16': dict(bg=(0, 0, 0), lane=(170, 170, 170), dim=(85, 85, 85), node=(255, 255, 255),
                     hot=(255, 255, 85), text=(255, 255, 255), sub=(170, 170, 170),
                     tier=[(85, 255, 85), (85, 255, 85), (0, 170, 0), (255, 255, 85),
                           (255, 255, 85), (170, 85, 0), (255, 85, 85), (170, 0, 0)]),
}


def run_state(g, path_len=3):
    """A plausible run for a picture: home, then path_len hops toward
    Regulus along the shortest path; known = visited + their neighbours."""
    dreg = hops(g, g['regulus'])
    path = [g['home']]
    for _ in range(path_len):
        u = path[-1]
        path.append(min(g['nodes'][u]['nb'], key=lambda v: (dreg[v], v)))
    visited = set(path)
    known = set(visited)
    for u in visited:
        known |= set(g['nodes'][u]['nb'])
    return path, visited, known


def galaxy_map(g, ad, visited, known, at, sel):
    """THE GALAXY MAP (G): the lanes of visited systems, every node a dot,
    names for the known; the current system and the selection; the info
    lines. Screen pixels, scaled for the PNG. -> (Canvas, primitive counts)"""
    sw, sh = T.ADAPTERS[ad]['screen']
    kx, ky = T.ADAPTERS[ad]['png_scale']
    col = GPAL[ad]
    herc = ad == 'herc'
    k = 2 if herc else 1                        # map scale
    tk = 2 if herc else 1                       # text scale
    ox, oy = (8, 22) if herc else (4, 11)
    cv = N.Canvas(sw, sh, col['bg'])
    cnt = dict(lines=0, lpix=0, dots=0, glyphs=0)

    def txt(x, y, s, c):
        cnt['glyphs'] += len(s.rstrip())
        return cv.text(x, y, s, c, tk)

    def xy(i):
        nd = g['nodes'][i]
        return ox + nd['x'] * k, oy + nd['y'] * k
    txt(2, 2, 'GALAXY %04X   RUN  JUMPS %d' % (g['seed'], len(visited) - 1), col['text'])
    # lanes: solid from a visited system, dotted between two known ones
    for a, b, L in g['lanes']:
        if a in visited or b in visited:
            dash = 0
        elif a in known and b in known:
            dash = 2
        else:
            continue
        (x0, y0), (x1, y1) = xy(a), xy(b)
        c = col['hot'] if {a, b} == {at, sel} else col['lane'] if dash == 0 else col['dim']
        cv.line(x0, y0, x1, y1, c, dash=dash)
        cnt['lines'] += 1
        cnt['lpix'] += max(abs(x1 - x0), abs(y1 - y0)) + 1
    for i, nd in enumerate(g['nodes']):
        x, y = xy(i)
        c = col['tier'][nd['tier']]
        cnt['dots'] += 1
        if i == g['regulus']:
            for d in range(-3 * k, 3 * k + 1):
                cv.set(x + d, y, col['hot'])
                cv.set(x, y + d, col['hot'])
            for d in range(-2 * k, 2 * k + 1):
                cv.set(x + d, y + d, col['hot'])
                cv.set(x + d, y - d, col['hot'])
        elif i in visited:
            cv.rect(x - k, y - k, 2 * k + 1, 2 * k + 1, c)
        elif i in known:
            for d in range(-k, k + 1):
                cv.set(x + d, y - k, c)
                cv.set(x + d, y + k, c)
                cv.set(x - k, y + d, c)
                cv.set(x + k, y + d, c)
        else:
            cv.set(x, y, col['dim'])
        if i == g['home']:
            cv.circle(x, y, 4 * k, col['node'])
        if i == at:
            for d in (2, 3, 4):
                for s in (-1, 1):
                    cv.set(x + s * d * k, y, col['node'])
                    cv.set(x, y + s * d * k, col['node'])
        if i == sel:
            for d in range(-4 * k, 4 * k + 1):
                for q in (-4 * k, 4 * k):
                    cv.set(x + d, y + q, col['hot'])
                    cv.set(x + q, y + d, col['hot'])
        if i in known and (herc or i in visited or i == sel or i in g['nodes'][at]['nb']):
            txt(x + 4 * k, y - 2 * k, nd['name'], col['text'] if i in (at, sel) else col['sub'])
    nd, sn = g['nodes'][at], g['nodes'][sel]
    L = next((l for a, b, l in g['lanes'] if {a, b} == {at, sel}), None)
    info = ['AT %s  TIER %d  SECTOR %d' % (nd['name'], nd['tier'] + 1, nd['sector'] + 1),
            '> %s  TIER %d  %s' % (sn['name'], sn['tier'] + 1, N.FACTIONS[sn['faction']]),
            ('LANE %d  %d S  %d HOPS TO REGULUS' % (L, lane_secs(L), hops(g, sel)[g['regulus']]))
            if L else 'NO LANE FROM HERE',
            'ARROWS PICK  ENTER GO  G BACK']
    if herc:
        lx = ox + 256 * 2 + 12
        y = oy
        for i, s in enumerate(info[:3]):
            for part in s.split('  '):
                txt(lx, y, part, col['text'] if i < 2 else col['sub'])
                y += 7 * tk
            y += 4 * tk
        y += 6 * tk
        txt(lx, y, 'KNOWN SYSTEMS', col['sub'])
        y += 9 * tk
        for i in sorted(known, key=lambda i: g['nodes'][i]['x']):
            if y > sh - 20 * tk:
                break
            m = '+' if i == at else '>' if i == sel else '*' if i in visited else ' '
            txt(lx, y, '%s%-8s T%d' % (m, g['nodes'][i]['name'], g['nodes'][i]['tier'] + 1),
                col['text'] if i in (at, sel) else col['sub'])
            y += 7 * tk
        txt(8, sh - 8 * tk, info[3], col['sub'])
    else:
        y = oy + 128 + 4
        for i, s in enumerate(info):
            txt(4, y, s, col['text'] if i < 2 else col['sub'])
            y += 7
    rows = []
    for r in cv.px:
        rr = bytearray()
        for x in range(sw):
            rr += r[3 * x:3 * x + 3] * kx
        rows.extend([bytes(rr)] * ky)
    out = N.Canvas(sw * kx, sh * ky)
    out.px = [bytearray(r) for r in rows]
    return out, cnt


# PREDICTED unit costs of the map's primitives (the game's own drawing in
# the bracket, REGULUS-SPEC 6.5's line pixel and a glyph of rrvid's text)
MAP_GLYPH = {'cga': 1400, 'herc': 1100, 'planar16': 2600}
MAP_DOT = 900
MAP_CLEAR = {'cga': 16000 * 7, 'herc': 32000 * 7, 'planar16': 9 * 32000}


def map_cost(cnt, ad):
    return (MAP_CLEAR[ad] + cnt['lines'] * N.UC_PIECE + cnt['lpix'] * N.UC_LPIX
            + cnt['dots'] * MAP_DOT + cnt['glyphs'] * MAP_GLYPH[ad])


def side_by_side(cvs, labels, gap=12):
    w = sum(c.w for c in cvs) + gap * (len(cvs) + 1)
    top = 50 if any(labels) else 4
    h = max(c.h for c in cvs) + top + 4
    out = N.Canvas(w, h, (16, 16, 20))
    x = gap
    for c, lab in zip(cvs, labels):
        out.paste([bytes(r) for r in c.px], x, top)
        out.text(x, 8, lab, (230, 230, 230), 7)
        x += c.w + gap
    return out


def to_pil(cv):
    from PIL import Image
    return Image.frombytes('RGB', (cv.w, cv.h), b''.join(bytes(r) for r in cv.px))


def arrival(sy, gate, ad):
    """The arrival frame: at the far gate, the gate behind, facing the sun
    (the lane's vanishing point becomes the sun: no hop)."""
    g = T.ADAPTERS[ad]
    p = sy['pois'][gate]
    P = N.ppos(p)
    d = N.unit14([-P[0], -P[1], -P[2]])
    W = N.look_at(d)
    area = N.make_area(sy, P)
    dirs = N.displayed_dirs(sy, area)
    sel = N.select(dirs, W, None)
    mk = N.markers(sy, dirs, W, g, sel, area)
    sc = N.scene_area(sy, area, W, ad)
    sc["navx"] = {"markers": N.navx_markers(mk)}
    fr, st = N.render(sc, ad)
    c = N.frame_cost(fr, st, nmark=mk, navframe=N.nav_frame_cost(len(dirs), len(mk)), tickx=4800)
    return fr, c, sel, mk


def pics(out):
    os.makedirs(out, exist_ok=True)
    made = []

    def save(cv, name):
        path = os.path.join(out, name)
        cv.save(path)
        made.append(path)
        return path
    # 1. generated systems beside KESTREL, both map adapters
    seeds = SAMPLE_SEEDS
    for ad in ('cga', 'herc'):
        cvs = [N.system_map(N.KESTREL, ad, at=3)]
        labs = ['KESTREL (AUTHORED)']
        for s in seeds:
            sy = generate(context(s))
            home = next(i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_STATION)
            cvs.append(N.system_map(sy, ad, at=home))
            labs.append('SYSTEM %d (GENERATED)' % s)
        if ad == 'herc':
            save(side_by_side(cvs[:2], labs[:2]), 'systems_%s_a.png' % ad)
            save(side_by_side(cvs[2:], labs[2:]), 'systems_%s_b.png' % ad)
        else:
            save(side_by_side(cvs, labs), 'systems_%s.png' % ad)
    # 2. the galaxy map, two seeds, every adapter
    for gs in GAL_SEEDS:
        gx = galaxy(gs)
        path, visited, known = run_state(gx)
        at = path[-1]
        dreg = hops(gx, gx['regulus'])
        sel = min(gx['nodes'][at]['nb'], key=lambda v: (dreg[v], v))
        for ad in ('cga', 'herc', 'planar16'):
            cv, cnt = galaxy_map(gx, ad, visited, known, at, sel)
            save(cv, 'galaxy_%04x_%s.png' % (gs, ad))
        # and the whole graph, unfogged (the designer's view)
        cv, _ = galaxy_map(gx, 'planar16', set(range(len(gx['nodes']))), set(range(len(gx['nodes']))), at, sel)
        save(cv, 'galaxy_%04x_all.png' % gs)
    # 3. wormspace: three options, 8-frame strips and GIFs; the arrival
    gx = galaxy(GAL_SEEDS[0])
    path, visited, known = run_state(gx)
    dest = path[-1]
    sy = generate(node_context(gx, dest))
    gate = next(i for i, p in enumerate(sy['pois'])
                if p['kind'] == N.K_GATE and p['name'][1:] == gx['nodes'][path[-2]]['name'][:7])
    for ad in ('cga', 'herc', 'planar16'):
        for opt in ('W1', 'W2', 'W3'):
            dust, seed, old = N.scatter(ad, 12), 0xACE1, None
            frames = []
            for k in range(16):
                sc, mk, ln, dust, seed, old = lane_frame(opt, ad, k, 16, dust, seed, old)
                fr, st = N.render(sc, ad)
                c = lane_frame_cost(fr, st, ln, mk, ad, len(dust))
                frames.append((fr, c, len(mk) - 1, len(ln)))
            strip = []
            for k in range(8):
                fr, c, nsq, nln = frames[k]
                strip.append(N.frame_canvas(fr, '%s %s F%d' % (opt, ad.upper(), k),
                                            '%d SQ %d STREAKS  %s' % (nsq, nln, N.cost_line(c))))
            top = side_by_side(strip[:4], [''] * 4, gap=6)
            bot = side_by_side(strip[4:], [''] * 4, gap=6)
            both = N.Canvas(max(top.w, bot.w), top.h + bot.h, (16, 16, 20))
            both.paste([bytes(r) for r in top.px], 0, 0)
            both.paste([bytes(r) for r in bot.px], 0, top.h)
            save(both, 'lane_%s_%s.png' % (opt, ad))
            ims = [to_pil(N.frame_canvas(fr, '%s %s' % (opt, ad.upper()))) for fr, _, _, _ in frames]
            gp = os.path.join(out, 'lane_%s_%s.gif' % (opt, ad))
            ims[0].save(gp, save_all=True, append_images=ims[1:], duration=1000 // 18, loop=0)
            made.append(gp)
        fr, c, sel, mk = arrival(sy, gate, ad)
        save(N.frame_canvas(fr, 'ARRIVAL AT %s  %s  %s BEHIND' % (sy['name'], ad.upper(), sy['pois'][gate]['name']),
                            '%d MARKS  %s' % (len(mk), N.cost_line(c))), 'arrive_%s.png' % ad)
    return made


# =====================================================================
# REPORTS AND THE SELFCHECK
# =====================================================================

SAMPLE_SEEDS = (1, 4660, 51966)
GAL_SEEDS = (0x2A17, 0xC0DE)


def dump_system(sy):
    b = system_bytes(sy)
    print('SYSTEM %s  seed %d (0x%04X)  GENVER %d  tier %d  %d POIs, %d zones, %d tables: '
          '%d bytes; %d attempt%s, %d draws'
          % (sy['name'], sy['seed'], sy['seed'], sy['genver'], sy['tier'], len(sy['pois']),
             len(sy['zones']), len(sy['encs']), len(b), sy['tries'], '' if sy['tries'] == 1 else 's',
             sy['draws']))
    for i, p in enumerate(sy['pois']):
        rad = isqrt(p['x'] * p['x'] + p['y'] * p['y'])
        print('  %2d %-8s %-7s (%6d, %6d, %4d) rad %5d  r %4d  %-10s %s%s' % (
            i, p['name'], N.KIND_NAMES[p['kind']], p['x'], p['y'], p['z'], rad, p['r'],
            N.IA_PROMPT[p['ia']] or '-',
            ('model %d' % p['model']) if p['kind'] not in N.BODIES else '%s/%d' % (p['mat'], p['shade']),
            ('  of %s' % sy['pois'][p['parent']]['name']) if p.get('parent') is not None else ''))
    for z in sy['zones']:
        print('  zone %-14s %s danger %d enc %d' % (z['name'], z['shape'], z['danger'], z['enc']))
    print('  open space danger %d; tables %s' % (sy['danger'], [[r[0] for r in e] for e in sy['encs']]))


def stats(nseeds=1024, tiers=(0, 1, 3, 5, 7), quiet=False):
    """Over nseeds seeds a tier: the rejection rate, the cycles, the sizes."""
    acc = dict(n=0, tries=0, rej=0, cyc=[], size=[], npoi=[], why={})
    for tier in tiers:
        for s in range(nseeds):
            ctx = context((s * 2654435761 >> 7) & 0xFFFF, tier=tier)
            sy, cyc = priced(generate, ctx, acc)
            acc['n'] += 1
            acc['tries'] += sy['tries']
            acc['rej'] += sy['tries'] - 1
            acc['max_tries'] = max(acc.get('max_tries', 0), sy['tries'])
            acc['cyc'].append(cyc)
            acc['size'].append(len(system_bytes(sy)))
            acc['npoi'].append(len(sy['pois']))
    cyc = sorted(acc['cyc'])
    out = dict(n=acc['n'], rej_rate=acc['rej'] / acc['tries'], cyc_mean=sum(cyc) // len(cyc),
               cyc_p99=cyc[int(len(cyc) * 0.99)], cyc_max=cyc[-1], size_max=max(acc['size']),
               size_mean=sum(acc['size']) // len(acc['size']), npoi_max=max(acc['npoi']),
               npoi_min=min(acc['npoi']), why=acc['why'], max_tries=acc['max_tries'])
    if not quiet:
        print('generator: %(n)d systems; attempts refused %(rej_rate).1f%%' % dict(out, rej_rate=100 * out['rej_rate']))
        print('  refusals by reason: %s; most attempts for one seed %d of %d (then the fallback)'
              % (out['why'] or 'none', out['max_tries'], MAX_TRIES))
        print('  cycles: mean %d, 99th %d, worst %d (%.0f ms on the 5150)'
              % (out['cyc_mean'], out['cyc_p99'], out['cyc_max'], out['cyc_max'] / 4770.0))
        print('  record: mean %d, worst %d bytes; POIs %d..%d'
              % (out['size_mean'], out['size_max'], out['npoi_min'], out['npoi_max']))
    return out


AREA_CYC_MAX = 200000


def prove_system(sy, deep=False):
    """rrnav's proofs on a generated system (rrnav.selfcheck's groups 1, 3,
    4, 6, 7, 10; 12 when deep). -> dict of what was proved."""
    import random
    out = {}
    b = system_bytes(sy)
    n = len(sy['pois'])
    assert len(b) == N.SYS_HEAD + N.POI_BYTES * n + N.ZONE_BYTES * len(sy['zones']) \
        + N.ENC_BYTES * len(sy['encs']) + N.NAME_BYTES * n and len(b) <= 512
    assert n <= N.MAX_POI and len(sy['zones']) <= N.MAX_ZONE and len(sy['encs']) <= N.MAX_ENC
    # 3. the nudge
    st = N.nudge_report(sy, quiet=True)
    assert st['fails'] == 0, (sy['seed'], st['fails'])
    # (rrnav asserts KESTREL's under 120k; a generated system has up to
    # five planets where KESTREL's areas meet four, and AREA_CYC_MAX is the
    # bound the plan quotes: once, at a drop-out or an arrival)
    assert st['cyc_max'] < AREA_CYC_MAX, (sy['seed'], st['cyc_max'])
    out['areas'] = st['areas']
    out['area_cyc'] = st['cyc_max']
    # 4. one area item in view
    g = T.ADAPTERS['cga']
    for i in range(n):
        P, W, area, _ = N.at_poi(sy, i, came_from=0 if i else 2)
        for step in range(0, 101, 10):
            Wt = N.turned(N.turned(W, yaw=step), pitch=step // 3, roll=step // 7)
            inview = 0
            for it in area['items']:
                pc = R.project_centre(N.to_view(Wt, it['d']), g)
                if pc is None:
                    continue
                r = (it['t'] * g['fx16']) >> 16
                if it['kind'] == N.K_SUN:
                    r *= 2
                x, y = abs((pc[0] + 8) >> 4), abs((pc[1] + 8) >> 4)
                ry = r * g['fy16'] // g['fx16']
                if x - r < g['w'] // 2 and y - ry < g['h'] // 2:
                    inview += 1
            assert inview <= 1, (sy['seed'], sy['pois'][i]['name'], step, inview)
    # 6. the jump, every pair: monotone, on its stop point, no body ahead
    #    recedes, a planet's arrival tangent at the ceiling
    jumps = 0
    for a in range(n):
        for b_ in range(n):
            if a == b_:
                continue
            P0 = N.ppos(sy['pois'][a])
            Ps, run, nt = N.stop_point(sy, P0, b_)
            if run < 30:
                continue
            jumps += 1
            dv = [Ps[c] - P0[c] for c in range(3)]
            last, lastP, P = -1, P0, P0
            for t in range(1, nt + 1):
                P, f = N.jump_pos(P0, Ps, t, nt)
                assert f >= last
                last = f
                if t % 16 == 0:
                    for p in sy['pois']:
                        B = N.ppos(p)
                        ahead = sum((B[c] - P[c]) * dv[c] for c in range(3))
                        d0 = sum((B[c] - lastP[c]) ** 2 for c in range(3))
                        d1 = sum((B[c] - P[c]) ** 2 for c in range(3))
                        # (rrnav's group 6 allows 2 sqrt(d0): one su of
                        # error. jump_pos floors each axis, up to 1 su
                        # each, so a body ABEAM - ahead by a hair - can
                        # gain 2 sqrt(3) sqrt(d0): KESTREL has none abeam,
                        # a generated system does. The bound is the floor's.)
                        if ahead > 0 and d0 > 400:
                            assert d1 <= d0 + 2 * 1.7321 * math.sqrt(d0) + 4, (sy['seed'], a, b_, t)
                    lastP = P
            assert max(abs(P[c] - Ps[c]) for c in range(3)) <= 1
            p = sy['pois'][b_]
            if p['kind'] == N.K_PLANET:
                e = N.body_sky(p, Ps)
                assert abs(e[2] - N.T_PLANET_NEAR) <= N.T_PLANET_NEAR // 10 or e[2] == 0xFFFF, \
                    (sy['seed'], p['name'], e[2])
    out['jumps'] = jumps
    # 7. interception: deterministic; the patrol zone never rolls; odds
    home = next(i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_STATION)
    gate = next(i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_GATE)
    j1, j2 = N.Jump(sy, N.ppos(sy['pois'][home]), gate, 99), N.Jump(sy, N.ppos(sy['pois'][home]), gate, 99)
    while not j1.tick():
        pass
    while not j2.tick():
        pass
    assert j1.event == j2.event and j1.rolls == j2.rolls
    if deep:
        hits = 0
        for sd in range(600):
            j = N.Jump(sy, N.ppos(sy['pois'][home]), gate, sd * 7 + 1)
            while not j.tick():
                pass
            hits += j.event[0] == 'intercept'
        want = N.risk_pct(sy, N.ppos(sy['pois'][home]), gate)
        assert abs(100.0 * hits / 600 - want) < 7, (sy['seed'], hits, want)
        out['risk'] = want
    # 10. six squares reach every POI
    rs = N.reach_report(sy, quiet=True)
    assert rs['squares'] == rs['views'] and rs['direct'] > 0
    out['views'], out['twins'], out['inview'] = rs['views'], rs['twins'], rs['most_in_view']
    # 12. nav_tick: a fuzz session, every word idempotent, recorded, replayed
    if deep:
        rnd = random.Random(sy['seed'])
        fl = N.new_flight(sy, seed=11)
        start = S.unpack_start(S.pack_start(fl))
        words, seen = [], set()
        while len(words) < 2500:
            r = rnd.random()
            inp, cnt = ((0, rnd.randrange(1, 50)) if r < 0.3 else
                        (rnd.choice([1, 2, 4, 8, 0x40, 0x100]), rnd.randrange(1, 30)) if r < 0.5 else
                        (0x1000, 1) if r < 0.58 else (0x0400, 1) if r < 0.78 else (0x2000, 1))
            for _ in range(cnt):
                twin = S.unpack_start(S.pack_start(fl))
                o, ev = N.nav_tick(fl, sy, inp)
                o2, _ = N.nav_tick(twin, sy, o)
                assert o2 == o and S.pack_start(twin) == S.pack_start(fl)
                if ev.event:
                    seen.add(ev.event[0])
                S.tick(fl, o)
                words.append(o)
        assert {'depart', 'abort', 'area'} <= seen, seen
        data, fin = N._with_nav(sy, S.record, start, words, scenario=0xFF,
                                sysrec=system_bytes(sy))
        ok, msg, _ = play_generated(data)
        assert ok and S.checksum(fin) == S.checksum(fl), msg
        out['ticks'] = len(words)
        out['events'] = sorted(seen)
    return out


def play_generated(data):
    """Replays a SYSTEM flight's .RRC whose record a GENVER generated: the
    record rides in the file (17.14), so the replay needs no generator - but
    it CAN check it: regenerating from the head's seed, tier and rule set
    must give the same bytes (a different GENVER is not an error: the file's
    own record is the truth)."""
    h = S.parse_rrc(data)
    rec = bytes(h['sysrec'])
    sy = parse_record(rec)
    if rec[9] == GENVER and sy.get('standalone'):
        again = system_bytes(generate(context(sy['seed'], tier=rec[13])))
        if again != rec:
            return False, 'the record is not the one GENVER %d gives seed %d' % (GENVER, sy['seed']), None
    return N._with_nav(sy, S.play, data)


def parse_record(rec):
    """A system record's bytes -> the dict rrnav flies (the inverse of
    system_bytes for everything NAV reads)."""
    (mag, ver, npoi, nz, ne, light, danger, enc, genver, seed, _nm, tier, fac, rs) = \
        struct.unpack_from('<2sBBBBBBBBHBBBB', rec, 0)
    assert mag == b'RS'
    inv = {}
    for m, k in T.MAT.items():
        for sh in range(8):
            inv.setdefault(T.ink(k, sh), (m, sh))
    pois = []
    at = 16
    nm_at = 16 + 16 * npoi + 8 * nz + 16 * ne
    for i in range(npoi):
        x, y, z, kind, r, ink, aux, f, _z, ia, par, _n, _ = struct.unpack_from('<hhbBHBBBBBBBB', rec, at)
        name = rec[nm_at + 8 * i:nm_at + 8 * i + 8].rstrip(b'\0').decode()
        body = kind in N.BODIES
        mat, sh = inv[ink] if body else ('steel', 5)
        pois.append(N.poi(name, kind, x, y, z, r=r, mat=mat, shade=sh, ia=ia,
                          parent=None if par == 0xFF else par, faction=f,
                          model=0 if body else ink, aux=aux))
        at += 16
    zones = []
    for _ in range(nz):
        sh = rec[at] & 15
        e = rec[at] >> 4
        if sh == N.Z_DISC:
            _, cx, cy, r, d = struct.unpack_from('<BhhHB', rec, at)
            shape = (sh, cx, cy, r)
        elif sh == N.Z_RING:
            _, p, r0, r1, d = struct.unpack_from('<BBHHBx', rec, at)
            shape = (sh, p, r0, r1)
        else:
            _, a, b, hw, d = struct.unpack_from('<BBBxHBx', rec, at)
            shape = (sh, a, b, hw)
        zones.append(dict(shape=shape, danger=d, enc=e, name=''))
        at += 8
    encs = []
    for _ in range(ne):
        rows = [tuple(rec[at + 4 * k:at + 4 * k + 4]) for k in range(4)]
        encs.append(rows)
        at += 16
    sy = dict(name=pois[0]['name'], seed=seed, light=light, pois=pois, zones=zones,
              danger=danger, enc=enc, encs=encs, genver=genver, tier=tier, faction=fac, ruleset=rs,
              standalone=all(p['kind'] != N.K_GATE or p['name'] in ('LANEGATE', 'FARGATE') for p in pois))
    return sy


def selfcheck(nseeds=200):
    t0 = time.time()
    n = 0
    # 1. KESTREL is unchanged through this file's record and its parser
    kb = system_bytes(dict(N.KESTREL))
    assert kb == N.system_bytes(N.KESTREL), 'GENVER 0, tier 0: KESTREL byte for byte'
    assert system_bytes(parse_record(kb)) == kb
    n += 1
    # 2. determinism: a seed gives the same bytes twice, through a parse,
    #    and from a fresh stream; neighbouring seeds differ
    seen = {}
    for s in range(nseeds):
        ctx = context(s * 331 + 7, tier=s % len(TIERS))
        a, b = system_bytes(generate(ctx)), system_bytes(generate(dict(ctx)))
        assert a == b, s
        assert system_bytes(parse_record(a)) == a, s
        seen[a] = s
    assert len(seen) == nseeds, 'two seeds gave one system'
    n += 1
    # 3. every generated system passes rrnav's proofs; every 8th the deep
    #    ones (interception odds, nav_tick's record and replay)
    worst = dict(area_cyc=0, inview=0, twins=0)
    deep_n = 0
    for s in range(nseeds):
        sy = generate(context(s * 331 + 7, tier=s % len(TIERS)))
        deep = s % 8 == 0
        r = prove_system(sy, deep=deep)
        deep_n += deep
        for k in worst:
            worst[k] = max(worst[k], r[k])
    n += 1
    # 4. the cost and the record fit: the worst generation, the worst record
    st = stats(nseeds=max(64, nseeds // 2), quiet=True)
    assert st['size_max'] <= 512 and st['npoi_max'] <= N.MAX_POI
    assert st['cyc_max'] < 2000000, st['cyc_max']
    n += 1
    # 5. panel text for every POI of a sample fits RRSP_TEXT's fields
    for s in SAMPLE_SEEDS:
        sy = generate(context(s))
        for i in range(len(sy['pois'])):
            panel_text(sy, i)
    n += 1
    # 6. the galaxy: deterministic, connected, planar, degree <= 4, at
    #    least G_MINHOPS from home to Regulus, every node's system generated
    #    with its gates at its lanes, and each lane's two gates name each
    #    other
    gst = dict(nodes=[], loops=[], dead=[], hops=[], tries=[], cyc=[])
    for gs in range(0, 64 * 997, 997):
        gx, cyc = priced(galaxy, gs & 0xFFFF)
        assert galaxy_bytes(gx) == galaxy_bytes(galaxy(gs & 0xFFFF))
        nn = len(gx['nodes'])
        d = hops(gx)
        assert len(d) == nn and d[gx['regulus']] >= G_MINHOPS
        assert all(len(nd['nb']) <= G_DEG for nd in gx['nodes'])
        P = [(nd['x'], nd['y']) for nd in gx['nodes']]
        L = gx['lanes']
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                assert not _cross(P[L[i][0]], P[L[i][1]], P[L[j][0]], P[L[j][1]]), (gs, L[i], L[j])
        names = [nd['name'] for nd in gx['nodes']]
        assert len(set(names)) == nn
        gst['nodes'].append(nn)
        gst['loops'].append(len(L) - (nn - 1))
        gst['dead'].append(sum(1 for nd in gx['nodes'] if len(nd['nb']) == 1))
        gst['hops'].append(d[gx['regulus']])
        gst['tries'].append(gx['tries'])
        gst['cyc'].append(cyc)
        if gs < 8 * 997:
            for i in range(nn):
                sy = generate(node_context(gx, i))
                gates = [p for p in sy['pois'] if p['kind'] == N.K_GATE]
                assert len(gates) == len(gx['nodes'][i]['nb'])
                for j in gx['nodes'][i]['nb']:
                    assert any(p['name'] == ('>' + gx['nodes'][j]['name'])[:8] for p in gates)
                if i % 8 == 0:
                    prove_system(sy)
    assert gx['nodes'][gx['regulus']]['name'] == 'REGULUS'
    n += 1
    # 7. the RUN block fits STATE's reservation
    lay, total = run_layout()
    assert total <= RUN_MAX, total
    assert len(galaxy_bytes(galaxy(GAL_SEEDS[0]))) <= 16 * 32
    n += 1
    print('rrgal selfcheck: %d groups passed in %.0f s (%d generated systems proved by rrnav, %d of them '
          'deep: odds and nav_tick replay; worst area %d cycles, at most %d POIs in view, %d twins; '
          'generator worst %d cycles, record worst %d bytes, %.1f%% attempts refused; 64 galaxies: '
          '%d..%d nodes, %d..%d loops, %d..%d dead ends, %d..%d hops to Regulus, worst %d cycles; '
          'RUN block %d of %d bytes)'
          % (n, time.time() - t0, nseeds, deep_n, worst['area_cyc'], worst['inview'], worst['twins'],
             st['cyc_max'], st['size_max'], 100 * st['rej_rate'], min(gst['nodes']), max(gst['nodes']),
             min(gst['loops']), max(gst['loops']), min(gst['dead']), max(gst['dead']),
             min(gst['hops']), max(gst['hops']), max(gst['cyc']), total, RUN_MAX))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', nargs='?', default='')
    ap.add_argument('arg', nargs='?', default='')
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--seeds', type=int, default=200)
    ap.add_argument('--tier', type=int, default=1)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck(a.seeds)
    elif a.cmd == 'system':
        dump_system(generate(context(int(a.arg, 0), tier=a.tier)))
    elif a.cmd == 'samples':
        for s in SAMPLE_SEEDS:
            sy = generate(context(s))
            dump_system(sy)
            for i in (0, 1, 2):
                t, f, p = panel_text(sy, i)
                print('    panel %-8s %s | %s | %s' % (sy['pois'][i]['name'], t, f, p))
            print()
        gx = galaxy(GAL_SEEDS[0])
        dump_galaxy(gx)
    elif a.cmd == 'stats':
        stats(a.seeds)
    elif a.cmd == 'galaxy':
        dump_galaxy(galaxy(int(a.arg, 0)))
    elif a.cmd == 'lane':
        for ad in ('cga', 'herc', 'planar16'):
            for opt in ('W1', 'W2', 'W3'):
                w, mean = lane_cost(opt, ad)
                print('%-8s %s worst %6d (%3d%% of %d) mean %6d   lines+marks %6d dust %5d erase %6d present %6d'
                      % (ad, opt, w['total'], 100 * w['total'] // w['budget'], w['budget'], mean,
                         w['lines'], w['dust'], w['erase'], w['present']))
    elif a.cmd == 'pics':
        for p in pics(a.out or 'build/rrgal'):
            print(p)
    elif a.cmd == 'run':
        lay, total = run_layout()
        for name, at, n, why in lay:
            print('  %5d +%-4d %-12s %s' % (5440 + at, n, name, why))
        print('  %d of %d bytes' % (total, RUN_MAX))
    else:
        ap.print_help()


def dump_galaxy(gx):
    d = hops(gx)
    print('GALAXY %04X  GALVER %d: %d nodes, %d lanes (%d loops), home %s, Regulus %d hops; '
          '%d attempt(s), %d draws; cache %d bytes'
          % (gx['seed'], GALVER, len(gx['nodes']), len(gx['lanes']), len(gx['lanes']) - len(gx['nodes']) + 1,
             gx['nodes'][gx['home']]['name'], d[gx['regulus']], gx['tries'], gx['draws'], len(galaxy_bytes(gx))))
    for i, nd in enumerate(gx['nodes']):
        print('  %2d %-8s (%3d,%3d) col %d tier %d sector %d %-10s seed %04X hops %2d  lanes %s' % (
            i, nd['name'], nd['x'], nd['y'], nd['col'], nd['tier'], nd['sector'],
            N.FACTIONS[nd['faction']], nd['sseed'], d[i],
            ' '.join('%s(%d)' % (gx['nodes'][j]['name'], next(l for a, b, l in gx['lanes'] if {a, b} == {i, j}))
                     for j in nd['nb'])))


if __name__ == '__main__':
    main()
