#!/usr/bin/env python3
"""rrsim.py - Regulus Run's reference simulation (REGULUS-PLAN 6.4).

    python3 tools/rrsim.py --selfcheck
    python3 tools/rrsim.py fight --player fighter --enemy gunship --seed 7
                                 [--ticks 6000] [--passive] [--out F.rrc]
                                 [--png F.png] [--ascii N]
    python3 tools/rrsim.py play F.rrc
    python3 tools/rrsim.py sweep [--seeds 20] [--ticks 6000] [--passive]
    python3 tools/rrsim.py layout         the state block, offset by offset
    python3 tools/rrsim.py emit DIR       DIR/rrsim.inc for the FLT module
    python3 tools/rrsim.py ring DUMP [--out F.rrc]   a guest flight's input
                                          ring (STATE, RRST_REC) replayed
    python3 tools/rrsim.py ops            8088 cost estimate, worst-case tick
    python3 tools/rrsim.py drift          100,000-tick basis drift check
    python3 tools/rrsim.py extremes       16-bit overflow probes

Standard library only. THIS FILE IS NORMATIVE for the simulation tick: the
FLT module (apps/regulus/) must equal it checksum for checksum on every
recording. Every rule is 16-bit integer arithmetic of the kind an 8088 does
cheaply, every wrap and shift is written the way the CPU does it, and
nothing reads a clock, a pixel or any generator but the simulation's own
LCG. When the guest and this file disagree the guest is wrong, unless this
file is changed on purpose and RR_SIMVER bumped.

THE RULES THE ASSEMBLY COPIES EXACTLY
=====================================

Units and frame. Positions are half-metres ("hu"): a signed 16-bit integer
word and an unsigned fraction byte, stored frac, int lo, int hi (a
little-endian s24 in 1/256 hu). Speeds and bolt velocities are s16 8.8 hu
per tick. Basis vectors and backdrop directions are s2.14 (16384 = 1.0).
x right, y up, z forward; everything is relative to the player and in the
player's frame; the player never moves or turns in the data. The tick is
36.41 Hz.

Arithmetic (SAR = arithmetic shift right, floor):
  rsh(v, k)    = (v + (1 << (k-1))) SAR k                   rounded shift
  rot3(a, b, k):  a -= rsh(b, k+1)
                  b += rsh(a, k)
                  a -= rsh(b, k+1)
               each step uses the value the previous step wrote: three
               shears, determinant exactly 1, turning (a, b) by about 2^-k
               rad along an ellipse within 2^-(2k+2) of the circle. All on
               s16. (RR_SIMVER 2 matched sin to tan with a fourth term,
               - rsh(a, 3k+2), and turned the enemy position as the whole
               s24; RR_SIMVER 3 dropped both: the 48-tick
               re-orthonormalisation absorbs the slow drift of a basis, and
               a position is moved by the fight far faster than it drifts.)
  rot2(a, b, k):  a -= rsh(b, k); b += rsh(a, k)        two shears, for a
               bolt's velocity only: a 150-tick vector does not care that
               its ellipse swings 2^-(k+1)
  mul14(a, b)  = (a * b) SAR 14              32-bit imul product
  mulhi(a, b)  = (a * b) SAR 16              = DX after imul
  rlen(x,y,z)  a >= b >= c the magnitudes (unsigned; |-32768| = 32768):
               a - (a>>4) + (b>>2) + (b>>3) + (b>>6) + (c>>2) + (c>>5)
               within -7% .. +6% of the true length; rlen(x, y, 0) is 2D
  LCG          s = s * 25173 + 13849 mod 2^16, a draw returns s >> 8; ONE
               draw per random decision, at the points marked DRAW

The phase. `ph` cycles 0, 1, 2 (one tick each) and `cyc` counts completed
cycles (mod 256). The ENEMY's work is spread over the phases (below); its
turns use bit (cyc & 7) of its turn_duty and the shift turn_k.

The player's turn (RR_SIMVER 6). An axis is HELD when exactly one of its two
input bits is; n is the count of held axes. At most ONE player turn a tick,
so three held axes cost what one does. The ship OWES turn_rate / 256 half
steps a tick per held axis (`tacc`, u8, carries the fraction):
    owed = tacc + n * turn_rate                 (0 .. 1020)
    pay  = min(owed >> 8, 2)                    0 none, 1 a half step
                                                (shift turn_k + 1), 2 a
                                                whole step (shift turn_k)
    tacc = min(owed - (pay << 8), 255)
and with nothing held tacc = 0 (a one-frame tap always turns the same).
A paid turn goes to the first HELD axis at or after `tnext` (0 pitch,
1 yaw, 2 roll, cyclically), and tnext becomes the axis after it: a round
robin among the held axes. One held axis owes at most one half step a tick,
so it turns in half steps on 2 ticks of 3 (the fighter, the gunship) or 1
of 2 (the raider), evenly spread: never the whole-cycle pauses of the
phase rule before it (RR_SIMVER 5 and earlier: an axis turned only on its
own phase, a third of the ticks, in whole steps, so a frame of two or three
ticks held one step or none). Each held axis turns at the ship's rate
whether one, two or three are held. Pairs (the first named is the one
shifted first):
    pitch +1 (nose up)     rot3(y, z)       pitch -1  rot3(z, y)
    yaw   +1 (nose right)  rot3(x, z)       yaw   -1  rot3(z, x)
    roll  +1 (right down)  rot3(x, y)       roll  -1  rot3(y, x)
A player turn rotates, in order: the enemy position (rot3 on its integer
words, fractions untouched), the enemy X, Y, Z, each LIVE bolt 0..3 (its
position the same way, then its velocity by rot2). E, the enemy's velocity,
is NOT turned (phase 0 works it out afresh). The backdrops are not in the
block at all (RR_SIMVER 4): they are cosmetic, FLT's to place from the
area's table and the player's orientation, which it keeps outside the block
(AREAS below, REGULUS-SPEC 12.6).

The enemy's work is spread over the cycle (RR_SIMVER 3), so no tick carries
all of its multiplies: phase 0 turns its pitch, works out E and fires;
phase 1 turns its yaw and takes its view of the player, T; phase 2 decides
(steering by T) and runs the timers and the re-orthonormalisation.

The tick, in order (tick() is the authority, and its comments number these):
  0  result != 0: tick += 1, nothing else (a finished fight is frozen)
  1  events = 0; input &= 0x07FF
  2  player turn: tacc, the round robin (above)
  4  thrust: up alone +accel to speed_max; down alone -accel to -rev_max
  5  phase 2: the enemy decides (decide(), unless flags bit 0)
  6  phases 0, 1, if bit (cyc & 7) of the enemy duty: phase 0 its pitch
     (+1 rot3 of vector pair (Y, Z), -1 (Z, Y)); phase 1 its yaw (+1 (X, Z),
     -1 (Z, X)): rot3 per component, x then y then z. Then phase 1:
     T = locals_of(-P) (take_view); phase 0: E[c] = mul14(espeed, Z[c]),
     and unless flags bit 0, in APPROACH, ATTACK or CIRCLE, its mounts
     try to fire (enemy_try_fire, against T)
  7  enemy speed toward ewant by accel
  8  motion: P[c] += E[c]; P.z -= pspeed (s24 adds of a sign-extended 8.8)
  9  range = rlen(P ints); bump below (bump_p + bump_e) * 2 hu: P[c] +=
     (P int[c] SAR 2) << 8, or P.z int += 64 if range < 8; first tick of
     an episode (bump_cool 0): EV_BUMP, both shields -4 (not below 0),
     bump_cool = 36. Fence: range >= FENCE (29,000) sets far_timer to 182;
     else range > 24000 counts it up, else it is 0. far_timer >= 182 ends
     the contact (enemy escaped if in FLEE, else contact lost)
  10 player fire: mount 0 on input bit 8, then mount 1 on bit 9
  11 bolts n = tick & 1, then n + 2 (RR_SIMVER 3: half the bolts a tick):
     a live bolt moves two ticks' worth (pos += 2 vel, pos.z -= 2 pspeed,
     life -= 2 to 0; at 0 it is dead and tests nothing), then tests its hit
     over that step (bolt_hit, q = dv SAR 9). A new bolt lives min(life,
     (range >> 5) + BOLT_SPARE) ticks: a little past the range it was
     fired at
  12 the player's cooldowns -1 (to 0); phase 2: the enemy's cooldowns and
     bump_cool -3 (to 0), hit_age +3 (to 255), delays -3 (to 0), shields +
     rech when the delay is 0 and (cyc & 3) == 0, energy + rech
  13 phase 2 with (cyc & 15) < 5: re-orthonormalisation stage cyc & 15
  14 enemy hull 0 -> won, else player hull 0 -> lost; alarm; events;
     tick += 1; ph, cyc advance

Weapons. Beam: instant; hits when the target centre is within its apparent
radius of the crosshair, in normalised view units (u = x / z * 1024):
d * 1024 <= ((A(r) * hit_radius) SAR 5) * z, z > 0, where d = rlen(x, y, 0)
and A() is ATAB (below). Damage dmg - (r SAR 10), not below dmg SAR 1.
Bolt: player bolts fly along the nose at (speed << 8) + pspeed; enemy
mounts are turrets aimed at a lead point (one DIV a shot), and fire when
the player itself (T) is inside the profile's cone; a hit is a pass within
hit_radius + 16 hu during the bolt's two-tick step, sampled at four points.
Damage takes shields first, then hull.

Units are counted, never timed: nothing here knows a pixel or an adapter.
"""
import argparse
import math
import os
import struct
import sys
import zlib

RR_SIMVER = 6           # 2: four bolts, backdrops not turned, one bolt loop
                        # 3: rot3 without the 3k+2 term, the enemy position
                        #    turned on its integer words, the fence on range
                        # 4: the four backdrop directions out of the block
                        #    (cosmetic: FLT's, REGULUS-SPEC 12.6)
                        # 5: 4 and the size curve's third tuning, merged
                        # 6: the player's turn: one a tick to a HELD axis,
                        #    round robin, half steps by turn_rate (tacc)
MAX_BOLTS = 4

# ---------------------------------------------------------------------------
# integer helpers: what the CPU does
# ---------------------------------------------------------------------------

STRICT = False          # raise on a wrap that the design says cannot happen


class Overflow(Exception):
    pass


def s16(v, what='s16'):
    if STRICT and not -32768 <= v <= 32767:
        raise Overflow('%s overflow: %d' % (what, v))
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s24(v, what='s24'):
    if STRICT and not -0x800000 <= v <= 0x7FFFFF:
        raise Overflow('%s overflow: %d' % (what, v))
    v &= 0xFFFFFF
    return v - 0x1000000 if v & 0x800000 else v


def rsh(v, k):
    """Rounded arithmetic shift: (v + 2^(k-1)) SAR k. v is s16."""
    return s16(v + (1 << (k - 1)), 'rsh') >> k


def rsh24(v, k):
    """The same on an s24 (a position in 1/256 hu)."""
    return s24(v + (1 << (k - 1)), 'rsh24') >> k


def w16(v):
    """A plain 16-bit wrap (sub/add with no overflow check): used where the
    wrap is proved harmless."""
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def mul14(a, b):
    return s16((a * b) >> 14, 'mul14')


def mulhi(a, b):
    return (a * b) >> 16          # DX of imul: always fits


def iabs(v):
    return -v if v < 0 else v     # abs(-32768) = 32768, read unsigned


def rlen(x, y, z):
    a, b, c = iabs(x), iabs(y), iabs(z)
    if a < b:
        a, b = b, a
    if b < c:
        b, c = c, b
    if a < b:
        a, b = b, a
    v = a - (a >> 4) + (b >> 2) + (b >> 3) + (b >> 6) + (c >> 2) + (c >> 5)
    if STRICT and v > 0xFFFF:
        raise Overflow('rlen %d' % v)
    return v & 0xFFFF


# ---------------------------------------------------------------------------
# op counter (the 8088 cost model)
# ---------------------------------------------------------------------------

class Ops:
    """Counts the instructions the assembly is expected to execute.

    mem:  instructions with a memory operand (load, store, or RMW counted
          once; an RMW is billed as 1.5 of them)
    alu:  register-only add/sub/cmp/logic/mov/jcc
    shb:  shift BITS done by `sar reg, cl` (4 cycles each + 8 a shift)
    shi:  shift instructions
    mul:  16x16 imul
    """
    MEM, ALU, SHB, SHI, MUL = 28, 8, 4, 8, 180

    def __init__(self):
        self.reset()

    def reset(self):
        self.mem = self.alu = self.shb = self.shi = self.mul = 0

    def cycles(self):
        return (self.mem * self.MEM + self.alu * self.ALU + self.shb * self.SHB
                + self.shi * self.SHI + self.mul * self.MUL)

    def snap(self):
        return (self.mem, self.alu, self.shb, self.shi, self.mul)


OPS = None


def C(mem=0, alu=0, shi=0, shb=0, mul=0):
    if OPS is not None:
        OPS.mem += mem
        OPS.alu += alu
        OPS.shi += shi
        OPS.shb += shb
        OPS.mul += mul


