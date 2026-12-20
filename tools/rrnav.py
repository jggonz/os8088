#!/usr/bin/env python3
"""rrnav.py - Regulus Run, Phase 2: the host-side reference PROTOTYPE of
systems, the sky, the subspace overlay, the jump and interception
(docs/plans/completed/REGULUS-NAV-PLAN.md).

    python3 tools/rrnav.py --selfcheck
    python3 tools/rrnav.py sky  [--at POI]          the sky from a point of interest
    python3 tools/rrnav.py nudge                    the nudge over every POI and 600 drop-outs
    python3 tools/rrnav.py jump --from A --to B [--seed N]
    python3 tools/rrnav.py roll [--seeds N]         interception odds per zone
    python3 tools/rrnav.py costs                    the NAV bad scenes, cycles per stage
    python3 tools/rrnav.py pics --out DIR           every picture the plan cites
    python3 tools/rrnav.py bytes                    the system record's size
    python3 tools/rrnav.py emit --out DIR           rrnav.inc for the assembler
    python3 tools/rrnav.py play FILE.RRC            replay a SYSTEM flight's recording

Standard library only. It IMPORTS tools/rrtables.py, tools/rrrender.py and
tools/rrsim.py and changes none of them: bodies and the station are drawn by
rrrender itself, so a picture here is what R3D would draw for that packet.

NORMATIVE (REGULUS-SPEC 17): the guest's NAV (apps/regulus/rrnav.asm) equals
nav_tick - THE TICK, one function whose docstring is the order of its steps
- tick for tick, and nav_packet byte for byte. system_tick is a SYSTEM or
JUMP row's tick on the host (nav_tick, then rrsim.tick with the word NAV
hands FLT); record_system and play_system the .RRC format 2 of a SYSTEM
flight. `emit` writes the assembler's equates, tables and packed systems
(`make regulus` runs it).

Every routine a tick or a frame would run is written in the integer
arithmetic an 8086 would do, and counts its own operations (class Ops: a
16x16 multiply, a 32/16 divide, a memory operand, a register operation) so
`costs` prices them with the unit costs REGULUS-SPEC 6.4/6.5 measured.

Units
-----
    su      the SYSTEM unit: nominally 100 km. A system's x and y are s16
            and use +-16000 only, so the difference of two positions is an
            s16; z is an s8 scaled by 2**ZSH (+-4064 su: limited verticality).
    hu      the encounter unit, half a metre (rrsim's). An area's local
            objects (a station, an enemy) live in hu, relative to the player.
    d       a direction: a unit vector, s2.14, in the WORLD frame.
    t       an angular radius as a tangent, 4.12 (rrrender's disc radius).
    W       the orientation: the world's three axes in the player's frame,
            s2.14 (rrsim.Orient's W). view = sum d[a] * W[a], y flipped.
"""
import argparse
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrtables as T    # noqa: E402
import rrrender as R    # noqa: E402
import rrsim as S       # noqa: E402

# =====================================================================
# The operation counter (rrsim.Ops' prices, plus a divide and a root)
# =====================================================================


class Ops:
    MUL, DIV, MEM, ALU, SQRT = 180, 200, 28, 8, 1100   # SQRT: 16 rounds of a 32-bit root

    def __init__(self):
        self.mul = self.div = self.mem = self.alu = self.sqrt = 0

    def cycles(self):
        return (self.mul * self.MUL + self.div * self.DIV + self.mem * self.MEM
                + self.alu * self.ALU + self.sqrt * self.SQRT)


OPS = Ops()


def C(mul=0, div=0, mem=0, alu=0, sqrt=0):
    OPS.mul += mul
    OPS.div += div
    OPS.mem += mem
    OPS.alu += alu
    OPS.sqrt += sqrt


def priced(fn, *a, **k):
    """-> (result, cycles) of one call."""
    global OPS
    keep, OPS = OPS, Ops()
    try:
        r = fn(*a, **k)
        return r, OPS.cycles()
    finally:
        OPS = keep


# =====================================================================
# The system record (the plan's section 3): what is on the disk or generated
# =====================================================================

ZSH = 5
K_SUN, K_PLANET, K_NEBULA, K_STATION, K_GATE, K_BELT, K_BEACON, K_WRECK, K_COMET = range(1, 10)
KIND_NAMES = ['-', 'SUN', 'PLANET', 'NEBULA', 'STATION', 'GATE', 'BELT', 'BEACON', 'WRECK',
              'COMET']
BODIES = (K_SUN, K_PLANET, K_NEBULA)            # on the sphere; the rest are local objects
# A body's FORM (REGULUS-SPEC 17.1.1, GENVER 3): byte 15 of its POI record, 0
# for the plain sun or planet, else the RRBD_ TEMPLATE kind (11.7) its
# backdrop is drawn as. The kind stays K_SUN or K_PLANET - its tangent, its
# rule, its glare and the jump all a sun's or a planet's - and only the
# picture and the panel's text change. A star's forms are drawn at its
# flare (2 t: the rule's own angle), a planet's at t.
import rrbdtpl as BT    # noqa: E402
FORMS_SUN = tuple(BT.KIND_ID[k] for k in ("binary", "pulsar", "blackhole"))
FORMS_PLANET = tuple(BT.KIND_ID[k] for k in ("ringed", "moons", "shattered"))
FORM_DYSON = BT.KIND_ID["dyson"]    # never generated: Regulus' own (17.1.1)
# byte 15 is the form (bits 0-3, an RRBD_ kind) and its VARIANT (bits 4-7)
FORM_VSH = 4
# A LOCAL kind's form (17.1.2): a backdrop from afar, its model up close.
# The record's radius (+6) is its SKY radius, su - a stand-in, as a
# planet's is.
FORM_ROCKS, FORM_DERELICT, FORM_COMET = (BT.KIND_ID[k] for k in ("rocks", "derelict", "comet"))
ROCKS_R, DERELICT_R, COMET_R = 160, 40, 120
# THE DECORATION (17.1.3): the sun's aux byte - 80h, bit 5 below the plane,
# bits 0-4 the azimuth in 1/32 turn; GAL_EL off the plane, drawn at T_GAL
FORM_GALAXY = BT.KIND_ID["galaxy"]
GAL_EL = 213            # 1/1024 turn: 75 degrees
T_GAL = 400


def form_kind(p):
    return p.get('form', 0) & 15


def form_var(p):
    return p.get('form', 0) >> FORM_VSH
IA_NONE, IA_DOCK, IA_LAND, IA_GATE, IA_SCAN, IA_SALVAGE = range(6)
IA_PROMPT = ['', 'DOCK', 'LAND', 'ENTER GATE', 'SCAN', 'SALVAGE']
POI_BYTES, SYS_HEAD, ZONE_BYTES, ENC_BYTES, NAME_BYTES = 16, 16, 8, 16, 8
MAX_POI, MAX_ZONE, MAX_ENC = 16, 8, 4

Z_DISC, Z_RING, Z_LANE = 0, 1, 2


def poi(name, kind, x, y, z, r=0, mat='steel', shade=5, ia=IA_NONE, parent=None,
        faction=0, model=0, aux=0, form=0):
    assert -16000 <= x <= 16000 and -16000 <= y <= 16000 and -127 <= z <= 127, name
    assert len(name) <= NAME_BYTES
    return dict(name=name, kind=kind, x=x, y=y, z=z, r=r, mat=mat, shade=shade, ia=ia,
                parent=parent, faction=faction, model=model, aux=aux, form=form)


# The sample system. AUTHORED here; a generated system (Phase 3) is the same
# record written by the galaxy generator from a seed.
KESTREL = dict(
    name='KESTREL', seed=0x4B53, light=0,
    pois=[
        poi('KESTREL',  K_SUN,        0,      0,   0, r=150, mat='sun', shade=6),
        poi('ASH',      K_PLANET,  2600,   -900,   4, r=14,  mat='red', shade=4, ia=IA_SCAN),
        poi('MERIDIAN', K_PLANET, -5200,   6100, -10, r=40,  mat='steel', shade=5, ia=IA_LAND),
        poi('HIGHDOCK', K_STATION, -5120,  6165,  -9, ia=IA_DOCK, parent=2, faction=1, model=3),
        poi('GORSE',    K_PLANET, 11800,   3900,  20, r=110, mat='green', shade=5, ia=IA_SCAN),
        poi('REFINERY', K_STATION, 11640,  4130,  22, ia=IA_DOCK, parent=4, faction=2, model=24),
        poi('SHOALS',   K_BELT,   -1500,  -9800,   0, ia=IA_SALVAGE, model=16),
        poi('THE VEIL', K_NEBULA, -15500, -13000,  60, r=6000, aux=0),
        poi('LANEGATE', K_GATE,   14800, -11200, -30, ia=IA_GATE, model=17),
        poi('CINDER',   K_PLANET, -13800, -2500,  35, r=22,  mat='hull', shade=3, ia=IA_LAND),
        poi('BEACON 7', K_BEACON,  4000,  -5200,   5, ia=IA_SCAN, model=18),
    ],
    # zones, FIRST MATCH wins (author the specific ones first):
    #   disc: (Z_DISC, cx, cy, r);  ring round a POI: (Z_RING, poi, r0, r1);
    #   lane between two POIs: (Z_LANE, poi_a, poi_b, half_width)
    # then danger (odds of 256 a roll) and the encounter table
    zones=[
        dict(shape=(Z_DISC, -5200, 6100, 1500), danger=0, enc=0, name='MERIDIAN PATROL'),
        dict(shape=(Z_RING, 0, 8500, 11500), danger=90, enc=1, name='THE SHOALS'),
        dict(shape=(Z_LANE, 3, 8, 900), danger=48, enc=2, name='GATE LANE'),
        dict(shape=(Z_DISC, 11800, 3900, 2200), danger=28, enc=0, name='GORSE'),
        dict(shape=(Z_DISC, 0, 0, 3000), danger=6, enc=0, name='INNER'),
    ],
    danger=18, enc=0,                           # everywhere else
    # encounter tables: four rows of (weight, faction, ship, profile); the
    # weights of a table sum to 256
    encs=[
        [(128, 3, 0, 0), (96, 3, 2, 2), (32, 3, 1, 1), (0, 0, 0, 0)],      # pirates, mixed
        [(64, 3, 0, 0), (160, 3, 2, 2), (32, 3, 1, 1), (0, 0, 0, 0)],      # belt raiders
        [(96, 4, 0, 0), (32, 3, 2, 2), (128, 4, 1, 1), (0, 0, 0, 0)],      # lane: gunships
    ],
)
# KESTREL above is a HOST FIXTURE since GENVER 9 (REGULUS-SPEC 18.26): the
# record NAV's proofs were written against, never emitted - the game's one
# authored system is REGULUS.
#
# THE REGULUS BODY (REGULUS-SPEC 18.26.1; docs/plans/completed/REGULUS-SYSTEM-PLAN.md
# - the names, places and tables PROPOSED to the owner): the AUTHORED part
# of the Regulus record - its POIs, zones and tables - which the generator
# (rrgal.attempt's Regulus arm, NAV's rg_attempt) takes in place of steps
# 1-8 and follows with the node's GATES. NAV's pack holds it. Indices are
# FIXED in every galaxy (the endgame mission names them): 0 REGULUS, the
# star in its swarm, is the FINAL PLACE (18.26.4, AMENDED by 25.8: the end
# missions end at the sphere, not at KEYSTONE). KEYSTONE and SPALL are the
# star's children: inside its stand, exempt from it as a station from its
# planet.
REG_FINAL = 0                   # REGULUS, the sphere: the run is WON there (25.8)
REG_KEYSTONE = 3                # KEYSTONE: a station of nobody on the swarm, a waypoint
REG_SEED = 0x5247               # SETUP's REGULUS: its context's seed ('RG')
REGULUS_BODY = dict(            # (the road in, in record order: LASTPORT the
    name='REGULUS', seed=REG_SEED, light=0,     # first CL_LOCAL POI, so a
    pois=[                      # SETUP flight starts there - 17.7)
        poi('REGULUS',  K_SUN,        0,      0,   0, r=250, mat='sun', shade=6, form=BT.KIND_ID['dyson']),
        poi('LASTPORT', K_STATION, -9800,   2400,  4, ia=IA_DOCK, faction=5, model=22),
        poi('WAYMARK',  K_BEACON,  -5600,   1300,  2, ia=IA_SCAN, model=18),
        poi('KEYSTONE', K_STATION, -1900,   900,   6, ia=IA_DOCK, parent=0, faction=0, model=3),
        poi('QUARRY',   K_PLANET,   5200,  -4300, -8, r=60, mat='hull', shade=3, ia=IA_SCAN,
            form=BT.KIND_ID['shattered']),
        poi('TAILINGS', K_BELT,    -3600,  -6800,  0, r=ROCKS_R, ia=IA_SALVAGE, model=19,
            form=BT.KIND_ID['rocks']),
        poi('SPALL',    K_WRECK,    2300,   1700, 10, r=DERELICT_R, ia=IA_SALVAGE, parent=0, model=52,
            form=BT.KIND_ID['derelict'] | 2 << FORM_VSH),
    ],
    zones=[
        dict(shape=(Z_DISC, -9800, 2400, 1800), danger=16, enc=0, name='LASTPORT'),
        dict(shape=(Z_DISC, 0, 0, 3000), danger=40, enc=2, name='THE SWARM'),
        dict(shape=(Z_LANE, 1, 3, 1200), danger=56, enc=0, name='THE ROAD'),
        dict(shape=(Z_RING, 0, 6000, 8400), danger=120, enc=1, name='TAILINGS'),
    ],
    danger=72, enc=0,
    # (weight, faction, LADDER slot 0 light / 1 heavy / 2 fast, AI profile)
    encs=[
        [(112, 5, 0, 0), (64, 5, 1, 1), (48, 4, 2, 2), (32, 4, 0, 0)],    # THE ORG'S ROAD
        [(96, 3, 0, 0), (64, 3, 2, 2), (64, 6, 1, 1), (32, 6, 0, 0)],     # THE TAILINGS
        [(128, 5, 1, 1), (64, 5, 2, 2), (64, 6, 2, 2), (0, 0, 0, 0)],     # THE SWARM'S WATCH
    ],
)
REG_N = len(REGULUS_BODY['pois'])   # the authored POIs: a panel's TEXT entry (18.26.3)


def __getattr__(name):
    """rrnav.REGULUS: SETUP's standalone Regulus record (REGULUS-SPEC
    18.26.5), made by the generator - built once, on first use."""
    if name == 'REGULUS':
        import rrgal
        sy = rrgal.generate(rrgal.regulus_context())
        globals()['REGULUS'] = sy
        return sy
    raise AttributeError(name)


# THE FACTIONS' WORDS by id (REGULUS-SPEC 21: tools/rrfac.py is the one
# table) - the panel's FACTION field and the galaxy map's line (nv_fname).
# Id 0 shows '-'.
import rrfac as _F  # noqa: E402
FACTIONS = ['-'] + _F.WORDS[1:]


def system_bytes(sy):
    """The record as the guest holds it -> bytes. Layout (plan 3.3):
    head 16: 'RS', ver (1; an arrival's EVT_SYSREC carries STRANDING's facts
    there instead - rrship.strand_facts, sy['sfacts']), npoi, nzone, nenc, light, danger, enc, 0, dw seed, name idx, 0...
    then POIs of 16, zones of 8, encounter tables of 16, names of 8."""
    import struct
    b = bytearray(struct.pack('<2sBBBBBBBBHB3x', b'RS', 1, len(sy['pois']), len(sy['zones']),
                              len(sy['encs']), sy['light'], sy['danger'], sy['enc'], 0,
                              sy['seed'], 0))
    assert len(b) == SYS_HEAD
    for i, p in enumerate(sy['pois']):
        ink = T.ink(T.MAT[p['mat']], p['shade']) if p['kind'] in BODIES else p['model']
        b += struct.pack('<hhbBHBBBBBBBB', p['x'], p['y'], p['z'], p['kind'], p['r'], ink,
                         p['aux'], p['faction'],
                         p['sid'] if p.get('sid') is not None else zone_of(sy, (p['x'], p['y']))[0] & 0xFF,
                         p['ia'], 0xFF if p['parent'] is None else p['parent'], i,
                         p.get('form', 0))
    assert len(b) == SYS_HEAD + POI_BYTES * len(sy['pois'])
    for z in sy['zones']:
        s = z['shape']
        if s[0] == Z_DISC:          # db shape | enc << 4, dw cx, cy, r, db danger
            b += struct.pack('<BhhHB', s[0] | z['enc'] << 4, s[1], s[2], s[3], z['danger'])
        elif s[0] == Z_RING:        # db shape, poi, dw r0, r1, db danger, 0
            b += struct.pack('<BBHHBx', s[0] | z['enc'] << 4, s[1], s[2], s[3], z['danger'])
        else:                       # db shape, poi a, poi b, 0, dw half width, db danger, 0
            b += struct.pack('<BBBxHBx', s[0] | z['enc'] << 4, s[1], s[2], s[3], z['danger'])
    for e in sy['encs']:
        assert sum(r[0] for r in e) == 256
        for r in e:
            b += bytes([r[0] & 0xFF, r[1], r[2], r[3]])
    for p in sy['pois']:
        b += p['name'].encode().ljust(NAME_BYTES, b'\0')
    return bytes(b)


def ppos(p):
    """A POI's position in su."""
    return (p['x'], p['y'], p['z'] << ZSH)


# =====================================================================
# Integer helpers: what the 8086 does
# =====================================================================

def isqrt32(n):
    """floor(sqrt(n)), n < 2**32: the bit-by-bit root, 16 rounds."""
    C(sqrt=1)
    r, bit = 0, 1 << 30
    while bit:
        if n >= r + bit:
            n -= r + bit
            r = (r >> 1) + bit
        else:
            r >>= 1
        bit >>= 2
    return r


def idiv(a, b):
    C(div=1)
    return T.idiv_trunc(a, b)


def dot14(a, b):
    """(a . b) >> 14: three IMULs summed in 32 bits, then the shift."""
    C(mul=3, mem=6, alu=8)
    return (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) >> 14


def unit14(v):
    """v (s16 components, any length) -> a unit vector s2.14, or None for
    zero: the 32-bit sum of squares, its root, three 32/16 divides."""
    C(mul=3, mem=6, alu=10)
    n = isqrt32(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n == 0:
        return None
    return [idiv(c << 14, n) for c in v]


COS_Q = [T.rnd(16384 * math.cos(2 * math.pi * i / 1024)) for i in range(257)]   # a quarter turn


def cos_runs():
    """nv_cosq's rows: COS_Q packed as runs (emit; nv_cos walks them)."""
    d = [COS_Q[i] - COS_Q[i + 1] for i in range(256)] + [0]
    out = []
    for k in range(32):
        w = 0
        for j in range(8):
            i = 8 * k + j
            dd = d[i + 1] - d[i] if i < 255 else 0
            assert -1 <= dd <= 2 and 0 <= d[i] < 256
            w |= (dd + 1) << (2 * j)
        out.append('    dw %d' % COS_Q[8 * k])
        out.append('    db %d' % d[8 * k])
        out.append('    dw %d' % w)
    out.append('    dw %d' % COS_Q[256])
    # the walk, as nv_cos makes it, against the table
    for a in range(257):
        k, n = a >> 3, a & 7
        v, dk = COS_Q[8 * k], d[8 * k]
        w = int(out[3 * k + 2].split()[1]) if k < 32 else 0
        for _ in range(n):
            v -= dk
            dk += (w & 3) - 1
            w >>= 2
        assert v == COS_Q[a], a
    return out


def cos10(a):
    """cos of an angle in 1/1024 turn, 0..512, s2.14: the quarter table."""
    C(mem=1, alu=4)
    return COS_Q[a] if a <= 256 else -COS_Q[512 - a]


def sin10(a):
    return cos10(256 - a) if a <= 256 else cos10(a - 256)


# atan of a tangent (4.12, 0..4095) in 1/1024 turn, ROUNDED UP: 64 entries
ATAN_T = [int(math.ceil(math.atan(((i + 1) * 64) / 4096.0) / (2 * math.pi) * 1024)) for i in range(64)]


def atan10(t):
    C(mem=1, alu=3)
    return ATAN_T[min(t, 4095) >> 6]


# =====================================================================
# The sky: direction and angular size of every body, from geometry
# =====================================================================

# display tangents (4.12): "fuzzy but believable", the ship's size curve again
T_GLARE = 56            # under this a planet is a few-pixel glare, not a disc
T_SUN_MIN = 64          # a sun is never smaller than this disc
T_SUN_AREA, T_PLANET_AREA = 170, 520    # in an area with a local object or an enemy
#                                         (REGULUS-SPEC 12.6's sizes: the combat cap)
T_SUN_NEAR, T_PLANET_NEAR = 300, 1024   # the destination, nothing else to draw: 14 degrees
JRAMP, JRAMP_SH = 64, 2  # (17.8.7) a jump's first 64 ticks blend the destination
#   from its area size to the near one; 64 << 2 = 256, the ease's top; no
#   interception can drop out inside them (jump_min >= SEG_TICKS = 64)
#                                         (1230, 17 degrees, is over budget: `costs`)
T_NEB = 520             # a nebula's spread as a tangent, for the rule (its blobs' reach)
L_HERE = 4              # su: nearer than this the body is HERE and is not on the sphere


def body_sky(p, P):
    """One body from the player's position P (su) -> (d, L, t_true) or None
    when it is here. 3 MUL, a root, 4 DIV."""
    v = (p['x'] - P[0], p['y'] - P[1], (p['z'] << ZSH) - P[2])
    C(mem=6, alu=6, mul=3)
    L = isqrt32(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if L < L_HERE:
        return None
    d = [idiv(c << 14, L) for c in v]
    r = p['r']
    C(alu=4)
    t = 0xFFFF if (r << 12) >> 16 >= L else idiv(r << 12, L)
    return d, L, t


def disp_tan(kind, t, near):
    """The tangent a body is DRAWN at: clamped between a floor and a ceiling
    that depends on whether it is the one large thing in the picture."""
    C(alu=6)
    if kind == K_SUN:
        return max(T_SUN_MIN, min(t, T_SUN_NEAR if near else T_SUN_AREA))
    if kind == K_PLANET:
        return min(t, T_PLANET_NEAR if near else T_PLANET_AREA)
    return T_NEB


def rule_angle(kind, t):
    """A body's angular radius for the separation rule, 1/1024 turn."""
    if kind == K_SUN:
        return atan10(2 * t)                 # its flare
    return atan10(t)


def sky(sy, P, near=None):
    """Every POI seen from P: a list of dicts (index, kind, d, L, t, disc).
    `near`: the POI index allowed the close-up ceiling."""
    out = []
    for i, p in enumerate(sy['pois']):
        s = body_sky(p, P)
        if s is None:
            out.append(dict(i=i, kind=p['kind'], here=True))
            continue
        d, L, t = s
        e = dict(i=i, kind=p['kind'], d=d, L=L, here=False, t=0, disc=False, sky=False)
        if p['kind'] in BODIES or sky_local(p):
            k = K_PLANET if sky_local(p) else p['kind']     # (17.1.2: a planet's
            e['t'] = disp_tan(k, t, i == near)              # ceilings and glare)
            e['disc'] = k != K_PLANET or e['t'] >= T_GLARE
            e['sky'] = True
        out.append(e)
    return out


def to_player(W, d):
    """A world direction in the player's frame (the sim's: y up): nine IMULs."""
    C(mul=9, mem=12, alu=12)
    return [(d[0] * W[0][c] + d[1] * W[1][c] + d[2] * W[2][c]) >> 14 for c in range(3)]


def view_z(W, d):
    """Only how far ahead it is (the cosine off the nose): three IMULs."""
    C(mul=3, mem=6, alu=6)
    return (d[0] * W[0][2] + d[1] * W[1][2] + d[2] * W[2][2]) >> 14


def to_view(W, d):
    v = to_player(W, d)
    return [v[0], -v[1], v[2]]               # rrrender's view space: y down


def look_at(d, up=(0, 0, 16384)):
    """W with the nose along world direction d (an integer Gram-Schmidt)."""
    n = list(d)
    r = [n[1] * up[2] - n[2] * up[1] >> 14, n[2] * up[0] - n[0] * up[2] >> 14,
         n[0] * up[1] - n[1] * up[0] >> 14]              # right = nose x up
    r = unit14(r) or [16384, 0, 0]
    u = [r[1] * n[2] - r[2] * n[1] >> 14, r[2] * n[0] - r[0] * n[2] >> 14,
         r[0] * n[1] - r[1] * n[0] >> 14]                # up = right x nose
    C(mul=12, mem=12, alu=12)
    return [[r[a], u[a], n[a]] for a in range(3)]


def turned(W, yaw=0, pitch=0, roll=0, k=4):
    """W after whole turn steps of 2**-k rad (rrsim.rot3: the tick's turn)."""
    o = S.Orient()
    o.W = [list(v) for v in W]
    for a, n in ((1, yaw), (0, pitch), (2, roll)):
        for _ in range(abs(n)):
            i, j = S.PAIRS[(a, 1 if n > 0 else -1)]
            o.turn(i, j, k)
    return o.W


# =====================================================================
# The area instance and the NUDGE (the plan's section 4)
# =====================================================================

def cone10():
    """The widest view's circumscribed half-angle, 1/1024 turn, rounded up."""
    deg = max(math.degrees(math.atan(math.hypot(g['w'] * 8 / g['fx16'], g['h'] * 8 / g['fy16'])))
              for g in T.ADAPTERS.values())
    return int(math.ceil(deg / 360 * 1024)), deg


CONE10, CONE_DEG = cone10()
NUDGE_MARGIN = 3        # 1/1024 turn (1.05 degrees) past the rule
NUDGE_PASSES = 6
AREA_ITEMS = 4
# The area build's whole cost, summed over the drop-out's steps (17.11): one
# bound for KESTREL and for every generated system (REGULUS-SPEC 18.8.2 (a)).
# No tick pays it: the worst single step is under 10k cycles. 240k since
# GENVER 5's local forms (18.8.2 (c)): each formed local a candidate.
AREA_CYC_MAX = 240000


def need10(a, b):
    return 2 * CONE10 + rule_angle(a['kind'], a['t']) + rule_angle(b['kind'], b['t'])


def push(dk, dj, ang):
    """dk turned in the plane of (dj, dk) until it is `ang` from dj. 15 MUL,
    a root, 3 DIV."""
    c = dot14(dk, dj)
    u = [dk[i] - ((c * dj[i]) >> 14) for i in range(3)]
    C(mul=3, mem=6, alu=6)
    if abs(u[0]) + abs(u[1]) + abs(u[2]) < 512:          # (anti)parallel: any
        a = min(range(3), key=lambda i: abs(dj[i]))      # perpendicular will do
        e = [16384 if i == a else 0 for i in range(3)]
        u = [e[i] - ((dj[a] * dj[i]) >> 14) for i in range(3)]
        C(mul=3)
    u = unit14(u)
    cs, sn = cos10(ang), sin10(ang)
    C(mul=6, mem=6, alu=6)
    return [(cs * dj[i] + sn * u[i]) >> 14 for i in range(3)]


def make_area(sy, P, pin=None, near=None, pin_d=None):
    """The area instance at P: up to AREA_ITEMS bodies, their directions
    adjusted as little as possible so that no two can share the view.
    pin: the POI that must keep its true direction (the destination) - or
    pin_d, when given (N6: the direction the jump showed it at, jump_dir).
    -> dict(items=[dict(i, kind, d, d_true, t, moved10)], glare=[sky entries],
            dropped=[i]).  Deterministic; integer; runs once per area."""
    sk = sky(sy, P, near)
    cand = [e for e in sk if not e['here'] and e['sky'] and e['disc']]  # (17.1.2)
    # priority: the pinned body; the sun (the light: a planet's lit side
    # must face the sun that is drawn); planets, the largest first; nebulae
    cand.sort(key=lambda e: (e['i'] != pin, e['kind'] != K_SUN, e['kind'] == K_NEBULA, -e['t'], e['i']))
    C(alu=12 * len(cand))
    kept, dropped = [], []
    for e in cand:
        if len(kept) == AREA_ITEMS:
            dropped.append(e['i'])
            continue
        d = list(pin_d) if e['i'] == pin and pin_d is not None else list(e['d'])
        ok = True
        for _ in range(NUDGE_PASSES + 1):
            worst = None
            for k in kept:
                nd = need10(e, k)
                if nd + NUDGE_MARGIN > 512:
                    worst = (1 << 30, k, nd)
                    break
                over = dot14(d, k['d']) - cos10(nd)
                if over > 0 and (worst is None or over > worst[0]):
                    worst = (over, k, nd)
            if worst is None:
                break
            if worst[0] == 1 << 30:
                ok = False
                break
            d = push(d, worst[1]['d'], worst[2] + NUDGE_MARGIN)
        else:
            ok = False
        if not ok:
            dropped.append(e['i'])
            continue
        moved = dot14(d, e['d'])
        kept.append(dict(i=e['i'], kind=e['kind'], d=d, d_true=e['d'], t=e['t'], cosmoved=moved))
    keptset = {k['i'] for k in kept}
    glare = [e for e in sk if not e['here'] and e['i'] not in keptset]
    return dict(items=kept, glare=glare, dropped=dropped, P=P)


def angle_deg(a, b):
    na = math.sqrt(sum(c * c for c in a))
    nb = math.sqrt(sum(c * c for c in b))
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)) / na / nb))))


def area_proof(area):
    """rrsim.area_check's rule in exact arithmetic on an area instance: every
    pair further apart than twice the cone plus both angular radii. -> the
    failures."""
    bad = []
    it = area['items']

    def size(e):
        if e['kind'] == K_SUN:
            return math.degrees(math.atan(2 * e['t'] / 4096.0))
        return math.degrees(math.atan(e['t'] / 4096.0))
    for a in range(len(it)):
        for b in range(a + 1, len(it)):
            sep = angle_deg(it[a]['d'], it[b]['d'])
            need = 2 * CONE_DEG + size(it[a]) + size(it[b])
            if sep <= need:
                bad.append('%d-%d: %.1f apart, need %.1f' % (it[a]['i'], it[b]['i'], sep, need))
    return bad


# =====================================================================
# The overlay: squares on points of interest, and the selection
# =====================================================================

FA_ZMIN = S.FA_ZMIN                 # the backdrop's pick: 51 degrees off the nose
COS_PICK = 16135                    # 10 degrees: aiming inside this selects
COS_KEEP = 15897                    # 14 degrees: the selection's own hysteresis
COS_STEAL = 16322                   # 5 degrees: another POI this close takes it
MAX_MARK = 6            # 8 is 12,000 cycles a frame more (`costs`, the plan's 10.3)
MARK_HALF, SEL_HALF = 4, 6      # a square is 9 pixels high, the selection's 13
MARK_DISC_MAX = 16      # a square round a disc is at most this half-height (was
#                         40): R3D erases and presents a marker as ONE box, so a
#                         square round a large disc copies the disc's whole
#                         area twice a frame (Wave N4, measured: 17.19)
MK_GLARE, MK_SQUARE, MK_SELECT, MK_EDGE = 0, 1, 2, 3


def displayed_dirs(sy, area):
    """What the overlay and the selection use: a kept body's NUDGED direction,
    everything else's true one. -> {poi: d}"""
    out = {e['i']: e['d'] for e in area['glare']}
    out.update({k['i']: k['d'] for k in area['items']})
    return out


def select(dirs, W, cur):
    """The selection rule, run in the TICK (it decides where a jump goes, so
    it is simulation): the current selection is kept while it is inside the
    KEEP cone, unless another POI is inside the STEAL cone and nearer the
    nose; with none, the POI nearest the nose inside the PICK cone. LATCHED:
    looking away keeps the last selection. -> poi or None"""
    return select_z({i: view_z(W, d) for i, d in dirs.items()}, cur)


def select_z(zs, cur):
    """select()'s rule on cosines already worked out: zs {poi: view_z} of
    every POI that has a direction (one that is HERE has none). The tick
    (nav_tick) runs it on the block's zs, refreshed three a tick."""
    best = max(zs, key=lambda i: (zs[i], -i)) if zs else None
    C(alu=4 * len(zs))
    if cur is not None and cur in zs:
        if best != cur and zs[best] >= COS_STEAL and zs[best] > zs[cur]:
            return best
        if zs[cur] >= COS_KEEP:
            return cur
        if best is not None and zs[best] >= COS_PICK:
            return best
        return cur                          # latched
    return best if best is not None and zs[best] >= COS_PICK else None


def markers(sy, dirs, W, g, sel, area=None, style=MK_SQUARE):
    """The overlay's marker list for one frame: the selection first, then the
    POIs nearest the nose, MAX_MARK at most. -> [(x, y, half, style, poi)],
    view pixels. A POI off the view is no marker - but the selection, which
    is pinned to the view's edge (MK_EDGE)."""
    tsize = {k['i']: k['t'] for k in area['items']} if area else {}
    cand = []
    for i, d in dirs.items():
        z = view_z(W, d)
        if z < FA_ZMIN and i != sel:        # (Wave N4: over 51 degrees off the
            continue                        # nose no square can be in a view -
            #                                 the cull is free, and proved so)
        cand.append((i != sel, -z, i))
    cand.sort()
    out = []
    w, h = g['w'], g['h']
    for _, _, i in cand:
        if len(out) == MAX_MARK:
            break
        v = to_view(W, dirs[i])
        pc = R.project_centre(v, g)
        C(mul=2, div=2, alu=10)
        if pc is None:
            if i == sel:                    # behind or far off: pin to the edge
                # (Wave N4: on the box of the view's border by the larger
                # of x and y, truncated - two IDIVs, no 32-bit divisor)
                m = max(abs(v[0]), abs(v[1]), 1)
                x = w // 2 + T.idiv_trunc(v[0] * (w // 2 - 4), m)
                y = h // 2 + T.idiv_trunc(v[1] * (h // 2 - 4), m)
                C(mul=2, div=2)
                out.append((x, y, 3, MK_EDGE, i))
            continue
        x = ((pc[0] + 8) >> 4) + w // 2
        y = ((pc[1] + 8) >> 4) + h // 2
        half = SEL_HALF if i == sel else MARK_HALF
        if i in tsize:                      # round the disc it marks
            half = max(half, min(((tsize[i] * g['fy16']) >> 16) + 3, MARK_DISC_MAX))
        hx = half * g['fx16'] // g['fy16']
        if not (-hx <= x < w + hx and -half <= y < h + half):
            if i == sel:
                out.append((max(4, min(w - 5, x)), max(4, min(h - 5, y)), 3, MK_EDGE, i))
            continue
        out.append((x, y, half, MK_SELECT if i == sel else style, i))
    return out


# =====================================================================
# The jump (the plan's section 6) and interception (section 7)
# =====================================================================

TICKS_S = 36.41
JT_SPOOL = 36           # ticks: the drive charges and the nose swings on
JT_MIN, JT_MAX, JT_SH = 146, 364, 7     # 4 s .. 10 s; + a tick every 128 su
JT_DROP = 18            # ticks: the drop-out (the area is built here)
SEG_TICKS = 64          # an interception decision every 1.76 s of jump
SEG_GRACE = 2           # decisions skipped after a drop-out or a fight
DROP_MIN8 = 3           # (RR_SIMVER 83, REGULUS-SPEC 17.8.5) no drop-out - an
                        # interception, a SHORT's stand-off - before 3/8 of a
                        # jump's ticks, nor before SEG_TICKS: jump_min
MIN_RULE = True         # (the red arms' switch: off, the rule before 83 - the
                        # first decision at SEG_TICKS, a stand-off at once)


def jump_min(n):
    """(RR_SIMVER 83, REGULUS-SPEC 17.8.5; NAV's nv_jmin) A jump of n ticks'
    FIRST DECISION TICK: max(SEG_TICKS, (n x DROP_MIN8) >> 3) - 64 at a 4 s
    hop (44%), 136 at a 10 s crossing (37%). Its decision points are this
    tick and every SEG_TICKS after it (never in the last DROP_LOCK), and a
    SHORT's stand-off reached before it fires at it (rrenc.stand_fires). The
    owner: no "jump, immediately intercepted for the encounter". MIN_RULE
    off: SEG_TICKS, the rule before (the points at every SEG_TICKS)"""
    if not MIN_RULE:
        return SEG_TICKS
    return max(SEG_TICKS, (n * DROP_MIN8) >> 3)
ENEMY_HU = 20000        # 10 km: where an interceptor appears
ARRIVE_HU = 6000        # 3 km: where a station or a prop is on arrival

# the ease: progress (0..65535) by time (0..256). Smootherstep: the speed
# rises from nothing and falls to nothing, so a body's growth lands softly.
EASE = [min(65535, T.rnd(65536 * (6 * u ** 5 - 15 * u ** 4 + 10 * u ** 3)))
        for u in (i / 256.0 for i in range(257))]


