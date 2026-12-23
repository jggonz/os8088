#!/usr/bin/env python3
"""Floppy Flipper: THE BLANK A FRAME WAITS FOR IS THE ONE IT TAKES (FLIPPER-SPEC 87.2).

    python3 tests/flipper/ffe16.py [vga]

A VGA is given the view's address before the wait, so the next blank shows it: were
that blank waited out as another's, the view alone would change in it, a refresh before
the ball and the sprites. It was, for a wait entered in the last line before the blank -
a frame in about 5,000. So the wait (ffe_vrown) is entered here at every 20 clocks of
the last 1,000 before one - the CPU is held in a loop of its own until then, its
registers put back - and has to take that one, each time.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88ui              # noqa: E402
import ffe1                # noqa: E402

REFRESH = 68096                                    # CPU clocks, MartyPC's VGA in this mode
REGS = ("ax", "bx", "cx", "dx", "si", "di", "bp", "sp", "ss", "ds", "es", "flags")


def main():
    if not os.environ.get("FF_NOBUILD"):
        import subprocess
        subprocess.run(["make", "build/flipper360.img"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    with os88ui.boot("build/os8088-360.img", apps="build/flipper360.img", machine=ffe1.MACHINE["vga"], quick=True) as ui:
        g = ffe1.Game(ui, "vga")
        g.start()
        m = g.m
        g.setting("Digit1", ffe1.T.A["FFS_RATE2"], False)
        own, rose, spin = g.eat("ffe_vrown"), g.eat("ffe_vr.rose"), g.e["ffe_cal"]
        m.write(g.eat("ffe_cal"), b"\\xEB\\xFE")     # (a word of the launch's: jmp $)
        m.bp_exec(own, rose)

        def go():
            m.run()
            assert m.wait_stop(60) == "breakpoint"
            q = m.regs()
            return q["cs"] * 16 + q["ip"], q, m.status()["cycles"]

        last, seen, k, res = 0, 0, 0, []
        while k < 50:
            p, q, c = go()
            if p == rose:
                last, seen = c, seen + 1
                continue
            left = (last - c) % REFRESH                # to where the next one is noticed
            if seen < 20 or not 1500 < left < 14000:
                continue
            m.cmd(cmd="park", cs=q["cs"], ip=spin)
            while m.status()["cycles"] < c + left - 20 * k - 14:
                m.step()
            m.cmd(cmd="park", cs=q["cs"], ip=g.e["ffe_vrown"])
            for r in REGS:
                m.setreg(r, q[r])
            at = m.status()["cycles"]
            m.bp_exec(rose)
            last = go()[2]
            m.bp_exec(own, rose)
            res.append((c + left - at, last - at))
            k += 1
        m.bp_exec()
        m.run()
    bad = [a for a, b in res if b > a + 8000]
    print("==== vga: a wait entered %d to %d clocks before the blank, %d times: %s" % (
        min(a for a, _ in res), max(a for a, _ in res), len(res), "it is the one taken" if not bad else "MISSED at %s" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
