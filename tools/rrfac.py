#!/usr/bin/env python3
"""rrfac.py - Regulus Run's FACTIONS and PILOTS: the one table
(docs/REGULUS-SPEC.md 21; docs/plans/completed/REGULUS-FACTIONS-PLAN.md, approved by
the owner 2026-12-08). Every other tool reads its faction and pilot facts
here - rrnav's FACTIONS (the map's and the panel's word), rrgal's
FACTION_WORDS and FACTION_STATION and its node roll (21.1), rrtalk's pilot names and
talk tables, rrface's pilot list, rrsim's PILOT_NAMES - so a faction or a
pilot is one row here and nowhere else. Standard library only.

    python3 tools/rrfac.py --selfcheck      the table's own laws
    python3 tools/rrfac.py --show           the factions and the pilots

THE IDS are the spawn record's 5-bit faction field (rrsim.SPAWN_FMASK) and
the system record's POI faction byte, so they are KEPT where they were
(the owner's brief, 2026-12-08: the pirates keep 3, the Feds keep LANE
GUARD's 4): 0 nobody (an encounter row's "the system's own"), 1 THE
MERIDIAN GUILD, 2 GORSE CO, 3 SCALLYWAGS LOCAL 9, 4 THE FEEDERATION, then
the two new ones, 5 THE ORG and 6 THE KLANG. No recording's faction byte
moves.

THE PILOT IDS are the spawn record's byte 10 and RRSX_TPILOT (13.5.2): 1
KRAG (kept: every recording's byte), 2-12 the other eleven faction pilots,
13-18 the six player pilots (VANCE first: the own well's default), 0
nobody. A pilot belongs to ONE faction: SCR finds an interceptor's faction
from its pilot (PILOT_FAC), so the parley talk needs no faction byte in
FLT's block.

Comedy lives in the factions' WORDS (talks/*.txt, comms.txt), not here.
"""
import argparse
import sys

# ---------------------------------------------------------------------------
# THE FACTIONS. word: what {FACTION} expands to and the map's line shows (at
# most 10 cells); name: the full name (the FACTION topic's, the SPEC's);
# talk: the station talk's and the parley talk's names (talks/*.txt);
# station: the model a faction builds whatever the word (0: by the word,
# rrgal.STATION_MODEL); ground: the portrait's channel ground by adapter -
# a Regulus-16 role letter (mode 0Dh), a CGA ink and pattern, a Hercules
# 8x4 pattern (rrface's hpat bytes).
# ---------------------------------------------------------------------------
M_STATION, M_HUB, M_SPINDLE, M_REFINERY, M_BASTION = 3, 22, 23, 24, 25   # rrgal's

FACTIONS = [
    dict(id=0, word='NOBODY', name='NOBODY', stn=None, par=None, station=0,
         ground=('s', 0, None, (0x00, 0x00, 0x00, 0x00)), civil=False),
    dict(id=1, word='MERIDIAN', name='THE MERIDIAN GUILD', stn='STNMER', par='PARMER', station=0,
         ground=('o', 3, 'checker', (0x88, 0x00, 0x22, 0x00)), civil=True),
    dict(id=2, word='GORSE CO', name='GORSE CO', stn='STNGOR', par='PARGOR', station=0,
         ground=('y', 3, 'diagonal', (0x88, 0x44, 0x22, 0x11)), civil=True),
    dict(id=3, word='SCALLYWAGS', name='SCALLYWAGS LOCAL 9', stn='STNSCW', par='PARSCW', station=0,
         ground=('u', 2, None, (0x00, 0x00, 0x00, 0x80)), civil=False),
    dict(id=4, word='THE FEDS', name='THE FEEDERATION', stn='STNFED', par='PARFED', station=M_BASTION,
         ground=('S', 1, 'hlines', (0x00, 0x00, 0x00, 0xAA)), civil=False),
    dict(id=5, word='THE ORG', name='THE ORG', stn='STNORG', par='PARORG', station=M_HUB,
         ground=('g', 1, 'vbars', (0x44, 0x44, 0x44, 0x44)), civil=False),
    dict(id=6, word='THE KLANG', name='THE KLANG', stn='STNKLA', par='PARKLA', station=M_BASTION,
         ground=('r', 2, 'hatch', (0x81, 0x42, 0x24, 0x18)), civil=False),
]
F_N = len(FACTIONS)
F_MER, F_GOR, F_SCW, F_FED, F_ORG, F_KLA = 1, 2, 3, 4, 5, 6
WORDS = [f['word'] for f in FACTIONS]
WORD_MAX = 10           # {FACTION}'s widest (the scan's field, the map's line)

