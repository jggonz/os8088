#!/usr/bin/env python3
"""vesahiber - a hibernation taken on the VESA desktop resumes on it, and
one woken where the card will not take the mode comes up on the VGA
(SPEC.md 120.13; VIDEO-COMPLETE-PLAN S2, R4).

    make && python3 tests/vesahiber.py

Until SPEC.md 120.13 the System menu greyed the item as `Hibernate (VESA)`,
and the image it would have written could not come back: its pointer named
[vid_kind] = 4, and the resuming boot compares that head at P1 and P2 -
before vx_boot_x, when every VESA machine is still VID_VGA - so it was
refused as `Hibernation: other build` and deleted.

The fixture is tests/hdhiber.py's shape without the HMA: a FAT16 fixed disk
holding the kernel, HIBER.DRV, CTRL.DRV, VESA.DRV and the vesatest SYSTEM.CFG
(the driver's bit), booted from C: with empty floppies under QEMU's standard
VGA, whose VBE BIOS offers 1024x768x16.

  A. THE SAME CARD.
     0. premise: the desktop is VESA, 1024x768;
     1. Hibernate... is offered (menu_pick raises on a greyed item), Enter:
        text mode, both files on C:;
     2. power off, boot C: -> RESUMED: [hb_resumes] 1 and no refusal toast;
     3. ...on the VESA desktop: [vid_kind] 4, [vid_cw] 1024, vesa_row loaded
        and clean, and a 1024x768 screendump whose menu bar is painted.
  B. A CARD THAT WILL NOT TAKE THE MODE (hbm_vxchk's other arm). Before the
     hibernate the driver's own mode number (its attach table, VXS_MODE) is
     poked to 01FFh through QEMU's GDB stub - a number the card does not
     offer, so the wake's VX_SETMODE 4F02h fails exactly as it would on a
     machine without the card, while the live desktop (already in its mode)
     draws on. After the resume the desktop must be the VGA's:
     4. [hb_resumes] 1, [vid_kind] 0 at 640x480, VID_A_VESA out of
        [vid_avail], vesa_row released with DRVE_HW;
     5. a 640x480 screendump with the menu bar painted - never black.

RED, verified (tests/suite.py's row says how): with hbm_ptrfix_set's VESA
arm taken out, A2 fails - [hb_resumes] 0, `Hibernation: other build`; with
the wake's step 4v taken out, B4/B5 fail - [vid_kind] 4 and a dark screen.

WHY QEMU: docs/TESTING.md's closed list does not name VESA, but MartyPC and
the 86Box XTs have no VBE at all (SPEC.md 120.9), so a VESA row is QEMU's by
necessity. NEEDS QEMU 9 for tests/hmahiber.py's reason: the resume stub's
stack is in the text framebuffer (SPEC.md 87.5).
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import os88build   # noqa: E402
import os88qemu    # noqa: E402
import os88sym     # noqa: E402
import hmadosret   # noqa: E402
import hmahiber    # noqa: E402
import vidxms      # noqa: E402
import xmcheck     # noqa: E402

S = os88sym.linear
EQ = os88sym.equates(())
NEED = ("kernel.sys", "mbr.bin", "boothd.bin", "hiber.drv", "ctrl.drv",
        "vesa.drv", "vxcfg/system.cfg")
BOTH = {"HIBERNAT.PTR", "HIBERNAT.IMG"}
VID_VESA = 4
DRVE_HW = 5


def u16(b, i=0):
    return b[i] | b[i + 1] << 8


# kern_mega's own artefacts where it has them (tests/vesados.py's arm, fix-mega
# F4): its kernel, boot sector, on-demand modules, the driver's PKG_MEGA build
# and the DOS package with kern_dos's mega trip - build/megak/ beside build/
MEGA_OWN = ("kernel.sys", "boothd.bin", "hiber.drv", "ctrl.drv", "vesa.drv",
            "kdos/DOS.O88")


def bpath(n):
    if os88qemu.MEGA and n in MEGA_OWN:
        return os.path.join(os88build.mega_build(), "megak", n)
    return os88build.at(os.path.join("build", n))


def hd_image(tmp, extra=()):
    hd = os.path.join(tmp, "hd.img")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", hd, "--hdd",
                    "--mbr", bpath("mbr.bin"), "--boot", bpath("boothd.bin"),
                    "--kernel", bpath("kernel.sys")]
                   + [bpath(n) for n in NEED[3:]] + list(extra),
                   check=True, capture_output=True)
    return hd


def boot(tmp, hd, gdb=None):
    """C: booted with empty floppies (hdhiber's shape) on QEMU's standard
    VGA - vidxms.Q's default - so the VBE BIOS is there to be found"""
    blank = [os.path.join(tmp, "blank%d.img" % i) for i in (0, 1)]
    for b in blank:
        with open(b, "wb") as f:
            f.write(bytes(1474560))
    extra = ["-drive", "file=%s,format=raw,if=ide,index=0,media=disk" % hd]
    if gdb:
        extra += ["-gdb", "tcp:127.0.0.1:%d" % gdb]
    q = vidxms.Q(tmp, blank[0], blank[1], 16, extra)
    xmcheck.wait_desktop(q.sock, "vesahiber")
    return q


def row(q):
    r = S("vesa_row")
    return {"seg": u16(q.read(r + EQ["DRVR_SEG"], 2)),
            "err": q.read(r + EQ["DRVR_ERR"], 1)[0]}


def glass(q, path):
    """(width, height, fraction of the menu bar's band that is white)"""
    from PIL import Image
    xmcheck.qmp(q.sock, "screendump %s" % path)
    if not hmahiber.host_wait(lambda: os.path.exists(path)
                              and os.path.getsize(path) > 0):
        return 0, 0, 0.0
    im = Image.open(path).convert("RGB")
    w, h = im.size
    px = im.load()
    band = [px[x, y] for y in range(3, 14) for x in range(0, w, 2)]
    white = sum(1 for p in band if min(p) > 200)
    return w, h, white / float(len(band))


def hibernate(q, hd, want, label):
    ui = hmadosret.qui(q)
    try:
        ui.menu_pick("Apple", "Hibernate...")
        ui.wait_window("Hibernate")
    except Exception as e:                          # noqa: BLE001
        want(False, "%s1. Hibernate... offered on the VESA desktop: %s"
             % (label, e))
        return False
    os88qemu.ui_done(q, S, cap=1.0)
    xmcheck.qmp(q.sock, "sendkey ret")
    text = os88qemu.acted(q, lambda: q.read(0x449, 1)[0] in (3, 7),
                          secs=120, what="the hibernated sentence")
    ok = text and hmahiber.host_wait(lambda: BOTH <= hmahiber.on_c(hd))
    want(ok, "%s1. Hibernate... offered and taken: text mode, both files on "
         "C:" % label)
    return ok


def resumed(q, want, label):
    ok = os88qemu.acted(q, lambda: u16(q.read(S("hb_resumes"), 2)) == 1,
                        secs=120, what="[hb_resumes] to reach 1")
    if ok:
        os88qemu.ui_done(q, S, cap=2.0)
    toast = hmadosret.qui(q).toast()[0]
    want(ok and "Hibernation" not in toast,
         "%s2. C: booted and RESUMED: [hb_resumes] %d, toast %r"
         % (label, u16(q.read(S("hb_resumes"), 2)), toast))
    return ok


def vxs_addr(q):
    """The linear address of the driver's attach table's VXS_MODE: the
    VXS_* record (vxabi.inc) for the running mode - bpp 16, 1024 x 768,
    0117h - found by its bytes in the image, exactly once"""
    seg = row(q)["seg"]
    img = q.read(seg << 4, 0x4000)
    pat = bytes([0x00, 0x04, 0x00, 0x03, 0x17, 0x01])   # X, Y, MODE
    hits = [i for i in range(len(img) - len(pat))
            if img[i:i + len(pat)] == pat and img[i - 2] == 16]
    if len(hits) != 1:
        raise SystemExit("vesahiber: the driver's VXS_* record for "
                         "1024x768x16 / 0117h is not in its image exactly "
                         "once (%d) - the row's poke has nothing to aim at"
                         % len(hits))
    return (seg << 4) + hits[0] + 4         # VXS_MODE = VXS_X + 4


def main():
    os.chdir(ROOT)
    for n in NEED:
        if not os.path.exists(bpath(n)):
            sys.exit("vesahiber: no %s - run `make` and `make vesatest`"
                     % bpath(n))
    if not os88build.qemu9():
        sys.exit("vesahiber: needs QEMU 9 (tools/setup-qemu9.sh): QEMU 8 "
                 "aborts in the resume stub (SPEC.md 87.5)")
    fails = []

    def want(cond, what):
        print("   %s  %s" % ("ok  " if cond else "FAIL", what), flush=True)
        if not cond:
            fails.append(what)

    def premise(q):
        ok = os88qemu.acted(q, lambda: q.read(S("vid_kind"), 1)[0]
                            == VID_VESA, secs=60, what="the VESA desktop")
        os88qemu.ui_done(q, S, cap=1.0)
        if not ok or u16(q.read(S("vid_cw"), 2)) != 1024:
            sys.exit("vesahiber: the desktop is not VESA 1024x768 on the "
                     "first boot ([vid_kind] %d) - the row's premise (0)"
                     % q.read(S("vid_kind"), 1)[0])

    # --- A. the same card ---------------------------------------------------
    print("A: hibernate on the 1024x768x16 desktop, resume on the same card")
    with tempfile.TemporaryDirectory(dir=os88build.at("build")) as tmp:
        hd = hd_image(tmp)
        q = boot(tmp, hd)
        premise(q)
        print("   ok    0. the VESA desktop, 1024x768")
        took = hibernate(q, hd, want, "A")
        q.close()                               # the power-off
        if took:
            q = boot(tmp, hd)
            if resumed(q, want, "A"):
                r = row(q)
                kind = q.read(S("vid_kind"), 1)[0]
                cw = u16(q.read(S("vid_cw"), 2))
                want(kind == VID_VESA and cw == 1024 and r["seg"]
                     and r["err"] == 0,
                     "A3. ...on the VESA desktop: [vid_kind] %d, [vid_cw] "
                     "%d, vesa_row %04X err %d" % (kind, cw, r["seg"],
                                                   r["err"]))
                w, h, white = glass(q, os.path.join(tmp, "a.ppm"))
                want((w, h) == (1024, 768) and white > 0.5,
                     "A3. ...and on the glass: %dx%d, menu bar %d%% white"
                     % (w, h, white * 100))
            q.close()

    # --- B. a card that will not take the mode ------------------------------
    print("B: the mode refused at the wake - the desktop leaves for the VGA")
    with tempfile.TemporaryDirectory(dir=os88build.at("build")) as tmp:
        hd = hd_image(tmp)
        port = hmadosret.free_port()
        q = boot(tmp, hd, gdb=port)
        premise(q)
        hmadosret.Gdb(port).write(vxs_addr(q), bytes([0xFF, 0x01]))
        os88qemu.ui_done(q, S, cap=1.0)
        took = hibernate(q, hd, want, "B")
        q.close()
        if took:
            q = boot(tmp, hd)
            if resumed(q, want, "B"):
                r = row(q)
                kind = q.read(S("vid_kind"), 1)[0]
                cw = u16(q.read(S("vid_cw"), 2))
                ch = u16(q.read(S("vid_ch"), 2))
                av = q.read(S("vid_avail"), 1)[0]
                want(kind == 0 and (cw, ch) == (640, 480)
                     and not av & (1 << VID_VESA)
                     and r["seg"] == 0 and r["err"] == DRVE_HW,
                     "B4. ...on the VGA: [vid_kind] %d at %dx%d, "
                     "[vid_avail] %02X, vesa_row %04X err %d"
                     % (kind, cw, ch, av, r["seg"], r["err"]))
                w, h, white = glass(q, os.path.join(tmp, "b.ppm"))
                want((w, h) == (640, 480) and white > 0.5,
                     "B5. ...and on the glass, not black: %dx%d, menu bar "
                     "%d%% white" % (w, h, white * 100))
            q.close()

    if fails:
        sys.exit("vesahiber: %d failed" % len(fails))
    print("vesahiber: ok")


if __name__ == "__main__":
    main()
