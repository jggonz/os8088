#!/usr/bin/env python3
"""rrgal.py - Regulus Run, Phase 3: the host-side reference of SYSTEM
GENERATION and of the GALAXY (docs/plans/completed/REGULUS-GALAXY-PLAN.md).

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

GENVER = 10             # the generator's version: byte 9 of the record head
#                         (0 = authored). A recording names it; a change to
#                         any table or step below that moves a byte of any
#                         seed's record is a new GENVER. 2 (2026-12-06): a
#                         station's model by its word and faction, a belt's
#                         the one rock under the station's cost (18.7).
#                         3 (2026-12-08, REGULUS-SPEC 21): the six factions -
#                         THE ORG builds megastores (M_HUB), THE KLANG mead
#                         halls (M_BASTION), as the Feds' tollhouses
#                         4 (RR_SIMVER 44, REGULUS-SPEC 19.9.4): the gate
#                         lane's rows are faction 0, the system's holder
#                         5 (2026-12-08, built as 3, then 4): a body's FORM (17.1.1),
#                         drawn after the gates - a star's and a planet's
#                         template kind, byte 15 of the POI; a belt's ROCK
#                         FIELD, a wreck's DERELICT, a COMET and the
#                         system's DECORATION (17.1.2, 17.1.3)
#                         6 (2026-12-08, REGULUS-SPEC 21.5, 21.10): FACTION
#                         AREAS - a station's owner (the primary, or a
#                         secondary), the zones' tables by owner, every
#                         POI's faction byte, the NEBULA's and the ROCK
#                         FIELD's dangers; the head's byte 15 the system's
#                         JUMP FUEL ODDS (the rule set retired to 0)
#                         7 (2026-12-08, REGULUS-SPEC 21.10): FUEL_ODDS
#                         raised - under 6's the starter WREN (a 3-lane
#                         tank) could reach REGULUS in 22% of galaxies
#                         even flying the best route; now 91%
#                         8 (2026-12-08, REGULUS-SPEC 22.3): the record's
#                         cap 14, so two SITES always fit (MAX_POI_GEN)
#                         9 (2026-12-09, REGULUS-SPEC 18.26): THE REGULUS
#                         SYSTEM - a context's `regulus` takes the authored
#                         body (rrnav.REGULUS_BODY) for steps 1-8 and 10-11,
#                         the gates drawn as ever; and a STANDALONE system
#                         (SETUP's) named by the node namer (setup_name) as
#                         its context's name, not drawn in its stream
#                         10 (2026-12-11, REGULUS-SPEC 27.5, 27.6): the
#                         head's byte 15 a FUEL NODE's JSTOCK2 (its first
#                         station always stocks, the others under it), 0
#                         elsewhere (no station stocks) - and the forced
#                         FUEL CACHE (NF_JCACHE) is its node's first site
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
#   station's patrol disc, the inner disc; the encounter rows' tier shift;
#   the odds (of 256) of a FORM (17.1.1, GENVER 5) for the star and for each
#   planet - which of the three, one more draw, even odds; the odds of a
#   belt's ROCK FIELD and a wreck's DERELICT form, of a COMET (17.1.2) and
#   of the DECORATION (17.1.3) - placeholders, by tier only
TIERS = [
    dict(pl=(3, 4), st=(2, 3), belt=160, neb=96, beacon=192, wreck=32,
         d_open=10, d_ring=64, d_lane=32, d_patrol=0, d_inner=4, shift=0, xstar=20, xplanet=40,
         xbelt=64, xwreck=64, comet=48, gal=32),
    dict(pl=(3, 5), st=(2, 3), belt=192, neb=128, beacon=160, wreck=64,
         d_open=18, d_ring=90, d_lane=48, d_patrol=0, d_inner=6, shift=1, xstar=24, xplanet=48,
         xbelt=72, xwreck=80, comet=56, gal=40),
    dict(pl=(2, 5), st=(1, 3), belt=192, neb=128, beacon=128, wreck=96,
         d_open=24, d_ring=100, d_lane=56, d_patrol=4, d_inner=8, shift=2, xstar=32, xplanet=56,
         xbelt=80, xwreck=96, comet=64, gal=48),
    dict(pl=(2, 5), st=(1, 2), belt=208, neb=144, beacon=96, wreck=128,
         d_open=30, d_ring=112, d_lane=64, d_patrol=8, d_inner=10, shift=3, xstar=40, xplanet=64,
         xbelt=96, xwreck=112, comet=72, gal=56),
    dict(pl=(2, 4), st=(1, 2), belt=224, neb=160, beacon=64, wreck=160,
         d_open=36, d_ring=124, d_lane=72, d_patrol=12, d_inner=14, shift=4, xstar=48, xplanet=72,
         xbelt=112, xwreck=128, comet=80, gal=64),
    dict(pl=(2, 4), st=(1, 2), belt=224, neb=176, beacon=64, wreck=192,
         d_open=44, d_ring=136, d_lane=84, d_patrol=16, d_inner=18, shift=5, xstar=56, xplanet=80,
         xbelt=128, xwreck=144, comet=88, gal=72),
    dict(pl=(1, 4), st=(1, 1), belt=240, neb=192, beacon=32, wreck=208,
         d_open=52, d_ring=148, d_lane=96, d_patrol=24, d_inner=24, shift=6, xstar=64, xplanet=88,
         xbelt=144, xwreck=160, comet=96, gal=80),
    dict(pl=(1, 3), st=(1, 1), belt=240, neb=208, beacon=32, wreck=224,
         d_open=60, d_ring=160, d_lane=108, d_patrol=32, d_inner=32, shift=7, xstar=72, xplanet=96,
         xbelt=160, xwreck=176, comet=104, gal=88),
]

# ENCOUNTER TABLES: KESTREL's three as the base rows (open, belt, lane);
# a tier moves 8 * shift of weight from row 0 (the fighter) to row 1 (the
# gunship). faction 0 in a row is "the system's own": the record's byte
# 14, the system's PRIMARY (GENVER 4, RR_SIMVER 44, REGULUS-SPEC 19.9.4 -
# rrnav.row_faction). ENC_BASE is KESTREL's history; a generated system's
# tables are its factions' AREAS (GENVER 6, 21.5: ENC_PRIMARY, ENC_SECOND). The gate
# lane is patrolled by the holder, so every faction's ladder is flown
# somewhere: the open and the belt stay the scavengers'.
ENC_BASE = [
    [(128, 3, 0, 0), (96, 3, 2, 2), (32, 3, 1, 1), (0, 0, 0, 0)],      # open: pirates
    [(64, 3, 0, 0), (160, 3, 2, 2), (32, 3, 1, 1), (0, 0, 0, 0)],      # belt raiders
    [(96, 0, 0, 0), (32, 3, 2, 2), (128, 0, 1, 1), (0, 0, 0, 0)],      # lane: its holder's
]
OWN_FACTIONS = (1, 2)           # a STANDALONE system's station owners (MERIDIAN, GORSE CO)

# FACTION AREAS (GENVER 6, REGULUS-SPEC 21.5): a system's TABLES are its
# factions' - table 0 the PRIMARY's (the holder: open space, the inner
# disc, the home patrol, its stations' patrols), table k the k'th
# SECONDARY's (its areas: the belt ring, the patrol of a station it owns,
# the gate lane for THE FEDS) - each four rows (weight, faction, the
# ladder SLOT, profile). A secondary's area lies in the primary's system,
# so its fourth row is the primary's fighters: where two areas meet,
# either faction can interdict. A STANDALONE system (SETUP's: no galaxy,
# faction 0) has one table, SCALLYWAGS' (STANDALONE_FAC).
ENC_PRIMARY = ((128, 0, 0), (96, 2, 2), (32, 1, 1))    # (weight, slot, profile)
ENC_SECOND = ((96, 0, 0), (72, 2, 2), (24, 1, 1))      # ...and (64, the primary, 0, 0)
ENC_OVERLAP = 64
STANDALONE_FAC = 3              # (rrfac F_SCW)
SEC_STATION = 3                 # (mask of mix(seed, 0x5300 + k)): a non-home station k
#                                 is its secondary k's unless this is 0 (3 in 4)
NEB_DANGER_SH = 1               # (21.10) a NEBULA: every danger + danger >> this (x1.5)
ROCKS_DANGER_SH = 1             # (21.10) a ROCK FIELD: its ring's danger >> this (cover)

# PROPS: a local kind's model by (kind, variant) (REGULUS-SPEC 18.7). A
# STATION's row is not read since GENVER 2: its model is STATION_MODEL's
# for its word, or FACTION_STATION's for a faction that builds one kind.
# Only a prop whose DRAWN COST is at or under the built-in station's at the
# dock (rrprops' mean AND worst pose, on CGA, Hercules and the planar card)
# may be picked - PICK_CEILING; the lanegate is the one gate there is and is
# exempt (`pickable`, checked). rock1 (worst 162k on CGA) and rock3 (166k)
# are over the station's 160k, so a generated belt is rock2.
KIND_MODEL = {
    N.K_STATION: (3, 3, 3, 3),          # not read (GENVER 2): STATION_MODEL
    N.K_BELT: (19, 19, 19, 19),         # rock2 (rock1 16, rock3 20: over the ceiling)
    N.K_GATE: (17, 17, 17, 17),         # lanegate 17 (exempt: the only gate)
    N.K_BEACON: (18, 18, 18, 18),       # beacon 18
    N.K_WRECK: (21, 21, 21, 21),        # wreck 21
    N.K_COMET: (49, 49, 49, 49),        # comet (17.1.2): its nucleus
}
# A WRECK with the DERELICT form (17.1.2): its variant's hulk - a warship,
# a freighter, a station section (rrbdtpl's three derelict silhouettes)
DERELICT_MODEL = (50, 51, 52)
M_STATION, M_HUB, M_SPINDLE, M_REFINERY, M_BASTION = 3, 22, 23, 24, 25
# a station's model by its WORD (STATION_WORDS' order): its role - trade
# (hub), port (spindle), works (refinery), fort (bastion); HIGHDOCK is
# R3D's own station, as KESTREL's HIGHDOCK is (and REFINERY the refinery,
# as KESTREL's). In pick_word's every-word-taken case (rule set 0 never
# reaches it) the word is words[i]'s, whose letters the name keeps.
STATION_MODEL = (M_STATION, M_REFINERY, M_BASTION, M_REFINERY,     # HIGHDOCK REFINERY OUTPOST FOUNDRY
                 M_HUB, M_SPINDLE, M_SPINDLE, M_HUB,               # DEPOT ANCHOR SPINDLE HAVEN
                 M_REFINERY, M_HUB, M_BASTION, M_SPINDLE,          # YARDS MARKET BASTION LOCKSIDE
                 M_SPINDLE, M_BASTION, M_BASTION, M_HUB)           # TERMINUS WATCH HOLDFAST COURT
# a faction that builds ONE kind of station, whatever the word (0: by the
# word): by faction id (tools/rrfac.py, REGULUS-SPEC 21) - the Feds'
# tollhouses and the Klang's mead halls are forts, the Org's megastores hubs
import rrfac as F      # noqa: E402
FACTION_STATION = tuple(f['station'] for f in F.FACTIONS)
PICK_EXEMPT = (17,)             # the lanegate: the only gate model there is

# NAMES (the owner, 2026-12-06: "Generated is fine, if they come out half
# decent"). A name is a HEAD, an optional MIDDLE (one in four) and a TAIL,
# one draw each: a head is 32 (draw >> 3), a middle 16 (draw >> 4), a tail
# 32 (draw >> 3). Heads end in a vowel or are vowel-consonant; middles are
# consonant-vowel; tails start with a consonant - so no junction runs two
# vowels or three consonants together, which is what made the first table
# (one list of 32 for every place) spell TAAR, QUEULNO and LYRDRA. A name is
# refused - and the next draws tried - when it repeats a letter at once
# (TALLA), repeats a two-letter pair at once (VEVEVOS, DUDUS), is longer than
# its field, is already taken, or holds a BLOCK word.
SYL_HEAD = ['KA', 'VE', 'MI', 'RO', 'DU', 'NE', 'TA', 'CY', 'HE', 'SE', 'NO', 'RI', 'TE', 'LO', 'SA', 'BE',
            'AR', 'IS', 'OR', 'EL', 'UL', 'AN', 'ES', 'AL', 'BRA', 'DRA', 'TRI', 'CA', 'VA', 'ZA', 'KI', 'MA']
SYL_MID = ['LA', 'RI', 'NE', 'VO', 'TA', 'MI', 'DE', 'SO', 'RA', 'LE', 'NI', 'VE', 'TO', 'MA', 'KE', 'SA']
SYL_TAIL = ['TOR', 'SAL', 'ZEN', 'VAN', 'MOR', 'GAR', 'PAX', 'KOS', 'LYR', 'DOR', 'RAN', 'LIS', 'NOS', 'TAN',
            'RIS', 'VEL', 'MAR', 'XIS', 'LON', 'DUS', 'NA', 'RA', 'NE', 'LA', 'TIS', 'RUS', 'GOR', 'THA',
            'CAR', 'TEL', 'VOS', 'RIC']
NAME_MID_ODDS = 64      # of 256: a middle syllable
BLOCK = ('ASS', 'DIE', 'KIL', 'SEX', 'NAZ', 'RAP', 'MORON', 'KAKA', 'CACA', 'PIS', 'ARSE', 'TIT', 'CUN',
         'FUK', 'ANUS', 'CUM', 'FAG', 'POO', 'DICK', 'COCK', 'NIG', 'SHIT', 'PORN', 'WANK', 'GAY',
         'RAPE', 'DAMN', 'HELL', 'SLUT', 'TWAT')   # never inside a name
STATION_WORDS = ['HIGHDOCK', 'REFINERY', 'OUTPOST', 'FOUNDRY', 'DEPOT', 'ANCHOR',
                 'SPINDLE', 'HAVEN', 'YARDS', 'MARKET', 'BASTION', 'LOCKSIDE',
                 'TERMINUS', 'WATCH', 'HOLDFAST', 'COURT']
BELT_WORDS = ['SHOALS', 'DRIFT', 'REEF', 'SCREE', 'SHALLOWS', 'TALUS', 'RUBBLE', 'SKERRY']
NEB_WORDS = ['THE VEIL', 'SHROUD', 'THE MIST', 'THE FOG', 'THE HAZE', 'PALL', 'GLOAM', 'MURK']
WRECK_WORDS = ['HULK', 'WRECK', 'DERELICT', 'CARCASS']
COMET_WORDS = ['WANDERER', 'LANTERN', 'THE TAIL', 'ICEFALL', 'LONGSHOT', 'SEVERN', 'KELDA', 'HALLOW']

MAX_POI_GEN = 14                # rrnav.MAX_POI less SITE_ROOM: two SITES always fit (22.3)
MAX_ZONE_GEN = 6
MAX_TRIES = 8                   # attempts before the fallback layout

SEP_LOCAL = 1500                # su between two local objects (not attached)
SEP_BODY = 500                  # su between two bodies' stands
SEP_LB = 400                    # su from a body's stand to a local object


def station_model(word_ix, faction):
    """A generated station's model (GENVER 2): its faction's, else its word's."""
    return FACTION_STATION[faction] or STATION_MODEL[word_ix]


def pickable():
    """Every model id the rule can pick, each with its near level's hulls,
    faces, edges and vertices and its drawn cost (rrprops: mean and worst
    pose, thousands of cycles, CGA, Hercules, planar) against the built-in
    station's at the dock. -> [(id, name, (h, f, e, v), costs, ok)] and the
    station's costs. `ok`: at or under the station's mean AND worst on every
    adapter (or PICK_EXEMPT)."""
    import rrprops as P
    import rrmodel as RM
    import rrmsn                # (24.4.5) a MISSION SITE's MS_MODEL is picked too
    ids = sorted(set(STATION_MODEL) | {f for f in FACTION_STATION if f} |
                 {v for k in (N.K_BELT, N.K_GATE, N.K_BEACON, N.K_WRECK, N.K_COMET)
                  for v in KIND_MODEL[k]} | set(DERELICT_MODEL) | set(rrmsn.SITE_MODELS))

    def costs(nm):
        return [P.stats(nm, ad)[:2] for ad in ('cga', 'herc', 'planar16')]
    base = costs('station')
    out = []
    for i in ids:
        nm = 'station' if i == M_STATION else RM.PROP_IDS[i]
        L = P.model(nm)['levels'][0]
        c = costs(nm)
        ok = i in PICK_EXEMPT or all(m_ <= bm and w <= bw for (m_, w), (bm, bw) in zip(c, base))
        out.append((i, nm, (len(L['hulls']), len(L['faces']), L['nedges'], len(L['verts'])), c, ok))
    return out, base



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


NAME_TRIES = 16


def name_ok(s, taken, maxlen):
    """The name rules (cheap: one pass of byte and word compares)."""
    if len(s) > maxlen or s in taken or any(b in s for b in BLOCK):
        return False
    if any(s[i] == s[i + 1] for i in range(len(s) - 1)):
        return False                                    # TALLA
    if any(s[i:i + 2] == s[i + 2:i + 4] for i in range(len(s) - 3)):
        return False                                    # VEVEVOS, DUDUS
    return True


def make_name(st, taken=(), maxlen=8):
    """A pronounceable name (REGULUS-SPEC 18.6): draws, in order, the
    middle's chance, the head, the middle (when the chance fell), the tail;
    refused by `name_ok` -> the next draws, up to NAME_TRIES; then 'X' and
    the stream's state in four hex digits (deterministic)."""
    for _ in range(NAME_TRIES):
        mid = st.chance(NAME_MID_ODDS)
        sy = [SYL_HEAD[st.draw() >> 3]]
        if mid:
            sy.append(SYL_MID[st.draw() >> 4])
        sy.append(SYL_TAIL[st.draw() >> 3])
        s = ''.join(sy)
        C(mem=8 * len(sy), alu=12 + 3 * len(s) + len(BLOCK) * 2)
        if not name_ok(s, taken, maxlen):
            continue
        return s
    return 'X%04X' % st.seed


def pick_word(st, words, taken):
    """-> the word; `st.pick_ix` is the index of the word it came from
    (GENVER 2: a station's model is its word's)."""
    i = st.range(len(words))
    for k in range(len(words)):
        st.pick_ix = (i + k) % len(words)
        w = words[st.pick_ix]
        if w not in taken:
            return w
    st.pick_ix = i
    return words[i][:6] + '%02d' % (st.draw() % 100)


def poi(name, kind, x, y, z, **k):
    return N.poi(name, kind, max(-16000, min(16000, x)), max(-16000, min(16000, y)),
                 max(-127, min(127, z)), **k)


# =====================================================================
# THE CONTEXT: what generation reads besides the seed
# =====================================================================

def context(sseed, tier=1, faction=0, name=None, gates=None, ruleset=RULESET, sec=(), fuel=0,
            regulus=False):
    """A generation context. `gates`: [(bearing 1/1024 turn, name)] - the
    galaxy's lanes; None = SETUP's standalone system (one LANEGATE, or two).
    `name`: the system's (the galaxy's node name); None = from the seed.
    `faction`: the PRIMARY (0: standalone, the stations draw theirs);
    `sec`: the SECONDARY factions, 0..2 (21.5); `fuel`: the system's JUMP
    FUEL ODDS, of 256 a station (0: the tier's, rrship FUEL jstock; 21.10)."""
    if name is None and gates is None and not regulus:
        name = setup_name(sseed)        # (GENVER 9, 18.26.5: a standalone
                                        # system is named as a node is)
    return dict(seed=sseed & 0xFFFF, tier=tier, faction=faction, name=name, gates=gates,
                ruleset=ruleset, sec=tuple(sec), fuel=fuel, regulus=regulus)


REG_TIER = 7                    # SETUP's REGULUS (REGULUS-SPEC 18.26.5): the
REG_FAC = 5                     # last column's tier, THE ORG the system's own


def regulus_context(sseed=None):
    """SETUP's standalone REGULUS (18.26.5): the body, LANEGATE (and maybe
    FARGATE), seed rrnav.REG_SEED, tier 7, THE ORG."""
    return context(N.REG_SEED if sseed is None else sseed, tier=REG_TIER, faction=REG_FAC,
                   regulus=True)


NAME_XOR = 0x4E4D       # a node's name stream: Stream(seed ^ this) (G4, 18.26.5)


def setup_name(sseed):
    """SETUP's generated system's NAME (GENVER 9, REGULUS-SPEC 18.26.5): the
    galaxy's node namer on the seed - make_name on Stream(seed ^ 4E4Dh),
    longest 7, nothing taken - handed to the standalone context as a node's
    name is, so the record's star is named so on every attempt and SETUP's
    row can show it without generating."""
    return make_name(Stream((sseed ^ NAME_XOR) & 0xFFFF), set(), maxlen=7)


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
    if ctx.get('regulus'):
        return regulus_attempt(st, ctx, ngate)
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
    nk = 0                                      # non-home stations met
    for i in hosts:
        p = planets[i]
        off = (p['r'] * 5 >> 1) + st.span(40, 120)
        dx, dy = polar(off, st.draw() << 2)
        w = pick_word(st, STATION_WORDS, taken)
        wix = st.pick_ix
        taken.add(w)
        fac = ctx['faction'] or OWN_FACTIONS[st.range(len(OWN_FACTIONS))]
        if ctx['faction'] and i != home_host:   # (GENVER 6, 21.5) a secondary's?
            if nk < len(ctx['sec']) and mix(ctx['seed'], 0x5300 + nk) & SEC_STATION:
                fac = ctx['sec'][nk]
            nk += 1
        stations[i] = poi(w, N.K_STATION, p['x'] + dx, p['y'] + dy, p['z'] + st.span(0, 4) - 2,
                          ia=N.IA_DOCK, faction=fac, model=station_model(wix, fac))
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
    gate_at = place_gates(st, pois, taken, gates, ngate)
    # --- 7b. THE FORMS (GENVER 5, 17.1.1): in record order, the star and
    #     every planet - chance(xstar / xplanet), then which of three. After
    #     the gates (REGULUS-SPEC 18.4.1 step 10b), so a seed's places,
    #     names and models are GENVER 2's. FORM_DYSON is never drawn: the
    #     hook for Regulus' own record (rrnav).
    for p in pois:
        if p['kind'] in (N.K_SUN, N.K_PLANET):
            sunk = p['kind'] == N.K_SUN
            if st.chance(tier['xstar'] if sunk else tier['xplanet']):
                p['form'] = (N.FORMS_SUN if sunk else N.FORMS_PLANET)[st.range(3)]
        elif p['kind'] == N.K_BELT:             # (17.1.2) a ROCK FIELD
            if st.chance(tier['xbelt']):
                p['form'], p['r'] = N.FORM_ROCKS, N.ROCKS_R
        elif p['kind'] == N.K_WRECK:            # a DERELICT: its variant's hulk
            if st.chance(tier['xwreck']):
                v = st.range(3)
                p['form'], p['r'] = N.FORM_DERELICT | v << N.FORM_VSH, N.DERELICT_R
                p['model'] = DERELICT_MODEL[v]
    # --- 7c. A COMET (17.1.2): between two bands like a beacon, while the
    #     record has room; then THE DECORATION (17.1.3), the sun's aux
    if not minimal and len(pois) < MAX_POI_GEN and st.chance(tier['comet']):
        gap = st.range(len(BANDS) - 1)
        rad = (BANDS[gap][1] + BANDS[gap + 1][0]) >> 1
        x, y = polar(rad, st.draw() << 2)
        w = pick_word(st, COMET_WORDS, taken)
        taken.add(w)
        pois.append(poi(w, N.K_COMET, x, y, st.span(0, 20) - 10, r=N.COMET_R, ia=N.IA_SCAN,
                        model=KIND_MODEL[N.K_COMET][0], form=N.FORM_COMET))
    if not minimal and st.chance(tier['gal']):
        pois[0]['aux'] = 0x80 | (st.draw() & 0x3F)
    # --- 8. zones, FIRST MATCH: the home patrol, the belt ring, the gate
    #     lane, the other stations' patrols, the inner disc - each OWNED by
    #     a faction (GENVER 6, 21.5): its table is that faction's
    P = ctx['faction'] or STANDALONE_FAC
    tf = [P] + [f for f in ctx['sec'] if ctx['faction']]       # the tables' factions
    def tab(f):
        return tf.index(f) if f in tf else 0
    home = next(i for i, p in enumerate(pois) if p['kind'] == N.K_STATION)
    hp = pois[pois[home]['parent']]
    zones = [dict(shape=(N.Z_DISC, hp['x'], hp['y'], 1500), danger=tier['d_patrol'],
                  enc=tab(pois[home]['faction']), name=hp['name'][:4] + ' PATROL')]
    if belt:
        lo_, hi_ = BANDS[beltband]
        bi = next(i for i, p in enumerate(pois) if p['kind'] == N.K_BELT)
        zones.append(dict(shape=(N.Z_RING, 0, lo_ - 300, hi_ + 300),
                          danger=tier['d_ring'] >> (ROCKS_DANGER_SH if pois[bi].get('form') == N.FORM_ROCKS else 0),
                          enc=min(1, len(tf) - 1), name=pois[bi]['name']))
    zones.append(dict(shape=(N.Z_LANE, home, gate_at[0], 900), danger=tier['d_lane'], enc=tab(4),
                      name='GATE LANE'))
    for i, p in enumerate(pois):
        if p['kind'] == N.K_STATION and i != home and len(zones) < MAX_ZONE_GEN - 1:
            q = pois[p['parent']]
            zones.append(dict(shape=(N.Z_DISC, q['x'], q['y'], 1800), danger=tier['d_patrol'] + 12,
                              enc=tab(p['faction']), name=q['name'][:4] + ' PATROL'))
    zones.append(dict(shape=(N.Z_DISC, 0, 0, 3000), danger=tier['d_inner'], enc=0, name='INNER'))
    for k in range(1, len(tf)):                 # a secondary with no area takes
        if not any(z['enc'] == k for z in zones):   # the gate lane, else the
            for z in [z for z in zones if z['shape'][0] == N.Z_LANE] + [zones[-1]]:
                if z['enc'] == 0:               # inner disc, while the primary's
                    z['enc'] = k
                    break
    open_d = tier['d_open']
    if neb:                                     # (21.10) a NEBULA: x1.5 everywhere
        open_d += open_d >> NEB_DANGER_SH
        for z in zones:
            z['danger'] += z['danger'] >> NEB_DANGER_SH
    # --- 9. the encounter tables: one a faction, shifted by the tier
    encs = []
    for k, f in enumerate(tf):
        rows = [[w, f, sl, pr] for w, sl, pr in (ENC_PRIMARY if k == 0 else ENC_SECOND)]
        rows.append([0, 0, 0, 0] if k == 0 else [ENC_OVERLAP, P, 0, 0])
        mv = min(8 * tier['shift'], rows[0][0] - 32)
        rows[0][0] -= mv
        rows[1][0] += mv
        encs.append([tuple(r) for r in rows])
    # --- 9b. every POI's FACTION byte (21.5): a station's its owner's, any
    #     other's the faction of the zone it lies in (its table's first row),
    #     open space the primary's
    sy_ = dict(pois=pois, zones=zones, danger=open_d, enc=0)
    for p in pois:
        if p['kind'] != N.K_STATION:
            p['faction'] = encs[N.zone_of(sy_, (p['x'], p['y']))[2]][0][1]
    C(mem=24, alu=24)
    return dict(name=sname, seed=ctx['seed'], light=0, pois=pois, zones=zones,
                danger=open_d, enc=0, encs=encs, genver=GENVER, tier=ctx['tier'],
                faction=ctx['faction'], ruleset=ctx['ruleset'], fuel=ctx['fuel'])



def place_gates(st, pois, taken, gates, ngate):
    """Step 7 (REGULUS-SPEC 18.4.1 step 9): the gates appended to `pois` ->
    their record indices. A generated system's and the Regulus record's
    (18.26) alike."""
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
    return gate_at