# THE RE-HAIL (rrgal.HAIL_TEMPLATE, 18.9): C at a station you have docked at
# this run - a paragraph of at most 240 characters with the template codes.
REHAIL = {
    0: '{NAME} CONTROL. A STATION IN THE {BAND} BAND OF {STAR}. DOCKING IS OPEN AND THE FEES ARE POSTED.',
    F_MER: '{NAME}. THE GUILD KNEW YOU WOULD RETURN. IT ALWAYS KNOWS. A BERTH IS OPEN; THE CARGO MUST FLOW.',
    F_GOR: '{NAME} DISPATCH. PAD OPEN. DAYS WITHOUT AN INCIDENT: STILL 0.',
    F_SCW: '{NAME}. OH, IT\'S YOU. FINE. COME IN, WIPE YOUR FEET, DON\'T TOUCH THE LOOT.',
    F_FED: '{NAME} TOLLHOUSE. RETURNING VESSEL ON FILE. YOUR FILE IS ALSO ON FILE. CLEARANCE IS '
           'OPEN; THE FEES ARE POSTED.',
    F_ORG: '{NAME} CONTROL. WELCOME BACK, VALUED MEMBER. YOUR POINTS HAVE EXPIRED. DOCKING IS OPEN '
           'AND SO ARE WE, ALWAYS.',
    F_KLA: '{NAME}! THE STRANGER RETURNS! WE SAVED YOU SOME MEAT. DO NOT ASK WHAT KIND.',
}

# RELATIONS (the plan's section 1; `rep` and the contested zones were to
# read them, F4 and Phase 4b; as built only the missions' RIVAL pick reads
# them - rrmsn, rrmsngen.inc - and `rep` does not spread through them): 2 allied, 1 friendly, 0
# indifferent, -1 rivals, -2 war. Symmetric.
_REL = {
    (F_ORG, F_FED): -1, (F_ORG, F_SCW): 1, (F_ORG, F_GOR): -1, (F_ORG, F_MER): -2, (F_ORG, F_KLA): -2,
    (F_FED, F_SCW): -2, (F_FED, F_GOR): 1, (F_FED, F_MER): 2, (F_FED, F_KLA): -1,
    (F_SCW, F_GOR): -2, (F_SCW, F_MER): -2, (F_SCW, F_KLA): 1,
    (F_GOR, F_MER): 1, (F_GOR, F_KLA): 0, (F_MER, F_KLA): 0,
}


def relation(a, b):
    if a == b:
        return 2
    return _REL.get((a, b), _REL.get((b, a), 0))


