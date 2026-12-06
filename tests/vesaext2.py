#!/usr/bin/env python3
"""VESA as the OTHER display of a Hercules primary (SPEC.md 120.22).

    make vesatest && python3 tests/vesaext2.py [--png out.png]

Boots build/vesa.img on QEMU's standard VGA (tests/vesa.py's fixture: the
desktop at 1024x768x16), pokes the HERC bit into [vid_avail] as vesaext does
(QEMU has no Hercules: its ports and its B000 window go nowhere, and that is
said rather than hidden), extends Right through the real Display page, and
then makes the HERCULES the primary with the page's Set Primary - which is
the arrangement this row is about: display 0 the Hercules at the origin,
display 1 the VBE card's packed mode at (720, MBAR_H). What QEMU's glass
shows from then on is display 1 alone, so every pixel assertion is about the
packed display in its OWN coordinates:

  1. the arrangement - [vid_kind] the Hercules, [vid_ndisp] 2, display 1's
     record VID_VESA at (720, MBAR_H), [vid_w] 1744 (vid_disp_other's arm);
  2. the arrow on display 1 is drawn where its LOCAL position says: walked
     to a point 300 px into display 1, the glass differs from the arrow-free
     picture only inside the arrow's cell there (vx_curcell's origin);
  3. the seam both ways: onto the Hercules leaves the packed glass the
     arrow-free picture to the pixel, and back the same arrow;
  4. the Hercules' row table (live on this arrangement, under the mouse
     ISR's stack) is the same bytes after all that walking (120.22.4);
  4b. a pop-up for a window on display 1 (SPEC.md 12.4, qa-ext D1): drive
     A's window dragged onto display 1 and right-pressed on a row - the
     menu's rect is wholly on display 1, drawn on its glass, the fourth
     item's highlight drawn there (EXT_MENU's XOR), and after the release
     nothing differs outside the window; the window is then closed;
  5. Below: display 1 at (0, 348), and the arrow again in local coordinates;
  6. Set Primary on the Vesa row swaps the primary back (120.12's E2
     arrangement, the Hercules display 1 at (0, 768)), and Set Primary on
     the Hercules swaps it here again; then Single: one display, the
     Hercules.

Broken on purpose, it goes red: vx_curcell's origin subtraction taken out
(leg 2: the arrow drawn at the virtual x, cut at the card's right edge), and
vid_disp_other's VESA arm taken out (leg 1: display 1 is mode 12h's VGA),
menu_popup's EXT_MENU call taken out (leg 4b: the menu at (560,140)-
(719,253), the Hercules primary's right edge) and menu_item_xor's taken out
(leg 4b: 0 sampled pixels of the highlight on display 1).
QEMU by name on CLAUDE.md's closed list (VBE); nothing here is a time.
"""
import os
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

VID_VGA, VID_HERC = 0, 1
VID_A_HERC = 1 << VID_HERC
HERC_W, HERC_H = 720, 348
CELL = 16                       # the arrow's cell (CUR_GW x CUR_GH)


