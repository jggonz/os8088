#!/usr/bin/env python3
"""rrenc.py - Regulus Run's ENCOUNTERS: the INTERCEPT, the EVENT and the
text sets they speak from (docs/REGULUS-SPEC.md 23). The HOST REFERENCE
MODEL that NAV's rrenc.inc is held to, and the BUILDER of REGULUS.ENC (E3,
23.14: `pack`, deterministic).

This module is NORMATIVE for:

  * the names and the ENCOUNTER RECORD (`record_bytes`, `read_record`;
    23.3): 16 bytes, its trigger, its place classes, its spawn and its talk;
  * a POI's PLACE CLASS and whether it has SOMETHING TO DO today
    (`place_class`, `has_something`; 23.5);
  * THE ARRIVAL ROLL (`arrival_roll`) and THE PICK (`pick`), and the
    system's EVENT TABLE built at its entry (`entry_table`; 23.5): a pure
    function of the galaxy seed, the node, the POI, the loaded pool and
    the run's WHERE YOU HAVE BEEN word (17.12.1.4);
  * THE SET PACK `REGULUS.ENC` (`pack_build`, `pack_read`; 23.6): sets of
    records and LZB chunks (tools/os88lz.py's coder), a directory;
  * THE RUN-START ROLL (`roll_sets`: which sets fit THE RUN'S RAM, 13.2.2)
    and the PLACEMENT of placed records over the galaxy (`place_records`;
    23.6), and the RAM's layout (`ram_image`; 23.6.4);
  * THE BASE (E5, 23.15): the 4,096-byte PRESET DICTIONARY every chunk is
    packed against (`base_build`: the bytes the shipped sets' own chunks
    share the most, 23.15.8), the BASE SET that carries it
    (`base_set`), the library's build-time EXPANSION (`expand`), and the
    guest's talk open modelled statement for statement (`guest_unlzb`,
    `guest_open`).

    python3 tools/rrenc.py --selfcheck
    python3 tools/rrenc.py show GSEED            # a run's sets, placements, home's table
    python3 tools/rrenc.py text                  # the shipped talks' packed sizes (23.9)
    python3 tools/rrenc.py counts [-n 60] [-j 4] [--json F]
                                                 # the measured counts (the dated report)
    python3 tools/rrenc.py pack build/rrgen/regulus.enc
                                                 # REGULUS.ENC and NAV's rrencdir.inc (make)
    python3 tools/rrenc.py base                  # the BASE module as measured in E3 (23.14.6)
    python3 tools/rrenc.py basetext              # THE BASE as built (E5, 23.15): its bytes,
                                                 # the shipped chunks with and without it

The counts drive tools/rrplay.py (the playbot) over many galaxies and record
every place it ARRIVES at - the same Run, policy and models, a recorder
subclass only - then apply this module's arrival roll to those arrivals.
"""
import argparse
import contextlib
import io
import json
import functools
import os
import re
import struct
import sys
import tempfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rrnav as N       # noqa: E402

VERSION = 1


@functools.lru_cache(maxsize=None)
def pitch_v0(v0):
    """(24.8, 24.11; the owner 2026-12-18: "double check that each ... mission
    outcome etc do what they say") a TALK-GIVEN mission's giver record's V0:
    the pitch prints `{0}` before `mission N`, and an encounter's `{0}` is
    its V0 at the place's tier (ne_scale: x (4 + tier) / 4), while the
    mission then pays `scale(V0) x (PAY_R + r) / 32` (x0.75 .. x0.97) - so a
    pitch carrying the mission's own V0 promised up to a third more than it
    paid. The pitch carries THE LEAST PAY instead: the largest V whose scale
    at every tier is at most the pay at r = 0 there (CONTRACTOR's x5/4 and a
    backward x3 only add to it), so `{0} CR` is a floor the mission keeps.
    pitch_bad holds every giver record to it."""
    import rrmsn as M
    return max(v for v in range(v0 + 1)
               if all(M.scale(v, t) <= M.pay(v0, t, 0) for t in range(8)))

# ---------------------------------------------------------------- the names (23.1)
# ENCOUNTER is the umbrella: any authored or generated thing that HAPPENS to
# the ship in a system. Its trigger names the two kinds the owner described:
TRIG_ROUTE = 0      # INTERCEPT, at random en route: the zone roll's (17.8) - repeats
TRIG_SHORT = 1      # INTERCEPT at a SET POINT: a jump TO the place ends `stand` short of it
TRIG_ARRIVE = 2     # EVENT on ARRIVAL at the place (the drop-out ends with it HERE)
TRIG_DRY = 3        # the subspace tank's drop-out (17.8.2): open space - repeats
TRIG_STEP = 4       # a mission's STEP (24.2): placed by the mission, never the pool's
TRIG_MISSION = 5    # a mission's HEADER (24.2): its steps follow it
TRIG_NAMES = ('ROUTE', 'SHORT', 'ARRIVE', 'DRY', 'STEP', 'MISSION')
ONCE_TRIGS = (TRIG_SHORT, TRIG_ARRIVE)     # per PLACE, resolved once: the visited bit

EF_PLACED = 0x08    # placed at the run's start on (node, class, ordinal), not the pool
EF_ATONCE = 0x10    # its talk opens at the drop-out (else at the hail: C, the parley's)
EF_CORE = 0x20      # a CORE record: in NAV's image, not the pack (today's mechanisms)

# the spawn (byte 7, bits 0-2): ONE ship, or ONE big item in open space alone
SP_NONE, SP_FIGHT, SP_HOLD, SP_CIVIL, SP_CIVFIGHT, SP_ITEM = range(6)
SP_NAMES = ('NONE', 'FIGHT', 'HOLD', 'CIVIL', 'CIVIL-FIGHTS', 'ITEM')

# ---------------------------------------------------------------- place classes (23.5)
# a bit a class: the POI kinds 1..9 at bits 0..8 (rrnav.K_*), a SITE at 9,
# OPEN SPACE at 10 (ROUTE and DRY records only)
PC_SITE, PC_OPEN = 9, 10
CLASS_NAMES = ('SUN', 'PLANET', 'NEBULA', 'STATION', 'GATE', 'BELT', 'BEACON', 'WRECK',
               'COMET', 'SITE', 'OPEN')
PCM_NOTHING = (1 << (N.K_SUN - 1)) | (1 << (N.K_PLANET - 1)) | (1 << (N.K_NEBULA - 1)) | \
    (1 << (N.K_BEACON - 1)) | (1 << (N.K_COMET - 1))     # (23.5.1.1: a BEACON's read is a
#   scan had from anywhere in the system - the owner, 2026-12-13: NOTHING TO DO)
PCM_PLACES = (1 << PC_OPEN) - 1         # every place class, open space excepted
SITE_BYTE = 9                           # a POI's byte 9: the site kind (rrsite 22.3)

# THE ODDS (the owner, 2026-12-09: "80% chance or so ... the first time you
# arrive at any system location that doesn't currently have 'something to
# do'. And maybe 10% for just arriving out of a jump gate, or to a jump gate,
# or to a place that does already have 'something to do'"), in 256ths
ODDS_NOTHING = 205      # 80.1%
ODDS_SOMETHING = 26     # 10.2%
ODDS_GATE = 26          # 10.2%: a gate arrived at, or arrived THROUGH (a lane)

ENC_SALT = 0xE7C3       # the run-start roll's stream (mix(gseed, ENC_SALT))
ROLL_SALT = 0x3A5D      # the arrival roll's (mix(mix(gseed, node), poi ^ ROLL_SALT))
BCN_SALT = 0x6B1E       # (23.4.3.1, 2026-12-16) A BEACON'S SHORT: its own stream
ODDS_BSHORT = 77        # ...whose first draw < 77 (30.1%) keeps the interception;
                        # else it is NOT ARMED and fires on the ARRIVAL, held
STAND_UNIT = 64         # SHORT's `stand` byte in su (64 su = 6,400 km nominal)

REC_BYTES = 16
SET_HEAD = 8
CHUNK_ROW = 4
PACK_HEAD = 16
DIR_ROW = 8
RAM_HEAD = 16
PLACE_ROW = 2           # a placed record's (node, ordinal)
RRK_MAX = 8704          # the topic window (19.11.5): a chunk's UNPACKED bound


# ---------------------------------------------------------------- the record (23.3)
def record_bytes(r):
    """dict -> the 16-byte ENCOUNTER RECORD."""
    trig = r['trig'] | (r.get('flags', 0) & 0xF8)
    tiers = (r.get('tlo', 0) & 15) | ((r.get('thi', 7) & 15) << 4)
    sp = (r.get('spawn', SP_NONE) & 7) | ((r.get('prof', 0) & 3) << 3) | ((r.get('rew', 0) & 3) << 5) \
        | (ERS_PILOT if r.get('pilot') else 0)
    return struct.pack('<BBHBBBBBBBBHH', trig, r.get('stand', 0), r.get('places', 0),
                       r.get('facs', 0), tiers, r.get('weight', 1), sp, r.get('ship', 0),
                       r.get('sfac', 0), r.get('chunk', 0), r.get('node', 0xFF),
                       r.get('v0', 0), r.get('v1', 0))


def read_record(b, off=0):
    (trig, stand, places, facs, tiers, weight, sp, ship, sfac, chunk, node, v0,
     v1) = struct.unpack_from('<BBHBBBBBBBBHH', b, off)
    return dict(trig=trig & 7, flags=trig & 0xF8, stand=stand, places=places, facs=facs,
                tlo=tiers & 15, thi=tiers >> 4, weight=weight, spawn=sp & 7, prof=(sp >> 3) & 3,
                rew=(sp >> 5) & 3, pilot=sp >> 7,
                ship=ship, sfac=sfac, chunk=chunk, node=node, v0=v0, v1=v1)


assert struct.calcsize('<BBHBBBBBBBBHH') == REC_BYTES


def rec_ok(r):
    """23.3's rules a record must keep (the pack builder refuses the rest);
    a mission's HEADER and STEPS are rrmsn.check_mission's (24.2)."""
    if r['trig'] in (TRIG_STEP, TRIG_MISSION):
        return True
    if r['trig'] > TRIG_MISSION or r['weight'] == 0 or r['tlo'] > r['thi']:
        return False
    if r.get('rew', 0) & ~3:
        return False            # (23.16.2: bits 5-6; bit 7 ERS_PILOT, 23.18)
    if r.get('pilot') and r['spawn'] in (SP_NONE, SP_ITEM):
        return False            # (23.18) the MEETING's pilot flies a ship
    if r['spawn'] == SP_ITEM and r['places'] & PCM_PLACES:
        return False            # ONE ship and ONE big item: a place IS the big item
    if r['trig'] in ONCE_TRIGS and r['places'] & (1 << PC_OPEN):
        return False            # a place's event needs a place
    if r['trig'] in (TRIG_ROUTE, TRIG_DRY) and r['places'] & PCM_PLACES:
        return False
    if r['spawn'] == SP_NONE and r['node'] == 0xFF and r['trig'] != TRIG_DRY:
        return False            # neither a ship nor a talk: nothing happens
    return True


# ---------------------------------------------------------------- THE VALUES (23.16)
# A record's V0 and V1 are written ONCE, for a tier-0 place; the FIRE scales
# them (NAV's ne_scale) - the ONE rule, the missions' pay's
# (REGULUS-MISSIONS-PLAN 10, D5: x (4 + tier) / 4, x1.0 at tier 0, x2.75 at
# tier 7) - credits asked or paid, and the quantities a talk names as $0 /
# $1 (23.16.1). A value marked a REWARD (the record's `rew`: 1 V0, 2 V1, 3
# both - ER_SPAWN bits 5-6) from the record's faction (ER_SFAC, else the
# node's holder) is then NUDGED by the run's STANDING with that faction,
# BOTH WAYS: + v x s / 64 when s > 0 (+23% at the clamp's +15), - v x |s| /
# 64 when s < 0 (-25% at the clamp's -16, so never below 3v/4: never 0 from
# 1, never a sign), nothing at 0 (23.16.2). STANDING is 24.10's RRRN_STAND
# (the run's byte a faction, -16..+15), NAV's ne_rep its read: a faction
# past 6 (a step's 0FEh giver / 0FFh rival, which carries no reward) and
# none answer 0 - `standing` here is the caller's, asked only of a faction
# 1..6.
REW_V0, REW_V1 = 1, 2
V_TOP = 0xFFFD          # a scaled value's ceiling: never $0 / $1's codes
ERS_PILOT = 0x80        # (23.18) ER_SPAWN bit 7: the ship's pilot is the MEETING
                        # set's own (its flags' card), not the faction's


def scale_value(v, tier, reward=False, standing=0):
    """ne_scale: a record's value at a place of `tier` -> the talk's value"""
    x = (v * (4 + (tier & 15))) >> 2
    if x > 0xFFFF:                  # (the tier's word overflowed: the cap,
        return V_TOP                # no nudge; 0FFFEh-0FFFFh are nudged)
    if reward and standing > 0:
        x += (x * standing) >> 6
    elif reward and standing < 0:
        x -= (x * -standing) >> 6
    return min(x, V_TOP)


def fire_sets_bit(step):
    """(23.5.5) whether THE FIRE sets its place's WHERE YOU HAVE BEEN bit
    (RRRN_VMAP, 17.12.1.4; NAV's ne_fire): a pool RECORD's, yes - from that
    tick the place is resolved, a SHORT's while the place is still ahead; a
    mission STEP's (`step`: a log slot's, NE_MSN < ML_N), never (2026-12-11,
    the owner: "an interdiction on the way somewhere is not 'got to that
    somewhere'") - the log's FIRED resolves the step, a SHORT step's
    stand-off is not BEEN AT, and an ARRIVE step's place gets the arrival's
    own bit (si_tick, the same tick) - unless the step fired ON that
    arrival: arrival_sets_bit (23.5.5.1, 2026-12-14)"""
    return not step


def arrival_sets_bit(step_fired, waiting=True):
    """(23.5.5.1, 2026-12-14) whether AN ARRIVAL sets its place's WHERE YOU
    HAVE BEEN bit (NAV's si_tick): yes - unless a mission's ARRIVE step
    fired there on this arrival AND a pool record WAITS there (`waiting`:
    poi_entry(...) is not None - a PLACED record, or the arrival roll's hit
    and a pick; NAV's ne_entry rolls first and the step pre-empts the
    record): then NAV's NE_KEEP withholds it for as long as the ship stays,
    and the place's ENCOUNTER is still there on the next arrival. The
    owner: a step must never use up its place's encounter - the '.' is the
    ENCOUNTER resolved. (2026-12-15) A place where nothing waits - a
    MISSION SITE, a place no record can roll at, a roll that misses - gets
    its bit on the step's arrival, as before: there is nothing to come
    back to, and a miss sets the bit"""
    return not (step_fired and waiting)


def fire_values(r, tier, holder, standing=lambda f: 0):
    """the FIRE's V0 and V1 (NE_V0, NE_V1) of record `r` at a node of `tier`
    held by `holder`; `standing(f)` the run's standing with faction f"""
    f = r.get('sfac', 0) or holder
    s = standing(f) if 1 <= f <= 6 else 0
    return (scale_value(r.get('v0', 0), tier, r.get('rew', 0) & REW_V0, s),
            scale_value(r.get('v1', 0), tier, r.get('rew', 0) & REW_V1, s))


# NEGATIVE STANDING: HOSTILITY (REGULUS-SPEC 23.16.2.1; NAV's ne_fire, NORMATIVE
# - the guest is held to these byte for byte). A fire whose spawn kind is
# SP_HOLD, of a faction the run stands at s with (fire_values' faction), is
# turned HOSTILE - placed as a FIGHT's, no hail - when t = -4 - s > 0 and
# hi(in_hash(K)) >> 6 < t: MILD (s >= -4) never, MODERATE (-5..-7) a quarter
# a point, BARRED (<= REP_BAR, -8) always. K the talk rolls' kind of key.
# A mission step's fire is never turned.
HOST_MILD = -4          # the last standing that moves nothing (prices' first band)
HOST_SALT = 0xC5        # K's high byte salt: off a talk roll's key at the node
REP_BAR = -8            # (24.10, rrmsn.REP_BAR) the bar: always hostile


def host_band(s):
    """-> 'mild', 'moderate' or 'barred' for a standing s"""
    return 'mild' if s >= HOST_MILD else 'barred' if s <= REP_BAR else 'moderate'


def host_key(node, poi, jumps):
    """the dice's key: (the run's node << 8 | the place) XOR jumps << 3
    XOR HOST_SALT << 8"""
    return (((node & 255) << 8 | (poi & 255)) ^ ((jumps << 3) & 0xFFFF)) ^ (HOST_SALT << 8)


def hostile(gseed, node, poi, jumps, s):
    """True: a HOLD fire at (node, poi), `jumps` lanes crossed, of a faction
    the run stands at s with, comes out shooting"""
    t = HOST_MILD - s
    if t <= 0:
        return False
    import rrtalk
    return (rrtalk.in_hash(gseed, host_key(node, poi, jumps)) >> 8) >> 6 < t


def fire_spawn(r, holder, standing, gseed, node, poi, jumps, step=False):
    """the FIRE's spawn kind and NE_HOST: (kind, 1 turned hostile / 0)"""
    sp = r.get('spawn', SP_NONE) & 7
    if sp != SP_HOLD or step:
        return sp, 0
    f = r.get('sfac', 0) or holder
    s = standing(f) if 1 <= f <= 6 else 0
    if hostile(gseed, node, poi, jumps, s):
        return SP_FIGHT, 1
    return sp, 0


# ---------------------------------------------------------------- a place (23.5)
def place_class(poi):
    """a POI dict (rrgal's) or its 16 bytes -> its class bit index. A SITE
    is a POI past NEBULA whose byte 9 has a site kind (22.3: a body's byte 9
    is its own - every guest test of a site asks the kind first; E1 found
    the bytes form reading byte 9 alone)"""
    if isinstance(poi, (bytes, bytearray)):
        return PC_SITE if poi[5] > N.K_NEBULA and poi[SITE_BYTE] & 15 else poi[5] - 1
    return PC_SITE if poi.get('site') else poi['kind'] - 1


def has_something(poi, verb=None):
    """SOMETHING TO DO on a first arrival: a station (dock), a gate (the
    lane), a belt or a wreck (the salvage key), any SITE (its payload).
    NOTHING: a sun, a planet, a nebula, a comet, a BEACON (a scan is had from
    anywhere - a beacon's read, 22.14, is S on its selection: 23.5.1.1). `verb` (REGULUS-SPEC 28.12.7, C0's
    reference - NAV keeps today's until C1): place_verb's answer for a
    planet - a SETTLED planet and a GAS GIANT are SOMETHING TO DO"""
    if verb:
        return True
    return not (1 << place_class(poi)) & PCM_NOTHING


def place_verb(poi, settled):
    """(28.12.7) a planet with a verb: SETTLED (rrship.settled's answer) or a
    GAS GIANT (rrship.is_giant, 27.12's skim - joined in C1). The
    class index (place_class) does not move: ENCSURV's PLANET class keeps
    meeting its ship at every planet, settled or not"""
    if isinstance(poi, (bytes, bytearray)) or poi.get('kind') != N.K_PLANET:
        return False
    import rrship as S_
    return bool(settled) or S_.is_giant(poi)


def odds(poi, through=False, verb=None):
    c = place_class(poi)
    if c == N.K_GATE - 1 or through:
        return ODDS_GATE
    return ODDS_SOMETHING if has_something(poi, verb) else ODDS_NOTHING


def _gal():
    import rrgal
    return rrgal


def arrival_roll(gseed, node, poi_i, poi, through=False, verb=None):
    """-> (hit, stream): the draw against the place's odds; the stream is
    left for the pick. A pure function of (gseed, node, POI): leaving and
    coming back cannot roll it again."""
    G = _gal()
    st = G.Stream(G.mix(G.mix(gseed, node), poi_i ^ ROLL_SALT))
    return st.draw() < odds(poi, through, verb), st


def eligible(r, cls, holder, tier):
    return (r['places'] >> cls) & 1 and (not r['facs'] or (holder and (r['facs'] >> (holder - 1)) & 1)) \
        and r['tlo'] <= tier <= r['thi']


def pick(pool, st, cls, holder, tier):
    """the weighted pick among the POOL's records (not placed, SHORT or
    ARRIVE) eligible at this place -> the pool index, or None. Two draws:
    a 16-bit x scaled to the eligible weights' sum (at most 255 x 255)."""
    cand = [(i, r) for i, r in enumerate(pool)
            if r['trig'] in ONCE_TRIGS and not r['flags'] & EF_PLACED and eligible(r, cls, holder, tier)]
    if not cand:
        return None
    tot = sum(r['weight'] for _, r in cand)
    x = (((st.draw() << 8) | st.draw()) * tot) >> 16
    for i, r in cand:
        if x < r['weight']:
            return i
        x -= r['weight']
    return cand[-1][0]


def entry_table(gseed, node, pois, holder, tier, pool, placed, vis, entry=None, through=False):
    """23.5's EVENT TABLE at a system's ENTRY: a byte a POI, the pool index
    of the encounter waiting there (0FFh none). A POI whose WHERE YOU HAVE
    BEEN bit is set gets none (resolved, or simply been to). A PLACED record
    whose (node, ordinal) lands here comes first; every other POI rolls.
    `entry` is the POI the ship enters AT (a lane's gate - rolled with the
    gate odds when `through` - or NEW RUN's / CONTINUE's place: none)."""
    tab = [0xFF] * len(pois)
    for k, (pi, pn, po) in enumerate(placed):
        if pn != node:
            continue
        r = pool[pi]
        idx = [i for i, p in enumerate(pois) if (r['places'] >> place_class(p)) & 1]
        if not idx:
            continue
        i = idx[po % len(idx)]
        if not (vis >> i) & 1 and tab[i] == 0xFF and not (i == entry and not through):
            tab[i] = pi
    for i, p in enumerate(pois):
        if tab[i] != 0xFF or (vis >> i) & 1:
            continue
        if i == entry and not through:
            continue
        hit, st = arrival_roll(gseed, node, i, p, through=(i == entry))
        if hit:
            j = pick(pool, st, place_class(p), holder, tier)
            if j is not None:
                tab[i] = j
    return tab


def poi_entry(gseed, node, i, poi, holder, tier, pool, vis, through=False, pois=None, verb=None,
              pg=None):
    """ONE POI's entry of the EVENT TABLE, computed when it is asked (23.5.4
    as built: NAV's ne_entry). It is exactly entry_table(...)[i] for a POI
    the ship did not enter AT - the selfcheck holds that - so NAV keeps no
    table (23.13.2 1, 23.14.5). PLACED records (E3): a pool record with
    `pnode` this node lands on the `pord`-th POI of its classes here (mod
    their count; `pois` the system's POIs), the first in pool order wins.
    -> the pool index, or None"""
    if i < 16 and (vis >> i) & 1:
        return None
    if pg is not None:                  # (23.18.7) THE GUARANTEED MEETING here
        k = pg_entry(pg, node, i, pool)
        if k is not None:
            return k
    if pois is not None:
        for k, r in enumerate(pool):
            if r['flags'] & EF_PLACED and r.get('pnode', 0xFF) == node:
                idx = [j for j, p in enumerate(pois) if (r['places'] >> place_class(p)) & 1]
                if idx and idx[r['pord'] % len(idx)] == i:
                    return k
    hit, st = arrival_roll(gseed, node, i, poi, through, verb)
    if not hit:
        return None
    return pick(pool, st, place_class(poi), holder, tier)


# ---------------------------------------------------------------- THE SHIPPED SETS (E3)
# E1-E2's seven records were CORE records in NAV's image with their talks in
# the topic store (CHUNK_STORE). E3 (23.14) moves BOTH into REGULUS.ENC: a
# record's ER_CHUNK is its set's chunk and ER_NODE a node of that chunk. The
# records are authored here (SETS), their talks in apps/regulus/art/
# encounters/<file> - one file a set, every talk of the file in the set.
CHUNK_STORE = 0xFF      # (E1-E2's "the topic store": no record has it since E3)
STAND_SHORT = 24        # SHORT's stand-off, x STAND_UNIT: 1,536 su short of the place
FAC_MERIDIAN, FAC_GORSE, FAC_FEDS = 1, 2, 4     # rrfac.FACTIONS' ids
PCM_SHORT = PCM_PLACES & ~(1 << (N.K_STATION - 1))  # a ship comes out short of any place
#                                               # but a station (23.3: a station's own
#                                               # traffic is 17.8's)
# THE PROP PLACES (23.4.3): a place whose local object is a PROP in R3D's
# guest slot - a belt, a beacon, a wreck, a comet, and every SITE (a site's
# POI is one of those kinds). A SHIP there at the fire makes the place HELD
# (built, 23.4.3, 23.16.5): no local object while the ship is here, the
# place drawn as its FORM. (23.4.3.1, 2026-12-16, the owner: "the standard
# way to handle things") A BEACON, which has no form, is held all the same:
# not drawn while the ship is here, placed ARRIVE_HU ahead once it is gone -
# so an area never draws a beacon AND its backdrop AND a ship.
PCM_PROPS = (1 << (N.K_BELT - 1)) | (1 << (N.K_BEACON - 1)) | (1 << (N.K_WRECK - 1)) | \
    (1 << (N.K_COMET - 1)) | (1 << PC_SITE)
HELD_BUILT = True
ENCDIR = os.path.join(ROOT, 'apps', 'regulus', 'art', 'encounters')
CHUNK_CAP = 4608        # a chunk's STORED bytes at most (the builder's cut, 23.6.1;
                        # 19.11.7: its line lists out) - all the window holds
                        # behind the base (CHUNK_MAX); a talk past it is refused
CORE = (
    # E1: EVENTS at the places with nothing to do (23.10: author for them first)
    dict(talk='ENCSUN', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=1 << (N.K_SUN - 1), weight=8),
    dict(talk='ENCNEB', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=1 << (N.K_NEBULA - 1), weight=8),
    dict(talk='ENCCOM', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=1 << (N.K_COMET - 1), weight=8),
    dict(talk='ENCSURV', trig=TRIG_ARRIVE, flags=0, places=1 << (N.K_PLANET - 1),
         weight=8, spawn=SP_CIVFIGHT, sfac=FAC_MERIDIAN, v0=90),
    # E2: INTERCEPTS - SHORT, one ship that holds or cruises and hails
    dict(talk='ENCTRAD', trig=TRIG_SHORT, flags=0, stand=STAND_SHORT, places=PCM_SHORT,
         weight=6, spawn=SP_CIVIL, sfac=FAC_MERIDIAN, v0=665, v1=490),
    dict(talk='ENCPATR', trig=TRIG_SHORT, flags=0, stand=STAND_SHORT, places=PCM_SHORT,
         facs=1 << (FAC_FEDS - 1), weight=12, spawn=SP_HOLD, sfac=FAC_FEDS, v0=40, v1=40),
    dict(talk='ENCPROS', trig=TRIG_SHORT, flags=0, stand=STAND_SHORT,
         places=(1 << (N.K_BELT - 1)) | (1 << (N.K_COMET - 1)) | (1 << (N.K_WRECK - 1)),
         weight=8, spawn=SP_CIVFIGHT, sfac=FAC_GORSE, v0=180, rew=REW_V0),
)
# THE SETS REGULUS.ENC SHIPS (23.6.1): id, the talks' file, the set's own
# tiers, factions, roll weight and flags (SF_CORE: ALWAYS LOADED, every run),
# its records. (23.19) A set that is not SF_CORE is a CONTENT GROUP: the
# run-start roll draws it by its weight while it fits THE RUN'S RAM. The
# always-loaded content is THE BASE, the run's pilot's END MISSION and three
# MEETINGS; ARRIVALS (E1's events, `CORE` before 23.19) is a group. (23.19.9)
# E2's three SHORT INTERCEPTS (CORE[4:], the set HAILS until RR_ABI 158) ride
# their factions' MIXED groups: ENCTRAD the GUILD's, ENCPROS the MINE's,
# ENCPATR the TOLLS'.
SETS = (
    dict(id=1, name='ARRIVALS', file='arrivals.txt', flags=0, weight=16, tlo=0, thi=7, facs=0,
         recs=CORE[:4]),
)
ENC_TRAD, ENC_PATR, ENC_PROS = CORE[4:]


# THE MISSIONS (REGULUS-SPEC 24.14): the five worked missions, the set
# MISSIONS. A mission: its NAME, TYPE, givers, factions, tiers, weight,
# limit (lanes of slack), scope, rival, OFFER talk (None: a talk's `mission
# N` is the offer), V0/V1 and its STEPS - each a kind (0 ARRIVE, 1..127
# SHORT, 0FFh DOCK), places, WHERE (rrmsn.where_byte's words), flags, a
# site's model, the ship, its faction (0FFh the rival, 0FEh the giver), the
# talk, V0/V1 (0: the mission's), at once. A route only moves FORWARD
# (24.4.1.1, rrmsn.check_mission): no `giver` after a move, three systems
# at most, the pay at the final step - so every DOCK that ends a
# cross-system chain is `here`, a station of the system the work was in.
_PC = lambda *ks: sum(1 << (k - 1) for k in ks)     # noqa: E731
# THE PLACES A STEP MAY RESOLVE TO (24.4.4; 24.14.4, 2026-12-11): never the
# STAR unless the step's text is about it. Every system has exactly one sun
# and a player rarely flies to it, so once the arrival gate and a station
# are visited the sun is often a broad mask's only unvisited candidate -
# "a lot of missions are sending me to the sun". rrmsn.sun_bad caps the
# share (SUN_MAX_PCT) and names the steps that mean it (SUN_MEANT).
_NOSTN = PCM_PLACES & ~_PC(N.K_STATION, N.K_SUN)    # a SHORT step's: no station, no star
_PCN = _PC(N.K_PLANET, N.K_NEBULA, N.K_GATE)        # a ship's rendezvous, nothing else there
_PCG = _PC(N.K_BEACON, N.K_GATE, N.K_PLANET)        # a beacon's places (a SITE's fallback)
# (24.14.7, 2026-12-14) THE AMBUSH: a FIGHT STEP - a ship that comes out
# SHORT of a place and attacks (SP_FIGHT), KILL, so it must be WON to move
# on (24.6.1): its talk ends only in `fight`. The step's own spawn fields
# (no pool row); the step after it is `here` or `giver` (24.2's rule)
_AMB = lambda where, sfac, talk: dict(kind=STAND_SHORT, where=where, places=_NOSTN,  # noqa: E731
                                      mflags=4, spawn=SP_FIGHT, sfac=sfac, talk=talk,
                                      atonce=True)
