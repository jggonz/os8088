#!/usr/bin/env python3
"""SPEC.md 110.17 & 92.17.3: Mixer Sticky App & Wire installation.

    make deskmix deskmix-wpk mixertest wireshorttest
    python3 tests/deskmix.py [--leg vga|wire|wirewpk|ega|cga|herc|perf] [--shots DIR]

Legs:
  vga     (default) QEMU VGA 640x480 + SB16: Mixer launched from A:/STIKAPPS/
          as WF_DESK widget (194x120), live SB16 levels (Master, Wave, FM),
          smooth mouse slider drag updating hardware levels, keyboard Up/Down/
          Left/Right/M, Mute -> 0% + red active button -> Unmute restoring
          pre-mute Master level, Channel > CD switch, View > Compact (194x46)
          and back, [Mixer ^] launching full MIXER.O88 (and external sync on
          dm_tick), zero idle redraws over 2s, saved DESKMIX.DAT state, plus
          unavailable NO SOUND MIXER check without SOUND.DRV.
  wire    QEMU hard-disk boot (build/wireshort.img + local HTTP Wire server):
          Add to Disk on plain DESKMIX.O88 lands in C:\\STIKAPPS\\DESKMIX.O88,
          skips shortcut prompt (wr_isstik == 1), appears in Locator's Sticky
          Apps menu and launches as a WF_DESK widget.
  wirewpk Same via DESKMIX.WPK (--home STIKAPPS) with C:\\MEDIA active.
  ega     QEMU EGA 640x350 + SB16 (BUILD=build-ega VIDEO=ega): MID 4bpp (194x101).
  cga     QEMU CGA 640x200 + SB16 (BUILD=build-cga VIDEO=cga): COMPACT 1bpp (194x41).
  herc    MartyPC Hercules 720x348 1bpp + Sound Blaster: MID 1bpp (194x101).
  perf    MartyPC 4.77 MHz XT cycle benchmarks across VGA, Hercules, and CGA.
"""
import argparse
import json
import os
import re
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

TITLE = "Mixer"
HZ = 4772727.0
fails = []


def check(cond, what):
    print("  %s: %s" % ("ok" if cond else "FAIL", what), flush=True)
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


