#!/usr/bin/env python3
"""rrship - Regulus Run's ships, the hold, credits and the save slots: the
NORMATIVE reference for REGULUS-SPEC 19 (Phase 4a, docs/plans/
REGULUS-SHIPS-PLAN.md). The guest is made equal to this file, as FLT is to
rrsim.py and GEN to rrgal.py.

    python3 tools/rrship.py --selfcheck        every proof below, red arms too
    python3 tools/rrship.py table              the classes, derived
    python3 tools/rrship.py derive KITE 40     one class's block with 40 t of cargo
    python3 tools/rrship.py slots FILE         a REGULUS.SAV's nine slot boxes
    python3 tools/rrship.py emit DIR           DIR/rrship.inc (never committed)

What is here, each in one place:

  CLASSES     the six player classes (WREN, KITE, CORSAIR, MASTIFF, PILGRIM,
              ATLAS; LANTERN and MAGPIE named for later), every number
              PROPOSED for balance
  ENEMIES     the enemy table (today's three first) and enemy_stat(), the
              galaxy danger tier's scaling
  ITEMS       the item table (20 bytes an item): SCRAP, goods, the
              background's effects, mission cargo, the starter PARTS
  PARTS       the part table: six part slots a ship, 0 the class's STOCK
  derive()    class + fitted parts + cargo mass -> the 44-byte STAT block
              (rrsim STAT22): the ONE way a player's block is made in a run
  the hold    32 cells of (item, count) on the 8 x 4 lattice, the class's
              mask, hold_put, eject, the load factor
  breach      the hull's thresholds, the section lost (breach_pick)
  repair      credits for hull points and sections
  the slots   REGULUS.SAV: nine 512-byte slot records, each fenced alone;
              META per slot (CROWNS, unlocks); new_run, run_end, the box
  the write   write_window(): the cluster-aligned span OSAPI_FILE_WRITE_AT
              takes for one slot (SPEC.md 18.4.7)

Integers only, no dict order the guest could not reproduce (every table is
a list in id order), nothing timed.
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrsim as S       # noqa: E402

# ---------------------------------------------------------------------------
# names and units
# ---------------------------------------------------------------------------

CURRENCY = 'CROWNS'     # the META currency's ONE text (the owner, 2026-12-07:
                        # "Crowns is perfect" - Regulus, "little king"); the
                        # file's field is a number (META 'pts'), so the name
                        # moves no format. On the guest: SHL's sh_s_crowns.
CREDITS = 'CR'          # the run's bank, lost with the run
CR_MAX = 9999999        # credits saturate here (seven digits on the panel)

LAT_W, LAT_H = 8, 4     # THE HOLD LATTICE (REGULUS-SPEC 19.4): 8 x 4, a
CELLS = LAT_W * LAT_H   # dword mask, cell = row x 8 + col (the art's,
                        # REGULUS-SHIPS-ART 3)
CELL_W, CELL_H = 25, 19     # the least legible cell pitch: 24 x 18 inside a
                        # shared one-pixel frame (three 8x8 glyphs across;
                        # an icon and its count over a 3-letter label)
VIEW_GRID = {'lo': (185, 104), 'herc': (320, 160)}   # the grid area inside
                        # the viewscreen (the concept's layout A in the
                        # cockpit): CGA/EGA/VGA, Hercules
VIEW_COLS = {'lo': 7, 'herc': 8}    # columns that fit legibly: so ATLAS is
                        # 7 x 4 = 28 (eight columns need 201 px of 185)


def rect_mask(cols, rows, c0=0, r0=0):
    """A hold mask: the cells of a cols x rows rectangle at (c0, r0)."""
    m = 0
    for r in range(r0, r0 + rows):
        for c in range(c0, c0 + cols):
            m |= 1 << (r * LAT_W + c)
    return m


# ---------------------------------------------------------------------------
# THE CLASSES (REGULUS-SPEC 19.1; REGULUS-SHIPS-PLAN 3.2). EVERY NUMBER IS
# PROPOSED FOR BALANCE. Weapons are rrsim.W(kind, dmg, cool, energy, range,
# speed, life, lead, ammo, area).
# ---------------------------------------------------------------------------

def _beam(dmg, cool, energy, rng, area):
    return S.W(S.WK_BEAM, dmg, cool, energy, rng, area=area)


def _bolt(dmg, cool, energy, rng, speed, life, lead):
    return S.W(S.WK_BOLT, dmg, cool, energy, rng, speed, life, lead)


def _msl(ammo):
    return dict(S.MISSILE, ammo=ammo)


MDL_UNWIRED = 0xFF      # WREN, PILGRIM, ATLAS: their hulls are authored
                        # (apps/regulus/models/ships/, REGULUS-SHIPS-ART 1)
                        # and get prop ids when a wave wires them (H5)
# AS BUILT (Wave H2): until then the three fly a PLACEHOLDER of R3D's own -
# the model is drawn only on the title and SETUP (a player's hull never is in
# the cockpit, REGULUS-SPEC 19.1), and an id R3D has not got would draw
# nothing there. WREN shows the FIGHTER, PILGRIM and ATLAS the GUNSHIP.
MDL_PLACEHOLDER = {'WREN': S.SHIPS['fighter']['model'], 'PILGRIM': S.SHIPS['gunship']['model'],
                   'ATLAS': S.SHIPS['gunship']['model'], 'LANTERN': S.SHIPS['raider']['model'],
                   'MAGPIE': S.SHIPS['fighter']['model']}
# LANTERN and MAGPIE (the owner, 2026-12-07: "no reason not to have all we
# plan to in"): finished hulls (models/ships/lantern.rrm, magpie.rrm, the
# art pass of 9a7917691), their holds the art's proved masks (2 x 2, 4 x 3)
# - not yet wired as models (H5), so a placeholder above
SENSOR_STD = 0          # `sensor`: the scout's reach - 0 today's map; 1 a
                        # lane's danger seen before the jump, 2 also scans two
                        # lanes out on the galaxy map. CONSUMED by the map's
                        # wave (not built: REGULUS-SHIPS-PLAN 3.6)
SALVAGE_STD = 0         # `salvage`: /256 added to a salvage's yield (MAGPIE
                        # +50%). CONSUMED when salvage into SCRAP is built

CLASSES = [
    dict(name='WREN', role='STARTER', model=MDL_PLACEHOLDER['WREN'],
         speed_max=2700, rev_max=700, accel=36, turn_k=4, turn_rate=140,
         shield_max=110, shield_delay=120, hull_max=150, armour=26, plant=4,
         energy_max=320, hit_radius=20, bump=75,
         w=[_beam(2, 14, 9, 20, 14), _msl(2)], dmg_bonus=0, flares=2,
         drive=130, mass=40, mask=0x00000707, unlock=0),
    dict(name='KITE', role='LIGHT', model=S.SHIPS['raider']['model'],
         speed_max=4200, rev_max=1000, accel=72, turn_k=3, turn_rate=160,
         shield_max=80, shield_delay=80, hull_max=80, armour=13, plant=6,
         energy_max=360, hit_radius=16, bump=70,
         w=[_beam(2, 10, 8, 20, 16), _bolt(10, 32, 22, 34, 40, 110, 5)], dmg_bonus=0,
         flares=6, drive=55, mass=25, mask=0x00000103, unlock=300),
    dict(name='CORSAIR', role='FIGHTER', model=S.SHIPS['fighter']['model'],
         speed_max=3100, rev_max=800, accel=48, turn_k=4, turn_rate=171,
         shield_max=150, shield_delay=110, hull_max=120, armour=26, plant=5,
         energy_max=400, hit_radius=20, bump=75,
         w=[_beam(2, 12, 8, 22, 16), _msl(3)], dmg_bonus=0, flares=3,
         drive=109, mass=45, mask=0x00000303, unlock=400),
    dict(name='MASTIFF', role='GUNSHIP', model=S.SHIPS['gunship']['model'],
         speed_max=2000, rev_max=600, accel=24, turn_k=5, turn_rate=171,
         shield_max=220, shield_delay=130, hull_max=240, armour=90, plant=7,
         energy_max=600, hit_radius=30, bump=80,
         w=[_bolt(18, 24, 20, 40, 32, 150, 5), _msl(4)], dmg_bonus=64, flares=4,
         drive=145, mass=90, mask=0x00000707, unlock=600),
    dict(name='PILGRIM', role='RUNNER', model=MDL_PLACEHOLDER['PILGRIM'],
         speed_max=2600, rev_max=700, accel=32, turn_k=4, turn_rate=128,
         shield_max=180, shield_delay=120, hull_max=180, armour=51, plant=6,
         energy_max=440, hit_radius=26, bump=85,
         w=[_beam(2, 14, 9, 20, 14), _bolt(12, 36, 24, 36, 36, 120, 5)], dmg_bonus=0,
         flares=4, drive=109, mass=70, mask=0x001F3F1F, unlock=350),
    dict(name='ATLAS', role='HAULER', model=MDL_PLACEHOLDER['ATLAS'],
         speed_max=1800, rev_max=500, accel=18, turn_k=5, turn_rate=128,
         shield_max=200, shield_delay=140, hull_max=300, armour=90, plant=6,
         energy_max=360, hit_radius=34, bump=90,
         w=[_beam(2, 16, 10, 18, 12), _bolt(12, 44, 24, 32, 30, 140, 5)], dmg_bonus=0,
         flares=8, drive=145, mass=120, mask=0x7F7F7F7F, unlock=500),
    # THE SENSOR SCOUT: "an avoidance Kite" - fast, quick to turn and to
    # jump, the weakest guns there are, a small hold; its sensors (a lane's
    # danger before the jump, two lanes out on the map) are the map's later
    dict(name='LANTERN', role='SCOUT', model=MDL_PLACEHOLDER['LANTERN'],
         speed_max=3800, rev_max=900, accel=60, turn_k=3, turn_rate=144,
         shield_max=100, shield_delay=90, hull_max=90, armour=13, plant=5,
         energy_max=380, hit_radius=18, bump=72,
         w=[_beam(2, 16, 9, 18, 12), _bolt(8, 40, 22, 30, 36, 110, 5)], dmg_bonus=0,
         flares=8, drive=70, mass=30, mask=0x00000303, unlock=450, sensor=2),
    # THE SALVAGER: "Magpie salvages more" - a middling fighter, a medium
    # hold, the best salvage yield (when salvage is built)
    dict(name='MAGPIE', role='SALVAGER', model=MDL_PLACEHOLDER['MAGPIE'],
         speed_max=2900, rev_max=750, accel=40, turn_k=4, turn_rate=150,
         shield_max=140, shield_delay=120, hull_max=160, armour=38, plant=5,
         energy_max=420, hit_radius=24, bump=80,
         w=[_beam(2, 12, 8, 20, 14), _msl(2)], dmg_bonus=0,
         flares=3, drive=120, mass=60, mask=0x000F0F0F, unlock=400, salvage=128),
]
for _c in CLASSES:
    _c.setdefault('sensor', SENSOR_STD)
    _c.setdefault('salvage', SALVAGE_STD)
CLASS_NAMES = [c['name'] for c in CLASSES]
CLASS_N = len(CLASSES)          # 8 flyable (Wave H2: LANTERN and MAGPIE in)
FUTURE_CLASSES = []             # (ids 6 and 7 were reserved for those two)
ART_CLASSES = CLASS_N           # (rrshipart fits every class's hold)
CLASS_MAX = 16                  # META's `unlocked` is a WORD, a bit a class (eight
                                # player classes in Phase 4a, room to grow: the
                                # owner, 2026-12-07; H1)
WREN, KITE, CORSAIR, MASTIFF, PILGRIM, ATLAS, LANTERN, MAGPIE = range(8)
# THE TANKS (the weapons plan 12.2, PROPOSED - balanced later; the fuel wave
# F1 builds the rules). Units by class, in CLASSES' order. The cockpit's fuel
# instruments (REGULUS-SPEC 13.3.2, RR_ABI 50) show them until F1: FLT's
# FRAME writes FULL tanks of these (RRSX_JFUEL = RRSX_JCAP = jcap_lanes)
LANE_FUEL = 10          # jump fuel a lane costs
JTANK = (30, 30, 40, 40, 60, 80, 50, 50)    # the jump tank (`jtank`)
STANK = (40, 30, 40, 40, 60, 80, 60, 50)    # the subspace tank (`stank`)
JTANK_CROWN = 10        # the CROWNS upgrade: one lane a level (12.4)...
JTANK_LEVELS = 4        # ...four levels


def jcap_lanes(k, level=0):
    """Class k's jump tank in LANES (the cockpit's pips) at an upgrade level."""
    return (JTANK[k] + level * JTANK_CROWN) // LANE_FUEL


JPIPS_MAX = max(jcap_lanes(k, JTANK_LEVELS) for k in range(len(JTANK)))   # 12: ATLAS's
INTENT = [                      # the ship-select line (placeholder words, the SHIPS topic)
    'THE ONLY SHIP WORSE THAN THE OTHERS. WIN IN THIS AND YOU CAN WIN IN ANYTHING.',
    'DODGE AND RUN MORE THAN FIGHT. THE FASTEST HULL AND DRIVE THERE ARE.',
    'THE SHIP TO TAKE TO A FIGHT WHEN YOU DO NOT KNOW WHAT YOU ARE UP AGAINST.',
    'HEAVY GUNS, HEAVY ARMOUR, A SLOW TURN. IT HITS HARDER THAN ANYTHING.',
    'A MEDIUM HOLD THAT CAN STILL DOGFIGHT, IF NOT AS WELL AS A FIGHTER.',
    'A LARGE HOLD AND HEAVY ARMOUR. SLOW. IT DOES NOT WANT TO DOGFIGHT.',
    'SEES TROUBLE COMING AND IS GONE BEFORE IT ARRIVES. WEAK GUNS.',
    'A MIDDLING FIGHTER WITH A MEDIUM HOLD THAT GETS MORE OUT OF A WRECK.',
]

# ---------------------------------------------------------------------------
# PARTS (REGULUS-SPEC 19.3): six part slots a ship; 0 the class's STOCK.
# A part is also an ITEM (ITF_PART) so it can sit in the hold. Proposed.
# ---------------------------------------------------------------------------

PS_GUN, PS_ALT, PS_PLANT, PS_DRIVE, PS_ARMOUR, PS_SHIELD = range(6)
PART_SLOTS = 6
PS_NAMES = ('GUN', 'ALT', 'PLANT', 'DRIVE', 'ARMOUR', 'SHIELD')
PARTS = [
    None,                                                   # 0: stock
    dict(name='PULSE LS', slot=PS_GUN, w=_beam(2, 10, 8, 22, 18), mass=2, value=400),
    dict(name='HV BOLT', slot=PS_ALT, w=_bolt(14, 34, 24, 36, 36, 120, 5), mass=4, value=500),
    dict(name='PLANT MK2', slot=PS_PLANT, plant=1, mass=6, value=600),
    dict(name='QUICK DRV', slot=PS_DRIVE, drive=80, mass=3, value=700),
    dict(name='PLATING', slot=PS_ARMOUR, armour=26, mass=10, value=450),
    dict(name='SHIELD MK2', slot=PS_SHIELD, shield_max=40, mass=4, value=550),
]
PART_N = len(PARTS)

# ---------------------------------------------------------------------------
# ITEMS (REGULUS-SPEC 19.4): 20 bytes an item - db name 10 (NUL-padded),
# db label 3 (the cell's), db mass (t a unit), db stack (units a cell at
# most), db flags, db glyph (the item's 8x8 icon), db part (a PART id, 0
# none), dw base value (credits a unit). Ids are stable: later phases
# APPEND. Proposed.
# ---------------------------------------------------------------------------

ITF_MISSION = 0x01      # mission cargo: eject asks twice and CANCELS the mission
ITF_KEEP = 0x02         # the background's own: eject asks twice
ITF_CONTRA = 0x04       # reserved (Phase 4b: a scan finds it)
ITF_PART = 0x08         # a ship PART (its `part` id)
ITEM_SIZE = 20

ITEMS = [
    None,                                                                       # 0 empty
    dict(name='SCRAP', label='SCR', mass=1, stack=10, flags=0, glyph=1, value=8),
    dict(name='ORE', label='ORE', mass=2, stack=10, flags=0, glyph=2, value=30),
    dict(name='FOOD', label='FOD', mass=1, stack=10, flags=0, glyph=3, value=25),
    dict(name='MEDICINE', label='MED', mass=1, stack=10, flags=0, glyph=4, value=120),
    dict(name='MACHINES', label='MCH', mass=3, stack=5, flags=0, glyph=5, value=90),
    dict(name='LUXURIES', label='LUX', mass=1, stack=5, flags=0, glyph=6, value=200),
    dict(name='EFFECTS', label='EFX', mass=1, stack=1, flags=ITF_KEEP, glyph=7, value=0),
    dict(name='CRATE', label='MSN', mass=2, stack=1, flags=ITF_MISSION, glyph=8, value=0),
] + [dict(name=p['name'], label=lbl, mass=p['mass'], stack=1, flags=ITF_PART, glyph=9,
          value=p['value'], part=i)
     for i, (p, lbl) in enumerate(zip(PARTS, (None, 'PLS', 'HVB', 'PL2', 'DRV', 'PLT', 'SH2'))) if p]
ITEM_N = len(ITEMS)
I_SCRAP, I_ORE, I_FOOD, I_MEDICINE, I_MACHINES, I_LUXURIES, I_EFFECTS, I_CRATE = range(1, 9)


def part_item(pid):
    return next(i for i, it in enumerate(ITEMS) if it and it.get('part') == pid)


def item_bytes(i):
    it = ITEMS[i]
    if it is None:
        return bytes(ITEM_SIZE)
    assert len(it['name']) <= 10 and len(it['label']) == 3
    return struct.pack('<10s3sBBBBBH', it['name'].encode().ljust(10, b'\0'), it['label'].encode(),
                       it['mass'], it['stack'], it['flags'], it['glyph'], it.get('part', 0), it['value'])

# ---------------------------------------------------------------------------
# BACKGROUNDS (one in this phase; the STORY topic holds the words)
# ---------------------------------------------------------------------------

BACKGROUNDS = [
    dict(name='DRIFTER', credits=500, cargo=[(I_FOOD, 4), (I_EFFECTS, 1)]),
]
BG_N = len(BACKGROUNDS)

# ---------------------------------------------------------------------------
# THE ENEMY TABLE AND THE TIER RULE (REGULUS-SPEC 19.9)
# ---------------------------------------------------------------------------

ENEMIES = ['fighter', 'gunship', 'raider']      # rrsim.ENEMY_SHIPS' rows, in
                        # RRSN_ENEMY order; more rows come with their models
TIER_MAX = 7            # rrgal.TIERS' last


def enemy_stat(e, tier):
    """An enemy's preset at the node's danger tier: hull and shield v + ((v x
    tier) >> 3), each mount's dmg d + ((d x tier) >> 4) (at most 255), armour
    + 8 x tier (at most ARMOUR_MAX). Tier 0 is the table as it is. -> a dict
    rrsim.set_stat takes."""
    assert 0 <= tier <= TIER_MAX
    return S.enemy_tier(S.ENEMY_SHIPS[ENEMIES[e]], tier)     # (the tick's own rule,
                        # applied at the spawn: rrsim.take_spawn, FLT's fl_tspawn)

# ---------------------------------------------------------------------------
# THE DERIVATION (REGULUS-SPEC 19.3)
# ---------------------------------------------------------------------------

LOAD_SH = 2             # cargo counts a quarter of its mass against the hull's
F_MIN = 128             # the load factor's floor, /256 (half speed at worst)
TURN_MIN = 32           # turn_rate at least this loaded


def load_factor(mass, cargo):
    """f = (mass << 8) / (mass + (cargo >> LOAD_SH)), at least F_MIN: 8.8,
    one 16-bit DIV (mass <= 255, so the dividend is a word)."""
    assert 0 < mass <= 255 and 0 <= cargo <= 0xFFFF
    return max(F_MIN, (mass << 8) // (mass + (cargo >> LOAD_SH)))


def fitted(cls, parts):
    """The class with its fitted parts applied, before cargo and the bonus:
    -> (dict of STAT22 fields and 'w', the total mass)."""
    c = CLASSES[cls]
    d = {k: c[k] for k in ('speed_max', 'rev_max', 'accel', 'turn_k', 'turn_rate', 'shield_max',
                           'shield_delay', 'hull_max', 'energy_max', 'armour', 'plant', 'hit_radius',
                           'bump', 'model', 'flares', 'drive')}
    d['w'] = [dict(w) for w in c['w']]
    d['turn_duty'] = 0
    d['profile'] = 0
    mass = c['mass']
    for slot, pid in enumerate(parts):
        if not pid:
            continue
        p = PARTS[pid]
        assert p['slot'] == slot, (pid, slot)
        mass += p['mass']
        if 'w' in p:
            d['w'][0 if slot == PS_GUN else 1] = dict(p['w'])
        for k in ('plant', 'armour', 'shield_max'):
            d[k] += p.get(k, 0)
        if 'drive' in p:
            d['drive'] = p['drive']
    return d, mass


def derive(cls, parts=(0,) * PART_SLOTS, cargo=0):
    """-> the player's 44-byte STAT block (rrsim STAT22) for class `cls`, its
    fitted `parts` (six ids, 0 stock) and `cargo` tonnes in the hold:
    the parts, then the damage bonus on each mount (dmg + ((dmg x bonus) >>
    8), at most 255), armour to ARMOUR_MAX, then the load factor on
    speed_max, rev_max and turn_rate (turn_rate at least TURN_MIN)."""
    d = derive_fields(cls, parts, cargo)
    r = S.Rec(S.STAT22)
    S.set_stat(r, d)
    buf = bytearray()
    S._pack_into(buf, r, S.STAT22)
    assert len(buf) == S._size(S.STAT22)   # 46 since RR_SIMVER 23 (pierce)
    return bytes(buf)


def derive_fields(cls, parts=(0,) * PART_SLOTS, cargo=0):
    """derive()'s result as the dict rrsim.set_stat takes (what a Skirmish's
    YOU row flies: rrsim.player_stat, FLT's fs_pship0..5)."""
    d, mass = fitted(cls, parts)
    b = CLASSES[cls]['dmg_bonus']
    for w in d['w']:
        w['dmg'] = min(255, w['dmg'] + ((w['dmg'] * b) >> 8))
    d['armour'] = min(S.ARMOUR_MAX, d['armour'])
    d['plant'] = min(255, d['plant'])
    f = load_factor(min(mass, 255), cargo)
    for k in ('speed_max', 'rev_max'):
        d[k] = (d[k] * f) >> 8
    d['turn_rate'] = max(TURN_MIN, (d['turn_rate'] * f) >> 8)
    return d