def stop_point(sy, P0, dest):
    """Where a jump to POI `dest` ends: short of a body, where its disc is at
    the close-up ceiling; at a local object, on it. -> (Pstop, L, ticks)"""
    p = sy['pois'][dest]
    B = ppos(p)
    v = [B[c] - P0[c] for c in range(3)]
    C(mem=6, alu=6, mul=3)
    L = isqrt32(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if p['kind'] in BODIES:
        ceil_t = T_SUN_NEAR if p['kind'] == K_SUN else T_PLANET_NEAR if p['kind'] == K_PLANET else 4096
        stand = idiv(p['r'] << 12, ceil_t) + 1          # su from its centre
        run = max(L - stand, 0)
    else:
        run = L
    C(mul=3, div=3)
    Ps = [P0[c] + T.idiv_trunc(v[c] * run, max(L, 1)) for c in range(3)]
    n = max(JT_MIN, min(JT_MAX, JT_MIN + (run >> JT_SH)))
    return Ps, run, n


def jump_pos(P0, Ps, t, n):
    """The position t ticks into a jump of n: one DIV, a table, three MULs."""
    C(div=1, mem=2, mul=3, alu=9)
    f = EASE[min((t << 8) // n, 256)]
    return [P0[c] + (((Ps[c] - P0[c]) * (f >> 1)) >> 15) for c in range(3)], f


def zone_of(sy, P):
    """-> (index, danger, enc): the first zone that holds P (x and y only: a
    system is nearly flat), else the system's own. A disc is two compares and
    two MULs; a ring a root; a lane two MULs and a DIV."""
    for zi, z in enumerate(sy['zones']):
        s = z['shape']
        if s[0] == Z_DISC:
            dx, dy = P[0] - s[1], P[1] - s[2]
            C(mem=4, alu=8)
            if abs(dx) > s[3] or abs(dy) > s[3]:
                continue
            C(mul=3)
            if dx * dx + dy * dy <= s[3] * s[3]:
                return zi, z['danger'], z['enc']
        elif s[0] == Z_RING:
            c = sy['pois'][s[1]]
            dx, dy = P[0] - c['x'], P[1] - c['y']
            C(mul=2, mem=4, alu=8)
            r = isqrt32(dx * dx + dy * dy)
            if s[2] <= r <= s[3]:
                return zi, z['danger'], z['enc']
        else:
            a, b = sy['pois'][s[1]], sy['pois'][s[2]]
            ax, ay = b['x'] - a['x'], b['y'] - a['y']
            px, py = P[0] - a['x'], P[1] - a['y']
            C(mul=4, div=1, mem=8, alu=16)
            ll = isqrt32(ax * ax + ay * ay) or 1
            along = (px * ax + py * ay) // ll           # su along the lane
            across = abs(px * ay - py * ax) // ll       # su off it
            if 0 <= along <= ll and across <= s[3]:
                return zi, z['danger'], z['enc']
    return 0xFF, sy['danger'], sy['enc']


def lcg(seed):
    """rrsim.draw: the simulation's generator, one draw per decision."""
    seed = (seed * 25173 + 13849) & 0xFFFF
    C(mul=1, mem=2, alu=2)
    return seed, seed >> 8


class Jump:
    """A jump as the tick runs it. State is what would join the block."""

    def __init__(self, sy, P0, dest, seed, grace=0, odds=0):
        self.sy, self.P0, self.dest, self.seed = sy, list(P0), dest, seed & 0xFFFF
        self.odds = odds        # (12.7.12) the fit's ODDS byte: odds_byte
        self.Ps, self.run, self.n = stop_point(sy, P0, dest)
        self.t = 0
        self.grace = grace
        self.P = list(P0)
        self.f = 0
        self.event = None       # None, ('arrive',), ('intercept', zone, row, ship)
        self.rolls = []

    def tick(self):
        """One tick of the jump: jump_step, the step nav_tick runs, with
        this object's own generator."""
        if self.event:
            return self.event

        def draw():
            self.seed, r = lcg(self.seed)
            return r
        self.event = jump_step(self, self.sy, draw)
        return self.event


def min_check(sy, seeds=60):
    """(RR_SIMVER 83, REGULUS-SPEC 17.8.5) every ordered pair of `sy`'s
    POIs, jumped from the first's stop point under `seeds` generator seeds
    at the zones' danger x4 (so the rolls hit): -> (the interceptions
    BEFORE floor(3/8) of the jump's ticks or SEG_TICKS, the interceptions at or
    after it)"""
    early = late = 0
    pois = sy['pois']
    syx = dict(sy, zones=[dict(z, danger=min(255, z['danger'] * 4)) for z in sy['zones']],
               danger=min(255, sy['danger'] * 4))
    for a in range(len(pois)):
        P0 = stop_point(sy, ppos(pois[(a + 1) % len(pois)]), a)[0]
        for b in range(len(pois)):
            if a == b:
                continue
            for sd in range(1, seeds + 1):
                j = Jump(syx, P0, b, sd * 2654 + 1)
                while not j.tick():
                    pass
                if j.event[0] == 'intercept':
                    if j.t < (3 * j.n) >> 3 or j.t < SEG_TICKS:
                        early += 1
                    else:
                        late += 1
    return early, late


def odds_byte(cls, utils=None):
    """THE FIT'S INTERCEPTION ODDS (REGULUS-SPEC 12.7.12, 17.8; RR_SIMVER
    50) as the NAV block's `odds` byte: rrship.util_terms' fraction (WARHORN
    x5/4, HUSH x3/4, each fitted one a factor) in sixteenths - 20, 12, 25,
    15 or 9 - and 0 for none (x1). Exact: 16 is a multiple of 4 x 4."""
    n, d = _SH.util_terms(cls, utils)['odds']
    m = 16 * n // d
    assert m * d == 16 * n
    return 0 if m == 16 else m


ODDS_TRACK = 0x80       # (RR_SIMVER 56, REGULUS-SPEC 20.16.1) the odds byte's
                        # bit 7: A TRACKER on the hull (x5/4), set at a run's
                        # reinit from RRRN_TALKX (or by the talk, in flight)
                        # and cleared at a lane's ARRIVAL (lane_arrive)
ODDS_SLIP = 0x40        # (RR_SIMVER 57, REGULUS-SPEC 17.8.3) bit 6: the class's
                        # drive JUMPS THROUGH AN INTERDICTION (rrship `slip`:
                        # the PILGRIM), set with a run's tanks (fuel_set) -
                        # no factor: odds_danger's fraction is bits 0-5
ODDS_FRAC = 0x3F        # (the fit's sixteenths: 9..25)


def odds_danger(danger, m):
    """A zone's danger (odds of 256 a roll) under the odds byte `m`: danger
    x (m & 3Fh) / 16, at most 255, a 0 leaving it; then (RR_SIMVER 56) bit
    7, a TRACKER, x5/4, at most 255 (the guest's nv_zodds). Bit 6 (57,
    ODDS_SLIP) is no factor."""
    f = m & ODDS_FRAC
    if f:
        danger = min(255, danger * f >> 4)
    if m & ODDS_TRACK:
        danger = min(255, danger * 5 >> 2)
    return danger


def jump_step(j, sy, draw, mid=None, skirm=False):
    """THE JUMP'S TICK (REGULUS-SPEC 17.8; nav_tick's NM_JUMP step, and
    Jump.tick's): j has P0, Ps, t, n, grace, P (and f, rolls); draw() is the
    simulation's generator, one draw a call. t += 1; P along the ease; the
    last tick lands on Ps exactly (an ARRIVAL); else at a DECISION POINT -
    every SEG_TICKS, never in the last DROP_LOCK - a grace is spent, or the
    zone at P and ONE draw: under its danger an INTERCEPTION, one draw for
    the table's row by cumulative weight, one for the place. -> None,
    ('arrive',) or ('intercept', zone, (weight, faction, ship, profile), r3)

    `skirm` (RR_SIMVER 71, REGULUS-SPEC 18.26.5: a flight with SF_SKIRM,
    SETUP's QUICK SKIRMISH): a decision point is passed - no grace spent, no
    draw, no interception. A skirmish is its fight and nothing else."""
    j.t += 1
    j.P, j.f = jump_pos(j.P0, j.Ps, j.t, j.n)
    if j.t >= j.n:
        j.P = list(j.Ps)
        return ('arrive',)
    if mid is not None:                 # (F1/F2: the spend, and the roll when the
        x = mid(j)                      # tank runs dry - before the decision point)
        if x is not None:
            return x
    tm = jump_min(j.n)                  # (RR_SIMVER 83, 17.8.5)
    if j.t < tm or (j.t - tm) % SEG_TICKS or j.t > j.n - DROP_LOCK:
        return None
    if skirm and SKIRM_RULE:            # (RR_SIMVER 71) a skirmish's jump
        return None                     # meets nobody
    if j.grace:
        j.grace -= 1
        return None
    zi, danger, enc = zone_of(sy, j.P)
    danger = odds_danger(danger, getattr(j, 'odds', 0))     # (WARHORN, HUSH)
    r = draw()                                      # decision 1: is there one
    j.rolls.append((j.t, zi, danger, r))
    if r >= danger:
        return None
    r2 = draw()                                     # decision 2: who
    acc = 0
    for row in sy['encs'][enc]:
        acc += row[0]
        if r2 < acc:
            break
    r3 = draw()                                     # decision 3: where
    return ('intercept', zi, row, r3)


# THE PILOT OF AN INTERCEPTOR (REGULUS-SPEC 12.8.1, 17.8; RR_SIMVER 24): the
# run's generator picks who flies it from its FACTION (the enemy table row's
# faction byte) and the node's danger TIER, without a draw - the pick is
# what the table says, so adding pilots changes no recording's ticks, only
# the spawn record's byte 10. RR_SIMVER 41 (REGULUS-SPEC 21.2): the
# faction's two enemy pilots (tools/rrfac.py), the encounter row's SHIP's
# low bit picking which - fighters and raiders the first, gunships the
# second; a faction past the table (or NOBODY) flies SCALLYWAGS'.
# RR_SIMVER 43 (REGULUS-SPEC 21.2): the SEED picks, not the ship - the
# generator's word as decision 3 left it, bit rrfac.PICK_BIT, 5 (bit 7 is
# the parley's odds, bit 6 the ladder's hull - pick_enemy - so pilot and
# hull are independent), so a faction with no gunship row still meets both.
PILOT_TABLE = _F.PILOT_TABLE    # [faction * 2 + seed bit PICK_BIT] -> pilot id


# THE PARLEY (RR_SIMVER 38, REGULUS-SPEC 20.8): an interception whose row is
# here - by faction, the encounter row's SLOT (before the ladder's pick) -
# opens with a HAIL: the spawn record's profile byte gets SPAWN_PARLEY and the
# enemy holds (rrsim AI_HOLD) until the talk ends or its patience runs out. No
# draw: the table reads what the interception drew. Today the PIRATES'
# fighter and raider rows; the LANE GUARD and the gunships fight at once.
# RR_ABI 101 (REGULUS-SPEC 21.3): EVERY faction's fighter and raider rows,
# each to its own parley talk (rrfac's par) - only ops the guest has.
# RR_SIMVER 39 (the owner, 2026-12-08: "only sometimes the hail and offer
# when interdicted by a pirate"): SOMETIMES - when the generator's LOW byte,
# as decision 3 (where) left it, is under PARLEY_ODDS. No fresh draw: the
# low byte is the recorded seed's (st.seed), which decision 3's high byte
# does not reveal (an LCG mod 2^16's low byte is its own sequence), so the
# odds are about PARLEY_ODDS / 256 and a replay holds them.
PARLEY = {f: (0, 2) for f in range(1, _F.F_N)}  # faction -> the ship rows that parley
PARLEY_ODDS = 128               # ...of 256: about half of those interceptions
# THE DEMAND (V0) by the node's tier (REGULUS-SPEC 20.8.1). 150 .. 1500 until
# 2026-12-16 - 60% of the poorest background's 250 CR start at tier 0, and
# never moved when jump fuel went to 400 (round 4). The owner: "Bribes for
# fights are too expensive at the start of the game; lets scale them by
# tier ... paying at the wrong time ... might end your run". Then 25 .. 850,
# and the same day (the owner): "lets cap those lower - we don't really
# scale credits towards the end so much they can afford to pay the late
# tier prices. So 25, 40, 75, 110, 155, 210, 260, 320 - and then lets add a
# rng roll, so the pirate can demand up to 15% more". CHEAP EARLY, RISING,
# CAPPED (demand_bad).
DEMAND = (25, 40, 75, 110, 155, 210, 260, 320)
DEMAND_RMAX = 15                # THE ROLL: + 0..15% (demand_roll)
DEMAND_SALT = 0xE0              # the key's low byte: the pilot XOR this
DEMAND_CAP = 400                # (demand_bad) the most a demand may roll to


def demand_key(node, jumps, epilot):
    """(20.8.1) the demand roll's key: (the run's node << 8 | the pilot ^
    DEMAND_SALT) XOR the lanes crossed << 3 - a fact of this interception
    (a replay, a reload, C again: the same)"""
    return ((node & 255) << 8 | ((epilot ^ DEMAND_SALT) & 255)) ^ ((jumps << 3) & 0xFFFF)


def demand_roll(gseed, node, jumps, epilot):
    """(20.8.1) r, 0..DEMAND_RMAX: the high nibble of in_hash(gseed, key)"""
    import rrtalk
    return (rrtalk.in_hash(gseed, demand_key(node, jumps, epilot)) >> 12) & 15


def demand(tier, gseed=0, node=0, jumps=0, epilot=0, roll=True):
    """(20.8.1; NORMATIVE, SCR's nv_tkpir) V0, the parley's demand: the
    tier's (DEMAND, tier clamped to 7) + d x r / 100, r demand_roll's
    (roll False: none, the table's)"""
    d = DEMAND[min(tier, 7)]
    return d + (d * demand_roll(gseed, node, jumps, epilot)) // 100 if roll else d


def demand_bad(d=DEMAND):
    """(20.8.1) THE DEMAND's shape -> its faults (empty: cheap early,
    rising, capped): tier 0 past a tenth of the poorest background's start;
    tiers 0-2 past a quarter of a station's jump-fuel unit; not rising every
    tier; the most it rolls to (+ DEMAND_RMAX%) past DEMAND_CAP"""
    import rrship as SH
    pj, start = SH.FUEL['price_j'], min(b['credits'] for b in SH.BACKGROUNDS)
    out = []
    if len(d) != 8:
        out.append("%d tiers, not 8" % len(d))
    if d[0] * 10 > start:
        out.append("tier 0's %d past a tenth of the poorest start (%d)" % (d[0], start))
    out += ["tier %d's %d past a quarter of a jump-fuel unit (%d)" % (t, d[t], pj)
            for t in range(3) if d[t] * 4 > pj]
    out += ["tier %d's %d does not rise past tier %d's" % (t, d[t], t - 1)
            for t in range(1, len(d)) if d[t] <= d[t - 1]]
    top = max(d) + max(d) * DEMAND_RMAX // 100
    if top > DEMAND_CAP:
        out.append("the most a demand rolls to, %d, past %d" % (top, DEMAND_CAP))
    return out


def parley(faction, ship, seed=0):
    """-> SPAWN_PARLEY when an interceptor of `faction`'s row `ship` hails
    first, else 0: its row in PARLEY and `seed` (the generator's word after
    the interception's decision 3) with its low byte under PARLEY_ODDS"""
    if ship not in PARLEY.get(faction & S.SPAWN_FMASK, ()):
        return 0
    return S.SPAWN_PARLEY if (seed & 0xFF) < PARLEY_ODDS else 0


def scan_faction(elivery, epilot):
    """THE FACTION FLYING A SHIP, a ship scan's LIVE field (RR_ABI 102,
    REGULUS-SPEC 19.11.3; SCR's nv_live): the block's `elivery` (11.6.3,
    bits 2-5) when it flies a livery, else its pilot's faction (rrfac
    PILOT_FAC), else 0 - no line. -> the faction id (FACTIONS' index)"""
    f = (elivery >> 2) & 0x3F
    if not f:
        f = _F.PILOT_FAC[epilot] if epilot < len(_F.PILOT_FAC) else 0
    return f if f < len(FACTIONS) else 0


def pilot_for(faction, seed):
    """-> the pilot id (1..) an interceptor of `faction` flies, `seed` the
    generator's word after the interception's decision 3: rrfac.pilot_for"""
    f = faction & S.SPAWN_FMASK
    return PILOT_TABLE[(f if f < _F.F_N else 0) * 2 + ((seed >> _F.PICK_BIT) & 1)]


# THE LADDERS (RR_SIMVER 42, REGULUS-SPEC 19.9.4): WHAT an interceptor is.
# An encounter row names a faction and a SLOT - 0 light, 1 heavy, 2 fast (the
# row's ship byte, which named the fighter, gunship or raider until 41) - and
# the ladder turns it into a CLASS by the faction, the node's danger tier BAND
# (LADDER_BANDS: 0-2, 3-4, 5-7) and one bit of the seed: two candidates a
# cell, the second when bit 6 of the generator's low byte, as decision 3
# left it, is set (PARLEY reads bit 7 of the same byte; no fresh draw, so a
# replay holds it). A candidate in a LIVERY (11.6.3) is flown in its
# faction's paint: the spawn record's ship byte gets SPAWN_LIV and FLT
# takes the livery from the faction byte. Faction 0, a faction past the
# table and a slot past 2 keep the row's ship as it is. Every encounter
# table authors profile = slot (KESTREL's, rrgal.ENC_BASE). The factions
# are tools/rrfac.py's ids - THE faction table - so a ladder is keyed by
# rrfac's F_*; the cells are INVENTED (the owner's play test). This
# replaces ENEMY_UP.
_L = S.SPAWN_LIV
_N = {n: i for i, n in enumerate(S.SHIP_NAMES)}


def _c(*names):
    """A cell's two candidates: a name, '+' after it for its livery."""
    return tuple(_N[n.rstrip('+')] | (_L if n.endswith('+') else 0) for n in names)


LADDER_BANDS = (3, 5)           # tier < 3 band 0, < 5 band 1, else band 2
LADDER = {   # faction -> [band] -> (light, heavy, fast), each two candidates
    _F.F_MER: (  # THE MERIDIAN GUILD: its classes' hulls, in its paint
        (_c('lantern+', 'fighter+'), _c('pilgrim+', 'gunship+'), _c('lantern+', 'raider+')),
        (_c('lantern+', 'wren+'), _c('pilgrim+', 'atlas+'), _c('lantern+', 'magpie+')),
        (_c('lantern+', 'fighter+'), _c('atlas+', 'gunship+'), _c('magpie+', 'lantern+'))),
    _F.F_GOR: (  # GORSE CO: the company's work hulls armed
        (_c('wren+', 'fighter+'), _c('pilgrim+', 'gunship+'), _c('wren+', 'raider+')),
        (_c('wren+', 'magpie+'), _c('pilgrim+', 'gunship+'), _c('magpie+', 'raider+')),
        (_c('magpie+', 'wren+'), _c('atlas+', 'gunship+'), _c('magpie+', 'raider+'))),
    _F.F_SCW: (  # SCALLYWAGS LOCAL 9: knockoffs, then the cutter and the jalopy
        (_c('fighter+', 'cutter'), _c('gunship+', 'magpie+'), _c('raider+', 'raider+')),
        (_c('cutter', 'jalopy'), _c('jalopy', 'gunship+'), _c('raider+', 'lantern+')),
        (_c('cutter', 'jalopy'), _c('jalopy', 'gunship+'), _c('magpie+', 'raider+'))),
    _F.F_FED: (  # THE FEEDERATION: the prowler and the picket, the frigate, the warden -
        # (RR_SIMVER 67, REGULUS-SPEC 26.13) band 0 a patrol FIGHTER and a
        # GUNSHIP in its paint for most of the agile pair: a FED interceptor
        # at tiers 0-2 is a PICKET or a PROWLER 112 times in 256, not 240
        (_c('fighter+', 'prowler'), _c('gunship+', 'gunship+'), _c('picket', 'fighter+')),
        (_c('prowler', 'picket'), _c('frigate', 'frigate'), _c('picket', 'prowler')),
        (_c('prowler', 'picket'), _c('warden', 'frigate'), _c('prowler', 'picket'))),
    _F.F_ORG: (  # THE ORG: escorts, then the bigbox
        (_c('fighter+', 'fighter+'), _c('gunship+', 'fighter+'), _c('raider+', 'fighter+')),
        (_c('fighter+', 'lantern+'), _c('bigbox', 'gunship+'), _c('lantern+', 'raider+')),
        (_c('fighter+', 'lantern+'), _c('bigbox', 'bigbox'), _c('lantern+', 'raider+'))),
    _F.F_KLA: (  # THE KLANG: talons, a gunship in its paint
        (_c('talon', 'talon'), _c('gunship+', 'talon'), _c('talon', 'raider+')),
        (_c('talon', 'talon'), _c('talon', 'gunship+'), _c('talon', 'talon')),
        (_c('talon', 'talon'), _c('gunship+', 'talon'), _c('talon', 'talon'))),
}
LADDER_NFAC = max(LADDER)       # factions 1..LADDER_NFAC, every one present
assert LADDER_NFAC == _F.F_N - 1, "a ladder for every rrfac faction"
assert sorted(LADDER) == list(range(1, LADDER_NFAC + 1))
assert all(len(b) == 3 and all(len(c) == 3 and all(len(p) == 2 for p in c) for c in b)
           for b in LADDER.values())
assert all(r & 0x7F < S.ENEMY_N for b in LADDER.values() for c in b for p in c for r in p)
# CIVIL TRAFFIC (reserved, NOT built: 19.9.4's encounters phase) - who a
# faction's traffic would be; nothing reads this yet but the selfcheck
CIVIL_TRAFFIC = {_F.F_ORG: ('dropvan',), _F.F_GOR: ('mattock', 'skip', 'jerrycan'),
                 _F.F_MER: ('liner', 'bulker')}
assert all(S.SHIP_NAMES.index(n) >= S.CIVIL_FIRST for v in CIVIL_TRAFFIC.values() for n in v)

# CIVIL SHIPS (RR_SIMVER 49, REGULUS-SPEC 22.15.5): the ship a TRAFFIC or a
# CONTACT site's arrival places, by its holder - four hulls a faction, picked
# by the sim seed's bits 6-7 (no draw), each with its PROVOCATION choice: 'F'
# it FIGHTS BACK, else it flees; '+' its faction's livery. The factions with
# civil traffic fly it (CIVIL_TRAFFIC, REGULUS-FACTION-SHIPS 2's behaviour
# table: the mattock "does not flee"); the law, the pirates and the Klang have
# no civilians, so theirs are a PATROL, a salvage crew and warriors at peace
CIVIL_SHIPS = {
    _F.F_MER: ('liner', 'bulker', 'liner', 'bulker'),
    _F.F_GOR: ('mattock F', 'skip', 'jerrycan', 'skip'),
    _F.F_SCW: ('magpie+ F', 'jalopy F', 'magpie+ F', 'jalopy F'),
    _F.F_FED: ('prowler F', 'picket F', 'prowler F', 'picket F'),
    _F.F_ORG: ('dropvan', 'dropvan', 'dropvan', 'dropvan'),
    _F.F_KLA: ('talon F', 'talon F', 'talon F', 'talon F'),
}
CIV_FIGHTS = 0x40       # nv_civil's byte: the class | SPAWN_LIV | this
CIV_X = 800             # hu abeam: it passes 400 m off (22.15.5)
CIV_Z = 6000            # hu ahead: where the site's POI is at the arrival
assert sorted(CIVIL_SHIPS) == list(range(1, _F.F_N))
assert all(set(CIVIL_TRAFFIC[f]) <= {h.split()[0] for h in CIVIL_SHIPS[f]} for f in CIVIL_TRAFFIC)


def civil_byte(h):
    """'mattock F' -> nv_civil's byte: the class, | SPAWN_LIV for '+', |
    CIV_FIGHTS for 'F'."""
    name = h.split()[0]
    b = S.SHIP_NAMES.index(name.rstrip('+')) | (S.SPAWN_LIV if name.endswith('+') else 0)
    return b | (CIV_FIGHTS if h.endswith(' F') else 0)


def civil_bytes():
    """NAV's table (nv_civil): faction 1.. x the pick, a byte each."""
    return bytes(civil_byte(h) for f in range(1, _F.F_N) for h in CIVIL_SHIPS[f])


def civil_spawn(faction, tier, seed):
    """-> the CIVIL spawn record (11 bytes) a TRAFFIC or CONTACT site's
    arrival writes (22.15.5, NAV's si_civil): `faction` the site's holder
    resolved (0 or past the table: row 1's), `seed` the sim's seed word."""
    import struct
    f = faction & 15
    row = f if 1 <= f < _F.F_N else _F.F_MER
    b = civil_byte(CIVIL_SHIPS[row][(seed >> 6) & 3])
    fights = b & CIV_FIGHTS
    prof = S.SPAWN_CIVIL | (S.SPAWN_FIGHTS | 0 if fights else 2)
    t = min(tier, S.TIER_MAX)
    return struct.pack(S.SPAWN_FMT, 1, b & ~CIV_FIGHTS & 0xFF, prof, f | t << S.SPAWN_TSH,
                       CIV_X, 0, CIV_Z, pilot_for(f, seed))


def combat(st):
    """(RR_SIMVER 49, REGULUS-SPEC 22.15.3) COMBAT: a HOSTILE ship present -
    SF_ENEMY and not SF_CIVIL. NAV's NVF_CONTACT is this."""
    return st.flags & (S.SF_ENEMY | S.SF_CIVIL) == S.SF_ENEMY


def row_faction(row, sy):
    """An encounter row's faction (RR_SIMVER 44, REGULUS-SPEC 19.9.4): its
    own, or for 0 - "the system's own" - the system record's byte 14, its
    PRIMARY (rrgal node_roll, 21.1); KESTREL's is 0, so a 0
    row there stays faction 0 (no ladder, the scavengers' pilots)."""
    return row[1] or (sy.get('faction', 0) & S.SPAWN_FMASK)


def ladder_band(tier):
    return 0 if tier < LADDER_BANDS[0] else 1 if tier < LADDER_BANDS[1] else 2


def pick_enemy(faction, tier, slot, seed):
    """-> the spawn record's ship byte for an interceptor of `faction` in
    encounter slot `slot` at danger `tier`, `seed` the generator's word as
    decision 3 left it: the ladder's class (| SPAWN_LIV for its faction's
    livery), or the slot itself where no ladder applies."""
    f = faction & S.SPAWN_FMASK
    if f not in LADDER or slot > 2:
        return slot
    return LADDER[f][ladder_band(tier)][slot][(seed >> 6) & 1]


def ladder_bytes():
    """NAV's table (nv_ladder): faction 1.. x band x slot x pick, a byte each."""
    return bytes(LADDER[f][b][c][p] for f in range(1, LADDER_NFAC + 1)
                 for b in range(3) for c in range(3) for p in range(2))


def intercept_spawn(r3):
    """Where the interceptor appears, the player's frame, hu: 10 km out,
    inside 20 degrees of the nose (one draw: two nibbles)."""
    x = (((r3 >> 4) & 15) - 8) * 800
    y = ((r3 & 15) - 8) * 500
    return [x, y, ENEMY_HU - (abs(x) >> 2) - (abs(y) >> 2)]


def autopilot(W, d, k=4):
    """The spool-up's steering: the INPUT bits that turn the nose toward
    world direction d (NAV hands them to FLT with RRSV_SETINP, so the turn is
    the ship's own). -> (yaw, pitch) each -1, 0, 1 and whether it is on."""
    v = to_player(W, d)
    lim = v[2] >> (k + 1) if v[2] > 0 else 0
    yaw = 0 if abs(v[0]) <= lim and v[2] > 0 else (1 if v[0] > 0 else -1)
    pitch = 0 if abs(v[1]) <= lim and v[2] > 0 else (1 if v[1] > 0 else -1)
    return yaw, pitch, yaw == 0 and pitch == 0


# =====================================================================
# Scenes for rrrender, and the cost model
# =====================================================================

def neb_blobs(d_view, U, V):
    out = []
    for ush, vsh, r, mat, shade in S.NEB_BLOBS[0]:
        b = list(d_view)
        for sh, vec in ((ush, U), (vsh, V)):
            if sh & 0x7F:
                for c in range(3):
                    e = vec[c] >> (sh & 0x7F)
                    b[c] = b[c] - e if sh & 0x80 else b[c] + e
        out.append({"dir": b, "radius": r, "mat": S.MAT_IDS[mat], "shade": shade})
    return out


def backdrop_of(sy, item, W, sun_d=None):
    """An area item as rrrender's backdrop dict."""
    p = sy['pois'][item['i']]
    v = to_view(W, item['d'])
    if item['kind'] == K_NEBULA:
        a = min(range(3), key=lambda i: abs(item['d'][i]))
        e = [16384 if i == a else 0 for i in range(3)]
        d = item['d']
        Uw = unit14([e[1] * d[2] - e[2] * d[1] >> 14, e[2] * d[0] - e[0] * d[2] >> 14,
                     e[0] * d[1] - e[1] * d[0] >> 14])
        Vw = [d[1] * Uw[2] - d[2] * Uw[1] >> 14, d[2] * Uw[0] - d[0] * Uw[2] >> 14,
              d[0] * Uw[1] - d[1] * Uw[0] >> 14]
        return {"kind": "nebula", "blobs": neb_blobs(v, to_view(W, Uw), to_view(W, Vw))}
    bd = {"kind": "sun" if item['kind'] == K_SUN else "planet", "dir": v, "radius": item['t'],
          "mat": T.MAT[p['mat']], "shade": p['shade']}
    if p.get('form'):                       # a FORM (17.1.1): its template
        bd["kind"] = BT.KINDS[form_kind(p) - BT.KIND_FIRST]
        if item['kind'] == K_SUN:
            bd["radius"] = item['t'] << 1
        L = to_player(W, sun_d) if sun_d and item['kind'] != K_SUN else to_player(W, [0, 0, 16384])
        bd["night"] = [max(-127, min(127, (-L[0]) >> 7)), max(-127, min(127, L[1] >> 7))]
        bd["variant"] = form_var(p)
        return bd
    if item['kind'] == K_PLANET:
        L = to_player(W, sun_d) if sun_d else [57 << 7, -95 << 7, 0]
        nx, ny = (-L[0]) >> 7, L[1] >> 7
        if abs(nx) + abs(ny) < 8:
            nx, ny = 57, 95
        bd["night"] = [max(-127, min(127, nx)), max(-127, min(127, ny))]
        bd["nightmat"], bd["nightshade"] = T.MAT['night'], 1
        if sun_d:                           # RRSB_PHASE: toward the sun . toward
            d = item['d']                   # the player, at the disc (the sun far
            bd["phase"] = max(-127, min(127, -(sum(sun_d[c] * d[c] for c in range(3)) * 127 >> 28)))
    return bd


def pick(area, W):
    """FRAME's pick, as REGULUS-SPEC 12.6: the item furthest ahead, when it
    is inside 51 degrees of the nose."""
    best = None
    for it in area['items']:
        z = view_z(W, it['d'])
        if best is None or z > best[0]:
            best = (z, it)
    return best[1] if best and best[0] >= FA_ZMIN else None


def scatter(adapter, n=16):
    return R.advance({"dust": [[0, 0, 0]] * n, "dseed": 0}, adapter)["dust"]


BIG_SCALE = 1.25        # the approach ceiling: a local object with no enemy near is
#                         drawn up to this many times the size curve's ceiling


def big_grow(f):
    """The approach scale as RRSOL_BIG's growth g (S += (S >> 5) * g,
    REGULUS-SPEC 17.9): x1.25 is 8."""
    return int(round((f - 1.0) * 32))


def render(scene, adapter, big=1.0):
    """rrrender.render, counting what it drew: polygons, edges, rows and
    middle bytes, the meshes' apart from the discs'. -> (Frame, stats)"""
    st = dict(mesh_polys=0, mesh_rows=0, mesh_bytes=0, disc_polys=0, disc_edges=0,
              disc_rows=0, disc_bytes=0, objs=0)
    keep, keepm = R.polygon, R.draw_mesh
    inmesh = [False]

    def counted(fr, pts, ink):
        n0 = len(fr.spans)
        keep(fr, pts, ink)
        new = fr.spans[n0:]
        rows = len(new)
        mid = sum(max(0, (x1 - x0) // fr.ppb - 1) for _, x0, x1, _ in new)
        k = 'mesh' if inmesh[0] else 'disc'
        st[k + '_polys'] += 1
        st[k + '_rows'] += rows
        st[k + '_bytes'] += mid
        if not inmesh[0]:
            st['disc_edges'] += len(pts)

    def mesh(fr, t, *flash):            # (rrrender's hit flash, 11.3.2)
        inmesh[0] = True
        st['objs'] += 1
        try:
            keepm(fr, t, *flash)
        finally:
            inmesh[0] = False
    R.polygon, R.draw_mesh = counted, mesh
    if big != 1.0:                      # RRSOL_BIG (R3D reads it under NAVX)
        scene = dict(scene, navx=scene.get("navx") or {},
                     objects=[dict(o, big=True, grow=big_grow(big)) if o else o
                              for o in scene.get("objects", [])])
    try:
        if True:
            fr = R.render(scene, adapter)
    finally:
        R.polygon, R.draw_mesh = keep, keepm
    return fr, st


# Unit costs, cycles on the 4.77 MHz 8088 - MEASURED, REGULUS-SPEC 6.4, 6.5, 8.3
UC = {
    '1bpp':     dict(row=430, byte=28, pres_row=45, pres_word=40),
    '2bpp':     dict(row=472, byte=28, pres_row=45, pres_word=40),
    'planar16': dict(row=476, byte=41, pres_row=0, pres_word=0),
}
UC_FACE = 6400          # a mesh face's set-up (6.5)
UC_OBJ = 18800          # an object's set-up (8.3, D6)
UC_EDGE, UC_POLY = 1000, 960     # a disc polygon: an edge, the polygon (6.5)
UC_LPIX, UC_PIECE = 66, 550      # a line pixel, a piece's box (6.5 lever f)
UC_ERASE_BYTE, UC_ERASE_ROW = 9, 30      # PREDICTED from 6.5's erase rows
UC_FLIP = 36000         # the planar flip's retrace wait (6.4)
UC_DUST16, UC_DUSTPLOT = 22500, 2500
UC_HLINE, UC_VPIX = 200, 55      # a marker: a horizontal run, a vertical pixel (PREDICTED)
FIXED = dict(ticks=9000, w1frame=8000, hud=7200, spine=13400, sound=1900, dlist=9000)
#            two ticks with no enemy (PREDICTED: 6.5's 16k less the enemy's
#            share); W1.FRAME as EMPTY's 7.7k; the rest as measured
BUDGET = {'1bpp': 397727, '2bpp': 318182, 'planar16': 318182}


def box_cost(u, box, ppb_words=2):
    """Erase and present of one byte-aligned box (xb0, r0, xb1, r1)."""
    if not box:
        return 0, 0
    wb, rows = box[2] - box[0], box[3] - box[1]
    if len(box) == 5:                       # interlaced: its even rows
        rows = (rows + 1) // 2
    words = (wb + 1) // 2
    return (wb * rows * UC_ERASE_BYTE + rows * UC_ERASE_ROW,
            rows * (u['pres_row'] + u['pres_word'] * words))


def frame_cost(fr, st, extra_lines=(), nmark=(), ndust=16, turning=True, navframe=0, tickx=0):
    """A frame's cycles by stage, from what rrrender drew. PREDICTED: the
    unit costs are measured, their sum for a NAV scene is arithmetic."""
    u = UC[fr.fmt]
    lace = getattr(fr, 'bdlace', False)
    raster = ((st['mesh_rows'] + st['disc_rows']) * u['row']
              + (st['mesh_bytes'] + st['disc_bytes']) * u['byte']
              + st['mesh_polys'] * UC_FACE + st['disc_polys'] * UC_POLY + st['disc_edges'] * UC_EDGE
              + (st['disc_rows'] * 60 if lace else 0))        # a skipped row's step
    transform = st['objs'] * UC_OBJ + (4000 if fr.slots[0] else 0)
    erase = present = 0
    for n, b in enumerate(fr.slots):
        e, p = box_cost(u, b + (1,) if b and n == 0 and lace else b)
        erase += e
        present += p
    lines = 0
    for (x0, y0, x1, y1) in extra_lines:
        n = max(abs(x1 - x0), abs(y1 - y0)) + 1
        k = max(R.LINE_PIECE, -(-n // R.LINE_MAXPIECE))
        pieces = -(-n // k)
        lines += n * UC_LPIX + pieces * UC_PIECE
        pw, ph = abs(x1 - x0) // pieces + 1, abs(y1 - y0) // pieces + 1
        pb = (pw // (fr.ppb * 2) + 1)
        erase += pieces * (ph * (pb * 2 * UC_ERASE_BYTE + UC_ERASE_ROW)) * 1
        present += pieces * ph * (u['pres_row'] + u['pres_word'] * pb) * 2      # this frame's and last's
    marks = 0
    for (x, y, half, style, _) in nmark:
        hx = half * fr.g['fx16'] // fr.g['fy16']
        if style == MK_GLARE:
            marks += 5 * UC_VPIX + 300
            present += 3 * (u['pres_row'] + u['pres_word']) * 2
            continue
        k = 2 if style == MK_SELECT else 1
        marks += k * (2 * (UC_HLINE + (2 * hx // 8) * 30) + 2 * (2 * half + 1) * UC_VPIX) + 400
        wb = (2 * hx + 1) // fr.ppb + 2
        e, p = box_cost(u, (0, 0, wb, 2 * half + 1))
        erase += e
        present += p * 2
    if fr.fmt == 'planar16':
        present = UC_FLIP
    dust = (UC_DUST16 * ndust // 16) + UC_DUSTPLOT
    out = dict(ticks=FIXED['ticks'] + tickx, w1frame=FIXED['w1frame'] + navframe, transform=transform,
               dust=dust, erase=erase, raster=raster, lines=lines + marks, present=present,
               hud=FIXED['hud'], other=FIXED['spine'] + FIXED['sound']
               + (FIXED['dlist'] if fr.fmt != 'planar16' else 900))
    out['total'] = sum(out.values())
    out['budget'] = BUDGET[fr.fmt]
    return out


# =====================================================================
# Drawing the overlay, the glare and the streaks onto a rrrender Frame
# =====================================================================

INK_MARK = T.ink(T.MAT['beam'], 0)          # cyan; white on CGA, lit on Hercules
INK_SEL = T.ink(T.MAT['glow'], 0)           # orange
INK_GLARE = T.ink(T.MAT['dust'], 7)


def navx_markers(marks):
    """markers()'s list as the packet's (RRSNX_MARK, REGULUS-SPEC 17.9):
    [x, y, half, style, ink, tag] - R3D draws them (rrrender.marker_lines)."""
    ink = {MK_GLARE: INK_GLARE, MK_SQUARE: INK_MARK, MK_SELECT: INK_SEL, MK_EDGE: INK_SEL}
    return [[x, y, half, style, ink[style], i + 1] for x, y, half, style, i in marks[:R.NAVX_MAXMARK]]


def jump_move(speed):
    """A jump frame's RRSC_MOVE from its speed (0..63): the streaks' length
    is R3D's dust push of that move (rrrender.advance, streak_lines)."""
    return min(255, speed * 4)


def streaks(dust, g, speed, seed):
    """Dust as STREAKS (REGULUS-SPEC 17.9): R3D's own step of the first 12
    particles by the jump's move, each drawn from where it was. -> (new dust,
    the old dust, [(x0, y0, x1, y1)] the streaks, seed)"""
    a = R.advance({"dust": dust, "dseed": seed, "motion": {"move": jump_move(speed)},
                   "navx": {"streak": True}}, g)
    C(mem=4 * len(dust), alu=14 * len(dust))
    old = a.get("dust_old")
    lines = [ln[:4] for ln in R.streak_lines(old, a["dust"], g)] if old else []
    return a["dust"], old, lines, a["dseed"]


# =====================================================================
# Pictures
# =====================================================================

FONT = {  # 3x5, rows top to bottom, bit 2 = left
    'A': '25755', 'B': '65656', 'C': '34443', 'D': '65556', 'E': '74647', 'F': '74644',
    'G': '34553', 'H': '55755', 'I': '72227', 'J': '11152', 'K': '55655', 'L': '44447',
    'M': '57555', 'N': '65555', 'O': '25552', 'P': '65644', 'Q': '25573', 'R': '65655',
    'S': '34216', 'T': '72222', 'U': '55557', 'V': '55552', 'W': '55575', 'X': '55255',
    'Y': '55222', 'Z': '71247', '0': '75557', '1': '26227', '2': '61247', '3': '61216',
    '4': '55711', '5': '74616', '6': '34757', '7': '71222', '8': '75757', '9': '75716',
    ' ': '00000', '.': '00002', '-': '00700', ':': '02020', '!': '22202', '/': '11244',
    '%': '51245', '+': '02720', '>': '42124', '<': '12421', '=': '07070', ',': '00024',
    '\x01': '00200',    # VIS_DOT: the centred dot (17.12.1.4)
}


class Canvas:
    """An RGB picture: frames pasted in, and text in the 3x5 font."""

    def __init__(self, w, h, bg=(20, 20, 26)):
        self.w, self.h = w, h
        self.px = [bytearray(bytes(bg) * w) for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][3 * x:3 * x + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, c)

    def text(self, x, y, s, c=(230, 230, 230), k=2):
        for ch in s.upper():
            rows = FONT.get(ch, FONT['-'])
            for ry, d in enumerate(rows):
                for rx in range(3):
                    if int(d) >> (2 - rx) & 1:
                        self.rect(x + rx * k, y + ry * k, k, k, c)
            x += 4 * k
        return x

    def line(self, x0, y0, x1, y1, c, dash=0):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            if dash and (i // dash) & 1:
                continue
            self.set(x0 + (x1 - x0) * i // n, y0 + (y1 - y0) * i // n, c)

    def circle(self, cx, cy, r, c, dash=0, fill=False):
        if fill:
            for y in range(-r, r + 1):
                w = int(math.sqrt(r * r - y * y))
                for x in range(-w, w + 1):
                    self.set(cx + x, cy + y, c)
            return
        n = max(12, int(6.3 * r))
        for i in range(n):
            if dash and (i // dash) & 1:
                continue
            self.set(cx + int(round(r * math.cos(6.2832 * i / n))),
                     cy + int(round(r * math.sin(6.2832 * i / n))), c)

    def paste(self, rows, x, y):
        for j, r in enumerate(rows):
            if 0 <= y + j < self.h:
                n = min(len(r), 3 * (self.w - x))
                self.px[y + j][3 * x:3 * x + n] = r[:n]

    def save(self, path):
        R.write_png(path, self.w, self.h, [bytes(r) for r in self.px])


def frame_canvas(fr, caption, sub=''):
    rows = R.frame_rows(fr)
    w, h = len(rows[0]) // 3, len(rows)
    cv = Canvas(w + 8, h + 34)
    cv.paste(rows, 4, 4)
    cv.text(4, h + 9, caption)
    if sub:
        cv.text(4, h + 22, sub, (150, 160, 170))
    return cv


def cost_line(c):
    return '%dK OF %dK = %d%%' % (c['total'] // 1000, c['budget'] // 1000,
                                  100 * c['total'] // c['budget'])


def station_obj(pos_hu, yaw=28, pitch=10, roll=0, level=0):
    return {"model": "station", "level": level, "centre": list(pos_hu),
            "basis": [list(b) for b in R.euler_basis(yaw, pitch, roll)],
            "range": S.rlen(*pos_hu)}


def sun_dir(sy, P, area=None):
    """Toward the light: the sun's DISPLAYED direction in an area (so a
    planet's lit side faces the sun that is drawn), its true one in a jump."""
    if area:
        for k in area['items']:
            if k['i'] == sy['light']:
                return k['d']
    s = body_sky(sy['pois'][sy['light']], P)
    return s[0] if s else None


def scene_area(sy, area, W, adapter, local=None, big=1.0, dust=None):
    """An area's SCENE as FLT's FRAME would publish it."""
    it = pick(area, W)
    sc = {"objects": [None, local] if local else [], "light": R.DEFAULT_LIGHT, "navx": {},
          "backdrop": backdrop_of(sy, it, W, sun_dir(sy, area['P'], area)) if it else None,
          "dust": dust if dust is not None else scatter(adapter), "lines": []}
    sd = sun_dir(sy, area['P'], area)
    if sd:
        v = to_view(W, sd)
        sc["light"] = list(R.unit((v[0], v[1], v[2])))
    return sc


def name_line(sy, P, i):
    p = sy['pois'][i]
    s = body_sky(p, P)
    L = s[1] if s else 0
    z = zone_of(sy, (p['x'], p['y']))
    return '%-8s %-7s %5dK KM%s' % (p['name'], KIND_NAMES[p['kind']], L // 10,
                                    ' !' * (1 + (z[1] > 64)) if z[1] > 24 else '')


def try_big(scene, adapter, want):
    """The largest approach scale rrrender's 16-bit transform takes."""
    for f in (want, 1.35, 1.25, 1.12, 1.0):
        if f > want:
            continue
        try:
            fr, st = render(scene, adapter, f)
            return fr, st, f
        except AssertionError:
            continue
    raise RuntimeError('the transform takes no scale')


NW_OF_HIGHDOCK = (-12000, 14000, 0)


def poi_index(sy, name):
    for i, p in enumerate(sy['pois']):
        if p['name'].startswith(name.upper()):
            return i
    raise SystemExit('no such POI: ' + name)


def at_poi(sy, i, came_from=None, from_point=None):
    """The player's position on arrival at POI i (a jump from `came_from`,
    else from the sun's side): -> (P, W, area, local)."""
    p = sy['pois'][i]
    P0 = (from_point if from_point else ppos(sy['pois'][came_from]) if came_from is not None
          else (p['x'] // 2, p['y'] // 2, 0))
    Ps, run, n = stop_point(sy, P0, i)
    d = unit14([ppos(p)[c] - P0[c] for c in range(3)])
    W = look_at(d)
    body = p['kind'] in BODIES
    area = make_area(sy, Ps, pin=i if body else None, near=i if body else None)
    local = None if body else station_obj([0, 0, ARRIVE_HU])
    return Ps, W, area, local


def pics(out, adapters=('cga', 'herc', 'planar16')):
    os.makedirs(out, exist_ok=True)
    sy = KESTREL
    made = []

    def save(cv, name):
        path = os.path.join(out, name)
        cv.save(path)
        made.append(path)

    for ad in adapters:
        g = T.ADAPTERS[ad]
        # --- 1. the overlay at HIGHDOCK: the station ahead, squares on POIs
        hd = poi_index(sy, 'HIGHDOCK')
        P, W, area, local = at_poi(sy, hd, from_point=NW_OF_HIGHDOCK)
        dirs = displayed_dirs(sy, area)
        for tag, yaw, pit in (('a', 0, 0), ('b', 5, 1), ('c', -7, -1)):
            Wt = turned(W, yaw=yaw, pitch=pit)
            sel = select(dirs, Wt, None)
            sc = scene_area(sy, area, Wt, ad)
            lp = to_view(Wt, look_at_dir(W))
            if lp[2] > 0:
                sc["objects"] = [None, station_obj([lp[0] * ARRIVE_HU >> 14, lp[1] * ARRIVE_HU >> 14,
                                                    lp[2] * ARRIVE_HU >> 14])]
            mk = markers(sy, dirs, Wt, g, sel, area)
            sc["navx"] = {"markers": navx_markers(mk)}
            fr, st = render(sc, ad)
            c = frame_cost(fr, st, nmark=mk, navframe=nav_frame_cost(len(dirs), len(mk)), tickx=4800)
            cap = 'NAV OVERLAY AT HIGHDOCK  %s  %d MARKS' % (ad.upper(), len(mk))
            sub = (name_line(sy, P, sel) if sel is not None else 'NO SELECTION') + '   ' + cost_line(c)
            save(frame_canvas(fr, cap, sub), 'overlay_%s_%s.png' % (ad, tag))
        # --- 2. a jump: HIGHDOCK -> GORSE, eight frames
        gz = poi_index(sy, 'GORSE')
        j = Jump(sy, P, gz, seed=1)
        dj = unit14([j.Ps[c] - P[c] for c in range(3)])
        Wj = look_at(dj)
        dust, seed, old = scatter(ad, 12), 0xACE1, None
        shots = [int(j.n * u) for u in (0.04, 0.2, 0.4, 0.6, 0.78, 0.88, 0.95, 1.0)]
        prevf, k = 0, 0
        for t in range(1, j.n + 1):
            Pt, f = jump_pos(j.P0, j.Ps, t, j.n)
            speed = min(63, (f - prevf) >> 3)
            prevf = f
            if t % 2 == 0:                                  # a frame every two ticks
                dust, old, slines, seed = streaks(dust, g, speed, seed)
            if t in shots:
                skj = sky(sy, Pt, near=gz)
                dest = [e for e in skj if e['i'] == gz][0]
                item = dict(i=gz, kind=K_PLANET, d=dest['d'], t=dest['t'])
                gl = [(e['i'], e['d']) for e in skj if not e['here'] and e['i'] != gz]
                mk = markers(sy, dict(gl), Wj, g, None, style=MK_GLARE)
                if not dest['disc']:
                    mk += markers(sy, {gz: dest['d']}, Wj, g, gz)
                sc = {"objects": [], "light": R.DEFAULT_LIGHT, "dust": dust, "dust_old": old, "lines": [],
                      "navx": {"markers": navx_markers(mk), "streak": True},
                      "backdrop": backdrop_of(sy, item, Wj, sun_dir(sy, Pt)) if dest['disc'] else None}
                fr, st = render(sc, ad)
                c = frame_cost(fr, st, extra_lines=slines, nmark=mk, ndust=12,
                               navframe=nav_frame_cost(len(gl) + 1, len(mk)), tickx=jump_tick_cost() * 2 - FIXED['ticks'])
                cap = 'JUMP TO GORSE  %s  T+%.1fS OF %.1fS  %d%%' % (ad.upper(), t / TICKS_S, j.n / TICKS_S,
                                                                      100 * f // 65536)
                sub = 'RANGE %dK KM  DISC T=%d  %d STREAKS   %s' % (dest['L'] // 10, dest['t'], len(slines),
                                                                    cost_line(c))
                save(frame_canvas(fr, cap, sub), 'jump_%s_%d.png' % (ad, k))
                k += 1
        # --- 3. arrival at a planet: the primary object, close up
        for lace in ((False, True) if ad == 'herc' else (False,)):
            Pg, Wg, areag, _ = at_poi(sy, gz, came_from=hd)
            sc = scene_area(sy, areag, Wg, ad)
            sc["interlace"] = lace
            fr, st = render(sc, ad)
            c = frame_cost(fr, st)
            save(frame_canvas(fr, 'ARRIVAL AT GORSE  %s%s  THE PLANET IS THE PRIMARY' % (ad.upper(), ' INTERLACED' if lace else ''),
                              'T=%d OF 4096  %s' % (areag['items'][0]['t'], cost_line(c))),
                 'arrive_planet_%s%s.png' % (ad, '_il' if lace else ''))
        # --- 4. arrival at a station: the station large, its planet behind
        P, W, area, local = at_poi(sy, hd, came_from=poi_index(sy, 'ASH'))
        Wt = turned(W, yaw=-3, pitch=2)
        for name, rng, want in (('3km', ARRIVE_HU, 1.0), ('dock', 300, BIG_SCALE)):
            lp = to_view(Wt, look_at_dir(W))
            loc = station_obj([lp[0] * rng >> 14, lp[1] * rng >> 14, lp[2] * rng >> 14])
            sc = scene_area(sy, area, Wt, ad, local=loc)
            fr, st, f = try_big(sc, ad, want)
            c = frame_cost(fr, st)
            save(frame_canvas(fr, 'HIGHDOCK AT %s  %s  SCALE X%.2f' % (name.upper(), ad.upper(), f),
                              '%d FACES  %s' % (st['mesh_polys'], cost_line(c))), 'arrive_station_%s_%s.png' % (ad, name))
        # --- 5. interception: dropped out, the enemy 10 km ahead
        jj = None
        for sd in range(1, 400):
            jj = Jump(sy, ppos(sy['pois'][hd]), poi_index(sy, 'LANEGATE'), seed=sd)
            while not jj.tick():
                pass
            if jj.event[0] == 'intercept':
                break
        ar = make_area(sy, jj.P)
        Wi = look_at(unit14([jj.Ps[c] - jj.P[c] for c in range(3)]))
        e = intercept_spawn(jj.event[3])
        ship = S.SHIP_NAMES[jj.event[2][2]]
        sc = scene_area(sy, ar, Wi, ad)
        sc["objects"] = [{"model": ship, "level": 1, "centre": [e[0], -e[1], e[2]],
                          "basis": [list(b) for b in R.euler_basis(128, 0, 0)], "range": S.rlen(*e)}]
        fr, st = render(sc, ad)
        c = frame_cost(fr, st, tickx=7000)
        save(frame_canvas(fr, 'INTERCEPTED  %s  A %s AT %.1f KM' % (ad.upper(), ship.upper(), S.rlen(*e) / 2000.0),
                          'ZONE %s  SEED %d  T+%.1fS   %s' % (
                              sy['zones'][jj.event[1]]['name'] if jj.event[1] != 0xFF else 'OPEN SPACE',
                              jj.seed, jj.t / TICKS_S, cost_line(c))), 'intercept_%s.png' % ad)
    # --- 6. the system map
    for ad in ('cga', 'herc'):
        save(system_map(sy, ad, at=poi_index(sy, 'HIGHDOCK'), sel=poi_index(sy, 'GORSE')),
             'map_%s.png' % ad)
    return made


def look_at_dir(W):
    """The world direction of W's nose."""
    return [W[a][2] for a in range(3)]


MAP_COL = {
    'cga': dict(bg=(0, 0, 0), a=(85, 255, 255), b=(255, 85, 255), w=(255, 255, 255)),
    'herc': dict(bg=(0, 0, 0), a=(240, 236, 220), b=(240, 236, 220), w=(240, 236, 220)),
}


# WHERE YOU HAVE BEEN (REGULUS-SPEC 17.12.1.4): the map list's first cell
VIS_DOT = 1                             # nv_gput's code for the centred dot
GDOT8 = (0, 0, 0, 0x18, 0x18, 0, 0, 0)  # SCR's nv_gdot8 (Hercules, 8 x 8)
GDOT_ROWS = (0, 0, 4, 0, 0, 0)          # the small font's glyph 66: the '+''s centre


def map_mark(i, here, vis):
    """The list row's first cell for POI i: '+' HERE, the centred dot
    (VIS_DOT) for one BEEN AT this visit (bit i of vis), else a blank."""
    if i == here:
        return ord('+')
    if i < 16 and vis >> i & 1:
        return VIS_DOT
    return ord(' ')


def visit_tick(vis, here):
    """NAV's si_tick's marks, a tick: the run's node's word (run_vmap,
    RR_ABI 130 - kept a run, nothing cleared) with HERE's bit set (0FFh,
    open space: none) -> the word."""
    if here < 16:
        vis |= 1 << here
    return vis


def system_map(sy, adapter, at=None, sel=None, vis=0):
    """The MAP screen: the system from above. x right, y up the screen; a
    POI's height is a stalk to its place on the plane (limited verticality:
    one stalk says it all). Screen pixels of the adapter, scaled for the PNG.
    vis: the BEEN-AT bits (17.12.1.4), each a centred dot in the list."""
    sw, sh = T.ADAPTERS[adapter]['screen']
    kx, ky = T.ADAPTERS[adapter]['png_scale']
    col = MAP_COL[adapter]
    k = 1 if adapter == 'cga' else 2
    tk = 1 if adapter == 'cga' else 2
    mw, mh = sw - (96 if adapter == 'cga' else 240), sh - 14 * k    # (LY_MAPW 224 / 480)
    cx, cy = mw // 2, 8 * k + mh // 2
    sc_x = (mw // 2 - 6) / 16500.0
    sc_y = (mh // 2 - 4) / 16500.0
    cv = Canvas(sw, sh, col['bg'])

    def xy(x, y):
        return cx + int(round(x * sc_x)), cy - int(round(y * sc_y))
    cv.text(2, 1, map_title(sy), col['w'], tk)     # (17.12.1.3)
    for z in sy['zones']:
        s = z['shape']
        if not z['danger']:
            continue
        if s[0] == Z_DISC:
            x, y = xy(s[1], s[2])
            for i in range(120):
                if (i // 3) & 1:
                    continue
                a = 6.2832 * i / 120
                cv.set(x + int(s[3] * sc_x * math.cos(a)), y + int(s[3] * sc_y * math.sin(a)), col['b'])
        elif s[0] == Z_RING:
            c = sy['pois'][s[1]]
            for rr in (s[2], s[3]):
                for i in range(240):
                    if (i // 2) & 1:
                        continue
                    a = 6.2832 * i / 240
                    cv.set(cx + int(c['x'] * sc_x + rr * sc_x * math.cos(a)),
                           cy - int(c['y'] * sc_y + rr * sc_y * math.sin(a)), col['b'])
        else:
            a, b = sy['pois'][s[1]], sy['pois'][s[2]]
            cv.line(*xy(a['x'], a['y']), *xy(b['x'], b['y']), col['b'], dash=3)
    if at is not None and sel is not None:
        a, b = sy['pois'][at], sy['pois'][sel]
        cv.line(*xy(a['x'], a['y']), *xy(b['x'], b['y']), col['w'], dash=2)
    lx = mw + 4
    ly = 10 * k
    for i, p in enumerate(sy['pois']):
        x, y = xy(p['x'], p['y'])
        zpx = int(round((p['z'] << ZSH) * sc_y * 3))
        if zpx:
            cv.line(x, y, x, y - zpx, col['a'])
            cv.set(x - 1, y, col['a'])
            cv.set(x + 1, y, col['a'])
        y -= zpx
        kd = p['kind']
        if kd == K_SUN:
            cv.circle(x, y, 3 * k, col['w'], fill=True)
        elif kd == K_PLANET:
            cv.circle(x, y, max(1, min(3, p['r'] // 30 + 1)) * k, col['a'], fill=True)
        elif kd == K_NEBULA:
            cv.circle(x, y, 5 * k, col['b'], dash=2)
            cv.circle(x + 2 * k, y - k, 3 * k, col['b'], dash=2)
        else:
            for d in range(-k, k + 1):
                cv.set(x + d, y - k, col['w'])
                cv.set(x + d, y + k, col['w'])
                cv.set(x - k, y + d, col['w'])
                cv.set(x + k, y + d, col['w'])
        if i == sel:
            for d in range(-3 * k, 3 * k + 1):
                for q in (-3 * k, 3 * k):
                    cv.set(x + d, y + q, col['w'])
                    cv.set(x + q, y + d, col['w'])
        if i == at:
            cv.line(x - 4 * k, y, x - 2 * k, y, col['w'])
            cv.line(x + 2 * k, y, x + 4 * k, y, col['w'])
            cv.line(x, y - 4 * k, x, y - 2 * k, col['w'])
            cv.line(x, y + 2 * k, x, y + 4 * k, col['w'])
        c = col['w'] if i in (sel, at) else col['a']
        mk = map_mark(i, at, vis)
        cv.text(lx, ly, chr(mk) + ('-' if kd == K_STATION else '')
                + p['name'], c, tk)      # (the choice: the guest's inverse row, 17.12.1)
        ly += 7 * tk
    ly += 3 * tk
    if sel is not None and at is not None:
        P = ppos(sy['pois'][at])
        _, run, n = stop_point(sy, P, sel)
        zs = set()
        for u in range(1, 16):
            zs.add(zone_of(sy, [P[c] + (ppos(sy['pois'][sel])[c] - P[c]) * u // 16 for c in range(3)])[1])
        cv.text(lx, ly, 'RANGE %dK KM' % (run // 10), col['w'], tk)
        cv.text(lx, ly + 7 * tk, 'JUMP %.1f S' % (n / TICKS_S), col['w'], tk)
        cv.text(lx, ly + 14 * tk, 'RISK %d%%' % risk_pct(sy, P, sel), col['b'], tk)
    cv.text(2, sh - 6 * tk, 'ARROWS SELECT  J,ENTER ENGAGE  M BACK', col['a'], tk)
    rows = []
    for r in cv.px:
        rr = bytearray()
        for x in range(sw):
            rr += r[3 * x:3 * x + 3] * kx
        rows.extend([bytes(rr)] * ky)
    out = Canvas(sw * kx, sh * ky)
    out.px = [bytearray(r) for r in rows]
    return out


def risk_pct(sy, P, dest, odds=0):
    """The chance of at least one interception on a jump: the product of
    the misses at each decision point (host arithmetic, for the map) -
    each zone's danger under the fit's `odds` (odds_danger)."""
    j = Jump(sy, P, dest, seed=1)
    q = 1.0
    for t in range(jump_min(j.n), j.n - DROP_LOCK + 1, SEG_TICKS):  # (17.8.5)
        Pt, _ = jump_pos(j.P0, j.Ps, t, j.n)
        q *= 1 - odds_danger(zone_of(sy, Pt)[1], odds) / 256.0
    return int(round(100 * (1 - q)))


# =====================================================================
# Costs
# =====================================================================

def nav_frame_cost(npoi, nmark):
    """M2.FRAME's overlay pass: a z for every POI, then x, y and the
    projection of the ones it marks."""
    o = Ops()
    o.mul = 3 * npoi + nmark * (6 + 2)
    o.div = nmark * 2
    o.mem = 6 * npoi + nmark * 24
    o.alu = 10 * npoi + nmark * 40
    return o.cycles() + 600


def jump_tick_cost():
    """One jump tick: the position, one body's sky (round robin), its place
    in the player's frame, the decision point's share."""
    sy = KESTREL
    P = ppos(sy['pois'][3])
    _, c1 = priced(jump_pos, P, [9000, 2000, 300], 100, 300)
    _, c2 = priced(body_sky, sy['pois'][4], P)
    _, c3 = priced(to_player, look_at([16384, 0, 0]), [16384, 0, 0])
    _, c4 = priced(zone_of, sy, [3000, -9000, 0])
    return c1 + c2 + c3 + (c4 + Ops.MUL * 3) // SEG_TICKS + 400


def costs():
    sy = KESTREL
    hd, gz = poi_index(sy, 'HIGHDOCK'), poi_index(sy, 'GORSE')
    rows = []
    for ad in ('herc', 'cga', 'planar16'):
        g = T.ADAPTERS[ad]
        # A: overlay on, turning, the station at the size curve's ceiling
        #    (350 m), arrived from the north-west so the system's POIs are
        #    behind it: the frame of a slow turn with the most marks, and of
        #    those the one that costs most
        P, W, area, _ = at_poi(sy, hd, from_point=NW_OF_HIGHDOCK)
        dirs = displayed_dirs(sy, area)
        worst = None
        for yaw in range(-24, 25, 2):
            Wt = turned(W, yaw=yaw, pitch=yaw // 8)
            lp = to_view(Wt, look_at_dir(W))
            sc = scene_area(sy, area, Wt, ad)
            if lp[2] > 4000:
                sc["objects"] = [None, station_obj([lp[0] * 700 >> 14, lp[1] * 700 >> 14, lp[2] * 700 >> 14])]
            mk = markers(sy, dirs, Wt, g, select(dirs, Wt, None), area)
            sc["navx"] = {"markers": navx_markers(mk)}
            try:
                fr, st = render(sc, ad)
            except AssertionError:
                continue
            c = frame_cost(fr, st, nmark=mk, navframe=nav_frame_cost(len(dirs), len(mk)), tickx=4800)
            c['marks'] = len(mk)
            if worst is None or (c['marks'], c['total']) > (worst['marks'], worst['total']):
                worst = c
        rows.append((ad, 'A overlay on, %d marks, station 350 m, turning' % worst['marks'], worst))
        # B: the jump: worst frame of HIGHDOCK -> GORSE (12 streaks)
        j = Jump(sy, P, gz, seed=1)
        Wj = look_at(unit14([j.Ps[c] - P[c] for c in range(3)]))
        dust, seed, prevf = scatter(ad, 12), 0xACE1, 0
        worst = None
        for lace in ((False, True) if ad == 'herc' else (False,)):
            worst = None
            dust, seed, prevf, old = scatter(ad, 12), 0xACE1, 0, None
            for t in range(1, j.n + 1):
                Pt, f = jump_pos(j.P0, j.Ps, t, j.n)
                speed = min(63, (f - prevf) >> 3)
                prevf = f
                if t % 2:
                    continue
                dust, old, slines, seed = streaks(dust, g, speed, seed)
                skj = sky(sy, Pt, near=gz)
                dest = [e for e in skj if e['i'] == gz][0]
                item = dict(i=gz, kind=K_PLANET, d=dest['d'], t=dest['t'])
                gl = dict((e['i'], e['d']) for e in skj if not e['here'] and e['i'] != gz)
                mk = markers(sy, gl, Wj, g, None, style=MK_GLARE)
                sc = {"objects": [], "light": R.DEFAULT_LIGHT, "dust": dust, "dust_old": old, "lines": [],
                      "interlace": lace, "navx": {"markers": navx_markers(mk), "streak": True},
                      "backdrop": backdrop_of(sy, item, Wj, sun_dir(sy, Pt)) if dest['disc'] else None}
                fr, st = render(sc, ad)
                c = frame_cost(fr, st, extra_lines=slines, nmark=mk, ndust=12,
                               navframe=nav_frame_cost(len(gl) + 1, len(mk)),
                               tickx=jump_tick_cost() * 2 - FIXED['ticks'])
                c['t'] = t
                if worst is None or c['total'] > worst['total']:
                    worst = c
            rows.append((ad, 'B jump, worst frame (t=%d of %d)%s' % (worst['t'], j.n, ', interlaced' if lace else ''), worst))
        # C: arrival: the planet as the primary, turning (redrawn every frame)
        for lace in ((False, True) if ad == 'herc' else (False,)):
            Pg, Wg, areag, _ = at_poi(sy, gz, came_from=hd)
            sc = scene_area(sy, areag, turned(Wg, yaw=2, pitch=1), ad)
            sc["interlace"] = lace
            fr, st = render(sc, ad)
            rows.append((ad, 'C planet close up, turning%s' % (', interlaced' if lace else ''), frame_cost(fr, st)))
        # D: the station at the dock (150 m), at the approach scale, its
        #    planet behind it
        P, W, area, _ = at_poi(sy, hd, came_from=poi_index(sy, 'ASH'))
        for want in (1.0, BIG_SCALE, 1.5):
            sc = scene_area(sy, area, turned(W, yaw=-3, pitch=2), ad,
                            local=station_obj([300, -200, 300 * 16]))
            sc["objects"][1]["range"] = 300
            fr, st, f = try_big(sc, ad, want)
            rows.append((ad, 'D station at the dock x%.2f%s, planet behind'
                         % (f, '' if f == want else ' (x%.2f does not fit 16 bits)' % want), frame_cost(fr, st)))
    return rows


def print_costs():
    keys = ['ticks', 'w1frame', 'transform', 'dust', 'erase', 'raster', 'lines', 'present', 'hud', 'other']
    print('%-9s %-44s %s  total budget   %%' % ('adapter', 'scene', ' '.join('%6s' % k[:6] for k in keys)))
    for ad, name, c in costs():
        print('%-9s %-44s %s %6.0f %6.0f %3d' % (
            ad, name, ' '.join('%6.1f' % (c[k] / 1000.0) for k in keys), c['total'] / 1000.0,
            c['budget'] / 1000.0, 100 * c['total'] // c['budget']))
    print('thousands of 4.77 MHz cycles a frame. PREDICTED: measured unit costs '
          '(REGULUS-SPEC 6.4, 6.5, 8.3) times what rrrender drew.')
    print('unit prices: jump tick %d cycles; body_sky %d; nudge of one area (KESTREL, HIGHDOCK) %d; '
          'overlay pass, 11 POIs and 6 marks, %d (8 marks: %d)'
          % (jump_tick_cost(), priced(body_sky, KESTREL['pois'][4], (0, 0, 0))[1],
             priced(make_area, KESTREL, ppos(KESTREL['pois'][3]))[1], nav_frame_cost(11, 6), nav_frame_cost(11, 8)))


# =====================================================================
# Reports and the self-check
# =====================================================================

def sample_points(sy, n=600, seed=7):
    """Drop-out points: random moments of random jumps between POIs."""
    import random
    rnd = random.Random(seed)
    out = []
    np_ = len(sy['pois'])
    while len(out) < n:
        a, b = rnd.randrange(np_), rnd.randrange(np_)
        if a == b:
            continue
        P0 = ppos(sy['pois'][a])
        Ps, run, nt = stop_point(sy, P0, b)
        if run < 50:
            continue
        P, _ = jump_pos(P0, Ps, rnd.randrange(1, nt), nt)
        out.append((P, b))
    return out


def nudge_report(sy, quiet=False):
    stats = dict(areas=0, kept={}, moved=[], dropped=0, fails=0, cyc=[])
    places = [(at_poi(sy, i, came_from=0 if i else 2)[0], i if sy['pois'][i]['kind'] in BODIES else None)
              for i in range(len(sy['pois']))]
    places += [(P, None) for P, _ in sample_points(sy)]
    for P, pin in places:
        area, cyc = priced(make_area, sy, P, pin, pin)
        stats['areas'] += 1
        stats['cyc'].append(cyc)
        stats['kept'][len(area['items'])] = stats['kept'].get(len(area['items']), 0) + 1
        stats['dropped'] += len(area['dropped'])
        stats['fails'] += len(area_proof(area))
        for k in area['items']:
            stats['moved'].append(angle_deg(k['d'], k['d_true']))
            stats.setdefault('bykind', {}).setdefault(k['kind'], []).append(stats['moved'][-1])
            if pin is not None and k['i'] == pin:
                assert k['d'] == k['d_true'], 'the pinned body moved'
    mv = sorted(stats['moved'])
    stats['moved_n'] = sum(1 for m in mv if m > 0.5)
    stats['moved_mean'] = sum(mv) / len(mv)
    stats['moved_p95'] = mv[int(len(mv) * 0.95)]
    stats['moved_max'] = mv[-1]
    stats['cyc_mean'] = sum(stats['cyc']) / len(stats['cyc'])
    stats['cyc_max'] = max(stats['cyc'])
    if not quiet:
        print('nudge: %d areas (11 arrivals, 600 drop-outs); items kept: %s'
              % (stats['areas'], ', '.join('%d item%s in %d' % (k, '' if k == 1 else 's', v) for k, v in sorted(stats['kept'].items()))))
        print('  bodies moved by more than half a degree: %d of %d; mean %.1f, 95th %.1f, max %.1f degrees'
              % (stats['moved_n'], len(mv), stats['moved_mean'], stats['moved_p95'], stats['moved_max']))
        for kd, v in sorted(stats['bykind'].items()):
            m = [x for x in v if x > 0.5]
            print('    %-7s kept %4d times, moved %4d times%s' % (
                KIND_NAMES[kd], len(v), len(m),
                ' (mean %.1f, max %.1f degrees)' % (sum(m) / len(m), max(m)) if m else ''))
        print('  bodies dropped to glare by the rule: %d; proof failures: %d'
              % (stats['dropped'], stats['fails']))
        print('  cost of building an area: mean %d, worst %d cycles (once, at the drop-out)'
              % (stats['cyc_mean'], stats['cyc_max']))
    return stats


def sky_report(sy, at):
    P, W, area, local = at_poi(sy, at, came_from=0 if at else 2)
    print('from %s, at (%d, %d, %d) su:' % (sy['pois'][at]['name'], P[0], P[1], P[2]))
    kept = {k['i']: k for k in area['items']}
    for e in sky(sy, P, near=at):
        p = sy['pois'][e['i']]
        if e['here']:
            print('  %-9s %-7s HERE (the local object)' % (p['name'], KIND_NAMES[p['kind']]))
            continue
        f = [c / 16384.0 for c in e['d']]
        fl = [(ppos(p)[c] - P[c]) for c in range(3)]
        err = angle_deg(e['d'], fl)
        k = kept.get(e['i'])
        print('  %-9s %-7s %6d su  dir (%+.3f %+.3f %+.3f) err %.2f deg  t=%4d %s%s'
              % (p['name'], KIND_NAMES[p['kind']], e['L'], f[0], f[1], f[2], err, e['t'],
                 'DISC ' if e['disc'] else 'glare' if p['kind'] in BODIES else 'prop ',
                 ' kept, moved %.1f deg' % angle_deg(k['d'], k['d_true']) if k else ''))


def roll_report(sy, seeds=4000, quiet=False):
    """Interception odds per pair of POIs over many seeds, against the
    product of the zones' own odds."""
    pairs = [('HIGHDOCK', 'MERIDIAN'), ('HIGHDOCK', 'GORSE'), ('HIGHDOCK', 'LANEGATE'),
             ('REFINERY', 'SHOALS'), ('CINDER', 'LANEGATE'), ('ASH', 'BEACON')]
    out = []
    for a, b in pairs:
        ia, ib = poi_index(sy, a), poi_index(sy, b)
        P = ppos(sy['pois'][ia])
        hits = 0
        ships = [0, 0, 0]
        for sd in range(seeds):
            j = Jump(sy, P, ib, seed=sd * 7 + 1)
            while not j.tick():
                pass
            if j.event[0] == 'intercept':
                hits += 1
                ships[j.event[2][2]] += 1
        want = risk_pct(sy, P, ib)
        out.append((a, b, j.n, 100.0 * hits / seeds, want, ships))
        if not quiet:
            print('  %-9s -> %-9s %4.1f s  intercepted %5.1f%% (the zones say %2d%%)  fighter %d gunship %d raider %d'
                  % (a, b, j.n / TICKS_S, 100.0 * hits / seeds, want, ships[0], ships[1], ships[2]))
    return out


def jump_report(sy, a, b, seed):
    ia, ib = poi_index(sy, a), poi_index(sy, b)
    P = ppos(sy['pois'][ia])
    j = Jump(sy, P, ib, seed)
    print('jump %s -> %s: %d su, %d ticks (%.1f s), seed %d' % (a, b, j.run, j.n, j.n / TICKS_S, seed))
    while not j.tick():
        if j.t % 32 == 0:
            e = [x for x in sky(sy, j.P, near=ib) if x['i'] == ib][0]
            print('  t=%3d  %5.1f%%  pos (%6d %6d %5d)  range %6d su  t=%4d %s'
                  % (j.t, 100.0 * j.f / 65536, j.P[0], j.P[1], j.P[2], e['L'], e['t'],
                     'disc' if e['disc'] else 'glare'))
    for r in j.rolls:
        print('  decision at t=%d: zone %s danger %d/256, drew %d' % (
            r[0], sy['zones'][r[1]]['name'] if r[1] != 0xFF else '(system)', r[2], r[3]))
    print('  ->', j.event[0], '' if j.event[0] == 'arrive' else
          '%s at %s hu' % (S.SHIP_NAMES[j.event[2][2]], intercept_spawn(j.event[3])))


# =====================================================================
# THE CONTRACT (docs/REGULUS-SPEC.md 17, Wave N0). REGULUS-SPEC cites this
# file for everything below the way it cites rrsim.py for the tick: the
# record's bytes (system_bytes), the sky (body_sky, disp_tan), the nudge
# (make_area), the selection (select), the marker list (markers), the jump
# (stop_point, jump_pos), the zones and the rolls (zone_of, Jump.tick,
# intercept_spawn) are NORMATIVE - the guest's NAV equals them step for
# step. What is here and not yet a function is data the contract pins: the
# classes of a kind, the tunables and who decided them, the NAV block's
# layout, the interaction and situation tables, the data pack.
# =====================================================================

# --- a kind's CLASS: two kinds of prop, never a special case (the owner,
# 2026-12-06: "station-like and planet-like"). A later kind is a row.
CL_BODY, CL_LOCAL = 0, 1
KIND_CLASS = {
    K_SUN: CL_BODY, K_PLANET: CL_BODY, K_NEBULA: CL_BODY,   # on the sphere: a
    #   direction and an angular size; drawn as a backdrop when a disc
    K_STATION: CL_LOCAL, K_GATE: CL_LOCAL, K_BELT: CL_LOCAL,    # a LOCAL OBJECT
    K_BEACON: CL_LOCAL, K_WRECK: CL_LOCAL, K_COMET: CL_LOCAL,   # in hu when you
    #   are there, a square from anywhere else. (Later: a trading ship is
    #   CL_LOCAL, a small asteroid CL_BODY.)
}
assert set(KIND_CLASS) == set(range(1, len(KIND_NAMES))) and \
    all((k in BODIES) == (c == CL_BODY) for k, c in KIND_CLASS.items())


def sky_local(p):
    """A LOCAL POI with a FORM (17.1.2): on the sky as a planet is, from
    anywhere but where it is."""
    return KIND_CLASS[p['kind']] == CL_LOCAL and form_kind(p) != 0

# a local object is DRAWN only inside this range (the model's far level: the
# fight's contact range). Beyond it - a fight that drifted away from the
# station - it is a square with the overlay on and nothing with it off.
LOCAL_DRAW_HU = 24000       # 12 km
DOCK_HU, DOCK_SPEED = 600, 1024     # the offer: inside 300 m and under this speed
LAUNCH_HU = 2000            # leaving a dock: 1 km off, facing away, half speed
ESCAPE_HU = 5000            # the drive works with the enemy beyond 2.5 km...
assert ESCAPE_HU == S.ESCAPE_HU   # (RR_SIMVER 58) FLT holds a fleeing enemy by it
ESCAPE_SPOOL = 109          # ...after a 3 s spool that any hit restarts
CHARGE_T = 109              # ticks the drive recharges after a drop-out
JAM_T = 109                 # ticks after a hit on you the drive is jammed
DROP_LOCK = 32              # a jump's last ticks: no interception decision
TAB_ORDER = 'record'        # Tab steps POIs in the record's order

# Every tunable, with who decided it. A different answer is this constant.
TUNABLES = [
    # name, value, unit, the decision (the plan's question)
    ('JT_MIN', JT_MIN, 'ticks', 'Q1: a hop is 4 s (owner: yes)'),
    ('JT_MAX', JT_MAX, 'ticks', 'Q1: across the system is 10 s (owner: yes)'),
    ('JT_SH', JT_SH, 'shift', 'Q1: + a tick every 128 su'),
    ('JT_SPOOL', JT_SPOOL, 'ticks', 'Q2/Q6: the spool, the ship turning itself'),
    ('JT_DROP', JT_DROP, 'ticks', 'the drop-out; the area is built in it'),
    ('SEG_TICKS', SEG_TICKS, 'ticks', 'Q1: an interception decision every 1.76 s'),
    ('SEG_GRACE', SEG_GRACE, 'decisions', 'skipped after a drop-out'),
    ('DROP_LOCK', DROP_LOCK, 'ticks', 'never pulled out on arrival'),
    ('DROP_MIN8', DROP_MIN8, 'eighths', 'no drop-out before 3/8 of a jump (owner, 2026-12-16)'),
    ('MAX_MARK', MAX_MARK, 'squares', 'Q4: six at a time (owner: fine, if all are reachable)'),
    ('MARK_HALF', MARK_HALF, 'rows', 'Q4: a square is 9 pixels high'),
    ('SEL_HALF', SEL_HALF, 'rows', 'Q4: the selection 13'),
    ('MARK_DISC_MAX', MARK_DISC_MAX, 'rows', 'a square round a disc at most (its box is redrawn whole)'),
    ('COS_PICK', COS_PICK, 's2.14', 'Q6: aiming inside 10 degrees selects'),
    ('COS_KEEP', COS_KEEP, 's2.14', 'Q6: kept inside 14 degrees'),
    ('COS_STEAL', COS_STEAL, 's2.14', 'Q6: another POI inside 5 degrees takes it'),
    ('ENEMY_HU', ENEMY_HU, 'hu', 'an interceptor appears 10 km out'),
    ('ARRIVE_HU', ARRIVE_HU, 'hu', 'a local object is 3 km ahead on arrival'),
    ('ESCAPE_HU', ESCAPE_HU, 'hu', 'Q7: escape beyond 2.5 km (owner: yes; keep it tunable)'),
    ('ESCAPE_SPOOL', ESCAPE_SPOOL, 'ticks', 'Q7: a 3 s spool, restarted by a hit'),
    ('CHARGE_T', CHARGE_T, 'ticks', 'DRIVE CHARGING after a drop-out'),
    ('JAM_T', JAM_T, 'ticks', 'DRIVE JAMMED after a hit'),
    ('T_GLARE', T_GLARE, 'tan 4.12', 'Q8: under this a planet is a glare'),
    ('T_SUN_MIN', T_SUN_MIN, 'tan 4.12', 'Q8: a sun is never smaller'),
    ('T_SUN_AREA', T_SUN_AREA, 'tan 4.12', 'Q8: a sun with something near'),
    ('T_PLANET_AREA', T_PLANET_AREA, 'tan 4.12', 'Q8: a planet with something near'),
    ('T_SUN_NEAR', T_SUN_NEAR, 'tan 4.12', 'Q8: the destination sun'),
    ('T_PLANET_NEAR', T_PLANET_NEAR, 'tan 4.12', 'Q8: the destination planet, 14 degrees'),
    ('T_NEB', T_NEB, 'tan 4.12', 'a nebula for the rule'),
    ('JRAMP', JRAMP, 'ticks', '17.8.7: the destination grows from the area\'s size (1.76 s)'),
    ('L_HERE', L_HERE, 'su', 'nearer than this a body is HERE'),
    ('NUDGE_MARGIN', NUDGE_MARGIN, '1/1024 turn', 'the nudge stops this far past the rule'),
    ('NUDGE_PASSES', NUDGE_PASSES, 'pushes', 'then the body is a glare'),
    ('AREA_ITEMS', AREA_ITEMS, 'bodies', 'an area keeps four at most'),
    ('LOCAL_DRAW_HU', LOCAL_DRAW_HU, 'hu', 'a local object is drawn inside 12 km'),
    ('DOCK_HU', DOCK_HU, 'hu', 'DOCK is offered inside 300 m'),
    ('DOCK_SPEED', DOCK_SPEED, 'speed', '...and slow'),
    ('LAUNCH_HU', LAUNCH_HU, 'hu', 'launching puts you 1 km off'),
    ('ZSH', ZSH, 'shift', 'Q8: z is s8 x 32 su (a flat system)'),
]

# --- THE NAV BLOCK (REGULUS-SPEC 17.7): NAV's simulation state, at RRST_NAV
# of STATE, inside the 512 bytes a recording's start state holds, and in the
# checkpoint CRC after the simulation block. (name, struct fmt, count)
NM_AREA, NM_SPOOL, NM_JUMP, NM_DROP, NM_LANE = range(5)   # (NM_LANE: G6, 18.20)
NVF_OVERLAY, NVF_CONTACT, NVF_OFFER, NVF_LONG = 1, 2, 4, 8
NVF_START, NVF_TAB = 16, 32      # (Wave N4) the flight's first tick; Tab's latch
NVF_FUEL, NVF_STRAND = 64, 128   # (F1, RR_SIMVER 35) the tanks COUNT (a run's flight:
#                                  17.8.1); the run is STRANDED (18.20.1: SHL ends it)
NAV_BLOCK = [
    ('mode', 'B', 1),       # NM_*
    ('flags', 'B', 1),      # NVF_*: the overlay; an enemy in contact; an
    #                         interaction on offer; the spool is the long one
    ('keys', 'B', 1),       # last tick's RRIN_NAV/JUMP/ACT (the word's high byte)
    ('sel', 'B', 1),        # the selection, a POI; FFh none
    ('here', 'B', 1),       # the POI we are at; FFh open space
    ('dest', 'B', 1),       # the jump's destination
    ('sweep', 'B', 1),      # the selection's round robin: the next POI to refresh
    ('grace', 'B', 1),      # decision points still to skip
    ('timer', 'H', 1),      # the spool's or the drop-out's ticks left
    ('charge', 'B', 1),     # ticks until the drive may be engaged
    ('jam', 'B', 1),        # ticks since a hit, counting down
    ('P', 'h', 3),          # where we are, su
    ('P0', 'h', 3),         # the jump: from
    ('Ps', 'h', 3),         # ...its stop point
    ('jt', 'H', 1),         # ...ticks into it
    ('jn', 'H', 1),         # ...of this many
    ('nitem', 'B', 1),      # THE AREA INSTANCE: items kept, 0..AREA_ITEMS
    ('tbest', 'B', 1),      # Wave N4: the POI nearest the nose when Tab
    #                         latched the selection (NVF_TAB); FFh none
    ('item', '10s', 4),     # db poi, db kind, dw tangent, 3 x dw direction (nudged)
    ('spawn', '11s', 1),    # a pending spawn: db 1, ship, profile, faction, 3 x dw hu,
    #                         db pilot (RR_SIMVER 24: rrsim SPAWN_FMT)
    ('zs', 'h', 16),        # each POI's cosine off the nose, as last refreshed
    ('lane', 'B', 1),       # G5/G6 (REGULUS-SPEC 18.19, 18.25): the node of the
    #                         gate flown through (EVT_LANE), FFh none - the lane's
    #                         destination until the arrival
    ('llen', 'B', 1),       # G6: its map length - with lane, a REQUEST in AREA
    #                         (the tick starts the lane); 0 none
    # THE TANKS (F1, RR_SIMVER 35, REGULUS-SPEC 17.8.1): what NAV's tick
    # spends, so simulation state - in the CRC and every start state; the
    # ship record's RRSH_JFUEL / RRSH_SFUEL at rest (taken at a flight's set-
    # up, given back at a save and a dock; EVT_FUEL after a station's REFUEL)
    ('jfuel', 'B', 1),      # JUMP fuel, units (rrship.FUEL['lane'] a lane)
    ('sfuel', 'B', 1),      # SUBSPACE fuel, units
    ('jcap', 'B', 1),       # the jump tank (rrship.jtank_of: the class, the CROWNS level)
    ('scap', 'B', 1),       # the subspace tank (rrship.stank_of)
    ('scost', 'B', 1),      # the jump under way: its subspace cost (sub_cost)
    ('s0', 'B', 1),         # ...and the tank at its J (spent along the ease)
    ('hnode', 'B', 1),      # the run's HOME node (its first station always
    #                         stocks: the STRANDED test, 18.20.1); FFh none
    ('odds', 'B', 1),       # (RR_SIMVER 50, 12.7.12) the fit's interception
    #                         odds, sixteenths (odds_byte: WARHORN, HUSH); 0 x1
    # OUT OF SUBSPACE FUEL (F2, RR_SIMVER 51, REGULUS-SPEC 17.8.2)
    ('fstate', 'B', 1),     # the fuel event under way: FE_*
    ('ftime', 'H', 1),      # the tanker's ticks to come (FE_TANKER)
    # (RR_SIMVER 66, REGULUS-SPEC 27.3.1) THE LANE's JUMP FUEL, set with lane
    # and llen by the request (EVT_LANE's node byte, bits 5-6): a DRAW of the
    # galaxy's (rrgal.lane_costs), no longer a function of llen
    ('lcost', 'B', 1),
]


def nav_off(name):
    """A NAV block field's offset."""
    return next(o for n, o, _ in nav_block_layout()[0] if n == name)


def nav_block_layout():
    """-> [(name, offset, size)], total. The block is at most RRNV_MAX (128)."""
    import struct
    out, at = [], 0
    for name, fmt, cnt in NAV_BLOCK:
        sz = struct.calcsize('<' + fmt) * cnt
        out.append((name, at, sz))
        at += sz
    return out, at


RRNV_MAX = 256          # (128 until RR_SIMVER 25, REGULUS-WEAPONS-PLAN 9.4)
assert nav_block_layout()[1] <= RRNV_MAX, nav_block_layout()[1]

# --- THE INTERACTION TABLE (REGULUS-SPEC 17.10), indexed by a POI's action
IC_NEVER, IC_AT_BODY, IC_NEAR_OBJ, IC_ALWAYS = range(4)
IH_NONE, IH_DOCK = 0, 1     # handlers: Phase 2 has the one stub (mode DOCK)
INTERACTIONS = [
    # cond, range (hu / 16), speed (/ 16), prompt, screen, handler
    (IC_NEVER, 0, 0, '', 0, IH_NONE),
    (IC_NEAR_OBJ, DOCK_HU // 16, DOCK_SPEED // 16, 'DOCK', 1, IH_DOCK),
    (IC_AT_BODY, 0, 0, 'LAND', 1, IH_DOCK),
    (IC_NEAR_OBJ, DOCK_HU // 16, DOCK_SPEED // 16, 'ENTER GATE', 1, IH_DOCK),
    (IC_ALWAYS, 0, 0, 'SCAN', 0, IH_NONE),
    # (RR_ABI 96, 12.10.10) a WRECK's or a BELT's offer is the SALVAGE KEY's,
    # SCR's (rrship.work_take): Enter takes nothing there, no screen opens
    (IC_NEAR_OBJ, DOCK_HU // 16, DOCK_SPEED // 16, 'SALVAGE', 0, IH_NONE),
]
assert len(INTERACTIONS) == len(IA_PROMPT)

# --- THE PANEL: situation -> form (REGULUS-SPEC 17.12; the owner,
# 2026-12-06: "we'll have to pick which goes where per situation"). A table,
# never a test in code.
PF_CONSOLE, PF_VIEW = 1, 2
PS_PAUSE, PS_AUTOCLOSE, PS_CHOICE = 1, 2, 4
SITUATIONS = [
    # RRPS_*, form, flags, seconds before it closes itself (0 never)
    ('POI', PF_CONSOLE, 0, 0),              # the overlay on, the crosshair over a POI
    ('SCAN_FIGHT', PF_CONSOLE, PS_AUTOCLOSE, 8),    # a scan in combat
    ('SCAN_DEEP', PF_VIEW, PS_PAUSE, 0),    # a deep scan out of combat
    ('HAIL_STN', PF_VIEW, PS_PAUSE, 0),     # hailing a station
    ('HAIL_TAKEN', PF_VIEW, PS_PAUSE | PS_CHOICE, 0),   # a hail accepted
]


def tab_next(sy, cur):
    """Tab: the next POI in the record's order, wrapping; from none, the first."""
    n = len(sy['pois'])
    return 0 if cur is None else (cur + 1) % n


# --- THE DATA PACK, SYSTEMS.RRD (REGULUS-SPEC 17.13)
PACK_MAGIC, PACK_VER, PACK_REC = b'RRSY', 1, 512
PACK_MAX = 7                # systems a pack read whole may hold (Phase 2)


def pack_systems(systems):
    """[system dict] -> SYSTEMS.RRD: a 16-byte head, a 16-byte directory entry
    a system (its 8-character name, dw seed, db POIs, 5 x 0), then PACK_REC
    bytes a record, zero-padded."""
    import struct
    assert 1 <= len(systems) <= PACK_MAX
    out = bytearray(struct.pack('<4sBBHH6x', PACK_MAGIC, PACK_VER, len(systems), PACK_REC,
                                16 + 16 * len(systems)))
    for sy in systems:
        out += struct.pack('<8sHB5x', sy['name'].encode().ljust(8, b'\0'), sy['seed'],
                           len(sy['pois']))
    for sy in systems:
        b = system_bytes(sy)
        assert len(b) <= PACK_REC, (sy['name'], len(b))
        out += b.ljust(PACK_REC, b'\0')
    return bytes(out)


def unpack_systems(data):
    import struct
    magic, ver, n, rec, at = struct.unpack_from('<4sBBHH', data, 0)
    if magic != PACK_MAGIC or ver != PACK_VER or rec != PACK_REC:
        raise ValueError('not a SYSTEMS.RRD of this version')
    out = []
    for i in range(n):
        name, seed, npoi = struct.unpack_from('<8sHB', data, 16 + 16 * i)
        out.append((name.rstrip(b'\0').decode(), seed, npoi, data[at + i * rec:at + (i + 1) * rec]))
    return out


def emit(outdir):
    """build/rrgen/rrnav.inc: the tunables and the NAV block's offsets, for
    the assembler (never committed; `make regulus` will run this from N4)."""
    import os
    os.makedirs(outdir, exist_ok=True)
    lines = ['; rrnav.inc - GENERATED by tools/rrnav.py emit. REGULUS-SPEC 17.']
    assert JRAMP << JRAMP_SH == 256 and JRAMP <= SEG_TICKS, \
        "nv_jramp: jt << 2 indexes the ease; no interception inside the blend (17.8.7)"
    for name, val, unit, why in TUNABLES:
        lines.append('NV_%-16s equ %-8d ; %s: %s' % (name, val, unit, why))
    lay, total = nav_block_layout()
    for name, at, sz in lay:
        lines.append('NVB_%-15s equ %-8d ; %d bytes' % (name.upper(), at, sz))
    lines.append('NVB_SIZE            equ %d' % total)
    lines.append('NV_UWARHORN         equ %d        ; (12.7.12) the odds\' utilities: '
                 'x5/4, x3/4 (odds_byte)' % _SH.U_WARHORN)
    lines.append('NV_UHUSH            equ %d' % _SH.U_HUSH)
    slips = [k for k, c in enumerate(_SH.CLASSES) if c['slip']]
    assert len(slips) == 1, "nv_tanks compares the ONE class that slips (17.8.3)"
    lines.append('NV_CSLIP            equ %d        ; (17.8.3) the class whose drive slips '
                 'an interdiction (%s)' % (slips[0], _SH.CLASS_NAMES[slips[0]]))
    lines.append('NV_OSLIP            equ %d       ; ...the odds byte\'s bit (ODDS_SLIP)' % ODDS_SLIP)
    assert ODDS_FRAC == 0x3F and ODDS_TRACK == 0x80, "nv_zodds masks 3Fh, tests 80h"
    assert [_SH.UTILITIES[u]['terms']['odds'] for u in (_SH.U_WARHORN, _SH.U_HUSH)] == [(5, 4), (3, 4)], \
        "nv_tanks multiplies by 5 and 3 and shifts by 2"
    assert all(pilot_for(f, k) == _F.pilot_for(f, k) for f in range(_F.F_N) for k in range(256))
    assert _F.PICK_BIT == 5, "NAV's nv_icpt tests bit 5 (20h)"
    lines.append('NV_NFAC             equ %d        ; pilot_for: the factions (rrfac)' % _F.F_N)
    lines.append('%macro NV_PILOTS 0')
    lines.append('nv_pilots: db ' + ', '.join(str(p) for p in PILOT_TABLE)
                 + '  ; pilot_for: by faction, then the seed\'s PICK_BIT')
    lines.append('%endmacro')
    names = [_F.PILOTS[i]['name'] for i in range(1, _F.P_N + 1)]
    lines.append('NV_NPNAME           equ %d        ; the pilots (rrfac), ids 1..' % len(names))
    lines.append('%macro NV_PNAMES 0')
    lines.append('nv_pnames: db ' + ', '.join("'%s', 0" % n for n in names))
    lines.append('%endmacro')
    rowset = set(PARLEY.values())       # NAV's nv_icpt: a RANGE of factions,
    assert len(rowset) == 1 and sorted(PARLEY) == list(range(min(PARLEY), max(PARLEY) + 1)), \
        'PARLEY: NAV\'s nv_icpt tests one run of factions sharing their rows'
    prows, = rowset
    lines.append('NV_PARFAC0          equ %d        ; PARLEY: the factions, first..' % min(PARLEY))
    lines.append('NV_PARFAC1          equ %d        ; ...last' % max(PARLEY))
    lines.append('NV_PARROWS          equ %d        ; ...their rows, a bit a ship row'
                 % sum(1 << r for r in prows))
    assert 0 < PARLEY_ODDS <= 255
    lines.append('NV_PARODDS          equ %d        ; ...when the seed\'s low byte is under this'
                 % PARLEY_ODDS)
    # THE LADDERS (RR_SIMVER 42, 19.9.4): nv_icpt's table and its bands
    lines.append('NV_LADNFAC          equ %d        ; LADDER: factions 1..this' % LADDER_NFAC)
    lines.append('NV_LADB1            equ %d        ; ...band 1 from this tier' % LADDER_BANDS[0])
    lines.append('NV_LADB2            equ %d        ; ...band 2 from this tier' % LADDER_BANDS[1])
    lines.append('%define NV_LADDER db ' + ', '.join(str(v) for v in ladder_bytes()))
    # CIVIL SHIPS (RR_SIMVER 49, 22.15.5): si_civil's table and its place
    lines.append('%define NV_CIVIL db ' + ', '.join(str(v) for v in civil_bytes()))
    lines.append('NV_CIVNFAC          equ %d        ; CIVIL_SHIPS: factions 1..this' % (_F.F_N - 1))
    lines.append('NV_CIVFIGHTS        equ %d        ; ...a hull\'s FIGHTS BACK bit' % CIV_FIGHTS)
    lines.append('NV_CIV_X            equ %d        ; ...hu abeam' % CIV_X)
    lines.append('NV_CIV_Z            equ %d        ; ...hu ahead' % CIV_Z)
    for t, v in enumerate(DEMAND):
        lines.append('NV_DEMAND%d          equ %d        ; DEMAND: tier %d\'s' % (t, v, t))
    lines.append('NV_DSALT            equ %d        ; (20.8.1) the demand roll key\'s salt' % DEMAND_SALT)
    for i, k in enumerate(KIND_NAMES[1:], 1):
        lines.append('NVK_%-15s equ %d' % (k.replace(' ', '_'), i))
    lines.append('nv_kclass_bytes     equ %d' % len(KIND_CLASS))
    lines += emit_tick()
    # THE MESSAGE SLOT (REGULUS-SPEC 17.12, 19.13): where NAV's and SCR's
    # notes go is the cockpit's own message line, from the one source STN's
    # foot strip uses (rrship.msg_slot: rrpanel's TS_MSG, every ship and
    # adapter agreeing) - it was a constant of its own in rrnavp.inc, a row
    # below the cockpit's on 320x200, so the cockpit's line showed under it
    import rrpanel as P
    import rrship
    for form, ad in (('LO', 'cga'), ('HERC', 'herc')):
        mx, my = rrship.msg_slot(form.lower())
        vx, vy = P.ADAPTERS[ad]['view'][:2]
        assert (mx + vx) % 8 == 0, ('the message slot is on an 8-pixel byte', form, mx + vx)
        lines.append('NV_MSGX_%-11s equ %d  ; the message slot: x / 8 (rrship.msg_slot)'
                     % (form, (mx + vx) // 8))
        lines.append('NV_MSGY_%-11s equ %d  ; ...its row' % (form, my + vy))
        # THE COMPACT SCAN's box (17.12): the right block, rrpanel's own
        # bevel (form_bytes) - one source, so a panel that moves takes the
        # form with it (it was a constant here, at the blocks' old places)
        bx, by, bw, bh = P.form_bytes(form.lower())
        for k, v in zip('XYWH', (bx, by, bw, bh)):
            lines.append('NV_CR%s_%-12s equ %d  ; the compact scan: x / 8, y, bytes, rows '
                         '(rrpanel.form_bytes)' % (k, form, v))
    path = os.path.join(outdir, 'rrnav.inc')
    with open(path, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    return path


def reach_report(sy, quiet=False):
    """THE OWNER'S CONDITION on six squares (2026-12-06): "as long as moving
    the view around lets the player reach all of them". The six are the
    selection and the POIs NEAREST THE CROSSHAIR (markers(): by cosine off
    the nose), so with the nose on any POI that POI is first in the list.
    Proved here, at every arrival and on every adapter: for every POI, with
    the nose turned onto it, (a) it has a square, and (b) the selection rule
    takes it from nothing and from any other selection - or, where another
    POI lies in the same direction to within the aim (a station against its
    own planet, seen from across the system), that twin does and Tab steps
    between them. -> stats"""
    st = dict(views=0, squares=0, direct=0, twins=0, most_in_view=0)
    for at in range(len(sy['pois'])):
        P, W, area, _ = at_poi(sy, at, came_from=0 if at else 2)
        dirs = displayed_dirs(sy, area)
        for g in T.ADAPTERS.values():
            for step in range(0, 101, 4):       # how many are in view at once
                Wt = turned(W, yaw=step)
                st['most_in_view'] = max(st['most_in_view'], sum(
                    1 for d in dirs.values()
                    if R.project_centre(to_view(Wt, d), g) is not None
                    and abs((R.project_centre(to_view(Wt, d), g)[0] + 8) >> 4) < g['w'] // 2
                    and abs((R.project_centre(to_view(Wt, d), g)[1] + 8) >> 4) < g['h'] // 2))
            for i, d in dirs.items():
                Wi = look_at(d)
                st['views'] += 1
                mk = markers(sy, dirs, Wi, g, None, area)
                assert len(mk) <= MAX_MARK
                assert any(m[4] == i and m[3] == MK_SQUARE for m in mk), \
                    (sy['pois'][at]['name'], sy['pois'][i]['name'], mk)
                st['squares'] += 1
                for cur in [None] + [j for j in dirs if j != i]:
                    got = select(dirs, Wi, cur)
                    if got == i:
                        st['direct'] += 1
                        continue
                    # a twin: in the same direction to within the steal cone
                    assert got is not None and dot14(dirs[got], d) >= COS_STEAL, \
                        (sy['pois'][at]['name'], sy['pois'][i]['name'], cur, got)
                    c, seen = got, set()
                    while c != i:               # ...and Tab gets there
                        assert c not in seen
                        seen.add(c)
                        c = tab_next(sy, c)
                    st['twins'] += 1
    if not quiet:
        print('reach: %(views)d (arrival, POI, adapter) views: a square every time; the selection '
              'took it directly %(direct)d times, by a twin and Tab %(twins)d; at most '
              '%(most_in_view)d POIs in view at once (the cap is %%d)' % st % MAX_MARK)
    return st


# =====================================================================
# THE TICK (Wave N4): nav_tick, ONE function - the ORDER of 17.3-17.8's
# steps inside a tick is this function's, and REGULUS-SPEC 17.7 cites it.
# State in (the simulation's block, the NAV block, the system record), the
# input word in; state out, the word FLT flies by and the events out. The
# guest's NAV (apps/regulus/rrnav.asm) equals it tick for tick.
# =====================================================================

NV_KEYS = 0x74          # the word's high byte bits NAV tracks: Tab, N, J, Enter
K_TAB, K_NAV, K_JUMP, K_ACT = 0x04, 0x10, 0x20, 0x40
HERE_Z = -32768         # zs of a POI that has no direction (it is HERE)
IN_TURN = 0x000F        # the pitch and yaw bits the autopilot substitutes
IN_KEEP = 0x7400        # a jump's or a drop-out's word: only NAV's own bits
# the refusals (17.6), each a tone and a 20-cell note: RF_* -> its text
RF_NODEST, RF_JAMMED, RF_CHARGING, RF_THERE, RF_OFFLINE = range(1, 6)
RF_TEXT = ['', 'NO DESTINATION', 'DRIVE JAMMED', 'DRIVE CHARGING', 'ALREADY THERE',
           'NAV OFFLINE', 'FUEL SKIMMED', 'NO REPLY', '', '',
           'NOT IN CONTACT', 'CARGO TAKEN', 'HOLD FULL', 'HULL BREACH',
           '']
# RETIRED (the owner, 2026-12-12; REGULUS-SPEC 17.6.1): 8 NO GALAXY CHART (G
# out of a run), 9 NO HOLD (I or R out of a run), 14 HELP IN A RUN ONLY (H
# out of a run) and 6's old NO CREDITS YET (the panel's unbuilt choice) are
# SILENCE now - no note, no tone, the key does nothing: Skirmish-only or
# bug-only situations, where the message confused more than it told. 8, 9
# and 14 are FREE slots (''); 6 is FUEL SKIMMED
RF_SKIM = 6                     # a gas giant's skim pass (27.12): SCR's
#                                 nv_kskim - a tone of its own (RRCUE_SKIM)
RF_FREE = (8, 9, 14)            # reserved: no text, nothing raises them
RF_TAKEN, RF_HOLDFULL = 11, 12  # a pod's pick-up (H6, REGULUS-SPEC 19.10): SCR's
RF_BREACH = 13                  # a hold section lost (H-S21, 19.5): SCR's
RF_NOREPLY = 7                  # the panel's (N6): C with no hail
RF_CONTACT = 10                 # I's and H's (REGULUS-SPEC 19.12, H4): in
#                                 contact (the inventory pauses: not in a fight)
RF_NOJFUEL, RF_NOSFUEL, RF_SDRY = 15, 16, 17   # F1 (17.8.1, 18.20.1): a lane with
#                                 the jump tank short of its cost; a jump past the
#                                 subspace tank (not to a station); the tank ran dry
RF_TEXT += ['NO JUMP FUEL', 'SUB FUEL TOO LOW', 'SUB FUEL EMPTY']
#                                 (F2, 17.8.2: RF_NOSFUEL is no refusal now - a
#                                 jump past the tank starts, and this says so)
RF_SALVAGED = 18                # a debris field's load into the hold (RR_SIMVER 39,
RF_TEXT += ['SCRAP SALVAGED']   # REGULUS-SPEC 12.10.9): SCR's; HOLD FULL its refusal
RF_NOSALV, RF_MINED = 19, 20    # (RR_ABI 96, 12.10.10) the SALVAGE KEY with nothing
RF_TEXT += ['NOTHING TO TAKE', 'ROCK MINED']     # to work; a belt's take
RF_SCANJAM = 21                 # (21.10) a PULSAR's system: every scan refused
RF_TEXT += ['SCAN JAMMED: PULSAR']      # (the S key, the system map's short scan)
RF_LOST = 22                    # THE LOSS after HULL BREACH (19.5.2, Q65): its text
RF_TEXT += ['']                 # is the link's RRSL_LOSS, SCR's (rrship.breach_note)
RF_SFAST, RF_SFAR, RF_SENEMY = 23, 24, 25   # (RR_SIMVER 46, 12.10.10.1) R by a
RF_TEXT += ['TOO FAST TO SALVAGE', 'TOO FAR TO SALVAGE', 'ENEMY NEAR']  # debris field
RF_GAS, RF_BEACON, RF_TANKER, RF_PFUEL = 26, 27, 28, 29    # (F2, 17.8.2) the fuel
RF_TEXT += ['GAS CLOUD', 'BEACON LIT', 'TANKER ARRIVED', 'FUEL RECOVERED']
#                                 events' notes: the gas cloud, the beacon lit,
#                                 the tanker's arrival, a FUEL POD taken (SCR's;
#                                 the pirate's kill's until RR_SIMVER 52)
RF_TFULL = 30                   # (19.10.7) a fuel pod met by a full sub tank, or
RF_TEXT += ['SUB TANK FULL']    # taken in part (the rest stays in the pod): SCR's
RF_ADRIFT = 31                  # (RR_SIMVER 52, 17.8.2) DRIFT's beat before RESULT,
RF_TEXT += ['LOST IN SUBSPACE'] # and a J refused in it (RESULT's first line's words)
#                                 with a load left that it cannot take: why
#                                 (rrship.salv_pick); HOLD FULL is the take's
# how long a note stays, in TICKS (the simulation's, 1193182 / 32768 = 36.41 a
# second: rrsim.tick, RR_RATE_DIV): a refusal's or an event's NOTE_T 3 s; a
# breach's HULL BREACH 1 s, then what it lost 4 s (the owner, Q120: "Do 1s for
# hull breach, 4s for the cargo lost. That is plenty of time to read it.")
TICK_HZ = 1193182 / 32768
NOTE_T, NOTE_BREACH_T, NOTE_LOST_T = 110, round(1 * TICK_HZ), round(4 * TICK_HZ)
# THE SALVAGE KEY's OFFER on the message line (NAV's FRAME, 12.10.10): a
# debris field with a load to take, else here's wreck or belt not worked
# this run (rrship.work_take) - the key, then what it does
OFFER_FIELD = 'R:SALVAGE DEBRIS'


def offer_text(p, settled=None, holding=False, skim=False):
    """The message line's OFFER for POI p (17.10; 12.10.10): a wreck's
    'R:SALVAGE NAME', a belt's 'R:MINE NAME', a body's or a beacon's
    'X:SCAN NAME' (IA_SCAN has no handler: Enter takes nothing there, the
    SCAN key does - 2026-12-09, the owner's "Enter does nothing; X does"),
    else 'ENTER:PROMPT NAME' - 20 cells at most.
    (REGULUS-SPEC 28.12.5, C0's reference - NAV keeps today's until C1)
    `settled` given (rrship.settled's answer): an IA_LAND planet offers
    LAND only when settled and no encounter has the place (`holding`:
    NE_STATE not 0 with NE_POI here - armed for it, its talk pending or its
    ship holding; the encounter takes the place first, 28.12.5), else
    NOTHING (''). `skim` (REGULUS-SPEC 27.12: a run's
    GAS GIANT not skimmed dry, under DOCK_SPEED - NAV's nv_pskim): 'R:SKIM
    NAME'."""
    if p['ia'] == IA_LAND and settled is not None and (not settled or holding):
        return ''
    if skim and _SH.is_giant(p):
        t = 'R:SKIM %s' % p['name']
    elif p['ia'] == IA_SALVAGE:
        t = 'R:%s %s' % ('MINE' if p['kind'] == K_BELT else 'SALVAGE', p['name'])
    elif p['ia'] == IA_SCAN:
        t = 'X:%s %s' % (IA_PROMPT[IA_SCAN], p['name'])
    else:
        t = 'ENTER:%s %s' % (IA_PROMPT[p['ia']], p['name'])
    return t[:20]
RF_TEXT_MAX = 19                # the NOTE holds RRSI_NOTEN (20) bytes and NAV's
#                                 nv_nput NULs the last: 19 cells reach the glass
#                                 ('SCANS JAMMED: PULSAR', 20, showed as '...PULSA')
assert all(len(t) <= RF_TEXT_MAX for t in RF_TEXT) and len(RF_TEXT) <= 0x20   # (NAV's note keys: a refusal's is its number, under INTERCEPTED's 0020h)
assert all(RF_TEXT[i] == '' for i in RF_FREE)
# THE DOCK SCREEN's placeholder text by interaction (IA_PROMPT's order; N6)
IA_TEXT = ['', 'DOCKING NOT YET AVAILABLE', 'LANDING NOT YET AVAILABLE',
           'GATE TRANSIT NOT YET OPEN', 'SCAN ONLY', 'SALVAGE NOT YET AVAILABLE']
assert len(IA_TEXT) == len(IA_PROMPT) and all(len(t) <= 30 for t in IA_TEXT)
# the mode rows NAV asks the spine for (rrabi.inc RRMO_*)
MO_SYSTEM, MO_JUMP, MO_DOCK, MO_LANE = 5, 6, 8, 10
MDL_MAX = 29            # the highest model id drawn: R3D's own 0..3 and the PROPS
#                         16..29 (rrmodel.PROP_IDS; Wave N7, REGULUS-SPEC 11.6),
MDL_LATE, MDL_LAST = 49, 52     # and the sky's local things' (17.1.2) past the
#                         hulls. Any other id (a hull) is drawn as the station


def local_model(m):
    """A POI's model as NAV draws it (nv_lmdl): a prop, else the station."""
    return m if m <= MDL_MAX or MDL_LATE <= m <= MDL_LAST else S.MDL_STATION


class NavView:
    """The NAV block's fields over its bytes (NAV_BLOCK's layout)."""
    _lay = None

    def __init__(self, buf):
        object.__setattr__(self, 'b', buf)
        if NavView._lay is None:
            import struct
            lay = {}
            at = 0
            for name, fmt, cnt in NAV_BLOCK:
                lay[name] = (at, fmt, cnt)
                at += struct.calcsize('<' + fmt) * cnt
            NavView._lay = lay

    def __getattr__(self, name):
        import struct
        at, fmt, cnt = NavView._lay[name]
        if fmt.endswith('s'):
            raise AttributeError(name)
        v = list(struct.unpack_from('<%d%s' % (cnt, fmt), self.b, at))
        return v if cnt > 1 else v[0]

    def __setattr__(self, name, v):
        import struct
        at, fmt, cnt = NavView._lay[name]
        struct.pack_into('<%d%s' % (cnt, fmt), self.b, at, *(v if cnt > 1 else [v]))

    def items(self):
        import struct
        at = NavView._lay['item'][0]
        return [dict(zip(('i', 'kind', 't', 'd0', 'd1', 'd2'),
                         struct.unpack_from('<BBHhhh', self.b, at + 10 * k)))
                for k in range(self.nitem)]

    def set_items(self, its):
        import struct
        at = NavView._lay['item'][0]
        self.b[at:at + 40] = bytes(40)
        for k, it in enumerate(its):
            struct.pack_into('<BBHhhh', self.b, at + 10 * k, it['i'], it['kind'], it['t'] & 0xFFFF,
                             *it['d'])
        self.nitem = len(its)


def opt(v):
    """0FFh is none."""
    return None if v == 0xFF else v


def is_body(p):
    return KIND_CLASS[p['kind']] == CL_BODY


def poi_dirs(sy, P, items):
    """Every POI's DISPLAYED direction from P (displayed_dirs): a kept item's
    nudged one, else its true one; None for a POI that is HERE. What the
    selection, the squares and Tab use; the guest keeps it in RRST_NPRIV
    (derived, rebuilt from P and the items after any load)."""
    out = []
    kept = {it['i']: [it['d0'], it['d1'], it['d2']] for it in items}
    for i, p in enumerate(sy['pois']):
        if i in kept:
            out.append(kept[i])
            continue
        s = body_sky(p, P)
        out.append(None if s is None else s[0])
    return out


def cross14(a, b):
    """(a x b) >> 14, s2.14: six IMULs, three 32-bit differences, SAR 14."""
    C(mul=6, alu=12)
    return [(a[1] * b[2] - a[2] * b[1]) >> 14, (a[2] * b[0] - a[0] * b[2]) >> 14,
            (a[0] * b[1] - a[1] * b[0]) >> 14]


def rebase(W, d):
    """W turned so the nose is exactly d, keeping the player's up as near as
    it can: r = unit14(up x d), u = d x r - a RIGHT-handed basis, the
    simulation's (N6: it was d x up and r x d, LEFT-handed: the view mirrored
    left for right until FLT's re-square of W flipped the nose's z, mid-jump
    - the owner's "flash the POI around"). Up along d (no right): the current
    right is kept instead."""
    up = [W[a][1] for a in range(3)]
    r = unit14(cross14(up, d))
    if r is None:
        r = [W[a][0] for a in range(3)]
    u = cross14(d, r)
    return [[r[a], u[a], d[a]] for a in range(3)]


def ap_bits(W, d, turn_k):
    """THE AUTOPILOT (17.8) as the input word's bits 0-3, and whether the
    nose is on d: inside the turn's largest step (2^-turn_k rad) on both
    axes, ahead. The turn is FLT's own: these are the keys it is given."""
    v = to_player(W, d)
    lim = v[2] >> turn_k if v[2] > 0 else 0
    yaw = 0 if abs(v[0]) <= lim and v[2] > 0 else (1 if v[0] > 0 else -1)
    pitch = 0 if abs(v[1]) <= lim and v[2] > 0 else (1 if v[1] > 0 else -1)
    C(alu=12)
    bits = {1: 0x0008, -1: 0x0004, 0: 0}[yaw] | {1: 0x0001, -1: 0x0002, 0: 0}[pitch]
    return bits, not bits


def nav_init(sy, at=None):
    """A SYSTEM flight's NAV block (INIT, and the tick that sees RRSNF_NEW):
    in an AREA at POI `at` (the first CL_LOCAL POI by default: 17.7), its
    area built whole, no selection, N, J, Enter and Tab taken as held (a key
    down at the load is no press), NVF_START. -> bytearray"""
    if at is None:
        at = next(i for i, p in enumerate(sy['pois']) if not is_body(p))
    nv = NavView(bytearray(nav_block_layout()[1]))
    nv.flags = NVF_START
    nv.keys = NV_KEYS
    nv.sel = nv.dest = nv.tbest = nv.lane = 0xFF
    nv.here = at
    P = list(ppos(sy['pois'][at]))
    nv.P = nv.P0 = nv.Ps = P
    pin = at if is_body(sy['pois'][at]) else None
    nv.set_items(make_area(sy, P, pin, pin)['items'])
    return nv.b


def local_facing(p, gen):
    """A local object's FACING (RR_SIMVER 19, REGULUS-SPEC 18.23): a GATE of
    a generated record (head byte 9 not 0) faces along its bearing from the
    sun at the origin - (lfc, lfs) = unit14((x, y, 0))'s x and y, so the
    ring's way through (the model's x) lies along the lane it leads down;
    anything else, and KESTREL's authored gate, (0, 0): the world's axes."""
    if not gen or p['kind'] != K_GATE:
        return 0, 0
    u = unit14([p['x'], p['y'], 0])
    return (0, 0) if u is None else (u[0], u[1])


def metres_text(m):
    """A real distance in metres as a scan's RANGE shows it (17.12.5): under
    1 km '120M', from 1 km kilometres with one decimal '2.3KM' (truncated)."""
    return '%dM' % m if m < 1000 else '%d.%dKM' % (m // 1000, m % 1000 // 100)


def here_range(lkind, lrange, su):
    """THE LOCAL SCAN's RANGE (REGULUS-SPEC 17.12.5; SCR's nv_live): the POI
    that is HERE at its REAL distance - with a local object (lkind) its true
    range (hu, 0.5 m: metres_text), else (a body) the NAV grid's distance,
    su x 100 km ('300KM')."""
    return metres_text(lrange >> 1) if lkind else '%dKM' % (su * 100)


def local_object(st, p, W=None, P0=None, Ps=None, gen=False):
    """Arrival at a CL_LOCAL POI: the simulation's local object (12.8) - its
    kind, its model, its bump radius and range, ARRIVE_HU along the jump's
    LINE in the player's frame ((v * ARRIVE_HU) >> 14 a component, v =
    to_player(W, unit14(Ps - P0)); N6: where the jump showed it, since the
    nose is within the turn's last step of the line and is not re-based) -
    dead ahead with no line."""
    S_ = S
    st.lkind = p['kind']
    st.lmodel = local_model(p['model'])
    st.lbump = S_.local_bump(p['kind'], st.lmodel)       # (RR_SIMVER 13)
    st.lfc, st.lfs = local_facing(p, gen)                # (RR_SIMVER 19)
    st.L = [0, 0, ARRIVE_HU << 8]
    dl = unit14([Ps[c] - P0[c] for c in range(3)]) if W is not None else None
    if dl is not None:
        st.L = [((v * ARRIVE_HU) >> 14) << 8 for v in to_player(W, dl)]
    st.lrange = S_.rlen(0, 0, ARRIVE_HU)


def first_local(st, sy, h):
    """A SYSTEM flight's FIRST TICK (RR_SIMVER 45, REGULUS-SPEC 18.22.1; NAV's
    nv_lfirst): the local object is HERE's - a CL_LOCAL POI's kind, model, bump
    and facing (where the setup put it: ARRIVE_HU dead ahead, its range); at a
    body or in open space (h None) none at all. FLT's setup puts a station
    there whatever HERE is; a CONTINUE resumes anywhere (nav_resume)."""
    if h is None or is_body(sy['pois'][h]):
        st.lkind = st.lmodel = 0
        st.L = [0, 0, 0]
        st.lbump = st.lrange = 0
        st.lfc = st.lfs = 0
        return
    p = sy['pois'][h]
    st.lkind = p['kind']
    st.lmodel = local_model(p['model'])
    st.lbump = S.local_bump(p['kind'], st.lmodel)
    st.lfc, st.lfs = local_facing(p, bool(sy.get('genver')))


def nav_resume(sy, here, P):
    """CONTINUE's NAV block (RR_ABI 104, REGULUS-SPEC 18.22.1; NAV's rg_cont and
    nv_reinit): at the saved HERE when it is a POI of the record - nav_init(sy,
    at=here), its own place - else in OPEN SPACE at the saved P: here 0FFh,
    P = P0 = Ps = P, the area built at P with nothing pinned. -> bytearray"""
    if here is not None and here < len(sy['pois']):
        return nav_init(sy, at=here)
    nv = NavView(bytearray(nav_block_layout()[1]))
    nv.flags = NVF_START
    nv.keys = NV_KEYS
    nv.sel = nv.dest = nv.tbest = nv.lane = 0xFF
    nv.here = 0xFF
    nv.P = nv.P0 = nv.Ps = list(P)
    nv.set_items(make_area(sy, list(P))['items'])
    return nv.b


SKIRM_TRIES = 8                 # (18.26.5) places drawn before the last is kept
SKIRM_OFF = 512                 # su: the offset off a local POI, 512 + 4 x a draw
SKIRM_MARGIN = 64               # su: a body's box is 2 r + this each way


def skirm_place(sy, seed):
    """SETUP's SKIRMISH (RR_ABI 162, REGULUS-SPEC 18.26.5; NAV's nv_skpos):
    the player's place, su - a random OPEN-SPACE point near a random
    CL_LOCAL POI, a deterministic function of the scenario's seed (the
    recording's head carries it, and the start state the result). The
    generator is rrsim's on a copy of the seed: per try one draw picks a
    POI ((draw x npoi) >> 8, then on to the next CL_LOCAL one, cyclic), one
    each moves its x and y TOWARD the sun by 512 + 4 x draw su (so the place
    stays inside +-16,000), z the POI's; kept unless it lies in a body's box
    (|dx| and |dy| <= 2 r + 64 of any CL_BODY POI), else another try - the
    eighth kept whatever it is."""
    s = seed & 0xFFFF
    pois = sy['pois']
    n = len(pois)

    def draw():
        nonlocal s
        s = (s * 25173 + 13849) & 0xFFFF
        return s >> 8

    def off(v):
        m = SKIRM_OFF + 4 * draw()
        return v - m if v >= 0 else v + m
    for _ in range(SKIRM_TRIES):
        i = draw() * n >> 8
        for _ in range(n):
            if not is_body(pois[i]):
                break
            i = (i + 1) % n
        p = pois[i]
        P = (off(p['x']), off(p['y']), p['z'] << ZSH)
        if not any(is_body(b) and abs(P[0] - b['x']) <= 2 * b['r'] + SKIRM_MARGIN
                   and abs(P[1] - b['y']) <= 2 * b['r'] + SKIRM_MARGIN for b in pois):
            break
    return P


def nav_skirm(sy, seed):
    """SETUP's SKIRMISH's NAV block (18.26.5): nav_resume's OPEN SPACE at
    skirm_place(sy, seed) - here 0FFh, nothing pinned. -> bytearray"""
    return nav_resume(sy, None, skirm_place(sy, seed))


# INTERDICTION (RR_SIMVER 57, REGULUS-SPEC 17.8.3; the owner, 2026-12-11:
# "if they are intercepted, and choose to fight or are not hailed, they need
# to be jammed from jumping until they are in engagement range (where the
# natural jam takes over)"). A HOSTILE ship present (combat) that has not yet
# been inside ESCAPE_HU (rrsim SF_CLOSE, set by step 5 below, cleared by every
# spawn and despawn) and is not LEAVING (AI_FLEE: paid, told to go, or
# running) refuses J and stops a spool, DRIVE INTERDICTED - unless the run's
# class SLIPS (ODDS_SLIP: the PILGRIM). A HAILING ship (AI_HOLD) interdicts
# too (the owner, 2026-12-11: "a ship who interdicts them and hails them they
# shouldn't just be able to jump away from either") - its hold stops inside
# HOLD_HU < ESCAPE_HU, so it closes, or its talk ends in leave (AI_FLEE).
INTD_RULE = True                # (the red arms' switch: no interdiction)
SKIRM_RULE = True               # (RR_SIMVER 71, 18.26.5; the red arm's switch:
                                # a skirmish's jump rolls interceptions)
INTD_TEXT = 'DRIVE INTERDICTED' # RF_JAMMED's words while it is the cause (its
#                                 tone the jam's: no RF number is free under
#                                 INTERCEPTED's 20h, and it IS a jammed drive)


assert len(INTD_TEXT) <= RF_TEXT_MAX


def interdicted(st):
    """True: the player's drive is INTERDICTED (17.8.3) - NAV's nv_intd."""
    return (INTD_RULE and combat(st) and not st.flags & S.SF_CLOSE
            and st.ai != S.AI_FLEE and not NavView(st.nav).odds & ODDS_SLIP)


def drive_jammed(st):
    """True: J is refused, and a spool stopped, DRIVE JAMMED or (17.8.3)
    DRIVE INTERDICTED: your own PORTCULLIS on, a hostile inside ESCAPE_HU,
    or the interdiction - nv_djam (the hit's `jam` timer is J's alone)"""
    return (S.jammer_on(st) or (combat(st) and st.range < ESCAPE_HU)
            or interdicted(st))


def depart(st):
    """A jump begins: the encounter is left behind (rrsim.despawn: no enemy,
    none of its slots) and so is the local object."""
    S.despawn(st)
    NavView(st.nav).fstate = FE_NONE    # (F2, 17.8.2: the beacon, the tanker left)
    st.lkind = st.lmodel = 0
    st.L = [0, 0, 0]
    st.lbump = st.lrange = 0
    st.lfc = st.lfs = 0


LODE_RULE = True        # (a red arm's switch: LODESTONE's round back a jump)
LODE_KIND = S.WK_MSL | S.WK_MFX_TRUE << S.WK_FXSH


def lode_jump(st):
    """LODESTONE'S ROUND BACK A JUMP (RR_SIMVER 85, REGULUS-SPEC 12.7.11.2;
    WEAPONS-PLAN 28: "regains one round each jump (no station needed)"): at
    a LANE's entry (the jump between systems, the one a run counts), the
    ALT mount whose record's kind is a TRUE missile (LODESTONE: missiles sit
    on the ALT alone) and whose rack is short of its record's `ammo` takes
    one round. No reserve is read - LODESTONE has none."""
    w = st.pstat.w[1]
    if LODE_RULE and w.kind == LODE_KIND and st.pammo[1] < w.ammo:
        st.pammo[1] += 1


class NavEv:
    """What a tick says besides its state: the mode row asked for (the spine's,
    RRSV_MODEREQ), a refusal (a note and a tone: cosmetic), an interception,
    an arrival, a drop-out, a dock."""

    def __init__(self):
        self.mode = None
        self.refuse = 0
        self.event = None
        self.dry = False        # F1: the subspace tank ran dry in a jump (sub_dry)
        self.strand = False     # F1: the arrival STRANDED the run (18.20.1)
        self.fuel = None        # F2 (17.8.2): the roll's outcome, or the beacon's
        self.intd = False       # (17.8.3) the RF_JAMMED is the INTERDICTION's


def zs_refresh(nv, dirs, W, i):
    z = nv.zs
    z[i] = HERE_Z if dirs[i] is None else view_z(W, dirs[i])
    nv.zs = z


def nav_tick(st, sy, inp):
    """ONE NAV TICK - the order of REGULUS-SPEC 17.5-17.8's steps. st is the
    simulation's state (rrsim Rec) whose .nav is the NAV block; sy the
    system. NAV ticks BEFORE FLT in every row that flies (SYSTEM and JUMP:
    17.7), so the block it reads is the one FLT's last tick left.
    -> (the input word FLT flies by this tick, NavEv)

      0  a SYSTEM flight not set up yet (RRSNF_NEW pending: the host's or
         SHL's): the guest's tick re-inits the block (nav_init) and does
         nothing else - not modelled here (the reference starts after)
      1  KEYS: held = the word's high byte & NV_KEYS (Tab, N, J, Enter);
         rose = held & ~keys; keys = held
      2  eff0 = the overlay in effect at the tick's start (OVERLAY, no
         CONTACT, mode AREA)
      3  TIMERS: charge and jam count down to 0
      4  A HIT on the player in FLT's last tick (events: EV_P_SHIELD |
         EV_P_HULL; events2: EV2_MSL_P): jam = JAM_T, and a LONG spool
         restarts (timer = ESCAPE_SPOOL)
      5  CONTACT = an enemy is present (SF_ENEMY): NVF_CONTACT follows it;
         in contact inside ESCAPE_HU, SF_CLOSE (RR_SIMVER 57, 17.8.3)
      6  NVF_START (the flight's first tick): W rebased so the nose is on
         here's parent (else the light) as displayed; the flag cleared
      7  BY MODE:
         AREA   N rose: NAV OFFLINE in contact, else the overlay flips.
                J rose: ENGAGE - refused NO DESTINATION (no selection),
                DRIVE JAMMED (jam, or an enemy inside ESCAPE_HU, or 57's
                INTERDICTION: DRIVE INTERDICTED, 17.8.3), DRIVE
                CHARGING (charge), ALREADY THERE (sel = here); else SPOOL:
                dest = sel, P0 = P, (Ps, jn) = stop_point, jt = 0, timer =
                JT_SPOOL, or ESCAPE_SPOOL and NVF_LONG in contact.
                The OFFER (17.10) of here's action, out of contact and
                with the overlay OFF (N6, the owner: with the overlay on
                the selection has the message line and Enter takes no
                offer); Enter rose with it: the mode row DOCK
         SPOOL  J rose: back to AREA (the spool given up). In contact with
                the enemy inside ESCAPE_HU, or INTERDICTED (57): AREA, DRIVE
                JAMMED (INTERDICTED). Else the
                timer counts down, the AUTOPILOT (ap_bits toward the line
                P0 -> Ps) substitutes bits 0-3, and at timer 0 with the
                nose on the line: DEPART - W rebased onto the line, the
                encounter and the local object left (depart), here = FFh,
                NVF_LONG off, mode JUMP, the row JUMP
         JUMP   J rose: ABORT - a drop-out where it is. Else jump_step:
                an ARRIVAL (P = Ps, here = dest, a CL_LOCAL dest's local
                object written), an INTERCEPTION (the spawn record from
                the row and intercept_spawn; here = FFh), or neither.
                A drop-out: mode DROP, timer = JT_DROP, charge = CHARGE_T,
                grace = SEG_GRACE, the row SYSTEM
         DROP   the timer counts down; at 0 the AREA is built at P
                (make_area: here pinned and near when it is a body) and
                mode AREA. (The guest spreads the build over the drop-out's
                ticks; the block changes only here.)
      8  SELECTION (17.6), with the overlay in effect (eff1): every POI's
         cosine when eff0 was not (the overlay just came on, a contact
         ended, an area was built), else three, round robin from sweep;
         select_z on zs - unless Tab's LATCH holds (NVF_TAB: the POI
         nearest the nose is still the one it was at the Tab, or none is
         inside COS_PICK); Tab rose: tab_skip, NVF_TAB, tbest = that POI
      9  THE WORD OUT by the mode the tick ends in: SPOOL the autopilot's
         bits for 0-3; JUMP and DROP only IN_KEEP; AREA as it came. Every
         bit a tick reads survives its own substitution, so a recording of
         the words FLT flew by replays through this function unchanged.
    """
    nv = NavView(st.nav)
    ev = NavEv()
    pois = sy['pois']
    W = [st.WX, st.WY, st.WZ]
    out = inp
    # the player's DRIVE (RR_SIMVER 22, REGULUS-SPEC 19.2): the spool, the
    # escape spool and the drop-out's recharge by the stat block (36, 109,
    # 109 at DRIVE_STD, which every ship has in LAYOUT 21)
    jt_spool, esc_spool, charge_t = S.drive_timers(st.pstat)
    # 1 keys
    held = (inp >> 8) & NV_KEYS
    rose = held & ~nv.keys & 0xFF
    nv.keys = held
    # 2
    flags = nv.flags
    eff0 = flags & NVF_OVERLAY and not flags & NVF_CONTACT and nv.mode == NM_AREA
    # 3 timers
    if nv.charge:
        nv.charge -= 1
    if nv.jam:
        nv.jam -= 1
    # 4 a hit
    if st.events & (S.EV_P_SHIELD | S.EV_P_HULL) or st.events2 & S.EV2_MSL_P:
        nv.jam = JAM_T
        if nv.mode == NM_SPOOL and flags & NVF_LONG:
            nv.timer = esc_spool
    # 5 contact
    contact = combat(st)                # (RR_SIMVER 49: a civil ship is none)
    flags = (flags | NVF_CONTACT) if contact else (flags & ~NVF_CONTACT)
    if contact and st.range < ESCAPE_HU and INTD_RULE:
        st.flags |= S.SF_CLOSE          # (RR_SIMVER 57, 17.8.3) it has closed:
        #                                 the interdiction is over, ESCAPE_HU's own
    P = nv.P
    dirs = poi_dirs(sy, P, nv.items())
    # 6 the first tick
    if flags & NVF_START:
        flags &= ~NVF_START
        h = opt(nv.here)
        first_local(st, sy, h)          # (RR_SIMVER 45) the local object HERE's
        tgt = pois[h]['parent'] if h is not None and pois[h]['parent'] is not None else sy['light']
        if dirs[tgt] is not None:
            W = rebase(W, dirs[tgt])
            st.WX, st.WY, st.WZ = W
    nv.flags = flags
    # 7 by mode
    mode = nv.mode
    ap = None
    if mode == NM_AREA and nv.llen and nv.flags & NVF_FUEL and nv.jfuel < lane_jcost(nv):
        nv.lane, nv.llen = 0xFF, 0      # F1 (18.20.1): the jump tank short of
        ev.refuse = RF_NOJFUEL          # the lane's cost - the request refused,
    elif mode == NM_AREA and nv.llen:   # nothing else this tick. THE LANE (G6,
        depart(st)                      # 18.20): the door's request, before N, J,
        if nv.flags & NVF_FUEL:         # the offer
            nv.jfuel -= lane_jcost(nv)  # (27.3.1: its cost, at its entry)
        lode_jump(st)                   # (RR_SIMVER 85, 12.7.11.2) LODESTONE's round
        nv.mode = NM_LANE
        nv.jt, nv.jn = 0, lane_ticks(nv.llen)
        nv.here = nv.sel = nv.dest = nv.tbest = 0xFF
        nv.flags = nv.flags & ~(NVF_OVERLAY | NVF_CONTACT | NVF_OFFER | NVF_LONG | NVF_TAB)
        nv.set_items([])
        nv.grace = 0
        ev.mode = MO_LANE
        ev.event = ('lane', nv.lane)
    elif mode == NM_AREA:
        if rose & K_NAV:
            if contact:
                ev.refuse = RF_OFFLINE
            else:
                nv.flags = nv.flags ^ NVF_OVERLAY
        go = False
        if rose & K_JUMP:
            sel = opt(nv.sel)
            if nv.fstate == FE_ADRIFT:      # (RR_SIMVER 52) adrift: no J (the
                ev.refuse = RF_ADRIFT       # beat before the end)
            elif sel is None:
                ev.refuse = RF_NODEST
            elif nv.jam or drive_jammed(st):
                ev.refuse = RF_JAMMED       # (RR_SIMVER 31: your own PORTCULLIS too;
                ev.intd = interdicted(st)   # 57: the INTERDICTION, 17.8.3)
            elif nv.charge:
                ev.refuse = RF_CHARGING
            elif sel == opt(nv.here):
                ev.refuse = RF_THERE
            else:
                Ps, run, n = stop_point(sy, P, sel)
                nv.dest = sel
                nv.P0 = P
                nv.Ps = Ps
                nv.jn = n
                go = True
                if sub_engage(nv, pois[sel], run):
                    ev.refuse = RF_NOSFUEL  # (F2: SUB FUEL TOO LOW - and it goes)
                    go = F2_GO
            if go:
                nv.jt = 0
                nv.mode = NM_SPOOL
                if contact:
                    nv.timer = esc_spool
                    nv.flags = nv.flags | NVF_LONG
                else:
                    nv.timer = jt_spool
                    nv.flags = nv.flags & ~NVF_LONG
        fa = False
        if nv.mode == NM_AREA and nv.flags & NVF_FUEL:
            fa = fuel_area(st, sy, nv, rose, contact, ev)   # (F2, 17.8.2)
            if fa == 'pirate':              # THE PIRATE at the beacon: the
                # interception's drop-out, where the ship is
                nv.flags = nv.flags & ~(NVF_OVERLAY | NVF_OFFER)
                nv.mode = NM_DROP
                nv.timer = JT_DROP
                nv.charge = charge_t
                nv.grace = SEG_GRACE
                ev.mode = MO_SYSTEM
                ev.event = ('intercept-beacon',)
                fa = False
        if nv.mode == NM_AREA:
            offer = fa
            h = opt(nv.here)
            if h is not None and not contact and not nv.flags & NVF_OVERLAY:
                cond, rng, spd = INTERACTIONS[pois[h]['ia']][:3]
                if cond == IC_ALWAYS:
                    offer = True
                elif cond == IC_AT_BODY:
                    offer = is_body(pois[h])
                elif cond == IC_NEAR_OBJ:
                    offer = bool(st.lkind) and st.lrange < rng * 16 and abs(st.pspeed) < spd * 16
            nv.flags = (nv.flags | NVF_OFFER) if offer else (nv.flags & ~NVF_OFFER)
            if offer and rose & K_ACT and (fa or INTERACTIONS[pois[h]['ia']][5] == IH_DOCK):
                ev.mode = MO_DOCK               # (F2: the TANKER's, here open space)
                ev.event = ('dock', h)
        else:
            nv.flags = nv.flags & ~NVF_OFFER
    elif mode == NM_SPOOL:
        if rose & K_JUMP:
            nv.mode = NM_AREA
            nv.flags = nv.flags & ~NVF_LONG
        elif drive_jammed(st):          # (57: and the INTERDICTION, 17.8.3 -
            nv.mode = NM_AREA           # a hold turned to a fight stops a spool)
            nv.flags = nv.flags & ~NVF_LONG
            ev.refuse = RF_JAMMED
            ev.intd = interdicted(st)
        else:
            if nv.timer:
                nv.timer -= 1
            P0, Ps = nv.P0, nv.Ps
            dl = unit14([Ps[c] - P0[c] for c in range(3)])
            if dl is None:
                dl = [W[a][2] for a in range(3)]
            ap, on = ap_bits(W, dl, st.pstat.turn_k)
            if not nv.timer and on:
                depart(st)              # (no re-base, N6: nothing on the glass jumps)
                nv.here = 0xFF
                nv.flags = nv.flags & ~(NVF_LONG | NVF_CONTACT)
                nv.mode = NM_JUMP
                ev.mode = MO_JUMP
                ev.event = ('depart', nv.dest)
    elif mode == NM_JUMP:
        drop = None
        if rose & K_JUMP:
            drop = ('abort',)
        else:
            j = _JumpView(nv)
            e = jump_step(j, sy, lambda: S.draw(st),
                          lambda j: sub_spend(st, sy, nv, j, ev),  # F1/F2: the tank
                          skirm=bool(st.flags & S.SF_SKIRM))    # (RR_SIMVER 71)
            j.store(nv)
            if e is not None and e[0] == 'dry':
                drop = e                        # (F2: DISTRESS, DRIFT - here open space)
            elif e is not None and e[0] == 'arrive':
                arrive_spend(nv)
                d = nv.dest
                nv.here = d
                if not is_body(pois[d]):
                    local_object(st, pois[d], W, nv.P0, nv.Ps, gen=bool(sy.get('genver')))
                drop = e
            elif e is not None:
                _, zi, row, r3 = e
                # RR_SIMVER 23 (REGULUS-SPEC 19.9): the node's danger TIER,
                # the system record's byte 13 (0 for KESTREL), rides with it
                tier = min(S.TIER_MAX, sy.get('tier', 0))
                f = row_faction(row, sy)
                S.spawn_record(st, pick_enemy(f, tier, row[2], st.seed),
                               row[3] | parley(f, row[2], st.seed),
                               intercept_spawn(r3), f, tier, pilot_for(f, st.seed))
                drop = e
        if drop:                        # OUT OF SUBSPACE - an arrival, an
            nv.flags = nv.flags & ~NVF_OVERLAY  # interception, an abort:
            nv.mode = NM_DROP           # the overlay OFF (RR_SIMVER 12, 17.6)
            nv.timer = JT_DROP
            nv.charge = charge_t
            nv.grace = 0 if drop[0] == 'arrive' else SEG_GRACE  # (RR_SIMVER 14:
            ev.mode = MO_SYSTEM         # only a fight or an abort earns one)
            ev.event = drop
    elif mode == NM_LANE:               # no key does anything (no abort)
        nv.jt = nv.jt + 1
        if nv.jt >= nv.jn:
            ev.strand = lane_arrive(st, sy, nv)
            ev.mode = MO_SYSTEM
            ev.event = ('lanearrive', nv.here)
    elif mode == NM_DROP:
        if nv.timer:
            nv.timer -= 1
        if not nv.timer:
            pin = drop_pin(sy, nv)
            pd = None
            if pin is not None:
                pd = jump_dir(nv, pin, None)    # (the area the jump left: N6)
            nv.set_items(make_area(sy, nv.P, pin, pin, pd)['items'])
            nv.mode = NM_AREA
            dirs = poi_dirs(sy, nv.P, nv.items())
            ev.event = ('area',)
    # 8 the selection
    f = nv.flags
    eff1 = f & NVF_OVERLAY and not f & NVF_CONTACT and nv.mode == NM_AREA
    if eff1:
        n = len(pois)
        if not eff0:
            for i in range(n):
                zs_refresh(nv, dirs, W, i)
        else:
            s = nv.sweep
            for _ in range(3):
                zs_refresh(nv, dirs, W, s)
                s = s + 1 if s + 1 < n else 0
            nv.sweep = s
        z = nv.zs
        zd = {i: z[i] for i in range(n) if z[i] != HERE_Z}
        best = max(zd, key=lambda i: (zd[i], -i)) if zd else None
        if nv.flags & NVF_TAB and (best is None or best == opt(nv.tbest)
                                   or zd[best] < COS_PICK):
            got = opt(nv.sel)               # Tab's latch: until the nose is
        else:                               # on another POI than at the Tab
            nv.flags = nv.flags & ~NVF_TAB
            got = select_z(zd, opt(nv.sel) if opt(nv.sel) in zd else None)
        if rose & K_TAB:
            got = tab_skip(sy, got, zd)
            nv.flags = nv.flags | NVF_TAB
            nv.tbest = 0xFF if best is None else best
        nv.sel = 0xFF if got is None else got
    # 9 the word out
    if nv.mode == NM_SPOOL and ap is not None:
        out = (inp & ~IN_TURN & 0xFFFF) | ap
    elif nv.mode in (NM_JUMP, NM_DROP, NM_LANE):
        out = inp & IN_KEEP
    return out, ev


def lane_ticks(length):
    """A lane's transit in ticks from its map length (rrgal.lane_ticks): 6 s
    at 16 units, 9 s at 64 (218 to 328; 3 to 8 s until 18.25)."""
    return max(218, min(328, 218 + ((length - 16) * 110) // 48))


# --- FUEL (the fuel wave F1, RR_SIMVER 35; REGULUS-SPEC 17.8.1, 18.20.1;
# the weapons plan 12.2, the owner's design). Every number is rrship.FUEL's.
import rrship as _SH


def lane_jcost(nv):
    """(REGULUS-SPEC 27.3.1) the requested lane's jump fuel: the block's
    lcost, which the request set (EVT_LANE's node byte bits 5-6:
    rrgal.lane_costs) - no longer the length's (27.3 until GALVER 5)."""
    return nv.lcost


def fuel_set(st, cls, jfuel=None, sfuel=None, level=0, home=0xFF, utils=None, track=False):
    """A RUN flight's tanks (the guest's nv_reinit in a run): the class's
    capacities at the CROWNS level, the record's fuel (full by default),
    NVF_FUEL - outside a run the block's tanks are 0 and nothing counts.
    And the record's utilities' interception ODDS (odds_byte, 12.7.12)."""
    nv = NavView(st.nav)
    nv.odds = odds_byte(cls, utils) | (ODDS_TRACK if track else 0)  # (20.16.1)
    if _SH.util_terms(cls, utils)['slip']:
        nv.odds |= ODDS_SLIP            # (RR_SIMVER 57, 17.8.3) the PILGRIM's drive
    nv.jcap, nv.scap = _SH.jtank_of(cls, level), _SH.stank_of(cls, level)
    nv.jfuel = nv.jcap if jfuel is None else min(jfuel, nv.jcap)
    nv.sfuel = nv.scap if sfuel is None else min(sfuel, nv.scap)
    nv.hnode = home
    nv.flags = nv.flags | NVF_FUEL


def sub_engage(nv, p, run):
    """J's FUEL RULE (17.8.1, F2's 17.8.2): with the tanks counting, a jump
    of `run` su costs sub_cost(run); scost and s0 for the spend. A jump past
    the tank STARTS all the same (F2: the refusal and F1's interim guard to
    a station are gone) - it drops out where the tank runs dry. -> short:
    the tank is short of the cost (the note SUB FUEL TOO LOW)"""
    if not nv.flags & NVF_FUEL:
        return False
    cost = _SH.sub_cost(run)
    nv.scost, nv.s0 = cost, nv.sfuel
    return nv.sfuel < cost


# OUT OF SUBSPACE FUEL (F2, RR_SIMVER 51, REGULUS-SPEC 17.8.2): the fuel
# events' state (the block's fstate) and the roll's outcomes
FE_NONE, FE_BEACON, FE_TANKER, FE_TANKED, FE_PIRATE, FE_ADRIFT, FE_GAS = range(7)
FO_DRIFT, FO_GAS, FO_DISTRESS = 'drift', 'gas', 'distress'
K_TANKER = 10                   # the tanker's local-object kind: no POI kind
#                                 (K_COMET is 9) - no record names it
NOTE_BEACON, NOTE_DTANK = 0x60, 0x61    # the message line's keys: the beacon's
#                                 offer ENTER:LIGHT BEACON, the tanker's ENTER:DOCK TANKER
OFFER_BEACON, OFFER_TANKER = 'ENTER:LIGHT BEACON', 'ENTER:DOCK TANKER'
FUEL_ROLL = True                # (the red arms' switch: no roll, F1's note alone)
F2_GO = True                    # (the red arms' switch: F1's refusal past the tank)


def sys_density(sy):
    """The system's DENSITY for the roll: its STATIONs and GATEs."""
    return sum(1 for p in sy['pois'] if p['kind'] in (K_STATION, K_GATE))


def roll_odds(sy):
    """-> (drift, gas) of 256 for this system (rrship.FUEL; 17.8.2's table)."""
    F = _SH.FUEL
    tier = min(S.TIER_MAX, sy.get('tier', 0))
    return F['drift'][min(sys_density(sy), 3)] + F['drift_tier'] * tier, F['gas']


def fuel_roll(r, sy):
    """THE ROLL's outcome for the draw r (17.8.2): DRIFT, the GAS CLOUD or
    DISTRESS."""
    drift, gas = roll_odds(sy)
    return FO_DRIFT if r < drift else FO_GAS if r < drift + gas else FO_DISTRESS


def tanker_odds(sy):
    """The lit beacon's TANKER odds of 256 by the tier (192 to 108)."""
    F = _SH.FUEL
    return F['tanker'] - F['tanker_tier'] * min(S.TIER_MAX, sy.get('tier', 0))


def sub_dry(st, sy, nv, ev):
    """THE DROP-OUT'S ROLL (F2, 17.8.2) - THE ONE PLACE it is made: the
    tank reached 0 in the middle of a jump (or the jump began on an empty
    one), before the tick's decision point. NAV's own draw. -> None (no
    roll: FUEL_ROLL off) or ('dry', outcome) - a drop-out where the ship is
    (DISTRESS: the beacon; DRIFT: ADRIFT, the run over; RR_SIMVER 53, the
    GAS CLOUD: FE_GAS, SCR's talk, its answer EVT_TALK 3 the tank full)."""
    ev.dry = True
    ev.refuse = RF_SDRY
    if not FUEL_ROLL:
        return None
    o = fuel_roll(S.draw(st), sy)
    ev.fuel = o
    if o == FO_GAS:                     # (RR_SIMVER 53) a drop-out and a
        nv.fstate = FE_GAS              # TALK (SCR's nv_gas): the tank 0
        ev.refuse = RF_GAS              # until its answer (EVT_TALK 3)
        return ('dry', o)
    if o == FO_DRIFT:                   # (RR_SIMVER 52) a BEAT first: the note
        nv.fstate = FE_ADRIFT           # LOST IN SUBSPACE for NOTE_T ticks of
        nv.ftime = NOTE_T               # the AREA (fuel_area counts them),
        ev.refuse = RF_ADRIFT           # then NVF_STRAND - SHL's end
    else:
        nv.fstate = FE_BEACON
    return ('dry', o)


def sub_spend(st, sy, nv, j, ev):
    """THE SPEND (17.8.1) along the ease, before the tick's decision point:
    spent so far (scost x (f >> 1)) >> 15 off the tank at the J (s0), never
    under 0 (an ARRIVAL spends all of it: arrive_spend). The tank reaching
    0 - or a jump's first tick on an empty tank - is sub_dry's. -> its
    outcome, or None"""
    if not nv.flags & NVF_FUEL:
        return None
    spent = (nv.scost * (j.f >> 1)) >> 15
    new = max(0, nv.s0 - spent)
    old = nv.sfuel
    nv.sfuel = new
    if not new and (old or j.t == 1):
        return sub_dry(st, sy, nv, ev)
    return None


def arrive_spend(nv):
    """An arrival spends all of the jump's cost."""
    if nv.flags & NVF_FUEL:
        nv.sfuel = max(0, nv.s0 - nv.scost)


def tanker_object(st):
    """THE TANKER ARRIVES (17.8.2): the area's local object, K_TANKER, the
    freighter prop, ARRIVE_HU dead ahead."""
    st.lkind = K_TANKER
    st.lmodel = _SH.FUEL['tanker_mdl']
    st.lbump = S.local_bump(K_TANKER, st.lmodel)
    st.lfc = st.lfs = 0
    st.L = [0, 0, ARRIVE_HU << 8]
    st.lrange = S.rlen(0, 0, ARRIVE_HU)


def tanker_near(st):
    """Near the tanker and slow: the IA_DOCK row's rule (17.10)."""
    cond, rng, spd = INTERACTIONS[IA_DOCK][:3]
    return st.lkind == K_TANKER and st.lrange < rng * 16 and abs(st.pspeed) < spd * 16


def fuel_area(st, sy, nv, rose, contact, ev):
    """THE FUEL EVENTS IN AN AREA (F2, 17.8.2; NAV's AREA tick, after N and
    J, before the offer): the beacon's offer and its lighting, the tanker's
    count and arrival, its loss, the pirate's kill and its escape. -> the
    tanker's dock offer is on (here is open space)"""
    fs = nv.fstate
    quiet = contact or nv.flags & NVF_OVERLAY   # (an offer's rule, 17.10)
    if fs == FE_ADRIFT:                 # (RR_SIMVER 52) DRIFT's beat counted
        nv.ftime = (nv.ftime - 1) & 0xFFFF
        if not nv.ftime:
            nv.flags = nv.flags | NVF_STRAND
        return False
    if fs == FE_PIRATE:
        if st.events & S.EV_E_DEAD:     # (RR_SIMVER 52, 19.10.7) its FUEL POD
            F = _SH.FUEL                # at the field; the tank as it was
            S.fuel_pod(st, F['pfuel'] + ((S.draw(st) * F['pfuel_n']) >> 8))
            nv.fstate = FE_NONE
        elif not contact and not st.nav[nav_off('spawn')]:
            nv.fstate = FE_BEACON
        return False
    if fs == FE_TANKER:
        nv.ftime = nv.ftime - 1 if nv.ftime else 0
        if not nv.ftime:
            tanker_object(st)
            nv.fstate = FE_TANKED
            ev.refuse = RF_TANKER
        return False
    if fs == FE_TANKED:
        if st.lkind != K_TANKER:
            nv.fstate = FE_BEACON
            return False
        return not quiet and tanker_near(st)
    if fs == FE_BEACON and not quiet and rose & K_ACT:
        ev.refuse = RF_BEACON
        if S.draw(st) < tanker_odds(sy):
            nv.fstate = FE_TANKER
            nv.ftime = _SH.FUEL['tanker_t']
            ev.fuel = 'tanker'
        else:
            nv.fstate = FE_PIRATE
            row = _SH.FUEL['pirate_row']
            r3 = S.draw(st)
            tier = min(S.TIER_MAX, sy.get('tier', 0))
            f = row_faction(row, sy)
            S.spawn_record(st, pick_enemy(f, tier, row[2], st.seed),
                           row[3] | parley(f, row[2], st.seed),
                           intercept_spawn(r3), f, tier, pilot_for(f, st.seed))
            ev.fuel = 'pirate'
            return 'pirate'
    return False


def stranded(nv, facts):
    """THE STRANDED TEST (REGULUS-SPEC 27.7; NAV's nv_strand), pure: the
    tanks counting, and STRANDED = (F) AND NOT (P) AND NOT (A) on the facts
    byte (rrship.strand_facts, the record's head byte 2): (F) the tank under
    the least lane cost out (bits 0-1), (P) no POI unvisited (bit 2 clear),
    (A) no station with u = cmin - jfuel units left the bank pays for (bits
    4-7 under u). True: NVF_STRAND, which SHL's next frame ends the run by."""
    cm = facts & 3
    if (nv.flags & NVF_FUEL and nv.jfuel < cm and not facts & _SH.SF_UNVIS
            and facts >> _SH.SF_BUYSH < cm - nv.jfuel):
        nv.flags = nv.flags | NVF_STRAND
        return True
    return False


def strand_test(st, sy, nv, node, here=None):
    """The test where the guest makes it: the facts byte restamped from the
    run when the host flight carries one (st.strand, rrgal.Run's: the
    galaxy and the RUN block - the guest's nv_sfacts), else the record's as
    it came (a replay: the arrival's EVT_SYSREC carries the guest's)."""
    f = getattr(st, 'strand', None)
    if f is not None and nv.flags & NVF_FUEL:
        sy['sfacts'] = f(sy, node, here)
    return stranded(nv, sy.get('sfacts', 1))


def fuel_flags(st, sy):
    """RRSX_FUELF (13.3.2), cosmetic: RRFU_JLOW 1 - the jump tank under
    FUEL['jlow'] (27.5: the dearest lane); RRFU_SLOW 2 - the subspace
    tank short of the SELECTED jump, in an AREA (a station's too: it is
    still short; in a spool, a jump or a lane nothing is to be chosen)."""
    nv = NavView(st.nav)
    f = 0
    if nv.jfuel < _SH.FUEL['jlow']:       # (27.5) under the dearest lane
        f |= 1
    sel = opt(nv.sel)
    if nv.mode == NM_AREA and sel is not None and sel != opt(nv.here):
        _, run, _ = stop_point(sy, nv.P, sel)
        if _SH.sub_cost(run) > nv.sfuel:
            f |= 2
    return f


def fuel_inst(st, sy):
    """The fuel instruments NAV's FRAME writes over FLT's (13.3.2) with the
    tanks counting: (RRSX_JFUEL, RRSX_JCAP, RRSX_SFUEL, RRSX_FUELF) - lanes
    held, the tank, in UNITS (27.5), the subspace tank as 0..255, the LOW states."""
    nv = NavView(st.nav)
    return (nv.jfuel, nv.jcap,
            (nv.sfuel * 255) // nv.scap if nv.scap else 0, fuel_flags(st, sy))


def place_cost(st, sy, i):
    """The system map's list (17.12.1): POI i's subspace cost from here
    (sub_cost of its stop point's run), None for HERE."""
    nv = NavView(st.nav)
    if i == opt(nv.here):
        return None
    return _SH.sub_cost(stop_point(sy, nv.P, i)[1])


# (21.5) WHO HOLDS A PLACE, on the system map: the short scan's line under
# the name, HELD BY and the faction's name (POI byte 10: a station's owner,
# anything else its AREA's); NOBODY no line. The entry's own FACTION field
# is not shown after it. (The list's one-letter column, 2026-12-08, was
# withdrawn: "too busy to read, and I have no clue what it is trying to tell
# me" - the owner.)
def map_title(sy):
    """The system map's title (17.12.1.3): SYSTEM, the name, and the
    system's primary faction once - none for NOBODY."""
    f = sy.get('faction', 0)
    return 'SYSTEM ' + sy['name'] + (' - ' + FACTIONS[f] if 0 < f < len(FACTIONS) else '')


def map_held(sy, i):
    """The short scan's HELD BY line for POI i, or None (17.12.1.1, 21.5)."""
    f = sy['pois'][i].get('faction', 0)
    return 'HELD BY ' + FACTIONS[f] if 0 < f < len(FACTIONS) else None


MP_WORDS = ('MAKES', 'NEEDS', 'WANTS')        # (17.12.1.5) the PRICES page's groups


MP_SCAN, MP_SVC, MP_PRICE = 0, 1, 2            # (17.12.1.6) the short scan's pages
MS_SVCS = ('REPAIR', 'REARM', 'OUTFIT', 'MARKET')  # (17.12.1.6) OFFERS' words, in this order


def map_page_mark(name, page, cells, n=2):
    """(17.12.1.5, 17.12.1.6) The short scan's NAME line from cell 1: the
    name, then - a choice with more than one page (`n`) - the page's mark
    '<i/n>' (`page` its place, from 0) ending at the column's last cell
    (`cells` the column's); one page: the name alone."""
    if n < 2:
        return name
    return name.ljust(cells - 6) + '<%d/%d>' % (page + 1, n)


def _in_run(run):
    return run is not None and bytes(run[:2]) == b'RN'


def map_pages(run, sysb, i):
    """(17.12.1.6; the owner, 2026-12-13) The short scan's pages for POI i of
    HERE: a STATION (MP_SCAN, MP_SVC, MP_PRICE), a run's SETTLED planet
    (MP_SCAN, MP_PRICE) - its surface market has no services but its market
    - anything else (MP_SCAN,) - a page with nothing on it is no page."""
    import rrship as SH
    if sysb[16 + 16 * i + 5] == K_STATION:
        return (MP_SCAN, MP_SVC, MP_PRICE)
    if _in_run(run) and SH.settled_sys(run, sysb, i):
        return (MP_SCAN, MP_PRICE)
    return (MP_SCAN,)


def map_shown(pg, pages):
    """(17.12.1.6) The page shown: the one kept (nv_mpg) if the choice has
    it, else the scan - a player reading prices down the list keeps them
    wherever there are prices."""
    return pg if pg in pages else MP_SCAN


def map_turn(pg, pages, right):
    """(17.12.1.6) Right (`right`) or Left on the map: the next page the
    choice has after the one shown, or the one before, round -> the page
    kept (nv_mpg). One page: unchanged."""
    k = pages.index(map_shown(pg, pages))
    return pages[(k + (1 if right else -1)) % len(pages)]


def map_services(run, sysb, i):
    """(17.12.1.6; the owner, 2026-12-13: "we lost 'Fuel: Sub / Fuel: Sub +
    Jump' on the quickscan") The SERVICES page for station POI i of HERE
    (`run` the RUN block, None out of a run): [(word, text)], a field's
    shape. FUEL: the scan's own word (rrgal.FUEL_WORDS: JUMP + SUB while its
    jump-fuel stock - rrship.station_jamt - is past the lanes the run bought
    there, else SUB ONLY); OFFERS: what STN's record offers docked
    (rrship.station_rec: REPAIR, REARM, OUTFIT, MARKET in that order; the
    start station all, a YARD a market), two words a line (the longest pair
    13 cells, the 320-wide value's 14), the word '' on the second; none
    offered: NOTHING."""
    import rrgal as G_
    import rrship as SH
    node, home, sold = 0, None, 0
    if _in_run(run):
        node, home = run[G_.run_at('run_node')], run[G_.run_at('run_gal') + 1]
        at = G_.run_at('run_stns')
        sold = SH.fsold_get(bytes(run[at:at + SH.STNREC_BYTES]), node, i)
    st = SH._sys_station(sysb, i + 1, node, home)
    bits = (SH.SVC_REPAIR, SH.SVC_REARM, SH.SVC_OUTFIT, SH.SVC_MARKET)
    words = [w for w, b in zip(MS_SVCS, bits) if not st['svc'] & b] or ['NOTHING']
    return [('FUEL', G_.FUEL_WORDS[int(st['jamt'] > sold)])] + \
        [('' if k else 'OFFERS', ' '.join(words[k:k + 2])) for k in range(0, len(words), 2)]


def map_prices(run, sysb, i):
    """(17.12.1.5; the owner, 2026-12-13) The system map's PRICES page under
    the name for POI i of HERE (`sysb` RRST_SYS, `run` the RUN block, None
    out of a run): [(word, text)] - a field's shape, the word '' on a
    group's later lines - or [(None, text)], one line in the label's ink.
    A market station of the record's first three at its level (the tier's,
    moved by its faction's standing: rrmsn.price_level), a SETTLED planet's
    surface market at the tier's, as STN would show it docked now
    (rrship.here_market, here_surface): MAKES its MADE HERE / MADE NEARBY
    asks, NEEDS its NEEDED bids, WANTS its WANTED bids (a surface market's
    TRADES bid, its one want), a good a line in the goods' order, the name
    in ten cells and the price right in four (0: the name alone); MAKES
    NOTHING, WANTS NOTHING (no demand at all); NO MARKET; PRICES NOT KNOWN
    out of a run. HERE's prices are always known (21.15.1)."""
    import rrgal as G_
    import rrmsn as M_
    import rrship as SH
    if run is None or bytes(run[:2]) != b'RN':
        return [(None, 'PRICES NOT KNOWN')]
    level = SH.STN_NUM['level'][min(sysb[13], 7, SH.TIER_MAX)]
    q = 16 + 16 * i
    surf = False
    if sysb[q + 5] == K_STATION:
        f = sysb[q + 10]
        if 1 <= f <= 6:
            s = run[G_.run_at('run_msn') + M_.O_STAND + f - 1]
            level = M_.price_level(level, s - 256 if s & 0x80 else s)
        m = SH.here_market(run, sysb, i, level)
    elif SH.settled_sys(run, sysb, i):
        m, surf = SH.here_surface(run, sysb, i, level), True
    else:
        return [(None, 'NO MARKET')]
    if not any(d['role'] for d in m.values()):
        return [(None, 'NO MARKET')]
    names = [SH.ITEMS[it]['name'] for it in SH.TRADE_GOODS]
    match = ((lambda d: d['role'] in (SH.R_P, SH.R_R), 'ask'),
             (lambda d: d['role'] == SH.R_N, 'bid'),
             (lambda d: d['role'] == SH.R_D or (surf and d['role'] == SH.R_T), 'bid'))
    out, dem = [], 0
    for g, (ok, side) in enumerate(match):
        n = 0
        for gi, it in enumerate(SH.TRADE_GOODS):
            d = m[it]
            if not ok(d):
                continue
            p = d[side]
            out.append(('' if n else MP_WORDS[g], names[gi].ljust(10) + '%4d' % p if p else names[gi]))
            n += 1
        if g == 0 and not n:
            out.append((MP_WORDS[0], 'NOTHING'))
        dem += n if g else 0
    if not dem:
        out.append((MP_WORDS[2], 'NOTHING'))
    return out


def map_row_fuel(st, sy, i):
    """A run's system-map row's fuel (17.12.1, F1): None (out of a run, or
    HERE), else (the cost in two cells, right-aligned; SHORT - the tank short
    of it, a station's too since F2 (17.8.2): the row in the warning ink -
    you cannot make it there, and a J there drops out on the way)."""
    nv = NavView(st.nav)
    c = place_cost(st, sy, i) if nv.flags & NVF_FUEL else None
    if c is None:
        return None
    return '%2d' % c, c > nv.sfuel


def lane_arrive(st, sy, nv):
    """THE ARRIVAL out of a lane (REGULUS-SPEC 18.20): the record replaced
    IN PLACE by st.lane_sys; at the gate named '>' + the system left, the
    gate BEHIND (ARRIVE_HU), the nose on the sun; the sun the drop-out's
    pin (dest); the overlay off; the drop-out a jump's arrival's."""
    import rrgal
    old = sy['pois'][sy['light']]['name']
    recb = bytes(st.lane_sys)
    node = nv.lane                      # (27.7: the node arrived at)
    new = rrgal.parse_record(recb)
    st.lane_sys = None
    sy.clear()
    sy.update(new)
    pois = sy['pois']
    want = ('>' + old)[:8]
    gate = next(i for i, p in enumerate(pois) if p['kind'] == K_GATE and p['name'] == want)
    P = list(ppos(pois[gate]))
    nv.P = nv.P0 = nv.Ps = P
    lp = ppos(pois[sy['light']])
    d = unit14([lp[c] - P[c] for c in range(3)])
    W = rebase([st.WX, st.WY, st.WZ], d)
    st.WX, st.WY, st.WZ = W
    nv.here = gate
    local_object(st, pois[gate], gen=bool(sy.get('genver')))
    st.L = [0, 0, (-ARRIVE_HU) << 8]
    nv.dest = sy['light']
    nv.lane, nv.llen = 0xFF, 0
    nv.odds &= 0x7F                     # (RR_SIMVER 56, 20.16.1) THE TRACKER
    nv.flags = nv.flags & ~NVF_OVERLAY  # clears on leaving the system
    nv.mode = NM_DROP
    nv.timer = JT_DROP
    nv.charge = S.drive_timers(st.pstat)[2]
    nv.grace = 0
    return strand_test(st, sy, nv, node, gate)


def launch(st, sy, at):
    """LAUNCH from a dock (RR_SIMVER 22, REGULUS-SPEC 19.8, EVT_LAUNCH; the
    owed "dock's launch"): the ship at station POI `at`, the station
    LAUNCH_HU (1 km) dead BEHIND it, the nose turned along the line from the
    system's light through the station (outward; the current nose kept when
    the two coincide), at half its speed_max, in NM_AREA with the station
    HERE - no selection, no overlay, the drive charged. Nothing is drawn."""
    pois = sy['pois']
    nv = NavView(st.nav)
    p = pois[at]
    P = list(ppos(p))
    lp = ppos(pois[sy['light']])
    d = unit14([P[c] - lp[c] for c in range(3)])
    if d is not None:
        W = rebase([st.WX, st.WY, st.WZ], d)
        st.WX, st.WY, st.WZ = W
    nv.P = nv.P0 = nv.Ps = P
    local_object(st, p, gen=bool(sy.get('genver')))
    st.L = [0, 0, (-LAUNCH_HU) << 8]
    st.lrange = S.rlen(0, 0, LAUNCH_HU)
    st.pspeed = st.pstat.speed_max >> 1
    st.thold = 0
    nv.here = at
    nv.sel = nv.dest = nv.tbest = 0xFF
    nv.mode = NM_AREA
    nv.timer = nv.charge = 0
    nv.flags = nv.flags & ~(NVF_OVERLAY | NVF_CONTACT | NVF_OFFER | NVF_LONG)


def tab_skip(sy, cur, zd):
    """Tab: tab_next, past a POI that is here (no direction)."""
    n = len(sy['pois'])
    c = cur
    for _ in range(n):
        c = tab_next(sy, c)
        if c in zd:
            return c
    return cur


class _JumpView:
    """jump_step's view of the NAV block."""

    def __init__(self, nv):
        self.P0, self.Ps, self.t, self.n = nv.P0, nv.Ps, nv.jt, nv.jn
        self.grace, self.P, self.f, self.rolls = nv.grace, nv.P, 0, []
        self.odds = nv.odds

    def store(self, nv):
        nv.jt, nv.grace, nv.P = self.t, self.grace, self.P


def system_tick(st, sy, inp):
    """A SYSTEM or JUMP row's tick: NAV's, then FLT's with the word NAV
    hands it (rrsim.tick). -> (the word FLT flew by - what the recorder
    keeps - NavEv, FLT's events)"""
    out, ev = nav_tick(st, sy, inp)
    return out, ev, S.tick(st, out)


def spine_step(st, sy, word, cnt, log=None):
    """The spine's RRMB_STEP (and a frame's ticks): `cnt` ticks of a SYSTEM
    or JUMP row from ONE sampled word - a tick whose NAV substituted the
    word (RRSV_SETINP) leaves it for the next tick of the same step, as
    rr_inp does. -> [the words FLT flew by]; `log` gets (NavEv, FLT's events)"""
    out = []
    w = word
    for _ in range(cnt):
        w, ev, fev = system_tick(st, sy, w)
        out.append(w)
        if log is not None:
            log.append((ev, fev))
    return out


def _with_nav(sy, fn, *a, **k):
    """fn (rrsim.record or play) with every tick a SYSTEM row's: NAV's, then
    FLT's. A recording keeps the words FLT flew by, and nav_tick hands a
    recorded word back unchanged (step 9's rule), which this asserts."""
    orig = S.tick

    def t(st, inp):
        out, ev = nav_tick(st, sy, inp)
        assert out == inp, 'a recorded word NAV would change: %04X -> %04X' % (inp, out)
        return orig(st, out)
    S.tick = t
    hook = S.EVENT_HOOKS.get(S.EVT_LAUNCH)
    S.EVENT_HOOKS[S.EVT_LAUNCH] = lambda st, d: launch(st, sy, d[0]) if len(d) == 1 else None
    try:
        return fn(*a, **k)
    finally:
        S.tick = orig
        if hook is None:
            S.EVENT_HOOKS.pop(S.EVT_LAUNCH, None)
        else:
            S.EVENT_HOOKS[S.EVT_LAUNCH] = hook


def record_system(start, words, sy, player=0, events=None):
    """A SYSTEM flight's .RRC format 2 (17.14): rrsim.record over FLT's
    words, the system record after the start state. -> (bytes, final)"""
    return _with_nav(sy, S.record, start, words, scenario=player << 8 | 0xFF,
                     sysrec=record_bytes(sy), events=events)


def record_bytes(sy):
    """The record a SYSTEM flight's .RRC carries: KESTREL's system_bytes,
    a GENERATED system's (genver: SETUP's REGULUS, a seeded one) rrgal's,
    head and all - play_system regenerates it from that head (18.11)."""
    if sy.get('genver'):
        import rrgal
        return rrgal.system_bytes(sy)
    return system_bytes(sy)


def parley_jump(want, ticks=900, sy=None):
    """(RR_SIMVER 39, REGULUS-SPEC 20.8) A SYSTEM flight's recording through
    NAV's INTERCEPTION by a pirate row that can parley: KESTREL, the flight
    of seed 11 idle 40 ticks, then the first generator seed under which a J
    is intercepted by such a row and the chance (the seed's low byte under
    PARLEY_ODDS) comes out `want` - True: it parleys (holds, nothing fired),
    False: straight to the fight. -> (bytes, final, the seed)"""
    sy = sy or KESTREL
    st0 = new_flight(sy, seed=11)
    for _ in range(40):
        S.tick(st0, nav_tick(st0, sy, 0)[0])
    o = S.nvb()['SPAWN']
    nv0 = NavView(st0.nav)
    picks = [i for i in range(len(sy['pois'])) if i != opt(nv0.here)]
    for sd in range(1, 4000):
        st = S.unpack_start(S.pack_start(st0))
        st.seed = sd
        start = S.unpack_start(S.pack_start(st))
        pick = bytes([picks[sd % len(picks)]])      # (step 12's: the map's
        S.apply_event(st, S.EVT_SELECT, pick)       # choice, an EVENT)
        words, hit = [], None
        for k in range(ticks):
            out, ev = nav_tick(st, sy, 0x2000 if k == 0 else 0)
            S.tick(st, out)
            words.append(out)
            if hit is None and ev.event and ev.event[0] in ('arrive', 'intercept'):
                hit = ev.event[0]
                if hit != 'intercept':
                    break
                row = ev.event[2]               # (RR_SIMVER 42: the row's
                prof, fac = st.nav[o + 2], row_faction(row, sy)   # SLOT, before the ladder)
                if row[2] not in PARLEY.get(fac, ()) or bool(prof & S.SPAWN_PARLEY) != want:
                    hit = 'other'
                    break
        if hit == 'intercept':
            data, fin = record_system(start, words, sy, events={0: [(S.EVT_SELECT, pick)]})
            return data, fin, sd
    raise AssertionError('no seed gives a %s interception' % ('parley' if want else 'fight'))


def play_system(data, events=None):
    """Replays a SYSTEM flight's .RRC -> rrsim.play's (ok, message, final).
    KESTREL's record is this file's; a GENERATED one (head byte 9, GENVER,
    not 0: REGULUS-SPEC 18.11) is replayed from the record the file carries,
    by rrgal.play_generated, which also regenerates it from its head and
    refuses a record its own GENVER does not reproduce."""
    h = S.parse_rrc(data)
    rec = bytes(h['sysrec'])
    if rec == system_bytes(KESTREL):
        return _with_nav(KESTREL, S.play, data, events=events)
    if len(rec) >= 16 and rec[:2] == b'RS' and rec[9]:
        import rrgal
        return rrgal.play_generated(data, events=events)
    return False, 'a system record this file does not know', None


# QUICK SKIRMISH's END FIGHT - THE HOST TWIN OF A DEBUG BUILD'S ARM
# (REGULUS-SPEC 18.26.5.1's DEBUG note; RRDBG_ENDSKIRM;
# docs/plans/completed/REGULUS-END-FIGHTS-PLAN.md 1). Kept with the knob, on its flag for balancing rounds. A debug build's END
# FIGHT moves the simulation twice where no recording can see it, so
# play_system diverges in its first 256 ticks on every one of them:
#   1 NAV's nv_dend spawns the END step's ship on the first flying tick, off
#     a request SHL left in RRSN_SYSSEED - the scenario packet, which the
#     .RRC does not carry (the request: endskirm_play's card and fight)
#   2 an ALL sequence's fight WON, SHL's sh_dchain clears the frozen result
#     and fills the SHIELD and ENERGY between ticks (no EVENT records it) and
#     asks NAV for the next fight, which the next tick spawns. WHEN it does is
#     SHL's frame, not a tick: 0 to a few frozen ticks run first (the owner's
#     recordings: 0, then 1), so the replay SEARCHES it per chain against the
#     checkpoints, up to ENDSK_DELAY_MAX
# Neither touches a real END mission (ne_fire's spawn, no chaining).
ENDSK_DELAY_MAX = 8     # (the red arm: 0, no search - a chain late by a tick diverges)


def endskirm_fights():
    """-> per pilot card (rrenc.R_PILOTS), in route order, (ship, sfac) of its
    END set's fight steps - what rrenc.py endskirm emits out of the built
    pack (rrenc --selfcheck holds the two equal)."""
    import rrenc
    return [[(x['ship'], x['sfac']) for x in sd['msns'][0]['steps'] if x.get('ship')]
            for sd in rrenc.PILOT_SETS]


class EndSkirm(object):
    """The debug arm on the host: `card` the pilot (0..5), `fight` 0 ALL
    (the pilot's fights one after another) or 1..3 one of them; `delays` the
    frozen ticks each chain waits (missing: 0). tick() is NAV's tick, then
    FLT's, with nv_dend before and sh_dchain between; .chains the tick
    count at each WON that chained."""

    def __init__(self, sy, card, fight=0, delays=()):
        fs = endskirm_fights()[card]
        self.sy, self.fs = sy, fs
        self.req = fight - 1 if fight else 0
        self.left = 0 if fight else len(fs) - 1
        self.delays, self.chains, self.won_at, self.n = list(delays), [], None, 0

    def spawn(self, st, k):
        """nv_dend: si_fight with SI_FAC the record's faction - the node's
        tier, a fighter's profile (0), ENEMY_HU dead ahead, the faction's
        pilot - the record's hull in the ship byte"""
        ship, sfac = self.fs[k]
        f = sfac & 15
        S.spawn_record(st, ship, 0, (0, 0, ENEMY_HU), f, min(self.sy.get('tier', 0), S.TIER_MAX),
                       pilot_for(f, st.seed))

    def tick(self, st, inp, flt):
        if self.won_at is not None:
            d = self.delays[len(self.chains) - 1] if len(self.delays) >= len(self.chains) else 0
            if self.n >= self.won_at + d:       # sh_dchain
                self.won_at = None
                self.left -= 1
                st.result = S.RES_NONE  # (the refill is the guest's; a shield
                st.pshield, st.penergy = st.pstat.shield_max, st.pstat.energy_max
                #   that recharges to full before the next checkpoint hides it)
                self.req = self.next
        if self.req is not None:                # nv_dend (once a request)
            self.spawn(st, self.req)
            self.next, self.req = self.req + 1, None
        out, ev = nav_tick(st, self.sy, inp)
        r = flt(st, out)
        self.n += 1
        if self.won_at is None and self.left and st.result == S.RES_WON:
            self.won_at = self.n
            self.chains.append(self.n)
        return out, r


def _with_endskirm(es, fn, *a, **k):
    """fn (rrsim.record or play) with every tick es.tick (_with_nav's
    shape)."""
    orig = S.tick
    S.tick = lambda st, inp: es.tick(st, inp, orig)[1]
    hook = S.EVENT_HOOKS.get(S.EVT_LAUNCH)
    S.EVENT_HOOKS[S.EVT_LAUNCH] = lambda st, d: launch(st, es.sy, d[0]) if len(d) == 1 else None
    try:
        return fn(*a, **k)
    finally:
        S.tick = orig
        if hook is None:
            S.EVENT_HOOKS.pop(S.EVT_LAUNCH, None)
        else:
            S.EVENT_HOOKS[S.EVT_LAUNCH] = hook


def endskirm_play(data, card, fight=0):
    """Replays a debug build's END FIGHT .RRC (the request given: `card`,
    `fight` as EndSkirm's) -> (ok, message, final, chain delays). A chain's
    delay is searched: on a divergence in the window after a chain, that
    chain's delay is raised by one and the flight replayed, up to
    ENDSK_DELAY_MAX."""
    import re
    import rrgal
    h = S.parse_rrc(data)
    sy = rrgal.parse_record(bytes(h['sysrec']))
    delays = []
    while True:
        es = EndSkirm(sy, card, fight, delays)
        ok, msg, st = _with_endskirm(es, S.play, data)
        if ok:
            return True, msg, st, delays
        m = re.search(r'ticks (\d+)\.\.(\d+)', msg)
        if not m:
            return False, msg, st, delays
        k = max([i for i, t in enumerate(es.chains) if t <= int(m.group(2))], default=None)
        if k is None:
            return False, msg, st, delays
        delays = (delays + [0] * (k + 1))[:k + 1]
        if delays[k] >= ENDSK_DELAY_MAX:
            return False, msg, st, delays
        delays[k] += 1


def endskirm_find(data):
    """Which END FIGHT a debug build's .RRC flew: every pilot, ALL then each
    single fight -> (card, fight, ok, message, final, delays) of the first
    that replays, else (None, None, False, the last message, None, [])"""
    msg = ''
    for card in range(len(endskirm_fights())):
        for fight in range(len(endskirm_fights()[card]) + 1):
            ok, msg, st, dl = endskirm_play(data, card, fight)
            if ok:
                return card, fight, True, msg, st, dl
    return None, None, False, msg, None, []


def endskirm_check():
    """The twin's check (rrnav --selfcheck): a host-made debug END FIGHT -
    SETUP's REGULUS, a grade-3 KITE, ODA's ALL (her first fight, a JALOPY,
    won by rrsim's ttk pilot, then 400 ticks of her second), the chain one
    frozen tick late - recorded, then replayed by endskirm_play, which must
    find the delay [1] and replay it whole. RED ARMS: play_system (no twin)
    diverges in ticks 0..255; no search (ENDSK_DELAY_MAX 0: every chain on
    the tick after its win) diverges after the win. -> the ticks recorded"""
    global ENDSK_DELAY_MAX
    import rrgal
    import rrenc
    card = rrenc.R_PILOTS.index('ODA')
    sy = rrgal.generate(rrgal.regulus_context(0x1234))
    st = S.new_system('kite', 7, kind=0, nav=nav_skirm(sy, 7), ptier=3)
    st.flags |= S.SF_SKIRM
    start = S.unpack_start(S.pack_start(st))
    es = EndSkirm(sy, card, 0, [1])
    bot = S.ttk_pilot()
    words, after = [], None
    while len(words) < 12000 and (after is None or len(words) < after + 400):
        w = S.ttk_input(st, 'ENGAGE', bot)
        w, _ = es.tick(st, w, S.tick)
        words.append(w)
        if es.chains and after is None:
            after = len(words)
    assert es.chains and st.flags & S.SF_ENEMY, ('the first END fight was not won', len(words))
    data, _ = _with_endskirm(EndSkirm(sy, card, 0, [1]), S.record, start, words, scenario=0xFF,
                             sysrec=rrgal.system_bytes(sy))
    ok, msg, _, dl = endskirm_play(data, card)
    assert ok and dl == [1], ('the END FIGHT twin', msg, dl)
    assert endskirm_find(data)[:3] == (card, 0, True), 'endskirm_find'
    ok, msg, _ = play_system(data)
    assert not ok and 'ticks 0..255' in msg, ('RED ARM: replayed without the twin', msg)
    keep, ENDSK_DELAY_MAX = ENDSK_DELAY_MAX, 0
    try:
        ok, msg, _, dl = endskirm_play(data, card)
    finally:
        ENDSK_DELAY_MAX = keep
    assert not ok and 'ticks' in msg, ('RED ARM: the chain\'s delay not searched, replayed', msg, dl)
    return len(words)


def new_flight(sy, player='CORSAIR', seed=1):    # (SETUP's default class, RR_SIMVER 23)
    """A SYSTEM flight's start as the guest's setup tick leaves it: NAV's
    block (nav_init) and rrsim.new_system's simulation, its station the
    first CL_LOCAL POI's. FLT's setup puts a PLAIN station there (rrflt's
    FK_STATION | FMDL_STATION) whatever HERE is: HERE's own kind and model
    are nv_lfirst's, the first tick's (first_local) - KESTREL's HIGHDOCK was
    a plain station, so the two never parted until LASTPORT (model 22)."""
    nav = nav_init(sy)
    st = S.new_system(player, seed, kind=S.K_STATION, model=S.MDL_STATION,
                      nav=nav)
    return st


# --- THE FRAME (17.9): what NAV writes into the packet. COSMETIC (no
# state), but exact, so a host checks the guest's packet byte for byte.

INK_MARKS = {MK_SQUARE: None, MK_SELECT: None, MK_EDGE: None, MK_GLARE: None}


def mark_ink(style):
    return INK_SEL if style in (MK_SELECT, MK_EDGE) else INK_GLARE if style == MK_GLARE else INK_MARK


def guest_geom(fmt):
    """The view R3D projects in (rrgeom.inc by RRG_FMT): NAV's squares sit
    where R3D draws a disc."""
    return T.ADAPTERS[{1: 'herc', 2: 'cga', 4: 'planar16'}[fmt]]


def nav_marks(st, sy, g):
    """The marker list of a SYSTEM frame (the overlay in effect, AREA or
    SPOOL): markers() over the displayed directions, the area's items for
    the sizes. -> [(x, y, half, style, poi)] or [] (no overlay)"""
    nv = NavView(st.nav)
    f = nv.flags
    if not f & NVF_OVERLAY or f & NVF_CONTACT or nv.mode not in (NM_AREA, NM_SPOOL):
        return []
    its = nv.items()
    dirs = poi_dirs(sy, nv.P, its)
    dd = {i: d for i, d in enumerate(dirs) if d is not None}
    area = dict(items=[dict(i=it['i'], t=it['t']) for it in its])
    return markers(sy, dd, [st.WX, st.WY, st.WZ], g, opt(nv.sel), area)


def jump_tan(nv, i, t):
    """THE DESTINATION GROWS, IT DOES NOT POP (17.8.7, the owner 2026-12-20:
    "when I am in an area near a planet and jump to that planet it pops
    bigger"). t: the tangent the jump draws POI i at (disp_tan, near). An area
    draws a body that is not its pinned one under the AREA ceiling (a planet
    520, a sun 170), the jump under the NEAR one (1,024, 300), so a large
    destination doubled on the jump's first frame. Over the jump's first
    JRAMP ticks the drawn tangent is blended from its kept item's (the size
    the area drew it at) to t along the ease: t0 + ((t - t0) EASE[jt << 2]
    >> 16). Not an item, not larger, past JRAMP, or not a JUMP: t. Monotone
    (t never falls in a jump, the ease never falls); cosmetic."""
    if nv.mode != NM_JUMP or nv.jt >= JRAMP:
        return t
    for it in nv.items():
        if it['i'] == i:
            if t <= it['t']:
                return t
            return it['t'] + (((t - it['t']) * EASE[nv.jt << JRAMP_SH]) >> 16)
    return t


def drop_pin(sy, nv):
    """THE DROP-OUT's PINNED (and near) body: here when it is a body (an
    arrival), else - an abort, an interception - the destination when it is
    one (N6: the jump drew it, so it stays where the jump drew it), else
    None."""
    for i in (opt(nv.here), opt(nv.dest)):
        if i is not None and is_body(sy['pois'][i]):
            return i
    return None


def jump_dir(nv, i, d_true):
    """THE DIRECTION A JUMP SHOWS POI i AT (N6, the owner: "keeping the box,
    and the background art, in place - and just actually ending up at the new
    place - is fine"): its item's in the area the jump left, when it was one
    (that area stays the block's until the drop-out publishes the next), else
    d_true. The spool draws it at the same (the area's displayed direction),
    the arrival's area PINS it there (make_area's pin_d), so nothing on the
    glass moves at either end; the place you end up is the real one."""
    for it in nv.items():
        if it['i'] == i:
            return [it['d0'], it['d1'], it['d2']]
    return d_true


MARK_LINE = True        # (17.8.6; the red arms' switch: off, the mark at
                        # jump_dir's true direction from P, the rule before)


def jump_mark_dir(nv, i, d_true):
    """THE DIRECTION A JUMP SHOWS ITS DESTINATION'S MARK AT (REGULUS-SPEC
    17.8.6, the owner 2026-12-16: "the square jump target is jittering all
    around the screen"; NAV's nv_jmdir, the scanner's dot reading it after): a kept
    item's, as jump_dir; else the jump's LINE, unit14(Ps - P0) - P is on it
    to within the su it is rounded to, so the line IS the destination's
    direction, steady, where the true one from P (that rounding against a
    range falling to nothing at a station, a beacon or a gate) dances over
    the jump's last ticks; no line (P0 = Ps): d_true. Display only: the
    simulation's pin is jump_dir's."""
    d = jump_dir(nv, i, None)
    if d is not None:
        return d
    if MARK_LINE:
        dl = unit14([nv.Ps[c] - nv.P0[c] for c in range(3)])
        if dl is not None:
            return dl
    return d_true


def nav_pick(st, sy):
    """The area's backdrop a SYSTEM frame shows (pick(): the item furthest
    ahead, inside FA_ZMIN) -> an item dict or None. In a drop-out none."""
    nv = NavView(st.nav)
    if nv.mode == NM_DROP:
        return None
    W = [st.WX, st.WY, st.WZ]
    best = None
    for it in nv.items():
        z = view_z(W, [it['d0'], it['d1'], it['d2']])
        if best is None or z > best[0]:
            best = (z, it)
    return best[1] if best and best[0] >= FA_ZMIN else None


def sel_text(sy, P, i):
    """The message line for selection i (17.6): name, the kind in three
    letters, the range in thousands of km (su / 10), and '!' or '!!' for
    the danger of the zone it lies in (over 24, over 64). <= 19 cells."""
    p = sy['pois'][i]
    v = [ppos(p)[c] - P[c] for c in range(3)]
    L = isqrt32(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    dz = zone_of(sy, (p['x'], p['y']))[1]
    s = '%s %s %dK%s' % (p['name'].rstrip(), KIND3[p['kind']], min(L // 10, 9999),
                         '!!' if dz > 64 else '!' if dz > 24 else '')
    return s[:19]


KIND3 = ['---', 'SUN', 'PLN', 'NEB', 'STN', 'GAT', 'BLT', 'BCN', 'WRK', 'CMT']

NV_STREAK_T = {'2bpp': 600, '1bpp': 840, 'planar16': 950}
#                         a jump's dust is STREAKS while the destination's disc
#                         is under this tangent, then DOTS - BY ADAPTER (N6, the
#                         renderer's measurement of 2026-12-06: the largest
#                         values that keep the jump inside its frame budget;
#                         256 everywhere before)
NV_JDUST = 12           # a jump's particles


def eye_dir(p, E):
    """THE EYE LINE a planet's PHASE is taken along (17.9, 2026-12-06): the
    unit vector from E (su) to POI p, or None. E is the player's P - in a
    JUMP, for its destination, the stop point Ps (eye_at), so the phase a jump shows is the one its
    arrival will (P lands on Ps there; one tick before it is still a su or
    two off, which at a near planet moved the phase by 2). An abort or an
    interception drops out short of Ps: the phase settles once, there."""
    return unit14([p['x'] - E[0], p['y'] - E[1], (p['z'] << ZSH) - E[2]])


def eye_at(nv, i):
    """Where POI i's phase is seen from (eye_dir): the jump's stop point for
    the DESTINATION while NAV is in a jump, else P - the planet being left
    at a departure keeps the phase it had (NAV's mode is JUMP a frame before
    the row is)."""
    return nv.Ps if nv.mode == NM_JUMP and i == nv.dest else nv.P


def night_vec(L, v, s):
    """THE NIGHT ON THE GLASS (REGULUS-SPEC 17.9, 2026-12-07): rrsim's
    night_vec, with v the TRUE eye line in view space (the phase's, so the
    night holds across an arrival as the phase does - the displayed
    direction is nudged and pinned) and s = light . eye (the phase's dot).
    Four IMULs."""
    C(mul=4, mem=8, alu=12)
    return S.night_vec(L, v, s)


def bd_fields(sy, poi, d, t, W, light, d_true=None):
    """THE BACKDROP NAV writes (17.9; rrnav.asm nv_bdw): POI `poi` along
    world direction d at drawn tangent t; `light` the light's entry in the
    frame's table (None: none to have); d_true the POI's TRUE direction
    from the player (the frame's table; None: d). -> {offset in RRSC_BD:
    bytes}"""
    import struct
    p = sy['pois'][poi]
    ink = T.ink(T.MAT[p['mat']], p['shade']) if p['kind'] in BODIES else p['model']
    v = to_view(W, d)
    out = {}
    if p['kind'] == K_NEBULA:
        a = min(range(3), key=lambda i: abs(d[i]))
        e = [16384 if i == a else 0 for i in range(3)]
        U = unit14(cross14(e, d))
        V = cross14(d, U)
        Uv, Vv = to_view(W, U), to_view(W, V)
        out[0] = bytes([3, len(S.NEB_BLOBS[0])])
        for k, (ush, vsh, r, mat, shade) in enumerate(S.NEB_BLOBS[0]):
            b = list(v)
            for sh, vec in ((ush, Uv), (vsh, Vv)):
                if sh & 0x7F:
                    for c in range(3):
                        e_ = vec[c] >> (sh & 0x7F)
                        b[c] = b[c] - e_ if sh & 0x80 else b[c] + e_
            out[8 + 10 * k] = struct.pack('<hhhHB', *b, r, S.MAT_IDS[mat] * 8 + shade)
        return out
    form = form_kind(p)
    if form and p['kind'] == K_SUN:
        t <<= 1                     # (a star's form: at its flare)
    out[0] = bytes([form or (1 if p['kind'] == K_SUN else 2), 1])
    out[8] = struct.pack('<hhhHB', *v, t, ink)
    if p['kind'] == K_PLANET or form:
        nx, ny, ph = 57, 95, 0
        # THE LIGHT AT THE PLANET (2026-12-06, the owner: "pick a method and
        # keep them from flashing between phases"): the light's direction
        # FROM THE PLANET'S OWN PLACE, not from the player - one vector a
        # planet, the same in a jump, a drop-out, an area and a viewfinder,
        # so nothing the nudge or the player's motion does moves the phase
        # or the terminator. `light` (the frame's table) now says only
        # whether there is a light to have (None: none). (It is also the
        # correct one: a phase is the sun-planet-eye angle.)
        if light is not None:
            lp = sy['pois'][sy['light']]
            light = unit14([lp['x'] - p['x'], lp['y'] - p['y'],
                            (lp['z'] << ZSH) - (p['z'] << ZSH)])
        if light is None and form:  # a FORM with no light at it (none, or it
            light = [0, 0, 16384]   # IS the light): the system's pole turns it
        if light is not None:
            dp = d_true if d_true is not None else d    # (the TRUE eye line:
            s = dot14(light, dp)                        # the same at the last
            ph = max(-127, min(127, -((s * 127) >> 14)))    # jump tick, the
            # drop-out and the area - the displayed one is nudged and pinned,
            # and moves at the arrival)
            L = to_player(W, light)
            ax, ay = night_vec(L, to_view(W, dp), s)
            if abs(ax) + abs(ay) >= 8:
                nx, ny = max(-127, min(127, ax)), max(-127, min(127, ay))
        out[2] = struct.pack('<bbBb', nx, ny, form_var(p) if form else T.ink(T.MAT['night'], 1), ph)
    return out


def galaxy_dir(code):
    """THE DECORATION's world direction (17.1.3) from the sun's aux byte:
    0 none -> None; else GAL_EL off the plane (bit 5: below) at azimuth
    bits 0-4 (1/32 turn). NAV's nv_galt is the 32 (x, y) rows."""
    if not code & 0x80:
        return None
    cg, sg = cos10(GAL_EL), sin10(GAL_EL)
    a = (code & 31) << 5
    ca, sa = (cos10(a), sin10(a)) if a <= 512 else (cos10(1024 - a), -sin10(1024 - a))
    return [(cg * ca) >> 14, (cg * sa) >> 14, -sg if code & 0x20 else sg]


GAL_ANG = 2 * CONE10 + atan10(T_GAL)    # the rule's part that is the galaxy's


def galaxy_fields(sy, nv, W):
    """17.1.3: the decoration's backdrop for an area frame whose pick found
    no item (nav_packet) -> {offset: bytes} or None: in view (FA_ZMIN) and
    apart from every kept item by the area's rule."""
    import struct
    if sy['pois'][0]['kind'] != K_SUN:
        return None
    g = galaxy_dir(sy['pois'][0].get('aux', 0))
    if g is None or view_z(W, g) < FA_ZMIN:
        return None
    for it in nv.items():
        nd = GAL_ANG + rule_angle(sy['pois'][it['i']]['kind'], it['t'])
        if nd > 512 or dot14(g, [it['d0'], it['d1'], it['d2']]) > cos10(nd):
            return None
    v = to_view(W, g)
    light = [0, 0, 16384]
    s = dot14(light, g)
    ph = max(-127, min(127, -((s * 127) >> 14)))
    nx, ny = 57, 95
    ax, ay = night_vec(to_player(W, light), v, s)
    if abs(ax) + abs(ay) >= 8:
        nx, ny = max(-127, min(127, ax)), max(-127, min(127, ay))
    return {0: bytes([FORM_GALAXY, 1]), 8: struct.pack('<hhhHB', *v, T_GAL, 0),
            2: struct.pack('<bbBb', nx, ny, 0, ph)}


def arrived_full(st, poi):
    """THE SUBJECT IS DRAWN FULL (REGULUS-SPEC 11.7.2; rrnav.asm nv_full): a
    frame's backdrop of POI `poi` drops FAST BACKDROPS (the packet's
    RRSF_FACET cleared, whatever the option) when `poi` is the SUBJECT - HERE,
    the body arrived at, else (here FFh: a jump, its drop-out, the open space
    an abort or an interception left) the DESTINATION, the body the jump
    zooms in on - and no enemy is present. Every other body, the galaxy and
    any frame with an enemy keep the option's form. -> bool"""
    nv = NavView(st.nav)
    subj = opt(nv.here)
    if subj is None:
        subj = opt(nv.dest)
    return poi is not None and poi == subj and not st.flags & S.SF_ENEMY


def nav_packet(st, sy, g, row, tables=None, held=None):
    """THE FRAME'S PACKET as NAV writes it (rrnav.asm nv_fsys, nv_fjump):
    row 'system' - the backdrop of the area's pick into a packet FLT left
    without one, and the marker list with the overlay in effect (AREA,
    SPOOL); row 'jump' - the destination's disc (its TRUE sky, near) once it
    is one, the glare marks (the destination's mark while it is not a disc),
    streaks while its tangent is under NV_STREAK_T. N6: the destination at
    jump_dir; in a DROP-OUT at a body that body's disc as the jump drew it
    (`tables`). full: the backdrop is the SUBJECT's (here, else the
    destination) out of contact, so its packet has RRSF_FACET cleared
    (arrived_full, 11.7.2). `tables` (jump, drop-out): the
    frame's direction table, [d or None] a POI - the tick's round robin of
    true skies (cosmetic, read off the guest). -> dict(bd={off: bytes} or
    None, marks=[...] (navx_markers' rows) or None, streak)"""
    nv = NavView(st.nav)
    W = [st.WX, st.WY, st.WZ]
    out = dict(bd=None, marks=None, streak=0, full=False)
    if row == 'system':
        dirs = poi_dirs(sy, nv.P, nv.items())
        it = nav_pick(st, sy)
        if held is not None and nv.mode != NM_DROP and form_kind(sy['pois'][held[0]]):
            # A HELD PLACE (REGULUS-SPEC 23.4.3; `held` = (POI, its world
            # direction - the nose at the fire): its FORM the backdrop the
            # whole time, at the area's ceiling (a ship is here: FAST stands).
            # A place with no form: the area's pick (HERE is on no sphere, so
            # 23.4.3's map square is not drawn)
            h, d = held
            out['bd'] = bd_fields(sy, h, list(d), T_PLANET_AREA, W, dirs[sy['light']],
                                  eye_dir(sy['pois'][h], nv.P))
            out['full'] = arrived_full(st, h)
        elif it is not None:
            out['bd'] = bd_fields(sy, it['i'], [it['d0'], it['d1'], it['d2']], it['t'], W,
                                  dirs[sy['light']], eye_dir(sy['pois'][it['i']], eye_at(nv, it['i'])))
            out['full'] = arrived_full(st, it['i'])
        elif nv.mode != NM_DROP:    # no item in view: the DECORATION (17.1.3)
            out['bd'] = galaxy_fields(sy, nv, W)
        h = drop_pin(sy, nv)        # A DROP-OUT (N6): its pinned body's disc as the
        if nv.mode == NM_DROP and h is not None and tables is not None:    # jump drew
            e = tables[h]           # it (its true sky, near) - no frame without it
            p = sy['pois'][h]
            if e is not None and is_body(p):
                t = disp_tan(p['kind'], e[1], True)
                if p['kind'] != K_PLANET or t >= T_GLARE:
                    lt = tables[sy['light']]
                    out['bd'] = bd_fields(sy, h, jump_dir(nv, h, e[0]), t, W,
                                          lt[0] if lt else None, eye_dir(p, eye_at(nv, h)))
                    out['full'] = arrived_full(st, h)
        f = nv.flags
        if f & NVF_OVERLAY and not f & NVF_CONTACT and nv.mode in (NM_AREA, NM_SPOOL):
            out['marks'] = navx_markers(nav_marks(st, sy, g))
        out['big'] = big_level(st, g)
        if out['big'] and out['marks'] is None:
            out['marks'] = []
        # A PLANET NAV wrote carries RRSF_NAVX whatever the overlay (2026-12-06):
        # its PHASE is read only under the flag, so a drop-out's packet (and an
        # area's with the overlay off) drew the half disc - the owner's "flash
        # half phase" between the jump's and the area's
        if out['bd'] is not None and out['bd'][0][0] == 2 and out['marks'] is None:
            out['marks'] = []
        return out
    if row == 'lane':                   # THE TUNNEL (G6, 18.20): rrgal's
        import rrgal
        out['marks'] = rrgal.lane_packet(nv.jt, nv.jn, g)
        return out
    dest = nv.dest
    sel, skip = dest, None
    out['streak'] = RRSNXF_STREAK
    e = tables[dest]
    if e is not None and is_body(sy['pois'][dest]):
        p = sy['pois'][dest]
        t = disp_tan(p['kind'], e[1], True)
        if p['kind'] != K_PLANET or t >= T_GLARE:
            t = jump_tan(nv, dest, t)   # (17.8.7: grown from the area's size)
            if t >= NV_STREAK_T[g['fmt']]:
                out['streak'] = 0
            sel, skip = None, dest
            lt = tables[sy['light']]
            out['bd'] = bd_fields(sy, dest, jump_dir(nv, dest, e[0]), t, W,
                                  lt[0] if lt else None, eye_dir(p, eye_at(nv, dest)))
            out['full'] = arrived_full(st, dest)
    dd = {i: e[0] for i, e in enumerate(tables) if e is not None and i != skip}
    if dest in dd:
        dd[dest] = jump_mark_dir(nv, dest, dd[dest])
    out['marks'] = navx_markers(markers(sy, dd, W, g, sel, None, style=MK_GLARE))
    return out


RRSNXF_STREAK = 1
BIG_G = {'1bpp': 4, '2bpp': 4, 'planar16': 8}   # the dock's growth, g/32: x1.125
#   on CGA and Hercules, x1.25 on the planar card (N3's measured fit, 17.9.1)


def big_level(st, g):
    """THE LOCAL OBJECT CLOSE UP: no enemy and inside DOCK_HU, object 1's
    level ORed with RRSOL_BIG | gr << 2, gr = gmax (DOCK_HU - lrange) /
    DOCK_HU (0: none). -> the bits, or 0. Never a RING (LB_RING, the
    lanegate): it is flown THROUGH, in true perspective (RRSOL_PERSP,
    REGULUS-SPEC 11.3.3), and a BIG ring froze its size and popped"""
    if st.flags & S.SF_ENEMY or not st.lkind or st.lrange >= DOCK_HU or st.lbump & S.LB_RING:
        return 0
    gr = BIG_G[g['fmt']] * (DOCK_HU - st.lrange) // DOCK_HU
    return 0x80 | gr << 2 if gr else 0


def emit_tick():
    """The tick's and the frame's constants and tables for rrnav.asm (emit):
    written here once, never copied into the source."""
    import struct
    L = ['; --- the tick (nav_tick) and the frame (Wave N4)']
    eq = [('NVF_OVERLAY', NVF_OVERLAY), ('NVF_CONTACT', NVF_CONTACT), ('NVF_OFFER', NVF_OFFER),
          ('NVF_LONG', NVF_LONG), ('NVF_START', NVF_START), ('NVF_TAB', NVF_TAB),
          ('NM_AREA', NM_AREA), ('NM_SPOOL', NM_SPOOL), ('NM_JUMP', NM_JUMP), ('NM_DROP', NM_DROP),
          ('NM_LANE', NM_LANE), ('NV_ARRIVE_HUN', (-ARRIVE_HU) & 0xFFFF),
          ('NV_KEYS', NV_KEYS), ('NVKY_TAB', K_TAB), ('NVKY_NAV', K_NAV), ('NVKY_JUMP', K_JUMP),
          ('NVKY_ACT', K_ACT), ('NV_HERE_Z', HERE_Z & 0xFFFF), ('NV_INTURN', IN_TURN),
          ('NV_INKEEP', IN_KEEP), ('NVRF_NODEST', RF_NODEST), ('NVRF_JAMMED', RF_JAMMED),
          ('NVRF_CHARGING', RF_CHARGING), ('NVRF_THERE', RF_THERE), ('NVRF_OFFLINE', RF_OFFLINE),
          ('NVRF_SKIM', RF_SKIM), ('NVRF_NOREPLY', RF_NOREPLY),
          ('NVRF_CONTACT', RF_CONTACT), ('NVRF_TAKEN', RF_TAKEN),
          ('NVRF_HOLDFULL', RF_HOLDFULL), ('NVRF_BREACH', RF_BREACH),
          ('NVRF_SALVAGED', RF_SALVAGED), ('NVRF_NOSALV', RF_NOSALV), ('NVRF_MINED', RF_MINED), ('NVRF_SCANJAM', RF_SCANJAM),
          ('NVRF_LOST', RF_LOST), ('NVRF_SFAST', RF_SFAST), ('NVRF_SFAR', RF_SFAR), ('NVRF_SENEMY', RF_SENEMY), ('NV_NOTEBT', NOTE_BREACH_T), ('NV_NOTELT', NOTE_LOST_T),
          ('NV_IA_SALVAGE', IA_SALVAGE), ('NV_IA_SCAN', IA_SCAN),
          ('NVRF_NOJFUEL', RF_NOJFUEL),
          ('NVRF_NOSFUEL', RF_NOSFUEL), ('NVRF_SDRY', RF_SDRY), ('NVF_FUEL', NVF_FUEL),
          ('NVRF_GAS', RF_GAS), ('NVRF_BEACON', RF_BEACON), ('NVRF_TANKER', RF_TANKER),
          ('NVRF_PFUEL', RF_PFUEL), ('NVRF_TFULL', RF_TFULL), ('NVRF_ADRIFT', RF_ADRIFT), ('NVFE_BEACON', FE_BEACON), ('NVFE_TANKER', FE_TANKER),
          ('NVFE_TANKED', FE_TANKED), ('NVFE_PIRATE', FE_PIRATE), ('NVFE_ADRIFT', FE_ADRIFT), ('NVFE_GAS', FE_GAS),
          ('NVK_TANKER', K_TANKER), ('NV_NOTE_BEACON', NOTE_BEACON), ('NV_NOTE_DTANK', NOTE_DTANK),
          ('NV_FDRIFT_T', _SH.FUEL['drift_tier']), ('NV_FGAS', _SH.FUEL['gas']),
          ('NV_FTANKER', _SH.FUEL['tanker']), ('NV_FTANKER_T', _SH.FUEL['tanker_tier']),
          ('NV_TANKER_T', _SH.FUEL['tanker_t']), ('NV_TANKER_MDL', _SH.FUEL['tanker_mdl']),
          ('NV_TANKER_BUMP', S.local_bump(K_TANKER, _SH.FUEL['tanker_mdl'])),
          ('NV_PFUEL', _SH.FUEL['pfuel']), ('NV_PFUEL_N', _SH.FUEL['pfuel_n']),
          ('NV_PIRFAC', _SH.FUEL['pirate_row'][1]), ('NV_PIRSLOT', _SH.FUEL['pirate_row'][2]),
          ('NV_PIRPROF', _SH.FUEL['pirate_row'][3]), ('NV_IA_DOCK', IA_DOCK),
          ('NVF_STRAND', NVF_STRAND), ('NV_JREF', _SH.FUEL['jref']), ('NV_JHOME', _SH.FUEL['jhome']),
          ('NV_JMAX', _SH.FUEL['jmax']), ('NV_JLO', _SH.FUEL['jamt_lo']), ('NV_JLOW', _SH.FUEL['jlow']),
          ('NV_PRICEJ', _SH.FUEL['price_j']), ('NV_SFUNVIS', _SH.SF_UNVIS), ('NV_REPBAR', __import__('rrmsn').REP_BAR & 0xFF),
          ('NV_SUB_SH', _SH.FUEL['sub_sh']), ('NV_SUB_ADD', _SH.FUEL['sub_add']),
          ('NV_NCLASS', _SH.CLASS_N), ('NV_MREFINERY', __import__('rrgal').M_REFINERY),
          ('NV_FPIRATE', _SH.STN_NUM['pirate']),
          ('NV_CONE10', CONE10), ('NV_FA_ZMIN', FA_ZMIN), ('NV_ZMIN', R.Z_MIN),
          ('NV_MDLMAX', MDL_MAX), ('NV_MDLLATE', MDL_LATE), ('NV_MDLLAST', MDL_LAST), ('NV_LRANGE0', S.rlen(0, 0, ARRIVE_HU)),
          ('NV_LAUNCH_HUN', (-LAUNCH_HU) & 0xFFFF), ('NV_LRANGEL', S.rlen(0, 0, LAUNCH_HU)),
          ('NV_MAXPOI', MAX_POI), ('NV_ITEMSZ', 10), ('NV_REGN', REG_N), ('NV_REGFIN', REG_FINAL), ('RG_REGSEED', REG_SEED),
          ('NV_INKMARK', INK_MARK), ('NV_INKSEL', INK_SEL), ('NV_INKGLARE', INK_GLARE),
          ('NV_INKNIGHT', T.ink(T.MAT['night'], 1)), ('NV_L_HERE', L_HERE),
          ('NV_IC_AT_BODY', IC_AT_BODY), ('NV_IC_NEAR_OBJ', IC_NEAR_OBJ),
          ('NV_GIANTR', _SH.GIANT_R), ('NV_SKIMU', _SH.SKIM_U),   # (27.12) rrship.is_giant,
          ('NV_SKIMP', _SH.SKIM_PASSES),                            # skim_units, skim_limit
          ('NV_IC_ALWAYS', IC_ALWAYS), ('NV_IH_DOCK', IH_DOCK), ('NV_CL_BODY', CL_BODY),
          ('NV_NBLOB', len(S.NEB_BLOBS[0])), ('NV_MKGLARE', MK_GLARE),
          ('NV_MKSQUARE', MK_SQUARE), ('NV_MKSELECT', MK_SELECT), ('NV_MKEDGE', MK_EDGE),
          ('NV_SIMVER', S.RR_SIMVER), ('NV_LIGHT0', R.DEFAULT_LIGHT[0]),
          ('NV_LIGHT1', R.DEFAULT_LIGHT[1]), ('NV_LIGHT2', R.DEFAULT_LIGHT[2]),
          ('NV_GAL_ANG', GAL_ANG), ('NV_T_GAL', T_GAL), ('NV_GAL_Z', sin10(GAL_EL)),
          ('NV_FORM_VSH', FORM_VSH)]
    for n, v in eq:
        if n.startswith('NVF_'):            # (the source defines the flags, so
            L.append('%%if %s != %d' % (n, v))  # t_bits sees them; this
            L.append(' %%error "rrnav.asm: %s is not rrnav.py\'s %d"' % (n, v))
            L.append('%endif')              # checks them)
            continue
        L.append('%-19s equ %d' % (n, v))

    def rows(label, vals, kind='dw', per=12):
        L.append(label + ':')
        for k in range(0, len(vals), per):
            L.append('    %s %s' % (kind, ', '.join(str(v) for v in vals[k:k + per])))
    # (F1) the tanks by class (rrship.jtank_of, stank_of: CROWNS level 0) and
    # the stations' jump-fuel odds by tier (rrship.FUEL, fu_stock)
    # (F2) the tables only NAV's own code names are NAV's alone: SCR (which
    # defines NV_GSCAN) assembles this file too and names none of them -
    # 302 bytes out of SCR, and out of group 1's packed flight half
    L.append('%ifndef NV_GSCAN')
    rows('nv_ftank', [v for k in range(_SH.CLASS_N) for v in (_SH.jtank_of(k), _SH.stank_of(k))], 'db', 16)
    L.append('%endif')
    # (N1, REGULUS-SPEC 17.21.1) NV_NOMATH: the tables only rrnavm.inc's and
    # rrfuel.inc's exports read are NAV's alone - SCR far-calls them
    # (rrnavx.inc) and names none: nv_slevel, nv_cosq, nv_ease,
    # nv_kclass, nv_nebt, nv_rbody
    L.append('%ifndef NV_NOMATH')
    rows('nv_slevel', list(_SH.STN_NUM['level']), 'db', 8)     # (27.7 (A)) a station's price level by tier
    # (size pass) the quarter cosine as 32 runs of eight: each run its first
    # value (dw), its first step down (db) and the eight steps' changes, 2
    # bits each biased by one (dw, -1..2), and the value at 256 - 162 bytes
    # for 514; nv_cos (rrnavm.inc) walks at most seven steps
    L.append('nv_cosq:')
    L.extend(cos_runs())
    L.append('%endif')
    L.append('%ifndef NV_GSCAN')
    rows('nv_galt', [c for a in range(32) for c in galaxy_dir(0x80 | a)[:2]], 'dw', 16)  # (17.1.3)
    rows('nv_atan', ATAN_T, 'db', 16)
    L.append('%endif')
    # (size pass) the ease is odd about its middle - EASE[256 - i] is
    # min(65535, 65536 - EASE[i]) - so only its first half is held, and
    # nv_easef (rrnavm.inc) reflects the rest: 256 bytes
    assert all(EASE[256 - i] == min(65535, 65536 - EASE[i]) for i in range(129))
    L.append('%ifndef NV_NOMATH')
    rows('nv_ease', EASE[:129])
    L.append('%endif')
    L.append('NV_MBUMP0          equ %d' % S.MODEL_BUMP0)   # a prop's bump, by
    L.append('%ifndef NV_GSCAN')
    rows('nv_lbump', [S.LOCAL_BUMP.get(k, 0) for k in range(len(KIND_NAMES))])
    rows('nv_mbump', [S.MODEL_BUMP[m] for m in range(S.MODEL_BUMP0, MDL_LAST + 1)])  # model
    L.append('%endif')
    L.append('%ifndef NV_NOMATH')
    rows('nv_kclass', [KIND_CLASS.get(k, CL_LOCAL) for k in range(len(KIND_NAMES))], 'db')
    L.append('%endif')
    ia = []
    for cond, rng, spd, prompt, scr, hd in INTERACTIONS:
        ia += [cond, rng, spd, IA_PROMPT.index(prompt), scr, hd]
    rows('nv_ia', ia, 'db', 6)
    L.append('%ifndef NV_GSCAN                ; (NAV\'s alone: SCR names none of them)')
    L.append("nv_kind3: db %s" % ', '.join("'%s'" % k for k in KIND3))
    L.append('; (F2 17.8.2) THE ROLL: DRIFT by density x4 then the GAS CLOUD then the TANKER at tier 0')
    L.append('nv_fdrift: db %s'
             % ', '.join(str(v) for v in tuple(_SH.FUEL['drift']) + (_SH.FUEL['gas'], _SH.FUEL['tanker'])))
    L.append("nv_s_beacon: db '%s', 0" % OFFER_BEACON)
    L.append("nv_s_dtank: db '%s', 0" % OFFER_TANKER)
    L.append('nv_rftext:')
    for t in RF_TEXT:
        L.append("    db %s" % ("'%s', 0" % t if t else '0'))
    L.append('nv_prompt:')
    for t in IA_PROMPT:
        L.append("    db %s" % ("'%s', 0" % t if t else '0'))
    L.append('%endif')
    # (size pass) the texts NAV's own code never names - SCR's alone: 235
    # bytes out of NAV (nv_sit below too)
    L.append('%ifdef NV_GSCAN')
    L.append('nv_iatext:')
    for t in IA_TEXT:
        L.append("    db %s" % ("'%s', 0" % t if t else '0'))
    L.append('nv_kname:')
    for t in KIND_NAMES:
        L.append("    db '%s', 0" % t)
    L.append('nv_fname:')
    for t in FACTIONS:
        L.append("    db '%s', 0" % t)
    L.append('%endif')
    # (21.11) THE GALAXY SCAN's tables - SCR's alone (rrscr.asm defines
    # NV_GSCAN): rrgal's scan_tier by tier, scan_fuel by tier and fuel class,
    # the stat lines' templates, the reach's terms (rrship's SENSOR by class,
    # the MASTHEAD's id)
    import rrgal as _G
    # (21.14) NAV's alone: fa_stamp's services' odds (rrship.station_rec's
    # order) and the YARD's word; SCR's: a FACT's first value byte
    L.append('%ifndef NV_GSCAN')
    rows('fa_odds', [_SH.STN_NUM['odds_' + k] for k in ('repair', 'rearm', 'outfit', 'market')], 'db', 4)
    L.append("fa_s_yards: db '%s'" % _SH.YARD_WORD.decode())
    L.append('%endif')
    L.append('%ifdef NV_GSCAN')
    L.append('NV_GFACT           equ %d' % _G.FACT_OUT)
    L.append('NV_GWORD           equ %d' % _G.FACT_LAW0)
    L.append('NV_GSMAX           equ %d' % _G.SCAN_REACH_MAX)
    L.append('NV_GSPAN           equ %d' % _G.SCAN_SPAN)
    L.append('NV_GCOL            equ %d' % _G.SCAN_COL)
    L.append('NV_GUMAST          equ %d' % _SH.U_MASTHEAD)
    L.append('NV_GNFJF           equ %d' % _G.NF_JFUEL)     # (15.10.4) FUEL ATLAS's test
    L.append('NV_GNCLASS         equ %d' % _SH.CLASS_N)
    rows('nv_gstier', [v for t in range(len(_G.TIERS)) for v in _G.scan_tier(t)], 'db', 10)
    rows('nv_gsfuel', [_G.scan_fuel(t, c) for t in range(len(_G.TIERS))
                       for c in range(len(_G.FUEL_ODDS))], 'db', 8)
    rows('nv_gsens', [c['sensor'] for c in _SH.CLASSES], 'db', 8)
    rows('nv_gffac', [f & 0xFF for f in _G.FUEL_FAC], 'db', 8)   # (rrgal.fuel_class)
    L.append('nv_gstpl:')
    for t in _G.SCAN_TPL:
        L.append('    db ' + ', '.join(str(ord(ch)) if ord(ch) < 32 else "'%s'" % ch
                                       for ch in t) + ', 0')
    L.append('%endif')
    nb = []
    for ush, vsh, r, mat, shade in S.NEB_BLOBS[0]:
        nb += [ush, vsh, r & 0xFF, r >> 8, S.MAT_IDS[mat] * 8 + shade]
    L.append('%ifndef NV_NOMATH')
    rows('nv_nebt', nb, 'db', 5)
    L.append('%endif')
    L.append('%ifdef NV_GSCAN')
    L.append('nv_sit:                 ; THE SITUATION TABLE (17.12): a form an RRPS_*')
    for name, form, flags, secs in SITUATIONS:
        L.append('    db %d    ; %s' % (form, name))
    L.append('%endif')
    # THE REGULUS BODY (REGULUS-SPEC 18.26.1): its record as system_bytes
    # writes it - rg_rbody copies its POIs and names, and its zones, tables
    # and danger, round the gates the node draws (rrgal.regulus_attempt)
    rb = system_bytes(REGULUS_BODY)
    L.append('%ifndef NV_NOMATH')
    rows('nv_rbody', list(rb), 'db', 16)
    L.append('%endif')
    nb_ = len(REGULUS_BODY['pois'])
    nz_, ne_ = len(REGULUS_BODY['zones']), len(REGULUS_BODY['encs'])
    L.append('NV_RBSZ equ %d' % len(rb))
    L.append('NV_RBNZ equ %d' % nz_)
    L.append('NV_RBNE equ %d' % ne_)
    L.append('NV_RBZON equ %d     ; its zones, then its tables' % (SYS_HEAD + POI_BYTES * nb_))
    L.append('NV_RBNAM equ %d     ; its names' % (SYS_HEAD + POI_BYTES * nb_ + 8 * nz_ + 16 * ne_))
    return L


def selfcheck():
    sy = KESTREL
    n = 0
    # 1. the record's size
    b = system_bytes(sy)
    assert len(b) == SYS_HEAD + POI_BYTES * 11 + ZONE_BYTES * 5 + ENC_BYTES * 3 + NAME_BYTES * 11, len(b)
    assert len(b) <= 512
    n += 1
    # 2. integer directions against exact ones, from every POI and 600 points
    worst = 0.0
    pts = [ppos(p) for p in sy['pois']] + [P for P, _ in sample_points(sy)]
    for P in pts:
        for p in sy['pois']:
            s = body_sky(p, P)
            if s is None:
                continue
            d, L, t = s
            ex = [ppos(p)[c] - P[c] for c in range(3)]
            if L >= 64:
                worst = max(worst, angle_deg(d, ex))
            assert abs(math.sqrt(sum(c * c for c in d)) - 16384) < 16384 * 0.02 or L < 64, (d, L)
    assert worst < 0.1, worst
    n += 1
    # 3. the nudge: the rule proved on every area, the pinned body unmoved
    st = nudge_report(sy, quiet=True)
    assert st['fails'] == 0, st
    assert st['cyc_max'] < AREA_CYC_MAX, (st['cyc_max'], AREA_CYC_MAX)
    n += 1
    # 4. only one area item can be in the view: turn all the way round at
    #    every POI, on the widest view, rolled, and count the picks in view
    g = T.ADAPTERS['cga']
    for i in range(len(sy['pois'])):
        P, W, area, _ = at_poi(sy, i, came_from=0 if i else 2)
        for step in range(0, 101, 5):
            Wt = turned(turned(W, yaw=step), pitch=step // 3, roll=step // 7)
            inview = 0
            for it in area['items']:
                v = to_view(Wt, it['d'])
                pc = R.project_centre(v, g)
                if pc is None:
                    continue
                r = (it['t'] * g['fx16']) >> 16
                if it['kind'] == K_SUN:
                    r *= 2
                x, y = abs((pc[0] + 8) >> 4), abs((pc[1] + 8) >> 4)
                ry = r * g['fy16'] // g['fx16']
                if x - r < g['w'] // 2 and y - ry < g['h'] // 2:
                    inview += 1
            assert inview <= 1, (sy['pois'][i]['name'], step, inview)
    n += 1
    # 5. the selection does not flicker: sweep the nose across two POIs 12
    #    degrees apart and count the changes
    dA, dB = [0, 0, 16384], unit14([3483, 0, 16009])
    dirs = {0: dA, 1: dB}
    W = look_at(unit14([-4000, 300, 16000]), up=(0, 16384, 0))
    cur, changes, seen = None, 0, []
    for step in range(60):
        W = turned(W, yaw=-1, k=6)
        new = select(dirs, W, cur)
        if new != cur:
            changes += 1
            seen.append(new)
        cur = new
    assert seen == [0, 1], seen
    for step in range(60):
        W = turned(W, yaw=1, k=6)
        new = select(dirs, W, cur)
        if new != cur:
            seen.append(new)
        cur = new
    assert seen == [0, 1, 0], seen
    n += 1
    # 6. the jump: progress is monotone, it ends on the stop point, and the
    #    owner's observation - a body in the forward half is never receding
    for a in range(len(sy['pois'])):
        for b_ in range(len(sy['pois'])):
            if a == b_:
                continue
            P0 = ppos(sy['pois'][a])
            Ps, run, nt = stop_point(sy, P0, b_)
            if run < 30:
                continue
            dv = [Ps[c] - P0[c] for c in range(3)]
            last, lastP = -1, P0
            for t in range(1, nt + 1):
                P, f = jump_pos(P0, Ps, t, nt)
                assert f >= last
                last = f
                if t % 8 == 0:
                    for p in sy['pois']:
                        B = ppos(p)
                        ahead = sum((B[c] - P[c]) * dv[c] for c in range(3))
                        d0 = sum((B[c] - lastP[c]) ** 2 for c in range(3))
                        d1 = sum((B[c] - P[c]) ** 2 for c in range(3))
                        if ahead > 0 and d0 > 400:
                            assert d1 <= d0 + 2 * math.sqrt(3) * math.sqrt(d0) + 4, (a, b_, t, p['name'])  # 18.8.2 (b)
                    lastP = P
            assert max(abs(P[c] - Ps[c]) for c in range(3)) <= 1, (P, Ps)
            p = sy['pois'][b_]
            if p['kind'] == K_PLANET:
                e = body_sky(p, Ps)
                assert abs(e[2] - T_PLANET_NEAR) <= T_PLANET_NEAR // 10 or e[2] == 0xFFFF, (p['name'], e[2])
    n += 1
    # 7. interception: deterministic, one draw a decision, and the odds are
    #    the zones' own (within sampling)
    j1 = Jump(sy, ppos(sy['pois'][3]), 8, 99)
    j2 = Jump(sy, ppos(sy['pois'][3]), 8, 99)
    while not j1.tick():
        pass
    while not j2.tick():
        pass
    assert j1.event == j2.event and j1.seed == j2.seed and j1.rolls == j2.rolls
    for a, b_, nt, got, want, ships in roll_report(sy, seeds=1500, quiet=True):
        assert abs(got - want) < 6, (a, b_, got, want)
    assert zone_of(sy, (-5200, 6100, 0))[1] == 0 and zone_of(sy, (-1500, -9800, 0))[1] == 90
    j = Jump(sy, ppos(sy['pois'][3]), 2, 5)             # inside the patrol zone: never
    for sd in range(300):
        j = Jump(sy, ppos(sy['pois'][3]), 2, sd)
        while not j.tick():
            pass
        assert j.event[0] == 'arrive'
    e = intercept_spawn(0x37)
    assert 18000 <= S.rlen(*e) <= 21000 and S.rlen(*e) < S.FENCE
    # THE ODDS (RR_SIMVER 50, 12.7.12): the fit's byte (odds_byte: WARHORN
    # x5/4, HUSH x3/4, each fitted one a factor) scales each roll's danger
    W_, H_ = _SH.U_WARHORN, _SH.U_HUSH
    assert [odds_byte(_SH.ATLAS, u) for u in ((0, 0), (W_, 0), (0, H_), (W_, W_), (H_, H_), (W_, H_))] \
        == [0, 20, 12, 25, 9, 15]
    assert odds_danger(90, 0) == 90 and odds_danger(90, 20) == 112 and odds_danger(90, 9) == 50
    assert odds_danger(200, 25) == 255 and odds_danger(0, 25) == 0
    # (RR_SIMVER 56, 20.16.1) THE TRACKER: x5/4 after the fit's, each capped
    assert odds_danger(90, ODDS_TRACK) == 112 and odds_danger(90, 20 | ODDS_TRACK) == 140
    assert odds_danger(90, 9 | ODDS_TRACK) == 62 and odds_danger(250, ODDS_TRACK) == 255
    assert odds_danger(200, 25 | ODDS_TRACK) == 255
    sh = poi_index(sy, 'SHOALS') if any(p['name'] == 'SHOALS' for p in sy['pois']) else None
    cnt = {}
    for m in (0, 20, 12):
        cnt[m] = 0
        for sd in range(1, 400):
            j = Jump(sy, ppos(sy['pois'][3]), sh if sh is not None else 8, sd, odds=m)
            while not j.tick():
                pass
            cnt[m] += j.event[0] == 'intercept'
    assert cnt[20] > cnt[0] > cnt[12], ("WARHORN and HUSH move the interceptions", cnt)
    n += 1
    # 8. the autopilot swings the nose onto any direction inside a spool
    for dd in ([16384, 0, 0], [-9000, 9000, 9000], [0, 0, -16384], [3000, -15000, 5000]):
        d = unit14(dd)
        W = look_at([0, 16384, 0], up=(0, 0, 16384))
        for step in range(200):
            yaw, pit, on = autopilot(W, d)
            if on:
                break
            W = turned(W, yaw=yaw, pitch=pit)
        assert on and view_z(W, d) > 16200, (dd, step, view_z(W, d))
    n += 1
    # 9. the frames fit: every NAV bad scene has a price and none is absurd
    for ad, name, c in costs():
        assert 60000 < c['total'] < 700000, (ad, name, c['total'])
    n += 1
    # 10. six squares reach every POI (the owner's condition, 2026-12-06)
    rs = reach_report(sy, quiet=True)
    assert rs['squares'] == rs['views'] and rs['direct'] > 0
    n += 1
    # 11. the contract's data: the NAV block fits its place in STATE, the
    #     pack round-trips, every tunable is the constant it names
    lay, total = nav_block_layout()
    assert total <= RRNV_MAX and lay[0][1] == 0
    pk = pack_systems([sy])
    (nm, seed, npoi, rec), = unpack_systems(pk)
    assert nm == sy['name'] and seed == sy['seed'] and npoi == len(sy['pois'])
    assert rec[:len(b)] == b and len(pk) == 16 + 16 + PACK_REC
    for name, val, unit, why in TUNABLES:
        assert globals()[name] == val, name
    assert [s_[0] for s_ in SITUATIONS] == ['POI', 'SCAN_FIGHT', 'SCAN_DEEP', 'HAIL_STN', 'HAIL_TAKEN']
    n += 1
    # 12. THE TICK (nav_tick, Wave N4): a session through the overlay, Tab,
    #     a spool, jumps, an abort, arrivals and interceptions - every tick's
    #     word out handed back to nav_tick gives itself and the same state
    #     (so a recording of FLT's words replays: step 9's rule), and a
    #     recording of it replays through play_system
    import random
    rnd = random.Random(3)
    fl = new_flight(sy, seed=11)
    start = S.unpack_start(S.pack_start(fl))
    words, seen, graced = [], set(), set()
    while len(words) < 6000:
        r = rnd.random()
        inp, cnt = ((0, rnd.randrange(1, 50)) if r < 0.3 else
                    (rnd.choice([1, 2, 4, 8, 0x40, 0x100]), rnd.randrange(1, 30)) if r < 0.5 else
                    (0x1000, 1) if r < 0.58 else (0x0400, 1) if r < 0.78 else (0x2000, 1))
        for _ in range(cnt):
            twin = S.unpack_start(S.pack_start(fl))
            out, ev = nav_tick(fl, sy, inp)
            out2, _ = nav_tick(twin, sy, out)
            assert out2 == out and S.pack_start(twin) == S.pack_start(fl), (len(words), inp, out)
            if ev.event:
                seen.add(ev.event[0])
                if NavView(fl.nav).mode == NM_DROP and ev.event[0] != 'depart':
                    g = NavView(fl.nav).grace   # (RR_SIMVER 14: the grace
                    assert g == (0 if ev.event[0] == 'arrive' else SEG_GRACE), \
                        (ev.event[0], g)        # is a fight's or an abort's)
                    graced.add(ev.event[0])
            S.tick(fl, out)
            words.append(out)
    assert {'depart', 'abort', 'area'} <= seen, seen
    assert {'arrive', 'abort'} <= graced, graced
    #     ...and an INTERCEPTION's: the first seed under which a J from the
    #     start is intercepted, the grace SEG_GRACE at that drop-out
    st0 = new_flight(sy, seed=11)
    for _ in range(40):
        S.tick(st0, nav_tick(st0, sy, 0)[0])
    hit = None
    nv0 = NavView(st0.nav)
    picks = [i for i in range(len(sy['pois'])) if i != opt(nv0.here)]
    for sd in range(1, 400):
        sti = S.unpack_start(S.pack_start(st0))
        sti.seed = sd
        S.apply_event(sti, S.EVT_SELECT, bytes([picks[sd % len(picks)]]))
        for k in range(900):
            out, ev = nav_tick(sti, sy, 0x2000 if k == 0 else 0)
            S.tick(sti, out)
            if ev.event and ev.event[0] in ('arrive', 'intercept'):
                hit = ev.event[0], NavView(sti.nav).grace
                break
        if hit and hit[0] == 'intercept':
            break
    assert hit and hit == ('intercept', SEG_GRACE), hit
    #     (RR_SIMVER 83, 17.8.5) no interception before jump_min - 3/8 of
    #     the ticks, and SEG_TICKS - over every pair of KESTREL's POIs and
    #     many seeds; RED ARM: the rule before (MIN_RULE off) has some
    early, late = min_check(sy)
    assert not early and late > 50, (early, late)
    global MIN_RULE
    MIN_RULE = False
    try:
        early0, _ = min_check(sy)
    finally:
        MIN_RULE = True
    assert early0, 'RED ARM: the rule before 83 intercepts no jump early'
    data, fin = record_system(start, words, sy)
    ok, msg, _ = play_system(data)
    assert ok and S.checksum(fin) == S.checksum(fl), msg
    n += 1
    # 13. THE MAP's J (17.14, EVT_SELECT): a choice the nose is not on,
    #     made between two ticks, rides the stream as an EVENT before the
    #     tick whose word has J - the replay jumps where the flight did, and
    #     the same words without the event go elsewhere (the CONTROL)
    fl = new_flight(sy, seed=11)
    start = S.unpack_start(S.pack_start(fl))
    mw, evs = [], {}
    for _ in range(40):
        S.tick(fl, nav_tick(fl, sy, 0)[0])
        mw.append(0)
    nv = NavView(fl.nav)
    pick = next(i for i in range(len(sy['pois']))
                if i != opt(nv.sel) and i != opt(nv.here))
    evs[len(mw)] = [(S.EVT_SELECT, bytes([pick]))]
    S.apply_event(fl, S.EVT_SELECT, bytes([pick]))
    for k in range(300):
        out, _ = nav_tick(fl, sy, 0x2000 if k == 0 else 0)
        S.tick(fl, out)
        mw.append(out)
    assert NavView(fl.nav).dest == pick, (NavView(fl.nav).dest, pick)
    data, fin = record_system(start, mw, sy, events=evs)
    got = []
    ok, msg, rp = _with_nav(sy, S.play, data, events=got)
    assert ok and S.checksum(rp) == S.checksum(fl) \
        and got == [(40, S.EVT_SELECT, bytes([pick]))], (msg, got)
    bare, _ = record_system(start, mw, sy)
    try:
        ok, msg, rp = play_system(bare)
    except AssertionError:
        ok, rp = False, None            # NAV would change a recorded word
    assert not ok or NavView(rp.nav).dest != pick, 'the control: no event, the same jump'
    n += 1
    # 14. A PLANET'S PHASE DOES NOT JUMP AT AN ARRIVAL (17.9.2): every
    #     route into a planet, the published phase on the last JUMP frame,
    #     every DROP frame and the first AREA frame is ONE value
    routes = arrival_phases(sy)
    n += 1
    # 15. A PLANET'S LIT SIDE IS THE WORLD'S (17.9, 2026-12-07): a yaw or a
    #     pitch leaves the phase and the night's angle where they are, a
    #     roll turns the night one for one; the old rule (the light's z
    #     dropped) is the red arm
    nviews, nworst = night_holds(sy)
    try:
        night_holds(sy, red=True)
    except AssertionError:
        pass
    else:
        raise AssertionError('group 15 cannot fail: the old night passed it')
    n += 1
    # 16. THE LAUNCH AND THE DRIVE BY CLASS (RR_SIMVER 22, REGULUS-SPEC 19.2,
    #     19.8): launch_proofs, in LAYOUT 22
    launch_proofs(sy)
    n += 1
    # 17. FUEL (the fuel wave F1, RR_SIMVER 35; 17.8.1, 18.20.1): every rule
    #     and its red arm - fuel_proofs
    fuel_proofs()
    n += 1
    # 18. OUT OF SUBSPACE FUEL (F2, RR_SIMVER 51, 17.8.2): the roll's odds,
    #     every event, each with its red arm - fevent_proofs
    fevent_proofs()
    n += 1
    # 19. THE INTERDICTION (RR_SIMVER 57, 17.8.3): who interdicts, the slip,
    #     SF_CLOSE's set and clears, and the red arm - intd_proofs
    intd_proofs()
    n += 1
    # 20. A DEBUG BUILD'S END FIGHT (RRDBG_ENDSKIRM, 18.26.5.1; kept with
    #     the knob): the host twin replays one, its two red arms - endskirm_check
    nesk = endskirm_check()
    n += 1
    print('rrnav selfcheck: %d groups passed (record %d bytes; worst direction error %.3f degrees; '
          '%d areas proved; %d views reach every POI, %d by a twin and Tab; NAV block %d bytes; '
          'nav_tick: %d ticks idempotent, recorded and replayed; %d arrivals, one phase each, the overlay off out of subspace; %d views, '
          'one lit side, worst %.1f degrees past the holonomy; a debug END FIGHT of %d ticks replayed)'
          % (n, len(b), worst, st['areas'], rs['views'], rs['twins'], total, len(words), routes,
             nviews, nworst, nesk))


def _fuel_fly(sy, sel, jfuel=None, sfuel=None, run=True, ticks=900, red=None, seed=1):
    """A KESTREL flight from its first local POI (a run's: the tanks
    counting, unless `run` is False), `sel` selected, J pressed, flown until
    the drop-out ends, or a refusal stands. `red` breaks one rule (the red
    arms). -> (st, the NavEvs, the sfuel by tick)"""
    st = new_flight(sy, seed=seed)
    if run:
        fuel_set(st, _SH.CLASS_NAMES.index('CORSAIR'), jfuel, sfuel)
    NavView(st.nav).sel = sel
    evs, sf = [], []
    g = globals()
    saved = {k: g[k] for k in ('sub_engage', 'sub_spend', 'arrive_spend')}
    if red == 'guard':          # no refusal: every POI a station
        g['sub_engage'] = lambda nv_, p, r: saved['sub_engage'](nv_, dict(p, kind=K_STATION), r)
    elif red == 'noguard':      # no exception for a station
        g['sub_engage'] = lambda nv_, p, r: saved['sub_engage'](nv_, dict(p, kind=K_GATE), r)
    elif red == 'nospend':
        g['sub_spend'] = lambda *a: None
        g['arrive_spend'] = lambda *a: None
    try:
        for t in range(ticks):
            w = (K_JUMP << 8) if t == 1 else 0
            _, ev, _ = system_tick(st, sy, w)
            evs.append(ev)
            sf.append(NavView(st.nav).sfuel)
            if ev.event and ev.event[0] == 'area':
                break
            if t > 3 and NavView(st.nav).mode == NM_AREA:
                break           # (refused: nothing more will happen)
    finally:
        g.update(saved)
    return st, evs, sf


def _fevent_fly(sy, outcome, ticks=900):
    """A KESTREL run flight on an EMPTY subspace tank jumping to its farthest
    place, the flight's seed searched until the roll gives `outcome`. ->
    (st, the NavEvs) as the drop-out ends - or None, no seed found"""
    pois = sy['pois']
    here = NavView(new_flight(sy).nav).here
    P = ppos(pois[here])
    far = max((i for i in range(len(pois)) if i != here), key=lambda i: stop_point(sy, P, i)[1])
    for sd in range(1, 400):
        st, evs, sf = _fuel_fly(sy, far, sfuel=0, seed=sd, ticks=ticks)
        if any(e.fuel == outcome for e in evs):
            return st, evs
    return None


def _fe_ticks(st, sy, n, word=0, first=None, stop=None):
    """n NAV + FLT ticks of a run flight; `first` the word of the first.
    -> the NavEvs; `stop(ev)` true ends it"""
    evs = []
    for t in range(n):
        _, ev, _ = system_tick(st, sy, first if (t == 0 and first is not None) else word)
        evs.append(ev)
        if stop and stop(ev):
            break
    return evs


def intd_proofs():
    """THE INTERDICTION (RR_SIMVER 57, REGULUS-SPEC 17.8.3): a fighter spawned
    10 km out (ENEMY_HU) straight to the fight refuses J, DRIVE INTERDICTED,
    and so does one HOLDING (a hail); one LEAVING does not, nor the
    PILGRIM's slip (ODDS_SLIP), nor
    a hostile that has CLOSED and opened the range again (the long spool);
    inside ESCAPE_HU step 5 sets SF_CLOSE; a spawn and a despawn clear it.
    RED ARM: INTD_RULE off - the first refusal is gone."""
    sy = KESTREL
    base = new_flight(sy, seed=11)
    for _ in range(4):
        system_tick(base, sy, 0)
    nv = NavView(base.nav)
    nv.sel = next(i for i in range(len(sy['pois'])) if i != opt(nv.here))
    base.flags |= S.SF_CLOSE            # (the spawn below must clear it)
    S.spawn_record(base, 0, 0, (0, 0, ENEMY_HU), 3, 0, 1)
    system_tick(base, sy, 0)
    assert base.flags & S.SF_ENEMY and not base.flags & S.SF_CLOSE, 'a spawn clears SF_CLOSE'
    assert base.range >= ESCAPE_HU and base.ai not in (S.AI_HOLD, S.AI_FLEE)

    def j(ai=None, odds=None, close=False, rng=None):
        st = S.unpack_start(S.pack_start(base))
        v = NavView(st.nav)
        v.charge = v.jam = 0
        v.keys = 0
        if ai is not None:
            st.ai = ai
        if odds is not None:
            v.odds = odds
        if close:
            st.flags |= S.SF_CLOSE
        if rng is not None:
            st.range = rng
        _, ev = nav_tick(st, sy, 0x2000)
        return st, ev
    st, ev = j()
    assert ev.refuse == RF_JAMMED and ev.intd and NavView(st.nav).mode == NM_AREA, \
        'a fresh interceptor INTERDICTS'
    st, ev = j(ai=S.AI_HOLD)
    assert ev.refuse == RF_JAMMED and ev.intd, 'a HAILING interceptor interdicts too'
    for kw in (dict(ai=S.AI_FLEE), dict(odds=ODDS_SLIP), dict(close=True)):
        st, ev = j(**kw)
        nv = NavView(st.nav)
        assert not ev.refuse and nv.mode == NM_SPOOL and nv.flags & NVF_LONG, kw
    st, ev = j(rng=ESCAPE_HU - 1)
    assert ev.refuse == RF_JAMMED and not ev.intd and st.flags & S.SF_CLOSE, \
        'inside ESCAPE_HU: the natural jam, and SF_CLOSE set'
    st, ev = j(odds=ODDS_SLIP, rng=ESCAPE_HU - 1)
    assert ev.refuse == RF_JAMMED, 'the slip is no way through the natural jam'
    st = S.unpack_start(S.pack_start(base))
    st.flags |= S.SF_CLOSE
    S.despawn(st)
    assert not st.flags & S.SF_CLOSE, 'a despawn clears SF_CLOSE'
    global INTD_RULE
    keep = INTD_RULE
    INTD_RULE = False
    try:
        st, ev = j()
    finally:
        INTD_RULE = keep
    assert ev.refuse != RF_JAMMED, 'RED ARM: with no interdiction J spools'


def fevent_proofs():
    """OUT OF SUBSPACE FUEL (F2, 17.8.2) on the host, each with its RED ARM:

      a  the roll's table: over every density and tier, DRIFT and the GAS
         CLOUD take exactly rrship.FUEL's share of the 256 draws
      b  DRIFT: the drop-out in open space, ADRIFT and NVF_STRAND
      c  the GAS CLOUD: a drop-out, FE_GAS waiting; EVT_TALK 3 fills
      d  DISTRESS: the drop-out in open space, the beacon on offer; Enter
         lights it - a TANKER (its count, its arrival ARRIVE_HU ahead, the
         dock offer near it and Enter's DOCK; lost, the beacon again) or a
         PIRATE (the spawn; killed, a FUEL POD of 10-20 units at its field,
         the tank unchanged until EVT_PICK - all of it, or the rest left in
         the pod at a full tank (19.10.7; red: the pod taken as cargo);
         fled, the beacon again)
      e  red: the roll off - none of b, c, d is reached
      f  a departure clears the fuel event
    """
    F = _SH.FUEL
    # a
    for n in range(6):
        for tier in range(8):
            sy_ = dict(pois=[dict(kind=K_STATION)] * n, tier=tier)
            cnt = {FO_DRIFT: 0, FO_GAS: 0, FO_DISTRESS: 0}
            for r in range(256):
                cnt[fuel_roll(r, sy_)] += 1
            assert cnt[FO_DRIFT] == F['drift'][min(n, 3)] + F['drift_tier'] * tier, ('a', n, tier, cnt)
            assert cnt[FO_GAS] == F['gas'] and sum(cnt.values()) == 256, ('a', n, tier, cnt)
    assert tanker_odds(dict(tier=0)) == 192 and tanker_odds(dict(tier=7)) == 108, 'a: the tanker'
    sy = KESTREL
    # b
    st, evs = _fevent_fly(sy, FO_DRIFT)
    nv = NavView(st.nav)
    assert nv.fstate == FE_ADRIFT and not nv.flags & NVF_STRAND and nv.here == 0xFF, 'b'
    assert any(e.refuse == RF_ADRIFT for e in evs), 'b: LOST IN SUBSPACE'
    _fe_ticks(st, sy, JT_DROP + 4)
    assert nv.mode == NM_AREA and not nv.flags & NVF_STRAND, 'b: the beat'
    evs = _fe_ticks(st, sy, 2, first=K_JUMP << 8)
    assert evs[0].refuse == RF_ADRIFT and nv.mode == NM_AREA, 'b: a J in the beat'
    _fe_ticks(st, sy, NOTE_T)
    assert nv.flags & NVF_STRAND and nv.fstate == FE_ADRIFT, 'b: the beat over, no end'
    assert not any(e.event and e.event[0] == 'arrive' for e in evs), 'b: arrived'
    # c
    st, evs = _fevent_fly(sy, FO_GAS)   # (RR_SIMVER 53) a drop-out, a talk
    nv = NavView(st.nav)
    assert not any(e.event and e.event[0] == 'arrive' for e in evs), 'c: arrived'
    assert nv.fstate == FE_GAS and nv.here == 0xFF and nv.sfuel == 0, 'c'
    assert any(e.refuse == RF_GAS for e in evs), 'c: the note'
    _fe_ticks(st, sy, JT_DROP + 40)
    assert nv.mode == NM_AREA and nv.fstate == FE_GAS and not nv.sfuel, 'c: waits'
    S.apply_event(st, S.EVT_TALK, bytes([S.TALK_FILL]))    # the talk's answer
    assert nv.sfuel == nv.scap and nv.fstate == FE_NONE, 'c: FILLSUB'
    assert not nv.flags & NVF_STRAND, 'c: stranded'
    # d: DISTRESS, then the beacon
    st, evs = _fevent_fly(sy, FO_DISTRESS)
    nv = NavView(st.nav)
    assert nv.fstate == FE_BEACON and nv.here == 0xFF and nv.sfuel == 0, 'd'
    assert not any(e.event and e.event[0] == 'arrive' for e in evs), 'd: arrived'
    _fe_ticks(st, sy, 4)
    assert nv.mode == NM_AREA and nv.fstate == FE_BEACON, 'd: the offer stands'
    base = st.copy() if hasattr(st, 'copy') else None
    import copy
    want = {}
    for seed in range(0, 65536, 251):
        t = copy.deepcopy(st)
        t.seed = seed
        r2 = ((seed * 25173 + 13849) & 0xFFFF) >> 8
        kind = 'tanker' if r2 < tanker_odds(sy) else 'pirate'
        if kind in want:
            continue
        evs = _fe_ticks(t, sy, 2, first=K_ACT << 8)
        assert evs[0].refuse == RF_BEACON and evs[0].fuel == kind, ('d: lit', kind, evs[0].fuel)
        want[kind] = t
        if len(want) == 2:
            break
    # the TANKER
    t = want['tanker']
    tv = NavView(t.nav)
    assert tv.fstate == FE_TANKER, 'd: tanker coming'
    evs = _fe_ticks(t, sy, F['tanker_t'] + 2)
    assert tv.fstate == FE_TANKED and t.lkind == K_TANKER, 'd: the tanker arrived'
    assert sum(1 for e in evs if e.refuse == RF_TANKER) == 1, 'd: TANKER ARRIVED once'
    assert not tv.flags & NVF_OFFER, 'd: offered from 3 km'
    t.L = [0, 0, 300 << 8]
    t.pspeed = 0
    _fe_ticks(t, sy, 3)
    assert tv.flags & NVF_OFFER, 'd: no dock offer near the tanker'
    evs = _fe_ticks(t, sy, 2, first=K_ACT << 8)
    assert evs[0].mode == MO_DOCK, 'd: Enter did not dock'
    lost = copy.deepcopy(t)
    lost.lkind = 0
    _fe_ticks(lost, sy, 2)
    assert NavView(lost.nav).fstate == FE_BEACON, 'd: the tanker lost, no beacon'
    # f: a departure clears it
    dep = copy.deepcopy(t)
    depart(dep)
    assert NavView(dep.nav).fstate == FE_NONE and not dep.lkind, 'f'
    # the PIRATE
    p = want['pirate']
    pv = NavView(p.nav)
    assert pv.fstate == FE_PIRATE and pv.mode == NM_DROP, 'd: the pirate'
    _fe_ticks(p, sy, JT_DROP + 4)
    assert combat(p), 'd: no pirate in contact'
    fled = copy.deepcopy(p)
    S.despawn(fled)
    _fe_ticks(fled, sy, 2)
    assert NavView(fled.nav).fstate == FE_BEACON, 'd: fled, no beacon'
    p.ehull = 0
    zomb = copy.deepcopy(p)             # (red, below: a skirmish's freeze)
    evs = _fe_ticks(p, sy, 4)
    # the kill ENDS the encounter: the next tick dissolves it (rrsim tick()
    # step 0) - no enemy, no result, the pod left standing (regulus-fuel-
    # events waits on exactly this; 2026-12-13's flake was the row's own
    # live re-pin putting SF_ENEMY back, never the game)
    assert not p.flags & S.SF_ENEMY and p.result == S.RES_NONE, \
        ('d: the kill did not end the encounter', p.flags, p.result)
    zomb.flags |= S.SF_SKIRM            # RED: a skirmish's end freezes instead
    _fe_ticks(zomb, sy, 4)
    assert zomb.flags & S.SF_ENEMY and zomb.result == S.RES_WON, \
        'd: RED ARM: a frozen result dissolved anyway'
    # (RR_SIMVER 52, 19.10.7) the kill: a FUEL POD at the field, the tank as it was
    assert pv.fstate == FE_NONE and pv.sfuel == 0, ('d: the kill', pv.fstate, pv.sfuel)
    assert not any(e.refuse == RF_PFUEL for e in evs), 'd: a note at the kill'
    fp = [n for n, th in enumerate(p.thing) if th.tkind == S.TK_POD and th.tloot == S.LOOT_FUEL]
    fl = [th for th in p.thing if th.tkind == S.TK_FIELD]
    assert len(fp) == 1 and fl, ('d: no fuel pod at the kill', [(th.tkind, th.tloot) for th in p.thing])
    pod = p.thing[fp[0]]
    units = pod.tseed
    assert F['pfuel'] <= units <= F['pfuel'] + F['pfuel_n'] - 1 and pod.tmodel == S.MDL_POD \
        and pod.trad == S.POD_RAD and pod.T == fl[0].T and pod.trange == fl[0].trange, \
        ('d: the fuel pod', units)
    assert _SH.pod_lines(b'', S.LOOT_FUEL, units) == ['SUB FUEL %d' % units], 'd: its scan line'
    # the take: all of it (FUEL RECOVERED), in part (the rest stays), a full tank
    assert _SH.fuel_take(units, 0, pv.scap) == (True, RF_PFUEL), 'd: fuel_take'
    t = copy.deepcopy(p)
    S.apply_event(t, S.EVT_PICK, bytes([fp[0]]))
    tv = NavView(t.nav)
    assert tv.sfuel == units and not any(th.tkind == S.TK_POD for th in t.thing), \
        ('d: EVT_PICK', tv.sfuel, units)
    S.FUEL_RULE = False                 # (red: the fuel pod taken as cargo)
    try:
        r = copy.deepcopy(p)
        S.apply_event(r, S.EVT_PICK, bytes([fp[0]]))
        assert NavView(r.nav).sfuel == 0, 'd: the red arm changed the tank'
    finally:
        S.FUEL_RULE = True
    t = copy.deepcopy(p)
    tv = NavView(t.nav)
    tv.sfuel = tv.scap - 5
    assert _SH.fuel_take(units, tv.sfuel, tv.scap) == (True, RF_TFULL), 'd: part'
    S.apply_event(t, S.EVT_PICK, bytes([fp[0]]))
    left = [th for th in t.thing if th.tkind == S.TK_POD and th.tloot == S.LOOT_FUEL]
    assert tv.sfuel == tv.scap and len(left) == 1 and left[0].tseed == units - 5, \
        ('d: the rest stays', tv.sfuel, [th.tseed for th in left])
    assert _SH.fuel_take(left[0].tseed, tv.sfuel, tv.scap) == (False, RF_TFULL), 'd: full'
    # e: the roll off
    g = globals()
    g['FUEL_ROLL'] = False
    try:
        assert all(_fevent_fly(sy, o, ticks=500) is None for o in (FO_DRIFT, FO_GAS, FO_DISTRESS)), \
            'e: an event with the roll off'
    finally:
        g['FUEL_ROLL'] = True


def fuel_proofs():
    """THE FUEL RULES (F1) on the host, each with its RED ARM - a rule
    broken on purpose must fail its check (WRITING-TESTS 1):

      a  a jump spends sub_cost(run) of the subspace tank, along the ease
         (never rising), all of it at the arrival - red: no spend
      b  J past the tank to a non-station: NO SUB FUEL, no spool - red: no guard
      c  the interim guard (plan 12.8, Q-F5): an empty tank still reaches a
         STATION, sub_dry's note once, the tank 0 - red: the station refused
      d  a lane costs its lane_costs at its entry (27.3.1); short of it NO JUMP
         FUEL and no lane - red: the rule off
      e  STRANDED at an arrival (27.7): short of every lane out, every POI
         BEEN AT, and no station with stock the bank buys (and NOT with a POI
         unvisited, NOT with fuel bought, NOT with the least lane's fuel) -
         over galaxies until each case is met
      f  out of a run nothing counts: no spend, no refusal
      g  station_jstock is station_rec's fifth draw, over 4,000+ stations
    """
    import rrgal
    sy = KESTREL
    pois = sy['pois']
    st0 = new_flight(sy)
    here = NavView(st0.nav).here
    P = ppos(pois[here])
    stn = next(i for i in range(len(pois)) if pois[i]['kind'] == K_STATION and i != here)
    for sd in range(1, 64):     # (a flight seed whose jump there is not intercepted)
        if any(e.event and e.event[0] == 'arrive' for e in _fuel_fly(sy, stn, seed=sd)[1]):
            break
    else:
        raise AssertionError('c: no station reached')
    s0 = _SH.stank_of(_SH.CLASS_NAMES.index('CORSAIR'))
    # a: the spend - on the longest jump from here that is not intercepted
    for far in sorted((i for i in range(len(pois)) if i != here and pois[i]['kind'] != K_STATION),
                      key=lambda i: -stop_point(sy, P, i)[1]):
        st, evs, sf = _fuel_fly(sy, far)
        if any(e.event and e.event[0] == 'arrive' for e in evs):
            break
    else:
        raise AssertionError('a: no arrival')
    cost = _SH.sub_cost(stop_point(sy, P, far)[1])
    assert sf[-1] == s0 - cost, ('a', sf[-1], s0, cost)
    assert all(sf[k] >= sf[k + 1] for k in range(len(sf) - 1)), 'a: the tank rose'
    assert len(set(sf)) > 3, 'a: not spent along the way'
    st, evs, sf = _fuel_fly(sy, far, red='nospend')
    assert sf[-1] == s0, 'a red: the spend off still spent'
    # b: (F2, 17.8.2) a jump past the tank STARTS, with its note - red: F1's refusal
    g_ = globals()
    for red in (False, True):
        g_['F2_GO'] = not red
        try:
            st, evs, sf = _fuel_fly(sy, far, sfuel=cost - 1)
        finally:
            g_['F2_GO'] = True
        went = evs[1].refuse == RF_NOSFUEL and any(e.dry for e in evs)
        assert went != red, ('b', red)
    # c: the empty tank to a STATION runs dry once, and rolls (F2) - no arrival
    #    unless the gas cloud filled it; red: the roll off (F1's guard: arrives)
    for red in (False, True):
        g_['FUEL_ROLL'] = not red
        try:
            st, evs, sf = _fuel_fly(sy, stn, sfuel=0, seed=sd)
        finally:
            g_['FUEL_ROLL'] = True
        assert sum(1 for e in evs if e.dry) == 1, 'c: dry once'
        rolled = any(e.fuel for e in evs)
        assert rolled != red, ('c', red)
    # f: out of a run
    st, evs, sf = _fuel_fly(sy, far, sfuel=0, run=False)
    assert any(e.event and e.event[0] == 'arrive' for e in evs) and set(sf) == {0}, 'f'
    # d, e: lanes and the stranded test (REGULUS-SPEC 27.3, 27.7), over galaxies:
    #    'unvis' - a POI not BEEN AT holds it off; 'strand' - every POI been
    #    at, no credits; 'stocks' - every POI, the bank full, a station with
    #    stock left; 'fuel' - the tank holds the least lane out
    seen = set()
    vo = _SH.run3_at('run_vmap')
    co = _SH.run3_at('run_credits')
    for gs in range(1, 400):
        g = rrgal.galaxy(gs)
        for to in g['nodes'][g['home']]['nb']:
            c, cm = rrgal.cost_ab(g, g['home'], to), rrgal.cmin(g, to)
            for jf, full, cr in ((c, False, 0), (c, True, 0), (c, True, 99999), (c + cm, True, 0)):
                r = rrgal.Run(gs, 'ATLAS', 1, jfuel=jf)
                if full:
                    struct.pack_into('<H', r.blk, vo + 2 * to, 0xFFFF)
                struct.pack_into('<I', r.blk, co, cr)
                r.step(0)
                assert r.lane(to)
                r.step(0)
                nv = NavView(r.st.nav)
                assert nv.mode == NM_LANE and nv.jfuel == jf - c, "d: the lane's cost"
                ev = None
                for _ in range(400):
                    _, ev = r.step(0)
                    if ev.event and ev.event[0] == 'lanearrive':
                        break
                sy_ = r.sy
                sts = [i for i, p in enumerate(sy_['pois']) if p['kind'] == K_STATION]
                left = max([_SH.station_jamt(sy_['seed'], i, sy_['tier'], sy_['pois'][i]['model'],
                                             sy_['pois'][i]['faction'], to == g['home'] and i == sts[0],
                                             sy_['fuel'], i == sts[0], to == g['home'] and i != sts[0])
                             for i in sts] + [0])
                case = ('fuel' if nv.jfuel >= cm else 'unvis' if not full else
                        'strand' if not cr or left < cm - nv.jfuel else 'stocks')
                want = case == 'strand'
                assert ev.strand == want == bool(NavView(r.st.nav).flags & NVF_STRAND), ('e', gs, to, case)
                seen.add(case)
            if {'strand', 'stocks', 'fuel', 'unvis'} <= seen:
                break
        if {'strand', 'stocks', 'fuel', 'unvis'} <= seen:
            break
    assert {'strand', 'stocks', 'fuel', 'unvis'} <= seen, ('e: a case never met', seen)
    import rrnav as _M          # (rrgal's Run ticks THAT module, not __main__)
    gl = vars(_M)
    for red in (False, True):
        keep = gl['lane_jcost']
        if red:
            gl['lane_jcost'] = lambda nv: 0     # red: the rule off - the lane taken
        try:
            r = rrgal.Run(0x2A17, 'CORSAIR', 1, jfuel=0)
            r.step(0)
            assert r.lane(r.g['nodes'][r.node]['nb'][0])
            _, ev = r.step(0)
            nv = NavView(r.st.nav)
        finally:
            gl['lane_jcost'] = keep
        refused = ev.refuse == RF_NOJFUEL and nv.mode == NM_AREA and nv.llen == 0
        assert refused != red, ('d', red)
    # g: one stocking rule (27.5: a fuel node's first station always, the
    #    others under the system's byte 15, none off a fuel node)
    k = 0
    for seed in range(0, 65536, 997):
        for poi in range(4):
            for tier in range(8):
                for model, fac in ((0, 0), (rrgal.M_REFINERY, 1), (0, _SH.STN_NUM['pirate'])):
                    for fodds, first in ((0, False), (0, True), (rrgal.JSTOCK2, False), (rrgal.JSTOCK2, True)):
                        a_ = _SH.station_jstock(seed, poi, tier, model, fac, fodds=fodds, first=first)
                        b_ = not _SH.station_rec(seed, poi, tier, model, fac, fodds=fodds,
                                                 first=first)['svc'] & _SH.SVC_JFUEL
                        assert a_ == b_, ('g', seed, poi, tier, model, fac, fodds, first)
                        assert a_ == bool(fodds and (first or _SH.station_jamt(
                            seed, poi, tier, model, fac, fodds=fodds, first=False))), 'g: the rule'
                        k += 1
    assert k > 4096


def launch_proofs(sy):
    """(1) From every station of KESTREL: after launch() the station is
    LAUNCH_HU dead behind, the speed half of speed_max, the nose pointing
    outward from the light (dot > 0), and 200 ticks of plain flight leave the
    station farther behind with no bump. (2) EVT_LAUNCH records and replays
    through play_system. (3) The DRIVE by class: a J press out of contact
    spools for (drive >> 2) + 9 ticks - 36 at today's 109, 22 at the KITE's
    55. RED ARM: a launch facing the station (L ahead) bumps it."""
    keep = S.LAYOUT
    S.use_layout(22)
    try:
        stations = [i for i, p in enumerate(sy['pois']) if p['kind'] == S.K_STATION]
        assert stations
        lp = ppos(sy['pois'][sy['light']])
        for at in stations:
            st = new_flight(sy)
            launch(st, sy, at)
            assert st.L == [0, 0, (-LAUNCH_HU) << 8] and st.pspeed == st.pstat.speed_max >> 1
            P = ppos(sy['pois'][at])
            out = [P[c] - lp[c] for c in range(3)]
            nose = [st.WX[2], st.WY[2], st.WZ[2]]
            assert sum(a * b for a, b in zip(out, nose)) > 0, ('launch faces in', at)
            r0 = st.lrange
            for _ in range(200):
                nav_tick(st, sy, 0)
                S.tick(st, 0)
                assert not st.events & S.EV_BUMP, ('launch: bumped', at)
            assert st.lrange > r0, ('launch: not leaving', at, r0, st.lrange)
        # (2) the event in a recording
        st0 = new_flight(sy)
        data, fin = record_system(st0, [0] * 300, sy, events={10: [(S.EVT_LAUNCH, bytes([stations[0]]))]})
        ok, msg, end = play_system(data)
        assert ok and S.pack(end) == S.pack(fin), msg
        assert NavView(fin.nav).here == stations[0]
        # (3) the drive
        for drive, want in ((S.DRIVE_STD, 36), (55, 22), (145, 45)):
            st = new_flight(sy)
            st.pstat.drive = drive
            nv = NavView(st.nav)
            tgt = next(i for i, p in enumerate(sy['pois']) if i != nv.here and p['kind'] == S.K_STATION
                       or i != nv.here and is_body(p))
            nv.sel = tgt
            nav_tick(st, sy, 0)             # the first tick (NVF_START)
            nav_tick(st, sy, K_JUMP << 8)
            assert nv.mode == NM_SPOOL and nv.timer == want, (drive, nv.mode, nv.timer, want)
        # RED ARM: the station put AHEAD at launch is bumped
        st = new_flight(sy)
        launch(st, sy, stations[0])
        st.L = [0, 0, LAUNCH_HU << 8]
        st.lrange = S.rlen(0, 0, LAUNCH_HU)
        r0 = st.lrange
        for _ in range(200):
            nav_tick(st, sy, 0)
            S.tick(st, 0)
        assert st.lrange < r0 or st.pspeed == 0, 'red arm: a launch facing the station did not close on it'
    finally:
        S.use_layout(keep)


def _arrival_fly(st, sy, dest, rec):
    """J to dest from an AREA; True on an arrival there. rec gets each
    frame's (mode, the planet backdrop's phase or None)."""
    spine_step(st, sy, 0, CHARGE_T + 2)
    NavView(st.nav).sel = dest
    spine_step(st, sy, 0x2000, 1)
    if NavView(st.nav).mode not in (NM_SPOOL, NM_JUMP):
        return False

    def frame():
        nv = NavView(st.nav)
        tabs = [None if s is None else (s[0], s[2])
                for s in (body_sky(p, nv.P) for p in sy['pois'])]
        pk = nav_packet(st, sy, T.ADAPTERS['cga'], 'jump' if nv.mode == NM_JUMP else 'system', tabs)
        bd = pk['bd']
        rec.append((nv.mode, None if bd is None or bd[0][0] != 2
                    else struct.unpack('<bbBb', bd[2])))
    jumped = False
    nv = NavView(st.nav)
    nv.flags = nv.flags | NVF_OVERLAY   # (the overlay ON through the jump:
    for _ in range(4000):               # out of subspace it is OFF, 17.6)
        spine_step(st, sy, 0, 1)
        nv = NavView(st.nav)
        frame()
        if jumped and nv.mode != NM_JUMP:
            assert not nv.flags & NVF_OVERLAY, ('the overlay ON out of '
                                                'subspace', nv.mode, rec[-1:])
        jumped = jumped or nv.mode == NM_JUMP
        if jumped and nv.mode == NM_AREA:
            for _ in range(3):
                frame()
                spine_step(st, sy, 0, 1)
            return nv.here == dest
    return False


def _arrival_sure(st, sy, dest, rec):
    """_arrival_fly with the seed walked past interceptions."""
    import copy
    for k in range(1, 400):
        t = copy.deepcopy(st)
        t.seed = (st.seed + k * 7919) & 0xFFFF
        r = []
        if _arrival_fly(t, sy, dest, r):
            st.__dict__.update(t.__dict__)
            rec.extend(r)
            return True
    return False


def _view_W(fwd, roll, yaw, pitch):
    """A view W (rrnav's: W[a][c] = player axis c's world component a) whose
    nose was put on world direction fwd, rolled by `roll`, then yawed and
    pitched by the SHIP'S OWN axes (degrees) - the planet then sits off the
    centre by the turn, the opposite way. s2.14, rounded."""
    def un(v):
        n = math.sqrt(sum(c * c for c in v))
        return [c / n for c in v]

    def rot(a, b, t):                   # a, b turned by t in their own plane
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        return ([c * a[k] + s * b[k] for k in range(3)],
                [c * b[k] - s * a[k] for k in range(3)])
    z = un(fwd)
    up = [0.0, 0.0, 1.0] if abs(z[2]) < 0.9 else [1.0, 0.0, 0.0]
    x = un([z[1] * up[2] - z[2] * up[1], z[2] * up[0] - z[0] * up[2],
            z[0] * up[1] - z[1] * up[0]])            # right = nose x up
    y = [x[1] * z[2] - x[2] * z[1], x[2] * z[0] - x[0] * z[2],
         x[0] * z[1] - x[1] * z[0]]                  # up = right x nose (look_at)
    x, y = rot(x, y, roll)
    x, z = rot(x, z, yaw)               # yaw about the ship's y
    y, z = rot(y, z, pitch)             # pitch about its x
    return [[T.rnd(16384 * v[a]) for v in (x, y, z)] for a in range(3)]


def night_holds(sy, red=False):
    """Group 15 (REGULUS-SPEC 17.9, 2026-12-07): A PLANET'S LIT SIDE IS THE
    WORLD'S. From points about each planet of sy, the view put on it at
    several rolls and then YAWED and PITCHED by the ship's own axes through
    the view (+-30 and +-20 degrees: the disc from edge to edge), bd_fields'
    phase and night: the PHASE one value everywhere; the night's ANGLE on
    the glass held - along the centre lines within the s.7 vectors' own
    steps (q) and W's rounding (NH_TOL), and off them within the turn's own holonomy
    (yawing then pitching IS a small roll of the sky about the eye line,
    0.6 |yaw x pitch| radians) - and a ROLL turning it one for one. red:
    the old rule (the light with its z dropped) in bd_fields' place, which
    must fail. -> (views checked, the worst deviation in degrees)."""
    import struct
    NH_TOL = 0.5                        # W's own rounding
    global night_vec
    keep = night_vec
    if red:
        night_vec = lambda L, v, s: ((-L[0]) >> 7, L[1] >> 7)  # noqa: E731
    try:
        n, worst = 0, -99.0
        for pi, p in enumerate(sy['pois']):
            if p['kind'] != K_PLANET:
                continue
            Pp = ppos(p)
            for off in ([9000, 2000, 1500], [-7000, 6000, -2500], [3000, -9000, 4000],
                        [-2000, -3000, -9000]):
                E = [Pp[c] - off[c] for c in range(3)]
                d = eye_dir(p, E)

                def fields(roll, yaw, pitch):
                    W = _view_W([x / 16384 for x in d], roll, yaw, pitch)
                    b = bd_fields(sy, pi, d, 500, W, True, d)[2]
                    nx, ny, _, ph = struct.unpack('<bbBb', b)
                    return math.degrees(math.atan2(ny, nx)), ph, (nx, ny)

                def dev(a, b):
                    return abs((a - b + 180) % 360 - 180)

                def q(v):                       # a floored s.7 vector's own
                    return math.degrees(math.atan2(1.42, math.hypot(*v)))   # error
                a0, ph0, nv0 = fields(0, 0, 0)
                if math.hypot(*nv0) < 24:
                    continue                    # (nearly full or new: no side)
                for roll in (0, 35, -70, 150):
                    ar, phr, nvr = fields(roll, 0, 0)
                    assert phr == ph0, ('the phase moved with a roll', p['name'], roll)
                    # (_view_W's +r turns the ship's x toward its y, so the
                    # sky turns the other way: +r on the glass, whose y is
                    # down)
                    dr = dev(ar, a0 + roll)
                    assert dr <= q(nv0) + q(nvr) + NH_TOL, (
                        'a roll did not turn the night one for one', p['name'], off, roll, a0, ar)
                    for yaw in range(-30, 31, 5):
                        for pitch in range(-20, 21, 5):
                            a, ph, nv_ = fields(roll, yaw, pitch)
                            assert ph == ph0, ('the phase moved', p['name'], yaw, pitch)
                            hol = 0.6 * math.degrees(math.radians(abs(yaw)) *
                                                     math.radians(abs(pitch)))
                            e = dev(a, ar) - hol - q(nvr) - q(nv_)
                            worst = max(worst, e)
                            assert e <= NH_TOL, ('the lit side moved with the view', p['name'],
                                                 off, roll, yaw, pitch, ar, a)
                            n += 1
        return n, worst
    finally:
        night_vec = keep


def arrival_phases(sy):
    """Group 14: from every POI to every other planet, the planet
    backdrop's fields (phase and night) from the last JUMP frame to the
    first AREA frame are identical. A frame whose backdrop is another POI
    (the area's first pick is not the planet) is not a phase and is
    skipped. -> the number of arrivals checked."""
    st = new_flight(sy, seed=3)
    spine_step(st, sy, 0, 40)
    planets = [i for i, p in enumerate(sy['pois']) if p['kind'] == K_PLANET]
    routes = 0
    for a in range(len(sy['pois'])):
        if NavView(st.nav).here != a:
            assert _arrival_sure(st, sy, a, []), ('cannot reach', a)
        for b in planets:
            if b == a:
                continue
            rec = []
            assert _arrival_sure(st, sy, b, rec), ('route not flown', a, b)
            last = max(k for k, (m, _) in enumerate(rec) if m == NM_JUMP)
            first = next(k for k, (m, _) in enumerate(rec) if k > last and m == NM_AREA)
            seen = {v for _, v in rec[last:first + 1] if v is not None}
            assert len(seen) == 1, (sy['pois'][a]['name'], sy['pois'][b]['name'],
                                    [v for _, v in rec[last:first + 1]])
            routes += 1
            assert _arrival_sure(st, sy, a, [])
    # ...and an ABORT out of subspace (J mid-jump): the overlay OFF too
    import copy
    t = copy.deepcopy(st)
    spine_step(t, sy, 0, CHARGE_T + 2)
    NavView(t.nav).sel = planets[0] if NavView(t.nav).here != planets[0] else planets[-1]
    spine_step(t, sy, 0x2000, 1)
    for _ in range(4000):
        spine_step(t, sy, 0, 1)
        if NavView(t.nav).mode == NM_JUMP:
            break
    nv = NavView(t.nav)
    assert nv.mode == NM_JUMP, ('no jump to abort', nv.mode)
    nv.flags = nv.flags | NVF_OVERLAY
    spine_step(t, sy, 0x2000, 1)
    nv = NavView(t.nav)
    assert nv.mode == NM_DROP and not nv.flags & NVF_OVERLAY, (
        'an abort out of subspace left the overlay on', nv.mode, nv.flags)
    return routes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', nargs='?', default='')
    ap.add_argument('file', nargs='?', default='')
    ap.add_argument('--selfcheck', action='store_true')
    ap.add_argument('--at', default='HIGHDOCK')
    ap.add_argument('--from', dest='a', default='HIGHDOCK')
    ap.add_argument('--to', dest='b', default='GORSE')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--seeds', type=int, default=4000)
    ap.add_argument('--out', default='nav-pics')
    ap.add_argument('--adapters', default='cga,herc,planar16')
    a = ap.parse_args()
    if a.selfcheck or a.cmd == 'selfcheck':
        return selfcheck()
    if a.cmd == 'sky':
        return sky_report(KESTREL, poi_index(KESTREL, a.at))
    if a.cmd == 'nudge':
        return nudge_report(KESTREL)
    if a.cmd == 'jump':
        return jump_report(KESTREL, a.a, a.b, a.seed)
    if a.cmd == 'roll':
        return roll_report(KESTREL, a.seeds)
    if a.cmd == 'costs':
        return print_costs()
    if a.cmd == 'bytes':
        b = system_bytes(KESTREL)
        print('KESTREL: %d bytes (%d head, %d x %d POIs, %d x %d zones, %d x %d tables, %d x %d names)'
              % (len(b), SYS_HEAD, len(KESTREL['pois']), POI_BYTES, len(KESTREL['zones']), ZONE_BYTES,
                 len(KESTREL['encs']), ENC_BYTES, len(KESTREL['pois']), NAME_BYTES))
        return
    if a.cmd == 'reach':
        return reach_report(KESTREL)
    if a.cmd == 'tunables':
        for name, val, unit, why in TUNABLES:
            print('%-14s %7d %-12s %s' % (name, val, unit, why))
        return
    if a.cmd == 'block':
        lay, total = nav_block_layout()
        for name, at, sz in lay:
            print('%3d  %-7s %3d' % (at, name, sz))
        print('NAV block: %d bytes of %d' % (total, RRNV_MAX))
        return
    if a.cmd == 'emit':
        print(emit(a.out if a.out != 'nav-pics' else 'build/rrgen'))
        return
    if a.cmd == 'pack':
        data = pack_systems([KESTREL])
        with open(a.out if a.out != 'nav-pics' else 'build/SYSTEMS.RRD', 'wb') as f:
            f.write(data)
        print('SYSTEMS.RRD: %d bytes, %d system(s)' % (len(data), 1))
        return
    if a.cmd == 'play':
        ok, msg, _ = play_system(open(a.file, 'rb').read())
        print(msg)
        return 0 if ok else 1
    if a.cmd == 'endskirm':             # (18.26.5.1's DEBUG note) a debug build's END FIGHT
        card, fight, ok, msg, _, dl = endskirm_find(open(a.file, 'rb').read())
        if ok:
            import rrenc
            print('%s %s, chain delays %s: %s' % (rrenc.R_PILOTS[card], 'ALL' if not fight else
                                                  '%d/3' % fight, dl or 'none', msg))
        else:
            print('not a debug END FIGHT this replays: %s' % msg)
        return 0 if ok else 1
    if a.cmd == 'pics':
        for p in pics(a.out, tuple(a.adapters.split(','))):
            print(p)
        return
    ap.print_help()


if __name__ == '__main__':
    main()
