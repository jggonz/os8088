#!/usr/bin/env python3
"""640K, proof by simulation: ksim.py is run, by script, and counted. (../sim/checks.py is the pattern.)

    python3 docs/plans/floppy-flipper/k640/kchecks.py            # everything: 4 cores, five minutes or so
    python3 docs/plans/floppy-flipper/k640/kchecks.py shots      # one part: space, play, hard, shots, drop, up, integers, holds, pictures

Writes kchecks.txt and kcheck-*.png, and exits 1 if a hard check fails.
"""
import copy
import math
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ksim  # noqa: E402
import ktable  # noqa: E402
import ffsim  # noqa: E402
from ksim import (K_LEFT, K_PLUNGE, K_RIGHT, ST_BUS, ST_DRAINED, ST_OVER, ST_PLAY, ST_WAIT)  # noqa: E402

E = ksim.EV
NAMES = ksim.EV_NAMES
LEFT, RIGHT, UPPER, MIDDLE = 0, 1, 2, 3
FN = ["left", "right", "upper", "middle"]
OUT = []
TABLE = None


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


def table():
    global TABLE
    if TABLE is None:
        TABLE = ktable.in_memory()
    return TABLE


def new_sim(rate=140, t=None):
    t = t or table()
    return ksim.KSim(t, ksim.build_constants(rate, t))


# ------------------------------------------------------------ a player --
class Auto:
    """It flips when the ball is over a flipper, the depth varied so that shots spread, and knows nothing
    of shots. On the bus it goes for a slot it can afford `aim` times in a hundred - the lit one, which is the
    cheapest - and else picks any; it presses Turbo when it can. aim 60 is the MIDDLING player of DESIGN's
    tuning; aim 20 is a coin."""

    def __init__(self, S, seed=1, aim=60):
        self.S = S
        self.r = seed * 2654435761 & 0xFFFFFFFF
        self.hold = [0] * 4
        self.rest = [0] * 4
        self.thr = [self.rnd(6, 20) * 256 for _ in range(4)]
        self.aim = aim
        self.want = -1
        self.wait = 0
        self.last = {}

    def rnd(self, a, b):
        self.r = (self.r * 1103515245 + 12345) & 0x7FFFFFFF
        return a + (self.r >> 8) % (b - a + 1)

    def keys(self):
        S = self.S
        k = 0
        if S.state != ST_PLAY:
            if S.state == ST_BUS:
                if self.want < 0:
                    self.want = S.lit if self.rnd(0, 99) < self.aim and S.lit < 5 else self.rnd(0, 4)
                    self.wait = self.rnd(10, 40)
                if self.wait:
                    self.wait -= 1
                elif S.bus_lock == 0 and abs(S.x - S.T["slots"][self.want]) < 10 * 256:
                    self.wait = 6
                    k = K_LEFT
            elif S.state == ST_WAIT:
                if self.wait == 0:
                    self.wait = self.rnd(60, 160)
                self.wait -= 1
                if self.wait == 1:
                    k = K_LEFT
            return k
        self.want = -1
        self.wait = 0
        if S.cards[ksim.TURBO] and not S.turbo and not S.hot and S.heat == 0 and S.t % 200 == 0:
            k |= K_PLUNGE
        for i in range(4):
            if self.hold[i]:
                self.hold[i] -= 1
                k |= S.FL[i]["key"]
                if self.hold[i] == 0:
                    self.rest[i] = 12
                    self.thr[i] = self.rnd(4, 22) * 256
                continue
            if self.rest[i]:
                self.rest[i] -= 1
                continue
            if S.band == 0:
                continue
            F = S.FL[i]
            rx, ry = S.x - F["px"], S.y - F["py"]
            if abs(rx) > 70 * 256 or abs(ry) > 70 * 256:
                continue
            a = F["rest"] & 1023
            c, s = ffsim.COS[a], ffsim.SIN[a]
            u = (rx * c + ry * s) >> 14
            top = ((ry * c - rx * s) >> 14) * F["dir"]
            if 4 * 256 < u < F["len"] + 5 * 256 and 0 < top < F["rb"] + self.thr[i]:
                k |= F["key"]
                self.hold[i] = 28
        return k


# --------------------------------------------------------- hard counts --
_REACH = {}


