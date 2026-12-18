#!/usr/bin/env python3
"""rrmsn.py - Regulus Run's MISSIONS (REGULUS-SPEC 24): the reference.

A MISSION is a chain of STEPS a giver hands out: a HEADER record (trigger
5) and its STEP records (trigger 4) in a SET of REGULUS.ENC, packed by
tools/rrenc.py. This module is the NORMATIVE model of everything about
them that is not a talk's bytes:

  * the records (24.2): header_bytes / step_bytes / read_header /
    read_step, and the PACK'S RULES (check_mission) rrenc.build_set runs;
  * the RUN'S STATE (24.3): the 80-byte RRRN_MSN block - the LOG of seven
    10-byte entries, STANDING, the flags - as a bytearray (Log);
  * PLACEMENT (24.4): a step's node by MS_WHERE, forward along the run
    and rarely BACKWARD at BACK_MULT the pay; the ORDINAL; the draw;
  * PAY (24.8): scale() is THE one tier rule (x (4 + tier) / 4) the guest's
    ms_scale implements and the encounters' tier scaling shares; pay()
    the seeded randomness inside the tier, fixed at acceptance;
  * the endings (24.7), the lanes, the BOARD (24.9) and STANDING (24.10);
  * the log page's rows (24.13).

Usage:
  rrmsn.py --selfcheck          the laws, and red arms that must fail
  rrmsn.py --emit DIR           rrmsngen.inc: the equates and the RIVAL table
  rrmsn.py --show [SEED]        a galaxy's board at home, and the five placed
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rrfac    # noqa: E402

# ---------------------------------------------------------------- the records (24.2)
TRIG_STEP, TRIG_MISSION = 4, 5
EF_PLACED, EF_ATONCE = 0x08, 0x10
REC_BYTES = 16
NAME_BYTES = 16                 # (24.2.2) a header's name, space-padded, at the set's end
BOARD_ELIG = 64                 # (24.9, 23.19.5) the board's eligible headers at
                                # most, the first in pool order (STN's ST_BELN)
WEIGHT_MAX = 127                # (24.9, 23.19.9) a header's MD_WEIGHT at most: STN's
                                # board list keeps it in a byte beside 80h CROSS
                                # (rrtalk.inc st_bel), the pool index a byte of its own
SF_MSN = 0x04                   # a set's flags: it holds headers (and the names)
MAX_STEPS = 6
G_STATION = 1 << 3              # MD_GIVERS: offered on a BOARD (the STATION class bit)
PC_STATION = 1 << 3             # a DOCK step's places

# the TYPES (24.2.1): the log's verb, the board's letter
TYPES = {0: ('GO', '*'), 1: ('DELIVER', 'D'), 2: ('FETCH', 'F'), 3: ('HUNT', 'H'),
         4: ('MEET', 'M'), 5: ('REFUEL', 'R'), 6: ('GO', 'C'), 7: ('SCAN', 'S')}
TYPE_IDS = {'DELIVER': 1, 'FETCH': 2, 'HUNT': 3, 'MEET': 4, 'REFUEL': 5, 'CHAIN': 6,
            'SCAN': 7, 'END': 0}       # (END: REGULUS-SPEC 25.4's END MISSION, GO)

SC_CROSS, SC_DRY, SC_TRUSTED = 1, 2, 4      # MD_SCOPE

MS_ARRIVE, MS_DOCK = 0, 0xFF                # MS_KIND: 1..127 SHORT (x 64 su)
MF_SITE, MF_ANY, MF_KILL, MF_GONE = 1, 2, 4, 8
MF_FIXED = 0x10                 # (25.4) an END MISSION's step: MS_MODEL is a REGULUS POI
SFAC_RIVAL, SFAC_GIVER = 0xFF, 0xFE

# MS_WHERE: rel << 5 | arg (24.4.1)
W_HERE, W_NEAR, W_FACTION, W_GOAL, W_GIVER, W_RIVAL = 0, 1, 2, 3, 6, 7
WHERE_NAMES = {'here': W_HERE, 'near': W_NEAR, 'faction': W_FACTION, 'goal': W_GOAL,
               'giver': W_GIVER, 'rival': W_RIVAL}

# the header and the step as 23.3's frame: off 0 trigger, 1, 2 (dw), 4 .. 9,
# 10 chunk, 11 node, 12 V0, 14 V1
_FMT = '<BBHBBBBBBBBHH'
assert struct.calcsize(_FMT) == REC_BYTES


def header_bytes(h):
    """24.2's HEADER: dict(steps, type, givers, facs, tlo, thi, weight,
    limit, scope, rival, chunk, node, v0, v1) -> 16 bytes"""
    return struct.pack(_FMT, TRIG_MISSION, (h['steps'] & 7) | (h['type'] & 7) << 4,
                       h.get('givers', 0), h.get('facs', 0),
                       (h.get('tlo', 0) & 15) | (h.get('thi', 7) & 15) << 4,
                       h.get('weight', 0), h.get('limit', 0), h.get('scope', 0),
                       h.get('rival', 0), h.get('chunk', 0), h.get('node', 0xFF),
                       h.get('v0', 0), h.get('v1', 0))


def read_header(b, off=0):
    (t, st, givers, facs, tiers, w, lim, scope, rival, chunk, node, v0,
     v1) = struct.unpack_from(_FMT, b, off)
    return dict(trig=t & 7, flags=t & 0xF8, steps=st & 7, type=(st >> 4) & 7, givers=givers,
                facs=facs, tlo=tiers & 15, thi=tiers >> 4, weight=w, limit=lim, scope=scope,
                rival=rival, chunk=chunk, node=node, v0=v0, v1=v1)


def step_bytes(s):
    """24.2's STEP: dict(kind, places, where, mflags, model, spawn, prof,
    ship, sfac, chunk, node, v0, v1, atonce, pilot) -> 16 bytes (`pilot`:
    ER_SPAWN bit 7, ERS_PILOT - the MEETING set's pilot flies it, 23.18)"""
    sp = (s.get('spawn', 0) & 7) | (s.get('prof', 0) & 3) << 3 | (0x80 if s.get('pilot') else 0)
    return struct.pack(_FMT, TRIG_STEP | (EF_ATONCE if s.get('atonce') else 0), s['kind'],
                       s.get('places', 0), s['where'], s.get('mflags', 0), s.get('model', 0),
                       sp, s.get('ship', 0), s.get('sfac', 0), s.get('chunk', 0),
                       s.get('node', 0xFF), s.get('v0', 0), s.get('v1', 0))


def read_step(b, off=0):
    (t, kind, places, where, mf, model, sp, ship, sfac, chunk, node, v0,
     v1) = struct.unpack_from(_FMT, b, off)
    return dict(trig=t & 7, flags=t & 0xF8, kind=kind, places=places, where=where,
                mflags=mf, model=model, spawn=sp & 7, prof=(sp >> 3) & 3, pilot=sp >> 7,
                ship=ship,
                sfac=sfac, chunk=chunk, node=node, v0=v0, v1=v1)


def where_byte(spec):
    """'near 2' | 'faction GORSE' | 'giver' | 'giver dock' | 'here' | 'goal'
    | 'rival' -> MS_WHERE"""
    w = spec.split()
    rel = WHERE_NAMES[w[0]]
    arg = 0
    if rel == W_NEAR:
        arg = int(w[1])
        assert 1 <= arg <= 31
    elif rel == W_FACTION:
        arg = facid(w[1])
    elif rel == W_GIVER and len(w) > 1:
        assert w[1] == 'dock'
        arg = 1
    return rel << 5 | arg


def facid(word):
    import rrtalk
    return rrtalk.FACWORDS[word.upper()]


def names_bytes(names):
    """(24.2.2) the names at a set's END, in REVERSE: the k-th header's at
    end - 16 x (k + 1)"""
    out = b''
    for n in reversed(names):
        b = n.encode('ascii')
        assert 1 <= len(b) <= NAME_BYTES and all(32 <= x < 96 for x in b), n
        out += b.ljust(NAME_BYTES, b' ')
    return out


def name_of(set_bytes, k):
    e = len(set_bytes) - NAME_BYTES * (k + 1)
    return set_bytes[e:e + NAME_BYTES].decode('ascii').rstrip()


# ---------------------------------------------------------------- the pack's rules
def _talk_covers(t, ends=('mstep',)):
    """(decision 7) every way from the talk's start to END passes an
    `mstep` (or any op in `ends`: 24.6.1's KILL step lets a `fight` end a
    way too): -> None, or the first node an uncovered END is reached from.
    Every choice, and a ROLL's every outcome (rrtalk.variants: the choice's
    ops then that outcome's, to that outcome's node) - not outcome 1 alone"""
    import rrtalk
    names = {nd['name']: nd for nd in t['nodes']}
    seen, todo = set(), [t['nodes'][0]['name']]
    while todo:
        x = todo.pop()
        if x in seen or x == 'END':
            continue
        seen.add(x)
        for c in [v for c0 in names[x]['choices'] for v in rrtalk.variants(c0)]:
            if any(n in ends for n, _ in c['ops']):
                continue
            if c['to'] == 'END':
                return x
            todo.append(c['to'])
            todo += [v[1] for n, v in c['ops'] if n == 'branch']
        if t['esc'] == 'end':
            return x                    # Esc ends it with no mstep
    return None


def _site_near(nm, m, st, byname):
    """(24.9, 24.11; the owner, 2026-12-12: "the camera is not at ALRIS") a
    SITE step's {PLACE} is the body its site is placed NEAR (22.6) or, off
    HERE's node, the node: never `AT {PLACE}` in a talk that places it - the
    offer for step 1, any talk with its `mstep S` -> [problem]"""
    import rrtalk
    sites = {k + 1 for k, s in enumerate(st) if s.get('mflags', 0) & MF_SITE}
    at = b'AT ' + bytes([rrtalk.T_PLACE])
    bad = []
    for t in byname.values():
        n = {1} if t['name'] == m.get('offer') else set()
        n |= {v[0] for nd in t['nodes'] for c0 in nd['choices'] for c in rrtalk.variants(c0)
              for o, v in c['ops'] if o == 'mstep'}
        if t['name'] != m.get('offer') and t['name'] not in {s.get('talk') for s in st}:
            continue
        for k in sorted(n & sites):
            for nd in t['nodes']:
                if any(at in p for p in nd['paras']):
                    bad.append('%s: talk %s node %s: step %d is a SITE - NEAR {PLACE}, not AT'
                               % (nm, t['name'], nd['name'], k))
    return bad


def check_mission(m, talks):
    """the pack's rules (24.2) for one mission source dict (rrenc's MSNS
    form) against its set's talks -> [problem]"""
    bad = []
    nm = m.get('name', '')
    byname = {t['name']: t for t in talks}
    if not nm or len(nm) > NAME_BYTES:
        bad.append('a header has a NAME of 1..16 cells (%r)' % nm)
    st = m.get('steps', [])
    if not 1 <= len(st) <= MAX_STEPS:
        bad.append('%s: 1..%d steps' % (nm, MAX_STEPS))
    if m.get('flags', 0) & EF_PLACED:
        bad.append('%s: EF_PLACED is the endgame\'s (M6)' % nm)
    if not 0 <= m.get('weight', 0) <= WEIGHT_MAX:
        bad.append('%s: a weight of 0..%d (the board keeps CROSS in its bit 7, 23.19.9)'
                   % (nm, WEIGHT_MAX))
    if m.get('offer') and m['offer'] not in byname:
        bad.append('%s: no offer talk %s' % (nm, m['offer']))
    for k, s in enumerate(st):
        rel = s['where'] >> 5
        if s.get('talk') not in byname:
            bad.append('%s: step %d has no talk (%s)' % (nm, k + 1, s.get('talk')))
            continue
        if s['kind'] == MS_DOCK and s.get('places', PC_STATION) != PC_STATION:
            bad.append('%s: step %d: a DOCK is at a STATION' % (nm, k + 1))
        if s['kind'] != MS_DOCK and not s.get('places'):
            bad.append('%s: step %d: no place classes (a SITE step\'s are where it waits '
                       'when the site table is full, 24.4.5)' % (nm, k + 1))
        if s.get('mflags', 0) & MF_SITE:
            if s['kind'] == MS_DOCK:
                bad.append('%s: step %d: a DOCK is no MISSION SITE' % (nm, k + 1))
            if s.get('model', 0) not in SITE_MODELS:
                bad.append('%s: step %d: a MISSION SITE\'s model %d is not one of %r (drawn at '
                           'or under the station\'s cost, 18.7)' % (nm, k + 1, s.get('model', 0),
                                                                     SITE_MODELS))
        if s['kind'] != MS_DOCK and s.get('places', 0) & (1 << 10):
            bad.append('%s: step %d: an OPEN place' % (nm, k + 1))
        if k and st[k - 1].get('mflags', 0) & (MF_KILL | MF_GONE) and rel not in (W_GIVER, W_HERE):
            bad.append('%s: step %d follows a KILL/GONE step: WHERE giver or here' % (nm, k + 1))
        if s['kind'] != MS_DOCK and not s.get('mflags', 0) & (MF_KILL | MF_GONE):
            t = byname[s['talk']]
            x = _talk_covers(t)
            if x is not None and not t.get('failend'):
                bad.append('%s: step %d: talk %s reaches END from %s without an mstep '
                           '(write failend to mean it)' % (nm, k + 1, t['name'], x))
        if s['kind'] == MS_DOCK and any(o == 'mstep' and v == [MSTEP_OPEN]
                                        for nd in byname[s['talk']]['nodes'] for c0 in nd['choices']
                                        for o, v in c0['ops']):
            bad.append('%s: step %d: a DOCK talk\'s `mstep open` - its step is open already, and '
                       'unFIRED the dock opens it again at once (24.11.1, 24.6)' % (nm, k + 1))
        if s.get('mflags', 0) & (MF_KILL | MF_GONE) and not s.get('spawn'):
            bad.append('%s: step %d: KILL/GONE needs a ship' % (nm, k + 1))
        bad += _fight_won(nm, k, s, byname.get(s.get('talk')))
    bad += _route(nm, st)
    bad += _paid_at_end(nm, st, byname)
    bad += _site_near(nm, m, st, byname)
    bad += _scope_bad(nm, m, st)
    bad += ['%s: step %d: FIXED is the END MISSIONS\' (25.4)' % (nm, k + 1)
            for k, s in enumerate(st) if s.get('mflags', 0) & MF_FIXED]
    return bad


def _fight_won(nm, k, s, t):
    """(24.6.1) A FIGHT MUST BE WON TO MOVE ON: a step whose talk can reach
    a `fight` (any choice, any ROLL outcome) is KILL, never GONE - a GONE
    step moved on when its ship merely left; no choice of a KILL step's
    talk both steps and fights; every way through a KILL step's talk to END
    passes an `mstep` or a `fight`, unless the talk says `failend` (a
    peaceful ending left waiting for a ship that leaves is a FAILURE)"""
    import rrtalk
    if t is None or s['kind'] == MS_DOCK:
        return []
    out = []
    cs = [c for nd in t['nodes'] for c0 in nd['choices'] for c in rrtalk.variants(c0)]
    fights = [c for c in cs if any(n == 'fight' for n, _ in c['ops'])]
    fl = s.get('mflags', 0)
    if fights and not fl & MF_KILL:
        out.append('%s: step %d: talk %s can end in a fight that moves the mission on unwon '
                   '- a fight must be WON: KILL, not %s (24.6.1)'
                   % (nm, k + 1, t['name'], 'GONE' if fl & MF_GONE else 'no ship flag'))
    if fl & MF_KILL:
        if any(any(n == 'mstep' for n, _ in c['ops']) for c in fights):
            out.append('%s: step %d: talk %s steps the mission on AND fights in one choice '
                       '(24.6.1)' % (nm, k + 1, t['name']))
        x = _talk_covers(t, ('mstep', 'fight'))
        if x is not None and not t.get('failend'):
            out.append('%s: step %d: talk %s ends in peace from %s without an mstep - the KILL '
                       'step then FAILS when the ship leaves (an mstep, or failend to mean it, '
                       '24.6.1)' % (nm, k + 1, t['name'], x))
    return out


# ---------------------------------------------------------------- THE END MISSIONS (25.4, 25.5, 25.8)
REG_POIS = ('REGULUS', 'LASTPORT', 'WAYMARK', 'KEYSTONE', 'QUARRY', 'TAILINGS', 'SPALL')
REG_SPHERE = 0                  # (25.8, 18.26.4's RG_FINAL: the run is WON there)
REG_KINDS = None                # (rrnav.REGULUS_BODY's kinds, read on first use)
REG_INSIDE = None               # ...and the bodies inside the swarm's stand
# THE END ROSTERS (REGULUS-SPEC 26.18, 2026-12-14; were HARD_SHIPS, the
# tier-7 heavies): an END fight's ship byte carries SPAWN_END (rrsim: the END
# TIER S, its row's own profile) and an ENEMY row; a pilot's END flies at most
# END_HEAVY HEAVY hulls - a row of the gunship's profile (1: it stands off and
# circles; rrsim.ENEMY_SHIPS) - and its LAST fight, the ace, is not one
END_SHIP = 0x40                 # (rrsim.SPAWN_END)
END_FIGHTS = 3                  # an end mission's END fights at least
END_HEAVY = 1
SP_FIGHT, SP_HOLD = 1, 2        # (rrenc's spawn kinds)


def _reg_kinds():
    global REG_KINDS, REG_INSIDE
    if REG_KINDS is None:
        import rrnav
        REG_KINDS = [q['kind'] for q in rrnav.REGULUS_BODY['pois']]
        REG_INSIDE = {i for i, q in enumerate(rrnav.REGULUS_BODY['pois'])
                      if q.get('parent') == REG_SPHERE}
        assert [q['name'] for q in rrnav.REGULUS_BODY['pois']] == list(REG_POIS)
        assert rrnav.REG_FINAL == REG_SPHERE
    return REG_KINDS


def hard_fight(s):
    """an END MISSION step that is an END fight (26.18): a FIGHT or HOLD whose
    ship byte carries END_SHIP and names an enemy row"""
    import rrsim
    sh = s.get('ship', 0)
    return (s.get('spawn', 0) in (SP_FIGHT, SP_HOLD) and bool(sh & END_SHIP)
            and (sh & rrsim.SPAWN_CMASK) < rrsim.ENEMY_N)


def heavy_fight(s):
    """(26.18) an END fight of a HEAVY hull: its row flies profile 1"""
    import rrsim
    return hard_fight(s) and rrsim.ENEMY_SHIPS[rrsim.SHIP_NAMES[
        s['ship'] & rrsim.SPAWN_CMASK]]['profile'] == 1


def _has_mstep(t):
    import rrtalk
    return any(n == 'mstep' for nd in t['nodes'] for c0 in nd['choices']
               for c in rrtalk.variants(c0) for n, _ in c['ops'])


def check_end(m, talks):
    """(25.5, 25.8) an END MISSION's pack rules -> [problem]: ONE header of
    type END (0), no givers, weight 0, scope cross, no lane limit; step 1
    `goal` ARRIVE at a GATE; steps 2..n `here` + MF_FIXED at a REGULUS body
    (MS_MODEL < 7) of its class; no SITE, GONE, cargo, DOCK, `mstep fail`
    or `failend`; no ship at the beacon (but SHORT of it) or a station. A
    step with a ship is a FIGHT that must be WON: MF_KILL, and its talk
    holds no `mstep` (the kill moves it on, 25.8); a step with none covers
    an mstep on every path (24.2). END_FIGHTS hard fights at least. THE
    END IS THE SPHERE: the last step FIXED at REGULUS, an ARRIVE with no
    ship, its talk ending `mstep done`; REGULUS nowhere before it but the
    step just before, and then only as a SHORT (the approach's guard);
    consecutive steps at different bodies but for that pair; and the body
    before the REGULUS steps outside the swarm's stand (not KEYSTONE or
    SPALL: a jump from there to the star goes nowhere)"""
    import rrtalk
    import rrnav as N
    bad = []
    nm = m.get('name', '')
    byname = {t['name']: t for t in talks}
    st = m.get('steps', [])
    if not nm or len(nm) > NAME_BYTES:
        bad.append('a header has a NAME of 1..16 cells (%r)' % nm)
    if m.get('type') != 'END' or m.get('givers') or m.get('weight') or m.get('limit') \
            or m.get('scope', 0) != SC_CROSS or m.get('offer'):
        bad.append('%s: an END MISSION is type END, no givers, no offer, weight 0, limit 0, '
                   'scope cross (25.5)' % nm)
    if not 3 <= len(st) <= MAX_STEPS:
        bad.append('%s: 3..%d steps - the gate, the work, REGULUS (25.5)' % (nm, MAX_STEPS))
        return bad
    kinds = _reg_kinds()
    if st[0]['where'] != W_GOAL << 5 or st[0]['kind'] != MS_ARRIVE \
            or st[0].get('places') != 1 << (N.K_GATE - 1) or st[0].get('mflags', 0) & MF_FIXED:
        bad.append('%s: step 1 is `goal` ARRIVE at a GATE - into REGULUS (25.4)' % nm)
    fights, bodies = 0, [None]          # (bodies[k + 1]: step k's body)
    n = len(st)
    for k, s in enumerate(st):
        t = byname.get(s.get('talk'))
        if t is None:
            bad.append('%s: step %d has no talk (%s)' % (nm, k + 1, s.get('talk')))
            bodies.append(None)
            continue
        fl = s.get('mflags', 0)
        if fl & (MF_SITE | MF_GONE) or s.get('cargo') or t.get('failend'):
            bad.append('%s: step %d: no SITE, GONE, cargo or failend in an END MISSION '
                       '(25.5)' % (nm, k + 1))
        ops = [o for nd in t['nodes'] for c0 in nd['choices'] for c in rrtalk.variants(c0)
               for o, v in c['ops'] if o == 'mstep' and v == [255]]
        if ops:
            bad.append('%s: step %d: `mstep fail` - an END MISSION cannot fail (25.5)' % (nm, k + 1))
        if s['kind'] == MS_DOCK:
            bad.append('%s: step %d: no DOCK in an END MISSION (an ARRIVE at the station)'
                       % (nm, k + 1))
        if s.get('spawn'):
            if not fl & MF_KILL:
                bad.append('%s: step %d: a fight that moves on unwon - a ship\'s step is KILL '
                           '(25.8)' % (nm, k + 1))
            if _has_mstep(t):
                bad.append('%s: step %d: talk %s steps the mission on before the fight is won '
                           '(no mstep in a KILL step\'s talk, 25.8)' % (nm, k + 1, t['name']))
        else:
            if fl & MF_KILL:
                bad.append('%s: step %d: KILL needs a ship' % (nm, k + 1))
            x = _talk_covers(t)
            if x is not None:
                bad.append('%s: step %d: talk %s reaches END from %s without an mstep'
                           % (nm, k + 1, t['name'], x))
        if hard_fight(s):
            fights += 1
        if not k:
            bodies.append(None)
            continue
        if s['where'] != W_HERE << 5 or not fl & MF_FIXED:
            bad.append('%s: step %d: `here` and FIXED at a REGULUS body (25.4)' % (nm, k + 1))
            bodies.append(None)
            continue
        poi = s.get('model', 0xFF)
        if poi >= len(kinds):
            bad.append('%s: step %d: FIXED body %d is no REGULUS body (0..%d)'
                       % (nm, k + 1, poi, len(kinds) - 1))
            bodies.append(None)
            continue
        if s.get('places') != 1 << (kinds[poi] - 1):
            bad.append('%s: step %d: its places are its body\'s class (%s)'
                       % (nm, k + 1, REG_POIS[poi]))
        approach = poi == REG_SPHERE and k == n - 2 and 1 <= s['kind'] <= 127
        if poi == REG_SPHERE and k < n - 1 and not approach:
            bad.append('%s: step %d: REGULUS before the end - the sphere is the LAST place '
                       '(25.8; the step before it only as a SHORT, the approach)' % (nm, k + 1))
        if poi == bodies[-1] and not (poi == REG_SPHERE and k == n - 1):
            bad.append('%s: step %d: at %s again - consecutive steps at different bodies'
                       % (nm, k + 1, REG_POIS[poi]))
        if s.get('spawn') and kinds[poi] in (N.K_STATION, N.K_BEACON) and s['kind'] == MS_ARRIVE:
            bad.append('%s: step %d: no ship ARRIVEd at %s (a station or the beacon: '
                       'a SHORT there, 25.5)' % (nm, k + 1, REG_POIS[poi]))
        if s.get('spawn') and kinds[poi] == N.K_STATION:
            bad.append('%s: step %d: no ship at a station (%s)' % (nm, k + 1, REG_POIS[poi]))
        bodies.append(poi)
    if fights < END_FIGHTS:
        bad.append('%s: %d END fights (SPAWN_END, an enemy row) - an END MISSION has %d at '
                   'least (25.5, 26.18)' % (nm, fights, END_FIGHTS))
    if any(s.get('spawn') and not hard_fight(s) for s in st):
        bad.append('%s: a fight without SPAWN_END - every END fight flies the END tier (26.18)'
                   % nm)
    fs = [s for s in st if hard_fight(s)]
    if sum(heavy_fight(s) for s in fs) > END_HEAVY or (fs and heavy_fight(fs[-1])):
        bad.append('%s: the END roster - at most %d heavy hull, and the last fight (the ace) '
                   'not one (26.18)' % (nm, END_HEAVY))
    last, lt = st[-1], byname.get(st[-1].get('talk'))
    if bodies[-1] != REG_SPHERE or last['kind'] != MS_ARRIVE or last.get('spawn') \
            or lt is None or not any(('mstep', [0]) in c['ops'] for nd in lt['nodes']
                                     for c0 in nd['choices'] for c in rrtalk.variants(c0)):
        bad.append('%s: the last step is an ARRIVE at REGULUS, the sphere, with no ship, '
                   'its talk ending `mstep done` (25.8)' % nm)
    first = n - 2 if bodies[-2] == REG_SPHERE else n - 1   # the REGULUS steps' first
    if bodies[first] in REG_INSIDE:                         # (the body just before it)
        bad.append('%s: step %d: %s is inside the swarm\'s stand - the way to REGULUS '
                   'starts outside it (25.8)' % (nm, first, REG_POIS[bodies[first]]))
    bad += _paid_at_end(nm, st, byname)
    return bad


MAX_SYSTEMS = 3                 # (24.4.1.1) a mission's systems, the giver's counted
MOVES = (W_NEAR, W_FACTION, W_RIVAL)


def _route(nm, st):
    """(24.4.1.1) FORWARD ONLY: a mission's systems are a path. `here`
    stays; `near`, `faction` and `rival` MOVE (never to the origin, never to
    the giver's node: `place`); so the route is backward exactly when a
    `giver` follows a move, and past MAX_SYSTEMS when a third move does.
    `goal` is the endgame's (24.5), whose route is its own -> [problem]"""
    bad, moves = [], 0
    for k, s in enumerate(st):
        rel = s['where'] >> 5
        if rel == W_GOAL:
            bad.append('%s: step %d: `goal` is the endgame\'s (24.5) - its route is its own'
                       % (nm, k + 1))
        elif rel == W_GIVER and moves:
            bad.append('%s: step %d: `giver` after the route left the giver\'s system - a '
                       'mission only moves FORWARD (24.4.1.1): pay at the last system, not '
                       'back home' % (nm, k + 1))
        elif rel in MOVES:
            moves += 1
            if rel == W_NEAR and s['where'] & 31 > MOVE_MAX:
                bad.append('%s: step %d: `near %d` past the %d lanes a move may go (24.4.1.2)'
                           % (nm, k + 1, s['where'] & 31, MOVE_MAX))
            if moves >= MAX_SYSTEMS:
                bad.append('%s: step %d: a system past the %d a mission may span (24.4.1.1)'
                           % (nm, k + 1, MAX_SYSTEMS))
    return bad


def _paid_at_end(nm, st, byname):
    """(24.4.1.1) the PAY at the FINAL step: a `givecr $0` (the mission's
    pay - a step with a V0 of its own means that by $0) only in a choice
    that ends the mission DONE (`mstep done`) -> [problem]"""
    import rrtalk
    bad = []
    for k, s in enumerate(st):
        t = byname.get(s.get('talk'))
        if t is None or s.get('v0'):
            continue
        for nd in t['nodes']:
            for c in [v for c0 in nd['choices'] for v in rrtalk.variants(c0)]:
                ops = c['ops']
                if (('givecr', [rrtalk.V_V0]) in ops
                        and ('mstep', [0]) not in ops):
                    bad.append('%s: step %d: talk %s pays the mission ($0) at %s without '
                               '`mstep done` - the pay is the FINAL step\'s (24.4.1.1)'
                               % (nm, k + 1, t['name'], nd['name']))
    return bad


def _scope_bad(nm, m, st):
    """(24.14.2) THE SCOPE SAYS WHAT THE ROUTE DOES: an IN-SYSTEM mission
    (no SC_CROSS) has no step that MOVES (`near`, `faction`, `rival`) - it
    FAILS the moment the player leaves the system (24.7) - and a CROSS-SYSTEM
    one has at least one (else it is in-system in all but its lane limit
    and the board's row) -> [problem]"""
    moves = sum(1 for s in st if s['where'] >> 5 in MOVES)
    cross = bool(m.get('scope', 0) & SC_CROSS)
    if cross and not moves:
        return ['%s: scope CROSS-SYSTEM but no step leaves the system - scope 0, IN-SYSTEM '
                '(24.14.2)' % nm]
    if moves and not cross:
        return ['%s: scope IN-SYSTEM but %d step(s) leave the system - the mission would FAIL '
                'there (24.7); scope 1, CROSS-SYSTEM (24.14.2)' % (nm, moves)]
    return []


# ---------------------------------------------------------------- THE FIGHT PASS (24.14.7)
# The owner (2026-12-14): "missions need a LOT more fights" - about one in
# three with a fight as a POSSIBILITY (a roll, a choice to fight, a KILL
# step) and about one in five with a GUARANTEED one, BUILT IN AS A STEP: a
# KILL step whose talk moves the mission on by no `mstep` but `mstep fail`
# (24.6.1: it must be WON to go on - the ambush, WANTED: 1 PIRATE's
# shape). The regular missions (24.14.2's) keep each share at least, and
# a fight PAYS: a mission's V0 is at least FIGHT_PAY's floor for its kind
# and scope (content only: `ms_scale` and the pay rule do not move).
FIGHT_POSSIBLE_PCT = 30         # of the regular missions, a fight possible at least
FIGHT_STEP_PCT = 18             # ...and a fight STEP (a guaranteed fight) at least
FIGHT_PAY = {'step': (400, 650), 'possible': (300, 450)}   # V0 floor: (in-system, cross)


def fight_kind(m, byname):
    """(24.14.7) a mission's fight -> 'step' (a KILL step whose talk steps
    the mission on only by `mstep fail`: DONE needs the kill), 'possible'
    (a KILL step, or a `fight` in its offer's or a step's talk - a choice
    or a ROLL outcome), or None. `byname` its set's talks by name"""
    import rrtalk
    names = [m.get('offer')] + [s.get('talk') for s in m['steps']]

    def ops(t):
        return [o for nd in t['nodes'] for c0 in nd['choices'] for c in rrtalk.variants(c0)
                for o in c['ops']]
    for s in m['steps']:
        t = byname.get(s.get('talk'))
        if s.get('mflags', 0) & MF_KILL and t is not None and not any(
                n == 'mstep' and v[0] != MSTEP_FAIL for n, v in ops(t)):
            return 'step'
    if any(s.get('mflags', 0) & MF_KILL for s in m['steps']) or any(
            n == 'fight' for tn in names if tn in byname for n, _ in ops(byname[tn])):
        return 'possible'
    return None


def fight_census(groups, talks_of):
    """(24.14.7) the regular missions of `groups` (their `msns`) ->
    (count, [possible names], [step names]); `talks_of(sd)` a set's talks"""
    n, pos, stp = 0, [], []
    for sd in groups:
        byname = {t['name']: t for t in talks_of(sd)}
        for m in sd['msns']:
            n += 1
            k = fight_kind(m, byname)
            if k:
                pos.append(m['name'])
            if k == 'step':
                stp.append(m['name'])
    return n, pos, stp


def fight_bad(groups, talks_of):
    """(24.14.7) -> [problem]: the shares under FIGHT_POSSIBLE_PCT /
    FIGHT_STEP_PCT, and a fight mission paid under FIGHT_PAY's floor"""
    n, pos, stp = fight_census(groups, talks_of)
    bad = []
    if len(pos) * 100 < FIGHT_POSSIBLE_PCT * n:
        bad.append('%d of %d missions can lead to a fight - %d%% at least (24.14.7)'
                   % (len(pos), n, FIGHT_POSSIBLE_PCT))
    if len(stp) * 100 < FIGHT_STEP_PCT * n:
        bad.append('%d of %d missions have a fight STEP - %d%% at least (24.14.7)'
                   % (len(stp), n, FIGHT_STEP_PCT))
    for sd in groups:
        for m in sd['msns']:
            k = 'step' if m['name'] in stp else 'possible' if m['name'] in pos else None
            if k and m.get('v0', 0) < FIGHT_PAY[k][m.get('scope', 0) & SC_CROSS]:
                bad.append('%s: a fight %s paid %d - %d at least (24.14.7)' % (
                    m['name'], 'step' if k == 'step' else 'possibility', m.get('v0', 0),
                    FIGHT_PAY[k][m.get('scope', 0) & SC_CROSS]))
    return bad


# ---------------------------------------------------------------- IN-SYSTEM / CROSS-SYSTEM (24.14.2)
# The owner (2026-12-11): a good number of missions start and end in the
# same system. Over the REGULAR missions - the content groups' (23.19.9),
# not the MEETINGS' (23.18) nor the END MISSIONS (25.4) - neither side may
# fall under BALANCE_MIN_PCT of the whole, and every faction that gives
# missions gives at least one IN-SYSTEM. The build (rrenc.py pack) refuses
# a pack that breaks it.
BALANCE_MIN_PCT = 40            # each side's share at least (m1-m68: 34 in, 34 cross;
                                # 38 in the m41-m54 tree, 21 in of 54)
BALANCE_WAIVED = ()             # factions not yet held to an in-system mission (THE ORG
                                # was, before m55-m68 brought it four; now none)


def scope_counts(groups):
    """groups: the content groups with missions (rrenc's set dicts: `facs`,
    `msns`) -> (in-system, cross-system, {faction id: [in, cross]}). A
    mission counts for its own `facs` (the stations that post it), else its
    group's (a talk-given one)"""
    tot, per = [0, 0], {}
    for sd in groups:
        for m in sd['msns']:
            x = 1 if m.get('scope', 0) & SC_CROSS else 0
            tot[x] += 1
            f = m.get('facs') or sd.get('facs', 0)
            for k in range(8):
                if f >> k & 1:
                    per.setdefault(k + 1, [0, 0])[x] += 1
    return tot[0], tot[1], per


def scope_balance(groups, pct=BALANCE_MIN_PCT, waived=BALANCE_WAIVED):
    """(24.14.2) -> [problem]: a side under `pct`% of the regular missions, or
    a faction (not `waived`) with missions and none IN-SYSTEM"""
    n_in, n_x, per = scope_counts(groups)
    n, bad = n_in + n_x, []
    for side, k in (('IN-SYSTEM', n_in), ('CROSS-SYSTEM', n_x)):
        if n and k * 100 < pct * n:
            bad.append('%s missions %d of %d (%d%%), under the %d%% each side keeps (24.14.2)'
                       % (side, k, n, k * 100 // n, pct))
    names = {v: k for k, v in __import__('rrtalk').FACWORDS.items()}
    for f, (i, x) in sorted(per.items()):
        if not i and names.get(f) not in waived:
            bad.append('%s gives %d mission(s) and none IN-SYSTEM (24.14.2)'
                       % (names.get(f, f), x))
    return bad


# ---------------------------------------------------------------- THE STAR IN A STEP'S PLACES (24.14.4)
# The owner (2026-12-11): "a lot of missions are sending me to the sun". A
# step that is neither a DOCK nor a SITE resolves (24.4.4) to the system's
# UNVISITED POIs of its classes; every system has exactly one sun and a
# player rarely flies to it, so once the arrival gate and a station are
# visited the sun was often the only candidate of a broad mask - 49 of the
# 81 non-DOCK steps of the regular and meeting missions carried SUN, on
# text that never mentioned the star. Over every mission step that is not a
# DOCK and not an END MISSION's FIXED body (25.4: those name REGULUS' own
# bodies, the sphere among them), at most SUN_MAX_PCT may carry SUN, and a
# step whose classes are the SUN ALONE must be named in SUN_MEANT (mission
# name, step 1..6) - its text is about the star. The build (rrenc.py pack)
# refuses a pack that breaks either.
PC_SUN = 1 << 0                 # the SUN's place-class bit (rrnav.K_SUN - 1)
PCM_CLASSES = (1 << 10) - 1     # every place class, open space excepted (rrenc.PCM_PLACES)
SUN_MAX_PCT = 5                 # of those steps, carrying SUN at most (1 of 81 shipped)
SUN_MEANT = (('THE LONGSHIP', 3),)  # m67's MG67BLESS: "THE SUN'S BLESSING"


def sun_steps(groups):
    """groups: the sets with missions (rrenc's set dicts, `msns`) -> (n, [(mission, step,
    places)]): the steps placed by class (no DOCK, no FIXED) and those that carry SUN"""
    n, sun, seen = 0, [], set()
    for sd in groups:
        for m in sd.get('msns', ()):
            if id(m) in seen:
                continue
            seen.add(id(m))
            for k, s in enumerate(m.get('steps', ())):
                if s['kind'] == MS_DOCK or s.get('mflags', 0) & MF_FIXED:
                    continue
                n += 1
                if s.get('places', 0) & PC_SUN:
                    sun.append((m['name'], k + 1, s['places']))
    return n, sun


def sun_bad(groups, pct=SUN_MAX_PCT, meant=SUN_MEANT):
    """(24.14.4) -> [problem]: more than `pct`% of the steps carry SUN, or a
    step's classes are the SUN alone and it is not in `meant`"""
    n, sun = sun_steps(groups)
    bad = []
    if n and len(sun) * 100 > pct * n:
        bad.append('%d of %d steps may resolve to the SUN (%d%%), over the %d%% cap (24.14.4): %s'
                   % (len(sun), n, len(sun) * 100 // n, pct,
                      ', '.join('%s %d' % (nm, k) for nm, k, _ in sun)))
    bad += ['%s: step %d: the SUN alone, not in SUN_MEANT (24.14.4)' % (nm, k)
            for nm, k, p in sun if (p & PCM_CLASSES) == PC_SUN and (nm, k) not in meant]
    return bad


# ---------------------------------------------------------------- the RUN'S STATE (24.3)
MSN_BYTES = 80
LOG_N, ML_SIZE, PLAYER_N = 7, 10, 6
END_SLOT = 6                    # (24.5) the endgame's
O_STAND, O_MFLAGS, O_MDONE = 70, 76, 77
O_PKEY = 78                     # (23.19.10) dw THE CONTENT VERSION: RRRN_PKEY
PKEY_SAID = 'MISSION LOG RESET'
MG_EGIVEN = 1                   # (25.4) RRMG_EGIVEN
ML_SET, ML_HDR, ML_STATE, ML_GNODE, ML_GPOI, ML_TNODE, ML_TPOI, ML_LANES, ML_PAY = \
    0, 1, 2, 3, 4, 5, 6, 7, 8
MLS_STEP, MLS_CARGO, MLS_SITE, MLS_RES, MLS_FIRED, MLS_ANY = 7, 8, 0x10, 0x20, 0x40, 0x80
MSTEP_OPEN = 0xFE               # (24.11.1) `mstep open`: the step left OPEN (rrtalk's)
MSTEP_FAIL = 0xFF               # (24.6) `mstep fail` (rrtalk's)
ML_INSYS, ML_NOLIM = 0xFE, 0xFF
I_MSN0 = 232                    # (24.12) a slot's crate: I_MSN0 + slot

DONE, FAILED, LAPSED, CANCELLED, ABANDONED = 'DONE', 'FAILED', 'LAPSED', 'CANCELLED', 'ABANDONED'
SAID = {FAILED: 'MISSION FAILED', LAPSED: 'MISSION LAPSED'}

# STANDING (24.10)
REP_MIN, REP_MAX = -16, 15
REP_BAR = -8
REP_TRUST = 4
FINE_CR = 100

# PLACEMENT (24.4.1; PROPOSED, the owner to confirm)
BACK_P = 16                     # of 256: a backward target, when one exists
BACK_MULT = 3                   # ...and its pay (2026-12-13, the owner: "backtrack
                                # missions need to pay REALLY well": 2 -> 3, 24.4.1.4)
BACK_JF = 2                     # (24.4.1.4) a mission that ENDS deeper than it was
                                # given: its DONE refunds this much jump fuel (units)
MOVE_MAX = 3                    # (24.4.1.2, 2026-12-11) a MOVE's candidate: at most
                                # this many lanes from its origin, and never REGULUS
BACK_MAX = 1                    # (24.4.1.3, the owner 2026-12-12) a BACKWARD
                                # candidate: at most this much deeper than its
                                # origin - one lane back, never a system mined out
# (24.9.4, the owner 2026-12-14: "cap the boards at 4 missions per system,
# fairly distributed across the system's stations") THE SYSTEM'S CAP: a
# system's boards together draw at most BOARD_CAP rows - BOARD_CAP // n a
# station, the BOARD_CAP % n left over given one each to the stations a
# SEEDED rotation picks (board_quota), never more than BOARD_ROWS
BOARD_CAP = 4
BOARD_ROWS = 3                  # a station's board: rows 0..2 (24.9)
CAP_SALT = 0xFF                 # w_cap's low byte: no station's w_board word
PAY_R = 24                      # (24.8) pay = scale x (PAY_R + r) / 32, r 0..7 (28 until
                                # 2026-12-14's round 4 of the credits plan: the owner's 24; round 4
                                # measured 20 for the income split, the owner's decision stands)


def new_block():
    return bytearray(MSN_BYTES)


def entry(m, k):
    o = k * ML_SIZE
    e = dict(zip(('set', 'hdr', 'state', 'gnode', 'gpoi', 'tnode', 'tpoi', 'lanes'),
                 m[o:o + 8]))
    e['pay'] = struct.unpack_from('<H', m, o + ML_PAY)[0]
    e['step'] = e['state'] & MLS_STEP
    return e


def active(m, k):
    return m[k * ML_SIZE + ML_SET] != 0


def free_slot(m):
    """the lowest free slot of 0..5 (the endgame's 6 never), None"""
    for k in range(PLAYER_N):
        if not active(m, k):
            return k
    return None


def count(m):
    return sum(active(m, k) for k in range(PLAYER_N))


def stand(m, f):
    """ms_stand: a faction's signed standing"""
    v = m[O_STAND + f - 1]
    return v - 256 if v & 0x80 else v


def rep(m, f, d):
    """`rep F D` (24.10): clamped"""
    m[O_STAND + f - 1] = max(REP_MIN, min(REP_MAX, stand(m, f) + d)) & 255


def price(p, s):
    """(24.10) a station price at standing s: x (16 - s/4) / 16, s/4 an
    arithmetic shift (floor)"""
    return p * (16 - (s >> 2)) // 16


def price_level(level, s):
    """(24.10, M4R) a station's price LEVEL (19.18) at its faction's standing
    s, in a run: x (16 - s >> 2) / 16 - st_srec's (the station core)"""
    return level * (16 - (s >> 2)) // 16


def dock_ok(s):
    return s > REP_BAR


def fine(tier):
    return FINE_CR * (tier + 1)


# ---------------------------------------------------------------- pay (24.8)
def scale(v, tier):
    """THE one tier rule (ms_scale): v x (4 + tier) / 4, at most 65,535"""
    return min(0xFFFF, v * (4 + tier) // 4)


CON_PAY = 125                   # (15.10.3) CONTRACTOR: the pay x this / 100 (rrship.CON_PAY)
CON_ABANDON = -1                # ...and an ABANDON costs the giver's faction this


def pay(v0, tier, r, back=False, con=False):
    """the PAY at acceptance: scale x (PAY_R + r) / 32, x CON_PAY / 100 with
    CONTRACTOR (REGULUS-SPEC 15.10.3), x BACK_MULT backward"""
    p = scale(v0, tier) * (PAY_R + r) // 32
    if con:
        p = p * CON_PAY // 100
    return min(0xFFFF, p * (BACK_MULT if back else 1))


# ---------------------------------------------------------------- the draw (24.4.3)
def _mix(gseed, w):
    import rrgal
    return rrgal.mix(gseed & 0xFFFF, w & 0xFFFF)


def in_hash(gseed, w):
    """rrintel.inc's in_hash: one LCG step of rrgal.mix(gseed, w)"""
    return (_mix(gseed, w) * 25173 + 13849) & 0xFFFF


def w_board(node, poi, row):
    """(24.9, 24.9.1) a board row's draw word: THE STATION's - rolled once a
    run, never by RRRN_JUMPS (the owner's correction, 2026-12-12)"""
    return ((node << 8 | poi) ^ row) & 0xFFFF


def w_cap(node):
    """(24.9.4) the system's quota draw word: (node << 8) | CAP_SALT - a
    station's POI is under 16, so no w_board word (node << 8 | poi) XOR row
    is it"""
    return (node << 8 | CAP_SALT) & 0xFFFF


def board_quota(gseed, node, rec, poi, cap=None, rot=None):
    """(24.9.4) THE ROWS station `poi` of HERE's system record `rec` draws
    under the system's cap: n the record's stations (kind K_STATION, the
    record's order), k this one's place among them, base, extra =
    divmod(BOARD_CAP, n), s = ((hi(in_hash(w_cap(node))) x n) >> 8 the
    rotation's start; the station has base + 1 when (k - s) mod n < extra,
    at most BOARD_ROWS. A POI that is no station of the record (none: a
    tanker, a test's): BOARD_ROWS. cap 0: no cap (BOARD_ROWS)"""
    cap = BOARD_CAP if cap is None else cap
    if not cap or rec is None:
        return BOARD_ROWS
    import rrnav
    st = [i for i in range(rec[3]) if rec[rrnav.SYS_HEAD + i * rrnav.POI_BYTES + 5] == rrnav.K_STATION]
    if poi not in st:
        return BOARD_ROWS
    n, k = len(st), st.index(poi)
    base, extra = divmod(cap, n)
    sr = ((in_hash(gseed, w_cap(node)) >> 8) * n) >> 8 if rot is None else rot
    return min(BOARD_ROWS, base + (1 if (k - sr) % n < extra else 0))


def pg_station(gseed, node, rec, poi):
    """(REGULUS-SPEC 23.18.7) station `poi` of HERE's record `rec` is the
    system's ROTATION START (board_quota's s: (k - s) mod n = 0) - the one
    station whose board THE GUARANTEED MEETING's board arm takes a row of;
    it always draws a row (base + 1 when 4 mod n, else base >= 1). No
    record, or a POI no station of it: never"""
    if rec is None:
        return False
    import rrnav
    st = [i for i in range(rec[3]) if rec[rrnav.SYS_HEAD + i * rrnav.POI_BYTES + 5] == rrnav.K_STATION]
    if poi not in st:
        return False
    n = len(st)
    return (st.index(poi) - (((in_hash(gseed, w_cap(node)) >> 8) * n) >> 8)) % n == 0


def w_talk(node, here_poi, jumps):
    return ((node << 8 | here_poi) ^ (jumps << 3) ^ 7) & 0xFFFF


def w_step(origin, s, k):
    return ((origin << 8 | s << 3 | k) ^ 0x8000) & 0xFFFF


# ---------------------------------------------------------------- placement (24.4)
RIVAL = [0] * rrfac.F_N         # (24.4.2) a faction's rival: its RELATIONS row's
for _f in range(1, rrfac.F_N):  # most hostile, the lowest id of a tie
    _lo = min(rrfac.relation(_f, g) for g in range(1, rrfac.F_N) if g != _f)
    RIVAL[_f] = min(g for g in range(1, rrfac.F_N) if g != _f and rrfac.relation(_f, g) == _lo)


def rival_of(h, gfac):
    return h['rival'] or RIVAL[gfac]


def hops(g, a):
    import rrgal
    return rrgal.hops(g, a)


def depth(g):
    """a node's lanes to REGULUS"""
    return hops(g, g['regulus'])


def back_refund(g, e):
    """(24.4.1.4) a log entry's DONE: BACK_JF units of jump fuel when its
    step's node (ML_TNODE, where the work ended) is DEEPER - more lanes from
    REGULUS - than the giver's (ML_GNODE): the player flew back for it and
    must fly on again; 0 otherwise (STN's st_tmstep, in_hops' depths)"""
    d = depth(g)
    return BACK_JF if d.get(e['tnode'], 0) > d.get(e['gnode'], 0) else 0


def place(g, where, origin, giver, gfac, h, d, d2):
    """(24.4.1) a step's node -> (node, backward) or None (no candidate)"""
    rel, arg = where >> 5, where & 31
    if rel == W_HERE:
        return origin, False
    if rel == W_GIVER:
        return giver, False
    if rel == W_GOAL:
        return g['regulus'], False
    dist = hops(g, origin)
    dep = depth(g)
    n = len(g['nodes'])
    if rel == W_NEAR:
        cand = [i for i in range(n) if 1 <= dist[i] <= arg]
    elif rel in (W_FACTION, W_RIVAL):
        f = arg if rel == W_FACTION else rival_of(h, gfac)
        cand = [i for i in range(n) if i != origin and g['nodes'][i]['faction'] == f]
    else:
        raise ValueError('MS_WHERE relation %d is reserved' % rel)
    # FORWARD ONLY (24.4.1.1): never the giver's node - with the origin, the
    # only systems a route check_mission passes can have been in. NEVER
    # REGULUS, NEVER FAR (24.4.1.2): REGULUS is the END MISSION's (`goal`,
    # 25.4) and a move goes at most MOVE_MAX lanes
    # ONE LANE BACK (24.4.1.3): never deeper than the origin + BACK_MAX
    cand = [i for i in cand if i != giver and i != g['regulus'] and dist[i] <= MOVE_MAX
            and dep[i] <= dep[origin] + BACK_MAX]
    if not cand:
        return None
    back = [i for i in cand if dep[i] > dep[origin]]
    fwd = [i for i in cand if dep[i] <= dep[origin]]
    pick, isback = (back, True) if (d < BACK_P and back) or not fwd else (fwd, False)
    if rel == W_NEAR:
        return pick[(d2 * len(pick)) >> 8], isback
    return min(pick, key=lambda i: (dist[i], i)), isback


RESOLVE_TIERS = ((True, True), (False, True), (True, False), (False, False))


def taken(m, node, skip=None):
    """(24.4.4.1, 2026-12-12) THE TARGETS TAKEN on `node`: a bit a POI (0-15)
    that a live log entry other than slot `skip` holds as its RESOLVED step's
    place (RES, not a SITE's record; a DOCK's 0FFh no POI) - STN's ms_tkn,
    NAV's ne_tkn"""
    t = 0
    for k in range(LOG_N):
        b = k * ML_SIZE
        if k == skip or not active(m, k) or m[b + ML_TNODE] != node:
            continue
        if m[b + ML_STATE] & (MLS_RES | MLS_SITE) == MLS_RES and m[b + ML_TPOI] < 16:
            t |= 1 << m[b + ML_TPOI]
    return t


def resolve(ordinal, places, classes, vis, tkn=0):
    """(24.4.4, 2026-12-11) A STEP'S PLACE RESOLVED - NAV's ne_mres: the
    ordinal mod the system's POIs of the FIRST TIER that has any - of the
    step's classes (`places`, a mask over place classes) and unvisited (bit
    i of the node's WHERE YOU HAVE BEEN word `vis` clear; a POI past 15 has
    no bit), then of its classes, then any unvisited, then any. `classes`
    the system's POIs' place classes (rrenc.place_class). -> the POI; None
    only for a system of no POI (none is made: every system has its star),
    so a step never strands - the owner's EXIT INTERVIEW, whose ISKRA waited
    at ANY planet, comet or nebula of a system he had flown all of"""
    # (24.4.4.1, 2026-12-12: "two in-system missions ... both targeting the
    # same POI") each tier first WITHOUT the POIs another live entry targets
    # (tkn, taken()), then all four tiers again with them
    for avoid in (True, False):
        for unv, cls in RESOLVE_TIERS:
            c = [i for i, k in enumerate(classes)
                 if (not unv or i >= 16 or not vis >> i & 1) and (not cls or places >> k & 1)
                 and (not avoid or i >= 16 or not tkn >> i & 1)]
            if c:
                return c[ordinal % len(c)]
    return None


def _N():
    import rrnav
    return rrnav


def _E():
    import rrenc
    return rrenc


def poi_classes(rec):
    """the place classes of a system record's POIs (rrenc.place_class: NAV's
    ne_cls, STN's ms_res) - as the guest's byte: a kind 0's -1 is 255, no class)"""
    return [_E().place_class(bytes(rec[16 + 16 * i:32 + 16 * i])) & 255 for i in range(rec[3])]


def poi_name(rec, i):
    """(17.2) POI i's name out of a system record: the names after the POIs,
    zones and tables, 8 bytes each, NUL-padded"""
    o = 16 + 16 * rec[3] + 8 * rec[4] + 16 * rec[5] + 8 * i
    return bytes(rec[o:o + 8]).split(b'\0')[0].decode('latin-1')


def lanes_for(g, h, origin, tnode):
    """(24.7) a placed step's lanes"""
    if not h['scope'] & SC_CROSS:
        return ML_INSYS
    if not h['limit']:
        return ML_NOLIM
    return min(253, hops(g, origin)[tnode] + h['limit'])


# ---------------------------------------------------------------- MISSION SITES (24.4.5)
def rrsite():
    import rrsite as S
    return S


# the models a MISSION SITE may stand as (MS_MODEL): each drawn at or under
# the built-in station's cost at the dock (rrgal.pickable holds it, 18.7) -
# the beacon, rock2, the wreck, the lancer, the corvette and the derelicts
SITE_MODELS = (18, 19, 21, 27, 28, 50, 51, 52)
MSITE_SALT = 0x4000


def msite_seed(gseed, tnode, s, k, model):
    """(24.4.5) a MISSION SITE's seed: in_hash((node << 8 | s << 3 | k) ^
    4000h)'s high byte, MS_MODEL the low (the POI's model, 22.3)"""
    return (in_hash(gseed, ((tnode << 8) | (s << 3) | k) ^ MSITE_SALT) & 0xFF00) | (model & 0xFF)


def site_free(sites):
    """the first free run-time record of a SITE TABLE (22.4), or None"""
    S = rrsite()
    for r in range(S.RT_N):
        if not sites[S.GEN_BYTES + r * S.RT_BYTES + 1] & 0x3F:
            return r
    return None


# ---------------------------------------------------------------- the LOG
class Run:
    """the mission model on a context: the galaxy, the seed, the pool (the
    loaded records in pool order, each with 'set', 'k' and the set's bytes
    under 'sbytes' for the names), the RRRN_MSN block, the hold - and the
    talk's mission (the slot rrtalk's mission ops act on)"""

    def __init__(self, g, gseed, pool, block=None, sites=None, here=None, rec=None):
        self.g, self.gseed, self.pool = g, gseed, pool
        self.m = block if block is not None else new_block()
        self.talk_slot = None           # RRSL_MSN: the talk's mission
        self.pending = None             # the board's pending offer (RRSL_MOFF)
        self.said = []
        # (24.4.5) the run's SITE TABLE (RRRN_SITES, 80 bytes, 22.4) the
        # MISSION SITES are made in and freed from; HERE's node (RRRN_NODE)
        # and HERE's system record (RRST_SYS), whose site POI a release spends
        self.sites = sites if sites is not None else bytearray(rrsite().TABLE_BYTES)
        self.here, self.rec = here, rec
        # (24.4.4, 24.9, 2026-12-11) HERE's WHERE YOU HAVE BEEN word (RRRN_VMAP's
        # for RRRN_NODE): STN resolves a step on HERE's node AT ITS PLACEMENT
        # (ms_res) against HERE's record and these bits
        self.vis = 0
        self.show = False               # RRSL_SITE: RRSIQ_SHOW asked (a site made at HERE)
        # (24.9.1, the owner's correction of 2026-12-12) THE BOARDS' TAKEN
        # ROWS: the stations' run records (RRRN_STNS, rrship.stnrec_*) and
        # each record's nibble (RRRN_BMASK) - a row taken from a station's
        # board is off it for the rest of the run, the record rotated out
        # (oldest-out) the board full again
        import rrship
        self.stns = bytes(rrship.STNREC_BYTES)
        self.bmask = bytearray(rrship.BMASK_BYTES)
        self.lost = False               # the segment's recording LOST (a POI spent)
        self.con = False                # (15.10.3) the run has CONTRACTOR (its PERK FLAGS)
        self.pguar = 0                  # (23.18.7) RRRN_PGUAR: the guaranteed meeting
        self.pmeet = 0                  # (23.18) RRRN_PMEET: the pilots met this run

    # -- the pool
    def header(self, pi):
        return read_header(self.pool[pi]['raw'])

    def step(self, pi, s):
        e = self.pool[pi]               # (23.20: a step has no pool row - its
        if 'sraw' in e:                 # header's record + 16 x s, THE POOL's
            return read_step(e['sraw'][s - 1])  # rows its headers' `sraw`; a
        return read_step(self.pool[pi + s]['raw'])  # pool of a set's records inline)

    def headers(self):
        return [pi for pi, r in enumerate(self.pool) if r['raw'][0] & 7 == TRIG_MISSION]

    def nth_header(self, set_id, n):
        hs = [pi for pi in self.headers() if self.pool[pi]['set'] == set_id]
        return hs[n - 1] if 1 <= n <= len(hs) else None

    def in_log(self, pi):
        return any(active(self.m, k) and self.m[k * ML_SIZE + ML_HDR] == pi
                   for k in range(LOG_N))

    # -- acceptance
    def offer(self, pi, node, poi, w, tier):
        """an offer of header pi given at (node, poi) on draw word w ->
        dict(hdr, tnode, ord, back, pay, v1) or None (step 1 unplaceable)"""
        h = self.header(pi)
        s1 = self.step(pi, 1)
        x = in_hash(self.gseed, w)
        d, d2 = x >> 8, x & 255
        gfac = self.g['nodes'][node]['faction']
        p = place(self.g, s1['where'], node, node, gfac, h, d, d2)
        if p is None:
            return None
        if s1['mflags'] & MF_SITE and site_free(self.sites) is None:
            return None                 # (24.4.5) no record for its MISSION SITE
        tnode, back = p
        return dict(hdr=pi, tnode=tnode, ord=d2 & 15, back=back,
                    pay=pay(h['v0'], self.g['nodes'][node]['tier'], d2 >> 5, back, self.con),
                    v1=scale(h['v1'], self.g['nodes'][node]['tier']))

    def can(self, pi):
        """canmsn: None, or the grey"""
        if free_slot(self.m) is None:
            return 'LOG FULL'
        if pi is None or self.in_log(pi):
            return 'ALREADY TAKEN'
        return None

    def accept(self, o, node, poi, ctx=None):
        k = free_slot(self.m)
        h = self.header(o['hdr'])
        s1 = self.step(o['hdr'], 1)
        b = k * ML_SIZE
        self.m[b:b + ML_SIZE] = bytes(ML_SIZE)
        self.m[b + ML_SET] = self.pool[o['hdr']]['set']
        self.m[b + ML_HDR] = o['hdr']
        self.m[b + ML_GNODE] = node
        self.m[b + ML_GPOI] = poi
        struct.pack_into('<H', self.m, b + ML_PAY, o['pay'])
        self._put_step(k, 1, s1, o['tnode'], o['ord'], node)
        return k

    def here_poi(self, tnode, ordinal, st, skip=None):
        """(24.4.4, 24.9) STN's ms_res: a step on HERE's node resolved NOW by
        the tiers (resolve) over HERE's record and its bits, the targets the
        OTHER entries hold avoided first (24.4.4.1; skip: the slot being put)
        -> the POI; None for another node, no record, or a system of no POI"""
        if self.rec is None or tnode != self.here:
            return None
        return resolve(ordinal, st['places'], poi_classes(self.rec), self.vis,
                       taken(self.m, tnode, skip))

    def here_full(self, tnode):
        """(24.4.5, 2026-12-12: THE AUDIT TRAIL) a SITE step on HERE's node
        whose record has no room for one more POI (rrnav.MAX_POI): no site
        is made - its POI could never be appended - but a plain ORDINAL,
        resolved by 24.4.4's tiers (STN's ms_put, st_tbrd)"""
        return self.rec is not None and tnode == self.here and self.rec[3] >= _N().MAX_POI

    def place_of(self, tnode, tpoi, state):
        """(24.9, 24.11) {PLACE}: a step on HERE's node RESOLVED to one of
        HERE's POIs (not a DOCK's 0FFh) names the POI - a MISSION SITE's
        (2026-12-12) its ANCHOR (rrsite.anchor_of over HERE's record and the
        record's seed: the body the site is placed NEAR, 22.6); any other the
        node (STN's st_tmpl, st_tpl)"""
        if self.rec is not None and tnode == self.here and state & MLS_RES:
            if state & MLS_SITE:
                S = rrsite()
                seed = struct.unpack_from('<H', self.sites,
                                          S.GEN_BYTES + (tpoi & 7) * S.RT_BYTES + 4)[0]
                tpoi = S.anchor_of(self.rec, S.K_MSN, seed)
            if tpoi < self.rec[3]:
                return poi_name(self.rec, tpoi)
        return self.g['nodes'][tnode]['name']

    def entry_place(self, k):
        """{PLACE} of slot k's step (STN's st_tmpl)"""
        b = k * ML_SIZE
        return self.place_of(self.m[b + ML_TNODE], self.m[b + ML_TPOI], self.m[b + ML_STATE])

    def offer_place(self, o, gpoi):
        """{PLACE} of an offer not yet taken (`board N`, STN's st_tbrd): its
        step 1 placed as acceptance will place it - a DOCK the giver's station
        (`giver dock`, gpoi) or none; a SITE (2026-12-12, the owner: "we'd
        just find the spot ahead of time") the ANCHOR the site WILL get: its
        seed is msite_seed's over the node, step 1 and the slot the accept
        will take (the lowest free; 6 when the log is full, as ms_free leaves
        AL - canmsn greys that offer), and the anchor a function of HERE's
        bodies and that seed alone (rrsite.anchor_of), never of the record's
        index; any other resolved now"""
        st = self.step(o['hdr'], 1)
        if st['kind'] == MS_DOCK:
            p = gpoi if (st['where'] >> 5) == W_GIVER and st['where'] & 1 else 0xFF
        elif st['mflags'] & MF_SITE and not self.here_full(o['tnode']):
            p = None
            if self.rec is not None and o['tnode'] == self.here:
                k = free_slot(self.m)
                S = rrsite()
                p = S.anchor_of(self.rec, S.K_MSN, msite_seed(
                    self.gseed, o['tnode'], 1, PLAYER_N if k is None else k, st['model']))
        else:
            p = self.here_poi(o['tnode'], o['ord'], st)
        return self.place_of(o['tnode'], 0xFF if p is None else p, MLS_RES)

    def _put_step(self, k, s, st, tnode, ordinal, origin, res=True):
        b = k * ML_SIZE
        self.site_release(k)                # (24.4.5) the step before's site
        h = self.header(self.m[b + ML_HDR])
        state = s
        tpoi = ordinal
        if st['mflags'] & MF_SITE and not self.here_full(tnode):
            r = self.site_make(k, s, st, tnode)     # (24.4.5) A MISSION SITE: a run-time
            #                                         site record, the place;
            if r is not None:               # none free: the ordinal, as any step
                state |= MLS_SITE | MLS_RES
                tpoi = r
        # (2026-12-11) MF_ANY marks nothing: NAV resolves every step to a
        # PLACE (24.4.4, resolve), so the log and the map always show one
        if st['mflags'] & MF_FIXED:         # (25.4) an END MISSION's step: the
            state |= MLS_RES                # REGULUS POI MS_MODEL, resolved (STN
            tpoi = st['model']              # also clears its VMAP bit: ms_put)
        if st['kind'] == MS_DOCK:
            state |= MLS_RES                # resolved at placement (24.4.4):
            tpoi = 0xFF                     # a station of its node (sfac's)
            if (st['where'] >> 5) == W_GIVER and st['where'] & 1:
                tpoi = self.m[b + ML_GPOI]  # ...or the giver's own
        if res and not state & MLS_RES:     # (24.4.4, 2026-12-11) HERE's: resolved
            p = self.here_poi(tnode, tpoi, st, k)   # NOW (STN's ms_res; NAV's own
            if p is not None:               # placement, res False, leaves it to
                tpoi, state = p, state | MLS_RES    # ne_mhere)
        self.m[b + ML_STATE] = state
        self.m[b + ML_TNODE] = tnode
        self.m[b + ML_TPOI] = tpoi
        self.m[b + ML_LANES] = lanes_for(self.g, h, origin, tnode)

    def advance(self, k, s, res=True):
        """`mstep S`: step S placed from the previous step's node (res: STN's
        placement, resolved at HERE; False NAV's, ms_adv without MS_PLACE)"""
        b = k * ML_SIZE
        pi = self.m[b + ML_HDR]
        h = self.header(pi)
        st = self.step(pi, s)
        origin = self.m[b + ML_TNODE]
        x = in_hash(self.gseed, w_step(origin, s, k))
        gnode = self.m[b + ML_GNODE]
        p = place(self.g, st['where'], origin, gnode, self.g['nodes'][gnode]['faction'], h,
                  x >> 8, x & 255) or (origin, False)
        self._put_step(k, s, st, p[0], x & 15, origin, res)

    def end(self, k, how, ctx=None):
        """(24.7) an ending: the slot freed, its crates swept"""
        b = k * ML_SIZE
        self.site_release(k)
        self.m[b:b + ML_SIZE] = bytes(ML_SIZE)
        if how == DONE:
            self.m[O_MDONE] = min(255, self.m[O_MDONE] + 1)
        if how in SAID:
            self.said.append(SAID[how])
        if ctx is not None and 'hold' in ctx:
            ctx['hold'] = [(0, 0) if i == I_MSN0 + k else (i, n) for i, n in ctx['hold']]

    def abandon(self, k, ctx=None):
        """(24.7, 15.10.3) THE PLAYER'S ABANDON (SCR's log page, Y): with
        CONTRACTOR the giver's faction (its node's holder) loses
        -CON_ABANDON standing first; then the ending ABANDONED"""
        if self.con:
            f = self.g['nodes'][self.m[k * ML_SIZE + ML_GNODE]]['faction']
            if 1 <= f <= 6:
                rep(self.m, f, CON_ABANDON)
        self.end(k, ABANDONED, ctx)

    def content_fence(self, pkey, ctx=None):
        """(23.19.10) THE CONTENT VERSION - NAV's ne_pkey: a log written
        against another pack (O_PKEY not `pkey`, the build's ENC_PKEY; 0 a
        save from before RR_ABI 159) - every slot in use ended ABANDONED,
        slot 6's END MISSION to be given again (MG_EGIVEN cleared), the key
        written, MISSION LOG RESET said when a player's slot was in use ->
        True when it fired"""
        if struct.unpack_from('<H', self.m, O_PKEY)[0] == pkey:
            return False
        struct.pack_into('<H', self.m, O_PKEY, pkey)
        self.m[O_MFLAGS] &= ~MG_EGIVEN & 255
        player = False
        for k in range(LOG_N):
            if active(self.m, k):
                player |= k != END_SLOT
                self.end(k, ABANDONED, ctx)
        if player:
            self.said.append(PKEY_SAID)
        return True

    # -- MISSION SITES (24.4.5)
    def site_make(self, k, s, st, tnode):
        """step s of slot k's MISSION SITE at tnode: the first free run-time
        record (22.4) - the node, K_MSN KNOWN, the giver's holder, the slot,
        msite_seed's - and RRSIQ_SHOW asked -> its index, or None (the table
        full)"""
        S = rrsite()
        r = site_free(self.sites)
        if r is None:
            return None
        gfac = self.g['nodes'][self.m[k * ML_SIZE + ML_GNODE]]['faction']   # (ms_gfac)
        struct.pack_into('<BBBBH', self.sites, S.GEN_BYTES + r * S.RT_BYTES, tnode,
                         S.K_MSN | S.ST_KNOWN << 6, gfac, k,
                         msite_seed(self.gseed, tnode, s, k, st['model']))
        self.show = True                # (RRSIQ_SHOW: NAV appends it at HERE's node)
        return r

    def site_release(self, k):
        """slot k's step's MISSION SITE RELEASED (24.4.5, 24.7): a SITE step
        (RESOLVED, not ANY): its record ML_TPOI & 7 freed (its kind byte 0)
        - unless its live POI is in HERE's record: that POI SPENT and the
        record HELD, SPENT (K_MSN | SPENT << 6), till the next ENTRY frees it
        (rrsite.enter), so a remake of HERE mid-visit (21.15.5's in_resolve:
        si_keep, si_back) puts the POI back where the player still is"""
        S = rrsite()
        b = k * ML_SIZE
        if self.m[b + ML_STATE] & (MLS_SITE | MLS_ANY) != MLS_SITE:
            return
        r = self.m[b + ML_TPOI] & 7
        a = S.GEN_BYTES + r * S.RT_BYTES + 1
        self.sites[a] = 0                                   # (22.4: FREE, its kind 0)
        if self.rec is None:
            return
        for i in range(self.rec[3]):
            o = S.N.SYS_HEAD + i * S.N.POI_BYTES
            if self.rec[o + 9] == S.K_MSN and self.rec[o + 11] == S.SITE_RUNTIME | r:
                self.rec[o + 9] |= S.SITEF_SPENT
                self.sites[a] = S.K_MSN | S.ST_SPENT << 6   # (HELD: HERE has it)
                self.lost = True

    # -- rrtalk's hooks (24.11)
    def _resolve(self, c, n):
        """`canmsn N` / `mission N`'s header: N 0 the pending offer"""
        if n == 0:
            return self.pending
        pi = self.nth_header(c.get('set', 0), n)
        if pi is None:
            return None
        return self.offer(pi, c['here'], c.get('poi', 0), w_talk(c['here'], 0,
                                                                    c.get('jumps', 0)),
                          self.g['nodes'][c['here']]['tier'])

    def board_of(self, c):
        """(24.9) the talk's BOARD, drawn once a talk: c['board'] the offers,
        c['board_rows'] their {B1}..{B3} labels (the NAME, 16 cells, a space,
        the PAY)"""
        if 'board' not in c:
            c['board'] = self.board(c['here'], c.get('poi', 0), c.get('sfac', 0),
                                    c.get('dry', False))
            c['board_rows'] = [board_row(self, o) for o in c['board']]
            c['board_dest'] = [board_dest(self, o, c['here']) for o in c['board']]
        return c['board']

    def cond(self, c, name, vals):
        if name == 'ifboard':
            return 1 <= vals[0] <= len(self.board_of(c))
        if name == 'ifrep':
            return stand(self.m, vals[0]) >= (vals[1] - 256 if vals[1] & 0x80 else vals[1])
        if free_slot(self.m) is None:
            c['msn_why'] = 'LOG FULL'
            return False
        o = self._resolve(c, vals[0])
        if o is not None and self.in_log(o['hdr']):
            c['msn_why'] = 'ALREADY TAKEN'
            return False
        if o is None:
            c['msn_why'] = 'NO PLACE FOR IT'
            return False
        c['msn_why'] = None
        return True

    def act(self, c, name, vals):
        if 'here' in c:                     # (HERE: RRRN_NODE, ms_res's and st_tpl's)
            self.here = c['here']
        if name == 'board':                 # (24.9) offer N pending, on to its talk
            b = self.board_of(c)
            if not 1 <= vals[0] <= len(b):
                return
            o = self.pending = b[vals[0] - 1]
            c['v'] = [o['pay'], o['v1']]
            c['place'] = self.offer_place(o, c.get('poi', 0xFF))
            c['board_go'] = o['hdr']
        elif name == 'rep':
            rep(self.m, vals[0], vals[1] - 256 if vals[1] & 0x80 else vals[1])
        elif name == 'unbar':               # (24.10, M4R) the fine's clearing
            f = c.get('sfac', 0)
            if 1 <= f <= 6:
                self.m[O_STAND + f - 1] = (REP_BAR + 1) & 255
        elif name == 'mission':
            o = self._resolve(c, vals[0])
            self.talk_slot = self.accept(o, c['here'], c.get('poi', 0xFF), c)
            if vals[0] == 0:                # (24.9.1) a BOARD offer taken: its draw
                import rrship               # row off the station's board for the run
                self.stns = rrship.board_take(self.stns, self.bmask, c['here'], c.get('poi', 0xFF),
                                              o['row'])
            c['stepped'] = True             # (a mission begun: not a step's end)
            c['v'] = [o['pay'], o['v1']]
            c['place'] = self.entry_place(self.talk_slot)
        elif name == 'mstep':
            k = self.talk_slot
            if k is None:
                return
            c['stepped'] = True
            if vals[0] == 0:
                n = back_refund(self.g, entry(self.m, k))
                if n:                       # (24.4.1.4) THE WAY BACK, part refunded
                    c['jfuel'] = min(c.get('jcap', 255), c.get('jfuel', 0) + n)
                self.end(k, DONE, c)
            elif vals[0] == 0xFF:
                self.end(k, FAILED, c)
            elif vals[0] == MSTEP_OPEN:     # (24.11.1) the step left OPEN: no
                self.m[k * ML_SIZE + ML_STATE] &= ~MLS_FIRED & 255  # talk-end
                #                             FAILED, and its place fires again
            else:
                self.advance(k, vals[0])
                c['place'] = self.entry_place(k)

    def have_cargo(self, c):
        k = self.talk_slot
        if k is None:
            return 0
        return sum(n for i, n in c['hold'] if i == I_MSN0 + k)

    def give_cargo(self, c, n):
        """-> units left behind"""
        import rrship
        k = self.talk_slot
        if k is None:
            return 0
        h, arm, left = rrship.hold_give([x for x in c['hold']] + [(0, 0)] * (rrship.CELLS - len(c['hold'])),
                                        c['arm'], c['mask'], c['hdmg'], I_MSN0 + k, n)
        c['hold'], c['arm'] = h, arm
        self.m[k * ML_SIZE + ML_STATE] |= MLS_CARGO
        return left

    def take_cargo(self, c, n):
        import rrship
        k = self.talk_slot
        if k is not None:
            c['hold'], c['arm'] = rrship.hold_take(c['hold'], I_MSN0 + k, n, c['arm'])

    # -- the DOCK (24.6, 2026-12-13: STN's st_mdock)
    def dock_talk(self, node, poi, fresh):
        """A station's dock in a run (24.6 DOCK): the first entry, in slot
        order, RESOLVED on NODE at POI or 0FFh, whose step is a DOCK - and
        NOT FIRED unless the dock is FRESH (the run's DOCK byte 0 before
        it): a desk talk shows ONCE a visit, so its NOT YET (`dock`) and any
        END come back to the menu, and it shows again at the next docking.
        Marked FIRED -> its slot, or None"""
        for k in range(LOG_N):
            e = entry(self.m, k)
            if not e['set'] or not e['state'] & MLS_RES or e['tnode'] != node \
                    or e['tpoi'] not in (0xFF, poi):
                continue
            if e['state'] & MLS_FIRED and not fresh:
                continue
            if self.step(e['hdr'], e['step'])['kind'] != MS_DOCK:
                continue
            self.m[k * ML_SIZE + ML_STATE] |= MLS_FIRED
            return k
        return None

    # -- the talk's end (24.6)
    def talk_end(self, c):
        """a STEP's talk ended: an ARRIVE/SHORT step without KILL/GONE and
        no mstep -> FAILED (decision 7's backstop)"""
        k = self.talk_slot
        if k is None or c.get('stepped') or not active(self.m, k):
            return
        e = entry(self.m, k)
        st = self.step(e['hdr'], e['step'])
        if st['kind'] != MS_DOCK and not st['mflags'] & (MF_KILL | MF_GONE):
            self.end(k, FAILED, c)

    def ship_gone(self, k, killed):
        """(24.6) a KILL or GONE step's ship gone - (25.8) the END MISSION's
        fight not won places the same step again (open, at its body: fought
        again there), never FAILED"""
        e = entry(self.m, k)
        h = self.header(e['hdr'])
        st = self.step(e['hdr'], e['step'])
        if st['mflags'] & MF_KILL and not killed:
            if k == END_SLOT:
                self.advance(k, e['step'], False)
            else:
                self.end(k, FAILED)
        elif e['step'] >= h['steps']:
            self.end(k, DONE)
        else:
            self.advance(k, e['step'] + 1, False)

    # -- the lanes (24.7)
    def depart(self):
        """a lane's departure: every IN-SYSTEM mission FAILS"""
        for k in range(LOG_N):
            if active(self.m, k) and self.m[k * ML_SIZE + ML_LANES] == ML_INSYS:
                self.end(k, FAILED)

    def arrive(self):
        """a lane's arrival: a counted mission loses a lane; at 0 LAPSED"""
        for k in range(LOG_N):
            b = k * ML_SIZE + ML_LANES
            if active(self.m, k) and 1 <= self.m[b] <= 253:
                self.m[b] -= 1
                if not self.m[b]:
                    self.end(k, LAPSED)

    # -- the board (24.9)
    def eligible(self, pi, sfac, tier, dry):
        h = self.header(pi)
        if not h['givers'] & G_STATION or not h['weight']:
            return False
        if h['facs'] and (not sfac or not h['facs'] >> (sfac - 1) & 1):
            return False
        if not h['tlo'] <= tier <= h['thi']:
            return False
        if h['scope'] & SC_DRY and not dry:
            return False
        if h['scope'] & SC_TRUSTED and (not sfac or stand(self.m, sfac) < REP_TRUST):
            return False
        return True

    def pg_header(self, node, poi, rec):
        """(REGULUS-SPEC 23.18.7) THE GUARANTEED MEETING's BOARD arm: run_pguar
        is C0h | node (rrenc.pg_lane found no meeting ARRIVE to fire at the
        lane's gate, the system has a station) and `poi` is the system's
        ROTATION START (pg_station: the station 24.9.4's quota seeds first,
        a row always) -> the first MEETING header of THE POOL (pool order,
        eligible or not) whose pilot is not met this run (pmeet), or None"""
        import rrgal
        both = rrgal.PG_USED | rrgal.PG_BOARD
        if self.pguar & both != both or self.pguar & rrgal.PG_NODE != node \
                or not pg_station(self.gseed, node, rec, poi):
            return None
        import rrenc
        for pi in self.headers():
            c = rrenc.set_card(self.pool[pi]['set'])
            if c and not self.pmeet >> c & 1:
                return pi
        return None

    def board(self, node, poi, sfac, dry):
        """-> up to 3 offers (dict as offer(), 'row' its DRAW row 0..2). THE
        STATION's board, rolled once a run (24.9.1, the owner's correction of
        2026-12-12: w_board has no RRRN_JUMPS): the rows drawn from the
        eligible headers whatever the log holds, so coming back - after any
        lanes - draws the same three; then a row is SHOWN unless the
        station's run record has it TAKEN (rrship.board_taken) or its header
        is in the log (held)"""
        import rrship
        taken = rrship.board_taken(self.stns, self.bmask, node, poi)
        tier = self.g['nodes'][node]['tier']
        cand = [pi for pi in self.headers() if self.eligible(pi, sfac, tier, dry)][:BOARD_ELIG]
        ins = [pi for pi in cand if not self.header(pi)['scope'] & SC_CROSS]
        crs = [pi for pi in cand if self.header(pi)['scope'] & SC_CROSS]
        out = []
        rec = self.rec if self.here == node else None
        q = board_quota(self.gseed, node, rec, poi)
        gu = self.pg_header(node, poi, rec)     # (23.18.7) the guaranteed meeting
        for r in range(q):
            grp = (ins or crs) if r == 0 else (crs or ins)
            grp = [pi for pi in grp if pi not in [o['hdr'] for o in out]]
            if not grp:
                grp = [pi for pi in cand if pi not in [o['hdr'] for o in out]]
            if not grp:
                break
            w = w_board(node, poi, r)
            x = in_hash(self.gseed, w)
            if gu is not None and r == q - 1 and gu not in [o['hdr'] for o in out]:
                pi = gu                         # (23.18.7: the LAST row, replaced)
            else:
                tot = sum(self.header(pi)['weight'] for pi in grp)
                y = ((x >> 8) * tot) >> 8
                for pi in grp:
                    if y < self.header(pi)['weight']:
                        break
                    y -= self.header(pi)['weight']
            o = self.offer(pi, node, poi, x, tier)
            if o is not None:
                o['row'] = r
                out.append(o)
        return [o for o in out if not taken >> o['row'] & 1 and not self.in_log(o['hdr'])]


def board_dest(run, o, here):
    """(24.9.2, 2026-12-12: "tell us what system ... BEFORE we accept it")
    where an offer's step 1 goes, {Dn}: `IN THIS SYSTEM` on HERE's node,
    else the system's name, `, ` and its jumps from HERE (`1 JUMP`, `n
    JUMPS`; a move is at most MOVE_MAX lanes, so one digit)"""
    t = o['tnode']
    if t == here:
        return 'IN THIS SYSTEM'
    d = hops(run.g, here)[t]
    assert 1 <= d <= 9
    return '%s, %d JUMP%s' % (run.g['nodes'][t]['name'], d, '' if d == 1 else 'S')


def board_row(run, o):
    """(24.9) an offer's board label: its NAME padded to 16 cells, a space,
    the PAY"""
    return '%-16s %d' % (run.pool[o['hdr']].get('name', '?'), o['pay'])


# ---------------------------------------------------------------- the log page (24.13)
# (24.13.1, Concept A, 2026-12-11) THE PAGE'S WORDS: fixed columns, a right
# field ending at cell LOG_W - 1. The PREPOSITION by verb type: TO for GO,
# DELIVER and a CHAIN's GO; otherwise AT once the PLACE is known (resolved,
# in HERE's system: SCR's nv_ltpoi), else IN - and REFUEL is AT either way
LOG_W = 40
PREP_TO = (0, 1, 6)
# STANDING's BANDS (24.13.2): the words for a standing s, by the thresholds
# below - TRUSTED s >= REP_TRUST, FRIENDLY 1..3, NEUTRAL 0, WARY -1..-4,
# HOSTILE -5..-7 (the HOLD fire's dice), BARRED s <= REP_BAR. HOSTILE and
# BARRED are HOT. SCR's nv_lbt holds BAND_T
BAND_T = (REP_TRUST, 1, 0, -4, REP_BAR + 1)
BANDS = ('TRUSTED', 'FRIENDLY', 'NEUTRAL', 'WARY', 'HOSTILE', 'BARRED')
BAND_HOT = 4                    # bands from it on: HOT


def prep(t, known):
    """a verb type, the place known? -> 'TO', 'AT' or 'IN'"""
    if t in PREP_TO:
        return 'TO'
    return 'AT' if known or t == 5 else 'IN'


def band(s):
    """a signed standing -> its band's index (BANDS)"""
    k = 0
    while k < len(BAND_T) and s < BAND_T[k]:
        k += 1
    return k


def _right(left, right):
    """a row: left, at least a space, right ending at cell LOG_W - 1"""
    return left + ' ' * max(1, LOG_W - len(left) - len(right)) + right


def entry_rows(e, name, t, steps, fac, place, known, d):
    """(24.13.1) one entry's rows: e (entry()), its NAME, its type and step
    count, the giver's faction word, the PLACE's name (the POI's when known,
    else the target system's), the hops to it from HERE (None: unreached) ->
    (row1, row2, row3, hot): hot True when row 3's STAY IN SYSTEM (cells
    2..15) is HOT"""
    r1 = _right(name, fac)
    r2 = '> %s %s %s' % (TYPES[t][0], prep(t, known), place)
    if d is not None:
        r2 = _right(r2, 'HERE' if d == 0 else '1 JUMP' if d == 1 else '%d JUMPS' % d)
    items = []
    if e['lanes'] == ML_INSYS:
        items.append('STAY IN SYSTEM')
    if e['state'] & MLS_CARGO:
        items.append('CARGO ABOARD')
    if steps > 1:
        items.append('STEP %d OF %d' % (e['state'] & MLS_STEP, steps))
    if 1 <= e['lanes'] <= 3:
        items.append('EXPIRES IN %d' % e['lanes'])
    r3 = _right('  ' + '  '.join(items[:2]), '%d CR' % e['pay'])
    return r1, r2, r3, e['lanes'] == ML_INSYS


def log_rows(run, here=None, poi=None):
    """-> each busy slot's rows as SCR's page puts them (entry_rows; the END
    MISSION's slot 6 last: 25.4, nv_llist - the page puts ITS row 2 alone, at
    screen row 1, 24.13.2: the player's six at 2 + 3k). here: HERE's node (run.here by
    default); poi {slot: the place's name} for an entry whose place is
    known in HERE's system (nv_ltpoi's POI's name)"""
    import rrgal
    here = run.here if here is None else here
    poi = poi or {}
    lanes = rrgal.hops(run.g, here) if here is not None else {}
    out = []
    for k in range(LOG_N):
        if not active(run.m, k):
            continue
        e = entry(run.m, k)
        h = run.header(e['hdr'])
        known = k in poi and e['tnode'] == here
        out.append(entry_rows(
            e, run.pool[e['hdr']].get('name', '?'), h['type'], h['steps'],
            rrfac.FACTIONS[run.g['nodes'][e['gnode']]['faction']]['word'],
            poi[k] if known else run.g['nodes'][e['tnode']]['name'], known,
            lanes.get(e['tnode'])))
    return out


def standing_rows(m):
    """(24.13.2) the STANDING strip: three rows of two factions (1..6), each
    20 cells - the word (nv_fname's), the band at cell 11 -> [(row, [hot
    spans (first cell, end cell)])]"""
    out = []
    for r in range(3):
        row, hot = '', []
        for f in (2 * r + 1, 2 * r + 2):
            c = 20 * (f - 2 * r - 1)
            row = row.ljust(c) + rrfac.WORDS[f]
            row = row.ljust(c + 11)
            b = band(stand(m, f))
            if b >= BAND_HOT:
                hot.append((len(row), len(row) + len(BANDS[b])))
            row += BANDS[b]
        out.append((row, hot))
    return out


# ---------------------------------------------------------------- the equates
def emit(out_dir):
    L = ['; rrmsngen.inc - GENERATED by tools/rrmsn.py --emit (REGULUS-SPEC 24). Never edit.',
         'MS_TRIGM     equ %d' % TRIG_MISSION, 'MS_TRIGS     equ %d' % TRIG_STEP,
         'MS_BACKP     equ %d' % BACK_P, 'MS_BACKM     equ %d' % BACK_MULT,
         'MS_BACKJF    equ %d' % BACK_JF,
         'MS_MOVEMAX   equ %d' % MOVE_MAX,
         'MS_BACKMAX   equ %d' % BACK_MAX,
         'MS_POIMAX    equ %d' % _N().MAX_POI,
         'MS_PAYR      equ %d' % PAY_R, 'MS_BCAP      equ %d' % BOARD_CAP,
         'MS_CAPSALT   equ %d' % CAP_SALT, 'MS_BROWS     equ %d' % BOARD_ROWS, 'MS_CONPAY    equ %d' % CON_PAY, 'MS_CONAB     equ %d' % CON_ABANDON,
         'MS_REPMIN    equ %d' % REP_MIN, 'MS_REPMAX    equ %d' % REP_MAX,
         'MS_REPBAR    equ %d' % REP_BAR, 'MS_REPTRUST  equ %d' % REP_TRUST,
         'MS_FINE      equ %d' % FINE_CR, 'MS_SSALT     equ 0%04Xh' % MSITE_SALT,
         'MS_DOCK      equ 0%02Xh' % MS_DOCK,
         'MF_SITE      equ %d' % MF_SITE, 'MF_ANY       equ %d' % MF_ANY,
         'MF_KILL      equ %d' % MF_KILL, 'MF_GONE      equ %d' % MF_GONE,
         'MF_FIXED     equ %d' % MF_FIXED,
         'MS_KNEB      equ %d' % _N().K_NEBULA, 'MS_PCSITE    equ %d' % _E().PC_SITE,
         'MS_PCANCH    equ %d' % (1 << (_N().K_PLANET - 1) | 1 << (_N().K_BELT - 1)),
         'MS_SFRIVAL   equ 0%02Xh' % SFAC_RIVAL, 'MS_SFGIVER   equ 0%02Xh' % SFAC_GIVER,
         'MSC_CROSS    equ %d' % SC_CROSS, 'MSC_DRY      equ %d' % SC_DRY,
         'MSC_TRUSTED  equ %d' % SC_TRUSTED, 'MS_GSTATION  equ %d' % G_STATION,
         'MW_HERE      equ %d' % W_HERE, 'MW_NEAR      equ %d' % W_NEAR,
         'MW_FACTION   equ %d' % W_FACTION, 'MW_GOAL      equ %d' % W_GOAL,
         'MW_GIVER     equ %d' % W_GIVER, 'MW_RIVAL     equ %d' % W_RIVAL,
         'MS_NAMEB     equ %d' % NAME_BYTES, 'MS_SFMSN     equ %d' % SF_MSN,
         'MS_IMSN0     equ %d' % I_MSN0, 'ML_N         equ %d' % LOG_N,
         'ML_SIZE      equ %d' % ML_SIZE, 'ML_PLAYER    equ %d' % PLAYER_N,
         'ML_SET       equ %d' % ML_SET, 'ML_HDR       equ %d' % ML_HDR,
         'ML_STATE     equ %d' % ML_STATE, 'ML_GNODE     equ %d' % ML_GNODE,
         'ML_GPOI      equ %d' % ML_GPOI, 'ML_TNODE     equ %d' % ML_TNODE,
         'ML_TPOI      equ %d' % ML_TPOI, 'ML_LANES     equ %d' % ML_LANES,
         'ML_PAY       equ %d' % ML_PAY, 'ML_INSYS     equ 0%02Xh' % ML_INSYS,
         'ML_NOLIM     equ 0%02Xh' % ML_NOLIM,
         'MLS_STEP     equ %d' % MLS_STEP, 'MLS_CARGO    equ %d' % MLS_CARGO,
         'MLS_SITE     equ %d' % MLS_SITE, 'MLS_RES      equ %d' % MLS_RES,
         'MLS_FIRED    equ %d' % MLS_FIRED, 'MLS_ANY      equ %d' % MLS_ANY,
         '%macro MS_RIVALS 0',
         'ms_rivalt:   db ' + ', '.join(str(x) for x in RIVAL) + '  ; (24.4.2) a faction\'s rival',
         '%endmacro',
         '%macro MS_VERBS 0',
         'ms_verbs:    db ' + ", 0, ".join("'%s'" % TYPES[t][0] for t in range(8))
         + ", 0  ; (24.13) a type's verb, the log page's",
         '%endmacro',
         '%macro MS_BANDS 0',
         'ms_bandt:    db ' + ', '.join(str(x) for x in BAND_T)
         + '  ; (24.13.2) STANDING\'s bands: the thresholds',
         'ms_bands:    db ' + ", 0, ".join("'%s'" % w for w in BANDS) + ', 0',
         'MS_BANDN     equ %d' % len(BAND_T), 'MS_BANDHOT   equ %d' % BAND_HOT,
         '%endmacro']
    p = os.path.join(out_dir, 'rrmsngen.inc')
    open(p, 'w').write('\n'.join(L) + '\n')
    print('rrmsn: ' + p)


# ---------------------------------------------------------------- the selfcheck
def _expect_bad(fn, what):
    try:
        r = fn()
    except (AssertionError, ValueError, KeyError, SystemExit):
        return
    if r:
        return
    raise AssertionError('red arm passed: ' + what)


def selfcheck():
    import rrgal
    # (24.13.1, 24.13.2) the log page's words: the prepositions, the bands
    assert [prep(t, True) for t in range(8)] == ['TO', 'TO', 'AT', 'AT', 'AT', 'AT', 'TO', 'AT']
    assert [prep(t, False) for t in range(8)] == ['TO', 'TO', 'IN', 'IN', 'IN', 'AT', 'TO', 'IN']
    assert [BANDS[band(s)] for s in (15, 4, 3, 1, 0, -1, -4, -5, -7, -8, -16)] == \
        ['TRUSTED', 'TRUSTED', 'FRIENDLY', 'FRIENDLY', 'NEUTRAL', 'WARY', 'WARY', 'HOSTILE',
         'HOSTILE', 'BARRED', 'BARRED'], 'the bands'
    _m = new_block()
    _m[O_STAND + 2] = (REP_BAR) & 0xFF
    _sr = standing_rows(_m)
    assert all(len(r) <= LOG_W for r, _ in _sr) and _sr[1][1] == [(11, 17)], _sr
    _e = dict(lanes=ML_INSYS, state=2 | MLS_CARGO, pay=220)
    assert entry_rows(_e, 'THE SPARE PUMP', 1, 2, 'MERIDIAN', 'DUNOS', True, 0) == (
        'THE SPARE PUMP' + ' ' * 18 + 'MERIDIAN', '> DELIVER TO DUNOS' + ' ' * 18 + 'HERE',
        '  STAY IN SYSTEM  CARGO ABOARD' + ' ' * 4 + '220 CR', True), 'entry_rows'
    _e = dict(lanes=2, state=1, pay=300)
    assert entry_rows(_e, 'X', 4, 1, 'THE ORG', 'ZANA', False, 1)[1:3] == (
        '> MEET IN ZANA' + ' ' * 20 + '1 JUMP', '  EXPIRES IN 2' + ' ' * 20 + '300 CR'), 'IN'
    # the records round-trip
    h = dict(steps=3, type=6, givers=G_STATION, facs=1, tlo=1, thi=7, weight=12, limit=6,
             scope=SC_CROSS, rival=0, chunk=2, node=9, v0=600, v1=250)
    r = read_header(header_bytes(h))
    assert all(r[k] == v for k, v in h.items()), r
    s = dict(kind=24, places=0x1FF, where=where_byte('faction SCALLYWAGS'), mflags=MF_KILL,
             model=0, spawn=1, ship=3, sfac=SFAC_RIVAL, chunk=1, node=4, v0=0, v1=0, atonce=True)
    r = read_step(step_bytes(s))
    assert r['where'] == W_FACTION << 5 | 3 and r['flags'] == EF_ATONCE and r['mflags'] == MF_KILL
    assert where_byte('giver dock') == W_GIVER << 5 | 1
    # the names, reversed at the end
    nb = b'XX' + names_bytes(['ONE', 'TWO'])
    assert name_of(nb, 0) == 'ONE' and name_of(nb, 1) == 'TWO'
    # the rivals (24.4.2's table)
    assert RIVAL[1:] == [3, 3, 1, 3, 1, 5], RIVAL
    # pay: x1 at tier 0, x2.75 at 7; the in-tier randomness PAY_R..PAY_R + 7 / 32
    # (20..27 since 2026-12-14's round 4; 28..35 until then)
    assert scale(100, 0) == 100 and scale(100, 7) == 275 and scale(65535, 7) == 65535
    assert pay(256, 0, 4) == 8 * (PAY_R + 4) and pay(256, 0, 0) == 8 * PAY_R and pay(256, 0, 7) == 8 * (PAY_R + 7)
    assert pay(256, 0, 4, back=True) == 8 * (PAY_R + 4) * BACK_MULT
    # (24.4.1.4) THE WAY BACK: a DONE deeper than the giver's node refunds
    # BACK_JF units of jump fuel (to the tank's cap) - RED: level, shallower
    import rrgal as _G
    _g = _G.galaxy(0x1234)
    _d = depth(_g)
    _a = next(i for i in range(len(_g['nodes'])) if any(_d[j] > _d[i] for j in _g['nodes'][i]['nb']))
    _b = next(j for j in _g['nodes'][_a]['nb'] if _d[j] > _d[_a])
    assert back_refund(_g, dict(gnode=_a, tnode=_b)) == BACK_JF
    assert back_refund(_g, dict(gnode=_b, tnode=_a)) == 0, 'red arm: forward refunds nothing'
    assert back_refund(_g, dict(gnode=_a, tnode=_a)) == 0, 'red arm: in-system refunds nothing'
    _r = Run(_g, 0x1234, [])
    _r.m[0:ML_SIZE] = bytes([1, 0, 1, _a, 0xFF, _b, 0xFF, ML_NOLIM, 0, 0])
    _r.talk_slot = 0
    for _jf, _cap, _want in ((0, 6, BACK_JF), (5, 6, 6)):
        _c = dict(jfuel=_jf, jcap=_cap, hold=[])
        _r.m[0:ML_SIZE] = bytes([1, 0, 1, _a, 0xFF, _b, 0xFF, ML_NOLIM, 0, 0])
        _r.act(_c, 'mstep', [0])
        assert _c['jfuel'] == _want and not active(_r.m, 0), (_c, _want)
    # standing: clamp, price, the bar
    m = new_block()
    rep(m, 2, -40)
    assert stand(m, 2) == -16 and not dock_ok(stand(m, 2))
    rep(m, 2, 100)
    assert stand(m, 2) == 15
    assert price(100, -16) == 125 and price(100, 15) == 81 and price(100, 0) == 100
    assert dock_ok(-7) and not dock_ok(-8)
    # placement: forward unless the rare draw; never backward for here/giver/goal
    nf = nb_ = 0
    for seed in range(1, 40):
        g = rrgal.galaxy(seed)
        dep = depth(g)
        o = g['home']
        for x in range(0, 65536, 997):
            d, d2 = x >> 8, x & 255
            p = place(g, where_byte('near 2'), o, o, 1, dict(rival=0), d, d2)
            assert p is not None
            nd, back = p
            assert 1 <= hops(g, o)[nd] <= 2
            assert back == (dep[nd] > dep[o])
            if back:
                nb_ += 1
            else:
                nf += 1
            if back:
                fwd = [i for i in range(len(g['nodes'])) if 1 <= hops(g, o)[i] <= 2
                       and dep[i] <= dep[o]]
                assert d < BACK_P or not fwd
        assert place(g, where_byte('goal'), o, o, 1, {}, 0, 0) == (g['regulus'], False)
    assert nb_ * 6 < nf, (nb_, nf)       # backward is rare
    # the log: accept, lanes, lapse, depart, the sweep
    g = rrgal.galaxy(7)
    pool = [dict(set=3, raw=header_bytes(dict(h, scope=SC_CROSS, limit=2, steps=2))),
            dict(set=3, raw=step_bytes(dict(s, where=where_byte('near 2'), mflags=0))),
            dict(set=3, raw=step_bytes(dict(kind=MS_DOCK, where=where_byte('giver dock'),
                                            places=PC_STATION)))]
    run = Run(g, 7, pool)
    o = run.offer(0, g['home'], 3, w_board(g['home'], 3, 0), g['nodes'][g['home']]['tier'])
    assert o is not None
    k = run.accept(o, g['home'], 3)
    assert k == 0 and count(run.m) == 1 and run.can(0) == 'ALREADY TAKEN'
    e = entry(run.m, 0)
    assert e['lanes'] == hops(g, g['home'])[e['tnode']] + 2 and e['step'] == 1
    run.advance(0, 2)
    e = entry(run.m, 0)
    assert e['tnode'] == g['home'] and e['tpoi'] == 3 and e['state'] & MLS_RES
    run.m[ML_LANES] = 1
    run.arrive()
    assert not active(run.m, 0) and run.said == ['MISSION LAPSED']
    # an in-system mission fails on a departure
    pool[0]['raw'] = header_bytes(dict(h, scope=0, steps=2))
    k = run.accept(run.offer(0, g['home'], 3, 99, 0), g['home'], 3)
    assert entry(run.m, k)['lanes'] == ML_INSYS
    run.depart()
    assert not active(run.m, k) and run.said[-1] == 'MISSION FAILED'
    # the sweep takes the slot's crates, nothing else
    run.accept(run.offer(0, g['home'], 3, 99, 0), g['home'], 3)
    c = dict(hold=[(I_MSN0, 1), (I_MSN0 + 1, 1), (2, 5)])
    run.end(0, DONE, c)
    assert c['hold'] == [(0, 0), (I_MSN0 + 1, 1), (2, 5)] and run.m[O_MDONE] == 1
    # only ACTIVE missions count: six take the log, an ended one frees a slot
    for _ in range(PLAYER_N):
        pi = len(pool)
        pool += [dict(set=3, raw=header_bytes(dict(h, scope=0, steps=1))), pool[1]]
        run.accept(run.offer(pi, g['home'], 3, 5, 0), g['home'], 3)
    assert count(run.m) == 6 and run.can(None) == 'LOG FULL' and free_slot(run.m) is None
    run.end(2, ABANDONED)
    assert free_slot(run.m) == 2
    # the endgame's slot is never a player's
    assert all(not active(run.m, END_SLOT) for _ in [0])
    # the talk's end: an ARRIVE step's talk with no mstep FAILS; a KILL waits
    run2 = Run(g, 7, [dict(set=3, raw=header_bytes(dict(h, steps=1, scope=0))),
                      dict(set=3, raw=step_bytes(dict(s, where=0, mflags=0)))])
    run2.talk_slot = run2.accept(run2.offer(0, g['home'], 3, 5, 0), g['home'], 3)
    run2.talk_end({})
    assert not active(run2.m, 0)
    # (24.11.1) `mstep open`: the FIRED step left OPEN - unFIRED, the same
    # step and place, no talk-end FAILED (the RED ARM is the line above:
    # the same talk ended with no mstep FAILS)
    run2.talk_slot = run2.accept(run2.offer(0, g['home'], 3, 5, 0), g['home'], 3)
    e0 = entry(run2.m, 0)
    run2.m[ML_STATE] |= MLS_FIRED
    c2 = {}
    run2.act(c2, 'mstep', [MSTEP_OPEN])
    run2.talk_end(c2)
    e1 = entry(run2.m, 0)
    assert active(run2.m, 0) and e1 == e0 and not e1['state'] & MLS_FIRED, (e0, e1)
    run2.end(0, ABANDONED)
    run2.pool[1]['raw'] = step_bytes(dict(s, where=0, mflags=MF_KILL))
    run2.talk_slot = run2.accept(run2.offer(0, g['home'], 3, 5, 0), g['home'], 3)
    run2.talk_end({})
    assert active(run2.m, 0)
    run2.ship_gone(0, killed=False)
    assert not active(run2.m, 0)
    # (25.8) THE END MISSION'S FIGHT MUST BE WON: slot 6's KILL step not won
    # is placed AGAIN (open, resolved at its body), never FAILED; won, the
    # next step. The ordinary slot above FAILED (the RED ARM: the old rule)
    run6 = Run(g, 7, [dict(set=27, raw=header_bytes(dict(h, steps=2, scope=SC_CROSS))),
                      dict(set=27, raw=step_bytes(dict(s, where=0, mflags=MF_FIXED | MF_KILL,
                                                       model=5, places=1 << 4))),
                      dict(set=27, raw=step_bytes(dict(s, where=0, mflags=MF_FIXED, model=0,
                                                       places=1)))])
    b6 = END_SLOT * ML_SIZE
    run6.m[b6:b6 + ML_SIZE] = bytes([27, 0, 1 | MLS_RES | MLS_FIRED, g['home'], 0xFF,
                                     g['home'], 5, ML_NOLIM, 0, 0])
    run6.ship_gone(END_SLOT, killed=False)
    e6 = entry(run6.m, END_SLOT)
    assert active(run6.m, END_SLOT) and e6['step'] == 1 and e6['tpoi'] == 5 \
        and e6['state'] & MLS_RES and not e6['state'] & MLS_FIRED, e6
    run6.m[b6 + ML_STATE] |= MLS_FIRED
    run6.ship_gone(END_SLOT, killed=True)
    e6 = entry(run6.m, END_SLOT)
    assert e6['step'] == 2 and e6['tpoi'] == 0 and e6['state'] & MLS_RES, e6
    # (24.4.5) MISSION SITES: made at placement, KNOWN, the place; released
    # when the step moves on or the mission ends; a full table is NO PLACE
    # FOR IT at an offer and ANY of its classes mid-chain
    S = rrsite()
    msn = [dict(set=3, raw=header_bytes(dict(h, scope=SC_CROSS, limit=4, steps=3))),
           dict(set=3, raw=step_bytes(dict(kind=0, where=where_byte('near 2'), mflags=MF_SITE,
                                           model=28, places=2, talk=0))),
           dict(set=3, raw=step_bytes(dict(kind=0, where=where_byte('giver'), mflags=MF_SITE,
                                           model=51, places=2))),
           dict(set=3, raw=step_bytes(dict(kind=MS_DOCK, where=where_byte('giver dock'),
                                           places=PC_STATION)))]
    home = g['home']
    rec = bytearray(512)
    run3 = Run(g, 7, msn, here=home, rec=rec)
    o = run3.offer(0, home, 3, 1234, g['nodes'][home]['tier'])
    k = run3.accept(o, home, 3)
    e = entry(run3.m, k)
    assert e['state'] == 1 | MLS_SITE | MLS_RES and e['tpoi'] == 0, e
    rt = S.GEN_BYTES
    node, ks, fac, pay_, seed = struct.unpack_from('<BBBBH', run3.sites, rt)
    assert (node, ks, fac, pay_) == (o['tnode'], S.K_MSN | S.ST_KNOWN << 6,
                                     g['nodes'][home]['faction'], k) and seed & 255 == 28
    assert seed == msite_seed(7, o['tnode'], 1, k, 28) and run3.show
    run3.advance(k, 2)                  # 'giver': HERE, record 0 again
    e = entry(run3.m, k)
    assert e['tnode'] == home and e['tpoi'] == 0 and run3.sites[rt] == home
    assert run3.sites[rt + 4] == 51
    rec[3] = 1                          # its POI in HERE's record: spent at release
    rec[S.N.SYS_HEAD + 9], rec[S.N.SYS_HEAD + 11] = S.K_MSN, S.SITE_RUNTIME
    run3.advance(k, 3)
    e = entry(run3.m, k)
    assert e['state'] & MLS_RES and not e['state'] & MLS_SITE and site_free(run3.sites) == 1
    assert rec[S.N.SYS_HEAD + 9] == S.K_MSN | S.SITEF_SPENT and run3.lost
    assert run3.sites[rt + 1] == S.K_MSN | S.ST_SPENT << 6, 'HELD while HERE has its POI'
    run3.end(k, DONE)
    for r in range(S.RT_N):             # the table full: no offer, ANY mid-chain
        run3.sites[rt + r * S.RT_BYTES + 1] = 1
    assert run3.offer(0, home, 3, 1234, 0) is None, 'an offer with no record for its site'
    run3.sites[rt + 1] = 0
    k = run3.accept(run3.offer(0, home, 3, 1234, 0), home, 3)
    assert entry(run3.m, k)['state'] & MLS_RES and site_free(run3.sites) is None
    run3.advance(k, 2)                  # (its own record released, then made again)
    assert entry(run3.m, k)['state'] & MLS_RES and run3.sites[rt + 4] == 51
    run3.m[k * ML_SIZE + ML_STATE] = 1 | MLS_SITE | MLS_ANY     # (a full table's step 1)
    run3.advance(k, 2, False)           # (NAV's placement: an ordinal, ne_mhere's)
    e = entry(run3.m, k)
    assert not e['state'] & (MLS_SITE | MLS_ANY | MLS_RES), e
    ordn = e['tpoi']
    run3.m[k * ML_SIZE + ML_STATE] = 1 | MLS_SITE | MLS_ANY
    run3.advance(k, 2)                  # (24.4.4, 2026-12-11) STN's: on HERE's node
    e = entry(run3.m, k)                # RESOLVED at once (ms_res), by the tiers
    assert e['state'] & (MLS_SITE | MLS_ANY | MLS_RES) == MLS_RES and e['tpoi'] == resolve(
        ordn, run3.step(0, 2)['places'], poi_classes(rec), run3.vis), e
    assert run3.entry_place(k) == poi_name(rec, e['tpoi']), 'its {PLACE} the POI\'s name'
    run3.here = (home + 1) % len(g['nodes'])    # (elsewhere: the node's name, RED)
    assert run3.entry_place(k) == g['nodes'][home]['name']
    run3.here = home
    assert run3.sites[rt + 1] == S.K_MSN | S.ST_KNOWN << 6, 'an ANY step frees no record'
    # the pack's rules, with red arms
    import rrtalk
    t_ok = rrtalk.load(lines=['talk T', 'node A', 'who pilot', 'text HI',
                              'choice YES : mstep done -> END'], path='/x.txt')
    t_bad = rrtalk.load(lines=['talk T', 'node A', 'who pilot', 'text HI',
                               'choice YES : mstep done -> END', 'choice NO -> END'], path='/x.txt')
    ms = dict(name='A', steps=[dict(kind=0, where=0, places=2, talk='T')])
    assert check_mission(ms, t_ok) == []
    _expect_bad(lambda: check_mission(ms, t_bad), 'an END without an mstep')
    t_bad[0]['failend'] = True
    assert check_mission(ms, t_bad) == []
    # (23.19.9) RED ARM: a weight past WEIGHT_MAX would read as CROSS on the board
    assert check_mission(dict(ms, weight=WEIGHT_MAX), t_ok) == []
    _expect_bad(lambda: check_mission(dict(ms, weight=WEIGHT_MAX + 1), t_ok),
                'a weight past the board\'s 7 bits')
    # a ROLL is walked outcome by outcome: the SECOND reaching END bare is
    # an uncovered end, and an mstep in every outcome covers the choice
    roll = ['talk T', 'node A', 'who pilot', 'text HI', 'choice GO -> ROLL',
            'roll 128 -> B', 'roll 128 %s-> END', 'node B', 'who pilot', 'text HO',
            'choice OK : mstep done -> END']
    t_roll = rrtalk.load(lines=roll[:6] + [roll[6] % ''] + roll[7:], path='/x.txt')
    bad = check_mission(ms, t_roll)
    assert len(bad) == 1 and 'reaches END from A without an mstep' in bad[0], bad
    t_roll = rrtalk.load(lines=roll[:6] + [roll[6] % ': mstep done '] + roll[7:], path='/x.txt')
    assert check_mission(ms, t_roll) == []
    _expect_bad(lambda: check_mission(dict(ms, name=''), t_ok), 'no name')
    _expect_bad(lambda: check_mission(dict(ms, name='X' * 17), t_ok), 'a long name')
    sm = dict(name='A', offer='O', steps=[dict(kind=0, where=0, places=2, talk='T',
                                               mflags=MF_SITE, model=18)])
    t_at = [rrtalk.load(lines=['talk O', 'node A', 'who station', 'text IT IS %s {PLACE}.' % w,
                               'choice YES : canmsn 0; mission 0 -> END'], path='/o.txt')[0]
            for w in ('NEAR', 'AT')]
    assert _site_near('A', sm, sm['steps'], {'O': t_at[0]}) == []
    assert _site_near('A', sm, sm['steps'], {'O': t_at[1]}), 'red arm: a SITE AT {PLACE}'
    _expect_bad(lambda: check_mission(dict(ms, steps=[]), t_ok), 'no steps')
    _expect_bad(lambda: check_mission(dict(ms, flags=EF_PLACED), t_ok), 'EF_PLACED')
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(kind=0, where=0, places=2, talk='Q')]),
                                      t_ok), 'no talk')
    kill = dict(kind=24, where=0, places=2, talk='T', mflags=MF_KILL, spawn=1)
    _expect_bad(lambda: check_mission(dict(ms, steps=[kill, dict(kind=0, where=where_byte('near 2'),
                                                                  places=2, talk='T')]), t_ok),
                'a draw after a KILL step')
    assert check_mission(dict(ms, steps=[kill, dict(kind=MS_DOCK, where=where_byte('giver dock'),
                                                   places=PC_STATION, talk='T')]), t_ok) == []
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(kill, spawn=0)]), t_ok),
                'KILL without a ship')
    # (24.6.1) A FIGHT MUST BE WON TO MOVE ON: a talk that can fight is
    # KILL, not GONE (in a ROLL outcome too); no mstep with the fight; a
    # peaceful end of a KILL step's talk steps, or says failend
    fl = ['talk F', 'node A', 'who pilot', 'text HI', 'choice PAY : mstep done -> END',
          'choice NO : fight -> END']
    t_f = rrtalk.load(lines=fl, path='/x.txt')
    gone = dict(kill, mflags=MF_GONE, talk='F')
    assert check_mission(dict(ms, steps=[dict(kill, talk='F')]), t_f) == []
    _expect_bad(lambda: check_mission(dict(ms, steps=[gone]), t_f),
                'a GONE step whose talk fights (moves on unwon)')
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(gone, mflags=0)]), t_f),
                'a ship step with no flag whose talk fights')
    t_fr = rrtalk.load(lines=fl[:5] + ['choice NO -> ROLL', 'roll 128 : mstep done -> END',
                                       'roll 128 : fight -> END'], path='/x.txt')
    _expect_bad(lambda: check_mission(dict(ms, steps=[gone]), t_fr),
                'a GONE step whose talk fights in a ROLL outcome')
    assert check_mission(dict(ms, steps=[dict(kill, talk='F')]), t_fr) == []
    t_fm = rrtalk.load(lines=fl[:5] + ['choice NO : mstep done; fight -> END'], path='/x.txt')
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(kill, talk='F')]), t_fm),
                'a KILL step that steps on and fights in one choice')
    t_fp = rrtalk.load(lines=fl + ['choice GO ROUND : leave -> END'], path='/x.txt')
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(kill, talk='F')]), t_fp),
                'a KILL step whose talk ends in peace with no mstep')
    t_fp[0]['failend'] = True
    assert check_mission(dict(ms, steps=[dict(kill, talk='F')]), t_fp) == []
    site = dict(kind=0, where=0, places=2, talk='T', mflags=MF_SITE, model=28)
    assert check_mission(dict(ms, steps=[site]), t_ok) == []
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(site, model=16)]), t_ok),
                'a MISSION SITE drawn as rock1 (over the ceiling)')
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(site, places=0)]), t_ok),
                'a MISSION SITE with no classes to fall back on')
    # (24.4.1.1) FORWARD ONLY: a route that goes back, or past three systems,
    # is refused; one that stays, or moves twice, is not - and a draw from
    # an origin away from the giver never lands on the giver's node
    step = lambda w: dict(kind=0, where=where_byte(w), places=2, talk='T')    # noqa: E731
    dock = lambda w: dict(kind=MS_DOCK, where=where_byte(w), places=PC_STATION,  # noqa: E731
                          talk='T')
    xs = lambda r: dict(ms, steps=r, scope=SC_CROSS if any(  # noqa: E731  (24.14.2: the
        x['where'] >> 5 in MOVES for x in r) else 0)            # scope the route says)
    for ok_route in (['here', 'giver dock'], ['near 2', 'here'], ['near 1', 'faction GORSE'],
                     ['giver', 'rival', 'here', 'near 3']):
        r = [dock(w) if w.endswith('dock') else step(w) for w in ok_route]
        assert check_mission(xs(r), t_ok) == [], (ok_route, check_mission(xs(r), t_ok))
    _expect_bad(lambda: check_mission(xs([step('near 2'), dock('giver dock')]), t_ok),
                'home to the giver after a move')
    _expect_bad(lambda: check_mission(xs([step('rival'), step('here'), step('giver')]), t_ok),
                'the giver\'s system after a move and a stay')
    _expect_bad(lambda: check_mission(xs([step('near 1'), step('near 1'),
                                          step('faction GORSE')]), t_ok),
                'a fourth system')
    _expect_bad(lambda: check_mission(dict(ms, steps=[step('goal')]), t_ok), '`goal` (the endgame\'s)')
    t_pay = rrtalk.load(lines=['talk T', 'node A', 'who pilot', 'text HI',
                               'choice PAY : givecr $0; mstep 2 -> END'], path='/x.txt')
    _expect_bad(lambda: check_mission(dict(ms, steps=[step('here'), step('here')]), t_pay),
                'the mission\'s pay before its final step')
    # (24.14.2) THE SCOPE SAYS WHAT THE ROUTE DOES - RED ARMS: an in-system
    # mission with a move, a cross-system one with none; and THE BALANCE: a
    # side under BALANCE_MIN_PCT, a faction with no in-system mission
    _expect_bad(lambda: check_mission(dict(xs([step('near 1')]), scope=0), t_ok),
                'an IN-SYSTEM mission that leaves the system')
    _expect_bad(lambda: check_mission(dict(xs([step('here')]), scope=SC_CROSS), t_ok),
                'a CROSS-SYSTEM mission that never leaves')
    grp = lambda f, *sc: dict(facs=1 << (f - 1), msns=[dict(scope=x) for x in sc])  # noqa: E731
    assert scope_balance([grp(1, 0, 1), grp(2, 0, 1)], 40, ()) == []
    assert scope_counts([grp(1, 0, 1), grp(2, 0, 1, 1)])[:2] == (2, 3)
    _expect_bad(lambda: scope_balance([grp(1, 0, 1, 1), grp(2, 0, 1, 1)], 40, ()),
                'IN-SYSTEM missions under the balance')
    _expect_bad(lambda: scope_balance([grp(1, 0, 0, 1), grp(2, 0, 0, 1)], 40, ()),
                'CROSS-SYSTEM missions under the balance')
    _expect_bad(lambda: scope_balance([grp(1, 0, 0), grp(2, 1)], 40, ()),
                'a faction with no IN-SYSTEM mission')
    assert scope_balance([grp(1, 0, 0, 1), grp(5, 1)], 40, ('ORG',)) == []
    # (24.14.4) THE STAR: at most SUN_MAX_PCT of the class-placed steps carry
    # SUN; the SUN alone only where SUN_MEANT says so. DOCKs and FIXED steps
    # are not counted. RED ARMS: a broad mask with SUN on too many steps, an
    # unnamed SUN-only step
    sg = lambda *pl, nm='A': [dict(msns=[dict(name=nm, steps=[  # noqa: E731
        dict(kind=0, places=p) for p in pl])])]
    assert sun_steps(sg(2, 0x23, 2) + [dict(msns=[dict(name='B', steps=[
        dict(kind=MS_DOCK, places=PC_STATION), dict(kind=0, places=1, mflags=MF_FIXED)])])]) \
        == (3, [('A', 2, 0x23)])
    assert sun_bad(sg(*([2] * 19 + [0x23])), 5, ()) == []
    _expect_bad(lambda: sun_bad(sg(*([2] * 18 + [0x23, 0x17])), 5, ()),
                'two steps of twenty carrying SUN, over a 5% cap')
    assert sun_bad(sg(*([2] * 19 + [1])), 5, (('A', 20),)) == []
    _expect_bad(lambda: sun_bad(sg(*([2] * 19 + [1])), 5, ()),
                'a step at the SUN alone, not in SUN_MEANT')
    # (25.5) THE END MISSIONS: every pilot's keeps the rules, on its own path
    # through REGULUS; RED ARMS - each rule broken once on VANCE's
    import rrenc
    paths = set()
    for sd in rrenc.PILOT_SETS:
        em = sd['msns'][0]
        ts = rrenc.set_talks(sd)
        es = [dict(x, where=where_byte(x['where'])) for x in em['steps']]
        assert not check_end(dict(em, steps=es), ts), (sd['name'], check_end(dict(em, steps=es), ts))
        assert sum(hard_fight(x) for x in es) >= END_FIGHTS
        paths.add(tuple(x.get('model') for x in es[1:]))
    assert len(paths) == len(rrenc.PILOT_SETS), 'six pilots, six paths through REGULUS'
    sd = rrenc.PILOT_SETS[0]
    em, ts = sd['msns'][0], rrenc.set_talks(sd)
    es = [dict(x, where=where_byte(x['where'])) for x in em['steps']]

    def ed(k, **kw):
        return dict(em, steps=[dict(x, **kw) if i == k else x for i, x in enumerate(es)])
    nred = 0
    pk = 1 << (rrenc.N.K_PLANET - 1)
    ps = 1 << (rrenc.N.K_SUN - 1)
    pw = 1 << (rrenc.N.K_WRECK - 1)
    pst = 1 << (rrenc.N.K_STATION - 1)
    n_ = len(es)                # VANCE: gate, LASTPORT, TAILINGS, QUARRY, (REGULUS), REGULUS
    assert [x.get('model') for x in es[1:]] == [1, 5, 4, REG_SPHERE, REG_SPHERE], es
    for what, mm in (
            ('step 1 not `goal`', ed(0, where=W_HERE << 5)),
            ('step 1 FIXED', ed(0, mflags=MF_FIXED)),
            ('a later step not FIXED', ed(2, mflags=MF_KILL)),
            ('a body past REGULUS\'s seven', ed(2, model=7)),
            ('two fights, not three', ed(2, spawn=0, ship=0, mflags=MF_FIXED)),
            ('a fight without SPAWN_END (the node\'s tier)', ed(3, ship=4)),
            ('a civil row for an END fight', ed(3, ship=END_SHIP | 17)),
            ('two heavies (the roster)', dict(em, steps=[dict(x, ship=END_SHIP | 13)
                                                         if i in (2, 3) else x
                                                         for i, x in enumerate(es)])),
            ('the ace a heavy (the roster)', ed(4, ship=END_SHIP | 5)),
            ('the same body twice running', ed(3, model=5, places=es[2]['places'])),
            ('a ship at a station', ed(1, spawn=SP_FIGHT, ship=END_SHIP | 13, sfac=5,
                                       mflags=MF_FIXED | MF_KILL)),
            ('a fight that moves on unwon (no KILL: `mstep N; fight`)',
             ed(2, mflags=MF_FIXED)),
            ('a KILL step whose talk steps on (an mstep before the kill)',
             ed(2, talk='EVALEDGER')),
            ('KILL with no ship', ed(1, mflags=MF_FIXED | MF_KILL)),
            ('a DOCK', ed(1, kind=MS_DOCK)),
            ('the last step at KEYSTONE, not the sphere', ed(n_ - 1, model=3, places=pst)),
            ('the last step at QUARRY, not the sphere', ed(n_ - 1, model=4, places=pk)),
            ('a ship at the last step (the ending a fight)',
             ed(n_ - 1, spawn=SP_FIGHT, ship=END_SHIP | 13, sfac=5, mflags=MF_FIXED | MF_KILL,
                talk='EVALAST')),
            ('REGULUS before the end (a middle step at the sphere)', ed(2, model=0, places=ps)),
            ('the approach an ARRIVE, not a SHORT (REGULUS twice)', ed(n_ - 2, kind=MS_ARRIVE)),
            ('the way in from inside the stand (SPALL before the sphere)',
             ed(3, model=6, places=pw)),
            ('an offer', dict(em, steps=es, offer='EVAGATE')),
            ('a giver', dict(em, steps=es, givers=8))):
        _expect_bad(lambda: check_end(mm, ts), 'END MISSION: ' + what)
        nred += 1
    _expect_bad(lambda: check_mission(dict(ms, steps=[dict(step('here'), mflags=MF_FIXED)]), t_ok),
                'FIXED outside an END MISSION')
    nred += 1
    nfw = 0
    for seed in range(1, 40):
        g = rrgal.galaxy(seed)
        gv = g['home']
        for o in [i for i in range(len(g['nodes'])) if hops(g, gv)[i] == 1]:
            for w in ('near 2', 'near 3', 'rival') + tuple('faction ' + f for f in
                                                          ('MERIDIAN', 'GORSE', 'FEDS', 'KLANG')):
                for x in range(0, 65536, 4093):
                    p = place(g, where_byte(w), o, gv, g['nodes'][gv]['faction'], dict(rival=0),
                              x >> 8, x & 255)
                    assert p is None or p[0] not in (gv, o), (seed, w, o, p)
                    nfw += p is not None
    assert nfw > 1000, nfw
    # (24.4.4, 2026-12-11) NO STEP STRANDS: every shipped step's classes, in
    # every system of eight galaxies, with every POI visited and with none,
    # resolve to a POI (resolve's last tier is every POI, and a system always
    # has its star) - of the step's classes whenever the system has one. Red
    # arm: the first tier alone strands steps
    import rrenc
    import rrnav as N
    nres, nwide = 0, 0
    steps = [st for sd in rrenc.SETS for ms in sd.get('msns', ()) for st in ms['steps']
             if st['kind'] != MS_DOCK and not st.get('mflags', 0) & (MF_SITE | MF_FIXED)]
    tiers = RESOLVE_TIERS
    globals()['RESOLVE_TIERS'] = tiers[:1]
    assert any(resolve(0, st['places'], [rrenc.place_class(b'\0' * 5 + bytes([N.K_SUN]) + b'\0' * 10)],
                       1) is None for st in steps), 'red arm: the first tier alone strands none'
    globals()['RESOLVE_TIERS'] = tiers
    for seed in range(0x2A17, 0x2A1F):
        g = rrgal.galaxy(seed)
        for nd in range(len(g['nodes'])):
            rec = rrgal.system_bytes(rrgal.generate(rrgal.node_context(g, nd)))
            cls = [rrenc.place_class(rec[16 + 16 * i:32 + 16 * i]) for i in range(rec[3])]
            assert cls, (seed, nd, 'a system of no POI')
            for st in steps:
                for vis in (0, 0xFFFF):
                    i = resolve(nres & 15, st['places'], cls, vis)
                    assert i is not None, (seed, nd, st)
                    if st['places'] >> cls[i] & 1 == 0:
                        assert not any(st['places'] >> k & 1 for k in cls), (seed, nd, st)
                        nwide += 1
                    nres += 1
    ncap = cap_check()
    print('rrmsn selfcheck: %d resolutions (%d steps x the systems of 8 galaxies, every POI '
          'visited and none): every one a POI, %d outside the step\'s classes where the system '
          'has none of them' % (nres, len(steps), nwide))
    print('rrmsn selfcheck: the records, the names, the rivals, pay and the tier rule, standing, '
          'placement over 39 galaxies (forward, %d of %d backward; %d draws one lane from the '
          'giver, none back to it), the log\'s lanes, lapse, in-system failure, the sweep, the six '
          'and the talk\'s end, MISSION SITES, FORWARD-ONLY routes, the star\'s cap (24.14.4), the six END MISSIONS (ending at the sphere, every fight won, 25.8); %d red '
          'arms' % (nb_, nb_ + nf, nfw, 19 + nred))


