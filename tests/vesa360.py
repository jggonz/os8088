#!/usr/bin/env python3
"""A 360KB system disk carries no VESA.DRV, and says so honestly (SPEC.md 24.3.1.6).

    python3 tests/vesa360.py [--break] [--png-dir DIR]

The owner's decision of 2026-12-05: "The VESA driver can be left off 360k
entirely; a machine booting off a 360k disk has no business with a VESA gfx
card." Boots build/os8088-360.img on QEMU's standard VGA, whose BIOS carries a
VBE 2.0+ - so a VBE card IS present and nothing but the missing file keeps
VESA off - and asserts:

  0. HOST: the FAT carries no VESA.DRV (read off the image, not the Makefile);
  1. the desktop comes up on the VGA, `VID_A_VESA` dark, `vesa_row` unloaded;
  2. the Drivers page's VESA row is in the honest state: ticking it loads
     nothing - `vesa_row` stays unloaded, `VID_A_VESA` stays dark, the display
     stays the VGA, and the heap's claim count does not move (no leak);
  3. ticking it again changes nothing either.

A second boot (`--cfg`) is the disk-swap case: SYSTEM.CFG as a 1.44MB install
leaves it, DW bit 9 WANTING VESA.DRV, on this disk without the file. The boot
must come up on the VGA with the row unloaded and the plain DRVE_NOENT ("Not
on the system disk") in it - no worse than any other absent driver. The
default invocation runs both boots.

`--break` puts the driver back: the row refuses to boot a disk that has it
(the host half) - the red-on-break proof (docs/WRITING-TESTS.md 1).

QEMU by name on CLAUDE.md's closed list (tests/vesa.py's reason): a VBE BIOS
is what would let the attach succeed, and only QEMU's VGA has one here.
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
from os88geom import MBAR_H, MENU_ITEM_H, MC_SIZE, MEM_MAX, TITLE_H, VID_VESA   # noqa: E402

KIND_VGA = 0                      # kernel/viddet.inc VID_VGA
CP_IDRV = 2                     # kernel/ctrl.inc: the Drivers record
DRVR_SZ, DRVR_SEG = 16, 2



def main():
    brk = "--break" in sys.argv
    cfg = "--cfg" in sys.argv
    if not cfg and "--one" not in sys.argv:
        rc = 0
        for extra in ("--one", "--cfg"):
            rc |= subprocess.run([sys.executable, __file__, extra]
                                 + sys.argv[1:], cwd=ROOT).returncode
        return rc
    pngdir = None
    if "--png-dir" in sys.argv:
        pngdir = sys.argv[sys.argv.index("--png-dir") + 1]
        os.makedirs(pngdir, exist_ok=True)
    img = "build/os8088-360.img"
    os88fixture.need(img, "build/vesa.drv")
    fails = []
    if brk or cfg:
        # a scratch copy: the driver PUT BACK (the row must go red), or a
        # SYSTEM.CFG that wants it
        import shutil
        scratch = os.path.join(ROOT, "build", "vesa360-scratch.img")
        shutil.copyfile(_B.at(img), scratch)
        if brk:
            add = (_B.at("build/vesa.drv"), "VESA.DRV")
        else:
            cf = os.path.join(ROOT, "build", "vesa360-system.cfg")
            with open(cf, "wb") as f:     # the Makefile's vxcfg/system.cfg
                f.write(b"O88CFG\0\0" + (3).to_bytes(2, "little") + b"DW"
                        + bytes([1, 2]) + (1 << 9).to_bytes(2, "little")
                        + b"\0\0")
            add = (cf, "SYSTEM.CFG")
        subprocess.run(["python3", "tools/os88fat.py", "add", scratch, *add],
                       cwd=ROOT, check=True, capture_output=True)
        img = "build/vesa360-scratch.img"
    # 0. HOST: the FAT itself, not the Makefile's say-so
    ls = subprocess.run(["python3", "tools/os88fat.py", "ls", _B.at(img)],
                        cwd=ROOT, capture_output=True, text=True).stdout
    if "VESA.DRV" in ls:
        fails.append("host: %s carries VESA.DRV" % img)
    apps = None
    vesa.kill_stale()
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(img), vesa.SOCK, vesa.PIDFILE),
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
    if b("vid_kind") != KIND_VGA or lit() or seg():
        fails.append("start: kind %d, VID_A_VESA %s, row seg %04x - want the "
                     "VGA with VESA not loaded" % (b("vid_kind"), lit(), seg()))
    if cfg:
        err = b("vesa_row", 14)
        look("cfg-desktop.png")
        if err != 2:
            fails.append("cfg: vesa_row DRVR_ERR %d, want DRVE_NOENT (2)" % err)
        if not fails:
            print("vesa360 --cfg: ok - SYSTEM.CFG wanting VESA.DRV on a disk "
                  "without it: VGA desktop, row unloaded, DRVE_NOENT")
            return 0
        print("vesa360 --cfg: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    open_panel(CP_IDRV)
    wx, wy = dispcp._cp_win(q, S)
    cx, cy = wx + 1, wy + TITLE_H
    look("1-drivers.png")

    def nclaims():
        raw = q.read(S("mem_tab"), MEM_MAX * MC_SIZE)
        return sum(1 for i in range(MEM_MAX)
                   if raw[i * MC_SIZE] | raw[i * MC_SIZE + 1])

    def click_row():
        if 0 <= row - b("cp_dtop") < dispcp.CP_DVIS:
            vis = row - b("cp_dtop")
        else:
            dispcp.drv_show(mo, cx, cy, row, settle)
            vis = row - b("cp_dtop")
        mo.click(cx + dispcp.CP_RX + 8, dispcp.drv_row_y(cy, vis))

    claims0 = nclaims()
    for n in (1, 2):
        click_row()
        os88qemu.pace(q, 3.0)
        settle()
        look("2-tick%d.png" % n)
        if seg() or lit():
            fails.append("tick %d: row seg %04x, VID_A_VESA %s - a missing "
                         "file must load and light nothing" % (n, seg(), lit()))
        if b("vid_kind") != KIND_VGA:
            fails.append("tick %d: the display left the VGA (kind %d)"
                         % (n, b("vid_kind")))
        if nclaims() != claims0:
            fails.append("tick %d: %d heap claims, %d before - a leak"
                         % (n, nclaims(), claims0))
    if fails:
        print("vesa360: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesa360: ok - no VESA.DRV on %s, VGA desktop with a VBE card "
          "present, two ticks loaded nothing and kept %d claims" % (img, claims0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