# ---------------------------------------------------------------------------
# the range -> apparent-size table (REGULUS-COMBAT-PLAN 5.5)
# ---------------------------------------------------------------------------
# Normalised view units: u = x / z * 1024, so the view's half-height is 512
# units on every adapter; only the renderer maps units to pixels. A(r) is the
# apparent radius, in view units, of a reference hull of radius HR_REF hu at
# true range r: half the REF_LATTICE length's share of the view height, read
# out of tools/rrtables.py's RANGE table - THE SAME QUANTISED SCALE the
# renderer draws with, so what you see is what you hit, and the two tables
# cannot disagree (one curve, one set of constants: rrtables.CEIL_FRAC,
# FIGHT_FRAC, FLOOR_FRAC, R_BUMP, R_FIGHT, R_STRETCH).
#
# Two zones: r < 5120 indexed r >> 5 (160 words), then (r - 5120) >> 8,
# clamped to the last of 92 words; each word is A at its step's midpoint.

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as RT   # noqa: E402

HR_REF = 32          # hu: the reference radius A() is quoted for
R_BUMP = RT.R_BUMP   # 150 m
R_FIGHT = RT.R_FIGHT  # 2.5 km
R_BREAK = RT.R_STRETCH  # 12 km: the floor, and the break band beyond it
FENCE = 29000        # a range (rlen) at or past this ends the contact at
                     # once: rlen >= 0.93 |P|, so every |P int| stays under
                     # 31,200 and a turn (rot_pos, on s16) cannot wrap
BREAK_TICKS = 182    # 5 s


def _a_of(r):
    S = RT.scale_for_range(r)
    return RT.rnd(S * RT.REF_LATTICE * 512 / ((1 << 19) * RT.VIEW_TAN_H))


def build_atab():
    tab = [_a_of(i * 32 + 16) for i in range(160)]
    tab += [_a_of(5120 + j * 256 + 128) for j in range(92)]
    return [min(v, 255) for v in tab]     # a byte in the assembly's table


ATAB = build_atab()


def atab(r):
    if r < 5120:
        i = r >> 5
    else:
        i = 160 + min(91, (r - 5120) >> 8)
    C(mem=1, alu=4, shi=1, shb=5)
    return ATAB[i]


def beam_hits(d, z, r, hit_radius):
    """The crosshair test: d lateral, z depth (same units), r true range.
    Hit iff z > 0 and d * 1024 <= R_app * z, R_app = (A(r) * hr) >> 5."""
    C(alu=3)
    if z <= 0:
        return False
    rapp = (atab(r) * hit_radius) >> 5
    C(mul=2, alu=8, shi=2, shb=15)
    return (d << 10) <= rapp * z


# ---------------------------------------------------------------------------
# the state block: an explicit little-endian layout
# ---------------------------------------------------------------------------

WEAPON = [('kind', 'u8'), ('dmg', 'u8'), ('cool', 'u8'), ('energy', 'u8'),
          ('range', 'u8'),     # x128 hu; no fire at or past it
          ('speed', 'u8'),     # bolt: hu per tick
          ('life', 'u8'),      # bolt: ticks
          ('lead', 'u8')]      # bolt: lead time = range >> lead
STAT = [('speed_max', 's16'), ('rev_max', 's16'), ('accel', 'u16'),
        ('turn_k', 'u8'), ('turn_duty', 'u8'),
        ('shield_max', 'u16'), ('shield_rech', 'u8'), ('shield_delay', 'u8'),
        ('hull_max', 'u16'), ('energy_max', 'u16'),
        ('energy_rech', 'u8'), ('hit_radius', 'u8'),
        ('w', WEAPON, 2),
        ('bump', 'u8'),        # x2 hu; bump range = (player + enemy) * 2
        ('model', 'u8'), ('profile', 'u8'),
        ('turn_rate', 'u8')]   # flown by the player: half steps a tick, /256
PROFILE = [('attack_r', 'u8'),   # x64 hu: APPROACH -> ATTACK inside this
           ('break_r', 'u8'),    # x8 hu: ATTACK/CIRCLE -> BREAK inside this
           ('hold_r', 'u8'),     # x64 hu: CIRCLE closes to this
           ('recall_r', 'u8'),   # x64 hu: past this, back to APPROACH
           ('attack_t', 'u8'), ('break_t', 'u8'),   # decisions (3 ticks)
           ('circle_t', 'u8'), ('evade_t', 'u8'),
           ('evade_ch', 'u8'), ('circle_ch', 'u8'),  # /256
           ('flee_shift', 'u8'), # flee when hull < hull_max >> n; 0 never
           ('fire_tol', 'u8'),   # fire when max(|lx|,|ly|) < lz >> n
           ('cruise_shift', 'u8'),  # cruise = max - (max >> n)
           ('hit_mem', 'u8'),    # ticks a hit is "recent" for EVADE
           ('jump_t', 'u8'),     # FLEE: decisions to charge the drive
           ('extend_t', 'u8')]   # BREAK: decisions flying straight out
BOLT = [('pos', 'p24', 3), ('vel', 's16', 3), ('life', 'u8'),
        ('flags', 'u8'),        # bit0 owner: 0 player, 1 enemy
        ('dmg', 'u8')]
STATE = [('tick', 'u16'), ('seed', 'u16'), ('result', 'u8'),
         ('flags', 'u8'),       # bit0: AI frozen (DBG pins a pose)
         ('events', 'u16'), ('range', 'u16'), ('far_timer', 'u16'),
         ('bump_cool', 'u8'),
         ('ph', 'u8'),          # tick phase: the enemy's 0 pitch, 1 yaw, 2 decide
         ('cyc', 'u8'),         # count of completed phase cycles, wraps
         ('tnext', 'u8'),       # the player's round robin: next axis 0..2
         # player
         ('pspeed', 's16'), ('pshield', 'u16'), ('phull', 'u16'),
         ('penergy', 'u16'), ('pcool', 'u8', 2), ('pdelay', 'u8'),
         ('tacc', 'u8'),        # the player's turn owed, 1/256 half step
         # enemy
         ('P', 'p24', 3), ('espare', 'u8'),
         ('X', 's16', 3), ('Y', 's16', 3), ('Z', 's16', 3),
         ('espeed', 's16'), ('ewant', 's16'), ('eshield', 'u16'),
         ('ehull', 'u16'), ('eenergy', 'u16'), ('ecool', 'u8', 2),
         ('edelay', 'u8'), ('ai', 'u8'), ('ai_timer', 'u8'),
         ('tpitch', 's8'), ('tyaw', 's8'), ('side', 's8'),
         ('hit_age', 'u8'), ('espare2', 'u8'),
         ('T', 's16', 3),       # the player in the enemy's frame (phase 1)
         ('E', 's16', 3),       # its displacement a tick, 8.8 (phase 0)
         ('bolt', BOLT, MAX_BOLTS),
         ('pstat', STAT, 1), ('estat', STAT, 1),
         ('prof', PROFILE, 1)]

SIZES = {'u8': 1, 's8': 1, 'u16': 2, 's16': 2, 'p24': 3}
FMT = {'u8': 'B', 's8': 'b', 'u16': 'H', 's16': 'h'}


class Rec:
    """A record of named fields (a group in the layout)."""

    def __init__(self, spec):
        for name, kind, *n in spec:
            cnt = n[0] if n else 1
            if isinstance(kind, list):
                v = [Rec(kind) for _ in range(cnt)]
                setattr(self, name, v if cnt > 1 else v[0])
            else:
                setattr(self, name, [0] * cnt if cnt > 1 else 0)

    def copy(self):
        return unpack_into(Rec(STATE), STATE, pack(self))


def _size(spec):
    t = 0
    for name, kind, *n in spec:
        cnt = n[0] if n else 1
        t += (_size(kind) if isinstance(kind, list) else SIZES[kind]) * cnt
    return t


def _walk(spec, base=0, prefix=''):
    """Yield (offset, dotted name, kind) for every scalar of a layout."""
    off = base
    for name, kind, *n in spec:
        cnt = n[0] if n else 1
        for i in range(cnt):
            nm = prefix + name + ('[%d]' % i if cnt > 1 else '')
            if isinstance(kind, list):
                yield from _walk(kind, off, nm + '.')
                off += _size(kind)
            else:
                yield off, nm, kind
                off += SIZES[kind]


STATE_SIZE = _size(STATE)
STAT_SIZE = _size(STAT)


def _items(rec, spec):
    for name, kind, *n in spec:
        cnt = n[0] if n else 1
        v = getattr(rec, name)
        vals = v if cnt > 1 else [v]
        for x in vals:
            yield kind, x


def _pack_into(buf, rec, spec):
    for kind, x in _items(rec, spec):
        if isinstance(kind, list):
            _pack_into(buf, x, kind)
        elif kind == 'p24':
            x &= 0xFFFFFF
            buf += bytes((x & 0xFF, (x >> 8) & 0xFF, x >> 16))
        else:
            buf += struct.pack('<' + FMT[kind], x)


def pack(rec):
    buf = bytearray()
    _pack_into(buf, rec, STATE)
    assert len(buf) == STATE_SIZE
    return bytes(buf)


def unpack_into(rec, spec, data, pos=0):
    def rd(kind, pos):
        if kind == 'p24':
            v = data[pos] | data[pos + 1] << 8 | data[pos + 2] << 16
            return (v - 0x1000000 if v & 0x800000 else v), pos + 3
        return struct.unpack_from('<' + FMT[kind], data, pos)[0], pos + SIZES[kind]

    def go(rec, spec, pos):
        for name, kind, *n in spec:
            cnt = n[0] if n else 1
            if isinstance(kind, list):
                subs = getattr(rec, name)
                subs = subs if cnt > 1 else [subs]
                for s in subs:
                    pos = go(s, kind, pos)
            else:
                vals = []
                for _ in range(cnt):
                    v, pos = rd(kind, pos)
                    vals.append(v)
                setattr(rec, name, vals if cnt > 1 else vals[0])
        return pos
    go(rec, spec, pos)
    return rec


def crc16(data, crc=0xFFFF):
    """CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, no reflection."""
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def checksum(st):
    return crc16(pack(st))


# ---------------------------------------------------------------------------
# constants: input word, events, AI states, weapon kinds, results
# ---------------------------------------------------------------------------

IN_PITCH_UP, IN_PITCH_DN = 0x0001, 0x0002
IN_YAW_L, IN_YAW_R = 0x0004, 0x0008
IN_ROLL_L, IN_ROLL_R = 0x0010, 0x0020
IN_THR_UP, IN_THR_DN = 0x0040, 0x0080
IN_FIRE1, IN_FIRE2 = 0x0100, 0x0200
IN_NEXT = 0x0400          # next target: reserved, no effect with one enemy
IN_MASK = 0x07FF          # bits 11-15 reserved: the sim ignores them

EV_P_BEAM, EV_P_BOLT, EV_E_BEAM, EV_E_BOLT = 0x0001, 0x0002, 0x0004, 0x0008
EV_E_SHIELD, EV_E_HULL, EV_P_SHIELD, EV_P_HULL = 0x0010, 0x0020, 0x0040, 0x0080
EV_BUMP, EV_E_DEAD, EV_P_DEAD, EV_E_JUMP = 0x0100, 0x0200, 0x0400, 0x0800
EV_LOST, EV_P_BEAM_HIT, EV_E_BEAM_HIT, EV_ALARM = 0x1000, 0x2000, 0x4000, 0x8000

AI_APPROACH, AI_ATTACK, AI_BREAK, AI_CIRCLE, AI_EVADE, AI_FLEE = range(6)
AI_NAMES = ['APPROACH', 'ATTACK', 'BREAK', 'CIRCLE', 'EVADE', 'FLEE']

WK_NONE, WK_BEAM, WK_BOLT = 0, 1, 2

RES_NONE, RES_WON, RES_LOST, RES_E_ESCAPED, RES_P_ESCAPED = range(5)
RES_NAMES = ['fighting', 'player won', 'player destroyed', 'enemy escaped',
             'player escaped (contact lost)']

BOLT_SPARE = 40          # ticks a bolt outlives range >> 5 (spawn_bolt)
BOLT_FUSE = 16           # hu added to the target's hit radius for a bolt
BUMP_DMG = 4             # shield points to each ship, once per BUMP_COOL
BUMP_COOL = 36
ALARM_SHIFT = 2          # player hull below hull_max >> 2: alarm event

# ---------------------------------------------------------------------------
# the presets: three ships (both sides) and three AI profiles
# ---------------------------------------------------------------------------


def W(kind, dmg, cool, energy, rng, speed=0, life=0, lead=0):
    return dict(kind=kind, dmg=dmg, cool=cool, energy=energy, range=rng,
                speed=speed, life=life, lead=lead)