def regulus_attempt(st, ctx, ngate):
    """THE REGULUS SYSTEM (REGULUS-SPEC 18.26.1): the authored body
    (rrnav.REGULUS_BODY) in place of steps 1-8 and 10-11, no draw; the gates
    after it, drawn as any system's; step 9b (the faction bytes) as any."""
    import copy
    B = N.REGULUS_BODY
    pois = [dict(p) for p in B['pois']]
    taken = set(p['name'] for p in pois)
    place_gates(st, pois, taken, ctx['gates'], ngate)
    zones = copy.deepcopy(B['zones'])
    encs = [list(e) for e in B['encs']]
    sy_ = dict(pois=pois, zones=zones, danger=B['danger'], enc=0)
    for p in pois:
        if p['kind'] != N.K_STATION:
            p['faction'] = encs[N.zone_of(sy_, (p['x'], p['y']))[2]][0][1]
    return dict(name=B['name'], seed=ctx['seed'], light=0, pois=pois, zones=zones,
                danger=B['danger'], enc=0, encs=encs, genver=GENVER, tier=ctx['tier'],
                faction=ctx['faction'], ruleset=ctx['ruleset'], fuel=ctx['fuel'])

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
    jump fuel odds in bytes 13..15 (REGULUS-SPEC 18.3; 21.10)."""
    b = bytearray(N.system_bytes(sy))
    b[9] = sy.get('genver', 0)
    b[13] = sy.get('tier', 0)
    b[14] = sy.get('faction', 0)
    b[15] = sy.get('fuel', 0)             # (GENVER 6) the jump fuel odds
    return bytes(b)


def gen_cost(ctx):
    """(system, cycles) of one generation, the checks and retries included."""
    return priced(generate, ctx)


# =====================================================================
# PANEL TEXT for a generated POI (REGULUS-SPEC 18.9): an ENTRY of 17.12's
# shape built at the panel's opening by expanding a TEMPLATE, chosen by
# (kind, hash), with the record's own fields. Nothing is stored per system.
# The templates and their word lists ride in the TEXT part under the key
# kind TK_TPL; `expand` below is the byte algorithm NAV runs.
# =====================================================================

TK_TPL = 5                      # the TEXT part's index kind (rrtext TK_* 1..4 exist)
TPL_WORDS_ID = 0                # (TK_TPL, 0): the word lists
TPL_HAIL_ID = 1                 # (TK_TPL, 1): a generated station's HAIL (G3):
                                # outside a run (in one, the station's RE-HAIL
                                # is its faction's talk, REGULUS-SPEC 21.3)
# field keys (rrtext.FIELDS 1..12, and five appended for the generator:
# rrtext's FIELDS and LABELS grow by these, in this order, at G3)
TF = dict(kind=1, faction=2, cls=3, services=5, threat=8)
TF_GEN = [('orbit', 'ORBIT'), ('size', 'SIZE'), ('leadsto', 'LEADS TO'), ('transit', 'TRANSIT'),
          ('planets', 'PLANETS'), ('fuel', 'FUEL')]     # (FUEL: F1, a station's stock)
for _k, (_n, _l) in enumerate(TF_GEN):
    TF[_n] = 13 + _k
TF['fuel'] = 21                 # (rrtext.FIELDS' 'fuel': 18 is a pod's CARGO,
                                # whose label every station's FUEL wore)
# substitution codes: a byte 01h..10h inside a template's string (no glyph is
# under 20h, 13.4) is replaced by the value; the order is the code
SUBS = ['NAME', 'STAR', 'PARENT', 'FACTION', 'BAND', 'SIZE', 'DEST', 'SECS', 'HUE', 'CLS', 'NPL',
        'NGATE', 'SPAN', 'AGE', 'FUEL', 'KIND']    # (FUEL, F1: list 6 by rrship.station_jstock;
#                                             KIND, GENVER 5: list 7, a form or a kind)
SUB = {k: i + 1 for i, k in enumerate(SUBS)}

# kind -> [(fields [(TF key, value)], paragraph)]: the TITLE is always {NAME}
# (an authored entry's title is its POI's name). Fields are in TF order.
TEMPLATES = {
    N.K_SUN: [([('kind', '{KIND}'), ('cls', '{CLS}'), ('planets', '{NPL}')],
               '{NAME} BURNS {HUE}. EVERY WORLD IN ITS LIGHT IS ON THE SURVEY, AND NONE OF THEM IS '
               'WORTH THE TRIP.'),
              ([('kind', '{KIND}'), ('cls', '{CLS}'), ('planets', '{NPL}')],
               'THE STAR BURNS {HUE}. THE LANE CHARTS NAME IT {NAME}; THE CREWS WHO WORK HERE DO NOT '
               'CALL IT ANYTHING.')],
    N.K_PLANET: [([('kind', '{KIND}'), ('orbit', '{BAND} BAND'), ('size', '{SIZE}')],
                  '{NAME} IS A {SIZE} WORLD IN THE {BAND} BAND OF {STAR}. NOTHING ON THE SURVEY SAYS '
                  'ANYONE LIVES THERE.'),
                 ([('kind', '{KIND}'), ('orbit', '{BAND} BAND'), ('size', '{SIZE}')],
                  '{STAR} SETS ON {NAME} EVERY FEW HOURS, AND NOBODY HAS WRITTEN DOWN WHY.')],
    N.K_STATION: [([('kind', 'STATION'), ('faction', '{FACTION}'), ('orbit', '{PARENT}'),
                    ('fuel', '{FUEL}')],
                   '{NAME} HANGS OFF {PARENT}. {FACTION} RUN THE LOCKS AND CHARGE FOR THE AIR.'),
                  ([('kind', 'STATION'), ('faction', '{FACTION}'), ('orbit', '{PARENT}'),
                    ('fuel', '{FUEL}')],
                   '{NAME} OVER {PARENT}: A STATION OF {FACTION}. THE DOCKMASTER WANTS YOUR NAME, YOUR '
                   'CARGO AND YOUR PATIENCE.')],
    N.K_GATE: [([('kind', 'LANEGATE'), ('leadsto', '{DEST}'), ('transit', '{SECS} S')],
                'THE GATE HOLDS A LANE OPEN TOWARD {DEST}. WHAT IS ON THE FAR SIDE IS NOT ON ANY CHART '
                'YOU OWN.')],
    N.K_BELT: [([('kind', '{KIND}'), ('threat', 'HIGH'), ('orbit', '{BAND} BAND')],
                '{NAME}: ROCK AND ICE IN THE {BAND} BAND. RAIDERS LIKE IT FOR THE SAME REASON MINERS DO.')],
    N.K_NEBULA: [([('kind', 'NEBULA'), ('size', '{SPAN}K KM')],
                  '{NAME} IS DUST LIT FROM BEHIND BY {STAR}. SCANS INSIDE IT RETURN MOSTLY OPINIONS.')],
    N.K_BEACON: [([('kind', 'BEACON'), ('cls', 'SURVEY')],
                  '{NAME} REPEATS A SURVEY CALL NOBODY ANSWERS. ITS CODE IS {AGE} YEARS OLD, OLDER THAN '
                  'THE LANE.')],
    N.K_WRECK: [([('kind', '{KIND}'), ('threat', 'UNKNOWN')],
                 'SOMETHING KILLED THIS SHIP A LONG WAY FROM {PARENT}. WHATEVER DID IT MAY STILL BE NEAR.')],
    N.K_COMET: [([('kind', 'COMET'), ('threat', 'LOW')],
                 'ICE AND DUST ON A LONG ORBIT OF {STAR}. ITS TAIL POINTS AWAY FROM THE LIGHT.')],
}

# A GENERATED STATION'S HAIL (G3, as built: REGULUS-SPEC 18.9). KESTREL's
# hails are authored by POI (rrtext TK_HAIL); a generated station has none,
# so its hail is this template, expanded like a scan's: a comm's ENTRY (no
# picture: the station's model), its title '<NAME> CONTROL' (16 cells at
# most, as KESTREL's 'HIGHDOCK CONTROL'), and the two options every station
# hail has. Not part of the record: no GENVER moves with it.
HAIL_TEMPLATE = ('{NAME} CONTROL',
                 '{NAME} CONTROL. A {FACTION} STATION IN THE {BAND} BAND OF {STAR}. DOCKING IS '
                 'OPEN AND THE FEES ARE POSTED.',
                 [('REQUEST DOCKING', 1), ('LEAVE', 0)])     # rrtext OUTCOMES: DOCK, CLOSE

# the word lists, in this order (TK_TPL 0): a list is db count, then the
# words NUL-terminated. HUE and CLS are indexed together (a class's colour).
HUES = ['YELLOW', 'ORANGE', 'RED', 'WHITE', 'BLUE-WHITE', 'DULL ORANGE']
CLASSES = ['G', 'K', 'M', 'F', 'A', 'K']
BAND_NAMES = ['INNER', 'NEAR', 'MIDDLE', 'OUTER', 'FAR']
SIZE_WORDS = ['SMALL', 'MIDDLING', 'GIANT']
FACTION_WORDS = list(F.WORDS)       # rrfac: 'NOBODY' at 0
DEST_NONE = ['THE DARK']        # a gate with no lane (SETUP's systems)
FUEL_WORDS = ['SUB ONLY', 'JUMP + SUB']     # (F1, 12.2) a station's FUEL: jump fuel stocked?
# KIND (GENVER 5, 17.1.1, 17.1.2): every kind's by kind - 1, then a FORM's
# by its RRBD_ kind + 5 (4 .. 13: every form a generator draws, and the
# galaxy between, which none does). Two are empty, being never asked for:
# a COMET always has its form, and the galaxy is no POI
KIND_WORDS = ['STAR', 'PLANET', 'NEBULA', 'STATION', 'LANEGATE', 'BELT', 'BEACON', 'WRECK',
              '', 'RINGED GIANT', 'MOON SYSTEM', 'BINARY STAR', 'PULSAR', 'BLACK HOLE',
              'SHATTERED', '', 'COMET', 'ROCK FIELD', 'DERELICT']
KIND_FORM0 = 5                  # a form's word: KIND_WORDS[(form & 15) + 5]
assert len(KIND_WORDS) == len(N.KIND_NAMES) - 1 + N.FORM_DERELICT - N.BT.KIND_FIRST + 1
assert all(KIND_WORDS[f + KIND_FORM0] in ('', N.BT.KIND_NAMES[N.BT.KINDS[f - N.BT.KIND_FIRST]]
                                          .replace(' PLANET', '').replace('SPIRAL ', ''))
           for f in range(N.BT.KIND_FIRST, N.FORM_DERELICT + 1))


def kind_word(p):
    """The {KIND} word's index (17.1.2): a form's, else the kind's."""
    return (p['form'] & 15) + KIND_FORM0 if p.get('form') else p['kind'] - 1
WORD_LISTS = [HUES, CLASSES, BAND_NAMES, SIZE_WORDS, FACTION_WORDS, DEST_NONE, FUEL_WORDS,
              KIND_WORDS]
SECS_NONE = 5                   # a gate with no lane: the transit it shows
BAND_SLACK = 400                # su: a POI's band for the text is the first whose range +-this holds it


def _tpl_str(s):
    """'{NAME} IS ...' -> bytes with the substitution codes."""
    out = bytearray()
    k = 0
    while k < len(s):
        if s[k] == '{':
            e = s.index('}', k)
            out.append(SUB[s[k + 1:e]])
            k = e + 1
        else:
            assert 32 <= ord(s[k]) < 96, s
            out.append(ord(s[k]))
            k += 1
    return bytes(out)


def template_rows():
    """-> [(TK_TPL, id, bytes)]: the rows the TEXT part's index gains (G3
    packs them with rrtext's entries). id 0 the words; (kind << 2) | v a
    template, v = 0.. its variants. A template is an ENTRY (rrtext.entry's
    shape: db pic 0, db picid 0, the title, the fields, 0, the paragraph,
    0 - no options) whose strings hold substitution codes."""
    w = bytearray()
    for lst in WORD_LISTS:
        w.append(len(lst))
        for x in lst:
            w += x.encode() + b'\0'
    rows = [(TK_TPL, TPL_WORDS_ID, bytes(w))]
    for kind in sorted(TEMPLATES):
        for v, (fields, para) in enumerate(TEMPLATES[kind]):
            b = bytearray([0, 0]) + bytes([SUB['NAME']]) + b'\0'
            for key, val in fields:
                b += bytes([TF[key]]) + _tpl_str(val) + b'\0'
            b += b'\0' + _tpl_str(para) + b'\0' + b'\0'
            rows.append((TK_TPL, (kind << 2) | v, bytes(b)))
    title, para, opts = HAIL_TEMPLATE
    b = bytearray([1, 0]) + _tpl_str(title) + b'\0' + b'\0' + _tpl_str(para) + b'\0'
    for k, (lab, oc) in enumerate(opts):
        b += bytes([0x80 | (k + 1)]) + lab.encode() + b'\0' + bytes([oc])
    rows.append((TK_TPL, TPL_HAIL_ID, bytes(b + b'\0')))
    return rows


def template_bytes():
    """What the templates add to the TEXT part: their entries and an index
    row (4 bytes) each."""
    return sum(len(b) + 4 for _, _, b in template_rows())


def poi_band(p):
    """The band a POI's text names: the first band whose range, widened by
    BAND_SLACK, holds its distance from the sun (isqrt32 of x^2 + y^2);
    none -> the last."""
    rad = isqrt(p['x'] * p['x'] + p['y'] * p['y'])
    return next((k for k, (lo, hi) in enumerate(BANDS) if lo - BAND_SLACK <= rad <= hi + BAND_SLACK),
                len(BANDS) - 1)


