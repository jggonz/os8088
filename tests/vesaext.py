#!/usr/bin/env python3
"""The extended desktop on a VESA primary (SPEC.md 120.12).

    make vesatest && python3 tests/vesaext.py [--png out.png]

Boots build/vesa.img on QEMU's standard VGA (tests/vesa.py's fixture: the
desktop at 1024x768x16) and EXTENDS it onto a Hercules through the real
Control Panel, then walks the arrow across the seam both ways.

QEMU has no Hercules, and that is said rather than hidden: the HERC bit is
POKED into [vid_avail] (the probe's answer, which is the only thing
vid_dual_ok asks), so vid_disp_init really runs EXTD.DRV's Extend arm, the
mono card's ports are written to nothing and its 32KB at B000 to nothing (the
VBE window maps A000 alone), and every Hercules primitive draws into a hole.
What IS asserted is the kernel's state and the PACKED half's pixels:

  1. the Display page offers the arrangement and a click on Right EXTENDS
     (D2: before 120.12 the click set [vid_dmode] and ext_extend_b refused,
     so [vid_ndisp] stayed 1) - [vid_ndisp] 2, display 1's record a
     Hercules at (1024, MBAR_H), [vid_w] the union 1744;
  2. the HAND-OVER at the seam (120.12.3): the arrow parked on the packed
     display beside the seam is the driver's (the glass differs from the
     arrow-free reference); walked across, [cur_disp] is 1 and the packed
     glass is the reference again to the pixel - the driver's VX_CURGET put
     back the cell IT banked, though cur_move_multi had already stored the
     destination in cur_drawn; walked back, [cur_disp] is 0 and the arrow is
     the same picture it was.

Broken on purpose, each leg goes red: the refusal put back in ext_extend_b
(leg 1, [vid_ndisp] 1), and vxp_curget re-deriving its cell from cur_drawn
(leg 2, the arrow left on the packed glass at the seam). QEMU by name on
CLAUDE.md's closed list (VBE); nothing here is a time.
"""
import os
import subprocess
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
import vesa                                                 # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, TITLE_H, VID_VESA  # noqa: E402

VID_HERC = 1
VID_A_HERC = 1 << VID_HERC
HERC_W = 720
# the patch of packed glass the arrow is parked on: beside the seam, clear of
# the drive icons at the top of the right edge, and at a row the Hercules
# also has (display 1 covers virtual rows MBAR_H..MBAR_H+347)
RX0, RY0, RX1, RY1 = 984, 280, 1024, 320
PARK = (1016, 296)               # the hot spot, in that patch
AWAY = (700, 600)                # ...and somewhere the patch does not see
ACROSS = (1100, 296)             # ...and on the Hercules (rows 20..367)


def u16(q, name, off=0):
    return vesa.word(q, name, off)


def ctx_sz():
    """VID_CTX_SZ, out of THIS build: the distance between the two records."""
    return os88sym.equates()["VID_CTX_SZ"]


def walk(q, x, y, tries=40):
    """The arrow to virtual (x, y), closed-loop on [mouse_x]/[mouse_y]: the
    serial mouse is relative, and the pin tools/mouse.py makes against the
    screen's edge means nothing on a union with a dead zone in it."""
    for _ in range(tries):
        mx, my = u16(q, "mouse_x"), u16(q, "mouse_y")
        dx, dy = x - mx, y - my
        if dx == 0 and dy == 0:
            return True
        dx = max(-40, min(40, dx))
        dy = max(-40, min(40, dy))
        q.hmp("mouse_move %d %d" % (dx, dy))
        os88qemu.pace(q, 0.15)
    return False


def patch(q):
    w, h, pix = vesa.screendump(q, os.path.join(ROOT, "build", "vesaext"))
    return w, h, pix, tuple(vesa.px(pix, w, x, y)
                            for y in range(RY0, RY1) for x in range(RX0, RX1))


