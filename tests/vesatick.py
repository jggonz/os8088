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

  2b. FSXM_VBE8 (SPEC.md 120.16) is offered at once: the attach asks the
     driver's VXV_FSX as the boot's vx_boot_x does, so `fsx_vbe` (zero before
     the tick, and while VID_A_VESA is dark `fsx_vbeok` strikes id 9 whatever
     it holds) carries mode 0101h, stride 640, five 64KB pages after it -
     what OSAPI_FSX_CAPS' bit 9 is made of. Before this the 640x480x256
     bracket was not offered until the next boot. The red is the call to
     cp_vx_fsx removed from cp_vx_attach (either arm).

`--break` neuters the attach in the running guest (a `ret` over
`cp_vx_attach`'s first byte, found by its code in the heap) and the row must
then FAIL at step 2: that is the red-on-break proof (docs/WRITING-TESTS.md 1).

UNDER $OS88_MEGA it is `mega-vesatick` (tests/megaport.txt, SPEC.md 120.21):
Bochs's VBE behind the same socket (tests/vesa.py's launch), kern_mega's
attach in PROTECTED MODE. Step 2 also wants `[vx_ep]` on the image's code
half : vx_prim, the image moved above 1MB (DRVR_PARA 0) and row 4's segment
a selector; step 3 every claim and pool block as before the tick and the
hook on vx_null : 0060h; step 4 the same pair again or the first one freed;
step 5 Bochs's best, 800x600x16, with the desktop's dither on the glass.
`--break` there makes CTRL.DRV's real-mode trampoline (cpm_tr) answer
`stc / retf 2`, so ATTACH is refused and step 2 fails.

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
DRVR_SZ, DRVR_SEG, DRVR_PARA = 16, 2, 8
MEGA = os88qemu.MEGA
# kern_mega's cpm_tr (kernel/ctrl.inc, SPEC.md 120.21): sti / push cs /
# call +3 / retf 2 - the trampoline ATTACH runs through in real mode
# the first bytes of VESA.DRV's vx_prim, VXS_ENT: push bp / mov bp, sp /
# push ds / push es / push ax
VX_PRIM = bytes([0x55, 0x89, 0xE5, 0x1E, 0x06, 0x50])
TRAMP = bytes([0xFB, 0x0E, 0xE8, 0x03, 0x00, 0xCA, 0x02, 0x00, 0x1E, 0x68])


def claims():
    """Every claim and pool block (kern_mega), to see a tick leave nothing."""
    if not MEGA:
        return []
    import os88qmpmega
    return os88qmpmega.claims()