# Six presets (REGULUS-COMBAT-PLAN 6.2): three the player flies, three the
# enemy flies. Same hulls, tuned apart: the AI aims in coarse steps every
# third tick, so its ships hit harder and the player's last longer.
#
# Turning (RR_SIMVER 6). The player's ship turns by turn_rate: half steps
# (shift turn_k + 1) a tick per held axis, /256; turn_duty is the ENEMY's
# rule only (a turn on its phase when bit cyc & 7 is set, shift turn_k) and
# a player preset leaves it 0. A turn_rate of 64/3 x the duty's bits is the
# same rate as a duty: 171 is every cycle, 128 six bits in eight, 107 five
# (degrees a second per axis, a held axis: the fighter 43.5, the gunship
# 21.8, the raider 32.6 - as the phase rule's 43.5, 21.7, 32.6). An enemy
# preset carries the turn_rate its duty equals, for SHL's bar only.
SHIPS = {
    # fast, fragile, quick beam
    'fighter': dict(speed_max=3100, rev_max=800, accel=48, turn_k=4,
                    turn_duty=0, turn_rate=171, shield_max=150, shield_rech=2,
                    shield_delay=110, hull_max=120, energy_max=400,
                    energy_rech=3, hit_radius=20,
                    w=[W(WK_BEAM, 2, 12, 8, 22),
                       W(WK_BOLT, 14, 36, 30, 40, 36, 140, 5)],
                    bump=75, model=0, profile=0),
    # slow, tough, bolts first
    'gunship': dict(speed_max=2000, rev_max=600, accel=24, turn_k=5,
                    turn_duty=0, turn_rate=171, shield_max=220, shield_rech=3,
                    shield_delay=130, hull_max=220, energy_max=600,
                    energy_rech=4, hit_radius=30,
                    w=[W(WK_BOLT, 18, 24, 20, 40, 32, 150, 5),
                       W(WK_BEAM, 3, 14, 12, 18)],
                    bump=75, model=1, profile=1),
    # fastest, weakest, turns between the two
    'raider': dict(speed_max=3600, rev_max=900, accel=60, turn_k=4,
                   turn_duty=0, turn_rate=128, shield_max=120, shield_rech=2,
                   shield_delay=90, hull_max=100, energy_max=360,
                   energy_rech=3, hit_radius=18,
                   w=[W(WK_BEAM, 2, 12, 8, 20),
                      W(WK_BOLT, 12, 40, 26, 36, 38, 120, 5)],
                   bump=75, model=2, profile=2),
}
ENEMY_SHIPS = {
    # out-turns the player's fighter (65 deg/s against 43) and hits harder
    'fighter': dict(SHIPS['fighter'], turn_k=3, turn_duty=0xEE, turn_rate=128,
                    shield_max=200, hull_max=160,
                    w=[W(WK_BEAM, 5, 9, 8, 22),
                       W(WK_BOLT, 18, 30, 30, 40, 36, 140, 5)]),
    'gunship': dict(SHIPS['gunship'], turn_k=4, turn_duty=0xB6, turn_rate=107,
                    shield_max=260, hull_max=260,
                    w=[W(WK_BOLT, 19, 21, 20, 40, 32, 150, 5),
                       W(WK_BEAM, 5, 12, 12, 18)]),
    'raider': dict(SHIPS['raider'], turn_k=3, turn_duty=0xB6, turn_rate=107,
                   shield_max=150, hull_max=130,
                   w=[W(WK_BEAM, 5, 9, 8, 20),
                      W(WK_BOLT, 16, 32, 26, 36, 38, 120, 5)]),
}
SHIP_NAMES = ['fighter', 'gunship', 'raider']

PROFILES = [
    # fighter: makes passes, breaks short, rarely circles, never flees
    dict(attack_r=40, break_r=50, hold_r=36, recall_r=70, attack_t=36,
         break_t=10, circle_t=16, evade_t=7, evade_ch=80, circle_ch=50,
         flee_shift=0, fire_tol=2, cruise_shift=2, hit_mem=36, jump_t=0, extend_t=16),
    # gunship: stands off and circles, bolts at a lead
    dict(attack_r=48, break_r=60, hold_r=30, recall_r=64, attack_t=40,
         break_t=8, circle_t=40, evade_t=5, evade_ch=24, circle_ch=210,
         flee_shift=0, fire_tol=2, cruise_shift=1, hit_mem=36, jump_t=0, extend_t=16),
    # raider: jinks a lot, flees below half hull
    dict(attack_r=36, break_r=50, hold_r=40, recall_r=70, attack_t=28,
         break_t=12, circle_t=12, evade_t=9, evade_ch=150, circle_ch=30,
         flee_shift=1, fire_tol=2, cruise_shift=2, hit_mem=48, jump_t=96, extend_t=16),
]


def set_stat(rec, d):
    for k, v in d.items():
        if k == 'w':
            for i, wd in enumerate(v):
                for kk, vv in wd.items():
                    setattr(rec.w[i], kk, vv)
        else:
            setattr(rec, k, v)


def set_prof(rec, d):
    for k, v in d.items():
        setattr(rec, k, v)


def unit14(v):
    n = math.sqrt(sum(c * c for c in v))
    return [int(round(c * 16384 / n)) for c in v]


def new_state(player='fighter', enemy='gunship', seed=1):
    """A Skirmish start: the enemy 2 km ahead, offset by one draw,
    flying toward the player."""
    st = Rec(STATE)
    st.seed = seed & 0xFFFF
    set_stat(st.pstat, SHIPS[player])
    set_stat(st.estat, ENEMY_SHIPS[enemy])
    set_prof(st.prof, PROFILES[ENEMY_SHIPS[enemy]['profile']])
    ps, es = st.pstat, st.estat
    st.pspeed = ps.speed_max >> 1
    st.pshield, st.phull, st.penergy = ps.shield_max, ps.hull_max, ps.energy_max
    st.eshield, st.ehull, st.eenergy = es.shield_max, es.hull_max, es.energy_max
    d = draw(st)                              # draw 0: the lateral offset
    st.P = [((d - 128) * 12) << 8, (((d & 15) - 8) * 40) << 8, 4000 << 8]
    st.X, st.Y, st.Z = [-16384, 0, 0], [0, 16384, 0], [0, 0, -16384]
    st.espeed = st.ewant = es.speed_max - (es.speed_max >> 2)
    st.E = [mul14(st.espeed, st.Z[c]) for c in range(3)]
    st.ai = AI_APPROACH
    st.hit_age = 255
    st.range = rlen(st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8)
    return st


# ---------------------------------------------------------------------------
# the tick
# ---------------------------------------------------------------------------

def draw(st):
    st.seed = (st.seed * 25173 + 13849) & 0xFFFF
    C(mul=1, mem=2, alu=2)
    return st.seed >> 8


PAIRS = {(0, 1): (1, 2), (0, -1): (2, 1), (1, 1): (0, 2), (1, -1): (2, 0),
         (2, 1): (0, 1), (2, -1): (1, 0)}


def rot3(a, b, k):
    """The three-shear rotation of (a, b), s16 (RR_SIMVER 3):
        a -= rsh(b, k+1)
        b += rsh(a, k)
        a -= rsh(b, k+1)
    Three shears: the determinant is exactly 1, so nothing spirals, and a
    single axis turns along an ellipse within 2^-(2k+2) of the circle. Turns
    about different axes do not compose to an exact rotation (sin t and
    2 tan(t/2) differ by O(2^-3k)): the basis drifts slowly and the 48-tick
    re-orthonormalisation absorbs it; a position or a bolt is moved by the
    fight far more than it drifts. (RR_SIMVER 2 matched sin to tan with a
    third term, rsh(a, 3k+2) - a 14-bit shift on every rotation.)"""
    a = s16(a - rsh(b, k + 1), 'rot')
    b = s16(b + rsh(a, k), 'rot')
    a = s16(a - rsh(b, k + 1), 'rot')
    return a, b


# Cost per vector-axis: two loads, three steps of copy, add-round, sar cl,
# add/sub, two stores.
ROT_COST = dict(mem=4, alu=12, shi=3)


def rot_vec16(v, i, j, k):
    v[i], v[j] = rot3(v[i], v[j], k)
    C(shb=(k + 1) * 2 + k, **ROT_COST)


def rot2(a, b, k):
    """The two-shear turn of (a, b), s16 (RR_SIMVER 3), for a bolt's
    velocity: a -= rsh(b, k); b += rsh(a, k). The determinant is 1 and one
    axis turns along an ellipse (lengths swing +-2^-(k+1), the direction
    by under 2^-(k+2) rad) - harmless for a vector that lives 150 ticks at
    most, and a third cheaper than rot3."""
    a = s16(a - rsh(b, k), 'rot')
    b = s16(b + rsh(a, k), 'rot')
    return a, b


def rot_vel(v, i, j, k):
    v[i], v[j] = rot2(v[i], v[j], k)
    C(shb=2 * k, mem=4, alu=8, shi=2)


def rot_pos(p, i, j, k):
    """A position (the enemy's or a bolt's, s24 in 1/256 hu): rot3 on the
    integer words, fractions untouched (RR_SIMVER 3: the enemy's position
    turned as the whole s24 before). The words stay inside s16 because the
    fence ends a contact whose range reaches FENCE (see tick() step 9)."""
    ai, bi = rot3(p[i] >> 8, p[j] >> 8, k)
    p[i] = (ai << 8) | (p[i] & 0xFF)
    p[j] = (bi << 8) | (p[j] & 0xFF)
    C(shb=(k + 1) * 2 + k, **ROT_COST)


rot_bolt = rot_pos


def rot_pair(A, B, k):
    """Vector pair (the enemy's own turn), componentwise rot3(A[c], B[c])."""
    for c in range(3):
        A[c], B[c] = rot3(A[c], B[c], k)
        C(shb=(k + 1) * 2 + k, **ROT_COST)


TURN_HOOK = None        # cosmetic: the orientation FLT keeps (Orient, AREAS)


def player_turn(st, a, d, k):
    i, j = PAIRS[(a, d)]
    if TURN_HOOK:
        TURN_HOOK(i, j, k)
    rot_pos(st.P, i, j, k)
    rot_vec16(st.X, i, j, k)
    rot_vec16(st.Y, i, j, k)
    rot_vec16(st.Z, i, j, k)
    for b in st.bolt:
        C(mem=1, alu=2)
        if b.life:
            rot_bolt(b.pos, i, j, k)
            rot_vel(b.vel, i, j, k)


TURN_LOG = None         # host-only: a list the ticks append (a, d, k) to


def held_axes(inp):
    """-> [d0, d1, d2]: each axis's direction, +1, -1 or 0 (neither bit or
    both). Pitch's first bit is +1 (nose up); yaw's and roll's first bit
    is the LEFT one, so -1."""
    out = []
    for a in range(3):
        d = ((inp >> (2 * a)) & 1) - ((inp >> (2 * a + 1)) & 1)
        out.append(-d if a else d)
    return out


def turn_rule(st, inp):
    """Step 2: the player's turn (RR_SIMVER 6, the header's rule). Returns
    (axis, d, k) of the turn made, or None."""
    ps = st.pstat
    ds = held_axes(inp)
    n = 3 - ds.count(0)
    C(alu=6, shi=1)
    if not n:
        st.tacc = 0
        C(mem=1, alu=1)
        return None
    owed = st.tacc + n * ps.turn_rate
    pay = min(owed >> 8, 2)
    st.tacc = min(owed - (pay << 8), 255)
    C(mem=4, alu=14 + n)
    if not pay:
        return None
    a = st.tnext
    while not ds[a]:
        a = a + 1 if a < 2 else 0
        C(alu=7, shi=1, shb=2 * a)
    st.tnext = a + 1 if a < 2 else 0
    k = ps.turn_k + (2 - pay)
    C(mem=2, alu=16, shi=3, shb=4 * a + 2)
    if TURN_LOG is not None:
        TURN_LOG.append((a, ds[a], k))
    player_turn(st, a, ds[a], k)
    return a, ds[a], k


def damage(st, who, dmg):
    """Shields, then hull. who 0 = player, 1 = enemy. Returns event bits."""
    C(mem=6, alu=6)
    if who == 0:
        st.pdelay = st.pstat.shield_delay
        if st.pshield >= dmg:
            st.pshield -= dmg
            return EV_P_SHIELD
        rem = dmg - st.pshield
        st.pshield = 0
        st.phull = max(0, st.phull - rem)
        return EV_P_HULL
    st.edelay = st.estat.shield_delay
    st.hit_age = 0
    if st.eshield >= dmg:
        st.eshield -= dmg
        return EV_E_SHIELD
    rem = dmg - st.eshield
    st.eshield = 0
    st.ehull = max(0, st.ehull - rem)
    return EV_E_HULL


def beam_damage(w, r):
    """Falls by one point per 1024 hu, never below half."""
    C(alu=5, shi=1, shb=10)
    return max(w.dmg >> 1, w.dmg - (r >> 10))


def free_bolt(st):
    for n, b in enumerate(st.bolt):
        C(mem=1, alu=2)
        if b.life == 0:
            return n
    return -1


def spawn_bolt(st, owner, pos, vel, w):
    n = free_bolt(st)
    if n < 0:
        return False
    b = st.bolt[n]
    b.pos = list(pos)
    b.vel = list(vel)
    # RR_SIMVER 3: a bolt lives until a little past the range it was fired
    # at (a bolt covers 32..38 hu a tick), never past the weapon's life: a
    # miss stops costing a turn and a move a tick soon after it misses
    b.life = min(w.life, (st.range >> 5) + BOLT_SPARE)
    b.flags = owner
    b.dmg = w.dmg
    C(mem=16, alu=4)
    return True


def steer(st, lx, ly, lz):
    """Turn toward a local direction: one decision per axis."""
    tol = (lz >> 4) if lz > 0 else 0
    yaw = 1 if lx > tol else (-1 if lx < -tol else 0)
    pitch = 1 if ly > tol else (-1 if ly < -tol else 0)
    if lz <= 0 and yaw == 0 and pitch == 0:
        yaw = 1
    st.tyaw, st.tpitch = yaw, pitch
    C(mem=2, alu=14, shi=1, shb=5)


