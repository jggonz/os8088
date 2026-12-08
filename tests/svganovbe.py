#!/usr/bin/env python3
"""SVGA chips without a VBE BIOS (SPEC.md 120.28): live 86Box verification.

    python3 tests/svganovbe.py [--cards c1,c2,...] [--cp] [--leave] [--mega]
                               [--shots DIR]

Boots build/vesa.img (kern_big) or build/mega.img (kern_mega) on headless 86Box
across all 9 non-VBE / VBE<1.2 SVGA chip families (ISA, VLB, MCA forms) plus
negative controls (plain VGA, OTI-037C, GD5401), checks VESA.DRV's native
detection, mode list, desktop geometry, and multi-bank window dragging, and
optionally drives the Wide Control Panel Display page to switch resolutions
and color depths (8bpp / 15bpp / 16bpp).

--leave (SPEC.md 120.28.2, VX_LEAVE): on the two cards whose 16bpp mode the
driver arms by hand in the SC11487 DAC (oti077, wd90c31), the same Display
page takes the desktop to a 16bpp mode and then to the VGA adapter - a BIOS
mode 12h set through vid_setmode's .colorbios and vid_cga_equip's hook. The
VGA desktop must come up whole: 640x480, at most 16 colours on the glass
(mode 12h has no more) and a one-colour menu bar ground. RED, verified: with
vxp_leave's body a bare `ret` both cards fail on vx_dacon (the command the
driver last wrote stays C0h), and oti077's VGA frame is not a 16-colour
picture (193 colours: the planes read as HiColor pairs). 86Box's WD90C31
draws mode 12h whole either way, so there the byte is the proof.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)

import cpwide     # noqa: E402
import dispcp     # noqa: E402
import os88box    # noqa: E402
from os88geom import TITLE_H, VID_VESA, VID_VGA  # noqa: E402
from PIL import Image  # noqa: E402

ENV = dict(os.environ, MTOOLS_SKIP_CHECK="1")

# Card definitions:
#   key -> dict(vm, gfx, sets, chip, native, min_w, min_h, want_vga=False)
CARDS = {
    # 1. Tseng ET3000 / ET4000 / ET4000W32
    "et3000ax": dict(vm="386-mega-cdrom", gfx="et3000ax", sets=[],
                     chip=4, native=1, min_w=800, min_h=600),
    "et4000ax": dict(vm="386-mega-cdrom", gfx="et4000ax", sets=[],
                     chip=4, native=1, min_w=1024, min_h=768),
    "et4000w32i_vlb": dict(vm="486-vlb", gfx="et4000w32i_vlb", sets=[],
                           chip=4, native=1, min_w=1024, min_h=768),
    # 2. Paradise / WD90Cxx
    "pvga1a": dict(vm="386-mega-cdrom", gfx="pvga1a", sets=[],
                   chip=6, native=1, min_w=640, min_h=480),
    "wd90c11": dict(vm="486-vlb", gfx="wd90c11", sets=[],
                    chip=6, native=1, min_w=800, min_h=600),
    "wd90c30": dict(vm="386-mega-cdrom", gfx="wd90c30", sets=[],
                    chip=6, native=1, min_w=1024, min_h=768),
    "wd90c31": dict(vm="386-mega-cdrom", gfx="wd90c31", sets=[],
                    chip=6, native=1, min_w=1024, min_h=768),
    # 3. Oak OTI
    "oti067": dict(vm="386-mega-cdrom", gfx="oti067", sets=[],
                   chip=7, native=1, min_w=800, min_h=600),
    "oti077": dict(vm="386-mega-cdrom", gfx="oti077", sets=[],
                   chip=7, native=1, min_w=1024, min_h=768),
    "oti037c": dict(vm="386-mega-cdrom", gfx="oti037c", sets=[],
                    want_vga=True),
    # 4. Trident TVGA / TGUI
    "tvga8900b": dict(vm="486-vlb", gfx="tvga8900",
                      sets=["Trident TVGA 8900.bios=tvga8900b"],
                      chip=2, native=1, min_w=800, min_h=600),
    "tgui9440_vlb": dict(vm="486-vlb", gfx="tgui9440_vlb", sets=[],
                         chip=None, native=0, min_w=1024, min_h=768),
    # 5. ATI 18800 / 28800 / VGA Edge / Mach8 / Mach32
    "ati28800_5": dict(vm="386-mega-cdrom", gfx="ati28800_5", sets=[],
                       chip=8, native=1, min_w=640, min_h=480),
    "ati28800": dict(vm="386-mega-cdrom", gfx="ati28800_wonder1024d_xl_plus",
                     sets=[], chip=8, native=1, min_w=640, min_h=480),
    "mach8_isa": dict(vm="386-mega-cdrom", gfx="mach8_vga_isa", sets=[],
                      chip=8, native=1, min_w=800, min_h=600),
    "mach32_vlb": dict(vm="486-vlb", gfx="mach32_vlb", sets=[],
                       chip=8, native=1, min_w=1024, min_h=768),
    "mach32_mca": dict(vm="mca", gfx="mach32_mca", sets=[],
                       chip=8, native=1, min_w=1024, min_h=768),
    # 6. Video 7 / Headland HT2xx
    "v7_1024i": dict(vm="386-mega-cdrom", gfx="v7_vga_1024i", sets=[],
                     chip=9, native=1, min_w=640, min_h=480),
    "v7_vram2": dict(vm="386-mega-cdrom", gfx="v7_vram_2_ergo", sets=[],
                     chip=9, native=1, min_w=1024, min_h=768),
    "ht216_32": dict(vm="486-vlb", gfx="ht216_32", sets=[],
                     chip=9, native=1, min_w=1024, min_h=768),
    "radius_mc": dict(vm="mca", gfx="radius_mc", sets=[],
                      chip=9, native=1, min_w=1024, min_h=768),
    # 7. Cirrus GD54xx
    "gd5402": dict(vm="386-mega-cdrom", gfx="cl_gd5402_isa", sets=[],
                   chip=1, native=1, min_w=800, min_h=600),
    "ibm1mbsvga": dict(vm="mca", gfx="ibm1mbsvga", sets=[],
                       chip=None, native=0, min_w=1024, min_h=768),
    "gd5401": dict(vm="386-mega-cdrom", gfx="cl_gd5401_isa", sets=[],
                   want_vga=True),
    # 8. S3 86C911 - Vision968
    "s3_911": dict(vm="386-mega-cdrom", gfx="s3_86c911_isa", sets=[],
                   chip=3, native=1, min_w=800, min_h=600),
    "s3_924": dict(vm="386-mega-cdrom", gfx="s3_86c924_isa", sets=[],
                   chip=3, native=1, min_w=1024, min_h=768),
    "s3_v864_vlb": dict(vm="486-vlb", gfx="s3_vision864_vlb", sets=[],
                        chip=None, native=0, min_w=1024, min_h=768),
    # 9. Realtek RTG31xx
    "rtg3106": dict(vm="386-mega-cdrom", gfx="rtg3106", sets=[],
                    chip=10, native=1, min_w=1024, min_h=768),
    "rtg3105": dict(vm="386-mega-cdrom", gfx="rtg3105", sets=[],
                    chip=None, native=0, min_w=800, min_h=600),
    # Negative control: plain IBM VGA
    "vga": dict(vm="386-mega-cdrom", gfx="vga", sets=[], want_vga=True),
}


def vesa_syms(mega=False):
    with tempfile.TemporaryDirectory() as tmp:
        mp = os.path.join(tmp, "vesa.map")
        out = os.path.join(tmp, "vesa.bin")
        cmd = ["nasm", "-f", "bin", "-w+error",
               "--before", "[map all %s]" % mp,
               "-I", "drivers/", "-I", "apps/", "-I", "kernel/",
               "-o", out, "drivers/vesa/vesa.asm"]
        if mega:
            cmd[4:4] = ["-DPKG_MEGA"]
        subprocess.check_call(cmd, stdout=subprocess.DEVNULL)
        syms = {}
        for ln in open(mp):
            p = ln.split()
            if len(p) == 3 and re.fullmatch(r"[0-9A-Fa-f]+", p[0]):
                syms[p[2]] = int(p[0], 16)
        return syms


def read_driver_state(bx, vsyms, mega=False):
    vid_kind = bx.memr(bx.sym("vid_kind"), 1)[0]
    vid_avail = bx.memr(bx.sym("vid_avail"), 1)[0]
    vid_w = int.from_bytes(bx.memr(bx.sym("vid_w"), 2), "little")
    vid_h = int.from_bytes(bx.memr(bx.sym("vid_h"), 2), "little")
    ep = bx.memr(bx.sym("vx_ep"), 4)
    sel = ep[2] | (ep[3] << 8)
    st = dict(vid_kind=vid_kind, vid_avail=vid_avail, vid_w=vid_w, vid_h=vid_h,
              sel=sel)
    if sel > 0x40:
        base = bx.lin(sel + 8) if mega else (sel << 4)
        for k in ("vx_chip", "vx_sub", "vx_native", "vx_nmodes", "vx_depth",
                  "vx_dispi", "vx_wsh"):
            if k in vsyms:
                st[k] = bx.memr(base + vsyms[k], 1)[0]
        for k in ("vx_x", "vx_y", "vx_vmem", "vx_vver", "vx_chipname"):
            st[k] = int.from_bytes(bx.memr(base + vsyms[k], 2), "little")
        nm_off = st["vx_chipname"]
        if nm_off:
            raw = bx.memr(base + nm_off, 24)
            st["chip_str"] = raw.split(b"\x00", 1)[0].decode("ascii", "replace")
        else:
            st["chip_str"] = ""
    return st


def make_mega_vesa_img(tmp):
    """Copy build/mega.img and write SYSTEM.CFG with VESA bit (1<<9) set."""
    out = os.path.join(tmp, "mega-vesa.img")
    shutil.copyfile("build/mega.img", out)
    cfg = os.path.join(tmp, "SYSTEM.CFG")
    with open(cfg, "wb") as f:
        f.write(b"O88CFG\0\0" + (3).to_bytes(2, "little") + b"DW"
                + bytes([1, 2]) + (1 << 9).to_bytes(2, "little") + b"\0\0")
    subprocess.check_call(["mcopy", "-o", "-i", out, cfg, "::SYSTEM.CFG"],
                          env=ENV)
    return out


def check_frame_sane(png_path, want_w, want_h):
    """Verify screenshot dimensions and that the desktop has real chrome (not
    all-black, not single-color, and distinct pixels across top/mid/bottom banks)."""
    im = Image.open(png_path).convert("RGB")
    w, h = im.size
    if abs(w - want_w) > 8 or abs(h - want_h) > 8:
        return False, "screenshot %dx%d != %dx%d" % (w, h, want_w, want_h)
    # Sample top menu bar, middle desktop, and bottom dock/desktop
    px = im.load()
    bands = []
    for y0 in (8, h // 3, (2 * h) // 3, h - 12):
        cols = {px[x, y0] for x in range(0, w, 16)}
        bands.append(len(cols))
    # Menu bar must have at least 2 colors (black text on white/grey bar)
    if bands[0] < 2:
        return False, "menu bar looks blank (%r)" % (bands,)
    # Whole frame must have at least 2 distinct colors (classic B&W desktop theme)
    all_cols = {px[x, y] for y in range(0, h, 8) for x in range(0, w, 8)}
    if len(all_cols) < 2:
        return False, "frame has only %d color" % len(all_cols)
    return True, "ok (%dx%d, %d sampled colors)" % (w, h, len(all_cols))


def boot_card(name, spec, vsyms, shots_dir, mega=False, a_img=None):
    kmap = os.path.join(ROOT, "build/megak/kernel.map" if mega else "build/kernel.map")
    img = a_img or "build/vesa.img"
    mca_tmp = None
    vm_arg = spec["vm"]
    sets = ["Video.gfxcard=" + spec["gfx"]] + spec["sets"]
    if vm_arg == "mca":
        mca_tmp = tempfile.TemporaryDirectory()
        vm_arg = os.path.join(mca_tmp.name, "86box.cfg")
        open(vm_arg, "w").write(
            "[General]\nconfirm_exit = 0\nconfirm_reset = 0\nconfirm_save = 0\n"
            "vid_renderer = qt_opengl3\n\n[Machine]\nmachine = ibmps2_m55sx\n"
            "cpu_family = i386sx\ncpu_speed = 16000000\ncpu_multi = 1\n"
            "cpu_use_dynarec = 0\nmem_size = 2048\n\n[Video]\ngfxcard = %s\n\n"
            "[Input devices]\nkeyboard_type = keyboard_ps2\nmouse_type = ps2\n\n"
            "[Floppy and CD-ROM drives]\nfdd_01_type = 35_2hd\n"
            "fdd_01_fn = %s\nfdd_host_buffering = 1\n" % (spec["gfx"], img))
        sets = list(spec["sets"])
    bx = os88box.launch(vm_arg, name="svga-" + name + ("-m" if mega else ""),
                        a=img, b="build/apps.img", sets=sets,
                        hold=True, fresh=True, turbo=True, kmap=kmap)
    try:
        t = 0
        want_vga = spec.get("want_vga", False)
        while True:
            bx.cmd("step 4000")
            t += 4000
            tx = bx.screen_text() or ""
            if any(k in tx for k in ("161", "162", "163", "165")) or ("F1" in tx and ("Press" in tx or "Resume" in tx)):
                bx.tap("f1")
            try:
                ticks = int.from_bytes(bx.memr(bx.sym("ticks"), 2), "little")
                if ticks > 20 and t >= 24000:
                    vk = bx.memr(bx.sym("vid_kind"), 1)[0]
                    if want_vga or vk == VID_VESA or t >= 64000:
                        break
            except Exception:
                pass
            if t > 180000:
                return False, "timeout waiting for desktop", None
        bx.cmd("step 12000")
        st = read_driver_state(bx, vsyms, mega=mega)
        p_desk = os.path.join(shots_dir, "%s%s-desk.png" % (name, "-mega" if mega else ""))
        bx.shot(p_desk)

        if want_vga:
            if st["vid_kind"] != VID_VGA:
                return False, "expected VGA fallback, got vid_kind=%d (%r)" % (st["vid_kind"], st), st
            ok, msg = check_frame_sane(p_desk, 640, 480)
            if not ok:
                return False, "VGA fallback frame bad: " + msg, st
            return True, "clean VGA fallback (640x480)", st

        if st["vid_kind"] != VID_VESA:
            return False, "did not enter VID_VESA: %r" % (st,), st
        if spec.get("chip") is not None and st.get("vx_chip") != spec["chip"]:
            return False, "vx_chip=%r != %d (%r)" % (st.get("vx_chip"), spec["chip"], st), st
        if spec.get("native") is not None and st.get("vx_native") != spec["native"]:
            return False, "vx_native=%r != %d (%r)" % (st.get("vx_native"), spec["native"], st), st
        w, h = st["vid_w"], st["vid_h"]
        if w < spec["min_w"] or h < spec["min_h"]:
            return False, "resolution %dx%d < %dx%d (%r)" % (w, h, spec["min_w"], spec["min_h"], st), st
        ok, msg = check_frame_sane(p_desk, w, h)
        if not ok:
            return False, "desktop frame bad: " + msg, st

        # Exercise multi-bank drawing: open A: disk window and drag it across banks
        bx.to(w - 48, 42)
        bx.cmd("step 300")
        bx.click(2, gap_ms=150)
        bx.cmd("step 8000")
        # Drag window title bar toward bottom-right across bank boundaries
        bx.to(180, 88)                  # the Disk window's title bar
        bx.cmd("step 200")
        bx.mouse(0, 0, 1)
        bx.cmd("step 200")
        for dx, dy in ((280, 180), (420, 320), (520, 440)):
            bx.to(min(dx, w - 32), min(dy, h - 48), buttons=1)
            bx.cmd("step 200")
        bx.mouse(0, 0, 0)
        bx.cmd("step 6000")
        p_drag = os.path.join(shots_dir, "%s%s-drag.png" % (name, "-mega" if mega else ""))
        bx.shot(p_drag)

        # Verify pixels actually changed (window opened & drew across banks)
        im1 = Image.open(p_desk).convert("RGB").tobytes()
        im2 = Image.open(p_drag).convert("RGB").tobytes()
        diff = sum(1 for a, b in zip(im1, im2) if a != b) // 3
        if diff < 500:
            return False, "drag/open changed too few pixels (%d)" % diff, st
        # ...and BELOW the first bank: a dead bank register lands every write
        # in bank 0, the top 65536 / (w * bytes) rows, and the count above
        # alone passed with vx_et4w made a bare `ret`. The Disk window opens
        # at y 82..280 and the drag takes it lower, past bank 0 at every mode
        row0 = 65536 // (w * (2 if st.get("vx_depth", 8) > 8 else 1)) + 1
        low = sum(1 for a, b in zip(im1[row0 * w * 3:], im2[row0 * w * 3:])
                  if a != b) // 3
        if low < 500:
            return False, ("drag changed too few pixels below the first bank "
                           "(%d of %d)" % (low, diff)), st
        faults = os88box.faults(bx.name) if mega else []
        if faults:
            return False, "CPU faults in kern_mega: %r" % (faults[:5],), st
        info = ("%dx%dx%d chip=%d(%s) sub=%d native=%d modes=%d vmem=%dK diff=%d"
                % (w, h, st.get("vx_depth", 0), st["vx_chip"], st.get("chip_str", ""),
                   st.get("vx_sub", 0), st.get("vx_native", 0),
                   st.get("vx_nmodes", 0), st.get("vx_vmem", 0) * 64, diff))
        return True, info, st
    finally:
        bx.quit()
        if mca_tmp is not None:
            mca_tmp.cleanup()


class _Mem:
    def __init__(self, bx):
        self.bx = bx
        self.sym = bx.sym

    def read(self, linear, n):
        return bytes(self.bx.memr(linear, n))


def check_vga_whole(png_path):
    """--leave's verdict on the VGA desktop after the 16bpp one: mode 12h has
    sixteen colours, so a frame with more is the DAC still in HiColor; and the
    menu bar's ground is one colour across most of the top row band."""
    ok, msg = check_frame_sane(png_path, 640, 480)
    if not ok:
        return False, msg
    im = Image.open(png_path).convert("RGB")
    px = im.load()
    cols = {px[x, y] for y in range(0, 480, 2) for x in range(0, 640, 2)}
    if len(cols) > 16:
        return False, "%d colours on a mode 12h desktop (the DAC in HiColor?)" % len(cols)
    row = [px[x, 3] for x in range(640)]
    top = max(row.count(c) for c in set(row))
    if top < 600:
        return False, "menu bar ground broken: %d of 640 in one colour" % top
    return True, "ok (%d colours, menu bar %d/640)" % (len(cols), top)


