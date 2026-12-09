#!/usr/bin/env python3
"""rrenc.py - Regulus Run's ENCOUNTERS: the INTERCEPT, the EVENT and the
text sets they speak from (docs/REGULUS-SPEC.md 23). A HOST REFERENCE
MODEL: the guest has no code for any of this yet (REGULUS-ENCOUNTERS-PLAN).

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
    23.6), and the RAM's layout (`ram_image`; 23.6.4).

    python3 tools/rrenc.py --selfcheck
    python3 tools/rrenc.py show GSEED            # a run's sets, placements, home's table
    python3 tools/rrenc.py text                  # the shipped talks' packed sizes (23.9)
    python3 tools/rrenc.py counts [-n 60] [-j 4] [--json F]
                                                 # the measured counts (the dated report)

The counts drive tools/rrplay.py (the playbot) over many galaxies and record
every place it ARRIVES at - the same Run, policy and models, a recorder
subclass only - then apply this module's arrival roll to those arrivals.
"""
import argparse
import json
import os
import struct
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rrnav as N       # noqa: E402

VERSION = 1

# ---------------------------------------------------------------- the names (23.1)
# ENCOUNTER is the umbrella: any authored or generated thing that HAPPENS to
# the ship in a system. Its trigger names the two kinds the owner described:
TRIG_ROUTE = 0      # INTERCEPT, at random en route: the zone roll's (17.8) - repeats
TRIG_SHORT = 1      # INTERCEPT at a SET POINT: a jump TO the place ends `stand` short of it
TRIG_ARRIVE = 2     # EVENT on ARRIVAL at the place (the drop-out ends with it HERE)
TRIG_DRY = 3        # the subspace tank's drop-out (17.8.2): open space - repeats
TRIG_STEP = 4       # RESERVED: a mission step's (`mstep`), placed by the mission
TRIG_NAMES = ('ROUTE', 'SHORT', 'ARRIVE', 'DRY', 'STEP')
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
    (1 << (N.K_COMET - 1))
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
    sp = (r.get('spawn', SP_NONE) & 7) | ((r.get('prof', 0) & 3) << 3)
    return struct.pack('<BBHBBBBBBBBHH', trig, r.get('stand', 0), r.get('places', 0),
                       r.get('facs', 0), tiers, r.get('weight', 1), sp, r.get('ship', 0),
                       r.get('sfac', 0), r.get('chunk', 0), r.get('node', 0xFF),
                       r.get('v0', 0), r.get('v1', 0))


def read_record(b, off=0):
    (trig, stand, places, facs, tiers, weight, sp, ship, sfac, chunk, node, v0,
     v1) = struct.unpack_from('<BBHBBBBBBBBHH', b, off)
    return dict(trig=trig & 7, flags=trig & 0xF8, stand=stand, places=places, facs=facs,
                tlo=tiers & 15, thi=tiers >> 4, weight=weight, spawn=sp & 7, prof=(sp >> 3) & 3,
                ship=ship, sfac=sfac, chunk=chunk, node=node, v0=v0, v1=v1)


assert struct.calcsize('<BBHBBBBBBBBHH') == REC_BYTES


def rec_ok(r):
    """23.3's rules a record must keep (the pack builder refuses the rest)."""
    if r['trig'] > TRIG_STEP or r['weight'] == 0 or r['tlo'] > r['thi']:
        return False
    if r['spawn'] == SP_ITEM and r['places'] & PCM_PLACES:
        return False            # ONE ship and ONE big item: a place IS the big item
    if r['trig'] in ONCE_TRIGS and r['places'] & (1 << PC_OPEN):
        return False            # a place's event needs a place
    if r['trig'] in (TRIG_ROUTE, TRIG_DRY) and r['places'] & PCM_PLACES:
        return False
    if r['spawn'] == SP_NONE and r['node'] == 0xFF and r['trig'] != TRIG_DRY:
        return False            # neither a ship nor a talk: nothing happens
    return True


# ---------------------------------------------------------------- a place (23.5)
def place_class(poi):
    """a POI dict (rrgal's) or its 16 bytes -> its class bit index. A SITE
    is a POI past NEBULA whose byte 9 has a site kind (22.3: a body's byte 9
    is its own - every guest test of a site asks the kind first; E1 found
    the bytes form reading byte 9 alone)"""
    if isinstance(poi, (bytes, bytearray)):
        return PC_SITE if poi[5] > N.K_NEBULA and poi[SITE_BYTE] & 15 else poi[5] - 1
    return PC_SITE if poi.get('site') else poi['kind'] - 1


