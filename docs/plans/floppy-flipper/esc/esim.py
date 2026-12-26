#!/usr/bin/env python3
"""ESCAPEMENT's reference model: ESim, over Event Horizon's (../sim/ffsim.py). INTEGERS ONLY.

What is inherited, untouched: line, dir64, emit, flipper_hit, bounce, move, clamp. flippers_move, disc_hit and
soft_touch are 640K's (../k640/ksim.py), line for line. The rest is this table's. ../sim/ffsim.py's formats,
shifts and rounding hold here; read its docstring first. MODEL.md is this file in words, with the numbers.

NOTHING HERE DIVIDES, TAKES A ROOT OR USES A FLOAT AT RUN TIME. build_constants() does all three, on the host,
once a step rate, and what it makes is a table.

A STEP THAT TOUCHES NOTHING costs less than Event Horizon's: no region has a force of its own, one compare says
the ball is over what it was over, and ONE countdown stands for all the clocks of the rules (they are tenths of
a second, and only the step that ends a tenth looks at them).

STATES   ST_PLAY a loose ball; ST_RAIL riding (one place, one speed). In every other state no physics touches it:
         ST_WAIT in the shaft, ST_CARRY along a path of legs, ST_BOX in the music box, ST_CATCH in the sprung cup,
         ST_BACK going back along its own way, ST_FREEZE stopped where it is, whatever it was doing, ST_DRAINED,
         ST_OVER. The play clocks run in ST_PLAY and ST_RAIL.
CLIP     while the ball is held, self.clip is what the display shows for it (CL_*), 0 nothing.
KEYS     K_LEFT, K_RIGHT, K_PLUNGE (Space) and the three nudges.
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
from etable import SEG_FOOT, SEG_HOME, SEG_JOIN, SEG_NEXT, SEG_POINTS, SEG_TRAP, SEG_UP  # noqa: E402

ST_WAIT, ST_CARRY, ST_RAIL, ST_BOX, ST_FREEZE, ST_CATCH, ST_BACK = 1, 2, 5, 6, 7, 8, 9
CLIP_NAMES = ["", "stopped", "wound", "run", "lid", "back", "midnight", "runs", "missed", "tilt", "gameover"]
(CL_NONE, CL_STOPPED, CL_WOUND, CL_RUN, CL_LID, CL_BACK, CL_MIDNIGHT, CL_RUNS, CL_MISSED, CL_TILT, CL_GAMEOVER) = range(11)
CLIP_FRAMES = [0, 16, 16, 14, 10, 11, 36, 42, 16, 20, 22]              # DESIGN 6, twelve a second
WIND, SIGNALS, MUSIC, MICE, CLOCK = range(5)                           # the owl's five jobs
JOB_AT = [2, 2, 1, 1, 0]                                               # where she looks for each: 0 up, 1 across, 2 down
LAUNCH, UNDER = 0, 1                                                   # the carried paths

# Events. The ones the inherited code raises keep ffsim's numbers; the names are DESIGN section 5's, and three are
# the code's own, which the rules turn into those on the same step: TARGET (a thing was hit: its argument is the
# region less KEY0), HEAD (her head was knocked) and DRAIN.
EV = dict(CUP=ffsim.EV_BUMPER, HEAD=ffsim.EV_SLING, TARGET=ffsim.EV_STANDUP, MOUSE=ffsim.EV_DROP, SPIN=ffsim.EV_SPIN,
          OUTLANE=ffsim.EV_OUTLANE, DRAIN=ffsim.EV_DRAIN, LAUNCH=ffsim.EV_LAUNCH, FLIP=ffsim.EV_FLIP, NUDGE=ffsim.EV_NUDGE,
          SERVE=ffsim.EV_SERVE, GAMEOVER=ffsim.EV_OVER, SAVED=ffsim.EV_SAVED, TILT=ffsim.EV_TILT,
          RAIL=41, ROLLBACK=42, TRAP=43, HOME=44, UP=45, ROUND=46, POINTS=47, LEVER=48, HUNT=49, KEY=50, BOB=51, STRIKE=52,
          WHEEL=53, VANE=54, HOOT=55, LATCHED=56, UNLATCHED=57, MICE=58, UNDER=59, POPUP=60, GRAB=61, PICK=62, SONG=63,
          SONGEND=64, JOB=65, CUCKOO=66, BIRD=67, MIDNIGHT=68, STROKE=69, RUNS=70, MISSED=71, SLIP=72, CAUGHT=73, SPRING=74,
          TURNBACK=75, FORWARD=76, TILTWARN=77, LOST=78)
EV_NAMES = {v: k for k, v in EV.items()}
globals().update({"EV_" + k: v for k, v in EV.items()})

STROKES = 12
ASKED = 8                                                 # in JOB's argument, with the job: it was the one she asked for
SCORE_MAX = 9999999
BACK_FRAMES = 55                                          # time runs back for five whole turns of its clip, 4.58 s
RING = 164                                                # places kept, four steps apart: that is 161 of them at 140 a second
ON_RAIL = 0xC000                                          # a kept place's second word from here up: the ball was riding
# a night's numbers, a word each: what each of the five jobs needs, then lengths in tenths of a second
(N_WIND, N_SIGNALS, N_MUSIC, N_MICE, N_CLOCK, N_SAVE, N_LATCH, N_SLIP, N_BACKS, N_HOLD, N_MID, N_SWING) = range(12)


def level(n):
    """ttables.js's t.level(n), with midnight's length. The swing is in seconds here."""
    return dict(keys=min(6, 3 + n), music=1 if n < 3 else 2, mice=3 if n < 3 else 4 if n < 5 else 5, clock=min(4, 1 + n),
                save=max(4, 12 - 2 * n), latch=max(6, 17 - 2 * n), swing=max(1.3, 2.15 - 0.15 * n), slip=0 if n < 3 else max(12, 36 - 6 * n),
                backs=1 if n < 3 else 2, hold=3 if n < 5 else 2, mid=max(25, 50 - 5 * n))


NIGHTS = 6                                                # from the sixth on they are all alike


def legs(path, seconds, rate):
    """A path of points (8.8) as legs [steps, dx, dy]: whole steps a leg, constant deltas, the leg's end
    snapped to the point. The steps come to round(seconds * rate) exactly. (640K's.)"""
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


DROPPED = ("FIN_T FIN_TOT FREE_VX FREE_VY G_RAMP G_LANE RAMP_AX MOON_V CAP_R CAP_V WELL_G WELL_G_IN DISK_R HOLE_HOLD HOLE_COOL "
           "EJECT_VX EJECT_VY WORM_R WORM_HOLD WORM_COOL WORM_V RAMP_VMIN FOOT_V SPIN_UNIT SPIN_DECAY PL_SUB PL_STEP PL_MAX PL_REST "
           "PL_V SKILL_T ORBIT_WIN KB_VX KB_VY BONUS_T BONUS_MIN DROP_RESET SAVE_T MODE_T").split()


def build_constants(rate=140, table=None):
    """ffsim's constants less what this table has not got, and its own. Tuned at 140 and scaled as ffsim scales."""
    v = 140.0 / rate

    def spd(x):                                          # 8.8 a step at 140
        return max(1, int(round(x * v)))

    def ups(x):                                          # units a second -> 8.8 a step
        return int(round(x * 256.0 / rate))

    def clip(c):                                         # never shorter than the clip
        return -(-CLIP_FRAMES[c] * rate // 12)

    K = ffsim.build_constants(rate)
    for k in DROPPED:
        del K[k]
    pull = int(round(0.9 * rate))
    K.update(
        STEPS=4, TENTH=rate // 10,
        E_RUBBER=K["E_WALL"],                # a thing that is hit throws the ball back as a wall does
        KICK_MIN=spd(33),                    # ... and says so at any blow that bounces at all (REST_V)
        BUMP_V=spd(512),                     # a cup
        SLING_V=spd(256), SLING_MIN=spd(37),  # her head
        BIRD_E=166, BIRD_V=spd(400),
        E_WHEEL=115, WHEEL_MIN=spd(73), WHEEL_KICK=ups(60), WHEEL_GRIP=90,
        E_BOB=128, BOB_MIN=ups(20),
        # THE FLIPPERS ARE THE PLAYED TABLE'S: the stroke is at its full rate at once (57 degrees in 64 ms), nothing
        # caps what it throws, and the rubber grips half as hard as Event Horizon's. See MODEL.md 4
        W_UP=spd(18), ACC_UP=spd(18), ACC_UP2=spd(18), CAP0=0, FRIC_N=1,
        # the rail: speeds are 5.11 a step there, places 8.8
        RAIL_G=int(round(306.25 * 0.72 * 2048 / rate / rate * 256)),      # gravity's share of a slope of one, 5.19
        RAMP_MIN=ups(120), SIDING_MIN=ups(60), VANE_MIN=ups(80), ROUND_MIN=ups(40), TRAP_VY=ups(30),
        # THE LAUNCH IS A DROP on to the clock's head, a little to the left: 26 units a second for a tap, 80 for a full
        # pull. A short pull rolls off the clock to the right, a longer one to the left. (The played table asks for 90
        # to 420, but its ball met the dome on its first step and kept a seventh of it: this is what was played.)
        PULL_MAX=pull, PULL_K=int(round(54 * 256.0 / rate * 256 / pull)), LAUNCH_V=ups(26), LAUNCH_VY=ups(180),
        DRAWER_V=ups(230), POPUP_V=ups(20), SPRING_V=ups(520),
        CATCH_SAVE=int(round(0.55 * rate)), CATCH_BACK=int(round(0.9 * rate)), HOLD_BOX=int(round(2.4 * rate)),
        HOLD_WAKE=int(round(1.2 * rate)),     # and this much longer if that went towards the job: the display has it to say first
        SERVE_T=int(round(0.7 * rate)),
        HOLD_MIDNIGHT=clip(CL_MIDNIGHT), HOLD_RUNS=clip(CL_RUNS), HOLD_MISSED=clip(CL_MISSED), HOLD_TILT=clip(CL_TILT),
        REWIND=-(-BACK_FRAMES * rate // 48), JUMP=4 * K["VMAX"],
        # tenths of a second
        STILL_T=15, STILL_V=spd(32), SHAKE_VX=ups(60), SHAKE_VY=ups(200),
        SONG_T=300, BIRD_T=200, SAVE_MORE=50, MICE_T=200, HUNT_T=90, STROKE_T=4, HOOT_T=6, BOARD_T=3,
    )
    if table:
        K["SWING"] = [f["swing"] for f in table["flippers"]]
        K["LAUNCH_LEGS"] = legs(table["launch"], clip(CL_STOPPED) / rate, rate)
        K["UNDER_LEGS"] = legs(table["under"], clip(CL_RUN) / rate, rate)
        K["WHEEL_V"] = [ups(w["spin"]) for w in table["wheels"]]
        g = [int(round(K["RAIL_G"] * s["uy"] / 16384.0 / 256)) for s in table["segs"]]
        K["SEG_G"] = [x if abs(x) >= 2 else 2 if s["uy"] >= 0 else -2 for x, s in zip(g, table["segs"])]   # (no level rail: a ball never stops on one)
        K["NIGHTS"] = []
        for n in range(1, NIGHTS + 1):
            w = level(n)
            K["NIGHTS"].append([w["keys"], 3, w["music"], w["mice"], w["clock"], w["save"] * 10, w["latch"] * 10, w["slip"] * 10,
                                w["backs"], w["hold"], w["mid"] * 10, int(round(65536 / (w["swing"] * rate)))])
    return K


class ESim(ffsim.Sim):
    """One game of ESCAPEMENT on a compiled table. All state is integers."""

    def __init__(self, table, K=None):                    # (not the base's: that one is for Event Horizon's props)
        self.T = t = table
        self.K = K or build_constants(140, table)
        D = t["data"]
        self.COLS, self.ROWS = t["cols"], t["rows"]
        self.MAP0, self.REGS = D["map0"], D["regions"]
        self.NORMX = [n[0] for n in t["normals"]]
        self.NORMY = [n[1] for n in t["normals"]]
        self.R = t["regions"]
        self.DROPS = []
        for p in t["patches"]:
            rec = (p["cx0"], p["cy0"], p["cx0"] + p["cw"], p["cy0"] + p["ch"], p["cw"], D[p["blob"]])
            if p["kind"] == "gate":
                self.GATE = rec
            else:
                self.DROPS.append(rec)
        self.BANK = (self.DROPS[0][0], self.DROPS[0][1], self.DROPS[2][2], self.DROPS[2][3])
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
        # THE FLIPPERS' BANDS, as 640K's: 1 the top flipper, 2 the claw, 3 the pair at the foot
        f = self.FL
        self.BAND_U = (f[2]["py"] + f[2]["by0"], f[2]["py"] + f[2]["by1"])
        self.BAND_M = (f[3]["py"] + f[3]["by0"], f[3]["py"] + f[3]["by1"])
        self.BAND_L = min(f[0]["py"] + f[0]["by0"], f[1]["py"] + f[1]["by0"])
        assert self.BAND_U[1] < self.BAND_M[0] and self.BAND_M[1] < self.BAND_L
        self.SEGS = t["segs"]
        self.FIRST, self.LAST = t["piece_first"], t["piece_last"]
        self.reset()

    # ------------------------------------------------------------ state ---
    def reset(self):
        self.t = 0
        self.x, self.y = self.T["wait"]
        self.vx = self.vy = 0
        self.level = 0                                   # (move() asks: the one level)
        self.state = ST_DRAINED
        self.timer = 1                                   # serve on the first step
        self.clip = 0
        self.charge = 0                                  # ST_WAIT: steps the shaft has been wound
        self.leg = self.legn = 0                         # ST_CARRY: the leg, its steps left; ST_BACK: legn, of 4
        self.path = 0
        self.seg = 0                                     # ST_RAIL: the segment
        self.s = 0                                       # the place on it, 8.8
        self.v = 0                                       # the speed up the piece, 5.11 a step
        self.points = 0                                  # the blade: 0 to the left, 1 to the right
        self.fz_st = self.fz_t = self.fz_clip = 0        # ST_FREEZE: what it stopped
        self.well = 0                                    # ST_CATCH: 1 it will spring, 2 time will turn back
        self.phase = 0                                   # the pendulum, 65,536 a whole swing there and back
        self.gate = 1                                    # 0 the latch is across the left drop (the base's word: solid when 0)
        self.drops = 7                                   # bit i: mouse i is out
        self.hitdrop = -1
        self.fp = [0, 0, 0, 0]
        self.fw = [0, 0, 0, 0]
        self.fd = [0, 0, 0, 0]
        self.fcap = [0, 0, 0, 0]
        self.fside = [0, 0, 0, 0]
        self.fup = 0
        self.band = 0
        self.keys = self.lastkeys = 0
        self.reg = 0
        self.nudge_cool = 0
        self.reverts = 0
        self.ev = []
        self.ringa = [0] * RING                          # the way it came: a place every fourth step
        self.ringb = [0] * RING
        self.rh = 0                                      # where the next one goes
        self.rn = 0                                      # how many there are
        self.rl = 0                                      # ST_BACK: places still to go back through
        self.dx = self.dy = 0                            # ST_BACK: a step of the way to the next one
        self.px, self.py = 0, 0                          # ... and where it set out from
        # the rules' state. Clocks (_t) are tenths of a second of play; 0 is off
        self.tenth = self.K["TENTH"]
        self.score = 0
        self.ball = 1
        self.balls = 3                                   # a game's (the options: FLIPPER-SPEC 95.5)
        self.night = 1
        self.back = 1                                    # turns back held
        self.dest = 0                                    # the lever last struck: 0 the box, 1 the owl, 2 the clock
        self.song = 0                                    # 1 + the song that plays
        self.pick = 0
        self.save_t = 0
        self.saved = 0                                   # this ball was given back once
        self.song_t = self.bird_t = self.latch_t = self.mice_t = self.slip_t = self.mid_t = 0
        self.hunt_t = self.stroke_t = self.hoot_t = self.board_t = 0
        self.hunt = 0
        self.still = 0                                   # tenths a loose ball has lain where nothing holds it
        self.tilt_m = 0
        self.tilted = 0
        self.did = [0, 0, 0, 0, 0]
        self.levs = 0                                    # bit n: lever n has been struck tonight
        self.done = self.hour = self.ask = self.strokes = self.mid = 0
        nightfall(self)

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
            if cx < g[2] and row >= g[1] and row < g[3] and cx >= g[0]:
                return g[5][(row - g[1]) * g[4] + (cx - g[0])]
        if self.drops:
            b = self.BANK
            if row >= b[1] and row < b[3] and cx < b[2] and cx >= b[0]:
                for i in range(3):
                    g = self.DROPS[i]
                    if self.drops & (1 << i) and row >= g[1] and row < g[3]:
                        c = g[5][(row - g[1]) * g[4] + (cx - g[0])]
                        if c:
                            self.hitdrop = i
                            return c
        return 0

    def region(self, x, y):
        i = (((((y >> 2) * 54613) >> 16) >> 6) >> 2) * 80 + (x >> 10)
        if i < 0 or i >= 12800:
            return 0
        return self.REGS[i]

    # ---------------------------------------------------------- flippers --
    def flippers_move(self, keys):
        """640K's: ffsim's stroke for four flippers."""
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
    def loose(self, x, y, vx, vy):
        """The ball is on the floor and free, at a place, at a speed."""
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.state = ST_PLAY
        self.clip = CL_NONE
        self.reg = 0
        self.band = 0
        self.fside = [0, 0, 0, 0]

    def serve(self):
        x, y = self.T["wait"]
        self.loose(x, y, 0, 0)
        self.state = ST_WAIT
        self.charge = 0
        self.rn = 0
        self.emit(EV_SERVE)

    def carry(self, path, clip):
        self.path = path
        self.leg = 0
        self.legn = (self.K["UNDER_LEGS"] if path else self.K["LAUNCH_LEGS"])[0][0]
        self.x, self.y = self.T["under" if path else "launch"][0]
        self.state = ST_CARRY
        self.clip = clip
        self.vx = self.vy = 0

    def freeze(self, steps, clip):
        """The table stops, whatever the ball is doing; then it goes on with that."""
        if self.state != ST_FREEZE:
            self.fz_st = self.state
            self.fz_t = self.timer
            self.fz_clip = self.clip
            self.state = ST_FREEZE
        elif self.timer >= steps:
            return                                       # two at once: the longer stands
        self.timer = steps
        self.clip = clip

    def held(self, keys):
        """A step of a ball that is not loose and not riding."""
        K = self.K
        T = self.T
        st = self.state
        if st == ST_CARRY:
            L = K["UNDER_LEGS"] if self.path else K["LAUNCH_LEGS"]
            g = L[self.leg]
            self.legn -= 1
            if self.legn:
                self.x += g[1]
                self.y += g[2]
                return
            self.leg += 1
            x, y = T["under" if self.path else "launch"][self.leg]
            if self.leg < len(L):
                self.x = x
                self.y = y
                self.legn = L[self.leg][0]
            elif self.path:
                self.loose(x, y, K["POPUP_V"], 0)
                self.emit(EV_POPUP)
            else:
                self.loose(x, y, -(K["LAUNCH_V"] + ((self.charge * K["PULL_K"]) >> 8)), K["LAUNCH_VY"])
            return
        if st == ST_WAIT:
            if keys & (K_LEFT | K_RIGHT | K_PLUNGE):
                if self.charge < K["PULL_MAX"]:
                    self.charge += 1
            elif self.charge:
                self.carry(LAUNCH, CL_STOPPED if self.ball == 1 and self.saved == 0 else CL_WOUND)
                self.save_t = 0 if self.saved else K["NIGHTS"][self.row][N_SAVE]
                self.emit(EV_LAUNCH)
            return
        if st == ST_BACK:
            self.back_step()
            return
        self.timer -= 1
        if st == ST_BOX:
            press = keys & ~self.lastkeys
            if press & (K_LEFT | K_RIGHT):               # which song: left the one before, right the one after
                self.pick += -1 if press & K_LEFT else 1
                if self.pick < 0:
                    self.pick = 2
                if self.pick > 2:
                    self.pick = 0
                self.emit(EV_PICK, self.pick)
        if self.timer > 0:
            return
        if st == ST_FREEZE:
            self.state = self.fz_st
            self.timer = self.fz_t
            self.clip = self.fz_clip
        elif st == ST_BOX:
            x, y = T["drawer"]
            self.loose(x, y, K["DRAWER_V"], 0)           # out of the drawer, over the ramp, onto her claw
            self.song = 1 + self.pick
            self.song_t = K["SONG_T"]
            self.emit(EV_SONG, self.pick)
        elif st == ST_CATCH:
            if self.well == 1:
                self.save_t = 0
                self.saved = 1
                self.loose(self.x, self.y, 0, -K["SPRING_V"])
                self.emit(EV_SPRING)
            else:
                self.turn_back()
            self.well = 0
        else:
            self.serve()

    # ---------------------------------------------------- time turned back --
    def keep(self):
        """The place the ball is at, into the ring: two words. Loose: x in 128ths, y in 64ths. Riding: the place on
        the segment, and the segment with ON_RAIL (no y in 64ths comes to that)."""
        i = self.rh
        if self.state == ST_RAIL:
            self.ringa[i] = self.s
            self.ringb[i] = ON_RAIL | self.seg
        else:
            self.ringa[i] = self.x >> 1
            self.ringb[i] = self.y >> 2
        i += 1
        self.rh = 0 if i == RING else i
        if self.rn < RING:
            self.rn += 1

    def turn_back(self):
        self.back -= 1
        self.vx = self.vy = 0
        if self.rn == 0:
            self.keep()
        self.state = ST_BACK
        self.clip = CL_BACK
        self.rl = self.rn if self.rn < self.K["REWIND"] else self.K["REWIND"]
        self.emit(EV_TURNBACK)
        self.back_aim()

    def back_aim(self):
        """The next place back, and a quarter of the way to it as a step."""
        self.rh = self.rh - 1 if self.rh else RING - 1
        self.rn -= 1
        self.rl -= 1
        self.px = self.x
        self.py = self.y
        self.legn = 4
        x, y = self.kept(self.rh)
        self.dx = (x - self.x) >> 2
        self.dy = (y - self.y) >> 2

    def kept(self, i):
        a = self.ringa[i]
        b = self.ringb[i]
        if b < ON_RAIL:
            return a << 1, b << 2
        g = self.SEGS[b - ON_RAIL]
        return g["x"] + r14(g["ux"] * a), g["y"] + r14(g["uy"] * a)

    def back_step(self):
        self.legn -= 1
        if self.legn:
            self.x += self.dx
            self.y += self.dy
            return
        i = self.rh
        self.x, self.y = self.kept(i)
        if self.rl:
            self.back_aim()
            return
        b = self.ringb[i]
        if b < ON_RAIL and self.rn and self.cell(0, self.x, self.y):
            self.rl = 1                                  # a mouse or the latch stands there now: one place more
            self.back_aim()
            return
        # time goes on: from here, with half the speed it had between this place and the one after it
        dx = self.px - self.x
        dy = self.py - self.y
        j = self.K["JUMP"]
        if dx > j or dx < -j or dy > j or dy < -j:       # it was being held, between those two
            dx = dy = 0
        if b < ON_RAIL:
            self.loose(self.x, self.y, shr(dx, 3), shr(dy, 3))
        else:                                            # on the rail it rides on as it was riding
            self.loose(self.x, self.y, 0, 0)
            self.state = ST_RAIL
            self.seg = b - ON_RAIL
            self.s = self.ringa[i]
            g = self.SEGS[self.seg]
            self.v = r14(dx * g["ux"] + dy * g["uy"]) << 1
        self.emit(EV_FORWARD)

    # ---------------------------------------------------------- the rail --
    def board(self, seg, v):
        self.state = ST_RAIL
        self.seg = seg
        self.s = 512                                     # two units up
        self.v = v << 3
        self.vx = self.vy = 0

    def leave(self, seg, end, v):
        """Off the rail at one end of a segment, at a speed (8.8) along it."""
        g = self.SEGS[seg]
        x = g["x"]
        y = g["y"]
        if end:
            x += r14(g["ux"] * g["len"])
            y += r14(g["uy"] * g["len"])
        self.loose(x, y, r14(g["ux"] * v), r14(g["uy"] * v))
        self.set_points(self.dest)

    def set_points(self, to):
        """The blade: over if it is not there already."""
        to = 1 if to else 0
        if to != self.points:
            self.points = to
            self.emit(EV_POINTS, to)

    def trap(self, seg, end, code):
        """A trapdoor at a join: 1 if it was open, and the ball is through it with an eighth of its speed."""
        i = code - SEG_TRAP
        if self.dest != i or i == 0 and self.song:       # (the box takes no ball while it plays)
            return 0
        self.leave(seg, end, self.v >> 6)
        if self.vy < self.K["TRAP_VY"]:
            self.vy = self.K["TRAP_VY"]
        self.emit(EV_TRAP, i)
        return 1

    def ride(self, keys):
        """A step on the rail: gravity's share, a little drag, the place, and a join if it came to one."""
        K = self.K
        press = keys & ~self.lastkeys
        if press & K_LEFT:                               # under a riding ball the flipper keys throw the points
            self.set_points(0)
        if press & K_RIGHT:
            self.set_points(1)
        i = self.seg
        g = self.SEGS[i]
        self.v += K["SEG_G"][i]
        self.v -= shr(self.v, K["DRAG_SH"])
        s = self.s + ((self.v + 4) >> 3)
        if s >= g["len"]:
            s -= g["len"]
            c = g["fwd"]
            if c >= SEG_TRAP and self.trap(i, 1, c):
                return
            if c == SEG_HOME:
                self.leave(i, 1, self.v >> 4)            # half its speed, out on the floor
                self.emit(EV_HOME)
                return
            if c == SEG_UP:
                self.leave(i, 1, (self.v >> 4) + (self.v >> 6))      # five eighths, on to the floor beside the wall
                self.x, self.y = self.T["up_out"]
                self.emit(EV_UP)
                return
            i = i + 1 if c != SEG_POINTS else self.FIRST["right"] if self.points else self.FIRST["left"]
            g = self.SEGS[i]
        elif s < 0:
            c = g["bck"]
            if c >= SEG_TRAP and self.trap(i, 0, c):
                return
            if c == SEG_FOOT:
                self.leave(i, 0, self.v >> 3)
                self.emit(EV_ROLLBACK)
                return
            i = self.LAST["up"] if c == SEG_JOIN else i - 1
            g = self.SEGS[i]
            s += g["len"]
        self.seg = i
        self.s = s
        self.x = g["x"] + r14(g["ux"] * s)
        self.y = g["y"] + r14(g["uy"] * s)

    # --------------------------------------------------- the round bodies --
    def disc_hit(self, px, py, r, e, kick):
        """640K's: a round thing at a place: 1 if the ball is on it, and it is put off it."""
        dx = self.x - px
        dy = self.y - py
        if dx <= -r or dx >= r or dy <= -r or dy >= r or m32(dx * dx + dy * dy) >= r * r:
            return 0
        n = self.dir64(dx, dy)
        self.bounce(n, e, kick)
        d = r - r14(dx * self.NORMX[n] + dy * self.NORMY[n])
        if d > 0:
            self.x += r14(d * self.NORMX[n])
            self.y += r14(d * self.NORMY[n])
        return 1

    def wheel_hit(self, i):
        """A wheel that turns: disc_hit, then a kick out along the normal and a pull round with the rim."""
        K = self.K
        w = self.T["wheels"][i]
        r = w["r"]
        dx = self.x - w["x"]
        dy = self.y - w["y"]
        if dx <= -r or dx >= r or dy <= -r or dy >= r or m32(dx * dx + dy * dy) >= r * r:
            return
        n = self.dir64(dx, dy)
        nx = self.NORMX[n]
        ny = self.NORMY[n]
        hit = self.bounce(n, K["E_WHEEL"] if r14(self.vx * nx + self.vy * ny) < -K["REST_V"] else 0, 0)
        k = K["WHEEL_KICK"] if hit >= K["WHEEL_MIN"] else 0
        g = r8((K["WHEEL_V"][i] - r14(self.vy * nx - self.vx * ny)) * K["WHEEL_GRIP"])     # what the rim gives it, along (-ny, nx)
        self.vx += r14(k * nx - g * ny)
        self.vy += r14(k * ny + g * nx)
        d = r - r14(dx * nx + dy * ny)
        if d > 0:
            self.x += r14(d * nx)
            self.y += r14(d * ny)
        if hit >= K["REST_V"]:
            self.emit(EV_WHEEL, i)

    def bob_place(self):
        """The bob: where it is, and its table's line. Half a swing is kept; the other half is its mirror."""
        b = self.T["bob"]
        i = self.phase >> 8
        q = b["path"][i & 127]
        return (b["x"] - q[0] if i & 128 else b["x"] + q[0]), b["y"] + q[1], q

    def bob_hit(self):
        """The bob: a disc that moves, and the bounce is on the speed they meet at."""
        K = self.K
        bx, by, q = self.bob_place()
        r = self.T["bob"]["r"]
        dx = self.x - bx
        dy = self.y - by
        if dx <= -r or dx >= r or dy <= -r or dy >= r or m32(dx * dx + dy * dy) >= r * r:
            return
        n = self.dir64(dx, dy)
        nx = self.NORMX[n]
        ny = self.NORMY[n]
        w = K["NIGHTS"][self.row][N_SWING]
        bvx = r8(q[2] * w)
        if self.phase & 0x8000:
            bvx = -bvx
        vn = r14((self.vx - bvx) * nx + (self.vy - r8(q[3] * w)) * ny)
        if vn < 0:
            j = r8(vn * (256 + K["E_BOB"]))
            self.vx -= r14(j * nx)
            self.vy -= r14(j * ny)
            if vn < -K["BOB_MIN"]:
                self.emit(EV_BOB)
        d = r - r14(dx * nx + dy * ny)
        if d > 0:
            self.x += r14(d * nx)
            self.y += r14(d * ny)

    # ---------------------------------------------------------- the ball --
    def soft_touch(self):
        """TOUCHED, a mouse is caught, however gently. (640K's chip_soft.)"""
        k = self.hitdrop
        if k >= 0 and self.drops & (1 << k):
            self.drops &= ~(1 << k)
            self.emit(EV_MOUSE, k)

    def ball_step(self, keys):
        K = self.K
        R = self.R
        x0 = self.x
        y0 = self.y
        # 2. forces: gravity and drag, and nothing else anywhere
        self.vy += K["G"]
        self.vx -= shr(self.vx, K["DRAG_SH"])
        self.vy -= shr(self.vy, K["DRAG_SH"])
        m = self.clamp()
        # 3. move
        if m > K["SUB_V"]:
            self.move(self.vx >> 1, self.vy >> 1, 1)
            self.soft_touch()
            self.move(self.vx - (self.vx >> 1), self.vy - (self.vy >> 1), 1)
        else:
            self.move(self.vx, self.vy, 0)
        self.soft_touch()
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
        if b == 3:
            self.flipper_hit(0)
            self.flipper_hit(1)
        elif b:
            self.flipper_hit(b + 1)
        # 5. what the ball is over, and the round things that are only there
        r = self.region(self.x, self.y)
        if r >= R["BODY"]:
            if r == R["SWEEP"]:
                self.bob_hit()
            elif r != R["BIRD"]:
                self.wheel_hit(r - R["WHEEL0"])
            elif self.bird_t:
                b = self.T["bird"]
                if self.disc_hit(b["x"], b["y"], b["r"], K["BIRD_E"], K["BIRD_V"]):
                    self.emit(EV_BIRD)
        m = self.clamp()
        if self.cell(0, self.x, self.y):                 # pinched: nothing moved it out, so it stays put
            self.x = x0
            self.y = y0
            self.reverts += 1
            self.fside = [0, 0, 0, 0]                    # (and which side of a flipper it is on is asked afresh)
        was = self.reg
        self.reg = r
        if r == was or r >= R["BODY"] or r <= R["LAST_WALL"]:
            return
        # 6. things that happen as the ball comes onto them
        if r == R["DRAIN"]:
            self.state = ST_DRAINED
            self.timer = K["SERVE_T"]
            self.emit(EV_DRAIN)
        elif self.tilted:
            return                                       # a tilted table takes nothing else
        elif r == R["SPIN"]:
            self.emit(EV_SPIN)
        elif r == R["VANE"]:
            if self.vy > K["VANE_MIN"] or self.vy < -K["VANE_MIN"]:
                self.emit(EV_VANE)
        elif r == R["OUTLANE"]:
            if self.vy > 0:                              # (not on the way up from the spring)
                self.emit(EV_OUTLANE)
        elif r == R["RAMP"]:
            if self.vy < -K["RAMP_MIN"]:
                self.board(self.FIRST["up"], -self.vy)
                self.emit(EV_RAIL)
        elif r == R["SIDING"]:
            if self.vx < -K["SIDING_MIN"] and self.vy < -K["SIDING_MIN"]:
                self.hunt = 1 if self.hunt_t == 0 else self.hunt + 1 if self.hunt < 5 else 5
                self.hunt_t = K["HUNT_T"]
                self.board(self.FIRST["siding"], m)      # its speed as clamp() measures one
                self.emit(EV_HUNT, self.hunt)
        elif r == R["ROUND"]:
            if self.vx > K["ROUND_MIN"]:
                self.emit(EV_ROUND)
        elif r == R["RUN"]:
            self.carry(UNDER, CL_RUN)
            self.emit(EV_UNDER)
        elif self.vy > 0 and (self.save_t or self.back):  # the catch, if it is armed
            self.well = 1 if self.save_t else 2
            self.x, self.y = self.T["catch"]
            self.vx = self.vy = 0
            self.state = ST_CATCH
            self.timer = K["CATCH_SAVE"] if self.well == 1 else K["CATCH_BACK"]
            self.emit(EV_CAUGHT, self.well)

    # ------------------------------------------------------------ a step --
    def step(self, keys):
        K = self.K
        self.t += 1
        self.ev = []
        self.keys = keys
        self.flippers_move(keys)
        st = self.state
        if st == ST_OVER:
            self.lastkeys = keys
            return
        if self.nudge_cool:
            self.nudge_cool -= 1
        if st != ST_FREEZE:                              # the pendulum; when time runs back, so does it
            w = K["NIGHTS"][self.row][N_SWING]
            self.phase = (self.phase - w if st == ST_BACK else self.phase + w) & 0xFFFF
        if st == ST_PLAY or st == ST_RAIL:
            if self.t & 3 == 0:
                self.keep()
            if st == ST_RAIL:
                self.ride(keys)
            else:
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
        erules(self)
        self.lastkeys = keys

    def snapshot(self):
        """Every word of the state, but for the ring (its places come out as x and y when time runs back)."""
        return [self.x, self.y, self.vx, self.vy, self.state, self.timer] + self.fp + self.fw + self.fcap + [
            self.fside[0] + 1 | self.fside[1] + 1 << 2 | self.fside[2] + 1 << 4 | self.fside[3] + 1 << 6,
            self.reg, self.clip, self.charge, self.leg, self.legn, self.seg, self.s, self.v, self.points, self.fz_st, self.fz_t,
            self.fz_clip, self.path,
            self.well, self.phase, self.gate, self.drops, self.nudge_cool, self.rh, self.rn, self.rl, self.score, self.ball,
            self.night, self.back, self.dest, self.song, self.pick, self.saved, self.save_t, self.song_t, self.bird_t,
            self.latch_t, self.mice_t, self.slip_t, self.mid_t, self.hunt_t, self.stroke_t, self.hoot_t, self.board_t,
            self.tenth, self.hunt, self.still, self.tilt_m, self.tilted] + self.did + [
            self.levs, self.done, self.hour, self.ask, self.strokes, self.mid]


FIELDS = ("x y vx vy state timer fp0 fp1 fp2 fp3 fw0 fw1 fw2 fw3 fcap0 fcap1 fcap2 fcap3 fside reg clip charge leg legn seg s v "
          "points fz_st fz_t fz_clip path well phase gate drops nudge_cool rh rn rl score ball night back dest song pick saved save_t song_t bird_t "
          "latch_t mice_t slip_t mid_t hunt_t stroke_t hoot_t board_t tenth hunt still tilt_m tilted did0 did1 did2 did3 did4 levs done "
          "hour ask strokes mid").split()


# ================================================================== rules ==
def pts(S, n):
    """Double while a song plays."""
    S.score += n + n if S.song else n
    if S.score > SCORE_MAX:
        S.score = SCORE_MAX


def nightfall(S):
    """A night begins (or the same one again): seven o'clock, and nothing done."""
    S.row = S.night - 1 if S.night < NIGHTS else NIGHTS - 1
    S.done = 0
    S.did = [0, 0, 0, 0, 0]
    S.levs = 0
    S.hour = 7
    S.mid = 0
    S.mid_t = 0
    S.strokes = 0
    S.ask = 0
    S.slip_t = S.K["NIGHTS"][S.row][N_SLIP] if S.dest else 0


def next_job(S, i):
    """The next job after i that is still to be done, round the five, and that CAN be gone on with now: not the music while
    the box is shut (a ball in it, or its song playing), not the mice while they are away. If none can be, the last that
    is open, which is i itself if that is; 5 for none."""
    N = S.K["NIGHTS"][S.row]
    left = 5
    for n in range(5):
        i = i + 1 if i < 4 else 0
        if S.did[i] < N[i]:
            left = i
            if i == MUSIC:
                if S.song == 0 and S.state != ST_BOX:
                    return i
            elif i != MICE or S.drops:
                return i
    return left


def pass_over(S, i):
    """Job i is not done and cannot be gone on with from now: she asks for another, if that is what she asked for."""
    if S.mid == 0 and S.ask == i:
        S.ask = next_job(S, i)


def stroke(S):
    K = S.K
    if S.stroke_t:
        return
    S.stroke_t = K["STROKE_T"]
    S.strokes += 1
    pts(S, 5000)
    S.emit(EV_STROKE, S.strokes)
    if S.strokes >= STROKES:
        pts(S, 100000)
        S.night += 1
        nightfall(S)
        S.back = K["NIGHTS"][S.row][N_HOLD]
        S.emit(EV_RUNS)
        S.freeze(K["HOLD_RUNS"], CL_RUNS)


def job(S, i):
    """One towards job i; at midnight, a stroke."""
    K = S.K
    if S.mid:
        stroke(S)
        return
    N = K["NIGHTS"][S.row]
    if S.did[i] >= N[i]:
        return
    S.did[i] += 1
    if S.did[i] < N[i]:
        return
    asked = ASKED if S.ask == i else 0                   # as it stands before she asks for the next
    pts(S, 20000 if asked else 10000)
    S.hour += 1
    S.done += 1
    if N[N_BACKS] == 1 or S.done & 1 == 0:               # an hour done is an hour handed back
        if S.back < N[N_HOLD]:
            S.back += 1
    S.emit(EV_JOB, i | asked)
    S.bird_t = K["BIRD_T"]
    S.emit(EV_CUCKOO)
    if S.done < 5:
        if S.ask == i:
            S.ask = next_job(S, 4)                       # the first there is
    else:
        S.mid = 1
        S.mid_t = N[N_MID]
        S.hour = 12
        if S.drops != 7:
            S.mice_t = 1                                 # at midnight the mice are out: at the next tenth of play
        S.emit(EV_MIDNIGHT)
        S.freeze(K["HOLD_MIDNIGHT"], CL_MIDNIGHT)


def mouse(S, k):
    """Mouse k is caught (it is down already)."""
    K = S.K
    S.board_t = K["BOARD_T"]
    pts(S, 1000)
    job(S, MICE)
    if S.drops == 0:
        if S.did[MICE] < K["NIGHTS"][S.row][MICE]:
            pass_over(S, MICE)
        pts(S, 5000)
        S.latch_t = K["NIGHTS"][S.row][N_LATCH]
        S.gate = 0
        S.mice_t = 1 if S.mid else K["MICE_T"]           # (and until it is over they come straight back)
        S.emit(EV_LATCHED)


def nearest_mouse(S):
    """The mouse that is out and nearest to the ball down the board, or -1."""
    ln = S.line(S.y)
    best = 9999
    k = -1
    for i in range(3):
        if S.drops & (1 << i):
            d = S.T["mice"][i] - ln
            if d < 0:
                d = -d
            if d < best:
                best = d
                k = i
    return k


def grab(S):
    """The box takes the ball: the next song but for the flippers' say."""
    K = S.K
    S.pick = S.pick + 1 if S.pick < 2 else 0
    S.vx = S.vy = 0
    S.state = ST_BOX
    S.timer = K["HOLD_BOX"]
    S.clip = CL_LID
    S.emit(EV_GRAB)
    n = S.did[MUSIC]
    job(S, MUSIC)
    if S.did[MUSIC] > n and S.mid == 0:                  # it counted (the night's fifth job is MIDNIGHT's to say)
        S.timer += K["HOLD_WAKE"]
        if S.did[MUSIC] < K["NIGHTS"][S.row][MUSIC]:
            pass_over(S, MUSIC)


def ball_search(S):
    """At the end of a tenth: a loose ball that lies still with every flipper down has lodged (between a cup and the
    board, once in 400 hours). After a second and a half of it the table gives it a push."""
    K = S.K
    if S.state != ST_PLAY or S.fup or S.vx > K["STILL_V"] or S.vx < -K["STILL_V"] or S.vy > K["STILL_V"] or S.vy < -K["STILL_V"]:
        S.still = 0
        return
    S.still += 1
    if S.still == K["STILL_T"]:
        S.still = 0
        S.vx = K["SHAKE_VX"] if S.phase & 0x100 else -K["SHAKE_VX"]
        S.vy = -K["SHAKE_VY"]


def clocks(S):
    """The end of a tenth of a second of play. The four that only cool down say nothing."""
    if S.save_t:
        S.save_t -= 1
    if S.hunt_t:
        S.hunt_t -= 1
    if S.stroke_t:
        S.stroke_t -= 1
    if S.hoot_t:
        S.hoot_t -= 1
    if S.board_t:
        S.board_t -= 1
    if S.bird_t:
        S.bird_t -= 1
    if S.song_t:
        S.song_t -= 1
        if S.song_t == 0:
            S.song = 0
            S.emit(EV_SONGEND)
    if S.latch_t:
        S.latch_t -= 1
        if S.latch_t == 0:
            S.gate = 1
            S.emit(EV_UNLATCHED)
    if S.mice_t:
        S.mice_t -= 1
        if S.mice_t == 0:                                # they come back once the ball is clear of them
            b = S.BANK
            cx = S.x >> 9
            row = S.line(S.y) >> 1
            if S.state == ST_PLAY and cx >= b[0] - 2 and row >= b[1] - 2 and cx < b[2] + 2 and row < b[3] + 2:
                S.mice_t = 1
            else:
                S.drops = 7
                S.emit(EV_MICE)
    if S.slip_t:
        S.slip_t -= 1
        if S.slip_t == 0 and S.dest:                     # the signal slips back to the music box
            S.dest = 0
            S.emit(EV_SLIP)
            if S.state != ST_RAIL:
                S.set_points(0)
    if S.mid_t:
        S.mid_t -= 1
        if S.mid_t == 0:
            S.emit(EV_MISSED)
            nightfall(S)
            S.freeze(S.K["HOLD_MISSED"], CL_MISSED)


def erules(S):
    """DESIGN section 3. Reads the step's events; writes the score, the story and a few commands."""
    K = S.K
    if S.state == ST_PLAY or S.state == ST_RAIL:
        S.tenth -= 1
        if S.tenth == 0:
            S.tenth = K["TENTH"]
            ball_search(S)
            if not S.tilted:
                clocks(S)
    if S.tilt_m:
        S.tilt_m -= 1
    i = 0
    while i < len(S.ev):
        e = S.ev[i]
        i += 1
        code = e >> 8
        arg = e & 255
        if code == EV_FLIP:
            continue
        if code == EV_DRAIN:
            if S.tilted == 0 and S.save_t:
                S.save_t = 0
                S.saved = 1
                S.emit(EV_SAVED)
            elif S.tilted == 0 and S.back:
                S.turn_back()
            else:
                S.emit(EV_LOST, S.ball)
                if S.tilted:
                    S.timer = K["HOLD_TILT"]
                    S.clip = CL_TILT
                    if S.drops == 0 and S.mice_t == 0:   # the last mouse went in the tilt: no rule heard it
                        S.mice_t = 1
                S.tilted = 0
                S.tilt_m = 0
                S.saved = 0
                if S.ball == S.balls:
                    S.state = ST_OVER
                    S.clip = CL_GAMEOVER
                    S.emit(EV_GAMEOVER)
                else:
                    S.ball += 1
        elif S.tilted:
            continue
        elif code == EV_TARGET:
            if arg < 6:
                pts(S, 500)
                S.emit(EV_KEY, arg)
                job(S, WIND)
            elif arg < 9:
                n = arg - 6
                pts(S, 500)
                S.emit(EV_LEVER, n)
                S.dest = n
                S.slip_t = K["NIGHTS"][S.row][N_SLIP] if n else 0
                S.set_points(n)
                if S.mid:
                    stroke(S)
                elif S.levs & (1 << n) == 0:
                    S.levs |= 1 << n
                    job(S, SIGNALS)
            elif arg == 9:
                if S.mid:
                    stroke(S)
                elif S.song:
                    pts(S, 50)
                else:
                    grab(S)
            elif arg == 10:
                pts(S, 500 * S.hour)
                S.emit(EV_STRIKE, S.hour)
                job(S, CLOCK)
            elif S.board_t == 0:                         # the board: the nearest mouse goes
                k = nearest_mouse(S)
                if k >= 0:
                    S.drops &= ~(1 << k)
                    S.emit(EV_MOUSE, k)
        elif code == EV_MOUSE:
            mouse(S, arg)
        elif code == EV_CUP or code == EV_BOB:
            pts(S, 100)
        elif code == EV_WHEEL:
            pts(S, 50)
        elif code == EV_SPIN or code == EV_VANE:
            pts(S, 200)
        elif code == EV_HEAD:
            if S.hoot_t == 0:
                S.hoot_t = K["HOOT_T"]
                pts(S, 250)
                S.emit(EV_HOOT)
                if S.mid == 0:                           # she thinks again
                    S.ask = next_job(S, S.ask)
        elif code == EV_RAIL:
            pts(S, 1000)
            if S.mid:
                stroke(S)
        elif code == EV_HUNT:
            pts(S, 1000 * arg)
            if S.mid:
                stroke(S)
        elif code == EV_TRAP:
            pts(S, 1500)
            if arg:
                S.hunt_t = K["HUNT_T"]
            else:
                grab(S)
        elif code == EV_HOME:
            pts(S, 1000)
        elif code == EV_UP or code == EV_ROUND:
            pts(S, 2000)
            job(S, CLOCK)
        elif code == EV_UNDER:
            pts(S, 2000)
            if S.mid:
                stroke(S)
            if S.drops:                                  # and a mouse, the first there is
                k = 0 if S.drops & 1 else 1 if S.drops & 2 else 2
                S.drops &= ~(1 << k)
                S.emit(EV_MOUSE, k)
        elif code == EV_BIRD:                            # the cuckoo sets the ball save again
            pts(S, 10000)
            S.bird_t = 0
            S.saved = 0
            S.save_t = K["NIGHTS"][S.row][N_SAVE] + K["SAVE_MORE"]
        elif code == EV_NUDGE:
            S.tilt_m += K["TILT_ADD"]
            if S.tilt_m > K["TILT_MAX"]:
                S.tilted = 1
                S.emit(EV_TILT)
            elif S.tilt_m > K["TILT_ADD"]:
                S.emit(EV_TILTWARN)


def load_sim(rate=140, table=None):
    import etable
    t = table or etable.load()
    return ESim(t, build_constants(rate, t))
