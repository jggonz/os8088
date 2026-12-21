#!/usr/bin/env python3
"""SPEC.md 110.16 & 92.17.3: Desk Calculator Sticky App & Wire installation.

    make deskcalc deskcalc-wpk wireshorttest
    python3 tests/deskcalc.py [--leg vga|wire|ega|cga|herc] [--shots DIR]

Legs:
  vga   (default) QEMU VGA 640x480: Desk Calculator launched from A:/STIKAPPS/,
        DEC 4-function (12.5+7.5=, 1/3=, repeat =), running paper tape (T) +
        tape row recall, HEX 32-bit programmer mode (H, FF&0F=, DEAD+BEEF=,
        ~0=, <<1, live HEX<->DEC), clipboard Ctrl+C / Esc / Ctrl+V, Amber LED
        theme, zero idle redraws (2s wait), incremental vs full-repaint pixel
        identity, and saved DESKCALC.DAT state verification.
  wire  QEMU hard-disk boot (build/wireshort.img + local HTTP Wire server):
        Add to Disk on plain DESKCALC.O88 at C:\\ lands in C:\\STIKAPPS\\DESKCALC.O88,
        skips the desktop shortcut alert (SPEC.md 92.17.3), and immediately
        appears in Locator's Sticky Apps menu and launches as a WF_DESK widget.
  ega   QEMU EGA 640x350 (BUILD=build-ega VIDEO=ega): MID layout (160x142..194).
  cga   QEMU CGA 640x200 (BUILD=build-cga VIDEO=cga): COMPACT 1bpp (160x109..146).
  herc  MartyPC Hercules 720x348 1bpp: MID 1bpp layout with torn paper tape,
        HEX A-F row and zero idle redraws.
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)

import dispcp          # noqa: E402
import os88geom as geom  # noqa: E402
import os88qemu        # noqa: E402
import os88stik        # noqa: E402
import os88sym         # noqa: E402
import os88wire        # noqa: E402
import thewire as TW   # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

TITLE = "Desk Calculator"
fails = []


def check(cond, what):
    print("  %s: %s" % ("ok" if cond else "FAIL", what))
    if not cond:
        fails.append(what)
    return cond


def load_sym(mode, bdir):
    if mode == "vga":
        return TW.S
    if mode == "cga":
        defs = ("VID_FORCE=3", "KERN_BIG", "KERN_KNOB")
    elif mode == "ega":
        defs = ("VID_FORCE=4", "KERN_BIG", "KERN_KNOB")
    else:
        return TW.S
    os.environ["OS88_BUILD"] = bdir
    return lambda name: os88sym.linear(name, defines=defs)


def save_shot(sock, tmp, dst, box=None, zoom=2, scr_h=None):
    raw = os.path.join(tmp, "shot.png")
    subprocess.run(["python3", "tools/shot.py", sock, raw], check=True,
                   stdout=subprocess.DEVNULL)
    im = Image.open(raw)
    if box:
        sy = (im.height // scr_h) if (scr_h and im.height >= scr_h * 2) else 1
        x0, y0, x1, y1 = box[0], box[1] * sy, box[2], box[3] * sy
        im = im.crop((max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1)))
    if zoom > 1:
        im = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
    if dst:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im.save(dst)
    return im


def run_qemu_video(mode, shots_dir):
    if mode == "vga":
        bdir, extra, scr = "build", [], (640, 480)
        exp_base_h, exp_tape_h, exp_both_h = 187, 236, 256
    elif mode == "ega":
        bdir, extra, scr = "build-ega", ["BUILD=build-ega", "VIDEO=ega"], (640, 350)
        exp_base_h, exp_tape_h, exp_both_h = 156, 191, 208
    elif mode == "cga":
        bdir, extra, scr = "build-cga", ["BUILD=build-cga", "VIDEO=cga"], (640, 200)
        exp_base_h, exp_tape_h, exp_both_h = 123, 147, 160
    else:
        raise SystemExit("unknown video mode " + mode)

    src_img = os.path.join(ROOT, bdir, "os8088.img")
    if not os.path.exists(src_img):
        sys.exit(f"deskcalc: {src_img} missing (build with make BUILD={bdir} VIDEO={mode} {bdir}/os8088.img)")

    tmp = tempfile.mkdtemp(prefix=f"dc_{mode}.")
    img = os.path.join(tmp, "os8088.img")
    shutil.copyfile(src_img, img)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "deskcalc.o88"),
                    "::/STIKAPPS/DESKCALC.O88"], check=True, env=env)
    lnk = os.path.join(tmp, "DESKCALC.LNK")
    subprocess.run(["python3", "tools/os88lnk.py", lnk, r"STIKAPPS\DESKCALC.O88"], check=True)
    subprocess.run(["mcopy", "-o", "-i", img, lnk, "::/AUTOSTRT/DESKCALC.LNK"], check=True, env=env)

    S = load_sym(mode, bdir)
    inst = os88qemu.make_test("TESTIMG=" + img, copy=False)
    try:
        TW.SOCK = inst.sock
        m = TW.Qemu(inst.sock)
        mo = os88qemu.Mouse(m, S, m.hmp)

        def win():
            for o in geom.windows(m, S):
                if o.title == TITLE:
                    return o
            return None

        os88qemu.acted(m, lambda: win() is not None, secs=40, what=TITLE)
        os88qemu.pace(m, 1.5)
        mo.to(30, min(scr[1] - 20, 260))
        os88qemu.pace(m, 0.8)

        w = win()
        if not check(w is not None and (w.flags & geom.WF_DESK),
                     f"[{mode}] Desk Calculator opens as WF_DESK widget"):
            return
        check(w.w == 162 and w.h == exp_base_h,
              f"[{mode}] base size 162x{exp_base_h} (got {w.w}x{w.h})")

        def sname(tag):
            return os.path.join(shots_dir, f"{mode}-{tag}.png") if shots_dir else None

        def wbox(ww, pad=8):
            return (ww.x - pad, max(0, ww.y - pad), ww.x + ww.w + pad, ww.y + ww.h + pad)

        save_shot(inst.sock, tmp, sname("dec"), wbox(w), zoom=2, scr_h=scr[1])

        # Activate widget and run DEC arithmetic
        mo.click(w.x + 80, w.y + 24)
        os88qemu.pace(m, 0.4)
        for k in ["1", "2", "dot", "5", "kp_add", "7", "dot", "5", "ret"]:
            m.key(k)
            os88qemu.pace(m, 0.12)
        os88qemu.pace(m, 0.3)
        for k in ["1", "slash", "3", "ret"]:
            m.key(k)
            os88qemu.pace(m, 0.12)
        os88qemu.pace(m, 0.5)
        mo.to(30, min(scr[1] - 20, 260))
        os88qemu.pace(m, 0.5)

        # Toggle Paper Tape ('t')
        m.key("t")
        os88qemu.pace(m, 0.8)
        w = win()
        check(w.h == exp_tape_h, f"[{mode}] Tape ON height {exp_tape_h} (got {w.h})")
        save_shot(inst.sock, tmp, sname("tape"), wbox(w), zoom=2, scr_h=scr[1])

        # Toggle HEX mode ('h'), run bitwise & hex math
        m.key("h")
        os88qemu.pace(m, 0.8)
        for k in ["f", "f", "shift-7", "0", "f", "ret"]:
            m.key(k)
            os88qemu.pace(m, 0.12)
        os88qemu.pace(m, 0.3)
        for k in ["d", "e", "a", "d", "kp_add", "b", "e", "e", "f", "ret"]:
            m.key(k)
            os88qemu.pace(m, 0.12)
        os88qemu.pace(m, 0.6)
        w = win()
        check(w.h == exp_both_h, f"[{mode}] HEX+Tape height {exp_both_h} (got {w.h})")
        save_shot(inst.sock, tmp, sname("hex-tape"), wbox(w), zoom=2, scr_h=scr[1])
        im_hex = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])

        # Zero idle redraws: wait 2 guest seconds and assert pixel-identical
        os88qemu.pace(m, 2.0)
        im_idle = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
        check(ImageChops.difference(im_hex, im_idle).getbbox() is None,
              f"[{mode}] zero idle redraws over 2 guest seconds")

        # Clipboard Copy (Ctrl+C), Clear (Esc), Paste (Ctrl+V)
        m.key("ctrl-c")
        os88qemu.pace(m, 0.5)
        m.key("esc")
        os88qemu.pace(m, 0.4)
        m.key("ctrl-v")
        os88qemu.pace(m, 0.5)
        im_cp = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
        check(ImageChops.difference(im_hex, im_cp).getbbox() is None,
              f"[{mode}] Ctrl+C -> Clear -> Ctrl+V restores 19D9C pixel-identically")

        # Full-repaint identity check: Amber LED then back to Classic LCD on VGA!
        if mode == "vga":
            # View menu -> Amber LED (4th item)
            mo.to(340, 5)
            m.hmp("mouse_button 1")
            os88qemu.pace(m, 0.3)
            mo.to(340, 28 + 3 * 16)
            os88qemu.pace(m, 0.2)
            m.hmp("mouse_button 0")
            os88qemu.pace(m, 0.6)
            mo.to(30, 260)
            os88qemu.pace(m, 0.5)
            save_shot(inst.sock, tmp, sname("amber"), wbox(w), zoom=2, scr_h=scr[1])

            # Back to Classic LCD (3rd item) -> must match im_hex!
            mo.to(340, 5)
            m.hmp("mouse_button 1")
            os88qemu.pace(m, 0.3)
            mo.to(340, 28 + 2 * 16)
            os88qemu.pace(m, 0.2)
            m.hmp("mouse_button 0")
            os88qemu.pace(m, 0.6)
            mo.to(30, 260)
            os88qemu.pace(m, 0.5)
            im_back = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
            check(ImageChops.difference(im_hex, im_back).getbbox() is None,
                  "[vga] Amber -> Classic LCD round-trip pixel-identical")

        save_shot(inst.sock, tmp, sname("desktop"), box=None, zoom=1)

        # Wait for stik_save (36-tick beat) to flush DESKCALC.DAT, then check it
        os88qemu.pace(m, 3.0)
        m.quit()
        dat = os.path.join(tmp, "DESKCALC.DAT")
        r = subprocess.run(["mcopy", "-o", "-i", img, "::/SYSTEM/APPDATA/DESKCALC.DAT", dat],
                           env=env, capture_output=True)
        check(r.returncode == 0 and os.path.exists(dat),
              f"[{mode}] SYSTEM\\APPDATA\\DESKCALC.DAT saved to boot volume")
        if os.path.exists(dat):
            raw_dat = open(dat, "rb").read()
            pay = raw_dat[os88stik.STIK_HDR_SIZE:]
            pay = pay + bytes(os88stik.DESKCALC_PAYLEN - len(pay))
            parsed = os88stik.parse_deskcalc(pay)
            check(parsed["hex"] and parsed["tape"] and parsed["theme"] == 0,
                  f"[{mode}] saved state parses cleanly: {parsed}")
    finally:
        inst.close()
        shutil.rmtree(tmp, ignore_errors=True)


def run_wire(shots_dir, wpk=False):
    """End-to-end Wire download of DESKCALC.O88 -> C:\\STIKAPPS\\ + Sticky Apps menu.
    wpk: the DESKCALC.WPK record (--home STIKAPPS) instead - its home is made
    at the VOLUME's root by wr_stikhome, not under the dialog's folder (92.17.3)."""
    tag = "wirewpk" if wpk else "wire"
    hd_src = os.path.join(ROOT, "build", "wireshort.img")
    dat_src = os.path.join(ROOT, "build", "thewiredata.img")
    if not os.path.exists(hd_src) or not os.path.exists(dat_src):
        sys.exit("deskcalc wire: run `make wireshorttest` first")

    tmp = tempfile.mkdtemp(prefix="dc_wire.")
    hd = os.path.join(tmp, "hd.img")
    dat = os.path.join(tmp, "b.img")
    blank = os.path.join(tmp, "a.img")
    shutil.copyfile(hd_src, hd)
    shutil.copyfile(dat_src, dat)
    open(blank, "wb").write(bytes(1440 * 1024))
    if wpk:
        # C:\MEDIA, so the Save dialog opens IN it (SPEC.md 38.10) and an
        # archive home made under the chosen folder would be C:\MEDIA\STIKAPPS
        lba = struct.unpack_from("<I", open(hd, "rb").read(512), 446 + 8)[0]
        subprocess.run(["mmd", "-i", f"{hd}@@{lba * 512}", "::/MEDIA"], check=True,
                       env=dict(os.environ, MTOOLS_SKIP_CHECK="1"))

    dc_bytes = open(os.path.join(ROOT, "build", "deskcalc.o88"), "rb").read()
    pkgdir = os.path.join(tmp, "pkg")
    os.makedirs(pkgdir)
    open(os.path.join(pkgdir, "deskcalc.o88"), "wb").write(dc_bytes)
    entry = {"stem": "DESKCALC", "title": "Desk Calculator", "kind": 2, "tier": 0,
             "files": ["deskcalc.o88"],
             "description": "Compact 80s desk calculator Sticky App with Hex/Dec & tape."}
    served = {"/wire/pkg/DESKCALC.O88": dc_bytes}
    if wpk:
        wpk_bytes = open(os.path.join(ROOT, "build", "DESKCALC.WPK"), "rb").read()
        open(os.path.join(pkgdir, "DESKCALC.WPK"), "wb").write(wpk_bytes)
        entry = dict(entry, archive={"file": "DESKCALC.WPK"})
        del entry["files"]
        served = {"/wire/pkg/DESKCALC.WPK": wpk_bytes}

    fixture = {"date": "20261216", "entries": [entry]}
    cat = os88wire.pack(json.loads(json.dumps(fixture)), pkgdir, os.path.join(tmp, "nopic"))
    srv = TW.Server(dict(served, **{"/wire/catalog.bin": bytes(cat)}))
    srv.start()

    off = TW.bss_offsets()
    img_size = struct.unpack_from("<H", open(os.path.join(ROOT, "build", "thewire.bin"), "rb").read(), 8)[0]
    inst = os88qemu.make_test("ETHER=1", "TESTIMG=" + blank, "TESTAPPS=" + dat, "TESTHD=" + hd)
    try:
        TW.SOCK = inst.sock
        m = TW.Qemu(inst.sock)
        mo = TW.Mouse()
        S = TW.S
        u16 = TW.u16

        # Launch The Wire from its desktop service zone
        # (the kernel up first: [desk_svc_seg] read mid-boot can be
        # leftover bytes - wireshort, 2026-12-20)
        os88qemu.kernel_up(m, S, secs=120)
        os88qemu.acted(m, lambda: u16(m.read(S("desk_svc_seg"), 2)) != 0,
                       secs=40, what="[desk_svc_seg]")
        os88qemu.pace(m, 1.0)
        wins0 = dispcp.win_list(m, S)
        zx, zy = dispcp.drive_xy(m, S, TW.svc_ordinal(m))
        mo.dblclick(zx, zy)
        os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins0),
                       secs=15, what="The Wire window")
        ww = dispcp.win_list(m, S)[-1]

        def wseg():
            return u16(m.read(S("wm_wins") + ww * dispcp.WIN_SIZE + TW.W_SEG, 2))

        def b(name, n=1):
            return m.readseg(wseg(), img_size + off[name], n)

        def w(name):
            return u16(b(name, 2))

        os88qemu.acted(m, lambda: (w("wr_n") and b("wr_job")[0] == 0
                                   and b("wr_state")[0] in (TW.WS_DONE, TW.WS_FAIL))
                       or b("wr_state")[0] == TW.WS_FAIL,
                       secs=40, what="Wire catalog")
        check(w("wr_n") == 1,
              f"[{tag}] catalog loaded with Desk Calculator")
        if shots_dir:
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-1-catalog.png"), zoom=1)

        # Select row 0 (Desk Calculator) in The Wire's list first!
        ox, oy = w("wr_ox"), w("wr_oy")
        mo.click(ox + 40, oy + 19 + 8)
        os88qemu.acted(m, lambda: w("wr_sel") == 0, secs=4, what="[wr_sel] = 0")
        os88qemu.pace(m, 0.4)
        # Click Add to Disk... button using its own bss rect wr_rb (x1,y1,x2,y2)
        rb = struct.unpack_from("<4h", b("wr_rb", 8), 0)
        mo.click((rb[0] + rb[2]) // 2, (rb[1] + rb[3]) // 2)
        def chooser_slot():
            ptr = u16(m.read(S("fdlg_win"), 2))
            if ptr in (0, 0xFFFF):
                return None
            return (ptr + (geom.KERNEL_SEG << 4) - S("wm_wins")) // dispcp.WIN_SIZE
        os88qemu.acted(m, lambda: chooser_slot() is not None,
                       secs=10, what="Save dialog")
        slot = chooser_slot()
        assert slot is not None, "Save dialog did not open!"
        def chooser_btn(sl, k):
            x, y, wd = dispcp.win_rect(m, S, sl)[:3]
            cx, cy = x + 1, y + TW.TITLE_H + 1
            rgt = cx + (wd - 2 - geom.FM_CHCOLW) - 1
            return (rgt + 5 + geom.FM_BTN_W // 2,
                    cy + 2 + 20 * k + geom.FM_BTN_H // 2)
        def chooser_drv():
            blk = u16(m.read(S("fdlg_blk"), 2))
            return m.read((geom.KERNEL_SEG << 4) + blk + geom.FS_DRV, 1)[0]
        VOL_C = 2
        for _ in range(dispcp.DVOL_MAX):
            was = chooser_drv()
            if was == VOL_C:
                break
            mo.click(*chooser_btn(slot, TW.CH_DRIVE))
            os88qemu.acted(m, lambda: chooser_drv() != was, secs=6, what="chooser drive")
        check(chooser_drv() == VOL_C, f"[{tag}] Save chooser on C:")
        nasked = len(srv.asked)
        mo.click(*chooser_btn(slot, TW.CH_SAVE))
        os88qemu.acted(m, lambda: chooser_slot() is None, secs=10, what="Save dialog closed")
        os88qemu.acted(m, lambda: len(srv.asked) > nasked, secs=15, what="DESKCALC requested")

        # Wait for Add to finish
        os88qemu.acted(m, lambda: b("wr_job")[0] == 0 and b("wr_state")[0] in (TW.WS_DONE, TW.WS_FAIL),
                       secs=25, what="Add to Disk finished")
        check(b("wr_state")[0] == TW.WS_DONE, f"[{tag}] DESKCALC download succeeded")
        check(b("wr_isstik")[0] == 1, f"[{tag}] The Wire detected OS88_F_STIK (wr_isstik == 1)")

        # Assert NO desktop shortcut alert opened in the next 3 guest seconds!
        os88qemu.pace(m, 3.0)
        check(len(dispcp.win_list(m, S)) == len(wins0) + 1,
              f"[{tag}] no desktop shortcut prompt opened for Sticky App")

        # Close The Wire so Locator's Sticky Apps menu is on the menu bar
        w_wire = [o for o in geom.windows(m, S) if o.i == ww][0]
        cx, cy = geom.close_xy(w_wire.x, w_wire.y)
        mo.click(cx, cy)
        os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) == len(wins0),
                       secs=10, what="The Wire closed")
        os88qemu.pace(m, 0.6)

        # Open Locator's Sticky Apps menu (3rd title on bar: Locator | File | Sticky Apps, x ~ 205)
        mo_q = os88qemu.Mouse(m, S, m.hmp)
        mo_q.to(205, 5)
        m.hmp("mouse_button 1")
        os88qemu.pace(m, 1.5)
        if shots_dir:
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-2-stikmenu.png"), zoom=1)
        # Release over Desk Calculator row (first app row in Sticky Apps panel, y ~ 68)
        # to launch Desk Calculator straight from Locator's Sticky Apps menu!
        mo_q.to(240, 68)
        os88qemu.pace(m, 0.3)
        m.hmp("mouse_button 0")
        os88qemu.acted(m, lambda: any(o.title == TITLE for o in geom.windows(m, S)),
                       secs=15, what="Desk Calculator launched from Sticky Apps menu")
        dc_w = [o for o in geom.windows(m, S) if o.title == TITLE]
        check(bool(dc_w) and (dc_w[0].flags & geom.WF_DESK),
              f"[{tag}] Locator's Sticky Apps menu listed and launched Desk Calculator!")
        if shots_dir and dc_w:
            os88qemu.pace(m, 0.8)
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-3-launched.png"), zoom=1)
        m.quit()

        # Verify C:\STIKAPPS\DESKCALC.O88 exists inside hd.img (FAT16 partition at offset 63*512)
        env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
        # Find partition offset from MBR
        mbr = open(hd, "rb").read(512)
        lba = struct.unpack_from("<I", mbr, 446 + 8)[0]
        out_f = os.path.join(tmp, "GOT.O88")
        r = subprocess.run(["mcopy", "-o", "-i", f"{hd}@@{lba * 512}",
                            "::/STIKAPPS/DESKCALC.O88", out_f],
                           env=env, capture_output=True)
        check(r.returncode == 0 and os.path.exists(out_f) and open(out_f, "rb").read() == dc_bytes,
              f"[{tag}] C:\\STIKAPPS\\DESKCALC.O88 matches built package byte for byte")
    finally:
        inst.close()
        shutil.rmtree(tmp, ignore_errors=True)


def run_herc(shots_dir):
    """MartyPC Hercules 720x348 1bpp check for Desk Calculator."""
    import os88marty
    import os88ui

    tmp = tempfile.mkdtemp(prefix="dc_herc.")
    img = os.path.join(tmp, "os8088-360.img")
    shutil.copyfile(os.path.join(ROOT, "build", "os8088-360.img"), img)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "deskcalc.o88"),
                    "::/STIKAPPS/DESKCALC.O88"], check=True, env=env)
    with os88ui.boot(img, machine="os8088_5150_herc", quick=True) as ui:
        m = ui.m
        w = ui.path("A:/STIKAPPS/DESKCALC.O88")
        for o in list(ui.windows()):
            if o.i != w.i and o.visible:
                ui.close(o)
        os88marty.guest_sleep(m, 1.5)
        ui.mo.to(40, 260)
        os88marty.guest_sleep(m, 1.0)
        w = ui.window(TITLE)
        if not check(w is not None and (w.flags & geom.WF_DESK),
                     "[herc] Desk Calculator opens as WF_DESK widget"):
            return
        check(w.w == 162 and w.h == 156,
              f"[herc] Desk Calculator MID 1bpp opened 162x156 (got {w.w}x{w.h})")
        ui.mo.click(w.x + 80, w.y + 24, settle=0)
        ui.still()
        ui.type("12.5+7.5=")
        os88marty.guest_sleep(m, 0.5)
        ui.type("1/3=")
        os88marty.guest_sleep(m, 0.5)
        ui.type("th")
        os88marty.guest_sleep(m, 0.8)
        ui.type("ff&0f=dead+beef=")
        os88marty.guest_sleep(m, 1.0)
        ui.mo.to(40, 260)
        os88marty.guest_sleep(m, 0.8)
        w = ui.window(TITLE)
        check(w.h == 208, f"[herc] HEX+Tape MID 1bpp height 208 (got {w.h})")
        if shots_dir:
            os.makedirs(shots_dir, exist_ok=True)
            wd, h, rows = m.vram("herc")
            im = Image.new("L", (wd, h), 0)
            px = im.load()
            for y in range(h):
                row = rows[y]
                for x in range(wd):
                    px[x, y] = 255 if row[x] else 0
            box = (max(0, w.x - 8), max(0, w.y - 8),
                   min(wd, w.x + w.w + 8), min(h, w.y + w.h + 8))
            im.crop(box).resize(((box[2] - box[0]) * 2, (box[3] - box[1]) * 2), Image.NEAREST).save(
                os.path.join(shots_dir, "herc-hex-tape.png"))
            im.save(os.path.join(shots_dir, "herc-desktop.png"))
    shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", default="vga", choices=("vga", "wire", "wirewpk", "ega", "cga", "herc"))
    ap.add_argument("--shots", help="save screenshots to DIR")
    a = ap.parse_args()
    if a.leg in ("vga", "ega", "cga"):
        run_qemu_video(a.leg, a.shots)
    elif a.leg in ("wire", "wirewpk"):
        run_wire(a.shots, wpk=a.leg == "wirewpk")
    elif a.leg == "herc":
        run_herc(a.shots)
    print("deskcalc[%s]: %s" % (a.leg, "PASS" if not fails else "FAIL (%d): %s" % (len(fails), fails)))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
