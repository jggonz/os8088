#!/usr/bin/env python3
"""VESA.DRV attaches the moment its Drivers-page tick is made (SPEC.md 120.14).

    python3 tests/vesatick.py [--break] [--png-dir DIR]

Boots the ordinary system disk (build/os8088.img: VESA.DRV on it, NOT wanted)
on QEMU's standard VGA, whose BIOS carries a VBE 2.0+, and drives the
Control Panel's compact Drivers page:

  1. before the tick: the desktop is the 640x480 VGA's, `VID_A_VESA` is dark
     and `vesa_row` is not loaded;
  2. TICK: `vesa_row` is loaded, `VID_A_VESA` is LIT and `[vx_ep+2]` armed -
     with no restart (the old build lit nothing until the next boot) - and
     the display is still the VGA's: the attach does not switch;
  3. UNTICK: the row is down and `VID_A_VESA` dark again;
  4. TICK again: lit again, in the SAME segment as the first - the image was
     freed and claimed afresh, nothing leaked;
  5. the Display page lists the Vesa row; selecting it and Set Primary puts
     the desktop on `VID_VESA` at the card's 1024x768x16.

`--break` neuters the attach in the running guest (a `ret` over
`cp_vx_attach`'s first byte, found by its code in the heap) and the row must
then FAIL at step 2: that is the red-on-break proof (docs/WRITING-TESTS.md 1).

QEMU by name on CLAUDE.md's closed list (tests/vesa.py's reason): a VBE BIOS
is what the attach probes, and only QEMU's VGA has one here. Nothing is a time.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import subprocess                                           # noqa: E402
import cpface                                               # noqa: E402
import dispcp                                               # noqa: E402
import os88build as _B                                      # noqa: E402
import os88fixture                                          # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import xmcheck                                              # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, TITLE_H, VID_VESA             # noqa: E402

VID_VGA = 0
CP_IDRV = 2                     # kernel/ctrl.inc: the Drivers record
DRVR_SZ, DRVR_SEG = 16, 2


def main():
    brk = "--break" in sys.argv
    pngdir = None
    if "--png-dir" in sys.argv:
        pngdir = sys.argv[sys.argv.index("--png-dir") + 1]
        os.makedirs(pngdir, exist_ok=True)
    img, apps = "build/os8088.img", "build/apps.img"
    os88fixture.need(img, apps)
    vesa.kill_stale()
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
    q = heapmap.Qmp(vesa.SOCK)
    q.sock = vesa.SOCK
    q.readseg = lambda seg, off, n: q.read((seg << 4) + off, n)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)
    S = os88sym.linear
    hmp = lambda *c: xmcheck.qmp(vesa.SOCK, *c)         # noqa: E731
    fails = []

    def idle():
        try:
            return os88qemu.ui_idle(q, S)
        except OSError:
            return False

    def settle(m=None, card=None):
        os88qemu.acted(q, idle, secs=30, what="the UI task idle", poll=0.05)

    def look(name):
        if pngdir:
            shot.png(os.path.join(pngdir, name), *vesa.screendump(
                q, os.path.join(ROOT, "build", "vesatick-shot")))

    def w(sym, off=0):
        return vesa.word(q, sym, off)

    def b(sym, off=0):
        return vesa.byte(q, sym, off)

    row = (S("vesa_row") - S("drv_tab")) // DRVR_SZ

    def seg():
        return int.from_bytes(q.read(S("vesa_row") + DRVR_SEG, 2), "little")

    def lit():
        return bool(b("vid_avail") & (1 << VID_VESA))

    os88qemu.acted(q, idle, secs=90, what="the desktop's UI task idle")
    screen = ["640x480"]

    def run(*a):
        subprocess.run(["python3", "tools/mouse.py", "--screen", screen[0],
                        vesa.SOCK] + list(a), cwd=ROOT, check=True,
                       capture_output=True)

    class Mo:
        def click(self, x, y, settle=None):
            run("click", str(x), str(y))
            os88qemu.pace(q, 1.5)
    mo = Mo()

    def open_panel(page):
        cpface.compact(q, S)
        run("to", "12", "8")
        run("down")
        os88qemu.pace(q, 0.8)
        run("to", "12", str(MBAR_H + 1 + MENU_ITEM_H + 8))
        os88qemu.pace(q, 0.8)
        run("up")
        os88qemu.acted(q, lambda: dispcp._cp_win(q, S) is not None, 20.0,
                       "the Control Panel window")
        os88qemu.pace(q, 1.5)
        hide = q.read(S("cp_hide"), 1)[0]
        r = sum(1 for k in range(page) if not (hide & (1 << k)))
        wx, wy = dispcp._cp_win(q, S)
        mo.click(wx + 1 + dispcp.CP_IX + 30,
                 wy + TITLE_H + 1 + dispcp.CP_I0Y + r * dispcp.CP_IROWH
                 + dispcp.CP_IROWH // 2)
        os88qemu.acted(q, lambda: b("cp_sel") == page, 10.0,
                       "Control Panel page %d" % page)

    def close_panel():
        wx, wy = dispcp._cp_win(q, S)
        mo.click(wx + 10, wy + TITLE_H // 2)
        os88qemu.acted(q, lambda: dispcp._cp_win(q, S) is None, 10.0,
                       "the Control Panel closing")
        os88qemu.acted(q, lambda: not b("cp_wdirty"), 30.0, "SYSTEM.CFG owed")
    settle()
    # --- 1. the starting point ---------------------------------------------
    if b("vid_kind") != VID_VGA or lit() or seg():
        fails.append("start: kind %d, VID_A_VESA %s, row seg %04x - want the "
                     "VGA with VESA not loaded" % (b("vid_kind"), lit(), seg()))

    open_panel(CP_IDRV)
    wx, wy = dispcp._cp_win(q, S)
    cx, cy = wx + 1, wy + TITLE_H
    look("1-drivers.png")

    if brk:
        # find cp_vx_attach by its first instructions in the heap and make
        # it a `ret`: push ax / cx / dx / si / di / bp / es, mov bp,[bx+DRVR_ENT]
        pat = bytes([0x50, 0x51, 0x52, 0x56, 0x57, 0x55, 0x06, 0x8B, 0x6F, 0x0A])
        hit = None
        for base in range(0x10000, 0x9F000, 0x8000):
            blk = q.read(base, 0x8000 + 16)
            i = blk.find(pat)
            if i >= 0:
                hit = base + i
                break
        if hit is None:
            print("vesatick: --break could not find cp_vx_attach")
            return 2
        os88qemu.poke(q.hmp, hit, b"\xC3")

    def click_row():
        # the list scrolls DOWN only (dispcp.drv_show): once the row is on
        # the pane, do not scroll again - the list would run past it
        if 0 <= row - b("cp_dtop") < dispcp.CP_DVIS:
            vis = row - b("cp_dtop")
        else:
            dispcp.drv_show(mo, cx, cy, row, settle)
            vis = row - b("cp_dtop")
        mo.click(cx + dispcp.CP_RX + 8, dispcp.drv_row_y(cy, vis))

    # --- 2. TICK -----------------------------------------------------------
    click_row()
    os88qemu.acted(q, lambda: seg() != 0 and lit(), 30.0,
                   "VESA.DRV loaded and VID_A_VESA lit")
    settle()
    if not seg():
        fails.append("tick: vesa_row was not loaded")
    if not lit():
        fails.append("tick: VID_A_VESA is dark - the attach did not run (the "
                     "old build said 'Restart to use VESA Display')")
    ep = w("vx_ep", 2)
    if lit() and not ep:
        fails.append("tick: vx_ep's segment is 0 - the image is not armed")
    if b("vid_kind") != VID_VGA:
        fails.append("tick: the display left the VGA (kind %d): the attach "
                     "must not switch" % b("vid_kind"))
    seg1 = seg()
    look("2-ticked.png")

    # --- 3. UNTICK ---------------------------------------------------------
    click_row()
    os88qemu.acted(q, lambda: seg() == 0, 30.0, "VESA.DRV unloaded")
    settle()
    look("2b-unticked.png")
    if seg() or lit():
        fails.append("untick: row seg %04x, VID_A_VESA %s - want both down"
                     % (seg(), lit()))

    # --- 4. TICK again: the same block ------------------------------------
    click_row()
    os88qemu.acted(q, lambda: seg() != 0 and lit(), 30.0,
                   "VESA.DRV loaded and lit again")
    settle()
    if not lit():
        fails.append("re-tick: VID_A_VESA is dark")
    if lit() and seg() != seg1:
        fails.append("re-tick: image at %04x, first at %04x - the first was "
                     "not freed" % (seg(), seg1))

    # --- 5. the Display page offers it, and Set Primary switches ----------
    close_panel()
    open_panel(dispcp.CP_IVID)
    wx, wy = dispcp._cp_win(q, S)
    avail = b("vid_avail")
    rowh = dispcp._rowh()
    slot = dispcp.adapter_row(avail, VID_VESA)
    gx = wx + 1 + dispcp.CP_RX + dispcp.CP_PGX + 6
    gy = wy + TITLE_H + 1 + dispcp.CPV_R0Y + slot * rowh + 6
    mo.click(gx, gy)
    os88qemu.pace(q, 1.5)
    look("3-display.png")
    if b("cp_vsel") != VID_VESA:
        fails.append("display: the Vesa row did not become the pending choice"
                     " (cp_vsel %d)" % b("cp_vsel"))
    mo.click(wx + 1 + dispcp.CP_RX + dispcp.CPV_BTNX + 40,
             wy + TITLE_H + 1 + dispcp.CPV_BTNY + 9)
    os88qemu.acted(q, lambda: b("vid_kind") == VID_VESA, 30.0,
                   "vid_kind = VID_VESA")
    os88qemu.pace(q, 2.0)
    screen[0] = "1024x768"
    if b("vid_kind") != VID_VESA:
        fails.append("Set Primary: kind %d, want VID_VESA" % b("vid_kind"))
    elif (w("vid_cw"), w("vid_ch"), b("vid_planes")) != (1024, 768, 16):
        fails.append("Set Primary: %dx%dx%d, want 1024x768x16"
                     % (w("vid_cw"), w("vid_ch"), b("vid_planes")))
    look("4-vesa.png")

    if fails:
        print("vesatick: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesatick: ok - tick attached at %04x with no restart, untick/tick "
          "reused it, Set Primary landed on 1024x768x16" % seg1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