def locals_of(st, dx, dy, dz):
    """The vector D (player frame, hu) in the enemy's own frame, hu/4."""
    X, Y, Z = st.X, st.Y, st.Z
    C(mul=9, mem=12, alu=6)
    return (mulhi(dx, X[0]) + mulhi(dy, X[1]) + mulhi(dz, X[2]),
            mulhi(dx, Y[0]) + mulhi(dy, Y[1]) + mulhi(dz, Y[2]),
            mulhi(dx, Z[0]) + mulhi(dy, Z[1]) + mulhi(dz, Z[2]))


def enemy_try_fire(st, T):
    """T: the player in the enemy's frame. Mounts 0 then 1; at most one
    fires. A beam fires when its own crosshair test passes against T; a bolt
    when T is within the profile's cone: max(|Tx|, |Ty|) < Tz SAR fire_tol
    (RR_SIMVER 3: the cone and the steering are on the player itself, not
    on a lead point in the enemy's frame - that cost four multiplies every
    decision; the turret's own aim, below, still leads)."""
    es, pr = st.estat, st.prof
    r = st.range
    for n in range(2):
        w = es.w[n]
        C(mem=4, alu=8)
        if (w.kind == WK_NONE or st.ecool[n] or st.eenergy < w.energy
                or r >= w.range * 128):
            continue
        if w.kind == WK_BOLT:
            C(alu=8, shi=1, shb=pr.fire_tol)
            if T[2] <= 0 or max(iabs(T[0]), iabs(T[1])) >= (T[2] >> pr.fire_tol):
                continue
            # the mount is a turret: the bolt flies at the lead point, at
            # the mount's speed, whatever the enemy's own speed. The flight
            # time is range SAR lead and the player travels along its z, so
            # the lead point is (0, 0, lead) in the player's frame and the
            # aim is A = lead point - P; one DIV:
            # q = (speed << 14) DIV rlen(A); vel = (A * q) SAR 6
            lead = s16((st.pspeed * (r >> w.lead)) >> 8)   # hu
            C(mul=1, alu=6, shi=2, shb=w.lead + 8)
            A = (s16(-(st.P[0] >> 8)), s16(-(st.P[1] >> 8)),
                 s16(lead - (st.P[2] >> 8)))
            q = (w.speed << 14) // max(1, rlen(*A))
            vel = [s16((A[c] * q) >> 6) for c in range(3)]
            C(mul=4, mem=8, alu=30, shi=3, shb=18)
            if not spawn_bolt(st, 1, st.P, vel, w):
                continue
            st.ecool[n] = w.cool
            st.eenergy -= w.energy
            return EV_E_BOLT
        if not beam_hits(rlen(T[0], T[1], 0), T[2], r, st.pstat.hit_radius):
            continue
        st.ecool[n] = w.cool
        st.eenergy -= w.energy
        return (EV_E_BEAM | EV_E_BEAM_HIT
                | damage(st, 0, beam_damage(w, r)))
    return 0


FIRING = (AI_APPROACH, AI_ATTACK, AI_CIRCLE)    # the states whose mounts fire


def take_view(st):
    """Phase 1, after the enemy's yaw: T = the player in the enemy's own
    frame (hu/4), kept in the block for phase 2's decision and phase 0's
    fire."""
    D = (s16(-(st.P[0] >> 8)), s16(-(st.P[1] >> 8)), s16(-(st.P[2] >> 8)))
    st.T = list(locals_of(st, D[0], D[1], D[2]))
    C(mem=9, alu=6)


def decide(st):
    """The enemy's state machine, on every phase-2 tick (12.14 Hz).
    LCG draws, in order, only where marked DRAW. It steers by st.T, the
    player in its own frame as phase 1 took it (take_view), and does not
    fire: its mounts fire on phase 0 (fire_phase). RR_SIMVER 3 split the
    one decision tick in three so no tick carries all of its multiplies."""
    pr, es = st.prof, st.estat
    r = st.range
    pxi, pyi, pzi = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    C(mem=8, alu=8)
    lx, ly, lz = st.T               # steer at the player
    nosed = pzi > 0 and max(iabs(pxi), iabs(pyi)) < (pzi >> 3)
    C(alu=10, shi=1, shb=3)
    ai = st.ai
    ev = 0
    if (ai != AI_FLEE and pr.flee_shift
            and st.ehull < (es.hull_max >> pr.flee_shift)):
        ai = AI_FLEE
        st.ai_timer = pr.jump_t
    C(alu=12, mem=4)
    # off the nose by more than 45 degrees: slow down to turn tighter
    wide = lz <= iabs(lx) + iabs(ly)
    slow = es.speed_max >> 2
    C(alu=6)
    if ai == AI_APPROACH:
        steer(st, lx, ly, lz)
        st.ewant = slow if wide else es.speed_max
        C(alu=8)
        if r < pr.attack_r * 64 and lz > 0:
            ai, st.ai_timer = AI_ATTACK, pr.attack_t
        elif lz < 0 and r < pr.break_r * 16:
            # tailed, close: extend straight out, then come back round
            ai, st.ai_timer = AI_BREAK, pr.extend_t
            st.tyaw = st.tpitch = 0
    elif ai == AI_ATTACK:
        steer(st, lx, ly, lz)
        st.ewant = (slow if wide else
                    es.speed_max - (es.speed_max >> pr.cruise_shift))
        st.ai_timer -= 1
        # break after a head-on pass (the enemy ahead of the player), when
        # about to collide from any side, or when the attack runs too long
        if ((r < pr.break_r * 8 and pzi > 0) or r < pr.break_r * 4
                or st.ai_timer == 0):
            ai = AI_BREAK
            d = draw(st)                                  # DRAW
            st.tyaw = 1 if d & 1 else -1
            st.tpitch = 1 if d & 2 else -1
            st.ai_timer = pr.break_t + pr.extend_t
        elif nosed and st.hit_age < pr.hit_mem:
            if draw(st) < pr.evade_ch:                    # DRAW
                ai, st.ai_timer = AI_EVADE, pr.evade_t
    elif ai == AI_BREAK:
        # turn away (the held directions) while ai_timer > extend_t, then
        # fly straight out; over when the timer runs out or the range
        # passes four times break_r: a pass, not a loop
        st.ewant = es.speed_max
        C(alu=10, mem=2)
        st.ai_timer -= 1
        if st.ai_timer <= pr.extend_t:
            st.tyaw = st.tpitch = 0
        if st.ai_timer == 0 or r > pr.break_r * 32:
            if draw(st) < pr.circle_ch:                   # DRAW
                ai, st.ai_timer = AI_CIRCLE, pr.circle_t
                st.side = 1 if lx >= 0 else -1
            else:
                ai = AI_APPROACH
    elif ai == AI_CIRCLE:
        e = s16(lx - st.side * (iabs(lz) >> 1))
        steer(st, e, ly, lz)
        cruise = es.speed_max - (es.speed_max >> pr.cruise_shift)
        st.ewant = es.speed_max if r > pr.hold_r * 64 else cruise
        st.ai_timer -= 1
        C(alu=8, shi=1, shb=1)
        if r < pr.break_r * 8:
            ai = AI_BREAK
            d = draw(st)                                  # DRAW
            st.tyaw = 1 if d & 1 else -1
            st.tpitch = 1 if d & 2 else -1
            st.ai_timer = pr.break_t + pr.extend_t
        elif st.ai_timer == 0:
            ai, st.ai_timer = AI_ATTACK, pr.attack_t
    elif ai == AI_EVADE:
        d = draw(st)                                      # DRAW
        st.tyaw = (d & 3) - 1 if (d & 3) != 3 else 1
        st.tpitch = ((d >> 2) & 3) - 1 if ((d >> 2) & 3) != 3 else -1
        st.ewant = es.speed_max
        st.ai_timer -= 1
        if st.ai_timer == 0:
            ai = AI_APPROACH
    else:  # AI_FLEE: run while the drive charges, then jump out
        steer(st, -lx, -ly, -lz)
        st.ewant = es.speed_max
        C(alu=6, mem=2)
        if st.ai_timer:
            st.ai_timer -= 1
        else:
            st.result = RES_E_ESCAPED
            ev |= EV_E_JUMP
    if ai not in (AI_FLEE, AI_APPROACH) and r > pr.recall_r * 64:
        ai = AI_APPROACH
    C(alu=6)
    st.ai = ai
    return ev


def bolt_hit(st, b, tx, ty, tz, dvx, dvy, dvz, hr):
    """Did the bolt pass within hr of the target in its two-tick step? R1
    is bolt minus target (int words, hu), dv the relative displacement of
    ONE tick (8.8); four samples R1, R1 - q, R1 - 2q, R1 - 3q, q = 2 dv / 4
    = dv SAR 9."""
    # 16-bit differences: a wrap needs |true difference| > 32767 and
    # lands at >= 7536 in magnitude (both sides < 29000), so the >= 128
    # reject below still rejects it
    rx = w16((b.pos[0] >> 8) - tx)
    ry = w16((b.pos[1] >> 8) - ty)
    rz = w16((b.pos[2] >> 8) - tz)
    C(mem=6, alu=10)
    if max(iabs(rx), iabs(ry), iabs(rz)) >= 128:
        return False
    qx, qy, qz = dvx >> 9, dvy >> 9, dvz >> 9
    C(alu=6, shi=3, shb=30)
    for _ in range(4):
        C(alu=14)
        if rlen(rx, ry, rz) < hr:
            return True
        rx, ry, rz = rx - qx, ry - qy, rz - qz
    return False


def reortho(st, stage):
    """Stage cyc & 15, 0..4, on phase-2 ticks: one stage every 3 ticks,
    the whole set every 48 ticks, no stage over six multiplies (RR_SIMVER
    3: X and Y were corrected together off one dot product, nine)."""
    def norm(v):
        n2 = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) >> 14
        f = (49152 - n2) >> 1
        C(mul=6, mem=6, alu=10, shi=2, shb=15)
        return [mul14(c, f) for c in v]

    def unskew(a, b):
        """a less half its component along b"""
        e = (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) >> 14
        C(mul=6, mem=9, alu=14, shi=3, shb=15)
        return [s16(a[c] - ((e * b[c]) >> 15)) for c in range(3)]
    X, Y = st.X, st.Y
    if stage == 0:
        st.X = unskew(X, Y)
    elif stage == 1:
        st.Y = unskew(Y, X)
    elif stage == 2:
        st.X = norm(X)
    elif stage == 3:
        st.Y = norm(Y)
    elif stage == 4:
        st.Z = [s16((X[1] * Y[2] - X[2] * Y[1]) >> 14),
                s16((X[2] * Y[0] - X[0] * Y[2]) >> 14),
                s16((X[0] * Y[1] - X[1] * Y[0]) >> 14)]
        C(mul=6, mem=9, alu=12, shi=3, shb=12)


