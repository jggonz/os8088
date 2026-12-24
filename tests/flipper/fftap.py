#!/usr/bin/env python3
"""Floppy Flipper: A SHIFT TAPPED, however short (FLIPPER-SPEC 100).

    python3 tests/flipper/fftap.py [vga|cga|herc ...] [--table eh|k640] [--taps N]

The shipped engine, the ball put on the flipper that is tapped, so its image is the long
one a sampler is blind in. TAPS taps of each Shift, held 5 to 25 ms, going down at TAPS
places spread over a frame; then the same with "The arrows flip" chosen. A tap counts when
the model was handed the key AND the flipper left its rest. And a key held is let go when
it was: HELD holds of 200 ms, each over in the first frame that begins after its release.
"""
import argparse
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("OS88_BOOTCACHE", "0")
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402

HELD = 10


def run(card, table, taps):
    import fffeel
    import ffe1
    import ffe10
    import ffe6
    img, fl, ball_r, A = fffeel.table_of(table, Path(os.environ.get("FF_BUILD") or ROOT / "build"))
    ok = True
    with os88ui.boot("build/os8088-360.img", apps=str(img), machine=ffe1.MACHINE[card], quick=True) as ui:
        old9 = ui.m.read(9 * 4, 4)
        g = ffe10.launch(ui, card)
        m, end = g.m, g.eat("..@ffe_t_end")
        byte = lambda n: m.read(g.eat(n), 1)[0]                                       # noqa: E731
        m.bp_exec(end)

        def frame(n=1):
            for _ in range(n):
                ffe10.step(g)

        def secs(s):
            m.advance(cycles=int(s * M.GUEST_HZ))
        frame(8)
        m.key("Enter")
        frame(90)
        m.write(g.eat("ffe_set"), bytes([byte("ffe_set") & ~A["FFS_RATE2"]]))
        fr = 2.0 / {"vga": 70, "cga": 60, "herc": 50}[card]
        lay = {}
        for name, which, key, x, y, vx, vy in fffeel.spots(fl, ball_r):
            if name == "lying" and key not in lay:
                lay[key] = (x, y, next(i for i, f in enumerate(fl) if f["name"] == which))
        at = lambda i: struct.unpack("<H", m.read(g.eat("ffs_fp") + 2 * i, 2))[0]     # noqa: E731

        def ready(key):
            x, y, i = lay[key]
            for n in range(40):
                m.write(g.eat("ffs_state"), b"\0\0")
                m.write(g.eat("ffs_level"), b"\0\0")
                m.write(g.eat("ffs_x"), struct.pack("<iihh", x * 256, y * 256, 0, 0))
                frame()
                if n > 1 and not at(i) and not byte("ffe_in") & 3:
                    return i
            raise AssertionError("the flipper did not come to its rest")
        for arrows in (0, 1):
            o = byte("ffe_opt")
            m.write(g.eat("ffe_opt"), bytes([o | A["FFYO_KEYS2"] if arrows else o & ~A["FFYO_KEYS2"]]))
            for key, bit in (("ShiftLeft", A["FFI_LEFT"]), ("ShiftRight", A["FFI_RIGHT"])):
                lost, still = [], []
                for n in range(taps):
                    i = ready(key)
                    hold, phase = .005 + .001 * (n * 8 % 21), n / taps
                    m.bp_exec()
                    secs(phase * fr + 1e-6)
                    m.key(key, down=True, up=False)
                    secs(hold)
                    m.key(key, down=False, up=True)
                    m.bp_exec(end)
                    seen = moved = False
                    for _ in range(4):
                        frame()
                        seen, moved = seen or bool(byte("ffe_in") & bit), moved or bool(at(i))
                    if not (seen and moved):
                        lost.append("%d ms at %.2f" % (hold * 1000 + .5, phase))
                for n in range(HELD):
                    ready(key)
                    m.key(key, down=True, up=False)
                    frame(3)
                    m.bp_exec()
                    secs(.12 + n / HELD * fr)
                    m.key(key, down=False, up=True)
                    m.bp_exec(end)
                    frame(3)                       # (the frame at hand; the one that begins after it; and a late one)
                    if byte("ffe_in") & bit:
                        still.append(n)
                good = not lost and not still
                ok = ok and good
                print("     %-10s %s %d taps, %d lost%s; %d held, %d of them let go late   %s"
                      % (key, "(the arrows flip)" if arrows else "                 ", taps, len(lost), " (%s)" % ", ".join(lost[:6]) if lost else "",
                         HELD, len(still), "yes" if good else "NO"))
        ours = m.read(9 * 4, 4) != old9
        left = ffe6.leaves(g)
        back = left and m.read(9 * 4, 4) == old9
        ok = ok and back
        print("     int 09h is %s while it runs, and on leaving the vector is as it was   %s" % ("the game's" if ours else "the kernel's", "yes" if back else "NO"))
    print("==== %s, %s: %s" % (card, table, "every tap is a flip" if ok else "DOES NOT HOLD"))
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--table", choices=("eh", "k640"), default="k640")
    ap.add_argument("--taps", type=int, default=40)
    a = ap.parse_args()
    sys.exit(0 if all([run(c, a.table, a.taps) for c in a.cards]) else 1)
