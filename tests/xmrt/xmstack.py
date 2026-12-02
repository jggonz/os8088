#!/usr/bin/env python3
"""xmstack.py - task 0's stack high water while XMASTREE paints, places and loads.

    python3 tests/xmrt/xmstack.py [--apps IMG] [--machine NAME]

Runtime lane (DECISIONS, rt round 2 item 4). tests/stk0water.py's method,
per phase: wait until task 0 is ASLEEP with a shallow saved frame (it is then
provably not using anything below it), fill its stack from just above the
STK0_BOT canary to MARGIN bytes under the top with 0xCC, drive ONE phase, and
read back the deepest byte disturbed. The phases, driven through the real UI's
widget table (xmdrive.py), are a whole-window repaint (F: full screen), a
placement (a gift cell + a click on the floor), and a room change (Change
Space -> London: a pack load, the scene's meta read and the slices after it). ISR frames are
included by construction (the tick lands on whatever stack it interrupts).
"""
import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88sym  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmdrive import Drive, symbols, need, APPS, S_SPACE, S_EDIT  # noqa: E402

FILL = 0xCC
MARGIN = 64
T_STATE, T_SP = 0, 2


def guest(m, secs):
    m.advance(cycles=int(M.GUEST_HZ * secs))
    m.run()


def run(apps, machine, syms=None):
    """{phase: deepest bytes} for repaint / placement / load (the row
    `xmastreeperf` calls this after xmperf.py's own run)"""
    eq = os88sym.equates()
    low = eq["LOW_SEG"] * 16
    bot = low + eq["KLOW_SIZE"]
    top = low + eq["STK0_TOP"] + 2
    size = eq["STK0_SIZE"]
    lo, hi = bot + 2, top - MARGIN
    out = {}
    with os88ui.boot("build/os8088.img", apps=apps, machine=machine, quick=True) as ui:
        m = ui.m
        S = ui._S
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        mo = Mouse(marty=m)
        D = Drive(ui, w, syms or symbols(), mo)
        D.to_editor(1, 1)
        guest(m, 40)                      # the first load and paint

        def fill():
            # Every precondition is read with the guest PAUSED, and the fill is
            # written in that same pause. Reading them while it ran and pausing
            # afterwards was a race: with the gift tool armed, xt_tick kicks a
            # wake every few ticks, task 0 woke between the reads and the
            # pause, and the fill landed on its live onwake -> xt_render_slice
            # frames (live SP 0C4D:1630 inside the fill range, BP = CCCC at the
            # BIOS stop) - the "hang" of rt's round-2 report was this script's.
            for _ in range(200):
                m.pause()
                cur = m.read(S("sch_cur"), 1)[0]
                st = m.read(S("sch_tasks") + T_STATE, 1)[0]
                sp = int.from_bytes(m.read(S("sch_tasks") + T_SP, 2), "little")
                r = m.regs()
                live = r["ss"] * 16 + r["sp"]
                if (cur != 0 and st == 2 and eq["STK0_TOP"] - MARGIN < sp <= eq["STK0_TOP"]
                        and not lo <= live < top):
                    m.write(lo, bytes([FILL]) * (hi - lo))
                    m.run()
                    return
                m.run()
                guest(m, 0.05)
            raise SystemExit("task 0 never settled asleep (sch_cur=%d T_STATE=%d SP=%04X live %05X)"
                             % (cur, st, sp, live))

        def water(name):
            blob = m.read(lo, hi - lo)
            deep = next((i for i, b in enumerate(blob) if b != FILL), None)
            used = MARGIN if deep is None else len(blob) - deep + MARGIN
            out[name] = used
            print("%-10s deepest %3d of %d bytes (%d spare)%s" %
                  (name, used, size, size - used, "  (fill intact)" if deep is None else ""))

        fill(); ui.press("KeyF"); guest(m, 15); water("repaint")
        ui.press("KeyF"); guest(m, 15)
        cell, _ = D.gift_cell(); guest(m, 3)
        D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        fx, fy = D.floor(); mo.to(fx, fy); guest(m, 1)
        fill(); mo.click(fx, fy); guest(m, 4); water("placement")
        ui.press("Escape"); guest(m, 1)
        ui.menu_pick("Decorate", "Change Space..."); D.wait_scr(S_SPACE, "the space selector")
        guest(m, 8)
        D.click(7, 1)                     # select London; the next click uses it
        D.click(7, 1, settle=0)
        guest(D.m, 1.5)
        # the room carries the gift: the change asks first (qa1-06) - Remap
        # loads it, from the wake, once answered
        M.until(m, lambda _: D.word("_xu_dlg") == 5 or D.scr() == S_EDIT, "the question", guest=60)
        fill()
        if D.word("_xu_dlg") == 5:
            D.click(33, 0, settle=0)
            guest(D.m, 0.5)    # A_ANS 0: Remap
        D.wait_scr(S_EDIT, "London"); guest(m, 20); water("load")
    print("high water: %d of %d bytes" % (max(out.values()), size))
    out["size"] = size
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    a = ap.parse_args()
    os.chdir(ROOT)
    need()
    run(a.apps, a.machine)


if __name__ == "__main__":
    main()