def deskmix_symbols():
    """Assemble apps/deskmix/deskmix.asm into a temp dir and return {sym: off}."""
    tmp = tempfile.mkdtemp(prefix="dmsym.")
    try:
        subprocess.run(
            [sys.executable, os.path.join(ROOT, "tools", "os88dmart.py"),
             "--out", os.path.join(tmp, "dmart.inc")],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        mpath = os.path.join(tmp, "dm.map")
        bpath = os.path.join(tmp, "dm.bin")
        nasm = os.environ.get("NASM", "nasm").split()[0]
        subprocess.run(
            [nasm, "-f", "bin", "-w+error", "-I", "apps/",
             "-I", "drivers/sound/", "-I", "apps/deskmix/", "-I", tmp + "/",
             "--before", f"[map symbols {mpath}]",
             "-o", bpath, os.path.join(ROOT, "apps", "deskmix", "deskmix.asm")],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        syms = {}
        for line in open(mpath):
            mm = re.match(r"^\s*[0-9A-Fa-f]+\s+([0-9A-Fa-f]+)\s+(\S+)\s*$", line)
            if mm:
                syms[mm.group(2)] = int(mm.group(1), 16)
        raw = open(bpath, "rb").read()
        return syms, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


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
        bdir, scr = "build", (640, 480)
        exp_full_h, exp_comp_h = 120, 46
    elif mode == "ega":
        bdir, scr = "build-ega", (640, 350)
        exp_full_h, exp_comp_h = 101, 42
    elif mode == "cga":
        bdir, scr = "build-cga", (640, 200)
        exp_full_h, exp_comp_h = 41, 41
    else:
        raise SystemExit("unknown video mode " + mode)

    src_img = os.path.join(ROOT, bdir, "os8088.img")
    if not os.path.exists(src_img):
        sys.exit(f"deskmix: {src_img} missing (build with make BUILD={bdir} VIDEO={mode} {bdir}/os8088.img)")
    mix_cfg = os.path.join(ROOT, "build", "mixercfg", "SYSTEM.CFG")
    if not os.path.exists(mix_cfg):
        sys.exit("deskmix: build/mixercfg/SYSTEM.CFG missing (run `make mixertest`)")

    syms, _ = deskmix_symbols()
    tmp = tempfile.mkdtemp(prefix=f"dm_{mode}.")
    img = os.path.join(tmp, "os8088.img")
    b_img = os.path.join(tmp, "apps.img")
    shutil.copyfile(src_img, img)
    shutil.copyfile(os.path.join(ROOT, "build", "apps.img"), b_img)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    subprocess.run(["mcopy", "-o", "-i", img, mix_cfg, "::/SYSTEM.CFG"], check=True, env=env)
    subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "deskmix.o88"),
                    "::/STIKAPPS/DESKMIX.O88"], check=True, env=env)
    lnk = os.path.join(tmp, "DESKMIX.LNK")
    subprocess.run(["python3", "tools/os88lnk.py", lnk, r"STIKAPPS\DESKMIX.O88"], check=True)
    subprocess.run(["mcopy", "-o", "-i", img, lnk, "::/AUTOSTRT/DESKMIX.LNK"], check=True, env=env)

    S = load_sym(mode, bdir)
    inst = os88qemu.make_test("SB16=1", "TESTIMG=" + img, "TESTAPPS=" + b_img, copy=False)
    try:
        TW.SOCK = inst.sock
        m = TW.Qemu(inst.sock)
        mo = os88qemu.Mouse(m, S, m.hmp)

        def win(desk=True):
            for o in geom.windows(m, S):
                if o.title == TITLE and bool(o.flags & geom.WF_DESK) == desk:
                    return o
            return None

        def wseg(ww):
            return TW.u16(m.read(S("wm_wins") + ww.i * dispcp.WIN_SIZE + geom.W_SEG, 2))

        def rseg(ww, name, n=1):
            return m.readseg(wseg(ww), syms[name], n)

        os88qemu.acted(m, lambda: win(True) is not None, secs=40, what="Mixer widget")
        os88qemu.pace(m, 1.5)
        mo.to(30, min(scr[1] - 20, 260))
        os88qemu.pace(m, 0.8)

        w = win(True)
        if not check(w is not None and (w.flags & geom.WF_DESK),
                     f"[{mode}] Mixer opens as WF_DESK widget"):
            return
        check(w.w == 194 and w.h == exp_full_h,
              f"[{mode}] initial size 194x{exp_full_h} (got {w.w}x{w.h})")
        mask = struct.unpack("<H", rseg(w, "dm_mask", 2))[0]
        check(mask != 0, f"[{mode}] SOUND.DRV mixer detected (mask=0x{mask:04x})")

        def sname(tag):
            return os.path.join(shots_dir, f"{mode}-{tag}.png") if shots_dir else None

        def wbox(ww, pad=8):
            return (ww.x - pad, max(0, ww.y - pad), ww.x + ww.w + pad, ww.y + ww.h + pad)

        if mode in ("vga", "ega"):
            save_shot(inst.sock, tmp, sname("full"), wbox(w), zoom=2, scr_h=scr[1])
        else:
            save_shot(inst.sock, tmp, sname("compact"), wbox(w), zoom=2, scr_h=scr[1])

        # Activate widget
        mo.click(w.x + 16, w.y + 12)
        os88qemu.pace(m, 0.4)

        if mode == "vga":
            # Smooth mouse drag on Master slider (row 0, y = w.y + 17)
            mo.to(w.x + 1 + 103, w.y + 17)
            m.hmp("mouse_button 1")
            os88qemu.pace(m, 0.25)
            mo.to(w.x + 1 + 73, w.y + 17)  # ~20%
            os88qemu.pace(m, 0.25)
            m.hmp("mouse_button 0")
            os88qemu.pace(m, 0.4)
            lvl0 = rseg(w, "dm_lvl", 3)[0]
            hw0 = struct.unpack("<BB", rseg(w, "dm_hw", 2))
            check(16 <= lvl0 <= 24 and hw0[0] > 0,
                  f"[vga] Master drag -> ~20% (dm_lvl={lvl0}%, hw={hw0})")

            # Drag Wave slider (row 1, y = w.y + 38) -> ~70% (x = 53+70 = 123)
            mo.to(w.x + 1 + 90, w.y + 38)
            m.hmp("mouse_button 1")
            os88qemu.pace(m, 0.25)
            mo.to(w.x + 1 + 123, w.y + 38)
            os88qemu.pace(m, 0.25)
            m.hmp("mouse_button 0")
            os88qemu.pace(m, 0.4)
            lvl1 = rseg(w, "dm_lvl", 3)[1]
            check(66 <= lvl1 <= 74, f"[vga] Wave drag -> ~70% (dm_lvl={lvl1}%)")

            # Keyboard Mute ('m'): Master -> 0%, muted flag set, then unmute restores
            m.key("m")
            os88qemu.pace(m, 0.5)
            mo.to(30, 260)
            os88qemu.pace(m, 0.3)
            pay = rseg(w, "KAP", 16)
            check((pay[0] & 2) != 0 and rseg(w, "dm_lvl", 1)[0] == 0,
                  "[vga] Mute sets DMF_MUTED and Master = 0%")
            save_shot(inst.sock, tmp, sname("muted"), wbox(w), zoom=2, scr_h=scr[1])

            m.key("m")
            os88qemu.pace(m, 0.5)
            pay = rseg(w, "KAP", 16)
            lvl_restored = rseg(w, "dm_lvl", 1)[0]
            check((pay[0] & 2) == 0 and lvl_restored == lvl0,
                  f"[vga] Unmute clears DMF_MUTED and restores Master ({lvl_restored}% == {lvl0}%)")

            # Keyboard Left/Right/Up/Down (Wave is currently selected from drag)
            m.key("right")
            os88qemu.pace(m, 0.25)
            lvl1_stepped = rseg(w, "dm_lvl", 3)[1]
            check(lvl1_stepped == min(100, lvl1 + 5),
                  f"[vga] Right arrow steps focused Wave +5% ({lvl1}% -> {lvl1_stepped}%)")
            m.key("up")
            os88qemu.pace(m, 0.2)
            m.key("right")
            os88qemu.pace(m, 0.25)
            check(rseg(w, "dm_lvl", 1)[0] == min(100, lvl_restored + 5),
                  "[vga] Up + Right arrow steps Master +5%")

            # Channel > CD via live menu_bar cell lookup (item 1 = CD)
            ch_x = None
            for cell in range(8):
                ent = m.read(S("menu_bar") + cell * geom.MB_ENTSZ, geom.MB_ENTSZ)
                tp, tseg = TW.u16(ent, geom.MB_TITLE), TW.u16(ent, geom.MB_SEG)
                if not tp:
                    continue
                name = m.read(((tseg or geom.KERNEL_SEG) << 4) + tp, 16).split(b"\0")[0]
                if name == b"Channel":
                    xl, xr = struct.unpack_from("<HH", ent, geom.MB_XL)
                    ch_x = (xl + xr) // 2
                    break
            assert ch_x is not None, "Channel menu cell not found in menu_bar"
            mo.to(ch_x, geom.MBAR_H // 2)
            m.hmp("mouse_button 1")
            os88qemu.pace(m, 0.3)
            mo.to(ch_x, geom.MBAR_H + geom.MENU_ITEM_H + geom.MENU_ITEM_H // 2)
            os88qemu.pace(m, 0.2)
            m.hmp("mouse_button 0")
            os88qemu.pace(m, 0.5)
            check(rseg(w, "dm_chan", 3)[2] == 3, "[vga] Channel > CD switches slot 2 to ch 3")

            # Toggle Compact ('c') -> 194x46, then back -> 194x120
            m.key("c")
            os88qemu.pace(m, 0.8)
            mo.to(30, 260)
            os88qemu.pace(m, 0.4)
            w = win(True)
            check(w is not None and w.h == exp_comp_h,
                  f"[vga] Compact height {exp_comp_h} (got {w.h if w else None})")
            save_shot(inst.sock, tmp, sname("compact"), wbox(w), zoom=2, scr_h=scr[1])

            m.key("c")
            os88qemu.pace(m, 0.8)
            mo.to(30, 260)
            os88qemu.pace(m, 0.4)
            w = win(True)
            check(w is not None and w.h == exp_full_h,
                  f"[vga] Full height restored {exp_full_h} (got {w.h if w else None})")

            # Zero idle redraws over 2 guest seconds (and Wave stays live across dm_tick)
            im1 = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
            os88qemu.pace(m, 2.5)
            im2 = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
            check(ImageChops.difference(im1, im2).getbbox() is None,
                  "[vga] zero idle redraws over 2.5 guest seconds")
            check(rseg(w, "dm_lvl", 3)[1] >= 60,
                  f"[vga] Wave level stays retained across dm_tick ({rseg(w, 'dm_lvl', 3)[1]}%)")

            save_shot(inst.sock, tmp, sname("desktop"), box=None, zoom=1)

            # Click [Mixer ^] button (x = w.x + 1 + 146, y = w.y + 84) -> launches MIXER.O88
            mo.click(w.x + 1 + 146, w.y + 84)
            os88qemu.acted(m, lambda: win(False) is not None, secs=15, what="full MIXER.O88")
            full_w = win(False)
            check(full_w is not None and not (full_w.flags & geom.WF_DESK),
                  "[vga] [Mixer ^] launched full MIXER.O88 window")
            if full_w is not None:
                cx, cy = geom.close_xy(full_w.x, full_w.y)
                mo.click(cx, cy)
                os88qemu.acted(m, lambda: win(False) is None, secs=10, what="full MIXER.O88 closed")
        elif mode == "ega":
            m.key("m")
            os88qemu.pace(m, 0.5)
            check((rseg(w, "KAP", 1)[0] & 2) != 0 and rseg(w, "dm_lvl", 1)[0] == 0,
                  "[ega] Mute sets DMF_MUTED and Master = 0%")
            m.key("m")
            os88qemu.pace(m, 0.5)
            check((rseg(w, "KAP", 1)[0] & 2) == 0 and rseg(w, "dm_lvl", 1)[0] > 0,
                  "[ega] Unmute restores Master")
        elif mode == "cga":
            # Toggle [M] button on Compact CGA bar (x = w.x + 1 + 55, y = w.y + 13)
            mo.click(w.x + 1 + 55, w.y + 13)
            os88qemu.pace(m, 0.5)
            check((rseg(w, "KAP", 1)[0] & 2) != 0 and rseg(w, "dm_lvl", 1)[0] == 0,
                  "[cga] [M] button mutes Master")
            mo.click(w.x + 1 + 55, w.y + 13)
            os88qemu.pace(m, 0.5)
            check((rseg(w, "KAP", 1)[0] & 2) == 0, "[cga] [M] button unmutes Master")

        # Wait for stik_save (36-tick beat) to flush DESKMIX.DAT, then parse it
        os88qemu.pace(m, 3.0)
        m.quit()
        dat = os.path.join(tmp, "DESKMIX.DAT")
        r = subprocess.run(["mcopy", "-o", "-i", img, "::/SYSTEM/APPDATA/DESKMIX.DAT", dat],
                           env=env, capture_output=True)
        check(r.returncode == 0 and os.path.exists(dat),
              f"[{mode}] SYSTEM\\APPDATA\\DESKMIX.DAT saved to boot volume")
        if os.path.exists(dat):
            raw_dat = open(dat, "rb").read()
            pay = raw_dat[os88stik.STIK_HDR_SIZE:]
            pay = pay + bytes(os88stik.DESKMIX_PAYLEN - len(pay))
            parsed = os88stik.parse_deskmix(pay)
            check(not parsed["muted"] and (mode != "vga" or (parsed["ch3"] == 3 and not parsed["compact"])),
                  f"[{mode}] saved state parses cleanly: {parsed}")
    finally:
        inst.close()
        shutil.rmtree(tmp, ignore_errors=True)

    # On VGA, also capture the unavailable (NO SOUND MIXER) state without SOUND.DRV
    if mode == "vga":
        tmp2 = tempfile.mkdtemp(prefix="dm_nomix.")
        img2 = os.path.join(tmp2, "os8088.img")
        shutil.copyfile(src_img, img2)
        subprocess.run(["mcopy", "-o", "-i", img2, os.path.join(ROOT, "build", "deskmix.o88"),
                        "::/STIKAPPS/DESKMIX.O88"], check=True, env=env)
        lnk2 = os.path.join(tmp2, "DESKMIX.LNK")
        subprocess.run(["python3", "tools/os88lnk.py", lnk2, r"STIKAPPS\DESKMIX.O88"], check=True)
        subprocess.run(["mcopy", "-o", "-i", img2, lnk2, "::/AUTOSTRT/DESKMIX.LNK"], check=True, env=env)
        inst2 = os88qemu.make_test("NOCARD=1", "TESTIMG=" + img2, copy=False)
        try:
            TW.SOCK = inst2.sock
            m2 = TW.Qemu(inst2.sock)
            mo2 = os88qemu.Mouse(m2, S, m2.hmp)
            os88qemu.acted(
                m2,
                lambda: any(o.title == TITLE and (o.flags & geom.WF_DESK) for o in geom.windows(m2, S)),
                secs=40, what="Mixer widget (no sound)",
            )
            os88qemu.pace(m2, 1.0)
            mo2.to(30, 260)
            os88qemu.pace(m2, 0.5)
            w2 = [o for o in geom.windows(m2, S) if o.title == TITLE and (o.flags & geom.WF_DESK)][0]
            w2_seg = TW.u16(m2.read(S("wm_wins") + w2.i * dispcp.WIN_SIZE + geom.W_SEG, 2))
            mask2 = struct.unpack("<H", m2.readseg(w2_seg, syms["dm_mask"], 2))[0]
            check(mask2 == 0, "[vga-nomixer] dm_mask == 0 without SOUND.DRV")
            if shots_dir:
                box2 = (w2.x - 8, max(0, w2.y - 8), w2.x + w2.w + 8, w2.y + w2.h + 8)
                save_shot(inst2.sock, tmp2, os.path.join(shots_dir, "vga-nomixer.png"), box2, zoom=2, scr_h=480)
            m2.quit()
        finally:
            inst2.close()
            shutil.rmtree(tmp2, ignore_errors=True)


def run_wire(shots_dir, wpk=False):
    """End-to-end Wire download of DESKMIX.O88 / DESKMIX.WPK -> C:\\STIKAPPS\\ + Sticky Apps menu."""
    tag = "wirewpk" if wpk else "wire"
    hd_src = os.path.join(ROOT, "build", "wireshort.img")
    dat_src = os.path.join(ROOT, "build", "thewiredata.img")
    if not os.path.exists(hd_src) or not os.path.exists(dat_src):
        sys.exit("deskmix wire: run `make wireshorttest` first")

    tmp = tempfile.mkdtemp(prefix="dm_wire.")
    hd = os.path.join(tmp, "hd.img")
    dat = os.path.join(tmp, "b.img")
    blank = os.path.join(tmp, "a.img")
    shutil.copyfile(hd_src, hd)
    shutil.copyfile(dat_src, dat)
    open(blank, "wb").write(bytes(1440 * 1024))
    if wpk:
        lba = struct.unpack_from("<I", open(hd, "rb").read(512), 446 + 8)[0]
        subprocess.run(["mmd", "-i", f"{hd}@@{lba * 512}", "::/MEDIA"], check=True,
                       env=dict(os.environ, MTOOLS_SKIP_CHECK="1"))

    dm_bytes = open(os.path.join(ROOT, "build", "deskmix.o88"), "rb").read()
    pkgdir = os.path.join(tmp, "pkg")
    os.makedirs(pkgdir)
    open(os.path.join(pkgdir, "deskmix.o88"), "wb").write(dm_bytes)
    entry = {"stem": "DESKMIX", "title": "Mixer", "kind": 2, "tier": 0,
             "files": ["deskmix.o88"],
             "description": "Compact desktop hardware mixer Sticky App."}
    served = {"/wire/pkg/DESKMIX.O88": dm_bytes}
    if wpk:
        wpk_bytes = open(os.path.join(ROOT, "build", "DESKMIX.WPK"), "rb").read()
        open(os.path.join(pkgdir, "DESKMIX.WPK"), "wb").write(wpk_bytes)
        entry = dict(entry, archive={"file": "DESKMIX.WPK"})
        del entry["files"]
        served = {"/wire/pkg/DESKMIX.WPK": wpk_bytes}

    fixture = {"date": "20261217", "entries": [entry]}
    cat = os88wire.pack(json.loads(json.dumps(fixture)), pkgdir, os.path.join(tmp, "nopic"))
    srv = TW.Server(dict(served, **{"/wire/catalog.bin": bytes(cat)}))
    srv.start()

    off = TW.bss_offsets()
    img_size = struct.unpack_from("<H", open(os.path.join(ROOT, "build", "thewire.bin"), "rb").read(), 8)[0]
    inst = os88qemu.make_test("ETHER=1", "SB16=1", "TESTIMG=" + blank, "TESTAPPS=" + dat, "TESTHD=" + hd)
    try:
        TW.SOCK = inst.sock
        m = TW.Qemu(inst.sock)
        mo = TW.Mouse()
        S = TW.S
        u16 = TW.u16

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
              f"[{tag}] catalog loaded with Mixer")
        if shots_dir and not wpk:
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-1-catalog.png"), zoom=1)

        ox, oy = w("wr_ox"), w("wr_oy")
        mo.click(ox + 40, oy + 19 + 8)
        os88qemu.acted(m, lambda: w("wr_sel") == 0, secs=4, what="[wr_sel] = 0")
        os88qemu.pace(m, 0.4)
        rb = struct.unpack_from("<4h", b("wr_rb", 8), 0)
        mo.click((rb[0] + rb[2]) // 2, (rb[1] + rb[3]) // 2)

        def chooser_slot():
            ptr = u16(m.read(S("fdlg_win"), 2))
            if ptr in (0, 0xFFFF):
                return None
            return (ptr + (geom.KERNEL_SEG << 4) - S("wm_wins")) // dispcp.WIN_SIZE

        os88qemu.acted(m, lambda: chooser_slot() is not None, secs=10, what="Save dialog")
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
        os88qemu.acted(m, lambda: len(srv.asked) > nasked, secs=15, what="DESKMIX requested")

        os88qemu.acted(m, lambda: b("wr_job")[0] == 0 and b("wr_state")[0] in (TW.WS_DONE, TW.WS_FAIL),
                       secs=25, what="Add to Disk finished")
        check(b("wr_state")[0] == TW.WS_DONE, f"[{tag}] DESKMIX download succeeded")
        check(b("wr_isstik")[0] == 1, f"[{tag}] The Wire detected OS88_F_STIK (wr_isstik == 1)")

        os88qemu.pace(m, 3.0)
        check(len(dispcp.win_list(m, S)) == len(wins0) + 1,
              f"[{tag}] no desktop shortcut prompt opened for Sticky App")

        w_wire = [o for o in geom.windows(m, S) if o.i == ww][0]
        cx, cy = geom.close_xy(w_wire.x, w_wire.y)
        mo.click(cx, cy)
        os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) == len(wins0),
                       secs=10, what="The Wire closed")
        os88qemu.pace(m, 0.6)

        mo_q = os88qemu.Mouse(m, S, m.hmp)
        mo_q.to(205, 5)
        m.hmp("mouse_button 1")
        os88qemu.pace(m, 1.5)
        if shots_dir and not wpk:
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-2-stikmenu.png"), zoom=1)
        mo_q.to(240, 68)
        os88qemu.pace(m, 0.3)
        m.hmp("mouse_button 0")
        os88qemu.acted(m, lambda: any(o.title == TITLE and (o.flags & geom.WF_DESK) for o in geom.windows(m, S)),
                       secs=15, what="Mixer launched from Sticky Apps menu")
        dm_w = [o for o in geom.windows(m, S) if o.title == TITLE and (o.flags & geom.WF_DESK)]
        check(bool(dm_w), f"[{tag}] Locator's Sticky Apps menu listed and launched Mixer!")
        if shots_dir and not wpk and dm_w:
            os88qemu.pace(m, 0.8)
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-3-launched.png"), zoom=1)
        m.quit()

        env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
        mbr = open(hd, "rb").read(512)
        lba = struct.unpack_from("<I", mbr, 446 + 8)[0]
        out_f = os.path.join(tmp, "GOT.O88")
        r = subprocess.run(["mcopy", "-o", "-i", f"{hd}@@{lba * 512}",
                            "::/STIKAPPS/DESKMIX.O88", out_f],
                           env=env, capture_output=True)
        check(r.returncode == 0 and os.path.exists(out_f) and open(out_f, "rb").read() == dm_bytes,
              f"[{tag}] C:\\STIKAPPS\\DESKMIX.O88 matches built package byte for byte")
    finally:
        inst.close()
        shutil.rmtree(tmp, ignore_errors=True)