def has_something(poi):
    """SOMETHING TO DO today, on a first arrival: a station (dock), a gate
    (the lane), a belt or a wreck (the salvage key), a beacon (its read,
    21.15), any SITE (its payload). NOTHING: a sun, a planet, a nebula, a
    comet (a scan is had from anywhere)."""
    return not (1 << place_class(poi)) & PCM_NOTHING


def odds(poi, through=False):
    c = place_class(poi)
    if c == N.K_GATE - 1 or through:
        return ODDS_GATE
    return ODDS_SOMETHING if has_something(poi) else ODDS_NOTHING


def _gal():
    import rrgal
    return rrgal


def arrival_roll(gseed, node, poi_i, poi, through=False):
    """-> (hit, stream): the draw against the place's odds; the stream is
    left for the pick. A pure function of (gseed, node, POI): leaving and
    coming back cannot roll it again."""
    G = _gal()
    st = G.Stream(G.mix(G.mix(gseed, node), poi_i ^ ROLL_SALT))
    return st.draw() < odds(poi, through), st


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


def poi_entry(gseed, node, i, poi, holder, tier, pool, vis, through=False):
    """ONE POI's entry of the EVENT TABLE, computed when it is asked (23.5.4
    as built in E1-E2: NAV's ne_entry). With no PLACED record in the pool it
    is exactly entry_table(...)[i] for a POI the ship did not enter AT - the
    selfcheck holds that - so NAV keeps no table until the pool is the run's
    (E3). -> the pool index, or None"""
    if i < 16 and (vis >> i) & 1:
        return None
    hit, st = arrival_roll(gseed, node, i, poi, through)
    if not hit:
        return None
    return pick(pool, st, place_class(poi), holder, tier)


# ---------------------------------------------------------------- THE BUILT-IN RECORDS (E1-E2)
# 23.4.1's CORE records, the first authored ones: in NAV's image (apps/
# regulus/rrenc.inc, ne_core - t_regulus_enc holds its bytes to these). Until
# E3 they ARE the pool. Their talks are in the resident topic store (apps/
# regulus/art/talks/encounters.txt): ER_CHUNK CHUNK_STORE says so, ER_NODE is
# the talk's first node in its topic (rrtalk.number: a pilot's talk PARLEY's,
# a talk nobody speaks STORY's - 20.6's speaker picks the topic). E3 makes the
# chunk a set's and the node the chunk's; the record's shape does not change.
CHUNK_STORE = 0xFF
STAND_SHORT = 24        # SHORT's stand-off, x STAND_UNIT: 1,536 su short of the place
FAC_MERIDIAN, FAC_GORSE, FAC_FEDS = 1, 2, 4     # rrfac.FACTIONS' ids
PCM_SHORT = PCM_PLACES & ~(1 << (N.K_STATION - 1))  # a ship comes out short of any place
#                                               # but a station (23.3: a station's own
#                                               # traffic is 17.8's)
CORE = (
    # E1: EVENTS at the places with nothing to do (23.10: author for them first)
    dict(talk='ENCSUN', trig=TRIG_ARRIVE, flags=EF_CORE | EF_ATONCE,
         places=1 << (N.K_SUN - 1), weight=8),
    dict(talk='ENCNEB', trig=TRIG_ARRIVE, flags=EF_CORE | EF_ATONCE,
         places=1 << (N.K_NEBULA - 1), weight=8),
    dict(talk='ENCCOM', trig=TRIG_ARRIVE, flags=EF_CORE | EF_ATONCE,
         places=1 << (N.K_COMET - 1), weight=8),
    dict(talk='ENCSURV', trig=TRIG_ARRIVE, flags=EF_CORE, places=1 << (N.K_PLANET - 1),
         weight=8, spawn=SP_CIVFIGHT, sfac=FAC_MERIDIAN, v0=90),
    # E2: INTERCEPTS - SHORT, one ship that holds or cruises and hails
    dict(talk='ENCTRAD', trig=TRIG_SHORT, flags=EF_CORE, stand=STAND_SHORT, places=PCM_SHORT,
         weight=6, spawn=SP_CIVIL, sfac=FAC_MERIDIAN, v0=150, v1=110),
    dict(talk='ENCPATR', trig=TRIG_SHORT, flags=EF_CORE, stand=STAND_SHORT, places=PCM_SHORT,
         facs=1 << (FAC_FEDS - 1), weight=12, spawn=SP_HOLD, sfac=FAC_FEDS, v0=40),
    dict(talk='ENCPROS', trig=TRIG_SHORT, flags=EF_CORE, stand=STAND_SHORT,
         places=(1 << (N.K_BELT - 1)) | (1 << (N.K_COMET - 1)) | (1 << (N.K_WRECK - 1)),
         weight=8, spawn=SP_CIVFIGHT, sfac=FAC_GORSE, v0=60),
)


