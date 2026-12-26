#!/usr/bin/env python3
"""Floppy Flipper's reference physics model. INTEGERS ONLY.

This file is the SPECIFICATION the 8088 assembly is written to, and the thing
the browser build's JavaScript is a line-for-line port of (trace_check.js
proves the port step for step). Nothing here uses a float, a divide, a square
root or a trig call at run time: adds, compares, shifts, table lookups, and
16 x 16 -> 32-bit signed multiplies.

FORMATS
  space      SQUARE ("true") units: x = world pixels, y = world lines x 1.2,
             because a 320x200 pixel is 1.2 times as tall as it is wide. The
             table is 320 x 720 units. y grows DOWN the table.
  position   x, y: unsigned, 8 fraction bits ("16.8", 24 bits used).
  velocity   vx, vy: signed 8.8 units a STEP.
  angle      1024ths of a turn, 0 = +x, growing toward +y (clockwise on the
             screen). SIN[] and COS[] are 1024 entries of signed 1.14.
  normal     an index 0..63 into NORMX[]/NORMY[] (signed 1.14), index i at
             i/64 of a turn in true space.
  shifts     every >> is ARITHMETIC (it floors, also for negatives), exactly
             as SAR does and as Python's and JavaScript's >> do. Where a
             signed value is scaled down the model says how: r14/r16/r8 add
             half first (round to nearest), shr() rounds toward zero.
  products   no intermediate leaves signed 32 bits; `python3 ffsim.py --check`
             runs with every product asserted.

A LINE from a true y:  line = (((y >> 2) * 54613) >> 16) >> 6
             (y >> 2 is 10.6 and under 65536; 54613/65536 is 5/6; one MUL)
A MAP CELL   col = x >> 9, row = line >> 1 for 2 x 2 cells; the byte is 0 for
             free, else material << 6 | normal index (fftable.py).
A REGION     regions[(line >> 2) * 80 + (x >> 10)].

THE STEP (fixed; a whole number of them a displayed frame, never caught up
from a clock: 140 a second on VGA = 4 a frame at 35 fps; 120 on CGA, 100 on
Hercules, with build_constants() scaling the constants):
  1  flippers move. Key held: the rate grows by ACC_UP a step up to W_UP and
     the flipper stops dead at the top (5, 10, 15, 20, 25, 26... of 162: 64 ms).
     Released: it falls back at W_DN. The ACCELERATION is what gives aim: a
     ball on the flipper is hit again every step while the rate still grows,
     so it rides, and leaves along the face's normal where it finally gets
     ahead - early for a ball near the tip (thrown across the table), late
     for one near the hub (thrown straight up the table)
  2  gravity (G; G_RAMP on the ramp; G_LANE on a ball rising in an orbit lane), the hole's
     pull, drag (v -= v / 2^DRAG_SH, toward zero), the speed clamp
  3  move, then ONE map lookup at the new place. Solid, and moving into the
     surface: reflect about the stored normal with the material's
     restitution (none below REST_V, so a resting ball rests); a kicker adds
     its kick. The ball then leaves FROM WHERE THE STEP BEGAN along its new
     velocity; if that cell is solid too (a corner, a stair in the map) the
     new place is pushed out along the normal half a unit at a time.
     If no try finds free space the ball stays where the step began and is
     thrown back the way it came at half its speed (a head-on hit).
  4  each flipper whose box holds the ball: a tapered capsule in the
     flipper's own frame (two dot products with SIN/COS). The impulse uses
     the SURFACE'S velocity at the ball (angular step x arm), so a moving
     flipper throws, a held one cradles. The side of the flipper the ball was
     on last step is remembered: if it changes while the ball is alongside,
     the flipper swept through it (or it flew through), and it is put back on
     the side it came from.
  5  the moon, the region under the ball (rollovers, hole, wormholes, ramp
     mouth, drain...), the plunger
  6  the rules, on the events the step produced

SPEED    |v| is held under VMAX (6.1 units a step at 140 Hz = 860 units a
         second: the table's height in 0.85 s). The thinnest wall is 16 units
         thick once grown by the ball and its normal faces back through its
         first 8, so a step of under 8 cannot tunnel. A rate whose VMAX would
         pass 7.5 a step moves in two half steps (SUB_V).

INPUT    one byte a step: K_LEFT 1, K_RIGHT 2 (both right flippers),
         K_PLUNGE 4, K_NUDGE_L 8, K_NUDGE_R 16, K_NUDGE_U 32.
DETERMINISTIC: run(inputs) -> trace, and nothing else is read.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

K_LEFT, K_RIGHT, K_PLUNGE, K_NL, K_NR, K_NU = 1, 2, 4, 8, 16, 32
ST_PLAY, ST_HOLE, ST_WORM, ST_DRAINED, ST_OVER = 0, 1, 2, 3, 4
MAT_WALL, MAT_RUBBER, MAT_KICK = 1, 2, 3

(EV_WALL, EV_BUMPER, EV_SLING, EV_STANDUP, EV_DROP, EV_TOPLANE, EV_SPIN, EV_ORBIT, EV_ARCH, EV_HOLE,
 EV_WORM, EV_RAMP_IN, EV_RAMP_DONE, EV_RAMP_BACK, EV_INLANE, EV_OUTLANE, EV_KICKBACK, EV_DRAIN,
 EV_LAUNCH, EV_MOON, EV_FLIP, EV_FEED, EV_NUDGE, EV_EJECT, EV_SERVE, EV_LOCK, EV_MODE, EV_SINGULARITY,
 EV_HORIZON, EV_LANES, EV_ORBIT_DONE, EV_OVER, EV_SAVED, EV_TILT, EV_PLUNGE, EV_SKILL, EV_MODE_END,
 EV_BALL_END, EV_JACKPOT, EV_FINALE) = range(1, 41)
EV_NAMES = {v: k for k, v in list(globals().items()) if k.startswith("EV_")}
MODE_NAMES = ["", "TIME DILATION", "GRAVITY SHIFT", "LIGHTS OUT", "HAWKING RADIATION", "SPAGHETTIFICATION"]
MODE_GOALS = ["", "ALL SHOTS X2", "SHOOT THE HOLE 10000", "RAMP AND ORBITS X5", "BUMPERS 500 AND UP", "TARGETS 2500 EACH"]

CHECK = False                      # --check: assert every product stays in 32 bits


def m32(v):
    if CHECK:
        assert -2147483648 <= v <= 2147483647, v
    return v


# A product scaled back down is ROUNDED (add half, then shift): a plain shift
# floors, and a floor on a value that changes sign is a force - 1/256 a step,
# a sixth of gravity, always toward -x and -y.
def r14(v):
    return (m32(v) + 8192) >> 14


def r16(v):
    return (m32(v) + 32768) >> 16


def tdiv(a, b):
    """a / b toward zero, b > 0 (a signed divide as the 8086 does it)."""
    return a // b if a >= 0 else -((-a) // b)


def r8(v):
    return (m32(v) + 128) >> 8


def shr(v, n):
    """v / 2^n rounded TOWARD ZERO, so that drag and grip act alike both ways."""
    return v >> n if v >= 0 else -((-v) >> n)


# ------------------------------------------------------------------ tables --
SIN = [int(round(math.sin(2 * math.pi * i / 1024) * 16384)) for i in range(1024)]
COS = [SIN[(i + 256) & 1023] for i in range(1024)]
ATAN = [0] * 1024                  # [(ay << 5) | ax] -> 0..16, 64ths of a turn in the first quadrant
for _ay in range(32):
    for _ax in range(32):
        if _ax or _ay:
            ATAN[(_ay << 5) | _ax] = int(round(math.atan2(_ay, _ax) * 64 / (2 * math.pi)))


def tables():
    """The engine's fixed tables, for the browser build."""
    return dict(SIN=SIN, ATAN=ATAN)


