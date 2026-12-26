#!/usr/bin/env python3
"""ESCAPEMENT, proof by simulation: esim.py is run, by script, and counted. (../k640/kchecks.py is the pattern.)

    python3 docs/plans/floppy-flipper/esc/echecks.py            # everything: 4 cores, under three minutes
    python3 docs/plans/floppy-flipper/esc/echecks.py aim        # some parts: space hard play aim cradle throw story
                                                                #   holds back integers

Writes echecks.txt when it runs whole, and exits 1 if a hard check fails.

THE PLAYED TABLE'S FIGURES stand beside the model's: FLOAT below. They are what ../clockwork/tower's own scripts say
(tclumsy.js, taim.js, tcradle.js), and the players here are those scripts' players, line for line, random numbers and
all. One thing is counted otherwise: taim.js's `clock` is any touch of the clock, here it is the clock STRUCK from below.
"""
import math
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import esim  # noqa: E402
import etable  # noqa: E402
import ffsim  # noqa: E402
from esim import (K_LEFT, K_NL, K_NR, K_NU, K_PLUNGE, K_RIGHT, ST_BACK, ST_BOX, ST_CARRY, ST_CATCH, ST_DRAINED, ST_FREEZE,  # noqa: E402
                  ST_OVER, ST_PLAY, ST_RAIL, ST_WAIT)

E = esim.EV
NAMES = esim.EV_NAMES
RATES = (140, 120, 100)
LEFT, RIGHT, TOP, CLAW = 0, 1, 2, 3
FN = ["left", "right", "top", "claw"]
OUT = []
TABLE = None

# misses -> a ball's median, 10th, 90th, mean s; a game, minutes; jobs a game (median); midnights in 40 games, won; lost left,
# middle; the score, median. By tclumsy.js's player over 160 games (its own 40 are too few: at 10% a ball's median moves
# between 90 and 150 s from one 40 to the next, on both tables)
FLOAT_PLAY = {.10: (144, 17, 556, 226, 12.3, 19, 127, 65, 40, 53, 1237950), .25: (51, 14, 230, 88, 3.6, 5, 36, 16, 25, 95, 232850),
              .40: (33, 12, 103, 46, 2.2, 4, 9, 2, 20, 100, 115800), .55: (23, 11, 65, 32, 1.5, 2, 2, 0, 24, 96, 61800)}
FLOAT_AIM = dict(
    top="cup 51 box 20 clock 18 squeak 3 about 1 none 7",
    claw="gear1 19 clock 17 hunt 17 bob 13 squeak 7 whirl 3 drain 3 gear0 2 cup 1 box 1 none 16",
    left="drain 31 gear1 21 rail 17 key 9 gear0 6 bob 2 clock 1 whirl 1 none 12",
    right="drain 35 gear0 24 lever 17 key 4 gear1 2 clock 2 box 2 spin 1 squeak 1 rail 1 bob 1 none 11")
FLOAT_HELD = dict(claw=38, top=38, left=36, right=35)


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


def table():
    global TABLE
    if TABLE is None:
        TABLE = etable.in_memory()
    return TABLE


def new_sim(rate=140, t=None):
    t = t or table()
    return esim.ESim(t, esim.build_constants(rate, t))


def spread(fn, jobs):
    with mp.Pool(4) as p:
        return p.map(fn, jobs, 1)


def q(a, f):
    a = sorted(a)
    return a[int(len(a) * f)] if a else 0


def names(S):
    return [(NAMES[e >> 8], e & 255) for e in S.ev]


# ------------------------------------------------------------ the players --
ORDER = [TOP, CLAW, LEFT, RIGHT]                          # the played table's order of flippers


class Auto:
    """../retro/play/engine.js's: it flips when the ball is over a flipper, the depth varied, and presses at random
    moments when the ball is being carried or held. It knows nothing of shots."""

    def __init__(self, S, seed):
        self.S = S
        self.r = seed * 7919 + 1
        self.hold = [0] * 4
        self.rest = [0] * 4
        self.th = [8.0] * 4
        self.wait = 0
        self.F = [(f["px"] / 256, f["py"] / 256, f["len"] / 256, f["dir"], f["key"], math.cos(f["rest"] * math.pi / 512),
                   math.sin(f["rest"] * math.pi / 512)) for f in S.FL]

    def rnd(self):
        self.r = (self.r * 1103515245 + 12345) % 2147483648
        return self.r / 2147483648

    def keys(self):
        S = self.S
        k = 0
        loose = S.state == ST_PLAY
        if not loose:
            self.wait -= 1
            if self.wait < 0:
                self.wait = int(30 + self.rnd() * 300)
                k = 1 + int(self.rnd() * 2)
        x, y = S.x / 256, S.y / 256
        for i in ORDER:
            px, py, ln, dr, key, ca, sa = self.F[i]
            if self.hold[i] > 0:
                self.hold[i] -= 1
                k |= key
                if not self.hold[i]:
                    self.rest[i] = 12
                    self.th[i] = 2 + self.rnd() * 20
                continue
            if self.rest[i] > 0:
                self.rest[i] -= 1
                continue
            if not loose:
                continue
            rx, ry = x - px, y - py
            u = rx * ca + ry * sa
            h = (ry * ca - rx * sa) * dr
            if u > 4 + self.rnd() * 14 and u < ln + 5 and 0 < h < 14 + self.th[i]:
                k |= key
                self.hold[i] = 24
        return k


class Clumsy(Auto):
    """tclumsy.js's: at each arrival of the ball at a flipper it fails to react, with the given chance."""

    def __init__(self, S, seed, miss):
        Auto.__init__(self, S, seed)
        self.miss = miss
        self.r2 = seed * 31 + 7
        self.mute = [0] * 4
        self.near = [0] * 4

    def keys(self):
        S = self.S
        k = Auto.keys(self)
        if S.state == ST_PLAY:
            x, y = S.x / 256, S.y / 256
            for i in ORDER:
                px, py, ln, dr, key, ca, sa = self.F[i]
                d = abs(x - px) < 90 and abs(y - py) < 90 and math.hypot(x - px, y - py) < ln + 40
                if d and not self.near[i]:
                    self.r2 = (self.r2 * 1103515245 + 12345) % 2147483648
                    self.mute[i] = self.r2 / 2147483648 < self.miss
                self.near[i] = d
                if self.mute[i] and d:
                    k &= ~key
        return k


# --------------------------------------------------------- hard counts --
_REACH = {}