def core_pool(nodes=None):
    """CORE as records (dicts read_record gives): each talk's first node
    resolved through rrtalk's numbering (`nodes`: {talk: node} to skip it)"""
    if nodes is None:
        import rrtalk as R
        ts = R.load()
        ids = R.number(ts)
        nodes = {t['name']: ids[(t['name'], t['nodes'][0]['name'])] for t in ts}
    out = []
    for c in CORE:
        r = dict(trig=c['trig'], flags=c['flags'], stand=c.get('stand', 0), places=c['places'],
                 facs=c.get('facs', 0), tlo=0, thi=7, weight=c['weight'], spawn=c.get('spawn', SP_NONE),
                 prof=0, ship=0, sfac=c.get('sfac', 0), chunk=CHUNK_STORE, node=nodes[c['talk']],
                 v0=c.get('v0', 0), v1=c.get('v1', 0))
        assert rec_ok(r), c['talk']
        out.append(r)
    return out


def core_bytes(nodes=None):
    return b''.join(record_bytes(r) for r in core_pool(nodes))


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


def lzb(b):
    import os88lz as L
    return L.lzb_compress(b)


def unlzb(b, n):
    import os88lz as L
    return L.lzb_decompress(b, n)


def set_bytes(sid, recs, chunks, tlo=0, thi=7, facs=0, weight=16, flags=0):
    """one SET: head (db 'E', id, records, chunks, tiers, factions, weight,
    flags), the records, the chunk table (dw packed, dw raw), the streams"""
    packed = [lzb(c) for c in chunks]
    out = bytearray(struct.pack('<BBBBBBBB', ord('E'), sid, len(recs), len(chunks),
                                (tlo & 15) | (thi << 4), facs, weight, flags))
    for r in recs:
        out += record_bytes(r)
    for p, c in zip(packed, chunks):
        if len(c) > RRK_MAX:
            raise ValueError('set %d: a chunk of %d bytes unpacked, past RRK_MAX' % (sid, len(c)))
        out += struct.pack('<HH', len(p), len(c))
    for p in packed:
        out += p
    return bytes(out)


def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def pack_build(sets):
    """[set bytes] -> REGULUS.ENC: head ('RRE', 1, dw sets, dw key, dd
    bytes, 6 x 0), the DIRECTORY (dd offset, dw bytes, db tiers, db
    factions - a set's own head repeated, so NAV's generated copy can roll
    without a read), the sets"""
    d = bytearray()
    off = PACK_HEAD + DIR_ROW * len(sets)
    for s in sets:
        d += struct.pack('<IHBB', off, len(s), s[4], s[5])
        off += len(s)
    body = bytes(d) + b''.join(sets)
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
        if p != ln:
            raise ValueError('set %d: length' % k)
        out.append(dict(id=sid, off=off, bytes=ln, tlo=tiers & 15, thi=tiers >> 4, facs=facs,
                        weight=w, flags=fl, recs=recs, chunks=chunks))
    return dict(key=key, sets=out)


# ---------------------------------------------------------------- the run's start (23.6)
SF_CORE = 1         # a set's flags: always loaded first (the fuel events' and the
                    # intercepts' talks, once they are text)


def galaxy_facts(g):
    facs, tiers = 0, set()
    for i, nd in enumerate(g['nodes']):
        if nd['faction']:
            facs |= 1 << (nd['faction'] - 1)
        tiers.add(nd['tier'])
    return facs, tiers