# THE PLUNGER'S LAUNCH SPEEDS, sixteen a rate (8.8 a step): four NOTCHES of four PLACES, in the order
# of the pull. Every speed of a notch sends the ball to that notch's destination - the right top
# lane, the middle, the left, then round the arch and down the left orbit lane - and each by its
# own path. FOUND, not designed, by `checks.py --plunger` (which prints this table): see PL_SUB.
# Each is also a FAIR START: by itself the ball goes down its notch's lane, at most once more back
# through it, into no other, and collects no more than half a skill shot before it has left the
# top (checks.py: PL_ENTRIES, PL_POINTS; three at 120 do "a bit" more - 1338, 1367, 1428 - because
# that rate has no four such paths a notch otherwise). Where a notch has fewer than four paths that
# are fair, a speed stands in two places: 1302 at 140, 1358 at 120.
PL_FOUND = {
    140: (1200, 1203, 1220, 1234, 1264, 1266, 1268, 1280, 1302, 1302, 1305, 1317, 1322, 1336, 1494, 1567),
    120: (1338, 1347, 1358, 1358, 1364, 1367, 1368, 1428, 1440, 1445, 1458, 1461, 1482, 1484, 1733, 1823),
    100: (1692, 1703, 1718, 1719, 1730, 1743, 1749, 1753, 1807, 1809, 1814, 1828, 1845, 1869, 1903, 2169),
    70: (2491, 2508, 2525, 2549, 2556, 2563, 2634, 2656, 2658, 2682, 2749, 2769, 2800, 2890, 2978, 2991),
    105: (1586, 1587, 1635, 1638, 1656, 1658, 1691, 1701, 1705, 1706, 1735, 1736, 1739, 1822, 1964, 2074),
}                                                         # (70: the page's trial rate; 105: rate_study's)


def build_constants(rate=140):
    """Every tunable, for a step rate. Tuned at 140; a speed (units a step)
    scales by 140/rate, an acceleration by its square, a time by rate/140."""
    v = 140.0 / rate

    def spd(x):
        return max(1, int(round(x * v)))

    def acc(x):
        return max(1, int(round(x * v * v)))

    def tim(x):
        return max(1, int(round(x / v)))

    # per-step FRACTIONS (a shift, or n/128) do not scale like speeds: at half the rate a step must
    # take twice the fraction. These give exactly the 140 Hz values at 140.
    def frac_sh(sh):                                     # v -= v >> sh
        return max(1, sh - int(round(math.log(v, 2))))

    def frac_n(n):                                       # v -= v * n / 128
        return max(1, int(round(n * v)))

    plv = list(PL_FOUND.get(rate) or (spd(x) for x in PL_FOUND[140]))  # (a rate nobody looked at: scaled, unchecked)
    K = dict(
        RATE=rate,
        G=acc(4),                  # gravity down the table, 8.8 a step^2 (4/256: 306 units/s^2)
        G_RAMP=acc(4),             # the same on the ramp level
        G_LANE=acc(1),             # gravity on a ball RISING in an orbit lane: a QUARTER of G. An ASSIST,
                                   # named as one. It was 0 in pass 2 and G in pass 3, and at G a shot
                                   # must enter a lane at 4 units a step of a flipper's 5.9 to make the
                                   # arch: only a tip shot timed inside 40 ms does, anything else stops
                                   # part-way and rolls back out. The table's gravity is sized for the
                                   # scroll, not for a 380-line climb; this is what the climb costs.
        RAMP_AX=acc(2),            # the ramp's own slope, along -x, on its crossing
        DRAG_SH=frac_sh(11),              # v -= v / 2048 a step (toward zero)
        VMAX=spd(1568),            # 6.1 units a step
        SUB_V=1930,                # above 7.5 a step moves in two halves (never at 140 Hz)
        E_WALL=115,                # restitution x 256: 0.45
        E_RUBBER=166,              # 0.65
        E_KICK=128,
        E_FLIP=90,                 # 0.35 off a flipper
        SKIN=24,                   # a ball within 0.09 of a flipper's face is on it
        FLIP_REST=spd(128),        # a ball landing on a still flipper at under 0.5 a step does not bounce
        FRIC_N=frac_n(2),               # a flipper's rubber takes 2/128 of the sliding speed a step in
                                   # contact. It was 5, and it was a BRAKE: a ball crept down a flipper
                                   # in a second. At 2 it comes down a resting flipper in 0.58 s and a
                                   # held one in 0.72 s; a ball sliding with no grip at all takes 0.50
                                   # and 0.64, and one rolling without slipping 7/5 of the time a
                                   # frictionless one would.
        KICK_MIN=spd(52),          # a bumper fires when hit at 0.2 a step or more
        BUMP_V=spd(900),           # a bumper's exit speed along its normal: 3.5
        SLING_MIN=spd(300),        # a slingshot fires only when hit at 1.2 a step or more
        SLING_V=spd(700),          # ... and then throws at 2.7
        MOON_V=spd(730),
        REST_V=spd(33),            # slower than this into a surface: it does not bounce
        CREEP_V=spd(52),           # ... and under this across it, it is eased downhill (see move)
        PUSH_SH=7,                 # push out half a unit a try (16384 >> 7 = 128)
        PUSH_MAX=20,
        # flippers: progress p runs 0 (rest) .. SWING (up), in 1024ths of a turn
        SWING=[162, 162, 205],     # 57, 57 and 72 degrees
        W_UP=spd(26), ACC_UP=acc(5), W_DN=spd(7), ACC_DN=acc(2),
        # THE FLIPPER'S RANGE (fourth pass). A person cannot tap shorter than the 60 ms stroke, so the
        # length of a tap cannot be the control; WHERE the ball is on the flipper is. On the first
        # step of a stroke with the ball in the flipper's box, u - the ball's distance from the pivot
        # along the flipper (8.8, never below 0) - fixes a CAP on the speed that stroke may leave the
        # ball with:  CAP0 + u*CAP_K1/256 up to CAP_U1, and CAP_K2/256 a unit beyond. 0.9 a step
        # over the pivot, 1.8 at 4 units, 2.7 at 8 (a lob a third of the table high), 4.9 at 12, and
        # past VMAX - no cap - from 14 units out: the hole's shots, the ramp, the orbits and the
        # tip's hard shot are untouched. A stroke that starts with the ball outside the box (a
        # flipper already moving when the ball arrives) is capped by where it was then all the same.
        # CAP0 = 0 switches the whole thing off.
        CAP0=spd(230), CAP_U1=8 * 256, CAP_K1=spd(58), CAP_K2=spd(141),
        WCAP_K=17, WCAP_MIN=spd(4),
        W_SOFT=spd(0), ACC_UP2=acc(5),   # a SOFT START, off: below the rate W_SOFT a held flipper gains
                                   # ACC_UP a step, above it ACC_UP2. (2, 14, 6) puts the tap pass at
                                   # taps of 36-64 ms, which a hand can do, and costs the orbits' windows;
                                   # the page's "soft start" button tries it. See checks.txt (i).
        K_W=402,                   # 2 pi / 1024 in 0.16: angle units a step -> radians a step
        FBOX=68 * 256,             # a flipper's test box, either side of its pivot
        # CHEAPER-STRIKE SWITCHES, BOTH OFF (0 = the model as ported; see sim/STEP-COST.md, section 3)
        FBOX_FIT=1,                # 1: a flipper's box is its own swept shape plus FBOX_PAD, not FBOX
        FBOX_PAD=22 * 256,         #    ball 8 + the flipper's half-thickness 7 + a step's travel 7
        CAP_SCALE=0,               # 1: the stroke's cap is one scale (v * cap / m), not the loop of v -= v >> 3
        # the hole
        CAP_R=7 * 256, CAP_V=spd(1140), WELL_G=acc(1), WELL_G_IN=acc(3), DISK_R=40 * 256,
        HOLE_HOLD=tim(420), HOLE_COOL=tim(110), EJECT_VX=spd(78), EJECT_VY=spd(313),
        # wormholes
        WORM_R=9 * 256, WORM_HOLD=tim(350), WORM_COOL=tim(140), WORM_V=spd(522),
        # the ramp
        RAMP_VMIN=spd(104),
        # the scoop at an orbit lane's foot: a falling ball is slowed to this
        FOOT_V=spd(256),
        # spinners
        SPIN_UNIT=13312, SPIN_DECAY=frac_sh(6),
        # THE PLUNGER IS FOUR NOTCHES OF FOUR PLACES (the fifth play test: half a pull already went
        # round to the left orbit, and the top lanes could not be chosen; then, the notches played:
        # "pick, at each position depending how far you are into that position, from a list of exact
        # launch speeds that result in the same upper lane"). A pull is PL_MAX = 16 * PL_SUB steps
        # long, and the launch speed is not a slope but one of sixteen, by the place the charge has
        # reached:
        #   i = (charge - 1) // PL_SUB       0 a tap ... 15 a full pull;  speed PL_V[i]
        #   the NOTCH is i >> 2 (PL_STEP = 4 * PL_SUB steps each): 0 the right top lane, 1 the
        #   middle, 2 the left, 3 round the arch and down the left orbit lane
        #   the PLACE in the notch is i & 3: the same destination by another path
        # PL_V is FOUND, not designed (PL_FOUND above, by rate): what a ball does round the arch and
        # among the lane guides turns on 1/256 of a unit a step, so no slope of speeds gives a lane a
        # run of pulls. A launch therefore always starts from the same place (ball_step sets x and y)
        # and every speed is one that was looked for. checks.py (n) holds every rate to it; a change
        # to the walls above line 150 means looking again (sim/checks.py --plunger).
        PL_SUB=tim(10), PL_STEP=4 * tim(10), PL_MAX=16 * tim(10), PL_REST=4 * 256,
        PL_V=plv,
        KB_VY=spd(1390), KB_VX=spd(33),
        NUDGE=spd(147), NUDGE_COOL=tim(40), TILT_ADD=tim(420), TILT_MAX=tim(1000),
        SERVE_T=tim(100), BONUS_T=tim(350), BONUS_MIN=tim(70), DROP_RESET=tim(140), SAVE_T=tim(1400),
        MODE_T=tim(2800), SKILL_T=tim(700), ORBIT_WIN=tim(520),
        # THE SINGULARITY (rules(), RULES.md): the beat before a probe is let go, the total's stay, and
        # how a probe is let go: a push down of half a unit a step, and the middle one a nudge to the
        # left. The outer two fall straight onto the middle of their flippers; the middle one would
        # fall straight between them. FOUND and proved by checks.py (p), as the plunger's launches are
        FIN_T=tim(210), FIN_TOT=tim(560), FREE_VY=spd(128), FREE_VX=spd(40),
    )
    return K