# ---------------------------------------------------------------------------
# THE PILOTS. card: a player pilot's NEW RUN card is rrship.PILOTS' (its
# index there is id - P_PLAYER0); face: the .face file under
# apps/regulus/art/pilots/.
# ---------------------------------------------------------------------------
PILOTS = [
    None,                                       # 0: nobody
    dict(name='KRAG', fac=F_SCW, face='krag'),          # 1 (kept: every recording's)
    dict(name='DUCHESS', fac=F_SCW, face='duchess'),
    dict(name='2-FOR-1', fac=F_ORG, face='twoforone'),
    dict(name='QUOTA', fac=F_ORG, face='quota'),
    dict(name='TOLLIVER', fac=F_FED, face='tolliver'),
    dict(name='SPORK', fac=F_FED, face='spork'),
    dict(name='DOZER', fac=F_GOR, face='dozer'),
    dict(name='TEMP', fac=F_GOR, face='temp'),
    dict(name='WAYBILL', fac=F_MER, face='waybill'),
    dict(name='RUSH', fac=F_MER, face='rush'),
    dict(name='THROGG', fac=F_KLA, face='throgg'),
    dict(name='OLD MAW', fac=F_KLA, face='oldmaw'),
    dict(name='VANCE', fac=0, face='vance'),            # 13: the player pilots,
    dict(name='BRAKA', fac=F_KLA, face='braka'),        # in CARD order: id =
    dict(name='ODA', fac=F_GOR, face='oda'),            # 13 + the NEW RUN card
    dict(name='MOREL', fac=F_MER, face='morel'),        # (REGULUS-SPEC 25.1;
    dict(name='TALIA', fac=F_FED, face='talia'),        # BRAKA was 18 until
    dict(name='ISKRA', fac=F_ORG, face='iskra'),        # then)
]
P_N = len(PILOTS) - 1                           # 18
P_KRAG = 1
P_PLAYER0 = 13                                  # VANCE: rrship.PILOTS[0]
P_VANCE = P_PLAYER0
NAME_MAX = 8                                    # rrtalk TOKW's {NAME}
ENEMY = range(1, P_PLAYER0)


def pilot_id(name):
    return [p and p['name'] for p in PILOTS].index(name)


# A faction's two enemy pilots (the plan 5.3; RR_SIMVER 43: the
# interception's SEED picks which, not the row), faction 0 the pirates'.
def faction_pilots(f):
    if f == 0 or f >= F_N:
        f = F_SCW
    return [i for i in ENEMY if PILOTS[i]['fac'] == f]


PICK_BIT = 5            # the seed's bit that picks (bit 7 is the parley's odds,
                        # bit 6 the ladder's hull, rrnav.pick_enemy: not those)


def pilot_for(faction, seed):
    """THE PICK (rrnav.pilot_for, NAV's nv_icpt; RR_SIMVER 43): faction and
    the generator's word as the interception's decision 3 left it -> a
    pilot id, the word's bit PICK_BIT picking which of the faction's two,
    so every row of every faction reaches both (the row's ship parity
    left the second unreached where a faction has no gunship row). No
    draw: the bit is the recorded seed's."""
    return faction_pilots(faction & 31)[(seed >> PICK_BIT) & 1]


PILOT_TABLE = [faction_pilots(f)[k] for f in range(F_N) for k in (0, 1)]   # 2 a faction,
                                                # [f * 2 + the seed's PICK_BIT]
PILOT_FAC = [0] + [p['fac'] for p in PILOTS[1:]]


def talk_tables():
    """(by faction) the station talks' and the parley talks' names; the
    factions with none (0) take the pirates'"""
    stn = [FACTIONS[f]['stn'] or FACTIONS[F_SCW]['stn'] for f in range(F_N)]
    par = [FACTIONS[f]['par'] or FACTIONS[F_SCW]['par'] for f in range(F_N)]
    return stn, par


HAILS = 3               # a station talk's HAIL variants: nodes HAIL1..3,
                        # the POI's hash picks one (plan 5.4)


# THE DOCKMASTER (REGULUS-SPEC 21.8.1, the owner 2026-12-09: "pick a random
# pilot from that faction's art for this station"): a station speaker's box
# shows one of its FACTION's portraits - every pilot of the faction, its
# enemy pilots first, then its player pilot - picked by the station's own
# seed (STN's st_sseed: rrgal.mix(the system seed, the POI) after three LCG
# steps), its high byte x n / 256. A faction with no pilot (0, NOBODY: an
# authored system's unowned station) has none: the framed placeholder.
DOCK_W = 4              # rrtk_dmf's row: db n, then up to three ids


def dock_faces(f):
    """the faction's portraits a dockmaster is drawn from (rrtk_dmf's row)"""
    if not 0 < f < F_N:
        return []
    return ([i for i in ENEMY if PILOTS[i]['fac'] == f] +
            [i for i in range(P_PLAYER0, P_N + 1) if PILOTS[i]['fac'] == f])