class Row(object):
    def __init__(self, q):
        self.q = q
        self.S = os88sym.linear
        self.eq = os88sym.equates()
        self.fails = []

    def b(self, name, off=0):
        return vesa.byte(self.q, name, off)

    def w(self, name, off=0):
        return vesa.word(self.q, name, off)

    def rec(self, field, disp=1):
        """display `disp`'s vid_ctx field (KIND a byte, VX/VY words)"""
        off = disp * self.eq["VID_CTX_SZ"] + self.eq["VID_CTX_" + field]
        if field == "KIND":
            return self.b("vid_ctx", off)
        return self.w("vid_ctx", off)

    def to(self, x, y):
        os88qemu.mouse_to(self.q, self.S, self.q.hmp, x, y)

    def click(self, x, y):
        os88qemu.mouse_click(self.q, self.S, self.q.hmp, x, y)

    def glass(self, tag):
        w, h, pix = vesa.screendump(self.q, os.path.join(ROOT, "build",
                                                         "vesaext2"))
        if PNG:
            shot.png(PNG.replace(".png", "-%s.png" % tag), w, h, pix)
        return w, h, pix

    def settle(self, secs=1.0):
        os88qemu.pace(self.q, secs)

    def rowtab(self):
        n = self.eq.get("VID_ROWTAB", 348) * 2
        return bytes(self.q.read(self.S("vid_rowtab"), n))

    # --- the Control Panel, on whichever display it is -----------------------
    def panel(self):
        win = dispcp._cp_win(self.q, self.S)
        if win is None:
            raise RuntimeError("no Control Panel window")
        return win

    def open_display_page(self):
        import cpface
        cpface.compact(self.q, self.S)
        self.to(12, 8)                          # the System menu, pressed,
        os88qemu.mouse_button(self.q, self.S, self.q.hmp, 1)
        self.settle(0.5)                        # ...dragged to its second
        self.to(12, MBAR_H + 1 + MENU_ITEM_H + 8)   # item, Control Panel,
        self.settle(0.3)
        os88qemu.mouse_button(self.q, self.S, self.q.hmp, 0)   # released
        os88qemu.acted(self.q, lambda: dispcp._cp_win(self.q, self.S)
                       is not None, 20.0, "the Control Panel")
        wx, wy = self.panel()
        hide = self.b("cp_hide")
        row = sum(1 for r in range(dispcp.CP_IVID) if not (hide & (1 << r)))
        self.click(wx + 1 + dispcp.CP_IX + 30,
                   wy + TITLE_H + 1 + dispcp.CP_I0Y + row * dispcp.CP_IROWH
                   + dispcp.CP_IROWH // 2)
        os88qemu.acted(self.q, lambda: self.b("cp_sel") == dispcp.CP_IVID,
                       20.0, "the Display page")
        return self.b("cp_sel") == dispcp.CP_IVID

    def arrange(self, which):
        """0 Single, 1 Right, 2 Below - the page's desktop-mode row"""
        wx, wy = self.panel()
        self.click(wx + 1 + dispcp.CP_RX + dispcp.CP_PGX
                   + which * dispcp.CPV_MSTEP + 20,
                   wy + TITLE_H + 1 + dispcp.CPV_MY + 6)
        want = 1 if which else 0
        os88qemu.acted(self.q, lambda: self.b("vid_dmode") == want and
                       (which == 0 or self.b("vid_dlay") == which - 1),
                       30.0, "arrangement %d" % which)
        self.settle(1.5)

    def set_primary(self, kind):
        wx, wy = self.panel()
        slot = dispcp.adapter_row(self.b("vid_avail"), kind)
        self.click(wx + 1 + dispcp.CP_RX + dispcp.CP_PGX + 6,
                   wy + TITLE_H + 1 + dispcp.CPV_R0Y + slot * dispcp._rowh()
                   + 6)
        os88qemu.acted(self.q, lambda: self.b("cp_vsel") == kind, 20.0,
                       "adapter row %d selected" % slot)
        wx, wy = self.panel()
        self.click(wx + 1 + dispcp.CP_RX + dispcp.CPV_BTNX + 40,
                   wy + TITLE_H + 1 + dispcp.CPV_BTNY + 9)
        os88qemu.acted(self.q, lambda: self.b("vid_kind") == kind, 30.0,
                       "the primary to become kind %d" % kind)
        self.settle(2.0)

    # --- the arrow on the packed display -------------------------------------
    def arrow_local(self, vx, vy, lx, ly, ref, tag):
        """Walk to virtual (vx, vy), which is local (lx, ly) on display 1,
        and require the packed glass to differ from `ref` only inside the
        arrow's cell there. Answers the glass."""
        self.to(vx, vy)
        self.settle(0.8)
        if self.b("cur_disp") != 1:
            self.fails.append("%s: at (%d, %d) the arrow is on display %d, "
                              "want 1" % (tag, vx, vy, self.b("cur_disp")))
        w, h, pix = self.glass(tag)
        box = diff_box(ref, (w, h, pix))
        if box is None:
            self.fails.append("%s: no arrow anywhere on the packed glass at "
                              "local (%d, %d)" % (tag, lx, ly))
        else:
            x0, y0, x1, y1, n = box
            if x0 < lx - CELL or x1 > lx + CELL or y0 < ly - CELL or \
                    y1 > ly + CELL:
                self.fails.append(
                    "%s: the arrow's pixels span (%d,%d)-(%d,%d), %d px, on "
                    "the packed glass - want them within its cell at local "
                    "(%d, %d): the driver drew it at the VIRTUAL position "
                    "(vx_curcell's origin, 120.22.3)"
                    % (tag, x0, y0, x1, y1, n, lx, ly))
        return w, h, pix

    def off_display1(self, vx, vy, ref, tag):
        """Walk onto the Hercules and require the packed glass to be `ref`
        again to the pixel (the driver's VX_CURGET put its cell back)."""
        self.to(vx, vy)
        self.settle(0.8)
        if self.b("cur_disp") != 0:
            self.fails.append("%s: at (%d, %d) the arrow is on display %d, "
                              "want 0" % (tag, vx, vy, self.b("cur_disp")))
        g = self.glass(tag)
        box = diff_box(ref, g)
        if box is not None:
            self.fails.append("%s: %d px of the packed glass differ from the "
                              "arrow-free picture after the arrow left it, at "
                              "(%d,%d)-(%d,%d)" % ((tag, box[4]) + box[:4]))


def diff_box(a, b):
    """(x0, y0, x1, y1, count) of the pixels that differ, or None"""
    (wa, ha, pa), (wb, hb, pb) = a, b
    if (wa, ha) != (wb, hb):
        return (0, 0, wb - 1, hb - 1, wb * hb)
    x0 = y0 = 1 << 30
    x1 = y1 = -1
    n = 0
    for y in range(ha):
        for x in range(wa):
            if vesa.px(pa, wa, x, y) != vesa.px(pb, wb, x, y):
                n += 1
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    return None if n == 0 else (x0, y0, x1, y1, n)


PNG = None


def local_box(rect, vx, vy):
    """a VIRTUAL inclusive rect as display 1's local one"""
    x0, y0, x1, y1 = rect
    return x0 - vx, y0 - vy, x1 - vx, y1 - vy


def changed_in(a, b, rect, step=2):
    """how many sampled pixels of `rect` (inclusive, local) differ a -> b"""
    (w, h, pa), (_, _, pb) = a, b
    n = 0
    for yy in range(max(0, rect[1]), min(h, rect[3] + 1)):
        for xx in range(max(0, rect[0]), min(w, rect[2] + 1), step):
            if vesa.px(pa, w, xx, yy) != vesa.px(pb, w, xx, yy):
                n += 1
    return n


def inside(box, rect, slack=0):
    """diff_box `box` (x0, y0, x1, y1, n) wholly inside `rect` (inclusive)"""
    return (box[0] >= rect[0] - slack and box[1] >= rect[1] - slack and
            box[2] <= rect[2] + slack and box[3] <= rect[3] + slack)


def popup_leg(r):
    """SPEC.md 12.4 (qa-ext D1): a Disk window dragged onto display 1 (the
    packed one), right-pressed on a row - the context menu must open on
    display 1 under the pointer, wholly; its item highlight must be drawn
    there; and the release must leave display 1 as it was outside the
    window. Before EXT_MENU the menu went to the PRIMARY's right edge (the
    clamp read [vid_pw]/[vid_ph] in virtual coordinates) and the highlight
    was drawn through display 0's geometry."""
    q, S = r.q, r.S
    vx1, vy1 = r.rec("VX"), r.rec("VY")
    before = set(dispcp.win_list(q, S, check=False))
    ordinal = dispcp.drive_ordinal(q, S, "A")
    if ordinal is None:
        r.fails.append("pop-up: drive A has no desktop cell")
        return
    x, y = dispcp.drive_xy(q, S, ordinal)
    os88qemu.mouse_dblclick(q, S, q.hmp, x, y)
    os88qemu.acted(q, lambda: set(dispcp.win_list(q, S, check=False))
                   - before, 20.0, "drive A's window")
    new = sorted(set(dispcp.win_list(q, S, check=False)) - before)
    if not new:
        r.fails.append("pop-up: double-clicking drive A opened no window")
        return
    slot = new[-1]
    wx, wy, ww, wh = dispcp.win_rect(q, S, slot)
    r.settle(1.0)
    # the title bar, dragged to 200 px into display 1 (again if a fast
    # packet left it short of the seam: QEMU's mouse is relative)
    tx, ty = vx1 + 200, vy1 + 60
    for _ in range(3):
        wx, wy, ww, wh = dispcp.win_rect(q, S, slot)
        if wx >= vx1:
            break
        r.to(wx + 40, wy + 6)
        os88qemu.mouse_button(q, S, q.hmp, 1)
        os88qemu.mouse_to(q, S, q.hmp, tx + 40, ty + 6, btn=1)
        r.settle(0.5)
        os88qemu.mouse_button(q, S, q.hmp, 0)
        os88qemu.acted(q, lambda: dispcp.win_rect(q, S, slot)[0] >= vx1,
                       10.0, "the window on display 1")
        r.settle(2.0)
    wx, wy, ww, wh = dispcp.win_rect(q, S, slot)
    if wx < vx1:
        r.fails.append("pop-up: the window did not land on display 1 "
                       "(x %d)" % wx)
        r.click(wx + 10, wy + TITLE_H // 2)
        r.settle(1.5)
        return
    px, py = wx + 70, wy + 60                 # a row of the listing
    r.to(px, py)
    r.settle(1.0)
    ref = r.glass("popup-ref")
    os88qemu.mouse_button(q, S, q.hmp, 2)     # right, HELD
    os88qemu.acted(q, lambda: r.b("menu_dropd") == 1, 10.0, "the pop-up")
    r.settle(1.0)
    m = tuple(r.w(n) for n in ("menu_x1", "menu_y1", "menu_x2", "menu_y2"))
    cw, ch = r.rec("CW"), r.rec("CH")
    ok = (m[0] >= vx1 and m[2] < vx1 + cw and m[1] >= vy1 and
          m[3] < vy1 + ch)
    if not ok:
        r.fails.append("pop-up: the menu rect (%d,%d)-(%d,%d) is not wholly "
                       "on display 1 at (%d,%d) %dx%d - anchored at (%d, %d) "
                       "on display 1 it opened %s (SPEC.md 12.4)"
                       % (m + (vx1, vy1, cw, ch, px, py,
                               "on the PRIMARY" if m[2] < vx1
                               else "elsewhere")))
    held = r.glass("popup-held")
    lm = local_box(m, vx1, vy1)
    n_menu = changed_in(ref, held, lm)
    if ok and n_menu < 200:
        r.fails.append("pop-up: only %d sampled pixels inside the menu's "
                       "local rect %r changed on display 1: the menu was not "
                       "drawn there" % (n_menu, lm))
    # an item highlighted: the fourth, through EXT_MENU's XOR
    item_y = m[1] + 1 + 3 * MENU_ITEM_H + MENU_ITEM_H // 2
    os88qemu.mouse_to(q, S, q.hmp, m[0] + 30, item_y, btn=2)
    r.settle(1.0)
    if r.w("menu_sel") != 3:
        r.fails.append("pop-up: [menu_sel] %d over the fourth item, want 3"
                       % r.w("menu_sel"))
    hl = r.glass("popup-hl")
    row = (lm[0] + 1, lm[1] + 1 + 3 * MENU_ITEM_H,
           lm[2] - 1, lm[1] + 4 * MENU_ITEM_H)
    n_in = changed_in(held, hl, row, step=4)
    hb = (row, n_in)
    if ok and n_in < 50:
        r.fails.append("pop-up: hovering the fourth item changed %d sampled "
                       "pixels of its row on display 1 (diff %r) - the "
                       "highlight was not drawn there (EXT_MENU's XOR)"
                       % (n_in, hb))
    # off the menu, then let go: nothing chosen, and the save-under back
    os88qemu.mouse_to(q, S, q.hmp, px - 40, py - 15, btn=2)
    os88qemu.mouse_button(q, S, q.hmp, 0)
    os88qemu.acted(q, lambda: r.b("menu_dropd") == 0, 10.0, "the pop-up gone")
    r.settle(1.5)
    after = r.glass("popup-after")
    lw = local_box((wx, wy, wx + ww + 1, wy + wh + 1), vx1, vy1)
    ab = diff_box(ref, after)
    if ab is not None and not inside(ab, lw, slack=CELL):
        r.fails.append("pop-up: after the release %d px of display 1 differ "
                       "OUTSIDE the window %r: %r" % (ab[4], lw, ab[:4]))
    if r.b("cur_disp") != 1:
        r.fails.append("pop-up: the arrow is on display %d after the "
                       "release, want 1" % r.b("cur_disp"))
    print("  pop-up: menu (%d,%d)-(%d,%d) on display 1 at (%d,%d); %d "
          "sampled px of it drawn, the highlight %d; after the release %s"
          % (m + (vx1, vy1, n_menu, n_in, "the same glass" if ab is None
                  else "%d px, all inside the window" % ab[4])))
    # the window CLOSED (its close box), so the legs below find the panel
    # as they always did
    r.click(wx + 10, wy + TITLE_H // 2)
    os88qemu.acted(q, lambda: slot not in dispcp.win_list(q, S, check=False),
                   10.0, "the Disk window closed")
    r.settle(1.5)

def main():
    global PNG
    if "--png" in sys.argv:
        PNG = sys.argv[sys.argv.index("--png") + 1]
    vesa.kill_stale()
    vesa.launch()
    q = heapmap.Qmp(vesa.SOCK)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)  # host: the socket appearing
    r = Row(q)
    S = r.S
    if not os88qemu.kernel_up(q, S, secs=120.0, what="the VESA desktop"):
        print("vesaext2: FAIL\n  the desktop never came up")
        return 1
    os88qemu.acted(q, lambda: r.b("vid_kind") == VID_VESA, 60.0,
                   "vid_kind = VID_VESA")
    if r.b("vid_kind") != VID_VESA:
        print("vesaext2: FAIL\n  the desktop did not come up on VID_VESA")
        return 1
    r.settle(3.0)
    avail = r.b("vid_avail")
    os88qemu.poke(q.hmp, S("vid_avail"), bytes([avail | VID_A_HERC]))

    # --- E2 first (Right), then the Hercules made primary: E3 ---------------
    if not r.open_display_page():
        print("vesaext2: FAIL\n  the Display page did not open")
        return 1
    r.arrange(1)
    if r.b("vid_ndisp") != 2:
        print("vesaext2: FAIL\n  Right did not extend the VESA primary "
              "([vid_ndisp] %d)" % r.b("vid_ndisp"))
        return 1
    r.set_primary(VID_HERC)

    # --- 1. the arrangement ---------------------------------------------------
    kind1, vx1, vy1 = r.rec("KIND"), r.rec("VX"), r.rec("VY")
    if r.b("vid_kind") != VID_HERC:
        r.fails.append("Set Primary on the Hercules row left [vid_kind] %d"
                       % r.b("vid_kind"))
    if r.b("vid_ndisp") != 2:
        r.fails.append("[vid_ndisp] %d on a Hercules primary with Extend "
                       "chosen" % r.b("vid_ndisp"))
    if kind1 != VID_VESA:
        r.fails.append("display 1 is kind %d, want VID_VESA (4): "
                       "vid_disp_other named %s for a Hercules primary with "
                       "VESA.DRV attached (120.22.1)"
                       % (kind1, "mode 12h's VGA" if kind1 == VID_VGA
                          else "another card"))
    if (vx1, vy1) != (HERC_W, MBAR_H):
        r.fails.append("display 1 at (%d, %d), want (%d, %d)"
                       % (vx1, vy1, HERC_W, MBAR_H))
    if r.w("vid_w") != HERC_W + vesa.WANT_W:
        r.fails.append("[vid_w] %d, want the union %d"
                       % (r.w("vid_w"), HERC_W + vesa.WANT_W))
    if r.fails:
        print("vesaext2: FAIL")
        for f in r.fails:
            print("  " + f)
        return 1

    # --- 2-4. the arrow, the seam, the row table -------------------------------
    rows0 = r.rowtab()
    r.to(500, 200)                              # the Hercules: no arrow on
    r.settle(1.0)                               # the packed glass at all
    ref = r.glass("ref")
    if (ref[0], ref[1]) != (vesa.WANT_W, vesa.WANT_H):
        r.fails.append("the glass is %dx%d, want display 1's %dx%d"
                       % (ref[0], ref[1], vesa.WANT_W, vesa.WANT_H))
    r.arrow_local(HERC_W + 300, MBAR_H + 300, 300, 300, ref, "mid")
    r.off_display1(700, MBAR_H + 300, ref, "leftseam")
    r.arrow_local(HERC_W + 6, MBAR_H + 300, 6, 300, ref, "atseam")
    r.off_display1(500, 200, ref, "back")
    r.arrow_local(HERC_W + 900, MBAR_H + 700, 900, 700, ref, "far")
    r.off_display1(10, 100, ref, "home")
    if r.rowtab() != rows0:
        diff = [i for i, (a, b) in enumerate(zip(rows0, r.rowtab()))
                if a != b]
        r.fails.append("the Hercules' row table changed under the arrow's "
                       "walk on display 1: %d bytes, the lowest at +%d "
                       "(120.22.4)" % (len(diff), diff[0] if diff else -1))

    # --- 4b. a pop-up for a window on display 1 opens ON display 1 -------------
    popup_leg(r)

    # --- 5. Below --------------------------------------------------------------
    r.arrange(2)
    if r.b("vid_ndisp") != 2 or r.rec("KIND") != VID_VESA or \
            (r.rec("VX"), r.rec("VY")) != (0, HERC_H):
        r.fails.append("Below: [vid_ndisp] %d, display 1 kind %d at (%d, %d), "
                       "want 2, VESA at (0, %d)"
                       % (r.b("vid_ndisp"), r.rec("KIND"), r.rec("VX"),
                          r.rec("VY"), HERC_H))
    else:
        r.to(300, 100)
        r.settle(1.0)
        refb = r.glass("below-ref")
        r.arrow_local(400, HERC_H + 400, 400, 400, refb, "below")
        r.off_display1(300, 100, refb, "below-back")

    # --- 6. the swap, and back, and Single ---------------------------------
    r.set_primary(VID_VESA)
    if r.b("vid_kind") != VID_VESA or r.b("vid_ndisp") != 2 or \
            r.rec("KIND") != VID_HERC:
        r.fails.append("Set Primary on the Vesa row: [vid_kind] %d, "
                       "[vid_ndisp] %d, display 1 kind %d - want the E2 "
                       "arrangement (VESA, 2, the Hercules)"
                       % (r.b("vid_kind"), r.b("vid_ndisp"), r.rec("KIND")))
    r.set_primary(VID_HERC)
    if r.b("vid_kind") != VID_HERC or r.rec("KIND") != VID_VESA:
        r.fails.append("Set Primary on the Hercules again: [vid_kind] %d, "
                       "display 1 kind %d" % (r.b("vid_kind"), r.rec("KIND")))
    r.arrange(0)
    if r.b("vid_ndisp") != 1 or r.b("vid_kind") != VID_HERC:
        r.fails.append("Single: [vid_ndisp] %d, [vid_kind] %d, want one "
                       "display, the Hercules"
                       % (r.b("vid_ndisp"), r.b("vid_kind")))

    if r.fails:
        print("vesaext2: FAIL")
        for f in r.fails:
            print("  " + f)
        return 1
    print("vesaext2: ok - a Hercules primary extended onto the packed "
          "display at (%d, %d), union %d; the arrow drawn in display 1's own "
          "coordinates at three places and two layouts, the seam crossed "
          "both ways with 0 px left behind, the row table untouched; the "
          "swap both ways and Single" % (vx1, vy1, HERC_W + vesa.WANT_W))
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        vesa.kill_stale()
    sys.exit(rc)