class Sim:
    """One game on one compiled table. All state is integers."""

    def __init__(self, table, K=None):
        self.T = table
        self.K = K or build_constants(140)
        t = table
        D = t["data"]
        self.COLS, self.ROWS = t["cols"], t["rows"]
        self.CSH = {2: 9, 4: 10}[t["cell"][0]]            # x >> CSH is the cell column
        self.RSH = {2: 7, 4: 8}[t["cell"][1]]             # lines.6 >> RSH is the cell row
        self.MAP0, self.MAP1, self.REGS = D["map0"], D["map1"], D["regions"]
        self.NORMX = [n[0] for n in t["normals"]]
        self.NORMY = [n[1] for n in t["normals"]]
        self.R = t["regions"]
        self.GATE = None
        self.DROPS = []
        for p in t["patches"]:
            rec = (p["cx0"], p["cy0"], p["cw"], p["ch"], D[p["blob"]])
            if p["kind"] == "gate":
                self.GATE = rec
            else:
                self.DROPS.append(rec)
        self.BANK = (min(p[0] for p in self.DROPS), min(p[1] for p in self.DROPS),
                     max(p[0] + p[2] for p in self.DROPS), max(p[1] + p[3] for p in self.DROPS))
        self.FL = []
        for i, f in enumerate(t["flippers"]):
            self.FL.append(dict(px=f["px"], py=f["py"], len=f["len"], rest=f["rest"], dir=f["dir"], rb=f["rb"],
                                rt=f["rt"], taper=f["taper"], tsin=f["tsin"], tcos=f["tcos"],
                                key=K_LEFT if f["key"] == "L" else K_RIGHT,
                                swing=self.K["SWING"][i]))
        for F in self.FL:                                # FBOX_FIT's box: the swept flipper, plus FBOX_PAD
            xs, ys = [0], [0]
            for p in list(range(0, F["swing"], 4)) + [F["swing"]]:
                a = (F["rest"] + F["dir"] * p) & 1023
                xs.append(r14(F["len"] * COS[a]))
                ys.append(r14(F["len"] * SIN[a]))
            pad = self.K["FBOX_PAD"]
            F["bx0"], F["bx1"], F["by0"], F["by1"] = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
        self.reset()

    # ------------------------------------------------------------ state ---
    def reset(self):
        self.t = 0
        self.x = self.y = self.vx = self.vy = 0
        self.level = 0
        self.state = ST_DRAINED
        self.timer = 1                                   # serve on the first step
        self.gate = 1                                    # 1 open (a ball is in the plunger lane)
        self.drops = 0x7F                                # bit i: HORIZON target i is up
        self.drop_t = 0
        self.fp = [0, 0, 0]                              # flipper progress, 0..SWING
        self.fw = [0, 0, 0]                              # its rate, signed
        self.fd = [0, 0, 0]                              # what it moved this step
        self.fcap = [0, 0, 0]                            # this stroke's speed cap, 0 until it meets the ball
        self.fside = [0, 0, 0]                           # the side the ball was on: -1, 0 (unknown), +1
        self.keys = 0
        self.lastkeys = 0
        self.charge = 0
        self.reg = 0                                     # the region under the ball
        self.cool_hole = 0
        self.cool_worm = 0
        self.worm_to = 0
        self.hole_serve = 0                              # the rules: after the hold, serve rather than eject
        self.ejects = 0
        self.spin_v = [0, 0]
        self.spin_a = [0, 0]
        self.moon = 3
        self.nudge_cool = 0
        self.hitdrop = -1
        self.reverts = 0                                 # times the step fell back to where it began
        self.ev = []
        # the rules' state
        self.score = 0
        self.ball = 1
        self.balls = 3                                   # a game's (the options: FLIPPER-SPEC 95.5)
        self.mult = 1
        self.lanes = 0
        self.lock_lit = 0
        self.locks = 0
        self.hole_lit = 0
        self.mode = 0
        self.mode_t = 0
        self.next_mode = 1
        self.kickback = 1
        self.save_t = 0
        self.saved = 0                                   # 1: this ball was served by a ball save, and gets none
        self.tilt_m = 0
        self.tilted = 0
        self.orb_side = 0
        self.orb_t = 0
        self.last_orbit = -1
        self.bonus = 0
        self.last_bonus = 0
        self.bonus_hold = 0                              # the end-of-ball count is on show: a key ends it
        self.skill_t = 0
        self.skill_lane = 0
        self.hawk = 1
        self.fin = 0                                     # the Singularity: 0 none; 1..3 the probe in play, or
                                                         # the next to be let go; 4 its total is on show
        self.fin_v = 0                                   # what the open hole pays now; at 4, the total
        self.fin_s0 = 0                                  # the score as the third lock found it

    # ----------------------------------------------------------- lookups --
    def line(self, y):
        return (((y >> 2) * 54613) >> 16) >> 6

    def cell(self, level, x, y):
        cx = x >> self.CSH
        row = (((y >> 2) * 54613) >> 16) >> self.RSH
        if cx < 0 or cx >= self.COLS or row < 0:
            return 0x40 | 16
        if row >= self.ROWS:
            row = self.ROWS - 1
        if level:
            return self.MAP1[row * self.COLS + cx]
        c = self.MAP0[row * self.COLS + cx]
        if c:
            return c
        if self.gate == 0:
            g = self.GATE
            if cx >= g[0] and row >= g[1] and cx < g[0] + g[2] and row < g[1] + g[3]:
                c = g[4][(row - g[1]) * g[2] + (cx - g[0])]
                if c:
                    return c
        if self.drops:
            b = self.BANK
            if cx >= b[0] and row >= b[1] and cx < b[2] and row < b[3]:
                for i in range(7):
                    if self.drops & (1 << i):
                        g = self.DROPS[i]
                        if cx >= g[0] and row >= g[1] and cx < g[0] + g[2] and row < g[1] + g[3]:
                            c = g[4][(row - g[1]) * g[2] + (cx - g[0])]
                            if c:
                                self.hitdrop = i
                                return c
        return 0

    def region(self, x, y):
        ln = (((y >> 2) * 54613) >> 16) >> 6
        i = (ln >> 2) * 80 + (x >> 10)
        if i < 0 or i >= 12000:
            return 0
        return self.REGS[i]

    def dir64(self, dx, dy):
        ax = dx if dx >= 0 else -dx
        ay = dy if dy >= 0 else -dy
        while ax > 31 or ay > 31:
            ax >>= 1
            ay >>= 1
        q = ATAN[(ay << 5) | ax]
        if dx < 0:
            q = 32 - q
        if dy < 0:
            q = 64 - q
        return q & 63

    def emit(self, code, arg=0):
        self.ev.append((code << 8) | arg)

    # ---------------------------------------------------------- flippers --
    def flippers_move(self, keys):
        K = self.K
        for i in range(3):
            F = self.FL[i]
            w = self.fw[i]
            if (keys & F["key"]) and not self.tilted:
                w += K["ACC_UP"] if w < K["W_SOFT"] else K["ACC_UP2"]
                if w > K["W_UP"]:
                    w = K["W_UP"]
                if self.fcap[i] and K["WCAP_K"]:         # a capped stroke is a SLOW stroke (see CAP0)
                    wl = (self.fcap[i] * K["WCAP_K"]) >> 10
                    if wl < K["WCAP_MIN"]:
                        wl = K["WCAP_MIN"]
                    if w > wl:
                        w = wl
            else:
                if w > 0:
                    w = 0                                # let go: the drive is gone at once, it starts back down
                w -= K["ACC_DN"]
                if w < -K["W_DN"]:
                    w = -K["W_DN"]
            p0 = self.fp[i]
            p = p0 + w
            if p >= F["swing"]:
                p = F["swing"]
                w = 0
            if p <= 0:
                p = 0
                w = 0
            self.fp[i] = p
            self.fw[i] = w
            self.fd[i] = p - p0
            if p <= p0:
                self.fcap[i] = 0                         # the stroke is over: the next one sets its own cap

    def flipper_hit(self, i):
        K = self.K
        F = self.FL[i]
        rx = self.x - F["px"]
        ry = self.y - F["py"]
        box = K["FBOX"]
        if K["FBOX_FIT"]:                                # a switch, off: the box that fits this flipper
            out = rx < F["bx0"] or rx > F["bx1"] or ry < F["by0"] or ry > F["by1"]
        else:
            out = rx < -box or rx > box or ry < -box or ry > box
        if out:
            self.fside[i] = 0
            return
        a = (F["rest"] + F["dir"] * self.fp[i]) & 1023
        c = COS[a]
        s = SIN[a]
        u = r14(rx * c + ry * s)                   # along the flipper, 8.8
        wv = r14(ry * c - rx * s)                  # across it; + is the side the angle grows toward
        aw = wv if wv >= 0 else -wv
        ln = F["len"]
        if self.fd[i] > 0 and self.fcap[i] == 0 and K["CAP0"]:
            # A STROKE BEGINS with the ball in this flipper's box: where the ball is along it sets
            # the most speed this stroke may leave it with (see CAP0)
            uu = u if u > 0 else 0
            if uu <= K["CAP_U1"]:
                self.fcap[i] = K["CAP0"] + ((uu * K["CAP_K1"]) >> 8)
            else:
                self.fcap[i] = K["CAP0"] + ((K["CAP_U1"] * K["CAP_K1"]) >> 8) + (((uu - K["CAP_U1"]) * K["CAP_K2"]) >> 8)
        side = self.fside[i]
        hit = 0
        nx = ny = depth = 0
        if u >= 0 and u <= ln:
            r = F["rb"] - (r16(u * F["taper"]))
            sn = 1 if wv >= 0 else -1
            if side != 0 and sn != side:                 # the centre line passed through the ball
                sn = side
                depth = r + aw
                hit = 1
            elif aw < r + K["SKIN"]:                     # touching, or a hair off: still in contact
                depth = r - aw if aw < r else 0
                hit = 1
            # the face's normal: square to the centre line, leant toward the tip by the taper
            if sn > 0:
                nx = r14(c * F["tsin"] - s * F["tcos"])
                ny = r14(s * F["tsin"] + c * F["tcos"])
            else:
                nx = r14(c * F["tsin"] + s * F["tcos"])
                ny = r14(s * F["tsin"] - c * F["tcos"])
            self.fside[i] = sn
        else:
            self.fside[i] = 0
            du = u
            r = F["rb"]
            if u > 0:
                du = u - ln
                r = F["rt"]
            ad = du if du >= 0 else -du
            if ad < r and aw < r and m32(du * du + wv * wv) < r * r:
                dxw = r14(du * c - wv * s)
                dyw = r14(du * s + wv * c)
                n = self.dir64(dxw, dyw)
                nx = self.NORMX[n]
                ny = self.NORMY[n]
                depth = r - (r14(dxw * nx + dyw * ny))
                if depth < 0:
                    depth = 0
                hit = 1
        if not hit:
            return
        wk = F["dir"] * self.fd[i] * K["K_W"]            # the surface's velocity at the ball: w x arm
        vsx = r16(-ry * wk)
        vsy = r16(rx * wk)
        rvx = self.vx - vsx
        rvy = self.vy - vsy
        vn = r14(rvx * nx + rvy * ny)
        if vn < 0:
            vn0 = vn
            if self.fd[i] == 0 and vn > -K["FLIP_REST"]:
                j = vn                                   # resting on a still flipper: no bounce, so it rolls
            else:
                j = r8(vn * (256 + K["E_FLIP"]))
            self.vx -= r14(j * nx)
            self.vy -= r14(j * ny)
            rvx = self.vx - vsx                          # and a little grip: the sliding speed decays
            rvy = self.vy - vsy
            vn = r14(rvx * nx + rvy * ny)
            tx = rvx - (r14(vn * nx))
            ty = rvy - (r14(vn * ny))
            self.vx -= shr(tx * K["FRIC_N"], 7)
            self.vy -= shr(ty * K["FRIC_N"], 7)
            cap = self.fcap[i]
            if self.fd[i] > 0 and cap:                   # this stroke's cap (set where the stroke began)
                while cap < K["VMAX"]:
                    ax = self.vx if self.vx >= 0 else -self.vx
                    ay = self.vy if self.vy >= 0 else -self.vy
                    m = ax + ((ay * 3) >> 3) if ax > ay else ay + ((ax * 3) >> 3)
                    if m <= cap:
                        break
                    if K["CAP_SCALE"]:                   # a switch, off: one scale, v * cap / m, for the loop
                        self.vx = tdiv(self.vx * cap, m)
                        self.vy = tdiv(self.vy * cap, m)
                        break
                    self.vx -= shr(self.vx, 3)
                    self.vy -= shr(self.vy, 3)
            if self.fd[i] > 0:
                self.emit(EV_FLIP, i)
            elif self.fd[i] == 0 and vn0 > -K["REST_V"] and self.vx > -K["CREEP_V"] and self.vx < K["CREEP_V"]:
                if nx > 0:                               # as in move(): no balancing on a round end
                    self.vx += 2
                elif nx < 0:
                    self.vx -= 2
                elif c >= 0:                             # dead level: toward the tip
                    self.vx += 2
                else:
                    self.vx -= 2
        self.x += r14(depth * nx)
        self.y += r14(depth * ny)

    # ------------------------------------------------------------ the map --
    def bounce(self, n, e, kick):
        """Reflect about normal n with restitution e; a kicker's exit speed is
        at least `kick`. Returns the speed into the surface (0 if leaving)."""
        nx = self.NORMX[n]
        ny = self.NORMY[n]
        vn = r14(self.vx * nx + self.vy * ny)
        if vn >= 0:
            return 0
        j = r8(vn * (256 + e))
        self.vx -= r14(j * nx)
        self.vy -= r14(j * ny)
        if kick:
            v2 = r14(self.vx * nx + self.vy * ny)
            if v2 < kick:
                self.vx += r14((kick - v2) * nx)
                self.vy += r14((kick - v2) * ny)
        return -vn

    def move(self, dx, dy, half):
        """One move and one lookup; a hit reflects, then leaves along the new
        velocity or is pushed out. `half` is 1 for a half step."""
        K = self.K
        x1 = self.x + dx
        y1 = self.y + dy
        self.hitdrop = -1
        c = self.cell(self.level, x1, y1)
        if c == 0:
            self.x = x1
            self.y = y1
            return
        n = c & 63
        mat = c >> 6
        hd = self.hitdrop
        nx = self.NORMX[n]
        ny = self.NORMY[n]
        vn = r14(self.vx * nx + self.vy * ny)
        if vn < 0:
            if mat == MAT_KICK and -vn >= K["KICK_MIN"]:
                r = self.region(x1, y1)
                if r == self.R["SLING_L"] or r == self.R["SLING_R"]:
                    if -vn >= K["SLING_MIN"]:
                        self.bounce(n, K["E_KICK"], K["SLING_V"])
                        self.emit(EV_SLING, r - self.R["SLING_L"])
                    else:
                        self.bounce(n, K["E_WALL"], 0)   # too gentle to fire it: a soft rubber
                else:
                    self.bounce(n, K["E_KICK"], K["BUMP_V"])
                    b = r - self.R["BUMPER1"]
                    self.emit(EV_BUMPER, b if 0 <= b <= 2 else 0)
            elif -vn < K["REST_V"]:
                self.bounce(n, 0, 0)                      # a resting contact: no bounce at all
                # 6/256 of gravity rounds to nothing along a slope of under 8 degrees, so a
                # ball would balance on any round top: on a tilted surface a slow ball is
                # eased downhill until it rolls
                if self.vx > -K["CREEP_V"] and self.vx < K["CREEP_V"]:
                    if nx > 0:
                        self.vx += 2
                    elif nx < 0:
                        self.vx -= 2
            elif mat == MAT_WALL:
                self.bounce(n, K["E_WALL"], 0)
            else:
                self.bounce(n, K["E_RUBBER"], 0)
                if hd >= 0:
                    self.drops &= ~(1 << hd)
                    self.emit(EV_DROP, hd)
                else:
                    r = self.region(x1, y1)
                    if r >= self.R["STANDUP1"] and r <= self.R["STANDUP4"] and -vn >= K["KICK_MIN"]:
                        self.emit(EV_STANDUP, r - self.R["STANDUP1"])
        # first choice: leave from where the step began, along the new velocity
        x2 = self.x + (self.vx >> half)
        y2 = self.y + (self.vy >> half)
        if self.cell(self.level, x2, y2) == 0:
            self.x = x2
            self.y = y2
            return
        # else push the new place out along the normal, half a unit a try
        px = nx >> K["PUSH_SH"]
        py = ny >> K["PUSH_SH"]
        i = 0
        while i < K["PUSH_MAX"]:
            x1 += px
            y1 += py
            if self.cell(self.level, x1, y1) == 0:
                self.x = x1
                self.y = y1
                return
            i += 1
        # Still inside something after 10 units: the ball stays where the step began - and it is a
        # HEAD-ON HIT: it goes back the way it came at half its speed, and a drop target it was
        # against falls. (It only stayed, with its speed untouched. In a notch between two walls
        # the cell it meets can face along its path, not against it: no bounce, no way out, and the
        # same again next step - the ball hung there, for ever between two HORIZON targets either
        # side of one that was down. checks.py's autoplayer met it once in 2,400,000 steps.)
        self.vx = -shr(self.vx, 1)
        self.vy = -shr(self.vy, 1)
        if hd >= 0 and self.drops & (1 << hd):
            self.drops &= ~(1 << hd)
            self.emit(EV_DROP, hd)

    def clamp(self):
        vmax = self.K["VMAX"]
        while True:
            ax = self.vx if self.vx >= 0 else -self.vx
            ay = self.vy if self.vy >= 0 else -self.vy
            m = ax + ((ay * 3) >> 3) if ax > ay else ay + ((ax * 3) >> 3)
            if m <= vmax:
                return m
            self.vx -= shr(self.vx, 3)
            self.vy -= shr(self.vy, 3)

    # ---------------------------------------------------------- the ball --
    def serve(self):
        P = self.T["plunger"]
        self.x = P["x"]
        self.y = P["rest_y"] - 512
        self.vx = self.vy = 0
        self.level = 0
        self.state = ST_PLAY
        self.gate = 1
        self.charge = 0
        self.reg = 0
        self.fside = [0, 0, 0]
        self.bonus_hold = 0
        self.emit(EV_SERVE)

    def free_probe(self):
        """The Singularity: the next locked probe is let go from where it is drawn, the right-hand one
        first. The hole neither pulls nor takes it for HOLE_COOL steps, as after an eject."""
        K = self.K
        H = self.T["hole"]
        i = 3 - self.fin
        self.x = H["x"] + 5120 * i - 5120                # 20 pixels apart, 20 lines (24 units) under the hole
        self.y = H["y"] + 6144
        self.vx = -K["FREE_VX"] if i == 1 else 0
        self.vy = K["FREE_VY"]
        self.level = 0
        self.state = ST_PLAY
        self.reg = 0
        self.fside = [0, 0, 0]
        self.cool_hole = K["HOLE_COOL"]
        self.locks = i
        self.emit(EV_EJECT)
        self.emit(EV_FINALE, self.fin)

    def held(self):
        """The ball is in the hole, a wormhole, or waiting to be served."""
        K = self.K
        self.timer -= 1
        if (self.bonus_hold or (self.fin == 4 and self.state != ST_HOLE)) and self.timer < K["BONUS_T"] - K["BONUS_MIN"] and \
                (self.keys & ~self.lastkeys & (K_LEFT | K_RIGHT | K_PLUNGE)):
            self.timer = 0                               # a key cuts the end-of-ball count short
        if self.timer > 0:
            return
        if self.state == ST_HOLE:
            if self.fin:                                 # the Singularity: the third lock's hold, or a probe that
                self.state = ST_DRAINED                  # fell in: a beat, or the total
                self.timer = K["FIN_T"]
                if self.fin == 4:
                    self.timer = K["FIN_TOT"]
                    self.emit(EV_FINALE)
                return
            if self.hole_serve:
                self.hole_serve = 0
                self.tilted = 0                          # (the ball served after a lock is a new one)
                self.tilt_m = 0
                self.serve()
                return
            self.ejects += 1
            self.vx = K["EJECT_VX"] if (self.ejects & 1) else -K["EJECT_VX"]
            self.vy = K["EJECT_VY"]
            self.cool_hole = K["HOLE_COOL"]
            self.state = ST_PLAY
            self.emit(EV_EJECT)
        elif self.state == ST_WORM:
            w = self.T["worms"][self.worm_to]
            self.x = w["x"]
            self.y = w["y"]
            self.vx = r14(w["ox"] * K["WORM_V"])
            self.vy = r14(w["oy"] * K["WORM_V"])
            self.cool_worm = K["WORM_COOL"]
            self.state = ST_PLAY
            self.emit(EV_EJECT, 1 + self.worm_to)
        elif self.state == ST_DRAINED:
            if self.fin and self.fin < 4:
                self.free_probe()
                return
            self.fin = 0
            self.serve()

    def ball_step(self, keys):
        K = self.K
        R = self.R
        T = self.T
        x0 = self.x
        y0 = self.y
        # 2. forces
        if self.level:
            self.vy += K["G_RAMP"]
            if self.y < T["ramp"]["cross_y"]:
                self.vx -= K["RAMP_AX"]
        elif self.reg == R["ORBIT_L"] or self.reg == R["ORBIT_R"]:
            # the orbit lanes' assist: a ball going UP one is slowed a quarter as much (see G_LANE)
            self.vy += K["G_LANE"] if self.vy < 0 else K["G"]
        else:
            self.vy += K["G"]
            if self.reg == R["WELL"] and self.cool_hole == 0:
                H = T["hole"]
                dx = H["x"] - self.x
                dy = H["y"] - self.y
                n = self.dir64(dx, dy)
                adx = dx if dx >= 0 else -dx
                ady = dy if dy >= 0 else -dy
                g = K["WELL_G_IN"] if (adx < K["DISK_R"] and ady < K["DISK_R"]) else K["WELL_G"]
                if self.mode == 2:
                    g += g + g                           # Gravity Shift: the hole pulls three times as hard
                self.vx += r14(self.NORMX[n] * g)
                self.vy += r14(self.NORMY[n] * g)
        self.vx -= shr(self.vx, K["DRAG_SH"])
        self.vy -= shr(self.vy, K["DRAG_SH"])
        m = self.clamp()
        if (self.reg == R["FOOT_L"] or self.reg == R["FOOT_R"]) and self.vy > 0 and m > K["FOOT_V"] \
                and self.level == 0:
            self.vx -= shr(self.vx, 2)                   # the scoop at an orbit's foot is sprung: it takes a
            self.vy -= shr(self.vy, 2)                   # quarter of a falling ball's speed a step
        # 3. move
        if m > K["SUB_V"]:
            hx = self.vx >> 1
            hy = self.vy >> 1
            self.move(hx, hy, 1)
            self.move(self.vx - (self.vx >> 1), self.vy - (self.vy >> 1), 1)
        else:
            self.move(self.vx, self.vy, 0)
        # 4. flippers, 5. the moon
        if self.level == 0:
            self.flipper_hit(0)
            self.flipper_hit(1)
            self.flipper_hit(2)
            M = T["moon"]
            mp = M["pos"][self.moon]
            dx = self.x - mp[0]
            dy = self.y - mp[1]
            r = M["r"]
            if dx > -r and dx < r and dy > -r and dy < r and m32(dx * dx + dy * dy) < r * r:
                n = self.dir64(dx, dy)
                self.bounce(n, K["E_KICK"], K["MOON_V"])
                d = r - (r14(dx * self.NORMX[n] + dy * self.NORMY[n]))
                if d > 0:
                    self.x += r14(d * self.NORMX[n])
                    self.y += r14(d * self.NORMY[n])
                self.emit(EV_MOON)
        self.clamp()                                     # a flipper or a kicker may have passed the limit
        if self.cell(self.level, self.x, self.y):        # pinched: nothing moved it out, so it stays put
            self.x = x0
            self.y = y0
            self.reverts += 1
        # 5. what the ball is over
        r = self.region(self.x, self.y)
        was = self.reg
        self.reg = r
        if self.level:
            if r == R["RAMP_IN"] and m32(self.vx * T["ramp"]["dx"] + self.vy * T["ramp"]["dy"]) < 0:
                if self.cell(0, self.x, self.y) == 0:
                    self.level = 0
                    self.emit(EV_RAMP_BACK)
            elif self.y > T["ramp"]["end_y"] and self.x < 80 * 256:
                if self.cell(0, self.x, self.y) == 0:
                    self.level = 0
                    self.vx = shr(self.vx, 1)
                    self.vy = shr(self.vy, 1)
                    self.emit(EV_RAMP_DONE)
            return
        if r == R["WELL"]:
            if self.cool_hole == 0:
                H = T["hole"]
                dx = self.x - H["x"]
                dy = self.y - H["y"]
                cr = K["CAP_R"]
                if dx > -cr and dx < cr and dy > -cr and dy < cr and m32(dx * dx + dy * dy) < cr * cr \
                        and m < K["CAP_V"]:
                    self.x = H["x"]
                    self.y = H["y"]
                    self.vx = self.vy = 0
                    self.state = ST_HOLE
                    self.timer = K["HOLE_HOLD"]
                    self.emit(EV_HOLE)
                    return
        elif r == R["WORM_A"] or r == R["WORM_B"]:
            if self.cool_worm == 0:
                k = r - R["WORM_A"]
                w = T["worms"][k]
                dx = self.x - w["x"]
                dy = self.y - w["y"]
                cr = K["WORM_R"]
                if dx > -cr and dx < cr and dy > -cr and dy < cr and m32(dx * dx + dy * dy) < cr * cr:
                    self.x = w["x"]
                    self.y = w["y"]
                    self.vx = self.vy = 0
                    self.state = ST_WORM
                    self.worm_to = 1 - k
                    self.timer = K["WORM_HOLD"]
                    self.emit(EV_WORM, k)
                    return
        elif r == R["RAMP_IN"]:
            if (r14(self.vx * T["ramp"]["dx"] + self.vy * T["ramp"]["dy"])) > K["RAMP_VMIN"] \
                    and self.cell(1, self.x, self.y) == 0:
                self.level = 1
                self.emit(EV_RAMP_IN)
        elif r == R["DRAIN"]:
            self.state = ST_DRAINED
            self.timer = K["SERVE_T"]
            self.emit(EV_DRAIN)
            return
        elif r == R["KICKBACK"]:
            if self.kickback and self.vy > 0:
                self.kickback = 0
                self.vy = -K["KB_VY"]
                self.vx = K["KB_VX"]
                self.emit(EV_KICKBACK)
        elif r == R["PLUNGER"]:
            P = T["plunger"]
            if self.y > P["rest_y"] - K["PL_REST"] and self.vy > -64 and self.vy < 64:
                if keys & K_PLUNGE:
                    if self.charge < K["PL_MAX"]:
                        self.charge += 1
                elif self.charge:
                    # the place the pull reached (0..15: four to a notch) picks the speed, and the
                    # launch starts where a serve puts the ball: the same sixteen flights every time,
                    # whatever the ball was doing
                    self.x = P["x"]
                    self.y = P["rest_y"] - 512
                    self.vx = 0
                    self.vy = -K["PL_V"][(self.charge - 1) // K["PL_SUB"]]
                    self.charge = 0
                    self.emit(EV_PLUNGE)
        if r != was:
            if r >= R["TOPLANE1"] and r <= R["TOPLANE3"]:
                self.emit(EV_TOPLANE, r - R["TOPLANE1"])
            elif r == R["SPIN_L"] or r == R["SPIN_R"]:
                k = r - R["SPIN_L"]
                v = self.vy if self.vy >= 0 else -self.vy
                if v > self.spin_v[k]:
                    self.spin_v[k] = v
            elif (r == R["ORBIT_L"] or r == R["ORBIT_R"]) and self.vy < 0 and (was == R["SPIN_L"] or was == R["SPIN_R"]):
                self.emit(EV_ORBIT, r - R["ORBIT_L"])
            elif r == R["ARCH_TOP"]:
                self.emit(EV_ARCH, 1 if self.vx > 0 else 0)
            elif r == R["INLANE_L"] or r == R["INLANE_R"]:
                self.emit(EV_INLANE, r - R["INLANE_L"])
            elif r == R["OUTLANE_L"] or r == R["OUTLANE_R"]:
                self.emit(EV_OUTLANE, r - R["OUTLANE_L"])
            elif r == R["FEED"] and self.vy > 0:
                self.emit(EV_FEED)
        # the plunger gate shuts behind the ball
        if self.gate and r != R["PLUNGER"]:
            g = self.GATE
            cx = self.x >> self.CSH
            row = (((self.y >> 2) * 54613) >> 16) >> self.RSH
            c = 0
            if cx >= g[0] and row >= g[1] and cx < g[0] + g[2] and row < g[1] + g[3]:
                c = g[4][(row - g[1]) * g[2] + (cx - g[0])]
            if c == 0:
                self.gate = 0
                self.emit(EV_LAUNCH)

    # ------------------------------------------------------------ a step --
    def step(self, keys):
        K = self.K
        self.t += 1
        self.ev = []
        self.keys = keys
        self.flippers_move(keys)
        if self.state == ST_OVER:
            self.lastkeys = keys
            return
        if self.cool_hole:
            self.cool_hole -= 1
        if self.cool_worm:
            self.cool_worm -= 1
        if self.nudge_cool:
            self.nudge_cool -= 1
        for k in range(2):                               # the spinners turn on their own
            v = self.spin_v[k]
            if v:
                self.spin_a[k] += v
                if self.spin_a[k] >= K["SPIN_UNIT"]:
                    self.spin_a[k] -= K["SPIN_UNIT"]
                    self.emit(EV_SPIN, k)
                v -= (v >> K["SPIN_DECAY"]) + 1
                self.spin_v[k] = v if v > 0 else 0
        if self.drop_t:                                  # the bank resets once the ball is clear of it
            self.drop_t -= 1
            if self.drop_t == 0:
                b = self.BANK
                cx = self.x >> self.CSH
                row = (((self.y >> 2) * 54613) >> 16) >> self.RSH
                if cx >= b[0] - 2 and row >= b[1] - 2 and cx < b[2] + 2 and row < b[3] + 2:
                    self.drop_t = 1
                else:
                    self.drops = 0x7F
        if self.state != ST_PLAY:
            self.held()
        else:
            press = keys & ~self.lastkeys
            if (press & (K_NL | K_NR | K_NU)) and self.nudge_cool == 0 and self.level == 0:
                self.nudge_cool = K["NUDGE_COOL"]
                if press & K_NL:
                    self.vx -= K["NUDGE"]
                if press & K_NR:
                    self.vx += K["NUDGE"]
                if press & K_NU:
                    self.vy -= K["NUDGE"]
                self.emit(EV_NUDGE)
            slow = 0
            if self.mode == 1 and (self.t & 1) and self.level == 0:
                z = self.T["slow_zone"]
                if self.x >= z[0] and self.y >= z[1] and self.x < z[2] and self.y < z[3]:
                    slow = 1                              # time dilation: the ball takes every other step
            if not slow:
                self.ball_step(keys)
        rules(self, keys)
        self.lastkeys = keys

    def snapshot(self):
        return (self.x, self.y, self.vx, self.vy, self.level, self.state, self.fp[0], self.fp[1], self.fp[2],
                self.score, self.drops, self.gate, self.ball, self.mode, self.locks, self.mult, self.fin, self.fin_v)

    def run(self, inputs):
        """Play a list of input bytes; the trace is one snapshot a step."""
        out = []
        for k in inputs:
            self.step(k)
            out.append(self.snapshot())
        return out


# ================================================================== rules ==
# Kept apart from the physics: they read the step's events and a few flags,
# and write the score, the lamps' state and a few commands (hole_serve,
# kickback, moon, drop_t). They will become the compiled rules script.
def fin_jackpot(S, which):
    """A lit shot made with a freed probe: 10,000, and the hole is worth as much more, to 60,000."""
    if S.fin_v < 60000:
        S.fin_v += 10000
    S.emit(EV_FINALE, 4 + which)
    S.emit(EV_JACKPOT, 3)
    return 10000


def rules(S, keys):
    """sim/RULES.md is this function in plain words."""
    K = S.K
    mul = 2 if S.mode == 1 else 1                         # Time Dilation doubles everything
    add = 0
    held = S.state == ST_HOLE or S.state == ST_WORM       # the play clocks stop while the table holds the ball
    if S.mode_t and not held:
        S.mode_t -= 1
        if S.mode_t == 0:
            S.emit(EV_MODE_END, S.mode)
            S.mode = 0
    if S.save_t and not held:
        S.save_t -= 1
    if S.skill_t and not held:
        S.skill_t -= 1
    if S.tilt_m:
        S.tilt_m -= 1
    press = keys & ~S.lastkeys
    if press & K_LEFT:                                    # lane change
        S.lanes = ((S.lanes << 1) | (S.lanes >> 2)) & 7
    if press & K_RIGHT:
        S.lanes = ((S.lanes >> 1) | (S.lanes << 2)) & 7
    i = 0
    while i < len(S.ev):                                  # events the rules add are read in the same pass
        e = S.ev[i]
        i += 1
        code = e >> 8
        arg = e & 255
        if code == EV_BUMPER:
            if S.mode == 4:                               # Hawking Radiation: each hit is worth more
                add += 500 * S.hawk
                if S.hawk < 10:
                    S.hawk += 1
            else:
                add += 100
            S.bonus += 1
        elif code == EV_SLING:
            add += 10
        elif code == EV_STANDUP:
            add += 2500 if S.mode == 5 else 500
            if arg >= 2:
                S.kickback = 1
            else:
                S.moon = (S.moon + 1) & 7
        elif code == EV_DROP:
            add += 2500 if S.mode == 5 or S.fin else 500
            S.bonus += 2
            if S.drops == 0:
                S.drop_t = K["DROP_RESET"]
                if S.fin:
                    add += fin_jackpot(S, 3)
                else:
                    add += 5000
                    S.lock_lit = 1
                    S.emit(EV_HORIZON)
        elif code == EV_TOPLANE:
            add += 500
            if S.skill_t:                                 # THE FIRST top lane after a launch settles the skill
                S.skill_t = 0                             # shot: the wanted one makes it, another ends the offer
                if arg == S.skill_lane:                   # (a ball that rattled on into the wanted lane had it
                    add += 5000                           # all the same, whatever the pull was aimed at)
                    S.emit(EV_SKILL)
            S.lanes |= 1 << arg
            if S.lanes == 7:
                S.lanes = 0
                if S.mult < 6:
                    S.mult += 1
                add += 2000
                S.emit(EV_LANES)
        elif code == EV_SPIN:
            add += 100
        elif code == EV_ORBIT:
            S.orb_side = arg
            S.orb_t = S.t
        elif code == EV_ARCH:
            if S.orb_t and S.t - S.orb_t < K["ORBIT_WIN"] and arg != S.orb_side:
                v = 2000 if (S.last_orbit >= 0 and S.last_orbit != S.orb_side) else 1000
                S.last_orbit = S.orb_side
                S.bonus += 3
                S.emit(EV_ORBIT_DONE, S.orb_side)
                if S.fin:
                    add += fin_jackpot(S, 1 + S.orb_side)
                else:
                    add += v * 5 if S.mode == 3 else v
            S.orb_t = 0
        elif code == EV_RAMP_DONE:
            S.bonus += 5
            if S.fin:
                add += fin_jackpot(S, 0)
            else:
                add += 12500 if S.mode == 3 else 2500
                S.hole_lit = 1
        elif code == EV_HOLE:
            if S.fin:                                     # THE OPEN HOLE takes the probe, and pays for it
                if S.tilted:
                    S.fin_v = 0
                add += S.fin_v
                S.emit(EV_FINALE, 8)
                S.emit(EV_JACKPOT, 4)
                S.fin += 1
                S.tilted = 0
                S.tilt_m = 0
            elif S.lock_lit:
                S.lock_lit = 0
                S.locks += 1
                add += 5000
                S.hole_serve = 1
                S.saved = 0                               # the ball served after a lock is a new one: it has its save
                S.emit(EV_LOCK, S.locks)
                if S.locks == 3:
                    add += 100000
                    S.emit(EV_SINGULARITY)
                    S.emit(EV_JACKPOT, 2)                 # the Singularity's 100,000
                    S.hole_serve = 0                      # ...and it begins: the three are let go one at a time
                    S.fin = 1                             # (held, free_probe). Nothing else runs in it: no mode,
                    S.fin_v = 0                           # no save, no skill shot
                    S.fin_s0 = S.score
                    S.mode = 0
                    S.mode_t = 0
                    S.save_t = 0
                    S.skill_t = 0
            elif S.hole_lit:
                S.hole_lit = 0
                S.mode = S.next_mode
                S.next_mode = S.next_mode + 1 if S.next_mode < 5 else 1
                S.mode_t = K["MODE_T"]
                S.hawk = 1
                add += 2000
                S.emit(EV_MODE, S.mode)
            elif S.mode == 2:
                add += 10000                              # Gravity Shift: the hole is the jackpot
                S.emit(EV_JACKPOT, 1)
            else:
                add += 1000
        elif code == EV_WORM:
            add += 1500
        elif code == EV_INLANE:
            add += 100
        elif code == EV_OUTLANE:
            add += 1000
        elif code == EV_MOON:
            add += 250
        elif code == EV_SERVE:
            S.skill_lane = S.skill_lane + 1 if S.skill_lane < 2 else 0
        elif code == EV_LAUNCH:
            S.save_t = 0 if S.saved else K["SAVE_T"]      # ONE save a ball: a ball a save served has none
            S.skill_t = K["SKILL_T"]
        elif code == EV_NUDGE:
            S.tilt_m += K["TILT_ADD"]
            if S.tilt_m > K["TILT_MAX"] and not S.tilted:
                S.tilted = 1
                S.emit(EV_TILT)
        elif code == EV_FINALE:
            if arg and arg < 4:                           # a probe is let go
                S.fin_v = 20000
                S.kickback = 1
                S.tilted = 0
                S.tilt_m = 0
        elif code == EV_DRAIN:
            if S.fin:                                     # a probe is lost, not a ball: the next, or the total
                S.fin += 1
                S.tilted = 0
                S.tilt_m = 0
                S.timer = K["FIN_T"]
                if S.fin == 4:
                    S.timer = K["FIN_TOT"]
                    S.emit(EV_FINALE)
            elif S.save_t and not S.tilted:
                S.save_t = 0                              # ball save: the same ball again, ONCE - the ball
                S.saved = 1                               # it serves is launched with no save (EV_LAUNCH)
                S.emit(EV_SAVED)
            else:
                S.saved = 0
                S.last_bonus = 0 if S.tilted else S.bonus * 100 * S.mult
                S.score += S.last_bonus
                S.bonus = 0
                S.tilted = 0
                S.tilt_m = 0
                S.mode = 0
                S.mode_t = 0
                S.kickback = 1
                S.timer = K["BONUS_T"]                    # the count stays up to be read
                S.bonus_hold = 1
                S.emit(EV_BALL_END, S.ball)
                S.ball += 1
                if S.ball > S.balls:
                    S.ball = S.balls
                    S.state = ST_OVER
                    S.emit(EV_OVER)
    if not S.tilted:
        S.score += add * mul
    if S.fin == 4 and S.state == ST_DRAINED:
        S.fin_v = S.score - S.fin_s0


# =================================================================== main ==
def load_sim(cell=(2, 2), rate=140, K=None):
    import fftable
    if cell == (2, 2) and os.path.exists(os.path.join(HERE, "eh.table.json")):
        t = fftable.load()
    else:
        t = fftable.in_memory(cell)
    return Sim(t, K or build_constants(rate))


def main():
    global CHECK
    if "--check" in sys.argv:
        CHECK = True
    S = load_sim()
    keys = [0] * 60 + [K_PLUNGE] * 100 + [0] * 3000
    tr = S.run(keys)
    for i in range(0, len(tr), 140):
        x, y, vx, vy = tr[i][:4]
        print("t=%5d  x=%7.2f line=%7.2f  v=(%6.2f, %6.2f)  level %d state %d score %d" % (
            i, x / 256, y / 256 / 1.2, vx / 256, vy / 256, tr[i][4], tr[i][5], tr[i][9]))
    print("reverts", S.reverts)


if __name__ == "__main__":
    main()