def tick(st, inp):
    """One 36.41 Hz tick. Mutates st; returns the event word."""
    C(mem=2, alu=3)
    if st.result:
        st.tick = (st.tick + 1) & 0xFFFF
        return 0
    inp &= IN_MASK
    t = st.tick
    ph = st.ph
    duty_bit = 1 << (st.cyc & 7)
    ps, es = st.pstat, st.estat
    ev = 0

    # 2 player turning: one turn at most, to a held axis (RR_SIMVER 6)
    turn_rule(st, inp)

    # 4 thrust
    C(alu=8, mem=4)
    if inp & IN_THR_UP and not inp & IN_THR_DN:
        st.pspeed = min(ps.speed_max, st.pspeed + ps.accel)
    elif inp & IN_THR_DN and not inp & IN_THR_UP:
        st.pspeed = max(-ps.rev_max, st.pspeed - ps.accel)

    # 5 phase 2: the enemy decides; 6 phases 0, 1: it turns, own frame;
    # then phase 1 takes its view of the player and phase 0 fires
    C(alu=8, mem=3)
    if ph == 2:
        if not st.flags & 1:
            ev |= decide(st)
    else:
        if es.turn_duty & duty_bit:
            if ph == 0 and st.tpitch:
                if st.tpitch > 0:
                    rot_pair(st.Y, st.Z, es.turn_k)
                else:
                    rot_pair(st.Z, st.Y, es.turn_k)
            elif ph == 1 and st.tyaw:
                if st.tyaw > 0:
                    rot_pair(st.X, st.Z, es.turn_k)
                else:
                    rot_pair(st.Z, st.X, es.turn_k)
        if ph == 1:
            take_view(st)
        else:
            # its velocity, held for the cycle and NOT turned by a player
            # turn in between (RR_SIMVER 3: worked out every tick before):
            # two ticks of a turn are about a hu of path
            st.E = [mul14(st.espeed, st.Z[c]) for c in range(3)]
            C(mul=3, mem=6, alu=6)
            if not st.flags & 1 and st.ai in FIRING:
                ev |= enemy_try_fire(st, st.T)

    # 7 enemy speed
    C(alu=6, mem=3)
    if st.espeed < st.ewant:
        st.espeed = min(st.ewant, st.espeed + es.accel)
    elif st.espeed > st.ewant:
        st.espeed = max(st.ewant, st.espeed - es.accel)

    # 8 motion
    edisp = st.E
    for c in range(3):
        st.P[c] = s24(st.P[c] + edisp[c], 'P')
    st.P[2] = s24(st.P[2] - st.pspeed, 'P')
    C(mul=3, mem=14, alu=10)

    # 9 range and the envelope
    pxi, pyi, pzi = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    r = rlen(pxi, pyi, pzi)
    st.range = r
    C(mem=4, alu=22)
    bump_r = (ps.bump + es.bump) * 2
    if r < bump_r:
        # pushed apart along the line between them (speeds are kept)
        if r < 8:
            st.P[2] = s24(st.P[2] + (64 << 8))
        else:
            for c in range(3):
                st.P[c] = s24(st.P[c] + ((st.P[c] >> 8) >> 2 << 8))
        if st.bump_cool == 0:       # one event and one bite an episode
            ev |= EV_BUMP
            st.pshield = max(0, st.pshield - BUMP_DMG)
            st.eshield = max(0, st.eshield - BUMP_DMG)
            st.bump_cool = BUMP_COOL
        C(mem=16, alu=20)
    if r >= FENCE:
        st.far_timer = BREAK_TICKS
    elif r > R_BREAK:
        st.far_timer += 1
    else:
        st.far_timer = 0
    C(alu=10, mem=2)
    if st.far_timer >= BREAK_TICKS:
        if st.ai == AI_FLEE:
            st.result = RES_E_ESCAPED
            ev |= EV_E_JUMP
        else:
            st.result = RES_P_ESCAPED
            ev |= EV_LOST

    # 10 player weapons
    for n, bit in ((0, IN_FIRE1), (1, IN_FIRE2)):
        w = ps.w[n]
        C(alu=6, mem=4)
        if (not inp & bit or w.kind == WK_NONE or st.pcool[n]
                or st.penergy < w.energy):
            continue
        if w.kind == WK_BEAM:
            st.pcool[n] = w.cool
            st.penergy -= w.energy
            ev |= EV_P_BEAM
            C(mem=4, alu=4)
            if r < w.range * 128 and beam_hits(rlen(pxi, pyi, 0), pzi, r,
                                                es.hit_radius):
                ev |= EV_P_BEAM_HIT | damage(st, 1, beam_damage(w, r))
        else:
            vel = [0, 0, s16((w.speed << 8) + st.pspeed)]
            if spawn_bolt(st, 0, (0, 0, 0), vel, w):
                st.pcool[n] = w.cool
                st.penergy -= w.energy
                ev |= EV_P_BOLT

    # 11 bolts: move, then hit (one loop). RR_SIMVER 3: a bolt moves on
    # every other tick, two ticks' worth - bolts 0 and 2 on even ticks, 1
    # and 3 on odd - so a tick moves at most two; its hit test samples the
    # two ticks' path (four samples, q = dv SAR 9)
    for n, b in enumerate(st.bolt):
        C(mem=2, alu=3)
        if not b.life or (n & 1) != (t & 1):
            continue
        for c in range(3):
            b.pos[c] = s24(b.pos[c] + 2 * b.vel[c], 'bolt')
        b.pos[2] = s24(b.pos[2] - 2 * st.pspeed, 'bolt')
        b.life = max(0, b.life - 2)
        C(mem=14, alu=18)
        if not b.life:
            continue
        if b.flags & 1:      # enemy bolt -> the player, at the origin
            if bolt_hit(st, b, 0, 0, 0, b.vel[0], b.vel[1],
                        b.vel[2] - st.pspeed, ps.hit_radius + BOLT_FUSE):
                ev |= damage(st, 0, b.dmg)
                b.life = 0
        else:
            if bolt_hit(st, b, st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8,
                        b.vel[0] - edisp[0], b.vel[1] - edisp[1],
                        b.vel[2] - edisp[2], es.hit_radius + BOLT_FUSE):
                ev |= damage(st, 1, b.dmg)
                b.life = 0

    # 12 timers and recharge. The player's cooldowns count every tick;
    # everything else on phase 2 only, by 3 (RR_SIMVER 3: the enemy's
    # cooldowns, hit_age and bump_cool counted every tick before - its
    # mounts fire on phase 0 alone, so nothing it does moves); shields gain
    # every 12 ticks, energy every 3
    for n in range(2):
        if st.pcool[n]:
            st.pcool[n] -= 1
    C(mem=4, alu=4)
    if ph == 2:
        for n in range(2):
            st.ecool[n] = max(0, st.ecool[n] - 3)
        st.hit_age = min(255, st.hit_age + 3)
        st.bump_cool = max(0, st.bump_cool - 3)
        if st.pdelay:
            st.pdelay = max(0, st.pdelay - 3)
        elif (st.cyc & 3) == 0:
            st.pshield = min(ps.shield_max, st.pshield + ps.shield_rech)
        if st.edelay:
            st.edelay = max(0, st.edelay - 3)
        elif (st.cyc & 3) == 0:
            st.eshield = min(es.shield_max, st.eshield + es.shield_rech)
        st.penergy = min(ps.energy_max, st.penergy + ps.energy_rech)
        st.eenergy = min(es.energy_max, st.eenergy + es.energy_rech)
        C(mem=28, alu=32)

    # 13 re-orthonormalisation: phase 2 of cycles with (cyc & 15) < 5
    C(alu=4, mem=1)
    if ph == 2 and (st.cyc & 15) < 5:
        reortho(st, st.cyc & 15)

    # 14 results
    C(alu=6, mem=3)
    if st.result == RES_NONE:
        if st.ehull == 0:
            st.result = RES_WON
            ev |= EV_E_DEAD
        elif st.phull == 0:
            st.result = RES_LOST
            ev |= EV_P_DEAD
    if st.phull < (ps.hull_max >> ALARM_SHIFT):
        ev |= EV_ALARM
    st.events = ev
    st.tick = (t + 1) & 0xFFFF
    if ph == 2:
        st.ph = 0
        st.cyc = (st.cyc + 1) & 0xFF
    else:
        st.ph = ph + 1
    C(alu=4, mem=3)
    return ev


# ---------------------------------------------------------------------------
# the bot player (harness only: not part of the simulation)
# ---------------------------------------------------------------------------

class Bot:
    """The scripted player: re-decides every `react` ticks and holds the
    stick in between, as a person does."""

    def __init__(self, skill=1, react=4):
        self.skill, self.react, self.last = skill, react, 0

    def __call__(self, st):
        if st.tick % self.react == 0:
            self.last = bot_input(st, self.skill)
        return self.last


def bot_input(st, skill=1):
    """Pursuit and fire. Reads STATE as a DBG would; its output is only
    an input word, so the recording does not care how it was made."""
    if skill == 0:
        return 0
    ps, es = st.pstat, st.estat
    px, py, pz = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    r = st.range
    inp = 0
    # aim at a lead point for the bolt when it is ready, else at the centre
    bw = [n for n in (0, 1) if ps.w[n].kind == WK_BOLT]
    ax, ay, az = px, py, pz
    if bw and st.pcool[bw[0]] == 0 and r < 6000:
        t = r // max(1, ps.w[bw[0]].speed)
        sp = st.espeed
        ax += (mul14(sp, st.Z[0]) * t) >> 8
        ay += (mul14(sp, st.Z[1]) * t) >> 8
        az += (mul14(sp, st.Z[2]) * t) >> 8
    tol = az >> 5 if az > 0 else 0
    if az <= 0:
        inp |= IN_YAW_R if ax >= 0 else IN_YAW_L
        if ay > 0:
            inp |= IN_PITCH_UP
        elif ay < 0:
            inp |= IN_PITCH_DN
    else:
        if ax > tol:
            inp |= IN_YAW_R
        elif ax < -tol:
            inp |= IN_YAW_L
        if ay > tol:
            inp |= IN_PITCH_UP
        elif ay < -tol:
            inp |= IN_PITCH_DN
    # speed: close in, then slow to stay in the fight
    want = ps.speed_max if r > 2600 else ps.speed_max >> 1
    if st.pspeed < want - ps.accel:
        inp |= IN_THR_UP
    elif st.pspeed > want + ps.accel:
        inp |= IN_THR_DN
    # fire
    for n, bit in ((0, IN_FIRE1), (1, IN_FIRE2)):
        w = ps.w[n]
        if w.kind == WK_BEAM and pz > 0 and r < w.range * 128:
            if rlen(px, py, 0) * 1024 <= ((atab(r) * es.hit_radius) >> 5) * pz:
                inp |= bit
        elif w.kind == WK_BOLT and az > 0 and r < 4500:
            if max(abs(ax), abs(ay)) * 16 < az:
                inp |= bit
    return inp


# ---------------------------------------------------------------------------
# recordings (.RRC, REGULUS-PLAN 6.2)
# ---------------------------------------------------------------------------
# head, 32 bytes, little-endian:
#   +0  'RRC1'      +4 format u8 = 1     +5 reserved u8 = 0
#   +6  RR_SIMVER u16                     +8 seed u16
#   +10 scenario u16 (player ship << 8 | enemy ship)
#   +12 start-state length u16            +14 start-state CRC-16 u16
#   +16 tick count u32                    +20 final state CRC-16 u16
#   +22 stream length u32 (bytes)         +26 reserved, zero (6 bytes)
# then the start state, then the stream:
#   hold u8 (1..255), input word u16      apply the input for hold ticks
#   0x00, CRC u16                         a checkpoint: CRC of the state
#                                         after the tick count reaches the
#                                         next multiple of 256
# A record never straddles a 256-tick boundary; the checkpoint follows the
# record that reaches it. The stream ends after `tick count` ticks.

RRC_MAGIC = b'RRC1'
RRC_FMT = 1
CHECK_EVERY = 256


def record(start, inputs, scenario=0):
    st = start.copy()
    start_bytes = pack(start)
    out = bytearray()
    i = 0
    n = len(inputs)
    while i < n:
        inp = inputs[i]
        room = CHECK_EVERY - (i % CHECK_EVERY)
        hold = 1
        while (hold < 255 and hold < room and i + hold < n
               and inputs[i + hold] == inp):
            hold += 1
        out += struct.pack('<BH', hold, inp)
        for _ in range(hold):
            tick(st, inp)
        i += hold
        if i % CHECK_EVERY == 0:
            out += struct.pack('<BH', 0, checksum(st))
    head = struct.pack('<4sBBHHHHHIHI6s', RRC_MAGIC, RRC_FMT, 0, RR_SIMVER,
                       start.seed, scenario, len(start_bytes),
                       crc16(start_bytes), n, checksum(st), len(out),
                       bytes(6))
    assert len(head) == 32
    return head + start_bytes + bytes(out), st


def parse_rrc(data):
    (magic, fmt, _r, simver, seed, scen, slen, scrc, nticks, fcrc,
     strlen, _pad) = struct.unpack_from('<4sBBHHHHHIHI6s', data, 0)
    if magic != RRC_MAGIC or fmt != RRC_FMT:
        raise ValueError('not an RRC1 recording')
    sb = data[32:32 + slen]
    stream = data[32 + slen:32 + slen + strlen]
    return dict(simver=simver, seed=seed, scenario=scen, start=sb,
                start_crc=scrc, ticks=nticks, final=fcrc, stream=stream)


def play(data, trace=None):
    """Replays; returns (ok, message, final state)."""
    h = parse_rrc(data)
    if h['simver'] != RR_SIMVER:
        return False, 'recorded by simulation version %d, this is %d' % (
            h['simver'], RR_SIMVER), None
    if crc16(h['start']) != h['start_crc'] or len(h['start']) != STATE_SIZE:
        return False, 'start state damaged', None
    st = unpack_into(Rec(STATE), STATE, h['start'])
    s = h['stream']
    pos = done = 0
    checks = 0
    while done < h['ticks'] or (pos < len(s) and s[pos] == 0):
        hold, val = struct.unpack_from('<BH', s, pos)
        pos += 3
        if hold == 0:
            got = checksum(st)
            if got != val:
                return False, ('DIVERGED in ticks %d..%d: checkpoint %04X, '
                               'replay %04X' % (done - CHECK_EVERY, done - 1,
                                                val, got)), st
            checks += 1
            continue
        for _ in range(hold):
            tick(st, val)
            done += 1
            if trace:
                trace(st, val)
    got = checksum(st)
    if got != h['final']:
        return False, ('DIVERGED after the last checkpoint (ticks %d..%d): '
                       'final %04X, replay %04X' % (
                           done - done % CHECK_EVERY, done - 1,
                           h['final'], got)), st
    return True, '%d ticks, %d checkpoints, final CRC %04X: OK' % (
        done, checks, got), st


# ---------------------------------------------------------------------------
# fights, statistics and pictures
# ---------------------------------------------------------------------------

class Stats:
    def __init__(self):
        self.ticks = 0
        self.rmin = 1 << 30
        self.rmax = 0
        self.bands = [0, 0, 0, 0]     # bump, fight, stretch, break
        self.ai = [0] * 6
        self.counts = {}
        self.dist_sum = 0

    def add(self, st, ev):
        self.ticks += 1
        r = st.range
        self.rmin = min(self.rmin, r)
        self.rmax = max(self.rmax, r)
        self.dist_sum += r
        self.bands[0 if r < R_BUMP else 1 if r < R_FIGHT else
                   2 if r <= R_BREAK else 3] += 1
        self.ai[st.ai] += 1
        for name, bit in (('p_beam', EV_P_BEAM), ('p_beam_hit', EV_P_BEAM_HIT),
                          ('p_bolt', EV_P_BOLT), ('e_beam', EV_E_BEAM),
                          ('e_beam_hit', EV_E_BEAM_HIT), ('e_bolt', EV_E_BOLT),
                          ('hits_on_e', EV_E_SHIELD | EV_E_HULL),
                          ('hits_on_p', EV_P_SHIELD | EV_P_HULL),
                          ('bump', EV_BUMP)):
            if ev & bit:
                self.counts[name] = self.counts.get(name, 0) + 1