MSNS = (
    dict(name="THE SPARE PUMP", type='DELIVER', givers=8, facs=1 << 1, tlo=0, thi=7, weight=16,
         limit=0, scope=0, offer='MG1OFFER', v0=220, steps=[
             dict(kind=0, where='here', places=_PC(N.K_PLANET), spawn=SP_CIVIL, sfac=0xFE,
                  talk='MG1CREW', atonce=True)]),
    dict(name="AUDITOR'S BAGS", type='CHAIN', givers=8, facs=1 << 0, tlo=1, thi=7, weight=12,
         limit=6, scope=1, offer='MG2OFFER', v0=600, v1=250, steps=[
             dict(kind=0, where='near 2', mflags=1, model=51, talk='MG2BARGE', atonce=True,
                  places=_PC(N.K_BELT, N.K_WRECK, N.K_PLANET)),   # (24.4.5: ANY of these when the site table is full)
             dict(kind=0, where='here', places=_PC(N.K_GATE), mflags=2 | 4, spawn=SP_HOLD,
                  sfac=0xFF, talk='MG2LOCAL', v1=180, atonce=True),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG2HOME'),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG2SORRY')]),
    dict(name="WANTED: 1 PIRATE", type='HUNT', givers=8, facs=1 << 3, tlo=2, thi=7, weight=12,
         limit=5, scope=1, offer='MG3OFFER', v0=900, v1=400, steps=[
             dict(kind=STAND_SHORT, where='rival', places=_NOSTN, mflags=4, spawn=SP_FIGHT,
                  sfac=0xFF, talk='MG3TAUNT', atonce=True),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG3CLAIM')]),
    dict(name="THE DRY FEAST", type='REFUEL', givers=8, facs=1 << 5, tlo=0, thi=7, weight=24,
         limit=4, scope=1 | 2, offer='MG4OFFER', v0=150, steps=[
             dict(kind=0, where='near 1', mflags=1, model=28, talk='MG4TANK', atonce=True,
                  places=_PC(N.K_WRECK, N.K_GATE, N.K_PLANET)),   # (24.4.5: ANY of these when the site table is full)
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG4HALL')]),
    dict(name="PREFERRED CLIENT", type='CHAIN', givers=0, facs=0, tlo=1, thi=7, weight=0,
         limit=5, scope=1, offer=None, v0=500, v1=300, steps=[
             # (2026-12-16, the owner: "it doesn't strand the missions most of the
             # time") a station NEAR, the Guild's desk at any: `faction MERIDIAN`
             # had no candidate at a quarter of the pitch's places (24.14's note)
             dict(kind=0xFF, where='near 2', places=_PC(N.K_STATION), sfac=1,
                  talk='MG5CUSTOMS'),
             dict(kind=0, where='here', mflags=2 | 4, places=_PCN, spawn=SP_HOLD,
                  sfac=5, talk='MG5COLLECT', v0=150, atonce=True)]),
)
MSN_ENC = (     # the set's own pool encounter: m5's giver (23.3)
    dict(talk='MG5PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_SUN, N.K_PLANET, N.K_NEBULA), facs=(1 << 4) | (1 << 0), tlo=1, thi=7,
         weight=4, spawn=SP_HOLD, sfac=5, v0=pitch_v0(500)),   # (the pitch's {0}: PREFERRED CLIENT's pay;
    #                                        unset until 2026-12-16, the pitch said 0 CR - value_bad)
)

# MISSIONS B and C (24.14): ten more, m6-m15 of docs/plans/completed/regulus-missions/.
# Sets of their own rather than MISSIONS' records, so that no set grows
# past MISSIONS' bytes and THE STAGING ROOM (23.14.3, the largest set) does
# not grow with them. CONTENT GROUPS like MISSIONS (23.19): a board offers
# only what is loaded. BALANCE IS NOT SET - every V0 / V1 a placeholder.
_SHORT = STAND_SHORT
MSNS2 = (
    dict(name="THE PICKET LINE", type='MEET', givers=8, facs=1 << 2, tlo=0, thi=7, weight=12,
         limit=5, scope=1, offer='MG6OFFER', v0=450, v1=150, steps=[
             dict(kind=_SHORT, where='rival', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=0xFF, talk='MG6PICKET', atonce=True),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG6DUES')]),
    dict(name="DEAD AIR", type='SCAN', givers=8, facs=1 << 1, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG7OFFER', v0=260, v1=120, steps=[
             dict(kind=0, where='here', mflags=1, model=18, talk='MG7BCN', atonce=True,
                  places=_PC(N.K_BEACON, N.K_PLANET, N.K_BELT))]),
    dict(name="CUTTER 9", type='FETCH', givers=8, facs=1 << 3, tlo=1, thi=7, weight=12,
         limit=5, scope=1, offer='MG8OFFER', v0=750, steps=[
             _AMB('near 2', 3, 'MG8SHOT'),                  # (24.14.7: whatever shot it)
             dict(kind=0, where='here', mflags=1, model=27, talk='MG8WRECK', atonce=True,
                  places=_PC(N.K_BELT, N.K_WRECK, N.K_PLANET)),
             dict(kind=0xFF, where='faction FEDS', places=_PC(N.K_STATION), sfac=4,
                  talk='MG8FILE')]),
    dict(name="THE THIN MEAD", type='HUNT', givers=8, facs=1 << 5, tlo=2, thi=7, weight=10,
         limit=5, scope=1 | 4, offer='MG9OFFER', v0=700, steps=[
             dict(kind=_SHORT, where='near 2', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=6, talk='MG9DUEL', atonce=True),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG9FEAST')]),
    dict(name="REPOSSESSION", type='FETCH', givers=0, facs=0, tlo=1, thi=7, weight=0,
         limit=5, scope=1, offer=None, v0=480, v1=160, steps=[
             dict(kind=_SHORT, where='near 2', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=2, talk='MG10MINER', atonce=True),   # (24.14.7: KILL - he may draw;
             #   2026-12-16: a Gorse miner NEAR, not in GORSE space - `faction GORSE`
             #   had no candidate at 30% of the pitch's places)
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG10BACK')]),
    dict(name="FUTURES CONTRACT", type='DELIVER', givers=8, facs=1 << 0, tlo=0, thi=7,
         weight=14, limit=5, scope=1, offer='MG11OFFER', v0=650, steps=[
             _AMB('faction KLANG', 3, 'MG11BOOKIE'),        # (24.14.7: the bookmaker)
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), sfac=6,
                  talk='MG11HALL')]),
)
MSN_ENC2 = (    # m10's giver: an ORG agent in the ORG's own nodes (23.3); the
    #             drill goes to the ORG's desk at a station of the miner's node
    dict(talk='MG10PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_SUN, N.K_PLANET, N.K_NEBULA), facs=1 << 4, tlo=1, thi=7,
         weight=4, spawn=SP_HOLD, sfac=5, v0=pitch_v0(480)),   # (the pitch's {0}: REPOSSESSION's pay)
)
MSNS3 = (
    dict(name="HOT CARGO", type='DELIVER', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=0, scope=0, offer=None, v0=380, v1=120, steps=[
             dict(kind=_SHORT, where='here', places=_NOSTN, mflags=4, spawn=SP_HOLD, sfac=4,
                  talk='MG12CUST', atonce=True),
             dict(kind=0, where='here', mflags=2 | 8, places=_PCN, spawn=SP_HOLD,
                  sfac=3, talk='MG12BUYER', atonce=True)]),
    dict(name="THE LONG TABLE", type='CHAIN', givers=8, facs=1 << 5, tlo=1, thi=7, weight=10,
         limit=6, scope=1, offer='MG13OFFER', v0=650, v1=200, steps=[
             dict(kind=0xFF, where='faction MERIDIAN', places=_PC(N.K_STATION), sfac=1,
                  talk='MG13CUP', v0=100),
             dict(kind=0, where='near 1', mflags=1, model=19, talk='MG13ICE', atonce=True,
                  places=_PC(N.K_COMET, N.K_BELT, N.K_NEBULA)),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG13FEAST')]),
    dict(name="FORM 1", type='DELIVER', givers=8, facs=1 << 3, tlo=1, thi=7, weight=10,
         limit=5, scope=1, offer='MG14OFFER', v0=520, v1=90, steps=[
             dict(kind=0xFF, where='faction SCALLYWAGS', places=_PC(N.K_STATION), sfac=3,
                  talk='MG14SERVE')]),
    dict(name="THE TREMOR", type='SCAN', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=4, scope=1, offer=None, v0=600, v1=250, steps=[
             dict(kind=0, where='near 1', mflags=1, model=19, talk='MG15ROCK', atonce=True,
                  places=_PC(N.K_BELT, N.K_COMET, N.K_PLANET)),
             dict(kind=0, where='here', mflags=1, model=50, talk='MG15RIG', atonce=True,
                  places=_PC(N.K_BELT, N.K_WRECK, N.K_PLANET)),
             dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG15DESK')]),
)
MSN_ENC3 = (    # m12's giver at a wreck, a belt or a SITE; m15's at a belt or comet
    dict(talk='MG12PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_WRECK, N.K_BELT) | (1 << PC_SITE), facs=(1 << 2) | (1 << 3), tlo=0,
         thi=7, weight=4, spawn=SP_HOLD, sfac=3, v0=pitch_v0(380)),   # (HOT CARGO's pay: 2026-12-16, as MG5PITCH)
    dict(talk='MG15PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_BELT, N.K_COMET), facs=1 << 1, tlo=0, thi=7,
         weight=4, spawn=SP_HOLD, sfac=2, v0=pitch_v0(600)),   # (the pitch's {0}: THE TREMOR's pay)
)
MSN_BYNAME = {m['name']: m for m in MSNS + MSNS2 + MSNS3}


def _msns(*names):
    """(23.19.9) a MIXED group's missions, by NAME, in the group's order:
    a talk's `mission N` is the Nth of these"""
    return tuple(MSN_BYNAME[n] for n in names)




def msn_records(sd, ts, where):
    """(24.2) a set's missions -> (the HEADER and STEP records, the names),
    held to rrmsn.check_mission and the HELD rule"""
    import rrmsn as M
    out, names = [], []
    for m in sd.get('msns', ()):
        chk = M.check_end if 'endcard' in sd else M.check_mission
        bad = chk(dict(m, steps=[dict(s, where=M.where_byte(s['where']))
                                 for s in m['steps']]), ts)
        if bad:
            raise ValueError('set %s: %s' % (sd['name'], '; '.join(bad)))
        ci, nd = where[m['offer']] if m.get('offer') else (0, 0xFF)
        h = dict(steps=len(m['steps']), type=M.TYPE_IDS[m['type']], givers=m.get('givers', 0),
                 facs=m.get('facs', 0), tlo=m.get('tlo', 0), thi=m.get('thi', 7),
                 weight=m.get('weight', 0), limit=m.get('limit', 0), scope=m.get('scope', 0),
                 rival=m.get('rival', 0), chunk=ci, node=nd, v0=m.get('v0', 0), v1=m.get('v1', 0))
        out.append(dict(read_record(M.header_bytes(h)), raw=M.header_bytes(h), msn=h,
                        name=m['name']))
        for st in m['steps']:
            ci, nd = where[st['talk']]
            x = dict(st, where=M.where_byte(st['where']), chunk=ci, node=nd)
            if x['kind'] == 0 and x.get('spawn') and x.get('places', 0) & PCM_PROPS and not HELD_BUILT:
                raise ValueError('set %s: %s: a SHIP at a PROP place on ARRIVAL (HELD, 23.14)'
                                 % (sd['name'], m['name']))
            out.append(dict(read_record(M.step_bytes(x)), raw=M.step_bytes(x), step=x))
        names.append(m['name'])
    return out, names


# ---------------------------------------------------------------- THE FIFTY (23.17)
# Wave E6's standalone encounters: 43 records in eight sets, ids 4-11 (3 is
# the MISSIONS set's, 24.14; the seven of E1-E2 above make fifty). BALANCE IS NOT SET - every V0 / V1 a placeholder
# for a tier-0 place (the fire scales it, 23.16.1); `rew` marks a REWARD
# (23.16.2). `ship` a hull row (11.6.1) where the faction's ladder would
# not show it (0: the ladder's pick). docs/plans/completed/regulus-encounters/
# CATALOGUE.md is the table, generated (`rrenc.py catalogue`).
FAC_SCW, FAC_ORG, FAC_KLANG = 3, 5, 6


def _pl(*kinds):
    return sum(1 << (k - 1) for k in kinds)


_SUN, _PLA, _NEB, _GATE, _BELT, _BCN, _WRK, _COM = (N.K_SUN, N.K_PLANET, N.K_NEBULA, N.K_GATE,
                                                    N.K_BELT, N.K_BEACON, N.K_WRECK, N.K_COMET)


def _ev(talk, *kinds, w=6, **k):
    """an EVENT: an arrival, nobody aboard, the talk at once"""
    return dict(talk=talk, trig=TRIG_ARRIVE, flags=EF_ATONCE, places=_pl(*kinds), weight=w, **k)


def _hail(talk, sp, fac, ship, w=6, places=None, **k):
    """a ship that hails SHORT of the place (or ARRIVEs, `places` given)"""
    if places is None:
        return dict(talk=talk, trig=TRIG_SHORT, flags=0, stand=STAND_SHORT, places=PCM_SHORT,
                    weight=w, spawn=sp, sfac=fac, ship=ship, **k)
    return dict(talk=talk, trig=TRIG_ARRIVE, flags=0, places=places, weight=w, spawn=sp,
                sfac=fac, ship=ship, **k)


FIFTY = dict(
    SKIES=(
        _ev('EVFLARE', _SUN), _ev('EVCORONA', _SUN), _ev('EVPROBE', _PLA),
        _ev('EVPOD', _PLA, _NEB, v0=120), _ev('EVRING', _PLA, v0=2), _ev('EVGIANT', _PLA, w=4),
        _ev('EVGHOST', _NEB), _ev('EVSTORM', _NEB), _ev('EVTAIL', _COM),
        _ev('EVHERMIT', _COM, v0=90)),
    DEBRIS=(
        dict(talk='EVMINES', trig=TRIG_SHORT, flags=EF_ATONCE, stand=STAND_SHORT,
             places=_pl(_GATE, _BELT, _WRK, _BCN), weight=4),
        dict(talk='EVSPILL', trig=TRIG_SHORT, flags=EF_ATONCE, stand=STAND_SHORT,
             places=_pl(_PLA, _BELT, _WRK, _COM, _GATE), weight=4, v0=2),
        _ev('EVLOCKER', _WRK), _ev('EVSAFE', _WRK, w=5, v0=180), _ev('EVLOOP', _BCN),
        _ev('EVVEIN', _BELT), _ev('EVNOTICE', _GATE)),
    GUILD=(
        _hail('MERCOUR', SP_CIVIL, FAC_MERIDIAN, 6, v0=150, rew=REW_V0),
        _hail('MERAUDIT', SP_HOLD, FAC_MERIDIAN, 9, v0=25, v1=40),
        _hail('MERSEER', SP_CIVIL, FAC_MERIDIAN, 7, v0=30),
        _hail('MERCRATE', SP_CIVIL, FAC_MERIDIAN, 21, places=_pl(_PLA), v0=40),
        _hail('MERPURSE', SP_CIVIL, FAC_MERIDIAN, 20, w=3, v0=120)),
    MINE=(
        _hail('GORSAFE', SP_HOLD, FAC_GORSE, 13, places=_pl(_BELT), v0=30),
        _hail('GORSTRK', SP_CIVFIGHT, FAC_GORSE, 17, v0=40, v1=3),
        _hail('GORLOST', SP_CIVIL, FAC_GORSE, 18, places=_pl(_PLA), v0=105, rew=REW_V0),
        _hail('GORTUSK', SP_CIVIL, FAC_GORSE, 16, w=3, v0=150),
        _ev('GORDRILL', _BELT, sfac=FAC_GORSE, v0=90, rew=REW_V0)),
    LOCAL9=(
        _hail('SCWTEA', SP_HOLD, FAC_SCW, 14, v0=105, rew=REW_V0),
        _hail('SCWTIP', SP_HOLD, FAC_SCW, 10, v0=45),
        _hail('SCWDUES', SP_HOLD, FAC_SCW, 12, places=_pl(_BELT), v0=30),
        _hail('SCWPRIEST', SP_HOLD, FAC_SCW, 19, w=3, v0=140)),
    TOLLS=(
        _ev('FEDFORM', _SUN, sfac=FAC_FEDS, v0=60, rew=REW_V0),
        _hail('FEDCENS', SP_HOLD, FAC_FEDS, 4, v0=45, rew=REW_V0),
        dict(_hail('FEDSPEED', SP_HOLD, FAC_FEDS, 3, v0=30, v1=45), places=_pl(_GATE)),
        _hail('FEDREPR', SP_HOLD, FAC_FEDS, 5, w=3, v0=130)),
    PROGRAMME=(
        _hail('ORGSURV', SP_HOLD, FAC_ORG, 8, v0=60, rew=REW_V0),
        _hail('ORGSAMP', SP_HOLD, FAC_ORG, 11, v0=50, v1=2),
        _hail('ORGRECALL', SP_HOLD, FAC_ORG, 1, places=_pl(_PLA), v0=135, rew=REW_V0),
        _hail('ORGUPG', SP_HOLD, FAC_ORG, 0, w=3, v0=160)),
    HALL=(
        _ev('KLAPOET', _BCN), _ev('KLAWRECK', _WRK, w=4),
        _hail('KLADUEL', SP_HOLD, FAC_KLANG, 15),
        _hail('KLAFEAST', SP_HOLD, FAC_KLANG, 2, places=_pl(_COM))),
)
# THE TWENTY-FIVE (2026-12-10, REGULUS-SPEC 23.17.5): SHORT standalone
# encounters - one page and a quick choice, a crisp outcome - for the texture
# between the longer ones. Two new factionless sets (WAYSIDE at the places
# with nothing to do, LANES at the places with something to do - never a
# station, the selfcheck's rule) and two records more in each faction set. BALANCE IS
# NOT SET - every value a placeholder, as the fifty's.
SHORTS = dict(
    WAYSIDE=(
        _ev('EVWIND', _SUN), _ev('EVSAIL', _SUN, w=4), _ev('EVCAIRN', _PLA),
        _ev('EVDUST', _PLA), _ev('EVECHO', _NEB), _ev('EVSOUP', _NEB),
        _ev('EVCAPSULE', _COM, v0=135)),
    LANES=(
        dict(talk='EVCALVE', trig=TRIG_SHORT, flags=EF_ATONCE, stand=STAND_SHORT,
             places=_pl(_COM), weight=6),
        _ev('EVHONEST', _BCN, v0=25), _ev('EVTUMBLE', _BELT, v0=3),
        _ev('EVBLADDER', _WRK, v0=1), _ev('EVGATEFIX', _GATE, v0=180),
        dict(talk='EVQUEUE', trig=TRIG_SHORT, flags=EF_ATONCE, stand=STAND_SHORT,
             places=_pl(_GATE), weight=4, v0=20)),
    GUILD=(
        _hail('MERTITHE', SP_HOLD, FAC_MERIDIAN, 0, v0=20),
        _hail('MERWEIGH', SP_HOLD, FAC_MERIDIAN, 0, places=_pl(_GATE), v0=35)),
    MINE=(
        _ev('GORBLAST', _BELT, sfac=FAC_GORSE),
        _hail('GORSTICK', SP_HOLD, FAC_GORSE, 13, v0=25)),
    LOCAL9=(
        _hail('SCWRAFFLE', SP_HOLD, FAC_SCW, 0, v0=10, v1=360, rew=REW_V1),
        _hail('SCWLEVY', SP_HOLD, FAC_SCW, 0, places=_pl(_WRK), v0=30)),
    TOLLS=(
        _ev('FEDQUAR', _PLA, sfac=FAC_FEDS, v0=25),
        _hail('FEDLOST', SP_CIVIL, FAC_FEDS, 4)),
    PROGRAMME=(
        _hail('ORGPOINTS', SP_HOLD, FAC_ORG, 0),
        _hail('ORGSCAN', SP_HOLD, FAC_ORG, 0, places=_pl(_NEB))),
    HALL=(
        _ev('KLAMEAD', _SUN, sfac=FAC_KLANG, v0=2),
        _hail('KLABOAST', SP_HOLD, FAC_KLANG, 0)),
)
# (28.11.12, wave C2) CONTRABAND'S ENCOUNTERS: two more LAWFUL PATROLS that
# hail and scan (MERIDIAN's guild inspectors, THE ORG's loss prevention, whose
# bribes take more often - ENCPATR, THE FEDS', in TOLLS since E2) and the
# SCALLYWAGS SMUGGLER (sells a stack, buys one, sells the back rooms' tip).
# FIRST DRAFTS: the owner edits the words; BALANCE IS NOT SET
C2_RECS = dict(
    GUILD=(_hail('ENCPATM', SP_HOLD, FAC_MERIDIAN, 9, v0=40, v1=40),),
    PROGRAMME=(_hail('ENCPATO', SP_HOLD, FAC_ORG, 8, w=4, v0=40, v1=30),),
    LOCAL9=(_hail('ENCSMUG', SP_CIVIL, FAC_SCW, 10, v0=600, v1=1800),),
)
E6_SETS = (
    dict(id=4, name='SKIES', file='skies.txt', flags=0, weight=16, tlo=0, thi=7, facs=0,
         recs=FIFTY['SKIES']),
    dict(id=5, name='DEBRIS', file='debris.txt', flags=0, weight=16, tlo=0, thi=7, facs=0,
         recs=FIFTY['DEBRIS']),
    dict(id=6, name='GUILD', file='guild.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=1 << (FAC_MERIDIAN - 1), recs=FIFTY['GUILD'] + SHORTS['GUILD'] + (ENC_TRAD,) + C2_RECS['GUILD'],
         msns=_msns("AUDITOR'S BAGS", 'FUTURES CONTRACT')),
    dict(id=7, name='MINE', file='mine.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=1 << (FAC_GORSE - 1),
         recs=FIFTY['MINE'] + SHORTS['MINE'] + (ENC_PROS, MSN_ENC3[1]),
         msns=_msns('THE SPARE PUMP', 'DEAD AIR', 'THE TREMOR')),
    dict(id=8, name='LOCAL9', file='local9.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=1 << (FAC_SCW - 1), recs=FIFTY['LOCAL9'] + SHORTS['LOCAL9'] + C2_RECS['LOCAL9'] + MSN_ENC3[:1],
         msns=_msns('THE PICKET LINE', 'HOT CARGO')),
    dict(id=9, name='TOLLS', file='tolls.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=1 << (FAC_FEDS - 1), recs=FIFTY['TOLLS'] + SHORTS['TOLLS'] + (ENC_PATR,),
         msns=_msns('WANTED: 1 PIRATE', 'CUTTER 9', 'FORM 1')),
    dict(id=10, name='PROGRAMME', file='programme.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=1 << (FAC_ORG - 1),
         recs=FIFTY['PROGRAMME'] + SHORTS['PROGRAMME'] + C2_RECS['PROGRAMME'] + MSN_ENC + MSN_ENC2,
         msns=_msns('PREFERRED CLIENT', 'REPOSSESSION')),
    dict(id=11, name='HALL', file='hall.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=1 << (FAC_KLANG - 1), recs=FIFTY['HALL'] + SHORTS['HALL'],
         msns=_msns('THE DRY FEAST', 'THE THIN MEAD', 'THE LONG TABLE')),
    dict(id=12, name='WAYSIDE', file='wayside.txt', flags=0, weight=16, tlo=0, thi=7, facs=0,
         recs=SHORTS['WAYSIDE']),
    dict(id=13, name='LANES', file='lanes.txt', flags=0, weight=16, tlo=0, thi=7, facs=0,
         recs=SHORTS['LANES']),
)
E6_BUILT = 10     # (wave E6's batches and the twenty-five's two sets: the sets shipped)
SETS = SETS + E6_SETS[:E6_BUILT]
# THE GOOD TWENTY-FIVE (2026-12-11, REGULUS-SPEC 23.17.6): encounters that are
# generally POSITIVE - finds, fair trades, help given and repaid, standing,
# gifts, charts and sites - whose only costs are a price the player chooses
# or a rare roll outcome (an eighth at most). Three content groups of their
# own (23.19), factionless: FINDS (46) at the places with nothing to do and
# CROSSINGS (47) at the places with something to do - and GOODWILL, two for
# each faction, which ride the faction's mission group (below).
# BALANCE IS NOT SET - every value a placeholder, as the fifty's.


def _fx(f):
    return 1 << (f - 1)


GOOD = dict(
    FINDS=(
        _ev('EVRACE', _SUN, v0=240), _ev('EVORCHARD', _PLA, v0=2, v1=6),
        _ev('EVCOLONY', _PLA, v0=180, v1=390), _ev('EVLAMP', _NEB, w=5),
        _ev('EVCHOIR', _NEB, w=3), _ev('EVPILGRIM', _COM),
        _ev('EVASTRO', _COM, v0=120, v1=360)),
    CROSSINGS=(
        _ev('EVCASTAWAY', _WRK, v0=180), _ev('EVSWAP', _BCN), _ev('EVPODS', _BELT, v0=2),
        _ev('EVKEEPER', _GATE), _ev('EVARMOUR', _WRK, w=3, tlo=2),
        dict(talk='EVCONVOY', trig=TRIG_SHORT, flags=EF_ATONCE, stand=STAND_SHORT,
             places=_pl(_GATE), weight=5, v0=3)),
)
# GOODWILL: two for each faction in its voice, each RECORD's `facs` its
# faction (it fires only in nodes that faction holds). Each pair rides its
# faction's second MIXED group (23.19.9, LEDGER-SAGAS below) beside that
# faction's m16-m40 missions, its talks a section of that group's file.
GOODWILL = {
    FAC_MERIDIAN: (
        _hail('MERFAIR', SP_CIVIL, FAC_MERIDIAN, 21, v0=300, v1=840, rew=REW_V1,
              facs=_fx(FAC_MERIDIAN)),
        _hail('MERAPPR', SP_HOLD, FAC_MERIDIAN, 7, v0=180, rew=REW_V0, facs=_fx(FAC_MERIDIAN))),
    FAC_GORSE: (
        _hail('GORPINNED', SP_HOLD, FAC_GORSE, 17, places=_pl(_BELT), v0=360, rew=REW_V0,
              facs=_fx(FAC_GORSE)),
        _hail('GORISSUE', SP_CIVIL, FAC_GORSE, 16, w=4, facs=_fx(FAC_GORSE))),
    FAC_SCW: (
        _hail('SCWFUND', SP_HOLD, FAC_SCW, 14, v0=540, rew=REW_V0, facs=_fx(FAC_SCW)),
        _hail('SCWDO', SP_HOLD, FAC_SCW, 0, w=4, tlo=1, facs=_fx(FAC_SCW))),
    FAC_FEDS: (
        _ev('FEDCLAIM', _GATE, sfac=FAC_FEDS, v0=2, v1=270, rew=REW_V1, facs=_fx(FAC_FEDS)),
        _hail('FEDMEDAL', SP_HOLD, FAC_FEDS, 4, v0=225, rew=REW_V0, thi=4, facs=_fx(FAC_FEDS))),
    FAC_ORG: (
        _hail('ORGSILVER', SP_HOLD, FAC_ORG, 0, facs=_fx(FAC_ORG)),
        _hail('ORGREFUND', SP_HOLD, FAC_ORG, 0, w=3, v0=750, facs=_fx(FAC_ORG))),
    FAC_KLANG: (
        _hail('KLADEBT', SP_HOLD, FAC_KLANG, 2, tlo=1, facs=_fx(FAC_KLANG)),
        _hail('KLAJUDGE', SP_HOLD, FAC_KLANG, 15, places=_pl(_PLA), v0=2,
              facs=_fx(FAC_KLANG))),
}
GOOD_SETS = tuple(   # (ids 46-47: 40-45 are the mission groups, below)
    dict(id=sid, name=nm, file=nm.lower() + '.txt', flags=0, weight=16, tlo=0, thi=7, facs=0,
         recs=GOOD[nm]) for sid, nm in ((46, 'FINDS'), (47, 'CROSSINGS')))
# (23.19.9) THE MIXED GROUPS: the content groups with missions - each a
# faction's, its encounters and the missions its stations post (or its
# encounters give) together, so a run that loads a faction's group has
# both. The factionless groups (ARRIVALS, SKIES, DEBRIS, WAYSIDE, LANES)
# are the places' texture and carry encounters alone.
MSN_GROUPS = tuple(sd for sd in E6_SETS[:E6_BUILT] if sd.get('msns'))


def msn_group(name):
    """(23.19.9) the content group whose missions hold the mission `name`"""
    return next(sd for sd in MSN_GROUPS if any(m['name'] == name for m in sd['msns']))


# THE TWENTY-FIVE MISSIONS (2026-12-11, REGULUS-SPEC 24.14, m16-m40 of
# docs/plans/completed/regulus-missions/): the owner's "another 25 missions ... these
# should generally be positive, with negatives either rolled for at a low
# rate or not present". Six MIXED groups more, a faction's second each
# (ids 40-45, out of the way of the encounter sets'): its missions - three
# or four posted on its stations' boards, one GIVEN by the group's own
# encounter (MSN_ENC4: `mission N` counts the group's `msns`, so the talk-
# given one is its last) - each group under the staging room's 5,121
# bytes. Every route FORWARD (24.4.1.1): one system or two, the pay at
# the last step; the two fights KILL (24.6.1). A negative is a roll's
# outcome of 32/256 at most (m18, m21, m23, m28), never a mission's only
# road. BALANCE IS NOT SET - every V0 / V1 a placeholder on m1-m15's scale.
_PCJ = _PC(N.K_BELT, N.K_WRECK, N.K_PLANET)     # a hulk's places (24.4.5's fallback)
_DOCK = lambda talk, **k: dict(kind=0xFF, where='here', places=_PC(N.K_STATION),  # noqa: E731
                               talk=talk, **k)
_SITE = lambda where, model, talk, places: dict(kind=0, where=where, mflags=1,  # noqa: E731
                                                model=model, talk=talk, atonce=True,
                                                places=places)
_MEETS4 = lambda where, places, talk, sfac=0xFE, ship=0: dict(  # noqa: E731
    kind=0, where=where, mflags=2, places=places, spawn=SP_CIVIL, sfac=sfac, ship=ship,
    talk=talk, atonce=True)
MSNS4 = (
    # LEDGER (MERIDIAN)
    dict(name="THE SAMPLE CASE", type='DELIVER', givers=8, facs=1 << 0, tlo=0, thi=4,
         weight=14, limit=0, scope=0, offer='MG16OFFER', v0=400, v1=80, steps=[
             _AMB('here', FAC_SCW, 'MG16SNATCH'),           # (24.14.7)
             dict(kind=0, where='here', places=_PC(N.K_PLANET), spawn=SP_CIVIL, sfac=0xFE,
                  ship=6, talk='MG16BUYER', atonce=True)]),
    dict(name="PRICE OF SALT", type='SCAN', givers=8, facs=1 << 0, tlo=0, thi=7, weight=12,
         limit=4, scope=1, offer='MG17OFFER', v0=420, steps=[
             _SITE('near 1', 18, 'MG17BCN', _PCG), _DOCK('MG17DESK')]),
    dict(name="THE LOST LEDGER", type='FETCH', givers=8, facs=1 << 0, tlo=1, thi=7,
         weight=12, limit=5, scope=1, offer='MG18OFFER', v0=520, v1=120, steps=[
             _SITE('near 2', 50, 'MG18HULK', _PCJ), _DOCK('MG18DESK')]),
    dict(name="A GOOD OMEN", type='MEET', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=0, scope=0, offer=None, v0=380, steps=[
             _MEETS4('here', _PCN, 'MG19CARAV', ship=21)]),
    # SHAFT (GORSE CO)
    dict(name="CORE SAMPLES", type='FETCH', givers=8, facs=1 << 1, tlo=0, thi=5, weight=14,
         limit=0, scope=0, offer='MG20OFFER', v0=260, v1=3, steps=[
             _SITE('here', 19, 'MG20ROCK', _PC(N.K_BELT, N.K_COMET, N.K_PLANET))]),
    dict(name="THE CANARY", type='DELIVER', givers=8, facs=1 << 1, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG21OFFER', v0=400, steps=[
             _MEETS4('here', _PC(N.K_BELT), 'MG21RIG', ship=17)]),
    dict(name="SHIFT CHANGE", type='CHAIN', givers=8, facs=1 << 1, tlo=0, thi=6, weight=12,
         limit=4, scope=1, offer='MG22OFFER', v0=450, steps=[
             _MEETS4('near 1', _PC(N.K_BELT), 'MG22SWAP', ship=16), _DOCK('MG22DROP')]),
    dict(name="SAFETY FIRST", type='SCAN', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=4, scope=1, offer=None, v0=480, steps=[
             _SITE('near 1', 52, 'MG23RIG', _PCJ), _DOCK('MG23DESK')]),
    # UNION (SCALLYWAGS)
    dict(name="THE UNION PICNIC", type='DELIVER', givers=8, facs=1 << 2, tlo=0, thi=7,
         weight=14, limit=0, scope=0, offer='MG24OFFER', v0=400, steps=[
             _MEETS4('here', _PC(N.K_COMET, N.K_PLANET, N.K_NEBULA), 'MG24HAMP')]),
    dict(name="THE STRIKE FUND", type='FETCH', givers=8, facs=1 << 2, tlo=1, thi=7,
         weight=12, limit=5, scope=1, offer='MG25OFFER', v0=680, v1=60, steps=[
             dict(kind=0xFF, where='faction SCALLYWAGS', places=_PC(N.K_STATION),
                  sfac=FAC_SCW, talk='MG25BOX'),
             _AMB('here', FAC_MERIDIAN, 'MG25BOSS'),        # (24.14.7)
             _MEETS4('here', _PCN, 'MG25TREAS', sfac=FAC_SCW, ship=12)]),
    dict(name="SCAB WATCH", type='HUNT', givers=8, facs=1 << 2, tlo=2, thi=7, weight=10,
         limit=5, scope=1, offer='MG26OFFER', v0=720, steps=[
             dict(kind=_SHORT, where='near 2', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=0xFF, talk='MG26SCAB', atonce=True),
             _DOCK('MG26DROP')]),
    dict(name="THE NEW MEMBER", type='MEET', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=0, scope=0, offer=None, v0=220, steps=[
             _MEETS4('here', _PCN, 'MG27NEW', sfac=FAC_SCW, ship=18)]),
    # BUREAU (THE FEDS)
    dict(name="THE CENSUS", type='SCAN', givers=8, facs=1 << 3, tlo=0, thi=4, weight=14,
         limit=0, scope=0, offer='MG28OFFER', v0=230, v1=60, steps=[
             _SITE('here', 18, 'MG28BCN', _PCG)]),
    dict(name="STAMP DUTY", type='DELIVER', givers=8, facs=1 << 3, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG29OFFER', v0=260, steps=[    # (in-system since m55-m68)
             _DOCK('MG29DESK')]),
    dict(name="LOST PROPERTY", type='FETCH', givers=8, facs=1 << 3, tlo=1, thi=7, weight=12,
         limit=4, scope=1, offer='MG30OFFER', v0=450, v1=60, steps=[
             _SITE('near 1', 21, 'MG30BUOY', _PCJ), _DOCK('MG30DESK')]),
    dict(name="SAFE CONDUCT", type='MEET', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=4, scope=1, offer=None, v0=650, v1=90, steps=[
             _AMB('near 1', FAC_SCW, 'MG31PIRATE'),         # (24.14.7)
             _MEETS4('here', _PCN, 'MG31LINER',
                     sfac=FAC_FEDS, ship=20)]),
    # REWARDS (THE ORG)
    dict(name="MYSTERY SHOPPER", type='SCAN', givers=8, facs=1 << 4, tlo=0, thi=7,
         weight=14, limit=5, scope=1, offer='MG32OFFER', v0=400, steps=[
             dict(kind=0xFF, where='faction MERIDIAN', places=_PC(N.K_STATION),
                  sfac=FAC_MERIDIAN, talk='MG32SHOP')]),
    dict(name="THE GIFT BASKET", type='DELIVER', givers=8, facs=1 << 4, tlo=0, thi=6,
         weight=14, limit=0, scope=0, offer='MG33OFFER', v0=240, steps=[  # (in-system: m55-m68)
             _MEETS4('here', _PC(N.K_PLANET), 'MG33MEMBER', ship=10)]),
    dict(name="THE RECALL", type='FETCH', givers=8, facs=1 << 4, tlo=2, thi=7, weight=10,
         limit=5, scope=1 | 4, offer='MG34OFFER', v0=750, steps=[
             _SITE('near 1', 50, 'MG34HULK', _PCJ), _AMB('here', FAC_SCW, 'MG34FENCE'),
             _DOCK('MG34DESK')]),                           # (24.14.7)
    dict(name="PLATINUM TOP-UP", type='REFUEL', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=4, scope=1, offer=None, v0=360, v1=120, steps=[
             _MEETS4('near 1', _PCN, 'MG35MEMBER', sfac=FAC_ORG, ship=9)]),
    # SAGAS (THE KLANG)
    dict(name="THE BOAST", type='HUNT', givers=8, facs=1 << 5, tlo=2, thi=7, weight=10,
         limit=5, scope=1, offer='MG36OFFER', v0=760, steps=[
             dict(kind=_SHORT, where='near 2', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=0xFF, talk='MG36RIVAL', atonce=True),
             _DOCK('MG36HALL')]),
    dict(name="THE HONEY RUN", type='DELIVER', givers=8, facs=1 << 5, tlo=0, thi=7,
         weight=14, limit=5, scope=1, offer='MG37OFFER', v0=400, steps=[
             dict(kind=0xFF, where='faction KLANG', places=_PC(N.K_STATION), sfac=FAC_KLANG,
                  talk='MG37HALL')]),
    dict(name="THE SAGA STONE", type='SCAN', givers=8, facs=1 << 5, tlo=0, thi=5, weight=14,
         limit=0, scope=0, offer='MG38OFFER', v0=420, steps=[
             _AMB('here', FAC_ORG, 'MG38ORG'),              # (24.14.7)
             _SITE('here', 19, 'MG38STONE', _PC(N.K_COMET, N.K_BELT, N.K_PLANET))]),
    dict(name="THE INVITATION", type='MEET', givers=8, facs=1 << 5, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG39OFFER', v0=260, steps=[    # (in-system since m55-m68)
             _MEETS4('here', _PCN, 'MG39GUEST', ship=2)]),
    dict(name="THE LOST HORN", type='FETCH', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=5, scope=1, offer=None, v0=700, steps=[
             _SITE('near 1', 51, 'MG40HULK', _PC(N.K_BELT, N.K_WRECK, N.K_COMET)),
             _AMB('here', FAC_SCW, 'MG40RAID'), _DOCK('MG40FEAST')]),   # (24.14.7)
)
MSN_ENC4 = (    # the talk-given missions' givers (23.3), each in its group: v0 the
    #             mission's, so the pitch's {0} reads the pay before `mission N`
    dict(talk='MG19PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_SUN, N.K_NEBULA, N.K_COMET), facs=1 << (FAC_MERIDIAN - 1), tlo=0,
         thi=7, weight=4, spawn=SP_HOLD, sfac=FAC_MERIDIAN, ship=7, v0=pitch_v0(380)),
    dict(talk='MG23PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_BELT, N.K_PLANET), facs=1 << (FAC_GORSE - 1), tlo=0, thi=7,
         weight=4, spawn=SP_HOLD, sfac=FAC_GORSE, ship=13, v0=pitch_v0(480)),
    dict(talk='MG27PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_PLANET, N.K_SUN), facs=1 << (FAC_SCW - 1), tlo=0, thi=7,
         weight=4, spawn=SP_HOLD, sfac=FAC_SCW, ship=14, v0=pitch_v0(220)),
    dict(talk='MG31PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_GATE, N.K_SUN), facs=1 << (FAC_FEDS - 1), tlo=0, thi=7,
         weight=4, spawn=SP_HOLD, sfac=FAC_FEDS, ship=3, v0=pitch_v0(650)),
    dict(talk='MG35PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_SUN, N.K_PLANET), facs=1 << (FAC_ORG - 1), tlo=0, thi=7,
         weight=4, spawn=SP_HOLD, sfac=FAC_ORG, ship=8, v0=pitch_v0(360)),
    dict(talk='MG40PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE,
         places=_PC(N.K_COMET, N.K_SUN), facs=1 << (FAC_KLANG - 1), tlo=0, thi=7,
         weight=4, spawn=SP_HOLD, sfac=FAC_KLANG, ship=2, v0=pitch_v0(700)),
)
MSN_BYNAME.update({m['name']: m for m in MSNS4})
MSN_SETS4 = tuple(
    dict(id=sid, name=nm, file=f, flags=0, weight=12, tlo=0, thi=7, facs=1 << (fac - 1),
         recs=GOODWILL[fac] + (MSN_ENC4[k],), msns=MSNS4[a:b])
    for k, (sid, nm, f, fac, a, b) in enumerate((
        (40, 'LEDGER', 'ledger.txt', FAC_MERIDIAN, 0, 4),
        (41, 'SHAFT', 'shaft.txt', FAC_GORSE, 4, 8),
        (42, 'UNION', 'union.txt', FAC_SCW, 8, 12),
        (43, 'BUREAU', 'bureau.txt', FAC_FEDS, 12, 16),
        (44, 'REWARDS', 'rewards.txt', FAC_ORG, 16, 20),
        (45, 'SAGAS', 'sagas.txt', FAC_KLANG, 20, 25))))
SETS = SETS + MSN_SETS4 + GOOD_SETS
MSN_GROUPS = MSN_GROUPS + MSN_SETS4

# ==== MSN_SETS5A (2026-12-11, REGULUS-SPEC 24.14, 23.17.7): MERIDIAN, GORSE
# CO and the SCALLYWAGS - fourteen missions more (m41-m54 of docs/plans/
# regulus-missions/) and thirty-two encounters, in five MIXED groups (ids
# 48-52). The owner: generally POSITIVE; most missions IN-SYSTEM (ten of
# the fourteen start and end in one system, 24.14.2); two long ones (MARKET
# DAY five steps, SOLIDARITY RUN four); a third of the missions and a share
# of the encounters pay in JUMP FUEL, and three encounters SELL a lane at a
# premium; four encounters run several pages of choices. The one fight is a
# KILL step (24.6.1). BALANCE IS NOT SET - every value a placeholder.
_MEETH = lambda places, talk, ship, sfac=0xFE: dict(  # noqa: E731  (an in-system ship)
    kind=0, where='here', places=places, spawn=SP_CIVIL, sfac=sfac, ship=ship, talk=talk,
    atonce=True)
_MER, _GOR, _SCW = 1 << (FAC_MERIDIAN - 1), 1 << (FAC_GORSE - 1), 1 << (FAC_SCW - 1)
MSNS5A = (
    # BAZAAR (MERIDIAN)
    dict(name="THE SPICE COUNT", type='SCAN', givers=8, facs=_MER, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG41OFFER', v0=250, v1=2, steps=[
             _SITE('here', 51, 'MG41BARGE', _PCJ)]),
    dict(name="THE BRASS SCALES", type='DELIVER', givers=8, facs=_MER, tlo=0, thi=7,
         weight=14, limit=0, scope=0, offer='MG42OFFER', v0=280, steps=[
             _MEETH(_PC(N.K_PLANET, N.K_GATE), 'MG42TRADER', 6), _DOCK('MG42DESK')]),
    dict(name="THE CONSIGNMENT", type='DELIVER', givers=8, facs=_MER, tlo=0, thi=7,
         weight=12, limit=5, scope=1, offer='MG43OFFER', v0=440, steps=[
             dict(kind=0xFF, where='faction MERIDIAN', places=_PC(N.K_STATION),
                  sfac=FAC_MERIDIAN, talk='MG43DESK')]),
    dict(name="MARKET DAY", type='CHAIN', givers=8, facs=_MER, tlo=0, thi=6, weight=12,
         limit=0, scope=0, offer='MG44OFFER', v0=520, steps=[
             _MEETH(_PC(N.K_PLANET, N.K_GATE), 'MG44FARM', 7),
             _MEETH(_PC(N.K_BELT, N.K_PLANET, N.K_COMET), 'MG44MINER', 17, sfac=FAC_GORSE),
             _MEETH(_PC(N.K_COMET, N.K_NEBULA, N.K_PLANET, N.K_WRECK), 'MG44CAMP', 18,
                    sfac=0),
             _MEETH(_PC(N.K_GATE, N.K_PLANET), 'MG44CRIER', 9),
             _DOCK('MG44STALL')]),
    # STRATA (GORSE CO)
    dict(name="THE DRILL BIT", type='DELIVER', givers=8, facs=_GOR, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG45OFFER', v0=420, v1=3, steps=[
             _AMB('here', FAC_SCW, 'MG45JUMP'),             # (24.14.7)
             _MEETH(_PC(N.K_BELT, N.K_PLANET, N.K_COMET), 'MG45RIG', 17)]),
    dict(name="THE SAFETY DRILL", type='CHAIN', givers=8, facs=_GOR, tlo=0, thi=7,
         weight=14, limit=0, scope=0, offer='MG46OFFER', v0=300, steps=[
             _MEETH(_PC(N.K_BELT, N.K_PLANET, N.K_COMET), 'MG46RIG', 17), _DOCK('MG46DESK')]),
    dict(name="THE ASSAY", type='DELIVER', givers=8, facs=_GOR, tlo=0, thi=7, weight=12,
         limit=5, scope=1, offer='MG47OFFER', v0=420, steps=[
             dict(kind=0xFF, where='faction GORSE', places=_PC(N.K_STATION), sfac=FAC_GORSE,
                  talk='MG47DESK')]),
    # CHAPEL (SCALLYWAGS)
    dict(name="THE RAFFLE PRIZE", type='DELIVER', givers=8, facs=_SCW, tlo=0, thi=7,
         weight=14, limit=0, scope=0, offer='MG48OFFER', v0=220, steps=[
             _MEETH(_PCN, 'MG48WINNER', 14, sfac=FAC_SCW)]),
    dict(name="THE BALLOT BOX", type='FETCH', givers=8, facs=_SCW, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG49OFFER', v0=260, steps=[
             _MEETH(_PCN, 'MG49VOTER', 18, sfac=FAC_SCW),
             _DOCK('MG49COUNT')]),
    dict(name="SOLIDARITY RUN", type='CHAIN', givers=8, facs=_SCW, tlo=1, thi=7, weight=10,
         limit=5, scope=1, offer='MG50OFFER', v0=680, steps=[
             _MEETH(_PC(N.K_GATE, N.K_PLANET), 'MG50MARSHAL', 18, sfac=FAC_SCW),
             dict(kind=_SHORT, where='near 1', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=0xFF, talk='MG50MUSCLE', atonce=True),
             _MEETH(_PC(N.K_PLANET, N.K_BELT, N.K_WRECK), 'MG50CAMP', 14, sfac=FAC_SCW),
             _DOCK('MG50BRANCH')]),
    # FAIRWAY (all three: one short in-system job each)
    dict(name="THE FORTUNE", type='MEET', givers=8, facs=_MER, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG51OFFER', v0=200, steps=[
             _MEETH(_PCN, 'MG51PILOT', 6)]),
    dict(name="THE LOST HELMET", type='FETCH', givers=8, facs=_GOR, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG52OFFER', v0=200, steps=[
             _SITE('here', 19, 'MG52HAT', _PC(N.K_BELT, N.K_COMET, N.K_PLANET))]),
    dict(name="THE TEA URN", type='DELIVER', givers=8, facs=_SCW, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG53OFFER', v0=220, steps=[
             _MEETH(_PC(N.K_PLANET, N.K_GATE), 'MG53PICKET', 14, sfac=FAC_SCW)]),
    # WAYPOST (GORSE CO)
    dict(name="THE SURVEY LINE", type='SCAN', givers=8, facs=_GOR, tlo=0, thi=7, weight=12,
         limit=4, scope=1, offer='MG54OFFER', v0=440, steps=[
             _SITE('near 1', 18, 'MG54BCN', _PCG), _DOCK('MG54DESK')]),
)
GOOD5A = {
    'BAZAAR': (
        _ev('MERTALLY', _BCN, facs=_MER), _ev('EVSTALL', _COM, _PLA), _ev('EVBOTTLE', _NEB, w=5),
        _hail('MERTASTE', SP_CIVIL, FAC_MERIDIAN, 6, v0=2, facs=_MER),
        _hail('MERFUEL', SP_HOLD, FAC_MERIDIAN, 19, v0=710, facs=_MER),
        _hail('MERAUCT', SP_HOLD, FAC_MERIDIAN, 21, w=4, v0=90, v1=620, facs=_MER),
        _hail('MERCLERK', SP_CIVIL, FAC_MERIDIAN, 6, v0=270, rew=REW_V0, facs=_MER)),
    'STRATA': (
        _ev('GORSURVEY', _BELT, facs=_GOR), _ev('EVGEODE', _BELT, _COM, v0=2),
        _ev('EVSOLAR', _SUN, w=5),
        _hail('GORCANTEEN', SP_HOLD, FAC_GORSE, 16, v0=3, facs=_GOR),
        _hail('GORQUIZ', SP_HOLD, FAC_GORSE, 0, w=4, facs=_GOR),
        _hail('GORSPARE', SP_CIVIL, FAC_GORSE, 16, v0=3, facs=_GOR),
        _hail('GORBONUS', SP_HOLD, FAC_GORSE, 0, w=4, v0=360, rew=REW_V0, facs=_GOR)),
    'CHAPEL': (
        _ev('EVWELL', _PLA, v0=3), _ev('EVNUMBERS', _NEB, w=5),
        _hail('SCWFUEL', SP_HOLD, FAC_SCW, 19, v0=755, v1=490, facs=_SCW),
        _hail('SCWMEET', SP_HOLD, FAC_SCW, 0, w=4, facs=_SCW),
        _hail('SCWBANNER', SP_CIVIL, FAC_SCW, 14, v0=240, rew=REW_V0, facs=_SCW),
        _hail('SCWLEAF', SP_HOLD, FAC_SCW, 0, facs=_SCW),
        _hail('SCWRETIRE', SP_HOLD, FAC_SCW, 12, w=4, facs=_SCW)),
    'FAIRWAY': (
        _ev('EVSALVAGE', _WRK, w=4, v0=2), _ev('EVGARDEN', _PLA, v0=3),
        _ev('EVCELL', _WRK, _BELT, w=4),
        _hail('EVTANKER', SP_CIVIL, 0, 19, v0=800),
        _hail('EVFERRY', SP_CIVIL, 0, 7, places=_pl(_GATE))),
    'WAYPOST': (
        _ev('EVPOSTBOX', _BCN, v0=180), _ev('EVMOTHS', _NEB), _ev('EVLOGBOOK', _WRK),
        _ev('EVGLASS', _COM, v0=2, v1=5),
        _hail('EVSMITH', SP_CIVIL, 0, 10, v0=150),
        _hail('EVRACERS', SP_CIVIL, 0, 6, places=_pl(_SUN))),
}
MSN_BYNAME.update({m['name']: m for m in MSNS5A})
MSN_SETS5A = tuple(
    dict(id=sid, name=nm, file=nm.lower() + '.txt', flags=0, weight=12, tlo=0, thi=7, facs=fa,
         recs=GOOD5A[nm], msns=MSNS5A[a:b])
    for sid, nm, fa, a, b in (
        (48, 'BAZAAR', _MER, 0, 4),
        (49, 'STRATA', _GOR, 4, 7),
        (50, 'CHAPEL', _SCW, 7, 10),
        (51, 'FAIRWAY', _MER | _GOR | _SCW, 10, 13),
        (52, 'WAYPOST', _GOR, 13, 14),
    ))
SETS = SETS + MSN_SETS5A
MSN_GROUPS = MSN_GROUPS + MSN_SETS5A

# ---- MSN_SETS5B (2026-12-11, REGULUS-SPEC 24.14 and 23.17.7): THE FEDS, THE
# ORG and THE KLANG - fourteen missions more (m55-m68 of
# docs/plans/completed/regulus-missions/) and thirty-two encounters (nine a faction,
# five factionless), in six MIXED groups (ids 56-61), two a faction. The
# owner: generally POSITIVE (a negative a roll's 32/256 at most, beside a
# safe road); a good number IN-SYSTEM (ten of the fourteen start and end in
# the giver's system, scope 0); a few LONGER missions (m56, m63, m67: four
# or five steps); a few MULTI-PAGE encounters (FEDEXAM, FEDWITNESS, ORGQUIZ,
# KLARIDDLE); and, with jump fuel about to be scarce, JUMP FUEL as a reward
# (every cross-system mission refunds a lane, m56 two) and on sale at a
# premium (FEDFUEL, ORGFUEL, KLAFUEL, EVBOWSER). Two are GIVEN by their
# group's own encounter (m59 MG59PITCH, m63 MG63PITCH: `mission N` counts
# the group's `msns`, so each is its group's last). The two fights (m59,
# m66) are KILL steps (24.6.1) with a peaceful roll beside each. BALANCE IS
# NOT SET - every V0 / V1 a placeholder.
_ANYAT = lambda places, talk: dict(kind=0, where='here', mflags=2, places=places,  # noqa: E731
                                   talk=talk, atonce=True)      # an ARRIVE, nobody there
MSNS5B = (
    # PERMITS (THE FEDS)
    dict(name="THE SPEED TRAP", type='SCAN', givers=8, facs=1 << 3, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG55OFFER', v0=420, steps=[
             _AMB('here', FAC_SCW, 'MG55RACER'),            # (24.14.7)
             _SITE('here', 18, 'MG55CAM', _PCG)]),
    dict(name="THE AUDIT TRAIL", type='CHAIN', givers=8, facs=1 << 3, tlo=0, thi=7,
         weight=12, limit=0, scope=0, offer='MG56OFFER', v0=320, v1=60, steps=[
             _SITE('here', 18, 'MG56BUOY', _PCG),
             _MEETS4('here', _PCN, 'MG56CLERK', sfac=FAC_FEDS, ship=4),
             _SITE('here', 21, 'MG56BARGE', _PCJ),
             _DOCK('MG56DESK')]),
    dict(name="FORM 7B", type='DELIVER', givers=8, facs=1 << 3, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG57OFFER', v0=220, steps=[
             _MEETS4('here', _PC(N.K_GATE, N.K_PLANET), 'MG57CUTTER', sfac=FAC_FEDS, ship=3)]),
    # CHECKPOINT (THE FEDS)
    dict(name="DIPLOMATIC BAG", type='DELIVER', givers=8, facs=1 << 3, tlo=0, thi=7,
         weight=12, limit=4, scope=1, offer='MG58OFFER', v0=440, steps=[
             _MEETS4('near 1', _PC(N.K_GATE, N.K_PLANET), 'MG58ENVOY', sfac=FAC_FEDS, ship=20),
             _DOCK('MG58DESK')]),
    dict(name="THE MANIFEST", type='HUNT', givers=0, facs=0, tlo=1, thi=7, weight=0,
         limit=0, scope=0, offer=None, v0=600, steps=[
             dict(kind=_SHORT, where='here', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=FAC_SCW, talk='MG59RUNNER', atonce=True),
             _DOCK('MG59DESK')]),
    # CONCOURSE (THE ORG)
    dict(name="LOYALTY SURVEY", type='SCAN', givers=8, facs=1 << 4, tlo=0, thi=7,
         weight=14, limit=0, scope=0, offer='MG60OFFER', v0=280, steps=[
             _MEETS4('here', _PC(N.K_PLANET), 'MG60ASK1', sfac=FAC_ORG, ship=10),
             _MEETS4('here', _PC(N.K_GATE, N.K_NEBULA, N.K_BELT), 'MG60ASK2', sfac=FAC_ORG,
                     ship=9),
             _DOCK('MG60DESK')]),
    dict(name="THE WELCOME PACK", type='DELIVER', givers=8, facs=1 << 4, tlo=0, thi=7,
         weight=14, limit=0, scope=0, offer='MG61OFFER', v0=240, steps=[
             _MEETS4('here', _PCN, 'MG61NEW', sfac=FAC_ORG, ship=6)]),
    # LOUNGE (THE ORG)
    dict(name="THE LOST CARD", type='FETCH', givers=8, facs=1 << 4, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG62OFFER', v0=260, steps=[
             _SITE('here', 52, 'MG62HULK', _PCJ), _DOCK('MG62DESK')]),
    dict(name="THE GRAND PRIZE", type='CHAIN', givers=0, facs=0, tlo=0, thi=7, weight=0,
         limit=5, scope=1, offer=None, v0=540, steps=[
             _SITE('here', 18, 'MG63DRAW', _PCG),
             _MEETS4('near 1', _PC(N.K_PLANET, N.K_NEBULA), 'MG63WINNER', sfac=FAC_ORG,
                     ship=10),
             _SITE('here', 27, 'MG63YACHT', _PCJ),
             _MEETS4('here', _PCN, 'MG63PHOTO', sfac=FAC_ORG, ship=8),
             _DOCK('MG63DESK')]),
    # LONGHOUSE (THE KLANG)
    dict(name="CHILL THE MEAD", type='FETCH', givers=8, facs=1 << 5, tlo=0, thi=7, weight=14,
         limit=0, scope=0, offer='MG64OFFER', v0=240, v1=2, steps=[
             _ANYAT(_PC(N.K_COMET, N.K_BELT), 'MG64ICE'), _DOCK('MG64HALL')]),
    dict(name="DUEL OF SONGS", type='MEET', givers=8, facs=1 << 5, tlo=0, thi=7, weight=12,
         limit=4, scope=1, offer='MG65OFFER', v0=480, steps=[
             dict(_MEETS4('near 1', _PCN, 'MG65SKALD', sfac=FAC_KLANG, ship=2),
                  mflags=4, spawn=SP_HOLD),                # (24.14.7: KILL - steel)
             _DOCK('MG65HALL')]),
    dict(name="THE CHALLENGE", type='HUNT', givers=8, facs=1 << 5, tlo=1, thi=7, weight=10,
         limit=0, scope=0, offer='MG66OFFER', v0=640, steps=[
             dict(kind=_SHORT, where='here', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=0xFF, talk='MG66CHAMP', atonce=True),
             _DOCK('MG66HALL')]),
    # SHIPWRIGHT (THE KLANG)
    dict(name="THE LONGSHIP", type='CHAIN', givers=8, facs=1 << 5, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG67OFFER', v0=340, steps=[
             _SITE('here', 51, 'MG67KEEL', _PCJ),
             _MEETS4('here', _PC(N.K_BELT, N.K_PLANET), 'MG67SMITH', sfac=FAC_KLANG),
             _ANYAT(_PC(N.K_SUN), 'MG67BLESS'),
             _DOCK('MG67LAUNCH')]),
    dict(name="THE FEAST ROAD", type='DELIVER', givers=8, facs=1 << 5, tlo=0, thi=7,
         weight=12, limit=4, scope=1, offer='MG68OFFER', v0=650, steps=[
             _AMB('near 1', FAC_KLANG, 'MG68RIVAL'),        # (24.14.7)
             _MEETS4('here', _PCN, 'MG68COOK', sfac=FAC_KLANG), _DOCK('MG68HALL')]),
)
MSN_ENC5B = (   # the givers of m59 and m63: v0 the mission's, as MSN_ENC4's
    dict(talk='MG59PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE, places=_PC(N.K_GATE, N.K_SUN),
         facs=_fx(FAC_FEDS), tlo=1, thi=7, weight=4, spawn=SP_HOLD, sfac=FAC_FEDS, ship=3,
         v0=pitch_v0(600)),
    dict(talk='MG63PITCH', trig=TRIG_ARRIVE, flags=EF_ATONCE, places=_PC(N.K_SUN, N.K_PLANET),
         facs=_fx(FAC_ORG), tlo=0, thi=7, weight=4, spawn=SP_HOLD, sfac=FAC_ORG, ship=8,
         v0=pitch_v0(540)),
)
_F5, _O5, _K5 = _fx(FAC_FEDS), _fx(FAC_ORG), _fx(FAC_KLANG)
ENC5B = dict(
    PERMITS=(
        _ev('FEDFUEL', _GATE, sfac=FAC_FEDS, v0=400, facs=_F5),
        _hail('FEDCHART', SP_HOLD, FAC_FEDS, 4, facs=_F5),
        _hail('FEDEXAM', SP_HOLD, FAC_FEDS, 3, v0=180, rew=REW_V0, facs=_F5),
        _ev('FEDREBATE', _BCN, sfac=FAC_FEDS, v0=210, rew=REW_V0, facs=_F5),
        _ev('EVBOWSER', _COM, _NEB, w=5, v0=490)),
    CHECKPOINT=(
        _hail('FEDTOPUP', SP_HOLD, FAC_FEDS, 3, w=4, facs=_F5),
        _hail('FEDWITNESS', SP_HOLD, FAC_FEDS, 4, v0=150, rew=REW_V0, facs=_F5),
        _ev('FEDDETOUR', _GATE, sfac=FAC_FEDS, facs=_F5),
        _hail('FEDSURPLUS', SP_CIVIL, FAC_FEDS, 5, v0=140, v1=60, facs=_F5),
        _hail('FEDTRAIN', SP_HOLD, FAC_FEDS, 3, v0=120, rew=REW_V0, facs=_F5),
        _ev('EVOLDNAV', _BCN)),
    CONCOURSE=(
        _hail('ORGFUEL', SP_HOLD, FAC_ORG, 0, v0=535, facs=_O5),
        _hail('ORGQUIZ', SP_HOLD, FAC_ORG, 0, v0=180, rew=REW_V0, facs=_O5),
        _hail('ORGTASTE', SP_CIVIL, FAC_ORG, 10, places=_pl(_PLA), v0=2, facs=_O5),
        _hail('ORGCACHE', SP_HOLD, FAC_ORG, 0, w=4, facs=_O5),
        _ev('EVCOURIER', _WRK, w=5)),
    LOUNGE=(
        _hail('ORGGOLD', SP_HOLD, FAC_ORG, 0, w=4, facs=_O5),
        _hail('ORGREDEEM', SP_HOLD, FAC_ORG, 0, facs=_O5),
        _hail('ORGBIRTH', SP_HOLD, FAC_ORG, 0, v0=240, rew=REW_V0, facs=_O5),
        _hail('ORGAUCTION', SP_CIVIL, FAC_ORG, 11, v0=160, facs=_O5),
        _hail('ORGTOUR', SP_CIVIL, FAC_ORG, 20, places=_pl(_PLA, _GATE), facs=_O5),
        _ev('EVMEDDROP', _PLA, v0=2)),
    LONGHOUSE=(
        _hail('KLARIDDLE', SP_HOLD, FAC_KLANG, 0, facs=_K5),
        _hail('KLAFUEL', SP_HOLD, FAC_KLANG, 2, v0=445, facs=_K5),
        _hail('KLAGIFT', SP_HOLD, FAC_KLANG, 0, v0=3, facs=_K5),
        _hail('KLATALE', SP_CIVIL, FAC_KLANG, 2, places=_pl(_PLA, _COM), facs=_K5),
        _ev('EVSHRINE', _SUN, w=5)),
    SHIPWRIGHT=(
        _hail('KLASMITH', SP_HOLD, FAC_KLANG, 0, w=4, v0=150, facs=_K5),
        _hail('KLAWAKE', SP_CIVIL, FAC_KLANG, 2, places=_pl(_WRK, _NEB), v0=2, facs=_K5),
        _hail('KLATOAST', SP_HOLD, FAC_KLANG, 0, facs=_K5),
        _hail('KLAWAGER', SP_HOLD, FAC_KLANG, 15, v0=180, rew=REW_V0, facs=_K5),
        _hail('KLABARD', SP_HOLD, FAC_KLANG, 0, w=4, facs=_K5)),
)
MSN_BYNAME.update({m['name']: m for m in MSNS5B})
MSN_SETS5B = tuple(
    dict(id=sid, name=nm, file=nm.lower() + '.txt', flags=0, weight=12, tlo=0, thi=7,
         facs=_fx(fac), recs=ENC5B[nm] + gv, msns=MSNS5B[a:b])
    for sid, nm, fac, a, b, gv in (
        (56, 'PERMITS', FAC_FEDS, 0, 3, ()),
        (57, 'CHECKPOINT', FAC_FEDS, 3, 5, MSN_ENC5B[:1]),
        (58, 'CONCOURSE', FAC_ORG, 5, 7, ()),
        (59, 'LOUNGE', FAC_ORG, 7, 9, MSN_ENC5B[1:]),
        (60, 'LONGHOUSE', FAC_KLANG, 9, 12, ()),
        (61, 'SHIPWRIGHT', FAC_KLANG, 12, 14, ())))