def cap_check(seeds=range(1, 41), quiet=False):
    """(24.9.4) THE SYSTEM'S CAP over every system of `seeds`' galaxies:
    the quotas sum to min(BOARD_CAP, BOARD_ROWS x n), each <= BOARD_ROWS;
    a full board's rows (the cap 0) drawn, the capped board is its PREFIX
    by row (the cap moves which rows are drawn, never what a row is) and
    holds at most BOARD_CAP offers a system; FAIRNESS: over the systems of
    n stations, every station ordinal gets the larger share about as often
    (within 35% of the mean at n 3, the only n with a remainder that this
    galaxy generator makes). RED ARMS: a rotation fixed at 0 is unfair; no
    cap draws past BOARD_CAP -> the systems checked"""
    import rrgal
    import rrnav
    global BOARD_CAP
    share, nsys = {}, 0
    for seed in seeds:
        g = rrgal.galaxy(seed)
        for nd in range(len(g['nodes'])):
            sy = rrgal.generate(rrgal.node_context(g, nd))
            rec = rrgal.system_bytes(sy)
            st = [i for i, p in enumerate(sy['pois']) if p['kind'] == rrnav.K_STATION]
            if not st:
                continue
            q = [board_quota(seed, nd, rec, i) for i in st]
            assert sum(q) == min(BOARD_CAP, BOARD_ROWS * len(st)) and max(q) <= BOARD_ROWS, (seed, nd, q)
            if len(st) % BOARD_CAP and BOARD_CAP % len(st):
                d = share.setdefault(len(st), [0] * len(st))
                for k, x in enumerate(q):
                    d[k] += x > BOARD_CAP // len(st)
            nsys += 1
    for n, d in share.items():
        m = sum(d) / float(len(d))
        assert all(abs(x - m) <= 0.35 * m for x in d), ('unfair', n, d)
    # the prefix rule and the cap held on real boards (a few galaxies, every pool)
    import rrship
    meta = rrship.meta_new()
    nb = 0
    for seed in list(seeds)[:4]:
        g, blk, rec0 = rrship.new_run(0, 0, seed, meta)
        import rrplay
        pool = rrplay.run_pool(seed, g, rrship.run_known(meta, 0))
        for nd in range(len(g['nodes'])):
            sy = rrgal.generate(rrgal.node_context(g, nd))
            rec = bytearray(rrgal.system_bytes(sy))
            tot = 0
            for i, p in enumerate(sy['pois']):
                if p['kind'] != rrnav.K_STATION:
                    continue
                cap0, BOARD_CAP = BOARD_CAP, 0
                try:
                    full = Run(g, seed, pool, here=nd, rec=rec).board(nd, i, p.get('faction', 0), False)
                finally:
                    BOARD_CAP = cap0
                cut = Run(g, seed, pool, here=nd, rec=rec).board(nd, i, p.get('faction', 0), False)
                qq = board_quota(seed, nd, rec, i)
                assert [o['row'] for o in cut] == [o['row'] for o in full if o['row'] < qq], (seed, nd, i)
                tot += len(cut)
                nb += 1
            assert tot <= BOARD_CAP, (seed, nd, tot)
    # RED ARMS
    red = {}                                        # a rotation FIXED at 0 (no seed)
    for seed in seeds:
        g = rrgal.galaxy(seed)
        for nd in range(len(g['nodes'])):
            sy = rrgal.generate(rrgal.node_context(g, nd))
            rec = rrgal.system_bytes(sy)
            st = [i for i, p in enumerate(sy['pois']) if p['kind'] == rrnav.K_STATION]
            if st and len(st) % BOARD_CAP and BOARD_CAP % len(st):
                d = red.setdefault(len(st), [0] * len(st))
                for k, i in enumerate(st):
                    d[k] += board_quota(seed, nd, rec, i, rot=0) > BOARD_CAP // len(st)
    assert red and any(not all(abs(x - sum(d) / float(len(d))) <= 0.35 * sum(d) / float(len(d))
                                for x in d) for d in red.values()), ('red arm: a fixed rotation passes', red)
    cap0, BOARD_CAP = BOARD_CAP, 0
    try:
        assert board_quota(1, 0, rec, 0) == BOARD_ROWS
    finally:
        BOARD_CAP = cap0
    if not quiet:
        print('rrmsn cap: %d systems of 40 galaxies, quotas sum to the cap, fair (%s); %d boards a '
              'prefix of the full one, <= %d a system; red arms: a fixed rotation, no cap'
              % (nsys, {n: d for n, d in share.items()}, nb, BOARD_CAP))
    return nsys


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--emit', metavar='DIR')
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
    if a.emit:
        emit(a.emit)
    if not (a.selfcheck or a.emit):
        ap.print_help()


if __name__ == '__main__':
    main()
