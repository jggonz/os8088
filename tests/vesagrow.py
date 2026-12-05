#!/usr/bin/env python3
"""A package that opts in to OS88_PREFER_GROW opens larger on a VESA desktop
(SPEC.md 120.18); one that does not is unchanged.

    make vesatest && python3 tests/vesagrow.py [--img disk]

Boots build/vesagrow.img - tests/vesa.py's 1024x768x16 disk plus an AUTOSTRT
link to APPS\\NOTEPAD.O88 on B: - and reads Note Pad's window RECORD out of
the kernel's table: its VGA row is 440x260, and with the opt-in it must come
up wider than 640 and taller than 400, inside the work area (below the menu
bar, above the dock, within the screen) and on the 8px grid. Then it runs
tests/vesapref.py, the un-opted package (Solitaire) whose table must be
exactly the size its own VGA row says.

QEMU by name, vesa's reason.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88geom                                             # noqa: E402
import os88sym                                              # noqa: E402
import vesa                                                 # noqa: E402
import vesapref                                             # noqa: E402

MENUBAR = 20                # MBAR_H
NP_MAXW, NP_MAXH = 800, 600  # apps/notepad's OS88_PREFER_GROW


def main():
    img = "build/vesagrow.img"
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--img":
            img = args.pop(0)
    vesa.kill_stale()
    vesapref.launch(img)
    fails = []
    try:
        q = heapmap.Qmp(vesa.SOCK)
        vesa.desk_up(q, fails)
        if not fails:
            inst = os88geom.instances(q, os88sym.linear)
            base = os88geom.kptr(os88sym.linear("wm_wins"))
            slots = [(i["win"] - base) // os88geom.WIN_SIZE
                     for i in inst.values()]
            x, y, w, h = os88geom.win_rect(q, slots[0], os88sym.linear)
            print("vesagrow: Note Pad's window is %dx%d at (%d, %d)"
                  % (w, h, x, y))
            # THE EXPECTATION, derived off the guest's own display (SPEC.md
            # 120.18: OS88_PREFER_GROW's w = min(max_w, screen_w - 32), h =
            # min(max_h, dock_row - MBAR_H - 16), then 11.94.5's snap of the
            # frame so its CONTENT (w - 2) is a multiple of 8: UP where the
            # frame still fits on the screen from the window's own x, DOWN
            # where it does not. 802 x 600 on 1024x768 (up: 800 -> 802);
            # 762 x 540 on kern_mega's Bochs at 800x600 (768 -> up 770
            # would hang off the right edge from x = 31, so down)
            sw, dock = vesa.word(q, "vid_w"), vesa.word(q, "vid_dock_y0")
            pw = min(NP_MAXW, sw - 32)
            up = (pw - 2 + 7) // 8 * 8 + 2
            want_w = up if x + up <= sw else (pw - 2) // 8 * 8 + 2
            want_h = min(NP_MAXH, dock - MENUBAR - 16)
            if (w, h) != (want_w, want_h):
                fails.append("Note Pad is %dx%d on a %d-wide desktop whose "
                             "dock row is %d; OS88_PREFER_GROW %d, %d gives "
                             "%dx%d" % (w, h, sw, dock, NP_MAXW, NP_MAXH,
                                        want_w, want_h))
            if w <= 440 or h <= 260:
                fails.append("Note Pad is %dx%d, no bigger than its 440x260 "
                             "VGA row" % (w, h))
            if x + w > sw or y < MENUBAR or y + h > dock:
                fails.append("the window (%d,%d %dx%d) is outside the work area"
                             % (x, y, w, h))
    finally:
        vesa.kill_stale()
    if fails:
        print("vesagrow: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    sys.argv = [sys.argv[0]]
    rc = vesapref.main()                    # the un-opted package, unchanged
    if rc == 0:
        print("vesagrow: ok - Note Pad grew, Solitaire kept its VGA row")
    return rc


if __name__ == "__main__":
    sys.exit(main())
