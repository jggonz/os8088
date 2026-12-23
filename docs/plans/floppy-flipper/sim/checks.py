#!/usr/bin/env python3
"""Proof by simulation: nobody can play the model on the host, so it is run.

    python3 docs/plans/floppy-flipper/sim/checks.py            # everything, a minute or two
    python3 docs/plans/floppy-flipper/sim/checks.py --quick    # fewer balls

Writes sim/checks.txt (the figures) and sim/check-*.png (trajectories drawn
over the art at the tube's true shape), and exits 1 if a hard check fails:

  (a) scripted launches and drops, plotted
  (b) an autoplayer (it flips when the ball comes into a zone over a flipper,
      with the zone's depth varied so that shots spread) for many balls:
      how often each shot in the brief's table is reached, how long a ball
      lasts, and three counts that must be ZERO:
        STUCK   a ball in play that has not moved 4 units in 5 seconds
        TUNNEL  a step that ended with the ball's centre inside a solid cell
                (a wall is 16 units thick once grown by the ball and a step
                is under 8, so a ball cannot pass one without ending a step
                inside it; chords cut through rounded corners are counted
                apart, with the longest)
        ESCAPE  a ball outside the cells a flood fill can reach from the
                plunger lane
  (c) a ball cradled on a raised flipper rests there; and timed flips from a
      cradle reach the ramp and both orbits, and timed flips of the upper
      flipper reach the HORIZON targets
  (d) the same autoplayer on a 4 x 4 map, for the cell-size verdict
  (e) a sanity run at 120 and at 100 steps a second (CGA, Hercules)
  (g) the timing window of each main shot from the cradle technique
  (h) how fast a hard flip is, and how fast an orbit lane hands a ball over
  (f) how hard each shot is: over a spread of ways a ball reaches a flipper,
      a flip at every step it is over the flipper; the fraction that make
      the shot, and the timing window
  (n) the plunger: for EVERY length of pull, at 140, 120 and 100 steps a
      second (and the page's trial rate, 70), the ball's flight. HARD: each
      notch of the pull sends it to its own place (the right, the middle and
      the left top lane, then round the arch to the left orbit lane); each of
      a notch's four places does so by a path of its own, none of them a
      dawdle or a near miss; the flight is the same whatever the ball was
      doing when the key went down; the speeds rise across the whole pull;
      no notch is shorter than 100 ms; and every launch is A FAIR START: by
      itself, before the ball has left the top, it goes down its own lane, at
      most once more back through it and into no other (a few may do "a bit"
      more: three entries, two lanes), scores at most half a skill shot,
      never completes the three lanes, steps the bonus multiplier once at
      most whatever was lit and however the lights are moved, and makes the
      skill shot when its lane is the wanted one and never otherwise
  (o) the ball save: one a ball. HARD: with nobody at the flippers every
      game ends, each ball saved once at most; plunging for the skill shot
      and draining cannot be repeated; a ball that falls back to the plunger
      spends no save; the ball after a lock has one; the clock stands in a hold
  (p) the Singularity: each of the three probes, let go from its locked place
      at 140, 120, 100 and 70 steps a second. HARD: it falls onto its own
      flipper, mid-way along it, a second or more later, meeting nothing on
      the way; whatever the flippers are doing meanwhile it touches one
      before it can reach the drain, the hole or a wormhole; the flipper held
      up catches it; and a flip made in a seventh of a second or more sends
      it back up the table. Then the rule: the finale staged and played by
      the autoplayer - three probes, the ball's number and its save as they
      were, no mode, no save, no lock lit in it, and its total what the score
      gained

    python3 docs/plans/floppy-flipper/sim/checks.py --finale      # (p) alone, half a minute
    python3 docs/plans/floppy-flipper/sim/checks.py --plunger [RATE ...]
        looks for the plunger's sixteen launch speeds a rate again and prints
        the table for ffsim.PL_FOUND (plunger_find says how they are chosen).
        Needed after any change to the walls above line 150: (n) fails until
        they are right

The JavaScript port has its own check: make_trace.py, then node trace_check.js.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ffsim  # noqa: E402
import fftable  # noqa: E402
from ffsim import (K_LEFT, K_NL, K_NR, K_NU, K_PLUNGE, K_RIGHT, ST_DRAINED, ST_OVER, ST_PLAY, Sim)  # noqa: E402

ASPECT = 1.2
SX, SY = 2.0, 2.4
OUT = []


def say(s=""):
    print(s)
    OUT.append(s)


# ----------------------------------------------------------------- drawing --
_PLATE = None


def plate_rgb():
    global _PLATE
    if _PLATE is None:
        z = np.load(os.path.join(HERE, "eh.plate.npz"), allow_pickle=True)
        rgb = z["pal"][z["plate"]].astype(np.float32) * 0.5
        rows = np.minimum((np.arange(int(600 * SY)) / SY).astype(int), 599)
        _PLATE = np.repeat(rgb[rows], int(SX), 1).astype(np.uint8)
    return _PLATE


def plot(paths, name, marks=(), title=None):
    """paths: [(colour, [(x8, y8, level), ...]), ...] in the sim's 8.8 units."""
    img = Image.fromarray(plate_rgb().copy())
    d = ImageDraw.Draw(img)
    for col, pts in paths:
        seg = []
        last = None
        for x, y, lv in pts:
            p = (x / 256.0 * SX, y / 256.0 / ASPECT * SY)
            if last is not None and (abs(p[0] - last[0]) > 40 or abs(p[1] - last[1]) > 40):
                if len(seg) > 1:
                    d.line(seg, fill=col, width=1)
                seg = []
            seg.append(p)
            last = p
        if len(seg) > 1:
            d.line(seg, fill=col, width=1)
        for i in range(0, len(pts), 35):                 # a dot every quarter second
            x, y, lv = pts[i]
            p = (x / 256.0 * SX, y / 256.0 / ASPECT * SY)
            c = (255, 255, 255) if lv == 0 else (200, 120, 255)
            d.ellipse([p[0] - 1.5, p[1] - 1.5, p[0] + 1.5, p[1] + 1.5], fill=c)
    for (x, y, text) in marks:
        d.text((x * SX, y * SY), text, fill=(255, 255, 0))
    if title:
        d.text((6, 4), title, fill=(255, 255, 255))
    path = os.path.join(HERE, name)
    img.save(path, optimize=True)
    return path


# -------------------------------------------------------------- utilities --
def new_sim(cell=(2, 2), K=None, table=None):
    t = table or (fftable.load() if cell == (2, 2) else fftable.in_memory(cell))
    return Sim(t, K or ffsim.build_constants(140))


def place(S, x, line, vx=0.0, vy=0.0, level=0):
    """Put a ball in play at a world position (pixels, lines)."""
    S.step(0)                                            # the serve
    S.x, S.y = int(x * 256), int(line * ASPECT * 256)
    S.vx, S.vy = int(vx * 256), int(vy * 256)
    S.level = level
    S.state = ST_PLAY
    S.gate = 0
    S.reg = S.region(S.x, S.y)
    S.save_t = 0
    assert S.cell(level, S.x, S.y) == 0, ("placed in a wall", x, line)


def reach_mask(S):
    """Cells a ball's centre can be in: a flood fill of level 0 from the
    plunger lane with every patch out of the way."""
    cols, rows = S.COLS, S.ROWS
    free = np.frombuffer(S.MAP0, np.uint8).reshape(rows, cols) == 0
    seen = np.zeros_like(free)
    P = S.T["plunger"]
    cx, cy = P["x"] >> S.CSH, S.line(P["rest_y"] - 1024) >> {7: 1, 8: 2}[S.RSH]
    stack = [(cy, cx)]
    seen[cy, cx] = True
    while stack:
        r, c = stack.pop()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < rows and 0 <= cc < cols and free[rr, cc] and not seen[rr, cc]:
                seen[rr, cc] = True
                stack.append((rr, cc))
    return seen


