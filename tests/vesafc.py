#!/usr/bin/env python3
"""Force Color on a VESA 8bpp desktop (SPEC.md 120.15, VXV_DAC16).

    make vesatest && python3 tests/vesafc.py [--png out.png]

Force Color's live half loads DAC 0..63 with the EGA table. At 8bpp DAC 0..15
IS the desktop's palette, so before 120.15 the box was greyed on a VESA
primary. Now it is live and CTRL.DRV's tick path (cp_vgc_tog) sends VXV_DAC16,
which has the driver load its sixteen back. build/vesa8.img is the 800x600x8
desktop (tests/vesa8.py's fixture). The row:

  1. opens the Control Panel's Display page and takes a screendump;
  2. clicks the Force Color box (the compact face's, CPV_FCX/CPV_FCY);
  3. asserts the box TOOK (CFG_VGCB set in drv_cfg - a greyed box refuses the
     click and changes nothing) and the screendump's palette is the desktop's:
     the same distinct colours as before, and white still white. Without the
     verb the EGA table's entry 15 (2Ah, 2Ah, 3Fh) is on the glass and the
     white pane is light blue.

QEMU by name (vesa's reason: only it has a VBE BIOS here). Nothing is a time.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import dispcp                                               # noqa: E402
import heapmap                                              # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa8                                                # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, TITLE_H, VID_VESA  # noqa: E402


def colours(pix, w, h):
    seen = {}
    for y in range(h):
        for x in range(w):
            c = vesa8.px(pix, w, x, y)
            seen[c] = seen.get(c, 0) + 1
    return seen


def main():
    out_png = None
    if "--png" in sys.argv:
        out_png = sys.argv[sys.argv.index("--png") + 1]
    vesa8.kill_stale()
    fails = []
    vesa8.launch()
    q = heapmap.Qmp(vesa8.SOCK)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)
    S = os88sym.linear
    eq = os88sym.equates()
    os88qemu.acted(q, lambda: vesa8.byte(q, "vid_kind") == VID_VESA, 120.0,
                   "vid_kind = VID_VESA")
    if vesa8.byte(q, "vid_kind") != VID_VESA or vesa8.byte(q, "vid_planes") != 8:
        print("vesafc: FAIL\n  not the 8bpp VESA desktop (kind %d, planes %d)"
              % (vesa8.byte(q, "vid_kind"), vesa8.byte(q, "vid_planes")))
        return 1
    os88qemu.pace(q, 3.0)
    mo = vesa8.Mouse()
    import cpface
    cpface.compact(q, S)
    mo.run("to", "12", "8")
    mo.run("down")
    os88qemu.pace(q, 0.8)
    mo.run("to", "12", str(MBAR_H + 1 + MENU_ITEM_H + 8))
    os88qemu.pace(q, 0.8)
    mo.run("up")
    os88qemu.pace(q, 2.0)
    win = dispcp._cp_win(q, S)
    if win is None:
        print("vesafc: FAIL\n  no Control Panel window")
        return 1
    wx, wy = win
    hide = q.read(S("cp_hide"), 1)[0]
    row = sum(1 for r in range(dispcp.CP_IVID) if not (hide & (1 << r)))
    mo.click(wx + 1 + dispcp.CP_IX + 30,
             wy + TITLE_H + 1 + dispcp.CP_I0Y + row * dispcp.CP_IROWH
             + dispcp.CP_IROWH // 2)
    os88qemu.pace(q, 2.0)
    if q.read(S("cp_sel"), 1)[0] != dispcp.CP_IVID:
        print("vesafc: FAIL\n  the Display page did not open")
        return 1

    vgc = S("drv_cfg") + eq["CFG_VGC"]
    if q.read(vgc, 1)[0] & eq["CFG_VGCB"]:
        print("vesafc: FAIL\n  the disk already carries Force Color")
        return 1
    w, h, pix0 = vesa8.screendump(q, os.path.join(ROOT, "build", "vesafc-shot"))
    c0 = colours(pix0, w, h)
    white0 = c0.get((255, 255, 255), 0)

    mo.click(wx + 1 + dispcp.CP_RX + eq["CPV_FCX"] + 6,
             wy + TITLE_H + 1 + eq["CPV_FCY"] + 6)
    os88qemu.pace(q, 2.0)
    if not q.read(vgc, 1)[0] & eq["CFG_VGCB"]:
        fails.append("the Force Color box did not take on a VESA desktop "
                     "(still greyed: CFG_VGCB clear)")
    w, h, pix1 = vesa8.screendump(q, os.path.join(ROOT, "build", "vesafc-shot"))
    if out_png:
        shot.png(out_png, w, h, pix1)
    c1 = colours(pix1, w, h)
    white1 = c1.get((255, 255, 255), 0)
    if white1 < 0.9 * white0:
        fails.append("white is %d pixels after the tick, %d before: the EGA "
                     "table was left in DAC 15" % (white1, white0))
    new = [c for c in c1 if c not in c0 and c1[c] > 50]
    if new:
        fails.append("colours that were not on the desktop appeared: %s" % new)
    if fails:
        print("vesafc: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesafc: ok - Force Color ticked on the 800x600x8 desktop, white "
          "%d -> %d pixels, no new colours" % (white0, white1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
