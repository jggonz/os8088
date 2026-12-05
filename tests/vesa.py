#!/usr/bin/env python3
"""The packed-pixel display comes up and draws (SPEC.md 120).

    make vesatest && python3 tests/vesa.py [--png out.png]

QEMU's standard VGA carries a VBE 2.0+ BIOS, so VESA.DRV's probe finds
1024x768 at 16bpp (mode 0117h) exactly as it would on a real card, and the
desktop switches onto it before the first paint. That makes this the one CI
gate the feature gets: MartyPC and the 86Box XTs have no VBE at all, so the
same disk on them is the negative control (the row refuses, the desktop stays
on the VGA) - which tests/vesanone.py will assert when it exists.

QEMU by name on CLAUDE.md's closed list. Nothing here is a time: the machine
under it is not a 4.77 MHz 8088, and the pixels are what is asserted.

WHAT IT ASSERTS, after [vid_kind] settles on VID_VESA (4):

  vid_kind    4            vx_boot_x attached the image and bvs_switch took it
  vid_cw/ch   1024 x 768   the mode Auto chose on this card (120.2.3)
  vid_planes  16           the DEPTH, which is what the save-under sizers
                           multiply by (120.4) - and what every planar
                           body's hook tests, above 4 (120.3.1)
  vesa_row    DRVR_SEG != 0, DRVR_ERR == 0

then a 1024 x 768 screendump: the menu bar's band at the top is not black
(the chrome was painted through the driver's fills and runs), the desktop
below it carries the 50% dither (gfx_fill_gray's body: a 2x2 block holding
both black and white), and the dock's band at the bottom is not black.

Then the DRIVING half (S2): the File menu dropped - a white box under the
bar where the dither was (the menu's save-under went through the driver's
save, its items through the one-pass run) - and closed again with every
pixel of the dither back (the restore); then the A: drive icon (a blit1 band,
at the desktop's right edge) double-clicked, and a Disk window up - a white
title bar where the dither was.

Then B: double-clicked, and its APPS folder: twenty files, more than a Disk
window shows, so the window draws its row of CHEVRONS under the list - one
gfx_fill_pat, the only pattern fill on an idle desktop - and the desktop's
left margin, every 2x2 block of it between the bar and the dock, must still
be the dither afterwards. The driver's pattern body spent CX on the tile
copy before it cut the width from it, and the three chevron rows went
65,433 pixels each across the desktop (found on the 86Box 486 by eye, then
here).

Last, that window SCROLLS: one click on its down arrow is gfx_scroll's blit
through the driver's VX_SCROLL, and every pixel of the list band must then
be the pixel 16 rows below it before the click. The driver set `cl, 3` for
its shifts and then read the row width back out of CX, so every row moved
24 pixels - the icons - and the names stayed where they were, the exposed
row alone lettered right (reported on a VESA desktop; 1,973 pixels here).
"""
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88fixture                                          # noqa: E402
import os88build as _B                                      # noqa: E402
import os88sym                                              # noqa: E402
import os88qemu                                             # noqa: E402
import shot                                                 # noqa: E402
from os88geom import VID_VESA                               # noqa: E402

# THIS PROCESS'S pair (tests/os88qemu.py RUNDIR) - and so every vesa* row's,
# each of which drives vesa.SOCK - never a fixed file under build/, so the
# family shares the soak's emulator lane (docs/plans/SOAK-PARALLEL.md 17).
# The images are booted snapshot=on below for the same reason: two rows on
# build/apps.img at once used to be a `Failed to get "write" lock`.
SOCK, PIDFILE = os88qemu.paths("vesa")

WANT_W, WANT_H, WANT_BPP = 1024, 768, 16
if os88qemu.MEGA:
    # BOCHS'S vgabios lists nothing above 800 x 600 (0100h-0115h and four
    # 014xh modes; read off the image's vx_list, KERN-MEGA-PLAN 14.115), so
    # Auto's answer there is 800 x 600 at 16bpp, mode 0114h - the same
    # choice SPEC.md 120.2.3 makes on any card whose best is that
    WANT_W, WANT_H = 800, 600
# the A: and B: icons: desk zone 0, at the desktop's right edge
ICON_X = WANT_W - 49


