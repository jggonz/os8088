#!/usr/bin/env python3
"""640K's reference model: KSim, over Event Horizon's (../sim/ffsim.py). INTEGERS ONLY.

What is inherited, untouched: line, region, dir64, emit, flipper_hit, bounce, move, clamp. What is this
table's: everything else. ../sim/ffsim.py's formats, shifts and rounding hold here; read its docstring
first. MODEL.md is this file in words, with the numbers.

NOTHING HERE DIVIDES, TAKES A ROOT OR USES A FLOAT AT RUN TIME. build_constants() does all three, on the
host, once a step rate, and what it makes is a table.

A STEP THAT TOUCHES NOTHING costs what Event Horizon's does: each mechanism is behind one compare - the
region the ball is over (its number says which kind it is: see ktable.REG), a state, or a flag.

STATES   ST_PLAY a loose ball. In every other state no physics touches it: ST_WAIT at the keyboard,
         ST_CARRY along a path of legs, ST_BUS to and fro, ST_DRIVE in the drive, ST_FREEZE stopped where it
         is with its speed kept (HLT, 640K OK, a VIDEO card), ST_DRAINED, ST_OVER.
CLIP     while the ball is held, self.clip is what the display shows for it (CL_*), 0 nothing.
KEYS     K_LEFT, K_RIGHT, K_PLUNGE (Space) and the three nudges.
TURBO    the MODEL does not run faster: whoever calls step() gives a frame 5 steps for 4 while
         self.turbo is set (steps_a_frame()).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sim"))
import ffsim  # noqa: E402
from ffsim import (K_LEFT, K_NL, K_NR, K_NU, K_PLUNGE, K_RIGHT, ST_DRAINED, ST_OVER, ST_PLAY, m32, r8, r14, shr)  # noqa: E402
from ffsim import COS, SIN  # noqa: E402

ST_WAIT, ST_CARRY, ST_BUS, ST_DRIVE, ST_FREEZE = 1, 2, 5, 6, 7
CL_NONE, CL_POST, CL_SIGNAL, CL_VIDEO, CL_DISK, CL_HALT, CL_MEMFULL, CL_PARITY, CL_BOOT, CL_GAMEOVER = range(10)
CLIP_NAMES = ["", "post", "signal", "video", "disk", "halt", "memfull", "parity", "boot", "gameover"]
VIDEO, SOUND, MEMORY, DISK, TURBO = range(5)
CARD_NAMES = ["VIDEO", "SOUND", "MEMORY", "DISK", "TURBO"]
DEBUG, MEMTEST, BENCHMARK, RECALC, SAVER, BOOTED = 1, 2, 3, 4, 5, 6
PROGRAM_NAMES = ["", "DEBUG", "MEMTEST", "BENCHMARK", "RECALC", "SCREEN SAVER", "BOOT"]
ALL_CHIPS = 0xFFFFFF

# Events. The ones the inherited code raises keep ffsim's numbers; the names are DESIGN section 6's.
EV = dict(CAP=ffsim.EV_BUMPER, SLING=ffsim.EV_SLING, PANEL=ffsim.EV_STANDUP, CHIP=ffsim.EV_DROP,
          INLANE=ffsim.EV_INLANE, OUTLANE=ffsim.EV_OUTLANE, SWITCH=ffsim.EV_KICKBACK, DRAIN=ffsim.EV_DRAIN,
          LAUNCH=ffsim.EV_LAUNCH, FLIP=ffsim.EV_FLIP, NUDGE=ffsim.EV_NUDGE, SERVE=ffsim.EV_SERVE,
          GAMEOVER=ffsim.EV_OVER, SAVED=ffsim.EV_SAVED, TILT=ffsim.EV_TILT, BALLEND=ffsim.EV_BALL_END,
          ONBUS=40, OFFBUS=41, SLOT=42, CARD=43, CARDFULL=44, BANK=45, MEMFULL=46, PCHIT=47, PC=48, HALT=49,
          SPEAKER=50, DISK=51, PROGRAM=52, PROGEND=53, BOOT=54, BUG=55, SWITCHLIT=56, SLIDE=57, TURBOON=58,
          TURBOOFF=59, HOT=60, EXTRA=61, FAN=62, DRIVESHUT=63, ROOF=64, TILTWARN=65, RECALC=66, PART=67, NEEDPARTS=68)
EV_NAMES = {v: k for k, v in EV.items()}
globals().update({"EV_" + k: v for k, v in EV.items()})

# PARTS (DESIGN 3): a card is earned below and fitted above. A card's price is its level.
PARTS_MAX = 9
LIT_ORDER = [VIDEO, SOUND, DISK, TURBO, MEMORY]            # which of two cards at one price is lit
NOLIT = 7                                                 # nothing can be bought: no slot is lit

PC_PTS = [100, 500, 2000, 8000, 20000]
PC_BENCH = [1000, 2000, 5000, 10000, 25000]


def legs(path, seconds, rate):
    """A path of points (8.8) as legs [steps, dx, dy]: whole steps a leg, constant deltas, the leg's end
    snapped to the point. The steps come to round(seconds * rate) exactly."""
    d = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:])]
    total, out, done, run = int(round(seconds * rate)), [], 0, 0.0
    for i, ln in enumerate(d):
        run += ln
        n = max(1, int(round(total * run / sum(d))) - done)
        a, b = path[i], path[i + 1]
        out.append([n, int(round((b[0] - a[0]) / n)), int(round((b[1] - a[1]) / n))])
        done += n
    assert done == total, (done, total)
    return out


DROPPED = ("FIN_T FIN_TOT FREE_VX FREE_VY G_RAMP RAMP_AX MOON_V CAP_R CAP_V WELL_G WELL_G_IN DISK_R HOLE_HOLD HOLE_COOL EJECT_VX EJECT_VY WORM_R "
           "WORM_HOLD WORM_COOL WORM_V RAMP_VMIN FOOT_V SPIN_UNIT SPIN_DECAY PL_SUB PL_STEP PL_MAX PL_REST PL_V "
           "SKILL_T ORBIT_WIN").split()


def build_constants(rate=140, table=None):
    """ffsim's constants less what 640K has not got, and its own. Tuned at 140 and scaled as ffsim scales."""
    v = 140.0 / rate

    def spd(x):
        return max(1, int(round(x * v)))

    def acc(x):
        return max(1, int(round(x * v * v)))

    def sec(x):
        return int(round(x * rate))

    def clip(frames):                                    # never shorter than the clip
        return -(-frames * rate // 12)

    K = ffsim.build_constants(rate)
    for k in DROPPED:
        del K[k]
    hm = min(range(40000, 65001, 100), key=lambda m: max(
        abs(m / (s * n * rate) / round(m / (s * n * rate)) - 1) for s, n in ((12, 1.25), (16, 1.25), (20, 1.25), (12, 1), (30, 1), (38, 1), (46, 1))))
    K.update(
        STEPS=4, STEPS_TURBO=5,
        G_LANE=acc(1),                       # gravity on a ball rising in a slot: a quarter, so that a shot
                                             # that reaches the card also reaches the bus
        WIND=acc(2), WIND_T=acc(3),          # the fan's push to the left; in Turbo
        BUMP_V=spd(700), SLING_V=spd(700), SPK_V=spd(840), BUG_V=spd(450),
        E_PC=64, PC_BALL=208,                  # the captive ball: see pc_hit
        # HOW HARD IT IS STRUCK -> HOW HIGH IT GOES, by a table and not a gain: over scripted play the blows
        # bunch at the soft end, and a gain put half of them at NOP and a quarter at HLT
        PC_S=int(round(128 / v)), PC_LIFT=[spd(x) for x in (70, 110, 150, 205, 262, 290, 320, 335, 340, 342, 343, 344, 395)],
        PC_STEP=[0, 0, 0, 0],                 # its height at ADD, MUL, JMP, HLT; set from the table below
        CAP_K1=spd(85),                      # a stroke near the hub is let throw harder than Event Horizon's (58),
                                             # or the upper flipper cannot reach VIDEO from where the roof feeds it
        KB_VY=spd(1280), KB_VX=spd(20),
        BUS_V=spd(219), BUS_TURNS=4, DROP_V=spd(110),
        # a hold is its clip's length (DESIGN 7): whole frames of the display, twelve a second
        HOLD_VIDEO=clip(18), HOLD_DISK=clip(24), HOLD_HALT=clip(20), HOLD_MEMFULL=clip(22), HOLD_BOOT=clip(42),
        HOLD_PARITY=clip(20),
        SERVE_T=sec(0.7), DROP_RESET=sec(1.0), MODE_T=sec(25), BOOT_T=sec(40),
        BUG_T=sec(0.5), BUG_BACK=sec(3.0), BUG_PART=1,       # it is away 3 s; so many make a part
        HEAT_MAX=hm, HEAT_UP=[0] + [int(round(hm / (s * 1.25 * rate))) for s in (12, 16, 20)],
        HEAT_DN=int(round(hm / (12.0 * rate))),               # switched off in time; tripped, by the card:
        HOT_DN=[0] + [int(round(hm / (s * rate))) for s in (30.0, 38.0, 46.0)],
    )
    if table:
        top = table["pc"]["top"]
        K["PC_STEP"] = [int(top * f) for f in PC_FRAC]
        K["SWING"] = [f["swing"] for f in table["flippers"]]
        K["LAUNCH_LEGS"] = legs(table["launch"], clip(16) / rate, rate)
        K["LOAD_LEGS"] = legs(table["load"], 0.9, rate)
    return K


PC_FRAC = (0.2, 0.4, 0.6, 0.8)                             # the five steps are a fifth of the shaft each


class KSim(ffsim.Sim):
    """One game of 640K on a compiled table. All state is integers."""

    def __init__(self, table, K=None):                    # (not the base's: that one is for Event Horizon's props)
        self.T = t = table
        self.K = K or build_constants(140, table)
        D = t["data"]
        self.COLS, self.ROWS = t["cols"], t["rows"]
        self.CSH, self.RSH = 9, 7
        self.MAP0, self.REGS = D["map0"], D["regions"]
        self.NORMX = [n[0] for n in t["normals"]]
        self.NORMY = [n[1] for n in t["normals"]]
        self.R = t["regions"]
        self.DROPS = []
        for p in t["patches"]:
            rec = (p["cx0"], p["cy0"], p["cw"], p["ch"], D[p["blob"]])
            if p["kind"] == "gate":
                self.GATE = rec
            else:
                self.DROPS.append(rec)
        b = t["bank"]
        self.BANK = (b["cx0"], b["cy0"], b["cx0"] + b["cw"], b["cy0"] + b["ch"])
        self.BCOL, self.BROW = b["col"], b["row"]
        self.FL = []
        pad = self.K["FBOX_PAD"]
        for i, f in enumerate(t["flippers"]):
            F = dict(f, key=K_LEFT if f["key"] == "L" else K_RIGHT, swing=self.K["SWING"][i])
            xs, ys = [0], [0]
            for p in list(range(0, F["swing"], 4)) + [F["swing"]]:
                a = (F["rest"] + F["dir"] * p) & 1023
                xs.append(r14(F["len"] * COS[a]))
                ys.append(r14(F["len"] * SIN[a]))
            F["bx0"], F["bx1"], F["by0"], F["by1"] = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
            self.FL.append(F)
        # THE FLIPPERS' BANDS: the table's height in three, one for each place that has flippers. A ball is in
        # one band, so at most two flippers are ever tested, and none where a band has none.
        f = self.FL
        self.BAND_U = (f[2]["py"] + f[2]["by0"], f[2]["py"] + f[2]["by1"])
        self.BAND_M = (f[3]["py"] + f[3]["by0"], f[3]["py"] + f[3]["by1"])
        self.BAND_L = min(f[0]["py"] + f[0]["by0"], f[1]["py"] + f[1]["by0"])
        assert self.BAND_U[1] < self.BAND_M[0] and self.BAND_M[1] < self.BAND_L
        self.reset()

    # ------------------------------------------------------------ state ---
    def reset(self):
        self.t = 0
        self.x, self.y = self.T["wait"]
        self.vx = self.vy = 0
        self.level = 0
        self.state = ST_DRAINED
        self.timer = 1                                   # serve on the first step
        self.clip = 0
        self.leg = self.legn = 0                         # ST_CARRY: the leg, its steps left
        self.path = 0                                    # 0 launch, 1 load
        self.bus_d = 1                                   # ST_BUS: +1 right, -1 left
        self.turns = 0
        self.bus_lock = 0                                # a VIDEO card's clip is owed: the bus keeps the ball this long
        self.from_play = 0                               # the ball came to the bus by itself (worth points)
        self.gate = 0                                    # 0 the drive's door is shut (the base's word: solid when 0)
        self.drops = ALL_CHIPS                           # bit i: chip i is up
        self.drop_t = 0
        self.fp = [0, 0, 0, 0]
        self.fw = [0, 0, 0, 0]
        self.fd = [0, 0, 0, 0]
        self.fcap = [0, 0, 0, 0]
        self.fside = [0, 0, 0, 0]
        self.fup = 0                                     # some flipper is off its rest
        self.band = 0                                    # the band the ball was in: 0 none, 1 upper, 2 middle, 3 lower
        self.keys = self.lastkeys = 0
        self.reg = 0
        self.nudge_cool = 0
        self.hitdrop = -1
        self.reverts = 0
        self.ev = []
        self.pch = self.pcv = 0                          # the captive ball: height over its rest, speed up (8.8)
        self.pcup = 0                                    # struck, and its top not yet scored
        self.bug_i = 0
        self.bug_on = 1
        self.bug_t = self.K["BUG_T"]
        self.turbo = 0
        self.heat = 0
        self.hot = 0                                     # tripped: no Turbo until the bar is empty
        # the rules' state
        self.score = 0
        self.ball = 1
        self.balls = 3                                   # a game's (the options: FLIPPER-SPEC 95.5)
        self.cards = [0, 0, 0, 0, 0]
        self.parts = 0                                   # 0..9: a game begins with none: the first drop asks for one
        self.lit = NOLIT
        self.bugn = 0                                    # bugs since the last part they earned
        self.chipn = 0                                   # chips since the last bank, 0..7
        self.kb = 0                                      # chips found this ball (the bonus)
        self.found = 0                                   # chips out of the bank: the machine shows 256 + 16 x this K
        self.fulls = 0
        self.xlit = 0                                    # HLT is lit for an extra ball
        self.extra = 0
        self.mode = 0
        self.mode_t = 0
        self.next_mode = 1
        self.dlit = 0                                    # the drive is lit: a disk read now runs a program
        self.progs = 0                                   # bit n-1: program n has run to its end
        self.debug_n = 0                                 # bugs caught in this DEBUG
        self.recalc = 0                                  # slots used in this RECALC
        self.pc_best = 0
        self.kickback = 1
        self.save_t = 0
        self.saved = 0
        self.fresh = 1                                   # this ball's save has not started yet
        self.tilt_m = 0
        self.tilted = 0
        self.last_bonus = 0
        self.bonus_hold = 0
        self.clean = 0                                   # RETRY (a table that has it): this fall, neither bottom flipper has touched the ball

    def steps_a_frame(self):
        return self.K["STEPS_TURBO"] if self.turbo else self.K["STEPS"]

    # ----------------------------------------------------------- lookups --
    def cell(self, level, x, y):
        cx = x >> 9
        row = (((y >> 2) * 54613) >> 16) >> 7
        if cx < 0 or cx >= self.COLS or row < 0:
            return 0x40 | 16
        if row >= self.ROWS:
            row = self.ROWS - 1
        c = self.MAP0[row * self.COLS + cx]
        if c:
            return c
        if self.gate == 0:
            g = self.GATE
            if cx < g[0] + g[2] and row >= g[1] and row < g[1] + g[3] and cx >= g[0]:
                return g[4][(row - g[1]) * g[2] + (cx - g[0])]
        if self.drops:
            b = self.BANK
            if row >= b[1] and row < b[3] and cx < b[2] and cx >= b[0]:
                # a cell can be in two columns' chips and two rows': the last to begin, and the one before
                j = self.BROW[row - b[1]]
                while j >= 0:
                    i = self.BCOL[cx - b[0]]
                    n = 2
                    while n and i >= 0:
                        k = (j << 3) + i
                        if self.drops & (1 << k):
                            g = self.DROPS[k]
                            dx = cx - g[0]
                            dy = row - g[1]
                            if dx < g[2] and dy < g[3]:
                                c = g[4][dy * g[2] + dx]
                                if c:
                                    self.hitdrop = k
                                    return c
                        i -= 1
                        n -= 1
                    j -= 1
        return 0

    # ---------------------------------------------------------- flippers --
    def flippers_move(self, keys):
        """ffsim's stroke for four flippers. One at rest with its key up is passed over (the base's body
        would leave it as it is), and with all four there the whole is one test."""
        if not self.fup and not (keys & (K_LEFT | K_RIGHT)):
            return
        K = self.K
        up = 0
        for i in range(4):
            F = self.FL[i]
            p0 = self.fp[i]
            w = self.fw[i]
            if (keys & F["key"]) and not self.tilted:
                w += K["ACC_UP"]
                if w > K["W_UP"]:
                    w = K["W_UP"]
                if self.fcap[i]:
                    wl = (self.fcap[i] * K["WCAP_K"]) >> 10
                    if wl < K["WCAP_MIN"]:
                        wl = K["WCAP_MIN"]
                    if w > wl:
                        w = wl
            elif p0 == 0:
                self.fw[i] = self.fd[i] = self.fcap[i] = 0
                continue
            else:
                if w > 0:
                    w = 0
                w -= K["ACC_DN"]
                if w < -K["W_DN"]:
                    w = -K["W_DN"]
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
                self.fcap[i] = 0
            if p or p != p0:
                up = 1
        self.fup = up

    # ------------------------------------------------------ holds, paths --
    def serve(self):
        self.x, self.y = self.T["wait"]
        self.vx = self.vy = 0
        self.state = ST_WAIT
        self.clip = 0
        self.bus_lock = 0
        self.reg = 0
        self.band = 0
        self.fside = [0, 0, 0, 0]
        self.bonus_hold = 0
        self.emit(EV_SERVE)

    def carry(self, path):
        self.path = path
        self.leg = 0
        self.legn = (self.K["LOAD_LEGS"] if path else self.K["LAUNCH_LEGS"])[0][0]
        self.state = ST_CARRY
        self.vx = self.vy = 0

    def onto_bus(self, d):
        self.y = self.T["bus"]["y"]
        self.vx = self.vy = 0
        self.state = ST_BUS
        self.bus_d = d
        self.turns = 0
        self.reg = self.R["BUS"]
        self.band = 0
        self.fside = [0, 0, 0, 0]
        self.clip = CL_VIDEO if self.bus_lock else CL_NONE
        self.emit(EV_ONBUS, self.from_play)

    def freeze(self, steps, clip):
        """The machine stops where it is; the longest of two holds asked for at once stands."""
        if self.state == ST_FREEZE and self.timer >= steps:
            return
        self.state = ST_FREEZE
        self.timer = steps
        self.clip = clip

    def held(self, keys):
        """A step of a ball that is not loose."""
        K = self.K
        T = self.T
        st = self.state
        press = keys & ~self.lastkeys
        if st == ST_BUS:
            b = T["bus"]
            if self.bus_lock:
                self.bus_lock -= 1
                if self.bus_lock == 0:
                    self.clip = CL_NONE
            if self.bus_d > 0:
                self.x += K["BUS_V"]
                if self.x >= b["x1"]:
                    self.x = b["x1"]
                    self.bus_d = -1
                    self.turns += 1
            else:
                self.x -= K["BUS_V"]
                if self.x <= b["x0"]:
                    self.x = b["x0"]
                    self.bus_d = 1
                    self.turns += 1
            if self.bus_lock == 0 and ((press & (K_LEFT | K_RIGHT)) or self.turns >= K["BUS_TURNS"]):
                i = 0                                     # the nearest slot: they are 32 apart
                while i < 4 and self.x > T["slots"][i] + 4096:
                    i += 1
                self.x = T["slots"][i]
                self.y = T["drop_y"]
                self.vy = K["DROP_V"]
                self.state = ST_PLAY
                self.reg = 0
                self.emit(EV_OFFBUS)
                self.emit(EV_SLOT, i)
            return
        if st == ST_CARRY:
            L = K["LOAD_LEGS"] if self.path else K["LAUNCH_LEGS"]
            g = L[self.leg]
            self.legn -= 1
            if self.legn:
                self.x += g[1]
                self.y += g[2]
                return
            self.leg += 1
            self.x, self.y = T["load" if self.path else "launch"][self.leg]
            if self.leg < len(L):
                self.legn = L[self.leg][0]
                return
            self.from_play = 0
            self.onto_bus(1 if self.path else -1)
            return
        if st == ST_WAIT:
            if press & (K_LEFT | K_RIGHT | K_PLUNGE):
                self.clip = CL_POST if self.ball == 1 and self.saved == 0 else CL_SIGNAL
                self.carry(0)
                self.emit(EV_LAUNCH)
            return
        self.timer -= 1
        if self.bonus_hold and self.timer < self.bonus_hold and (press & (K_LEFT | K_RIGHT | K_PLUNGE)):
            self.timer = 0                               # a key cuts the end-of-ball count short
        if self.timer > 0:
            return
        if st == ST_FREEZE:
            self.state = ST_PLAY                         # on from where it was, at the speed it had
            self.clip = CL_NONE
        elif st == ST_DRIVE:
            self.clip = CL_NONE
            self.carry(1)
        else:
            self.serve()

    # ------------------------------------------------- the moving things --
    def pc_move(self):
        """The captive ball, one dimension: height over its rest, up. Its top is scored once a strike."""
        K = self.K
        self.pcv -= K["G"]
        h = self.pch + self.pcv
        top = self.T["pc"]["top"]
        if h >= top:
            h = top
            self.pcv = 0
        if self.pcup and self.pcv <= 0:
            self.pcup = 0
            s = K["PC_STEP"]
            k = 0
            while k < 4 and h >= s[k]:
                k += 1
            self.emit(EV_PC, k)
        if h <= 0:
            h = 0
            v = shr(self.pcv, 2)                         # it lands dead: a quarter of its speed, or none
            self.pcv = -v if -v > K["REST_V"] else 0
        self.pch = h

    def pc_hit(self):
        """The ball against the captive one: a bounce about the line between them, on the speed they meet
        at. The captive ball takes the part of the blow that is along its shaft."""
        K = self.K
        P = self.T["pc"]
        dx = self.x - P["x"]
        dy = self.y - (P["y"] - self.pch)
        r = P["r"]
        if dx <= -r or dx >= r or dy <= -r or dy >= r or m32(dx * dx + dy * dy) >= r * r:
            return 0
        n = self.dir64(dx, dy)
        nx = self.NORMX[n]
        ny = self.NORMY[n]
        vn = r14(self.vx * nx + (self.vy + self.pcv) * ny)
        if vn < 0:
            j = r8(vn * (256 + K["E_PC"]))
            b = r8(j * K["PC_BALL"])
            self.vx -= r14(b * nx)
            self.vy -= r14(b * ny)
            if ny > 0:
                s = m32(-r14(j * ny) * K["PC_S"]) >> 14
                w = K["PC_LIFT"][s if s < 12 else 12]
                if w > self.pcv:
                    self.pcv = w
                if -vn >= K["KICK_MIN"]:
                    self.pcup = 1
                    self.emit(EV_PCHIT)
        d = r - r14(dx * nx + dy * ny)
        if d > 0:
            self.x += r14(d * nx)
            self.y += r14(d * ny)
        return 1

    def disc_hit(self, p, r, e, kick):
        """A round thing at p (the speaker, the bug): 1 if the ball is on it, and it is put off it."""
        dx = self.x - p[0]
        dy = self.y - p[1]
        if dx <= -r or dx >= r or dy <= -r or dy >= r or m32(dx * dx + dy * dy) >= r * r:
            return 0
        n = self.dir64(dx, dy)
        self.bounce(n, e, kick)
        d = r - r14(dx * self.NORMX[n] + dy * self.NORMY[n])
        if d > 0:
            self.x += r14(d * self.NORMX[n])
            self.y += r14(d * self.NORMY[n])
        return 1

    # ---------------------------------------------------------- the ball --
    def chip_soft(self):
        """TOUCHED, a chip goes, however gently (the base lets a resting ball lie on a target)."""
        k = self.hitdrop
        if k >= 0 and self.drops & (1 << k):
            self.drops &= ~(1 << k)
            self.emit(EV_CHIP, k)

    def ball_step(self, keys):
        K = self.K
        R = self.R
        T = self.T
        x0 = self.x
        y0 = self.y
        r = self.reg
        # 2. forces: one compare for the whole table outside the slots and the wind
        if r < R["FORCE"]:
            self.vy += K["G"]
        elif r <= R["SLOT"]:
            self.vy += K["G_LANE"] if self.vy < 0 else K["G"]
        else:
            self.vy += K["G"]
            self.vx -= K["WIND_T"] if self.turbo else K["WIND"]
        self.vx -= shr(self.vx, K["DRAG_SH"])
        self.vy -= shr(self.vy, K["DRAG_SH"])
        m = self.clamp()
        # 3. move
        if m > K["SUB_V"]:
            self.move(self.vx >> 1, self.vy >> 1, 1)
            self.chip_soft()
            self.move(self.vx - (self.vx >> 1), self.vy - (self.vy >> 1), 1)
        else:
            self.move(self.vx, self.vy, 0)
        self.chip_soft()
        # 4. the flippers of the band the ball is in
        y = self.y
        if y >= self.BAND_L:
            b = 3
        elif y >= self.BAND_U[0] and y <= self.BAND_U[1]:
            b = 1
        elif y >= self.BAND_M[0] and y <= self.BAND_M[1]:
            b = 2
        else:
            b = 0
        if b != self.band:
            self.band = b
            self.fside = [0, 0, 0, 0]
            self.clean = 1 if b == 3 and self.vy > 0 else 0
        if b == 3:
            v = (self.vx, self.vy, self.x, self.y)
            self.flipper_hit(0)
            self.flipper_hit(1)
            if v != (self.vx, self.vy, self.x, self.y):
                self.clean = 0
        elif b:
            self.flipper_hit(b + 1)
        # 5. what the ball is over, and the round things that are only there
        r = self.region(self.x, self.y)
        if r >= R["PC"] and r <= R["BUG"]:
            if r == R["PC"]:
                self.pc_hit()
            elif r == R["SPEAKER"]:
                if self.cards[SOUND]:
                    s = T["speaker"]
                    if self.disc_hit((s["x"], s["y"]), s["r"], K["E_KICK"], K["SPK_V"]):
                        self.emit(EV_SPEAKER)
            elif self.bug_on:
                if self.disc_hit(T["bug"]["pos"][self.bug_i], T["bug"]["r"], K["E_KICK"], K["BUG_V"]):
                    self.bug_on = 0
                    self.bug_t = K["BUG_BACK"] >> 1 if self.mode == DEBUG else K["BUG_BACK"]
                    self.emit(EV_BUG)
        self.clamp()
        if self.cell(0, self.x, self.y):                 # pinched: nothing moved it out, so it stays put
            self.x = x0
            self.y = y0
            self.reverts += 1
            if self.band == 1:                           # under the upper flipper as it came down: it lies on
                self.fside[2] = 0                        # the board, so there is no under. Next step it is over it
        was = self.reg
        self.reg = r
        if r == was and (r <= R["LAST_EDGE"] or r > R["BUS"]):
            return
        if r <= R["LAST_EDGE"]:                          # things that happen as the ball comes onto them
            if r == R["INLANE"]:
                self.emit(EV_INLANE)
            elif r == R["OUTLANE"]:
                if self.vy > 0:                          # (not on the way up from the switch)
                    self.emit(EV_OUTLANE)
            elif r == R["SLIDE"]:
                self.emit(EV_SLIDE)
            elif r == R["ROOF"]:
                self.emit(EV_ROOF)
        elif r <= R["BUS"]:                              # things that take the ball
            if r == R["DRAIN"] or self.tilted and r != R["SWITCH"]:
                self.state = ST_DRAINED                  # (a tilted machine's bus and drive only lose the ball)
                self.timer = K["SERVE_T"]
                self.emit(EV_DRAIN)
            elif r == R["SWITCH"]:
                if self.kickback and self.vy > 0 and not self.tilted:
                    self.kickback = 0
                    self.x = T["kick"]["x"]
                    self.y = T["kick"]["y"]
                    self.vx = K["KB_VX"]
                    self.vy = -K["KB_VY"]
                    self.emit(EV_SWITCH)
            elif r == R["DRIVE"]:
                self.x = T["drive"]["x"]
                self.y = T["drive"]["y"]
                self.vx = self.vy = 0
                self.state = ST_DRIVE
                self.timer = K["HOLD_DISK"]
                self.clip = CL_DISK
                self.emit(EV_DISK, self.next_mode)
            else:
                self.from_play = 1
                self.onto_bus(-1 if self.x > 88 * 256 else 1)
        elif r >= R["GATE1"] and r <= R["GATE5"] and self.vy < 0:
            self.emit(EV_SLOT, 8 | (r - R["GATE1"]))     # 8: from below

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
        if self.nudge_cool:
            self.nudge_cool -= 1
        if self.state != ST_FREEZE:                      # what goes on by itself, and HLT stops
            if self.pch or self.pcv:
                self.pc_move()
            self.bug_t -= 1
            if self.bug_t == 0:
                self.bug_t = K["BUG_T"] >> 1 if self.mode == DEBUG else K["BUG_T"]
                if self.bug_on:
                    self.bug_i = self.bug_i + 1 if self.bug_i < 12 else 0
                else:
                    self.bug_on = 1
                    self.bug_i = 0
            if self.drop_t:                              # the bank fills again once the ball is clear of it
                self.drop_t -= 1
                if self.drop_t == 0:
                    b = self.BANK
                    cx = self.x >> 9
                    row = (((self.y >> 2) * 54613) >> 16) >> 7
                    if self.state == ST_PLAY and cx >= b[0] - 2 and row >= b[1] - 2 and cx < b[2] + 2 and row < b[3] + 2:
                        self.drop_t = 1
                    else:
                        self.drops = ALL_CHIPS
                        self.found = 0
        if self.state == ST_PLAY:
            press = keys & ~self.lastkeys
            if (press & (K_NL | K_NR | K_NU)) and self.nudge_cool == 0:
                self.nudge_cool = K["NUDGE_COOL"]
                if press & K_NL:
                    self.vx -= K["NUDGE"]
                if press & K_NR:
                    self.vx += K["NUDGE"]
                if press & K_NU:
                    self.vy -= K["NUDGE"]
                self.emit(EV_NUDGE)
            self.ball_step(keys)
        else:
            self.held(keys)
        krules(self, keys)
        self.lastkeys = keys

    def snapshot(self):
        c = self.cards
        return (self.x, self.y, self.vx, self.vy, self.state, self.timer, self.fp[0], self.fp[1], self.fp[2], self.fp[3],
                self.pch, self.pcv, self.bug_i | self.bug_on << 4, self.score, self.drops, self.gate, self.ball,
                self.mode, self.mode_t, c[0] | c[1] << 2 | c[2] << 4 | c[3] << 6 | c[4] << 8, self.lit, self.turbo,
                self.heat, self.clip, self.progs, self.kb, self.found | self.dlit << 5 | self.kickback << 6,
                self.parts | self.bugn << 4)


# ================================================================== rules ==
def relight(S):
    """The lit slot: the cheapest card that can be bought now. Asked only when the parts or the cards change."""
    S.lit = NOLIT
    best = S.parts + 1                                   # a price it cannot pay
    for i in LIT_ORDER:
        c = S.cards[i]
        if c < 3 and c + 1 < best:
            best = c + 1
            S.lit = i


def earn(S, n):
    if S.parts < PARTS_MAX:
        S.parts += n
        if S.parts > PARTS_MAX:
            S.parts = PARTS_MAX
        S.emit(EV_PART, S.parts)
        relight(S)


def fit(S, i, below):
    """Slot i used, from the bus (below 0) or shot up through (below 1): its next card, if there are the parts."""
    c = S.cards[i]
    if c == 3:
        S.emit(EV_CARDFULL, i)
        n = 1000 << below
    elif S.parts <= c:
        S.emit(EV_NEEDPARTS, i | (c + 1 - S.parts) << 4)
        n = 500
    else:
        n = (5000 if i == S.lit else 1000) << below
        S.parts -= c + 1
        S.cards[i] = c + 1
        S.emit(EV_CARD, i)
        if i == DISK:
            S.gate = 1
            S.dlit = 1
        relight(S)
    return 5000 << below if S.mode == RECALC else n      # RECALC lights all five


def program(S, n):
    K = S.K
    S.mode = n
    S.mode_t = K["BOOT_T"] if n == BOOTED else K["MODE_T"]
    S.debug_n = 0
    S.recalc = 0
    S.pc_best = 0
    if n == BOOTED:
        S.emit(EV_BOOT)
        return
    S.next_mode = n + 1 if n < 5 else 1
    if n == MEMTEST:
        S.drop_t = 1                                     # (the ball is in the drive: clear of the bank)
    S.emit(EV_PROGRAM, n)


def turbo_off(S):
    S.turbo = 0
    S.emit(EV_TURBOOFF)


def krules(S, keys):
    """DESIGN sections 3 to 6. Reads the step's events; writes the score, the lamps and a few commands."""
    K = S.K
    if S.state == ST_PLAY:                               # the play clocks run only while a ball is loose
        if S.mode_t:
            S.mode_t -= 1
            if S.mode_t == 0:
                S.emit(EV_PROGEND, S.mode)
                if S.mode == BOOTED:                     # the counts start over, the cards are kept
                    S.progs = 0
                    S.next_mode = 1
                else:
                    S.progs |= 1 << (S.mode - 1)         # run to its end: only then does it count for BOOT
                S.mode = 0
        if S.save_t:
            S.save_t -= 1
        if S.turbo:
            S.heat += K["HEAT_UP"][S.cards[TURBO]]
            if S.heat >= K["HEAT_MAX"]:
                S.heat = K["HEAT_MAX"]
                S.hot = 1
                S.emit(EV_HOT)
                turbo_off(S)
        elif S.heat:
            S.heat -= K["HOT_DN"][S.cards[TURBO]] if S.hot else K["HEAT_DN"]
            if S.heat <= 0:
                S.heat = 0
                S.hot = 0
    if S.tilt_m:
        S.tilt_m -= 1
    if keys & ~S.lastkeys & K_PLUNGE and S.cards[TURBO] and not S.tilted and (S.state == ST_PLAY or S.state == ST_BUS):
        if S.turbo:
            turbo_off(S)
        elif not S.hot:
            S.turbo = 1
            S.emit(EV_TURBOON)
    if not S.ev:
        return
    add = 0
    touch = 0
    saver = S.mode == SAVER                              # (a program that ends on this step still pays for it)
    mul = 10 if S.mode == BOOTED else 1
    if S.turbo:
        mul += mul
    i = 0
    while i < len(S.ev):
        e = S.ev[i]
        i += 1
        code = e >> 8
        arg = e & 255
        if code == EV_FLIP:
            continue
        if code == EV_CHIP:
            add += 2000 if S.mode == MEMTEST else 500
            touch = 1
            S.found += 1
            if S.tilted:
                continue
            S.kb += 1
            S.chipn += 1
            if S.chipn == 8:
                S.chipn = 0
                S.dlit = 1                               # (a lamp: it says nothing while the door is shut)
                S.emit(EV_BANK)
                earn(S, 1)
            if S.drops == 0 and S.drop_t == 0:
                add += 64000
                S.drop_t = K["DROP_RESET"]
                S.fulls += 1
                if S.fulls == 1:
                    S.xlit = 1
                S.freeze(K["HOLD_MEMFULL"], CL_MEMFULL)
                S.emit(EV_MEMFULL)
        elif code == EV_CAP:
            add += 100
            touch = 1
        elif code == EV_SLING:
            add += 10
            touch = 1
        elif code == EV_PANEL:                           # the inherited stand-up: which one is told apart here
            touch = 1
            if arg:
                add += 50
                S.emit(EV_FAN)
            else:
                add += 100
                S.emit(EV_DRIVESHUT)
        elif code == EV_SLOT:
            if S.tilted:
                continue
            c = arg & 7
            n = S.cards[VIDEO]
            add += fit(S, c, arg >> 3)
            if S.cards[VIDEO] != n:
                if arg >> 3:
                    S.bus_lock = K["HOLD_VIDEO"]         # it is on its way up: the bus keeps it for the clip
                else:
                    S.freeze(K["HOLD_VIDEO"], CL_VIDEO)
            if S.mode == RECALC:
                S.recalc |= 1 << c
                b = S.recalc
                n = (b & 1) + (b >> 1 & 1) + (b >> 2 & 1) + (b >> 3 & 1) + (b >> 4)
                if n == 3:
                    S.recalc = 0
                    add += 30000
                    S.emit(EV_RECALC)
        elif code == EV_ONBUS:
            if arg:
                add += 1000
        elif code == EV_OFFBUS:
            if S.fresh:                                  # the ball's own save runs from its first drop
                S.fresh = 0
                S.save_t = 0 if S.saved else K["SAVE_T"]
        elif code == EV_PCHIT:
            touch = 1
        elif code == EV_PC:
            add += PC_BENCH[arg] if S.mode == BENCHMARK else PC_PTS[arg]
            if arg > S.pc_best:
                S.pc_best = arg
            if arg >= 2 and not S.tilted:
                earn(S, 2 if arg == 4 else 1)
            if arg == 4 and not S.tilted:
                S.emit(EV_HALT)
                if S.xlit:
                    S.xlit = 0
                    S.extra += 1
                    S.emit(EV_EXTRA)
                if S.state == ST_PLAY:
                    S.freeze(K["HOLD_HALT"], CL_HALT)
        elif code == EV_SPEAKER:
            n = S.cards[SOUND]
            add += 300 if n < 2 else 600 if n == 2 else 900
            touch = 1
        elif code == EV_DISK:
            add += 6000 if S.cards[DISK] >= 2 else 3000
            earn(S, 1)
            if S.mode == 0 and (S.dlit or S.cards[DISK] == 3):
                S.dlit = 0
                if S.progs == 31 and S.cards[VIDEO] == 3:
                    S.timer = K["HOLD_BOOT"]
                    S.clip = CL_BOOT
                    program(S, BOOTED)
                else:
                    program(S, S.next_mode)
        elif code == EV_BUG:
            touch = 1
            if S.mode == DEBUG:
                S.debug_n += 1
                n = S.debug_n
                while n:                                 # 10,000, then 2,000 more each time
                    add += 2000
                    n -= 1
                add += 8000
            else:
                add += 2500
            S.bugn += 1
            if S.bugn >= K["BUG_PART"] and not S.tilted:
                S.bugn = 0
                earn(S, 1)
            if S.kickback == 0:
                S.kickback = 1
                S.emit(EV_SWITCHLIT)
        elif code == EV_INLANE or code == EV_SLIDE:
            add += 100
        elif code == EV_OUTLANE:
            add += 500
        elif code == EV_NUDGE:
            S.tilt_m += K["TILT_ADD"]
            if S.tilt_m > K["TILT_MAX"]:
                if not S.tilted:
                    S.tilted = 1
                    if S.turbo:
                        turbo_off(S)
                    S.emit(EV_TILT)
            elif S.tilt_m > K["TILT_ADD"]:
                S.emit(EV_TILTWARN)
        elif code == EV_DRAIN:
            if S.turbo:
                turbo_off(S)
            if S.mode == BOOTED and not S.tilted:
                S.emit(EV_SAVED)                         # while os8088 runs a lost ball is served again
            elif (S.save_t or S.T.get("retry") and S.clean and not S.saved) and not S.tilted:
                S.save_t = 0
                S.saved = 1
                S.emit(EV_SAVED)
            else:
                n = 0 if S.tilted else S.kb * 1600
                S.last_bonus = n
                while S.cards[MEMORY] and n and S.last_bonus < n * (S.cards[MEMORY] + 1):
                    S.last_bonus += n                    # x2, x3, x4: adds
                S.score += S.last_bonus
                S.timer = K["BONUS_T"]
                S.bonus_hold = K["BONUS_T"] - K["BONUS_MIN"]
                if S.tilted:
                    S.clip = CL_PARITY
                    S.bonus_hold = K["BONUS_T"] - K["HOLD_PARITY"]
                S.kb = 0
                S.saved = 0
                S.fresh = 1
                S.tilted = 0
                S.tilt_m = 0
                S.mode = 0
                S.mode_t = 0
                S.heat = 0
                S.hot = 0
                S.kickback = 1
                S.emit(EV_BALLEND, S.ball)
                if S.extra:
                    S.extra -= 1
                elif S.ball == S.balls:
                    S.state = ST_OVER
                    S.clip = CL_GAMEOVER
                    S.emit(EV_GAMEOVER)
                else:
                    S.ball += 1
                add = 0
                touch = 0
        if saver and touch:
            add += 1500
            touch = 0
    if add and not S.tilted:
        n = add * mul
        if S.hot:                                        # overheated: a quarter, until the bar is empty
            n >>= 2
        S.score += n
        if S.score > 9999999:
            S.score = 9999999


def load_sim(rate=140, table=None):
    import ktable
    t = table or ktable.load()
    return KSim(t, build_constants(rate, t))
