#!/usr/bin/env python3
"""RealDMG's four shades as the handheld's green ramp on a 16bpp desktop
(SPEC.md 120.27.2).

    make vesatest && python3 tests/realdmgdepth.py [--png out.png]

Boots build/vesafaces-realdmg.img (vesa.img's system disk plus REALDMG.O88 and
GBDEMO.GB, an AUTOSTRT link to the package), loads the cartridge through
Machine > Load Game, and reads the demo's frame once the notice is gone. The
demo draws a strip of the four shades beside a paper-white page, so the row
asserts the frame by POSITION as well as by colour:

  * the page (shade 0), and the strip's three blocks (shades 1, 2, 3) are
    exactly rw_dtab's four RGB565 words (9BBC0F 8BAC0F 306230 0F380F) as the
    card renders them, lightest first - a table in the wrong order, or a frame
    drawn through the greys, fails here;
  * the 160x144 content holds NO pixel of the desktop's EGA greys (173,170,173
    and 82,85,82): rw_planes' picture and the dither are both made of them.

Broken on purpose (measured): rw_dtab's last two words swapped fails the strip
(shade 2 and shade 3 trade places); `cmp dh, 16` / `jne .c0` made an
unconditional jump draws the four planes' greys again and the row fails with
no ramp pixel at all (that second break was not run). QEMU by name, vesa's reason.

THE PATCHED QEMU (`qemuvt`, tools/qemu9/jmp16-wrap.patch): stock QEMU 8.2.2
and 9.2.4 run a 16-bit `jmp rel16` that wraps below offset 0 at the WRONG
place when the untruncated target shares the jump's page - and RealDMG's
recompiler jumps from its cache's first block (CS:0010) to its LY tail at
CS:FC28 that way. On stock QEMU the guest hung in the core with interrupts
off; it "passed" only while 97011d841's menu overrun happened to leave 0FFh
bytes 64KB under the cache, a #UD whose 16-bit IRET put IP right again.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import vesafaces                                            # noqa: E402
import os88qemu                                             # noqa: E402

from vesablit4 import q565                                  # noqa: E402


def rgb(w):
    return q565(((w >> 11) * 255 // 31, ((w >> 5) & 63) * 255 // 63,
                 (w & 31) * 255 // 31))


RAMP = [rgb(w) for w in (0x9DE1, 0x8D61, 0x3306, 0x09C1)]
GREYS = {(173, 170, 173), (82, 85, 82)}
# the demo's page and its shade strip, in the 1024x768 screen's coordinates
# (the window opens at 160,60 with its 160x144 content below the title bar)
PROBES = ((200, 180, 0), (232, 146, 1), (248, 146, 2), (264, 146, 3))


def dmg_mega(q, steps=None):
    """vesafaces.dmg on kern_mega's twin: the Open dialog starts one folder
    down there too, but the twin's root carries mega.img's own files above
    the cartridge (COLDHMA.SYS ...), so GBDEMO.GB is four rows further down
    the list - scrolled into view by the list's down arrow. The MENU is the
    point either way: Machine's pull-down is 27 x 162 byte columns x rows,
    which at 16bpp is a save-under past 64KB (SPEC.md 120.4), and on kern_mega
    that once faulted in VX_SAVE ("kern_mega FAULT 0D")."""
    m = vesa.Mouse()

    def look(tag):
        if steps:
            sw, sh, pix = vesafaces.shot(q)
            shot.png(os.path.join(steps, tag + ".png"), sw, sh, pix)
    m.press(147, 9)                         # Machine > Load Game...
    time.sleep(2)                           # host: the pull-down
    look("1-menu")
    m.release_at(170, 28)
    time.sleep(4)                           # host: the dialog opening
    look("2-dialog")
    m.dblclick(143, 128)                    # ".." to the root
    time.sleep(4)                           # host: the listing
    row = root_row("GBDEMO.GB")             # the cartridge's row: eight
    for _ in range(max(0, row - 7)):        # show, and the down arrow
        m.click(344, 254)                   # scrolls one a click
        time.sleep(1)
    look("3-root")
    m.dblclick(170, 128 + 16 * min(row, 7))


def root_row(name):
    """Where the dialog lists `name` in the twin's root: folders first, then
    files, each by name (fdlg's order), read off the image itself."""
    import os88fat
    fat = os88fat.Fat12(vesa.launch.srv.a_img)
    dirs, files = [], []
    for _, _, e in fat.entries():
        if e[11] & 0x0A or e[0] == 0x2E:        # the label, hidden files
            continue                            #   (the drivers), "." ".."
        (dirs if e[11] & 0x10 else files).append(fat.pretty(e[:11]))
    return (sorted(dirs) + sorted(files)).index(name)


def main():
    out_png = None
    steps = None
    if "--steps" in sys.argv:
        steps = sys.argv[sys.argv.index("--steps") + 1]
    if "--png" in sys.argv:
        out_png = sys.argv[sys.argv.index("--png") + 1]
    fails = []
    q, f = vesafaces.boot("realdmg")
    fails += f
    try:
        time.sleep(3)                       # host: the package's first paint
        if os88qemu.MEGA:
            dmg_mega(q, steps)
        else:
            vesafaces.dmg(q, wait=False)    # the cartridge, loaded once
        for _ in range(30):
            time.sleep(3)                   # host: the worker's frames
            sw, sh, pix = vesafaces.shot(q)
            greys = vesafaces.count(pix, sw, (160, 80, 320, 222), GREYS)
            ramp = vesafaces.count(pix, sw, (160, 80, 320, 222), set(RAMP))
            if ramp >= 500:
                break
        if out_png:
            shot.png(out_png, sw, sh, pix)
        print("realdmgdepth: ramp pixels %d, grey pixels %d" % (ramp, greys))
        if ramp < 500:
            fails.append("only %d pixels of the green ramp in the frame" % ramp)
        if greys > 40:
            fails.append("%d EGA-grey pixels in the frame (the planes' greys "
                         "or the dither were drawn)" % greys)
        for x, y, shade in PROBES:
            got = vesa.px(pix, sw, x, y)
            print("realdmgdepth: shade %d at (%d,%d) is %r, want %r" %
                  (shade, x, y, got, RAMP[shade]))
            if got != RAMP[shade]:
                fails.append("shade %d at (%d,%d) is %r, want %r" %
                             (shade, x, y, got, RAMP[shade]))
    finally:
        vesa.kill_stale()
    if fails:
        print("realdmgdepth: FAIL")
        for x in fails:
            print("  " + x)
        return 1
    print("realdmgdepth: ok - four RGB565 shades in the window")
    return 0


if __name__ == "__main__":
    sys.exit(main())