def reach_mask(S):
    """Cells a ball's centre can be in: a flood fill from the bus, every patch out of the way."""
    key = id(S.MAP0)
    if key in _REACH:
        return _REACH[key]
    seen = bytearray(48000)
    stack = [(S.T["bus"]["x0"] >> 9) + 160 * (S.line(S.T["bus"]["y"]) >> 1)]
    seen[stack[0]] = 1
    while stack:
        i = stack.pop()
        for j in (i - 1, i + 1, i - 160, i + 160):
            if 0 <= j < 48000 and not seen[j] and S.MAP0[j] == 0 and (abs(j - i) == 160 or j // 160 == i // 160):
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
        if S.state != ST_PLAY:
            self.anchor = None
            return
        cx = S.x >> 9
        row = (((S.y >> 2) * 54613) >> 16) >> 7
        if not (0 <= cx < 160 and 0 <= row < 300) or not self.reach[row * 160 + cx]:
            self.bad("escape")
        elif S.cell(0, S.x, S.y):
            self.bad("tunnel")
        if self.anchor is None or keys & (K_LEFT | K_RIGHT) or abs(S.x - self.anchor[0]) + abs(S.y - self.anchor[1]) > 1024:
            self.anchor = (S.x, S.y, S.t)
        elif S.t - self.anchor[2] > 5 * S.K["RATE"]:
            self.bad("stuck")
            self.anchor = None
            S.vx += 300 if self.n["stuck"] & 1 else -300  # a ball search, so that the run goes on
            S.vy -= 500


# ---------------------------------------------------------------- play --
QUIET = {E["ROOF"], E["PC"], E["TILTWARN"], E["OFFBUS"], E["SERVE"]}


def play_games(job):
    """Whole games by script. Returns plain counts, to be added up over the cores."""
    seeds, aim, rate, t, cap = job
    C = dict(ev={}, band=[0] * 12, map={}, gaps=[], quiet=[], balls=[], bad=[], hard=dict(stuck=0, tunnel=0, escape=0),
             steps=0, play=0, scores=[], cards=[], when={}, games=0, pc=[0] * 5, vid=[], reverts=0, qmap={}, mode_got={}, len=[])
    for seed in seeds:
        S = new_sim(rate, t)
        A = Auto(S, seed, aim)
        W = Watch(S)
        last = lq = None
        ball = 0
        done = set()
        first = {}
        for _ in range(rate * 60 * cap):
            for _s in range(1):
                W.step(A.keys())
            loud = 0
            for e in S.ev:
                c, a = e >> 8, e & 255
                n = NAMES[c]
                if n in ("SLOT",):
                    n += " below" if a & 8 else " bus"
                elif n in ("CARD", "FLIP", "PROGRAM"):
                    n += " " + (ksim.CARD_NAMES[a] if n == "CARD" else FN[a] if n == "FLIP" else ksim.PROGRAM_NAMES[a])
                if c == E["FLIP"] and S.t - A.last.get(a, -99) < 0.2 * rate:
                    n = "(flip steps)"                     # the same stroke, still pushing
                if c == E["FLIP"]:
                    A.last[a] = S.t
                C["ev"][n] = C["ev"].get(n, 0) + 1
                if c not in QUIET:
                    loud = 1
                if c == E["PC"]:
                    C["pc"][a] += 1
                if c == E["FLIP"]:
                    if last is not None and S.t - last > 0.1 * rate:
                        C["gaps"].append((S.t - last) / rate)
                    last = S.t
                if c == E["DRAIN"]:
                    C["balls"].append(ball / rate)
                    ball = 0
                    last = None
                for k, hit in (("VIDEO 1", c == E["CARD"] and a == 0 and S.cards[0] == 1),
                               ("VIDEO 2", c == E["CARD"] and a == 0 and S.cards[0] == 2),
                               ("VIDEO 3", c == E["CARD"] and a == 0 and S.cards[0] == 3),
                               ("DISK 1", c == E["CARD"] and a == 3 and S.cards[3] == 1),
                               ("5 LEVEL 1", c == E["CARD"] and min(S.cards) >= 1),
                               ("ALL 15", c == E["CARD"] and sum(S.cards) == 15),
                               ("PROGRAM", c == E["PROGRAM"]), ("MEMFULL", c == E["MEMFULL"]), ("BOOT", c == E["BOOT"]),
                               ("TURBO", c == E["TURBOON"]), ("HALT", c == E["HALT"]),
                               ("5 PROGRAMS", c == E["PROGEND"] and S.progs == 31)):
                    if hit and k not in first:
                        first[k] = S.t / rate / 60
            free = S.state == ST_PLAY
            if loud or not free:
                if lq is not None and free:
                    C["quiet"].append((S.t - lq) / rate)
                    if S.t - lq > 1.5 * rate:
                        for q in trail:
                            C["qmap"][q] = C["qmap"].get(q, 0) + 1
                lq = S.t
                trail = []
            if S.state not in (ST_WAIT, ST_DRAINED, ST_OVER):
                C["play"] += 1
                ball += 1
                ln = S.line(S.y)
                C["band"][min(11, ln // 50)] += 1
                if free:
                    q = (ln // 50, min(3, S.x // 20480))
                    trail.append(q)
                    C["map"][q] = C["map"].get(q, 0) + 1
            if not free:
                last = None if last is None else S.t
            if S.state == ST_OVER:
                break
        for k in first:
            C["when"].setdefault(k, []).append(first[k])
        C["games"] += 1
        C["len"].append(S.t / rate / 60)
        C["scores"].append(S.score)
        C["vid"].append(S.cards[0])
        C["cards"].append(sum(S.cards))
        C["steps"] += S.t
        C["reverts"] += S.reverts
        for k in W.n:
            C["hard"][k] += W.n[k]
        C["bad"] += [(seed,) + w for w in W.where]
    return C


def add_up(parts):
    A = parts[0]
    for B in parts[1:]:
        for k, v in B.items():
            if isinstance(v, dict):
                for q, n in v.items():
                    A[k][q] = A[k].get(q, 0 if not isinstance(n, list) else []) + n
            elif k in ("band", "pc"):
                A[k] = [a + b for a, b in zip(A[k], v)]
            else:
                A[k] = A[k] + v
    return A


def spread(fn, jobs):
    with mp.Pool(4) as p:
        return p.map(fn, jobs, 1)


def play(games=48, aim=60, rate=140, t=None, first=1, cap=30):
    t = t or table()
    s = list(range(first, first + games))
    return add_up(spread(play_games, [(s[i::8], aim, rate, t, cap) for i in range(min(8, games))]))


def q(a, f):
    a = sorted(a)
    return a[int(len(a) * f)] if a else 0


def report_play(C, rate=140, label=""):
    mins = C["play"] / rate / 60
    hush = sum(x for x in C["quiet"] if x > 1.5)
    long = sum(x for x in C["gaps"] if x > 3)
    ps = C["play"] / rate
    say("%s%d games, %d balls, %.0f minutes of play" % (label, C["games"], len(C["balls"]), mins))
    say("  a ball lasts %.0f s (median), 10th %.0f, 90th %.0f; a game %.1f min; score median %d, 10th %d, 90th %d" % (
        q(C["balls"], .5), q(C["balls"], .1), q(C["balls"], .9), q(C["len"], .5), q(C["scores"], .5), q(C["scores"], .1),
        q(C["scores"], .9)))
    say("  nothing touched for over 1.5 s: %.0f%% of play; waits over 3 s for a flipper: %.0f%%; between flipper touches: "
        "median %.2f s" % (100 * hush / ps, 100 * long / ps, q(C["gaps"], .5)))
    say("  events a minute, flips and rolls apart: %.0f" % (sum(v for k, v in C["ev"].items() if k.split()[0] not in (
        "(flip", "FLIP", "ROOF", "SERVE", "OFFBUS", "PC", "BALLEND", "GAMEOVER", "BANK", "PROGEND", "TURBOOFF")) / mins))
    b = C["band"]
    say("  time by 100 lines, %%: %s" % " ".join("%.0f" % (100.0 * (b[i] + b[i + 1]) / C["play"]) for i in range(0, 12, 2)))
    say("  hits on the captive ball, NOP ADD MUL JMP HLT, %%: %s   (%.1f a minute)" % (
        " ".join("%.0f" % (100.0 * n / max(1, sum(C["pc"]))) for n in C["pc"]), sum(C["pc"]) / mins))
    say("  STUCK %(stuck)d  TUNNEL %(tunnel)d  ESCAPE %(escape)d" % C["hard"] + "  (pinched steps %d)" % C["reverts"])
    for w in C["bad"][:8]:
        say("    game %d: %s at step %d, x %.1f line %.1f" % w)
    say("  a minute: " + ", ".join("%s %.1f" % (k, v / mins) for k, v in sorted(C["ev"].items(), key=lambda kv: -kv[1])))
    say("  cards fitted when a game ends, of 15: median %d, 10th %d, 90th %d; VIDEO at 0 1 2 3 then, %% of games: %s" % (
        q(C["cards"], .5), q(C["cards"], .1), q(C["cards"], .9),
        " ".join("%.0f" % (100.0 * C["vid"].count(k) / C["games"]) for k in range(4))))
    say("  first seen, minutes into a game (median of the games that got there; share of games):")
    say("    " + "; ".join("%s %.1f (%.0f%%)" % (k, q(C["when"][k], .5), 100.0 * len(C["when"][k]) / C["games"])
                           for k in ("VIDEO 1", "VIDEO 2", "VIDEO 3", "DISK 1", "5 LEVEL 1", "ALL 15", "PROGRAM", "MEMFULL", "HALT", "TURBO", "5 PROGRAMS",
                                     "BOOT") if k in C["when"]))


# --------------------------------------------------------------- shots --
def clone(S):
    N = copy.copy(S)
    for k in ("fp", "fw", "fd", "fcap", "fside", "cards", "ev"):
        setattr(N, k, list(getattr(S, k)))
    return N


def place(x, line, vx=0.0, vy=0.0, rate=140, held=0, cards=(0, 1, 0, 1, 0), t=None):
    """A loose ball at a world point, units a step; the drive open and the speaker live unless said."""
    S = new_sim(rate, t)
    if held:
        for _ in range(40):
            S.step(held)
    S.x, S.y, S.vx, S.vy = int(x * 256), int(line * 307.2), int(vx * 256), int(vy * 256)
    S.state = ST_PLAY
    S.fresh = 0
    S.cards = list(cards)
    S.gate = 1 if S.cards[3] else 0
    S.bug_on, S.bug_t = 0, 1 << 30
    S.reg = S.region(S.x, S.y)
    assert S.cell(0, S.x, S.y) == 0, ("placed in a wall", x, line)
    return S


def cradle(i, settle=4.0, rate=140, t=None):
    """Flipper i held up with a ball put over it: (rests, the sim, where on it)."""
    S = new_sim(rate, t)
    F = S.FL[i]
    a = (F["rest"] + F["dir"] * F["swing"]) & 1023
    c, s = ffsim.COS[a] / 16384.0, ffsim.SIN[a] / 16384.0
    x = F["px"] / 256.0 + 20 * c - 16 * s * F["dir"]
    y = F["py"] / 256.0 + 20 * s + 16 * c * F["dir"]
    S = place(x, y / 1.2, 0, 0, rate, F["key"], t=t)
    n = int(settle * rate)
    for k in range(n):
        S.step(F["key"])
        if k == n - rate:
            x0, y0 = S.x, S.y
    rx, ry = S.x - F["px"], S.y - F["py"]
    u, top = (rx * c + ry * s) / 256, (ry * c - rx * s) * F["dir"] / 256
    ok = S.state == ST_PLAY and abs(S.x - x0) + abs(S.y - y0) < 256 and abs(S.vx) + abs(S.vy) < 60 and 0 < top < 20 and -6 < u < F["len"] / 256
    return ok, S, (u, top)


def on_roof(t=None):
    """A ball lying on the memory's roof at two places, wherever the roof is."""
    S, out = new_sim(140, t), []
    for x in (24, 60):
        y = 165.0
        while S.cell(0, x * 256, int((y + 0.5) * 307.2)) == 0:
            y += 0.5
        out.append((x, y))
    return out


def situations(i, rate=140, t=None):
    """The ways a ball comes to flipper i."""
    v = 140.0 / rate
    P = lambda x, y, vx, vy: place(x, y, vx * v, vy * v, rate, t=t)  # noqa: E731
    out = [("a cradle let go", cradle(i, 4.0, rate, t)[1])]
    B = t or table()
    if i == LEFT:
        out += [("the inlane at %.0f" % w, P(49, 480, 0, w)) for w in (0, 1, 2, 3)]
        out += [("falling, x %d" % x, P(x, 505, .15, w)) for x, w in ((114, 1.0), (124, 2.0), (106, 2.5))]
    elif i == RIGHT:
        out += [("the slide at %.0f" % w, P(296, 462, 0, w)) for w in (0, 1, 2, 3)]
        out += [("falling, x %d" % x, P(x, 505, -.15, w)) for x, w in ((206, 1.0), (196, 2.0), (214, 2.5))]
    elif i == UPPER:
        out += [("the roof from x %d" % x, P(x, y, 0, 0)) for x, y in on_roof(t)]
        out += [("out of slot %d" % (n + 1), P(B["slots"][n] / 256, 100, 0, 1.0)) for n in (0, 1, 2, 3)]
    else:
        out += [("the lane at %.0f" % w, P(301, 300, 0, w)) for w in (0, 1, 2, 3)]
        out += [("falling, x %d" % x, P(x, y, 0, w)) for x, y, w in ((288, 352, 0.5), (292, 345, 2.0))]
    return out


def over(S, i):
    """Is the ball where a player would flip: on flipper i's face, or a hand's breadth over it?"""
    F = S.FL[i]
    rx, ry = S.x - F["px"], S.y - F["py"]
    if S.state != ST_PLAY or abs(rx) > 70 * 256 or abs(ry) > 70 * 256:
        return False
    a = F["rest"] & 1023
    c, s = ffsim.COS[a], ffsim.SIN[a]
    u = (rx * c + ry * s) >> 14
    top = ((ry * c - rx * s) >> 14) * F["dir"]
    return (-14 if i == UPPER else 2) * 256 < u < F["len"] + 3 * 256 and 0 < top < F["rb"] + 9 * 256


def outcome(S0, i, path=None):
    """Flip i now, hold it 0.29 s, and list what the ball does before a flipper has it again."""
    S = clone(S0)
    key, rate = S.FL[i]["key"], S.K["RATE"]
    got = []
    hold = int(0.29 * rate)
    lost = 0
    for t in range(int(3.0 * rate)):
        S.step(key if t < hold else 0)
        for e in S.ev:
            c, a = e >> 8, e & 255
            if c == E["SLOT"] and a & 8:
                got.append("slot %d" % (a & 7))
            elif c == E["CHIP"]:
                got.append("chips")
            elif c == E["PCHIT"]:
                got.append("shaft")
            elif c == E["PC"]:
                got.append("PC %d" % a)
            elif c == E["DISK"] or c == E["DRIVESHUT"]:
                got.append("drive")
            elif c == E["ROOF"]:
                got.append("roof")
            elif c == E["CAP"]:
                got.append("caps")
            elif c == E["SPEAKER"]:
                got.append("speaker")
            elif c == E["FAN"]:
                got.append("fan")
        if S.fside[2] and t > hold:
            got.append("up")
        if path is not None and S.state == ST_PLAY:
            path.append((S.x, S.y))
        if S.state not in (ST_PLAY, ksim.ST_FREEZE):
            break
        if t > hold + 10 and S.band:                      # on (or by) a flipper once more: the shot is over
            lost += 1
            if any(S.fside) and lost > 8 and (i == UPPER or S.band != 1 or "up" in got):
                break
    return got


def ways(job):
    """One flipper, one situation: a flip at every step the ball is over it -> what each flip got."""
    i, n, rate, t = job
    if n < 1:                                             # 0, -1, -2, -3: a cradle, let go a little later each
        name, S = "a cradle let go", cradle(i, 4.0 - n * 0.0214, rate, t)[1]
    else:
        name, S = situations(i, rate, t)[n]
    rows, seen = [], 0
    F = S.FL[i]
    for _ in range(rate * 5):
        if over(S, i):
            seen += 1
            rx, ry = S.x - F["px"], S.y - F["py"]
            a = F["rest"] & 1023
            rows.append((((rx * ffsim.COS[a] + ry * ffsim.SIN[a]) >> 14) / 256.0, outcome(S, i)))
        elif seen and (S.state != ST_PLAY or S.band == 0):
            break
        S.step(0)
    return i, name, rows


SLOTS = ["slot %d" % n for n in range(5)]
SHOTS = {LEFT: ["shaft", "chips", "back", "caps"], RIGHT: ["chips", "drive", "back", "speaker"],
         UPPER: ["slots"] + SLOTS + ["caps", "fan"], MIDDLE: ["chips", "drive", "shaft", "back", "speaker"]}


def window(rows, shot, rate):
    """The longest UNBROKEN run of flips that make it, in ms, and how many make it in all. `slots` is any
    slot; `back` is the way back up: onto the upper flipper or its roof, or up through a slot to the bus."""
    ok = [(any(g in SLOTS for g in got) if shot == "slots" else any(g in SLOTS or g in ("up", "roof") for g in got)
           if shot == "back" else shot in got) for _, got in rows]
    best = run = 0
    for h in ok:
        run = run + 1 if h else 0
        best = max(best, run)
    return best * 1000.0 / rate, sum(ok)


def shots_check(rates=(140, 120, 100)):
    """THE WINDOWS. First the way ../sim/checks.py (g) measures them: cradle the ball until it is still, let the
    flipper down, flip again D steps later, for every D; three cradles, the middle one of the three. Then the
    same over every other way a ball comes to that flipper (situations). Returns the table by rate."""
    res = {}
    t = table()
    for rate in rates:
        jobs = [(i, n, rate, t) for i in range(4) for n in range(1, len(situations(i, rate, t)))]
        jobs += [(i, -k, rate, t) for i in range(4) for k in (1, 2, 3)]
        R = spread(ways, jobs)
        for i in range(4):
            cr = [r for r in R if r[0] == i and r[1].startswith("a cradle")]
            ot = [r for r in R if r[0] == i and not r[1].startswith("a cradle")]
            for shot in SHOTS[i]:
                w = sorted((window(r[2], shot, rate) for r in cr))
                o = [window(r[2], shot, rate) for r in ot]
                us = [u for r in cr for u, got in r[2] if window([(u, got)], shot, rate)[1]]
                res[rate, i, shot] = dict(cradle=[round(x) for x, _ in w], total=round(w[1][1] * 1000.0 / rate),
                                          u=(min(us), max(us)) if us else (0, 0), other=[round(x) for x, _ in o],
                                          made=100.0 * sum(n for _, n in o) / max(1, sum(len(r[2]) for r in ot)),
                                          names=[r[1] for r in ot])
    return res


NAMED = [("VIDEO's slot", UPPER, "slot 0"), ("SOUND's slot", UPPER, "slot 1"), ("MEMORY's slot", UPPER, "slot 2"),
         ("DISK's slot", UPPER, "slot 3"), ("TURBO's slot", UPPER, "slot 4"), ("any slot", UPPER, "slots"),
         ("the chips", RIGHT, "chips"), ("the chips", MIDDLE, "chips"), ("the chips", LEFT, "chips"),
         ("the processor", MIDDLE, "shaft"), ("the processor", LEFT, "shaft"), ("the drive", RIGHT, "drive"),
         ("the drive", MIDDLE, "drive"), ("the way back up", LEFT, "back"), ("the way back up", RIGHT, "back"),
         ("the capacitors", LEFT, "caps"), ("the speaker", RIGHT, "speaker"), ("the speaker", MIDDLE, "speaker")]


def report_windows(res, rates=(140, 120, 100)):
    say("(g) THE TIMING WINDOWS, ms: the longest unbroken run of flips that make the shot. Cradle the ball, let the")
    say("    flipper down, flip D steps later, for every D; the middle of three cradles (all three in brackets).")
    say("    `in all` counts the flips outside that run too. Then every other way a ball comes to the flipper: the")
    say("    window of each, and what part of all those flips make it. Target about 60 ms.")
    say("    %-16s %-7s %-19s %-7s %-6s %-6s %-9s %s" % ("shot", "from", "140 a second", "in all", "120", "100", "ball at u",
                                                       "other feeds (ms each); of flips"))
    for name, i, shot in NAMED:
        r = res[140, i, shot]
        o = [res[k, i, shot]["cradle"][1] if (k, i, shot) in res else 0 for k in rates[1:]]
        say("    %-16s %-7s %4d (%s)%s %4d    %4d  %4d   %2.0f to %2.0f  %s; %.0f%%" % (
            name, FN[i], r["cradle"][1], "/".join("%d" % x for x in r["cradle"]), " " * (13 - len("/".join("%d" % x for x in r["cradle"]))),
            r["total"], o[0], o[1], r["u"][0], r["u"][1], " ".join("%d" % x for x in r["other"]), r["made"]))
    for i in range(4):
        say("    the %s flipper's other feeds, in that order: %s" % (FN[i], ", ".join(res[140, i, SHOTS[i][0]]["names"])))


# ------------------------------------------------- cradles and catches --
def catches(rate=140):
    """Hold a flipper up and let slow balls come to it: how many end held?"""
    out = []
    v = 140.0 / rate
    feeds = {LEFT: [(49, 480, w) for w in (0, 1, 2)] + [(x, 500, w) for x in (112, 124) for w in (.5, 1.5)],
             RIGHT: [(296, 462, w) for w in (0, 1, 2)] + [(x, 500, w) for x in (208, 196) for w in (.5, 1.5)],
             UPPER: [(x, y, 0) for x, y in on_roof()] + [(56, 134, 1), (88, 134, 1), (120, 134, 1)],
             MIDDLE: [(301, 300, w) for w in (0, 1, 2)] + [(290, 340, w) for w in (.5, 1.5)]}
    for i in range(4):
        got = 0
        for x, y, w in feeds[i]:
            S = place(x, y, 0, w * v, rate, new_sim(rate).FL[i]["key"])
            F = S.FL[i]
            for _ in range(rate * 6):
                S.step(F["key"])
                if S.state != ST_PLAY:
                    break
            rx, ry = abs(S.x - F["px"]) / 256, abs(S.y - F["py"]) / 256
            got += S.state == ST_PLAY and rx < F["len"] / 256 and ry < 50 and abs(S.vx) + abs(S.vy) < 60
        out.append((FN[i], got, len(feeds[i])))
    return out


# --------------------------------------------------------------- holds --
def holds(job):
    """Whole games, watching the clip: how long each stands, against DESIGN section 7."""
    seed, rate = job
    S = new_sim(rate)
    A = Auto(S, seed)
    out = {}
    run = 0
    was = 0
    for _ in range(rate * 60 * 12):
        k = A.keys()
        if (seed + S.t // 3000) % 4 == 0 and S.t % 3000 < 200 and S.t % 10 < 5:
            k |= ksim.K_NL if S.t % 20 < 10 else ksim.K_NR    # a tilt now and then
        S.step(k)
        if S.clip != was or (S.clip and any(e >> 8 in (E["LAUNCH"], E["DISK"]) for e in S.ev)):
            if was:
                out.setdefault(was, []).append(run)
            run = 0
            was = S.clip
        run += 1
        if S.state == ST_OVER:
            break
    return out


CLIP_FRAMES = dict(post=16, signal=16, video=18, disk=24, halt=20, memfull=22, parity=20, boot=42)


def staged(rate):
    """BOOT and 640K OK, which few games reach: set up one step before, and run."""
    out = {}
    S = place(60, 400, -2.0, 0, rate, cards=(3, 1, 0, 3, 0))
    S.progs = 31
    M = place(74, 328, 0, -3.0 * 140 / rate, rate, cards=(0, 0, 0, 0, 0))
    M.drops = 1 << 19                                     # one chip left, over the ball
    for T, clip in ((S, ksim.CL_BOOT), (M, ksim.CL_MEMFULL)):
        for _ in range(rate * 9):
            T.step(0)
            if T.clip == clip:
                out[clip] = [out.get(clip, [0])[0] + 1]
    return out


def holds_check(rates=(140, 120, 100), games=48):
    bad = 0
    say("(h) THE HOLDS: every clip shown in %d games a rate, by what holds the ball. Seconds: the shortest, against the" % games)
    say("    clip's own length (DESIGN 7).")
    for rate in rates:
        got = {}
        for d in spread(holds, [(s, rate) for s in range(1, games + 1)]):
            for c, v in d.items():
                got.setdefault(ksim.CLIP_NAMES[c], []).extend(v)
        for c, v in staged(rate).items():
            got.setdefault(ksim.CLIP_NAMES[c], []).extend(v)
        line = []
        for n, f in CLIP_FRAMES.items():
            v = got.get(n)
            if not v:
                line.append("%s (none seen)" % n)
                bad += 1
                continue
            short = min(v) < f * rate / 12.0 - 1          # (a hold of N steps shows N - 1 or N steps of its clip)
            bad += short
            line.append("%s %.2f of %.2f, %d times%s" % (n, min(v) / rate, f / 12.0, len(v), " SHORT" if short else ""))
        say("    %d a second: %s" % (rate, "; ".join(line)))
    return bad


# ------------------------------------------------------------ pictures --
def background():
    import numpy as np
    from PIL import Image, ImageDraw
    tab, blobs, B, F, rm = ktable.compile_table()
    d = np.where(F["d0"] < 0, 1, 0)
    col = np.zeros((600, 320, 3), np.uint8) + np.array([10, 16, 20], np.uint8)
    col[d == 1] = (70, 76, 92)
    col[(d == 1) & (F["mat0"] == 3)] = (120, 70, 40)
    col[(d == 1) & (F["mat0"] == 2)] = (40, 90, 66)
    im = Image.fromarray(col).resize((640, 1440), 0)
    g = ImageDraw.Draw(im)
    for f in B["flippers"].values():
        g.line([(x * 2, y * 2.4) for x, y in f], fill=(200, 160, 50), width=14)
    for x, y in B["chips"]:
        g.rectangle([(x - 8) * 2, y * 2.4 - 7, (x + 8) * 2, y * 2.4 + 7], outline=(120, 80, 150))
    for x0, y0, x1, y1 in B["displays"]:
        g.rectangle([x0 * 2, y0 * 2.4, x1 * 2, y1 * 2.4], outline=(120, 96, 40))
    for x, y in B["bug"]:
        g.ellipse([x * 2 - 6, y * 2.4 - 6, x * 2 + 6, y * 2.4 + 6], outline=(150, 60, 60))
    for (x, y), r in ((B["speaker"], B["speaker_r"]), ((B["shaft"]["x"], B["pc"]["rest"]), 8)):
        g.ellipse([(x - r) * 2, y * 2.4 - r * 2, (x + r) * 2, y * 2.4 + r * 2], outline=(80, 170, 180))
    return im


def fan_picture(i):
    from PIL import ImageDraw
    pal = dict(chips=(200, 120, 255), shaft=(255, 255, 255), drive=(255, 170, 60), caps=(255, 110, 70), speaker=(80, 230, 230),
               back=(120, 255, 120), none=(80, 96, 110))
    im = background()
    g = ImageDraw.Draw(im)
    S = situations(i)[0][1]
    for _ in range(700):
        if over(S, i):
            p = []
            got = outcome(S, i, p)
            key = "none"
            for w in got:
                key = "back" if w in SLOTS or w in ("up", "roof") else w if w in pal else key
                if key != "none":
                    break
            pts = [(x / 128.0, y / 128.0) for x, y in p[:190]]
            if len(pts) > 1:
                g.line(pts, fill=pal[key], width=1)
        S.step(0)
    y = 6
    g.text((8, y), "%s flipper, let go from a cradle, flipped at every step:" % FN[i], fill=(255, 255, 255))
    for k in pal:
        y += 13
        g.text((8, y), k + (" (upper flipper, or up a slot)" if k == "back" else ""), fill=pal[k])
    im.quantize(64).save(os.path.join(HERE, "kcheck-%s.png" % FN[i]), optimize=True)


def play_picture(_=0):
    from PIL import ImageDraw
    im = background()
    g = ImageDraw.Draw(im)
    S = new_sim()
    A = Auto(S, 12)
    last = None
    for _ in range(140 * 100):
        S.step(A.keys())
        p = (S.x / 128.0, S.y / 128.0)
        if last and abs(p[0] - last[0]) + abs(p[1] - last[1]) < 40:
            g.line([last, p], fill=(255, 200, 80) if S.state in (ST_BUS, ksim.ST_CARRY) else (110, 200, 255), width=1)
        last = p
    g.text((8, 6), "100 seconds of scripted play; amber: launch, bus and load", fill=(255, 255, 255))
    im.quantize(64).save(os.path.join(HERE, "kcheck-play.png"), optimize=True)


def pictures():
    spread(fan_picture, range(4))
    play_picture()
    say("wrote kcheck-left.png, kcheck-right.png, kcheck-upper.png, kcheck-middle.png, kcheck-play.png")


# ------------------------------------------- the roll and the drop --
def roll_off(i, rate=140, t=None):
    """A ball set down still at the hub end of flipper i at rest: seconds from 7 units along it until it is off the
    tip (../sim/checks.py's roll_times), and from when it was set down."""
    S = new_sim(rate, t)
    F = S.FL[i]
    c, s = ffsim.COS[F["rest"] & 1023] / 16384.0, ffsim.SIN[F["rest"] & 1023] / 16384.0
    d = -F["dir"]
    S = place(F["px"] / 256 + 6 * c + 15 * s * d, (F["py"] / 256 + 6 * s - 15 * c * d) / 1.2, 0, 0, rate, t=t)
    t0 = None
    for k in range(rate * 5):
        S.step(0)
        u = ((S.x - F["px"]) * c + (S.y - F["py"]) * s) / 256
        if t0 is None and u > 7:
            t0 = k
        if u > F["len"] / 256:
            return (k - (t0 or 0)) / rate, k / rate
    return 9.0, 9.0


def twin(S):
    """clone() for either table's model."""
    N = copy.copy(S)
    for k, v in S.__dict__.items():
        if isinstance(v, list) and k not in ("NORMX", "NORMY", "DROPS", "BCOL", "BROW", "FL"):
            setattr(N, k, list(v))
    return N


def fate(S0, rate, secs=2.5):
    """WHAT A PERSON CAN DO ABOUT A FALLING BALL. Hands off: is it lost inside `secs`, does it touch a bottom flipper,
    how fast does it come to line 535. And the longest run of moments, ms, at which pressing one key saves it: it is
    thrown back over line 478, or lies held on a flipper 1.5 s later."""
    S = twin(S0)
    path, touch, v, x, end = [], 0, None, None, None
    for k in range(int(rate * secs)):
        path.append(twin(S) if S.line(S.y) > 300 and k % 2 == 0 else None)
        S.step(0)
        if S.state != ST_PLAY:
            end = k
            break
        if v is None and S.line(S.y) >= 535:
            v, x = math.hypot(S.vx, S.vy) * rate / 256, S.x / 256
        for i in (LEFT, RIGHT):
            if S.fside[i]:
                F = S.FL[i]
                rx, ry = S.x - F["px"], S.y - F["py"]
                c, s = ffsim.COS[F["rest"] & 1023], ffsim.SIN[F["rest"] & 1023]
                touch += -2048 < (rx * c + ry * s) >> 14 < F["len"] + 1024 and abs((ry * c - rx * s) >> 14) < F["rb"] + 200
    if end is None:
        return dict(lost=0, touch=touch, v=v, x=x, window=9999)
    best = 0
    for key in (K_LEFT, K_RIGHT):
        run = 0
        for P in path[:end]:
            if P is None:
                continue
            ok = 0
            N = twin(P)
            for q_ in range(int(rate * 1.2)):
                N.step(key if q_ < 0.3 * rate else 0)
                if N.state != ST_PLAY or q_ > 4 and N.vy < 0 and N.line(N.y) < 478:
                    ok = N.state == ST_PLAY
                    break
            else:
                N = twin(P)
                for _q in range(int(rate * 1.5)):
                    N.step(key)
                    if N.state != ST_PLAY:
                        break
                ok = N.state == ST_PLAY
            run = run + 1 if ok else 0
            best = max(best, run)
    return dict(lost=1, touch=touch, v=v, x=x, window=best * 2000.0 / rate)


def falls(job):
    """Balls that fall past a line in scripted play, each judged by fate(). which 'k': 640K's channel, past line 290
    between x 140 and 205; 'e': Event Horizon's, past line 400, by columns of 20."""
    which, seed, rate, t = job
    if which == "k":
        S, line, low, high = new_sim(rate, t), 290, 140, 205
        A = Auto(S, seed)
    else:
        import checks as EC
        S, line, low, high = EC.new_sim(), 400, 0, 296
        A = EC.Auto(S, seed)
    out, lost, straight, last = [], 0, 0, 0
    for _ in range(rate * 60 * 6):
        was = S.line(S.y) if S.state == ST_PLAY and not S.level else 999
        S.step(A.keys())
        for e in S.ev:
            n = NAMES.get(e >> 8) if which == "k" else None
            if n in ("SLING", "CHIP", "BUG", "SPEAKER", "SWITCH", "PCHIT") or n == "FLIP" and e & 255 != UPPER:
                last = 0
            if n == "DRAIN":
                lost += 1
                straight += last
        if S.state != ST_PLAY:
            last = 0
        elif was < line <= S.line(S.y) and low <= S.x / 256 <= high and not S.level:
            last = 1
            if len(out) < 40:
                out.append(dict(fate(S, rate), at=S.x / 256))
        if S.state == ST_OVER:
            break
    return out, lost, straight


def falls_line(G):
    n = float(len(G))
    v = sorted(g["v"] for g in G if g["v"]) or [0]
    return "%4d falls: no key saves it for 60 ms %.1f%%; hands off it meets no bottom flipper %.0f%%; %.0f units a second at the flippers (90th %.0f)" % (
        n, 100 * sum(g["window"] < 60 for g in G) / n, 100 * sum(g["lost"] and not g["touch"] for g in G) / n,
        q(v, .5), q(v, .9))


def bus_drop(job):
    i, rate, t = job
    S = new_sim(rate, t)
    S.x, S.y, S.vx, S.vy = t["slots"][i], t["drop_y"], 0, S.K["DROP_V"]
    S.state, S.fresh, S.bug_on, S.bug_t, S.kickback = ST_PLAY, 0, 0, 1 << 30, 0
    return fate(S, rate, 8)


def drop_check():
    bad = 0
    t = table()
    say("(d) THE ROLL-OFF, seconds: a ball set down still at the hub of a resting flipper, from 7 units along it to off the tip")
    for rate in (140, 120, 100):
        r = [roll_off(i, rate)[0] for i in range(4)]
        bad += r[UPPER] > 0.725
        say("    %d a second: %s" % (rate, ", ".join("%s %.2f" % (FN[i], x) for i, x in enumerate(r))))
    say("(e) THE DROP. Every ball let go from the bus and then left alone: where it comes to the bottom flippers' height, and")
    say("    for how long in one run a key would save it")
    for rate in (140, 120, 100):
        r = spread(bus_drop, [(i, rate, t) for i in range(5)])
        bad += sum(x["window"] < 60 for x in r)
        bad += sum((x["x"] or 99) < 40 for x in r)       # let go and left alone, none may find the lane by the left wall
        say("    %d a second: %s" % (rate, "; ".join("%s x %.0f, %.0f units a second, %s" % (
            ksim.CARD_NAMES[i], x["x"] or 0, x["v"] or 0, "still in play after 8 s" if not x["lost"] else "%.0f ms" % x["window"])
            for i, x in enumerate(r))))
    say("    balls that fall down the channel between the memory board and the processor, in scripted play:")
    for rate in (140, 120, 100):
        R = spread(falls, [("k", s, rate, t) for s in range(1, 33)])
        G = [g for r in R for g in r[0]]
        lost, st = sum(r[1] for r in R), sum(r[2] for r in R)
        say("    %d a second: %s; of %d balls lost, %d came straight from there" % (rate, falls_line(G), lost, st))
    import tempfile
    import ktune
    with tempfile.TemporaryDirectory() as d:              # the limit is asked of 5,000 balls or so: it was 2.0 of 460, and that was a matter of luck
        ktune.main(d)
        for rate in (140, 120, 100):
            F = [sum(v) for v in zip(*(r["falls"] for _, r in spread(bench_job, [(d, "falls", rate, 1 + 80 * k, 80) for k in range(4)])))]
            one = bench(d, "falls", rate, 1, 32)["falls"]
            G = [g for r in spread(falls, [("k", s, rate, t) for s in range(1, 33)]) for g in r[0]] if rate == 140 else None
            same = G is None or (len(G), sum(g["window"] < 60 for g in G)) == tuple(one[:2])
            bad += F[1] > 0.025 * F[0] or not same
            say("    the same by ktune.js over 320 games, %d a second: %d falls: no key saves it for 60 ms %.1f%% (limit 2.5)%s" % (
                rate, F[0], 100.0 * F[1] / F[0], "" if same else "; BUT NOT THE SAME BALLS"))
    G = [g for r in spread(falls, [("e", s, 140, None) for s in range(1, 25)]) for g in r[0]]
    cols = {}
    for g in G:
        cols.setdefault(int(g["at"] // 20) * 20, []).append(g)
    c, W = max(((c, W) for c, W in cols.items() if len(W) >= 30), key=lambda k: sum(g["lost"] and not g["touch"] for g in k[1]) / len(k[1]))
    say("    Event Horizon, for a bar, past line 400: %s" % falls_line(G))
    say("      its worst column, x %d to %d: %s" % (c, c + 20, falls_line(W)))
    say("(k) THE SWITCH: a ball in the outlane, %s" % kick_line())
    bad += "LOST" in kick_line()
    return bad


def kick_line():
    out = []
    for rate in (140, 120, 100):
        S = place(24, 500, 0, 1.0 * 140 / rate, rate)
        hit = 0
        for k in range(rate * 4):
            S.step(0)
            hit = hit or (k if any(e >> 8 == E["SWITCH"] for e in S.ev) else 0)
            if hit and (S.x > 60 * 256 or S.state != ST_PLAY):
                break
        out.append("%d a second: %s" % (rate, "out on the table %.2f s after it is struck" % ((k - hit) / rate) if S.state == ST_PLAY else "LOST"))
    return "; ".join(out)


# ------------------------------------------------- integers, and cost --
def integers(job):
    """Games with every product asserted inside 32 bits signed and every state word inside its size; and what
    part of a loose ball's steps each mechanism is entered on."""
    seed, rate = job
    ffsim.CHECK = True
    S = new_sim(rate)
    A = Auto(S, seed)
    R = S.R
    n = dict(steps=0, band=0, body=0, force=0, taker=0, bank=0, event=0, stroke=0)
    b = S.BANK
    for _ in range(rate * 60 * 8):
        S.step(A.keys())
        for v in (S.vx, S.vy, S.pcv, S.pch, S.kb):
            assert isinstance(v, int) and -32768 <= v <= 32767, (seed, S.t, v)
        assert 0 <= S.heat <= 65535 and 0 <= S.x < 320 * 256 and 0 <= S.y < 720 * 256
        if S.state == ST_OVER:
            break
        if S.state != ST_PLAY:
            continue
        n["steps"] += 1
        n["band"] += S.band > 0
        n["body"] += R["PC"] <= S.reg <= R["BUG"]
        n["force"] += S.reg >= R["FORCE"]
        n["taker"] += R["SWITCH"] <= S.reg <= R["BUS"]
        cx, row = S.x >> 9, S.line(S.y) >> 1
        n["bank"] += b[0] <= cx < b[2] and b[1] <= row < b[3]
        n["event"] += bool(S.ev)
        n["stroke"] += S.fup
    ffsim.CHECK = False
    return n


def integers_check():
    T = {}
    for rate in (140, 120, 100):
        for d in spread(integers, [(s, rate) for s in range(301, 317)]):
            for k, v in d.items():
                T[k] = T.get(k, 0) + v
        for k, v in ksim.build_constants(rate, table()).items():
            flat = [x for e in v for x in (e if isinstance(e, list) else [e])] if isinstance(v, list) else [v]
            assert all(isinstance(x, int) and -32768 <= x <= 65535 for x in flat), (rate, k, v)
    p = lambda k: 100.0 * T[k] / T["steps"]  # noqa: E731
    say("(i) INTEGERS: %d steps with every product inside 32 bits and every state word and constant inside 16" % T["steps"])
    say("(j) WHAT A LOOSE BALL'S STEP ENTERS, % of steps (every other step pays the one compare in front of it): a flipper's")
    say("    band %.0f, with a flipper off its rest %.0f; the slots' or the wind's forces %.0f; a round body's region (processor," % (
        p("band"), p("stroke"), p("force")))
    say("    speaker, bug) %.1f; a thing that takes the ball %.2f; the bank's box %.1f; the rules (an event) %.1f" % (
        p("body"), p("taker"), p("bank"), p("event")))


# --------------------------------------------------------------- space --
def space():
    """DESIGN's rules of space: klayout.space_check, and EVERY GAP THE BALL MUST PASS IS 20 OR MORE - a ball two
    units fatter in the radius (20 across, not 16) can still get from the bus to every place there is."""
    import numpy as np
    import klayout
    B = klayout.build()
    faults = klayout.space_check(B)
    F = ktable.fields(B)
    free = (F["d0"] >= 10.0)
    seen = np.zeros_like(free)
    seen[24, 24] = True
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
    lane, sl = B["lane"], B["sling"]
    places = dict(("slot %d" % i, (x, 100)) for i, x in enumerate(B["slot_x"]))
    places.update({"the roof": (30, 195), "the wind": (268, 215), "the lane down the right": (292, 300), "the bank": (60, 262),
                   "the drive": (22, 400), "the inlane": ((lane[0][0] + sl[0][0]) / 2, 495), "the outlane": (23, 500),
                   "the processor's foot": (B["shaft"]["x"], B["shaft"]["foot"]), "the drain": (160, 590),
                   "the channel": ((156 + B["shaft"]["x"] - B["shaft"]["half"]) / 2, 280)})
    for name, (x, y) in places.items():
        if not seen[int(y), int(x)]:
            faults.append("a 20-wide ball cannot reach %s" % name)
    say("(s) SPACE: " + ("; ".join(faults) or "the displays, the views of the flippers, and every gap 20 or more: kept"))
    return len(faults)


# ------------------------------------------------- Event Horizon's own --
def eh_games(seed):
    """Event Horizon's model under its own player (the same one: ksim's Auto came from it), by the same measures."""
    import checks as EC
    F = ffsim
    S = EC.new_sim()
    A = EC.Auto(S, seed)
    quiet = {F.EV_SERVE, F.EV_FEED, F.EV_EJECT}
    r = dict(play=0, hush=0, long=0, n=0, gaps=[], balls=[], band=[0] * 6)
    lq = last = None
    b = 0
    for _ in range(140 * 60 * 30):
        S.step(A.keys())
        free = S.state == F.ST_PLAY and S.reg != S.R["PLUNGER"]
        loud = 0
        for e in S.ev:
            c = e >> 8
            if c not in quiet:
                loud = 1
                r["n"] += c != F.EV_FLIP
            if c == F.EV_FLIP:
                if last is not None and S.t - last > 14:
                    r["gaps"].append((S.t - last) / 140)
                    r["long"] += (S.t - last) * (S.t - last > 420)
                last = S.t
            if c == F.EV_DRAIN:
                r["balls"].append(b / 140)
                b = 0
                last = None
        if loud or not free:
            if lq is not None and free and S.t - lq > 210:
                r["hush"] += S.t - lq
            lq = S.t
        if S.state in (F.ST_PLAY, F.ST_HOLE, F.ST_WORM):
            b += 1
            r["play"] += 1
            r["band"][min(5, S.line(S.y) // 100)] += 1
        if not free:
            last = None if last is None else S.t
        if S.state == F.ST_OVER:
            break
    return r


def report_eh(games=64):
    R = spread(eh_games, range(1, games + 1))
    P = sum(r["play"] for r in R)
    cat = lambda k: [x for r in R for x in r[k]]  # noqa: E731
    say("    Event Horizon by the same measures (%d games, %.0f minutes): a ball %.0f s (median); nothing touched for over 1.5 s"
        % (games, P / 8400, q(cat("balls"), .5)))
    say("    %.0f%%; waits over 3 s %.0f%%; between flipper touches %.2f s; events a minute %.0f; time by 100 lines %s" % (
        100 * sum(r["hush"] for r in R) / P, 100 * sum(r["long"] for r in R) / P, q(cat("gaps"), .5),
        sum(r["n"] for r in R) / (P / 8400), " ".join("%.0f" % (100 * sum(r["band"][i] for r in R) / P) for i in range(6))))


# ----------------------------------------------- balls sent up that come straight back --
def bench(d, mode, rate, first=1, games=1):
    import json
    import subprocess
    r = subprocess.run(["node", os.path.join(HERE, "ktune.js"), d, mode, str(rate), str(first), str(games)], check=True, capture_output=True, text=True)
    return json.loads(r.stdout)


def bench_job(a):
    return a, bench(*a)


SENT_MAX = dict(left=(6.8, 4.5), right=(11.0, 2.0))        # % of strokes: straight through, and dead or short. Each rate; the table's own when this was made, and a bit


def up_check(games=32):
    """THE OWNER'S COMPLAINT (TUNING.md): a ball a bottom flipper sends up hits something and comes straight back down
    between the flippers. Played by ktune.js, which is a hundred times faster than this file, on ksim.js (ktrace.py ties it to
    ksim.py), and tied here once more: its player's first games must end as this file's do."""
    import tempfile
    import ktune
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        K, H = os.path.join(d, "k"), os.path.join(d, "eh")
        ktune.main(K, None)
        ktune.main(H, "eh")
        mine = play_games(([1, 2], 60, 140, table(), 30))
        its = bench(K, "play", 140, 1, 2)["play"]
        same = mine["scores"] == its["scores"] and mine["play"] == its["play"]
        bad += not same
        say("(u) SENT UP AND STRAIGHT BACK. Of the strokes of a bottom flipper that send the ball up: how many bring it back with no")
        say("    flipper between; straight through the gap if nothing is done; and with under 150 ms in all in which a key saves it.")
        say("    (ktune.js plays this; its first games end as this file's: %s)" % ("yes" if same else "NO"))
        J = [(t, m, r, f, n) for t in (K, H) for r in (140, 120, 100) for m, f, n in (("sweep", 1, 1), ("play", 1, games // 2), ("play", 1 + games // 2, games // 2))]
        R = spread(bench_job, J)
        for t, name in ((K, "640K"), (H, "Event Horizon")):
            for r in (140, 120, 100):
                sw = [v["sweep"] for a, v in R if a[:3] == (t, "sweep", r)][0]
                P = [v["play"] for a, v in R if a[:3] == (t, "play", r)]
                pc = lambda c, n: 100.0 * c["back"][n] / c["sent"]                       # noqa: E731
                n = sum(p["sent"] for p in P)
                say("    %-13s %d: every flip there is, 64 feeds a flipper: left back %.0f%%, straight %.1f%%, under 150 ms %.1f%%; right %.0f%%, %.1f%%, %.1f%%." % (
                    (name, r) + tuple(pc(sw[f], k) for f in ("left", "right") for k in (0, 1, 3))))
                say("         in scripted play, %d strokes: %.0f%%, %.1f%%, %.1f%%; %d of %d balls lost came so. Straight down, mostly off: %s" % (
                    (n,) + tuple(100.0 * sum(p["back"][k] for p in P) / n for k in (0, 1, 3)) + (
                        sum(p["lostup"] for p in P), sum(p["lost"] for p in P), up_off(P))))
                if t == K:
                    bad += sum(pc(sw[f], 1) > SENT_MAX[f][0] or pc(sw[f], 3) > SENT_MAX[f][1] for f in ("left", "right"))
    return bad


def up_off(P):
    got = {}
    for p in P:
        for k, v in p["off"].items():
            got[k] = got.get(k, 0) + v[1]
    return ", ".join("%s %d" % kv for kv in sorted(got.items(), key=lambda kv: -kv[1])[:6])


# ---------------------------------------------------------------- main --
def heat(C):
    tot = C["play"]
    say("  where the ball is, % of play (and of it with nothing touched for over 1.5 s), by 50 lines and 80 columns:")
    for r in range(12):
        say("   %3d  " % (r * 50) + "  ".join("%4.1f (%3.1f)" % (100 * C["map"].get((r, c), 0) / tot,
                                              100 * C["qmap"].get((r, c), 0) / tot) for c in range(4)))


def main(what):
    fail = 0
    every = not what
    say("640K: checks on the reference model (ksim.py). Scripted play: ksim's Auto, which flips when the ball is over a")
    say("flipper and knows nothing of shots; on the bus it goes for the lit slot 60 times in 100 (a middling player).")
    if every or "space" in what:
        say("")
        fail += space()
    if every or "play" in what:
        say("\n(b) PLAY AT 140 A SECOND")
        C = play(120)
        report_play(C)
        heat(C)
        say("\n    a player who drops anywhere (the lit slot 20 times in 100):")
        report_play(play(48, 20))
        say("")
        report_eh()
    if every or "hard" in what:
        say("\n(a) THE HARD COUNTS: a ball in play still for 5 seconds; a step that ends inside a wall; a ball where the")
        say("    bus cannot reach. Each must be 0.")
        for rate, games, first in ((140, 400, 1001), (120, 240, 2001), (100, 240, 3001)):
            C = play(games, 60, rate, first=first)
            h = C["hard"]
            fail += sum(h.values())
            say("    %d a second: STUCK %d  TUNNEL %d  ESCAPE %d in %.1f hours of play (%d games); median ball %.0f s; pinched "
                "steps %d" % (rate, h["stuck"], h["tunnel"], h["escape"], C["play"] / rate / 3600, games, q(C["balls"], .5), C["reverts"]))
            for w in C["bad"][:6]:
                say("      game %d: %s at step %d, x %.1f line %.1f" % w)
    if every or "shots" in what:
        say("\n(c) CRADLES: a ball put on a held flipper lies there still (units along it from the hub, and above it)")
        for rate in (140, 120, 100):
            r = [cradle(i, 4.0, rate) for i in range(4)]
            fail += sum(not x[0] for x in r)
            say("    %d a second: %s" % (rate, "; ".join("%s %s (%.0f, %.0f)" % (FN[i], "rests" if x[0] else "DOES NOT REST", *x[2])
                                                        for i, x in enumerate(r))))
            say("      slow balls that come to a held flipper and stay: " + ", ".join("%s %d of %d" % c for c in catches(rate)))
        say("")
        report_windows(shots_check())
    if every or "drop" in what:
        say("")
        fail += drop_check()
    if every or "up" in what:
        say("")
        fail += up_check()
    if every or "integers" in what:
        say("")
        integers_check()
    if every or "holds" in what:
        say("")
        fail += holds_check()
    if every or "pictures" in what:
        say("")
        pictures()
    say("\n%s" % ("ALL HARD CHECKS PASS" if not fail else "FAILED: %d" % fail))
    if every:
        with open(os.path.join(HERE, "kchecks.txt"), "w") as f:
            f.write("\n".join(OUT) + "\n")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
