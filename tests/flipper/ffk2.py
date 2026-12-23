#!/usr/bin/env python3
"""Floppy Flipper's 640K: the guest's physics against its model, STEP FOR STEP.

Not a suite row. docs/plans/floppy-flipper/k640/ksim.py is the specification
and apps/flipper/ffk640.inc, ffk640r.inc and the shared half of ffphys.inc its
port (FLIPPER-SPEC 73); this is tests/flipper/ffe2.py for that table. One input
script goes through both, and EVERY value of the model's snapshot - 28 fields
- with the step count and the step's own events must be the same after EVERY
step. No tolerance.

The script is ktrace.py's: scripted games one after another, nudged and tilted
now and then. 60,000 steps at 140 a second (VGA), 20,000 at 120 (CGA) and at
100 (Hercules) unless --steps says.

    python3 tests/flipper/ffk2.py [vga|cga|herc ...] [--steps N]
    python3 tests/flipper/ffk2.py cga --cost     # what a step costs, by ffe2's own way
    python3 tests/flipper/ffk2.py vga --played   # the glass against the picture, with real keys

FF_NOBUILD=1: the test tree (build/fftest) is there already.
"""
import argparse
import json
import os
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
import ffe2                # noqa: E402
import ffk640              # noqa: E402

T = ffk640.describe()       # (from here ffe1's Picture is 640K's)
KDIR = ROOT / "docs/plans/floppy-flipper/k640"
TEST = ROOT / "build/fftest"
RATE = T.RATES
STEPS = {"vga": 60000, "cga": 20000, "herc": 20000}
SEEDS = {"vga": 8, "cga": 8, "herc": 382}     # ktrace.py's pair, which between them cross every event
BATCH = 128                                   # ffeng.asm's FFE_TBATCH for this table
FIELDS = ["x", "y", "vx", "vy", "state", "timer", "fp0", "fp1", "fp2", "fp3", "pch", "pcv", "bug", "score", "drops",
          "gate", "ball", "mode", "mode_t", "cards", "lit", "turbo", "heat", "clip", "progs", "kb", "found|dlit|kick",
          "parts|bugn"]

RECORD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import ktrace, ksim
steps, seed, rate = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
n, marks, r0, s0 = [0], [], ksim.KSim.reset, ksim.KSim.step
def reset(self):
    marks.append(n[0]); r0(self)
def step(self, k):
    n[0] += 1; s0(self, k)
ksim.KSim.reset, ksim.KSim.step = reset, step
S, keys, snaps, events, kinds = ktrace.record(steps, seed, rate)
w = len(snaps) // len(keys)
json.dump([keys, [snaps[i * w:i * w + w] for i in range(len(keys))], events, sorted(set(marks)),
           sorted(map(str, kinds)), len(ksim.EV_NAMES)], sys.stdout)