def dock_face(f, sseed, own=P_VANCE):
    """THE PICK (NORMATIVE, rrstnpg.inc's st_pbox): the station's faction
    and seed and the player's own pilot -> the pilot id its dockmaster
    shows, 0 none (the placeholder). The player's own face is never the
    dockmaster's: it is passed over for the row's first, the first for the
    second"""
    row = dock_faces(f)
    if not row:
        return 0
    p = row[((sseed >> 8) & 0xFF) * len(row) >> 8]
    if p == own:
        p = row[0] if row[0] != own else row[1]
    return p


def dock_table():
    """rrtk_dmf: DOCK_W bytes a faction - n, the ids (0-padded)"""
    out = []
    for f in range(F_N):
        row = dock_faces(f)
        out += [len(row)] + row + [0] * (DOCK_W - 1 - len(row))
    return out


def selfcheck():
    assert [f['id'] for f in FACTIONS] == list(range(F_N))
    assert FACTIONS[3]['word'] == 'SCALLYWAGS' and FACTIONS[4]['word'] == 'THE FEDS'
    for f in FACTIONS:
        assert len(f['word']) <= WORD_MAX and all(32 <= ord(c) < 96 for c in f['word']), f
        assert len(f['ground'][3]) == 4
    assert sorted(REHAIL) == list(range(F_N))
    for t in REHAIL.values():
        assert len(t) <= 240 and t.startswith('{NAME}'), t
    for a in range(1, F_N):
        for b in range(1, F_N):
            assert relation(a, b) == relation(b, a)
    names = [p['name'] for p in PILOTS[1:]]
    assert len(set(names)) == P_N == 18 and PILOTS[P_KRAG]['name'] == 'KRAG'
    assert PILOTS[P_VANCE]['name'] == 'VANCE'
    assert all(len(n) <= NAME_MAX and all(32 <= ord(c) < 96 for c in n) for n in names)
    for f in range(1, F_N):                 # two enemy pilots a faction, one
        assert len(faction_pilots(f)) == 2, f   # player pilot each but SCALLYWAGS
        pp = [i for i in range(P_PLAYER0 + 1, P_N + 1) if PILOTS[i]['fac'] == f]
        assert len(pp) == (0 if f == F_SCW else 1), (f, pp)
    assert pilot_for(3, 0) == P_KRAG and pilot_for(3, 1 << PICK_BIT) == pilot_id('DUCHESS')
    assert pilot_for(0, 0x80) == P_KRAG     # "the system's own": the pirates'
    for f in range(1, F_N):                 # every faction's both, by the seed
        assert {pilot_for(f, s) for s in range(256)} == set(faction_pilots(f)), f
    assert dock_faces(0) == [] and dock_face(0, 0x1234) == 0
    for f in range(1, F_N):                 # THE DOCKMASTER: every face of the
        row = dock_faces(f)                 # faction reached by some station,
        assert 2 <= len(row) <= DOCK_W - 1, (f, row)   # never the player's own
        assert {dock_face(f, s << 8) for s in range(256)} == set(row), f
        for own in range(P_PLAYER0, P_N + 1):
            got = {dock_face(f, s << 8, own) for s in range(256)}
            assert own not in got and got == set(row) - {own}, (f, own, got)
    assert len(dock_table()) == F_N * DOCK_W
    print('rrfac selfcheck: %d factions, %d pilots (%d enemy, %d player); every word, '
          'name and re-hail inside its limits' % (F_N - 1, P_N, len(ENEMY), P_N - len(ENEMY)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--show', action='store_true')
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
    if a.show:
        for f in FACTIONS[1:]:
            print('%d %-20s %-10s pilots %s' % (f['id'], f['name'], f['word'],
                                                ', '.join(PILOTS[i]['name'] for i in faction_pilots(f['id']))))
        for i in range(1, P_N + 1):
            print('  pilot %2d %-8s %s' % (i, PILOTS[i]['name'], WORDS[PILOTS[i]['fac']]))
        for f in FACTIONS:
            print('dockmaster %-10s %s' % (f['word'], ', '.join(PILOTS[i]['name'] for i in
                                                               dock_faces(f['id'])) or 'none: the ? frame'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