def test_control_panel(name, spec, vsyms, shots_dir, leave=False):
    """Boot a multi-depth non-VBE card, open Wide Control Panel -> Display page,
    and switch through resolution & color depth rows (8bpp, 15bpp, 16bpp).
    leave: the 16bpp row alone, then the VGA adapter (--leave, above)."""
    kmap = os.path.join(ROOT, "build/kernel.map")
    bx = os88box.launch(spec["vm"], name="svga-%s-%s" % ("lv" if leave else "cp", name),
                        a="build/vesa.img", b="build/apps.img",
                        sets=["Video.gfxcard=" + spec["gfx"]] + spec["sets"],
                        hold=True, fresh=True, turbo=True, kmap=kmap)
    try:
        t = 0
        while True:
            bx.cmd("step 4000")
            t += 4000
            tx = bx.screen_text() or ""
            if "F1" in tx and ("Press" in tx or "Resume" in tx):
                bx.tap("f1")
            try:
                if bx.memr(bx.sym("vid_kind"), 1)[0] == VID_VESA and t >= 28000:
                    break
            except Exception:
                pass
            if t > 180000:
                return False, "timeout booting for CP test"
        bx.cmd("step 10000")
        st0 = read_driver_state(bx, vsyms)
        # Open Control Panel from Builtins menu (top-left)
        bx.to(12, 8); bx.cmd("step 200")
        bx.mouse(0, 0, 1); bx.cmd("step 300")
        bx.to(40, 44, buttons=1); bx.cmd("step 300")
        bx.mouse(0, 0, 0); bx.cmd("step 6000")
        mem = _Mem(bx)
        win = cpwide.cp_win(mem, bx.sym)
        if win is None:
            return False, "Control Panel did not open"
        px, py, pw, ph = win
        hide = bx.memr(bx.sym("cp_hide"), 1)[0]
        tops = cpwide.list_tops(hide)
        disp_y = py + TITLE_H + 1 + tops[cpwide.CP_IVID] + cpwide.CPW_RH // 2
        bx.to(px + 1 + 45, disp_y); bx.cmd("step 200")
        bx.click(1); bx.cmd("step 3000")
        if bx.memr(bx.sym("cp_sel"), 1)[0] != cpwide.CP_IVID:
            return False, "could not select Display page (cp_sel=%d)" % bx.memr(bx.sym("cp_sel"), 1)[0]
        bx.cmd("step 2000")
        p_cp0 = os.path.join(shots_dir, "cp-%s-0-open.png" % name)
        bx.shot(p_cp0)

        # Read the offered modes directly from VESA.DRV's vx_modes table
        base = st0["sel"] << 4
        nmodes = st0["vx_nmodes"]
        modes = []
        for i in range(nmodes):
            rec = bx.memr(base + vsyms["vx_modes"] + i * 16, 16)
            mx = int.from_bytes(rec[4:6], "little")
            my = int.from_bytes(rec[6:8], "little")
            mbpp = rec[8]
            modes.append((mx, my, mbpp))

        # Pick targets >= 480px tall (wide CP stays live) covering 16bpp, 15bpp, and 8bpp
        targets = []
        seen_depths = set()
        for want_d in (16, 15, 8):
            # Prefer highest resolution at that depth that differs from current
            cands = [(idx + 1, mx, my, mbpp) for idx, (mx, my, mbpp) in enumerate(modes)
                     if mbpp == want_d and my >= 480 and idx < 11
                     and (mx, my, mbpp) != (st0["vid_w"], st0["vid_h"], st0["vx_depth"])]
            if cands:
                targets.append(cands[-1])
        if leave:
            if not targets or targets[0][3] != 16:
                return False, "no 16bpp row offered to leave from (%r)" % (modes,)
            targets = targets[:1]

        switched = []
        for step_i, (row_idx, want_x, want_y, want_bpp) in enumerate(targets, 1):
            win = cpwide.cp_win(mem, bx.sym)
            if win is None:
                return False, "CP window disappeared before switch %d" % step_i
            px, py, pw, ph = win
            # Wide CP Display page (cpw_vid.inc):
            # Content origin is (px + 1, py + TITLE_H + 1)
            # CPV_L = CPW_PX + 6 = 127; CPV_RY = 127 + 42 = 169; CPV_RH = 12
            row_y = py + TITLE_H + 1 + 169 + row_idx * 12 + 6
            row_x = px + 1 + 127 + 40
            bx.to(row_x, row_y); bx.cmd("step 200")
            bx.click(1); bx.cmd("step 1500")
            # Apply button: cpv_c0 = cpw_sty - 54 = content_h - 14 - 54
            content_h = ph - TITLE_H - 2
            c0 = content_h - 68
            app_x = px + 1 + 127 + 36
            app_y = py + TITLE_H + 1 + c0 + 40
            bx.to(app_x, app_y); bx.cmd("step 200")
            bx.click(1); bx.cmd("step 14000")
            st = read_driver_state(bx, vsyms)
            p_sw = os.path.join(shots_dir, "cp-%s-%d-%dx%dx%d.png"
                                % (name, step_i, st["vid_w"], st["vid_h"], st.get("vx_depth", 0)))
            bx.shot(p_sw)
            ok, msg = check_frame_sane(p_sw, want_x, want_y)
            if not ok or st.get("vx_depth") != want_bpp:
                return False, ("CP switch %d wanted %dx%dx%d, got %dx%dx%d (%s)"
                               % (step_i, want_x, want_y, want_bpp,
                                  st["vid_w"], st["vid_h"], st.get("vx_depth", 0), msg))
            switched.append("%dx%dx%d" % (want_x, want_y, want_bpp))
        if leave:
            # The Adapter group's slot 0 is VGA (cpw_vid.inc's cpv_aord, the
            # card lights VID_A_VGA): its row, then Apply - the switch sets
            # mode 12h through vid_setmode, and VX_LEAVE runs first
            if not bx.memr(bx.sym("vid_avail"), 1)[0] & (1 << VID_VGA):
                return False, "no VGA adapter row to leave to"
            # vx_dacon: the SC11487 command vx_dac_cmd last wrote. Nonzero
            # here proves this mode armed HiColor by hand (else the leg tests
            # nothing); 0 after the switch is VX_LEAVE having run - the
            # glass alone cannot say so on every card (86Box's WD90C31 draws
            # mode 12h whole with the DAC left armed)
            dacon = lambda: bx.memr((read_driver_state(bx, vsyms)["sel"] << 4)
                                    + vsyms["vx_dacon"], 1)[0]
            d16 = dacon()
            if not d16:
                return False, "%s left vx_dacon 0: no HiColor armed by hand" % switched[0]
            px, py, pw, ph = cpwide.cp_win(mem, bx.sym)
            # CPV_L + 1 = 128; CPV_AY + CPK_BANDH = 60, a row CPV_RH = 12
            bx.to(px + 1 + 128 + 40, py + TITLE_H + 1 + 60 + 6); bx.cmd("step 200")
            bx.click(1); bx.cmd("step 1500")
            content_h = ph - TITLE_H - 2
            bx.to(px + 1 + 127 + 36, py + TITLE_H + 1 + content_h - 68 + 40)
            bx.cmd("step 200")
            bx.click(1); bx.cmd("step 14000")
            st = read_driver_state(bx, vsyms)
            p_lv = os.path.join(shots_dir, "leave-%s-vga.png" % name)
            bx.shot(p_lv)
            if st["vid_kind"] != VID_VGA:
                return False, "the VGA switch left vid_kind=%d (%dx%d)" % (
                    st["vid_kind"], st["vid_w"], st["vid_h"])
            dv = dacon()
            if dv:
                return False, ("%s -> VGA left the SC11487 at %02Xh (it was %02Xh):"
                               " no VX_LEAVE" % (switched[0], dv, d16))
            ok, msg = check_vga_whole(p_lv)
            if not ok:
                return False, "%s -> VGA: %s" % (switched[0], msg)
            switched.append("VGA 640x480: DAC %02Xh -> 00h, %s" % (d16, msg))
        return True, "initial %dx%dx%d -> %s" % (st0["vid_w"], st0["vid_h"],
                                                  st0["vx_depth"], " -> ".join(switched))
    finally:
        bx.quit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", default="", help="comma-separated card keys")
    ap.add_argument("--cp", action="store_true", help="also test Control Panel mode/depth switches")
    ap.add_argument("--leave", action="store_true",
                    help="also leave a 16bpp mode for the VGA (VX_LEAVE) on oti077/wd90c31")
    ap.add_argument("--mega", action="store_true", help="also test kern_mega protected mode")
    ap.add_argument("--shots", default="build/svga-shots", help="directory for PNG captures")
    args = ap.parse_args()

    os.makedirs(args.shots, exist_ok=True)
    vsyms = vesa_syms(mega=False)
    cards = [c.strip() for c in args.cards.split(",") if c.strip()] if args.cards else list(CARDS.keys())
    fails = []

    for key in cards:
        if key not in CARDS:
            print("FAIL  unknown card: %s" % key)
            fails.append(key)
            continue
        ok, msg, _ = boot_card(key, CARDS[key], vsyms, args.shots, mega=False)
        print("%-4s  %-16s  %s" % ("OK" if ok else "FAIL", key, msg))
        if not ok:
            fails.append(key)

    if args.cp:
        cp_cards = [c for c in ("et4000ax", "oti077", "wd90c31") if (not args.cards or c in cards)]
        for key in cp_cards:
            ok, msg = test_control_panel(key, CARDS[key], vsyms, args.shots)
            print("%-4s  CP %-13s  %s" % ("OK" if ok else "FAIL", key, msg))
            if not ok:
                fails.append("cp:" + key)

    if args.leave:
        lv_cards = [c for c in ("oti077", "wd90c31") if (not args.cards or c in cards)]
        for key in lv_cards:
            ok, msg = test_control_panel(key, CARDS[key], vsyms, args.shots, leave=True)
            print("%-4s  LEAVE %-10s  %s" % ("OK" if ok else "FAIL", key, msg))
            if not ok:
                fails.append("leave:" + key)

    if args.mega:
        msyms = vesa_syms(mega=True)
        with tempfile.TemporaryDirectory() as tmp:
            mimg = make_mega_vesa_img(tmp)
            mega_cards = [c for c in ("et4000ax", "oti077", "s3_911") if (not args.cards or c in cards)]
            for key in mega_cards:
                ok, msg, _ = boot_card(key, CARDS[key], msyms, args.shots, mega=True, a_img=mimg)
                print("%-4s  MEGA %-11s  %s" % ("OK" if ok else "FAIL", key, msg))
                if not ok:
                    fails.append("mega:" + key)

    if fails:
        print("\nsvganovbe: FAILED (%d): %s" % (len(fails), ", ".join(fails)))
        sys.exit(1)
    print("\nsvganovbe: ALL PASSED")


if __name__ == "__main__":
    main()