def stat_of(b):
    """A STAT22 block's bytes -> a rrsim Rec."""
    return S.unpack_into(S.Rec(S.STAT22), S.STAT22, b)


def bars(cls):
    """Ship select's eight bars, 0..8 each (H-S7): SPEED, TURN, SHIELD,
    HULL, ARMOUR, POWER, DRIVE (shorter spool = more), HOLD."""
    c = CLASSES[cls]
    deg = c['turn_rate'] * 2086 // (256 << (c['turn_k'] + 1))
    pop = bin(c['mask']).count('1')
    return [min(8, c['speed_max'] // 525), min(8, deg // 10), min(8, c['shield_max'] // 28),
            min(8, c['hull_max'] // 38), min(8, c['armour'] // 11), min(8, c['plant']),
            min(8, 8 - (c['drive'] - 40) // 14), min(8, (pop + 3) // 4)]

# ---------------------------------------------------------------------------
# THE HOLD (REGULUS-SPEC 19.4): a list of CELLS (item, count) pairs
# ---------------------------------------------------------------------------


def hold_empty():
    return [(0, 0)] * CELLS


def hold_bytes(h):
    return bytes(b for cell in h for b in cell)


def hold_of(b):
    return [(b[2 * i], b[2 * i + 1]) for i in range(CELLS)]


def hold_mass(h):
    return sum(n * ITEMS[i]['mass'] for i, n in h if i)


def usable(mask, hdmg, i):
    return bool(mask >> i & 1) and not hdmg >> i & 1


def hold_put(h, mask, hdmg, item, count):
    """Into the hold, the ONE way anything enters it (a pod's pick-up, the
    background, later salvage and trade): first top up the usable cells
    already holding `item`, in index order, to its stack; then the first
    usable EMPTY cells. -> (the new hold, units left over)."""
    h = list(h)
    st = ITEMS[item]['stack']
    for i in range(CELLS):
        if count and usable(mask, hdmg, i) and h[i][0] == item and h[i][1] < st:
            k = min(count, st - h[i][1])
            h[i] = (item, h[i][1] + k)
            count -= k
    for i in range(CELLS):
        if count and usable(mask, hdmg, i) and h[i][0] == 0:
            k = min(count, st)
            h[i] = (item, k)
            count -= k
    return h, count


def eject(h, cells):
    """E: the cells emptied, whole. -> (the hold, [(cell, item, count)])."""
    h = list(h)
    out = []
    for i in sorted(set(cells)):
        if h[i][0]:
            out.append((i, h[i][0], h[i][1]))
            h[i] = (0, 0)
    return h, out


def hold_view(h, mask, hdmg):
    """What the inventory draws a cell (H-S18), row by row: '.' outside the
    mask, 'DMG' a breached section, '-' empty, else the label and count."""
    rows = []
    for r in range(LAT_H):
        row = []
        for c in range(LAT_W):
            i = r * LAT_W + c
            if not mask >> i & 1:
                row.append('.')
            elif hdmg >> i & 1:
                row.append('DMG')
            elif not h[i][0]:
                row.append('-')
            else:
                row.append('%s%d' % (ITEMS[h[i][0]]['label'], h[i][1]))
        rows.append(row)
    return rows

# ---------------------------------------------------------------------------
# BREACH AND REPAIR (REGULUS-SPEC 19.5). Proposed.
# ---------------------------------------------------------------------------

BREACH_AT = (171, 85)   # /256 of hull_max: below 2/3, then below 1/3, a section
REPAIR_HULL_CR = 2      # credits a hull point
REPAIR_CELL_CR = 40     # credits a breached section


def breach_due(hull, hull_max):
    """Thresholds the hull is now below: hull < (hull_max x t) >> 8."""
    return sum(1 for t in BREACH_AT if hull < (hull_max * t) >> 8)


def breach_key(gseed, jumps, k):
    """The pick's key: the galaxy seed, the lanes crossed and the breach's
    number - a run's own facts, so the same run breaches the same cell."""
    return (gseed ^ ((jumps & 0xFFF) << 4) ^ (k * 0x9E37)) & 0xFFFF


def breach_pick(mask, hdmg, key):
    """The section a breach takes: the (key mod n)th of the n usable,
    unbreached cells in index order, or None when there are none."""
    cand = [i for i in range(CELLS) if usable(mask, hdmg, i)]
    return cand[key % len(cand)] if cand else None


def breach_apply(h, mask, ship, hull, hull_max, gseed, jumps):
    """SCR's rule (H-S21), outside the tick: while the ship record's breach
    count is short of breach_due, pick a section, lose what it holds and
    mark it. `ship` a dict with 'brk' and 'hdmg'. -> (hold, ship, losses)."""
    h = list(h)
    ship = dict(ship)
    losses = []
    while ship['brk'] < breach_due(hull, hull_max):
        i = breach_pick(mask, ship['hdmg'], breach_key(gseed, jumps, ship['brk']))
        ship['brk'] += 1
        if i is None:
            continue
        losses.append((i, h[i][0], h[i][1]))
        h[i] = (0, 0)
        ship['hdmg'] |= 1 << i
    return h, ship, losses


def repair_cost(hull, hull_max, hdmg):
    return (hull_max - hull) * REPAIR_HULL_CR + bin(hdmg).count('1') * REPAIR_CELL_CR


def repair(credits, hull, hull_max, ship):
    """REPAIR at a station: hull points first, as many as the credits buy;
    then sections, index order, once the hull is whole. The breach count
    re-arms to what the new hull is below. -> (credits, hull, ship)."""
    ship = dict(ship)
    k = min(hull_max - hull, credits // REPAIR_HULL_CR)
    credits -= k * REPAIR_HULL_CR
    hull += k
    if hull == hull_max:
        for i in range(CELLS):
            if ship['hdmg'] >> i & 1 and credits >= REPAIR_CELL_CR:
                credits -= REPAIR_CELL_CR
                ship['hdmg'] &= ~(1 << i)
    ship['brk'] = min(ship['brk'], breach_due(hull, hull_max))
    return credits, hull, ship

# ---------------------------------------------------------------------------
# THE SHIP RECORD v3 (run_ship, 32 bytes; REGULUS-SPEC 19.6)
# ---------------------------------------------------------------------------

SHIP3 = '<BBHHHBBBB6sBBI8s'   # set, class, hull, shield, energy, ammo x2,
SHIP3_SIZE = 32               # flares, route, parts, brk, resv, hdmg, resv
assert struct.calcsize(SHIP3) == SHIP3_SIZE


def ship_pack(d):
    return struct.pack(SHIP3, d['set'], d['cls'], d['hull'], d['shield'], d['energy'], d['ammo'][0],
                       d['ammo'][1], d['flares'], d['route'], bytes(d['parts']), d['brk'], 0,
                       d['hdmg'], bytes(8))


def ship_unpack(b):
    (st, cls, hull, sh, en, a0, a1, fl, rt, parts, brk, _r, hdmg, _r2) = struct.unpack(SHIP3, b)
    return dict(set=st, cls=cls, hull=hull, shield=sh, energy=en, ammo=[a0, a1], flares=fl,
                route=rt, parts=list(parts), brk=brk, hdmg=hdmg)


def ship_fresh(cls, parts=(0,) * PART_SLOTS):
    s = stat_of(derive(cls, parts))
    return dict(set=1, cls=cls, hull=s.hull_max, shield=s.shield_max, energy=s.energy_max,
                ammo=[s.w[0].ammo, s.w[1].ammo], flares=s.flares, route=0, parts=list(parts),
                brk=0, hdmg=0)

# ---------------------------------------------------------------------------
# META per slot (64 bytes) and the slot record (512) - REGULUS-SPEC 19.7
# ---------------------------------------------------------------------------

META = [('pts', 'H'), ('runs', 'H'), ('deaths', 'H'), ('wins', 'H'), ('abandons', 'H'),
        ('best_sys', 'H'), ('best_jumps', 'H'), ('last', 'H'),
        ('mflags', 'B'), ('last_class', 'B'), ('unlocked', 'H'), ('last_bg', 'B'),
        ('perk_slots', 'B'), ('bg_unlocked', 'H'), ('perks_owned', 'I'),
        ('store', '16s'), ('resv', '20s')]
META_FMT = '<' + ''.join(f for _, f in META)
META_SIZE = 64
assert struct.calcsize(META_FMT) == META_SIZE
MF_TUTOR = 0x01         # mflags: the tutorial pages have been shown
META_UNLOCKED = 18      # its offset in META, a word (the fence's red arms poke it)
assert struct.calcsize('<' + ''.join(f for _, f in META[:10])) == META_UNLOCKED

SL_MAGIC = b'RRSL'
SL_VER = 3
SL_SIZE = 512
SLOTS = 9
SAVE_SIZE = SLOTS * SL_SIZE     # REGULUS.SAV, exactly
SL_NAME, SL_META, SL_RUN, SL_SUM = 10, 32, 96, 510
RUN_SAVED3 = 228                # the RUN block's saved part, v3
SS_EMPTY, SS_LIVE, SS_KILLED, SS_WON, SS_FRESH, SS_ABANDONED = range(6)
SS_NAMES = ('EMPTY', 'LIVE', 'KILLED', 'WON', 'FRESH', 'ABANDONED')
SW_OK, SW_EMPTY, SW_BAD = 0, 1, 2   # a slot's `why`
RUNF_DEBUG = 8                  # run_flags: begun in debug mode (a locked class passes)
RUNF_ALIVE, RUNF_REGULUS = 1, 2
LOOT_N, LOOT_SIZE = 16, 4       # run_loot: (db node, db item, db count, db flags)
LF_LIVE, LF_POD = 1, 2
LF_HERE = 4             # the pod is in the area the ship is in (H6 keeps it:
                        # set where the pod thing is, cleared as the area is left)
LF_GSH = 4              # flags' bits 4-7: the POD's GROUP, 1..15 - the
                        # records of one pod (the owner: "if they eject
                        # multiple things in one area, just put them in the
                        # existing pod"): ONE pod an area, several stacks
POD_STACKS = 4          # stacks a pod holds at most; a fifth eject is refused
INTRO_DONE, INTRO_TUTOR, INTRO_STORY = 0, 1, 2


def meta_new():
    m = {k: (bytes(16) if f == '16s' else bytes(20) if f == '20s' else 0) for k, f in META}
    m['unlocked'] = 1           # WREN, always
    m['bg_unlocked'] = 1
    return m


def meta_pack(m):
    return struct.pack(META_FMT, *[m[k] for k, _ in META])


def meta_unpack(b):
    return dict(zip([k for k, _ in META], struct.unpack(META_FMT, b)))


def rol_sum(b, n):
    """Today's RRRS_SUM: s = rol(s, 1) + w over the words of b[0:n], from 0."""
    s = 0
    for k in range(0, n, 2):
        s = ((s << 1) | (s >> 15)) & 0xFFFF
        s = (s + b[k] + (b[k + 1] << 8)) & 0xFFFF
    return s


def _G():
    import rrgal
    return rrgal


def run3_at(field):
    return _G().run_at(field, 3)


def slot_bytes(n, state, meta, run=None, name=b''):
    """One slot record (512 bytes) for slot n (1..9)."""
    b = bytearray(SL_SIZE)
    struct.pack_into('<4sBBBBH', b, 0, SL_MAGIC, SL_VER, n, state, 0, SL_SIZE)
    b[SL_NAME:SL_NAME + 8] = bytes(name)[:8].ljust(8, b'\0')
    b[SL_META:SL_META + META_SIZE] = meta_pack(meta)
    if run is not None:
        b[SL_RUN:SL_RUN + RUN_SAVED3] = bytes(run[:RUN_SAVED3])
    struct.pack_into('<H', b, SL_SUM, rol_sum(b, SL_SUM))
    return bytes(b)


def load_slot(b, n):
    """THE FENCE, one record (REGULUS-SPEC 19.7.2): -> (why, record or None).
    All zero is EMPTY; anything refused is BAD and that slot's alone."""
    b = bytes(b)
    if len(b) != SL_SIZE:
        return SW_BAD, None
    if not any(b):
        return SW_EMPTY, None
    if b[:4] != SL_MAGIC:
        return SW_BAD, None
    ver, slot, state, _fl, size = struct.unpack_from('<BBBBH', b, 4)
    if ver != SL_VER or slot != n or size != SL_SIZE or not SS_LIVE <= state <= SS_ABANDONED:
        return SW_BAD, None
    if struct.unpack_from('<H', b, SL_SUM)[0] != rol_sum(b, SL_SUM):
        return SW_BAD, None
    meta = meta_unpack(b[SL_META:SL_META + META_SIZE])
    if not meta['unlocked'] & 1 or meta['last_class'] >= CLASS_MAX or meta['last_bg'] >= 16:
        return SW_BAD, None
    run = b[SL_RUN:SL_RUN + RUN_SAVED3]
    rec = dict(slot=n, state=state, name=b[SL_NAME:SL_NAME + 8], meta=meta, run=run)
    if state == SS_FRESH:
        return (SW_OK, rec) if not any(run) else (SW_BAD, None)
    if not run_ok(run, meta, state):
        return SW_BAD, None
    return SW_OK, rec


def run_ok(run, meta, state):
    """The RUN part's rules (v3): today's (18.22) and Phase 4a's."""
    G = _G()
    flags, = struct.unpack_from('<H', run, run3_at('run_flags'))
    node, frm = run[run3_at('run_node')], run[run3_at('run_from')]
    if (run[:2] != b'RN' or run[2] != G.GALVER or run[3] != G.GENVER or node >= 32
            or not (frm < 32 or frm == 0xFF) or bool(flags & RUNF_ALIVE) != (state == SS_LIVE)):
        return False
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP3_SIZE])
    if sh['set'] != 1 or sh['cls'] >= CLASS_N:
        return False
    if not (meta['unlocked'] >> sh['cls'] & 1 or flags & RUNF_DEBUG):
        return False
    if sh['route'] >= S.ROUTE_N or sh['brk'] > len(BREACH_AT):
        return False
    for slot, pid in enumerate(sh['parts']):
        if pid and (pid >= PART_N or PARTS[pid]['slot'] != slot):
            return False
    mask = CLASSES[sh['cls']]['mask']
    if sh['hdmg'] & ~mask:
        return False
    cr, = struct.unpack_from('<I', run, run3_at('run_credits'))
    if cr > CR_MAX or run[run3_at('run_bg')] >= BG_N or run[run3_at('run_intro')] > INTRO_STORY:
        return False
    h = hold_of(run[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS])
    for i, (it, n) in enumerate(h):
        if it == 0:
            if n:
                return False
            continue
        if it >= ITEM_N or not 1 <= n <= ITEMS[it]['stack'] or not usable(mask, sh['hdmg'], i):
            return False
    return True


def save_bytes(slots):
    """REGULUS.SAV from nine records (None: EMPTY, all zero)."""
    return b''.join(bytes(SL_SIZE) if r is None else bytes(r) for r in slots)


def load_save(data):
    """-> nine (why, record) - each slot fenced alone. No file: nine EMPTY.
    A file of the wrong length: nine BAD (no record can be located)."""
    if data is None:
        return [(SW_EMPTY, None)] * SLOTS
    if len(data) != SAVE_SIZE:
        return [(SW_BAD, None)] * SLOTS
    return [load_slot(data[k * SL_SIZE:(k + 1) * SL_SIZE], k + 1) for k in range(SLOTS)]


def delete_slot(data, n):
    """D, Y: slot n zeroed (its META goes with it)."""
    b = bytearray(data if data is not None else bytes(SAVE_SIZE))
    b[(n - 1) * SL_SIZE:n * SL_SIZE] = bytes(SL_SIZE)
    return bytes(b)


def put_slot(data, n, rec):
    b = bytearray(data if data is not None else bytes(SAVE_SIZE))
    b[(n - 1) * SL_SIZE:n * SL_SIZE] = rec
    return bytes(b)


def write_window(n, cluster):
    """The span the spine writes for slot n through OSAPI_FILE_WRITE_AT
    (SPEC.md 18.4.7): the offset a multiple of the volume's CLUSTER, the
    count a multiple of 512 or reaching the file's end - the clusters that
    hold the slot, from the in-memory image of the whole file. -> (offset,
    count)."""
    lo = (n - 1) * SL_SIZE
    off = lo // cluster * cluster
    end = min(-(-(lo + SL_SIZE) // cluster) * cluster, SAVE_SIZE)
    return off, end - off

# ---------------------------------------------------------------------------
# NEW RUN, the run's end, the box (REGULUS-SPEC 19.6, 19.7)
# ---------------------------------------------------------------------------


def new_run(cls, bg, gseed, meta=None, debug=False):
    """NEW RUN (H-S10): -> (galaxy, the RUN block v3 up to run_lane, the home
    system's record). rrgal's head and cache, then the ship record (the
    class's fresh ship, BALANCED, stock parts), the background's credits and
    cargo (hold_put), the arrival's step (the tutorial when META has not
    shown it, else the story), RUNF_DEBUG when begun in debug mode."""
    G = _G()
    old = G.use_run(3)
    try:
        g, blk, rec = G.new_run(gseed)
    finally:
        G.use_run(old)
    b = bytearray(blk)
    if debug:
        fl, = struct.unpack_from('<H', b, run3_at('run_flags'))
        struct.pack_into('<H', b, run3_at('run_flags'), fl | RUNF_DEBUG)
    b[run3_at('run_ship'):run3_at('run_ship') + SHIP3_SIZE] = ship_pack(ship_fresh(cls))
    bgd = BACKGROUNDS[bg]
    struct.pack_into('<I', b, run3_at('run_credits'), bgd['credits'])
    b[run3_at('run_bg')] = bg
    seen = meta is not None and meta['mflags'] & MF_TUTOR
    b[run3_at('run_intro')] = INTRO_STORY if seen else INTRO_TUTOR
    h = hold_empty()
    for item, n in bgd['cargo']:
        h, left = hold_put(h, CLASSES[cls]['mask'], 0, item, n)
    b[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS] = hold_bytes(h)
    return g, bytes(b), rec


def node_name(blk):
    at = run3_at('run_names') + 8 * blk[run3_at('run_node')]
    return bytes(blk[at:at + 8])


def new_slot(n, cls, bg, gseed, meta=None, debug=False):
    """NEW RUN's commit (H-S2, H-S10): the slot written FRESH->LIVE in one:
    META (a new pilot's, or the slot's) with the tutorial marked seen, the
    class and background remembered, and the new run. -> (record, block)."""
    meta = dict(meta) if meta else meta_new()
    g, blk, _ = new_run(cls, bg, gseed, meta, debug)
    meta['mflags'] |= MF_TUTOR
    meta['last_class'], meta['last_bg'] = cls, bg
    return slot_bytes(n, SS_LIVE, meta, blk, node_name(blk)), blk


def run_end(rec, how):
    """The end of a LIVE run (death, REGULUS, ABANDON RUN): its award paid
    into the slot's META (rrgal.meta_award: today's rule), counted, the
    state set. An abandoned run pays as a death (H-S4). -> a slot record."""
    G = _G()
    assert rec['state'] == SS_LIVE and how in (SS_KILLED, SS_WON, SS_ABANDONED)
    b = bytearray(rec['run'])
    fl, = struct.unpack_from('<H', b, run3_at('run_flags'))
    fl = (fl & ~RUNF_ALIVE) | (RUNF_REGULUS if how == SS_WON else 0)
    struct.pack_into('<H', b, run3_at('run_flags'), fl)
    old = G.use_run(3)
    try:
        a = G.meta_award(b)
    finally:
        G.use_run(old)
    m = dict(rec['meta'])
    vis, = struct.unpack_from('<I', b, run3_at('run_visited'))
    jumps, = struct.unpack_from('<H', b, run3_at('run_jumps'))
    m['pts'] = min(0xFFFF, m['pts'] + a)
    m['runs'] = min(0xFFFF, m['runs'] + 1)
    key = {SS_KILLED: 'deaths', SS_WON: 'wins', SS_ABANDONED: 'abandons'}[how]
    m[key] = min(0xFFFF, m[key] + 1)
    m['best_sys'] = max(m['best_sys'], bin(vis).count('1'))
    m['best_jumps'] = max(m['best_jumps'], jumps)
    m['last'] = a
    return slot_bytes(rec['slot'], how, m, bytes(b), rec['name'])


BOX_W = 19              # the box's lines, cells at most (the front screen's
                        # left column: 20 with its margin, REGULUS-SPEC 19.7.1)


def box_lines(n, why, rec, fwhy=0):
    """The front screen's SLOT box (H-S1, as built in H1): four lines of at
    most BOX_W cells - the slot; the pilot's state; for a LIVE run its lanes
    and class, else the ships unlocked; the CROWNS. `fwhy` the FILE's
    (rrgal RW_*: 3 the read failed shows on a refused slot)."""
    head = 'SLOT %d' % n
    if why == SW_BAD:
        return [head, 'SAVE NOT READ' if fwhy == 3 else 'SLOT DAMAGED', '', '']
    if why == SW_EMPTY:
        return [head, 'EMPTY', '', '']
    m = rec['meta']
    cur = '%s %d' % (CURRENCY, m['pts'])
    st = rec['state']
    if st == SS_LIVE:
        jumps, = struct.unpack_from('<H', rec['run'], run3_at('run_jumps'))
        sh = ship_unpack(rec['run'][run3_at('run_ship'):run3_at('run_ship') + SHIP3_SIZE])
        line = 'RUN AT %s' % rec['name'].rstrip(b'\0').decode('latin-1')
        third = 'JUMPS %d  %s' % (jumps, CLASS_NAMES[sh['cls']])
    else:
        line = 'NEW PILOT' if st == SS_FRESH else 'LAST RUN: ' + {
            SS_KILLED: 'KILLED', SS_WON: 'REGULUS', SS_ABANDONED: 'ABANDONED'}[st]
        third = 'SHIPS %d/%d' % (bin(m['unlocked'] & ((1 << CLASS_N) - 1)).count('1'), CLASS_N)
    return [head, line, third, cur]


def run_choices(why, rec):
    """The front screen's first line (H-S4): a LIVE run offers CONTINUE and
    ABANDON RUN; anything else NEW RUN."""
    if why == SW_OK and rec['state'] == SS_LIVE:
        return ['CONTINUE', 'ABANDON RUN']
    return ['NEW RUN']

# ---------------------------------------------------------------------------
# THE VIEW SCREENS (REGULUS-SPEC 19.14; Wave H4): what STN draws, as text.
# The guest's inventory and station screens (apps/regulus/rrstn.asm) are
# held to these by t_regulus_stn under unicorn, line by line and cell by
# cell. Two FORMS: 'lo' (320 x 200: CGA, EGA, VGA) and 'herc' (720 x 348);
# a form differs in its widths only (VIEW_TEXT), never in its words.
# ---------------------------------------------------------------------------

VIEW_TEXT = {'lo': dict(panel=8, title=32, detail=24),
             'herc': dict(panel=14, title=56, detail=42)}
PANEL_LINES = {'lo': 15, 'herc': 25}    # the panel's text rows (the view's
                        # rows under the title: 128 / 8 - 1, 208 / 8 - 1)
KIND_WORD = {S.WK_BEAM: 'BEAM', S.WK_BOLT: 'BOLT', S.WK_MSL: 'MSL'}
TABS = ('HOLD', 'SHIP', 'PARTS')        # H-S23: the title row's tab strip
TAB_AT = ((1, 5), (7, 11), (13, 18))    # ...each tab's cells [a, b)
STN_MENU = ('BUY', 'SELL', 'REPAIR', 'REARM', 'OUTFIT', 'MISSIONS', 'LEAVE')
M_BUY, M_SELL, M_REPAIR, M_REARM, M_OUTFIT, M_MISSIONS, M_LEAVE = range(7)
STN_LIVE = (M_SELL, M_REPAIR, M_LEAVE)  # built in 4a; the rest GREYED with
STN_WHY = {M_BUY: 'NO MARKET HERE YET',  # a plain fact (grey a fact, never
           M_REARM: 'NO MUNITIONS YET',  # a guess: CLAUDE.md, SPEC.md 47)
           M_OUTFIT: 'NO OUTFITTER YET',
           M_MISSIONS: 'NO MISSIONS YET'}
STN_FOOT = 'ENTER:CHOOSE ESC:OUT'       # the cockpit's foot strip, 20 cells
INV_FOOT = 'E:EJECT TAB I:CLOSE'
SELL_FOOT = 'ENTER:SELL ESC:MENU'
TAB_FOOT = 'TAB I:CLOSE'                # SHIP: nothing to eject
PARTS_FOOT = 'ARROWS TAB I:CLOSE'       # PARTS: the arrows pick a slot
FOOT_W = 20


def foot(station=False, focus=False, tab=0):
    """The cockpit's foot strip while STN is up: its key line, centred in
    FOOT_W cells - E:EJECT on the inventory's HOLD tab only."""
    t = (SELL_FOOT if focus else STN_FOOT) if station else (INV_FOOT, TAB_FOOT, PARTS_FOOT)[tab]
    a = (FOOT_W - len(t)) // 2
    return (' ' * a + t).ljust(FOOT_W)


def armour_pct(armour):
    return armour * 100 // 256


def fit_view(cls, parts):
    """The fitted ship as the screens read it: (dict, mass) - fitted()'s
    armour clamped to ARMOUR_MAX (the derivation's step 3)."""
    d, mass = fitted(cls, parts)
    d['armour'] = min(S.ARMOUR_MAX, d['armour'])
    return d, mass


def load_pcts(cls, parts, cargo):
    """SPD and TRN as a percentage of the unladen ship (H-S16): the loaded
    speed_max and turn_rate (derive's step 4) x 100 / the unladen ones."""
    d, mass = fit_view(cls, parts)
    f = load_factor(min(mass, 255), cargo)
    spd = (d['speed_max'] * f) >> 8
    trn = max(TURN_MIN, (d['turn_rate'] * f) >> 8)
    return spd * 100 // d['speed_max'], trn * 100 // d['turn_rate']


def _line(label, value='', align='R', w=8, inv=-1, warn=False, grey=False):
    """A panel line: (text, split, inv, warn, grey) - cells [0, split) in the
    LABEL ink, the rest in the VALUE ink; `inv` a cell drawn inverted."""
    if align == 'L':
        t = (label + value).ljust(w)
    else:
        t = label + value.rjust(w - len(label))
    assert len(t) == w, (label, value, w)
    return (t, len(label), inv, warn, grey)


def hold_counts(h, mask, hdmg):
    """(cells holding something, usable cells) - the title's HOLD n/m."""
    use = [i for i in range(CELLS) if usable(mask, hdmg, i)]
    return sum(1 for i in use if h[i][0]), len(use)


def run_view(run):
    """The fields the screens read out of a v3 RUN block's saved part."""
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP3_SIZE])
    return dict(ship=sh, cls=sh['cls'],
                hold=hold_of(run[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS]),
                credits=struct.unpack_from('<I', run, run3_at('run_credits'))[0],
                gseed=struct.unpack_from('<H', run, run3_at('run_gseed'))[0],
                jumps=struct.unpack_from('<H', run, run3_at('run_jumps'))[0],
                kills=struct.unpack_from('<H', run, run3_at('run_kills'))[0])


def inv_panel(v, form='lo'):
    """THE SHIP STATUS PANEL (H-S18), the left quarter: ONE panel for the
    HOLD, SHIP and PARTS tabs (a Tab never redraws it). A line a text row,
    PANEL_LINES of them (the rest blank): the NAME PLATE (the class,
    inverted: inv -3), the role, ARM (the fitted ship's armour: fit_view, the
    SHIP tab's own figure), PWR (the live routing's letter inverted), HULL,
    FIX (the full repair's price), DRV, SPD/TRN (warning ink when the cargo
    costs), GUN, ALT and FLR. The credits and the cargo are the cockpit's
    top strip's; RUN, JUMPS and KILLS are SHIP's detail line."""
    w = VIEW_TEXT[form]['panel']
    sh, k = v['ship'], v['cls']
    c = CLASSES[k]
    d, mass = fit_view(k, sh['parts'])
    cargo = hold_mass(v['hold'])
    spd, trn = load_pcts(k, sh['parts'], cargo)
    gun, alt = d['w']
    pwr = w - 3
    L = [_line('', c['name'], 'L', w, inv=-3),
         _line(c['role'], '', 'L', w),
         _line('ARM', '%d%%' % armour_pct(d['armour']), w=w),
         _line('PWR', 'SBW', w=w, inv=pwr + {0: 1, 1: 0, 2: 2}[v.get('route', sh['route'])]),
         _line('HULL', '%d' % sh['hull'], w=w),
         _line('FIX', '%d' % repair_cost(sh['hull'], d['hull_max'], sh['hdmg']), w=w),
         _line('DRV', drive_secs(d), w=w),
         _line('SPD', '%d%%' % spd, w=w, warn=spd < 100),
         _line('TRN', '%d%%' % trn, w=w, warn=trn < 100),
         _line('GUN', KIND_WORD[gun['kind']], w=w),
         _line('ALT', alt_word(v), w=w),
         _line('FLR', '%d' % sh['flares'], w=w)]
    return L + [_line('', '', 'L', w)] * (PANEL_LINES[form] - len(L))


def drive_secs(d):
    return '%d.%dS' % divmod((d['drive'] * 1000 + 1820) // 3641, 10)


def alt_word(v):
    """The ALT mount: its kind, a missile's with its rounds (MSLn, Mnn)."""
    sh = v['ship']
    alt = fit_view(v['cls'], sh['parts'])[0]['w'][1]
    if alt['kind'] == S.WK_MSL:
        n = sh['ammo'][1]
        return ('MSL%d' % n) if n < 10 else ('M%d' % n)
    return KIND_WORD[alt['kind']]


def inv_title(v, tab=0, form='lo', station=False):
    """The view's row 0: the tab strip (or STATION) at the left, the class
    and HOLD n/m right-aligned. -> (text, (a, b) the cells shown un-inverted:
    the tab in front, or None)."""
    w = VIEW_TEXT[form]['title']
    c = CLASSES[v['cls']]
    used, cap = hold_counts(v['hold'], c['mask'], v['ship']['hdmg'])
    left = ' STATION' if station else ' HOLD  SHIP  PARTS'
    right = ''
    if station or tab == 0:     # the HOLD's load (the cockpit strip's CGO
        right = '%d/%d %dT ' % (used, cap, hold_mass(v['hold']))  # will be fuel)
    return left + right.rjust(w - len(left)), None if station else TAB_AT[tab]


def inv_cell(v, i):
    """A hold cell's two 3-character lines and its kind (H-S18, H-S21):
    'void' outside the mask (not drawn), 'dmg' breached (a hatch), 'empty',
    'item', 'msn' (mission cargo: the mission ink)."""
    mask = CLASSES[v['cls']]['mask']
    if not mask >> i & 1:
        return ('', '', 'void')
    if v['ship']['hdmg'] >> i & 1:
        return ('DMG', '   ', 'dmg')
    it, n = v['hold'][i]
    if not it:
        return (' - ', '   ', 'empty')
    return (ITEMS[it]['label'], '%3d' % n, 'msn' if ITEMS[it]['flags'] & ITF_MISSION else 'item')


def inv_detail(v, i, form='lo'):
    """The detail line under the grid for the cursor's cell (19.14), a
    cell in from the panel's edge."""
    w = VIEW_TEXT[form]['detail']
    kind = inv_cell(v, i)[2]
    if kind == 'dmg':
        t = 'BREACHED: REPAIR IT'
    elif kind == 'empty':
        t = 'EMPTY'
    else:
        it, n = v['hold'][i]
        x = ITEMS[it]
        tail = ('MISSION' if x['flags'] & ITF_MISSION else 'KEEP' if x['flags'] & ITF_KEEP
                else '%dCR' % (n * x['value']))
        t = '%d %s %dT %s' % (n, x['name'], n * x['mass'], tail)
    return (' ' + t)[:w].ljust(w)


def inv_eject_ask(v, i, second=False, form='lo'):
    """E's confirmations (H-S19): `EJECT n LBL? Y/N`, then for mission
    cargo or a KEEP item a second (the owner: a mission dump cancels it)."""
    w = VIEW_TEXT[form]['detail']
    it, n = v['hold'][i]
    x = ITEMS[it]
    if not second:
        t = 'EJECT %d %s? Y/N' % (n, x['label'])
    elif x['flags'] & ITF_MISSION:
        t = 'CANCELS ITS MISSION! Y/N'
    else:
        t = 'IT IS YOURS. EJECT? Y/N'
    return (' ' + t)[:w].ljust(w)


def eject_needs_second(it):
    return bool(ITEMS[it]['flags'] & (ITF_MISSION | ITF_KEEP))


def inv_refused(why, form='lo'):
    return (' ' + why)[:VIEW_TEXT[form]['detail']].ljust(VIEW_TEXT[form]['detail'])


def inv_ejected(n, it, form='lo'):
    return (' EJECTED %d %s' % (n, ITEMS[it]['label']))[:VIEW_TEXT[form]['detail']].ljust(
        VIEW_TEXT[form]['detail'])


EJ_FULL, EJ_NOROOM = 'THE POD IS FULL', 'NO LOOT RECORD FREE'


def eject_request(run, i, node):
    """THE EJECT'S REQUEST (SPEC 19.10; the pod in the world is H6). ONE POD
    AN AREA: the area's pod is the group of the LIVE | POD | HERE records
    (else a new group, the lowest no LIVE record has); the stack joins it as
    a loot record (node, item, count, LIVE | POD | HERE | group << 4) in the
    first record that is not LIVE, the cell is emptied and RRSL_POD = the
    group. REFUSED - nothing changes - when the pod holds POD_STACKS stacks
    (EJ_FULL) or no loot record (or group) is free (EJ_NOROOM).
    -> (the new saved part, RRSL_POD, None) or (run, 0, the refusal)."""
    b = bytearray(run)
    hb = run3_at('run_hold') + 2 * i
    it, n = b[hb], b[hb + 1]
    lo = run3_at('run_loot')
    recs = [b[lo + 4 * k:lo + 4 * k + 4] for k in range(LOOT_N)]
    live = [r for r in recs if r[3] & LF_LIVE]
    here = [r[3] >> LF_GSH for r in live if r[3] & (LF_POD | LF_HERE) == LF_POD | LF_HERE]
    if here:
        g = here[0]
        if sum(1 for r in live if r[3] >> LF_GSH == g) >= POD_STACKS:
            return bytes(run), 0, EJ_FULL
    else:
        used = {r[3] >> LF_GSH for r in live}
        free = [g for g in range(1, 16) if g not in used]
        if not free:
            return bytes(run), 0, EJ_NOROOM
        g = free[0]
    k = next((k for k in range(LOOT_N) if not recs[k][3] & LF_LIVE), None)
    if k is None:
        return bytes(run), 0, EJ_NOROOM
    b[lo + 4 * k:lo + 4 * k + 4] = bytes((node, it, n, LF_LIVE | LF_POD | LF_HERE | g << LF_GSH))
    b[hb] = b[hb + 1] = 0
    return bytes(b), g, None


INV_KEYS = {'up': 0x4800, 'down': 0x5000, 'left': 0x4B00, 'right': 0x4D00}


def inv_step(mask, i, key):
    """The cursor over the cells that exist (the class's mask; a breached
    cell is still a cell): Left/Right the next mask cell of the row that
    way, Up/Down the next row that way that has one, at the column nearest
    (the left one on a tie). No cell that way: it stays."""
    r, c = divmod(i, LAT_W)
    if key in ('left', 'right'):
        d = -1 if key == 'left' else 1
        cc = c + d
        while 0 <= cc < LAT_W:
            if mask >> (r * LAT_W + cc) & 1:
                return r * LAT_W + cc
            cc += d
        return i
    d = -1 if key == 'up' else 1
    rr = r + d
    while 0 <= rr < LAT_H:
        cols = [k for k in range(LAT_W) if mask >> (rr * LAT_W + k) & 1]
        if cols:
            return rr * LAT_W + min(cols, key=lambda k: (abs(k - c), k))
        rr += d
    return i


def inv_first(mask):
    """Where the cursor starts: the first mask cell."""
    return next(i for i in range(CELLS) if mask >> i & 1)


BODY_ROWS = {'lo': 14, 'herc': 24}     # the right part's text rows (y 8 to the detail line)
PSLOTS = 6                              # PARTS' slot rows (utilities: later rows)


def body_w(form):
    """A page's cells: the detail line's less the gutter's (19.13)."""
    return VIEW_TEXT[form]['detail'] - 1


def _lr(left, right, w):
    return (left + right.rjust(w - len(left)))[:w]


def part_name(v, slot):
    pid = v['ship']['parts'][slot]
    return PARTS[pid]['name'] if pid else 'STOCK'


def ship_page(v, form='lo'):
    """THE SHIP TAB (design B, the schematic): its text rows - GUN and ALT
    (the part or STOCK, the mount's kind), the picture's rows blank (the
    outline, st_outl), SHD and NRG (bars: ship_bars), PLANT and DRV, ARMOUR
    and FLR."""
    w = body_w(form)
    sh, k = v['ship'], v['cls']
    d, _ = fit_view(k, sh['parts'])
    nb = BODY_ROWS[form]
    L = [_lr('GUN ' + part_name(v, PS_GUN), KIND_WORD[d['w'][0]['kind']], w),
         _lr('ALT ' + part_name(v, PS_ALT), alt_word(v), w)]
    L += [''] * (nb - 6)
    L += [_lr('SHD', '%d/%d' % (sh['shield'], d['shield_max']), w),
          _lr('NRG', '%d/%d' % (sh['energy'], d['energy_max']), w),
          _lr('PLANT   %d %s' % (d['plant'], S.ROUTE_NAMES[v.get('route', sh['route'])]), 'DRV ' + drive_secs(d), w),
          _lr('ARMOUR  %d%%' % armour_pct(d['armour']), 'FLR %d' % sh['flares'], w)]
    return [t.ljust(w) for t in L]


def ship_bars(v, form='lo'):
    """SHIP's two bars: (row, filled pixels, of pixels)."""
    w = body_w(form)
    sh = v['ship']
    d, _ = fit_view(v['cls'], sh['parts'])
    px = (w - 8) * 8 - 32
    nb = BODY_ROWS[form]
    return [(nb - 4, px * min(sh['shield'], d['shield_max']) // max(1, d['shield_max']) if d['shield_max'] else 0, px),
            (nb - 3, px * min(sh['energy'], d['energy_max']) // max(1, d['energy_max']) if d['energy_max'] else 0, px)]


def ship_detail(v, form='lo'):
    w = VIEW_TEXT[form]['detail']
    return (' RUN %04X  J %d  K %d' % (v['gseed'], v['jumps'], v['kills']))[:w].ljust(w)


def parts_page(v, form='lo', cur=0):
    """THE PARTS TAB (design A): a row a part slot (the cursor's label
    inverted: parts_cursor), then the PANE for the cursor's slot - its part
    (or STOCK; a mount's kind at the right), then what the part does: MASS
    and each of PLANT, ARMOUR, SHIELD, DRIVE it changes (none invented:
    utilities, upgrades, racks and fuels arrive with their waves)."""
    w = body_w(form)
    sh = v['ship']
    d, _ = fit_view(v['cls'], sh['parts'])
    L = ['%-7s%s' % (PS_NAMES[s_], part_name(v, s_)) for s_ in range(PSLOTS)]
    pid = sh['parts'][cur]
    right = ''
    if cur == PS_GUN:
        right = KIND_WORD[d['w'][0]['kind']]
    elif cur == PS_ALT:
        right = alt_word(v)
    L.append(_lr(part_name(v, cur), right, w))
    if not pid:
        L.append('NO PART FITTED')
    else:
        p = PARTS[pid]
        L.append('MASS %dT' % p['mass'])
        for key, lab, f in (('plant', 'PLANT +', '%d'), ('armour', 'ARMOUR +', '%d%%'),
                            ('shield_max', 'SHIELD +', '%d'), ('drive', 'DRIVE +', '%d')):
            if p.get(key, 0):
                L.append(lab + f % (armour_pct(p[key]) if key == 'armour' else p[key]))
    L += [''] * (BODY_ROWS[form] - len(L))
    return [t[:w].ljust(w) for t in L]


def parts_detail(v, form='lo'):
    w = VIEW_TEXT[form]['detail']
    return ' FITTED AT A STATION'.ljust(w)


def sell(credits, h, i):
    """SELL at a station (H-S22, this phase): the cell's stack at its base
    value, credits saturating at CR_MAX; mission cargo and KEEP items are
    not for sale. -> (credits, hold, sold)."""
    it, n = h[i]
    if not it or ITEMS[it]['flags'] & (ITF_MISSION | ITF_KEEP):
        return credits, list(h), False
    h = list(h)
    h[i] = (0, 0)
    return min(CR_MAX, credits + n * ITEMS[it]['value']), h, True


SVC_REPAIR, SVC_REARM, SVC_REFUEL = 1, 2, 4   # RRSL_SVC: a bit SET, NOT offered


def stn_panel(v, sel, new=None, form='lo', svc=0):
    """THE STATION MENU (H-S22) in the left quarter: the seven entries (the
    greyed ones a fact), the selection inverted, then the bank before and
    after the choice under the cursor (`new`, None: blank), the hull and
    the breached sections."""
    w = VIEW_TEXT[form]['panel']
    sh = v['ship']
    L = []
    for k, name in enumerate(STN_MENU):
        L.append(_line(name, '', 'L', w, inv=-2 if k == sel else -1,
                       grey=k not in STN_LIVE or (k == M_REPAIR and svc & SVC_REPAIR)))
    L += [_line('', '', 'L', w),
          _line('CR', '', 'L', w), _line('', '%d' % v['credits'], w=w),
          _line('NEW', '', 'L', w), _line('', '' if new is None else '%d' % new, w=w),
          _line('', '', 'L', w),
          _line('HULL', '%d' % sh['hull'], w=w),
          _line('BREACH', '%d' % bin(sh['hdmg']).count('1'), w=w)]
    return L + [_line('', '', 'L', w)] * (PANEL_LINES[form] - len(L))


def stn_detail(v, sel, cell=None, form='lo', svc=0):
    """The detail line at a station: the choice under the cursor - a greyed
    one's reason, REPAIR's price, SELL's (cell None: the menu's own line)."""
    w = VIEW_TEXT[form]['detail']
    sh = v['ship']
    hmax = CLASSES[v['cls']]['hull_max']
    if sel in STN_WHY:
        t = STN_WHY[sel]
    elif sel == M_REPAIR and svc & SVC_REPAIR:
        t = 'NO REPAIRS HERE'
    elif sel == M_REPAIR:
        c = repair_cost(sh['hull'], hmax, sh['hdmg'])
        t = 'NOTHING TO REPAIR' if not c else 'REPAIR ALL %dCR' % c
    elif sel == M_LEAVE:
        t = 'ENTER: LEAVE THE DOCK'
    elif cell is None:
        t = 'ENTER: CHOOSE A STACK'
    else:
        it, n = v['hold'][cell]
        kind = inv_cell(v, cell)[2]
        if kind == 'dmg':
            t = 'BREACHED: REPAIR IT'
        elif kind == 'empty':
            t = 'EMPTY'
        elif ITEMS[it]['flags'] & (ITF_MISSION | ITF_KEEP):
            t = 'NOT FOR SALE'
        else:
            t = 'SELL %d %s %dCR' % (n, ITEMS[it]['name'], n * ITEMS[it]['value'])
    return (' ' + t)[:w].ljust(w)


def stn_new(v, sel, cell=None, svc=0):
    """NEW, the bank after the choice under the cursor: REPAIR's, SELL's on
    a stack it would sell; else None (blank)."""
    sh = v['ship']
    if sel == M_REPAIR and svc & SVC_REPAIR:
        return None
    if sel == M_REPAIR:
        hmax = CLASSES[v['cls']]['hull_max']
        if not repair_cost(sh['hull'], hmax, sh['hdmg']):
            return None
        return repair(v['credits'], sh['hull'], hmax, sh)[0]
    if sel == M_SELL and cell is not None:
        cr, _, ok = sell(v['credits'], v['hold'], cell)
        return cr if ok else None
    return None


# STN's generated data (rrstn.inc): a class record, then the outlines
STNC = [('role', '9s'), ('mask', 'I'), ('latc', 'B'), ('latr', 'B'),
        ('speed', 'H'), ('turn', 'B'), ('hull', 'H'), ('shield', 'H'), ('energy', 'H'),
        ('armour', 'B'), ('plant', 'B'), ('drive', 'B'), ('mass', 'B'), ('gun', 'B'),
        ('alt', 'B'), ('out0', 'H'), ('out1', 'H')]
STNC_FMT = '<' + ''.join(f for _, f in STNC)
STNC_SIZE = struct.calcsize(STNC_FMT)
STNP = [('slot', 'B'), ('mass', 'B'), ('plant', 'B'), ('armour', 'B'), ('shield', 'B'),
        ('drive', 'B'), ('kind', 'B'), ('name', '10s')]
STNP_FMT = '<' + ''.join(f for _, f in STNP)
STNP_SIZE = struct.calcsize(STNP_FMT)
OUT_FORMS = (('lo', 'cga'), ('herc', 'herc'))


def stn_layout(cls, form):
    """A class's hold drawn in a form (19.14; rrshipart's art): -> (gx, gy,
    pw, ph, polygons) in the grid area's pixels, x and gx HALVED on
    Hercules (its area is 320 wide: a byte holds 0..255)."""
    import rrshipart as A
    ad = dict(OUT_FORMS)[form]
    c = A.CLASSES[cls]
    cells = [(i % LAT_W, i // LAT_W) for i in range(CELLS) if CLASSES[cls]['mask'] >> i & 1]
    zoom, pitch = A.prove_mask(c, cells, ad)
    W, H = A.AREA[ad]['w'], A.AREA[ad]['h']
    polys = A.pixel_outline(c[1], ad, zoom)
    g = A.grid(ad, c[2], A.raster(polys, W, H), pitch)
    gx, gy = g[(0, 0)][:2]
    if form == 'herc':
        gx //= 2
        polys = [[(x // 2, y) for x, y in q] for q in polys]
    return gx, gy, pitch[0], pitch[1], polys


def msg_slot(form):
    """The cockpit's MESSAGE SLOT (rrpanel's TS_MSG text, 20 cells) in VIEW
    pixels - the one source for STN's foot strip, which covers it while STN
    is up and puts it back at the close (REGULUS-SPEC 19.13). Every adapter
    of the form, every ship's cockpit, must agree."""
    import rrpanel as P
    at = set()
    for a in P.FAMILY[form]:
        vx, vy = P.ADAPTERS[a]['view'][:2]
        for s_ in P.SHIPS:
            _, inst, _ = P.build(a, s_)
            m = [(i['x'] - vx, i['y'] - vy) for i in inst if i['type'] == P.IT_TEXT and i['src'] == P.TS_MSG]
            assert len(m) == 1, (a, s_)
            at.add(m[0])
    assert len(at) == 1, (form, at)
    return at.pop()


def emit_stn(outdir):
    """build/rrgen/rrstn.inc for STN (never committed): the item table, the
    parts, a record a class with its two outlines (REGULUS-SPEC 19.14)."""
    import rrshipart as A
    assert [c[0] for c in A.CLASSES] == CLASS_NAMES
    L = ['; rrstn.inc - generated by tools/rrship.py stn (REGULUS-SPEC 19.14). DO NOT EDIT.',
         'STN_NCLASS equ %d' % CLASS_N, 'STN_NITEM equ %d' % ITEM_N, 'STN_NPART equ %d' % PART_N,
         'STN_ITEMSZ equ %d' % ITEM_SIZE, 'STNC_SIZE equ %d' % STNC_SIZE, 'STNP_SIZE equ %d' % STNP_SIZE,
         'STN_CRMAX equ %d' % CR_MAX, 'STN_ARMMAX equ %d' % S.ARMOUR_MAX, 'STN_FMIN equ %d' % F_MIN,
         'STN_LOADSH equ %d' % LOAD_SH, 'STN_TURNMIN equ %d' % TURN_MIN,
         'STN_RHULL equ %d' % REPAIR_HULL_CR, 'STN_RCELL equ %d' % REPAIR_CELL_CR,
         'STN_BRK0 equ %d' % BREACH_AT[0], 'STN_BRK1 equ %d' % BREACH_AT[1],
         'STN_PODSTK equ %d' % POD_STACKS, 'ITF_MISSION equ %d' % ITF_MISSION, 'ITF_KEEP equ %d' % ITF_KEEP, 'ITF_PART equ %d' % ITF_PART]
    off = 0
    for n, f in STNC:
        L.append('STNC_%s equ %d' % (n.upper(), off))
        off += struct.calcsize('<' + f)
    off = 0
    for n, f in STNP:
        L.append('STNP_%s equ %d' % (n.upper(), off))
        off += struct.calcsize('<' + f)
    L.append('stn_items:')
    for i in range(ITEM_N):
        L.append('    db %s' % ', '.join(str(x) for x in item_bytes(i)))
    L.append('stn_parts:')
    for pid in range(PART_N):
        p = PARTS[pid] or dict(slot=0, mass=0, name='STOCK')
        b = struct.pack(STNP_FMT, p['slot'], p['mass'], p.get('plant', 0), p.get('armour', 0),
                        p.get('shield_max', 0), p.get('drive', 0), p['w']['kind'] if 'w' in p else 0,
                        p['name'].encode().ljust(10, b'\0'))
        L.append('    db %s' % ', '.join(str(x) for x in b))
    L.append('stn_classes:')
    for k, c in enumerate(CLASSES):
        lat = A.CLASSES[k][2]
        assert len(c['role']) <= 8, c['role']   # NUL-ended in 9 (the name: FS_PNAMES)
        L.append('    db ' + ', '.join(str(x) for x in c['role'].encode().ljust(9, b'\0')))
        L.append('    dd 0x%08X' % c['mask'])
        L.append('    db %d, %d' % lat)
        L.append('    dw %d' % c['speed_max'])
        L.append('    db %d' % c['turn_rate'])
        L.append('    dw %d, %d, %d' % (c['hull_max'], c['shield_max'], c['energy_max']))
        L.append('    db %d, %d, %d, %d, %d, %d' % (c['armour'], c['plant'], c['drive'], c['mass'],
                                                  c['w'][0]['kind'], c['w'][1]['kind']))
        L.append('    dw stn_out%d_0, stn_out%d_1' % (k, k))
    L.append('stn_stats:          ; derive(class): the stock block STN loads (19.3)')
    for k in range(CLASS_N):
        b = derive(k)
        L.append('    db %s' % ', '.join(str(x) for x in b))
    L.append('STN_STATSZ equ %d' % len(derive(0)))
    total = 0
    for k in range(CLASS_N):
        for fi, (form, _) in enumerate(OUT_FORMS):
            gx, gy, pw, ph, polys = stn_layout(k, form)
            b = [gx, gy, pw, ph, len(polys)]
            for q in polys:
                b.append(len(q))
                for x, y in q:
                    b += [x, y]
            assert all(0 <= x <= 255 for x in b)
            total += len(b)
            L.append('stn_out%d_%d: db %s' % (k, fi, ', '.join(str(x) for x in b)))
    L.append('STN_OUTBYTES equ %d' % total)
    for k, (x, y) in enumerate(msg_slot(f) for f in ('lo', 'herc')):
        L.append('STN_MSGX%d equ %d' % (k, x))
        L.append('STN_MSGY%d equ %d' % (k, y))
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'rrstn.inc'), 'w') as f:
        f.write('\n'.join(L) + '\n')
    return total


# ---------------------------------------------------------------------------
# emit (Wave H2 on: rrship.inc, never committed)
# ---------------------------------------------------------------------------


def emit_fence(outdir):
    """rrshipf.inc (Wave H1, never committed): what the SPINE's slot fence
    and SHL's slot box need of these tables, derived - so a class, a part or
    an item added here moves the guest's fence with it, and nothing assumes
    six classes. Constants, then two macros: RRSHP_FENCE (the spine's
    tables) and RRSHP_NAMES (the class names, 8 cells each, for SHL)."""
    import rrsim as SM
    L = ['; rrshipf.inc - generated by tools/rrship.py emit-fence (REGULUS-SPEC 19.7). DO NOT EDIT.',
         'RRSHP_CLASSES equ %d' % CLASS_N, 'RRSHP_CLASSMAX equ %d' % CLASS_MAX,
         'RRSHP_PARTS equ %d' % PART_N, 'RRSHP_ITEMS equ %d' % ITEM_N, 'RRSHP_BGS equ %d' % BG_N,
         'RRSHP_ROUTES equ %d' % SM.ROUTE_N, 'RRSHP_BRKS equ %d' % len(BREACH_AT),
         'RRSHP_CRMAX equ %d' % CR_MAX, 'RRSHP_INTROMAX equ %d' % INTRO_STORY,
         'RRSHP_SLOTS equ %d' % PART_SLOTS,
         '%macro RRSHP_FENCE 0',
         'rrshp_fmask: dd %s' % ', '.join('0x%08X' % c['mask'] for c in CLASSES),
         'rrshp_fpslot: db %s' % ', '.join(str(0xFF if p is None else p['slot']) for p in PARTS),
         'rrshp_fstack: db %s' % ', '.join(str(0 if it is None else it['stack']) for it in ITEMS),
         '%endmacro',
         '%macro RRSHP_NAMES 0',
         'rrshp_cname: db %s' % ', '.join("'%-8s'" % nm[:8] for nm in CLASS_NAMES),
         '%endmacro']
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, 'rrshipf.inc')
    txt = '\n'.join(L) + '\n'
    if not os.path.exists(out) or open(out).read() != txt:
        with open(out, 'w') as f:
            f.write(txt)


def emit(outdir):
    L = ['; rrship.inc - generated by tools/rrship.py emit (REGULUS-SPEC 19). DO NOT EDIT.',
         'RRSHP_CLASSES equ %d' % CLASS_N, 'RRSHP_LATW equ %d' % LAT_W, 'RRSHP_LATH equ %d' % LAT_H,
         'RRSHP_CELLS equ %d' % CELLS, 'RRSHP_ITEMS equ %d' % ITEM_N, 'RRSHP_ITEMSZ equ %d' % ITEM_SIZE,
         'RRSHP_PARTS equ %d' % PART_N, 'RRSHP_LOADSH equ %d' % LOAD_SH, 'RRSHP_FMIN equ %d' % F_MIN,
         'RRSHP_TURNMIN equ %d' % TURN_MIN, 'RRSHP_BRK0 equ %d' % BREACH_AT[0],
         'RRSHP_BRK1 equ %d' % BREACH_AT[1], 'RRSHP_RHULL equ %d' % REPAIR_HULL_CR,
         'RRSHP_RCELL equ %d' % REPAIR_CELL_CR, 'RRSHP_SAVE equ %d' % SAVE_SIZE,
         "rrshp_s_cur: db '%s', 0" % CURRENCY]
    for k, c in enumerate(CLASSES):
        L.append('rrshp_stat%d: db %s' % (k, ', '.join(str(x) for x in derive(k))))
    L.append('rrshp_mass: db %s' % ', '.join(str(c['mass']) for c in CLASSES))
    L.append('rrshp_bonus: db %s' % ', '.join(str(c['dmg_bonus']) for c in CLASSES))
    L.append('rrshp_sensor: db %s' % ', '.join(str(c['sensor']) for c in CLASSES))
    L.append('rrshp_salvage: db %s' % ', '.join(str(c['salvage']) for c in CLASSES))
    L.append('rrshp_mask: dd %s' % ', '.join('0x%08X' % c['mask'] for c in CLASSES))
    for i in range(ITEM_N):
        L.append('rrshp_item%d: db %s' % (i, ', '.join(str(x) for x in item_bytes(i))))
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'rrship.inc'), 'w') as f:
        f.write('\n'.join(L) + '\n')

# ---------------------------------------------------------------------------
# the selfcheck
# ---------------------------------------------------------------------------


def selfcheck():
    bad = []

    def check(c, msg):
        if not c:
            bad.append(msg)
    G = _G()
    # 1. the classes: masks inside the lattice, cells, sane stats; the
    #    stock derivation with no cargo is the class (no load), 44 bytes
    shapes = [6, 3, 4, 6, 16, 28, 4, 12]
    for k, c in enumerate(CLASSES):
        check(c['mask'] >> CELLS == 0, '%s: mask past the lattice' % c['name'])
        check(bin(c['mask']).count('1') == shapes[k], '%s: %d cells' % (c['name'], bin(c['mask']).count('1')))
        check(0 < c['mass'] <= 255 and 0 < c['drive'] <= 255 and c['armour'] <= S.ARMOUR_MAX,
              '%s: a byte out of range' % c['name'])
        s = stat_of(derive(k))
        check(len(derive(k)) == S._size(S.STAT22) and s.speed_max == c['speed_max'] and s.turn_rate == c['turn_rate']
              and s.plant == c['plant'] and s.armour == c['armour'] and s.drive == c['drive'],
              '%s: the stock derivation is not the class' % c['name'])
    # ATLAS is the most the CGA/EGA/VGA viewscreen holds legibly inside the
    # format: 7 columns fit its grid area at the legible pitch, 8 do not;
    # Hercules holds all 8 (REGULUS-SHIPS-PLAN 3.7)
    for ad, (gw, gh) in VIEW_GRID.items():
        n = VIEW_COLS[ad]
        check(n * CELL_W + 1 <= gw and (n == LAT_W or (n + 1) * CELL_W + 1 > gw)
              and LAT_H * CELL_H + 1 <= gh, '%s: %d columns is not the legible most' % (ad, n))
    for k, c in enumerate(CLASSES):
        cols = max((i % LAT_W) + 1 for i in range(CELLS) if c['mask'] >> i & 1)
        check(cols <= VIEW_COLS['lo'], '%s: %d columns do not fit the viewscreen' % (c['name'], cols))
    check(CLASSES[ATLAS]['mask'] == 0x7F7F7F7F, 'ATLAS is not 7 x 4')
    # the masks and grid areas are the art's (tools/rrshipart.py, which
    # proves each mask's cells inside its hull's outline on every adapter)
    import rrshipart as A
    check([c[0] for c in A.CLASSES] == CLASS_NAMES[:ART_CLASSES], 'rrshipart\'s classes')
    check([A.mask_dd(A.pick_mask(c)[0]) for c in A.CLASSES] == [c['mask'] for c in CLASSES[:ART_CLASSES]],
          'the masks are not rrshipart.pick_mask\'s')
    check((A.AREA['cga']['w'], A.AREA['cga']['h']) == VIEW_GRID['lo'] and
          (A.AREA['herc']['w'], A.AREA['herc']['h']) == VIEW_GRID['herc'] and A.MIN_PITCH == (CELL_W, CELL_H),
          'the grid areas are not the art\'s')
    # 2. CORSAIR is today's player fighter but its armour (REGULUS-SHIPS-PLAN 3.2)
    s, f = stat_of(derive(CORSAIR)), S.SHIPS['fighter']
    for k in ('speed_max', 'rev_max', 'accel', 'turn_k', 'turn_rate', 'shield_max', 'shield_delay',
              'hull_max', 'energy_max', 'plant', 'hit_radius', 'bump', 'model', 'flares', 'drive'):
        check(getattr(s, k) == f[k], 'CORSAIR %s %d, today\'s fighter %d' % (k, getattr(s, k), f[k]))
    check([(w.dmg, w.cool, w.energy, w.range, w.ammo) for w in s.w] ==
          [(w['dmg'], w['cool'], w['energy'], w['range'], w['ammo']) for w in f['w']], 'CORSAIR\'s mounts')
    # 3. the bonus and the load
    m = stat_of(derive(MASTIFF))
    check((m.w[0].dmg, m.w[1].dmg) == (22, 50), 'MASTIFF\'s bonus: %d, %d' % (m.w[0].dmg, m.w[1].dmg))
    check(load_factor(120, 300) == 157 and load_factor(70, 120) == 179 and load_factor(40, 60) == 186,
          'the load factor\'s worked examples')
    check(load_factor(120, 60000) == F_MIN, 'the floor')
    prev = 999
    for cargo in range(0, 2000, 7):
        f8 = load_factor(90, cargo)
        check(f8 <= prev, 'the load factor rises with cargo at %d' % cargo)
        prev = f8
    a = stat_of(derive(ATLAS, cargo=300))
    check(a.speed_max == 1800 * 157 >> 8 and a.turn_rate == max(TURN_MIN, 128 * 157 >> 8)
          and a.accel == 18, 'a loaded ATLAS: speed, turn, accel')
    # 4. parts: each part changes what it says and only that
    for pid in range(1, PART_N):
        p = PARTS[pid]
        parts = [0] * PART_SLOTS
        parts[p['slot']] = pid
        d0, m0 = fitted(WREN, [0] * PART_SLOTS)
        d1, m1 = fitted(WREN, parts)
        check(m1 == m0 + p['mass'], 'part %s: mass' % p['name'])
        diff = {k for k in d0 if d0[k] != d1[k]}
        want = {'w'} if 'w' in p else {k for k in ('plant', 'armour', 'shield_max', 'drive') if k in p}
        check(diff == want, 'part %s changes %r' % (p['name'], diff))
        check(ITEMS[part_item(pid)]['flags'] & ITF_PART, 'part %s is not an item' % p['name'])
    check(all(len(item_bytes(i)) == ITEM_SIZE for i in range(ITEM_N)), 'an item record\'s size')
    # 5. the hold
    mask = CLASSES[PILGRIM]['mask']
    h, left = hold_put(hold_empty(), mask, 0, I_ORE, 25)
    used = [i for i in range(CELLS) if h[i][0]]
    check(left == 0 and [h[i][1] for i in used] == [10, 10, 5] and all(mask >> i & 1 for i in used),
          'hold_put: stacks of 10 in the mask')
    h, left = hold_put(h, mask, 0, I_ORE, 3)
    check(h[used[2]][1] == 8 and left == 0, 'hold_put tops up first')
    h2, left = hold_put(hold_empty(), CLASSES[KITE]['mask'], 0, I_MACHINES, 99)
    check(left == 99 - 15, 'a full hold leaves the rest (%d)' % left)
    check(hold_mass(h) == 28 * 2, 'hold mass')
    h3, out = eject(h, [used[0], used[2], 0])
    check(out == [(used[0], I_ORE, 10), (used[2], I_ORE, 8)] and hold_mass(h3) == 20, 'eject')
    v = hold_view(h, mask, 1 << used[1])
    check(v[0][0] == 'ORE10' and v[0][1] == 'DMG' and v[0][2] == 'ORE8' and v[0][7] == '.',
          'hold_view %r' % v[:2])
    # 6. breach and repair
    check([breach_due(x, 300) for x in (300, 200, 199, 99, 98, 0)] == [0, 0, 1, 1, 2, 2], 'breach_due')
    h4, _ = hold_put(hold_empty(), CLASSES[ATLAS]['mask'], 0, I_SCRAP, 300)
    sh = dict(brk=0, hdmg=0)
    h5, sh5, loss = breach_apply(h4, CLASSES[ATLAS]['mask'], sh, 90, 300, 0x2A17, 3)
    check(len(loss) == 2 and sh5['brk'] == 2 and bin(sh5['hdmg']).count('1') == 2
          and hold_mass(h5) == 260, 'two breaches below a third: %r' % loss)
    h6, sh6, loss6 = breach_apply(h5, CLASSES[ATLAS]['mask'], sh5, 90, 300, 0x2A17, 3)
    check(not loss6, 'a breach twice for one threshold')
    check(breach_apply(h4, CLASSES[ATLAS]['mask'], sh, 90, 300, 0x2A17, 3) == (h5, sh5, loss),
          'breach_apply is not a function of the run')
    check(breach_pick(1, 1, 5) is None, 'no usable cell, no pick')
    cr, hull, sh7 = repair(1000, 90, 300, sh5)
    check(hull == 300 and cr == 1000 - 420 - 80 and sh7['hdmg'] == 0 and sh7['brk'] == 0, 'full repair')
    cr, hull, sh8 = repair(100, 90, 300, sh5)
    check(hull == 140 and cr == 0 and sh8['hdmg'] == sh5['hdmg'] and sh8['brk'] == 1, 'partial repair')
    check(repair_cost(90, 300, sh5['hdmg']) == 500, 'repair_cost')
    # 7. the enemy tier rule: tier 0 is the table
    for e in range(len(ENEMIES)):
        check(enemy_stat(e, 0)['hull_max'] == S.ENEMY_SHIPS[ENEMIES[e]]['hull_max']
              and [w['dmg'] for w in enemy_stat(e, 0)['w']] == [w['dmg'] for w in S.ENEMY_SHIPS[ENEMIES[e]]['w']]
              and enemy_stat(e, 0)['armour'] == 0, 'enemy %d at tier 0' % e)
        hs = [enemy_stat(e, t)['hull_max'] for t in range(TIER_MAX + 1)]
        check(hs == sorted(hs) and hs[-1] == hs[0] + (hs[0] * 7 >> 3), 'enemy %d hull by tier %r' % (e, hs))
    # 8. NEW RUN and the slot file: round trips in every position
    data = None
    recs = {}
    for n in range(1, SLOTS + 1):
        rec, blk = new_slot(n, (n - 1) % CLASS_N, 0, 0x2A17 + n, debug=(n - 1) % CLASS_N != WREN)
        check(len(rec) == SL_SIZE, 'slot size')
        data = put_slot(data, n, rec)
        recs[n] = rec
    loaded = load_save(data)
    check(all(w == SW_OK for w, _ in loaded), 'nine new slots load: %r' % [w for w, _ in loaded])
    r1 = loaded[0][1]
    run = r1['run']
    check(struct.unpack_from('<I', run, run3_at('run_credits'))[0] == 500 and run[run3_at('run_intro')] == INTRO_TUTOR
          and hold_of(run[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS])[CLASSES[WREN]['mask'].bit_length() - 6][0] in (0, I_FOOD, I_EFFECTS),
          'a new run\'s credits, intro')
    hh = hold_of(run[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS])
    check(sorted((i, n) for i, n in hh if i) == [(I_FOOD, 4), (I_EFFECTS, 1)], 'the background\'s cargo %r' % hh)
    check(new_slot(1, WREN, 0, 0x2A18)[0] == recs[1], 'new_slot is not deterministic')
    # every single-bit flip of three records, in three positions, refused
    # alone
    for n in (1, 5, 9):
        base = (n - 1) * SL_SIZE
        for bit in range(0, SL_SIZE * 8, 3):
            d = bytearray(data)
            d[base + bit // 8] ^= 1 << (bit & 7)
            ws = [w for w, _ in load_save(bytes(d))]
            if ws[n - 1] != SW_BAD or any(w != SW_OK for k, w in enumerate(ws) if k != n - 1):
                check(False, 'a flip at slot %d bit %d: %r' % (n, bit, ws))
                break
    # the meaning fence (RED ARMS): records with a good checksum but a bad
    # fact, each refused; the debug flag lets a locked class through
    def doctored(fn, n=2, debug=False):
        rec, blk = new_slot(n, KITE, 0, 0x1234, debug=debug)
        b = bytearray(rec)
        fn(b)
        struct.pack_into('<H', b, SL_SUM, rol_sum(b, SL_SUM))
        return load_slot(bytes(b), n)[0]
    R = SL_RUN
    check(doctored(lambda b: None, debug=True) == SW_OK, 'a debug KITE refused')
    check(doctored(lambda b: None) == SW_BAD, 'red arm: a locked KITE without debug passed')

    def unlock(b):
        b[SL_META + META_UNLOCKED] |= 1 << KITE
    check(doctored(unlock) == SW_OK, 'an unlocked KITE refused')
    for what, fn in (
            ('slot not its position', lambda b: (unlock(b), b.__setitem__(5, 3))),
            ('routing 3', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_ship') + 11, 3))),
            ('class 6', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_ship') + 1, 6))),
            ('an item outside the mask', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 2, I_ORE),
                                                    b.__setitem__(R + run3_at('run_hold') + 2 * 2 + 1, 1))),
            ('a count past the stack', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 0 + 1, 11))),
            ('item 0 with a count', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 8 + 1, 2))),
            ('an unknown item', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 8, ITEM_N),
                                           b.__setitem__(R + run3_at('run_hold') + 2 * 8 + 1, 1))),
            ('a part in the wrong slot', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_ship') + 12, 3))),
            ('credits past CR_MAX', lambda b: (unlock(b), struct.pack_into('<I', b, R + run3_at('run_credits'), CR_MAX + 1))),
            ('background 1', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_bg'), 1))),
            ('ALIVE without LIVE', lambda b: (unlock(b), b.__setitem__(6, SS_KILLED))),
            ('WREN not unlocked', lambda b: (unlock(b), b.__setitem__(SL_META + META_UNLOCKED, 1 << KITE)))):
        check(doctored(fn) == SW_BAD, 'red arm: %s passed the fence' % what)
    # the KITE's mask is cells 0, 1, 8 (its claws), FOOD in 0, EFFECTS in 1
    check(CLASSES[KITE]['mask'] == 0x103, 'the KITE\'s mask moved: the red arms above assume it')
    # 9. the run's end: an abandon pays as a death, counted as an abandon
    w, r = load_slot(recs[1], 1)
    e = load_slot(run_end(r, SS_ABANDONED), 1)
    k = load_slot(run_end(r, SS_KILLED), 1)
    check(e[0] == SW_OK and e[1]['state'] == SS_ABANDONED and e[1]['meta']['pts'] == k[1]['meta']['pts'] > 0
          and e[1]['meta']['abandons'] == 1 and e[1]['meta']['deaths'] == 0, 'ABANDON pays as a death')
    check(run_choices(*load_slot(recs[1], 1)) == ['CONTINUE', 'ABANDON RUN'] and run_choices(*e) == ['NEW RUN'],
          'the front screen\'s choices')
    check(box_lines(1, *e)[1] == 'LAST RUN: ABANDONED' and box_lines(1, *e)[3].startswith(CURRENCY)
          and max(len(t) for t in box_lines(1, *e) + box_lines(1, *load_slot(recs[1], 1))) <= BOX_W,
          'the box: %r' % box_lines(1, *e))
    check(box_lines(4, SW_EMPTY, None)[1] == 'EMPTY' and box_lines(4, SW_BAD, None)[1] == 'SLOT DAMAGED', 'box')
    # 10. the write window: cluster-aligned, holds the slot, inside the file
    for clus in (512, 1024, 2048, 4096):
        for n in range(1, SLOTS + 1):
            off, cnt = write_window(n, clus)
            check(off % clus == 0 and off <= (n - 1) * SL_SIZE and off + cnt >= n * SL_SIZE
                  and off + cnt <= SAVE_SIZE and (cnt % 512 == 0 or off + cnt == SAVE_SIZE),
                  'write_window(%d, %d) = %d, %d' % (n, clus, off, cnt))
    check(write_window(2, 1024) == (0, 1024) and write_window(9, 1024) == (4096, 512), 'the 360KB windows')
    # 11. the ship record v3 round trip and today's layout untouched
    d = ship_fresh(MASTIFF, [0, 2, 3, 0, 5, 0])
    d['hdmg'], d['brk'], d['route'] = 0x41, 1, 2
    check(ship_unpack(ship_pack(d)) == d, 'the ship record')
    check(G.RUN_V == 3 and G.run_at('run_nodes') == RUN_SAVED3 == 228 and G.run_at('run_nodes', 2) == 138,
          'rrgal\'s RUN_V is 3 (the guest\'s since H1) and the saved part 228')
    for b in bad:
        print('FAIL:', b)
    print('rrship selfcheck', 'OK' if not bad else 'FAILED', '(%d classes, %d items, %d parts, %d-cell lattice, '
          'save %d bytes)' % (CLASS_N, ITEM_N, PART_N, CELLS, SAVE_SIZE))
    return not bad


def table():
    print('%-8s %5s %5s %5s %4s %4s %4s %3s %3s %4s %5s %4s %5s %5s' % (
        'class', 'speed', 'rev', 'accl', 'deg', 'shd', 'hull', 'arm', 'pwr', 'nrg', 'drive', 'mass', 'cells', CURRENCY))
    for k, c in enumerate(CLASSES):
        s = stat_of(derive(k))
        print('%-8s %5d %5d %5d %4.1f %4d %4d %3d %3d %4d %5d %4d %5d %5d' % (
            c['name'], s.speed_max, s.rev_max, s.accel, s.turn_rate * 2086 / (256 << (s.turn_k + 1)),
            s.shield_max, s.hull_max, s.armour * 100 // 256, s.plant, s.energy_max, s.drive, c['mass'],
            bin(c['mask']).count('1'), c['unlock']))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('cmd', nargs='?')
    ap.add_argument('args', nargs='*')
    a = ap.parse_args()
    if a.selfcheck:
        sys.exit(0 if selfcheck() else 1)
    if a.cmd == 'table':
        table()
    elif a.cmd == 'derive':
        k = CLASS_NAMES.index(a.args[0].upper())
        s = stat_of(derive(k, cargo=int(a.args[1]) if len(a.args) > 1 else 0))
        for off, nm, kind in S._walk(S.STAT22):
            print('%3d %-14s' % (off, nm), end=' ')
            v = s
            for part in nm.replace(']', '').replace('[', '.').split('.'):
                v = v[int(part)] if part.isdigit() else getattr(v, part)
            print(v)
    elif a.cmd == 'slots':
        data = open(a.args[0], 'rb').read() if os.path.exists(a.args[0]) else None
        for n, (why, rec) in enumerate(load_save(data), 1):
            print(' | '.join(box_lines(n, why, rec)))
    elif a.cmd == 'emit':
        emit(a.args[0])
    elif a.cmd == 'emit-fence':
        emit_fence(a.args[0])
    elif a.cmd == 'stn':
        n = emit_stn(a.args[0])
        print('rrship: rrstn.inc, the outlines %d bytes' % n)
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
