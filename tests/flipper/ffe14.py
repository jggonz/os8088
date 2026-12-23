#!/usr/bin/env python3
"""Floppy Flipper: THE TABLES TAKEN IN TURN on one engine (FLIPPER-SPEC 85).

Not a suite row. The engine is fetched once and stays; each launch lays another
table's code in it and links it. This plays Event Horizon, 640K, Event Horizon and
640K again without the package leaving, both of them on one 720KB disk, and holds
each launch to its model step for step (ffe2.py's and ffk2.py's traces, short
ones): whatever one table left in the engine would show in the next. Between them
it goes back to the window and picks the other with the arrow key, and at the end
says what each launch claimed.

    python3 tests/flipper/ffe14.py [--steps N]

The machine is MartyPC's Hercules one with 720KB drives. The build is the test
engine's (make BUILD=build/fftest FFTEST=1); FF_NOBUILD=1 as ffe2.py.
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
AE = ffe1.T.A              # (tools/ffk640.py puts 640K's names in fftable's place)
import ffk2                # noqa: E402
AK = ffe1.T.A

CARD = "herc"
MACHINE = "os8088_5150_herc_sb_720_gla"


def pick(ui, g, want):
    """The table `want` (the disk's order) chosen in the window's list, by its keys."""
    m, sel = ui.m, g.at("ff_sh") + ffe1.T.A["FFSB_SEL"]
    for _ in range(4):
        if m.read(sel, 1)[0] == want:
            return
        m.key("ArrowDown" if m.read(sel, 1)[0] < want else "ArrowUp")
        m.advance(frames=400)
    raise SystemExit("the list does not go to table %d" % want)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cards", nargs="*", help="herc, the one card there is a 720KB machine of")
    ap.add_argument("--steps", type=int, default=3000)
    a = ap.parse_args()
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make", "BUILD=build/fftest", "FFTEST=1", "build/fftest/flipper.o88",
                        "build/fftest/EVENTHZN.FFT", "build/fftest/K640.FFT"], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
    ffe1.B = ffe2.TEST
    img = ffe2.TEST / "both720.img"
    subprocess.run([sys.executable, "tools/os88disk.py", "--size", "720", "-o", str(img), "--folder", "SYSTEM/APPDATA"]
                   + [str(ffe2.TEST / n) for n in ("EVENTHZN.FFT", "K640.FFT", "flipper.o88")],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    eh, k6 = ffe2.record(CARD, a.steps)[0], ffk2.record(CARD, a.steps)[0]
    ok = True
    with os88ui.boot("build/os8088-720.img", apps=str(img), machine=MACHINE, quick=True) as ui:
        m = ui.m
        gs = [ffe1.Game(ui, CARD)]
        gs.append(ffk2.Game.__new__(ffk2.Game))
        gs[1].__dict__.update(gs[0].__dict__)
        gs[1].e = {**ffe1.syms("ffeng"), **ffe1.syms(ffk2.Game.TABLE)}
        for turn, i in enumerate((0, 1, 0, 1)):
            g, ffe1.T.A = gs[i], (AE, AK)[i]
            pick(ui, g, i)
            secs = g.start()
            n, bad = (ffe2.play(g, eh) if i == 0 else ffk2.play(g, k6))
            m.pause()
            kb = m.read(g.at("ff_need") + 2, 1)[0] * 2
            claims = struct.unpack("<8H", m.read(g.at("ff_claims"), 16))
            print("  %-13s launch %d: %.1f s, %d reads; %d steps %s; %d claims, the window's figure %dKB; engine at %05X"
                  % (("Event Horizon", "640K")[i], turn + 1, secs[0], secs[3], n, "matched" if not bad else "WRONG: %s" % bad,
                     sum(c != 0 for c in claims), kb, g.ebase))
            ok &= not bad
            m.run()
            m.key("Escape")
            m.advance(frames=400)
    print("all matched" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