def kill_stale():
    if os.path.exists(PIDFILE):
        try:
            os.kill(int(open(PIDFILE).read().strip()), signal.SIGTERM)
            time.sleep(1)  # host: a stale QEMU dying
        except Exception:
            pass
    for f in (SOCK, PIDFILE):
        if os.path.exists(f):
            os.unlink(f)


def launch(img="build/vesa.img", b="build/apps.img", sock=None, pidfile=None,
           declared=True):
    """The standard VGA (QEMU's default, spelled out) and the gate disk.

    UNDER $OS88_MEGA it is kern_mega's (KERN-MEGA-PLAN 14.115): this socket
    answered by a Bochs (tests/os88qmpmega.py) whose VGA carries Bochs's VBE
    (`vga: extension=vbe`, tools/os88bochs.py) - the gate disk rebuilt on
    mega.img with its SYSTEM.CFG (mega_twin), the shipped apps disk as
    megaapps.img. The desktop comes up on the VBE in real mode exactly as on
    kern_big, and mega_enter then hands VESA.DRV its selectors"""
    # DECLARED=False: B is a scratch disk the row built itself (win16vesa's),
    # which no suite row can declare as an artefact
    os88fixture.need(img, b) if declared else os88fixture.need(img)
    if os88qemu.MEGA:       # (and every vesa* row's, through `img`/`b`)
        import os88qmpmega
        launch.srv = os88qmpmega.Server(sock or SOCK, pidfile or PIDFILE,
                                        _B.at(img), _B.at(b), ne2k=False)
        return
    em = "qemu" + "-system-i386"     # never whole on a command line: kill_stale
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at("build/vesa.img"), _B.at("build/apps.img"), SOCK, PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(PIDFILE, SOCK)


def byte(q, sym, off=0):
    return q.read(os88sym.linear(sym) + off, 1)[0]


def word(q, sym, off=0):
    b = q.read(os88sym.linear(sym) + off, 2)
    return b[0] | (b[1] << 8)


def desk_up(q, fails, cap=12.0, autostart=True):
    """The VESA desktop UP, on the GUEST's clock - and, for a gate disk
    whose AUTOSTRT opens a package, that package's instance LIVE and the UI
    finished with its first paint (os88qemu.ui_done, capped at `cap` guest
    seconds, which is the fixed pause it replaces). False, with the reason
    in `fails`, when the desktop never came.

    It was a 60 s HOST deadline around vid_kind and then `pace(q, 12.0)`
    "for the autostart's load and first paint" - a pause something was
    assumed to have finished inside, which on QEMU buys a starved guest less
    of the machine (docs/plans/SOAK-PARALLEL.md 17.5). vesafsx's Alt+Enter
    landed with Gorillas' bracket not taken in the 2026-10-25 soak. And
    vid_kind is `.bss`: read before kmain has expanded the kernel it is
    the packed stream, so the desktop is gated first (kernel_up)."""
    if not os88qemu.kernel_up(q, os88sym.linear, secs=120.0,
                              what="the VESA desktop"):
        fails.append("the desktop never came up")
        return False
    if not os88qemu.acted(q, lambda: byte(q, "vid_kind") == VID_VESA,
                          secs=20.0, what="vid_kind = VID_VESA", poll=0.25):
        fails.append("the desktop never reached VID_VESA")
        return False
    if autostart:
        import os88geom
        if not os88qemu.acted(q, lambda: bool(os88geom.instances(
                q, os88sym.linear)), secs=60.0,
                what="the autostart's instance", poll=0.25):
            fails.append("the AUTOSTRT link opened no instance")
            return False
        os88qemu.ui_done(q, os88sym.linear, cap=cap,
                         what="the autostart's first paint")
    return True


def screendump(q, path):
    # THIS PROCESS'S file, whatever `path` says: every vesa* row passed the
    # same build/vesa-shot, and two of them in the emulator lane's two slots
    # each unlinked the other's dump or read the other machine's screen. The
    # name is kept for the caller; the directory is os88qemu's RUNDIR
    ppm = os.path.join(os88qemu.RUNDIR, os.path.basename(path) + ".ppm")
    q.hmp('screendump "%s"' % ppm)
    w, h, pix = shot.read_ppm(ppm)
    os.unlink(ppm)
    return w, h, pix