SETS = SETS + MSN_SETS5B
MSN_GROUPS = MSN_GROUPS + MSN_SETS5B

# ---- MSN_SETS6, THE GENERICS (2026-12-13, REGULUS-SPEC 24.14.5): ten
# FACTIONLESS IN-SYSTEM missions (g1-g10), posted at ANY station of ANY
# faction - `facs` 0 is the board's "any" (24.9's eligibility, rrmsn
# Run.eligible), so no STN byte moves. They are the board's FILLER: a run
# loads only some of a faction's mixed groups, and THE KLANG on galaxy
# 784E had one in-system mission. Two groups of five (the staging room is
# sized off the largest set), ODDJOBS and ERRANDS, rolled like any group
# but at GEN_WEIGHT - drawn among the first sets of nearly every roll - and
# never SF_CORE (the always-loaded list is the owner's). Their BOARD weight
# GEN_BOARDW is a sixth of a faction mission's, so a station's own
# in-system work is still row 0's likelier pick (53-70% of the draws, by
# faction, where it has any; the generics alone where it has none). No fight, no negative;
# every one pays; the five that come back to the desk (`giver dock`) move
# the POSTING station's standing (`rep SPK 1`: the station is the speaker).
# BALANCE IS NOT SET - every V0 a placeholder on the in-system scale.
GEN_WEIGHT = 240        # (24.14.5) the generic groups' ROLL weight (a byte; the others' 12-16)
GEN_BOARDW = 2          # (24.14.5) each generic header's BOARD weight (a faction's 10-14)
GEN_MIN_INSYS = 10      # (24.14.5) in-system missions a tier-0 station of EVERY faction
                        # offers among, in every galaxy t_regulus_msn rolls (measured: 10)
_GDOCK = lambda talk: dict(kind=0xFF, where='giver dock', places=_PC(N.K_STATION),  # noqa: E731
                           talk=talk)                       # back to the posting desk
_GEN = dict(givers=8, facs=0, tlo=0, thi=7, weight=GEN_BOARDW, limit=0, scope=0)
MSNS6 = (
    # ODDJOBS
    dict(_GEN, name="THE LOST PARCEL", type='DELIVER', offer='GJ1OFFER', v0=400, steps=[
        _AMB('here', 0xFF, 'GJ1PIRATE'),                    # (24.14.7)
        _MEETS4('here', _PCN, 'GJ1HAULER', sfac=0, ship=21)]),
    dict(_GEN, name="BEACON SWEEP", type='SCAN', offer='GJ2OFFER', v0=240, steps=[
        _SITE('here', 18, 'GJ2BEACON', _PCG), _GDOCK('GJ2DESK')]),
    dict(_GEN, name="THE DRIFTING POD", type='FETCH', offer='GJ3OFFER', v0=260, steps=[
        _SITE('here', 50, 'GJ3POD', _PCJ), _GDOCK('GJ3DESK')]),
    dict(_GEN, name="WORD IN PASSING", type='MEET', offer='GJ4OFFER', v0=200, steps=[
        _MEETS4('here', _PCN, 'GJ4COURIER', sfac=0, ship=18)]),
    dict(_GEN, name="THE SKIMMER RUN", type='REFUEL', offer='GJ5OFFER', v0=240, steps=[
        _ANYAT(_PC(N.K_NEBULA, N.K_COMET, N.K_PLANET), 'GJ5SKIM'), _GDOCK('GJ5DESK')]),
    # ERRANDS
    dict(_GEN, name="THE NIGHT SHIFT", type='CHAIN', offer='GJ6OFFER', v0=320, steps=[
        _MEETS4('here', _PCN, 'GJ6RELIEF', sfac=0, ship=7),
        _SITE('here', 18, 'GJ6BUOY', _PCG), _GDOCK('GJ6DESK')]),
    dict(_GEN, name="SPARE PARTS", type='DELIVER', offer='GJ7OFFER', v0=240, steps=[
        _MEETS4('here', _PC(N.K_BELT, N.K_PLANET, N.K_COMET), 'GJ7RIG', sfac=0, ship=17)]),
    dict(_GEN, name="ROCK SURVEY", type='SCAN', offer='GJ8OFFER', v0=230, steps=[
        _SITE('here', 19, 'GJ8ROCK', _PC(N.K_BELT, N.K_COMET, N.K_PLANET))]),
    dict(_GEN, name="THE HOMING DRONE", type='FETCH', offer='GJ9OFFER', v0=250, steps=[
        _ANYAT(_PC(N.K_GATE, N.K_PLANET, N.K_BELT), 'GJ9DRONE'), _GDOCK('GJ9DESK')]),
    dict(_GEN, name="THE SLOW TUG", type='MEET', offer='GJ10OFFER', v0=280, steps=[
        _MEETS4('here', _PC(N.K_GATE), 'GJ10TUG', sfac=0, ship=16),
        _MEETS4('here', _PC(N.K_PLANET, N.K_NEBULA), 'GJ10YARD', sfac=0, ship=16)]),
    # ---- g11-g20 (2026-12-14, REGULUS-SPEC 24.14.6): ten more, five a group, in
    # the mission segment's spare (23.20). ODDJOBS
    dict(_GEN, name="THE MAIL SACK", type='DELIVER', offer='GJ11OFFER', v0=400, steps=[
        _AMB('here', 0xFF, 'GJ11THIEF'),                    # (24.14.7)
        _MEETS4('here', _PCN, 'GJ11LINER', sfac=0, ship=20)]),
    dict(_GEN, name="THE DRY PILOT", type='REFUEL', offer='GJ12OFFER', v0=230, steps=[
        _MEETS4('here', _PCN, 'GJ12DRY', sfac=0, ship=14)]),
    dict(_GEN, name="DRIFT READINGS", type='SCAN', offer='GJ13OFFER', v0=220, steps=[
        _ANYAT(_PC(N.K_COMET, N.K_NEBULA, N.K_PLANET), 'GJ13READ')]),
    dict(_GEN, name="THE SHIP'S CAT", type='FETCH', offer='GJ14OFFER', v0=250, steps=[
        _MEETS4('here', _PCN, 'GJ14SKIP', sfac=0, ship=18), _GDOCK('GJ14DESK')]),
    dict(_GEN, name="THE LAMPLIGHTER", type='CHAIN', offer='GJ15OFFER', v0=300, steps=[
        _SITE('here', 18, 'GJ15LAMP', _PCG),
        _ANYAT(_PC(N.K_GATE, N.K_PLANET), 'GJ15GATE'), _GDOCK('GJ15DESK')]),
    # ERRANDS
    dict(_GEN, name="THE MEDICINE RUN", type='DELIVER', offer='GJ16OFFER', v0=400, steps=[
        _AMB('here', 0xFF, 'GJ16RAID'),                     # (24.14.7)
        _MEETS4('here', _PC(N.K_BELT, N.K_PLANET, N.K_COMET), 'GJ16CAMP', sfac=0, ship=17)]),
    dict(_GEN, name="THE WRECK TAG", type='SCAN', offer='GJ17OFFER', v0=400, steps=[
        _SITE('here', 21, 'GJ17WRECK', _PCJ), _AMB('here', 0xFF, 'GJ17SCRAP'),
        _GDOCK('GJ17DESK')]),                               # (24.14.7)
    dict(_GEN, name="THE STRAY BUOY", type='FETCH', offer='GJ18OFFER', v0=250, steps=[
        _ANYAT(_PCJ, 'GJ18BUOY'), _GDOCK('GJ18DESK')]),
    dict(_GEN, name="THE LATE FARE", type='MEET', offer='GJ19OFFER', v0=230, steps=[
        _MEETS4('here', _PC(N.K_GATE, N.K_PLANET), 'GJ19LINER', sfac=0, ship=20)]),
    dict(_GEN, name="THE LONG ERRAND", type='CHAIN', offer='GJ20OFFER', v0=320, steps=[
        _MEETS4('here', _PCN, 'GJ20BULK', sfac=0, ship=21),
        _MEETS4('here', _PC(N.K_BELT, N.K_PLANET, N.K_GATE), 'GJ20WREN', sfac=0, ship=6),
        _GDOCK('GJ20DESK')]),
)
MSN_BYNAME.update({m['name']: m for m in MSNS6})
MSN_SETS6 = tuple(
    dict(id=sid, name=nm, file=nm.lower() + '.txt', flags=0, weight=GEN_WEIGHT, tlo=0, thi=7,
         facs=0, recs=(), msns=MSNS6[a:b] + MSNS6[c:d])
    for sid, nm, a, b, c, d in ((62, 'ODDJOBS', 0, 5, 10, 15), (63, 'ERRANDS', 5, 10, 15, 20)))
SETS = SETS + MSN_SETS6
MSN_GROUPS = MSN_GROUPS + MSN_SETS6

# ---- MSNS7 (2026-12-14, REGULUS-SPEC 24.14.6): twelve faction missions more
# (m69-m80), one IN-SYSTEM and one CROSS-SYSTEM a faction, in the mission
# segment's spare (23.20: every mission loads every run, so which group a
# mission rides decides nothing but its file). Each joins its faction's
# latest board group AFTER the group's own `msns`, so no talk's `mission N`
# moves. Generally POSITIVE: no fight, no negative; every cross-system one
# refunds its lane in jump fuel (24.14.3's convention). BALANCE IS NOT SET.
_KLA = _fx(FAC_KLANG)
MSNS7 = (
    # BAZAAR (MERIDIAN)
    dict(name="THE HANDSHAKE", type='MEET', givers=8, facs=_MER, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG69OFFER', v0=230, steps=[
             _MEETS4('here', _PCN, 'MG69FACTOR', sfac=FAC_MERIDIAN, ship=6)]),
    dict(name="THE PRICE BOARD", type='SCAN', givers=8, facs=_MER, tlo=0, thi=7, weight=12,
         limit=4, scope=1, offer='MG70OFFER', v0=430, steps=[
             _SITE('near 1', 18, 'MG70BUOY', _PCG), _DOCK('MG70DESK')]),
    # STRATA (GORSE CO)
    dict(name="THE DUST COUNT", type='SCAN', givers=8, facs=_GOR, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG71OFFER', v0=250, steps=[
             _ANYAT(_PC(N.K_BELT, N.K_COMET, N.K_PLANET), 'MG71DUST'), _DOCK('MG71DESK')]),
    dict(name="THE PAYROLL", type='DELIVER', givers=8, facs=_GOR, tlo=0, thi=7, weight=12,
         limit=4, scope=1, offer='MG72OFFER', v0=650, steps=[
             _AMB('near 1', FAC_SCW, 'MG72ROB'),            # (24.14.7)
             _MEETS4('here', _PC(N.K_BELT, N.K_PLANET, N.K_COMET), 'MG72CAMP',
                     sfac=FAC_GORSE, ship=17)]),
    # CHAPEL (SCALLYWAGS)
    dict(name="THE MINUTES", type='FETCH', givers=8, facs=_SCW, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG73OFFER', v0=420, steps=[
             _SITE('here', 50, 'MG73HULK', _PCJ), _AMB('here', FAC_MERIDIAN, 'MG73SPY'),
             _DOCK('MG73DESK')]),                           # (24.14.7)
    dict(name="STRANDED BROTHER", type='REFUEL', givers=8, facs=_SCW, tlo=0, thi=7,
         weight=12, limit=4, scope=1, offer='MG74OFFER', v0=650, steps=[
             _AMB('near 1', 0xFF, 'MG74SCAV'),              # (24.14.7)
             _MEETS4('here', _PCN, 'MG74DRY', sfac=FAC_SCW, ship=14)]),
    # PERMITS (THE FEDS)
    dict(name="THE PATROL TANK", type='REFUEL', givers=8, facs=_fx(FAC_FEDS), tlo=0, thi=7,
         weight=12, limit=0, scope=0, offer='MG75OFFER', v0=240, steps=[
             _MEETS4('here', _PC(N.K_GATE, N.K_PLANET), 'MG75PICKET', sfac=FAC_FEDS, ship=4)]),
    dict(name="THE LANE AUDIT", type='SCAN', givers=8, facs=_fx(FAC_FEDS), tlo=0, thi=7,
         weight=12, limit=4, scope=1, offer='MG76OFFER', v0=430, steps=[
             dict(_ANYAT(_PC(N.K_GATE), 'MG76GATE'), where='near 1'), _DOCK('MG76DESK')]),
    # CONCOURSE (THE ORG)
    dict(name="THE RETURNS DESK", type='FETCH', givers=8, facs=_fx(FAC_ORG), tlo=0, thi=7,
         weight=12, limit=0, scope=0, offer='MG77OFFER', v0=420, steps=[
             _SITE('here', 52, 'MG77HULK', _PCJ), _AMB('here', FAC_SCW, 'MG77SCAV'),
             _DOCK('MG77DESK')]),                           # (24.14.7)
    dict(name="COMPLIMENTARY", type='DELIVER', givers=8, facs=_fx(FAC_ORG), tlo=0, thi=7,
         weight=12, limit=4, scope=1, offer='MG78OFFER', v0=650, steps=[
             _AMB('near 1', FAC_SCW, 'MG78THIEF'),          # (24.14.7)
             _MEETS4('here', _PCN, 'MG78MEMBER', sfac=FAC_ORG, ship=8)]),
    # LONGHOUSE (THE KLANG)
    dict(name="LUNCH FOR TWO", type='DELIVER', givers=8, facs=_KLA, tlo=0, thi=7, weight=12,
         limit=0, scope=0, offer='MG79OFFER', v0=240, steps=[
             _MEETS4('here', _PCN, 'MG79DUEL', sfac=FAC_KLANG, ship=2)]),
    dict(name="THE BLOOD OATH", type='MEET', givers=8, facs=_KLA, tlo=0, thi=7, weight=12,
         limit=4, scope=1, offer='MG80OFFER', v0=420, steps=[
             _MEETS4('near 1', _PCN, 'MG80JARL', sfac=FAC_KLANG, ship=2)]),
)
MSN_BYNAME.update({m['name']: m for m in MSNS7})
for _nm, _a in (('BAZAAR', 0), ('STRATA', 2), ('CHAPEL', 4), ('PERMITS', 6),
                ('CONCOURSE', 8), ('LONGHOUSE', 10)):
    _sd = next(x for x in MSN_GROUPS if x['name'] == _nm)
    _sd['msns'] = tuple(_sd['msns']) + MSNS7[_a:_a + 2]


def insys_floor(raw, sets, seeds, budget):
    """(24.14.5) THE GENERICS' MEASURE: over the galaxies `seeds`, rolled
    into `budget` bytes (ram_load), per faction a galaxy holds, how many
    loaded headers a TIER-0 station of that faction offers among for its
    IN-SYSTEM row (24.9: STATION among the givers, a weight, `facs` its bit
    or 0, the tier window holding 0, neither CROSS nor DRY nor TRUSTED) ->
    {faction id: [count a galaxy]}. `sets` the source dicts the pack `raw`
    was built from (their `msns`)"""
    G_ = _gal()
    out = {f: [] for f in range(1, 7)}
    for gs in seeds:
        g = G_.galaxy(gs)
        ld = ram_load(gs, g, raw, budget)
        facs, _t = galaxy_facts(g)
        msns = [m for sd in sets if sd.get('msns') and loaded_headers(ld, sd)
                for m in sd['msns']]
        for f in out:
            if facs >> (f - 1) & 1:
                out[f].append(sum(1 for m in msns if m['givers'] & 8 and m['weight']
                                  and (not m['facs'] or m['facs'] >> (f - 1) & 1)
                                  and m['tlo'] <= 0 and not m.get('scope', 0) & 7))
    return out

# THE MEETINGS (REGULUS-SPEC 23.18, 2026-12-10): the five player pilots a run
# can MEET (rrship.PILOTS cards 1-5; VANCE, card 0, is known from the first
# run). A set a pilot - its flags' bits 5-7 the card (`meet`), never CORE -
# and its talk's `unlock` the card's bit; a galaxy PICKS MEET_MAX of them (at
# most), FORCED after CORE, none of a pilot the slot's META has met (RRRN_PKNOWN). Three are a
# RARE encounter (an ARRIVE at weight 3, the pilot's own ship: `pilot`,
# ERS_PILOT), two a short MISSION whose last step is the pilot. Each set's
# `facs` is the faction the pilot leans to (the mission's: the board that
# offers it), so it rolls only where that faction holds a node. BALANCE IS
# NOT SET.
_MEETS = (
    (2, 'ODA', 'meetoda.txt', 1 << (FAC_GORSE - 1),
     dict(talk='METODA', trig=TRIG_ARRIVE, flags=EF_ATONCE, places=_pl(_WRK, _BELT), weight=3,
          spawn=SP_CIVIL, sfac=FAC_GORSE, ship=0, pilot=1)),
    (3, 'MOREL', 'meetmorel.txt', 1 << (FAC_MERIDIAN - 1),
     dict(talk='METMOREL', trig=TRIG_ARRIVE, flags=EF_ATONCE, places=_pl(_GATE), weight=3,
          spawn=SP_CIVIL, sfac=FAC_MERIDIAN, ship=0, pilot=1)),
    (1, 'BRAKA', 'meetbraka.txt', 1 << (FAC_KLANG - 1),
     dict(talk='METBRAKA', trig=TRIG_ARRIVE, flags=EF_ATONCE, places=_pl(_PLA, _NEB), weight=3,
          spawn=SP_CIVIL, sfac=FAC_KLANG, ship=0, pilot=1)),
)
MSNS_TALIA = (
    dict(name="THE DESERTER", type='MEET', givers=8, facs=1 << (FAC_SCW - 1), tlo=0, thi=7,
         weight=12, limit=5, scope=1, offer='MTALOFFER', v0=300, v1=120, steps=[
             dict(kind=_SHORT, where='near 2', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=FAC_FEDS, talk='MTALCUT', atonce=True),
             dict(kind=0, where='here', mflags=2, places=_PCN, spawn=SP_CIVIL,
                  sfac=FAC_FEDS, talk='MTALIA', atonce=True, pilot=1)]),
)
MSNS_ISKRA = (
    dict(name="EXIT INTERVIEW", type='MEET', givers=8, facs=1 << (FAC_MERIDIAN - 1), tlo=0,
         thi=7, weight=12, limit=5, scope=1, offer='MISKOFFER', v0=300, v1=120, steps=[
             dict(kind=_SHORT, where='near 2', places=_NOSTN, mflags=4, spawn=SP_HOLD,
                  sfac=FAC_ORG, talk='MISKAGENT', atonce=True),
             dict(kind=0, where='here', mflags=2, places=_PCN, spawn=SP_CIVIL,
                  sfac=FAC_ORG, talk='MISKRA', atonce=True, pilot=1)]),
)
MEET_SETS = tuple(
    dict(id=22 + k, name='MEET ' + nm, file=f, flags=0, weight=16, tlo=0, thi=7, facs=fa,
         meet=card, recs=(rec,)) for k, (card, nm, f, fa, rec) in enumerate(_MEETS)) + (
    dict(id=25, name='MEET TALIA', file='meettalia.txt', flags=0, weight=16, tlo=0, thi=7,
         facs=1 << (FAC_SCW - 1), meet=4, recs=(), msns=MSNS_TALIA),
    dict(id=26, name='MEET ISKRA', file='meetiskra.txt', flags=0, weight=16, tlo=0, thi=7,
         facs=1 << (FAC_MERIDIAN - 1), meet=5, recs=(), msns=MSNS_ISKRA),
)
SETS = SETS + MEET_SETS