def sub_values(sy, i, dest=None, secs=None, home=False, sold=0):
    """The fifteen substitutions for POI i, as strings (NAV's
    expander works each out when it meets its code). `home`: the record is
    a run's home node's (its first station offers everything but jump fuel,
    its others stock jhome: FUEL, 27.6.1);
    `sold`: the lanes the run has bought at this station (19.18.10)."""
    p = sy['pois'][i]
    h = mix(sy['seed'], i + 1)                  # this POI's hash
    h0 = mix(sy['seed'], 1)                     # the star's: its hue and class
    par = sy['pois'][p['parent']]['name'] if p.get('parent') is not None else sy['pois'][0]['name']
    return dict(NAME=p['name'], STAR=sy['pois'][0]['name'], PARENT=par,
                FACTION=FACTION_WORDS[p['faction']], BAND=BAND_NAMES[poi_band(p)],
                SIZE=SIZE_WORDS[0 if p['r'] < 30 else 1 if p['r'] < 80 else 2],
                DEST=dest or DEST_NONE[0], SECS=str(secs or SECS_NONE),
                HUE=HUES[(h0 >> 8) % len(HUES)], CLS=CLASSES[(h0 >> 8) % len(CLASSES)],
                NPL=str(sum(1 for q in sy['pois'] if q['kind'] == N.K_PLANET)),
                NGATE=str(sum(1 for q in sy['pois'] if q['kind'] == N.K_GATE)),
                SPAN=str(p['r'] // 10), AGE=str(40 + (h & 127)),
                FUEL=FUEL_WORDS[_fuel_of(sy, i, home, sold)],
                KIND=KIND_WORDS[kind_word(p)])


def _fuel_of(sy, i, home, sold=0):
    """(F1) 1 when POI i (a station) still HAS jump fuel: its stock
    (rrship.station_jamt; the home's first station none, its others jhome) past the
    lanes the run has bought there (19.18.10) - a station sold out reads
    SUB ONLY."""
    import rrship as SH_
    p = sy['pois'][i]
    first = next((k for k, q in enumerate(sy['pois']) if q['kind'] == N.K_STATION), None)
    return int(SH_.station_jamt(sy['seed'], i, sy.get('tier', 0), p.get('model', 0),
                                p.get('faction', 0), home and i == first, sy.get('fuel', 0),
                                i == first, home and i != first) > sold)   # (27.5, 27.6.1)


def template_for(sy, i):
    """-> the template's row id: variant (hash >> 8) mod the kind's count."""
    kind = sy['pois'][i]['kind']
    h = mix(sy['seed'], i + 1)
    return (kind << 2) | ((h >> 8) % len(TEMPLATES[kind]))


def expand(sy, i, dest=None, secs=None, hail=False, home=False):
    """THE EXPANDER, byte for byte: the template row's bytes copied with
    every code byte replaced by its value -> the ENTRY NAV hands nv_popen
    (title, fields, 0, paragraph, then the options as they are: 0 for a
    scan's none). Asserts 17.12's limits. hail: the station's HAIL
    (TPL_HAIL_ID) in place of its scan."""
    tid = TPL_HAIL_ID if hail else template_for(sy, i)
    src = next(b for k, t, b in template_rows() if t == tid)
    v = sub_values(sy, i, dest, secs, home)
    out = bytearray(src[:2])                    # db pic, picid
    k = 2

    def string(k):                              # a string to its NUL, codes expanded
        while src[k]:
            c = src[k]
            out.extend(v[SUBS[c - 1]].encode() if c <= len(SUBS) else bytes([c]))
            k += 1
        out.append(0)
        return k + 1
    k = string(k)                               # the title
    while src[k]:                               # the fields: the key byte as it is
        out.append(src[k])
        k = string(k + 1)
    out.append(0)
    k = string(k + 1)                           # the paragraph
    out.extend(src[k:])                         # the options, as they are
    e = bytes(out)
    t, f, p = parse_entry(e)
    assert len(t) <= (16 if hail else 8) and len(p) <= 240 and all(len(x) <= 40 for _, x in f), (t, f, p)
    assert len(e) <= 192, len(e)                # NAV's expansion buffer (18.9)
    return e


def parse_entry(e):
    """An entry's bytes -> (title, [(TF key, value)], paragraph)."""
    k = e.index(0, 2)
    title = e[2:k].decode()
    k += 1
    fields = []
    while e[k]:
        z = e.index(0, k + 1)
        fields.append((e[k], e[k + 1:z].decode()))
        k = z + 1
    z = e.index(0, k + 1)
    return title, fields, e[k + 1:z].decode()


def authored(sy, i, hail=False):
    """THE REGULUS BODY's authored entry (REGULUS-SPEC 18.26.3) for POI i of
    a record whose star is the sphere, or None: nv_tfind's choice. A record
    whose POI 0 is form DYSON has its first N.REG_N POIs' scans and hails
    from TEXT rows, keyed by index; a POI with no row is expanded."""
    if i >= N.REG_N or not sy['pois'] or (sy['pois'][0].get('form', 0) & 15) != N.FORM_DYSON:
        return None
    import rrtext               # (rrtext imports rrnav, not this)
    nm = N.REGULUS_BODY['pois'][i]['name']
    for e in rrtext.load():
        if hail and e['type'] == 'comm' and e['name'] == nm + '_HAIL' or \
                not hail and e['type'] == 'scan' and e['name'] == nm:
            return rrtext.entry(e)
    return None


def entry_for(sy, i, dest=None, secs=None, hail=False, home=False):
    """What NAV hands nv_popen for POI i: the authored entry where
    nv_tfind takes one, else the expander's (18.9, 18.26.3)."""
    return authored(sy, i, hail) or expand(sy, i, dest, secs, hail, home)


def hail_text(sy, i):
    """-> (title, paragraph, [option labels]): a generated station's hail,
    expanded; None for a POI that is no station."""
    if sy['pois'][i]['kind'] != N.K_STATION:
        return None
    e = entry_for(sy, i, hail=True)
    t, f, p = parse_entry(e)
    k = e.index(0, e.index(0, 2) + 2) + 1       # past the paragraph's NUL
    labs = []
    while e[k]:
        z = e.index(0, k + 1)
        labs.append(e[k + 1:z].decode())
        k = z + 2
    return t, p, labs


def panel_text(sy, i, dest=None, secs=None):
    """-> (title, [(label, value)], paragraph): the expanded entry, read."""
    labels = {v: k.upper() for k, v in TF.items()}
    labels.update({TF[n]: lab for n, lab in TF_GEN})
    labels[TF['cls']] = 'CLASS'
    t, f, p = parse_entry(entry_for(sy, i, dest, secs))
    return t, [(labels[k], v) for k, v in f], p


# =====================================================================
# THE GALAXY (stage 2): a seeded graph of nodes, each a system's context
# =====================================================================

GALVER = 6              # 2 (REGULUS-SPEC 21): six sectors, a faction each;
#                         3 (21.5, 21.10): no sectors - each node rolls a
#                         PRIMARY and 0..2 SECONDARY factions, its DANGER
#                         TIER round its column, its JUMP FUEL class
#                         4 (27.6): the node's seventh draw (a FUEL NODE,
#                         G-F3), the home a fuel node (G-F1) and THE REPAIR
#                         (G-F2) - NF_JFUEL, NF_JCACHE in the cache's byte 2
#                         5 (27.3.1): a lane's cost a DRAW by its depth, the
#                         hop tree and its length (lane_costs, RRRN_LCOST) -
#                         so the repair's flags move
#                         6 (15.10.4): the class tanks down (a WREN's 3,
#                         rrship.FUEL jtank) - the repair walks RP_TANK 3, so
#                         its flags move again
G_COLS, G_ROWS, G_CELL = 8, 4, 32      # map units: 256 x 128
G_LANE_MAX = 60                         # map units: the longest extra lane
G_EXTRA = 96                            # odds of 256 an extra lane is tried
G_DEG = 4                               # gates in a system, at most
G_MINHOPS = 7
# THE NODE'S ROLL (GALVER 3, REGULUS-SPEC 21.5, 21.10): six draws on the
# node's own stream, Stream(sseed ^ NODE_SALT), always all six, in this
# order: the PRIMARY (1 + range(6): every faction anywhere - the map is too
# small for territories), how many SECONDARIES (NSEC[range(8)]), the first
# (of the five others, in id order), the second (of the four left), the
# TIER's roll (TIER_DELTA[range(16)] on the column: never up in columns 0
# and 1 - home and its neighbours - never down in 6 and 7, Regulus' approach),
# the FUEL roll (0..3: FUEL_CLASS's last term). PROVISIONAL numbers, one table.
NODE_SALT = 0x4641
NSEC = (0, 1, 1, 1, 1, 2, 2, 2)                  # 1/8 none, 1/2 one, 3/8 two
TIER_DELTA = (-2, -1, -1, -1, -1, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2)
TIER_NOUP = 1                   # columns <= this never roll up
TIER_NODOWN = 6                 # columns >= this never roll down
# THE JUMP FUEL CLASS (21.10): (tier >> 1) + FUEL_FAC[primary] + the roll
# - 1, 0..7; a station of the system stocks jump fuel when its draw is under
# FUEL_ODDS[class] (/256; rrship.station_jamt) - a SHORTAGE (four nodes in
# ten have no seller), likelier deeper in, GORSE CO's refiners the
# likeliest, SCALLYWAGS the least. GENVER 7: the floor is what a WREN's
# 3-lane tank needs to cross on the best route (91% of galaxies;
# GENVER 6's 1..144 left 22% - REGULUS-SPEC 21.10)
FUEL_FAC = (0, 1, 2, -2, 0, 1, 0)                # by faction id (rrfac)
FUEL_ODDS = (64, 84, 104, 124, 144, 164, 184, 204)  # of 256, a station (0 is the record's "the tier's")


LANE_T0, LANE_T1 = 218, 328     # a lane's transit, ticks: 6 s and 9 s (36.41 a
#                                 second) - 3 s and 8 s until 18.25 (the owner:
#                                 longer inside, "6-9 seconds")


def lane_secs(length):
    """A lane's transit time from its map length: 6 s at 16 units, 9 s at 64
    (18.25; 3 to 8 s until then)."""
    return max(6, min(9, 6 + (length - 16) * 3 // 48))


def lane_ticks(length):
    """...as ticks (36.41 a second), linear in the length between 16 and 64
    map units: 218 to 328 (18.25; 109 to 291 until then). 2 MULs."""
    return max(LANE_T0, min(LANE_T1, LANE_T0 + ((length - 16) * (LANE_T1 - LANE_T0)) // 48))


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


def galaxy(gseed, stats=None, repair=True):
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
    g['lcost'] = lane_costs(g)          # (GALVER 5, 27.3.1) every lane's cost
    if repair:
        fuel_repair(g)                  # (GALVER 4, 27.6) G-F1, G-F2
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
    # --- 4. each node's roll (GALVER 3): its own stream, after its seed
    names = set()
    for i, nd in enumerate(nodes):
        nd['sseed'] = mix(gseed, i)
        node_roll(nd)
        # the node's name is the system's: its own stream, so the map can
        # name a node without generating its system
        nm = 'REGULUS' if i == reg else make_name(Stream(nd['sseed'] ^ NAME_XOR), names, maxlen=7)
        names.add(nm)
        nd['name'] = nm
    lens = [(a, b, isqrt(d2(a, b))) for a, b in lanes]
    return dict(seed=gseed, nodes=nodes, lanes=lens, home=home, regulus=reg)


def node_roll(nd):
    """THE NODE'S ROLL (GALVER 3): nd['sseed'] and nd['col'] -> its primary
    `faction`, secondaries `sec`, `tier`, fuel roll `froll` and `fuel` class."""
    st = Stream(nd['sseed'] ^ NODE_SALT)
    p = 1 + st.range(6)
    ns = NSEC[st.range(8)]
    others = [f for f in range(1, 7) if f != p]
    s1 = others[st.range(5)]
    others.remove(s1)
    s2 = others[st.range(4)]
    dt = TIER_DELTA[st.range(16)]
    fr = st.range(4)
    c = nd['col']
    if c <= TIER_NOUP:
        dt = min(dt, 0)
    if c >= TIER_NODOWN:
        dt = max(dt, 0)
    nd['faction'] = p
    nd['sec'] = [s1, s2][:ns]
    nd['tier'] = max(0, min(len(TIERS) - 1, c + dt))
    nd['froll'] = fr
    nd['fuel'] = fuel_class(nd['tier'], p, fr)
    # (GALVER 4, REGULUS-SPEC 27.6 G-F3) the seventh draw: a FUEL NODE under
    # JNODE_ODDS[fuel class]; fuel_repair and G-F1 only ever add to it
    nd['jfuel'] = st.chance(JNODE_ODDS[nd['fuel']])
    nd['jcache'] = False


def fuel_class(tier, primary, froll):
    return max(0, min(7, (tier >> 1) + FUEL_FAC[primary] + froll - 1))


# =====================================================================
# JUMP FUEL IN UNITS (REGULUS-SPEC 27, GALVER 4): A LANE'S COST, the node's
# FUEL flags and the REPAIR that guarantees a way. Pure functions of the
# galaxy - regenerated from run_gseed at CONTINUE, so no save byte
# =====================================================================
LCOST_L1, LCOST_L2 = 28, 41     # (27.3) a lane's LENGTH CLASS: under L1 map
#                                 units SHORT (0), under L2 MID (1), else LONG
#                                 (2) - isqrt's bands, so the squared length's
#                                 compares say the same. Until GALVER 5 the
#                                 class WAS the cost (1, 2, 3)
# (27.3.1, GALVER 5, the owner's decision of 2026-12-12) A LANE'S COST is a
# DRAW weighted by its DEPTH - the lanes to REGULUS of its NEARER end (hops
# from REGULUS, breadth first): EARLY at LCOST_D0 or more, MID at LCOST_D1 or
# more, LATE under - by whether it is a lane of THE HOP TREE (each node's
# lane to its LOWEST-INDEXED neighbour one hop nearer REGULUS) or a DETOUR
# (every other lane: a side lane, a loop's), and by its length class. The
# odds are CUMULATIVE PERCENT (c1, c2): the draw r = 0..99 costs 1 under c1, 2
# under c2, else 3. A tree lane's odds are the band's character (early mostly
# 1, mid mostly 2, late mostly 3); a detour's are lower, so a longer way can
# be the cheaper one; a short lane is a little cheaper, a long one dearer
LCOST_D0, LCOST_D1 = 6, 3       # (27.3.1) the depth bands: EARLY, MID, LATE
LCOST_SALT = 0x4C43             # 'LC': the lane's draw, mix(gseed, SALT ^ lo << 5 | hi)
LCOST_ODDS = (
    # THE HOP TREE: (SHORT, MID, LONG) - mid-length odds 50/40/10, 14/58/28, 4/30/66
    ((58, 98), (50, 90), (42, 82)),     # EARLY
    ((22, 80), (14, 72), (6, 64)),      # MID
    ((12, 42), (4, 34), (0, 26)),       # LATE
    # A DETOUR: mid-length 95/5/0, 82/16/2, 50/38/12
    ((100, 100), (95, 100), (87, 92)),  # EARLY
    ((90, 100), (82, 98), (74, 90)),    # MID
    ((58, 96), (50, 88), (42, 80)),     # LATE
)
LCOST_BH = 0                    # (27.3, reserved) + on a black hole's lanes: off
NF_JFUEL, NF_JCACHE = 0x08, 0x80   # (27.6) the node record's byte 2, bits 3 and 7
# G-F3 (27.6): a node off the repaired path is a FUEL NODE under this, by its
# fuel class (21.10) - of 256
JNODE_ODDS = (48, 64, 80, 96, 112, 128, 144, 160)
JSTOCK2 = 96            # (27.5) a fuel node's other stations stock under this
#                         (the system record's byte 15; 0: no station stocks)
RP_TANK = 3             # (27.6 G-F2, 15.10.4) the least tank - a WREN's, rrship
#                         JTANK[WREN] (its selfcheck) - the walk holds (4 until GALVER 6)


def lane_class(L):
    """(27.3.1) A lane's LENGTH CLASS from its map length L (lane_len): 0
    under LCOST_L1, 1 under LCOST_L2, else 2."""
    return 0 if L < LCOST_L1 else 1 if L < LCOST_L2 else 2


def lane_class2(d2):
    """...from the SQUARED length (no isqrt): the same bands."""
    return 0 if d2 < LCOST_L1 * LCOST_L1 else 1 if d2 < LCOST_L2 * LCOST_L2 else 2


def hop_tree(g):
    """(27.3.1) -> (depth, parent): each node's hops to REGULUS (breadth
    first) and its lane of THE HOP TREE - its LOWEST-INDEXED neighbour one
    hop nearer (REGULUS none)."""
    d = hops(g, g['regulus'])
    par = {i: min(j for j in nd['nb'] if d[j] == d[i] - 1)
           for i, nd in enumerate(g['nodes']) if i != g['regulus']}
    return d, par


def lane_draw(gseed, a, b):
    """(27.3.1) The lane a-b's draw, 0..99: mix(gseed, LCOST_SALT ^ (lo << 5
    | hi))'s high byte x 100 >> 8 (one MUL more)."""
    lo, hi = min(a, b), max(a, b)
    return ((mix(gseed, LCOST_SALT ^ (lo << 5 | hi)) >> 8) * 100) >> 8


def lane_odds(g, a, b, tree=None):
    """(27.3.1) The lane a-b's odds row: -> (c1, c2, band, detour, class)."""
    d, par = tree or hop_tree(g)
    dm = min(d[a], d[b])
    band = 0 if dm >= LCOST_D0 else 1 if dm >= LCOST_D1 else 2
    det = not (par.get(a) == b or par.get(b) == a)
    lc = lane_class(lane_len(g, a, b))
    c1, c2 = LCOST_ODDS[3 * det + band][lc]
    return c1, c2, band, det, lc


def lane_costs(g):
    """(27.3.1) EVERY LANE'S COST -> {(a, b): 1..3}, both ways: the draw
    against the lane's odds row (lane_odds) - a pure function of the galaxy
    (the seed, the nodes, the lanes), no save byte. NAV's g_lcost writes it
    as RRRN_LCOST (lcost_bytes) at NEW RUN and CONTINUE."""
    tree = hop_tree(g)
    out = {}
    for a, b, L in g['lanes']:
        c1, c2 = lane_odds(g, a, b, tree)[:2]
        r = lane_draw(g['seed'], a, b)
        c = 1 if r < c1 else 2 if r < c2 else 3
        out[(a, b)] = out[(b, a)] = c
    return out


def lcost_bytes(g):
    """(27.3.1) RRRN_LCOST: a byte a node, its lane slot k's cost in bits
    2k..2k+1 (0: no lane), 32 bytes."""
    lc = g['lcost'] if 'lcost' in g else lane_costs(g)
    b = bytearray(32)
    for i, nd in enumerate(g['nodes']):
        for k, j in enumerate(nd['nb']):
            b[i] |= lc[(i, j)] << (2 * k)
    return bytes(b)


def cost_ab(g, a, b):
    """The lane a-b's jump fuel (27.3.1: lane_costs, kept in g['lcost'])."""
    if 'lcost' not in g:
        g['lcost'] = lane_costs(g)
    return g['lcost'][(a, b)]


def cmin(g, n):
    """(27.7 (F)) the least lane cost of node n's lanes."""
    return min(cost_ab(g, n, j) for j in g['nodes'][n]['nb'])


def node_give(g, n):
    """(27.6) node n's GUARANTEED jump fuel: a fuel node's first station 1
    (the home's jhome), a guaranteed cache jcache."""
    import rrship as SH_
    nd = g['nodes'][n]
    u = (SH_.FUEL['jhome'] if n == g['home'] else SH_.FUEL['jamt_lo']) if nd['jfuel'] else 0
    return u + (SH_.FUEL['jcache'] if nd['jcache'] else 0)


def fuel_keys(g, a=None):
    """(27.6) The fuel-cheapest search from node a (home): {node: cost x 32 +
    lanes} - the least cost, ties by fewer lanes (a word: cost x 32 + lanes,
    lanes <= 31). Relaxed to a fixed point (the guest's: at most 32 passes
    over the lanes, no queue)."""
    a = g['home'] if a is None else a
    key = {a: 0}
    ch = True
    while ch:
        ch = False
        for i, nd in enumerate(g['nodes']):
            if i not in key:
                continue
            for j in nd['nb']:
                k = key[i] + 32 * cost_ab(g, i, j) + 1
                if j not in key or k < key[j]:
                    key[j] = k
                    ch = True
    return key


def fuel_path(g, a=None, b=None):
    """(27.6) THE FUEL-CHEAPEST PATH a (home) -> b (REGULUS): the nodes, a
    first. Each node's predecessor is the LOWEST-INDEXED neighbour on a
    cheapest way (key[u] + cost x 32 + 1 == key[v])."""
    a = g['home'] if a is None else a
    b = g['regulus'] if b is None else b
    key = fuel_keys(g, a)
    path = [b]
    while path[-1] != a:
        v = path[-1]
        path.append(min(u for u in g['nodes'][v]['nb'] if u in key
                        and key[u] + 32 * cost_ab(g, u, v) + 1 == key[v]))
    return path[::-1]


def route_cost(g, a, b):
    """(27.4) the fuel-cheapest way's (units, lanes) from a to b."""
    k = fuel_keys(g, a)[b]
    return k >> 5, k & 31


def fuel_walk(g, path=None, tank=RP_TANK):
    """(27.6 G-F2, 27.8) the path walked by a ship of `tank` starting EMPTY,
    taking every GUARANTEED unit (node_give) at each node it passes -> the
    first node it is short of its next lane at, or None (never short)."""
    path = fuel_path(g) if path is None else path
    t = 0
    for u, v in zip(path, path[1:]):
        t = min(tank, t + node_give(g, u))
        c = cost_ab(g, u, v)
        if t < c:
            return u
        t -= c
    return None


def fuel_repair(g):
    """THE REPAIR (27.6), by construction: G-F1 (the home a fuel node), then
    the fuel-cheapest path home -> REGULUS walked with a WREN's tank from
    empty counting only guaranteed units; short by k before a lane, k = 1
    flags the node NF_JFUEL (if it is not one), else NF_JFUEL and NF_JCACHE.
    One pass; flags only go up. -> g (the nodes' 'jfuel' / 'jcache' set)."""
    g['nodes'][g['home']]['jfuel'] = True
    path = fuel_path(g)
    t = 0
    for u, v in zip(path, path[1:]):
        c = cost_ab(g, u, v)
        nd = g['nodes'][u]
        tt = min(RP_TANK, t + node_give(g, u))
        if tt < c:
            if c - tt == 1 and not nd['jfuel']:
                nd['jfuel'] = True
            else:
                nd['jfuel'] = nd['jcache'] = True
            tt = min(RP_TANK, t + node_give(g, u))
            assert tt >= c
        t = tt - c
    return g


def node_flags(nd):
    """The node record's byte 2 fuel bits (NF_JFUEL, NF_JCACHE)."""
    return (NF_JFUEL if nd.get('jfuel') else 0) | (NF_JCACHE if nd.get('jcache') else 0)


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
    return context(nd['sseed'], tier=nd['tier'], faction=nd['faction'], name=nd['name'], gates=gates,
                   sec=nd['sec'], fuel=JSTOCK2 if nd['jfuel'] else 0, regulus=i == g['regulus'])


def fanned(gates):
    """18.4.1 step 10's fan, as `attempt` applies it: [(bearing, name)] sorted
    and spread GATE_SEP apart -> {name: the bearing the gate is placed at}."""
    gl = sorted(gates)
    for k in range(1, len(gl)):
        if gl[k][0] - gl[k - 1][0] < GATE_SEP:
            gl[k] = (gl[k - 1][0] + GATE_SEP, gl[k][1])
    if len(gl) > 1 and (gl[0][0] + 1024 - gl[-1][0]) < GATE_SEP:
        gl[0] = ((gl[-1][0] + GATE_SEP) & 1023, gl[0][1])
    return {n: b & 1023 for b, n in gl}


GATE_AIM = 8            # 1/1024 turn: a gate's place off the bearing it is
#                         placed at - its jitter (+-4) and polar's rounding


def gate_placement(g, i, sy=None):
    """G-S7: node i's gates in its generated system against the galaxy map.
    -> [(gate name, far node, lane bearing, placed bearing, the gate's
    bearing from the sun, off)] - each gate named for the neighbour its lane
    leads to, placed at that lane's map bearing (or fanned), `off` its place
    off that bearing (|off| <= GATE_AIM, `check_placement`)."""
    ctx = node_context(g, i)
    sy = sy or generate(ctx)
    place = fanned(ctx['gates'])
    out = []
    nd = g['nodes'][i]
    for p in sy['pois']:
        if p['kind'] != N.K_GATE:
            continue
        j = gate_node(g, i, p['name'])
        o = g['nodes'][j]
        b = atan2_10(o['x'] - nd['x'], nd['y'] - o['y'])
        a = atan2_10(p['x'], p['y'])
        out.append((p['name'], j, b, place[p['name']], a, ((a - place[p['name']] + 512) & 1023) - 512))
    return out


def check_placement(g):
    """'' or why G-S7 fails for some node of galaxy g: a gate per lane, each
    named for its far node and placed within GATE_AIM of its lane's bearing
    (fanned only where two lanes are under GATE_SEP apart)."""
    for i, nd in enumerate(g['nodes']):
        pl = gate_placement(g, i)
        if sorted(r[1] for r in pl) != sorted(nd['nb']):
            return 'node %d: gates lead to %r, lanes to %r' % (i, [r[1] for r in pl], nd['nb'])
        for name, j, b, at, a, off in pl:
            if abs(off) > GATE_AIM:
                return 'node %d %s: placed %d off its bearing %d' % (i, name, off, at)
            if at != b:                 # fanned: only beside another lane
                near = [k for k in nd['nb'] if k != j and abs(((b - atan2_10(
                    g['nodes'][k]['x'] - nd['x'], nd['y'] - g['nodes'][k]['y']) + 512) & 1023) - 512)
                    < GATE_SEP]
                if not near:
                    return 'node %d %s: moved from its bearing %d to %d, no lane near it' % (
                        i, name, b, at)
    return ''


def galaxy_bytes(g):
    """The galaxy cache in the RUN block: 8 bytes a node (x, y, tier | the
    second secondary << 4 | the FUEL flags NF_JFUEL, NF_JCACHE (GALVER 4,
    27.6), the primary | the first secondary << 3 | the fuel
    roll << 6 (GALVER 3), 4 neighbours, 0xFF none) and the names, 8 each."""
    b = bytearray()
    for nd in g['nodes']:
        nb = nd['nb'] + [0xFF] * (4 - len(nd['nb']))
        sc = nd['sec'] + [0, 0]
        b += bytes([nd['x'], nd['y'], nd['tier'] | sc[1] << 4 | node_flags(nd),
                    nd['faction'] | sc[0] << 3 | nd['froll'] << 6] + nb)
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
    ('run_flags', 2, 'RUNF_*: alive, at Regulus, autosave owed; the HIGH BYTE the station POI + 1 the run is DOCKED at (RR_ABI 72)'),
    ('run_clock', 4, 'ticks flown this run, 32 bits'),
    ('run_kills', 2, 'kills this run'),
    ('run_jumps', 2, 'lanes crossed'),
    ('run_visited', 4, 'a bit a node (32 nodes at most)'),
    ('run_gal', 4, "the galaxy's head (G4): db nodes, home, Regulus, attempts - regenerated "
                   "(was a known-nodes mask: the fog derives the scanned set, 18.12)"),
    ('run_ship', 16, 'the SHIP RECORD (18.22, ship_record): set, class, hull, shield, energy, rounds by mount, flares'),
    ('run_loot', 64, 'salvage and cargo slots (Phase 4 fills)'),
    ('run_hooks', 32, 'reserved: factions, missions, meta (Phases 4-6)'),
    ('run_nodes', 8 * 32, 'the galaxy cache: 8 bytes a node'),
    ('run_names', 8 * 32, 'the nodes\' names'),
    ('run_lane', 16, 'the lane in flight: from, to, ticks, tick, event seed'),
    ('run_stage', 512, 'the next system\'s record, generated during the lane'),
    ('run_work', 512, 'the galaxy generator\'s scratch, at NEW RUN and CONTINUE only (G4)'),
]
# THE RUN BLOCK v3 (REGULUS-SPEC 19.6, Phase 4a): the saved part grows 138
# -> 228 bytes - the ship record 32 (rrship.SHIP3_*), the credits, the
# background, the arrival's step, the HOLD (30 cells of db item, db count),
# the perks - and everything after it moves up 90; RRST_DSTAT (the derived
# stat block, unsaved) follows run_work. Live on the guest from Waves H1/H4
# (RUN_V = 3, with rrabi.inc's RRRN_* and the slot file); until then RUN_V 2
# is today's block and every function here reads it.
RUN_LAYOUT_V3 = RUN_LAYOUT[:12] + [
    ('run_ship', 40, 'the SHIP RECORD v4 (rrship.SHIP4, RR_ABI 53): set, class, hull, shield, energy, '
                     'racks, flares, routing, six parts, breaches, jump fuel, the breached cells, two '
                     'utilities, eight upgrades, two reserves, subspace fuel'),
    ('run_credits', 4, 'the run\'s bank, credits (lost with the run)'),
    ('run_bg', 1, 'the background (rrship.BACKGROUNDS)'),
    ('run_intro', 1, 'the arrival: 0 done, 1 the tutorial due, 2 the story due'),
    ('run_hold', 64, 'the HOLD: 32 cells x (db item, db count), cell row x 8 + col'),
    ('run_perks', 4, 'REGULUS-SPEC 15.10.2: the PERK FLAGS (a word, bit k perk k picked), META\'s upgrade flags (store[1]) copied, the jump tank\'s run level (0..4)'),
    ('run_loot', 64, 'loot records: 16 x (db node, db item, db count, db flags) - a pod\'s contents'),
    ('run_stns', 72, 'THE STATIONS\' RUN RECORDS (19.18.10; 36 since RR_ABI 104, 12 before): 36 x (db '
                     'flags | node, db poi << 4 | jump-fuel lanes sold) - rrship.stnrec_get, stnrec_put'),
    ('run_tflags', 2, 'THE TALK FLAGS (RR_ABI 85, REGULUS-SPEC 20.5): a bit a flag, a talk\'s set/clear'),
    ('run_civf', 1, 'THE CIVIL FACT (RR_ABI 116, REGULUS-SPEC 22.15.4): bit f - 1 the player damaged a '
                    'civil ship of faction f - rrsite.provoked; only rises'),
    ('run_pmeet', 1, 'THE PILOTS MET this run (RR_ABI 154, REGULUS-SPEC 23.18): a bit a card '
                     '(rrship.PILOTS) - a talk\'s `unlock`; META\'s bg_unlocked takes it at the run\'s end'),
    ('run_pknown', 1, 'THE PILOTS KNOWN when the run began (RR_ABI 155, 23.18, 25.4): META\'s bg_unlocked '
                      'cards ROTATED right two (bits 6, 7, 0: rrship.run_known) - THE ROLL leaves their MEETING sets out (rrenc.roll_sets)'),
    ('run_pguar', 1, 'THE GUARANTEED MEETING (RR_ABI 195, REGULUS-SPEC 23.18.7): 0 none; 1..31 PENDING, '
                     'the lanes from REGULUS of the system it waits for (pg_roll at NEW RUN); 80h | node '
                     'used there (rrenc.pg_lane, NAV\'s ne_pg), C0h | node by the board\'s arm'),
    ('run_pgsel', 1, 'THE GUARANTEED MEETING\'s choice (RR_ABI 196, 23.18.7 AMENDED): the pilot\'s card | '
                     'the POI << 3 (an encounter\'s place, or a mission\'s station) - rrenc.pg_lane'),
    ('run_hooks', 1, 'reserved (17.12.1.4\'s visit marks 279-281 until RR_ABI 130, run_vmap; the '
                     'meetings 279-280 since RR_ABI 154; the board taken 281-282 RR_ABI 177-178; '
                     '281 run_pguar since RR_ABI 195, 282 run_pgsel since 196)'),
    ('run_armoury', 40, 'the ARMOURY (RR_ABI 53, 88: REGULUS-SPEC 12.7.5, 19.18.11): 8 x (db weapon or part id, '
                        'db db its upgrades, dw its ROUNDS) - an instance in the hold, items 240..247'),
    ('run_place', 8, 'WHERE IN THE SYSTEM (RR_ABI 104, REGULUS-SPEC 18.22.1): db NAV\'s HERE (0FFh open '
                     'space), db 0, dw x 3 its P - written by every save, CONTINUE resumes there'),
    ('run_pods', 30, 'THE SYSTEM\'S PODS (RR_ABI 104, REGULUS-SPEC 19.10.5): 6 x (db tloot (0 free), '
                     'db POI | PODF_IN, db tsrc, dw tseed) - rrship.pods_sync; cleared by a lane'),
    ('run_facts', 48, 'THE FACTS of the systems seen (RR_ABI 110, REGULUS-SPEC 21.14): 32 x db SUPPLY '
                      '(stations, jump fuel, services) then 16 x db two HAZARD nibbles - rrship.node_facts, '
                      'facts_get, facts_put; NAV stamps them'),
    ('run_sites', 80, 'THE SITES (RR_ABI 114, REGULUS-SPEC 22.4): 32 x db the generated sites\' states '
                      '(2 bits a site), then 8 x (db node, db kind | state << 6, db faction, db payload, '
                      'dw seed) the run-time sites - tools/rrsite.py'),
    ('run_intel', 32, 'INTEL (RR_ABI 113, REGULUS-SPEC 21.15): a byte a node - IN_STATS 1, IN_PRICES 2, '
                      'IN_SITES 4, IN_PEND 80h (NAV owes its generation)'),
    ('run_mkey', 64, 'THE MARKET KEYS (21.15.4): a dw a node - its stations\' POIs (three nibbles), '
                     'the YARD bits 12-14, VALID 8000h - rrship.market_key; NAV stamps them with the facts'),
    ('run_vmap', 64, 'WHERE YOU HAVE BEEN (RR_ABI 130, REGULUS-SPEC 17.12.1.4): a dw a node, bit i POI i '
                     'was HERE this run - rrnav.visit_tick, rrsite.visited, map_mark; kept a run'),
    ('run_msn', 80, 'MISSIONS (RR_ABI 138, REGULUS-SPEC 24.3): the LOG (7 x 10), STANDING (6), the '
                    'flags, the DONE count, 2 spare - tools/rrmsn.py'),
    ('run_talkx', 4, 'THE TALKS\' LASTING COSTS (RR_ABI 149, REGULUS-SPEC 20.16): db the flags - the '
                      'TRACKER (1), the JAMMED slots (4, 8), the DEBT\'s creditor << 4 - db 0, dw the DEBT '
                      '- rrtalk.talkx_*'),
    ('run_trade', 64, 'THE TRADE RECORDS (RR_ABI 167, REGULUS-SPEC 28.5): 16 x (db TRF_LIVE | node, db '
                      'poi << 4 | the good\'s index in MKT_GOODS, db net signed, db the run_jumps stamp) - '
                      'rrship.trade_get / trade_put'),
    ('run_mkind', 32, 'THE STATIONS\' KINDS (RR_ABI 167, REGULUS-SPEC 28.6): a byte a node, the market '
                      'key\'s three stations\' 2-bit kinds - NAV stamps it with the key'),
    ('run_mnear', 32, 'THE STATIONS BESIDE A SETTLEMENT (RR_ABI 179, REGULUS-SPEC 28.17.5): a byte a node, '
                      'bit k the market key\'s station k orbits a settled planet - NAV stamps it with the key '
                      '(rrship.market_near); bits 3-5 (RR_ABI 181, 28.18.4) that planet is a WORLD'),
    ('run_bmask', 18, 'THE BOARDS\' TAKEN ROWS (RR_ABI 180, REGULUS-SPEC 24.9.1, 19.18.10): a nibble a '
                      'station run record (record k: byte k >> 1, low nibble k even), bit r its board\'s '
                      'draw row r taken this run - rotated with the records (rrship.stnrec_put\'s masks)'),
    ('run_mplan', 32, 'THE SETTLED PLANETS\' GOODS (RR_ABI 181, REGULUS-SPEC 28.18.4): a byte a node, bit j '
                      'a settled planet makes rrship.PLANET_GOODS[j] (raw) - NAV stamps it with the key '
                      '(rrship.market_plan)'),
] + RUN_LAYOUT[15:] + [
    ('run_dstat', 48, 'RRST_DSTAT: the derived stat block (48 since RR_SIMVER 25) (rrship.derive), unsaved scratch'),
    ('run_sdig', 64, 'THE SITES\' DIGEST (RR_ABI 115, REGULUS-SPEC 22.14): a dw a node, its generated sites\' '
                     'kinds (site k in bits 4k..4k+3) - rrsite.digest; NAV writes it at NEW RUN and CONTINUE, '
                     'unsaved'),
    ('run_lcost', 32, 'THE LANES\' JUMP FUEL (RR_ABI 175, REGULUS-SPEC 27.3.1): a byte a node, its lane '
                      'slot k\'s cost in bits 2k..2k+1 - lcost_bytes; NAV\'s g_lcost writes it at NEW RUN '
                      'and CONTINUE, unsaved'),
]
RUN_V = 3                       # 3: RUN_LAYOUT_V3, the guest's since Wave H1 (RR_ABI 40);
                                # 2: the G7 block, kept for the selfcheck's history
RUN_MAX = 0x10000 - 6464 - 2048  # RR_ABI 53: STATE is DERIVED (REGULUS-SPEC 2.1) - the block may
                                # grow to STATE's 64KB less RRST_RUN and FLT's scratch (9216 - 5440
                                # until RR_ABI 45, when RRST_PRIV was fixed)
RUN_SAVED = 'run_nodes'         # the save file holds the block up to this field (the cache regenerates)
RUN_KEPT = 'run_lane'           # NEW RUN writes the block up to here; the rest is scratch
RUNF_ALIVE = 1                  # run_flags: the run is on
RUNF_REGULUS = 2                # ...it reached REGULUS (G7)
RUNF_SAVE = 4                   # ...a save is owed: NEW RUN's slot is written by the run's FIRST
                                # save, the launch's (RR_ABI 104, REGULUS-SPEC 18.22.1)
RUNF_FRESH = 32                 # ...NEW RUN's set-up is owed (SHL's first frame: the pilot, the
                                # bank, the cargo, the docked start; RR_ABI 104)
RUNF_NEW = RUNF_SAVE | RUNF_FRESH   # NEW RUN's two, never in a record (CONTINUE clears them)


def run_layout(v=None):
    out, at = [], 0
    for name, n, why in (RUN_LAYOUT if (v or RUN_V) == 2 else RUN_LAYOUT_V3):
        out.append((name, at, n, why))
        at += n
    return out, at


def run_at(field, v=None):
    """A RUN field's offset in the block (RRST_RUN + this), in layout v
    (default RUN_V)."""
    return next(at for name, at, n, why in run_layout(v)[0] if name == field)


def use_run(v):
    """Select the RUN block's layout: 2 (today's, the guest's until H1/H4)
    or 3 (REGULUS-SPEC 19.6). -> the previous one."""
    global RUN_V
    assert v in (2, 3), v
    old, RUN_V = RUN_V, v
    return old


# (REGULUS-SPEC 23.18.7, the owner 2026-12-18) THE GUARANTEED MEETING: at NEW
# RUN the run rolls D, the lanes from REGULUS (hops over the lanes) of the
# system where a still-locked pilot WILL be met - at least PG_IN lanes into
# the run (a lane moves the distance by one at most, so a system D lanes
# from REGULUS is PG_IN lanes from home at the soonest) and at most the
# system before REGULUS (D >= 1). The first system ENTERED by a lane at that
# distance takes it (rrenc.pg_lane), whichever route led there.
PG_SALT = 0x5A71        # the roll's word: mix(gseed, PG_SALT)'s high byte
PG_IN = 3               # lanes into the run at the soonest
PG_USED = 0x80          # run_pguar: 80h | node used there (an encounter at run_pgsel's POI),
PG_BOARD = 0x40         # C0h | node a mission on run_pgsel's station's board
PG_NODE = 0x1F


def pg_span(dhome):
    """(23.18.7) the D a run may roll with home `dhome` lanes from REGULUS:
    1 .. dhome - PG_IN; a galaxy too small for PG_IN lanes rolls D = 1 (the
    system before REGULUS) - G_MINHOPS (7) makes that none today"""
    return max(1, dhome - PG_IN)


def pg_roll(gseed, g):
    """(23.18.7) NEW RUN's D: 1 + (hi(mix(gseed, PG_SALT)) x span) >> 8, the
    span pg_span(the home's lanes from REGULUS) - rg_newrun's"""
    return 1 + (((mix(gseed, PG_SALT) >> 8) * pg_span(hops(g, g['regulus'])[g['home']])) >> 8)


def new_run(gseed, known=0):
    """NEW RUN (REGULUS-SPEC 18.17): -> (galaxy, the RUN block's bytes up to
    RUN_KEPT as NAV leaves them, the home system's record). The block: 'RN',
    GALVER, GENVER, the seed, at home having come from nowhere (0FFh), alive,
    the clock, kills and lanes 0, home visited, the galaxy's head, the ship,
    loot and hooks zero, then the cache - galaxy_bytes' node records at
    run_nodes and its names at run_names, each padded with zeros to 32 nodes.
    `known` (RR_ABI 154, 23.18): the pilots' cards met before the run, its
    run_pknown (rg_newrun's copy of STATE's RRST_NMET)."""
    g = galaxy(gseed)
    n = len(g['nodes'])
    b = bytearray(run_at(RUN_KEPT))
    struct.pack_into('<2sBBHBBHIHHI', b, 0, b'RN', GALVER, GENVER, gseed & 0xFFFF, g['home'], 0xFF,
                     RUNF_ALIVE | RUNF_NEW, 0, 0, 0, 1 << g['home'])
    b[run_at('run_gal'):run_at('run_gal') + 4] = bytes([n, g['home'], g['regulus'], g['tries']])
    if RUN_V == 3:
        b[run_at('run_pknown')] = known & 0xFF
        b[run_at('run_pguar')] = pg_roll(gseed, g)     # (23.18.7) THE GUARANTEED MEETING
    cb = galaxy_bytes(g)
    b[run_at('run_nodes'):run_at('run_nodes') + 8 * n] = cb[:8 * n]
    b[run_at('run_names'):run_at('run_names') + 8 * n] = cb[8 * n:]
    rec = system_bytes(generate(node_context(g, g['home'])))
    if RUN_V == 3:                  # (RR_ABI 110, 21.14) the home's FACTS
        import rrship as SH_
        fa = run_at('run_facts')
        b[fa:fa + SH_.FACTS_BYTES] = SH_.facts_put(b[fa:fa + SH_.FACTS_BYTES], g['home'],
                                                   SH_.node_facts(rec, bytes(SH_.STNREC_BYTES),
                                                                  g['home'], True))
        mk = run_at('run_mkey') + 2 * g['home']     # (RR_ABI 113, 21.15.4) its KEY
        struct.pack_into('<H', b, mk, SH_.market_key(rec))
        b[run_at('run_mkind') + g['home']] = SH_.market_kinds(rec)     # (RR_ABI 167, 28.6)
        b[run_at('run_mnear') + g['home']] = SH_.market_near(rec)      # (RR_ABI 179, 28.17.5)
        b[run_at('run_mplan') + g['home']] = SH_.market_plan(rec)      # (RR_ABI 181, 28.18.4)
        rec, b, _anc = site_enter(b, rec, g['home'])     # (RR_ABI 114, 22.9) the home's SITES
    return g, bytes(b), rec


def site_enter(blk, rec, node):
    """(REGULUS-SPEC 22.9) a system ENTERED: its loud sites known, its known
    sites appended to the record -> (record, block, anchors)."""
    import rrsite
    rec, blk2, anc = rrsite.enter(blk, rec, node)
    return rec, bytearray(blk2), anc


# =====================================================================
# THE SAVE: SYSTEM\APPDATA\REGULUSn.SAV, ONE FILE A SLOT (REGULUS-SPEC
# 19.7.4). The FILES are tools/rrship.py's (slot_bytes, load_save - a folder
# {n: bytes} - run_end); REGULUS.RUN (18.22's one record) is read by no one since
# H1 - nothing is shipped, so no reader is kept. What stays here is the RUN
# block's half: the award, CONTINUE, the ship record, RESULT's lines.
# =====================================================================

META_SYS = 50                   # CROWNS a system visited (the home system counts; 10 until
                                # the CROWNS balance pass 1, REGULUS-SPEC 18.22)
META_JUMP = 30                  # ...a lane crossed (5)
META_KILL = 8                   # ...a kill (3)
META_WIN = 500                  # ...reaching REGULUS (100)
META_EFX = 120                  # (19.7.1, the owner 2026-12-12) REGULUS reached with the
                                # background's EFFECTS still in the hold: the award x 120/100
RS_LIVE = 1                     # a record's state LIVE (rrship.SS_LIVE)


def efx_bonus(blk):
    """(19.7.1, the owner 2026-12-12) The EFFECTS bonus is owed: the run
    reached REGULUS (run_flags' RUNF_REGULUS, the won run) and a hold cell
    still holds the background's EFFECTS (rrship.I_EFFECTS, any cell: a
    breach empties the cell it takes). A layout with no hold: never."""
    import rrship as R
    flags, = struct.unpack_from('<H', blk, run_at('run_flags'))
    if not flags & RUNF_REGULUS or not any(f == 'run_hold' for f, _, _, _ in run_layout()[0]):
        return False
    h = run_at('run_hold')
    return any(blk[h + 2 * k] == R.I_EFFECTS for k in range(32))


def award_pcts(blk):
    """(19.7.1, 15.10.3-15.10.4) the award's two factors /100 off the run's
    run_perks: the EFFECTS' (META_EFX, KEEPSAKE's rrship.EFX_KEEP when the
    perk is picked) and MEMORIAL FUND's (100, + MEM_PCT by the upgrade
    flags' copy: II over I) -> (efx, mem)"""
    import rrship as R
    if not any(f == 'run_perks' for f, _, _, _ in run_layout()[0]):
        return META_EFX, 100
    o = run_at('run_perks')
    efx = R.EFX_KEEP if (blk[o] | blk[o + 1] << 8) >> R.PK_KEEP & 1 else META_EFX
    u = blk[o + 2]
    mem = 100 + (R.MEM_PCT[1] if u & R.UPF_MEM2 else R.MEM_PCT[0] if u & R.UPF_MEM1 else 0)
    return efx, mem


def meta_award(blk):
    """The CROWNS a run's end pays (18.22): its block's visited systems,
    lanes and kills, and REGULUS - x the EFFECTS' factor/100 (award_pcts:
    META_EFX, KEEPSAKE's), rounded down, when the EFFECTS came too
    (efx_bonus); then x MEMORIAL FUND's/100 (15.10.4: any ending), rounded
    down; saturating at a word after each step."""
    flags, = struct.unpack_from('<H', blk, run_at('run_flags'))
    kills, jumps, vis = struct.unpack_from('<HHI', blk, run_at('run_kills'))
    a = META_SYS * bin(vis).count('1') + META_JUMP * jumps + META_KILL * kills
    efx, mem = award_pcts(blk)
    if flags & RUNF_REGULUS:
        a += META_WIN
        if a <= 0xFFFF and efx_bonus(blk):
            a = a * efx // 100
    if a <= 0xFFFF:
        a = a * mem // 100
    return min(a, 0xFFFF)


def save_slot(data, n, blk, meta):
    """RRRQ_SAVE (and END, NEW) on slot n: the file's bytes with slot n
    written from a v3 RUN block (its state from run_flags, its name the
    node's) and the slot's META. `data` the folder {n: bytes} as it was
    (None: none yet) -> the folder with slot n's file written."""
    import rrship as R
    flags, = struct.unpack_from('<H', blk, run_at('run_flags', 3))
    state = (R.SS_LIVE if flags & RUNF_ALIVE else R.SS_WON if flags & RUNF_REGULUS else R.SS_KILLED)
    return R.put_slot(data, n, R.slot_bytes(n, state, meta, blk, R.node_name(blk)))


def load_slots(data):
    """The spine's reads (19.7.4): nine (why, record), rrship.load_save of a
    folder {n: bytes}."""
    import rrship as R
    return R.load_save(data)


def continue_block(rec):
    """RRRQ_CONT: the RUN block's first run_nodes bytes from a LIVE record,
    run_gal zeroed (NAV regenerates the cache). None: no run to continue."""
    if rec is None or rec['state'] != RS_LIVE:
        return None
    b = bytearray(rec['run'])
    b[run_at('run_gal'):run_at('run_gal') + 4] = bytes(4)
    return bytes(b)


def continue_run(rec):
    """CONTINUE on the guest's way in (rg_cont): the galaxy regenerated, the
    node held to it, -> (galaxy, the block to RUN_KEPT, the node's record)."""
    g = galaxy(struct.unpack_from('<H', rec['run'], run_at('run_gseed'))[0])
    n = len(g['nodes'])
    b = bytearray(run_at(RUN_KEPT))
    b[:run_at(RUN_SAVED)] = continue_block(rec)
    b[run_at('run_flags')] &= ~RUNF_NEW & 0xFF      # (RR_ABI 104: NEW RUN's two never resume) and
    import rrship                                   # the pods all OUT - none stands yet
    b[:run_at(RUN_SAVED)] = rrship.pods_out(bytes(b[:run_at(RUN_SAVED)]))
    b[run_at('run_gal'):run_at('run_gal') + 4] = bytes([n, g['home'], g['regulus'], g['tries']])
    if b[run_at('run_node')] >= n:
        b[run_at('run_node')] = g['home']
    cb = galaxy_bytes(g)
    b[run_at('run_nodes'):run_at('run_nodes') + 8 * n] = cb[:8 * n]
    b[run_at('run_names'):run_at('run_names') + 8 * n] = cb[8 * n:]
    rec = system_bytes(generate(node_context(g, b[run_at('run_node')])))
    rec, b, _anc = site_enter(b, rec, b[run_at('run_node')])  # (22.9) the sites known
    return g, bytes(b), rec


def run_place(blk):
    """The RUN block's run_place (RR_ABI 104, REGULUS-SPEC 18.22.1): (here, P) as the last
    save wrote it - NAV's HERE (0xFF open space) and its P, three s16."""
    o = run_at('run_place')
    return blk[o], list(struct.unpack_from('<hhh', blk, o + 2))


def put_place(blk, here, P, lane=False):
    """SHL's sh_ship at every save: run_place = (here, 0, P) - but in a LANE
    nothing: NAV wrote the gate the lane was entered at as HERE at its entry
    (rrlane.inc), so a save in the lane resumes at that gate (lane_place)."""
    if lane:
        return bytes(blk)
    b = bytearray(blk)
    struct.pack_into('<BBhhh', b, run_at('run_place'), here & 0xFF, 0, *P)
    return bytes(b)


def lane_place(blk, gate):
    """NAV at a LANE's entry: run_place's HERE the gate it was entered at."""
    b = bytearray(blk)
    b[run_at('run_place')] = gate & 0xFF
    return bytes(b)


def continue_place(blk, sy):
    """WHERE A CONTINUE STARTS (RR_ABI 104; the owner, 2026-12-08: "they should be at
    the same system coords they saved at (though exact position inside the area
    doesn't matter)"): NAV's rg_cont - the saved HERE when it is a POI of the record
    (its own place: rrnav.nav_resume), else open space at the saved P. A HERE past
    the record's POIs (a hostile file) is open space too. -> (here or None, P)"""
    here, P = run_place(blk)
    if here < len(sy['pois']):
        return here, P
    return None, P


# THE SHIP RECORD (run_ship, 18.22; RRSH_* in rrabi.inc): what CONTINUE
# gives back of the ship. SHL writes it from FLT's block at every save;
# FLT applies it when it sets a CONTINUE's flight up. Position, heading and
# speed are not in it (you start at the station).
SHIP_FIELDS = (('phull', '<H', 2), ('pshield', '<H', 4), ('penergy', '<H', 6))
SHIP_AMMO, SHIP_FLARES, SHIP_ROUTE = 8, 10, 11     # (the routing: RRSH_ROUTE, H1)


def ship_record(sim, cls):
    """SHL's sh_ship at every RRSV_RUN: `sim` FLT's block (STATE's first
    bytes, rrsim's layout) and the flight's class (RRSN_PLAYER) -> run_ship's
    16 bytes: db 1, db class, dw hull, shield, energy, db the two mounts'
    rounds, db flares, db the power ROUTING (proute: H1 saves it, 19.6),
    four zeros (the parts, H5's: kept by the guest, which writes only
    these bytes; the selfchecks start from a zeroed block)."""
    b = bytearray(16)
    b[0], b[1] = 1, cls & 0xFF
    for name, fmt, at in SHIP_FIELDS:
        o = S.offs_of(name)
        b[at:at + 2] = sim[o:o + 2]
    o = S.offs_of('pammo')
    b[SHIP_AMMO:SHIP_AMMO + 2] = sim[o:o + 2]
    b[SHIP_FLARES] = sim[S.offs_of('pflare')]
    b[SHIP_ROUTE] = sim[S.offs_of('proute')]
    return bytes(b)


def ship_class(blk, setup_cls):
    """CONTINUE's class (SHL's sh_cont): the record's when it is SET and a
    class there is (rrship's CLASSES, RR_SIMVER 23), else SETUP's YOU row."""
    import rrship
    sh = blk[run_at('run_ship'):run_at('run_ship') + 16]
    if sh[0] == 1 and sh[1] < rrship.CLASS_N:
        return sh[1]
    return setup_cls


def ship_derive(sim, blk, cls):
    """FLT's fl_shipin's first half (RR_ABI 72, REGULUS-SPEC 12.7.13): on a
    CONTINUE's flight whose record is SET and of this class, the FRESH
    block's stat becomes the DERIVED SHIP (rrship.derive_ship: the record's
    weapons, upgrades, parts and the hold's cargo) and the fresh values are
    its maxima - speed half its speed_max, shield, hull, energy, the racks
    and the flares full - as fl_setup makes them from a preset. ship_apply
    then takes the record's values. Anything else: `sim` unchanged."""
    import rrship
    sh = blk[run_at('run_ship'):run_at('run_ship') + 2]
    if sh[0] != 1 or sh[1] != cls:
        return bytes(sim)
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, bytes(sim)[:S.STATE_SIZE])
    b = rrship.derive_ship(rrship.run_ship(blk), rrship.run_cargo(blk),
                           rrship.has_perk(blk, rrship.PK_JINK))    # (15.10.3) JINK
    S.unpack_into(st.pstat, S.STAT, b)
    ps = st.pstat
    st.pspeed = ps.speed_max >> 1
    st.pshield, st.phull, st.penergy = ps.shield_max, ps.hull_max, ps.energy_max
    st.pammo = [ps.w[0].ammo, ps.w[1].ammo]
    st.pflare = ps.flares
    st.putil = rrship.ship_putil(rrship.run_ship(blk))
    out = bytearray(sim)
    out[:S.STATE_SIZE] = S.pack(st)
    return bytes(out)


def ship_apply(sim, blk, cls):
    """FLT's fl_shipin, in fl_setup on a flight whose scenario is a
    CONTINUE (RRSNF_SYS | RUN | CONT): `sim` the FRESH ship's block of class
    `cls`, `blk` the RUN block -> the block with the record applied. Only a
    SET record of this class applies; every value is the LEAST of the
    saved and the fresh ship's (the fresh is the class's maximum: the file
    is hostile, 18.22's fence keeps bytes, not meaning), the hull at least
    1; the ROUTING restored as saved when it is one (under ROUTE_N: H1)."""
    sh = blk[run_at('run_ship'):run_at('run_ship') + 16]
    out = bytearray(sim)
    if sh[0] != 1 or sh[1] != cls:
        return bytes(out)
    for name, fmt, at in SHIP_FIELDS:
        o = S.offs_of(name)
        v = min(struct.unpack_from('<H', sh, at)[0], struct.unpack_from('<H', out, o)[0])
        if name == 'phull' and v == 0:
            v = 1
        struct.pack_into('<H', out, o, v)
    o = S.offs_of('pammo')
    for k in range(2):
        out[o + k] = min(sh[SHIP_AMMO + k], out[o + k])
    o = S.offs_of('pflare')
    out[o] = min(sh[SHIP_FLARES], out[o])
    if sh[SHIP_ROUTE] < S.ROUTE_N:
        out[S.offs_of('proute')] = sh[SHIP_ROUTE]
    return bytes(out)


def result_lines(blk, last, stranded=False, adrift=False):
    """RESULT's two summary lines for a run (18.22): the block, and META's
    last award. The time is the clock at 36.41 ticks a second, as the guest
    divides it (capped at 2166 x 65536 ticks, so the minutes stay a word).
    STRANDED (F1, 18.20.1): the first line says where - NO JUMP FUEL AT
    <node>  JUMPS n (the run's node's name out of run_names). ADRIFT (F2,
    17.8.2): LOST IN SUBSPACE  JUMPS n."""
    seed, = struct.unpack_from('<H', blk, run_at('run_gseed'))
    clock, kills, jumps, vis = struct.unpack_from('<IHHI', blk, run_at('run_clock'))
    if clock >> 16 >= 2166:
        clock = 2166 << 16
    q, r = divmod(clock, 3641)
    sec = q * 100 + r * 100 // 3641
    one = 'GALAXY %04X  SYSTEMS %d  JUMPS %d' % (seed, bin(vis).count('1'), jumps)
    if stranded:
        node = blk[run_at('run_node')]
        at = run_at('run_names') + 8 * node
        one = 'NO JUMP FUEL AT %s  JUMPS %d' % (blk[at:at + 8].split(b'\0')[0].decode('latin-1'), jumps)
    if adrift:
        one = 'LOST IN SUBSPACE  JUMPS %d' % jumps
    two = 'KILLS %d  TIME %d:%02d  CROWNS +%d' % (kills, sec // 60, sec % 60, last)
    if efx_bonus(blk):                  # (19.7.1) the EFFECTS bonus, on the award line
        two += ' +%d%%' % (award_pcts(blk)[0] - 100)    # (15.10.3: KEEPSAKE's)
    return (one, two)


def result_pilots(blk):
    """(REGULUS-SPEC 23.18.8) RESULT's third line for a run: the pilots MET
    this run (run_pmeet) that were not known when it began (run_pknown's
    bits 1-5, the meeting cards; VANCE's bit 0 and the card rotated into
    6, 7 and 0 are not meetings) - `PILOT MET: ODA`, `PILOTS MET: ODA
    MOREL` (at most 39 cells: CGA's 40), '' when none. SHL's sh_rlines,
    sh_rl3; its row at L_RM."""
    import rrship as _S
    new = blk[run_at('run_pmeet')] & ~blk[run_at('run_pknown')] & 0x3E
    names = [_S.PILOTS[c]['name'] for c in range(_S.PILOT_N) if new >> c & 1]
    if not names:
        return ''
    return 'PILOT%s MET: %s' % ('S' if len(names) > 1 else '', ' '.join(names))


# =====================================================================
# WORMSPACE (the lane transit): three options as NAV packets
# =====================================================================

# W1, THE TUNNEL (the owner, 2026-12-06: "The bending tunnel of squares
# looks good. W1. Maybe bend slightly less so they stay more visually
# 'inside' the tunnel"). Every number a tunable:
LANE_SQ = 7             # squares, nearest to farthest (W1b draws 6; RRSNX_MAXMARK
#                         8 is the packet's limit: 7 squares and the glare)
LANE_FAR_HALF = 3       # the farthest square's half-height, rows, at depth LANE_SQ
LANE_BEND = 192         # the bend's amplitude, of 256 of the NESTING LIMIT: at
#                         256 a square may just touch the one before it
LANE_TURN = 3           # the bend's direction turns LANE_TURN/256 of a turn a frame
LANE_INK = T.ink(T.MAT['violet'], 6)
LANE_INK2 = T.ink(T.MAT['beam'], 2)
LANE_OPTIONS = {        # option -> (squares, bend of 256 of the limit; None: W1 as first drawn)
    'W1': (6, None), 'W1b': (6, LANE_BEND), 'W1c': (LANE_SQ, LANE_BEND),
    'W2': (3, None), 'W3': (4, None)}
LANE_PICK = 'W1c'       # the transit G6 builds


def lane_bend_max(ad):
    """The nesting limit (x, y) in pixels: with the axis offset A * f(half),
    f = ((hmax - half) / hmax)^2, consecutive squares h1 > h2 lie at most
    A * 2 (h1 - h2) / hmax apart, and the near one is (h1 - h2) * HWQ / 256
    wider either side: so A <= hmax * HWQ / 512 across and hmax / 2 up."""
    g = T.ADAPTERS[ad]
    hmax = g['h'] // 2 - 2
    hwq = (g['fx16'] << 8) // g['fy16']
    return (hmax * hwq) >> 9, hmax >> 1


def lane_frame(option, ad, k, nframes, dust, seed, old):
    """Frame k of nframes of option 'W1' (tunnel), 'W2' (streaks) or 'W3'
    (both). -> (scene, marks as frame_cost wants them, streak lines, dust,
    seed, old). Every square is a NAVX SQUARE marker; the vanishing point a
    GLARE - the arrival's sun direction (the view's centre), so nothing hops."""
    g = T.ADAPTERS[ad]
    w, h = g['w'], g['h']
    ph = (k * 64 // 2) & 255                    # a square's travel a frame: 1/8 of a slot
    # the bend, turning LANE_TURN/256 of a turn a frame; it straightens over
    # the lane's last quarter, so the glare ends on the nose - where the
    # arrival's sun is drawn (no hop). W1 as first drawn: w/5 across, h/6
    # up; W1b, W1c: LANE_BEND of the nesting limit (lane_bend_max)
    nsq, bend = LANE_OPTIONS[option]
    env = min(256, ((nframes - 1 - k) << 10) // nframes)
    if bend is None:
        ax, ay = w // 5, h // 6
    else:
        lx, ly = lane_bend_max(ad)
        ax, ay = (lx * bend) >> 8, (ly * bend) >> 8
    bx = (((T.sin8((40 + k * LANE_TURN) & 255) * ax) >> 14) * env) >> 8
    by = (((T.cos8((40 + k * LANE_TURN) & 255) * ay) >> 14) * env) >> 8
    marks = []
    hmax = h // 2 - 2
    for s in range(nsq):
        u = ((s + 1) << 8) - ph                  # depth in slots, 8.8
        if u <= 0:
            continue
        half = (LANE_FAR_HALF << 8) * nsq // u if option != 'W2' else (2 << 8) * nsq // u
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


def lane_nested(option, ad, frames=64):
    """Does every square stay INSIDE the one before it (the owner's 'inside
    the tunnel'), and the glare inside the farthest, on every frame of a
    lane of `frames`? Boxes as R3D draws them (rrrender: hw = half * HWQ
    >> 8). -> (frames failing, the least slack seen in pixels)."""
    g = T.ADAPTERS[ad]
    hwq = (g['fx16'] << 8) // g['fy16']
    dust, seed, old = N.scatter(ad, 12), 0xACE1, None
    bad, slack = 0, 1 << 30
    for k in range(frames):
        _, marks, _, dust, seed, old = lane_frame(option, ad, k, frames, dust, seed, old)
        sq = sorted([m for m in marks if m[3] == N.MK_SQUARE], key=lambda m: -m[2])
        gl = [m for m in marks if m[3] == N.MK_GLARE][0]
        ok = True
        for a, b in zip(sq, sq[1:] + [(gl[0], gl[1], 0, 0, 0)]):
            ha, hb = a[2], b[2]
            wa, wb = (ha * hwq) >> 8, (hb * hwq) >> 8
            s = min(wa - wb - abs(a[0] - b[0]), ha - hb - abs(a[1] - b[1]))
            slack = min(slack, s)
            ok = ok and s >= 0
        bad += not ok
    return bad, slack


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


LANE_MOVE = 120         # the lane's dust: RRSC_MOVE (G6)
LANE_NDUST = 12


def lane_bend(g):
    """W1c's bend amplitude (ax, ay), pixels: LANE_BEND of the nesting limit."""
    ad = {'1bpp': 'herc', '2bpp': 'cga', 'planar16': 'planar16'}[g['fmt']]
    lx, ly = lane_bend_max(ad)
    return (lx * LANE_BEND) >> 8, (ly * LANE_BEND) >> 8


def lane_cos(b):
    """cos of b in 1/1024 turn, a whole turn (0..1023), out of rrnav's half
    turn (cos10, nv_cos): folded at 512."""
    return N.cos10(b if b <= 512 else 1024 - b)


def lane_packet(jt, jn, g):
    """THE TUNNEL AS NAV WRITES IT (REGULUS-SPEC 18.20, G6): the marker list
    of the lane's packet at tick jt of jn, in the view g (rrtables.ADAPTERS:
    the guest's geometry by RRG_FMT) -> [[x, y, half, style, ink, tag]]. A
    square travels 1/16 of its slot a tick; its ink by (s + (jt >> 4)) & 1,
    so a square keeps its ink as it comes; the bend's direction turns
    LANE_TURN / 2 of 1/256 turn a tick and straightens over the last
    quarter (env), so the glare ends on the nose. THE MOUTH (18.25): a
    square's identity is s + (jt >> 4) (one is born at the far end every 16
    ticks), and none past (jn >> 4) - 1 is drawn - the last ones born pass
    the ship by the lane's end, so the ship flies out of the tunnel's mouth
    rather than squares ahead vanishing at the arrival. THE ENTRANCE
    (18.25.5), its mirror: none before the (LANE_SQ - 1)th, the farthest
    of the lane's first tick - the tunnel begins as one square at the far
    end and comes toward and past the ship. rrnav.asm nv_flane
    equals it; the dust is R3D's own (12, RRSC_MOVE LANE_MOVE)."""
    w, h = g['w'], g['h']
    hmax = h // 2 - 2
    ax, ay = lane_bend(g)
    ph = (jt * 16) & 255
    a = (40 + ((jt * LANE_TURN) >> 1)) & 255
    env = min(256, ((jn - jt) << 10) // jn)
    bx = (((lane_cos((a * 4 - 256) & 1023) * ax) >> 14) * env) >> 8    # sin
    by = (((lane_cos(a * 4) * ay) >> 14) * env) >> 8
    out = []
    last = jn >> 4                      # (the mouth: no square born after)
    for s in range(LANE_SQ):
        if s + (jt >> 4) >= last or s + (jt >> 4) < LANE_SQ - 1:
            continue                    # (the ENTRANCE: none before the far one)
        u = ((s + 1) << 8) - ph
        half = (LANE_FAR_HALF << 8) * LANE_SQ // u
        if half > hmax or half < 2:
            continue
        far = ((hmax - half) << 8) // hmax
        far = (far * far) >> 8
        ink = LANE_INK if ((s + (jt >> 4)) & 1) == 0 else LANE_INK2
        out.append([w // 2 + ((bx * far) >> 8), h // 2 + ((by * far) >> 8), half, N.MK_SQUARE, ink, 0])
    out.append([w // 2 + bx, h // 2 + by, 1, N.MK_GLARE, N.INK_GLARE, 0])
    return out


def lane_check(lens=(1, 16, 64, 127)):
    """Every tick of a lane of each map length, on every adapter: the squares
    NESTED (each inside the one before, the glare inside the last, the boxes
    as R3D draws them: hw = half * HWQ >> 8), at most 8 markers, every
    coordinate inside a word. -> (ok, [why])"""
    bad = []
    for ad in ('cga', 'herc', 'planar16'):
        g = T.ADAPTERS[ad]
        hwq = (g['fx16'] << 8) // g['fy16']
        least = 1 << 30
        for ln in lens:
            jn = lane_ticks(ln)
            for jt in range(jn + 1):
                mk = lane_packet(jt, jn, g)
                if len(mk) > 8:
                    bad.append('%s lane %d tick %d: %d markers' % (ad, ln, jt, len(mk)))
                sq = [m for m in mk if m[3] == N.MK_SQUARE]
                sq.sort(key=lambda m: -m[2])
                gl = mk[-1]
                for p, q in zip(sq, sq[1:] + [[gl[0], gl[1], 0]]):
                    wa, wb = (p[2] * hwq) >> 8, (q[2] * hwq) >> 8
                    s = min(wa - wb - abs(p[0] - q[0]), p[2] - q[2] - abs(p[1] - q[1]))
                    least = min(least, s)
                    if s < 0:
                        bad.append('%s lane %d tick %d: a square outside the one before' % (ad, ln, jt))
        print('lanecheck %-8s nested on every tick of lanes %r: least slack %d px'
              % (ad, list(lens), least))
    return not bad, bad[:8]


# --- A RUN THROUGH LANES on the host (REGULUS-SPEC 18.20): the reference's
# side of the guest's run - the galaxy, the node the player is in, and at a
# lane the destination's record handed to nav_tick (st.lane_sys) as the
# guest's generator makes it, and as a recording's EVT_SYSREC carries it

def lane_len(g, a, b):
    """The lane's MAP LENGTH between nodes a and b: isqrt of the squared
    distance, at least 1 (the block's llen; G5's map's SECS)."""
    na, nb = g['nodes'][a], g['nodes'][b]
    return max(1, isqrt((na['x'] - nb['x']) ** 2 + (na['y'] - nb['y']) ** 2))


def sysrec_events(rec):
    """The record's bytes -> EVT_SYSREC's parts [(4, bytes)]."""
    out = []
    for k, at in enumerate(range(0, len(rec), 254)):
        out.append((S.EVT_SYSREC, bytes([k]) + rec[at:at + 254]))
    return out


class Run(object):
    """A run on the host: the galaxy, the current node, the current system
    (the dict rrnav flies, replaced IN PLACE at an arrival), the flight's
    state. lane(node) is the door; step(word) a SYSTEM/LANE tick (NAV's,
    then FLT's) -> (word flown, NavEv); events[] the recording's."""

    def __init__(self, gseed, ship='CORSAIR', seed=1, jfuel=None, sfuel=None, level=0):  # (SETUP's default class)
        self.g, self.blk, rec0 = new_run(gseed)          # (22.9) the home with its sites
        self.blk = bytearray(self.blk)
        self.node = self.g['home']
        self.sy = parse_record(rec0)
        self.st = N.new_flight(self.sy, ship, seed)
        import rrship as SH_    # (F1) a run's flight: the tanks COUNT, full
        N.fuel_set(self.st, SH_.CLASS_NAMES.index(ship.upper()), jfuel, sfuel, level=level,
                   home=self.g['home'])
        self.start = S.unpack_start(S.pack_start(self.st))
        self.watch = None               # (27.7) nv_watch's last tick: none yet
        # (REGULUS-SPEC 27.7) STRANDING's facts as NAV's nv_sfacts makes them,
        # off this run's galaxy and block (the record STAMPED: rrship.record_sold)
        self.st.strand = lambda sy, node, here: SH_.strand_facts(
            self.g, self.blk, SH_.record_sold(system_bytes(sy), self.stns(), node), node, here)
        self.sysrec0 = system_bytes(self.sy)
        self.words, self.events = [], {}
        self.lanes = []

    def lane(self, node):
        """THE DOOR, as NAV's tick takes it: in AREA only, to a neighbour of
        the node the player is in (18.23.3) -> True if taken.
        The request (EVT_LANE) is an event before the next tick; the
        destination's record (EVT_SYSREC) one before the ARRIVAL's tick -
        where the guest's NAV puts both in FLT's ring (18.20)."""
        nv = N.NavView(self.st.nav)
        if nv.mode != N.NM_AREA:
            return False
        if node not in self.g['nodes'][self.node]['nb']:     # (18.23.3: a
            return False                # neighbour only - never here itself)
        ln = lane_len(self.g, self.node, node)
        self.rec = system_bytes(generate(node_context(self.g, node)))
        self.rec, self.blk, self.anchors = site_enter(self.blk, self.rec, node)   # (22.9)
        # (RR_SIMVER 66, 27.3.1) the node byte's bits 5-6 the lane's jump fuel
        self.event([(S.EVT_LANE, bytes([node | cost_ab(self.g, self.node, node) << 5, ln]))])
        self.lanes.append((self.node, node, ln, len(self.words)))
        self.dest = node
        return True

    def stns(self):
        """The block's run_stns (rrship.stnrec_*)."""
        import rrship as SH_
        at = SH_.run3_at('run_stns')
        return bytes(self.blk[at:at + SH_.STNREC_BYTES])

    def event(self, ev):
        self.events.setdefault(len(self.words), []).extend(ev)
        for eid, data in ev:
            S.apply_event(self.st, eid, data)

    def step(self, word):
        nv = N.NavView(self.st.nav)
        import rrship as SH_            # (17.12.1.4) si_tick's BEEN-AT mark, at
        vo = SH_.run3_at('run_vmap') + 2 * self.node    # the tick's start
        struct.pack_into('<H', self.blk, vo, N.visit_tick(struct.unpack_from('<H', self.blk, vo)[0],
                                                          nv.here))
        if nv.flags & N.NVF_FUEL:       # (27.7) nv_watch: the node's BEEN-AT word,
            w = (struct.unpack_from('<H', self.blk, vo)[0],     # the credits, the tank
                 struct.unpack_from('<I', self.blk, SH_.run3_at('run_credits'))[0], nv.jfuel)
            if w != self.watch:         # moved - tested again, out of a lane
                self.watch = w
                if nv.mode != N.NM_LANE:
                    N.strand_test(self.st, self.sy, nv, self.node)
        if nv.mode == N.NM_LANE and nv.jt + 1 >= nv.jn:
            # (the arrival's tick) the record as the guest's arrival leaves
            # it: the units sold stamped (record_sold) and STRANDING's facts
            # byte (27.7: the gate arrived at BEEN AT), what F9 writes
            rec = bytearray(SH_.record_sold(self.rec, self.stns(), self.dest))
            sy = parse_record(bytes(rec))
            want = ('>' + self.g['nodes'][self.node]['name'])[:8]
            gate = next(i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_GATE and p['name'] == want)
            if nv.flags & N.NVF_FUEL:
                rec[2] = SH_.strand_facts(self.g, self.blk, bytes(rec), self.dest, gate)
            self.rec = bytes(rec)
            self.event(sysrec_events(self.rec))
        o, ev = N.nav_tick(self.st, self.sy, word)
        S.tick(self.st, o)
        self.words.append(o)
        if ev.event and ev.event[0] == 'lanearrive':
            self.node = self.dest
        return o, ev

    def record(self):
        """-> the .RRC of the whole run (rrsim format 2, the head's record
        the home system's; every lane's request and record as events)."""
        data, _ = N._with_nav(parse_record(self.sysrec0), S.record, self.start, self.words,
                              scenario=0xFF, sysrec=self.sysrec0, events=self.events)
        return data


def run_lanes(gseed=0x2A17, nlanes=3, seed=1, gap=150, quiet=False):
    """A run of `nlanes` lanes on the host: from home, each time the first
    neighbour not yet visited (else the first), `gap` ticks of flight
    between (a turn and some thrust), the run ending `gap` ticks after the
    last arrival. -> Run"""
    r = Run(gseed, seed=seed, level=4)  # (27.5: the CROWNS tank, three lanes' fuel)
    seen = {r.node}
    for k in range(nlanes):
        for t in range(gap):
            r.step(0x0008 if t < 20 else 0x0040 if t < 30 else 0)
        nb = r.g['nodes'][r.node]['nb']
        to = next((j for j in nb if j not in seen), nb[0])
        assert r.lane(to)
        n = 0
        while True:
            o, ev = r.step(0)
            n += 1
            if ev.event and ev.event[0] == 'lanearrive':
                break
            assert n < 400, 'no arrival'
        seen.add(to)
        if not quiet:
            print('lane %d: %s -> %s, length %d, %d ticks; at the gate %s, the sun ahead'
                  % (k + 1, r.g['nodes'][r.lanes[-1][0]]['name'], r.g['nodes'][to]['name'],
                     r.lanes[-1][2], n, r.sy['pois'][N.NavView(r.st.nav).here]['name']))
    for t in range(gap):
        r.step(0)
    return r


def fuel_economy(gseed, cls=0, credits=500, cargo_cr=0, policy='regulus', limited=True):
    """THE FUEL ECONOMY of one galaxy, on the host (F1; the owner's first
    balance question): a ship of class `cls` with `credits` (and cargo it
    could sell for `cargo_cr`) leaves home and flies toward REGULUS by the
    shortest way (policy 'regulus'; 'wander': the first unvisited
    neighbour), every lane its cost_ab (27.3.1). In each system it flies arrival gate
    -> (a station that stocks jump fuel, when the tank is short of full
    and one does) -> the next lane's gate, each leg's subspace cost
    rrship.sub_cost of the line (no detours, no fights, no income: a BOT,
    NOT A PERSON); at a station it buys the jump tank full (at the
    station's price level) and the subspace tank full, as far as the
    credits go - and, `limited` (19.18.10), as far as the station's STOCK
    goes: what it bought is the run's station records (rrship.fsold_add,
    twelve, the oldest dropped), so a station sells out and a system
    whose stations are all sold out strands as one with none. A leg past the subspace tank is taken only to a station
    (the interim guard), else the run is SUB-STUCK. -> dict(lanes, end:
    'regulus' | 'stranded' | 'broke' | 'substuck', spent, systems)"""
    import rrship as SH_
    g = galaxy(gseed)
    at, prev = g['home'], None
    jf, sf = SH_.jtank_of(cls), SH_.stank_of(cls)
    cr = credits + cargo_cr
    lanes, spent, seen = 0, 0, {at}
    dist = hops(g, g['regulus'])
    tbl = bytes(SH_.STNREC_BYTES)
    while True:
        sy = generate(node_context(g, at))
        rec = system_bytes(sy)
        if limited:
            rec = SH_.record_sold(rec, tbl, at)
        pois = sy['pois']
        home = at == g['home']
        if at == g['regulus'] and policy == 'regulus':
            return dict(lanes=lanes, end='regulus', spent=spent, systems=len(seen))
        if lanes >= 200:
            return dict(lanes=lanes, end='200 lanes', spent=spent, systems=len(seen))
        if jf < cmin(g, at) and not SH_.sys_stocks(rec, home):
            return dict(lanes=lanes, end='stranded', spent=spent, systems=len(seen))
        nb = g['nodes'][at]['nb']
        if policy == 'regulus':
            nxt = min(nb, key=lambda j: (dist[j], j))
        else:
            nxt = next((j for j in nb if j not in seen), nb[0])
        gates = {gate_node(g, at, p['name']): i for i, p in enumerate(pois) if p['kind'] == N.K_GATE}
        if prev is None:
            start = next(i for i, p in enumerate(pois) if p['kind'] == N.K_STATION)
        else:
            start = gates[prev]
        out = gates[nxt]
        first = next((k for k, q in enumerate(pois) if q['kind'] == N.K_STATION), None)

        def jleft(i):
            a = SH_.station_jamt(sy['seed'], i, sy.get('tier', 0), pois[i]['model'],
                                 pois[i]['faction'], home and i == first, sy.get('fuel', 0), i == first,
                                 home and i != first)
            return max(0, a - SH_.fsold_get(tbl, at, i)) if limited else (99 if a else 0)
        stocking = [i for i, p in enumerate(pois) if p['kind'] == N.K_STATION and jleft(i)]
        stations = [i for i, p in enumerate(pois) if p['kind'] == N.K_STATION]

        def leg(a, b):
            return SH_.sub_cost(N.stop_point(sy, N.ppos(pois[a]), b)[1])
        here = start
        want_j = jf < SH_.jtank_of(cls)
        stop = None
        if want_j and stocking:
            stop = min(stocking, key=lambda i: leg(here, i))
        elif sf < leg(here, out) and stations:
            stop = min(stations, key=lambda i: leg(here, i))
        if stop is not None and stop != here:
            sf = max(0, sf - leg(here, stop))       # (to a station: always let through)
            here = stop
        if here in stations:
            st = SH_.station_rec(sy['seed'], here, sy.get('tier', 0), pois[here]['model'],
                                 pois[here]['faction'], home and here == stations[0],
                                 fodds=sy.get('fuel', 0), first=here == stations[0],
                                 hother=home and here != stations[0])
            if not st['svc'] & SH_.SVC_JFUEL:
                pj = SH_.price(st, SH_.FUEL['price_j'])
                buy = min(SH_.jtank_of(cls) - jf, cr // pj, jleft(here))
                jf += buy
                cr -= buy * pj
                spent += buy * pj
                if limited and buy:
                    tbl = SH_.fsold_add(tbl, at, here, buy)
            ps = SH_.price(st, SH_.FUEL['price_s'])
            buy = min(SH_.stank_of(cls) - sf, cr // ps)
            sf += buy
            cr -= buy * ps
            spent += buy * ps
        c = leg(here, out)
        if sf < c:
            return dict(lanes=lanes, end='substuck', spent=spent, systems=len(seen))
        sf -= c
        if jf < cost_ab(g, at, nxt):
            return dict(lanes=lanes, end='broke' if stocking else 'stranded', spent=spent,
                        systems=len(seen))
        jf -= cost_ab(g, at, nxt)
        lanes += 1
        prev, at = at, nxt
        seen.add(at)


def economy_table(seeds=300, classes=(0,), credits=500, policy='regulus', limited=True):
    """fuel_economy over galaxies 1..seeds -> rows per class: the lanes
    flown before fuel decides the run (mean, median, 10th and 90th
    percentiles), how the runs ended, and the credits spent on fuel."""
    import rrship as SH_
    rows = []
    for k in classes:
        rs = [fuel_economy(s, k, credits, policy=policy, limited=limited) for s in range(1, seeds + 1)]
        ls = sorted(r['lanes'] for r in rs)
        ends = {}
        for r in rs:
            ends[r['end']] = ends.get(r['end'], 0) + 1
        rows.append(dict(cls=SH_.CLASS_NAMES[k], n=len(rs), mean=sum(ls) / len(ls),
                         median=ls[len(ls) // 2], p10=ls[len(ls) // 10], p90=ls[len(ls) * 9 // 10],
                         ends=ends, spent=sum(r['spent'] for r in rs) / len(rs)))
    return rows


GF_MIN = 85             # (27.8) the economic check's acceptance, % of galaxies a WREN
#                         following `minimal` reaches REGULUS in - PROPOSED, the owner's
#                         to set; reported, not enforced, until the balance pass


def route_tradeoff(g):
    """(27.3.1) THE ROUTE TRADE-OFF of galaxy g: for each node but REGULUS,
    the fuel-cheapest way to REGULUS (fuel_keys from REGULUS: costs are both
    ways) against the cheapest over the MINIMUM-HOP ways (forward lanes
    only) and over every longer walk up to 6 hops more. -> (nodes, nodes
    whose cheapest way is LONGER and strictly cheaper, nodes where a longer
    way costs no more, home's cheapest way to REGULUS longer than its hops)"""
    R = g['regulus']
    n = len(g['nodes'])
    d = hops(g, R)
    key = fuel_keys(g, R)
    INF = 1 << 20
    best = [[INF] * n for _ in range(20)]     # best[k][v]: k hops exactly
    best[0][R] = 0
    for k in range(1, 20):
        for v in range(n):
            best[k][v] = min([best[k - 1][j] + cost_ab(g, v, j) for j in g['nodes'][v]['nb']] + [INF])
    lt = le = 0
    for v in range(n):
        if v == R:
            continue
        mh = best[d[v]][v]
        alt = min(best[k][v] for k in range(d[v] + 1, min(20, d[v] + 7)))
        lt += (key[v] >> 5) < mh
        le += alt <= mh
    return n - 1, lt, le, route_cost(g, g['home'], R)[1] > d[g['home']]


def home_sub():
    """(27.6.1) the least subspace tank (a KITE's): the home's fuel lies within it"""
    import rrship as SH_
    return min(SH_.FUEL['stank'])


def home_fuel(g, red=False):
    """(27.6.1, the owner's amendment of 2026-12-12) THE HOME'S FUEL, off the
    galaxy's home system as generated: -> dict(start, sources, best) - the
    START station's stock (the system's first station, where NEW RUN docks:
    must be 0), each OTHER station's (poi, stock, subspace units from the
    start station, the line's su), and `best` the nearest of those holding
    at least jhome (None: the guarantee broken). `red`: the old rule (the
    start station sells jhome) - the check must then fail."""
    import rrship as SH_
    sy = generate(node_context(g, g['home']))
    pois = sy['pois']
    sts = [i for i, p in enumerate(pois) if p['kind'] == N.K_STATION]

    def stock(i):
        first = i == sts[0]
        if red and first:
            return SH_.FUEL['jhome']
        return SH_.station_jamt(sy['seed'], i, sy.get('tier', 0), pois[i]['model'], pois[i]['faction'],
                                first, sy.get('fuel', 0), first, not first)
    P0 = N.ppos(pois[sts[0]])
    src = []
    for i in sts[1:]:
        L = N.stop_point(sy, P0, i)[1]
        src.append((i, stock(i), SH_.sub_cost(L), L))
    ok = [x for x in src if x[1] >= SH_.FUEL['jhome']]
    return dict(start=stock(sts[0]), sources=src, best=min(ok, key=lambda x: x[2]) if ok else None,
                cache=bool(g['nodes'][g['home']]['jcache']))


LONGER_MIN = 12         # (27.3.1) fuelcheck: at least this % of nodes have a
#                         LONGER way home that is strictly cheaper (17 built)


def fuel_check(n=5000, red=False, red_odds=False, red_home=False):
    """THE STRUCTURAL CHECK (REGULUS-SPEC 27.8; `rrgal.py fuelcheck`): over
    galaxies 1..n, G-F1 (the home a fuel node; 27.6.1: its START station
    sells none and another home station stocks jhome within a KITE's
    subspace tank - home_fuel; `red_home` the old rule, which fails) and
    G-F2 (fuel_walk: the repaired fuel-cheapest path walked by a WREN from
    empty with only guaranteed units is never short). `red`: the repair off
    (galaxy(repair=False)) - it must fail on a counted share. And 27.3.1's
    lane costs: by depth band, and the route trade-off (route_tradeoff);
    `red_odds`: a detour rolls the hop tree's odds - the trade-off must fall
    under LONGER_MIN. -> (bad galaxies, n, stats)"""
    global LCOST_ODDS
    keep = LCOST_ODDS
    if red_odds:
        LCOST_ODDS = keep[:3] + keep[:3]
    bad = []
    st = dict(lanes=[0, 0, 0], bands=[[0, 0, 0] for _ in range(3)], caches=0, fnodes=0, nodes=0,
              cost=[], hops=[], tnodes=0, longer=0, noworse=0, hlonger=0,
              hsta=[0, 0, 0, 0], hcache=0, hsub=[], hsu=[])
    try:
        for gs in range(1, n + 1):
            g = galaxy(gs, repair=not red)
            why = ''
            if not g['nodes'][g['home']]['jfuel']:
                why = 'G-F1: the home is no fuel node'
            hf = home_fuel(g, red=red_home)
            if hf['start']:
                why = 'G-F1: the start station sells jump fuel (27.6.1)'
            elif hf['best'] is None:
                why = 'G-F1: no other home station stocks jhome'
            elif hf['best'][2] > home_sub():
                why = 'G-F1: the home\'s fuel lies past a KITE\'s subspace tank'
            else:
                st['hsta'][len(hf['sources']) + 1] += 1
                st['hcache'] += hf['cache']
                st['hsub'].append(hf['best'][2])
                st['hsu'].append(hf['best'][3])
            u = fuel_walk(g)
            if u is not None:
                why = why or 'G-F2: short of the lane out of node %d' % u
            if why:
                bad.append((gs, why))
            tree = hop_tree(g)
            for a, b, L in g['lanes']:
                c = cost_ab(g, a, b)
                st['lanes'][c - 1] += 1
                st['bands'][lane_odds(g, a, b, tree)[2]][c - 1] += 1
            st['caches'] += sum(nd['jcache'] for nd in g['nodes'])
            st['fnodes'] += sum(nd['jfuel'] for nd in g['nodes'])
            st['nodes'] += len(g['nodes'])
            c, h = route_cost(g, g['home'], g['regulus'])
            st['cost'].append(c)
            st['hops'].append(h)
            if not red:
                k, lt, le, hl = route_tradeoff(g)
                st['tnodes'] += k
                st['longer'] += lt
                st['noworse'] += le
                st['hlonger'] += hl
    finally:
        LCOST_ODDS = keep
    return bad, n, st


def economy_minimal(gseed, cls=0, credits=250, income=0):
    """THE ECONOMIC POLICY `minimal` (27.8) on one galaxy, a BOT: from home
    with the jump tank EMPTY (jstart) and `credits`, the fuel-cheapest way to
    REGULUS; in each system it takes every FUEL CACHE site (the node's
    generated K_FUEL sites, the forced one first: jcache units each - 27.7's
    (P), a cache is a POI), buys every unit of jump fuel the stations still
    hold that the tank takes and the bank pays for (no credit, 27.1.8; the
    price at the tier's level), and earns `income` CR a system (the stand-in
    for pods, kills, salvage and missions - none modelled). No fight, no
    revisit (so no rotated-out station is met). -> dict(end 'regulus' |
    'stranded', lanes, spent, at)"""
    import rrship as SH_
    import rrsite
    g = galaxy(gseed)
    path = fuel_path(g)
    cap = SH_.jtank_of(cls)
    jf, cr, spent = SH_.FUEL['jstart'], credits, 0
    for k, (u, v) in enumerate(zip(path, path[1:])):
        nd = g['nodes'][u]
        sy = generate(node_context(g, u))
        pois = sy['pois']
        sts = [i for i, p in enumerate(pois) if p['kind'] == N.K_STATION]
        for p in sts:
            left = SH_.station_jamt(sy['seed'], p, sy.get('tier', 0), pois[p]['model'], pois[p]['faction'],
                                    u == g['home'] and p == sts[0], sy.get('fuel', 0), p == sts[0],
                                    u == g['home'] and p != sts[0])
            unit = max(1, SH_.FUEL['price_j'] * SH_.STN_NUM['level'][min(sy.get('tier', 0), SH_.TIER_MAX)] // 100)
            buy = min(left, cap - jf, cr // unit)
            jf, cr, spent = jf + buy, cr - buy * unit, spent + buy * unit
        for site in rrsite.node_sites(gseed, u, nd['tier'], nd['faction'], nd['sec'][0] if nd['sec'] else 0,
                                      nd['froll'], nd['jcache']):
            if site['kind'] == rrsite.K_FUEL:
                jf = min(cap, jf + SH_.FUEL['jcache'])
        cr += income
        c = cost_ab(g, u, v)
        if jf < c:
            return dict(end='stranded', lanes=k, spent=spent, at=u)
        jf -= c
    return dict(end='regulus', lanes=len(path) - 1, spent=spent, at=g['regulus'])


def economy_minimal_table(n=2000, income=0):
    """economy_minimal over galaxies 1..n, every class, the poorest
    background's credits -> rows: REGULUS reached %, STRANDED %, the mean
    credits spent on fuel."""
    import rrship as SH_
    cr = min(b['credits'] for b in SH_.BACKGROUNDS)
    rows = []
    for k in range(SH_.CLASS_N):
        rs = [economy_minimal(gs, k, cr, income) for gs in range(1, n + 1)]
        reg = sum(r['end'] == 'regulus' for r in rs)
        rows.append(dict(cls=SH_.CLASS_NAMES[k], n=n, credits=cr, income=income,
                         regulus=100.0 * reg / n, stranded=100.0 * (n - reg) / n,
                         spent=sum(r['spent'] for r in rs) / n))
    return rows


def run_fuel(gseed=3, seed=1, quiet=True, red=None):
    """THE FUEL RUN (F1 and F2, REGULUS-SPEC 17.8.1, 17.8.2, 18.20.1) - the
    tanks' rules in one recording (tests/regulus/fuel-SEED-sN.rrc): a run
    that starts with its first lane's jump fuel (cost_ab, 27.3.1), no
    credits and 3 units of subspace fuel; the lane taken (its fuel spent at
    the entry) to a system whose every POI the run has BEEN AT (its
    run_vmap word poked full: a system come back to, exhausted - 27.7's
    (P) clear) - STRANDED at the arrival, (F) and no fuel the bank buys
    (A); there a J past the tank to a
    non-station STARTS (F2: the note SUB FUEL TOO LOW, the jump under way),
    the tank runs dry on the way and the roll is made (sub_dry: the seed's
    outcome, whatever it is); a lane refused (NO JUMP FUEL) where the
    flight then is. The map's choice rides as EVT_SELECT. `red`: the rule
    to break ('lane', 'go', 'strand'): the assertions below fail.
    -> (Run, {what was seen})"""
    import rrship as SH_
    g0 = galaxy(gseed)
    to = g0['nodes'][g0['home']]['nb'][0]
    r = Run(gseed, seed=seed, jfuel=cost_ab(g0, g0['home'], to), sfuel=3)
    struct.pack_into('<H', r.blk, SH_.run3_at('run_vmap') + 2 * to, 0xFFFF)
    seen = {}
    if red == 'lane':
        N.NavView(r.st.nav).jfuel = 0
    for t in range(60):
        r.step(0)
    nb = r.g['nodes'][r.node]['nb']
    assert r.lane(nb[0])
    n = 0
    while True:
        o, ev = r.step(0)
        n += 1
        if ev.event and ev.event[0] == 'lanearrive':
            seen['strand'] = ev.strand
            break
        assert n < 400, 'no arrival'
    nv = N.NavView(r.st.nav)
    assert nv.jfuel == 0 and seen['strand'] == (red != 'strand'), ('lane', nv.jfuel, seen)
    for t in range(N.CHARGE_T + 4):     # (the drive recharged)
        r.step(0)
    pois = r.sy['pois']
    here = N.opt(nv.here)
    P = N.ppos(pois[here])
    far = next(i for i in range(len(pois)) if i != here and pois[i]['kind'] != N.K_STATION
               and SH_.sub_cost(N.stop_point(r.sy, P, i)[1]) > nv.sfuel)
    r.event([(S.EVT_SELECT, bytes([far]))])
    keep = N.F2_GO
    if red == 'go':
        N.F2_GO = False
    try:
        o, ev = r.step(0x2000)
    finally:
        N.F2_GO = keep
    seen['nosub'] = ev.refuse == N.RF_NOSFUEL
    seen['go'] = False
    seen['dry'] = None
    for t in range(1200):
        o, ev = r.step(0)
        seen['go'] |= N.NavView(r.st.nav).mode in (N.NM_SPOOL, N.NM_JUMP)
        if ev.dry:
            seen['dry'] = ev.fuel
        if ev.event and ev.event[0] == 'area':
            break
        if t > 3 and N.NavView(r.st.nav).mode == N.NM_AREA:
            break
    seen['sfuel'] = N.NavView(r.st.nav).sfuel
    for t in range(N.CHARGE_T + 4):
        r.step(0)
    nb = r.g['nodes'][r.node]['nb']
    assert r.lane(nb[0])
    o, ev = r.step(0)
    seen['nojump'] = ev.refuse == N.RF_NOJFUEL and N.NavView(r.st.nav).mode != N.NM_LANE
    for t in range(60):
        r.step(0)
    if not quiet:
        print('run_fuel: galaxy %04X: %r, %d ticks' % (gseed, seen, len(r.words)))
    return r, seen


FEVENTS = ('drift', 'gas', 'tanker', 'pirate')


def fevent_try(gseed, event, seed):
    """One try at an OUT OF SUBSPACE FUEL event (F2, REGULUS-SPEC 17.8.2) in
    a run of galaxy `gseed` with the flight's seed `seed`: home's empty
    subspace tank, the J to its farthest place - the jump's first tick dry,
    the roll made; DISTRESS's beacon lit by Enter (the ACT key) a few ticks
    after the drop-out; flown on until the event has shown (the tanker
    ARRIVED, the pirate's spawn TAKEN). -> (Run, {what was seen}), seen's
    'event' the one this seed gave (None: not one of the four)"""
    r = Run(gseed, seed=seed, sfuel=0)
    seen = dict(event=None)
    for t in range(40):
        r.step(0)
    nv = N.NavView(r.st.nav)
    pois = r.sy['pois']
    P = N.ppos(pois[N.opt(nv.here)])
    far = max((i for i in range(len(pois)) if i != N.opt(nv.here)),
              key=lambda i: N.stop_point(r.sy, P, i)[1])
    r.event([(S.EVT_SELECT, bytes([far]))])
    r.step(N.K_JUMP << 8)
    out = None
    for t in range(400):
        o, ev = r.step(0)
        if ev.dry:
            out = ev.fuel
            break
    seen['roll'] = out
    if out == N.FO_DRIFT:
        nv = N.NavView(r.st.nav)
        beat = nv.fstate == N.FE_ADRIFT and not nv.flags & N.NVF_STRAND
        for t in range(N.NOTE_T + 60):  # (RR_SIMVER 52) the beat, then the end
            if nv.flags & N.NVF_STRAND:
                break
            r.step(0)
        seen['adrift'] = beat and nv.fstate == N.FE_ADRIFT and bool(nv.flags & N.NVF_STRAND)
        seen['event'] = 'drift' if seen['adrift'] else None
        _fe_pad(r)
        return r, seen
    if out == N.FO_GAS:                 # (RR_SIMVER 53) a drop-out; SCR's
        for t in range(60):             # talk, its answer EVT_TALK 3
            r.step(0)
        nv = N.NavView(r.st.nav)
        seen['dropped'] = nv.here == 0xFF and nv.fstate == N.FE_GAS and not nv.sfuel
        r.event([(S.EVT_TALK, bytes([S.TALK_FILL]))])
        r.step(0)
        seen['full'] = nv.sfuel == nv.scap and nv.fstate == N.FE_NONE
        seen['event'] = 'gas' if seen['dropped'] and seen['full'] else None
        _fe_pad(r)
        return r, seen
    if out != N.FO_DISTRESS:
        return r, seen
    for t in range(30):
        r.step(0)
    seen['beacon'] = N.NavView(r.st.nav).fstate == N.FE_BEACON
    r.step(N.K_ACT << 8)
    fs = N.NavView(r.st.nav).fstate
    if fs == N.FE_TANKER:
        for t in range(SH_FUEL()['tanker_t'] + 10):
            o, ev = r.step(0)
        seen['tanked'] = (N.NavView(r.st.nav).fstate == N.FE_TANKED
                          and r.st.lkind == N.K_TANKER)
        seen['event'] = 'tanker' if seen['tanked'] else None
    elif fs == N.FE_PIRATE:
        for t in range(40):
            o, ev = r.step(0)
        seen['spawned'] = bool(r.st.flags & S.SF_ENEMY)
        seen['event'] = 'pirate' if seen['spawned'] else None
    _fe_pad(r)
    return r, seen


def _fe_pad(r):
    """A fuel event's recording flown on to two checkpoints at least"""
    for t in range(20):
        r.step(0)
    while len(r.words) < 2 * S.CHECK_EVERY + 8:
        r.step(0)


def SH_FUEL():
    import rrship as SH_
    return SH_.FUEL


def run_fevent(event, gseed=5, seed=None, quiet=True):
    """THE FUEL EVENT RECORDINGS (F2, REGULUS-SPEC 17.8.2:
    tests/regulus/fevt-EVENT-sN.rrc): `seed` the flight's seed (None: the
    first from 1 that gives `event`). -> (Run, seen, seed)"""
    assert event in FEVENTS
    for sd in ([seed] if seed else range(1, 600)):
        r, seen = fevent_try(gseed, event, sd)
        if seen['event'] == event:
            if not quiet:
                print('run_fevent: %s galaxy %04X seed %d: %r, %d ticks'
                      % (event, gseed, sd, seen, len(r.words)))
            return r, seen, sd
    raise AssertionError('run_fevent: no seed gives %s' % event)


# --- THE BLACK BOX ACROSS A LANE (REGULUS-SPEC 15.4, 18.20, 18.25.4): the
# guest's recording as FLT, NAV and SHL keep it, tick by tick, so a segment
# can be cut at any tick and saved at any tick and its .RRC replayed

class BlackBox(object):
    """A Run (above) with the guest's black box beside it: FLT's ring as
    fl_rec keeps it (holds of one word, at most `ring_max` records, FULL
    then nothing recorded until a FRESH segment begins at a tick that is a
    multiple of 256); NAV's hold-0 records (nv_ring0: EVT_LANE at a lane's
    entry, EVT_SYSREC's one word at its arrival); RRLN_HDR and RRSRF_LOST
    (a second lane in a segment); and F9 (sh_save, sh_sysrec) -> the .RRC
    SHL writes.

    `cut` says WHERE the fresh segment begins (REGULUS-SPEC 18.25.4):
    'end' - at the END of FLT's tick, the block as that tick left it (the
    rule since 18.25.4: the start state is the state before the next
    tick, NAV's block and the simulation's alike, and every event NAV
    writes in that next tick is the fresh segment's); 'start' - the rule
    before: in fl_rec at the START of FLT's tick, after NAV's - the
    simulation's block a tick on where NAV's tick had moved it, NAV's
    block put back as the tick began (nv_rpre/nv_rfix, kept only when the
    ring was FULL at the tick's start), and an event NAV wrote in that
    tick LOST (the ring still FULL), so a replay ran the segment's first
    tick without it: a lane entered with no request, an arrival with no
    record - `regulus-lane`'s AttributeError."""

    def __init__(self, gseed=0x2A17, ship='CORSAIR', seed=1, cut='end', ring_max=1024):
        self.r = Run(gseed, ship, seed)
        self.cutrule, self.ring_max = cut, ring_max
        self.ring, self.full, self.lost = [], False, False
        self.start = S.pack_start(self.r.st)
        self.ticks, self.cks = 0, []
        self.hdr, self.seg, self.seen = 0, 0, 0
        self.stage, self.kept = None, None

    def ring0(self, rec):
        """nv_ring0: a hold-0 record; none when the ring is FULL"""
        if not self.full and len(self.ring) < self.ring_max:
            self.ring.append(rec)

    def fresh(self, start):
        self.start = start
        self.ring, self.full, self.lost = [], False, False
        self.ticks, self.cks = 0, []
        self.seg += 1

    def step(self, word, lane_to=None):
        """One SYSTEM/LANE tick: NAV's (lane_to: a gate's choice in the
        link), FLT's (fl_rec, the tick, the fresh segment). -> (word, NavEv)"""
        r, st = self.r, self.r.st
        old = self.cutrule == 'start'
        self.kept = bytes(st.nav) if old and self.full and st.tick % 256 == 0 else None
        if self.seg != self.seen:               # nv_lpre: a fresh segment
            self.seen = self.seg                # begun out of a lane
            if N.NavView(st.nav).mode != N.NM_LANE:
                self.hdr = 0
        if lane_to is not None and r.lane(lane_to):
            fr, node, ln = r.lanes[-1][:3]
            self.ring0(('e', S.EVT_LANE, bytes([node | cost_ab(r.g, fr, node) << 5, ln])))
            self.stage = system_bytes(r.sy)     # run_stage: the system LEFT
            if self.hdr:                        # (nv_t_lane0) a second lane
                self.full = self.lost = True    # in the segment
            self.hdr = 1
        nv = N.NavView(st.nav)
        if nv.mode == N.NM_LANE and nv.jt + 1 >= nv.jn:
            r.event(sysrec_events(r.rec))       # (the reference's record)
            self.ring0(('e', S.EVT_SYSREC, None))
        o, ev = N.nav_tick(st, r.sy, word)
        if old and self.full and st.tick % 256 == 0:    # fl_rec's cut
            b = bytearray(S.pack_start(st))
            if self.kept is not None:
                b[S.RRST_NAV:S.RRST_NAV + len(self.kept)] = self.kept
            self.fresh(bytes(b))
        self.flrec(o)
        S.tick(st, o)
        r.words.append(o)
        if ev.event and ev.event[0] == 'lanearrive':
            r.node = r.dest
        if st.tick % 256 == 0:
            if not self.full and self.ticks and self.ticks % 256 == 0:
                self.cks.append(S.checksum(st))     # FLT's checkpoint
            if not old and self.full:               # 18.25.4: the cut
                self.fresh(S.pack_start(st))
        return o, ev

    def flrec(self, o):
        if self.full:
            return
        if self.ring and self.ring[-1][0] == 'h' and self.ring[-1][2] == o and self.ring[-1][1] < 255:
            self.ring[-1][1] += 1
        elif len(self.ring) >= self.ring_max:
            self.full = True
            return
        else:
            self.ring.append(['h', 1, o])
        self.ticks += 1

    def save(self):
        """F9 (sh_save): the segment as SHL writes it -> (.RRC bytes, the
        checksum the replay must end on) or None (no recording: none
        recorded, or LOST). A FULL ring is cut at its last checkpoint."""
        if not self.ticks or self.lost:
            return None
        n, final = self.ticks, S.checksum(self.r.st)
        if self.full:
            if not self.cks:
                return None
            n, final = 256 * len(self.cks), self.cks[-1]
        cur = system_bytes(self.r.sy)
        head = self.stage if self.hdr else cur
        out, done, ck = bytearray(), 0, 0
        for rec in self.ring:
            if rec[0] == 'e':
                if done >= n:
                    break
                for eid, data in (sysrec_events(cur) if rec[1] == S.EVT_SYSREC
                                  else [(rec[1], rec[2])]):
                    out += struct.pack('<BBB', 0, eid, len(data)) + bytes(data)
                continue
            left = rec[1]
            while left and done < n:
                h = min(left, 256 - done % 256, n - done)
                out += struct.pack('<BH', h, rec[2])
                done += h
                left -= h
                if done % 256 == 0:
                    out += struct.pack('<BH', 0, self.cks[ck])
                    ck += 1
        head32 = struct.pack(S.RRC_HEAD, S.RRC_MAGIC, S.RRC_FMT, 0, S.RR_SIMVER, 0, 0xFF,
                             len(self.start), S.crc16(self.start), n, final, len(out),
                             len(head), S.crc16(head), bytes(2))
        return head32 + self.start + head + bytes(out), final


def replay_saved(saved):
    """A BlackBox.save() replayed by rrnav.play_system -> None, or why it
    is not the guest's: refused, DIVERGED, an arrival with no EVT_SYSREC
    before it (the reference has no record to arrive in), or a final state
    that is not the one the guest saved on."""
    data, final = saved
    try:
        ok, msg, fin = N.play_system(data)
    except AttributeError as e:
        if 'lane_sys' in str(e):
            return 'an ARRIVAL with no EVT_SYSREC before it: the record the arrival needs is not in the segment'
        raise
    except StopIteration:
        return 'an ARRIVAL in a record with no gate back (the wrong system arrived in)'
    if not ok:
        return msg
    if S.checksum(fin) != final:
        return 'replayed to %04X, the guest saved on %04X' % (S.checksum(fin), final)
    return None


def check_segments(cut='end', gseed=0x2A17, offsets=range(256), quiet=True):
    """THE SWEEP (18.25.4): lane 1 from home and back into AREA, then lane 2
    (the shortest from there: under 256 ticks) entered so its entry falls at every offset of a 256-tick cut (a second
    lane in the segment: LOST, so the fresh segment begins at the first
    256th tick from its entry - at every tick of the lane, its entry and
    arrival included, and after it); F9 at every phase - in the lane's
    generation, mid-lane, the arrival tick, just after, 300 ticks on - and
    each save replayed. -> [(offset, F9 phase, why)] for the saves that are
    not the guest's (empty: all are)."""
    import copy
    bb = BlackBox(gseed, cut=cut)
    r = bb.r
    to1 = r.g['nodes'][r.node]['nb'][0]
    for t in range(40):
        bb.step(0x0008 if t < 20 else 0)
    bb.step(0, lane_to=to1)
    while N.NavView(r.st.nav).mode != N.NM_AREA:
        bb.step(0)
    to2 = min(r.g['nodes'][r.node]['nb'], key=lambda j: lane_len(r.g, r.node, j))
    assert lane_ticks(lane_len(r.g, r.node, to2)) < 256     # (its arrival on a cut)
    while r.st.tick % 256 != 0:     # offset 0: lane 2 entered ON a 256th tick
        bb.step(0)
    bad, saves = [], 0
    for off in offsets:
        b = copy.deepcopy(bb)
        for _ in range((256 - off) % 256):
            b.step(0)
        e = b.r.st.tick
        b.step(0, lane_to=to2)
        jn = N.NavView(b.r.st.nav).jn
        phases = {e + 10: 'generating', e + 120: 'mid-lane', e + jn: 'the arrival tick',
                  e + jn + 1: 'just after', e + jn + 300: '300 ticks on'}
        while b.r.st.tick <= e + jn + 300:
            if b.r.st.tick in phases:
                sv = b.save()
                if sv is not None:
                    saves += 1
                    why = replay_saved(sv)
                    if why:
                        bad.append((off, phases[b.r.st.tick], why))
            b.step(0)
    if not quiet:
        print('check_segments: %d cut offsets, %d saves replayed, %d not the guest\'s'
              % (len(offsets), saves, len(bad)))
    return bad, saves


def lane_draw_cost(option, ad, frames=16):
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
    Regulus along the shortest path. -> (path, visited)."""
    dreg = hops(g, g['regulus'])
    path = [g['home']]
    for _ in range(path_len):
        u = path[-1]
        path.append(min(g['nodes'][u]['nb'], key=lambda v: (dreg[v], v)))
    return path, set(path)


# THE FOG (the owner, 2026-12-06: "They can see the map, but only scan
# systems on a lane they are connected to"). Every node and every lane is on
# the map from the start. A node's SCAN - its name, tier and owner, and the
# lane's length and transit - is shown for the system you are in, every
# system one lane from it, and every system you have visited (you were
# there). Every other node is UNSCANNED: a dim dot, no name, no tier colour;
# the info lines say how many lanes away it is and how many hops it lies
# from Regulus (the map's own shape - no scan needed). REGULUS is always
# named: it is the goal.
FOG_SCAN_LANES = 1      # a node this many lanes from you, or fewer, is scanned
SCAN_REACH_MAX = 3      # (21.11) the scanner's reach, lanes: 1 + the ship's
#                         SENSOR (rrship: the LANTERN 1, MASTHEAD +1), at most this


def scan_reach(cls=0, utils=None):
    """THE SCANNER'S REACH in lanes (REGULUS-SPEC 21.11): 1, the LANTERN 2,
    the LANTERN with a MASTHEAD 3 (any other hull with one: 2)."""
    import rrship as SH_
    return min(SCAN_REACH_MAX, FOG_SCAN_LANES + SH_.util_terms(cls, utils)['sensor'])


def scanned(g, visited, at, reach=FOG_SCAN_LANES):
    """The nodes whose scan the map shows: visited, or `reach` lanes from
    here or fewer."""
    d = hops(g, at)
    return set(visited) | {i for i, n in d.items() if n <= reach}


# INTEL (REGULUS-SPEC 21.15): what the run has been TOLD of a node. A talk
# names a place as a RELATION to here (WHERE, one byte rel << 5 | arg) and
# the kinds it grants (KINDS); these are the reference the guest's
# rrintel.inc equals (t_regulus_intel).
IN_STATS, IN_PRICES, IN_SITES, IN_ALLS, IN_PEND = 1, 2, 4, 8, 0x80
IN_BACK = 0x10                  # (28.11.3, C1) the node's BACK ROOMS known (a stored kind, `back`)
IN_ROOM = 0x20                  # (22.14) a talk's `site`/`cansite`: the node has ROOM (never stored;
                                # 10h until C1)
IN_BEACON = 0x40                # (21.15.9) the node's BEACON was read (S on it): its chart given
IN_KINDS = {'stats': IN_STATS, 'prices': IN_PRICES, 'site': IN_SITES, 'sites': IN_SITES | IN_ALLS,
            'back': IN_BACK}
IN_ROUTE, IN_NEAR, IN_FACTION, IN_GOAL, IN_HERE, IN_FUEL = range(6)
IN_RELS = {'route': IN_ROUTE, 'near': IN_NEAR, 'faction': IN_FACTION, 'goal': IN_GOAL,
           'here': IN_HERE, 'fuel': IN_FUEL}
IN_FACWORDS = {'MERIDIAN': 1, 'GORSE': 2, 'SCALLYWAGS': 3, 'FEDS': 4, 'ORG': 5, 'KLANG': 6}


def intel_where(words):
    """A talk's WHERE (`near 2`, `faction GORSE`, `route` ...) -> its byte;
    ValueError for one it does not know."""
    w = words.split()
    if not w or w[0] not in IN_RELS:
        raise ValueError('a place it does not know: %r' % words)
    rel = IN_RELS[w[0]]
    if rel == IN_NEAR:
        if len(w) != 2 or not w[1].isdigit() or not 1 <= int(w[1]) <= 7:
            raise ValueError('near takes 1..7 lanes: %r' % words)
        return rel << 5 | int(w[1])
    if rel == IN_FACTION:
        if len(w) != 2 or w[1] not in IN_FACWORDS:
            raise ValueError('faction takes one of %s: %r' % (' '.join(IN_FACWORDS), words))
        return rel << 5 | IN_FACWORDS[w[1]]
    if len(w) != 1:
        raise ValueError('%s takes nothing: %r' % (w[0], words))
    return rel << 5


def intel_kinds(words):
    """`stats+prices` -> its KINDS byte; ValueError for a kind it does not know."""
    k = 0
    for t in words.split('+'):
        if t not in IN_KINDS:
            raise ValueError('a kind it does not know: %r' % t)
        k |= IN_KINDS[t]
    return k


def intel_lacks(node, kinds, here, visited, intel, hidden=None):
    """THE RUN LACKS a kind of KINDS at node: STATS / PRICES when the node is
    not here, not visited and its bit is clear; SITE(S) when `hidden` (a
    callable: node -> the count of its sites in state HIDDEN, the sites
    contract's si_list) says one is hidden. IN_ROOM (22.14, a talk's `site`):
    `hidden` is the ROOM callable instead (node -> rrsite.room), alone."""
    if kinds & IN_ROOM:
        return bool(hidden(node))
    seen = node == here or node in visited
    if kinds & IN_BACK and not intel[node] & IN_BACK:     # (28.11.3) here or not
        return True
    if kinds & IN_STATS and not seen and not intel[node] & IN_STATS:
        return True
    if kinds & IN_PRICES and not seen and not intel[node] & IN_PRICES:
        return True
    if kinds & IN_SITES and hidden is not None and hidden(node):
        return True
    return False


def intel_route(g, here):
    """The shortest route here -> REGULUS, here excluded: each step the
    LOWEST-numbered neighbour one hop nearer REGULUS."""
    d = hops(g, g['regulus'])
    out, at = [], here
    while at != g['regulus']:
        at = min(v for v in g['nodes'][at]['nb'] if d[v] == d[at] - 1)
        out.append(at)
    return out


def intel_draw(gseed, here, where):
    """THE DRAW's byte: one LCG step of mix(gseed, here << 8 | where), high."""
    s = mix(gseed & 0xFFFF, here << 8 | where)
    return ((s * 25173 + 13849) & 0xFFFF) >> 8


def intel_cands(g, here, where, kinds, visited, intel, hidden=None):
    """-> (the candidates in the order the pick reads them, how: 'first',
    'draw')"""
    rel, arg = where >> 5, where & 31
    lack = lambda n: intel_lacks(n, kinds, here, visited, intel, hidden)
    nn = len(g['nodes'])
    if rel == IN_ROUTE:
        return [n for n in intel_route(g, here) if lack(n)], 'first'
    if rel == IN_NEAR:
        d = hops(g, here)
        return [n for n in range(nn) if 1 <= d.get(n, 99) <= arg and lack(n)], 'draw'
    if rel == IN_FACTION:
        d = hops(g, here)
        c = [n for n in range(nn) if n != here and g['nodes'][n]['faction'] == arg and lack(n)]
        if c:
            m = min(d[n] for n in c)
            c = [n for n in c if d[n] == m]
        return c, 'draw'
    if rel == IN_GOAL:
        return [n for n in (g['regulus'],) if lack(n)], 'first'
    if rel == IN_HERE:
        return [n for n in (here,) if lack(n)], 'first'
    return [], 'first'                  # (fuel: reserved)


def intel_pick(g, gseed, here, where, kinds, visited, intel, hidden=None):
    """THE PLACE a `learn`/`canlearn` resolves to: a node, or None."""
    c, how = intel_cands(g, here, where, kinds, visited, intel, hidden)
    if not c:
        return None
    if how == 'first':
        return c[0]
    return c[(intel_draw(gseed, here, where) * len(c)) >> 8]


def intel_grant(node, kinds, here, visited, intel):
    """THE GRANT (in_grant): the kinds' bits (SITES' 8 is a talk's only),
    IN_PEND for STATS or PRICES on a node neither here nor visited. ->
    True when NAV owes it a generation (RRSL_INTEL)."""
    intel[node] |= kinds & (IN_STATS | IN_PRICES | IN_SITES | IN_BACK)
    if kinds & (IN_STATS | IN_PRICES) and node != here and node not in visited:
        intel[node] |= IN_PEND
        return True
    return False


# THE GALAXY SCAN (REGULUS-SPEC 21.11): what a scanned node's lines say -
# its primary and secondaries, its DANGER (the tier the node rolled, 1..8),
# and CHANCES, every one worked out from the generator's own odds for that
# tier (and the node's fuel class), never read off the system: a scan is a
# forecast, and the system is one draw of it. Station counts are the tier's
# span (rrgal TIERS 'st'; the planets' cap can only lower it); a service's
# chance is that of at least one station offering it, the count uniform on
# that span (rrship STN_NUM's odds); FUEL that of at least one station
# stocking jump fuel (FUEL_ODDS[class]); NEBULA, PULSAR (a third of a star's
# forms), ROCK FIELD (a belt's form) and SALVAGE (a belt or a wreck: rock to
# mine, scrap to take) the tier's odds - the record's cap ignored.
# Percents rounded half up. The HOME system reads 100 for fuel and every
# service: its first station has everything.
SCAN_SVC = ('REPAIR', 'REARM', 'OUTFIT', 'MARKET')


def _pct(p):
    return int(p * 100 + 0.5)


def _p_any(odds, lo, hi):
    return sum(1 - (1 - odds / 256) ** n for n in range(lo, hi + 1)) / (hi - lo + 1)


# a star with a form is a PULSAR this often: range(3) == its index in FORMS_SUN
_PULSAR_OF = sum((d * 3) >> 8 == N.FORMS_SUN.index(N.BT.KIND_ID["pulsar"])
                 for d in range(256)) / 256


def scans_jammed(sy):
    """(21.10) A PULSAR's system: its star (POI 0) has the pulsar form, and
    every scan is refused there (RF_SCANJAM) - the S key, the system map's
    short scan. The guest's test: nv_jammed (SCR)."""
    return (sy['pois'][0].get('form', 0) & 15) == N.BT.KIND_ID["pulsar"]


def scan_tier(t):
    """-> [stations lo, hi, REPAIR, REARM, OUTFIT, MARKET, NEBULA, PULSAR,
    ROCK FIELD, SALVAGE] for tier t (percents)."""
    import rrship as SH_
    r = TIERS[t]
    lo, hi = r['st']
    svc = [_pct(_p_any(SH_.STN_NUM['odds_' + k.lower()], lo, hi)) for k in SCAN_SVC]
    b, w = r['belt'] / 256, r['wreck'] / 256
    return [lo, hi] + svc + [_pct(r['neb'] / 256), _pct(r['xstar'] / 256 * _PULSAR_OF),
                             _pct(b * r['xbelt'] / 256), _pct(1 - (1 - b) * (1 - w))]


def scan_fuel(t, c):
    lo, hi = TIERS[t]['st']
    return _pct(_p_any(FUEL_ODDS[c], lo, hi))


# The three stat lines as TEMPLATES, the guest's too (rrnav emit: nv_gstpl):
# a byte 1..11 is a value of scan_values' vector, in decimal (k: index k-1);
# SCAN_SPAN the stations' span, 'lo' or 'lo-hi'
SCAN_SPAN = 0x10
# (PROTO 1) SCAN_COL c: spaces to cell c - the lines a TABLE, each column's
# labels and values aligned down the three lines
SCAN_COL = 0x1F
_C = lambda c: '\x1f' + chr(c)
SCAN_TPL = ('STATIONS' + _C(9) + '\x10' + _C(15) + 'FUEL SOLD' + _C(25) + '\x0b%'
            + _C(31) + 'SALVAGE' + _C(42) + '\x0a%',
            'REPAIR' + _C(9) + '\x03%' + _C(15) + 'REARM' + _C(25) + '\x04%'
            + _C(31) + 'OUTFIT' + _C(42) + '\x05%' + _C(48) + 'MARKET' + _C(55) + '\x06%',
            'NEBULA' + _C(9) + '\x07%' + _C(15) + 'PULSAR' + _C(25) + '\x08%'
            + _C(31) + 'ROCK FIELD' + _C(42) + '\x09%' + _C(48) + 'LAW' + _C(55) + '\x0c%')


# (21.14) THE FACTS in the same vector: a value FACT_OUT.. is a WORD, and the
# template's '%' after it is skipped - 'FUEL SOLD YES', 'NEBULA NO', 'FUEL SOLD
# OUT' (stocked, and the run has bought every lane of it)
FACT_OUT, FACT_YES, FACT_NO = 0xFD, 0xFE, 0xFF
FACT_WORDS = ('OUT', 'YES', 'NO')
# (28.11.11, C2) the twelfth value, the node's LAW (rrship.law_level) as a word
# below the facts': FACT_LAW0 + law - LAW STRICT on the third line
FACT_LAW0 = 0xF9
LAW_WORDS = ('LAWLESS', 'LAX', 'POLICED', 'STRICT')


def atlas_fuel(f, jfuel):
    """(15.10.4) FUEL ATLAS: the scan's FUEL odds `f` (percent) moved a
    quarter of the way towards the node's truth - up towards 100 at a FUEL
    NODE (NF_JFUEL, 27.6), down towards 0 elsewhere - rounded down: truer
    odds, never the flag itself (both readings overlap across tiers and
    classes)"""
    return f + ((100 - f) >> 2) if jfuel else f - (f >> 2)


def scan_values(g, i, fact=None, atlas=False):
    """-> scan_tier(tier) + [FUEL] for node i; the HOME's fuel and services
    100. `fact`: the node's (supply, hazards) (rrship.facts_get) - then the
    ACTUAL values (21.14): the stations' count, and YES / NO (OUT) words.
    `atlas`: the run owns FUEL ATLAS (atlas_fuel)."""
    nd = g['nodes'][i]
    f = scan_fuel(nd['tier'], nd['fuel'])
    v = scan_tier(nd['tier']) + [atlas_fuel(f, nd.get('jfuel')) if atlas else f]
    if i == g['home']:
        v[2:6] = [100] * 4
        v[10] = 100
    if fact is not None:
        sup, haz = fact
        yn = lambda b: FACT_YES if b else FACT_NO
        v[0] = v[1] = sup & 3
        v[2:6] = [yn(sup & (0x10 << k)) for k in range(4)]
        v[6:10] = [yn(haz & (1 << k)) for k in range(4)]
        v[10] = (0, FACT_NO, FACT_YES, FACT_OUT)[(sup >> 2) & 3]
    import rrship as S_
    return v + [FACT_LAW0 + S_.law_level(nd)]


def scan_lines(g, i, fact=None, atlas=False):
    """The three stat lines of node i's scan (21.11): SCAN_TPL expanded - the
    forecast, or with `fact` what is there (21.14)."""
    v = scan_values(g, i, fact, atlas)
    out = []
    for t in SCAN_TPL:
        o = ''
        skip = col = False
        for ch in t:
            c = ord(ch)
            if col:
                o = o.ljust(c)
                col = False
                continue
            if skip:
                skip = False
                continue
            if c == SCAN_COL:
                col = True
            elif c == SCAN_SPAN:
                o += '%d' % v[0] if v[0] == v[1] else '%d-%d' % (v[0], v[1])
            elif c < 32:
                if v[c - 1] >= FACT_LAW0:
                    o += (LAW_WORDS + FACT_WORDS)[v[c - 1] - FACT_LAW0]
                    skip = True
                else:
                    o += '%d' % v[c - 1]
            else:
                o += ch
        out.append(o)
    return out


def scan_head(g, i):
    nd = g['nodes'][i]
    t = '> %s  DANGER %d  %s' % (nd['name'], nd['tier'] + 1, N.FACTIONS[nd['faction']])
    if nd['sec']:
        t += '  ALSO ' + ', '.join(N.FACTIONS[f] for f in nd['sec'])
    return t


def route_fuel(g, at, sel, jfuel):
    """The galaxy map's FUEL for a route (REGULUS-SPEC 27.4): (the jump fuel
    of the FUEL-CHEAPEST way - route_cost, ties by fewer lanes - and SHORT,
    the tank short of that way's FIRST lane). None for here."""
    if sel == at:
        return None
    cost = route_cost(g, at, sel)[0]
    p = fuel_path(g, at, sel)
    return cost, jfuel < cost_ab(g, p[0], p[1])


GM_INFO = 5             # the info lines under the map (21.11; 3 until GALVER 3)


GM_SHORT = '  SHORT OF FUEL'     # (21.14) the way's line when the tank is short


def node_info(g, visited, at, sel, jfuel=None, reach=FOG_SCAN_LANES, facts=None, intel=None, atlas=False):
    """The GM_INFO info lines for the selection (REGULUS-SPEC 18.12, 21.11):
    the head (name, DANGER, the factions), the three stat lines, the way
    there. `jfuel`: a run's jump tank (the tanks counting, F1): the last
    line of any other node ends GM_SHORT when the tank is short of the
    route (route_fuel) - drawn in the warning ink (18.20.1, 21.14; the top
    line says how many lanes the tank holds, gmap_top). `reach`: the
    scanner's (scan_reach). `facts`: the run's run_facts (21.14) - HERE and
    a VISITED node with a record show what is there, not the forecast.
    `intel` (21.15.6): the run's intel bytes - a HEARD node (IN_STATS,
    stamped) takes the scanned lines with its facts, its way 'HEARD  '.
    `atlas` (15.10.4): the run owns FUEL ATLAS (atlas_fuel)."""
    out = _node_info(g, visited, at, sel, reach, facts, intel, atlas)
    rf = None if jfuel is None else route_fuel(g, at, sel, jfuel)
    if rf is not None and rf[1]:
        out[4] += GM_SHORT
    return out


def heard(intel, sel):
    """(21.15.1) sel is HEARD: IN_STATS, stamped (IN_PEND clear)"""
    return intel is not None and intel[sel] & (IN_STATS | IN_PEND) == IN_STATS


def node_fact(visited, at, sel, facts=None, intel=None):
    """(21.14) The facts the scan shows for sel, or None (the forecast): HERE
    and a VISITED node, when the run has a record of it - and (21.15.6) a
    HEARD one."""
    if facts is None or (sel != at and sel not in visited and not heard(intel, sel)):
        return None
    import rrship as SH_
    return SH_.facts_get(facts, sel)


def _node_info(g, visited, at, sel, reach=FOG_SCAN_LANES, facts=None, intel=None, atlas=False):
    sc = scanned(g, visited, at, reach)
    if heard(intel, sel):
        sc = sc | {sel}
    L = next((l for a, b, l in g['lanes'] if {a, b} == {at, sel}), None)
    away = hops(g, at)[sel]
    toreg = hops(g, sel)[g['regulus']]
    fa = node_fact(visited, at, sel, facts, intel)
    if sel == at:
        return [scan_head(g, sel)] + scan_lines(g, sel, fa, atlas) + ['YOU ARE HERE  %d HOPS TO REGULUS' % toreg]
    if sel in sc:
        last = (('LANE %d  %d S  %d HOPS TO REGULUS' % (L, lane_secs(L), toreg)) if L else
                ('%s%d LANES AWAY  %d HOPS TO REGULUS' % (
                    'VISITED  ' if sel in visited else 'HEARD  ' if heard(intel, sel) else '',
                    away, toreg)))
        return [scan_head(g, sel)] + scan_lines(g, sel, fa, atlas) + [last]
    nm = 'REGULUS' if sel == g['regulus'] else 'UNSCANNED'
    return ['> %s  %d LANES AWAY' % (nm, away),
            'NO SCAN: BEYOND YOUR SCANNERS' if sel != g['regulus'] else 'THE GOAL', '', '',
            '%d HOPS TO REGULUS' % toreg]


# THE GALAXY MAP's text and keys as the guest has them (REGULUS-SPEC 18.19,
# Wave G5; SCR's rrgmap.inc equals these, t_regulus_galmap)
GM_KEYS = ('right', 'left', 'down', 'up', 'tab')


def gmap_top(g, at, jumps, jfuel=None):
    """The map's top line: the run's SEED (G-S15), where you are, lanes
    crossed - and, `jfuel` a run's jump tank with the tanks counting, its
    UNITS (27.4: '  JUMP FUEL n'; 21.14's '  FUEL FOR n LANES' until then)."""
    t = 'GALAXY %04X  %s  JUMPS %d' % (g['seed'] & 0xFFFF, g['nodes'][at]['name'], jumps)
    if jfuel is not None:
        t += '  JUMP FUEL %d' % jfuel
    return t


GMAP_FOOT = 'ARROWS LOOK  I INTEL  M SYSTEM  G BACK'
GMAP_FOOTI = 'ARROWS LOOK  I SCAN   M SYSTEM  G BACK'     # (21.15.6: the INTEL page's)


def gmap_foot(page=0):
    """The map's foot: the scan page's, or (page 1, 21.15.6) the INTEL
    page's - the same length. (Until the gates led to their own systems,
    18.25, a gate's CHOOSING form had 'ARROWS PICK  ENTER GO  ESC STAY'.)"""
    return GMAP_FOOTI if page else GMAP_FOOT


INTEL_CAP = 48          # (28.18.6) the INTEL page: an entry is begun at cell 48 at most


def intel_lines(g, gseed, visited, at, sel, intel, keys, run=None):
    """(21.15.6, 28.18.6) THE INTEL PAGE's lines 1 to 3 for sel, when its
    PRICES are the run's (here, visited, IN_PRICES) and its key is stamped
    - else 'PRICES NOT KNOWN', or 'NO MARKET': line 1 `MAKES` the goods the
    system makes (all its producers', rrship.key_trade's PRODUCES) in the
    goods' order, each with its lowest base ask at a station when one sells
    it (role_prices), as many as the line holds (an entry begun at cell
    INTEL_CAP at most), `MAKES  NOTHING` when none; line 2 `NEEDS` its
    NEEDED goods then `WANTS` its other WANTED ones, each with its highest
    base bid, `WANTS  NOTHING` when it demands none; line 3 the node's KNOWN
    sites in words (rrsite.known_words, 22.14) from `run`, the RUN block
    (blank without one). `keys`: the run's run_mkey, a word a node."""
    import rrship as SH_
    l3 = ''
    if run is not None:
        import rrsite
        l3 = rrsite.known_words(run, sel)
    known = sel == at or sel in visited or (intel is not None and intel[sel] & IN_PRICES)
    k = keys[sel] if keys is not None else 0
    if not known or not k & SH_.MK_VALID:
        return ['PRICES NOT KNOWN', '', l3]
    if run is None:                     # (28.7, C2: the prices are the run's
        return ['PRICES NOT KNOWN', '', l3]     # economy - key_trade - by role)
    t = SH_.key_trade(run, sel, k)
    if not any(st['market'] for st in t['stations']):
        return ['NO MARKET', '', l3]
    pr = SH_.role_prices(t)
    nm = {it: SH_.ITEMS[it]['name'] for it in SH_.TRADE_GOODS}
    l1 = 'MAKES  '
    for it in t['produces']:
        if len(l1) > INTEL_CAP:
            break
        a = pr.get(it, (None, None))[0]
        l1 += nm[it] + (' %d' % a if a else '') + '  '
    if not t['produces']:
        l1 += 'NOTHING'
    l2 = ''
    order = SH_.TRADE_GOODS.index
    for word, goods in (('NEEDS  ', sorted(t['needed'], key=order)),
                        ('WANTS  ', sorted((d for d in t['demands'] if d not in t['needed']), key=order))):
        if goods:
            l2 += word + ''.join(nm[it] + (' %d' % pr[it][1] if pr[it][1] else '') + '  ' for it in goods)
    return [l1, l2 or 'WANTS  NOTHING', l3]


def beacon_read(g, gseed, here, visited, intel):
    """(21.15.9, 22.14) S on a system's BEACON (not a site's, not jammed):
    once a node (IN_BEACON in here's intel byte), `stats near 1` granted ->
    (the node charted or None, NAV owes a generation)"""
    if intel[here] & IN_BEACON:
        return None, False
    intel[here] |= IN_BEACON
    n = intel_pick(g, gseed, here, IN_NEAR << 5 | 1, IN_STATS, visited, intel)
    if n is None:
        return None, False
    return n, intel_grant(n, IN_STATS, here, visited, intel)


def gmap_step(g, at, sel, key):
    """An arrow or Tab on the map -> the new selection. The candidates are
    every node, in index order (the map is for planning: 18.25). Tab: the
    one after sel, wrapping. An arrow: the candidate ahead of sel that way
    (along > 0) with the least along + 2 |across|, the earlier on a tie;
    none: sel stays."""
    cand = list(range(len(g['nodes'])))
    if key == 'tab':
        return cand[(cand.index(sel) + 1) % len(cand)] if sel in cand else cand[0]
    s = g['nodes'][sel]
    best = None
    for k, c in enumerate(cand):
        if c == sel:
            continue
        dx, dy = g['nodes'][c]['x'] - s['x'], g['nodes'][c]['y'] - s['y']
        along, across = {'right': (dx, dy), 'left': (-dx, dy), 'down': (dy, dx), 'up': (-dy, dx)}[key]
        if along <= 0:
            continue
        sc = along + 2 * abs(across)
        if best is None or sc < best[0]:
            best = (sc, c)
    return sel if best is None else best[1]


def gate_node(g, at, gate_name):
    """The neighbour of `at` a gate named '>NAME' leads to (node_context
    names it '>' + the far node's name, 8 characters), or None."""
    if not gate_name.startswith('>'):
        return None
    for j in g['nodes'][at]['nb']:
        if ('>' + g['nodes'][j]['name'])[:8] == gate_name[:8]:
            return j
    return None


def gmap_start(g, at):
    """Where the map's selection starts: here."""
    return at


def gate_dock_text(g, at, gate_name, jfuel=None):
    """THE DOCK OFFER at a run's gate (18.25): the entry's text - where the
    gate goes, the lane's transit, and that you FLY THROUGH it (the ring is
    the way in; the galaxy map no longer starts a jump). `jfuel`: a run's
    jump tank (F1, 18.20.1): then the lane's cost - 'IT TAKES 10 JUMP FUEL
    OF YOUR 30.', 'THE LAST LANE YOUR TANK HOLDS.' when it leaves less than a
    lane, or 'YOU HAVE NOT THE JUMP FUEL: THE RING WILL NOT TAKE YOU.'
    None: no run's gate (17.10's placeholder text stands)."""
    j = gate_node(g, at, gate_name)
    if j is None:
        return None
    t = 'THIS GATE LEADS TO %s, A %d S LANE. FLY THROUGH ITS RING TO ENTER IT.' % (
        g['nodes'][j]['name'], lane_secs(lane_len(g, at, j)))
    if jfuel is not None:
        t += gate_fuel_text(jfuel, cost_ab(g, at, j))
    return t


def gate_fuel_text(jfuel, c):
    """The gate's page's fuel sentence (27.4) for a jump tank of `jfuel` and
    the gate's lane's cost c: short of it, the ring refuses; else what it
    takes of the tank, and - nothing left after it - the last lane."""
    if jfuel < c:
        return ' YOU HAVE NOT THE JUMP FUEL: THE RING WILL NOT TAKE YOU.'
    t = ' IT TAKES %d JUMP FUEL OF YOUR %d.' % (c, jfuel)
    if jfuel == c:
        t += ' THE LAST LANE YOUR TANK HOLDS.'
    return t


def check_gate_lanes(g, systems=None):
    """'' or why item A of 18.25 fails for some node of galaxy g: each gate
    of a node's system leads to a DISTINCT neighbour (gate_node), the gates
    cover every lane, and the system at the far end has the gate a lane
    ARRIVES at - named for this node, leading back here (rrnav.lane_arrive
    finds it by that name), so the way back is through it."""
    sys_ = systems if systems is not None else {}
    for i, nd in enumerate(g['nodes']):
        if i not in sys_:
            sys_[i] = generate(node_context(g, i))
    for i, nd in enumerate(g['nodes']):
        to = [gate_node(g, i, p['name']) for p in sys_[i]['pois'] if p['kind'] == N.K_GATE]
        if None in to or len(set(to)) != len(to) or sorted(to) != sorted(nd['nb']):
            return 'node %d: its gates lead to %r, its lanes to %r' % (i, to, nd['nb'])
        for j in to:
            want = ('>' + nd['name'])[:8]
            back = [p for p in sys_[j]['pois'] if p['kind'] == N.K_GATE and p['name'] == want]
            if len(back) != 1 or gate_node(g, j, want) != i:
                return 'node %d -> %d: the far system has %d gates named %s' % (i, j, len(back), want)
    return ''


def galaxy_map(g, ad, visited, at, sel):
    """THE GALAXY MAP (G): every node and lane; the scan of what is in
    reach (FOG_SCAN_LANES), visited systems and REGULUS named; where you
    are, the selection, the info lines. Screen pixels, scaled for the PNG.
    -> (Canvas, primitive counts)"""
    sw, sh = T.ADAPTERS[ad]['screen']
    kx, ky = T.ADAPTERS[ad]['png_scale']
    col = GPAL[ad]
    herc = ad == 'herc'
    k = 2 if herc else 1                        # map scale
    tk = 2 if herc else 1                       # text scale
    ox, oy = (8, 22) if herc else (4, 11)
    cv = N.Canvas(sw, sh, col['bg'])
    cnt = dict(lines=0, lpix=0, dots=0, glyphs=0)
    sc = scanned(g, visited, at)
    near = set(g['nodes'][at]['nb'])

    def txt(x, y, s, c):
        cnt['glyphs'] += len(s.rstrip())
        return cv.text(x, y, s, c, tk)

    def xy(i):
        nd = g['nodes'][i]
        return ox + nd['x'] * k, oy + nd['y'] * k
    txt(2, 2, 'GALAXY %04X   RUN  JUMPS %d' % (g['seed'], len(visited) - 1), col['text'])
    # every lane: the current system's solid and bright (the ones you can
    # take), the selected one hot, a lane you flew solid, the rest dotted dim
    for a, b, L in g['lanes']:
        if {a, b} == {at, sel}:
            c, dash = col['hot'], 0
        elif at in (a, b):
            c, dash = col['lane'], 0
        elif a in visited and b in visited:
            c, dash = col['lane'], 2
        else:
            c, dash = col['dim'], 2
        (x0, y0), (x1, y1) = xy(a), xy(b)
        cv.line(x0, y0, x1, y1, c, dash=dash)
        cnt['lines'] += 1
        cnt['lpix'] += max(abs(x1 - x0), abs(y1 - y0)) + 1
    for i, nd in enumerate(g['nodes']):
        x, y = xy(i)
        c = col['tier'][nd['tier']] if i in sc else col['dim']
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
        elif i in sc:
            for d in range(-k, k + 1):
                cv.set(x + d, y - k, c)
                cv.set(x + d, y + k, c)
                cv.set(x - k, y + d, c)
                cv.set(x + k, y + d, c)
        else:
            if ad == 'cga':             # unscanned: CGA has no dim ink - a small plus
                for d in (-1, 0, 1):
                    cv.set(x + d, y, c)
                    cv.set(x, y + d, c)
            else:                       # ...elsewhere a dim block
                cv.rect(x - k, y - k, 2 * k + 1, 2 * k + 1, c)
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
        named = (i in sc and (herc or i in (at, sel) or i in near or i in visited)) or i == g['regulus']
        if named:
            txt(x + 4 * k, y - 2 * k, nd['name'], col['text'] if i in (at, sel) else col['sub'])
    info = node_info(g, visited, at, sel)
    info.append(GMAP_FOOT)
    if herc:
        lx = ox + 256 * 2 + 12
        y = oy
        for i, s in enumerate(info[:-1]):
            for part in s.split('  '):
                txt(lx, y, part, col['text'] if i < 2 else col['sub'])
                y += 7 * tk
            y += 4 * tk
        y += 6 * tk
        txt(lx, y, 'SCANNED', col['sub'])
        y += 9 * tk
        for i in sorted(sc, key=lambda i: g['nodes'][i]['x']):
            if y > sh - 20 * tk:
                break
            m = '+' if i == at else '>' if i == sel else '*' if i in visited else ' '
            txt(lx, y, '%s%-8s T%d' % (m, g['nodes'][i]['name'], g['nodes'][i]['tier'] + 1),
                col['text'] if i in (at, sel) else col['sub'])
            y += 7 * tk
        txt(8, sh - 8 * tk, info[-1], col['sub'])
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


# THE LANE'S DIGIT (REGULUS-SPEC 27.4; SCR's rrgmap.inc): each lane's
# cost_ab drawn by it on the galaxy map - the small font's 4 x 6 cell on
# CGA and mode 0Dh, the kernel's 8 x 8 on Hercules - at the first of 1/2,
# 3/8, 5/8 of the way from the lower-numbered node whose cell, snapped to
# the text grid and grown by a pixel, meets no node's box and no digit
# placed before it - the lanes in the guest's order, each node's lanes (its
# record's slots: g['lanes'] order) to a higher node. None free: no digit.
GL_GEOM = {'cga': dict(ox=4, oy=11, k=0, cw=4, ch=6),        # (nv_gopen's layout)
           'herc': dict(ox=8, oy=22, k=1, cw=8, ch=8)}
GL_GEOM['planar16'] = GL_GEOM['cga']
GL_BOX = 4              # a node's box: the selection square, +-4 (x2 Hercules,
#                         and a pixel right: nv_gdots' doubled dots)
GL_FRAC = ((1, 2), (3, 8), (5, 8))
LABEL_MIN = 95          # (27.4) % of lanes that must get a digit (the host check): 98
#                         proposed; measured 95.6% on CGA (the 9 x 9 boxes leave a short
#                         lane no room) and 98.0% on Hercules over galaxies 1-2,000


def gl_node_box(g, i, ad):
    """Node i's box on adapter ad's map -> (x0, y0, x1, y1), inclusive."""
    m = GL_GEOM[ad]
    nd = g['nodes'][i]
    x, y, b = m['ox'] + (nd['x'] << m['k']), m['oy'] + (nd['y'] << m['k']), GL_BOX << m['k']
    return x - b, y - b, x + b + m['k'], y + b


def lane_labels(g, ad='cga'):
    """Every lane's digit cell (27.4) -> {(a, b): (x, y) the cell's top-left
    or None}, a < b. The guest works it out once when the map opens."""
    m = GL_GEOM[ad]
    cw, ch, k = m['cw'], m['ch'], m['k']
    boxes = [gl_node_box(g, i, ad) for i in range(len(g['nodes']))]
    placed, out = [], {}

    def hits(c, r):
        return not (c[2] < r[0] or r[2] < c[0] or c[3] < r[1] or r[3] < c[1])
    for a, b in [(i, j) for i, nd in enumerate(g['nodes']) for j in nd['nb'] if j > i]:
        na, nb = g['nodes'][a], g['nodes'][b]
        ax, ay = m['ox'] + (na['x'] << k), m['oy'] + (na['y'] << k)
        bx, by = m['ox'] + (nb['x'] << k), m['oy'] + (nb['y'] << k)
        out[(a, b)] = None
        for num, den in GL_FRAC:
            px = ax + (bx - ax) * num // den
            py = ay + (by - ay) * num // den
            x0 = px & ~(cw - 1)                 # the cell column holding the point
            y0 = py - ch // 2
            c = (x0 - 1, y0 - 1, x0 + cw, y0 + ch)      # grown by a pixel
            if any(hits(c, r) for r in boxes) or any(hits(c, r) for r in placed):
                continue
            placed.append((x0, y0, x0 + cw - 1, y0 + ch - 1))
            out[(a, b)] = (x0, y0)
            break
    return out


def lane_label(g, a, b, ad='cga'):
    """(27.4) the lane a-b's digit cell's top-left, or None."""
    return lane_labels(g, ad)[(min(a, b), max(a, b))]


def label_check(n=2000, ads=('cga', 'herc'), red=False):
    """(27.4's host check) over galaxies 1..n: every digit's cell inside the
    map, none on a node's box, none on another digit, and the share of lanes
    with a digit at least LABEL_MIN. `red`: the node box test off - must
    fail. -> (bad [(gseed, ad, why)], placed %, by adapter)"""
    global GL_BOX
    keep = GL_BOX
    if red:
        GL_BOX = -99                    # (a box that holds nothing)
    bad, got, tot = [], {ad: 0 for ad in ads}, {ad: 0 for ad in ads}
    try:
        for gs in range(1, n + 1):
            g = galaxy(gs)
            for ad in ads:
                m = GL_GEOM[ad]
                lab = lane_labels(g, ad)
                GL_BOX = keep
                boxes = [gl_node_box(g, i, ad) for i in range(len(g['nodes']))]
                if red:
                    GL_BOX = -99
                cells = []
                for (a, b), c in lab.items():
                    tot[ad] += 1
                    if c is None:
                        continue
                    got[ad] += 1
                    r = (c[0], c[1], c[0] + m['cw'] - 1, c[1] + m['ch'] - 1)
                    if not (m['ox'] <= r[0] and r[2] < m['ox'] + (256 << m['k'])
                            and m['oy'] <= r[1] and r[3] < m['oy'] + (128 << m['k'])):
                        bad.append((gs, ad, 'lane %d-%d: the cell is off the map' % (a, b)))
                    for i, bx in enumerate(boxes):
                        if not (r[2] < bx[0] or bx[2] < r[0] or r[3] < bx[1] or bx[3] < r[1]):
                            bad.append((gs, ad, 'lane %d-%d: the cell is on node %d' % (a, b, i)))
                    for q in cells:
                        if not (r[2] < q[0] or q[2] < r[0] or r[3] < q[1] or q[3] < r[1]):
                            bad.append((gs, ad, 'lane %d-%d: the cell is on another digit' % (a, b)))
                    cells.append(r)
    finally:
        GL_BOX = keep
    pct = {ad: 100.0 * got[ad] / max(1, tot[ad]) for ad in ads}
    for ad in ads:
        if pct[ad] < LABEL_MIN:
            bad.append((0, ad, 'only %.1f%% of lanes have a digit (LABEL_MIN %d)' % (pct[ad], LABEL_MIN)))
    return bad, pct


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


def pics(out, only=('systems', 'galaxy', 'lane'), lanes=('W1', 'W1b', 'W1c', 'W2', 'W3'), gif_frames=64):
    os.makedirs(out, exist_ok=True)
    made = []

    def save(cv, name):
        path = os.path.join(out, name)
        cv.save(path)
        made.append(path)
        return path
    # 1. generated systems beside KESTREL, both map adapters
    seeds = SAMPLE_SEEDS
    for ad in ('cga', 'herc') if 'systems' in only else ():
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
    for gs in GAL_SEEDS if 'galaxy' in only else ():
        gx = galaxy(gs)
        path, visited = run_state(gx)
        at = path[-1]
        dreg = hops(gx, gx['regulus'])
        sel = min(gx['nodes'][at]['nb'], key=lambda v: (dreg[v], v))
        far = max(range(len(gx['nodes'])), key=lambda v: (hops(gx, at)[v], -v))
        for ad in ('cga', 'herc', 'planar16'):
            cv, cnt = galaxy_map(gx, ad, visited, at, sel)
            save(cv, 'galaxy_%04x_%s.png' % (gs, ad))
            # the selection on an unscanned node
            cv, cnt = galaxy_map(gx, ad, visited, at, far)
            save(cv, 'galaxy_%04x_%s_look.png' % (gs, ad))
        # and the whole graph, every node scanned (the designer's view)
        cv, _ = galaxy_map(gx, 'planar16', set(range(len(gx['nodes']))), at, sel)
        save(cv, 'galaxy_%04x_all.png' % gs)
    # 3. wormspace: three options, 8-frame strips and GIFs; the arrival
    if 'lane' not in only:
        return made
    gx = galaxy(GAL_SEEDS[0])
    path, visited = run_state(gx)
    dest = path[-1]
    sy = generate(node_context(gx, dest))
    gate = next(i for i, p in enumerate(sy['pois'])
                if p['kind'] == N.K_GATE and p['name'][1:] == gx['nodes'][path[-2]]['name'][:7])
    for ad in ('cga', 'herc', 'planar16'):
        for opt in lanes:
            dust, seed, old = N.scatter(ad, 12), 0xACE1, None
            frames = []
            for k in range(gif_frames):
                sc, mk, ln, dust, seed, old = lane_frame(opt, ad, k, gif_frames, dust, seed, old)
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


AREA_CYC_MAX = N.AREA_CYC_MAX    # REGULUS-SPEC 18.8.2: the area build's
#                         work, one bound for KESTREL (84k) and every generated
#                         system (worst 219k over 2,000 SETUP seeds with the
#                         local forms, 18.8.2 (c), 2026-12-08)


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
    # (rrnav asserts KESTREL's under 120k; 7 of 2,000 generated systems
    # pass that, to 140k: REGULUS-SPEC 18.8.2 moves both to AREA_CYC_MAX)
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
                        # (REGULUS-SPEC 18.8.2: rrnav's group 6 allows
                        # 2 sqrt(d0), one su of error; jump_pos floors each
                        # axis, so the bound is the floor's, 2 sqrt(3)
                        # sqrt(d0). Over 2,449 systems 454 samples pass
                        # rrnav's, none this one (worst 2.81 sqrt(d0)), every
                        # one 71 degrees or more off the line: out of view)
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


def record_session(seed, flight=11, ticks=2500, tier=1, ctx=None):
    """A GENERATED SYSTEM's recording, made the way prove_system's group 12
    makes one (a fuzz session of waits, turns, thrust, N, Tab and J, seeded
    by the system's seed): tests/regulus/gen-SEED-sFLIGHT.rrc is this, and
    t_regulus_sim regenerates it by its name -> (the .RRC bytes, the events
    seen). ctx: another context (regulus_context(): SETUP's REGULUS)"""
    import random
    sy = generate(ctx or context(seed, tier=tier))
    rnd = random.Random(seed)
    fl = N.new_flight(sy, seed=flight)
    start = S.unpack_start(S.pack_start(fl))
    words, seen = [], set()
    while len(words) < ticks:
        r = rnd.random()
        inp, cnt = ((0, rnd.randrange(1, 50)) if r < 0.3 else
                    (rnd.choice([1, 2, 4, 8, 0x40, 0x100]), rnd.randrange(1, 30)) if r < 0.5 else
                    (0x1000, 1) if r < 0.58 else (0x0400, 1) if r < 0.78 else (0x2000, 1))
        for _ in range(cnt):
            o, ev = N.nav_tick(fl, sy, inp)
            if ev.event:
                seen.add(ev.event[0])
            S.tick(fl, o)
            words.append(o)
    data, _ = N._with_nav(sy, S.record, start, words[:ticks], scenario=0xFF,
                          sysrec=system_bytes(sy))     # (18.3's head: GENVER)
    return data, seen


def play_generated(data, events=None):
    """Replays a SYSTEM flight's .RRC whose record a GENVER generated: the
    record rides in the file (17.14), so the replay needs no generator - but
    it CAN check it: regenerating from the head's seed, tier and rule set
    must give the same bytes (a different GENVER is not an error: the file's
    own record is the truth)."""
    h = S.parse_rrc(data)
    rec = bytes(h['sysrec'])
    sy = parse_record(rec)
    if rec[9] == GENVER and sy.get('standalone'):
        dyson = sy['pois'] and (sy['pois'][0].get('form', 0) & 15) == N.FORM_DYSON
        again = system_bytes(generate(regulus_context(sy['seed']) if dyson   # (18.26.5:
                                      else context(sy['seed'], tier=rec[13])))  # SETUP's REGULUS)
        if again != rec:
            return False, 'the record is not the one GENVER %d gives seed %d' % (GENVER, sy['seed']), None
    return N._with_nav(sy, S.play, data, events=events)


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
        x, y, z, kind, r, ink, aux, f, zb, ia, par, _n, form = struct.unpack_from('<hhbBHBBBBBBBB', rec, at)
        name = rec[nm_at + 8 * i:nm_at + 8 * i + 8].rstrip(b'\0').decode()
        body = kind in N.BODIES
        mat, sh = inv[ink] if body else ('steel', 5)
        pois.append(N.poi(name, kind, x, y, z, r=r, mat=mat, shade=sh, ia=ia,
                          parent=None if par == 0xFF else par, faction=f,
                          model=0 if body else ink, aux=aux, form=form))
        if not body and aux & 15:           # (22.3) a SITE: byte 11 its id
            pois[-1]['sid'] = zb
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
              danger=danger, enc=enc, encs=encs, genver=genver, tier=tier, faction=fac, ruleset=0, fuel=rs,
              sfacts=ver, standalone=all(p['kind'] != N.K_GATE or p['name'] in ('LANEGATE', 'FARGATE') for p in pois))
    return sy


TEXT_PART_NOW = 3900            # the TEXT part less the templates (REGULUS-SPEC
#                                 17.13; 5,629 with GENVER 5's 1,729, 2026-12-08)
TEXT_PART_MAX = 5632            # ...its ceiling: rrtext's MAXSIZE

# THE OWNER'S DECISIONS (REGULUS-GALAXY-PLAN 13) and the plan's numbers,
# each a constant: `rrgal.py tunables`
TUNABLES = [
    ('GENVER', GENVER, 'the generator version in the record head; any change to any seed\'s output bumps it'),
    ('RULESET', RULESET, 'the rule set: 0 = what exists today'),
    ('MAX_TRIES', MAX_TRIES, 'attempts before the fallback layout'),
    ('NAME_MID_ODDS', NAME_MID_ODDS, 'of 256: a middle syllable (Q9: generated names, tuned)'),
    ('LANE_PICK', LANE_PICK, 'the transit (Q6: W1, bent less)'),
    ('LANE_SQ', LANE_SQ, 'the tunnel\'s squares (7 + the glare = RRSNX_MAXMARK 8)'),
    ('LANE_BEND', LANE_BEND, 'of 256 of the nesting limit (Q6: "bend slightly less")'),
    ('LANE_TURN', LANE_TURN, '1/256 turn a frame: the bend turning'),
    ('LANE_FAR_HALF', LANE_FAR_HALF, 'rows: the farthest square'),
    ('LANE_ABORT', 0, 'Q7: no abort inside a lane ("No, not needed")'),
    ('FOG_SCAN_LANES', FOG_SCAN_LANES, 'Q2: every node and lane shown; a scan this many lanes out'),
    ('KEY_SYSMAP', 'M', 'Q4: M opens and closes the system map; from the galaxy map, switches'),
    ('KEY_GALMAP', 'G', 'Q4: G opens and closes the galaxy map; from the system map, switches'),
    ('SAVE_ON_EXIT', 1, 'Q5: the run is saved at the return door when the game is left'),
    ('SAVE_NOW', 'F9 ON THE GALAXY MAP', 'Q5: save now, by a return door (proposal)'),
    ('DEATH_DELETES', 1, 'Q5: death deletes the save (proposal: still open)'),
    ('G_SEED_BITS', 16, 'Q1: the galaxy seed (as recommended, not confirmed)'),
    ('LANE_EVENT', 'EVT_SYSREC', 'Q3: a lane in a recording carries the record (as recommended)'),
    ('TIER_FROM', 'COLUMN', 'Q8: a node\'s tier is its column (as recommended)'),
]


def selfcheck(nseeds=200, ngal=64):
    t0 = time.time()
    n = 0
    # 1. KESTREL is unchanged through this file's record and its parser
    kb = system_bytes(dict(N.KESTREL))
    assert kb == N.system_bytes(N.KESTREL), 'GENVER 0, tier 0: KESTREL byte for byte'
    assert system_bytes(parse_record(kb)) == kb
    n += 1
    # 1b. GENVER 2's picks: every model the rule can pick draws at or under
    #     the built-in station's cost at the dock (18.7), the gate exempt;
    #     and the rule's red arm - rock1 (16) is over it
    picks, base = pickable()
    bad = [p[1] for p in picks if not p[4]]
    assert not bad, 'a pickable model over the station\'s cost: %s' % bad
    assert set(p[0] for p in picks) >= {3, 17, 18, 19, 21, 22, 23, 24, 25, 27, 28}
    import rrprops as _P
    assert any(m > bm or w > bw for (m, w), (bm, bw) in
               zip([_P.stats('rock1', ad)[:2] for ad in ('cga', 'herc', 'planar16')], base)), \
        'rock1 is the ceiling\'s red arm: over the station somewhere'
    n += 1
    # 1c. G-S7: every node's gates of a few galaxies at their lanes'
    #     bearings, named for where they lead
    #     and each leads to its own neighbour, the far system holding the
    #     gate back (18.25: a gate leads to the system it goes to)
    for gs in range(max(2, ngal // 8)):
        gx = galaxy(gs * 977 + 5)
        why = check_placement(gx) or check_gate_lanes(gx)
        assert not why, 'G-S7: ' + why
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
            hail_text(sy, i)
    n += 1
    # 6. the galaxy: deterministic, connected, planar, degree <= 4, at
    #    least G_MINHOPS from home to Regulus, every node's system generated
    #    with its gates at its lanes, and each lane's two gates name each
    #    other
    gst = dict(nodes=[], loops=[], dead=[], hops=[], tries=[], cyc=[])
    for gs in range(0, ngal * 997, 997):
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
        if gs < max(1, ngal // 8) * 997:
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
    # 8. the owner's decisions that are numbers (REGULUS-GALAXY-PLAN 13):
    #    the tunnel's squares stay inside one another on every adapter, in
    #    the packet's 8 markers; names obey their rules over 2,000 draws; the
    #    templates fit the TEXT part; the fog scans exactly the lane's reach
    for ad in ('cga', 'herc', 'planar16'):
        bad, _ = lane_nested(LANE_PICK, ad, 64)
        assert bad == 0, (ad, bad)
        _, marks, _, _, _, _ = lane_frame(LANE_PICK, ad, 0, 64, N.scatter(ad, 12), 0xACE1, None)
        assert len(marks) <= 8
    st_ = Stream(0x5EED)
    for _ in range(2000):
        nm = make_name(st_, (), 8)
        assert nm[0] == 'X' or name_ok(nm, (), 8), nm
    assert TEXT_PART_NOW + template_bytes() <= TEXT_PART_MAX, template_bytes()
    gx = galaxy(GAL_SEEDS[0])
    path, visited = run_state(gx)
    sc = scanned(gx, {path[0]}, path[0])
    assert sc == {path[0]} | set(gx['nodes'][path[0]]['nb'])
    n += 1
    # 7. the RUN block fits STATE's reservation
    lay, total = run_layout()
    assert total <= RUN_MAX, total
    assert len(galaxy_bytes(galaxy(GAL_SEEDS[0]))) <= 16 * 32
    assert (run_at('run_gal', 2), run_at('run_nodes', 2), run_at('run_names', 2), run_at(RUN_KEPT, 2),
            run_at('run_stage', 2), run_at('run_work', 2)) == (22, 138, 394, 650, 666, 1178)
    # ...and v3's (REGULUS-SPEC 19.6; RR_ABI 53: the ship record v4's 40
    # bytes and the ARMOURY): the head's 26 bytes where they were, the saved
    # part 276 (RR_ABI 88: the ARMOURY's rounds), the whole 1,876 under RUN_MAX
    # (RR_ABI 104: the stations' records 36, the place and the system's pods - the saved part 362)
    # (RR_ABI 110: the facts of the systems seen, 48 - the saved part 410; RR_ABI 113:
    # the sites 80, the intel 32, the market keys 64 - the saved part 586;
    # RR_ABI 130: the BEEN-AT words 64 - 650)
    assert run_layout(3)[1] == 2608 <= RUN_MAX     # (RR_ABI 115: the sites' digest, 64; 149: the talks' costs, 4;
    #                                                167: the trade records 64, the stations' kinds 32;
    #                                                173: the lanes' jump fuel, 32; 176: run_mnear, 32;
    #                                                180: the boards' taken rows, 18; 181: run_mplan, 32)
    assert [run_at(f, 3) for f in ('run_gal', 'run_ship', 'run_credits', 'run_bg', 'run_intro', 'run_hold',
                                   'run_perks', 'run_loot', 'run_stns', 'run_tflags', 'run_armoury',
                                   'run_place', 'run_pods', 'run_facts', 'run_sites', 'run_intel',
                                   'run_mkey', 'run_vmap', 'run_msn', 'run_talkx', 'run_trade', 'run_mkind',
                                   'run_mnear', 'run_mplan', 'run_nodes', 'run_lane',
                                   'run_dstat', 'run_sdig', 'run_pmeet', 'run_pknown',
                                   'run_pguar', 'run_pgsel', 'run_hooks', 'run_lcost', 'run_bmask')] == [
                                       22, 26, 66, 70, 71, 72, 136, 140, 204, 276, 284, 324, 332, 362, 410,
                                       490, 522, 586, 650, 730, 734, 798, 830, 880, 912, 1424, 2464, 2512,
                                       279, 280, 281, 282, 283, 2576, 862]
    # (RR_ABI 114: the SITES built in the table at 410)
    g, blk, rec = new_run(GAL_SEEDS[0])
    assert len(blk) == run_at(RUN_KEPT) == 1424 and blk[:2] == b'RN' and rec[13] == 0 and rec[14] == g['nodes'][g['home']]['faction']
    n += 1
    # 9. the save (19.7, the slot file rrship's): a run saved in a slot loads
    #    back; any one byte changed refuses that slot alone; death pays once;
    #    CONTINUE regenerates the same run
    import rrship as R
    meta = R.meta_new()
    f = bytearray(save_slot(None, 3, blk[:R.RUN_SAVED] + bytes(len(blk) - R.RUN_SAVED), meta)[3])
    sh0 = run_at('run_ship')
    f[R.SL_RUN + sh0:R.SL_RUN + sh0 + R.SHIP_SIZE] = R.ship_pack(R.ship_fresh(0))
    struct.pack_into('<H', f, R.SL_SUM, R.rol_sum(f, R.SL_SUM))
    sl = load_slots({3: bytes(f)})
    assert [w for w, _ in sl] == [R.SW_EMPTY] * 2 + [R.SW_OK] + [R.SW_EMPTY] * 6, sl
    r = sl[2][1]
    assert r['state'] == RS_LIVE and continue_block(r)[:22] == blk[:22]
    assert continue_run(r)[2] == rec
    for k in range(0, R.SL_SIZE, 37):
        if k == 5:                  # (the slot byte: the file's, 19.7.4)
            continue
        bad = bytearray(f)
        bad[k] ^= 0x10
        assert [w for w, _ in load_slots({3: bytes(bad)})] == [R.SW_EMPTY] * 2 + [R.SW_BAD] + [R.SW_EMPTY] * 6, k
    e = R.run_end(r, R.SS_KILLED)
    w2, r2 = R.load_slot(e, 3)
    assert w2 == R.SW_OK and r2['meta']['deaths'] == 1 and continue_block(r2) is None
    n += 1
    print('rrgal selfcheck: %d groups passed in %.0f s (%d generated systems proved by rrnav, %d of them '
          'deep: odds and nav_tick replay; worst area %d cycles, at most %d POIs in view, %d twins; '
          'generator worst %d cycles, record worst %d bytes, %.1f%% attempts refused; %d galaxies: '
          '%d..%d nodes, %d..%d loops, %d..%d dead ends, %d..%d hops to Regulus, worst %d cycles; '
          'RUN block %d of %d bytes)'
          % (n, time.time() - t0, nseeds, deep_n, worst['area_cyc'], worst['inview'], worst['twins'],
             st['cyc_max'], st['size_max'], 100 * st['rej_rate'], ngal, min(gst['nodes']), max(gst['nodes']),
             min(gst['loops']), max(gst['loops']), min(gst['dead']), max(gst['dead']),
             min(gst['hops']), max(gst['hops']), max(gst['cyc']), total, RUN_MAX))


def names_tables():
    """build/rrgen/rrnamet.inc's lines: make_name's constants and tables
    (REGULUS-SPEC 18.6), shared by NAV's generator and SHL's SETUP (18.26.5)
    through apps/regulus/rrname.inc."""
    L = ['; rrnamet.inc - GENERATED by tools/rrgal.py --emit. REGULUS-SPEC 18.6, 18.26.5.']

    def eq(name, v):
        L.append('%-18s equ %d' % (name, v))

    def db(label, vals, per=16):
        L.append(label + ':')
        vals = list(vals)
        for k in range(0, len(vals), per):
            L.append('    db ' + ', '.join(str(v) for v in vals[k:k + per]))
    eq('RG_NAME_TRIES', NAME_TRIES)
    eq('RG_NAME_MID', NAME_MID_ODDS)
    eq('RG_NAME_XOR', NAME_XOR)
    def syl(label, lst, w):
        assert all(len(s) <= w for s in lst)
        db(label, [c for s in lst for c in s.encode().ljust(w, b'\0')], w * 4)
    assert len(SYL_HEAD) == 32 and len(SYL_MID) == 16 and len(SYL_TAIL) == 32
    syl('rg_shead', SYL_HEAD, 3)
    syl('rg_smid', SYL_MID, 2)
    syl('rg_stail', SYL_TAIL, 3)
    # BLOCK, by first letter: 26 offsets from rg_block into the word lists,
    # each word NUL-terminated (its first letter left out), a list ending 0
    blob = bytearray()
    idx = []
    for c in range(26):
        idx.append(len(blob))
        for w in sorted(b for b in BLOCK if ord(b[0]) - 65 == c):
            blob += w[1:].encode() + b'\0'
        blob.append(0xFF)
    assert len(blob) < 256
    db('rg_blkix', idx, 13)
    db('rg_block', blob, 16)
    return L


def emit_tables(outdir):
    """build/rrgen/rrgent.inc: rule set 0's tables and the generator's
    constants as NASM source, for NAV's rrgen.inc (REGULUS-SPEC 18.5, 18.13).
    GENERATED, never committed, never hand-copied: a table row changed here
    is the guest's on the next `make regulus` (and a new GENVER, 18.3)."""
    import rrmodel as RM
    RM.refuse_empty(set(STATION_MODEL) | set(FACTION_STATION) | set(DERELICT_MODEL) |
                    {v for k in KIND_MODEL for v in KIND_MODEL[k]}, "rule set %d" % RULESET)
    os.makedirs(outdir, exist_ok=True)
    L = ['; rrgent.inc - GENERATED by tools/rrgal.py --emit. REGULUS-SPEC 18. Rule set %d.' % RULESET]

    def eq(name, v, why=''):
        L.append('%-18s equ %-6d%s' % (name, v, ('  ; ' + why) if why else ''))

    def db(label, vals, per=16):
        L.append(label + ':')
        vals = list(vals)
        for k in range(0, len(vals), per):
            L.append('    db ' + ', '.join(str(v) for v in vals[k:k + per]))

    eq('RG_GENVER', GENVER, 'byte 9 of the record head')
    eq('RG_RULESET', RULESET, 'byte 15')
    eq('RG_MAX_TRIES', MAX_TRIES)
    eq('RG_NTIER', len(TIERS))
    eq('RG_NBAND', len(BANDS))
    eq('RG_SUN_RLO', SUN_R[0])
    eq('RG_SUN_RN', SUN_R[1] - SUN_R[0] + 1)
    eq('RG_SUN_SLO', SUN_SHADE[0])
    eq('RG_SUN_SN', SUN_SHADE[1] - SUN_SHADE[0] + 1)
    eq('RG_SUN_INK', N.T.ink(N.T.MAT['sun'], 0))
    eq('RG_NEB_INK', N.T.ink(N.T.MAT['steel'], 5), 'a nebula: N.poi\'s default material')
    eq('RG_GATE_LO', GATE_R[0] >> 4)
    eq('RG_GATE_N', (GATE_R[1] >> 4) - (GATE_R[0] >> 4) + 1)
    eq('RG_NEB_LO', NEB_R[0] >> 6)
    eq('RG_NEB_N', (NEB_R[1] >> 6) - (NEB_R[0] >> 6) + 1)
    eq('RG_SEP_LOCAL', SEP_LOCAL)
    eq('RG_SEP_BODY', SEP_BODY)
    eq('RG_SEP_LB', SEP_LB)
    eq('RG_NOWN', len(OWN_FACTIONS))
    for nm, lst in (('ST', STATION_WORDS), ('BELT', BELT_WORDS), ('NEB', NEB_WORDS), ('WRK', WRECK_WORDS),
                    ('CMT', COMET_WORDS)):
        eq('RG_NW%s' % nm, len(lst))
    eq('RG_MAXPOI', MAX_POI_GEN, 'the comet (7c) only while the record has room')
    # TIERS: 14 bytes a row
    TCOLS = ['pl0', 'pl1', 'st0', 'st1', 'belt', 'neb', 'beacon', 'wreck', 'd_open', 'd_ring',
             'd_lane', 'd_patrol', 'd_inner', 'shift', 'xstar', 'xplanet', 'xbelt', 'xwreck',
             'comet', 'gal']
    for k, c in enumerate(TCOLS):
        eq('RGT_%s' % c.upper(), k)
    eq('RGT_SIZE', len(TCOLS))
    rows = []
    for t in TIERS:
        rows += [t['pl'][0], t['pl'][1], t['st'][0], t['st'][1], t['belt'], t['neb'], t['beacon'],
                 t['wreck'], t['d_open'], t['d_ring'], t['d_lane'], t['d_patrol'], t['d_inner'], t['shift'],
                 t['xstar'], t['xplanet'], t['xbelt'], t['xwreck'], t['comet'], t['gal']]
    db('rg_tiers', rows, len(TCOLS))
    eq('RG_FORMS_SUN', N.FORMS_SUN[0], 'a star\'s forms: this kind and the two after')
    eq('RG_FORMS_PL', N.FORMS_PLANET[0], 'a planet\'s: this, +1 and FORM_PL2')
    eq('RG_FORM_PL2', N.FORMS_PLANET[2])
    eq('RG_FORM_ROCKS', N.FORM_ROCKS, 'a belt\'s form (17.1.2), its r')
    eq('RG_ROCKS_R', N.ROCKS_R)
    eq('RG_FORM_DER', N.FORM_DERELICT, 'a wreck\'s: | its variant << 4, its r, rg_dermdl')
    eq('RG_DER_R', N.DERELICT_R)
    eq('RG_FORM_COMET', N.FORM_COMET, 'a comet\'s, its r, its model')
    eq('RG_COMET_R', N.COMET_R)
    eq('RG_CMT_MDL', KIND_MODEL[N.K_COMET][0])
    assert N.FORM_VSH == 4

    L.append('rg_bands:')
    for lo, hi in BANDS:
        L.append('    dw %d, %d' % (lo, hi))
    # PLANET_CLASSES: r lo, r n, three inks (material * 8), shade lo, shade n, band mask
    eq('RGC_SIZE', 8)
    rows = []
    for c in PLANET_CLASSES:
        rows += [c['r'][0], c['r'][1] - c['r'][0] + 1] + [N.T.ink(N.T.MAT[m], 0) for m in c['mats']] + \
            [c['shade'][0], c['shade'][1] - c['shade'][0] + 1, c['bands']]
    db('rg_classes', rows, 8)
    eq('RG_NCLASS', len(PLANET_CLASSES))
    db('rg_own', OWN_FACTIONS)
    db('rg_kmodel', [v for k in (N.K_STATION, N.K_GATE, N.K_BELT, N.K_BEACON, N.K_WRECK)
                     for v in KIND_MODEL[k]], 4)
    assert len(STATION_MODEL) == len(STATION_WORDS) and len(FACTION_STATION) == len(N.FACTIONS)
    db('rg_dermdl', DERELICT_MODEL)         # GENVER 5: a derelict's hulk by its variant
    db('rg_stmdl', STATION_MODEL)           # GENVER 2: a station's model by its word
    db('rg_facst', FACTION_STATION)         # ...or by its faction (0: by the word)
    assert (N.K_STATION, N.K_GATE, N.K_BELT, N.K_BEACON, N.K_WRECK) == (4, 5, 6, 7, 8)

    # THE NAME MAKER's tables (18.6) are a file of their own, rrnamet.inc:
    # SHL's SETUP names the generated system with the same maker (18.26.5)
    L.append('%include "rrnamet.inc"')
    namet = names_tables()
    for label, lst in (('rg_wst', STATION_WORDS), ('rg_wbelt', BELT_WORDS), ('rg_wneb', NEB_WORDS),
                       ('rg_wwrk', WRECK_WORDS), ('rg_wcmt', COMET_WORDS)):
        assert all(len(w) <= 8 for w in lst)
        db(label, [c for w in lst for c in w.encode().ljust(8, b'\0')], 16)
    # THE GALAXY (18.17, G4): its constants and the node roll's tables (21.1)
    eq('RG_GALVER', GALVER, 'the RUN block\'s run_ver')
    eq('RG_GCOLS', G_COLS)
    eq('RG_GROWS', G_ROWS)
    eq('RG_GCELL', G_CELL)
    eq('RG_GLANE2', G_LANE_MAX * G_LANE_MAX, 'an extra lane: squared length at most')
    eq('RG_GEXTRA', G_EXTRA)
    eq('RG_GDEG', G_DEG)
    eq('RG_GMINHOPS', G_MINHOPS)
    eq('RG_PGSALT', PG_SALT, '(23.18.7) THE GUARANTEED MEETING\'s roll: mix(gseed, this)')
    eq('RG_PGIN', PG_IN, 'its system at least this many lanes into the run')
    assert G_MINHOPS > PG_IN        # (rg_newrun takes the span unclamped: never below 1)
    eq('RG_GATE_SEP', GATE_SEP)
    assert G_COLS * G_ROWS == 32 and G_ROWS == 4 and G_CELL == 32
    # THE NODE'S ROLL (GALVER 3, 21.5, 21.10)
    eq('RG_NSALT', NODE_SALT)
    eq('RG_TNOUP', TIER_NOUP)
    eq('RG_TNODN', TIER_NODOWN)
    db('rg_nsec', NSEC)
    db('rg_tdelta', [d & 0xFF for d in TIER_DELTA], 16)
    db('rg_ffac', [d & 0xFF for d in FUEL_FAC])
    # (GALVER 4, REGULUS-SPEC 27.6) the fuel nodes, their stock and the repair
    db('rg_jodds', JNODE_ODDS)
    eq('RG_JSTOCK2', JSTOCK2, 'a fuel node\'s byte 15: its other stations\' odds')
    eq('RG_NFJFUEL', NF_JFUEL)
    eq('RG_NFJCACHE', NF_JCACHE)
    eq('RG_RPTANK', RP_TANK, 'the repair\'s tank: a WREN\'s')
    eq('RG_LC1', LCOST_L1 * LCOST_L1, 'a lane under this squared length is SHORT (27.3.1)')
    eq('RG_LC2', LCOST_L2 * LCOST_L2, '...under this MID, else LONG')
    eq('RG_LCD0', LCOST_D0, '(27.3.1) a lane whose nearer end is this many hops from REGULUS is EARLY')
    eq('RG_LCD1', LCOST_D1, '...this many MID, else LATE')
    eq('RG_LCSALT', LCOST_SALT, 'the lane\'s draw: mix(gseed, this ^ lo << 5 | hi)')
    db('rg_lcodds', [c for row in LCOST_ODDS for pair in row for c in pair], 18)   # (27.3.1)
    import rrship as SH_
    eq('RG_JHOME', SH_.FUEL['jhome'])
    eq('RG_JLO', SH_.FUEL['jamt_lo'])
    eq('RG_JCACHE', SH_.FUEL['jcache'])
    # THE AREAS (GENVER 6, 21.5): the tables' rows and the effects
    db('rg_encp', [x for r in ENC_PRIMARY for x in r])
    db('rg_encs', [x for r in ENC_SECOND for x in r])
    eq('RG_ENCOVL', ENC_OVERLAP)
    eq('RG_SCWFAC', STANDALONE_FAC)
    eq('RG_SECSTN', SEC_STATION)
    eq('RG_FEDS', 4)
    assert NEB_DANGER_SH == 1 and ROCKS_DANGER_SH == 1     # (rrgen: one shift each)
    L.append("rg_sreg:    db 'REGULUS', 0")
    L.append("rg_sgate:   db 'LANEGATE'")
    L.append("rg_sfar:    db 'FARGATE', 0")
    L.append("rg_sbcn:    db 'BEACON '")
    # THE LANE (18.20, G6): the tunnel's numbers, and its bend by RRG_FMT
    eq('RG_LANE_SQ', LANE_SQ)
    eq('RG_LANE_FARH', (LANE_FAR_HALF << 8) * LANE_SQ, 'a square\'s half: this // its depth')
    eq('RG_LANE_TURN', LANE_TURN)
    eq('RG_LANE_INK', LANE_INK)
    eq('RG_LANE_INK2', LANE_INK2)
    eq('RG_LANE_MOVE', LANE_MOVE)
    eq('RG_LANE_NDUST', LANE_NDUST)
    L.append('rg_lbend:                      ; by RRG_FMT 1 (Hercules), 2 (CGA), 4 (planar): dw ax, ay')
    for ad in ('herc', 'cga', 'planar16'):
        L.append('    dw %d, %d' % lane_bend(T.ADAPTERS[ad]))
    L.append("rg_slane:   db 'LANE TO ', 0")
    path = os.path.join(outdir, 'rrgent.inc')
    with open(path, 'w') as f:
        f.write('\n'.join(L) + '\n')
    with open(os.path.join(outdir, 'rrnamet.inc'), 'w') as f:
        f.write('\n'.join(namet) + '\n')
    with open(os.path.join(outdir, 'rrgalv.inc'), 'w') as f:      # the SPINE's: its
        f.write('; rrgalv.inc - GENERATED by tools/rrgal.py --emit (REGULUS-SPEC 18.22):\n'
                '; the versions the save fence (rr_rfence) holds a RUN block to\n'
                'RG_GALVER_S        equ %d\nRG_GENVER_S        equ %d\n'
                '; THE REGULUS SYSTEM\'s FINAL PLACE (18.26.4): SHL ends a run there\n'
                'RG_REGFIN          equ %d\n' % (GALVER, GENVER, N.REG_FINAL))
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', nargs='?', default='')
    ap.add_argument('arg', nargs='?', default='')
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--seeds', type=int, default=200)
    ap.add_argument('--tier', type=int, default=1)
    ap.add_argument('--out', default='')
    ap.add_argument('--galaxies', type=int, default=64)
    ap.add_argument('-n', type=int, default=200)
    ap.add_argument('--emit', metavar='DIR', help="rule set 0's tables as NASM source (rrgent.inc)")
    a = ap.parse_args()
    if a.emit:
        print('rrgal: %s' % emit_tables(a.emit))
    elif a.selfcheck:
        selfcheck(a.seeds, a.galaxies)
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
    elif a.cmd == 'economy':        # (F1) the fuel economy: -n galaxies, `arg` the policy
        import rrship as SH_
        for r in economy_table(a.n, range(SH_.CLASS_N), policy=a.arg or 'regulus'):
            print('%-8s %d runs: lanes mean %.1f median %d (p10 %d, p90 %d); ends %s; %.0f CR on fuel'
                  % (r['cls'], r['n'], r['mean'], r['median'], r['p10'], r['p90'],
                     ', '.join('%s %d' % kv for kv in sorted(r['ends'].items())), r['spent']))
    elif a.cmd == 'fuelcheck':      # (REGULUS-SPEC 27.8) the structural walk, its red
        n = a.n if a.n != 200 else 5000  # arm, and (-n, `arg` an income) the economy
        bad, n, st = fuel_check(n)
        t = sum(st['lanes'])
        cs = sorted(st['cost'])
        print('fuelcheck: galaxies 1-%d: %d fail G-F1/G-F2%s' % (n, len(bad), (' - ' + '; '.join(
            '%d: %s' % b for b in bad[:5])) if bad else ''))
        print('  lanes cost 1 / 2 / 3: %.0f%% / %.0f%% / %.0f%%; the fuel-cheapest way home -> REGULUS '
              '%.1f units on average (median %d, p90 %d, worst %d) over %.1f lanes'
              % (100.0 * st['lanes'][0] / t, 100.0 * st['lanes'][1] / t, 100.0 * st['lanes'][2] / t,
                 sum(cs) / n, cs[n // 2], cs[n * 9 // 10], cs[-1], sum(st['hops']) / n))
        print('  fuel nodes %.0f%% of nodes, %.1f guaranteed caches a galaxy'
              % (100.0 * st['fnodes'] / st['nodes'], st['caches'] / n))
        shape = []
        for k, nm in enumerate(('EARLY', 'MID', 'LATE')):
            b = st['bands'][k]
            print('  %-5s lanes (%d): cost 1 / 2 / 3 %.0f%% / %.0f%% / %.0f%%' % (
                nm, sum(b), 100.0 * b[0] / sum(b), 100.0 * b[1] / sum(b), 100.0 * b[2] / sum(b)))
            shape.append(b.index(max(b)) == k)          # early mostly 1, mid 2, late 3
        lp = 100.0 * st['longer'] / st['tnodes']
        print('  ROUTE TRADE-OFF: %.1f%% of nodes have a LONGER way to REGULUS strictly cheaper '
              '(at least %d%%), %.1f%% one no dearer; home\'s cheapest way longer than its hops '
              'in %.1f%% of galaxies' % (lp, LONGER_MIN, 100.0 * st['noworse'] / st['tnodes'],
                                         100.0 * st['hlonger'] / n))
        rn = min(n, 1000)
        _, _, rst = fuel_check(rn, red_odds=True)
        rlp = 100.0 * rst['longer'] / rst['tnodes']
        print('  RED ARM (a detour rolls the hop tree\'s odds): %.1f%% of nodes - %s' % (
            rlp, 'under %d%%, as it must' % LONGER_MIN if rlp < LONGER_MIN else 'NOT under %d%%' % LONGER_MIN))
        rbad, _, _ = fuel_check(rn, red=True)
        print('  RED ARM (the repair off): %d of %d galaxies fail' % (len(rbad), rn))
        hn = sum(st['hsta'])
        print('  THE HOME\'S FUEL (27.6.1): the start station sells none in every galaxy; the source '
              'another home station stocking %d: %.1f%% (2 stations %.1f%%, 3 stations %.1f%%), '
              'a guaranteed FUEL CACHE there as well %.1f%%; the nearest selling station from the '
              'start %.1f subspace units on average (worst %d, a KITE holds %d), %.0f su'
              % (__import__('rrship').FUEL['jhome'], 100.0 * hn / n, 100.0 * st['hsta'][2] / max(1, hn),
                 100.0 * st['hsta'][3] / max(1, hn), 100.0 * st['hcache'] / max(1, hn),
                 sum(st['hsub']) / max(1, hn), max(st['hsub'] or [0]), home_sub(),
                 sum(st['hsu']) / max(1, hn)))
        hbad, _, _ = fuel_check(rn, red_home=True)
        print('  RED ARM (the start station sells jhome): %d of %d galaxies fail' % (len(hbad), rn))
        ok = (not bad and rbad and len(hbad) == rn and all(shape) and lp >= LONGER_MIN
              and rlp < LONGER_MIN)
        en = min(n, 500)              # (the economy: a system generated a lane - slow)
        for inc in (0, int(a.arg or '300')):
            for r in economy_minimal_table(en, inc):
                print('  minimal %-8s %d CR, +%d CR a system: REGULUS %5.1f%%  STRANDED %5.1f%%  %4.0f CR on fuel'
                      % (r['cls'], r['credits'], r['income'], r['regulus'], r['stranded'], r['spent']))
        sys.exit(0 if ok else 1)
    elif a.cmd == 'labelcheck':     # (REGULUS-SPEC 27.4) the lanes' digits, -n galaxies
        bad, pct = label_check(a.n)
        print('labelcheck: galaxies 1-%d: %s; digits placed %s' % (
            a.n, ('%d faults - ' % len(bad) + '; '.join('%d %s: %s' % b for b in bad[:5])) if bad else 'OK',
            ', '.join('%s %.1f%%' % kv for kv in sorted(pct.items()))))
        rbad, _ = label_check(min(a.n, 200), red=True)
        print('  RED ARM (no node box): %d faults' % len(rbad))
        sys.exit(1 if bad or not rbad else 0)
    elif a.cmd == 'galaxy':
        dump_galaxy(galaxy(int(a.arg, 0)))
    elif a.cmd == 'lane':
        for ad in ('cga', 'herc', 'planar16'):
            for opt in ('W1', 'W2', 'W3'):
                w, mean = lane_draw_cost(opt, ad)
                print('%-8s %s worst %6d (%3d%% of %d) mean %6d   lines+marks %6d dust %5d erase %6d present %6d'
                      % (ad, opt, w['total'], 100 * w['total'] // w['budget'], w['budget'], mean,
                         w['lines'], w['dust'], w['erase'], w['present']))
    elif a.cmd == 'pics':
        for p in pics(a.out or 'build/rrgal'):
            print(p)
    elif a.cmd in ('emit', 'dump'):
        # THE RECORD, byte for byte (REGULUS-SPEC 18.3): what the guest's
        # RRST_SYS must hold after generating this seed - 16 bytes a line
        b = system_bytes(generate(context(int(a.arg, 0), tier=a.tier)))
        print('; rrgal GENVER %d: seed %s tier %d, %d bytes' % (GENVER, a.arg, a.tier, len(b)))
        for k in range(0, len(b), 16):
            print('%04X  %s' % (k, ' '.join('%02X' % c for c in b[k:k + 16])))
    elif a.cmd == 'panel':
        # THE PANEL TEXT (18.9): each POI's expanded ENTRY, hex and read -
        # what NAV's expander hands nv_popen (RRSP_TEXT is the title, the
        # LIVE fields, then these fields and the paragraph)
        sy = generate(context(int(a.arg, 0), tier=a.tier))
        for i in range(len(sy['pois'])):
            e = expand(sy, i)
            t, f, para = panel_text(sy, i)
            print('POI %2d %-8s template %02Xh, %d bytes' % (i, t, template_for(sy, i), len(e)))
            for k in range(0, len(e), 32):
                print('   %s' % ''.join('%02X' % c for c in e[k:k + 32]))
            print('   %s | %s' % ('; '.join('%s %s' % kv for kv in f), para))
            if sy['pois'][i]['kind'] == N.K_STATION:
                e = entry_for(sy, i, hail=True)
                t, para, labs = hail_text(sy, i)
                print('   HAIL %s, %d bytes' % (t, len(e)))
                for k in range(0, len(e), 32):
                    print('   %s' % ''.join('%02X' % c for c in e[k:k + 32]))
                print('   %s | %s | %s' % (t, para, ' / '.join(labs)))
    elif a.cmd == 'record':
        # A GENERATED SYSTEM's recording (18.11): record_session's fuzz
        # flight in SYS ARG's system -> --out (tests/regulus/gen-*.rrc)
        data, seen = record_session(int(a.arg, 0))
        ok, msg, _ = play_generated(data)
        print('%d bytes, events %s; replayed: %s' % (len(data), sorted(seen), msg))
        if a.out:
            open(a.out, 'wb').write(data)
    elif a.cmd == 'picks':
        picks, base = pickable()
        print('| id | model | near hulls/faces/edges/verts | CGA mean/worst k | Herc | planar | <= station |')
        print('|---|---|---|---|---|---|---|')
        fk = lambda c: '%d/%d' % (round(c[0] / 1000), round(c[1] / 1000))
        print('| - | station (the ceiling) | - | %s | %s | %s | - |' % tuple(fk(c) for c in base))
        for i, nm, hf, c, ok in picks:
            print('| %d | %s | %d/%d/%d/%d | %s | %s | %s | %s |' % ((i, nm) + hf + tuple(fk(x) for x in c) +
                  ('exempt' if i in PICK_EXEMPT else 'yes' if ok else 'NO',)))
    elif a.cmd == 'names':
        st_ = Stream(int(a.arg or '1', 0))
        print(' '.join(make_name(st_, (), 7) for _ in range(a.n)))
    elif a.cmd == 'tunables':
        for name, val, why in TUNABLES:
            print('  %-16s %-12s %s' % (name, val, why))
    elif a.cmd == 'newrun':
        # NEW RUN (18.17): the RUN block as NAV leaves it, and the home
        # system's record - what the guest's STATE must hold after NEW RUN
        g, blk, rec = new_run(int(a.arg, 0))
        print('; rrgal GALVER %d GENVER %d: NEW RUN %s - home %d %s, Regulus %d; block %d bytes '
              '(RRST_RUN + 0), home record %d bytes (RRST_SYS)'
              % (GALVER, GENVER, a.arg, g['home'], g['nodes'][g['home']]['name'], g['regulus'],
                 len(blk), len(rec)))
        for k in range(0, len(blk), 16):
            print('R%04X  %s' % (k, ' '.join('%02X' % c for c in blk[k:k + 16])))
        for k in range(0, len(rec), 16):
            print('S%04X  %s' % (k, ' '.join('%02X' % c for c in rec[k:k + 16])))
    elif a.cmd == 'lanecheck':
        # THE TUNNEL NESTED (18.20): every tick of the shortest and longest
        # lanes on every adapter
        ok, why = lane_check()
        print('lanecheck: %s' % ('OK' if ok else 'FAILED: ' + '; '.join(why)))
        sys.exit(0 if ok else 1)
    elif a.cmd == 'lanerun':
        # A RUN OF LANES (18.20) on the host: GSEED's run through three
        # lanes, its recording replayed by rrsim's player -> --out
        r = run_lanes(int(a.arg or '0x2A17', 0), 3)
        data = r.record()
        ok, msg, _ = N.play_system(data)
        print('%d ticks, %d lanes, %d bytes; replayed: %s' % (len(r.words), len(r.lanes), len(data), msg))
        if a.out:
            open(a.out, 'wb').write(data)
        sys.exit(0 if ok else 1)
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
        print('  %2d %-8s (%3d,%3d) col %d tier %d %-10s +%-22s fuel %d seed %04X hops %2d  lanes %s' % (
            i, nd['name'], nd['x'], nd['y'], nd['col'], nd['tier'],
            N.FACTIONS[nd['faction']], ','.join(N.FACTIONS[f] for f in nd['sec']), nd['fuel'],
            nd['sseed'], d[i],
            ' '.join('%s(%d)' % (gx['nodes'][j]['name'], next(l for a, b, l in gx['lanes'] if {a, b} == {i, j}))
                     for j in nd['nb'])))


if __name__ == '__main__':
    main()