def reach_mask(S):
    """Cells a ball's centre can be in: a flood fill from where the launch lets it go, every patch out of the way."""
    key = id(S.MAP0)
    if key in _REACH:
        return _REACH[key]
    n = S.COLS * S.ROWS
    seen = bytearray(n)
    x, y = S.T["launch"][-1]
    stack = [(x >> 9) + 160 * (S.line(y) >> 1)]
    seen[stack[0]] = 1
    while stack:
        i = stack.pop()
        for j in (i - 1, i + 1, i - 160, i + 160):
            if 0 <= j < n and not seen[j] and S.MAP0[j] == 0 and (abs(j - i) == 160 or j // 160 == i // 160):
                seen[j] = 1
                stack.append(j)
    _REACH[key] = seen
    return seen


class Watch:
    """STUCK, TUNNEL and ESCAPE, step by step."""

    def __init__(self, S):
        self.S = S
        self.reach = reach_mask(S)
        self.where = []
        self.n = dict(stuck=0, tunnel=0, escape=0)
        self.anchor = None

    def bad(self, what):
        S = self.S
        self.n[what] += 1
        self.where.append((what, S.t, round(S.x / 256, 1), round(S.y / 307.2, 1)))

    def step(self, keys):
        S = self.S
        S.step(keys)
        st = S.state
        if st != ST_PLAY and st != ST_RAIL:
            self.anchor = None
            return
        if st == ST_PLAY:
            cx = S.x >> 9
            row = (((S.y >> 2) * 54613) >> 16) >> 7
            if not (0 <= cx < 160 and 0 <= row < 320) or not self.reach[row * 160 + cx]:
                self.bad("escape")
            elif S.cell(0, S.x, S.y):
                self.bad("tunnel")
        if self.anchor is None or st == ST_PLAY and keys & 3 or abs(S.x - self.anchor[0]) + abs(S.y - self.anchor[1]) > 1024:
            self.anchor = (S.x, S.y, S.t)
        elif S.t - self.anchor[2] > 5 * S.K["RATE"]:
            self.bad("stuck")
            self.anchor = None
            S.vx += 300 if self.n["stuck"] & 1 else -300  # a ball search, so that the run goes on
            S.vy -= 500


def games(job):
    """Whole games by a player who misses so often, watched. rough: he shakes the table now and then."""
    seeds, miss, rate, cap, rough = job
    C = dict(balls=[], len=[], jobs=[], asked=0, score=[], mids=0, runs=0, left=0, middle=0, ev={}, stuck=0, tunnel=0, escape=0, bad=[],
             steps=0, reverts=0, back=[])
    for seed in seeds:
        S = new_sim(rate)
        A = Clumsy(S, seed, miss)
        W = Watch(S)
        S.step(0)
        ball = jobs = i = back = 0
        r = seed * 7919 + 12345
        for i in range(rate * 60 * cap):
            k = A.keys()
            if rough:
                r = (r * 1103515245 + 12345) & 0x7FFFFFFF
                if (r >> 8) % 2600 == 0:
                    k |= (K_NL, K_NR, K_NU)[(r >> 20) % 3]
                elif (i // 60) % 300 == 299 and i % 10 < 5:
                    k |= K_NL if i % 20 < 10 else K_NR
            x = S.x
            W.step(k)
            ball += 1
            if S.state == ST_BACK:
                back += 1
            for n, a in names(S):
                if n == "FLIP" or n == "WHEEL" or n == "LEVER":
                    n += " %d" % a
                C["ev"][n] = C["ev"].get(n, 0) + 1
                if n == "LOST":
                    C["balls"].append(ball / rate)
                    ball = 0
                    C["left" if x < 60 * 256 else "middle"] += 1
                elif n == "JOB":
                    jobs += 1
                    C["asked"] += a >= esim.ASKED
                elif n == "MIDNIGHT":
                    C["mids"] += 1
                elif n == "RUNS":
                    C["runs"] += 1
                elif n == "FORWARD":
                    C["back"].append(back)
                    back = 0
            if S.state == ST_OVER:
                break
        C["steps"] += S.t
        C["reverts"] += S.reverts
        C["len"].append(i / rate / 60)
        C["jobs"].append(jobs)
        C["score"].append(S.score)
        for n in W.n:
            C[n] += W.n[n]
        C["bad"] += [(seed,) + w for w in W.where]
    return C


def add_up(parts):
    A = parts[0]
    for B in parts[1:]:
        for k, v in B.items():
            if isinstance(v, dict):
                for e, n in v.items():
                    A[k][e] = A[k].get(e, 0) + n
            else:
                A[k] = A[k] + v
    return A


def run_games(jobs):
    """{key: counts}, of [(key, games, miss, rate, cap, rough, first)], all over the four cores together."""
    todo, keys = [], []
    for key, n, miss, rate, cap, rough, first in jobs:
        s = list(range(first, first + n))
        for i in range(min(8, n)):
            todo.append((s[i::8], miss, rate, cap, rough))
            keys.append(key)
    got = {}
    for k, C in zip(keys, spread(games, todo)):
        got.setdefault(k, []).append(C)
    return {k: add_up(v) for k, v in got.items()}


PLAY_LINE = ("a ball %3.0f s (10th %2.0f, 90th %3.0f, mean %3.0f); a game %4.1f min; jobs a game %2d; in 40 games midnights %3d, won %2d; "
             "lost left %2d, middle %3d; score %d")


def play_nums(C):
    k = 40.0 / len(C["len"])
    b = C["balls"]
    return (q(b, .5), q(b, .1), q(b, .9), sum(b) / len(b), q(C["len"], .5), q(C["jobs"], .5), round(k * C["mids"]), round(k * C["runs"]),
            round(k * C["left"]), round(k * C["middle"]), q(C["score"], .5))


def play_check():
    say("(b) THE PLAYER WHO FUMBLES (tclumsy.js's), whole games, 15 minutes at most")
    jobs = [((140, m), 40 if m == .10 else 80, m, 140, 15, 0, 1) for m in FLOAT_PLAY]
    jobs += [((rate, m), 40, m, rate, 15, 0, 1) for rate in RATES[1:] for m in FLOAT_PLAY if m != .10]
    R = run_games(jobs)
    fail = 0
    for m, f in FLOAT_PLAY.items():
        say("    misses %2.0f%%" % (100 * m))
        say("      the played table  " + PLAY_LINE % f)
        for rate in RATES:
            if (rate, m) in R:
                n = play_nums(R[rate, m])
                say("      the model at %d  " % rate + PLAY_LINE % n)
                if rate == 140 and not (0.65 < n[3] / f[3] < 1.5 and abs(n[5] - f[5]) <= max(1, .4 * f[5])):
                    fail += 1
                    say("      TOO FAR FROM THE PLAYED TABLE")
    C = R[140, .10]
    mins = sum(C["len"])
    say("    at 140, missing 10%%, a minute: %s" % ", ".join("%s %.1f" % (k, v / mins) for k, v in sorted(C["ev"].items(), key=lambda kv: -kv[1])))
    say("    of the jobs done, the one she asked for, which pays double: %s" % ", ".join(
        "missing %.0f%% %.0f%%" % (100 * m, 100.0 * R[140, m]["asked"] / sum(R[140, m]["jobs"])) for m in FLOAT_PLAY))
    return fail + hard_lines({("the same games", r): add_up([R[k] for k in R if k[0] == r]) for r in RATES})


def hard_lines(R):
    fail = 0
    for (what, rate), C in R.items():
        fail += C["stuck"] + C["tunnel"] + C["escape"]
        say("    %d a second, %s: STUCK %d  TUNNEL %d  ESCAPE %d in %.1f hours (%d games, %d times back in time; pinched steps %d)" % (
            rate, what, C["stuck"], C["tunnel"], C["escape"], C["steps"] / rate / 3600, len(C["len"]), len(C["back"]), C["reverts"]))
        for w in C["bad"][:6]:
            say("      game %d: %s at step %d, x %.1f line %.1f" % w)
    return fail


def hard_check():
    say("(a) THE HARD COUNTS: a ball still for 5 seconds with no key held; a step that ends inside a wall; a ball where the")
    say("    launch cannot reach. Each must be 0. The player misses a quarter, and shakes the table.")
    R = run_games([(("shaken", rate), n, .25, rate, 15, 1, 1001) for rate, n in ((140, 160), (120, 110), (100, 110))])
    return hard_lines(R)


# --------------------------------------------------------------- shots --
def place(S, x, y, vx, vy):
    """A loose ball at a place, true units, at a speed, units a second."""
    r = S.K["RATE"]
    S.loose(int(round(x * 256)), int(round(y * 256)), int(round(vx * 256 / r)), int(round(vy * 256 / r)))


NOTE = dict(RAIL="rail", GRAB="box", STRIKE="clock", CUP="cup", KEY="key", SPIN="spin", BIRD="bird", WHEEL="gear", BOB="bob", DRAIN="drain",
            HUNT="hunt", LEVER="lever", HOOT="owl", VANE="whirl", ROUND="about", MOUSE="squeak", UNDER="under")


def aim(job):
    """taim.js: a ball rolls down flipper i; it is flipped at every moment of the roll, at three speeds; the first thing of
    note it reaches."""
    i, rate, sp = job
    c = {}
    k = rate / 140.0
    for d in range(int(110 * k)):
        S = new_sim(rate)
        S.step(0)
        S.back = 0
        F = S.FL[i]
        a = F["rest"] * math.pi / 512
        S.phase = int((d / k * .07 + sp) / 2 * 65536) & 0xFFFF
        place(S, F["px"] / 256 + 3 * math.cos(a), F["py"] / 256 - 15.4, math.cos(a) * sp, math.sin(a) * sp)
        got = None
        for t in range(int(500 * k)):
            S.step(F["key"] if d <= t < d + 30 * k else 0)
            if t > d:
                for n, arg in names(S):
                    if n in NOTE and not got:
                        got = NOTE[n] + (str(arg) if n == "WHEEL" else "")
            if got:
                break
        got = got or "none"
        c[got] = c.get(got, 0) + 1
    return i, rate, c


def aim_check():
    say("(c) WHAT EACH FLIPPER HITS FIRST (taim.js), % of flips over the whole of the ball's roll, at three speeds. `drain`: too soon")
    say("    or too late, and lost; `box` at the played table is the lid touched, here the lid taken.")
    got = {}
    for i, rate, c in spread(aim, [(i, r, sp) for r in RATES for i in range(4) for sp in (20, 60, 110)]):
        d = got.setdefault((i, rate), {})
        for k, n in c.items():
            d[k] = d.get(k, 0) + n
    fail = 0
    for i in (TOP, CLAW, LEFT, RIGHT):
        w = FLOAT_AIM[FN[i]].split()
        f = dict(zip(w[::2], map(int, w[1::2])))
        say("    %-6s the played table  %s" % (FN[i], ", ".join("%s %d" % kv for kv in sorted(f.items(), key=lambda kv: -kv[1]))))
        for rate in RATES:
            d = got[i, rate]
            n = sum(d.values())
            p = {k: 100.0 * v / n for k, v in d.items()}
            say("           the model at %d  %s" % (rate, ", ".join("%s %.0f" % kv for kv in sorted(p.items(), key=lambda kv: -kv[1]) if kv[1] >= .5)))
            far = [k for k, v in f.items() if k not in ("none", "drain", "clock") and v >= 5 and not v / 2.5 <= p.get(k, 0) <= v * 2.5]
            if far and rate == 140:
                fail += 1
                say("           TOO FAR: %s" % " ".join(far))
    return fail


def cradles(job):
    """tcradle.js: a flipper is held up while balls come at it from its usual side."""
    i, rate = job
    x0, x1, y0 = {CLAW: (264, 280, 336), TOP: (26, 52, 176), LEFT: (114, 140, 540), RIGHT: (180, 206, 540)}[i]
    held = 0
    for k in range(40):
        S = new_sim(rate)
        S.step(0)
        S.back = 0
        F = S.FL[i]
        S.phase = int(k * .3 / 2 * 65536) & 0xFFFF
        place(S, x0 + (x1 - x0) * (k % 8) / 7.0, y0 * 1.2, (k % 5 - 2) * 25, 30 + 20 * (k % 4))
        for _ in range(int(3 * rate)):
            S.step(F["key"])
        d = math.hypot(S.x - F["px"], S.y - F["py"]) / 256
        held += S.state == ST_PLAY and d < F["len"] / 256 + 14 and math.hypot(S.vx, S.vy) * rate / 256 < 25
    # and one laid on it by hand: is it still?
    S = new_sim(rate)
    S.step(0)
    F = S.FL[i]
    for _ in range(40):
        S.step(F["key"])
    a = (F["rest"] + F["dir"] * F["swing"]) * math.pi / 512
    place(S, F["px"] / 256 + 14 * math.cos(a) + 16 * math.sin(a) * F["dir"] * 1, F["py"] / 256 + 14 * math.sin(a) - 16 * math.cos(a) * F["dir"] * F["dir"] * (1 if math.cos(a) > 0 else -1), 0, 0)
    for t in range(4 * rate):
        S.step(F["key"])
        if t == 3 * rate:
            at = S.x, S.y
    lies = S.state == ST_PLAY and abs(S.x - at[0]) + abs(S.y - at[1]) < 128
    return i, rate, held, lies


def cradle_check():
    say("(d) CATCHES (tcradle.js): a flipper held up, 40 balls come at it from its usual side; three seconds later it lies there")
    R = {(i, r): (h, w) for i, r, h, w in spread(cradles, [(i, r) for i in range(4) for r in RATES])}
    fail = 0
    for i in (CLAW, TOP, LEFT, RIGHT):
        say("    %-6s the played table %d of 40; the model %s%s" % (FN[i], FLOAT_HELD[FN[i]], ", ".join(
            "%d at %d" % (R[i, r][0], r) for r in RATES), "" if all(R[i, r][1] for r in RATES) else "   A BALL LAID ON IT DOES NOT LIE STILL"))
        fail += sum(not R[i, r][1] or R[i, r][0] < FLOAT_HELD[FN[i]] - 5 for r in RATES)
    return fail


def throws(job):
    """The box's throw at a speed: does it meet the claw first, and can the claw hold it?"""
    rate, v, held = job
    S = new_sim(rate)
    S.step(0)
    x, y = S.T["drawer"]
    place(S, x / 256, y / 256, v, 0)
    F = S.FL[CLAW]
    a = F["rest"] * math.pi / 512
    met = 0
    for t in range(4 * rate):
        S.step(K_RIGHT if held else 0)
        if S.fside[CLAW]:
            u = ((S.x - F["px"]) * math.cos(a) + (S.y - F["py"]) * math.sin(a)) / 256
            if -6 < u < F["len"] / 256 + 4:
                met = met or t
                if not held:
                    return 1
        if S.state != ST_PLAY:
            return 0
    d = math.hypot(S.x - F["px"], S.y - F["py"]) / 256
    return int(met and d < F["len"] / 256 + 14 and abs(S.vx) + abs(S.vy) < 60)


def throw_check():
    say("(e) THE BOX'S THROW on to her claw: at its own speed (230 units a second) and six round it, 216 to 236")
    V = (216, 220, 224, 228, 232, 236)
    fail = 0
    for rate in RATES:
        own = throws((rate, 230, 0)), throws((rate, 230, 1))
        land = [throws((rate, v, 0)) for v in V]
        hold = [throws((rate, v, 1)) for v in V]
        say("    %d a second: its own %s and %s; of the six, %d land on it and %d can be held there" % (
            rate, "lands" if own[0] else "MISSES", "can be held" if own[1] else "CANNOT BE HELD", sum(land), sum(hold)))
        fail += 12 - sum(land) - sum(hold) + (not own[0]) + (not own[1])
    return fail


# --------------------------------------------------------------- story --
def idle(S, secs):
    """tstory's tick: time goes by and the ball does nothing, at a place where there is nothing."""
    seen = []
    for _ in range(int(round(secs * S.K["RATE"]))):
        if S.state == ST_PLAY:
            S.x, S.y, S.vx, S.vy = 270 * 256, 320 * 307, 0, 0
        S.step(0)
        seen += names(S)
    return seen


def happen(S, code, arg=0):
    """An event as if the step had raised it, through the rules; then half a second."""
    if code == "MOUSE":
        S.drops &= ~(1 << arg)
    S.ev = [E[code] << 8 | arg]
    esim.erules(S)
    seen = names(S)
    while S.state in (ST_FREEZE, ST_BOX):
        S.step(0)
        seen += names(S)
    return seen + idle(S, .5)


T_KEY, T_LEVER, T_BOX, T_CLOCK, T_BOARD = 0, 6, 9, 10, 11


def story(rate):
    """tstory.js's every case, in its order, on the model; then the rules DESIGN added."""
    def mk():
        S = new_sim(rate)
        S.step(0)
        place(S, 160, 360, 0, 0)
        return S

    def did(S, i, n):
        for _ in range(n):
            esim.job(S, i)

    def thaw(S):
        while S.state == ST_FREEZE:
            S.step(0)

    def trap(S, i):
        """Is trapdoor i open? A ball is ridden over it."""
        S = clone(S)
        seg = [n for n, g in enumerate(S.SEGS) if g["fwd"] == etable.SEG_TRAP + i][0]
        S.board(seg, 700)
        for _ in range(rate):
            S.step(0)
            if ("TRAP", i) in names(S):
                return 1
            if S.state != ST_RAIL:
                break
        return 0

    n = 0
    S = mk()
    assert (S.hour, S.ask, esim.JOB_AT[S.ask]) == (7, 0, 2)
    happen(S, "HEAD")
    assert S.ask == 1
    idle(S, .3)
    happen(S, "HEAD")
    assert S.ask == 2 and esim.JOB_AT[S.ask] == 1                       # she thinks again
    n += 1
    for i in range(3):
        happen(S, "MOUSE", i)
    assert S.did[esim.MICE] == 3 and S.hour == 8 and S.latch_t > 0 and S.gate == 0
    n += 1
    happen(S, "TARGET", T_LEVER + 2)
    assert S.dest == 2 and S.points == 1 and not trap(S, 1)
    happen(S, "TARGET", T_LEVER + 2)
    assert S.did[esim.SIGNALS] == 1                                     # one lever twice is one signal
    happen(S, "TARGET", T_LEVER + 1)
    assert trap(S, 1)
    S.step(K_LEFT)
    S.step(0)
    assert S.points == 1                                                # a flip does not throw a held point
    happen(S, "TARGET", T_LEVER)
    assert S.points == 0 and trap(S, 0) and S.hour == 9
    n += 1
    for i in range(4):
        happen(S, "TARGET", T_KEY + i)
    assert S.hour == 10
    did(S, esim.CLOCK, 2)
    assert S.hour == 11 and S.ask == 2
    did(S, esim.MUSIC, 1)
    assert S.hour == 12 and S.mid and S.state == ST_FREEZE and S.clip == esim.CL_MIDNIGHT
    n += 1
    thaw(S)
    s0 = S.score
    seen = []
    for i in range(12):
        seen += happen(S, "TARGET", T_KEY + i % 3 if i % 2 else T_LEVER + i % 3)
    assert S.night == 2 and S.hour == 7 and S.back == 3 and S.score - s0 >= 160000
    assert [a for e, a in seen if e == "STROKE"] == list(range(1, 13)) and ("RUNS", 0) in seen
    n += 1
    S = mk()                                                            # midnight waits for the launch
    S.serve()
    for i, k in enumerate((4, 3, 1, 3, 2)):
        did(S, i, k)
    thaw(S)
    m0 = S.mid_t
    for _ in range(10 * rate):
        S.step(0)
    assert S.mid and S.state == ST_WAIT and S.mid_t == m0
    n += 1
    S = mk()                                                            # and is missed
    for i, k in enumerate((4, 3, 1, 3, 2)):
        did(S, i, k)
    assert S.mid
    thaw(S)
    seen = idle(S, 47)
    assert not S.mid and S.hour == 7 and S.night == 1 and ("MISSED", 0) in seen
    n += 1
    # the catch: a save springs the ball back into play, a turn back brings it up the lane in reverse, unarmed it lets go
    S = mk()
    S.save_t, S.back = 100, 1
    place(S, 22, 560 * 1.2, 0, 100)
    seen, top = [], 999
    for _ in range(4 * rate):
        S.step(0)
        seen += [e for e, a in names(S) if e in ("CAUGHT", "SPRING", "TURNBACK", "LOST")]
        if "SPRING" in seen:
            top = min(top, S.y / 307.2)
    assert seen[:2] == ["CAUGHT", "SPRING"] and top < 490 and S.back == 1, (seen, top)
    n += 1
    S = mk()
    S.saved, S.back = 1, 1
    place(S, 60, 440 * 1.2, -60, 0)
    for _ in range(60 * rate // 140):
        S.step(0)
    S.x, S.y, S.vx = 22 * 256, 500 * 307, 0
    seen, up = [], 0
    for _ in range(6 * rate):
        y = S.y
        S.step(0)
        up += S.state == ST_BACK and S.y < y
        seen += [e for e, a in names(S)]
        if "FORWARD" in seen:
            break
    assert "TURNBACK" in seen and "FORWARD" in seen and up > 20 and S.back == 0
    n += 1
    S = mk()
    S.saved, S.back = 1, 0
    place(S, 22, 560 * 1.2, 0, 100)
    seen = []
    for _ in range(2 * rate):
        S.step(0)
        seen += [e for e, a in names(S)]
    assert "CAUGHT" not in seen and "LOST" in seen
    n += 1
    S = mk()                                                            # an hour done hands one back; the cuckoo sets the save again
    S.saved, S.back = 1, 0
    did(S, esim.WIND, 4)
    assert S.back == 1 and S.bird_t
    happen(S, "BIRD")
    assert S.saved == 0 and not S.bird_t and 0 < S.save_t <= 150
    n += 1
    for k in range(2, 9):                                               # the nights: never easier
        v, w = esim.level(k), esim.level(k - 1)
        assert v["keys"] >= w["keys"] and v["clock"] >= w["clock"] and v["save"] <= w["save"] and v["swing"] <= w["swing"] and v["latch"] <= w["latch"]
        assert v["keys"] <= 6 and v["save"] >= 4 and v["swing"] >= 1.3
        assert k < esim.NIGHTS or {a: b for a, b in v.items()} == {a: b for a, b in esim.level(esim.NIGHTS).items()}
    assert mk().K["NIGHTS"][0][:5] == [4, 3, 1, 3, 2]
    n += 1
    # what DESIGN added. A freeze keeps what it stopped: the fifth job done by the box, by the run, on the rail
    S = mk()
    for i, k in enumerate((4, 3, 0, 3, 2)):
        did(S, i, k)
    S.ev = [E["TARGET"] << 8 | T_BOX]
    esim.erules(S)
    assert S.state == ST_FREEZE and S.fz_st == ST_BOX
    seen, was = [], S.phase
    for _ in range(6 * rate):
        S.step(0)
        if S.state == ST_FREEZE:
            assert S.phase == was
        seen += [e for e, a in names(S)]
    assert "SONG" in seen
    S = mk()
    S.save_t = 0
    for i in range(5):                                                  # shaken: a warning, a tilt, and it takes nothing more
        S.step(K_NL if i % 2 == 0 else 0)
        S.nudge_cool = 0
    assert S.tilted
    s0 = S.score
    S.ev = [E["TARGET"] << 8 | T_KEY]
    esim.erules(S)
    assert S.score == s0
    place(S, 160, 620 * 1.2, 0, 100)
    seen = []
    for _ in range(rate):
        S.step(0)
        seen += names(S)
        if S.state == ST_DRAINED:
            assert S.clip == esim.CL_TILT
    assert ("LOST", 1) in seen and S.back == 1 and not S.tilted         # no turn back for a tilted ball
    S = mk()                                                            # the last mouse, caught in a tilt: they are back with the next ball
    S.drops, S.mice_t, S.tilted = 0, 0, 1
    place(S, 160, 620 * 1.2, 0, 100)
    for _ in range(2 * rate):
        S.step(0)
    assert S.drops == 0 and S.mice_t == 1 and not S.tilted
    place(S, 160, 360, 0, 0)
    assert ("MICE", 0) in idle(S, .3) and S.drops == 7
    S = mk()                                                            # nothing pays while a song plays but double
    S.song, S.song_t = 1, 50
    s0 = S.score
    happen(S, "SPIN")
    assert S.score - s0 == 400
    assert ("SONGEND", 0) in idle(S, 5) and S.song == 0
    S = mk()                                                            # a ball lodged between the cup and the board is pushed out of there
    place(S, 141.5, 171 * 1.2, 0, 0)
    seen = []
    for _ in range(3 * rate):
        S.step(0)
        seen.append(S.still)
    assert max(seen) == S.K["STILL_T"] - 1 and abs(S.x - 142 * 256) + abs(S.y - 172 * 307) > 5000
    n += 4
    # the owner's (ROUND7.md): the job she asks for pays 20,000, another 10,000, and she asks for the next only after
    S = mk()
    did(S, esim.SIGNALS, 2)
    s0, S.ev = S.score, []
    did(S, esim.SIGNALS, 1)
    assert S.ask == esim.WIND and S.score - s0 == 10000 and ("JOB", esim.SIGNALS) in names(S)
    did(S, esim.WIND, 3)
    s0, S.ev = S.score, []
    did(S, esim.WIND, 1)
    assert S.score - s0 == 20000 and ("JOB", esim.WIND | esim.ASKED) in names(S) and S.ask == esim.MUSIC
    # and at midnight the mice are out, and come straight back when all three are caught
    S = mk()
    for i in range(3):
        happen(S, "MOUSE", i)
    assert S.drops == 0 and S.mice_t > 100
    for i, k in enumerate((4, 3, 1, 0, 2)):
        did(S, i, k)
    assert S.mid and S.drops == 0
    thaw(S)
    assert ("MICE", 0) in idle(S, .3) and S.drops == 7
    for i in range(3):
        happen(S, "MOUSE", i)
    assert S.mid and S.strokes == 3 and S.drops == 7
    # and a ball that wakes the music is held 1.2 s longer, the first of two as well; one too many is not, nor the night's fifth job
    def lid(did, night=1):
        S = mk()
        S.night = night
        esim.nightfall(S)
        S.did, S.done = list(did), sum(d >= k for d, k in zip(did, S.K["NIGHTS"][S.row]))
        S.ev = [E["TARGET"] << 8 | T_BOX]
        esim.erules(S)
        return (S.fz_t if S.state == ST_FREEZE else S.timer) - S.K["HOLD_BOX"]
    k = int(1.2 * rate + .5)
    assert [lid([0] * 5), lid([0, 0, 1, 0, 0]), lid([0] * 5, 3), lid([0, 0, 1, 0, 0], 3), lid([4, 3, 0, 3, 2])] == [k, 0, k, k, 0]
    # and she never asks for what cannot be gone on with now: the box shut for its song, the mice away (ROUND7.md, 6.1)
    def third(ask):
        S = mk()
        S.night = 3
        esim.nightfall(S)
        S.ask = ask
        return S
    S = third(esim.MUSIC)
    S.ev = [E["TARGET"] << 8 | T_BOX]
    esim.erules(S)
    assert S.did[esim.MUSIC] == 1 and S.done == 0 and S.ask == esim.MICE    # begun: on to the next, at once
    while S.state == ST_BOX:
        S.step(0)
    assert S.song and S.ask == esim.MICE
    S.hoot_t = 0
    for want in (esim.CLOCK, esim.WIND, esim.SIGNALS, esim.MICE):       # her knocks pass over the music while its song plays
        happen(S, "HEAD")
        idle(S, .7)
        assert S.ask == want, (S.ask, want)
    S.song_t = 1
    idle(S, .3)
    assert S.song == 0 and S.ask == esim.MICE                           # it is over, and she does not turn back by herself
    S.ask = esim.SIGNALS
    happen(S, "HEAD")
    assert S.ask == esim.MUSIC
    S = third(esim.MICE)
    for i in range(3):
        happen(S, "MOUSE", i)
        assert S.ask == (esim.MICE if i < 2 else esim.CLOCK)
    assert S.did[esim.MICE] == 3 and S.done == 0
    S.did, S.done = [6, 3, 2, 3, 3], 3                                  # only the clock and the mice are open: a knock leaves her on the clock
    happen(S, "HEAD")
    assert S.ask == esim.CLOCK
    did(S, esim.CLOCK, 1)
    assert S.ask == esim.MICE and S.drops == 0                          # nothing else is left: she asks for them all the same
    S = third(esim.CLOCK)
    for i in range(3):
        happen(S, "MOUSE", i)
    assert S.ask == esim.CLOCK                                          # it was not what she asked for: she stays
    n += 5
    return n


def clone(S):
    import copy
    N = copy.copy(S)
    for k, v in S.__dict__.items():
        if isinstance(v, list) and k not in ("NORMX", "NORMY", "DROPS", "FL", "SEGS"):
            setattr(N, k, list(v))
    return N


def story_check():
    r = [story(rate) for rate in RATES]
    say("(f) THE STORY: tstory.js's %d cases and 9 more hold at 140, 120 and 100 a second" % (r[0] - 9))
    return 0


# --------------------------------------------------------------- holds --
def holds_check():
    say("(g) THE HOLDS: how long each clip is shown, steps, against its own length (whole frames of the display, twelve a second)")
    fail = 0
    for rate in RATES:
        need = {c: -(-f * rate // 12) for c, f in enumerate(esim.CLIP_FRAMES)}
        got = {}

        def watch(S, secs, keys=0, also=None):
            run = 0
            c = S.clip
            for _ in range(int(secs * rate)):
                S.step(keys)
                if also:
                    also(S)
                if S.clip == c:
                    run += 1
                if S.clip != c:
                    if c:
                        got.setdefault(c, []).append(run + 1)
                    run = 0
                    c = S.clip

        for ball in (1, 2):                              # the launches
            S = new_sim(rate)
            S.step(0)
            S.ball = ball
            S.step(K_LEFT)
            watch(S, 2)
        S = new_sim(rate)
        S.step(0)
        place(S, 25, 260 * 1.2, 0, -300)                 # up the alley into the run
        watch(S, 3)
        for i in range(3):                               # the box, and the music wakes; the fifth job; the box again
            S = new_sim(rate)
            S.step(0)
            place(S, 80, 225 * 1.2, 0, 50)
            if i == 2:
                S.did, S.done = [0, 0, 1, 0, 0], 1
            if i == 1:
                S.did, S.done, S.song, S.song_t = [4, 3, 1, 2, 2], 4, 1, 300
                place(S, 200, 215 * 1.2, -300, 0)
                S.drops = 7
            watch(S, 9)
        S = new_sim(rate)
        S.step(0)
        place(S, 270, 300 * 1.2, 0, 0)
        S.mid, S.mid_t, S.strokes = 1, 450, 11
        S.ev = [E["RAIL"] << 8]
        esim.erules(S)
        watch(S, 4)
        S = new_sim(rate)
        S.step(0)
        place(S, 270, 300 * 1.2, 0, 0)
        S.mid, S.mid_t = 1, 1
        watch(S, 3)
        S = new_sim(rate)
        S.step(0)
        place(S, 160, 600 * 1.2, 0, 0)
        S.tilted = 1
        watch(S, 4)
        line = []
        for c in range(1, 10):
            if c == esim.CL_BACK:
                continue
            v = got.get(c)
            want = need[c]
            if c == esim.CL_LID:
                want = S.K["HOLD_BOX"] + S.K["HOLD_WAKE"]
                again = v[1] if v and len(v) == 2 else 0
                line.append("lid, the music awake already %d of %d" % (again, S.K["HOLD_BOX"]))
                fail += abs(again - S.K["HOLD_BOX"]) > 1
                v = v[:1] if v else v
            ok = v and all(abs(x - want) <= 1 for x in v)
            fail += not ok
            line.append("%s %s of %d%s" % (esim.CLIP_NAMES[c], v[0] if v else "none", want, "" if ok else " WRONG"))
        say("    %d a second: %s" % (rate, ", ".join(line)))
    return fail


# ------------------------------------------------------------ back in time --
def backs(job):
    """Games again, and every time time turns back: how far from the way it came is the ball, does it land in a wall, and
    how fast is it let go against how fast it was."""
    seed, rate = job
    S = new_sim(rate)
    A = Clumsy(S, seed, .3)
    S.step(0)
    trail, off, speed, steps, wall = [], [], [], [], 0
    n = 0
    for _ in range(rate * 240):
        st = S.state
        S.step(A.keys())
        if S.state == ST_WAIT:
            trail = []
        elif S.state == ST_BACK:
            if n == 0:
                far = 0
            n += 1
            if n % 4 == 0 and trail:
                near = min(abs(S.x - p[0]) + abs(S.y - p[1]) for p in trail[-(n + 8):][:16 + 600] or trail)
                far = max(far, near / 256)
        elif S.state in (ST_PLAY, ST_RAIL):
            if n:
                off.append(far)
                steps.append(n)
                if S.state == ST_PLAY:
                    wall += S.cell(0, S.x, S.y) != 0
                    p = min(trail, key=lambda p: abs(S.x - p[0]) + abs(S.y - p[1]))
                    speed.append((math.hypot(S.vx, S.vy) * rate / 256, math.hypot(p[2], p[3]) * rate / 256))
                trail = trail[:-n] if n < len(trail) else []
                n = 0
            trail.append((S.x, S.y, S.vx, S.vy))
        if S.state == ST_OVER:
            break
        assert st != ST_BACK or S.state in (ST_BACK, ST_PLAY, ST_RAIL)
    return off, speed, steps, wall


def back_check():
    say("(h) TIME TURNED BACK: a place kept every 4th step, %d of them (4 bytes each: %d bytes), and the ball moved between them" % (
        esim.RING, 4 * esim.RING))
    fail = 0
    for rate in RATES:
        R = spread(backs, [(s, rate) for s in range(701, 733)])
        off = [x for r in R for x in r[0]]
        sp = [x for r in R for x in r[1]]
        st = [x for r in R for x in r[2]]
        wall = sum(r[3] for r in R)
        k = esim.build_constants(rate)["REWIND"]
        ratio = [a / b for a, b in sp if b > 60]
        say("    %d a second: %d times; the longest %d steps, %.2f s (%d places); never more than %.1f units from the way it came;" % (
            rate, len(st), max(st), max(st) / rate, k, max(off)))
        say("        let go with %.2f of the speed it had (median; 10th %.2f, 90th %.2f); inside something %d times" % (
            q(ratio, .5), q(ratio, .1), q(ratio, .9), wall))
        fail += max(st) > 4 * k or max(off) > 30
    return fail


# ------------------------------------------------- integers, and cost --
def integers(job):
    """Games with every product asserted inside 32 bits signed and every state word inside 16; and what part of a loose
    ball's steps each mechanism is entered on."""
    seed, rate = job
    count = [0, 0]

    def m32(v):
        count[0] += 1
        assert -2147483648 <= v <= 2147483647, v
        return v

    ffsim.m32 = esim.m32 = m32                            # (this process is this part's own)
    S = new_sim(rate)
    A = Clumsy(S, seed, .1 if seed & 1 else .3)
    look = S.cell

    def cell(level, x, y):
        count[1] += 1
        return look(level, x, y)

    S.cell = cell
    R = S.R
    n = dict(all=0, steps=0, rail=0, held=0, band=0, wheel=0, sweep=0, bird=0, bank=0, gate=0, event=0, stroke=0, tenth=0, edge=0, keep=0, join=0, two=0)
    dear = {}
    b, g = S.BANK, S.GATE
    skip = {"x", "y", "score"}
    big = {"phase"}
    for _ in range(rate * 60 * 6):
        st, seg, reg = S.state, S.seg, S.reg
        k = A.keys()
        count[0] = count[1] = 0
        S.step(k)
        for name, v in zip(esim.FIELDS, S.snapshot()):
            if name not in skip:
                assert -32768 <= v <= (65535 if name in big else 32767), (seed, S.t, name, v)
        assert 0 <= S.x < 320 * 256 and 0 <= S.y < 768 * 256 and S.score <= 9999999
        if S.state == ST_BACK:
            assert -32768 <= S.dx <= 32767 and -32768 <= S.dy <= 32767
        i = S.rh - 1
        assert 0 <= S.ringa[i] <= 65535 and 0 <= S.ringb[i] <= 65535
        if S.state == ST_OVER:
            break
        n["all"] += 1
        if st == ST_RAIL:
            n["rail"] += 1
            n["join"] += S.seg != seg
        elif st != ST_PLAY:
            n["held"] += 1
        else:
            n["steps"] += 1
            n["band"] += S.band > 0
            n["two"] += S.band == 3
            n["wheel"] += S.reg in (R["WHEEL0"], R["WHEEL1"])
            n["sweep"] += S.reg == R["SWEEP"]
            n["bird"] += S.reg == R["BIRD"]
            n["edge"] += S.reg != reg
            cx, row = S.x >> 9, S.line(S.y) >> 1
            n["bank"] += b[0] <= cx < b[2] and b[1] <= row < b[3]
            n["gate"] += S.gate == 0
            n["event"] += bool(S.ev)
            n["stroke"] += S.fup
            n["tenth"] += S.tenth == S.K["TENTH"]
            n["keep"] += S.t & 3 == 0
        ids = {NAMES[e >> 8] for e in S.ev}
        kind = ("the rail" if st == ST_RAIL else "held" if st != ST_PLAY else "a flipper strikes" if "FLIP" in ids else
                "the bob" if "BOB" in ids else "a wheel" if "WHEEL" in ids else "a flipper near" if S.band else
                "a wall or a thing hit" if count[1] > 2 else "nothing near")
        d = dear.setdefault(kind, [0, 0, 0, 0, 0])
        d[0] += 1
        d[1] += count[0]
        d[2] = max(d[2], count[0])
        d[3] += count[1]
        d[4] = max(d[4], count[1])
    return n, dear


def integers_check():
    T, D = {}, {}
    for d, dear in spread(integers, [(s, rate) for rate in RATES for s in range(301, 317)]):
        for k, v in d.items():
            T[k] = T.get(k, 0) + v
        for k, v in dear.items():
            w = D.setdefault(k, [0, 0, 0, 0, 0])
            D[k] = [w[0] + v[0], w[1] + v[1], max(w[2], v[2]), w[3] + v[3], max(w[4], v[4])]

    def flat(v):
        return [x for e in v for x in flat(e)] if isinstance(v, list) else [v]
    for rate in RATES:
        for k, v in esim.build_constants(rate, table()).items():
            assert all(isinstance(x, int) and -32768 <= x <= 65535 for x in flat(v)), (rate, k, v)
    p = lambda k: 100.0 * T[k] / T["steps"]  # noqa: E731
    say("(i) INTEGERS: %d steps with every product inside 32 bits and every state word and constant inside 16" % T["all"])
    say("(j) WHAT A STEP ENTERS. Of all steps: a loose ball %.0f%%, on the rail %.0f%%, held %.0f%%. Of a loose ball's steps: a flipper's band" % (
        100.0 * T["steps"] / T["all"], 100.0 * T["rail"] / T["all"], 100.0 * T["held"] / T["all"]))
    say("    %.0f%% (the pair at the foot %.0f%%), with a flipper off its rest %.0f%%; the pendulum's sweep %.1f%%, a wheel's region %.1f%%, the cuckoo's %.1f%%;" % (
        p("band"), p("two"), p("stroke"), p("sweep"), p("wheel"), p("bird")))
    say("    a new region %.1f%%; the mice's box %.1f%%; an event %.1f%%; the end of a tenth %.1f%%; a place kept %.0f%%; the latch shut %.0f%%" % (
        p("edge"), p("bank"), p("event"), p("tenth"), p("keep"), p("gate")))
    say("    Of the rail's steps, over a join %.1f%%" % (100.0 * T["join"] / T["rail"]))
    say("(k) THE ARITHMETIC, a step, mean and worst: results scaled down and rounded (each is one product, or the sum of two), and")
    say("    cells of the map looked at")
    for k, d in sorted(D.items(), key=lambda kv: -kv[1][1] / kv[1][0]):
        say("    %-22s %5.1f%% of steps; %4.1f, %2d rounded; %3.1f, %2d cells" % (
            k, 100.0 * d[0] / T["all"], d[1] / d[0], d[2], d[3] / d[0], d[4]))
    S = new_sim()
    longs = {"x", "y", "score", "t", "px", "py"}
    words = {k: v for k, v in S.__dict__.items() if k not in longs and (isinstance(v, int) and k not in ("COLS", "ROWS", "BAND_L", "level", "reverts") or
             k in ("fp", "fw", "fd", "fcap", "fside", "did"))}
    n = sum(2 * (len(v) if isinstance(v, list) else 1) for v in words.values()) + 4 * len(longs)
    say("(l) THE STATE: %d bytes (words, and %d dwords), and the ring's %d" % (n, len(longs), 4 * esim.RING))
    return 0


# --------------------------------------------------------------- space --
def space_check():
    """The rules of space, and every way the ball must go is wide enough: a ball a unit fatter all round (18 across, not 16)
    can still get from the launch to every place there is; and every place a ball is let go is free."""
    import numpy as np
    import elayout
    B = elayout.build()
    faults = elayout.space_check(B)
    F = etable.fields(B)
    free = F["d0"] >= 9.0
    seen = np.zeros_like(free)
    seen[34, 232] = True
    while True:
        n = seen.copy()
        n[1:] |= seen[:-1]
        n[:-1] |= seen[1:]
        n[:, 1:] |= seen[:, :-1]
        n[:, :-1] |= seen[:, 1:]
        n &= free
        if (n == seen).all():
            break
        seen = n
    places = {"round the clock": (294, 100), "the cups": (60, 130), "the top flipper": (45, 195), "the run": (30, 238), "the keys on the left": (30, 380),
              "the levers": (84, 372), "the claw": (270, 360), "the mouse board": (180, 200), "her head": (290, 232), "the ramp": (191, 372),
              "the siding": (202, 314), "the keys on the right": (290, 415), "the left drop": (22, 540), "the inlane": (60, 540), "the drain": (160, 632)}
    for name, (x, y) in places.items():
        if not seen[y, x]:
            faults.append("a ball 18 wide cannot reach %s" % name)
    S = new_sim()
    lets = dict(launch=S.T["launch"][-1], drawer=S.T["drawer"], under=S.T["under"][-1], catch=S.T["catch"], up=S.T["up_out"])
    for i, g in enumerate(S.SEGS):
        if g["fwd"] == etable.SEG_HOME or g["fwd"] >= etable.SEG_TRAP:
            lets["the end of rail segment %d" % i] = (g["x"] + ffsim.r14(g["ux"] * g["len"]), g["y"] + ffsim.r14(g["uy"] * g["len"]))
        if g["bck"] == etable.SEG_FOOT:
            lets["the foot of rail segment %d" % i] = (g["x"], g["y"])
    for name, (x, y) in lets.items():
        if S.cell(0, x, y):
            faults.append("a ball let go at %s is in a wall" % name)
    say("(s) SPACE: " + ("; ".join(faults) or "the displays, the views of the flippers, every way 18 or more, every place a ball is let go: kept"))
    return len(faults)


PARTS = [("space", space_check), ("hard", hard_check), ("play", play_check), ("aim", aim_check), ("cradle", cradle_check), ("throw", throw_check),
         ("story", story_check), ("holds", holds_check), ("back", back_check), ("integers", integers_check)]


def main(what):
    import time
    fail = 0
    say("ESCAPEMENT: checks on the reference model (esim.py)")
    for name, fn in PARTS:
        if not what or name in what:
            say("")
            t = time.time()
            n = fn()
            fail += n
            print("      [%s: %.0f s%s]" % (name, time.time() - t, ", FAILED" if n else ""), flush=True)
    say("\n%s" % ("ALL HARD CHECKS PASS" if not fail else "FAILED: %d" % fail))
    if not what:
        with open(os.path.join(HERE, "echecks.txt"), "w") as f:
            f.write("\n".join(OUT) + "\n")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