'''


def record(card, steps):
    """-> ([[inputs, [snapshot + events], kinds, None] a game], the events'
    names met, how many there are). A new game is a new batch: ffe_tbatch
    resets the model where the script did."""
    out = subprocess.run([sys.executable, "-c", RECORD, str(KDIR), str(steps), str(SEEDS[card]), str(RATE[card])],
                         check=True, capture_output=True, text=True).stdout
    keys, snaps, events, marks, kinds, n = json.loads(out)
    marks = [m for m in marks if m < len(keys)] + [len(keys)]
    games = [[keys[a:b], [[s, e] for s, e in zip(snaps[a:b], events[a:b])],
              [sorted({v >> 8 for v in e}) for e in events[a:b]], None] for a, b in zip(marks, marks[1:]) if b > a]
    return games, kinds, n


class Game(ffe1.Game):
    """The game's window open on 640K's own floppy: its engine's symbols."""

    def __init__(self, ui, card):
        super().__init__(ui, card)
        self.e = ffe1.syms("ffk640")


def build():
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make", "BUILD=build/fftest", "FFTEST=1", "build/fftest/k640-360.img"],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.B = TEST


def boot(card):
    return os88ui.boot("build/os8088-360.img", apps=str(TEST / "k640-360.img"), machine=ffe1.MACHINE[card],
                       quick=True)


def reader(g):
    """bytes of a logged step -> (the 28 values, as KSim.snapshot packs them,
    the step count's low word, its events)."""
    x = g.e["ffs_x"]
    size = g.e["ffs_ev"] + 16 - x
    at = {n: g.e["ffs_" + n] - x for n in (
        "y vx vy state timer fp pch pcv bug_i bug_on score drops gate ball mode mode_t cards lit turbo heat clip progs "
        "kb found dlit kickback parts bugn t nev ev").split()}
    U = struct.unpack_from

    def read(b, o):
        w = lambda n, i=0: U("<H", b, o + at[n] + 2 * i)[0]       # noqa: E731
        s = lambda n: U("<h", b, o + at[n])[0]                    # noqa: E731
        d = lambda n: U("<i", b, o + at[n])[0]                    # noqa: E731
        c = [w("cards", i) for i in range(5)]
        snap = [U("<i", b, o)[0], d("y"), s("vx"), s("vy"), w("state"), s("timer")] + [w("fp", i) for i in range(4)] + [
            w("pch"), s("pcv"), w("bug_i") | w("bug_on") << 4, d("score"), d("drops"), w("gate"), w("ball"), w("mode"),
            w("mode_t"), c[0] | c[1] << 2 | c[2] << 4 | c[3] << 6 | c[4] << 8, w("lit"), w("turbo"), w("heat"), w("clip"),
            w("progs"), w("kb"), w("found") | w("dlit") << 5 | w("kickback") << 6, w("parts") | w("bugn") << 4]
        n = w("nev") // 2
        return snap, w("t"), n, [w("ev", i) for i in range(min(n, 8))]
    return size, read


def play(g, games, cost=None):
    """Every game's inputs through the guest, a batch at a time. -> (steps
    compared, the first mismatch or None). (ffe2.play for this snapshot)"""
    m = g.m
    stop = g.eat("..@ffe_t_tbatch")
    size, read = reader(g)
    done = 0
    for inputs, want, kinds, _ in games:
        for i in range(0, len(inputs), BATCH):
            chunk = inputs[i:i + BATCH]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_tgo"), bytes([1 if i else 2]))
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
                snap, t, n, ev = read(log, j * size)
                ws, we = want[i + j]
                bad = [(f, a, b) for f, a, b in zip(FIELDS, ws, snap) if a != b]
                if t != (i + j + 1) & 0xFFFF:
                    bad.append(("t", (i + j + 1) & 0xFFFF, t))
                if n != len(we) or ev != we[:8]:
                    bad.append(("events", we, ev))
                if bad:
                    return done + j, dict(step=i + j, key=chunk[j], fields=bad, before=want[i + j - 1] if i + j else None)
            done += len(chunk)
    m.pause()
    m.write(g.eat("ffe_tgo"), b"\0")
    m.bp_exec()
    m.run()
    return done, None


def trace(card, steps):
    games, kinds, every = record(card, steps)
    with boot(card) as ui:
        g = Game(ui, card)
        print("     load, Enter to the first frame: %.1f s (%.1f in reads, %.1f unpacking, %d reads)" % g.start())
        n, bad = play(g, games)
        print("==== %s, %d steps a second: %d steps in %d game(s) compared, every one of %d values and its events"
              % (card, RATE[card], n, len(games), len(FIELDS)))
        print("     the script met %d of the model's %d events, and the clips: %s"
              % (sum(k.isdigit() for k in kinds), every, " ".join(k for k in kinds if not k.isdigit())))
        if bad:
            print("  MISMATCH at step %d (input %02x): %s" % (bad["step"], bad["key"], ", ".join(
                "%s model %s guest %s" % f for f in bad["fields"])))
            print("     the step before: %s" % dict(zip(FIELDS, (bad["before"] or [[]])[0])))
            return False
        print("     all matched")
        g.m.key("Escape")
        g.m.advance(frames=30)
    return True


def normals(g):
    m = g.m
    m.pause()
    while g.word(g.eat("ffp_nfi")) < 8:           # (four flippers' faces: FLIPPER-SPEC 37)
        m.run(); m.advance(frames=120); m.pause()
    m.run()


def cost(card, steps):
    """tests/flipper/ffe2.py's --cost, its marks and its classes, on this
    table: the engine's labels are the same ones."""
    ffe2.record = lambda c, n: record(c, n)[:1]
    ffe2.boot, ffe2.play, ffe2.normals, ffe1.Game = boot, play, normals, Game
    ffe2.cost(card, steps)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--cost", action="store_true")
    a = ap.parse_args()
    build()
    ok = True
    for c in a.cards:
        if a.cost:
            cost(c, a.steps or 4096)
        else:
            ok = trace(c, a.steps or STEPS[c]) and ok
    sys.exit(0 if ok else 1)