class WorldTrace:
    """Host-only float integration of the player's pose, so a fight can be
    drawn top-down in a fixed frame. Never feeds the simulation."""

    def __init__(self, st):
        self.M = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]   # columns x y z
        self.pos = [0.0, 0.0, 0.0]
        self.pts = []

    def step(self, turns, st):
        """turns: the (axis, d, k) the tick made (TURN_LOG)."""
        M = self.M
        for a, d, k in turns:
            ang = d * 2 * math.atan(1.0 / (2 << k))
            c, s = math.cos(ang), math.sin(ang)
            i, j = {0: (2, 1), 1: (2, 0), 2: (1, 0)}[a]
            # pitch: nose toward up; yaw: nose toward right;
            # roll: up toward right (right wing down)
            ci = [M[r][i] for r in range(3)]
            cj = [M[r][j] for r in range(3)]
            for r in range(3):
                M[r][i] = ci[r] * c + cj[r] * s
                M[r][j] = cj[r] * c - ci[r] * s
        sp = st.pspeed / 256.0
        for r in range(3):
            self.pos[r] += M[r][2] * sp
        P = [st.P[c] / 256.0 for c in range(3)]
        ew = [self.pos[r] + sum(M[r][c] * P[c] for c in range(3))
              for r in range(3)]
        self.pts.append((tuple(self.pos), tuple(ew), st.ai, st.events))


AI_RGB = [(80, 160, 255), (255, 60, 60), (255, 200, 0), (180, 80, 255),
          (0, 220, 120), (255, 255, 255)]


def write_png(path, w, h, px):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += bytes(px[y * w * 3:(y + 1) * w * 3])

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)))
        f.write(chunk(b'IDAT', zlib.compress(bytes(raw), 9)))
        f.write(chunk(b'IEND', b''))


