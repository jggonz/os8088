#!/usr/bin/env python3
"""Floppy Flipper E2: the guest's physics against the model, STEP FOR STEP.

Not a suite row. docs/plans/floppy-flipper/sim/ffsim.py is the specification
and apps/flipper/ffphys.inc its port; this plays one input script through
both and requires EVERY value of the model's snapshot to match after EVERY
step (x, y, vx, vy, level, state, the three flippers, score, drops, gate,
ball, mode, locks, mult, and the step count). A mismatch is a bug in the
port - there is no tolerance.

The script is the model's own autoplayer's (sim/checks.py's Auto, with
nudges thrown in, as sim/make_trace.py records it): whole games, at the
card's step rate - 140 a second on VGA, 120 on CGA, 100 on Hercules - one
game after another until the steps asked for are played.

The guest is the TEST engine (make FFTEST=1, into build/fftest/): its
FFE_FRAME runs a batch of steps from input bytes this script writes into it
and logs each step's snapshot; the shipped engine has none of that.

    python3 tests/flipper/ffe2.py [vga|cga|herc ...] [--steps N]
    python3 tests/flipper/ffe2.py cga --cost          # what a step costs
    python3 tests/flipper/ffe2.py cga --frames        # the frame, the camera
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

SIM = ROOT / "docs/plans/floppy-flipper/sim"
TEST = ROOT / "build" / "fftest"
RATE = {"vga": 140, "cga": 120, "herc": 100}
FIELDS = ["x", "y", "vx", "vy", "level", "state", "fp0", "fp1", "fp2", "score",
          "drops", "gate", "ball", "mode", "locks", "mult"]
SNAP = struct.Struct("<iihhHHHHHIHHHHHHH")          # the 16, and the step count's low word
BATCH = 256

# The model's trace, made in a process of its own: sim/ has modules whose
# names tools/ also uses.
RECORD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
rate, steps, seed = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
games = []
left = steps
while left > 0:
    S = checks.new_sim(K=ffsim.build_constants(rate))
    A = checks.Auto(S, seed=seed)
    r = 12345 + seed
    inputs, snaps, kinds, over = [], [], [], 0
    while left > 0 and over < 300:
        k = A.keys()
        r = (r * 1103515245 + 12345) & 0x7FFFFFFF
        if (r >> 8) % 5000 == 0:
            k |= (ffsim.K_NL, ffsim.K_NR, ffsim.K_NU)[(r >> 20) % 3]
        S.step(k)
        inputs.append(k)
        snaps.append(list(S.snapshot()) + [S.t & 0xFFFF])
        kinds.append(sorted(set(e >> 8 for e in S.ev)))
        over += S.state == ffsim.ST_OVER
        left -= 1
    games.append([inputs, snaps, kinds])
    seed += 1
json.dump(games, sys.stdout)
'''


def record(card, steps, seed=7):
    out = subprocess.run([sys.executable, "-c", RECORD, str(SIM), str(RATE[card]), str(steps), str(seed)],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def build():
    subprocess.run(["make", "BUILD=build/fftest", "FFTEST=1", "build/fftest/flipper360.img"],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.B = TEST


def boot(card):
    ui = os88ui.boot("build/os8088-360.img", apps=str(TEST / "flipper360.img"),
                     machine=ffe1.MACHINE[card], quick=True)
    return ui


def play(g, games, cost=None):
    """Every game's inputs through the guest, a batch at a time. -> (steps
    compared, the first mismatch or None)."""
    m = g.m
    stop = g.eat("..@ffe_t_tbatch")
    done = 0
    for inputs, snaps, kinds in games:
        first = True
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
            log = m.read(g.eat("ffe_tlog"), len(chunk) * SNAP.size)
            for j in range(len(chunk)):
                got = list(SNAP.unpack_from(log, j * SNAP.size))
                want = [v & 0xFFFF if n in "HI" and f != "score" else v
                        for v, n, f in zip(snaps[i + j], SNAP.format.lstrip("<"), FIELDS + ["t"])]
                if got != want:
                    bad = [(f, w, gt) for f, w, gt in zip(FIELDS + ["t"], want, got) if w != gt]
                    return done + j, dict(step=i + j, key=chunk[j], fields=bad,
                                          before=snaps[i + j - 1] if i + j else None)
            done += len(chunk)
    m.pause()
    m.write(g.eat("ffe_tgo"), b"\0")
    m.bp_exec()
    m.run()
    return done, None


def trace(card, steps):
    games = record(card, steps)
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        n, bad = play(g, games)
        kinds = sorted(set(k for gm in games for ks in gm[2] for k in ks))
        print("==== %s, %d steps a second: %d steps in %d game(s) compared, every one of %d values"
              % (card, RATE[card], n, len(games), len(FIELDS) + 1))
        print("     events the script raised: %d kinds of the model's 38" % len(kinds))
        if bad:
            print("  MISMATCH at step %d (input %02x): %s" % (bad["step"], bad["key"],
                  ", ".join("%s model %d guest %d" % f for f in bad["fields"])))
            print("     the step before: %s" % dict(zip(FIELDS, bad["before"] or [])))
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


def cost(card, steps=4096):
    """What a step costs: clocks between ffp_step's entry and its return, by
    logged breakpoints, each step classed by what it met."""
    games = record(card, steps)
    with boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        marks = {g.eat("..@ffp_t_step0"): "s0", g.eat("..@ffp_t_step1"): "s1",
                 g.eat("..@ffp_t_wall"): "wall", g.eat("..@ffp_t_fhit"): "flip",
                 g.eat("..@ffp_t_ball0"): "ball", g.eat("..@ffe_t_tbatch"): "end",
                 g.eat("..@ffp_t_ball1"): "b1", g.eat("..@ffp_t_flip0"): "f0",
                 g.eat("..@ffp_t_flip1"): "f1"}
        rows, sub = [], {"before the ball's step": [], "forces and the move": [],
                         "the three flippers' tests": [], "the moon, regions, gate": [], "the rules": []}

        def one(g, n, kinds):
            with M.bp_trace(m, *marks, log=True, cap=200000) as tr:
                m.run()
                while not [h for h in tr.hits if marks.get(h["addr"]) == "end"]:
                    m.advance(frames=10)
            m.pause()
            t0, kind, at = None, None, {}
            for h in tr.hits:
                n_ = marks.get(h["addr"])
                at[n_] = h["cycles"]
                if n_ == "s1" and t0 is not None and kind == "free" and "f1" in at and at.get("ball", 0) > t0:
                    sub["before the ball's step"].append(at["ball"] - t0)
                    sub["forces and the move"].append(at["f0"] - at["ball"])
                    sub["the three flippers' tests"].append(at["f1"] - at["f0"])
                    sub["the moon, regions, gate"].append(at["b1"] - at["f1"])
                    sub["the rules"].append(h["cycles"] - at["b1"])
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
        print("==== %s%s" % (card, "  (VGA: FLOORS - MartyPC charges no ISA wait states)" if card == "vga" else ""))
        # (an input a FRAME at either rate: every refresh draws two images of
        # two steps each, both on the frame's keys)
        for rate, key, on, per in (("ball at half refresh", "Digit1", False, steps),
                                   ("ball at every refresh", "Digit2", True, steps)):
            out = subprocess.run([sys.executable, "-c", RECORD2, str(SIM), str(RATE[card]),
                                  str(images), str(per)], check=True, capture_output=True, text=True).stdout
            inputs, snaps = json.loads(out)
            g.setting(key, ffe1.T.A["FFS_RATE2"], on)
            m.pause()
            m.write(g.eat("ffe_tn"), struct.pack("<H", 0))       # a new game
            m.write(g.eat("ffe_tgo"), b"\2")
            m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
            assert m.wait_stop(60) == "breakpoint"
            m.bp_exec()
            s0 = g.state()
            cams, hits, synced = [], [], 0
            for i in range(0, len(inputs), BATCH):
                chunk = inputs[i:i + BATCH]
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
                cams += list(struct.unpack("<%dH" % len(chunk), m.read(g.eat("ffe_tlog"), 2 * len(chunk))))
                got = list(SNAP.unpack(m.read(g.eat("ffs_x"), SNAP.size)))[:16]
                want = snaps[i + len(chunk) - 1]
                synced += got == [v & 0xFFFF if n in "H" else v for v, n in zip(want, "iihhHHHHHIHHHHHH")]
            s1 = g.state()
            parts = ffe1.frame_parts(hits)
            live = [j for j, v in enumerate(parts["path"]) if v]     # (not the held frames between scripts)
            ffe1.table(rate, {k: [v[j] for j in live] for k, v in parts.items()})
            print("    missed retraces %d, waits that gave up %d, in %d frames"
                  % (s1["miss"] - s0["miss"], s1["tos"] - s0["tos"], s1["frames"] - s0["frames"]))
            print("    the guest's game against the model's at each script's end: %d of %d the same"
                  % (synced, (len(inputs) + BATCH - 1) // BATCH))
            # the camera: direction reversals, and the most inside any 12 frames
            turns, last = [], 0
            for j in range(1, len(cams)):
                d = (cams[j] > cams[j - 1]) - (cams[j] < cams[j - 1])
                if d and last and d != last:
                    turns.append(j)
                if d:
                    last = d
            worst = max([sum(1 for t in turns if j <= t < j + 12) for j in range(len(cams))] or [0])
            print("    camera: %d reversals in %d frames; the most inside 12 frames: %d%s"
                  % (len(turns), len(cams), worst, "  JUDDER" if worst >= 2 else ""))
            m.write(g.eat("ffe_tgo"), b"\0")
            m.run()
        m.key("Escape"); m.advance(frames=30)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--steps", type=int, default=60000)
    ap.add_argument("--cost", action="store_true", help="what a step costs")
    ap.add_argument("--frames", action="store_true", help="the frame with the real ball, replayed")
    a = ap.parse_args()
    build()
    ok = True
    for c in a.cards:
        if a.cost:
            cost(c)
        elif a.frames:
            frames(c)
        else:
            ok = trace(c, a.steps) and ok
    sys.exit(0 if ok else 1)