class Watch:
    """The three hard counts, kept step by step."""

    def __init__(self, S):
        self.S = S
        self.reach = reach_mask(S)
        self.stuck = self.tunnel = self.escape = 0
        self.clips = 0
        self.clip_max = 0.0
        self.where = []
        self.anchor = None
        self.anchor_t = 0
        self.prev = None
        self.hits = 0

    def step(self, keys):
        S = self.S
        before = (S.x, S.y, S.level, S.state, S.vx, S.vy)
        S.step(keys)
        if S.state != ST_PLAY or before[3] != ST_PLAY:
            self.anchor = None
            return
        # ESCAPE / ending inside a solid cell
        cx = S.x >> S.CSH
        row = (((S.y >> 2) * 54613) >> 16) >> S.RSH
        if not (0 <= cx < S.COLS and 0 <= row < S.ROWS):
            self.escape += 1
            self.where.append(("escape", S.t, S.x / 256, S.y / 256 / ASPECT))
        elif S.cell(S.level, S.x, S.y):
            self.tunnel += 1
            self.where.append(("inside", S.t, S.x / 256, S.y / 256 / ASPECT))
        elif S.level == 0 and not self.reach[row, cx]:
            self.escape += 1
            self.where.append(("escape", S.t, S.x / 256, S.y / 256 / ASPECT))
        # CLIP: solid along the way with no collision seen. A wall is 16 units thick once
        # grown and a step is under 8, so this can only be the chord of a rounded corner;
        # the longest chord is kept, as a measure of how much corner a ball can cut
        if before[2] == S.level:
            dx, dy = S.x - before[0], S.y - before[1]
            n = max(abs(dx), abs(dy)) // 64 + 1          # samples a quarter unit apart
            if n < 200:                                  # not a teleport
                run = best = 0
                for i in range(1, n):
                    if S.cell(S.level, before[0] + dx * i // n, before[1] + dy * i // n):
                        run += 1
                        best = max(best, run)
                    else:
                        run = 0
                if best:
                    self.clips += 1
                    self.clip_max = max(self.clip_max, best / 4.0)
        # STUCK
        held = (keys & (K_LEFT | K_RIGHT)) != 0
        at_plunger = S.reg == S.R["PLUNGER"]
        if self.anchor is None or held or at_plunger or \
                abs(S.x - self.anchor[0]) + abs(S.y - self.anchor[1]) > 4 * 256:
            self.anchor = (S.x, S.y)
            self.anchor_t = S.t
        elif S.t - self.anchor_t > 5 * S.K["RATE"]:
            self.stuck += 1
            self.where.append(("stuck", S.t, S.x / 256, S.y / 256 / ASPECT))
            self.anchor = None
            # a ball search, so the run goes on: knock it loose
            S.vx += 300 if (self.stuck & 1) else -300
            S.vy -= 500


# ------------------------------------------------------------- autoplayer --
class Auto:
    """Flip when the ball comes into a zone over a flipper. The zone's depth
    and the plunge change from a small generator, so shots spread."""

    def __init__(self, S, seed=1):
        self.S = S
        self.r = seed * 2654435761 & 0xFFFFFFFF
        self.hold = [0, 0, 0]
        self.rest = [0, 0, 0]
        self.thr = [self.rnd(6, 20) * 256 for _ in range(3)]
        self.plunge = self.rnd(8, S.K["PL_MAX"] + 8)      # any of the plunger's four notches
        self.ptime = 0

    def rnd(self, a, b):
        self.r = (self.r * 1103515245 + 12345) & 0x7FFFFFFF
        return a + (self.r >> 8) % (b - a + 1)

    def keys(self):
        S = self.S
        k = 0
        if S.state != ST_PLAY:
            self.ptime = 0
            return 0
        if S.reg == S.R["PLUNGER"] and S.gate:
            self.ptime += 1
            if self.ptime < 30 + self.plunge:
                if self.ptime > 30:
                    k |= K_PLUNGE
            elif self.ptime > 30 + self.plunge + 200:
                self.ptime = 0
                self.plunge = self.rnd(8, S.K["PL_MAX"] + 8)
        else:
            if self.ptime:
                self.plunge = self.rnd(8, S.K["PL_MAX"] + 8)
            self.ptime = 0
        for i in range(3):
            F = S.FL[i]
            if self.hold[i]:
                self.hold[i] -= 1
                k |= F["key"]
                if self.hold[i] == 0:
                    self.rest[i] = 12
                    self.thr[i] = self.rnd(4, 22) * 256
                continue
            if self.rest[i]:
                self.rest[i] -= 1
                continue
            rx, ry = S.x - F["px"], S.y - F["py"]
            if abs(rx) > 70 * 256 or abs(ry) > 70 * 256 or S.level:
                continue
            a = F["rest"] & 1023
            c, s = ffsim.COS[a], ffsim.SIN[a]
            u = (rx * c + ry * s) >> 14
            top = ((ry * c - rx * s) >> 14) * F["dir"]
            if 4 * 256 < u < F["len"] + 5 * 256 and 0 < top < F["rb"] + self.thr[i]:
                k |= F["key"]
                self.hold[i] = 28
        return k


SHOTS = ["left orbit (lane entered)", "right orbit (lane entered)", "left orbit complete", "right orbit complete",
         "ramp entered", "ramp complete", "ramp rolled back", "hole", "wormhole A", "wormhole B",
         "top lane 1", "top lane 2", "top lane 3", "bumper 1", "bumper 2", "bumper 3",
         "HORIZON H", "HORIZON O", "HORIZON R", "HORIZON I", "HORIZON Z", "HORIZON O2", "HORIZON N",
         "HORIZON complete", "stand-up 1", "stand-up 2", "stand-up 3", "stand-up 4", "sling L", "sling R",
         "spinner L spins", "spinner R spins", "moon", "upper flipper feed", "inlane L", "inlane R",
         "outlane L", "outlane R", "kickback", "lock", "mode start", "singularity", "drain", "ball saved"]


def tally(counts, ev):
    E = ffsim
    for e in ev:
        code, arg = e >> 8, e & 255
        k = None
        if code == E.EV_ORBIT:
            k = SHOTS[arg]
        elif code == E.EV_ORBIT_DONE:
            k = SHOTS[2 + arg]
        elif code == E.EV_RAMP_IN:
            k = "ramp entered"
        elif code == E.EV_RAMP_DONE:
            k = "ramp complete"
        elif code == E.EV_RAMP_BACK:
            k = "ramp rolled back"
        elif code == E.EV_HOLE:
            k = "hole"
        elif code == E.EV_WORM:
            k = "wormhole " + "AB"[arg]
        elif code == E.EV_TOPLANE:
            k = "top lane %d" % (arg + 1)
        elif code == E.EV_BUMPER:
            k = "bumper %d" % (arg + 1)
        elif code == E.EV_DROP:
            k = SHOTS[16 + arg]
        elif code == E.EV_HORIZON:
            k = "HORIZON complete"
        elif code == E.EV_STANDUP:
            k = "stand-up %d" % (arg + 1)
        elif code == E.EV_SLING:
            k = "sling " + "LR"[arg]
        elif code == E.EV_SPIN:
            k = "spinner %s spins" % "LR"[arg]
        elif code == E.EV_MOON:
            k = "moon"
        elif code == E.EV_FEED:
            k = "upper flipper feed"
        elif code == E.EV_INLANE:
            k = "inlane " + "LR"[arg]
        elif code == E.EV_OUTLANE:
            k = "outlane " + "LR"[arg]
        elif code == E.EV_KICKBACK:
            k = "kickback"
        elif code == E.EV_LOCK:
            k = "lock"
        elif code == E.EV_MODE:
            k = "mode start"
        elif code == E.EV_SINGULARITY:
            k = "singularity"
        elif code == E.EV_DRAIN:
            k = "drain"
        elif code == E.EV_SAVED:
            k = "ball saved"
        if k:
            counts[k] = counts.get(k, 0) + 1


def autoplay(games, cell=(2, 2), K=None, max_steps=140 * 600, table=None, trace_game=None):
    """Play whole games. Returns the figures."""
    counts = {}
    ball_times = []
    hard = dict(stuck=0, tunnel=0, escape=0, reverts=0, clips=0, clip_max=0.0, steps=0)
    where = []
    scores = []
    path = []
    vmax = 0
    for g in range(games):
        S = new_sim(cell, K, table)
        W = Watch(S)
        A = Auto(S, seed=g + 1)
        t_ball = None
        for _ in range(max_steps):
            k = A.keys()
            W.step(k)
            tally(counts, S.ev)
            for e in S.ev:
                code = e >> 8
                if code == ffsim.EV_LAUNCH:
                    t_ball = S.t
                elif code == ffsim.EV_DRAIN and t_ball is not None:
                    ball_times.append((S.t - t_ball) / S.K["RATE"])
                    t_ball = None
            if S.state == ST_PLAY:
                sp = max(abs(S.vx), abs(S.vy))
                vmax = max(vmax, sp)
                if g == trace_game:
                    path.append((S.x, S.y, S.level))
            if S.state == ST_OVER:
                break
        scores.append(S.score)
        hard["stuck"] += W.stuck
        hard["tunnel"] += W.tunnel
        hard["escape"] += W.escape
        hard["reverts"] += S.reverts
        hard["clips"] += W.clips
        hard["clip_max"] = max(hard["clip_max"], W.clip_max)
        hard["steps"] += S.t
        where += [(g,) + w for w in W.where]
    return dict(counts=counts, ball_times=ball_times, hard=hard, where=where, scores=scores, path=path, vmax=vmax)


def report_autoplay(R, label):
    bt = sorted(R["ball_times"])
    say("%s: %d games, %d balls drained" % (label, len(R["scores"]), len(bt)))
    if bt:
        say("  ball time, seconds: median %.1f, mean %.1f, shortest %.1f, longest %.1f; under 5 s: %d%%" % (
            bt[len(bt) // 2], sum(bt) / len(bt), bt[0], bt[-1], 100 * sum(1 for b in bt if b < 5) // len(bt)))
    say("  score: median %d, best %d" % (sorted(R["scores"])[len(R["scores"]) // 2], max(R["scores"])))
    say("  fastest axis speed seen: %.2f units a step" % (R["vmax"] / 256.0))
    say("  STUCK %d   TUNNEL %d   ESCAPE %d   in %d steps (%.0f minutes of play)" % (
        R["hard"]["stuck"], R["hard"]["tunnel"], R["hard"]["escape"], R["hard"]["steps"],
        R["hard"]["steps"] / 140.0 / 60))
    say("  steps that fell back to where they began (pinched): %d; steps whose straight path cut a rounded "
        "corner: %d, the longest chord %.2f units" % (R["hard"]["reverts"], R["hard"]["clips"], R["hard"]["clip_max"]))
    for w in R["where"][:12]:
        say("    game %d: %s at step %d, x %.1f line %.1f" % w)
    say("  reached:")
    for k in SHOTS:
        say("    %-28s %6d" % (k, R["counts"].get(k, 0)))


# ------------------------------------------------------------ (a) scripted --
def scripted():
    paths = []
    cols = [(255, 80, 80), (255, 200, 60), (120, 255, 120), (90, 200, 255), (255, 120, 255)]
    marks = []
    for i, hold in enumerate((3, 20, 60, 100, 150)):         # a tap, and one pull in each notch
        S = new_sim()
        keys = [0] * 30 + [K_PLUNGE] * hold + [0] * (140 * 8)
        pts = []
        for k in keys:
            S.step(k)
            if S.state == ST_PLAY:
                pts.append((S.x, S.y, S.level))
            elif pts and S.state == ST_DRAINED:
                break
        paths.append((cols[i], pts))
        marks.append((200, 8 + 10 * i, "plunger held %d steps" % hold))
    say("(a) wrote " + os.path.basename(plot(paths, "check-a-plunges.png", marks, "five plunges, no flipping")))
    paths = []
    for i, x in enumerate((60, 100, 150, 200, 240)):
        S = new_sim()
        place(S, x, 230, 0.0, 0.0)
        pts = []
        for _ in range(140 * 8):
            S.step(0)
            if S.state != ST_PLAY:
                break
            pts.append((S.x, S.y, S.level))
        paths.append((cols[i], pts))
    say("(a) wrote " + os.path.basename(plot(paths, "check-a-drops.png", (), "five balls dropped at line 230, no flipping")))


# ------------------------------------------------------ (n) the plunger --
PL_WANT = ["top lane 3", "top lane 2", "top lane 1", "left orbit lane"]
# what a launch must be to be one of a notch's (times in steps at 140 a second, scaled to the rate)
PL_LANE_T = 40            # a ball that has entered a top lane is through it, downward, within this (286 ms)
PL_TOP_T = 190            # from the plunger's gate to a top lane within this (1.36 s): no rattling about first
PL_ORBIT_T = 260          # from the gate round the arch to line 200 of the left orbit lane within this (1.86 s)
PL_APART = 8.0            # two flights are DIFFERENT PATHS when one of them goes somewhere the other never
                          # comes within this many units of (a ball is 16 across)
# A FAIR START (the owner, 2026-12-22: "A few too many of the plunger positions end up getting massive bonus
# counts from the top lights ... it means the 'best shot' is that one, regardless of what is actually 'lit'").
# A launch is followed, hands off, until the ball has LEFT THE TOP - its centre under line PL_OFF_LINE, which is
# under the lowest bumper - and by itself it may do no more than this on the way:
PL_OFF_LINE = 135         # the lowest bumper's foot is line 119 and a ball is 7 lines up and down
PL_OFF_T = 840            # ... and it has left within this of the gate shutting (6 s): the tally is the whole of it
PL_ENTRIES = 2            # top-lane entries: its own lane, and at most once more back through it off the bumper
                          # below - and NO other lane, so it lights one lamp, cannot complete the three by itself
                          # and cannot make a skill shot it was not aimed at. (The orbit's notch: none.)
PL_POINTS = 2500          # what it scores by itself, the skill shot aside: half a skill shot's 5,000
# "A bit is ok": where a notch cannot have four different paths from launches like that, a place may be one
# that does A BIT more - never more than this, and never more than PL_BIT_MOST of a rate's sixteen:
PL_BIT_ENTRIES = 3        # three entries in all (two cannot complete a second set whatever was lit before)
PL_BIT_LANES = 2          # ... in two lanes at most: it still cannot complete the three by itself
PL_BIT_MOST = 4


def plunge_flight(S, secs=10, keys=None):
    """Follow a ball just let go, to where it goes: the first top lane it
    enters, or the left orbit lane if it comes round the arch and down it
    first, or `back` if it lies in the plunger lane again without having left
    it. -> dict(dest, skill, t: steps from the release to there, gate: steps to
    the plunger's gate shutting, entry: (x, line, vx, vy) there, lane: for a top
    lane (`down` or `up`: the way the ball left it, steps it spent in it),
    hits: contacts on the way from the gate, path: where the ball was each
    step from the gate to there (and through the lane), true units, top: what
    the ball did by itself before it left the top of the table - dict(lanes:
    the top lanes it entered, in order (0 the left), sets: times it completed
    the three, bumps, pts: what it scored, a skill shot aside, left: steps from
    the gate to its centre passing under line PL_OFF_LINE, None if it had not
    by PL_OFF_T, skill: skill shots made) - None for a ball that came `back`).
    The keys are up, or keys(i) at step i."""
    K, R = S.K, S.R
    f = dict(dest=None, skill=False, t=0, gate=None, entry=None, lane=None, hits=0, path=[], top=None)
    lvx, lvy, hit_at = S.vx, S.vy, -9
    there = False                                        # the flight to its destination is known
    top = dict(lanes=[], sets=0, bumps=0, pts=0, left=None, skill=0)
    s0 = S.score
    off = int(PL_OFF_T * K["RATE"] / 140.0)
    for i in range(1, int(secs * K["RATE"]) + 1):
        S.step(keys(i) if keys else 0)
        ln = S.line(S.y)
        for e in S.ev:
            if e >> 8 == ffsim.EV_LAUNCH:
                f["gate"] = i
            elif e >> 8 == ffsim.EV_TOPLANE:
                top["lanes"].append(e & 255)
                if f["dest"] is None:
                    f["dest"] = "top lane %d" % ((e & 255) + 1)
            elif e >> 8 == ffsim.EV_SKILL:
                top["skill"] += 1
                if not there:
                    f["skill"] = True
            elif e >> 8 == ffsim.EV_LANES:
                top["sets"] += 1
            elif e >> 8 == ffsim.EV_BUMPER:
                top["bumps"] += 1
        if not there:
            if f["gate"] is not None and f["lane"] is None:
                f["path"].append((S.x / 256.0, S.y / 256.0))
                if f["entry"] is None and abs(S.vx - lvx) + abs(S.vy - lvy) > 8 * K["G"] + 8 + (abs(lvx) + abs(lvy)) // 128:
                    if i - hit_at > 3:
                        f["hits"] += 1
                    hit_at = i
            lvx, lvy = S.vx, S.vy
            if f["dest"] is None and not S.gate and S.reg == R["ORBIT_L"] and S.vy > 0 and ln > 200:
                f["dest"] = "left orbit lane"
            if f["dest"] is None and S.gate and i > 30 and S.vy == 0 and S.y > S.T["plunger"]["rest_y"] - K["PL_REST"]:
                f["dest"] = "back"
            if f["dest"] and f["entry"] is None:
                f["t"], f["entry"] = i, (S.x >> 8, ln, S.vx, S.vy)
                if not f["dest"].startswith("top"):
                    if f["dest"] == "back":
                        return f
                    there = True
            if f["entry"] is not None and not there and S.reg != R["TOPLANE1"] + int(f["dest"][-1]) - 1:
                f["lane"] = ("down" if ln > 45 else "up", i - f["t"])
                there = True
        if there:                                        # ... and on, until it has left the top
            f["top"] = top
            top["pts"] = S.score - s0 - 5000 * top["skill"]
            if ln > PL_OFF_LINE and S.reg != R["PLUNGER"]:
                top["left"] = i - f["gate"]
                return f
            if i - f["gate"] > off:
                return f
    f["dest"] = f["dest"] or "nothing in %d s" % secs
    return f


def plunge_dest(S, secs=10):
    f = plunge_flight(S, secs)
    return f["dest"], f["skill"]


def flight_fault(f, K, bit=False):
    """Why a flight is not fit to be a notch's launch ('' if it is). `bit`: by
    the limits of a launch that does a bit more at the top (PL_BIT_*)."""
    k = K["RATE"] / 140.0
    if f["dest"] not in PL_WANT or f["gate"] is None:
        return "goes to %s" % f["dest"]
    air = f["t"] - f["gate"]
    if f["dest"].startswith("top"):
        if f["lane"] is None or f["lane"][0] != "down":
            return "does not go down through the lane"
        if f["lane"][1] > PL_LANE_T * k:
            return "only just makes the lane (%d ms in it)" % (1000 * f["lane"][1] / K["RATE"])
        if air > PL_TOP_T * k:
            return "dawdles (%d ms from the gate to the lane)" % (1000 * air / K["RATE"])
    elif air > PL_ORBIT_T * k:
        return "dawdles (%d ms from the gate to the orbit lane)" % (1000 * air / K["RATE"])
    return top_fault(f, K, bit)


def top_fault(f, K, bit=False):
    """Why a launch is not a FAIR START ('' if it is): what the ball collects by
    itself before it has left the top (PL_OFF_LINE, PL_OFF_T, PL_ENTRIES,
    PL_POINTS; with `bit`, PL_BIT_ENTRIES and PL_BIT_LANES for PL_ENTRIES)."""
    top = f["top"]
    own = int(f["dest"][-1]) - 1 if f["dest"].startswith("top") else None
    if top is None or top["left"] is None:
        return "is still at the top %.0f s after the gate" % (PL_OFF_T / 140.0)
    lanes = top["lanes"]
    seen = " ".join(str(a + 1) for a in lanes)
    if own is None and lanes:
        return "goes into a top lane as well (%s)" % seen
    if bit:
        if len(lanes) > PL_BIT_ENTRIES:
            return "rattles: %d top-lane entries (%s)" % (len(lanes), seen)
        if len(set(lanes)) > PL_BIT_LANES:
            return "goes through all three top lanes (%s)" % seen
    else:
        if [a for a in lanes if a != own]:
            return "goes into another top lane as well (%s)" % seen
        if len(lanes) > PL_ENTRIES:
            return "enters its lane %d times" % len(lanes)
    if top["sets"]:
        return "completes the top lanes by itself"
    if top["pts"] > PL_POINTS:
        return "collects %d points by itself" % top["pts"]
    return ""


def top_words(f, K):
    """What a launch did by itself before it left the top, in a few words."""
    top = f["top"]
    if top is None:
        return "-"
    return "at the top: lanes %s, %d bumper%s, %d points, gone in %s%s" % (
        " ".join(str(a + 1) for a in top["lanes"]) or "none", top["bumps"], "" if top["bumps"] == 1 else "s", top["pts"],
        ("%.1f s" % (top["left"] / float(K["RATE"]))) if top["left"] else "NOT %.0f s" % (PL_OFF_T / 140.0),
        ", %d SET%s" % (top["sets"], "" if top["sets"] == 1 else "S") if top["sets"] else "")


def dense(path, gap=3.0):
    """A path's points with more between them, so that none is over `gap` from the next."""
    out = [path[0]]
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        n = int(max(abs(bx - ax), abs(by - ay)) / gap) + 1
        out += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(1, n + 1)]
    return np.array(out, np.float32)


def paths_apart(a, b):
    """How far apart two paths get: the furthest any point of one is from the
    whole of the other (true units). Timing is not in it: the same line run
    faster is the same path."""
    d = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    return float(max(d.min(1).max(), d.min(0).max()))


def launch_at(K, v, table=None):
    """The flight of a launch at speed v, whatever the notch."""
    K2 = dict(K)
    K2["PL_V"] = [v] * 16
    S = new_sim(K=K2, table=table)
    S.step(0)
    S.step(K_PLUNGE)
    return plunge_flight(S)


def plunger_rows(rate, table=None, K=None):
    """The flight for every length of pull, from two beginnings: the key down
    from the very step the ball is served (the charge then counts from the
    moment the ball lies still enough), and the key down once the ball has
    come to rest. -> (K, [flight a charge, flight a charge])."""
    K = K or ffsim.build_constants(rate)
    out = []
    for pre in (0, 70):
        row = []
        for charge in range(1, K["PL_MAX"] + 9):
            S = new_sim(K=K, table=table)
            S.step(0)                                    # the serve
            for _ in range(pre):
                S.step(0)
            n = 0
            while S.charge < min(charge, K["PL_MAX"]) and n < 10 * rate:
                S.step(K_PLUNGE)
                n += 1
            for _ in range(charge - K["PL_MAX"]):        # held against the stop
                S.step(K_PLUNGE)
            row.append(plunge_flight(S))
        out.append(row)
    return K, out


def launch_place(K, i, lanes=0, want=None, taps=0, table=None):
    """Place i of the pull (0..15), let go with the ball at rest, and followed out
    of the top: with the top lanes' lights `lanes` to begin with, the skill
    shot wanting lane `want`, and - `taps` - a flipper pressed every `taps`
    steps, the left and the right in turn (which moves the lights)."""
    S = new_sim(K=K, table=table)
    S.step(0)
    for _ in range(70):
        S.step(0)
    S.lanes = lanes
    if want is not None:
        S.skill_lane = want
    n = 0
    while S.charge < i * K["PL_SUB"] + 1 and n < 10 * K["RATE"]:
        S.step(K_PLUNGE)
        n += 1
    keys = (lambda t: (K_LEFT if (t // taps) & 1 else K_RIGHT) if t % taps < taps // 2 else 0) if taps else None
    return plunge_flight(S, keys=keys)


def plot_places(K, fl, name):
    """The sixteen flights of a rate, a panel a notch, on the top of the table (x3 by x3.6)."""
    z = np.load(os.path.join(HERE, "eh.plate.npz"), allow_pickle=True)
    rgb = Image.fromarray((z["pal"][z["plate"]].astype(np.float32) * 0.62).astype(np.uint8))
    sx, sy = 3, 3.6
    cols = [(255, 80, 80), (255, 220, 60), (90, 255, 120), (90, 200, 255)]
    panels = []
    for n in range(4):
        h = 150 if n < 3 else 260
        im = rgb.crop((0, 0, 320, h)).resize((int(320 * sx), int(h * sy)), Image.NEAREST)
        d = ImageDraw.Draw(im)
        d.text((6, 4), "%d steps a second, notch %d: %s" % (K["RATE"], n, PL_WANT[n]), fill=(255, 255, 255))
        for j in range(4):
            f = fl[4 * n + j]
            if len(f["path"]) > 1:
                d.line([(x * sx, y / ASPECT * sy) for x, y in f["path"]], fill=cols[j], width=2)
            d.text((6, 16 + 12 * j), "place %d: speed %d, %d ms from the key's release" % (
                j, K["PL_V"][4 * n + j], 1000 * f["t"] / K["RATE"]), fill=cols[j])
        panels.append(im)
    w0, h0 = panels[0].size
    sheet = Image.new("RGB", (2 * w0 + 8, h0 + panels[3].size[1] + 8), (0, 0, 0))
    for im, at in zip(panels, ((0, 0), (w0 + 8, 0), (0, h0 + 8), (w0 + 8, h0 + 8))):
        sheet.paste(im, at)
    path = os.path.join(HERE, name)
    sheet.save(path, optimize=True)
    return path


def flight_key(f):
    """What a flight IS, from the launch on: not how long after the key's release the launch came."""
    top = f["top"] or {}
    return (f["dest"], f["t"] - (f["gate"] or 0), f["entry"], f["lane"], f["hits"],
            tuple(top.get("lanes", ())), top.get("sets"), top.get("bumps"), top.get("pts"), top.get("left"))


def fair_start(rate, K, fl, bits, fail):
    """(n), the second half: A LAUNCH IS A FAIR START. What each of the sixteen
    collects by itself before the ball has left the top, HARD: see PL_OFF_LINE."""
    tops = [f["top"] or dict(lanes=[], sets=0, bumps=0, pts=0, left=None) for f in fl]
    own = [2 - (i >> 2) if i < 12 else None for i in range(16)]
    say("          A FAIR START. By itself, hands off and the lights dark, until the ball is under line %d: the sixteen enter" % PL_OFF_LINE)
    say("            top lanes %d times in all (%s), %d of them a lane the pull was not aimed at; they complete the three" % (
        sum(len(t["lanes"]) for t in tops), ", ".join("%d launches %d" % (sum(1 for t in tops if len(t["lanes"]) == k), k)
                                                      for k in sorted({len(t["lanes"]) for t in tops})),
        sum(1 for i, t in enumerate(tops) for a in t["lanes"] if a != own[i])))
    say("            %d times; the most one scores is %d (the skill shot is 5,000 more) and the longest stays %.1f s" % (
        sum(t["sets"] for t in tops), max(t["pts"] for t in tops), max((t["left"] or 0) for t in tops) / float(rate)))
    if bits:
        say("            %d of the sixteen do A BIT more than its own lane twice (place %s): the limit is %d" % (
            len(bits), ", ".join("%d/%d" % (i >> 2, i & 3) for i in bits), PL_BIT_MOST))
    if len(bits) > PL_BIT_MOST:
        fail.append("the plunger at %d steps a second: %d launches do more than a fair start's own lane" % (rate, len(bits)))
    if any(t["sets"] for t in tops):
        fail.append("the plunger at %d steps a second: a launch completes the top lanes by itself" % rate)
    # whatever was lit before, and with the lights moved under it: the multiplier is stepped once at most
    worst, stepped, n = 0, 0, 0
    for i in range(16):
        for lanes in range(7):                           # (all three lit does not last: they clear at once)
            f = launch_place(K, i, lanes=lanes)
            n += 1
            stepped += 1 if f["top"]["sets"] else 0
            worst = max(worst, f["top"]["sets"])
            if flight_key(f)[:6] != flight_key(fl[i])[:6]:
                fail.append("the plunger at %d steps a second: place %d flies otherwise with lanes lit" % (rate, i))
    tapped = 0
    for i in range(16):
        for taps in (tim_steps(rate, 40), tim_steps(rate, 26)):
            for lanes in (0, 3, 5, 6):
                f = launch_place(K, i, lanes=lanes, taps=taps)
                tapped = max(tapped, f["top"]["sets"])
                if flight_key(f)[:6] != flight_key(fl[i])[:6]:
                    fail.append("the plunger at %d steps a second: place %d flies otherwise with the flippers tapped" % (rate, i))
    say("            with the lights in each of their seven states to begin with: %d of the %d launches step the multiplier, none more than %s;" % (
        stepped, n, "once" if worst <= 1 else "%d TIMES" % worst))
    say("            and with a flipper tapped every 290 or 190 ms to move the lights under the ball, none more than %s" % (
        "once" if tapped <= 1 else "%d TIMES" % tapped))
    if worst > 1 or tapped > 1:
        fail.append("the plunger at %d steps a second: a launch steps the bonus multiplier more than once" % rate)
    # the skill shot is the lane the pull was aimed at, and no other
    made, stray, low, high = 0, [], None, 0
    for i in range(16):
        for want in range(3):
            f = launch_place(K, i, want=want)
            got = f["top"]["skill"]
            total = f["top"]["pts"] + 5000 * got
            if want == own[i]:
                made += 1 if got == 1 else 0
                low = total if low is None else min(low, total)
            else:
                high = max(high, total)
                if got:
                    stray.append("%d/%d for lane %d" % (i >> 2, i & 3, want + 1))
    say("            the skill shot: made by %d of the 12 places aimed at the wanted lane, and by %s of the 36 that are not;" % (
        made, ("%d (%s)" % (len(stray), ", ".join(stray))) if stray else "none"))
    say("            the least a launch aimed at the wanted lane scores is %d, the most one that is not %d" % (low or 0, high))
    if made != 12:
        fail.append("the plunger at %d steps a second: the skill shot is made from %d of 12 places" % (rate, made))
    if stray:
        fail.append("the plunger at %d steps a second: a pull makes a skill shot it was not aimed at (%s)" % (rate, ", ".join(stray)))
    if low is None or low <= 2 * high:
        fail.append("the plunger at %d steps a second: a launch not aimed at the wanted lane scores %d, the least aimed one %d" % (rate, high, low or 0))


def tim_steps(rate, x):
    """x steps at 140 a second, at `rate`."""
    return max(2, int(round(x * rate / 140.0)))


def plunger_check(fail):
    say("(n) THE PLUNGER: a pull is four NOTCHES of four PLACES, and the place the pull has reached when the key is")
    say("    let go picks the launch (ffsim: PL_SUB, PL_V). A notch is a destination - the first top lane the ball")
    say("    enters, or the left orbit lane if it rounds the arch and comes down it - and a place in the notch is")
    say("    another way there. EVERY length of pull is launched, from two beginnings (the key down from the serve,")
    say("    and the key down with the ball at rest). Per place: the pull that picks it, the speed, where the ball")
    say("    goes, how long the flight is from the key's release, where it comes into the lane (x; > moving right,")
    say("    < moving left) or how fast it passes line 200 of the orbit lane, how many things it touches after the")
    say("    gate, and how far its path gets from the nearest other path of its notch (units; a ball is 16 across).")
    for rate in (140, 120, 100, 70):                     # the three cards' rates, and the page's trial rate
        K, rows = plunger_rows(rate)
        sub, ms = K["PL_SUB"], 1000.0 * K["PL_STEP"] / rate
        say("      %d steps a second: a place is %d steps (%.0f ms), a notch %d (%.0f ms), a full pull %d (%.2f s)" % (
            rate, sub, 1000.0 * sub / rate, K["PL_STEP"], ms, K["PL_MAX"], K["PL_MAX"] / float(rate)))
        place = lambda c: min(15, c // sub)              # (c: the charge less one; past PL_MAX it is the last place)
        for which, row in zip(("key down from the serve", "key down with the ball at rest"), rows):
            bad = [c + 1 for c, f in enumerate(row) if f["dest"] != PL_WANT[place(c) >> 2]]
            if bad:
                say("          WRONG, %s: pulls of %s steps do not go where their notch sends them" % (which, compact(bad)))
                fail.append("the plunger at %d steps a second: %d pulls do not go where their notch sends them" % (rate, len(bad)))
            odd = [c + 1 for c, f in enumerate(row) if flight_key(f) != flight_key(row[place(c) * sub])]
            if odd:
                say("          WRONG, %s: pulls of %s steps do not make their place's flight" % (which, compact(odd)))
                fail.append("the plunger at %d steps a second: a place has more than one flight" % rate)
        differ = [c + 1 for c, (a, b) in enumerate(zip(*rows)) if flight_key(a) != flight_key(b)]
        if differ:
            say("          WRONG: pulls of %s steps fly otherwise with the key down from the serve than with the ball at rest" % compact(differ))
            fail.append("the plunger at %d steps a second: the flight turns on when the key went down" % rate)
        late = sorted({(c + 1, a["t"] - b["t"]) for c, (a, b) in enumerate(zip(*rows)) if a["t"] != b["t"] and flight_key(a) == flight_key(b)})
        if late:
            say("          (key down from the serve and let go after %s steps: the same flight, begun %s steps later - the served" % (
                compact([c for c, _ in late]), "/".join(str(d) for d in sorted({d for _, d in late}))))
            say("           ball is still dropping onto the plunger then, too fast for the model to let it go)")
        fl = [rows[1][i * sub] for i in range(16)]
        pts = [dense(f["path"]) if f["path"] else None for f in fl]
        V = K["PL_V"]
        bits = []
        for n in range(4):
            kinds = sorted(set(V[4 * n:4 * n + 4]))
            for j in range(4):
                i = 4 * n + j
                f = fl[i]
                others = [paths_apart(pts[i], pts[m]) for m in range(4 * n, 4 * n + 4) if V[m] != V[i] and pts[i] is not None and pts[m] is not None]
                e = f["entry"] or (0, 0, 0, 0)
                where = ("in at x %3d %s" % (e[0], ">" if e[2] > 0 else "<")) if f["dest"].startswith("top") else \
                    "%.1f units a step at line 200" % (e[3] / 256.0)
                say("          notch %d place %d  pull %3d-%3d steps (%4.0f-%4.0f ms)%s  speed %4d  %-15s  flight %4.0f ms  %s  touches %2d  apart %s  %s" % (
                    n, j, i * sub + 1, (i + 1) * sub, 1000.0 * i * sub / rate, 1000.0 * (i + 1) * sub / rate,
                    " and held at the stop" if i == 15 else "", V[i], f["dest"], 1000.0 * f["t"] / rate, where, f["hits"],
                    ("%4.1f" % min(others)) if others else "  - (the notch's only path)", top_words(f, K)))
                why = flight_fault(f, K)
                if why and flight_fault(f, K, bit=True):
                    why = flight_fault(f, K, bit=True)
                    say("              WRONG: this launch %s" % why)
                    fail.append("the plunger at %d steps a second: notch %d place %d %s" % (rate, n, j, why))
                elif why:
                    say("              (A BIT: this launch %s)" % why)
                    bits.append(i)
                if others and min(others) < PL_APART:
                    fail.append("the plunger at %d steps a second: notch %d has two speeds whose paths are %.1f units apart at most" % (rate, n, min(others)))
            if V[4 * n:4 * n + 4] != sorted(V[4 * n:4 * n + 4]):
                fail.append("the plunger at %d steps a second: notch %d's speeds do not rise with the pull" % (rate, n))
            if len(kinds) < 4:
                say("          (notch %d has %d paths, not 4)" % (n, len(kinds)))
        if rate != 70:
            say("          wrote " + os.path.basename(plot_places(K, fl, "check-n-plunger-%d.png" % rate)))
        say("          the speeds rise with the pull %s" % ("ACROSS THE WHOLE PULL: a longer pull is never a softer launch" if V == sorted(V)
            else "inside each notch, NOT from every notch to the next"))
        if V != sorted(V):
            fail.append("the plunger at %d steps a second: the speeds do not rise across the whole pull" % rate)
        if ms < 100:
            fail.append("a notch of the plunger is %.0f ms at %d steps a second" % (ms, rate))
        fair_start(rate, K, fl, bits, fail)
    # the skill shot is the notch: with each lane wanted in turn, every place of its notch makes it
    made = 0
    for lane in range(3):
        for j in range(4):
            S = new_sim()
            S.step(0)
            S.skill_lane = lane
            K = S.K
            for _ in range(K["PL_STEP"] * (2 - lane) + K["PL_SUB"] * j + K["PL_SUB"] // 2):
                S.step(K_PLUNGE)
            d, skill = plunge_dest(S)
            made += 1 if skill and d == "top lane %d" % (lane + 1) else 0
    say("    the skill shot: with each top lane wanted in turn, a pull let go in each place of that lane's notch makes it: %d of 12" % made)
    if made != 12:
        fail.append("the skill shot is made from %d of 12 places" % made)
    # a launch too weak for the lane comes back to the plunger, and can be plunged again
    K = ffsim.build_constants(140)
    K["PL_V"] = [K["PL_V"][0] * 2 // 3] + K["PL_V"][1:]
    S = new_sim(K=K)
    S.step(0)
    S.step(K_PLUNGE)
    d1, _ = plunge_dest(S)
    for _ in range(K["PL_MAX"]):
        S.step(K_PLUNGE)
    d2, _ = plunge_dest(S)
    say("    a launch too weak to leave the lane (two thirds of the first place's speed): %s; a full pull after it: %s" % (
        "the ball comes back to the plunger" if d1 == "back" else d1, d2))
    if d1 != "back" or d2 != PL_WANT[3]:
        fail.append("a weak launch does not come back to the plunger (%s, then %s)" % (d1, d2))


# ------------------------------------------------------ (o) the ball save --
def hands_off(rate, pull, secs=300, farm=False):
    """A whole game with nobody at the flippers: the plunger is pulled `pull`
    steps each time (or, with `farm`, to the middle of the notch of the lane
    the skill shot wants), and the ball is left to drain. -> (the sim, counts,
    [what each ball's drains did])."""
    K = ffsim.build_constants(rate)
    S = new_sim(K=K)
    n = 0
    c = dict(SERVE=0, LAUNCH=0, SAVED=0, BALL_END=0, SKILL=0)
    balls = [[]]
    while S.t < secs * rate and S.state != ST_OVER:
        k = 0
        if S.reg == S.R["PLUNGER"] and S.gate and S.state == ST_PLAY:
            n += 1
            want = (2 - S.skill_lane) * K["PL_STEP"] + K["PL_STEP"] // 2 if farm else pull
            if n <= want:
                k = K_PLUNGE
        else:
            n = 0
        S.step(k)
        for e in S.ev:
            name = ffsim.EV_NAMES[e >> 8][3:]
            if name in c:
                c[name] += 1
            if name == "SAVED":
                balls[-1].append("saved")
            elif name == "BALL_END":
                balls[-1].append("ended")
                balls.append([])
    return S, c, balls[:-1] if not balls[-1] else balls


def save_check(fail):
    say("(o) THE BALL SAVE: ONE A BALL. A ball that drains within SAVE_T steps of its launch (not counting the time")
    say("    the hole or a wormhole holds it) is served again - and the ball so served has no save, however it is")
    say("    launched. A ball served for any other reason (the next ball, or after a lock) has its save.")
    worst_t, worst_s, games, wrong = 0.0, 0, 0, []
    for rate in (140, 120, 100):
        K = ffsim.build_constants(rate)
        for i in range(16):
            S, c, balls = hands_off(rate, i * K["PL_SUB"] + K["PL_SUB"] // 2 + 1)
            games += 1
            worst_t = max(worst_t, S.t / float(rate))
            worst_s = max(worst_s, c["SERVE"])
            if S.state != ST_OVER or len(balls) != 3 or any(b not in (["ended"], ["saved", "ended"]) for b in balls):
                wrong.append("%d steps a second, place %d: %s" % (rate, i, balls))
    say("    nobody at the flippers, the plunger pulled to each of its 16 places, at 140, 120 and 100 steps a second:")
    say("      %d games, every one OVER (the longest %.0f s, at most %d serves), and every ball of every game either" % (games, worst_t, worst_s))
    say("      drained and ended, or drained, was saved ONCE, drained again and ended: %s" % ("yes" if not wrong else "NO"))
    for w in wrong[:6]:
        say("        WRONG: " + w)
    if wrong:
        fail.append("the ball save: %d hands-off games did not end with one save a ball at most" % len(wrong))
    say("    the skill shot cannot be farmed: plunging for the wanted lane every time and letting the ball drain,")
    for rate in (140, 120, 100):
        S, c, balls = hands_off(rate, 0, farm=True)
        say("      %d steps a second: the game is OVER after %.0f s with %d: %d serves, %d saves, %d skill shots (%.0f points a minute, for that one minute)" % (
            rate, S.t / float(rate), S.score, c["SERVE"], c["SAVED"], c["SKILL"], S.score * 60.0 * rate / S.t))
        if S.state != ST_OVER or c["SAVED"] > 3 or c["SKILL"] > 6 or c["SERVE"] > 6:
            fail.append("the ball save can be farmed at %d steps a second (%d saves, %d skill shots, over: %s)" % (
                rate, c["SAVED"], c["SKILL"], S.state == ST_OVER))
    # the save is spent by a drain, not by a launch: a ball that falls back to the plunger keeps it
    K = ffsim.build_constants(140)
    K["PL_V"] = [K["PL_V"][0] * 2 // 3] + K["PL_V"][1:]
    S = new_sim(K=K)
    S.step(0)
    S.step(K_PLUNGE)
    d1, _ = plunge_dest(S)
    back = (d1, S.save_t, S.saved)
    for _ in range(K["PL_MAX"]):
        S.step(K_PLUNGE)
    got = None
    for _ in range(140 * 8):
        S.step(0)
        if any(e >> 8 == ffsim.EV_LAUNCH for e in S.ev):
            got = S.save_t
            break
    ok1 = back == ("back", 0, 0) and got == K["SAVE_T"]
    say("    a weak launch that falls back to the plunger starts no save and spends none (the save's clock %d, the ball %s);" % (
        back[1], "not a saved one" if not back[2] else "MARKED SAVED"))
    say("      launched again it has its whole save (%s of %d steps): %s" % (got, K["SAVE_T"], "yes" if ok1 else "NO"))
    # a saved ball is served, launched and has none; the ball after a lock has one again
    K = ffsim.build_constants(140)
    pull = next(i * K["PL_SUB"] + K["PL_SUB"] // 2 + 1 for i in range(16)
                if hands_off(140, i * K["PL_SUB"] + K["PL_SUB"] // 2 + 1)[2][0] == ["saved", "ended"])
    S = new_sim()
    S.step(0)
    seen = []
    for _ in range(140 * 60):
        k = K_PLUNGE if (S.reg == S.R["PLUNGER"] and S.gate and S.state == ST_PLAY and S.charge < pull) else 0
        S.step(k)
        for e in S.ev:
            if e >> 8 == ffsim.EV_LAUNCH:
                seen.append(("launch", S.save_t, S.saved))
            elif e >> 8 == ffsim.EV_SAVED:
                seen.append(("saved", S.save_t, S.saved))
        if len(seen) >= 3:
            break
    ok2 = seen[:3] == [("launch", S.K["SAVE_T"], 0), ("saved", 0, 1), ("launch", 0, 1)]
    say("    a ball drained on purpose (a pull of %d steps, nobody at the flippers): launched with a save of %d steps; saved (its clock then %d); the ball served is" % (pull, seen[0][1], seen[1][1]))
    say("      launched with a save of %d: %s" % (seen[2][1], "yes" if ok2 else "NO %s" % seen))
    H = S.T["hole"]
    S.x, S.y, S.vx, S.vy, S.level, S.gate, S.state = H["x"], H["y"], 0, 0, 0, 0, ST_PLAY
    S.reg = S.region(S.x, S.y)
    S.cool_hole, S.lock_lit = 0, 1
    lock = after = None
    for _ in range(140 * 30):
        k = K_PLUNGE if (S.reg == S.R["PLUNGER"] and S.gate and S.state == ST_PLAY and S.charge < pull) else 0
        S.step(k)
        for e in S.ev:
            if e >> 8 == ffsim.EV_LOCK:
                lock = S.saved
            elif e >> 8 == ffsim.EV_LAUNCH and lock is not None:
                after = S.save_t
        if after is not None:
            break
    ok3 = lock == 0 and after == S.K["SAVE_T"]
    say("    that saved ball then locked: the ball served after the lock is launched with a save of %s steps: %s" % (after, "yes" if ok3 else "NO"))
    # the save's clock stands still while the table holds the ball
    S = new_sim()
    S.step(0)
    S.step(K_PLUNGE)
    for _ in range(140 * 8):
        S.step(0)
        if not S.gate:
            break
    for _ in range(100):
        S.step(0)
    H = S.T["hole"]
    S.x, S.y, S.vx, S.vy, S.level = H["x"], H["y"], 0, 0, 0
    S.reg = S.region(S.x, S.y)
    S.cool_hole = 0
    t0, held, clock = S.save_t, 0, []
    for _ in range(140 * 6):
        S.step(0)
        if S.state == ffsim.ST_HOLE:
            held += 1
            clock.append(S.save_t)
        elif held:
            break
    ok4 = held > 100 and len(set(clock)) == 1 and t0 - clock[0] <= 2
    say("    the hole held a ball for %d steps with %d steps of its save left, and gave it back with %d: %s" % (
        held, t0, clock[-1] if clock else -1, "yes" if ok4 else "NO"))
    if not (ok1 and ok2 and ok3 and ok4):
        fail.append("the ball save's rule (see (o))")


# ------------------------------------------------------ (p) the Singularity --
def stage_finale(S, **words):
    """The next step is the third lock's: the ball at the hole's mouth, two
    probes locked, the lock lit (tests/flipper stages the guest the same way)."""
    H = S.T["hole"]
    S.x, S.y, S.vx, S.vy, S.level, S.state, S.reg = H["x"], H["y"], 0, 0, 0, ST_PLAY, 0
    S.fside = [0, 0, 0]
    S.cool_hole, S.gate, S.locks, S.lock_lit = 0, 0, 2, 1
    for k, v in words.items():
        setattr(S, k, v)


def freed(rate, n):
    """A sim with probe n (1..3) let go on its last step, and [touches]: the
    flippers that have changed the ball's course since."""
    S = new_sim(K=ffsim.build_constants(rate))
    S.step(0)
    S.fin, S.gate = n, 0
    S.free_probe()
    S.ev = []
    touch, hit0 = [], S.flipper_hit

    def hit(i):
        was = (S.vx, S.vy)
        hit0(i)
        if (S.vx, S.vy) != was:
            touch.append(i)
    S.flipper_hit = hit
    return S, touch


def copy_sim(S):
    """A copy to try a stroke on, without the original's hooks."""
    import copy
    F = Sim.__new__(Sim)
    for k, v in S.__dict__.items():
        if k != "flipper_hit":
            F.__dict__[k] = v if k in ("T", "K", "MAP0", "MAP1", "REGS", "FL", "DROPS", "R", "NORMX", "NORMY") else copy.copy(v)
    return F


def finale_check(fail):
    say("(p) THE SINGULARITY: three probes let go one at a time from where they are locked. Each falls, nobody at the")
    say("    flippers, to the middle of a flipper; the table is what each does and what can be done with it.")
    say("      rate  probe  lands on     after     along it   held up      flips that send it back up")
    end = (ST_DRAINED, ffsim.ST_HOLE, ffsim.ST_WORM)
    bad = []
    for rate in (140, 120, 100, 70):
        for n in (1, 2, 3):
            S, touch = freed(rate, n)
            want = 1 if n == 1 else 0
            key = (K_LEFT, K_RIGHT)[want]
            t, evs = 0, []
            while not touch and S.state == ST_PLAY and t < 4 * rate:
                S.step(0)
                evs += [e for e in S.ev if e >> 8 != ffsim.EV_FLIP]
                t += 1
            at = touch[0] if touch else None
            u = flipper_uv(S, at, False)[0] if at is not None else -1
            S, touch = freed(rate, n)                    # the flipper held up: it stays in the cradle
            for _ in range(5 * rate):
                S.step(key)
            rest = S.state == ST_PLAY and max(abs(S.vx), abs(S.vy)) < 40
            S, touch = freed(rate, n)                    # a stroke begun at each step from just before it lands
            good = run = best = 0
            for k in range(t + 4 * rate):
                if S.state != ST_PLAY:
                    break
                if k > t - rate // 7:
                    F = copy_sim(S)
                    top = 999
                    for q in range(2 * rate):
                        F.step(key if q < rate // 4 else 0)
                        if F.state != ST_PLAY:
                            break
                        top = min(top, F.line(F.y))
                    run = run + 1 if top < 430 else 0
                    good += top < 430
                    best = max(best, run)
                S.step(0)
            ok = at == want and not evs and t >= rate and 12 < u < 30 and rest and good >= rate // 7
            say("      %4d  %5d  %-10s  %.2f s   %4.1f units  %-10s   %d ms, %d of them running%s" % (
                rate, n, "the right" if at else "the left" if at == 0 else "NOTHING", t / float(rate), u,
                "caught" if rest else "NOT caught", 1000 * good // rate, 1000 * best // rate, "" if ok else "   WRONG"))
            if not ok:
                bad.append("probe %d at %d" % (n, rate))
    # whatever the hands do on the way down, a flipper has the ball first
    rng = np.random.RandomState(94)
    tries = lost = 0
    for rate in (140, 120, 100, 70):
        for n in (1, 2, 3):
            for g in range(150):
                S, touch = freed(rate, n)
                k = g if g < 4 else 0                    # the first four: held, or not, all the way
                for t in range(3 * rate):
                    if g >= 4 and rng.randint(rate // 6) == 0:
                        k = rng.randint(4)
                    S.step(k)
                    if touch or S.state != ST_PLAY:
                        break
                tries += 1
                lost += not touch or S.state in end
    say("    %d falls with the flippers worked at random: %d reached the drain, the hole or a wormhole before a flipper" % (tries, lost))
    if lost:
        bad.append("%d falls missed the flippers" % lost)
    if bad:
        fail.append("the Singularity's probes: " + "; ".join(bad))
    # the rule itself
    wrong, sums = [], []
    for rate in (140, 120, 100):
        for seed in range(1, 5):
            S = new_sim(K=ffsim.build_constants(rate))
            A = Auto(S, seed=seed)
            for _ in range(5 * rate):
                S.step(A.keys())
            stage_finale(S, mode=1 + seed, mode_t=900, save_t=300, hole_lit=seed & 1, saved=1)
            ball, s0, was, lit = S.ball, S.score, 0, S.hole_lit
            seen, ends, t = [], 0, 0
            while t < 600 * rate:
                S.step(A.keys())
                t += 1
                for e in S.ev:
                    c, a = e >> 8, e & 255
                    if c == ffsim.EV_FINALE and a < 4:
                        seen.append(a)
                        if a and S.locks != 3 - a:
                            wrong.append("probe %d went and %d were left" % (a, S.locks))
                    ends += c == ffsim.EV_DRAIN or (c == ffsim.EV_HOLE and t > 1)
                    if c in (ffsim.EV_BALL_END, ffsim.EV_SAVED, ffsim.EV_MODE, ffsim.EV_HORIZON, ffsim.EV_LAUNCH) and S.fin:
                        wrong.append("%s inside it" % ffsim.EV_NAMES[c])
                if S.fin and (S.mode or S.save_t or S.lock_lit):
                    wrong.append("a mode, a save or a lock lit inside it")
                if S.fin == 4 and S.state == ST_DRAINED:
                    was = S.fin_v
                if t > 1 and not S.fin:
                    break
            sums.append(was)
            if seen != [1, 2, 3, 0] or ends != 3 or S.ball != ball or S.locks or not S.gate or S.saved \
                    or was != S.score - s0 or was < 105000 or S.hole_lit != lit:
                wrong.append("%d steps a second, game %d: %s" % (rate, seed, (seen, ends, S.ball, S.locks, was, S.score - s0)))
    sums.sort()
    say("    staged in the middle of a mode and played through by the autoplayer, %d times: three probes, then the" % len(sums))
    say("      total and the same ball at the plunger with its save: %s. Totals %d to %d, median %d" % (
        "yes" if not wrong else "NO", sums[0], sums[-1], sums[len(sums) // 2]))
    # a tilt ends the probe in play and nothing else; a key ends the total's stay
    S = new_sim(K=ffsim.build_constants(140))
    S.step(0)
    stage_finale(S)
    t0 = {}
    for t in range(140 * 60):
        k = 0
        if S.fin == 1 and S.state == ST_PLAY and S.t % 60 == 0 and not S.tilted:
            k = K_NU
        if S.fin == 4 and S.state == ST_DRAINED and "total" in t0 and S.t - t0["total"] > 290:
            k = K_LEFT
        S.step(k)
        for e in S.ev:
            c, a = e >> 8, e & 255
            if c == ffsim.EV_TILT:
                t0["tilt"] = S.fin
            elif c == ffsim.EV_FINALE:
                t0["total" if not a else a] = S.t
                if a == 2:
                    t0["again"] = S.tilted
            elif c == ffsim.EV_SERVE and "total" in t0:
                t0["serve"] = S.t
        if "serve" in t0:
            break
    ok = t0.get("tilt") == 1 and t0.get("again") == 0 and "serve" in t0 and t0["serve"] - t0["total"] < 300
    say("    a tilt ends the probe in play and the next has its flippers; a key ends the total after two seconds: %s" % (
        "yes" if ok else "NO %s" % t0))
    if wrong or not ok:
        fail.append("the Singularity's rule (see (p)): " + "; ".join(wrong[:4]))
        for w in wrong[:8]:
            say("        WRONG: " + w)


def _clique(nodes, adj, k):
    """k of `nodes` (in order) that are all `adj` to each other, the set whose LAST member comes soonest; or None."""
    def grow(have, pool):
        if len(have) == k - 1:
            return have
        for a, x in enumerate(pool):
            got = grow(have + [x], [y for y in pool[a + 1:] if adj[x][y]])
            if got:
                return got
        return None
    for b, last in enumerate(nodes):
        got = grow([], [x for x in nodes[:b] if adj[x][last]]) if k > 1 else []
        if got is not None:
            return got + [last]
    return None


def plunger_find(rates):
    """LOOK FOR THE PLUNGER'S SPEEDS AGAIN (ffsim.PL_FOUND). For each rate, every
    launch speed from just enough to leave the lane up to the speed limit is
    flown; the flights that go to one of the four destinations and are fit
    (flight_fault: where they go, no dawdling, and A FAIR START - what the
    ball collects by itself before it has left the top) are the candidates.
    Then sixteen are chosen, four a notch:
      - in a notch, every two of them DIFFERENT PATHS, as far apart as can be
        had (paths_apart: at least PL_APART);
      - rising with the pull ACROSS THE WHOLE PULL, with as many different
        paths a notch as that allows: four each if it can be had, and if not
        the most in all (a notch then has three, two or one, and its places
        share them); the least distance between two paths of a notch is then
        made as large as it can be. Only if some notch has no fit launch at
        all in rising order is each notch chosen on its own;
      - from the launches that are a fair start by the strict limits
        (PL_ENTRIES: the notch's own lane and no other). Only a notch that
        cannot have four paths from those may take launches that do A BIT
        more (PL_BIT_*), and then as few of them as give it the most paths.
    Prints what it found and the line for ffsim.PL_FOUND."""
    import itertools
    t = fftable.load()
    lines = []
    for rate in rates:
        K = ffsim.build_constants(rate)
        f140 = 140.0 / rate
        cand = [[] for _ in PL_WANT]
        tried = fit = bits = 0
        unfair = {}
        for v in range(int(1100 * f140), K["VMAX"] + 1):
            f = launch_at(K, v, t)
            tried += 1
            if f["dest"] not in PL_WANT:
                continue
            why = flight_fault(f, K)
            if why and flight_fault(f, K, bit=True):
                if f["top"] is not None and top_fault(f, K, bit=True) == flight_fault(f, K, bit=True):
                    unfair[f["dest"]] = unfair.get(f["dest"], 0) + 1     # fit but for what it does at the top
                continue
            f["v"], f["pts"], f["bit"] = v, dense(f["path"]), bool(why)
            cand[PL_WANT.index(f["dest"])].append(f)
            fit += 0 if why else 1
            bits += 1 if why else 0
        print("%d steps a second: %d launch speeds flown (%d to %d); %d are fit and a fair start (%s), %d more do a bit at "
              "the top (%s), and %d that were fit before are no fair start (%s)" % (
                  rate, tried, int(1100 * f140), K["VMAX"], fit,
                  ", ".join("%d for %s" % (sum(1 for f in c if not f["bit"]), w) for c, w in zip(cand, PL_WANT)), bits,
                  ", ".join("%d" % sum(1 for f in c if f["bit"]) for c in cand),
                  sum(unfair.values()), ", ".join("%d" % unfair.get(w, 0) for w in PL_WANT)))
        D = []
        for c in cand:
            d = [[0.0] * len(c) for _ in c]
            for a in range(len(c)):
                for b in range(a + 1, len(c)):
                    d[a][b] = d[b][a] = paths_apart(c[a]["pts"], c[b]["pts"])
            D.append(d)

        def choose(loose):
            """The sixteen, with launches that do a bit at the top allowed in the notches of `loose` only.
            -> (paths a notch, the distance the whole pull rises at, [the chosen of each notch]) or None."""
            def pick(n, lo, hi, apart, k=4):
                """k of notch n's candidates with lo < speed < hi, every two at least `apart` apart; the set that ends lowest."""
                nodes = [a for a, f in enumerate(cand[n]) if lo < f["v"] < hi and (n in loose or not f["bit"])]
                adj = [[x >= apart for x in row] for row in D[n]]
                return _clique(nodes, adj, k)

            def whole(apart, ks=(4, 4, 4, 4)):
                got, lo = [], 0
                for n in range(4):
                    c = pick(n, lo, 1 << 30, apart, ks[n])
                    if c is None:
                        return None
                    got.append(c)
                    lo = cand[n][c[-1]]["v"]
                return got

            def best(n, lo, hi, k=4):
                if n in loose:                           # the fewest that do a bit, then the furthest apart
                    nodes = [a for a, f in enumerate(cand[n]) if lo < f["v"] < hi]
                    got = None
                    for c in itertools.combinations(nodes, k):
                        d = min([D[n][x][y] for x, y in itertools.combinations(c, 2)] or [999.0])
                        if d >= PL_APART:
                            key = (sum(1 for x in c if cand[n][x]["bit"]), -d)
                            if got is None or key < got[0]:
                                got = (key, list(c))
                    return got[1] if got else None
                top = int(max([max(r) for r in D[n]] or [0]))
                for apart in range(top, int(PL_APART) - 1, -1):
                    c = pick(n, lo, hi, apart, k)
                    if c:
                        return c
                return None

            # how many paths each notch can have with the speeds rising across the whole pull: the most in all,
            # and of those the one whose poorest notch has most
            ks = max((k for k in itertools.product((4, 3, 2, 1), repeat=4) if whole(int(PL_APART), k)),
                     key=lambda k: (sum(k), min(k)), default=None)
            if not ks:
                return None
            a, b = int(PL_APART), 200
            while a < b:                                 # the largest distance the whole pull can rise at
                m = (a + b + 1) // 2
                if whole(m, ks):
                    a = m
                else:
                    b = m - 1
            base = whole(a, ks)
            chosen, lo = [], 0
            for n in range(4):                           # and each notch as far apart as its room then allows
                hi = cand[n + 1][base[n + 1][0]]["v"] if n < 3 else 1 << 30
                c = best(n, lo, hi, ks[n])
                chosen.append(c)
                lo = cand[n][c[-1]]["v"]
            return ks, a, chosen

        got = choose(())
        if got and got[0] != (4, 4, 4, 4):               # a notch is short of four: may it do a bit?
            more = choose((0, 1, 2))
            short = tuple(n for n in range(3) if more[0][n] > got[0][n]) if more else ()
            if short:
                more = choose(short)
                if more and sum(more[0]) > sum(got[0]):
                    print("    with fair starts only the notches have %s paths; notch %s may take launches that do a bit at the top" % (
                        "/".join(str(k) for k in got[0]), " and ".join(str(n) for n in short)))
                    got = more
        if got:
            ks, a, chosen = got
            print("    rising across the WHOLE pull, %s paths a notch%s, every two of a notch at least %d units apart" % (
                "four" if ks == (4, 4, 4, 4) else "/".join(str(k) for k in ks),
                "" if ks == (4, 4, 4, 4) else " (NOT four in each: no more fit launches that differ, in rising order)", a))
        else:
            chosen = []
            for n in range(4):
                c = None
                for k in (4, 3, 2, 1):
                    nodes = [x for x, f in enumerate(cand[n]) if not f["bit"]]
                    for apart in range(200, int(PL_APART) - 1, -1):
                        c = _clique(nodes, [[x >= apart for x in row] for row in D[n]], k)
                        if c:
                            break
                    if c:
                        break
                chosen.append(c or [])
            print("    NOT rising across the whole pull (some notch has no fit launch in rising order): each notch on its own, "
                  "with %s paths" % ", ".join(str(len(c)) for c in chosen))
        table = []
        for n in range(4):
            c = chosen[n]
            if not c:
                print("    notch %d (%s): NO fit launch at all - the notch keeps its present speed %d" % (n, PL_WANT[n], K["PL_V"][4 * n]))
                table += [K["PL_V"][4 * n]] * 4
                continue
            places = list(c)                             # fewer than four paths: the plainest of them has two places
            while len(places) < 4:
                x = min((x for x in c if places.count(x) == min(places.count(y) for y in c)),
                        key=lambda x: (cand[n][x]["bit"], len(cand[n][x]["top"]["lanes"]), cand[n][x]["top"]["pts"]))
                places.insert(places.index(x), x)
            for j in range(4):
                a_ = places[j]
                f = cand[n][a_]
                apart = min([D[n][a_][o] for o in c if o != a_] or [0])
                e = f["entry"]
                print("    notch %d place %d  speed %4d  %-15s  flight %4.0f ms (%4.0f from the gate)  %s  touches %2d  apart %4.1f  %s" % (
                    n, j, f["v"], f["dest"], 1000.0 * f["t"] / rate, 1000.0 * (f["t"] - f["gate"]) / rate,
                    ("in at x %3d %s" % (e[0], ">" if e[2] > 0 else "<")) if n < 3 else "%.1f units a step at line 200" % (e[3] / 256.0),
                    f["hits"], apart, top_words(f, K)))
                table.append(f["v"])
        lines.append("    %d: (%s)," % (rate, ", ".join(str(v) for v in table)))
        for want, c in zip(PL_WANT, cand):
            print("    every fair start for %s: %s" % (want, compact([f["v"] for f in c if not f["bit"]]) or "none"))
            if any(f["bit"] for f in c):
                print("        and doing a bit at the top: %s" % compact([f["v"] for f in c if f["bit"]]))
    print("for ffsim.PL_FOUND:")
    print("\n".join(lines))


# --------------------------------------------------------------- (c) aim --
def cradle(i, settle=560, K=None):
    """Hold flipper i up with a ball over it for `settle` steps; returns (rests, sim, where)."""
    S = new_sim(K=K)
    F = S.FL[i]
    key = F["key"]
    for _ in range(40):
        S.step(key)
    a = (F["rest"] + F["dir"] * F["swing"]) & 1023
    c, s = ffsim.COS[a], ffsim.SIN[a]
    # 16 units along the raised flipper, 16 above it
    u, top = 20.0, 16.0
    nx, ny = (-s * F["dir"]) / 16384.0, (c * F["dir"]) / 16384.0
    x = F["px"] / 256.0 + u * c / 16384.0 + top * nx
    y = F["py"] / 256.0 + u * s / 16384.0 + top * ny
    S.x, S.y, S.vx, S.vy = int(x * 256), int(y * 256), 0, 0
    S.state, S.gate, S.level, S.save_t = ST_PLAY, 0, 0, 0
    S.reg = S.region(S.x, S.y)
    last = None
    for t in range(settle):
        S.step(key)
        if t == settle - 140:
            last = (S.x, S.y)
    still = abs(S.x - last[0]) + abs(S.y - last[1]) < 256 and abs(S.vx) + abs(S.vy) < 40
    rx, ry = S.x - F["px"], S.y - F["py"]
    u = (rx * c + ry * s) >> 14
    top = ((ry * c - rx * s) >> 14) * F["dir"]
    on = S.state == ST_PLAY and -4 * 256 < u < F["len"] and 0 < top < F["rb"] + 3 * 256
    return still and on, S, (u / 256.0, top / 256.0)


FIRST = {ffsim.EV_ORBIT: "orbit lane", ffsim.EV_RAMP_IN: "ramp", ffsim.EV_HOLE: "hole", ffsim.EV_WORM: "wormhole",
         ffsim.EV_DROP: "HORIZON", ffsim.EV_TOPLANE: "top lane", ffsim.EV_BUMPER: "bumper",
         ffsim.EV_STANDUP: "stand-up", ffsim.EV_FEED: "feed lane", ffsim.EV_SLING: "sling", ffsim.EV_MOON: "moon"}


def first_name(e):
    code, arg = e >> 8, e & 255
    n = FIRST[code]
    if code == ffsim.EV_ORBIT:
        n = ("left ", "right ")[arg] + n
    elif code == ffsim.EV_WORM:
        n += " " + "AB"[arg]
    elif code == ffsim.EV_DROP:
        n += " %d (%s)" % (arg + 1, "HORIZON"[arg])
    elif code in (ffsim.EV_BUMPER, ffsim.EV_STANDUP, ffsim.EV_TOPLANE):
        n += " %d" % (arg + 1)
    return n


def shoot(S0, key, d, flipper, hold=40, seconds=4):
    """From state S0: press `key` at step d for `hold` steps. Returns what the
    ball reached FIRST after the flip, whether a ramp or an orbit it began was
    completed, its speed and heading 14 steps after the flip, and its path."""
    import copy
    import math
    S = copy.deepcopy(S0)
    first, done, pts = None, [], []
    sp = ang = 0.0
    for t in range(140 * seconds):
        S.step(key if (d <= t < d + hold) else 0)
        if S.state == ST_PLAY:
            pts.append((S.x, S.y, S.level))
        if t == d + 14:
            sp = math.hypot(S.vx, S.vy) / 256.0
            ang = math.degrees(math.atan2(S.vx, -S.vy))
        for e in S.ev:
            code = e >> 8
            if t >= d and first is None and code in FIRST:
                first = first_name(e)
            if code == ffsim.EV_RAMP_DONE and "ramp" not in done:
                done.append("ramp")
            if code == ffsim.EV_ORBIT_DONE:
                done.append(("left orbit", "right orbit")[e & 255])
        if S.state != ST_PLAY and t > d + 60:
            break
    return first, done, sp, ang, pts


def aim_table(i, name, S0, delays, plot_name, title):
    """Every flip delay in `delays`: the table of what is reached first."""
    key = S0.FL[i]["key"]
    rows = {}
    paths = []
    fan = []
    for d in delays:
        first, done, sp, ang, pts = shoot(S0, key, d, i)
        tag = first or "nothing"
        rows.setdefault(tag, []).append(d)
        for k in done:
            rows.setdefault(k.upper() + " COMPLETED", []).append(d)
        if sp > 3.0:
            fan.append((ang, sp))
        paths.append(((255, 60 + (d * 6) % 190, 255 - (d * 9) % 200), pts[:140 * 2]))
    plot(paths, plot_name, (), title)
    say("(c) %s:" % title)
    if fan:
        say("      throws of over 3 units a step: from %+.0f to %+.0f degrees from straight up (+ is to the "
            "right), fastest %.2f units a step" % (min(a for a, _ in fan), max(a for a, _ in fan),
                                                   max(s for _, s in fan)))
    for k in sorted(rows):
        if k not in ("nothing", "sling 1", "sling 2", "sling"):
            say("      %-24s first at N = %s" % (k, compact(rows[k])))
    return rows


# ------------------------------------- (g) the window, the way it is played --
def cradle_windows(i, name, shots, K=None, settles=(560, 563, 566)):
    """THE OWNER'S TECHNIQUE: cradle the ball on flipper i until it is still,
    let the flipper down, and flip again D steps after letting go - for every
    D across the roll down the flipper. A shot MAKES only if it completes (the
    ramp to its end, an orbit round the arch, the hole's capture, a HORIZON
    target hit before anything else). The window is the number of D that
    make it, in milliseconds, with where on the flipper the ball was (u, in
    units from the pivot). Three cradles a few steps apart are averaged: the
    ball settles a hair differently each time."""
    import copy
    res = {k: [] for k in shots}
    where = {k: [] for k in shots}
    for settle in settles:
        ok, S0, _ = cradle(i, settle, K)
        key = S0.FL[i]["key"]
        F = S0.FL[i]
        hits = {k: 0 for k in shots}
        for d in range(0, 260):
            S = copy.deepcopy(S0)
            got = set()
            first = None
            u = 0.0
            gone = False
            for t in range(140 * 5):
                S.step(key if d <= t < d + 40 else 0)
                if t == d - 1:
                    rx, ry = S.x - F["px"], S.y - F["py"]
                    a = F["rest"] & 1023
                    u = ((rx * ffsim.COS[a] + ry * ffsim.SIN[a]) >> 14) / 256.0
                    gone = u > F["len"] / 256.0 + 6 or S.state != ST_PLAY
                    if gone:
                        break
                for e in S.ev:
                    code, arg = e >> 8, e & 255
                    if t < d:
                        continue
                    if code == ffsim.EV_RAMP_DONE:
                        got.add("ramp")
                    elif code == ffsim.EV_ORBIT:
                        got.add(("left", "right")[arg] + " orbit entered")
                    elif code == ffsim.EV_ORBIT_DONE:
                        got.add(("left", "right")[arg] + " orbit")
                    elif code == ffsim.EV_HOLE and t < d + 400:
                        got.add("hole")
                    if first is None and code in FIRST and code != ffsim.EV_SLING:
                        first = code
                        if code == ffsim.EV_DROP:
                            got.add("HORIZON")
                if S.state not in (ST_PLAY, ffsim.ST_HOLE, ffsim.ST_WORM):
                    break
                if t > d + 220 and S.level == 0 and S.line(S.y) > 505 and S.reg not in (S.R["ORBIT_L"], S.R["ORBIT_R"]):
                    break
            if gone:
                break
            for k in shots:
                if k in got:
                    hits[k] += 1
                    where[k].append(u)
        for k in shots:
            res[k].append(hits[k])
    out = {}
    for k in shots:
        ms = [round(v * 1000 / 140.0) for v in res[k]]
        out[k] = sum(ms) / float(len(ms))
        say("      %-8s %-20s window %3.0f ms (%s over three cradles)%s" % (
            name, k, out[k], "/".join(str(v) for v in ms),
            "; ball %.0f to %.0f units along the flipper" % (min(where[k]), max(where[k])) if where[k] else ""))
    return out


# --------------------------------------------------------- (i) the tap pass --
def tap_pass(K=None, src=0, delays=range(24, 120, 2), taps=range(1, 15)):
    """Cradle on flipper `src`, let it down, then TAP it for T steps starting D
    steps after letting go, while the ball is still high on the flipper. The
    other flipper is raised as the ball crosses the middle of the table and
    held, as a player catching it would. The pass is GOOD when the
    ball then stays in the other flipper's cradle for a second and a half,
    without having drained or climbed past line 400. Returns the grid."""
    import copy
    dst = 1 - src
    ok, S0, _ = cradle(src, 560, K)
    k_src, k_dst = S0.FL[src]["key"], S0.FL[dst]["key"]
    F = S0.FL[dst]
    a0 = F["rest"] & 1023
    a1 = (F["rest"] + F["dir"] * F["swing"]) & 1023
    good = {}
    for T in taps:
        for D in delays:
            S = copy.deepcopy(S0)
            still = 0
            res = False
            catching = False
            for t in range(140 * 6):
                k = k_src if D <= t < D + T else (k_dst if catching else 0)
                S.step(k)
                if S.state != ST_PLAY or (t > D and S.line(S.y) < 400):
                    break
                if t <= D + T:
                    continue
                rx, ry = S.x - F["px"], S.y - F["py"]
                if not catching:                          # the catch: the other flipper goes up as the
                    mid = (S0.FL[0]["px"] + S0.FL[1]["px"]) >> 1   # ball crosses the middle, and is held
                    catching = (S.x > mid) if dst == 1 else (S.x < mid)
                    continue
                # held: it stays in the far flipper's cradle (over the raised flipper or the
                # foot of its guide) for a second and a half
                ln = S.line(S.y)
                if abs(rx) < 42 * 256 and 500 < ln < 550 and (rx * F["dir"] < 30 * 256):
                    still += 1
                    if still > 210:
                        res = True
                        break
                else:
                    still = 0
            good[(D, T)] = res
    return good


def report_tap(good, name):
    Ds = sorted({d for d, _ in good})
    Ts = sorted({t for _, t in good})
    step = Ds[1] - Ds[0]
    n = sum(1 for v in good.values() if v)
    say("(i) THE TAP PASS, %s: cradle, let the flipper down, tap it for T steps D steps later, catch on the "
        "other flipper. Good in %d of %d cells of the grid (D %d-%d by %d, T %d-%d steps):" % (
            name, n, len(good), Ds[0], Ds[-1], step, Ts[0], Ts[-1]))
    best = (0, 0, 0, 0)
    for T in Ts:
        row = "".join("#" if good[(d, T)] else "." for d in Ds)
        say("      T=%2d (%3d ms)  %s" % (T, round(T * 1000 / 140.0), row))
    # the largest block that is good throughout: a player's margin in both directions
    for i0 in range(len(Ds)):
        for j0 in range(len(Ts)):
            if not good[(Ds[i0], Ts[j0])]:
                continue
            w = len(Ds) - i0
            for j1 in range(j0, len(Ts)):
                ww = 0
                while ww < w and good[(Ds[i0 + ww], Ts[j1])]:
                    ww += 1
                w = ww
                if w == 0:
                    break
                if w * (j1 - j0 + 1) > best[0] * best[1]:
                    best = (w, j1 - j0 + 1, i0, j0)
    w, h, i0, j0 = best
    if w:
        say("      the largest all-good block: tap %d to %d ms long, begun %d to %d ms after letting go "
            "(%d ms by %d ms)" % (round(Ts[j0] * 1000 / 140.0), round(Ts[j0 + h - 1] * 1000 / 140.0),
                                  round(Ds[i0] * 1000 / 140.0), round(Ds[i0 + w - 1] * 1000 / 140.0),
                                  round(h * 1000 / 140.0), round(w * step * 1000 / 140.0)))
    return (round(w * step * 1000 / 140.0), round(h * 1000 / 140.0)) if w else (0, 0)


# ------------------------------------------------ (l) the flipper's range --
TAP_MS = (60, 80, 100, 120, 150, 0)                  # 0: held
TAP_U = (0, 4, 8, 12, 24, 36)                      # units from the pivot when the key goes down


def tap_grid(K=None, i=0):
    """Cradle on flipper i, let it down, and press the key when the rolling ball
    is u units from the pivot, for each tap length. Returns {(ms, u): (rise,
    what)}: how many table lines the ball rose above where it was hit within
    four seconds, the speed it left at (units a step) and the first thing it met."""
    import copy
    import math
    ok, S0, _ = cradle(i, 560, K)
    F = S0.FL[i]
    key = F["key"]
    out = {}
    for u_want in TAP_U:
        S1 = copy.deepcopy(S0)
        for t in range(400):                         # roll to the place
            S1.step(0)
            if flipper_uv(S1, i, False)[0] >= u_want:
                break
        for ms in TAP_MS:
            T = 10 ** 6 if ms == 0 else int(round(ms * 140 / 1000.0))
            S = copy.deepcopy(S1)
            y0 = S.line(S.y)
            top = y0
            what = None
            vmax = 0.0
            for t in range(140 * 3):                 # the first flight only; nobody touches a key after
                S.step(key if t < min(T, 40) else 0)
                if t < 30:
                    vmax = max(vmax, math.hypot(S.vx, S.vy) / 256.0)
                top = min(top, S.line(S.y))
                for e in S.ev:
                    if what is None and (e >> 8) in FIRST and (e >> 8) != ffsim.EV_SLING:
                        what = first_name(e)
                if what or S.state != ST_PLAY:
                    break
                if t > 12 and S.vy > 0 and S.line(S.y) >= y0 - 4:
                    x = S.x >> 8
                    far = S.FL[1 - i]["px"] >> 8
                    what = ("PASS, x=%d" % x) if abs(x - far) < 44 and abs(x - (S.FL[i]["px"] >> 8)) > 50 else "down at x=%d" % x
                    break
            out[(ms, u_want)] = (y0 - top, vmax, what or "-")
    return out


def report_tap_grid(g, name):
    say("(l) THE FLIPPER'S RANGE, %s: lines the ball rises on its first flight (the speed it leaves at; what it "
        "meets, or where it comes down - PASS = over the other flipper), by how long the key is down and how far "
        "from the pivot the ball is when it goes down" % name)
    say("      key down     " + "".join(("u=%d" % u).center(26) for u in TAP_U))
    for ms in TAP_MS:
        row = ""
        for u in TAP_U:
            r, v, w = g[(ms, u)]
            row += ("%3d (%.1f) %s" % (r, v, w[:14])).ljust(26)
        say("      %s  %s" % (("%3d ms" % ms) if ms else "held  ", row))


# ------------------------------------------- (j) the roll, (k) catch and hold --
def flipper_uv(S, i, raised):
    """The ball in flipper i's frame, units: along it from the pivot, and above its centre line."""
    F = S.FL[i]
    rx, ry = S.x - F["px"], S.y - F["py"]
    a = (F["rest"] + (F["dir"] * F["swing"] if raised else 0)) & 1023
    c, s = ffsim.COS[a], ffsim.SIN[a]
    return ((rx * c + ry * s) >> 14) / 256.0, (((ry * c - rx * s) >> 14) * F["dir"]) / 256.0


def roll_times(K=None):
    """Seconds for a ball set down still at the hub end of the RESTING left flipper to roll off its tip,
    and for one set down still near the tip of the HELD flipper to roll back to the hub."""
    import math
    out = []
    S = new_sim(K=K)
    F = S.FL[0]
    a = F["rest"] * 2 * math.pi / 1024
    place(S, F["px"] / 256.0 + 6 * math.cos(a) + 15 * math.sin(a),
          (F["py"] / 256.0 + 6 * math.sin(a) - 15 * math.cos(a)) / 1.2)
    t0 = None
    for t in range(700):
        S.step(0)
        u = flipper_uv(S, 0, False)[0]
        if t0 is None and u > 7:
            t0 = t
        if u > F["len"] / 256.0:
            break
    out.append((t - (t0 or 0)) / 140.0)
    S = new_sim(K=K)
    for _ in range(40):
        S.step(K_LEFT)
    a = (F["rest"] + F["dir"] * F["swing"]) * 2 * math.pi / 1024
    place(S, F["px"] / 256.0 + 38 * math.cos(a) + 13 * math.sin(a),
          (F["py"] / 256.0 + 38 * math.sin(a) - 13 * math.cos(a)) / 1.2)
    for t in range(700):
        S.step(K_LEFT)
        if flipper_uv(S, 0, True)[0] < 8:
            break
    out.append(t / 140.0)
    return out


def held_at(S, i):
    F = S.FL[i]
    rx = S.x - F["px"]
    return S.state == ST_PLAY and abs(rx) < 42 * 256 and 500 < S.line(S.y) < 550 and rx * F["dir"] < 30 * 256 \
        and abs(S.vx) + abs(S.vy) < 40


def catch_basics(K=None):
    """A held flipper stops a slow ball; a ball coming down an inlane can be held. Returns (caught, tried)."""
    import math
    got = tried = 0
    for i, key in ((0, K_LEFT), (1, K_RIGHT)):
        F0 = new_sim(K=K).FL[i]
        a = (F0["rest"] + F0["dir"] * F0["swing"]) * 2 * math.pi / 1024
        cases = []
        for u in (12, 20, 28):                       # dropped onto the raised flipper, at three places
            for vy in (0.5, 1.0, 1.5):
                cases.append((F0["px"] / 256.0 + u * math.cos(a), (F0["py"] / 256.0 + u * math.sin(a)) / 1.2 - 40, 0.0, vy))
        ix = 41 if i == 0 else 259                   # down the inlane, from above the slingshot
        for vy in (0.0, 1.0, 2.0):
            cases.append((ix, 478, 0.0, vy))
        for x, line, vx, vy in cases:
            S = new_sim(K=K)
            for _ in range(40):
                S.step(key)
            place(S, x, line, vx, vy)
            for t in range(140 * 5):
                S.step(key)
                if S.state != ST_PLAY:
                    break
            tried += 1
            got += 1 if held_at(S, i) else 0
    return got, tried


# ------------------------------------------------------------ (m) orbits --
def orbit_rows(fl, K=None, settles=(560, 563, 566), delays=range(124, 150)):
    """Cradle on flipper fl, let go, flip D steps later and hold: one character a D."""
    import copy
    rows = []
    went = made = inw = inw_n = 0
    for st in settles:
        ok, S0, _ = cradle(fl, st, K)
        key = S0.FL[fl]["key"]
        row = ""
        for D in delays:
            S = copy.deepcopy(S0)
            ent = done = False
            for t in range(D + 700):
                S.step(key if D <= t < D + 40 else 0)
                for e in S.ev:
                    ent = ent or (e >> 8) == ffsim.EV_ORBIT
                    done = done or (e >> 8) == ffsim.EV_ORBIT_DONE
                if S.state != ST_PLAY:
                    break
            row += "#" if done else ("s" if ent else ".")
        rows.append(row)
        went += len(row) - row.count(".")
        made += row.count("#")
        if "#" in row:
            w = row[row.index("#"):row.rindex("#") + 1]
            inw += w.count("#")
            inw_n += len(w)
    return rows, went, made, inw, inw_n


# ------------------------------------------------- (f) how hard is a shot --
def situations(i):
    """A spread of ways a ball comes to flipper i (0 left, 1 right, 2 upper),
    as (name, sim ready to run with no key held)."""
    import copy
    out = []
    ok, S0, _ = cradle(i)
    out.append(("released from a cradle", S0))
    if i < 2:
        for v0 in (0.0, 1.0, 2.0, 3.0):                   # down the inlane, slow to fast
            S = new_sim()
            place(S, 40 if i == 0 else 260, 472, 0.0, v0)
            out.append(("down the inlane at %.0f" % v0, S))
        for x, v0 in ((112, 1.0), (124, 2.0), (106, 2.5)):  # falling onto the flipper from the open floor
            S = new_sim()
            place(S, x if i == 0 else 300 - x, 500, 0.15 if i == 0 else -0.15, v0)
            out.append(("falling on it at x %d, %.1f" % (x if i == 0 else 300 - x, v0), S))
    else:
        for v0 in (0.3, 1.0, 2.0, 3.0):
            S = new_sim()
            place(S, 257, 262, 0.0, v0)
            out.append(("down the feed lane at %.1f" % v0, S))
    return out


def over_flipper(S, i):
    """Is the ball on or just over flipper i's face (at rest), where a player would flip?"""
    F = S.FL[i]
    rx, ry = S.x - F["px"], S.y - F["py"]
    if abs(rx) > 70 * 256 or abs(ry) > 70 * 256 or S.level or S.state != ST_PLAY:
        return False
    a = F["rest"] & 1023
    c, s = ffsim.COS[a], ffsim.SIN[a]
    u = (rx * c + ry * s) >> 14
    top = ((ry * c - rx * s) >> 14) * F["dir"]
    if i == 2:                                            # the feed lane lands a ball on the upper flipper's hub
        return -14 * 256 < u < F["len"] + 3 * 256 and 0 < top < F["rb"] + 14 * 256
    return 2 * 256 < u < F["len"] + 3 * 256 and 0 < top < F["rb"] + 9 * 256


def flip_outcome(S0, key, t_flip, t_now):
    """Copy S0 (already at step t_now), flip at once, and see what the ball does in 3.5 s."""
    import copy
    S = copy.deepcopy(S0)
    got = set()
    first = None
    for t in range(490):
        S.step(key if t < 40 else 0)
        for e in S.ev:
            code, arg = e >> 8, e & 255
            if code == ffsim.EV_RAMP_IN and t < 220:
                got.add("ramp entered")
            elif code == ffsim.EV_RAMP_DONE and "ramp entered" in got:
                got.add("ramp")
            elif code == ffsim.EV_ORBIT and t < 300:
                got.add(("left", "right")[arg] + " orbit entered")
            elif code == ffsim.EV_ORBIT_DONE:
                got.add(("left", "right")[arg] + " orbit")
            elif code == ffsim.EV_HOLE and t < 350:
                got.add("hole")
            elif code == ffsim.EV_WORM and t < 300:
                got.add("wormhole " + "AB"[arg])
            if first is None and code in FIRST and code != ffsim.EV_SLING:
                first = code
                if code == ffsim.EV_DROP:
                    got.add("HORIZON")
        if S.state != ST_PLAY and S.state != ffsim.ST_HOLE and S.state != ffsim.ST_WORM:
            break
        if t > 150 and S.level == 0 and S.line(S.y) > 505 and S.vy > 0 and not got:
            break                                         # back at the flippers with nothing made
    return got


def shot_stats(i, name, shots):
    """Every situation, a flip at every step the ball is over the flipper:
    the FRACTION of those flips that make each shot, and how long the longest
    unbroken run of making flips lasts (a player's timing window)."""
    key = new_sim().FL[i]["key"]
    total = 0
    made = {k: 0 for k in shots}
    window = {k: [] for k in shots}
    for sname, S in situations(i):
        hits = {k: [] for k in shots}
        seen = 0
        for t in range(140 * 4):
            if over_flipper(S, i):
                seen += 1
                got = flip_outcome(S, key, t, t)
                for k in shots:
                    hits[k].append(k in got)
            elif seen and (S.state != ST_PLAY or S.line(S.y) > 580):
                break
            S.step(0)
        total += seen
        for k in shots:
            made[k] += sum(hits[k])
            run = best = 0
            for h in hits[k]:
                run = run + 1 if h else 0
                best = max(best, run)
            window[k].append(best)
    say("(f) %s flipper: %d flips over %d situations (released from a cradle; %s)" % (
        name, total, len(window[shots[0]]),
        "down the inlane at 0 to 3 units a step; falling onto it from the open floor" if i < 2
        else "down the feed lane at 0.3 to 3 units a step"))
    res = {}
    for k in shots:
        w = window[k]
        res[k] = made[k] / float(max(1, total))
        say("      %-20s %5.1f%% of flips; makeable in %d of %d situations; widest timing window %s ms "
            "(median %d ms)" % (k, 100.0 * res[k], sum(1 for v in w if v), len(w),
                                "/".join("%d" % round(v * 1000 / 140.0) for v in w),
                                round(sorted(w)[len(w) // 2] * 1000 / 140.0)))
    return res


def main():
    quick = "--quick" in sys.argv
    if "--finale" in sys.argv:                            # (p) alone
        fail = []
        finale_check(fail)
        print("FAILED: " + "; ".join(fail) if fail else "(p) holds")
        return 1 if fail else 0
    if "--plunger" in sys.argv:
        plunger_find([int(a) for a in sys.argv[1:] if a.isdigit()] or [140, 120, 100, 70, 105])
        return 0
    fail = []
    say("Floppy Flipper, Event Horizon: checks on the host model (ffsim.py), 140 steps a second")
    K = ffsim.build_constants(140)
    say("constants: " + ", ".join("%s=%s" % (k, K[k]) for k in sorted(K)))
    say()
    scripted()
    say()
    # (c)
    for i, name in ((0, "left"), (1, "right"), (2, "upper")):
        ok, S, (u, top) = cradle(i)
        say("(c) cradle, %s flipper held up: the ball %s (%.1f units along it, %.1f off its centre line)" % (
            name, "RESTS on it" if ok else "does NOT rest on it", u, top))
        if not ok and i < 2:
            fail.append("cradle " + name)
    ok, S0, _ = cradle(0)
    r0 = aim_table(0, "left", S0, range(20, 230), "check-c-aim-left.png",
                   "left flipper: a cradled ball is released, and flipped again N steps later (N = 20..229)")
    ok, S0, _ = cradle(1)
    r1 = aim_table(1, "right", S0, range(20, 230), "check-c-aim-right.png",
                   "right flipper: a cradled ball is released, and flipped again N steps later (N = 20..229)")
    ok, S0, _ = cradle(2)
    r2 = aim_table(2, "upper", S0, range(20, 170), "check-c-aim-upper.png",
                   "upper flipper: a cradled ball is released, and flipped again N steps later (N = 20..169)")
    S0 = new_sim()
    place(S0, 257, 262, 0.0, 0.5)
    r3 = aim_table(2, "upper", S0, range(60, 170), "check-c-aim-upper-feed.png",
                   "upper flipper: a ball rolls down the feed lane, flipped once N steps after it enters (N = 60..169)")
    if "RAMP COMPLETED" not in r0:
        fail.append("the left flipper cannot make the ramp from a cradle")
    if "right orbit lane" not in r0:
        fail.append("the left flipper cannot reach the right orbit from a cradle")
    if "left orbit lane" not in r1:
        fail.append("the right flipper cannot reach the left orbit from a cradle")
    if not any(k.startswith("HORIZON") for k in r2):
        fail.append("the upper flipper reaches no HORIZON target from a cradle")
    hz = sorted(k for k in r2 if k.startswith("HORIZON"))
    say("(c) HORIZON targets the upper flipper reaches first from a cradle: %d of 7 (%s)" % (
        len(hz), ", ".join(k[-2] for k in hz)))
    say()
    say("(g) THE TIMING WINDOW, the way the table is played: cradle the ball until it is still, let the flipper")
    say("    down, flip again D steps later, for every D. A shot makes only if it COMPLETES. (The page reads")
    say("    the keys once a displayed frame, so to a player a window is a whole number of 29 ms frames.)")
    w0 = cradle_windows(0, "left", ["ramp", "right orbit entered", "right orbit", "hole"])
    w1 = cradle_windows(1, "right", ["left orbit entered", "left orbit", "hole"])
    w2 = cradle_windows(2, "upper", ["HORIZON"])
    for nm, w, target in (("ramp", w0["ramp"], 55), ("HORIZON from the upper flipper", w2["HORIZON"], 55)):
        if w < target:
            fail.append("the %s window is %d ms" % (nm, w))
    for nm, w in (("right orbit", w0["right orbit"]), ("left orbit", w1["left orbit"])):
        if w < 60:
            say("      NOTE: the %s window is %d ms, short of the 60 ms working target (see RULES.md, 'orbits')" % (nm, w))
    say()
    # how fast a hard flip is, and how fast an orbit lane hands the ball to the flippers
    import copy
    import math
    ok, S0, _ = cradle(0)
    best = (0, 0)
    for d in range(60, 200, 2):
        S = copy.deepcopy(S0)
        v0 = 0
        for t in range(d + 260):
            S.step(K_LEFT if d <= t < d + 40 else 0)
            if t == d + 12:
                v0 = math.hypot(S.vx, S.vy) / 256.0
            if t > d and S.line(S.y) < 100:
                if v0 > best[0]:
                    best = (v0, (t - d) / 140.0)
                break
    say("(h) the hardest flip from a cradle leaves the left flipper at %.2f units a step (%.0f pixels a "
        "35 fps frame) and is 450 lines up the table %.2f s later" % (best[0], best[0] * 4, best[1]))
    for side, x in (("left", 18), ("right", 282)):
        worst = 0.0
        for v0 in (1.0, 3.0, 5.0):
            S = new_sim()
            place(S, x, 150, 0.0, v0)
            for t in range(140 * 6):
                S.step(0)
                if S.state != ST_PLAY or S.line(S.y) > 532:
                    break
            worst = max(worst, math.hypot(S.vx, S.vy) / 256.0)
        say("(h) a ball coming down the %s orbit lane (at 1, 3 and 5 units a step) reaches the flippers' "
            "height at no more than %.2f units a step" % (side, worst))
        if worst > 3.2:
            fail.append("the %s orbit lane hands the ball over at %.1f a step" % (side, worst))
    say()
    rt = roll_times()
    K0 = ffsim.build_constants(140)
    K0["FRIC_N"] = 0
    r0 = roll_times(K0)
    say("(j) THE ROLL: a ball set down still at the hub of the resting left flipper is off its tip in %.2f s; one set "
        "down near the tip of the held flipper is back at the hub in %.2f s. With no grip at all (FRIC_N 0) the "
        "same two take %.2f and %.2f s." % (rt[0], rt[1], r0[0], r0[1]))
    if rt[0] > 0.8 or rt[1] > 0.95:
        fail.append("the roll down a flipper takes %.2f / %.2f s" % (rt[0], rt[1]))
    got, tried = catch_basics()
    say("(k) CATCH AND HOLD: %d of %d slow balls (dropped on a held flipper at 0.5-1.5 units a step, or coming down "
        "an inlane at 0-2) end held in the cradle" % (got, tried))
    if got < tried - 2:
        fail.append("a held flipper kept only %d of %d slow balls" % (got, tried))
    say()
    report_tap_grid(tap_grid(), "left flipper")
    report_tap(tap_pass(taps=(8, 11, 14, 17, 21)), "left to right, with taps a hand can make (57-150 ms)")
    say()
    say("(m) ORBITS, shot from a cradle at every delay across the tip (three cradles, D 124-149): # round the arch, "
        "s went in and came back, . did not go in")
    for fl, nm in ((1, "left orbit, from the right flipper"), (0, "right orbit, from the left flipper")):
        rows, went, made, inw, inw_n = orbit_rows(fl)
        say("      %-36s %s   round the arch: %d of %d that went in; %d of %d flips inside the window" % (
            nm, " | ".join(rows), made, went, inw, inw_n))
    say()
    plunger_check(fail)
    say()
    save_check(fail)
    say()
    finale_check(fail)
    say()
    say("(f) HOW HARD IS A SHOT: not one scripted flip but every flip a player could make. For each way a ball")
    say("    comes to a flipper, a flip is tried at EVERY step the ball is on or just over it.")
    f0 = shot_stats(0, "left", ["ramp entered", "ramp", "right orbit entered", "right orbit", "hole", "wormhole B"])
    f1 = shot_stats(1, "right", ["left orbit entered", "left orbit", "hole", "wormhole A"])
    f2 = shot_stats(2, "upper", ["HORIZON", "ramp entered"])
    if not f0["ramp"]:
        fail.append("no flip makes the ramp")
    if not f0["right orbit entered"] or not f1["left orbit entered"]:
        fail.append("an orbit cannot be reached")
    if not f2["HORIZON"]:
        fail.append("the upper flipper reaches no HORIZON target")
    say()
    # (b)
    n = 6 if quick else 40
    R = autoplay(n, trace_game=0)
    report_autoplay(R, "(b) autoplayer, 2 x 2 map")
    plot([((120, 255, 160), R["path"][:140 * 60])], "check-b-autoplay.png", (), "the autoplayer's first minute")
    if R["hard"]["stuck"] or R["hard"]["tunnel"] or R["hard"]["escape"]:
        fail.append("stuck/tunnel/escape on the 2 x 2 map")
    say()
    R4 = autoplay(max(3, n // 2), cell=(4, 4))
    report_autoplay(R4, "(d) autoplayer, 4 x 4 map")
    v4 = R4["hard"]
    say("  VERDICT on 4 x 4: %s" % ("usable" if not (v4["stuck"] or v4["tunnel"] or v4["escape"]) else
        "NOT good enough for this table. Its lanes are 18 to 22 pixels wide for a 16-pixel ball, so the "
        "centre's channel is 2 to 6 pixels: under one 4-pixel cell, and lanes pinch shut or trap the ball"))
    say()
    for rate in (120, 100):
        Rr = autoplay(2 if quick else 6, K=ffsim.build_constants(rate), max_steps=rate * 400)
        say("(e) the same constants scaled to %d steps a second (NOT tuned, a sanity run): %d balls, median "
            "ball %.0f s, STUCK %d TUNNEL %d ESCAPE %d" % (
                rate, len(Rr["ball_times"]),
                sorted(Rr["ball_times"])[len(Rr["ball_times"]) // 2] if Rr["ball_times"] else 0,
                Rr["hard"]["stuck"], Rr["hard"]["tunnel"], Rr["hard"]["escape"]))
    say()
    say("FAILED: " + "; ".join(fail) if fail else "ALL HARD CHECKS PASS")
    with open(os.path.join(HERE, "checks.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")
    return 1 if fail else 0


def compact(ds):
    """A sorted list of integers as ranges."""
    out = []
    a = b = ds[0]
    for d in ds[1:]:
        if d == b + 1:
            b = d
        else:
            out.append((a, b))
            a = b = d
    out.append((a, b))
    return ", ".join("%d" % a if a == b else "%d-%d" % (a, b) for a, b in out)


if __name__ == "__main__":
    sys.exit(main())