def draw_trace(path, wt, title=''):
    W_, H_ = 800, 800
    px = bytearray(W_ * H_ * 3)
    xs = [p[0][0] for p in wt.pts] + [p[1][0] for p in wt.pts]
    zs = [p[0][2] for p in wt.pts] + [p[1][2] for p in wt.pts]
    cx, cz = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2
    span = max(max(xs) - min(xs), max(zs) - min(zs), 2000) * 1.05

    def put(x, z, rgb, rad=0):
        u = int((x - cx) / span * (W_ - 20) + W_ / 2)
        v = int(H_ / 2 - (z - cz) / span * (H_ - 20))
        for dv in range(-rad, rad + 1):
            for du in range(-rad, rad + 1):
                uu, vv = u + du, v + dv
                if 0 <= uu < W_ and 0 <= vv < H_:
                    o = (vv * W_ + uu) * 3
                    px[o:o + 3] = bytes(rgb)
    # a 1 km grid
    step = 2000
    g0x = int((cx - span) // step) * step
    for gx in range(g0x, int(cx + span) + step, step):
        for k in range(0, H_, 4):
            z = cz + (H_ / 2 - k) / (H_ - 20) * span
            put(gx, z, (40, 40, 40))
    g0z = int((cz - span) // step) * step
    for gz in range(g0z, int(cz + span) + step, step):
        for k in range(0, W_, 4):
            x = cx + (k - W_ / 2) / (W_ - 20) * span
            put(x, gz, (40, 40, 40))
    for n, (pp, ep, ai, ev) in enumerate(wt.pts):
        put(pp[0], pp[2], (200, 200, 200))
        put(ep[0], ep[2], AI_RGB[ai])
        if ev & (EV_E_SHIELD | EV_E_HULL):
            put(ep[0], ep[2], (255, 255, 255), 2)
        if ev & (EV_P_SHIELD | EV_P_HULL):
            put(pp[0], pp[2], (255, 0, 255), 2)
        if ev & EV_BUMP:
            put(pp[0], pp[2], (255, 128, 0), 3)
    put(wt.pts[0][0][0], wt.pts[0][0][2], (0, 255, 0), 4)
    put(wt.pts[0][1][0], wt.pts[0][1][2], (0, 255, 0), 4)
    write_png(path, W_, H_, px)


def fight(player, enemy, seed, ticks, skill=1, trace_png=None, ascii_every=0,
          out=None):
    global TURN_LOG
    st = new_state(player, enemy, seed)
    start = st.copy()
    stats = Stats()
    inputs = []
    wt = WorldTrace(st) if trace_png else None
    bot = Bot(skill)
    for _ in range(ticks):
        if st.result:
            break
        inp = bot(st)
        TURN_LOG = [] if wt else None
        ev = tick(st, inp)
        inputs.append(inp)
        stats.add(st, ev)
        if wt:
            wt.step(TURN_LOG, st)
        TURN_LOG = None
        if ascii_every and st.tick % ascii_every == 0:
            print(ascii_line(st))
    if trace_png and wt.pts:
        draw_trace(trace_png, wt)
    if out:
        data, fin = record(start, inputs,
                           SHIP_NAMES.index(player) << 8 | SHIP_NAMES.index(enemy))
        assert checksum(fin) == checksum(st)
        with open(out, 'wb') as f:
            f.write(data)
    return st, stats


def ascii_line(st):
    r = st.range
    col = min(60, r * 60 // R_BREAK)
    bar = [' '] * 61
    bar[R_BUMP * 60 // R_BREAK] = '|'
    bar[R_FIGHT * 60 // R_BREAK] = '|'
    bar[col] = AI_NAMES[st.ai][0]
    return '%5d %6.1fs r=%5d %-8s P(%6d %6d %6d) ps=%4d sh/hu %3d/%3d  E %3d/%3d [%s]' % (
        st.tick, st.tick / 36.41, r, AI_NAMES[st.ai], st.P[0] >> 8,
        st.P[1] >> 8, st.P[2] >> 8, st.pspeed, st.pshield, st.phull,
        st.eshield, st.ehull, ''.join(bar))


def summary(st, stats, player, enemy, seed):
    secs = stats.ticks / 36.41
    lines = ['%s vs %s, seed %d: %s after %d ticks (%.1f s)' % (
        player, enemy, seed, RES_NAMES[st.result], stats.ticks, secs)]
    lines.append('  player shield/hull %d/%d   enemy shield/hull %d/%d' % (
        st.pshield, st.phull, st.eshield, st.ehull))
    c = stats.counts
    lines.append('  player: beams %d (hit %d), bolts %d; hits taken by enemy %d' % (
        c.get('p_beam', 0), c.get('p_beam_hit', 0), c.get('p_bolt', 0),
        c.get('hits_on_e', 0)))
    lines.append('  enemy:  beams %d (hit %d), bolts %d; hits taken by player %d' % (
        c.get('e_beam', 0), c.get('e_beam_hit', 0), c.get('e_bolt', 0),
        c.get('hits_on_p', 0)))
    lines.append('  range min %d max %d mean %d hu; bump ticks %d' % (
        stats.rmin, stats.rmax, stats.dist_sum // max(1, stats.ticks),
        c.get('bump', 0)))
    tot = max(1, stats.ticks)
    lines.append('  bands: bump %.1f%%  fight %.1f%%  stretch %.1f%%  break %.1f%%' %
                 tuple(100.0 * b / tot for b in stats.bands))
    lines.append('  AI: ' + '  '.join('%s %.0f%%' % (AI_NAMES[i], 100.0 * n / tot)
                                     for i, n in enumerate(stats.ai) if n))
    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------

def basis_err(st):
    worst = 0.0
    vs = [st.X, st.Y, st.Z]
    for v in vs:
        L = math.sqrt(sum(c * c for c in v)) / 16384
        worst = max(worst, abs(L - 1))
    X, Y, Z = ([c / 16384 for c in v] for v in (st.X, st.Y, st.Z))
    ortho = max(abs(sum(a * b for a, b in zip(X, Y))),
                abs(sum(a * b for a, b in zip(Y, Z))),
                abs(sum(a * b for a, b in zip(X, Z))))
    return worst, ortho


def drift(ticks=100000, quiet=False):
    """Constant turning on all three axes, player and enemy, no motion."""
    global STRICT
    STRICT = True
    res = []
    for pl in SHIP_NAMES:
        st = new_state(pl, 'fighter', 3)
        st.flags |= 1
        st.pspeed = st.espeed = st.ewant = 0
        st.P = [300 << 8, -1200 << 8, 2500 << 8]
        st.tpitch, st.tyaw = 1, -1
        inp = IN_PITCH_UP | IN_YAW_R | IN_ROLL_L
        worst = ortho = 0.0
        r0 = math.sqrt(sum((c / 256) ** 2 for c in st.P))
        rdev = 0.0
        for n in range(ticks):
            tick(st, inp)
            if (n & 63) == 40:
                w, o = basis_err(st)
                worst, ortho = max(worst, w), max(ortho, o)
                rr = math.sqrt(sum((c / 256) ** 2 for c in st.P))
                rdev = max(rdev, abs(rr - r0) / r0)
        res.append((pl, worst, ortho, rdev))
        if not quiet:
            print('%-8s %d ticks: worst |len-1| %.4f%%, worst |dot| %.5f, '
                  'enemy range drift %.3f%%' % (pl, ticks, worst * 100,
                                                ortho, rdev * 100))
    STRICT = False
    return res


def extremes(quiet=False):
    """Overflow probes: far, fast, every direction; STRICT raises."""
    global STRICT
    STRICT = True
    n = 0
    for pl in SHIP_NAMES:
        for en in SHIP_NAMES:
            for (x, y, z) in ((0, 0, 27900), (0, 0, -27900), (27900, 0, 0),
                              (16000, 16000, 16000), (-19000, 19000, -19000),
                              (0, 0, 300), (12, -5, 3)):
                for inp in (IN_THR_UP | IN_PITCH_UP | IN_YAW_L | IN_ROLL_R
                            | IN_FIRE1 | IN_FIRE2,
                            IN_THR_DN | IN_PITCH_DN | IN_YAW_R | IN_FIRE2):
                    st = new_state(pl, en, 11)
                    st.P = [x << 8, y << 8, z << 8]
                    st.pspeed = st.pstat.speed_max
                    st.espeed = st.ewant = st.estat.speed_max
                    for _ in range(600):
                        tick(st, inp)
                        n += 1
    # long seeded fights under STRICT
    for pl in SHIP_NAMES:
        for en in SHIP_NAMES:
            for seed in range(1, 6):
                st = new_state(pl, en, seed)
                for _ in range(8000):
                    if st.result:
                        break
                    tick(st, bot_input(st))
                    n += 1
    STRICT = False
    if not quiet:
        print('extremes: %d ticks under STRICT, no 16-bit overflow' % n)
    return n


def ops_report(quiet=False):
    """Worst case: all three axes turning, four bolts live, the enemy
    turning on both axes and deciding, a beam fired. Prints per-tick
    cycles by phase and the worst."""
    global OPS
    OPS = Ops()
    st = new_state('fighter', 'gunship', 5)
    st.flags = 0
    st.P = [400 << 8, 300 << 8, 3000 << 8]
    # four live bolts that never expire during the run, far from anything
    for n, b in enumerate(st.bolt):
        b.pos = [(n * 500 - 1200) << 8, 900 << 8, (1500 + n * 100) << 8]
        b.vel = [300, -200, 9000]
        b.life = 250
        b.flags = n & 1
        b.dmg = 10
    st.pstat.turn_rate = 255
    st.estat.turn_duty = 0xFF
    inp = (IN_PITCH_UP | IN_YAW_R | IN_ROLL_L | IN_FIRE1 | IN_FIRE2)
    per = {}
    worst = 0
    for n in range(240):
        st.tpitch, st.tyaw = 1, 1
        for b in st.bolt:
            b.life = max(b.life, 100)
        ph = st.ph
        OPS.reset()
        tick(st, inp)
        cyc = OPS.cycles()
        st.result = 0
        per.setdefault(ph, []).append((cyc, OPS.snap()))
        worst = max(worst, cyc)
    lines = ['worst case: one player axis turning every tick (all three held),'
             ' the enemy turning and deciding, 4 live bolts, both weapons held']
    for ph in sorted(per):
        cs = [c for c, _ in per[ph]]
        mx = max(per[ph])
        lines.append('phase %d: mean %6d, max %6d cycles  (mem %d alu %d '
                     'shift-bits %d shifts %d imul %d)' % (
                         ph, sum(cs) // len(cs), mx[0], *mx[1]))
    lines.append('worst tick %d cycles (an estimate: MartyPC measures; the '
                 'budget is 13,000, REGULUS-SPEC 12.5)' % worst)
    # the components, for the report
    for label, inp2, nb in (('no input, no bolts', 0, 0),
                            ('no input, 4 bolts', 0, 4),
                            ('turning, no bolts', inp & 0x3F, 0)):
        st2 = new_state('fighter', 'gunship', 5)
        st2.P = [400 << 8, 300 << 8, 3000 << 8]
        for n, b in enumerate(st2.bolt[:nb]):
            b.pos = [(n * 500 - 1200) << 8, 900 << 8, (1500 + n * 100) << 8]
            b.vel = [300, -200, 9000]
            b.flags = n & 1
        st2.pstat.turn_rate, st2.estat.turn_duty = 255, 0xFF
        w2 = tot = 0
        for n in range(240):
            st2.tpitch = st2.tyaw = 1
            for b in st2.bolt[:nb]:
                b.life = 100
            OPS.reset()
            tick(st2, inp2)
            st2.result = 0
            w2 = max(w2, OPS.cycles())
            tot += OPS.cycles()
        lines.append('  %-20s mean %6d, worst %6d' % (label, tot // 240, w2))
    OPS = None
    if not quiet:
        print('\n'.join(lines))
    return worst


def selfcheck():
    ok = True

    def check(cond, msg):
        nonlocal ok
        if not cond:
            ok = False
            print('FAIL:', msg)
    check(crc16(b'123456789') == 0x29B1, 'CRC-16/CCITT-FALSE check value')
    check(STATE_SIZE < 512, 'state block %d bytes' % STATE_SIZE)
    # layout round trip
    st = new_state('raider', 'fighter', 99)
    for _ in range(500):
        tick(st, bot_input(st))
    b = pack(st)
    st2 = unpack_into(Rec(STATE), STATE, b)
    check(pack(st2) == b, 'pack/unpack round trip')
    # the range approximation's error band
    import random
    rnd = random.Random(1)
    lo, hi = 1.0, 1.0
    for _ in range(20000):
        v = [rnd.randint(-20000, 20000) for _ in range(3)]
        t = math.sqrt(sum(c * c for c in v))
        if t < 50:
            continue
        e = rlen(*v) / t
        lo, hi = min(lo, e), max(hi, e)
    check(0.92 < lo and hi < 1.07, 'rlen error %.3f..%.3f' % (lo, hi))
    print('rlen error band: %.3f .. %.3f of the true length' % (lo, hi))
    # determinism and record/play
    for pl, en, seed in (('fighter', 'gunship', 7), ('raider', 'raider', 3),
                         ('gunship', 'fighter', 12)):
        st0 = new_state(pl, en, seed)
        st = st0.copy()
        ins = []
        for _ in range(1500):
            if st.result:
                break
            i = bot_input(st)
            ins.append(i)
            tick(st, i)
        data, fin = record(st0, ins)
        good, msg, _ = play(data)
        check(good, 'replay %s/%s/%d: %s' % (pl, en, seed, msg))
        # flip one input mid-way: playback must name the window
        bad = list(ins)
        if len(bad) > 700:
            for k in range(600, 624):     # eight cycles: every duty bit
                bad[k] ^= IN_PITCH_UP | IN_YAW_R | IN_ROLL_R
            data2, _ = record(st0, bad)
            # graft the original's checkpoints onto the altered stream
            # by replaying the altered stream against original CRCs
            h = parse_rrc(data)
            h2 = parse_rrc(data2)
            mixed = data2[:32 + STATE_SIZE] + h2['stream']
            # rewrite checkpoints in mixed from the original
            orig_cks = [h['stream'][i + 1:i + 3] for i in range(0, len(h['stream']), 3)
                        if h['stream'][i] == 0]
            s = bytearray(h2['stream'])
            k = 0
            for i in range(0, len(s), 3):
                if s[i] == 0 and k < len(orig_cks):
                    s[i + 1:i + 3] = orig_cks[k]
                    k += 1
            mixed = data2[:32 + STATE_SIZE] + bytes(s)
            good2, msg2, _ = play(mixed)
            check(not good2 and '512..767' in msg2,
                  'divergence window reported: %s' % msg2)
    d = drift(20000, quiet=True)
    for pl, w_, o, rd in d:
        check(w_ < 0.01 and o < 0.01, 'drift %s %.4f %.4f' % (pl, w_, o))
    extremes(quiet=True)
    wc = ops_report(quiet=True)
    print('worst-case tick estimate: %d cycles' % wc)
    print('state block: %d bytes; stat block %d bytes' % (STATE_SIZE, STAT_SIZE))
    print('selfcheck', 'OK' if ok else 'FAILED')
    return ok


# ---------------------------------------------------------------------------
# AREAS: the backdrops (REGULUS-SPEC 12.6). COSMETIC - nothing in the block
# reads them and they are not in it (RR_SIMVER 4) - but FLT's FRAME places
# them by the rules below, exactly, so a host can check the packet it wrote.
#
# FLT keeps the player's ORIENTATION outside the block: W[0..2], the world's
# x, y and z axes in the player's frame (s2.14, the sim's frame: y UP),
# identity at a fight's setup and turned by every player turn exactly as the
# enemy's X, Y, Z are (rot3 on the pair the tick turns). Every fourth FRAME
# runs one re-orthonormalisation stage of reortho() on it: the FRAME count
# is bumped, and when count & 3 is 0, stage (count >> 2) & 7 (5..7: none) -
# the whole set every 32 frames, some 64 ticks (the enemy's is 48).
#
# An area holds up to four ITEMS, each on an AXIS of the world (0 +x, 1 -x,
# 2 +y, 3 -y, 4 +z, 5 -z), optionally tilted toward a second axis by a
# shift: d = sgn W[a >> 1] + tsgn (W[t >> 1] SAR s), every word wrapping.
# Axes are why placing one costs no multiply: an item's direction is a
# column of the orientation, which the tick turns anyway. FRAME picks the
# item with the greatest d.z (the first on a tie) and publishes it when
# d.z >= FA_ZMIN, else nothing:
#   sun, planet   RRSC_BD, one blob: dir (d.x, -d.y, d.z), the radius, the
#                 ink; a planet's night disc offset away from the area's LIGHT
#                 axis L (none: away from the packet's fixed light, (57, 95)):
#                 NIGHTX = -L.x SAR 7, NIGHTY = L.y SAR 7, each to +-127
#   nebula        RRSC_BD, a blob per row of its template: d + us (U SAR ush)
#                 + vs (V SAR vsh), U = W[(a/2 + 1) % 3], V = W[(a/2 + 2) % 3]
#                 (a shift of 0: no term; bit 7 of a shift: subtract)
#   station       an OBJECT after the enemy: the station model, level = the
#                 ink byte, centre (d.x, -d.y, d.z), range = the radius word
#                 (it sets the scale), basis the world's axes written as the
#                 enemy's are (W0 x -y z, -(W1 x -y z), W2 x -y z)
# ---------------------------------------------------------------------------
FA_SUN, FA_PLANET, FA_NEBULA, FA_STATION = 1, 2, 3, 4
FA_ZMIN = 10240                 # d.z: about 51 degrees off the nose
FA_ITEMS = 4
FA_ITEMSZ = 10
FA_SIZE = 2 + FA_ITEMS * FA_ITEMSZ
MAT_IDS = {n: i for i, n in enumerate(['hull', 'dark', 'steel', 'red', 'glow', 'glass', 'green',
                                       'violet', 'sun', 'night', 'beam', 'dust'])}   # rrtables.MAT
NEB_BLOBS = [                   # (ush, vsh, radius, material, shade): a
    [(0, 0, 290, 'violet', 3),  # shift 0 is no term, else 4..6, bit 7 its
     (0x84, 0x06, 220, 'violet', 2),            # sign (FLT shifts U and V
     (0x05, 0x84, 200, 'violet', 4),            # once for all the blobs)
     (0x06, 0x85, 170, 'glass', 1)],
]

def _ink(mat, shade):
    return MAT_IDS[mat] * 8 + shade


def _item(kind, axis, tilt=None, shift=0, radius=0, ink=0, aux=0):
    return dict(kind=kind, axis=axis, tilt=0xFF if tilt is None else tilt,
                shift=shift, radius=radius, ink=ink, aux=aux)


def _sun(axis, r=170, **k):
    return _item(FA_SUN, axis, radius=r, ink=_ink('sun', 6), **k)


def _planet(axis, r=520, mat='steel', **k):
    return _item(FA_PLANET, axis, radius=r, ink=_ink(mat, 5), aux=_ink('night', 1), **k)


def _nebula(axis, **k):
    return _item(FA_NEBULA, axis, aux=0, **k)


def _station(axis, **k):
    return _item(FA_STATION, axis, radius=0xFFFF, ink=1, **k)


# (SHL's name, 7 characters; the light axis or None; the items). The first
# FA_NPUBLIC are SHL's choices; the rest are the frame benchmark's: one kind
# on the four axes round the horizon, so one is in view while the player yaws.
AREAS = [
    ("EMPTY  ", None, []),
    ("PLANET ", 0, [_planet(4, tilt=3, shift=3), _sun(0)]),
    ("STATION", 2, [_station(4, tilt=0, shift=3), _planet(1, mat='green', tilt=3, shift=3)]),
    ("SUN+NEB", None, [_sun(3), _nebula(4, tilt=0, shift=3)]),
    ("SYSTEM ", 2, [_planet(4, tilt=3, shift=3), _sun(2), _nebula(5, tilt=0, shift=3),
                    _station(1)]),
    ("4 SUNS ", None, [_sun(a) for a in (4, 0, 5, 1)]),
    ("4 PLNTS", 2, [_planet(a) for a in (4, 0, 5, 1)]),
    ("4 NEBS ", None, [_nebula(a) for a in (4, 0, 5, 1)]),
    ("4 STATS", None, [_station(a) for a in (4, 0, 5, 1)]),
]
FA_NPUBLIC = 5
FA_DEFAULT = 4                  # a STATE whose scenario is not set: SYSTEM


def _w16(v):
    return ((v + 0x8000) & 0xFFFF) - 0x8000


def area_dir(W, axis, tilt, shift):
    """An item's direction in the player's frame (the sim's: y up)."""
    d = [_w16(-c) if axis & 1 else c for c in W[axis >> 1]]
    if tilt != 0xFF:
        for c in range(3):
            e = W[tilt >> 1][c] >> shift
            d[c] = _w16(d[c] - e if tilt & 1 else d[c] + e)
    return d


class Orient:
    """FLT's cosmetic orientation: W, turned by every player turn (set
    TURN_HOOK = o.turn before the ticks) and one reortho stage a FRAME."""

    def __init__(self):
        self.W = [[16384, 0, 0], [0, 16384, 0], [0, 0, 16384]]
        self.nf = 0

    def turn(self, i, j, k):
        for v in self.W:
            v[i], v[j] = rot3(v[i], v[j], k)

    def frame(self):
        self.nf = (self.nf + 1) & 0xFFFF
        if self.nf & 3 == 0 and (self.nf >> 2) & 7 < 5:
            r = Rec([('X', 's16', 3), ('Y', 's16', 3), ('Z', 's16', 3)])
            r.X, r.Y, r.Z = [list(v) for v in self.W]
            reortho(r, (self.nf >> 2) & 7)
            self.W = [list(r.X), list(r.Y), list(r.Z)]


def _neb_blobs(it, d, W):
    a = it['axis'] >> 1
    U, V = W[(a + 1) % 3], W[(a + 2) % 3]
    out = []
    for ush, vsh, r, mat, shade in NEB_BLOBS[it['aux']]:
        b = list(d)
        for sh, vec in ((ush, U), (vsh, V)):
            if sh & 0x7F:
                for c in range(3):
                    e = vec[c] >> (sh & 0x7F)
                    b[c] = _w16(b[c] - e if sh & 0x80 else b[c] + e)
        out.append({"dir": [b[0], _w16(-b[1]), b[2]], "radius": r,
                    "mat": MAT_IDS[mat], "shade": shade})
    return out


def area_packet(area, W):
    """-> (backdrop, station): what FRAME publishes for area index `area`
    (out of the table: FA_DEFAULT, as FLT does) under orientation W: a
    backdrop dict in tools/rrrender.py's scene form or None, and a station
    object dict or None."""
    if not 0 <= area < len(AREAS):
        area = FA_DEFAULT
    _, light, items = AREAS[area]
    best = None
    for it in items:
        d = area_dir(W, it['axis'], it['tilt'], it['shift'])
        if best is None or d[2] > best[0][2]:
            best = (d, it)
    if best is None or best[0][2] < FA_ZMIN:
        return None, None
    d, it = best
    vd = [d[0], _w16(-d[1]), d[2]]
    k = it['kind']
    if k == FA_STATION:
        basis = []
        for n, sg in ((0, 1), (1, -1), (2, 1)):
            x, y, z = W[n]
            basis.append([_w16(sg * x), _w16(-sg * y), _w16(sg * z)])
        return None, {"model": "station", "level": it['ink'], "centre": vd,
                      "basis": basis, "range": it['radius']}
    if k == FA_NEBULA:
        return {"kind": "nebula", "blobs": _neb_blobs(it, d, W)}, None
    bd = {"kind": "sun" if k == FA_SUN else "planet", "dir": vd, "radius": it['radius'],
          "mat": it['ink'] >> 3, "shade": it['ink'] & 7}
    if k == FA_PLANET:
        if light is None:
            nx, ny = 57, 95
        else:
            L = area_dir(W, light, 0xFF, 0)
            nx, ny = _w16(-L[0]) >> 7, L[1] >> 7
        bd["night"] = [max(-127, min(127, nx)), max(-127, min(127, ny))]
        bd["nightmat"], bd["nightshade"] = it['aux'] >> 3, it['aux'] & 7
    return bd, None


def area_emit():
    """FLT's area table (fa_tab, FA_SIZE bytes an area), the nebula
    templates (fa_neb, 5 bytes a blob) and SHL's names (fa_names)."""
    L = ['FA_N equ %d' % len(AREAS), 'FA_NPUBLIC equ %d' % FA_NPUBLIC,
         'FA_DEFAULT equ %d' % FA_DEFAULT, 'FA_SIZE equ %d' % FA_SIZE,
         'FA_ITEMSZ equ %d' % FA_ITEMSZ, 'FA_ZMIN equ %d' % FA_ZMIN,
         'FA_SUN equ %d' % FA_SUN, 'FA_PLANET equ %d' % FA_PLANET,
         'FA_NEBULA equ %d' % FA_NEBULA, 'FA_STATION equ %d' % FA_STATION,
         'FA_NBLOB equ %d' % len(NEB_BLOBS[0]),
         '%ifndef FSIM_NOAREAS               ; (SHL wants the names alone)', 'fa_tab:']
    assert all(sh & 0x7F in (0, 4, 5, 6) for b in NEB_BLOBS for row in b for sh in row[:2])
    for name, light, items in AREAS:
        assert len(name) == 7 and len(items) <= FA_ITEMS
        assert all(it['tilt'] == 0xFF or 1 <= it['shift'] <= 15 for it in items), name
        b = [len(items), 0xFF if light is None else light]
        for it in items + [None] * (FA_ITEMS - len(items)):
            if it is None:
                b += [0] * FA_ITEMSZ
                continue
            b += [it['kind'], it['axis'], it['tilt'], it['shift'],
                  it['radius'] & 0xFF, it['radius'] >> 8, it['ink'], it['aux'], 0, 0]
        assert len(b) == FA_SIZE
        L.append('    db %s' % ', '.join(str(x) for x in b))
    L.append('fa_neb:')
    for blobs in NEB_BLOBS:
        for ush, vsh, r, mat, shade in blobs:
            L.append('    db %d, %d, %d, %d, %d' % (ush, vsh, r & 0xFF, r >> 8, MAT_IDS[mat] * 8 + shade))
    L.append('%endif')
    L.append("fa_names: db %s" % ', '.join("'%s'" % n for n, _, _ in AREAS))
    return L


def area_check():
    """COMBAT-PLAN 4.11's rule, area by area: no two items can ever be in the
    view together, under any roll - every pair is further apart than twice
    the widest view's circumscribed half-angle plus both angular radii (a
    sun's flare doubles its radius; a nebula's is its blobs' spread; a
    station's is taken as 6 degrees, its mesh at the floor size). -> the
    failures, as strings."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rrtables as T
    cone = max(math.degrees(math.atan(math.hypot(g['w'] * 8 / g['fx16'], g['h'] * 8 / g['fy16'])))
               for g in T.ADAPTERS.values())
    W = [[16384, 0, 0], [0, 16384, 0], [0, 0, 16384]]

    def unitv(v):
        n = math.sqrt(sum(c * c for c in v))
        return [c / n for c in v]

    def size(it, d):
        k = it['kind']
        if k == FA_SUN:
            return math.degrees(math.atan(2 * it['radius'] / 4096.0))
        if k == FA_PLANET:
            return math.degrees(math.atan(it['radius'] / 4096.0))
        if k == FA_STATION:
            return 6.0
        u = unitv(d)
        worst = 0.0
        for b in _neb_blobs(it, d, W):
            v = unitv([b['dir'][0], -b['dir'][1], b['dir'][2]])
            off = math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(u, v))))))
            worst = max(worst, off + math.degrees(math.atan(b['radius'] / 4096.0)))
        return worst
    bad = []
    for name, _, items in AREAS[:FA_NPUBLIC]:      # (the benchmark's are not areas)
        ds = [area_dir(W, it['axis'], it['tilt'], it['shift']) for it in items]
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = unitv(ds[i]), unitv(ds[j])
                sep = math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))
                need = 2 * cone + size(items[i], ds[i]) + size(items[j], ds[j])
                if sep <= need:
                    bad.append('%s: items %d and %d are %.1f degrees apart, need over %.1f'
                               % (name.strip(), i, j, sep, need))
    return bad


def emit(outdir):
    """The FLT module's view of this file, as NASM (apps/regulus/rrflt.asm
    includes it): every offset of the state block, the constants, ATAB and
    the presets packed exactly as pack() lays them. Generated at build time
    into build/rrgen/ and never committed, so the layout is written once."""
    L = ['; GENERATED by tools/rrsim.py emit - do not edit, do not commit',
         'FSIM_VER equ %d' % RR_SIMVER,
         'FSIM_SIZE equ %d' % STATE_SIZE,
         'FSIM_NBOLT equ %d' % MAX_BOLTS]

    def offsets(prefix, spec):
        off = 0
        for name, kind, *n in spec:
            cnt = n[0] if n else 1
            L.append('%s%s equ %d' % (prefix, name, off))
            off += (_size(kind) if isinstance(kind, list) else SIZES[kind]) * cnt
        L.append('%sSIZE equ %d' % (prefix, off))
    offsets('FS_', STATE)
    offsets('FSS_', STAT)
    offsets('FSW_', WEAPON)
    offsets('FSP_', PROFILE)
    offsets('FSB_', BOLT)
    for k, v in sorted(globals().items()):
        if (k.startswith(('IN_', 'EV_', 'AI_', 'WK_', 'RES_'))
                and isinstance(v, int)):
            L.append('F%s equ 0x%04X' % (k, v))
    for k in ('BOLT_FUSE', 'BOLT_SPARE', 'BUMP_DMG', 'BUMP_COOL', 'ALARM_SHIFT', 'FENCE',
              'R_BREAK', 'BREAK_TICKS', 'CHECK_EVERY'):
        L.append('F%s equ %d' % (k, globals()[k]))

    def blob(label, spec, fill):
        rec = Rec(spec)
        fill(rec)
        buf = bytearray()
        _pack_into(buf, rec, spec)
        L.append('%s: db %s' % (label, ', '.join(str(b) for b in buf)))
    L.append('fs_atab: db %s' % ', '.join(str(v) for v in ATAB))
    assert len(ATAB) == 252 and max(ATAB) < 256
    for i, nm in enumerate(SHIP_NAMES):
        blob('fs_pship%d' % i, STAT, lambda r: set_stat(r, SHIPS[nm]))
    for i, nm in enumerate(SHIP_NAMES):
        blob('fs_eship%d' % i, STAT, lambda r: set_stat(r, ENEMY_SHIPS[nm]))
    for i, pr in enumerate(PROFILES):
        blob('fs_prof%d' % i, PROFILE, lambda r: set_prof(r, pr))
    L += area_emit()
    L.append('FS_NSHIP equ %d' % len(SHIP_NAMES))
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, 'rrsim.inc')
    with open(path + '.tmp', 'w') as f:
        f.write('\n'.join(L) + '\n')
    os.replace(path + '.tmp', path)


def _abi():
    """apps/regulus/rrabi.inc's `NAME equ value` lines (STATE's map)."""
    import re
    out = {}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..',
                        'apps', 'regulus', 'rrabi.inc')
    for line in open(path, encoding='utf-8'):
        m = re.match(r'^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$', line)
        if m:
            try:
                out[m.group(1)] = int(eval(m.group(2), {'__builtins__': {}}, out))
            except Exception:                               # noqa: BLE001
                pass
    return out


def from_ring(seg):
    """FLT's input ring (REGULUS-SPEC 12, RRST_REC) out of a dump of the
    STATE segment -> (player, enemy, seed, inputs, full, start). The ring
    holds one SEGMENT of a fight (REGULUS-SPEC 15.4): from the fight's start,
    whose state is new_state(SHIP_NAMES[player], SHIP_NAMES[enemy], seed),
    or - RRSRF_MID, after the ring filled - from the 256th tick RRSR_T0,
    whose state FLT copied to RRST_RSTART; `start` is None for the first
    kind and that block (a Rec) for the second. Then the inputs, one a
    tick."""
    K = _abi()
    r = K['RRST_REC']
    n, flags, pl, en, seed, ticks = struct.unpack_from('<HBBBxHH', seg, r)
    ins = []
    p = r + K['RRSR_DATA']
    for _ in range(n):
        hold, inp = struct.unpack_from('<BH', seg, p)
        ins += [inp] * hold
        p += 3
    assert len(ins) == ticks, (len(ins), ticks)
    start = None
    if flags & K['RRSRF_MID']:
        rs = K['RRST_RSTART']
        start = unpack_into(Rec(STATE), STATE, seg[rs:rs + STATE_SIZE])
    return pl, en, seed, ins, bool(flags & K['RRSRF_FULL']), start


def ring_to_rrc(seg, out=None):
    """A guest flight's ring -> an .RRC recording and the final state."""
    pl, en, seed, ins, full, st0 = from_ring(seg)
    if st0 is None:
        st0 = new_state(SHIP_NAMES[pl], SHIP_NAMES[en], seed)
    data, fin = record(st0, ins, pl << 8 | en)
    if out:
        with open(out, 'wb') as f:
            f.write(data)
    return data, fin, (pl, en, seed, len(ins), full)


def layout():
    for off, name, kind in _walk(STATE):
        print('%4d  %-24s %s' % (off, name, kind))
    print('%4d  (end)' % STATE_SIZE)


def sweep(seeds, ticks, skill):
    print('%-8s %-8s  won lost eesc pesc  mean-s  min-s  max-s  fight%% stretch%% bump/min  '
          'AI A/At/B/C/E/F %%' % ('player', 'enemy'))
    for pl in SHIP_NAMES:
        for en in SHIP_NAMES:
            res = [0] * 5
            dur = []
            bands = [0, 0, 0, 0]
            ai = [0] * 6
            bumps = 0
            tt = 0
            for seed in range(1, seeds + 1):
                st, stt = fight(pl, en, seed, ticks, skill)
                res[st.result] += 1
                dur.append(stt.ticks / 36.41)
                for i in range(4):
                    bands[i] += stt.bands[i]
                for i in range(6):
                    ai[i] += stt.ai[i]
                bumps += stt.counts.get('bump', 0)
                tt += stt.ticks
            print('%-8s %-8s  %3d %4d %4d %4d  %6.1f %6.1f %6.1f  %5.1f %7.1f %8.2f  %s' % (
                pl, en, res[1], res[2], res[3], res[4] + res[0],
                sum(dur) / len(dur), min(dur), max(dur),
                100.0 * bands[1] / tt, 100.0 * bands[2] / tt,
                bumps / (tt / 36.41 / 60),
                '/'.join('%d' % (100 * a // tt) for a in ai)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--selfcheck', action='store_true')
    sub = ap.add_subparsers(dest='cmd')
    f = sub.add_parser('fight')
    f.add_argument('--player', default='fighter', choices=SHIP_NAMES)
    f.add_argument('--enemy', default='gunship', choices=SHIP_NAMES)
    f.add_argument('--seed', type=int, default=1)
    f.add_argument('--ticks', type=int, default=6000)
    f.add_argument('--passive', action='store_true')
    f.add_argument('--out')
    f.add_argument('--png')
    f.add_argument('--ascii', type=int, default=0, metavar='N',
                   help='print a line every N ticks')
    p = sub.add_parser('play')
    p.add_argument('file')
    sw = sub.add_parser('sweep')
    sw.add_argument('--seeds', type=int, default=20)
    sw.add_argument('--ticks', type=int, default=6000)
    sw.add_argument('--passive', action='store_true')
    sub.add_parser('layout')
    rg = sub.add_parser('ring')
    rg.add_argument('dump', help='the STATE segment, read off the guest')
    rg.add_argument('--out')
    e = sub.add_parser('emit')
    e.add_argument('dir')
    sub.add_parser('ops')
    d = sub.add_parser('drift')
    d.add_argument('--ticks', type=int, default=100000)
    sub.add_parser('extremes')
    a = ap.parse_args()
    if a.selfcheck:
        sys.exit(0 if selfcheck() else 1)
    if a.cmd == 'fight':
        st, stats = fight(a.player, a.enemy, a.seed, a.ticks,
                          0 if a.passive else 1, a.png, a.ascii, a.out)
        print(summary(st, stats, a.player, a.enemy, a.seed))
        print('  final state CRC %04X' % checksum(st))
        if a.out:
            print('  wrote', a.out, os.path.getsize(a.out), 'bytes')
    elif a.cmd == 'play':
        with open(a.file, 'rb') as fh:
            good, msg, st = play(fh.read())
        print(msg)
        if st is not None and st.result:
            print('result:', RES_NAMES[st.result])
        sys.exit(0 if good else 1)
    elif a.cmd == 'sweep':
        sweep(a.seeds, a.ticks, 0 if a.passive else 1)
    elif a.cmd == 'ring':
        with open(a.dump, 'rb') as fh:
            seg = fh.read()
        data, fin, (pl, en, seed, n, full) = ring_to_rrc(seg, a.out)
        print('%s v %s, seed %d: %d ticks%s; replayed: %s, CRC %04X; the '
              'guest block %s' % (SHIP_NAMES[pl], SHIP_NAMES[en], seed, n,
                                   ' (the ring FILLED)' if full else '',
                                   RES_NAMES[fin.result], checksum(fin),
                                   'AGREES' if pack(fin) == seg[:STATE_SIZE]
                                   else 'DIFFERS'))
    elif a.cmd == 'emit':
        emit(a.dir)
    elif a.cmd == 'layout':
        layout()
    elif a.cmd == 'ops':
        ops_report()
    elif a.cmd == 'drift':
        drift(a.ticks)
    elif a.cmd == 'extremes':
        extremes()
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
