#!/usr/bin/env python3
"""FSXM_VBE8: a fullscreen bracket in a VBE mode, from the packed desktop and
back (SPEC.md 120.16, 53.4).

    make vesatest && python3 tests/vesafsx8.py [--png out.png] [--img sys] [--apps B]

Boots build/vesafsx8.img - vesa.img's disk plus an AUTOSTRT link to
VESAFSX8.O88 on B: (build/vxfsx8.img) - so the machine comes up on the
1024x768x16 VESA desktop with the gate package's window. Key `g` takes the
bracket: OSAPI_FSX_MODE FSXM_VBE8 (VESA.DRV's VXV_FSX sets VBE mode 0101h),
a DAC load, and 640x480 pixels written ONLY through the FSI block, the 64KB
window moved with int 10h AX=4F05h and FSI_BSTEP so the picture crosses all
five windows.

WHAT IT ASSERTS
  the fact   fsx_vbe (the kernel's cell, vx_boot_x's publish of the driver's
             answer): mode 0101h, stride 640, five 64KB pages
  the mode   fsx_cur = 9 and the screendump is 640x480
  the glass  every sampled pixel (a bar centre in every 7th row, so every
             window and the seams between them) is the colour the package's
             own formula and DAC ramp say - bar b in band y/96 is index
             b*6 + band, and the DAC maps an index to a distinct triple. A
             window that did not switch repeats the wrong rows: the bands are
             what tell
  F1         key `s`: a same-mode bracket asks OSAPI_FSX_SURF on the packed
             desktop and blacks the rect it is given: all of 1024x768
  the way    out: fsx_cur = FFh, vid_kind VID_VESA, the screen 1024x768 again
             and the desktop's left margin the checkerboard

RED, both recorded in the agent's report: the package assembled with
-DF8_NOBANK (no 4F05h call) fails the glass check, and the kernel with
fsx_surf's old VID_VESA refusal put back fails the same-mode leg.
QEMU by name, vesa's reason.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88build as _B                                      # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
from os88geom import VID_VESA                               # noqa: E402

BAR, BANDH = 16, 96


def launch(sysimg, bimg):
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(sysimg), _B.at(bimg), vesa.SOCK, vesa.PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(vesa.PIDFILE, vesa.SOCK)


def dac(i):
    """The package's DAC for index i: 6-bit R, G, B, as it loads them."""
    return (i & 63, (i >> 6) * 21, (i * 37) & 63)


def e8(v):                                  # a 6-bit component as the card shows it
    return v << 2                           # (QEMU: no low-bit replicate; the
                                            # compare below allows 3 either way)


def same(a, b):
    return all(abs(p - q) <= 3 for p, q in zip(a, b))


