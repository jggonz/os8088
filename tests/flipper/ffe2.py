#!/usr/bin/env python3
"""Floppy Flipper E2: the guest's physics against the model, STEP FOR STEP.

Suite rows flipper-trace-, -played- and -camera-<card> (soak). docs/plans/floppy-flipper/sim/ffsim.py is the specification
and apps/flipper/ffphys.inc its port; this plays one input script through
both and requires EVERY value of the model's snapshot to match after EVERY
step (x, y, vx, vy, level, state, the three flippers, score, drops, gate,
ball, mode, locks, mult, the Singularity's two, and the step count) and the step's own EVENTS, in
their order. A mismatch is a bug in the port - there is no tolerance. What no
game of a script meets is tests/flipper/ffstage.py's (FLIPPER-SPEC 97).

The script is the model's own autoplayer's (sim/checks.py's Auto, with
nudges thrown in, as sim/make_trace.py records it): whole games, at the
card's step rate - 140 a second on VGA, 120 on CGA, 100 on Hercules - one
game after another until the steps asked for are played.

The guest is the TEST engine (make FFTEST=1, into build/fftest/): its
FFE_FRAME runs a batch of steps from input bytes this script writes into it
and logs each step's snapshot; the shipped engine has none of that.

    python3 tests/flipper/ffe2.py [vga|cga|herc ...] [--steps N]
    python3 tests/flipper/ffe2.py cga --cost          # what a step costs
    python3 tests/flipper/ffe2.py cga --frames        # the frame, part by part
    python3 tests/flipper/ffe2.py cga --camera        # the camera against its rule
"""
import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffcam               # noqa: E402

SIM = ROOT / "docs/plans/floppy-flipper/sim"
# (FF_TESTDIR: another test tree, already built - an older engine's, to hold a
# count beside this one's. With FF_NOBUILD)
TEST = Path(__import__("os").environ.get("FF_TESTDIR") or ROOT / "build" / "fftest")
RATE = {"vga": 140, "cga": 120, "herc": 100}
FIELDS = ["x", "y", "vx", "vy", "level", "state", "fp0", "fp1", "fp2", "score",
          "drops", "gate", "ball", "mode", "locks", "mult", "fin", "fin_v"]
SNAP = struct.Struct("<iihhHHHHHIHHHHHHHIH")        # the 18, and the step count's low word
BATCH = 48                                    # ffeng.asm FFE_TBATCH
RUN = 64                                      # ...and the images of a replay between two holds of the host's
NEV = 8                                       # a step's events that are compared one by one (their count always)
TCAM = struct.Struct("<HHHBxH")                     # ffe_tlogcam's record: FFE_TCAM bytes

# The model's trace, made in a process of its own: sim/ has modules whose
# names tools/ also uses.
RECORD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
rate, steps = int(sys.argv[2]), int(sys.argv[3])
seeds = [int(v) for v in sys.argv[4].split(",")]
rattle = int(sys.argv[5])
games = []
cov = dict(saved=0, drain2=0, wrong=0, headon=0, lock=0, skill=0, rattle=0)
left = steps
while left > 0:
    seed = seeds.pop(0) if seeds else seed + 1
    K = ffsim.build_constants(rate)
    S = checks.new_sim(K=K)
    A = checks.Auto(S, seed=seed)
    # (what the game met, for the coverage line: a step of move() that looks
    # the map up 2 + PUSH_MAX times and leaves the ball where it was is the
    # head-on step at its end. Counting changes nothing the model does)
    looks, cell0, move0 = [0], S.cell, S.move
    def cell(*a):
        looks[0] += 1
        return cell0(*a)
    def move(dx, dy, half):
        looks[0] = 0
        at = (S.x, S.y)
        move0(dx, dy, half)
        cov["headon"] += looks[0] == 2 + K["PUSH_MAX"] and (S.x, S.y) == at
    S.cell, S.move = cell, move
    r = 12345                                     # (sim/make_trace.py's nudges)
    inputs, snaps, kinds, events, over = [], [], [], [], 0
    while left > 0 and over < 300:
        k = A.keys()
        r = (r * 1103515245 + 12345) & 0x7FFFFFFF
        if (r >> 8) % 5000 == 0:
            k |= (ffsim.K_NL, ffsim.K_NR, ffsim.K_NU)[(r >> 20) % 3]
        sk, sl, sv = S.skill_t, S.skill_lane, S.saved
        S.step(k)
        for e in S.ev:
            c = e >> 8
            cov["saved"] += c == ffsim.EV_SAVED
            cov["drain2"] += c == ffsim.EV_DRAIN and sv == 1
            cov["wrong"] += c == ffsim.EV_TOPLANE and sk > 1 and (e & 255) != sl
            cov["lock"] += c == ffsim.EV_LOCK
            cov["skill"] += c == ffsim.EV_SKILL
        inputs.append(k)
        snaps.append(list(S.snapshot()) + [S.t & 0xFFFF])
        kinds.append(sorted(set(e >> 8 for e in S.ev)))
        events.append(list(S.ev))
        over += S.state == ffsim.ST_OVER
        left -= 1
    games.append([inputs, snaps, kinds, None, events])
# THE RATTLE (sim/make_trace.py's record_rattle, at this card's rate): every
# place of the plunger launches at one speed that sends the ball down one top
# lane and on into the WANTED one inside the skill shot's time. The first lane
# settles it, so there is no skill shot: the old rule differs here, and no
# launch of PL_V shows it
K = ffsim.build_constants(rate)
K["PL_V"] = [rattle] * 16
S = checks.new_sim(K=K)
n = 1300 * rate // 140
inputs = [0] * 80 + [ffsim.K_PLUNGE] * 5 + [0] * (n - 85)
snaps, kinds, events, lanes, launch = [], [], [], [], None
for t, k in enumerate(inputs):
    S.step(k)
    if t == 0:
        want = S.skill_lane
    snaps.append(list(S.snapshot()) + [S.t & 0xFFFF])
    kinds.append(sorted(set(e >> 8 for e in S.ev)))
    events.append(list(S.ev))
    for e in S.ev:
        if e >> 8 == ffsim.EV_LAUNCH:
            launch = t
        elif e >> 8 == ffsim.EV_TOPLANE and launch is not None and t - launch < K["SKILL_T"]:
            lanes.append(e & 255)
        assert e >> 8 != ffsim.EV_SKILL, "the model paid a ball that went into another lane first"