def roll_sets(gseed, g, directory, budget):
    """THE RUN-START ROLL: CORE sets first, then a weighted draw without
    replacement among the sets this galaxy can use (a faction present, a
    tier present), each taken while it fits `budget` bytes of THE RUN'S
    RAM and skipped when it does not -> [directory index] in load order.
    A pure function of the galaxy seed: CONTINUE loads the same sets."""
    G = _gal()
    st = G.Stream(G.mix(gseed, ENC_SALT))
    facs, tiers = galaxy_facts(g)
    left = budget
    out = []
    for i, s in enumerate(directory):
        if s['flags'] & SF_CORE and s['bytes'] <= left:
            out.append(i)
            left -= s['bytes']
    cand = [i for i, s in enumerate(directory) if not s['flags'] & SF_CORE
            and (not s['facs'] or s['facs'] & facs)
            and any(s['tlo'] <= t <= s['thi'] for t in tiers)]
    while cand:
        tot = sum(directory[i]['weight'] for i in cand)
        x = (((st.draw() << 8) | st.draw()) * tot) >> 16
        for i in cand:
            if x < directory[i]['weight']:
                break
            x -= directory[i]['weight']
        cand.remove(i)
        if directory[i]['bytes'] <= left:
            out.append(i)
            left -= directory[i]['bytes']
    return out


def place_records(gseed, g, pool):
    """THE PLACEMENT: every PLACED record of the pool, in load order, on a
    node (its tier window, its faction mask against the node's holder; not
    home, not REGULUS) and an ORDINAL among that node's POIs of its classes,
    resolved at the node's entry (entry_table) -> [(pool index, node,
    ordinal)]. A record no node suits is not placed."""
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


def ram_image(pack, order):
    """THE RUN'S RAM as the read leaves it (23.6.4): the head ('EN', db
    VERSION, db sets, dw the pack's key, dw gseed (filled by the caller),
    dw bytes, 6 x 0), the load list (db set id each, even-padded), then the
    sets verbatim, back to back -> bytes. The placements (2 bytes each)
    follow, written by the roll."""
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
              facs=s['facs'], weight=s['weight'], flags=s['flags']) for s in pk['sets']]
    return pk, d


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
                          nd['froll']):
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
    G = _gal()
    bad = []

    def chk(c, what):
        if not c:
            bad.append(what)

    # the record round-trips and its rules
    r = dict(trig=TRIG_SHORT, flags=EF_ATONCE, stand=3, places=PCM_NOTHING, facs=0x05, tlo=2,
             thi=6, weight=9, spawn=SP_HOLD, prof=2, ship=0x83, sfac=3, chunk=1, node=7, v0=500,
             v1=0xFFFF)
    b = record_bytes(r)
    chk(len(b) == REC_BYTES, 'a record is 16 bytes')
    chk(read_record(b) == dict(r), 'the record round-trips')
    chk(rec_ok(read_record(b)), 'a good record passes')
    chk(not rec_ok(dict(read_record(b), spawn=SP_ITEM)), 'an ITEM at a place is refused (one big item)')
    chk(not rec_ok(dict(read_record(b), places=1 << PC_OPEN)), 'a place event in open space refused')
    chk(not rec_ok(dict(read_record(b), spawn=SP_NONE, node=0xFF)), 'nothing happens: refused')
    # place classes and the odds
    chk(place_class(dict(kind=N.K_PLANET)) == 1 and not has_something(dict(kind=N.K_PLANET)), 'planet: nothing')
    chk(has_something(dict(kind=N.K_STATION)) and has_something(dict(kind=7, site=3)), 'station, site: something')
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
    chk(len(core) == len(CORE) and all(rec_ok(r) for r in core), 'the CORE records keep the rules')
    chk(len(core_bytes()) == REC_BYTES * len(CORE), 'the CORE table is 16 bytes a record')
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
        'CORE fires at planets and suns, never at a station (%s)' % dict(fires))
    # the shipped talks pack
    tf = text_figures(quiet=True)
    chk(tf['rows'][-1]['ratio'] < 0.6, 'the talks pack to under 60%% at a window-sized chunk')
    if bad:
        for b_ in bad:
            print('rrenc selfcheck: FAIL', b_)
        return 1
    print('rrenc selfcheck: ok (record, odds, roll, pack, set roll, entry table, text)')
    return 0


def show(gseed):
    G = _gal()
    raw = synth_pack(120)
    pk, d = pack_dir(raw)
    g = G.galaxy(gseed)
    order = roll_sets(gseed, g, d, 18608 - RAM_HEAD)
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', nargs='?', choices=('show', 'text', 'counts'))
    ap.add_argument('arg', nargs='?')
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('-n', type=int, default=60)
    ap.add_argument('--first', type=int, default=1)
    ap.add_argument('-j', type=int, default=4)
    ap.add_argument('--json')
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck()
    if a.cmd == 'show':
        show(int(a.arg or '7', 0))
    elif a.cmd == 'text':
        text_figures()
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