def expect(x, y):
    i = ((x // BAR) * 6 + (y // BANDH)) & 0xFF
    return tuple(e8(v) for v in dac(i))


def main():
    out_png = None
    sysimg, bimg = "build/vesafsx8.img", "build/vxfsx8.img"
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--png":
            out_png = args.pop(0)
        elif a == "--img":
            sysimg = args.pop(0)
        elif a == "--apps":
            bimg = args.pop(0)
    for f in (sysimg, bimg):
        if not os.path.exists(os.path.join(ROOT, f)):
            print("vesafsx8: SKIP - %s not built (make vesatest)" % f)
            return 0
    vesa.kill_stale()
    launch(sysimg, bimg)
    fails = []
    got = (0, 0)
    try:
        q = heapmap.Qmp(vesa.SOCK)
        if not vesa.desk_up(q, fails):
            return report(fails, got)
        sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if (sw, sh) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("before: screen is %dx%d, want %dx%d"
                         % (sw, sh, vesa.WANT_W, vesa.WANT_H))
        vbe = q.read(os88sym.linear("fsx_vbe"), 7)
        mode = vbe[0] | (vbe[1] << 8)
        stride = vbe[2] | (vbe[3] << 8)
        step = vbe[4] | (vbe[5] << 8)
        pages = vbe[6]
        if mode != 0x0101 or stride != 640 or pages != 5 or step not in (1, 2):
            fails.append("fsx_vbe = mode %04X stride %d step %d pages %d: want "
                         "0101h, 640, 1 or 2, 5 - VXV_FSX's answer was not "
                         "published at attach" % (mode, stride, step, pages))
        fsx_cur = os88sym.linear("fsx_cur")
        q.hmp("sendkey g")
        os88qemu.acted(q, lambda: q.read(fsx_cur, 1)[0] == 9, secs=30.0,
                       what="the FSXM_VBE8 bracket", poll=0.1)
        # the last pixel of the picture is the last thing the package draws:
        # wait on it, on the glass (the package then blocks on a key)
        lx, ly = 40 * BAR - BAR // 2, 479
        dims = []

        def last_drawn():
            d = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            dims[:] = [d]
            w, h, p = d
            return (w, h) == (640, 480) and same(vesa.px(p, w, lx, ly), expect(lx, ly))
        os88qemu.acted(q, last_drawn, secs=60.0,
                       what="the picture's last pixel", poll=0.5)
        sw2, sh2, pix2 = dims[0]
        got = (sw2, sh2)
        if out_png:
            shot.png(out_png.replace(".png", "-full.png"), sw2, sh2, pix2)
        if (sw2, sh2) != (640, 480):
            fails.append("in the bracket: the screen is %dx%d, want 640x480"
                         % (sw2, sh2))
        else:
            bad = []
            for y in range(0, 480, 7):
                for b in range(40):
                    x = b * BAR + BAR // 2
                    g = vesa.px(pix2, sw2, x, y)
                    if not same(g, expect(x, y)):
                        bad.append((x, y, g, expect(x, y)))
            if bad:
                rows = sorted(set(y for _, y, _, _ in bad))
                fails.append("the glass: %d of %d samples differ (first %s; rows "
                             "%d..%d) - a window that was not switched" %
                             (len(bad), 69 * 40, bad[0], rows[0], rows[-1]))
        q.hmp("sendkey ret")
        os88qemu.acted(q, lambda: q.read(fsx_cur, 1)[0] == 0xFF and
                       vesa.byte(q, "vid_kind") == VID_VESA, secs=30.0,
                       what="the bracket's end", poll=0.1)
        os88qemu.ui_done(q, os88sym.linear, cap=5.0, what="the desktop's repaint")
        sw3, sh3, pix3 = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if out_png:
            shot.png(out_png.replace(".png", "-back.png"), sw3, sh3, pix3)
        if (sw3, sh3) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("after the key: the screen is %dx%d, want the VESA mode "
                         "back" % (sw3, sh3))
        else:
            bad = 0
            for y in range(24, sh3 - 40, 2):
                if not vesa.checker_at(pix3, sw3, 2, y):
                    bad += 1
            if bad:
                fails.append("after the key: the desktop's left margin is not the "
                             "checkerboard on %d row pairs" % bad)
        # F1: a SAME-MODE bracket on the packed desktop (120.16) asks
        # OSAPI_FSX_SURF, which used to answer CF = 1 here, and blacks the
        # rect it is given: the WHOLE 1024x768 screen must go black
        fsx_task = os88sym.linear("fsx_task")
        q.hmp("sendkey s")
        os88qemu.acted(q, lambda: q.read(fsx_task, 1)[0] != 0xFF, secs=30.0,
                       what="the same-mode bracket", poll=0.1)
        nonblack = []

        def all_black():
            w, h, p = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if (w, h) != (vesa.WANT_W, vesa.WANT_H):
                return False
            nonblack[:] = [(x, y) for y in range(0, h, 8) for x in range(0, w, 8)
                           if vesa.px(p, w, x, y) != (0, 0, 0)
                           and not (abs(x - 512) <= 40 and abs(y - 384) <= 40)]
            return not nonblack
        if not os88qemu.acted(q, all_black, secs=30.0, what="the surf rect blacked",
                              poll=0.5):
            fails.append("the same-mode bracket's OSAPI_FSX_SURF rect did not "
                         "cover the screen: %d sampled pixels not black (first "
                         "%s) - SURF refused or answered the window"
                         % (len(nonblack), nonblack[:1]))
        if out_png:
            w, h, p = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            shot.png(out_png.replace(".png", "-surf.png"), w, h, p)
        q.hmp("sendkey ret")
        os88qemu.acted(q, lambda: q.read(fsx_task, 1)[0] == 0xFF, secs=30.0,
                       what="the same-mode bracket's end", poll=0.1)
    finally:
        vesa.kill_stale()
    return report(fails, got)


def report(fails, got):
    if fails:
        print("vesafsx8: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesafsx8: ok - FSXM_VBE8 (%dx%d, five windows) from the VESA desktop "
          "and back" % got)
    return 0


if __name__ == "__main__":
    sys.exit(main())
