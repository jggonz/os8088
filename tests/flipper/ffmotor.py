#!/usr/bin/env python3
"""The disk's motor through a launch (docs/FLIPPER-SPEC.md 117.8).

    python3 tests/flipper/ffmotor.py [eh|k640|esc] [vga|cga|herc]

The machine is stopped at each int 13h call of a launch, "ready", and at its first frame, and the BIOS's own count is
read (0040:0040, the ticks the motor may turn yet; 0040:003F, which motor does). Between the launch's own reads the motor
never stops, though the unpacking between two of them is longer than the two seconds the BIOS gives it; the count is never
over the BIOS's 37 when a read is asked for, so it was put back; and at the first frame it is no longer than that either.
Red with ff_unz's hold taken out: the count is 0 at two or three of the reads.
"""
import os
import shutil
import struct
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffload              # noqa: E402


def main():
    table = next((x for x in sys.argv[1:] if x in ffload.TABLES), "k640")
    card = next((x for x in sys.argv[1:] if x in ffe1.MACHINE), "vga")
    os.chdir(ROOT)
    img, _, code = ffload.TABLES[table]
    ffe1.Game.TABLE = code
    home = ROOT / ("build/flipper/motor-%d.img" % os.getpid())
    home.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "build" / img, home)
    try:
        with os88ui.boot("build/os8088-360.img", apps=str(home), machine=ffe1.MACHINE[card], quick=True) as ui:
            g = ffe1.Game(ui, card)
            m = g.m
            M.until(m, lambda _: (g.rebase(), m.read(g.at("ff_pre"), 1)[0])[1] >= 5, "the window ready", guest=120)
            M.guest_sleep(m, 4)
            g.rebase()
            m.pause()
            off, seg = struct.unpack("<HH", m.read(0x13 * 4, 4))
            i13, first, done = (seg << 4) + off, g.at("..@ff_t_read0"), g.at("..@ff_t_loaded")
            m.bp_exec(i13, first, done)
            m.run()
            m.key("Enter")
            seen, own = [], False
            while True:
                assert m.wait_stop(120) == "breakpoint", "the launch did not reach its first frame"
                r = m.regs()
                at, (which, count) = (r["cs"] << 4) + r["ip"], m.read(0x43F, 2)
                if at == first:
                    own = True                     # (what comes before is the question whose disk is in)
                elif own:
                    seen.append((count, bool(which & 15), at == done))
                if at == done:
                    break
                m.run()
            m.bp_exec()
    finally:
        home.unlink(missing_ok=True)
    calls = seen[1:-1]                             # (its first may find the motor stopped)
    stopped = sum(not c or not on for c, on, _ in calls)
    high = max(c for c, _, _ in seen)
    ok = len(calls) > 5 and not stopped and high <= 37
    print("ffmotor: %s, %s: %d calls after the first, the count at them %s; at the first frame %d: %s" % (
        table, card, len(calls), " ".join(str(c) for c, _, _ in calls), seen[-1][0],
        "right" if ok else "WRONG: %d with the motor stopped, the highest count %d" % (stopped, high)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
