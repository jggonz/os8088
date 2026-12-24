#!/usr/bin/env python3
"""Floppy Flipper's window, moved and covered (FLIPPER-SPEC 57.3, 57.9): the kernel puts its
pixels back instead of asking for them, so they must be what the window would draw.

    python3 tests/flipper/ffwin.py [vga|cga|herc] [--ega]

  drag    dragged by 8 across and 1 UP (a CGA has room for no more) - the apron's pattern repeats every four rows, so a
          pattern laid by the screen's rows is wrong here - the replayed pixels are the ones
          that stood, and a fresh paint over them changes none
  raise   another window brought in front and this one raised again: its paint is NOT called,
          and the pixels are the same. A CGA's Disk window is the whole screen, so the way back
          is the Dock, and under an open Dock the kernel uses no cache (SPEC.md 30.6.1): there
          the check is that one was TAKEN, and that the paint puts the same pixels
  launch  the promise is withdrawn while a launch is on, and made again when the game ends
FF_NOBUILD=1: build/ is there already. --ega: under a VIDEO=ega kernel (a tree of its own).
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
import os88geom as G       # noqa: E402
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402

A = ffe1.T.A
SAVEU = 32
W, H = A["FFSH_CW"], {"vga": A["FFSH_HT"], "herc": A["FFSH_HM"], "cga": A["FFSH_HS"]}
bad = []


def say(what, ok, got=""):
    print("  %-62s %s%s" % (what, "ok" if ok else "FAIL", "" if ok else "  %s" % (got,)), flush=True)
    if not ok:
        bad.append(what)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("card", nargs="?", default="vga", choices=("vga", "cga", "herc"))
    ap.add_argument("--ega", action="store_true")
    ap.add_argument("--shot", help="write the face here")
    a = ap.parse_args()
    B = Path(os.environ.get("FF_TESTDIR") or ROOT / "build")
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make", "build/flipper360.img", "build/os8088-360.img"], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
    ffe1.B = B
    system, h = "build/os8088-360.img", H[a.card]
    if a.ega:
        import os88build
        t = os88build.tree("VIDEO=ega").apply()
        system, h = t.img("os8088-360.img"), A["FFSH_HM"]
    with os88ui.boot(system, apps=str(B / "flipper360.img"), machine=ffe1.MACHINE[a.card], quick=True) as ui:
        g = ffe1.Game(ui, a.card)
        m = g.m

        def win():
            return ui.window("Floppy Flipper")

        def flags():
            return g.word(m.sym("wm_wins") + g.wini * G.WIN_SIZE + G.W_FLAGS)

        def still():
            ui.mo.to(2, 24)
            ui.settle()

        def face():
            """The content's pixels, the pointer out of the way."""
            still()
            w = win()
            x, y = w.x + 1, w.y + w.h - 1 - h
            if a.card == "vga":
                fw, _, d = m.fbuf(0)
                return b"".join(d[(r * fw + x) * 3:(r * fw + x + W) * 3] for r in range(y, y + h))
            return b"".join(bytes(r[x:x + W]) for r in m.vram(None)[2][y:y + h])

        def differ(p, q):
            n = 3 if a.card == "vga" else 1
            d = [i // n for i in range(0, len(p), n) if p[i:i + n] != q[i:i + n]]
            return "%d pixels, the first at %s" % (len(d), divmod(d[0], W)[::-1]) if d else ""

        first = face()
        if a.shot:
            fw, fh, d = m.fbuf(0)
            M.write_png_rgb(a.shot, fw, fh, d)
        say("the picture is in, and the window promises to stand still", flags() & SAVEU, hex(flags()))
        w0 = win()
        ui.drag_window(w0, 8, -1)
        w1 = win()
        say("dragged by 8 and 1", (w1.x - w0.x, w1.y - w0.y) == (8, -1), (w1.x - w0.x, w1.y - w0.y))
        moved = face()
        say("...and what was put down is what stood", moved == first, differ(moved, first))
        m.key("KeyO"); ui.settle()
        m.key("Escape")
        fresh = face()
        say("...and a fresh paint changes none of it", fresh == moved, differ(fresh, moved))
        disk = next(w for w in ui.windows() if w.i != g.wini)
        if a.card == "cga":
            ui.mo.click(6, 100)                   # (the strip of it at the left)
            still()
            say("covered: its pixels are kept", ui.front().i == disk.i and g.word(m.sym("wm_su_segs") + 2 * g.wini))
            ui.raise_window(win())
        else:
            ui.raise_window(disk)
            still()
            g.rebase()
            m.pause(); m.bp_exec(g.at("ff_paint")); m.run()
            r = None
            try:
                ui.raise_window(win())
            except Exception as e:                # noqa: BLE001 - a paint stops the machine under it
                r = e
            say("covered, and raised: not asked to paint", r is None and m.status()["state"] != "breakpoint",
                "ff_paint was called")
            m.pause(); m.bp_exec(); m.run()
        back = face()
        say("...and the same pixels", back == fresh, differ(back, fresh))
        g.start()
        say("a launch is on: no promise", not flags() & SAVEU, hex(flags()))
        m.key("Escape")
        ui._wait(lambda: flags() & SAVEU, "the window's promise again", 60)
        say("the game left: promised again", True)
    print("ffwin %s: %s" % ("ega" if a.ega else a.card, "FAIL" if bad else "ok"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
