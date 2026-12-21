#!/usr/bin/env python3
"""rrship - Regulus Run's ships, the hold, credits and the save slots: the
NORMATIVE reference for REGULUS-SPEC 19 (Phase 4a, docs/plans/
REGULUS-SHIPS-PLAN.md). The guest is made equal to this file, as FLT is to
rrsim.py and GEN to rrgal.py.

    python3 tools/rrship.py --selfcheck        every proof below, red arms too
    python3 tools/rrship.py table              the classes, derived
    python3 tools/rrship.py derive KITE 40     one class's block with 40 t of cargo
    python3 tools/rrship.py slots DIR          a SYSTEM/APPDATA's nine slot boxes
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
  the slots   ONE FILE A SLOT (REGULUS-SPEC 19.7.4): REGULUSn.SAV, a 1,024-
              byte slot record each, fenced alone, no file for an empty
              slot; a FOLDER is {n: bytes}; META per slot (CROWNS,
              unlocks); new_run, run_end, the box

Integers only, no dict order the guest could not reproduce (every table is
a list in id order), nothing timed.
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrsim as S       # noqa: E402
import rricons as IC    # noqa: E402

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
# THE ARMS (REGULUS-SPEC 12.7.3-12.7.7, RR_SIMVER 25 / RR_ABI 53; REGULUS-
# WEAPONS-PLAN sections 9-12, the owner's picks). ONE TABLE of weapons, one
# of upgrades, one of utilities: a class's stock fit, an enemy's mounts, a
# hold item and the guest's tables (rrarms.inc) are all read out of these.
# EVERY NUMBER IS PROPOSED FOR BALANCE (the owner's play test, plan 12.1).
# ---------------------------------------------------------------------------

# a weapon's FORM (what it is to the player and the shops) - the engine's
# kind is the record's (WK_*): a GUN is a beam on rounds, an AUTO no mount's
WT_BEAM, WT_GUN, WT_BOLT, WT_MSL, WT_AUTO = range(5)
WT_NAMES = ('BEAM', 'GUN', 'BOLT', 'MSL', 'AUTO')
# MOUNT SIZES (plan 3.1): a weapon fits a mount of its size or larger
SZ_L, SZ_M, SZ_H = 0, 1, 2
SZ_NAMES = 'LMH'
# THE FX ENUM (the record's kind bits 2-4; 0 none - the wave that builds one
# reads it, nothing before: REGULUS-SPEC 12.7.2). Beams and guns:
FX_HEAT = 1     # VIGIL, CRESSET: `lead` heat a shot, HEAT_MAX locks (A3)
FX_DRAW = 2     # ARBALEST: held to draw (`lead` ticks to a full draw), loosed
                # on the release; dmg + draw / 3, pierce draw x 2 to `pierce`
FX_ARC = 3      # WARDEN, SCEPTRE: self-aiming, `lead` the arc - 0 the front
                # hemisphere, 255 all round, n a cone |x|,|y| < z >> (n - 1) (A2)
FX_NOVA = 4     # CORONA: everything in range, energy / 8, `energy` the least (A6)
FX_BURST = 5    # FOWLER: FX_ARC's cone tested at once, a burst of dots (A2)
# ...missiles:
FX_PAIR = 1     # STARLING: two at a press, each its own decoy draw (A3)
FX_EMP = 2      # PALL: shields, a stalled recharge, energy taken (A3)
FX_TRUE = 3     # LODESTONE: no flare decoys it; a round back each jump (A3; RR_SIMVER 85)
# a weapon's FLAGS
WF_GAUGE = 0x01     # a GAUGE weapon (heat or draw: the cockpit's shared gauge,
                    # RRSX_GAUGE 2-4) - at most one fitted (plan 12.5)
WF_RARE = 0x02      # never sold: rare kill loot (CORONA, LODESTONE; 19.10.3.3)
WF_LOOT = 0x04      # never in a shop: wrecks only (ROOK, PALL, SCEPTRE)
WF_LARGE = 0x08     # the large hulls only (THISTLE)
# where the numbers are a FIRST pass with no plan figure behind them the row
# says so: CRESSET's and ARBALEST's value and mass, ARBALEST's cool and area


def _w(name, label, form, size, mass, value, rec, rack=0, racks=0, flags=0, tier=0, rnd=0, pstep=1):
    """A WEAPONS row: its engine record (rrsim.W), its RACK (rounds a fight:
    the record's `ammo`), its RESERVE in racks (plan 10.3: a full load is
    1 + racks fights), what the shops and the hold need, and its POWER
    STEP (12.7.5.1, RR_SIMVER 81: a POWER grade adds at least `pstep` x g
    damage - FLINT's 1 on its 2 is +50% a grade, and every bought weapon's
    step is set to keep it on that curve; rd_pstep in the guest)."""
    rec = dict(rec, ammo=rack)
    assert 1 <= pstep <= 255
    return dict(name=name, label=label, form=form, size=size, mass=mass, value=value, rec=rec,
                rack=rack, racks=racks, flags=flags, tier=tier, rnd=rnd, pstep=pstep)


_B, _G, _O, _M = S.WK_BEAM, S.WK_BEAM, S.WK_BOLT, S.WK_MSL
_TURN = S.MSL_TURN << 4
# THE PRICES (RR_SIMVER 81, docs/plans/completed/REGULUS-WEAPON-PRICES-PLAN.md section
# 9, the owner's 2026-12-16: "slightly higher than the proposals, though still
# lower than today's. Flint can be 400"): a weapon's `value` is FLINT's 400 x
# its kill speed over FLINT's (the PERSON, G0 / G3 / G5 at tiers 1 / 4 / 7),
# less a round gun's running cost; a missile's round about what a kill loots
# back (gun rounds) or up to ~25% over it (missiles: the owner's burst
# premium). Until 81: FLINT 250, SAKER 500, VIGIL 1,400, LONGSHANKS 1,600,
# THRESHER 1,200, FOWLER 900 (rounds 3), WARDEN 1,300, SERPENTINE 1,500,
# STARLING 1,500 (rounds 40), ROOK 2,400 (200), PALL 1,800 (150), CRESSET
# 1,300, ARBALEST 1,500, SCEPTRE 2,800
WEAPONS = [
    None,                                                       # 0: none
    # FLINT - today's beam (WREN's): the class beams are FLINT + stock upgrades
    _w('FLINT', 'FLN', WT_BEAM, SZ_L, 2, 400, S.W(_B, 2, 14, 9, 20, area=14)),
    # SAKER - the MASTIFF's: THE FAST BOLT (RR_SIMVER 81, the owner's
    # "Saker/serpentine seem to be very close to the same weapon"): a quick
    # bolt (48 hu a tick, little lead to find) and a long reach, a fuse of
    # 24 (`area`: hu added to the target's radius; 16 until 81); 18 / 24 /
    # 20, speed 32, until then
    _w('SAKER', 'SKR', WT_BOLT, SZ_M, 4, 450, S.W(_O, 26, 24, 18, 40, 48, 150, 5, area=24), pstep=15),
    # LURCHER - today's missile; `area` its lock, LOCK_T; a class's rack is its own
    _w('LURCHER', 'LRC', WT_MSL, SZ_L, 3, 300,
       S.W(_M, 60, 36, 0, 32, 24, 200, _TURN | 3, area=S.LOCK_T), rack=3, racks=3, rnd=25),
    _w('VIGIL', 'VGL', WT_BEAM, SZ_M, 4, 600,
       S.W(_B, 3, 4, 3, 16, lead=10, area=10, split=0x2E, fx=FX_HEAT), flags=WF_GAUGE, tier=2,
       pstep=2),                # (RR_SIMVER 81: 2 a shot and heat 8 until then)
    _w('LONGSHANKS', 'LSH', WT_BEAM, SZ_M, 5, 650, S.W(_B, 18, 72, 30, 40, area=6, pierce=32), tier=1,
       pstep=9),
    _w('THRESHER', 'THR', WT_GUN, SZ_M, 6, 800,
       S.W(_G, 6, 18, 0, 20, area=20, pierce=32, split=0xE2, gun=True), rack=240, racks=3, tier=1, rnd=1,
       pstep=4),                # (RR_SIMVER 81, B3: 2 a round every 4 ticks until then -
                                # a rack's 240 emptied inside one fight; now about three
                                # kills of its tier a rack, POWER keeping it so)
    _w('FOWLER', 'FWL', WT_GUN, SZ_M, 5, 700,
       S.W(_G, 12, 30, 0, 8, lead=2, area=64, pierce=16, split=0xE2, fx=FX_BURST, gun=True),
       rack=120, racks=3, rnd=2, pstep=8),     # (RR_SIMVER 81, B3: 10 / 24, a rack of 40 at 3 CR)
    # WARDEN - the ATLAS's: self-aimed (the ARC, RR_SIMVER 28) - it fires
    # whenever the target is in the front hemisphere and in range (its
    # `area` 20 is unread: kept for a reader that would aim it)
    _w('WARDEN', 'WRD', WT_GUN, SZ_M, 7, 850,
       S.W(_G, 4, 18, 0, 18, lead=0, area=20, fx=FX_ARC, gun=True), rack=240, racks=4, tier=2, rnd=1,
       pstep=3),                # (RR_SIMVER 81, B3: 2 / 6 until then - the ATLAS "can
                                # hardly kill a single ship before needing to rearm")
    # SERPENTINE - THE HEAVY SHELL (RR_SIMVER 81): slow (24 hu a tick: the
    # lead is long), a heavy hit and the widest fuse (44 hu), shields first
    # (+4/-3), a short reach; 22 / 30 / 30, speed 28, fuse 16 until then
    _w('SERPENTINE', 'SRP', WT_BOLT, SZ_M, 5, 650,
       S.W(_O, 40, 48, 34, 32, 24, 140, 5, area=44, split=0x4D), pstep=26),
    # STARLING - a rack of 8 missiles is four salvos; its reserve two racks
    _w('STARLING', 'STL', WT_MSL, SZ_M, 4, 450,
       S.W(_M, 14, 54, 0, 24, 30, 120, 1 << 4 | 2, area=9, fx=FX_PAIR), rack=8, racks=2, tier=3, rnd=12),
    # ROOK and LODESTONE: life 254, not the plan's 255 - a missile's life is
    # even (it moves two ticks at a time: rrsim.emit asserts it)
    _w('ROOK', 'ROK', WT_MSL, SZ_H, 8, 700,
       S.W(_M, 120, 144, 0, 40, 14, 254, 3 << 4 | 3, area=36, pierce=128, split=0xC4),
       rack=2, racks=2, flags=WF_LOOT, tier=5, rnd=45),
    _w('PALL', 'PAL', WT_MSL, SZ_M, 4, 550,
       S.W(_M, 30, 72, 0, 32, 26, 200, _TURN | 3, area=S.LOCK_T, split=0x78, fx=FX_EMP),
       rack=2, racks=3, flags=WF_LOOT, tier=3, rnd=40),
    _w('CRESSET', 'CST', WT_BEAM, SZ_M, 4, 500,
       S.W(_B, 3, 6, 4, 8, lead=12, area=40, split=0x20, fx=FX_HEAT), flags=WF_GAUGE, tier=2,
       pstep=2),
    # ARBALEST - `lead` the full draw (64 ticks, 1.8 s), `pierce` its cap 128
    # (plan 12.5), `energy` a DRAWING tick's
    _w('ARBALEST', 'ARB', WT_BEAM, SZ_M, 4, 750,
       S.W(_B, 6, 18, 1, 32, lead=64, area=10, pierce=128, fx=FX_DRAW), flags=WF_GAUGE, tier=2,
       pstep=10),               # (B5, RR_SIMVER 81: POWER grows the loosed hit as FLINT's,
                                # RATE shortens the draw - weapon_rec)
    # CORONA - `energy` the least it fires on (120; 200 until RR_SIMVER 81,
    # B4); its damage energy / 4 plus `dmg` (rrsim.NOVA_SH; / 8 until 81),
    # which POWER grows
    # (RR_SIMVER 85, 19.10.3.3: RARE LOOT, the owner's 2026-12-18 - a value
    # at last, its resale: the rule, FLINT's 400 x its at-its-tier ratios'
    # mean 1.46 (1.52 / 1.56 / 1.29), rounded to 50; 0 until then)
    _w('CORONA', 'COR', WT_BEAM, SZ_M, 5, 600, S.W(_B, 0, 180, 120, 16, fx=FX_NOVA), flags=WF_RARE,
       pstep=14),
    _w('SCEPTRE', 'SCP', WT_BEAM, SZ_M, 4, 2500, S.W(_B, 3, 8, 10, 20, lead=255, fx=FX_ARC),
       flags=WF_LOOT, tier=5),
    # LODESTONE (RR_SIMVER 85, rare loot): 600 - the best missile (kill speed
    # 8.0 at tier 1 against LURCHER's 7.2), unflared, a round back each jump
    # (12.7.11.2): over PALL's 550, under ROOK's heavy 700; 0 until then
    _w('LODESTONE', 'LOD', WT_MSL, SZ_M, 4, 600,
       S.W(_M, 50, 48, 0, 40, 26, 254, _TURN | 3, area=S.LOCK_T, fx=FX_TRUE), rack=3, flags=WF_RARE),
    # THISTLE - flak, a UTILITY's numbers (no mount takes an AUTO): 1 to a
    # ship inside `area` x 16 hu (800, 400 m), a missile inside `range` x 128 (1,024 hu, 512 m)
    # killed on a draw under `lead`, cool 18, 6 energy (plan 9.2)
    _w('THISTLE', 'THS', WT_AUTO, SZ_L, 3, 800, S.W(S.WK_NONE, 1, 18, 6, 8, lead=208, area=50),
       flags=WF_LARGE),
]
W_N = len(WEAPONS)
(W_FLINT, W_SAKER, W_LURCHER, W_VIGIL, W_LONGSHANKS, W_THRESHER, W_FOWLER, W_WARDEN, W_SERPENTINE,
 W_STARLING, W_ROOK, W_PALL, W_CRESSET, W_ARBALEST, W_CORONA, W_SCEPTRE, W_LODESTONE,
 W_THISTLE) = range(1, W_N)
W_EMPTY = 0xFF          # a mount's id: nothing fitted (0 is the class's stock)

# THE UPGRADES (plan 4.1 as amended by 10.3, 11.2, 11.6, 12.3): a byte,
# (stat << 4) | grade 1..3; 0 none. They BELONG to the weapon or part they
# were bought onto, two stats each at most. A weapon's stats:
(UP_RATE, UP_POWER, UP_SHIELDB, UP_HULLB, UP_EFFIC, UP_MAGAZINE, UP_PIERCE, UP_RANGE,
 UP_VELOCITY, UP_SEEKER, UP_FOCUS, UP_COOLANT) = range(1, 13)
UP_NAMES = (None, 'RATE', 'POWER', 'SHIELDBRK', 'HULLBRK', 'EFFICIENCY', 'MAGAZINE', 'PIERCING',
            'RANGE', 'VELOCITY', 'SEEKER', 'FOCUS', 'COOLANT')
UP_LABEL = (None, 'RT', 'PW', 'SB', 'HB', 'EF', 'MG', 'PC', 'RG', 'VL', 'SK', 'FC', 'CL')
# ...and a part's (the SHIELD part's two, the PLANT part's two: 11.2)
UPS_CAPACITY, UPS_REGULATOR = 1, 2
UPP_OUTPUT, UPP_STORE = 1, 2
UPS_NAMES = (None, 'CAPACITY', 'REGULATOR')
UPP_NAMES = (None, 'OUTPUT', 'STORE')
# ...and the DRIVE part's (the owner, 2026-12-13: "we're missing a critical
# upgrade - TURN RATE"; REGULUS-SPEC 12.7.5.2): TURN turn_rate x (DEN + g) /
# DEN, SPEED speed_max x (DEN + g) / DEN (26.15: +20/40/60% and +10/20/30%;
# TURN +10/20/30% again since RR_SIMVER 75, 26.16's 2026-12-14 note)
# - each at least + g (the minimum step), before the load.
# Kept in the ship record's last byte (RRSH_DRVUP 39, spare until then): the
# TURN grade the low nibble, the SPEED grade the high, a nibble past 3 none
UPD_TURN, UPD_SPEED = 1, 2
UPD_NAMES = (None, 'TURN', 'SPEED')
DRV_TURN_DEN, DRV_SPEED_DEN = 50, 50   # (FIVE GRADES, 12.7.5.3, 2026-12-14: x (50 + 3g) /
                        # 50 - grade 5 is the old grade 3's +30%; until then
                        # 10, 10 and x (10 + g) / 10 over three grades)
DRV_STEP = 3            # (12.7.5.3) a DRIVE grade's numerator step: den + DRV_STEP x g
                        # (COMBAT BALANCE PASS 1, RR_SIMVER 73,
                        # REGULUS-SPEC 26.15: TURN +20/40/60%, was +10/20/30%;
                        # SPEED +10/20/30%, was +5/10/15% - measured, the old
                        # grades moved no fight: "upgrades need to help")
                        # (RR_SIMVER 75, 26.16's 2026-12-14 note: TURN back
                        # to +10/20/30% beside the player's faster pitch -
                        # a KITE's grade-3 pitch 1.25 x 1.3 = 1.625 x stock,
                        # 1.6 before pass 2. STN's DRIVE pane drops its 255
                        # clamp on TURN: emit_dtab asserts no class needs it)
UPS_CAP_STEP = 24       # (12.7.5.3, FIVE GRADES: + 24g, grade 5 the old grade 3's + 120;
                        # 40 over three grades until 2026-12-14) the SHIELD part's CAPACITY: shield_max + this a grade (RD_CAPSTEP;
                        # 26.15: was 25 - grade 3 moved no fight)
UP_GRADE_MAX = 5        # (12.7.5.3, the owner 2026-12-14: FIVE GRADES) the grade
                        # nibble's top; each stat's own cap below
# (12.7.5.3) a stat's CAP: the five that matter - RATE, POWER, the SHIELD's
# CAPACITY, the DRIVE's TURN and SPEED - to grade 5 (grade 5 the old grade
# 3's effect, the steps between finer); every other stat keeps its three
# grades as built (FOCUS 2: 11.6)
UP_CAP = {UP_RATE: 5, UP_POWER: 5, UP_SHIELDB: 3, UP_HULLB: 3, UP_EFFIC: 3, UP_MAGAZINE: 3,
          UP_PIERCE: 3, UP_RANGE: 3, UP_VELOCITY: 3, UP_SEEKER: 3, UP_FOCUS: 2, UP_COOLANT: 3}
UPS_CAP = {UPS_CAPACITY: 5, UPS_REGULATOR: 3}
UPP_CAP = {UPP_OUTPUT: 3, UPP_STORE: 3}
UPD_CAP = {UPD_TURN: 5, UPD_SPEED: 5}
UP_DEN5 = 40            # (12.7.5.3) RATE cool x (40 - 3g) / 40, POWER dmg x (40 + 3g) / 40
UP_STEP5 = 3
# (12.7.5.3, docs/plans/completed/REGULUS-CREDITS-PLAN.md) THE PRICE LADDER: grade g costs
# UP_PRICE[g - 1] at the station's level (19.18.11); until 2026-12-14
# UP_VALUE x (2g - 1) = 200 / 600 / 1000, then 100 / 150 / 200 / 300 / 450
# until round 4 (x1.5 the same day, jump fuel at 400 beside it: the owner's
# "doesn't do absolutely everything")
UP_PRICE = (150, 225, 300, 450, 675)
# an upgrade's WORTH (an instance's value, a fit's fee, a take's rank): the
# ladder's summed price to its grade (it was UP_VALUE x g^2 = the summed
# 200 / 600 / 1000 exactly; on five grades g^2 would not be)
UP_WORTH = tuple(sum(UP_PRICE[:g]) for g in range(UP_GRADE_MAX + 1))
UP_VALUE = UP_PRICE[0]  # (the emitted STN_NUPG: grade 1's price, the old name)


def up(stat, grade):
    assert 1 <= grade <= UP_GRADE_MAX and 0 < stat < 16
    return stat << 4 | grade


def up_fits(wid, stat):
    """Whether a weapon takes an upgrade stat (plan 4.1's `fits`) - and,
    the owner's rule of 2026-12-12 (no grade may round to nothing,
    REGULUS-SPEC 12.7.5.1), only where all three grades have room to
    change it: EFFICIENCY on 3 energy a shot or more (ARBALEST's 1 is
    refused), RATE (12.7.5.3, its five grades) on a cool of 6 or more
    (VIGIL's and THRESHER's 4 are refused: grades 4 and 5 would round to
    nothing), MAGAZINE on a weapon with a RESERVE (LODESTONE has none), a
    BREAKER on a nibble of 4 or less (minstep_problems proves the rest);
    and never a stat the weapon's rule does not READ: FOCUS on an ARC, a
    BURST or the NOVA (they hit by arc, cone and range, never by the
    beam's area). (POWER on CORONA since RR_SIMVER 81, B4: its NOVA is its
    energy / 4 plus its `dmg`, which POWER grows.)"""
    r = WEAPONS[wid]
    f, fx = r['form'], (r['rec']['kind'] & S.WK_FXMASK) >> S.WK_FXSH
    # (the owner's decisions on the arms audit, 2026-12-18, REGULUS-SPEC
    # 12.7.5.5) RATE refused on a MISSILE - a launch holds the mount
    # MSL_COOL (RR_SIMVER 76), so no grade moved a LURCHER, STARLING, PALL
    # or LODESTONE, and ROOK's grade 5 equalled its 4 - and PIERCING on a
    # DRAW (ARBALEST: its loosed pierce is min(pierce, draw x 2), and a full
    # draw's 128 is already its own cap)
    return {UP_RATE: f not in (WT_AUTO, WT_MSL) and r['rec']['cool'] > UP_CAP[UP_RATE],
            UP_POWER: f != WT_AUTO,
            UP_SHIELDB: f != WT_AUTO and wid != W_PALL and _sn(r['rec']['split'] >> 4) <= NIB_TOP - 3,
            UP_HULLB: f != WT_AUTO and wid != W_PALL and _sn(r['rec']['split'] & 15) <= NIB_TOP - 3,
            UP_EFFIC: r['rec']['energy'] >= 3 and f != WT_AUTO,
            UP_MAGAZINE: r['rack'] > 0 and r['racks'] > 0,
            UP_PIERCE: f != WT_AUTO and not (f == WT_BEAM and fx == FX_DRAW), UP_RANGE: f != WT_AUTO,
            UP_VELOCITY: f in (WT_BOLT, WT_MSL), UP_SEEKER: f == WT_MSL,
            UP_FOCUS: f in (WT_BEAM, WT_GUN, WT_BOLT) and not (f != WT_BOLT and fx in (FX_ARC, FX_BURST, FX_NOVA)),
            UP_COOLANT: f == WT_BEAM and fx == FX_HEAT}[stat]


NIB_TOP = 7             # a split nibble's top (signed -8..7)
DRV_QUICKER = True      # (12.7.5.5) a DRIVE part keeps the quicker spool - False only in a red arm
RANGE_LIFE = True       # (12.7.5.5, RR_SIMVER 84) RANGE on a bolt its life too - False only in a red arm
MINSTEP = True          # the owner's MINIMUM STEP (2026-12-12; REGULUS-SPEC
                        # 12.7.5.1) - False only in selfcheck's red arm


def _sn(v):
    """A split nibble, signed."""
    return v - 16 if v > 7 else v


def _nib(v, g):
    """A BREAKER grade on a split nibble: + 2g - and, the minimum step, at
    most 4 + g, so the top (7) is reached at grade 3 and never before."""
    n = _sn(v) + 2 * g
    if MINSTEP:
        n = min(n, NIB_TOP - 3 + g)
    return max(-8, min(NIB_TOP, n)) & 15


def up_more(v, num, g, top, den=8):
    """A grade that RAISES a stat: v x num / den (a floor; 8, or UP_DEN5 for
    a five-grade stat) - and, the owner's MINIMUM STEP (2026-12-12: "we
    should never end up with 'rounds down to doing nothing'"), at least
    v + g - then at most `top`."""
    n = v * num // den
    if MINSTEP:
        n = max(n, v + g)
    return min(top, n)


def up_den(v, den, g, top):
    """A DRIVE grade (12.7.5.2, 12.7.5.3): v x (den + DRV_STEP x g) / den (a
    floor), at least v + g (the minimum step), at most `top`."""
    n = v * (den + DRV_STEP * g) // den
    if MINSTEP:
        n = max(n, v + g)
    return min(top, n)


def drv_ups(b):
    """The ship record's DRIVE byte (RRSH_DRVUP) as the two upgrade bytes
    the slots read ((UPD_TURN << 4) | g, (UPD_SPEED << 4) | g; 0 none) - the
    file is hostile: a nibble past its cap (5) is no grade."""
    t, s = b & 15, b >> 4 & 15
    return ((UPD_TURN << 4 | t) if 1 <= t <= UPD_CAP[UPD_TURN] else 0,
            (UPD_SPEED << 4 | s) if 1 <= s <= UPD_CAP[UPD_SPEED] else 0)


def drv_byte(ups):
    """drv_ups' inverse: two upgrade bytes (either order) -> the record's
    DRIVE byte."""
    b = 0
    for u in ups:
        if u and 1 <= u & 15 <= UPD_CAP.get(u >> 4, 0):
            if u >> 4 == UPD_TURN:
                b = b & 0xF0 | u & 15
            elif u >> 4 == UPD_SPEED:
                b = b & 0x0F | (u & 15) << 4
    return b


def up_less(v, num, den, g, bottom):
    """A grade that LOWERS a stat: v x num / den (a floor) - and the
    minimum step, at most v - g - then at least `bottom`."""
    n = v * num // den
    if MINSTEP:
        n = min(n, v - g)
    return max(bottom, n)


def weapon_rec(wid, ups=(0, 0), over=None, rack=None):
    """A mount's engine record: the WEAPONS row, an enemy row's tuning
    (`over`, field: value), the RACK (a class's stock fit names its own,
    plan 10.3), then the two UPGRADE bytes in order (plan 4.1's rules,
    integers, floors) - before the class's damage bonus and the caps
    (derive_fields). -> a dict rrsim.set_stat takes as a mount."""
    r = WEAPONS[wid]
    w = dict(r['rec'])
    w.update(over or {})
    if rack is not None:
        w['ammo'] = rack
    for u in ups:
        if not u:
            continue
        st, g = u >> 4, u & 15
        assert up_fits(wid, st) and 1 <= g <= UP_CAP[st], (wid, u)
        k = w['kind'] & S.WK_MASK
        if st == UP_RATE:               # (12.7.5.3: five grades, grade 5 the old 3's 5/8)
            w['cool'] = up_less(w['cool'], UP_DEN5 - UP_STEP5 * g, UP_DEN5, g, 1)
            if (w['kind'] & S.WK_FXMASK) >> S.WK_FXSH == FX_DRAW and k == S.WK_BEAM:
                # (B5, RR_SIMVER 81) a DRAW's cycle is its draw: RATE
                # shortens the full draw (`lead`) by the same rule
                w['lead'] = up_less(w['lead'], UP_DEN5 - UP_STEP5 * g, UP_DEN5, g, 1)
        elif st == UP_POWER:            # (...and its 11/8; at least + pstep x g, RR_SIMVER 81)
            w['dmg'] = up_more(w['dmg'], UP_DEN5 + UP_STEP5 * g, g * r['pstep'], 255, UP_DEN5)
        elif st == UP_SHIELDB:
            w['split'] = _nib(w['split'] >> 4, g) << 4 | (w['split'] & 15)
        elif st == UP_HULLB:
            w['split'] = (w['split'] & 0xF0) | _nib(w['split'] & 15, g)
        elif st == UP_EFFIC:
            w['energy'] = up_less(w['energy'], 8 - 2 * g, 8, g, 0)
        elif st == UP_PIERCE:
            w['pierce'] = min(255, w['pierce'] + 32 * g)
        elif st == UP_RANGE:
            w['range'] = up_more(w['range'], 8 + g, g, 255)
            if k == S.WK_BOLT and RANGE_LIFE:
                # (12.7.5.5, RR_SIMVER 84: the owner's decision on the arms
                # audit) a player BOLT reads no `range` - it flies `life`
                # ticks at most (rrsim.spawn_bolt) - so RANGE lengthens its
                # flight: life by the same rule
                w['life'] = up_more(w['life'], 8 + g, g, 255)
        elif st == UP_VELOCITY:
            w['speed'] = up_more(w['speed'], 8 + g, g, 64 if k == S.WK_BOLT else 127)
        elif st == UP_SEEKER:
            w['area'] = up_less(w['area'], 4 - g, 4, g, 3)
            if g == 3 and w['lead'] & 15 > 1:
                w['lead'] -= 1
        elif st == UP_FOCUS:
            w['area'] = min(255, w['area'] + (8 if k == S.WK_BOLT else 4) * g)
        elif st == UP_COOLANT:
            w['lead'] = max(1, w['lead'] - g)
        # (MAGAZINE moves the RESERVE, never the record: reserve())
    return w


def reserve(wid, ups=(0, 0), rack=None):
    """A fitted weapon's RESERVE (plan 10.3): its rack x (its racks + the
    MAGAZINE grade) rounds; 0 for a weapon on energy (and LODESTONE's,
    whose rule is a round back a jump)."""
    r = WEAPONS[wid]
    n = r['rack'] if rack is None else rack
    g = sum(u & 15 for u in ups if u >> 4 == UP_MAGAZINE)
    return n * (r['racks'] + g) if r['racks'] else 0


# THE UTILITIES (REGULUS-SPEC 12.7.6; plan 11.1, the owner's seventeen). A
# utility is a part in a UTILITY SLOT and an item in the hold; it has no
# upgrades (its grades are separate items, plan 8.1). Its MODE, and its TICK
# KIND - the nibble of the block's `putil` that FLT keys a rule on (wave
# A3u; 0: none, a derive or an out-of-tick term). The tick and key kinds
# are FLT's (A3u, REGULUS-SPEC 12.7.12), the derive terms rrderive.inc's,
# the out-of-tick terms util_terms' (each says who reads it).
UM_PASSIVE, UM_AUTO, UM_ACTIVE, UM_TOGGLE, UM_HELD = range(5)
UM_NAMES = ('PASSIVE', 'AUTO', 'ACTIVE', 'TOGGLE', 'HELD')
(UT_NONE, UT_MANTLE, UT_PORTCULLIS, UT_COURSER, UT_FETCH, UT_THISTLE, UT_TUSK, UT_GOVERNOR,
 UT_REPRIEVE) = range(9)
UF_LARGE = 0x01         # the large hulls only (THISTLE: PILGRIM and ATLAS)
UF_LATER = 0x02         # not sold until its phase lands (none now: GLEANER's,
                        # salvage, landed at RR_SIMVER 39; MASTHEAD's, the
                        # galaxy map's scan reach (REGULUS-SPEC 21.11), was
                        # lifted 2026-12-11, the owner's - its sensor was
                        # read all along and fifteen talk lines reward it)
UF_ONCE = 0x04          # spent by its use (REPRIEVE: its slot goes EMPTY)
UF_LOOT = 0x08          # never in a shop
UF_FENCE = 0x10         # (28.11.9, C1) ...but with LOOT: in a SCALLYWAGS station's
                        # shop (the PRIESTHOLE, at PRH_VALUE 900)


def _u(name, label, mode, tick, size, mass, value, flags=0, tier=0, weapon=0, **terms):
    return dict(name=name, label=label, mode=mode, tick=tick, size=size, mass=mass, value=value,
                flags=flags, tier=tier, weapon=weapon, terms=terms)


UTILITIES = [
    None,                                                       # 0: none
    _u('MANTLE', 'MNT', UM_ACTIVE, UT_MANTLE, SZ_M, 3, 900, shield=40, energy=160, cool=546),
    _u('PORTCULLIS', 'PRT', UM_TOGGLE, UT_PORTCULLIS, SZ_M, 6, 1600, tier=2, reach=8000, drain=2),
    _u('GLEANER', 'GLN', UM_PASSIVE, UT_NONE, SZ_M, 5, 700, salvage=64),
    _u('PANNIER', 'PNR', UM_PASSIVE, UT_NONE, SZ_M, 3, 600, cells=2),
    _u('PRIESTHOLE', 'PRH', UM_PASSIVE, UT_NONE, SZ_L, 1, 900, flags=UF_LOOT | UF_FENCE),
    _u('WARHORN', 'WHN', UM_PASSIVE, UT_NONE, SZ_L, 2, 500, odds=(5, 4)),
    _u('HUSH', 'HSH', UM_PASSIVE, UT_NONE, SZ_L, 2, 800, odds=(3, 4)),
    _u('HAUBERK', 'HBK', UM_PASSIVE, UT_NONE, SZ_M, 8, 900, hull=40),
    _u('GOVERNOR', 'GOV', UM_PASSIVE, UT_GOVERNOR, SZ_M, 3, 1200, flags=UF_LOOT),
    _u('COURSER', 'CRS', UM_HELD, UT_COURSER, SZ_L, 3, 900, speed=(3, 2), energy=3),
    _u('FETCH', 'FTC', UM_AUTO, UT_FETCH, SZ_L, 2, 1000, decoy=255, life=2),
    _u('QUIVER', 'QVR', UM_PASSIVE, UT_NONE, SZ_L, 2, 400, flares=4),
    _u('THISTLE', 'THS', UM_AUTO, UT_THISTLE, SZ_L, 3, 800, flags=UF_LARGE, weapon=W_THISTLE),
    _u('TUSK', 'TSK', UM_PASSIVE, UT_TUSK, SZ_M, 8, 1100, flags=UF_LOOT, ram=30),
    _u('SQUIRE', 'SQR', UM_PASSIVE, UT_NONE, SZ_M, 2, 1100, area=12),
    _u('REPRIEVE', 'RPV', UM_AUTO, UT_REPRIEVE, SZ_M, 3, 2000, flags=UF_ONCE | UF_LOOT),
    _u('MASTHEAD', 'MST', UM_PASSIVE, UT_NONE, SZ_L, 1, 700, tier=1, sensor=1),
]
U_N = len(UTILITIES)
(U_MANTLE, U_PORTCULLIS, U_GLEANER, U_PANNIER, U_PRIESTHOLE, U_WARHORN, U_HUSH, U_HAUBERK,
 U_GOVERNOR, U_COURSER, U_FETCH, U_QUIVER, U_THISTLE, U_TUSK, U_SQUIRE, U_REPRIEVE,
 U_MASTHEAD) = range(1, U_N)
U_EMPTY = 0xFF          # a utility slot's id: nothing fitted (0 the class's stock)
SWAP_PCT, SWAP_MIN = 10, 25     # a fit or swap at a station: 10% of the value, 25 CR at least (12.3)


def _fit(wid, ups=(), rack=None):
    """A class's stock MOUNT: a weapon, its stock upgrades, its rack."""
    return (wid, tuple(ups) + (0,) * (2 - len(ups)), rack)


def fit_rec(f):
    """A stock mount's engine record (WK_NONE for an empty one)."""
    if f is None or f[0] == 0:
        return S.W(S.WK_NONE, 0, 0, 0, 0)
    return weapon_rec(f[0], f[1], rack=f[2])


MDL_UNWIRED = 0xFF      # (no class flies it since RR_SIMVER 26: kept as the
                        # byte a reader takes for "no model")
# THE HULLS (RR_SIMVER 26, RR_ABI 58; REGULUS-SPEC 11.6.1): WREN, PILGRIM,
# ATLAS, LANTERN and MAGPIE fly their own hulls, PROPS ids 30-34
# (rrmodel.PROP_IDS: apps/regulus/models/ships/) - drawn on SETUP from R3D's
# guest slot and never in the cockpit (a player's hull is not drawn in its
# own view, REGULUS-SPEC 19.1). KITE, CORSAIR and MASTIFF keep R3D's own
# raider, fighter and gunship. (Until RR_SIMVER 26 the five showed a
# placeholder of R3D's own, Wave H2.)
MDL_HULL = {'WREN': 30, 'PILGRIM': 31, 'ATLAS': 32, 'LANTERN': 33, 'MAGPIE': 34}
MDL_PLACEHOLDER = MDL_HULL      # (the old name)
# LANTERN and MAGPIE (the owner, 2026-12-07: "no reason not to have all we
# plan to in"): finished hulls (models/ships/lantern.rrm, magpie.rrm, the
# art pass of 9a7917691), their holds the art's proved masks (2 x 2, 4 x 3)
# - wired as models since RR_SIMVER 26 (MDL_HULL above)
SENSOR_STD = 0          # `sensor`: the LANES the galaxy map's scan reaches
                        # past the first (REGULUS-SPEC 21.11, rrgal.scan_reach):
                        # the LANTERN 1, MASTHEAD +1 - the scout 2 lanes, the
                        # scout with a MASTHEAD 3 (until 21.11 the LANTERN's
                        # was 2, meaning a planned "two lanes out")
SLIP_STD = 0            # `slip` (RR_SIMVER 57, REGULUS-SPEC 17.8.3): 1, the
                        # class's drive JUMPS THROUGH AN INTERDICTION - the
                        # PILGRIM, the cargo RUNNER, alone: it spools the
                        # long escape spool (a hit restarts it) where any
                        # other hull is refused DRIVE INTERDICTED. NAV reads
                        # it as the odds byte's ODDS_SLIP (rrnav.fuel_set)
SALVAGE_STD = 0         # `salvage`: /256 added to a salvage's yield (MAGPIE
                        # +50%): a field's load and a wreck's SCRAP (12.10.9,
                        # 12.10.10), not a belt's ROCK

# THE TURN RETUNED BY CLASS (RR_SIMVER 80, REGULUS-SPEC 26.16.2; the owner,
# 2026-12-14: "Kite and all the fast/semi-fast turning ships are still much
# too fast ... Atlas feels about right ... Gunship is probably ok too"): the
# pitch stays x1.25 the yaw on every class (PITCH_MASK 3), and each class's
# turn_rate falls so that its PITCH is about x1.15 its pre-74 pitch (= its
# yaw then): x0.92 for WREN, CORSAIR, PILGRIM, MAGPIE (140, 171, 128, 150
# before); the two super-tuners, KITE and LANTERN (turn_k 3), x0.80 - their
# pitch x1.0 the old (160, 144 before); the heavies MASTIFF and ATLAS
# (turn_k 5) unchanged, x1.25
CLASSES = [
    dict(name='WREN', role='STARTER', model=MDL_HULL['WREN'],
         speed_max=2700, rev_max=700, accel=36, turn_k=4, turn_rate=129,
         shield_max=110, shield_delay=120, hull_max=150, armour=26, plant=4,
         energy_max=320, hit_radius=20, bump=75,
         fit=[_fit(W_FLINT), _fit(W_LURCHER, rack=2)], mounts=(SZ_M, SZ_L), uslots=1, util=[0, 0],
         dmg_bonus=0, flares=4, drive=130, mass=40, mask=0x00000707, unlock=0),
    dict(name='KITE', role='LIGHT', model=S.SHIPS['raider']['model'],
         speed_max=4200, rev_max=1000, accel=72, turn_k=3, turn_rate=128,
         shield_max=80, shield_delay=80, hull_max=80, armour=13, plant=6,
         energy_max=360, hit_radius=16, bump=70,
         fit=[_fit(W_FLINT, [up(UP_RATE, 1)]), _fit(W_LURCHER, rack=2)], mounts=(SZ_L, SZ_L), uslots=1,
         util=[U_COURSER, 0], dmg_bonus=0, flares=6, drive=55, mass=25, mask=0x00000103, unlock=250),
    dict(name='CORSAIR', role='FIGHTER', model=S.SHIPS['fighter']['model'],
         speed_max=3100, rev_max=800, accel=48, turn_k=4, turn_rate=157,
         shield_max=150, shield_delay=110, hull_max=120, armour=26, plant=5,
         energy_max=400, hit_radius=20, bump=75,
         fit=[_fit(W_FLINT, [up(UP_RATE, 1), up(UP_RANGE, 1)]), _fit(W_LURCHER, rack=3)],
         mounts=(SZ_M, SZ_M), uslots=1, util=[0, 0], dmg_bonus=0, flares=4,
         drive=109, mass=45, mask=0x00000303, unlock=350),
    # (RR_SIMVER 81, REGULUS-SPEC 26.16.3; the owner, 2026-12-16: "I can't
    # get it on target enough to actually get rounds off") the MASTIFF turns
    # as a medium hull, turn_k 4 / 136 (34.6 degrees a second; turn_k 5 /
    # 171, 21.8, until then): the PERSON holds the target 6.7% -> ~15% of a
    # fight with its SAKER (the WREN 14%, the CORSAIR 22%). (RR_SIMVER 82,
    # 26.16.3's 2026-12-16 note, the owner: "possibly a bit too close to
    # wren/magpie ... maybe 75% of the way inbetween") turn_rate 136 -> 123:
    # 31.3 degrees a second, 75% of 81's gain kept
    dict(name='MASTIFF', role='GUNSHIP', model=S.SHIPS['gunship']['model'],
         speed_max=2000, rev_max=600, accel=24, turn_k=4, turn_rate=123,
         shield_max=220, shield_delay=130, hull_max=240, armour=90, plant=7,
         energy_max=600, hit_radius=30, bump=80,
         fit=[_fit(W_SAKER), _fit(W_LURCHER, rack=3)], mounts=(SZ_H, SZ_M), uslots=1, util=[0, 0],
         dmg_bonus=64, flares=5, drive=145, mass=90, mask=0x00000707, unlock=800),
    dict(name='PILGRIM', role='RUNNER', model=MDL_HULL['PILGRIM'],
         speed_max=2600, rev_max=700, accel=32, turn_k=4, turn_rate=118,
         shield_max=180, shield_delay=120, hull_max=180, armour=51, plant=6,
         energy_max=440, hit_radius=26, bump=85,
         fit=[_fit(W_FLINT), _fit(W_LURCHER, rack=2)], mounts=(SZ_M, SZ_L), uslots=2, large=1,
         util=[U_THISTLE, 0], dmg_bonus=0, flares=5, drive=109, mass=70, mask=0x001F3F1F, unlock=300,
         slip=1),
    dict(name='ATLAS', role='HAULER', model=MDL_HULL['ATLAS'],
         speed_max=1800, rev_max=500, accel=18, turn_k=5, turn_rate=128,
         shield_max=200, shield_delay=140, hull_max=300, armour=95, plant=6,   # (95: RR_SIMVER 84, the owner 2026-12-18: "the heaviest armour" true; 90 = the MASTIFF's until then)
         energy_max=360, hit_radius=34, bump=90,
         fit=[_fit(W_WARDEN), None], mounts=(SZ_M, SZ_H), uslots=2, large=1,
         util=[U_THISTLE, 0], dmg_bonus=0, flares=12, drive=145, mass=120, mask=0x7F7F7F7F, unlock=600),
    # THE SENSOR SCOUT: "an avoidance Kite" - fast, quick to turn and to
    # jump, the weakest guns there are, a small hold; its sensors (a lane's
    # danger before the jump, two lanes out on the map) are the map's later
    dict(name='LANTERN', role='SCOUT', model=MDL_HULL['LANTERN'],
         speed_max=3800, rev_max=900, accel=60, turn_k=3, turn_rate=115,
         shield_max=100, shield_delay=90, hull_max=90, armour=13, plant=5,
         energy_max=380, hit_radius=18, bump=72,
         fit=[_fit(W_FLINT), _fit(W_LURCHER, rack=2)], mounts=(SZ_L, SZ_L), uslots=2,
         util=[U_FETCH, U_COURSER], dmg_bonus=0, flares=8, drive=70, mass=30, mask=0x00000303,
         unlock=450, sensor=1),
    # THE SALVAGER: "Magpie salvages more" - a middling fighter, a medium
    # hold, the best salvage yield (when salvage is built)
    dict(name='MAGPIE', role='SALVAGER', model=MDL_HULL['MAGPIE'],
         speed_max=2900, rev_max=750, accel=40, turn_k=4, turn_rate=138,
         shield_max=140, shield_delay=120, hull_max=160, armour=38, plant=5,
         energy_max=420, hit_radius=24, bump=80,
         fit=[_fit(W_FLINT), _fit(W_LURCHER, rack=2)], mounts=(SZ_M, SZ_M), uslots=2,
         util=[U_GLEANER, 0], dmg_bonus=0, flares=4, drive=120, mass=60, mask=0x000F0F0F,
         unlock=350, salvage=128),
]
for _c in CLASSES:
    _c.setdefault('sensor', SENSOR_STD)
    _c.setdefault('salvage', SALVAGE_STD)
    _c.setdefault('slip', SLIP_STD)
    _c.setdefault('large', 0)
    _c['w'] = [fit_rec(f) for f in _c['fit']]       # the stock mounts' records
CLASS_NAMES = [c['name'] for c in CLASSES]
CLASS_N = len(CLASSES)          # 8 flyable (Wave H2: LANTERN and MAGPIE in)
FUTURE_CLASSES = []             # (ids 6 and 7 were reserved for those two)
ART_CLASSES = CLASS_N           # (rrshipart fits every class's hold)
CLASS_MAX = 16                  # META's `unlocked` is a WORD, a bit a class (eight
                                # player classes in Phase 4a, room to grow: the
                                # owner, 2026-12-07; H1)
WREN, KITE, CORSAIR, MASTIFF, PILGRIM, ATLAS, LANTERN, MAGPIE = range(8)
# THE TANKS AND FUEL (the weapons plan 12.2, the owner's design; built by
# the fuel wave F1, REGULUS-SPEC 13.3.2, 17.8.1, 18.20.1): TWO fuels in two
# tanks, no hold space, no mass ("weight is cargo only"). EVERY FUEL NUMBER
# IS IN THIS ONE TABLE - first passes, the owner's to tune (12.1): the
# station's prices and stocking odds (STN_NUM below) are read from it.
FUEL = dict(
    # (REGULUS-SPEC 27, the owner's decisions of 2026-12-11) JUMP FUEL IN
    # UNITS: a lane costs rrgal.cost_ab (1-3 units, a draw by depth - 27.3.1); the
    # tanks hold units - every tank the dearest lane (3) and one more
    # the tanks by class, in CLASSES' order (`jtank`, `stank`): WREN, KITE,
    # CORSAIR, MASTIFF, PILGRIM, ATLAS, LANTERN, MAGPIE. (15.10.4, the owner,
    # 2026-12-13: the tanks come DOWN so JUMP TANK's three levels "stock up
    # ahead of time" without holding most of a run - every tank still the
    # dearest lane (3) at the least; 4, 4, 5, 5, 7, 8, 6, 6 until then)
    jtank=(3, 3, 4, 4, 5, 6, 5, 5),
    stank=(40, 30, 40, 40, 60, 80, 60, 50),
    jcrown=1,           # the CROWNS upgrade (12.4): +1 jump fuel a level...
    jlevels=3,          # ...three levels at most (the owner, 2026-12-13)
    jrunmax=4,          # (15.10.4) a RUN's level at most: the store's three and
    #                     MOREL's kit (25.2) one past them - every reader fences here
    scrown=0,           # subspace capacity a CROWNS level (a candidate, 12.4: 0 now)
    jstart=0,           # (27.5) a run starts with the jump tank EMPTY...
    perk_jfuel=1,       # ...or this much with the perk RESERVE CAN (OP_JFUEL): a
    #                     slight boost, not a way to skip the home's fuel (the owner,
    #                     2026-12-13; 27.6.1)
    jlow=3,             # (27.5) RRFU_JLOW, the pips' '!': the tank under this
    # a SUBSPACE jump costs (run_su >> sub_sh) + sub_add units (run: the
    # line's length to its stop point, 17.8): ~16 across a system, 1-3 a hop
    sub_sh=11, sub_add=1,
    # CR a unit at a station (jump only where stocked). price_j SET by the
    # credits plan's round 4 (27.1.9, 27.10, 2026-12-14; the owner: "300-500
    # per fuel... its supposed to be the driving factor of the game"): 90
    # until then, a rounding error
    price_j=400, price_s=2,
    # (27.5, 27.6) WHO SELLS: a FUEL NODE's first station always (rrgal's
    # NF_JFUEL; the system record's byte 15 rrgal.JSTOCK2, 0 elsewhere), its
    # other stations under that byte; nothing elsewhere. HOW MUCH: jamt_lo
    # + the fifth draw's state bit 6 (1 or 2, at most jamt_hi), a refinery
    # jref more; at most jmax (a nibble). THE HOME (27.6.1, 2026-12-12): its
    # first station - the run's start - none, every OTHER station jhome.
    # NEVER RESTOCKED: what is SOLD is the run's (run_stns, 19.18.10)
    jamt_lo=1, jamt_hi=2,
    jref=0, jhome=2, jmax=15,
    jcache=2,           # (27.6) a guaranteed FUEL CACHE's take (its talk's give JFUEL)
    sstep=5,            # REFUEL's page: subspace fuel a Left / Right (jump: a unit)
    # OUT OF SUBSPACE FUEL (F2, REGULUS-SPEC 17.8.2; the weapons plan 12.2's
    # numbers, the owner's design of 2026-12-07): the ROLL when the tank runs
    # dry mid-jump, one draw of 256 - DRIFT under drift[min(n, 3)] (n the
    # system's STATIONs and GATEs: 0-1 sparse, 2 middling, 3+ dense) plus
    # drift_tier a danger tier (taken from DISTRESS), then the GAS CLOUD's
    # gas, the rest DISTRESS
    drift=(48, 48, 20, 8), drift_tier=4, gas=8,
    # the BEACON lit: a TANKER under tanker - tanker_tier x tier (192 at tier
    # 0 to 108 at 7), else a PIRATE
    tanker=192, tanker_tier=12,
    tanker_t=364,       # the tanker arrives after 10 s of ticks (36.41 a second)
    tanker_mdl=26,      # ...as the `freighter` prop (FACTION-SHIPS 7: the jerrycan's
    #                     hull would be this one id)
    tanker_x=3,         # REFUEL at the tanker: 3x the station's unit (6 CR)
    tanker_sell=50,     # ...and it takes cargo at HALF value (a station pays 75%)
    pfuel=10, pfuel_n=11,   # the pirate's fuel at its kill: 10 + (draw x 11) >> 8,
    #                     10 to 20 units
    pirate_row=(0, 3, 2, 2),    # the pirate at the beacon: an encounter row
    #                     (weight, faction SCALLYWAGS, slot 2 - the raider, profile 2)
)
JTANK = FUEL['jtank']
STANK = FUEL['stank']
for _k, _c in enumerate(CLASSES):    # (the class's own fields too: REFUEL's, 19.18)
    _c['jtank'], _c['stank'] = JTANK[_k], STANK[_k]
JTANK_CROWN = FUEL['jcrown']
JTANK_LEVELS = FUEL['jlevels']


JTANK_RUNMAX = FUEL['jrunmax']


def jtank_of(k, level=0):
    """Class k's JUMP tank in units at a run's CROWNS level (12.4, 15.10.4):
    the level fenced at JTANK_RUNMAX as the guest's RR_JTANK fences it."""
    return min(255, JTANK[k] + min(max(0, level), JTANK_RUNMAX) * JTANK_CROWN)


def stank_of(k, level=0):
    """Class k's SUBSPACE tank in units at a CROWNS level (0 today)."""
    return min(255, STANK[k] + level * FUEL['scrown'])


def sub_cost(run):
    """A subspace jump's fuel for a line of `run` su (17.8's stop point),
    at most 255."""
    return min(255, (run >> FUEL['sub_sh']) + FUEL['sub_add'])


JPIPS_MAX = max(jtank_of(k, JTANK_RUNMAX) for k in range(len(JTANK)))   # ATLAS's, MOREL's kit on III
assert FUEL['jref'] == 0, 'the guest\'s fu_stock and st_srec add no refinery bonus (27.5)'
assert FUEL['jcrown'] == 1, 'rrabi.inc\'s RR_JTANK adds the level itself (27.5: 1 a level)'
assert min(JTANK) >= 3, 'every tank holds the dearest lane (27.3.1: 3 units)'
assert JTANK_RUNMAX == JTANK_LEVELS + 1, 'MOREL\'s kit: one level past the store (15.10.4)'
assert JPIPS_MAX <= 12 and FUEL['jamt_lo'] + 1 <= FUEL['jamt_hi'] <= FUEL['jmax']
INTENT = [                      # the ship-select line (placeholder words, the SHIPS topic)
    'THE ONLY SHIP WORSE THAN THE OTHERS. WIN IN THIS AND YOU CAN WIN IN ANYTHING.',
    'DODGE AND RUN MORE THAN FIGHT. THE FASTEST HULL AND DRIVE THERE ARE.',
    'THE SHIP TO TAKE TO A FIGHT WHEN YOU DO NOT KNOW WHAT YOU ARE UP AGAINST.',
    'HEAVY GUNS, HEAVY ARMOUR, A SLOW TURN. IT HITS HARDER THAN ANYTHING.',
    'A MEDIUM HOLD THAT CAN STILL DOGFIGHT, IF NOT AS WELL AS A FIGHTER.',
    'A LARGE HOLD AND HEAVY ARMOUR. SLOW. IT DOES NOT WANT TO DOGFIGHT.',
    'SEES TROUBLE COMING AND IS GONE BEFORE IT ARRIVES. LIGHT WEAPONS ONLY.',
    'A MIDDLING FIGHTER WITH A MEDIUM HOLD THAT GETS MORE OUT OF A WRECK.',
]

# ---------------------------------------------------------------------------
# PARTS (REGULUS-SPEC 19.3): six part slots a ship; 0 the class's STOCK.
# A part is also an ITEM (ITF_PART) so it can sit in the hold. Proposed.
# ---------------------------------------------------------------------------

PS_GUN, PS_ALT, PS_PLANT, PS_DRIVE, PS_ARMOUR, PS_SHIELD = range(6)
PART_SLOTS = 6
PS_NAMES = ('GUN', 'ALT', 'PLANT', 'DRIVE', 'ARMOUR', 'SHIELD')
# RR_ABI 53: the GUN and ALT slots hold a WEAPON id (WEAPONS; 0 the class's
# stock fit, W_EMPTY none) - the PULSE LS and HV BOLT parts are gone; the
# other four hold a PART id (0 stock). The two UTILITY slots are the ship
# record's own (RRSH_UTIL), not part slots.
PARTS = [
    None,                                                   # 0: stock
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
ITF_CONTRA = 0x04       # (28.11.2, C1) CONTRABAND: banned by at least one faction -
                        # its `part` byte the BAN MASK (bit f: faction f bans it)
ITF_PART = 0x08         # a ship PART (its `part` id)
ITF_WEAPON = 0x10       # a WEAPON, bare (its `part` byte the WEAPONS id; RR_ABI 53)
ITF_UTIL = 0x20         # a UTILITY (its `part` byte the UTILITIES id)
ITF_GOODS = 0x40        # (19.18.16) a TRADE GOOD: what a market trades by the
                        # unit, a talk's `takecargo` takes and `ifcargo` asks
                        # about - a FLAG, not an id range (EFFECTS and CRATE
                        # are not goods; the five goods more sit past the
                        # utilities)
ITEM_SIZE = 20
GLYPH_PART = 9          # the part's icon (rricons.ORDER's 'part'); a weapon's
                        # is its FORM's, a utility's its own or the generic
                        # one (19.18.13: the station's detail panel draws them)
assert IC.ICON['part'] == GLYPH_PART and IC.ORDER[1:9] == ['scrap', 'ore', 'food', 'medicine', 'machines',
                                                           'luxuries', 'effects', 'crate']
UTIL_ICON = {'MANTLE': 'mantle', 'HAUBERK': 'shield', 'QUIVER': 'flare', 'SQUIRE': 'aim', 'PANNIER': 'hold',
             'THISTLE': 'flak'}     # (NEW RUN's perks' own pictures: rrnrart.ICONS)
# AN UPGRADED INSTANCE (plan 12.3; REGULUS-SPEC 12.7.5): a weapon or part
# taken off WITH its upgrades sits in the hold as item 240 + n, n an entry
# of the RUN block's ARMOURY (run_armoury: 8 x (db id, db db upgrades, dw
# ROUNDS: RR_ABI 88, the weapon's rack and reserve carried with it, 19.18.11));
# the entry's id is a WEAPONS id, or 128 + a PARTS id. A bare one is its
# ITEMS row. Wave A4 writes them; the fence admits none before it
I_ARMOURY, ARMOURY_N = 240, 8
ARM_PART = 0x80
ARM_SIZE = 5            # an entry's bytes: id, two upgrades, a word of rounds
ARM_EMPTY = (0, 0, 0, 0)

ITEMS = [
    None,                                                                       # 0 empty
    dict(name='SCRAP', label='SCR', mass=1, stack=10, flags=ITF_GOODS, glyph=1, value=8),
    dict(name='ORE', label='ORE', mass=2, stack=10, flags=ITF_GOODS, glyph=2, value=30),
    dict(name='FOOD', label='FOD', mass=1, stack=10, flags=ITF_GOODS, glyph=3, value=25),
    dict(name='MEDICINE', label='MED', mass=1, stack=10, flags=ITF_GOODS, glyph=4, value=120),
    dict(name='MACHINES', label='MCH', mass=3, stack=5, flags=ITF_GOODS, glyph=5, value=90),
    dict(name='LUXURIES', label='LUX', mass=1, stack=5, flags=ITF_GOODS, glyph=6, value=200),
    dict(name='EFFECTS', label='EFX', mass=1, stack=1, flags=ITF_KEEP, glyph=7, value=0),
    dict(name='CRATE', label='MSN', mass=2, stack=1, flags=ITF_MISSION, glyph=8, value=0),
    # (RR_ABI 96, REGULUS-SPEC 12.10.10) a BELT MINED: raw rock, ORE's icon
    # (no spare one), heavy and cheap - under SCRAP's value: ORE is the
    # refined good a market stocks, ROCK what a belt gives anyone who stops
    dict(name='ROCK', label='RCK', mass=2, stack=10, flags=ITF_GOODS, glyph=2, value=5),
] + [dict(name=p['name'], label=lbl, mass=p['mass'], stack=1, flags=ITF_PART, glyph=GLYPH_PART,
          value=p['value'], part=i)
     for i, (p, lbl) in enumerate(zip(PARTS, (None, 'PL2', 'DRV', 'PLT', 'SH2'))) if p
     ] + [dict(name=r['name'], label=r['label'], mass=r['mass'], stack=1, flags=ITF_WEAPON,
               glyph=IC.ICON_WFORM + r['form'], value=r['value'], part=i)
          for i, r in enumerate(WEAPONS) if r and r['form'] != WT_AUTO
          ] + [dict(name=u['name'], label=u['label'], mass=u['mass'], stack=1, flags=ITF_UTIL,
                    glyph=IC.ICON[UTIL_ICON.get(u['name'], 'util')], value=u['value'], part=i)
               for i, u in enumerate(UTILITIES) if u
               ] + [
    # (REGULUS-SPEC 19.18.16, 2026-12-09) THE FIVE GOODS MORE, appended past
    # the utilities so that no id moves: each made somewhere and wanted
    # somewhere else (STN_GOODS2: a station's kind and faction). BOOTLEG is a
    # good with price rules and nothing more (until 28.11: contraband, below)
    dict(name='ICE', label='ICE', mass=2, stack=10, flags=ITF_GOODS, glyph=IC.ICON['ice'], value=15),
    dict(name='ALLOYS', label='ALY', mass=2, stack=10, flags=ITF_GOODS, glyph=IC.ICON['alloys'], value=60),
    dict(name='CIRCUITS', label='CIR', mass=1, stack=5, flags=ITF_GOODS, glyph=IC.ICON['circuits'], value=150),
    dict(name='MUNITIONS', label='MUN', mass=2, stack=5, flags=ITF_GOODS, glyph=IC.ICON['munitions'],
         value=170),
    # (REGULUS-SPEC 28.11.2, C1) CONTRABAND: BOOTLEG made contraband and
    # three APPENDED past it (53-55, so no id moves) - ITF_CONTRA, the BAN
    # MASK in the `part` byte (_BAN, bit f a faction f that bans it: rrfac's
    # MER 1, GOR 2, SCW 3, FED 4, ORG 5, KLA 6). No new icon: GIGGLEGAS
    # shares MEDICINE's canister, GUN PARTS MUNITIONS', HOT GOODS LUXURIES'
    # (28.11.15's alternative - THE TABLES keep their 107 free bytes)
    dict(name='BOOTLEG', label='BTL', mass=1, stack=5, flags=ITF_GOODS | ITF_CONTRA,
         glyph=IC.ICON['bootleg'], value=140, part=1 << 4 | 1 << 1 | 1 << 6),
    dict(name='GIGGLEGAS', label='GIG', mass=1, stack=5, flags=ITF_GOODS | ITF_CONTRA,
         glyph=IC.ICON['medicine'], value=220, part=1 << 4 | 1 << 1 | 1 << 2),
    dict(name='GUN PARTS', label='GNP', mass=2, stack=5, flags=ITF_GOODS | ITF_CONTRA,
         glyph=IC.ICON['munitions'], value=300, part=1 << 4 | 1 << 1 | 1 << 5),
    dict(name='HOT GOODS', label='HOT', mass=1, stack=5, flags=ITF_GOODS | ITF_CONTRA,
         glyph=IC.ICON['luxuries'], value=260, part=1 << 4 | 1 << 1 | 1 << 2 | 1 << 5),
]
ITEM_N = len(ITEMS)
I_SCRAP, I_ORE, I_FOOD, I_MEDICINE, I_MACHINES, I_LUXURIES, I_EFFECTS, I_CRATE, I_ROCK = range(1, 10)
I_ICE, I_ALLOYS, I_CIRCUITS, I_MUNITIONS, I_BOOTLEG = range(ITEM_N - 8, ITEM_N - 3)
I_GIGGLEGAS, I_GUNPARTS, I_HOTGOODS = range(ITEM_N - 3, ITEM_N)
assert [ITEMS[i]['name'] for i in (I_ICE, I_BOOTLEG, I_HOTGOODS)] == ['ICE', 'BOOTLEG', 'HOT GOODS']
assert (I_BOOTLEG, I_HOTGOODS) == (52, 55)
# (28.11.2) only a PART's, a WEAPON's or a UTILITY's `part` byte names a row;
# a trade good's is 0 or, contraband, its ban mask
assert all(not it.get('part') or it['flags'] & (ITF_PART | ITF_WEAPON | ITF_UTIL)
           or it['flags'] & ITF_CONTRA for it in ITEMS if it)
assert ITEM_N <= I_ARMOURY
# (19.18.16.2) EQUIPMENT - the items a station pays a % of the VALUE for and
# never asks under buy_floor % of it - is ONE RUN of ids, so STN's test is a
# range: every part, weapon and utility, and nothing else
EQUIP_FLAGS = ITF_PART | ITF_WEAPON | ITF_UTIL
_EQ = [i for i, it in enumerate(ITEMS) if it and it['flags'] & EQUIP_FLAGS]
I_EQ0, I_EQ1 = _EQ[0], _EQ[-1] + 1
assert _EQ == list(range(I_EQ0, I_EQ1)) and I_EQ1 <= 255
# (REGULUS-SPEC 24.12, RR_ABI 138) MISSION CRATES: one item a log slot,
# I_MSN0 + k, each with CRATE's row - the lookup maps them (the guest's
# st_item), so no table grows. 240.. stay the armoury's instances
I_MSN0, MSN_SLOTS = 232, 7
assert ITEM_N <= I_MSN0 and I_MSN0 + MSN_SLOTS <= I_ARMOURY
# (19.7.2, 2026-12-13) the fence takes a crate cell as ONE, and the guest's
# rr_scheck refuses the one item between the crates and the armoury by a je
assert ITEMS[I_CRATE]['stack'] == 1 and I_MSN0 + MSN_SLOTS + 1 == I_ARMOURY


def is_msn_item(i):
    return I_MSN0 <= i < I_MSN0 + MSN_SLOTS


class _Items(list):
    """ITEMS, with the mission crates I_MSN0.. read as CRATE's row"""
    def __getitem__(self, i):
        if isinstance(i, int) and I_MSN0 <= i < I_MSN0 + MSN_SLOTS:
            i = I_CRATE
        return list.__getitem__(self, i)


ITEMS = _Items(ITEMS)


def arm_base(e):
    """An ARMOURY entry (db id, db db upgrades) -> its bare item (a weapon's,
    or 80h + a part's), 0 when the entry names nothing known."""
    i = e[0]
    if i & ARM_PART:
        return part_item(i & 0x7F) if 0 < i & 0x7F < PART_N else 0
    return weapon_item(i) if 0 < i < W_N and WEAPONS[i]['form'] != WT_AUTO else 0


def up_value(ups):
    """What upgrades are worth (12.7.5, 12.7.5.3): the ladder's summed price
    to each one's grade (UP_WORTH), at the level 100"""
    return sum(UP_WORTH[min(u & 15, UP_GRADE_MAX)] for u in ups if u)


def item(it, arm=None):
    """An item's row (ITEMS), or an UPGRADED INSTANCE's (240 + n: the
    ARMOURY's entry n, `arm` the RUN block's eight): its bare item's row,
    stack 1, its value the bare value and HALF its upgrades' (what it sells
    for, 12.7.5), 'inst' the entry. An instance with no entry is EMPTY's."""
    if it < I_ARMOURY:
        return ITEMS[it]
    e = (arm or [ARM_EMPTY] * ARMOURY_N)[it - I_ARMOURY]
    b = arm_base(e)
    if not b:
        return dict(name='?', label='???', mass=0, stack=1, flags=0, glyph=0, value=0, part=0, inst=e,
                    rounds=0)
    return dict(ITEMS[b], stack=1, value=ITEMS[b]['value'] + up_value(e[1:3]) // 2, inst=e, base=b,
                rounds=e[3])


def armoury_of(run):
    a = run3_at('run_armoury')
    return [struct.unpack_from('<BBBH', run, a + ARM_SIZE * n) for n in range(ARMOURY_N)]


def armoury_bytes(arm):
    return b''.join(struct.pack('<BBBH', *e) for e in arm)


def part_item(pid):
    return next(i for i, it in enumerate(ITEMS) if it and it['flags'] & ITF_PART and it['part'] == pid)


def weapon_item(wid):
    return next(i for i, it in enumerate(ITEMS) if it and it['flags'] & ITF_WEAPON and it['part'] == wid)


def util_item(uid):
    return next(i for i, it in enumerate(ITEMS) if it and it['flags'] & ITF_UTIL and it['part'] == uid)


def item_bytes(i):
    it = ITEMS[i]
    if it is None:
        return bytes(ITEM_SIZE)
    assert len(it['name']) <= 10 and len(it['label']) == 3
    return struct.pack('<10s3sBBBBBH', it['name'].encode().ljust(10, b'\0'), it['label'].encode(),
                       it['mass'], it['stack'], it['flags'], it['glyph'], it.get('part', 0), it['value'])

# ---------------------------------------------------------------------------
# BACKGROUNDS (REGULUS-SPEC 25.2): one a pilot, in CARD order - PILOTS[c]
# flies BACKGROUNDS[c]. Credits and a hold; the pilot's KIT (its card's
# op/arg) is fitted on top by run_start_terms. The STORY topic holds the
# words (STORY<c>). EVERY NUMBER INVENTED for the owner's play test.
# ---------------------------------------------------------------------------

BACKGROUNDS = [
    dict(name='DRIFTER', credits=500, cargo=[(I_FOOD, 4), (I_EFFECTS, 1)]),            # VANCE
    dict(name='EXILE', credits=250, cargo=[(I_FOOD, 3), (I_EFFECTS, 1)]),              # BRAKA
    dict(name='SALVAGER', credits=350, cargo=[(I_SCRAP, 4), (I_EFFECTS, 1)]),          # ODA (25.2.2: 450 until her GLEANER)
    dict(name='LANE PILOT', credits=300, cargo=[(I_EFFECTS, 1)]),                      # MOREL
    dict(name='DESERTER', credits=250, cargo=[(I_FOOD, 2), (I_EFFECTS, 1)]),           # TALIA
    dict(name='CARTOGRAPHER', credits=350, cargo=[(I_MEDICINE, 2), (I_EFFECTS, 1)]),   # ISKRA
]
BG_N = len(BACKGROUNDS)

# ---------------------------------------------------------------------------
# THE CROWN STORE'S CATALOGUE AND THE PILOTS (REGULUS-SPEC 15.10, 19.15; the
# plan's 16.1). ONE table: SHL's NEW RUN pages (the Upgrades pages: SHIPS,
# PERKS, UPGRADES) are each both "buy it for CROWNS" and "pick it for this
# run", and every row of them is an entry here - the guest's table is
# generated from it (rrshipf.inc's RRSHP_CATALOGUE, tools/rrnewrun.py's
# strings). The STOCK is the owner's open question (REGULUS-OPEN-QUESTIONS
# Q1). THE PRICES (the classes' unlock prices too) are the CROWNS balance
# pass 1's (REGULUS-SPEC 15.10.7, 2026-12-13: the owner, "no numbers are
# sacred... they are all prototypes" - a run buys about a ship and a perk or
# upgrade, against rrgal's META_* award). Only effects that are cheap and real today are wired: a
# class unlocked, a perk slot, the jump tank's level (recorded; its effect
# in flight is NAV's and STN's to read, 19.15), credits at the run's start,
# and a UTILITY FITTED AT THE START (derive's own terms: HAUBERK +40 hull,
# QUIVER +4 flares, SQUIRE +12 beam area, MANTLE, PANNIER's cells).
# ---------------------------------------------------------------------------
CK_SHIP, CK_PERK, CK_UPG = 0, 1, 2              # an entry's KIND: its page
CK_NAMES = ('SHIPS', 'PERKS', 'UPGRADES')
# THE EFFECT OPS (an entry's and a pilot's starting difference): op, arg
OP_NONE = 0
OP_CLASS = 1            # the class `arg` unlocked (META unlocked's bit)
OP_PSLOT = 2            # perk slots to `arg` (META perk_slots)
OP_JTANK = 3            # the jump tank's CROWNS level to `arg` (META's jtank)
OP_CREDITS = 4          # + `arg` credits at the run's start
OP_UTIL = 5             # the utility `arg` fitted at the start, in the
                        # first utility slot the class leaves free that
                        # takes it (util_ok; the pilot's KIT first, 25.2)
OP_JFUEL = 6            # (REGULUS-SPEC 27.5) + `arg` jump fuel in the tank at the start
OP_RULE = 7             # (15.10.3) A RULE CHANGED for the run: nothing at the
                        # start - its bit in the run's PERK FLAGS (run_perks
                        # 0-1) is read where the rule lives
OP_STAND = 8            # (15.10.3) + `arg` standing with the pilot's own
                        # faction at the start (PILOT_FAC; VANCE's none: HOME's)
OP_CHART = 9            # (25.2.1) a PILOT's alone - ISKRA's MAP: every system
                        # one lane on charted (chart_ahead; NAV's fa_chart)
OP_NAMES = ('NONE', 'CLASS', 'PSLOT', 'JTANK', 'CREDITS', 'UTIL', 'JFUEL', 'RULE', 'STAND', 'CHART')
PERK_SLOTS_MAX = 3      # the owner: one to start, a second and third bought
# META's upgrade flags (store[1]), copied into the run's run_perks[2] at
# NEW RUN (15.10.4: the run's own copy, so SCR and the RESULT read them)
UPF_PURSE = 0x01        # STARTER PURSE bought
UPF_CAN2 = 0x02         # RESERVE CAN II: the RESERVE CAN perk gives one more
UPF_MEM1 = 0x04         # MEMORIAL FUND I: + MEM_PCT[0]% CROWNS on any ending
UPF_MEM2 = 0x08         # MEMORIAL FUND II: + MEM_PCT[1]% instead
UPF_ATLAS = 0x10        # FUEL ATLAS: the galaxy scan's FUEL odds more accurate
MEM_PCT = (10, 20)      # (15.10.4) MEMORIAL FUND I and II
EFX_KEEP = 140          # (15.10.3, 19.7.1) KEEPSAKE: the EFFECTS award x this/100
HAG_ASK, HAG_BID = 90, 110  # (15.10.3, 28.4) HAGGLER: a role's ask and bid % x this/100
CON_PAY = 125           # (15.10.3, 24.8) CONTRACTOR: a mission's pay x this/100
CON_ABANDON = -1        # (15.10.3, 24.7) ...and an ABANDON moves the giver's standing by this
NRP_NONE = 0            # a run's perk pick: 0 none, else the perk's index + 1
NRP_BITS = 4            # (15.10.2) RRST_NPICK: three picks of this many bits


def _ce(kind, name, price, op, arg, pre=None, icon='', desc=('', ''), flag=0):
    return dict(kind=kind, name=name, price=price, op=op, arg=arg, pre=pre, icon=icon,
                desc=desc, flag=flag)


# (REGULUS-SPEC 15.10.3, the owner's list of 2026-12-13: TEN perks, so the
# page needs no scrolling; the prices the CROWNS balance pass 1's, 15.10.7:
# cheap perks 100-150, the rest 200-300; upgrades 150-500, the long goals
# PERK SLOT 3 and MEMORIAL II 1,200)
CATALOGUE = [_ce(CK_SHIP, c['name'], c['unlock'], OP_CLASS, k, icon='ship%d' % k)
             for k, c in enumerate(CLASSES)] + [
    # PERKS: picked for a run, a slot each
    _ce(CK_PERK, 'RESERVE CAN', 100, OP_JFUEL, FUEL['perk_jfuel'], icon='tank',
        desc=('THE RUN STARTS WITH 1 JUMP FUEL', 'IN THE TANK (2 WITH RESERVE II).')),
    _ce(CK_PERK, 'HAGGLER', 200, OP_RULE, 0, icon='coins',
        desc=('TRADE GOODS COST 10% LESS AND', 'SELL FOR 10% MORE AT MARKETS.')),
    _ce(CK_PERK, 'NEST EGG', 100, OP_CREDITS, 300, icon='coins',
        desc=('THE RUN STARTS WITH 300 MORE', 'CREDITS IN THE BANK.')),
    _ce(CK_PERK, 'SMUGGLER', 250, OP_RULE, 0, icon='mantle',
        desc=('DOCKING SCANS AND BACK-ROOM', 'STINGS ARE HALF AS LIKELY.')),
    _ce(CK_PERK, 'PORT FRIENDS', 150, OP_STAND, 4, icon='shield',
        desc=('FRIENDS IN PORT: THE RUN STARTS', "TRUSTED (+4) BY THE PILOT'S FACTION.")),
    _ce(CK_PERK, 'CONTRACTOR', 200, OP_RULE, 0, icon='pslot',
        desc=('MISSIONS PAY 25% MORE. ABANDONING', "ONE COSTS 1 STANDING WITH ITS GIVER.")),
    _ce(CK_PERK, 'WIDE HOLD', 150, OP_UTIL, U_PANNIER, icon='hold',
        desc=('STARTS WITH A PANNIER FITTED: TWO', 'MORE CELLS IF THE HULL HAS ROOM.')),
    _ce(CK_PERK, 'HARDPOINT', 300, OP_RULE, 0, icon='aim',
        desc=('A SPARE UTILITY SLOT: A ONE-SLOT', 'HULL GETS TWO. (TWO IS THE MOST.)')),
    _ce(CK_PERK, 'KEEPSAKE', 200, OP_RULE, 0, icon='star',
        desc=('THE EFFECTS BONUS FOR BRINGING', 'THEM TO REGULUS IS +40%, NOT +20%.')),
    _ce(CK_PERK, 'JINK', 300, OP_RULE, 0, icon='flare',
        desc=('EVASION COUNTS FOUR TIMES: ENEMY', 'BEAMS MISS A MOVING SHIP MORE.')),
    # UPGRADES: permanent, the slot's (the owner, 2026-12-13: exactly these ten)
    _ce(CK_UPG, 'PERK SLOT 2', 400, OP_PSLOT, 2, icon='pslot',
        desc=('A SECOND PERK FITTED TO EVERY RUN.', '')),
    _ce(CK_UPG, 'PERK SLOT 3', 1200, OP_PSLOT, 3, pre='PERK SLOT 2', icon='pslot',
        desc=('A THIRD PERK FITTED TO EVERY RUN.', 'THE MOST A PILOT CARRIES.')),
    _ce(CK_UPG, 'JUMP TANK I', 150, OP_JTANK, 1, icon='tank',
        desc=('EVERY SHIP\'S JUMP TANK HOLDS ONE', 'MORE UNIT OF FUEL (LEVEL 1 OF 3).')),
    _ce(CK_UPG, 'JUMP TANK II', 300, OP_JTANK, 2, pre='JUMP TANK I', icon='tank',
        desc=('THE JUMP TANK HOLDS ONE MORE UNIT', '(LEVEL 2 OF 3).')),
    _ce(CK_UPG, 'JUMP TANK III', 500, OP_JTANK, 3, pre='JUMP TANK II', icon='tank',
        desc=('THE JUMP TANK HOLDS ONE MORE UNIT', '(LEVEL 3 OF 3).')),
    _ce(CK_UPG, 'RESERVE II', 250, OP_NONE, 0, pre='RESERVE CAN', icon='tank', flag=UPF_CAN2,
        desc=('RESERVE CAN II: THE PERK STARTS', 'THE RUN WITH 2 JUMP FUEL, NOT 1.')),
    _ce(CK_UPG, 'MEMORIAL I', 500, OP_NONE, 0, icon='coins', flag=UPF_MEM1,
        desc=('MEMORIAL FUND: +10% CROWNS AT THE', 'END OF EVERY RUN, HOWEVER IT ENDS.')),
    _ce(CK_UPG, 'MEMORIAL II', 1200, OP_NONE, 0, pre='MEMORIAL I', icon='coins',
        flag=UPF_MEM2, desc=('MEMORIAL FUND: +20% CROWNS AT THE', 'END OF EVERY RUN, NOT +10%.')),
    _ce(CK_UPG, 'FUEL ATLAS', 400, OP_NONE, 0, icon='aim', flag=UPF_ATLAS,
        desc=("THE GALAXY SCAN'S FUEL ODDS ARE", 'TRUER: STILL ODDS, NOT A PROMISE.')),
    _ce(CK_UPG, 'STARTER PURSE', 150, OP_CREDITS, 250, icon='coins', flag=UPF_PURSE,
        desc=('EVERY RUN STARTS WITH 250 MORE', 'CREDITS IN THE BANK.')),
]
CAT_N = len(CATALOGUE)
_CAT_AT = {e['name']: i for i, e in enumerate(CATALOGUE)}
for _e in CATALOGUE:
    _e['pre_i'] = 0xFF if _e['pre'] is None else _CAT_AT[_e['pre']]
PERK_IDS = [i for i, e in enumerate(CATALOGUE) if e['kind'] == CK_PERK]
PERK_N = len(PERK_IDS)
assert PERK_N <= 10 and len([e for e in CATALOGUE if e['kind'] == CK_UPG]) <= 10, \
    'the PERKS and UPGRADES pages hold ten rows each, no scrolling (the owner, 2026-12-13)'
assert PERK_N < 1 << NRP_BITS and PERK_N <= 16, 'a pick is NRP_BITS bits; the PERK FLAGS a word'
assert all(e['op'] in (OP_UTIL, OP_CREDITS, OP_JFUEL, OP_RULE, OP_STAND) for e in CATALOGUE if e['kind'] == CK_PERK)
assert all(e['op'] in (OP_PSLOT, OP_JTANK, OP_CREDITS, OP_NONE) for e in CATALOGUE if e['kind'] == CK_UPG)
assert len({e['flag'] for e in CATALOGUE if e['flag']}) == len([e for e in CATALOGUE if e['flag']])


def perk_id(name):
    """A perk's NUMBER (its bit in the PERK FLAGS, its pick - 1)"""
    return PERK_IDS.index(_CAT_AT[name])


PK_CAN, PK_HAG, PK_EGG, PK_SMUG, PK_FRIEND, PK_CON, PK_HOLD, PK_SPARE, PK_KEEP, PK_JINK = (
    perk_id(n) for n in ('RESERVE CAN', 'HAGGLER', 'NEST EGG', 'SMUGGLER', 'PORT FRIENDS',
                         'CONTRACTOR', 'WIDE HOLD', 'HARDPOINT', 'KEEPSAKE', 'JINK'))


RRPM_JINK_HI = 1 << (PK_JINK - 8)       # (JINK's bit in run_perks[1]: a test's poke)


def pflags_of(picks):
    """(15.10.2) THE RUN'S PERK FLAGS: a bit a perk picked (pick = number + 1)"""
    f = 0
    for p in picks:
        if 0 < p <= PERK_N:
            f |= 1 << (p - 1)
    return f


def run_pflags(run):
    """The PERK FLAGS of a RUN block (run_perks 0-1)"""
    o = run3_at('run_perks')
    return run[o] | run[o + 1] << 8


def run_upf(run):
    """The run's copy of META's upgrade flags (run_perks[2])"""
    return run[run3_at('run_perks') + 2]


def has_perk(run, k):
    return bool(run_pflags(run) >> k & 1)


def cat_page(kind):
    """The catalogue's entries of one page, in its order -> [index]"""
    return [i for i, e in enumerate(CATALOGUE) if e['kind'] == kind]


def cat_owned(meta, i):
    """Does the slot (META) own catalogue entry i?"""
    e = CATALOGUE[i]
    if e['kind'] == CK_SHIP:
        return bool(meta['unlocked'] >> e['arg'] & 1)
    if e['kind'] == CK_PERK:
        return bool(meta['perks_owned'] >> PERK_IDS.index(i) & 1)
    if e['op'] == OP_JTANK:
        return meta_jtank(meta) >= e['arg']
    if e['op'] == OP_PSLOT:
        return meta_pslots(meta) >= e['arg']
    return bool(meta_upf(meta) & e['flag'])


def cat_open(meta, i):
    """Is entry i offered (its prerequisite owned)? An owned one is too"""
    p = CATALOGUE[i]['pre_i']
    return p == 0xFF or cat_owned(meta, p)


def cat_buy(meta, i):
    """THE PURCHASE (SHL's sh_ubuy): -> (META after, 0) or (META, why) - why
    1 owned, 2 locked (its prerequisite not owned), 3 too dear. The CROWNS
    spent, the entry owned; the record is written then (RRSV_RUN's META)."""
    e = CATALOGUE[i]
    if cat_owned(meta, i):
        return meta, 1
    if not cat_open(meta, i):
        return meta, 2
    if meta['pts'] < e['price']:
        return meta, 3
    m = dict(meta)
    m['pts'] -= e['price']
    if e['kind'] == CK_SHIP:
        m['unlocked'] |= 1 << e['arg']
    elif e['kind'] == CK_PERK:
        m['perks_owned'] |= 1 << PERK_IDS.index(i)
    elif e['op'] == OP_JTANK:
        m['store'] = bytes([e['arg']]) + bytes(m['store'][1:])
    elif e['op'] == OP_PSLOT:
        m['perk_slots'] = e['arg']
    else:
        s = bytearray(m['store'])
        s[1] |= e['flag']
        m['store'] = bytes(s)
    return m, 0


def meta_jtank(meta):
    """META's jump tank level (store[0]), at most JTANK_LEVELS"""
    return min(JTANK_LEVELS, meta['store'][0])


def meta_upf(meta):
    return meta['store'][1]


def meta_pslots(meta):
    """Perk slots the slot owns: 1..PERK_SLOTS_MAX (a hostile byte clamped)"""
    return max(1, min(PERK_SLOTS_MAX, meta['perk_slots']))


# THE PILOTS: a pilot is "met in a run" - META's bg_unlocked bit (the
# owner: "Unlocked by missions/meeting them in runs. We'll get there later,
# just need the framework now"); nobody is sold for CROWNS. `bg` the
# BACKGROUND a pilot flies (credits and cargo), `op`/`arg` the starting
# difference shown; `art` rrface's portrait or None (the shared
# silhouette). REGULUS-SPEC 21.2 (the owner, 2026-12-08: "KRAG is enemy
# only"): BRAKA, the Klang exile, takes his card and its QUIVER - and its
# place, bit 1, so a save's unlocked bits keep meaning the same cards. Each
# player pilot leans to a faction (tools/rrfac.py: ids 13..18 by name).
def _pl(name, title, op, arg, story, art=None, bg=None):
    return dict(name=name, title=title, op=op, arg=arg, story=story, art=art, bg=bg)


PILOTS = [
    _pl('VANCE', 'DRIFTER - OWED', OP_CREDITS, 500, None, art='VANCE', bg=0),
    _pl('BRAKA', 'KLANG EXILE', OP_UTIL, U_QUIVER, ('EXILED FOR SAYING SORRY. SHE', 'SAYS IT EVERY SHOT.'),
        art='BRAKA', bg=1),
    _pl('ODA', 'SALVAGE HAND', OP_UTIL, U_GLEANER, ('EX-GORSE CO. SHE CAN PRICE A', 'WRECK BY ITS SMELL.',
                                                     'HER GLEANER STRIPS A QUARTER MORE.'),
        art='ODA', bg=2),
    _pl('MOREL', 'LANE PILOT', OP_JTANK, 1, ('EX-GUILD. HE SAW HIS DEATH IN', 'THE COFFEE, AND QUIT.'),
        art='MOREL', bg=3),
    _pl('TALIA', 'DESERTER', OP_UTIL, U_MANTLE, ('SHE DESERTED THE FEDS. HER', 'FINE IS STILL GROWING.'),
        art='TALIA', bg=4),
    _pl('ISKRA', 'CARTOGRAPHER', OP_CHART, 1, ('SHE ESCAPED THE ORG WITH ITS', 'MAP TO REGULUS.',
                                                'EVERY SYSTEM ONE LANE ON IS CHARTED.'),
        art='ISKRA', bg=5),
]
PILOT_N = len(PILOTS)
import rrfac as _RF      # noqa: E402
assert [p['name'] for p in PILOTS] == [_RF.PILOTS[i]['name'] for i in range(_RF.P_PLAYER0, _RF.P_N + 1)]   # (25.1: id = 13 + card)
assert PILOT_N <= 16, "META bg_unlocked is a word"
# (25.2) every pilot flies its own background, and its card SAYS its kit:
# an OP_CREDITS card's figure is the background's credits (the start shown),
# a UTIL kit is a PERK's utility (it is fitted as a fourth pick), a JTANK
# kit adds levels to the CROWNS tank
assert BG_N == PILOT_N and all(p['bg'] == c for c, p in enumerate(PILOTS))
assert all(p['op'] in (OP_NONE, OP_CREDITS, OP_UTIL, OP_JTANK, OP_CHART) for p in PILOTS)
assert all(p['arg'] == BACKGROUNDS[c]['credits'] for c, p in enumerate(PILOTS) if p['op'] == OP_CREDITS)


def pilot_kit(c):
    """(25.2, 15.10.5) card c's KIT -> (the UTILITY it fits at the start, 0
    none - fitted FIRST, before any perk, so a perk never drops it; the
    jump-tank levels added) - SHL's rrshp_pkit and rrshp_pjt"""
    p = PILOTS[c]
    return (p['arg'] if p['op'] == OP_UTIL else 0), (p['arg'] if p['op'] == OP_JTANK else 0)


# (REGULUS-SPEC 25.2.1, 2026-12-16) ISKRA'S MAP - the owner: "Iskra needs
# her pilot bonus ... something that lets her scan a lane ahead would seem
# to fit". The ORG's cartographer knows the systems ONE LANE ON from
# wherever she is: at every arrival (and the launch, so NEW RUN's home's
# too) each neighbour not visited is TOLD - IN_STATS | IN_PRICES, the
# HEARD state of 21.15.1: its actual facts (stations, FUEL SOLD, the
# services, the hazards) and its markets (MAKES / NEEDS) on the galaxy
# map, where every other pilot reads a forecast. NAV's fa_chart.
CHART_BG = [c for c, p in enumerate(PILOTS) if p['op'] == OP_CHART]
assert CHART_BG == [5], CHART_BG        # (fa_chart's FA_CHART)
CHART_BG = CHART_BG[0]


def chart_ahead(run, node):
    """(25.2.1; NAV's fa_chart) ISKRA's map at `node` on a RUN block
    (rrgal's layout): -> (the block after it, owed - True when a node was
    left IN_PEND, NAV's in_due). A run of another card is unchanged. Each
    neighbour not VISITED gains IN_STATS | IN_PRICES; IN_PEND too when its
    market key is not valid (a stamped node needs no generation)."""
    import rrgal as G_
    run = bytearray(run)
    owed = False
    if run[G_.run_at('run_bg')] != CHART_BG:
        return bytes(run), owed
    vis = struct.unpack_from('<I', run, G_.run_at('run_visited'))[0]
    ia, ka = G_.run_at('run_intel'), G_.run_at('run_mkey')
    for j in cache_node(run, node)['nb']:
        if j >= 32 or vis >> j & 1:
            continue
        run[ia + j] |= G_.IN_STATS | G_.IN_PRICES
        if not struct.unpack_from('<H', run, ka + 2 * j)[0] & MK_VALID:
            run[ia + j] |= G_.IN_PEND
            owed = True
    return bytes(run), owed


# (15.10.3) FRIENDS IN PORT's faction: the pilot's own (rrfac's PILOT_FAC;
# 25.1: id 13 + card), 0 for a pilot of none (VANCE: then the HOME's)
PILOT_FAC = [_RF.PILOTS[_RF.P_PLAYER0 + c]['fac'] for c in range(PILOT_N)]


def util_free(cls, utils, uid, spare=False):
    """(15.10.5) the first utility slot of class `cls` free for utility `uid`
    - no stock there, nothing fitted (utils), and util_ok - or None. With
    SPARE HARDPOINT a one-slot hull's second slot is free too, and takes
    what its first takes (util_ok's spare)."""
    c = CLASSES[cls]
    for k in range(2):
        if c['util'][k] == 0 and utils[k] == 0 and util_ok(cls, k, uid, spare):
            return k
    return None


def run_known(meta, bg):
    """(23.18, 25.4) STATE's RRST_NMET, the block's RRRN_PKNOWN: META's
    pilots known in bits 1-5 (a meeting card's), and the run's CARD rotated
    right two into the bits no meeting card uses - 6, 7 and 0 - so the
    roll's cache key (EH_KNOWN) sees the pilot whose end mission it loads,
    and one `ror` puts the card in bits 5-7 where a pilot set's flags hold
    it (NAV's ne_pool). SHL's sh_ngo"""
    return (meta['bg_unlocked'] & 0x3E) | ((bg & 3) << 6) | (bg >> 2 & 1)


def known_card(known):
    """RRRN_PKNOWN -> the run's card (run_known's inverse half)"""
    return ((known >> 6) & 3) | ((known & 1) << 2)


assert all(known_card(run_known(dict(bg_unlocked=0x3F), c)) == c for c in range(PILOT_N))


def pilot_met(meta, p):
    return bool(meta['bg_unlocked'] >> p & 1) and PILOTS[p]['bg'] is not None


def run_start_terms(cls, bg, meta, picks, home_fac=0):
    """What a NEW RUN starts with beyond its class and pilot (rrship.new_run,
    SHL's sh_nrun3/sh_nperk; REGULUS-SPEC 15.10.5): -> dict(credits, utils
    [2], hull, flares, perks bytes(4), jfuel, stand (faction, delta) or None).
    The STARTER PURSE; the pilot's KIT utility fitted FIRST (util_free, with
    SPARE HARDPOINT's slot when picked); then each pick in order - credits,
    jump fuel (RESERVE CAN, + 1 with RESERVE CAN II), a UTIL perk in the
    first slot still free, FRIENDS IN PORT's standing with the pilot's
    faction (home_fac, the home node's, for a pilot of none). A fitted
    utility's hull and flares go on the fresh record. run_perks: the PERK
    FLAGS word, META's upgrade flags, the jump tank's level (META's + the
    kit's, fenced at JTANK_RUNMAX)."""
    cr = BACKGROUNDS[bg]['credits']
    upf = meta_upf(meta)
    if upf & UPF_PURSE:
        cr += CATALOGUE[_CAT_AT['STARTER PURSE']]['arg']
    picks = [p for p in list(picks)[:PERK_SLOTS_MAX] if 0 < p <= PERK_N]
    pf = pflags_of(picks)
    spare = bool(pf >> PK_SPARE & 1)
    utils, hull, flares = [0, 0], 0, 0
    stand = None
    jf = FUEL['jstart']                 # (27.5) the jump tank EMPTY at the start
    kit, jt = pilot_kit(bg)

    def fit(uid):
        nonlocal hull, flares
        k = util_free(cls, utils, uid, spare)
        if k is not None:
            utils[k] = uid
            t = UTILITIES[uid]['terms']
            hull += t.get('hull', 0)
            flares += t.get('flares', 0)
    if kit:
        fit(kit)
    for p in picks:
        e = CATALOGUE[PERK_IDS[p - 1]]
        if e['op'] == OP_CREDITS:
            cr += e['arg']
        elif e['op'] == OP_JFUEL:       # (27.5) RESERVE CAN (II: one more)
            jf += e['arg'] + (1 if upf & UPF_CAN2 else 0)
        elif e['op'] == OP_UTIL:
            fit(e['arg'])
        elif e['op'] == OP_STAND:
            stand = (PILOT_FAC[bg] or home_fac, e['arg'])
    lvl = min(JTANK_RUNMAX, meta_jtank(meta) + jt)
    pk = [pf & 255, pf >> 8, upf, lvl]
    jf = min(jf, jtank_of(cls, lvl))
    return dict(credits=cr, utils=utils, hull=hull, flares=flares, perks=bytes(pk), jfuel=jf,
                stand=stand)

# ---------------------------------------------------------------------------
# THE ENEMY TABLE AND THE TIER RULE (REGULUS-SPEC 19.9)
# ---------------------------------------------------------------------------

ENEMIES = S.SHIP_NAMES[:S.ENEMY_N]     # rrsim.ENEMY_SHIPS' enemy rows, in
                        # RRSN_ENEMY order: today's three, then (RR_SIMVER 26)
                        # CUTTER, PICKET and FRIGATE on their own hulls, then
                        # (RR_SIMVER 42, REGULUS-SPEC 19.9.3) the five classes'
                        # hulls and the five faction hulls; the civil rows
                        # after them are rrsim's, not enemies
TIER_MAX = 7            # rrgal.TIERS' last


# THE ENEMIES' MOUNTS (RR_ABI 53, plan 3.3): a WEAPONS row each, with the
# enemy's TUNING over it (REGULUS-COMBAT-PLAN 6.2: the AI aims in coarse
# steps every third tick, so its weapons hit harder and cycle faster) and
# its rack. rrsim.ENEMY_SHIPS' records are these, byte for byte (selfcheck);
# the guest's fs_eship blobs are generated from them (rrsim.emit)
_EBEAM = dict(dmg=5, cool=9, energy=8, area=S.EBEAM_AREA)
_EMSL = dict(dmg=32, cool=120, speed=22)
# (RR_SIMVER 81) the enemies' SAKER, SERPENTINE, THRESHER, WARDEN and VIGIL
# keep the rows' numbers of RR_SIMVER 80 - the player's weapons were
# retuned (the weapon prices plan's B1-B3), the enemies' are not: what a
# row took from the table is pinned here (selfcheck: ENEMY_SHIPS, byte for
# byte)
_SKR0 = dict(energy=20, speed=32, area=S.BOLT_FUSE)     # SAKER's of RR_SIMVER 80
_ELBOLT = (W_SAKER, dict(_SKR0, dmg=14, cool=30, energy=22, range=36, speed=38, life=120), None)  # light
_EFBEAM = (W_FLINT, dict(_EBEAM, range=22), None)                       # the fighter's
_EGBOLT = (W_SAKER, dict(_SKR0, dmg=19, cool=21), None)                 # the gunship's
_ERBOLT = (W_SAKER, dict(_SKR0, dmg=16, cool=32, energy=26, range=36, speed=38, life=120), None)  # raider's
ENEMY_FITS = [
    [(W_FLINT, dict(_EBEAM, range=22), None), (W_LURCHER, _EMSL, 2)],             # fighter
    [(W_SAKER, dict(_SKR0, dmg=19, cool=21), None), (W_LURCHER, _EMSL, 2)],               # gunship
    [(W_FLINT, dict(_EBEAM, range=20), None),
     (W_SAKER, dict(_SKR0, dmg=16, cool=32, energy=26, range=36, speed=38, life=120), None)],  # raider
    # THE NEW HULLS (RR_SIMVER 26, REGULUS-SPEC 19.9): the three enemy-only
    # classes, then the civil rows (models 30-34, nothing spawns them yet) -
    # FLINT, SAKER and LURCHER again, tuned beside the row each succeeds
    [(W_FLINT, dict(_EBEAM, dmg=6, range=22), None), (W_LURCHER, _EMSL, 2)],      # cutter
    [(W_FLINT, dict(_EBEAM, dmg=4, cool=7, energy=6, range=20), None), _ELBOLT],   # picket
    [(W_SAKER, dict(_SKR0, dmg=22, cool=20), None), (W_LURCHER, _EMSL, 3)],               # frigate
    # RR_SIMVER 42 (REGULUS-SPEC 19.9.3): the classes' hulls as ENEMIES, then
    # the faction hulls - the same three weapons, tuned as the rows above;
    # EVERY NUMBER INVENTED for the owner's play test
    [_EFBEAM, (W_LURCHER, _EMSL, 2)],                                              # wren
    [_EGBOLT, (W_LURCHER, _EMSL, 2)],                                              # pilgrim
    [(W_SAKER, dict(_SKR0, dmg=22, cool=20), None), (W_LURCHER, _EMSL, 3)],               # atlas
    [_EFBEAM, _ELBOLT],                                                            # lantern
    [(W_FLINT, dict(_EBEAM, dmg=4, cool=7, energy=6, range=20), None), (W_LURCHER, _EMSL, 2)],  # magpie
    [(W_SAKER, dict(_SKR0, dmg=20, cool=21), None), (W_LURCHER, _EMSL, 3)],               # bigbox
    [(W_FLINT, dict(_EBEAM, dmg=6, range=22), None), _ELBOLT],                     # prowler
    [(W_SAKER, dict(_SKR0, dmg=22, cool=20), None), (W_LURCHER, _EMSL, 3)],               # warden
    [_ERBOLT, (W_LURCHER, _EMSL, 2)],                                              # jalopy
    [(W_SAKER, dict(_SKR0, dmg=18, cool=21), None), (W_LURCHER, _EMSL, 2)],               # talon
] + [[(W_FLINT, dict(area=S.EBEAM_AREA, **({'dmg': 8} if c == 'mattock' else {})), None),
      _ELBOLT] for c in S.SHIP_NAMES[S.CIVIL_FIRST:]]                              # civil
assert len(ENEMY_FITS) == len(S.SHIP_NAMES)


# THE ENEMIES BY TIER (A5, RR_SIMVER 36; REGULUS-SPEC 19.9.2; plan 3.3, 4.4,
# 6.4, 10.6): a row's mount REPLACED from a danger tier on - (from tier,
# mount, (weapon, tuning, rack)), in tier order: every row that applies, the
# last for a mount winning - then the tier rule (19.9) scales it as any
# mount. A TABLE, tier x class -> fit, no draw (the owner: spawns will be
# reworked from what a system generates). The weapons and tiers are plan
# 3.3's (the fighter FLINT -> VIGIL at 2, the gunship's heavy at 4 and ROOK
# at 5, the raider's PALL at 3, THRESHER from 6; CULVERIN was not taken, so
# the gunship's tier-4 bolt is SERPENTINE) and its promoted rows' kin;
# the TUNING and the racks are INVENTED here, for the owner's play test.
_ETIER_VGL = (W_VIGIL, dict(dmg=2, lead=8, area=S.EBEAM_AREA), None)   # (81: the row's 80)
_ETIER_THR = (W_THRESHER, dict(dmg=2, cool=4, area=S.EBEAM_AREA), None)
_ETIER_STL = (W_STARLING, dict(cool=120), 4)
_SRP0 = dict(dmg=22, energy=30, speed=28, area=S.BOLT_FUSE)    # SERPENTINE's of RR_SIMVER 80
ENEMY_TIERS = [
    ((2, 0, _ETIER_VGL), (5, 1, _ETIER_STL)),                                    # fighter
    ((4, 0, (W_SERPENTINE, dict(_SRP0, cool=24), None)), (5, 1, (W_ROOK, dict(dmg=64), 2))),  # gunship
    ((3, 1, (W_PALL, None, 1)), (6, 0, _ETIER_THR)),                             # raider
    ((4, 0, _ETIER_VGL), (6, 1, _ETIER_STL)),                                    # cutter
    # (COMBAT BALANCE PASS 1, RR_SIMVER 73, REGULUS-SPEC 26.15) the PICKET's
    # WARDEN turret from tier 5 (was 4), aimed (its ARC a cone, lead 3: the
    # profile's own +-14 degrees, was 0 - the whole front hemisphere, every
    # shot a hit) and slower (cool 8, was 6): a tier-4+ PICKET won 0% of its
    # fights against every WREN fit, every upgrade at grade 3 included
    ((5, 0, (W_WARDEN, dict(dmg=2, lead=3, cool=8), None)),),                           # picket
    ((5, 1, (W_ROOK, dict(dmg=64), 3)), (6, 0, _ETIER_THR)),                      # frigate
    # RR_SIMVER 42 (19.9.3; REGULUS-FACTION-SHIPS 3's for the faction hulls):
    # INVENTED
    ((3, 0, _ETIER_VGL),),                                                       # wren
    ((4, 1, (W_ROOK, dict(dmg=64), 2)),),                                         # pilgrim
    ((5, 0, _ETIER_THR),),                                                       # atlas
    ((4, 1, (W_PALL, None, 1)),),                                                # lantern
    ((5, 1, _ETIER_STL),),                                                       # magpie
    ((4, 1, (W_ROOK, dict(dmg=64), 3)),),                                         # bigbox
    ((3, 0, _ETIER_VGL), (5, 1, _ETIER_STL)),                                    # prowler
    ((5, 1, (W_ROOK, dict(dmg=64), 3)), (6, 0, _ETIER_THR)),                      # warden
    ((4, 0, _ETIER_VGL), (6, 1, (W_PALL, None, 1))),                             # jalopy
    ((3, 0, (W_SERPENTINE, dict(_SRP0, cool=24), None)), (6, 1, _ETIER_STL)),           # talon
] + [()] * (len(S.SHIP_NAMES) - S.CIVIL_FIRST)                                   # civil
assert len(ENEMY_TIERS) == len(S.SHIP_NAMES)
# THE ENEMY'S ONE ACTIVE UTILITY (A5; plan 9.4's two bytes, 9.8's "one active
# utility each"): (from tier, tick kind) - MANTLE on the two heavy hulls,
# pressed by the AI under a quarter of its shields (rrsim.enemy_util). Which
# rows carry it is INVENTED (the plan names none)
ENEMY_UTIL = {1: (4, UT_MANTLE), 5: (3, UT_MANTLE),
              # RR_SIMVER 42 (19.9.3): the ATLAS, the bigbox and the warden
              8: (4, UT_MANTLE), 11: (5, UT_MANTLE), 13: (4, UT_MANTLE)}
# what the enemy's fire path reads (plan 6.4): a beam's HEAT or ARC (GUN
# rounds are a beam's), a missile's PAIR or EMP - no DRAW, NOVA, BURST, TRUE
ENEMY_FX = {S.WK_BEAM: (0, S.WK_FX_HEAT, S.WK_FX_ARC), S.WK_BOLT: (0,),
            S.WK_MSL: (0, S.WK_MFX_PAIR, S.WK_MFX_EMP)}


def enemy_fit(e, tier):
    """Row e's two mounts at `tier`: [(wid, tuning, rack)] - ENEMY_FITS', each
    replaced by every ENEMY_TIERS row whose tier it has reached."""
    fit = list(ENEMY_FITS[e])
    for t, n, f in ENEMY_TIERS[e]:
        if tier >= t:
            fit[n] = f
    return fit


def enemy_trecs(e, tier):
    """Row e's two engine records at `tier`, BEFORE the tier rule's scaling."""
    return [weapon_rec(w, over=o, rack=r) for w, o, r in enemy_fit(e, tier)]


def enemy_util(e, tier):
    """Row e's active utility's tick kind at `tier` (0 none)."""
    t, k = ENEMY_UTIL.get(e, (99, 0))
    return k if tier >= t else 0


def enemy_util_id(e, tier):
    """Row e's utility at `tier` as a UTILITIES id (0 none): the one whose
    tick kind ENEMY_UTIL names - what its kill's pod can hold (19.10.3)."""
    k = enemy_util(e, tier)
    return next(u for u in range(1, U_N) if UTILITIES[u]['tick'] == k) if k else 0


for _e in range(len(S.SHIP_NAMES)):
    for _t in range(8):
        for _r in enemy_trecs(_e, _t):
            assert (_r['kind'] >> S.WK_FXSH & 7) in ENEMY_FX[_r['kind'] & S.WK_MASK], (_e, _t, _r)
    assert all(b[0] >= a[0] for a, b in zip(ENEMY_TIERS[_e], ENEMY_TIERS[_e][1:])), _e


def etier_bytes():
    """FLT's table (fs_etier, emitted into rrsim.inc's companion rrarms.inc
    under RRARMS_ETIER): every ENEMY_TIERS row - db the class, the tier, the
    mount, then its engine record (WEAPON22's bytes) - then 0FFh; and
    fs_eutil, a class's (from tier, kind) - 0FFh, 0 none."""
    b = bytearray()
    for e in range(len(S.SHIP_NAMES)):
        for t, n, (w, o, r) in ENEMY_TIERS[e]:
            rr = S.Rec(S.WEAPON22)
            S.set_stat(rr, weapon_rec(w, over=o, rack=r))
            b += bytes([e, t, n])
            S._pack_into(b, rr, S.WEAPON22)
    b.append(0xFF)
    u = bytearray()
    for e in range(len(S.SHIP_NAMES)):
        u += bytes(ENEMY_UTIL.get(e, (0xFF, 0)))
    return bytes(b), bytes(u)


def enemy_rec(e, n):
    """Enemy row e's mount n: its WEAPONS row, tuned, racked."""
    wid, over, rack = ENEMY_FITS[e][n]
    return weapon_rec(wid, over=over, rack=rack)


def enemy_stat(e, tier):
    """An enemy's preset at the node's danger tier: rrsim.enemy_tier -
    TIER_SCALE's row with the minimum step (tier_scaled, REGULUS-SPEC
    26.14) on hull and shield, armour + the row's add; its mounts' damage
    the preset's (the tier scales each HIT, rrsim.tier_hit, 26.16). -> a
    dict rrsim.set_stat takes."""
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


def mount_fit(cls, n, wid=0, ups=(0, 0)):
    """Mount n's fit as a ship record names it (RRSH_PARTS[n], its two
    RRSH_UPG bytes): 0 the class's stock (its weapon, its stock upgrades and
    rack: the record's bytes are not read), W_EMPTY none, else that weapon
    with those upgrades and the weapon's own rack. -> (wid, ups, rack) or
    None."""
    if wid == 0:
        return CLASSES[cls]['fit'][n]
    if wid == W_EMPTY:
        return None
    return (wid, tuple(ups), None)


def mount_ok(cls, n, wid):
    """Whether weapon `wid` may sit on mount n of class `cls` (plan 3.1):
    its size or a larger mount; a MISSILE on the ALT only; an AUTO on no
    mount (it is a utility's numbers)."""
    r = WEAPONS[wid] if 0 < wid < W_N else None
    return (r is not None and r['form'] != WT_AUTO and r['size'] <= CLASSES[cls]['mounts'][n]
            and (r['form'] != WT_MSL or n == PS_ALT))


def uslots_of(cls, spare=False):
    """(15.10.3) Class `cls`'s utility slots: SPARE HARDPOINT gives a one-slot
    hull a second - two the most (the ship record holds two utility bytes,
    FLT two `putil` nibbles), so a two-slot hull gains none."""
    return min(2, CLASSES[cls]['uslots'] + (1 if spare else 0))


def util_ok(cls, k, uid, spare=False):
    """Whether utility `uid` may sit in utility slot k of class `cls`: a
    slot the class has (8.1; uslots_of: SPARE HARDPOINT's second), THISTLE's
    large hull (9.2), PANNIER's room in the hull (REGULUS-SPEC 19.4.1: none
    on the ATLAS). Nothing else depends on k, so the spare slot takes what
    the first takes (the guest's fit mask: bit class x 2 + 0 for k 1)."""
    u = UTILITIES[uid] if 0 < uid < U_N else None
    c = CLASSES[cls]
    return (u is not None and k < uslots_of(cls, spare) and (not u['flags'] & UF_LARGE or c['large'])
            and (uid != U_PANNIER or PANNIER_PMASK[cls] != 0))


def gauge_ok(cls, fits):
    """At most ONE gauge weapon fitted (plan 12.5: the shared gauge has one
    weapon owner)."""
    return sum(1 for f in fits if f and WEAPONS[f[0]]['flags'] & WF_GAUGE) <= 1


def fitted(cls, parts, upg=(0,) * 8):
    """The class with its fitted parts applied, before cargo and the bonus:
    -> (dict of STAT22 fields and 'w', the total mass). `parts` is the
    ship record's six (mounts: weapon ids, mount_fit); `upg` its eight
    upgrade bytes. ONLY CARGO WEIGHS (plan 12.7, RR_ABI 72): the mass is
    the class's own - a fitted part's or weapon's mass is not the hull's
    (STN's st_fit and the guest's rd_derive alike)."""
    c = CLASSES[cls]
    d = {k: c[k] for k in ('speed_max', 'rev_max', 'accel', 'turn_k', 'turn_rate', 'shield_max',
                           'shield_delay', 'hull_max', 'energy_max', 'armour', 'plant', 'hit_radius',
                           'bump', 'model', 'flares', 'drive')}
    d['w'] = [fit_rec(mount_fit(cls, n, parts[n], upg[2 * n:2 * n + 2])) for n in (PS_GUN, PS_ALT)]
    d['turn_duty'] = 0
    d['profile'] = 0
    mass = c['mass']
    for slot, pid in enumerate(parts):
        if not pid or slot in (PS_GUN, PS_ALT):
            continue
        p = PARTS[pid]
        assert p['slot'] == slot, (pid, slot)
        for k in ('plant', 'armour', 'shield_max'):
            d[k] += p.get(k, 0)
        if 'drive' in p:                # (12.7.5.5, the owner 2026-12-18: the
            d['drive'] = min(d['drive'], p['drive']) if DRV_QUICKER else p['drive']   # QUICKER)
    # the SHIELD part's and the PLANT part's own upgrades (plan 11.2), after
    # the part: CAPACITY +UPS_CAP_STEP a grade, REGULATOR shield_delay x (8 - g) / 8;
    # OUTPUT + g (+1 at grades 2 and 3 until the minimum step, 2026-12-12),
    # STORE energy_max x (8 + 2g) / 8 - each at least a unit a grade
    for u in upg[4:6]:
        st, g = u >> 4, u & 15
        if st == UPS_CAPACITY:
            d['shield_max'] = min(0xFFFF, d['shield_max'] + UPS_CAP_STEP * g)
        elif st == UPS_REGULATOR:
            d['shield_delay'] = up_less(d['shield_delay'], 8 - g, 8, g, 0)
    for u in upg[6:8]:
        st, g = u >> 4, u & 15
        if st == UPP_OUTPUT:
            d['plant'] += g if MINSTEP else (1 if g >= 2 else 0)
        elif st == UPP_STORE:
            d['energy_max'] = up_more(d['energy_max'], 8 + 2 * g, g, 0xFFFF)
    # the DRIVE part's (12.7.5.2): upg[8], when given, is the record's DRIVE
    # byte (ship_clean's ninth) - TURN, then SPEED, before the load
    for u in drv_ups(upg[8] if len(upg) > 8 else 0):
        st, g = u >> 4, u & 15
        if st == UPD_TURN:
            d['turn_rate'] = up_den(d['turn_rate'], DRV_TURN_DEN, g, 255)
        elif st == UPD_SPEED:
            d['speed_max'] = up_den(d['speed_max'], DRV_SPEED_DEN, g, 0xFFFF)
    return d, mass


# what each weapon stat names, as flown: (its value off a mount record and a
# reserve, +1 a stat that grades UP, -1 one that grades DOWN)
UP_SAYS = {UP_RATE: (lambda w, r: w['cool'], -1), UP_POWER: (lambda w, r: w['dmg'], 1),
           UP_SHIELDB: (lambda w, r: _sn(w['split'] >> 4), 1),
           UP_HULLB: (lambda w, r: _sn(w['split'] & 15), 1),
           UP_EFFIC: (lambda w, r: w['energy'], -1), UP_MAGAZINE: (lambda w, r: r, 1),
           UP_PIERCE: (lambda w, r: w['pierce'], 1), UP_RANGE: (lambda w, r: w['range'], 1),
           UP_VELOCITY: (lambda w, r: w['speed'], 1), UP_SEEKER: (lambda w, r: w['area'], -1),
           UP_FOCUS: (lambda w, r: w['area'], 1), UP_COOLANT: (lambda w, r: w['lead'], -1)}
# ...and each part stat: (the derived block's field, its direction)
UPS_SAYS = {UPS_CAPACITY: ('shield_max', 1), UPS_REGULATOR: ('shield_delay', -1)}
UPP_SAYS = {UPP_OUTPUT: ('plant', 1), UPP_STORE: ('energy_max', 1)}
UPD_SAYS = {UPD_TURN: 'turn_rate', UPD_SPEED: 'speed_max'}


def effect_problems():
    """(REGULUS-SPEC 12.7.5.5, the owner's decisions on the arms audit,
    2026-12-18) what the minimum step's record-field proof could not see -
    a grade that moves a field the TICK does not read as it is moved ->
    the failures: every grade of RATE every weapon takes moves the mount's
    cooldown AS A LAUNCH HOLDS IT (max(cool, MSL_COOL) on a missile); every
    PIERCING grade moves the pierce a hit lands (a DRAW's min(pierce, full
    draw x 2)); every RANGE grade on a BOLT moves its reach (life x
    speed); a DRIVE part never slows a class's spool; the ATLAS's armour
    the heaviest alone (the SHIPS topic's word)."""
    bad = []
    for wid in range(1, W_N):
        r = WEAPONS[wid]
        k, fx = r['rec']['kind'] & S.WK_MASK, (r['rec']['kind'] & S.WK_FXMASK) >> S.WK_FXSH
        for st, says in ((UP_RATE, lambda w: max(w['cool'], S.MSL_COOL) if k == S.WK_MSL else w['cool']),
                         (UP_PIERCE, lambda w: min(w['pierce'], 2 * w['lead']) if (k == S.WK_BEAM and fx == FX_DRAW)
                          else w['pierce']),
                         (UP_RANGE, lambda w: w['life'] * w['speed'] if k == S.WK_BOLT else w['range'])):
            if not up_fits(wid, st):
                continue
            prev = says(weapon_rec(wid))
            for g in range(1, UP_CAP[st] + 1):
                v = says(weapon_rec(wid, (up(st, g), 0)))
                if v == prev:
                    bad.append('%s %s grade %d: %d -> %d as flown' % (r['name'], UP_NAMES[st], g, prev, v))
                prev = v
    for pid in range(1, PART_N):
        if 'drive' in PARTS[pid]:
            for c in range(CLASS_N):
                p = [0] * PART_SLOTS
                p[PS_DRIVE] = pid
                if derive_fields(c, p)['drive'] > CLASSES[c]['drive']:
                    bad.append('%s on a %s: the spool %d -> %d' % (PARTS[pid]['name'], CLASSES[c]['name'],
                                                                   CLASSES[c]['drive'], derive_fields(c, p)['drive']))
    if sorted(c['armour'] for c in CLASSES)[-1] == sorted(c['armour'] for c in CLASSES)[-2] \
            or max(CLASSES, key=lambda c: c['armour'])['name'] != 'ATLAS':
        bad.append('the ATLAS is not the heaviest armour alone (the SHIPS topic)')
    return bad


def minstep_problems():
    """THE MINIMUM STEP, proved (the owner, 2026-12-12; REGULUS-SPEC
    12.7.5.1): every grade 1..cap of every stat a weapon takes (up_fits),
    beside no other upgrade or any other the weapon takes at any grade, in
    either byte, on every class's damage bonus and every rack a class
    gives it, changes the stat it names AS FLOWN (wflown, reserve) strictly
    past the grade below it, in the direction it promises; and so every
    SHIELD and PLANT grade the derived block's field (fitted), on every
    class with each part that slot takes. -> a list of the failures (empty:
    proved). emit-fence refuses to write the guest's tables on one."""
    bad = []
    bonus = sorted({c['dmg_bonus'] for c in CLASSES})
    racks = {}
    for c in CLASSES:
        for f_ in c['fit']:
            if f_ and f_[2] is not None:
                racks.setdefault(f_[0], set()).add(f_[2])
    for wid in range(1, W_N):
        sts = [x for x in range(1, 13) if up_fits(wid, x)]
        for st in sts:
            say, dirn = UP_SAYS[st]
            cap = UP_CAP[st]
            others = [0] + [up(x, g) for x in sts if x != st for g in range(1, UP_CAP[x] + 1)]
            for o in others:
                for first in (True, False):
                    for b in bonus:
                        for rk in [None] + sorted(racks.get(wid, ())):
                            prev = None
                            for g in range(cap + 1):
                                u = up(st, g) if g else 0
                                ups = (u, o) if first else (o, u)
                                w = weapon_rec(wid, ups, rack=rk)
                                w['dmg'] = min(255, w['dmg'] + ((w['dmg'] * b) >> 8))
                                v = say(w, reserve(wid, ups, rk))
                                if prev is not None and (v - prev) * dirn <= 0:
                                    bad.append('%s %s grade %d: %d -> %d (with %02Xh, bonus %d)' % (
                                        WEAPONS[wid]['name'], UP_NAMES[st], g, prev, v, o, b))
                                prev = v
    for k in range(len(CLASSES)):
        for base, says, ps, caps in ((4, UPS_SAYS, PS_SHIELD, UPS_CAP), (6, UPP_SAYS, PS_PLANT, UPP_CAP)):
            pids = [0] + [i for i in range(1, PART_N) if PARTS[i] and PARTS[i]['slot'] == ps]
            for pid in pids:
                parts = [0] * 6
                parts[ps] = pid
                for st, (fld, dirn) in says.items():
                    others = [0] + [up(x, g) for x in says if x != st for g in range(1, caps[x] + 1)]
                    for o in others:
                        prev = None
                        for g in range(caps[st] + 1):
                            upg = [0] * 8
                            upg[base], upg[base + 1] = (up(st, g) if g else 0), o
                            v = fitted(k, parts, upg)[0][fld]
                            if prev is not None and (v - prev) * dirn <= 0:
                                bad.append('%s %s grade %d: %d -> %d (part %d, with %02Xh)' % (
                                    CLASSES[k]['name'], fld, g, prev, v, pid, o))
                            prev = v
    # the DRIVE's (12.7.5.2): every grade of TURN and SPEED, beside no other
    # or the other at any grade, on every class with each drive part, AS
    # FLOWN - derive_fields' block, the load applied - at every load factor
    # the hold can give (F_MIN .. 256: cargo 0 up to a full hold)
    pids = [0] + [i for i in range(1, PART_N) if PARTS[i] and PARTS[i]['slot'] == PS_DRIVE]
    for k in range(len(CLASSES)):
        mass = CLASSES[k]['mass']
        loads = [4 * j for j in range(min(mass, 255) + 1)]     # (every factor: F_MIN at
                                                                # cargo >> 2 = mass)
        for pid in pids:
            parts = [0] * 6
            parts[PS_DRIVE] = pid
            for st, fld in UPD_SAYS.items():
                ot = [x for x in UPD_SAYS if x != st][0]
                for og in range(UPD_CAP[ot] + 1):
                    for cargo in loads:
                        prev = None
                        for g in range(UPD_CAP[st] + 1):
                            upg = [0] * 8 + [drv_byte((up(st, g) if g else 0, up(ot, og) if og else 0))]
                            v = derive_fields(k, parts, cargo, upg)[fld]
                            if prev is not None and v <= prev:
                                bad.append('%s DRIVE %s grade %d: %d -> %d (part %d, other %d, cargo %d)' % (
                                    CLASSES[k]['name'], UPD_NAMES[st], g, prev, v, pid, og, cargo))
                            prev = v
    return bad


def util_ids(cls, utils=None):
    """The two utility ids a ship flies: the record's (0 the class's stock,
    U_EMPTY none), resolved -> [id or 0, id or 0]."""
    c = CLASSES[cls]
    u = list(utils) if utils is not None else [0, 0]
    return [c['util'][k] if u[k] == 0 else (0 if u[k] == U_EMPTY else u[k]) for k in range(2)]


def util_terms(cls, utils=None):
    """THE PASSIVES THAT ARE ONLY NUMBERS (plan 11.1, A3u): what a later
    wave reads, worked out here once - the hold's extra CELLS (PANNIER: +2
    where the hull has room, 19.4.1; hold_mask is the reader), the
    SALVAGE bonus /256 (the class's + GLEANER's 64, to 255: the salvage
    wave's), NAV's interception ODDS (WARHORN x5/4, HUSH x3/4: a fraction),
    PRIESTHOLE (a cell breach and scan skip: STN, SCR), the galaxy SENSOR
    (+ MASTHEAD: the galaxy map's scan reach, 21.11). The STAT terms (HAUBERK, QUIVER,
    SQUIRE) are derive's."""
    c = CLASSES[cls]
    us = util_ids(cls, utils)
    t = dict(cells=0, salvage=c['salvage'], odds=(1, 1), priesthole=False, sensor=c['sensor'],
             slip=bool(c['slip']))      # (17.8.3: the class's, no utility yet)
    for u in us:
        if not u:
            continue
        r = UTILITIES[u]['terms']
        if u == U_PANNIER:
            t['cells'] = bin(PANNIER_PMASK[cls]).count('1')
        elif u == U_GLEANER:
            t['salvage'] = min(255, t['salvage'] + r['salvage'])
        elif u in (U_WARHORN, U_HUSH):
            t['odds'] = (t['odds'][0] * r['odds'][0], t['odds'][1] * r['odds'][1])
        elif u == U_PRIESTHOLE:
            t['priesthole'] = True
        elif u == U_MASTHEAD:
            t['sensor'] += r['sensor']
    return t


# PANNIER's TWO CELLS by class (REGULUS-SPEC 19.4.1; rrshipart.PANNIER, which
# picks and proves them inside each hull's outline at the class's own picture,
# the WREN's and the PILGRIM's at their exceptions - the PILGRIM's two OUTSIDE
# its hull, the owner's "a display, not a physics model", 2026-12-12 - and the
# selfcheck holds these equal to it): 0 where the hull has no room - the
# ATLAS, which refuses a PANNIER (util_ok). Plan 8.3's
# MAGPIE +4 is not taken: the item says TWO MORE CELLS, and two it is.
PANNIER_PMASK = [0x00000808, 0x00000204, 0x00000404, 0x00000808, 0x00200020, 0, 0x00000404, 0x00001010]


def hold_mask(cls, utils=(0, 0)):
    """THE HOLD'S CELLS (19.4.1): the class's mask, and PANNIER's two when a
    PANNIER is fitted in either utility slot (the record's id: no class's
    stock is a PANNIER)."""
    if cls >= CLASS_N:
        return 0
    return CLASSES[cls]['mask'] | (PANNIER_PMASK[cls] if U_PANNIER in tuple(utils)[:2] else 0)


def fence_mask(cls):
    """The FENCE's cells (19.7): every cell the class's hold can ever have,
    the PANNIER's with it - a saved record whose cells lie in it is sound."""
    return CLASSES[cls]['mask'] | PANNIER_PMASK[cls]


def run_mask(run):
    """hold_mask of a RUN block's ship record."""
    sh = run3_at('run_ship')
    return hold_mask(run[sh + 1], run[sh + 24:sh + 26])


def vmask(v):
    """hold_mask of a station view's ship."""
    return hold_mask(v['cls'], v['ship']['util'])


def bay_lost(v, sl):
    """The cells the hold LOSES when utility slot `sl` is emptied (or its
    thing swapped): PANNIER's, when it is the only PANNIER fitted; else 0."""
    if sl not in (SL_UT1, SL_UT2):
        return 0
    u = list(v['ship']['util'])
    if u[sl - SL_UT1] != U_PANNIER or u[SL_UT2 - sl] == U_PANNIER:
        return 0
    return PANNIER_PMASK[v['cls']]


def bay_full(v, sl):
    """OUTFIT's rule (19.4.1, plan 8.1): a PANNIER may not leave its slot -
    sold, removed or swapped - while a cell it brings holds anything."""
    lost = bay_lost(v, sl)
    return any(lost >> i & 1 and v['hold'][i][0] for i in range(CELLS))


def derive(cls, parts=(0,) * PART_SLOTS, cargo=0, upg=(0,) * 8):
    """-> the player's 44-byte STAT block (rrsim STAT22) for class `cls`, its
    fitted `parts` (six ids, 0 stock) and `cargo` tonnes in the hold:
    the parts, then the damage bonus on each mount (dmg + ((dmg x bonus) >>
    8), at most 255), armour to ARMOUR_MAX, then the load factor on
    speed_max, rev_max and turn_rate (turn_rate at least TURN_MIN)."""
    d = derive_fields(cls, parts, cargo, upg)
    r = S.Rec(S.STAT22)
    S.set_stat(r, d)
    buf = bytearray()
    S._pack_into(buf, r, S.STAT22)
    assert len(buf) == S._size(S.STAT22)   # 48 since RR_SIMVER 25 (pierce, split)
    return bytes(buf)


def derive_fields(cls, parts=(0,) * PART_SLOTS, cargo=0, upg=(0,) * 8, utils=None):
    """derive()'s result as the dict rrsim.set_stat takes (what a Skirmish's
    YOU row flies: rrsim.player_stat, FLT's fs_pship0..5). The UTILITIES'
    stat terms (A3u, plan 11.1, 11.6): HAUBERK hull_max + 40, QUIVER flares
    + 4, SQUIRE every hitscan mount's area + 12 - after the weapon's own
    FOCUS (capped at grade 2, weapon_rec), so the two stack to +20."""
    d, mass = fitted(cls, parts, upg)
    for u in util_ids(cls, utils):
        r = UTILITIES[u]['terms'] if u else {}
        if u == U_HAUBERK:
            d['hull_max'] = min(0xFFFF, d['hull_max'] + r['hull'])
        elif u == U_QUIVER:
            d['flares'] = min(255, d['flares'] + r['flares'])
        elif u == U_SQUIRE:
            for w in d['w']:
                if w['kind'] & S.WK_MASK == S.WK_BEAM:
                    w['area'] = min(255, w['area'] + r['area'])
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


def ship_clean(sh):
    """A ship record's fit as the DERIVATION takes it (the file is hostile,
    the fence keeps bytes): (parts, upg, utils). A mount's id 0 (stock) or
    W_EMPTY, or a weapon id under W_N that is not an AUTO, else W_EMPTY; a
    part's id 0, or one of PARTS in its own slot, else 0; a mount's upgrades
    up_clean's and then only a stat the weapon takes (up_fits) at a grade
    its cap allows (FOCUS 2), else 0 - a STOCK mount's are not read; the
    SHIELD's and the PLANT's up_clean's - and a NINTH upgrade byte, the
    DRIVE's (RRSH_DRVUP, 12.7.5.2: drv_ups' nibbles, a past-3 one none),
    which fitted() reads; a utility 0 (stock), U_EMPTY or an
    id under U_N, else U_EMPTY - and (RR_ABI 149, REGULUS-SPEC 20.16.2) a
    slot a talk JAMMED (the record's 'jam', RRRN_TALKX's slot bits: run_ship
    reads them) U_EMPTY, whatever it flies: the guest's rd_uid."""
    parts, upg = list(sh['parts']), list(sh['upg'])
    for n in (PS_GUN, PS_ALT):
        w = parts[n]
        if w not in (0, W_EMPTY) and not (w < W_N and WEAPONS[w]['form'] != WT_AUTO):
            w = W_EMPTY
        parts[n] = w
        for j in (2 * n, 2 * n + 1):
            u = up_clean(SL_GUN, (upg[j],))[0]
            if u and not (0 < w < W_N and up_fits(w, u >> 4) and u & 15 <= UP_CAP[u >> 4]):
                u = 0
            upg[j] = u
    for slot in range(2, PART_SLOTS):
        pid = parts[slot]
        if pid and not (pid < PART_N and PARTS[pid]['slot'] == slot):
            parts[slot] = 0
    upg[4:8] = list(up_clean(SL_SHIELD, upg[4:8]))
    upg = upg[:8] + [drv_byte(drv_ups(sh.get('dup', 0)))]  # (12.7.5.2) the DRIVE's,
    utils = [u if u in (0, U_EMPTY) or u < U_N else U_EMPTY for u in sh['util']]
    jam = sh.get('jam', 0)
    utils = [U_EMPTY if jam >> k & 1 else u for k, u in enumerate(utils)]
    return parts, upg, utils


def derive_ship(sh, cargo=0, jink=False):
    """THE DERIVED SHIP (rrderive.inc's rd_derive; REGULUS-SPEC 12.7.13): a
    ship record (ship_unpack's dict) and the hold's cargo -> the 48-byte
    STAT block FLT flies - derive() of the record's class, its cleaned fit
    (ship_clean), its upgrades and ITS UTILITIES' stat terms (HAUBERK,
    QUIVER, SQUIRE). What the PARTS tab shows is what flies. `jink`: the
    run's perk JINK (15.10.3) - the block's profile bit rrsim.PSP_JINK."""
    parts, upg, utils = ship_clean(sh)
    d = derive_fields(sh['cls'], parts, cargo, upg, utils)
    if jink:
        d['profile'] = d.get('profile', 0) | S.PSP_JINK
    r = S.Rec(S.STAT22)
    S.set_stat(r, d)
    buf = bytearray()
    S._pack_into(buf, r, S.STAT22)
    return bytes(buf)


def ship_putil(sh):
    """The block's `putil` the record flies (rrsim.putil_of of its resolved
    utilities: util_ids, 0 the class's stock, U_EMPTY none)."""
    return S.putil_of(util_ids(sh['cls'], ship_clean(sh)[2]))


def reprieve_spent(sh, putil):
    """REPRIEVE is spent once (UF_ONCE): FLT clears its slot's kind in
    `putil` when it saves the ship; the RECORD's slot follows it at a save
    and at the dock (sh_ship, st_dock) - a slot whose utility is REPRIEVE
    and whose kind nibble is 0 becomes U_EMPTY. -> the record's two bytes."""
    ids = util_ids(sh['cls'], ship_clean(sh)[2])
    return [U_EMPTY if ids[k] == U_REPRIEVE and not (putil >> 4 * k) & 15 else sh['util'][k]
            for k in range(2)]


# (the guest's rd_derive starts from the class's stock block: no class's
# STOCK utility may carry a stat term, or the block would hold it twice)
assert not any(u in (U_HAUBERK, U_QUIVER, U_SQUIRE) for c in CLASSES for u in c['util'])


def utils_fitted(sh):
    """The fitted UTILITIES' presence (their effects are util_terms' and the
    derivation's - 12.7.12; this is only which are fitted): the
    class's slots, each its id - 0 (stock) the class's own, U_EMPTY none (0
    here), else the record's id - and 0 past the class's slots."""
    c = CLASSES[sh['cls']]
    out = []
    for k in range(2):
        u = sh['util'][k] if k < c['uslots'] else U_EMPTY
        out.append(c['util'][k] if u == 0 else (0 if u == U_EMPTY or u >= U_N else u))
    return out


def run_cargo(run):
    """The hold's cargo mass of a RUN block (hold_mass, instances too), as
    rd_derive reads a hostile file: an id no item, no MISSION CRATE and no
    ARMOURY entry is weighs 0, the sum a 16-bit word. A mission crate
    (I_MSN0 + slot) weighs CRATE's mass (2026-12-13, REGULUS-SPEC 19.3: it
    weighed 0 here while STN's hold_mass - the panel - weighed it 2)."""
    arm = armoury_of(run)
    t = 0
    for i, n in hold_of(run[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS]):
        if 0 < i < ITEM_N or is_msn_item(i) or I_ARMOURY <= i < I_ARMOURY + ARMOURY_N:
            t += n * item(i, arm)['mass']
    return t & 0xFFFF


def run_ship(run):
    """The RUN block's ship record, with (RR_ABI 149) its JAMMED slots
    ('jam': RRRN_TALKX's bits 2-3 as bits 0-1, REGULUS-SPEC 20.16.2)"""
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
    sh['jam'] = run_talkx(run) >> TX_JAMSH & 3
    return sh


def run_talkx(run):
    """(RR_ABI 149, REGULUS-SPEC 20.16) THE TALKS' LASTING COSTS' flags byte
    (RRRN_TALKX: TX_TRACK, the jammed slots, the creditor) - 0 in a block
    too short to hold it"""
    a = run3_at('run_talkx')
    return run[a] if len(run) > a else 0


def refit_data(st, sh):
    """EVT_REFIT's twelve bytes (RR_SIMVER 31, REGULUS-SPEC 19.18.6): the ship
    record's values applied to a block whose stat is already the derived
    one - each the least of the record's and the block's maximum (fl_shipin's
    rule), the hull at least 1: dw hull, shield, energy; db the two racks
    (a mount on energy: 0), the flares, and `putil` of the record's
    utilities (RR_SIMVER 32: the two cooldowns `utim` cleared); then (RR_SIMVER
    35, F1) the record's two TANKS, db jump, db subspace - twelve bytes, the
    replay clamping each to the NAV block's capacity."""
    ps = st.pstat
    hull = max(1, min(sh['hull'], ps.hull_max))
    o = S.nvb()                         # the tanks as STN's LEAVE leaves NAV's
    nav = getattr(st, 'nav', None) or bytes(o['SIZE'])  # block: the record's, at
    jf, sf = nav[o['JFUEL']], nav[o['SFUEL']]           # most the capacities,
    if nav[o['FLAGS']] & 64:            # with the tanks counting (NVF_FUEL), else
        jf = min(sh.get('jfuel', 0), nav[o['JCAP']])    # the block's as they are
        sf = min(sh.get('sfuel', 0), nav[o['JCAP'] + 1])
    return struct.pack('<HHHBBBBBB', hull, min(sh['shield'], ps.shield_max),
                       min(sh['energy'], ps.energy_max), min(sh['ammo'][0], ps.w[0].ammo),
                       min(sh['ammo'][1], ps.w[1].ammo), min(sh['flares'], ps.flares),
                       ship_putil(sh), jf, sf)


def launch_refit(st, run):
    """The LAUNCH's refit (RRSL_REFIT 1, REGULUS-SPEC 19.18.6), as STN's
    LEAVE makes it: EVT_PSTAT with the derived block, then EVT_REFIT with
    the record's values. -> the two events [(id, bytes)], applied to `st`."""
    sh = run_ship(run)
    blk = derive_ship(sh, run_cargo(run), has_perk(run, PK_JINK))
    S.apply_event(st, S.EVT_PSTAT, blk)
    d = refit_data(st, sh)
    S.apply_event(st, S.EVT_REFIT, d)
    return [(S.EVT_PSTAT, blk), (S.EVT_REFIT, d)]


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


def is_goods(i):
    """an item that is TRADE GOODS (the hold's cargo a pirate takes, 20.5):
    its ITF_GOODS flag (19.18.16; an instance, 240 + n, and a mission's
    crate, I_MSN0 + k, never are: CRATE and EFFECTS carry no ITF_GOODS)"""
    return 0 < i < ITEM_N and bool(ITEMS[i]['flags'] & ITF_GOODS)


def hold_surrender(h, hidden=None):
    """(REGULUS-SPEC 20.5, a talk's `takecargo`; the owner, 2026-12-08:
    "Only cargo; we can keep this simple and not provide a 'what cargo'
    selection") THE CARGO GIVEN UP: every cell of TRADE GOODS (ITF_GOODS)
    emptied; a weapon, a utility, a part or an instance stays where
    it is, with its armoury entry -> the hold. The guest's st_tact.
    `hidden` (28.11.9, C0's reference; the guest from C1): the PRIESTHOLE's
    hidden cell, never taken"""
    return [(i, n) if c == hidden or not is_goods(i) else (0, 0) for c, (i, n) in enumerate(h)]


def hold_goods(h, hidden=None):
    """-> whether the hold holds TRADE GOODS (a talk's `ifcargo`; the hidden
    cell, 28.11.9, not counted)"""
    return any(n and is_goods(i) and c != hidden for c, (i, n) in enumerate(h))


def _hbase(i, arm):
    """a cell's item -> its BARE item: an instance (240 + n) its armoury
    entry's (arm_base), 0 for an entry naming nothing"""
    if i < I_ARMOURY:
        return i
    return arm_base((arm or [ARM_EMPTY] * ARMOURY_N)[i - I_ARMOURY])


def hold_units(h, it, arm=None):
    """(REGULUS-SPEC 20.13, a talk's `has`) units of item `it` UNFITTED in
    the hold, every cell counted: a bare cell of it, or an INSTANCE (240 +
    n) whose armoury entry's bare item it is (20.13.1: `arm` the RUN
    block's eight). A mounted weapon or a fitted part is the ship, never
    the hold's"""
    return sum(n for i, n in h if i and _hbase(i, arm) == it)


def take_rank(i, arm):
    """(REGULUS-SPEC 20.13.1, the owner: "take the bare first") a cell's
    rank for a take: BARE 0, an INSTANCE 1 + its upgrades' worth - so a
    plain unit goes first and the most upgraded last"""
    if i < I_ARMOURY:
        return 0
    return 1 + up_value(up_clean(SL_GUN, (arm or [ARM_EMPTY] * ARMOURY_N)[i - I_ARMOURY][1:3]))


def hold_take(h, it, n, arm=None, skip=None):
    """(REGULUS-SPEC 20.13, a talk's `take`) n units of item `it` out of the
    hold, a cell at a time: the LOWEST take_rank first (bare before any
    instance, the least upgraded instance next) and among equals the LAST
    cell (hold_put tops up in index order, so the part stack is the last
    one: the full stacks stay full). A cell gives what the take still
    wants; taken to 0 it is EMPTY, and an INSTANCE's armoury entry is freed
    with it (20.13.1: its upgrades and rounds go with the thing). Short of
    n, every unit there is taken. -> (the hold, the armoury). The guest's
    st_tgood. `skip` a cell never taken (28.11.9: `lose`'s hidden cell)"""
    h = list(h)
    arm = list(arm or [ARM_EMPTY] * ARMOURY_N)
    while n:
        best = None
        for c, (i, k) in enumerate(h):
            if i and k and _hbase(i, arm) == it and c != skip:
                r = take_rank(i, arm)
                if best is None or r <= best[0]:
                    best = (r, c)
        if best is None:
            break
        c = best[1]
        i, k = h[c]
        t = min(n, k)
        h[c] = (i, k - t) if k > t else (0, 0)
        if not h[c][0] and i >= I_ARMOURY:
            arm[i - I_ARMOURY] = ARM_EMPTY
        n -= t
    return h, arm


def hold_give(h, arm, mask, hdmg, it, n):
    """(REGULUS-SPEC 20.13.1, a talk's `give` of an item) n units granted
    where a BOUGHT one lands (market_take), a unit at a time: a weapon with
    a rack an INSTANCE carrying its first rack (a free armoury entry), else
    the bare item as hold_put puts it. The first unit with no room - no
    usable cell, or no free entry - is LEFT BEHIND with every unit after it.
    -> (the hold, the armoury, units left). The guest's st_hput1 loop"""
    h = list(h)
    arm = list(arm or [ARM_EMPTY] * ARMOURY_N)
    r = first_rack(it)
    while n:
        if hold_put(h, mask, hdmg, it, 1)[1]:
            break
        if r:
            k = next((k for k in range(ARMOURY_N) if not arm[k][0]), None)
            if k is None:
                break
            arm[k] = (ITEMS[it]['part'], 0, 0, r)
            h = hold_put(h, mask, hdmg, I_ARMOURY + k, 1)[0]
        else:
            h = hold_put(h, mask, hdmg, it, 1)[0]
        n -= 1
    return h, arm, n


def hold_room(h, arm, mask, hdmg, it):
    """(REGULUS-SPEC 20.13.1, a talk's `room`) how many units of item `it`
    the hold takes NOW: over the usable cells an empty cell's stack, a cell
    of `it` its room to its stack; a weapon with a rack at most the free
    armoury entries. The guest's st_troom"""
    st = ITEMS[it]['stack']
    cap = sum(st if i == 0 else st - c if i == it else 0
              for k, (i, c) in enumerate(h) if usable(mask, hdmg, k))
    if first_rack(it):
        cap = min(cap, sum(1 for e in (arm or [ARM_EMPTY] * ARMOURY_N) if not e[0]))
    return cap


def hold_mass(h, arm=None):
    return sum(n * item(i, arm)['mass'] for i, n in h if i)


def usable(mask, hdmg, i):
    return bool(mask >> i & 1) and not hdmg >> i & 1


def hold_put(h, mask, hdmg, item, count):
    """Into the hold, the ONE way anything enters it (a pod's pick-up, the
    background, later salvage and trade): first top up the usable cells
    already holding `item`, in index order, to its stack; then the first
    usable EMPTY cells. -> (the new hold, units left over)."""
    h = list(h)
    it = item
    st = 1 if it >= I_ARMOURY else ITEMS[it]['stack']
    for i in range(CELLS):
        if count and usable(mask, hdmg, i) and h[i][0] == it and h[i][1] < st:
            k = min(count, st - h[i][1])
            h[i] = (it, h[i][1] + k)
            count -= k
    for i in range(CELLS):
        if count and usable(mask, hdmg, i) and h[i][0] == 0:
            k = min(count, st)
            h[i] = (it, k)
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
                row.append('%s%d' % (item(h[i][0])['label'], h[i][1]))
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


def breach_pick(mask, hdmg, key, hidden=None):
    """The section a breach takes: the (key mod n)th of the n usable,
    unbreached cells in index order, or None when there are none. `hidden`
    (28.11.9): the PRIESTHOLE's cell, never a candidate"""
    cand = [i for i in range(CELLS) if usable(mask, hdmg, i) and i != hidden]
    return cand[key % len(cand)] if cand else None


def breach_apply(h, mask, ship, hull, hull_max, gseed, jumps, hidden=None):
    """SCR's rule (H-S21), outside the tick: while the ship record's breach
    count is short of breach_due, pick a section, lose what it holds and
    mark it. `ship` a dict with 'brk' and 'hdmg'. -> (hold, ship, losses)."""
    h = list(h)
    ship = dict(ship)
    losses = []
    while ship['brk'] < breach_due(hull, hull_max):
        i = breach_pick(mask, ship['hdmg'], breach_key(gseed, jumps, ship['brk']), hidden)
        ship['brk'] += 1
        if i is None:
            continue
        losses.append((i, h[i][0], h[i][1]))
        h[i] = (0, 0)
        ship['hdmg'] |= 1 << i
    return h, ship, losses


def repair_cost(hull, hull_max, hdmg, hull_cr=REPAIR_HULL_CR, cell_cr=REPAIR_CELL_CR):
    """The whole repair's price: a hull point's and a section's units (a
    station's: price(), 19.18; the flight's FIX line: the base)."""
    return (hull_max - hull) * hull_cr + bin(hdmg).count('1') * cell_cr


def repair(credits, hull, hull_max, ship, hull_cr=REPAIR_HULL_CR, cell_cr=REPAIR_CELL_CR):
    """REPAIR at a station: hull points first, as many as the credits buy;
    then sections, index order, once the hull is whole. The breach count
    re-arms to what the new hull is below. -> (credits, hull, ship)."""
    ship = dict(ship)
    k = min(hull_max - hull, credits // hull_cr)
    credits -= k * hull_cr
    hull += k
    if hull == hull_max:
        for i in range(CELLS):
            if ship['hdmg'] >> i & 1 and credits >= cell_cr:
                credits -= cell_cr
                ship['hdmg'] &= ~(1 << i)
    ship['brk'] = min(ship['brk'], breach_due(hull, hull_max))
    return credits, hull, ship

# ---------------------------------------------------------------------------
# THE SHIP RECORD v3 (run_ship, 32 bytes; REGULUS-SPEC 19.6)
# ---------------------------------------------------------------------------

# THE SHIP RECORD v4, THE FITTED SHIP (run_ship, 40 bytes; REGULUS-SPEC
# 12.7.4, 19.6; RR_ABI 53). Offsets 0..23 are v3's (`ammo` is the RACKS);
# the rest is new: the UTILITY slots, the eight UPGRADE bytes, the two
# RESERVES and the two fuel tanks (F1's: 0 until that wave)
SHIP_FMT = '<BBHHHBBBB6sBBI2s8sHHBB'   # set, class, hull, shield, energy, racks x2,
SHIP_SIZE = 40                         # flares, route, parts, brk, jfuel, hdmg,
assert struct.calcsize(SHIP_FMT) == SHIP_SIZE   # util x2, upg x8, rsv x2, sfuel, and
SH_DRVUP = 39                          # (12.7.5.2) the DRIVE's grades: 'dup'
SH_PARTS, SH_UTIL, SH_UPG, SH_RSV = 12, 24, 26, 34


def ship_pack(d):
    return struct.pack(SHIP_FMT, d['set'], d['cls'], d['hull'], d['shield'], d['energy'], d['ammo'][0],
                       d['ammo'][1], d['flares'], d['route'], bytes(d['parts']), d['brk'],
                       d.get('jfuel', 0), d['hdmg'], bytes(d.get('util', (0, 0))),
                       bytes(d.get('upg', (0,) * 8)), *d.get('rsv', (0, 0)), d.get('sfuel', 0),
                       d.get('dup', 0))


def ship_unpack(b):
    (st, cls, hull, sh, en, a0, a1, fl, rt, parts, brk, jf, hdmg, util, upg, r0, r1, sf,
     dup) = struct.unpack(SHIP_FMT, b)
    return dict(set=st, cls=cls, hull=hull, shield=sh, energy=en, ammo=[a0, a1], flares=fl,
                route=rt, parts=list(parts), brk=brk, hdmg=hdmg, jfuel=jf, util=list(util),
                upg=list(upg), rsv=[r0, r1], sfuel=sf, dup=dup)


def stock_reserves(cls):
    """A fresh ship's RESERVES by mount (plan 10.3): its stock fit's."""
    out = []
    for f in CLASSES[cls]['fit']:
        out.append(reserve(f[0], f[1], f[2]) if f else 0)
    return out


def ship_fresh(cls, parts=(0,) * PART_SLOTS):
    """A new run's ship: the class's stock fit (mounts and utilities 0),
    full, its reserves the stock fit's and its two TANKS full (RR_ABI 72;
    SHL writes both at the first save, sh_ship: the guest's fresh record is
    the zeros of a NEW RUN)."""
    s = stat_of(derive(cls, parts))
    return dict(set=1, cls=cls, hull=s.hull_max, shield=s.shield_max, energy=s.energy_max,
                ammo=[s.w[0].ammo, s.w[1].ammo], flares=s.flares, route=0, parts=list(parts),
                brk=0, hdmg=0, jfuel=JTANK[cls], util=[0, 0], upg=[0] * 8, rsv=stock_reserves(cls),
                sfuel=STANK[cls], dup=0)


# QUICK SKIRMISH's PLAYER TIER (the owner, 2026-12-13: "add a 'tier' to the
# player ship in quick skirmish so I don't have to go all the way there to
# test"; REGULUS-SPEC 18.26.5.1). SETUP's YOU row: T steps 0 (STOCK: no
# record, today's flight) .. SKIRM_TIER_MAX; at grade g SHL's sh_ptfit
# writes this SHIP RECORD into the skirmish's (zeroed) RUN block and FLT's
# fl_shipin derives it as a CONTINUE's - the class's own stock fit with
# EVERY upgrade it can carry at grade g:
#   * each MOUNT the class's stock weapon NAMED (a stock mount's bytes are
#     not read: ship_clean) with the two of its twelve stats combat
#     balance pass 1 measured as moving a fight - RATE and POWER (26.15:
#     RATE3+PWR3 the DPS upgrade; a mount takes two) - and so the weapon's
#     own rack (an upgraded instance's, as a run flies it);
#   * the SHIELD part's two (CAPACITY, REGULATOR), the PLANT's two
#     (OUTPUT, STORE) and the DRIVE's two (TURN, SPEED): a part has two
#     stats, so all of them;
#   * at grade 3 the perk JINK (26.15's evasion x4) in the block's PERK
#     FLAGS, which rd_derive reads.
# The gauges FFFF (fl_shipin takes the least of the saved and the derived:
# the derived ship's, full), the routing BAL, no reserve (a skirmish has no
# run to reload from), no utility but the stock.
SKIRM_TIER_MAX = 5                      # (12.7.5.3: five grades; 3 until 2026-12-14)
SKIRM_WUPS = (UP_RATE, UP_POWER)        # the GUN mount's two (26.15's ranking)
SKIRM_AUPS = (UP_POWER, UP_SEEKER)      # (12.7.5.5, 2026-12-18) the ALT's - its missile takes no RATE;
                                        # SEEKER (to 3) the lock, POWER as before
SKIRM_SUPS = (UPS_CAPACITY, UPS_REGULATOR)
SKIRM_PUPS = (UPP_OUTPUT, UPP_STORE)
SKIRM_JINK = 5                          # the grade that adds JINK (the top: 3 until 12.7.5.3)


def skirm_guns(cls):
    """The record's two mount bytes at a PLAYER TIER: the class's stock
    weapon ids (0 for a mount the class leaves EMPTY: the stock, none) -
    SHL's rrshp_sfit (emit-fence)."""
    return [f[0] if f else 0 for f in CLASSES[cls]['fit']]


def skirm_gunsel(cls):
    """(18.26.5.1's GUN, 2026-12-16) the weapons SETUP's G steps the YOU
    row's GUN mount through after STOCK (0): every weapon mount_ok puts on
    the class's GUN mount - its size or smaller, no missile, no AUTO - but
    the class's own stock gun (that is STOCK). SHL's rrshp_sgun mask."""
    stock = skirm_guns(cls)[PS_GUN]
    return [w for w in range(1, W_N) if mount_ok(cls, PS_GUN, w) and w != stock]


def skirm_fit(cls, grade, gun=0):
    """The SHIP RECORD (ship_unpack's dict, 'jink' the perk) QUICK
    SKIRMISH flies class `cls` at PLAYER TIER `grade` (1..SKIRM_TIER_MAX);
    None at 0 (STOCK: no record - the class's preset) with no GUN chosen.
    `gun` (18.26.5.1's GUN, 2026-12-16: one of skirm_gunsel's, 0 the stock)
    names the GUN mount's weapon (SHL's G, rrshp_sgun); at grade 0 with a gun the ALT mount stays
    the STOCK (byte 0: the class's own rack) and every upgrade byte is its
    stat at grade 0 - nothing, ship_clean's (sh_ptfit writes the same
    words at any grade)."""
    if not grade and not gun:
        return None
    assert 0 <= grade <= SKIRM_TIER_MAX and (not gun or gun in skirm_gunsel(cls))
    w = [s << 4 | min(grade, UP_CAP[s]) for s in SKIRM_WUPS]   # (12.7.5.3: a stat
    a = [s << 4 | min(grade, UP_CAP[s]) for s in SKIRM_AUPS]
    upg = w + a + [s << 4 | min(grade, UPS_CAP[s]) for s in SKIRM_SUPS] + \
        [s << 4 | min(grade, UPP_CAP[s]) for s in SKIRM_PUPS]   # at its cap, never past)
    mounts = skirm_guns(cls)
    if gun:
        mounts[PS_GUN] = gun
    if not grade:
        mounts[PS_ALT] = 0
    return dict(set=1, cls=cls, hull=0xFFFF, shield=0xFFFF, energy=0xFFFF, ammo=[0xFF, 0xFF],
                flares=0xFF, route=0, parts=mounts + [0] * (PART_SLOTS - 2), brk=0,
                hdmg=0, jfuel=0, util=[0, 0], upg=upg, rsv=[0, 0], sfuel=0,
                dup=grade | grade << 4, jink=grade >= SKIRM_JINK)


def skirm_run(cls, grade, run_len=None, gun=0):
    """The skirmish's RUN block as SHL leaves it at Enter: zeroed (sh_runz)
    and, at a PLAYER TIER or a GUN, skirm_fit's record at run_ship and
    JINK's bit at grade SKIRM_JINK (sh_ptfit)."""
    run = bytearray(run_len or run3_at('run_perks') + 4)
    sh = skirm_fit(cls, grade, gun)
    if sh:
        o = run3_at('run_ship')
        run[o:o + SHIP_SIZE] = ship_pack(sh)
        if sh['jink']:
            run[run3_at('run_perks') + PK_JINK // 8] |= 1 << (PK_JINK & 7)
    return bytes(run)


def skirm_problems():
    """The PLAYER TIER's promises (18.26.5.1) -> the failures: every class's
    stock weapons take RATE and POWER (up_fits - so no grade the row
    names is cleaned to nothing), every grade's record survives ship_clean
    whole (but an EMPTY mount's two bytes: the ATLAS's ALT), and each grade turns, runs and holds more shield than the grade
    below it (the stock at 0)."""
    bad = []
    for k in range(CLASS_N):
        for n, wid in enumerate(skirm_guns(k)):
            for s in (SKIRM_WUPS, SKIRM_AUPS)[n]:
                if wid and not up_fits(wid, s):
                    bad.append('%s mount %d: %s does not take %s'
                               % (CLASSES[k]['name'], n, WEAPONS[wid]['label'], UP_NAMES[s]))
        prev = None
        for g in range(SKIRM_TIER_MAX + 1):
            sh = skirm_fit(k, g)
            d = derive_fields(k) if sh is None else stat_of_fields(sh)
            if sh is not None:
                parts, upg, _u = ship_clean(sh)
                want = [0 if j < 4 and not skirm_guns(k)[j // 2] else u
                        for j, u in enumerate(sh['upg'])]
                if upg[:8] != want or parts != sh['parts']:
                    bad.append('%s grade %d: ship_clean drops %s' % (CLASSES[k]['name'], g,
                                                                    upg))
            v = (d['turn_rate'], d['speed_max'], d['shield_max'])
            if prev is not None and not all(a > b or a == 255 for a, b in zip(v, prev)):
                bad.append('%s grade %d: turn/speed/shield %s not past %s'
                           % (CLASSES[k]['name'], g, v, prev))
            prev = v
        for gun in skirm_gunsel(k):      # (18.26.5.1's GUN) each gun G offers
            for g in (0, SKIRM_TIER_MAX):   # is flown, whatever the grade,
                parts, _u, _t = ship_clean(skirm_fit(k, g, gun))    # the ALT
                if parts[:2] != [gun, skirm_guns(k)[PS_ALT] if g else 0]:  # stock at 0
                    bad.append('%s grade %d gun %s: ship_clean flies %s'
                               % (CLASSES[k]['name'], g, WEAPONS[gun]['label'], parts[:2]))
    return bad


def stat_of_fields(sh):
    """A ship record's derived fields (derive_fields of its cleaned fit)."""
    parts, upg, utils = ship_clean(sh)
    return derive_fields(sh['cls'], parts, 0, upg, utils)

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
SL_VER = 22                     # 22: RR_ABI 192 - FIVE UPGRADE GRADES (an upgrade byte's grade 1-3 re-meant: grade 5 the old 3's effect, REGULUS-SPEC 12.7.5.3); 21: RR_ABI 183 - THE REAL PERKS AND UPGRADES (run_perks the PERK FLAGS, the upgrade flags and the tank level; perks_owned re-meant, REGULUS-SPEC 15.10.2); 20: RR_ABI 181 - EACH PRODUCER ITS OWN GOOD (run_mplan 32: the RUN part 912, REGULUS-SPEC 28.18.4); 19: RR_ABI 180 - THE BOARDS' TAKEN ROWS (run_bmask 18: the RUN part 880, REGULUS-SPEC 24.9.1); 18: RR_ABI 179 - THE STATIONS BESIDE A SETTLEMENT (run_mnear 32: the RUN part 862, REGULUS-SPEC 28.17.5); 17: RR_ABI 167 - THE TRADE RECORDS and the stations' kinds (run_trade 64, run_mkind 32: the RUN part 830, REGULUS-SPEC 28.5-28.6); 16: RR_ABI 165 - JUMP FUEL IN UNITS (the ship record's jfuel and the stations' records' nibble in units, REGULUS-SPEC 27.11); 15: RR_ABI 149 - THE TALKS' LASTING COSTS (run_talkx, 4: the tracker, the jammed slots, the debt - the RUN part 734, REGULUS-SPEC 20.16); 14: RR_ABI 138 - MISSIONS (run_msn, 80: the log, standing - the RUN part 730, REGULUS-SPEC 24.3); 13: RR_ABI 130 - WHERE YOU HAVE BEEN per system (run_vmap, 64: the RUN part 650, REGULUS-SPEC 17.12.1.4); 12: RR_ABI 129 - ONE FILE A SLOT (REGULUSn.SAV; the slot byte its file's, not fenced); 11: RR_ABI 114 - THE SITES built (run_sites holds states and run-time records, REGULUS-SPEC 22.4); 10: RR_ABI 113 - INTEL (run_sites' 80 reserved, run_intel, run_mkey: the RUN part 586, the record 1,024 bytes; 9 was the SITES contract's); 8: RR_ABI 110 - the facts of the systems seen (run_facts, 48 bytes); 4: RR_ABI 53 - the ship record v4, the ARMOURY; 5: RR_ABI 88 - its ROUNDS; 6: RR_ABI 89 - NEW RUN's store (15.10); 7: RR_ABI 104 - 36 stations' records, the place, the system's pods
SL_SIZE = 1024                  # (512 until RR_ABI 113)
SLOTS = 9                       # REGULUS1.SAV .. REGULUS9.SAV (19.7.4)
SLOT_FILE = 'REGULUS%d.SAV'
SL_NAME, SL_META, SL_RUN, SL_SUM = 10, 32, 96, 1022
TX_TRACK, TX_JAMSH = 1, 2         # (RR_ABI 149, REGULUS-SPEC 20.16) RRRN_TALKX's
                                  # flags: the tracker, the jammed slots' shift
RUN_SAVED = 912                 # the RUN block's saved part (880 before RR_ABI 181, 862 before RR_ABI 180, 830 before RR_ABI 179, 734 before RR_ABI 167, 730 before RR_ABI 149, 650 before RR_ABI 138, 586 before RR_ABI 130, 410 before RR_ABI 113, 362 before RR_ABI 110, 228 before RR_ABI 53, 260 before 85, 276 before 104)
SS_EMPTY, SS_LIVE, SS_KILLED, SS_WON, SS_FRESH, SS_ABANDONED = range(6)
# THE FUEL ENDINGS (plan 12.2): STRANDED is wave F1's (no jump fuel and none
# for sale where the run is: run_flags' RUNF_STRANDED); ADRIFT F2's (the
# roll's DRIFT, REGULUS-SPEC 17.8.2: run_flags' RUNF_ADRIFT)
SS_STRANDED, SS_ADRIFT = 6, 7
SS_NAMES = ('EMPTY', 'LIVE', 'KILLED', 'WON', 'FRESH', 'ABANDONED', 'STRANDED', 'ADRIFT')
SS_LAST = SS_ADRIFT             # the fence's highest state (F2, RR_ABI 128)
SW_OK, SW_EMPTY, SW_BAD = 0, 1, 2   # a slot's `why`
SW_FILE = 3                     # (19.7.4) the guest's: a file listed, not read
SW_ERR = 4                      # (19.7.4, RR_ABI 197) the guest's: its read failed
RUNF_DEBUG = 8                  # run_flags: begun in debug mode (a locked class passes)
RUNF_ALIVE, RUNF_REGULUS = 1, 2
RUNF_STRANDED = 16             # (F1) the run ended STRANDED: no jump fuel (18.20.1)
RUNF_ADRIFT = 64               # (F2) the run ended ADRIFT: lost in subspace (17.8.2)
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
    m['bg_unlocked'] = 1        # VANCE, met
    m['perk_slots'] = 1         # (SL_VER 6, 15.10) one perk slot at birth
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
        b[SL_RUN:SL_RUN + RUN_SAVED] = bytes(run[:RUN_SAVED])
    struct.pack_into('<H', b, SL_SUM, rol_sum(b, SL_SUM))
    return bytes(b)


def load_slot(b, n):
    """THE FENCE, one record (REGULUS-SPEC 19.7.2): -> (why, record or None).
    All zero is EMPTY; anything refused is BAD and that slot's alone. The
    record's slot byte is NOT compared with n (19.7.4: the slot is its
    FILE's - a file copied from another slot's name is this slot)."""
    b = bytes(b)
    if len(b) != SL_SIZE:
        return SW_BAD, None
    if not any(b):
        return SW_EMPTY, None
    if b[:4] != SL_MAGIC:
        return SW_BAD, None
    ver, slot, state, _fl, size = struct.unpack_from('<BBBBH', b, 4)
    if ver != SL_VER or size != SL_SIZE or not SS_LIVE <= state <= SS_LAST:
        return SW_BAD, None
    if struct.unpack_from('<H', b, SL_SUM)[0] != rol_sum(b, SL_SUM):
        return SW_BAD, None
    meta = meta_unpack(b[SL_META:SL_META + META_SIZE])
    if not meta['unlocked'] & 1 or meta['last_class'] >= CLASS_MAX or meta['last_bg'] >= 16:
        return SW_BAD, None
    run = b[SL_RUN:SL_RUN + RUN_SAVED]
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
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
    if sh['set'] != 1 or sh['cls'] >= CLASS_N:
        return False
    if not (meta['unlocked'] >> sh['cls'] & 1 or flags & RUNF_DEBUG):
        return False
    if sh['route'] >= S.ROUTE_N or sh['brk'] > len(BREACH_AT):
        return False
    for slot, pid in enumerate(sh['parts']):
        if slot in (PS_GUN, PS_ALT):        # (RR_ABI 53: a weapon, mount_ok)
            if pid not in (0, W_EMPTY) and not mount_ok(sh['cls'], slot, pid):
                return False
        elif pid and (pid >= PART_N or PARTS[pid]['slot'] != slot):
            return False
    spare = has_perk(run, PK_SPARE)             # (15.10.3: its second slot)
    for k, uid in enumerate(sh['util']):
        if uid not in (0, U_EMPTY) and not util_ok(sh['cls'], k, uid, spare):
            return False
    mask = fence_mask(sh['cls'])                # (19.4.1: PANNIER's cells too)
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
        if is_msn_item(it):         # (24.12; REGULUS-SPEC 19.7.2, 2026-12-13) a
            if n != 1 or not usable(mask, sh['hdmg'], i):   # MISSION CRATE: one (CRATE's
                return False                                # stack) in a usable cell -
            continue                                        # its log slot is not asked
        if it >= ITEM_N:            # (19.18.5: an UPGRADED INSTANCE, one, whose
            if not (I_ARMOURY <= it < I_ARMOURY + ARMOURY_N and n == 1   # ARMOURY entry
                    and arm_base(armoury_of(run)[it - I_ARMOURY])):     # names a thing)
                return False
            if not usable(mask, sh['hdmg'], i):
                return False
            continue
        if not 1 <= n <= ITEMS[it]['stack'] or not usable(mask, sh['hdmg'], i):
            return False
    return True


def slot_file(n):
    """Slot n's file in SYSTEM\\APPDATA (REGULUS-SPEC 19.7.4)."""
    return SLOT_FILE % n


def load_file(b, n):
    """One slot's FILE as the spine takes it (19.7.4): None (no file) EMPTY;
    not 1,024 bytes BAD (refused unread, from the listing's size); all zero
    BAD (an empty slot has no file); else load_slot's fence."""
    if b is None:
        return SW_EMPTY, None
    b = bytes(b)
    if len(b) != SL_SIZE or not any(b):
        return SW_BAD, None
    return load_slot(b, n)


def load_save(folder):
    """-> nine (why, record), each slot's FILE fenced alone. `folder` is
    {n: bytes} (None: no SYSTEM\\APPDATA - nine EMPTY)."""
    folder = folder or {}
    return [load_file(folder.get(k), k) for k in range(1, SLOTS + 1)]


def delete_slot(folder, n):
    """D, Y: slot n's file deleted (its META goes with it)."""
    f = dict(folder or {})
    f.pop(n, None)
    return f


def put_slot(folder, n, rec):
    """Slot n's file written whole."""
    f = dict(folder or {})
    f[n] = bytes(rec)
    return f


def folder_of(dirpath):
    """{n: bytes} out of a host directory (a SYSTEM/APPDATA copied off a disk)."""
    out = {}
    for n in range(1, SLOTS + 1):
        p = os.path.join(dirpath, slot_file(n))
        if os.path.exists(p):
            out[n] = open(p, 'rb').read()
    return out

# ---------------------------------------------------------------------------
# NEW RUN, the run's end, the box (REGULUS-SPEC 19.6, 19.7)
# ---------------------------------------------------------------------------


def new_run(cls, bg, gseed, meta=None, debug=False, picks=()):
    """NEW RUN (H-S10): -> (galaxy, the RUN block v3 up to run_lane, the home
    system's record). rrgal's head and cache, then the ship record (the
    class's fresh ship, BALANCED, stock parts), the background's credits and
    cargo (hold_put), the arrival's step (the tutorial when META has not
    shown it, else the story), RUNF_DEBUG when begun in debug mode, and
    DOCKED at the home system's first station (run_flags' high byte, RR_ABI
    66: SHL's sh_dock1). Since RR_ABI 104 this is the block once SHL's SET-UP
    has made it, in the run's first frame (sh_nset: RUNF_FRESH cleared) - NO
    SAVE: RUNF_SAVE stands until the run's first save, the launch's, writes
    the slot (new_slot; REGULUS-SPEC 18.22.1)."""
    G = _G()
    old = G.use_run(3)
    try:                                    # (23.18) the pilots KNOWN: META's
        g, blk, rec = G.new_run(gseed, run_known(meta or meta_new(), bg))
    finally:                                # (SHL's sh_ngo, STATE's RRST_NMET)
        G.use_run(old)
    b = bytearray(blk)
    fl, = struct.unpack_from('<H', b, run3_at('run_flags'))
    struct.pack_into('<H', b, run3_at('run_flags'), (fl & ~G.RUNF_FRESH) | (RUNF_DEBUG if debug else 0))
    t = run_start_terms(cls, bg, meta if meta is not None else meta_new(), picks,
                        home_fac=g['nodes'][g['home']]['faction'])
    sh = ship_fresh(cls)
    sh['jfuel'] = t['jfuel']            # (27.5) the jump tank EMPTY (RESERVE CAN: 3)
    sh['util'] = t['utils']                         # (15.10) the perks' utilities,
    sh['hull'] = min(0xFFFF, sh['hull'] + t['hull'])    # their hull and flares
    sh['flares'] = min(255, sh['flares'] + t['flares'])
    b[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE] = ship_pack(sh)
    bgd = BACKGROUNDS[bg]
    struct.pack_into('<I', b, run3_at('run_credits'), t['credits'])
    b[run3_at('run_perks'):run3_at('run_perks') + 4] = t['perks']
    if t['stand'] and 1 <= t['stand'][0] <= 6:      # (15.10.3) FRIENDS IN PORT
        o = run3_at('run_msn') + 70 + t['stand'][0] - 1
        v = b[o] - 256 if b[o] & 0x80 else b[o]
        b[o] = max(-16, min(15, v + t['stand'][1])) & 255
    b[run3_at('run_bg')] = bg
    seen = meta is not None and meta['mflags'] & MF_TUTOR
    b[run3_at('run_intro')] = INTRO_STORY if seen else INTRO_TUTOR
    h = hold_empty()
    for item, n in bgd['cargo']:
        h, left = hold_put(h, CLASSES[cls]['mask'], 0, item, n)
    b[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS] = hold_bytes(h)
    b[run3_at('run_flags') + 1] = first_station(rec) + 1    # DOCKED (RR_ABI 72)
    end_given(b)
    return g, bytes(b), rec


END_PEND0, END_PENDH = 27, 0    # (25.4, 23.19.3) rrenc's PEND0 / PEND_HDR (rrabi RRE_PEND0/H)
END_SLOT, END_ML = 6, 10        # the log's slot 6, an entry's bytes
MLS_ANY, ML_NOLIM, RRMG_EGIVEN = 0x80, 0xFF, 1


def end_given(b):
    """(REGULUS-SPEC 25.4) SHL's sh_runtk, a run's frame once the galaxy is
    made: the END MISSION given - log slot 6 the run's card's set (27 +
    run_bg), its header at pool index 7, step 1 ANY at REGULUS, no lanes, no
    pay; run_msn's MFLAGS bit 0 - once (a bytearray RUN block, in place)"""
    m = run3_at('run_msn')
    g = run3_at('run_gal')
    if not b[g] or b[m + 76] & RRMG_EGIVEN:
        return b
    b[m + 76] |= RRMG_EGIVEN
    reg = b[g + 2]
    b[m + END_SLOT * END_ML:m + (END_SLOT + 1) * END_ML] = bytes(
        [END_PEND0 + b[run3_at('run_bg')], END_PENDH, MLS_ANY | 1, reg, 0xFF, reg, 0, ML_NOLIM, 0, 0])
    return b


G_RUNF_SAVE = 4         # rrgal.RUNF_SAVE: NEW RUN's slot owed its first save (RR_ABI 104)
RUN_DOCK = 1            # run_flags' HIGH BYTE (RR_ABI 72, REGULUS-SPEC 18.22):
                        # the station's POI + 1 the run is docked at, 0 in flight


def first_station(sysb):
    """A system record's first STATION's POI, or -1 (sh_dock1, st_srec)."""
    n = sysb[3]
    for i in range(n):
        if sysb[16 + 16 * i + 5] == S.K_STATION:
            return i
    return -1


def node_name(blk):
    at = run3_at('run_names') + 8 * blk[run3_at('run_node')]
    return bytes(blk[at:at + 8])


def new_slot(n, cls, bg, gseed, meta=None, debug=False, picks=()):
    """NEW RUN's commit (H-S2, H-S10): the slot written FRESH->LIVE in one:
    META (a new pilot's, or the slot's) with the tutorial marked seen, the
    class and background remembered, and the new run - by the run's FIRST
    save (the launch's since RR_ABI 104), which clears RUNF_SAVE as it
    writes. -> (record, block)."""
    meta = dict(meta) if meta else meta_new()
    g, blk, _ = new_run(cls, bg, gseed, meta, debug, picks)
    blk = bytearray(blk)                    # (RR_ABI 104: the first save clears
    blk[run3_at('run_flags')] &= ~G_RUNF_SAVE & 0xFF   # RUNF_SAVE as it writes)
    blk = bytes(blk)
    meta['mflags'] |= MF_TUTOR
    meta['last_class'], meta['last_bg'] = cls, bg
    return slot_bytes(n, SS_LIVE, meta, blk, node_name(blk)), blk


def run_end(rec, how):
    """The end of a LIVE run (death, REGULUS, ABANDON RUN): its award paid
    into the slot's META (rrgal.meta_award: today's rule), counted, the
    state set. An abandoned run pays as a death (H-S4). -> a slot record."""
    G = _G()
    assert rec['state'] == SS_LIVE and how in (SS_KILLED, SS_WON, SS_ABANDONED, SS_STRANDED, SS_ADRIFT)
    b = bytearray(rec['run'])
    fl, = struct.unpack_from('<H', b, run3_at('run_flags'))
    fl = ((fl & ~RUNF_ALIVE) | (RUNF_REGULUS if how == SS_WON else 0)
          | (RUNF_STRANDED if how == SS_STRANDED else 0) | (RUNF_ADRIFT if how == SS_ADRIFT else 0))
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
    key = {SS_KILLED: 'deaths', SS_WON: 'wins', SS_ABANDONED: 'abandons',
           SS_STRANDED: 'deaths', SS_ADRIFT: 'deaths'}[how]  # (both pay as a death: 12.2)
    m[key] = min(0xFFFF, m[key] + 1)
    m['best_sys'] = max(m['best_sys'], bin(vis).count('1'))
    m['best_jumps'] = max(m['best_jumps'], jumps)
    m['last'] = a
    m['bg_unlocked'] |= b[run3_at('run_pmeet')]     # (23.18) THE PILOTS MET: any end
    return slot_bytes(rec['slot'], how, m, bytes(b), rec['name'])


BOX_W = 19              # the box's lines, cells at most (the front screen's
                        # left column: 20 with its margin, REGULUS-SPEC 19.7.1)


def box_lines(n, why, rec, fwhy=0):
    """The front screen's SLOT box (H-S1, as built in H1): four lines of at
    most BOX_W cells - the slot; the pilot's state; for a LIVE run its lanes
    and class, else the ships unlocked; the CROWNS. `fwhy` the FILE's
    (rrgal RW_*), unused since RR_ABI 197: a slot whose read failed is
    SW_ERR, SAVE NOT READ."""
    head = 'SLOT %d' % n
    if why in (SW_BAD, SW_ERR):
        return [head, 'SAVE NOT READ' if why == SW_ERR else 'SLOT DAMAGED', '', '']
    if why == SW_EMPTY:
        return [head, 'EMPTY', '', '']
    m = rec['meta']
    cur = '%s %d' % (CURRENCY, m['pts'])
    st = rec['state']
    if st == SS_LIVE:
        jumps, = struct.unpack_from('<H', rec['run'], run3_at('run_jumps'))
        sh = ship_unpack(rec['run'][run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
        line = 'RUN AT %s' % rec['name'].rstrip(b'\0').decode('latin-1')
        third = 'JUMPS %d  %s' % (jumps, CLASS_NAMES[sh['cls']])
    else:
        line = 'NEW PILOT' if st == SS_FRESH else 'LAST RUN: ' + {
            SS_KILLED: 'KILLED', SS_WON: 'REGULUS', SS_ABANDONED: 'ABANDONED',
            SS_STRANDED: 'STRANDED', SS_ADRIFT: 'ADRIFT'}[st]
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
PANEL_LINES = {'lo': 14, 'herc': 24}    # the panel's text rows (REGULUS-SPEC
                        # 19.14.5: from y 11 / 14 under the title's rule, a
                        # blank row over the view's foot)
# THE PAGES (REGULUS-SPEC 19.13.1; Wave H7: rrstnpg.inc, NORMATIVE for the
# rows): the TUTORIAL (TUTOR, its PAGE entries) and the BACKSTORY talk (STORY,
# TALK id = background << 4 | step) in the whole view - row 0 ' ' and the
# title, row 1 blank; the talk's BAND (rows 2 .. 2 + PAGE_BOX[form][1]) holds
# the speaker's box and a blank under it; then the paragraphs' lines at the
# indent (1, Hercules 2) in the form's width (rrtext's narrow / wide), a blank
# between paragraphs, after the last a blank and '> ' + the first option.
PAGE_ROWS = {'lo': 16, 'herc': 26}      # the view's text rows (the detail row + 1)
PAGE_BOX = {'lo': (4, 4), 'herc': (8, 6)}   # the speaker's box: cells, rows
PAGE_TOP = {'lo': 1, 'herc': 2}         # the TUTORIAL's blank rows above its title
                                        # (the owner, 2026-12-08: clear of the view's
                                        # top edge; STN's st_pwide, REGULUS-SPEC 19.13.1)
PAGE_BODY = {f: PAGE_ROWS[f] - PAGE_TOP[f] - 3 for f in PAGE_ROWS}  # its body rows (and
                                        # a blank row under them, clear of the bottom edge)
PAGE_FOOT = {'help': 'ENTER:NEXT ESC:BACK', 'last': 'ENTER:DONE ESC:BACK',
             'talk': 'ENTER:ON  ESC:SKIP'}
INTRO_KEYS = {1: 'help', 2: 'talk'}     # the RUN block's run_intro: what a
                                        # station's arrival opens first


def page_rows(kind, n, bg=0, form='lo', attrs=False):
    """-> (rows, nn, box): the page's text rows as the card shows them (each
    a string, trailing blanks dropped: STN's st_plen is its length), the
    group's pages, and the box (None, or (side, portrait?) - side 0 the
    left, the player's; a portrait when the entry's pic is a face, else the
    framed placeholder at the right). attrs: a fourth, each row's cells in
    the LABEL role (the title's, a controls list's keys: 19.13.1)"""
    import rrtext as T
    if kind == 'talk':                  # THE BACKSTORY on the CONVERSATION
        import rrtalk                   # engine (REGULUS-SPEC 20): step n is
        nodes = rrtalk.topic_nodes()    # the talk's n'th node; its page is
        st = rrtalk.START('STORY%d' % bg)   # rrtalk.page's
        ids, k = [st], st
        while True:
            nxt = nodes[k]['choices'][0][2]
            if nxt == rrtalk.END:
                break
            ids.append(nxt)
            k = nxt
        if n >= len(ids):
            return [''] * PAGE_ROWS[form], len(ids), None
        nd = nodes[ids[n]]
        rows, side, _l, _c = rrtalk.page(nd, form, rrtalk.ctx_new())
        return rows, len(ids), (None if side is None else (side, nd['pic'] == rrtalk.PIC_FACE))
    name = 'TUTOR'
    t = T.unpack_topic(T.topic_bytes(name))
    ids = sorted(i for (k, i) in t['entries'] if k == 1 and
                 (kind == 'help' or i >> 4 == bg))
    want = n if kind == 'help' else bg << 4 | n
    e = t['entries'].get((1, want))
    wide = form == 'herc'
    ind = 2 if wide else 1
    cells = VIEW_TEXT[form]['title']
    rows = [''] * PAGE_ROWS[form]
    box = None
    labs = [set() for _ in rows]
    if e is None:
        return (rows, len(ids), box, labs) if attrs else (rows, len(ids), box)
    top = PAGE_TOP[form] if kind == 'help' else 0
    rows[top] = (' ' + e['title'])[:cells]
    labs[top] = set(range(1, len(rows[top])))
    body = top + 2
    if kind == 'talk':
        box = (e['picid'] & 1, True) if e['pic'] == T.PIC_FACE else (1, False)
        body = 2 + PAGE_BOX[form][1] + 1
    lines, lk = [], []
    for k, p in enumerate(e['paras']):
        if k:
            lines.append('')
            lk.append(set())
        at = 0                              # (the paragraph's cells: a KEY
        for ln in p[2 if wide else 1]:      # cell's place, at the indent)
            lines.append((' ' * ind + ln) if ln else '')
            lk.append({c - at + ind for c in e['keys'][k] if at <= c < at + len(ln)})
            at += len(ln) + 1
    if e['opts']:
        lines += ['', (' ' * ind + '> ' + e['opts'][0][0])[:cells - 1]]
        lk += [set(), set()]
    for k, ln in enumerate(lines):
        if body + k < len(rows):
            rows[body + k] = ln
            labs[body + k] = lk[k]
    return (rows, len(ids), box, labs) if attrs else (rows, len(ids), box)


KIND_WORD = {S.WK_NONE: '', S.WK_BEAM: 'BEAM', S.WK_BOLT: 'BOLT', S.WK_MSL: 'MSL'}  # by ENGINE
                        # kind (a GUN reads BEAM until the PARTS wave names weapons, A4)
TABS = ('HOLD', 'SHIP', 'PARTS')        # H-S23: the title row's tab strip
TAB_AT = ((1, 5), (7, 11), (13, 18))    # ...each tab's cells [a, b)
# THE STATION MENU (REGULUS-SPEC 19.18): the approved concept's entries and
# REFUEL (WEAPONS-PLAN 12.2) - each live or GREYED with a FACT (CLAUDE.md,
# SPEC.md 47: grey a fact, never a guess): stn_entry
STN_MENU = ('BUY', 'SELL', 'REPAIR', 'REARM', 'REFUEL', 'OUTFIT', 'MISSIONS', 'LEAVE')
M_BUY, M_SELL, M_REPAIR, M_REARM, M_REFUEL, M_OUTFIT, M_MISSIONS, M_LEAVE = range(8)
STN_FOOT = 'ENTER:CHOOSE ESC:OUT'       # the cockpit's foot strip, 20 cells
INV_FOOT = 'ENTER:INFO E:EJECT'        # (19.18.14, 19.12.2: Enter, the item's popup)
SELL_FOOT = 'ENTER:INFO ESC:MENU'       # (the popup's own Enter sells there)
TAB_FOOT = 'TAB I:OUT'                  # SHIP: nothing to eject
PARTS_FOOT = 'ENTER:INFO TAB I:OUT'     # PARTS: the arrows pick a slot
POP_SELL_FOOT = '<>:QTY ENTER:SELL'     # the popup up on SELL's grid (19.18.15: its quantity)
ARM_FOOT = '<>:QTY ENTER:REARM'         # the menu's cursor on a live REARM (19.18.15)
FOOT_W = 20


BACK_FOOT = (None, 'B:ASK AROUND', 'B:BACK ROOM')    # (the owner, 2026-12-12) B's hint


def foot(station=False, focus=False, tab=0, pop=False, arm=False, broom=0):
    """The cockpit's foot strip while STN is up: its key line, centred in
    FOOT_W cells - E:EJECT on the inventory's HOLD tab only; the popup's
    own while it is up (19.18.14); the menu's on a live REARM (`arm`,
    19.18.15); else at the menu B's HINT (`broom`, back_hint: 1 ASK AROUND,
    2 an open BACK ROOM - the owner's ruling of 2026-12-12, put inverted)."""
    t = (SELL_FOOT if focus else (ARM_FOOT if arm else (BACK_FOOT[broom] if broom in (1, 2) else STN_FOOT))) \
        if station else (INV_FOOT, TAB_FOOT, PARTS_FOOT)[tab]
    if pop:
        t = POP_SELL_FOOT if station else POP_FOOT
    a = (FOOT_W - len(t)) // 2
    return (' ' * a + t).ljust(FOOT_W)


def armour_pct(armour):
    return armour * 100 // 256


def fit_view(cls, parts, upg=(0,) * 8):
    """The fitted ship as the screens read it: (dict, mass) - fitted()'s
    armour clamped to ARMOUR_MAX (the derivation's step 3)."""
    d, mass = fitted(cls, parts, upg)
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
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
    return dict(ship=sh, cls=sh['cls'], talkx=run_talkx(run), spare=has_perk(run, PK_SPARE),
                hold=hold_of(run[run3_at('run_hold'):run3_at('run_hold') + 2 * CELLS]),
                credits=struct.unpack_from('<I', run, run3_at('run_credits'))[0],
                gseed=struct.unpack_from('<H', run, run3_at('run_gseed'))[0],
                jumps=struct.unpack_from('<H', run, run3_at('run_jumps'))[0],
                kills=struct.unpack_from('<H', run, run3_at('run_kills'))[0], arm=armoury_of(run))


def inv_panel(v, form='lo'):
    """THE SHIP STATUS PANEL (H-S18), the left quarter: ONE panel for the
    HOLD, SHIP and PARTS tabs (a Tab never redraws it). A line a text row,
    PANEL_LINES of them (the rest blank): the NAME PLATE (the class,
    inverted: inv -3), the role, ARM (the fitted ship's armour: fit_view, the
    SHIP tab's own figure), PWR (the live routing's letter inverted), HULL,
    FIX (the full repair's price), DRV, SPD/TRN (warning ink when the cargo
    costs), GUN, ALT and FLR; then (RR_ABI 149, REGULUS-SPEC 20.16, the
    owner's) the talks' lasting costs while they are on, in warning ink: TRK
    ON (a tracker, 20.16.1) and JAM and the first jammed slot's utility - its
    label (lo), its name (Hercules) - (20.16.2), each line blank when off.
    The credits and the cargo are the cockpit's top strip's; RUN, JUMPS and
    KILLS are SHIP's detail line."""
    w = VIEW_TEXT[form]['panel']
    sh, k = v['ship'], v['cls']
    c = CLASSES[k]
    d, mass = fit_view(k, sh['parts'], sh['upg'])
    cargo = hold_mass(v['hold'], v.get('arm'))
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
         _line('GUN', mount_word(v, PS_GUN, form), w=w),
         _line('ALT', mount_word(v, PS_ALT, form), w=w),
         _line('FLR', '%d' % sh['flares'], w=w)]
    tx = v.get('talkx', 0)
    L.append(_line('TRK', 'ON', w=w, warn=True) if tx & TX_TRACK else _line('', '', 'L', w))
    j = tx >> TX_JAMSH & 3
    u = util_now(v, 0 if j & 1 else 1) if j else 0     # (none flown: blank -
    if u:                                               # a hostile save's bits)
        it = ITEMS[util_item(u)]
        L.append(_line('JAM', it['name' if form == 'herc' else 'label'], w=w, warn=True))
    return L + [_line('', '', 'L', w)] * (PANEL_LINES[form] - len(L))


def drv_sec(drive):
    """A drive's spool in seconds, a place of tenths (the guest's st_dsec)."""
    return '%d.%dS' % divmod((drive * 1000 + 1820) // 3641, 10)


def drive_secs(d):
    return drv_sec(d['drive'])


def mount_now(v, n):
    """Mount n as the ship record names it (mount_fit: 0 the class's stock,
    its own upgrades and rack) -> (weapon, its two upgrades, its rack's
    full) or None (empty)."""
    sh = v['ship']
    f = mount_fit(v['cls'], n, sh['parts'][n], sh['upg'][2 * n:2 * n + 2])
    if f is None or not f[0] or f[0] >= W_N:
        return None
    return f[0], tuple(f[1]), WEAPONS[f[0]]['rack'] if f[2] is None else f[2]


def util_now(v, k):
    """Utility slot k: its utility's id (the class's stock for 0), 0 none."""
    u = v['ship']['util'][k]
    if u == 0:
        u = CLASSES[v['cls']]['util'][k]
    return u if 0 < u < U_N else 0


def mount_word(v, n, form='lo'):
    """The panel's GUN or ALT (19.18.5): the weapon's LABEL (lo) or NAME
    (Hercules); a mount with a rack its RESERVE after it (2026-12-16, the
    owner: what refills the rack when a fight ends; the rack itself is the
    cockpit's TS_AMMO), '+n' - on 320 pixels the reserve alone past the
    field's five cells (LRC+4, +720), on Hercules the LABEL for the NAME
    past ten (LURCHER+4, THR+720); NONE for an empty mount."""
    f = mount_now(v, n)
    if f is None:
        return 'NONE'
    r = WEAPONS[f[0]]
    rs = '+%d' % v['ship']['rsv'][n] if f[2] else ''
    if form == 'herc':
        t = r['name'] + rs
        return t if len(t) <= 10 else r['label'] + rs
    t = r['label'] + rs
    return t if len(t) <= 5 else rs


def alt_word(v):
    """The ALT mount: its kind, a missile's with its rounds (MSLn, Mnn)."""
    sh = v['ship']
    alt = fit_view(v['cls'], sh['parts'])[0]['w'][1]
    if S.wk(alt) == S.WK_MSL:
        n = sh['ammo'][1]
        return ('MSL%d' % n) if n < 10 else ('M%d' % n)
    return KIND_WORD[S.wk(alt)]


def inv_title(v, tab=0, form='lo', station=False):
    """The view's row 0: the tab strip (or STATION) at the left, the class
    and HOLD n/m right-aligned. -> (text, (a, b) the cells shown un-inverted:
    the tab in front, or None)."""
    w = VIEW_TEXT[form]['title']
    used, cap = hold_counts(v['hold'], vmask(v), v['ship']['hdmg'])
    left = ' STATION' if station else ' HOLD  SHIP  PARTS'
    right = ''
    if station or tab == 0:     # the HOLD's load (the cockpit strip's CGO
        right = '%d/%d %dT ' % (used, cap, hold_mass(v['hold'], v.get('arm')))  # will be fuel)
    return left + right.rjust(w - len(left)), None if station else TAB_AT[tab]


def inv_cell(v, i):
    """A hold cell's two 3-character lines and its kind (H-S18, H-S21):
    'void' outside the mask (not drawn), 'dmg' breached (a hatch), 'empty',
    'item', 'msn' (mission cargo: the mission ink)."""
    mask = vmask(v)
    if not mask >> i & 1:
        return ('', '', 'void')
    if v['ship']['hdmg'] >> i & 1:
        return ('DMG', '   ', 'dmg')
    it, n = v['hold'][i]
    if not it:
        return (' - ', '   ', 'empty')
    x = item(it, v.get('arm'))
    return (x['label'], '%3d' % n, 'msn' if x['flags'] & ITF_MISSION else 'item')


def inv_detail(v, i, form='lo'):
    """The detail line under the grid for the cursor's cell (19.14), a
    cell in from the panel's edge."""
    w = VIEW_TEXT[form]['detail']
    kind = inv_cell(v, i)[2]
    right = ''
    if kind == 'dmg':
        t = 'BREACHED: REPAIR IT'
    else:
        hid = hidden_of(v['cls'], v['ship']['util'])    # (28.11.10) HIDDEN on the
        if hid is not None:                             # hidden cell, H:HIDE on any
            right = 'HIDDEN' if i == hid else '' if kind == 'empty' else 'H:HIDE'   # other holding
        if kind == 'empty':
            t = 'EMPTY'
        else:
            it, n = v['hold'][i]
            x = item(it, v.get('arm'))
            tail = ('MISSION' if x['flags'] & ITF_MISSION else 'KEEP' if x['flags'] & ITF_KEEP
                    else '%dCR' % (n * x['value']))
            t = '%d %s %dT %s' % (n, x['name'], n * x['mass'], tail)
    return _pl((' ' + t)[:w], right, w).ljust(w)


def inv_eject_ask(v, i, second=False, form='lo'):
    """E's confirmations (H-S19): `EJECT n LBL? Y/N`, then for mission
    cargo or a KEEP item a second (the owner: a mission dump cancels it)."""
    w = VIEW_TEXT[form]['detail']
    it, n = v['hold'][i]
    x = item(it, v.get('arm'))
    if not second:
        t = 'EJECT %d %s? Y/N' % (n, x['label'])
    elif x['flags'] & ITF_MISSION:
        t = 'CANCELS ITS MISSION! Y/N'
    else:
        t = 'IT IS YOURS. EJECT? Y/N'
    return (' ' + t)[:w].ljust(w)


def eject_needs_second(it):
    return bool(item(it)['flags'] & (ITF_MISSION | ITF_KEEP))


def inv_refused(why, form='lo'):
    return (' ' + why)[:VIEW_TEXT[form]['detail']].ljust(VIEW_TEXT[form]['detail'])


def inv_ejected(n, it, form='lo', arm=None):
    return (' EJECTED %d %s' % (n, item(it, arm)['label']))[:VIEW_TEXT[form]['detail']].ljust(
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


# ---------------------------------------------------------------------------
# THE PODS IN THE WORLD (Wave H6, REGULUS-SPEC 19.10; RR_ABI 73, RR_SIMVER 33)
# ---------------------------------------------------------------------------
# A pod is an area thing (rrsim TK_POD). An EJECT's pod carries its loot
# GROUP in tloot (1..15: the records LIVE | POD with that group); a KILL's
# pod (rrsim.kill_pod: a field born with TF_CARGO) carries LOOT_KILL and the
# field's tseed, and what it holds is kill_cargo(tseed) - no loot record, no
# draw: a pure function of the block.
LOOT_KILL = 0x80
LOOT_FUEL = S.LOOT_FUEL     # (19.10.7) a FUEL POD: tseed its units of sub fuel
KILL_ITEMS = (I_ORE, I_FOOD, I_MEDICINE, I_ORE, I_MACHINES, I_FOOD, I_LUXURIES, I_SCRAP)
# (REGULUS-SPEC 22.15.8, the owner, 2026-12-11) A CIVIL SHIP'S KILL is GOOD
# loot: its pod's tloot carries LOOT_CIVIL (FLT's kill_pod, the spawn's
# SPAWN_CIVIL in edisp) and its cargo is out of CIVIL_KILL_ITEMS - a
# trader's hold, not a raider's - with CIVIL_MORE units more (a stack at
# most). The knobs: the table and the count. Standing pays for it (rrsite
# civil_kill).
LOOT_CIVIL = S.LOOT_CIVIL   # 0x08: a kill tloot's bit 3 (the tier is bits 0-2)
CIVIL_KILL_ITEMS = (I_MEDICINE, I_LUXURIES, I_MACHINES, I_CIRCUITS,
                    I_MEDICINE, I_LUXURIES, I_BOOTLEG, I_MACHINES)
CIVIL_MORE = 1
PK_TAKEN, PK_PART, PK_FULL = 1, 2, 3     # a pick-up's answer: all, some, none


# THE KILL'S DROP (A5, RR_SIMVER 36; REGULUS-SPEC 19.10.3; plan 3.3 and the
# owner's #2 of section 10): a kill's pod carries the TIER it died at (tloot
# LOOT_KILL | tier, FLT's kill_pod) and its hull's model (tsrc), and what it
# holds is still a pure function of the pod, worked out outside the tick: d
# = (tseed >> 5) & 31 - SCEPTRE at tier SCEPTRE_TIER or more when d is 31 (1
# in 32), else ONE THING THE DEAD SHIP CARRIES when d < DROP_CH[tier]
# (19.10.3.2; until 2026-12-14 DROP_CH0 4 + ((tier + 1) >> 1): 1 in 8 at
# tier 0, 1 in 4 at 7 - plan 3.3's proposal), else the
# cargo as before. The things are its two weapons (enemy_fit at its tier)
# and, from the tier it is fitted, its utility (ENEMY_UTIL: since
# 2026-12-09, 19.10.3.1) - candidate (tseed >> 10) mod their number, so a
# ship with no utility drops as it always did (mod 2 is bit 10). No enemy
# carries a PART. The loot-only weapons (SCEPTRE; THRESHER, WARDEN, ROOK,
# PALL, STARLING from the tiers that carry them) and MANTLE enter a run
# this way.
# (REGULUS-SPEC 19.10.3.2, round 4 of docs/plans/completed/REGULUS-CREDITS-PLAN.md,
# 2026-12-14) BY TIER: the drop's chance in 32 (DROP_CH, d < it) and the
# cargo's count mask (KILL_MASK: 1 + ((tseed >> 3) & it) units) - the late
# pods scaled back, the early ones as they were (the owner: "scaling back
# the later pods makes more sense than the already somewhat scarce early
# pods"). Until 2026-12-14: DROP_CH0 4 + ((tier + 1) >> 1) = 4..8, and 3
# at every tier. ONE table in the guest (rl_kdch: db chance << 2 | mask)
# (REGULUS-SPEC 19.10.3.4, 2026-12-20; the owner: "later tiers kills are more
# rare seems backwards; moreso as that is the only way to get some of the
# super weapons" - 1-2 a straight, fully explored run) the chance RISES with
# the tier again; 19.10.3.2's (4, 4, 4, 3, 2, 2, 1, 1) gave none in four runs.
# KILL_MASK (the cargo's count, the income cut) is unchanged
DROP_CH = (4, 4, 5, 5, 6, 6, 7, 7)
KILL_MASK = (3, 3, 3, 1, 1, 1, 0, 0)
assert len(DROP_CH) == len(KILL_MASK) == 8 and max(DROP_CH) < 32 and all(m in (0, 1, 3) for m in KILL_MASK)
SCEPTRE_TIER = 5
DROP_RULE = True        # (a red arm's switch)
# THE RARES' DROP (REGULUS-SPEC 19.10.3.3, RR_SIMVER 85; the owner, 2026-12-18:
# "CORONA and LODESTONE become RARE LOOT"): at tier RARE_TIER or more, d
# RARE_D (the value beside SCEPTRE's 31, which no tier's DROP_CH reaches)
# and (tseed >> 11) & RARE_MASK 0, a kill's pod holds RARE_DROP[(tseed >>
# 10) & 1] - CORONA or LODESTONE, each 1 in 32 x (RARE_MASK + 1) x 2 a kill.
# The bits are the cargo's and the candidate's, free in this branch
RARE_TIER = 5
RARE_D = 30
RARE_MASK = 1
RARE_DROP = (W_CORONA, W_LODESTONE)
RARE_RULE = True        # (a red arm's switch: the rares not dropped)
assert all(DROP_CH[t] <= RARE_D < 31 for t in range(RARE_TIER, 8)) and RARE_MASK < 32
_MODEL_ROW = {S.ENEMY_SHIPS[n]['model']: i for i, n in enumerate(S.SHIP_NAMES)}


def kill_things(e, tier):
    """What enemy row e carries at `tier`, its kill pod's candidates in
    order: its two weapons' items (0 for an empty mount), then its
    utility's when it has one (19.10.3.1)."""
    out = [weapon_item(w) if w else 0 for w, _o, _r in enemy_fit(e, tier)]
    u = enemy_util_id(e, tier)
    return out + ([util_item(u)] if u else [])


def kill_drop(tsrc, tier, tseed):
    """The ITEM a kill's pod holds instead of cargo (a weapon's or, since
    19.10.3.1, a utility's), or 0 (the cargo)."""
    if not DROP_RULE:
        return 0
    d = (tseed >> 5) & 31
    if tier >= SCEPTRE_TIER and d == 31:
        return weapon_item(W_SCEPTRE)
    if RARE_RULE and tier >= RARE_TIER and d == RARE_D and not (tseed >> 11) & RARE_MASK:
        return weapon_item(RARE_DROP[(tseed >> 10) & 1])
    e = _MODEL_ROW.get(tsrc)
    if e is None or d >= DROP_CH[tier & 7]:
        return 0
    c = kill_things(e, tier) if UTIL_DROP else kill_things(e, tier)[:2]
    return c[(tseed >> 10) % len(c)]


UTIL_DROP = True        # (a red arm's switch: the utility left out)


def kill_cargo(tseed, tloot=LOOT_KILL, tsrc=None):
    """A kill's pod's cargo: the thing it drops when it drops one
    (kill_drop: the pod's model `tsrc` and tier, tloot's low bits), else
    (item, count) by its tseed - KILL_ITEMS[tseed & 7], 1 + ((tseed >> 3) &
    KILL_MASK[tier]) units (a stack at most; the mask 3 to tier 2, 1 at 3-5,
    0 at 6-7 - 19.10.3.2); a CIVIL kill's (tloot LOOT_CIVIL, 22.15.8)
    CIVIL_KILL_ITEMS[tseed & 7] and CIVIL_MORE units more."""
    if tsrc is not None:
        w = kill_drop(tsrc, tloot & 7, tseed)
        if w:
            return w, 1
    civ = tloot & LOOT_KILL and tloot & LOOT_CIVIL
    it = (CIVIL_KILL_ITEMS if civ else KILL_ITEMS)[tseed & 7]
    return it, min(ITEMS[it]['stack'], 1 + (tseed >> 3 & KILL_MASK[tloot & 7]) + (CIVIL_MORE if civ else 0))


def pod_stacks(run, tloot, tseed, tsrc=None):
    """What a pod holds: [(loot record index or None, item, count)] - a
    kill's one stack; an eject's the LIVE records of its group in index
    order."""
    if tloot & LOOT_KILL:               # (A5: LOOT_KILL | the tier)
        return [(None,) + kill_cargo(tseed, tloot, tsrc)]
    if tloot == LOOT_FUEL:              # (19.10.7) fuel: no cargo, no record
        return []
    lo = run3_at('run_loot')
    out = []
    for k in range(LOOT_N):
        r = run[lo + 4 * k:lo + 4 * k + 4]
        if r[3] & LF_LIVE and r[3] & LF_POD and r[3] >> LF_GSH == tloot and r[1]:
            out.append((k, r[1], r[2]))
    return out


def pod_take(run, tloot, tseed, tsrc=None):
    """THE PICK-UP (SPEC 19.10, H-S20; SCR's, outside the tick): the pod's
    stacks into the hold by hold_put, ONE STACK AT A TIME and only WHOLE - a
    stack that does not fit stays (a partial take leaves the rest in the
    pod). A record taken is freed (all four bytes 0). -> (the new saved
    part, PK_TAKEN (all of it: the pod is gone, RRSL_PICK) | PK_PART (some:
    HOLD FULL, the pod stays) | PK_FULL (none: HOLD FULL, nothing
    changes), [(item, count) taken])."""
    b = bytearray(run)
    sh = run3_at('run_ship')
    cls, hdmg = b[sh + 1], struct.unpack_from('<I', b, sh + 20)[0]
    mask = run_mask(b)
    hb = run3_at('run_hold')
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(CELLS)]
    lo = run3_at('run_loot')
    stacks = pod_stacks(run, tloot, tseed, tsrc)
    took = []
    for k, it, n in stacks:
        h2, left = hold_put(h, mask, hdmg, it, n)
        if left:
            continue
        h = h2
        took.append((it, n))
        if k is not None:
            b[lo + 4 * k:lo + 4 * k + 4] = bytes(4)
    if not took:
        return bytes(run), PK_FULL, []
    for i in range(CELLS):
        b[hb + 2 * i], b[hb + 2 * i + 1] = h[i]
    return bytes(b), (PK_TAKEN if len(took) == len(stacks) else PK_PART), took


def fuel_take(units, sfuel, scap):
    """A FUEL POD's PICK-UP (19.10.7; SCR's nv_ptake, outside the tick): its
    answer by the sub TANK - room = scap - sfuel. -> (RRSL_PICK asked, the
    note): room 0 - nothing, SUB TANK FULL (the pod stays); room for all of
    it - the pick, FUEL RECOVERED; for part - the pick, SUB TANK FULL (the
    tick's rrsim.pod_pick leaves the rest in the pod). No RRSL_PSTAT: the
    hold is not touched."""
    import rrnav as N_
    room = max(0, scap - sfuel)
    if not room:
        return False, N_.RF_TFULL
    return True, (N_.RF_PFUEL if units <= room else N_.RF_TFULL)


def pod_due(thing, speed, contact):
    """Whether SCR takes this pod now: a TK_POD whose TF_IN is set (the
    player inside its trad), under the docking speed, out of contact."""
    import rrnav as N_
    return thing.tkind == S.TK_POD and bool(thing.tflags & S.TF_IN) and \
        abs(speed) < N_.DOCK_SPEED and not contact


# SALVAGE (RR_SIMVER 39, REGULUS-SPEC 12.10.9; the owner, 2026-12-08: "Get
# near debris, and salvage it to add it to a stack of scrap in your hold").
# SCR's, outside the tick, every SYSTEM frame of a run, as the pick-up: a
# FIELD with TF_SALV whose TF_IN is set, no load's animation running, the
# ship under the docking speed and out of contact gives a LOAD - SCRAP into
# the hold by hold_put, WHOLE or not at all (HOLD FULL: the debris stays);
# then RRSL_SALV (the thing + 1: EVT_SALVAGE, rrsim.salvage counts the load
# and starts its animation) and RRSL_PSTAT 2 (the cargo's load re-derived).
# A load is the field's size and seed, scaled by the SALVAGE BONUS - the
# class's (MAGPIE +128/256) and GLEANER's (+64): util_terms, ONE table.
SALV_SH = 2             # a load's base units: the field's trad >> 2 (8 -> 2, 10 -> 2, 12 -> 3)
SALV_BIT0 = 11          # ...one more when tseed's bit 11 + k is set (k the load, 0..2)
SV_TAKEN, SV_FULL = 1, 3


def salvage_bonus(run):
    """The run's ship's SALVAGE bonus /256 (util_terms: its class's and a
    fitted GLEANER's, to 255)."""
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
    return util_terms(sh['cls'] if sh['cls'] < CLASS_N else 0, sh['util'])['salvage']


def salvage_units(trad, tseed, k, bonus):
    """A load's SCRAP: (trad >> SALV_SH) + tseed's bit SALV_BIT0 + k, times
    (256 + bonus) / 256, rounded."""
    u = (trad >> SALV_SH) + ((tseed >> (SALV_BIT0 + k)) & 1)
    return (u * (256 + bonus) + 128) >> 8


def salv_reach(thing):
    """(RR_SIMVER 46, REGULUS-SPEC 12.10.10.1) A field's SALVAGE REACH, hu: the
    radius it is DRAWN with (rrsim.fd_field's rad) - trad << 4 + tage >>
    FD_DRIFT, the pieces' drift - so a ship among the pieces is in it. (The
    rule was TF_IN, trad << 4 alone: a fighter's field drawn 95 m round a
    ship that it measured 64 m.) Under 256 (rrsim's emit asserts it)."""
    return (thing.trad << 4) + (thing.tage >> S.FD_DRIFT)


def salv_pick(things, speed, contact):
    """R by a debris field (REGULUS-SPEC 12.10.10.1; SCR's and NAV's
    nv_fsalvq): the things in order - the first FIELD with salvage left
    (TF_SALV) decides: in contact, ENEMY NEAR; with the ship inside its
    reach (trange < salv_reach), a load's animation running: 0 (nothing,
    no note), at or over the docking speed TOO FAST, else ITS LOAD; outside
    the reach, TOO FAR - unless a later field decides. No field with
    salvage: NOTHING TO TAKE. -> (n, 0) the field to take, or (None,
    the refusal)."""
    import rrnav as N_
    why = N_.RF_NOSALV
    for n, t in enumerate(things):
        if t.tkind != S.TK_FIELD or not t.tflags & S.TF_SALV:
            continue
        if contact:
            return None, N_.RF_SENEMY
        if t.trange >= salv_reach(t):
            why = N_.RF_SFAR
            continue
        if t.tflags & S.TF_ANIM:
            return None, 0
        if abs(speed) >= N_.DOCK_SPEED:
            return None, N_.RF_SFAST
        return n, 0
    return None, why


def salv_due(thing, speed, contact):
    """Whether SCR salvages this thing now (and NAV's line offers it): a
    FIELD with salvage left (TF_SALV), the ship inside its reach
    (salv_reach), no load's animation running, under the docking speed, out
    of contact - salv_pick's take."""
    return salv_pick([thing], speed, contact)[0] == 0


def salvage_take(run, thing):
    """A LOAD of the field `thing` (its trad, tseed and loads taken) into the
    hold as SCRAP, stacked by hold_put, WHOLE or not at all. -> (the new
    saved part, SV_TAKEN | SV_FULL, units)."""
    b = bytearray(run)
    sh = run3_at('run_ship')
    cls, hdmg = b[sh + 1], struct.unpack_from('<I', b, sh + 20)[0]
    mask = run_mask(b)
    hb = run3_at('run_hold')
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(CELLS)]
    n = salvage_units(thing.trad, thing.tseed, (thing.tflags & S.TF_LOADS) >> 3, salvage_bonus(run))
    h2, left = hold_put(h, mask, hdmg, I_SCRAP, n)
    if left:
        return bytes(run), SV_FULL, n
    b[hb:hb + 2 * CELLS] = hold_bytes(h2)
    return bytes(b), SV_TAKEN, n


def field_scan(run, thing):
    """S on a debris FIELD (REGULUS-SPEC 17.12.5; SCR's nv_flive): -> (the
    LOADS left, the SCRAP they will give this ship) - rrsim.salv_loads less
    the loads taken, each by salvage_units with the run's salvage bonus; a
    field with no salvage left (TF_SALV clear) (0, 0). A reading: nothing
    is taken."""
    if thing.tkind != S.TK_FIELD or not thing.tflags & S.TF_SALV:
        return 0, 0
    k0 = (thing.tflags & S.TF_LOADS) >> 3
    n = S.salv_loads(thing)
    b = salvage_bonus(run)
    return max(0, n - k0), sum(salvage_units(thing.trad, thing.tseed, k, b) for k in range(k0, n))


def field_lines(run, thing):
    """The debris scan's LIVE fields' text: [LOADS, SCRAP] (17.12.5)."""
    return ['%d' % v for v in field_scan(run, thing)]


# WRECKS AND BELTS (RR_ABI 96, RR_SIMVER 40, REGULUS-SPEC 12.10.10; the
# owner, 2026-12-08: "Salvage: Can apply to wrecks, with a chance of a pod
# spawn after salvaging a wreck. Asteroids can mine instead of salvage - just
# means you get some sort of rock cargo to sell, instead of scrap"). SCR's,
# on the SALVAGE KEY (SALV_KEY), at here's WRECK or BELT while NAV offers it
# (IA_SALVAGE: inside 300 m, under the docking speed, out of contact): ONE
# take a place a run - its run record's RRFS_WORKED (the stations' table,
# keyed by node and POI) - of WORK_BASE[kind] + 0..3 units, SCRAP times the
# salvage bonus at a wreck, ROCK at a belt (no bonus: GLEANER is salvage
# gear); a wreck's take leaves a cargo POD 1 time in 4. Every number of it is
# the place's KEY, rrgal.mix(the system's seed, the POI) - no draw.
SALV_KEY = 'R'          # the key (typed; SCR's nv_ksys): R for Recover
N_K_BELT, N_K_WRECK = 6, 8      # rrnav K_BELT, K_WRECK (rrnav imports this module)
WORK_BASE = {N_K_WRECK: 4, N_K_BELT: 6}     # a take's units, + key bits 8-9
WORK_ITEM = {N_K_WRECK: I_SCRAP, N_K_BELT: I_ROCK}
WORK_POD_SH, WORK_POD_MASK = 12, 3          # a wreck's pod: key bits 12-13 all 0
SV_DONE = 4             # a work's answer: the place already worked this run
WORK_SEED, WORK_POI = 0x0102, 1     # work_flight's place: its key leaves a pod


def work_key(sysseed, poi):
    """A place's KEY: rrgal.mix(the system record's seed, the POI index)."""
    import rrgal as G_
    return G_.mix(sysseed & 0xFFFF, poi)


def work_units(kind, key, bonus):
    """A take's units: WORK_BASE[kind] + key bits 8-9; a WRECK's SCRAP times
    (256 + the salvage bonus) / 256 rounded, a BELT's ROCK as it is."""
    u = WORK_BASE[kind] + ((key >> 8) & 3)
    return (u * (256 + bonus) + 128) >> 8 if kind == N_K_WRECK else u


def work_pod(kind, key):
    """Whether a take leaves a cargo POD: a WRECK's, 1 time in 4."""
    return kind == N_K_WRECK and not (key >> WORK_POD_SH) & WORK_POD_MASK


def work_take(run, kind, sysseed, poi):
    """THE SALVAGE KEY at a wreck or a belt (12.10.10; SCR's nv_kwork): -> (the
    new saved part, SV_TAKEN | SV_FULL | SV_DONE, units, pod). TAKEN: the
    units into the hold by hold_put, WHOLE, and the place's run record
    WORKED (stnrec_put: made if it had none, the table full the oldest
    dropped); FULL: nothing changes (HOLD FULL); DONE: worked already."""
    b = bytearray(run)
    node = b[run3_at('run_node')]
    at = run3_at('run_stns')
    tbl = bytes(b[at:at + STNREC_BYTES])
    fl = stnrec_get(tbl, node, poi)[0]
    if fl & RRFS_WORKED:
        return bytes(run), SV_DONE, 0, False
    key = work_key(sysseed, poi)
    n = work_units(kind, key, salvage_bonus(run) if kind == N_K_WRECK else 0)
    sh = run3_at('run_ship')
    cls, hdmg = b[sh + 1], struct.unpack_from('<I', b, sh + 20)[0]
    mask = run_mask(b)
    hb = run3_at('run_hold')
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(CELLS)]
    h2, left = hold_put(h, mask, hdmg, WORK_ITEM[kind], n)
    if left:
        return bytes(run), SV_FULL, n, False
    b[hb:hb + 2 * CELLS] = hold_bytes(h2)
    bm = run3_at('run_bmask')       # (24.9.1: the taken rows rotate with it)
    masks = bytearray(b[bm:bm + BMASK_BYTES])
    b[at:at + STNREC_BYTES] = stnrec_put(tbl, node, poi, flags=fl | RRFS_WORKED, masks=masks)
    b[bm:bm + BMASK_BYTES] = masks
    return bytes(b), SV_TAKEN, n, work_pod(kind, key)


# SKIMMING A GAS GIANT (REGULUS-SPEC 27.12; the owner's LAND decision of
# 2026-12-11, (b)): R at a GIANT (a planet of the giant class, radius 80 or
# more - rrgal's IA_SCAN rows, no GENVER) takes SUB fuel - never jump fuel -
# into the subspace tank: SKIM_U + the place key's bits 8-9 units a PASS,
# SKIM_PASSES + its bits 10-11 passes a run. The passes skimmed are the
# place's run record's low nibble (a giant sells no jump fuel) and the last
# sets RRFS_WORKED - the offer's worked test then hides a dry giant. A tank
# with no room: SUB TANK FULL, no pass spent. The guest (RR_ABI 168,
# RR_SIMVER 64): NAV's offer, SCR's pass (nv_kskim) and line (nv_lskim),
# FLT's tick arm (fl_slink) - 27.13.
N_K_PLANET = 2          # rrnav K_PLANET
SKIM_U, SKIM_PASSES = 6, 2
GIANT_R = 80            # rrgal.PLANET_CLASSES' giant row's least radius
SK_TAKEN, SK_FULL, SK_DRY = 0, 1, 2     # a pass's answer


def is_giant(p):
    """Is POI p (rrnav's dict) a GAS GIANT (27.12)?"""
    return p['kind'] == N_K_PLANET and p['r'] >= GIANT_R


def skim_units(key):
    """A pass's units: SKIM_U + the place key's bits 8-9 (6-9)."""
    return SKIM_U + ((key >> 8) & 3)


def skim_limit(key):
    """A giant's passes a run: SKIM_PASSES + the key's bits 10-11 (2-5)."""
    return SKIM_PASSES + ((key >> 10) & 3)


def skim_take(run, sysseed, poi, sfuel, scap):
    """THE PASS (27.12; SCR's, outside the tick): -> (the new saved part,
    SK_TAKEN | SK_FULL | SK_DRY, the units into the sub tank). DRY: the
    record WORKED (nothing); FULL: the tank has no room (no pass spent);
    TAKEN: min(units, room) units, the record's passes + 1 (made if it had
    none), RRFS_WORKED at the limit. The sub tank itself is the tick's
    (rrsim.work's WORK_SKIM arm)."""
    b = bytearray(run)
    node = b[run3_at('run_node')]
    at = run3_at('run_stns')
    tbl = bytes(b[at:at + STNREC_BYTES])
    fl, passes = stnrec_get(tbl, node, poi)
    if fl & RRFS_WORKED:
        return bytes(run), SK_DRY, 0
    room = max(0, scap - sfuel)
    if not room:
        return bytes(run), SK_FULL, 0
    key = work_key(sysseed, poi)
    n = min(skim_units(key), room)
    passes += 1
    fl |= RRFS_WORKED if passes >= skim_limit(key) else 0
    bm = run3_at('run_bmask')       # (24.9.1: the taken rows rotate with it)
    masks = bytearray(b[bm:bm + BMASK_BYTES])
    b[at:at + STNREC_BYTES] = stnrec_put(tbl, node, poi, flags=fl, sold=passes, masks=masks)
    b[bm:bm + BMASK_BYTES] = masks
    return bytes(b), SK_TAKEN, n


def skim_line(run, sysseed, poi):
    """The giant's scan line (27.12; SCR's nv_lskim, a LIVE field under the
    label FUEL): 'SKIM n PASSES' (the passes left this run; 'SKIM 1 PASS'),
    'SKIMMED DRY' once RRFS_WORKED."""
    node = run[run3_at('run_node')]
    at = run3_at('run_stns')
    fl, passes = stnrec_get(bytes(run[at:at + STNREC_BYTES]), node, poi)
    if fl & RRFS_WORKED:
        return 'SKIMMED DRY'
    n = skim_limit(work_key(sysseed, poi)) - passes
    return 'SKIM %d PASS%s' % (n, '' if n == 1 else 'ES')


# THE SKIM RECORDING (RR_SIMVER 64, tests/regulus/skim-CLASS-sN.rrc): a run's
# ship stopped at a gas giant (SKIM_SEED's system, POI SKIM_POI: its key's
# limit 2 passes), its sub tank SKIM_SFUEL of SKIM_SCAP, R pressed three times
# SKIM_GAP ticks apart: two passes, the second the last (RRFS_WORKED), the
# third DRY - nothing
SKIM_SEED, SKIM_POI, SKIM_SFUEL, SKIM_SCAP, SKIM_GAP = 0x2A17, 7, 4, 40, 140


def skim_flight(cls_name, seed, ticks=600, out=None):
    """THE SKIM RECORDING: rrship.skim_take at each press, EVT_SALVAGE
    SALV_LOCAL | WORK_SKIM | the units for a pass taken (rrsim.work: the sub
    tank, the TK_WORK animation), nothing for DRY. -> (data, the final state,
    the run, [(how, units, sfuel after)] a press)."""
    cls = CLASS_NAMES.index(cls_name.upper())
    _, run, _ = new_run(cls, 0, 0x2A17)
    st = S.new_system(cls_name.upper(), seed)
    o = S.nvb()
    st.nav[o['SFUEL']], st.nav[o['SCAP']] = SKIM_SFUEL, SKIM_SCAP
    start = st.copy()
    inputs = (SALV_SEQ + [0] * ticks)[:ticks]
    events, presses, sf = {}, [], SKIM_SFUEL
    for k in range(3):
        run, how, n = skim_take(run, SKIM_SEED, SKIM_POI, sf, SKIM_SCAP)
        if how == SK_TAKEN:
            events[60 + SKIM_GAP * k] = [(S.EVT_SALVAGE, bytes([S.SALV_LOCAL | S.WORK_SKIM | n]))]
            sf = min(SKIM_SCAP, sf + n)
        presses.append((how, n, sf))
    data, fin = S.record(start, inputs, S.player_index(cls_name.upper()) << 8 | 0xFF, events=events)
    if out:
        with open(out, 'wb') as f:
            f.write(data)
    return data, fin, run, presses


def work_flight(cls_name, seed, ticks=600, out=None):
    """THE WORK RECORDING (RR_SIMVER 40, tests/regulus/work-CLASS-sN.rrc): a
    run's ship slows to a stop beside a WRECK (the local object, as SCR
    sees it: WORK_SEED's system, POI WORK_POI) and presses the SALVAGE KEY:
    work_take (SCRAP into the hold, the place WORKED), then EVT_SALVAGE
    SALV_LOCAL | WORK_POD and EVT_PSTAT - the animation thing, the pod. A
    second press is SV_DONE: nothing. -> (data, the final state, the run,
    units, pod)."""
    cls = CLASS_NAMES.index(cls_name.upper())
    _, run, _ = new_run(cls, 0, 0x2A17)
    st = S.new_system(cls_name.upper(), seed)
    start = st.copy()
    inputs = (SALV_SEQ + [0] * ticks)[:ticks]
    events = {2: [(S.EVT_PSTAT, rederive(run))]}
    run, how, units, pod = work_take(run, N_K_WRECK, WORK_SEED, WORK_POI)
    assert how == SV_TAKEN and pod, (how, pod)
    assert work_take(run, N_K_WRECK, WORK_SEED, WORK_POI)[1] == SV_DONE
    events[60] = [(S.EVT_SALVAGE, bytes([S.SALV_LOCAL | S.WORK_POD])), (S.EVT_PSTAT, rederive(run))]
    data, fin = S.record(start, inputs, S.player_index(cls_name.upper()) << 8 | 0xFF, events=events)
    if out:
        with open(out, 'wb') as f:
            f.write(data)
    return data, fin, run, units, pod


def here_sweep(run, groups):
    """HERE follows the pod (19.10): every LIVE | POD record whose group has
    no pod thing standing (`groups`, the tloots of the area's TK_POD things)
    loses HERE when the system's list (run_pods, pods_list) still names its
    group - the area was left, the pod waits to be put back - and is FREED
    (all four bytes 0) when it does not (19.10.5, the owner on Q111: "if you
    can't see the pod it doesn't need records?"): its entry was dropped (a
    seventh pod, the fence, displaced), a lane emptied the list, or it lay in
    open space, which is never listed. -> the new saved part."""
    b = bytearray(run)
    lo = run3_at('run_loot')
    listed = {e[0] for e in pods_list(run)}
    for k in range(LOOT_N):
        f = b[lo + 4 * k + 3]
        if f & (LF_LIVE | LF_POD) == LF_LIVE | LF_POD and f >> LF_GSH not in groups:
            if f >> LF_GSH in listed:
                b[lo + 4 * k + 3] = f & ~LF_HERE & 0xFF
            else:
                b[lo + 4 * k:lo + 4 * k + 4] = bytes(4)
    return bytes(b)


# THE SYSTEM'S PODS (RR_ABI 104, REGULUS-SPEC 19.10.5; the owner, 2026-12-08:
# "Can we easily persist it just while they are in the current system? Aka,
# one list of pods, limited total count?"). run_pods: POD_LIST_N entries of
# POD_ENT bytes - db tloot (0: a free entry; an eject's GROUP 1..15, a kill's
# or a work's LOOT_KILL | tier), db the POI it lies at | PODF_IN, db tsrc, dw
# tseed - the thing's own three bytes, so what it holds (pod_stacks) is what it
# held. Filled from the first in the order they were made; a new pod past the
# last drops the OLDEST (the first, the rest moved up). PODF_IN: the pod
# STANDS in its area now (a TK_POD thing); an entry without it waits for the
# ship to come back. A pod in OPEN SPACE (HERE 0FFh: an interception's drop)
# is never listed - no jump goes back to it. A lane clears the list (pods_clear,
# NAV's arrival); CONTINUE marks every entry out (pods_out). The list is
# SAVED (the RUN block's saved part): a pod left at a station is still there
# after a CONTINUE.
POD_LIST_N = 6
POD_ENT = 5
PODF_IN = 0x80
PODF_POI = 0x0F


def pods_list(run):
    """run_pods -> [(tloot, poi, standing, tsrc, tseed)] of the used entries, in order."""
    at = run3_at('run_pods')
    out = []
    for k in range(POD_LIST_N):
        e = run[at + POD_ENT * k:at + POD_ENT * (k + 1)]
        if e[0]:
            out.append((e[0], e[1] & PODF_POI, bool(e[1] & PODF_IN), e[2],
                        struct.unpack_from('<H', e, 3)[0]))
    return out


def _pods_put(run, ents):
    b = bytearray(run)
    at = run3_at('run_pods')
    raw = b''.join(struct.pack('<BBBH', t, p | (PODF_IN if i else 0), src, sd)
                   for t, p, i, src, sd in ents[-POD_LIST_N:])
    b[at:at + POD_LIST_N * POD_ENT] = raw + bytes(POD_LIST_N * POD_ENT - len(raw))
    return bytes(b)


def pods_clear(run):
    """A LANE (NAV's arrival in the next system): the list emptied."""
    return _pods_put(run, [])


def pods_out(run):
    """CONTINUE (NAV's rg_cont): every entry OUT - no thing stands yet."""
    return _pods_put(run, [(t, p, False, src, sd) for t, p, i, src, sd in pods_list(run)])


def pods_sync(run, here, things, empty):
    """THE LIST FOLLOWS THE PODS (SCR's nv_plist, outside the tick, every SYSTEM
    frame of a run while the link holds no request FLT has not taken, before
    here_sweep). `here` NAV's HERE (0xFF open space), `things` the area's TK_POD
    things as (tloot, tseed, tsrc) in thing order, `empty` whether a thing is
    empty (tkind 0). In order:
      1. an IN entry whose POI is not HERE: OUT (the area was left);
      and with HERE a POI:
      2. an IN entry of HERE whose pod no longer stands: dropped (taken, lost
         to the fence, displaced) - the rest move up;
      3. a standing pod: an entry of HERE naming it (tloot, tseed, tsrc) is IN;
         none - a new entry, IN, at the end (the list full: the oldest dropped);
      4. the first OUT entry of HERE, a thing empty: IN, and ITS RESTORE - the
         link's RRSL_PODB (FLT: EVT_PODBACK, rrsim.pod_back) - and an eject's
         (tloot under LOOT_KILL) group's LIVE | POD records HERE again.
    -> (the new run, (tloot, tseed, tsrc) restored or None)."""
    ents = pods_list(run)
    ents = [(t, p, i and p == here, src, sd) for t, p, i, src, sd in ents]
    if here == 0xFF or here > PODF_POI:
        return _pods_put(run, ents), None
    ents = [e for e in ents if not (e[2] and (e[0], e[4], e[3]) not in things)]
    for th in things:
        k = next((k for k, e in enumerate(ents) if e[1] == here and (e[0], e[4], e[3]) == th), None)
        if k is None:
            ents.append((th[0], here, True, th[2], th[1]))
            ents = ents[-POD_LIST_N:]
        else:
            ents[k] = ents[k][:2] + (True,) + ents[k][3:]
    req = None
    if empty:
        k = next((k for k, e in enumerate(ents) if e[1] == here and not e[2]), None)
        if k is not None:
            t, p, _, src, sd = ents[k]
            ents[k] = (t, p, True, src, sd)
            req = (t, sd, src)
    b = bytearray(_pods_put(run, ents))
    if req and req[0] < LOOT_KILL:
        lo = run3_at('run_loot')
        for k in range(LOOT_N):
            f = b[lo + 4 * k + 3]
            if f & (LF_LIVE | LF_POD) == LF_LIVE | LF_POD and f >> LF_GSH == req[0]:
                b[lo + 4 * k + 3] = f | LF_HERE
    return bytes(b), req


def pod_value(it, arm=None):
    """A pod scan's VALUE of one unit (17.12.3): the item's listed value -
    an UPGRADED INSTANCE's its BARE item's (the upgrades are not on the
    scan), an instance with no entry 0."""
    x = item(it, arm)
    return ITEMS[x['base']]['value'] if 'base' in x else x['value']


def pod_lines(run, tloot, tseed, arm=None, tsrc=None):
    """S on a pod (19.10, 17.12.3): the scan's CARGO fields, a line a stack:
    '4 ORE  8T  120CR' - the count, the label, the stack's mass in tonnes
    and its value (count x pod_value). A FUEL POD (19.10.7): its one line
    'SUB FUEL 14', the units."""
    if tloot == LOOT_FUEL:
        return ['SUB FUEL %d' % (tseed & 0xFF)]
    return ['%d %s  %dT  %dCR' % (n, item(it, arm)['label'], n * item(it, arm)['mass'],
                                  n * pod_value(it, arm))
            for _, it, n in pod_stacks(run, tloot, tseed, tsrc)]


def rederive(run):
    """THE FLIGHT'S RE-DERIVE (RR_ABI 73; FLT's fl_derive on RRSL_PSTAT 2,
    after a pick-up or a breach): the docking wave's derive_ship (rd_derive)
    of the RUN block's ship record and its hold's cargo. -> the 48-byte
    block."""
    sh = ship_unpack(run[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
    hb = run3_at('run_hold')
    h = [(run[hb + 2 * i], run[hb + 2 * i + 1]) for i in range(CELLS)]
    return derive_ship(sh, hold_mass(h, armoury_of(run)))


def breach_run(run, hull, hull_max, hidden=False):
    """THE BREACH APPLIED (H-S21, SPEC 19.5; SCR's, outside the tick, every
    SYSTEM frame of a run): breach_apply on the RUN block's hold and ship
    record with the flight's hull and hull_max, the run's galaxy seed and
    lanes crossed. -> (the new saved part, [(cell, item, count)] lost)."""
    b = bytearray(run)
    sh_at = run3_at('run_ship')
    sh = ship_unpack(b[sh_at:sh_at + SHIP_SIZE])
    cls = sh['cls'] if sh['cls'] < CLASS_N else 0
    hb = run3_at('run_hold')
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(CELLS)]
    gseed = struct.unpack_from('<H', b, _G().run_at('run_gseed', 3))[0]
    jumps = struct.unpack_from('<H', b, _G().run_at('run_jumps', 3))[0]
    hc = hidden_of(cls, sh['util']) if hidden else None     # (28.11.9, C0: the guest from C1)
    h, ship, lost = breach_apply(h, run_mask(b), dict(brk=b[sh_at + 18],
                                 hdmg=struct.unpack_from('<I', b, sh_at + 20)[0]),
                                 hull, hull_max, gseed, jumps, hc)
    b[hb:hb + 2 * CELLS] = hold_bytes(h)
    b[sh_at + 18] = ship['brk']
    struct.pack_into('<I', b, sh_at + 20, ship['hdmg'])
    return bytes(b), lost


def breach_note(lost, arm=None):
    """THE LOSS on the message line after HULL BREACH (19.5.2, Q65): what a
    frame's breach lost - '4 ORE LOST' (the count and the item's label, an
    instance's bare one), 'EMPTY SECTION LOST', or '2 SECTIONS LOST' when one
    frame took both thresholds. `lost` is breach_run's list; None if empty."""
    if not lost:
        return None
    if len(lost) > 1:
        return '%d SECTIONS LOST' % len(lost)
    _, it, n = lost[0]
    return '%d %s LOST' % (n, item(it, arm)['label']) if it else 'EMPTY SECTION LOST'


BREACH_RULE = True      # (the red arm's switch: no section lost)


def breach_flight(cls_name, enemy, seed, ticks=2600, out=None, tier=2):
    """THE BREACH RECORDING (H-S21, tests/regulus/breach-CLASS-ENEMY-sN.rrc):
    a run's ship with ORE 10 added to the background's hold (its load an
    EVT_PSTAT at tick 2), in a system, a spawned fight the PASSIVE bot flies
    (it takes hits); each tick after the hull falls past a threshold SCR's
    breach_run applies and the next tick carries its EVT_PSTAT (rederive:
    the cargo lost lightens the ship). -> (data, the final state, the run,
    [(tick, losses)]). The enemy flies at danger `tier` (RR_SIMVER 65,
    REGULUS-SPEC 26.11: tier 0's cut damage no longer breaches a passive
    WREN in 2,600 ticks; tier 2's does, twice)."""
    import rrnav
    cls = CLASS_NAMES.index(cls_name.upper())
    _, run, _ = new_run(cls, 0, 0x2A17)
    b = bytearray(run)
    hb = run3_at('run_hold')
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(CELLS)]
    h, _ = hold_put(h, CLASSES[cls]['mask'], 0, I_ORE, 10)
    b[hb:hb + 2 * CELLS] = hold_bytes(h)
    run = bytes(b)
    st = S.new_system(cls_name.upper(), seed)
    start = st.copy()
    en = S.SHIP_NAMES.index(enemy)
    rec = struct.pack(S.SPAWN_FMT, 1, en, S.ENEMY_SHIPS[enemy]['profile'], tier << S.SPAWN_TSH,
                      *rrnav.intercept_spawn(seed & 255), rrnav.pilot_for(0, 0))
    events = {2: [(S.EVT_PSTAT, rederive(run))], 20: [(S.EVT_SPAWN, rec)]}
    bot = S.Bot(0)
    inputs, hits = [], []
    for i in range(ticks):
        if st.result == S.RES_LOST:
            break
        for eid, data in events.get(i, ()):
            S.apply_event(st, eid, data)
        inp = bot(st) if st.flags & S.SF_ENEMY else 0
        S.tick(st, inp)
        inputs.append(inp)
        if BREACH_RULE:
            run2, lost = breach_run(run, st.phull, st.pstat.hull_max)
            if run2 != run:
                run = run2
                hits.append((i + 1, lost))
                events.setdefault(i + 1, []).append((S.EVT_PSTAT, rederive(run)))
    data, fin = S.record(start, inputs, S.player_index(cls_name.upper()) << 8 | 0xFF,
                         events=events)
    assert S.checksum(fin) == S.checksum(st)
    if out:
        with open(out, 'wb') as f:
            f.write(data)
    return data, fin, run, hits


POD_SEQ = [S.IN_THR_DN] * 45 + [0] + [S.IN_THR_DN] * 12     # back into the pod


def pod_flight(cls_name, seed, ticks=400, out=None):
    """THE POD RECORDING (H6, tests/regulus/pod-CLASS-sN.rrc): a run's ship
    in a system with no enemy, ORE 10 added to the background's hold (its
    load an EVT_PSTAT), ORE EJECTED at tick 10 (EVT_POD, the group; EVT_PSTAT)
    and FOOD at 14 into the SAME pod (EVT_POD again: one pod an area), then
    backed into the pod (POD_SEQ) and PICKED UP the tick after SCR's rule
    first holds (pod_due, pod_take: EVT_PICK, EVT_PSTAT). -> (data, the
    final state, the run, the pick's tick)."""
    cls = CLASS_NAMES.index(cls_name.upper())
    _, run, _ = new_run(cls, 0, 0x2A17)
    b = bytearray(run)
    hb = run3_at('run_hold')
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(CELLS)]
    h, _ = hold_put(h, CLASSES[cls]['mask'], 0, I_ORE, 10)
    b[hb:hb + 2 * CELLS] = hold_bytes(h)
    run = bytes(b)
    st = S.new_system(cls_name.upper(), seed)
    start = st.copy()
    events = {2: [(S.EVT_PSTAT, rederive(run))]}
    for t, it in ((10, I_ORE), (14, I_FOOD)):
        cell = next(i for i in range(CELLS) if run[hb + 2 * i] == it)
        run, g, why = eject_request(run, cell, 0)
        assert why is None
        events[t] = [(S.EVT_POD, bytes([g])), (S.EVT_PSTAT, rederive(run))]
    inputs = (POD_SEQ + [0] * ticks)[:ticks]
    picked = None
    for i in range(ticks):
        for eid, data in events.get(i, ()):
            S.apply_event(st, eid, data)
        S.tick(st, inputs[i])
        if picked is None:
            for n, th in enumerate(st.thing):
                if pod_due(th, st.pspeed, False):
                    run2, how, _ = pod_take(run, th.tloot, th.tseed, th.tsrc)
                    assert how == PK_TAKEN, how
                    run = run2
                    picked = i + 1
                    events[picked] = [(S.EVT_PICK, bytes([n])), (S.EVT_PSTAT, rederive(run))]
                    break
    assert picked is not None, 'the pod was never reached'
    data, fin = S.record(start, inputs, S.player_index(cls_name.upper()) << 8 | 0xFF, events=events)
    assert S.checksum(fin) == S.checksum(st)
    if out:
        with open(out, 'wb') as f:
            f.write(data)
    return data, fin, run, picked


SALV_FIELD = dict(trad=12, tseed=0x5A35, z=250)  # the recording's field: a gunship's,
#                                                 three loads, 125 m ahead
SALV_SEQ = [S.IN_THR_DN] * 45                   # the ship slows to a stop inside it


def salvage_flight(cls_name, seed, ticks=900, util=None, out=None):
    """THE SALVAGE RECORDING (RR_SIMVER 39, tests/regulus/salvage-CLASS-sN.rrc):
    a run's ship in a system with no enemy and a gunship's debris FIELD with
    salvage (SALV_FIELD) ahead; it slows to a stop inside it (SALV_SEQ), and each
    tick after SCR's rule holds (salv_due) a LOAD is taken (salvage_take:
    EVT_SALVAGE, EVT_PSTAT) - until the field is exhausted and, its last
    animation over, consumed. `util`: a utility fitted in slot 1 (GLEANER).
    -> (data, the final state, the run, [(tick, units)])."""
    cls = CLASS_NAMES.index(cls_name.upper())
    _, run, _ = new_run(cls, 0, 0x2A17)
    if util is not None:
        b = bytearray(run)
        b[run3_at('run_ship') + 25] = util
        run = bytes(b)
    st = S.new_system(cls_name.upper(), seed)
    th = st.thing[0]
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_FIELD, S.TF_SALV, 1, 200
    th.trad, th.tseed, th.T = SALV_FIELD['trad'], SALV_FIELD['tseed'], [0, 0, SALV_FIELD['z'] << 8]
    th.tloot = th.tmodel = 0xFF
    th.trange = S.rlen(0, 0, SALV_FIELD['z'])
    start = st.copy()
    events = {2: [(S.EVT_PSTAT, rederive(run))]}
    inputs = (SALV_SEQ + [0] * ticks)[:ticks]
    loads = []
    for i in range(ticks):
        for eid, data in events.get(i, ()):
            S.apply_event(st, eid, data)
        S.tick(st, inputs[i])
        if i + 1 in events:
            continue
        for n, t in enumerate(st.thing):
            if salv_due(t, st.pspeed, False):
                run2, how, u = salvage_take(run, t)
                assert how == SV_TAKEN, how
                run = run2
                loads.append((i + 1, u))
                events[i + 1] = [(S.EVT_SALVAGE, bytes([n])), (S.EVT_PSTAT, rederive(run))]
                break
    assert loads, 'the field was never salvaged'
    data, fin = S.record(start, inputs, S.player_index(cls_name.upper()) << 8 | 0xFF, events=events)
    assert S.checksum(fin) == S.checksum(st)
    if out:
        with open(out, 'wb') as f:
            f.write(data)
    return data, fin, run, loads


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


BODY_ROWS = {'lo': 13, 'herc': 22}     # the right part's text rows (19.14.5: y 11 / 14
                                        # to the detail line's rule, a blank row each side)
LIST_GAP = 1                            # (19.14.5) a blank row between a list and the
                                        # detail panel (PARTS' slots and pane too): the rule's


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
    d, _ = fit_view(k, sh['parts'], sh['upg'])
    nb = BODY_ROWS[form]
    L = [_lr('GUN ' + slot_name(v, SL_GUN), KIND_WORD[S.wk(d['w'][0])], w),
         _lr('ALT ' + slot_name(v, SL_ALT), alt_word(v), w)]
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
    d, _ = fit_view(v['cls'], sh['parts'], sh['upg'])
    px = (w - 8) * 8 - 32
    nb = BODY_ROWS[form]
    return [(nb - 4, px * min(sh['shield'], d['shield_max']) // max(1, d['shield_max']) if d['shield_max'] else 0, px),
            (nb - 3, px * min(sh['energy'], d['energy_max']) // max(1, d['energy_max']) if d['energy_max'] else 0, px)]


def ship_detail(v, form='lo'):
    w = VIEW_TEXT[form]['detail']
    return (' RUN %04X  J %d  K %d' % (v['gseed'], v['jumps'], v['kills']))[:w].ljust(w)


# THE SLOTS (REGULUS-SPEC 19.18.5): the PARTS tab's rows and OUTFIT's, a
# code each - the two mounts, the utility slots the class has, the SHIELD
# and the PLANT (the two parts that take upgrades), the DRIVE and the
# ARMOUR. (2026-12-11, the owner: parts are FITTED at OUTFIT - PLATING and
# QUICK DRV were handed out and sold with no slot to go in - so the DRIVE
# and the ARMOUR are OUTFIT's rows too, not the flight's alone)
SL_GUN, SL_ALT, SL_UT1, SL_UT2, SL_SHIELD, SL_PLANT, SL_DRIVE, SL_ARMOUR = range(8)
SL_LABEL = ('GUN', 'ALT', 'UTIL1', 'UTIL2', 'SHIELD', 'PLANT', 'DRIVE', 'ARMOUR')
SL_PART = {SL_SHIELD: PS_SHIELD, SL_PLANT: PS_PLANT, SL_DRIVE: PS_DRIVE, SL_ARMOUR: PS_ARMOUR}
UPS_LABEL = (None, 'CP', 'RE')      # the SHIELD part's upgrades' short words
UPP_LABEL = (None, 'OU', 'ST')      # the PLANT part's
UPD_LABEL = (None, 'TN', 'SP')      # the DRIVE part's (12.7.5.2)
SL_N = 8


def slot_list(v, station=False):
    """The slots by code; `station` is kept for its callers - OUTFIT has the
    flight's eight since parts are fitted (2026-12-11)."""
    c = CLASSES[v['cls']]
    return ([SL_GUN, SL_ALT] + [SL_UT1 + k for k in range(uslots_of(v['cls'], v.get('spare', False)))]
            + [SL_SHIELD, SL_PLANT, SL_DRIVE, SL_ARMOUR])


def up_clean(sl, ups):
    """Upgrade bytes as a reader takes them (the file is hostile): a stat the
    slot's kind has (1..12 a weapon's, 1..2 a part's) and a grade 1 to its
    CAP (12.7.5.3: up_cap), else 0 - no upgrade."""
    mx = 12 if sl in (SL_GUN, SL_ALT) else 2
    return tuple(u if 1 <= u >> 4 <= mx and 1 <= u & 15 <= up_cap(sl, u >> 4) else 0 for u in ups)


def up_cap(sl, st):
    """(12.7.5.3) a stat's top grade on a slot's kind"""
    if sl == SL_SHIELD:
        return UPS_CAP[st]
    if sl == SL_PLANT:
        return UPP_CAP[st]
    if sl == SL_DRIVE:
        return UPD_CAP[st]
    return UP_CAP[st]


NEVER_HIDE = True       # (12.7.5.6) a never-taken stat reads as none - False only in a red arm


def slot_ups(v, sl):
    """A slot's two upgrade bytes (a mount's fit's; the SHIELD's and the
    PLANT's the record's 30..33), () for a slot that takes none."""
    if sl in (SL_GUN, SL_ALT):
        f = mount_now(v, sl)
        if not f:
            return ()
        # (REGULUS-SPEC 12.7.5.6, the owner 2026-12-18: "we shouldn't show
        # options they can never pick") a stat the weapon NEVER takes reads
        # as none - a byte an older save left (RATE on a missile, PIERCING
        # on the DRAW, RR_SIMVER 84) is no OUTFIT row, no tag, and the
        # stat's byte is free to buy into; the guest's st_slups .f
        return tuple(u if not NEVER_HIDE or not u or up_fits(f[0], u >> 4) else 0
                     for u in up_clean(sl, f[1]))
    if sl == SL_SHIELD:
        return up_clean(sl, v['ship']['upg'][4:6])
    if sl == SL_PLANT:
        return up_clean(sl, v['ship']['upg'][6:8])
    if sl == SL_DRIVE:                  # (12.7.5.2) the record's DRIVE byte
        return drv_ups(v['ship'].get('dup', 0))
    return ()


def slot_name(v, sl):
    if sl in (SL_GUN, SL_ALT):
        f = mount_now(v, sl)
        return WEAPONS[f[0]]['name'] if f else 'NONE'
    if sl in (SL_UT1, SL_UT2):
        u = util_now(v, sl - SL_UT1)
        return UTILITIES[u]['name'] if u else 'NONE'
    pid = v['ship']['parts'][SL_PART[sl]]
    return PARTS[pid]['name'] if 0 < pid < PART_N else 'STOCK'


def up_words(sl, u):
    """An upgrade byte on a slot -> (its short word, its name, its cap)."""
    st = u >> 4
    if sl == SL_SHIELD:
        return UPS_LABEL[st], UPS_NAMES[st], UPS_CAP[st]
    if sl == SL_PLANT:
        return UPP_LABEL[st], UPP_NAMES[st], UPP_CAP[st]
    if sl == SL_DRIVE:
        return UPD_LABEL[st], UPD_NAMES[st], UPD_CAP[st]
    return UP_LABEL[st], UP_NAMES[st], UP_CAP[st]


def slot_row(v, sl, form='lo'):
    """A slot's row: its label (7), what is in it (10), its upgrades - a
    short word and the grade (lo: RT2), or pips (Hercules: RT##.). A
    MOUNT's label carries its SIZE (the owner, 2026-12-13: "When outfitting
    we need to know the mount's size"): `M GUN`, the letter SZ_NAMES', in
    the label's own seven cells, so the name and upgrade columns stay where
    they are on every row; a sizeless slot's label is as it was. The fitted
    weapon's letter is NOT shown: on the 320-pixel screens the row is full
    (7 + a ten-letter name + RT2PW1 is the 23 cells), the owner's fallback
    ("drop the 'L' before FLINT and keep just the mount's size"); the PANE
    and the panel say the weapon's (`BEAM M`). (REGULUS-SPEC 19.18.5)"""
    lab = SL_LABEL[sl]
    if sl in (SL_GUN, SL_ALT):
        lab = SZ_NAMES[CLASSES[v['cls']]['mounts'][sl]] + ' ' + lab
    t = '%-7s%-10s' % (lab, slot_name(v, sl))
    for u in slot_ups(v, sl):
        if u:
            lab, _, cap = up_words(sl, u)
            g = min(u & 15, cap)
            t += (' ' + lab + '#' * g + '.' * (cap - g)) if form == 'herc' else lab + '%d' % g
    return t[:body_w(form)].ljust(body_w(form))


def slot_pane(v, sl, form='lo'):
    """The PARTS tab's PANE for the cursor's slot (flight, read-only)."""
    w = body_w(form)
    sh = v['ship']
    if sl in (SL_GUN, SL_ALT):
        f = mount_now(v, sl)
        if f is None:
            return ['NO WEAPON FITTED']
        r = WEAPONS[f[0]]
        L = [_lr(r['name'], WT_NAMES[r['form']] + ' ' + SZ_NAMES[r['size']], w)]
        if f[2]:
            L.append('RACK %d/%d  +1 A JUMP' % (sh['ammo'][sl], f[2]) if f[0] == W_LODESTONE else
                     'RACK %d/%d  RSV %d/%d' % (sh['ammo'][sl], f[2], sh['rsv'][sl], reserve(f[0], f[1], f[2])))
    elif sl in (SL_UT1, SL_UT2):
        u = util_now(v, sl - SL_UT1)
        if not u:
            return ['NO UTILITY FITTED']
        return [_lr(UTILITIES[u]['name'], UM_NAMES[UTILITIES[u]['mode']], w)]
    else:
        pid = sh['parts'][SL_PART[sl]]
        L = [slot_name(v, sl)]
        if not 0 < pid < PART_N:
            L.append('NO PART FITTED')
        else:
            p_ = PARTS[pid]
            L.append('MASS %dT' % p_['mass'])
            for key, lab, f_ in (('plant', 'PLANT +', '%d'), ('armour', 'ARMOUR +', '%d%%'),
                                 ('shield_max', 'SHIELD +', '%d'), ('drive', 'DRIVE ', '%s')):
                if p_.get(key, 0):      # (the arms audit, 2026-12-18: a DRIVE part SETS the
                    L.append(lab + f_ % (armour_pct(p_[key]) if key == 'armour'     # spool - it
                                         else drv_sec(fit_view(v['cls'], [0, 0] + list(sh['parts'][2:]))
                                                      [0]['drive']) if key == 'drive'   # said DRIVE +80
                                         else p_[key]))
        if sl == SL_DRIVE:              # (12.7.5.2) the DRIVE's as flown, unladen:
            d = fit_view(v['cls'], [0, 0] + list(sh['parts'][2:]),  # its TURN and
                         [0] * 8 + [sh.get('dup', 0)])[0]          # SPEED grades
            L += ['SPEED %d' % d['speed_max'], 'TURN %d' % d['turn_rate']]
    for u in slot_ups(v, sl):
        if u:
            _, nm, cap = up_words(sl, u)
            L.append('%s %d/%d' % (nm, min(u & 15, cap), cap))
    return L


def parts_page(v, form='lo', cur=0):
    """THE PARTS TAB (design A; 19.18.5): a row a SLOT (slot_list: the
    mounts and utilities by name, the upgrades), the cursor's label
    inverted, then the PANE for the cursor's slot - in flight READ-ONLY."""
    sls = slot_list(v)
    L = [slot_row(v, x, form) for x in sls] + [''] * LIST_GAP + slot_pane(v, sls[cur], form)
    L += [''] * (BODY_ROWS[form] - len(L))
    return [t[:body_w(form)].ljust(body_w(form)) for t in L[:BODY_ROWS[form]]]


def parts_detail(v, form='lo'):
    w = VIEW_TEXT[form]['detail']
    return ' FITTED AT A STATION'.ljust(w)


# ---------------------------------------------------------------------------
# THE STATIONS (REGULUS-SPEC 19.18): a STATION RECORD made from the system
# record and the station's POI - the services it offers, its jump-fuel stock,
# its price level and its market - and the services' rules. EVERY NUMBER IS
# IN ONE TABLE, STN_NUM: first passes from the plans, the owner's to tune.
# ---------------------------------------------------------------------------

STN_NUM = dict(
    repair_hull=REPAIR_HULL_CR,     # CR a hull point (SHIPS-PLAN Q4), at the level
    repair_cell=REPAIR_CELL_CR,     # CR a breached section (Q4), at the level
    flare=10,                       # CR a flare (REARM fills them; 30 until RR_SIMVER 78)
    jfuel=FUEL['price_j'], sfuel=FUEL['price_s'],   # CR a unit (FUEL, the one table)
    # a service OFFERED if its draw is under this (/256): proposed, so that
    # most stations repair and trade, fewer rearm, fewer still outfit
    odds_repair=240, odds_rearm=208, odds_outfit=160, odds_market=224,
    level=(100, 104, 108, 112, 116, 120, 125, 130),     # % the prices, by danger tier
    vary=12,                        # +- % an item's price at one station (its own draw)
    sell=75,                        # % of its own price a station pays for an item
                                    # that is not EQUIPMENT (SCRAP, ROCK, a good
                                    # where no role prices it: no station sells
                                    # those at item_price in a run)
    # (19.18.16.2, the owner 2026-12-16: buy and sell never CROSS) EQUIPMENT
    # (a weapon, a utility, a part: EQUIP_FLAGS) is paid for at sell_eq +
    # sell_eqk x the band % of its VALUE - the band the station's faction's
    # standing >> 2 (-2..3, rrmsn.price_level's), no level and no draw - and
    # never ASKED for under buy_floor % of it; so the best sale anywhere
    # (85%) is under the cheapest buy anywhere (90%)
    sell_eq=76, sell_eqk=3, buy_floor=90,
    goods=176,                      # a good is in a market's stock if its draw is under
    # (19.18.16) THE FIVE GOODS MORE: stocked as the five are (`goods`),
    # priced g2bias% under the level where a station MAKES one, over it
    # where it WANTS one (g2_kind; proposed, the owner's to tune)
    g2bias=20,
    swap_pct=SWAP_PCT, swap_min=SWAP_MIN,   # a fit or a swap: 10% of the value, 25 CR at least (12.3)
    upg=UP_VALUE,                   # (12.7.5.3: grade 1's price; the grades' are UP_PRICE, at the level)
    pirate=3,                       # the faction whose stations stock no jump fuel (rrnav.FACTIONS)
    yard=150,                       # % of its ordinary sell price a RECYCLING YARD pays for
                                    # SCRAP (19.18.12; proposed)
)
# THE RECYCLING YARD (19.18.12, the owner 2026-12-08: "Sell it to a station.
# Sell it for more to a recycling yard"): a station whose name is the word
# YARDS (rrgal.STATION_WORDS) - no draw and no generator change, so NAV's
# scan and STN's record agree by reading the same name. It always keeps a
# MARKET, and pays STN_NUM['yard']% of its sell price for SCRAP.
YARD_WORD = b'YARDS'


assert YARD_WORD == b'YARDS'          # (STN's st_s_yards, NAV's nv_s_yards)


def is_yard(name):
    n = name.encode('latin-1') if isinstance(name, str) else bytes(name)
    return n[:len(YARD_WORD)] == YARD_WORD
# the services a station does NOT offer, a bit each (the link's RRSL_SVC and
# the record's: RRSS_*). REFUEL off is only ever the link's (a test, a later
# TANKER's); JFUEL is the jump fuel not stocked (subspace still sold)
SVC_REPAIR, SVC_REARM, SVC_REFUEL, SVC_JFUEL, SVC_OUTFIT, SVC_MARKET = 1, 2, 4, 8, 16, 32
STN_GOODS = (I_ORE, I_FOOD, I_MEDICINE, I_MACHINES, I_LUXURIES)   # a market's goods
# (19.18.16) THE FIVE GOODS MORE, by a station's KIND and FACTION: (item,
# made at, wanted at), each a set of models (rrgal.M_*) and factions
# (rrfac.F_*). A station both makes and wants: it makes. Kept in the
# guest as two words a good (g2_bits): bit model & 15, bit faction + 9
_GM = dict(station=3, hub=22, spindle=23, refinery=24, bastion=25)
STN_GOODS2 = (
    # ICE: cut at the works and by the miners; ports and hubs drink it
    (I_ICE, ('refinery', 2), ('spindle', 'hub')),
    # ALLOYS: smelted at the works; forts and the Klang build with them
    (I_ALLOYS, ('refinery',), ('bastion', 6)),
    # CIRCUITS: the trade hubs, the Org and the Guild deal in them; the
    # works and the miners want them
    (I_CIRCUITS, ('hub', 5, 1), ('refinery', 2)),
    # MUNITIONS: the forts and the Feds' tollhouses; the pirates and the
    # Klang pay for them
    (I_MUNITIONS, ('bastion', 4), (3, 6)),
    # BOOTLEG: the pirates' union and the ports; the Klang and the Org buy
    (I_BOOTLEG, (3, 'spindle'), (6, 5)),
)
assert [g[0] for g in STN_GOODS2] == list(range(I_ICE, I_ICE + 5))


def g2_bits(where):
    """A STN_GOODS2 set -> its guest word: bit model & 15 a model, bit
    faction + 9 a faction (models 3 22 23 24 25: bits 3 6 7 8 9; factions
    1-6: bits 10-15; model 0, a record of no POI, bit 0 - in no set)"""
    b = 0
    for w in where:
        b |= 1 << (_GM[w] & 15) if isinstance(w, str) else 1 << (w + 9)
    return b


def station_bits(model, faction):
    return 1 << (model & 15) | (1 << (faction + 9) if 0 < faction < 7 else 0)


def g2_kind(st, it):
    """A good of STN_GOODS2 at a station -> 1 it makes it, 2 it wants it, 0
    neither (any other item: 0)"""
    if not I_ICE <= it < I_ICE + len(STN_GOODS2):
        return 0
    _, mk, wn = STN_GOODS2[it - I_ICE]
    sb = station_bits(st.get('model', 0), st.get('faction', 0))
    return 1 if sb & g2_bits(mk) else 2 if sb & g2_bits(wn) else 0


# A MARKET'S GOODS, in its draws' and its rows' order: the five (the INTEL
# page's, 21.15.4, whose draws are the first five) and the five more
DRAW_GOODS = STN_GOODS + tuple(g[0] for g in STN_GOODS2)     # station_rec's ten goods' draws
# (28.11.2, C1) the market's THIRTEEN: the ten and the three contraband
# goods appended. The record still takes the ten draws (so no station's
# weapon or utility picks move); the trade engine (28.3) decides the stock
MKT_GOODS = DRAW_GOODS + (I_GIGGLEGAS, I_GUNPARTS, I_HOTGOODS)
STOCK_N = len(MKT_GOODS) + 4    # a market's rows at most: the goods, two weapons, two utilities
NO_POI = 0xFF                   # a station record with no POI (no station in the record)
STN_IW0, STN_IU0 = 13, 30       # weapon w's ITEM is STN_IW0 + w, utility u's STN_IU0 + u


def _lcg(sd):
    sd = (sd * 25173 + 13849) & 0xFFFF
    return sd, sd >> 8


def shop_weapons(tier):
    """The weapons a station of this tier can sell: not loot, not rare, not
    an AUTO, its shop tier at most the station's (12.7.3's `tier`)."""
    return [i for i in range(1, W_N) if WEAPONS[i]['form'] != WT_AUTO
            and not WEAPONS[i]['flags'] & (WF_LOOT | WF_RARE) and WEAPONS[i]['tier'] <= tier]


F_SCALLY = 3            # rrfac's SCALLYWAGS (UF_FENCE's shop)


def shop_utils(tier, faction=0):
    """(28.11.9) a LOOT row is in no shop but a FENCE one's at a SCALLYWAGS
    station"""
    def ok(f):
        if f & UF_LATER:
            return False
        return not f & UF_LOOT or (f & UF_FENCE and faction == F_SCALLY)
    return [i for i in range(1, U_N) if ok(UTILITIES[i]['flags']) and UTILITIES[i]['tier'] <= tier]


def _pick2(sd, pool, two):
    """Two distinct rows of `pool` by two draws (the second only used when
    `two`): one MUL each, no DIV."""
    sd, d0 = _lcg(sd)
    sd, d1 = _lcg(sd)
    n = len(pool)
    if not n:
        return sd, []
    k = (d0 * n) >> 8
    out = [pool[k]]
    if two and n > 1:
        k2 = k + 1 + ((d1 * (n - 1)) >> 8)
        out.append(pool[k2 - n if k2 >= n else k2])
    return sd, out


# THE TANKER (F2, REGULUS-SPEC 17.8.2): a "station" in open space - the
# services it does NOT offer (REFUEL and MARKET it does, jump fuel it has none)
TANKER_SVC = SVC_REPAIR | SVC_REARM | SVC_JFUEL | SVC_OUTFIT
TANKER_LINK = 0xFF              # the link's RRSL_STN for it (rrabi RRSL_TANKER)


def station_rec(seed, poi, tier, model=0, faction=0, home=False, name='STATION', fodds=0,
                tanker=False, first=False, draws=False, hother=False):
    """THE STATION RECORD (19.18), a pure function of the system's seed, the
    station's POI index, the danger tier, its model and faction, and whether
    it is the home system's first station - so a station is the same every
    visit and the guest makes it again (STN's st_srec) from the same bytes.
    The draws, in order, from rrgal.mix(seed, poi): REPAIR, REARM, OUTFIT,
    MARKET, JUMP FUEL, the ten goods (MKT_GOODS: since 19.18.16 the five
    and the five more), two for the weapons, two for the utilities - every
    draw taken whatever it decides."""
    import rrgal as G_
    N_ = STN_NUM
    tier = min(tier, TIER_MAX)
    sd = G_.mix(seed & 0xFFFF, poi)
    stseed = sd
    svc = 0
    for bit, odds in ((SVC_REPAIR, 'odds_repair'), (SVC_REARM, 'odds_rearm'),
                      (SVC_OUTFIT, 'odds_outfit'), (SVC_MARKET, 'odds_market')):
        sd, d = _lcg(sd)
        svc |= 0 if d < N_[odds] else bit
    sd, d = _lcg(sd)
    # (GENVER 10, REGULUS-SPEC 27.5) a FUEL NODE's (the record's byte 15 not
    # 0) first station always, its others under the byte; elsewhere never
    jump = bool(fodds) and (first or home or d < fodds)
    if home:                            # the home's first station: everything
        svc, jump = 0, False            # but JUMP FUEL (27.6.1, 2026-12-12: the
    elif hother:                        # run starts here); every OTHER station
        jump = True                     # of the home stocks jhome
    svc |= 0 if jump else SVC_JFUEL
    stock = []
    for it in DRAW_GOODS:               # (C1, 28.9: the draws taken, deciding
        sd, d = _lcg(sd)                # nothing - the trade engine stocks the
        if draws and d < N_['goods']:   # goods, sys_station's `run`; `draws`:
            stock.append(it)            # the INTEL page's key prices, until C2)
    sd, ws = _pick2(sd, shop_weapons(tier), tier >= 2)
    sd, us = _pick2(sd, shop_utils(tier, faction), tier >= 3)
    stock += [weapon_item(w) for w in ws] + [util_item(u) for u in us]
    yard = is_yard(name) and poi != NO_POI
    if yard:
        svc &= ~SVC_MARKET              # (19.18.12) a yard always buys
    if svc & SVC_MARKET:
        stock = []
    jamt = station_jamt(seed, poi, tier, model, faction, home, fodds, first, hother) if jump else 0
    if tanker:                          # (F2) THE TANKER: REFUEL (subspace) and
        svc, stock, jamt, name = TANKER_SVC, [], 0, 'TANKER'    # SELL alone
    return dict(seed=stseed, poi=poi, tier=tier, svc=svc, level=N_['level'][tier], stock=stock,
                name=name, jamt=jamt, jrem=jamt, yard=yard, tanker=tanker, model=model, faction=faction)


def with_sold(st, sold):
    """The record with the run's lanes SOLD here (fsold_get): jrem left."""
    return dict(st, jrem=max(0, st.get('jamt', 0) - sold))


def sys_station(sysb, spoi, node, home, stands=None, run=None):
    """The station STN opens on, from the SYSTEM RECORD's bytes (rrnav
    system_bytes; the guest's RRST_SYS) and the link's RRSL_STN (the
    station's POI + 1; 0: the record's first station): -> station_rec. No
    station there (or the link's POI not one): the record of NO_POI.
    `stands`: IN A RUN, the run's six STANDING bytes (REGULUS-SPEC 24.10,
    M4R) - the price level moved by the station's faction's
    (rrmsn.price_level)."""
    st = _sys_station(sysb, spoi, node, home)
    f = st.get('faction', 0)
    if stands is not None and 1 <= f <= 6:
        import rrmsn as M_
        v = stands[f - 1]
        v = v - 256 if v & 0x80 else v
        st = dict(st, level=M_.price_level(st['level'], v), band=v >> 2)   # (19.18.16.2)
    if run is not None:
        st = with_trade(st, run, sysb)
    return st


def with_trade(st, run, sysb):
    """(C1, 28.14) the record DOCKED in a run: a station of the record's
    first three with a MARKET gets HERE's trade (here_market: st['trade']),
    its stock the goods with stock left in the market's order and then its
    weapons and utilities; st['_ctx'] what a deal and a sale need"""
    if st['poi'] == NO_POI or st.get('tanker') or st['svc'] & SVC_MARKET:
        return st
    m = here_market(run, sysb, st['poi'], st['level'])
    if not any(d['role'] for d in m.values()):
        return st
    goods = [it for it in TRADE_GOODS if m[it]['stock']]
    return dict(st, trade=m, stock=goods + [x for x in st['stock'] if x not in m],
                _ctx=(run, sysb))


def trade_sale(st, it, q):
    """the credits q units of trade good `it` fetch at the docked station"""
    run, sysb = st['_ctx']
    return here_sale(run, sysb, st['poi'], st['level'], it, q)[0]


def _sys_station(sysb, spoi, node, home):
    import rrnav as N
    npoi, nzone, nenc = sysb[3], sysb[4], sysb[5]
    seed = struct.unpack_from('<H', sysb, 10)[0]
    tier = sysb[13]
    st_ = [i for i in range(npoi) if sysb[16 + 16 * i + 5] == N.K_STATION]
    if spoi == TANKER_LINK:             # (F2, 17.8.2) the tanker's dock
        return station_rec(seed, NO_POI, tier, tanker=True)
    p = (spoi - 1) if spoi else (st_[0] if st_ else None)
    gate = p is not None and p < npoi and sysb[16 + 16 * p + 5] == N.K_GATE
    if p is None or (p not in st_ and not gate):
        return station_rec(seed, NO_POI, tier)
    q = 16 + 16 * p
    nb = 16 + 16 * npoi + 8 * nzone + 16 * nenc + 8 * p
    name = sysb[nb:nb + 8].split(b'\0')[0].decode('latin-1')
    # (REGULUS-SPEC 17.12.7) A GATE speaks for the gate controller's talk:
    # its own name, the system's PRIMARY (SY+14) as its faction - the
    # dockmaster's face is the holder's
    return station_rec(seed, p, tier, sysb[q + 8], sysb[14] if gate else sysb[q + 10],
                       bool(node == home and st_ and p == st_[0]), name, sysb[15],
                       first=bool(st_ and p == st_[0]),
                       hother=bool(node == home and p in st_ and p != st_[0]))


def station_jamt(seed, poi, tier, model=0, faction=0, home=False, fodds=0, first=False,
                 hother=False):
    """The station's JUMP FUEL STOCK in UNITS (19.18.10, REGULUS-SPEC 27.5;
    the guest's fu_stock, shared by NAV and SCR, and STN's st_srec), 0: it
    stocks none. The SYSTEM's byte 15 `fodds` (GENVER 10) is 0 off a FUEL
    NODE - no station stocks; on one, the system's FIRST station (`first`)
    always stocks and the others when the fifth draw (station_rec's: four
    skipped) is under `fodds`. The amount: jamt_lo + the fifth LCG state's
    bit 6 (1 or 2), a refinery jref more, at most jmax. THE HOME NODE
    (27.6.1, the owner's amendment of 2026-12-12): its first station
    (`home`), where a NEW RUN starts docked, stocks NONE, and every OTHER
    station of it (`hother`) always stocks jhome - so the first system's
    fuel is a flight away, whatever byte 15 says."""
    import rrgal as G_
    if home:
        return 0
    if hother:
        return FUEL['jhome']
    if not fodds:
        return 0
    sd = G_.mix(seed & 0xFFFF, poi)
    for _ in range(5):
        sd, d = _lcg(sd)
    ref = model == G_.M_REFINERY
    if not first and not d < fodds:
        return 0
    return min(FUEL['jmax'], FUEL['jamt_lo'] + ((sd >> 6) & 1) + (FUEL['jref'] if ref else 0))


def station_jstock(seed, poi, tier, model=0, faction=0, home=False, fodds=0, first=False,
                   hother=False):
    """Does the station at POI `poi` stock JUMP fuel at all (station_jamt
    not 0)? (18.20.1; whether any is LEFT is the sold table's.)"""
    return station_jamt(seed, poi, tier, model, faction, home, fodds, first, hother) > 0


# THE STATIONS' RUN RECORDS (19.18.10): what the run remembers of each
# station it has dealt with - the jump fuel it has BOUGHT there (so a
# station sells out and stays sold out) and whether it has HAILED the
# player (RRFS_GREET: the first docking's greeting, the conversation's
# bit) - in run_stns, 72 bytes of the RUN block (24 until RR_ABI 104: the
# owner, 2026-12-08, "Lets double to 24, or if its only a few bytes, 36 since
# we're going to have to add a good chunk of things (like comets, rock
# fields, etc)" - 36 fit the save's slot record with 52 bytes to spare, so
# the file did not grow). STNREC_N entries of two bytes, filled from
# the first: db flags | node (RRFS_LIVE in use, RRFS_GREET, RRFS_SPARE free,
# the node 0..31 in RRFS_NODE), db poi << 4 | jump-fuel lanes sold (a part
# lane bought takes a whole lane of stock). Full, a new station's record
# drops the OLDEST (the first, the rest moved up): that station has its
# stock back, and hails again.
STNREC_N = 36
STNREC_BYTES = 2 * STNREC_N
RRFS_LIVE, RRFS_GREET, RRFS_SPARE, RRFS_NODE = 0x80, 0x40, 0x20, 0x1F
RRFS_WORKED = RRFS_SPARE        # (RR_ABI 96, 12.10.10) a PLACE's once-only bit:
                                # a WRECK's or a BELT's record - worked this run


def _stnrec_at(tbl, node, poi):
    assert 0 <= node <= RRFS_NODE and 0 <= poi < 16
    for k in range(STNREC_N):
        if tbl[2 * k] & RRFS_LIVE and tbl[2 * k] & RRFS_NODE == node and tbl[2 * k + 1] >> 4 == poi:
            return k
    return None


def stnrec_get(tbl, node, poi):
    """A station's run record -> (flags, lanes sold): (0, 0) with none."""
    k = _stnrec_at(tbl, node, poi)
    if k is None:
        return 0, 0
    return tbl[2 * k] & ~RRFS_NODE & 0xFF, tbl[2 * k + 1] & 15


def stnrec_put(tbl, node, poi, flags=None, sold=None, masks=None):
    """The table with the station's record made (if new: LIVE, nothing sold;
    full, the oldest with nothing sold dropped - else the oldest: 27.5) and `flags` (RRFS_GREET, RRFS_SPARE: LIVE is
    kept) and `sold` (lanes, at most 15) set where given -> bytes. `masks`
    (RR_ABI 180, 24.9.1: run_bmask's 18 bytes, a bytearray changed in
    place): each record's BOARD'S TAKEN ROWS nibble - a dropped record's
    dropped with it, the rest moved down one; a record made, its nibble 0
    (NAV's sr_make)."""
    t = bytearray(tbl)
    k = _stnrec_at(t, node, poi)
    if k is None:
        k = next((k for k in range(STNREC_N) if not t[2 * k] & RRFS_LIVE), None)
        if k is None:               # (REGULUS-SPEC 27.5) full: the oldest with
            d = next((j for j in range(STNREC_N) if not t[2 * j + 1] & 15), 0)  # nothing sold
            t = t[:2 * d] + t[2 * d + 2:] + bytes(2)
            k = STNREC_N - 1
            if masks is not None:
                nib = [bmask_get(masks, j) for j in range(STNREC_N)]
                nib = nib[:d] + nib[d + 1:] + [0]
                masks[:] = bytes(nib[2 * i] | nib[2 * i + 1] << 4 for i in range(STNREC_N // 2))
        t[2 * k], t[2 * k + 1] = RRFS_LIVE | node, poi << 4
        if masks is not None:
            masks[k >> 1] &= 0xF0 if not k & 1 else 0x0F
    if flags is not None:
        t[2 * k] = RRFS_LIVE | (flags & (RRFS_GREET | RRFS_SPARE)) | node
    if sold is not None:
        t[2 * k + 1] = poi << 4 | min(15, sold)
    return bytes(t)


BMASK_BYTES = STNREC_N // 2     # (RR_ABI 180, 24.9.1) run_bmask: a nibble a record


def bmask_get(masks, k):
    """record k's BOARD'S TAKEN ROWS (24.9.1): run_bmask's nibble k"""
    return masks[k >> 1] >> (4 * (k & 1)) & 15


def board_taken(tbl, masks, node, poi):
    """(24.9.1) the station's board's TAKEN ROWS (bit r: draw row r) - its run
    record's nibble, 0 with no record (STN's st_bget)"""
    k = _stnrec_at(tbl, node, poi)
    return 0 if k is None else bmask_get(masks, k)


def board_take(tbl, masks, node, poi, row):
    """(24.9.1) draw row `row` of the station's board TAKEN: its record made
    (stnrec_put, masks rotated with it) and the nibble's bit set (STN's
    st_tmsn) -> the table; masks changed in place"""
    t = stnrec_put(tbl, node, poi, masks=masks)
    k = _stnrec_at(t, node, poi)
    masks[k >> 1] |= 1 << (row + 4 * (k & 1))
    return t


def fsold_get(tbl, node, poi):
    """Lanes of jump fuel the run has bought at (node, poi): 0 with no record."""
    return stnrec_get(tbl, node, poi)[1]


def fsold_add(tbl, node, poi, lanes):
    """The table after `lanes` more were bought at (node, poi)."""
    assert lanes >= 0, 'fsold_add: %d lanes (a purchase is never negative: afford)' % lanes
    return stnrec_put(tbl, node, poi, sold=fsold_get(tbl, node, poi) + lanes)


def greeted(tbl, node, poi):
    """Has the station hailed the player this run (RRFS_GREET)?"""
    return bool(stnrec_get(tbl, node, poi)[0] & RRFS_GREET)


def greet(tbl, node, poi):
    """The table with the station marked as having hailed the player."""
    return stnrec_put(tbl, node, poi, flags=stnrec_get(tbl, node, poi)[0] | RRFS_GREET)


def docked_start(blk, sysb):
    """NEW RUN's DOCKED START (REGULUS-SPEC 20.7, 18.22): the RUN block once
    the run's first STATION screen has opened at home - STN's st_dock marks
    the station it docks at GREETED (docking by any route greets), so the
    home station does not hail the run that starts there. `blk` a v3 RUN
    block (new_run's: saved before the station opens, so new_slot's record
    carries no greeting), `sysb` the home system's record -> bytes."""
    b = bytearray(blk)
    poi = first_station(sysb)
    if poi < 0:
        return bytes(b)
    at = run3_at('run_stns')
    b[at:at + STNREC_BYTES] = greet(b[at:at + STNREC_BYTES], b[run3_at('run_node')], poi)
    return bytes(b)


def record_sold(sysb, tbl, node):
    """THE ARRIVAL's stamp (NAV, nv_fsold): each station POI's byte 15 the
    lanes the run has bought there (the sold table, for the system
    arrived in) - the record the STRANDED test reads, and the one F9's
    EVT_SYSREC carries, so a replay reads what the guest did."""
    import rrnav as N
    b = bytearray(sysb)
    for i in range(b[3]):
        q = 16 + 16 * i
        if b[q + 5] == N.K_STATION:
            b[q + 15] = fsold_get(tbl, node, i)
    return bytes(b)


def sys_stocks(sysb, home=False):
    """Does a station of this SYSTEM RECORD (rrnav system_bytes) still HAVE
    jump fuel - its stock past the lanes sold there (its POI's byte 15,
    record_sold's)? `home`: the record is the run's home node's (its first
    station stocks none, its others jhome: 27.6.1). The STRANDED test's other half (18.20.1)."""
    import rrnav as N
    npoi = sysb[3]
    seed = struct.unpack_from('<H', sysb, 10)[0]
    tier = sysb[13]
    st_ = [i for i in range(npoi) if sysb[16 + 16 * i + 5] == N.K_STATION]
    for p in st_:
        q = 16 + 16 * p
        if station_jamt(seed, p, tier, sysb[q + 8], sysb[q + 10], home and p == st_[0], sysb[15],
                        p == st_[0], home and p != st_[0]) > sysb[q + 15]:
            return True
    return False


# STRANDING'S FACTS (REGULUS-SPEC 27.7): what the STRANDED test reads of
# the run beside the NAV block's tank, folded into ONE BYTE - an arrival's
# EVT_SYSREC carries it as the record's head byte 2 (`sfacts`; 1 as
# generated; RRST_SYS itself keeps the 1, NAV's RRLN_SFACT the byte) - so
# a replay reads what the guest did, as the stations' sold units in their
# POIs' byte 15 (record_sold) let it: bits 0-1 CMIN, the least lane
# cost out of the node (F); bit 2 SF_UNVIS, some POI of the system not BEEN
# AT (P); bits 4-7 the most units ONE station still has AND the bank pays
# for at its price (A), at most 15. NAV's nv_sfacts writes it at every test.
SF_UNVIS = 4
SF_BUYSH = 4


def strand_facts(g, blk, sysb, node, here=None):
    """The facts byte of node `node` (27.7): `g` the galaxy (rrgal.cmin),
    `blk` the RUN block v3 (run_vmap, run_credits, run_stns, the standing in
    run_msn), `sysb` the system record STAMPED with the units sold
    (record_sold), `here` a POI to count as BEEN AT (the arrival's gate,
    whose bit si_tick sets that tick). A station counts when it docks the
    player (standing over rrmsn.REP_BAR) and has stock left; its unit price
    is price(st, price_j) at the standing-moved level (sys_station)."""
    import rrgal as G_
    import rrmsn as M_
    cm = G_.cmin(g, node)
    npoi = sysb[3]
    vm = struct.unpack_from('<H', blk, run3_at('run_vmap') + 2 * node)[0]
    if here is not None:
        vm |= 1 << here
    full = (1 << npoi) - 1
    f = cm | (SF_UNVIS if vm & full != full else 0)
    cr, = struct.unpack_from('<I', blk, run3_at('run_credits'))
    so = run3_at('run_msn') + M_.O_STAND
    stands = blk[so:so + 6]
    home = node == g['home']
    seed = struct.unpack_from('<H', sysb, 10)[0]
    tier = sysb[13]
    st_ = [i for i in range(npoi) if sysb[16 + 16 * i + 5] == _N().K_STATION]
    best = 0
    for p in st_:
        q = 16 + 16 * p
        left = station_jamt(seed, p, tier, sysb[q + 8], sysb[q + 10], home and p == st_[0],
                            sysb[15], p == st_[0], home and p != st_[0]) - (sysb[q + 15] & 15)
        if left <= 0:
            continue
        fa = sysb[q + 10]
        sv = 0
        if 1 <= fa <= 6:
            sv = stands[fa - 1] - 256 if stands[fa - 1] & 0x80 else stands[fa - 1]
            if not M_.dock_ok(sv):
                continue
        lvl = M_.price_level(STN_NUM['level'][min(tier, TIER_MAX)], sv)
        u = max(1, FUEL['price_j'] * lvl // 100)
        best = max(best, min(left, cr // u, 15))
    return f | best << SF_BUYSH


def _N():
    import rrnav as N
    return N


# THE FACTS OF A SYSTEM SEEN (REGULUS-SPEC 21.14, RR_ABI 110): what the
# galaxy scan shows in place of its FORECAST for the node the run is in and
# every node it has visited - read off the system's own record when NAV is
# there (NEW RUN's home, every arrival, every LAUNCH from a station - the
# only place a stock is bought: "as you last saw it"), kept in the RUN block's run_facts (saved). A SUPPLY byte a node -
# bits 0-1 the stations (at most 3), 2-3 the jump fuel (FA_NOFACTS no record,
# FA_NONE no station stocks it, FA_SOLD one still has some, FA_OUT stocked
# and all bought out by this run), 4-7 a service offered by a station there
# (REPAIR, REARM, OUTFIT, MARKET) - then a HAZARD nibble a node (NEBULA,
# PULSAR, ROCK FIELD, SALVAGE: a belt or a wreck).
FA_NOFACTS, FA_NONE, FA_SOLD, FA_OUT = 0, 1, 2, 3
FA_SVC = ((SVC_REPAIR, 0x10), (SVC_REARM, 0x20), (SVC_OUTFIT, 0x40), (SVC_MARKET, 0x80))
FH_NEBULA, FH_PULSAR, FH_ROCKS, FH_SALVAGE = 1, 2, 4, 8
FACTS_N = 32
FACTS_BYTES = FACTS_N + FACTS_N // 2


def node_facts(sysb, tbl, node, home=False):
    """(supply, hazards) of the SYSTEM RECORD `sysb` (rrnav system_bytes) of
    node `node`, the run's sold table `tbl` (run_stns) - the guest's fa_stamp
    (NAV, rrfacts.inc). `home`: the record is the run's home node's (its first
    station has everything)."""
    import rrnav as N
    import rrgal as G_
    npoi, nzone, nenc = sysb[3], sysb[4], sysb[5]
    seed = struct.unpack_from('<H', sysb, 10)[0]
    tier = sysb[13]
    nst, svc, stocked, has, haz = 0, 0, False, False, 0
    first = True
    for p in range(npoi):
        q = 16 + 16 * p
        k = sysb[q + 5]
        if k not in N.BODIES and sysb[q + 9] & 15:
            continue                    # (22.3) a SITE is no fact of the system's
        if k == N.K_STATION:
            nst += 1
            nb = 16 + 16 * npoi + 8 * nzone + 16 * nenc + 8 * p
            name = sysb[nb:nb + 8].split(b'\0')[0].decode('latin-1')
            r = station_rec(seed, p, tier, sysb[q + 8], sysb[q + 10], home and first, name, sysb[15],
                            first=first, hother=home and not first)
            first = False
            for bit, fb in FA_SVC:
                if not r['svc'] & bit:
                    svc |= fb
            if r['jamt']:
                stocked = True
                if r['jamt'] > fsold_get(tbl, node, p):
                    has = True
        elif k == N.K_NEBULA:
            haz |= FH_NEBULA
        elif k == N.K_BELT:
            haz |= FH_SALVAGE | (FH_ROCKS if sysb[q + 15] & 15 == N.FORM_ROCKS else 0)
        elif k == N.K_WRECK:
            haz |= FH_SALVAGE
        elif k == N.K_SUN and p == 0 and sysb[q + 15] & 15 == N.BT.KIND_ID['pulsar']:
            haz |= FH_PULSAR
    fuel = FA_SOLD if has else FA_OUT if stocked else FA_NONE
    return min(3, nst) | fuel << 2 | svc, haz


def facts_get(tbl, node):
    """run_facts' (supply, hazards) of `node`; None when it has no record."""
    sup = tbl[node]
    if not (sup >> 2) & 3:
        return None
    return sup, (tbl[FACTS_N + (node >> 1)] >> (4 * (node & 1))) & 15


def facts_put(tbl, node, f):
    """run_facts with node's (supply, hazards) written -> bytes."""
    t = bytearray(tbl)
    t[node] = f[0]
    k = FACTS_N + (node >> 1)
    sh = 4 * (node & 1)
    t[k] = (t[k] & ~(15 << sh) & 0xFF) | f[1] << sh
    return bytes(t)


# THE MARKET KEY (REGULUS-SPEC 21.15.4, RR_ABI 113): WHERE a node's markets
# are, two bytes a node in run_mkey - every price follows from the galaxy
# seed, the node, its tier and these (station_rec, item_price): bits 0-3,
# 4-7, 8-11 the record's first three stations' POIs in record order (0 none:
# POI 0 is the star), bits 12-14 that station a YARD, bit 15 VALID. NAV's
# fa_stamp writes it with the facts.
MK_VALID = 0x8000


def market_key(sysb):
    """The SYSTEM RECORD's market key (fa_stamp's)."""
    import rrnav as N
    npoi, nzone, nenc = sysb[3], sysb[4], sysb[5]
    key, k = MK_VALID, 0
    for p in range(npoi):
        if sysb[16 + 16 * p + 5] != N.K_STATION or k == 3:
            continue
        nb = 16 + 16 * npoi + 8 * nzone + 16 * nenc + 8 * p
        key |= p << (4 * k)
        if is_yard(sysb[nb:nb + 8].split(b'\0')[0]):
            key |= 0x1000 << k
        k += 1
    return key


def market_kinds(sysb):
    """(28.6) THE STATIONS' KINDS fa_stamp writes beside the key: the key's
    three stations' kinds (MODEL_KIND), two bits each in key order"""
    import rrnav as N
    npoi = sysb[3]
    out, k = 0, 0
    for p in range(npoi):
        if sysb[16 + 16 * p + 5] != N.K_STATION or k == 3:
            continue
        out |= MODEL_KIND.get(sysb[16 + 16 * p + 8], K_PLAIN) << (2 * k)
        k += 1
    return out


assert (0xDA >> 0 & 3, 0xDA >> 2 & 3, 0xDA >> 4 & 3, 0xDA >> 6 & 3) == (2, 2, 1, 3)    # (rrfacts FA_KINDS)


def key_stations(gseed, node, tier, key, home):
    """The station records a VALID key names (their market, stock and
    prices: station_rec with the system seed rrgal.mix(gseed, node), the
    node's tier; `home` - the node is the run's home: its first station
    has everything). Jump fuel is not the key's (no model, faction or odds)."""
    import rrgal as G_
    seed = G_.mix(gseed & 0xFFFF, node)
    out = []
    for k in range(3):
        p = (key >> (4 * k)) & 15
        if p:
            out.append(station_rec(seed, p, tier, home=home and not k, draws=True,
                                   name='YARDS' if key & (0x1000 << k) else 'STATION'))
    return out


def key_prices(gseed, node, tier, key, home):
    """-> {good: (ask, bid)} over the five STN_GOODS: the LOWEST ask among
    the node's markets that stock it (None: none does) and the HIGHEST bid
    among its markets (None: no market). {} without a valid key or market."""
    if not key & MK_VALID:
        return {}
    out = {}
    for st in key_stations(gseed, node, tier, key, home):
        if st['svc'] & SVC_MARKET:
            continue
        for it in STN_GOODS:
            a, b = out.get(it, (None, None))
            if it in st['stock']:
                pr = item_price(st, it)
                a = pr if a is None else min(a, pr)
            sp = sell_price(st, it)
            b = sp if b is None else max(b, sp)
            out[it] = (a, b)
    return out


def intel_goods(prices, first_pays=(), first_sells=()):
    """THE INTEL PAGE's two lines (21.15.6): -> (pays, sells), each up to
    two (good, CR): the goods it PAYS most for against their value (bid x
    the other's value, the greater first; equal: the lower id first) and
    the goods it SELLS cheapest against their value (stocked ones, the
    lesser first)."""
    val = {it: ITEMS[it]['value'] for it in prices}
    order = TRADE_GOODS if all(it in TRADE_GOODS for it in prices) else sorted(prices)
    bids = [(it, prices[it][1]) for it in order if it in prices and prices[it][1]]
    asks = [(it, prices[it][0]) for it in order if it in prices and prices[it][0]]

    def top(lst, better):
        out = []
        for it, v in lst:                       # insertion in id order: two kept
            k = len(out)
            while k and better(it, v, *out[k - 1]):
                k -= 1
            out.insert(k, (it, v))
            del out[2:]
        return out
    def first(f, cmp):                  # (28.7, C2) DEMANDS / PRODUCES first
        return lambda i, v, j, w: (i in f and j not in f) or ((i in f) == (j in f) and cmp(i, v, j, w))
    pays = top(bids, first(first_pays, lambda i, v, j, w: v * val[j] > w * val[i]))
    sells = top(asks, first(first_sells, lambda i, v, j, w: v * val[j] < w * val[i]))
    return pays, sells


def with_link(st, svc):
    """The record as STN uses it: the link's RRSL_SVC (services a test or a
    later TANKER takes away) ORed into the record's."""
    return dict(st, svc=st['svc'] | svc)


def price(st, base):
    """A service's unit at the station's level: max(1, base x level / 100)."""
    return max(1, base * st['level'] // 100)


def is_equip(it):
    """(19.18.16.2) EQUIPMENT: a bare weapon, utility or part (EQUIP_FLAGS;
    the ids I_EQ0..I_EQ1 - 1, one run of the table, STN's range test)"""
    return I_EQ0 <= it < I_EQ1


def sell_eq(st):
    """(19.18.16.2) the % of an EQUIPMENT item's VALUE a station pays: a
    TANKER's tanker_sell, else sell_eq + sell_eqk x the standing's band
    (st['band']: the station's faction's standing >> 2; none, 0)"""
    if st.get('tanker'):
        return FUEL['tanker_sell']
    return STN_NUM['sell_eq'] + STN_NUM['sell_eqk'] * st.get('band', 0)


def item_price(st, it, value=None):
    """What a station asks for an item (a unit): its value x (the level + the
    item's own variation at this station) / 100, at least 1. The variation
    is one LCG step of seed ^ item x 40503: -vary..+vary; (19.18.16) one of
    the five goods more g2bias under at a station that makes it, over at
    one that wants it. (19.18.16.2) EQUIPMENT never under buy_floor % of
    its value."""
    tr = st.get('trade')
    if tr and it in tr and value is None:   # (C1, 28.4) a trade good: its role's
        return tr[it]['ask']                # ask (g2bias retired)
    v = ITEMS[it]['value'] if value is None else value
    _, d = _lcg((st['seed'] ^ (it * 40503)) & 0xFFFF)
    var = ((d * (2 * STN_NUM['vary'] + 1)) >> 8) - STN_NUM['vary']
    p = max(1, v * (st['level'] + var) // 100)
    if is_equip(it) and BUY_FLOOR:
        p = max(p, v * STN_NUM['buy_floor'] // 100)
    return p


BUY_FLOOR = True        # (red arms' switches: 19.18.16.2's floor, its value rule)
SELL_EQ_RULE = True


def sell_price(st, it, value=None, arm=None):
    """What a station pays for an item (a unit): its own price x sell / 100
    - an UPGRADED INSTANCE's priced as its bare item, at its value (the bare
    one's and half its upgrades', item())."""
    if it >= I_ARMOURY:
        x = item(it, arm)
        it, value = x.get('base', 0), x['value']
    tr = st.get('trade')
    if tr and it in tr:                 # (C1, 28.4) a trade good: its role's bid
        return tr[it]['bid']            # for one more unit (0: not bought)
    if SELL_EQ_RULE and (st.get('tanker') or is_equip(it)):    # (19.18.16.2) a %
        v = ITEMS[it]['value'] if value is None else value    # of the VALUE (F2:
        return v * sell_eq(st) // 100                         # the tanker's, all)
    p = item_price(st, it, value) * (FUEL['tanker_sell'] if st.get('tanker')
                                     else STN_NUM['sell']) // 100   # (F2: half value)
    if it == I_SCRAP and st.get('yard'):
        p = p * STN_NUM['yard'] // 100      # (19.18.12) a recycling yard
    return p


def sell(credits, h, i, st=None, arm=None, qty=None):
    """SELL a stack: the cell's stack - or `qty` of it, held in 1..its count
    (19.18.15: qty_clamp) - at a station's sell_price (st None: its value -
    an UPGRADED INSTANCE's with half its upgrades', item()), credits
    saturating at CR_MAX; mission cargo and KEEP items are not for sale. ->
    (credits, hold, sold). The cell emptied when none is left. (Selling an
    instance frees its ARMOURY entry: the caller's, stn_take.)"""
    it, n = h[i]
    x = item(it, arm) if it else None
    if not it or x['flags'] & (ITF_MISSION | ITF_KEEP):
        return credits, list(h), False
    q = n if qty is None else qty_clamp(qty, n)
    tr = st.get('trade') if st else None
    if tr and it in tr:                 # (C1, 28.5) a trade good: at most the
        if not tr[it]['bid']:           # units it takes, each at its bid
            return credits, list(h), False
        q = min(q, tr[it]['capleft'])
        cr = trade_sale(st, it, q)
    h = list(h)
    h[i] = (0, 0) if q == n else (it, n - q)
    if not (tr and it in tr):
        cr = q * (x['value'] if st is None else sell_price(st, it, None, arm))
    return min(CR_MAX, credits + cr), h, True


def qty_clamp(q, mx):
    """THE QUANTITY (REGULUS-SPEC 19.18.15): q held in 1..mx, no wrap (None:
    mx - REARM's start and SELL's); 0 when there is no unit to trade."""
    if not mx:
        return 0
    return mx if q is None else max(1, min(q, mx))


def qty_key(q, key, mx, step=1):
    """LEFT ('l') or RIGHT ('r') on a selected trade: q a step down or up,
    clamped to 1..mx (a held key's repeats are keys)."""
    q = qty_clamp(q, mx)
    if key == 'l':
        return max(1, q - step) if mx else 0
    if key == 'r':
        return min(mx, q + step)
    return q


def afford(credits, need, unit):
    """As many of `need` units at `unit` as the credits buy: -> n, never
    under 0. STN's st_afford divides an UNSIGNED dword bank, which cannot
    go below 0; a host bank can (rrecon's measurement player is granted the
    fuel a lane needs at the base unit, broke or not), and `credits // unit`
    of a negative bank is NEGATIVE - a REFUEL of -1 lanes made fsold_add
    write `poi << 4 | -1` (the "overflow" in 23 of round 3's 100 no-mission
    runs) and a REARM of -n rounds refunded credits. 0 of anything, as the
    guest buys with an empty bank."""
    return max(0, min(need, credits // unit))


def rearm_list(v):
    """REARM's purchases in their order (19.18): the GUN mount's rack, its
    reserve, the ALT's rack and reserve, the flares - (field, need, base
    unit) each. A mount on energy (no rack) or empty has none; a rack's
    full is its fit's (a stock fit's own rack, plan 10.3), a reserve's
    reserve() of it (the MAGAZINE grades counted)."""
    sh, k = v['ship'], v['cls']
    out = []
    for n in (PS_GUN, PS_ALT):
        f = mount_fit(k, n, sh['parts'][n], sh['upg'][2 * n:2 * n + 2])
        if f is None:
            continue
        wid, ups, rack = f
        full = WEAPONS[wid]['rack'] if rack is None else rack
        if not full:
            continue
        rnd = WEAPONS[wid]['rnd']
        out.append(('rack%d' % n, max(0, full - sh['ammo'][n]), rnd))
        out.append(('rsv%d' % n, max(0, reserve(wid, ups, full) - sh['rsv'][n]), rnd))
    out.append(('flares', max(0, CLASSES[k]['flares'] - sh['flares']), STN_NUM['flare']))
    return out


def _buy(v, st, lst, cap=None):
    """Each of a list's purchases in order, as many as the credits buy at
    the station's unit - and, with a `cap` (REARM's QUANTITY, 19.18.15), as
    many as are left of it -> (credits, ship)."""
    cr = v['credits']
    sh = dict(v['ship'], ammo=list(v['ship']['ammo']), rsv=list(v['ship']['rsv']))
    for f, need, base in lst:
        u = price(st, base)
        n = afford(cr, need if cap is None else min(need, cap), u)
        cr -= n * u
        if cap is not None:
            cap -= n
        if f.startswith('rack'):
            sh['ammo'][int(f[-1])] += n
        elif f.startswith('rsv'):
            sh['rsv'][int(f[-1])] += n
        else:
            sh[f] += n
    return cr, sh


def rearm_max(v, st):
    """REARM's MAX (19.18.15): the units REARM ALL buys - the purchases in
    order, each as many as the bank buys."""
    cr, n = v['credits'], 0
    for _, need, base in rearm_list(v):
        u = price(st, base)
        k = afford(cr, need, u)
        cr -= k * u
        n += k
    return n


def rearm_step(mx):
    """REARM's step a LEFT or RIGHT: a tenth of its MAX, rounded up."""
    return (mx + 9) // 10


def refuel_lim(v, st):
    """REFUEL's page (19.18.10): -> (jmax, smax, the jump unit, the sub
    unit) - the most of each the page lets be chosen: the JUMP tank's room
    up to the station's stock LEFT (jrem lanes; none where it stocks none),
    the SUBSPACE tank's room. The tanks are the class's jtank and stank."""
    sh, c = v['ship'], CLASSES[v['cls']]
    jm = 0 if st['svc'] & SVC_JFUEL else min(max(0, c['jtank'] - sh['jfuel']),
                                             st.get('jrem', 0))
    return (jm, max(0, c['stank'] - sh['sfuel']), price(st, STN_NUM['jfuel']),
            price(st, STN_NUM['sfuel']) * (FUEL['tanker_x'] if st.get('tanker') else 1))


def refuel_fill(v, st):
    """The amounts the page opens with, and F's: as much JUMP fuel as the
    bank buys, then as much SUBSPACE fuel as is left - REFUEL ALL's
    order. -> (ja, sa) in units."""
    jm, sm, uj, us = refuel_lim(v, st)
    ja = afford(v['credits'], jm, uj)
    return ja, afford(v['credits'] - ja * uj, sm, us)


def refuel_key(v, st, cur, ja, sa, key):
    """A key on the page: 'u' / 'd' the row (0 JUMP, 1 SUB), 'l' / 'r' its
    amount a step (a lane, sstep) within 0..its max, 'f' both filled
    (refuel_fill). -> (cur, ja, sa)."""
    jm, sm, _, _ = refuel_lim(v, st)
    if key in ('u', 'd'):
        return (0 if key == 'u' else 1), ja, sa
    if key == 'f':
        return (cur,) + refuel_fill(v, st)
    if key in ('l', 'r'):
        if cur == 0:
            ja = min(jm, ja + 1) if key == 'r' else max(0, ja - 1)
        else:
            sa = min(sm, sa + FUEL['sstep']) if key == 'r' else max(0, sa - FUEL['sstep'])
    return cur, ja, sa


def refuel_entry(v, st, cur, ja, sa):
    """-> (live, the detail line, NEW): the cursor's row's FACT first (NO
    JUMP FUEL HERE, SOLD OUT, TANK FULL), else the choice's: NOTHING
    CHOSEN, NEED nCR (past the bank), BUY FOR nCR and the bank after."""
    sh, c = v['ship'], CLASSES[v['cls']]
    jm, sm, uj, us = refuel_lim(v, st)
    tot = ja * uj + sa * us
    if cur == 0:
        if st['svc'] & SVC_JFUEL:
            return False, 'NO JUMP FUEL HERE', None
        if sh['jfuel'] >= c['jtank']:
            return False, 'TANK FULL', None
        if not st.get('jrem', 0):
            return False, 'SOLD OUT', None
    elif not sm:
        return False, 'TANK FULL', None
    if not tot:
        return False, 'NOTHING CHOSEN', None
    if tot > v['credits']:
        return False, 'NEED %dCR' % tot, None
    return True, 'BUY FOR %dCR' % tot, v['credits'] - tot


def refuel_take(v, st, ja, sa):
    """Enter on the page: both amounts bought when the bank pays the total
    (whatever the cursor's row says) -> (the view, the lanes of STOCK
    taken: a part lane a whole one)."""
    _, _, uj, us = refuel_lim(v, st)
    tot = ja * uj + sa * us
    if not tot or tot > v['credits']:
        return v, 0
    sh = dict(v['ship'], jfuel=v['ship']['jfuel'] + ja, sfuel=v['ship']['sfuel'] + sa)
    return dict(v, ship=sh, credits=v['credits'] - tot), ja


def refuel_page(v, st, form='lo', cur=0, ja=0, sa=0):
    """REFUEL's page: FUEL and CR; JUMP held/tank and the amount chosen,
    its unit and the stock left (or the fact); SUB the same; TOTAL. The
    cursor's tank '>' and its name inverted. -> [(text, inv)]."""
    w = body_w(form)
    sh, c = v['ship'], CLASSES[v['cls']]
    jm, sm, uj, us = refuel_lim(v, st)
    if st['svc'] & SVC_JFUEL:
        jl = '  NO JUMP FUEL HERE'
    elif not st.get('jrem', 0):
        jl = '  %dCR SOLD OUT' % uj
    else:
        jl = '  %dCR STOCK %d' % (uj, st['jrem'])
    rows = [(_lr('FUEL', 'CR', w), None),
            (_lr(' JUMP %d/%d' % (sh['jfuel'], c['jtank']), '+%d' % ja, w), 0),
            (_lr(jl, '', w), None),
            (_lr(' SUB %d/%d' % (sh['sfuel'], c['stank']), '+%d' % sa, w), 1),
            (_lr('  %dCR' % us, '', w), None),
            ('', None),
            (_lr(' TOTAL', '%d' % (ja * uj + sa * us), w), None)]
    out = []
    for t, r in rows:
        if r is not None and r == cur:
            out.append(('>' + t[1:], (1, 5)))
        else:
            out.append((t, None))
    out += [('', None)] * (BODY_ROWS[form] - len(out))
    return [(t[:w].ljust(w), inv) for t, inv in out]


def refuel_detail(v, st, form='lo', cur=0, ja=0, sa=0):
    w = VIEW_TEXT[form]['detail']
    return (' ' + refuel_entry(v, st, cur, ja, sa)[1])[:w].ljust(w)


REF_FOOT = 'ENTER:BUY F:FILL'


def _cost(lst, st):
    """(the whole list's price, the cheapest unit still needed or None)."""
    need = [(n, price(st, b)) for _, n, b in lst if n]
    return sum(n * u for n, u in need), min((u for _, u in need), default=None)


def stn_entry(v, st, k, cell=None, qty=None):
    """A menu entry at THIS station (19.18) -> (live, the detail line's text,
    NEW: the bank after it, or None). Greyed is a FACT: the station's (NO
    REPAIRS HERE), nothing to do (NOTHING TO REPAIR), or the bank's (NO
    CREDITS: not one unit). `qty` (19.18.15): SELL's (None: its MAX, the
    whole stack - SELL's start since 2026-12-09) and REARM's (None: its
    MAX, REARM ALL) chosen quantity."""
    sh, cr, svc = v['ship'], v['credits'], st['svc']
    if k in (M_BUY, M_SELL) and svc & SVC_MARKET:
        return False, 'NO MARKET HERE', None
    if k == M_BUY:
        if not st['stock']:
            return False, 'NOTHING FOR SALE', None
        return True, 'ENTER: SEE THE MARKET', None
    if k == M_SELL:
        if cell is None:
            return True, 'ENTER: CHOOSE A STACK', None
        it, n = v['hold'][cell]
        kind = inv_cell(v, cell)[2]
        if kind == 'dmg':
            return True, 'BREACHED: REPAIR IT', None
        if kind == 'empty':
            return True, 'EMPTY', None
        x = item(it, v.get('arm'))
        if x['flags'] & (ITF_MISSION | ITF_KEEP):
            return True, 'NOT FOR SALE', None
        q = qty_clamp(qty, n)
        tr = st.get('trade')
        if tr and it in tr:             # (C1, 28.5) a trade good: refused when
            if not tr[it]['bid']:       # it takes none, else held to what it takes
                # (28.11.11, C1) no role at all: contraband the station's
                # faction bans - BANNED HERE
                return True, 'NOT BUYING' if tr[it]['role'] else 'BANNED HERE', None
            q = min(q, tr[it]['capleft'])
            return (True, 'SELL %d %s %dCR' % (q, x['name'], trade_sale(st, it, q)),
                    sell(cr, v['hold'], cell, st, v.get('arm'), q)[0])
        return (True, 'SELL %d %s %dCR' % (q, x['name'], q * sell_price(st, it, None, v.get('arm'))),
                sell(cr, v['hold'], cell, st, v.get('arm'), q)[0])
    if k == M_REPAIR:
        if svc & SVC_REPAIR:
            return False, 'NO REPAIRS HERE', None
        hmax = CLASSES[v['cls']]['hull_max']
        hu, cu = price(st, STN_NUM['repair_hull']), price(st, STN_NUM['repair_cell'])
        c = repair_cost(sh['hull'], hmax, sh['hdmg'], hu, cu)
        if not c:
            return False, 'NOTHING TO REPAIR', None
        if cr < (hu if sh['hull'] < hmax else cu):
            return False, 'NO CREDITS', None
        return True, 'REPAIR ALL %dCR' % c, repair(cr, sh['hull'], hmax, sh, hu, cu)[0]
    if k == M_REARM:
        if svc & SVC_REARM:
            return False, 'NO MUNITIONS HERE', None
        c, cheap = _cost(rearm_list(v), st)
        if not c:
            return False, 'RACKS FULL', None
        if cr < cheap:
            return False, 'NO CREDITS', None
        m = rearm_max(v, st)
        q = qty_clamp(qty, m)
        cr2 = _buy(v, st, rearm_list(v), q)[0]
        return True, 'REARM %d/%d %dCR' % (q, m, cr - cr2), cr2
    if k == M_REFUEL:                   # (19.18.10: Enter opens its page)
        if svc & SVC_REFUEL:
            return False, 'NO FUEL HERE', None
        jm, sm, uj, us = refuel_lim(v, st)
        if not jm and not sm:
            if sh['jfuel'] < CLASSES[v['cls']]['jtank']:
                return False, 'NO JUMP FUEL HERE' if svc & SVC_JFUEL else 'SOLD OUT', None
            return False, 'TANKS FULL', None
        if cr < min(u for m, u in ((jm, uj), (sm, us)) if m):
            return False, 'NO CREDITS', None
        return True, 'ENTER: CHOOSE THE FUEL', None
    if k == M_OUTFIT:
        if svc & SVC_OUTFIT:
            return False, 'NO OUTFITTER HERE', None
        return True, 'ENTER: FIT AND UPGRADE', None
    if k == M_MISSIONS:                 # (REGULUS-SPEC 24.9, RR_ABI 142) live in a
        if not v.get('run') or st.get('tanker') or st.get('surface'):   # run, at a
            return False, 'NO MISSIONS YET', None   # station: the BOARD - never at a
            #                                         SURFACE MARKET (24.9.3)
        return True, 'THE WORK POSTED HERE', None
    return True, 'ENTER: LEAVE THE DOCK', None


def stn_panel(v, st, sel, form='lo', cell=None, qty=None):
    """THE STATION MENU (H-S22, 19.18) in the left quarter: the eight
    entries (a greyed one's fact on the detail line), the selection
    inverted, CR and the bank, NEW and the bank after the choice under the
    cursor (blank: none), HULL, and the two tanks (JMP, SUB)."""
    w = VIEW_TEXT[form]['panel']
    sh = v['ship']
    L = []
    for k, name in enumerate(STN_MENU):
        L.append(_line(name, '', 'L', w, inv=-2 if k == sel else -1,
                       grey=not stn_entry(v, st, k)[0]))
    new = stn_entry(v, st, sel, cell, qty)[2]
    L += [_line('CR>NEW', '', 'L', w), _line('', '%d' % v['credits'], w=w),
          _line('', '' if new is None else '%d' % new, w=w),
          _line('HULL', '%d' % sh['hull'], w=w),
          _line('JMP', '%d' % sh['jfuel'], w=w),
          _line('SUB', '%d' % sh['sfuel'], w=w)]
    return L + [_line('', '', 'L', w)] * (PANEL_LINES[form] - len(L))


def stn_detail(v, st, sel, cell=None, form='lo', qty=None):
    """The detail line at a station: the entry under the cursor's line
    (stn_entry: a greyed one's fact, a service's whole price, SELL's)."""
    w = VIEW_TEXT[form]['detail']
    t = (' ' + stn_entry(v, st, sel, cell, qty)[1])[:w]
    if sel == M_SELL and t == ' BANNED HERE':
        t = banned_line(st.get('broom', 0), w)
    return t.ljust(w)


def banned_line(broom, w):
    """(28.11.11) SELL's line on contraband the station bans: BANNED HERE and
    where to go instead (back_hint 2-4: BACK_SAY) right-aligned - or the
    phrase alone where the two leave no room (the 'lo' form)"""
    t = ' BANNED HERE'
    if broom >= 2:
        ph = BACK_SAY[broom - 2]
        t = _pl(t, ph, w) if len(t) + len(ph) < w else ' ' + ph
    return t


BACK_SAY = ('TRY THE BACK ROOM', 'BACK ROOM LYING LOW', 'NO BACK ROOM')  # (28.11.11)


def back_hint(st, run, sysb, inrun=True):
    """(28.11.3; STN's st_kbh at the open) the docked station's BACK ROOM as
    the player may know it: 0 nothing to say (no run, the tanker, a
    settlement, no station, a faction with no back-room talk), 1 the node's
    back rooms not known (ASK AROUND), 2 known and this one open, 3 lying
    low, 4 none here"""
    import rrtalk as TK
    import rrgal as G_
    if not inrun or st.get('tanker') or st.get('surf') or st['poi'] == NO_POI:
        return 0
    if TK.BACK_FAC.get(st.get('faction', 0) & 7) is None:
        return 0
    node = run[6]
    if not run[G_.run_at('run_intel') + node] & G_.IN_BACK:
        return 1
    s_ = next((x for x in here_trade(run, sysb)['stations'] if x['poi'] == st['poi']), None)
    if not s_ or not s_['back']:
        return 4
    at = run3_at('run_stns')
    return 2 if ifback(bytes(run[at:at + STNREC_BYTES]), node, st['poi'], True) else 3


def stn_take(v, st, sel, cell=None, qty=None):
    """Enter on an entry: -> the run view after it. REPAIR, REARM, REFUEL
    buy what the credits buy (REARM its QUANTITY of it, None: all, 19.18.15);
    SELL sells the cell's QUANTITY (None: the whole stack, SELL's start);
    a greyed entry changes nothing."""
    v = dict(v, ship=dict(v['ship']))
    if not stn_entry(v, st, sel, cell, qty)[0]:
        return v
    if sel == M_REPAIR:
        hmax = CLASSES[v['cls']]['hull_max']
        cr, hull, sh = repair(v['credits'], v['ship']['hull'], hmax, dict(v['ship']),
                              price(st, STN_NUM['repair_hull']), price(st, STN_NUM['repair_cell']))
        v.update(credits=cr, ship=dict(sh, hull=hull))
    elif sel == M_REARM:
        cr, sh = _buy(v, st, rearm_list(v), qty_clamp(qty, rearm_max(v, st)))
        v.update(credits=cr, ship=sh)
    elif sel == M_REFUEL:               # (its page: refuel_take)
        pass
    elif sel == M_SELL and cell is not None:
        it = v['hold'][cell][0]
        cr, h, ok = sell(v['credits'], v['hold'], cell, st, v.get('arm'), qty)
        if ok:
            v.update(credits=cr, hold=h)
            if it >= I_ARMOURY and not h[cell][0]:
                v['arm'] = list(v['arm'])
                v['arm'][it - I_ARMOURY] = ARM_EMPTY
    return v


def stn_title(v, st, form='lo'):
    """The station's title row: its NAME at the left, the hold's load right."""
    w = VIEW_TEXT[form]['title']
    used, cap = hold_counts(v['hold'], vmask(v), v['ship']['hdmg'])
    left = ' ' + st['name'] + (' RECYCLER' if st.get('yard') else '')   # (19.18.12)
    right = '%d/%d %dT ' % (used, cap, hold_mass(v['hold'], v.get('arm')))
    return left + right.rjust(w - len(left))


# ---------------------------------------------------------------------------
# OUTFIT (REGULUS-SPEC 19.18.5; WEAPONS-PLAN 12.3, A4's STN half): the
# station's PARTS form. The slots' rows (slot_list, station), then the FORM
# for the cursor's slot: its UPGRADES (a mount's owned stats, then - with a
# stat free - every stat its weapon takes; the SHIELD's and the PLANT's
# two), then what the hold holds that FITS it, each with its fee.
# ---------------------------------------------------------------------------

O_HEADUP, O_HEADFIT, O_UP, O_FIT, O_NONE, O_SELL, O_REMOVE = range(7)
O_PICK = (O_UP, O_FIT, O_SELL, O_REMOVE)    # the form's selectable rows


def _ups_of(v, sl):
    """(the stats a slot can buy a grade of, in the form's order, the slot's
    upgrade bytes, the grade cap of a stat)."""
    if sl in (SL_SHIELD, SL_PLANT, SL_DRIVE):
        ups = slot_ups(v, sl)
        own = [u >> 4 for u in ups if u]
        return own + [x for x in (1, 2) if x not in own], ups
    f = mount_now(v, sl) if sl in (SL_GUN, SL_ALT) else None
    if f is None:
        return [], ()
    ups = slot_ups(v, sl)
    own = [u >> 4 for u in ups if u]
    free = [x for x in range(1, 13) if x not in own and up_fits(f[0], x)] if len(own) < 2 else []
    return own + free, ups


def _grade(ups, stat):
    return next((u & 15 for u in ups if u and u >> 4 == stat), 0)


def fit_cands(v, sl):
    """The hold's cells holding what fits a slot's KIND (a weapon for a
    mount, a utility for a utility slot, a PART whose own slot this is for
    a part slot - 2026-12-11), index order; an instance a weapon or a part
    by its entry."""
    out = []
    for i, (it, n) in enumerate(v['hold']):
        if not it:
            continue
        x = item(it, v.get('arm'))
        if sl in (SL_GUN, SL_ALT) and x['flags'] & ITF_WEAPON:
            out.append(i)
        elif sl in (SL_UT1, SL_UT2) and x['flags'] & ITF_UTIL:
            out.append(i)
        elif sl in SL_PART and x['flags'] & ITF_PART and PARTS[x['part']]['slot'] == SL_PART[sl]:
            out.append(i)
    return out


def outfit_rows(v, st, sl):
    """The FORM for slot `sl`: a list of (kind, data) - O_HEADUP and its
    O_UP rows (data the stat), O_HEADFIT and its O_FIT rows (data the
    cell), O_NONE (nothing in the hold fits)."""
    L = []
    if slot_thing(v, sl) is not None:   # (RR_ABI 88, 19.18.11: what is fitted)
        L += [(O_SELL, 0), (O_REMOVE, 0)]
    stats, _ = _ups_of(v, sl)
    if stats:
        L += [(O_HEADUP, 0)] + [(O_UP, x) for x in stats]
    c = fit_cands(v, sl)                # (every slot: a part slot its parts, 2026-12-11)
    L += [(O_HEADFIT, 0)] + ([(O_FIT, i) for i in c] or [(O_NONE, 0)])
    return L


def _inst_ups(v, it):
    x = item(it, v.get('arm'))
    return up_clean(SL_GUN, x['inst'][1:3]) if 'inst' in x else (0, 0)


def _fit_value(v, it):
    """A fit's value: the bare item's, an instance's with its upgrades whole."""
    x = item(it, v.get('arm'))
    return ITEMS[x.get('base', it)]['value'] + up_value(_inst_ups(v, it))


def fit_fee(v, st, it):
    return max(STN_NUM['swap_min'], _fit_value(v, it) * STN_NUM['swap_pct'] // 100)


def up_price(st, g):
    """Grade g of an upgrade at the station: UP_PRICE[g - 1] at the level
    (12.7.5.3; until 2026-12-14 upg x (2g - 1))."""
    return price(st, UP_PRICE[g - 1])


def slot_thing(v, sl):
    """What a weapon mount or a utility slot holds, as an item would be in
    the hold (19.18.11) -> (bare item, upgrades, rounds) or None (empty, or
    not such a slot). A mount's ROUNDS are its rack and its reserve; a
    STOCK fit is its weapon with the class's stock upgrades."""
    if sl in (SL_GUN, SL_ALT):
        f = mount_now(v, sl)
        if f is None:
            return None
        sh = v['ship']
        return weapon_item(f[0]), tuple(slot_ups(v, sl)), sh['ammo'][sl] + sh['rsv'][sl]
    if sl in (SL_UT1, SL_UT2):
        u = util_now(v, sl - SL_UT1)
        return (util_item(u), (0, 0), 0) if u else None
    pid = v['ship']['parts'][SL_PART[sl]]  # (2026-12-11) a PART slot: its part,
    return (part_item(pid), (0, 0), 0) if 0 < pid < PART_N else None    # STOCK nothing


def thing_price(st, th):
    """What a station pays for a slot's thing: an instance's price (its bare
    value and half its upgrades', 12.7.5) at the sell rate. Its ROUNDS go
    with it unpaid: the first rack is free, so paying for rounds would let
    a weapon bought here be sold back for more (a LURCHER: 300 with 180 of
    rounds)."""
    b, ups, _ = th
    if SELL_EQ_RULE:                    # (19.18.16.2) equipment: a % of the value
        return (ITEMS[b]['value'] + up_value(ups) // 2) * sell_eq(dict(st, tanker=False)) // 100
    return item_price(st, b, ITEMS[b]['value'] + up_value(ups) // 2) * STN_NUM['sell'] // 100


def thing_fee(th):
    """REMOVE's fee: a fit's (10% of the value, upgrades whole, 25 at least)."""
    b, ups, _ = th
    return max(STN_NUM['swap_min'], (ITEMS[b]['value'] + up_value(ups)) * STN_NUM['swap_pct'] // 100)


def thing_put(v, th):
    """The thing into the hold's first usable empty cell - an INSTANCE (the
    first free ARMOURY entry) when it has upgrades or rounds, else bare -
    -> (v, the cell's (item, count)) with v's hold and armoury new."""
    b, ups, r = th
    v = dict(v, arm=list(v.get('arm') or [ARM_EMPTY] * ARMOURY_N))
    it = b
    if any(ups) or r:
        n = arm_free(v)
        v['arm'][n] = (ITEMS[b]['part'] if ITEMS[b]['flags'] & ITF_WEAPON else ARM_PART | ITEMS[b]['part'],
                       ups[0], ups[1], r)
        it = I_ARMOURY + n
    return v, (it, 1)


def slot_clear(sh, sl):
    """A slot emptied: a mount's weapon, upgrades, rack and reserve; a
    utility slot's utility; a part slot back to its STOCK part (2026-12-11:
    a hull is never without armour or a drive)."""
    if sl in (SL_GUN, SL_ALT):
        sh['parts'][sl] = W_EMPTY
        sh['upg'][2 * sl:2 * sl + 2] = [0, 0]
        sh['ammo'][sl] = 0
        sh['rsv'][sl] = 0
    elif sl in SL_PART:
        sh['parts'][SL_PART[sl]] = 0
    else:
        sh['util'][sl - SL_UT1] = U_EMPTY


def fit_why(v, sl, it):
    """OUTFIT's FIT RULES (19.18.6): why item `it` (a weapon for a mount, a
    utility for a utility slot; an instance by its entry) may not sit in
    slot `sl` - MISSILES GO ON THE ALT, TOO BIG FOR THIS MOUNT, ONE GAUGE
    WEAPON ONLY, LARGE HULLS ONLY, HULL HAS NO ROOM (a PANNIER, 19.4.1) - or None. The guest's st_flegal, shared
    by OUTFIT's fit and a talk's install (20.13.1)"""
    x = item(it, v.get('arm'))
    k = v['cls']
    if sl in (SL_GUN, SL_ALT):
        wid = x['part']
        r = WEAPONS[wid]
        if r['form'] == WT_MSL and sl != SL_ALT:
            return 'MISSILES GO ON THE ALT'
        if r['size'] > CLASSES[k]['mounts'][sl]:
            return 'TOO BIG FOR THIS MOUNT'
        if not gauge_ok(k, [(wid, (0, 0), None), mount_now(v, 1 - sl)]):
            return 'ONE GAUGE WEAPON ONLY'
        return None
    if sl in SL_PART:                   # (2026-12-11) a part: its own slot's
        return None                     # (fit_cands), no other rule
    if UTILITIES[x['part']]['flags'] & UF_LARGE and not CLASSES[k]['large']:
        return 'LARGE HULLS ONLY'
    if x['part'] == U_PANNIER and not PANNIER_PMASK[k]:
        return 'HULL HAS NO ROOM'
    return None


def slot_fit(v, sl, part, ups, rounds):
    """A thing onto slot `sl` as OUTFIT fits it (outfit_take's FIT; the
    guest's st_fit1): a mount's weapon `part`, its upgrades, its ROUNDS the
    rack first (to the fit's rack), the rest the reserve; a utility slot's
    utility. v's ship is written in place"""
    sh = v['ship']
    if sl in (SL_GUN, SL_ALT):
        sh['parts'][sl] = part
        sh['upg'][2 * sl:2 * sl + 2] = list(ups)
        f = mount_now(v, sl)
        sh['ammo'][sl] = min(rounds, f[2])     # (the rack first, the rest
        sh['rsv'][sl] = rounds - sh['ammo'][sl]     # its reserve)
    elif sl in SL_PART:                 # (2026-12-11) a part slot's part
        sh['parts'][SL_PART[sl]] = part
    else:
        sh['util'][sl - SL_UT1] = part


def install_slots(v, it, docked=True):
    """(REGULUS-SPEC 20.13.1) the FREE slots bare item `it` may be
    INSTALLED in, in order: a weapon the GUN then the ALT, a utility the
    class's utility slots - empty (slot_thing None: never a displacement)
    and allowed (fit_why). None in flight (not docked: FLT's block is the
    truth there). The guest's st_tslots"""
    x = ITEMS[it]
    if not docked:
        return []
    if x['flags'] & ITF_WEAPON:
        cand = [SL_GUN, SL_ALT]
    elif x['flags'] & ITF_UTIL:
        cand = [SL_UT1 + k for k in range(uslots_of(v['cls'], v.get('spare', False)))]
    else:
        return []
    return [sl for sl in cand if slot_thing(v, sl) is None and not fit_why(v, sl, it)]


def thing_install(v, it):
    """(REGULUS-SPEC 20.13.1) one bare `it` INSTALLED as OUTFIT fits it -
    into install_slots' first, no upgrades, a weapon with its FIRST RACK -
    -> (v, True), or (v, False) with no free slot. v is copied"""
    sl = next(iter(install_slots(v, it)), None)
    if sl is None:
        return v, False
    sh = v['ship']
    v = dict(v, ship=dict(sh, parts=list(sh['parts']), upg=list(sh['upg']), util=list(sh['util']),
                          ammo=list(sh['ammo']), rsv=list(sh['rsv'])))
    slot_fit(v, sl, ITEMS[it]['part'], (0, 0), first_rack(it))
    return v, True


def give_fit(v, it, n, mask, hdmg, docked=True):
    """(REGULUS-SPEC 20.13.1) n units of `it` given in INSTALL mode, a unit
    at a time: a free slot first (thing_install; docked only), else the
    hold as hold_give puts it (the class's cells `mask`, breached `hdmg`);
    the first that lands nowhere LEFT BEHIND with the rest. -> (v, units
    left). v has 'cls', 'ship', 'hold', 'arm'"""
    while n:
        ok = False
        if docked:
            v, ok = thing_install(v, it)
        if not ok:
            h, arm, left = hold_give(v['hold'], v.get('arm'), mask, hdmg, it, 1)
            if left:
                break
            v = dict(v, hold=h, arm=arm)
        n -= 1
    return v, n


def give_room(v, it, mask, hdmg, docked=True):
    """(REGULUS-SPEC 20.13.1) how many units an INSTALL give of `it` lands
    now: the free slots (one at most for a GAUGE weapon - a fitted one bars
    the other mount; none in flight) and the hold's room (hold_room)"""
    k = len(install_slots(v, it, docked))
    if ITEMS[it]['flags'] & ITF_WEAPON and WEAPONS[ITEMS[it]['part']]['flags'] & WF_GAUGE:
        k = min(k, 1)
    return k + hold_room(v['hold'], v.get('arm'), mask, hdmg, it)


# (REGULUS-SPEC 20.13.2) THE SHIP'S UPGRADES a talk grants: the stats of the
# SHIELD and PLANT parts (11.2) - the ship's own, never a weapon's (which
# weapon?) - by id (slot << 4) | stat, named as OUTFIT names them
SHIP_UPS = {SL_LABEL[sl] + '_' + nm: sl << 4 | st
            for sl, names in ((SL_SHIELD, UPS_NAMES), (SL_PLANT, UPP_NAMES))
            for st, nm in enumerate(names) if nm}


def up_can(v, sl, stat):
    """(REGULUS-SPEC 20.13.2) a grade more of `stat` on slot `sl` exists:
    the grade under its cap (OUTFIT's AT ITS MAX)"""
    g = _grade(slot_ups(v, sl), stat)
    return g < up_words(sl, stat << 4)[2]


def slot_upgrade(v, sl, stat):
    """A grade of `stat` onto slot `sl`'s weapon or part as OUTFIT buys it
    (outfit_take's UPGRADE, the guest's st_fup1): a STOCK mount becomes its
    weapon, the bytes as read, the stat's byte raised or the first free
    one. v's ship is written in place; the fee is the caller's"""
    sh = v['ship']
    cu = slot_ups(v, sl)
    g = _grade(cu, stat)
    if sl == SL_DRIVE:                      # (12.7.5.2) the DRIVE byte's nibble
        sh['dup'] = drv_byte(cu + ((stat << 4) | (g + 1),))
        return
    if sl in (SL_GUN, SL_ALT):
        if sh['parts'][sl] == 0:            # a STOCK mount: its weapon, its upgrades
            sh['parts'][sl] = mount_now(v, sl)[0]
        base = 2 * sl
    else:
        base = 4 if sl == SL_SHIELD else 6
    sh['upg'][base:base + 2] = list(cu)     # (the bytes as read: clean)
    j = next((q for q in (0, 1) if cu[q] and cu[q] >> 4 == stat), None)
    if j is None:                           # (no free byte - a file's two of one
        j = next((q for q in (0, 1) if not cu[q]), 1)   # stat: the second, as st_fup1)
    sh['upg'][base + j] = stat << 4 | (g + 1)


def ship_upgrade(v, u):
    """(REGULUS-SPEC 20.13.2) a talk's `upgrade U`: a grade of ship upgrade
    u (SHIP_UPS' id) granted free -> (v, True); at its max nothing changes
    -> (v, False) (the foot says so). v is copied"""
    sl, st = u >> 4, u & 15
    if not up_can(v, sl, st):
        return v, False
    sh = v['ship']
    v = dict(v, ship=dict(sh, parts=list(sh['parts']), upg=list(sh['upg'])))
    slot_upgrade(v, sl, st)
    return v, True


def outfit_entry(v, st, sl, row):
    """A form row -> (live, the detail line's text, NEW or None). Greyed
    with a fact: AT ITS MAX, NEED nCR, the fit rules (mount_ok, util_ok,
    gauge_ok), ARMOURY FULL."""
    kind, d = row
    cr = v['credits']
    if kind in (O_SELL, O_REMOVE, O_FIT) and bay_full(v, sl):
        return False, 'EMPTY THE BAY FIRST', None
    if kind == O_SELL:
        if st['svc'] & SVC_MARKET:
            return False, 'NO MARKET HERE', None
        p = thing_price(st, slot_thing(v, sl))
        return True, 'SELL FOR %dCR' % p, min(CR_MAX, cr + p)
    if kind == O_REMOVE:
        th = slot_thing(v, sl)
        fee = thing_fee(th)
        if cr < fee:
            return False, 'NEED %dCR' % fee, None
        if hold_put(v['hold'], vmask(v) & ~bay_lost(v, sl), v['ship']['hdmg'], I_ARMOURY, 1)[1]:
            return False, 'HOLD FULL', None
        if (any(th[1]) or th[2]) and arm_free(v) is None:
            return False, 'ARMOURY FULL', None
        return True, 'TO THE HOLD FOR %dCR' % fee, cr - fee
    if kind == O_UP:
        _, ups = _ups_of(v, sl)
        nm = up_words(sl, d << 4)[1]
        cap = up_words(sl, d << 4)[2]
        g = _grade(ups, d)
        if g >= cap:
            return False, '%s AT ITS MAX' % nm, None
        pr = up_price(st, g + 1)
        if cr < pr:
            return False, 'NEED %dCR' % pr, None
        return True, '%s %d FOR %dCR' % (nm, g + 1, pr), cr - pr
    if kind != O_FIT:
        return False, '', None
    it = v['hold'][d][0]
    x = item(it, v.get('arm'))
    why = fit_why(v, sl, it)
    if why:
        return False, why, None
    if sl in (SL_GUN, SL_ALT):
        old = mount_now(v, sl)
        th = slot_thing(v, sl)
        need_arm = old is not None and (any(th[1]) or th[2])    # (its rounds too: 85)
        oldname = WEAPONS[old[0]]['name'] if old else None
    else:                               # (a utility; a part - 2026-12-11: STOCK
        th = slot_thing(v, sl)          # is no thing, so nothing goes to the hold)
        need_arm = False
        oldname = ITEMS[th[0]]['name'] if th else None
    fee = fit_fee(v, st, it)
    if cr < fee:
        return False, 'NEED %dCR' % fee, None
    if need_arm and arm_free(v, it) is None:
        return False, 'ARMOURY FULL', None
    return True, ('%s TO THE HOLD' % oldname) if oldname else 'FIT FOR %dCR' % fee, cr - fee


def outfit_take(v, st, sl, row):
    """Enter on a LIVE form row -> the run view after it. SELL (19.18.11):
    the slot's thing sold from the slot (thing_price; its rounds go with
    it), the slot empty. REMOVE: the thing into the hold for a fit's fee -
    an INSTANCE with its upgrades and ROUNDS (rack and reserve), or bare -
    the slot empty. An UPGRADE: a grade bought onto the slot's weapon or
    part (a STOCK mount becomes its weapon, the stock's upgrades kept, its
    own rack from then on), a stat it has raised, a new one in the first
    free byte. A FIT: the cell's weapon or utility onto the slot for the
    fee; what was there goes into THAT cell (one in, one out: a swap never
    meets a full hold) - bare, or with upgrades or rounds an INSTANCE in the
    first free ARMOURY entry; an instance fitted frees its entry and brings
    its ROUNDS: the rack filled first (to the fit's rack), the rest the
    reserve. A bare weapon has none (REARM fills it)."""
    if not outfit_entry(v, st, sl, row)[0]:
        return v
    kind, d = row
    sh = dict(v['ship'], parts=list(v['ship']['parts']), upg=list(v['ship']['upg']),
              util=list(v['ship']['util']), ammo=list(v['ship']['ammo']), rsv=list(v['ship']['rsv']))
    v = dict(v, ship=sh, hold=list(v['hold']), arm=list(v.get('arm') or [ARM_EMPTY] * ARMOURY_N))
    if kind == O_SELL:
        v['credits'] = min(CR_MAX, v['credits'] + thing_price(st, slot_thing(v, sl)))
        slot_clear(sh, sl)
        return v
    if kind == O_REMOVE:
        th = slot_thing(v, sl)
        v['credits'] -= thing_fee(th)
        v, put = thing_put(v, th)
        v['hold'] = hold_put(v['hold'], vmask(v) & ~bay_lost(v, sl), sh['hdmg'], put[0], 1)[0]
        slot_clear(v['ship'], sl)
        return v
    if kind == O_UP:
        v['credits'] -= up_price(st, _grade(slot_ups(v, sl), d) + 1)
        slot_upgrade(v, sl, d)
        return v
    it = v['hold'][d][0]
    v['credits'] -= fit_fee(v, st, it)
    x = item(it, v['arm'])
    rounds = x.get('rounds', 0)
    th = slot_thing(v, sl)
    if it >= I_ARMOURY:
        v['arm'][it - I_ARMOURY] = ARM_EMPTY
    put = (0, 0)
    if th is not None:
        v, put = thing_put(v, th)
        sh = v['ship']
    nups = up_clean(SL_GUN, x['inst'][1:3]) if 'inst' in x else (0, 0)
    slot_fit(v, sl, x['part'], nups, rounds)
    v['hold'][d] = put
    return v


def outfit_page(v, st, form='lo', cur=0, fcur=None):
    """OUTFIT's page: the slots (the cursor's label inverted), then the form
    for the cursor's slot in the rows left, scrolled so the form's cursor
    (fcur, the n-th SELECTABLE row; None: the slots have the focus) shows -
    the cursor's row marked '>' and its name inverted. -> [(text, inv)]
    with inv the inverted cells (a, b) or None."""
    w = body_w(form)
    sls = slot_list(v, True)
    sl = sls[cur]
    LR = LIST_ROWS[form]                # (19.18.13) the list over the panel:
    if fcur is None:                    # the slots; in the form, the cursor's
        so = max(0, cur - (LR - 1))     # (19.14.5: the slots' window)
        out = []                        # slot and its form under it
        for r, k in enumerate(range(so, min(len(sls), so + LR))):
            t = slot_row(v, sls[k], form)
            if t[-1:] == ' ' and ((r == 0 and so > 0) or (r == LR - 1 and k + 1 < len(sls))):
                t = t[:-1] + '+'
            out.append((t, (0, 7) if k == cur else None))
        F = []
    else:
        out = [(slot_row(v, sl, form), (0, 7))]
        F = outfit_rows(v, st, sl)
    R = LR - len(out)
    sel = [i for i, r in enumerate(F) if r[0] in O_PICK]
    o = 0
    if fcur is not None and sel:
        o = max(0, sel[fcur] - (R - 1))
    _, ups = _ups_of(v, sl)
    for i, (kind, d) in enumerate(F[o:o + R]):
        mark = fcur is not None and sel and o + i == sel[fcur]
        if kind == O_HEADUP:
            t = _lr('UPGRADES', 'CR', w)
        elif kind == O_HEADFIT:
            t = _lr('FIT FROM THE HOLD', 'FEE', w)
        elif kind == O_NONE:
            t = ' NOTHING TO FIT'
        elif kind == O_SELL:
            t = _lr(' SELL', 'NONE' if st['svc'] & SVC_MARKET else '%d' % thing_price(st, slot_thing(v, sl)), w)
        elif kind == O_REMOVE:
            t = _lr(' REMOVE', '%d' % thing_fee(slot_thing(v, sl)), w)
        elif kind == O_UP:
            _, nm, cap = up_words(sl, d << 4)
            g = _grade(ups, d)
            pips = '#' * g + ('+' if g < cap else '') + '.' * max(0, cap - g - 1)
            t = _lr(' %-10s %s' % (nm, pips), 'MAX' if g >= cap else '%d' % up_price(st, g + 1), w)
        else:
            it = v['hold'][d][0]
            x = item(it, v.get('arm'))
            tag = ''.join(UP_LABEL[u >> 4] + '%d' % (u & 15) for u in _inst_ups(v, it)
                          if u and 0 < u >> 4 < 13)
            t = _lr(' %-10s%s' % (x['name'], tag), '%d' % fit_fee(v, st, it), w)
        if kind not in (O_HEADUP, O_HEADFIT, O_NONE):
            t = list_more(t, len(out), o + i, o, len(F), LR)
        if mark:
            t = '>' + t[1:]
        out.append((t, (1, 11) if mark else None))
    out += [('', None)] * (LR + LIST_GAP - len(out))
    out += [(t, None) for t in outfit_panel(v, st, form, cur, fcur)[1]]
    return [(t[:w].ljust(w), inv) for t, inv in out]


def outfit_sel(v, st, sl, fcur):
    """The form's fcur-th selectable row."""
    F = outfit_rows(v, st, sl)
    return [r for r in F if r[0] in O_PICK][fcur]


def outfit_detail(v, st, form='lo', cur=0, fcur=None):
    w = VIEW_TEXT[form]['detail']
    sl = slot_list(v, True)[cur]
    if fcur is None:
        n = sum(1 for r in outfit_rows(v, st, sl) if r[0] in O_PICK)
        t = 'ENTER: PICK' if n else 'NOTHING HERE TO BUY'
    else:
        t = outfit_entry(v, st, sl, outfit_sel(v, st, sl, fcur))[1]
    return (' ' + t)[:w].ljust(w)


OUT_FOOT = ('ENTER:PICK ESC:MENU', 'ENTER:BUY ESC:BACK', 'ENTER:FIT ESC:BACK',
            'ENTER:SELL ESC:BACK', 'ENTER:TAKE ESC:BACK')


def outfit_foot(v, st, cur=0, fcur=None):
    if fcur is None:
        t = OUT_FOOT[0]
    else:
        t = OUT_FOOT[{O_UP: 1, O_FIT: 2, O_SELL: 3, O_REMOVE: 4}[outfit_sel(v, st, slot_list(v, True)[cur], fcur)[0]]]
    a = (FOOT_W - len(t)) // 2
    return (' ' * a + t).ljust(FOOT_W)


# ---------------------------------------------------------------------------
# THE MARKET (REGULUS-SPEC 19.18.7): BUY a unit at a time from the station's
# stock at its price (item_price), into the hold by hold_put; SELL a stack
# from the hold at what the station pays (sell_price). No supply or demand:
# a price table by item (its value), the station's level and its own
# variation (the record's seed).
# ---------------------------------------------------------------------------


def first_rack(it):
    """A market's weapon comes with its FIRST RACK (the owner, 2026-12-08:
    "Buying a weapon should include its first set of ammo (no extra
    charge)"): the rounds it carries, its own rack; 0 for anything else."""
    x = ITEMS[it]
    return WEAPONS[x['part']]['rack'] if x['flags'] & ITF_WEAPON else 0


def arm_free(v, own=None):
    """The first free ARMOURY entry (`own`, an instance's item, counts as
    free: its entry is about to be), or None."""
    arm = v.get('arm') or [ARM_EMPTY] * ARMOURY_N
    return next((n for n in range(ARMOURY_N) if not arm[n][0] or own == I_ARMOURY + n), None)


def market_max(v, st, k):
    """BUY's MAX (19.18.15) for the k-th row: a good that stacks, the units
    the hold takes (hold_room) and the bank buys; anything else (stack 1)
    one."""
    it = st['stock'][k]
    if ITEMS[it]['stack'] <= 1:
        return 1
    n = min(hold_room(v['hold'], v.get('arm'), vmask(v), v['ship']['hdmg'], it),
            v['credits'] // item_price(st, it))
    tr = st.get('trade')
    return min(n, tr[it]['stock']) if tr and it in tr else n    # (C1: the stock left)


def market_entry(v, st, k, qty=1):
    """The market's k-th row (st['stock'][k]) -> (live, the line, NEW). A
    weapon with a rack needs an ARMOURY entry for its rounds. The refusals
    are the first unit's; live, the line and NEW are `qty`'s (19.18.15)."""
    it = st['stock'][k]
    pr = item_price(st, it)
    if v['credits'] < pr:
        return False, 'NEED %dCR' % pr, None
    _, left = hold_put(v['hold'], vmask(v), v['ship']['hdmg'], it, 1)
    if left:
        return False, 'HOLD FULL', None
    if first_rack(it) and arm_free(v) is None:
        return False, 'ARMOURY FULL', None
    q = qty_clamp(qty, market_max(v, st, k))
    if not fits_ship(v, it):            # (the owner, 2026-12-13) WARNED, still live
        return True, MKT_NOFIT, v['credits'] - q * pr
    return True, 'BUY %d %s %dCR' % (q, ITEMS[it]['name'], q * pr), v['credits'] - q * pr


# (REGULUS-SPEC 19.18.7, the owner 2026-12-13: "a WARNING when you're about
# to buy something you cannot mount on your ship") the market's line for a
# weapon or utility no slot of the ship takes - a warning, not a refusal:
# Enter still buys it into the hold (it may be for another ship, or to sell)
MKT_NOFIT = 'WILL NOT FIT THIS SHIP'


def fits_ship(v, it):
    """True when some slot of bare item `it`'s kind on v's ship takes it by
    OUTFIT's FIT RULES (fit_why None on the GUN or the ALT for a weapon, on
    one of the class's utility slots for a utility) - what is in the slot
    now is no bar (OUTFIT swaps); True for anything else (a good, a part:
    a part's own slot always takes it). The guest's st_mwarn"""
    x = ITEMS[it]
    if x['flags'] & ITF_WEAPON:
        cand = [SL_GUN, SL_ALT]
    elif x['flags'] & ITF_UTIL:
        cand = [SL_UT1 + k for k in range(uslots_of(v['cls'], v.get('spare', False)))]
    else:
        return True
    return any(fit_why(v, sl, it) is None for sl in cand)


def market_take(v, st, k, qty=1):
    """Enter on a live row: its QUANTITY (19.18.15) bought into the hold."""
    if not market_entry(v, st, k)[0]:
        return v
    it = st['stock'][k]
    q = qty_clamp(qty, market_max(v, st, k))
    v = dict(v, credits=v['credits'] - q * item_price(st, it))
    r = first_rack(it)
    if r:                               # (its rounds: an instance)
        n = arm_free(v)
        v['arm'] = list(v.get('arm') or [ARM_EMPTY] * ARMOURY_N)
        v['arm'][n] = (ITEMS[it]['part'], 0, 0, r)
        it = I_ARMOURY + n
    v['hold'] = hold_put(v['hold'], vmask(v), v['ship']['hdmg'], it, q)[0]
    return v


def market_page(v, st, form='lo', cur=0):
    """BUY's page: FOR SALE and CR, then a row an item of the stock - its
    name and its price here - the cursor's marked '>' and its name
    inverted. -> [(text, inv)]."""
    w = body_w(form)
    out = [(_lr(st['words']['title'] if st.get('words') else 'FOR SALE', 'CR', w), None)]    # (28.12.6)
    R = LIST_ROWS[form] - 1             # (19.18.13: the list over the panel,
    o = max(0, cur - (R - 1))           # scrolled so the cursor's row shows)
    for k, it in enumerate(st['stock'][o:o + R], o):
        t = _lr(' %s' % ITEMS[it]['name'], '%d' % item_price(st, it), w)
        t = list_more(t, len(out), k, o, len(st['stock']), LIST_ROWS[form])
        out.append((('>' + t[1:]) if k == cur else t, (1, 11) if k == cur else None))
    out += [('', None)] * (LIST_ROWS[form] + LIST_GAP - len(out))
    out += [(t, None) for t in market_panel(v, st, form, cur)[1]]
    return [(t[:w].ljust(w), inv) for t, inv in out]


def market_detail(v, st, form='lo', cur=0, qty=1):
    w = VIEW_TEXT[form]['detail']
    return (' ' + market_entry(v, st, cur, qty)[1])[:w].ljust(w)


MKT_FOOT = '<>:QTY ENTER:BUY'          # (19.18.15: LEFT, RIGHT the quantity)


# ---------------------------------------------------------------------------
# THE DETAIL PANEL (REGULUS-SPEC 19.18.13, the owner 2026-12-08: "the bottom
# half of that screen show what the item/items stats are, with its already
# existing icon? I never know what weapon/utility/etc I'm looking at"). The
# market's and OUTFIT's pages are a LIST (the first LIST_ROWS rows) over a
# PANEL of PANEL_ROWS for the row under the cursor: its ICON (rricons.py,
# the item's glyph byte) in the panel's first two rows' first ICON_CELLS
# cells, then its stats in words. Every number is the table's (WEAPONS'
# engine record with the instance's or the slot's upgrades: weapon_rec), so
# a row added to a table shows with nothing added here.
# ---------------------------------------------------------------------------

PANEL_ROWS = 7
LIST_ROWS = {f: BODY_ROWS[f] - PANEL_ROWS - LIST_GAP for f in BODY_ROWS}     # 5 / 14


def list_more(t, row, i, o, n, R):
    """(19.14.5) A list's row `row` of R (the first a header's, row 0) for
    entry i of n, its window from o: '+' in its blank first cell where the
    list goes on past it - the window's first row with entries above, its
    last with entries below (STN's st_more)."""
    if t[:1] == ' ' and ((row == 1 and o > 0) or (row == R - 1 and i + 1 < n)):
        return '+' + t[1:]
    return t
ICON_CELLS = 3          # the icon's 16 pixels and a cell before the name
FX_WORDS = {(False, FX_HEAT): 'OVERHEATS', (False, FX_DRAW): 'CHARGED SHOT',
            (False, FX_ARC): 'AIMS ITSELF', (False, FX_NOVA): 'HITS ALL AROUND',
            (False, FX_BURST): 'FIRES A BURST',
            (True, FX_PAIR): 'TWO AT A PRESS', (True, FX_EMP): 'DRAINS SHIELDS',
            (True, FX_TRUE): 'IGNORES FLARES'}     # (short: DPS shares their line)
UF_WORD = ((UF_LARGE, 'LARGE HULLS'), (UF_ONCE, 'USED ONCE'))     # (UF_LATER's INERT
                                        # retired: MASTHEAD works when fitted)
GOOD_WORD = ((ITF_MISSION, 'MISSION CARGO'), (ITF_KEEP, 'KEEPSAKE'), (ITF_PART, 'SHIP PART'))


def _ut(u, k):
    return UTILITIES[u]['terms'][k]


# what a utility does, two lines of at most 23 cells (the 320-pixel page's
# width), the numbers its terms' (12.7.6) - first words, the owner's to edit
UTIL_DESC = {
    U_MANTLE: ('SHIELD +%d ON A KEY' % _ut(U_MANTLE, 'shield'),
               'COSTS %d NRG, %dS REST' % (_ut(U_MANTLE, 'energy'), (_ut(U_MANTLE, 'cool') * 10 + 182) // 364)),
    U_PORTCULLIS: ('JAMS A RUNNER IN %dKM' % (_ut(U_PORTCULLIS, 'reach') // 2000), 'YOUR OWN DRIVE JAMMED'),
    U_GLEANER: ('MORE SALVAGE OUT OF', 'WRECKS AND FIELDS'),
    U_PANNIER: ('%d MORE HOLD CELLS' % _ut(U_PANNIER, 'cells'), ''),
    U_PRIESTHOLE: ('A HIDDEN COMPARTMENT', ''),
    U_WARHORN: ('MORE FIGHTS FIND YOU', 'THE ODDS X%d/%d' % _ut(U_WARHORN, 'odds')),
    U_HUSH: ('FEWER FIGHTS FIND YOU', 'THE ODDS X%d/%d' % _ut(U_HUSH, 'odds')),
    U_HAUBERK: ('HULL +%d' % _ut(U_HAUBERK, 'hull'), 'HEAVY PLATE'),
    U_GOVERNOR: ('POWER ROUTED FURTHER', ''),
    U_COURSER: ('SPEED X%d/%d WHILE HELD' % _ut(U_COURSER, 'speed'), '%d NRG A TICK' % _ut(U_COURSER, 'energy')),
    U_FETCH: ('FLARES NEARLY ALWAYS', 'DECOY AND LAST X%d' % _ut(U_FETCH, 'life')),    # (the arms
                # audit, 2026-12-18: it said A DECOY FOR MISSILES LAUNCHED BY ITSELF -
                # nothing launches by itself; your flares decoy on a draw under 255
                # and live x2, rrsim.decoy, REGULUS-SPEC 12.7.12)
    U_QUIVER: ('FLARES +%d' % _ut(U_QUIVER, 'flares'), ''),
    U_THISTLE: ('FLAK: SHOOTS DOWN', 'MISSILES CLOSE IN'),
    U_TUSK: ('A RAM: %d DAMAGE' % _ut(U_TUSK, 'ram'), 'TO WHAT YOU HIT'),
    U_SQUIRE: ('BEAMS AIM WIDER', 'TARGET AREA +%d' % _ut(U_SQUIRE, 'area')),
    U_REPRIEVE: ('LIVES THROUGH ONE', 'KILLING BLOW, THEN GONE'),
    U_MASTHEAD: ('A LONGER SENSOR REACH', ''),
}
# what a good is, a line (an item with none says nothing)
GOOD_DESC = {I_SCRAP: 'SALVAGED METAL', I_ORE: 'RAW METAL ORE', I_FOOD: 'RATIONS AND STAPLES',
             I_MEDICINE: 'DRUGS AND KITS', I_MACHINES: 'TOOLS AND MACHINERY',
             I_LUXURIES: 'FINE GOODS', I_EFFECTS: 'TO REGULUS: +20% CROWNS', I_CRATE: 'SEALED: DELIVER IT',
             I_ROCK: 'RAW ROCK FROM A BELT'}
# (19.18.16) THE FIVE GOODS MORE say, docked, what the station makes of
# them (g2_kind) - where it is cheap, where it is dear - in the line a good
# says what it is (their names say that); the guest's words follow the
# first GD_LO items' in its table, by kind
# (C1, 28.7) a TRADE GOOD docked: its ROLE here, in the line a good says
# what it is (R_NONE: nothing - banned here)
ROLE_SAY = ('', 'MADE HERE', 'MADE NEARBY', 'TRADED', 'WANTED', 'NEEDED')    # (28.17.6)
GD_LO = I_ROCK + 1
assert sorted(GOOD_DESC) == list(range(1, GD_LO))


def item_icon(it, arm=None):
    """An item's icon number: its glyph byte, past the table ICON_UNKNOWN."""
    import rricons
    g = item(it, arm)['glyph']
    return g if g < rricons.ICON_N else rricons.ICON_UNKNOWN


def wflown(wid, ups=(0, 0), cls=None):
    """A weapon's engine record AS FLOWN (the owner, 2026-12-12: "its stats
    don't reflect the applied upgrades... we apply them in combat anyway"):
    weapon_rec's - the weapon's own two upgrades, which BELONG to the
    weapon (12.7.5) - and, on hull `cls`, the class's damage bonus as
    derive_fields applies it (dmg + (dmg x bonus >> 8), at most 255): the
    mount's record in derive_ship's block, field for field, for every
    number the panel says. `cls` None: the weapon alone (a unit for sale,
    a hold cell's popup)."""
    w = weapon_rec(wid, ups)
    if cls is not None:
        b = CLASSES[cls]['dmg_bonus']
        w['dmg'] = min(255, w['dmg'] + ((w['dmg'] * b) >> 8))
    return w


PANEL_RULE = True       # (the arms audit, 2026-12-18: wpanel; False only in a red arm)


def wpanel(w):
    """(REGULUS-SPEC 19.18.13.2, the arms audit of 2026-12-18) A flown
    record AS THE PANEL SAYS IT - what a press of the key does in the
    tick (rrsim.player_fire), not the record's raw fields where the two
    part: a MISSILE's cooldown at least MSL_COOL (RR_SIMVER 76: a launch
    holds the mount 3 s - the panel said LURCHER 1.0/S); a BOLT's RANGE
    its reach, life x speed hu (its record's `range` is read by no player
    shot: the enemy's alone); a DRAW's FULL draw - dmg + lead / 3, the
    cycle cool + lead, the energy lead x energy; a NOVA's least hit, dmg +
    its least energy >> NOVA_SH (the panel said DAMAGE 0). The guest's
    st_weff (STN)."""
    if not PANEL_RULE:
        return w
    w = dict(w)
    k, fx = w['kind'] & S.WK_MASK, (w['kind'] & S.WK_FXMASK) >> S.WK_FXSH
    if k == S.WK_MSL:
        w['cool'] = max(w['cool'], S.MSL_COOL)
    elif k == S.WK_BOLT:
        w['range'] = (w['life'] * w['speed']) >> 7
    elif k == S.WK_BEAM and fx == FX_DRAW:
        w['dmg'] = min(255, w['dmg'] + w['lead'] // 3)
        w['cool'] = min(255, w['cool'] + w['lead'])
        w['energy'] = min(255, w['energy'] * w['lead'])
    elif k == S.WK_BEAM and fx == FX_NOVA:
        w['dmg'] = min(255, w['dmg'] + (w['energy'] >> S.NOVA_SH))
    return w


def wstats(wid, ups=(0, 0), cls=None):
    """A weapon's numbers as the panel says them: (damage, rate in tenths a
    second, range in tenths of a km, speed m/s (0 instant), energy a shot)
    - the engine record with its upgrades (wflown: on hull `cls`, as
    flown) as a press flies it (wpanel), a tick 1/36.41 s, a range unit
    128 hu, a hu half a metre."""
    w = wpanel(wflown(wid, ups, cls))
    return w['dmg'], 364 // w['cool'], w['range'] * 64 // 100, w['speed'] * 3641 // 200, w['energy']


def wdps(wid, ups=(0, 0), cls=None):
    """DAMAGE A SECOND in tenths (the owner: "Dps would be nice if there is
    room"): damage x 364 / cool - a hit's damage at the rate, a PAIR's two
    missiles a press (the arms audit, 2026-12-18) - at most 65535 (the
    guest's word); on hull `cls` as flown (wflown, wpanel)."""
    w = wpanel(wflown(wid, ups, cls))
    pair = (PANEL_RULE and w['kind'] & S.WK_MASK == S.WK_MSL
            and (w['kind'] & S.WK_FXMASK) >> S.WK_FXSH == FX_PAIR)
    return min(65535, w['dmg'] * (2 if pair else 1) * 364 // w['cool'])


# (2026-12-12) the panel's contexts that say a weapon AS FLOWN on the ship's
# hull: what a slot holds, and OUTFIT's FIT row (the cell's weapon as it
# would fly on this hull, beside what the slot flies now). A unit for sale
# and a hold cell's popup say the weapon alone.
PANEL_FLOWN = ('fitted', 'hold')


def _tenths(v):
    return '%d.%d' % (v // 10, v % 10)


def _pl(left, right, w):
    """A panel line: `left` at the left, `right` at the right with a cell
    between at least - or, with no room for both, `left` alone."""
    if not right or len(left) + len(right) >= w:
        return left[:w]
    return _lr(left, right, w)


def hold_count(v, it):
    """Units in the hold of an item (an instance counted as its bare item)."""
    return sum(n for i, n in v['hold'] if i and item(i, v.get('arm')).get('base', i) == it)


def _ups_tag(ups):
    return ' '.join(UP_LABEL[u >> 4] + '%d' % (u & 15) for u in ups if u and 0 < u >> 4 < 13)


def item_panel(v, st, it, form='lo', ctx='market', ups=(0, 0), rnd=None, now=None, sl=None, hidden=False):
    """THE PANEL for item `it` (bare; an instance as its bare item with
    `ups` and `rnd` its rounds) -> (icon, PANEL_ROWS lines). ctx: 'market'
    (a unit for sale: its FIRST RACK free), 'hold' (a cell OUTFIT can fit:
    `now` the slot's thing or None - the last line the comparison),
    'fitted' (what slot `sl` holds: its rack and reserve, its upgrades),
    'inv' (a hold cell in the inventory's popup, 19.18.14: as 'hold', the
    last line its count). `st` None: no station (in flight) - a good's
    price here and what a station pays are not said."""
    w = body_w(form)
    x = ITEMS[it]
    pad = ' ' * ICON_CELLS
    L = []
    last = _pl('IN THE HOLD', '%d' % hold_count(v, it), w)
    if hidden:                          # (28.11.10) the hidden cell's popup
        last = 'HIDDEN: SCANS MISS IT'
    if x['flags'] & ITF_WEAPON:
        wid = x['part']
        r = WEAPONS[wid]
        hc = v['cls'] if ctx in PANEL_FLOWN else None
        d, rt, rg, sp, en = wstats(wid, ups, hc)
        L.append(_pl(pad + r['name'], WT_NAMES[r['form']] + ' ' + SZ_NAMES[r['size']], w))
        L.append(_pl(pad + ('SPEED %dM/S' % sp if sp else 'INSTANT HIT'), 'MASS %dT' % x['mass'], w))
        L.append(_pl('DAMAGE %d' % d, 'RATE %s/S' % _tenths(rt), w))
        L.append(_pl('RANGE %sKM' % _tenths(rg), 'NRG %d/SHOT' % en if en else 'NO NRG', w))
        if ctx == 'fitted':
            f = mount_now(v, sl)
            rack = f[2]
        else:
            rack = r['rack']
        if not rack:
            L.append('ON ENERGY: NO ROUNDS')
        elif ctx == 'market':
            L.append(_pl('RACK %d' % rack, '1ST RACK FREE', w))
        elif ctx in ('hold', 'inv'):
            L.append(_pl('RACK %d' % rack, 'CARRIES %d' % rnd if rnd else 'ARRIVES EMPTY', w))
        else:
            sh = v['ship']
            L.append(_pl('RACK %d/%d' % (sh['ammo'][sl], rack),     # (RR_SIMVER 85:
                         '+1 A JUMP' if wid == W_LODESTONE else 'RSV %d' % sh['rsv'][sl], w))  # 12.7.11.2)
        fx = (r['rec']['kind'] & S.WK_FXMASK) >> S.WK_FXSH
        L.append(_pl(FX_WORDS.get((r['form'] == WT_MSL, fx), 'LARGE HULLS ONLY' if r['flags'] & WF_LARGE else ''),
                     'DPS %s' % _tenths(wdps(wid, ups, hc)), w))
        if ctx == 'fitted':
            t = _ups_tag(ups)
            last = ('UPGRADES ' + t) if t else 'NO UPGRADES'
    elif x['flags'] & ITF_UTIL:
        u = x['part']
        q = UTILITIES[u]
        L.append(_pl(pad + q['name'], UM_NAMES[q['mode']], w))
        fw = next((t for f_, t in UF_WORD if q['flags'] & f_), '')
        L.append(_pl(pad + fw, 'MASS %dT' % x['mass'], w))
        L += list(UTIL_DESC.get(u, ('', '')))
        L += ['', '']
        if ctx == 'fitted':
            last = ''
    else:
        kw = next((t for f_, t in GOOD_WORD if x['flags'] & f_), 'TRADE GOOD')
        L.append(_pl(pad + x['name'], kw, w))
        L.append(_pl(pad + 'MASS %dT' % x['mass'], 'STACK %d' % x['stack'], w))
        tr = st.get('trade') if st else None
        if it in CONTRA:                # (28.11.11) CONTRABAND, LEGAL / BANNED HERE
            L.append(_pl('CONTRABAND', ('LEGAL HERE' if tr[it]['role'] else 'BANNED HERE')
                         if tr and it in tr else '', w))
        else:
            L.append(ROLE_SAY[tr[it]['role']] if tr and it in tr else GOOD_DESC.get(it, ''))
        ask = item_price(st, it) if st else 0
        L.append(_pl('VALUE %dCR' % x['value'], 'HERE %dCR' % ask if ask else '', w))
        bid = sell_price(st, it) if st else 0
        L.append(('STATION PAYS %dCR' % bid if bid else 'NOT BUYING') if st else '')
        L.append('')
    if ctx == 'hold':
        if now is None:
            last = 'NOW: NOTHING FITTED'
        else:
            nx = ITEMS[now[0]]
            if nx['flags'] & ITF_WEAPON:
                d, rt, _, _, _ = wstats(nx['part'], now[1], v['cls'])
                rgt = 'DMG %d %s/S' % (d, _tenths(rt))
            elif nx['flags'] & ITF_PART:    # (2026-12-11) a part fitted: its name alone
                rgt = ''
            else:
                rgt = UM_NAMES[UTILITIES[nx['part']]['mode']]
            nm = nx['name'] if len(nx['name']) + len(rgt) + 5 <= w else nx['label']
            last = _pl('NOW ' + nm, rgt, w)
    L.append(last)
    assert len(L) == PANEL_ROWS and all(len(t) <= w for t in L), L
    return item_icon(it), [t.ljust(w) for t in L]


def part_panel(v, sl, form='lo'):
    """OUTFIT's panel for the SHIELD or PLANT slot: the part's (or STOCK's)
    name and the slot, then the PARTS tab's pane (slot_pane) from its MASS."""
    import rricons
    w = body_w(form)
    p = slot_pane(v, sl, form)
    pad = ' ' * ICON_CELLS
    L = [_pl(pad + p[0], SL_LABEL[sl], w), pad + p[1]] + p[2:]
    L = (L + [''] * PANEL_ROWS)[:PANEL_ROWS]
    return rricons.ICON['part'], [t[:w].ljust(w) for t in L]


def thing_panel(v, st, sl, form='lo'):
    """The panel of what slot `sl` holds (OUTFIT's slots, its SELL, REMOVE
    and UPGRADES rows): a part's, the thing's (ctx 'fitted'), or an empty
    slot's word and the blank icon."""
    if sl >= SL_SHIELD:                 # (DRIVE, ARMOUR too: the PARTS tab's popup)
        return part_panel(v, sl, form)
    th = slot_thing(v, sl)
    w = body_w(form)
    if th is None:
        t = 'NO WEAPON FITTED' if sl in (SL_GUN, SL_ALT) else 'NO UTILITY FITTED'
        return 0, [(' ' * ICON_CELLS + t).ljust(w)] + [' ' * w] * (PANEL_ROWS - 1)
    return item_panel(v, st, th[0], form, 'fitted', th[1], th[2], sl=sl)


def outfit_panel(v, st, form='lo', cur=0, fcur=None):
    """OUTFIT's panel: the slot's thing (the slots' focus, and the form's
    SELL, REMOVE and UPGRADES rows), or a FIT row's hold cell with what the
    slot holds now on its last line."""
    sl = slot_list(v, True)[cur]
    if fcur is not None:
        kind, d = outfit_sel(v, st, sl, fcur)
        if kind == O_FIT:
            it = v['hold'][d][0]
            x = item(it, v.get('arm'))
            return item_panel(v, st, x.get('base', it), form, 'hold', _inst_ups(v, it), x.get('rounds', 0),
                              now=slot_thing(v, sl))
    return thing_panel(v, st, sl, form)


def market_panel(v, st, form='lo', cur=0):
    return item_panel(v, st, st['stock'][cur], form, 'market')


# THE INVENTORY'S POPUP (19.18.14, the owner: "Maybe a key to overlay stats
# in a 'popup'? That benefits looting too. 'I looted this, what is it?'"):
# ENTER on the HOLD tab (in flight, docked, and the station's SELL grid) or
# the PARTS tab opens THE SAME PANEL over the page's lower rows (D until
# REGULUS-SPEC 19.12.2, the owner's Q164: "Enter only is fine, as long as
# you can get to the info screen"). Esc closes it; on the inventory Enter
# closes it too; on SELL's grid ENTER SELLS (the popup is the sale's look
# first); any other key closes it and does what it does
POP_KEY = 'ENTER'
POP_FOOT = 'ESC:CLOSE'
POP_ENTER = (0, 2)


def pop_opens(key, station=False, tab=0):
    """True when `key` ('ENTER', ...) opens the popup: Enter on the
    inventory's POP_ENTER tabs, and on the station's SELL grid (`station`)"""
    return key == POP_KEY and (station or tab in POP_ENTER)


def pop_closes_only(key, station=False):
    """With the popup up: True when `key` closes it and does nothing else -
    Esc anywhere, Enter on the inventory (on SELL's grid Enter SELLS)"""
    return key == 'ESC' or (key == 'ENTER' and not station)


def inv_popup(v, form='lo', tab=0, cell=None, cur=0, st=None):
    """-> (icon, PANEL_ROWS lines) or None (nothing to show: an empty or
    breached cell, the SHIP tab). `st` the station (SELL's prices) or None."""
    if tab == 0:
        it, _ = v['hold'][cell]
        if not it or v['ship']['hdmg'] >> cell & 1:
            return None
        x = item(it, v.get('arm'))
        if it >= I_ARMOURY and 'base' not in x:
            return None
        return item_panel(v, st, x.get('base', it), form, 'inv', _inst_ups(v, it), x.get('rounds', 0),
                          hidden=cell == hidden_of(v['cls'], v['ship']['util']))
    if tab == 2:
        return thing_panel(v, st, slot_list(v)[cur], form)
    return None


# STN's generated data (rrstn.inc): a class record, then the outlines
STNC = [('role', '9s'), ('mask', 'I'), ('latc', 'B'), ('latr', 'B'),
        ('speed', 'H'), ('turn', 'B'), ('hull', 'H'), ('shield', 'H'), ('energy', 'H'),
        ('armour', 'B'), ('plant', 'B'), ('drive', 'B'), ('mass', 'B'), ('gun', 'B'),
        ('alt', 'B'), ('out0', 'H'), ('out1', 'H'), ('jtank', 'B'), ('stank', 'B'),
        ('flares', 'B'), ('pmask', 'I')]
STNC_FMT = '<' + ''.join(f for _, f in STNC)
STNC_SIZE = struct.calcsize(STNC_FMT)
# (the size pass, 2026-12: a part's NAME is its item's, stn_items row
# STN_NIP0 + id - STOCK's, id 0, st_s_stock; its weapon kind no module read)
STNP = [('slot', 'B'), ('mass', 'B'), ('plant', 'B'), ('armour', 'B'), ('shield', 'B'),
        ('drive', 'B')]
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
    pn = A.PANNIER[c[0]]                # (19.4.1: ONE placement, the class's own
    g = A.grid(ad, pn[0] if pn else c[2], A.raster(polys, W, H), pitch)    # picture)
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
    W = []
    L = ['; rrstn.inc - generated by tools/rrship.py stn (REGULUS-SPEC 19.14). DO NOT EDIT.',
         'STN_NCLASS equ %d' % CLASS_N, 'STN_NITEM equ %d' % ITEM_N, 'ITF_GOODS equ %d' % ITF_GOODS, 'STN_NPART equ %d' % PART_N,
         'STN_IMSN0 equ %d' % I_MSN0, 'STN_ICRATE equ %d' % I_CRATE,
         'STN_ITEMSZ equ %d' % ITEM_SIZE, 'STNC_SIZE equ %d' % STNC_SIZE, 'STNP_SIZE equ %d' % STNP_SIZE,
         'STN_CRMAX equ %d' % CR_MAX, 'STN_ARMMAX equ %d' % S.ARMOUR_MAX, 'STN_FMIN equ %d' % F_MIN,
         'STN_LOADSH equ %d' % LOAD_SH, 'STN_TURNMIN equ %d' % TURN_MIN, 'STN_LANEF equ %d' % 1, 'STN_JHOME equ %d' % FUEL['jhome'], 'STN_JLO equ %d' % FUEL['jamt_lo'], 'STN_JLOW equ %d' % FUEL['jlow'], 'STN_JREF equ %d' % FUEL['jref'],
         'STN_JMAX equ %d' % FUEL['jmax'], 'STN_SSTEP equ %d' % FUEL['sstep'], 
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
                        p.get('shield_max', 0), p.get('drive', 0))
        assert not pid or ITEMS[part_item(pid)]['name'] == p['name']
        L.append('    db %s' % ', '.join(str(x) for x in b))
    # THE OUTLINES' WORDS: 0 in a record assembled without STN_HASWORDS (RR_ABI
    # 117-145: TLK's and the station core's copies, which never drew one). The
    # file is TWO PARTS: the tables (THE FRONT until RR_ABI 146, REGULUS-SPEC
    # 19.13.3), and (STN_WORDS) the words - the outlines, OUTFIT's and the
    # detail panel's - which STN includes after its code (19.13.4)
    L += ['%ifdef STN_HASWORDS', ' %define STN_OUTP(x) x', '%else', ' %define STN_OUTP(x) 0', '%endif']
    L.append('stn_classes:')
    for k, c in enumerate(CLASSES):
        fm = fence_mask(k)              # (19.4.1: the lattice drawn is every cell
        lat = (max(i % LAT_W for i in range(CELLS) if fm >> i & 1) + 1,     # the hold
               max(i // LAT_W for i in range(CELLS) if fm >> i & 1) + 1)    # can have)
        assert len(c['role']) <= 8, c['role']   # NUL-ended in 9 (the name: FS_PNAMES)
        L.append('    db ' + ', '.join(str(x) for x in c['role'].encode().ljust(9, b'\0')))
        L.append('    dd 0x%08X' % c['mask'])
        L.append('    db %d, %d' % lat)
        L.append('    dw %d' % c['speed_max'])
        L.append('    db %d' % c['turn_rate'])
        L.append('    dw %d, %d, %d' % (c['hull_max'], c['shield_max'], c['energy_max']))
        L.append('    db %d, %d, %d, %d, %d, %d' % (c['armour'], c['plant'], c['drive'], c['mass'],
                                                  S.wk(c['w'][0]), S.wk(c['w'][1])))
        L.append('    dw STN_OUTP(stn_out%d_0), STN_OUTP(stn_out%d_1)' % (k, k))
        L.append('    db %d, %d, %d' % (c['jtank'], c['stank'], c['flares']))
        L.append('    dd 0x%08X' % PANNIER_PMASK[k])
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
            W.append('stn_out%d_%d: db %s' % (k, fi, ', '.join(str(x) for x in b)))
    L.append('STN_OUTBYTES equ %d' % total)
    # THE STATIONS (19.18): STN_NUM, the services' bits, the items' ids
    import rrgal as G_
    import rrnav as N_
    assert all(weapon_item(w) == STN_IW0 + w for w in range(1, W_N) if WEAPONS[w]['form'] != WT_AUTO)
    assert all(util_item(u) == STN_IU0 + u for u in range(1, U_N))
    assert len(STN_GOODS) == 5 and max(STN_NUM['level']) * 65535 // 100 < 1 << 20
    # (19.18.16.2) st_srec's sell % is sell_eq + band x 3 (add al, al; add al,
    # dl), a byte; st_iprice's floor value x buy_floor / 100 in a word
    assert STN_NUM['sell_eqk'] == 3 and 0 < STN_NUM['sell_eq'] - 6 and STN_NUM['sell_eq'] + 9 < 128
    assert max(it['value'] for it in ITEMS if it) * max(STN_NUM['buy_floor'], 100) < 1 << 24
    for nm, val in (('RHULL', STN_NUM['repair_hull']), ('RCELL', STN_NUM['repair_cell']),
                    ('FLARE', STN_NUM['flare']), ('JF', STN_NUM['jfuel']), ('SF', STN_NUM['sfuel']),
                    ('ODREP', STN_NUM['odds_repair']), ('ODARM', STN_NUM['odds_rearm']),
                    ('ODOUT', STN_NUM['odds_outfit']), ('ODMKT', STN_NUM['odds_market']),
                    ('VARY', STN_NUM['vary']), ('SELL', STN_NUM['sell']), ('GOODS', STN_NUM['goods']),
                    ('PIRATE', STN_NUM['pirate']), ('IW0', STN_IW0), ('IU0', STN_IU0), ('SCALLY', F_SCALLY),
                    ('STOCKN', STOCK_N), ('NOPOI', NO_POI), ('KSTATION', N_.K_STATION), ('KGATE', N_.K_GATE), ('KPLANET', N_.K_PLANET),
                    ('MREFINERY', G_.M_REFINERY), ('TIERMAX', TIER_MAX),
                    ('YARD', STN_NUM['yard']), ('ISCRAP', I_SCRAP), ('UPANNIER', U_PANNIER),
                    ('NTSELL', FUEL['tanker_sell']), ('NTX', FUEL['tanker_x']),
                    ('SELLEQ', STN_NUM['sell_eq']), ('BUYFL', STN_NUM['buy_floor']),
                    ('IEQ0', I_EQ0), ('IEQ1', I_EQ1),
                    ('NTKSVC', TANKER_SVC)):
        L.append('STN_N%s equ %d' % (nm, val))
    # (19.18.16) THE STATION RECORD'S TABLES, the core's (st_srec): STN
    # expands STN_CTABLES beside the core's code (REGULUS-SPEC 19.13.4; in
    # STC, read cs:, RR_ABI 141-144). The racks (stn_wrack) are W's, below:
    # one copy, the core's reads and the detail panel's
    L.append('%macro STN_CTABLES 0')
    L.append('stn_level: db %s' % ', '.join(str(x) for x in STN_NUM['level']))
    L.append('stn_goods: db %s' % ', '.join(str(x) for x in DRAW_GOODS))
    L.append('stn_trg: db %s' % ', '.join(str(x) for x in TRADE_GOODS))     # (28.14: st_tr's order)
    L.append('%endmacro')
    W.append('stn_wrack: db %s' % ', '.join(str(0 if w is None else w['rack']) for w in WEAPONS))
    # (19.18.16) THE FIVE GOODS MORE: items STN_IG2.., where each is made and
    # wanted (g2_bits), the bias - the tables STN's alone (st_g2s), in W
    L += ['STN_NMGOODS equ %d' % len(DRAW_GOODS), 'STN_NTRG equ %d' % len(TRADE_GOODS), 'STN_NTRROW equ 17']
    # (28.11, C1) CONTRABAND in STN: the back room's numbers (its sale, its
    # sting, its cap), the hidden cell by class, the contraband goods'
    # wanters (a faction mask, by good from STN_ICON0), the fine's % by law
    B_ = BACKROOM
    assert list(CONTRA_ITEMS) == list(range(CONTRA_ITEMS[0], CONTRA_ITEMS[0] + len(CONTRA_ITEMS)))
    L += ['STN_NICON0 equ %d' % CONTRA_ITEMS[0], 'STN_NICONN equ %d' % len(CONTRA_ITEMS),
          'STN_NGICON0 equ %d' % TRADE_GOODS.index(CONTRA_ITEMS[0]),
          'STN_NBRPAY equ %d' % B_['br_pay'], 'STN_NBRFALL equ %d' % B_['br_fall'],
          'STN_NBRFLOOR equ %d' % B_['br_floor'], 'STN_NBRWANT equ %d' % B_['br_want'],
          'STN_NBRCAP equ %d' % B_['br_cap'], 'STN_NBRLOT equ %d' % B_['br_lot'],
          'STN_NSTMIN equ %d' % B_['sting_min'], 'STN_NSTMAX equ %d' % B_['sting_max'],
          'STN_NBRFL equ %d' % B_['br_flush'], 'STN_NFLPCT equ %d' % B_['flush_pct'],
          'STN_NSCFLOOR equ %d' % SCAN_FLOOR, 'STN_NUPRH equ %d' % U_PRIESTHOLE,
          'STN_NTRCON equ 3', 'STN_NTRC equ 16']
    L.append('%macro STN_KTABLES 0')
    L.append('stn_hid: db %s' % ', '.join(str(hidden_cell(k)) for k in range(8)))
    L.append('stn_brst: db %s' % ', '.join(str(x) for x in B_['br_sting']))
    L.append('stn_fine: db %s' % ', '.join(str(B_['fine_pct'][max(l, 1)]) for l in range(4)))
    L.append('stn_srep: db %s' % ', '.join(str(B_['scan_rep'][max(l, 1)] & 255) for l in range(4)))
    L.append('stn_brw: db %s' % ', '.join(str(sum(1 << f for f in CONTRA[it]['wants'])) for it in CONTRA_ITEMS))
    L.append('%endmacro')
    # OUTFIT (19.18.5): the upgrades' words, the stats each weapon takes
    for nm, val in (('UPG', STN_NUM['upg']), ('SWPCT', STN_NUM['swap_pct']), ('SWMIN', STN_NUM['swap_min']),
                    ('UPMAX', 12), ('FOCUS', UP_FOCUS), ('FOCUSCAP', UP_CAP[UP_FOCUS]),
                    ('UPVAL', UP_VALUE), ('IARM', I_ARMOURY), ('ARMN', ARMOURY_N), ('ARMPART', ARM_PART),
                    ('IP0', part_item(1) - 1), ('ITFW', ITF_WEAPON), ('ITFU', ITF_UTIL)):
        L.append('STN_N%s equ %d' % (nm, val))
    assert all(part_item(q) == part_item(1) - 1 + q for q in range(1, PART_N))
    assert len(UP_NAMES) == 13
    # (12.7.5.3) FIVE GRADES: each stat's CAP in st_uwords' order (a weapon's
    # 1..12, the SHIELD's 13-14, the PLANT's 15-16, the DRIVE's 17-18), the
    # PRICE LADDER (st_uprice) and an upgrade's WORTH by grade (st_upval)
    L.append('stn_upcap: db 0, %s' % ', '.join(str(c) for c in
                                               [UP_CAP[x] for x in range(1, 13)] +
                                               [UPS_CAP[x] for x in (1, 2)] + [UPP_CAP[x] for x in (1, 2)] +
                                               [UPD_CAP[x] for x in (1, 2)]))
    L.append('stn_uppr: dw %s' % ', '.join(str(x) for x in UP_PRICE))
    L.append('stn_upw: dw %s' % ', '.join(str(x) for x in UP_WORTH))
    L.append('STN_NGMAX equ %d' % UP_GRADE_MAX)
    # the names (10, NUL-padded) and short words (2): a weapon's stats 0..12,
    # then the SHIELD part's two (13, 14), then the PLANT part's (15, 16).
    # STN's WORDS - these and the detail panel's below - go to W, the file's
    # second part (%ifdef STN_WORDS), which STN assembles after its code (the
    # first part was THE FRONT, RR_ABI 124-145: REGULUS-SPEC 19.13.3)
    # (the size pass, 2026-12: THE WORD LISTS - each table its strings one
    # after another, NUL-ended, an entry with none an empty string; st_strn
    # finds the n-th - where each was a pointer table or a padded row)
    W.append('stn_upn: db %s' % ', '.join(', '.join(str(c) for c in (n_ or '').encode() + b'\0')
                                          for n_ in UP_NAMES + UPS_NAMES[1:] + UPP_NAMES[1:] + UPD_NAMES[1:]))
    W.append('stn_upl: db %s' % ', '.join(', '.join(str(c) for c in (n_ or '  ').encode())
                                          for n_ in UP_LABEL + UPS_LABEL[1:] + UPP_LABEL[1:] + UPD_LABEL[1:]))
    L.append('stn_upfit: dw %s' % ', '.join(str(sum(1 << x for x in range(1, 13) if w_ and up_fits(w_, x)))
                                            for w_ in range(W_N)))
    for k, (x, y) in enumerate(msg_slot(f) for f in ('lo', 'herc')):
        L.append('STN_MSGX%d equ %d' % (k, x))
        L.append('STN_MSGY%d equ %d' % (k, y))
    # THE DETAIL PANEL (19.18.13): the icons' count (the icons are the ART's,
    # RRA_ICONS: TABLES, rrface.py), a utility's two lines, a good's line, a
    # weapon's FX word - the words as NUL-ended strings, each table a word an
    # entry (0: none)
    L += ['STN_NICON equ %d' % IC.ICON_N, 'STN_ICUNK equ %d' % IC.ICON_UNKNOWN,
          'STN_ICPART equ %d' % IC.ICON['part'], 'STN_PANR equ %d' % PANEL_ROWS, 'STN_ICC equ %d' % ICON_CELLS]
    assert all(len(t) <= body_w('lo') for d in UTIL_DESC.values() for t in d)
    L.append('STN_NGDESC equ %d' % GD_LO)     # (19.18.16: then STN_NG2 of the goods more)
    assert all(len(t) <= body_w('lo') for t in list(GOOD_DESC.values()) + list(ROLE_SAY))
    # (19.7.1, the owner 2026-12-12) EFFECTS carried to REGULUS: the award
    # x rrgal.META_EFX/100 - its line says the same number
    assert '+%d%%' % (_G().META_EFX - 100) in GOOD_DESC[I_EFFECTS]
    def wlist(lab, words):              # (every entry, the trailing empties too)
        W.append(lab + ':')
        for t in words:
            W.append("    db '%s', 0" % t if t else '    db 0')
    assert all(UTIL_DESC[u][0] for u in UTIL_DESC)
    wlist('stn_udesc', [t for u in range(U_N) for t in (UTIL_DESC.get(u) or ('', ''))])
    wlist('stn_gdesc', [GOOD_DESC.get(i, '') for i in range(GD_LO)] + [t or '' for t in ROLE_SAY])
    wlist('stn_fxw', [FX_WORDS.get((bool(m), f), '') for m in (0, 1) for f in range(8)])
    os.makedirs(outdir, exist_ok=True)
    L = ['%ifndef STN_WORDS'] + L + ['%else'] + W + ['%endif']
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
    bad = minstep_problems() + effect_problems()   # (the owner's minimum step, 12.7.5.1,
                                    # and its arms as flown, 12.7.5.5:
    if bad:                         # no guest table is written on a failure)
        sys.exit('rrship: the minimum step fails (REGULUS-SPEC 12.7.5.1): %d grades change '
                 'nothing, e.g. %s' % (len(bad), '; '.join(bad[:4])))
    L = ['; rrshipf.inc - generated by tools/rrship.py emit-fence (REGULUS-SPEC 19.7). DO NOT EDIT.',
         'RRSHP_CLASSES equ %d' % CLASS_N, 'RRSHP_CLASSMAX equ %d' % CLASS_MAX,
         'RRSHP_PARTS equ %d' % PART_N, 'RRSHP_ITEMS equ %d' % ITEM_N, 'RRSHP_BGS equ %d' % BG_N,
         'RRSHP_ROUTES equ %d' % SM.ROUTE_N, 'RRSHP_BRKS equ %d' % len(BREACH_AT),
         'RRSHP_CRMAX equ %d' % CR_MAX, 'RRSHP_INTROMAX equ %d' % INTRO_STORY,
         'RRSHP_SLOTS equ %d' % PART_SLOTS,
         'RRSHP_IARM equ %d' % I_ARMOURY, 'RRSHP_ARMN equ %d' % ARMOURY_N, 'RRSHP_ARMPART equ %d' % ARM_PART,
         'RRSHP_IMSN equ %d' % I_MSN0, 'RRSHP_MSNN equ %d' % MSN_SLOTS,  # (24.12: the crates)
         'RRSHP_IEFX equ %d' % I_EFFECTS,     # (19.7.1: SHL's sh_efx, the EFFECTS bonus)
         '%macro RRSHP_FENCE 0',
         'rrshp_fmask: dd %s' % ', '.join('0x%08X' % fence_mask(k) for k in range(CLASS_N)),
         'rrshp_fpslot: db %s' % ', '.join(str(0xFF if p is None else p['slot']) for p in PARTS),
         'rrshp_fstack: db %s' % ', '.join(str(0 if it is None else it['stack']) for it in ITEMS),
         # (RR_ABI 53) a row a WEAPON and a UTILITY: the (class, mount or
         # slot) pairs it may sit in, bit class x 2 + k (mount_ok, util_ok)
         'rrshp_fwfit: dw %s' % ', '.join(str(fit_mask(i, mount_ok)) for i in range(W_N)),
         'rrshp_fufit: dw %s' % ', '.join(str(fit_mask(i, util_ok)) for i in range(U_N)),
         '%endmacro',
         'RRSHP_NWPN equ %d' % W_N, 'RRSHP_NUTIL equ %d' % U_N,
         '%macro RRSHP_NAMES 0',
         'rrshp_cname: db %s' % ', '.join("'%-8s'" % nm[:8] for nm in CLASS_NAMES),
         '%endmacro',
         # (RR_ABI 53) SHL's first save: the stock fit's RESERVES by class
         '%macro RRSHP_RSV 0',
         'rrshp_rsv: dw %s' % ', '.join(str(v) for k in range(CLASS_N) for v in stock_reserves(k)),
         'rrshp_tank: db %s' % ', '.join(str(v) for k in range(CLASS_N) for v in (JTANK[k], STANK[k])),
         # (18.26.5.1) QUICK SKIRMISH's PLAYER TIER: the mounts' weapons
         # NAMED (skirm_guns), so sh_ptfit's upgrades are read
         'rrshp_sfit: db %s' % ', '.join(str(v) for k in range(CLASS_N) for v in skirm_guns(k)),
         # (18.26.5.1's GUN, 2026-12-16) G's choices by class, bit w a
         # weapon id (skirm_gunsel), and the weapons' 3-letter labels from
         # id 1 (the YOU row's hint)
         'rrshp_sgun: dw %s' % ', '.join(str(sum(1 << (w - 1) for w in skirm_gunsel(k)))
                                         for k in range(CLASS_N)),
         'rrshp_slab: db %s' % ', '.join("'%s'" % WEAPONS[w]['label'] for w in range(1, 17)),
         '%endmacro']
    # (18.26.5.1's GUN) SHL steps an id 1..16 over a WORD mask (bit id - 1):
    # every choice and every stock gun one of those, its label three letters
    assert all(0 < w <= 16 for k in range(CLASS_N) for w in skirm_gunsel(k) + skirm_guns(k)[:1]), \
        'rrshp_sgun: a GUN id past 16 (SHL steps a word mask, bit id - 1)'
    assert all(len(WEAPONS[w]['label']) == 3 for w in range(1, 17)), 'rrshp_slab: 3 letters'
    # (18.26.5.1) sh_ptfit writes each of its four pairs (the two mounts',
    # the SHIELD's, the PLANT's) as ONE word, (s1 << 4 | g) << 8 | s0 << 4 | g
    assert SKIRM_WUPS == SKIRM_SUPS == SKIRM_PUPS, 'sh_ptfit writes one stat pair three times'
    assert UP_CAP[SKIRM_AUPS[0]] == SKIRM_TIER_MAX and UP_CAP[SKIRM_AUPS[1]] == 3, \
        'sh_ptfit: the ALT pair - its first to the tier, its second at most RRSHP_SKC3 (12.7.5.5)'
    # (12.7.5.3) sh_ptfit's grades: the mounts' pair and the SHIELD's first
    # to the tier, the SHIELD's second and the PLANT's pair at most RRSHP_SKC3
    assert [UP_CAP[x] for x in SKIRM_WUPS] == [SKIRM_TIER_MAX] * 2 and \
        UPS_CAP[SKIRM_SUPS[0]] == SKIRM_TIER_MAX and UPS_CAP[SKIRM_SUPS[1]] == 3 and \
        [UPP_CAP[x] for x in SKIRM_PUPS] == [3, 3], 'sh_ptfit: the caps it assumes'
    assert SKIRM_TIER_MAX == 5, 'SHL steps the row 0..RRSHP_SKMAX, wrapping (12.7.5.3)'
    L += ['RRSHP_SKUP0 equ %d' % SKIRM_WUPS[0], 'RRSHP_SKUP1 equ %d' % SKIRM_WUPS[1],
          'RRSHP_SKA0 equ %d' % SKIRM_AUPS[0], 'RRSHP_SKA1 equ %d' % SKIRM_AUPS[1],
          'RRSHP_SKMAX equ %d' % SKIRM_TIER_MAX, 'RRSHP_SKJINK equ %d' % SKIRM_JINK, 'RRSHP_SKC3 equ 3']
    # (RR_ABI 56, Wave H5) NEW RUN's pages and its first save: the unlock
    # costs, and by background its credits and the cargo hold_put leaves in
    # each class's hold - RRSHP_NHC (cell, item, count) triples, cell 0FFh
    # none (rrship.new_run, the reference)
    trip = []
    for bg in range(BG_N):
        for k in range(CLASS_N):
            h = hold_empty()
            for item, n in BACKGROUNDS[bg]['cargo']:
                h, _left = hold_put(h, CLASSES[k]['mask'], 0, item, n)
            trip.append([(i, it, n) for i, (it, n) in enumerate(h) if it])
    nhc = max(1, max(len(t) for t in trip))
    L += ['RRSHP_NHC equ %d' % nhc, '%macro RRSHP_NEWRUN 0',
          'rrshp_unlock: dw %s' % ', '.join(str(c['unlock']) for c in CLASSES),
          'rrshp_bgcr: dd %s' % ', '.join(str(b['credits']) for b in BACKGROUNDS),
          'rrshp_pkfit: dw %s   ; (15.10.5) ...and its fit mask (class x 2 + k)'
          % ', '.join(str(fit_mask(pilot_kit(c)[0], util_ok)) for c in range(PILOT_N)),
          'rrshp_pfac: db %s   ; (15.10.3) FRIENDS IN PORT: a card\'s faction (0: HOME\'s)'
          % ', '.join(str(PILOT_FAC[c]) for c in range(PILOT_N)),
          'rrshp_pkit: db %s   ; (25.2, 15.10.5) a card\'s KIT: the UTILITY fitted first'
          % ', '.join(str(pilot_kit(c)[0]) for c in range(PILOT_N)),
          'rrshp_pjt: db %s    ; (25.2) and the jump-tank levels it adds'
          % ', '.join(str(pilot_kit(c)[1]) for c in range(PILOT_N)),
          ]
    # the holds by (pilot x classes + class): an index into the distinct
    # ones (the size pass, 2026-12-12: 48 rows of which 6 differ)
    rows = []
    for t in trip:
        t = tuple(t + [(0xFF, 0, 0)] * (nhc - len(t)))
        if t not in rows:
            rows.append(t)
    assert len(rows) * nhc * 3 < 256
    L.append('rrshp_bgix: db %s' % ', '.join(
        '%d' % (rows.index(tuple(t + [(0xFF, 0, 0)] * (nhc - len(t)))) * nhc * 3) for t in trip))
    L.append('rrshp_bghold:')
    for t in rows:
        L.append('    db %s' % ', '.join('%d, %d, %d' % c for c in t))
    L.append('%endmacro')
    # (RR_ABI 84, 15.10) THE CATALOGUE, a row an entry (RRCE_*), and the
    # PILOTS (RRPI_*): the numbers; the words are rrnewrun.inc's
    L += ['RRSHP_CATN equ %d' % CAT_N, 'RRSHP_PERKN equ %d' % PERK_N,
          'RRSHP_PILOTN equ %d' % PILOT_N, 'RRSHP_PSLMAX equ %d' % PERK_SLOTS_MAX,
          'RRSHP_JLEVELS equ %d' % JTANK_LEVELS, 'RRSHP_UPFPURSE equ %d' % UPF_PURSE,
          'RRSHP_JRUNMAX equ %d' % JTANK_RUNMAX, 'RRSHP_UPFCAN2 equ %d' % UPF_CAN2,
          'RRSHP_UPFMEM1 equ %d' % UPF_MEM1, 'RRSHP_UPFMEM2 equ %d' % UPF_MEM2,
          'RRSHP_UPFATLAS equ %d' % UPF_ATLAS, 'RRSHP_MEM1 equ %d' % (100 + MEM_PCT[0]),
          'RRSHP_MEM2 equ %d' % (100 + MEM_PCT[1]), 'RRSHP_EFXK equ %d' % EFX_KEEP,
          'RRSHP_PKSPARE equ %d' % PK_SPARE, 'RRSHP_PKN equ %d' % PERK_N,
          'RRSHP_TWOSL equ %d' % sum(1 << k for k, c in enumerate(CLASSES) if c['uslots'] >= 2),
          'RRSHP_PURSE equ %d' % CATALOGUE[_CAT_AT['STARTER PURSE']]['arg'],
          'RRSHP_JSTART equ %d' % FUEL['jstart']]
    for k, n in enumerate(CK_NAMES):
        L.append('RRCK_%s equ %d' % (n, k))
        L.append('RRCK_%s0 equ %d' % (n, cat_page(k)[0]))
        L.append('RRCK_%sN equ %d' % (n, len(cat_page(k))))
    for k, n in enumerate(OP_NAMES):
        L.append('RROP_%s equ %d' % (n, k))
    L += ['RRCE_KIND equ 0', 'RRCE_OP equ 1', 'RRCE_PRICE equ 2', 'RRCE_ARG equ 4',
          'RRCE_PRE equ 5', 'RRCE_FLAG equ 6', 'RRCE_BIT equ 7', 'RRCE_FIT equ 8', 'RRCE_SIZE equ 10',
          'RRPI_OP equ 0', 'RRPI_ARG equ 1', 'RRPI_BG equ 3', 'RRPI_SIZE equ 4',
          '%macro RRSHP_CATALOGUE 0', 'rrshp_cat:']
    for i, e in enumerate(CATALOGUE):
        bit = e['arg'] if e['kind'] == CK_SHIP else PERK_IDS.index(i) if e['kind'] == CK_PERK else 0
        fit = fit_mask(e['arg'], util_ok) if e['op'] == OP_UTIL else 0
        if e['op'] == OP_CREDITS:       # (RRCE_FIT: a credits entry's amount)
            fit = e['arg']
        L.append('    db %d, %d\n    dw %d\n    db %d, %d, %d, %d\n    dw %d  ; %s'
                 % (e['kind'], e['op'], e['price'], e['arg'] & 255, e['pre_i'], e['flag'], bit, fit, e['name']))
    L.append('rrshp_uterm:      ; by utility: db the hull and the flares a start fit adds')
    for u in range(U_N):
        t = UTILITIES[u]['terms'] if u else {}
        L.append('    db %d, %d' % (t.get('hull', 0), t.get('flares', 0)))
    L.append('rrshp_cutil: db %s   ; the classes\' stock utilities, two each'
             % ', '.join('%d' % v for c in CLASSES for v in c['util']))
    L.append('rrshp_pil:')
    for p in PILOTS:
        L.append('    db %d\n    dw %d\n    db %d  ; %s' % (p['op'], p['arg'], 0xFF if p['bg'] is None else p['bg'],
                                                        p['name']))
    L.append('%endmacro')
    assert all(h < 256 for u in UTILITIES if u for h in (u['terms'].get('hull', 0),))
    assert CLASS_N * 2 <= 16, 'a fit mask is a word: class x 2 + k'
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, 'rrshipf.inc')
    txt = '\n'.join(L) + '\n'
    if not os.path.exists(out) or open(out).read() != txt:
        with open(out, 'w') as f:
            f.write(txt)
    emit_arms(outdir)
    emit_load(outdir)
    emit_dtab(outdir)


def fit_mask(i, ok):
    """A row's fit mask: bit class x 2 + k set where ok(class, k, i)."""
    return sum(1 << (k * 2 + n) for k in range(CLASS_N) for n in (0, 1) if i and ok(k, n, i))


# (the size pass, 2026-12) a row's LABEL and NAME are its ITEM's: the byte
# `item` is the stn_items row that carries them (a weapon's own, an AUTO
# weapon's its utility's) - 13 bytes a row once, not twice; and only the
# fields STN reads (a mass and a value are the item's too; a utility's
# tick, size and weapon FLT's own tables')
ARMS_W = [('kind', 'B'), ('form', 'B'), ('size', 'B'), ('flags', 'B'), ('tier', 'B'),
          ('racks', 'B'), ('rnd', 'B'), ('item', 'B')]
ARMS_W_FMT = '<' + ''.join(f for _, f in ARMS_W)
ARMS_U = [('mode', 'B'), ('flags', 'B'), ('tier', 'B'), ('item', 'B')]
ARMS_U_FMT = '<' + ''.join(f for _, f in ARMS_U)


def arms_item(kind, i):
    """The stn_items row whose name and label a WEAPONS (kind ITF_WEAPON)
    or UTILITIES (ITF_UTIL) row shows: its own item, else (an AUTO weapon,
    which no shop sells) the utility that fires it - held to the row's
    own name and label."""
    r = (WEAPONS if kind == ITF_WEAPON else UTILITIES)[i]
    js = [j for j in range(1, ITEM_N) if ITEMS[j]['flags'] & kind and ITEMS[j].get('part') == i]
    if not js and kind == ITF_WEAPON:
        js = [arms_item(ITF_UTIL, k) for k, u in enumerate(UTILITIES) if u and u['weapon'] == i]
    j = js[0]
    assert ITEMS[j]['name'] == r['name'] and ITEMS[j]['label'] == r['label'], (r['name'], j)
    return j


def arms_bytes():
    """The ARMS tables as the guest holds them (rrarms.inc; REGULUS-SPEC
    12.7.7): -> (records, weapon rows, utility rows, class fits) - the
    engine record of every weapon (rrsim's WEAPON22 bytes), its row, a
    utility's row, a class's stock fit (gun id, its two upgrades, rack; the
    alt's; the two utilities; the mount sizes; the slots | large << 7)."""
    rec = bytearray()
    for i in range(W_N):
        r = S.Rec(S.WEAPON22)
        if i:
            S.set_stat(r, WEAPONS[i]['rec'])
        S._pack_into(rec, r, S.WEAPON22)
    wr = bytearray()
    for i in range(W_N):
        r = WEAPONS[i]
        wr += (bytes(struct.calcsize(ARMS_W_FMT)) if r is None else struct.pack(
            ARMS_W_FMT, r['rec']['kind'], r['form'], r['size'], r['flags'], r['tier'], r['racks'],
            r['rnd'], arms_item(ITF_WEAPON, i)))
    ur = bytearray()
    for i in range(U_N):
        u = UTILITIES[i]
        ur += (bytes(struct.calcsize(ARMS_U_FMT)) if u is None else struct.pack(
            ARMS_U_FMT, u['mode'], u['flags'], u['tier'], arms_item(ITF_UTIL, i)))
    cf = bytearray()
    for c in CLASSES:
        for f in c['fit']:
            cf += bytes([0, 0, 0, 0]) if f is None else bytes([f[0], f[1][0], f[1][1], f[2] or 0])
        cf += bytes(c['util']) + bytes(c['mounts']) + bytes([c['uslots'] | c['large'] << 7])
    return bytes(rec), bytes(wr), bytes(ur), bytes(cf)


def _kdrop_nib(e, t):
    """rl_kdrop's byte: row e's tier t, mount 0's weapon low, mount 1's high"""
    f = enemy_fit(e, t)
    assert 0 <= f[0][0] < 16 and 0 <= f[1][0] < 16
    return f[0][0] | f[1][0] << 4


def emit_load(outdir):
    """rrloadt.inc (RR_ABI 73, never committed): THE PODS' tables for SCR
    (apps/regulus/rrpod.inc, REGULUS-SPEC 19.10): an item's mass, stack and
    label by id, a class's hold mask, a kill pod's items (kill_cargo) and
    the ids an ARMOURY instance's bare item is found by."""
    L = ['; rrloadt.inc - generated by tools/rrship.py emit-fence (REGULUS-SPEC 19.10). DO NOT EDIT.',
         'RL_NITEM equ %d' % ITEM_N, 'RL_IARM equ %d' % I_ARMOURY, 'RL_ARMN equ %d' % ARMOURY_N,
         'RL_IMSN0 equ %d' % I_MSN0, 'RL_MSNN equ %d' % MSN_SLOTS, 'RL_ICRATE equ %d' % I_CRATE,
         'RL_ARMPART equ %d' % ARM_PART, 'RL_NW equ %d' % W_N, 'RL_NPART equ %d' % PART_N,
         'RL_NCLASS equ %d' % CLASS_N, 'RL_LOOTKILL equ %d' % LOOT_KILL,
         'RL_IW0 equ %d' % STN_IW0,
         'RL_IP0 equ %d' % (part_item(1) - 1),
         'RL_BRK0 equ %d' % BREACH_AT[0], 'RL_BRK1 equ %d' % BREACH_AT[1],
         'rl_imass: db %s' % ', '.join(str(0 if it is None else it['mass']) for it in ITEMS),
         'rl_istack: db %s' % ', '.join(str(0 if it is None else it['stack']) for it in ITEMS),
         # (17.12.3) a pod scan's value of a unit, by the bare item
         'rl_ival: dw %s' % ', '.join(str(0 if it is None else it['value']) for it in ITEMS),
         'rl_kitem: db %s' % ', '.join(str(i) for i in KILL_ITEMS + CIVIL_KILL_ITEMS),
         'RL_LOOTCIV equ %d' % LOOT_CIVIL, 'RL_CIVMORE equ %d' % CIVIL_MORE,   # (22.15.8)
         # (19.10.3.2) a tier's drop chance and cargo mask: chance << 2 | mask
         'rl_kdch: db %s' % ', '.join(str(c << 2 | m) for c, m in zip(DROP_CH, KILL_MASK)),
         'RL_SCPTIER equ %d' % SCEPTRE_TIER,
         'RL_SCEPTRE equ %d' % W_SCEPTRE, 'RL_NMODEL equ %d' % (max(_MODEL_ROW) + 1),
         # (19.10.3.3, RR_SIMVER 85) the rares: tier, d, mask, the two weapons
         'RL_RARETIER equ %d' % RARE_TIER, 'RL_RARED equ %d' % RARE_D, 'RL_RAREM equ %d' % RARE_MASK,
         'RL_RARE0 equ %d' % RARE_DROP[0], 'RL_RARE1 equ %d' % RARE_DROP[1],
         'rl_kmodel: db %s' % ', '.join(str(_MODEL_ROW.get(m, 0xFF))   # (A5: a hull's
                                       for m in range(max(_MODEL_ROW) + 1)),   # row)
         # (size pass) a row's tier its two mounts' weapons as nibbles: mount
         # 0 low, mount 1 high (rrpod.inc's nv_kcargo) - 8 bytes a row, not 16
         'rl_kdrop: db %s' % ', '.join(str(_kdrop_nib(e, t)) for e in range(len(S.SHIP_NAMES))
                                       for t in range(8)),
         # (19.10.3.1) a row's utility: db the tier it is fitted from (0FFh
         # none), db its item - a kill's third candidate
         'rl_kutil: db %s' % ', '.join(
             '%d, %d' % ((ENEMY_UTIL[e][0], util_item(enemy_util_id(e, 7))) if e in ENEMY_UTIL
                         else (0xFF, 0)) for e in range(len(S.SHIP_NAMES))),
         'rl_cmask: dd %s' % ', '.join('0x%08X' % c['mask'] for c in CLASSES),
         # (19.4.1) PANNIER's cells by class, and its id: nv_pmask's
         'rl_cpmask: dd %s' % ', '.join('0x%08X' % m for m in PANNIER_PMASK),
         'RL_PANNIER equ %d' % U_PANNIER,
         # (RR_SIMVER 39, 12.10.9) SALVAGE: a class's bonus and stock utilities,
         # GLEANER's id and bonus, a load's rule, the SCRAP item
         'rl_csalv: db %s' % ', '.join(str(c['salvage']) for c in CLASSES),
         'rl_cutil: db %s' % ', '.join('%d, %d' % tuple(c['util']) for c in CLASSES),
         'RL_GLEANER equ %d' % U_GLEANER, 'RL_GLNB equ %d' % UTILITIES[U_GLEANER]['terms']['salvage'],
         'RL_UEMPTY equ %d' % U_EMPTY, 'RL_SALVSH equ %d' % SALV_SH, 'RL_SALVB0 equ %d' % SALV_BIT0,
         'RL_ISCRAP equ %d' % I_SCRAP,
         # (RR_ABI 96, 12.10.10) WRECKS AND BELTS: a take's base, ROCK, the
         # link's byte and a wreck's pod in the key's high byte
         'RL_WKWRECK equ %d' % WORK_BASE[N_K_WRECK], 'RL_WKBELT equ %d' % WORK_BASE[N_K_BELT],
         'RL_IROCK equ %d' % I_ROCK, 'RL_SLOCAL equ %d' % S.SALV_LOCAL, 'RL_WPOD equ %d' % S.WORK_POD,
         'RL_WPODM equ %d' % (WORK_POD_MASK << (WORK_POD_SH - 8)),
         # (RR_ABI 168, 27.12) SKIMMING: the link's WORK_SKIM bit (SCR's nv_kskim)
         'RL_WSKIM equ %d' % S.WORK_SKIM,
         'rl_ilab: db %s' % ', '.join(', '.join(str(c) for c in ('   ' if it is None else it['label']).encode())
                                     for it in ITEMS)]
    assert all(weapon_item(w) == STN_IW0 + w for w in range(1, W_N) if WEAPONS[w]['form'] != WT_AUTO)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'rrloadt.inc'), 'w') as f:
        f.write('\n'.join(L) + '\n')


def dtab_bytes():
    """THE DERIVATION's tables (rrdtab.inc, RR_ABI 72; rrderive.inc reads
    them): -> (classes: db mass, dmg_bonus; parts: db slot, plant, armour,
    shield, drive; an item's mass by id; a weapon's mass by id - an ARMOURY
    instance's, 0 an AUTO's; a part's mass by id; a weapon's upgrade stats,
    dw a bit a stat)."""
    cl = bytes(b for c in CLASSES for b in (c['mass'], c['dmg_bonus']))
    pt = bytearray()
    for p in PARTS:
        p = p or {}
        pt += bytes([p.get('slot', 0), p.get('plant', 0), p.get('armour', 0), p.get('shield_max', 0),
                     p.get('drive', 0)])
    im = bytes((it or {}).get('mass', 0) for it in ITEMS)
    wm = bytes(r['mass'] if r and r['form'] != WT_AUTO else 0 for r in WEAPONS)
    pm = bytes((p or {}).get('mass', 0) for p in PARTS)
    uf = b''.join(struct.pack('<H', sum(1 << st for st in range(1, 13) if up_fits(i, st)) if i else 0)
                  for i in range(W_N))
    return cl, bytes(pt), im, wm, pm, uf


def emit_dtab(outdir):
    """rrdtab.inc (RR_ABI 72, never committed): what rrderive.inc's
    rd_derive needs beside a stock stat block and the engine records - FLT
    and STN include it; t_regulus_ship holds its bytes to dtab_bytes."""
    cl, pt, im, wm, pm, uf = dtab_bytes()
    # (RR_SIMVER 75) STN's DRIVE pane shows a class's graded TURN with no
    # 255 clamp (rrstn.asm .dv; rd_derive keeps its own): every class's
    # grade-3 turn must be a byte
    assert all(up_den(c['turn_rate'], DRV_TURN_DEN, UP_GRADE_MAX, 0xFFFF) <= 255 for c in CLASSES), \
        'a class turns past 255 at TURN %d: STN\'s DRIVE pane needs its clamp back' % UP_GRADE_MAX
    # (12.7.5.3) rd_wup's and rd_derive's caps as coded: RATE and POWER to
    # RD_GMAX, FOCUS to RD_FOCUSCAP, every other weapon stat to 3; the
    # SHIELD's CAPACITY to RD_CAPS, the rest of the parts' to 3; the DRIVE's
    # two to RD_GMAX
    assert [UP_CAP[x] for x in range(1, 13)] == [UP_GRADE_MAX] * 2 + [
        UP_CAP[UP_FOCUS] if x == UP_FOCUS else 3 for x in range(3, 13)], 'rd_wup: the caps'
    assert UPS_CAP == {UPS_CAPACITY: UP_GRADE_MAX, UPS_REGULATOR: 3} and \
        UPP_CAP == {UPP_OUTPUT: 3, UPP_STORE: 3} and UPD_CAP == {UPD_TURN: UP_GRADE_MAX, UPD_SPEED: UP_GRADE_MAX}
    L = ['; rrdtab.inc - generated by tools/rrship.py emit-fence (REGULUS-SPEC 12.7.13). DO NOT EDIT.',
         'RD_NCLASS equ %d' % CLASS_N, 'RD_NPART equ %d' % PART_N, 'RD_NITEM equ %d' % ITEM_N,
         'RD_NW equ %d' % W_N, 'RD_WAUTO equ %d' % W_THISTLE, 'RD_ARMMAX equ %d' % S.ARMOUR_MAX,
         'RD_FMIN equ %d' % F_MIN, 'RD_LOADSH equ %d' % LOAD_SH, 'RD_TURNMIN equ %d' % TURN_MIN, 'RD_PSPJINK equ %d' % S.PSP_JINK, 'RD_DTURN equ %d' % DRV_TURN_DEN, 'RD_CAPSTEP equ %d' % UPS_CAP_STEP, 'RD_DSPEED equ %d' % DRV_SPEED_DEN, 'RD_DSTEP equ %d' % DRV_STEP, 'RD_DEN5 equ %d' % UP_DEN5, 'RD_STEP5 equ %d' % UP_STEP5, 'RD_GMAX equ %d' % UP_GRADE_MAX, 'RD_CAPS equ %d' % UPS_CAP[UPS_CAPACITY], 'RD_CAP3 equ 3',
         'RD_IARM equ %d' % I_ARMOURY, 'RD_ARMN equ %d' % ARMOURY_N, 'RD_IMSN0 equ %d' % I_MSN0, 'RD_MSNN equ %d' % MSN_SLOTS, 'RD_ICRATE equ %d' % I_CRATE, 'RD_ARMPART equ %d' % ARM_PART,
         'RD_FOCUS equ %d' % UP_FOCUS, 'RD_FOCUSCAP equ %d' % UP_CAP[UP_FOCUS]]
    assert [i for i in range(1, W_N) if WEAPONS[i]['form'] == WT_AUTO] == [W_THISTLE]
    L += ['RD_NU equ %d' % U_N, 'RD_UHAUBERK equ %d' % U_HAUBERK, 'RD_UQUIVER equ %d' % U_QUIVER,
          'RD_USQUIRE equ %d' % U_SQUIRE, 'RD_UREPRIEVE equ %d' % U_REPRIEVE,
          'RD_THULL equ %d' % UTILITIES[U_HAUBERK]['terms']['hull'],
          'RD_TFLARES equ %d' % UTILITIES[U_QUIVER]['terms']['flares'],
          'RD_TAREA equ %d' % UTILITIES[U_SQUIRE]['terms']['area']]
    ut = bytes(UTILITIES[u]['tick'] if u else 0 for u in range(U_N))
    cu = bytes(b for c in CLASSES for b in c['util'])
    # (size pass) RD_REPONLY - SHL's rd_reprieve - reads rd_cutil alone: the
    # rest fenced off
    L.append('rd_cutil: db %s' % ', '.join(str(x) for x in cu))
    L.append('%ifndef RD_REPONLY')
    for lab, b in (('rd_cls', cl), ('rd_part', pt), ('rd_imass', im), ('rd_wmass', wm), ('rd_pmass', pm),
                   ('rd_utick', ut)):
        L.append('%s: db %s' % (lab, ', '.join(str(x) for x in b)))
    # (RR_SIMVER 81, 12.7.5.1) each weapon's POWER STEP: rd_wup's minimum
    # step is g x this (WEAPONS' `pstep`)
    L.append('rd_pstep: db %s' % ', '.join(str(WEAPONS[i]['pstep'] if i else 1) for i in range(W_N)))
    L.append('%ifndef RD_UPFIT')
    L.append('%define RD_UPFIT rd_upfit')
    L.append('rd_upfit: dw %s' % ', '.join(str(struct.unpack_from('<H', uf, 2 * i)[0]) for i in range(W_N)))
    L.append('%endif')
    L.append('%endif')
    txt = '\n'.join(L) + '\n'
    out = os.path.join(outdir, 'rrdtab.inc')
    if not os.path.exists(out) or open(out).read() != txt:
        with open(out, 'w') as f:
            f.write(txt)


def emit_arms(outdir):
    """rrarms.inc (RR_ABI 53, never committed): THE ARMS for the guest, out
    of the one table - the ids, the enums, and the four tables arms_bytes
    makes. The PARTS and shop waves (A4) include it; t_regulus_ship holds
    its bytes to rrship's."""
    rec, wr, ur, cf = arms_bytes()
    L = ['; rrarms.inc - generated by tools/rrship.py emit-fence (REGULUS-SPEC 12.7.7). DO NOT EDIT.',
         'RRW_N equ %d' % W_N, 'RRU_N equ %d' % U_N, 'RRW_EMPTY equ %d' % W_EMPTY,
         'RRW_LOD equ %d' % W_LODESTONE,     # (RR_SIMVER 85: the pane's +1 A JUMP)
         'RRU_EMPTY equ %d' % U_EMPTY, 'RRW_RECSZ equ %d' % S._size(S.WEAPON22),
         'RRW_ROWSZ equ %d' % struct.calcsize(ARMS_W_FMT), 'RRU_ROWSZ equ %d' % struct.calcsize(ARMS_U_FMT),
         'RRC_FITSZ equ %d' % (len(cf) // CLASS_N), 'RRUP_VALUE equ %d' % UP_VALUE,
         'RRSWAP_PCT equ %d' % SWAP_PCT, 'RRSWAP_MIN equ %d' % SWAP_MIN,
         'RRI_ARMOURY equ %d' % I_ARMOURY, 'RRARM_N equ %d' % ARMOURY_N, 'RRARM_PART equ %d' % ARM_PART]
    for nm, v in sorted(globals().items()):
        if (nm.startswith(('W_', 'U_', 'UP_', 'UPS_', 'UPP_', 'FX_', 'WT_', 'WF_', 'UF_', 'UM_', 'UT_', 'SZ_'))
                and isinstance(v, int) and nm not in ('UP_GRADE_MAX', 'U_N', 'W_N', 'U_EMPTY', 'W_EMPTY', 'UP_VALUE')):
            L.append('RR%s equ %d' % (nm, v))
    L.append('RRUP_GRADE_MAX equ %d' % UP_GRADE_MAX)
    off = 0
    for nm, f in ARMS_W:
        L.append('RRWR_%s equ %d' % (nm.upper(), off))
        off += struct.calcsize('<' + f)
    off = 0
    for nm, f in ARMS_U:
        L.append('RRUR_%s equ %d' % (nm.upper(), off))
        off += struct.calcsize('<' + f)
    for lab, b in (('rrw_rec', rec), ('rrw_row', wr), ('rru_row', ur), ('rrc_fit', cf)):
        if lab == 'rrw_rec':            # (a module that reads no engine record
            L.append('%ifndef RRARMS_NOREC')    # leaves it out: STN, 19.18)
        L.append('%s:' % lab)
        for k in range(0, len(b), 16):
            L.append('    db %s' % ', '.join(str(x) for x in b[k:k + 16]))
        if lab == 'rrw_rec':
            L.append('%endif')
            L.append('%ifndef RRARMS_RECONLY')  # (FLT reads the records alone: rd_derive)
    L.append('%endif')
    eb, eu = etier_bytes()              # (A5, RR_SIMVER 36) FLT's spawn: the
    L.append('%ifdef RRARMS_ETIER')     # enemies' mounts and utility by tier
    for lab, b in (('rr_etier', eb), ('rr_eutil', eu)):
        L.append('%s:' % lab)
        for k in range(0, len(b), 15):
            L.append('    db %s' % ', '.join(str(x) for x in b[k:k + 15]))
    L.append('%endif')
    txt = '\n'.join(L) + '\n'
    out = os.path.join(outdir, 'rrarms.inc')
    if not os.path.exists(out) or open(out).read() != txt:
        with open(out, 'w') as f:
            f.write(txt)
    return len(rec) + len(wr) + len(ur) + len(cf)


def emit(outdir):
    L = ['; rrship.inc - generated by tools/rrship.py emit (REGULUS-SPEC 19). DO NOT EDIT.',
         'RRSHP_CLASSES equ %d' % CLASS_N, 'RRSHP_LATW equ %d' % LAT_W, 'RRSHP_LATH equ %d' % LAT_H,
         'RRSHP_CELLS equ %d' % CELLS, 'RRSHP_ITEMS equ %d' % ITEM_N, 'RRSHP_ITEMSZ equ %d' % ITEM_SIZE,
         'RRSHP_PARTS equ %d' % PART_N, 'RRSHP_LOADSH equ %d' % LOAD_SH, 'RRSHP_FMIN equ %d' % F_MIN,
         'RRSHP_TURNMIN equ %d' % TURN_MIN, 'RRSHP_BRK0 equ %d' % BREACH_AT[0],
         'RRSHP_BRK1 equ %d' % BREACH_AT[1], 'RRSHP_RHULL equ %d' % REPAIR_HULL_CR,
         'RRSHP_RCELL equ %d' % REPAIR_CELL_CR, 'RRSHP_SAVE equ %d' % SL_SIZE,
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
# TRADE (REGULUS-SPEC 28; WAVE C0, THE HOST MODEL - nothing here reaches the
# guest yet: no table below is emitted, and every function that the guest
# is held equal to today keeps its old answer unless a C0 argument asks for
# the new one). 28.3-28.5 the ROLES, prices and trade records; 28.11
# CONTRABAND (the goods and bans, law, the find, the back room's roll and
# its sale, the hidden cell); 28.12 SURFACE MARKETS (`settled`, the market).
# `tradecheck` is 28.8's, 28.11.13's and 28.12.8's host checks. EVERY
# NUMBER IS A STARTING VALUE, the balance pass's (27.1.9, 29.1).
# ---------------------------------------------------------------------------

F_MER, F_GOR, F_SCW, F_FED, F_ORG, F_KLA = 1, 2, 3, 4, 5, 6     # rrfac.F_*
N_K_PLANET, N_K_STATION = 2, 4  # rrnav K_PLANET, K_STATION (rrnav imports this module)
assert (F_MER, F_KLA) == (_RF.F_MER, _RF.F_KLA)

# 28.11.2: THE CONTRABAND GOODS - BOOTLEG (52) and the three APPENDED at
# 53-55 in C1 (ITEMS' rows: the ban mask is the row's `part`, asserted equal
# to `ban` below); who makes and wants each
CONTRA = {
    I_BOOTLEG: dict(name='BOOTLEG', label='BTL', mass=1, stack=5, value=140,
                    ban=(F_FED, F_MER, F_KLA), makes=(F_SCW, F_ORG), wants=(F_FED, F_KLA)),
    I_GIGGLEGAS: dict(name='GIGGLEGAS', label='GIG', mass=1, stack=5, value=220,
                      ban=(F_FED, F_MER, F_GOR), makes=(F_KLA, F_SCW), wants=(F_GOR,)),
    I_GUNPARTS: dict(name='GUN PARTS', label='GNP', mass=2, stack=5, value=300,
                     ban=(F_FED, F_MER, F_ORG), makes=(F_KLA, F_SCW), wants=(F_ORG,)),
    I_HOTGOODS: dict(name='HOT GOODS', label='HOT', mass=1, stack=5, value=260,
                     ban=(F_FED, F_MER, F_GOR, F_ORG), makes=(F_SCW,), wants=(F_ORG, F_MER)),
}
CONTRA_ITEMS = tuple(sorted(CONTRA))
TRADE_GOODS = MKT_GOODS          # the thirteen (28.11.2)
assert len(TRADE_GOODS) == 13 and len(set(TRADE_GOODS)) == 13    # (a nibble: 0..12)
TG_INDEX = {it: k for k, it in enumerate(TRADE_GOODS)}


def good_row(it):
    """A trade good's row (ITEMS')"""
    return ITEMS[it]


def good_value(it):
    return good_row(it)['value']


def ban_mask(it):
    """28.11.2: the good's BAN MASK - the item row's `part` byte under
    ITF_CONTRA - bit f for a faction f that bans it; 0 for every good not
    contraband"""
    x = ITEMS[it]
    return x.get('part', 0) if x and x['flags'] & ITF_CONTRA else 0


for _it, _c in CONTRA.items():
    assert ban_mask(_it) == sum(1 << f for f in _c['ban'])
    assert all(ITEMS[_it][k] == _c[k] for k in ('name', 'label', 'mass', 'stack', 'value'))
assert [i for i in range(1, ITEM_N) if ITEMS[i]['flags'] & ITF_CONTRA] == list(CONTRA_ITEMS)


def bans(f, it):
    return bool(ban_mask(it) >> f & 1)


def fac_bans(f):
    """the faction bans SOMETHING (SCALLYWAGS nothing)"""
    return any(bans(f, it) for it in CONTRA_ITEMS)


# 28.3: what a node's primary MAKES (its PRODUCES draw) and WANTS (its
# DEMANDS draw). MAKES is 28.3's proposal with 28.11.2's makers; WANTS is
# C0's proposal (28.3 names none): three each, never the faction's own
# MAKES, never contraband (no open DEMANDS, 28.11.3 rule 2)
FAC_MAKES = {
    F_MER: (I_MACHINES, I_CIRCUITS, I_FOOD),
    F_GOR: (I_ORE, I_ALLOYS, I_ICE),
    F_SCW: (I_BOOTLEG, I_LUXURIES, I_GIGGLEGAS, I_GUNPARTS, I_HOTGOODS),
    F_FED: (I_MUNITIONS, I_MEDICINE),
    F_ORG: (I_CIRCUITS, I_LUXURIES, I_BOOTLEG),
    F_KLA: (I_ALLOYS, I_MUNITIONS, I_GIGGLEGAS, I_GUNPARTS),
}
FAC_WANTS = {
    F_MER: (I_ORE, I_ICE, I_LUXURIES),
    F_GOR: (I_FOOD, I_MACHINES, I_CIRCUITS),
    F_SCW: (I_MUNITIONS, I_MEDICINE, I_FOOD),
    F_FED: (I_FOOD, I_ALLOYS, I_CIRCUITS),
    F_ORG: (I_MACHINES, I_ICE, I_MEDICINE),
    F_KLA: (I_FOOD, I_LUXURIES, I_MEDICINE),
}
for _f in FAC_MAKES:
    assert all(it in CONTRA or it in MKT_GOODS for it in FAC_MAKES[_f])
    assert not set(FAC_WANTS[_f]) & (set(FAC_MAKES[_f]) | set(CONTRA_ITEMS))
    assert all(_f in CONTRA[it]['makes'] for it in FAC_MAKES[_f] if it in CONTRA)
assert all(f in FAC_MAKES and it in FAC_MAKES[f] for it in CONTRA for f in CONTRA[it]['makes'])

# 28.6: a station's KIND by its model (run_mkind's two bits): 0 a plain
# STATION, 1 a WORKS (refinery), 2 a PORT (hub, spindle), 3 a FORT (bastion)
K_PLAIN, K_WORKS, K_PORT, K_FORT = range(4)
KIND_WORDS = ('STATION', 'WORKS', 'PORT', 'FORT')
MODEL_KIND = {_GM['station']: K_PLAIN, _GM['refinery']: K_WORKS, _GM['hub']: K_PORT,
              _GM['spindle']: K_PORT, _GM['bastion']: K_FORT}
# which kind takes a node's PRODUCES role for a good (19.18.16's made-at
# sets: ICE and ALLOYS the works, CIRCUITS the hubs, MUNITIONS the forts,
# BOOTLEG the spindles; C0 adds the rest); the DEMANDS role a PORT
KIND_MAKES = {K_WORKS: (I_ORE, I_ICE, I_ALLOYS, I_MACHINES),
              K_PORT: (I_CIRCUITS, I_LUXURIES, I_BOOTLEG, I_HOTGOODS),
              K_FORT: (I_MUNITIONS, I_MEDICINE, I_GUNPARTS)}

# 28.18 (the owner's decision of 2026-12-12): EACH PRODUCER MAKES ITS OWN
# GOOD. A market station ONE good of its KIND's list (KIND_MAKES; a plain
# STATION its own faction's FAC_MAKES), a SETTLED planet ONE of its CLASS's
# (PLANET_MAKES: a ROCK's camp digs, a WORLD's colony grows) - each the
# list's ((hi(mix(seed, 'MK')) x n) >> 8)-th in the goods' INDEX order, the
# producer's own seed (a station's record seed mix(sysseed, poi), a planet's
# mix(sysseed, poi)). Then made only where it may be sold openly
# (_made_ok: the station's faction - a planet's, the primary - not banning
# it, and no back room of the system buying it, 28.11.3)
MK_SALT = 0x4D4B        # 'MK'
PLANET_MAKES = {0: (I_ORE, I_ICE, I_ALLOYS),                    # ROCK: DUG HERE
                1: (I_FOOD, I_MEDICINE, I_LUXURIES, I_GIGGLEGAS)}   # WORLD: GROWN HERE
# run_mplan's bits (28.18.4): the goods a settled planet can make, a bit each
PLANET_GOODS = (I_ORE, I_ICE, I_ALLOYS, I_FOOD, I_MEDICINE, I_LUXURIES, I_GIGGLEGAS)
assert set(PLANET_GOODS) == set(PLANET_MAKES[0]) | set(PLANET_MAKES[1]) and len(PLANET_GOODS) <= 7


def mk_pick(goods, seed):
    """28.18: a producer's good - `goods` in their INDEX order (the guest's
    bit masks), the ((hi(mix(seed, 'MK')) x n) >> 8)-th; None for none"""
    import rrgal as G_
    L = sorted(set(goods), key=TRADE_GOODS.index)
    if not L:
        return None
    return L[((G_.mix(seed, MK_SALT) >> 8) * len(L)) >> 8]


def station_make(kind, fac, seed, br=0, have=0):
    """28.18.1: what a station of `kind` and faction `fac` makes, its record
    seed `seed`: its list (KIND_MAKES, a plain station's FAC_MAKES) less
    what `fac` bans and the goods `br` (bits by TG_INDEX) a back room of its
    system buys - so a market station always makes one good its list can
    sell openly, when there is one"""
    L = [it for it in (KIND_MAKES.get(kind) or FAC_MAKES.get(fac, ()))
         if not bans(fac, it) and not br >> TG_INDEX[it] & 1]
    return mk_pick([it for it in L if not have >> TG_INDEX[it] & 1] or L, seed)


def br_goods(sts):
    """(28.11.3 rule 3) the goods a back room of the stations buys, bits by
    TG_INDEX: a back room buys what its station's faction bans"""
    m = 0
    for s in sts:
        if s['back']:
            m |= sum(1 << TG_INDEX[it] for it in CONTRA_ITEMS if bans(s['faction'], it))
    return m


def planet_make(cls, pseed):
    """28.18.1: what a settled planet of class `cls` (0 ROCK, 1 WORLD) makes,
    its seed mix(sysseed, poi) (before the legality test)"""
    return mk_pick(PLANET_MAKES[cls], pseed)

# THE ROLES (28.1.2) and their prices (28.4): % of VALUE at the level
# (28.17, the owner's redesign of 2026-12-12) FIVE roles by distance from
# where a good is made: R_P MADE HERE (the producing station, a settlement),
# R_R MADE NEARBY (a station ORBITING a settled planet that sells it), R_T
# TRADED (everywhere else, a lane away included), R_D WANTED, R_N NEEDED (a
# wanted good no BACKWARD neighbour makes)
R_NONE, R_P, R_R, R_T, R_D, R_N = range(6)
ROLE_WORDS = ('BANNED', 'PRODUCES', 'RESELLS', 'TRADES', 'DEMANDS', 'NEEDS')
ROLE_PCT = {R_P: (70, 45), R_R: (85, 55), R_T: (100, 84), R_D: (None, 170), R_N: (None, 195)}   # (28.18.7: NEEDED 150 -> 155; 28.19, 2026-12-14: WANTED 125 -> 170, NEEDED 155 -> 195: VALUE x % in a word)
TRADE = dict(
    vary_g=3,               # +- % a trade good's price at one station
    stock_p=20, stock_px=7, # PRODUCES: 20 + 0..7 (the stock draw's low bits)
    stock_r=10, stock_t=4,  # RESELLS, TRADES (STOCK_T; 0 in a node that DEMANDS it)
    stock_c=0,              # (28.11.3) a legal TRADES station's contraband
    # (28.19, round 4 of the credits plan, 2026-12-14: a buyer takes 20 and
    # its bid falls 2 a unit, the need renewing ONE a lane - until then 10,
    # 5 and 2 - so a hold sells and a loop does not pay)
    cap_t=12, cap_d=20,     # units taken before NOT BUYING
    d_fall=2, d_floor=90,   # a DEMANDS bid: -2 a unit of NEED spent, to 90
    cap_n=20, n_fall=2, n_floor=110,    # (28.17.4, 28.18.7) a NEEDED bid: -2 a unit, to 110
    restock={R_P: 4, R_R: 2, R_T: 1}, renew=1,     # a lane
    node_p=2, node_d=3,     # a node PRODUCES / DEMANDS 1..this goods (28.19: DEMANDS 2 -> 3)
    tr_n=16,                # the trade records (run_trade, 4 bytes each)
    tr_drop_max=5,          # % of the records dropped unrecovered, at most
    target=((80, 250), (200, 600)),     # TRADE_TARGET CR a lane, early / late
    early=2, late=5,        # the bands: a tier <= early / >= late
)
ASK_P, BID_T, BID_D = ROLE_PCT[R_P][0], ROLE_PCT[R_T][1], ROLE_PCT[R_D][1]
BID_N = ROLE_PCT[R_N][1]
G_COLSH = 5             # (28.17.4) a node's galaxy COLUMN: the cache record's x >> 5 (rrgal.G_CELL 32)
TR_SALT = 0x5452        # 'TR': node_econ's stream, mix(gseed ^ 'TR', node)

# 28.11.4: LAW, a level a system - and what it changes (28.11.14)
LAW_WORDS = ('LAWLESS', 'LAX', 'POLICED', 'STRICT')
FAC_LAW = {F_MER: 2, F_GOR: 1, F_SCW: 0, F_FED: 3, F_ORG: 1, F_KLA: 1}
BACKROOM = dict(
    dock_odds=(0, 40, 96, 160),         # /256 a docking scan, by law
    scan_stand=12,                      # (28.11.16) /256 a point of standing below 0
    fine_pct=(None, 40, 60, 80),        # % of VALUE (a LAWLESS sting fines at LAX's)
    scan_rep=(0, -1, -1, -2),           # the scanner's standing (LAWLESS sting: LAX's)
    br_odds=(208, 160, 96, 48),         # /256 a banning station HAS a back room
    br_fac={F_ORG: 32, F_FED: -16},     # ...+ by its faction
    br_pay=150, br_fall=6, br_floor=100, br_want=20,
    br_cap=8,                           # (the owner's ruling, 2026-12-12) units of
                                        # NEED a back room takes before NOT BUYING:
                                        # a WANTED QUANTITY, renewing as a record
    br_sting=(16, 24, 40, 56), br_lot=6,
    sting_min=16, sting_max=96,
    br_flush=48, flush_pct=60,
    br_ev=(75, 175),                    # (REPORTED, not a rule since the owner's
                                        # ruling of 2026-12-12) % of VALUE a unit
    prh_value=900,
    smuggle=((150, 400), (300, 800)),   # SMUGGLE_TARGET CR a lane, early / late
)
BR_SALT = 0x4252        # 'BR'
REP_BAR_ = -8           # (24.10, rrmsn.REP_BAR) a faction's stations refuse
SCAN_FLOOR = REP_BAR_ + 2
RRFS_LOW = RRFS_SPARE   # (28.11.3) a STATION's record: its back room LIES LOW

# 28.12: SURFACE MARKETS
SURF = dict(settle_odds=(96, 192, 0),   # /256 by PLANET_CLASSES: ROCK, WORLD, GIANT never
            stock=8, stock_x=3, restock=2, cap=6, renew=1)   # (renew: TRADE's, 28.19)
ST_SALT = 0x5354        # 'ST'
SURF_KINDS = ('CAMP', 'COLONY')         # by class: a rock's, a world's
SURF_WORDS = {
    'COLONY': dict(head='%s LANDING FIELD', title='COLONY MARKET', made='GROWN HERE',
                   out='ALL GONE', leave='LIFT OFF', note='LANDED: %s', nobuy="THEY DON'T WANT IT"),
    'CAMP': dict(head='%s MINING CAMP', title='CAMP STORES', made='DUG HERE',
                 out='ALL GONE', leave='LIFT OFF', note='LANDED: %s', nobuy="THEY DON'T WANT IT"),
}

# A LANE'S JUMP FUEL (27, wave B): rrgal.cost_ab (27.3.1: a draw by depth)
# at FUEL['price_j'] a unit - C0's stand-in (`_lane_units`, `_JPRICE`)
# joined to wave B's real code in C1 (28.13 item 11). TRADE_TARGET and
# SMUGGLE_TARGET are written NET of it (28.8, 29.1)


def lane_fuel_cr(g, a, b):
    import rrgal as G_
    return G_.cost_ab(g, a, b) * FUEL['price_j']


def law_level(nd):
    """28.11.4: a node's LAW 0..3 off its record (the primary, the
    secondaries, the tier): FAC_LAW[primary] + 1 with THE FEDS a secondary,
    - 1 at tier <= 1"""
    v = FAC_LAW.get(nd['faction'], 0) + (1 if F_FED in nd['sec'] else 0) - (1 if nd['tier'] <= 1 else 0)
    return max(0, min(3, v))


def station_faction(nd, k, regulus=False):
    """The k-th station's faction (record order, k 0 the home planet's) off
    the NODE RECORD alone (21.5, rrgal.generate's draw: a non-home station
    j = k - 1 is the secondary sec[j]'s when mix(sseed, 5300h + j) &
    SEC_STATION) - 28.11.3's question, answered: it IS regenerable off the
    key, no KIND bits needed (tradecheck holds it against the generator)"""
    import rrgal as G_
    if regulus:             # (18.26.1) THE REGULUS SYSTEM is authored: its body's
        import rrnav as N_  # stations' factions, in record order
        return [p['faction'] for p in N_.REGULUS_BODY['pois'] if p['kind'] == N_K_STATION][k]
    if k == 0:
        return nd['faction']
    j = k - 1
    if j < len(nd['sec']) and G_.mix(nd['sseed'], 0x5300 + j) & G_.SEC_STATION:
        return nd['sec'][j]
    return nd['faction']


def back_room(gseed, node, k, fac, law, odds=None):
    """28.11.3: does station k (the market key's place) of `node`, faction
    `fac`, in a system of `law`, have a BACK ROOM - a pure function of the
    galaxy seed and the node"""
    import rrgal as G_
    if not fac_bans(fac):
        return False
    B = BACKROOM
    th = (odds or B['br_odds'])[law] + B['br_fac'].get(fac, 0)
    return G_.mix((gseed ^ BR_SALT) & 0xFFFF, node << 2 | k) >> 8 < th


def node_dd(gseed, node):
    """28.3's NODE draw, as 28.18 leaves it: six draws of mix(gseed ^ 'TR',
    node) - the first three (28.3's PRODUCES count and picks, retired by
    28.18: each producer makes its own good) taken and dropped, so the
    DEMANDS draws keep their places - -> (nd, d0, d1), DEMANDS' count (1..
    node_d) and two picks"""
    import rrgal as G_
    st = G_.Stream(G_.mix((gseed ^ TR_SALT) & 0xFFFF, node))
    st.range(TRADE['node_p'])
    st.draw(), st.draw()
    nd_ = 1 + st.range(TRADE['node_d'])
    d0, d1 = st.draw(), st.draw()
    return nd_, d0, d1


def _pick_from(cand, n, d0, d1):
    """n of `cand` (in index order): the d0-th, then (n > 1) the d1-th of
    the rest after it, cyclic, then (n > 2, 28.19 - a buyer's THIRD want,
    2026-12-14) the one after the second, cyclic, past the first - no draw
    of its own (SCR's tr_mpick)"""
    if not cand:
        return []
    L = len(cand)
    k = (d0 * L) >> 8
    out = [cand[k]]
    if n > 1 and L > 1:
        k2 = k + 1 + ((d1 * (L - 1)) >> 8)
        k2 = k2 - L if k2 >= L else k2
        out.append(cand[k2])
        if n > 2 and L > 2:
            k3 = k2 + 1 if k2 + 1 < L else 0
            if k3 == k:
                k3 = k3 + 1 if k3 + 1 < L else 0
            out.append(cand[k3])
    return out


def dd_at(n):
    """the least DEMANDS count draw d with 1 + (d x node_d >> 8) >= n (SCR's
    TR_DD2, TR_DD3)"""
    return next((d for d in range(256) if 1 + ((d * TRADE['node_d']) >> 8) >= n), 256)


def _tvar(seed, it, v=None):
    """a trade good's variation at a station: one LCG step of seed ^ it x
    40503 (item_price's), -vary_g..+vary_g"""
    v = TRADE['vary_g'] if v is None else v
    _, d = _lcg((seed ^ (it * 40503)) & 0xFFFF)
    return ((d * (2 * v + 1)) >> 8) - v


def gal_trade(gseed, red=()):
    """THE TRADE MODEL of a whole galaxy (28.3-28.5, 28.11.3, 28.12, 28.17,
    28.18): -> dict(g, nodes) - a node's dict holds its law, its stations
    (k, poi, faction, kind, market, level, seed, back room, `make` its raw
    good, `near` / `ppoi` / `pcls` the settled planet it orbits), `planets`
    (POI, class, raw good) every settled planet but the market term, its
    economy (produces, demands, needed), every (k, good)'s role, stock and
    cap, and its surface markets. `red` names rules to break (tradecheck's
    red arms): 'dstock' a DEMANDS node's TRADES stations stocked; 'legal'
    PRODUCES at a banning station; 'brexcl' no back room exclusion;
    'surfask' a surface ask of 50; 'surfbid' a surface bid of 125;
    'needback', 'nearany', 'mkown' (_econ, _roles)"""
    import rrgal as G_
    import rrnav as N_
    g = G_.galaxy(gseed)
    nodes = []
    for n, nd in enumerate(g['nodes']):
        sy = G_.generate(G_.node_context(g, n))
        law = law_level(nd)
        sts = []
        home = n == g['home']
        spois = [i for i, p in enumerate(sy['pois']) if p['kind'] == N_K_STATION][:3]
        for k, i in enumerate(spois):
            p = sy['pois'][i]
            st = station_rec(sy['seed'], i, sy.get('tier', 0), p['model'], p['faction'], home and not k,
                             name=p['name'])
            pp = p.get('parent')
            pa = sy['pois'][pp] if pp is not None and pp < len(sy['pois']) else None
            near = pa is not None and near_planet(pa['kind'], pa['ia'], pa['r'], sy['seed'], pp)
            assert not near or pp == i - 1      # (28.18.4: a station follows the planet it orbits)
            kind = MODEL_KIND.get(p['model'], K_PLAIN)
            market = not st['svc'] & SVC_MARKET
            sts.append(dict(k=k, poi=i, faction=p['faction'], fac_key=station_faction(nd, k, n == g['regulus']),
                            kind=kind, market=market,
                            level=st['level'], seed=st['seed'], name=p['name'],
                            back=back_room(gseed, n, k, p['faction'], law),
                            near=near, ppoi=pp if near else None,
                            pcls=planet_class(pa) if near else None))
        planets = [(i, planet_class(p), planet_make(planet_class(p), G_.mix(sy['seed'], i)))
                   for i, p in enumerate(sy['pois'])
                   if near_planet(p['kind'], p['ia'], p.get('r', 0), sy['seed'], i)]
        _makes(sts, planets)
        nodes.append(dict(node=n, nd=nd, sy=sy, law=law, stations=sts, planets=planets,
                          dd=node_dd(gseed, n), level=STN_NUM['level'][min(sy.get('tier', 0), TIER_MAX)]))
    for t in nodes:
        t['raw'] = raw_made(t)
    for t in nodes:
        _econ(t, [(nodes[j]['raw'], nodes[j]['nd']['x'] >> G_COLSH < t['nd']['x'] >> G_COLSH)
                  for j in t['nd']['nb']], red)
        t['surface'] = [surface_market(t, i, red) for i, p in enumerate(t['sy']['pois'])
                        if settled(t, i)]
    return dict(g=g, nodes=nodes, gseed=gseed)


def _makes(sts, planets):
    """each station's `make` (28.18.1): a market station's station_make, its
    system's back rooms' goods excluded, and - while its list has another -
    what the settled planets (`planets`' raw goods) and the stations before
    it already make"""
    br = br_goods(sts)
    have = sum(1 << TG_INDEX[g] for _, _, g in planets if g is not None)
    for s in sts:
        s['make'] = station_make(s['kind'], s['faction'], s['seed'], br, have) if s['market'] else None
        if s['make'] is not None:
            have |= 1 << TG_INDEX[s['make']]


def raw_made(t):
    """(28.18.4) the goods node t's producers would make before the
    legality test - its market stations' and its settled planets'
    (`planets`: POI, class, good) - NEEDED's backward test reads this of a
    neighbour (contraband, never WANTED, makes no difference there)"""
    out = {s['make'] for s in t['stations'] if s['make'] is not None}
    return out | {g for _, _, g in t['planets']}


def _legal_here(t, it, red=()):
    """a good the node can sell openly: a legal market station, and no back
    room there that buys it (28.11.3 rules 1, 3)"""
    mk = [s for s in t['stations'] if s['market']]
    if not mk:
        return False
    if it in CONTRA:
        if 'legal' not in red and not any(not bans(s['faction'], it) for s in mk):
            return False
        if 'brexcl' not in red and any(s['back'] and bans(s['faction'], it) for s in t['stations']):
            return False
    return True


def _made_ok(t, fac, it, red=()):
    """(28.18.1) a producer of faction `fac` (a station's own; a settled
    planet's the primary) MAKES good `it` here: `fac` does not ban it, and
    the node may sell it openly (_legal_here)"""
    return it is not None and ('legal' in red or not bans(fac, it)) and _legal_here(t, it, red)


def _econ(t, nbs, red=()):
    """28.3's node economy of node t, as 28.17 and 28.18 amend it: each
    market station's `mk` (its own good, made where it may be sold openly);
    `pmade` the goods its settled planets make (planets: (POI, class, raw
    good), the primary's legality); each station's `nearg` (the good of the
    settled planet it orbits, when made); PRODUCES (`produces`) all of them;
    `back` what its BACKWARD neighbours make (`nbs`: (the raw made set,
    backward) each - a neighbour in a lower galaxy column); DEMANDS (its
    primary's WANTS less PRODUCES, drawn); NEEDED the DEMANDS no backward
    neighbour makes; then the roles, stocks and caps (_roles). Red arm:
    'needback' NEEDED without the backward test"""
    import rrgal as G_
    prim = t['nd']['faction']
    mkt = any(s['market'] for s in t['stations'])
    for s in t['stations']:
        s['mk'] = s['make'] if s['market'] and _made_ok(t, s['faction'], s['make'], red) else None
    t['pmade'] = sorted({g for _, _, g in t['planets'] if mkt and _made_ok(t, prim, g, red)},
                        key=TRADE_GOODS.index)
    for s in t['stations']:
        g = planet_make(s['pcls'], G_.mix(t['sy']['seed'], s['ppoi'])) if s['near'] else None
        s['nearg'] = g if g in t['pmade'] else None
    t['produces'] = sorted({s['mk'] for s in t['stations'] if s['mk'] is not None} | set(t['pmade']),
                           key=TRADE_GOODS.index)
    back = set()
    for raw, bk in nbs:
        if bk:
            back |= set(raw)
    t['back'] = sorted(back, key=TRADE_GOODS.index)
    nd_, d0, d1 = t['dd']
    nb_ = [it for it in t['back'] if it not in t['produces'] and it not in CONTRA]
    wants = nb_ or [it for it in TRADE_GOODS if it in FAC_WANTS.get(prim, ()) and it not in t['produces']]
    t['demands'] = _pick_from(wants, nd_, d0, d1) if mkt else []
    t['needed'] = [it for it in t['demands'] if 'needback' in red or it not in back]
    _roles(t, red)
    return t


def cache_node(run, n):
    """the galaxy cache's node n (rrsite.node_of's fields, as gal_trade's
    node records name them): faction, sec, tier, nb, x"""
    import rrgal as G_
    o = G_.run_at('run_nodes') + 8 * n
    b2, b3 = run[o + 2], run[o + 3]
    sec = [x for x in ((b3 >> 3) & 7, (b2 >> 4) & 7) if x]
    return dict(faction=b3 & 7, sec=sec, tier=b2 & 7, nb=[x for x in run[o + 4:o + 8] if x != 0xFF],
                x=run[o])


def stamp_stations(run, node, key=None):
    """(28.7, 28.18.4) node's stations off what the guest holds - its MARKET
    KEY (`key`, else the run's run_mkey) and the stamps beside it (run_mkind,
    run_mnear), the galaxy cache: station k the key's nibble k (the first 0
    ends them), its faction station_faction's off the cache record (sseed =
    mix(gseed, node)), its kind run_mkind's, its seed, market and level
    station_rec's (the home's first, a YARD's key bit), `near` run_mnear's
    bit k, the planet it orbits its POI - 1, a WORLD when bit 3 + k. -> (the
    stations, nd with sseed, law) or None (no valid key). (tr_kdec)"""
    import rrgal as G_
    gseed = struct.unpack_from('<H', run, 4)[0]
    if key is None:
        key = struct.unpack_from('<H', run, G_.run_at('run_mkey') + 2 * node)[0]
    if not key & MK_VALID:
        return None
    nd = dict(cache_node(run, node), sseed=G_.mix(gseed, node))
    law = law_level(nd)
    tier = min(nd['tier'], TIER_MAX)
    home = node == run[23]
    mk = run[G_.run_at('run_mkind') + node]
    mn = run[G_.run_at('run_mnear') + node]
    sts = []
    for k in range(3):
        p = (key >> (4 * k)) & 15
        if not p:
            break
        st = station_rec(nd['sseed'], p, tier, home=home and not k, draws=True,
                         name='YARDS' if key & (0x1000 << k) else 'STATION')
        fac = station_faction(nd, k)
        kind = (mk >> (2 * k)) & 3
        market = not st['svc'] & SVC_MARKET
        near = bool(mn >> k & 1)
        sts.append(dict(k=k, poi=p, faction=fac, kind=kind, market=market, level=st['level'],
                        seed=st['seed'], name=st['name'], back=back_room(gseed, node, k, fac, law),
                        near=near, ppoi=p - 1 if near else None, pcls=(mn >> (3 + k) & 1) if near else None))
    _makes(sts, stamp_planets(run, node))
    return sts, nd, law


def stamp_planets(run, node):
    """(28.18.4) run_mplan's byte -> the goods node's settled planets make
    (raw), as `planets` entries (no POI, no class: None)"""
    import rrgal as G_
    b = run[G_.run_at('run_mplan') + node]
    return [(None, None, g) for j, g in enumerate(PLANET_GOODS) if b >> j & 1]


def stamp_raw(run, node):
    """(28.18.4) a neighbour's raw made goods off its stamps; nothing when
    it is not stamped (no valid key: NAV owes it - 28.18.5)"""
    k = stamp_stations(run, node)
    if k is None:
        return set()
    return raw_made(dict(stations=k[0], planets=stamp_planets(run, node)))


def back_pend(run, node):
    """(28.18.5; NAV's fa_back) node's BACKWARD neighbours (a lower galaxy
    column) not yet stamped (no valid market key): the nodes NAV owes a
    generation so NEEDED's test can read what they make - the arrival marks
    them IN_PEND for HERE, in_resolve for a node it resolves that the run
    was told of (IN_STATS or IN_PRICES)"""
    import rrgal as G_
    nd = cache_node(run, node)
    ka = G_.run_at('run_mkey')
    return [j for j in nd['nb'] if not struct.unpack_from('<H', run, ka + 2 * j)[0] & MK_VALID
            and cache_node(run, j)['x'] >> G_COLSH < nd['x'] >> G_COLSH]


def cache_nbs(run, nd):
    """(28.17, 28.18) the neighbours of cache node `nd` as _econ reads them:
    (the raw made set off its stamps, backward - a lower galaxy column)"""
    return [(stamp_raw(run, j), cache_node(run, j)['x'] >> G_COLSH < nd['x'] >> G_COLSH) for j in nd['nb']]


def near_planet(kind, ia, r, seed, i):
    """(28.17.2, 28.12.2) POI i a PLANET a station beside it is NEARBY: IA_LAND,
    under SETTLE_ODDS by its class - settled() without the market term (the
    station's own market is tested with its role)"""
    import rrgal as G_
    import rrnav as N_
    if kind != N_.K_PLANET or ia != N_.IA_LAND:
        return False
    return G_.mix(seed, i ^ ST_SALT) >> 8 < SURF['settle_odds'][planet_class(dict(r=r))]


def _sys_near(sysb, i):
    """near_planet() of station POI i's PARENT in the system record -> its
    class (0 ROCK, 1 WORLD), or None"""
    npoi = sysb[3]
    pp = sysb[16 + 16 * i + 13]
    if pp >= npoi:
        return None
    q = 16 + 16 * pp
    r = struct.unpack_from('<H', sysb, q + 6)[0]
    if near_planet(sysb[q + 5], sysb[q + 12], r, struct.unpack_from('<H', sysb, 10)[0], pp):
        return planet_class(dict(r=r))
    return None


def market_near(sysb):
    """(28.17.5, 28.18.4) run_mnear's byte fa_stamp writes beside the key:
    bit k the record's k-th station (the market key's order) ORBITS a
    settled planet, bit 3 + k that planet is a WORLD"""
    import rrnav as N_
    out, k = 0, 0
    for p in range(sysb[3]):
        if sysb[16 + 16 * p + 5] != N_.K_STATION or k == 3:
            continue
        c = _sys_near(sysb, p)
        if c is not None:
            out |= 1 << k | c << (3 + k)
        k += 1
    return out


def market_plan(sysb):
    """(28.18.4) run_mplan's byte fa_stamp writes beside the key: bit j
    (PLANET_GOODS' j-th) a settled planet of the record - near_planet, the
    market term the engine's - makes that good (raw)"""
    import rrgal as G_
    seed = struct.unpack_from('<H', sysb, 10)[0]
    out = 0
    for i in range(sysb[3]):
        q = 16 + 16 * i
        r = struct.unpack_from('<H', sysb, q + 6)[0]
        if near_planet(sysb[q + 5], sysb[q + 12], r, seed, i):
            out |= 1 << PLANET_GOODS.index(planet_make(planet_class(dict(r=r)), G_.mix(seed, i)))
    return out


def sys_stations(sysb, node, home, gseed=None, law=0, planets=()):
    """the system record's first three stations as the trade model reads
    them (gal_trade's: k, poi, faction, kind, market, level, seed, name,
    back, make; `near`, `ppoi`, `pcls` off the record)"""
    import rrnav as N_
    npoi, nzone, nenc = sysb[3], sysb[4], sysb[5]
    seed = struct.unpack_from('<H', sysb, 10)[0]
    tier = sysb[13]
    out = []
    spois = [i for i in range(npoi) if sysb[16 + 16 * i + 5] == N_.K_STATION][:3]
    for k, i in enumerate(spois):
        q = 16 + 16 * i
        nb = 16 + 16 * npoi + 8 * nzone + 16 * nenc + 8 * i
        name = sysb[nb:nb + 8].split(b'\0')[0].decode('latin-1')
        model, fac = sysb[q + 8], sysb[q + 10]
        st = station_rec(seed, i, tier, model, fac, node == home and not k, name=name)
        kind = MODEL_KIND.get(model, K_PLAIN)
        market = not st['svc'] & SVC_MARKET
        c = _sys_near(sysb, i)
        out.append(dict(k=k, poi=i, faction=fac, kind=kind,
                        market=market, level=st['level'], seed=st['seed'], name=name,
                        back=back_room(gseed, node, k, fac, law) if gseed is not None else False,
                        near=c is not None, ppoi=i - 1 if c is not None else None, pcls=c))
    _makes(out, planets)
    return out


def here_trade(run, sysb, red=()):
    """(C1) THE TRADE MODEL of HERE alone, from what the guest holds - the
    RUN block (the galaxy seed, HERE, home, the galaxy cache, the stamps)
    and the system record (RRST_SYS) - which SCR's engine equals; gal_trade's
    node, but with no other system generated: the stations off the record,
    beside a settlement off HERE's run_mnear, its planets off run_mplan and
    the backward neighbours off their stamps (28.18.4). No surface markets
    (28.12: STN's surface record's own)"""
    import rrgal as G_
    gseed = struct.unpack_from('<H', run, 4)[0]
    node, home = run[6], run[23]
    nd = cache_node(run, node)
    law = law_level(nd)
    sts = sys_stations(sysb, node, home, gseed, law, stamp_planets(run, node))
    mn = run[G_.run_at('run_mnear') + node]
    for s in sts:
        k = s['k']
        s['near'] = bool(mn >> k & 1)
        s['ppoi'] = s['poi'] - 1 if s['near'] else None
        s['pcls'] = (mn >> (3 + k) & 1) if s['near'] else None
    t = dict(node=node, nd=nd, law=law, gseed=gseed, stations=sts, planets=stamp_planets(run, node),
             sy=dict(seed=struct.unpack_from('<H', sysb, 10)[0]),
             level=STN_NUM['level'][min(sysb[13], TIER_MAX)], dd=node_dd(gseed, node))
    return _econ(t, cache_nbs(run, nd), red)


def _roles(t, red=()):
    """28.3's station level, as 28.17 and 28.18 amend it: every (k, good) ->
    role, stock, cap. MADE HERE at every station that makes the good (its
    `mk`; red 'mkown': at one station, the first legal, as 28.3's single
    producer); the DEMANDS (WANTED, or NEEDED) at one station (a PORT, else
    hashed); MADE NEARBY at every other legal station ORBITING a settled
    planet that makes the good (`nearg`; red 'nearany': a good any planet of
    the node makes, at every other legal station); TRADED the rest"""
    import rrgal as G_
    T = TRADE
    t['role'], t['stock'], t['cap'] = {}, {}, {}
    mk = [s for s in t['stations'] if s['market']]
    for it in TRADE_GOODS:
        legal = [s for s in mk if not bans(s['faction'], it) or 'legal' in red]
        for s in mk:
            t['role'][(s['k'], it)] = R_T if s in legal else R_NONE
        if 'mkown' in red:
            if it in t['produces'] and legal:
                t['role'][(legal[0]['k'], it)] = R_P
        else:
            for s in legal:
                if s['mk'] == it:
                    t['role'][(s['k'], it)] = R_P
        if it in t['demands'] and legal:
            hold = next((s for s in legal if s['kind'] == K_PORT), None)
            if hold is None:
                hold = legal[G_.mix(t['sy']['seed'], it) % len(legal)]
            t['role'][(hold['k'], it)] = R_N if it in t['needed'] else R_D
        for s in legal:
            if t['role'][(s['k'], it)] == R_T and (s['nearg'] == it or 'nearany' in red and it in t['pmade']):
                t['role'][(s['k'], it)] = R_R
        for s in mk:
            r = t['role'][(s['k'], it)]
            if r == R_P:
                stock = T['stock_p'] + (G_.mix(s['seed'], it) & T['stock_px'])
            elif r == R_R:
                stock = T['stock_r']
            elif r == R_T:
                stock = T['stock_c'] if it in CONTRA else \
                    0 if it in t['demands'] and 'dstock' not in red else T['stock_t']
            else:
                stock = 0
            t['stock'][(s['k'], it)] = stock
            t['cap'][(s['k'], it)] = T['cap_t'] if r == R_T else T['cap_d'] if r == R_D else \
                T['cap_n'] if r == R_N else None


def good_role(t, k, it):
    """28.3: the role of good `it` at station k of node t (gal_trade's)"""
    return t['role'].get((k, it), R_NONE)


def role_pct(role, side, need=0):
    """28.4: a role's ask (side 0) or bid (side 1), % of VALUE; a DEMANDS
    bid falling d_fall a unit of NEED spent, to d_floor; a NEEDED bid
    n_fall to n_floor (28.17.4). None: no price"""
    if role == R_NONE:
        return None
    p = ROLE_PCT[role][side]
    if p is None:
        return None
    if role == R_D and side == 1:
        p = max(TRADE['d_floor'], p - TRADE['d_fall'] * max(0, need))
    if role == R_N and side == 1:
        p = max(TRADE['n_floor'], p - TRADE['n_fall'] * max(0, need))
    return p


def hag_pct(p, side, hag=False):
    """(15.10.3) HAGGLER: a docked market's ask % x HAG_ASK / 100, its bid %
    x HAG_BID / 100, rounded down (SCR's tr_hag: the docked market's alone -
    not the market KEY's list prices, 28.7)"""
    return p * (HAG_BID if side else HAG_ASK) // 100 if hag and p is not None else p


assert max(good_value(i) for i in TRADE_GOODS) * hag_pct(max(v for r in ROLE_PCT.values() for v in r if v),
                                                     1, True) < 0x10000, 'tr_price: VALUE x % in a word'


def role_price(s, it, role, side, need=0, pct=None, hag=False):
    """28.4: the station s's price for good `it` in `role`: VALUE x pct x
    (the level + vary_g's draw) / 10,000, at least 1. None: no price.
    `hag`: the run has HAGGLER (hag_pct)"""
    p = hag_pct(role_pct(role, side, need) if pct is None else pct, side, hag)
    if p is None:
        return None
    return max(1, good_value(it) * p * (s['level'] + _tvar(s['seed'], it)) // 10000)


def key_trade(run, node, key=None):
    """(28.7, C2; SCR's tr_key) a KEYED node's economy from what the guest
    holds: its MARKET KEY and the stamps beside it (stamp_stations, its
    planets' run_mplan), the galaxy cache, the backward neighbours' stamps -
    no system generated. -> here_trade's t, or None (no valid key).
    (REGULUS's authored stations read the primary's draw: 18.26.1's body is
    not in the cache.)"""
    gseed = struct.unpack_from('<H', run, 4)[0]
    k = stamp_stations(run, node, key)
    if k is None:
        return None
    sts, nd, law = k
    tier = min(nd['tier'], TIER_MAX)
    t = dict(node=node, nd=nd, law=law, gseed=gseed, stations=sts, sy=dict(seed=nd['sseed']),
             planets=stamp_planets(run, node), level=STN_NUM['level'][tier], dd=node_dd(gseed, node))
    return _econ(t, cache_nbs(run, nd))


def role_prices(t):
    """28.7's `role_prices`: the node's BASE prices by role (no record) ->
    {good: (lowest ask among stocked sellers or None, highest bid or None)}"""
    out = {}
    for s in t['stations']:
        if not s['market']:
            continue
        for it in TRADE_GOODS:
            r = good_role(t, s['k'], it)
            a, b = out.get(it, (None, None))
            if r and t['stock'][(s['k'], it)]:
                pr = role_price(s, it, r, 0)
                if pr is not None:
                    a = pr if a is None else min(a, pr)
            bp = role_price(s, it, r, 1)
            if bp is not None:
                b = bp if b is None else max(b, bp)
            out[it] = (a, b)
    return out


def rule3_bound(it, level):
    """28.4's rule 3 at a level: (BID_T - ASK_P) x level / 100 + 2 vary_g
    points of VALUE (14 + 6 at level 100), in CR, + 1 for the rounding"""
    return good_value(it) * ((BID_T - ASK_P) * level + 2 * TRADE['vary_g'] * 100) // 10000 + 1


def rule3_gap(t, it):
    """the greatest BID - ASK in node t for good `it` over every seller
    with stock (a station, a surface market) and every buyer -> CR, or None"""
    asks, bids = [], []
    for s in t['stations']:
        if not s['market']:
            continue
        r = good_role(t, s['k'], it)
        if r and t['stock'][(s['k'], it)]:
            a = role_price(s, it, r, 0)
            if a is not None:
                asks.append(a)
        b = role_price(s, it, r, 1)
        if b is not None:
            bids.append(b)
    for m in t['surface']:
        if it in m['sells']:
            asks.append(m['ask'][it])
        if it == m['wants']:
            bids.append(m['bid'])
    if not asks or not bids:
        return None
    return max(bids) - min(asks)


# THE TRADE RECORDS (28.5): run_trade, TR_N x 4 bytes
TRF_LIVE = 0x80


def trade_new():
    return bytes(4 * TRADE['tr_n'])


def _tr_at(tbl, node, poi, gi):
    for k in range(len(tbl) // 4):
        if tbl[4 * k] & TRF_LIVE and tbl[4 * k] & 0x1F == node and tbl[4 * k + 1] == (poi << 4 | gi):
            return k
    return None


def tr_recover(net, stamp, jumps, buy, sell):
    """a record's EFFECTIVE count: net moved towards 0 by `sell` a lane (net
    > 0: the NEED spent renews) or `buy` a lane (net < 0: the stock
    restocks) since its stamp (the run_jumps low byte)"""
    d = (jumps - stamp) & 0xFF
    if net > 0:
        return max(0, net - sell * d)
    if net < 0:
        return min(0, net + buy * d)
    return 0


def trade_get(tbl, node, poi, it, jumps, buy=0, sell=None):
    """28.5: the (station or surface market, good)'s effective `net` now:
    > 0 units sold to it (its NEED spent), < 0 bought from it (its stock
    spent); 0 with no record. `buy` its restock rate, `sell` its renew"""
    k = _tr_at(tbl, node, poi, TG_INDEX[it])
    if k is None:
        return 0
    net = struct.unpack_from('<b', tbl, 4 * k + 2)[0]
    return tr_recover(net, tbl[4 * k + 3], jumps, buy, TRADE['renew'] if sell is None else sell)


def trade_put(tbl, node, poi, it, net, jumps):
    """28.5: the table with the record's net set (the stamp `jumps`), made
    if new - full, the OLDEST dropped (moved up, as run_stns). -> (table,
    the dropped record (node, poi, good, net, stamp) or None: the
    rotation's measure - its effective net then is the caller's question)"""
    t = bytearray(tbl)
    gi = TG_INDEX[it]
    k = _tr_at(t, node, poi, gi)
    dropped = None
    if k is None:
        k = next((k for k in range(len(t) // 4) if not t[4 * k] & TRF_LIVE), None)
        if k is None:
            dropped = (t[0] & 0x1F, t[1] >> 4, TRADE_GOODS[t[1] & 15],
                       struct.unpack_from('<b', t, 2)[0], t[3])
            t = t[4:] + bytes(4)
            k = len(t) // 4 - 1
        t[4 * k], t[4 * k + 1] = TRF_LIVE | node, poi << 4 | gi
    struct.pack_into('<b', t, 4 * k + 2, max(-128, min(127, net)))
    t[4 * k + 3] = jumps & 0xFF
    return bytes(t), dropped


def stock_left(t, s, it, tbl, jumps):
    """units station s of node t has of good `it` now (its STOCK + the
    record's min(0, eff))"""
    r = good_role(t, s['k'], it)
    st = t['stock'].get((s['k'], it), 0)
    if not st:
        return 0
    e = trade_get(tbl, t['node'], s['poi'], it, jumps, TRADE['restock'].get(r, 0))
    return max(0, st + min(0, e))


def need_spent(t, s, it, tbl, jumps):
    r = good_role(t, s['k'], it)
    return max(0, trade_get(tbl, t['node'], s['poi'], it, jumps, TRADE['restock'].get(r, 0)))


def bid_now(t, s, it, tbl, jumps):
    """the station's bid for one more unit now, None when it does not buy
    (banned, or its cap reached: NOT BUYING)"""
    r = good_role(t, s['k'], it)
    if not r or not s['market']:
        return None
    n = need_spent(t, s, it, tbl, jumps)
    cap = t['cap'][(s['k'], it)]
    if cap is not None and n >= cap:
        return None
    return role_price(s, it, r, 1, n)


# (C1) THE DOCKED STATION'S MARKET, as STN shows it (SCR's engine: tr_mkt,
# tr_deal, tr_sale) - every one of the thirteen goods: its role, the stock
# left, the units it takes before NOT BUYING, the ask (0: not sold), the bid
# for one more unit (0: not bought - banned, or the cap reached), the NEED
# spent. `level` the station's price level (sys_station's: the tier's moved
# by its faction's standing); the records the run's run_trade
TR_NOCAP = 255


def trade_tbl(run):
    import rrgal as G_
    a = G_.run_at('run_trade')
    return bytes(run[a:a + 4 * TRADE['tr_n']])


def run_jumps(run):
    return struct.unpack_from('<H', run, 16)[0]


def here_market(run, sysb, spoi, level, t=None):
    """-> {good: dict(role, stock, capleft, ask, bid, need)} for station POI
    `spoi` (a station of the record's first three; any other POI: every
    good R_NONE, nothing sold or bought)"""
    t = t or here_trade(run, sysb)
    tbl, jumps = trade_tbl(run), run_jumps(run)
    hag = has_perk(run, PK_HAG)                 # (15.10.3) HAGGLER
    s = next((x for x in t['stations'] if x['poi'] == spoi), None)
    out = {}
    for it in TRADE_GOODS:
        if s is None or not s['market']:
            out[it] = dict(role=R_NONE, stock=0, capleft=0, ask=0, bid=0, need=0)
            continue
        r = good_role(t, s['k'], it)
        st = dict(s, level=level)
        e = trade_get(tbl, t['node'], spoi, it, jumps, TRADE['restock'].get(r, 0))
        stock = t['stock'].get((s['k'], it), 0)
        left = max(0, stock + min(0, e)) if stock else 0
        need = max(0, e)
        cap = t['cap'].get((s['k'], it))
        capleft = TR_NOCAP if cap is None else max(0, cap - need)
        ask = role_price(st, it, r, 0, hag=hag) if r and left else None
        bid = role_price(st, it, r, 1, need, hag=hag) if r and capleft else None
        out[it] = dict(role=r, stock=left, capleft=capleft, ask=ask or 0, bid=bid or 0, need=need)
    return out


def here_sale(run, sysb, spoi, level, it, q, t=None):
    """SELLING q units of a trade good here: each unit at its own bid (a
    DEMANDS bid falling a unit at a time), q held to the units it takes ->
    (CR, units sold)"""
    t = t or here_trade(run, sysb)
    m = here_market(run, sysb, spoi, level, t)[it]
    q = min(q, m['capleft'])
    if not m['bid'] or q <= 0:
        return 0, 0
    s = dict(next(x for x in t['stations'] if x['poi'] == spoi), level=level)
    hag = has_perk(run, PK_HAG)
    return sum(role_price(s, it, m['role'], 1, m['need'] + j, hag=hag) for j in range(q)), q


def here_deal(run, sysb, spoi, it, delta, t=None):
    """a deal's record: net := the effective net + delta (> 0 sold to the
    station, < 0 bought from it), stamped now -> the RUN block, the trade
    records written (the oldest dropped when full)"""
    import rrgal as G_
    t = t or here_trade(run, sysb)
    s = next(x for x in t['stations'] if x['poi'] == spoi)
    r = good_role(t, s['k'], it)
    tbl, jumps = trade_tbl(run), run_jumps(run)
    e = trade_get(tbl, t['node'], spoi, it, jumps, TRADE['restock'].get(r, 0))
    tbl, _ = trade_put(tbl, t['node'], spoi, it, e + delta, jumps)
    b = bytearray(run)
    a = G_.run_at('run_trade')
    b[a:a + len(tbl)] = tbl
    return bytes(b)


# 28.12: SURFACE MARKETS ------------------------------------------------------

def planet_class(p):
    """a PLANET's PLANET_CLASSES row by its radius: 0 a ROCK, 1 a WORLD, 2 a GIANT"""
    return 0 if p['r'] < 30 else 1 if p['r'] < 80 else 2


def settled(t, i, red=()):
    """28.12.2: the node's POI i is a SETTLED planet: a PLANET with IA_LAND,
    the node has a market, and hi(mix(sysseed, poi ^ 'ST')) under
    SETTLE_ODDS[class]. `t` gal_trade's node (or dict(sy=, stations=))"""
    import rrgal as G_
    import rrnav as N_
    p = t['sy']['pois'][i]
    if p['kind'] != N_.K_PLANET or p['ia'] != N_.IA_LAND:
        return False
    if 'settle' not in red and not any(s['market'] for s in t['stations']):
        return False
    return G_.mix(t['sy']['seed'], i ^ ST_SALT) >> 8 < SURF['settle_odds'][planet_class(p)]


def settled_sys(run, sysb, i):
    """settled() off what the guest holds (rrsurf.inc's sf_settled): the
    system record RRST_SYS's POI i and its first three stations' markets,
    HERE and home off the RUN block"""
    import rrgal as G_
    import rrnav as N_
    if i >= sysb[3]:
        return False
    q = 16 + 16 * i
    if sysb[q + 5] != N_.K_PLANET or sysb[q + 12] != N_.IA_LAND:
        return False
    r = struct.unpack_from('<H', sysb, q + 6)[0]
    if not any(s['market'] for s in sys_stations(sysb, run[6], run[23])):
        return False
    seed = struct.unpack_from('<H', sysb, 10)[0]
    return G_.mix(seed, i ^ ST_SALT) >> 8 < SURF['settle_odds'][planet_class(dict(r=r))]


def place_verb_sys(run, sysb, i):
    """(28.12.7) rrenc.place_verb off the guest's bytes: a GAS GIANT or a
    SETTLED planet"""
    import rrnav as N_
    q = 16 + 16 * i
    if i >= sysb[3] or sysb[q + 5] != N_.K_PLANET:
        return False
    return struct.unpack_from('<H', sysb, q + 6)[0] >= GIANT_R or settled_sys(run, sysb, i)


def surface_rec(t, i):
    """28.12.5: the SURFACE RECORD STN opens in place of a station's: the
    planet's name, MARKET alone, the node's primary, COLONY or CAMP"""
    p = t['sy']['pois'][i]
    kind = SURF_KINDS[min(1, planet_class(p))]
    return dict(name=p['name'], poi=i, svc=SVC_REPAIR | SVC_REARM | SVC_REFUEL | SVC_JFUEL | SVC_OUTFIT,
                faction=t['nd']['faction'], kind=kind, words=SURF_WORDS[kind], surface=True)


def surface_market(t, i, red=()):
    """28.12.3, as 28.18 amends it: what a settled planet sells (ITS OWN
    good - planet_make by its class and seed - when made: the primary does
    not ban it, the node may sell it openly; at ASK_P +- vary_g on its own
    seed, SURF stock) and the ONE good it WANTS (by its hash, among the goods its node
    neither PRODUCES nor DEMANDS, none contraband and none the primary
    bans; bought at BID_T +- vary_g up to SURF cap)"""
    import rrgal as G_
    sd = G_.mix(t['sy']['seed'], i)
    s = dict(level=t['level'], seed=sd)
    g = planet_make(planet_class(t['sy']['pois'][i]), sd)       # (28.18: its own good)
    sells = [g] if g in t['pmade'] else []
    if 'surfsell' in red:       # (red: every good its node's planets make)
        sells = list(t['pmade'])
    ex = set(t['produces']) | set(t['demands'])
    pool = [it for it in MKT_GOODS if it not in ex and it not in CONTRA]    # (28.13 item 8)
    want = pool[(sd >> 8) * len(pool) >> 8] if pool else None
    ap = 50 if 'surfask' in red else ASK_P
    bp = 125 if 'surfbid' in red else BID_T
    return dict(poi=i, rec=surface_rec(t, i), sells=sells, wants=want,
                ask={it: role_price(s, it, R_P, 0, pct=ap) for it in sells},
                stock={it: SURF['stock'] + (G_.mix(sd, it) & SURF['stock_x']) for it in sells},
                bid=role_price(s, want, R_T, 1, pct=bp) if want else None, cap=SURF['cap'])


def here_surface(run, sysb, poi, level=None, t=None):
    """(C1, 28.12.3-28.12.4) THE SURFACE MARKET of HERE's settled planet POI
    as STN shows it (SCR's engine, tr_mkt with the POI | 80h): every one of
    the thirteen goods as here_market's - the good it SELLS (its own,
    28.18, when made) R_P, stock SURF stock + 0..3 less the
    record's, restocking SURF restock a lane, at ASK_P on its own seed, not
    bought; the ONE good it WANTS R_T, no stock, bought at BID_T up to SURF
    cap, the need renewing as a station's; every other good nothing. `level`
    the system's (the tier's: a settlement has no faction's standing)"""
    import rrgal as G_
    t = t or here_trade(run, sysb)
    if level is None:
        level = t['level']
    sd = G_.mix(t['sy']['seed'], poi)
    st = dict(level=level, seed=sd)
    g = planet_make(planet_class(dict(r=struct.unpack_from('<H', sysb, 16 + 16 * poi + 6)[0])), sd)
    sells = [g] if g in t['pmade'] else []      # (28.18: its own good, made)
    ex = set(t['produces']) | set(t['demands'])
    pool = [it for it in MKT_GOODS if it not in ex and it not in CONTRA]
    want = pool[(sd >> 8) * len(pool) >> 8] if pool else None
    tbl, jumps = trade_tbl(run), run_jumps(run)
    hag = has_perk(run, PK_HAG)                 # (15.10.3) HAGGLER
    out = {}
    for it in TRADE_GOODS:
        if it in sells:
            e = trade_get(tbl, t['node'], poi, it, jumps, SURF['restock'])
            stock = SURF['stock'] + (G_.mix(sd, it) & SURF['stock_x'])
            left = max(0, stock + min(0, e))
            out[it] = dict(role=R_P, stock=left, capleft=0, need=max(0, e),
                           ask=role_price(st, it, R_P, 0, pct=ASK_P, hag=hag) if left else 0, bid=0)
        elif it == want:
            e = trade_get(tbl, t['node'], poi, it, jumps, 0)
            need = max(0, e)
            cap = max(0, SURF['cap'] - need)
            out[it] = dict(role=R_T, stock=0, capleft=cap, need=need, ask=0,
                           bid=role_price(st, it, R_T, 1, pct=BID_T, hag=hag) if cap else 0)
        else:
            out[it] = dict(role=R_NONE, stock=0, capleft=0, ask=0, bid=0, need=0)
    return out


def surface_sale(run, sysb, poi, it, q, level=None, t=None):
    """selling q units of the wanted good to the surface market: each at its
    flat bid, q held to the units it takes -> (CR, units)"""
    m = here_surface(run, sysb, poi, level, t)[it]
    q = min(q, m['capleft'])
    if not m['bid'] or q <= 0:
        return 0, 0
    return m['bid'] * q, q


def surface_deal(run, sysb, poi, it, delta, t=None):
    """a surface deal's record (here_deal's for the planet's POI: the
    effective net - SURF restock bought, renew sold - + delta, stamped)"""
    import rrgal as G_
    t = t or here_trade(run, sysb)
    tbl, jumps = trade_tbl(run), run_jumps(run)
    e = trade_get(tbl, t['node'], poi, it, jumps, SURF['restock'])
    tbl, _ = trade_put(tbl, t['node'], poi, it, e + delta, jumps)
    b = bytearray(run)
    a = G_.run_at('run_trade')
    b[a:a + len(tbl)] = tbl
    return bytes(b)


# 28.11: CONTRABAND -------------------------------------------------------

def hidden_cell(cls):
    """28.11.9: the PRIESTHOLE's hidden cell - the highest set bit of the
    class's BASE mask (never a PANNIER cell)"""
    return CLASSES[cls]['mask'].bit_length() - 1


HIDDEN_CELLS = (10, 8, 9, 10, 20, 30, 9, 19)    # (28.11.9's table, CLASSES' order)


def hidden_of(cls, utils):
    """the hidden cell while a PRIESTHOLE flies, else None"""
    return hidden_cell(cls) if U_PRIESTHOLE in util_ids(cls, list(utils)[:2]) else None


def round_up_10(v):
    return -(-v // 10) * 10


FINE_MAX = 65530        # (C1) a fine at most: V0 is a word (a hold of 320 units
                        # of GUN PARTS in STRICT space would pass it)


def contra_find(hold, cls, utils, fac, law, skip=True):
    """28.11.5: THE FIND for faction `fac` in a system of `law`: every cell
    holding a good `fac` bans - except the HIDDEN CELL while a PRIESTHOLE
    flies (`skip` False: the red arm) -> (cells, units, fine)"""
    hid = hidden_of(cls, utils) if skip else None
    cells = [c for c, (i, n) in enumerate(hold) if n and i in CONTRA and bans(fac, i) and c != hid]
    units = sum(hold[c][1] for c in cells)
    pct = BACKROOM['fine_pct'][max(law, 1)]
    fine = round_up_10(sum(hold[c][1] * good_value(hold[c][0]) for c in cells) * pct // 100) if cells else 0
    return cells, units, min(fine, FINE_MAX)


def scan_rep(stand, law, floor=True):
    """28.11.8: the scanner's standing after a scan that found something:
    + SCAN_REP[max(law, 1)], floored at REP_BAR + 2 (never raised by it)"""
    v = stand + BACKROOM['scan_rep'][max(law, 1)]
    if floor and v < SCAN_FLOOR:
        v = min(stand, SCAN_FLOOR)
    return v


def scan_apply(hold, cls, utils, fac, law, stand, floor=True, skip=True):
    """28.11.7's `scan`: the find; every found cell EMPTIED; V0 the fine,
    V1 the units; the standing moved. -> (hold, V0, V1, standing, said)"""
    cells, units, fine = contra_find(hold, cls, utils, fac, law, skip)
    if not cells:
        return list(hold), 0, 0, stand, 'HOLD CLEAN'
    h = list(hold)
    said = 'SEIZED %d %s' % (h[cells[0]][1], good_row(h[cells[0]][0])['label']) if len(cells) == 1 \
        else 'SEIZED %d UNITS' % units
    for c in cells:
        h[c] = (0, 0)
    return h, fine, units, scan_rep(stand, law, floor), said


def dock_key(node, poi, jumps):
    """28.11.6: the docking scan's key (the reading C0 takes of the SPEC's
    expression: the jump XORed in BEFORE the hash - after it, the jump's low
    five bits would never reach the high byte)"""
    return ((node << 8 | 0xC0 | poi) ^ (jumps << 3)) & 0xFFFF


def dock_odds(law, stand=0, fac=0, smug=False):
    """28.11.6's odds /256 (+ 28.11.16's term: a LAWFUL faction, FAC_LAW >=
    1, SCAN_STAND a point of standing below 0; the sum at most 255). A
    LAWLESS system scans no one. `smug` (15.10.3, SMUGGLER): the sum halved,
    rounded down"""
    o = BACKROOM['dock_odds'][law]
    if o and FAC_LAW.get(fac, 0) >= 1:
        o = min(255, o + BACKROOM['scan_stand'] * max(0, -stand))
    return o >> 1 if smug else o


def dock_scanned(gseed, node, poi, jumps, law, stand=0, fac=0, smug=False):
    """28.11.6: is this approach scanned?"""
    import rrtalk as T_
    return T_.in_hash(gseed, dock_key(node, poi, jumps)) >> 8 < dock_odds(law, stand, fac, smug)


def sale_key(node, poi, jumps, net):
    """28.11.3: a back-room sale's key - the station, the jump, the record's net"""
    return ((node << 8 | 0xB0 | poi) ^ (jumps << 3) ^ (net * 40503)) & 0xFFFF


def br_sting_s(law, u, clamp=True, smug=False):
    """28.11.3's S (a sting under it); `smug` (15.10.3, SMUGGLER): the
    clamped S halved, rounded down"""
    B = BACKROOM
    s = B['br_sting'][law] + B['br_lot'] * (u - 1)
    if not clamp:
        return s
    s = max(B['sting_min'], min(B['sting_max'], s))
    return s >> 1 if smug else s


def br_bid_pct(need, wanted):
    B = BACKROOM
    return max(B['br_floor'], B['br_pay'] - B['br_fall'] * max(0, need)) + (B['br_want'] if wanted else 0)


def br_capleft(tbl, node, poi, it, jumps, cap=None):
    """(28.11.3, the owner's ruling of 2026-12-12: "selling to a WANTED
    QUANTITY") the units a back room takes of good `it` before it is NOT
    BUYING: BR_CAP less the NEED spent - the (station, good) trade record's
    effective net, renewing `renew` a lane as a station's"""
    cap = BACKROOM['br_cap'] if cap is None else cap
    return max(0, cap - max(0, trade_get(tbl, node, poi, it, jumps)))


def backroom_sale(gseed, node, poi, jumps, net, u, it, law, level, wanted, smug=False):
    """28.11.3: ONE back-room sale of a lot of `u` units of good `it` (net
    the trade record's before it) -> dict(out 'sting' | 'flush' | 'deal',
    cr the credits, fine, t the draw, S). `smug`: SMUGGLER (br_sting_s)"""
    import rrtalk as T_
    t = T_.in_hash(gseed, sale_key(node, poi, jumps, net)) >> 8
    S_ = br_sting_s(law, u, smug=smug)
    v = good_value(it)
    if t < S_:
        fine = round_up_10(u * v * BACKROOM['fine_pct'][max(law, 1)] // 100)
        return dict(out='sting', cr=0, fine=fine, t=t, S=S_)
    fl = t < S_ + BACKROOM['br_flush']
    add = BACKROOM['flush_pct'] if fl else 0
    cr = sum(v * (br_bid_pct(net + j, wanted) + add) * level // 10000 for j in range(u))
    return dict(out='flush' if fl else 'deal', cr=cr, fine=0, t=t, S=S_)


def backroom_ev(law, u, wanted=False, need=0, level=100, value=100):
    """28.11.13: the EXPECTED VALUE a unit of a back-room sale, % of VALUE
    (flush, deal and sting weighted by the table's odds, the fine counted,
    the lot lost on a sting)"""
    B = BACKROOM
    S_ = br_sting_s(law, u)
    fl = min(B['br_flush'], 256 - S_)
    deal = sum(br_bid_pct(need + j, wanted) for j in range(u)) * level / 100
    flush = deal + B['flush_pct'] * u * level / 100
    fine = round_up_10(u * value * B['fine_pct'][max(law, 1)] // 100) * 100 / value
    return ((256 - S_ - fl) * deal + fl * flush - S_ * fine) / 256 / u


def lot_cell(hold, fac, n, hidden=None):
    """28.11.7's `backroom` LOT: the FIRST cell `iflot n` accepts (at least n
    units of a good `fac` bans), in index order with the HIDDEN CELL LAST
    (what is in the open goes first) -> the cell or None"""
    order = [c for c in range(CELLS) if c != hidden] + ([hidden] if hidden is not None else [])
    return next((c for c in order if hold[c][0] in CONTRA and bans(fac, hold[c][0])
                 and hold[c][1] >= n), None)


def ifback(tbl, node, poi, has):
    """28.11.7's `ifback`: the station has a back room and it is not lying low"""
    return has and not stnrec_get(tbl, node, poi)[0] & RRFS_LOW


def lie_low(tbl, node, poi):
    """a sting's RRFS_LOW on the station's run record"""
    return stnrec_put(tbl, node, poi, flags=stnrec_get(tbl, node, poi)[0] | RRFS_LOW)


# THE POLICIES (28.8, 28.11.13) -------------------------------------------

def _carry_cells(cls):
    return bin(CLASSES[cls]['mask']).count('1')


def absorb(t, it, u):
    """what node t pays for u units of good `it`, fresh (no record: the
    INTEL's base prices), sold a unit at a time to the best bid, the
    DEMANDS bid falling and every cap kept -> [CR a unit] (fewer when the
    node stops buying)"""
    need = {}
    out = []
    for _ in range(u):
        best = None
        for s in t['stations']:
            r = good_role(t, s['k'], it)
            if not r or not s['market']:
                continue
            n = need.get(s['k'], 0)
            cap = t['cap'][(s['k'], it)]
            if cap is not None and n >= cap:
                continue
            b = role_price(s, it, r, 1, n)
            if b is not None and (best is None or b > best[0]):
                best = (b, s['k'])
        if best is None:
            break
        out.append(best[0])
        need[best[1]] = need.get(best[1], 0) + 1
    return out


def trader_run(gseed, lanes=40, cls=0, credits=500, red=(), gt=None):
    """28.8's TRADER: at each node sell what it carries at the best bids
    (unit by unit, the need spent and the caps as the records say), then
    buy the good of the best whole-load margin against a NEIGHBOUR's base
    bid (the INTEL it holds: role_prices), never the node it came from, and
    fly there (the lane's fuel paid). No margin: the next neighbour along.
    -> [(tier of the arrival, the lane's net CR: sales - the goods' cost -
    fuel)], the drops, the records written, the unrecovered drops"""
    gt = gt or gal_trade(gseed, red)
    g, nodes = gt['g'], gt['nodes']
    at, prev, cr, jumps = g['home'], None, credits, 0
    tbl = trade_new() if 'trn1' not in red else bytes(4)
    cells = _carry_cells(cls)
    load = None                 # (good, units, the cost paid)
    out, drops, writes, unrec = [], 0, 0, 0

    def put(t, s, it, delta):
        nonlocal tbl, drops, writes, unrec
        r = good_role(t, s['k'], it)
        e = trade_get(tbl, t['node'], s['poi'], it, jumps, TRADE['restock'].get(r, 0))
        tbl, dr = trade_put(tbl, t['node'], s['poi'], it, e + delta, jumps)
        writes += 1
        if dr is not None:
            drops += 1
            on, op, oit, onet, ost = dr
            t2 = nodes[on]
            s2 = next(x for x in t2['stations'] if x['poi'] == op)
            unrec += tr_recover(onet, ost, jumps, TRADE['restock'].get(good_role(t2, s2['k'], oit), 0),
                                TRADE['renew']) != 0
    for _ in range(lanes):
        t = nodes[at]
        gain = 0
        if load:
            it, u, paid = load
            sold = 0
            while u:
                best = None
                for s in t['stations']:
                    b = bid_now(t, s, it, tbl, jumps)
                    if b is not None and (best is None or b > best[0]):
                        best = (b, s)
                if best is None:
                    break
                cr += best[0]
                gain += best[0]
                put(t, best[1], it, 1)
                u -= 1
                sold += 1
            cost = paid * sold // max(1, load[1])
            gain -= cost
            load = (it, u, paid - cost) if u else None
        nbs = [j for j in t['nd']['nb'] if j != prev] or t['nd']['nb']
        best = None
        if not load:
            for j in nbs:
                for s in t['stations']:
                    for it in TRADE_GOODS:
                        if it in CONTRA:
                            continue
                        r = good_role(t, s['k'], it)
                        left = stock_left(t, s, it, tbl, jumps) if r else 0
                        if not left:
                            continue
                        a = role_price(s, it, r, 0)
                        umax = min(left, cells * good_row(it)['stack'], max(0, cr) // a)
                        pays = absorb(nodes[j], it, umax)       # (the INTEL: base bids)
                        m, u = max(((sum(pays[:k]) - a * k, k) for k in range(umax + 1)),
                                   default=(0, 0))
                        if u > 0 and m > 0 and (best is None or m > best[0]):
                            best = (m, j, s, it, u, a)
        if best:
            _, j, s, it, u, a = best
            cr -= a * u
            put(t, s, it, -u)
            load = (it, u, a * u)
            nxt = j
        else:
            nxt = nbs[jumps % len(nbs)] if load is None else min(nbs, key=lambda j: (
                -(role_prices(nodes[j]).get(load[0], (None, 0))[1] or 0), j))
        f = lane_fuel_cr(g, at, nxt)
        cr -= f
        gain -= f
        out.append((t['nd']['tier'], gain))
        prev, at = at, nxt
        jumps += 1
    return out, drops, writes, unrec


def _reach(g, src, maxh, fwd=False):
    """(28.17.7) the nodes within maxh lanes of src -> {node: (lanes, the
    path's jump fuel CR, the path)} - breadth first, a node's first path
    the one kept (the neighbours in record order)"""
    out = {src: (0, 0, [src])}
    front = [src]
    for h in range(1, maxh + 1):
        nxt = []
        for a in front:
            for b in g['nodes'][a]['nb']:
                if fwd and g['nodes'][b]['x'] >> G_COLSH < g['nodes'][a]['x'] >> G_COLSH:
                    continue
                if b not in out:
                    out[b] = (h, out[a][1] + lane_fuel_cr(g, a, b), out[a][2] + [b])
                    nxt.append(b)
        front = nxt
    return out


def haul_table(gt, cls=0, maxh=3, red=(), fwd=False, perhaul=False):
    """(28.17.7) THE HAUL TABLE - the owner's measure, "holding across a
    jump, to the next system or the one after, rewards you": for every node,
    every stocked seller (fresh: no record) and every open good, the best
    haul to a node exactly h lanes away (h 0: another station of the same
    system), sold a unit at a time to the destination's base bids (absorb:
    the INTEL's prices, the caps kept), a hold of `cls`'s cells at most, the
    shortest path's jump fuel paid -> {h: [the node's best CR a lane (h 0:
    CR a haul)]} over the nodes with any seller"""
    g, nodes = gt['g'], gt['nodes']
    cells = _carry_cells(cls)
    memo = {}
    out = {h: [] for h in range(maxh + 1)}
    for t in nodes:
        rch = _reach(g, t['node'], maxh, fwd)
        best = {}
        for s in t['stations']:
            if not s['market']:
                continue
            for it in TRADE_GOODS:
                if it in CONTRA:
                    continue
                r = good_role(t, s['k'], it)
                st = t['stock'].get((s['k'], it), 0) if r else 0
                if not st:
                    continue
                a = role_price(s, it, r, 0)
                umax = min(st, cells * good_row(it)['stack'])
                for d, (h, fuel, _) in rch.items():
                    key = (d, it, umax)
                    if key not in memo:
                        memo[key] = absorb(nodes[d], it, umax)
                    pays = memo[key]
                    m, run = 0, 0
                    for k, p in enumerate(pays):
                        run += p - a
                        m = max(m, run)
                    v = (m - fuel) / (1 if perhaul else max(1, h))
                    if h not in best or v > best[h]:
                        best[h] = v
        for h, v in best.items():
            out[h].append(v)
    return out


def trader_hold_run(gseed, lanes=40, cls=0, credits=500, reach=3, red=(), gt=None):
    """(28.17.7) THE TRADER WHO HOLDS: at each node it first trades inside
    the system (buy the best stocked seller, sell to another station's bid,
    while a unit pays: an IN-SYSTEM haul, 0 lanes), then - empty - buys the
    haul of the best CR a lane it can see within `reach` lanes (the base
    bids, the path's fuel counted) and HOLDS it along the path, selling at
    the destination at the real bids (the records). Nothing worth it: the
    next neighbour along, empty. -> ([(lanes held, the haul's net CR -
    sales less cost less the path's fuel)], the lanes flown empty, their
    fuel CR, the tier of where it was sold)"""
    gt = gt or gal_trade(gseed, red)
    g, nodes = gt['g'], gt['nodes']
    at, cr, jumps = g['home'], credits, 0
    tbl = trade_new()
    cells = _carry_cells(cls)
    hauls, empty, efuel = [], 0, 0

    def put(t, s, it, delta):
        nonlocal tbl
        r = good_role(t, s['k'], it)
        e = trade_get(tbl, t['node'], s['poi'], it, jumps, TRADE['restock'].get(r, 0))
        tbl, _ = trade_put(tbl, t['node'], s['poi'], it, e + delta, jumps)

    def sell(t, it, u):
        nonlocal cr
        got = 0
        while u:
            best = None
            for s in t['stations']:
                b = bid_now(t, s, it, tbl, jumps)
                if b is not None and (best is None or b > best[0]):
                    best = (b, s)
            if best is None:
                break
            got += best[0]
            put(t, best[1], it, 1)
            u -= 1
        cr += got
        return got, u
    while jumps < lanes:
        t = nodes[at]
        ins = 0
        for _ in range(8):              # (in-system: a unit at a time while it pays)
            best = None
            for s in t['stations']:
                if not s['market']:
                    continue
                for it in TRADE_GOODS:
                    if it in CONTRA:
                        continue
                    r = good_role(t, s['k'], it)
                    if not r or not stock_left(t, s, it, tbl, jumps):
                        continue
                    a = role_price(s, it, r, 0)
                    for s2 in t['stations']:
                        if s2 is s:
                            continue
                        b = bid_now(t, s2, it, tbl, jumps)
                        if b is not None and b > a and a <= cr and (best is None or b - a > best[0]):
                            best = (b - a, s, s2, it, a)
            if best is None:
                break
            m, s, s2, it, a = best
            cr += m
            put(t, s, it, -1)
            put(t, s2, it, 1)
            ins += m
        if ins:
            hauls.append((0, ins, t['nd']['tier']))     # (one in-system haul a visit)
        rch = _reach(g, at, reach)
        plan = None
        for s in t['stations']:
            if not s['market']:
                continue
            for it in TRADE_GOODS:
                if it in CONTRA:
                    continue
                r = good_role(t, s['k'], it)
                left = stock_left(t, s, it, tbl, jumps) if r else 0
                if not left:
                    continue
                a = role_price(s, it, r, 0)
                umax = min(left, cells * good_row(it)['stack'], max(0, cr) // a)
                for d, (h, fuel, path) in rch.items():
                    if not h:
                        continue
                    pays = absorb(nodes[d], it, umax)
                    m, run, u = 0, 0, 0
                    for k, p in enumerate(pays):
                        run += p - a
                        if run > m:
                            m, u = run, k + 1
                    v = (m - fuel) / h
                    if u and v > 0 and (plan is None or v > plan[0]):
                        plan = (v, s, it, u, a, path, fuel)
        if plan is None:
            nb = t['nd']['nb']
            nxt = nb[jumps % len(nb)]
            f = lane_fuel_cr(g, at, nxt)
            cr -= f
            empty += 1
            efuel += f
            at = nxt
            jumps += 1
            continue
        _, s, it, u, a, path, fuel = plan
        cr -= a * u
        put(t, s, it, -u)
        jumps += len(path) - 1
        cr -= fuel
        at = path[-1]
        got, left = sell(nodes[at], it, u)
        hauls.append((len(path) - 1, got - a * (u - left) - fuel, nodes[at]['nd']['tier']))
        # (what the destination did not take is given up: rare - the plan
        # sold to the base bids the records barely move in 40 lanes)
    return hauls, empty, efuel


def stay_run(t, docks=50, red=()):
    """28.8's STAY: trade inside one system for `docks` docks, no lane
    crossed (so nothing recovers): buy at the cheapest stocked seller, sell
    at the best bid, a unit at a time while a unit pays -> (value made, the
    bound STOCK_P x (BID_T - ASK_P + 2 vary_g) points of the best good's
    VALUE at the level)"""
    tbl = trade_new() if 'trn1' not in red else bytes(4)
    jumps, made = 0, 0
    goods = [it for it in TRADE_GOODS if any(good_role(t, s['k'], it) == R_P for s in t['stations'])]
    if not goods:
        return 0, 0
    for _ in range(docks):
        best = None
        for it in goods:
            sel = [(role_price(s, it, good_role(t, s['k'], it), 0), s) for s in t['stations']
                   if s['market'] and stock_left(t, s, it, tbl, jumps)]
            buy = [(bid_now(t, s, it, tbl, jumps), s) for s in t['stations'] if s['market']]
            buy = [x for x in buy if x[0] is not None]
            if sel and buy:
                a, sa = min(sel, key=lambda x: x[0])
                b, sb = max(buy, key=lambda x: x[0])
                if b > a and (best is None or b - a > best[0]):
                    best = (b - a, it, sa, sb)
        if best is None:
            break
        m, it, sa, sb = best
        for s, d in ((sa, -1), (sb, 1)):
            r = good_role(t, s['k'], it)
            e = trade_get(tbl, t['node'], s['poi'], it, jumps, TRADE['restock'].get(r, 0))
            tbl, _ = trade_put(tbl, t['node'], s['poi'], it, e + d, jumps)
        made += m
    return made, sum(t['stock'][(s['k'], it)] * rule3_bound(it, t['level'])
                     for it in goods for s in t['stations'] if good_role(t, s['k'], it) == R_P)


def smuggle_trip(gseed, node, s, it, u, hidden, mode, jumps, buy_cr, law, level, tbl, stand=0):
    """28.11.13's SMUGGLER, one trip's arrival: the approach to station s
    (its docking scan, the hold unhidden or the lot in the hidden cell),
    then the back room - the stack in single units ('single') or whole
    ('whole'). -> (CR net of the goods' cost, the table, outcome words)"""
    fac = s['faction']
    hold = [(0, 0)] * CELLS
    hc = hidden_cell(0)
    cell = hc if hidden else 0
    hold[cell] = (it, u)
    utils = (U_PRIESTHOLE, 0) if hidden else (0, 0)
    if dock_scanned(gseed, node, s['poi'], jumps, law, stand, fac):
        cells, units, fine = contra_find(hold, 0, utils, fac, law)
        if cells:
            return -buy_cr - fine, tbl, 'seized'
    got, left, words = 0, u, []
    while left and ifback(tbl, node, s['poi'], s['back']):
        cap = br_capleft(tbl, node, s['poi'], it, jumps, None if 'nocap' not in _SMUG_RED else 99)
        if not cap:                         # (the owner's ruling: NOT BUYING)
            break
        lot = min(1 if mode == 'single' else left, cap)
        net = max(0, trade_get(tbl, node, s['poi'], it, jumps))
        r = backroom_sale(gseed, node, s['poi'], jumps, net, lot, it, law, level,
                          fac in CONTRA[it]['wants'])
        words.append(r['out'])
        if r['out'] == 'sting':
            got -= r['fine']
            tbl = lie_low(tbl, node, s['poi']) if 'lowoff' not in _SMUG_RED else tbl
            left -= lot
            break
        got += r['cr']
        tbl, _ = trade_put(tbl, node, s['poi'], it, net + lot, jumps)
        _SMUG_SOLD.append((node, s['poi']))
        left -= lot
    unsold = left * buy_cr // u          # (carried on: valued at its cost)
    return got - buy_cr + unsold, tbl, ' '.join(words) or 'closed'


_SMUG_RED = set()
_SMUG_SOLD = []         # (the policy's log of sales, for LYING LOW's check)


def smuggle_ev(law, hidden, mode, it=I_GIGGLEGAS, u=5, buy_pct=ASK_P, level=100):
    """the EXPECTED net of a trip into a system of `law` (CR a unit, % of
    VALUE): the docking scan's odds (hidden: never found), then the back
    room's sale - a stack whole, or single units drawn in turn (a sting
    ends it, the rest valued at cost) - less the goods' cost. Exact, from
    the tables (no draw)"""
    B = BACKROOM
    v = 100
    p_scan = 0 if hidden else B['dock_odds'][law] / 256
    fine_dock = round_up_10(u * v * B['fine_pct'][max(law, 1)] // 100)
    buy = u * buy_pct * level / 100
    if mode == 'whole':
        sale = backroom_ev(law, u, need=0, level=level) * u
    else:
        sale, alive = 0.0, 1.0
        S1 = br_sting_s(law, 1)
        for j in range(u):
            fl = min(B['br_flush'], 256 - S1)
            bid = br_bid_pct(j, False) * level / 100
            fine1 = round_up_10(v * B['fine_pct'][max(law, 1)] // 100)
            sale += alive * ((256 - S1 - fl) * bid + fl * (bid + B['flush_pct'] * level / 100)
                             - S1 * fine1) / 256
            sale += alive * S1 / 256 * (u - 1 - j) * buy_pct * level / 100   # (the rest kept)
            alive *= (256 - S1) / 256
    return ((1 - p_scan) * sale - p_scan * fine_dock - buy) / u


def smuggler_run(gseed, lanes=40, hidden=True, mode='single', red=(), gt=None, credits=500):
    """28.11.13's SMUGGLER policy over a run: buy a stack of contraband
    where it is made (a legal station's PRODUCES or RESELLS ask), carry it
    to the nearest KNOWN back room that buys it (every back room known:
    the policy's INTEL), the lanes' fuel paid; at each lane-free stretch
    with nothing to carry it goes on to the nearest maker. -> ([(tier of
    the arrival, the lane's net CR)], violations of LYING LOW)"""
    import rrgal as G_
    gt = gt or gal_trade(gseed, red)
    g, nodes = gt['g'], gt['nodes']
    at, cr, jumps = g['home'], credits, 0
    tbl = bytes(STNREC_BYTES)
    ttbl = trade_new()
    out, bad, stung = [], 0, set()
    load = None
    hop = {}

    def dist(a):
        if a not in hop:
            hop[a] = G_.hops(g, a)
        return hop[a]
    rooms_for = {it: [(t2['node'], s) for t2 in nodes for s in t2['stations']
                      if s['back'] and bans(s['faction'], it)] for it in CONTRA_ITEMS}
    makers = [(t['node'], s, it) for t in nodes for s in t['stations'] for it in CONTRA_ITEMS
              if s['market'] and good_role(t, s['k'], it) in (R_P, R_R) and rooms_for[it]]
    if not makers:
        return out, bad
    goal = at
    while len(out) < lanes:
        t = nodes[at]
        if load is None:
            for n_, s, it in makers:
                if n_ != at:
                    continue
                r = good_role(t, s['k'], it)
                a = role_price(s, it, r, 0)
                u = min(good_row(it)['stack'], stock_left(t, s, it, ttbl, jumps), max(0, cr) // a)
                if u:
                    cr -= a * u
                    e = trade_get(ttbl, at, s['poi'], it, jumps, TRADE['restock'][r])
                    ttbl, _ = trade_put(ttbl, at, s['poi'], it, e - u, jumps)
                    load = (it, u, a * u)
                    break
            if load is None and goal == at:
                d = dist(at)
                goal = min(makers, key=lambda m: (d[m[0]] if m[0] != at else 99, m[0]))[0]
        if load is not None:
            it = load[0]
            rooms = [(n_, s) for n_, s in rooms_for[it] if ifback(tbl, n_, s['poi'], True)]
            if not rooms:
                break
            d = dist(at)
            gn, gs = min(rooms, key=lambda r: (d[r[0]], r[0], r[1]['k']))
            if gn == at:
                if (at, gs['poi']) in stung:
                    if stnrec_get(tbl, at, gs['poi'])[0] & RRFS_LIVE:
                        bad += 1            # LYING LOW broken: a stung room open again
                    stung.discard((at, gs['poi']))
                del _SMUG_SOLD[:]
                net, tbl, words = smuggle_trip(gseed, at, gs, it, load[1], hidden, mode, jumps,
                                               load[2], t['law'], t['level'], tbl)
                tbl = stnrec_put(tbl, at, gs['poi'])
                if 'sting' in words:
                    stung.add((at, gs['poi']))
                cr += net + load[2]
                if out:
                    out[-1] = (out[-1][0], out[-1][1] + net)
                load = None
                d = dist(at)
                goal = min(makers, key=lambda m: (d[m[0]], m[0]))[0]
                if goal == at:
                    continue
            else:
                goal = gn
        if goal == at:
            break
        d = dist(goal)
        nxt = min(t['nd']['nb'], key=lambda j: (d[j], j))
        f = lane_fuel_cr(g, at, nxt)
        cr -= f
        out.append((nodes[nxt]['nd']['tier'], -f))
        at = nxt
        jumps += 1
    return out, bad


# TRADECHECK (28.8, 28.11.13, 28.12.8) ----------------------------------------

POLICY_CLS = (0, 5)     # the policies fly a WREN (6 cells) and an ATLAS (28)
POLICY_CR = 2000        # ...with a mid-run purse (500, NEW RUN's, is spent on fuel in three lanes)


def _G_SEC_STATION():
    import rrgal as G_
    return G_.SEC_STATION


def emit_trade(outdir):
    """(C1) rrtrtab.inc - SCR's PRICE ENGINE's tables (REGULUS-SPEC 28.14;
    rrtrade.inc): the thirteen goods by index (item, value, ban mask), each
    faction's ban mask over the goods, MAKES and WANTS as index lists, the
    KIND fits, LAW, the back room's odds, the roles' prices, stocks, caps
    and recovery - every number the host's (TRADE, ROLE_PCT, BACKROOM)"""
    import rrnav as N_
    T, B = TRADE, BACKROOM
    gi = {it: k for k, it in enumerate(TRADE_GOODS)}
    def gmask(goods):
        return sum(1 << gi[it] for it in goods)
    fban = [gmask([it for it in CONTRA_ITEMS if bans(f, it)]) for f in range(8)]
    L = ['; rrtrtab.inc - generated by tools/rrship.py stn (REGULUS-SPEC 28.14). DO NOT EDIT.',
         'TR_NG equ %d' % len(TRADE_GOODS), 'TR_GMASK equ %d' % ((1 << len(TRADE_GOODS)) - 1),
         'TR_KSTATION equ %d' % N_.K_STATION, 'TR_ODMKT equ %d' % STN_NUM['odds_market'],
         'TR_ODREP equ %d' % STN_NUM['odds_repair'], 'TR_ODARM equ %d' % STN_NUM['odds_rearm'],
         'TR_ODOUT equ %d' % STN_NUM['odds_outfit'],      # (17.12.1.6: the map's SERVICES page)
         'TR_TRSALT equ %d' % TR_SALT, 'TR_BRSALT equ %d' % BR_SALT, 'TR_FED equ %d' % F_FED,
         'TR_PORT equ %d' % K_PORT, 'TR_VARY equ %d' % T['vary_g'],
         'TR_SP equ %d' % T['stock_p'], 'TR_SPX equ %d' % T['stock_px'], 'TR_SR equ %d' % T['stock_r'],
         'TR_ST equ %d' % T['stock_t'], 'TR_SC equ %d' % T['stock_c'],
         'TR_CAPT equ %d' % T['cap_t'], 'TR_CAPD equ %d' % T['cap_d'],
         'TR_DFALL equ %d' % T['d_fall'], 'TR_DFLOOR equ %d' % T['d_floor'],
         'TR_DD2 equ %d' % dd_at(2), 'TR_DD3 equ %d' % min(255, dd_at(3)),   # (28.19) the count draw's
         'TR_RENEW equ %d' % T['renew'], 'TR_NOCAP equ %d' % TR_NOCAP, 'TR_RECN equ %d' % T['tr_n'],
         'TR_REC equ 8', 'TR_CMASK equ %d' % gmask(CONTRA_ITEMS), 'TR_BIDD equ %d' % BID_D,
         'TR_SECSALT equ %d' % 0x5300, 'TR_SECST equ %d' % _G_SEC_STATION(),
         'R_NONE equ %d' % R_NONE, 'R_P equ %d' % R_P, 'R_R equ %d' % R_R, 'R_T equ %d' % R_T, 'R_D equ %d' % R_D,
         'R_N equ %d' % R_N, 'TR_CAPN equ %d' % T['cap_n'], 'TR_GCMASK equ %d' % ((0xFF << G_COLSH) & 0xFF),
         'TR_MKSALT equ %d' % MK_SALT, 'TR_NROCK equ %d' % len(PLANET_MAKES[0]),
         'TR_NWORLD equ %d' % len(PLANET_MAKES[1]), 'TR_RWORLD equ 30']
    assert T['stock_px'] == 7 and K_PORT == 2
    assert (R_NONE, R_P, R_R, R_T, R_D, R_N) == (0, 1, 2, 3, 4, 5)
    L.append('%macro TR_TABLES 0')
    L.append('tr_item: db %s' % ', '.join(str(it) for it in TRADE_GOODS))
    L.append('tr_val: dw %s' % ', '.join(str(good_value(it)) for it in TRADE_GOODS))
    L.append('tr_gnames: db %s' % ', '.join("'%s', 0" % ITEMS[it]['name'] for it in TRADE_GOODS))  # (C2: INTEL)
    L.append('tr_tlvl: db %s' % ', '.join(str(STN_NUM['level'][min(t, TIER_MAX)]) for t in range(8)))  # (C2)
    L.append('tr_fbmk: dw %s' % ', '.join(str(m) for m in fban))
    L.append('tr_kmk: dw %s' % ', '.join(str(gmask(KIND_MAKES.get(k, ()))) for k in range(4)))
    L.append('tr_law: db %s' % ', '.join(str(FAC_LAW.get(f, 0)) for f in range(8)))
    L.append('tr_bro: db %s' % ', '.join(str(x) for x in B['br_odds']))
    L.append('tr_brf: db %s' % ', '.join(str(B['br_fac'].get(f, 0) & 0xFF) for f in range(8)))
    # a role's ask, bid (% of VALUE; 0 none) and restock a lane, by role 0..5;
    # (28.17.4) a falling bid's fall and floor, WANTED's and NEEDED's (R_D, R_N)
    L.append('TR_HAGA equ %d' % HAG_ASK)         # (15.10.3) HAGGLER's ask and bid factors
    L.append('TR_HAGB equ %d' % HAG_BID)
    L.append('tr_ask: db %s' % ', '.join(str((ROLE_PCT.get(r, (0, 0))[0] or 0)) for r in range(6)))
    L.append('tr_bid: db %s' % ', '.join(str((ROLE_PCT.get(r, (0, 0))[1] or 0)) for r in range(6)))
    L.append('tr_rst: db %s' % ', '.join(str(T['restock'].get(r, 0)) for r in range(6)))
    L.append('tr_dflr: db %d, %d' % (T['d_floor'], T['n_floor']))
    assert T['d_fall'] == T['n_fall'] and R_N == R_D + 1
    # (28.18) a faction's MAKES (a plain station's list) and WANTS as masks
    # over the goods - every list read in the goods' index order - and the
    # settled planets' goods (run_mplan's bits: a ROCK's three, then a WORLD's)
    L.append('tr_fmk: dw %s' % ', '.join(str(gmask(FAC_MAKES.get(f, ()))) for f in range(8)))
    L.append('tr_fwm: dw %s' % ', '.join(str(gmask(FAC_WANTS.get(f, ()))) for f in range(8)))
    L.append('tr_plg: db %s' % ', '.join(str(gi[it]) for it in PLANET_GOODS))
    assert [list(PLANET_GOODS[:3]), list(PLANET_GOODS[3:])] == [sorted(PLANET_MAKES[c], key=TRADE_GOODS.index) for c in (0, 1)]
    # (28.11, C1) CONTRABAND: the fine's % and the dock's odds by law, a
    # class's stock utilities and hidden cell (the PRIESTHOLE's, hidden_of)
    L.append('tr_fine: db %s' % ', '.join(str(B['fine_pct'][max(l, 1)]) for l in range(4)))
    L.append('tr_dodd: db %s' % ', '.join(str(x) for x in B['dock_odds']))
    L.append('tr_cut: db %s' % ', '.join(str(CLASSES[k]['util'][j]) for k in range(8) for j in (0, 1)))
    L.append('tr_hid: db %s' % ', '.join(str(hidden_cell(k)) for k in range(8)))
    L.append('%endmacro')
    assert CLASS_N <= 8
    L += ['TR_SSTAND equ %d' % B['scan_stand'], 'TR_REPBAR equ %d' % REP_BAR_,
          'TR_PRH equ %d' % U_PRIESTHOLE, 'TR_FINEMAX equ %d' % FINE_MAX,
          # (28.12, C1) THE SURFACE MARKET: its stock, restock, cap; ASK_P, BID_T
          'TR_SFST equ %d' % SURF['stock'], 'TR_SFSX equ %d' % SURF['stock_x'],
          'TR_SFRS equ %d' % SURF['restock'], 'TR_SFCAP equ %d' % SURF['cap'],
          'TR_ASKP equ %d' % ASK_P, 'TR_BIDT equ %d' % BID_T,
          'TR_MGOODS equ %d' % gmask([it for it in MKT_GOODS if it not in CONTRA])]
    assert [it for it in MKT_GOODS if it not in CONTRA] == [it for it in TRADE_GOODS if it not in CONTRA]
    assert SURF['stock_x'] == 3 and SURF['renew'] == TRADE['renew']
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'rrtrtab.inc'), 'w') as f:
        f.write('\n'.join(L) + '\n')
    # rrsurft.inc (28.12.2): settled()'s numbers, for rrsurf.inc in NAV, SCR, STN
    import rrnav as N2
    S = ['; rrsurft.inc - generated by tools/rrship.py stn (REGULUS-SPEC 28.12.2). DO NOT EDIT.',
         'SF_KPLANET equ %d' % N2.K_PLANET, 'SF_KSTATION equ %d' % N2.K_STATION,
         'SF_IALAND equ %d' % N2.IA_LAND, 'SF_ODMKT equ %d' % STN_NUM['odds_market'],
         'SF_SALT equ %d' % ST_SALT, 'SF_ODDR equ %d' % SURF['settle_odds'][0],
         'SF_ODDW equ %d' % SURF['settle_odds'][1], 'SF_RWORLD equ 30', 'SF_RGIANT equ 80',
         'SF_MKSALT equ %d' % MK_SALT, 'SF_NROCK equ %d' % len(PLANET_MAKES[0]),       # (28.18.4: run_mplan's
         'SF_NWORLD equ %d' % len(PLANET_MAKES[1]), 'SF_GCMASK equ %d' % ((0xFF << G_COLSH) & 0xFF)]                                  # pick, NAV's fa_plan)
    assert planet_class(dict(r=29)) == 0 and planet_class(dict(r=30)) == 1 and planet_class(dict(r=80)) == 2
    assert SURF['settle_odds'][2] == 0
    with open(os.path.join(outdir, 'rrsurft.inc'), 'w') as f:
        f.write('\n'.join(S) + '\n')


def tradecheck(n=2000, red=None, quiet=False, policy_n=None, strict=False):
    """THE HOST CHECKS of trade, contraband and surface markets over
    galaxies 1..n (the policies over the first `policy_n`). `red` a rule
    to break - the check must then FAIL. -> (ok, the measured numbers)"""
    import rrgal as G_
    import rrnav as N_
    import rrenc as E_
    import rrtalk as T_
    bad = []
    M = {}
    red = red or ''
    rs = tuple(red.split(',')) if red else ()

    def chk(c, msg):
        if not c:
            bad.append(msg)

    _keep = (dict(BACKROOM), set(_SMUG_RED))
    if red == 'brlot0':
        BACKROOM['br_lot'] = 0
    if red == 'brsting0':
        BACKROOM['br_sting'] = (0,) + BACKROOM['br_sting'][1:]
    if red == 'lowoff':
        _SMUG_RED.add('lowoff')
    if red == 'nocap':
        _SMUG_RED.add('nocap')
    try:
        # --- 0. the static rules: the hidden cell, the tables
        chk(tuple(hidden_cell(k) for k in range(CLASS_N)) == HIDDEN_CELLS, 'hidden cells = 28.11.9')
        for k in range(CLASS_N):
            chk(not PANNIER_PMASK[k] >> hidden_cell(k) & 1 and CLASSES[k]['mask'] >> hidden_cell(k) & 1,
                '%s: the hidden cell a base cell, never a PANNIER one' % CLASS_NAMES[k])
        # the BACK ROOM's EV band, monotone, the sting's range (28.11.13)
        B = BACKROOM
        lo, hi = B['br_ev']
        ev = {}
        for law in range(4):
            for u in range(1, 6):
                for w in (False, True):
                    for need in (0, 5):
                        ev[(law, u, w, need)] = backroom_ev(law, u, w, need)
                s = br_sting_s(law, u, clamp=False)
                chk(B['sting_min'] <= s <= B['sting_max'], 'sting %d/256 at law %d lot %d inside %d..%d'
                    % (s, law, u, B['sting_min'], B['sting_max']))
                if u > 1:
                    chk(br_sting_s(law, u, False) > br_sting_s(law, u - 1, False),
                        'a bigger lot a bigger risk (law %d lot %d)' % (law, u))
        # (the owner's ruling, 2026-12-12) the EV, stings counted, is a
        # REPORTED number, not a rule - the 75% floor and the comparisons with
        # a DEMANDS sale are retired. What IS held: the back room is a WANTED
        # QUANTITY - a successful sale never pays under 100% of VALUE while
        # its need remains, and after BR_CAP units of need it is NOT BUYING
        # until the record renews
        M['br_ev'] = {(law, u): round(ev[(law, u, False, 0)]) for law in range(4) for u in (1, 5)}
        M['br_ev_stack'] = {(law, u): round(ev[(law, u, False, 5)]) for law in range(4) for u in (1, 5)}
        cap = 99 if 'nocap' in rs else B['br_cap']
        chk(B['br_pay'] - B['br_fall'] * (cap - 1) >= 100 and B['br_floor'] >= 100,
            'a back room pays %d%% at need %d, its last before NOT BUYING (100%% at least while '
            'it buys, the floor never reached)' % (B['br_pay'] - B['br_fall'] * (cap - 1), cap - 1))
        for w in (False, True):
            for need in range(cap):
                chk(br_bid_pct(need, w) >= 100, 'a back room pays %d%% at need %d' % (br_bid_pct(need, w), need))
        tb0 = trade_put(trade_new(), 5, 3, I_GIGGLEGAS, cap, 40)[0]
        chk(br_capleft(tb0, 5, 3, I_GIGGLEGAS, 40, cap) == 0 and B['br_cap'] <= 16,
            'the back room NOT BUYING after BR_CAP units of need (cap %d)' % cap)
        chk(br_capleft(tb0, 5, 3, I_GIGGLEGAS, 40 + 2, cap) == min(cap, TRADE['renew'] * 2),
            'the back room\'s need renews as a record (renew a lane)')
        # the sting's and the dock's counted shares: over (node, poi, jumps, net)
        # (20.14's counting: at one station, over POIs 0-7 and a whole cycle of
        # run_jumps << 3 the keys are every 16-bit word once, and in_hash is a
        # bijection - so the share is the odds EXACTLY; the first 64 jumps of
        # 32 nodes' 16 POIs, what play meets, are reported beside it)
        hs = [T_.in_hash(0x1234, k) >> 8 for k in range(0x10000)]
        for law in range(4):
            o = B['dock_odds'][law]
            for u in (1, 2, 3, 4, 5):
                S_ = br_sting_s(law, u)
                for net in (0, 3):
                    hits = sum(hs[sale_key(9, poi, j, net)] < S_ for poi in range(8) for j in range(8192))
                    chk(abs(hits / 65536 - S_ / 256) <= 1 / 256, 'sting share law %d lot %d: %.4f vs %d/256'
                        % (law, u, hits / 65536, S_))
                play = sum(hs[sale_key(nd_, poi, j, 0)] < S_ for nd_ in range(32) for poi in range(16)
                           for j in range(64))
                M.setdefault('sting_share', {})[(law, u)] = (round(hits / 65536 * 256, 2),
                                                             round(play / 32768 * 256, 1))
            hits = sum(dock_scanned(0x1234, 9, poi, j, law) for poi in range(8) for j in range(8192))
            chk(abs(hits / 65536 - o / 256) <= 1 / 256, 'dock share law %d: %.4f vs %d/256' % (law, hits / 65536, o))
            play = sum(hs[dock_key(nd_, poi, j)] < o for nd_ in range(32) for poi in range(16) for j in range(64))
            M.setdefault('dock_share', {})[law] = (round(hits / 65536 * 256, 2), round(play / 32768 * 256, 1))
            o5 = dock_odds(law, -5, F_FED)
            hits = sum(dock_scanned(0x1234, 9, poi, j, law, -5, F_FED) for poi in range(8) for j in range(8192))
            chk(abs(hits / 65536 - o5 / 256) <= 1 / 256 and o5 == (o + 5 * B['scan_stand'] if o else 0),
                'dock share at standing -5, law %d' % law)
        # the scan's standing floor (28.11.8)
        for st0 in range(-6, 16):
            s = st0
            for _ in range(10):
                s = scan_rep(s, 3, floor='nofloor' not in rs)
            chk(s > REP_BAR_, 'ten STRICT scans from %d leave the stations open (%d)' % (st0, s))
        # the hidden cell's skips: find, surrender, breach, pinch, lose
        for k in range(CLASS_N):
            hc = hidden_cell(k)

            def hid(arm):
                return None if 'skip' + arm in rs else hc
            h = [(0, 0)] * CELLS
            h[hc] = (I_GIGGLEGAS, 5)
            ut = (U_PRIESTHOLE, 0)
            chk(not contra_find(h, k, ut, F_FED, 3, skip=hid('find') is not None)[0],
                '%s: the find skips the hidden cell' % CLASS_NAMES[k])
            chk(contra_find(h, k, (0, 0), F_FED, 3)[1] == 5, 'without a PRIESTHOLE the find sees it')
            h2 = list(h)
            h2[hc] = (I_ORE, 7)
            chk(hold_surrender(h2, hidden=hid('surr'))[hc] == (I_ORE, 7), 'takecargo skips it')
            chk(hold_goods(h2, hidden=hid('surr')) is False, 'ifcargo does not see it')
            m = CLASSES[k]['mask']
            chk(all(breach_pick(m, 0, key, hidden=hid('breach')) != hc for key in range(64)),
                'a breach never takes it')
            chk(breach_pick(1 << hc, 0, 3, hidden=hid('breach')) is None, 'a breach with only it takes nothing')
            c = dict(hold=[(0, 0)] * hc + [(weapon_item(1), 1)] + [(0, 0)] * (CELLS - hc - 1),
                     arm=None, pstat=False, hidden=hid('pinch'))
            T_.pinch(c)
            chk(c['said'] == T_.NOLOSS, 'pinch skips it')
            c = dict(hold=h2, arm=None, credits=0, hidden=hid('lose'))
            T_.lose(c, I_ORE, 3)
            chk(c['said'] == T_.NOLOSS, 'lose skips it')
            # the back room's lot takes the hidden cell LAST (28.11.7)
            up = [c for c in range(hc + 1, CELLS) if PANNIER_PMASK[k] >> c & 1]
            if up:              # (a PANNIER cell past it: index order would take it first)
                h3 = list(h)
                h3[up[0]] = (I_GIGGLEGAS, 2)
                chk(lot_cell(h3, F_FED, 1, hc if 'skiplot' not in rs else None) == up[0],
                    '%s: the lot takes the hidden cell last' % CLASS_NAMES[k])
        # --- 1. the galaxies
        cnt = dict(nodes=0, mk=0, stations=0, banning=0, back=0, settled_w=0, land_w=0, settled_r=0,
                   land_r=0, surf=0, surf_nodes=0, giants=0, fk_ok=0, fk_n=0, r3max=0.0)
        br_by = {}
        roles_n = {}
        made_n = {}             # (28.18) market nodes by the distinct goods they make
        dem_n = [0, 0]          # ...the goods demanded, of them NEEDED
        settle_by = {}
        arr = {}
        for gseed in range(1, n + 1):
            gt = gal_trade(gseed, rs)
            for t in gt['nodes']:
                cnt['nodes'] += 1
                mk = [s for s in t['stations'] if s['market']]
                if mk:
                    cnt['mk'] += 1
                for s in t['stations']:
                    cnt['fk_n'] += 1
                    cnt['fk_ok'] += s['fac_key'] == s['faction']
                    if fac_bans(s['faction']):
                        cnt['banning'] += 1
                        th = B['br_odds'][t['law']] + B['br_fac'].get(s['faction'], 0)
                        e = br_by.setdefault(th, [0, 0])
                        e[0] += 1
                        e[1] += s['back']
                    else:
                        chk(not s['back'], 'no back room at a station that bans nothing')
                # rule 3 over thirteen goods, the surface markets counted
                for it in TRADE_GOODS:
                    gap = rule3_gap(t, it)
                    if gap is not None:
                        bd = rule3_bound(it, t['level'])
                        cnt['r3max'] = max(cnt['r3max'], (gap - 1) * 10000 / good_value(it) / t['level'])
                        chk(gap <= bd, 'rule 3: galaxy %d node %d %s gap %d > %d'
                            % (gseed, t['node'], good_row(it)['name'], gap, bd))
                chk(not set(t['demands']) & set(t['produces']), 'galaxy %d node %d WANTS what it makes'
                    % (gseed, t['node']))
                chk(set(t['needed']) <= set(t['demands']) and not set(t['needed']) & set(t['back']),
                    'galaxy %d node %d NEEDS a good a backward neighbour makes' % (gseed, t['node']))
                for s in mk:
                    for it in TRADE_GOODS:
                        r = good_role(t, s['k'], it)
                        st = t['stock'][(s['k'], it)]
                        roles_n[r] = roles_n.get(r, 0) + 1
                        if it in t['demands'] and r not in (R_D, R_N):
                            chk(not st, 'a DEMANDS node\'s other station stocks it')
                        if bans(s['faction'], it):
                            chk(r == R_NONE and not st, 'an open market for contraband at a banning station')
                        else:
                            chk(r in (R_P, R_R, R_T, R_D, R_N), 'a market station without a role for a good')
                        if r == R_R:
                            chk(s['near'] and s['nearg'] == it and s['mk'] != it,
                                'galaxy %d node %d: MADE NEARBY %s at a station not beside a settlement that '
                                'makes it' % (gseed, t['node'], good_row(it)['name']))
                        if r == R_P or s['mk'] == it:
                            chk(s['mk'] == it and r == R_P, 'galaxy %d node %d: MADE HERE %s where the station '
                                'does not make it, or not where it does' % (gseed, t['node'], good_row(it)['name']))
                        if r == R_N:
                            chk(it in t['needed'], 'NEEDED a good the node does not need')
                        if it in CONTRA:
                            chk(r not in (R_D, R_N), 'no open DEMANDS for contraband')
                            if any(x['back'] and bans(x['faction'], it) for x in t['stations']):
                                chk(r not in (R_P, R_R) and not st, 'galaxy %d node %d: a source beside a back '
                                    'room buying %s' % (gseed, t['node'], good_row(it)['name']))
                # the surface markets (28.12)
                for i, p in enumerate(t['sy']['pois']):
                    if p['kind'] != N_K_PLANET:
                        continue
                    pc = planet_class(p)
                    se = settled(t, i)
                    if pc == 2:
                        cnt['giants'] += 1
                        chk(not se, 'no giant settled')
                    if p['ia'] == N_.IA_LAND and mk:
                        e = settle_by.setdefault(pc, [0, 0])
                        e[0] += 1
                        e[1] += se
                    if not mk:
                        chk(not se, 'no settled planet in a node without a market')
                    off = N_.offer_text(p, settled=se if 'offeroff' not in rs else None)
                    chk(off.startswith('ENTER:LAND') == bool(se), 'LAND offered at a settled planet and '
                        'no other (galaxy %d node %d POI %d)' % (gseed, t['node'], i))
                    vb = E_.place_verb(p, se)
                    hit, _ = E_.arrival_roll(gseed, t['node'], i, p, verb=vb)
                    e = arr.setdefault(vb, [0, 0])
                    e[0] += 1
                    e[1] += hit
                    v = E_.odds(p, verb=vb)
                    chk(v == (E_.ODDS_SOMETHING if se or pc == 2 else E_.ODDS_NOTHING),
                        'a settled planet and a giant SOMETHING TO DO, any other planet NOTHING')
                made_n[len(t['produces'])] = made_n.get(len(t['produces']), 0) + bool(mk)
                dem_n[0] += len(t['demands'])
                dem_n[1] += len(t['needed'])
                for m in t['surface']:
                    cnt['surf'] += 1
                    own = planet_make(planet_class(t['sy']['pois'][m['poi']]), G_.mix(t['sy']['seed'], m['poi']))
                    chk(m['sells'] == ([own] if own in t['pmade'] else []) and
                        all(it in t['produces'] and not bans(t['nd']['faction'], it) for it in m['sells']),
                        'a surface market sells its own good alone, when made (28.18)')
                    w = m['wants']
                    chk(w is None or (w not in t['produces'] and w not in t['demands']
                                      and not bans(t['nd']['faction'], w)), 'the wanted good')
                    chk(m['rec']['svc'] & (SVC_REPAIR | SVC_REARM | SVC_JFUEL | SVC_OUTFIT)
                        == (SVC_REPAIR | SVC_REARM | SVC_JFUEL | SVC_OUTFIT) and not m['rec']['svc'] & SVC_MARKET,
                        'MARKET alone')
                cnt['surf_nodes'] += bool(t['surface'])
            if bad and len(bad) > 40:
                break
        for th, (tot, hit) in sorted(br_by.items()):
            if tot >= 400:
                chk(abs(hit / tot - th / 256) <= 2 / 256 + 2.5 * (0.25 / tot) ** 0.5,
                    'back room share %.3f vs %d/256 (%d stations)' % (hit / tot, th, tot))
        M['br_share'] = {th: (round(hit / tot * 256, 1), tot) for th, (tot, hit) in sorted(br_by.items())}
        for pc, (tot, hit) in sorted(settle_by.items()):
            o = SURF['settle_odds'][pc]
            chk(abs(hit / tot - o / 256) <= 2 / 256 + 2.5 * (0.25 / tot) ** 0.5,
                'settled share class %d %.3f vs %d/256' % (pc, hit / tot, o))
        M['settled'] = {('ROCK', 'WORLD')[pc]: (round(hit / tot * 256, 1), tot) for pc, (tot, hit) in
                        sorted(settle_by.items())}
        for vb, (tot, hit) in sorted(arr.items()):
            o = E_.ODDS_SOMETHING if vb else E_.ODDS_NOTHING
            chk(abs(hit / tot - o / 256) <= 1 / 256 + 2.5 * (0.25 / tot) ** 0.5,
                'arrival share %.4f vs %d/256' % (hit / tot, o))
        M['arrival'] = {('SOMETHING' if vb else 'NOTHING'): (round(hit / tot * 256, 1), tot)
                        for vb, (tot, hit) in sorted(arr.items())}
        tot = sum(v for r, v in roles_n.items() if r)
        M['role_share'] = {ROLE_SAY[r] or 'BANNED': round(100 * v / max(1, tot), 2) if r else v
                           for r, v in sorted(roles_n.items())}
        M['made_goods'] = {k: round(100 * v / max(1, cnt['mk']), 1) for k, v in sorted(made_n.items()) if v}
        M['made_mean'] = round(sum(k * v for k, v in made_n.items()) / max(1, cnt['mk']), 2)
        M['demanded'] = (dem_n[0], 'WANTED %.1f%%' % (100 - 100 * dem_n[1] / max(1, dem_n[0])),
                         'NEEDED %.1f%%' % (100 * dem_n[1] / max(1, dem_n[0])))
        M['surface_a_node'] = round(cnt['surf'] / max(1, cnt['mk']), 2)
        M['surface_nodes'] = round(cnt['surf_nodes'] / max(1, cnt['mk']), 3)
        M['fac_key'] = (cnt['fk_ok'], cnt['fk_n'])
        M['rule3_max_points'] = round(cnt['r3max'] * 1, 2)
        chk(cnt['fk_ok'] == cnt['fk_n'], 'station_faction regenerates the generator\'s faction')
        # --- 2. the policies (the first policy_n galaxies): a WREN and an
        # ATLAS with a purse of POLICY_CR, every lane's fuel paid (C0's
        # stand-in for B0's lane_cost)
        pn = policy_n or min(n, 200)
        bands = {(c, b): [] for c in POLICY_CLS for b in ('early', 'mid', 'late')}
        stay_bad, drops, writes, unrec = 0, 0, 0, 0
        smug = {(h, m): [] for h in (False, True) for m in ('single', 'whole')}
        smb = {(h, b): [] for h in (False, True) for b in ('early', 'mid', 'late')}
        lowbad = 0

        def band(tier):
            return 'early' if tier <= TRADE['early'] else 'late' if tier >= TRADE['late'] else 'mid'
        hauls = {h: [] for h in range(4)}
        held = {h: [] for h in range(4)}
        heldb = {}
        hold_tot = [0, 0]
        for gseed in range(1, pn + 1):
            gt = gal_trade(gseed, rs)
            if gseed <= max(1, pn // 4):        # (28.17.7: the haul table, a quarter of them)
                for h, v in haul_table(gt, red=rs).items():
                    hauls[h] += v
            hr, emp, ef = trader_hold_run(gseed, gt=gt, red=rs, credits=POLICY_CR)
            for h, v, tier in hr:
                held[h].append(v)
                heldb.setdefault((h, band(tier)), []).append(v)
            hr = [(h, v) for h, v, _ in hr]
            hold_tot[0] += sum(v for _, v in hr) - ef
            hold_tot[1] += sum(h for h, _ in hr) + emp
            for c in POLICY_CLS:
                rows, d, w, u = trader_run(gseed, gt=gt, red=rs, cls=c, credits=POLICY_CR)
                drops, writes, unrec = drops + d, writes + w, unrec + u
                for tier, cr in rows:
                    bands[(c, band(tier))].append(cr)
            for t in gt['nodes']:
                made, bound = stay_run(t, red=rs)
                if made > bound:
                    stay_bad += 1
            for h in (False, True):
                for m in ('single', 'whole'):
                    rows, lb = smuggler_run(gseed, hidden=h, mode=m, gt=gt, red=rs, credits=POLICY_CR)
                    lowbad += lb
                    smug[(h, m)] += [cr for _, cr in rows]
                    if m == 'single':
                        for tier, cr in rows:
                            smb[(h, band(tier))].append(cr)
        M['trader'] = {(CLASS_NAMES[c], b): (round(sum(v) / max(1, len(v))), len(v))
                       for (c, b), v in bands.items()}
        M['haul_table'] = {h: (round(sum(v) / max(1, len(v))), round(100 * sum(x > 0 for x in v) / max(1, len(v))),
                               len(v)) for h, v in hauls.items()}
        M['hold_trader'] = {h: (round(sum(v) / max(1, len(v)) / max(1, h)), len(v)) for h, v in held.items()}
        M['hold_trader_lane'] = round(hold_tot[0] / max(1, hold_tot[1]))
        M['hold_trader_band'] = {(h, b): (round(sum(v) / max(1, len(v)) / max(1, h)), len(v))
                                 for (h, b), v in sorted(heldb.items())}
        hh = M['hold_trader']
        chk(hh[1][0] < hh[2][0], 'the holding trader\'s CR a lane rises from 1 lane held to 2 (%d, %d)'
            % (hh[1][0], hh[2][0]))
        for c in POLICY_CLS:
            for b, (lo_, hi_) in (('early', TRADE['target'][0]), ('late', TRADE['target'][1])):
                M.setdefault('trader_in_target', {})[(CLASS_NAMES[c], b)] = \
                    lo_ <= M['trader'][(CLASS_NAMES[c], b)][0] <= hi_
        M['drops'] = (unrec, drops, writes)
        chk(writes and 100 * unrec <= TRADE['tr_drop_max'] * writes,
            'unrecovered drops %d of %d records written over %d%%' % (unrec, writes, TRADE['tr_drop_max']))
        chk(not stay_bad, 'the STAY policy earns no more than STOCK_P x (BID_T - ASK_P) (%d nodes over)'
            % stay_bad)
        chk(not lowbad, 'LYING LOW: a stung back room traded again (%d)' % lowbad)
        M['smuggler'] = {('hidden' if h else 'open', m): round(sum(v) / max(1, len(v)))
                         for (h, m), v in smug.items()}
        M['smuggler_band'] = {('hidden' if h else 'open', b): (round(sum(v) / max(1, len(v))), len(v))
                              for (h, b), v in smb.items()}
        M['smuggle_in_target'] = {b: lo_ <= M['smuggler_band'][('hidden', b)][0] <= hi_ for b, (lo_, hi_) in
                                  (('early', B['smuggle'][0]), ('late', B['smuggle'][1]))}
        M['smuggle_ev'] = {(LAW_WORDS[law], 'hidden' if h else 'open', m): round(smuggle_ev(law, h, m), 1)
                           for law in range(4) for h in (False, True) for m in ('single', 'whole')}
        chk(smuggle_ev(3, False, 'single') < 0 and smuggle_ev(3, False, 'whole') < 0,
            'unhidden into STRICT loses on average')
        chk(smuggle_ev(3, True, 'single') > 0, 'hidden into STRICT pays')
        chk(smuggle_ev(1, False, 'single') > 0, 'unhidden into LAX pays')
        if strict:
            chk(all(M['trader_in_target'].values()), 'TRADE_TARGET (the balance pass\'s acceptance)')
            chk(all(M['smuggle_in_target'].values()), 'SMUGGLE_TARGET (the balance pass\'s acceptance)')
    finally:
        BACKROOM.clear()
        BACKROOM.update(_keep[0])
        _SMUG_RED.clear()
        _SMUG_RED.update(_keep[1])
    if not quiet:
        for b in bad[:20]:
            print('  FAIL', b)
    return not bad, M


trade_check = tradecheck  # (28's header's name)


# ('noexclude' retired with 28.17: DEMANDS excludes PRODUCES alone, and the
# tables already keep a faction's WANTS off its own MAKES - asserted at
# FAC_WANTS - so breaking the exclusion changes nothing to catch)
TRADE_REDS = ('needback', 'nearany', 'mkown', 'surfsell', 'dstock', 'legal', 'brexcl', 'surfask', 'surfbid', 'offeroff', 'brlot0',
              'brsting0', 'nofloor', 'skipfind', 'skipsurr', 'skipbreach', 'skippinch', 'skiplose', 'skiplot',
              'trn1', 'lowoff', 'nocap')


# ---------------------------------------------------------------------------
# the selfcheck
# ---------------------------------------------------------------------------


def _var_seed(it, want):
    """a station seed whose draw gives item `it` the variation `want`
    (item_price's -vary..+vary), or None"""
    vr = STN_NUM['vary']
    for sd in range(0x10000):
        _, d = _lcg((sd ^ (it * 40503)) & 0xFFFF)
        if ((d * (2 * vr + 1)) >> 8) - vr == want:
            return sd
    return None


def price_cross():
    """(REGULUS-SPEC 19.18.16.2, the owner 2026-12-16: "they should never
    cross") EVERY EQUIPMENT ITEM's dearest SALE anywhere against its
    cheapest BUY anywhere: the buy over every tier's level, every docking
    standing (REP_BAR + 1..REP_MAX, rrmsn.price_level) and the variation's
    both ends, HAGGLER or not (a trade good's perk: it touches neither);
    the sale over the same and at a TANKER; an instance's half-ladder
    against the ladder bought at the cheapest level. -> (rows, bad): rows
    [(item, min buy, max sell)], bad the rows (and the ladder) where the
    sale reaches the buy."""
    import rrmsn as M_
    vr = STN_NUM['vary']
    lvls = sorted({M_.price_level(STN_NUM['level'][t], sv) for t in range(TIER_MAX + 1)
                   for sv in range(M_.REP_BAR + 1, M_.REP_MAX + 1)})
    rows, bad = [], []
    for it in range(I_EQ0, I_EQ1):
        sds = [x for x in (_var_seed(it, -vr), _var_seed(it, vr)) if x is not None]
        buy = min(item_price(dict(seed=sd, level=lv), it) for sd in sds for lv in lvls)
        sts = [dict(seed=sd, level=lv, band=sv >> 2) for sd in sds for lv in (lvls[0], lvls[-1])
               for sv in range(M_.REP_BAR + 1, M_.REP_MAX + 1)]
        sts += [dict(seed=sd, level=lvls[-1], tanker=True) for sd in sds]
        sell = max(sell_price(st, it) for st in sts)
        rows.append((it, buy, sell))
        if sell >= buy and ITEMS[it]['value']:
            bad.append((ITEMS[it]['name'], buy, sell))
    lad = sum(UP_PRICE)                 # (an instance: half its ladder paid -
    paid = sum(up_price(dict(level=lvls[0]), g) for g in range(1, UP_GRADE_MAX + 1))
    top = STN_NUM['sell_eq'] + STN_NUM['sell_eqk'] * (M_.REP_MAX >> 2)
    if (lad // 2) * max(top, FUEL['tanker_sell']) // 100 >= paid:  # the ladder bought
        bad.append(('LADDER', paid, lad // 2 * top // 100))       # at the cheapest)
    return rows, bad


def perks_selfcheck():
    """(REGULUS-SPEC 15.10.6) EVERY PERK AND UPGRADE CHANGES WHAT IT SAYS: each
    check is `seen(on)` - the effect measured with the perk or upgrade and
    without - and must hold with it and FAIL without it (the red arm: the
    perk off). Then the guest's constants (rrabi.inc's RRPB_*/RRPM_*,
    RRPU_*, RR_JRUNMAX) equal the catalogue's, and the tanks' rules hold.
    -> the failures"""
    import rrgal as G_
    import rrmsn as M_
    bad = []
    m0 = meta_new()

    def mp(upf=0, jt=0):
        return dict(m0, store=bytes([jt, upf]) + bytes(m0['store'][2:]))

    def terms(picks, upf=0, cls=WREN, bg=0, jt=0):
        return run_start_terms(cls, bg, mp(upf, jt), picks, home_fac=3)

    def runb(on_bits, upf=0):
        b = bytearray(new_run(WREN, 0, 0x2A17)[1])
        o = run3_at('run_perks')
        b[o], b[o + 1], b[o + 2] = on_bits & 255, on_bits >> 8, upf
        return b
    P = lambda k: k + 1                 # a pick: the perk's number + 1
    g = G_.galaxy(0x2A17) if hasattr(G_, 'galaxy') else None
    st = S.new_system('fighter', 1)
    st.P = [0, 0, 3000 << 8]
    st.pspeed = 2000
    cases = [
        ('RESERVE CAN: 1 jump fuel', lambda on: terms([P(PK_CAN)] if on else [])['jfuel'] == 1),
        ('RESERVE II: 2 with the perk', lambda on: terms([P(PK_CAN)], UPF_CAN2 if on else 0)['jfuel'] == 2),
        ('HAGGLER: the ask 90%%, the bid 110%%', lambda on: hag_pct(100, 0, on) == 90 and hag_pct(100, 1, on) == 110),
        ('NEST EGG: +300', lambda on: terms([P(PK_EGG)] if on else [])['credits'] == BACKGROUNDS[0]['credits'] + 300),
        ('SMUGGLER: the scan and the sting halved', lambda on: dock_odds(3, 0, 0, on) == BACKROOM['dock_odds'][3] >> 1
         and br_sting_s(3, 1, smug=on) == br_sting_s(3, 1) >> 1),
        ('PORT FRIENDS: +4 with the pilot\'s faction (VANCE: the home\'s)',
         lambda on: terms([P(PK_FRIEND)] if on else [], bg=0)['stand'] == (3, 4)
         and terms([P(PK_FRIEND)] if on else [], bg=1)['stand'] == (PILOT_FAC[1], 4)),
        ('CONTRACTOR: the pay x 5/4', lambda on: M_.pay(256, 0, 4, con=on) == 8 * (M_.PAY_R + 4) * 5 // 4),
        ('WIDE HOLD: a PANNIER fitted', lambda on: U_PANNIER in terms([P(PK_HOLD)] if on else [])['utils']),
        ('HARDPOINT: a WREN\'s second slot', lambda on: uslots_of(WREN, on) == 2 and util_ok(WREN, 1, U_HUSH, on)),
        ('HARDPOINT: BRAKA\'s QUIVER and a PANNIER on a WREN',
         lambda on: terms([P(PK_HOLD)] + ([P(PK_SPARE)] if on else []), bg=1)['utils'] == [U_QUIVER, U_PANNIER]),
        ('KEEPSAKE: the EFFECTS x 140/100', lambda on: G_.award_pcts(runb(1 << PK_KEEP if on else 0))[0] == EFX_KEEP),
        ('MEMORIAL I: +10%%', lambda on: G_.award_pcts(runb(0, UPF_MEM1 if on else 0))[1] == 110),
        ('MEMORIAL II: +20%% over I', lambda on: G_.award_pcts(runb(0, UPF_MEM1 | (UPF_MEM2 if on else 0)))[1] == 120),
        ('FUEL ATLAS: a fuel node reads truer', lambda on: (G_.atlas_fuel(40, True) if on else 40) == 55
         and (G_.atlas_fuel(40, False) if on else 40) == 30),
        ('STARTER PURSE: +250', lambda on: terms([], UPF_PURSE if on else 0)['credits'] == BACKGROUNDS[0]['credits'] + 250),
        ('JUMP TANK III: +3 units', lambda on: jtank_of(WREN, meta_jtank(mp(jt=3 if on else 0))) == JTANK[WREN] + 3),
    ]

    def jink(on):
        st.etier = 7
        base = S.tier_skill(7)[1]
        st.pstat.profile = S.PSP_JINK if on else 0
        a = S.evade_ch(st, 0)
        st.pstat.profile = 0
        b = S.evade_ch(st, 0)
        return a > b and a - base == (b - base) << S.JINK_SH
    cases.append(('JINK: the evasion term x 4', jink))

    def abandon(on):
        g, _b, _r = G_.new_run(0x2A17)
        f = g['nodes'][g['home']]['faction']
        r = M_.Run(g, 0x2A17, [])
        r.con = on
        r.m[0 * M_.ML_SIZE + M_.ML_SET] = 1
        r.m[0 * M_.ML_SIZE + M_.ML_GNODE] = g['home']
        r.abandon(0)
        return M_.stand(r.m, f) == CON_ABANDON and not M_.active(r.m, 0)
    cases.append(('CONTRACTOR: an ABANDON costs the giver 1 standing', abandon))

    def chart(on):                      # (25.2.1) ISKRA's map, at NEW RUN's home
        g, b, _r = new_run(WREN, CHART_BG if on else 0, 0x2A17)
        b2, owed = chart_ahead(b, g['home'])
        ia = G_.run_at('run_intel')
        nb = g['nodes'][g['home']]['nb']
        return (owed and bool(nb) and all(b2[ia + j] == G_.IN_STATS | G_.IN_PRICES | G_.IN_PEND for j in nb)
                and all(b2[ia + j] == b[ia + j] for j in range(32) if j not in nb))
    cases.append(("ISKRA'S MAP: the home's neighbours charted", chart))

    def oda(on):                        # (25.2.2) ODA's GLEANER: fitted first, salvage +64
        t = terms([P(PK_HOLD)], bg=2 if on else 0)
        return (t['utils'][0] == U_GLEANER and util_terms(WREN, t['utils'])['salvage']
                == CLASSES[WREN]['salvage'] + UTILITIES[U_GLEANER]['terms']['salvage'])
    cases.append(("ODA'S GLEANER: fitted before a perk, salvage +64", oda))
    for name, seen in cases:
        try:
            ok_on, ok_off = seen(True), seen(False)
        except Exception as ex:                             # noqa: BLE001
            bad.append('%s: %r' % (name, ex))
            continue
        if not ok_on:
            bad.append('%s: not seen' % name)
        if ok_off:
            bad.append('%s: seen with it OFF (the red arm)' % name)
    # the slots and the levels
    m = dict(mp(), perks_owned=(1 << PERK_N) - 1)
    for i in cat_page(CK_UPG):
        m, why = cat_buy(dict(m, pts=99999), i)
        if why:
            bad.append('%s: could not be bought after its prerequisite (%d)' % (CATALOGUE[i]['name'], why))
    if not m or meta_pslots(m) != PERK_SLOTS_MAX or meta_jtank(m) != JTANK_LEVELS:
        bad.append('every upgrade bought: three perk slots, tank level 3')
    if run_start_terms(WREN, 3, m, [])['perks'][3] != JTANK_RUNMAX:
        bad.append('MOREL on JUMP TANK III: the run level 4 (RR_JRUNMAX)')
    if jtank_of(WREN, 9) != JTANK[WREN] + JTANK_RUNMAX:
        bad.append('jtank_of fences the level at JTANK_RUNMAX as RR_JTANK does')
    if G_.RP_TANK != JTANK[WREN]:
        bad.append('rrgal RP_TANK is the WREN\'s tank (27.6: the repair walks it)')
    if FUEL['perk_jfuel'] + 1 > min(JTANK):
        bad.append('RESERVE II\'s start fits every tank')
    # (15.10.5) the guest's constants
    import re as re_
    K = {}
    for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'apps', 'regulus',
                                  'rrabi.inc'), encoding='utf-8'):
        mm = re_.match(r'^(RRP[BMU]_\w+|RR_JRUNMAX|RRRN_PERKS)\s+equ\s+([0-9A-Fa-f]+)(h?)\b', line)
        if mm:
            K[mm.group(1)] = int(mm.group(2), 16 if mm.group(3) else 10)
    for nm, k in (('HAG', PK_HAG), ('SMUG', PK_SMUG), ('CON', PK_CON), ('SPARE', PK_SPARE),
                  ('KEEP', PK_KEEP), ('JINK', PK_JINK)):
        if (K.get('RRPB_' + nm), K.get('RRPM_' + nm)) != (k >> 3, 1 << (k & 7)):
            bad.append('rrabi.inc RRPB_/RRPM_%s: not perk %d\'s bit' % (nm, k))
    for nm, f in (('PURSE', UPF_PURSE), ('CAN2', UPF_CAN2), ('MEM1', UPF_MEM1), ('MEM2', UPF_MEM2),
                  ('ATLAS', UPF_ATLAS)):
        if K.get('RRPU_' + nm) != f:
            bad.append('rrabi.inc RRPU_%s != UPF_%s' % (nm, nm))
    if K.get('RR_JRUNMAX') != JTANK_RUNMAX or K.get('RRRN_PERKS') != run3_at('run_perks'):
        bad.append('rrabi.inc RR_JRUNMAX / RRRN_PERKS')
    if (M_.CON_PAY, M_.CON_ABANDON) != (CON_PAY, CON_ABANDON):
        bad.append('rrmsn CON_PAY / CON_ABANDON are rrship\'s')
    # the fence: a WREN's second utility only with HARDPOINT
    def fenced(on):
        r = runb(1 << PK_SPARE if on else 0)
        sh = ship_unpack(r[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE])
        sh['util'] = [0, U_HUSH]
        r[run3_at('run_ship'):run3_at('run_ship') + SHIP_SIZE] = ship_pack(sh)
        fl, = struct.unpack_from('<H', r, run3_at('run_flags'))
        return run_ok(bytes(r[:RUN_SAVED]), m0, SS_LIVE if fl & RUNF_ALIVE else SS_FRESH)
    if not fenced(True) or fenced(False):
        bad.append('the fence: a WREN\'s second utility exactly with HARDPOINT')
    return bad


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
    # (19.4.1) PANNIER's two cells are the art's, outside the class's own,
    # and refused where there are none; the hold reads them only when fitted
    check(PANNIER_PMASK == [A.pannier_mask(c[0]) for c in A.CLASSES], 'PANNIER_PMASK is not rrshipart.PANNIER\'s')
    for k, c in enumerate(CLASSES):
        pm = PANNIER_PMASK[k]
        check(pm & c['mask'] == 0 and bin(pm).count('1') in (0, 2), '%s: PANNIER\'s cells' % c['name'])
        check(util_ok(k, c['uslots'] - 1, U_PANNIER) == bool(pm), '%s: PANNIER fits where it has no room' % c['name'])
        check(hold_mask(k, (U_PANNIER, 0)) == c['mask'] | pm and hold_mask(k, (0, 0)) == c['mask'],
              '%s: hold_mask' % c['name'])
    check([CLASS_NAMES[k] for k in range(CLASS_N) if not PANNIER_PMASK[k]] == ['ATLAS'],
          'the classes that refuse a PANNIER moved')
    check(util_terms(KITE, [U_PANNIER, 0])['cells'] == 2 and util_terms(MAGPIE, [U_PANNIER, 0])['cells'] == 2,
          'PANNIER is TWO more cells')
    check((A.AREA['cga']['w'], A.AREA['cga']['h']) == VIEW_GRID['lo'] and
          (A.AREA['herc']['w'], A.AREA['herc']['h']) == VIEW_GRID['herc'] and A.MIN_PITCH == (CELL_W, CELL_H),
          'the grid areas are not the art\'s')
    # 2. CORSAIR is today's player fighter but its armour (REGULUS-SHIPS-PLAN 3.2)
    s, f = stat_of(derive(CORSAIR)), S.SHIPS['fighter']
    for k in ('speed_max', 'rev_max', 'accel', 'turn_k', 'shield_max', 'shield_delay',
              'hull_max', 'energy_max', 'plant', 'hit_radius', 'bump', 'model', 'drive'):
        check(getattr(s, k) == f[k], 'CORSAIR %s %d, today\'s fighter %d' % (k, getattr(s, k), f[k]))
    # (RR_SIMVER 80, 26.16.2) ...but its turn, x0.92 the fighter's 171
    check(s.turn_rate == f['turn_rate'] * 92 // 100, 'CORSAIR turn_rate %d' % s.turn_rate)
    # ...but its flares, which plan 10.3 sized for four fights (RR_ABI 67, A3)
    check([c['flares'] for c in CLASSES] == [4, 6, 4, 5, 5, 12, 8, 4],
          'the classes\' flares are not plan 10.3\'s')
    # ...and its mounts are FLINT + RATE 1 + RANGE 1 and LURCHER x3 (plan
    # 9.3, RR_ABI 53): today's fighter's numbers but FLINT's energy (9, was
    # 8) and area (14, was 16) - the re-fit, on purpose; the LURCHER the
    # missile as RR_SIMVER 79 retuned it (60 a hit, was 40: S.MISSILE)
    check([(w.dmg, w.cool, w.energy, w.range, w.ammo, w.area) for w in s.w] ==
          [(2, 12, 9, 22, 0, 14), (S.MISSILE['dmg'], 36, 0, 32, 3, S.LOCK_T)]
          and S.MISSILE['dmg'] == 60, 'CORSAIR\'s mounts')
    check([(w['dmg'], w['cool'], w['range'], w['ammo']) for w in f['w']] ==
          [(w.dmg, w.cool, w.range, w.ammo) for w in s.w], 'CORSAIR\'s mounts are not today\'s fighter\'s')
    # 2a. THE ARMS (REGULUS-SPEC 12.7, RR_ABI 53). The three that existed are
    # ROWS of the table, byte for byte the records that flew before them:
    # FLINT the WREN's beam, SAKER the MASTIFF's bolt (its fuse BOLT_FUSE),
    # LURCHER the missile (its lock LOCK_T, its turn MSL_TURN)
    check(weapon_rec(W_FLINT) == S.W(S.WK_BEAM, 2, 14, 9, 20, area=14), 'FLINT is not the WREN\'s beam')
    # (RR_SIMVER 81, 12.7.5.4: SAKER is THE FAST BOLT now - 26/24, 48 hu a
    # tick, fuse 24 - and the gunship's old bolt is the ENEMIES' SAKER base,
    # _SKR0, kept at RR_SIMVER 80's numbers)
    check(weapon_rec(W_SAKER) == S.W(S.WK_BOLT, 26, 24, 18, 40, 48, 150, 5, area=24),
          'SAKER is not RR_SIMVER 81\'s fast bolt')
    check(weapon_rec(W_SAKER, over=dict(_SKR0, dmg=18, cool=24)) == S.SHIPS['gunship']['w'][0],
          'the enemies\' SAKER base (_SKR0) is not the gunship\'s bolt')
    check(weapon_rec(W_LURCHER) == S.MISSILE, 'LURCHER is not the missile')
    check(W_N - 1 == 18 and U_N - 1 == 17, 'eighteen weapons and seventeen utilities')
    check(len({r['name'] for r in WEAPONS[1:]}) == 18 and len({r['label'] for r in WEAPONS[1:]}) == 18
          and len({u['label'] for u in UTILITIES[1:]}) == 17, 'names and labels unique')
    for i, r in enumerate(WEAPONS[1:], 1):
        w, f_ = r['rec'], r['form']
        k = S.wk(w)
        check(len(r['name']) <= 10 and len(r['label']) == 3 and 0 <= r['size'] <= SZ_H,
              '%s: name, label, size' % r['name'])
        check(k == {WT_BEAM: S.WK_BEAM, WT_GUN: S.WK_BEAM, WT_BOLT: S.WK_BOLT, WT_MSL: S.WK_MSL,
                    WT_AUTO: S.WK_NONE}[f_] and bool(w['kind'] & S.WK_GUN) == (f_ == WT_GUN),
              '%s: its form is not its engine kind' % r['name'])
        check(w['ammo'] == r['rack'] and (r['rack'] > 0) == (f_ in (WT_GUN, WT_MSL)),
              '%s: rounds are a gun\'s and a missile\'s' % r['name'])
        check(k != S.WK_MSL or (w['area'] and w['lead'] >> 4 and not w['life'] & 1 and w['speed'] < 128),
              '%s: a missile needs a lock, a turn and an even life' % r['name'])
        check(k != S.WK_BOLT or (w['area'] and w['speed'] <= 64), '%s: a bolt\'s fuse and speed' % r['name'])
        check(f_ == WT_AUTO or weapon_item(i), '%s: no item' % r['name'])
    check(sum(1 for r in WEAPONS[1:] if r['flags'] & WF_GAUGE) == 3, 'the three gauge weapons')
    # the upgrades: each does what plan 4.1 says, and FOCUS stops at 2
    fl = WEAPONS[W_FLINT]['rec']
    check(weapon_rec(W_FLINT, (up(UP_RATE, 1), up(UP_RANGE, 1)))['cool'] == 12
          and weapon_rec(W_FLINT, (up(UP_RANGE, 1), 0))['range'] == 22
          and weapon_rec(W_FLINT, (up(UP_POWER, 3), 0))['dmg'] == fl['dmg'] + 3     # (the minimum step)
          and weapon_rec(W_SAKER, (up(UP_POWER, 3), 0))['dmg'] == 26 + 3 * 15     # (its pstep, RR_SIMVER 81)
          and weapon_rec(W_FLINT, (up(UP_FOCUS, 2), 0))['area'] == 22
          and weapon_rec(W_THRESHER, (up(UP_PIERCE, 2), 0))['pierce'] == 96
          and weapon_rec(W_THRESHER, (up(UP_SHIELDB, 1), 0))['split'] == 0x02
          and weapon_rec(W_LURCHER, (up(UP_SEEKER, 3), 0))['area'] == S.LOCK_T // 4
          and weapon_rec(W_VIGIL, (up(UP_COOLANT, 2), 0))['lead'] == WEAPONS[W_VIGIL]['rec']['lead'] - 2,
          'the upgrades\' rules')
    try:
        weapon_rec(W_FLINT, (up(UP_FOCUS, 3), 0))
        check(False, 'red arm: FOCUS 3 was accepted (11.6: grade 2 at most)')
    except AssertionError:
        pass
    # THE MINIMUM STEP (the owner, 2026-12-12; REGULUS-SPEC 12.7.5.1): every
    # grade of every stat on every weapon and part changes it as flown - and
    # the red arm: the formula alone (MINSTEP off) leaves FLINT's POWER at 2
    mbad = minstep_problems()        # (its own name: `bad` is the selfcheck's list)
    check(not mbad, 'the minimum step: %d grades change nothing: %s' % (len(mbad), mbad[:4]))
    global MINSTEP
    MINSTEP = False
    try:
        red = minstep_problems()
    finally:
        MINSTEP = True
    check(any(x.startswith('FLINT POWER grade 1: 2 -> 2') for x in red)
          and any(x.startswith('WREN plant grade 1') for x in red),
          'red arm: the formula alone was not caught (FLINT POWER, the WREN\'s OUTPUT 1)')
    # (REGULUS-SPEC 12.7.5.5, the owner's decisions on the arms audit) every
    # grade does something AS FLOWN - and the red arms: RATE allowed on a
    # missile and PIERCING on the DRAW (the rule before), RANGE on a bolt
    # leaving its life, a DRIVE part taking its own spool, the ATLAS at 90
    ebad = effect_problems()
    check(not ebad, 'the arms as flown (12.7.5.5): %s' % ebad[:4])
    sv = globals()['up_fits']
    globals()['up_fits'] = lambda wid, st: True if st in (UP_RATE, UP_PIERCE) and WEAPONS[wid]['form'] != WT_AUTO \
        else sv(wid, st)
    try:
        red = effect_problems()
    finally:
        globals()['up_fits'] = sv
    check(any(x.startswith('LURCHER RATE grade 1') for x in red)
          and any(x.startswith('ARBALEST PIERCING grade 1') for x in red),
          'red arm: RATE on a missile and PIERCING on the DRAW not caught: %s' % red[:4])
    global RANGE_LIFE, DRV_QUICKER
    RANGE_LIFE = DRV_QUICKER = False
    CLASSES[ATLAS]['armour'] -= 5
    try:
        red = effect_problems()
    finally:
        RANGE_LIFE = DRV_QUICKER = True
        CLASSES[ATLAS]['armour'] += 5
    check(any(x.startswith('SAKER RANGE grade 1') for x in red)
          and any(x.startswith('QUICK DRV on a KITE') for x in red)
          and any('ATLAS is not the heaviest' in x for x in red),
          'red arm: RANGE without a bolt\'s life, the DRIVE part\'s own spool, the ATLAS at 90: %s' % red[:6])
    # THE DRIVE's grades (the owner, 2026-12-13; REGULUS-SPEC 12.7.5.2): the
    # worked values (a WREN's TURN 129 -> 136 / 144 / 152, SPEED 2700 -> 2862
    # / 3024 / 3186 - 12.7.5.3's grades 1-3, RR_SIMVER 80's WREN), the byte's nibbles both ways, a hostile nibble none -
    # and the red arm: a grade never applied (up_den the identity) is caught
    wd = [derive_fields(0, [0] * 6, 0, [0] * 8 + [g | g << 4]) for g in range(4)]
    check([(x['turn_rate'], x['speed_max']) for x in wd] == [(129, 2700), (136, 2862), (144, 3024), (152, 3186)],
          'the DRIVE grades on a WREN: %r' % [(x['turn_rate'], x['speed_max']) for x in wd])
    check(drv_ups(0x32) == (0x12, 0x23) and drv_ups(0x6F) == (0, 0) and drv_byte((0x23, 0x11)) == 0x31
          and drv_byte(drv_ups(0xC1)) == 0x01, 'the DRIVE byte (RRSH_DRVUP) and its two upgrade bytes')
    v_ = dict(cls=0, ship=ship_fresh(0), hold=hold_empty())
    for st_, g_ in ((UPD_TURN, 1), (UPD_SPEED, 1), (UPD_TURN, 2)):
        slot_upgrade(v_, SL_DRIVE, st_)
    check(v_['ship']['dup'] == 0x12 and slot_ups(v_, SL_DRIVE) == (0x12, 0x21)
          and _ups_of(v_, SL_DRIVE)[0] == [1, 2], 'OUTFIT buys DRIVE grades into RRSH_DRVUP')
    sv = globals()['up_den']
    globals()['up_den'] = lambda v, den, g, top: v
    try:
        red = minstep_problems()
    finally:
        globals()['up_den'] = sv
    check(any(x.startswith('WREN DRIVE TURN grade 1: 129 -> 129') for x in red)
          and any(x.startswith('WREN DRIVE SPEED grade 1') for x in red),
          'red arm: a DRIVE grade never applied was not caught')
    # QUICK SKIRMISH's PLAYER TIER (REGULUS-SPEC 18.26.5.1): every class's
    # stock weapons take RATE and POWER, each grade's record survives the
    # cleaning, and each grade turns, runs and shields more than the one
    # below (a WREN's grade 3: TURN 182 (224 before RR_SIMVER 75), SPEED 3510, SHIELD 230, a FLINT 5
    # damage every 8 ticks, JINK); RED ARM: a class's stock gun a CORONA
    # (refuses POWER) is caught
    sbad = skirm_problems()          # (likewise: never rebind the selfcheck's `bad`)
    check(not sbad, 'the PLAYER TIER: %s' % sbad[:4])
    # (12.7.5.3) grade 5 is the old grade 3: TURN 167 (182 before RR_SIMVER
    # 80's x0.92 WREN, 26.16.2), SPEED 3510, SHIELD 230,
    # a cool of 8 - and a FLINT's damage 7 where the old grade 3 made 5: the
    # MINIMUM STEP (+ g a grade) outruns 55/40 on a base of 2
    w3 = stat_of_fields(skirm_fit(0, SKIRM_TIER_MAX))
    check((w3['turn_rate'], w3['speed_max'], w3['shield_max'], w3['w'][0]['dmg'],
           w3['w'][0]['cool']) == (167, 3510, 230, 7, 8) and skirm_fit(0, SKIRM_TIER_MAX)['jink']
          and not skirm_fit(0, SKIRM_TIER_MAX - 1)['jink'] and skirm_fit(0, 0) is None,
          'the PLAYER TIER on a WREN at grade %d: %r' % (SKIRM_TIER_MAX,
              (w3['turn_rate'], w3['speed_max'], w3['shield_max'], w3['w'][0]['dmg'],
               w3['w'][0]['cool']),))
    # (RR_SIMVER 81: CORONA takes POWER now - B4 - so the red arm's stock
    # gun is a FLINT that refuses it)
    sv = globals()['up_fits']
    globals()['up_fits'] = lambda w_, st_: False if st_ == UP_POWER and w_ == W_FLINT else sv(w_, st_)
    try:
        red = skirm_problems()
    finally:
        globals()['up_fits'] = sv
    check(any('does not take POWER' in x for x in red),
          'red arm: a stock gun that refuses POWER was not caught (%s)' % red[:2])
    check(weapon_rec(W_FLINT, (up(UP_POWER, 1), 0))['dmg'] == 3
          and weapon_rec(W_SERPENTINE, (up(UP_SHIELDB, 1), 0))['split'] == 0x5D
          and fitted(0, [0] * 6, [0] * 6 + [up(UPP_OUTPUT, 1), 0])[0]['plant'] == CLASSES[0]['plant'] + 1
          and not up_fits(W_ARBALEST, UP_EFFIC) and not up_fits(W_LODESTONE, UP_MAGAZINE)
          and up_fits(W_CORONA, UP_POWER) and not up_fits(W_WARDEN, UP_FOCUS)
          # (RR_SIMVER 81) the POWER STEP: LONGSHANKS' 18 + 9 a grade, and a
          # DRAW's RATE on its draw (ARBALEST's 64 -> 59, cool 18 -> 16)
          and weapon_rec(W_LONGSHANKS, (up(UP_POWER, 3), 0))['dmg'] == 45
          and weapon_rec(W_ARBALEST, (up(UP_RATE, 1), 0))['lead'] == 59
          and weapon_rec(W_ARBALEST, (up(UP_RATE, 1), 0))['cool'] == 16
          and weapon_rec(W_CORONA, (up(UP_POWER, 2), 0))['dmg'] == 28,
          'the minimum step\'s worked grades and refusals')
    check(not up_fits(W_PALL, UP_SHIELDB) and not up_fits(W_FLINT, UP_MAGAZINE)
          and up_fits(W_THRESHER, UP_MAGAZINE) and not up_fits(W_SAKER, UP_SEEKER), 'what fits what')
    check(reserve(W_LURCHER, rack=3) == 9 and reserve(W_THRESHER) == 720 and reserve(W_WARDEN) == 960
          and reserve(W_THRESHER, (up(UP_MAGAZINE, 2), 0)) == 1200 and reserve(W_LODESTONE) == 0
          and reserve(W_FLINT) == 0, 'the reserves (plan 10.3)')
    # the class fits (plan 9.3, 10.3, 11.1): sizes, missiles on the ALT,
    # THISTLE on the large hulls, one gauge weapon
    for k, c in enumerate(CLASSES):
        for n, f_ in enumerate(c['fit']):
            check(f_ is None or mount_ok(k, n, f_[0]), '%s: mount %d does not take its stock' % (c['name'], n))
        for j, u in enumerate(c['util']):
            check(u == 0 or util_ok(k, j, u), '%s: utility slot %d' % (c['name'], j))
        check(gauge_ok(k, c['fit']) and c['uslots'] in (1, 2), '%s: gauge, slots' % c['name'])
    check(not mount_ok(KITE, PS_GUN, W_LURCHER) and not mount_ok(KITE, PS_ALT, W_ROOK)
          and not mount_ok(ATLAS, PS_ALT, W_THISTLE) and mount_ok(ATLAS, PS_ALT, W_ROOK)
          and not util_ok(CORSAIR, 0, U_THISTLE) and not util_ok(CORSAIR, 1, U_MANTLE)
          and util_ok(PILGRIM, 1, U_MANTLE) and not gauge_ok(CORSAIR, [_fit(W_VIGIL), _fit(W_ARBALEST)]),
          'the fit rules\' red arms')
    check([sum(1 for c in CLASSES if c['uslots'] == n) for n in (1, 2)] == [4, 4]
          and [CLASS_NAMES[k] for k in range(CLASS_N) if CLASSES[k]['large']] == ['PILGRIM', 'ATLAS'],
          'the utility slots and the large hulls (8.1, 9.2)')
    # the enemies' mounts are rows of the same table, tuned (ENEMY_FITS)
    for e, nm in enumerate(S.SHIP_NAMES):           # (the civil rows too)
        check([enemy_rec(e, n) for n in (0, 1)] == S.ENEMY_SHIPS[nm]['w'],
              'the enemy %s\'s mounts are not its ENEMY_FITS rows' % nm)
    # 3. the bonus and the load
    m = stat_of(derive(MASTIFF))  # (RR_SIMVER 79: the LURCHER's 60 x 1.25; 81: the SAKER's 26 x 1.25)
    check((m.w[0].dmg, m.w[1].dmg) == (32, 75), 'MASTIFF\'s bonus: %d, %d' % (m.w[0].dmg, m.w[1].dmg))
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
    # THE DERIVED SHIP (RR_ABI 72): a stock record is derive(class); a fit
    # is weapon_rec's with the bonus; a hostile byte is EMPTY / none; the
    # refit sets the record's values clamped, the hull at least 1
    for k in range(CLASS_N):
        check(derive_ship(ship_fresh(k)) == derive(k), 'derive_ship: %s stock' % CLASS_NAMES[k])
    sh = ship_fresh(MASTIFF)
    sh['parts'][PS_GUN] = W_FOWLER      # (12.7.5.3: a THRESHER takes no RATE now)
    sh['upg'][0:2] = [up(UP_RATE, 2), up(UP_SEEKER, 1)]       # (SEEKER: not a gun's)
    s_ = stat_of(derive_ship(sh))
    w = weapon_rec(W_FOWLER, (up(UP_RATE, 2), 0))
    check(s_.w[0].cool == w['cool'] and s_.w[0].dmg == min(255, w['dmg'] + (w['dmg'] * 64 >> 8)),
          'derive_ship: a fitted FOWLER with RATE 2, its SEEKER refused, the bonus')
    sh['parts'][PS_GUN], sh['parts'][PS_ALT] = 200, 0xFF
    s_ = stat_of(derive_ship(sh))
    check(s_.w[0].kind == 0 and s_.w[1].kind == 0, 'derive_ship: a hostile id and EMPTY: no weapon')
    st = S.new_state('fighter', 'fighter')
    st.pstat = stat_of(derive(WREN))
    sh = ship_fresh(WREN)
    sh.update(hull=0, shield=9999, energy=5, ammo=[9, 9], flares=1)
    S.apply_event(st, S.EVT_REFIT, refit_data(st, sh))
    check((st.phull, st.pshield, st.penergy, st.pammo, st.pflare)
          == (1, st.pstat.shield_max, 5, [0, 2], 1), 'refit_data: clamped, the hull at least 1')
    for pid in range(1, PART_N):
        p = PARTS[pid]
        parts = [0] * PART_SLOTS
        parts[p['slot']] = pid
        d0, m0 = fitted(WREN, [0] * PART_SLOTS)
        d1, m1 = fitted(WREN, parts)
        check(m1 == m0, 'part %s: no mass on the hull (only cargo weighs, RR_ABI 72)' % p['name'])
        diff = {k for k in d0 if d0[k] != d1[k]}
        want = {k for k in ('plant', 'armour', 'shield_max', 'drive') if k in p}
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
    # 7. the enemy tier rule: TIER_SCALE's row at every tier, tier 0 too
    # (RR_SIMVER 62, REGULUS-SPEC 26.6: hull, shield and dmg x the row >> 6;
    # RR_SIMVER 70, 26.14: with the minimum step, rrsim.tier_scaled)
    for e in range(len(ENEMIES)):
        base = S.ENEMY_SHIPS[ENEMIES[e]]
        for t in range(TIER_MAX + 1):
            q, row = enemy_stat(e, t), S.TIER_SCALE[t]
            check(q['hull_max'] == S.tier_scaled(base['hull_max'], t, 0)
                  and q['shield_max'] == S.tier_scaled(base['shield_max'], t, 1)
                  and q['armour'] == min(S.ARMOUR_MAX, base.get('armour', 0) + row[3]),
                  'enemy %d at tier %d: the TIER_SCALE row' % (e, t))
        for t in range(TIER_MAX + 1):   # (RR_SIMVER 74, 26.16: FRACTIONAL DAMAGE -
            check([w['dmg'] for w in enemy_stat(e, t)['w']]     # the tier scales the
                  == [w['dmg'] for w in base['w']],             # HIT, rrsim.tier_hit,
                  'enemy %d at tier %d: its mounts\' damage the preset\'s (the tier '  # not
                  'scales each hit)' % (e, t))                  # the mount)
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
        for bit in range(0, SL_SIZE * 8, 3):
            if bit // 8 == 5:       # (the slot byte: not fenced, 19.7.4)
                continue
            d = bytearray(data[n])
            d[bit // 8] ^= 1 << (bit & 7)
            ws = [w for w, _ in load_save(put_slot(data, n, bytes(d)))]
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
    check(doctored(lambda b: (unlock(b), b.__setitem__(5, 3))) == SW_OK,
          'a record copied to another slot\'s file refused (19.7.4: the slot is the file\'s)')
    check(load_file(None, 3)[0] == SW_EMPTY and load_file(bytes(SL_SIZE), 3)[0] == SW_BAD
          and load_file(recs[3] + b'\0', 3)[0] == SW_BAD and load_file(recs[3][:512], 3)[0] == SW_BAD
          and load_file(recs[3], 3)[0] == SW_OK, 'the files: none EMPTY, zeros or a length BAD')
    check(load_save(delete_slot(data, 4))[3][0] == SW_EMPTY and slot_file(7) == 'REGULUS7.SAV',
          'a slot deleted is no file')
    for what, fn in (
            ('routing 3', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_ship') + 11, 3))),
            ('class 6', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_ship') + 1, 6))),
            ('an item outside the mask', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 3, I_ORE),
                                                    b.__setitem__(R + run3_at('run_hold') + 2 * 3 + 1, 1))),
            ('a count past the stack', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 0 + 1, 11))),
            ('item 0 with a count', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 8 + 1, 2))),
            ('an unknown item', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_hold') + 2 * 8, ITEM_N),
                                           b.__setitem__(R + run3_at('run_hold') + 2 * 8 + 1, 1))),
            ('a part in the wrong slot', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_ship') + 12, 3))),
            ('credits past CR_MAX', lambda b: (unlock(b), struct.pack_into('<I', b, R + run3_at('run_credits'), CR_MAX + 1))),
            ('background BG_N', lambda b: (unlock(b), b.__setitem__(R + run3_at('run_bg'), BG_N))),
            ('ALIVE without LIVE', lambda b: (unlock(b), b.__setitem__(6, SS_KILLED))),
            ('WREN not unlocked', lambda b: (unlock(b), b.__setitem__(SL_META + META_UNLOCKED, 1 << KITE)))):
        check(doctored(fn) == SW_BAD, 'red arm: %s passed the fence' % what)
    # the KITE's mask is cells 0, 1, 8 (its claws), FOOD in 0, EFFECTS in 1
    check(CLASSES[KITE]['mask'] == 0x103 and fence_mask(KITE) == 0x307,
          'the KITE\'s mask moved: the red arms above assume it (cell 3 outside even a PANNIER\'s)')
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
    # 11. the ship record v3 round trip and today's layout untouched
    d = ship_fresh(MASTIFF, [W_THRESHER, W_EMPTY, 1, 0, 3, 0])
    d['util'], d['upg'], d['jfuel'], d['sfuel'] = [U_MANTLE, U_EMPTY], [0x11, 0x71, 0, 0, 0x12, 0, 0x13, 0], 30, 40
    d['hdmg'], d['brk'], d['route'] = 0x41, 1, 2
    check(ship_unpack(ship_pack(d)) == d, 'the ship record')
    check(G.RUN_V == 3 and G.run_at('run_nodes') == RUN_SAVED == 912 and G.run_at('run_nodes', 2) == 138
          and G.run_at('run_armoury') == 284 and SL_RUN + RUN_SAVED <= SL_SUM,
          'rrgal\'s RUN_V is 3 (the guest\'s since H1) and the saved part 912 (RR_ABI 181)')
    # 12. the fitted record: an upgrade on the SHIELD and PLANT parts moves
    # what 11.2 says; a reserve is the stock fit's; a fresh ship's record
    # names the stock (0) - SHL's first save writes the reserves
    up_ = fitted(CORSAIR, [0] * 6, [0, 0, 0, 0, up(UPS_CAPACITY, 2), up(UPS_REGULATOR, 1),
                                    up(UPP_OUTPUT, 2), up(UPP_STORE, 1)])[0]
    base = fitted(CORSAIR, [0] * 6)[0]
    check(up_['shield_max'] == base['shield_max'] + 2 * UPS_CAP_STEP and up_['shield_delay'] == base['shield_delay'] * 7 // 8
          and up_['plant'] == base['plant'] + 2 and up_['energy_max'] == base['energy_max'] * 10 // 8,
          'the shield and plant upgrades (11.2)')
    check(ship_fresh(MASTIFF)['rsv'] == [0, 9] and ship_fresh(ATLAS)['rsv'] == [960, 0]
          and ship_fresh(KITE)['util'] == [0, 0], 'a fresh ship\'s reserves')
    check(stat_of(derive(MASTIFF, [W_THRESHER, 0, 0, 0, 0, 0])).w[0].ammo == 240
          and stat_of(derive(MASTIFF, [W_EMPTY, 0, 0, 0, 0, 0])).w[0].kind == S.WK_NONE,
          'a fitted mount and an empty one')
    # 13. THE STATIONS (19.18): a record is a pure function of its inputs;
    # the home's first station offers everything and stocks jump fuel; a
    # REFINERY always stocks it, a pirate's never; a market sells only what
    # its tier's shop holds; every unit at least 1; REARM and REFUEL fill to
    # the full and no further, and spend only what the bank holds
    import rrgal as G_
    # SALVAGE and the RECYCLING YARD (RR_SIMVER 39; 12.10.9, 19.18.12)
    check([salvage_units(r, 0, 0, 0) for r in (8, 10, 12)] == [2, 2, 3]
          and salvage_units(12, 1 << SALV_BIT0, 0, 0) == 4
          and salvage_units(12, 0, 0, 128) == 5 and salvage_units(12, 0, 0, 64) == 4,
          'a load: 2, 2, 3 by radius, +1 on its bit, x 1.5 MAGPIE, x 1.25 GLEANER')
    check(salvage_bonus(new_run(MAGPIE, 0, 1)[1]) == 192 and salvage_bonus(new_run(WREN, 0, 1)[1]) == 0,
          'the salvage bonus: MAGPIE 128 + its stock GLEANER 64, WREN none')
    for sd in range(0, 0x10000, 8191):
        y, o = station_rec(sd, 3, 2, name='YARDS'), station_rec(sd, 3, 2, name='DEPOT')
        check(y['yard'] and not o['yard'] and not y['svc'] & SVC_MARKET,
              'a YARDS station is a recycling yard with a market')
        check(sell_price(y, I_SCRAP) == sell_price(o, I_SCRAP) * STN_NUM['yard'] // 100
              and sell_price(y, I_ORE) == sell_price(o, I_ORE) and sell_price(y, I_ROCK) == sell_price(o, I_ROCK),
              'a yard pays %d%% for scrap and the ordinary price for the rest' % STN_NUM['yard'])
    # WRECKS AND BELTS (RR_ABI 96, 12.10.10): one take a place a run, SCRAP at a
    # wreck (the bonus), ROCK at a belt (none), a wreck's pod 1 time in 4
    import rrnav as N_
    check((N_K_BELT, N_K_WRECK) == (N_.K_BELT, N_.K_WRECK) and ITEMS[I_ROCK]['value'] < ITEMS[I_SCRAP]['value']
          and is_goods(I_ROCK), 'the kinds are rrnav\'s; ROCK is a good under SCRAP\'s value')
    wk = [work_key(sd, p_) for sd in range(0, 0x10000, 97) for p_ in range(16)]
    pods = sum(work_pod(N_K_WRECK, k_) for k_ in wk) / len(wk)
    check(0.2 < pods < 0.3 and not any(work_pod(N_K_BELT, k_) for k_ in wk), 'a wreck\'s pod 1 in 4 (%.3f)' % pods)
    for cls_ in (WREN, MAGPIE):
        r0 = new_run(cls_, 0, 0x2A17)[1]
        r1, how1, u1, _ = work_take(r0, N_K_WRECK, 0x1234, 5)
        r2, how2, _, _ = work_take(r1, N_K_WRECK, 0x1234, 5)
        r3, how3, u3, pd3 = work_take(r1, N_K_BELT, 0x1234, 6)
        k5 = work_key(0x1234, 5)
        check(how1 == SV_TAKEN and u1 == work_units(N_K_WRECK, k5, salvage_bonus(r0)) and how2 == SV_DONE
              and r2 == r1 and how3 == SV_TAKEN and u3 == WORK_BASE[N_K_BELT] + (work_key(0x1234, 6) >> 8 & 3)
              and not pd3 and sum(n_ for i_, n_ in hold_of(r3[run3_at('run_hold'):]) if i_ == I_ROCK) == u3,
              'work_take: a wreck once (the bonus), a belt\'s ROCK (none), worked recorded')
    check(not station_rec(1, NO_POI, 0, name='YARDS')['yard'], 'the record of no POI is no yard')
    for sd in range(0, 0x10000, 4099):
        for t in range(TIER_MAX + 1):
            a = station_rec(sd, 3, t)
            check(a == station_rec(sd, 3, t), 'a station record is not a function')
            check(station_rec(sd, 3, t, home=True)['svc'] == SVC_JFUEL,
                  'the home station lacks a service (or sells jump fuel: 27.6.1)')
            check(bool(station_rec(sd, 3, t, fodds=255)['svc'] & SVC_JFUEL)
                  == (station_jamt(sd, 3, t, fodds=255) == 0), 'the record and the stock disagree')
            for it in a['stock']:
                x = ITEMS[it]
                ok_ = (it in MKT_GOODS or x['flags'] & ITF_WEAPON and x['part'] in shop_weapons(t)
                       or x['flags'] & ITF_UTIL and x['part'] in shop_utils(t, a.get('faction', 0)))
                check(ok_, 'a station sells %s at tier %d' % (x['name'], t))
                check(sell_price(a, it) < item_price(a, it) or item_price(a, it) == 1,
                      'a station buys %s dearer than it sells' % x['name'])
            check(len(a['stock']) == len(set(a['stock'])) <= STOCK_N, 'a market lists a row twice')
    # (19.18.16) THE TRADE GOODS: a flag, not a range; labels apart; the
    # five goods more cheaper where made and dearer where wanted
    gl = [i for i in range(1, ITEM_N) if is_goods(i)]
    check(gl == [I_SCRAP, I_ORE, I_FOOD, I_MEDICINE, I_MACHINES, I_LUXURIES, I_ROCK]
          + list(range(I_ICE, I_HOTGOODS + 1)) and not is_goods(I_EFFECTS) and not is_goods(I_CRATE)
          and not is_goods(I_ARMOURY), 'the trade goods %r' % gl)
    lbl = [it['label'] for it in ITEMS if it]
    check(len(lbl) == len(set(lbl)), 'two items share a hold label')
    import random as _r
    rnd = _r.Random(1957)
    for _ in range(300):
        k = rnd.randrange(CLASS_N)
        sh = ship_fresh(k)
        c = CLASSES[k]
        sh.update(flares=rnd.randint(0, c['flares']), jfuel=rnd.randint(0, c['jtank']),
                  sfuel=rnd.randint(0, c['stank']), ammo=[rnd.randint(0, a_) for a_ in sh['ammo']],
                  rsv=[rnd.randint(0, r_) for r_ in sh['rsv']], hull=rnd.randint(1, c['hull_max']))
        v = dict(ship=sh, cls=k, hold=hold_empty(), credits=rnd.choice((0, 7, 300, 99999)))
        st = station_rec(rnd.randrange(0x10000), 1, rnd.randrange(8))
        for sel in (M_REARM, M_REFUEL, M_REPAIR):
            w = stn_take(v, st, sel)
            check(0 <= w['credits'] <= v['credits'], '%s spent what the bank had not' % STN_MENU[sel])
        w = stn_take(dict(v, credits=CR_MAX), st, M_REARM)['ship']
        check(not _cost(rearm_list(dict(v, ship=w)), st)[0] or st['svc'] & SVC_REARM,
              'REARM left a rack short with the bank full')
        vf = dict(v, credits=CR_MAX)
        w = refuel_take(vf, st, *refuel_fill(vf, st))[0]['ship']
        check(st['svc'] & SVC_REFUEL or (w['sfuel'] == c['stank'] and
              (w['jfuel'] == min(c['jtank'], sh['jfuel'] + st['jrem'])
               or st['svc'] & SVC_JFUEL)), 'REFUEL left a tank short')
        sold = rnd.randint(0, 15)
        stx = with_sold(st, sold)
        ja, sa = refuel_fill(v, stx)
        w, lanes = refuel_take(v, stx, ja, sa)
        check(0 <= w['credits'] <= v['credits'] and lanes <= stx['jrem']
              and w['ship']['jfuel'] <= c['jtank'] and w['ship']['sfuel'] <= c['stank'],
              'REFUEL bought past the bank, the stock or a tank')
    # 13b. THE SOLD TABLE (19.18.10): a station's lanes sold read back; full,
    # the oldest entry goes; a stock is the record's draw (a refinery more)
    t = bytes(STNREC_BYTES)
    def sp_(n):                         # (36 records since RR_ABI 104: past
        return n % 32, (n + n // 32) % 16   # node 31 a node's second station)
    for n in range(STNREC_N + 3):
        t = fsold_add(t, *sp_(n), 2)
        t = fsold_add(t, *sp_(n), 1)
    t = greet(t, 5, 5)
    # (round 3's no-mission overflow) a bank BELOW 0 - the host's alone: STN's
    # is an unsigned dword - buys nothing, so no negative lanes reach the table
    check(afford(-3, 5, 7) == 0 and afford(0, 5, 7) == 0 and afford(20, 5, 7) == 2
          and afford(99, 5, 7) == 5, 'afford: a bank under the unit, or under 0, buys none')
    try:
        fsold_add(t, 1, 2, -1)
        check(False, 'fsold_add takes a negative purchase')
    except AssertionError:
        pass
    check(fsold_get(t, 0, 0) == 0 and fsold_get(t, *sp_(STNREC_N + 2)) == 3
          and fsold_get(t, 5, 5) == 3 and greeted(t, 5, 5) and not greeted(t, 6, 6)
          and len(t) == STNREC_BYTES, 'the stations\' run records')
    # (24.9.1, RR_ABI 180) the TAKEN ROWS ride with their records through a
    # rotation: every station's nibble read back after ten more are made
    import random as _r
    rr_ = _r.Random(179)
    t, bm, want = bytes(STNREC_BYTES), bytearray(BMASK_BYTES), {}
    for n in range(STNREC_N + 10):
        st_ = sp_(n)
        t = globals()['stnrec_put'](t, *st_, sold=rr_.randrange(2), masks=bm)   # (a global below)
        row = rr_.randrange(3)
        t = board_take(t, bm, *st_, row)
        want[st_] = 1 << row
        live = {(t[2 * k] & RRFS_NODE, t[2 * k + 1] >> 4) for k in range(STNREC_N)}
        check(all(board_taken(t, bm, *s_) == (want[s_] if s_ in live else 0) for s_ in want),
              'a station\'s taken rows moved to another (stnrec_put\'s masks)')
    for sd in range(0, 0x10000, 997):     # (REGULUS-SPEC 27.5) 1..2 units on a fuel
        for tr in range(8):                 # node, none off one, the home's jhome
            for first in (False, True):
                a = station_jamt(sd, 2, tr, fodds=96, first=first)
                check((a == 0 and not first) or FUEL['jamt_lo'] <= a <= FUEL['jamt_hi'],
                      'a stock past 1..2 units')
                check(station_jamt(sd, 2, tr, first=first) == 0, 'a stock off a fuel node')
                r_ = station_jamt(sd, 2, tr, model=G_.M_REFINERY, fodds=96, first=first)
                check(r_ == 0 or r_ >= FUEL['jamt_lo'] + FUEL['jref'], 'a refinery\'s stock')
            check(station_jamt(sd, 2, tr, home=True, fodds=96, first=True) == 0
                  and station_jamt(sd, 2, tr, hother=True, fodds=96) == FUEL['jhome'],
                  'the home\'s stock: none at the start station, jhome at the others (27.6.1)')
            check(station_rec(sd, 2, tr, home=True, fodds=96, first=True)['svc'] == SVC_JFUEL
                  and not station_rec(sd, 2, tr, hother=True, fodds=96)['svc'] & SVC_JFUEL,
                  'the home\'s services: the start station all but JUMP FUEL (27.6.1)')
    # 13c. A WEAPON'S ROUNDS ARE ITS OWN (19.18.11): REMOVE puts the ALT's
    # LURCHER into the hold as an instance with its rack and reserve; FIT
    # brings them back, the rack first; SELL then rebuy gives the market's
    # first rack only - never more rounds than went in
    st = station_rec(1, 0, 0, home=True)
    run = bytearray(new_run(CORSAIR, 0, 0x1234)[1][:RUN_SAVED])
    v = run_view(bytes(run))
    v['credits'] = 5000
    v['ship'] = dict(v['ship'], ammo=[0, 2], rsv=[0, 7])
    w = outfit_take(v, st, SL_ALT, (O_REMOVE, 0))
    cell = next(i for i, c_ in enumerate(w['hold']) if c_[0] >= I_ARMOURY)
    e = w['arm'][w['hold'][cell][0] - I_ARMOURY]
    check(e == (W_LURCHER, 0, 0, 9) and w['ship']['parts'][SL_ALT] == W_EMPTY
          and w['credits'] == 5000 - thing_fee((weapon_item(W_LURCHER), (0, 0), 0)),
          'REMOVE: the instance %r keeps the rounds, the fee' % (e,))
    w2 = outfit_take(w, st, SL_ALT, (O_FIT, cell))
    check(w2['ship']['ammo'][SL_ALT] == WEAPONS[W_LURCHER]['rack'] and
          w2['ship']['ammo'][SL_ALT] + w2['ship']['rsv'][SL_ALT] == 9 and w2['hold'][cell] == (0, 0),
          'FIT: the rounds back, the rack first: %r %r' % (w2['ship']['ammo'], w2['ship']['rsv']))
    w3 = outfit_take(w2, st, SL_ALT, (O_SELL, 0))
    k_ = st['stock'].index(weapon_item(W_LURCHER)) if weapon_item(W_LURCHER) in st['stock'] else None
    check(w3['ship']['parts'][SL_ALT] == W_EMPTY and w3['credits'] > w2['credits'], 'SELL from the slot')
    if k_ is not None:
        w4 = market_take(w3, st, k_)
        n_ = next(c_[0] for c_ in w4['hold'] if c_[0] >= I_ARMOURY)
        check(w4['arm'][n_ - I_ARMOURY][3] == WEAPONS[W_LURCHER]['rack'] and w4['credits'] < w2['credits'],
              'a rebuy: the first rack only, and dearer than the sale paid')
    full = dict(v, hold=[(I_SCRAP, 10) if usable(CLASSES[CORSAIR]['mask'], 0, i) else (0, 0)
                         for i in range(CELLS)])
    check(outfit_entry(full, st, SL_ALT, (O_REMOVE, 0))[1] == 'HOLD FULL'
          and outfit_entry(dict(v, credits=3), st, SL_ALT, (O_REMOVE, 0))[1].startswith('NEED'),
          'REMOVE refused: HOLD FULL, NEED')
    # 14. OUTFIT (19.18.5): every weapon a mount takes is the fence's (its
    # fit mask, the spine's rrshp_fwfit) exactly when it is not an AUTO; a
    # fit swaps one in, one out, the fee and the bank; an upgraded weapon
    # swapped off becomes an INSTANCE the fence admits, and refuses once
    # its ARMOURY entry is gone; an upgrade's grade costs 200 x (2g - 1)
    for w in range(1, W_N):
        check(bool(fit_mask(w, mount_ok)) == (WEAPONS[w]['form'] != WT_AUTO),
              '%s: the fence and arm_base disagree' % WEAPONS[w]['name'])
    st = station_rec(1, 0, 0, home=True)
    run = bytearray(new_run(CORSAIR, 0, 0x1234)[1][:RUN_SAVED])
    if run is not None:
        v = run_view(bytes(run))
        v['credits'] = 99999
        v['ship']['parts'][PS_GUN] = W_FLINT
        v['ship']['upg'][0:2] = [up(UP_RATE, 2), 0]
        h, _ = hold_put(v['hold'], CLASSES[CORSAIR]['mask'], 0, weapon_item(W_LONGSHANKS), 1)
        v['hold'] = h
        cell = next(i for i, c_ in enumerate(h) if c_[0] == weapon_item(W_LONGSHANKS))
        w = outfit_take(v, st, SL_GUN, (O_FIT, cell))
        check(w['ship']['parts'][PS_GUN] == W_LONGSHANKS and w['hold'][cell] == (I_ARMOURY, 1)
              and w['arm'][0] == (W_FLINT, up(UP_RATE, 2), 0, 0)
              and w['credits'] == 99999 - fit_fee(v, st, weapon_item(W_LONGSHANKS)),
              'a fit: the swap, the instance, the fee')
        b = bytearray(run)
        a = run3_at('run_armoury')
        b[a:a + ARM_SIZE] = armoury_bytes(w['arm'][:1])
        hb = run3_at('run_hold')
        b[hb:hb + 2 * CELLS] = hold_bytes(w['hold'])
        m_ = dict(meta_new(), unlocked=0xFF)
        check(run_ok(bytes(b), m_, SS_LIVE), 'the fence refuses an instance')
        b[a] = 0
        check(not run_ok(bytes(b), m_, SS_LIVE), 'the fence admits an instance with no entry')
        check([up_price(dict(level=100), g) for g in range(1, UP_GRADE_MAX + 1)] == list(UP_PRICE),
              'the upgrade ladder at level 100 is not UP_PRICE (12.7.5.3)')
        check(UP_WORTH[3] == sum(UP_PRICE[:3]) and up_value((up(UP_RATE, 5),)) == sum(UP_PRICE),
              'an upgrade\'s worth is not the ladder\'s summed price (12.7.5.3)')
    # (REGULUS-SPEC 19.18.16.1, 2026-12-11) A STATION NEVER BUYS AN ITEM AT
    # WHAT IT SELLS IT FOR: over many stations - every tier, a yard, every
    # standing's price level - each stocked item's sell_price is below its
    # item_price (the 75% rule; a yard's 150% is SCRAP's, never stocked)
    import rrmsn as M_
    check(I_SCRAP not in MKT_GOODS, 'a market stocks SCRAP: a yard would buy it at or above its price')
    npr = 0
    for seed in range(0, 0x10000, 997):
        for tier in range(TIER_MAX + 1):
            for nm in ('STATION', YARD_WORD.decode('latin-1') + ' X'):
                st0 = station_rec(seed, seed % 7, tier, name=nm)
                for sv in (-7, 0, 15):
                    st = dict(st0, level=M_.price_level(st0['level'], sv))
                    for it in st['stock']:
                        b_, s_ = item_price(st, it), sell_price(st, it)
                        npr += 1
                        check(s_ < b_, '%s at %s (seed %d, tier %d, standing %d): sells %d, buys %d'
                              % (ITEMS[it]['name'], nm, seed, tier, sv, b_, s_))
    check(npr > 1000, 'too few prices compared to say anything about the 75%% rule (%d)' % npr)
    # (REGULUS-SPEC 27.12, host model) SKIMMING: a giant yields its
    # skim_limit passes a run and then nothing (RRFS_WORKED), a full tank
    # spends no pass, and the tick's WORK_SKIM fills the SUB tank alone -
    # red arms: the WORKED write off never runs dry; units into jfuel caught
    global stnrec_put
    _, run0, _ = new_run(WREN, 0, 0x2A17)
    gal = G_.galaxy(0x2A17)
    giant = next((i, s_y, k) for i in range(len(gal['nodes'])) for s_y in [G_.generate(G_.node_context(gal, i))]
                 for k, p_ in enumerate(s_y['pois']) if is_giant(p_))
    gi, gsy, gk = giant
    rb = bytearray(run0)
    rb[run3_at('run_node')] = gi
    gkey = work_key(gsy['seed'], gk)
    for red in (False, True):
        keep = stnrec_put
        if red:
            stnrec_put = lambda t, n, p_, flags=None, sold=None, masks=None: keep(t, n, p_, None, sold, masks)  # noqa: E731
        try:
            r_, passes, units = bytes(rb), 0, 0
            r2, how, n_ = skim_take(r_, gsy['seed'], gk, 40, 40)     # (a full tank first:
            full_free = how == SK_FULL and r2 == r_                  # no pass spent)
            for _ in range(12):
                r2, how, n_ = skim_take(r_, gsy['seed'], gk, 0, 40)
                if how == SK_DRY:
                    break
                r_, passes, units = r2, passes + 1, units + n_
        finally:
            stnrec_put = keep
        dry = passes == skim_limit(gkey) and units == passes * skim_units(gkey)
        check(dry != red and full_free, 'a giant (%s, key %04X): %d passes of %d units, %s - want %d '
              'then dry, a full tank no pass%s' % (gsy['pois'][gk]['name'], gkey, passes, units,
                                                     'dry' if dry else 'never dry', skim_limit(gkey),
                                                     ' (the red arm: never dry)' if red else ''))
    st_ = S.new_system('WREN', 1)
    o_ = S.nvb()
    st_.nav[o_['JFUEL']], st_.nav[o_['SFUEL']], st_.nav[o_['JCAP']], st_.nav[o_['SCAP']] = 1, 30, 4, 40
    S.work(st_, S.SALV_LOCAL | S.WORK_SKIM | 8)
    check((st_.nav[o_['SFUEL']], st_.nav[o_['JFUEL']]) == (38, 1), 'WORK_SKIM: the sub tank 30 + 8, the jump tank untouched')
    S.work(st_, S.SALV_LOCAL | S.WORK_SKIM | 9)
    check(st_.nav[o_['SFUEL']] == 40 and not any(t_.tkind == S.TK_POD for t_ in st_.thing),
          'WORK_SKIM: the sub tank to its capacity, no pod')
    # (REGULUS-SPEC 19.18.16.2, the owner 2026-12-16) BUY AND SELL NEVER
    # CROSS: an equipment item's dearest sale anywhere is under its cheapest
    # buy anywhere, by a margin (the sale at most 96% of it) - red arm: the
    # old rule (75% of the station's own price, no floor) fails it
    rows_, bad_ = price_cross()
    check(not bad_, 'an equipment item sells for its cheapest buy or more: %r' % bad_[:4])
    check(all(sl * 100 <= by * 96 for it_, by, sl in rows_ if ITEMS[it_]['value']),
          'an equipment item sells within 4%% of its cheapest buy: %r' % [
              r for r in rows_ if r[2] * 100 > r[1] * 96][:4])
    global BUY_FLOOR, SELL_EQ_RULE
    BUY_FLOOR = SELL_EQ_RULE = False
    try:
        rows_, bad_ = price_cross()
    finally:
        BUY_FLOOR = SELL_EQ_RULE = True
    check(len(bad_) > 30, 'red arm: the old rule (75%% of the price here) crosses for %d items' % len(bad_))
    bad += perks_selfcheck()
    for b in bad:
        print('FAIL:', b)
    print('rrship selfcheck', 'OK' if not bad else 'FAILED', '(%d classes, %d items, %d parts, %d-cell lattice, '
          'a slot file %d bytes)' % (CLASS_N, ITEM_N, PART_N, CELLS, SL_SIZE))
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


def earn_table(tier=0, step=37):
    """THE FIRST WAYS TO EARN, priced (REGULUS-SPEC 19.18.12; `rrship.py
    earn`): per KILL of each hostile hull, over its field's seeds (every
    step-th of 65536), the chance its field holds its WHOLE salvage (rrsim
    SALV_CH; else ONE load, RR_SIMVER 47: every kill leaves one), the SCRAP
    a kill gives on average (salvage_units, salv_loads) with no bonus,
    GLEANER's (WREN fitted, 64) and MAGPIE's own (128 + its stock GLEANER),
    what that scrap sells for at a station (sell_price at the tier's level,
    no variation) and at a RECYCLING YARD, and the chance and the value of
    the kill's POD (kill_cargo, sold at a station). -> [dict]."""
    lvl = STN_NUM['level'][tier]
    st = dict(seed=0, level=lvl, yard=False)
    yd = dict(st, yard=True)

    def unit(s_, it):                   # (no variation: the level alone)
        x = ITEMS[it]
        p = max(1, x['value'] * lvl // 100) * STN_NUM['sell'] // 100
        return p * STN_NUM['yard'] // 100 if it == I_SCRAP and s_['yard'] else p
    rows = []
    for e, nm in enumerate(S.SHIP_NAMES[:6]):
        es = S.ENEMY_SHIPS[nm]
        md = es['profile'] if es['profile'] < len(S.FIELD_RAD) else 0
        trad = S.FIELD_RAD[md]
        seeds = range(0, 0x10000, step)
        scrap = {}
        pw = S.SALV_CH[md] / 256
        for who, b in (('none', 0), ('gleaner', 64), ('magpie', 192)):
            tot = 0
            for ts in seeds:
                th = S.Rec(S.THING)
                th.trad, th.tseed = trad, ts
                n = S.salv_loads(th)
                tot += pw * sum(salvage_units(trad, ts, k, b) for k in range(n)) + \
                    (1 - pw) * salvage_units(trad, ts, n - 1, b)
            scrap[who] = tot / len(seeds)
        pod = 0
        for ts in seeds:
            it, n = kill_cargo(ts, LOOT_KILL | tier, es['model'])
            pod += n * unit(st, it)
        rows.append(dict(hull=nm, p_salv=pw, scrap=scrap,
                         cr_stn=scrap['none'] * unit(st, I_SCRAP), cr_yard=scrap['none'] * unit(yd, I_SCRAP),
                         cr_magpie_yard=scrap['magpie'] * unit(yd, I_SCRAP),
                         p_pod=S.CARGO_CH[md] / 256, cr_pod=pod / len(seeds)))
    return rows, unit(st, I_SCRAP), unit(yd, I_SCRAP)


def earn_places(tier=0):
    """A WRECK's and a BELT's take, priced (12.10.10; `rrship.py earn`): over
    every place key, the units (a wreck's with no bonus, GLEANER's and
    MAGPIE's), their CR at a station and a yard, the pod's chance and its CR
    (a tier-0 kill pod's, tsrc 0). -> {kind: dict}."""
    lvl = STN_NUM['level'][tier]

    def unit(it, yard=False):
        p = max(1, ITEMS[it]['value'] * lvl // 100) * STN_NUM['sell'] // 100
        return p * STN_NUM['yard'] // 100 if it == I_SCRAP and yard else p
    keys = range(0, 0x10000, 37)
    out = {}
    for kind in (N_K_WRECK, N_K_BELT):
        it = WORK_ITEM[kind]
        u = {w: sum(work_units(kind, k, b) for k in keys) / len(keys)
             for w, b in (('none', 0), ('gleaner', 64), ('magpie', 192))}
        pk = [k for k in keys if work_pod(kind, k)]
        pod = sum(n * unit(i) for i, n in (kill_cargo(k, LOOT_KILL, 0) for k in pk)) / max(1, len(pk))
        out[kind] = dict(item=ITEMS[it]['name'], units=u, cr_stn=u['none'] * unit(it),
                         cr_yard=u['none'] * unit(it, True), p_pod=len(pk) / len(keys), cr_pod=pod)
    return out


def tradecheck_main(args):
    """`tradecheck [N [POLICY_N]] [--reds] [--strict]`: the sweep, its
    numbers, and with --reds every red arm (each must FAIL) over a smaller
    sweep; --strict holds TRADE_TARGET and SMUGGLE_TARGET too (the balance
    pass's acceptance, C2: at C0's starting values they are MEASURED)"""
    reds = '--reds' in args
    nums = [int(x) for x in args if x.isdigit()]
    n = nums[0] if nums else 2000
    pn = nums[1] if len(nums) > 1 else min(n, 200)
    ok, M = tradecheck(n, policy_n=pn, strict='--strict' in args)
    for k, v in M.items():
        print('  %-18s %s' % (k, v))
    print('rrship tradecheck', 'OK' if ok else 'FAILED', '(galaxies 1-%d, policies 1-%d)' % (n, pn))
    if reds:
        for r in TRADE_REDS:
            rok, _ = tradecheck(min(n, 60), red=r, quiet=True, policy_n=min(pn, 30))
            print('  red arm %-10s %s' % (r, 'FAILED, as it must' if not rok else 'PASSED - NOT CAUGHT'))
            ok = ok and not rok
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('cmd', nargs='?')
    ap.add_argument('args', nargs='*')
    a, extra = ap.parse_known_args()
    if extra and a.cmd != 'tradecheck':
        ap.error('unrecognized arguments: %s' % ' '.join(extra))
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
        data = folder_of(a.args[0]) if os.path.isdir(a.args[0]) else None
        for n, (why, rec) in enumerate(load_save(data), 1):
            print(' | '.join(box_lines(n, why, rec)))
    elif a.cmd == 'emit':
        emit(a.args[0])
    elif a.cmd == 'emit-fence':
        emit_fence(a.args[0])
    elif a.cmd == 'earn':           # (RR_SIMVER 39) salvage and pods, priced
        tier = int(a.args[0]) if a.args else 0
        rows, us, uy = earn_table(tier)
        print('THE FIRST WAYS TO EARN at danger tier %d (level %d%%): SCRAP sells for %d CR a '
              'unit at a station, %d at a RECYCLING YARD' % (tier, STN_NUM['level'][tier], us, uy))
        print('%-8s %6s %6s %6s %6s %7s %7s %7s %6s %7s %8s' % (
            'hull', 'P full', 'scrap', '+GLN', 'MAGPIE', 'CR stn', 'CR yard', 'MAG yd',
            'P pod', 'CR pod', 'CR/kill'))
        for r in rows:              # (RR_SIMVER 47: scrap is a KILL's - every
            ek = r['cr_stn'] + r['p_pod'] * r['cr_pod']     # kill a load)
            print('%-8s %5.0f%% %6.1f %6.1f %6.1f %7.1f %7.1f %7.1f %5.0f%% %7.1f %8.1f' % (
                r['hull'], 100 * r['p_salv'], r['scrap']['none'], r['scrap']['gleaner'],
                r['scrap']['magpie'], r['cr_stn'], r['cr_yard'], r['cr_magpie_yard'],
                100 * r['p_pod'], r['cr_pod'], ek))
        for kind, r in sorted(earn_places(tier).items()):
            print('%-8s %s %4.1f (+GLN %4.1f, MAGPIE %4.1f), %5.1f CR at a station, %5.1f at a yard; '
                  'a pod %2.0f%% (%5.1f CR); once a run' % (
                      'WRECK' if kind == N_K_WRECK else 'BELT', r['item'], r['units']['none'],
                      r['units']['gleaner'], r['units']['magpie'], r['cr_stn'], r['cr_yard'],
                      100 * r['p_pod'], r['cr_pod']))
        print('against: a lane %d CR (2 jump fuel, the typical lane, at %d), a unit of subspace fuel %d CR, a hull '
              'point %d CR, a breached section %d CR' % (
                  2 * FUEL['price_j'], FUEL['price_j'], FUEL['price_s'],
                  STN_NUM['repair_hull'], STN_NUM['repair_cell']))
    elif a.cmd == 'tradecheck':     # (REGULUS-SPEC 28.8, 28.11.13, 28.12.8; wave C0)
        sys.exit(0 if tradecheck_main(a.args + extra) else 1)
    elif a.cmd == 'stn':
        emit_trade(a.args[0])
        n = emit_stn(a.args[0])
        print('rrship: rrstn.inc, the outlines %d bytes' % n)
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
