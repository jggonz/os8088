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

The player's turn (RR_SIMVER 54, REGULUS-SPEC 12.5.1). An axis is HELD
when exactly one of its two input bits is. Each held axis is OWED
turn_rate / 256 half steps a tick, and they are paid TOGETHER: one shared
`tacc` (u8) carries the fraction,
    owed = tacc + turn_rate                     (0 .. 510)
    tacc = owed & 255
and a tick the add CARRIES (owed >= 256) turns EVERY held axis one half
step (shift turn_k + 1), pitch, yaw, roll in that order; with nothing held
tacc = 0 (a one-frame tap always turns the same). So each held axis turns
in half steps on 2 ticks of 3 (the fighter, the gunship) or 1 of 2 (the
raider), evenly spread, and two or three held axes turn on the SAME ticks:
a held diagonal is a diagonal step, never one axis a tick (RR_SIMVER 6 to
53 paid ONE turn a tick to the held axes round robin from `tnext`, owed
n * turn_rate, a half or a whole step - so two held axes stepped pitch,
yaw, pitch, yaw: the objects' staircase the owner chose to lose,
2026-12-09; RR_SIMVER 5 and earlier turned an axis only on its own phase,
in whole steps). Up to three turns a tick, the worst case (REGULUS-SPEC
12.5.1, its cost accepted by the owner). `tnext`'s byte is `pfrac` since
RR_SIMVER 74 (the damage carry, 26.16).
Pairs (the first named is the one shifted first):
    pitch +1 (nose up)     rot3(y, z)       pitch -1  rot3(z, y)
    yaw   +1 (nose right)  rot3(x, z)       yaw   -1  rot3(z, x)
    roll  +1 (right down)  rot3(x, y)       roll  -1  rot3(y, x)
A player turn rotates, in order: the enemy position (rot3 on its integer
words, fractions untouched) and its X, Y, Z when it is present, each LIVE
bolt 0..3 (its position the same way, then its velocity by rot2), the local
object's position (as the enemy's) when there is one, and W, the
orientation (RR_SIMVER 8: in the block). E, the enemy's velocity, is NOT
turned (phase 0 works it out afresh). The backdrops are not in the block
(RR_SIMVER 4): they are cosmetic, FLT's to place from the area's table and
W (AREAS below, REGULUS-SPEC 12.6).

The enemy's work is spread over the cycle (RR_SIMVER 3), so no tick carries
all of its multiplies: phase 0 turns its pitch, works out E and fires;
phase 1 turns its yaw and takes its view of the player, T; phase 2 decides
(steering by T) and runs the timers and the re-orthonormalisation.

The tick, in order (tick() is the authority, and its comments number these):
  0  result != 0: tick += 1, nothing else (a finished fight is frozen) - but
     in a SYSTEM flight (SF_SYS) a result other than RES_LOST DISSOLVES the
     encounter instead: despawn(), result = 0, tick += 1, nothing else
     (RR_SIMVER 10: the area things age first, things_tick(st, -1))
  0b a pending SPAWN in the NAV block (byte 0 of its spawn record is 1):
     take_spawn() sets the enemy up from it and clears the byte (RR_SIMVER 8)
  1  events = events2 = 0; input &= 0x0FFF
  2  player turn: tacc, every held axis on a carry (above)
  4  thrust: up alone +accel to speed_max; down alone -accel to -rev_max;
     a hold that brings the speed to or through 0 STOPS at 0 and is spent
     (thold) until its key is let go (RR_SIMVER 9, thrust_rule)
  5  phase 2: the enemy decides (decide(), unless flags bit 0), then its
     seeker (enemy_seek) and a flare (enemy_flare), the same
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
  9c the AREA THINGS (RR_SIMVER 10, things_tick): cleared in a jump; else
     each ages, moves (T.z -= pspeed) and on phase 0 is measured (trange,
     TF_IN; gone at FENCE). A player turn turns each T after L
  9b phase 2: the player's seeker, plock (above)
  10 player fire: mount 0 on input bit 8, then mount 1 on bit 9, then a
     flare on bit 11
  11a one missile's steer: phase 0 its aim, phase 1 its turn (FLIGHT)
  11 slots n = tick & 1, then n + 2 (RR_SIMVER 3: half the slots a tick):
     a live slot moves two ticks' worth (pos += 2 vel, pos.z -= 2 pspeed, life -= 2 to
     0; at 0 it is dead and tests nothing), then a bolt or a missile tests
     its hit over that step (bolt_hit, q = dv SAR 9; a missile chasing
     a flare tests the flare); a flare tests nothing. A new bolt lives min(life, (range >> 5) + BOLT_SPARE) ticks:
     a little past the range it was fired at
  12 the player's cooldowns and pfcool -1 (to 0); phase 2: the enemy's
     cooldowns, efcool and bump_cool -3 (to 0), hit_age +3 (to 255), delays
     -3 (to 0), shields + rech when the delay is 0 and (cyc & 3) == 0,
     energy + rech
  13 phase 2 with (cyc & 15) < 11: re-orthonormalisation stage cyc & 15 -
     of W when cyc & 16, else of the enemy's X, Y, Z (RR_SIMVER 8: each set
     every 96 ticks, sharing rtmp: a run of eleven stages never mixes them)
  14 enemy hull 0 -> won (and its debris FIELD born, two loot DRAWs:
     field_born, RR_SIMVER 10), else player hull 0 -> lost; alarm; events;
     tick += 1; ph, cyc advance
Steps 5, 6, 7, 9 (the enemy's part), 9b, 11a, the hit tests of 11 against
the enemy, the enemy's half of 12 and the enemy's reortho run only while
the enemy is PRESENT (flags SF_ENEMY): with no enemy a tick flies - turns,
thrust, the local object, the slots' motion, the player's timers, W - and
nothing else (NO-ENEMY FLIGHT, RR_SIMVER 8, REGULUS-SPEC 17.7).

RR_SIMVER 8 (REGULUS-SPEC 17.7: Phase 2's state joins the block):
  W        the player's ORIENTATION, the world's x, y and z axes in the
           player's frame (WX, WY, WZ, s2.14), in the block: identity at a
           setup, turned by every player turn exactly as the enemy's X, Y, Z
           (rot3 on the pair the turn names, each of the three vectors) and
           re-squared by the tick's stage 13 (above). It was FLT's cosmetic
           scratch, re-squared by a FRAME count; where the nose points now
           decides a jump, so it is simulation (a frame count differs between
           machines).
  SF_ENEMY flags bit 1: an enemy is present. SF_SYS, bit 2: a SYSTEM flight
           (a result dissolves the encounter, step 0).
  THE LOCAL OBJECT (lkind != 0): a station-like object of the area (rrnav
           CL_LOCAL), lkind its POI kind, lmodel its model, L its position
           (p24, hu, the player's frame, as P), lbump its bump radius (hu),
           lrange rlen(L) this tick. A player turn turns L as it turns P
           (rot_pos); step 8 moves it by the player's speed alone (L.z -=
           pspeed: it is still in the world); step 9 measures it: lrange =
           rlen(L ints); at or past FENCE it is GONE (lkind = 0: NAV knows
           where it is, the encounter does not); under lbump the ship BUMPS
           it - L pushed out along the line (L[c] += (L int[c] SAR 2) << 8,
           or L.z int += 64 under 8 hu), pspeed = 0, and once an episode
           (bump_cool 0) EV_BUMP, the player's shield -BUMP_DMG (not below
           0), bump_cool = BUMP_COOL. bump_cool counts down on phase 2 with
           or without an enemy.
  THE SPAWN. An encounter's enemy is set up by ONE routine, spawn_enemy(),
           from a SPAWN RECORD in the NAV block (rrnav NAV_BLOCK 'spawn': db 1
           pending, db ship, db AI profile, db faction, 3 x dw its place in
           hu, the player's frame, and RR_SIMVER 24's db PILOT - who flies
           it, its portrait and its lines: spawn_enemy keeps it in `epilot`,
           despawn clears it): NAV writes one at an interception and the
           tick takes it (step 0b); a Skirmish's setup (new_state) writes its
           own, from SETUP's choices and draw 0, and takes it at once - the
           same path. Ship and profile index the presets (3 or more: 0).
  THE CHECKPOINT CRC covers the simulation block and then the NAV block
           (REGULUS-SPEC 17.7): checksum() = crc16(pack(st) + st.nav). A
           recording's start state is the 1,024 bytes the two lie in (pack_start).

Weapons. A ship has two mounts: w[0] the PRIMARY (Space, IN_FIRE1) and
w[1] the ALT (Ctrl or X, IN_FIRE2). A mount whose preset `ammo` is 0 draws
on the ship's ENERGY (the one pool, `energy` a shot); one whose `ammo` is
not 0 starts the fight with that many ROUNDS (pammo[n] / eammo[n]) and
spends one a shot, refusing at 0 (its `energy` is still charged: 0 for the
missile). A missile may sit on the ALT mount only (emit asserts it).

Beam (RR_SIMVER 7): instant. It LOCKS when the target's centre is within
its apparent radius PLUS THE WEAPON'S TARGETING AREA of the aim axis, in
normalised view units (u = x / z * 1024; the view's half-height is 512):
d * 1024 <= (((A(r) * hit_radius) SAR 5) + area) * z, z > 0, where d =
rlen(x, y, 0) and A() is ATAB (below). Lock is hit: damage dmg - (r SAR
10), not below dmg SAR 1. `area` is per weapon (a beam upgrade widens it);
0 is the old rule (the crosshair on the ship's disc). The player's beam
fires on the key whatever it aims at; the enemy's fires when the player is
inside its profile's cone (the bolt's: max(|Tx|, |Ty|) < Tz SAR fire_tol),
so it too can miss. A miss is DRAWN along the true aim line (FRAME, below).
Bolt: player bolts fly along the nose at (speed << 8) + pspeed; enemy
mounts are turrets aimed at a lead point (one DIV a shot), and fire when
the player itself (T) is inside the profile's cone; a hit is a pass within
hit_radius + 16 hu during the bolt's two-tick step, sampled at four points.
Damage takes shields first, then hull.

Missiles and flares (RR_SIMVER 7) live in the bolt SLOTS - a slot's flags
say what it holds (FK_*: bit 0 the owner, bit 1 a missile, bit 2 a flare,
bit 3 a missile DECOYED, bits 4-5 the slot of the flare it chases) - so a
player turn costs what four live bolts always cost. A missile or a flare
with no free slot takes the BOLT slot with the least life (the first of
equals; never a missile's or a flare's); with none, it is not launched and
nothing is spent.
  LOCK. The player's seeker (step 9b, on phase 2) counts plock up by 3 to
  LOCK_T (18: six cycles, half a second) while the enemy is inside the alt
  missile's cone - pz > 0 and max(|px|, |py|) < pz SAR lead - inside its
  range and while a round is left; anywhere else plock = 0. EV2_LOCK on the
  tick it reaches LOCK_T. The enemy's (elock, phase 2 after decide, unless frozen) is the
  same test on T, counting by 3; EV2_ELOCK.
  LAUNCH. The player's ALT key with plock = LOCK_T: a missile at the origin,
  velocity (0, 0, (speed << 8) + pspeed), life `life`; plock = 0, a round
  spent (no lock: EV2_NOLOCK, nothing spent). The enemy's: in a FIRING
  state on phase 0, after mount 0 did not fire, elock = LOCK_T, then one
  DRAW < prof.msl_ch: a missile at P flying at the player, (-P SCALED to
  speed) as the turret's aim, without a lead.
  FLIGHT. A missile moves as a bolt (its parity's ticks, two ticks' worth).
  ONE missile STEERS a cycle, in two halves (step 11a): on phase 0 the
  first live missile at or after slot mnext (a round robin; mnext becomes
  the slot after it, mslot the slot) takes its AIM - D = its target less
  its position (ints), aux = q = (speed << 14) DIV rlen(D) (0FFFFh when
  speed SAR 2 >= rlen) - and on phase 1 that slot TURNS, D afresh: want[c]
  = (D[c] * q) SAR 6, vel[c] += want[c] - vel[c] clamped to +-((speed <<
  8) SAR MSL_TURN) - or to +-(speed << 8), a full re-aim, when q >=
  MSL_QTERM (TERMINAL: the target within speed x 16 hu, so a missile that
  overshoots a slow target turns back on it instead of orbiting) - aux = 0. So one missile in the air steers every cycle
  (3 ticks), two every other. Its target: the opponent (the enemy's P,
  or the player at the origin), or, DECOYED, the flare in slot bits 4-5
  while that slot holds a live flare (else it flies straight). Its hit:
  bolt_hit against its target with the target's hit_radius + MSL_FUSE (a
  flare: FLARE_FUSE, the missile and the flare both spent, EV2_FIZZLE);
  `dmg` to the ship, EV2_MSL_E / EV2_MSL_P. Its life runs out: EV2_FIZZLE.
  An enemy missile chasing the player within MSL_NEAR on every axis after
  its move: EV2_NEAR.
  FLARES. IN_FLARE (F) with a flare left and pfcool 0: a flare at the
  origin, velocity 0 - it stays where it was dropped in the world, so the
  ship flies on from it - life FLARE_LIFE, pfcool = FLARE_COOL. The enemy
  drops one on phase 2 (after decide, unless frozen) when it has one,
  efcool is 0 and a player missile chasing it is within FLARE_R of it on
  every axis (enemy_flare, after enemy_seek). A dropped flare DECOYS: each live missile chasing the
  dropper, slot 0..3 in order, takes ONE DRAW, and draw < DECOY_CH (the
  player's flare) or DECOY_E (the enemy's, RR_SIMVER 78) sets it chasing
  the flare (EV2_DECOY).

Units are counted, never timed: nothing here knows a pixel or an adapter.
"""
import argparse
import math
import os
import struct
import sys
import zlib

RR_SIMVER = 86          # 2: four bolts, backdrops not turned, one bolt loop
                        # 3: rot3 without the 3k+2 term, the enemy position
                        #    turned on its integer words, the fence on range
                        # 4: the four backdrop directions out of the block
                        #    (cosmetic: FLT's, REGULUS-SPEC 12.6)
                        # 5: 4 and the size curve's third tuning, merged
                        # 6: the player's turn: one a tick to a HELD axis,
                        #    round robin, half steps by turn_rate (tacc)
                        # 7: the alt mount, ammunition, missiles and flares
                        #    in the bolt slots, the beam's targeting area,
                        #    the enemy's beam fired in its cone (it can miss)
                        # 8: W, the enemy-present flag and the local object
                        #    in the block; the spawn from the NAV block; the
                        #    checkpoint over both blocks; W's reortho beside
                        #    the enemy's (Phase 2, REGULUS-SPEC 17.7)
                        # 9: the player's speed stops at 0 on the way
                        #    through; a new press goes on (thold, 12.9)
                        # 10: the AREA THINGS: a kill leaves a debris FIELD
                        #    (turned, moved, measured, aged; two loot draws
                        #    at the kill), cleared by a jump (12.10) -
                        #    written here and in the SPEC, but the number
                        #    stayed 9 through the merge with Wave N6
                        # 11: 10 as built, and Wave N6's SYSTEM rules (NAV's
                        #    tick: no snap at the departure, the destination
                        #    pinned, the offer) - a SYSTEM flight recorded
                        #    under 9 replays differently (17.14, 17.20)
                        # 12: NAV's tick - out of subspace (an arrival,
                        #    an interception, an abort) the overlay goes
                        #    OFF (17.6, the owner 2026-12-06)
                        # 13: the PROPS (Wave N7, REGULUS-SPEC 12.11): a
                        #    local object's bump by its MODEL (MODEL_BUMP:
                        #    the drawn size), the lanegate a RING (LB_RING:
                        #    a bump on the frame, none through the aperture,
                        #    EV2_GATE there), and NAV's model ids 16 up kept
                        #    (no more drawn as the station)
                        # 14: NAV's tick - only an interception or an abort
                        #    earns the SEG_GRACE decisions skipped; an
                        #    arrival none (NAV plan 7.2: a fight is never
                        #    followed at once by another). Measured 4
                        #    interceptions in 44 jumps under 12
                        # 15: 13 and 14 merged
                        # (16 unused)
                        # 17: the gate's choice (Wave G5, REGULUS-SPEC
                        #    18.19): the NAV block's `lane` byte (FFh in
                        #    the start state) and EVT_LANE 3
                        # 18: THE LANE (G6, REGULUS-SPEC 18.20): the NAV
                        #    block's llen, EVT_LANE's second byte, NAV's
                        #    mode NM_LANE and its arrival at the far gate,
                        #    EVT_SYSREC 4
MAX_BOLTS = 4
TH_N = 2                # the area things' table (RR_SIMVER 10)
                        # 19: the local object's FACING (lfc, lfs: a
                        #    generated gate faces along its bearing),
                        #    ring_bump and the frame's basis turned by it
                        #    (REGULUS-SPEC 12.11, 18.23)
                        # (20: 18.24's - the planet's phase, the ring's
                        #    near clamp - built beside 21)
                        # 21: THE LANE 6 to 9 s (REGULUS-SPEC 18.25.2):
                        #    NAV's transit 218 + (len - 16) 110 / 48 ticks,
                        #    218..328 (109..291 under 19), so a lane's
                        #    arrival falls on another tick
                        # 22: SHIPS (REGULUS-SPEC 19.2, Phase 4a): the
                        #    POWER PLANT and its ROUTING (power_split), ARMOUR
                        #    on the hull after shields (armour_cut), the DRIVE
                        #    in the stat block (NAV's timers), events 5-9.
                        #    Today's three ships fly exactly as under 21
                        #    (layout_selfcheck); the guest keeps LAYOUT 21's
                        #    bytes until Wave H2 flips it (and bumps to 23)
                        # 23: 22's rules in 22's BYTES on the guest (Wave H2,
                        #    REGULUS-SPEC 19.16): LAYOUT 22 the default, the
                        #    player one of rrship's six CLASSES, the ENEMY
                        #    TIER rule at the spawn (the spawn record's
                        #    faction byte carries the tier in bits 5-7,
                        #    enemy_tier), EVT_ROUTE and EVT_PSTAT written by
                        #    FLT - a 22 recording is refused, not misread
                        # 24: THE PILOT (REGULUS-SPEC 12.8.1, 13.5.2): the
                        #    spawn record 11 bytes (byte 10 the enemy's
                        #    PILOT id, EVT_SPAWN's too), the block's `epilot`
                        #    after lfs (set by the spawn, 0 by despawn); the
                        #    start state's layout moved (NAV's zs, lane and
                        #    llen a byte on), no tick rule changed
                        # 25: ARMS A0 (REGULUS-SPEC 12.7.1-12.7.8): STATE
                        #    re-laid (the block's room 768, the NAV block at
                        #    768, the start state 1,024 bytes); the weapon
                        #    record's SPLIT byte (0, applied from A1) and its
                        #    kind's fx and GUN bits (read by nothing yet);
                        #    a slot's MOUNT bit (FK_MOUNT1): its pierce and a
                        #    bolt's fuse its mount's; a missile's lock and
                        #    turn its own (area, lead's high nibble). Today's
                        #    three weapons are rows of rrship.WEAPONS and fly
                        #    tick for tick as under 24; the classes fly the
                        #    plan's fits (the MASTIFF's rack 3, the KITE's,
                        #    PILGRIM's, LANTERN's LURCHERs, the ATLAS's WARDEN)
                        # 26: THE NEW HULLS (REGULUS-SPEC 19.9): the enemy
                        #    table grows - CUTTER, PICKET, FRIGATE and the
                        #    civil hulls (models 30-37) - an interceptor's
                        #    CLASS from its row, faction and tier (ENEMY_UP,
                        #    no draw), and a kill's field and loot by the
                        #    dead ship's PROFILE byte, not its model
                        # 27: ARMS A1 (REGULUS-SPEC 12.7.9): the SPLIT
                        #    applied in damage() - a hit's shield and hull
                        #    parts scaled by its record's two nibbles, a
                        #    slot's its MOUNT's (slot_split); split 0 the
                        #    rule as it was
                        # 28: ARMS A2 (REGULUS-SPEC 12.7.10): a beam's FX -
                        #    ARC (WARDEN, SCEPTRE) fires only on a target
                        #    inside its arc and range, and hits; BURST
                        #    (FOWLER) hits a target inside its cone (in_arc)
                        # 30: ARMS A3 (REGULUS-SPEC 12.7.11): the block's
                        #    `pheat` (a byte a player mount, appended):
                        #    HEAT (VIGIL, CRESSET) - `lead` a shot, -1 a
                        #    tick, HEAT_MAX locks to 255 and cools a step a
                        #    phase-2 tick to cold; DRAW (ARBALEST) - held to
                        #    draw, loosed on the release, dmg + draw / 3,
                        #    pierce draw x 2 to its own; NOVA (CORONA) - all
                        #    the energy, energy / 8 to the enemy and every
                        #    enemy missile killed in range; a missile's PAIR
                        #    (STARLING), EMP (PALL) and TRUE (LODESTONE);
                        #    EVT_RELOAD (11) refills the racks
                        # 31: THE UTILITIES (A3u, REGULUS-SPEC 12.7.12): the
                        #    block's `putil` (the two slots' tick kinds) and
                        #    `utim` x 2 (a cooldown, or bit 7 ON); MANTLE and
                        #    PORTCULLIS by EVT_UTIL (10), COURSER on input
                        #    bit 15 (IN_BURN), FETCH, THISTLE, TUSK,
                        #    GOVERNOR, REPRIEVE; the jammer holds a runner
                        #    inside its reach (it turns or outranges)
                        # 32: THE DOCK (built as 29, REGULUS-SPEC 19.18.6,
                        #    12.7.13): EVT_REFIT (12) - a launch after a
                        #    refit sets the block's hull, shield, energy,
                        #    racks and flares from the ship record; putil
                        #    from the record's utilities; no tick rule changed
                        # 33: THE PODS (H6, REGULUS-SPEC 19.10): a kill whose
                        #    field rolled TF_CARGO leaves a CARGO POD at the
                        #    field's centre in the first EMPTY thing (tloot
                        #    LOOT_KILL, the field's tseed: no draw); EVT_POD
                        #    takes a GROUP and makes the area's pod only when
                        #    no pod of that group stands (one pod an area); a
                        #    pod's tmodel is MDL_POD; with no enemy and no
                        #    hull shown, FRAME draws the nearest pod inside
                        #    POD_DRAW as object 0 (cosmetic)
                        # 35: FUEL (the fuel wave F1, REGULUS-SPEC 17.8.1,
                        #    18.20.1): the NAV block's two tanks, their
                        #    capacities and the jump's cost (6 bytes, 127);
                        #    NAV's tick spends them in a run's flight
                        #    (NVF_FUEL), refuses NO JUMP FUEL / NO SUB FUEL,
                        #    sets NVF_STRAND; EVT_REFIT 12 bytes - the
                        #    record's tanks too, at a launch after a REFUEL
                        # 36: THE ENEMIES' ARMS (A5, REGULUS-SPEC 12.7.14):
                        #    the block's eheat x 2, eutil, eutim, etier (385);
                        #    a row's mounts by its tier (rrship.ENEMY_TIERS)
                        #    before the tier rule; the enemy's fire reads
                        #    HEAT (its lock), ARC (a turret's arc for the
                        #    cone, it hits) and PAIR; its MANTLE pressed
                        #    under a quarter shields; a kill pod's tloot
                        #    LOOT_KILL | the tier (rrship.kill_drop)
                        # 37: JUMP FUEL'S STOCK (REGULUS-SPEC 19.18.10):
                        #    the STRANDED test reads a station's stock
                        #    (rrship.station_jamt) past the lanes sold
                        #    there - its POI's byte 15, NAV's arrival
                        #    stamp (record_sold), carried by EVT_SYSREC
                        # 38: THE PARLEY (REGULUS-SPEC 20.8): a spawn
                        #    record's profile byte bit 7 (SPAWN_PARLEY)
                        #    spawns the enemy HOLDING (AI_HOLD 6: it
                        #    steers at you, stops inside HOLD_HU, fires
                        #    nothing) for PARLEY_T decisions or until it is
                        #    hit; EVT_TALK (13): 1 engage, 2 leave (AI_FLEE
                        #    with LEAVE_T: it spools and jumps)
                        # 39: SALVAGE (REGULUS-SPEC 12.10.9): EVT_SALVAGE
                        #    (14) takes a LOAD of a field (tflags bits 3-4
                        #    count them, salv_loads its loads; the last
                        #    clears TF_SALV) and starts its ANIMATION
                        #    (bits 5-7, SALV_ANIM, down a step every 8th
                        #    tick); an exhausted field is consumed when
                        #    its animation ends; FRAME draws the pieces
                        #    flying into the hatch (fx_salv)
                        # 40: SALVAGE BY KEY, WRECKS AND BELTS (REGULUS-SPEC
                        #    12.10.10): EVT_SALVAGE's byte SALV_LOCAL | WORK_POD
                        #    - the LOCAL OBJECT worked (a wreck salvaged, a belt
                        #    mined): a TK_WORK thing (4) carries the animation
                        #    and is dropped at its end (work); WORK_POD a pod
                        #    too, LOOT_KILL, its tseed the block's seed
                        #    (pod_born's new seed). No draw
                        # 41 (built as 40): THE FACTIONS' PILOTS (REGULUS-SPEC 21.2): an
                        #    interceptor's pilot (the spawn record's byte
                        #    10) is its faction's - rrnav.pilot_for(faction,
                        #    ship), two a faction, the row's ship's low bit;
                        #    the galaxy's six sectors (rrgal GALVER 2,
                        #    GENVER 3)
                        # 42 (built as 40): THE ENEMY TABLE AND THE LADDERS (REGULUS-SPEC
                        #    19.9.3, 19.9.4): 22 rows - the classes' hulls
                        #    and the faction hulls fly as enemies (0..15),
                        #    six civil rows (16..21); ENEMY_UP retired: the
                        #    spawn record's ship byte is the class NAV's
                        #    ladder picked (rrnav.pick_enemy), its bit 7
                        #    SPAWN_LIV the faction's LIVERY (11.6.3); the
                        #    block's elivery (386), FRAME's RRSOL_LIV bits
                        # 43 (built as 42): THE PICK BY SEED and THE PARLEY FOR
                        #    ALL (REGULUS-SPEC 21.2, 21.3; RR_ABI 101): the
                        #    pilot is rrnav.pilot_for(faction, seed) - the
                        #    generator's word after decision 3, bit 5 (bit
                        #    7 is the parley's odds, bit 6 the
                        #    ladder's hull pick) - so a faction with no
                        #    gunship row meets both its pilots; every
                        #    faction's fighter and raider rows parley
                        #    (rrnav.PARLEY), each its own talk. No draw
                        # 44: THE SYSTEM'S OWN (REGULUS-SPEC 19.9.4; GENVER
                        #    4): an encounter row's faction 0 is the system
                        #    record's byte 14, its sector's holder
                        #    (rrnav.row_faction), resolved ONCE in the spawn
                        #    record's faction byte - the ladder, the parley
                        #    and the pilot pick all read the resolved one
                        # 45: THE SYSTEM'S PODS AND THE PLACE (RR_ABI 104,
                        #    REGULUS-SPEC 19.10.5, 18.22.1): EVT_PODBACK -
                        #    a listed pod put back in its area (pod_back);
                        #    and a SYSTEM flight's FIRST TICK makes the local
                        #    object HERE's (rrnav.nav_tick step 6: a local
                        #    POI's kind, model, bump and facing; none at a
                        #    body or in open space), so a CONTINUE starts
                        #    where it was saved
                        # 46: AN EMPTY FIELD GOES WITH ITS EXPLOSION (the
                        #    owner, 2026-12-08: "should just not have
                        #    'debris'. If it visually shows it, there should
                        #    be an action you can take on it"): things_tick
                        #    drops a thing that is no pod, with neither
                        #    TF_SALV nor TF_ANIM, from EXPL_T on - a kill
                        #    whose roll gave no salvage leaves its burst and
                        #    no field; a field's last load (and a TK_WORK)
                        #    goes the tick after its animation ends
                        # 47: EVERY KILL LEAVES A LOAD (the owner,
                        #    2026-12-08, Q181: "let's always give at least
                        #    one"): field_born sets TF_SALV on every field;
                        #    the salvage draw (SALV_CH, now 32/203/149)
                        #    decides the WHOLE field (salv_loads) against
                        #    ONE load - its TF_LOADS preset to salv_loads - 1
                        # 48: TWO PODS BACK IN ONE AREA LIE APART (the owner,
                        #    2026-12-08, Q113: "Do slightly spread them out"):
                        #    pod_back into thing 1 puts the pod POD_SPREAD
                        #    (192 hu, 96 m) to the right of thing 0's place
                        # 49: CIVIL SHIPS (REGULUS-SPEC 22.15): the spawn
                        #    record's profile byte's SPAWN_CIVIL (40h) and
                        #    SPAWN_FIGHTS (20h); AI_CIVIL (7) cruises and
                        #    never fires, its seeker never locks; the block's
                        #    edisp (the spawn's disposition and faction) and
                        #    flags SF_CIVIL / SF_PROV; THE PROVOCATION (a
                        #    damaging hit: FIGHTS -> AI_APPROACH, else
                        #    AI_FLEE with LEAVE_T); the racks refill beside
                        #    a civil ship (a COMBAT rule)
                        # 50: WARHORN AND HUSH (REGULUS-SPEC 12.7.12, 17.8):
                        #    the NAV block's `odds` byte (rrnav.odds_byte,
                        #    set with a run's tanks) scales each decision
                        #    point's danger, x5/4 a WARHORN, x3/4 a HUSH
                        # 51: OUT OF SUBSPACE FUEL (F2, REGULUS-SPEC 17.8.2):
                        #    a jump past the tank starts; the tank running
                        #    dry rolls DRIFT / GAS CLOUD / DISTRESS on NAV's
                        #    draw; the beacon, the tanker and the pirate in
                        #    the AREA tick; the NAV block's fstate (129) and
                        #    ftime (130) - 132 bytes, in the CRC and the start
                        # 52: A FUEL POD (REGULUS-SPEC 19.10.7): EVT_PICK on a
                        #    pod of tloot LOOT_FUEL puts its units (tseed) in
                        #    the sub tank to its capacity, the rest staying in
                        #    the pod (pod_pick); the pirate's kill leaves one
                        #    (NAV's fuel_pod) where its fuel went in the tank
                        # 53: THE GAS CLOUD A TALK (REGULUS-SPEC 17.8.2): the
                        #    roll's GAS drops out where the ship is (fstate
                        #    FE_GAS 6, the tank still 0); EVT_TALK 3
                        #    (TALK_FILL, the talk's FILLSUB) fills the sub
                        #    tank and clears fstate
                        # 54: THE PLAYER TURNS EVERY HELD AXIS (REGULUS-SPEC
                        #    12.5.1): one tacc += turn_rate a tick; a carry
                        #    turns each held axis a half step, pitch, yaw,
                        #    roll; tnext no longer written (RR_SIMVER 6's
                        #    round robin, one turn a tick, retired)
                        # 55: A TALK'S HURT (REGULUS-SPEC 12.12, 20.15):
                        #    EVT_HURT (16) db kind, db amount - HURT_HULL
                        #    takes amount% of hull_max, never the last point
                        #    (apply_hurt); HURT_SHIELD amount% of shield_max,
                        #    floor 0; the amount at most 100
                        # 56: A TRACKER ON THE HULL (REGULUS-SPEC 20.16.1,
                        #    talk rolls R4): NAV's odds byte's bit 7 raises
                        #    an interception's danger x5/4 after the fit's
                        #    (rrnav.odds_danger), set at a run's reinit from
                        #    RRRN_TALKX, cleared at a lane's ARRIVAL
                        # 57: INTERDICTION (REGULUS-SPEC 17.8.3): the block's
                        #    flags bit SF_CLOSE (20h), set by NAV's tick when
                        #    a HOSTILE ship is inside ESCAPE_HU, cleared by
                        #    every spawn and despawn; until it is set a
                        #    hostile not leaving (a hail too) refuses the player's J and stops a spool (DRIVE
                        #    INTERDICTED) - unless the odds byte's bit 6
                        #    (ODDS_SLIP: the PILGRIM) is set
                        # 58: THE RUNNER IS HELD (REGULUS-SPEC 17.8.4, the
                        #    owner's): the raider profile flees at a QUARTER
                        #    of its hull (flee_shift 1 -> 2), and a ship
                        #    fleeing a FIGHT (hull-low under a profile that
                        #    flees; not a provoked civil that does not fight)
                        #    cannot complete its jump with the player inside
                        #    ESCAPE_HU: its countdown PAUSES there, as under
                        #    PORTCULLIS (flee_held). A peaceful leave (LEAVE_T)
                        #    is not held
                        # 59: A CIVIL SHIP'S KILL (REGULUS-SPEC 22.15.8): its
                        #    pod's tloot carries LOOT_CIVIL (08h) beside
                        #    LOOT_KILL | the tier when edisp has SPAWN_CIVIL
                        #    (kill_pod) - rrship.kill_cargo's civil table
                        # 60: THE SKIRMISH IN A SYSTEM (REGULUS-SPEC 18.26.5,
                        #    the owner's, 2026-12-11): flags bit SF_SKIRM
                        #    (40h) - a SYSTEM flight begun as SETUP's
                        #    skirmish (new_system's `enemy`) - FREEZES at its
                        #    fight's end like a Skirmish, never dissolves
                        # 61: JUMP FUEL IN UNITS (REGULUS-SPEC 27): a lane's
                        #    entry charges its lane_cost (1-3 units by its
                        #    length) to a tank in units, and STRANDED is
                        #    (F) and not (P) and not (A) on the record's
                        #    facts byte (its head's byte 2, NAV's stamp;
                        #    rrship.strand_facts) - at an arrival and at
                        #    every retest (nv_watch)
                        # 62: COMBAT BY TIER (REGULUS-SPEC 26.2-26.4, wave
                        #    A1): the AI TIER TABLE (AIT, FLT's fs_ait) read
                        #    by the spawn's etier; the block's epress,
                        #    ecommit, ppark (387 -> 390); PRESSURE (damage
                        #    in, a leak out) gates EVADE and the flee line,
                        #    a COMMITMENT holds a state, TURN AND FIGHT out of
                        #    BREAK and EVADE (one draw), the PARKED player's
                        #    answers (BORESIGHT, STRAFE, STANDOFF), the
                        #    tier's fire cone, missile chance and the
                        #    bolt's LATERAL lead on the player's held turn
                        # 63: THE TIER SCALE (REGULUS-SPEC 26.6, 26.10, wave
                        #    A2): enemy_tier is TIER_SCALE's row (FLT's
                        #    fs_tscale), tier 0 a row too; hull and shield
                        #    40/50/62/110/130/300/340/240% by tier
                        # 64: A GIANT SKIMMED (REGULUS-SPEC 27.12, 27.13):
                        #    EVT_SALVAGE's SALV_LOCAL | WORK_SKIM | units -
                        #    work() puts the units in the SUB tank (FLT's
                        #    fl_slink: FWORK_SKIM)
                        # 65: THE EARLY TIERS PLAYABLE (REGULUS-SPEC 26.11,
                        #    the owner's play report): TIER_SCALE's damage
                        #    /64 at tiers 0-2 is 26/32/40 (was 64/68/72),
                        #    AIT's turnback at tiers 1-2 is 0 (was 16/32)
                        # 66: A LANE'S COST A DRAW (REGULUS-SPEC 27.3.1,
                        #    GALVER 5): the NAV block's `lcost` (appended),
                        #    set with lane and llen by EVT_LANE, whose node
                        #    byte carries it in bits 5-6; the lane's entry
                        #    charges it (no longer lane_cost(llen))
                        # 67: EVASION AND THE TIER'S SKILL (REGULUS-SPEC
                        #    26.13, the owner's report: hitscan beams no one
                        #    could avoid): an enemy beam that would hit
                        #    MISSES under evade_ch (the tier's miss plus the
                        #    player's speed across the line of sight and
                        #    jink; one draw), and TIER_SKILL's duty trims
                        #    the early tiers' turn_duty at the spawn (FLT's
                        #    fs_tskill, fl_tsk, fl_miss)
                        # 68: THE MINIMUM STEP (REGULUS-SPEC 12.7.5.1, the
                        #    owner, 2026-12-12: no grade may round to
                        #    nothing): every weapon and part grade moves
                        #    its stat at least a unit a grade (rrship
                        #    up_more/up_less; POWER on a FLINT 3/4/5, was
                        #    2/2/2), OUTPUT + g, a BREAKER at most 4 + g;
                        #    the grades nothing reads are refused (up_fits)
                        # 69: THE DRIVE's UPGRADES (REGULUS-SPEC 12.7.5.2,
                        #    the owner, 2026-12-13: "TURN RATE. The most
                        #    impactful thing in the game"): TURN turn_rate
                        #    x (10 + g) / 10, SPEED speed_max x (20 + g) /
                        #    20, each at least + g, before the load - the
                        #    ship record's RRSH_DRVUP (39), read by
                        #    rrship.fitted and the guest's rd_derive
                        # 70: THE TIER'S MINIMUM STEP (REGULUS-SPEC 26.14,
                        #    the owner, 2026-12-13): a tier over 100%
                        #    scales hull, shield and a mount's dmg at least
                        #    a unit past the tier below (tier_scaled,
                        #    TIER_STEP, FLT's fs_tstep); under 100% at
                        #    least 1 - a tier-7 PROWLER's 2-damage beam 7
                        # 71: A SKIRMISH IS ONLY ITS FIGHT (REGULUS-SPEC
                        #    18.26.5, the owner, 2026-12-13: "I'm getting
                        #    HAILED in QUICK SKIRMISH"): a jump in a flight
                        #    with SF_SKIRM rolls NO interception - its
                        #    decision points draw nothing (rrnav.jump_step's
                        #    `skirm`, NAV's nv_t_jump .dp)
                        # 72: JINK (REGULUS-SPEC 15.10.3, 26.13): the player
                        #    block's profile bit PSP_JINK - evade_ch's EVASION
                        #    term (e >> ev_sh) counts double, still under
                        #    ev_max; rd_derive sets it off the PERK FLAGS
                        # 73: COMBAT BALANCE PASS 1 (REGULUS-SPEC 26.15):
                        #    TIER_SKILL's duty trims every row, monotone by
                        #    tier; a base miss at every tier (24..8 at 3-7),
                        #    the evasion at shift 4 everywhere; TS_DMG 60 70
                        #    78 86 92 at tiers 3-7; the DRIVE's TURN +20/40/
                        #    60%, SPEED +10/20/30%, CAPACITY +40 a grade
                        # 74: COMBAT BALANCE PASS 2 (REGULUS-SPEC 26.16):
                        #    FRACTIONAL DAMAGE - an enemy weapon's hit is
                        #    scaled by its tier's dmg /64 as it lands, the
                        #    1/64ths carried in the block's `pfrac` (was
                        #    `tnext`; tier_hit, FLT's fl_dmgt), the mount's
                        #    dmg no longer scaled at the spawn; TS_DMG 26 32
                        #    40 50 60 72 86 104 and TS_HULL_PCT 40 50 62 100
                        #    125 160 210 280 (tier_curve_problems); from tier
                        #    4 the extension (extend_t) twice as long, and no
                        #    turn-back in it (EXT_HELD); the player's shield
                        #    delay counts down 3 / 6 / 2 a phase-2 tick by
                        #    routing BAL / SHD / WPN (ROUTE_DSTEP); the
                        #    player's PITCH a whole step on cycles whose cyc
                        #    & PITCH_MASK (1) is 0 - x1.5
                        # 75: THE TURN RETUNED (REGULUS-SPEC 26.16's
                        #    2026-12-14 note; the owner, a KITE at tier 3:
                        #    "much too quickly"): the player's PITCH a whole
                        #    step one cycle in four (PITCH_MASK 3) - x1.25;
                        #    the DRIVE's TURN +10/20/30% (DRV_TURN_DEN 10,
                        #    was 5: +20/40/60%)
                        # 76: THE MISSILE COOLDOWN (REGULUS-SPEC 12.7.2.1;
                        #    the owner: "one opening volley is one missile,
                        #    not the whole rack"): a missile LAUNCH holds its
                        #    mount max(cool, MSL_COOL 110) ticks, player and
                        #    enemy (a PAIR's two are one launch)
                        # 77: THE END FIGHTS AND THE TAIL RULE (REGULUS-
                        #    SPEC 26.18): a ship that cannot outrun the
                        #    player, the player behind it, is TAILED (FLT's
                        #    SC_jam bit 2): APPROACH turns rather than
                        #    extending, ATTACK's clock holds, BREAK's
                        #    extension holds while it gains; ATTACK's
                        #    head-on break wants the noses opposed (lz > 0
                        #    too); THE END TIER S (TIER_END 8: a ninth row
                        #    of TIER_SCALE, TIER_STEP, TIER_SKILL, AIT) for a
                        #    spawn whose ship byte carries SPAWN_END (bit 6,
                        #    RR_ABI 191), which flies its row's own profile
                        #    and never flees; a kill pod's tier at most 7
                        # 78: THE MISSILE REWORK (REGULUS-SPEC 12.7.2.2,
                        #    REGULUS-CREDITS-PLAN round 3 5; the owner,
                        #    2026-12-14): the player's LURCHER hits for 100
                        #    (was 40); an ENEMY's flare decoys a player's
                        #    missile DECOY_E (64)/256 (was DECOY_CH, 160) -
                        #    the player's flare an enemy's still DECOY_CH
                        # 79: THE MISSILE RETUNED (REGULUS-SPEC 12.7.2.3; the
                        #    owner, 2026-12-14): the LURCHER hits for 60 (100
                        #    at 78) - a missile scales by its UPGRADES, not
                        #    by the target's tier; DECOY_E stays 64
                        # 80: THE TURN BY CLASS AND THE SLOW SHIP FIGHTS
                        #    (REGULUS-SPEC 26.16.2, 26.19; the owner,
                        #    2026-12-14): the classes' turn_rate x0.92
                        #    (WREN, CORSAIR, PILGRIM, MAGPIE), x0.80 (KITE,
                        #    LANTERN), the heavies as they were - pitch still
                        #    x1.25 the yaw; a ship that cannot outrun the
                        #    player (slower) is not held in its extension; a
                        #    slow HEAVY (turn_k 4 up) gets no doubled
                        #    extension, no head-on break in ATTACK, and in
                        #    CIRCLE outside break_r x 4 it ATTACKs (SLOW_RULE,
                        #    HEAVY_K)
                        # 81: THE WEAPONS UP TO THE FLINT'S CURVE (docs/plans/
                        #    REGULUS-WEAPON-PRICES-PLAN.md B1-B5, REGULUS-SPEC
                        #    12.7.5.4; the owner, 2026-12-16): a weapon's
                        #    POWER STEP (rrship `pstep`, rd_pstep), SAKER the
                        #    fast bolt and SERPENTINE the heavy shell, the
                        #    round guns' damage a round up (a rack is ~3
                        #    kills), a DRAW's RATE on its draw, the NOVA
                        #    energy / 4 + dmg on 120, the MASTIFF's turn
                        #    turn_k 4 / 136 (26.16.3)
                        # 82: the MASTIFF's turn_rate 136 -> 123 (31.3
                        #    degrees a second: 75% of 81's gain; 26.16.3)
                        # 83: NO DROP-OUT EARLY IN A JUMP (REGULUS-SPEC
                        #    17.8.5, the owner 2026-12-16): the decision
                        #    points from rrnav.jump_min - max(SEG_TICKS,
                        #    3/8 of the ticks) - and a SHORT's stand-off
                        #    reached before it fires at it (rrenc.stand_fires)
                        # 84: the owner's decisions on the arms audit
                        #    (REGULUS-SPEC 12.7.5.5, 2026-12-18): the ATLAS's
                        #    armour 90 -> 95, RANGE on a bolt its life too,
                        #    a DRIVE part the quicker spool; RATE refused on
                        #    a missile, PIERCING on a DRAW (no tick moved)
                        # 85: THE RARES AS LOOT (REGULUS-SPEC 19.10.3.3, the
                        #    owner 2026-12-18): LODESTONE's round back a jump
                        #    (rrnav.lode_jump, 12.7.11.2) - NAV's lane entry;
                        #    and CORONA's NOVA drawn as its BURST (frame_nova,
                        #    12.7.11.3 - FLT's FrameState, cosmetic)
                        # 86: A PROVOKED CIVIL IS HELD (REGULUS-SPEC 17.8.4.1,
                        #    the owner 2026-12-20): flee_held holds a ship
                        #    spawned civil and provoked inside ESCAPE_HU,
                        #    fighting back or not, whatever its hull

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


def beam_hits(d, z, r, hit_radius, area=0):
    """The crosshair test: d lateral, z depth (same units), r true range.
    LOCK (a hit) iff z > 0 and d * 1024 <= (R_app + area) * z, R_app =
    (A(r) * hr) >> 5, area the weapon's targeting area (RR_SIMVER 7)."""
    C(alu=3)
    if z <= 0:
        return False
    rapp = ((atab(r) * hit_radius) >> 5) + area
    C(mul=2, alu=9, shi=2, shb=15, mem=1)
    return (d << 10) <= rapp * z


# ---------------------------------------------------------------------------
# the state block: an explicit little-endian layout
# ---------------------------------------------------------------------------

WEAPON = [('kind', 'u8'), ('dmg', 'u8'), ('cool', 'u8'), ('energy', 'u8'),
          ('range', 'u8'),     # x128 hu; no fire at or past it
          ('speed', 'u8'),     # bolt: hu per tick
          ('life', 'u8'),      # bolt, missile: ticks
          ('lead', 'u8'),      # bolt: lead time = range >> lead; missile:
                               #   the seeker's cone, |x|, |y| < z >> lead
          ('ammo', 'u8'),      # rounds at a fight's start; 0: on energy
          ('area', 'u8')]      # beam: the targeting area, view units
WEAPON21 = WEAPON
# RR_SIMVER 23 (REGULUS-SPEC 19.2.1): the weapon record gains PIERCE - /256
# of the target's ARMOUR a hit ignores (armour_cut on max(0, armour -
# pierce)). 0 on every weapon today: reserved for the armour-piercing
# weapons the owner asked for (2026-12-07), BALLISTICS among them - a
# future WK_ kind with rounds of its own, as the missile's (ammo) are
WEAPON22 = WEAPON + [('pierce', 'u8'),
                     # RR_SIMVER 25 (REGULUS-SPEC 12.7.2, REGULUS-WEAPONS-
                     # PLAN 1.3): the SPLIT - two signed nibbles, high vs
                     # SHIELDS, low vs HULL, a part's damage x (8 + v) / 8.
                     # 0 (x1) on every weapon built: wave A1's FLT applies it
                     ('split', 'u8')]
STAT21 = [('speed_max', 's16'), ('rev_max', 's16'), ('accel', 'u16'),
          ('turn_k', 'u8'), ('turn_duty', 'u8'),
          ('shield_max', 'u16'), ('shield_rech', 'u8'), ('shield_delay', 'u8'),
          ('hull_max', 'u16'), ('energy_max', 'u16'),
          ('energy_rech', 'u8'), ('hit_radius', 'u8'),
          ('w', WEAPON, 2),
          ('bump', 'u8'),        # x2 hu; bump range = (player + enemy) * 2
          ('model', 'u8'), ('profile', 'u8'),
          ('turn_rate', 'u8'),   # flown by the player: half steps a tick, /256
          ('flares', 'u8')]      # flares carried at a fight's start
# RR_SIMVER 22's stat block (REGULUS-SPEC 19.2): the POWER PLANT replaces the
# two recharge bytes (in shield_rech's place), ARMOUR takes energy_rech's,
# and the jump DRIVE is appended - 44 bytes. Live on the guest from Wave H2;
# until then LAYOUT 21 (STAT21) is what FLT and every recording carry, and
# the same rules are computed from shield_rech/energy_rech (power_split).
STAT22 = [('speed_max', 's16'), ('rev_max', 's16'), ('accel', 'u16'),
          ('turn_k', 'u8'), ('turn_duty', 'u8'),
          ('shield_max', 'u16'), ('plant', 'u8'), ('shield_delay', 'u8'),
          ('hull_max', 'u16'), ('energy_max', 'u16'),
          ('armour', 'u8'),      # /256 of hull damage removed, after shields
          ('hit_radius', 'u8'),
          ('w', WEAPON22, 2),
          ('bump', 'u8'), ('model', 'u8'), ('profile', 'u8'),
          ('turn_rate', 'u8'), ('flares', 'u8'),
          ('drive', 'u8')]       # the escape spool, ticks (NAV's tick)
STAT = STAT21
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
           ('extend_t', 'u8'),   # BREAK: decisions flying straight out
           ('msl_ch', 'u8')]     # locked: a missile when a draw is below
BOLT = [('pos', 'p24', 3), ('vel', 's16', 3), ('life', 'u8'),
        ('flags', 'u8'),        # FK_*: bit0 owner (0 player, 1 enemy),
                                # bit1 a missile, bit2 a flare, bit3 a
                                # missile decoyed, bits 4-5 its flare's slot
        ('dmg', 'u8'),
        ('aux', 'u16')]         # a missile: its steer's scale q (msl_aim)
THING = [('tkind', 'u8'),       # TK_*: 0 none, 1 a debris FIELD, 2 a cargo
                                # POD, (3 a WRECK: reserved), 4 a WORK's
                                # animation (RR_SIMVER 40)
         ('tflags', 'u8'),      # TF_*: SALV, CARGO (rolled at the kill),
                                # IN (the player inside it, phase 0)
         ('tsrc', 'u8'),        # what made it: the dead ship's RRMDL_*
         ('tage', 'u8'),        # ticks since it was born, to 255
         ('tseed', 'u16'),      # its pieces' cosmetic seed (no draw)
         ('T', 'p24', 3),       # its position, hu, the player's frame
         ('trad', 'u8'),        # its radius, 16 hu
         ('tloot', 'u8'),       # its CONTENTS HANDLE: a loot record in the
                                # RUN block, 0FFh none (Phase 3 assigns)
         ('trange', 'u16'),     # rlen(T) at the last phase 0
         ('tmodel', 'u8')]      # a prop's model (a pod, a wreck), 0FFh none
def _mk_state(stat, spare):
    return [('tick', 'u16'), ('seed', 'u16'), ('result', 'u8'),
             ('flags', 'u8'),       # bit0: AI frozen (DBG pins a pose); SF_ENEMY
                                    # an enemy present; SF_SYS a system flight
             ('events', 'u16'), ('events2', 'u16'),
             ('range', 'u16'), ('far_timer', 'u16'),
             ('bump_cool', 'u8'),
             ('ph', 'u8'),          # tick phase: the enemy's 0 pitch, 1 yaw, 2 decide
             ('cyc', 'u8'),         # count of completed phase cycles, wraps
             ('pfrac', 'u8'),       # (RR_SIMVER 74, REGULUS-SPEC 26.16) the
                                    # player's DAMAGE CARRY: the 1/64ths of a
                                    # point an enemy's tiered hits left over
                                    # (tier_hit; RR_SIMVER 6-53's `tnext`, the
                                    # turn's round robin, unwritten 54-73)
             # player
             ('pspeed', 's16'), ('pshield', 'u16'), ('phull', 'u16'),
             ('penergy', 'u16'), ('pcool', 'u8', 2), ('pdelay', 'u8'),
             ('tacc', 'u8'),        # the player's turn owed, 1/256 half step
             ('pammo', 'u8', 2),    # rounds left, by mount (ammo weapons)
             ('pflare', 'u8'), ('plock', 'u8'), ('pfcool', 'u8'),
             # enemy
             ('P', 'p24', 3),
             ('thold', 'u8'),       # the PLAYER's thrust latch (RR_SIMVER 9):
                                    # the IN_THR_* bit of the hold that stopped
                                    # the ship at 0, while that key stays down
             ('X', 's16', 3), ('Y', 's16', 3), ('Z', 's16', 3),
             ('espeed', 's16'), ('ewant', 's16'), ('eshield', 'u16'),
             ('ehull', 'u16'), ('eenergy', 'u16'), ('ecool', 'u8', 2),
             ('edelay', 'u8'), ('ai', 'u8'), ('ai_timer', 'u8'),
             ('tpitch', 's8'), ('tyaw', 's8'), ('side', 's8'),
             ('hit_age', 'u8'), (spare, 'u8'),  # 22: proute, the player's ROUTING
             ('eammo', 'u8', 2), ('eflare', 'u8'), ('elock', 'u8'),
             ('efcool', 'u8'),
             ('rtmp', 's16'),       # reortho: a dot product between two stages
             ('mnext', 'u8'),       # the missiles' round robin: the next slot
             ('mslot', 'u8'),       # ...the one steering this cycle, 0FFh none
             ('T', 's16', 3),       # the player in the enemy's frame (phase 1)
             ('E', 's16', 3),       # its displacement a tick, 8.8 (phase 0)
             # RR_SIMVER 8: the player's orientation and the local object
             ('WX', 's16', 3),      # the world's x axis in the player's frame
             ('WY', 's16', 3),      # ...its y
             ('WZ', 's16', 3),      # ...its z (s2.14)
             ('lkind', 'u8'),       # the local object's POI kind, 0 none
             ('lmodel', 'u8'),      # ...its model (RRMDL_*, or a prop's id)
             ('L', 'p24', 3),       # ...its position, hu, the player's frame
             ('lbump', 'u16'),      # ...its bump radius, hu
             ('lrange', 'u16'),     # ...rlen(L), this tick
             ('bolt', BOLT, MAX_BOLTS),
             ('pstat', stat, 1), ('estat', stat, 1),
             ('prof', PROFILE, 1),
             # RR_SIMVER 10: the AREA THINGS (REGULUS-SPEC 12.10), PACKED - the
             # live ones are things 0 .. n-1, so thing 0's tkind says whether
             # there are any
             ('thing', THING, TH_N),
             # RR_SIMVER 19: the LOCAL OBJECT'S FACING about the system's z
             # axis, s2.14 - the model's x axis is (lfc, lfs, 0) in the world;
             # (0, 0): none, the model's axes the world's. NAV writes it with
             # lkind (rrnav.local_object): a GENERATED record's gate faces along
             # its bearing from the sun (REGULUS-SPEC 18.23); anything else 0.
             ('lfc', 's16'), ('lfs', 's16'),
             # RR_SIMVER 24: THE ENEMY'S PILOT (REGULUS-SPEC 12.8.1): the
             # spawn record's byte 10, kept while the enemy is present (0
             # with none: despawn). Cosmetic - no tick reads it - but in the
             # block, so a segment begun mid-fight knows who flies the enemy
             ('epilot', 'u8'),
             # RR_SIMVER 30 (ARMS A3, REGULUS-SPEC 12.7.11): the HEAT or the
             # DRAW of each of the player's mounts (VIGIL, CRESSET: heat,
             # 0..HEAT_MAX-1, a lock HEAT_MAX..255; ARBALEST: the draw,
             # 0..its full draw). The enemy's are A5's (no enemy row
             # carries a gauge weapon before it)
             ('pheat', 'u8', 2),
             # RR_SIMVER 31 (A3u, REGULUS-SPEC 12.7.12): the player's UTILITY
             # slots - their TICK KINDS (UK_*, slot 0 the low nibble) and a
             # byte each: a cooldown in phase-2 ticks, or a toggle's bit 7 ON
             ('putil', 'u8'), ('utim', 'u8', 2),
             # RR_SIMVER 36 (A5, REGULUS-SPEC 12.7.14): the ENEMY's - a HEAT
             # byte a mount (as pheat), its one ACTIVE utility's tick kind
             # and timer (phase-2 ticks), and the danger TIER it was spawned
             # at (its kill pod's drop, rrship.kill_drop)
             ('eheat', 'u8', 2), ('eutil', 'u8'), ('eutim', 'u8'), ('etier', 'u8'),
             ('elivery', 'u8'),
             # RR_SIMVER 49 (REGULUS-SPEC 22.15.2): the DISPOSITION the ship
             # was spawned with - the spawn's profile bits 5-6 (SPAWN_FIGHTS,
             # SPAWN_CIVIL) and the spawn record's faction's low four bits;
             # written at every spawn, never changed after
             ('edisp', 'u8'),
             # RR_SIMVER 61 (REGULUS-SPEC 26.2-26.4, wave A1): the enemy's
             # PRESSURE (damage taken, leaking: saturates 255), its
             # COMMITMENT's countdown (decisions a chosen state is held
             # before a hit may change it) and the count of decisions the
             # player has been PARKED (to 255) - all three zeroed at a spawn
             ('epress', 'u8'), ('ecommit', 'u8'), ('ppark', 'u8')]


STATE = _mk_state(STAT21, 'espare2')

SIZES = {'u8': 1, 's8': 1, 'u16': 2, 's16': 2, 'p24': 3}
FMT = {'u8': 'B', 's8': 'b', 'u16': 'H', 's16': 'h'}


class Rec:
    """A record of named fields (a group in the layout). The simulation's
    state (spec STATE) also carries `nav`, the NAV block's bytes (rrnav
    NAV_BLOCK, REGULUS-SPEC 17.7): RRST_NAV of STATE on the guest."""

    def __init__(self, spec):
        for name, kind, *n in spec:
            cnt = n[0] if n else 1
            if isinstance(kind, list):
                v = [Rec(kind) for _ in range(cnt)]
                setattr(self, name, v if cnt > 1 else v[0])
            else:
                setattr(self, name, [0] * cnt if cnt > 1 else 0)
        if spec is STATE:
            self.nav = bytearray(nvb()['SIZE'])

    def copy(self):
        r = unpack_into(Rec(STATE), STATE, pack(self))
        r.nav = bytearray(self.nav)
        return r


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

# THE LAYOUT SWITCH (REGULUS-SPEC 19.2, REGULUS-SHIPS-PLAN 6.1). The rules are
# RR_SIMVER 22's in both; the BYTES are the guest's. 21 (the default until
# Wave H2): today's 43-byte STAT and 364-byte block, which FLT, every
# recording and `emit` carry; the power split read from shield_rech and
# energy_rech, armour 0, NAV's drive constants. 22: STAT22 (plant, armour,
# drive) and the block's spare byte made `proute`. H2 flips the default with
# FLT, NAV and VID in one commit. `RR_LAYOUT=22` in the environment selects
# 22 at import, for a host that wants it before then.
# AS BUILT (Wave H2, RR_SIMVER 23): 22 is the default and the guest's bytes;
# 21 stays for layout_selfcheck (today's three ships fly alike in both) and
# `RR_LAYOUT=21` - nothing on the guest reads it any more.
LAYOUT = 22


def use_layout(v):
    """Select layout 21 or 22: rebinds STAT, STATE and their sizes."""
    global LAYOUT, STAT, STATE, STATE_SIZE, STAT_SIZE
    assert v in (21, 22), v
    LAYOUT = v
    STAT = STAT21 if v == 21 else STAT22
    STATE = _mk_state(STAT, 'espare2' if v == 21 else 'proute')
    STATE_SIZE = _size(STATE)
    STAT_SIZE = _size(STAT)


use_layout(int(os.environ.get('RR_LAYOUT', '22')))


def offs_of(name):
    """The block's offset of a top-level field (FS_<name> to the assembler)."""
    off = 0
    for nm, kind, *n in STATE:
        if nm == name:
            return off
        off += (_size(kind) if isinstance(kind, list) else SIZES[kind]) * (n[0] if n else 1)
    raise KeyError(name)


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
    """The checkpoint CRC (RR_SIMVER 8, REGULUS-SPEC 17.7): the simulation
    block and then the NAV block, one run of bytes."""
    return crc16(pack(st) + bytes(st.nav))


# --- the NAV block, as this file needs it (tools/rrnav.py is its layout:
# NAV_BLOCK, written once; imported late, as rrnav imports this file)
RRST_NAV = 768          # STATE: the NAV block's offset (rrabi.inc; 384 until RR_SIMVER 25)
START_SIZE = 1024       # a recording's start state: STATE[0 .. 1024) (512 until RR_SIMVER 25)
_NVB = None


def nvb():
    """-> {FIELD: offset, ..., 'SIZE': bytes}: rrnav's NAV_BLOCK."""
    global _NVB
    if _NVB is None:
        import rrnav
        lay, total = rrnav.nav_block_layout()
        _NVB = {name.upper(): at for name, at, _ in lay}
        _NVB['SIZE'] = total
    return _NVB


def pack_start(st):
    """The start state: the 1,024 bytes the two blocks lie in, the gaps 0."""
    b = pack(st)
    out = bytearray(START_SIZE)
    out[:len(b)] = b
    out[RRST_NAV:RRST_NAV + len(st.nav)] = st.nav
    return bytes(out)


def unpack_start(data):
    """pack_start's inverse -> a Rec(STATE) with its nav."""
    st = unpack_into(Rec(STATE), STATE, data[:STATE_SIZE])
    st.nav = bytearray(data[RRST_NAV:RRST_NAV + nvb()['SIZE']])
    return st


# ---------------------------------------------------------------------------
# constants: input word, events, AI states, weapon kinds, results
# ---------------------------------------------------------------------------

IN_PITCH_UP, IN_PITCH_DN = 0x0001, 0x0002
IN_YAW_L, IN_YAW_R = 0x0004, 0x0008
IN_ROLL_L, IN_ROLL_R = 0x0010, 0x0020
IN_THR_UP, IN_THR_DN = 0x0040, 0x0080
IN_FIRE1, IN_FIRE2 = 0x0100, 0x0200
IN_NEXT = 0x0400          # next target: reserved, no effect with one enemy
IN_FLARE = 0x0800         # F: drop a flare (RR_SIMVER 7)
IN_BURN = 0x8000          # B held: COURSER burns (RR_SIMVER 31; plan 10.5)
IN_MASK = 0x8FFF          # bits 12-14 are NAV's: the sim ignores them

EV_P_BEAM, EV_P_BOLT, EV_E_BEAM, EV_E_BOLT = 0x0001, 0x0002, 0x0004, 0x0008
EV_E_SHIELD, EV_E_HULL, EV_P_SHIELD, EV_P_HULL = 0x0010, 0x0020, 0x0040, 0x0080
EV_BUMP, EV_E_DEAD, EV_P_DEAD, EV_E_JUMP = 0x0100, 0x0200, 0x0400, 0x0800
EV_LOST, EV_P_BEAM_HIT, EV_E_BEAM_HIT, EV_ALARM = 0x1000, 0x2000, 0x4000, 0x8000
# the second word (RR_SIMVER 7): the alt mount, missiles and flares
EV2_P_MSL, EV2_E_MSL = 0x0001, 0x0002           # a missile launched
EV2_P_FLARE, EV2_E_FLARE = 0x0004, 0x0008       # a flare dropped
EV2_MSL_E, EV2_MSL_P = 0x0010, 0x0020           # a missile hit the enemy / you
EV2_DECOY = 0x0040        # a dropped flare took a missile (its one draw)
EV2_FIZZLE = 0x0080       # a missile spent itself: its life, or on a flare
EV2_LOCK = 0x0100         # the player's seeker locked this tick
EV2_ELOCK = 0x0200        # the enemy's seeker locked on the player this tick
EV2_NEAR = 0x0400         # an enemy missile chasing you is within MSL_NEAR
EV2_NOLOCK = 0x0800       # the alt key on a missile with no lock: nothing
EV2_DRY = 0x1000          # a key on a mount or flares with nothing left
EV2_FIELD = 0x2000        # a debris field was born (a kill: RR_SIMVER 10)
EV2_GATE = 0x4000         # inside a RING's aperture slab (RR_SIMVER 13): no
                          # state; in a run SCR takes it into the gate's lane (18.25)

AI_APPROACH, AI_ATTACK, AI_BREAK, AI_CIRCLE, AI_EVADE, AI_FLEE = range(6)
AI_HOLD = 6             # (RR_SIMVER 38, REGULUS-SPEC 20.8) the PARLEY: holding, not firing
AI_CIVIL = 7            # (RR_SIMVER 49, REGULUS-SPEC 22.15) a CIVIL ship: cruising, never firing
AI_NAMES = ['APPROACH', 'ATTACK', 'BREAK', 'CIRCLE', 'EVADE', 'FLEE', 'HOLD', 'CIVIL']
SPAWN_PARLEY = 0x80     # the spawn record's profile byte: a parley spawn
SPAWN_CIVIL = 0x40      # (RR_SIMVER 49) ...a CIVIL ship (22.15.1)
SPAWN_FIGHTS = 0x20     # ...which, provoked, FIGHTS BACK (clear: it flees)
SPAWN_PMASK = 0x1F      # ...its AI profile
PARLEY_T = 240          # decisions (12.14 Hz): about 20 s of patience
HOLD_HU = 4096          # it stops inside this range of you
ESCAPE_HU = 5000        # rrnav ESCAPE_HU (2.5 km): no jump out of a fight with
                        # the other ship inside it - yours (NAV) and, since
                        # RR_SIMVER 58, a fleeing enemy's (flee_held)
LEAVE_T = 12            # a paid-off pirate's spool, decisions (1 s)
TALK_ENGAGE, TALK_LEAVE, TALK_FILL = 1, 2, 3  # EVT_TALK's byte (3: RR_SIMVER 53)
HURT_HULL, HURT_SHIELD = 1, 2   # (RR_SIMVER 55, REGULUS-SPEC 12.12) EVT_HURT's
                                # kind; 3 TRACK and 4 JAM are the talk rolls' R4
HURT_MAX = 100                  # an EVT_HURT's amount, a percent, at most this
HURT_FLOOR = True               # (a red arm's switch: the hull's last point taken)
FLEE_HOLD = True                # (a red arm's switch: RR_SIMVER 58's flee_held off)

WK_NONE, WK_BEAM, WK_BOLT, WK_MSL = 0, 1, 2, 3
# THE WEAPON RECORD'S KIND BYTE (RR_SIMVER 25, REGULUS-SPEC 12.7.2): bits
# 0-1 the engine's kind above, bits 2-4 the FX (a per-kind enum of the ONE
# special behaviour a weapon has, 0 none: rrship.FX_*), bit 5 GUN (hitscan
# on rounds, drawn as tracer dots: wave A2). Every reader masks WK_MASK; an
# fx is read by the wave that builds it and by nothing before
WK_MASK = 0x03
WK_FXSH, WK_FXMASK = 2, 0x1C
WK_GUN = 0x20
# a beam's FX read by the tick (RR_SIMVER 28, REGULUS-SPEC 12.7.10; rrship.FX_*):
# ARC - self-aimed, it fires only while the target is inside its arc and
# range and then hits; BURST - fired on the key, it hits a target inside its
# cone and range. `lead` is the arc: 0 the front hemisphere, 255 all round,
# n a cone |x|, |y| < z >> (n - 1)
WK_FX_ARC, WK_FX_BURST = 3, 5
# ...and A3's (RR_SIMVER 30, REGULUS-SPEC 12.7.11): HEAT - `lead` a shot,
# HEAT_MAX locks; DRAW - held to draw `lead` ticks, loosed on the release;
# NOVA - everything in range at once. A MISSILE's fx: PAIR (two a press),
# EMP (its hit stalls the shields and takes energy), TRUE (no flare decoys it)
WK_FX_HEAT, WK_FX_DRAW, WK_FX_NOVA = 1, 2, 4
WK_MFX_PAIR, WK_MFX_EMP, WK_MFX_TRUE = 1, 2, 3
# a slot's flags (BOLT.flags)
FK_ENEMY, FK_MSL, FK_FLARE, FK_DECOY = 0x01, 0x02, 0x04, 0x08
FK_FSHIFT = 4             # bits 4-5: the slot of a decoyed missile's flare
FK_FMASK = 3 << FK_FSHIFT  # (its mask; RR_SIMVER 74)
FK_MOUNT1 = 0x40          # bit 6 (RR_SIMVER 25): fired by MOUNT 1 (the alt) -
FK_MSH = 6                # its pierce and a bolt's fuse are that mount's

# the block's flags (RR_SIMVER 8; bit 0 is DBG's AI freeze)
SF_FROZEN, SF_ENEMY, SF_SYS = 0x01, 0x02, 0x04
# (RR_SIMVER 49, REGULUS-SPEC 22.15.2) SF_CIVIL: the ship present is CIVIL
# and unprovoked; SF_PROV: a civil ship was provoked (NAV records the fact,
# RRRN_CIVF, and clears it)
SF_CIVIL, SF_PROV = 0x08, 0x10
# (RR_SIMVER 57, REGULUS-SPEC 17.8.3) SF_CLOSE: the hostile present has been
# inside ESCAPE_HU (NAV sets it; every spawn and despawn clears it) - until
# then its INTERDICTION holds the player's drive
SF_CLOSE = 0x20
# (RR_SIMVER 60, REGULUS-SPEC 18.26.5) SF_SKIRM: a SYSTEM flight that is
# SETUP's skirmish - its enemy spawned at the setup; its fight's end FREEZES
SF_SKIRM = 0x40
# (RR_SIMVER 72, REGULUS-SPEC 15.10.3, 26.13) PSP_JINK: the PLAYER's stat
# block's `profile` byte (an enemy's AI profile, 0..2; the host presets the
# player flies carry theirs, so the TOP bit), bit 7 - the run's perk JINK: evade_ch's EVASION term << JINK_SH, x4 (RR_SIMVER 73; x2 at 72) (the
# base miss and ev_max unchanged). rd_derive sets it off the run's PERK
# FLAGS, so it rides the derived block - EVT_PSTAT and the start state, both
# recorded - and the black box replays it
PSP_JINK = 0x80
JINK_SH = 2             # JINK's evasion term << this (FJINK_SH: that many SHL AX, 1;
                        # RR_SIMVER 73, 26.15: x4, was x2 - measured, x2 moved no fight)
# the local object (RR_SIMVER 8): its bump radius, hu, by POI kind (rrnav
# KIND_NAMES: 4 STATION, 5 GATE, 6 BELT, 7 BEACON, 8 WRECK, 9 COMET) - first
# numbers.
# The size curve's ceiling is R_BUMP (150 m): nearer, a mesh grows no more,
# so a station is solid out to it
LOCAL_BUMP = {4: 300, 5: 300, 6: 300, 7: 80, 8: 160, 9: 160}
# ...and by its MODEL where the model is a prop (RR_SIMVER 13, Wave N7,
# REGULUS-SPEC 12.11): the drawn size, rrmodel.prop_bump(radius) = 300 x the
# lattice radius / 17 rounded to 10 (every model meets the size curve's
# ceiling at 150 m, the built-in station radius 17 at 300), so what you see
# is what you bump; t_regulus_model holds this table to the compiled radii.
# A model not here (R3D's own) keeps its KIND's. The LANEGATE is a RING
# (LB_RING | its bounding radius): inside the sphere ring_bump decides, in the
# gate's own frame - no bump through the aperture, a bump on the frame.
LB_RING = 0x8000
MODEL_BUMP = {16: 230, 17: LB_RING | 370, 18: 260, 19: 260, 20: 230, 21: 300,
              22: 260, 23: 320, 24: 280, 25: 340, 26: 280, 27: 390, 28: 320,
              29: 140,
              # the ship hulls (rrmodel SHIP_FIRST up, REGULUS-SPEC 11.6.1):
              # wren, pilgrim, atlas, lantern, magpie, cutter, picket, frigate
              30: 260, 31: 350, 32: 350, 33: 300, 34: 320, 35: 350, 36: 280, 37: 370,
              # the faction hulls (REGULUS-SPEC 11.6.2): bigbox, prowler,
              # warden, jalopy, talon, dropvan, mattock, skip, jerrycan,
              # liner, bulker - rrmodel.prop_bump of each radius
              38: 300, 39: 280, 40: 340, 41: 280, 42: 320, 43: 250, 44: 300,
              45: 320, 46: 280, 47: 280, 48: 300,
              # the sky's local things (REGULUS-SPEC 17.1.2): comet, then the
              # derelict warship, freighter, station section
              49: 210, 50: 300, 51: 300, 52: 280}
MODEL_BUMP0 = 16        # the first prop id (rrmodel.PROP_FIRST)
# the lanegate's frame in hu (its lattice x 300/17: aperture +-9, rim +-14,
# depth +-4 about the way through, its model x axis - lanegate.rrm)
RING_IN, RING_OUT, RING_D = 160, 250, 70
RING_PERSP = 4096       # hu: a RING nearer is drawn in true perspective
                        # (RRSOL_PERSP, frame_objects; REGULUS-SPEC 11.3.3) -
                        # farther the weak path draws it within a pixel, and
                        # rrrender's PERSP words need S > 2048 (selfcheck)


def local_bump(kind, model):
    """A local object's lbump: its model's (a prop), else its kind's."""
    return MODEL_BUMP.get(model, LOCAL_BUMP.get(kind, 0))
K_STATION = 4
MDL_STATION = 3         # RRMDL_STATION
MDL_POD = 4             # RRMDL_POD (RR_ABI 73): R3D's own, the cargo pod
ARRIVE_HU = 6000        # rrnav ARRIVE_HU: a local object 3 km ahead on arrival
LOCAL_DRAW_HU = 24000   # rrnav LOCAL_DRAW_HU: with an enemy, drawn inside 12 km

# THE AREA THINGS (RR_SIMVER 10, REGULUS-SPEC 12.10): kinds, flags, and the
# debris field's first numbers - by the dead ship's model (RRMDL_* 0 fighter,
# 1 gunship, 2 raider): its radius (16 hu) and its loot chances (/256 a draw)
TK_NONE, TK_FIELD, TK_POD, TK_WRECK = 0, 1, 2, 3
TK_WORK = 4                     # (RR_SIMVER 40, 12.10.10) the local object WORKED:
                                # a thing that is only a salvage's animation
WORK_SKIM = 0x40        # (RR_SIMVER 64, REGULUS-SPEC 27.12) a GIANT SKIMMED: the byte's
#                         low six bits the units into the SUB tank (no pod)
SALV_LOCAL, WORK_POD = 0x80, 0x01   # EVT_SALVAGE's byte for it (a field's is its
                                # index), and its bit: a cargo pod too
TF_SALV, TF_CARGO, TF_IN = 0x01, 0x02, 0x04
TF_LOADS = 0x18                 # (RR_SIMVER 39, 12.10.9) a field's LOADS TAKEN, 0..3
TF_ANIM = 0xE0                  # ...its SALVAGE ANIMATION, steps left (0 none)
SALV_ANIM = 7                   # the steps a load's animation starts with: one
                                # every 8th tick (st.tick & 7 == 0), so 49-56
                                # ticks, 1.35-1.54 s
SALV_RULE = True                # (red arms' switch: a load takes nothing)
EMPTY_RULE = True               # (RR_SIMVER 46; the red arm's switch: an
                                # empty field stays, as before)
ONE_RULE = True                 # (RR_SIMVER 47; the red arm's switch: a
                                # missed salvage draw leaves no load, as 46)
FIELD_RAD = [8, 12, 10]         # 128, 192, 160 hu (64 to 96 m)
SALV_CH = [32, 203, 149]        # a draw under it: the field's WHOLE salvage
                                # (salv_loads), else ONE load (RR_SIMVER 47;
                                # every field has salvage - the chances keep
                                # a gunship's and a raider's scrap a kill as
                                # it was at 224 and 192 when a miss was none)
CARGO_CH = [32, 64, 128]        # ...and under this, a cargo pod (raiders
                                # carry)
NM_AREA = 0                     # rrnav NM_AREA: flying in a system's area (18.26.4)
NM_JUMP = 2                     # rrnav NM_JUMP: the NAV block's mode byte
NM_LANE = 4                     # ...and NM_LANE (RR_SIMVER 16, 18.20): a lane
                                # leaves every thing behind as a jump does
                                # (offset 0) - a jump leaves every thing
EXPL_T = 48                     # ticks an explosion plays (1.32 s; SHL's
                                # RESULT screen comes 55 ticks on, 15.1)
EX_HULL = 6                     # ...of which the hull is drawn white
RES_NONE, RES_WON, RES_LOST, RES_E_ESCAPED, RES_P_ESCAPED = range(5)
RES_NAMES = ['fighting', 'player won', 'player destroyed', 'enemy escaped',
             'player escaped (contact lost)']

BOLT_SPARE = 40          # ticks a bolt outlives range >> 5 (spawn_bolt)
BOLT_FUSE = 16           # hu added to the target's hit radius for a bolt:
                         # since RR_SIMVER 25 every bolt's own (its record's
                         # `area`, 12.7.2); this is the value the table gives
BUMP_DMG = 4             # shield points to each ship, once per BUMP_COOL
BUMP_COOL = 36
ALARM_SHIFT = 2          # player hull below hull_max >> 2: alarm event
# missiles and flares (RR_SIMVER 7): first numbers, not a balance pass
LOCK_T = 18              # ticks the target holds the seeker's cone: a lock -
                         # since RR_SIMVER 25 every missile's own (`area`)
MSL_TURN = 2             # a steer moves vel by <= (speed << 8) >> this, an
                         # axis - since RR_SIMVER 25 every missile's own (its
                         # `lead`'s high nibble; the low nibble its cone)
MSL_QTERM = 1024         # ...or by <= speed << 8 (a full re-aim) once the aim's
                         # q is this or more: within speed x 16 hu of its target
MSL_FUSE = 24            # hu added to the target's hit radius for a missile
MSL_NEAR = 1536          # hu on every axis: an enemy missile is NEAR you
FLARE_LIFE = 72          # ticks a flare burns (2 s)
FLARE_COOL = 18          # ticks between two flares of one ship
FLARE_FUSE = 32          # hu: a decoyed missile spends itself on its flare
FLARE_R = 1280           # hu on every axis: the enemy flares an inbound missile
DECOY_CH = 160           # /256: a missile chasing the dropper takes the flare
DECOY_E = 64             # (RR_SIMVER 78) /256: ...when the dropper is the ENEMY
                         # (its flare vs the player's missile; the player's
                         # flare vs the enemy's keeps DECOY_CH)
HEAT_MAX = 192           # (RR_SIMVER 30) heat at or past it LOCKS the mount:
                         # the byte goes to 255 and cools one a phase-2 tick;
                         # under HEAT_MAX it is cold (0) - 192 ticks, 5.3 s
PAIR_DX = 32             # hu: a PAIR's second missile starts this far right
MSL_COOL = 110           # (RR_SIMVER 76, REGULUS-SPEC 12.7.2.1) a missile LAUNCH
                         # holds its mount at least this (3 s), player and
                         # enemy: one opening volley is one missile (a PAIR's
                         # two are one launch); a record's own `cool` above it
                         # stands
EMP_DELAY = 255          # an EMP hit: the target's shield_delay counter (7 s)
EMP_DRAIN = 100          # ...and the energy it takes (to 0)

# ---------------------------------------------------------------------------
# the presets: three ships (both sides) and three AI profiles
# ---------------------------------------------------------------------------


# THE POWER PLANT, ROUTING, ARMOUR AND DRIVE (RR_SIMVER 22, REGULUS-SPEC 19.2)
ROUTE_BAL, ROUTE_SHD, ROUTE_WPN = 0, 1, 2       # proute; 0 BALANCED (a zeroed block)
ROUTE_N = 3
ROUTE_Q = (2, 3, 1)     # the shield's quarters of the plant, by routing
ROUTE_NAMES = ('BAL', 'SHD', 'WPN')             # the HUD field (TS_ROUTE)
ARMOUR_MAX = 192        # 75%: a stat block's armour at most (the derivation clamps)
DRIVE_STD = 109         # today's ESCAPE_SPOOL and CHARGE_T; JT_SPOOL 36 = (109 >> 2) + 9


ROUTE_QG = (2, 4, 0)    # ...with a GOVERNOR (RR_SIMVER 31): routing all the way
# THE SHIELD's DELAY BY ROUTING (COMBAT BALANCE PASS 2, RR_SIMVER 74, 26.16;
# the owner, 2026-12-14): the player's shield_delay counts down by this a
# phase-2 tick - SHD's 6 is half the delay (a 110-tick WREN's 55), BAL's 3
# as ever, WPN's 2 half as long again (165): routing is a real choice
ROUTE_DSTEP = (3, 6, 2)


def power_split(ps, route=ROUTE_BAL, gov=False):
    """-> (s, w): shield points every 12 ticks, energy every phase-2 tick.
    Layout 22: s = (plant x ROUTE_Q[route]) >> 2, w = plant - s (GOVERNOR:
    ROUTE_QG). Layout 21 carries the BALANCED split as shield_rech and
    energy_rech (route 0)."""
    if LAYOUT == 21:
        return ps.shield_rech, ps.energy_rech
    s = (ps.plant * (ROUTE_QG if gov else ROUTE_Q)[route]) >> 2
    return s, ps.plant - s


def stat_armour(ps):
    return 0 if LAYOUT == 21 else ps.armour


def stat_drive(ps):
    """NAV's drive (19.2): the escape spool and the recharge in ticks."""
    return DRIVE_STD if LAYOUT == 21 else ps.drive


def drive_timers(ps):
    """-> (JT_SPOOL, ESCAPE_SPOOL, CHARGE_T) of a stat block (REGULUS-SPEC
    19.2): (drive >> 2) + 9, drive, drive. 36, 109, 109 at DRIVE_STD."""
    d = stat_drive(ps)
    return (d >> 2) + 9, d, d


# THE ENEMY TIER RULE (REGULUS-SPEC 19.9; RR_SIMVER 23): an enemy is scaled
# by the danger TIER of the node it is met in (rrgal TIERS, 0..7; a system
# record's byte 13) when it is SPAWNED - the spawn record's faction byte
# carries the tier in its top three bits (SPAWN_TSH), NAV writes it, FLT's
# take_spawn applies it. Tier 0 is the table as it is.
TIER_MAX = 7
SPAWN_TSH = 5           # the spawn record's byte 3: faction | tier << 5
SPAWN_FMASK = (1 << SPAWN_TSH) - 1


# THE TIER SCALE (REGULUS-SPEC 26.6, wave A2): the tier rule as a TABLE, a
# row a tier: hull_max's and shield_max's scale and a mount's damage scale,
# each /64, and the armour added. Emitted as FLT's fs_tscale (fl_tier).
# These first rows ARE the formula RR_SIMVER 23-61 computed - v + (v x
# tier) >> 3 is v x (64 + 8 tier) >> 6, d + (d x tier) >> 4 is d x (64 +
# 4 tier) >> 6, armour + 8 tier - byte for byte.
# RR_SIMVER 62 (wave A2, the first rebalance, measured by `ttk`, 26.10): the
# hull and shield percentages 40 50 62 | 110 130 | 300 340 240 - the early
# cut buys the minute, the last columns before REGULUS the hardest fights
# (tier 7 shared with the END fights' big hulls, so it is held lower); the
# damage and armour rows are the formula's, unchanged.
TS_FIELDS = ('hull', 'shield', 'dmg', 'armour')
TIER_SCALE_FORMULA = [(64 + 8 * t, 64 + 8 * t, 64 + 4 * t, 8 * t) for t in range(TIER_MAX + 1)]
TS_HULL_PCT_73 = (40, 50, 62, 110, 130, 300, 340, 240)
# COMBAT BALANCE PASS 2 (RR_SIMVER 74, 26.16; the owner, 2026-12-14: "the
# enemy ships scale up too much for current player ships to handle"): the
# hull and shield row a smooth climb, ~1.25x a tier from tier 3's 100% -
# 130 -> 300% at tier 5 was the cliff a stock WREN fell off (2% won, its
# tier-5 fights timing out at 445 s against a hull it could not wear down),
# and tier 7 the top of the row again (it was held under tier 6 for the END
# fights; `ttk`'s END band is re-measured against it)
TS_HULL_PCT = (40, 50, 62, 100, 125, 160, 210, 280)
# RR_SIMVER 65 (26.11, the owner's play report and his recording: a tier-0
# raider stripped a stock WREN's shields in its first pass while losing
# under a quarter of its own, and killed it in eleven): the damage scale /64
# at tiers 0-2 is 26/32/40 - 41/50/62%, the hull row's own cut - not the
# formula's 64/68/72. Tiers 3-7 keep the formula's 64 + 4 tier.
# COMBAT BALANCE PASS 1 (RR_SIMVER 73, 26.15): tiers 3-7 52 60 72 82 92 -
# the formula's 76 at tier 3 nearly doubled tier 2's 40 (the cliff every
# stock fit fell off: a WREN won 0% of its tier-3 PICKET fights), so the
# row climbs in steps of 8-12 to the formula's 92 at tier 7
TS_DMG_73 = (26, 32, 40, 60, 70, 78, 86, 92)
# COMBAT BALANCE PASS 2 (RR_SIMVER 74, 26.16): with FRACTIONAL DAMAGE (the
# tier scales each HIT, tier_hit) the row is a curve, ~1.2x a tier - every
# beam's average hit climbs with it (a 2-damage beam 0.81 1.0 1.25 1.56
# 1.88 2.25 2.69 3.25 by tier, was the whole points 1 1 1 1 3 4 5 6)
TS_DMG = (26, 32, 40, 50, 60, 72, 86, 104)
# THE CURVE'S RULE (tier_curve_problems): each row climbs STRICTLY tier by
# tier, the damage row by at most CURVE_DMG_MAX a tier and the hull row by
# at most CURVE_HULL_MAX (its one wide step is the early cut's end, 62 ->
# 100%) - no cliff
CURVE_DMG_MAX = 1.30
CURVE_HULL_MAX = 1.65
TIER_SCALE = [((p * 64 + 50) // 100, (p * 64 + 50) // 100, TS_DMG[t], 8 * t)
              for t, p in enumerate(TS_HULL_PCT)]
# THE END TIER, "S" (REGULUS-SPEC 26.18, RR_SIMVER 77, 2026-12-14; the
# owner: the END fights "tuned on their own", tier 7 being also about five
# ordinary systems a galaxy): a NINTH row of every tier table - TIER_SCALE,
# TIER_STEP, TIER_SKILL, AIT - read by an END spawn alone. Its etier is
# TIER_END (8): NAV's END steps carry SPAWN_END in the SHIP byte (the record's
# own byte, copied as it is: no NAV code), take_spawn / FLT's fl_tspawn read
# it - the node's tier in the faction byte is not read, and the ship flies its
# ROW's own profile, not the spawn's. Its hull and shield scale is ONE OF the
# tier rows' (TS_HULL_END in TS_HULL_PCT: the minimum step's ranks stay the
# tiers', so fl_tsv's loop over tiers 0-7 is the closed form at S too); its
# damage scale, skill and AI row are its own. Outside the climb rules
# (tier_curve_problems, tier_skill_problems' monotone duty). The kill pod's
# loot reads it as tier 7 (LOOT_KILL's three bits).
TIER_END = 8
TIER_ROWS = TIER_END + 1
TS_HULL_END = 125       # (tier 4's: a lighter hull than tier 7's 280% - the
TS_DMG_END = 120        #  END ships die in decided fights - hitting harder,
TS_ARM_END = 32         #  /64, than tier 7's 104; armour + tier 4's 32)
assert TS_HULL_END in TS_HULL_PCT, 'S shares a tier row\'s hull scale (the minimum step\'s ranks)'
TIER_SCALE.append(((TS_HULL_END * 64 + 50) // 100, (TS_HULL_END * 64 + 50) // 100, TS_DMG_END,
                   TS_ARM_END))
assert all(0 < r[0] < 256 and 0 < r[1] < 256 and 0 < r[2] < 256 and r[3] < 256 for r in TIER_SCALE)


# THE TIER'S MINIMUM STEP (RR_SIMVER 70, REGULUS-SPEC 26.14; the owner,
# 2026-12-13, after a tier-7 PROWLER's 2-damage beam hit like a tier-0
# one: 2 x 92 >> 6 = 2 at every tier). The upgrades' rule (12.7.5.1)
# applied to the tier scale: a tier whose scale is ABOVE 64 (100%) leaves
# every scaled stat at least one unit past the tier whose scale is next
# below it - TIER_STEP is the scale's RANK among the field's distinct
# scales over 64 (1 for the lowest), 0 at or under 64, and
#     scaled(v, t) = k_t + max(v, max over j with 64 < s_j <= s_t of
#                                 ((v x s_j) >> 6) - k_j)
# - the iteration R(t) = max(v x s_t >> 6, R(next below) + 1) from R = v at
# 100%, written closed so the guest needs no sort. It is never under the
# formula, and v + k_t at least (the owner's "v + step"). A scale UNDER 64
# (tiers 0-2's cut) keeps the formula: a cut may round two early tiers to
# the same small value (the step down would take damage off the smallest
# beams beyond what the table says), floored at 1 - a mount that hits keeps
# hitting, a hull is never 0. A stat that is 0 stays 0 (no shields given).
TIER_MINSTEP = True     # (the red arm's switch: the formula alone)
# COMBAT BALANCE PASS 2 (RR_SIMVER 74, 26.16): a mount's dmg is no longer
# scaled at the spawn - the tier scales each HIT, in 1/64ths of a point, the
# remainder CARRIED (tier_hit) - so the step is hull's and shield's alone
TS_STEPPED = (0, 1)     # the fields it steps: hull, shield (armour adds 8 t)


def _tier_ranks(f):
    up = sorted({r[f] for r in TIER_SCALE[:TIER_MAX + 1] if r[f] > 64})
    return [up.index(r[f]) + 1 if r[f] > 64 else 0 for r in TIER_SCALE]


TIER_STEP = [tuple(c) for c in zip(*[_tier_ranks(f) if f in TS_STEPPED else [0] * TIER_ROWS
                                     for f in range(len(TS_FIELDS))])]
assert all(0 <= v < 128 for r in TIER_STEP for v in r)


def tier_scaled(v, t, f):
    """A stat v at tier t by TIER_SCALE's field f (0 hull, 1 shield, 2 dmg)
    with the minimum step - FLT's fl_tier .v/.d (fs_tstep). The cap (255 a
    mount's dmg) is the caller's."""
    if v == 0:
        return 0
    st = TIER_SCALE[t][f]
    x = (v * st) >> 6
    if TIER_MINSTEP and st > 64:
        assert t <= TIER_MAX or TIER_SCALE[t][f] in [r[f] for r in TIER_SCALE[:TIER_MAX + 1]]
        acc = v
        for j in range(TIER_MAX + 1):
            sj = TIER_SCALE[j][f]
            if 64 < sj <= st:
                acc = max(acc, ((v * sj) >> 6) - TIER_STEP[j][f])
        x = acc + TIER_STEP[t][f]
    return max(1, x) if TIER_MINSTEP else x


def tier_curve_problems(dmg=None, hull=None):
    """COMBAT BALANCE PASS 2's curve (REGULUS-SPEC 26.16) -> the failures:
    TS_DMG and TS_HULL_PCT rise STRICTLY from tier to tier, by at most
    CURVE_DMG_MAX and CURVE_HULL_MAX a tier. emit refuses FLT's tables on
    one."""
    dmg = TS_DMG if dmg is None else dmg
    hull = TS_HULL_PCT if hull is None else hull
    bad = []
    for nm, row, mx in (('dmg', dmg, CURVE_DMG_MAX), ('hull', hull, CURVE_HULL_MAX)):
        for t in range(1, len(row)):
            if row[t] <= row[t - 1]:
                bad.append('%s: tier %d %d not over tier %d %d' % (nm, t, row[t], t - 1, row[t - 1]))
            elif row[t] > row[t - 1] * mx:
                bad.append('%s: tier %d %d is a cliff over tier %d %d (x%.2f, at most x%.2f)'
                           % (nm, t, row[t], t - 1, row[t - 1], row[t] / row[t - 1], mx))
    return bad


def tier_order_problems():
    """THE TIER'S MINIMUM STEP, proved (REGULUS-SPEC 26.14): for every enemy
    class (rrship.ENEMIES), its hull_max, shield_max, armour and the dmg of
    every mount it flies at any tier (rrship.enemy_trecs), and every pair of
    tiers a, b whose scale for that field strictly orders them (s_a < s_b):
    enemy_tier's value at b is STRICTLY past a's when s_b is over 64 (the
    step), and at least a's when both are under 64 (a cut may round two
    early tiers alike) - a stat that is 0 excepted, and a value at its cap
    (255, ARMOUR_MAX). -> a list of the failures (empty: proved). emit
    refuses to write FLT's tables on one."""
    import rrship
    bad = []
    for e, nm in enumerate(rrship.ENEMIES):
        base = ENEMY_SHIPS[nm]
        recs = {(m, w['dmg']) for t in range(TIER_MAX + 1)
                for m, w in enumerate(rrship.enemy_trecs(e, t))}
        rows = [('hull', 0, None), ('shield', 1, None), ('armour', 3, None)] + \
               [('mount %d dmg %d' % (m, v), 2, (m, v)) for m, v in sorted(recs)
                if not FRAC_RULE]       # (74: a mount's dmg is the hit's, tier_hit)
        for say, f, mv in rows:
            if mv is None:
                d0 = base
            else:
                d0 = dict(base, w=[dict(w) for w in base['w']])
                d0['w'][mv[0]]['dmg'] = mv[1]
            vals = []
            for t in range(TIER_MAX + 1):
                q = enemy_tier(d0, t)
                vals.append(q['w'][mv[0]]['dmg'] if mv else
                            q[{0: 'hull_max', 1: 'shield_max', 3: 'armour'}[f]])
            cap = ARMOUR_MAX if f == 3 else (255 if f == 2 else 0x10000)
            v0 = mv[1] if mv else base.get({0: 'hull_max', 1: 'shield_max', 3: 'armour'}[f], 0)
            if v0 == 0 and f != 3:
                continue
            for a in range(TIER_MAX + 1):
                for b in range(TIER_MAX + 1):
                    sa, sb = TIER_SCALE[a][f], TIER_SCALE[b][f]
                    if sa >= sb or vals[a] >= cap:
                        continue
                    if (sb > 64 or f == 3) and vals[b] <= vals[a] or vals[b] < vals[a]:
                        bad.append('%s %s: tier %d %d, tier %d %d' % (nm, say, a, vals[a], b, vals[b]))
    return bad


# THE TIER'S SKILL (RR_SIMVER 67, REGULUS-SPEC 26.13; the owner's play report
# of 2026-12-12: an early PICKET still turned and hit too much, and a beam is
# hitscan - nothing the player did could make one miss). Four bytes a tier,
# TS_SKILL's order, emitted as FLT's fs_tskill:
#   duty    ANDed into the row's turn_duty at the spawn (fl_tier): the early
#           tiers turn on fewer phases (0xEE trims the PICKET's and the
#           PROWLER's every-cycle 0xFF to the fighter's six bits in eight)
#   miss    /256: an enemy BEAM that would hit misses under this - a worse
#           gunner at the early tiers - ...
#   ev_sh   ...plus the player's EVASION >> this (evade_ch): its speed across
#           the enemy's line of sight and, a turn key held, its jink
#   ev_max  ...the sum at most this
TS_SKILL = ('duty', 'miss', 'ev_sh', 'ev_max')
# COMBAT BALANCE PASS 1 (RR_SIMVER 73, REGULUS-SPEC 26.15; the owner's play
# report of 2026-12-13: "the enemy is quite simply offscreen most of the
# game", "the later beam weapons not missing"): the duty trims every row at
# every tier, MONOTONE - each mask keeps 0x92's bits (the heavies' three)
# and adds bits so the every-cycle FF rows (PICKET, PROWLER), the EE
# fighters and the B6 raiders each turn no faster at a tier than at the next
# (bits in eight, FF/EE/B6: 4/3/4 at tier 0, 5/4/4 at 1-3, 6/4/4, 6/5/4,
# 7/5/4, 7/6/5 at 7 - was 6/5/5, 7/6/5, 7/6/5, then 8/6/5); a late beam
# still MISSES - a base 40..20 /256 at tiers 3-7 (was 24 12 0 0 0) - and the
# player's evasion counts at the early tiers' shift, 4, at every tier (was
# 5 5 5 6 6), its cap 176..144 (was 160..96)
TIER_SKILL = [
    (0xB2, 80, 4, 208),
    (0xF2, 64, 4, 208),
    (0xF2, 48, 4, 192),
    (0xFA, 24, 4, 176),
    (0xFA, 20, 4, 168),
    (0xFB, 16, 4, 160),
    (0xFB, 12, 4, 152),
    (0xFE, 8, 4, 144),
    (0xFE, 8, 4, 144),          # S (26.18): the END fights'
]
TIER_SKILL_TODAY = (0xFF, 0, 15, 0)     # RR_SIMVER 66: no trim, every beam that hits
SKILL_RULE = True       # (the red arm's switch: every tier reads TIER_SKILL_TODAY)
EVADE_RULE = True       # (...the miss's evasion term off: the base alone)
EV_JK = 5               # the jink: (|pspeed| x turn_rate) >> (turn_k + this)
assert len(TIER_SKILL) == TIER_ROWS and all(len(r) == len(TS_SKILL) for r in TIER_SKILL)
assert all(0 <= v < 256 for r in TIER_SKILL for v in r)


def tier_skill_problems(table=None):
    """COMBAT BALANCE PASS 1's rules on TIER_SKILL (REGULUS-SPEC 26.15),
    proved -> a list of failures (empty: holds):
      * the duty trim is MONOTONE: for every enemy row's turn_duty, the
        bits it keeps at a tier are no more than at the next tier;
      * the heavies are never trimmed: every mask keeps 0x92's bits;
      * a beam still MISSES at every tier: the base miss is over 0 and
        falls (or holds) from tier to tier, and the evasion term is live
        (ev_sh <= 4, ev_max over the base) - flying matters at every tier."""
    tb = TIER_SKILL if table is None else table
    bad = []
    duties = sorted({ENEMY_SHIPS[n]['turn_duty'] for n in SHIP_NAMES[:CIVIL_FIRST + 6]})
    for d in duties:
        bits = [bin(d & r[0]).count('1') for r in tb]
        for t in range(min(len(tb), TIER_MAX + 1) - 1):     # (S outside, 26.18)
            if bits[t] > bits[t + 1]:
                bad.append('duty %02Xh: tier %d keeps %d bits, tier %d %d' % (d, t, bits[t], t + 1,
                                                                             bits[t + 1]))
    for t, (duty, miss, sh, mx) in enumerate(tb):
        if duty & 0x92 != 0x92:
            bad.append('tier %d: the mask %02Xh trims a heavy (0x92)' % (t, duty))
        if miss <= 0:
            bad.append('tier %d: a beam never misses at the base (miss %d)' % (t, miss))
        if 0 < t <= TIER_MAX and miss > tb[t - 1][1]:
            bad.append('tier %d: misses more (%d) than tier %d (%d)' % (t, miss, t - 1, tb[t - 1][1]))
        if sh > 4 or mx <= miss:
            bad.append('tier %d: the evasion term is weak (ev_sh %d, ev_max %d)' % (t, sh, mx))
    return bad


def tier_skill(t):
    return TIER_SKILL[t] if SKILL_RULE else TIER_SKILL_TODAY


# FRACTIONAL DAMAGE (COMBAT BALANCE PASS 2, RR_SIMVER 74, REGULUS-SPEC 26.16;
# the owner, 2026-12-14: "the enemy ships scale up too much"): a 2-damage
# beam scaled at the spawn in whole points went 1 1 1 1 3 4 5 6 by tier -
# no curve can be smooth in those steps. An enemy weapon's HIT on the player
# (its beam, its bolt or missile) is scaled by the tier's dmg /64 when it
# lands, the 1/64ths left over carried in the block's `pfrac` into the next:
#     v = dmg x TIER_SCALE[etier][2] + pfrac;  pfrac = v & 63;  hit = v >> 6
# so a 2-damage beam at 70/64 hits 2 2 2 2 2 2 2 2 3 ... - 2.1875 a hit on
# the average, exactly. The mount's dmg stays its preset's (enemy_tier no
# longer scales it); the hit's pierce, split and armour are as before, on the
# scaled hit. The beam's fall-off is the preset's (beam_damage), then scaled.
FRAC_RULE = True        # (the red arm's switch: the spawn's whole points, 73)
FRAC_CARRY = True       # (...and the carry: each hit truncated alone)


def tier_hit(st, dmg):
    """An enemy weapon's hit of `dmg` (its preset's points) at the enemy's
    tier -> the points it does, the carry kept (FLT's fl_dmgt)."""
    if not FRAC_RULE:
        return dmg
    v = dmg * TIER_SCALE[st.etier][2] + (st.pfrac if FRAC_CARRY else 0)
    st.pfrac = v & 63
    C(mul=1, mem=3, alu=6)
    return v >> 6


def enemy_tier(d, tier):
    """An enemy preset (a dict set_stat takes) at danger tier `tier`, by
    TIER_SCALE's row: hull_max and shield_max x its scale >> 6, each
    mount's dmg x its scale >> 6 (at most 255) - each with the MINIMUM STEP
    over 100% and at least 1 under it (tier_scaled, RR_SIMVER 70) - armour
    + its add (at most ARMOUR_MAX). Tier 0 too: its row is a row like any
    other."""
    assert 0 <= tier <= TIER_END
    ad = TIER_SCALE[tier][3]
    d = dict(d)
    d['w'] = [dict(w) for w in d['w']]
    d['hull_max'] = tier_scaled(d['hull_max'], tier, 0)     # (RR_SIMVER 70: the
    d['shield_max'] = tier_scaled(d['shield_max'], tier, 1)  #  minimum step, 26.14)
    if not FRAC_RULE:                   # (RR_SIMVER 74, 26.16: the tier scales
        for w in d['w']:                # the HIT, tier_hit - not the mount)
            w['dmg'] = min(255, tier_scaled(w['dmg'], tier, 2))
    d['armour'] = min(ARMOUR_MAX, d.get('armour', 0) + ad)
    d['turn_duty'] = d.get('turn_duty', 0) & tier_skill(tier)[0]     # (RR_SIMVER 67)
    return d


def W(kind, dmg, cool, energy, rng, speed=0, life=0, lead=0, ammo=0, area=0, pierce=0,
      split=0, fx=0, gun=False):
    """An engine weapon record (REGULUS-SPEC 12.7.2). The FREE FIELDS by
    kind (RR_SIMVER 25): a bolt's `area` is its FUSE (hu added to the
    target's radius), a missile's its LOCK (ticks), a missile's `lead` its
    TURN shift << 4 | its cone. `ammo` is the RACK (rounds a fight)."""
    assert 0 <= fx < 8
    return dict(kind=kind | fx << WK_FXSH | (WK_GUN if gun else 0), dmg=dmg, cool=cool,
                energy=energy, range=rng, speed=speed, life=life, lead=lead, ammo=ammo,
                area=area, pierce=pierce, split=split)


def wk(w):
    """A record's ENGINE kind (WK_*), whatever its fx and GUN bits."""
    return (w['kind'] if isinstance(w, dict) else w.kind) & WK_MASK


def fxof(w):
    """A record's FX (its kind's bits 2-4), 0 none."""
    return ((w['kind'] if isinstance(w, dict) else w.kind) & WK_FXMASK) >> WK_FXSH


def lock_t(w):
    """The count a seeker locks at for an alt mount: a missile's own (its
    `area`, RR_SIMVER 25), LOCK_T for anything else (whose plock stays 0)."""
    return w.area if wk(w) == WK_MSL else LOCK_T


# THE WEAPONS TABLE (RR_SIMVER 7): every new number in one place - first
# numbers, NOT a balance pass. A beam's `area` is its targeting area (view
# units, the view's half-height 512: 16 is two CGA pixels); a missile's
# `range` (x128 hu) is how far its seeker locks, `speed` hu a tick, `life`
# ticks, `lead` its seeker's cone (|x|, |y| < z >> lead: 3 is +-7 degrees),
# `cool` ticks between two, `ammo` its rounds. FLARES: rounds a ship carries.
BEAM_AREA = 16           # the player's beams (an upgrade widens it)
EBEAM_AREA = 24          # the enemy's (they fire in a cone and can miss)
MISSILE = W(WK_MSL, 60, 36, 0, 32, 24, 200, MSL_TURN << 4 | 3, ammo=3, area=LOCK_T)  # the player's
EMISSILE = W(WK_MSL, 32, 120, 0, 32, 22, 200, MSL_TURN << 4 | 3, ammo=2, area=LOCK_T)  # an enemy's
FLARES = {'fighter': 3, 'gunship': 4, 'raider': 5}          # the player's
EFLARES = {'fighter': 2, 'gunship': 3, 'raider': 3}         # an enemy's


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
# RR_SIMVER 22 (REGULUS-SPEC 19.2): each preset also carries its POWER PLANT
# (the split at BALANCED equals its shield_rech and energy_rech: 5 -> 2, 3;
# 7 -> 3, 4), ARMOUR 0 and today's DRIVE - so these three fly exactly as
# under 21 in either layout (selfcheck: layout_equivalence).
SHIPS = {
    # fast, fragile, quick beam; a missile on the alt mount
    'fighter': dict(speed_max=3100, rev_max=800, accel=48, turn_k=4,
                    turn_duty=0, turn_rate=171, shield_max=150, shield_rech=2,
                    shield_delay=110, hull_max=120, energy_max=400,
                    energy_rech=3, hit_radius=20,
                    w=[W(WK_BEAM, 2, 12, 8, 22, area=BEAM_AREA), MISSILE],
                    bump=75, model=0, profile=0, plant=5, armour=0, drive=DRIVE_STD,
                    flares=FLARES['fighter']),
    # slow, tough, bolts first; four missiles (RR_SIMVER 7: its beam is gone)
    'gunship': dict(speed_max=2000, rev_max=600, accel=24, turn_k=5,
                    turn_duty=0, turn_rate=171, shield_max=220, shield_rech=3,
                    shield_delay=130, hull_max=220, energy_max=600,
                    energy_rech=4, hit_radius=30,
                    w=[W(WK_BOLT, 18, 24, 20, 40, 32, 150, 5, area=BOLT_FUSE),
                       dict(MISSILE, ammo=4)],
                    bump=75, model=1, profile=1, plant=7, armour=0, drive=DRIVE_STD,
                    flares=FLARES['gunship']),
    # fastest, weakest, turns between the two; its alt stays a bolt gun on
    # ENERGY (no missiles), and it carries the most flares
    'raider': dict(speed_max=3600, rev_max=900, accel=60, turn_k=4,
                   turn_duty=0, turn_rate=128, shield_max=120, shield_rech=2,
                   shield_delay=90, hull_max=100, energy_max=360,
                   energy_rech=3, hit_radius=18,
                   w=[W(WK_BEAM, 2, 12, 8, 20, area=BEAM_AREA),
                      W(WK_BOLT, 12, 40, 26, 36, 38, 120, 5, area=BOLT_FUSE)],
                   bump=75, model=2, profile=2, plant=5, armour=0, drive=DRIVE_STD,
                    flares=FLARES['raider']),
}
ENEMY_SHIPS = {
    # out-turns the player's fighter (65 deg/s against 43) and hits harder
    'fighter': dict(SHIPS['fighter'], turn_k=3, turn_duty=0xEE, turn_rate=128,
                    shield_max=200, hull_max=160, flares=EFLARES['fighter'],
                    w=[W(WK_BEAM, 5, 9, 8, 22, area=EBEAM_AREA), EMISSILE]),
    'gunship': dict(SHIPS['gunship'], turn_k=4, turn_duty=0xB6, turn_rate=107,
                    shield_max=260, hull_max=260, flares=EFLARES['gunship'],
                    w=[W(WK_BOLT, 19, 21, 20, 40, 32, 150, 5, area=BOLT_FUSE), EMISSILE]),
    'raider': dict(SHIPS['raider'], turn_k=3, turn_duty=0xB6, turn_rate=107,
                   shield_max=150, hull_max=130, flares=EFLARES['raider'],
                   w=[W(WK_BEAM, 5, 9, 8, 20, area=EBEAM_AREA),
                      W(WK_BOLT, 16, 32, 26, 36, 38, 120, 5, area=BOLT_FUSE)]),
}
# THE NEW HULLS (RR_SIMVER 26, REGULUS-SPEC 19.9): rows 3-5 are enemy-only
# classes flown on their own hulls (prop ids, rrmodel.PROP_IDS 35-37, drawn
# from R3D's guest slot: an interceptor is alone in open space, 11.6.1).
# Their tier-0 numbers sit beside the three they replace in ENEMY_UP; the
# tier rule (enemy_tier) scales them like every other row. FIRST NUMBERS.
# Their mounts are rows of the ONE weapon table, tuned: rrship.ENEMY_FITS
# rows 3-10 are the source (the guest's fs_eship blobs are built from them,
# emit) and these records the host's copies of them, held equal by rrship's
# selfcheck as the first three rows' are - each the tuning of a row above
# with a field or three moved (RR_SIMVER 26 on A0's table, RR_SIMVER 25).
_EF, _EG, _ER = (ENEMY_SHIPS[n]['w'] for n in ('fighter', 'gunship', 'raider'))
EWEAPON = {
    'beam': dict(_EF[0], dmg=6),                                # FLINT: cutter's
    'pbeam': dict(_ER[0], dmg=4, cool=7, energy=6),             # FLINT: picket's
    'bolt': dict(_ER[1], dmg=14, cool=30, energy=22),           # SAKER: picket's
    'hbolt': dict(_EG[0], dmg=22, cool=20),                     # SAKER: frigate's
    'msl': EMISSILE,                                            # LURCHER, rack 2
    'msl3': dict(EMISSILE, ammo=3),                             # LURCHER, rack 3
    'tbeam': dict(_ER[0], dmg=2, cool=14, energy=9),            # FLINT: a trader's
    # (RR_SIMVER 42, REGULUS-SPEC 19.9.3) the rows 6-21 add these
    'fbeam': _EF[0],                                            # FLINT: the fighter's
    'gbolt': _EG[0],                                            # SAKER: the gunship's
    'rbolt': _ER[1],                                            # SAKER: the raider's
    'bolt18': dict(_EG[0], dmg=18),                             # SAKER: talon's
    'bolt20': dict(_EG[0], dmg=20),                             # SAKER: bigbox's
    'dbeam': dict(_ER[0], dmg=8, cool=14, energy=9),            # FLINT: the drill
}
ENEMY_SHIPS.update({
    # pirate CUTTER: the fighter's successor - quicker, harder, armoured
    'cutter': dict(ENEMY_SHIPS['fighter'], speed_max=3400, rev_max=850, accel=56,
                   shield_max=180, hull_max=170, armour=16, plant=6,
                   hit_radius=20, model=35, profile=0, flares=3,
                   w=[EWEAPON['beam'], EWEAPON['msl']]),
    # lane guard PICKET: an automated interceptor - the quickest turn of any
    # (every cycle), a thick shield on a light hull, no missiles
    'picket': dict(ENEMY_SHIPS['raider'], speed_max=3800, rev_max=900, accel=64,
                   turn_duty=0xFF, turn_rate=171, shield_max=240, hull_max=110,
                   armour=24, hit_radius=16, model=36, profile=0, flares=1,
                   w=[EWEAPON['pbeam'], EWEAPON['bolt']]),
    # lane guard FRIGATE: the gunship's successor - slower, the heaviest
    # hull and armour flying, a heavier bolt, three missiles
    'frigate': dict(ENEMY_SHIPS['gunship'], speed_max=1800, rev_max=500, accel=20,
                    turn_duty=0x92, turn_rate=64, shield_max=340, hull_max=340,
                    armour=40, plant=8, hit_radius=32, model=37, profile=1, flares=4,
                    w=[EWEAPON['hbolt'], EWEAPON['msl3']]),
})


def _row(base, model, speed, accel, duty, shield, hull, armour, hit, flares, profile, w):
    """A row of the enemy table (RR_SIMVER 42, REGULUS-SPEC 19.9.3) over a
    base row's turn and plant: EVERY NUMBER INVENTED, for the owner's play
    test. The turn rate is the duty's (SHL's bar only), the reverse a
    quarter of the speed."""
    return dict(ENEMY_SHIPS[base], speed_max=speed, rev_max=speed >> 2, accel=accel,
                turn_duty=duty, turn_rate=bin(duty).count('1') * 64 // 3,
                shield_max=shield, hull_max=hull, armour=armour, hit_radius=hit,
                model=model, profile=profile, flares=flares, w=w)


def _civil(model, speed, accel, duty, shield, hull, armour, hit, flares, gun=None):
    """A CIVIL row: traffic, never an interceptor (19.9.3): the raider's AI
    profile (it flees below a quarter of its hull, RR_SIMVER 58), a trader's
    beam and a light bolt."""
    return _row('raider', model, speed, accel, duty, shield, hull, armour, hit, flares, 2,
                [gun or EWEAPON['tbeam'], EWEAPON['bolt']])


E = EWEAPON
ENEMY_SHIPS.update({
    # rows 6-10 (RR_SIMVER 42): the flyable classes' own hulls FLY AS ENEMIES
    # (they were civil rows nothing spawned); KITE, CORSAIR and MASTIFF are
    # rows 2, 0 and 1
    'wren': _row('raider', 30, 2900, 44, 0xEE, 150, 140, 16, 20, 2, 0, [E['fbeam'], E['msl']]),
    'pilgrim': _row('gunship', 31, 2500, 30, 0xB6, 220, 220, 40, 26, 3, 1,
                    [E['gbolt'], E['msl']]),
    'atlas': _row('gunship', 32, 1800, 18, 0x92, 260, 340, 72, 32, 4, 1, [E['hbolt'], E['msl3']]),
    'lantern': _row('raider', 33, 3700, 60, 0xEE, 120, 100, 12, 18, 4, 2, [E['fbeam'], E['bolt']]),
    'magpie': _row('raider', 34, 3000, 40, 0xB6, 170, 180, 32, 24, 3, 2, [E['pbeam'], E['msl']]),
    # rows 11-15: the faction hulls (11.6.2), REGULUS-FACTION-SHIPS 3's numbers
    'bigbox': _row('gunship', 38, 1500, 16, 0x92, 380, 420, 48, 30, 4, 1,
                   [E['bolt20'], E['msl3']]),
    'prowler': _row('raider', 39, 3700, 64, 0xFF, 200, 140, 16, 18, 2, 0, [E['beam'], E['bolt']]),
    'warden': _row('gunship', 40, 1900, 22, 0x92, 400, 360, 40, 30, 4, 1,
                   [E['hbolt'], E['msl3']]),
    'jalopy': _row('raider', 41, 3500, 60, 0xEE, 170, 200, 16, 22, 4, 2, [E['rbolt'], E['msl']]),
    'talon': _row('raider', 42, 3300, 52, 0xEE, 220, 200, 24, 24, 2, 0, [E['bolt18'], E['msl']]),
    # rows 16-21: CIVIL - traffic for the encounters phase (19.9.4), which a
    # spawn record CAN name and nothing spawns today
    'dropvan': _civil(43, 2600, 32, 0xB6, 120, 140, 8, 22, 1),
    'mattock': _civil(44, 2200, 28, 0xB6, 160, 300, 48, 22, 1, E['dbeam']),
    'skip': _civil(45, 1800, 18, 0x92, 140, 280, 32, 26, 0),
    'jerrycan': _civil(46, 2000, 20, 0x92, 160, 220, 16, 24, 2),
    'liner': _civil(47, 2400, 24, 0x92, 300, 260, 8, 26, 3),
    'bulker': _civil(48, 1400, 14, 0x92, 220, 400, 24, 30, 2),
})
SHIP_NAMES = ['fighter', 'gunship', 'raider', 'cutter', 'picket', 'frigate',
              'wren', 'pilgrim', 'atlas', 'lantern', 'magpie',
              'bigbox', 'prowler', 'warden', 'jalopy', 'talon',
              'dropvan', 'mattock', 'skip', 'jerrycan', 'liner', 'bulker']
HOST_SHIPS = SHIP_NAMES[:3]     # SHIPS' three host presets (a player's)
ENEMY_N = 16            # rows 0..15 are enemies (SETUP's ENEMY row); 16 up CIVIL
CIVIL_FIRST = ENEMY_N   # (19.9.4: the civil flag is the row, >= this)

# THE CLASS OF AN INTERCEPTOR (RR_SIMVER 42; ENEMY_UP's promotion until 41):
# the spawn record's ship byte IS the class - NAV's ladder picked it
# (rrnav.pick_enemy, REGULUS-SPEC 19.9.4) - and its bit 7, SPAWN_LIV, says it
# flies in its FACTION's livery (11.6.3): the faction byte's low bits, to
# 15. The livery rides in the block (elivery, RRSOL_LIV's bits), set at the
# spawn and kept past it, so the killed hull keeps its paint.
SPAWN_LIV = 0x80
# (RR_SIMVER 77, RR_ABI 191, REGULUS-SPEC 26.18) and its bit 6, SPAWN_END: an
# END MISSION's fight - the END TIER (TIER_END, not the faction byte's
# tier) and the row's OWN profile (not the profile byte's). rrenc's END steps
# author it in the record's ship byte, which NAV copies as it is
SPAWN_END = 0x40
SPAWN_CMASK = 0x3F      # the class: the ship byte's low six bits
END_RULE = True         # (the red arm's switch: the bit read as nothing)

PROFILES = [
    # fighter: makes passes, breaks short, rarely circles, never flees
    dict(attack_r=40, break_r=50, hold_r=36, recall_r=70, attack_t=36,
         break_t=10, circle_t=16, evade_t=7, evade_ch=80, circle_ch=50,
         flee_shift=0, fire_tol=2, cruise_shift=2, hit_mem=36, jump_t=0, extend_t=16, msl_ch=24),
    # gunship: stands off and circles, bolts at a lead
    dict(attack_r=48, break_r=60, hold_r=30, recall_r=64, attack_t=40,
         break_t=8, circle_t=40, evade_t=5, evade_ch=24, circle_ch=210,
         flee_shift=0, fire_tol=2, cruise_shift=1, hit_mem=36, jump_t=0, extend_t=16, msl_ch=40),
    # raider: jinks a lot, flees below a QUARTER of its hull (RR_SIMVER 58,
    # the owner's: at half it was never killed; a finer line than a power
    # of two is REGULUS-SPEC 26's knob)
    dict(attack_r=36, break_r=50, hold_r=40, recall_r=70, attack_t=28,
         break_t=12, circle_t=12, evade_t=9, evade_ch=150, circle_ch=30,
         flee_shift=2, fire_tol=2, cruise_shift=2, hit_mem=48, jump_t=96, extend_t=16, msl_ch=16),
]


# THE AI TIER TABLE (RR_SIMVER 61, REGULUS-SPEC 26.2, wave A1): one record
# per danger TIER (the spawn's, `etier`), read beside the PROFILE - the
# profile is the SHAPE of a ship's flying (passes, standoff, jinks), the tier
# record its RESOLVE and its craft. Emitted as FLT's fs_ait, 8 bytes a tier,
# in AIT_FIELDS' order. HOST TABLE: the owner's knobs (26.6).
#   resolve    the PRESSURE (26.3) it takes before a hit may send it to EVADE
#              or the flee line may fire; 0 every hit counts (today)
#   commit_t   decisions a chosen state is HELD before a hit may change it
#   turnback   /256: in BREAK or EVADE, hit within hit_mem and under its
#              resolve, the chance a decision TURNS IT BACK to ATTACK
#   park_t     decisions the player must be PARKED before it answers; 0 never
#   park_mode  the answer: PM_NONE, PM_BORESIGHT, PM_STRAFE, PM_STANDOFF (26.4)
#   aim_sh     its fire cone's shift when smaller than the profile's fire_tol
#   lead       0 a bolt leads on the player's speed; 1 also on its TURN
#   msl_add    added to the profile's msl_ch: missiles more often
AIT_FIELDS = ('resolve', 'commit_t', 'turnback', 'park_t', 'park_mode', 'aim_sh', 'lead',
              'msl_add')
PM_NONE, PM_BORESIGHT, PM_STRAFE, PM_STANDOFF = 0, 1, 2, 3
AIT = [   # resolve commit turnback park_t mode aim_sh lead msl_add
    (24, 4, 0, 0, PM_NONE, 2, 0, 0),
    (32, 6, 0, 0, PM_NONE, 2, 0, 0),             # (RR_SIMVER 65: turnback 0
    (40, 8, 0, 36, PM_BORESIGHT, 2, 0, 0),       #  at tiers 1-2, was 16/32)
    (56, 10, 64, 30, PM_BORESIGHT, 2, 0, 8),
    (72, 12, 96, 24, PM_STRAFE, 2, 1, 8),
    (96, 14, 128, 18, PM_STRAFE, 1, 1, 16),
    (128, 16, 176, 12, PM_STRAFE, 1, 1, 24),
    (160, 18, 224, 12, PM_STANDOFF, 1, 1, 32),
    (160, 18, 224, 12, PM_STANDOFF, 1, 1, 32),  # S (26.18): the END fights'
]
AIT_TODAY = (0, 0, 0, 0, PM_NONE, 255, 0, 0)    # RR_SIMVER 60's AI, as a row
AIT_RULE = True         # (the red arm's switch: every tier flies AIT_TODAY)
AIT_OFF = ()            # (red arms: tiers whose row reads as AIT_TODAY)
PRESS_SH = 0            # a hit adds (points taken) >> this to epress
PRESS_DECAY = 1         # ...and a decision whose cyc & PRESS_MASK is 0
PRESS_MASK = 3          #    takes this off it (a leak of ~3 points a second)
PARK_SH = 3             # PARKED: |pspeed| < speed_max >> this (an eighth)
PARK_RULE = True        # (red arms: no park answer, every tier)
TURN_RULE = True        # (...no turn and fight)
LEAD_RULE = True        # (...no lateral lead)
assert len(AIT) == TIER_ROWS and all(len(r) == len(AIT_FIELDS) for r in AIT)
assert all(0 <= v < 256 for r in AIT for v in r)


class _Ait(object):
    __slots__ = AIT_FIELDS

    def __init__(self, row):
        for k, v in zip(AIT_FIELDS, row):
            setattr(self, k, v)


def ait_row(st):
    """The enemy's AIT record: its spawn tier's (etier), or AIT_TODAY with
    the rule off (AIT_RULE) or its tier among the red arm's AIT_OFF."""
    C(mem=2, alu=3)
    t = st.etier
    return _Ait(AIT[t] if AIT_RULE and t not in AIT_OFF else AIT_TODAY)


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


def player_fit(player):
    """A FITTED player (RR_SIMVER 27, the arms waves' recordings): a class
    name, then a dot and a WEAPONS row's label for each mount in order -
    `x` the class's stock - so 'corsair.lsh' is a CORSAIR with a LONGSHANKS
    on its GUN mount and 'atlas.x.rok' an ATLAS with a ROOK on its ALT, each
    a weapon with no upgrades and its own rack (rrship.mount_fit). -> (the
    class's name, the six part ids) or None for a bare name."""
    if not isinstance(player, str) or '.' not in player:
        return None
    import rrship
    name, *mounts = player.split('.')
    assert 1 <= len(mounts) <= 4, player
    mounts = mounts[:2]                 # (3 and 4: the utilities, player_utils)
    parts = [0] * rrship.PART_SLOTS
    k = rrship.CLASS_NAMES.index(name.upper())
    for n, lab in enumerate(mounts):
        if lab != 'x':
            wid = [i for i, r in enumerate(rrship.WEAPONS) if r and r['label'] == lab.upper()][0]
            assert rrship.mount_ok(k, n, wid), (player, n)
            parts[n] = wid
    return name, tuple(parts)


def player_class(player):
    """A PLAYER of the guest (RR_SIMVER 23): one of rrship's six CLASSES, by
    index or name (any case; a FITTED name, player_fit, its class) -> its
    index, the scenario's RRSN_PLAYER byte and FLT's fs_pship row. None for
    one of SHIPS' three host presets."""
    if isinstance(player, str) and player in SHIPS:
        return None
    if isinstance(player, dict):        # (A0, REGULUS-SPEC 26.5) a SHIP RECORD
        return player['cls']
    f = player_fit(player)
    if f:
        player = f[0]
    import rrship
    k = player if isinstance(player, int) else rrship.CLASS_NAMES.index(player.upper())
    assert 0 <= k < rrship.CLASS_N, player
    return k


def player_stat(player):
    """The player's preset: a CLASS (player_class: rrship.derive, unloaded,
    stock parts - what Quick Skirmish flies; a FITTED name its parts; LAYOUT
    22 only) or, by name, one of SHIPS' three HOST presets (today's ships:
    layout_selfcheck flies them in both layouts, and the shipped recordings
    named after them)."""
    k = player_class(player)
    if k is None:
        return SHIPS[player]
    assert LAYOUT == 22, 'a CLASS needs layout 22 (plant, armour, drive)'
    import rrship
    if isinstance(player, dict):        # (A0, REGULUS-SPEC 26.5) a SHIP RECORD:
        parts, upg, utils = rrship.ship_clean(player)   # its class, fit,
        d = rrship.derive_fields(k, parts, 0, upg, utils)   # upgrades, utilities
        if player.get('jink'):          # (18.26.5.1) and the perk JINK, as
            d['profile'] = d.get('profile', 0) | PSP_JINK   # derive_ship sets it
        return d
    f = player_fit(player)
    u = player_utils(player)
    return rrship.derive_fields(k, f[1], utils=u) if f else rrship.derive_fields(k, utils=u)


def player_index(player):
    """A recording head's player byte: the class, or the host preset's."""
    k = player_class(player)
    return SHIP_NAMES.index(player) if k is None else k


def player_utils(player):
    """The UTILITY ids a player flies (RR_SIMVER 31): a FITTED name's third
    and fourth labels (rrship.UTILITIES' labels; `x` the class's stock), else
    the class's stock (its `util`: 0 an empty slot); none for a host preset."""
    k = player_class(player)
    if k is None:
        return [0, 0]
    import rrship
    if isinstance(player, dict):        # (A0) a ship record's, resolved
        return rrship.util_ids(k, rrship.ship_clean(player)[2])
    u = list(rrship.CLASSES[k]['util'])
    labs = player.split('.')[3:] if isinstance(player, str) else []
    for n, lab in enumerate(labs):
        if lab != 'x':
            uid = [i for i, r in enumerate(rrship.UTILITIES) if r and r['label'] == lab.upper()][0]
            assert rrship.util_ok(k, n, uid), (player, n)
            u[n] = uid
    return u


def putil_of(utils):
    """Two utility ids -> the block's `putil`: their TICK kinds, a nibble each."""
    import rrship
    t = [rrship.UTILITIES[u]['tick'] if 0 < u < rrship.U_N else 0 for u in utils]
    return t[0] | t[1] << 4


def turn_scale(ps, m):
    """(Host only, REGULUS-SPEC 26.17's overshoot probe) a stat block's
    turn rate times `m`, exactly: turn_rate / 256 half steps of 2^-(turn_k
    + 1) a tick, so a rate past 255 halves and takes turn_k one lower."""
    r, k = int(round(ps.turn_rate * m)), ps.turn_k
    while r > 255 and k > 0:
        r, k = (r + 1) >> 1, k - 1
    ps.turn_rate, ps.turn_k = min(255, max(1, r)), k


def _new_player(player, seed):
    """The block's start, whatever the encounter: the player's ship, the
    seed, W the identity, no enemy and no local object."""
    st = Rec(STATE)
    st.seed = seed & 0xFFFF
    set_stat(st.pstat, player_stat(player))
    ps = st.pstat
    if isinstance(player, dict) and player.get('tscale'):
        turn_scale(ps, player['tscale'])     # (host only: 26.17's probe)
    st.pspeed = ps.speed_max >> 1
    st.pshield, st.phull, st.penergy = ps.shield_max, ps.hull_max, ps.energy_max
    st.pammo = [ps.w[0].ammo, ps.w[1].ammo]   # rounds; flares
    st.pflare = ps.flares
    if LAYOUT == 22:
        st.putil = putil_of(player_utils(player))
    st.WX, st.WY, st.WZ = [16384, 0, 0], [0, 16384, 0], [0, 0, 16384]
    return st


# THE PILOTS (REGULUS-SPEC 12.8.1, 13.5.2; RR_SIMVER 24): who flies a ship -
# a portrait and a set of lines, looked up BY ID in the ART's pilot table. 0
# is NOBODY: no enemy, the TGT well dark. The run's generator picks an
# interceptor's pilot from its faction and its row's ship (rrnav.pilot_for,
# RR_SIMVER 40); a Skirmish flies PILOT_SKIRMISH. The ids are
# tools/rrfac.py's (REGULUS-SPEC 21.2: twelve enemy pilots, six the
# player's); an id past the table reads as its first entry (VID's lookup),
# never as nobody.
import rrfac as _RF      # noqa: E402
PILOT_NONE = 0
PILOT_KRAG = _RF.P_KRAG
PILOT_SKIRMISH = PILOT_KRAG
PILOT_NAMES = {i: _RF.PILOTS[i]['name'] for i in range(1, _RF.P_N + 1)}


def spawn_enemy(st, ship, profile, pos, tier=0, pilot=PILOT_SKIRMISH, livery=0):
    """THE SPAWN (RR_SIMVER 8): an enemy of preset `ship` flown by AI
    `profile` at `pos` (hu, ints, the player's frame), flying along -z at
    its cruise, every one of its fields set afresh; flags |= SF_ENEMY. The
    one way an enemy comes to be: a Skirmish's setup and an interception
    both reach it through the spawn record (take_spawn)."""
    d = ENEMY_SHIPS[SHIP_NAMES[ship]]
    if tier and LAYOUT == 22 and TIER_FITS:     # (RR_SIMVER 36, A5) THE FIT BY
        import rrship                           # TIER: a mount the row's
        d = dict(d)                             # ENEMY_TIERS replace, before
        d['w'] = rrship.enemy_trecs(ship, tier)     # the tier rule
        C(mem=30, alu=20)
    d = enemy_tier(d, tier)             # THE TIER RULE (RR_SIMVER 23, 19.9;
                                        # 62: a table, tier 0 a row too, in
                                        # either layout)
    C(mem=12, alu=16, mul=6)
    set_stat(st.estat, d)
    set_prof(st.prof, PROFILES[profile])
    es = st.estat
    st.eshield, st.ehull, st.eenergy = es.shield_max, es.hull_max, es.energy_max
    st.eammo = [es.w[0].ammo, es.w[1].ammo]
    st.eflare = es.flares
    st.ecool = [0, 0]
    st.edelay = st.elock = st.efcool = st.ai_timer = 0
    st.tpitch = st.tyaw = st.side = 0
    st.P = [pos[0] << 8, pos[1] << 8, pos[2] << 8]
    st.X, st.Y, st.Z = [-16384, 0, 0], [0, 16384, 0], [0, 0, -16384]
    st.espeed = st.ewant = es.speed_max - (es.speed_max >> 2)
    st.E = [mul14(st.espeed, st.Z[c]) for c in range(3)]
    st.T = [0, 0, 0]
    st.ai = AI_APPROACH
    st.hit_age = 255
    st.far_timer = 0
    st.range = rlen(pos[0], pos[1], pos[2])
    st.epilot = pilot & 0xFF            # (RR_SIMVER 24) who flies it
    if LAYOUT == 22:                    # (RR_SIMVER 42) its paint, RRSOL_LIV's
        st.elivery = (livery & 15) << 2  # bits (11.6.3): 0 as authored
    if LAYOUT == 22:                    # (RR_SIMVER 36, A5) cold mounts, its
        import rrship                   # utility by tier, the tier kept
        st.eheat = [0, 0]
        st.eutil = rrship.enemy_util(ship, tier) if EUTIL_RULE else 0
        st.eutim = 0
        st.etier = tier                 # (26.18: TIER_END too)
        if (EXT_RULE and st.etier >= EXT_TIER   # (RR_SIMVER 74, 26.16) THE
                and not (SLOW_RULE and slower(st)       # (26.19: not a
                         and st.estat.turn_k >= HEAVY_K)):  # slow HEAVY's)
            st.prof.extend_t <<= 1      # EXTENSION, twice as long from EXT_TIER
            C(alu=3, mem=2)
    st.epress = st.ecommit = st.ppark = 0   # (RR_SIMVER 61, 26.2)
    st.flags |= SF_ENEMY
    C(mem=63, alu=40, mul=3)


SPAWN_FMT = '<BBBBhhhB'          # (RR_SIMVER 24: 11 bytes, the pilot last)
SPAWN_N = struct.calcsize(SPAWN_FMT)


def spawn_record(st, ship, profile, pos, faction=0, tier=0, pilot=PILOT_SKIRMISH):
    """Write a pending spawn into the NAV block (what NAV does at an
    interception, and a Skirmish's setup with SETUP's choices). RR_SIMVER
    23: the node's danger TIER rides in the faction byte's top bits; 24: the
    PILOT is byte 10."""
    o = nvb()['SPAWN']
    assert 0 <= faction <= SPAWN_FMASK and 0 <= tier <= TIER_MAX
    assert 0 < pilot < 256
    st.nav[o:o + SPAWN_N] = struct.pack(SPAWN_FMT, 1, ship, profile,
                                        faction | tier << SPAWN_TSH, *pos, pilot)


def enemy_class(ship, fac):
    """(RR_SIMVER 42) a spawn record's ship and faction byte -> (the class,
    its livery 0..15): the ship byte's low seven bits, and with SPAWN_LIV
    the faction's low four bits (19.9.4)."""
    C(mem=1, alu=6)
    return ship & SPAWN_CMASK, (fac & SPAWN_FMASK & 15) if ship & SPAWN_LIV else 0


TIER_FITS = True        # (A5's red arms' switches: t_regulus_sim)
EUTIL_RULE = True
EHEAT_RULE = True
EARC_RULE = True
EPAIR_RULE = True


def take_spawn(st):
    """Step 0b: a pending spawn record (its first byte 1) -> spawn_enemy;
    the byte cleared. A ship or a profile of 3 or more is read as 0."""
    o = nvb()['SPAWN']
    C(mem=1, alu=2)
    if st.nav[o] != 1:
        return False
    _, ship, prof, fac, x, y, z, pilot = struct.unpack_from(SPAWN_FMT, st.nav, o)
    st.nav[o] = 0
    end = ship & SPAWN_END and LAYOUT == 22 and END_RULE    # (RR_SIMVER 77, 26.18)
    ship, liv = enemy_class(ship, fac)
    parley = prof & SPAWN_PARLEY and LAYOUT == 22   # (RR_SIMVER 38)
    civil = prof & SPAWN_CIVIL and LAYOUT == 22     # (RR_SIMVER 49)
    disp = (prof & (SPAWN_CIVIL | SPAWN_FIGHTS)) | (fac & 15)
    prof &= SPAWN_PMASK
    ship = ship if ship < len(SHIP_NAMES) else 0
    if end:                             # THE END TIER (26.18): the row's own
        prof = ENEMY_SHIPS[SHIP_NAMES[ship]]['profile']     # profile, tier S
        C(mem=2, alu=4)
    spawn_enemy(st, ship, prof if prof < len(PROFILES) else 0, (x, y, z),
                TIER_END if end else fac >> SPAWN_TSH, pilot, liv)
    if end:                             # ...and an END ship never FLEES: every
        st.prof.flee_shift = 0          # END fight is WON or lost (25.8)
        C(mem=1)
    st.edisp = disp
    st.flags &= ~(SF_CIVIL | SF_CLOSE) & 0xFF   # (RR_SIMVER 57: not yet close)
    C(mem=4, alu=6)
    if civil:                           # A CIVIL SHIP (REGULUS-SPEC 22.15):
        st.ai = AI_CIVIL                # it cruises and never fires first
        st.flags |= SF_CIVIL
        C(mem=2, alu=2)
    elif parley:                        # THE PARLEY (REGULUS-SPEC 20.8): it
        st.ai, st.ai_timer = AI_HOLD, PARLEY_T  # holds and hails first
        C(mem=2, alu=2)
    return True


def despawn(st):
    """The encounter is over (a SYSTEM flight, step 0): no enemy, and none
    of its slots - a player missile that chased it flies straight on."""
    st.flags &= ~(SF_ENEMY | SF_CIVIL | SF_CLOSE) & 0xFF   # (49: no civil ship; 57)
    st.epilot = PILOT_NONE              # (RR_SIMVER 24) nobody in the TGT well
    st.plock = st.elock = 0
    st.far_timer = st.range = 0
    for b in st.bolt:
        if b.flags & FK_ENEMY:
            b.life = 0
    C(mem=16, alu=20)


# THE FLIGHT KINDS (REGULUS-SPEC 12.8.1): a flight is set up as what it is,
# by the scenario (RRST_SCEN's flags) - FLT's fl_setup is these three:
#   EMPTY     no scenario asked (RRSNF_SET clear: the door's INIT) - the
#             player's ship and nothing else: no enemy, no local object, no
#             fight begun (new_empty)
#   SKIRMISH  SET without SYS: the enemy of RRSN_ENEMY spawned at the setup,
#             flown by PILOT_SKIRMISH (new_state) - a fight begun
#   SYSTEM    SET | SYS (a run's with RUN, CONTINUE's with CONT, a generated
#             system's with GEN): no enemy until an interception's spawn
#             record, the local object ahead (new_system)
# (and LOAD, a recording's start, is the block the recording holds). Only a
# SPAWN - a Skirmish's at its setup or restart, an interception's - begins a
# fight: the guest's RRST_FIGHTS counts spawns, RRST_SETUPS setups.
def new_empty(player='fighter', seed=1):
    """The EMPTY flight: nothing asked yet (FLT's INIT with no scenario)."""
    return _new_player(player, seed)


def enemy_byte(enemy):
    """A Skirmish's RRSN_ENEMY byte (and a recording head's): the row, and a
    livery ('row@3') in bits 5-7 (RR_SIMVER 42, 11.6.3). A tier is not in it."""
    name, _, liv = enemy.partition('@')
    liv = int(liv or 0)
    assert 0 <= liv < 8
    return SHIP_NAMES.index(name.split('.t')[0]) | liv << 5


def new_state(player='fighter', enemy='gunship', seed=1):
    """A Skirmish start: the enemy 2 km ahead, offset by one draw,
    flying toward the player - written as a spawn record and taken (the
    path an interception's enemy takes, RR_SIMVER 8)."""
    st = _new_player(player, seed)
    _skirm_spawn(st, enemy)
    return st


def _skirm_spawn(st, enemy):
    """A Skirmish's enemy (new_state; RR_SIMVER 60 new_system's too): draw
    0, the spawn record of SETUP's choices, taken at once."""
    d = draw(st)                              # draw 0: the lateral offset
    pos = ((d - 128) * 12, ((d & 15) - 8) * 40, 4000)
    tier = liv = 0
    if '@' in enemy:                          # (RR_SIMVER 42) 'fighter@3': in
        enemy, liv = enemy.split('@')         # livery 3 (11.6.3), as SETUP's
        liv = int(liv)                        # RRSN_ENEMY bits 5-7 (FLT)
    if '.t' in enemy:                         # (RR_SIMVER 36, A5) 'fighter.t3':
        enemy, tier = enemy.split('.t')       # the row at a danger tier
        tier = int(tier)
    en = SHIP_NAMES.index(enemy)
    spawn_record(st, en | (SPAWN_LIV if liv else 0), ENEMY_SHIPS[enemy]['profile'], pos,
                 liv, tier)
    take_spawn(st)


def new_system(player='fighter', seed=1, kind=K_STATION, model=MDL_STATION,
               dist=ARRIVE_HU, nav=None, enemy=None, ptier=0, pgun=0):
    """A SYSTEM flight's start (RR_SIMVER 8): no enemy, the local object of
    POI kind `kind` (0: none - open space) dead ahead at `dist` hu, flags
    SF_SYS. `nav`: the NAV block as NAV left it (FLT does not touch it
    here); zeros by default. `enemy` (RR_SIMVER 60, REGULUS-SPEC 18.26.5:
    SETUP's SKIRMISH, the scenario's RRSNF_SKIRM): flags SF_SYS | SF_SKIRM
    and that enemy spawned exactly as new_state spawns it (draw 0, 2 km
    ahead) - the NAV block's spawn record written over. `ptier` (REGULUS-
    SPEC 18.26.5.1: SETUP's PLAYER TIER, 1..3; 0 STOCK) flies the class as
    rrship.skirm_fit's record - what FLT's fl_shipin derives from the
    record SHL's sh_ptfit leaves in the skirmish's RUN block. `pgun`
    (18.26.5.1's GUN, 2026-12-16: SETUP's G, a weapon id of
    rrship.skirm_gunsel's; 0 the stock) the GUN mount's weapon - a record
    at any tier, STOCK's too."""
    if ptier or pgun:
        import rrship
        player = rrship.skirm_fit(player_class(player), ptier, pgun)
    st = _new_player(player, seed)
    st.flags = SF_SYS
    if nav is not None:
        st.nav[:] = nav
    if kind:
        st.lkind, st.lmodel = kind, model
        st.lbump = local_bump(kind, model)
        st.L = [0, 0, dist << 8]
        st.lrange = rlen(0, 0, dist)
    if enemy is not None:
        st.flags |= SF_SKIRM
        _skirm_spawn(st, enemy)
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
    """One player turn of the pair (i, j): the enemy (its position, X, Y, Z)
    when it is present, each live slot, the local object when there is
    one, and W (RR_SIMVER 8: in the block; FLT turned its cosmetic copy
    the same way since RR_SIMVER 4, outside the model's bill)."""
    i, j = PAIRS[(a, d)]
    if TURN_HOOK:
        TURN_HOOK(i, j, k)
    C(mem=1, alu=2)
    if st.flags & SF_ENEMY:
        rot_pos(st.P, i, j, k)
        rot_vec16(st.X, i, j, k)
        rot_vec16(st.Y, i, j, k)
        rot_vec16(st.Z, i, j, k)
    for b in st.bolt:
        C(mem=1, alu=2)
        if b.life:
            rot_bolt(b.pos, i, j, k)
            rot_vel(b.vel, i, j, k)
    C(mem=1, alu=2)
    if st.lkind:
        rot_pos(st.L, i, j, k)
    C(mem=1, alu=2)
    for th in st.thing:                 # the area things (RR_SIMVER 10):
        if not th.tkind:                # packed, so the first empty one
            break                       # ends the table
        rot_pos(th.T, i, j, k)
        C(mem=1, alu=4)
    rot_vec16(st.WX, i, j, k)
    rot_vec16(st.WY, i, j, k)
    rot_vec16(st.WZ, i, j, k)


TURN_LOG = None         # host-only: a list the ticks append (a, d, k) to

DMUL = 163              # FLT FL_DMUL: 10430 // 64, s = rate x DMUL >> (k + 3)
DLAG_SH = 6             # FLT FL_DLAGSH: a lag past the band, 1/64 of the excess back


class DustTurn(object):
    """COSMETIC (REGULUS-SPEC 12.5.1.1, FLT fl_sim's .dust): what a tick
    adds to the dust's turn accumulators (SC_dpitch, SC_dyaw, SC_droll;
    FRAME publishes them as RRSC_PITCH, RRSC_YAW, RRSC_ROLL). Not the
    simulation: nothing here is in the block or its CRC. Each HELD axis
    publishes the turn it is OWED, s = rate x DMUL >> (turn_k + 3) (rate x
    a half step's angle / 256, rate = turn_rate: what the axis is paid on
    the average), and `lag` (published - paid, per axis) keeps the
    long-run total equal to the paid turns: inside +-band (a whole step's
    angle, 10430 >> turn_k) s exactly, beyond it (edge - lag) >> DLAG_SH
    comes back, on both. tick() -> the three values added this tick."""

    def __init__(self):
        self.lag = [0, 0, 0]

    @staticmethod
    def rate(pstat, n):
        """-> (s, band) for n held axes"""
        r = pstat.turn_rate
        return (r * DMUL) >> (pstat.turn_k + 3), (10430 >> pstat.turn_k)

    def tick(self, pstat, inp, turns):
        """pstat: the player's STAT block (turn_rate, turn_k); inp: the
        tick's input; turns: the tick's paid turns, [(axis, d, k)] (what
        TURN_LOG gathers: every held axis on a tick that turns)."""
        ds = held_axes(inp)
        n = 3 - ds.count(0)
        out = [0, 0, 0]
        if not n:
            return out
        for a, d, k in turns:
            self.lag[a] = s16(self.lag[a] - d * (10430 >> k))
        s, w = self.rate(pstat, n)
        for a in range(3):
            if not ds[a]:
                continue
            v = ds[a] * s
            e = s16(self.lag[a] + v)
            if not -w <= e <= w:
                c = ((w if e >= 0 else -w) - e) >> DLAG_SH
                v += c
                e += c
            self.lag[a] = e
            out[a] = v
        return out


def held_axes(inp):
    """-> [d0, d1, d2]: each axis's direction, +1, -1 or 0 (neither bit or
    both). Pitch's first bit is +1 (nose up); yaw's and roll's first bit
    is the LEFT one, so -1."""
    out = []
    for a in range(3):
        d = ((inp >> (2 * a)) & 1) - ((inp >> (2 * a + 1)) & 1)
        out.append(-d if a else d)
    return out


def thrust_rule(st, inp):
    """Step 4: the player's thrust (RR_SIMVER 9). Up alone adds accel, to
    speed_max; down alone takes it off, to -rev_max; neither or both leave
    the speed alone. THE SPEED STOPS AT 0 ON THE WAY THROUGH: a tick whose
    step would take a moving ship to 0 or past it (up: old < 0 <= new;
    down: old > 0 >= new) leaves it at exactly 0 and sets thold to that
    key's input bit, and while thold's key stays down the hold does
    nothing - the ship stays stopped. thold is ANDed with the tick's thrust
    bits first, so letting the key go for one tick's word clears it, and so
    does pressing the other key alone (which then moves the ship its own
    way from 0); with both held nothing moves and the latch waits. No
    dwell: the first tick of a new press moves the ship. A ship stopped
    any other way (a bump, a start at 0) has no latch: a held key goes on
    from 0. One byte of state and nothing of the input's history, so a
    recording, the bot and NAV's substituted word (rrnav nav_tick: it never
    sets a thrust bit) replay it alike."""
    C(alu=9, mem=5)
    thr = inp & (IN_THR_UP | IN_THR_DN)
    st.thold &= thr
    if st.thold or not thr:
        return
    ps = st.pstat
    old = st.pspeed
    if thr == IN_THR_UP:
        new = min(ps.speed_max, old + ps.accel)
        stop = old < 0 <= new
    elif thr == IN_THR_DN:
        new = max(-ps.rev_max, old - ps.accel)
        stop = old > 0 >= new
    else:
        return
    if stop:
        new, st.thold = 0, thr
    st.pspeed = new


# PITCH FASTER THAN YAW (COMBAT BALANCE PASS 2, RR_SIMVER 74, REGULUS-SPEC
# 26.16; the owner, 2026-12-14: "gives the player the need to rotate, and
# the feeling that they can make a difference"): a turn the player's tacc
# pays is a half step on every held axis - and on PITCH a WHOLE step on the
# cycles whose cyc & PITCH_MASK is 0: x1.25 at mask 3 (one cycle in four:
# (3 x 1/2 + 1) / 4 = 5/8 of a step, a half step's 1.25), x1.5 at mask 1,
# x2 at mask 0. Yaw and roll as before. No state: the cycle count decides.
# (RR_SIMVER 75, the 2026-12-14 note: x1.5 turned a KITE "much too
# quickly", and a frame's turn could step over the whole enemy on screen)
PITCH_RULE = True
PITCH_MASK = 3
EPITCH_RULE = False     # (the ENEMY's pitch the same way: measured, 26.16)


def pitch_ratio():
    """-> the player's paid pitch over its paid yaw (a Fraction), one held
    axis a carrying tick on each of the cycle count's 256 values - 5/4 at
    PITCH_MASK 3 (RR_SIMVER 75), 3/2 at 1, 2 at 0."""
    from fractions import Fraction
    paid = [0, 0]
    for a, inp in ((0, IN_PITCH_UP), (1, IN_YAW_R)):
        st = new_state('fighter', 'gunship', 1)
        for c in range(256):
            st.cyc, st.tacc = c, 255
            got = turn_rule(st, inp)
            paid[a] += Fraction(1, 1 << got[2])
    return paid[0] / paid[1]


def turn_rule(st, inp):
    """Step 2: the player's turn (RR_SIMVER 54, the header's rule): each
    held axis owes turn_rate / 256 half steps a tick, one shared tacc; a
    tick it carries turns EVERY held axis a half step, pitch, yaw, roll in
    that order. Returns (axis, d, k) of the last turn made, or None."""
    ps = st.pstat
    ds = held_axes(inp)
    n = 3 - ds.count(0)
    C(alu=6, shi=1)
    if not n:
        st.tacc = 0
        C(mem=1, alu=1)
        return None
    owed = st.tacc + ps.turn_rate
    st.tacc = owed & 255
    C(mem=3, alu=4)
    if owed < 256:
        return None
    made = None
    for a in range(3):
        C(alu=7, shi=1, shb=2 * a)
        if not ds[a]:
            continue
        k = ps.turn_k + 1
        if not a and PITCH_RULE and not st.cyc & PITCH_MASK:
            k -= 1                      # (RR_SIMVER 74, 26.16) PITCH FASTER
            C(alu=4, mem=1)
        C(mem=2, alu=16, shi=3, shb=4 * a + 2)
        if TURN_LOG is not None:
            TURN_LOG.append((a, ds[a], k))
        player_turn(st, a, ds[a], k)
        made = (a, ds[a], k)
    return made


def armour_cut(rem, armour, pierce=0):
    """ARMOUR (RR_SIMVER 22, REGULUS-SPEC 19.2): the hull's share of a hit,
    after the shields, less (rem x armour) >> 8, at least 1. rem >= 1 here
    (a hit that reaches the hull); armour 0 is the identity. PIERCE
    (RR_SIMVER 23, 19.2.1): the hit ignores that much of the armour - the
    cut is on max(0, armour - pierce); pierce 0 is today's rule."""
    armour = max(0, armour - pierce)
    if armour:
        C(mul=1, alu=4)
        rem = max(1, rem - ((rem * armour) >> 8))
    return rem


def slot_pierce(stat, flags):
    """A SLOT's pierce (RR_SIMVER 25, 12.7.2): its MOUNT's (flags bit 6,
    FK_MOUNT1) - RR_SIMVER 23's stop-gap took the first mount of its kind.
    0 in layout 21."""
    if LAYOUT == 21:
        return 0
    return stat.w[(flags >> FK_MSH) & 1].pierce


def slot_split(stat, flags):
    """A SLOT's SPLIT (RR_SIMVER 27): its MOUNT's, as its pierce."""
    if LAYOUT == 21:
        return 0
    return stat.w[(flags >> FK_MSH) & 1].split


def _snib(v):
    """A split nibble, signed (-8..7)."""
    return v - 16 if v > 7 else v


def damage(st, who, dmg, pierce=0, split=0):
    """Shields, then hull. who 0 = player, 1 = enemy; `pierce` the hit's
    (19.2.1). Returns event bits.

    THE SPLIT (RR_SIMVER 27, REGULUS-SPEC 12.7.2): the hit's two signed
    nibbles, high vs SHIELDS, low vs HULL; with s = 8 + high and h = 8 + low
    the shields take ds = (dmg x s) >> 3 - all of it when they hold it
    (shield >= ds, and shield not 0) - else they go to 0 and the hull takes
    ((dmg x s - 8 x shield) x h) DIV (8 x s): the raw damage the shields
    did not stop, at the hull's scale (with shield 0, (dmg x h) >> 3). A
    hull share of 0 (PALL's x0) takes nothing; armour cuts a share of 1 or
    more as before. Split 0 is the rule as it was, byte for byte (no MUL)."""
    C(mem=6, alu=6)
    if who == 0:
        st.pdelay = st.pstat.shield_delay
        shield, armour = st.pshield, stat_armour(st.pstat)
    else:
        st.edelay = st.estat.shield_delay
        st.hit_age = 0
        shield, armour = st.eshield, stat_armour(st.estat)
    if split:
        C(mul=1, alu=6)
        s, h = 8 + _snib(split >> 4), 8 + _snib(split & 15)
        ds = (dmg * s) >> 3
        if shield and shield >= ds:
            shield -= ds
            hull = None
        else:
            C(mul=1, alu=4, shb=4)
            share = ((dmg * s - 8 * shield) * h) // (8 * s) if s else 0
            hull = armour_cut(share, armour, pierce) if share else 0
            shield = 0
    elif shield >= dmg:
        shield -= dmg
        hull = None
    else:
        hull = armour_cut(dmg - shield, armour, pierce)
        shield = 0
    if who == 0:
        st.pshield = shield
        if hull is None:
            return EV_P_SHIELD
        st.phull = max(0, st.phull - hull)
        return EV_P_HULL
    took = st.eshield - shield          # (RR_SIMVER 61, 26.3) PRESSURE:
    st.eshield = shield                 # the points it took, shield and
    if hull is not None:                # hull, added (saturating)
        hull = min(hull, st.ehull)
        took += hull
        st.ehull -= hull
    st.epress = min(255, st.epress + (took >> PRESS_SH))
    C(mem=3, alu=6)
    return EV_E_SHIELD if hull is None else EV_E_HULL


def beam_damage(w, r):
    """Falls by one point per 1024 hu, never below half."""
    C(alu=5, shi=1, shb=10)
    return max(w.dmg >> 1, w.dmg - (r >> 10))


# THE TICK'S SLOT MEMO (a cost rule, not a simulation rule: it changes no
# bit). Between a tick's first spawn (step 5) and its last (step 10)
# nothing FREES a slot - a spawn fills one, a decoy changes a flag; slots
# die in step 11 only - so a search that found none stays true until the
# tick ends: bit 0 no free slot, bit 1 no slot a missile or a flare may
# take either (no free one and no bolt). A held key that fails on four
# live slots then costs a test, not a search, from its second try on.
# tick() clears it; FLT keeps it in its scratch (SC_full), outside the
# block.
SLOTS_FULL = 0


def free_bolt(st):
    global SLOTS_FULL
    C(mem=1, alu=2)
    if SLOTS_FULL & 1:
        return -1
    for n, b in enumerate(st.bolt):
        C(mem=1, alu=2)
        if b.life == 0:
            return n
    SLOTS_FULL |= 1
    return -1


def spawn_bolt(st, owner, pos, vel, w):
    """`owner`: FK_ENEMY or 0, with FK_MOUNT1 for the alt mount's."""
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


def spawn_special(st, flags, pos, vel, life, dmg):
    """A missile or a flare (RR_SIMVER 7): the first free slot, else the
    BOLT slot with the least life (the first of equals) - a missile's or a
    flare's is never taken. -> the slot, or -1 (nothing launched)."""
    global SLOTS_FULL
    C(mem=1, alu=2)
    if SLOTS_FULL & 2:              # (the memo: none, this tick)
        return -1
    # ONE pass: the first free slot, else the bolt with the least life seen
    n, best = -1, 256
    for i, b in enumerate(st.bolt):
        C(mem=2, alu=4)
        if b.life == 0:
            n = i
            break
        if not b.flags & (FK_MSL | FK_FLARE) and b.life < best:
            n, best = i, b.life
    else:
        SLOTS_FULL |= 1
        if n < 0:
            SLOTS_FULL |= 2
            return -1
    b = st.bolt[n]
    b.pos = list(pos)
    b.vel = list(vel)
    b.life = life
    b.flags = flags
    b.dmg = dmg
    b.aux = 0
    C(mem=17, alu=4)
    # (RR_SIMVER 74, 26.16) a missile DECOYED onto this slot chased the
    # flare that held it, now gone: its pending aim (aux, phase 1's) was at
    # that flare, and turned at this slot's new tenant it overflowed a word
    # (rrsim --selfcheck's extremes, gunship v magpie s3: want -83,003) -
    # the turn waits for an aim at what the slot holds now
    for o in st.bolt:
        C(mem=1, alu=4)
        if o.flags & (FK_MSL | FK_DECOY | FK_FMASK) == FK_MSL | FK_DECOY | n << FK_FSHIFT:
            o.aux = 0
    return n


TRUE_RULE = True       # (a red arm's switch: t_regulus_sim)


def decoy(st, dropper, fslot):
    """A flare dropped by `dropper` (0 the player, 1 the enemy) in slot
    fslot: every live missile chasing the dropper - owned by the other
    side, not decoyed already - slot 0..3 in order, takes ONE DRAW, and
    draw < DECOY_CH (the player's flare; FETCH's term with that utility)
    or DECOY_E (the enemy's, RR_SIMVER 78) sets it chasing the flare.
    -> EV2_DECOY or 0."""
    ev2 = 0
    for b in st.bolt:
        C(mem=1, alu=4)
        if not b.flags & FK_MSL:
            continue
        C(mem=1, alu=6)
        if (b.life and not b.flags & FK_DECOY
                and (b.flags & FK_ENEMY) != dropper):
            # (RR_SIMVER 30) a TRUE missile (LODESTONE) takes no draw: no
            # flare decoys it. Its owner's alt is its record
            C(mem=2, alu=3)
            if TRUE_RULE and fxof((st.estat if dropper == 0 else st.pstat).w[1]) == WK_MFX_TRUE:
                continue
            if draw(st) < (DECOY_E if dropper else uterms()['decoy']
                           if uslot(st, UK_FETCH) >= 0
                           else DECOY_CH):                  # DRAW (FETCH: 255)
                b.flags |= FK_DECOY | (fslot << FK_FSHIFT)
                ev2 = EV2_DECOY
                C(mem=2, alu=2)
    return ev2


def aimq(speed, r):
    """(speed << 14) DIV max(1, r), as the 8086's DIV takes it: 0FFFFh
    where the quotient would not fit (speed SAR 2 >= r)."""
    r = max(1, r)
    return 0xFFFF if (speed >> 2) >= r else (speed << 14) // r


def in_arc(x, y, z, a):
    """An ARC's test (RR_SIMVER 28): a 0 the front hemisphere (z > 0), 255
    all round, else in_cone's with the shift a - 1."""
    C(alu=3)
    if a == 255:
        return True
    if a == 0:
        return z > 0
    return in_cone(x, y, z, a - 1)


def in_cone(x, y, z, sh):
    """The seeker's (and a fire) cone: z > 0, max(|x|, |y|) < z SAR sh."""
    C(alu=12, shb=sh, shi=1)
    return z > 0 and max(iabs(x), iabs(y)) < (z >> sh)


def player_seek(st, w, px, py, pz):
    """Step 9b, phase 2: the player's lock on the enemy for the alt
    missile, by 3, on the enemy as step 9 saw it (before a bump's push), as
    the beam is."""
    C(mem=4, alu=6)
    lt = w.area                     # (RR_SIMVER 25: the missile's own lock)
    if (wk(w) == WK_MSL and st.pammo[1] and st.range < w.range * 128
            and in_cone(px, py, pz, w.lead & 15)):
        if st.plock < lt:
            st.plock = min(lt, st.plock + 3)
            C(mem=2, alu=4)
            if st.plock == lt:
                return EV2_LOCK
        return 0
    st.plock = 0
    return 0


def enemy_seek(st):
    """Phase 0 (unless frozen): the enemy's lock on the player, by 3. A
    CIVIL ship's seeker never locks (RR_SIMVER 49, REGULUS-SPEC 22.15.2)."""
    w = st.estat.w[1]
    C(mem=4, alu=6)
    if st.flags & SF_CIVIL:
        st.elock = 0
        return 0
    lt = w.area                     # (RR_SIMVER 25: the missile's own lock)
    if (wk(w) == WK_MSL and st.eammo[1] and st.range < w.range * 128
            and in_cone(st.T[0], st.T[1], st.T[2], w.lead & 15)):
        if st.elock < lt:
            st.elock = min(lt, st.elock + 3)
            C(mem=2, alu=4)
            if st.elock == lt:
                return EV2_ELOCK
        return 0
    st.elock = 0
    return 0


def msl_target(st, b):
    """A missile's target, ints: the opponent, or its flare (None: the
    flare is gone, so it flies straight)."""
    C(mem=3, alu=6)
    if b.flags & FK_DECOY:
        f = st.bolt[(b.flags >> FK_FSHIFT) & 3]
        C(mem=3, alu=6)
        if not f.life or not f.flags & FK_FLARE:
            return None
        return f.pos[0] >> 8, f.pos[1] >> 8, f.pos[2] >> 8
    if b.flags & FK_ENEMY:
        return 0, 0, 0
    return st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8


def msl_d(st, b):
    """D = the target less the missile (ints, 16-bit differences), or None."""
    t = msl_target(st, b)
    if t is None:
        return None
    C(mem=6, alu=6)
    return (w16(t[0] - (b.pos[0] >> 8)), w16(t[1] - (b.pos[1] >> 8)),
            w16(t[2] - (b.pos[2] >> 8)))


def msl_speed(st, b):
    """A missile flies at its owner's alt mount's speed."""
    return (st.estat if b.flags & FK_ENEMY else st.pstat).w[1].speed


def msl_aim(st, b):
    """Phase 1, the slot cyc & 3 (the header's FLIGHT, its first half):
    aux = q = (speed << 14) DIV rlen(D)."""
    D = msl_d(st, b)
    if D is None:
        return
    b.aux = aimq(msl_speed(st, b), rlen(*D))
    C(mul=1, mem=3, alu=8, shi=2, shb=2)


def msl_turn(st, b):
    """Phase 2, the same slot (its second half): want = (D * aux) SAR 6, and
    vel moves toward it by at most a = (speed << 8) >> MSL_TURN an axis;
    aux = 0 (a turn needs this cycle's aim)."""
    q = b.aux
    C(mem=1, alu=2)
    if not q:
        return
    b.aux = 0
    D = msl_d(st, b)
    if D is None:
        return
    w = (st.estat if b.flags & FK_ENEMY else st.pstat).w[1]
    a = w.speed << 8
    turn = w.lead >> 4              # (RR_SIMVER 25: the missile's own turn)
    if q < MSL_QTERM:               # terminal: within speed x 16 hu, no limit
        a >>= turn
    C(mul=3, mem=4, alu=8, shi=2, shb=8 + turn)
    for c in range(3):
        want = s16((D[c] * q) >> 6)
        dv = max(-a, min(a, want - b.vel[c]))
        b.vel[c] = s16(b.vel[c] + dv)
        C(mem=3, alu=14, shi=4, shb=4)


def enemy_flare(st):
    """Phase 2 (unless frozen): a flare when a player missile chasing the
    enemy is within FLARE_R of it on every axis, it has one and efcool is
    0; the flare stays where it was dropped (velocity 0)."""
    C(mem=2, alu=4)
    if not st.eflare or st.efcool:
        return 0
    px, py, pz = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    for b in st.bolt:
        C(mem=1, alu=6)
        if (b.flags & FK_MSL and not b.flags & (FK_ENEMY | FK_DECOY)
                and b.life):
            C(mem=7, alu=20)
            if max(iabs(w16((b.pos[0] >> 8) - px)), iabs(w16((b.pos[1] >> 8) - py)),
                   iabs(w16((b.pos[2] >> 8) - pz))) < FLARE_R:
                n = spawn_special(st, FK_ENEMY | FK_FLARE, st.P, (0, 0, 0),
                                  FLARE_LIFE, 0)
                if n < 0:
                    return 0
                st.eflare -= 1
                st.efcool = FLARE_COOL
                return EV2_E_FLARE | decoy(st, 1, n)
    return 0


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


def enemy_try_fire(st, T, inp=0):
    """T: the player in the enemy's frame. Mounts 0 then 1; at most one
    fires. -> (events, events2). A mount with rounds (its preset `ammo`)
    needs one left. A MISSILE (the alt mount) needs the lock (elock =
    LOCK_T), then ONE DRAW < msl_ch; it flies at the player itself. A bolt
    or a BEAM fires when T is within the profile's cone: max(|Tx|, |Ty|) <
    Tz SAR fire_tol (RR_SIMVER 3: the cone and the steering are on the
    player itself, not on a lead point in the enemy's frame - that cost
    four multiplies every decision; the turret's own aim, below, still
    leads). The beam hits when its crosshair test passes, with its area
    (RR_SIMVER 7: it fired only on a hit before, so it never missed)."""
    es, pr = st.estat, st.prof
    r = st.range
    a = ait_row(st)                     # (RR_SIMVER 61, 26.2) the tier's
    tol = min(pr.fire_tol, a.aim_sh)    # cone, missile chance, lead
    mch = min(255, pr.msl_ch + a.msl_add)
    C(alu=6, mem=3)
    for n in range(2):
        w = es.w[n]
        C(mem=4, alu=8)
        if (wk(w) == WK_NONE or st.ecool[n] or st.eenergy < w.energy
                or r >= w.range * 128):
            continue
        C(mem=2, alu=3)
        if w.ammo and not st.eammo[n]:
            continue
        fx = fxof(w) if LAYOUT == 22 else 0
        if (wk(w) == WK_BEAM and fx == WK_FX_HEAT and EHEAT_RULE
                and st.eheat[n] >= HEAT_MAX):
            C(alu=2)                    # (RR_SIMVER 36) LOCKED until cold
            continue
        if wk(w) == WK_MSL:
            C(mem=1, alu=2)
            if st.elock < w.area or draw(st) >= mch:     # DRAW
                continue
            A = (s16(-(st.P[0] >> 8)), s16(-(st.P[1] >> 8)),
                 s16(-(st.P[2] >> 8)))
            q = aimq(w.speed, rlen(*A))
            vel = [s16((A[c] * q) >> 6) for c in range(3)]
            C(mul=4, mem=8, alu=30, shi=3, shb=18)
            if spawn_special(st, FK_ENEMY | FK_MSL | FK_MOUNT1, st.P, vel, w.life,
                             w.dmg) < 0:
                continue
            st.ecool[n] = max(w.cool, MSL_COOL)     # (RR_SIMVER 76)
            C(alu=2)
            st.eenergy -= w.energy
            st.eammo[n] -= 1
            st.elock = 0
            C(alu=3)                    # (RR_SIMVER 36) a PAIR: a second,
            if (fx == WK_MFX_PAIR and EPAIR_RULE and st.eammo[n]   # PAIR_DX
                    and spawn_special(st, FK_ENEMY | FK_MSL | FK_MOUNT1,  # to the
                                      [st.P[0] + (PAIR_DX << 8), st.P[1], st.P[2]],  # side
                                      vel, w.life, w.dmg) >= 0):
                st.eammo[n] -= 1
            return 0, EV2_E_MSL
        arc = wk(w) == WK_BEAM and fx == WK_FX_ARC and EARC_RULE
        if arc:                         # (RR_SIMVER 36) a turret's ARC in
            C(alu=3)                    # place of the profile's cone
            if not in_arc(T[0], T[1], T[2], w.lead):
                continue
        elif not in_cone(T[0], T[1], T[2], tol):
            continue
        # (no free slot: spawn_bolt would fail after the aim, which changes
        # nothing, so the aim is not worked out - FLT's order)
        if wk(w) == WK_BOLT and free_bolt(st) < 0:
            continue
        if wk(w) == WK_BOLT:
            # the mount is a turret: the bolt flies at the lead point, at
            # the mount's speed, whatever the enemy's own speed. The flight
            # time is range SAR lead and the player travels along its z, so
            # the lead point is (0, 0, lead) in the player's frame and the
            # aim is A = lead point - P; one DIV:
            # q = (speed << 14) DIV rlen(A); vel = (A * q) SAR 6
            lead = s16((st.pspeed * (r >> w.lead)) >> 8)   # hu
            C(mul=1, alu=6, shi=2, shb=w.lead + 8)
            lx = ly = 0
            C(alu=3, mem=1)
            if a.lead and LEAD_RULE and inp & 0x0F:
                # (RR_SIMVER 61, 26.2) THE LATERAL LEAD: the player held a
                # pitch or a yaw, so its path bends that way - by lead x
                # (its turn over the flight) / 2: q = min(256, turn_rate x
                # flight >> (turn_k + 2)), the lateral term (lead x q) >> 8
                ps = st.pstat
                q = min(256, (ps.turn_rate * (r >> w.lead)) >> (ps.turn_k + 2))
                lat = (lead * q) >> 8
                d = held_axes(inp)
                lx, ly = lat * d[1], lat * d[0]
                C(mul=2, alu=16, mem=4, shi=3, shb=ps.turn_k + 10)
            A = (s16(lx - (st.P[0] >> 8)), s16(ly - (st.P[1] >> 8)),
                 s16(lead - (st.P[2] >> 8)))
            q = aimq(w.speed, rlen(*A))
            vel = [s16((A[c] * q) >> 6) for c in range(3)]
            C(mul=4, mem=8, alu=30, shi=3, shb=18)
            if not spawn_bolt(st, FK_ENEMY | n << FK_MSH, st.P, vel, w):
                continue
            st.ecool[n] = w.cool
            st.eenergy -= w.energy
            if w.ammo:
                st.eammo[n] -= 1
            return EV_E_BOLT, 0
        st.ecool[n] = w.cool
        st.eenergy -= w.energy
        if w.ammo:
            st.eammo[n] -= 1
        if fx == WK_FX_HEAT and EHEAT_RULE:     # (RR_SIMVER 36) `lead` a shot
            h = st.eheat[n] + w.lead
            st.eheat[n] = 255 if h >= HEAT_MAX else h
            C(alu=4, mem=2)
        C(mem=4, alu=4)
        if ((arc or beam_hits(rlen(T[0], T[1], 0), T[2], r, st.pstat.hit_radius,
                              w.area)) and not evaded(st, inp)):
            return (EV_E_BEAM | EV_E_BEAM_HIT
                    | damage(st, 0, tier_hit(st, beam_damage(w, r)), getattr(w, 'pierce', 0),
                             getattr(w, 'split', 0))), 0
        return EV_E_BEAM, 0
    return 0, 0


def evade_ch(st, inp):
    """(RR_SIMVER 67, REGULUS-SPEC 26.13) THE MISS: the chance /256 that an
    enemy beam whose crosshair test passed misses all the same - its
    tier's base `miss` (a worse gunner early) plus the player's EVASION >>
    `ev_sh`, at most `ev_max`. The evasion is what moves the player across
    the gunner's line of sight: |pspeed| x the bearing's sine in quarters,
    a quarter at the least (k 1..4, below: the enemy's offset from the
    player's own axis, l = max + min / 2 of |Px|, |Py| against |Pz|: no
    division - so a ship flying straight at the gun still counts a quarter
    of its speed), and while a pitch or a yaw is held its JINK, (|pspeed| x
    turn_rate) >> (turn_k + EV_JK). A parked ship has neither. No
    range term: the gunner's error and the target's size both shrink with
    range alike."""
    m, sh, mx = tier_skill(st.etier)[1:]
    C(mem=3, alu=3)
    if EVADE_RULE:
        v = iabs(st.pspeed)
        x, y, z = iabs(st.P[0] >> 8), iabs(st.P[1] >> 8), iabs(st.P[2] >> 8)
        l = max(x, y) + (min(x, y) >> 1)
        k = 1 if l < z >> 1 else 2 if l < z else 3 if l >> 1 < z else 4
        e = (v * k) >> 2
        C(mem=4, alu=20, shi=4, shb=6, mul=1)
        if inp & (IN_PITCH_UP | IN_PITCH_DN | IN_YAW_L | IN_YAW_R):
            e += (v * st.pstat.turn_rate) >> (st.pstat.turn_k + EV_JK)
            C(mem=2, alu=4, mul=1, shi=1, shb=st.pstat.turn_k + EV_JK)
        e >>= sh
        if st.pstat.profile & PSP_JINK:     # (RR_SIMVER 72, 15.10.3) JINK: x4
            e <<= JINK_SH                   # (RR_SIMVER 73, 26.15: was x2)
            C(mem=1, alu=1, shi=JINK_SH, shb=JINK_SH)
        m += e
        C(alu=2, shi=1, shb=sh)
    return min(m, mx)


def evaded(st, inp):
    """A beam that would hit: ONE DRAW under evade_ch, when it is not 0."""
    m = evade_ch(st, inp)
    C(alu=2)
    return bool(m) and draw(st) < m                     # DRAW


FIRING = (AI_APPROACH, AI_ATTACK, AI_CIRCLE)    # the states whose mounts fire


def take_view(st):
    """Phase 1, after the enemy's yaw: T = the player in the enemy's own
    frame (hu/4), kept in the block for phase 2's decision and phase 0's
    fire."""
    D = (s16(-(st.P[0] >> 8)), s16(-(st.P[1] >> 8)), s16(-(st.P[2] >> 8)))
    st.T = list(locals_of(st, D[0], D[1], D[2]))
    C(mem=9, alu=6)


def flee_held(st, r):
    """(RR_SIMVER 58, REGULUS-SPEC 17.8.4) THE RUNNER IS HELD: an enemy
    FLEEING A FIGHT - below its profile's flee line (ehull < hull_max >>
    flee_shift, the rule that sent it), and not a provoked civil that does
    not fight back (its flight is a departure, LEAVE_T) - cannot complete
    its jump with the player inside ESCAPE_HU, the player's own rule: its
    countdown pauses there (not reset). A peaceful leave (TALK_LEAVE, a
    civil's) is not hurt below the line, so it is not held. (RR_SIMVER 86,
    17.8.4.1) A PROVOKED civil is held, fighting back or not, whatever its
    hull."""
    pr, es = st.prof, st.estat
    C(alu=8, mem=5)
    if not (FLEE_HOLD and r < ESCAPE_HU):
        return False
    # (RR_SIMVER 86, 17.8.4.1, the owner 2026-12-20: "they should not be able
    # to just poof away; that breaks the 'you can't jump within 2.5km of
    # another ship' rule") a PROVOKED CIVIL - spawned civil (edisp's
    # SPAWN_CIVIL), civil no longer (SF_CIVIL clear) - is held whatever its
    # hull, fighting back or not: the rep-for-loot trade (22.15) is the
    # player's to make. A civil told to LEAVE stays civil, and is not held
    if st.edisp & SPAWN_CIVIL and not st.flags & SF_CIVIL:
        return True
    return bool(pr.flee_shift and st.ehull < (es.hull_max >> pr.flee_shift))


# THE EXTENSION TWICE AS LONG (COMBAT BALANCE PASS 2, RR_SIMVER 74, 26.16;
# the owner, 2026-12-14: "enemies extend twice as long before turning back
# to attack"): from tier EXT_TIER the spawn doubles its profile's extend_t
# in the block (16 -> 32 decisions, 1.3 -> 2.6 s flown straight out). Not
# below it: measured at tier 3, a stock WREN won 75% -> 59% doubled - the
# enemy's shield is back up before the WREN's gun has worn it down - while
# at tiers 5-6 it won more (the player on target, the enemy off it)
EXT_RULE = True
EXT_TIER = 4
# ...and THE EXTENSION IS HELD: no TURN AND FIGHT while a BREAK flies its
# straight extension (ai_timer <= extend_t) - the turn-back draws in the
# break's turn and in EVADE only. Measured: with the turn-back live in the
# extension, doubling extend_t moved nothing - 85% of the breaks the player
# was shooting at ended in the extension by the draw (tier 5, a stock WREN)
EXT_HELD = True
# THE TAIL RULE (REGULUS-SPEC 26.18, RR_SIMVER 77, 2026-12-14; the owner:
# "the 'now I need to turn and shoot them' doesn't seem to be working"). A
# ship that cannot OUTRUN the player - its top speed not over 9/8 of the
# player's, the jammer's test (slower) - with the player BEHIND it (lz < 0)
# is TAILED (FLT's SC_jam bit 2), and a tailed ship:
#   1 APPROACH: does not answer with "tailed, close: extend" - it keeps
#     turning at the player (a fast ship still extends);
#   2 ATTACK: keeps its run - attack_t counts down only while it is not
#     tailed, so a heavy still turning in is not sent off by the clock;
# and for every ship, 3 ATTACK's head-on break wants the noses OPPOSED: the
# player ahead of the enemy (lz > 0) as well as the enemy ahead of the
# player (pzi > 0, which was as true with the player on its tail);
#   4 BREAK: a tailed ship GAINING on the player (the player's speed under
#     its own top speed) holds its extension at its last decision until the
#     range passes break_r x 32 - BREAK's own other end - so it opens the
#     range before it turns back; never forever: a player as fast as it
#     stops the hold, and the range ends it.
# Measured (26.18): with RR_SIMVER 75's rules a heavy flew BREAK 50-95% of
# a fight and fired 0.6-1.6 times a minute at a tailing stock WREN from tier
# 4; under the rule it comes back round on the bounded extension and fires
# 3-6 times a minute at tiers 5-7.
TAIL_RULE = True        # (the red arm's switch: RR_SIMVER 75's rules)
# THE SLOW SHIP FIGHTS (REGULUS-SPEC 26.19, RR_SIMVER 80, 2026-12-14; the
# owner: "gunships/large enemy ships are still not seeming to even try to
# turn around ... Right now its 'fly directly away from me forever'. Maybe
# that means fast ships keep that 'run time extended' and slow ships
# don't?"). Measured (26.19): the PERSON on a heavy's tail at ~300 hu, the
# heavy looped BREAK -> CIRCLE -> BREAK (CIRCLE breaks inside break_r x 8,
# and the head-on break fired the moment its nose came round), 57-78% of a
# fight in BREAK. A ship that cannot outrun the player (slower):
#   1 is not held in its extension (26.18's rule 3 gone: it was the slow
#     ship's alone, and it was the 'run made longer');
# and a SLOW HEAVY - one of those whose turn_k is HEAVY_K or more (the
# gunship profile's six hulls; a nimble ship turning at the player that
# close was a wall: measured, SPEED5 at MID lost 59% of its fights; and a
# nimble one without the doubled extension made parking beat engaging at
# MID, the CORSAIR's fighter 35 s against 60):
#   2 is not given the doubled extension (EXT_RULE's x2);
#   3 ATTACK: no head-on break - only inside break_r x 4 or on the clock,
#     so its nose stays on a player that sits in front of it;
#   4 CIRCLE: inside break_r x 8 but not x 4 it ATTACKs (turns at the
#     player) where another ship BREAKs.
# A fast ship flies as before.
HEAVY_K = 4             # (26.19: an enemy's turn_k from this, a HEAVY)
SLOW_RULE = True        # (the red arm's switch: RR_SIMVER 78's rules)


def slower(st):
    """The enemy cannot outrun the player: speed_max x 8 <= the player's
    x 9 (the jammer's TURNS test; FLT's SC_jam bit 2)"""
    C(alu=4, mem=2, mul=1)
    return st.estat.speed_max * 8 <= st.pstat.speed_max * 9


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
    ai = ai0 = st.ai
    ev = 0
    # (RR_SIMVER 61, REGULUS-SPEC 26.2-26.4) THE TIER'S RECORD and the
    # decision's three counters: the commitment counts down, the pressure
    # LEAKS (PRESS_DECAY a decision whose cyc & PRESS_MASK is 0), and the
    # player's PARKED count runs while |pspeed| < speed_max >> PARK_SH
    a = ait_row(st)
    if st.ecommit:
        st.ecommit -= 1
    if not st.cyc & PRESS_MASK:
        st.epress = max(0, st.epress - PRESS_DECAY)
    if iabs(st.pspeed) < st.pstat.speed_max >> PARK_SH:
        st.ppark = min(255, st.ppark + 1)
    else:
        st.ppark = 0
    firm = st.epress >= a.resolve   # PRESSED past its resolve: it may give way
    park = a.park_mode if (PARK_RULE and a.park_t and st.ppark >= a.park_t) else PM_NONE
    C(mem=10, alu=22, shb=3)
    # (RR_SIMVER 31) THE JAMMER: inside PORTCULLIS's reach a runner cannot
    # spool; one not more than 9/8 of your top speed TURNS and fights (no
    # flee while held), a faster one runs for the edge, its countdown paused
    jam = jammer_on(st) and r < uterms()['reach']
    slow_e = slower(st)             # (RR_SIMVER 77, 26.18: always taken)
    turns = jam and slow_e
    tail = TAIL_RULE and slow_e and lz < 0      # (26.18) TAILED
    heavy = slow_e and es.turn_k >= HEAVY_K     # (26.19) a SLOW HEAVY
    C(alu=6, mem=2)
    # (RR_SIMVER 49, REGULUS-SPEC 22.15.2) THE PROVOCATION: a civil ship the
    # player has DAMAGED (any hit through damage(): hit_age reset) is civil
    # no longer - it fights back (SPAWN_FIGHTS) or flees, LEAVE_T
    C(alu=2, mem=1)
    if st.flags & SF_CIVIL and st.hit_age < pr.hit_mem:
        st.flags = (st.flags & ~SF_CIVIL | SF_PROV) & 0xFF
        if st.edisp & SPAWN_FIGHTS:
            ai = AI_APPROACH
        else:
            ai, st.ai_timer = AI_FLEE, LEAVE_T
        C(alu=6, mem=4)
    if (ai != AI_FLEE and pr.flee_shift and not turns
            and st.ehull < (es.hull_max >> pr.flee_shift) and firm):
        ai = AI_FLEE                    # (61: and only PRESSED, 26.3)
        st.ai_timer = pr.jump_t
    if ai == AI_FLEE and turns:
        ai = AI_APPROACH
    C(alu=13, mem=4)
    # (RR_SIMVER 61, 26.3) TURN AND FIGHT: breaking or evading, hit within
    # hit_mem, under its resolve and its commitment run out, ONE DRAW under
    # its tier's turnback turns it back to ATTACK - this decision
    C(alu=4, mem=2)
    if (ai in (AI_BREAK, AI_EVADE) and a.turnback and TURN_RULE
            and st.hit_age < pr.hit_mem and not firm and not st.ecommit
            and not (EXT_HELD and ai == AI_BREAK and st.ai_timer <= pr.extend_t)):
        C(alu=6, mem=3)
        if draw(st) < a.turnback:                         # DRAW
            ai, st.ai_timer = AI_ATTACK, pr.attack_t
    # (RR_SIMVER 61, 26.4) THE PARKED PLAYER answered: STRAFE flies a
    # CIRCLE in place of APPROACH and ATTACK; BORESIGHT and STANDOFF an
    # ATTACK in place of a CIRCLE (their APPROACH closes as ever and turns to
    # ATTACK by its own rule). FLEE, HOLD, CIVIL, BREAK and EVADE as ever
    C(alu=4)
    if park and ai in (AI_APPROACH, AI_ATTACK, AI_CIRCLE):
        if park == PM_STRAFE:
            if ai != AI_CIRCLE:
                st.side = 1 if lx >= 0 else -1
            ai = AI_CIRCLE
        elif ai == AI_CIRCLE:
            ai, st.ai_timer = AI_ATTACK, pr.attack_t
        C(alu=6, mem=2)
    # off the nose by more than 45 degrees: slow down to turn tighter
    wide = lz <= iabs(lx) + iabs(ly)
    slow = es.speed_max >> 2
    C(alu=6)
    if park == PM_STANDOFF and ai == AI_ATTACK:
        # STANDOFF (26.4): at it, holding at attack_r x 64 - a still target
        # is the easiest lock and the easiest lead (msl_add, `lead`)
        steer(st, lx, ly, lz)
        h = pr.attack_r * 64
        st.ewant = 0 if r <= h else slow
        C(alu=8, mem=3, shi=1, shb=6)
        if r < pr.break_r * 4:
            ai = AI_BREAK
            d = draw(st)                                  # DRAW
            st.tyaw = 1 if d & 1 else -1
            st.tpitch = 1 if d & 2 else -1
            st.ai_timer = pr.break_t + pr.extend_t
    elif park == PM_STRAFE and ai == AI_CIRCLE:
        # STRAFE (26.4): a CIRCLE at hold_r whose steer is the player itself
        # while the player is inside its fire cone, the offset outside it
        cruise = es.speed_max - (es.speed_max >> pr.cruise_shift)
        if r > pr.hold_r * 64:
            steer(st, lx, ly, lz)
            st.ewant = es.speed_max
        else:
            if in_cone(lx, ly, lz, min(pr.fire_tol, a.aim_sh)):
                steer(st, lx, ly, lz)
            else:
                steer(st, s16(lx - st.side * (iabs(lz) >> 1)), ly, lz)
            st.ewant = cruise
        C(alu=14, mem=4, shi=1, shb=6)
        if r < pr.break_r * 4:
            ai = AI_BREAK
            d = draw(st)                                  # DRAW
            st.tyaw = 1 if d & 1 else -1
            st.tpitch = 1 if d & 2 else -1
            st.ai_timer = pr.break_t + pr.extend_t
    elif park == PM_BORESIGHT and ai == AI_ATTACK:
        # BORESIGHT (26.4): ATTACK at a quarter of top speed straight down
        # the nose, BREAK only inside break_r x 4: nose to nose all the way in
        steer(st, lx, ly, lz)
        st.ewant = slow
        C(alu=6, mem=2)
        if r < pr.break_r * 4:
            ai = AI_BREAK
            d = draw(st)                                  # DRAW
            st.tyaw = 1 if d & 1 else -1
            st.tpitch = 1 if d & 2 else -1
            st.ai_timer = pr.break_t + pr.extend_t
        elif nosed and st.hit_age < pr.hit_mem and firm and not st.ecommit:
            if draw(st) < pr.evade_ch:                    # DRAW
                ai, st.ai_timer = AI_EVADE, pr.evade_t
    elif ai == AI_APPROACH:
        steer(st, lx, ly, lz)
        st.ewant = slow if wide else es.speed_max
        C(alu=8)
        if r < pr.attack_r * 64 and lz > 0:
            ai, st.ai_timer = AI_ATTACK, pr.attack_t
        elif lz < 0 and r < pr.break_r * 16 and not tail:
            # tailed, close: extend straight out, then come back round - a
            # ship that can outrun the player (26.18: a slower one turns)
            ai, st.ai_timer = AI_BREAK, pr.extend_t
            st.tyaw = st.tpitch = 0
    elif ai == AI_ATTACK:
        steer(st, lx, ly, lz)
        st.ewant = (slow if wide else
                    es.speed_max - (es.speed_max >> pr.cruise_shift))
        if not tail:                    # (26.18: a tailed ship keeps its run)
            st.ai_timer -= 1
        # break after a head-on pass (the enemy ahead of the player and,
        # 26.18, the player ahead of it: the noses opposed), when about to
        # collide from any side, or when the attack runs too long
        if ((r < pr.break_r * 8 and pzi > 0 and (lz > 0 or not TAIL_RULE)
             and not (SLOW_RULE and heavy))
                or r < pr.break_r * 4 or st.ai_timer == 0):
            ai = AI_BREAK
            d = draw(st)                                  # DRAW
            st.tyaw = 1 if d & 1 else -1
            st.tpitch = 1 if d & 2 else -1
            st.ai_timer = pr.break_t + pr.extend_t
        elif nosed and st.hit_age < pr.hit_mem and firm and not st.ecommit:
            if draw(st) < pr.evade_ch:                    # DRAW (61: only
                ai, st.ai_timer = AI_EVADE, pr.evade_t    # PRESSED, committed out)
    elif ai == AI_BREAK:
        # turn away (the held directions) while ai_timer > extend_t, then
        # fly straight out; over when the timer runs out or the range
        # passes four times break_r: a pass, not a loop
        st.ewant = es.speed_max
        C(alu=10, mem=2)
        if not (tail and st.ai_timer == 1 and st.pspeed < es.speed_max and not SLOW_RULE):
            st.ai_timer -= 1            # (26.18: tailed and gaining, held)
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
        if SLOW_RULE and heavy and pr.break_r * 4 <= r < pr.break_r * 8:     # (26.19)
            ai, st.ai_timer = AI_ATTACK, pr.attack_t
        elif r < pr.break_r * 8:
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
    elif ai == AI_HOLD:                 # (RR_SIMVER 38) THE PARLEY: at you,
        steer(st, lx, ly, lz)           # slowing to a stop inside HOLD_HU,
        st.ewant = 0 if r < HOLD_HU else es.speed_max   # nothing fired;
        st.ai_timer -= 1                # its patience out, or hit: it engages
        C(alu=10, mem=3)
        if st.ai_timer == 0 or st.hit_age < pr.hit_mem:
            ai = AI_APPROACH
    elif ai == AI_CIVIL:                # (RR_SIMVER 49) A CIVIL SHIP: on its
        st.ewant = slow                 # heading, a quarter of its top speed
        C(alu=2, mem=1)                 # - no steer, nothing fired
    else:  # AI_FLEE: run while the drive charges, then jump out
        steer(st, -lx, -ly, -lz)
        st.ewant = es.speed_max
        C(alu=6, mem=2)
        if jam or flee_held(st, r):
            pass                        # (RR_SIMVER 31: paused, not reset;
                                        # 58: held inside ESCAPE_HU too)
        elif st.ai_timer:
            st.ai_timer -= 1
        else:
            st.result = RES_E_ESCAPED
            ev |= EV_E_JUMP
    if ai not in (AI_FLEE, AI_APPROACH, AI_HOLD, AI_CIVIL) and r > pr.recall_r * 64:
        ai = AI_APPROACH
    C(alu=6)
    if ai != ai0:                       # (RR_SIMVER 61, 26.3) a change of
        st.ecommit = a.commit_t         # state is COMMITTED to
        C(alu=2, mem=2)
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


RO_STAGES = 11           # reortho's stages (RR_SIMVER 7: five of six multiplies)


def reortho(st, stage, w=False):
    """Stage cyc & 15, 0..10, on phase-2 ticks: one stage every 3 ticks, no
    stage over three multiplies (RR_SIMVER 7: five stages of six before,
    nine before RR_SIMVER 3). A dot product or a norm is carried to the
    next stage in rtmp - X, Y and Z have turned since, which a correction
    does not mind. RR_SIMVER 8: w names the set - the enemy's X, Y, Z, or
    W (WX, WY, WZ) - the two in turn, sixteen cycles each, so each whole
    set every 96 ticks (48 before) and rtmp shared."""
    X, Y, Z = (st.WX, st.WY, st.WZ) if w else (st.X, st.Y, st.Z)
    if stage in (0, 2):                 # e = a.b >> 14
        a, b = (X, Y) if stage == 0 else (Y, X)
        st.rtmp = s16((a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) >> 14)
        C(mul=3, mem=7, alu=8, shi=2, shb=2)
    elif stage in (1, 3):               # a less half its component along b
        a, b = (X, Y) if stage == 1 else (Y, X)
        e = st.rtmp
        for c in range(3):
            a[c] = s16(a[c] - ((e * b[c]) >> 15))
        C(mul=3, mem=7, alu=6, shi=3, shb=3)
    elif stage in (4, 6):               # f = (49152 - |v|^2 >> 14) >> 1
        v = X if stage == 4 else Y
        n2 = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) >> 14
        st.rtmp = s16((49152 - n2) >> 1)
        C(mul=3, mem=4, alu=10, shi=2, shb=3)
    elif stage in (5, 7):               # v = v * f >> 14
        v = X if stage == 5 else Y
        for c in range(3):
            v[c] = mul14(v[c], st.rtmp)
        C(mul=3, mem=7, alu=6, shi=6, shb=6)
    elif stage in (8, 9, 10):           # Z = X x Y, a component a stage
        c = stage - 8
        i, j = (c + 1) % 3, (c + 2) % 3
        Z[c] = s16((X[i] * Y[j] - X[j] * Y[i]) >> 14)
        C(mul=2, mem=5, alu=6, shi=2, shb=2)


def tick(st, inp):
    """One 36.41 Hz tick. Mutates st; returns the event word."""
    C(mem=2, alu=3)
    if st.result:
        # 0 a finished fight is frozen; a SYSTEM flight's encounter that
        # ended any way but the player's death DISSOLVES (RR_SIMVER 8).
        # The things still age (RR_SIMVER 10: an explosion plays on)
        things_tick(st, -1)
        if st.flags & (SF_SYS | SF_SKIRM) == SF_SYS and st.result != RES_LOST:
            despawn(st)
            st.result = RES_NONE
        st.tick = (st.tick + 1) & 0xFFFF
        return 0
    take_spawn(st)                      # 0b a pending spawn (RR_SIMVER 8)
    global SLOTS_FULL
    SLOTS_FULL = 0                      # (the slot memo: a cost rule;
                                        # FLT clears it with SC_dbit)
    inp &= IN_MASK
    burn = courser(st, inp)             # 3 (RR_SIMVER 31) COURSER: B held
    t = st.tick
    ph = st.ph
    duty_bit = 1 << (st.cyc & 7)
    ps, es = st.pstat, st.estat
    ev = ev2 = 0
    enemy = st.flags & SF_ENEMY

    # 2 player turning: one turn at most, to a held axis (RR_SIMVER 6)
    turn_rule(st, inp)

    # 4 thrust
    if not burn:
        thrust_rule(st, inp)

    # 5 phase 2: the enemy decides; 6 phases 0, 1: it turns, own frame;
    # then phase 1 takes its view of the player and phase 0 fires
    C(alu=8, mem=3)
    if not enemy:
        pass                            # (no enemy: 5, 6 and 7 are its)
    elif ph == 2:
        if not st.flags & 1:
            ev |= decide(st)
            ev2 |= enemy_seek(st) | enemy_flare(st)
    else:
        if es.turn_duty & duty_bit:
            if ph == 0 and st.tpitch:
                k = es.turn_k           # (26.16, measured, NOT built: the
                if EPITCH_RULE and not st.cyc & PITCH_MASK:     # enemy's
                    k -= 1              # pitch faster too - EPITCH_RULE off)
                if st.tpitch > 0:
                    rot_pair(st.Y, st.Z, k)
                else:
                    rot_pair(st.Z, st.Y, k)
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
                e1, e2 = enemy_try_fire(st, st.T, inp)
                ev |= e1
                ev2 |= e2

    # 7 enemy speed
    C(alu=6, mem=3)
    if not enemy:
        pass
    elif st.espeed < st.ewant:
        st.espeed = min(st.ewant, st.espeed + es.accel)
    elif st.espeed > st.ewant:
        st.espeed = max(st.ewant, st.espeed - es.accel)

    # 8 motion: the enemy, then the local object (it is still: the
    # player's speed alone moves it)
    if enemy:
        for c in range(3):
            st.P[c] = s24(st.P[c] + st.E[c], 'P')
        st.P[2] = s24(st.P[2] - st.pspeed, 'P')
        C(mem=14, alu=8)    # (RR_SIMVER 7: three multiplies were billed
                            # here since E moved to phase 0 - FLT has none)
    C(mem=1, alu=2)
    if st.lkind:
        st.L[2] = s24(st.L[2] - st.pspeed, 'L')
        C(mem=4, alu=2)

    # 9 range and the envelope (the enemy's), then the local object's
    pxi, pyi, pzi = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    r = 0
    if enemy:
        r, e = enemy_envelope(st, pxi, pyi, pzi)
        ev |= e
    C(mem=1, alu=2)
    if st.lkind:
        e, e2 = local_envelope(st)
        ev |= e
        ev2 |= e2
    things_tick(st, ph)                 # 9c the area things (RR_SIMVER 10)

    # 9b phase 2: the player's seeker, the lock for the alt missile
    C(alu=2, mem=1)
    if ph == 2 and enemy:
        ev2 |= player_seek(st, ps.w[1], pxi, pyi, pzi)

    # 10 player weapons: the primary, the alt, a flare
    ev, ev2 = player_fire(st, inp, ev, ev2, enemy, r, pxi, pyi, pzi, burn)
    # 10b (RR_SIMVER 31) THISTLE: the flak, phase 0, with an enemy
    if enemy and ph == 0 and st.putil:
        ev, ev2 = thistle(st, ev, ev2)

    # 11a, 11: the slots
    ev, ev2 = slots(st, t, ph, ev, ev2, enemy)
    return tick_end(st, t, ph, ev, ev2, enemy)


def enemy_envelope(st, pxi, pyi, pzi):
    """Step 9, the enemy's half: the range, the bump, the fence. -> (range,
    event bits)."""
    ps, es = st.pstat, st.estat
    ev = 0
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
            if uslot(st, UK_TUSK) >= 0:     # (RR_SIMVER 31) a RAM: the ram
                ut = uterms()               # to the enemy; you, the bite
                if st.pshield:              # while your shields hold, else
                    st.pshield = max(0, st.pshield - BUMP_DMG)  # half of it
                else:                       # on the hull
                    ev |= damage(st, 0, ut['ram'] >> 1)
                ev |= damage(st, 1, ut['ram'])
            else:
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
    return r, ev


def local_envelope(st):
    """Step 9, the local object's half (RR_SIMVER 8): its range; gone at
    the fence; a bump under lbump - or, an LB_RING lbump (RR_SIMVER 13),
    under its radius where ring_bump says so. -> (event bits, ev2 bits)."""
    ev = ev2 = 0
    lx, ly, lz = st.L[0] >> 8, st.L[1] >> 8, st.L[2] >> 8
    lr = rlen(lx, ly, lz)
    C(mem=5, alu=4)
    if lr >= FENCE:
        st.lkind = 0
        st.lrange = 0
        return 0, 0
    st.lrange = lr
    C(alu=4, mem=2)
    if lr < st.lbump & ~LB_RING & 0xFFFF:
        if st.lbump & LB_RING:
            hit, ev2 = ring_bump(st, lx, ly, lz)
            if not hit:
                return ev, ev2
        if lr < 8:
            st.L[2] = s24(st.L[2] + (64 << 8))
        else:
            for c in range(3):
                st.L[c] = s24(st.L[c] + ((st.L[c] >> 8) >> 2 << 8))
        st.pspeed = 0
        if st.bump_cool == 0:
            ev |= EV_BUMP
            st.pshield = max(0, st.pshield - BUMP_DMG)
            st.bump_cool = BUMP_COOL
        C(mem=14, alu=16)
    return ev, ev2


def local_rows(st):
    """The local object's model axes in the player's frame (RR_SIMVER 19):
    W itself with no facing; else x' = (c WX + s WY) >> 14 and y' = (c WY -
    s WX) >> 14 a component (floor), z' = WZ - the model turned about the
    world's z by its facing (lfc, lfs)."""
    W = (st.WX, st.WY, st.WZ)
    c, s = st.lfc, st.lfs
    if c == 0 and s == 0:
        return W
    C(mul=12, mem=12, alu=16)
    return ([(c * W[0][k] + s * W[1][k]) >> 14 for k in range(3)],
            [(c * W[1][k] - s * W[0][k]) >> 14 for k in range(3)], W[2])


def ring_bump(st, lx, ly, lz):
    """A RING's test (RR_SIMVER 13): the player's place in the ring's own
    frame, d[n] = (W[n] . L ints) >> 14 (floor; W[n] the model's n axis in
    the player's frame, as FRAME draws it, so -d is where the player is) -
    x the way through, y and z the frame's plane. Inside the depth RING_D:
    in the aperture (both of |y|, |z| under RING_IN) no bump and EV2_GATE;
    on the frame (the larger under RING_OUT) a bump; beyond it none.
    Outside the depth, none. -> (bump, ev2 bits). Nine IMULs, run only
    inside the ring's sphere."""
    W = local_rows(st)          # (RR_SIMVER 19: the ring's facing)
    d = [(W[n][0] * lx + W[n][1] * ly + W[n][2] * lz) >> 14 for n in range(3)]
    C(mul=9, mem=12, alu=20)
    if abs(d[0]) >= RING_D:
        return False, 0
    b = max(abs(d[1]), abs(d[2]))
    if b < RING_IN:
        return False, EV2_GATE
    return b < RING_OUT, 0


def thing_drop(st, n):
    """Thing n is gone: the ones after it move down a place (the table is
    PACKED) and the last is cleared."""
    for i in range(n, TH_N - 1):
        unpack_into(st.thing[i], THING, _thing_bytes(st.thing[i + 1]))
    st.thing[TH_N - 1] = Rec(THING)
    C(mem=2 * _size(THING) // 2 + 4, alu=6)


def _thing_bytes(th):
    buf = bytearray()
    _pack_into(buf, th, THING)
    return bytes(buf)


def things_tick(st, ph):
    """Step 9c (RR_SIMVER 10, REGULUS-SPEC 12.10): the AREA THINGS. Thing 0
    empty: nothing (the table is packed). A tick in a JUMP (the NAV block's
    mode, byte 0, NM_JUMP: NAV ticks first and set it at the departure)
    clears them all - a thing does not cross a jump. Else each live thing
    ages (tage + 1, to 255); one that is no POD, with neither TF_SALV nor
    TF_ANIM, aged EXPL_T or more, is DROPPED (RR_SIMVER 46: an exhausted
    field or a TK_WORK the tick after its animation's end, whatever the
    phase - since RR_SIMVER 47 no field is born empty); and unless ph is -1 (step 0: a finished fight,
    frozen or dissolving - it ages and nothing moves) it moves with the
    player's speed (T.z -= pspeed: it is still in the world, as L), and on
    phase 0 it is measured: trange = rlen(T ints); at or past FENCE it is
    GONE (dropped); TF_IN = trange < trad << 4 (the player inside it).
    Nothing collides with a field."""
    C(mem=1, alu=2)
    if not st.thing[0].tkind:
        return
    C(mem=1, alu=2)
    if st.nav[0] in (NM_JUMP, NM_LANE):
        for n in range(TH_N):
            st.thing[n] = Rec(THING)
        C(mem=TH_N, alu=2)
        return
    n = 0
    while n < TH_N and st.thing[n].tkind:
        th = st.thing[n]
        th.tage = min(255, th.tage + 1)
        C(mem=3, alu=6)
        if not th.tflags & (TF_ANIM | TF_SALV) and th.tkind != TK_POD and \
                th.tage >= EXPL_T and EMPTY_RULE:
            # (RR_SIMVER 46) NOTHING TO TAKE, NOTHING SHOWN: a field with no
            # salvage (its roll, or its last load's animation over) or a
            # TK_WORK at its end is dropped - even in a finished fight
            thing_drop(st, n)
            C(mem=3, alu=6)
            continue
        if th.tflags & TF_ANIM and ph >= 0 and not st.tick & 7:
            # (RR_SIMVER 39) a salvage's animation, a step every 8th tick
            th.tflags = (th.tflags - 0x20) & 0xFF
            C(mem=2, alu=4)
        if ph >= 0:
            th.T[2] = s24(th.T[2] - st.pspeed, 'T')
            C(mem=4, alu=4)
            if ph == 0:
                r = rlen(th.T[0] >> 8, th.T[1] >> 8, th.T[2] >> 8)
                C(mem=5, alu=8)
                if r >= FENCE:
                    thing_drop(st, n)
                    continue
                th.trange = r
                th.tflags = (th.tflags & ~TF_IN & 0xFF) | (TF_IN if r < th.trad << 4 else 0)
                C(mem=3, alu=8)
        n += 1


def salv_loads(th):
    """A debris field's LOADS (RR_SIMVER 39, REGULUS-SPEC 12.10.9): one, one
    more for a field of radius 10 or more (a gunship's or a raider's), one
    more when its tseed's bit 14 is set - 1 to 3, so its count fits TF_LOADS.
    No draw: the field's own bytes."""
    return 1 + (th.trad >= 10) + ((th.tseed >> 14) & 1)


def salvage(st, n):
    """EVT_SALVAGE (RR_SIMVER 39): thing n, a FIELD with TF_SALV, gives a LOAD
    - its loads taken + 1, its animation SALV_ANIM steps; the last load
    clears TF_SALV (the field is consumed when its animation ends,
    things_tick). Anything else: nothing."""
    th = st.thing[n]
    C(mem=3, alu=4)
    if th.tkind != TK_FIELD or not th.tflags & TF_SALV or not SALV_RULE:
        return
    k = ((th.tflags & TF_LOADS) >> 3) + 1
    th.tflags = (th.tflags & ~(TF_LOADS | TF_ANIM) & 0xFF) | (k << 3) | (SALV_ANIM << 5)
    if k >= salv_loads(th):
        th.tflags &= ~TF_SALV & 0xFF
    C(mem=4, alu=10)


def thing_new(st):
    """The thing a new one goes in (field_born's and pod_born's rule): the
    first empty, else over the OLDEST (the greatest tage, the first of
    equals) -> its index."""
    n = 0
    while n < TH_N and st.thing[n].tkind:
        n += 1
    if n == TH_N:
        n = 0
        for i in range(1, TH_N):
            if st.thing[i].tage > st.thing[n].tage:
                n = i
    return n


def work(st, b):
    """EVT_SALVAGE with SALV_LOCAL (RR_SIMVER 40, REGULUS-SPEC 12.10.10): the
    LOCAL OBJECT was WORKED - a wreck salvaged or a belt mined, by SCR outside
    the tick. A TK_WORK thing (thing_new's place, every byte 0 but: tflags
    SALV_ANIM << 5, tseed the block's seed) is the salvage's animation:
    things_tick steps it and drops it at its end (no TF_SALV), FRAME draws it
    as a field's (fx_salv). With WORK_POD a cargo POD too: pod_born(LOOT_KILL,
    the same seed) - behind the ship as an eject's, holding what a tier-0
    kill's pod holds (rrship.kill_cargo of that seed). No draw."""
    if not SALV_RULE:
        return
    n = thing_new(st)
    th = Rec(THING)
    th.tkind = TK_WORK
    th.tflags = SALV_ANIM << 5
    th.tseed = st.seed
    st.thing[n] = th
    C(mem=14, alu=8)
    if b & WORK_SKIM:                   # (27.12) the sub tank, to its capacity -
        o = nvb()                       # never the jump tank
        st.nav[o['SFUEL']] = min(st.nav[o['SCAP']], st.nav[o['SFUEL']] + (b & 0x3F))
    elif b & WORK_POD:
        pod_born(st, LOOT_KILL, st.seed)


def field_born(st):
    """Step 14, the kill (RR_SIMVER 10): the dead enemy leaves a debris
    FIELD where it died - into the first empty thing, else over the OLDEST
    (the greatest tage, the first of equals): T = P (all 24 bits), tsrc its
    model, trad by it, tage 0, trange = range, tloot 0FFh, tmodel 0FFh -
    and its LOOT is rolled, ONE DRAW A DECISION: EVERY field has salvage
    (TF_SALV; RR_SIMVER 47, the owner's Q181: a kill never leaves nothing),
    and draw < SALV_CH[model] gives it its WHOLE salvage (salv_loads), else
    ONE load - its loads taken (TF_LOADS) preset to salv_loads - 1, from the
    field's final trad and tseed; then draw < CARGO_CH[model] sets TF_CARGO.
    tseed is the seed after those draws (no draw of its own). -> EV2_FIELD."""
    n = 0
    while n < TH_N and st.thing[n].tkind:
        n += 1
    if n == TH_N:
        n = 0
        for i in range(1, TH_N):
            if st.thing[i].tage > st.thing[n].tage:
                n = i
    th = st.thing[n]
    md = st.estat.profile               # (RR_SIMVER 26: by the PROFILE
    md = md if md < len(FIELD_RAD) else 0   # byte - the model was, 0..2)
    th.tkind = TK_FIELD
    whole = draw(st) < SALV_CH[md]
    th.tflags = (TF_SALV if whole or ONE_RULE else 0) | \
        (TF_CARGO if draw(st) < CARGO_CH[md] else 0)
    th.tsrc = st.estat.model
    th.tage = 0
    th.tseed = st.seed
    th.T = list(st.P)
    th.trad = FIELD_RAD[md]
    th.tloot = 0xFF
    th.trange = st.range
    th.tmodel = 0xFF
    C(mem=24, alu=24)
    if not whole and ONE_RULE:          # (RR_SIMVER 47) ONE load: the field's
        th.tflags |= (salv_loads(th) - 1) << 3  # last, its others "taken"
        C(mem=3, alu=8)
    if th.tflags & TF_CARGO:
        kill_pod(st, th)
    return EV2_FIELD


# THE UTILITIES' TICK (RR_SIMVER 31, A3u, REGULUS-SPEC 12.7.12). `putil`
# holds each slot's TICK KIND (rrship.UT_*: the same numbers); the terms are
# rrship.UTILITIES' (and THISTLE's WEAPONS row), read once: ONE table
UK_MANTLE, UK_PORTCULLIS, UK_COURSER, UK_FETCH, UK_THISTLE, UK_TUSK, UK_GOVERNOR, \
    UK_REPRIEVE = range(1, 9)
UT_ON = 0x80            # a toggle's `utim` bit: ON
REPRIEVE_RULE = True    # (red arms' switches)
_UTERMS = None


def uterms():
    """The utilities' numbers, from rrship's table: MANTLE's shield, energy
    and cooldown (phase-2 ticks), PORTCULLIS's reach and drain, COURSER's
    speed and energy, FETCH's decoy and life, THISTLE's weapon record,
    TUSK's ram."""
    global _UTERMS
    if _UTERMS is None:
        import rrship as R
        t = {u['tick']: u['terms'] for u in R.UTILITIES if u and u['tick']}
        th = R.WEAPONS[R.W_THISTLE]['rec']
        _UTERMS = dict(mshield=t[UK_MANTLE]['shield'], menergy=t[UK_MANTLE]['energy'],
                       mcool=t[UK_MANTLE]['cool'] // 3, reach=t[UK_PORTCULLIS]['reach'],
                       drain=t[UK_PORTCULLIS]['drain'], cspeed=t[UK_COURSER]['speed'],
                       cenergy=t[UK_COURSER]['energy'], decoy=t[UK_FETCH]['decoy'],
                       life=t[UK_FETCH]['life'], ram=t[UK_TUSK]['ram'],
                       tdmg=th['dmg'], tcool=th['cool'] // 3, tenergy=th['energy'],
                       trange=th['range'] * 128, tkill=th['lead'], tnear=th['area'] * 16)
    return _UTERMS


def uslot(st, kind):
    """The utility slot (0, 1) whose tick kind is `kind`, or -1."""
    C(mem=1, alu=4)
    if st.putil & 15 == kind:
        return 0
    if st.putil >> 4 == kind:
        return 1
    return -1


def jammer_on(st):
    """PORTCULLIS fitted and ON (NAV's DRIVE JAMMED reads it too)."""
    if LAYOUT != 22:
        return False
    k = uslot(st, UK_PORTCULLIS)
    return k >= 0 and bool(st.utim[k] & UT_ON)


def util_press(st, k):
    """EVT_UTIL: slot k's key. MANTLE, ready and with the energy: +shield to
    shield_max, the recharge resumes (pdelay 0), its cooldown; PORTCULLIS:
    ON or OFF. Anything else: nothing."""
    kind = (st.putil >> 4 * k) & 15
    ut = uterms()
    if kind == UK_MANTLE:
        if not st.utim[k] and st.penergy >= ut['menergy']:
            st.penergy -= ut['menergy']
            st.pshield = min(st.pstat.shield_max, st.pshield + ut['mshield'])
            st.pdelay = 0
            st.utim[k] = ut['mcool']
    elif kind == UK_PORTCULLIS:
        st.utim[k] ^= UT_ON


def util_phase2(st):
    """Step 12's utilities, phase 2: a cooldown (MANTLE, THISTLE) counts
    down; a jammer ON drains `drain` energy, or goes OFF without it."""
    ut = uterms()
    for k in range(2):
        kind = (st.putil >> 4 * k) & 15
        C(mem=2, alu=6)
        if kind in (UK_MANTLE, UK_THISTLE):
            if st.utim[k]:
                st.utim[k] -= 1
        elif kind == UK_PORTCULLIS and st.utim[k] & UT_ON:
            if st.penergy >= ut['drain']:
                st.penergy -= ut['drain']
            else:
                st.utim[k] = 0


def courser(st, inp):
    """Step 3 (RR_SIMVER 31): COURSER fitted and B held with its energy: it
    BURNS - the energy spent, the speed up by accel to speed_max x 3/2, the
    thrust latch cleared - and the tick's thrust keys and mounts are not
    used. Not burning, a speed over speed_max falls by accel to it. ->
    whether it burned."""
    if not st.putil or uslot(st, UK_COURSER) < 0:
        return False
    ps, ut = st.pstat, uterms()
    C(mem=4, alu=8)
    if inp & IN_BURN and st.penergy >= ut['cenergy']:
        st.penergy -= ut['cenergy']
        n, d = ut['cspeed']
        st.pspeed = min(ps.speed_max * n // d, st.pspeed + ps.accel)
        st.thold = 0
        return True
    if st.pspeed > ps.speed_max:
        st.pspeed = max(ps.speed_max, st.pspeed - ps.accel)
    return False


def thistle(st, ev, ev2):
    """Step 10b (RR_SIMVER 31): THISTLE, ready (its cooldown 0) and with its
    energy, BURSTS when an enemy missile chasing you (not decoyed) is inside
    its reach on every axis or the enemy inside `tnear`: the energy, the
    cooldown, the first such missile killed on a draw under `tkill`, and the
    enemy within `tnear` takes `tdmg` (shields, then hull)."""
    k = uslot(st, UK_THISTLE)
    if k < 0:
        return ev, ev2
    ut = uterms()
    C(mem=2, alu=4)
    if st.utim[k] or st.penergy < ut['tenergy']:
        return ev, ev2
    m = None
    for b in st.bolt:
        C(mem=2, alu=4)
        if b.life and b.flags & (FK_MSL | FK_ENEMY | FK_DECOY) == FK_MSL | FK_ENEMY:
            C(mem=3, alu=12)
            if max(iabs(b.pos[0] >> 8), iabs(b.pos[1] >> 8), iabs(b.pos[2] >> 8)) < ut['trange']:
                m = b
                break
    near = st.range < ut['tnear']
    if m is None and not near:
        return ev, ev2
    st.penergy -= ut['tenergy']
    st.utim[k] = ut['tcool']
    if m is not None and draw(st) < ut['tkill']:                # DRAW
        m.life = 0
        ev2 |= EV2_FIZZLE
    if near:
        ev |= damage(st, 1, ut['tdmg'])
    return ev, ev2


DRAW_RULE = True       # (red arms' switches: t_regulus_sim, regulusflight)
NOVA_MSL_RULE = True
NOVA_SH = 2            # (B4, RR_SIMVER 81) a NOVA's damage: energy >> this, plus
                       # the record's `dmg` (POWER's), to 255 - energy / 8 and
                       # no `dmg` until 81: CORONA starved and won a quarter


def nova(st, w, r):
    """CORONA's NOVA (RR_SIMVER 30): every enemy missile with its position
    inside range x 128 hu on every axis is spent. -> EV2_FIZZLE or 0."""
    ev2 = 0
    lim = w.range * 128
    if not NOVA_MSL_RULE:
        return 0
    for b in st.bolt:
        C(mem=2, alu=4)
        if b.life and b.flags & (FK_MSL | FK_ENEMY) == FK_MSL | FK_ENEMY:
            C(mem=3, alu=12)
            if max(iabs(b.pos[0] >> 8), iabs(b.pos[1] >> 8), iabs(b.pos[2] >> 8)) < lim:
                b.life = 0
                ev2 = EV2_FIZZLE
    return ev2


def player_fire(st, inp, ev, ev2, enemy, r, pxi, pyi, pzi, burn=False):
    """Step 10: the primary, the alt, a flare. A beam with no enemy fires
    at nothing (no hit test). COURSER burning (RR_SIMVER 31): no mount is
    touched - nothing fires, a draw is held - a flare still drops."""
    ps, es = st.pstat, st.estat
    for n, bit in (() if burn else ((0, IN_FIRE1), (1, IN_FIRE2))):
        w = ps.w[n]
        C(alu=6, mem=4)
        if wk(w) == WK_BEAM and fxof(w) == WK_FX_DRAW and DRAW_RULE:
            # (RR_SIMVER 30) THE DRAW: held, cool 0 and the energy, it grows
            # a tick at a time to `lead` (each growing tick spends `energy`;
            # a full draw holds free); let go with a draw, it is LOOSED -
            # the beam's hit test, dmg + draw / 3, pierce draw x 2 to its own
            C(alu=4, mem=2)
            d = st.pheat[n]
            if inp & bit:
                if not st.pcool[n] and d < w.lead and st.penergy >= w.energy:
                    st.pheat[n] = d + 1
                    st.penergy -= w.energy
                continue
            if not d:
                continue
            st.pheat[n] = 0
            st.pcool[n] = w.cool
            ev |= EV_P_BEAM
            C(mem=4, alu=8)
            if enemy and r < w.range * 128 and beam_hits(
                    rlen(pxi, pyi, 0), pzi, r, es.hit_radius, w.area):
                dm = min(255, w.dmg + d // 3)
                C(alu=5, shi=1, shb=10)
                ev |= EV_P_BEAM_HIT | damage(st, 1, max(dm >> 1, dm - (r >> 10)),
                                             min(w.pierce, d * 2), w.split)
            continue
        if (not inp & bit or wk(w) == WK_NONE or st.pcool[n]
                or st.penergy < w.energy):
            continue
        C(mem=2, alu=3)
        if w.ammo and not st.pammo[n]:
            ev2 |= EV2_DRY
            continue
        if wk(w) == WK_BEAM:
            fx = fxof(w)
            if fx == WK_FX_ARC:         # (RR_SIMVER 28) self-aimed: it
                C(alu=4)                # fires only on a target it can hit
                if not (enemy and r < w.range * 128 and in_arc(pxi, pyi, pzi, w.lead)):
                    continue
            elif fx == WK_FX_HEAT and st.pheat[n] >= HEAT_MAX:
                C(alu=2)                # (RR_SIMVER 30) LOCKED until cold
                continue
            st.pcool[n] = w.cool
            if fx == WK_FX_NOVA:        # (RR_SIMVER 30) all the energy
                dmg = min(255, (st.penergy >> NOVA_SH) + w.dmg)
                st.penergy = 0
            else:
                st.penergy -= w.energy
            if w.ammo:
                st.pammo[n] -= 1
            if fx == WK_FX_HEAT:        # (RR_SIMVER 30) `lead` a shot
                h = st.pheat[n] + w.lead
                st.pheat[n] = 255 if h >= HEAT_MAX else h
                C(alu=4, mem=2)
            ev |= EV_P_BEAM
            C(mem=4, alu=4)
            if fx == WK_FX_NOVA:
                ev2 |= nova(st, w, r)
                if enemy and r < w.range * 128:
                    ev |= EV_P_BEAM_HIT | damage(st, 1, dmg, w.pierce, w.split)
                continue
            if fx == WK_FX_ARC:
                hit = True
            elif fx == WK_FX_BURST:     # (RR_SIMVER 28) the cone at once
                hit = enemy and r < w.range * 128 and in_arc(pxi, pyi, pzi, w.lead)
            else:
                hit = enemy and r < w.range * 128 and beam_hits(
                    rlen(pxi, pyi, 0), pzi, r, es.hit_radius, w.area)
            if hit:
                ev |= EV_P_BEAM_HIT | damage(st, 1, beam_damage(w, r),
                                             getattr(w, 'pierce', 0),
                                             getattr(w, 'split', 0))
        elif wk(w) == WK_BOLT:
            vel = [0, 0, s16((w.speed << 8) + st.pspeed)]
            if spawn_bolt(st, n << FK_MSH, (0, 0, 0), vel, w):
                st.pcool[n] = w.cool
                st.penergy -= w.energy
                if w.ammo:
                    st.pammo[n] -= 1
                ev |= EV_P_BOLT
        else:
            C(mem=1, alu=2)
            if st.plock < w.area:
                ev2 |= EV2_NOLOCK
                continue
            vel = [0, 0, s16((w.speed << 8) + st.pspeed)]
            if spawn_special(st, FK_MSL | FK_MOUNT1, (0, 0, 0), vel, w.life, w.dmg) >= 0:
                st.pcool[n] = max(w.cool, MSL_COOL)     # (RR_SIMVER 76)
                C(alu=2)
                st.penergy -= w.energy
                st.pammo[n] -= 1
                st.plock = 0
                ev2 |= EV2_P_MSL
                # (RR_SIMVER 30) a PAIR: a second, PAIR_DX to the right,
                # while a round and a slot are left
                C(alu=3)
                if (fxof(w) == WK_MFX_PAIR and st.pammo[n]
                        and spawn_special(st, FK_MSL | FK_MOUNT1, (PAIR_DX << 8, 0, 0),
                                          vel, w.life, w.dmg) >= 0):
                    st.pammo[n] -= 1
    C(alu=2, mem=1)
    if inp & IN_FLARE:
        C(mem=2, alu=3)
        if not st.pflare:
            ev2 |= EV2_DRY
        elif not st.pfcool:
            n = spawn_special(st, FK_FLARE, (0, 0, 0), (0, 0, 0),
                              FLARE_LIFE * uterms()['life'] if uslot(st, UK_FETCH) >= 0
                              else FLARE_LIFE, 0)
            if n >= 0:
                st.pflare -= 1
                st.pfcool = FLARE_COOL
                ev2 |= EV2_P_FLARE | decoy(st, 0, n)
    return ev, ev2


EMP_RULE = True        # (a red arm's switch: t_regulus_sim)


def emp(st, who, owner):
    """A missile HIT by `owner`'s alt (a missile sits on the alt only) on
    `who` (0 the player, 1 the enemy): with the EMP fx (RR_SIMVER 30, PALL)
    the target's shield recharge waits EMP_DELAY (its delay counter, after
    damage() set it) and EMP_DRAIN of its energy goes."""
    C(mem=1, alu=3)
    if not EMP_RULE or fxof(owner.w[1]) != WK_MFX_EMP:
        return
    C(mem=4, alu=4)
    if who:
        st.edelay = EMP_DELAY
        st.eenergy = max(0, st.eenergy - EMP_DRAIN)
    else:
        st.pdelay = EMP_DELAY
        st.penergy = max(0, st.penergy - EMP_DRAIN)


def slots(st, t, ph, ev, ev2, enemy):
    """Steps 11a and 11: a missile's steer (the enemy's part: none without
    it) and the slots' motion and hits."""
    ps, es = st.pstat, st.estat
    edisp = st.E
    # 11a ONE missile's steer a cycle, in two halves: on phase 0 the first
    # live missile at or after slot mnext (round robin) takes its aim, on
    # phase 1 that slot (mslot) turns
    C(mem=1, alu=2)
    if not enemy:
        pass
    elif ph == 0:
        st.mslot = 0xFF
        n = st.mnext
        # (FLT first ORs the four flags: no slot that ever held a missile,
        # no scan - the same answer, cheaper)
        C(mem=6, alu=4)
        for _ in range(4 if any(b.flags & FK_MSL for b in st.bolt) else 0):
            b = st.bolt[n]
            C(mem=1, alu=7)
            if b.flags & FK_MSL and b.life:
                st.mslot = n
                st.mnext = (n + 1) & 3
                msl_aim(st, b)
                break
            n = (n + 1) & 3
    elif ph == 1 and st.mslot != 0xFF:
        b = st.bolt[st.mslot]
        C(mem=2, alu=3)
        if b.flags & FK_MSL and b.life:
            msl_turn(st, b)

    # 11 the slots: move, then hit (one loop). RR_SIMVER 3: a slot moves on
    # every other tick, two ticks' worth - slots 0 and 2 on even ticks, 1
    # and 3 on odd - so a tick moves at most two; its hit test samples the
    # two ticks' path (four samples, q = dv SAR 9). RR_SIMVER 7: a missile
    # steers first, on every other of its move ticks; a flare only moves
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
            if b.flags & FK_MSL:
                ev2 |= EV2_FIZZLE
            continue
        C(alu=4)
        if b.flags & FK_FLARE:
            continue
        if b.flags & FK_DECOY:          # a missile on a flare
            f = st.bolt[(b.flags >> FK_FSHIFT) & 3]
            C(mem=3, alu=6)
            if (f.life and f.flags & FK_FLARE
                    and bolt_hit(st, b, f.pos[0] >> 8, f.pos[1] >> 8,
                                 f.pos[2] >> 8, b.vel[0], b.vel[1], b.vel[2],
                                 FLARE_FUSE)):
                b.life = f.life = 0
                ev2 |= EV2_FIZZLE
            continue
        # (RR_SIMVER 25: a bolt's fuse is its mount's `area`, 12.7.2)
        fuse = (MSL_FUSE if b.flags & FK_MSL else
                (es if b.flags & FK_ENEMY else ps).w[(b.flags >> FK_MSH) & 1].area)
        C(alu=1, mem=2)
        if not enemy:
            continue                    # (and none of its slots is live)
        if b.flags & FK_ENEMY:      # the enemy's -> the player, the origin
            if b.flags & FK_MSL:
                C(mem=3, alu=12)
                if max(iabs(b.pos[0] >> 8), iabs(b.pos[1] >> 8),
                       iabs(b.pos[2] >> 8)) < MSL_NEAR:
                    ev2 |= EV2_NEAR
            if bolt_hit(st, b, 0, 0, 0, b.vel[0], b.vel[1],
                        b.vel[2] - st.pspeed, ps.hit_radius + fuse):
                ev |= damage(st, 0, tier_hit(st, b.dmg), slot_pierce(st.estat, b.flags),
                             slot_split(st.estat, b.flags))
                b.life = 0
                if b.flags & FK_MSL:
                    ev2 |= EV2_MSL_P
                    emp(st, 0, es)
        else:
            if bolt_hit(st, b, st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8,
                        b.vel[0] - edisp[0], b.vel[1] - edisp[1],
                        b.vel[2] - edisp[2], es.hit_radius + fuse):
                ev |= damage(st, 1, b.dmg, slot_pierce(ps, b.flags),
                             slot_split(ps, b.flags))
                b.life = 0
                if b.flags & FK_MSL:
                    ev2 |= EV2_MSL_E
                    emp(st, 1, ps)
    return ev, ev2


def tick_end(st, t, ph, ev, ev2, enemy):
    """Steps 12 to 14."""
    ps, es = st.pstat, st.estat
    # 12 timers and recharge. The player's cooldowns count every tick;
    # everything else on phase 2 only, by 3 (RR_SIMVER 3: the enemy's
    # cooldowns, hit_age and bump_cool counted every tick before - its
    # mounts fire on phase 0 alone, so nothing it does moves); shields gain
    # every 12 ticks, energy every 3
    for n in range(2):
        if st.pcool[n]:
            st.pcool[n] -= 1
        # (RR_SIMVER 30) a HEAT mount cools: -1 a tick; LOCKED (HEAT_MAX
        # and up) one a phase-2 tick, and cold (0) once under HEAT_MAX
        h = st.pheat[n]
        C(mem=1, alu=2)
        if h and wk(ps.w[n]) == WK_BEAM and fxof(ps.w[n]) == WK_FX_HEAT:
            C(mem=2, alu=6)
            if h < HEAT_MAX:
                st.pheat[n] = h - 1
            elif ph == 2:
                st.pheat[n] = h - 1 if h > HEAT_MAX else 0
    if st.pfcool:
        st.pfcool -= 1
    C(mem=6, alu=6)
    if ph == 2:
        st.bump_cool = max(0, st.bump_cool - 3)
        ssh, sen = power_split(ps, 0 if LAYOUT == 21 else st.proute,
                               LAYOUT == 22 and uslot(st, UK_GOVERNOR) >= 0)
        if st.pdelay:                   # (RR_SIMVER 74, 26.16: by ROUTING)
            st.pdelay = max(0, st.pdelay - (ROUTE_DSTEP[st.proute] if LAYOUT == 22 else 3))
        elif (st.cyc & 3) == 0:
            st.pshield = min(ps.shield_max, st.pshield + ssh)
        st.penergy = min(ps.energy_max, st.penergy + sen)
        C(mem=12, alu=14)
        if LAYOUT == 22 and st.putil:
            util_phase2(st)
        if enemy:
            esh, een = power_split(es)      # the enemy flies BALANCED
            for n in range(2):
                st.ecool[n] = max(0, st.ecool[n] - 3)
                h = st.eheat[n] if LAYOUT == 22 else 0
                C(mem=1, alu=2)         # (RR_SIMVER 36) its HEAT cools on
                if h and wk(es.w[n]) == WK_BEAM and fxof(es.w[n]) == WK_FX_HEAT:
                    C(mem=2, alu=6)     # phase 2: -3, LOCKED -1 and cold
                    if h < HEAT_MAX:    # under HEAT_MAX (its mounts fire on
                        st.eheat[n] = max(0, h - 3)     # phase 0 alone)
                    else:
                        st.eheat[n] = h - 1 if h > HEAT_MAX else 0
            st.efcool = max(0, st.efcool - 3)
            st.hit_age = min(255, st.hit_age + 3)
            if st.edelay:
                st.edelay = max(0, st.edelay - 3)
            elif (st.cyc & 3) == 0:
                st.eshield = min(es.shield_max, st.eshield + esh)
            st.eenergy = min(es.energy_max, st.eenergy + een)
            C(mem=16, alu=18)
            if LAYOUT == 22 and st.eutil and EUTIL_RULE:
                enemy_util(st)

    # 13 re-orthonormalisation: phase 2 of cycles with (cyc & 15) < 11, W's
    # when cyc & 16, else the enemy's (RR_SIMVER 8)
    C(alu=6, mem=1)
    if ph == 2 and (st.cyc & 15) < RO_STAGES:
        if st.cyc & 16:
            reortho(st, st.cyc & 15, True)
        elif enemy:
            reortho(st, st.cyc & 15)

    # 14 results
    C(alu=6, mem=3)
    if st.result == RES_NONE:
        if enemy and st.ehull == 0:
            st.result = RES_WON
            ev |= EV_E_DEAD
            ev2 |= field_born(st)       # RR_SIMVER 10: the debris field
        elif st.phull == 0:
            k = uslot(st, UK_REPRIEVE) if REPRIEVE_RULE else -1
            if k >= 0:                  # (RR_SIMVER 31) REPRIEVE, once: the
                st.phull = 1            # hull 1, the contact lost, the slot's
                st.putil &= ~(15 << 4 * k) & 0xFF   # kind spent
                st.result = RES_P_ESCAPED
                ev |= EV_LOST
            else:
                st.result = RES_LOST
                ev |= EV_P_DEAD
    if st.phull < (ps.hull_max >> ALARM_SHIFT):
        ev |= EV_ALARM
    st.events = ev
    st.events2 = ev2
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


class LagBot:
    """THE LAG PROBE (REGULUS-SPEC 26.11, 26.12; harness only): the bot
    with a `tol_sh` steering deadband (4: 3.6 deg) whose every decision
    (re-made each `react` ticks off the state as it is) is acted on `lag`
    ticks late. UNDAMPED: past ~0.3 s of lag its on/off steering
    overshoots each way and oscillates - kept as the red arm of the HUMAN
    pilot it was the first sketch of."""

    def __init__(self, lag=None, tol_sh=4, react=4):
        self.lag = HUMAN_LAG if lag is None else lag    # (the HUMAN pilot's, by default)
        self.tol_sh, self.react = tol_sh, react
        self.q = []                     # [(tick to act, word)]
        self.last = 0

    def __call__(self, st):
        t = st.tick
        if t % self.react == 0:
            self.q.append((t + self.lag, bot_input(st, 1, self.tol_sh)))
        while self.q and self.q[0][0] <= t:
            self.last = self.q.pop(0)[1]
        return self.last


class _View(object):
    """A pilot's PERCEIVED state: the enemy's position, heading, speed and
    range overridden, everything else read through to the real state (the
    pilot's own ship, its gauges, its keys - what a person knows now)."""

    def __init__(self, st, P, Z, espeed):
        self._st, self.P, self.Z, self.espeed = st, P, Z, espeed
        self.range = rlen(P[0] >> 8, P[1] >> 8, P[2] >> 8)

    def __getattr__(self, k):
        return getattr(self._st, k)


def _to_world(st, v):
    """A vector in the player's frame -> the world's (W: the world's axes
    in the player's frame, 1.0 = 16384)."""
    W = (st.WX, st.WY, st.WZ)
    return [(v[0] * w[0] + v[1] * w[1] + v[2] * w[2]) >> 14 for w in W]


def _to_frame(st, v):
    """A world vector -> the player's frame (now)."""
    return [(v[0] * st.WX[c] + v[1] * st.WY[c] + v[2] * st.WZ[c]) >> 14 for c in range(3)]


STEER_KEYS = IN_YAW_L | IN_YAW_R | IN_PITCH_UP | IN_PITCH_DN
HUMAN_LAG = 8           # ticks of perception-to-key lag (0.22 s)
HUMAN_GAP = 7           # ticks between two changes of the input word (~5 a second at most)
HUMAN_ON_SH = 3         # start a turn past az >> 3 (7.2 deg) off the aim point...
HUMAN_OFF_SH = 5        # ...and hold it until inside az >> 5 (1.8 deg) or past it
HUMAN_VEL = 4           # ticks the target's motion is judged over


class Human:
    """THE HUMAN REFERENCE PILOT (REGULUS-SPEC 26.12; harness only): the
    ttk measure's default player, flown so its times are a person's (the
    owner's five recordings: human / HUMAN median ratio ~1.0, so no
    HUMAN_K). It sees the fight `lag` ticks late (perception and reaction,
    0.22 s); it knows its own ship NOW (attitude, speed, gauges). DAMPED,
    which the bare lag probe (LagBot) is not:

    * PREDICTION: the target's position relative to the player is kept in
      WORLD axes, so the player's own turns do not move it; the pilot
      extrapolates the lagged position by its motion over the `vel` ticks
      before it, across the lag, and turns the result into its frame now;
    * HYSTERESIS on the turn keys: a turn starts past az >> on_sh off the
      aim point and is held until inside az >> off_sh or past it;
    * A HUMAN INPUT RATE: the input word changes at most once in `gap`
      ticks (the recordings: 3.2-3.6 changes a second).

    Throttle, the fire keys and flares are the bot's rules read off the
    PERCEIVED state (the predicted view). Deterministic: no draw."""

    def __init__(self, lag=None, gap=None, on_sh=None, off_sh=None, vel=None, predict=True):
        g = lambda v, d: d if v is None else v      # (the module's knobs, read now)
        self.lag, self.gap = g(lag, HUMAN_LAG), g(gap, HUMAN_GAP)
        self.on_sh, self.off_sh = g(on_sh, HUMAN_ON_SH), g(off_sh, HUMAN_OFF_SH)
        self.vel, self.predict = g(vel, HUMAN_VEL), predict
        self.hist = []                  # [(world rel. position hu, world Z, espeed)]
        self.word, self.at = 0, -1000
        self.turn = [0, 0]              # yaw, pitch: the key held (-1, 0, +1)

    def view(self, st):
        """-> the perceived state (a _View), or None before the first sight."""
        h = self.hist
        h.append((_to_world(st, [st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8]),
                  _to_world(st, st.Z), st.espeed))
        if len(h) > self.lag + self.vel + 1:
            del h[0]
        i = len(h) - 1 - self.lag
        if i < 0:
            return None
        pw, zw, sp = h[i]
        if self.predict and i >= self.vel:
            p0 = h[i - self.vel][0]
            pw = [pw[c] + (pw[c] - p0[c]) * self.lag // self.vel for c in range(3)]
        p = _to_frame(st, pw)
        return _View(st, [v << 8 for v in p], _to_frame(st, zw), sp)

    def steer(self, v):
        """The turn keys by hysteresis off the perceived aim point."""
        ax, ay, az = bot_aim(v)
        out = 0
        if az <= 0:                     # behind: hard over, as the bot
            self.turn = [1 if ax >= 0 else -1, 1 if ay > 0 else -1 if ay < 0 else 0]
        else:
            on, off = az >> self.on_sh, az >> self.off_sh
            for n, e in enumerate((ax, ay)):
                d = self.turn[n]
                if d == 0:
                    if e > on:
                        d = 1
                    elif e < -on:
                        d = -1
                elif e * d < off:
                    d = 0
                self.turn[n] = d
        out |= IN_YAW_R if self.turn[0] > 0 else IN_YAW_L if self.turn[0] < 0 else 0
        out |= IN_PITCH_UP if self.turn[1] > 0 else IN_PITCH_DN if self.turn[1] < 0 else 0
        return out

    def __call__(self, st):
        v = self.view(st)
        if v is None or st.tick - self.at < self.gap:
            return self.word
        w = (bot_input(v) & ~STEER_KEYS) | self.steer(v)
        if w != self.word:
            self.word, self.at = w, st.tick
        return self.word


# THE PERSON (REGULUS-SPEC 26.17, 2026-12-14; the owner: "it JITTERS ... it
# seems to have perfect knowledge of which way the enemy is flying when they
# are offscreen, so it never overshoots"): a pilot made of KEY PRESSES, with
# a person's reaction, a person's deadband and only what the screen shows.
# Calibrated on the owner's seven F9 recordings (their input streams; RR_SIMVER
# 65, which no longer replay but still read): the steering keys change 2.4-3.2
# times a second, a turn press is a TAP - median 5-9 ticks, its tenth
# percentile 2-3 - and one axis rests 11-25 ticks between presses. Ticks are
# 36.41 a second (27.5 ms).
PERSON_REACT = 5        # ticks from SEEING a change to the key moving (137 ms)...
PERSON_JIT = 3          # ...plus 0..3 drawn from the pilot's own LCG (to 220 ms)
PERSON_HOLD = 2         # a pressed key stays down at least this (55 ms: the tap)
PERSON_GAP = 3          # a key's group rests at least this between changes
PERSON_FIRE_HOLD = 9    # a fire key stays down at least this (0.25 s)
PERSON_MID = 2          # a correction aims at the ship's middle (ext >> this)...
PERSON_LEAD = 5         # ...and let go this many ticks of its OWN felt turn early
PERSON_THR = 12         # the throttle is touched once the speed is this many accels off
PERSON_GLANCE = 9       # off screen the scanner is READ every this (0.25 s)
PERSON_FLOOR = 7        # the deadband's floor: z >> this (0.45 deg, ~2 px)
SCAN_RX, SCAN_RY = 56, 36   # the scanner disc's radii in pixels (rrpanel, VGA)
PERSON_OMNI = False     # (the red arm's switch: off screen it knows the truth)
# ANTICIPATION (26.17.2, 2026-12-14; the owner: "it's actually turning a bit
# later than I would, because I can see that the ship is about to move off
# my cursor, and correct before it fully moves off"): on the ship, with the
# axis' key UP, the ship's VISIBLE drift across the reticle - its angle on
# the glass (error / z) over the last PERSON_DRIFT ticks - carried on
# PERSON_ANTIC ticks; past the outline that way, the correction is
# committed now, while it is still on the ship. Only seen positions: never
# the enemy's heading.
PERSON_DRIFT = 4        # ticks the drift is read over (110 ms), the key up all of them
PERSON_ANTIC = 8        # ticks it is carried on: one reaction, jitter and all (220 ms)
PERSON_ASH = 12         # an angle on the glass: error << this // z
# THE LEAD (26.17.3, 2026-12-16; the owner: "I am not getting a 2% hitrate
# with the non-instant weapons - more like 30-50%. I can see when I need to
# shoot center, or when I need to slightly lead (though large leads usually
# miss)"): with a BOLT mount the PERSON aims ahead of the ship it SEES - its
# drawn heading and speed - by PERSON_EYE / 256 of the true lead (a person's
# guess, short of the whole: "slightly"), and AT THE LEAD PIP (13.7) when
# the glass shows one (PERSON_PIP): the pip is on the screen, so it is a
# percept like the ship. Neither touches a beam or a missile's aim.
PERSON_EYE = 128        # x/256 of the true lead by eye (0: the PERSON before)
PERSON_PIP = True       # (aims at the pip the glass shows)


def ship_ext(r, hr, z):
    """THE SHIP ON THE GLASS (26.17): the enemy's drawn half extent, hu at
    depth z - beam_hits' apparent radius (A(r) x hr >> 5, the size the
    renderer draws it at range r, without a weapon's area) - and z >>
    PERSON_FLOOR at least."""
    return max((((atab(r) * hr) >> 5) * z) >> 10, z >> PERSON_FLOOR, 1)


class _Percept(object):
    """What a PERSON knows of the fight at one tick - what the glass shows.
    `vis`: the enemy is on the screen (on_screen 2): its place (P, the
    player's frame, hu), its heading (Z) and speed - the ship is drawn, so a
    person sees them. Off the screen only the SCANNER: its dot (`dot`,
    pixels: the enemy's unit direction scaled to the disc, Elite's compass)
    and whether it is ahead (a solid dot) or behind (a ring); P is made back
    from the dot and the range, Z is unknown (zero). Always: the RANGE as the
    HUD prints it (10 m: 20 hu), the MSL! warning (an enemy missile within
    MSL_NEAR on every axis), and the player's own gauges (the real state)."""

    def __init__(self, st, omni=None):
        omni = PERSON_OMNI if omni is None else omni
        self.st = st
        x, y, z = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
        r = max(1, rlen(x, y, z))
        self.range = r // 20 * 20
        self.vis = bool(st.flags & SF_ENEMY) and on_screen(st) == 2
        self.hr = st.estat.hit_radius
        if self.vis or omni:
            self.P, self.Z, self.espeed = (x, y, z), tuple(st.Z), st.espeed
            if omni and not self.vis:   # (the red arm: where it WILL be)
                k = PERSON_REACT
                self.P = tuple(self.P[c] + ((mul14(st.espeed, st.Z[c]) * k) >> 8) for c in range(3))
            self.dot, self.ahead = None, z > 0
        else:
            self.dot = (x * SCAN_RX // r, y * SCAN_RY // r)
            self.ahead = z > 0
            zz = max(0, r * r - (self.dot[0] * r // SCAN_RX) ** 2 - (self.dot[1] * r // SCAN_RY) ** 2)
            zz = int(math.isqrt(zz))
            self.P = (self.dot[0] * r // SCAN_RX, self.dot[1] * r // SCAN_RY, zz if self.ahead else -zz)
            self.Z, self.espeed = (0, 0, 0), 0
        self.msl = any(b.life and b.flags & FK_MSL and b.flags & FK_ENEMY and not b.flags & FK_DECOY
                       and max(iabs(b.pos[c] >> 8) for c in range(3)) < MSL_NEAR for b in st.bolt)
        self.aim, self.pip = self.P, False   # (26.17.3) where the nose is put
        a = lead_point(st) if self.vis else None
        if a is not None:
            ax, ay, az = a
            if PERSON_PIP and PIP_RULE and az > 0 and on_view(ax, ay, az):
                self.aim, self.pip = (ax * z // az, ay * z // az, z), True
            elif PERSON_EYE and az > 0:
                self.aim = (x + (ax * z // az - x) * PERSON_EYE // 256,
                            y + (ay * z // az - y) * PERSON_EYE // 256, z)

    def key(self):
        """The percept as a tuple (what a check compares)."""
        return (self.vis, self.range, self.P, self.Z, self.espeed, self.dot, self.ahead, self.msl)


class _PView(object):
    """The percept dressed as a state for bot_input's throttle and fire
    rules: the enemy's place, heading, speed and range the percept's, no
    bolts (the flare is the MSL! warning's), the rest the player's own."""

    def __init__(self, pc):
        self._st = pc.st
        self.P = [v << 8 for v in pc.P]
        self.Z, self.espeed, self.range, self.bolt = list(pc.Z), pc.espeed, pc.range, []

    def __getattr__(self, k):
        return getattr(self._st, k)


class Person:
    """THE PERSON PILOT (REGULUS-SPEC 26.17; harness only): every key a
    PRESS held over ticks, moved only by a decision a person's reaction
    after what prompted it. Per key GROUP (yaw, pitch, throttle, each fire
    key, the flare) one value held; a want that differs from it is
    COMMITTED to (scheduled PERSON_REACT + 0..PERSON_JIT ticks on, the
    jitter from its own LCG seeded off the fight's seed - deterministic,
    no draw from the simulation) and carried out then whatever has happened
    since; a pressed key stays down PERSON_HOLD ticks at least (fire
    PERSON_FIRE_HOLD) and a group rests PERSON_GAP between two changes.

    * THE DEADBAND IS THE SHIP: on screen a turn starts only once the aim
      point has drifted OFF the enemy (past its drawn extent, ship_ext, on
      that axis) and is let go once it is SEEN back on it - the
      reaction later, so a fast turn carries past it: OVERSHOOT, as a
      person's does. No braking ahead of time: nothing predicts.
    * OFF SCREEN it steers by the SCANNER alone (_Percept): toward the
      dot's side on each axis, hard over when the ring is centred behind;
      the dot is re-read every PERSON_GLANCE ticks, and the heading of the
      enemy is not known.
    * ANTICIPATION (26.17.2): on the ship with the axis' key up, the ship's
      SEEN drift across the reticle (its angle on the glass over
      PERSON_DRIFT ticks) carried PERSON_ANTIC ticks on past the outline
      commits the correction while the ship is still on it (`anticipate`,
      `see_drift`) - positions seen, never the enemy's heading.
    * Fire is bot_input's rule read off the percept (a beam when the enemy
      sits in twice its lock zone, a missile on LOCK), the throttle its
      speed with a person's band (_throttle), the flare the MSL! warning."""

    GROUPS = ('yaw', 'pitch', 'thr', 'fire1', 'fire2', 'flare')

    def __init__(self, react=None, jit=None, hold=None, gap=None, fire_hold=None, glance=None,
                 lead=None, omni=None, antic=None):
        g = lambda v, d: d if v is None else v      # (the module's knobs, read now)
        self.react, self.jit = g(react, PERSON_REACT), g(jit, PERSON_JIT)
        # ANTICIPATION (26.17.2): ticks the seen drift is carried (0: none);
        # `antic_src` 'seen' (the glass) or 'truth' (the red arm: the enemy's
        # true heading and speed project it - what a person cannot see)
        self.antic, self.antic_src = g(antic, PERSON_ANTIC), 'seen'
        self.drift = ([], [])           # yaw, pitch: [(tick, angle on the glass)], key up
        self.lead = g(lead, PERSON_LEAD)
        self.hold, self.gap = g(hold, PERSON_HOLD), g(gap, PERSON_GAP)
        self.fire_hold, self.glance = g(fire_hold, PERSON_FIRE_HOLD), g(glance, PERSON_GLANCE)
        self.omni = g(omni, PERSON_OMNI)
        self.lcg = None
        self.key = dict((n, 0) for n in self.GROUPS)
        self.pend = dict((n, None) for n in self.GROUPS)
        self.last = dict((n, -1000) for n in self.GROUPS)
        self.scan, self.scan_t = None, -1000        # the last scanner reading
        self.trace = None               # a list (tick, group, value) changes go to

    def _draw(self):
        self.lcg = (self.lcg * 25173 + 13849) & 0xFFFF
        return self.lcg >> 8

    def _delay(self):
        return self.react + (self._draw() % (self.jit + 1) if self.jit else 0)

    def _feel(self, st, n):
        """The player's own turn rate on axis `n` as a person FEELS it
        (their own ship, not the enemy): radians a tick held, x 2^16 -
        turn_rate / 256 half steps of 2^-(turn_k + 1), pitch x (1 + 1 /
        (PITCH_MASK + 1)) under PITCH_RULE."""
        ps = st.pstat
        w = (ps.turn_rate << 8) >> (ps.turn_k + 1)
        if n == 'pitch' and PITCH_RULE:
            w += w // (PITCH_MASK + 1)
        return max(1, w)

    def percept(self, st):
        """-> this tick's _Percept; off screen the scanner as last READ."""
        pc = _Percept(st, self.omni)
        if pc.vis or self.omni:
            self.scan = None
            return pc
        if self.scan is None or st.tick - self.scan_t >= self.glance:
            self.scan, self.scan_t = pc, st.tick
        return self.scan

    def _err(self, pc):
        """-> (yaw error, pitch error, the deadband) in hu at the percept's z:
        the error the AIM point's (26.17.3: the pip, a lead by eye)."""
        x, y, z = pc.aim
        return x, y, ship_ext(pc.range, pc.hr, z)

    def wants(self, pc):
        """-> {group: value} wanted on this percept (the turn groups -1, 0, +1)."""
        w = {}
        if not pc.st.flags & SF_ENEMY:
            return dict((n, 0) for n in self.GROUPS)
        if pc.vis or (self.omni and pc.ahead):
            ex, ey, ext = self._err(pc)
            for a, (n, e) in enumerate((('yaw', ex), ('pitch', ey))):
                k = self.key[n]
                lead = (pc.P[2] * self._feel(pc.st, n) * self.lead) >> 16
                if k == 0:
                    w[n] = 0 if abs(e) <= ext else (1 if e > 0 else -1)
                    if not w[n]:
                        w[n] = self.anticipate(pc, a, e, ext)
                elif e * k > (ext >> PERSON_MID) + lead:
                    w[n] = k                # not yet at the middle of it
                elif e * k < -ext:
                    w[n] = -k               # SEEN past it: the other way
                else:
                    w[n] = 0                # SEEN on it (or about to be): let go
        elif self.omni:                     # (red arm: behind, the truth)
            x, y, _z = pc.P
            w['yaw'] = 1 if x >= 0 else -1
            w['pitch'] = 1 if y > 0 else -1 if y < 0 else 0
        else:
            dx, dy = pc.dot
            w['yaw'] = 1 if dx > 0 else -1 if dx < 0 else (0 if pc.ahead else (self.key['yaw'] or 1))
            w['pitch'] = 1 if dy > 0 else -1 if dy < 0 else 0
        b = bot_input(_PView(pc))
        w['thr'] = self._throttle(pc)
        w['fire1'] = b & IN_FIRE1
        w['fire2'] = b & IN_FIRE2
        w['flare'] = IN_FLARE if pc.msl and pc.st.pflare and not pc.st.pfcool else 0
        return w

    def see_drift(self, pc):
        """(26.17.2) Note this tick's angle on the glass per axis while the
        ship is drawn and that axis' key is up; anything else starts the
        reading afresh (one's own turn moves the ship on the glass too)."""
        z = pc.P[2]
        for a, n in enumerate(('yaw', 'pitch')):
            h = self.drift[a]
            if not pc.vis or z <= 0 or self.key[n] or self.pend[n] is not None:
                del h[:]
                continue
            h.append((pc.st.tick, (pc.aim[a] << PERSON_ASH) // z))
            if len(h) > PERSON_DRIFT + 1:
                del h[0]

    def anticipate(self, pc, a, e, ext):
        """(26.17.2) -> the turn (-1, 0, +1) on axis `a` (0 yaw, 1 pitch)
        that the ship's SEEN drift calls for while it is still on the ship:
        its angle on the glass moved PERSON_DRIFT ticks' worth, carried on
        `antic` ticks, lands past the outline (ext) on the side it is
        going. 'truth' (the red arm) projects the enemy's true heading and
        speed instead - hidden from a person."""
        if not self.antic or not pc.vis:
            return 0
        z = pc.P[2]
        if z <= 0:
            return 0
        if self.antic_src == 'truth':
            st = pc.st
            ang = (e << PERSON_ASH) // z
            v = ((mul14(st.espeed, st.Z[a]) * self.antic) >> 8 << PERSON_ASH) // z
            pred = ang + v
        else:
            h = self.drift[a]
            if len(h) < PERSON_DRIFT + 1 or h[-1][0] - h[0][0] != PERSON_DRIFT:
                return 0
            v = h[-1][1] - h[0][1]
            pred = h[-1][1] + v * self.antic // PERSON_DRIFT
        lim = (ext << PERSON_ASH) // z
        if v > 0 and pred > lim:
            return 1
        if v < 0 and pred < -lim:
            return -1
        return 0

    def _throttle(self, pc):
        """The throttle as a person sets it: bot_input's speed (the top
        speed past 1.3 km on the HUD's range, half of it inside), a key
        pressed only once the speed is PERSON_THR accels off it and let go
        once it is within half of that - the speed gauge read, not held to
        the accel."""
        st = pc.st
        ps = st.pstat
        want = ps.speed_max if pc.range > 2600 else ps.speed_max >> 1
        e = st.pspeed - want
        k = self.key['thr']
        band = PERSON_THR * ps.accel
        if k == IN_THR_UP and e < -(band >> 1) or k == 0 and e < -band:
            return IN_THR_UP
        if k == IN_THR_DN and e > band >> 1 or k == 0 and e > band:
            return IN_THR_DN
        return 0

    def __call__(self, st):
        if self.lcg is None:
            self.lcg = st.seed or 1
        t = st.tick
        pc = self.percept(st)
        self.see_drift(pc)
        w = self.wants(pc)
        for n in self.GROUPS:
            k, p = self.key[n], self.pend[n]
            if p is None and w[n] != k:
                p = self.pend[n] = (w[n], t + self._delay())
            if p is not None and t >= p[1]:
                rest = (self.fire_hold if n.startswith('fire') else self.hold) if k else self.gap
                if t - self.last[n] >= rest:
                    if p[0] != k:
                        self.key[n], self.last[n] = p[0], t
                        if self.trace is not None:
                            self.trace.append((t, n, p[0]))
                    self.pend[n] = None
        k = self.key
        out = (IN_YAW_R if k['yaw'] > 0 else IN_YAW_L if k['yaw'] < 0 else 0)
        out |= IN_PITCH_UP if k['pitch'] > 0 else IN_PITCH_DN if k['pitch'] < 0 else 0
        return out | k['thr'] | k['fire1'] | k['fire2'] | k['flare']


def enemy_util(st):
    """(RR_SIMVER 36, A5) the ENEMY's one active utility, phase 2: its timer
    counts down; MANTLE, ready, with its shields under a quarter and the
    energy, is pressed - the player's terms (uterms): +mshield to its max,
    the recharge resumed, the cooldown."""
    C(mem=2, alu=4)
    if st.eutim:
        st.eutim -= 1
        return
    ut, es = uterms(), st.estat
    if (st.eutil == UK_MANTLE and st.eshield < es.shield_max >> 2
            and st.eenergy >= ut['menergy']):
        C(mem=6, alu=8)
        st.eenergy -= ut['menergy']
        st.eshield = min(es.shield_max, st.eshield + ut['mshield'])
        st.edelay = 0
        st.eutim = ut['mcool']


def bot_utils(st):
    """The bot's utility keys (RR_SIMVER 31: events, as a person's typed U
    and V are): MANTLE when the shields are under a quarter; PORTCULLIS ON
    while the enemy flees, OFF with no enemy; a GOVERNOR's ship routed to
    the shields at the start. -> [(EVT_*, bytes)]."""
    out = []
    if LAYOUT != 22 or not st.putil:
        return out
    ut = uterms()
    for k in range(2):
        kind = (st.putil >> 4 * k) & 15
        if (kind == UK_MANTLE and not st.utim[k] and st.penergy >= ut['menergy']
                and st.pshield < st.pstat.shield_max >> 2):
            out.append((EVT_UTIL, bytes([k])))
        elif kind == UK_PORTCULLIS:
            on = st.utim[k] & UT_ON
            if (not on and st.flags & SF_ENEMY and st.ai == AI_FLEE) or (
                    on and not st.flags & SF_ENEMY):
                out.append((EVT_UTIL, bytes([k])))
        elif kind == UK_GOVERNOR and st.tick == 0:
            out.append((EVT_ROUTE, bytes([ROUTE_SHD])))
    return out


def bot_burn(st):
    """The bot's B: COURSER held while the enemy is past 1.25 km and the
    store over a quarter."""
    return (LAYOUT == 22 and uslot(st, UK_COURSER) >= 0 and st.flags & SF_ENEMY
            and st.range > 2500 and st.penergy > st.pstat.energy_max >> 2)


def bot_aim(st):
    """The bot's aim point (hu, the player's frame): a lead point for the
    bolt when it is ready, else the enemy's centre."""
    ps = st.pstat
    r = st.range
    ax, ay, az = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    bw = [n for n in (0, 1) if wk(ps.w[n]) == WK_BOLT]
    if bw and st.pcool[bw[0]] == 0 and r < 6000:
        t = r // max(1, ps.w[bw[0]].speed)
        sp = st.espeed
        ax += (mul14(sp, st.Z[0]) * t) >> 8
        ay += (mul14(sp, st.Z[1]) * t) >> 8
        az += (mul14(sp, st.Z[2]) * t) >> 8
    return ax, ay, az


def bot_input(st, skill=1, tol_sh=5):
    """Pursuit and fire. Reads STATE as a DBG would; its output is only
    an input word, so the recording does not care how it was made.
    `tol_sh`: the steering deadband, az >> tol_sh (5: 1.8 deg; the ttk
    probes' LAG pilot flies 4, 3.6 deg - REGULUS-SPEC 26.12)."""
    if skill == 0:
        return 0
    ps, es = st.pstat, st.estat
    px, py, pz = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    r = st.range
    inp = 0
    ax, ay, az = bot_aim(st)
    tol = az >> tol_sh if az > 0 else 0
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
    # fire. A beam when the enemy is inside TWICE its lock zone (RR_SIMVER
    # 7: so the recordings carry misses too); the alt missile once the
    # seeker has locked and the enemy is past 300 m; a flare when an enemy
    # missile chasing us is within 1,200 hu and the last flare is cold
    for n, bit in ((0, IN_FIRE1), (1, IN_FIRE2)):
        w = ps.w[n]
        fx = (w.kind & WK_FXMASK) >> WK_FXSH
        if wk(w) == WK_BEAM and fx == WK_FX_DRAW:
            # (RR_SIMVER 30) draw to the full, then loose on a target inside
            # twice the lock zone: the key held until then
            rapp = ((atab(r) * es.hit_radius) >> 5) + w.area
            if not (st.pheat[n] >= w.lead and pz > 0 and r < w.range * 128
                    and rlen(px, py, 0) * 1024 <= 2 * rapp * pz):
                inp |= bit
        elif wk(w) == WK_BEAM and fx == WK_FX_NOVA:
            if r < w.range * 128:       # (RR_SIMVER 30: all round)
                inp |= bit
        elif wk(w) == WK_BEAM and fx in (WK_FX_ARC, WK_FX_BURST):
            if r < w.range * 128 and in_arc(px, py, pz, w.lead):
                inp |= bit              # (RR_SIMVER 28: an arc or a burst's
        elif wk(w) == WK_BEAM and pz > 0 and r < w.range * 128:     # cone)
            rapp = ((atab(r) * es.hit_radius) >> 5) + w.area
            if rlen(px, py, 0) * 1024 <= 2 * rapp * pz:
                inp |= bit
        elif wk(w) == WK_BOLT and az > 0 and r < 4500:
            if max(abs(ax), abs(ay)) * 16 < az:
                inp |= bit
        elif wk(w) == WK_MSL and st.pammo[n] and st.plock >= w.area and r > 600:
            inp |= bit
    if st.pflare and not st.pfcool:
        for b in st.bolt:
            if (b.life and b.flags & FK_MSL and b.flags & FK_ENEMY
                    and not b.flags & FK_DECOY
                    and max(abs(b.pos[c] >> 8) for c in range(3)) < 1200):
                inp |= IN_FLARE
                break
    return inp


# ---------------------------------------------------------------------------
# recordings (.RRC FORMAT 2, REGULUS-SPEC 17.14; RR_SIMVER 8)
# ---------------------------------------------------------------------------
# head, 32 bytes, little-endian:
#   +0  'RRC1'      +4 format u8 = 2     +5 reserved u8 = 0
#   +6  RR_SIMVER u16                     +8 seed u16
#   +10 scenario u16 (player ship << 8 | enemy ship; enemy 0FFh: a SYSTEM
#       flight, begun with no enemy)
#   +12 start-state length u16 (1024)      +14 start-state CRC-16 u16
#   +16 tick count u32                    +20 final checkpoint CRC u16
#   +22 stream length u32 (bytes)
#   +26 the system record's length u16 (0: none, a Skirmish)
#   +28 its CRC-16 u16                    +30 reserved, zero (2 bytes)
# then the START STATE (STATE[0 .. 1024): the simulation block at 0, the NAV
# block at RRST_NAV, the rest 0), then the system record when its length is
# not 0, then the stream, one run across every mode:
#   hold u8 (1..255), input word u16      apply the input for hold ticks
#   0x00, CRC u16                         THE CHECKPOINT: checksum() (both
#                                         blocks) once the tick count reaches
#                                         a multiple of 256 - the first hold-0
#                                         record there
#   0x00, id u8, length u8, length bytes  AN EVENT: any other hold-0 record
#                                         (one at a tick that is no multiple of
#                                         256, or after that tick's
#                                         checkpoint). Phase 2 writes none
# A record never straddles a 256-tick boundary; the checkpoint follows the
# record that reaches it. The stream ends after `tick count` ticks.

RRC_MAGIC = b'RRC1'
RRC_FMT = 2
CHECK_EVERY = 256
RRC_HEAD = '<4sBBHHHHHIHIHH2s'


EVT_SPAWN = 1           # an EVENT: 11 bytes (RR_SIMVER 24; 10 before), a spawn record, into the NAV
                        # block before the next tick (what NAV's tick will
                        # write at an interception, Wave N5; a host that
                        # injects one - the tests - records it so)


EVT_SELECT = 2          # an EVENT: 1 byte, a POI, made the NAV block's
                        # selection before the next tick - THE MAP's J
                        # (REGULUS-SPEC 17.14): the choice is made in a
                        # frame, not a tick, so the stream carries it; the
                        # tick it precedes has J in its word (nv_mjump)


EVT_LANE = 3            # an EVENT: 2 bytes, db node | the lane's jump fuel
                        # << 5 (RR_SIMVER 66), db map length - a
                        # GATE's lane (REGULUS-SPEC 18.19, 18.25: the gate
                        # flown through, G6's lane), the NAV block's lane and llen
                        # before the next tick, which starts the lane (NAV's
                        # tick takes the link's RRSL_LANE and records it)


EVT_SYSREC = 4          # an EVENT: db part, then up to 254 bytes of the
                        # destination's SYSTEM RECORD (18.20): part 0 begins
                        # it; the arrival tick replaces the record with it


# RR_SIMVER 22 (REGULUS-SPEC 19.8): the player's choices that change the
# simulation, each made in a frame (no tick) and carried by the stream. The
# guest writes them from Wave H2 (5, 6), H6 (8, 9) and H7 (7); in LAYOUT 21
# there is no field for them and apply_event refuses them.
EVT_ROUTE = 5           # 1 byte: the routing (ROUTE_*), the block's proute
                        # before the next tick (P: SHL writes the link's
                        # RRSL_ROUTE, FLT's tick takes it and records this)
EVT_PSTAT = 6           # STAT22's 44 bytes: the player's stat block, then
                        # hull, shield, energy and rounds clamped to its
                        # maxima - a derivation's result (eject, a pick-up,
                        # a breach, a fitted part: rrship.derive), recorded
                        # whole so a recording never depends on the derivation
EVT_LAUNCH = 7          # 1 byte: the station's POI - rrnav.launch (19.8);
                        # applied by the hook a SYSTEM replay installs
EVT_POD = 8             # 1 byte: a loot record's index - a cargo POD born
                        # behind the ship (pod_born, 19.10)
EVT_PICK = 9            # 1 byte: an area thing's index - a pod taken INTO
                        # the hold (thing_drop), 19.10
EVT_UTIL = 10           # 1 byte (RR_SIMVER 31, REGULUS-SPEC 12.7.12): a utility
                        # slot's key (U 0, V 1) pressed - util_press, applied
                        # at the end of a tick as EVT_ROUTE (FLT's link)
EVT_REFIT = 12          # 12 bytes (RR_SIMVER 32, REGULUS-SPEC 19.18.6; 10 before
                        # RR_SIMVER 35 added the two TANKS, db jump, db sub): the
                        # SHIP RECORD's values at a LAUNCH after STN changed
                        # it (RRSL_REFIT) - dw hull, shield, energy, db the
                        # two racks, the flares, putil - set as they are,
                        # the two utim 0 (STN's
                        # LEAVE clamps them: rrship.refit_data), after the
                        # EVT_PSTAT of the derived block
EVT_TALK = 13           # 1 byte (RR_SIMVER 38, REGULUS-SPEC 20.8): a TALK's
                        # outcome - TALK_ENGAGE the holding enemy engages,
                        # TALK_LEAVE it spools and jumps away (talk_event);
                        # FLT records it from the link's RRSL_TALK (STN's)
EVT_SALVAGE = 14        # 1 byte (RR_SIMVER 39, REGULUS-SPEC 12.10.9): an area
                        # thing's index - a LOAD of a debris field salvaged
                        # INTO the hold (SCR's hold_put, outside the tick):
                        # salvage(); FLT records it from the link's RRSL_SALV
EVT_RELOAD = 11         # 3 bytes (RR_SIMVER 30, REGULUS-SPEC 12.7.11): the two
                        # mounts' racks and the flares, as FLT's link left them
                        # when a SYSTEM flight's encounter ended (reload())
EVT_PODBACK = 15        # 4 bytes (RR_SIMVER 45, REGULUS-SPEC 19.10.5): db tloot,
                        # dw tseed, db tsrc - a pod of the system's list put
                        # back in its area as the ship returns (pod_back);
                        # FLT records it from the link's RRSL_PODB (SCR's)
EVT_HURT = 16           # 2 bytes (RR_SIMVER 55, REGULUS-SPEC 12.12): db kind
                        # (HURT_HULL, HURT_SHIELD), db amount (a percent) - a
                        # TALK's damage (apply_hurt); FLT records it from the
                        # link's RRSL_HURT (STN's: the hull's byte, then the
                        # shield's), before the same tick's EVT_TALK
EVENT_HOOKS = {}        # eid -> fn(st, data): installed by rrnav's replay

POD_BACK = 120          # hu: a pod is born this far behind the ship (60 m)
POD_SPREAD = 192        # hu (RR_SIMVER 48, 19.10.5): a pod PUT BACK into thing
                        # 1 lies this far to the ship's right of thing 0's place
                        # (96 m) - two pods back in one area 64 hu (32 m) apart
                        # past their pick-up reach (trad POD_RAD << 4, 64 hu)
POD_RAD = 4             # its trad (x16 hu: TF_IN inside 64 hu, 32 m)
LOOT_KILL = 0x80        # a kill's pod's tloot (an eject's is its GROUP 1..15)
LOOT_CIVIL = 0x08       # (RR_SIMVER 58, 22.15.8) a CIVIL ship's kill pod:
                        # LOOT_KILL | LOOT_CIVIL | the tier (bit 3: free)
LOOT_FUEL = 0x40        # (RR_SIMVER 52, 19.10.7) a FUEL POD's tloot: tseed its
                        # UNITS of sub fuel - bit 6 alone, which neither an
                        # eject's group nor LOOT_KILL | tier can carry
FUEL_RULE = True        # (a red arm's switch: a fuel pod taken as cargo)
POD_DRAW = 8000         # hu: FRAME draws a pod as object 0 inside 4 km
POD_RULE = True         # (red arms' switch: no kill pod, a pod an eject)
CIVIL_LOOT = True       # (a red arm's switch: a civil kill's pod as a raider's)


def pod_born(st, group, seed=0):
    """EVT_POD (19.10, RR_SIMVER 33): THE AREA'S POD for loot GROUP `group`
    (1..15: STN's eject, rrship.eject_request) - ONE POD AN AREA: when a
    TK_POD thing with tloot == group stands, nothing changes. Else a TK_POD
    thing POD_BACK behind the player, into the first empty thing, else over
    the OLDEST (field_born's rule): T = (0, 0, -POD_BACK), tsrc 0, trad
    POD_RAD, tage 0, tseed `seed` (0 an eject's; a WORK's, RR_SIMVER 40:
    the block's seed), tloot the group, tmodel MDL_POD, trange rlen(T). No
    draw. -> the thing's index."""
    for n in range(TH_N):
        if st.thing[n].tkind == TK_POD and st.thing[n].tloot == group & 0xFF and POD_RULE:
            return n
    n = 0
    while n < TH_N and st.thing[n].tkind:
        n += 1
    if n == TH_N:
        n = 0
        for i in range(1, TH_N):
            if st.thing[i].tage > st.thing[n].tage:
                n = i
    th = Rec(THING)
    th.tkind = TK_POD
    th.tseed = seed
    th.T = [0, 0, (-POD_BACK) << 8]
    th.trad = POD_RAD
    th.tloot = group & 0xFF
    th.tmodel = MDL_POD
    th.trange = rlen(0, 0, POD_BACK)
    st.thing[n] = th
    return n


def pod_back(st, tloot, tseed, tsrc):
    """EVT_PODBACK (RR_SIMVER 45, 19.10.5): A LISTED POD PUT BACK - the area the
    ship is in holds it again (SCR's rrship.pods_sync asked, outside the tick).
    Into thing_new's thing - the first empty, else over the OLDEST (SCR asks
    only while one is empty, so nothing is displaced but by a race): a
    TK_POD where an eject's is born (T = (0, 0, -POD_BACK)), trad POD_RAD,
    tmodel MDL_POD, trange rlen(T), and the pod's own tloot, tseed and tsrc -
    so what it holds (rrship.pod_stacks) is what it held. No draw.
    SPREAD (RR_SIMVER 48; the owner on Q113, "Do slightly spread them out or
    they will look weird"): into thing 1 (thing 0 already holds something,
    the table being packed - a pod put back a frame before, a field) the pod
    lies POD_SPREAD to the right, T = (POD_SPREAD, 0, -POD_BACK) - by the
    thing's index, no draw, so two pods back in one area never coincide and
    each is picked up on its own visit (the latch re-arms between them)."""
    n = thing_new(st)
    x = POD_SPREAD if n and POD_RULE else 0
    th = Rec(THING)
    th.tkind = TK_POD
    th.tsrc = tsrc & 0xFF
    th.tseed = tseed & 0xFFFF
    th.T = [x << 8, 0, (-POD_BACK) << 8]
    th.trad = POD_RAD
    th.tloot = tloot & 0xFF
    th.tmodel = MDL_POD
    th.trange = rlen(x, 0, POD_BACK)
    st.thing[n] = th


def pod_pick(st, n):
    """EVT_PICK (19.10): the pod in thing n TAKEN (SCR asked: RRSL_PICK). A
    cargo pod is dropped (thing_drop: its stacks went into the hold outside
    the tick). A FUEL POD (RR_SIMVER 52, 19.10.7: tloot LOOT_FUEL, tseed its
    units) puts min(units, room) in the NAV block's sub tank - room = scap -
    sfuel - and THE REST STAYS IN THE POD (tseed the rest, the thing kept);
    none left, it is dropped. No draw."""
    th = st.thing[n]
    if th.tloot == LOOT_FUEL and FUEL_RULE:
        o = nvb()
        room = max(0, st.nav[o['SCAP']] - st.nav[o['SFUEL']])
        if th.tseed > room:
            st.nav[o['SFUEL']] = st.nav[o['SCAP']]
            th.tseed -= room
            return
        st.nav[o['SFUEL']] += th.tseed
    thing_drop(st, n)


def fuel_pod(st, units):
    """THE PIRATE'S FUEL POD (RR_SIMVER 52, REGULUS-SPEC 17.8.2, 19.10.7): NAV's
    AREA tick the tick after the kill (FLT's step 14 bore the debris field,
    tage 0): a pod of LOOT_FUEL holding `units` in the thing that is NOT that
    field - thing 0 when thing 1 is a TK_FIELD of tage 0, else thing 1 -
    every byte 0, then TK_POD, T and trange the field's, trad POD_RAD,
    tseed the units, tmodel MDL_POD. GUARANTEED: a cargo pod the field
    rolled is replaced, an empty thing filled, anything else displaced.
    No draw."""
    f = 1 if st.thing[1].tkind == TK_FIELD and st.thing[1].tage == 0 else 0
    fld = st.thing[f]
    th = Rec(THING)
    th.tkind = TK_POD
    th.tseed = units & 0xFF
    th.T = list(fld.T)
    th.trad = POD_RAD
    th.tloot = LOOT_FUEL
    th.trange = fld.trange
    th.tmodel = MDL_POD
    st.thing[1 - f] = th


def kill_pod(st, field):
    """A KILL'S POD (RR_SIMVER 33): a field born with TF_CARGO leaves a cargo
    pod at its centre - into the first EMPTY thing only (a standing pod, an
    eject's, is never displaced; with none empty there is no pod): T, tage,
    tseed and trange the field's, tsrc its tsrc, trad POD_RAD, tloot
    LOOT_KILL (what it holds is rrship.kill_cargo(tseed), outside the tick),
    tmodel MDL_POD. No draw."""
    if not POD_RULE:
        return
    n = 0
    while n < TH_N and st.thing[n].tkind:
        n += 1
    C(mem=2, alu=4)
    if n == TH_N:
        return
    th = Rec(THING)
    th.tkind = TK_POD
    th.tsrc = field.tsrc
    th.tseed = field.tseed
    th.T = list(field.T)
    th.trad = POD_RAD
    th.tloot = LOOT_KILL | (min(st.etier, TIER_MAX) if LAYOUT == 22 else 0)  # (RR_SIMVER 36:
    th.trange = field.trange                                   # the tier, A5)
    if CIVIL_LOOT and getattr(st, 'edisp', 0) & SPAWN_CIVIL:    # (RR_SIMVER 58, 22.15.8)
        th.tloot |= LOOT_CIVIL
    th.tmodel = MDL_POD
    st.thing[n] = th
    C(mem=20, alu=4)


def reload(st, rsv):
    """THE RACKS' REFILL (RR_SIMVER 30, REGULUS-SPEC 12.7.11; plan 10.3) -
    the guest's rule, made OUTSIDE the tick by FLT's link at the end of a
    tick (fl_link): in a SYSTEM flight with no enemy and no result, each
    mount with a rack (its record's `ammo`) short of it takes rounds from
    its RESERVE `rsv[n]` (the ship record's RRSH_RSV). -> (the EVT_RELOAD
    bytes, the reserves left) or (None, rsv) when nothing moves."""
    if (not st.flags & SF_SYS or st.flags & (SF_ENEMY | SF_CIVIL) == SF_ENEMY
            or st.result):          # (RR_SIMVER 49: a civil ship is no fight)
        return None, rsv
    rsv, moved = list(rsv), False
    am = list(st.pammo)
    for n in range(2):
        rack = st.pstat.w[n].ammo
        take = min(max(0, rack - am[n]), rsv[n])
        if take:
            am[n] += take
            rsv[n] -= take
            moved = True
    return (bytes([am[0], am[1], st.pflare]) if moved else None), rsv


def talk_event(st, v):
    """EVT_TALK (RR_SIMVER 38): with an enemy present, ENGAGE ends a hold
    (AI_APPROACH); LEAVE sends it away - AI_FLEE with LEAVE_T, so it turns,
    spools and jumps (RES_E_ESCAPED, as a runner's). FILL (RR_SIMVER 53,
    the GAS CLOUD's answer, 17.8.2): the NAV block's sub tank to its
    capacity, its fuel event (fstate) over - with or without an enemy."""
    if v == TALK_FILL:
        st.nav[nvb()['SFUEL']] = st.nav[nvb()['SCAP']]
        st.nav[nvb()['FSTATE']] = 0
        return
    if not st.flags & SF_ENEMY:
        return
    if v == TALK_ENGAGE and st.ai == AI_HOLD:
        st.ai = AI_APPROACH
    elif v == TALK_LEAVE:
        st.ai, st.ai_timer = AI_FLEE, LEAVE_T


def apply_hurt(st, kind, amount):
    """EVT_HURT (RR_SIMVER 55, REGULUS-SPEC 12.12): a TALK's damage, outside
    the fight (STN's `hurt` and `drain`, 20.15). amount, a percent, at most
    HURT_MAX. HURT_HULL: phull less amount x hull_max / 100 - but NEVER the
    last point (at least 1 is left; a hull at 0 or 1 is not touched): a talk
    is never lethal. HURT_SHIELD: pshield less amount x shield_max / 100, at
    0 at least. Another kind: nothing (R4's TRACK and JAM, reserved)."""
    a = min(amount, HURT_MAX)
    if kind == HURT_HULL:
        d = a * st.pstat.hull_max // 100
        if HURT_FLOOR:
            d = min(d, max(0, st.phull - 1))
        st.phull = max(0, st.phull - d)
    elif kind == HURT_SHIELD:
        d = a * st.pstat.shield_max // 100
        st.pshield = max(0, st.pshield - d)


def apply_stat(st, data):
    """EVT_PSTAT: the player's stat block replaced, then clamped."""
    unpack_into(st.pstat, STAT, bytes(data))
    ps = st.pstat
    st.phull = min(st.phull, ps.hull_max)
    st.pshield = min(st.pshield, ps.shield_max)
    st.penergy = min(st.penergy, ps.energy_max)
    for n in range(2):
        if ps.w[n].ammo:
            st.pammo[n] = min(st.pammo[n], ps.w[n].ammo)


def stat_bytes(rec):
    """A STAT record's bytes in the current layout."""
    buf = bytearray()
    _pack_into(buf, rec, STAT)
    return bytes(buf)


def apply_event(st, eid, data):
    if eid >= EVT_ROUTE and LAYOUT == 21:
        raise ValueError('event %d needs RR_SIMVER 22\'s layout (rrsim.LAYOUT 22)' % eid)
    if eid == EVT_ROUTE and len(data) == 1 and data[0] < ROUTE_N:
        st.proute = data[0]
    elif eid == EVT_PSTAT and len(data) == STAT_SIZE:
        apply_stat(st, data)
    elif eid == EVT_UTIL and len(data) == 1 and data[0] < 2:
        util_press(st, data[0])
    elif eid == EVT_REFIT and len(data) == 12:
        st.phull, st.pshield, st.penergy, a0, a1, st.pflare, st.putil, jf, sf = struct.unpack(
            '<HHHBBBBBB', bytes(data))
        st.pammo = [a0, a1]
        st.utim = [0, 0]
        o = nvb()               # (RR_SIMVER 35, F1) the record's TANKS, each
        st.nav[o['JFUEL']] = min(jf, st.nav[o['JCAP']])     # at most its
        st.nav[o['SFUEL']] = min(sf, st.nav[o['SCAP']])     # capacity
    elif eid == EVT_RELOAD and len(data) == 3:
        st.pammo = [data[0], data[1]]
        st.pflare = data[2]
    elif eid == EVT_TALK and len(data) == 1:
        talk_event(st, data[0])
    elif eid == EVT_HURT and len(data) == 2:
        apply_hurt(st, data[0], data[1])
    elif eid == EVT_POD and len(data) == 1:
        pod_born(st, data[0])
    elif eid == EVT_PODBACK and len(data) == 4:
        pod_back(st, data[0], data[1] | data[2] << 8, data[3])
    elif eid == EVT_PICK and len(data) == 1 and data[0] < TH_N and st.thing[data[0]].tkind == TK_POD:
        pod_pick(st, data[0])
    elif eid == EVT_SALVAGE and len(data) == 1 and data[0] & SALV_LOCAL and LAYOUT == 22:
        work(st, data[0])
    elif eid == EVT_SALVAGE and len(data) == 1 and data[0] < TH_N and LAYOUT == 22:
        salvage(st, data[0])
    elif eid in EVENT_HOOKS:
        EVENT_HOOKS[eid](st, data)
    elif eid == EVT_SPAWN and len(data) == SPAWN_N:
        o = nvb()['SPAWN']
        st.nav[o:o + SPAWN_N] = data
    elif eid == EVT_SELECT and len(data) == 1:
        st.nav[nvb()['SEL']] = data[0]
    elif eid == EVT_LANE and len(data) == 2:
        st.nav[nvb()['LANE']] = data[0] & 0x1F      # (RR_SIMVER 66, 27.3.1) the
        st.nav[nvb()['LLEN']] = data[1]             # node byte's bits 5-6 the
        st.nav[nvb()['LCOST']] = data[0] >> 5       # lane's jump fuel
    elif eid == EVT_SYSREC and len(data) >= 2:
        if data[0] == 0:
            st.lane_sys = bytearray()
        st.lane_sys += data[1:]


def record(start, inputs, scenario=0, sysrec=b'', events=None):
    """`events`: {tick index: [(id, bytes)]}, each applied before that
    tick's input and written as an EVENT record there."""
    st = start.copy()
    start_bytes = pack_start(start)
    out = bytearray()
    events = events or {}
    i = 0
    n = len(inputs)
    while i < n:
        for eid, data in events.get(i, ()):
            out += struct.pack('<BBB', 0, eid, len(data)) + bytes(data)
            apply_event(st, eid, data)
        inp = inputs[i]
        room = CHECK_EVERY - (i % CHECK_EVERY)
        hold = 1
        while (hold < 255 and hold < room and i + hold < n
               and inputs[i + hold] == inp and i + hold not in events):
            hold += 1
        out += struct.pack('<BH', hold, inp)
        for _ in range(hold):
            tick(st, inp)
        i += hold
        if i % CHECK_EVERY == 0:
            out += struct.pack('<BH', 0, checksum(st))
    head = struct.pack(RRC_HEAD, RRC_MAGIC, RRC_FMT, 0, RR_SIMVER,
                       start.seed, scenario, len(start_bytes),
                       crc16(start_bytes), n, checksum(st), len(out),
                       len(sysrec), crc16(sysrec) if sysrec else 0, bytes(2))
    assert len(head) == 32
    return head + start_bytes + bytes(sysrec) + bytes(out), st


def parse_rrc(data):
    (magic, fmt, _r, simver, seed, scen, slen, scrc, nticks, fcrc,
     strlen, ylen, ycrc, _pad) = struct.unpack_from(RRC_HEAD, data, 0)
    if magic != RRC_MAGIC or fmt != RRC_FMT:
        raise ValueError('not a format %d recording (%r, format %d)'
                         % (RRC_FMT, magic, fmt))
    sb = data[32:32 + slen]
    sy = data[32 + slen:32 + slen + ylen]
    at = 32 + slen + ylen
    stream = data[at:at + strlen]
    return dict(simver=simver, seed=seed, scenario=scen, start=sb,
                start_crc=scrc, ticks=nticks, final=fcrc, stream=stream,
                sysrec=sy, sys_crc=ycrc, head=32 + slen + ylen)


def play(data, trace=None, events=None):
    """Replays; returns (ok, message, final state). `events`: a list the
    stream's EVENT records are appended to, as (tick, id, bytes)."""
    h = parse_rrc(data)
    if h['simver'] != RR_SIMVER:
        return False, 'recorded by simulation version %d, this is %d' % (
            h['simver'], RR_SIMVER), None
    if crc16(h['start']) != h['start_crc'] or len(h['start']) != START_SIZE:
        return False, 'start state damaged', None
    if h['sysrec'] and crc16(h['sysrec']) != h['sys_crc']:
        return False, 'system record damaged', None
    if h['sysrec'] and EVT_LAUNCH not in EVENT_HOOKS:   # (17.14) a SYSTEM
        # flight ticks NAV before FLT, every tick: replayed bare, its first
        # checkpoint after NAV moves the block is a false DIVERGED (a guest
        # QUICK SKIRMISH, 18.26.5, read so on 2026-12-13). rrnav's replay
        # installs EVT_LAUNCH's hook with NAV's tick (_with_nav).
        return False, ('a SYSTEM flight (a system record in the file): '
                       'replay it with rrnav.play_system - NAV ticks too'), None
    st = unpack_start(h['start'])
    s = h['stream']
    pos = done = 0
    checks = 0
    due = False                         # a checkpoint is owed here
    while done < h['ticks'] or (pos < len(s) and s[pos] == 0):
        hold, val = struct.unpack_from('<BH', s, pos)
        pos += 3
        if hold == 0:
            if not due:                 # an EVENT: id, length, its bytes
                n = val >> 8
                ed = bytes(s[pos:pos + n])
                if events is not None:
                    events.append((done, val & 0xFF, ed))
                apply_event(st, val & 0xFF, ed)
                pos += n
                continue
            due = False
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
        due = done % CHECK_EVERY == 0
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
        for name, bit in (('p_msl', EV2_P_MSL), ('e_msl', EV2_E_MSL),
                          ('p_flare', EV2_P_FLARE), ('e_flare', EV2_E_FLARE),
                          ('msl_e', EV2_MSL_E), ('msl_p', EV2_MSL_P),
                          ('decoy', EV2_DECOY), ('fizzle', EV2_FIZZLE)):
            if st.events2 & bit:
                self.counts[name] = self.counts.get(name, 0) + 1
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
          (0, 220, 120), (255, 255, 255), (120, 120, 120)]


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
    bot = Person() if skill == 'person' else Bot(skill)     # (26.17: 'person' the PERSON)
    uev = {}
    for _ in range(ticks):
        if st.result:
            break
        for eid, data in (bot_utils(st) if skill else []):  # (RR_SIMVER 31)
            apply_event(st, eid, data)
            uev.setdefault(len(inputs), []).append((eid, data))
        inp = bot(st) | (IN_BURN if skill and bot_burn(st) else 0)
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
                           player_index(player) << 8 | enemy_byte(enemy),
                           events=uev or None)
        assert checksum(fin) == checksum(st)
        with open(out, 'wb') as f:
            f.write(data)
    return st, stats


def cruise_input(st):
    """The no-enemy bot (harness only): steer at the local object, full
    speed - it flies into it and bumps."""
    ps = st.pstat
    if not st.lkind:
        return 0
    ax, ay, az = st.L[0] >> 8, st.L[1] >> 8, st.L[2] >> 8
    inp = 0
    tol = az >> 5 if az > 0 else 0
    if az <= 0:
        inp |= IN_YAW_R if ax >= 0 else IN_YAW_L
    else:
        if ax > tol:
            inp |= IN_YAW_R
        elif ax < -tol:
            inp |= IN_YAW_L
        if ay > tol:
            inp |= IN_PITCH_UP
        elif ay < -tol:
            inp |= IN_PITCH_DN
    if st.pspeed < ps.speed_max - ps.accel:
        inp |= IN_THR_UP
    if st.tick % 97 < 3:
        inp |= IN_FIRE1             # (a beam at nothing: no target, no hit)
    return inp


SYS_SPAWN_T = 640       # system_fight: the interception's tick


def system_fight(player, enemy, seed, ticks, out=None, spawn_t=SYS_SPAWN_T, parley=None,
                 civil=None, hurt=()):
    """A SYSTEM flight (RR_SIMVER 8): no enemy - the bot flies at the
    station and bumps it - then at tick spawn_t a SPAWN event (an enemy of
    `enemy`, its AI profile, where rrnav.intercept_spawn puts a draw of the
    seed), the fight the bot flies, the encounter dissolving at its end,
    and no-enemy flight again to `ticks`. -> (state, the inputs).
    civil (RR_SIMVER 49, REGULUS-SPEC 22.15): (fights, fire_t) - the spawn is
    CIVIL (SPAWN_FIGHTS with fights), CIV_X abeam and CIV_Z ahead; the bot
    cruises past it and opens fire at tick fire_t (None: never).
    hurt (RR_SIMVER 55, REGULUS-SPEC 12.12): ((t, kind, amount) ...) - an
    EVT_HURT at spawn_t + t, before that tick's parley EVT_TALK (FLT's link
    takes RRSL_HURT first: an ambush meets a ship already hurt)."""
    import rrnav
    st = new_system(player, seed)
    start = st.copy()
    en = SHIP_NAMES.index(enemy)
    r3 = (seed * 149 + 71) & 255
    prof = ENEMY_SHIPS[enemy]['profile'] | (SPAWN_PARLEY if parley else 0)
    pos = rrnav.intercept_spawn(r3)
    if civil:
        prof = SPAWN_CIVIL | (SPAWN_FIGHTS if civil[0] else 2)
        pos = (rrnav.CIV_X, 0, rrnav.CIV_Z)
    rec = struct.pack(SPAWN_FMT, 1, en, prof, 0,
                      *pos, rrnav.pilot_for(0, 0))
    events = {spawn_t: [(EVT_SPAWN, rec)]}
    for t, kind, amount in hurt:        # (RR_SIMVER 55) a talk's hurt
        events.setdefault(spawn_t + t, []).append((EVT_HURT, bytes([kind, amount])))
    if parley and parley[1]:            # (RR_SIMVER 38) the talk's outcome,
        events.setdefault(spawn_t + parley[0], []).append(      # (t, v)
            (EVT_TALK, bytes([parley[1]])))
    bot = Bot(1)
    inputs = []
    for i in range(ticks):
        if st.result == RES_LOST:
            break
        for eid, data in events.get(i, ()):
            apply_event(st, eid, data)
        fire = civil and civil[1] is not None and i >= civil[1]
        inp = (bot(st) if st.flags & SF_ENEMY and st.ai != AI_HOLD   # (a parley:
               and (not st.flags & SF_CIVIL or fire)    # the player waits for
               else cruise_input(st))   # the talk; a civil ship is no target)
        tick(st, inp)
        inputs.append(inp)
    if out:
        data, fin = record(start, inputs, player_index(player) << 8 | 0xFF,
                           events=events)
        assert checksum(fin) == checksum(st)
        with open(out, 'wb') as f:
            f.write(data)
    return st, inputs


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
    lines.append('  missiles: player %d (hit %d), enemy %d (hit %d); flares: '
                 'player %d, enemy %d; decoyed %d, fizzled %d' % tuple(
                     c.get(k, 0) for k in ('p_msl', 'msl_e', 'e_msl', 'msl_p',
                                           'p_flare', 'e_flare', 'decoy',
                                           'fizzle')))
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

def basis_err(st, w=False):
    worst = 0.0
    vs = [st.WX, st.WY, st.WZ] if w else [st.X, st.Y, st.Z]
    for v in vs:
        L = math.sqrt(sum(c * c for c in v)) / 16384
        worst = max(worst, abs(L - 1))
    X, Y, Z = ([c / 16384 for c in v] for v in vs)
    ortho = max(abs(sum(a * b for a, b in zip(X, Y))),
                abs(sum(a * b for a, b in zip(Y, Z))),
                abs(sum(a * b for a, b in zip(X, Z))))
    return worst, ortho


def drift(ticks=100000, quiet=False):
    """Constant turning on all three axes, player and enemy, no motion."""
    global STRICT
    STRICT = True
    res = []
    for pl in HOST_SHIPS:
        st = new_state(pl, 'fighter', 3)
        st.flags |= 1
        st.pspeed = st.espeed = st.ewant = 0
        st.P = [300 << 8, -1200 << 8, 2500 << 8]
        st.tpitch, st.tyaw = 1, -1
        inp = IN_PITCH_UP | IN_YAW_R | IN_ROLL_L
        worst = ortho = wworst = wortho = 0.0
        r0 = math.sqrt(sum((c / 256) ** 2 for c in st.P))
        rdev = 0.0
        for n in range(ticks):
            tick(st, inp)
            if (n & 63) == 40:
                w, o = basis_err(st)
                worst, ortho = max(worst, w), max(ortho, o)
                w, o = basis_err(st, True)
                wworst, wortho = max(wworst, w), max(wortho, o)
                rr = math.sqrt(sum((c / 256) ** 2 for c in st.P))
                rdev = max(rdev, abs(rr - r0) / r0)
        res.append((pl, worst, ortho, rdev, wworst, wortho))
        if not quiet:
            print('%-8s %d ticks: worst |len-1| %.4f%%, worst |dot| %.5f, '
                  'enemy range drift %.3f%%; W: |len-1| %.4f%%, |dot| %.5f'
                  % (pl, ticks, worst * 100, ortho, rdev * 100, wworst * 100,
                     wortho))
    STRICT = False
    return res


def extremes(quiet=False):
    """Overflow probes: far, fast, every direction; STRICT raises."""
    global STRICT
    STRICT = True
    n = 0
    for pl in HOST_SHIPS:
        for en in SHIP_NAMES[:ENEMY_N]:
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
    for pl in HOST_SHIPS:
        for en in SHIP_NAMES[:ENEMY_N]:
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


OPS_SLOTS = {           # the worst case's four live slots (RR_SIMVER 7)
    'bolts': (0, 1, 0, 1),                      # four bolts, as before
    'missiles': (FK_MSL, FK_MSL | FK_ENEMY, FK_MSL, FK_MSL | FK_ENEMY),
    'mixed': (0, FK_ENEMY, FK_MSL, FK_MSL | FK_ENEMY),
}


def _ops_slots(st, kinds):
    """Four live slots that never expire, far from anything; re-placed every
    tick so a missile keeps steering and never arrives."""
    for n, b in enumerate(st.bolt):
        b.pos = [(n * 500 - 1200) << 8, 900 << 8, (1500 + n * 100) << 8]
        b.vel = [300, -200, 9000]
        b.life = 100
        b.flags = kinds[n]
        b.dmg = 10


def _ops_run(player, enemy, kinds, inp, ticks=240):
    """One worst-case run: -> {phase: [(cycles, snap, tick)]}."""
    st = new_state(player, enemy, 5)
    st.flags &= ~SF_FROZEN & 0xFF
    st.P = [400 << 8, 300 << 8, 3000 << 8]
    st.pstat.turn_rate = 255
    st.estat.turn_duty = 0xFF
    per = {}
    for n in range(ticks):
        st.tpitch, st.tyaw = 1, 1
        _ops_slots(st, kinds)
        ph = st.ph
        OPS.reset()
        tick(st, inp)
        st.result = 0
        per.setdefault(ph, []).append((OPS.cycles(), OPS.snap(), n))
    return per


def ops_report(quiet=False):
    """Worst case: all three axes turning, four slots live (four bolts,
    four missiles, or two of each), the enemy turning and deciding, both
    mounts and the flare key held - for EVERY pair of ships (the player's
    shift turn_k and mounts, the enemy's turrets and seekers decide it), so
    the worst quoted is the worst there is, and named: the pair, the slots,
    the phase and the tick. Prints per-tick cycles by phase for that pair
    and slot mix, the worst of each pair, and the components."""
    global OPS
    OPS = Ops()
    inp = (IN_PITCH_UP | IN_YAW_R | IN_ROLL_L | IN_FIRE1 | IN_FIRE2
           | IN_FLARE)
    lines = ['worst case: one player axis turning every tick (all three held),'
             ' the enemy turning and deciding, 4 live slots, both mounts and'
             ' the flare key held; every pair of ships']
    worst, wname, wper = 0, None, None
    pairs = []
    for pl in HOST_SHIPS:
        for en in SHIP_NAMES[:ENEMY_N]:
            pw = (0,)
            for label, kinds in OPS_SLOTS.items():
                per = _ops_run(pl, en, kinds, inp)
                for ph, rs in per.items():
                    for c, sn, n in rs:
                        if c > pw[0]:
                            pw = (c, label, ph, n)
                        if c > worst:
                            worst, wname, wper = c, (pl, en, label, ph, n), per
            pairs.append((pl, en) + pw)
    pl, en, label, wph, wn = wname
    lines.append('the worst pair: %s v %s, %s:' % (pl, en, label))
    for ph in sorted(wper):
        cs = [c for c, _, _ in wper[ph]]
        mx = max(wper[ph])
        lines.append('  phase %d: mean %6d, max %6d cycles  (mem %d alu %d '
                     'shift-bits %d shifts %d imul %d)' % (
                         ph, sum(cs) // len(cs), mx[0], *mx[1]))
    lines.append('each pair\'s worst:')
    for p_, e_, c, lb, ph, n in pairs:
        lines.append('  %-8s v %-8s %6d  (%s, phase %d)' % (p_, e_, c, lb, ph))
    lines.append('worst tick %d cycles: %s v %s, %s, phase %d (tick %d of the '
                 'run) - an estimate: MartyPC measures (REGULUS-SPEC 12.5)'
                 % (worst, pl, en, label, wph, wn))
    # the components, for the report
    for label, inp2, nb in (('no input, no bolts', 0, 0),
                            ('no input, 4 bolts', 0, 4),
                            ('turning, no bolts', inp & 0x3F, 0)):
        st2 = new_state('fighter', 'gunship', 5)
        st2.P = [400 << 8, 300 << 8, 3000 << 8]
        st2.pstat.turn_rate, st2.estat.turn_duty = 255, 0xFF
        w2 = tot = 0
        for n in range(240):
            st2.tpitch = st2.tyaw = 1
            if nb:
                _ops_slots(st2, OPS_SLOTS['bolts'])
            OPS.reset()
            tick(st2, inp2)
            st2.result = 0
            w2 = max(w2, OPS.cycles())
            tot += OPS.cycles()
        lines.append('  %-20s mean %6d, worst %6d' % (label, tot // 240, w2))
    # RR_SIMVER 8: NO-ENEMY FLIGHT, the station 2.5 km ahead (12.8)
    for label, inp2, nb in (('no enemy, no input', 0, 0),
                            ('no enemy, turning', inp & 0x3F, 0),
                            ('no enemy, worst', inp, 4)):
        st2 = new_system('fighter', 5)
        st2.pstat.turn_rate = 255
        st2.L = [0, 0, 5000 << 8]
        w2 = tot = 0
        for n in range(240):
            if nb:
                _ops_slots(st2, (0, 0, 0, 0))
            OPS.reset()
            tick(st2, inp2)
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
    check(STATE_SIZE <= RRST_NAV, 'state block %d bytes, under the NAV '
          'block at %d' % (STATE_SIZE, RRST_NAV))
    # layout round trip
    st = new_state('raider', 'fighter', 99)
    for _ in range(500):
        tick(st, bot_input(st))
    b = pack(st)
    st2 = unpack_into(Rec(STATE), STATE, b)
    check(pack(st2) == b, 'pack/unpack round trip')
    # THE SPLIT (RR_SIMVER 27): worked hits, each by hand from the rule -
    # (enemy shield, hull, armour; dmg, pierce, split) -> (shield, hull, event)
    for (sh, hu, ar, dm, pi, sp), want in (
            ((100, 200, 0, 22, 0, 0x4D), (67, 200, EV_E_SHIELD)),   # SERPENTINE: 22 x 12/8
            ((10, 200, 0, 22, 0, 0x4D), (0, 191, EV_E_HULL)),       # (264 - 80) x 5 / 96
            ((0, 200, 0, 22, 0, 0x4D), (0, 187, EV_E_HULL)),        # 22 x 5 >> 3
            ((100, 200, 0, 120, 0, 0xC4), (40, 200, EV_E_SHIELD)),  # ROOK: 120 x 4/8
            ((40, 200, 64, 120, 128, 0xC4), (0, 140, EV_E_HULL)),   # (480-320) x 12/32, pierced
            ((30, 200, 0, 30, 0, 0x78), (0, 200, EV_E_HULL)),       # PALL: the hull x0
            ((0, 200, 51, 18, 0, 0), (0, 185, EV_E_HULL)),          # split 0: as it was
            ((5, 200, 0, 1, 0, 0xE2), (5, 200, EV_E_SHIELD))):      # 1 x 6 >> 3 = 0 held
        t = new_state('fighter', 'gunship', 1)
        t.eshield, t.ehull, t.estat.armour = sh, hu, ar
        e = damage(t, 1, dm, pi, sp)
        check((t.eshield, t.ehull, e) == want, 'split %02X: %d on %d/%d -> %r, not %r' % (
            sp, dm, sh, hu, (t.eshield, t.ehull, e), want))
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
        if len(bad) > 700:              # (RR_SIMVER 67: ticks 300-323, a
            # checkpoint at 512 behind them - the gunship's fight ends at 727,
            # before the 768 that a flip at 600 needed)
            for k in range(300, 324):     # eight cycles: every duty bit
                bad[k] ^= IN_PITCH_UP | IN_YAW_R | IN_ROLL_R
            data2, _ = record(st0, bad)
            # graft the original's checkpoints onto the altered stream
            # by replaying the altered stream against original CRCs
            h = parse_rrc(data)
            h2 = parse_rrc(data2)
            mixed = data2[:h2['head']] + h2['stream']
            # rewrite checkpoints in mixed from the original
            orig_cks = [h['stream'][i + 1:i + 3] for i in range(0, len(h['stream']), 3)
                        if h['stream'][i] == 0]
            s = bytearray(h2['stream'])
            k = 0
            for i in range(0, len(s), 3):
                if s[i] == 0 and k < len(orig_cks):
                    s[i + 1:i + 3] = orig_cks[k]
                    k += 1
            mixed = data2[:h2['head']] + bytes(s)
            good2, msg2, _ = play(mixed)
            check(not good2 and '256..511' in msg2,
                  'divergence window reported: %s' % msg2)
    # RR_SIMVER 8: a system flight - no enemy, the station bumped, a spawn
    # by EVENT, the fight, the encounter dissolved - records and replays,
    # and a skirmish's setup is the spawn path's
    st, ins = system_fight('raider', 'fighter', 3, 2600)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        fn = os.path.join(tmp, 's.rrc')
        system_fight('raider', 'fighter', 3, 2600, out=fn)
        evs = []
        good, msg, fin = play(open(fn, 'rb').read(), events=evs)
    check(good and len(evs) == 1 and evs[0][0] == SYS_SPAWN_T,
          'system flight replay: %s, events %r' % (msg, evs))
    a = new_state('gunship', 'raider', 9)
    b = _new_player('gunship', 9)
    d = draw(b)
    spawn_enemy(b, 2, ENEMY_SHIPS['raider']['profile'],
                ((d - 128) * 12, ((d & 15) - 8) * 40, 4000))
    check(pack(a) == pack(b), 'a skirmish is the spawn path')
    # (REGULUS-SPEC 18.26.5.1) QUICK SKIRMISH's PLAYER TIER: new_system's
    # ptier flies exactly what FLT's fl_shipin makes of the record SHL leaves
    # in the skirmish's RUN block (rrgal.ship_derive + ship_apply of
    # rrship.skirm_run), every class and grade - and RED ARM: the record's
    # JINK dropped (player_stat blind to it) parts grade SKIRM_JINK (5 since
    # 12.7.5.3's five grades)
    import rrship as _RS
    import rrgal as _G
    if LAYOUT == 22:
        def skirm_ok(jink=True):
            for k in range(_RS.CLASS_N):
                fresh = pack(new_system(k, kind=0))
                for g in range(_RS.SKIRM_TIER_MAX + 1):
                  for gun in [0] + _RS.skirm_gunsel(k):     # (18.26.5.1's GUN)
                    run = bytearray(_RS.skirm_run(k, g, _G.run_at(_G.RUN_SAVED), gun))
                    if not jink:            # (the red arm: no JINK in the block)
                        run[_RS.run3_at('run_perks') + _RS.PK_JINK // 8] = 0
                    run = bytes(run)
                    want = _G.ship_apply(_G.ship_derive(fresh, run, k), run, k)
                    if pack(new_system(k, kind=0, ptier=g, pgun=gun)) != want[:STATE_SIZE]:
                        return 'class %d grade %d' % (k, g)
            return None
        bad = skirm_ok()
        check(bad is None, 'the PLAYER TIER: new_system(ptier) is fl_shipin of skirm_run (%s)'
              % bad)
        bad = skirm_ok(jink=False)
        check(bad is not None and bad.endswith('grade %d' % _RS.SKIRM_JINK),
              'red arm: the PLAYER TIER\'s JINK left out of the block was not caught (%s)' % bad)
    st = new_system('fighter', 1)
    for _ in range(300):
        e = tick(st, IN_THR_UP | IN_FIRE1 | IN_FLARE)
    check(not st.flags & SF_ENEMY and st.result == 0 and st.L[2] >> 8 < 3000,
          'no-enemy flight flies: L.z %d' % (st.L[2] >> 8))
    # the thrust rule (RR_SIMVER 9): a hold stops at 0 and is spent; a new
    # press goes on; both ways, with a remainder and without
    st = new_system('fighter', 1, kind=0)
    U, D = IN_THR_UP, IN_THR_DN
    acc, rev = st.pstat.accel, st.pstat.rev_max

    def fly(inp, n):
        got = []
        for _ in range(n):
            tick(st, inp)
            got.append(st.pspeed)
        return got
    st.pspeed = 100                     # 100 - 3 * 48 passes 0: stops AT 0
    g = fly(D, 40)
    check(g[:3] == [52, 4, 0] and set(g[2:]) == {0} and st.thold == D,
          'reverse held from 100: %r, thold %02X' % (g[:5], st.thold))
    g = fly(D | IN_YAW_L, 10)           # another key beside it: still held
    check(set(g) == {0}, 'a held reverse stays stopped: %r' % g)
    g = fly(0, 3)
    check(set(g) == {0} and st.thold == 0, 'released: %r' % g)
    g = fly(D, 30)                      # the new press: at once, to -rev_max
    check(g[0] == -acc and g[-1] == -rev and st.thold == 0,
          'a new press reverses: %r' % g[:3])
    g = fly(U, 40)                      # ...and forward stops at 0 the same
    check(0 in g and set(g[g.index(0):]) == {0} and st.thold == U
          and min(g) < 0 and max(g) == 0, 'forward held from reverse: %r' % g)
    g = fly(U | D, 3) + fly(U, 3)       # both: nothing, the latch waits
    check(set(g) == {0} and st.thold == U, 'both keys, then up still held')
    g = fly(D, 2)                       # the other key alone goes its way
    check(g == [-acc, -2 * acc] and st.thold == 0, 'the other key: %r' % g)
    st.pspeed = 2 * acc                 # an exact landing on 0 is a stop too
    g = fly(D, 4)
    check(g == [acc, 0, 0, 0] and st.thold == D, 'an exact 0: %r' % g)
    st.thold = 0                        # a stop with no latch (a bump's)
    g = fly(D, 2)
    check(g == [-acc, -2 * acc], 'no latch from a standing stop: %r' % g)
    st.pspeed = 3 * acc                 # let go on the way down: it keeps it
    g = fly(D, 1) + fly(0, 5)
    check(set(g) == {2 * acc}, 'a release keeps the speed: %r' % g)
    d = drift(20000, quiet=True)
    for pl, w_, o, rd, ww, wo in d:
        check(w_ < 0.01 and o < 0.01 and ww < 0.01 and wo < 0.01,
              'drift %s %.4f %.4f; W %.4f %.4f' % (pl, w_, o, ww, wo))
    # a debris field turns with the ROLL only (12.10.7, 2026-12-07); the old
    # rule (the world's up at the view's centre) is the red arm
    nv, nw = field_holds()
    print('field_holds: %d views, worst %.2f degrees past the holonomy' % (nv, nw))
    try:
        field_holds(red=True)
    except AssertionError:
        pass
    else:
        check(False, 'field_holds cannot fail: the old roll passed it')
    extremes(quiet=True)
    wc = ops_report(quiet=True)
    print('worst-case tick estimate: %d cycles' % wc)
    print('state block: %d bytes; stat block %d bytes' % (STATE_SIZE, STAT_SIZE))
    # RR_SIMVER 22 (REGULUS-SPEC 19.2): the two layouts fly today's ships
    # identically, and layout 22's own rules hold
    for msg in layout_selfcheck():
        check(False, msg)
    for msg in civil_selfcheck():
        bad.append(msg)
    for msg in parley_selfcheck():
        check(False, msg)
    for msg in hurt_selfcheck():
        check(False, msg)
    for msg in flee_selfcheck():
        check(False, msg)
    # (RR_SIMVER 75, 26.16's 2026-12-14 note) the player's pitch is x1.25
    # its yaw, exactly, over the cycle count's 256 - and PITCH_MASK 1 (74's
    # x1.5) fails it: the red arm
    global PITCH_MASK
    from fractions import Fraction
    pr = pitch_ratio()
    check(pr == Fraction(5, 4), 'the player\'s pitch x%s its yaw, not x1.25' % pr)
    keep, PITCH_MASK = PITCH_MASK, 1
    try:
        pr = pitch_ratio()
    finally:
        PITCH_MASK = keep
    check(pr == Fraction(3, 2), 'RED ARM: PITCH_MASK 1 pitches x%s, not x1.5' % pr)
    for msg in person_selfcheck():      # (26.17) THE PERSON's promises
        check(False, msg)
    print('selfcheck', 'OK' if ok else 'FAILED')
    return ok


def _common_fields(st):
    """{name: value} of every scalar of the block but the stat blocks and
    the spare/routing byte - what the two layouts share."""
    b = pack(st)
    out = {}
    for off, nm, kind in _walk(STATE):
        if nm.startswith(('pstat.', 'estat.')) or nm in ('espare2', 'proute'):
            continue
        if kind == 'p24':
            v = b[off] | b[off + 1] << 8 | b[off + 2] << 16
        else:
            v = struct.unpack_from('<' + FMT[kind], b, off)[0]
        out[nm] = v
    return out


def _fly(layout, pl, en, seed, n):
    keep = LAYOUT
    use_layout(layout)
    try:
        st = new_state(pl, en, seed)
        trail = []
        for _ in range(n):
            if st.result:
                break
            tick(st, bot_input(st))
            trail.append(_common_fields(st))
        return trail
    finally:
        use_layout(keep)


def hurt_selfcheck():
    """(RR_SIMVER 55, REGULUS-SPEC 12.12) EVT_HURT: a hull hurt by any amount
    keeps at least 1 (never lethal), a shield drained stops at 0, the amount
    is held at HURT_MAX, another kind does nothing; RED ARM: with the floor
    taken out (HURT_FLOOR) a 100% hurt leaves the hull at 0 - the rule
    bites. -> [what is wrong]"""
    global HURT_FLOOR
    bad = []
    st = new_system('wren', 1)
    hm, sm = st.pstat.hull_max, st.pstat.shield_max
    for h0 in (0, 1, 2, hm // 3, hm):
        for a in (1, 10, 30, 99, 100, 101, 255):
            st.phull = h0
            apply_event(st, EVT_HURT, bytes([HURT_HULL, a]))
            want = h0 - min(min(a, HURT_MAX) * hm // 100, max(0, h0 - 1))
            if st.phull != want or (h0 and st.phull < 1):
                bad.append('hurt: hull %d by %d%% -> %d, not %d' % (h0, a, st.phull, want))
            st.pshield = sm
            apply_event(st, EVT_HURT, bytes([HURT_SHIELD, a]))
            if st.pshield != max(0, sm - min(a, HURT_MAX) * sm // 100):
                bad.append('drain: shield %d by %d%% -> %d' % (sm, a, st.pshield))
    st.phull, st.pshield = hm, sm
    apply_event(st, EVT_HURT, bytes([3, 50]))
    if (st.phull, st.pshield) != (hm, sm):
        bad.append('hurt: kind 3 moved the ship (R4 reserves it)')
    keep = HURT_FLOOR
    HURT_FLOOR = False
    try:
        st.phull = hm
        apply_hurt(st, HURT_HULL, 100)
        if st.phull != 0:
            bad.append('hurt red arm: the floor taken out still left %d' % st.phull)
    finally:
        HURT_FLOOR = keep
    return bad


def _runner(r, hull, ai=AI_FLEE, timer=0, flags=SF_ENEMY, disp=2):
    """A raider (the profile that flees) dead ahead of a fighter at `r` hu,
    its hull `hull`, its AI `ai` with `timer` - decide's inputs, by hand."""
    st = new_state('fighter', 'raider', 1)
    st.P = [0, 0, r << 8]
    st.range = r
    st.ehull, st.ai, st.ai_timer = hull, ai, timer
    st.flags, st.edisp = flags, disp
    st.epress = 255                     # (RR_SIMVER 61: PRESSED, 26.3)
    return st


def flee_selfcheck():
    """(RR_SIMVER 58, REGULUS-SPEC 17.8.4) THE RUNNER: the raider profile
    flees below a QUARTER of its hull (not at it, not at half); a runner
    whose drive is charged (ai_timer 0) does NOT jump while the player is
    inside ESCAPE_HU - a chase at a fixed 1 km for 600 decisions - and its
    countdown is PAUSED there, not reset; at ESCAPE_HU it jumps; a PEACEFUL
    leave (TALK_LEAVE, a pirate's or a civil's) is not held; a provoked
    civil is, fighting back or not, at any hull (RR_SIMVER 86); RED ARM: with the hold off
    (FLEE_HOLD) the 1 km chase ends in a jump - the rule bites. -> [what is
    wrong]"""
    global FLEE_HOLD
    bad = []
    pr = PROFILES[2]
    flees = [i for i, p in enumerate(PROFILES) if p['flee_shift']]
    if flees != [2] or pr['flee_shift'] != 2:
        bad.append('flee: the profiles that flee %r, the raider\'s flee_shift %d (want [2], 2: '
                   'a quarter)' % (flees, pr['flee_shift']))
    hm = _runner(9000, 1).estat.hull_max    # (62: the tier-0 row's hull)
    for hull, want in ((hm >> 1, False), ((hm >> 1) - 1, False), (hm >> 2, False),
                       ((hm >> 2) - 1, True), (1, True)):
        st = _runner(9000, hull, AI_APPROACH)     # (outside: its first decision counts)
        decide(st)
        if (st.ai == AI_FLEE) != want or (want and st.ai_timer != pr['jump_t'] - 1):
            bad.append('flee: the raider at hull %d of %d -> AI %s timer %d (want %s)'
                       % (hull, hm, AI_NAMES[st.ai], st.ai_timer, 'FLEE' if want else 'no FLEE'))
    low = (hm >> 2) - 1
    # (RR_SIMVER 61, REGULUS-SPEC 26.3) the line reads the RESOLVE: under it
    # (pressure 0) the raider stays, past it it flees; AIT_RULE off, today's
    st = _runner(9000, 1, AI_APPROACH)
    st.epress = 0
    decide(st)
    if st.ai == AI_FLEE:
        bad.append('flee: the raider at hull 1, under its resolve, fled (26.3: it stays)')
    global AIT_RULE
    AIT_RULE = False
    try:
        st = _runner(9000, 1, AI_APPROACH)
        st.epress = 0
        decide(st)
        if st.ai != AI_FLEE:
            bad.append('flee: AIT_RULE off, the raider at hull 1 did not flee (RR_SIMVER 60\'s)')
    finally:
        AIT_RULE = True

    def chase(st, n, r=2000):
        for i in range(n):
            st.P, st.range = [0, 0, r << 8], r
            decide(st)
            if st.result:
                return i
        return None
    st = _runner(2000, low)
    j = chase(st, 600)
    if j is not None:
        bad.append('flee: a charged runner jumped at 1 km (decision %d) - inside ESCAPE_HU' % j)
    st = _runner(2000, low, timer=7)
    chase(st, 300)
    if st.ai_timer != 7 or st.result:
        bad.append('flee: held at 1 km the countdown went 7 -> %d (paused, not reset)' % st.ai_timer)
    j = chase(st, 20, ESCAPE_HU)
    if j != 7:
        bad.append('flee: at ESCAPE_HU the held runner (7 to go) jumped at decision %r, not 7' % (j,))
    if chase(_runner(2000, low), 1, ESCAPE_HU - 1) is not None:
        bad.append('flee: a runner jumped at ESCAPE_HU - 1')
    st = _runner(2000, hm, AI_HOLD, PARLEY_T)
    talk_event(st, TALK_LEAVE)
    if chase(st, LEAVE_T + 2) != LEAVE_T:
        bad.append('flee: a pirate told to LEAVE is held at 1 km (a peaceful leave is not)')
    for hull in (low, hm):                      # (RR_SIMVER 86, 17.8.4.1)
        st = _runner(2000, hull, flags=SF_ENEMY | SF_PROV, disp=SPAWN_CIVIL | 2, timer=LEAVE_T)
        if chase(st, 600) is not None:
            bad.append('flee: a provoked civil that does not fight (hull %d) jumped at 1 km' % hull)
        if chase(st, LEAVE_T + 2, ESCAPE_HU) != LEAVE_T:
            bad.append('flee: a provoked civil held at 1 km did not jump LEAVE_T past ESCAPE_HU')
    st = _runner(2000, hm, flags=SF_ENEMY, disp=SPAWN_CIVIL | 2, timer=LEAVE_T)
    st.flags |= SF_PROV                         # (NAV records the fact and clears
    chase(st, 1)                                # SF_PROV: held all the same)
    st.flags &= ~SF_PROV & 0xFF
    if chase(st, 600) is not None:
        bad.append('flee: a provoked civil jumped at 1 km once NAV cleared SF_PROV')
    st = _runner(2000, hm, AI_CIVIL, flags=SF_ENEMY | SF_CIVIL, disp=SPAWN_CIVIL | 2)
    talk_event(st, TALK_LEAVE)
    if chase(st, LEAVE_T + 2) != LEAVE_T:
        bad.append('flee: a civil ship told to LEAVE is held at 1 km (a peaceful leave is not)')
    st = _runner(2000, low, flags=SF_ENEMY | SF_PROV, disp=SPAWN_CIVIL | SPAWN_FIGHTS)
    if chase(st, 600) is not None:
        bad.append('flee: a provoked civil that fought, now running, jumped at 1 km')
    FLEE_HOLD = False
    try:
        if chase(_runner(2000, low), 600) is None:
            bad.append('flee red arm: with the hold off the 1 km runner still did not jump')
    finally:
        FLEE_HOLD = True
    return bad


def _person_fight(pilot, fit='WREN', row='raider', tier=3, seed=1, n=2400, each=None):
    """(26.17) A Skirmish's fight flown by `pilot` (a callable) for `n` ticks
    -> [(tick, input word, state BEFORE the tick)] when `each` (a fn of the
    state) is None, else each(st) every tick."""
    st = _new_player(bal_fit(fit), seed)
    d = draw(st)
    spawn_record(st, SHIP_NAMES.index(row), ENEMY_SHIPS[row]['profile'],
                 ((d - 128) * 12, ((d & 15) - 8) * 40, 4000), 0, tier)
    take_spawn(st)
    out = []
    while st.tick < n and not st.result:
        if each:
            each(st)
        w = pilot(st)
        out.append((st.tick, w, _person_seen(st)))
        tick(st, w)
    return out


def _person_seen(st):
    """-> (yaw, pitch, yaw angle, pitch angle): the enemy ON THE SHIP on that
    axis as the glass shows it (on screen and inside ship_ext), each True /
    False, and its angle on the glass (error << PERSON_ASH // z; None off
    the screen)."""
    if not st.flags & SF_ENEMY or on_screen(st) != 2:
        return (False, False, None, None)
    x, y, z = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    ext = ship_ext(rlen(x, y, z) // 20 * 20, st.estat.hit_radius, z)
    z = max(1, z)
    return (abs(x) <= ext, abs(y) <= ext, (x << PERSON_ASH) // z, (y << PERSON_ASH) // z)


def person_presses(log):
    """-> [(tick, axis 0 yaw / 1 pitch, rest ticks before it, seen on the ship
    over the whole reaction window before it, the ship SEEN drifting the
    press's way inside that window (26.17.2))] for every turn press made from
    REST (the axis' key up) in a _person_fight log."""
    out = []
    lo = PERSON_REACT + PERSON_JIT
    for a, (bits, ax) in enumerate(((IN_YAW_L | IN_YAW_R, 0), (IN_PITCH_UP | IN_PITCH_DN, 1))):
        last = None
        pos = IN_YAW_R if a == 0 else IN_PITCH_UP
        for i in range(1, len(log)):
            p, w = log[i - 1][1] & bits, log[i][1] & bits
            if p == w:
                continue
            if not p and i > lo:
                on = all(log[j][2][ax] for j in range(i - lo, i - PERSON_REACT + 1))
                d = 1 if w & pos else -1
                drift = False
                for j in range(max(PERSON_DRIFT, i - lo), i - PERSON_REACT + 1):
                    g0, g1 = log[j - PERSON_DRIFT][2][2 + ax], log[j][2][2 + ax]
                    if g0 is not None and g1 is not None and (g1 - g0) * d > 0:
                        drift = True
                out.append((log[i][0], a, log[i][0] - (last or 0), on, drift))
            last = log[i][0]
    return out


def person_selfcheck():
    """(REGULUS-SPEC 26.17) THE PERSON's three promises, each with its red
    arm: its keys move no faster than a person's (no turn key changes inside
    min(PERSON_HOLD, PERSON_GAP) ticks of the last; RED: a Person with no
    reaction, hold or rest does); it never RE-AIMS on a ship sitting still
    (a turn press from rest after a whole reaction window of the enemy seen
    on the ship on that axis is ANTICIPATION, 26.17.2: the ship seen
    drifting the press's way inside that window - and with no anticipation
    there is none; RED: the BOT re-aims on still ships); off the screen it
    knows only the scanner (its percept and its wants unchanged by the
    enemy's true heading and speed; RED: PERSON_OMNI, fed them, changes);
    and its anticipation reads only the glass (unchanged by the true
    heading and speed on the screen; RED: the 'truth' source changes)."""
    import copy
    bad = []
    logs = [_person_fight(Person(), seed=s) for s in (1, 2)]
    pr = [p for g in logs for p in person_presses(g)]
    gaps = []
    for g in logs:
        for bits in (IN_YAW_L | IN_YAW_R, IN_PITCH_UP | IN_PITCH_DN):
            at = None
            for t, w, _s in g:
                if at is None or w & bits != at[1]:
                    if at is not None:
                        gaps.append(t - at[0])
                    at = (t, w & bits)
    if not gaps or min(gaps) < min(PERSON_HOLD, PERSON_GAP):
        bad.append('person: a turn key changed %s ticks after the last (at least %d)'
                   % (min(gaps or [0]), min(PERSON_HOLD, PERSON_GAP)))
    fast = _person_fight(Person(react=0, jit=0, hold=0, gap=0), seed=1)
    fg = [b[0] - a[0] for a, b in zip(fast, fast[1:]) if (a[1] ^ b[1]) & STEER_KEYS]
    if not fg or min(fg) >= min(PERSON_HOLD, PERSON_GAP):
        bad.append('person RED ARM: no reaction, hold or rest still keeps the keys slow')
    # (26.17.2) a press with the ship still on it is ANTICIPATION: the ship
    # seen drifting that way - never a re-aim on a ship sitting still
    if not pr or any(on and not dr for _t, _a, _r, on, dr in pr):
        bad.append('person: %d of %d presses re-aimed with the enemy ON the ship and not '
                   'seen drifting that way' % (sum(on and not dr for _t, _a, _r, on, dr in pr),
                                               len(pr)))
    if not any(on for _t, _a, _r, on, _d in pr):
        bad.append('person: no press anticipates the ship leaving the reticle (26.17.2)')
    still = [p for g in (_person_fight(Person(antic=0), seed=s) for s in (1, 2))
             for p in person_presses(g)]
    if any(on for _t, _a, _r, on, _d in still):
        bad.append('person: with no anticipation it still presses on the ship')
    bp = person_presses(_person_fight(Bot(1), seed=1))
    if not any(on and not dr for _t, _a, _r, on, dr in bp):
        bad.append('person RED ARM: the BOT never re-aims on a still ship (the check sees nothing)')
    # (26.17.2) the anticipation reads the GLASS: on the screen, the enemy's
    # true heading and speed changed, its predicted exit is not (RED: the
    # 'truth' source, which projects them, changes)
    asame = aoff = adiff = 0
    seen, truth = Person(), Person()
    truth.antic_src = 'truth'

    def each2(st):
        nonlocal asame, aoff, adiff
        if on_screen(st) != 2 or not st.flags & SF_ENEMY:
            return
        st2 = st.copy()
        st2.Z = [-v for v in st.Z]
        st2.X = [-v for v in st.X]
        st2.espeed = st.espeed // 2 + 400
        for n, p in enumerate((seen, truth)):
            pa, pb = p.percept(st), p.percept(st2)
            ex, ey, ext = p._err(pa)
            for ax, e in enumerate((ex, ey)):
                ra, rb = p.anticipate(pa, ax, e, ext), p.anticipate(pb, ax, e, ext)
                if n == 0:
                    aoff += 1
                    asame += ra == rb
                else:
                    adiff += ra != rb
    _person_fight(seen, seed=2, each=each2)
    if not aoff or asame != aoff:
        bad.append('person: the enemy\'s true heading changed its anticipation (%d of %d the same)'
                   % (asame, aoff))
    if not adiff:
        bad.append('person RED ARM: anticipation from the true heading changes nothing')
    # off the screen: the true heading and speed changed, nothing the pilot does is
    same = diff = off = 0
    pilots = [Person(), Person(omni=True)]

    def each(st):
        nonlocal same, diff, off
        if on_screen(st) == 2 or not st.flags & SF_ENEMY:
            return
        st2 = st.copy()
        st2.Z = [-v for v in st.Z]
        st2.X = [-v for v in st.X]
        st2.espeed = st.espeed // 2 + 400
        for n, p in enumerate(pilots):
            a, b = copy.deepcopy(p), copy.deepcopy(p)
            wa, wb = a.wants(a.percept(st)), b.wants(b.percept(st2))
            if n == 0:
                off += 1
                same += (a.percept(st).key() == b.percept(st2).key() and wa == wb)
            else:
                diff += (a.percept(st).key() != b.percept(st2).key())
    _person_fight(pilots[0], seed=2, each=each)
    if not off or same != off:
        bad.append('person: off the screen the enemy\'s true heading changed what it knows '
                   'or wants (%d of %d ticks the same)' % (same, off))
    if not diff:
        bad.append('person RED ARM: PERSON_OMNI fed the true heading sees nothing different')
    return bad


def civil_selfcheck():
    """(RR_SIMVER 49, REGULUS-SPEC 22.15) CIVIL SHIPS: a civil spawn never
    fires, never locks and is no fight; the bot cruising past leaves it
    civil; damaged, it FLEES (SF_PROV, AI_FLEE) or FIGHTS BACK (AI_APPROACH,
    then fires); the racks refill beside it."""
    bad = []
    for en, fights in (('liner', 0), ('mattock', 1), ('prowler', 1)):
        st, _ = system_fight('fighter', en, 3, SYS_SPAWN_T + 900, civil=(fights, None))
        if not st.flags & SF_ENEMY or st.flags & SF_PROV or not st.flags & SF_CIVIL \
                or st.ai != AI_CIVIL:
            if st.result == RES_NONE or st.flags & SF_ENEMY:
                bad.append('civil %s: not civil after 900 ticks unprovoked (AI %s, flags %02X)'
                           % (en, AI_NAMES[st.ai], st.flags))
        if st.ehull != st.estat.hull_max or st.phull != st.pstat.hull_max \
                or st.pshield != st.pstat.shield_max:
            bad.append('civil %s: a shot exchanged unprovoked (player %d/%d, it %d/%d)'
                       % (en, st.phull, st.pshield, st.ehull, st.eshield))
        if any(b.life and b.flags & FK_ENEMY and not b.flags & FK_FLARE for b in st.bolt) \
                or st.elock:
            bad.append('civil %s: fired or locked' % en)
        st, _ = system_fight('fighter', en, 3, SYS_SPAWN_T + 900, civil=(fights, SYS_SPAWN_T + 60))
        if not st.flags & SF_PROV or st.flags & SF_CIVIL:
            bad.append('civil %s fired on: not provoked (flags %02X)' % (en, st.flags))
        elif st.flags & SF_ENEMY and not fights and st.ai != AI_FLEE:
            bad.append('civil %s fired on: AI %s, not FLEE' % (en, AI_NAMES[st.ai]))
    st = new_system('fighter', 1)
    st.flags |= SF_ENEMY | SF_CIVIL
    if reload(st, [9, 9])[0] is None and st.pstat.w[0].ammo != st.pammo[0]:
        bad.append('civil: the racks do not refill beside a civil ship')
    return bad


def parley_selfcheck():
    """(RR_SIMVER 38, REGULUS-SPEC 20.8) THE PARLEY: a parley spawn holds -
    no enemy round fired, no hit taken, AI_HOLD and stopping inside HOLD_HU -
    until its patience runs out (it engages: AI_APPROACH or later); EVT_TALK
    LEAVE has it jump away (RES_E_ESCAPED); ENGAGE fights at once. -> []
    or the failures"""
    bad = []
    if LAYOUT != 22:
        return bad
    hold_ticks = PARLEY_T * 3 - 30      # (decisions are a third of the ticks)
    st, _ = system_fight('fighter', 'raider', 3, SYS_SPAWN_T + hold_ticks, parley=(0, 0))
    if st.ai != AI_HOLD or not st.flags & SF_ENEMY:
        bad.append('parley: AI %s at %d ticks of its patience' % (AI_NAMES[st.ai], hold_ticks))
    if any(b.life and b.flags & FK_ENEMY for b in st.bolt) or st.phull < st.pstat.hull_max:
        bad.append('parley: the holding enemy fired')
    st2, _ = system_fight('fighter', 'raider', 3, SYS_SPAWN_T + hold_ticks // 2, parley=(0, 0))
    if not st.range < st2.range:
        bad.append('parley: the holding enemy not closing (%d hu, %d before)' % (st.range, st2.range))
    st, _ = system_fight('fighter', 'raider', 3, SYS_SPAWN_T + PARLEY_T * 3 + 60, parley=(0, 0))
    if st.ai == AI_HOLD:
        bad.append('parley: its patience out and still holding')
    st, _ = system_fight('fighter', 'raider', 3, SYS_SPAWN_T + 400, parley=(300, TALK_LEAVE))
    if st.flags & SF_ENEMY:
        bad.append('parley: EVT_TALK LEAVE left the enemy (AI %s)' % AI_NAMES[st.ai])
    st, _ = system_fight('fighter', 'raider', 3, SYS_SPAWN_T + 302, parley=(300, TALK_ENGAGE))
    if st.ai == AI_HOLD:
        bad.append('parley: EVT_TALK ENGAGE left it holding')
    return bad


def layout_selfcheck(n=1200):
    """-> a list of failures. (1) LAYOUT 21 and 22 fly today's nine
    pairings tick for tick alike on every common field (the power split at
    BALANCED, armour 0 and DRIVE_STD are today's rules restated). (2) Layout
    22's rules: the routing's split, armour's cut, the drive's timers.
    (3) The events 5, 6, 8 and 9 record and replay, and layout 21 refuses
    them. (4) RED ARMS: a plant of 6 for today's fighter, and armour 128 on
    it (a beam's 2 points lose 1), each part the two layouts - the comparison can see a change."""
    bad = []
    for pl in HOST_SHIPS:
        for en in HOST_SHIPS:
            a = _fly(21, pl, en, 5, n)
            b = _fly(22, pl, en, 5, n)
            if a != b:
                k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                bad.append('layouts 21 and 22 part at tick %d (%s v %s)' % (k, pl, en))
    keep = LAYOUT
    use_layout(22)
    try:
        r = Rec(STAT)
        set_stat(r, SHIPS['fighter'])
        if [power_split(r, q) for q in range(3)] != [(2, 3), (3, 2), (1, 4)]:
            bad.append('routing: plant 5 splits %r' % [power_split(r, q) for q in range(3)])
        r.plant = 7
        if power_split(r) != (3, 4):
            bad.append('plant 7 at BALANCED is not the gunship\'s 3, 4')
        if (armour_cut(40, 0), armour_cut(40, 64), armour_cut(1, 192), armour_cut(200, 90)) != (40, 30, 1, 130):
            bad.append('armour_cut')
        if drive_timers(r) != (36, 109, 109):
            bad.append('the drive at DRIVE_STD is not 36, 109, 109')
        r.drive = 55
        if drive_timers(r) != (22, 55, 55):
            bad.append('the KITE\'s drive')
        # the events record and replay
        st0 = new_system('fighter', 3)
        words = [IN_THR_UP] * 40 + [0] * 600
        lighter = Rec(STAT)
        set_stat(lighter, SHIPS['fighter'])
        lighter.speed_max = 2000
        lighter.armour = 64
        evs = {5: [(EVT_ROUTE, bytes([ROUTE_WPN]))], 60: [(EVT_PSTAT, stat_bytes(lighter))],
               80: [(EVT_POD, bytes([3]))], 300: [(EVT_ROUTE, bytes([ROUTE_SHD]))]}
        data, fin = record(st0, words, events=evs)
        ok, msg, st = play(data)
        if not ok:
            bad.append('events 5, 6, 8 replay: ' + msg)
        elif not (st.proute == ROUTE_SHD and st.pstat.speed_max == 2000 and st.pstat.armour == 64
                  and st.thing[0].tkind == TK_POD and st.thing[0].tloot == 3):
            bad.append('events 5, 6, 8 not applied')
        # PIERCE (RR_SIMVER 23, 19.2.1): 0 is today's cut, a pierce takes
        # its share off the armour (to none), and a fight's armour-piercing
        # enemy bolt parts from the same fight's plain one (RED ARM), while
        # pierce 0 written explicitly changes nothing
        if (armour_cut(40, 64, 0), armour_cut(40, 64, 32), armour_cut(40, 64, 64),
                armour_cut(40, 64, 200), armour_cut(200, 90, 26)) != (30, 35, 40, 40, 150):
            bad.append('armour_cut with pierce')

        def pfight(pierce):
            g = new_state('MASTIFF', 'gunship', 9)
            g.estat.w[0].pierce = pierce
            g.pshield = 0
            for _ in range(900):
                if g.result:
                    break
                tick(g, bot_input(g))
            return pack(g)
        if pfight(0) != pfight(0) or pfight(0) == pfight(90):
            bad.append('pierce: 0 is not neutral, or 90 changes nothing')
        if pack(new_state('MASTIFF', 'gunship', 9)) != pack(new_state('MASTIFF', 'gunship', 9)):
            bad.append('determinism')
        # THE TIER RULE at the spawn (RR_SIMVER 23, 19.9): a record's tier
        # bits scale the enemy as enemy_tier says; tier 0 is the table; the
        # faction's bits are not read as a tier (RED ARM: a tier of 7 parts)
        for tier in (0, 3, 7):
            t = new_system('CORSAIR', 2)
            spawn_record(t, 1, 1, (0, 0, 4000), faction=2, tier=tier)
            take_spawn(t)
            import rrship               # (RR_SIMVER 36: its fit by tier first)
            want = enemy_tier(dict(ENEMY_SHIPS['gunship'], w=rrship.enemy_trecs(1, tier)), tier)
            if (t.estat.hull_max, t.estat.shield_max, t.estat.armour, t.ehull,
                    [w.dmg for w in t.estat.w]) != (want['hull_max'], want['shield_max'],
                                                    want['armour'], want['hull_max'],
                                                    [w['dmg'] for w in want['w']]):
                bad.append('the tier rule at tier %d' % tier)
            if tier == 0 and t.estat.hull_max != (ENEMY_SHIPS['gunship']['hull_max']
                                                  * TIER_SCALE[0][0]) >> 6:
                bad.append('tier 0 is not TIER_SCALE\'s row 0')    # (62: a row too)
            if tier == 7 and (t.estat.hull_max, t.estat.armour) != (727, 56):   # (74: 280%)
                bad.append('the gunship at tier 7: %d, %d' % (t.estat.hull_max, t.estat.armour))
        # THE TIER'S MINIMUM STEP (RR_SIMVER 70, REGULUS-SPEC 26.14): every
        # class's every scaled stat strictly ordered where its scale is;
        # a tier-7 PROWLER's 2-damage beam 6, a tier-0 one 1 (was 0); RED
        # ARM: the formula alone leaves the PROWLER's beam 2 at tiers 4-7
        # (26.15: TS_DMG's tier 3 under 100% now, so the row steps from 4)
        global TIER_MINSTEP
        tb = tier_order_problems()
        if tb:
            bad.append('the tier minimum step: %d failures: %s' % (len(tb), tb[:4]))
        # (RR_SIMVER 74, 26.16: the step is hull's and shield's - a mount's
        # dmg is the HIT's, tier_hit; a stat of 2 on the hull row 1 1 1 2 3
        # 4 5 6 by tier, the formula alone 0 1 1 2 2 3 4 5 - the red arm)
        pw = dict(ENEMY_SHIPS['prowler'], w=[dict(w, dmg=2) for w in ENEMY_SHIPS['prowler']['w']])
        if [enemy_tier(pw, t)['w'][0]['dmg'] for t in range(TIER_MAX + 1)] != [2] * (TIER_MAX + 1):
            bad.append('FRACTIONAL DAMAGE: a mount\'s dmg scaled at the spawn')
        if [tier_scaled(2, t, 0) for t in range(TIER_MAX + 1)] != [1, 1, 1, 2, 3, 4, 5, 6]:
            bad.append('the tier minimum step: a stat of 2 on the hull row by tier')
        if not (TIER_STEP[7][:3] == (4, 4, 0) and TIER_STEP[4][:3] == (1, 1, 0)):
            bad.append('TIER_STEP: the rank of the scale over 100%, not the tier')
        TIER_MINSTEP = False
        try:
            raw = [tier_scaled(2, t, 0) for t in range(TIER_MAX + 1)]
        finally:
            TIER_MINSTEP = True
        if raw[3] != raw[4]:
            bad.append('red arm: the formula alone was not caught (a stat of 2, tiers 3-4)')
        # FRACTIONAL DAMAGE (RR_SIMVER 74, 26.16): 64 hits of a 2-damage
        # beam at a tier do exactly 2 x TS_DMG[t] points - the carry loses
        # nothing; RED ARM: without the carry (FRAC_CARRY off) they do 64 x
        # (2 x TS_DMG[t] >> 6); the curve's rule holds, RR_SIMVER 73's rows fail it
        global FRAC_CARRY
        for carry in (True, False):
            FRAC_CARRY = carry
            try:
                for t in range(TIER_MAX + 1):
                    fs = Rec(STATE)
                    fs.etier = t
                    got = sum(tier_hit(fs, 2) for _ in range(64))
                    want = 2 * TS_DMG[t] if carry else 64 * ((2 * TS_DMG[t]) >> 6)
                    if got != want:
                        bad.append('tier_hit: 64 hits of 2 at tier %d did %d, not %d (carry %s)'
                                   % (t, got, want, carry))
            finally:
                FRAC_CARRY = True
        if [tier_hit(Rec(STATE), 2) for _ in range(1)] != [(2 * TS_DMG[0]) >> 6]:
            bad.append('tier_hit: the first hit at tier 0')
        if tier_curve_problems():
            bad.append('the tier curve: %s' % tier_curve_problems()[:3])
        if len(tier_curve_problems(TS_DMG_73, TS_HULL_PCT_73)) != 4:
            bad.append('red arm: RR_SIMVER 73\'s cliffs not caught by the curve\'s rule')
        # COMBAT BALANCE PASS 1 (RR_SIMVER 73, 26.15): the tier's skill
        # table's rules hold; RED ARM: RR_SIMVER 72's table (no base miss
        # at tiers 5-7, the evasion at shift 5-6) is caught
        ts = tier_skill_problems()
        if ts:
            bad.append('the tier skill: %s' % ts[:4])
        if not any('tier 5: a beam never misses' in x for x in tier_skill_problems(
                [(0xF6, 80, 4, 208), (0xFE, 64, 4, 208), (0xFE, 48, 4, 192), (0xFF, 24, 5, 160),
                 (0xFF, 12, 5, 144), (0xFF, 0, 5, 128), (0xFF, 0, 6, 112), (0xFF, 0, 6, 96)])):
            bad.append('red arm: RR_SIMVER 72\'s never-missing late beam was not caught')
        if not any('keeps' in x for x in tier_skill_problems(
                TIER_SKILL[:3] + [(0xFF,) + TIER_SKILL[3][1:]] + TIER_SKILL[4:])):
            bad.append('red arm: a tier-3 mask over tier 4\'s was not caught')
        # THE PLAYER IS A CLASS (RR_SIMVER 23): CORSAIR is today's fighter
        # but its armour; WREN its own
        c = new_state('CORSAIR', 'gunship', 5)
        if (c.pstat.armour, c.pstat.speed_max, c.pstat.plant) != (26, 3100, 5) or \
                new_state(0, 'gunship', 5).pstat.drive != 130:
            bad.append('the classes as players')
        data2, fin2 = record(fin, [0] * 10, events={0: [(EVT_PICK, bytes([0]))]})
        if fin2.thing[0].tkind:
            bad.append('EVT_PICK left the pod')
        # SALVAGE (RR_SIMVER 39, 12.10.9): a field's loads, its animation,
        # consumed at the end of the last; RED ARM: SALV_RULE off takes nothing
        sv = new_system('fighter', 3)
        th = sv.thing[0]
        th.tkind, th.tflags, th.trad, th.tseed, th.tage = TK_FIELD, TF_SALV, 12, 0x4000, 60
        th.T = [0, 0, 100 << 8]
        if salv_loads(th) != 3:
            bad.append('salv_loads: a gunship field with bit 14 holds 3')
        for k in range(3):
            if not sv.thing[0].tflags & TF_SALV:
                bad.append('salvage: the field ran out after %d loads' % k)
            fd0 = []                        # (the ship flies on: put it ahead)
            sv.thing[0].T, sv.thing[0].trange = [0, 0, 100 << 8], 100
            frame_things(sv, FrameState(), 0, (160, 100, 100, 100), lambda ln, ink: None, [], fd0)
            salvage(sv, 0)
            # (2026-12-18, 12.10.9) THE FIELD UNDRAWN THE TICK IT EMPTIES: drawn
            # before each load, after the last no record - its pieces still fly
            fd1, sl = [], []
            frame_things(sv, FrameState(), 0, (160, 100, 100, 100),
                         lambda ln, ink: sl.append(ln), [], fd1)
            if len(fd0) != 1 or len(fd1) != (k < 2) or len(sl) != SALV_NP:
                bad.append('salvage: load %d: the field drawn %d before, %d after (want 1, %d), '
                           '%d pieces' % (k + 1, len(fd0), len(fd1), k < 2, len(sl)))
            if (sv.thing[0].tflags & TF_LOADS) >> 3 != k + 1 or sv.thing[0].tflags >> 5 != SALV_ANIM:
                bad.append('salvage: load %d not counted or not animated' % (k + 1))
            for _ in range(8 * SALV_ANIM + 8):
                tick(sv, 0)
            if k < 2 and (sv.thing[0].tkind != TK_FIELD or sv.thing[0].tflags & TF_ANIM):
                bad.append('salvage: load %d: the field gone or its animation still running' % (k + 1))
        if sv.thing[0].tkind:
            bad.append('salvage: an exhausted field must be consumed at its animation\'s end')
        lines = []
        th.tkind, th.tflags = TK_FIELD, TF_SALV | (3 << 5)
        fx_salv(sv, th, (160, 100, 100, 100), lambda ln, ink: lines.append(ln))
        if len(lines) != SALV_NP or any(not (0 <= v < 160) for ln in lines for v in ln[0::2]) \
                or any(not (0 <= v < 100) for ln in lines for v in ln[1::2]):
            bad.append('fx_salv: %d pieces, every end on the view: %r' % (len(lines), lines))
        # A WORK (RR_SIMVER 40, 12.10.10): the local object salvaged or mined -
        # a TK_WORK thing animates and is gone at its end; WORK_POD a pod too,
        # LOOT_KILL, the block's seed; RED ARM: SALV_RULE off makes nothing
        wk = new_system('fighter', 3)
        apply_event(wk, EVT_SALVAGE, bytes([SALV_LOCAL | WORK_POD]))
        if (wk.thing[0].tkind, wk.thing[0].tflags >> 5, wk.thing[0].tseed) != (TK_WORK, SALV_ANIM, wk.seed) \
                or (wk.thing[1].tkind, wk.thing[1].tloot, wk.thing[1].tseed) != (TK_POD, LOOT_KILL, wk.seed):
            bad.append('work: a TK_WORK thing and its pod (LOOT_KILL, the seed)')
        lines = []
        frame_things(wk, FrameState(), 0, (160, 100, 100, 100), lambda ln, ink: lines.append(ln), [])
        if len(lines) != SALV_NP:
            bad.append('work: FRAME draws its %d pieces (%d)' % (SALV_NP, len(lines)))
        for _ in range(8 * SALV_ANIM + 8):
            tick(wk, 0)
        if wk.thing[0].tkind != TK_POD or wk.thing[1].tkind:
            bad.append('work: the animation thing must be gone at its end, the pod kept')
        # THE PODS (RR_SIMVER 33, 19.10): ONE POD AN AREA - a second EVT_POD
        # of the group makes nothing, another group's a second pod; a kill's
        # pod only into an EMPTY thing; FRAME draws the pod as object 0
        p = new_system('fighter', 3)
        if (pod_born(p, 2), pod_born(p, 2)) != (0, 0) or p.thing[1].tkind:
            bad.append('EVT_POD: one pod a group')
        if pod_born(p, 5) != 1 or p.thing[1].tloot != 5 or p.thing[0].tmodel != MDL_POD:
            bad.append('EVT_POD: another group, another pod')
        fo = frame_objects(p, 0, FrameState())
        if not fo['objs'] or fo['objs'][0]['model'] != MDL_POD or fo['objs'][0]['centre'][2] != -POD_BACK:
            bad.append('FRAME: the pod is not object 0')
        q = new_system('fighter', 3)
        fld = Rec(THING)
        fld.tkind, fld.tflags, fld.tseed, fld.T, fld.trange = TK_FIELD, TF_CARGO, 0x1234, [256, 512, 4096 << 8], 4100
        q.thing[0] = fld
        kill_pod(q, fld)
        if (q.thing[1].tkind, q.thing[1].tloot, q.thing[1].tseed, q.thing[1].T) != \
                (TK_POD, LOOT_KILL, 0x1234, [256, 512, 4096 << 8]):
            bad.append('the kill pod')
        q.thing[1] = Rec(THING)
        q.thing[1].tkind = TK_POD
        kill_pod(q, fld)
        if q.thing[1].tloot == LOOT_KILL:
            bad.append('the kill pod displaced a standing pod')
        # RED ARM: a fight with WEAPONS routing from tick 5 parts from the
        # same inputs at BALANCED (the routing reaches the tick)
        f0 = new_state('fighter', 'gunship.t4', 5)     # (62: tier 0's gunship is
        fw, f = [], f0.copy()                           # dead before it tells)
        for _ in range(1500):
            if f.result:
                break
            fw.append(bot_input(f))
            tick(f, fw[-1])
        _, fa = record(f0, fw)
        _, fb = record(f0, fw, events={5: [(EVT_ROUTE, bytes([ROUTE_WPN]))]})
        if _common_fields(fa) == _common_fields(fb):
            bad.append('red arm: a fight routed to WEAPONS came out the same')
    finally:
        use_layout(keep)
    try:
        apply_event(new_system('fighter', 3), EVT_ROUTE, b'\x01')
        if LAYOUT == 21:
            bad.append('layout 21 took EVT_ROUTE')
    except ValueError:
        pass
    # RED ARMS for (1): today's fighter with plant 6, or with armour 128 (a 2-point beam loses 1).
    # (RR_SIMVER 78) at seed 2: seed 5's fight is over to two 100-point LURCHERs
    # before a plant of 6 tells - so seed 2 is checked alike first
    if _fly(21, 'fighter', 'fighter', 2, 3000) != _fly(22, 'fighter', 'fighter', 2, 3000):
        bad.append('layouts 21 and 22 part (fighter v fighter, seed 2)')
    for key, val in (('plant', 6), ('armour', 128)):
        save = SHIPS['fighter'][key]
        SHIPS['fighter'][key] = val
        ENEMY_SHIPS['fighter'][key] = val
        try:
            if _fly(21, 'fighter', 'fighter', 2, 3000) == _fly(22, 'fighter', 'fighter', 2, 3000):
                bad.append('red arm: %s %d did not part the layouts' % (key, val))
        finally:
            SHIPS['fighter'][key] = save
            ENEMY_SHIPS['fighter'][key] = save
    return bad


# ---------------------------------------------------------------------------
# AREAS: the backdrops (REGULUS-SPEC 12.6). COSMETIC - nothing in the block
# reads them and they are not in it (RR_SIMVER 4) - but FLT's FRAME places
# them by the rules below, exactly, so a host can check the packet it wrote.
#
# The player's ORIENTATION W[0..2], the world's x, y and z axes in the
# player's frame (s2.14, the sim's frame: y UP), is IN THE BLOCK since
# RR_SIMVER 8 (WX, WY, WZ: identity at a setup, turned by every player turn
# exactly as the enemy's X, Y, Z are, re-squared by the tick's stage 13).
# Up to RR_SIMVER 7 it was FLT's scratch, re-squared every fourth FRAME.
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
#   template      RRSC_BD, one blob as a planet's, its KIND the item's aux
#                 (an RRBD_ template kind, REGULUS-SPEC 11.7), its ink and
#                 RRSB_VARIANT the item's ink byte, its night a planet's
#   station       an OBJECT after the enemy: the station model, level 0 (one
#                 mesh a model, RR_ABI 188: the ink byte is unread), centre
#                 (d.x, -d.y, d.z), range = the radius word
#                 (it sets the scale), basis the world's axes written as the
#                 enemy's are (W0 x -y z, -(W1 x -y z), W2 x -y z)
# ---------------------------------------------------------------------------
FA_SUN, FA_PLANET, FA_NEBULA, FA_STATION, FA_TPL = 1, 2, 3, 4, 5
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


def _tpl(axis, kind, variant=0, **k):
    """A template backdrop (REGULUS-SPEC 11.7): the benchmark's alone -
    no public area holds one (NAV places them, 17.9)."""
    import rrbdtpl as BT
    return _item(FA_TPL, axis, radius=BT.T_TYP[kind], ink=variant, aux=BT.KIND_ID[kind], **k)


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
    # (11.7's template kinds, three to an area on the axes the benchmark's
    # yaw sweeps (+z, +x, -x; -z is barely reached in 240 frames): the
    # per-kind backdrop cost, read off the frames' RRSC_BD kind and variant;
    # area 13 is the DYSON's way onto the glass - the generator never
    # places one, 17.1.1)
    ("TPL A  ", 2, [_tpl(4, "ringed"), _tpl(0, "moons"), _tpl(1, "binary")]),
    ("TPL B  ", 2, [_tpl(4, "pulsar"), _tpl(0, "blackhole"), _tpl(1, "shattered")]),
    ("TPL C  ", 2, [_tpl(4, "galaxy"), _tpl(0, "comet"), _tpl(1, "rocks")]),
    ("TPL D  ", 2, [_tpl(4, "derelict", 0), _tpl(0, "derelict", 1), _tpl(1, "derelict", 2)]),
    ("DYSON  ", 2, [_tpl(a, "dyson") for a in (4, 0, 5, 1)]),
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
    """An orientation W for a host that turns one by hand (rrexact's views,
    rrnav's pictures). The game's own is the block's WX, WY, WZ (RR_SIMVER
    8): turned by the tick and re-squared by it."""

    def __init__(self):
        self.W = [[16384, 0, 0], [0, 16384, 0], [0, 0, 16384]]
        self.nf = 0
        self.rtmp = 0                   # reortho's carry (RR_SIMVER 7)

    def turn(self, i, j, k):
        for v in self.W:
            v[i], v[j] = rot3(v[i], v[j], k)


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
        return None, {"model": "station", "level": 0, "centre": vd,
                      "basis": basis, "range": it['radius']}
    if k == FA_NEBULA:
        return {"kind": "nebula", "blobs": _neb_blobs(it, d, W)}, None
    if k == FA_TPL:
        import rrbdtpl as BT
        name = BT.KINDS[it['aux'] - BT.KIND_FIRST]
    else:
        name = "sun" if k == FA_SUN else "planet"
    bd = {"kind": name, "dir": vd, "radius": it['radius'],
          "mat": it['ink'] >> 3, "shade": it['ink'] & 7}
    if k == FA_TPL:
        bd["variant"] = it['ink']
    if k in (FA_PLANET, FA_TPL):
        if light is None:
            nx, ny = 57, 95
        else:                           # the night ACROSS THE EYE LINE, in
            L = area_dir(W, light, 0xFF, 0)     # the disc's own frame (night_vec):
            nx, ny = night_vec(L, vd, (L[0] * d[0] + L[1] * d[1] + L[2] * d[2]) >> 14)
        bd["night"] = [max(-127, min(127, nx)), max(-127, min(127, ny))]
        if k == FA_PLANET:
            bd["nightmat"], bd["nightshade"] = it['aux'] >> 3, it['aux'] & 7
    return bd, None


def night_vec(L, v, s):
    """A planet's NIGHT on the glass (REGULUS-SPEC 11.3, 17.9; 2026-12-07):
    L the light (toward it) in the PLAYER'S frame (y up), v the disc's eye
    line in VIEW space (y down), s = (L . eye) >> 14. The light's part
    across the eye line read in the disc's OWN frame - the view turned the
    shortest way that brings the disc to the centre - so a yaw or a pitch
    alone leaves the lit side where it is (exactly along the view's centre
    lines) and a roll turns it one for one. It was (-L.x, L.y) >> 7, the
    light with its z DROPPED, right only at the centre: yawed across the
    view a planet's lit side swung from one limb to another. With E = (vx,
    -vy, vz) the eye in the player's frame the turned light is L - E (s +
    L.z) / (1 + E.z); scaled by 1 + E.z (a direction) and halved so every
    factor is a word: g = 8192 + (vz SAR 1), h = (s SAR 1) + (L.z SAR 1),
        nx = (vx h - L.x g) >> 21,   ny = (L.y g + vy h) >> 21
    (IMULs, 32-bit sums, the high word SAR 5); at the centre (vz 16384)
    exactly the old ((-L.x) >> 7, L.y >> 7). FLT's area planet (eye: the
    pick's d, s against it) and NAV's (rrnav.bd_fields: the TRUE eye line,
    s the phase's) both."""
    g = 8192 + (v[2] >> 1)
    h = (s >> 1) + (L[2] >> 1)
    return (v[0] * h - L[0] * g) >> 21, (L[1] * g + v[1] * h) >> 21


def area_pick_z(area, W):
    """The greatest d.z of area_packet's pick (its own rule), or None when
    nothing is published."""
    if not 0 <= area < len(AREAS):
        area = FA_DEFAULT
    best = None
    for it in AREAS[area][2]:
        d = area_dir(W, it['axis'], it['tilt'], it['shift'])
        if best is None or d[2] > best:
            best = d[2]
    return best if best is not None and best >= FA_ZMIN else None


ARB_NONE, ARB_BD, ARB_LOCAL = 0, 1, 2


def frame_objects(st, area, fs):
    """THE OBJECT LIST and the backdrop FRAME publishes (RR_SIMVER 8,
    REGULUS-SPEC 12.4, 17.4) -> dict(objs, backdrop): objs a list of 0..2
    object dicts (rrrender's form, the model an id) and the backdrop as
    area_packet gives it or None. COSMETIC; fs (FrameState) carries the
    arbiter's choice between frames (mutated).

    Object 0 is the enemy while it is present and not dead or gone (as
    before). The LOCAL OBJECT (lkind != 0) is object 1 - with no enemy
    object, object 0 holds its place (model 0FFh, centre z 0: R3D culls it,
    SND locks on nothing) - its model lmodel, centre (L.x, -L.y, L.z) (ints),
    basis W - turned by the local object's facing, local_rows (RR_SIMVER
    19) - as an area station's, range lrange (it sets the size curve's
    scale; with an enemy present no nearer than R_FIGHT: the fight band's
    size at most - except a RING's, LB_RING, nearer than RING_PERSP: that
    is drawn in true perspective, "persp", RRSOL_PERSP, at lrange always:
    RR_ABI 35); its level 0 (RR_ABI 188: one mesh a model, whatever the
    range - REGULUS-SPEC 11.6.6). It is a candidate always with no
    enemy, and with one only inside LOCAL_DRAW_HU. A local object drawn
    takes object 1 from an area's station item, which is then not drawn.
    THE ARBITER, an enemy present and both the local object and the area's
    pick (area_packet) candidates: lz = (L.z << 14) IDIV max(lrange, 1),
    its cosine off the nose; the one drawn last frame is kept while it is
    in view (the local object: lz >= FA_ZMIN; the backdrop: published at
    all), else the one nearer the nose (lz > the pick's d.z: the local
    object), and the other is not drawn (a glare point is Wave N3's). lz is
    +-16384 when |L.z| >= max(lrange, 1) (rlen may be under it)."""
    W = [st.WX, st.WY, st.WZ]
    en = st.flags & SF_ENEMY
    objs = []
    hull = fx_hull(st)
    if hull or en and st.result not in (RES_WON, RES_E_ESCAPED):
        # the enemy - or, RR_SIMVER 10, the hull of the one just killed
        # for its explosion's first EX_HULL ticks: at the field's place,
        # its last attitude, its model, drawn in the flash ink
        X, Y, Z = st.X, st.Y, st.Z
        if hull:
            r, P, md = hull.trange, hull.T, hull.tsrc
        else:
            r, P, md = st.range, st.P, st.estat.model
        objs.append({"model": md,
                     "level": 0,
                     "centre": [P[0] >> 8, w16(-(P[1] >> 8)), P[2] >> 8],
                     "basis": [[X[0], w16(-X[1]), X[2]], [w16(-Y[0]), Y[1], w16(-Y[2])],
                               [Z[0], w16(-Z[1]), Z[2]]],
                     "range": r})
        if LAYOUT == 22 and st.elivery:     # (RR_SIMVER 42, 11.6.3) its
            objs[-1]["livery"] = st.elivery >> 2    # faction's paint, the
    else:                                   # killed hull's too
        # THE POD (RR_SIMVER 33, 19.10): with no enemy object and no hull
        # shown, the first TK_POD thing inside POD_DRAW is object 0 - its
        # place, level 0, the basis W (an area station's: a pod
        # does not turn), model MDL_POD
        for th in st.thing:
            if th.tkind == TK_POD and th.trange < POD_DRAW:
                r = th.trange
                basis = []
                for n, sg in ((0, 1), (1, -1), (2, 1)):
                    x, y, z = W[n]
                    basis.append([_w16(sg * x), _w16(-sg * y), _w16(sg * z)])
                objs.append({"model": th.tmodel,
                             "level": 0,
                             "centre": [th.T[0] >> 8, w16(-(th.T[1] >> 8)), th.T[2] >> 8],
                             "basis": basis, "range": r})
                break
    bd, stn = area_packet(area, W)
    loc = bool(st.lkind) and (not en or st.lrange < LOCAL_DRAW_HU)
    if loc and en and (bd or stn):
        lr, lzi = max(st.lrange, 1), st.L[2] >> 8
        if lzi >= lr:                   # (rlen can be under |L.z|: the
            lz = 16384                  # cosine is clamped, and no IDIV
        elif -lzi >= lr:                # can overflow whatever L and
            lz = -16384                 # lrange hold)
        else:
            lz = _tdiv(lzi << 14, lr)
        if fs.arb == ARB_LOCAL and lz >= FA_ZMIN:
            pass
        elif fs.arb == ARB_BD:
            loc = False
        else:
            loc = lz > area_pick_z(area, W)
        fs.arb = ARB_LOCAL if loc else ARB_BD
        if loc:
            bd = stn = None
    else:
        fs.arb = ARB_NONE
    if loc:
        # A RING (LB_RING: the lanegate, RR_ABI 35, REGULUS-SPEC 11.3.3) is
        # flown THROUGH: drawn in true perspective (RRSOL_PERSP) at its true
        # range whatever the fight, so its frame passes round the view
        ring = bool(st.lbump & LB_RING) and st.lrange < RING_PERSP
        rng = max(st.lrange, R_FIGHT) if en and not ring else st.lrange
        basis = []
        Wl = local_rows(st)     # (RR_SIMVER 19: turned by its facing)
        for n, sg in ((0, 1), (1, -1), (2, 1)):
            x, y, z = Wl[n]
            basis.append([_w16(sg * x), _w16(-sg * y), _w16(sg * z)])
        if not objs:
            objs.append({"model": 0xFF, "centre": [None, None, 0]})
        objs.append({"model": st.lmodel,
                     "level": 0,
                     "centre": [st.L[0] >> 8, w16(-(st.L[1] >> 8)), st.L[2] >> 8],
                     "basis": basis, "range": rng})
        if ring:
            objs[-1]["persp"] = True
    elif stn:
        if not objs:
            objs.append({"model": 0xFF, "centre": [None, None, 0]})
        objs.append(dict(stn, model=MDL_STATION))
    return dict(objs=objs, backdrop=bd)


def area_emit():
    """FLT's area table (fa_tab, FA_SIZE bytes an area) and the nebula
    templates (fa_neb, 5 bytes a blob). SHL wants neither: its SETUP has no
    area row since GENVER 9 (REGULUS-SPEC 18.26.5), so the names it showed
    (fa_names) are not emitted."""
    L = ['FA_N equ %d' % len(AREAS), 'FA_NPUBLIC equ %d' % FA_NPUBLIC,
         'FA_DEFAULT equ %d' % FA_DEFAULT, 'FA_SIZE equ %d' % FA_SIZE,
         'FA_ITEMSZ equ %d' % FA_ITEMSZ, 'FA_ZMIN equ %d' % FA_ZMIN,
         'FA_SUN equ %d' % FA_SUN, 'FA_PLANET equ %d' % FA_PLANET,
         'FA_NEBULA equ %d' % FA_NEBULA, 'FA_STATION equ %d' % FA_STATION,
         'FA_TPL equ %d' % FA_TPL,
         'FA_NBLOB equ %d' % len(NEB_BLOBS[0]),
         '%ifndef FSIM_NOAREAS               ; (SHL wants the numbers alone)', 'fa_tab:']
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
        if k in (FA_PLANET, FA_TPL):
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


# ---------------------------------------------------------------------------
# FRAME's lines, marks and extras (REGULUS-SPEC 12.4, RR_SIMVER 7). COSMETIC
# - nothing in the block depends on them - but FLT's FRAME writes them by
# these rules, exactly, so a host can check the packet it wrote. `g` is the
# view: (vw, vh, fx, fy), VID's geometry record (rrvid.asm vid_geo).
#
# Lines, in order (at most RRSC_MAXLINE; a line past it is dropped):
#   the crosshair, two, at the view's centre (x0, y0) = (vw >> 1, vh >> 1);
#   each live slot 0..3 but a flare: its head (pos ints; the player's drawn
#     from a gun mount, frame_gun) to its tail (pos less (vel - (0, 0,
#     pspeed)) SAR 7, two ticks back); a tail behind the glass: the
#     enemy's is not drawn, the player's runs down the ray from the
#     crosshair through the head to the lower edge (a converging tracer);
#     a missile is drawn so until R3D draws the marks (FL_MKLINES), and a
#     flare as a three-pixel bar (x - 1, y) - (x + 1, y);
#   the beams fired since the last packet (fev, the ticks' events ORed):
#     the player's from (vw >> 2, vh - 1) and (vw - (vw >> 2), vh - 1) to
#     the enemy when the beam LOCKED (EV_P_BEAM_HIT) and the enemy projects,
#     else to the crosshair - the true aim line, the nose, whose far end is
#     the view's centre; the enemy's (only when it projects) from it to the
#     lower edge's centre (x0, vh - 1) when it HIT, else along its true aim
#     line (frame_ebeam): it visibly passes the cockpit by.
# Marks (RRSC_MARK, at most 4, slot order): each live missile and flare,
#   kind RRMK_MSL / RRMK_FLARE | RRMK_ENEMY, an ink, and a missile's head
#   and tail as its line's, a flare's point twice.
# RRSC_FLASH: object 0 (the enemy) FL_FLASHN frames after a hit on it
#   (EV_E_SHIELD or EV_E_HULL in fev), counting down a frame; object 1 0.
# RRSX (the combat extras): the player's lock (0 none, 1 locking, 2
#   locked), rounds by mount (0FFh: the mount draws on energy) and flares
#   for both, fev, fev2, the player's flash (as the enemy's, on
#   EV_P_SHIELD / EV_P_HULL), WARN (bit 0 a live enemy missile chasing the
#   player, bit 1 the enemy locked: elock = LOCK_T), plock, LOCK_T, and a
#   COMM: the first of COMMS that happened since the last packet, its
#   serial bumped.
# ---------------------------------------------------------------------------
FL_XH = 8                       # the crosshair's half length, pixels
FL_GUNX, FL_GUNY = 24, 16       # a drawn player shot's gun mount, hu
FL_FLASHN = 2                   # frames a hit flashes
# THE GUNS' DOTS (RR_SIMVER 28, REGULUS-SPEC 12.7.10): a GUN draws no beam
# lines - each shot is a TRACER DOT (a 2-pixel line) that walks from a gun
# mount (the beam's lower corners, the side alternating shot by shot) to the
# target (the enemy when the shot hit and it is on the view, else the
# crosshair), a quarter of the way every two TICKS, gone after FL_DOTT ticks:
# FL_DOTN live at most, a slot each. A BURST (FOWLER) is a SPRAY: FL_SPRAY's
# five dots about a point walking from the lower edge's centre toward the
# target, FL_BURSTT ticks, then gone. Ages are in ticks (the block's tick less
# the last packet's, at most 255), so a FRAME with no tick moves nothing. A
# mount FIRED since the last packet when the events say a beam fired and its
# cool is within those ticks of its record's (cosmetic: FLT's FRAME the same)
FL_DOTN = 4
FL_DOTT = 8
FL_SPRAY = [(0, 0), (-4, -2), (4, -2), (-3, 2), (3, 2)]
FL_BURSTT = 4
# THE TRACERS' LOOK (REGULUS-SPEC 12.7.10.3, the owner 2026-12-08: "Cyan plus
# streak on CGA, streak on Hercules looks best"): every dot is drawn in
# INK_DOT (rrtables INK_TRACER: cyan on CGA where the beams' ink is white;
# the beams' own cyan on mode 0Dh, lit on Hercules) and, on a card that is
# not planar16, as a STREAK - a line from the dot back along its travel, a
# SIXTEENTH of the path long (12.7.10.4, the owner: "The 16th is cheaper
# right? They look just fine."): head - ((target - mount) SAR 4) (a
# spray's five dots one vector, the spray centre's). A vector of 0, 0 - and
# mode 0Dh, where the owner kept the dots - is the 2-pixel dot
RRF_1BPP, RRF_2BPP, RRF_PLANAR16 = 1, 2, 4      # rrabi.inc RRG_FMT
FL_STREAK = 4                   # the streak: the path SAR 4
TRACER_STREAK = True            # (red arms' switches: regulusframe)
TRACER_INK = True
# THE ENEMY'S TRACERS (12.7.10.4, the owner: "Yes"): an enemy whose beams
# are all GUNS draws no beam line; each EV_E_BEAM is a dot in the same
# FL_DOTN slots (flags bit 2), taken AFTER the player's new ones, walking
# from the enemy on the view to the bottom centre (a hit) or its side's
# lower corner (a miss), in INK_EDOT, a streak as the player's are
ETRACE = True                   # (red arms' switches: regulusframe)
EDOT_AFTER = True
INK_EDOT = 3 * 8 + 3            # red, shade 3: CGA magenta, VGA red, lit on Hercules
FL_BEAMFAR = 4096              # hu: how far a missed enemy beam is drawn
FL_ZN = 16                      # ...or to the plane z = 16, coming at you
INK_X, INK_PB, INK_EB, INK_FL = 0 * 8 + 7, 10 * 8 + 0, 4 * 8 + 0, 8 * 8 + 7
INK_DOT = RT.INK_TRACER         # 10 * 8 + 1: the guns' tracers (12.7.10.3)
RRMK_MSL, RRMK_FLARE, RRMK_ENEMY = 1, 2, 0x80
# THE LEAD PIP (REGULUS-SPEC 13.7, 2026-12-16; the owner: "If we can
# *cheaply* calculate a lead pip when they have a weapon that would need one
# mounted, then we can try that"): with a BOLT mount (the first, as bot_aim)
# and an enemy fighting, the point its bolt meets the enemy if the nose is
# put there now - first order, in the player's frame: the enemy's
# displacement a tick E (8.8, the block's: phase 0 makes it), less the
# player's own speed on z; the time t = range x 256 / (bolt speed x 256 -
# that z), one DIV (the closing speed taken in, so a head-on target's t is
# the meeting's); the point P + E t (x, y) and P.z + (E.z - pspeed) t, each
# a MUL SAR 8. None when the bolt cannot close (the divisor under
# PIP_DMIN), when it would not live to get there (t past the mount's life)
# or when the point is off the view (frame_proj). Drawn as a MARK, kind
# RRMK_PIP (two 3-pixel bars above and below the point), in the tracers'
# ink INK_DOT (cyan on CGA, where the crosshair and hulls are white),
# after every other mark (marks[:4]:
# four missiles and flares at once leave it out that frame). Cosmetic: no
# byte of the block moves, RR_SIMVER does not.
RRMK_PIP = 4
PIP_RULE = True                 # (the red arm's switch: no pip)
PIP_LEAD = True                 # (the red arm's switch: the pip on the enemy)
PIP_DMIN = 256                  # the divisor's floor: the bolt closing a hu a tick


def pip_mount(ps):
    """-> the first BOLT mount's record, or None."""
    for w in ps.w:
        if wk(w) == WK_BOLT:
            return w
    return None


def lead_point(st):
    """-> the lead point (x, y, z) in hu, the player's frame, or None
    (FLT's fl_pip, word for word)."""
    if not st.flags & SF_ENEMY or st.result != RES_NONE:
        return None
    w = pip_mount(st.pstat)
    if w is None:
        return None
    vz = w16(st.E[2] - st.pspeed)
    den = (w.speed << 8) - vz
    if den < PIP_DMIN:
        return None
    t = (st.range << 8) // den
    if t > w.life:
        return None
    x, y, z = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    if not PIP_LEAD:
        return x, y, z
    return (w16(x + ((st.E[0] * t) >> 8)), w16(y + ((st.E[1] * t) >> 8)),
            w16(z + ((vz * t) >> 8)))


def lead_pip(st, g):
    """-> the pip's view pixel (x, y), or None."""
    if not PIP_RULE:
        return None
    a = lead_point(st)
    return None if a is None else frame_proj(a[0], a[1], a[2], g)
# the comm codes (RRCM_*, 1..), in their priority order: the first that
# happened since the last packet is published
COMMS = ['DEATH', 'KILL', 'E_JUMP', 'MSL_IN', 'E_FLEE', 'P_SHDOWN',
         'E_SHDOWN', 'P_HURT', 'E_HURT', 'DECOY']


def _tdiv(a, b):
    """The 8086's IDIV: truncated toward zero."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def frame_proj(x, y, z, g):
    """FLT's fl_proj: a sim-frame point -> a view pixel, or None."""
    vw, vh, fx, fy = g
    if z < 16 or iabs(x) >= z or iabs(y) >= z:
        return None
    X = _tdiv(x * fx, z) + (vw >> 1)
    if not 0 <= X < vw:
        return None
    Y = _tdiv(w16(-y) * fy, z) + (vh >> 1)
    if not 0 <= Y < vh:
        return None
    return X, Y


def frame_gun(n, b, x, y):
    """A player's shot drawn from a gun mount: left or right by slot."""
    if b.flags & FK_ENEMY:
        return x, y
    return w16(x + (FL_GUNX if not n & 1 else -FL_GUNX)), w16(y - FL_GUNY)


def frame_slot(st, n, b, g):
    """A bolt's or a missile's line [x0, y0, x1, y1], or None."""
    vw, vh = g[0], g[1]
    x0, y0 = vw >> 1, vh >> 1
    hx, hy = frame_gun(n, b, b.pos[0] >> 8, b.pos[1] >> 8)
    h = frame_proj(hx, hy, b.pos[2] >> 8, g)
    if h is None:
        return None
    tx = w16((b.pos[0] >> 8) - (b.vel[0] >> 7))
    ty = w16((b.pos[1] >> 8) - (b.vel[1] >> 7))
    tz = w16((b.pos[2] >> 8) - (w16(b.vel[2] - st.pspeed) >> 7))
    tx, ty = frame_gun(n, b, tx, ty)
    t = frame_proj(tx, ty, tz, g)
    if t is None:
        if b.flags & FK_ENEMY:
            return None
        dy = h[1] - y0
        if dy <= 0:
            return None
        x = _tdiv((vh - 1 - y0) * (h[0] - x0), dy) + x0
        t = (max(0, min(vw - 1, x)), vh - 1)
    return [h[0], h[1], t[0], t[1]]


def _psat(v, z, f):
    """A coordinate's projection, saturated at 8 focal lengths."""
    if z < 4096 and iabs(v) >= z << 3:
        return (f << 3) if v > 0 else -(f << 3)
    return _tdiv(v * f, z)


def frame_ebeam(st, e, g):
    """The enemy's MISSED beam: from its point e on the view along its nose
    Z, FL_BEAMFAR hu or to the plane z = FL_ZN when it comes at the viewer,
    projected (saturated) and clipped to the view: it passes you by."""
    vw, vh, fx, fy = g
    px, py, pz = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    Z = st.Z
    L = FL_BEAMFAR
    if Z[2] < 0 and pz - FL_ZN < -Z[2]:
        L = min(L, ((pz - FL_ZN) << 14) // -Z[2])
    F = [max(-32767, min(32767, p + ((L * Z[c]) >> 14)))
         for c, p in enumerate((px, py, pz))]
    X = (vw >> 1) + _psat(F[0], F[2], fx)
    Y = (vh >> 1) + _psat(-F[1], F[2], fy)
    if 0 <= X < vw and 0 <= Y < vh:
        return X, Y
    dx, dy = X - e[0], Y - e[1]
    best = None                         # (n, d): the fraction n / d of the way
    for v, d, ev, lim in ((X, dx, e[0], vw - 1), (Y, dy, e[1], vh - 1)):
        if v < 0:
            c = (ev, -d)
        elif v > lim:
            c = (lim - ev, d)
        else:
            continue
        if best is None or c[0] * best[1] < best[0] * c[1]:
            best = c
    n, d = best
    return e[0] + _tdiv(dx * n, d), e[1] + _tdiv(dy * n, d)


# THE EXPLOSION AND THE FIELD (RR_SIMVER 10, REGULUS-SPEC 12.10). COSMETIC:
# every piece a function of the block (a thing's T, tage, tseed, trad,
# trange; the tick) - no draw, nothing kept between FRAMEs but the player's
# death tick. A direction is s.6 (64 = 1); an offset is the LOW WORD of d x r,
# SAR 6, added to the centre with a 16-bit wrap (FLT's imul and add).
FX_DIR = [(22, 59, 0), (-27, 51, 25), (4, 43, -46), (32, 35, 41),
          (-56, 28, -10), (50, 20, -32), (-16, 12, 60), (-29, 4, -56),
          (59, -4, 22), (-57, -12, 24), (25, -20, -54), (17, -28, 54),
          (-45, -35, -26), (45, -43, -10), (-21, -51, 30), (-3, -59, -22)]
FX_NFRAG = 6                    # an explosion's fragments (lines)
FX_V0 = 4                       # hu a tick: a fragment's speed, + 0..3
FX_CORE = 16                    # ticks the fireball (a flare mark) burns
INK_FX = [8 * 8 + 7, 4 * 8 + 0, 3 * 8 + 3]  # by age >> 4: sun 7, glow 0, red 3
FD_FAR = 3000                   # (RR_SIMVER 10's stand-in: one glint past it;
FD_DRAW = 24000                 # the renderer's field is one rule) - at or
                                # past FD_DRAW (12 km) nothing is drawn
FD_SHARDS, FD_GLINTS = 3, 1     # (the stand-in's pieces: no longer published)
FD_SHARD = [(3, 0), (3, 1), (2, 2), (1, 3), (0, 3), (-1, 3), (-2, 2), (-3, 1)]
INK_SHARD = [0 * 8 + 4, 2 * 8 + 0]          # hull 4, steel 0, by piece & 1
INK_GLINT = 2 * 8 + 7                       # steel 7
FD_N = 16                       # a field's points (RRSC_FIELD, 12.10.7): FD_N0
FD_N0 = 1                       # + a quarter of its radius in pixels, at most FD_N
FD_RMAX = 127                   # its radii saturate here (pixels)
FD_DRIFT = 2                    # its radius grows tage >> FD_DRIFT hu (the
                                # pieces drift out, 63 hu by tage 255)
INK_FD = [3 * 8 + 0, 0 * 8 + 4]             # red 0, hull 4: rust, a lit edge
# the embers' ink by tage >> 5 (RR_ABI 18): yellow, orange, then red, then
# none (RRSFD_COLD) from tage 192 - the field is born at EXPL_T (48)
INK_FD_HOT = [4 * 8 + 2, 4 * 8 + 2, 4 * 8 + 2, 4 * 8 + 0, 3 * 8 + 3, 3 * 8 + 3, 0xFF, 0xFF]
# the field's ROLL (RR_ABI 20): an octant's angle by the ratio of the
# smaller side to the larger, (small << 6) // large, 0..64 -> 0..32 (1/256 a
# turn); FLT carries the table (fd_atan)
FD_ATAN = [int(math.floor(math.atan(q / 64) * 128 / math.pi + 0.5)) for q in range(65)]
PD_Z = 200                      # hu: the player's own death bursts here


def fd_ang256(s, c):
    """-> the angle a, 0..255 a turn, whose sine is s's way and cosine c's
    (an octant and FD_ATAN: one DIV, no MUL); 0 for (0, 0)."""
    a_s, a_c = iabs(s), iabs(c)
    if a_s <= a_c:
        a = FD_ATAN[(a_s << 6) // a_c] if a_c else 0
    else:
        a = 64 - FD_ATAN[(a_c << 6) // a_s]
    if c < 0:
        a = 128 - a
    if s < 0:
        a = -a
    return a & 255


def fd_roll(st, c, r):
    """The ROLL a field at c (its centre, ints, the sim's frame; r its trange,
    ~|c|) is drawn at (RR_ABI 20; 2026-12-07): where the world's up (WY)
    lies on the view AT THE FIELD - read in the field's own frame, the view
    turned the shortest way that brings the field to the centre (night_vec's
    frame, the planet's) - so a yaw or a pitch alone moves the wreck across
    the glass without turning it and a roll turns it one for one. It was
    the angle of (-WY.x, WY.y), the world's up at the view's CENTRE: right
    only there - pitched against the world and yawed, a field turned by up
    to 140 degrees crossing the view (the owner, 2026-12-07; field_holds).
    The turned up is L - E (L.E + L.z) / (1 + E.z), E = c / |c|; times |c|
    it is (X, Y) below, with no unit vector and no root (D = |c| + c.z, |c|
    the thing's trange: a turn does not change it):
        ux = (L.x c.z - c.x L.z) >> 14,   uy = (L.y c.z - c.y L.z) >> 14,
        w  = (L.x c.y - L.y c.x) >> 14,   D = r + c.z (unsigned),
        q  = +-((|w| << 14) // D)  (w's sign; a DIV),
        X  = ux + ((c.y q) >> 14),         Y = uy - ((c.x q) >> 14)
    and the roll the angle of (-X, Y) (fd_ang256); at the centre (c.x = c.y
    = 0) the old (-L.x, L.y), scaled. Eight IMULs and a DIV."""
    L = st.WY
    if FD_ROLL_OLD:
        return fd_ang256(-L[0], L[1])
    cx, cy, cz = c
    ux = (L[0] * cz - cx * L[2]) >> 14
    uy = (L[1] * cz - cy * L[2]) >> 14
    w = (L[0] * cy - L[1] * cx) >> 14
    q = (iabs(w) << 14) // (r + cz)
    if w < 0:
        q = -q
    X, Y = ux + ((cy * q) >> 14), uy - ((cx * q) >> 14)
    assert q < 32768 and -32768 <= X < 32768 and -32768 <= Y < 32768, (c, r, L, q, X, Y)
    return fd_ang256(-X, Y)


FD_ROLL_OLD = False             # host-only: field_holds' red arm


def field_holds(red=False):
    """A DEBRIS FIELD'S PATTERN IS THE WORLD'S (12.10.7, 2026-12-07): ships
    pitched and rolled against the world (the world's up out of the view's
    plane), a field 60 m and 1 km ahead on the nose, then the view yawed and
    pitched by the ship's own axes through the whole view (the field then
    crosses it): the record's roll - and the pieces' pattern on the glass,
    fitted - hold, within the table's step and W's rounding along the centre
    lines and the turn's own holonomy off them (a yaw then a pitch IS a small
    roll about the eye line, 0.6 |yaw x pitch|); a ROLL turns them one for
    one. red: fd_roll's old rule (the world's up at the view's centre), which
    must fail. -> (views checked, the worst deviation in degrees)."""
    global FD_ROLL_OLD
    import rrrender as R
    from types import SimpleNamespace as NS
    FD_ROLL_OLD = red
    TOL = 2.9                           # degrees: two of the table's 1.4 steps
    geos = ((256, 128, 192, 160), (448, 208, 403, 260))   # CGA (and VGA), Hercules

    def un(v):
        n = math.sqrt(sum(k * k for k in v))
        return [k / n for k in v]

    def rot(a, b, t):
        cs, sn = math.cos(math.radians(t)), math.sin(math.radians(t))
        return ([cs * a[k] + sn * b[k] for k in range(3)],
                [cs * b[k] - sn * a[k] for k in range(3)])

    def dev(a, b):
        return abs((a - b + 180) % 360 - 180)

    def pattern(fd):                    # the pieces' turn, fitted (degrees)
        sx = sy = 0.0
        for j in range(16):
            ref = R.field_xy(fd[:10] + [0], j)
            got = R.field_xy(fd, j)
            ax, ay = ref[1] - fd[0], fd[1] - ref[2]
            bx, by = got[1] - fd[0], fd[1] - got[2]
            sx += ax * bx + ay * by
            sy += ax * by - ay * bx
        return math.degrees(math.atan2(sy, sx))
    try:
        n, worst = 0, -99.0
        for g in geos:
            hx = math.degrees(math.atan2(g[0] / 2 - 8, g[2]))
            hy = math.degrees(math.atan2(g[1] / 2 - 8, g[3]))
            for fwd in ([0.3, 0.9, 0.4], [-0.5, 0.6, -0.6], [0.8, -0.5, 0.3], [0.1, 0.2, 1.0]):
                for dist in (120, 2000):
                    z = un(fwd)
                    up = [0.0, 0.0, 1.0] if abs(z[2]) < 0.9 else [1.0, 0.0, 0.0]
                    x0 = un([z[1] * up[2] - z[2] * up[1], z[2] * up[0] - z[0] * up[2],
                             z[0] * up[1] - z[1] * up[0]])
                    y0 = [x0[1] * z[2] - x0[2] * z[1], x0[2] * z[0] - x0[0] * z[2],
                          x0[0] * z[1] - x0[1] * z[0]]
                    P = [dist * k for k in z]

                    def rec(roll, yaw, pitch):
                        x, y = rot(x0, y0, roll)
                        x, zz = rot(x, z, yaw)
                        y, zz = rot(y, zz, pitch)
                        st = NS(WY=[int(round(16384 * v[1])) for v in (x, y, zz)], tick=0)
                        c = [int(round(sum(P[k] * v[k] for k in range(3)))) for v in (x, y, zz)]
                        th = NS(trange=rlen(*c), trad=20, tage=255, tseed=0x5A3C)
                        out = []
                        fd_field(st, th, c, g, out)
                        if not out:
                            return None
                        fd = out[0]
                        fd[2], fd[3], fd[5] = 100, 100, 16      # a pattern to fit
                        return fd
                    f0 = rec(0, 0, 0)
                    for roll in (0, 35, -70, 150):
                        fr = rec(roll, 0, 0)
                        a0, ar = pattern(f0), pattern(fr)
                        assert dev(ar, a0 - roll) <= TOL, (
                            'a roll did not turn the field one for one', fwd, roll, a0, ar)
                        for yaw in range(-33, 34, 3):
                            for pitch in range(-24, 25, 3):
                                if abs(yaw) > hx or abs(pitch) > hy:
                                    continue
                                fd = rec(roll, yaw, pitch)
                                if fd is None:
                                    continue
                                hol = 0.6 * math.degrees(math.radians(abs(yaw)) *
                                                         math.radians(abs(pitch)))
                                e = max(dev(pattern(fd), ar),
                                        dev(fd[10] * 360 / 256.0, fr[10] * 360 / 256.0)) - hol
                                worst = max(worst, e)
                                assert e <= TOL, ('the field turned with the view', g, fwd,
                                                  dist, roll, yaw, pitch, fr[10], fd[10])
                                n += 1
        # the words never overflow: the farthest fields, the views' corners,
        # any up (fd_roll asserts its q, X and Y)
        import random
        rnd = random.Random(20261207)
        for _ in range(20000):
            u = un([rnd.uniform(-1, 1) for _ in range(3)])
            L = [int(round(16384 * k)) for k in u]
            cz = rnd.randint(FX_ZMIN, FD_DRAW + 1700)
            c = [rnd.randint(-cz * 7 // 10, cz * 7 // 10), rnd.randint(-cz // 2, cz // 2), cz]
            r = rlen(*c)
            if r < FD_DRAW:
                fd_roll(NS(WY=L), c, r)
        return n, worst
    finally:
        FD_ROLL_OLD = False


def fx_hull(st):
    """The thing whose explosion still shows the hull (tage < EX_HULL), or
    None - and None while an enemy is alive (it owns object 0)."""
    if st.flags & SF_ENEMY and st.result not in (RES_WON, RES_E_ESCAPED):
        return None
    for th in st.thing:
        if not th.tkind:
            break
        if th.tkind == TK_FIELD and th.tage < EX_HULL:
            return th
    return None


FX_ZMIN = 64                    # hu: a centre nearer than this draws no piece


def fx_scale(c, g):
    """A burst's or a field's SCALE: its centre c projected (frame_proj)
    and at least FX_ZMIN ahead, else None; then kx = (fx << 6) // z and ky
    = (fy << 6) // z - every piece is put on the view at the CENTRE'S depth
    (a billboard: one divide a burst, none a piece)."""
    if c[2] < FX_ZMIN:
        return None
    p = frame_proj(c[0], c[1], c[2], g)
    if p is None:
        return None
    return p[0], p[1], (g[2] << 6) // c[2], (g[3] << 6) // c[2]


def fx_pt(sc, d, r, g):
    """A piece r hu from the centre along direction d (s.6; its z unused:
    the screen shortens it): x = cx + mulhi(w16(d.x kx), w16(r << 4)), y =
    cy - mulhi(w16(d.y ky), w16(r << 4)) (mulhi: the 32-bit product SAR 16,
    an IMUL's DX) - or None off the view."""
    cx, cy, kx, ky = sc
    r4 = w16(r << 4)
    x = cx + ((w16(d[0] * kx) * r4) >> 16)
    y = cy - ((w16(d[1] * ky) * r4) >> 16)
    if 0 <= x < g[0] and 0 <= y < g[1]:
        return x, y
    return None


def fx_burst(c, a, seed, g, add, marks):
    """An explosion at c (ints, the sim's frame), a ticks old (< EXPL_T),
    drawn only when fx_scale(c) is not None: FX_NFRAG fragment LINES,
    fragment i along FX_DIR[((seed >> 4) + 5i) & 15] at v = FX_V0 + ((seed
    >> 2i) & 3) hu a tick - its head v x a out, its tail v x max(0, (5a -
    EXPL_T) >> 2) (a starburst that detaches at a ~10 and shortens to
    nothing), both on the view (fx_pt) or the fragment is not drawn - in
    INK_FX[a >> 4]; then, while a < FX_CORE, the FIREBALL: a flare-kind
    mark at the centre in INK_FX[0]."""
    sc = fx_scale(c, g)
    if sc is None:
        return
    ink = INK_FX[a >> 4]
    k = 5 * a - EXPL_T
    for i in range(FX_NFRAG):
        d = FX_DIR[((seed >> 4) + 5 * i) & 15]
        v = FX_V0 + ((seed >> (2 * i)) & 3)
        h = fx_pt(sc, d, v * a, g)
        if h is None:
            continue
        t = fx_pt(sc, d, v * (k >> 2) if k > 0 else 0, g)
        if t is None:
            continue
        add([h[0], h[1], t[0], t[1]], ink)
    if a < FX_CORE:
        marks.append([sc[0], sc[1], sc[0], sc[1], RRMK_FLARE, INK_FX[0]])


def fd_field(st, th, c, g, fields):
    """A debris field after its explosion, at c (REGULUS-SPEC 12.10.7): ONE
    record for the renderer, drawn only when fx_scale(c) is not None and its
    trange is under FD_DRAW - [cx, cy, rx, ry, tseed, n, tick & 255, INK_FD,
    hot]: its radius rad = (trad << 4) + (tage >> FD_DRIFT) (the pieces drift
    out for the field's first seven seconds), rx = min(FD_RMAX, (rad kx) >>
    6), ry likewise by ky (an unsigned MUL, 32 bits, SHR 6), its points n =
    min(FD_N, FD_N0 + (rx >> 2)), its embers' ink INK_FD_HOT[tage >> 5]. R3D
    makes the pieces (rrrender.field_pieces); FRAME projects nothing more."""
    if th.trange >= FD_DRAW:
        return
    sc = fx_scale(c, g)
    if sc is None:
        return
    rad = (th.trad << 4) + (th.tage >> FD_DRIFT)
    rx = min(FD_RMAX, (rad * sc[2]) >> 6)
    ry = min(FD_RMAX, (rad * sc[3]) >> 6)
    fields.append([sc[0], sc[1], rx, ry, th.tseed, min(FD_N, FD_N0 + (rx >> 2)), st.tick & 255,
                   INK_FD[0], INK_FD[1], INK_FD_HOT[th.tage >> 5], fd_roll(st, c, th.trange)])


SALV_NP = 4                     # (RR_SIMVER 39) a salvage's pieces: lines
SALV_TAIL = 6                   # a piece's length, 1/32 of its way
# where piece i starts: (x, y) selectors - x of 0, vw/4, vw/2, vw - vw/4,
# vw - 1; y of 0, vh/4, vh/2 - by (tseed >> 2) + 3i, & 7
SALV_SRC = [(0, 0), (2, 0), (4, 0), (4, 2), (0, 2), (1, 0), (3, 0), (4, 1)]
INK_SALV = 0 * 8 + 4            # hull 4: the shards' lit edge (INK_FD[1])


def fx_salv(st, th, g, add):
    """A SALVAGE's animation (RR_SIMVER 39, REGULUS-SPEC 12.10.9): while a
    field's TF_ANIM steps run, SALV_NP pieces fly from the view's edges into
    the HATCH (vw/2, vh - 1) - the hold under the nose. In VIEW coordinates,
    no projection (the field is round the ship, its centre often behind):
    e = (SALV_ANIM - steps) x 8 + (tick & 7), piece i's start SALV_SRC[((tseed
    >> 2) + 3i) & 7], f = (2e + 8i) & 31, its head S + ((H - S) f) >> 5 and its
    tail at max(0, f - SALV_TAIL) - an IMUL a coordinate, SAR 5. Lines, so
    each is refused past the packet's 8 (add): shots and beams come first."""
    vw, vh = g[0], g[1]
    e = (SALV_ANIM - (th.tflags >> 5)) * 8 + (st.tick & 7)
    hx, hy = vw >> 1, vh - 1
    xs = (0, vw >> 2, vw >> 1, vw - (vw >> 2), vw - 1)
    ys = (0, vh >> 2, vh >> 1)
    for i in range(SALV_NP):
        sx, sy = SALV_SRC[((th.tseed >> 2) + 3 * i) & 7]
        sx, sy = xs[sx], ys[sy]
        f = (2 * e + 8 * i) & 31
        t = max(0, f - SALV_TAIL)
        add([sx + (w16((hx - sx) * f) >> 5), sy + (w16((hy - sy) * f) >> 5),
             sx + (w16((hx - sx) * t) >> 5), sy + (w16((hy - sy) * t) >> 5)], INK_SALV)
        C(mul=4, alu=24, mem=6)


def frame_things(st, fs, fev, g, add, marks, fields=None):
    """The area things after the beams (RR_SIMVER 10): each live FIELD's
    explosion (tage < EXPL_T) or the field - not an EMPTY one (TF_SALV clear,
    its last load taken: 2026-12-18, 12.10.9), which stays a thing only for
    its salvage animation's pieces; then the PLAYER'S OWN DEATH: a
    burst at (0, 0, PD_Z) - fragments flying past the glass - while the
    result is RES_LOST and (tick - pdt) & 0FFFFh < EXPL_T, pdt the tick a
    FRAME first saw EV_P_DEAD (the seed the burst's: the block's seed).
    -> True while the death burst plays (the cockpit flashes)."""
    for th in st.thing:
        if not th.tkind:
            break
        if th.tkind == TK_WORK and th.tflags & TF_ANIM:
            fx_salv(st, th, g, add)     # (RR_SIMVER 40) a wreck's, a belt's
            continue
        if th.tkind != TK_FIELD:
            continue
        c = [th.T[0] >> 8, th.T[1] >> 8, th.T[2] >> 8]
        if th.tage < EXPL_T:
            fx_burst(c, th.tage, th.tseed, g, add, marks)
        elif fields is not None and th.tflags & TF_SALV:
            fd_field(st, th, c, g, fields)  # (2026-12-18, 12.10.9) EMPTY: not drawn
        if th.tflags & TF_ANIM:
            fx_salv(st, th, g, add)
    a = (st.tick - fs.ndt) & 0xFFFF     # (RR_SIMVER 85, 12.7.11.3) THE NOVA'S
    if a < EXPL_T:                      # BURST: the death burst's lines at
        fx_burst([0, 0, PD_Z], a, fs.ndt, g, add, marks)    # PD_Z, seeded by its tick
    if fev & EV_P_DEAD:
        fs.pdt = st.tick
    a = (st.tick - fs.pdt) & 0xFFFF
    if st.result == RES_LOST and a < EXPL_T:
        fx_burst([0, 0, PD_Z], a, st.seed, g, add, marks)
        return True
    return False


class FrameState:
    """FLT's cosmetic memory between FRAMEs (its scratch)."""

    def __init__(self):
        self.pdt = 0                    # the tick the player's death was seen
        self.eflash = self.pflash = 0
        self.arb = ARB_NONE             # frame_objects' arbiter (RR_SIMVER 8)
        self.aip, self.psh, self.esh = AI_APPROACH, 1, 1
        self.commn = 0
        self.comm = 0
        self.calm = 0                   # a PEACEFUL leave is under way (frame_comm)
        self.dots = [[0xFF, 0] for _ in range(FL_DOTN)]     # (RR_SIMVER 28) age
        self.dnext = 0                  # (0FFh none), bit 0 side, bit 1 a hit
        self.dside = 0
        self.burst = 0xFF               # a burst's age, and whether it hit
        self.bhit = 0
        self.dtick = 0                  # the tick of the last packet
        self.vside = 0                  # (A4, RR_ABI 79) a HEAT beam's one
                                        # line: its lower corner, shot by shot
        self.tprev = 0                  # ...THISTLE's `utim` the last FRAME saw
        self.uprev = [0, 0]             # ...each utility slot's `utim`
        self.jc = 0                     # ...the jammed runner's choice (RRUN_*)
        self.unote = self.unoten = 0    # ...the utility NOTE, frames it is held
        self.npc = [0, 0]               # (RR_SIMVER 85) each mount's pcool the last
        self.ndt = -EXPL_T & 0xFFFF     # FRAME saw; the tick a NOVA was seen


NOVA_LOOK = True        # (a red arm's switch: the NOVA drawn as a beam's two lines)
NOVA_KIND = WK_BEAM | WK_FX_NOVA << WK_FXSH


def frame_nova(st, fs):
    """CORONA'S NOVA SEEN (RR_SIMVER 85, REGULUS-SPEC 12.7.11.3): a mount whose
    record is a NOVA beam fired since the last FRAME exactly when its
    cooldown ROSE (a cooldown only falls, a tick at a time, unless the mount
    fires; its 180 ticks outlast any packet's). Every FRAME keeps each
    mount's pcool (fs.npc); a NOVA seen sets fs.ndt, the burst's tick and
    seed (frame_things), and its frame draws no beam lines. -> seen."""
    seen = False
    for n in (0, 1):
        c = st.pcool[n]
        if (NOVA_LOOK and st.pstat.w[n].kind & (WK_MASK | WK_FXMASK | WK_GUN) == NOVA_KIND
                and c > fs.npc[n]):
            seen = True
        fs.npc[n] = c
    if seen:
        fs.ndt = st.tick
    return seen


def egun_only(st):
    """The enemy's beams are all GUNS (and it has one): ETRACE's dots."""
    bm = [w for w in st.estat.w if wk(w) == WK_BEAM]
    return bool(bm) and all(w.kind & WK_GUN for w in bm)


def frame_dots(st, fev, fs, g, add, fmt=RRF_2BPP):
    """THE GUNS' DOTS (RR_SIMVER 28): age the live dots and the burst, take
    the shots fired since the last packet, draw them (add: the lines) - each
    a STREAK on a card whose RRG_FMT (fmt) is not planar16 (12.7.10.3)."""
    vw, vh = g[0], g[1]
    ink = INK_DOT if TRACER_INK else INK_PB
    streak = TRACER_STREAK and fmt != RRF_PLANAR16

    def dot(x, y, vx, vy, ink=ink):
        sx, sy = (vx >> FL_STREAK, vy >> FL_STREAK) if streak else (0, 0)
        if sx or sy:
            add([x - sx, y - sy, x, y], ink)
        else:
            add([x, y, x + 1, y], ink)
    dt = min(255, (st.tick - fs.dtick) & 0xFFFF)
    fs.dtick = st.tick
    for d in fs.dots:
        if d[0] != 0xFF:
            d[0] = 0xFF if d[0] + dt >= FL_DOTT else d[0] + dt
    if fs.burst != 0xFF:
        fs.burst = 0xFF if fs.burst + dt >= FL_BURSTT else fs.burst + dt
    hit = 2 if fev & EV_P_BEAM_HIT else 0
    k = thistle_slot(st)
    if k >= 0:                  # (A4, RR_ABI 79) THISTLE's burst: its
        t = st.utim[k]          # cooldown rose since the last FRAME - the
        if t > fs.tprev and THISTLE_SPRAY:      # burst's SPRAY, at the
            fs.burst = 0                        # enemy when it was hit
            fs.bhit = 2 if st.flags & SF_ENEMY and st.range < uterms()['tnear'] else 0
        fs.tprev = t
    nnew = 0
    if fev & EV_P_BEAM:
        for n, w in enumerate(st.pstat.w):
            if (wk(w) != WK_BEAM or not w.kind & WK_GUN
                    or st.pcool[n] + dt < w.cool):
                continue
            if (w.kind & WK_FXMASK) >> WK_FXSH == WK_FX_BURST:
                fs.burst, fs.bhit = 0, hit
            else:
                nnew += 1
                fs.dots[fs.dnext] = [0, fs.dside | hit]
                fs.dnext = (fs.dnext + 1) & (FL_DOTN - 1)
                fs.dside ^= 1
    if ETRACE and fev & EV_E_BEAM and egun_only(st):
        d = [0, (2 if fev & EV_E_BEAM_HIT else 0) | 4]
        if EDOT_AFTER:
            d[1] |= fs.dside
            fs.dots[fs.dnext] = d
        else:                   # (the red arm: the enemy's FIRST, the
            n = (fs.dnext - nnew) & (FL_DOTN - 1)       # player's after it)
            for j in range(nnew, 0, -1):
                fs.dots[(n + j) & (FL_DOTN - 1)] = fs.dots[(n + j - 1) & (FL_DOTN - 1)]
            d[1] |= fs.dside ^ (nnew & 1)
            fs.dots[n] = d
        fs.dnext = (fs.dnext + 1) & (FL_DOTN - 1)
        fs.dside ^= 1
    if fs.burst == 0xFF and all(d[0] == 0xFF for d in fs.dots):
        return
    e = frame_proj(st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8, g) \
        if st.flags & SF_ENEMY else None

    def target(h):
        return e if h and e else (vw >> 1, vh >> 1)
    for a, f in fs.dots:
        if a == 0xFF:
            continue
        if f & 4:               # (ETRACE) the enemy's: from it, at you
            if e is None:
                continue
            tx = vw >> 1 if f & 2 else (vw >> 2 if not f & 1 else vw - (vw >> 2))
            ty, k = vh - 1, (a >> 1) + 1
            x = e[0] + (w16((tx - e[0]) * k) >> 2)
            y = e[1] + (w16((ty - e[1]) * k) >> 2)
            dot(x, y, tx - e[0], ty - e[1], INK_EDOT)
            continue
        mx = vw >> 2 if not f & 1 else vw - (vw >> 2)
        tx, ty = target(f & 2)
        k = (a >> 1) + 1
        x = mx + (w16((tx - mx) * k) >> 2)
        y = vh - 1 + (w16((ty - vh + 1) * k) >> 2)
        dot(x, y, tx - mx, ty - vh + 1)
    if fs.burst != 0xFF:
        b = (fs.burst >> 1) + 1
        tx, ty = target(fs.bhit)
        x = (vw >> 1) + (w16((tx - (vw >> 1)) * b) >> 2)
        y = vh - 1 + (w16((ty - vh + 1) * b) >> 2)
        for dx, dy in FL_SPRAY:
            dot(x + dx * b, y + dy * b, tx - (vw >> 1), ty - vh + 1)


RRGA_NONE, RRGA_JMP, RRGA_DRW, RRGA_HOT, RRGA_HOTL, RRGA_CHG = range(6)   # rrabi.inc


def frame_gauge(st):
    """THE SHARED GAUGE's weapon side (REGULUS-SPEC 13.3.1, 12.7.11; RR_SIMVER
    30): the first player mount whose byte `pheat` is not 0 and is a DRAW
    (RRGA_DRW, draw x 4 to 255) or a HEAT (RRGA_HOT, the heat; locked
    RRGA_HOTL, (heat - HEAT_MAX) x 4 + 3: full at the lock, falling as it
    cools) -> (source, value); (0, 0) none. FLT's FRAME writes it every
    frame; NAV's FRAME puts the drive's over it in a SYSTEM's rows."""
    for n in range(2):
        h, w = st.pheat[n], st.pstat.w[n]
        if not h or wk(w) != WK_BEAM:
            continue
        if fxof(w) == WK_FX_DRAW:
            return RRGA_DRW, min(255, h * 4)
        if fxof(w) == WK_FX_HEAT:
            if h < HEAT_MAX:
                return RRGA_HOT, h
            return RRGA_HOTL, (((h - HEAT_MAX) * 4) + 3) & 0xFF
    return RRGA_NONE, 0


# THE UTILITY LAMPS AND NOTES (A4, RR_ABI 79, REGULUS-SPEC 13.3.4): FLT's
# FRAME writes RRSX_UTIL - a lamp a utility slot, the low nibble slot 0's:
# bits 0-2 its LABEL (RRUL_*: 0 dark), bit 3 LIT (drawn inverse) - and
# RRSX_UNOTE, a utility NOTE (RRUN_*) held FL_UNOTEN frames for VID's message
# line. Cosmetic and FRAME's alone: no tick reads either
RRUL_NONE, RRUL_MNT, RRUL_JAM, RRUL_BRN, RRUL_THS, RRUL_RPV = range(6)   # rrabi.inc
RRUL_LIT = 8
ULAMP_NAMES = ['', 'MNT', 'JAM', 'BRN', 'THS', 'RPV']
RRUN_MANTLE, RRUN_JAMON, RRUN_JAMOFF, RRUN_TURN, RRUN_OUTRANGE = range(1, 6)
RRUN_TEXT = ['', 'MANTLE UP', 'JAMMER ON', 'JAMMER OFF', 'THEY TURN TO FIGHT',
             'THEY OUTRANGE YOU']
assert all(len(t) <= 20 for t in RRUN_TEXT)
FL_UNOTEN = 24          # frames a utility note is held (1.3-2 s at 12-18 a s)
FL_JBLINK = 8           # the JAM lamp FLASHES - lit while the tick's bit 3 is -
                        # with the runner outside the reach
HEAT_ONE = True         # (red arms' switches: regulusframe)
THISTLE_SPRAY = True
LAMP_RULE = True
UNOTE_RULE = True


def thistle_slot(st):
    """THISTLE's utility slot (0, 1) or -1: uslot without the tick's cost
    count (FRAME's)."""
    if LAYOUT != 22:
        return -1
    for k in range(2):
        if (st.putil >> 4 * k) & 15 == UK_THISTLE:
            return k
    return -1


def jam_choice(st):
    """The jammed runner's CHOICE as the cockpit names it (plan 10.2): with
    your PORTCULLIS ON, the enemy inside its reach, a profile that flees and
    the enemy fleeing or hurt enough to - RRUN_TURN when it cannot outrun you
    (decide's 9/8 rule), else RRUN_OUTRANGE; 0 otherwise. A pure function of
    the block."""
    if not jammer_on(st) or not st.flags & SF_ENEMY or st.range >= uterms()['reach']:
        return 0
    fsh = st.prof.flee_shift
    if not fsh or (st.ai != AI_FLEE and st.ehull >= st.estat.hull_max >> fsh):
        return 0
    return RRUN_TURN if st.estat.speed_max * 8 <= st.pstat.speed_max * 9 else RRUN_OUTRANGE


def frame_util(st, fs):
    """-> (RRSX_UTIL, RRSX_UNOTE). THE LAMPS: MANTLE `MNT` ready, dark while
    it cools; PORTCULLIS `JAM` (off), LIT while ON with the enemy inside the
    reach or none, FLASHING (lit while the tick & FL_JBLINK) with it outside;
    COURSER `BRN`, LIT while the speed is over speed_max (it burns, or is
    still slowing from a burn); THISTLE `THS` ready, dark while it cools;
    REPRIEVE `RPV` while armed (spent, its kind is gone). FETCH, TUSK,
    GOVERNOR and the passives have none. THE NOTES, on the frame the block
    shows them: MANTLE's cooldown rose (MANTLE UP), PORTCULLIS ON or OFF (a
    press, or the drain), the last of them winning; the runner's choice
    (jam_choice) made or changed, once no other note is held (so JAMMER ON
    is seen before THEY TURN TO FIGHT). Held FL_UNOTEN frames."""
    if LAYOUT != 22:
        return 0, 0
    lamps, note = 0, 0
    reach = uterms()['reach']
    for k in range(2):
        kind, t = (st.putil >> 4 * k) & 15, st.utim[k]
        lm = 0
        if kind == UK_MANTLE:
            lm = 0 if t else RRUL_MNT
        elif kind == UK_PORTCULLIS:
            lm = RRUL_JAM
            if t & UT_ON and (not st.flags & SF_ENEMY or st.range < reach
                              or st.tick & FL_JBLINK):
                lm |= RRUL_LIT
        elif kind == UK_COURSER:
            lm = RRUL_BRN | (RRUL_LIT if st.pspeed > st.pstat.speed_max else 0)
        elif kind == UK_THISTLE:
            lm = 0 if t else RRUL_THS
        elif kind == UK_REPRIEVE:
            lm = RRUL_RPV
        if LAMP_RULE:
            lamps |= lm << 4 * k
        p = fs.uprev[k]
        if kind == UK_MANTLE and t > p:
            note = RRUN_MANTLE
        elif kind == UK_PORTCULLIS and (t ^ p) & UT_ON:
            note = RRUN_JAMON if t & UT_ON else RRUN_JAMOFF
        fs.uprev[k] = t
    c = jam_choice(st)          # (made, or changed: said once no other
    if not c:                   # note is held, so JAMMER ON is seen first)
        fs.jc = 0
    elif c != fs.jc and not note and not fs.unoten:
        fs.jc = note = c
    if not UNOTE_RULE:
        note = 0
    if note:
        fs.unote, fs.unoten = note, FL_UNOTEN
    elif fs.unoten:
        fs.unoten -= 1
        if not fs.unoten:
            fs.unote = 0
    return lamps, fs.unote


CALM_RULE = True     # (REGULUS-SPEC 13.1.1) a peaceful leave raises no taunt


def frame_comm(st, fev, fev2, fs):
    """The COMM (REGULUS-SPEC 13.1.1): the first of COMMS that happened since
    the last packet -> fs.comm, fs.commn bumped; fs's memory moved on.

    A PEACEFUL LEAVE is no taunt (the owner: "When a ship jumps out for a
    non-combat reason, can we not play the 'Yea, you run!' type lines?").
    The one way a ship leaves without a fight is the parley's LEAVE
    (EVT_TALK 2 - PAY, BILL ME, HAND OVER CARGO, CLOSE CHANNEL): AI_HOLD
    straight to AI_FLEE. So fs.calm is set by a FRAME that finds the ship
    AI_FLEE where the last FRAME saw AI_HOLD, kept while it stays AI_FLEE
    (a jump leaves the AI alone: despawn), and dropped by any hit the
    PLAYER lands on it (EV_E_SHIELD, EV_E_HULL, EV2_MSL_E - shooting a ship
    that is leaving makes it a fight again). While calm, neither E_FLEE (it
    broke off) nor E_JUMP (it jumped out) is raised - no line, the serial
    not bumped; every other comm, and a runner's flee and jump out of a
    FIGHT, unchanged. Cosmetic: FRAME's scratch, never the simulation's
    block, so RR_SIMVER does not move.

    (2026-12-13) A CIVIL ship's talk LEAVE is the same leave: AI_CIVIL
    straight to AI_FLEE, the ship still SF_CIVIL (the owner: a mission
    meeting's CLOSE CHANNEL, fairway's MG53PICKET, then TARGET RUNNING and
    TARGET JUMPED OUT). A provoked civil ship's flight is not one: the
    provocation sets SF_PROV on the tick it sets AI_FLEE, whichever FRAME
    the hit that provoked it fell in. And while calm the INSTRUMENTS name
    the ship AI_CIVIL, not AI_FLEE (frame_ai): VID shows no TARGET
    RUNNING, and the jump (RES_E_ESCAPED, unchanged) no TARGET JUMPED OUT."""
    calm = (CALM_RULE and st.ai == AI_FLEE
            and (fs.calm or (fs.aip in (AI_HOLD, AI_CIVIL) and not st.flags & SF_PROV))
            and not (fev & (EV_E_SHIELD | EV_E_HULL) or fev2 & EV2_MSL_E))
    fired = {'DEATH': fev & EV_P_DEAD, 'KILL': fev & EV_E_DEAD,
             'E_JUMP': fev & EV_E_JUMP and not calm, 'MSL_IN': fev2 & EV2_E_MSL,
             'E_FLEE': st.ai == AI_FLEE and fs.aip != AI_FLEE and not calm,
             'P_SHDOWN': st.pshield == 0 and fs.psh,
             'E_SHDOWN': bool(st.flags & SF_ENEMY) and st.eshield == 0 and fs.esh,
             'P_HURT': fev & EV_P_HULL or fev2 & EV2_MSL_P,
             'E_HURT': fev & EV_E_HULL or fev2 & EV2_MSL_E,
             'DECOY': fev2 & EV2_DECOY}
    for i, name in enumerate(COMMS):
        if fired[name]:
            fs.comm = i + 1
            fs.commn = (fs.commn + 1) & 0xFF
            break
    fs.calm = int(bool(calm))
    fs.aip, fs.psh, fs.esh = st.ai, int(st.pshield != 0), int(st.eshield != 0)


def frame_contact(st):
    """THE CONTACT with no enemy (13.5.1, 12.10.8; FLT's instrument block):
    -> (flag, range, (x, y, z)) - a CARGO POD in thing 0 or 1 (RRSIF_FIELD |
    RRSIF_POD), else the LOCAL OBJECT (RRSIF_LOCAL), else a debris FIELD in
    thing 0 WITH A LOAD LEFT (RRSIF_FIELD; an EMPTY one, TF_SALV clear, is
    no contact from the frame its last load is taken: 2026-12-18, 12.10.9);
    or None (with an enemy, or nothing). Its place is the thing's T >> 8,
    16 bits a word, as FLT copies it. COSMETIC: nothing in the tick reads it."""
    def at(c):
        return tuple((v >> 8) & 0xFFFF for v in c)
    if st.flags & SF_ENEMY:
        return None
    for th in st.thing[:2]:
        if th.tkind == TK_POD:
            return (RRSIF_FIELD | RRSIF_POD, th.trange, at(th.T))
    if st.lkind:
        return (RRSIF_LOCAL, st.lrange, at(st.L))
    th = st.thing[0]
    if th.tkind == TK_FIELD and (th.tflags & TF_SALV or not CONTACT_EMPTY_RULE):
        return (RRSIF_FIELD, th.trange, at(th.T))
    return None


CONTACT_EMPTY_RULE = True       # (2026-12-18) False: the rule before - a red arm
RRSIF_LOCAL, RRSIF_FIELD, RRSIF_POD = 4, 8, 16   # rrabi.inc's (frame_contact)


def frame_ai(st, fs):
    """(REGULUS-SPEC 13.1.1, 2026-12-13) RRSI_AI as FRAME publishes it after
    frame_comm: 0 with no enemy; AI_CIVIL while a PEACEFUL leave is under way
    (fs.calm) - VID's TARGET RUNNING is AI_FLEE's line, and its RESULT 3
    with any AI but AI_FLEE is a ship that LEFT (no TARGET JUMPED OUT, no
    target); else the enemy's AI state."""
    if not st.flags & SF_ENEMY:
        return 0
    return AI_CIVIL if fs.calm else st.ai


def hud_line(ai, result):
    """VID's message line (rrvidhud.inc vid_derive) for the instruments'
    AI and RESULT, the fight's half only: 3 TARGET JUMPED OUT a runner's
    jump, 0 for a ship that LEFT (RESULT 3, AI not AI_FLEE: 13.1.1), 9
    TARGET RUNNING for AI_FLEE, else None (the other lines' business)."""
    if result == RES_E_ESCAPED:
        return 3 if ai == AI_FLEE else 0
    if result:
        return result
    return 9 if ai == AI_FLEE else None


def frame_publish(st, fev, fev2, fs, g, mklines=False, fmt=RRF_2BPP):
    """-> dict(lines, marks, flash, sx): what FRAME writes from the state
    after the ticks since the last packet, whose events ORed are fev and
    fev2; fs is the FrameState it carries (mutated). fmt: the card's
    RRG_FMT, which only the guns' tracers read (a streak or a dot, 12.7.10.3)"""
    vw, vh = g[0], g[1]
    x0, y0 = vw >> 1, vh >> 1
    ps, es = st.pstat, st.estat
    lines, marks, fields = [], [], []

    def add(ln, ink):
        if len(lines) < 8:
            lines.append(ln + [ink])
    if vw:
        add([x0 - FL_XH, y0, x0 + FL_XH, y0], INK_X)
        add([x0, y0 - FL_XH // 2, x0, y0 + FL_XH // 2], INK_X)
        for n, b in enumerate(st.bolt):
            if not b.life:
                continue
            en = RRMK_ENEMY if b.flags & FK_ENEMY else 0
            if b.flags & FK_FLARE:
                h = frame_proj(b.pos[0] >> 8, b.pos[1] >> 8, b.pos[2] >> 8, g)
                if h is None:
                    continue
                marks.append([h[0], h[1], h[0], h[1], RRMK_FLARE | en, INK_FL])
                if mklines:
                    add([h[0] - 1, h[1], h[0] + 1, h[1]], INK_FL)
                continue
            ln = frame_slot(st, n, b, g)
            if ln is None:
                continue
            ink = INK_EB if en else INK_PB
            if b.flags & FK_MSL:
                marks.append(ln + [RRMK_MSL | en, ink])
                if not mklines:
                    continue
            add(ln, ink)
        nova = frame_nova(st, fs)       # (RR_SIMVER 85) CORONA's NOVA seen
        if fev & (EV_P_BEAM | EV_E_BEAM):
            e = frame_proj(st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8, g)
            bm = [w for w in ps.w if wk(w) == WK_BEAM and not w.kind & WK_GUN]
            if fev & EV_P_BEAM and bm and not nova:     # (RR_SIMVER 85: a NOVA's look is its burst)
                t = list(e) if e and fev & EV_P_BEAM_HIT else [x0, y0]
                if HEAT_ONE and all(fxof(w) == WK_FX_HEAT for w in bm):
                    # (A4, RR_ABI 79; plan 1.4) a HEAT beam - VIGIL held,
                    # CRESSET - is ONE line, its lower corner alternating
                    add([vw - (vw >> 2) if fs.vside else vw >> 2, vh - 1] + t, INK_PB)
                    fs.vside ^= 1
                else:
                    add([vw >> 2, vh - 1] + t, INK_PB)
                    add([vw - (vw >> 2), vh - 1] + t, INK_PB)
            if fev & EV_E_BEAM and e and not (ETRACE and egun_only(st)):
                if fev & EV_E_BEAM_HIT:
                    t = [x0, vh - 1]
                else:
                    t = list(frame_ebeam(st, e, g))
                add(list(e) + t, INK_EB)
        frame_dots(st, fev, fs, g, add, fmt)
    # RR_SIMVER 10: the explosions, the fields and the player's death burst
    pdie = frame_things(st, fs, fev, g, add, marks, fields) if vw else False
    h = lead_pip(st, g) if vw else None
    if h:                               # THE LEAD PIP (13.7): the last mark
        marks.append([h[0], h[1], h[0], h[1], RRMK_PIP, INK_DOT])
    # the flashes (the hull of a ship just killed: white; the player's
    # cockpit while its own death plays)
    fs.eflash = FL_FLASHN if fev & (EV_E_SHIELD | EV_E_HULL) else max(0, fs.eflash - 1)
    fs.pflash = FL_FLASHN if fev & (EV_P_SHIELD | EV_P_HULL) or pdie else max(0, fs.pflash - 1)
    frame_comm(st, fev, fev2, fs)
    plt, elt = lock_t(ps.w[1]), lock_t(es.w[1])     # (RR_SIMVER 25: the alt's own)
    lock = 0 if not st.plock else (2 if st.plock >= plt else 1)
    warn = 2 if st.elock >= elt else 0
    for b in st.bolt:
        if b.life and b.flags & FK_MSL and b.flags & FK_ENEMY and not b.flags & FK_DECOY:
            warn |= 1
    sx = dict(lock=lock,
              pammo=[st.pammo[n] if ps.w[n].ammo else 0xFF for n in range(2)],
              pflare=st.pflare, eflare=st.eflare,
              eammo=[st.eammo[n] if es.w[n].ammo else 0xFF for n in range(2)],
              fev=fev, fev2=fev2, comm=fs.comm, commn=fs.commn,
              pflash=fs.pflash, warn=warn, plock=st.plock, lockt=plt,
              route=st.proute if LAYOUT == 22 else 0,   # RRSX_ROUTE (TS_ROUTE, 19.2)
              parm=stat_armour(st.pstat), earm=stat_armour(st.estat),  # RRSX_PARM, _EARM
              tpilot=st.epilot)         # RRSX_TPILOT (RR_ABI 43, 13.5.2): 0 nobody
    sx['gauge'], sx['gval'] = frame_gauge(st)   # RRSX_GAUGE, _GVAL (RR_SIMVER 30)
    sx['util'], sx['unote'] = frame_util(st, fs)  # RRSX_UTIL, _UNOTE (RR_ABI 79)
    # RRSA (RR_SIMVER 10): the area things, raw, for the cockpit
    sa = dict(n=sum(1 for th in st.thing if th.tkind),
              things=[dict(kind=th.tkind, flags=th.tflags, range=th.trange,
                           pos=[th.T[0] >> 8, th.T[1] >> 8, th.T[2] >> 8],
                           age=th.tage, loot=th.tloot) for th in st.thing])
    fl0 = FL_FLASHN if fx_hull(st) else fs.eflash
    return dict(lines=lines, marks=marks[:4], flash=[fl0, 0], sx=sx, sa=sa, fields=fields)


def emit(outdir):
    """The FLT module's view of this file, as NASM (apps/regulus/rrflt.asm
    includes it): every offset of the state block, the constants, ATAB and
    the presets packed exactly as pack() lays them. Generated at build time
    into build/rrgen/ and never committed, so the layout is written once."""
    assert STATE_SIZE <= RRST_NAV, 'the block %d bytes: the NAV block is at %d' % (
        STATE_SIZE, RRST_NAV)
    assert RRST_NAV + nvb()['SIZE'] <= START_SIZE
    L = ['; GENERATED by tools/rrsim.py emit - do not edit, do not commit',
         'FSIM_VER equ %d' % RR_SIMVER,
         'FSIM_SIZE equ %d' % STATE_SIZE,
         'FSIM_START equ %d' % START_SIZE,
         'FSIM_NAV equ %d' % RRST_NAV,
         'FSIM_NVB equ %d' % nvb()['SIZE'],
         'FSIM_SPAWN equ %d' % nvb()['SPAWN'],
         'FNV_FLAGS equ %d' % nvb()['FLAGS'], 'FNV_JFUEL equ %d' % nvb()['JFUEL'],
         'FNV_SFUEL equ %d' % nvb()['SFUEL'], 'FNV_JCAP equ %d' % nvb()['JCAP'],
         'FNV_SCAP equ %d' % nvb()['SCAP'], 'FNV_ODDS equ %d' % nvb()['ODDS'],
         'FNV_FSTATE equ %d' % nvb()['FSTATE'], 'FNV_ADRIFT equ %d' % __import__('rrnav').FE_ADRIFT,
         'FNV_HERE equ %d' % nvb()['HERE'], 'FNV_P equ %d' % nvb()['P'], 'FNV_MODE equ %d' % nvb()['MODE'],
         'FEVT_PODBACK equ %d' % EVT_PODBACK,

         'FEVT_SELECT equ %d' % EVT_SELECT, 'FEVT_LANE equ %d' % EVT_LANE, 'FEVT_SYSREC equ %d' % EVT_SYSREC,
         'FEVT_ROUTE equ %d' % EVT_ROUTE, 'FEVT_PSTAT equ %d' % EVT_PSTAT,
         'FEVT_LAUNCH equ %d' % EVT_LAUNCH, 'FEVT_REFIT equ %d' % EVT_REFIT,
         'FROUTE_N equ %d' % ROUTE_N, 'FARMOUR_MAX equ %d' % ARMOUR_MAX,
         'FSPAWN_TSH equ %d' % SPAWN_TSH, 'FTIER_MAX equ %d' % TIER_MAX,
         'FSPAWN_N equ %d' % SPAWN_N, 'FSPAWN_PILOT equ %d' % (SPAWN_N - 1),
         'FPILOT_SKIRMISH equ %d' % PILOT_SKIRMISH,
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
    offsets('FSW_', WEAPON22 if LAYOUT == 22 else WEAPON21)
    offsets('FSP_', PROFILE)
    offsets('FSB_', BOLT)
    offsets('FST_', THING)
    for k, v in sorted(globals().items()):
        if (k.startswith(('IN_', 'EV_', 'EV2_', 'AI_', 'WK_', 'RES_', 'FK_', 'SF_', 'PSP_',
                          'TK_', 'TF_'))
                and isinstance(v, int)):
            L.append('F%s equ 0x%04X' % (k, v))
    for k in ('BOLT_FUSE', 'BOLT_SPARE', 'BUMP_DMG', 'BUMP_COOL', 'ALARM_SHIFT', 'FENCE',
              'R_BREAK', 'BREAK_TICKS', 'CHECK_EVERY', 'LOCK_T', 'MSL_TURN', 'MSL_QTERM',
              'MSL_FUSE', 'MSL_NEAR', 'FLARE_LIFE', 'FLARE_COOL', 'FLARE_FUSE',
              'FLARE_R', 'DECOY_CH', 'DECOY_E', 'RO_STAGES', 'ARRIVE_HU', 'LOCAL_DRAW_HU',
              'R_FIGHT', 'K_STATION', 'MDL_STATION', 'TH_N', 'NM_AREA', 'NM_JUMP', 'NM_LANE', 'EXPL_T',
              'EX_HULL', 'FX_NFRAG', 'FX_V0', 'FX_CORE', 'FD_FAR', 'FD_DRAW',
              'FD_SHARDS', 'FD_GLINTS', 'INK_GLINT', 'PD_Z', 'FX_ZMIN', 'FD_N', 'FD_N0',
              'FD_RMAX', 'HEAT_MAX', 'NOVA_SH', 'PAIR_DX', 'MSL_COOL', 'EMP_DELAY', 'EMP_DRAIN', 'EVT_RELOAD',
              'EVT_UTIL', 'UT_ON', 'EVT_POD', 'EVT_PICK', 'POD_BACK', 'POD_RAD',
              'LOOT_KILL', 'LOOT_CIVIL', 'LOOT_FUEL', 'POD_DRAW', 'MDL_POD', 'FL_UNOTEN', 'FL_JBLINK', 'RRUL_MNT',
              'RRUL_JAM', 'RRUL_BRN', 'RRUL_THS', 'RRUL_RPV', 'RRUL_LIT', 'RRUN_MANTLE',
              'RRUN_JAMON', 'RRUN_JAMOFF', 'RRUN_TURN', 'RRUN_OUTRANGE',
              'SPAWN_PARLEY', 'SPAWN_CIVIL', 'SPAWN_FIGHTS', 'SPAWN_PMASK', 'PARLEY_T', 'HOLD_HU', 'ESCAPE_HU', 'LEAVE_T', 'TALK_ENGAGE', 'TALK_LEAVE', 'TALK_FILL',
              'EVT_TALK', 'EVT_SALVAGE', 'SALV_ANIM', 'SALV_NP', 'SALV_TAIL', 'INK_SALV',
              'TK_WORK', 'SALV_LOCAL', 'WORK_POD', 'WORK_SKIM', 'EVT_HURT', 'HURT_HULL', 'HURT_SHIELD',
              'HURT_MAX', 'JINK_SH', 'PIP_DMIN'):
        L.append('F%s equ %d' % (k, globals()[k]))
    # (13.7) FLT's fl_pip takes a bolt's speed x 256 less E.z - pspeed in a
    # SIGNED word: a player's bolt (rrship's weapons) at most 64 hu a tick
    import rrship as _R
    assert all(r['rec']['speed'] <= 64 for r in _R.WEAPONS
               if r and r['rec']['kind'] & WK_MASK == WK_BOLT), 'a bolt past 64 hu a tick: fl_pip'
    L.append('FPOD_TRANGE equ %d' % rlen(0, 0, POD_BACK))   # (RR_SIMVER 33)
    assert 0 < POD_SPREAD < 256 and POD_SPREAD > 2 * (POD_RAD << 4)
    L.append('FPOD_SPREAD equ %d' % POD_SPREAD)              # (RR_SIMVER 48)
    L.append('FPOD_TRANGES equ %d' % rlen(POD_SPREAD, 0, POD_BACK))
    for i, (x, y) in enumerate(SALV_SRC):   # (RR_SIMVER 39) a salvage's starts
        L.append('FSALV_SRC%d equ %d' % (i, x | y << 4))
    for k in sorted(globals()):         # (RR_SIMVER 31) the utilities' kinds
        if k.startswith('UK_'):
            L.append('F%s equ %d' % (k, globals()[k]))
    ut = uterms()                       # ...and their numbers (rrship's)
    for k, v in sorted(ut.items()):
        if k == 'cspeed':
            L.append('FUT_CSPN equ %d' % v[0])
            L.append('FUT_CSPD equ %d' % v[1])
        else:
            L.append('FUT_%s equ %d' % (k.upper(), v))
    # RR_SIMVER 10: the field's tables (by the dead ship's model) and the
    # explosion's (FLT copies fx_dir and fd_shard into its scratch: FRAME
    # reads STATE, not the module)
    assert len(FIELD_RAD) == len(SALV_CH) == len(CARGO_CH) == len(PROFILES)
    assert TH_N == 2 and len(FX_DIR) == 16 and len(FD_SHARD) == 8
    # (RR_SIMVER 46) FLT's TF_IN takes trad << 4 as (trad << 8 | 4) >> 4, and
    # the salvage reach (rrship.salv_reach, nv_fsalvq) adds tage >> FD_DRIFT
    # in a BYTE: trad << 4 + 255 >> FD_DRIFT stays under 256
    assert max(FIELD_RAD + [POD_RAD]) < 16 and (max(FIELD_RAD) << 4) + (255 >> FD_DRIFT) < 256
    # FSIM_PRESETS (SHL's, plans/completed/REGULUS-SHARED-RAM-PLAN.md H1): the presets
    # alone - every other table FLT's, fenced out of a module that names none
    def flt(line):
        L.extend(['%ifndef FSIM_PRESETS', line, '%endif'])
    flt('fs_frad: db %s' % ', '.join(str(v) for v in FIELD_RAD))
    flt('fs_salv: db %s' % ', '.join(str(v) for v in SALV_CH))
    flt('fs_cargo: db %s' % ', '.join(str(v) for v in CARGO_CH))
    flt('fx_dir: db %s' % ', '.join(str(c) for d in FX_DIR for c in d))
    flt('fd_shard: db %s' % ', '.join(str(c) for d in FD_SHARD for c in d))
    L.append('FINK_FX0 equ %d' % INK_FX[0])
    L.append('FINK_FX1 equ %d' % INK_FX[1])
    L.append('FINK_FX2 equ %d' % INK_FX[2])
    L.append('FINK_SH0 equ %d' % INK_SHARD[0])
    L.append('FINK_SH1 equ %d' % INK_SHARD[1])
    L.append('FINK_FD0 equ %d' % INK_FD[0])
    L.append('FINK_FD1 equ %d' % INK_FD[1])
    for i, v in enumerate(INK_FD_HOT):      # (equs: FLT makes its own table)
        L.append('FINK_HOT%d equ %d' % (i, v))
    L.append('FFD_DRIFT equ %d' % FD_DRIFT)
    L.append('%%define FFD_ATAN %s' % ', '.join(str(v) for v in FD_ATAN))   # (FLT's table: fd_atan)

    def blob(label, spec, fill, out=L.append):
        rec = Rec(spec)
        fill(rec)
        buf = bytearray()
        _pack_into(buf, rec, spec)
        out('%s: db %s' % (label, ', '.join(str(b) for b in buf)))
    import rrship
    for d in (list(SHIPS.values()) + list(ENEMY_SHIPS.values())
              + [rrship.derive_fields(k) for k in range(rrship.CLASS_N)]):
        assert wk(d['w'][0]) != WK_MSL, 'a missile sits on the alt mount only'
        for w in d['w']:
            assert wk(w) != WK_MSL or (w['ammo'] and w['speed'] < 128 and w['area']
                                       and w['lead'] >> 4 and not w['life'] & 1), w
            assert wk(w) != WK_BOLT or w['area'], w     # (a bolt's fuse)
    flt('fs_atab: db %s' % ', '.join(str(v) for v in ATAB))
    nk = max(LOCAL_BUMP) + 1
    L.append('FS_NLKIND equ %d' % nk)
    flt('fs_lbump: dw %s' % ', '.join(str(LOCAL_BUMP.get(k, 0)) for k in range(nk)))
    L.append('FLB_RING equ %d' % LB_RING)
    L.append('FRING_IN equ %d' % RING_IN)
    L.append('FRING_OUT equ %d' % RING_OUT)
    L.append('FRING_D equ %d' % RING_D)
    L.append('FRING_PERSP equ %d' % RING_PERSP)
    assert len(ATAB) == 252 and max(ATAB) < 256
    # THE PLAYER'S PRESETS (RR_SIMVER 23): rrship's six CLASSES, derived
    # unloaded on stock parts (REGULUS-SPEC 19.3) - SETUP's YOU row, a run's
    # class, RRSN_PLAYER. Layout 21 (host only) keeps today's three.
    if LAYOUT == 22:
        players = [rrship.derive_fields(k) for k in range(rrship.CLASS_N)]
        L.append('%define FS_PNAMES ' + ', '.join("'%-7s'" % n for n in rrship.CLASS_NAMES))
        L.append('%define FS_PJCAP ' + ', '.join(str(rrship.jtank_of(k))   # RRSX_JCAP (27.5: units)
                                                 for k in range(rrship.CLASS_N)))   # (13.3.2)
    else:
        players = [SHIPS[nm] for nm in HOST_SHIPS]
    # FSIM_NOPRESETS (SHL's since RR_ABI 147, the plan's H2, REGULUS-SPEC
    # 3.2): no preset either - SHL reads FLT's out of FLT's image
    def pre(line):
        L.extend(['%ifndef FSIM_NOPRESETS', line, '%endif'])
    for i, d in enumerate(players):
        blob('fs_pship%d' % i, STAT, lambda r: set_stat(r, d), pre)
    if LAYOUT == 22:                    # (RR_SIMVER 31) each class's stock
        assert [UK_MANTLE, UK_THISTLE, UK_REPRIEVE] == [rrship.UT_MANTLE, rrship.UT_THISTLE,
                                                       rrship.UT_REPRIEVE]
        flt('fs_putil: db %s' % ', '.join(        # utilities' tick kinds
            str(putil_of(rrship.CLASSES[k]['util'])) for k in range(rrship.CLASS_N)))
    assert ROUTE_Q == (2, 3, 1)         # (FLT's split: plant x q >> 2, q by routing)
    assert len(ROUTE_DSTEP) == ROUTE_N and all(0 < v < 128 for v in ROUTE_DSTEP)
    L.append('%%define FROUTE_DSTEP %s' % ', '.join(str(v) for v in ROUTE_DSTEP))   # (74, 26.16)
    L.append('FEXT_TIER equ %d' % (EXT_TIER if EXT_RULE else 8))
    L.append('FHEAVY_K equ %d' % HEAVY_K)   # (26.19) fl_jam's SLOW HEAVY
    assert PITCH_RULE and not EPITCH_RULE, 'FLT: the player\'s pitch faster, the enemy\'s not'
    L.append('FPITCH_MASK equ %d' % PITCH_MASK)
    assert all(p['extend_t'] < 128 for p in PROFILES)  # (doubled in a byte)
    # THE ENEMY'S PRESETS: their mounts are rrship's ENEMY_FITS - rows of the
    # one weapon table, tuned (RR_SIMVER 25; rrship's selfcheck holds
    # ENEMY_SHIPS' records equal to them)
    for i, nm in enumerate(SHIP_NAMES):
        ed = dict(ENEMY_SHIPS[nm], w=[rrship.enemy_rec(i, 0), rrship.enemy_rec(i, 1)])
        blob('fs_eship%d' % i, STAT, lambda r: set_stat(r, ed), pre)
    for i, pr in enumerate(PROFILES):
        blob('fs_prof%d' % i, PROFILE, lambda r: set_prof(r, pr), flt)
    # (REGULUS-SPEC 26.6, wave A2) THE TIER SCALE: fs_tscale, 4 bytes a tier
    assert len(TS_FIELDS) == 4, 'fl_tier: a row is tier << 2'
    flt('fs_tscale: db %s' % ', '.join(str(v) for r in TIER_SCALE for v in r))
    # (RR_SIMVER 70, REGULUS-SPEC 26.14) THE TIER'S MINIMUM STEP: fs_tstep,
    # fs_tscale's shape (a row tier << 2; armour's column 0), refused when
    # the proof fails - a row added to ENEMY_SHIPS or a scale that breaks
    # the order breaks make
    _tb = tier_order_problems()
    assert not _tb, 'the tier minimum step: %d failures: %s' % (len(_tb), _tb[:4])
    _tc = tier_curve_problems()         # (RR_SIMVER 74, 26.16)
    assert not _tc, 'the tier curve: %s' % _tc[:4]
    assert len(TIER_STEP[0]) == 4 and all(r[3] == 0 for r in TIER_STEP)
    flt('fs_tstep: db %s' % ', '.join(str(v) for r in TIER_STEP for v in r))
    # (RR_SIMVER 67, REGULUS-SPEC 26.13) THE TIER'S SKILL: fs_tskill, 4
    # bytes a tier (FTSK_*: fl_tsk's row is etier << 2), and the jink's shift
    assert len(TS_SKILL) == 4, 'fl_tsk: a row is etier << 2'
    _ts = tier_skill_problems()         # (RR_SIMVER 73, 26.15)
    assert not _ts, 'the tier skill: %s' % _ts[:4]
    for i, f in enumerate(TS_SKILL):
        L.append('FTSK_%s equ %d' % (f, i))
    L.append('FEV_JK equ %d' % EV_JK)
    flt('fs_tskill: db %s' % ', '.join(str(v) for r in TIER_SKILL for v in r))
    # (RR_SIMVER 61, REGULUS-SPEC 26.2) THE AI TIER TABLE: fs_ait, a row a
    # tier in AIT_FIELDS' order (FAIT_*), and the pressure's and the park's
    # constants
    for i, f in enumerate(AIT_FIELDS):
        L.append('FAIT_%s equ %d' % (f, i))
    L.append('FAIT_SIZE equ %d' % len(AIT_FIELDS))
    assert len(AIT_FIELDS) == 8, 'fl_ait: a row is etier << 3'
    flt('fs_ait: db %s' % ', '.join(str(v) for r in AIT for v in r))
    for k in ('PM_NONE', 'PM_BORESIGHT', 'PM_STRAFE', 'PM_STANDOFF', 'PRESS_SH', 'PRESS_DECAY',
              'PRESS_MASK', 'PARK_SH'):
        L.append('F%s equ %d' % (k, globals()[k]))
    L += area_emit()
    L.append('FS_NSHIP equ %d' % len(SHIP_NAMES))      # the ENEMY's presets
    L.append('FS_NENEMY equ %d' % ENEMY_N)              # ...SETUP's ENEMY row's
    L.append('FSPAWN_LIV equ %d' % SPAWN_LIV)           # (RR_SIMVER 42, 19.9.4)
    L.append('FSPAWN_END equ %d' % SPAWN_END)           # (RR_SIMVER 77, 26.18)
    L.append('FSPAWN_CMASK equ %d' % SPAWN_CMASK)
    L.append('FTIER_END equ %d' % TIER_END)
    L.append('FS_NPSHIP equ %d' % len(players))         # the PLAYER's (classes)
    L.append('FS_NPROF equ %d' % len(PROFILES))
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
    holds one SEGMENT of a flight (REGULUS-SPEC 15.4): from its setup or -
    RRSRF_MID, after the ring filled - from the 256th tick RRSR_T0; either
    way FLT copied the start state (both blocks: 1,024 bytes) to RRST_RSTART,
    and `start` is it (a Rec with its nav). Then the inputs, one a tick."""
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
    rs = K['RRST_RSTART']
    start = unpack_start(seg[rs:rs + START_SIZE])
    return pl, en, seed, ins, bool(flags & K['RRSRF_FULL']), start


def ring_events(seg):
    """The EVENTS in FLT's ring (hold-0 records, REGULUS-SPEC 17.14) -> {tick
    index: [(id, bytes)]}, as record() takes them: EVT_SELECT and EVT_ROUTE
    as (0, id | byte << 8); EVT_LANE as (0, (80h | length) | node << 8);
    EVT_PSTAT (RR_SIMVER 23) as (0, 6) and 22 records of (0, two bytes).
    EVT_SYSREC's parts are SHL's to write (the record is RRST_SYS): skipped."""
    K = _abi()
    r = K['RRST_REC']
    n = struct.unpack_from('<H', seg, r)[0]
    p, i, k, out = r + K['RRSR_DATA'], 0, 0, {}
    while k < n:
        hold, w = struct.unpack_from('<BH', seg, p)
        p += 3
        k += 1
        if hold:
            i += hold
            continue
        eid = w & 0xFF
        if eid == EVT_PSTAT:
            blk = bytearray()
            for _ in range(STAT_SIZE // 2):
                blk += struct.pack('<H', struct.unpack_from('<H', seg, p + 1)[0])
                p += 3
                k += 1
            out.setdefault(i, []).append((EVT_PSTAT, bytes(blk)))
        elif eid == EVT_RELOAD:         # (RR_SIMVER 30) two records
            w2 = struct.unpack_from('<H', seg, p + 1)[0]
            p += 3
            k += 1
            out.setdefault(i, []).append((EVT_RELOAD, bytes([w >> 8, w2 & 0xFF, w2 >> 8])))
        elif eid == EVT_HURT:           # (RR_SIMVER 55) two records: (0, 16 |
            w2 = struct.unpack_from('<H', seg, p + 1)[0]    # kind), (0, amount)
            p += 3
            k += 1
            out.setdefault(i, []).append((EVT_HURT, bytes([w >> 8, w2 & 0xFF])))
        elif eid & 0x80:
            out.setdefault(i, []).append((EVT_LANE, bytes([w >> 8, eid & 0x7F])))
        elif eid in (EVT_SELECT, EVT_ROUTE, EVT_UTIL, EVT_POD, EVT_PICK, EVT_SALVAGE):
            out.setdefault(i, []).append((eid, bytes([w >> 8])))
    return out


def ring_to_rrc(seg, out=None):
    """A guest flight's ring -> an .RRC recording and the final state."""
    pl, en, seed, ins, full, st0 = from_ring(seg)
    # the head's enemy byte is the ring's (RRSR_ENEMY): a Skirmish's enemy
    # ship, 0FFh a flight of no Skirmish - FLT writes it so at the setup
    # (REGULUS-SPEC 12.8.1); it was SETUP's enemy row, patched here and in
    # SHL's F9 by whether the start state held an enemy
    data, fin = record(st0, ins, pl << 8 | en, events=ring_events(seg))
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
    for pl in HOST_SHIPS:
        for en in SHIP_NAMES[:ENEMY_N]:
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


# ---------------------------------------------------------------------------
# TIME TO KILL (REGULUS-SPEC 26.5, wave A0): the measure every combat balance
# is read off. HOST ONLY - nothing here is emitted, nothing moves a guest
# byte. `rrsim.py ttk` flies, for each BAND of the run, every class the
# ladders fly there against the band's player FIT, under four POLICIES, and
# prints the time to a result; `ttk --check` holds it to TTK_TARGET.
# ---------------------------------------------------------------------------

# THE BANDS: rrnav.LADDER_BANDS' cut (where the ladders' classes change), and
# END - the REGULUS end missions' KILL steps (25.8) at the REGULUS node's tier
TTK_BANDS = (('EARLY', (0, 1, 2)), ('MID', (3, 4)), ('LATE', (5, 6, 7)), ('END', (TIER_END,)))
TTK_POLICIES = ('ENGAGE', 'PARK', 'JOUST', 'PASSIVE')
TTK_CAP = 450 * 36              # ticks: a fight still going at ~445 s is a TIMEOUT
TTK_SEEDS = 24                  # `ttk`'s default; `--check` flies TTK_CHECK_SEEDS
TTK_CHECK_SEEDS = 6

# HUMAN_K: a person's seconds over the bot's, on the same matchup and seed.
# FITTED (2026-12-12, REGULUS-SPEC 26.11): the median of the owner's five
# F9 QUICK SKIRMISH recordings (stock WREN v tier-0 RAIDER x4 and PROWLER,
# all won; human/bot 0.80, 1.32, 1.44, 1.57, 2.46) - `rrsim.py ttk --human
# DIR` replays every Skirmish .RRC in DIR, flies the bot (ENGAGE) from each
# one's start state and seed, and prints the median ratio. It was 1.6, a
# placeholder from the scratch probe. Every target below is in HUMAN
# seconds, so the bot's are multiplied by this before they are compared.
HUMAN_K = 1.44
HUMAN_K_FITTED = True           # the recordings' fit (26.11), not a placeholder

# THE REFERENCE PILOT (REGULUS-SPEC 26.12, the owner's go-ahead 2026-12-12;
# 26.17, 2026-12-14): who flies the player's side of every ttk fight and
# balance bench, and the factor that turns its seconds into a person's.
# PERSON (the default since 26.17) is made of key presses with a person's
# reaction, the enemy ship as its deadband and only what the screen shows,
# so a fast turn overshoots as the owner's did; its factor is fitted
# THROUGH the bot (the owner's recordings are RR_SIMVER 65 and no longer
# replay): on their matchups (stock WREN v the tier-0 RAIDER x4 and
# PROWLER, 120 fights) PERSON / BOT is 1.74 where the owner / BOT was
# HUMAN_K 1.44, so PERSON_K = 1.44 / 1.74 (RR_SIMVER 75; 1.65 at 74) - slower than the
# owner. 26.17.2's ANTICIPATION (2026-12-14) made it quicker: PERSON / BOT
# 1.30 on the same 120 fights (the median of the ratios: 1.70 without it),
# so PERSON_K = 1.44 / 1.30 = 1.10 - a little QUICKER than the owner. HUMAN is 26.12's damped reference - lagged, PREDICTING (it extrapolates the
# enemy's world position even off the screen), a person's input rate - its
# own fit over the five recordings, HUMAN_PILOT_K; BOT is wave A0's ENGAGE
# bot, scaled by HUMAN_K (`ttk --pilot BOT`); LAG is 26.11's undamped probe
# (no factor fitted: a red arm, not a measure).
HUMAN_PILOT_K = 1.0
PERSON_K = 1.10
TTK_PILOTS = {'PERSON': (lambda: Person(), 'PERSON_K'),
              'HUMAN': (lambda: Human(), 'HUMAN_PILOT_K'),
              'BOT': (lambda: Bot(1), 'HUMAN_K'),
              'LAG': (lambda: LagBot(), None)}
TTK_PILOT = 'PERSON'


def ttk_pilot():
    """A fresh player for one fight, by TTK_PILOT."""
    return TTK_PILOTS[TTK_PILOT][0]()


def ttk_k():
    """The factor from the pilot's seconds to a person's (1.0 for LAG)."""
    n = TTK_PILOTS[TTK_PILOT][1]
    return globals()[n] if n else 1.0

# THE ACCEPTANCE TABLE (26.5), HUMAN seconds: the ENGAGE median's range, its
# 90th percentile's ceiling, the passive player's time to die over the
# ENGAGE median at least, and whether the exploit rule binds (PARK's median
# >= ENGAGE's x EXPLOIT_K, or PARK's LOST share EXPLOIT_LOST points over
# ENGAGE's; END also PARK's WON share no higher than ENGAGE's)
# COMBAT BALANCE PASS 1 (RR_SIMVER 73, REGULUS-SPEC 26.15) moved MID, LATE
# and END: the bands fly UPGRADED fits (ttk_fits), and the owner's design is
# now that upgrades decide a fight ("upgrades need to help these fights")
# and that a fight is decided by flying, not outlasted: the END MISSION's
# fights stalemated at the playbot's 3.7-minute cap. The upgraded fit's
# fight is short; the STOCK ship's at the same tiers is the long one
# (`rrsim.py balance`: a stock WREN's MID fights 197-226 s, won 73% / 45%).
# Was MID 105-210 / 280, LATE 180-300 / 380, END 240-360 / 450.
# COMBAT BALANCE PASS 2 (RR_SIMVER 74, 26.16; the owner: "the enemy ships
# scale up too much for current player ships to handle"): LATE's median
# floor 45 -> 30 s - the hull row's tiers 5-6 are 160/210% (were 300/340%),
# so the upgraded LATE fit (SCEPTRE, grade 2) kills its tier-5-7 fights in
# 37 s on the median; the stock fits are the long fights there (175-265 s).
TTK_TARGET = {
    'EARLY': dict(med=(25, 75), p90=110, ttd=2.0, exploit=False, parkwin=False),
    'MID': dict(med=(25, 90), p90=180, ttd=1.5, exploit=True, parkwin=False),
    'LATE': dict(med=(25, 90), p90=180, ttd=1.2, exploit=True, parkwin=False),
    'END': dict(med=(10, 45), p90=90, ttd=1.0, exploit=True, parkwin=True),
}
# (RR_SIMVER 81, REGULUS-SPEC 26.5.1; the owner, 2026-12-16: "1 minute all
# the way through, and then 1-2 for the Regulus battles, seems about right
# now") MID and LATE (25, 90) / 180, END (10, 45) / 90 a fight - an END
# mission is three of them, so 30-135 s a battle. Until 81: MID (55, 150) /
# 240, LATE (30, 180) / 300, END (10, 220) / 300. Measured on these fits
# (PERSON, a fresh rack, 6 seeds): EARLY 35 / 101, MID 39 / 102 (66 / 143
# at 80: VIGIL up to the FLINT's curve), LATE 37 / 79, END 16 / 22. The
# fits below are a BOUGHT weapon's; the owner's own fight - a FLINT graded
# up the ladder - is TTK_MINUTE's (ttk_ladder)
# (RR_SIMVER 79, REGULUS-SPEC 12.7.2.3) EARLY's floor back up 8 -> 25: the
# LURCHER at 60, the PERSON's median EARLY fight is 28 s with a FULL rack
# (this table: one fight, a fresh rack each), 53 s with the rack carried over
# between dockings (ttk_carry, CARRY_N 8) - inside the old 45-75. The check
# stays on the fresh rack, the short end of the two.
# (RR_SIMVER 78, REGULUS-SPEC 12.7.2.2) EARLY's median floor 45 -> 8 human s:
# the EARLY fits are the stock WREN and CORSAIR, whose LURCHERs now hit for
# 100 and are flared 64/256 - two that land are a tier-0/1 enemy's whole
# pool, so the PERSON's median EARLY fight is its opening volley (11 s; 57 at
# 77), its 90th still 61 s. The owner's missile proposal (REGULUS-CREDITS-
# PLAN R3.5) is what moved it: the floor follows it, the ceiling and p90 stay
# (RR_SIMVER 77, REGULUS-SPEC 26.18) END's median floor 60 -> 10 human s: the
# END fights are NIMBLE rosters at the END tier S now - a light hull (125%)
# that hits hard (120 /64), where the heavies' 280% hull was the clock
# (26.16) - and the band's fit is the UPGRADED one (a SCEPTRE at grade 2),
# which decides them in ~15 s; the close END fights are the QUICK SKIRMISH
# grades' (a class's own guns: 26.18's tables)
EXPLOIT_K = 1.25
EXPLOIT_LOST = 20               # points
# (RR_SIMVER 74, 26.16) A FIGHT OVER BEFORE IT HAS TACTICS: a matchup the
# player wins EVERY time and loses NOTHING in, under EXPLOIT_QUICK human s
# on the median, both parked and engaged, has no better way to fight - the
# enemy is dead before a parked answer (park_t) can matter. Measured: the
# MID and LATE CORSAIR v the tier-3-7 fighter, 36 / 47 s and 26 / 26 s, won
# 100%, lost 0% - parking 'beat' engaging by ten seconds of approach.
# And parking is not the better way when it wins LESS or loses MORE (the
# rule's other two lines judge by how much; this by which way)
EXPLOIT_QUICK = 60


def _ttk_rec(cls, gun=0, alt=0, gup=(), aup=(), sup=(), pup=()):
    """A SHIP RECORD (rrship's dict: what new_state flies through
    player_stat, rrship.derive_fields after ship_clean) for TTK_FITS."""
    import rrship as R
    k = R.CLASS_NAMES.index(cls)
    up = lambda u: (list(u) + [0, 0])[:2]
    return dict(cls=k, parts=[gun, alt, 0, 0, 0, 0],
                upg=up(gup) + up(aup) + up(sup) + up(pup), util=[0, 0], name=cls)


def ttk_fits():
    """THE PLAYER'S FIT by band (26.5's TTK_FITS): EARLY a WREN and a CORSAIR
    as NEW RUN fits them (stock); MID a tier-3 shop's weapon - VIGIL on the
    gun, the CORSAIR STARLING on its alt (the WREN's light alt takes none) -
    and grade-1 upgrades; LATE and END a tier-5 weapon, SCEPTRE, and grade 2."""
    import rrship as R
    u = R.up
    out = {'EARLY': [_ttk_rec('WREN'), _ttk_rec('CORSAIR')]}
    for band, g, gun in (('MID', 1, R.W_VIGIL), ('LATE', 2, R.W_SCEPTRE), ('END', 2, R.W_SCEPTRE)):
        gup = (u(R.UP_RATE, g), u(R.UP_POWER, g))
        sup = (u(R.UPS_CAPACITY, g),)
        pup = (u(R.UPP_OUTPUT if g > 1 else R.UPP_STORE, g),)
        out[band] = [
            dict(_ttk_rec('WREN', gun, 0, gup, (), sup, pup), name='WREN.%s' % R.WEAPONS[gun]['label']),
            dict(_ttk_rec('CORSAIR', gun, R.W_STARLING, gup, (u(R.UP_MAGAZINE, g), u(R.UP_SEEKER, g)),
                          sup, pup),
                 name='CORSAIR.%s.STL' % R.WEAPONS[gun]['label'])]
    return out


# THE OWNER'S MINUTE (RR_SIMVER 81, REGULUS-SPEC 26.5.1): the FLINT graded up
# the ladder band by band (RATE + POWER g, SHIELD CAPACITY g, OUTPUT
# min(g, 3); the CORSAIR's stock LURCHER with POWER g) - EARLY stock, MID
# grade 2, LATE 4, END 5 - flown by the PERSON with the rack CARRIED
# (ttk_carry): the carried ENGAGE median of EARLY, MID and LATE in
# TTK_MINUTE['band'] human s, END's a fight in TTK_MINUTE['end'] (three a
# battle). Measured at 81: EARLY 62, MID 64, LATE 64, END 24 (72 a battle)
TTK_LADDER = (('MID', 2), ('LATE', 4), ('END', 5))
TTK_MINUTE = dict(band=(40, 90), end=(15, 40))


def ttk_ladder():
    """THE OWNER'S FIT by band (TTK_MINUTE): ttk_fits' shape, a FLINT on
    the gun graded TTK_LADDER's grade."""
    import rrship as R
    u = R.up
    out = {'EARLY': [_ttk_rec('WREN'), _ttk_rec('CORSAIR')]}
    for band, g in TTK_LADDER:
        gup = (u(R.UP_RATE, g), u(R.UP_POWER, g))
        sup = (u(R.UPS_CAPACITY, g),)
        pup = (u(R.UPP_OUTPUT, min(g, 3)),)
        out[band] = [dict(_ttk_rec('WREN', R.W_FLINT, 0, gup, (), sup, pup), name='WREN.FLN%d' % g),
                     dict(_ttk_rec('CORSAIR', R.W_FLINT, 0, gup, (u(R.UP_POWER, g),), sup, pup),
                          name='CORSAIR.FLN%d' % g)]
    return out


def ttk_classes(band):
    """-> [(row, profile)] the band flies: every faction's ladder, its three
    slots (profile = slot, as every encounter table authors it) and two
    candidates; END the six end missions' fights (rrenc.PILOT_SETS: their
    ship, its row's own profile - an END ship flies its own, 26.18)."""
    if band == 'END':
        import rrenc
        out = []
        for sd in rrenc.PILOT_SETS:
            for x in sd['msns'][0]['steps']:
                if x.get('spawn'):
                    out.append((x['ship'] & SPAWN_CMASK, ENEMY_SHIPS[SHIP_NAMES[
                        x['ship'] & SPAWN_CMASK]]['profile']))     # (26.18: its own)
        return sorted(set(out))
    import rrnav
    b = [n for n, _ in TTK_BANDS].index(band)
    return sorted({(r & 0x7F, slot) for f in rrnav.LADDER.values()
                   for slot, cand in enumerate(f[b]) for r in cand})


def spawn_end(st, row, prof, pos, tier):
    """A ttk / bench fight's spawn record (faction 0): tier TIER_END is an END
    fight (26.18) - the ship byte's SPAWN_END over the node's tier 7, as an
    END step's"""
    if tier == TIER_END:
        spawn_record(st, row | SPAWN_END, prof, pos, 0, TIER_MAX)
    else:
        spawn_record(st, row, prof, pos, 0, tier)


def ttk_input(st, policy, bot):
    """One tick's input word under a POLICY: ENGAGE the bot (pursue, half
    speed inside 2,600 hu, fire in the cone); PARK the same aim and fire with
    the throttle held to 0; JOUST full speed, passes; PASSIVE flies as ENGAGE
    and never fires (the enemy's time to kill the player)."""
    inp = bot(st)
    if policy == 'PARK':
        inp &= ~(IN_THR_UP | IN_THR_DN)
        if st.pspeed > 0:
            inp |= IN_THR_DN
    elif policy == 'JOUST':
        inp &= ~(IN_THR_UP | IN_THR_DN)
        if st.pspeed < st.pstat.speed_max:
            inp |= IN_THR_UP
    elif policy == 'PASSIVE':
        inp &= ~(IN_FIRE1 | IN_FIRE2)
    return inp


def ttk_fight(fit, row, prof, tier, seed, policy, cap=TTK_CAP, alt=None):
    """One fight: `fit` (a ship record) against row `row` flown by profile
    `prof` at danger `tier`, spawned as a Skirmish's enemy is (draw 0, 2 km
    ahead). -> (ticks, result, player points lost, AI state ticks). `alt`
    (RR_SIMVER 79, ttk_carry): the ALT mount's rounds at the start in place
    of a full rack - and the rounds left are returned as a fifth term."""
    st = _new_player(fit, seed)
    if alt is not None:
        st.pammo = [st.pammo[0], min(alt, st.pammo[1])]
    d = draw(st)
    pos = ((d - 128) * 12, ((d & 15) - 8) * 40, 4000)
    spawn_end(st, row, prof, pos, tier)
    take_spawn(st)
    bot = ttk_pilot()
    ai = [0] * len(AI_NAMES)
    lost = 0
    n = 0
    while n < cap and not st.result:
        if policy != 'PASSIVE':
            for eid, data in bot_utils(st):
                apply_event(st, eid, data)
        inp = ttk_input(st, policy, bot)
        if policy != 'PASSIVE' and bot_burn(st):
            inp |= IN_BURN
        s0 = st.pshield + st.phull
        tick(st, inp)
        lost += max(0, s0 - st.pshield - st.phull)
        ai[st.ai] += 1
        n += 1
    if alt is not None:
        return n, st.result, lost, ai, st.pammo[1]
    return n, st.result, lost, ai


# THE RACK CARRIED OVER (RR_SIMVER 79; the owner, 2026-12-14: "a full rack
# each fight is not the real state - a player who fires both missiles is out
# until they restock"): ttk_run's fights flown as CHAINS of CARRY_N fights
# between two dockings - the alt rack carried from fight to fight, refilled
# from the RESERVE between fights (12.7.11: EVT_RELOAD, no enemy present),
# rack and reserve full again only at a docking (REARM). CARRY_N is the honest
# player's fights a system (rrecon, REGULUS-CREDITS-PLAN R3.2: ~7.9), a
# system's one docking. A host instrument: no check reads it.
CARRY_N = 8


def _carry_alt(fit):
    """-> (the alt mount's full rack, its reserve) for a ttk fit record"""
    import rrship as R
    parts, upg = fit['parts'], fit['upg']
    f = R.mount_fit(fit['cls'], R.PS_ALT, parts[R.PS_ALT], upg[2:4])
    if f is None:
        return 0, 0
    wid, ups, rack = f
    full = R.WEAPONS[wid]['rack'] if rack is None else rack
    return full, R.reserve(wid, ups, full) if full else 0


def _carry_job(a):
    band, fit, rows, tiers, s, pol, chain, cap = a
    full, rsv = _carry_alt(fit)
    rack, out = full, []
    for i in range(chain):
        row, prof = rows[(s * chain + i) % len(rows)]
        r = ttk_fight(fit, row, prof, tiers[(s + i) % len(tiers)], s * 101 + i, pol, cap, alt=rack)
        rack = r[4]
        take = min(full - rack, rsv)        # the reserve refills the rack
        rack, rsv = rack + take, rsv - take
        out.append(((band, fit['name'], row, prof, pol), r[:4]))
    return out


def ttk_carry(seeds=TTK_SEEDS, bands=None, policies=('ENGAGE',), chain=CARRY_N, jobs=None,
              cap=TTK_CAP, fits=None):
    """ttk_run's table flown as chains (above) -> the same {key: [(ticks,
    result, lost, ai)]}: `seeds` chains of `chain` fights a fit and policy,
    seed s starting at the band's matchup s x chain; `fits` ttk_fits()'s
    shape (ttk_ladder's: TTK_MINUTE)"""
    fits = fits or ttk_fits()
    work = []
    for band, tiers in TTK_BANDS:
        if bands and band not in bands:
            continue
        rows = ttk_classes(band)
        for fit in fits[band]:
            for pol in policies:
                for s in range(1, seeds + 1):
                    work.append((band, fit, rows, tiers, s, pol, chain, cap))
    if jobs is None:
        jobs = min(4, os.cpu_count() or 1)
    if jobs > 1:
        import multiprocessing
        with multiprocessing.Pool(jobs) as pool:
            res = pool.map(_carry_job, work)
    else:
        res = [_carry_job(a) for a in work]
    out = {}
    for lst in res:
        for k, r in lst:
            out.setdefault(k, []).append(r)
    return out


# THE VIEW (combat balance pass 1, REGULUS-SPEC 26.15): the enemy is ON
# SCREEN while it is ahead of the player and inside the view's half-angles -
# rrtables.TAN_V (0.40) up and down, and 4:3 of it (0.533) across; inside
# the CONE while it is within 45 degrees of the nose (max(|x|, |y|) < z) -
# where a turn of a second or so puts it on screen. Host statistics only.
VIEW_TV = (2, 5)                # |y| x 5 < z x 2: tan 0.40
VIEW_TH = (8, 15)               # |x| x 15 < z x 8: tan 0.533


def on_view(x, y, z):
    """The point (hu, the player's frame) is on the player's screen."""
    return z > 0 and abs(y) * VIEW_TV[1] < z * VIEW_TV[0] and abs(x) * VIEW_TH[1] < z * VIEW_TH[0]


def on_screen(st):
    """-> 2 the enemy (st.P, the player's frame) is on the player's
    screen, 1 inside the 45-degree cone only, 0 neither."""
    x, y, z = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
    if z <= 0:
        return 0
    if abs(y) * VIEW_TV[1] < z * VIEW_TV[0] and abs(x) * VIEW_TH[1] < z * VIEW_TH[0]:
        return 2
    return 1 if max(abs(x), abs(y)) < z else 0


def fight_stats(fit, row, prof, tier, seed, policy='ENGAGE', cap=TTK_CAP, jink=False,
                route=ROUTE_BAL):
    """One fight as ttk_fight flies it (a ship record against row `row`,
    profile `prof`, danger `tier`, a Skirmish's spawn, the ttk pilot), with
    the STATISTICS a balance is read off -> dict: ticks, res (RES_*), lost
    (the player's shield + hull points taken), pool (its shield + hull at
    the start), dealt (the enemy's taken), scr / cone (ticks the enemy was
    on screen / inside the 45-degree cone, on_screen), away (26.19: ticks
    the player was behind the enemy, lz < 0), eshots / ehits (the
    enemy's beam shots and hits), free / regen (COMBAT BALANCE PASS 2,
    26.16: ticks the player's shield delay had run out / ...and its shield
    was under its max - the ticks it was RECHARGING). `jink`: the run's
    perk (PSP_JINK); `route` the player's ROUTING, held the whole fight."""
    st = _new_player(fit, seed)
    if jink:
        st.pstat.profile |= PSP_JINK
    st.proute = route
    d = draw(st)
    pos = ((d - 128) * 12, ((d & 15) - 8) * 40, 4000)
    spawn_end(st, row, prof, pos, tier)
    take_spawn(st)
    bot = ttk_pilot()
    o = dict(ticks=0, res=RES_NONE, lost=0, dealt=0, scr=0, cone=0, eshots=0, ehits=0,
             free=0, regen=0, pool=st.pshield + st.phull, keys=0, over=0, ontgt=0, efire=0,
             away=0)
    hands = HandStats()
    n = 0
    while n < cap and not st.result:
        if policy != 'PASSIVE':
            for eid, data in bot_utils(st):
                apply_event(st, eid, data)
        inp = ttk_input(st, policy, bot)
        if policy != 'PASSIVE' and bot_burn(st):
            inp |= IN_BURN
        hands.step(st, inp)
        s0, e0 = st.pshield + st.phull, st.eshield + st.ehull
        tick(st, inp)
        o['lost'] += max(0, s0 - st.pshield - st.phull)
        o['dealt'] += max(0, e0 - st.eshield - st.ehull)
        v = on_screen(st)
        o['scr'] += v == 2
        o['cone'] += v >= 1
        if st.events & EV_E_BEAM:
            o['eshots'] += 1
            o['ehits'] += bool(st.events & EV_E_BEAM_HIT)
        if st.events & (EV_E_BEAM | EV_E_BOLT) or st.events2 & EV2_E_MSL:
            o['efire'] += 1             # (26.18) every mount's shot
        o['away'] += st.T[2] < 0        # (26.19) the player behind the enemy
        if not st.pdelay:
            o['free'] += 1
            o['regen'] += st.pshield < st.pstat.shield_max
        n += 1
    o['ticks'], o['res'] = n, st.result
    o['keys'], o['over'], o['ontgt'] = hands.keys, hands.over, hands.ontgt
    return o


class HandStats(object):
    """THE HANDS' STATISTICS (26.17; host only), read off the TRUE state
    whoever flies: `keys` the steering keys' changes (the four turn bits
    as one value, as the owner's recordings are counted: a jitter measure),
    `over` OVERSHOOTS - a turn key held toward an enemy off the ship on
    that axis (past its drawn extent, ship_ext) until the
    aim is past the ship's FAR side, once a press - and `ontgt` the ticks
    the nose was on the ship on both axes."""

    def __init__(self):
        self.keys = self.over = self.ontgt = 0
        self.prev = None
        self.armed = [False, False]     # yaw, pitch: this press began off the ship

    def step(self, st, inp):
        s = inp & STEER_KEYS
        if self.prev is not None and s != self.prev:
            self.keys += 1
        ds = held_axes(inp)
        dp = held_axes(self.prev or 0)
        self.prev = s
        if not st.flags & SF_ENEMY:
            return
        x, y, z = st.P[0] >> 8, st.P[1] >> 8, st.P[2] >> 8
        ext = ship_ext(st.range, st.estat.hit_radius, z)
        self.ontgt += z > 0 and abs(x) <= ext and abs(y) <= ext
        for n, a, e in ((0, 1, x), (1, 0, y)):      # (held_axes: pitch 0, yaw 1)
            d = ds[a]
            if d != dp[a]:
                self.armed[n] = bool(d) and z > 0 and e * d > ext
            elif d and self.armed[n] and z > 0 and e * d < -ext:
                self.over += 1
                self.armed[n] = False


# THE BALANCE BENCH (combat balance pass 1, 26.15): `rrsim.py balance` -
# fits against the dogfight rows across the tiers, every number above.
BAL_ROWS = ('picket', 'prowler', 'cutter', 'raider', 'lantern', 'talon', 'gunship', 'warden')


def bal_fit(cls, gun=0, gup=(), sup=(), dup=0, util=None, name=None):
    """A ship record for the bench: `cls` with the gun `gun` (0 stock) and
    its upgrades, the SHIELD part's, the DRIVE byte."""
    r = _ttk_rec(cls, gun, 0, gup, (), sup, ())
    r['dup'] = dup
    if util is not None:
        r['util'] = list(util)
    r['name'] = name or cls
    return r


def bal_fits(which='stock'):
    """-> [(name, record, jink)]: 'stock' the three starters' classes as
    NEW RUN fits them; 'wren' a WREN stock and with each upgrade alone (the
    gun a FLINT, so its grades are read), and all of them."""
    import rrship as R
    u = R.up
    if which == 'stock':
        return [(c, bal_fit(c), False) for c in ('WREN', 'KITE', 'CORSAIR')]
    if which.startswith('skirm'):       # (26.16) QUICK SKIRMISH's PLAYER
        cls = (which.split(':') + ['WREN'])[1].upper()  # TIER: STOCK, 1, 2, 3
        k = R.CLASS_NAMES.index(cls)
        out = [(cls, bal_fit(cls), False)]
        for g in range(1, R.SKIRM_TIER_MAX + 1):
            f = R.skirm_fit(k, g)
            out.append(('%s G%d' % (cls, g), dict(f, name='%s G%d' % (cls, g)), bool(f['jink'])))
        return out
    base = which.upper()
    gun = R.W_VIGIL if base.endswith('+V') else 1      # FLINT (its grades read)
    cls = base.split('+')[0]
    fl = R.WEAPONS[gun]['label']
    out = [(cls + '.' + fl, bal_fit(cls, gun), False),
           # (12.7.5.3, 2026-12-14) the TOP grade, 5 - the old grade 3's effect
           ('TURN5', bal_fit(cls, gun, dup=5), False),
           ('SPEED5', bal_fit(cls, gun, dup=5 << 4), False),
           ('RATE5+PWR5', bal_fit(cls, gun, (u(R.UP_RATE, 5), u(R.UP_POWER, 5))), False),
           ('SHLD CAP5', bal_fit(cls, gun, sup=(u(R.UPS_CAPACITY, 5),)), False),
           ('JINK', bal_fit(cls, gun), True),
           ('ALL', bal_fit(cls, gun, (u(R.UP_RATE, 5), u(R.UP_POWER, 5)),
                           (u(R.UPS_CAPACITY, 5),), 0x55), True)]
    return out


def _bal_job(a):
    (name, fit, jink), row, tier, seed, pol, cap, route = a
    return a, fight_stats(fit, SHIP_NAMES.index(row), ENEMY_SHIPS[row]['profile'], tier, seed,
                          pol, cap, jink=jink, route=route)


def bal_run(fits, rows=BAL_ROWS, tiers=range(TIER_MAX + 1), seeds=6, jobs=4, policy='ENGAGE',
            cap=TTK_CAP, route=ROUTE_BAL):
    """-> {(fit name, row, tier): [fight_stats]} - the ttk pilot flying
    `policy` (PASSIVE: the enemy's time to kill the player), the ROUTING
    `route` held."""
    work = [(f, r, t, s, policy, cap, route) for f in fits for r in rows for t in tiers
            for s in range(1, seeds + 1)]
    if jobs > 1:
        import multiprocessing
        with multiprocessing.Pool(jobs) as pool:
            res = pool.map(_bal_job, work, chunksize=2)
    else:
        res = [_bal_job(a) for a in work]
    out = {}
    for ((name, _f, _j), row, tier, _s, _p, _c, _r), o in res:
        out.setdefault((name, row, tier), []).append(o)
    return out


def bal_sum(v):
    """[fight_stats] -> dict: n, scr / cone (% of ticks), won / lost (%),
    med (human s), dmg (% of the player's pool taken), rate (the pool's %
    taken a minute: how long it survives), ehit (% of the enemy's beam
    shots that hit)."""
    n = max(1, len(v))
    t = max(1, sum(o['ticks'] for o in v))
    sh = sum(o['eshots'] for o in v)
    return dict(n=len(v), efpm=sum(o.get('efire', 0) for o in v) * 36.41 * 60 / t,
                away=100.0 * sum(o.get('away', 0) for o in v) / t,
                scr=100.0 * sum(o['scr'] for o in v) / t,
                cone=100.0 * sum(o['cone'] for o in v) / t,
                won=100.0 * sum(o['res'] == RES_WON for o in v) / n,
                lost=100.0 * sum(o['res'] == RES_LOST for o in v) / n,
                med=_pct([o['ticks'] / 36.41 for o in v], 0.5) * ttk_k(),
                dmg=100.0 * sum(min(o['lost'], o['pool']) / max(1, o['pool']) for o in v) / n,
                rate=100.0 * sum(min(o['lost'], o['pool']) / max(1, o['pool']) for o in v)
                / max(1e-9, sum(o['ticks'] for o in v) / (36.41 * 60) * ttk_k()),
                ehit=100.0 * sum(o['ehits'] for o in v) / max(1, sh),
                free=100.0 * sum(o.get('free', 0) for o in v) / t,
                regen=100.0 * sum(o.get('regen', 0) for o in v) / t,
                keys=sum(o.get('keys', 0) for o in v) / (t / 36.41),
                over=sum(o.get('over', 0) for o in v) / (t / (36.41 * 60)),
                ontgt=100.0 * sum(o.get('ontgt', 0) for o in v) / t)


def bal_pooled(out, fits, rows, tiers):
    """COMBAT BALANCE PASS 2's table (26.16): a line a fit, every tier's
    cell pooled over the rows - won % / lost % / on-screen % / damage taken % of the
    pool / enemy beam hit % / the shield's delay run out % of the ticks /
    recharging % of the ticks."""
    print('cell: won% / lost% / on-screen% / damage taken % of pool / enemy beam hit% / '
          'shield delay out% / recharging%')
    print('%-12s ' % 'fit' + ' '.join('%-27s' % ('tier %d' % t) for t in tiers))
    for name, _f, _j in fits:
        cells = []
        for t in tiers:
            e = bal_sum([o for r in rows for o in out.get((name, r, t), [])])
            cells.append('%3.0f/%3.0f/%3.0f/%3.0f/%3.0f/%3.0f/%3.0f' % (
                e['won'], e['lost'], e['scr'], e['dmg'], e['ehit'], e['free'], e['regen']))
        print('%-12s ' % name[:12] + ' '.join('%-27s' % c for c in cells))


def bal_hands(out, fits, rows, tiers):
    """THE HANDS' TABLE (26.17): a line a fit, every tier's cell pooled
    over the rows - won % / on-screen % / on the ship % of the ticks /
    steering key changes a second / overshoots a minute (HandStats)."""
    print('cell: won%% / on-screen%% / on-ship%% / key changes a s / overshoots a min '
          '(pilot %s)' % TTK_PILOT)
    print('%-12s ' % 'fit' + ' '.join('%-22s' % ('tier %d' % t) for t in tiers))
    for name, _f, _j in fits:
        cells = []
        for t in tiers:
            e = bal_sum([o for r in rows for o in out.get((name, r, t), [])])
            cells.append('%3.0f/%3.0f/%3.0f/%4.1f/%4.1f' % (
                e['won'], e['scr'], e['ontgt'], e['keys'], e['over']))
        print('%-12s ' % name[:12] + ' '.join('%-22s' % c for c in cells))


def bal_print(out, fits, rows, tiers, by='row'):
    """The bench's tables: a line a (fit, row) with every tier's cell
    (on-screen % / won % / median s / damage %), then the fit's pooled line."""
    print('cell: on-screen%% / won%% / median human s / damage taken %% of pool / enemy beam hit%%')
    print('%-12s %-8s ' % ('fit', 'enemy') + ' '.join('%-21s' % ('tier %d' % t) for t in tiers))
    for name, _f, _j in fits:
        for r in rows:
            cells = []
            for t in tiers:
                e = bal_sum(out.get((name, r, t), []))
                cells.append('%3.0f/%3.0f/%4.0f/%3.0f/%3.0f' % (e['scr'], e['won'], e['med'], e['dmg'],
                                                              e['ehit']))
            print('%-12s %-8s ' % (name[:12], r) + ' '.join('%-21s' % c for c in cells))
        cells = []
        for t in tiers:
            e = bal_sum([o for r in rows for o in out.get((name, r, t), [])])
            cells.append('%3.0f/%3.0f/%4.0f/%3.0f/%3.0f' % (e['scr'], e['won'], e['med'], e['dmg'],
                                                          e['ehit']))
        print('%-12s %-8s ' % (name[:12], 'ALL') + ' '.join('%-21s' % c for c in cells))


def _ttk_job(a):
    return a, ttk_fight(*a[1:])


def _pct(v, q):
    v = sorted(v)
    if not v:
        return 0.0
    i = (len(v) - 1) * q
    lo = int(i)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def ttk_run(seeds=TTK_SEEDS, bands=None, policies=TTK_POLICIES, jobs=None):
    """Every fight of the table -> {(band, fit name, row, prof, policy):
    [(ticks, result, lost, ai)]}. Seed s flies the band's tier s mod n."""
    fits = ttk_fits()
    work = []
    for band, tiers in TTK_BANDS:
        if bands and band not in bands:
            continue
        for fit in fits[band]:
            for row, prof in ttk_classes(band):
                for pol in policies:
                    for s in range(1, seeds + 1):
                        work.append((band, fit, row, prof, tiers[s % len(tiers)], s, pol))
    if jobs is None:
        jobs = min(4, os.cpu_count() or 1)
    if jobs > 1:
        import multiprocessing
        with multiprocessing.Pool(jobs) as pool:
            res = pool.map(_ttk_job, work, chunksize=4)
    else:
        res = [_ttk_job(a) for a in work]
    out = {}
    for (band, fit, row, prof, _tier, _s, pol), r in res:
        out.setdefault((band, fit['name'], row, prof, pol), []).append(r)
    return out


def _ttk_key_band(out):
    """The run's results regrouped by (band, policy) -> [(ticks, result, lost, ai)]."""
    g = {}
    for (b, _f, _r, _p, pol), v in out.items():
        g.setdefault((b, pol), []).extend(v)
    return g


def ttk_summary(v):
    """[(ticks, result, lost, ai)] -> dict: median, p10, p90 seconds (the
    bot's), won/lost/escaped/timeout counts and shares, points lost, AI shares."""
    secs = [t / 36.41 for t, *_ in v]
    n = len(v)
    cnt = [0] * len(RES_NAMES)
    for _t, r, *_ in v:
        cnt[r] += 1
    ai = [0] * len(AI_NAMES)
    for *_x, a in v:
        for i, k in enumerate(a):
            ai[i] += k
    tot = max(1, sum(ai))
    return dict(n=n, med=_pct(secs, 0.5), p10=_pct(secs, 0.1), p90=_pct(secs, 0.9),
                won=cnt[RES_WON], lost=cnt[RES_LOST], esc=cnt[RES_E_ESCAPED],
                tout=cnt[RES_NONE] + cnt[RES_P_ESCAPED],
                wonp=100.0 * cnt[RES_WON] / max(1, n), lostp=100.0 * cnt[RES_LOST] / max(1, n),
                dmg=sum(x[2] for x in v) / max(1, n),
                ai=[100.0 * k / tot for k in ai])


def ttk_verdict(out):
    """-> {band: [failure, ...]} against TTK_TARGET, the bot's seconds x
    the pilot's factor, ttk_k() (26.5, 26.12). A band with no failure maps to []."""
    g = _ttk_key_band(out)
    res = {}
    hk = ttk_k()
    for band, _t in TTK_BANDS:
        if (band, 'ENGAGE') not in g:
            continue
        tg = TTK_TARGET[band]
        e = ttk_summary(g[(band, 'ENGAGE')])
        bad = []
        med, p90 = e['med'] * hk, e['p90'] * hk
        if not tg['med'][0] <= med <= tg['med'][1]:
            bad.append('ENGAGE median %.0f s (human), not %d-%d' % (med, tg['med'][0], tg['med'][1]))
        if p90 > tg['p90']:
            bad.append('ENGAGE 90th %.0f s (human), over %d' % (p90, tg['p90']))
        if (band, 'PASSIVE') in g:
            ttd = ttk_summary(g[(band, 'PASSIVE')])['med']
            if ttd < tg['ttd'] * e['med']:
                bad.append('TTD %.0f s, under %.1fx the median TTK %.0f s (bot)' % (
                    ttd, tg['ttd'], e['med']))
        if tg['exploit'] and (band, 'PARK') in g:
            bad += ttk_exploit(band, out)
        res[band] = bad
    return res


def ttk_exploit(band, out):
    """THE EXPLOIT RULE (26.5) for one band -> [failure]: parking may not be
    the better way to fight: PARK's median EXPLOIT_K x ENGAGE's, or its LOST
    share EXPLOIT_LOST points over ENGAGE's (or 100%), or its WON share that
    much under it - a parked ship that dies fast has not beaten anything.
    Judged on the band POOLED and on every class
    (a matchup) alone - pooling would let a class that kills a parked ship
    (the gunship's leading bolts) pay for one that never turns to face it."""
    tg = TTK_TARGET[band]
    bad = []
    keys = sorted({(f, r, p) for (b, f, r, p, pol) in out if b == band})
    groups = [('the band', [x for (b, f, r, p, pol), v in out.items()
                            if b == band and pol == 'ENGAGE' for x in v],
               [x for (b, f, r, p, pol), v in out.items()
                if b == band and pol == 'PARK' for x in v])]
    for f, r, p in keys:
        groups.append(('%s v %s/%d' % (f, SHIP_NAMES[r], p), out.get((band, f, r, p, 'ENGAGE'), []),
                       out.get((band, f, r, p, 'PARK'), [])))
    for what, ev, pv in groups:
        if not ev or not pv:
            continue
        e, k = ttk_summary(ev), ttk_summary(pv)
        quick = (max(e['med'], k['med']) * ttk_k() < EXPLOIT_QUICK   # (human s: 26.17)
                 and min(e['wonp'], k['wonp']) == 100
                 and max(e['lostp'], k['lostp']) == 0)
        # (74) ...and parking is not BETTER when it wins less or loses more,
        # or ties both under 100% won - the medians then time the runners'
        # escapes, not the player's fight (WREN.SCP v the LATE raider/2:
        # 25 / 28 s, won 66% either way)
        # (76, 26.17.2) ...and a CLASS's tie is ONE FIGHT wide: with both under
        # 100% won and parking losing no less, a won share that differs by at
        # most one fight (100 / n points) times the runners' escapes too -
        # WREN.SCP v the LATE raider/2 and prowler/2 at 6 seeds, 66 / 50% and
        # 50 / 33%, ENGAGE the better at 24 (58 / 58% lost 0 / 8)
        tie = 100.0 / max(1, min(len(ev), len(pv))) if what != 'the band' else 0
        worse = (k['wonp'] < e['wonp'] or k['lostp'] > e['lostp']
                 or (max(k['wonp'], e['wonp']) < 100 and k['wonp'] - e['wonp'] <= tie + 1e-9
                     and k['lostp'] >= e['lostp']))
        ok = (quick or worse or k['med'] >= e['med'] * EXPLOIT_K
              or k['lostp'] >= min(100, e['lostp'] + EXPLOIT_LOST)
              or k['wonp'] <= e['wonp'] - EXPLOIT_LOST)
        if tg['parkwin'] and k['wonp'] > e['wonp']:
            ok = False
        if not ok:
            bad.append('PARK beats ENGAGE (%s): %.0f s won %d%% lost %d%% against %.0f s won '
                       '%d%% lost %d%%' % (what, k['med'], k['wonp'], k['lostp'], e['med'],
                                           e['wonp'], e['lostp']))
    return bad


def ttk_print(out, seeds):
    hk = ttk_k()
    print('ttk: RR_SIMVER %d, %d seeds a cell, pilot %s: its seconds (x %.2f for the human '
          'columns)' % (RR_SIMVER, seeds, TTK_PILOT, hk))
    print('%-5s %-14s %-12s %-7s %6s %6s %6s %6s  %3s %3s %3s %3s %6s  %s' % (
        'band', 'player', 'enemy', 'policy', 'med', 'p10', 'p90', 'h-med', 'won', 'lst', 'esc',
        'out', 'dmg', 'AI A/At/B/C/E/F %'))
    for k in sorted(out, key=lambda k: ([b for b, _ in TTK_BANDS].index(k[0]), k[1], k[2],
                                        k[3], TTK_POLICIES.index(k[4]))):
        s = ttk_summary(out[k])
        print('%-5s %-14s %-12s %-7s %6.1f %6.1f %6.1f %6.0f  %3d %3d %3d %3d %6.0f  %s' % (
            k[0], k[1], '%s/%d' % (SHIP_NAMES[k[2]], k[3]), k[4], s['med'], s['p10'], s['p90'],
            s['med'] * hk, s['won'], s['lost'], s['esc'], s['tout'], s['dmg'],
            '/'.join('%d' % a for a in s['ai'][:6])))
    print()
    ttk_table(out)


def ttk_table(out):
    """The band table: the pooled ENGAGE, PARK, JOUST and PASSIVE columns."""
    g = _ttk_key_band(out)
    hk = ttk_k()
    print('%-5s %-8s %7s %7s %7s %7s  %4s %4s %4s  %s' % (
        'band', 'policy', 'med', 'p90', 'h-med', 'h-p90', 'won%', 'lst%', 'n', 'target (human)'))
    for band, _t in TTK_BANDS:
        for pol in TTK_POLICIES:
            if (band, pol) not in g:
                continue
            s = ttk_summary(g[(band, pol)])
            tg = TTK_TARGET[band]
            print('%-5s %-8s %7.1f %7.1f %7.0f %7.0f  %4.0f %4.0f %4d  %s' % (
                band, pol, s['med'], s['p90'], s['med'] * hk, s['p90'] * hk,
                s['wonp'], s['lostp'], s['n'],
                'median %d-%d, 90th <= %d' % (tg['med'] + (tg['p90'],)) if pol == 'ENGAGE' else
                'TTD >= %.1fx' % tg['ttd'] if pol == 'PASSIVE' else ''))


def ttk_human(paths, seeds=None, pilot=None, trace=None):
    """THE CALIBRATION HOOK (26.5, 26.12): each Skirmish .RRC (an F9
    recording of a person's fight) replayed - its fight's ticks to a result -
    and the reference pilot (`pilot`, a factory; TTK_PILOT's by default)
    flown from the same start state and seed. -> [(name, human s, pilot s,
    human result, pilot result)]; the pilot's factor (HUMAN_K for BOT,
    HUMAN_PILOT_K for HUMAN) is the median of human / pilot. `trace(st,
    input, events)`, if given, sees every tick the pilot flies.
    A SETUP skirmish IN A SYSTEM (18.26.5: what QUICK SKIRMISH flies since
    RR_SIMVER 60, a system record in the file) is replayed and flown under
    NAV's tick (rrnav.play_system, rrgal.parse_record; RR_SIMVER 65, 26.11);
    a run's flight (no SF_SKIRM) is skipped."""
    import rrnav as N
    import rrsim
    if rrsim is not sys.modules[__name__]:      # (run as a script: NAV's tick
        return rrsim.ttk_human(paths, seeds, pilot or TTK_PILOTS[TTK_PILOT][0],
                               trace)       # hooks the imported module; the pilot is ours)
    rows = []
    for p in paths:
        data = open(p, 'rb').read()
        h = parse_rrc(data)
        sy = None
        if h['sysrec']:
            st0 = unpack_start(h['start'])
            if not st0.flags & SF_SKIRM:
                print('ttk --human: %s skipped (a run\'s flight, not a SETUP skirmish)'
                      % os.path.basename(p))
                continue
            rec = bytes(h['sysrec'])
            if rec == N.system_bytes(N.KESTREL):
                sy = N.KESTREL
            else:
                import rrgal
                sy = rrgal.parse_record(rec)
        seen = []
        tr = lambda s, v: seen.append(s.result)
        if sy is None:
            ok, msg, st = play(data, trace=tr)
        else:
            ok, msg, st = N._with_nav(sy, play, data, trace=tr)
        if not ok:
            print('ttk --human: %s does not replay: %s' % (os.path.basename(p), msg))
            continue
        ht = next((i + 1 for i, r in enumerate(seen) if r), len(seen))
        hres = next((r for r in seen if r), RES_NONE)

        def fly():
            st = unpack_start(h['start'])
            bot = (pilot or ttk_pilot)()
            n = 0
            while n < TTK_CAP and not st.result:
                for eid, d in bot_utils(st):
                    apply_event(st, eid, d)
                inp = bot(st) | (IN_BURN if bot_burn(st) else 0)
                ev = tick(st, inp)
                if trace:
                    trace(st, inp, ev)
                n += 1
            return n, st.result
        n, bres = fly() if sy is None else N._with_nav(sy, fly)
        rows.append((os.path.basename(p), ht / 36.41, n / 36.41, hres, bres))
    return rows


def ttk_main(a):
    global HUMAN_K, HUMAN_PILOT_K, TTK_PILOT
    if a.pilot:
        TTK_PILOT = a.pilot
    if a.lag is not None:
        globals()['HUMAN_LAG'] = a.lag
    if a.human:
        import glob
        paths = sorted(set(glob.glob(os.path.join(a.human, '*.rrc'))
                           + glob.glob(os.path.join(a.human, '*.RRC'))))  # (F9 writes upper case)
        rows = ttk_human(paths)
        for nm, hs, bs, hr, br in rows:
            print('%-32s human %6.1f s (%s)  %s %6.1f s (%s)  ratio %.2f' % (
                nm, hs, RES_NAMES[hr], TTK_PILOT, bs, RES_NAMES[br], hs / max(bs, 0.1)))
        if rows:
            k = _pct([hs / max(bs, 0.1) for _n, hs, bs, _h, _b in rows], 0.5)
            print('the %s pilot\'s factor fitted: %.2f over %d recordings (today %.2f)' % (
                TTK_PILOT, k, len(rows), ttk_k()))
        else:
            print('ttk --human: no Skirmish recording in %s' % a.human)
        return 0
    if a.k is not None:
        n = TTK_PILOTS[TTK_PILOT][1]
        if n:
            globals()[n] = a.k
    seeds = a.seeds or (TTK_CHECK_SEEDS if a.check else TTK_SEEDS)
    pols = ('ENGAGE', 'PARK', 'PASSIVE') if a.check else TTK_POLICIES
    out = ttk_run(seeds, a.band or None, pols, a.jobs)
    if a.check:
        ttk_table(out)
    else:
        ttk_print(out, seeds)
    v = ttk_verdict(out)
    bad = 0
    for band, fails in v.items():
        print('ttk: %-5s %s' % (band, 'MEETS the target' if not fails else 'FAILS'))
        for f in fails[:8]:
            print('       - ' + f)
        if len(fails) > 8:
            print('       (%d more)' % (len(fails) - 8))
        bad += bool(fails)
    return 1 if a.check and bad else 0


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
    sy = sub.add_parser('system', help='a SYSTEM flight: no enemy, the '
                        'station, a spawned fight (RR_SIMVER 8)')
    sy.add_argument('--player', default='fighter', choices=SHIP_NAMES)
    sy.add_argument('--enemy', default='gunship', choices=SHIP_NAMES)
    sy.add_argument('--seed', type=int, default=5)
    sy.add_argument('--ticks', type=int, default=5000)
    sy.add_argument('--out')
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
    bl = sub.add_parser('balance', help='the balance bench (26.15): on-screen share, won, '
                        'time, damage taken by fit, enemy and tier')
    bl.add_argument('--fits', default='stock', help="'stock', or a class with each upgrade "
                    "alone: 'wren', 'wren+v' (a VIGIL), 'kite', ...")
    bl.add_argument('--rows', default=','.join(BAL_ROWS))
    bl.add_argument('--tiers', default='0-7')
    bl.add_argument('--seeds', type=int, default=6)
    bl.add_argument('-j', '--jobs', type=int, default=4)
    bl.add_argument('--route', choices=ROUTE_NAMES, default='BAL',
                    help='the ROUTING the player holds (26.16)')
    bl.add_argument('--pooled', action='store_true', help='only the pooled line a fit (26.16)')
    bl.add_argument('--hands', action='store_true', help='the hands\' table: on the ship, key '
                    'changes, overshoots (26.17)')
    bl.add_argument('--pilot', choices=sorted(TTK_PILOTS), default=None,
                    help='who flies the player (the reference pilot, TTK_PILOT, by default)')
    bl.add_argument('--turn', type=float, default=None,
                    help='every fit\'s turn rate times this (26.17\'s overshoot probe)')
    tk = sub.add_parser('ttk', help='time to kill by band, class and policy '
                        '(REGULUS-SPEC 26.5)')
    tk.add_argument('--seeds', type=int, default=0)
    tk.add_argument('--band', action='append', choices=[b for b, _ in TTK_BANDS])
    tk.add_argument('--check', action='store_true', help='hold it to TTK_TARGET (rc 1 if not)')
    tk.add_argument('--jobs', type=int, default=None)
    tk.add_argument('--k', type=float, default=None, help='the pilot\'s factor for this run')
    tk.add_argument('--pilot', choices=sorted(TTK_PILOTS), default=None,
                    help='the reference pilot (PERSON, the default, 26.17; HUMAN, 26.12\'s; '
                    'BOT: wave A0\'s x HUMAN_K)')
    tk.add_argument('--lag', type=int, default=None, help='the HUMAN (and LAG) pilot\'s lag, ticks')
    tk.add_argument('--human', metavar='DIR', help='fit the pilot\'s factor from the .RRC '
                    'recordings in DIR (F9)')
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
    elif a.cmd == 'system':
        st, ins = system_fight(a.player, a.enemy, a.seed, a.ticks, out=a.out)
        print('%s in a system, %s spawned at tick %d: %d ticks, %s, enemy %s, '
              'local object %d at %d hu; final CRC %04X' % (
                  a.player, a.enemy, SYS_SPAWN_T, len(ins), RES_NAMES[st.result],
                  'present' if st.flags & SF_ENEMY else 'none', st.lkind,
                  st.lrange, checksum(st)))
        if a.out:
            print('  wrote', a.out, os.path.getsize(a.out), 'bytes')
    elif a.cmd == 'play':
        with open(a.file, 'rb') as fh:
            data = fh.read()
        if parse_rrc(data)['sysrec']:     # a SYSTEM flight: NAV's ticks too,
            import rrnav                    # and a generated record checked
            good, msg, st = rrnav.play_system(data)     # (REGULUS-SPEC 18.11)
        else:
            good, msg, st = play(data)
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
        same = (pack(fin) == seg[:STATE_SIZE]
                and bytes(fin.nav) == seg[RRST_NAV:RRST_NAV + len(fin.nav)])
        print('%s v %s, seed %d: %d ticks%s; replayed: %s, CRC %04X; the '
              'guest blocks %s' % (SHIP_NAMES[pl], SHIP_NAMES[en % 3], seed, n,
                                    ' (the ring FILLED)' if full else '',
                                    RES_NAMES[fin.result], checksum(fin),
                                    'AGREE' if same else 'DIFFER'))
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
    elif a.cmd == 'balance':
        lo, _, hi = a.tiers.partition('-')
        tiers = list(range(int(lo), int(hi or lo) + 1))
        rows = [r for r in a.rows.split(',') if r]
        global TTK_PILOT
        if a.pilot:
            TTK_PILOT = a.pilot
        fits = bal_fits(a.fits)
        if a.turn:
            fits = [(n, dict(f, tscale=a.turn), j) for n, f, j in fits]
        out = bal_run(fits, rows, tiers, a.seeds, a.jobs, route=ROUTE_NAMES.index(a.route))
        if a.hands:
            bal_hands(out, fits, rows, tiers)
        elif a.pooled:
            bal_pooled(out, fits, rows, tiers)
        else:
            bal_print(out, fits, rows, tiers)
    elif a.cmd == 'ttk':
        sys.exit(ttk_main(a))
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