def main():
    out_png = None
    if "--png" in sys.argv:
        out_png = sys.argv[sys.argv.index("--png") + 1]
    vesa.kill_stale()
    fails = []
    vesa.launch()
    q = heapmap.Qmp(vesa.SOCK)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)  # host: the socket appearing
    S = os88sym.linear
    if not os88qemu.kernel_up(q, S, secs=120.0, what="the VESA desktop"):
        print("vesaext: FAIL\n  the desktop never came up")
        return 1
    os88qemu.acted(q, lambda: vesa.byte(q, "vid_kind") == VID_VESA, 60.0,
                   "vid_kind = VID_VESA")
    if vesa.byte(q, "vid_kind") != VID_VESA:
        print("vesaext: FAIL\n  the desktop did not come up on VID_VESA")
        return 1
    os88qemu.pace(q, 3.0)

    # --- a Hercules beside it, as the probe would have said -----------------
    avail = vesa.byte(q, "vid_avail")
    os88qemu.poke(q.hmp, S("vid_avail"), bytes([avail | VID_A_HERC]))

    # --- the Control Panel, Display page, Right ---------------------------
    import cpface
    cpface.compact(q, S)
    m = vesa.Mouse()
    m.run("to", "12", "8")
    m.run("down")
    os88qemu.pace(q, 0.8)
    m.run("to", "12", str(MBAR_H + 1 + MENU_ITEM_H + 8))
    os88qemu.pace(q, 0.8)
    m.run("up")
    os88qemu.pace(q, 2.0)
    win = dispcp._cp_win(q, S)
    if win is None:
        print("vesaext: FAIL\n  no Control Panel window after the menu")
        return 1
    wx, wy = win
    hide = vesa.byte(q, "cp_hide")
    row = sum(1 for r in range(dispcp.CP_IVID) if not (hide & (1 << r)))
    m.click(wx + 1 + dispcp.CP_IX + 30,
            wy + TITLE_H + 1 + dispcp.CP_I0Y + row * dispcp.CP_IROWH
            + dispcp.CP_IROWH // 2)
    os88qemu.pace(q, 2.0)
    if vesa.byte(q, "cp_sel") != dispcp.CP_IVID:
        print("vesaext: FAIL\n  the Display page did not open")
        return 1
    m.click(wx + 1 + dispcp.CP_RX + dispcp.CP_PGX + 1 * dispcp.CPV_MSTEP + 20,
            wy + TITLE_H + 1 + dispcp.CPV_MY + 6)
    os88qemu.acted(q, lambda: vesa.byte(q, "vid_ndisp") == 2, 30.0,
                   "vid_ndisp = 2")
    os88qemu.pace(q, 3.0)

    # --- 1. extended ---------------------------------------------------------
    dmode, nd = vesa.byte(q, "vid_dmode"), vesa.byte(q, "vid_ndisp")
    sz = ctx_sz()
    kind1 = q.read(S("vid_ctx") + sz + os88sym.equates()["VID_CTX_KIND"], 1)[0]
    vx1 = u16(q, "vid_ctx", sz + os88sym.equates()["VID_CTX_VX"])
    vy1 = u16(q, "vid_ctx", sz + os88sym.equates()["VID_CTX_VY"])
    vw = u16(q, "vid_w")
    if dmode != 1:
        fails.append("[vid_dmode] %d after the Right click: the click missed"
                     % dmode)
    if nd != 2:
        fails.append("[vid_ndisp] %d with Extend chosen: the arrangement the "
                     "page offered did not happen (D2, ext_extend_b)" % nd)
    if nd == 2:
        if kind1 != VID_HERC:
            fails.append("display 1 is kind %d, want the Hercules" % kind1)
        if (vx1, vy1) != (vesa.WANT_W, MBAR_H):
            fails.append("display 1 at (%d, %d), want (%d, %d) (39.19.3)"
                         % (vx1, vy1, vesa.WANT_W, MBAR_H))
        if vw != vesa.WANT_W + HERC_W:
            fails.append("[vid_w] %d, want the union %d" % (vw,
                                                            vesa.WANT_W + HERC_W))
        if vesa.byte(q, "vid_kind") != VID_VESA or \
                vesa.byte(q, "vid_planes") not in (8, 16):
            # vid_planes is the display drawn LAST; the panel is on display 0
            fails.append("the primary is not the packed display any more "
                         "(vid_kind %d)" % vesa.byte(q, "vid_kind"))

    # --- 2. the hand-over at the seam --------------------------------------
    legs = []
    if nd == 2:
        walk(q, *AWAY)
        os88qemu.pace(q, 1.0)
        w, h, pix, ref = patch(q)
        if out_png:
            shot.png(out_png, w, h, pix)
        if not walk(q, *PARK):
            fails.append("the arrow never reached %r" % (PARK,))
        os88qemu.pace(q, 1.0)
        _, _, pixa, on = patch(q)
        if out_png:
            shot.png(out_png.replace(".png", "-park.png"), w, h, pixa)
        if vesa.byte(q, "cur_disp") != 0:
            fails.append("parked at %r the arrow is on display %d"
                         % (PARK, vesa.byte(q, "cur_disp")))
        if on == ref:
            fails.append("no arrow on the packed glass at %r: the driver's "
                         "VX_CURPUT drew nothing there" % (PARK,))
        walk(q, *ACROSS)
        os88qemu.pace(q, 1.0)
        _, _, pixb, off = patch(q)
        if out_png:
            shot.png(out_png.replace(".png", "-across.png"), w, h, pixb)
        if vesa.byte(q, "cur_disp") != 1:
            fails.append("walked to %r the arrow is on display %d, want 1"
                         % (ACROSS, vesa.byte(q, "cur_disp")))
        bad = sum(1 for a, b in zip(off, ref) if a != b)
        legs.append(bad)
        if bad:
            fails.append("%d px of the packed glass beside the seam differ "
                         "from the arrow-free reference once the arrow crossed:"
                         " the driver's get put its cell back in the wrong "
                         "place (120.12.3)" % bad)
        walk(q, *PARK)
        os88qemu.pace(q, 1.0)
        _, _, pixc, back = patch(q)
        if vesa.byte(q, "cur_disp") != 0:
            fails.append("walked back the arrow is on display %d, want 0"
                         % vesa.byte(q, "cur_disp"))
        bad2 = sum(1 for a, b in zip(back, on) if a != b)
        legs.append(bad2)
        if bad2:
            fails.append("the arrow back on the packed display is %d px from "
                         "the picture it was before it crossed" % bad2)
    if fails:
        print("vesaext: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("vesaext: ok - Extend onto the Hercules at (%d, %d), union %d; the "
          "arrow crossed with %d px left behind and came back with %d px "
          "changed" % (vx1, vy1, vw, legs[0], legs[1]))
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        vesa.kill_stale()
    sys.exit(rc)
