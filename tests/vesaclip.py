#!/usr/bin/env python3
"""OSAPI_GFX_BLITD under a covering window (SPEC.md 120.7, 120.11.3).

    make vesatest && python3 tests/vesaclip.py [--png out.png]

Boots build/vesaclip.img - tests/vesa.py's disk plus tests/vesaclip/'s
package, opened at boot. The package's TIMER puts a 128x64 block of RGB565
red down with one OSAPI_GFX_BLITD every 165 ms, whatever is above its window.
The test then opens a Disk window over the block (A:, which cascades across
it) and lets the timer fire a dozen times.

WHAT IT ASSERTS, between the screendumps S0 (the package alone, red block on
its white content), S1 (the Disk window open) and S2 (a second later):

  - the red block is on the glass in S0, outside everything: the package
    drew at depth;
  - S1 and S2 hold ZERO red pixels inside the Disk window's rectangle, and
    the Disk window's body is the same in the two to the pixel: gfx_blitd
    walks the clip region, so every tick's blit lands only where the
    package's window is visible;
  - the block's visible part outside the Disk window is still red.

Before SPEC.md 120.11.3 gfx_blitd clipped to the display only and every tick
painted the block straight across the Disk window. Broken on purpose
(measured): the gfx_bdwalk call taken out of gfx_blitd - the red comes
back inside the window. QEMU by name, vesa's reason.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88qemu                                             # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import vesablit4                                            # noqa: E402

RED = (255, 0, 0)               # RGB565 F800 as QEMU's 565 -> 888 lands it


def reds(pix, sw, x0, y0, x1, y1):
    return [(x, y) for y in range(y0, y1) for x in range(x0, x1)
            if vesa.px(pix, sw, x, y) == RED]


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def main():
    out_png = None
    if "--png" in sys.argv:
        out_png = sys.argv[sys.argv.index("--png") + 1]
    vesa.kill_stale()
    vesablit4.launch("build/vesaclip.img")
    fails = []
    try:
        q = heapmap.Qmp(vesa.SOCK)
        if not vesa.desk_up(q, fails):
            raise SystemExit("\n".join(fails))
        m = vesa.Mouse()
        dump = os.path.join(ROOT, "build", "vesa-shot")
        # THE DOCK'S ROW off the guest, not a 1024x768 constant (744 is
        # 768 - DOCK_H): kern_mega on Bochs is 800x600, whose dock is 576
        dock = vesa.word(q, "vid_dock_y0")
        if not 0 < dock < vesa.WANT_H:
            fails.append("vid_dock_y0 = %d is not a row of the %d-high screen"
                         % (dock, vesa.WANT_H))
            raise SystemExit("\n".join(fails))

        def snap(name):
            m.run("to", "600", str(dock + 16))     # the pointer out of every rect
            os88qemu.pace(q, 0.8)
            sw, sh, pix = vesa.screendump(q, dump)
            if out_png:
                shot.png(out_png.replace(".png", "-" + name + ".png"),
                         sw, sh, pix)
            return sw, sh, pix

        os88qemu.pace(q, 2.0)                   # the first ticks
        sw, sh, s0 = snap("s0")
        r0 = reds(s0, sw, 0, 20, sw, dock)
        print("vesaclip: S0 holds %d red pixels" % len(r0))
        if len(r0) < 128 * 64:
            fails.append("the package's block is not on the glass: %d red "
                         "pixels, want %d (the timer's BLITD did not draw "
                         "at depth)" % (len(r0), 128 * 64))
            raise SystemExit("\n".join(fails))
        bx0, by0, bx1, by1 = bbox(r0)
        m.dblclick(vesa.ICON_X, 45)             # the A: disk, across the block
        os88qemu.pace(q, 3.0)
        _, _, s1 = snap("s1")
        os88qemu.pace(q, 2.0)                   # a dozen more ticks
        _, _, s2 = snap("s2")
        # the Disk window: where S1 differs from S0 beside the block
        dx0 = dy0 = 10 ** 9
        dx1 = dy1 = -1
        for y in range(60, 450):
            for x in range(0, sw):
                if (bx0 <= x < bx1 and by0 <= y < by1):
                    continue
                if vesa.px(s1, sw, x, y) != vesa.px(s0, sw, x, y):
                    dx0, dx1 = min(dx0, x), max(dx1, x)
                    dy0, dy1 = min(dy0, y), max(dy1, y)
        if dx1 < 0:
            fails.append("no Disk window opened")
            raise SystemExit("\n".join(fails))
        win = (dx0, dy0, dx1 + 1, dy1 + 1)
        print("vesaclip: block (%d,%d)-(%d,%d), Disk window (%d,%d)-(%d,%d)"
              % ((bx0, by0, bx1, by1) + win))
        ox0, oy0 = max(win[0], bx0), max(win[1] + 24, by0)   # below its title
        ox1, oy1 = min(win[2], bx1), min(win[3], by1)
        if ox1 <= ox0 or oy1 <= oy0:
            fails.append("the Disk window does not cross the block: nothing "
                         "to check")
        else:
            for name, pix in (("S1", s1), ("S2", s2)):
                inside = reds(pix, sw, ox0, oy0, ox1, oy1)
                print("vesaclip: %s red pixels inside the Disk window over "
                      "the block: %d" % (name, len(inside)))
                if inside:
                    fails.append("%s: %d red pixels inside the Disk window "
                                 "(first at %r): BLITD painted across a "
                                 "window above its own" % (name, len(inside),
                                                           inside[0]))
            bad = sum(1 for y in range(oy0, oy1) for x in range(ox0, ox1)
                      if vesa.px(s2, sw, x, y) != vesa.px(s1, sw, x, y))
            if bad:
                fails.append("the Disk window's body changed between S1 and "
                             "S2 in %d pixels" % bad)
            # the block's visible part is still red: the left of the window
            outside = reds(s2, sw, bx0, by0, min(bx1, win[0]), by1)
            want = (min(bx1, win[0]) - bx0) * (by1 - by0)
            print("vesaclip: red left of the window: %d of %d" %
                  (len(outside), want))
            if want > 0 and len(outside) < want:
                fails.append("the block's visible part is not whole: %d of "
                             "%d red pixels left of the Disk window"
                             % (len(outside), want))
    finally:
        vesa.kill_stale()
    if fails:
        print("vesaclip: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesaclip: ok - BLITD walks the clip region")
    return 0


if __name__ == "__main__":
    sys.exit(main())
