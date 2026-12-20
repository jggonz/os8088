#!/usr/bin/env python3
"""Tracker's full screen on a surface bigger than its 640x480 layout
(SPEC.md 45.6, 120.16).

    make vesatest && python3 tests/vesatrk.py [--png out.png] [--img disk] [--apps disk]

Boots build/vesatrk.img - tests/vesa.py's disk plus \\AUTOSTRT\\TRK.LNK, a
link to TRACKER.O88 on the apps disk - on the 1024x768x16 desktop. Alt+Enter
takes Tracker into its same-mode bracket, whose surface (OSAPI_FSX_SURF) is the
whole 1024x768 since 120.16. The layout is a 640x480 design: it must be drawn
CENTRED (origin 192, 144) with the margin blacked, not at the top-left with
the highlight bar and a second row-number gutter running across the screen.

WHAT IT ASSERTS: after the bracket's first frame, every pixel outside the
centred 640x480 box is black and the box holds Tracker's panel (a large
non-black share); the channel grid's right-hand row numbers sit at the BOX's
right edge, not mid-screen. Escape leaves and the desktop's left margin is
the checkerboard again. The first version's layout (box = the surface) is
this row's red. QEMU by name, vesa's reason.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88fixture                                          # noqa: E402
import os88build as _B                                      # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
from os88geom import VID_VESA                               # noqa: E402


def launch(img, apps="build/apps.img"):
    if os88qemu.MEGA:       # kern_mega on Bochs's VBE: tests/vesa.py's launch
        return vesa.launch(img)
    os88fixture.need(img, apps)
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(img), _B.at(apps), vesa.SOCK, vesa.PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(vesa.PIDFILE, vesa.SOCK)


def margin_checker(pix, sw, sh):
    bad = 0
    for y in range(24, sh - 40, 2):
        if not vesa.checker_at(pix, sw, 2, y):
            bad += 1
    return bad


def main():
    out_png = None
    img = "build/vesatrk.img"
    apps = "build/apps.img"
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--png":
            out_png = args.pop(0)
        elif a == "--img":
            img = args.pop(0)
        elif a == "--apps":      # the red: a B: with the old Tracker
            apps = args.pop(0)
    vesa.kill_stale()
    launch(img, apps)
    fails = []
    try:
        q = heapmap.Qmp(vesa.SOCK)
        # EVERY WAIT IS ON GUEST STATE (docs/plans/SOAK-PARALLEL.md 17.9):
        # this was a host deadline, then pace(12) for "the autostart's load
        # and first paint", pace(4) after Alt+Enter and pace(5) after Esc -
        # pauses something was assumed to have finished inside. In the
        # 2026-10-25 soak the Alt+Enter found no bracket taken and the Esc
        # no desktop whole
        vesa.desk_up(q, fails)              # Tracker's instance, painted
        sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if out_png:
            shot.png(out_png.replace(".png", "-desk.png"), sw, sh, pix)
        if (sw, sh) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("before: screen is %dx%d, want %dx%d" % (sw, sh, vesa.WANT_W, vesa.WANT_H))
        fsx = os88sym.linear("fsx_task")    # 0xFF off, else the bracket's task
        BX0, BY0, BW, BH = 192, 144, 640, 480     # the centred layout box
        q.hmp("sendkey alt-ret")            # Tracker: the bracket, any state
        os88qemu.acted(q, lambda: q.read(fsx, 1)[0] != 0xFF, secs=20.0,
                       what="the fsx bracket")
        dims = []

        def drawn():                        # the first frame is on the glass
            # ...WHOLE: the panel's grey ground goes down first and the grid's
            # row numbers last, and a dump between the two met the panel test
            # alone and then failed the gutter (QEMU under a loaded soak,
            # 2026-12-05: 1 run in 2). So the wait wants the gutter too; an
            # old-layout frame, which never puts it there, times out into
            # the gutter failure below as before
            # ...AND THE MARGIN CLEARED, which also goes down while the box
            # is drawn: a soak's dump (2026-12-20) met the panel and the
            # gutter with the old desktop still below row 160. A margin that
            # is never cleared times out into the margin failure below.
            d = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            dims[:] = [d]
            sw_, sh_ = d[0], d[1]
            return (vesa.nonblack_share(d[2], d[0], BX0, BY0, BX0 + 400, BY0 + 160) > 0.2
                    and vesa.nonblack_share(d[2], d[0], BX0 + BW - 40, BY0 + 320,
                                            BX0 + BW, BY0 + BH) >= 0.02
                    and not any(vesa.nonblack_share(d[2], sw_, *r) for r in (
                        (0, 0, sw_, BY0), (0, BY0 + BH, sw_, sh_),
                        (0, BY0, BX0, BY0 + BH), (BX0 + BW, BY0, sw_, BY0 + BH))))
        # host: Tracker's first frame and its gutter are judged on the glass; a look is a 1024x768 dump and two region scans
        os88qemu.acted(q, drawn, secs=20.0, what="Tracker's first frame",
                       poll=0.25)
        sw2, sh2, pix2 = dims[0]
        if out_png:
            shot.png(out_png.replace(".png", "-full.png"), sw2, sh2, pix2)
        if (sw2, sh2) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("in the bracket the screen is %dx%d, want the same "
                         "mode (%dx%d)" % (sw2, sh2, vesa.WANT_W, vesa.WANT_H))
        else:
            out = 0
            first = None
            for y in range(sh2):
                inrow = BY0 <= y < BY0 + BH
                for x in range(sw2):
                    if inrow and BX0 <= x < BX0 + BW:
                        continue
                    if vesa.px(pix2, sw2, x, y) != (0, 0, 0):
                        out += 1
                        if first is None:
                            first = (x, y)
            if out:
                fails.append("%d non-black pixels outside the centred 640x480 "
                             "box (first at %r): the 640 layout is not "
                             "centred, or the margin is not cleared" % (out, first))
            # the right-hand row numbers: coloured text in the box's last 40
            # columns, below the pattern band's top - mid-screen gutter was the
            # old fault, this is where the single second gutter belongs
            if vesa.nonblack_share(pix2, sw2, BX0 + BW - 40, BY0 + 320,
                                   BX0 + BW, BY0 + BH) < 0.02:
                fails.append("no row numbers in the box's right gutter")
        q.hmp("sendkey esc")
        os88qemu.acted(q, lambda: q.read(fsx, 1)[0] == 0xFF and
                       vesa.byte(q, "vid_kind") == VID_VESA, secs=20.0,
                       what="the bracket's end")
        os88qemu.ui_done(q, os88sym.linear, cap=5.0,
                         what="the desktop's repaint")
        sw3, sh3, pix3 = vesa.screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if out_png:
            shot.png(out_png.replace(".png", "-back.png"), sw3, sh3, pix3)
        if (sw3, sh3) != (vesa.WANT_W, vesa.WANT_H):
            fails.append("after Escape: screen is %dx%d, want the VESA mode back"
                         % (sw3, sh3))
        else:
            bad = margin_checker(pix3, sw3, sh3)
            if bad:
                fails.append("after Escape: the desktop's left margin is not the "
                             "checkerboard on %d row pairs (the desktop did not "
                             "come back whole)" % bad)
            if vesa.byte(q, "vid_kind") != VID_VESA:
                fails.append("after Escape: vid_kind is not VID_VESA")
    finally:
        vesa.kill_stale()
    if fails:
        print("vesatrk: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesatrk: ok - Tracker centred in a %dx%d same-mode bracket, margin black"
          % (sw2, sh2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