def prep_marty_360(tmp):
    img = os.path.join(tmp, "mixer360.img")
    shutil.copyfile(os.path.join(ROOT, "build", "mixer360.img"), img)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    subprocess.run(["mmd", "-i", img, "::/STIKAPPS"], check=True, env=env)
    subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "deskmix.o88"),
                    "::/STIKAPPS/DESKMIX.O88"], check=True, env=env)
    return img


def run_herc(shots_dir):
    """MartyPC Hercules 720x348 1bpp + Sound Blaster check for Mixer."""
    import os88marty
    import os88ui

    syms, _ = deskmix_symbols()
    tmp = tempfile.mkdtemp(prefix="dm_herc.")
    img = prep_marty_360(tmp)
    try:
        with os88ui.boot(img, machine="os8088_5150_herc_sb_gla", quick=True) as ui:
            m = ui.m
            w = ui.path("A:/STIKAPPS/DESKMIX.O88")
            for o in list(ui.windows()):
                if o.i != w.i and o.visible:
                    ui.close(o)
            os88marty.guest_sleep(m, 1.5)
            ui.mo.to(40, 260)
            os88marty.guest_sleep(m, 1.0)
            w = [o for o in ui.windows() if o.title == TITLE and (o.flags & geom.WF_DESK)]
            w = w[0] if w else None
            if not check(w is not None and (w.flags & geom.WF_DESK),
                         "[herc] Mixer opens as WF_DESK widget"):
                return
            check(w.w == 194 and w.h == 101,
                  f"[herc] Mixer MID 1bpp opened 194x101 (got {w.w}x{w.h})")
            w_seg = struct.unpack("<H", m.read(ui._S("wm_wins") + w.i * geom.WIN_SIZE + geom.W_SEG, 2))[0]
            mask = struct.unpack("<H", m.read((w_seg << 4) + syms["dm_mask"], 2))[0]
            check(mask != 0, f"[herc] Sound Blaster mixer detected (mask=0x{mask:04x})")
            ui.widget_activate(w)
            ui.still()
            before = m.read((w_seg << 4) + syms["dm_lvl"], 1)[0]
            ui.press("ArrowRight")
            after = m.read((w_seg << 4) + syms["dm_lvl"], 1)[0]
            check(after == min(100, before + 5), f"[herc] Right arrow stepped Master {before}% -> {after}%")
            ui.press("KeyM")
            check(m.read((w_seg << 4) + syms["dm_lvl"], 1)[0] == 0, "[herc] KeyM muted Master")
            ui.press("KeyM")
            check(m.read((w_seg << 4) + syms["dm_lvl"], 1)[0] == after, "[herc] KeyM unmuted Master")
            ui.mo.to(40, 260)
            os88marty.guest_sleep(m, 0.8)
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
                    os.path.join(shots_dir, "herc-full.png"))
                im.save(os.path.join(shots_dir, "herc-desktop.png"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_perf():
    """Measure exact 4.77 MHz XT cycles/ms on MartyPC across VGA, Hercules, CGA."""
    import os88marty
    import os88ui

    syms, raw = deskmix_symbols()
    onkey_off = syms["dm_onkey"]
    onkey_end = syms["dm_cur_slot"] - 1
    pcard_off = syms["dm_pcard"]
    pcard_end = syms["dm_compose_slab"] - 1
    tick_off = syms["dm_tick"]
    tick_end = syms["dm_poll_ah.idle"]  # dm_tick falls into dm_poll, dm_poll_ah
    while tick_end < len(raw) and raw[tick_end] != 0xC3:
        tick_end += 1
    assert raw[onkey_end] == 0xC3, f"dm_onkey end 0x{raw[onkey_end]:02x} != 0xC3"
    assert raw[pcard_end] == 0xC3, f"dm_pcard end 0x{raw[pcard_end]:02x} != 0xC3"
    assert raw[tick_end] == 0xC3, f"dm_tick end 0x{raw[tick_end]:02x} != 0xC3"

    # Also resolve kernel OSAPI_GFX_BLITP / OSAPI_GFX_BLIT1 to verify 0 idle blits
    api_src = open(os.path.join(ROOT, "apps", "os88api.inc")).read()
    blitp = 0x600 + int(re.search(r"^%define OSAPI_GFX_BLITP\s+KERNEL_SEG:0x([0-9A-Fa-f]+)", api_src, re.M).group(1), 16)
    blit1 = 0x600 + int(re.search(r"^%define OSAPI_GFX_BLIT1\s+KERNEL_SEG:0x([0-9A-Fa-f]+)", api_src, re.M).group(1), 16)

    def pair_ms(hits, a_addr, b_addr):
        out = []
        a_cyc = None
        for h in hits:
            if h["addr"] == a_addr:
                a_cyc = h["cycles"]
            elif h["addr"] == b_addr and a_cyc is not None:
                cyc = h["cycles"] - a_cyc
                out.append((cyc, cyc * 1000.0 / HZ))
                a_cyc = None
        return out

    machines = [
        ("vga", "os8088_xt_vga_sb", "VGA TALL 4bpp (192x104)"),
        ("herc", "os8088_5150_herc_sb_gla", "Hercules MID 1bpp (192x87)"),
        ("cga", "os8088_5150_sb_gla", "CGA COMPACT 1bpp (192x27)"),
    ]
    results = {}
    for leg, mach, desc in machines:
        tmp = tempfile.mkdtemp(prefix=f"dm_perf_{leg}.")
        img = prep_marty_360(tmp)
        try:
            with os88ui.boot(img, machine=mach, quick=True) as ui:
                m = ui.m
                w = ui.path("A:/STIKAPPS/DESKMIX.O88")
                disk_w = [o for o in ui.windows() if o.i != w.i and o.visible]
                os88marty.guest_sleep(m, 1.5)
                w = [o for o in ui.windows() if o.title == TITLE and (o.flags & geom.WF_DESK)][0]
                w_seg = struct.unpack("<H", m.read(ui._S("wm_wins") + w.i * geom.WIN_SIZE + geom.W_SEG, 2))[0]
                base = w_seg << 4
                a_onkey = base + onkey_off
                a_onkey_ret = base + onkey_end
                a_pcard = base + pcard_off
                a_pcard_ret = base + pcard_end
                a_tick = base + tick_off
                a_tick_ret = base + tick_end
                addrs = [a_onkey, a_onkey_ret, a_pcard, a_pcard_ret,
                         a_tick, a_tick_ret, blitp, blit1]

                dw0 = (disk_w[0].x, disk_w[0].y) if disk_w else None
                for o in disk_w:
                    if leg != "cga":
                        ui.close(o)
                if leg == "cga" and disk_w:
                    ui.move_window(disk_w[0], 4, 24)
                os88marty.guest_sleep(m, 0.8)

                ui.widget_activate(w)
                ui.still()

                # 1. Slider step reaction + render (ArrowRight)
                with os88marty.bp_trace(m, *addrs, log=True) as tr:
                    m.key("ArrowRight")
                    tr.until(lambda: any(h["addr"] == a_onkey_ret for h in tr.hits),
                             "dm_onkey_ret", limit=15.0)
                    os88marty.guest_sleep(m, 0.2)
                step_key = pair_ms(tr.hits, a_onkey, a_onkey_ret)
                step_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                step_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))

                # 2. Mute toggle reaction + render (KeyM)
                with os88marty.bp_trace(m, *addrs, log=True) as tr:
                    m.key("KeyM")
                    tr.until(lambda: any(h["addr"] == a_onkey_ret for h in tr.hits),
                             "dm_onkey_ret", limit=15.0)
                    os88marty.guest_sleep(m, 0.2)
                mute_key = pair_ms(tr.hits, a_onkey, a_onkey_ret)
                mute_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                mute_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                ui.press("KeyM")

                # 3. Idle tick (0 blits)
                with os88marty.bp_trace(m, *addrs, log=True) as tr:
                    tr.until(lambda: any(h["addr"] == a_tick_ret for h in tr.hits),
                             "dm_tick_ret", limit=10.0)
                idle_tick = pair_ms(tr.hits, a_tick, a_tick_ret)
                idle_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                check(idle_blits == 0, f"[{leg}] idle dm_tick makes 0 blits (got {idle_blits})")

                # 4. Full card paint (toggle Compact 'c' on VGA/Herc; uncover for CGA)
                if leg in ("vga", "herc"):
                    with os88marty.bp_trace(m, *addrs, log=True) as tr:
                        m.key("KeyC")
                        tr.until(lambda: any(h["addr"] == a_pcard_ret for h in tr.hits),
                                 "dm_pcard_ret (compact)", limit=15.0)
                        os88marty.guest_sleep(m, 0.3)
                    comp_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                    comp_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                    with os88marty.bp_trace(m, *addrs, log=True) as tr:
                        m.key("KeyC")
                        tr.until(lambda: any(h["addr"] == a_pcard_ret for h in tr.hits),
                                 "dm_pcard_ret (full)", limit=15.0)
                        os88marty.guest_sleep(m, 0.3)
                    full_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                    full_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                else:
                    if disk_w:
                        dw = disk_w[0]
                        ui.move_window(dw, *dw0)
                        ui.still()
                        cx, cy = geom.close_xy(dw.x, dw.y)
                        with os88marty.bp_trace(m, *addrs, log=True) as tr:
                            ui.mo.click(cx, cy, settle=0)
                            tr.until(lambda: any(h["addr"] == a_pcard_ret for h in tr.hits),
                                     "dm_pcard_ret (cga uncover)", limit=15.0)
                            os88marty.guest_sleep(m, 0.3)
                        full_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                        full_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                    else:
                        full_draw, full_blits = [], 0
                    comp_draw, comp_blits = full_draw, full_blits

                results[leg] = {
                    "desc": desc,
                    "step_key": step_key, "step_draw": step_draw, "step_blits": step_blits,
                    "mute_key": mute_key, "mute_draw": mute_draw, "mute_blits": mute_blits,
                    "full_draw": full_draw, "full_blits": full_blits,
                    "comp_draw": comp_draw, "comp_blits": comp_blits,
                    "idle_tick": idle_tick, "idle_blits": idle_blits,
                }
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    print("\n=== MartyPC 4.77 MHz XT Performance Summary ===")
    print(json.dumps(results, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", default="vga",
                    choices=("vga", "wire", "wirewpk", "ega", "cga", "herc", "perf"))
    ap.add_argument("--shots", help="save screenshots to DIR")
    a = ap.parse_args()
    if a.leg in ("vga", "ega", "cga"):
        run_qemu_video(a.leg, a.shots)
    elif a.leg in ("wire", "wirewpk"):
        run_wire(a.shots, wpk=a.leg == "wirewpk")
    elif a.leg == "herc":
        run_herc(a.shots)
    elif a.leg == "perf":
        run_perf()
    print("deskmix[%s]: %s" % (a.leg, "PASS" if not fails else "FAIL (%d): %s" % (len(fails), fails)))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