assert lanes and lanes[0] != want and want in lanes, ("this launch no longer rattles into the wanted lane", rattle, lanes, want)
cov["rattle"] = 1
games.append([inputs, snaps, kinds, K["PL_V"], events])
json.dump([games, cov], sys.stdout)
'''

# The games of the trace, by card: the autoplayer's seeds, played one after
# another (then the seeds that follow) until the steps asked for are played.
# CHOSEN SO THAT 60,000 STEPS MEET WHAT THE MODEL GAINED ON 2026-12-22 - a ball
# saved, the ball that save served lost (it has no save), a top lane that is
# not the wanted one settling the skill shot, and the head-on step at the end
# of move() - which trace() requires of the script and prints. On the VGA the
# second game is sim/make_trace.py's (seed 98; its head-on step is 17,366).
# A trace's games are other games whenever PL_V or a wall moves: when the
# coverage line fails, look for seeds again. RATTLE is the speed of the short
# last trace (above).
SEEDS = {"vga": (112, 98), "cga": (64, 120), "herc": (15, 21)}
RATTLE = {"vga": 1188, "cga": 1335, "herc": 1699}
NEED = ("saved", "drain2", "wrong", "headon", "rattle")


def record(card, steps):
    out = subprocess.run([sys.executable, "-c", RECORD, str(SIM), str(RATE[card]), str(steps),
                          ",".join(str(v) for v in SEEDS[card]), str(RATTLE[card])],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def build():
    import os
    if os.environ.get("FF_NOBUILD"):             # (a batch of runs on one build)
        ffe1.B = TEST
        return
    subprocess.run(["make", "BUILD=build/fftest", "FFTEST=1", "build/fftest/flipper360.img"],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.B = TEST


def boot(card):
    ui = os88ui.boot("build/os8088-360.img", apps=str(TEST / "flipper360.img"),
                     machine=ffe1.MACHINE[card], quick=True)
    return ui


def now(g):
    """The model's state as it stands, a snapshot's bytes: gathered off the
    table's list of places and bytes, as ffe_tbatch logs one (FLIPPER-SPEC 85)."""
    m, out = g.m, b""
    lst = struct.unpack("<40H", m.read(g.ebase + g.word(g.eat("ffe_tlist")), 80))
    for a, n in zip(lst[::2], lst[1::2]):
        if not n:
            break
        out += m.read(g.ebase + a, n)
    return out[:SNAP.size]


def play(g, games, cost=None):
    """Every game's inputs through the guest, a batch at a time. -> (steps
    compared, the first mismatch or None)."""
    m = g.m
    stop = g.eat("..@ffe_t_tbatch")
    done = 0
    # the engine's table for the row of a place against the model's multiply,
    # every y there is a row for (FLIPPER-SPEC 12.5)
    m.pause()
    rowt = struct.unpack("<1024H", m.read(g.eat("ffp_rowt"), 2048))
    for y9 in range(512):
        row, thr = rowt[2 * y9], rowt[2 * y9 + 1]
        for lo in {0, 4, 508, max(0, thr - 4), min(508, thr), min(508, thr + 4)}:
            y = (y9 << 9) | lo
            want = ((y >> 2) * 54613) >> 23
            assert row + (lo >= thr) == want, "ffp_rowt is wrong at y = %d: %d, the model %d" % (
                y, row + (lo >= thr), want)
    plv = g.eat("ffq") + ffe1.T.A["FFQ_PL_V0"]
    # the table's list of what a step logs, with the step's events behind it: it is
    # written after the inputs of a batch, and the engine told of it
    lst = struct.unpack("<40H", m.read(g.ebase + g.word(g.eat("ffe_tlist")), 80))
    lst = lst[:2 * lst[1::2].index(0)] + (g.e["ffs_nev"], 2 + 2 * NEV, 0, 0)
    size = sum(lst[1::2])
    assert size == SNAP.size + 2 + 2 * NEV <= 104 and g.e["ffs_ev"] == g.e["ffs_nev"] + 2
    list0 = m.read(g.eat("ffe_tlist"), 2)
    m.write(g.eat("ffe_tin") + BATCH, struct.pack("<%dH" % len(lst), *lst))
    m.write(g.eat("ffe_tlist"), struct.pack("<H", g.e["ffe_tin"] + BATCH))
    for inputs, snaps, kinds, speeds, events in games:
        first = True
        if speeds:                                # (a game with launch speeds of its own)
            m.pause()
            keep = m.read(plv, 32)
            m.write(plv, struct.pack("<16H", *speeds))
        for i in range(0, len(inputs), BATCH):
            chunk = inputs[i:i + BATCH]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_tgo"), bytes([2 if first else 1]))
            first = False
            if cost is not None:
                cost(g, len(chunk), kinds[i:i + BATCH])
            else:
                m.bp_exec()                       # (off the stop it stands on, first)
                m.advance(cycles=60)
                m.bp_exec(stop)
                m.run()
                assert m.wait_stop(120) == "breakpoint", "the batch never ended"
            log = m.read(g.eat("ffe_tlog"), len(chunk) * size)
            for j in range(len(chunk)):
                got = list(SNAP.unpack_from(log, j * size))
                ev = struct.unpack_from("<%dH" % (1 + NEV), log, j * size + SNAP.size)
                n, we = ev[0] // 2, events[i + j]
                want = [v & 0xFFFF if n in "HI" and f not in ("score", "fin_v") else v
                        for v, n, f in zip(snaps[i + j], SNAP.format.lstrip("<"), FIELDS + ["t"])]
                if got != want or n != len(we) or list(ev[1:1 + min(n, NEV)]) != we[:NEV]:
                    bad = [(f, w, gt) for f, w, gt in zip(FIELDS + ["t"], want, got) if w != gt]
                    bad += [("events", we, list(ev[1:1 + n]))]
                    return done + j, dict(step=i + j, key=chunk[j], fields=bad,
                                          before=snaps[i + j - 1] if i + j else None)
            done += len(chunk)
        if speeds:
            m.pause()
            m.write(plv, keep)
    m.pause()
    m.write(g.eat("ffe_tlist"), list0)
    m.write(g.eat("ffe_tgo"), b"\0")
    m.bp_exec()
    m.run()
    return done, None


def trace(card, steps):
    games, cov = record(card, steps)
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        n, bad = play(g, games)
        kinds = sorted(set(k for gm in games for ks in gm[2] for k in ks))
        print("==== %s, %d steps a second: %d steps in %d game(s) compared, every one of %d values and its events"
              % (card, RATE[card], n, len(games), len(FIELDS) + 1))
        print("     events the script raised: %d kinds of the model's %d" % (len(kinds), ffe1.T.A["FFEV_LAST"]))
        print("     " + " ".join(str(k) for k in kinds))
        print("     the script met: %d ball(s) saved, %d saved ball(s) lost, %d skill shot(s) settled by "
              "another lane, %d head-on step(s), %d lock(s), %d skill shot(s); the last game is the rattle at %d"
              % (cov["saved"], cov["drain2"], cov["wrong"], cov["headon"], cov["lock"], cov["skill"], RATTLE[card]))
        # (a mismatch first: a short script's missing events must not hide one)
        if bad:
            print("  MISMATCH at step %d (input %02x): %s" % (bad["step"], bad["key"],
                  ", ".join("%s model %s guest %s" % f for f in bad["fields"])))
            print("     the step before: %s" % dict(zip(FIELDS, bad["before"] or [])))
            return False
        lacks = [k for k in NEED if not cov[k]]
        if lacks:
            print("  THE SCRIPT DOES NOT MEET: %s (look for seeds again: SEEDS)" % ", ".join(lacks))
            return False
        print("     all matched")
        g.m.key("Escape")
        g.m.advance(frames=30)
    return True


# A game played an IMAGE at a time: the autoplayer's keys held for the steps
# of each image, as a hand's are. -> [inputs], [the snapshot after each image]
RECORD2 = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
rate, images, per = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
S = checks.new_sim(K=ffsim.build_constants(rate))
A = checks.Auto(S, seed=11)
inputs, snaps = [], []
for i in range(images):
    k = A.keys()
    for j in range(per):
        S.step(k)
    inputs.append(k)
    snaps.append(list(S.snapshot()))
json.dump([inputs, snaps], sys.stdout)
"""


def normals(g):
    """The faces' normals are made a place an image for a launch's first 532
    images (FLIPPER-SPEC 37): what is timed after this is the game as it is
    from then on. (The trace does not wait: its steps meet entries made both
    ways.)"""
    m = g.m
    m.pause()
    while g.word(g.eat("ffp_nfi")) < 6:
        m.run(); m.advance(frames=120); m.pause()
    m.run()


def cost(card, steps=4096):
    """What a step costs: clocks between ffp_step's entry and its return, by
    logged breakpoints, each step classed by what it met."""
    games = record(card, steps)[0]
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        normals(g)
        marks = {g.eat("..@ffp_t_step0"): "s0", g.eat("..@ffp_t_step1"): "s1",
                 g.eat("..@ffp_t_wall"): "wall", g.eat("..@ffp_t_fhit"): "flip",
                 g.eat("..@ffp_t_ball0"): "ball", g.eat("..@ffe_t_tbatch"): "end",
                 g.eat("..@ffp_t_ball1"): "b1", g.eat("..@ffp_t_flip0"): "f0",
                 g.eat("..@ffp_t_flip1"): "f1", g.eat("..@ffp_t_fm1"): "fm",
                 g.eat("..@ffp_t_mv"): "mv", g.eat("..@ffp_t_cl"): "cl",
                 g.eat("..@ffp_t_flip0f"): "f0", g.eat("..@ffp_t_pw0"): "pw0",
                 g.eat("..@ffp_t_pw1"): "pw1", g.eat("..@ffp_t_leave"): "leave",
                 g.eat("..@ffp_mv_hit"): "wall"}
        pairs = {}
        SPANS = (("the flippers' stroke", "s0", "fm"), ("counters, nudge, the slow zone", "fm", "ball"),
                 ("forces, drag, the limit", "ball", "mv"), ("the move (one lookup or two)", "mv", "f0"),
                 ("the three flippers' tests", "f0", "f1"), ("the moon", "f1", "cl"),
                 ("pinch test, regions, gate", "cl", "b1"), ("the rules", "b1", "s1"))
        rows, sub = [], {k: [] for k, _, _ in SPANS}

        def one(g, n, kinds):
            with M.bp_trace(m, *marks, log=True, cap=200000) as tr:
                m.run()
                while not [h for h in tr.hits if marks.get(h["addr"]) == "end"]:
                    m.advance(frames=10)
            m.pause()
            t0, kind, at = None, None, {}
            seq = []
            for h in tr.hits:
                n_ = marks.get(h["addr"])
                at[n_] = h["cycles"]
                seq.append((n_, h["cycles"]))
                if n_ == "s0":
                    seq = seq[-1:]
                elif n_ == "s1" and t0 is not None and kind in ("wall", "flip"):
                    for (a, ta), (b, tb) in zip(seq, seq[1:]):
                        v = pairs.setdefault((kind, a, b), [0, 0])
                        v[0] += tb - ta
                        v[1] += 1
                if n_ == "s1" and t0 is not None and kind == "free" and "f1" in at and at.get("ball", 0) > t0:
                    at["s0"] = t0
                    for k, a, b in SPANS:
                        if a in at and b in at:   # (a move in one piece passes no "mv")
                            sub[k].append(at[b] - at[a])
                if n_ == "s0":
                    t0, kind, at = h["cycles"], "held", {}
                elif n_ == "ball" and kind == "held":
                    kind = "free"
                elif n_ == "wall" and kind != "flip":
                    kind = "wall"
                elif n_ == "flip":
                    kind = "flip"
                elif n_ == "s1" and t0 is not None:
                    rows.append((kind, h["cycles"] - t0))
                    t0 = None
        n, bad = play(g, games, cost=one)
        assert bad is None, bad
        print("==== %s: a step of the model, %d steps (CPU clocks: mean / 95th / worst)" % (card, len(rows)))
        for kind, what in (("free", "free flight"), ("wall", "a wall, a kicker or a target met"),
                           ("flip", "a flipper struck"), ("held", "the ball held (hole, wormhole, serve)"),
                           (None, "every step")):
            v = sorted(c for k, c in rows if kind is None or k == kind)
            if v:
                print("    %-40s %5d steps  %7.0f %7d %7d" % (what, len(v), sum(v) / len(v),
                                                             v[int(len(v) * 0.95)], v[-1]))
        print("    where a free-flight step on the floor goes (mean clocks):")
        for k, v in sub.items():
            if v:
                print("        %-28s %7.0f" % (k, sum(v) / len(v)))
        for kind, what in (("wall", "a wall met"), ("flip", "a flipper struck")):
            n = sum(1 for k, _ in rows if k == kind)
            print("    where a step with %s goes (clocks a step of that kind, by the marks passed):" % what)
            for (k, a, b), (tot, cnt) in sorted(pairs.items(), key=lambda kv: -kv[1][0]):
                if k == kind and n:
                    print("        %-6s -> %-6s %7.0f   (%d times, %.0f each)" % (a, b, tot / n, cnt, tot / cnt))
        m.run(); m.key("Escape"); m.advance(frames=30)


def played(card, images=360):
    """THE GLASS AGAINST THE PICTURE WITH THE GAME PLAYED: the ball served and
    both flippers worked every 20 images, each finished frame compared with
    what the guest's state says is on it - the plate under the view, every
    flipper in the pose it reports, the ball's frame at its place - at both
    ball rates (tests/flipper/ffe1.py's Picture, which knows the poses)."""
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        pic = ffe1.Picture(card)
        ok = True
        top_of = lambda st: st["cam"] // pic.d["rowl"] * pic.d["rowl"]   # noqa: E731
        print("==== %s: the played game, every finished frame against the picture" % card)
        for rate, key, on in (("ball at half refresh", "Digit1", False),
                              ("ball at every refresh", "Digit2", True)):
            g.setting(key, ffe1.T.A["FFS_RATE2"], on)
            m.run()
            # THE PLUNGER (FLIPPER-SPEC 58.3): at half refresh the pull is made
            # INSIDE the judged images - held from image PULL0 past the full
            # pull, then let go - so every pose, the ball riding the cap and
            # the cap's way back are each on a judged frame; and the pose the
            # engine asks for and the ball's line are held to the rule
            A_ = ffe1.T.A
            m.pause()
            ffq, ffo = g.eat("ffq"), g.eat("ffo")
            STEP, PLMAX, PLREST = (g.word(ffq + A_[k]) for k in ("FFQ_PL_STEP", "FFQ_PL_MAX", "FFQ_PL_REST"))
            STEPS = g.word(ffq + A_["FFQ_STEPS"])
            RPL = m.read(ffo + A_["FFO_R_PLUNGER"], 1)[0]
            resty = struct.unpack("<i", m.read(ffo + A_["FFO_PL_RESTY"], 4))[0]
            fj = g.ebase + g.word(g.eat("ffe_l") + A_["FFL_FLIP"])
            pldy = list(m.read(fj + g.word(fj + A_["FFJ_PLDY"]), 9))
            desc = g.ebase + g.word(g.eat("ffe_l") + A_["FFL_DESC"])
            yk = struct.unpack("<I", m.read(desc + A_["FFP_YK"], 4))[0]
            pli = [i for i, f in enumerate(ffe1.T.sprites(card)) if f.get("drv", ("",))[0] == "PLUNGE"][0]
            PULL0, PULL1 = 4, 4 + -(-PLMAX // STEPS) + 10
            plseen, plback, plbad, plride, pllast = set(), set(), 0, 0, None
            m.run()
            if on:
                m.key("Space", down=True, up=False); m.advance(frames=70)
                m.key("Space", down=False, up=True)
            m.bp_exec(g.eat("..@ffe_t_end"))
            miss0 = None
            prev, older, bad, worst, seen, poses, moved, shown = None, None, 0, 0, 0, set(), 0, 0
            hist, paired, split = [], 0, 0
            props = set()
            cst = dict(under=0, hidden=0, ramp=0, withheld=0, wrong=0)   # THE COVER (FLIPPER-SPEC 60)
            for i in range(images):
                if i % 20 == 0:
                    m.key("ShiftLeft", down=True, up=False); m.key("ShiftRight", down=True, up=False)
                elif i % 20 == 8:
                    m.key("ShiftLeft", down=False, up=True); m.key("ShiftRight", down=False, up=True)
                if not on and i == PULL0:
                    m.key("Space", down=True, up=False)
                elif not on and i == PULL1:
                    m.key("Space", down=False, up=True)
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                obs = pic.observed(m)
                if not on:
                    # the plunger's pose and the ball's line, by the rule, from
                    # the model's own words as this image left them
                    w_ = lambda k: g.word(g.eat(k))                      # noqa: E731
                    y, vy = struct.unpack("<i", m.read(g.eat("ffs_y"), 4))[0], struct.unpack(
                        "<h", m.read(g.eat("ffs_vy"), 2))[0]
                    play_ = w_("ffs_state") == A_["FFST_PLAY"]
                    ch = w_("ffs_charge")
                    pull = (2 * ch + STEP - 1) // STEP if play_ and (w_("ffs_reg") & 255) == RPL and ch else 0
                    rel, dt = w_("ffe_plrel"), (w_("ffs_t") - w_("ffe_plt")) & 0xFFFF
                    back = ((2 * rel + STEP - 1) // STEP) >> (1 if dt < 4 else 2) if rel and dt < 8 else 0
                    want = pull or back
                    got = m.read(g.eat("ffe_ptru") + pli, 1)[0]
                    held = play_ and w_("ffs_gate") and y > resty - PLREST and -64 < vy < 64
                    line = (((y >> 8) & 0xFFFF) * yk) >> 16
                    dy = pldy[pull] if pull and held else 0
                    bcy = w_("ffe_bcy")
                    # (a long image looks at no prop: the pose asked for may be
                    # the last image's - allowed once, and counted)
                    if got != want and got != pllast:
                        plbad += 1
                        print("     THE PLUNGER at image %d: the rule's pose %d, asked %d (charge %d, let go at %d, %d steps since)"
                              % (i, want, got, ch, rel, dt))
                    if play_ and bcy != line + dy:
                        plbad += 1
                        print("     THE BALL at image %d: line %d, the rule's %d + %d (pull %d)" % (i, bcy, line, dy, pull))
                    pllast = want
                    plseen.add(got)
                    if back:
                        plback.add(back)
                    plride += dy > 0
                # the display as the module holds it NOW: judged when a display
                # is in view and no row of it is waiting to be written
                now = g.state()
                dnone, dcur = m.read(g.vat("ffv_dnone"), 1)[0], m.read(g.vat("ffv_dcur"), 1)[0]
                now["canvas"] = now["craw"] = None
                if not dnone and dcur < 2 and m.read(g.vat("fd_nd"), 1)[0] == 0:
                    src = struct.unpack("<H", m.read(g.vat("fd_src"), 2))[0]
                    now.update(canvas=m.read(g.vbase + src, 384), dcur=dcur,
                               dmode=m.read(g.vat("ffv_dmode"), 1)[0])
                    now["craw"] = now["canvas"]
                # (the VGA's display rows go to the glass as they are made,
                # before the sync the ball waits for: a row can show a frame
                # before the state that goes with it. So a display is judged
                # there only across frames it did not change in)
                if card == "vga" and prev is not None and prev.get("craw") != now["craw"]:
                    prev["canvas"] = None
                    if older is not None:
                        older["canvas"] = None
                if card == "herc" and pic.yoff is None and prev is not None:
                    pic.wrong(obs, pic.expect(prev), False)      # (finds where the field sits)
                if prev is not None and prev["frames"] > 1:
                    def judged(st):
                        e = pic.expect(st)
                        o = obs
                        if st.get("canvas") is None:               # rows still to write, or
                            o, e = pic.undisplay(obs.copy(), e, top_of(st))   # none in view
                        else:
                            # (THE OTHER DISPLAY is written too, in the time a
                            # frame has to spare - FLIPPER-SPEC 55 - and the
                            # module's word for "the display shown" is a frame
                            # old at every refresh: it is ffe9.py's to judge)
                            o, e = pic.undisplay(obs.copy(), e, top_of(st), only=1 - st["dcur"])
                        return pic.wrong(o, e, False)
                    w = judged(prev)
                    if w and older is not None:
                        w = min(w, judged(older))
                    if w and prev["pose"][3:] != now["pose"][3:]:
                        # THE WHEEL (FLIPPER-SPEC 19) commits a prop's pose in
                        # the time before the NEXT image's sync: the glass may
                        # show a prop as the next image has it, a refresh early
                        # (where the next image's view has it: a row that is
                        # leaving keeps the pose it had)
                        def early(pose):
                            ea, eb = pic.expect(prev), pic.expect(dict(prev, pose=pose))
                            cut = max(0, min(ea.shape[0], top_of(now) + ea.shape[0] - top_of(prev)))
                            lo = max(0, min(ea.shape[0], top_of(now) - top_of(prev)))
                            ea[lo:cut] = eb[lo:cut]
                            o = obs
                            if prev.get("canvas") is None:
                                o, ea = pic.undisplay(obs.copy(), ea, top_of(prev))
                            else:
                                o, ea = pic.undisplay(obs.copy(), ea, top_of(prev), only=1 - prev["dcur"])
                            return pic.wrong(o, ea, False)
                        w = min(w, early(prev["pose"][:3] + now["pose"][3:]))
                        if w:
                            # ...AND EACH PROP ON ITS OWN. The wheel takes its
                            # candidates one at a time and a class at a time: a
                            # FAST prop (a spinner) is committed in the image
                            # its change is due and a SLOW one due in the same
                            # image (the spinner's lamp) may wait two more. So
                            # the glass may hold SOME of the props as the next
                            # image has them. Each changed prop is tried alone
                            # and kept where it makes the capture righter; what
                            # is left wrong after that is wrong
                            pose = list(prev["pose"])
                            for k in range(3, len(pose)):
                                if pose[k] != now["pose"][k]:
                                    trial = pose[:k] + [now["pose"][k]] + pose[k + 1:]
                                    wt = early(trial)
                                    if wt < w:
                                        w, pose = wt, trial
                            split += w == 0
                    if w:
                        # WHICH IMAGE IS ON THE GLASS? The capture against every
                        # state lately held, and the one just read: an exact
                        # match further back than `older` is the emulator's
                        # finished frame being an earlier present (pairing);
                        # no match anywhere is the glass
                        cand = [("now", now)] + [("%d back" % (k + 1), h) for k, h in enumerate(reversed(hist))]
                        res = [(n, judged(dict(h, canvas=None))) for n, h in cand]
                        hit = [n for n, v in res if v == 0]
                        line = struct.unpack("<H", m.read(g.vat("ffv_line"), 2))[0] if card == "vga" else -1
                        print("     MISMATCH at frame %d (cam %d, module line %d, per %d): %s"
                              % (prev["frames"], prev["cam"], line, prev["per"],
                                 "the capture IS the image %s (cam %d)" % (hit[0], dict(cand)[hit[0]]["cam"])
                                 if hit else "matches no state: " + ", ".join("%s %d" % r for r in res)))
                        if hit:
                            paired += 1
                            w = 0
                        elif res[0][1] <= 2000:
                            # THE NEXT IMAGE, ITS WRITES AFTER THE SYNC STILL TO
                            # COME: the view has flipped (the capture is `now`
                            # but for the ball's box and a pose) - what a frame
                            # that ran past its refresh shows for one refresh.
                            # Counted apart: a late frame's box, not a wrong view
                            print("       = the image just presented, %d pixels of its after-sync writes "
                                  "not yet on the glass (a late frame: %d counts)" % (res[0][1], prev["per"]))
                            paired += 1
                            w = 0
                    seen += 1
                    oc = pic.on_cover(prev)
                    if oc:
                        k = "under" if prev["floor"] else "ramp" if prev["level"] else "withheld"
                        cst[k] += 1
                        cst["hidden"] += oc if prev["floor"] else 0
                        cst["wrong"] += bool(w)
                    shown += prev.get("canvas") is not None
                    poses.update(enumerate(prev["pose"][:3]))
                    props.update((i, k) for i, k in enumerate(prev["pose"]) if i >= 3 and k)
                    moved += older is not None and prev["pose"] != older["pose"]
                    if w:
                        bad += 1
                        worst = max(worst, w)
                        if bad <= 3:
                            M.write_png_rgb(str(ffe1.OUT / ("e3-%s-wrong%d.png" % (card, bad))), *m.fbuf())
                            e = pic.expect(prev)
                            o = obs
                            if prev.get("canvas") is None:
                                o, e = pic.undisplay(obs.copy(), e, top_of(prev))
                            print("     wrong image: %d pixels at %s of the view, state %s"
                                  % (w, pic.bbox(o, e), {k: v for k, v in prev.items()
                                                         if k not in ("canvas", "craw", "pose")}))
                            # (which sprites, and what the module holds of them)
                            T = ffe1.T
                            bb, top, n = pic.bbox(o, e), top_of(prev), T.A["FFJ_MAXSPR"]
                            perb = 8 if card == "herc" else 4
                            mod = [m.read(g.vat(k), n) for k in
                                   (("ffv_pose", "ffv_po", "ffv_pq") if card == "vga" else
                                    ("ffv_poset", "ffv_gp", "ffv_pose", "ffv_gowe"))]
                            for i, f in enumerate(T.sprites(card)):
                                if ("lamp" not in f and f["y"] <= top + bb[3] and f["y"] + f["h"] > top + bb[1]
                                        and f["x"] * perb <= bb[2] and (f["x"] + f["w"]) * perb > bb[0]):
                                    print("       sprite %d %s box %s: asked %d (was %s, now %d), module %s"
                                          % (i, f["drv"], (f["x"] * perb, f["y"], f["w"] * perb, f["h"]),
                                             prev["pose"][i], older and older["pose"][i], now["pose"][i],
                                             [b[i] for b in mod]))
                if prev is not None:
                    hist.append(prev)
                    del hist[:-6]
                older, prev = prev, now
                if miss0 is None:
                    miss0 = prev["miss"]
            m.bp_exec()
            m.key("ShiftLeft", down=False, up=True); m.key("ShiftRight", down=False, up=True)
            print("     %-22s %d images, %d with a sprite changing pose, %d of %d flipper poses "
                  "and %d props struck or up seen, %d with a display judged: %d wrong (worst %d "
                  "pixels); %d retraces missed"
                  % (rate, seen, moved, len(poses), 3 * ffe1.T.NPOSE, len(props), shown, bad, worst,
                     g.state()["miss"] - miss0))
            print("     %-22s %d images showed SOME props as the next image has them and others not "
                  "(the wheel's classes: FLIPPER-SPEC 44)" % ("", split))
            if not on:
                print("     %-22s the plunger: poses asked for %s, on its way back %s, %d images with the ball "
                      "riding the cap, %d against the rule" % ("", sorted(plseen), sorted(plback), plride, plbad))
                if plbad or plseen != set(range(9)):
                    print("     THE PLUNGER'S NINE POSES WERE NOT ALL SHOWN BY THE RULE")
                    ok = False
            ok = ok and seen > 0 and not bad
            print("     %-22s THE COVER: the ball's frame lay on cover bits in %d images - drawn UNDER them "
                  "in %d (%d pixels left to the table), whole on the ramp in %d, whole in a long image in %d; "
                  "%d of those wrong" % ("", cst["under"] + cst["ramp"] + cst["withheld"], cst["under"],
                                         cst["hidden"], cst["ramp"], cst["withheld"], cst["wrong"]))
        m.run(); m.key("Escape"); m.advance(frames=30)
    return ok


def poses(card):
    """What a flipper's change of pose costs: both keys held and let go four
    times with the ball at rest in the plunger lane, the marks round FFV_POSE
    (the picture, on the 6845 cards) and round the owed lines' write to the
    glass logged. Clocks, per call and per image."""
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        marks = {g.vat("..@ffv_t_pose0"): "p0", g.vat("..@ffv_t_pose1"): "p1",
                 g.vat("..@ffv_t_posew0"): "w0", g.vat("..@ffv_t_posew1"): "w1",
                 g.eat("..@ffe_t_keys"): "frame"}
        m.run(); m.advance(frames=80)
        miss0 = g.state()["miss"]
        with M.bp_trace(m, *marks, log=True, cap=200000) as tr:
            for _ in range(4):
                m.key("ShiftLeft", down=True, up=False); m.key("ShiftRight", down=True, up=False)
                m.advance(frames=30)
                m.key("ShiftLeft", down=False, up=True); m.key("ShiftRight", down=False, up=True)
                m.advance(frames=40)
        m.pause()
        calls, writes, per, t, acc = [], [], [], {}, 0
        for h in tr.hits:
            n = marks[h["addr"]]
            if n in ("p0", "w0"):
                t[n] = h["cycles"]
            elif n == "p1":
                calls.append(h["cycles"] - t["p0"]); acc += calls[-1]
            elif n == "w1":
                writes.append(h["cycles"] - t["w0"]); acc += writes[-1]
            elif n == "frame":
                if acc:
                    per.append(acc)
                acc = 0
        st = g.state()
        f = lambda v: "%6.0f mean %6d worst (%d)" % (sum(v) / len(v), max(v), len(v)) if v else "none"  # noqa: E731
        print("==== %s: a flipper's change of pose, three flippers at once (CPU clocks)" % card)
        print("     FFV_POSE, a flipper           %s" % f(calls))
        print("     the owed lines to the glass   %s" % f(writes))
        print("     both, a frame that has any    %s" % f(per))
        print("     retraces missed in the run: %d" % (st["miss"] - miss0))
        m.run(); m.key("Escape"); m.advance(frames=30)


def frames(card, images=768):
    """The real frame with the real ball: a played game replayed an image at a
    time through the frame loop, at both ball rates. The per-part table, the
    retraces missed, the model's state against the guest's at every script's
    end, and the camera: two or more reversals inside 12 frames is judder."""
    steps = {"vga": 4, "cga": 4, "herc": 4}[card]
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        names = ffe1.mark_names(g)
        normals(g)
        print("==== %s%s" % (card, "  (VGA: FLOORS - MartyPC charges no ISA wait states)" if card == "vga" else ""))
        # (an input a FRAME at either rate: every refresh draws two images of
        # two steps each, both on the frame's keys)
        for rate, key, on, per in (("ball at half refresh", "Digit1", False, steps),
                                   ("ball at every refresh", "Digit2", True, steps)):
            out = subprocess.run([sys.executable, "-c", RECORD2, str(SIM), str(RATE[card]),
                                  str(images), str(per)], check=True, capture_output=True, text=True).stdout
            inputs, snaps = json.loads(out)
            try:
                g.setting(key, ffe1.T.A["FFS_RATE2"], on)
            except AssertionError:
                st = [g.state()]
                m.run(); m.advance(frames=60); m.pause()
                st.append(g.state())
                print("     THE GAME DOES NOT TAKE A KEY: tgo %d, state %d, %s then %s, CS:IP %s"
                      % (m.read(g.eat("ffe_tgo"), 1)[0], g.word(g.eat("ffs_state")),
                         {k: st[0][k] for k in ("frames", "miss", "cam")},
                         {k: st[1][k] for k in ("frames", "miss", "cam")}, m.status()))
                raise
            m.pause()
            m.write(g.eat("ffe_tn"), struct.pack("<H", 0))       # a new game
            m.write(g.eat("ffe_tgo"), b"\2")
            m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
            assert m.wait_stop(60) == "breakpoint"
            m.bp_exec()
            s0 = g.state()
            cams, hits, synced = [], [], 0
            for i in range(0, len(inputs), RUN):
                chunk = inputs[i:i + RUN]
                m.pause()
                m.write(g.eat("ffe_tin"), bytes(chunk))
                m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
                m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
                m.write(g.eat("ffe_tgo"), b"\3")
                with M.bp_trace(m, *names.keys(), log=True, cap=2000000) as tr:
                    m.run()
                    while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                        m.advance(frames=20)
                m.pause()
                hits += [(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names]
                cams += list(TCAM.iter_unpack(m.read(g.eat("ffe_tlog"), TCAM.size * len(chunk))))
                got = list(SNAP.unpack(now(g)))[:len(FIELDS)]
                want = snaps[i + len(chunk) - 1]
                synced += got == [v & 0xFFFF if n in "H" else v for v, n in zip(want, "iihhHHHHHIHHHHHHHI")]
            s1 = g.state()
            parts = ffe1.frame_parts(hits)
            live = [j for j, v in enumerate(parts["path"]) if v]     # (not the held frames between scripts)
            ffe1.table(rate, {k: [v[j] for j in live] for k, v in parts.items()})
            print("    missed retraces %d, waits that gave up %d, in %d frames"
                  % (s1["miss"] - s0["miss"], s1["tos"] - s0["tos"], s1["frames"] - s0["frames"]))
            wh = [struct.unpack("<H", m.read(g.eat(k), 2))[0] if k in g.e else 0      # (a table's own: EH's walks)
                  for k in ("ffe_wcom", "ffe_wover", "ffe_wstop", "ffe_wlate", "ffe_wmarg")]
            print("    the wheel: %d commits, %d past the deadline, %d stops; %d walks put off; margin %d counts"
                  % tuple(wh))
            # THE LATE FRAMES: those whose present came more than 2.5 refreshes
            # after the one before (what [ffe_miss] counts), part by part -
            # with what the frame BEFORE did after its own present, which is
            # this frame's time too
            per = sorted(v for v in parts["period"] if v)
            lim = per[len(per) // 2] * 1.25
            late = [j for j in live if lim < parts["period"][j] < 3 * lim]   # (not a script's hold)
            k1 = lambda v: "%dk" % (v // 1000)       # noqa: E731
            print("    %d frames presented late (a period over %dk clocks):" % (len(late), lim // 1000))
            for j in late[:16]:
                pre = ("keys", "path", "(physics)", "camera", "rows before", "display", "compose")
                tail = ("flip", "rows after", "palette", "ball write", "sound")
                print("      late: " + "  ".join("%s %s" % (k.split()[0][:7], k1(parts[k][j]))
                                                 for k in pre if parts[k][j] >= 1000)
                      + "  | the frame before, after its present: "
                      + "  ".join("%s %s" % (k.split()[0][:7], k1(parts[k][j - 1]))
                                  for k in tail if j and parts[k][j - 1] >= 1000)
                      + "  | %s from the present to the clock's look; waits %s and %s; period %s"
                      % tuple(k1(parts[k][j]) for k in ffe1.MORE)
                      + "; the displays' late pass %s to %s" % tuple(k1(parts[k][j]) for k in ffe1.LATE))
            print("    the guest's game against the model's at each script's end: %d of %d the same"
                  % (synced, (len(inputs) + RUN - 1) // RUN))
            # the camera: where the ball's line was in the view at each frame's
            # end (--camera holds every image to the rule)
            j = ffcam.Judge(ffe1.T.card_desc(card))
            for i in range(1, len(cams)):
                j.image(i, cams[i - 1][0], cams[i][0], cams[i][1], cams[i][3] & 1, "cut")
            print("    camera: a ball in play on %d frames, its line out of the view on %d (worst %d lines); "
                  "the view moved on %d frames" % (j.play, j.out, j.worst, j.moves))
            m.write(g.eat("ffe_tgo"), b"\0")
            m.run()
        m.key("Escape"); m.advance(frames=30)


def camera(card, images=6144):
    """THE CAMERA AGAINST ITS RULE (FLIPPER-SPEC 49): a played game replayed
    an image at a time through the real frame at half refresh, the camera's
    log read back - the top line, and what the rule was given: the line, the
    ball's speed, a ball in play or not, a clip's line. tests/flipper/ffcam.py
    is given the same and must answer the same top line on EVERY image; and
    on what the guest did the rule's promises are counted: the ball's line
    in the view on every image a ball is in play, no move against the last
    inside TURN but by step 8, none over the card's top speed but a cut."""
    steps = 4
    d = ffe1.T.card_desc(card)
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        out = subprocess.run([sys.executable, "-c", RECORD2, str(SIM), str(RATE[card]),
                              str(images), str(steps)], check=True, capture_output=True, text=True).stdout
        inputs, snaps = json.loads(out)
        g.setting("Digit1", ffe1.T.A["FFS_RATE2"], False)
        m.pause()
        m.write(g.eat("ffe_tn"), struct.pack("<H", 0))       # a new game
        m.write(g.eat("ffe_tgo"), b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        s0 = g.state()
        c = dict(cam=g.word(g.eat("ffe_cam")), dir=(m.read(g.eat("ffe_cdir"), 1)[0] ^ 0x80) - 0x80,
                 since=g.word(g.eat("ffe_since")))
        j = ffcam.Judge(d)
        n, bad, synced, clips, said = 0, 0, 0, 0, []
        for i in range(0, len(inputs), RUN):
            chunk = inputs[i:i + RUN]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
            m.write(g.eat("ffe_tgo"), b"\3")
            m.run()
            while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                m.advance(frames=20)
            m.pause()
            for cam, line, av, fl, tct in TCAM.iter_unpack(m.read(g.eat("ffe_tlog"), TCAM.size * len(chunk))):
                cam0 = c["cam"]
                want = ffcam.step(d, c, line, av, bool(fl & 0x80), bool(fl & 1), tct if fl & 2 else None)
                clips += bool(fl & 2)
                if want != cam:
                    bad += 1
                    if len(said) < 6:
                        said.append("image %d: the guest's view is at line %d, the rule's at %d (from %d; line %d, "
                                    "speed %.2f %s, flags %02x, clip %d; %s)"
                                    % (n, cam, want, cam0, line, av / 256, "up" if fl & 0x80 else "down", fl, tct, c["why"]))
                    c["cam"] = cam                        # (go on from the guest's)
                j.image(n, cam0, cam, line, fl & 1, c["why"])
                n += 1
            got = list(SNAP.unpack(now(g)))[:len(FIELDS)]
            want = snaps[i + len(chunk) - 1]
            synced += got == [v & 0xFFFF if k in "H" else v for v, k in zip(want, "iihhHHHHHIHHHHHHHI")]
        s1 = g.state()
        print("==== %s: the camera against the rule (tests/flipper/ffcam.py), a played game replayed at half refresh"
              % card)
        print("     %d images, %d with a clip's camera: the guest's top line is not the rule's on %d"
              % (n, clips, bad))
        print("     " + j.report())
        for line in said + j.said[:8]:
            print("       " + line)
        print("     the guest's game against the model's at each script's end: %d of %d the same; "
              "%d retraces missed in %d frames"
              % (synced, (len(inputs) + RUN - 1) // RUN, s1["miss"] - s0["miss"], s1["frames"] - s0["frames"]))
        m.write(g.eat("ffe_tgo"), b"\0")
        m.run()
        m.key("Escape"); m.advance(frames=30)
    return not bad and j.ok()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--steps", type=int, default=60000)
    ap.add_argument("--cost", action="store_true", help="what a step costs")
    ap.add_argument("--frames", action="store_true", help="the frame with the real ball, replayed")
    ap.add_argument("--poses", action="store_true", help="what a flipper's change of pose costs")
    ap.add_argument("--played", action="store_true", help="the played game's frames against the picture")
    ap.add_argument("--camera", action="store_true", help="the camera against its rule, image by image")
    ap.add_argument("--images", type=int, default=360, help="with --played: images a rate")
    a = ap.parse_args()
    build()
    ok = True
    for c in a.cards:
        if a.camera:
            ok = camera(c, a.images if a.images != 360 else 6144) and ok
        elif a.played:
            ok = played(c, a.images) and ok
        elif a.poses:
            poses(c)
        elif a.cost:
            cost(c)
        elif a.frames:
            frames(c)
        else:
            ok = trace(c, a.steps) and ok
    sys.exit(0 if ok else 1)