class Mouse:
    """tools/mouse.py, one process per action, on the 1024 x 768 screen."""

    def run(self, *args):
        subprocess.run(["python3", "tools/mouse.py", "--screen",
                        "%dx%d" % (WANT_W, WANT_H), SOCK] + list(args),
                       cwd=ROOT, check=True, capture_output=True)

    def click(self, x, y):
        self.run("click", str(x), str(y))

    def press(self, x, y):                  # menus: press, drag, release
        self.run("to", str(x), str(y))
        self.run("down")

    def release_at(self, x, y):
        self.run("to", str(x), str(y))
        self.run("up")

    def dblclick(self, x, y):
        self.run("to", str(x), str(y))
        subprocess.run(["python3", "tools/qmp.py", SOCK,
                        "mouse_button 1", "sleep 0.08", "mouse_button 0",
                        "sleep 0.12",
                        "mouse_button 1", "sleep 0.08", "mouse_button 0"],
                       cwd=ROOT, check=True, capture_output=True)


def dither_at(pix, w, x0, y0):
    """Is the 2x2 block at (x0, y0) the desktop's 50% dither?"""
    blk = {px(pix, w, x0 + dx, y0 + dy) for dx in (0, 1) for dy in (0, 1)}
    return (0, 0, 0) in blk and (255, 255, 255) in blk


def checker_at(pix, w, x0, y0):
    """...and is it the CHECKERBOARD: neighbours differ along x and along y,
    the diagonal agrees. dither_at is satisfied by a pattern's vertical
    stripes too (a tile row holds black and white), which is how the gate
    missed the runaway the first time."""
    a, b = px(pix, w, x0, y0), px(pix, w, x0 + 1, y0)
    c, d = px(pix, w, x0, y0 + 1), px(pix, w, x0 + 1, y0 + 1)
    return a != b and a != c and a == d and {a, b} == {(0, 0, 0), (255, 255, 255)}


def white_share(pix, w, x0, y0, x1, y1):
    n = tot = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            tot += 1
            if px(pix, w, x, y) == (255, 255, 255):
                n += 1
    return n / max(1, tot)


def px(pix, w, x, y):
    i = (y * w + x) * 3
    if os88qemu.MEGA:
        # Bochs's X display widens RGB565 by filling the low bits with ones -
        # the driver's white 0FFFFh is (251, 255, 251) - where QEMU, and
        # vesablit4's q565, replicate the high bits. Re-expanded QEMU's way
        # here, so every row compares a 565 pixel the same on both
        r, g, b = pix[i] >> 3, pix[i + 1] >> 2, pix[i + 2] >> 3
        return (r << 3 | r >> 2), (g << 2 | g >> 4), (b << 3 | b >> 2)
    return pix[i], pix[i + 1], pix[i + 2]


def nonblack_share(pix, w, x0, y0, x1, y1):
    n = tot = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            tot += 1
            if px(pix, w, x, y) != (0, 0, 0):
                n += 1
    return n / max(1, tot)