def main():
    brk = "--break" in sys.argv
    pngdir = None
    if "--png-dir" in sys.argv:
        pngdir = sys.argv[sys.argv.index("--png-dir") + 1]
        os.makedirs(pngdir, exist_ok=True)
    img, apps = "build/os8088.img", "build/apps.img"
    vesa.kill_stale()
    if MEGA:
        # mega-vesatick (tests/megaport.txt): Bochs behind the same socket,
        # on build/mega.img - the shipped system disk, VESA.DRV not wanted
        vesa.launch(img, apps)
    else:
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

    if brk and MEGA:
        # kern_mega's arm (SPEC.md 120.21): CTRL.DRV's trampoline - the code
        # ATTACH runs through in real mode - made `stc / retf 2`, wherever
        # the panel's image is (above 1MB once mod_hi moved it): every copy
        hits = []
        for base in list(range(0x10000, 0xA0000, 0x10000)) + \
                list(range(0x100000, 0x1000000, 0x100000)):
            n = 0x10000 if base < 0x100000 else 0x100000
            blk = q.read(base, n + 16)
            i = blk.find(TRAMP)
            while i >= 0:
                hits.append(base + i)
                i = blk.find(TRAMP, i + 1)
        if not hits:
            print("vesatick: --break could not find cpm_tr in CTRL.DRV")
            return 2
        for a in sorted(set(hits)):
            os88qemu.poke(q.hmp, a, b"\xF9\xCA\x02\x00")
    elif brk:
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
    if vesa.word(q, "fsx_vbe"):
        fails.append("start: fsx_vbe is already %04X with VESA not attached"
                     % vesa.word(q, "fsx_vbe"))
    before = claims()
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
    if MEGA and lit():
        # armed as mega_vxpm arms it at boot, and moved above 1MB as the
        # boot's drv_hiboot_f moves it (SPEC.md 120.21.3)
        if ep != (seg() - 8) & 0xFFFF:
            fails.append("tick: [vx_ep+2] %04x is not the image's code half "
                         "(%04x - 8)" % (ep, seg()))
        elif q.read(os88qemu.lin(seg()) + w("vx_ep"), 6) != VX_PRIM:
            fails.append("tick: [vx_ep] %04x is not the image's VXS_ENT "
                         "(vx_prim)" % w("vx_ep"))
        if os88qemu.lin(seg()) < 0x100000 or w("vesa_row", DRVR_PARA):
            fails.append("tick: the image stayed at %06x, DRVR_PARA %d - "
                         "want it moved above 1MB" % (
                             os88qemu.lin(seg()), w("vesa_row", DRVR_PARA)))
        if w("vid_vxrow") == 0xA000:
            fails.append("tick: vid_tab row 4's segment is A000h, a real "
                         "segment - want the window's selector")
    seg1 = seg()
    look("2-ticked.png")
    # FSXM_VBE8 offered NOW (120.16): fsx_vbeok's two tests, read as the
    # kernel reads them - VID_A_VESA lit and [fsx_vbe] >= 1 - and the answer
    # VXV_FSX gave: mode 0101h, BytesPerScanLine 640, five 64KB pages
    vbe = q.read(S("fsx_vbe"), 7)
    fmode, fstride = vbe[0] | vbe[1] << 8, vbe[2] | vbe[3] << 8
    print("vesatick: after the tick fsx_vbe = mode %04X stride %d step %d "
          "pages %d, VID_A_VESA %s" % (fmode, fstride, vbe[4] | vbe[5] << 8,
                                       vbe[6], lit()))
    if not (lit() and fmode >= 1):
        fails.append("tick: FSXM_VBE8 (id 9) is not offered: VID_A_VESA %s, "
                     "fsx_vbe mode word %04X - the attach did not ask VXV_FSX "
                     "(only the boot does)" % (lit(), fmode))
    elif (fmode, fstride, vbe[6]) != (0x0101, 640, 5):
        fails.append("tick: fsx_vbe is mode %04X stride %d pages %d, want "
                     "0101h, 640, 5" % (fmode, fstride, vbe[6]))

    # --- 3. UNTICK ---------------------------------------------------------
    click_row()
    os88qemu.acted(q, lambda: seg() == 0, 30.0, "VESA.DRV unloaded")
    settle()
    look("2b-unticked.png")
    if seg() or lit():
        fails.append("untick: row seg %04x, VID_A_VESA %s - want both down"
                     % (seg(), lit()))
    if MEGA:
        if (w("vx_ep"), w("vx_ep", 2)) != (os88sym.syms()["vx_null"],
                                           0x0060):
            fails.append("untick: vx_ep %04x:%04x - want vx_null on the "
                         "kernel's code selector" % (w("vx_ep", 2), w("vx_ep")))
        after = claims()
        if after != before:
            fails.append("untick: the heap and pool are not as before the "
                         "tick - %s leaked" % sorted(set(after) - set(before)))

    # --- 4. TICK again: the same block ------------------------------------
    click_row()
    os88qemu.acted(q, lambda: seg() != 0 and lit(), 30.0,
                   "VESA.DRV loaded and lit again")
    settle()
    if not lit():
        fails.append("re-tick: VID_A_VESA is dark")
    if MEGA:
        # a selector PAIR now: the same one again, or another while the
        # first is free (drv_release gave it back - SPEC.md 120.21.3)
        if lit() and seg() != seg1 and seg1 in [c[0] for c in claims()]:
            fails.append("re-tick: image at %04x, first %04x still held"
                         % (seg(), seg1))
        if lit() and (w("vx_ep", 2) != (seg() - 8) & 0xFFFF or q.read(
                os88qemu.lin(seg()) + w("vx_ep"), 6) != VX_PRIM):
            fails.append("re-tick: [vx_ep] %04x:%04x is not the image's "
                         "code half : vx_prim" % (w("vx_ep", 2), w("vx_ep")))
    elif lit() and seg() != seg1:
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
    try:
        settle()                # the switch's repaint, on the guest's clock
    except os88qemu.GuestStopped as e:
        why = str(e)
        if MEGA:                # ...and kern_mega's fatal line, if one
            import os88qmpmega
            try:
                why = os88qmpmega.live().m.box.fault() or why
            except Exception:       # (the stopped machine's state, if any)
                pass
        print("vesatick: FAIL")
        print("  Set Primary: the machine stopped - %s" % why)
        return 1
    os88qemu.pace(q, 3.0)
    screen[0] = "%dx%d" % (vesa.WANT_W, vesa.WANT_H)
    want = (vesa.WANT_W, vesa.WANT_H, vesa.WANT_BPP)
    if b("vid_kind") != VID_VESA:
        fails.append("Set Primary: kind %d, want VID_VESA" % b("vid_kind"))
    elif (w("vid_cw"), w("vid_ch"), b("vid_planes")) != want:
        fails.append("Set Primary: %dx%dx%d, want %dx%dx%d"
                     % ((w("vid_cw"), w("vid_ch"), b("vid_planes")) + want))
    else:
        # DRAWN, through the hook the tick armed: the desktop's dither is on
        # the packed glass (a hook left on vx_null draws nothing)
        sw, sh, pix = vesa.screendump(q, os.path.join(ROOT, "build",
                                                      "vesatick-shot"))
        if (sw, sh) != want[:2] or not vesa.dither_at(
                pix, sw, sw // 2 & ~1, sh - 40):
            fails.append("Set Primary: the glass is %dx%d with no desktop "
                         "dither at its foot - nothing was drawn" % (sw, sh))
    look("4-vesa.png")

    if fails:
        print("vesatick: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesatick: ok - tick attached at %04x with no restart, untick/tick "
          "%s, Set Primary landed on %dx%dx%d" % (
              (seg1, "left every claim as it was" if MEGA else "reused it")
              + want))
    return 0


if __name__ == "__main__":
    sys.exit(main())