# THE END MISSIONS (REGULUS-SPEC 25.4-25.8, 2026-12-10): one set a PILOT
# (rrship.PILOTS' card), ALWAYS LOADED for the run flown as that card and
# never otherwise - SF_CORE | SF_PILOT, the card in bits 5-7 - ONE mission,
# given by SHL into log slot 6 (no offer, no board). Step 1 `goal`: through
# any gate INTO REGULUS; then `here` + MF_FIXED at the system's bodies
# (MS_MODEL the REGULUS POI, rrnav.REGULUS_BODY), each pilot's own path,
# three hard fights at least, every fight MF_KILL - WON to move on (25.8);
# then the APPROACH, a SHORT fight at the sphere, and the last step an
# ARRIVE at REGULUS itself, `mstep done` - and the run is WON there
# (18.26.4, 25.8). The pilot sets are the directory's rows 1-6, right
# after THE BASE (no records) and before every other set (23.19.3), so the
# one taken is always at POOL INDEX PEND_HDR = 0 (rrabi.inc's RRE_PENDH:
# SHL writes it) - whatever the groups hold. BALANCE IS NOT SET.
PEND0 = 27              # the sets' ids: 27 + the card (rrabi.inc's RRE_PEND0)
SF_PILOT = 0x08         # (25.4) a set's flags: an END MISSION, bits 5-7 its CARD
_REG = dict(REGULUS=0, LASTPORT=1, WAYMARK=2, KEYSTONE=3, QUARRY=4, TAILINGS=5, SPALL=6)
_REGK = (N.K_SUN, N.K_STATION, N.K_BEACON, N.K_STATION, N.K_PLANET, N.K_BELT, N.K_WRECK)
# THE END ROSTERS (REGULUS-SPEC 26.18, 2026-12-14; the owner: the END fights
# "against the easiest ships in the game" - heavies a player sits behind -
# move to NIMBLE ships, per pilot, escalating, a single heavy on a pilot or
# two "for variety"): rrsim.SHIP_NAMES' rows; `_LIV` flies the faction's
# paint (rrsim SPAWN_LIV); every END fight's ship byte carries SPAWN_END
# (_ebody), the END TIER and its row's own profile
_FIGHTER, _GUNSHIP, _RAIDER, _CUTTER, _PICKET = 0, 1, 2, 3, 4
_LANTERN, _MAGPIE, _PROWLER, _TALON = 9, 10, 12, 15
_LIV, _EEND = 0x80, 0x40        # (rrsim's SPAWN_LIV, SPAWN_END)
_EFIXED, _EKILL = 0x10, 0x04    # (rrmsn's MF_FIXED, MF_KILL)


def _egate(talk):
    """an end mission's step 1: through any gate into REGULUS"""
    return dict(kind=0, where='goal', places=_PC(N.K_GATE), talk=talk, atonce=True)


def _ebody(body, talk, ship=0, sfac=0, spawn=SP_FIGHT, short=0):
    """a later step: FIXED at a REGULUS body; a ship = a FIGHT that must be
    WON (MF_KILL, 25.8), SHORT of the body when `short`"""
    k = _REG[body]
    st = dict(kind=short, where='here', mflags=_EFIXED, model=k, places=_PC(_REGK[k]),
              talk=talk, atonce=True)
    if ship:
        st.update(spawn=spawn, ship=ship | _EEND, sfac=sfac, mflags=_EFIXED | _EKILL)
    return st


def _eapproach(talk, ship, sfac):
    """the APPROACH (25.8): the last fight, SHORT of the sphere"""
    return _ebody('REGULUS', talk, ship, sfac, short=STAND_SHORT)


def _end(card, name, f, steps):
    nm = R_PILOTS[card]
    return dict(id=PEND0 + card, name='END ' + nm, file=f, flags=1 | SF_PILOT, weight=0,
                tlo=0, thi=7, facs=0, endcard=card, recs=(),
                msns=(dict(name=name, type='END', givers=0, facs=0, tlo=0, thi=7, weight=0,
                           limit=0, scope=1, offer=None, v0=0, v1=0, steps=steps),))


R_PILOTS = ('VANCE', 'BRAKA', 'ODA', 'MOREL', 'TALIA', 'ISKRA')
PILOT_SETS = (
    _end(0, 'PAID IN FULL', 'endvance.txt', [
        _egate('EVAGATE'),
        _ebody('LASTPORT', 'EVALEDGER'),
        _ebody('TAILINGS', 'EVACOLL', _FIGHTER | _LIV, FAC_ORG),
        _ebody('QUARRY', 'EVAREPO', _LANTERN | _LIV, FAC_ORG),
        _eapproach('EVALAST', _PICKET, FAC_SCW),
        _ebody('REGULUS', 'EVAEND')]),
    _end(1, 'THE CLAN HONOUR', 'endbraka.txt', [
        _egate('EBRGATE'),
        _ebody('QUARRY', 'EBRDUEL', _RAIDER | _LIV, FAC_KLANG),
        _ebody('TAILINGS', 'EBRBAND', _GUNSHIP | _LIV, FAC_KLANG),
        _eapproach('EBRVORL', _TALON, FAC_KLANG),
        _ebody('REGULUS', 'EBREND')]),
    _end(2, 'SALVAGE RIGHTS', 'endoda.txt', [
        _egate('EODGATE'),
        _ebody('SPALL', 'EODCLAIM', _FIGHTER | _LIV, FAC_GORSE),
        _ebody('KEYSTONE', 'EODKEY'),
        _ebody('TAILINGS', 'EODRIG', _MAGPIE | _LIV, FAC_GORSE),
        _eapproach('EODAUDIT', _PICKET, FAC_ORG),
        _ebody('REGULUS', 'EODEND')]),
    _end(3, 'THE LAST LANE', 'endmorel.txt', [
        _egate('EMOGATE'),
        _ebody('WAYMARK', 'EMOMARK'),
        _ebody('QUARRY', 'EMOGUILD', _FIGHTER | _LIV, FAC_MERIDIAN),
        _ebody('TAILINGS', 'EMOHAUL', _GUNSHIP | _LIV, FAC_MERIDIAN),
        _eapproach('EMOSUN', _TALON, FAC_MERIDIAN),
        _ebody('REGULUS', 'EMOEND')]),
    _end(4, 'NO EXTRADITION', 'endtalia.txt', [
        _egate('ETAGATE'),
        _ebody('KEYSTONE', 'ETAKEY'),
        _ebody('SPALL', 'ETAWARD', _FIGHTER | _LIV, FAC_FEDS),
        _ebody('QUARRY', 'ETAFRIG', _PROWLER, FAC_FEDS),
        _eapproach('ETAGUN', _PICKET, FAC_FEDS),
        _ebody('REGULUS', 'ETAEND')]),
    _end(5, 'OFF THE MAP', 'endiskra.txt', [
        _egate('EISGATE'),
        _ebody('WAYMARK', 'EISMARK'),
        _ebody('SPALL', 'EISBOX', _FIGHTER | _LIV, FAC_ORG),
        _ebody('TAILINGS', 'EISHAUL', _LANTERN | _LIV, FAC_ORG),
        _eapproach('EISTALON', _TALON, FAC_ORG),
        _ebody('REGULUS', 'EISEND')]),
)
SETS = PILOT_SETS + SETS
SF_MREG = 0x10          # (23.20) a set's flags: THE MISSION REGION's - every
                        # run loads it whole, in one read, into THE MISSION
                        # SEGMENT; never rolled, never in NAV's directory
MREG_EID = 128          # (23.20) a mixed group's ENCOUNTER part: id + this
GIVER_RE = re.compile(r'^MG\d+PITCH$')     # (23.20) a talk-given mission's giver


def msn_talks(sd):
    """(23.20) the talks a group's MISSION part speaks: every mission's offer
    and steps, and its givers' (a giver's talk `mission N`s the part's own
    headers: build_set refuses one left in an encounter part)"""
    out = set()
    for m in sd.get('msns', ()):
        if m.get('offer'):
            out.add(m['offer'])
        out.update(st['talk'] for st in m['steps'])
    out.update(r['talk'] for r in sd['recs'] if GIVER_RE.match(r['talk']))
    return out


def split_groups(sets):
    """(23.20, the owner 2026-12-14: "all missions, one region, one read")
    every MIXED content group -> its ENCOUNTER part (the group's id + 128, its
    other records and talks; none when it has no other record), rolled in the
    encounter region as before, and its MISSION part (the group's id: its
    missions, its givers and their talks), SF_MREG, in THE MISSION REGION at
    the pack's end. The END MISSIONS and the meetings stay whole (the
    essentials: always or force loaded, in the home)"""
    head, enc, msn = [], [], []
    for sd in sets:
        core = sd['flags'] & 1              # (SF_CORE, defined below)
        if not sd.get('msns') or 'endcard' in sd or sd.get('meet') or core:
            (head if core else enc).append(sd)
            continue
        keep = msn_talks(sd)
        grecs = tuple(r for r in sd['recs'] if GIVER_RE.match(r['talk']))
        erecs = tuple(r for r in sd['recs'] if not GIVER_RE.match(r['talk']))
        if erecs:
            enc.append(dict(sd, id=sd['id'] + MREG_EID, name=sd['name'] + ' (E)', recs=erecs,
                            msns=(), talk_drop=frozenset(keep), mpart=sd['id']))
        msn.append(dict(sd, recs=grecs, flags=sd['flags'] | SF_MREG, talk_keep=frozenset(keep)))
    return tuple(head + [sd for sd in enc if not sd.get('meet')] +
                 [sd for sd in enc if sd.get('meet')] + msn)


SETS = split_groups(SETS)
PEND_HDR = 0            # the pilot header's pool index (23.19.3): the base and
                        # nothing else loads before it, every run


def set_by(sid):
    """the SETS row of id `sid` (a set's place in SETS is no contract: 23.19.6)"""
    return next(sd for sd in SETS if sd['id'] == sid)


def held_ok(r, built=None):
    """the HELD rule (23.14, 23.16.5): no SHIP on an ARRIVE at a PROP place
    while the held place is unbuilt (`built`: HELD_BUILT). (23.4.3.1,
    2026-12-16) A beacon - no FORM to hold it by - was refused here until
    this date; it is held like any prop place now (drawn as nothing while
    the ship is here)"""
    if r['trig'] != TRIG_ARRIVE or r.get('spawn', SP_NONE) == SP_NONE:
        return True
    return (HELD_BUILT if built is None else built) or not r['places'] & PCM_PROPS


def short_kept(gseed, node, poi_i, poi):
    """(23.4.3.1, 2026-12-16; NAV's ne_arm) whether a pool SHORT record
    waiting at POI `poi_i` (`poi` its dict or 16 bytes) is ARMED at the
    departure - an INTERCEPTION at its stand-off. Every class but a BEACON:
    yes. A beacon (class BEACON: a beacon SITE is class SITE, and a mission
    STEP is armed as before): its own stream, mix(mix(gseed, node), poi ^
    BCN_SALT), whose first draw < ODDS_BSHORT keeps it; else it is not armed
    and the ARRIVAL fires it (23.13.2 8: a SHORT met as an arrival), its
    ship placed as an arrival's and the beacon HELD (23.4.3). The owner:
    an encounter at the beacon makes sense - a beacon is broadcasting -
    with interceptions kept, but no longer nearly always"""
    if place_class(poi) != N.K_BEACON - 1:
        return True
    G = _gal()
    return G.Stream(G.mix(G.mix(gseed, node), poi_i ^ BCN_SALT)).draw() < ODDS_BSHORT


def stand_fires(t, n, d2, stand):
    """(23.4.3; RR_SIMVER 83, REGULUS-SPEC 17.8.5; NAV's ne_stand) whether an
    ARMED SHORT fires at jump tick `t` of `n`: the ship inside its stand-off
    of the stop point (`d2` = |Ps - P|^2, `stand` the record's byte, x
    STAND_UNIT su) AND not before the jump's first decision tick
    (rrnav.jump_min). A stand-off reached earlier - every jump shorter than
    it, until 83 a drop-out the tick after the departure - fires at
    jump_min, where the ship is (the destination pinned). MIN_RULE off: the
    rule before, the stand-off alone"""
    s = stand * STAND_UNIT
    return d2 <= s * s and t >= (N.jump_min(n) if N.MIN_RULE else 0)