def main():
    out_png = None
    if "--png" in sys.argv:
        out_png = sys.argv[sys.argv.index("--png") + 1]
    kill_stale()
    fails = []
    try:
        launch()
        q = heapmap.Qmp(SOCK)
        for _ in range(200):
            try:
                q.hmp("info status")
                break
            except OSError:
                time.sleep(0.1)

        # vx_boot_x runs in kmain after kmain_o returns; [vid_kind] moving to
        # VID_VESA is bvs_switch's store and the signal the whole chain ran
        os88qemu.acted(q, lambda: byte(q, "vid_kind") == VID_VESA, 120.0,
                       "vid_kind = VID_VESA")
        kind = byte(q, "vid_kind")
        if kind != VID_VESA:
            seg = word(q, "vesa_row", 2)
            err = byte(q, "vesa_row", 14)
            fails.append("vid_kind %d, want %d: the desktop did not switch "
                         "onto the VBE (vesa_row DRVR_SEG %04X, DRVR_ERR %d)"
                         % (kind, VID_VESA, seg, err))
            raise SystemExit("\n".join(fails))

        w, h = word(q, "vid_cw"), word(q, "vid_ch")
        if (w, h) != (WANT_W, WANT_H):
            fails.append("vid_cw x vid_ch %d x %d, want %d x %d (Auto on this "
                         "card, SPEC.md 120.2.3)" % (w, h, WANT_W, WANT_H))
        bpp = byte(q, "vid_planes")
        if bpp != WANT_BPP:
            fails.append("vid_planes %d, want %d: the depth is the plane count "
                         "on this kind (SPEC.md 120.4)" % (bpp, WANT_BPP))
        if word(q, "vesa_row", 2) == 0:
            fails.append("vesa_row DRVR_SEG is 0: the image is not loaded")
        err = byte(q, "vesa_row", 14)
        if err:
            fails.append("vesa_row DRVR_ERR %d, want 0" % err)
        if os88qemu.MEGA:
            # ABOVE 1MB (SPEC.md 120.17): drv_hiboot_f moved the image into
            # the pool - DRVR_PARA 0, no conventional claim held - and the
            # hook followed it to the new pair's CODE half
            seg = word(q, "vesa_row", 2)
            if word(q, "vesa_row", 8) != 0:
                fails.append("vesa_row DRVR_PARA %d: VESA.DRV still holds a "
                             "conventional claim (SPEC.md 120.17)"
                             % word(q, "vesa_row", 8))
            if word(q, "vx_ep", 2) != (seg - 8) & 0xFFFF:
                fails.append("vx_ep's segment %04X is not the image's code "
                             "half %04X" % (word(q, "vx_ep", 2), seg - 8))

        # --- the desktop's first paint, on the glass -------------------------
        os88qemu.pace(q, 3.0)       # let wm_paint_all and the dock finish
        sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
        if out_png:
            shot.png(out_png, sw, sh, pix)
            print("wrote", out_png)
        if (sw, sh) != (WANT_W, WANT_H):
            fails.append("screendump is %d x %d, want %d x %d" % (sw, sh,
                                                                   WANT_W, WANT_H))
        else:
            bar = nonblack_share(pix, sw, 0, 0, sw, 20)
            if bar < 0.5:
                fails.append("the menu bar's band is %.0f%% non-black; the "
                             "chrome was not painted" % (100 * bar))
            dock = nonblack_share(pix, sw, 0, sh - 24, sw, sh)
            if dock < 0.3:
                fails.append("the dock's band is %.0f%% non-black" % (100 * dock))
            # the desktop dither: a 2x2 block in the open desktop has both
            # black and white (gfx_fill_gray through the driver)
            x0, y0 = sw // 2, sh // 2
            blk = {px(pix, sw, x0 + dx, y0 + dy) for dx in (0, 1) for dy in (0, 1)}
            if not ((0, 0, 0) in blk and (255, 255, 255) in blk):
                fails.append("the desktop at (%d, %d) is %r, want the 50%% "
                             "dither of black and white" % (x0, y0, sorted(blk)))

        # --- the driving half: a menu down and up, a window opened ---------
        if not fails:
            m = Mouse()
            m.press(135, 9)                     # File, on the menu bar: a
            os88qemu.pace(q, 1.5)               # menu is press, drag, release
            sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if out_png:
                shot.png(out_png.replace(".png", "-menu.png"), sw, sh, pix)
            # the drop's box sits under the title: a white run where the
            # dither was (its save-under was taken through the driver)
            share = white_share(pix, sw, 125, 24, 185, 40)
            if share < 0.7:
                fails.append("File menu: %.0f%% white under the title, want a "
                             "dropped menu's box" % (100 * share))
            m.release_at(600, 400)              # ...released away: it closes
            os88qemu.pace(q, 1.5)
            sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            # ...checked INSIDE the box's rect, at both ends of a row the
            # drop covered: a restore put back at the wrong x leaves the
            # right half a ghost (S2 found exactly that)
            if not (dither_at(pix, sw, 130, 30) and dither_at(pix, sw, 200, 30)
                    and dither_at(pix, sw, 240, 44)):
                fails.append("File menu closed: the dither under it did not "
                             "come back whole (the restore)")
            # the A: icon at the desktop's right edge (desk zone 0): a Disk
            # window opens on a double-click
            m.dblclick(ICON_X, 45)
            os88qemu.pace(q, 4.0)
            sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if out_png:
                shot.png(out_png.replace(".png", "-disk.png"), sw, sh, pix)
            # a window somewhere on the desktop: a white title band at least
            # 200 px wide on some row between the bar and the dock
            found = False
            for y in range(24, sh - 40, 4):
                run = best = 0
                for x in range(0, sw):
                    if px(pix, sw, x, y) == (255, 255, 255):
                        run += 1
                        best = max(best, run)
                    else:
                        run = 0
                if best >= 200:
                    found = True
                    break
            if not found:
                fails.append("no Disk window after a double-click on A: - no "
                             "white run of 200 px on any row")
            # the B: icon under it: the apps disk's root overflows a Disk
            # window, so this one draws the chevron band (a pattern fill);
            # the desktop's left margin must be the dither still, every
            # block of it - the runaway covered 64 whole rows
            m.dblclick(ICON_X, 100)
            os88qemu.pace(q, 5.0)
            sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if out_png:
                shot.png(out_png.replace(".png", "-disk2.png"), sw, sh, pix)
            # B:'s root is four folders; APPS (the first row of the second
            # window, which cascades to a fixed place) holds twenty files,
            # more than the list shows
            m.dblclick(165, 143)
            os88qemu.pace(q, 5.0)
            sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if out_png:
                shot.png(out_png.replace(".png", "-apps.png"), sw, sh, pix)
            bad = [y for y in range(24, sh - 40, 2)
                   if not checker_at(pix, sw, 2, y)]
            # ...and the menu bar's disk widget is DOWN: the bar between the
            # menus and the clock, every row of it, is white again after
            # the transfers that opened two windows (SPEC.md 12.8, 120.5:
            # on a 1024-wide bar the widget sits past the composer's cells
            # and fpg_finish has to erase its band rows itself)
            left = [(x, y) for y in range(1, 18) for x in range(WANT_W - 424, WANT_W - 164, 2)
                    if px(pix, sw, x, y) != (255, 255, 255)]
            if left:
                fails.append("the disk widget's chrome is still on the bar after "
                             "the transfers: %d non-white pixels in the widget's band "
                             "(first at %r)" % (len(left), left[0]))
            if bad:
                fails.append("B:\\APPS open: the desktop's left margin is not "
                             "the dither on %d row pairs (first at y=%d) - a "
                             "fill ran past its rect" % (len(bad), bad[0]))
            # ...and it SCROLLS: one click on the list's down arrow is
            # fm_scrollpaint's blit (gfx_scroll, the driver's VX_SCROLL) of
            # every row up FM_ROW_H = 16 and one row lettered at the bottom.
            # The driver cut the row width from CX after `mov cl, 3`, so
            # every row moved 24 pixels - the icons - and the names stayed
            # where they were (reported on a VESA desktop, then here). The
            # pointer is parked off the window for both dumps
            m.run("to", "600", "400")
            os88qemu.pace(q, 0.5)
            sw, sh, before = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            m.click(432, 269)
            m.run("to", "600", "400")
            os88qemu.pace(q, 1.5)
            sw, sh, pix = screendump(q, os.path.join(ROOT, "build", "vesa-shot"))
            if out_png:
                shot.png(out_png.replace(".png", "-scroll.png"), sw, sh, pix)
            moved = sum(1 for y in range(140, 240) for x in range(128, 420)
                        if px(pix, sw, x, y) != px(before, sw, x, y + 16))
            if moved:
                fails.append("B:\\APPS scrolled one row: %d pixels of the list "
                             "band are not the band 16 rows below them before "
                             "the click (the scroll blit did not move the "
                             "rows)" % moved)
            elif before == pix:
                fails.append("B:\\APPS: the down arrow changed nothing - the "
                             "click missed, so the scroll was not tested")
    finally:
        pass
    if fails:
        print("vesa: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesa: ok - %dx%d at %dbpp on VID_VESA, chrome and dither drawn"
          % (WANT_W, WANT_H, WANT_BPP))
    return 0


if __name__ == "__main__":
    sys.exit(main())
