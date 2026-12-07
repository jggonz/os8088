#!/usr/bin/env python3
"""megaext - the extended desktop on a VESA primary, on kern_mega (SPEC.md
120.12, 120.22, 39.19; the 86Box form of vesaext, which Bochs cannot host).

    python3 tests/megaext.py [--red noherc] [--keep] [--png-dir DIR]

vesaext (QEMU) POKES the Hercules into [vid_avail] because QEMU has none, and
mega-vesaext on Bochs cannot even reach the seam (no Hercules, so the arrow
stops at the primary's edge). 86Box has the card: this boots its 386DX-25
(vm/386-mega-cdrom, tests/megabank.py's machine) with an ISA CL-GD5428 (a
VBE 1.2 BIOS, banked, no LFB) as the PRIMARY and an actual Hercules as the
second card, the VESA gate disk (build/vesa.img) rebuilt on mega.img with
os88qmpmega.mega_twin, and drives the real Control Panel:

  1. EXTEND   Display page, the Right arrangement: [vid_ndisp] 2, [vid_dmode]
              1, display 1 a Hercules at (primary width, MBAR_H), [vid_w] the
              union, the primary still VID_VESA;
  2. HAND-OVER the arrow parked on the packed glass beside the seam is the
              driver's (the Cirrus screenshot differs from the arrow-free
              reference there; [cur_disp] 0); walked across, [cur_disp] is 1
              and the packed glass is the reference again to the pixel;
              walked back, [cur_disp] is 0 and the arrow is the same picture;
  3. SWEEPS   sixty fast sweeps of the arrow across the seam both ways (the
              relative motion that races the hand-over), [cur_disp] 0 or 1 and
              the pointer where it should be at the end;
  4. FAULTS   `os88box.py faults` (the tree's patch prints every CPU exception
              and shutdown with its CS:IP, resolved against kernel.map) shows
              NOTHING NEW after the desktop was up: kern_mega's boot has two
              handled #GPs of its own (docs/86BOX.md), the baseline taken
              after the first paint, and a #GP, a triple fault or a reset
              from the seam would be a line more.

THE FAILING CASE (docs/WRITING-TESTS.md 1): `--red noherc` boots the same
machine WITHOUT the second card - the probe finds no Hercules, the page offers
no Right arrangement, [vid_ndisp] stays 1 and the row goes red at leg 1 (the
click that EXTENDS cannot happen on a machine with one display). The
source-level reds (ext_extend_b's refusal put back, vxp_curget re-deriving its
cell from cur_drawn) are vesaext's, on QEMU, where they were measured; this
row's job is the seam on the card that has the Hercules and the protected-mode
cursor driver kern_mega runs.

86Box is not cycle-accurate and nothing here is a time: the pointer is closed
loop off [mouse_x]/[mouse_y], and every wait is emulated milliseconds.
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ["OS88_MEGA"] = "1"
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)
import os88box          # noqa: E402
import os88qmpmega      # noqa: E402
import os88sym          # noqa: E402
import dispcp           # noqa: E402
from os88fixture import need  # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, TITLE_H, VID_VESA  # noqa: E402

VM = os.environ.get("OS88_EXT_VM", "386-mega-cdrom")
VID_HERC = os88sym.equates()["VID_HERC"]     # (the tree's own: no copy here)
HERC_W = 720
S = os88sym.linear


def fail(msg):
    print("megaext: FAIL: " + msg)
    sys.exit(1)


class Mem(object):
    """dispcp's `.read(addr, n)` over the box"""
    def __init__(self, bx):
        self.bx = bx

    def read(self, a, n):
        return self.bx.memr(a, n)


def by(bx, name, k=1, off=0):
    return int.from_bytes(bx.memr(S(name) + off, k), "little")


def click(bx, x, y):
    bx.to(x, y)
    bx.cmd("step 200")
    bx.click(1)
    bx.cmd("step 2500")


def faults_text(name, kmap):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        os88box.faults(name, mapfile=kmap)
    return buf.getvalue()


def patch(path, box):
    """The packed glass's patch beside the seam, as a tuple of pixels"""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    x0, y0, x1, y1 = box
    return im.size, tuple(im.getpixel((x, y)) for y in range(y0, y1)
                          for x in range(x0, x1))