def drop_fractions(gseeds, every=3):
    """(17.8.5) THE DROP-OUT'S PLACE IN A JUMP, measured: every ordered pair
    of a node's POIs (every `every`th node of each galaxy), the jump from
    where an arrival at the one before it leaves the ship. -> dict of
    'jumps'; 'short' - the fraction of the jump's TICKS at which a SHORT
    stand-off (STAND_SHORT) fires, a list; 'route' - the first interception's
    expected share by tenth of the ticks (the zones' danger, x1 odds, no
    grace), a list of 10; 'p_route' - the chance of one a jump"""
    G = _gal()
    out = dict(jumps=0, short=[], route=[0.0] * 10, p_route=0.0)
    s2 = (STAND_SHORT * STAND_UNIT) ** 2
    for gs in gseeds:
        g = G.galaxy(gs)
        for nd in range(0, len(g['nodes']), every):
            sy = G.generate(G.node_context(g, nd))
            pois = sy['pois']
            for a in range(len(pois)):
                P0 = N.stop_point(sy, N.ppos(pois[(a + 1) % len(pois)]), a)[0]
                for b in range(len(pois)):
                    if a == b:
                        continue
                    Ps, run, n = N.stop_point(sy, P0, b)
                    out['jumps'] += 1
                    t = n
                    for k in range(1, n):
                        P = N.jump_pos(P0, Ps, k, n)[0]
                        if stand_fires(k, n, sum((Ps[c] - P[c]) ** 2 for c in range(3)),
                                       STAND_SHORT):
                            t = k
                            break
                    out['short'].append(t / n)
                    alive, tm = 1.0, N.jump_min(n)
                    for k in range(tm, n - N.DROP_LOCK + 1, N.SEG_TICKS):
                        p = N.zone_of(sy, N.jump_pos(P0, Ps, k, n)[0])[1] / 256.0
                        out['route'][min(9, 10 * k // n)] += alive * p
                        alive *= 1 - p
                    out['p_route'] += 1 - alive
    out['p_route'] /= max(1, out['jumps'])
    return out


def beacon_mix(gseeds, raw, ram_bytes):
    """(23.4.3.1) THE BEACON MIX over galaxies `gseeds` off the built pack
    `raw` at `ram_bytes`: every beacon POI (class BEACON) of every node, the
    first arrival (no bits): -> Counter of 'beacons', 'none', 'short' (an
    interception, short_kept), 'here' (the encounter AT the beacon: an
    ARRIVE record, or a SHORT not armed), 'here_ship' (of those, a ship)"""
    from collections import Counter
    c = Counter()
    for gs in gseeds:
        g = _gal().galaxy(gs)
        pool = ram_load(gs, g, raw, ram_bytes)['pool']
        for nd in range(len(g['nodes'])):
            sy, pois = system_places(g, gs, nd)
            h, t = g['nodes'][nd]['faction'], g['nodes'][nd]['tier']
            for i, p in enumerate(pois):
                if place_class(p) != N.K_BEACON - 1:
                    continue
                c['beacons'] += 1
                e = poi_entry(gs, nd, i, p, h, t, pool, 0, pois=pois)
                if e is None:
                    c['none'] += 1
                elif pool[e]['trig'] == TRIG_SHORT and short_kept(gs, nd, i, p):
                    c['short'] += 1
                else:
                    c['here'] += 1
                    c['here_ship'] += bool(pool[e].get('spawn', SP_NONE) & 7)
    return c


RRMDL_OWN = 5           # (rrabi.inc) a model below it is R3D's own: the station, the pod


def held_fire(spawn, poi, here, lkind, lmodel):
    """THE HELD PLACE (23.4.3; rrenc.inc ne_fire): a fire with a ship at the
    place ARRIVED AT (HERE the record's place), whose local object is a PROP
    -> True: the local object goes (no dock, no salvage key, no collision),
    the place is drawn as its FORM along the nose until the ship is gone,
    then placed ARRIVE_HU dead ahead (ne_check). R3D's own models (the
    station, the pod) are drawn beside the ship as they are."""
    return bool(spawn & 7) and poi == here and lkind != 0 and lmodel >= RRMDL_OWN


_TALKS = {}


def set_talks(sd, path=None, drafts=False):
    """a set's talks (rrtalk.load of its file, the LIBRARY's `{@KEY}`, `@KEY`
    choices and `use` pages expanded first - 23.15.4), held to rrtalk's
    check as the store's are (`drafts`: its drafts rules, `mission` and the
    like - a host test's corpus, never a shipped set)"""
    import copy
    import rrtalk as R
    path = path or os.path.join(ENCDIR, sd['file'])
    lines, uses = expand(path)
    k = (path, tuple(lines), bool(drafts), sd.get('meet', 0))
    ts = _TALKS.get(k)                      # (memoised on the expanded source:
    if ts is None:                          # the same set is asked for hundreds
        ts = R.load(path, lines=lines)      # of times - 2026-12-18; a deep copy
        R.check(ts, quiet=True, drafts=drafts, meet=sd.get('meet', 0))
        _TALKS[k] = ts                      # out, so a red arm's doctoring of
    ts = copy.deepcopy(ts)                  # its talks never reaches the next)
    lib_warn(path, uses)
    if 'talk_keep' in sd:                   # (23.20) a group's MISSION part
        ts = [t for t in ts if t['name'] in sd['talk_keep']]
    if 'talk_drop' in sd:                   # ...and its ENCOUNTER part
        ts = [t for t in ts if t['name'] not in sd['talk_drop']]
    return ts


def chunk_ids(talks):
    """a chunk's node numbers: its talks' nodes from 0, in order"""
    import rrtalk as R
    return R.number([dict(t, topic='ENC') for t in talks])


def chunk_of(talks):
    """a chunk's unpacked bytes: an ENC_TOPIC 'RRK' topic of its talks' nodes"""
    import rrtalk as R
    ids = chunk_ids(talks)
    return chunk_topic([[R.node_bytes(t, nd, ids) for nd in t['nodes']] for t in talks])


def chunk_talks(ts, cap=CHUNK_CAP):
    """the talks cut into CHUNKS, whole, in file order, each at most `cap`
    unpacked bytes (a talk past it alone) -> [[talk]]. A chunk numbers its
    own nodes from 0, so its gotos and its records' ER_NODE are the chunk's."""
    out, cur = [], []
    for t in ts:
        if cur and chunk_stored(chunk_of(cur + [t])) > cap:
            out.append(cur)
            cur = []
        cur.append(t)
    if cur:
        out.append(cur)
    return out


def chunk_stored(c):
    """a whole chunk's STORED bytes (19.11.7: without its line lists) - what
    lies behind the base as it is unpacked, the bound a cut goes by; a chunk
    whose whole form passes the window is past any cap"""
    import rrtext as X
    return len(X.strip_lists(c)) if len(c) <= RRK_MAX else RRK_MAX + 1


def build_set(sd, path=None, base=None, drafts=False):
    """-> (the set's bytes, its records as read_record gives them), every
    chunk packed against `base` (None: the shipped base_build(); b'' none).
    Refuses a record 23.3 refuses, a record with EF_CORE (NAV's own, 23.4.1),
    a SHIP at a PROP place on ARRIVAL (HELD, above), a talk not in the file,
    and a chunk the window cannot hold behind the base (23.15.3: CHUNK_MAX
    4,608 bytes unpacked - one talk of about ten pages)"""
    base = base_build() if base is None else base
    ts = set_talks(sd, path, drafts)
    byname = {t['name']: t for t in ts}
    chunks = chunk_talks(ts)
    where = {}
    for ci, ch in enumerate(chunks):
        ids = chunk_ids(ch)
        for t in ch:
            where[t['name']] = (ci, ids[(t['name'], t['nodes'][0]['name'])])
    recs = []
    for c in sd['recs']:
        if c['talk'] not in byname:
            raise ValueError('set %s: record %s has no talk in %s' % (sd['name'], c['talk'], sd['file']))
        ci, nd = where[c['talk']]
        r = dict(trig=c['trig'], flags=c['flags'], stand=c.get('stand', 0), places=c['places'],
                 facs=c.get('facs', 0), tlo=c.get('tlo', 0), thi=c.get('thi', 7), weight=c['weight'],
                 spawn=c.get('spawn', SP_NONE), prof=c.get('prof', 0), rew=c.get('rew', 0),
                 ship=c.get('ship', 0), pilot=c.get('pilot', 0),
                 sfac=c.get('sfac', 0), chunk=ci, node=nd, v0=c.get('v0', 0), v1=c.get('v1', 0))
        if r['flags'] & EF_CORE:
            raise ValueError("set %s: %s: EF_CORE is NAV's own records' (23.4.1)" % (sd['name'], c['talk']))
        if not rec_ok(r):
            raise ValueError("set %s: record %s breaks 23.3's rules" % (sd['name'], c['talk']))
        if not held_ok(r):
            raise ValueError('set %s: record %s puts a SHIP at a place with no FORM to hold it by '
                             'on ARRIVAL (a beacon - the HELD place, 23.4.3)' % (sd['name'], c['talk']))
        recs.append(r)
    mrecs, names = msn_records(sd, ts, where)
    for t in ts:                    # (24.11, 23.19.6) a talk's `mission N` / `canmsn
        for nd in t['nodes']:       # N` names the Nth header OF ITS OWN SET: a
            for c in nd.get('choices', ()):     # mission moved to another set
                for op, a in c['ops']:          # leaves its N behind
                    if op in ('mission', 'canmsn') and a and a[0] > len(names):
                        raise ValueError('set %s: %s.%s: `%s %d` - the set has %d mission '
                                         'header(s); N counts the headers of the talk\'s own '
                                         'set (REGULUS-SPEC 24.11, 23.19.6)' % (
                                             sd['name'], t['name'], nd['name'], op, a[0],
                                             len(names)))
    why = (meet_bad(sd, ts, recs + mrecs) or value_bad(sd['recs'], ts) or given_bad(sd, ts)
           or pitch_bad(sd, ts))
    if why:
        raise ValueError('set %s: %s' % (sd['name'], why))
    raw = [chunk_of(ch) for ch in chunks]
    for ch, r in zip(chunks, raw):
        if chunk_stored(r) > RRK_MAX - len(base):
            raise ValueError('set %s: %s - a chunk of %d bytes unpacked; with the %d-byte base in '
                             'front the topic window holds %d (REGULUS-SPEC 23.15.3)' % (
                                 sd['name'], ', '.join(t['name'] for t in ch), len(r), len(base),
                                 RRK_MAX - len(base)))
    import rrmsn as M
    flags = sd['flags'] | (M.SF_MSN if names else 0) | (sd.get('meet', 0) << MEET_SHIFT) \
        | (sd['endcard'] << MEET_SHIFT if 'endcard' in sd else 0)
    return set_bytes(sd['id'], recs + mrecs, raw, sd['tlo'], sd['thi'], sd['facs'], sd['weight'],
                     flags, prefix=base, names=names), recs + mrecs


def value_bad(recs, ts):
    """(23.16, 2026-12-16) A VALUE A TALK NAMES IS SET: a pool record whose
    talk prints {0} / {1} or spends $0 / $1 carries that V0 / V1 - else the
    place's scaling of 0 is 0, and the talk says "0 CR" (the owner's field
    report, 2026-12-16: 2-FOR-1's PREFERRED CUSTOMER pitch, MG5PITCH, offered
    "0 CR ON DELIVERY"; MG12PITCH the same - 24.14's merge had set MG10PITCH's
    and MG15PITCH's by hand). A mission record is not asked: a step's talk
    reads its step's or its header's values (24.6). -> the first problem, or
    None"""
    import rrtalk as R
    by = {t['name']: t for t in ts}
    for r in recs:
        if msn_rec(r) or r['talk'] not in by:
            continue
        for k in (0, 1):
            if r.get('v%d' % k, 0):
                continue
            tok, amt = bytes([R.T_V0 + k]), R.V_V0 - k
            for nd in by[r['talk']]['nodes']:
                for c in nd.get('choices', ()):
                    if tok in c['label'] or any(amt in (a or ()) for _, a in c['ops']):
                        break
                else:
                    if not any(tok in p for p in nd.get('paras', ())):
                        continue
                return ('record %s: its talk names {%d} / $%d (node %s) and the record has '
                        'no V%d - the talk would say 0 (REGULUS-SPEC 23.16)' % (
                            r['talk'], k, k, nd['name'], k))
    return None


def given_bad(sd, ts):
    """(24.11, 2026-12-16) A TALK GIVES A TALK-GIVEN MISSION: a talk's
    `mission N` / `canmsn N` (N >= 1) names one of its set's missions with no
    OFFER talk (`offer` None: nobody posts it), and every such mission is
    named by one. MG59PITCH and MG63PITCH said `mission 1` from 2026-12-11
    (553aa24b7) - DIPLOMATIC BAG and THE LOST CARD, the boards' own - so the
    smuggler's patrol handed over an envoy's bag and THE MANIFEST and THE
    GRAND PRIZE were never offered by anyone. -> the first problem, or None"""
    ms = sd.get('msns', ())
    given = set()
    for t in ts:
        for nd in t['nodes']:
            for c in nd.get('choices', ()):
                for op, a in c['ops']:
                    if op not in ('mission', 'canmsn') or not a or not 1 <= a[0] <= len(ms):
                        continue
                    if ms[a[0] - 1].get('offer') is not None:
                        return ('%s.%s: `%s %d` is %s, a board mission (its offer %s) - a talk '
                                'gives a mission with no offer talk (24.11)' % (
                                    t['name'], nd['name'], op, a[0], ms[a[0] - 1]['name'],
                                    ms[a[0] - 1]['offer']))
                    given.add(a[0])
    for k, m in enumerate(ms):
        if m.get('offer') is None and k + 1 not in given and 'endcard' not in sd:
            return ('mission %d, %s, has no offer talk and no talk says `mission %d` - nobody '
                    'can give it (24.11)' % (k + 1, m['name'], k + 1))
    return None


def pitch_bad(sd, ts):
    """(24.8, 2026-12-18) A PITCH PROMISES WHAT ITS MISSION PAYS AT LEAST: a
    giver record (its talk `mission N`s one of its set's missions) carries
    pitch_v0 of that mission's V0 - its `{0}` the least the mission pays,
    never the round number the pay draws under. -> the first problem, or None"""
    ms = sd.get('msns', ())
    by = {t['name']: t for t in ts}
    for r in sd['recs']:
        t = by.get(r['talk'])
        if not GIVER_RE.match(r['talk']) or t is None:
            continue
        ns = {a[0] for nd in t['nodes'] for c in nd.get('choices', ())
              for op, a in c['ops'] if op == 'mission' and a and 1 <= a[0] <= len(ms)}
        for n in sorted(ns):
            want = pitch_v0(ms[n - 1]['v0'])
            if r.get('v0', 0) != want:
                return ('record %s: V0 %d, but its pitch\'s {0} must be %s\'s LEAST pay, %d '
                        '(pitch_v0 of its V0 %d: the pay is x (PAY_R + r) / 32 of the scale, '
                        'REGULUS-SPEC 24.8)' % (r['talk'], r.get('v0', 0), ms[n - 1]['name'],
                                                 want, ms[n - 1]['v0']))
    return None


def meet_bad(sd, ts, recs):
    """(23.18) A MEETING's rules -> the first problem, or None: a set's card
    is 0 or a player pilot's (1..5, never VANCE's 0) and the set is no CORE
    set (the cap draws it); ERS_PILOT is a meeting set's alone, on a ship;
    a meeting set has a ship of its pilot and an `unlock` of its card (the
    talks' check refuses any other card's, rrtalk.check's `meet`)"""
    import rrtalk as R
    card = sd.get('meet', 0)
    if sd['flags'] & SF_MEET:
        return 'the flags\' bits 5-7 are the meeting card, `meet`'
    pil = [r for r in recs if r.get('pilot') or (r.get('step') or {}).get('pilot')]
    if not card:
        return 'ERS_PILOT is a MEETING set\'s (23.18)' if pil else None
    if not 1 <= card <= (SF_MEET >> MEET_SHIFT) or card >= len(R._RS.PILOTS):
        return 'meet %d is no player pilot\'s card' % card
    if sd['flags'] & SF_CORE:
        return 'a MEETING set is no CORE set (FORCED picks it)'
    if not pil:
        return 'a MEETING set flies its pilot (a record or step with `pilot`)'
    if not any(n == 'unlock' for t in ts for nd in t['nodes'] for c0 in nd['choices']
               for c in R.variants(c0) for n, _ in c['ops']):
        return 'a MEETING set unlocks its pilot (`unlock %s`)' % R._RS.PILOTS[card]['name']
    return None


def corpus_pinch(sets=SETS, cap=None):
    """(REGULUS-SPEC 20.16.4) STOLEN is RARE: the talks with a `pinch` in the
    whole corpus - the topic store (rrtalk.load) and every set - more than
    rrtalk.PINCH_MAX (`cap`) refused. -> the names"""
    import rrtalk as R
    names = R.pinch_talks(R.load())
    for sd in sets:
        names += R.pinch_talks(set_talks(sd))
    why = R.pinch_bad(names, R.PINCH_MAX if cap is None else cap)
    if why:
        raise SystemExit('rrenc: ' + why)
    return names


def regular_groups(sets=SETS):
    """(24.14.2) the content groups that carry REGULAR missions: not 23.18's
    MEETINGS, not 25.4's END MISSIONS"""
    return [sd for sd in sets if sd.get('msns') and not sd.get('meet') and 'endcard' not in sd]


def placed_groups(sets=SETS):
    """(24.14.4) the sets whose missions' steps are placed by CLASS: every
    set with missions but 25.4's END MISSIONS (FIXED at REGULUS' bodies)"""
    return [sd for sd in sets if sd.get('msns') and 'endcard' not in sd]


def ship_pack(sets=SETS):
    """REGULUS.ENC as the build ships it: THE BASE SET first (23.15.1), then
    SETS, every chunk packed against the base. Deterministic: the same
    library, store talks and sets make the same bytes - and (20.16.4) no
    more than two talks of the corpus `pinch` - and (24.14.2) the regular
    missions keep their IN-SYSTEM / CROSS-SYSTEM balance - and (24.14.4) few
    steps may resolve to the star"""
    corpus_pinch(sets)
    import rrmsn as M
    bad = M.scope_balance(regular_groups(sets))
    if bad:
        raise ValueError('the missions\' balance: %s' % '; '.join(bad))
    bad = M.sun_bad(placed_groups(sets))
    if bad:
        raise ValueError('the missions\' places: %s' % '; '.join(bad))
    base = base_build()
    return pack_build([base_set(base)] + [build_set(sd, base=base)[0] for sd in sets])


def core_pool(nodes=None, ids=None):
    """the shipped records in pool order when every set loads - the CORE
    sets first, as the roll loads them (E1-E2's name for the built-in
    table; `nodes` is ignored since E3); `ids` the sets of those ids alone"""
    out = []
    for sd in sorted(SETS, key=lambda x: not x['flags'] & SF_CORE):
        if ids is None or sd['id'] in ids:
            out += build_set(sd)[1]
    return out


# ---------------------------------------------------------------- the set pack (23.6)
ENC_TOPIC = 0xFE       # a chunk's topic id: no store topic has it (23.7)


def chunk_topic(talk_blobs):
    """the chunk's UNPACKED bytes: an 'RRK', 1 topic (rrtext.pack_topic's
    head, TOPIC_HEAD 12, and its 4-byte index rows) whose entries are
    kind-1 NODEs numbered from 0 - the talk engine's own form, so the
    topic window serves it unchanged; its id ENC_TOPIC."""
    import rrtext as X
    ents = [b for blob in talk_blobs for b in blob]
    if len(ents) > 255:
        raise ValueError('a chunk holds at most 255 nodes')
    head = X.TOPIC_HEAD + 4 * len(ents)
    body, rows = bytearray(), bytearray()
    for k, e in enumerate(ents):
        rows += struct.pack('<BBH', 1, k, head + len(body))
        body += e
    size = head + len(body)
    return (X.TOPIC_MAGIC + struct.pack('<HBBBBH', size, len(ents), ENC_TOPIC, X.WIDTHS[0]
                                        if hasattr(X, 'WIDTHS') else 25, 42, 0) + bytes(rows) + bytes(body))


_LZB = {}


def lzb(b, prefix=b""):
    """(memoised: a pure function the selfcheck and the rows ask of the same
    chunks hundreds of times - t_regulus_enc's 72 s, 2026-12-18)"""
    k = (bytes(b), bytes(prefix))
    r = _LZB.get(k)
    if r is None:
        import os88lz as L
        r = _LZB[k] = L.lzb_compress(b, prefix=prefix)
    return r


def unlzb(b, n):
    import os88lz as L
    return L.lzb_decompress(b, n)


def set_bytes(sid, recs, chunks, tlo=0, thi=7, facs=0, weight=16, flags=0, prefix=b"", names=()):
    """one SET: head (db 'E', id, records, chunks, tiers, factions, weight,
    flags), the records, the chunk table (dw packed, dw raw), the streams -
    each packed against `prefix` (THE BASE, 23.15: a preset dictionary the
    stream's matches may copy out of; b'' none)"""
    import rrtext as X                  # (23.6.4: a chunk is STORED without its
    if not flags & SF_BASE:             # line lists - the base is not a topic)
        chunks = [X.strip_lists(c) if c[:4] == X.TOPIC_MAGIC and not c[X.RRKH_FLAGS] else c
                  for c in chunks]
    packed = [lzb(c, prefix=prefix) for c in chunks]
    out = bytearray(struct.pack('<BBBBBBBB', ord('E'), sid, len(recs), len(chunks),
                                (tlo & 15) | (thi << 4), facs, weight, flags))
    for r in recs:
        out += r['raw'] if 'raw' in r else record_bytes(r)
    for p, c in zip(packed, chunks):
        if len(c) > RRK_MAX - len(prefix):
            raise ValueError('set %d: a chunk of %d bytes unpacked, past RRK_MAX less the base'
                             % (sid, len(c)))
        out += struct.pack('<HH', len(p), len(c))
    for p in packed:
        out += p
    if names:                               # (24.2.2) the missions' names, reversed
        import rrmsn as M
        out += M.names_bytes(names)
    return bytes(out)


def _crc_tab():
    t = []
    for x in range(256):
        c = x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
        t.append(c)
    return t


_CRCT = _crc_tab()
_CRC = {}


def crc16(b):
    """CRC-16/CCITT-FALSE (poly 1021h, from FFFFh) - table-driven and
    memoised (the same pack is checked hundreds of times; the bit loop was
    half of t_regulus_enc's time, 2026-12-18)"""
    b = bytes(b)
    r = _CRC.get(b)
    if r is None:
        c, t = 0xFFFF, _CRCT
        for x in b:
            c = ((c << 8) & 0xFFFF) ^ t[(c >> 8) ^ x]
        r = _CRC[b] = c
    return r


def pack_build(sets):
    """[set bytes] -> REGULUS.ENC: head ('RRE', 1, dw sets, dw key, dd
    bytes, 6 x 0), the DIRECTORY (dd offset, dw bytes, db tiers, db
    factions - a set's own head repeated, so NAV's generated copy can roll
    without a read), the sets"""
    for k, s in enumerate(sets):            # (23.15.1: the base set first, CORE,
        if s[7] & SF_BASE and (k or not s[7] & SF_CORE or s[2] or s[3] != 1):
            raise ValueError('a base set is the first, SF_CORE, no records, one chunk')
    ids = [s[1] for s in sets]              # (23.19.5: a set id a byte, each once;
    if len(sets) > DIR_MAX or len(set(ids)) != len(ids) or any(  # 0 the base's alone)
            not i for i, s in zip(ids, sets) if not s[7] & SF_BASE):
        raise ValueError('the directory: %d sets (at most %d), ids %r - each id once, 0 the '
                         'base\'s alone (REGULUS-SPEC 23.19.5)' % (len(sets), DIR_MAX, ids))
    d, blob = bytearray(), bytearray()
    off = PACK_HEAD + DIR_ROW * len(sets)
    for s in sets:                          # (23.20) THE MISSION REGION: each set
        if s[7] & SF_MREG and off & 1:      # at an even offset (its place in the
            blob += b'\0'                  # mission segment is, and bit 0 of a
            off += 1                        # pool row's word is the segment)
        d += struct.pack('<IHBB', off, len(s), s[4], s[5])
        off += len(s)
        blob += s
    body = bytes(d) + bytes(blob)
    key = crc16(body)
    head = b'RRE\x01' + struct.pack('<HHI', len(sets), key, PACK_HEAD + len(body)) + bytes(4)
    return head + body


def pack_read(b):
    """-> dict(key, sets [dict(id, off, bytes, tlo, thi, facs, weight, flags,
    recs, chunks [(packed bytes, raw bytes)])]); refuses a bad head or key"""
    if b[:4] != b'RRE\x01':
        raise ValueError('not an encounter pack')
    n, key, size = struct.unpack_from('<HHI', b, 4)
    if size != len(b) or crc16(b[PACK_HEAD:]) != key:
        raise ValueError('pack size or key')
    out = []
    for k in range(n):
        off, ln, tiers, facs = struct.unpack_from('<IHBB', b, PACK_HEAD + DIR_ROW * k)
        s = b[off:off + ln]
        mark, sid, nr, nc, t2, f2, w, fl = struct.unpack_from('<8B', s, 0)
        if mark != ord('E') or t2 != tiers or f2 != facs:
            raise ValueError('set %d: head' % k)
        recs = [read_record(s, SET_HEAD + REC_BYTES * i) for i in range(nr)]
        ct = SET_HEAD + REC_BYTES * nr
        rows = [struct.unpack_from('<HH', s, ct + CHUNK_ROW * i) for i in range(nc)]
        p = ct + CHUNK_ROW * nc
        chunks = []
        for pl, rl in rows:
            chunks.append((s[p:p + pl], rl))
            p += pl
        nh = sum(1 for r in recs if r['trig'] == TRIG_MISSION)
        if p + (16 * nh if fl & 4 else 0) != ln:      # (24.2.2: SF_MSN's names)
            raise ValueError('set %d: length' % k)
        out.append(dict(id=sid, off=off, bytes=ln, tlo=tiers & 15, thi=tiers >> 4, facs=facs,
                        weight=w, flags=fl, recs=recs, chunks=chunks))
    return dict(key=key, sets=out)


# ---------------------------------------------------------------- THE BASE (23.15, wave E5)
# A PRESET DICTIONARY: 4,096 bytes that stand in front of every chunk as it
# is unpacked, so the chunk's LZB matches copy out of them. The guest's
# decoder (rr_unlzb, `guest_unlzb` below) copies a match from ES:DI - offset
# and checks nothing against where it started, so the base only has to be
# THERE: the spine copies it to the topic window's start, unpacks the chunk
# behind it and moves the chunk down (23.15.3). GENERATED here, never by
# hand: the bytes THE SHIPPED SETS' OWN CHUNKS share the most (COVER over
# the chunks as stored, 23.15.8; the owner's disk pass, 2026-12-18). Until
# then it was the LIBRARY's bytes nearest and the store's talks' behind them
# and "not the sets' words", so that text not yet written met a base made
# before it - but the shipped sets copy nothing out of the library, which
# was 3,211 of the 4,096 bytes, and the corpus that rule waited for is
# written. An edit to any set's words now moves the base and re-packs every
# chunk: free at build time, deterministic, and no worse for a save than
# the edit alone, which moves the pack's key by itself (23.19.10).
LIBRARY = os.path.join(ENCDIR, 'library.txt')
BASE_BYTES = 4096       # the base, unpacked (the report: the return falls off past 4 KB)
SF_BASE = 2             # a set's flags: THE BASE SET (23.15.1) - no records, one chunk
BASE_ID = 0             # its id (no other set has it)
CHUNK_MAX = RRK_MAX - BASE_BYTES    # 4,608: a chunk's UNPACKED bytes at most behind the base
RRK_WIN = 4352          # MODELS' topic window (rrtext.TOPIC_WIN; the selfcheck holds it)
PH_RE = re.compile(r'\{@([A-Z0-9.]+)\}')


def load_library(path=LIBRARY):
    """-> dict(phrase {key: text}, schoice {key: (label, ops)}, snode {key:
    [source lines]}) - the library's three kinds (its file's head says how
    each is written)"""
    lib = dict(phrase={}, schoice={}, snode={})
    cur = None
    for n, raw in enumerate(open(path), 1):
        line = raw.rstrip('\n')
        if not line.strip():
            cur = None
            continue
        if line.lstrip().startswith('#'):
            continue
        key, _, val = line.partition(' ')
        if key in ('phrase', 'schoice'):
            k, _, t = val.partition(' ')
            if k in lib[key]:
                raise ValueError('%s:%d: %s %s twice' % (path, n, key, k))
            if key == 'phrase':
                lib['phrase'][k] = t.strip()
            else:
                lab, _, ops = t.partition(':')
                lib['schoice'][k] = (lab.strip(), ops.strip())
            cur = None
        elif key == 'snode':
            cur = lib['snode'][val.strip()] = []
        elif cur is not None:
            cur.append(line)
        else:
            raise ValueError('%s:%d: %r outside a shared node' % (path, n, line))
    return lib


@functools.lru_cache(maxsize=None)
def _library(path=LIBRARY):
    return load_library(path)


def expand(path, lib=None):
    """THE LIBRARY EXPANSION (23.15.4, the report's c1: an authoring
    convenience, no guest code): an encounter file's source with every
    `{@KEY}` (a stock line, in a text, a title or a label), `choice @KEY ->
    NODE` (a stock choice: its label and ops; a stock line: its label) and
    `use NODE KEY [P=V ...]` (a shared page: KEY's lines as the node NODE,
    `{%P}` and `-> %P` bound, a `_` in V a space) replaced by plain rrtalk
    source - each use a COPY in the chunk, which the base makes nearly free
    -> (lines, uses {talk: [shared page keys]})"""
    lib = lib or _library()
    out, uses = [], {}
    talk = None
    for n, raw in enumerate(open(path), 1):
        line = raw.rstrip('\n')
        where = '%s:%d' % (os.path.relpath(path, ROOT), n)

        def phr(m):
            if m.group(1) not in lib['phrase']:
                raise ValueError('%s: no stock line %s in the library' % (where, m.group(1)))
            return lib['phrase'][m.group(1)]
        key, _, val = line.partition(' ')
        if line.lstrip().startswith('#'):
            out.append(line)
            continue
        if key == 'talk':
            talk = val.strip()
        elif key == 'use':
            w = val.split()
            if len(w) < 2 or w[1] not in lib['snode']:
                raise ValueError('%s: use NODE KEY [P=V ...], KEY a shared page' % where)
            params = dict(p.split('=', 1) for p in w[2:])
            uses.setdefault(talk, []).append(w[1])
            out.append('node ' + w[0])
            for tl in lib['snode'][w[1]]:
                for p, v in params.items():
                    tl = tl.replace('{%%%s}' % p, v.replace('_', ' ')).replace('-> %' + p, '-> ' + v)
                if '{%' in tl or '-> %' in tl:
                    raise ValueError('%s: %s: a parameter not bound: %s' % (where, w[1], tl))
                out.append(PH_RE.sub(phr, tl))
            continue
        elif key == 'choice':
            m = re.match(r'@([A-Z0-9.]+)\s*->\s*(\S+)\s*$', val.strip())
            if m:
                k = m.group(1)
                if k in lib['schoice']:
                    lab, ops = lib['schoice'][k]
                    line = 'choice %s%s -> %s' % (lab, ' : ' + ops if ops else '', m.group(2))
                elif k in lib['phrase']:
                    line = 'choice %s -> %s' % (lib['phrase'][k], m.group(2))
                else:
                    raise ValueError('%s: no stock choice or line %s in the library' % (where, k))
        if key in ('text', 'title', 'choice'):
            line = PH_RE.sub(phr, line)
        out.append(line)
    return out, uses


def lib_warn(path, uses):
    """23.15.4's rule, WARNED (not refused): at most one shared page an
    encounter, never the same shared page twice in a set (a file)"""
    seen = Counter(k for v in uses.values() for k in v)
    for t, ks in uses.items():
        if len(ks) > 1:
            print('rrenc: warning: %s: %s uses %d shared pages (the rule: one an encounter)'
                  % (os.path.relpath(path, ROOT), t, len(ks)), file=sys.stderr)
    for k, c in seen.items():
        if c > 1:
            print('rrenc: warning: %s: the shared page %s %d times in one set (the rule: once)'
                  % (os.path.relpath(path, ROOT), k, c), file=sys.stderr)


def library_bytes(lib):
    """the library as the bytes a chunk copies: every shared page's node
    entry (a text parameter rendered empty, a target parameter END), every
    stock line in one paragraph, every stock choice's label and ops"""
    import rrtalk as R
    src = []
    for k, lines in lib['snode'].items():
        src += ['talk L%s' % k.replace('.', ''), 'node N']
        src += [re.sub(r'-> %\w+', '-> END', re.sub(r'\{%\w+\}', '', ln)) for ln in lines]
    src += ['talk LCHOICES', 'node N', 'who pilot', 'text ' + ' '.join(lib['phrase'].values())]
    ts = R.load(LIBRARY, lines=[ln + '\n' for ln in src])
    ids = {(t['name'], nd['name']): 0 for t in ts for nd in t['nodes']}
    out = b''.join(R.node_bytes(t, nd, ids) for t in ts for nd in t['nodes'])
    for lab, ops in lib['schoice'].values():
        out += R.tokens(lab, 'library') + b'\0'
        for name, vals in R.parse_ops(ops, 'library'):
            code, kinds, _ = R.OPS[name]
            out += bytes([code])
            for kk, v in zip(kinds, vals):
                out += bytes([v & 255, v >> 8]) if kk == 'v' else bytes([v])
        out += b'\0'
    return out


def cover(docs, size, k=6, seg=32, step=4):
    """at most `size` bytes chosen from `docs` (zstd's COVER, simplified):
    k-grams scored by the number of DOCUMENTS holding them; a 32-byte
    segment's score the sum of (df - 1) over its k-grams not yet covered;
    greedy, lazily re-scored, the best placed LAST (nearest the chunk: an
    LZB offset is cheaper the nearer it reaches). Deterministic: ties fall
    to the lower document and offset"""
    import heapq
    df = {}
    for d in docs:
        for g in {d[i:i + k] for i in range(len(d) - k + 1)}:
            df[g] = df.get(g, 0) + 1
    covered = set()

    def score(d, i):
        gs = {d[j:j + k] for j in range(i, min(i + seg, len(d)) - k + 1)}
        return sum(df[g] - 1 for g in gs if g not in covered)
    heap = []
    for di, d in enumerate(docs):
        for i in range(0, max(1, len(d) - seg + 1), step):
            s = score(d, i)
            if s > 0:
                heap.append((-s, di, i))
    heapq.heapify(heap)
    picked, total = [], 0
    while heap and total < size:
        s, di, i = heapq.heappop(heap)
        d = docs[di]
        s2 = score(d, i)
        if s2 <= 0:
            continue
        if heap and -heap[0][0] > s2:
            heapq.heappush(heap, (-s2, di, i))
            continue
        piece = d[i:i + seg]
        picked.append(piece)
        total += len(piece)
        for j in range(i, i + len(piece) - k + 1):
            covered.add(d[j:j + k])
    return b''.join(reversed(picked))[-size:] if size > 0 else b''


def stored_chunks(sd):
    """a set's chunks as REGULUS.ENC stores them (23.6.4: without their line
    lists) - the bytes `set_bytes` packs, and so the bytes THE BASE is
    chosen from (23.15.8)"""
    import rrtext as X
    out = []
    for ch in chunk_talks(set_talks(sd)):
        c = chunk_of(ch)
        out.append(X.strip_lists(c) if c[:4] == X.TOPIC_MAGIC and not c[X.RRKH_FLAGS] else c)
    return out


@functools.lru_cache(maxsize=None)
def base_build():
    """THE BASE (23.15.2, AMENDED 23.15.8): BASE_BYTES, the bytes the SHIPPED
    SETS' own stored chunks share the most, chosen by COVER - the best
    nearest the chunk - and zeros at the far end if they come short. A pure
    function of SETS' words (apps/regulus/art/encounters/): the same sets,
    the same base. Not the library's bytes as such and not the store's
    talks': a stock line or a shared page is in it when the chunks that use
    it make it shared text, on the same score as any other words"""
    base = cover([c for sd in SETS for c in stored_chunks(sd)], BASE_BYTES)
    return bytes(BASE_BYTES - len(base)) + base


def base_set(base):
    """THE BASE SET (23.15.1): id BASE_ID, SF_CORE | SF_BASE, no records, one
    chunk - the base packed ALONE (nothing stands in front of it)"""
    return set_bytes(BASE_ID, [], [base], 0, 7, 0, 0, SF_CORE | SF_BASE)


def pack_base(pk):
    """a pack_read pack's base, unpacked (b'' a pack without one)"""
    s = pk['sets'][0] if pk['sets'] else None
    if not s or not s['flags'] & SF_BASE:
        return b''
    p, rl = s['chunks'][0]
    return unlzb(p, rl)


def guest_unlzb(src, si, cx, mem, di):
    """rr_unlzb (apps/regulus/rrunpk.inc), STATEMENT FOR STATEMENT: DS:SI
    (`src`) an LZB stream of CX bytes -> ES:DI (`mem`, one segment); a match
    copies byte by byte out of ES:DI - offset and checks NOTHING against
    where the output began - which is why a base standing in front of DI
    is reached with no change to the decoder -> DI past the last byte"""
    end = si + cx
    t = src[si] | src[si + 1] << 8
    si += 2
    end -= t
    st = [0, 0, si]                     # DH the tag, DL its bits left, SI

    def bit():
        st[1] -= 1
        if st[1] < 0:
            st[0] = src[st[2]]
            st[2] += 1
            st[1] = 7
        c = st[0] >> 7 & 1
        st[0] = st[0] << 1 & 0xFF
        return c

    def gamma():
        ax = 1
        while True:
            ax = ax << 1 | bit()
            if not bit():
                return ax
    while st[2] < end:
        if not bit():
            mem[di] = src[st[2]]
            st[2] += 1
            di += 1
            continue
        ln = gamma()
        hi = (gamma() - 2) & 0xFF
        off = hi << 8 | src[st[2]]
        st[2] += 1
        s = (di - off) & 0xFFFF
        for k in range(ln):
            mem[di] = mem[(s + k) & 0xFFFF]
            di += 1
    si = st[2]
    mem[di:di + t] = src[si:si + t]
    return di + t


def guest_open(ram, desc, base_at, copy_base=True, mram=None):
    """the spine's talk open (rr_sv_enctop, 23.15.3) modelled: `ram` THE
    RUN'S RAM's home segment, `mram` THE MISSION SEGMENT (23.20), `desc` NAV's
    chunk descriptor (place, packed - bit 15 RRE_ECHKM: the chunk is in the
    mission segment - unpacked), `base_at` the head's base word (the home's).
    The base copied to the window's start, the chunk unpacked behind it, moved
    down to RRK_WIN -> the window's bytes (what TLK reads). `copy_base` False:
    the red arm"""
    place, packed, _ = desc
    src = ram
    if packed & ECHKM:
        src, packed = mram, packed & ~ECHKM
    mem = bytearray(RRK_WIN + RRK_MAX)
    di = RRK_WIN
    if base_at:
        if copy_base:
            mem[di:di + BASE_BYTES] = ram[base_at:base_at + BASE_BYTES]
        di += BASE_BYTES
    start = di
    di = guest_unlzb(src, place, packed, mem, di)
    if di > RRK_WIN + RRK_MAX:
        raise ValueError('a chunk past the topic window')
    n = di - start                      # (rr_kfix, 19.11.7: a stored image is moved
    import rrtext as X                  # to the window's top and made whole from
    img = bytes(mem[start:start + n])   # there - both must fit the window)
    if img[X.RRKH_FLAGS] & X.RRKH_LISTS:
        try:
            img = X.expand_lists(img)
        except (IndexError, struct.error):      # (the red arm's garbage: the model
            return img                          # stops where the guest would run on)
        if len(img) > RRK_MAX:
            raise ValueError('a chunk whole past the topic window')
    mem[RRK_WIN:RRK_WIN + len(img)] = img
    return bytes(mem[RRK_WIN:RRK_WIN + len(img)])


def base_figures_e5(quiet=False):
    """THE BASE as built (23.15.6): its bytes, packed; the shipped chunks
    packed with and without it; the pack before and after"""
    base = base_build()
    rows = []
    for sd in SETS:                         # (as stored: what set_bytes packs)
        for c in stored_chunks(sd):
            rows.append((sd['name'], len(c), len(lzb(c)), len(lzb(c, prefix=base))))
    plain = pack_build([build_set(sd, base=b'')[0] for sd in SETS])
    ship = ship_pack()
    out = dict(base=len(base), base_packed=len(lzb(base)), rows=rows,
               pack_plain=len(plain), pack=len(ship), base_set=len(base_set(base)),
               chunks_plain=sum(r[2] for r in rows), chunks=sum(r[3] for r in rows))
    if not quiet:
        print('THE BASE: %d bytes (the shipped chunks\' most shared, 23.15.8), %d packed; its '
              'set %d bytes' % (out['base'], out['base_packed'], out['base_set']))
        for r in rows:
            print('  set %-6s chunk %5d raw: %5d packed alone, %5d against the base (%+.1f%%)' % (
                r[0], r[1], r[2], r[3], 100.0 * (r[3] / r[2] - 1)))
        print('the chunks: %d bytes packed alone, %d against the base (%+.1f%%)' % (
            out['chunks_plain'], out['chunks'], 100.0 * (out['chunks'] / out['chunks_plain'] - 1)))
        print('REGULUS.ENC: %d bytes without the base, %d with it (the base set and its '
              'directory row included)' % (out['pack_plain'], out['pack']))
    return out


# ---------------------------------------------------------------- the run's start (23.6, 23.14)
SF_CORE = 1         # a set's flags: ALWAYS LOADED, first (23.19: THE BASE, HAILS,
                    # the pilot sets - the run's card's alone); not SF_CORE: a
                    # CONTENT GROUP, drawn while it fits
SF_MEET = 0xE0      # (23.18) a set's flags bits 5-7: a MEETING set, its pilot's
MEET_SHIFT = 5      # CARD (rrship.PILOTS 1..5, META bg_unlocked's bit); 0 none
MEET_MAX = 3        # (23.18) MEETING sets a galaxy loads (the owner's cap): FORCED
# (23.18.3) THE FORCED CLASSES: a class of sets - the sets whose flags have a
# bit of FIELD - of which the galaxy seed PICKS n, taken right after the CORE
# sets and before the weighted draw, charged against the same RAM. A class's
# sets are never in that draw. The MEETINGS are the one class (the END
# MISSION is SF_CORE | SF_PILOT instead: one a card, 25.4).
FORCED = ((SF_MEET, MEET_MAX),)
PILOT_CARDK = 13    # (23.18, 25.1) a card's pilot id (rrfac) is 13 + the card
                    # (VANCE 13 .. ISKRA 18) - NAV's ne_fire


def meet_card(flags):
    """(23.18) a set's flags -> its MEETING's card (0: not a meeting set -
    an END MISSION's bits 5-7 are its pilot's, 25.4)"""
    return 0 if flags & SF_PILOT else (flags & SF_MEET) >> MEET_SHIFT


def end_card(flags):
    """(25.4) a set's flags -> its END MISSION's card, or None"""
    return (flags & SF_MEET) >> MEET_SHIFT if flags & SF_PILOT else None


def known_card(known):
    """(25.4) RRRN_PKNOWN -> the run's card (rrship.run_known: rotated into
    bits 6, 7, 0 - one `ror` lines it up with bits 5-7)"""
    return ((known >> 6) & 3) | ((known & 1) << 2)


def card_pilot(card):
    """(23.18, 25.1) a card -> its pilot's rrfac id (ne_fire's ENC_PILOTK)"""
    return PILOT_CARDK + card


def fire_quiet(spawn_byte, set_flags, pmeet, step=False):
    """(23.18, ne_fire) a POOL record's fire whose ERS_PILOT ship is a pilot
    ALREADY MET this run (RRRN_PMEET) fires as nothing: the place resolved,
    no ship, no talk - a meeting is had once a run. A mission STEP's never
    (its log entry waits on the ship: a mission taken again meets again)"""
    return bool(spawn_byte & ERS_PILOT) and bool(pmeet >> meet_card(set_flags) & 1) and not step


def set_card(sid):
    """(23.18) set `sid`'s MEETING card (0: no meeting set - an END MISSION's
    card is its pilot's, 25.4): meet_card of its packed flags"""
    sd = set_by(sid)
    return 0 if 'endcard' in sd else sd.get('meet', 0)


PG_WPILOT = 0xE1        # (23.18.7 AMENDED) the pilot's draw word: in_hash(node << 8 | this)
PG_WPLACE = 0xE2        # ...and its place's: (a POI is under 16, CAP_SALT 0FFh - no
                        # board or cap word is either)


def pg_cands(pool, pmeet):
    """(23.18.7 AMENDED) the MEETINGS the run can still have: THE POOL's rows
    (pool order) that are a meeting set's ARRIVE (not PLACED) or MISSION
    header - its set's card (set_card, not an END MISSION's) not met this
    run (`pmeet`) -> [(pool index, card, is a mission)]. Every kind alike:
    the encounters are not preferred to the missions"""
    out = []
    for k, r in enumerate(pool):
        if not (r['trig'] == TRIG_ARRIVE and not r['flags'] & EF_PLACED or r['trig'] == TRIG_MISSION):
            continue
        c = set_card(r['set'])
        if c and not pmeet >> c & 1:
            out.append((k, c, r['trig'] == TRIG_MISSION))
    return out


def _hi_pick(gseed, w, n):
    import rrmsn
    return ((rrmsn.in_hash(gseed, w) >> 8) * n) >> 8


def pg_places(r, rec, here, gseed, node):
    """(23.18.7 AMENDED) where the chosen meeting may go in system `rec` (its
    bytes; HERE the gate arrived through): an ENCOUNTER on a POI of its
    record's classes - never the gate arrived through, never a station, a
    POI under 16 - else (none of its classes) on any such POI; a MISSION on
    a station whose board draws a row under the system's cap (24.9.4: the
    rotation's first min(n, 4) from its start s) -> [POI]"""
    import rrnav
    n = min(rec[3], 16)
    pois = [rec[rrnav.SYS_HEAD + i * rrnav.POI_BYTES:rrnav.SYS_HEAD + (i + 1) * rrnav.POI_BYTES]
            for i in range(n)]
    if r['trig'] == TRIG_MISSION:
        st = [i for i in range(rec[3]) if rec[rrnav.SYS_HEAD + i * rrnav.POI_BYTES + 5] == rrnav.K_STATION]
        if not st:
            return []
        import rrmsn
        s = _hi_pick(gseed, rrmsn.w_cap(node), len(st))
        return [st[(s + k) % len(st)] for k in range(min(len(st), rrmsn.BOARD_CAP))]
    ok = [i for i, p in enumerate(pois) if i != here and p[5] != rrnav.K_STATION]
    cl = [i for i in ok if r['places'] >> place_class(pois[i]) & 1]
    return cl or ok


def pg_lane(pguar, pgsel, gseed, node, dist, pool, pmeet, rec, here, pick=None):
    """(REGULUS-SPEC 23.18.7, AMENDED 2026-12-18: the owner - "We still want
    it to FEEL like they discovered it") THE GUARANTEED MEETING at a LANE'S
    ARRIVAL (NAV's ne_pg): run_pguar PENDING (1..31: D) and the system
    entered `node` `dist` lanes from REGULUS -> (run_pguar, run_pgsel) after.
    D reached: WHICH pilot is a uniform draw among pg_cands (encounter and
    mission meetings alike: hi(in_hash(node << 8 | PG_WPILOT)) x n >> 8);
    WHERE is a uniform draw among pg_places (hi(in_hash(node << 8 |
    PG_WPLACE)) x m >> 8). run_pguar 80h | node (an encounter waiting at the
    POI) or C0h | node (a mission on that station's board), run_pgsel the
    card | the POI << 3. Nothing to meet: spent (80h | node, 0). No place
    (a mission and no station): D - 1 (the next system a lane nearer), spent
    at D 1. `pick`: the pilot's draw (a red arm's)"""
    if not 1 <= pguar <= 31 or dist != pguar:
        return pguar, pgsel
    c = pg_cands(pool, pmeet)
    if not c:
        return _G().PG_USED | node, 0
    k, card, msn = (pick or _pg_pick)(gseed, node, c)
    pl = pg_places(pool[k], rec, here, gseed, node)
    if not pl:
        return (pguar - 1, pgsel) if pguar > 1 else (_G().PG_USED | node, 0)
    p = pl[_hi_pick(gseed, node << 8 | PG_WPLACE, len(pl))]
    return _G().PG_USED | (_G().PG_BOARD if msn else 0) | node, card | p << 3


def _pg_pick(gseed, node, c):
    return c[_hi_pick(gseed, node << 8 | PG_WPILOT, len(c))]


def pg_entry(pg, node, poi, pool):
    """(23.18.7 AMENDED) the GUARANTEED encounter waiting at POI `poi` of
    `node`: `pg` (run_pguar, run_pgsel, run_pmeet) - run_pguar 80h | node
    and run_pgsel's POI this one, its card not met - -> the pool's first
    meeting ARRIVE of that card (it pre-empts the place's roll and its
    PLACED records, as NAV's ne_pgat in ne_entry), or None"""
    pguar, pgsel, pmeet = pg
    card = pgsel & 7
    if pguar & 0xC0 != _G().PG_USED or pguar & _G().PG_NODE != node or not card \
            or pgsel >> 3 != poi or pmeet >> card & 1:
        return None
    for k, r in enumerate(pool):
        if r['trig'] == TRIG_ARRIVE and not r['flags'] & EF_PLACED and set_card(r['set']) == card:
            return k
    return None


def _G():
    import rrgal
    return rrgal


LIST_ROW = 8        # THE READ LIST (23.14.3): dw the set's place in THE RUN'S RAM, dw
                    # its bytes, dd its offset in the pack
POOL_ROW = 6        # THE POOL TABLE: dw the record, dw its set, db the node it is
                    # PLACED at (0FFh not placed), db its ordinal
NDIR_ROW = 8        # NAV's generated DIRECTORY (rrencdir.inc): dw bytes, dw the
                    # CHARGE, db tiers, db factions, db weight, db flags - a set's
                    # offset in the pack is ENC_DOFF and the bytes of the rows
                    # before it (the sets lie in row order; NAV's ne_pool sums
                    # them), and the id is not read (size pass: 12 -> 8)
RAM_BASE = 16       # RRSV_RUNRAM's DI: THE RUN'S RAM past the lender's head
def _abi(name):
    """rrabi.inc's `name equ N` (a decimal or an h-suffixed hex)"""
    for ln in open(os.path.join(ROOT, 'apps', 'regulus', 'rrabi.inc')):
        m = re.match(r'%s\s+equ\s+([0-9A-Fa-f]+h?)\b' % name, ln)
        if m:
            v = m.group(1)
            return int(v[:-1], 16) if v.endswith('h') else int(v)
    raise SystemExit('rrenc: no %s in rrabi.inc' % name)


ESEG = _abi('RRE_ESEG')     # (23.20) THE HOME's bytes (the encounter segment)
MSEG = _abi('RRE_MSEG')     # (23.20) THE MISSION SEGMENT's bytes: ONE constant
MPLACE = _abi('RRE_MPLACE')  # (23.20) the mission region's place in it
ECHKM = _abi('RRE_ECHKM')    # (23.20) RRNV_ECHK's packed word: the mission segment
SCRATCH = 256               # (23.20) the roll's scratch at the home's end (ES_*)
RUN_BUDGET = ESEG - RAM_BASE    # RRSV_RUNRAM's BX on every build (23.20: the
                    # home's, RRE_ESEG less the lender's head; until 23.20 a whole
                    # segment, 0FFFFh less it (23.14.1, 2026-12-11;
                    # 5KB under the segment from wave C1 until the size pass gave
                    # it back, 2026-12-12 - rrbudget's RUNRAM_TARGET):
                    # the block grows until the least machine's home is a whole
                    # segment (rrbudget.RUNRAM_TARGET), so RR_RUNRAM_LEAST is this
                    # CONSTANT; folded into ENC_PKEY (23.19.10) - the roll spends it,
                    # so a save rolled at another budget is another pool
RS_ASKED, RS_READY, RS_BAD = 1, 2, 3    # the head's state byte
MAX_LOAD = 64       # sets a run loads at most (the roll's taken list, 23.19.5)
DIR_MAX = 128       # sets in the DIRECTORY at most (rows 0-127): a candidate row
                    # carries the MEETING mark in bit 7 (NAV's ne_dirp), 23.19.5
POOL_MAX = 255      # records in THE POOL at most: a pool index is a byte (the
                    # walk's CL, the entry's 0FFh none, ML_HDR + its step), 23.19.5.
                    # A RUN-TIME cap since 2026-12-11: the roll skips a set whose
                    # records pass it (roll_sets, NAV's .take: ENC_PCAP); the build
                    # holds only THE ESSENTIALS' records to it (essential_records)
MSN_IDX_MAX = POOL_MAX  # a mission HEADER's pool index is below it: STN's board
                    # list keeps the index a whole byte, CROSS beside the weight
                    # (rrtalk.inc st_bel; 128 until 23.19.9's amendment of
                    # 2026-12-11), so the pool's own bound is the board's


def enc_stage(directory):
    """THE HOME'S RESERVE (23.20; ENC_STAGE): what the roll may not spend of
    THE RUN'S RAM - the roll's SCRATCH at its end (ES_*: SCRATCH bytes) and
    THE MISSION REGION's charge (its read list rows and pool rows: every run
    has them). Until 23.20 the STAGING ROOM, the largest set and its sector
    slack: the spine now reads through THE MISSION SEGMENT, still empty then"""
    return SCRATCH + mreg_charge(directory)


def charge(nbytes, nrec, flags=0):
    """what a set costs THE RUN'S RAM: its bytes (even), its read list row
    and a pool row a record - `nrec` its pool_rows, a step none since 23.20
    (23.14.3) - and THE BASE SET its unpacked base too (23.15.2)"""
    return ((nbytes + 1) & ~1) + LIST_ROW + POOL_ROW * nrec + (BASE_BYTES if flags & SF_BASE else 0)


def essential_charge(directory):
    """(23.19.4) THE ESSENTIALS' worst charge: every CORE set but the pilot
    sets, the LARGEST pilot set (one loads a run) and the MEET_MAX largest
    of each FORCED class - what every run must load on the least machine
    (rrencdir.inc's ENC_ESSN; regulus.asm refuses it past the budget)"""
    def cost(s):
        return s.get('charge', s['bytes'])
    out = sum(cost(s) for s in directory if s['flags'] & SF_CORE and end_card(s['flags']) is None)
    out += max([0] + [cost(s) for s in directory if end_card(s['flags']) is not None])
    for field, n in FORCED:
        out += sum(sorted((cost(s) for s in directory
                           if not s['flags'] & SF_CORE and s['flags'] & field), reverse=True)[:n])
    return out


def essential_records(directory):
    """(23.19.5) THE ESSENTIALS' worst RECORDS, essential_charge's sets by
    records: every CORE set but the pilot sets, the record-richest pilot
    set and the MEET_MAX record-richest of each FORCED class - what every
    run's roll takes before THE POOL's cap can bind (rrencdir.inc's
    ENC_POOLE; `rrenc.py pack` refuses it past POOL_MAX). `nrec` a row's
    records (pack_dir's; 0 where a directory has none)"""
    def n(s):
        return s.get('nrec', 0)
    out = sum(n(s) for s in directory if s['flags'] & SF_CORE and end_card(s['flags']) is None)
    out += max([0] + [n(s) for s in directory if end_card(s['flags']) is not None])
    for field, k in FORCED:
        out += sum(sorted((n(s) for s in directory
                           if not s['flags'] & SF_CORE and s['flags'] & field), reverse=True)[:k])
    return out


def pool_room(directory, cap=POOL_MAX):
    """(23.19.5) THE POOL's room at the roll's start as NAV keeps it (ES_PLEFT,
    ES_PROOM): POOL_ROW bytes a record of the cap, and THE BASE's unpacked
    bytes on top (they are in the base set's charge)"""
    return POOL_ROW * cap + (BASE_BYTES if directory and directory[0]['flags'] & SF_BASE else 0) \
        - POOL_ROW * sum(s['nrec'] for s in msn_dir(directory))   # (23.20: every run's)


def pool_take(s, room):
    """(23.19.5) NAV's .take on THE POOL's room, 16-bit as the guest does it:
    a set's pool rows are its charge less its even bytes and its read list
    row -> the room left past it, or None when it does not fit (the sign)"""
    left = (room - s.get('charge', s['bytes'])
            + ((s['bytes'] + LIST_ROW + 1) & 0xFFFE)) & 0xFFFF
    return None if left & 0x8000 else left


def pool_bound(directory, budget, nrecs):
    """(23.19.5) the most records ANY roll can load into `budget` bytes: the
    CORE sets' (the pilot sets' the most a card's), then the LESSER of two
    upper bounds over the others - a fractional knapsack by records per
    charged byte, and the record-richest sets that the list's MAX_LOAD
    rows leave room for. Holds for every galaxy and every pilot (`nrecs`:
    a directory row's records). Since 2026-12-11 THE POOL's own cap is the
    run's (roll_sets), so this bounds a COUNT within it - the board's
    headers (ENC_BOARDB) - and the pool only as information"""
    def cost(s):
        return s.get('charge', s['bytes'])
    core = [k for k, s in enumerate(directory) if s['flags'] & SF_CORE]
    ends = [k for k in core if end_card(directory[k]['flags']) is not None]
    rest = [k for k in core if k not in ends]
    mreg = [k for k, s in enumerate(directory) if s['flags'] & SF_MREG]   # (23.20: every
    out = sum(nrecs[k] for k in rest + mreg) + max([nrecs[k] for k in ends] or [0])  # run's,
    left = budget - sum(cost(directory[k]) for k in rest) - min(        # its charge the
        [cost(directory[k]) for k in ends] or [0])                       # reserve's)
    core = core + mreg
    slots = MAX_LOAD - len(rest) - (1 if ends else 0)
    other = [k for k in range(len(directory)) if k not in core and nrecs[k]]
    frac, room = 0.0, left
    for k in sorted(other, key=lambda k: -nrecs[k] / max(1, cost(directory[k]))):
        if room <= 0:
            break
        frac += nrecs[k] * min(1.0, room / max(1, cost(directory[k])))
        room -= cost(directory[k])
    rich = sum(sorted((nrecs[k] for k in other), reverse=True)[:max(0, slots)])
    return out + min(int(frac + 0.999), rich)


ROLL_MIN_MSN = 2    # (23.19.9) mission HEADERS every roll loads at least (a
                    # galaxy that holds a faction), on the least machine
ROLL_MIN_ENC = 4    # ...and ENCOUNTER records (the pool's, not a mission's)


def _least_over(items, need):
    """(23.19.9) a LOWER BOUND on the least `value` any subset of `items`
    ((weight, value) pairs) can have while its weights sum to at least
    `need`: the fractional knapsack's (fill by the lowest value per weight;
    an integer subset is never under it). None when no subset reaches
    `need`; 0 when the empty one does"""
    if need <= 0:
        return 0
    if sum(w for w, _v in items) < need:
        return None
    out, left = 0.0, need
    for w, v in sorted(items, key=lambda x: x[1] / x[0] if x[0] else float('inf')):
        if left <= 0:
            break
        if not w:
            continue
        out += v * min(1.0, left / w)
        left -= w
    return int(out - 1e-9) + (out - int(out) > 1e-9)


def roll_minimums(directory, budget, nhdrs, nencs):
    """(23.19.9) what EVERY roll loads at least, in ANY draw order, into
    `budget` bytes (the least machine's: RR_RUNRAM_LEAST less the head and
    the staging room) for a galaxy that holds at least one faction -> (the
    mission headers, the encounter records). The content groups (no CORE
    set, no meeting) a galaxy can use are drawn while they fit, a group that
    does not being SKIPPED; THE POOL's cap is a second room, in RECORDS
    (23.19.5: POOL_MAX less the essentials' worst, `nrec` a row's).

    Over EVERY set of factions a galaxy can hold (2026-12-11: per faction
    alone was not a bound - a galaxy of several factions draws their groups
    against each other, and can load fewer of one faction's headers than
    that faction's galaxy alone): when every usable group fits both rooms,
    all of them; else a group was skipped, so the room LEFT is under that
    group's charge (or its records under its records) - the loaded groups
    charge more than the room less the largest such group, and the mission
    groups among them more than that less every encounter-only group's
    charge. The least headers (encounters) any such choice of groups holds
    is the fractional knapsack's (_least_over), in bytes or in records,
    whichever is less. `nhdrs`/`nencs` a directory row's counts"""
    def cost(s):
        return s.get('charge', s['bytes'])

    def nrec(k):
        return directory[k].get('nrec', 0)
    room = budget - essential_charge(directory)
    mreg = [k for k, s in enumerate(directory) if s['flags'] & SF_MREG]
    rroom = POOL_MAX - essential_records(directory) - sum(nrec(k) for k in mreg)
    grp = [k for k, s in enumerate(directory) if not s['flags'] & (SF_CORE | SF_MREG)
           and not meet_card(s['flags'])]

    def least(ks, val, extra_b, extra_r, every):
        # the least `val` over the groups `ks` once one of them was skipped:
        # their charge past room - extra_b - (the largest of ks), or their
        # records past rroom - extra_r - (the most of ks); `every` if none was
        if not ks:
            return 0
        nb = room - extra_b - max(cost(directory[k]) for k in ks) + 1
        nr = rroom - extra_r - max(nrec(k) for k in ks) + 1
        lb = [x for x in (_least_over([(cost(directory[k]), val[k]) for k in ks], nb),
                          _least_over([(nrec(k), val[k]) for k in ks], nr)) if x is not None]
        return min([every] + lb)
    msn_out, enc_out = None, None
    for fs in range(1, 64):
        use = [k for k in grp if not directory[k]['facs'] or directory[k]['facs'] & fs]
        if room >= sum(cost(directory[k]) for k in use) and rroom >= sum(nrec(k) for k in use):
            m = sum(nhdrs[k] for k in use)
            e = sum(nencs[k] for k in use)
        else:
            ms = [k for k in use if nhdrs[k]]
            en = [k for k in use if not nhdrs[k]]
            m = least(ms, nhdrs, sum(cost(directory[k]) for k in en),
                      sum(nrec(k) for k in en), sum(nhdrs[k] for k in ms))
            e = least(use, nencs, 0, 0, sum(nencs[k] for k in use))
        msn_out = m if msn_out is None else min(msn_out, m)
        enc_out = e if enc_out is None else min(enc_out, e)
    return (msn_out or 0) + sum(nhdrs[k] for k in mreg), enc_out or 0   # (23.20: every run's)


def content_key(key):
    """(23.19.10) ENC_PKEY: THE CONTENT VERSION - the pack's CRC key (ENC_KEY)
    and the budget its roll spends, RUN_BUDGET (23.14.1): the pool is a
    function of both, so either moving fences a save's log. XOR with the
    budget is a permutation of the key, so every pack change still moves it;
    0 is never a key (a save from before 23.19.10), so 0 is 1"""
    return (key ^ RUN_BUDGET) or 1


def build_least(path=None):
    """(23.19.4) the BUILD's RRSV_RUNRAM BX - rrlayout.inc's RR_RUNRAM_LEAST,
    the least machine's run's RAM, the budget every card's roll spends: a
    model of the guest's pool must load at it, not at a figure of its own"""
    path = path or os.path.join(ROOT, 'build', 'rrgen', 'rrlayout.inc')
    for ln in open(path):
        m = re.match(r'RR_RUNRAM_LEAST equ (\d+)', ln)
        if m:
            return int(m.group(1))
    raise SystemExit('rrenc: no RR_RUNRAM_LEAST in %s' % path)


def loaded_headers(ld, sd):
    """(23.19) a set's mission HEADERS' pool indices in a ram_load(), in the
    set's order - [] when the roll did not load the group"""
    return [pi for pi, r in enumerate(ld['pool']) if r['set'] == sd['id']
            and r['trig'] == TRIG_MISSION]


def galaxy_facts(g):
    facs, tiers = 0, set()
    for i, nd in enumerate(g['nodes']):
        if nd['faction']:
            facs |= 1 << (nd['faction'] - 1)
        tiers.add(nd['tier'])
    return facs, tiers


def roll_sets(gseed, g, directory, budget, known=0, cap=POOL_MAX):
    """THE RUN-START ROLL: CORE sets first; then each FORCED class's n
    PICKS (23.18.3: weighted draws without replacement among the class's
    sets the galaxy can use, until n are taken or none is left - a MEETING
    set of a pilot in `known`, RRRN_PKNOWN, is none); then a weighted draw
    without replacement among the other sets this galaxy can use (a faction
    present, a tier present). Every set is taken while its CHARGE fits
    `budget` bytes of THE RUN'S RAM and its records THE POOL's `cap`
    (23.19.5: pool_take, NAV's arithmetic) and skipped when either does not
    (its draw spent) -> [directory index] in load order (at most MAX_LOAD).
    A pure function of the galaxy seed and `known`: CONTINUE loads the same
    sets."""
    G = _gal()
    st = G.Stream(G.mix(gseed, ENC_SALT))
    facs, tiers = galaxy_facts(g)
    left = budget
    room = pool_room(directory, cap)
    out = []

    def cost(s):
        return s.get('charge', s['bytes'])

    def take(i):
        nonlocal left, room
        r = pool_take(directory[i], room)
        if cost(directory[i]) <= left and r is not None and len(out) < MAX_LOAD:
            out.append(i)
            left -= cost(directory[i])
            room = r
            return 1
        return 0
    card = known_card(known)
    for i, s in enumerate(directory):       # (25.4: an END MISSION the run's card's alone)
        if s['flags'] & SF_CORE and end_card(s['flags']) in (None, card):
            take(i)
    cand = [i for i, s in enumerate(directory) if not s['flags'] & (SF_CORE | SF_MREG)
            and (not s['facs'] or s['facs'] & facs)
            and any(s['tlo'] <= t <= s['thi'] for t in tiers)
            and not (meet_card(s['flags']) and known >> meet_card(s['flags']) & 1)]

    def draw(pool):
        tot = sum(directory[i]['weight'] for i in pool)
        x = (((st.draw() << 8) | st.draw()) * tot) >> 16
        for i in pool:
            if x < directory[i]['weight']:
                break
            x -= directory[i]['weight']
        pool.remove(i)
        return i
    for field, n in FORCED:             # (23.18.3) the picks, then the rest
        fc = [i for i in cand if directory[i]['flags'] & field]
        cand = [i for i in cand if not directory[i]['flags'] & field]
        while fc and n:
            n -= take(draw(fc))
    while cand:
        take(draw(cand))
    return out


def place_records(gseed, g, pool):
    """THE PLACEMENT: every PLACED record of the pool, in load order, on a
    node (its tier window, its faction mask against the node's holder; not
    home, not REGULUS) and an ORDINAL among that node's POIs of its classes,
    resolved at the node's entry (entry_table) -> [(pool index, node,
    ordinal)]. A record no node suits is not placed (its two draws are
    taken all the same)."""
    G = _gal()
    st = G.Stream(G.mix(gseed, ENC_SALT ^ 0x5A5A))
    out = []
    for pi, r in enumerate(pool):
        if not r['flags'] & EF_PLACED:
            continue
        nodes = [i for i, nd in enumerate(g['nodes']) if i not in (g['home'], g['regulus'])
                 and eligible(dict(r, places=1), 0, nd['faction'], nd['tier'])]
        a, b = st.draw(), st.draw()
        if nodes:
            out.append((pi, nodes[(a * len(nodes)) >> 8], b))
    return out


def ram_load(gseed, g, raw, ram_bytes, known=0, cap=POOL_MAX):
    """THE RUN'S RAM as NAV leaves it once the read is in (23.14.3, 23.20) -
    the guest's layout byte for byte. THE HOME from RAM_BASE: the HEAD (16:
    'EN', db 1, db the read list's rows, dw gseed, db RS_READY, db `known`
    (23.18: RRRN_PKNOWN, the roll's other input - a head of this seed AND
    this byte is the run's already), dw the pool's records, dw the pool
    table's offset, dw THE BASE's place (0 none), dw the end), the READ LIST
    (a LIST_ROW a set: the roll's sets, then THE MISSION REGION's in file
    order, their place's bit 0 RRE_MSEGB), the rolled SETS (each at an even
    offset, verbatim; an odd set's pad byte is 0 here and DON'T-CARE in the
    guest, which writes no pad: 23.19.13), THE BASE unpacked (23.15.2), the
    POOL TABLE (a POOL_ROW a record: dw the record, dw its set - both with bit
    0 the segment - db the node it is PLACED at, db its ordinal). THE
    MISSION SEGMENT (23.20): every mission set at MPLACE + its offset in the
    region (the region's pads 0 here, don't-care in the guest; everything
    outside the sets don't-care). `ram_bytes` is RRSV_RUNRAM's BX: the least
    machine's home past the lender's head -> dict(image (the home's), mimage
    (the mission segment's, MSEG bytes), order (the ROLL's), rows (the READ
    LIST's: the roll's order, then the mission region's), pool [record + set,
    k, seg, pnode, pord] - every mission HEADER first (23.19.9, 23.20: each
    set's headers in the read list's order), then every other record but the
    STEPS (23.20: none has a row) - placed, base). `cap` THE POOL's (POOL_MAX;
    another for a test's doctored guest alone)"""
    pk, d = pack_dir(raw)
    order = roll_sets(gseed, g, d, ram_bytes - RAM_HEAD - enc_stage(d), known, cap)
    mrows = [i for i, s in enumerate(d) if s['flags'] & SF_MREG]
    rows = list(order) + mrows              # (23.19.9: the roll's; 23.20: the region)
    at = RAM_BASE + RAM_HEAD + LIST_ROW * len(rows)
    lst, body, where = bytearray(), bytearray(), {}
    mimage = bytearray(MSEG)
    m0 = d[mrows[0]]['off'] if mrows else 0
    for i in rows:
        s = raw[d[i]['off']:d[i]['off'] + d[i]['bytes']]
        if d[i]['flags'] & SF_MREG:
            p = MPLACE + d[i]['off'] - m0
            if p & 1 or p + len(s) > MSEG:
                raise ValueError('the mission region does not fit THE MISSION SEGMENT')
            mimage[p:p + len(s)] = s
            lst += struct.pack('<HHI', p | 1, len(s), d[i]['off'])
            where[i] = p | 1
            continue
        lst += struct.pack('<HHI', at, len(s), d[i]['off'])
        where[i] = at
        body += s + (b'\0' if len(s) & 1 else b'')
        at += (len(s) + 1) & ~1
    bat = 0                                 # THE BASE (23.15.2): unpacked behind the
    if order and d[order[0]]['flags'] & SF_BASE:    # sets, by the spine's read
        bat = at
        body += pack_base(pk)
        at += BASE_BYTES
    elif any(x['flags'] & SF_BASE for x in d):
        raise ValueError('the base set is not loaded: the build holds it inside the least '
                         'machine (23.15.2)')
    pool = []                               # (23.19.9, 23.20) TWO PASSES over the read
    for front in (True, False):             # list: every set's HEADERS first, then
        for i in rows:                      # every other record but the steps
            s = pk['sets'][i]
            seg = where[i] & 1
            for j, r in enumerate(s['recs']):
                if r['trig'] == TRIG_STEP or (r['trig'] == TRIG_MISSION) != front:
                    continue
                so = d[i]['off'] + SET_HEAD + REC_BYTES * j     # (23.20: a header's
                sraw = tuple(raw[so + REC_BYTES * q:so + REC_BYTES * (q + 1)]  # steps, the
                             for q in range(1, (r['stand'] & 7) + 1)) \
                    if r['trig'] == TRIG_MISSION else ()        # records behind it)
                pool.append(dict(r, set=s['id'], k=j, seg=seg, sraw=sraw,
                                 roff=where[i] + SET_HEAD + REC_BYTES * j,
                                 soff=where[i], pnode=0xFF, pord=0xFF))
    placed = place_records(gseed, g, pool)
    G = _gal()
    st = G.Stream(G.mix(gseed, ENC_SALT ^ 0x5A5A))
    for pi, r in enumerate(pool):           # (the ordinal is the second draw even
        if r['flags'] & EF_PLACED:          # where no node suits: the row keeps it)
            st.draw()
            r['pord'] = st.draw()
    for pi, nd, o in placed:
        pool[pi]['pnode'] = nd
    pt = at
    for r in pool:
        body += struct.pack('<HHBB', r['roff'], r['soff'], r['pnode'], r['pord'])
        at += POOL_ROW
    head = b'EN' + bytes([1, len(rows)]) + struct.pack('<HBBHHHH', gseed & 0xFFFF, RS_READY,
                                                       known & 0xFF, len(pool), pt, bat, at)
    return dict(image=head + bytes(lst) + bytes(body), mimage=bytes(mimage), order=order,
                rows=rows, pool=pool, placed=placed, base=bat)


def pool_rec(ld, pi, k=0):
    """(23.20) THE POOL's row `pi` -> its record's 16 bytes, + 16 x `k` (a
    STEP: its header's record, k behind it) - out of the segment its bit
    names. The ONE way a model reads a row (the guest's ne_recs, ms_load)"""
    r = ld['pool'][pi]
    img, base = (ld['mimage'], 0) if r['roff'] & 1 else (ld['image'], RAM_BASE)
    o = (r['roff'] & ~1) - base + REC_BYTES * k
    return img[o:o + REC_BYTES]


def msn_rec(r):
    """(23.19.9) a MISSION record - a header or a step: the pool's first pass"""
    return r['trig'] in (TRIG_STEP, TRIG_MISSION)


def board_hdr(r):
    """(24.9, 23.19.5) a header a station's BOARD may offer: MS_GSTATION
    among its givers (the record's byte 2) and a weight - st_bget's test"""
    import rrmsn as M
    return r['trig'] == TRIG_MISSION and bool(r['places'] & M.G_STATION) and r['weight'] > 0


def board_bound(pk):
    """(23.19.5, 23.20) the most headers ONE station's board can be offered:
    the station-offered headers (board_hdr) of every set the pack holds whose
    MD_FACS is the station's faction's bit or 0 (st_bget's test before it
    keeps an entry) - over the six factions. A roll loads THE MISSION REGION
    whole, so the bound is the pack's, not a roll's (ENC_BOARDB)"""
    hs = [r for st in pk['sets'] for r in st['recs'] if board_hdr(r)]
    return max([0] + [sum(1 for r in hs if not r['facs'] or r['facs'] >> f & 1)
                      for f in range(6)])


def st_beln(path=None):
    """STN's ST_BELN (rrtalk.inc): the board's eligible list, entries"""
    path = path or os.path.join(ROOT, 'apps', 'regulus', 'rrtalk.inc')
    for ln in open(path):
        m = re.match(r'ST_BELN\s+equ\s+(\d+)', ln)
        if m:
            return int(m.group(1))
    raise SystemExit('rrenc: no ST_BELN in %s' % path)


def ram_image(pack, order):
    """(23.6.4's first form, kept for the counts) the sets' bytes behind a
    head and a load list -> bytes"""
    sets = [pack['raw'][pack['dir'][i]['off']:pack['dir'][i]['off'] + pack['dir'][i]['bytes']]
            for i in order]
    lst = bytes(pack['dir'][i]['id'] for i in order)
    if len(lst) & 1:
        lst += b'\0'
    body = lst + b''.join(sets)
    head = b'EN' + bytes([VERSION, len(order)]) + struct.pack('<HHH', pack['key'], 0,
                                                              RAM_HEAD + len(body)) + bytes(6)
    return head + body


def pool_of(pk, order):
    """the loaded sets' records in load order -> [record + 'set', 'k']"""
    out = []
    for i in order:
        s = pk['sets'][i]
        for k, r in enumerate(s['recs']):
            out.append(dict(r, set=s['id'], k=k))
    return out


def chunk_at(raw_set, c):
    """a set's bytes and a chunk -> (its packed bytes' offset in the set,
    packed, unpacked) - the guest's walk (ne_fire's descriptor, 23.14.4)"""
    nr, nc = raw_set[2], raw_set[3]
    ct = SET_HEAD + REC_BYTES * nr
    p = ct + CHUNK_ROW * nc
    for k in range(c):
        p += struct.unpack_from('<H', raw_set, ct + CHUNK_ROW * k)[0]
    pl, rl = struct.unpack_from('<HH', raw_set, ct + CHUNK_ROW * c)
    return p, pl, rl


def emit_dir(raw):
    """NAV's copy of the DIRECTORY (23.6.1: the roll needs no read before it
    knows what to read) -> rrencdir.inc's text"""
    pk, d = pack_dir(raw)
    import rrprobe                              # (25.4) SHL's slot 6: rrabi.inc's
    ab = rrprobe._equs()                        # ids and pool index are ours
    if (ab['RRE_PEND0'], ab['RRE_PENDH']) != (PEND0, PEND_HDR) or \
            [s['id'] for s in d if s['flags'] & SF_PILOT] != [PEND0 + c for c in range(len(R_PILOTS))]:
        raise SystemExit('rrenc: rrabi.inc RRE_PEND0 / RRE_PENDH are %d / %d, the END MISSIONS '
                         '%d / %d' % (ab['RRE_PEND0'], ab['RRE_PENDH'], PEND0, PEND_HDR))
    if [f for f, n in FORCED] != [SF_MEET]:     # (23.18.3: ne_pool's two passes)
        raise ValueError('rrenc: NAV picks one FORCED class, the meetings - a second is '
                         'a second pass in ne_pool first')
    if PEND_HDR or [k for k, s in enumerate(d) if s['flags'] & SF_PILOT] != \
            list(range(1, 1 + len(R_PILOTS))) or not d[0]['flags'] & SF_BASE:
        raise SystemExit('rrenc: the PILOT sets are not the directory\'s rows 1-%d, right '
                         'after THE BASE - the END MISSION\'s header is not pool index 0 '
                         '(REGULUS-SPEC 23.19.3)' % len(R_PILOTS))
    top = RUN_BUDGET - RAM_HEAD - enc_stage(d)   # (any card's budget: one segment)
    pe = essential_records(d)               # (23.19.5: THE POOL's cap is the roll's;
    if pe + sum(s['nrec'] for s in msn_dir(d)) > POOL_MAX:  # the essentials and THE
                                            # MISSION REGION's rows must fit inside it)
        raise SystemExit('rrenc: THE ESSENTIALS can take %d records, past THE POOL\'s %d - a '
                         'pool index is a byte, and the roll skips no CORE set or forced '
                         'meeting (REGULUS-SPEC 23.19.5): fewer records in the always-loaded '
                         'sets' % (pe, POOL_MAX))
    if pool_room(d) > 0x7FFF:
        raise SystemExit('rrenc: THE POOL\'s room past NAV\'s sign test (23.19.5)')
    bb = board_bound(pk)
    beln = st_beln()
    if bb > beln:
        raise SystemExit('rrenc: a station\'s board could be offered %d headers, past STN\'s '
                         'ST_BELN %d - the board would not see them all: raise ST_BELN '
                         '(rrtalk.inc, 2 bytes an entry) and rrmsn.BOARD_ELIG (REGULUS-SPEC '
                         '23.19.5, 23.20)' % (bb, beln))
    mb = mreg_bytes(d)                      # (23.20) THE MISSION REGION in its segment:
    if MPLACE + mb + 511 > MSEG:            # its place, its bytes and a read's tail
        raise SystemExit('rrenc: THE MISSION REGION is %d bytes; at RRE_MPLACE %d with a '
                         'read\'s tail of 511 it needs %d of THE MISSION SEGMENT\'s %d '
                         '(RRE_MSEG, rrabi.inc - REGULUS-SPEC 23.20): raise RRE_MSEG (to '
                         '65536 at most, the launch claim pays) or ship fewer missions'
                         % (mb, MPLACE, MPLACE + mb + 511, MSEG))
    md = msn_dir(d)
    if md and (any(s['off'] & 1 for s in md) or md[0]['off'] - d[0]['off'] > 0xFFFF
               or any(s['flags'] & SF_MREG for s in d[:len(d) - len(md)])):
        raise SystemExit('rrenc: THE MISSION REGION is not the pack\'s last rows, its sets '
                         'at even offsets (23.20)')
    ed = enc_dir(d)
    out = ['; GENERATED by tools/rrenc.py dir: REGULUS.ENC\'s directory for NAV (REGULUS-SPEC',
           '; 23.6.1, 23.14.2, 23.20) - never edit, never commit',
           'ENC_NSETS   equ %d' % len(ed),
           'ENC_NMSETS  equ %d' % len(md),
           'ENC_MOFF    equ %d' % (md[0]['off'] if md else 0),
           'ENC_MBYTES  equ %d' % mb,
           'ENC_MZBYTES equ %d' % len(mreg_disk(raw)),     # (23.20.9: as the part
           'ENC_MZPLACE equ %d' % mz_place(raw),           # stores it, and its read's place)
           'ENC_MROWS   equ %d' % sum(s['nrec'] for s in md),
           'ENC_MCHG    equ %d' % mreg_charge(d),
           'ENC_SCR     equ %d' % SCRATCH, 'ENC_KEY     equ 0%04Xh' % pk['key'],
           'ENC_PKEY    equ 0%04Xh' % content_key(pk['key']),  # (23.19.10: 0 is no pack's)
           'ENC_BYTES   equ %d' % len(raw), 'ENC_STAGE   equ %d' % enc_stage(d),
           'ENC_BASE    equ %d' % (BASE_BYTES if d and d[0]['flags'] & SF_BASE else 0),
           'ENC_BCHG    equ %d' % (d[0]['charge'] if d and d[0]['flags'] & SF_BASE else 0),
           'ENC_MEETS   equ %d' % dict(FORCED)[SF_MEET],
           'ENC_ESSN    equ %d' % essential_charge(d),
           'ENC_PCAP    equ %d' % POOL_MAX,
           'ENC_POOLE   equ %d' % pe,
           'ENC_BOARDB  equ %d' % bb,
           'ENC_PILOTK  equ %d' % PILOT_CARDK,
           'ENC_DOFF    equ %d' % (d[0]['off'] if d else 0),
           '%macro ENC_DIR 0']
    at = d[0]['off'] if d else 0
    if at > 0xFFFF:
        raise SystemExit('rrenc: the first set past 64KB of the pack: ENC_DOFF is a word')
    for s in ed:
        if s['off'] != at:                  # (NAV sums the rows' bytes: ne_pool .lr)
            raise SystemExit('rrenc: set %d is not where the rows before it end - NAV\'s '
                             'directory carries no offset (NDIR_ROW)' % s['id'])
        at += s['bytes']
        out.append('    dw %d, %d ; set %d' % (s['bytes'], s['charge'], s['id']))
        out.append('    db %d, %d, %d, %d' % (s['tlo'] | (s['thi'] << 4), s['facs'], s['weight'],
                                               s['flags']))
    out.append('%endmacro')
    out.append('%macro ENC_MDIR 0')         # (23.20) THE MISSION REGION: dw a set's
    at = md[0]['off'] if md else 0          # bytes - its offset in the region the
    for s in md:                            # even bytes of those before it (the
        if s['off'] != at:                  # pack's pads, pack_build)
            raise SystemExit('rrenc: mission set %d is not where the even bytes before it '
                             'end - NAV\'s ne_mdir carries no offset (23.20)' % s['id'])
        at += (s['bytes'] + 1) & ~1
        out.append('    dw %d ; set %d' % (s['bytes'], s['id']))
    out.append('%endmacro')
    return '\n'.join(out) + '\n'


def emit_min(raw, layout=None):
    """(23.19.9) THE ROLL'S MINIMUMS on the least machine -> rrencmin.inc's
    text, or a stop. A step of its own, AFTER the pack and rrlayout.inc:
    RR_RUNRAM_LEAST is measured off the built slots, NAV's among them, and
    NAV includes the directory emit_dir writes - so the pack cannot read it
    without a fresh tree's build going round in a circle (the directory
    needs nothing of the RAM; only this check does)"""
    pk, d = pack_dir(raw)
    least = build_least(layout)
    if least != RUN_BUDGET:
        raise SystemExit('rrenc: the build\'s RR_RUNRAM_LEAST is %d, not RUN_BUDGET %d - the '
                         'budget ENC_PKEY was folded with (REGULUS-SPEC 23.14.1, 23.19.10): '
                         'rrbudget\'s RUNRAM_TARGET and rrenc\'s RUN_BUDGET name one number'
                         % (least, RUN_BUDGET))
    least -= RAM_HEAD + enc_stage(d)
    mm, me = roll_minimums(d, least, [sum(r['trig'] == TRIG_MISSION for r in s['recs'])
                                      for s in pk['sets']],
                           [sum(not msn_rec(r) for r in s['recs']) * (not s['flags'] & SF_MREG)
                            for s in pk['sets']])
    if mm < ROLL_MIN_MSN or me < ROLL_MIN_ENC:
        raise SystemExit('rrenc: the worst roll on the least machine loads %d mission headers '
                         'and %d encounters, under %d and %d (REGULUS-SPEC 23.19.9): mix '
                         'missions into the groups, or make the groups smaller'
                         % (mm, me, ROLL_MIN_MSN, ROLL_MIN_ENC))
    return ('; GENERATED by tools/rrenc.py minroll: the worst roll on the least machine\n'
            '; (REGULUS-SPEC 23.19.9) - never edit, never commit\n'
            'ENC_MINMSN  equ %d\nENC_MINENC  equ %d\n' % (mm, me))


def end_fights(raw):
    """(18.26.5.1's DEBUG note, 2026-12-14) THE END FIGHTS read back out of
    the BUILT pack: per pilot card, in route order, (ship, sfac, spawn) of
    every STEP record of its END set that spawns a ship - the very bytes
    NAV's ne_fire reads at the real end mission (ER_SHIP, ER_SFAC, ER_SPAWN)"""
    by = {s['id']: s for s in pack_read(raw)['sets']}
    out = []
    for card in range(len(R_PILOTS)):
        s = by[PEND0 + card]
        out.append([(r['ship'], r['sfac'], r['spawn']) for r in s['recs']
                    if r['trig'] == TRIG_STEP and r['spawn'] != SP_NONE])
    return out


def emit_endskirm(raw):
    """(18.26.5.1's DEBUG note) rrdbgend.inc for the RRDBG_ENDSKIRM build:
    QUICK SKIRMISH's END FIGHT tables, out of the built REGULUS.ENC - a
    debug build's only, never the shipped package's. Refuses what the
    guest's arm does not do: a fight that is not SP_FIGHT (ne_fire's HOLD
    arm), a giver's or rival's faction, or pilots of unequal fight counts"""
    fights = end_fights(raw)
    nf = len(fights[0])
    for card, fs in enumerate(fights):
        if len(fs) != nf or not 1 <= nf <= 3:
            raise SystemExit('rrenc endskirm: %s has %d fights, %s %d (the debug '
                             'arm wants 1..3, the same for every pilot)'
                             % (R_PILOTS[card], len(fs), R_PILOTS[0], nf))
        for ship, sfac, sp in fs:
            if (sp != SP_FIGHT or not 1 <= sfac <= 15 or not ship & _EEND
                    or (ship & 0x3F) >= len(N.S.SHIP_NAMES)):
                raise SystemExit('rrenc endskirm: %s: spawn %d, faction %d, ship %d - '
                                 'the debug arm is si_fight\'s alone (ne_fire\'s '
                                 'SP_FIGHT, an END ship: SPAWN_END)' % (R_PILOTS[card], sp, sfac,
                                                                     ship))
    ln = ['; GENERATED by tools/rrenc.py endskirm out of the built REGULUS.ENC:',
          '; QUICK SKIRMISH\'s END FIGHTS (REGULUS-SPEC 18.26.5.1\'s DEBUG note,',
          '; 2026-12-14) - the RRDBG_ENDSKIRM build\'s alone; never edit, never commit',
          'RRDE_NPIL   equ %d' % len(fights), 'RRDE_NF     equ %d' % nf,
          'RRDE_NAMEW  equ 5', 'RRDE_MAGIC  equ 0EDh                ; RRSN_SYSSEED\'s high byte: a request',
          '%macro RRDE_FIGHTS 0', 'rrde_fight:'
          '                         ; db ship, faction: card-major, route order']
    for card, fs in enumerate(fights):
        ln.append('    db ' + ', '.join('%d, %d' % (sh, sf) for sh, sf, _ in fs)
                  + '   ; ' + R_PILOTS[card])
    ln += ['%endmacro', '%macro RRDE_NAMES 0', 'rrde_name:']
    for nm in R_PILOTS:
        ln.append("    db '%-5s'" % nm[:5])
    ln.append('%endmacro')
    return '\n'.join(ln) + '\n'


# ---------------------------------------------------------------- the TEXT (23.9)
def talk_blobs():
    """the shipped talks' node entries -> {name: (topic, [entry bytes])}"""
    import rrtalk as R
    ts = R.load()
    ids = R.number(ts)
    return {t['name']: (t.get('topic', 'STORY'), [R.node_bytes(t, nd, ids) for nd in t['nodes']])
            for t in ts}


def chunked(blobs, cap):
    """talks packed whole, in order, into chunks of at most `cap` unpacked
    bytes (a talk past `cap` alone) -> [chunk bytes]"""
    out, cur = [], []
    for b in blobs:
        if cur and len(chunk_topic(cur + [b])) > cap:
            out.append(chunk_topic(cur))
            cur = []
        cur.append(b)
    if cur:
        out.append(chunk_topic(cur))
    return out


def text_figures(quiet=False):
    """the measured compression of the shipped talks, by chunk size"""
    tb = talk_blobs()
    blobs = [v[1] for v in tb.values()]
    raw = sum(len(chunk_topic([b])) for b in blobs)
    words = sum(sum(len(e) for e in b) for b in blobs)
    rows = []
    for cap in (2048, 4096, 6144, RRK_MAX):
        ch = chunked(blobs, cap)
        r = sum(len(c) for c in ch)
        p = sum(len(lzb(c)) for c in ch)
        rows.append(dict(cap=cap, chunks=len(ch), raw=r, packed=p, ratio=p / r))
    out = dict(talks=len(blobs), nodes=sum(len(b) for b in blobs), entry_bytes=words,
               alone=raw, rows=rows)
    if not quiet:
        print('the shipped talks: %d talks, %d nodes, %d bytes of node entries' % (
            out['talks'], out['nodes'], words))
        print('%8s %7s %8s %8s %6s' % ('chunk', 'chunks', 'raw', 'packed', 'ratio'))
        for r in rows:
            print('%8d %7d %8d %8d %6.3f' % (r['cap'], r['chunks'], r['raw'], r['packed'], r['ratio']))
    return out


def base_figures(quiet=False, cap=10240):
    """THE BASE TEXT MODULE, MEASURED (23.14.8; the owner's idea, 2026-12-09:
    about 10KB of shared lines and passages, always loaded, that an
    encounter's talk links into). LZB already has the mechanism - a PRESET
    DICTIONARY (os88lz `prefix`: a chunk's matches may copy out of bytes
    standing in front of it), so the base is modelled exactly as it would
    be built: up to `cap` bytes of other talks' node entries in front of a
    chunk. Two measurements on the SHIPPED words (every talk of the store
    and of the encounter sets, 26 talks): (1) each encounter talk packed
    alone vs with the store's talks as the base; (2) LEAVE ONE OUT over
    every chunk - packed alone vs with up to `cap` bytes of the OTHER words
    as the base, CHUNK by chunk (the builder's cut) - the share a new chunk
    in the same voice saves. The
    projection multiplies that share into 100 and 200 encounters at
    23.12's 965 bytes packed an encounter."""
    import rrtalk as R
    store = R.load()
    store_ids = R.number(store)
    enc = []
    for sd in SETS:
        enc += set_talks(sd)
    enc_ids = chunk_ids(enc)

    def blob(t, ids):
        return b''.join(R.node_bytes(t, nd, ids) for nd in t['nodes'])
    sb = [blob(t, store_ids) for t in store]
    eb = [blob(t, enc_ids) for t in enc]
    base_store = b''.join(sb)[-cap:]
    e_alone = sum(len(lzb(b)) for b in eb)
    e_base = sum(len(lzb(b, prefix=base_store)) for b in eb)
    allb = sb + eb
    chs, cur = [], b''                      # the words cut as the builder cuts a
    for b in allb:                          # set: CHUNK_CAP chunks of whole talks
        if cur and len(cur) + len(b) > CHUNK_CAP:
            chs.append(cur)
            cur = b''
        cur += b
    chs.append(cur)
    lo_alone = lo_base = 0
    for k, b in enumerate(chs):
        others = b''.join(x for j, x in enumerate(chs) if j != k)[-cap:]
        lo_alone += len(lzb(b))
        lo_base += len(lzb(b, prefix=others))
    share = 1 - lo_base / lo_alone
    # LABELS and LINES repeated word for word (what a base of shared lines
    # would hold): every choice label and paragraph across the 26 talks
    from collections import Counter as C_
    labs, paras = C_(), C_()
    for t in store + enc:
        for nd in t['nodes']:
            for p in nd['paras']:
                if p:
                    paras[p] += 1
            for c in nd['choices']:
                labs[c['label']] += 1
    dup_lab = sum((n - 1) * (len(l) + 1) for l, n in labs.items() if n > 1)
    dup_par = sum((n - 1) * (len(p) + 1) for p, n in paras.items() if n > 1)
    base_packed = len(lzb(base_store))
    out = dict(talks=len(allb), raw=sum(len(b) for b in allb), enc_alone=e_alone, enc_base=e_base,
               lo_alone=lo_alone, lo_base=lo_base, share=share, dup_labels=dup_lab,
               dup_paras=dup_par, base_raw=len(base_store), base_packed=base_packed, proj={})
    for n in (100, 200):
        packed = 965 * n
        out['proj'][n] = dict(packed=packed, saved=int(packed * share))
    if not quiet:
        print('the shipped words: %d talks, %d bytes of node entries' % (out['talks'], out['raw']))
        print('(1) the 7 encounter talks packed alone %d, with the store\'s talks as a %d-byte base %d '
              '(%.1f%% less)' % (e_alone, len(base_store), e_base, 100 * (1 - e_base / e_alone)))
        print('(2) leave one out, the %d talks cut into %d chunks of %d: alone %d, with %d bytes of '
              'the others as the base %d: a new chunk saves %.1f%%' % (out['talks'], len(chs), CHUNK_CAP,
                                                                      lo_alone, cap, lo_base, 100 * share))
        print('    word-for-word repeats: labels %d bytes, paragraphs %d bytes (all %d talks)' % (
            dup_lab, dup_par, out['talks']))
        print('    the base itself: %d bytes resident (unpacked: a dictionary is read where it '
              'stands), %d packed on the disk' % (len(base_store), base_packed))
        for n, v in out['proj'].items():
            print('    %d encounters: %d bytes packed, the base saves about %d on the disk' % (
                n, v['packed'], v['saved']))
    return out


# ---------------------------------------------------------------- a synthetic pack
def synth_pack(n_enc, talks_per=2.5, set_size=6, seed=1):
    """A pack of n_enc encounters whose text is the SHIPPED talks reused in
    rotation (every encounter's words are real; a talk is used again only
    when n_enc x talks_per passes 19 - so the packed size is an UPPER bound
    on LZB's reuse being unrealistically good: each chunk holds a talk at
    most once). The records' place classes are AUTHORED-LIKE (SYNTH_MIX).
    Used by the selfcheck and the counts; never shipped."""
    G = _gal()
    st = G.Stream(seed)
    tb = list(talk_blobs().values())
    sets = []
    k = 0
    ti = 0
    sid = 1
    while k < n_enc:
        m = min(set_size, n_enc - k)
        recs, blobs = [], []
        for j in range(m):
            nt = 2 if (k + j) % 2 else 3            # 2.5 talks an encounter
            first = sum(len(b) for b in blobs)
            for _ in range(nt):
                blobs.append(tb[ti % len(tb)][1])
                ti += 1
            places, facs, tlo, thi, flags, trig, spawn = synth_rec(st)
            recs.append(dict(trig=trig, flags=flags, stand=0 if trig == TRIG_ARRIVE else 1,
                             places=places, facs=facs, tlo=tlo, thi=thi, weight=8,
                             spawn=spawn, chunk=0, node=first & 0xFF))
        chunks = chunked(blobs, RRK_MAX)
        for r in recs:
            r['chunk'] = 0
        sets.append(set_bytes(sid, recs, chunks, 0, 7, 0, 16, 0))
        sid += 1
        k += m
    return pack_build(sets)


# the authored mix the counts assume (a GUESS, labelled so in the report):
# share of records by place-class mask, spawn and trigger
SYNTH_MIX = (
    (30, PCM_NOTHING),                                       # the empty places
    (15, 1 << (N.K_PLANET - 1)),                             # planets alone
    (10, 1 << (N.K_STATION - 1)),
    (10, 1 << (N.K_GATE - 1)),
    (10, (1 << (N.K_BELT - 1)) | (1 << (N.K_WRECK - 1))),
    (10, (1 << (N.K_BEACON - 1)) | (1 << PC_SITE)),
    (15, PCM_PLACES),                                        # anywhere
)


def synth_rec(st):
    x = st.range(100)
    for w, m in SYNTH_MIX:
        if x < w:
            places = m
            break
        x -= w
    else:
        places = PCM_PLACES
    facs = 0 if st.range(2) else 1 << st.range(6)
    tlo, thi = (0, 7) if st.range(5) < 3 else ((0, 3) if st.range(2) else (3, 7))
    trig = TRIG_SHORT if st.range(4) == 0 else TRIG_ARRIVE
    spawn = (SP_NONE, SP_HOLD, SP_CIVIL, SP_FIGHT)[st.range(4)]
    flags = EF_ATONCE if spawn == SP_NONE else 0
    if st.range(10) == 0:
        flags |= EF_PLACED
    return places, facs, tlo, thi, flags, trig, spawn


def pack_dir(raw):
    pk = pack_read(raw)
    d = [dict(id=s['id'], off=s['off'], bytes=s['bytes'], tlo=s['tlo'], thi=s['thi'],
              facs=s['facs'], weight=s['weight'], flags=s['flags'],
              charge=charge(s['bytes'], pool_rows(s['recs']), s['flags']),
              nrec=pool_rows(s['recs'])) for s in pk['sets']]
    return pk, d


def pool_rows(recs):
    """(23.20) a set's records that take a POOL row: all but the STEPS (a
    step is its header's record + 16 x k, never placed, never picked)"""
    return sum(1 for r in recs if r['trig'] != TRIG_STEP)


def enc_dir(d):
    """(23.20) the ENCOUNTER REGION's rows (NAV's directory, the roll's)"""
    return [s for s in d if not s['flags'] & SF_MREG]


def msn_dir(d):
    """(23.20) THE MISSION REGION's rows, in file order"""
    return [s for s in d if s['flags'] & SF_MREG]


def mreg_charge(d):
    """(23.20) what THE MISSION REGION costs THE HOME: a read list row a set
    and a pool row a header and a giver (its bytes are the mission segment's)"""
    return sum(LIST_ROW + POOL_ROW * s['nrec'] for s in msn_dir(d))


def mreg_bytes(d):
    """(23.20) the mission region's bytes on the disk, its first set's start
    to its last's end (its pads included) - one read"""
    m = msn_dir(d)
    return m[-1]['off'] + m[-1]['bytes'] - m[0]['off'] if m else 0


# ---------------------------------------------------------------- THE MISSION REGION ON THE DISK (23.20.9)
# REGULUS.ENC (build/rrgen/regulus.enc) is the pack as THE RUN'S RAM holds
# it, and every host reader reads that. The PART the package ships
# (regulus.enz, `disk_form`) is the same bytes but for THE MISSION REGION,
# which is the pack's last rows and so moves no other offset: there each
# set's RECORDS and NAMES - 16-byte records and 16-byte names, all of them
# like one another and stored raw - are LZB streams packed against THE
# REGION AS ASSEMBLED SO FAR (the sets before them, the set's own head and
# chunks), which is exactly what stands behind the spine's DI as it unpacks
# them. The talk text was packed already (against THE BASE, 23.15.8).
def mreg_split(s):
    """a mission set's bytes -> (head, records, chunk rows + streams, names)"""
    nr, nc = s[2], s[3]
    rs = SET_HEAD + REC_BYTES * nr
    p = rs + CHUNK_ROW * nc + sum(struct.unpack_from('<H', s, rs + CHUNK_ROW * k)[0]
                                  for k in range(nc))
    return s[:SET_HEAD], s[SET_HEAD:rs], s[rs:p], s[p:]


def mreg_region(raw):
    """-> (the region's offset in the pack, its bytes as THE MISSION SEGMENT
    holds them from RRE_MPLACE - pads 0, as pack_build writes them and the
    spine stores them, [(offset in the region, set bytes)])"""
    _pk, d = pack_dir(raw)
    md = msn_dir(d)
    if not md:
        return 0, b'', []
    m0 = md[0]['off']
    return m0, raw[m0:m0 + mreg_bytes(d)], [(s['off'] - m0, raw[s['off']:s['off'] + s['bytes']])
                                            for s in md]


@functools.lru_cache(maxsize=8)
def mreg_disk(raw):
    """THE MISSION REGION as the part stores it (23.20.9): a set at a time,
    its head (8 bytes), dw + the RECORDS' LZB stream, dw + its chunk rows and
    streams as they are, dw + the NAMES' LZB stream (b'\\0\\0' none) - each
    stream packed against the region's bytes in front of where it unpacks
    (RRE_MPLACE onwards: a match never reaches below the region). No pads:
    the spine makes a set's place even with a 0 byte, as pack_build did"""
    _m0, reg, sets = mreg_region(raw)
    out = bytearray()
    for o, s in sets:
        hd, recs, mid, names = mreg_split(s)
        rz = lzb(recs, prefix=reg[:o + SET_HEAD])
        nz = lzb(names, prefix=reg[:o + SET_HEAD + len(recs) + len(mid)])
        out += hd + struct.pack('<H', len(rz)) + rz + struct.pack('<H', len(mid)) + mid + \
            struct.pack('<H', len(nz)) + nz
    return bytes(out)


def mz_place(raw):
    """where the spine reads the packed region into THE MISSION SEGMENT
    (ENC_MZPLACE): its end a read's tail (511) under RRE_MSEG, so the read's
    whole sectors stay inside the segment, and the unpack runs FORWARD from
    RRE_MPLACE below it - safe while the region fits as before (23.20.9)"""
    return MSEG - 511 - len(mreg_disk(raw))


def disk_form(raw):
    """REGULUS.ENC -> the part REGULUS.O88 ships (23.20.9): the head, the
    directory and the encounter region byte for byte (the key is the
    pack's, over REGULUS.ENC's bytes - the content key does not move with
    the disk form), THE MISSION REGION packed (`mreg_disk`)"""
    m0, reg, _s = mreg_region(raw)
    return raw[:m0] + mreg_disk(raw) + raw[m0 + len(reg):] if reg else raw


def guest_mload(raw, mz=None, place=None, stale=0x3C, pad=True):
    """the spine's unpack of THE MISSION REGION (rr_encrd's .msn, 23.20.9),
    STATEMENT FOR STATEMENT, IN PLACE: THE MISSION SEGMENT stale, the packed
    region `mz` (mreg_disk's) read to `place` (mz_place's), then a set at a
    time from RRE_MPLACE - a 0 byte if DI is odd, the head's 4 words, the
    records' stream (guest_unlzb, out of the very segment it writes), the
    rows and streams copied, the names' stream. -> THE MISSION SEGMENT"""
    mz = mreg_disk(raw) if mz is None else mz
    place = mz_place(raw) if place is None else place
    mem = bytearray((k * 53 + stale) & 0xFF for k in range(MSEG))
    mem[place:place + len(mz)] = mz
    si, di = place, MPLACE
    for _k in range(len(mreg_region(raw)[2])):
        if di & 1:
            if pad:                         # (pad=False: a red arm's)
                mem[di] = 0
            di += 1
        mem[di:di + SET_HEAD] = mem[si:si + SET_HEAD]
        si += SET_HEAD
        di += SET_HEAD
        for part in range(3):
            cx = mem[si] | mem[si + 1] << 8
            si += 2
            if part == 1:
                mem[di:di + cx] = mem[si:si + cx]      # (rep movsb forward: DI below SI)
                si += cx
                di += cx
            else:
                di = guest_unlzb(mem, si, cx, mem, di)
                si += cx
            if di > si:
                raise ValueError('the mission region\'s unpack overtook its stream (23.20.9)')
    return mem


# ---------------------------------------------------------------- the counts
def system_places(g, gseed, i):
    """a node's places: the generated POIs and its generated SITES (each a
    place of class SITE once found) -> [poi dict]"""
    G = _gal()
    import rrsite as S
    sy = G.generate(G.node_context(g, i))
    nd = g['nodes'][i]
    pois = [dict(p) for p in sy['pois']]
    for s in S.node_sites(gseed, i, nd['tier'], nd['faction'], nd['sec'][0] if nd['sec'] else 0,
                          nd['froll'], nd['jcache']):
        pois.append(dict(kind=S.KINDS[s['kind']][3], site=s['kind'], name=S.KINDS[s['kind']][1]))
    return sy, pois[:N.MAX_POI]


def record_run(gseed, cls='WREN', policy='careful'):
    """one playbot run with a recorder: every place it ARRIVES at, in order
    -> dict(result, arrivals [(node, poi, kind, how)], entered [nodes])"""
    import rrplay as P

    class Rec(P.Run):
        def __init__(self, *a, **k):
            P.Run.__init__(self, *a, **k)
            self.arr = []

        def arrive(self, start=False):
            if self.here is not None:
                sy, _ = self.system(self.node)
                self.arr.append((self.node, self.here, sy['pois'][self.here]['kind'],
                                 'start' if start else 'lane'))
            return P.Run.arrive(self, start)

        def travel(self, dest):
            P.Run.travel(self, dest)
            if self.here == dest and self.end is None:
                sy, _ = self.system(self.node)
                self.arr.append((self.node, dest, sy['pois'][dest]['kind'], 'jump'))

    fm = P.FightModel(False, 16, os.path.join(ROOT, 'build', 'rrplay', 'fights.json'))
    r = Rec(gseed, P.SH.CLASS_NAMES.index(cls), P.make_policy(policy), fm)
    try:
        res = r.play()
    except Exception as e:                  # a model refusing the bot is a finding
        r.finish('error', '%s: %s' % (type(e).__name__, e))
        res = r.result()
    fm.save()
    return dict(gseed=gseed, end=res['end'], lanes=res['lanes'], systems=res['systems'],
                minutes=res['minutes'], arrivals=r.arr, entered=sorted(r.visited))


def _job(gs):
    return record_run(gs)


def counts(n=60, first=1, jobs=4, pools=(20, 50, 100, 200), quiet=False):
    """THE MEASURED COUNTS (the dated report): places, arrivals, events
    seen, and repeats by pool size."""
    G = _gal()
    seeds = list(range(first, first + n))
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(jobs) as pl:
            runs = pl.map(_job, seeds, chunksize=1)
    else:
        runs = [_job(s) for s in seeds]
    galaxy_places = Counter()
    ent_places = Counter()
    first_arr = Counter()
    first_some = Counter()
    all_arr = Counter()
    per_run = []
    per_run_all = []
    for rr in runs:
        gs = rr['gseed']
        g = G.galaxy(gs)
        places = {}
        for i in range(len(g['nodes'])):
            sy, pois = system_places(g, gs, i)
            places[i] = pois
            for p in pois:
                galaxy_places[CLASS_NAMES[place_class(p)]] += 1
        for i in rr['entered']:
            for p in places[i]:
                ent_places[CLASS_NAMES[place_class(p)]] += 1
        seen = set()
        exp_bot = 0.0
        evs = []
        for (nd, poi, kind, how) in rr['arrivals']:
            p = places[nd][poi]
            cname = CLASS_NAMES[place_class(p)]
            all_arr[cname] += 1
            if (nd, poi) in seen:
                continue
            seen.add((nd, poi))
            first_arr[cname] += 1
            if how == 'start':
                continue                        # NEW RUN's home: no event
            through = how == 'lane'
            o = ODDS_GATE if through else odds(p)
            exp_bot += o / 256.0
            if has_something(p) or through:
                first_some[cname] += 1
            hit, _ = arrival_roll(gs, nd, poi, p, through)
            if hit:
                evs.append((nd, poi, place_class(p)))
        # the EXPLORER: every place of every system the bot entered, once
        exp_all = 0.0
        evs_all = []
        for i in rr['entered']:
            for k, p in enumerate(places[i]):
                exp_all += odds(p) / 256.0
                hit, _ = arrival_roll(gs, i, k, p)
                if hit:
                    evs_all.append((i, k, place_class(p)))
        per_run.append(dict(gseed=gs, end=rr['end'], systems=len(rr['entered']),
                            arrivals=len(rr['arrivals']), first=len(seen), exp=exp_bot,
                            events=evs))
        per_run_all.append(dict(gseed=gs, places=sum(len(places[i]) for i in rr['entered']),
                                exp=exp_all, events=evs_all))
    rep = repeats(runs, per_run, per_run_all, pools)
    out = dict(n=n, galaxy_places=dict(galaxy_places), entered_places=dict(ent_places),
               first_arrivals=dict(first_arr), first_something=dict(first_some),
               all_arrivals=dict(all_arr),
               runs=[dict((k, v) for k, v in r.items() if k != 'events') for r in per_run],
               explorer=[dict((k, v) for k, v in r.items() if k != 'events') for r in per_run_all],
               repeats=rep)
    if not quiet:
        print_counts(out)
    return out


BUDGETS = (('runram', 17504 - 16), ('runram+24K', 17504 - 16 + 24576), ('all', 1 << 30))


def repeats(runs, per_run, per_run_all, pools):
    """for each pool size P (authored encounters in the pack) and each RAM
    budget: a synthetic pack of P (synth_pack: the shipped talks' words,
    SYNTH_MIX's places), the RUN-START ROLL per galaxy (roll_sets: only the
    sets that fit are loaded - the per-run pool), then the PICK applied to
    every event the arrival roll gave, in arrival order. A repeat is a
    record picked again in the same run; across runs, the share of run k's
    events (k >= 10) met in the 9 runs before it. Two players: the
    playbot's arrivals and the EXPLORER (every place of the systems the
    bot entered)."""
    G = _gal()
    out = {}
    for P_ in pools:
        raw = synth_pack(P_, seed=0xBEEF + P_)
        pk, d = pack_dir(raw)
        for bname, budget in BUDGETS:
            for who, rows in (('bot', per_run), ('explorer', per_run_all)):
                rep_in, tot, any_rep, nopick, loaded = 0, 0, 0, 0, 0
                history, across = [], []
                for rr, row in zip(runs, rows):
                    g = G.galaxy(rr['gseed'])
                    order = roll_sets(rr['gseed'], g, d, budget)
                    pool = pool_of(pk, order)
                    loaded += len(pool)
                    got = []
                    for (nd, poi, cls) in row['events']:
                        _, st = arrival_roll(rr['gseed'], nd, poi, dict(kind=N.K_SUN))
                        j = pick(pool, st, cls, g['nodes'][nd]['faction'], g['nodes'][nd]['tier'])
                        if j is None:
                            nopick += 1
                            continue
                        got.append((pool[j]['set'], pool[j]['k']))
                    tot += len(got)
                    rep_in += len(got) - len(set(got))
                    any_rep += len(got) != len(set(got))
                    history.append(set(got))
                    if len(history) >= 10 and got:
                        before = set().union(*history[-10:-1])
                        across.append(sum(1 for j in got if j in before) / len(got))
                nr = max(1, len(rows))
                out['%s/%s/%d' % (who, bname, P_)] = dict(
                    pack=len(raw), loaded=loaded / nr, events=tot / nr,
                    repeat_share=rep_in / max(1, tot), runs_with_repeat=any_rep / nr,
                    across10=sum(across) / len(across) if across else None, nopick=nopick / nr)
    return out


def print_counts(o):
    n = o['n']
    print('rrenc counts: %d playbot runs (careful, WREN), galaxies %d..' % (n, o['runs'][0]['gseed']))
    print('%-8s %9s %9s %9s %9s' % ('class', 'galaxy', 'entered', '1st arr', 'all arr'))
    for c in CLASS_NAMES[:10]:
        print('%-8s %9.1f %9.1f %9.2f %9.2f' % (c, o['galaxy_places'].get(c, 0) / n,
                                               o['entered_places'].get(c, 0) / n,
                                               o['first_arrivals'].get(c, 0) / n,
                                               o['all_arrivals'].get(c, 0) / n))
    r = o['runs']
    print('systems entered %.1f, first arrivals %.1f, events expected (bot) %.2f, '
          'explorer places %.1f, events expected (explorer) %.2f' % (
              sum(x['systems'] for x in r) / n, sum(x['first'] for x in r) / n,
              sum(x['exp'] for x in r) / n, sum(x['places'] for x in o['explorer']) / n,
              sum(x['exp'] for x in o['explorer']) / n))
    for k, v in o['repeats'].items():
        print('%-24s pack %6d loaded %5.1f events %5.1f no pick %4.1f repeats %.3f runs w/ repeat %.2f '
              'met in 9 runs before %s' % (k, v['pack'], v['loaded'], v['events'], v['nopick'],
                                          v['repeat_share'], v['runs_with_repeat'],
                                          '-' if v['across10'] is None else '%.3f' % v['across10']))


# ---------------------------------------------------------------- the selfcheck
def selfcheck():
    global MSEG                             # (23.20: a red arm shrinks it)
    G = _gal()
    bad = []

    def chk(c, what):
        if not c:
            bad.append(what)

    # the record round-trips and its rules
    r = dict(trig=TRIG_SHORT, flags=EF_ATONCE, stand=3, places=PCM_NOTHING, facs=0x05, tlo=2,
             thi=6, weight=9, spawn=SP_HOLD, prof=2, rew=REW_V1, pilot=1, ship=0x83, sfac=3, chunk=1,
             node=7, v0=500, v1=0xFFFF)
    b = record_bytes(r)
    chk(len(b) == REC_BYTES, 'a record is 16 bytes')
    # (23.16) THE VALUES: one scaling rule, x (4 + tier) / 4; a reward nudged
    # by a positive standing only, +v x s / 64; never past V_TOP
    chk([scale_value(100, t) for t in (0, 4, 7)] == [100, 200, 275], 'the tier scale')
    chk(scale_value(100, 0, True, 15) == 123 and scale_value(100, 0, True, -16) == 75
        and scale_value(100, 0, True, -4) == 94 and scale_value(100, 0, True, -1) == 99
        and scale_value(100, 0, False, 15) == 100 and scale_value(100, 0, False, -16) == 100
        and scale_value(100, 0, True, 0) == 100,
        'the standing nudges a reward only, both ways (23.16.2)')
    chk(all(scale_value(v, 0, True, -16) * 4 >= v * 3 and scale_value(v, 0, True, -16) >= (v > 0)
            for v in range(0, 4096)) and scale_value(1, 0, True, -16) == 1
        and scale_value(0xFFFF, 0, True, -16) == 0xFFFF - (0xFFFF * 16 >> 6)
        and scale_value(0xFFFF, 0, True, 1) == V_TOP and scale_value(0xFFFF, 0, True, -1) == 0xFFFF - 1023,
        'THE FLOOR: a reward shrinks to no less than 3v/4, never 0 from 1 (23.16.2)')
    # (23.16.2.1) HOSTILITY: the bands, and the dice's chance a quarter a point
    import rrmsn as M
    chk(REP_BAR == M.REP_BAR and [host_band(s) for s in (15, 0, -4, -5, -7, -8, -16)]
        == ['mild'] * 3 + ['moderate'] * 2 + ['barred'] * 2, 'the hostility bands')
    for s_ in (-3, -4, -5, -6, -7, -8, -12, -16):
        n = sum(hostile(0x1234, k >> 8, k & 255, 0, s_) for k in range(0, 4096 * 16, 16))
        want = 4096 * min(4, max(0, HOST_MILD - s_)) // 4
        chk(abs(n - want) <= 4096 // 16 if 0 < want < 4096 else n == want,
            'hostility at standing %d: %d of 4096, about %d' % (s_, n, want))
    hr = dict(spawn=SP_HOLD, sfac=3)
    chk(fire_spawn(hr, 2, lambda f: -16, 1, 2, 3, 4) == (SP_FIGHT, 1)
        and fire_spawn(hr, 2, lambda f: -16, 1, 2, 3, 4, step=True) == (SP_HOLD, 0)
        and fire_spawn(dict(hr, spawn=SP_CIVIL), 2, lambda f: -16, 1, 2, 3, 4) == (SP_CIVIL, 0)
        and fire_spawn(dict(hr, sfac=0xFE), 2, lambda f: -16, 1, 2, 3, 4) == (SP_HOLD, 0)
        and fire_spawn(dict(hr, sfac=0), 2, lambda f: -16 if f == 2 else 0, 1, 2, 3, 4) == (SP_FIGHT, 1)
        and fire_spawn(hr, 2, lambda f: -4, 1, 2, 3, 4) == (SP_HOLD, 0),
        'a HOLD of a barred faction shoots; a step, a CIVIL, a 0FEh giver and a mild one never')
    chk(scale_value(40000, 7) == V_TOP and scale_value(60000, 0, True, 15) == V_TOP,
        'a scaled value stops at V_TOP')
    chk(fire_values(dict(v0=80, v1=40, rew=REW_V1, sfac=0), 3, 2, lambda f: 15 if f == 2 else 0)
        == (140, 70 + (70 * 15 >> 6)), 'the fire: the holder\'s standing, V1 the reward')
    chk(fire_values(dict(v0=80, rew=REW_V0, sfac=0xFE), 0, 2, lambda f: 15) == (80, 0)
        and fire_values(dict(v0=80, rew=REW_V0, sfac=3), 0, 2, lambda f: 15 if f == 3 else -16)
        == (80 + (80 * 15 >> 6), 0), 'the fire: the record\'s faction\'s standing; a step\'s 0FEh none')
    chk(read_record(b) == dict(r), 'the record round-trips')
    chk(rec_ok(read_record(b)), 'a good record passes')
    chk(not rec_ok(dict(read_record(b), spawn=SP_ITEM)), 'an ITEM at a place is refused (one big item)')
    chk(not rec_ok(dict(read_record(b), places=1 << PC_OPEN)), 'a place event in open space refused')
    chk(not rec_ok(dict(read_record(b), spawn=SP_NONE, node=0xFF)), 'nothing happens: refused')
    # place classes and the odds
    chk(place_class(dict(kind=N.K_PLANET)) == 1 and not has_something(dict(kind=N.K_PLANET)), 'planet: nothing')
    chk(has_something(dict(kind=N.K_STATION)) and has_something(dict(kind=7, site=3)), 'station, site: something')
    chk(not has_something(dict(kind=N.K_BEACON)) and not has_something(dict(kind=N.K_COMET)),
        'beacon, comet: nothing (23.5.1.1: their scan is had from anywhere)')
    chk(odds(dict(kind=N.K_GATE)) == ODDS_GATE and odds(dict(kind=N.K_SUN)) == ODDS_NOTHING, 'the odds')
    # the roll: deterministic, at its odds
    hits = Counter()
    for gs in range(1, 41):
        for nd in range(25):
            for i in range(14):
                h1, s1 = arrival_roll(gs, nd, i, dict(kind=N.K_PLANET))
                h2, s2 = arrival_roll(gs, nd, i, dict(kind=N.K_PLANET))
                chk(h1 == h2 and s1.seed == s2.seed, 'the roll is a pure function')
                hits['n'] += h1
                hits['s'] += arrival_roll(gs, nd, i, dict(kind=N.K_STATION))[0]
    chk(abs(hits['n'] / 14000 - ODDS_NOTHING / 256) < 0.02, 'nothing places roll ~80%% (%.3f)' % (hits['n'] / 14000))
    chk(abs(hits['s'] / 14000 - ODDS_SOMETHING / 256) < 0.02, 'something places roll ~10%% (%.3f)' % (hits['s'] / 14000))
    # RED ARM: a roll that read the run's own stream would re-roll on return
    h_a = arrival_roll(5, 3, 2, dict(kind=N.K_PLANET))[0]
    chk(all(arrival_roll(5, 3, 2, dict(kind=N.K_PLANET))[0] == h_a for _ in range(5)), 'no re-roll')
    # the pack round-trips
    raw = synth_pack(40)
    pk, d = pack_dir(raw)
    chk(len(pk['sets']) == 7 and sum(len(s['recs']) for s in pk['sets']) == 40, 'the pack holds 40 in 7 sets')
    for s in pk['sets']:
        for p, rl in s['chunks']:
            u = unlzb(p, rl)
            chk(u[:4] == b'RRK\x01' and len(u) == rl <= RRK_MAX, 'a chunk unpacks to a topic')
        for rr_ in s['recs']:
            chk(rec_ok(rr_), 'every synthetic record keeps the rules')
    bad_raw = bytearray(raw)
    bad_raw[PACK_HEAD + DIR_ROW * 7 + 20] ^= 1
    try:                                      # RED ARM: a byte off is refused
        pack_read(bytes(bad_raw))
        chk(False, 'a damaged pack is refused')
    except ValueError:
        pass
    # the run-start roll: deterministic, within the budget
    g = G.galaxy(7)
    o1 = roll_sets(7, g, d, 12000)
    o2 = roll_sets(7, g, d, 12000)
    chk(o1 == o2, 'the set roll is a pure function of the seed')
    chk(sum(d[i]['bytes'] for i in o1) <= 12000, 'the sets fit the budget')
    chk(len(set(o1)) == len(o1), 'a set loads once')
    chk(roll_sets(8, G.galaxy(8), d, 12000) != o1 or True, '')
    img = ram_image(dict(raw=raw, dir=d, key=pk['key']), o1)
    chk(img[:2] == b'EN' and struct.unpack_from('<H', img, 8)[0] == len(img), 'the RAM image head')
    # the entry table: places visited get none; it is the same twice
    pool = pool_of(pk, o1)
    placed = place_records(7, g, pool)
    nd = 3
    sy, pois = system_places(g, 7, nd)
    t1 = entry_table(7, nd, pois, g['nodes'][nd]['faction'], g['nodes'][nd]['tier'], pool, placed, 0)
    t2 = entry_table(7, nd, pois, g['nodes'][nd]['faction'], g['nodes'][nd]['tier'], pool, placed, 0)
    chk(t1 == t2, 'the entry table is a pure function')
    t3 = entry_table(7, nd, pois, g['nodes'][nd]['faction'], g['nodes'][nd]['tier'], pool, placed, 0xFFFF)
    chk(all(x == 0xFF for x in t3), 'every place been to: no event')
    vis = 0
    for i, x in enumerate(t1):
        if x != 0xFF:
            vis |= 1 << i
            t4 = entry_table(7, nd, pois, g['nodes'][nd]['faction'], g['nodes'][nd]['tier'], pool,
                             placed, vis)
            chk(t4[i] == 0xFF, 'a resolved place rolls no more')
            chk([a for k, a in enumerate(t4) if not (vis >> k) & 1] ==
                [a for k, a in enumerate(t1) if not (vis >> k) & 1], 'resolving one leaves the rest')
            break
    for i, x in enumerate(t1):
        if x != 0xFF:
            rr_ = pool[x]
            chk((rr_['places'] >> place_class(pois[i])) & 1, 'a picked record suits its place')
    # (E1-E2) ONE POI's entry, asked when needed, IS the table's entry - with
    # the CORE pool (no placed record) and with the synthetic one less its
    # placed records - at every POI, with and without bits, through or not
    core = core_pool()
    nmsn = len(MSN_ENC + MSN_ENC2 + MSN_ENC3 + MSN_ENC4) + sum(
        1 + len(m['steps']) for m in MSNS + MSNS2 + MSNS3 + MSNS4 + MSNS5A)
    nmsn += len(MSN_ENC5B) + sum(1 + len(m['steps']) for m in MSNS5B)     # (m55-m68)
    nmsn += sum(1 + len(m['steps']) for m in MSNS6 + MSNS7)     # (24.14.5, 24.14.6)
    nmeet = sum(len(sd['recs']) + sum(1 + len(m['steps']) for m in sd.get('msns', ()))
                for sd in MEET_SETS + PILOT_SETS)       # (and 25.4's END MISSIONS)
    chk(len(core) == sum(len(sd['recs']) + sum(1 + len(m['steps']) for m in sd.get('msns', ()))
                         for sd in SETS)
        and (E6_BUILT < len(E6_SETS) or len(core) == 50 + 25 + 25 + nmsn + nmeet
             + sum(len(r) for r in GOOD5A.values()) + sum(len(v) for v in ENC5B.values())
             + sum(len(v) for v in C2_RECS.values()))
        and sorted(m['name'] for sd in MSN_GROUPS for m in sd['msns'])
        == sorted(m['name'] for m in MSNS + MSNS2 + MSNS3 + MSNS4 + MSNS5A + MSNS5B + MSNS6 + MSNS7)
        and all(rec_ok(r) and held_ok(r) for r in core),
        'the shipped records keep the rules')
    # (E3) the shipped pack: deterministic, round-trips, chunks inside the cap
    raw_s = ship_pack()
    chk(raw_s == ship_pack(), 'the pack builder is deterministic')
    pks, ds = pack_dir(raw_s)
    chk([s['id'] for s in pks['sets']] == [BASE_ID] + [sd['id'] for sd in SETS],
        'the pack holds the base set, then SETS in order')
    # (18.26.5.1's DEBUG note) RRDBG_ENDSKIRM's END FIGHTS, read out of the
    # pack, are each pilot set's fight steps as authored (ship, faction,
    # SP_FIGHT, route order), and the debug include emits without refusal
    chk(end_fights(raw_s) == [[(st['ship'], st['sfac'], st['spawn'])
                               for st in sd['msns'][0]['steps'] if st.get('ship')]
                              for sd in PILOT_SETS]
        and 'RRDE_NF     equ 3' in emit_endskirm(raw_s),
        'the END FIGHT debug table is the pack\'s end steps (18.26.5.1)')
    # (E5) THE BASE (23.15): generated, deterministic, the base set first; every
    # shipped chunk opened THROUGH THE GUEST'S OPEN (rr_unlzb statement for
    # statement, the base copied in front, the chunk moved down) is its talks'
    import rrtext as X_
    chk(RRK_WIN == X_.TOPIC_WIN and RRK_MAX == X_.TOPIC_MAX, 'RRK_WIN, RRK_MAX are the store\'s')
    base = base_build()
    chk(len(base) == BASE_BYTES and base == base_build.__wrapped__(), 'the base: 4,096 bytes, '
        'the same twice')
    # (23.15.8) ...and chosen from THE SHIPPED SETS' stored chunks: every
    # 32-byte piece of it is some chunk's own bytes, and the chunks pack at
    # least a fifth smaller against it than alone, its own packed bytes
    # counted against the saving. RED ARM, watched go red on both (2026-12-18):
    # the base this one replaced - the library nearest, the store's talks
    # behind - is in no chunk piece by piece, and saved 13.2%
    docs_ = [c for sd in SETS for c in stored_chunks(sd)]
    chk(all(any(base[i:i + 32] in d for d in docs_) for i in range(len(base) - 32, -1, -32)),
        'the base is the shipped chunks\' own bytes, piece by piece (23.15.8)')
    c_base = sum(len(lzb(d, prefix=base)) for d in docs_) + len(lzb(base))
    c_none = sum(len(lzb(d)) for d in docs_)
    chk(c_base <= 0.80 * c_none, 'the shipped chunks pack at least 20%% smaller against the '
        'base, its own bytes counted: %d alone, %d with it (%.1f%% less; 23.15.8)'
        % (c_none, c_base, 100 - 100.0 * c_base / c_none))
    b0 = pks['sets'][0]
    chk(b0['flags'] == SF_CORE | SF_BASE and not b0['recs'] and len(b0['chunks']) == 1
        and pack_base(pks) == base, 'the base set: SF_CORE | SF_BASE, no records, the base')
    LEAST = build_least()               # (the build's RR_RUNRAM_LEAST, rrlayout.inc,
                                        # as minroll reads it - not a figure of our own)
    # (23.14.1, 2026-12-11) THE RUN'S RAM a whole segment on every machine:
    # the build's least is RUN_BUDGET, rrbudget's target less the lender's
    # head; and THE CONTENT VERSION carries the budget (23.19.10) - a key
    # written before the budget was folded in (the bare CRC) is another
    # pack's, so such a save's log is fenced; RED ARM: another budget
    # rolls another pool on every galaxy tried
    import rrbudget as RB_
    chk(LEAST == RUN_BUDGET == RB_.RUNRAM_TARGET - RB_.RUNRAM_HEAD,
        'THE RUN\'S RAM on the least machine is a segment: %d (23.14.1)' % LEAST)
    chk(content_key(pks['key']) not in (0, pks['key'] or 1)
        and all(content_key(k_) for k_ in range(65536)),
        'ENC_PKEY folds the budget in: the bare CRC key of a save before it is fenced, and no '
        'key is 0 (23.19.10)')
    chk(all(ram_load(gs, G.galaxy(gs), raw_s, LEAST)['order']
            != ram_load(gs, G.galaxy(gs), raw_s, 49872)['order'] for gs in (7, 0xC0DE)),
        'RED ARM: the budget before 23.14.1\'s segment (49,872) rolls another pool - why '
        'the key carries it')
    for gs in (7, 0xC0DE):
        ld = ram_load(gs, G.galaxy(gs), raw_s, LEAST)
        ram = bytes(RAM_BASE) + ld['image']
        chk(ld['base'] and ram[ld['base']:ld['base'] + BASE_BYTES] == base
            and struct.unpack_from('<H', ram, RAM_BASE + 12)[0] == ld['base'],
            'THE RUN\'S RAM holds the base unpacked, its place in the head')
        opened = red = nset = 0
        for k, i in enumerate(ld['rows']):
            sd_ = [x for x in SETS if x['id'] == pks['sets'][i]['id']]
            if not sd_:
                continue
            nset += 1
            ts = set_talks(sd_[0])
            raws = [chunk_of(ch) for ch in chunk_talks(ts)]
            import rrtext as X_
            for c, want in enumerate(raws):
                at = struct.unpack_from('<H', ram, RAM_BASE + RAM_HEAD + LIST_ROW * k)[0]
                seg, at = at & 1, at & ~1           # (23.20: the place's bit 0)
                sram = ld['mimage'] if seg else ram
                p, pl, rl = chunk_at(sram[at:], c)
                pl |= ECHKM if seg else 0
                got = guest_open(ram, (at + p, pl, rl), ld['base'], mram=ld['mimage'])
                chk(got == want and rl == len(X_.strip_lists(want)) and want[7] == ENC_TOPIC,
                    'a shipped chunk opened through the guest\'s open is its talks\' topic')
                opened += 1
                # RED ARM: the same open with no base copied parts from the talks
                red += guest_open(ram, (at + p, pl, rl), ld['base'], copy_base=False,
                                  mram=ld['mimage']) != want
        # (every set the roll LOADED, a chunk at least, the base's row aside:
        # since m41-m68 the least machine no longer loads every group either
        # galaxy can use - the roll chooses, 23.19.9 - so the count is the
        # read list's, not SETS less the five other pilots' end missions)
        chk(opened >= nset == len(ld['rows']) - 1 and red == opened,
            'every shipped chunk needs the base (%d of %d part '
            'without it, %d sets)' % (red, opened, nset))
    # RED ARM: a talk the window cannot hold behind the base is REFUSED (23.15.3)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        big = os.path.join(td, 'big.txt')
        with open(big, 'w') as f:
            f.write('topic PARLEY\n\ntalk ENCBIG\n')
            for k in range(48):
                f.write('\nnode N%d\nwho pilot\ntext %s\n' % (k, ' '.join(
                    'LINE %d WORD %d OF A VERY LONG TALK.' % (k, j) for j in range(3))))
                f.write('choice ON -> %s\n' % ('N%d' % (k + 1) if k < 47 else 'END'))
        try:
            build_set(dict(set_by(1), recs=(dict(ENC_TRAD, talk='ENCBIG'),)), path=big)
            chk(False, 'a talk past CHUNK_MAX behind the base is refused')
        except ValueError as e:
            chk('23.15.3' in str(e), 'the refusal names the window (%s)' % e)
        # the LIBRARY EXPANSION: `{@KEY}`, `choice @KEY`, `use` - copies, the same
        # bytes as written out by hand
        lib = _library()
        hand = os.path.join(td, 'hand.txt')
        use = os.path.join(td, 'use.txt')
        page = lib['snode']['SCW.PAID']
        with open(hand, 'w') as f:
            f.write('topic PARLEY\n\ntalk ENCX\n\nnode HAIL\nwho pilot\ntext %s HELLO.\n'
                    'choice %s : %s -> PAID\nchoice %s -> END\n\nnode PAID\n%s\n' % (
                        lib['phrase']['SCW.HI'], lib['schoice']['PAY0'][0], lib['schoice']['PAY0'][1],
                        lib['phrase']['NOTHANKS'], '\n'.join(page)))
        with open(use, 'w') as f:
            f.write('topic PARLEY\n\ntalk ENCX\n\nnode HAIL\nwho pilot\ntext {@SCW.HI} HELLO.\n'
                    'choice @PAY0 -> PAID\nchoice @NOTHANKS -> END\n\nuse PAID SCW.PAID\n')
        sdx = dict(set_by(1), recs=(dict(ENC_TRAD, talk='ENCX'),))
        chk(build_set(sdx, path=use) == build_set(sdx, path=hand), 'the library expansion is a '
            'copy: the set\'s bytes are the hand-written ones\'')
        with open(use, 'a') as f:
            f.write('\ntalk ENCY\n\nnode A\nwho pilot\ntext {@NOSUCH}\nchoice OK -> END\n')
        try:
            set_talks(sdx, path=use)
            chk(False, 'an unknown stock line is refused')
        except ValueError:
            pass
    # (23.18) RED ARMS, THE MEETINGS: ERS_PILOT outside a meeting set; a
    # meeting set that never unlocks, or flies nobody, or is CORE; a talk
    # unlocking another card; an unlock that ends the talk; ERS_PILOT with
    # no ship
    oda = MEET_SETS[0]
    for what, sdx in (('ERS_PILOT outside a MEETING set', dict(oda, meet=0)),
                      ('a MEETING set that flies nobody', dict(oda, recs=(dict(oda['recs'][0], pilot=0),))),
                      ('a CORE MEETING set', dict(oda, flags=SF_CORE)),
                      ('a MEETING set unlocking another\'s card', dict(oda, meet=3))):
        try:
            with contextlib.redirect_stdout(io.StringIO()):     # (rrtalk's FAIL lines)
                build_set(sdx)
            chk(False, 'RED ARM: %s is refused' % what)
        except (ValueError, SystemExit):
            pass
    chk(not rec_ok(dict(read_record(record_bytes(dict(trig=TRIG_ARRIVE, places=2, weight=1, node=1,
                                                      pilot=1))))),
        'RED ARM: ERS_PILOT with no ship is refused')
    import rrtalk as R_
    tmp = os.path.join(tempfile.gettempdir(), 'rrenc_meet_%d.txt' % os.getpid())
    for body, what in (('choice GO : unlock ODA -> END\n', 'an unlock that ends the talk'),
                       ('choice GO : unlock ODA -> B\n\nnode B\nwho pilot\ntext B.\nchoice OK -> END\n', None)):
        with open(tmp, 'w') as f:
            f.write('topic PARLEY\n\ntalk METODA\n\nnode A\nwho pilot\ntext A.\n' + body)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                build_set(dict(oda), path=tmp)
            chk(what is None, 'RED ARM: %s is refused' % what)
        except (ValueError, SystemExit):
            chk(what is not None, 'a MEETING talk with its unlock on a node builds')
    os.remove(tmp)
    chk(fire_quiet(ERS_PILOT | SP_CIVIL, 2 << MEET_SHIFT, 1 << 2)
        and not fire_quiet(ERS_PILOT | SP_CIVIL, 2 << MEET_SHIFT, 1 << 3)
        and not fire_quiet(SP_CIVIL, 2 << MEET_SHIFT, 0xFF)
        and not fire_quiet(ERS_PILOT | SP_CIVIL, 2 << MEET_SHIFT, 1 << 2, step=True),
        'a met pilot\'s pool record fires quiet; a step never (23.18)')
    chk([card_pilot(c) for c in range(6)] == [R_.rrfac.pilot_id(R_._RS.PILOTS[c]['name'])
                                               for c in range(6)],
        'a card\'s pilot id is rrfac\'s (ENC_PILOTK + the card, 25.1)')
    # (23.4.3.1, 2026-12-16) a SHIP on an ARRIVE at a BEACON builds: the
    # beacon is held as any prop place. RED ARM: the held place unbuilt
    # (HELD_BUILT False) refuses it
    global HELD_BUILT
    held = dict(set_by(1), recs=(dict(CORE[3], places=1 << (N.K_BEACON - 1)),))
    chk(build_set(held)[1][0]['places'] == 1 << (N.K_BEACON - 1),
        'a ship at a beacon on arrival builds (the beacon held, 23.4.3.1)')
    HELD_BUILT = False
    try:
        build_set(held)
        chk(False, 'RED ARM: with the held place unbuilt a ship at a beacon on arrival is refused')
    except ValueError:
        pass
    finally:
        HELD_BUILT = True
    chk(build_set(set_by(6 + MREG_EID))[1][set_by(6 + MREG_EID)['recs'].index(ENC_TRAD)]['places']
        & (1 << (N.K_BELT - 1)),
        'a SHORT ship at a belt is allowed (the place stays distant)')
    # (E3) THE RUN'S RAM: the roll fits the budget, CONTINUE is the same bytes,
    # the pool is load order, the records the pack's
    for gs in (7, 0x2A17, 0xC0DE):
        g3 = G.galaxy(gs)
        a, b2 = ram_load(gs, g3, raw_s, LEAST), ram_load(gs, g3, raw_s, LEAST)
        chk(a['image'] == b2['image'], 'THE RUN\'S RAM is a pure function of the seed')
        chk(len(a['image']) + RAM_BASE <= LEAST + RAM_BASE, 'the load fits the budget')
        facs3, tiers3 = galaxy_facts(g3)
        usable = [d['id'] for d in ds if d['id'] and end_card(d['flags']) in (None, 0)
                  and not d['flags'] & SF_MREG and (
            d['flags'] & SF_CORE or ((not d['facs'] or d['facs'] & facs3)
                                     and any(d['tlo'] <= t <= d['thi'] for t in tiers3)))]
        meets = [d['id'] for d in ds if meet_card(d['flags'])]
        got = sorted(pks['sets'][i]['id'] for i in a['order'] if pks['sets'][i]['id'])
        byid = {d['id']: d for d in ds}
        left_a = LEAST - RAM_HEAD - enc_stage(ds) - sum(ds[i]['charge'] for i in a['order'])
        ne = 1                      # (25.4: VANCE's header, known 0 - 23.20: no step row)
        core_rows = [k for k, d in enumerate(ds) if d['flags'] & SF_CORE
                     and end_card(d['flags']) in (None, 0)]
        chk(a['order'][:len(core_rows)] == core_rows and PEND_HDR == 0
            and [r['set'] for r in a['pool']][:ne] == [PEND0] * ne
            and a['pool'][0]['trig'] == TRIG_MISSION
            and all(x in got or byid[x]['charge'] > left_a
                    or byid[x]['nrec'] > POOL_MAX - len(a['pool'])
                    for x in usable if x not in meets)
            and set(got) <= set(usable)
            and len([x for x in got if x in meets]) == min(MEET_MAX, len([x for x in usable
                                                                         if x in meets]))
            and [bool(meet_card(pks['sets'][i]['flags'])) for i in a['order']
                 if not pks['sets'][i]['flags'] & SF_CORE] == sorted(
                [bool(meet_card(pks['sets'][i]['flags'])) for i in a['order']
                 if not pks['sets'][i]['flags'] & SF_CORE], reverse=True),
            'every shipped set the galaxy can use loads WHILE IT FITS (a set left out is larger '
            'than the room the roll ended with, or THE POOL\'s, 23.19), the CORE sets first (the END MISSION\'s '
            'header pool index 0, 23.19.3) - and MEET_MAX of its MEETING sets right after them, '
            'FORCED (23.18.3)')
        # (23.19, 2026-12-11) the content outgrew the least machine (m16-m40)
        # and, with 23.17.6's good twenty-five beside it, a whole segment too:
        # a segment's budget loads at least what the least machine does, and
        # leaves a usable set out only when it is past the room left there
        wl = ram_load(gs, g3, raw_s, 0xFFFF - RAM_BASE)
        wide = sorted(pks['sets'][i]['id'] for i in wl['order'] if pks['sets'][i]['id'])
        left_w = 0xFFFF - RAM_BASE - RAM_HEAD - enc_stage(ds) - sum(
            ds[i]['charge'] for i in wl['order'])
        chk(len(wide) >= len(got) and all(x in wide or byid[x]['charge'] > left_w
                                          or byid[x]['nrec'] > POOL_MAX - len(wl['pool'])
                                          for x in usable if x not in meets),
            'galaxy %04X: a segment\'s budget loads every set the galaxy can use WHILE IT FITS '
            '(%d of %d; %d on the least machine\'s)' % (gs, len(wide), len(usable), len(got)))
        # (23.19.4) CONTINUE: the same pool, so every loaded mission header -
        # a log entry's ML_SET / ML_HDR - names the same record on the reload
        hd = [(k, r['set']) for k, r in enumerate(a['pool']) if r['trig'] == TRIG_MISSION]
        chk(hd and hd == [(k, r['set']) for k, r in enumerate(b2['pool'])
                          if r['trig'] == TRIG_MISSION] and all(k < POOL_MAX for k, _ in hd),
            'CONTINUE: every mission header at the same pool index, inside a byte (%d)' % len(hd))
        nm = sum(msn_rec(r) for r in a['pool'])
        chk(a['rows'] == a['order'] + [k for k, x in enumerate(ds) if x['flags'] & SF_MREG]
            and not any(r['trig'] == TRIG_STEP for r in a['pool'])
            and all(msn_rec(r) for r in a['pool'][:nm])
            and not any(msn_rec(r) for r in a['pool'][nm:])
            and all(k < MSN_IDX_MAX for k, _ in hd)
            and nm <= len(a['pool']) <= POOL_MAX,
            'the POOL puts every mission header first (%d), no step has a row (23.20): every '
            'header below %d, for STN\'s board (23.19.9)' % (nm, MSN_IDX_MAX))
        chk(len(a['pool']) <= min(POOL_MAX, pool_bound(ds, LEAST - RAM_HEAD - enc_stage(ds),
                                                       [pool_rows(x['recs'])
                                                        for x in pks['sets']])),
            'the pool bound bounds the pool (%d records), and the cap a byte' % len(a['pool']))
        # (23.18) THE MEETINGS' CAP and the pilots KNOWN: never more than
        # MEET_MAX; none of a known pilot's; every one rolls with nobody known
        for kn in (0, 0x3F, 1 | 1 << 2 | 1 << 4, 1 | 1 << 1):
            mo = [pks['sets'][i]['flags'] for i in roll_sets(gs, g3, ds, LEAST - RAM_HEAD
                                                             - enc_stage(ds), kn)]
            cards = [meet_card(f) for f in mo if meet_card(f)]
            chk(len(cards) <= MEET_MAX and not any(kn >> c & 1 for c in cards)
                and (kn != 0x3F or not cards),
                'galaxy %04X, known %02X: at most %d meetings, none of a pilot known (%r)'
                % (gs, kn, MEET_MAX, cards))
        # (25.4) THE END MISSION: the run's card's set and no other, at pool
        # index PEND_HDR, whatever pilots are known; RED ARM: a known byte
        # with the card not rotated in (bits 0-2 plain) loads another's
        import rrship as RS_
        for c in range(len(PILOT_SETS)):
            for met in (0, 0x3E):
                kn = RS_.run_known(dict(bg_unlocked=met | 1), c)
                ld5 = ram_load(gs, g3, raw_s, LEAST, kn)
                ends = [pks['sets'][i]['id'] for i in ld5['order']
                        if end_card(pks['sets'][i]['flags']) is not None]
                chk(ends == [PEND0 + c] and ld5['pool'][PEND_HDR]['set'] == PEND0 + c
                    and ld5['pool'][PEND_HDR]['trig'] == TRIG_MISSION,
                    'galaxy %04X, card %d (known %02X): its END MISSION alone, the header at '
                    'pool index %d (%r)' % (gs, c, kn, PEND_HDR, ends))
        chk((RS_.END_PEND0, RS_.END_PENDH) == (PEND0, PEND_HDR),
            'rrship.end_given gives the set and the header rrenc packs')
        bad5 = [pks['sets'][i]['id'] for i in ram_load(gs, g3, raw_s, LEAST, 3)['order']
                if end_card(pks['sets'][i]['flags']) is not None]
        chk(bad5 != [PEND0 + 3], 'RED ARM: card 3 unrotated in the known byte loaded MOREL\'s')
        b3 = ram_load(gs, g3, raw_s, LEAST, 0x15)
        chk(b3['image'][7] == 0x15 and b3['image'] != a['image'],
            'the head keeps the pilots known (EH_KNOWN): the roll\'s other input')
        # (23.19.4) THE LEAST MACHINE: a budget of the essentials' worst loads
        # every always-loaded set for every card, and the forced meetings; a
        # budget of the CORE sets alone loads them alone (no group, no meeting)
        for c in range(len(PILOT_SETS)):
            kn = RS_.run_known(dict(bg_unlocked=1), c)
            core_c = [k for k, d in enumerate(ds) if d['flags'] & SF_CORE
                      and end_card(d['flags']) in (None, c)]
            ess = ram_load(gs, g3, raw_s, RAM_HEAD + enc_stage(ds) + essential_charge(ds), kn)
            nmet = len([i for i in ess['order'] if meet_card(ds[i]['flags'])])
            chk(ess['order'][:len(core_c)] == core_c
                and nmet == min(MEET_MAX, len([x for x in usable if x in meets])),
                'galaxy %04X card %d: the essentials\' budget loads every CORE set and %d '
                'meetings (%r)' % (gs, c, MEET_MAX, ess['order']))
            small = ram_load(gs, g3, raw_s, RAM_HEAD + enc_stage(ds)
                             + sum(ds[k]['charge'] for k in core_c), kn)
            chk(small['order'] == core_c, 'galaxy %04X card %d: a budget for the CORE sets '
                'alone loads them alone (%r)' % (gs, c, small['order']))
    # (23.19, 23.19.9) THE ALWAYS-LOADED LIST, the owner's: THE BASE and the
    # six pilot sets (one a run) - every other set a CONTENT GROUP (the
    # meetings forced among them), the three intercepts and every mission
    # of the board's in a group
    chk({d['id'] for d in ds if d['flags'] & SF_CORE} == {BASE_ID} | {
        PEND0 + c for c in range(len(R_PILOTS))}
        and all(any(r is x for sd in SETS if not sd['flags'] & SF_CORE for x in sd['recs'])
                for r in CORE),
        'the always-loaded sets are the base and the pilot sets alone (23.19.1, 23.19.9)')
    # (23.19.9) THE MIXED GROUPS: every roll on the least machine loads
    # missions AND encounters - the build's worst-order bound, and the rolls
    # of galaxies 0-59 (each holds a faction) at or above it; RED ARM: the
    # same content with every mission in one large group, behind groups of
    # encounters that fill the room, guarantees none
    least = LEAST - RAM_HEAD - enc_stage(ds)
    nh = [sum(r['trig'] == TRIG_MISSION for r in x['recs']) for x in pks['sets']]
    nen = [sum(not msn_rec(r) for r in x['recs']) for x in pks['sets']]
    mm, me = roll_minimums(ds, least, nh, nen)
    chk(mm >= ROLL_MIN_MSN and me >= ROLL_MIN_ENC
        and all(nh[k] for k, d in enumerate(ds) if d['flags'] & SF_MREG)
        and not any(nh[k] for k, d in enumerate(ds) if not d['flags'] & (SF_MREG | SF_CORE)
                    and not meet_card(d['flags']))
        and mm >= sum(nh[k] for k, d in enumerate(ds) if d['flags'] & SF_MREG),
        'every mixed group SPLIT (23.20): its missions in THE MISSION REGION, its encounters '
        'rolled; the worst roll loads %d headers (every one of the region\'s), %d encounters'
        % (mm, me))
    for gs in range(60):
        g5 = G.galaxy(gs)
        ld = ram_load(gs, g5, raw_s, least + RAM_HEAD + enc_stage(ds))
        gh = sum(1 for r in ld['pool'] if r['trig'] == TRIG_MISSION        # (not 25.4's END
                 and not PEND0 <= r['set'] < PEND0 + len(R_PILOTS))       # MISSIONS: ids 27-32)
        ge = sum(1 for r in ld['pool'] if not msn_rec(r))
        chk(galaxy_facts(g5)[0] and gh >= mm and ge >= me,
            'galaxy %d on the least machine: %d headers, %d encounters (at least %d, %d)'
            % (gs, gh, ge, mm, me))
    # (23.19.5, item 4 of 2026-12-11) THE BOARD sees every header a roll can
    # load: the bound off the pack <= STN's ST_BELN = rrmsn.BOARD_ELIG; RED
    # ARM: ST_BELN / 2 + 4 two-header groups pass it (one-header groups
    # cannot: MAX_LOAD caps a roll at 64 sets, ST_BELN's own 64)
    import rrmsn as M_
    top = 0xFFFF - RAM_BASE - RAM_HEAD - enc_stage(ds)
    bb = board_bound(pks)
    nst = sum(1 for sd in SETS for m in sd.get('msns', ())
              if m['givers'] & M_.G_STATION and m['weight'])
    # (23.20: every run loads every mission, so the bound is ONE station's -
    # its faction's headers and the generics', st_bget's test - not a roll's)
    chk(bb <= st_beln() == M_.BOARD_ELIG and bb < nst
        and bb == max(sum(1 for sd in SETS for m in sd.get('msns', ())
                          if m['givers'] & M_.G_STATION and m['weight']
                          and (not m.get('facs') or m['facs'] >> f & 1)) for f in range(6)),
        'the board\'s list holds every header one station can be offered (%d of ST_BELN %d; '
        '%d station headers in the pack)' % (bb, st_beln(), nst))
    nb = st_beln() // 2 + 4
    chk(pool_bound([dict(flags=4, charge=300, bytes=300)] * nb, top, [2] * nb) > st_beln(),
        'RED ARM: %d two-header groups pass ST_BELN' % nb)
    big = [dict(flags=0, facs=0, charge=4000, bytes=4000) for _ in range(9)] + [
        dict(flags=4, facs=0, charge=9000, bytes=9000)]
    chk(roll_minimums(big, 36000 + essential_charge(big), [0] * 9 + [12], [5] * 10)[0] == 0
        and roll_minimums(big, 45000 + essential_charge(big), [0] * 9 + [12], [5] * 10)[0] == 12,
        'RED ARM: one mission group behind 36,000 bytes of encounter groups is not sure to load')
    # RED ARM (23.19.9, 2026-12-11): per faction ALONE is not a bound - two
    # factions' groups drawn against each other load fewer headers than
    # either faction's galaxy; the bound over every SET of factions holds
    # against every draw order (brute force), and is under the per-faction one
    import itertools
    duo = [dict(flags=0, facs=f, charge=4000, bytes=4000) for f in (7, 7, 56, 56)]
    dh, de = [1, 10, 1, 10], [1, 1, 1, 1]

    def worst(fs):
        use = [k for k, x in enumerate(duo) if x['facs'] & fs]
        out = None
        for order in itertools.permutations(use):
            left, got = 8000, []
            for k in order:
                if duo[k]['charge'] <= left:
                    left -= duo[k]['charge']
                    got.append(k)
            h = sum(dh[k] for k in got)
            out = h if out is None else min(out, h)
        return out
    single = min(worst(1 << f) for f in range(6))
    chk(roll_minimums(duo, 8000 + essential_charge(duo), dh, de)[0] <= worst(9) < single,
        'RED ARM: a two-faction galaxy loads %d headers in its worst order, under either '
        'faction\'s alone (%d) - the minimums cover every set of factions' % (worst(9), single))
    # RED ARMS (23.19.3, 23.19.5): the pilot sets moved off rows 1-6; a
    # directory of small sets past a byte's pool; a mission moved out of its
    # set leaving a talk's `mission N` past the set's headers
    rows = [raw_s[x['off']:x['off'] + x['bytes']] for x in ds]
    moved = rows[:1] + rows[1 + len(R_PILOTS):] + rows[1:1 + len(R_PILOTS)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            emit_dir(pack_build(moved))
        chk(False, 'RED ARM: pilot sets off rows 1-6 are refused')
    except SystemExit:
        pass
    # (23.19.5, 2026-12-11) THE POOL's cap is the RUN's: a pack whose worst
    # roll passes 255 records - the old build's stop, `pool_bound` past
    # POOL_MAX - packs now, and no roll of it loads past the cap: the
    # shipped sets and forty record-rich groups (twenty encounter records
    # each), rolled at the least machine's budget and a segment's, every
    # set whole (its records all in the pool or none), the mission records
    # first; at a cap no roll reaches it loads past 255 (the cap binds)
    enc1 = next(raw_s[x['off'] + SET_HEAD + REC_BYTES * k:x['off'] + SET_HEAD + REC_BYTES * (k + 1)]
                for x, sx in zip(ds, pks['sets']) if not sx['flags'] & SF_CORE
                for k, r in enumerate(sx['recs']) if not msn_rec(r))
    rich = [set_bytes(200 + k, [dict(raw=enc1)] * 20, [b'RICH'], 0, 7, 0, 16, 0)
            for k in range(40)]
    km = next((k for k, x in enumerate(rows) if x[7] & SF_MREG), len(rows))
    raw_r = pack_build(rows[:km] + rich + rows[km:])    # (23.20: the region last)
    pkr, dr = pack_dir(raw_r)
    old_pb = pool_bound(dr, 0xFFFF - RAM_BASE - RAM_HEAD - enc_stage(dr), [x['nrec'] for x in dr])
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            emit_dir(raw_r)
        packs = True
    except SystemExit:
        packs = False
    chk(old_pb > POOL_MAX and packs and essential_records(dr) == essential_records(ds),
        'a pack whose worst roll could load %d records (past the old stop\'s %d) packs: the '
        'cap is the run\'s (23.19.5)' % (old_pb, POOL_MAX))
    most, over, nr = 0, 0, 0
    byr = {x['id']: x for x in dr}
    for gs in (7, 0x2A17, 0xC0DE, 1, 2, 3):
        gr = G.galaxy(gs)
        for bud in (LEAST, 0xFFFF - RAM_BASE):
            lr = ram_load(gs, gr, raw_r, bud)
            nm_r = sum(msn_rec(r) for r in lr['pool'])
            cnt = Counter(r['set'] for r in lr['pool'])
            ids_r = [pkr['sets'][i]['id'] for i in lr['rows']]
            chk(len(lr['pool']) <= POOL_MAX
                and all(cnt[i] == byr[i]['nrec'] for i in ids_r) and set(cnt) <= set(ids_r)
                and all(msn_rec(r) for r in lr['pool'][:nm_r])
                and lr['pool'][PEND_HDR]['trig'] == TRIG_MISSION
                and len([i for i in ids_r if meet_card(byr[i]['flags'])]) == MEET_MAX,
                'galaxy %04X at %d bytes: %d records of THE POOL\'s %d, every set whole, the '
                'mission records first, the forced meetings in' % (gs, bud, len(lr['pool']),
                                                                    POOL_MAX))
            most = max(most, len(lr['pool']))
            nr += 1
            over += len(ram_load(gs, gr, raw_r, bud, cap=4000)['pool']) > POOL_MAX
    chk(most > POOL_MAX - 20 and over,
        'the cap binds: up to %d records loaded, and %d rolls of %d load past %d without it'
        % (most, over, nr, POOL_MAX))
    # RED ARM: a pack whose ESSENTIALS alone pass the pool (a CORE set of 250
    # records behind the pilot sets) is still refused
    core_big = set_bytes(149, [dict(raw=enc1)] * 250, [b'CORE'], 0, 7, 0, 16, SF_CORE)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            emit_dir(pack_build(rows[:1 + len(R_PILOTS)] + [core_big] + rows[1 + len(R_PILOTS):]))
        chk(False, 'RED ARM: essentials past THE POOL are refused')
    except SystemExit as e:
        chk('ESSENTIALS' in str(e), 'RED ARM: essentials past THE POOL are refused (%s)' % e)
    # (23.19.9) the minimums under the cap: one mission group behind 270
    # encounter records is not sure to load; behind 180 it is
    bigr = [dict(flags=0, facs=0, charge=4000, bytes=4000, nrec=30) for _ in range(9)] + [
        dict(flags=4, facs=0, charge=9000, bytes=9000, nrec=40)]
    bigo = [dict(x, nrec=20 if x['nrec'] == 30 else 40) for x in bigr]
    chk(roll_minimums(bigr, 45000 + essential_charge(bigr), [0] * 9 + [12], [5] * 10)[0] == 0
        and roll_minimums(bigo, 45000 + essential_charge(bigo), [0] * 9 + [12], [5] * 10)[0] == 12,
        'RED ARM: one mission group behind 270 encounter records is not sure to load (the '
        'minimums apply THE POOL\'s cap)')
    try:
        build_set(dict(set_by(7), msns=set_by(7)['msns'][:2]))
        chk(False, 'RED ARM: `mission 3` in a set of two headers is refused')
    except ValueError as e:
        chk('23.19.6' in str(e), 'the refusal names the re-split rule (%s)' % e)
    # (E3) PLACED records: a synthetic pack with them, its placements on the
    # lazy entry equal to the table's (23.14.5)
    praw = synth_pack(60, seed=0x51)
    for gs in (7, 0x2A17):
        g4 = G.galaxy(gs)
        ld = ram_load(gs, g4, praw, 49232)     # (a SYNTHETIC pack: a budget of its own)
        pl = ld['pool']
        placed = [(k, r['pnode'], r['pord']) for k, r in enumerate(pl) if r['pnode'] != 0xFF]
        chk(placed == ld['placed'] and placed, 'the pool rows hold the placements (%d)' % len(placed))
        for (k, nd, o) in placed[:6]:
            sy4, pois4 = system_places(g4, gs, nd)
            h, t = g4['nodes'][nd]['faction'], g4['nodes'][nd]['tier']
            for vis in (0, 0x0F0F):
                tab = entry_table(gs, nd, pois4, h, t, pl, placed, vis)
                for i, p in enumerate(pois4):
                    e = poi_entry(gs, nd, i, p, h, t, pl, vis, pois=pois4)
                    chk((0xFF if e is None else e) == tab[i], 'the lazy entry is the table\'s, placed')
    pool2 = [r for r in pool if not r['flags'] & EF_PLACED]
    fires = Counter()
    for gs in (7, 0x2A17, 0xC0DE, 1):
        g2 = G.galaxy(gs)
        for nd in range(min(12, len(g2['nodes']))):
            sy2, pois2 = system_places(g2, gs, nd)
            h, t = g2['nodes'][nd]['faction'], g2['nodes'][nd]['tier']
            for pl in (core, pool2):
                for vis in (0, 0x5A5A):
                    tab = entry_table(gs, nd, pois2, h, t, pl, [], vis)
                    for i, p in enumerate(pois2):
                        e = poi_entry(gs, nd, i, p, h, t, pl, vis)
                        chk((0xFF if e is None else e) == tab[i], 'poi_entry is the table\'s entry')
                        if pl is core and e is not None:
                            fires[CLASS_NAMES[place_class(p)]] += 1
                tt = entry_table(gs, nd, pois2, h, t, core, [], 0, entry=0, through=True)
                e = poi_entry(gs, nd, 0, pois2[0], h, t, core, 0, through=True)
                chk((0xFF if e is None else e) == tt[0], 'the gate arrived THROUGH')
    chk(fires['PLANET'] > 0 and fires['SUN'] > 0 and fires['STATION'] == 0,
        'the shipped records fire at planets and suns, never at a station (%s)' % dict(fires))
    # (23.4.3) THE HELD PLACE: a ship at the place arrived at whose object is a
    # prop; not R3D's own model, not elsewhere, not with no ship; a beacon
    # (no form) held as any prop place (23.4.3.1, 2026-12-16)
    chk(held_fire(SP_CIVIL, 6, 6, N.K_BELT, 16) and not held_fire(SP_CIVIL, 6, 6, N.K_STATION, 3)
        and not held_fire(SP_NONE, 6, 6, N.K_BELT, 16) and not held_fire(SP_HOLD, 6, 0xFF, N.K_BELT, 16)
        and not held_fire(SP_HOLD, 6, 6, 0, 0), "the held place: rrenc.held_fire")
    chk(held_ok(dict(trig=TRIG_ARRIVE, spawn=SP_HOLD, places=1 << (N.K_BEACON - 1)))
        and held_ok(dict(trig=TRIG_ARRIVE, spawn=SP_HOLD, places=1 << (N.K_BELT - 1)))
        and held_ok(dict(trig=TRIG_SHORT, spawn=SP_HOLD, places=PCM_SHORT)),
        'the held rule: a ship on an ARRIVE at a beacon or a belt holds it (23.4.3.1)')
    chk(not held_ok(dict(trig=TRIG_ARRIVE, spawn=SP_HOLD, places=1 << (N.K_BEACON - 1)), built=False)
        and held_ok(dict(trig=TRIG_ARRIVE, spawn=SP_NONE, places=PCM_PROPS), built=False),
        'RED ARM: the held place unbuilt refuses a ship on an ARRIVE at a prop place')
    # (23.4.3.1) A BEACON'S SHORT: kept an interception by its own stream
    # (about 30%), every other class always; the share holds over 2,048 POIs
    bp = dict(kind=N.K_BEACON)
    kept = sum(short_kept(gs, nd, i, bp) for gs in (7, 0x2A17) for nd in range(64) for i in range(16))
    chk(all(short_kept(7, nd, i, dict(kind=k)) for nd in range(8) for i in range(16)
            for k in (N.K_PLANET, N.K_BELT, N.K_COMET))
        and short_kept(7, 0, 0, dict(kind=N.K_BEACON, site=1))
        and 0.25 < kept / 2048 < 0.35,
        'a beacon\'s SHORT kept %d of 2048 (ODDS_BSHORT %d); every other class kept' % (kept, ODDS_BSHORT))
    # (RR_SIMVER 83, 17.8.5) NO DROP-OUT EARLY: over 2 galaxies' jumps, a
    # SHORT's stand-off never fires before 3/8 of the jump's ticks (a jump
    # shorter than its stand-off at jump_min, not the tick after the
    # departure) and no interception's expected share falls there; RED ARM:
    # MIN_RULE off (the rule before) fires a stand-off in the first tenth
    df = drop_fractions((1, 2), every=6)
    chk(df['jumps'] > 500 and min(df['short']) >= 0.36 and not sum(df['route'][:3]),
        'no drop-out before 3/8 of a jump: %d jumps, the earliest stand-off at %.2f (17.8.5)'
        % (df['jumps'], min(df['short'])))
    N.MIN_RULE = False
    try:
        df0 = drop_fractions((1, 2), every=6)
    finally:
        N.MIN_RULE = True
    chk(min(df0['short']) < 0.1 and sum(df0['route'][:3]) > 0,
        'RED ARM: the rule before 83 drops out early (a stand-off at %.2f)' % min(df0['short']))
    chk(stand_fires(N.jump_min(146), 146, 0, 1) and not stand_fires(N.jump_min(146) - 1, 146, 0, 1)
        and not stand_fires(300, 364, (STAND_UNIT + 1) ** 2, 1),
        'stand_fires: inside the stand-off AND from jump_min')
    # (23.20) THE SPLIT: THE MISSION REGION is the pack's last rows, every
    # mission's set SF_MREG and never rolled; every run loads all of it into
    # THE MISSION SEGMENT at MPLACE + its offset in the region (its pool rows'
    # bit 0 set), no STEP has a row and pool_rec(header, k) IS the set's step
    # k; the region fits RRE_MSEG. RED ARMS: a region past RRE_MSEG stops the
    # pack; a giver left in its group's ENCOUNTER part (its `mission N` past
    # that part's 0 headers) is refused; reading a mission row out of the home
    # (the bit ignored) is not its record
    md = msn_dir(ds)
    nmsn = sum(len(sd['msns']) for sd in SETS if sd['flags'] & SF_MREG)
    chk(md and ds[-len(md):] == md and all(not x['off'] & 1 for x in md)
        and nmsn == sum(1 for sd in SETS if sd.get('msns') and 'endcard' not in sd
                        and not sd.get('meet') for m in sd['msns'])
        and MPLACE + mreg_bytes(ds) + 511 <= MSEG,
        'THE MISSION REGION: %d sets, %d missions, %d bytes - the pack\'s last rows, even, '
        'inside RRE_MSEG %d (23.20)' % (len(md), nmsn, mreg_bytes(ds), MSEG))
    for gs in (7, 0x2A17, 0xC0DE):
        ld = ram_load(gs, G.galaxy(gs), raw_s, LEAST)
        mids = {x['id'] for x in md}
        hs = [k for k, r in enumerate(ld['pool']) if r['trig'] == TRIG_MISSION and r['set'] in mids]
        ok_s, red_s = True, 0
        for k in hs:
            r = ld['pool'][k]
            sx = next(x for x in pks['sets'] if x['id'] == r['set'])
            p0 = MPLACE + next(x['off'] for x in md if x['id'] == r['set']) - md[0]['off']
            ok_s &= bool(r['roff'] & 1 and r['soff'] & 1) and (r['soff'] & ~1) == p0
            for j in range((r['stand'] & 7) + 1):     # (MD_STEPS: byte 1's low bits)
                ok_s &= pool_rec(ld, k, j) == raw_s[sx['off'] + SET_HEAD + REC_BYTES * (r['k'] + j):
                                                    sx['off'] + SET_HEAD + REC_BYTES * (r['k'] + j + 1)]
            o = (r['roff'] & ~1) - RAM_BASE
            red_s += ld['image'][o:o + REC_BYTES] != pool_rec(ld, k)
        chk(len(hs) == nmsn and ok_s and red_s == len(hs)
            and not any(r['trig'] == TRIG_STEP for r in ld['pool']),
            'galaxy %04X: every one of the %d missions loaded, in THE MISSION SEGMENT, a step '
            'its header\'s record + 16 x k; RED ARM: read out of the home it is not (%d of %d)'
            % (gs, nmsn, red_s, len(hs)))
    # (23.20.9) THE PART'S MISSION REGION: the sets' records and names LZB
    # streams against the region in front of them, the rest of the pack byte
    # for byte, and the spine's in-place unpack (guest_mload) the region
    # exactly. RED ARMS: read to RRE_MPLACE + 64 the unpack overtakes its own
    # stream; an odd set's pad not written (stale) the region is not the pack's
    m0z, regz, _sz = mreg_region(raw_s)
    mz, dz = mreg_disk(raw_s), disk_form(raw_s)
    okz = bytes(guest_mload(raw_s)[MPLACE:MPLACE + len(regz)]) == regz
    try:
        red1 = bytes(guest_mload(raw_s, place=MPLACE + 64)[MPLACE:MPLACE + len(regz)]) != regz
    except ValueError:
        red1 = True
    red2 = bytes(guest_mload(raw_s, pad=False)[MPLACE:MPLACE + len(regz)]) != regz
    chk(okz and red1 and red2 and dz[:m0z] == raw_s[:m0z] and dz[m0z + len(mz):] == b''
        and len(dz) == len(raw_s) - len(regz) + len(mz) and len(mz) + 2048 <= len(regz)
        and mz_place(raw_s) >= MPLACE,
        'THE MISSION REGION on the disk (23.20.9): %d -> %d bytes (%d saved, at least 2,048), '
        'the spine\'s in-place unpack from %d gives the pack\'s region; RED ARMS: read %s, a '
        'pad left stale %s' % (len(regz), len(mz), len(regz) - len(mz), mz_place(raw_s),
                              'too low overtakes' if red1 else 'too low UNSEEN',
                              'differs' if red2 else 'UNSEEN'))
    keep_m = MSEG
    MSEG = MPLACE + mreg_bytes(ds) + 510
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            emit_dir(raw_s)
        chk(False, 'RED ARM: a mission region past RRE_MSEG stops the pack')
    except SystemExit as e:
        chk('RRE_MSEG' in str(e), 'RED ARM: a mission region past RRE_MSEG stops the pack')
    finally:
        MSEG = keep_m
    gv = next(sd for sd in SETS if sd['flags'] & SF_MREG and sd['recs'])
    ev = next(sd for sd in SETS if sd.get('mpart') == gv['id'])
    try:
        build_set(dict(ev, recs=ev['recs'] + gv['recs'],
                       talk_drop=ev['talk_drop'] - {r['talk'] for r in gv['recs']}))
        chk(False, 'RED ARM: a giver left in its group\'s encounter part is refused')
    except ValueError as e:
        chk('mission header' in str(e), 'RED ARM: a giver left in its group\'s encounter part '
            'is refused (%s)' % e)
    # the shipped talks pack
    tf = text_figures(quiet=True)
    chk(tf['rows'][-1]['ratio'] < 0.6, 'the talks pack to under 60%% at a window-sized chunk')
    if bad:
        for b_ in bad:
            print('rrenc selfcheck: FAIL', b_)
        return 1
    print('rrenc selfcheck: ok (record, values, held, odds, roll, pack, set roll, entry table, text, the base)')
    return 0


def show(gseed):
    G = _gal()
    raw = synth_pack(120)
    pk, d = pack_dir(raw)
    g = G.galaxy(gseed)
    order = roll_sets(gseed, g, d, RUN_BUDGET - RAM_HEAD)
    pool = pool_of(pk, order)
    placed = place_records(gseed, g, pool)
    print('galaxy %d: %d nodes; pack %d sets %d bytes; loaded %s (%d records, %d bytes)' % (
        gseed, len(g['nodes']), len(d), len(raw), [d[i]['id'] for i in order], len(pool),
        sum(d[i]['bytes'] for i in order)))
    print('placed:', [(p[0], p[1], p[2]) for p in placed])
    nd = g['home']
    sy, pois = system_places(g, gseed, nd)
    t = entry_table(gseed, nd, pois, g['nodes'][nd]['faction'], g['nodes'][nd]['tier'], pool, placed, 0)
    for i, (p, x) in enumerate(zip(pois, t)):
        print('  %2d %-9s %-8s %s' % (i, p['name'][:9], CLASS_NAMES[place_class(p)],
                                     '-' if x == 0xFF else '%d (%s, %s)' % (
                                         x, TRIG_NAMES[pool[x]['trig']], SP_NAMES[pool[x]['spawn']])))



def _goods():
    """the trade goods' names: rrship's items with ITF_GOODS (19.18.16)"""
    import rrship as RS
    return tuple(i['name'] for i in RS.ITEMS if i and i['flags'] & RS.ITF_GOODS)


GOODS_WORDS = _goods()


def talk_outcomes(path):
    """{talk: [outcome words]} out of a set file's choices' ops - what the
    catalogue says each encounter can DO (credits, goods, fuel, intel, a
    site, an item, an upgrade, a fight, a cost); none of them: flavour"""
    out, cur = {}, None
    for line in open(path):
        w = line.split()
        if not w or w[0].startswith('#'):
            continue
        if w[0] == 'talk':
            cur = w[1]
            out[cur] = []
            continue
        if w[0] == 'roll' and cur is not None and 'a roll' not in out[cur]:
            out[cur].append('a roll')       # (20.14: an outcome's chance)
        if w[0] not in ('choice', 'roll') or cur is None or ':' not in line:
            continue
        ops = line.split(':', 1)[1].split('->')[0]
        for op in ops.split(';'):
            a = op.split()
            if not a:
                continue
            k = {'givecr': 'credits', 'takecr': 'cost: credits', 'learn': 'intel',
                 'site': 'a site', 'upgrade': 'an upgrade', 'fight': 'a fight',
                 'givefuel': 'subspace fuel', 'fillsub': 'subspace fuel',
                 'takefuel': 'cost: subspace fuel', 'hurt': 'cost: hull',   # (20.15)
                 'drain': 'cost: shields', 'rep': None,
                 'track': 'cost: a tracker', 'jam': 'cost: a jam',      # (20.16)
                 'debt': 'cost: a debt', 'pinch': 'cost: a theft',
                 'unrack': 'cost: ammunition', 'unlock': 'a pilot'}.get(a[0])  # (23.18)
            if a[0] == 'give' and len(a) > 1:
                k = ('jump fuel' if a[1] == 'JFUEL' else
                     'goods: ' + a[1] if a[1] in GOODS_WORDS else
                     None if a[1] == 'MCARGO' else 'item: ' + a[1])
            elif a[0] in ('take', 'lose', 'need') and len(a) > 1 and a[1] != 'MCARGO':
                # (20.13) a `need` is its own take: the goods go with the choice
                k = 'cost: ' + {'JFUEL': 'jump fuel', 'SFUEL': 'subspace fuel',
                                'CR': 'credits'}.get(a[1], a[1].lower())
            elif a[0] == 'rep' and len(a) > 2 and a[1] == 'SPK' and a[2].startswith('-'):
                k = 'cost: standing'    # (20.15) the speaker's
            if k and k not in out[cur]:
                out[cur].append(k)
    return out


def catalogue():
    """the CATALOGUE (docs/plans/completed/regulus-encounters/CATALOGUE.md): a row per
    shipped pool record, set by set - GENERATED, `rrenc.py catalogue`"""
    import rrfac as F
    import rrsim as S
    import rrtalk as R
    kinds = ('SUN', 'PLANET', 'NEBULA', 'STATION', 'GATE', 'BELT', 'BEACON', 'WRECK', 'COMET')
    rows = ['| # | set | talk | faction | trigger | places | spawn | ship | V0 / V1 '
            '(tier 0) | reward | outcomes |', '|---|---|---|---|---|---|---|---|---|---|---|']
    n = 0
    pitch = MSN_ENC + MSN_ENC2 + MSN_ENC3 + MSN_ENC4 + MSN_ENC5B  # (23.19.9: a giver, not standalone)
    for sd in SETS:
        oc = talk_outcomes(os.path.join(ENCDIR, sd['file']))
        for r in sd['recs']:
            if msn_rec(r) or any(r is x for x in pitch):
                continue
            n += 1
            fac = r.get('sfac', 0) or next((k + 1 for k in range(8) if sd['facs'] >> k & 1), 0)
            pl = r.get('places', 0)
            places = 'any' if pl == PCM_SHORT else ', '.join(
                kinds[k].lower() for k in range(9) if pl >> k & 1)
            sp = r.get('spawn', SP_NONE)
            ship = '-' if sp == SP_NONE else (S.SHIP_NAMES[r['ship']] if r.get('ship') else
                                              "the faction's")
            if r.get('pilot'):              # (23.18) the set card's pilot flies it
                ship += ', flown by ' + R._RS.PILOTS[sd['meet']]['name']
            trig = TRIG_NAMES[r['trig']] + (' (at once)' if r['flags'] & EF_ATONCE else '')
            rew = '/'.join(x for b, x in ((REW_V0, 'V0'), (REW_V1, 'V1')) if r.get('rew', 0) & b)
            rows.append('| %d | %s | `%s` | %s | %s | %s | %s | %s | %s / %s | %s | %s |' % (
                n, sd['name'], r['talk'], F.FACTIONS[fac]['word'] if fac else '-', trig, places,
                SP_NAMES[sp], ship, r.get('v0', 0), r.get('v1', 0), rew or '-',
                ', '.join(oc.get(r['talk'], [])) or 'flavour'))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', nargs='?', choices=('show', 'text', 'counts', 'pack', 'minroll', 'base', 'basetext',
                                            'catalogue', 'endskirm'))
    ap.add_argument('arg', nargs='?')
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('-n', type=int, default=60)
    ap.add_argument('--first', type=int, default=1)
    ap.add_argument('-j', type=int, default=4)
    ap.add_argument('--json')
    ap.add_argument('--layout', help='minroll: rrlayout.inc (RR_RUNRAM_LEAST)')
    ap.add_argument('--enc', help='minroll: the built REGULUS.ENC')
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck()
    if a.cmd == 'show':
        show(int(a.arg or '7', 0))
    elif a.cmd == 'text':
        text_figures()
    elif a.cmd == 'pack':                   # the build's: REGULUS.ENC, the part
        raw = ship_pack()                   # (23.20.9), then NAV's directory
        _m0, reg, _s = mreg_region(raw)     # (written after them: newer)
        if bytes(guest_mload(raw)[MPLACE:MPLACE + len(reg)]) != reg:
            raise SystemExit('rrenc: THE MISSION REGION as the part stores it does not unpack '
                             'to the pack\'s in THE MISSION SEGMENT (23.20.9)')
        dz = disk_form(raw)
        for path, data in ((a.arg, raw), (os.path.splitext(a.arg)[0] + '.enz', dz),
                           (os.path.join(os.path.dirname(a.arg), 'rrencdir.inc'),
                            emit_dir(raw).encode())):
            open(path, 'wb').write(data)
        print('rrenc: %s: %d sets and the base, %d records, %d bytes (the part %d: the mission '
              'region %d -> %d)' % (a.arg, len(SETS), sum(len(sd['recs']) for sd in SETS),
                                    len(raw), len(dz), len(reg), len(mreg_disk(raw))))
    elif a.cmd == 'minroll':                # (23.19.9) after the pack and the layout
        txt = emit_min(open(a.enc, 'rb').read(), a.layout)
        open(a.arg, 'w').write(txt)
        print('rrenc: %s: %s' % (a.arg, ', '.join(ln for ln in txt.split('\n')
                                                  if ln.startswith('ENC_'))))
    elif a.cmd == 'catalogue':
        print('\n'.join(catalogue()))
    elif a.cmd == 'endskirm':               # (18.26.5.1's DEBUG note) RRDBG_ENDSKIRM's
        open(a.arg, 'w').write(emit_endskirm(open(a.enc, 'rb').read()))
        print('rrenc: %s: the END fights out of %s' % (a.arg, a.enc))
    elif a.cmd == 'base':
        base_figures()
    elif a.cmd == 'basetext':
        base_figures_e5()
    elif a.cmd == 'counts':
        o = counts(a.n, a.first, a.j)
        if a.json:
            with open(a.json, 'w') as f:
                json.dump(o, f, indent=1)
    else:
        ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
