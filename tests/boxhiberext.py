#!/usr/bin/env python3
"""A hibernate RESUME brings DISPLAY 1 back, whatever its kind (SPEC.md
120.13, 120.22.5; qa-ext D2).

    python3 tests/boxhiberext.py [--keep DIR]

The wake (SPEC.md 87.6 step 4) re-enters the PRIMARY's mode with vid_setmode
and nothing else; until this row's fix step 4v (hbm_vxchk, HIBER.DRV) re-ran
EXTD.DRV's Extend arm only when display 1 was the PACKED display, so a
Hercules display 1 - or a mode-12h one beside a Hercules primary - came back
from a resume BLACK: the card the boot left in text mode, nothing re-programs
it, and the desktop the image carried had nowhere to be drawn. Only 86Box has
both halves of the question - a disk to hibernate to, and a SECOND card whose
glass it reads back (`screenshot1`) - so this is an 86Box row, by need
(CLAUDE.md's closed list does not apply: no other emulator has two cards).

86Box's 386DX-25 (vm/386-mega-cdrom) with an ISA CL-GD5428 (a VBE 1.2 BIOS)
and a Hercules as the second card, booted off a 10MB fixed disk built here
(os88disk --hdd, 306/4/17: the Tandon BIOS's type 1, MFM - the CMOS is the
profile's seed with that drive written into it, so no setup screen is
driven):

  A   E2 RIGHT: the VESA desktop extended Right onto the Hercules, a Disk
      window dragged onto the Hercules, both monitors shot; Hibernate...,
      a hard reset, the boot RESUMES ([hb_resumes] 1) - and both monitors
      must be the SAME pictures again (the menu bar's clock row excepted),
      the Hercules' not black;
  B   the MIRROR: Set Primary on the Hercules, VESA Display unticked, so
      display 1 is the VGA in mode 12h beside a Hercules primary; the same
      hibernate, reset and resume, the same two compares.

Broken on purpose, it goes red: hbm_vxchk's display-1 arm restricted to a
packed display 1 again (its `cmp byte [vid_ndisp], 1` arm made to skip to
`.one` unless the record says VID_VESA - the code before this row) fails A on
"the Hercules came back BLACK" and B on the VGA display 1's picture. Nothing
here is a time.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)
import dispcp           # noqa: E402
import os88box          # noqa: E402
import os88sym          # noqa: E402
from os88fixture import need  # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, TITLE_H  # noqa: E402

VM = "386-mega-cdrom"
NAME = "boxhiberext"
VID_HERC, VID_VESA = 1, 4
FILES = ("kernel.sys", "mbr.bin", "boothd.bin", "hiber.drv", "ctrl.drv",
         "vesa.drv", "extd.drv", "dock.drv", "desk.drv", "stikmenu.drv",
         "format.drv", "diskops.drv", "vxcfg/system.cfg", "kernel.map")
S = os88sym.linear
EQ = os88sym.equates()
FAILS = []


def bpath(n):
    return os.path.join(ROOT, "build", n)


def hd_image(tmp):
    hd = os.path.join(tmp, "hd.img")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", hd, "--hdd",
                    "--geometry", "306/4/17", "--mbr", bpath("mbr.bin"),
                    "--boot", bpath("boothd.bin"),
                    "--kernel", bpath("kernel.sys")]
                   + [bpath(n) for n in FILES[3:-1]],
                   check=True, capture_output=True)
    return hd


def cmos():
    """The profile's seed with drive 80h set: type 1 (306/4/17) in 12h's
    high nibble, the Tandon BIOS's MFM flag in 2Ah, and the AT checksum
    (the sum of 10h..2Dh, big-endian in 2Eh/2Fh) made good again"""
    seed = os.path.join(ROOT, "vm", VM, "nvr-seed")
    name = os.listdir(seed)[0]
    d = bytearray(open(os.path.join(seed, name), "rb").read())
    d[0x12] = 0x10
    d[0x2A] = 0x01
    s = sum(d[0x10:0x2E])
    d[0x2E], d[0x2F] = s >> 8, s & 0xFF
    return {name: bytes(d)}


class Box:
    def __init__(self, hd):
        self.b = os88box.launch(
            VM, name=NAME, c=hd, eject_a=True, temp=True,
            kmap=bpath("kernel.map"), nvr=cmos(),
            sets=("Video.gfxcard=cl_gd5428_isa", "Video.gfxcard_2=hercules"),
            cfgs=(("Hard disks", "hdd_01_ide_channel", "0:0"),
                  ("Hard disks", "hdd_01_parameters", "17, 4, 306, 0, ide"),
                  ("Hard disks", "hdd_01_speed", "ramdisk")),
            hold=True, fresh=True)

    def by(self, n, k=1, off=0):
        return int.from_bytes(self.b.memr(S(n) + off, k), "little")

    def step(self, ms):
        self.b.cmd("step %d" % ms)

    def text(self):
        try:
            return " ".join(bytes.fromhex(r).decode("cp437")
                            for r in self.b.cmd("text")["chars"])
        except BaseException:
            return ""

    def desktop(self, cond, what, limit=180):
        for _ in range(limit):
            self.step(1000)
            t = self.text()
            if "Press \"Enter\" to continue" in t or "ENTER Key to Confirm" in t:
                self.b.tap("return")
                self.step(500)
            try:
                if self.by("spl_live") == 0 and self.by("vid_w", 2) and cond():
                    self.step(12000)
                    return True
            except Exception:
                pass
        FAILS.append("%s never came up" % what)
        return False

    def click(self, x, y, n=1):
        self.b.to(x, y)
        self.b.click(n)
        self.step(2500)

    class _M:
        def __init__(self, box):
            self.box = box

        def read(self, a, n):
            return self.box.b.memr(a, n)

    def panel(self):
        return dispcp._cp_win(Box._M(self), S)

    def page(self, page):
        self.b.cmd("memw 0x%X 00" % S("mod_f_cpw"))     # the compact face
        if self.panel() is None:
            self.b.to(12, 8)
            self.b.mouse(0, 0, 1)
            self.step(300)
            self.b.to(12, MBAR_H + 1 + MENU_ITEM_H + 8, buttons=1)
            self.step(300)
            self.b.mouse(0, 0, 0)
            self.step(3000)
        wx, wy = self.panel()
        hide = self.by("cp_hide")
        row = sum(1 for r in range(page) if not (hide & (1 << r)))
        self.click(wx + 1 + dispcp.CP_IX + 30,
                   wy + TITLE_H + 1 + dispcp.CP_I0Y + row * dispcp.CP_IROWH + 7)
        return self.panel()

    def arrange(self, which):
        wx, wy = self.page(dispcp.CP_IVID)
        self.click(wx + 1 + dispcp.CP_RX + dispcp.CP_PGX
                   + which * dispcp.CPV_MSTEP + 20,
                   wy + TITLE_H + 1 + dispcp.CPV_MY + 6)
        self.step(4000)

    def set_primary(self, kind):
        wx, wy = self.page(dispcp.CP_IVID)
        if self.by("cp_vsel") != kind:      # a click on the SELECTED Vesa row
            slot = dispcp.adapter_row(self.by("vid_avail"), kind)  # CYCLES
            self.click(wx + 1 + dispcp.CP_RX + dispcp.CP_PGX + 6,  # (120.6)
                       wy + TITLE_H + 1 + dispcp.CPV_R0Y
                       + slot * dispcp._rowh() + 6)
        self.click(wx + 1 + dispcp.CP_RX + dispcp.CPV_BTNX + 40,
                   wy + TITLE_H + 1 + dispcp.CPV_BTNY + 9)
        self.step(6000)

    def untick_vesa(self):
        wx, wy = self.page(2)                       # the Drivers page
        cx, cy = wx + 1, wy + TITLE_H
        row = (S("vesa_row") - S("drv_tab")) // EQ["DRVR_SIZE"]

        class Mo:
            def click(mo, x, y, settle=None):
                self.click(x, y)
        if not 0 <= row - self.by("cp_dtop") < dispcp.CP_DVIS:
            dispcp.drv_show(Mo(), cx, cy, row)
        vis = row - self.by("cp_dtop")
        self.click(cx + dispcp.CP_RX + 8, dispcp.drv_row_y(cy, vis))
        self.step(4000)

    def close_panel(self):
        wx, wy = self.panel()
        self.click(wx + 12, wy + 8)
        self.step(3000)

    def disp1(self, field):
        k = 1 if field == "KIND" else 2
        return self.by("vid_ctx", k, EQ["VID_CTX_SZ"] + EQ["VID_CTX_" + field])

    def wins(self):
        return [(i,) + dispcp.win_rect(Box._M(self), S, i)
                for i in dispcp.win_list(Box._M(self), S, check=False)]

    def window_on_display1(self):
        """drive C:'s window, its title bar dragged 100 px into display 1"""
        o = dispcp.drive_ordinal(Box._M(self), S, "C")
        x, y = dispcp.drive_xy(Box._M(self), S, o)
        self.b.to(x, y)
        self.b.click(2)
        self.step(4000)
        if not self.wins():
            FAILS.append("drive C:'s window did not open")
            return
        i, wx, wy, ww, wh = self.wins()[-1]
        self.b.to(wx + 40, wy + 6)
        self.b.mouse(0, 0, 1)
        self.step(300)
        self.b.to(self.disp1("VX") + 140, self.disp1("VY") + 36,
                  buttons=1, tries=60)
        self.step(300)
        self.b.mouse(0, 0, 0)
        self.step(3000)

    def hibernate(self):
        """Apple menu > Hibernate..., Enter: the 'hibernated' text screen"""
        b = self.b
        b.to(12, 8)
        b.mouse(0, 0, 1)
        self.step(800)
        kb = EQ["KERNEL_SEG"] * 16
        n, ip, y1 = (self.by("menu_cnt", 2), self.by("menu_iptr", 2),
                     self.by("menu_y1", 2))
        idx = None
        for i in range(n):
            p = int.from_bytes(b.memr(kb + ip + 2 * i, 2), "little")
            if b"Hibernate" in b.memr(kb + p, 20).split(b"\0")[0]:
                idx = i
        if idx is None:
            FAILS.append("no Hibernate... item in the System menu")
            b.mouse(0, 0, 0)
            return False
        b.to(30, y1 + 1 + idx * MENU_ITEM_H + MENU_ITEM_H // 2, buttons=1)
        self.step(500)
        b.mouse(0, 0, 0)
        self.step(4000)
        b.tap("return")
        for _ in range(120):
            self.step(1000)
            if b.memr(0x449, 1)[0] in (3, 7):
                return True
        FAILS.append("the hibernate never reached its text screen")
        return False

    def shots(self, d, tag):
        self.step(1500)
        p0 = os.path.join(d, tag + "-cirrus.png")
        p1 = os.path.join(d, tag + "-herc.png")
        self.b.shot(p0)
        self.b.cmd("screenshot1 " + p1)
        return p0, p1


def compare(arm, before, after):
    from PIL import Image, ImageChops
    for which, (pa, pb) in enumerate(zip(before, after)):
        a = Image.open(pa).convert("L")
        c = Image.open(pb).convert("L")
        name = ("the Cirrus' monitor", "the Hercules' monitor")[which]
        if a.size != c.size:
            lit = c.size[0] * c.size[1] - c.histogram()[0]
            FAILS.append("%s: %s came back %dx%d with %d lit pixels - the "
                         "card's TEXT mode, was the %dx%d desktop: nothing "
                         "re-set it at the wake (hbm_vxchk, SPEC.md "
                         "120.22.5)" % (arm, name, c.size[0], c.size[1], lit,
                                        a.size[0], a.size[1]))
            continue
        total = a.size[0] * a.size[1]
        lit_a = total - a.histogram()[0]
        lit_c = total - c.histogram()[0]
        d = ImageChops.difference(a, c)
        # the clock: the menu bar's rows, on whichever monitor carries the
        # bar (the second's top rows are desktop the resume repaints alike)
        d.paste(0, (0, 0, d.size[0], MBAR_H))
        n = total - d.histogram()[0]
        print("  %s %s: %d lit before, %d after, %d differ"
              % (arm, name, lit_a, lit_c, n))
        if lit_a and not lit_c:
            FAILS.append("%s: %s came back BLACK (0 lit pixels, %d before the "
                         "hibernate): nothing re-set its card at the wake "
                         "(hbm_vxchk, SPEC.md 120.22.5)" % (arm, name, lit_a))
        elif n:
            FAILS.append("%s: %d pixels of %s differ after the resume, at %r"
                         % (arm, n, name, d.getbbox()))


def cycle(box, d, arm, want_resumes):
    box.b.to(300, 300)
    box.step(2000)
    before = box.shots(d, arm + "-before")
    k0 = (box.by("vid_kind"), box.by("vid_ndisp"), box.disp1("KIND"))
    if not box.hibernate():
        return
    box.b.cmd("reset hard")
    box.desktop(lambda: box.by("hb_resumes", 2) >= want_resumes,
                arm + ": the resumed desktop")
    box.b.to(300, 300)
    box.step(3000)
    k1 = (box.by("vid_kind"), box.by("vid_ndisp"), box.disp1("KIND"))
    print("  %s: [hb_resumes] %d, (kind, ndisp, display 1's kind) %r -> %r"
          % (arm, box.by("hb_resumes", 2), k0, k1))
    if box.by("hb_resumes", 2) != want_resumes or k1 != k0:
        FAILS.append("%s: the boot did not resume the image ([hb_resumes] %d, "
                     "state %r, was %r)" % (arm, box.by("hb_resumes", 2),
                                            k1, k0))
        return
    after = box.shots(d, arm + "-after")
    compare(arm, before, after)


def main():
    keep = None
    if "--keep" in sys.argv:
        keep = sys.argv[sys.argv.index("--keep") + 1]
        os.makedirs(keep, exist_ok=True)
    need(*["build/" + f for f in FILES])
    if not os.path.isfile(os88box.BIN):
        print("SKIP: no 86Box (python3 tools/os88box.py build)")
        return 0
    tmp = tempfile.mkdtemp(prefix="boxhiberext-")
    d = keep or tmp
    try:
        box = Box(hd_image(tmp))
        try:
            if not box.desktop(lambda: box.by("vid_kind") == VID_VESA,
                               "the VESA desktop off C:"):
                return 1
            # --- A: E2 Right, a window on the Hercules ----------------------
            box.arrange(1)
            if (box.by("vid_ndisp"), box.disp1("KIND")) != (2, VID_HERC):
                FAILS.append("A: Right did not extend onto the Hercules "
                             "(ndisp %d, display 1 kind %d)"
                             % (box.by("vid_ndisp"), box.disp1("KIND")))
                return 1
            box.close_panel()
            box.window_on_display1()
            cycle(box, d, "A", 1)
            # --- B: a Hercules primary with mode 12h as display 1 -------------
            box.set_primary(VID_HERC)
            box.untick_vesa()
            box.close_panel()
            if (box.by("vid_kind"), box.by("vid_ndisp"),
                    box.disp1("KIND")) != (VID_HERC, 2, 0):
                FAILS.append("B: want a Hercules primary with the VGA as "
                             "display 1, got kind %d ndisp %d display 1 %d"
                             % (box.by("vid_kind"), box.by("vid_ndisp"),
                                box.disp1("KIND")))
            else:
                cycle(box, d, "B", 2)
        finally:
            box.b.quit()
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
    if FAILS:
        print("boxhiberext: FAIL")
        for f in FAILS:
            print("  " + f)
        return 1
    print("boxhiberext: ok - both monitors came back from a resume, a "
          "Hercules display 1 beside a VESA primary and a mode-12h display 1 "
          "beside a Hercules primary")
    return 0


if __name__ == "__main__":
    sys.exit(main())