def main():
    red = None
    keep = "--keep" in sys.argv
    png = None
    if "--red" in sys.argv:
        red = sys.argv[sys.argv.index("--red") + 1]
    if "--png-dir" in sys.argv:
        png = sys.argv[sys.argv.index("--png-dir") + 1]
        os.makedirs(png, exist_ok=True)
    need("build/vesa.img", "build/megaapps.img", "build/mega.img")
    kmap = os.path.join(ROOT, "build/megak/kernel.map")
    a = os88qmpmega.mega_twin(os.path.abspath("build/vesa.img"))
    sets = ["Video.gfxcard=cl_gd5428_isa"]
    if red != "noherc":
        sets.append("Video.gfxcard_2=hercules")
    name = "megaext-%d" % os.getpid()
    tmp = tempfile.mkdtemp(prefix="megaext-")
    bx = os88box.launch(VM, name=name, a=a, b="build/megaapps.img", sets=sets,
                        hold=True, fresh=True, turbo=True, kmap=kmap)
    fails = []
    try:
        # --- the desktop: kern_mega armed the driver (a selector in vx_ep+2)
        # and the first paint is done ------------------------------------
        t = 0
        while True:
            bx.cmd("step 5000")
            t += 5000
            tx = bx.screen_text() or ""
            if "F1" in tx and "Press" in tx:
                bx.tap("f1")
            # a second display card stops this BIOS once on its own prompts
            if 'Press "Enter" to continue' in tx or "ENTER Key to Confirm" in tx:
                bx.tap("return")
                bx.cmd("step 500")
            try:
                ep = bx.memr(bx.sym("vx_ep"), 4)
                if (ep[2] | ep[3] << 8) > 0x40 and t >= 60000 and \
                        by(bx, "vid_kind") == VID_VESA and \
                        by(bx, "spl_live") == 0:
                    break
            except Exception:       # noqa: BLE001 (not yet readable)
                pass
            if t > 240000:
                fail("no VESA desktop in 240 emulated s (screen: %r)"
                     % " ".join(tx.split())[:200])
        bx.cmd("step 20000")
        pw, ph = by(bx, "vid_w", 2), by(bx, "vid_h", 2)
        print("megaext: the VESA desktop is %dx%d (kind %d, planes %d)"
              % (pw, ph, by(bx, "vid_kind"), by(bx, "vid_planes")))
        base_faults = faults_text(name, kmap)
        print("megaext: faults before the seam: %d line(s) (kern_mega's own "
              "handled boot #GPs)" % len(base_faults.splitlines()))

        # --- 1. the Control Panel, Display page, Right -------------------
        bx.cmd("memw 0x%X 00" % S("mod_f_cpw"))      # the compact face
        bx.to(12, 8)
        bx.mouse(0, 0, 1)
        bx.cmd("step 300")
        bx.to(12, MBAR_H + 1 + MENU_ITEM_H + 8, buttons=1)
        bx.cmd("step 300")
        bx.mouse(0, 0, 0)
        bx.cmd("step 3000")
        m = Mem(bx)
        win = dispcp._cp_win(m, S)
        if win is None:
            fail("no Control Panel window after the menu")
        wx, wy = win
        hide = by(bx, "cp_hide")
        row = sum(1 for r in range(dispcp.CP_IVID) if not (hide & (1 << r)))
        click(bx, wx + 1 + dispcp.CP_IX + 30,
              wy + TITLE_H + 1 + dispcp.CP_I0Y + row * dispcp.CP_IROWH + 7)
        if by(bx, "cp_sel") != dispcp.CP_IVID:
            fail("the Display page did not open (cp_sel %d)" % by(bx, "cp_sel"))
        click(bx, wx + 1 + dispcp.CP_RX + dispcp.CP_PGX + 1 * dispcp.CPV_MSTEP + 20,
              wy + TITLE_H + 1 + dispcp.CPV_MY + 6)
        bx.cmd("step 6000")
        sz = os88sym.equates()["VID_CTX_SZ"]
        eq = os88sym.equates()
        nd, dmode = by(bx, "vid_ndisp"), by(bx, "vid_dmode")
        kind1 = by(bx, "vid_ctx", 1, sz + eq["VID_CTX_KIND"])
        vx1 = by(bx, "vid_ctx", 2, sz + eq["VID_CTX_VX"])
        vy1 = by(bx, "vid_ctx", 2, sz + eq["VID_CTX_VY"])
        vw = by(bx, "vid_w", 2)
        print("megaext: ndisp %d dmode %d display 1 kind %d at (%d, %d), "
              "vid_w %d" % (nd, dmode, kind1, vx1, vy1, vw))
        if nd != 2:
            fails.append("[vid_ndisp] %d after the Right click, want 2: the "
                         "extended desktop did not happen (dmode %d)"
                         % (nd, dmode))
        else:
            if dmode != 1:
                fails.append("[vid_dmode] %d, want 1 (Right)" % dmode)
            if kind1 != VID_HERC:
                fails.append("display 1 is kind %d, want the Hercules" % kind1)
            if (vx1, vy1) != (pw, MBAR_H):
                fails.append("display 1 at (%d, %d), want (%d, %d)"
                             % (vx1, vy1, pw, MBAR_H))
            if vw != pw + HERC_W:
                fails.append("[vid_w] %d, want the union %d" % (vw, pw + HERC_W))
            if by(bx, "vid_kind") != VID_VESA:
                fails.append("the primary is kind %d, not the packed display"
                             % by(bx, "vid_kind"))
        if fails:
            raise SystemExit(0)

        # --- 2. the hand-over at the seam --------------------------------
        box = (pw - 40, 280, pw, 320)
        park = (pw - 8, 296)
        away = (700, 560)
        bx.to(*away)
        bx.cmd("step 1500")
        ref_p = os.path.join(tmp, "ref.png")
        bx.shot(ref_p)
        size, ref = patch(ref_p, box)
        if size[0] != pw:
            fails.append("the display-0 screenshot is %d wide, [vid_w]'s "
                         "primary is %d" % (size[0], pw))
        bx.to(*park)
        bx.cmd("step 1500")
        on_p = os.path.join(tmp, "park.png")
        bx.shot(on_p)
        _, on = patch(on_p, box)
        if by(bx, "cur_disp") != 0:
            fails.append("parked at %r the arrow is on display %d"
                         % (park, by(bx, "cur_disp")))
        if on == ref:
            fails.append("no arrow on the packed glass at %r: the driver's "
                         "cursor was not drawn there" % (park,))
        bx.to(pw + 80, 296)
        bx.cmd("step 1500")
        x_p = os.path.join(tmp, "across.png")
        bx.shot(x_p)
        _, across = patch(x_p, box)
        if by(bx, "cur_disp") != 1:
            fails.append("at (%d, 296) the arrow is on display %d, want 1"
                         % (pw + 80, by(bx, "cur_disp")))
        if across != ref:
            fails.append("the packed glass differs from the arrow-free "
                         "reference in %d pixels after the arrow crossed to "
                         "the Hercules: the driver's cell was not put back"
                         % sum(1 for p, q in zip(across, ref) if p != q))
        bx.to(*park)
        bx.cmd("step 1500")
        b_p = os.path.join(tmp, "back.png")
        bx.shot(b_p)
        _, back = patch(b_p, box)
        if by(bx, "cur_disp") != 0:
            fails.append("walked back to %r the arrow is on display %d"
                         % (park, by(bx, "cur_disp")))
        if back != on:
            fails.append("the arrow walked back is not the picture it was "
                         "(%d pixels differ)"
                         % sum(1 for p, q in zip(back, on) if p != q))
        if png:
            for n in ("ref", "park", "across", "back"):
                shutil.copyfile(os.path.join(tmp, n + ".png"),
                                os.path.join(png, "megaext-%s.png" % n))

        # --- 3. the sweeps: relative motion, across the seam both ways ---
        bx.to(pw - 300, 300)
        for i in range(60):
            for dx in (100, 100, 100, 100, 100, -100, -100, -100, -100, -100):
                bx.mouse(dx, 0, 0)
                bx.cmd("step 6")
        bx.cmd("step 2000")
        px, py = bx.pointer()
        print("megaext: after 60 sweeps the pointer is at (%d, %d), "
              "cur_disp %d" % (px, py, by(bx, "cur_disp")))
        if not (0 <= px < pw + HERC_W) or by(bx, "cur_disp") != (1 if px >= pw else 0):
            fails.append("after the sweeps the pointer is at (%d, %d) on "
                         "display %d: the hand-over lost it"
                         % (px, py, by(bx, "cur_disp")))

        # --- 4. no fault the desktop did not already have ----------------
        now = faults_text(name, kmap)
        if now != base_faults:
            new = [ln for ln in now.splitlines()
                   if ln not in base_faults.splitlines()]
            fails.append("the seam raised CPU exceptions or a reset (86Box's "
                         "faults, resolved against kernel.map): %s"
                         % "; ".join(new[:4]))
    except SystemExit as e:
        if e.code not in (0, None):
            raise
    finally:
        try:
            bx.quit(remove=not keep)
        except Exception:           # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("megaext: FAIL")
        for f in fails:
            print("  " + f)
        return 1
    print("megaext: ok - the VESA primary extended onto a Hercules on kern_mega: "
          "the arrow handed over at the seam both ways, 60 sweeps, no new fault")
    return 0


if __name__ == "__main__":
    sys.exit(main())
