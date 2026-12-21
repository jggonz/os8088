#!/usr/bin/env python3
"""SPEC.md 110.18 & 92.17.3: Desk CD Sticky App & Wire installation.

    make deskcd deskcd-wpk cdromtest wireshorttest build/os8088-360.img
    python3 tests/deskcd.py [--leg vga|wire|wirewpk|ega|cga|herc|perf] [--shots DIR]

Legs:
  vga     (default) QEMU VGA 640x480:
          - cdromsim.img + cdfix.iso: Desk CD opens as WF_DESK (178x120),
            reads TRK 02/04 TOC (CPS_AUDIO), Repeat toggle ('r'), Options >
            Amber LCD toggle, Compact toggle ('c' -> 178x74 -> 178x120), 'o'
            launches full CDRack, zero idle redraws over 2.5s, Play click ->
            honest NO CD AUDIO (CPS_NOAUD), saved DESKCD.DAT;
          - cdromtest.img + cdfix.iso: DATA DISC (CPS_DATA);
          - cdromtest.img (empty drive): NO DISC (CPS_NODISC);
          - os8088.img (no CDROM.DRV): NO CD DRIVER (CPS_NODRV).
  wire    QEMU hard-disk boot (build/wireshort.img + local HTTP Wire server):
          DESKCD.O88 downloads to C:\\STIKAPPS\\DESKCD.O88, skips shortcut
          prompt (wr_isstik == 1), launches from Locator's Sticky Apps menu.
  wirewpk Same via DESKCD.WPK (--home STIKAPPS) with C:\\MEDIA active.
  ega     QEMU EGA 640x350 (BUILD=build-ega VIDEO=ega): MID 4bpp (178x104).
  cga     QEMU CGA 640x200 (BUILD=build-cga VIDEO=cga): COMPACT 1bpp (178x70).
  herc    MartyPC Hercules 720x348 1bpp: MID 1bpp (178x104), NO CD DRIVER,
          Repeat & Compact toggles.
  perf    MartyPC 4.77 MHz XT cycle benchmarks across VGA, Hercules, CGA:
          Repeat toggle, idle tick, a seconds-only tick (dk_secs poked) and
          the Full / Compact card paint.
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

TITLE = "Desk CD"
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


def deskcd_symbols():
    """Assemble apps/deskcd/deskcd.asm into a temp dir and return (syms, bytes)."""
    tmp = tempfile.mkdtemp(prefix="dksym.")
    try:
        subprocess.run(
            [sys.executable, os.path.join(ROOT, "tools", "os88dkart.py"),
             "--out", os.path.join(tmp, "dkart.inc")],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        mpath = os.path.join(tmp, "dk.map")
        bpath = os.path.join(tmp, "dk.bin")
        nasm = os.environ.get("NASM", "nasm").split()[0]
        subprocess.run(
            [nasm, "-f", "bin", "-w+error", "-I", "apps/",
             "-I", "drivers/cdrom/", "-I", "apps/deskcd/", "-I", tmp + "/",
             "--before", f"[map symbols {mpath}]",
             "-o", bpath, os.path.join(ROOT, "apps", "deskcd", "deskcd.asm")],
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


def stage_deskcd_img(src_img, tmp, tag, with_cdsim=False):
    img = os.path.join(tmp, f"{tag}.img")
    b_img = os.path.join(tmp, f"{tag}_b.img")
    shutil.copyfile(src_img, img)
    shutil.copyfile(os.path.join(ROOT, "build", "apps.img"), b_img)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    for d in ("::/STIKAPPS", "::/AUTOSTRT"):
        subprocess.run(["mmd", "-D", "s", "-i", img, d], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if with_cdsim:
        subprocess.run(["mattrib", "-r", "-s", "-h", "-i", img, "::/SYSTEM.CFG", "::/CDROM.DRV"],
                       env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "cdcfg", "system.cfg"),
                        "::/SYSTEM.CFG"], check=True, env=env)
        subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "cdromsim", "CDROM.DRV"),
                        "::/CDROM.DRV"], check=True, env=env)
    subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "deskcd.o88"),
                    "::/STIKAPPS/DESKCD.O88"], check=True, env=env)
    lnk = os.path.join(tmp, "DESKCD.LNK")
    subprocess.run(["python3", "tools/os88lnk.py", lnk, r"STIKAPPS\DESKCD.O88"], check=True)
    subprocess.run(["mcopy", "-o", "-i", img, lnk, "::/AUTOSTRT/DESKCD.LNK"], check=True, env=env)
    return img, b_img


def launch_cd_qemu(tmp, img, b_img, iso=None, empty_cd=False):
    extra = []
    if iso:
        extra = ["-drive", f"file={iso},format=raw,if=ide,index=2,media=cdrom"]
    elif empty_cd:
        extra = ["-drive", "if=ide,index=2,media=cdrom"]
    return os88qemu.make_test("SB16=1", "TESTIMG=" + img, "TESTAPPS=" + b_img,
                              copy=False, extra=extra)


def run_qemu_video(mode, shots_dir):
    iso = os.path.join(ROOT, "build", "cdfix.iso")
    if mode == "vga":
        bdir, scr = "build", (640, 480)
        src_img = os.path.join(ROOT, "build", "cdromsim.img")
        with_cdsim = False
        exp_full_h, exp_comp_h = 120, 74
    elif mode == "ega":
        bdir, scr = "build-ega", (640, 350)
        src_img = os.path.join(ROOT, "build-ega", "os8088.img")
        with_cdsim = True
        exp_full_h, exp_comp_h = 104, 70
    elif mode == "cga":
        bdir, scr = "build-cga", (640, 200)
        src_img = os.path.join(ROOT, "build-cga", "os8088.img")
        with_cdsim = True
        exp_full_h, exp_comp_h = 70, 70
    else:
        raise SystemExit("unknown video mode " + mode)

    if not os.path.exists(src_img):
        sys.exit(f"deskcd: {src_img} missing")

    syms, _ = deskcd_symbols()
    S = load_sym(mode, bdir)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    tmp = tempfile.mkdtemp(prefix=f"dk_{mode}.")
    try:
        img, b_img = stage_deskcd_img(src_img, tmp, mode, with_cdsim=with_cdsim)
        inst = launch_cd_qemu(tmp, img, b_img, iso=iso)
        try:
            TW.SOCK = inst.sock
            m = TW.Qemu(inst.sock)
            mo = os88qemu.Mouse(m, S, m.hmp)

            def win(title=TITLE, desk=True):
                for o in geom.windows(m, S):
                    if o.title == title and bool(o.flags & geom.WF_DESK) == desk:
                        return o
                return None

            def wseg(ww):
                return TW.u16(m.read(S("wm_wins") + ww.i * dispcp.WIN_SIZE + geom.W_SEG, 2))

            def rseg(ww, name, n=1):
                return m.readseg(wseg(ww), syms[name], n)

            def sname(tag):
                return os.path.join(shots_dir, f"{mode}-{tag}.png") if shots_dir else None

            def wbox(ww, pad=8):
                return (ww.x - pad, max(0, ww.y - pad), ww.x + ww.w + pad, ww.y + ww.h + pad)

            os88qemu.acted(m, lambda: win() is not None, secs=40, what="Desk CD widget")
            os88qemu.pace(m, 1.5)
            mo.to(30, min(scr[1] - 20, 260))
            os88qemu.pace(m, 0.8)

            w = win()
            if not check(w is not None and (w.flags & geom.WF_DESK),
                         f"[{mode}] Desk CD opens as WF_DESK widget"):
                return
            check(w.w == 178 and w.h == exp_full_h,
                  f"[{mode}] initial size 178x{exp_full_h} (got {w.w}x{w.h})")
            st = rseg(w, "dk_state", 1)[0]
            sel = rseg(w, "dk_sel", 1)[0]
            last = rseg(w, "dk_last", 1)[0]
            check(st == 3 and sel == 2 and last == 4,
                  f"[{mode}] CPS_AUDIO TRK 02/04 detected (state={st}, sel={sel}/{last})")

            if mode == "vga":
                save_shot(inst.sock, tmp, sname("audio"), wbox(w), zoom=2, scr_h=scr[1])
            elif mode == "ega":
                save_shot(inst.sock, tmp, sname("full"), wbox(w), zoom=2, scr_h=scr[1])
            else:
                save_shot(inst.sock, tmp, sname("compact"), wbox(w), zoom=2, scr_h=scr[1])

            # Activate widget
            mo.click(w.x + 16, w.y + 3)
            os88qemu.pace(m, 0.4)

            if mode == "vga":
                # Repeat toggle ('r')
                m.key("r")
                os88qemu.pace(m, 0.4)
                check((rseg(w, "KAP", 1)[0] & 2) != 0, "[vga] 'r' enables Repeat (DKF_REPEAT)")

                # Options > Amber LCD via live menu_bar lookup (item 1)
                opt_x = None
                for cell in range(8):
                    ent = m.read(S("menu_bar") + cell * geom.MB_ENTSZ, geom.MB_ENTSZ)
                    tp, tseg = TW.u16(ent, geom.MB_TITLE), TW.u16(ent, geom.MB_SEG)
                    if not tp:
                        continue
                    name = m.read(((tseg or geom.KERNEL_SEG) << 4) + tp, 16).split(b"\0")[0]
                    if name == b"Options":
                        xl, xr = struct.unpack_from("<HH", ent, geom.MB_XL)
                        opt_x = (xl + xr) // 2
                        break
                assert opt_x is not None, "Options menu cell not found"
                mo.to(opt_x, geom.MBAR_H // 2)
                m.hmp("mouse_button 1")
                os88qemu.pace(m, 0.3)
                mo.to(opt_x, geom.MBAR_H + geom.MENU_ITEM_H + geom.MENU_ITEM_H // 2)
                os88qemu.pace(m, 0.2)
                m.hmp("mouse_button 0")
                os88qemu.pace(m, 0.5)
                check((rseg(w, "KAP", 1)[0] & 4) != 0, "[vga] Options > Amber LCD enables DKF_AMBER")
                mo.to(30, 260)
                os88qemu.pace(m, 0.3)
                save_shot(inst.sock, tmp, sname("amber"), wbox(w), zoom=2, scr_h=scr[1])

                # Full desktop screenshot (shows green/amber menu & audio TOC)
                save_shot(inst.sock, tmp, sname("desktop"), box=None, zoom=1)

                # Switch back to Green LCD for compact check later
                mo.to(opt_x, geom.MBAR_H // 2)
                m.hmp("mouse_button 1")
                os88qemu.pace(m, 0.3)
                mo.to(opt_x, geom.MBAR_H + geom.MENU_ITEM_H + geom.MENU_ITEM_H // 2)
                os88qemu.pace(m, 0.2)
                m.hmp("mouse_button 0")
                os88qemu.pace(m, 0.4)

                # Toggle Compact ('c') -> 178x74, then back -> 178x120
                m.key("c")
                os88qemu.pace(m, 0.8)
                mo.to(30, 260)
                os88qemu.pace(m, 0.4)
                w = win()
                check(w is not None and w.h == exp_comp_h,
                      f"[vga] Compact height {exp_comp_h} (got {w.h if w else None})")
                save_shot(inst.sock, tmp, sname("compact"), wbox(w), zoom=2, scr_h=scr[1])

                m.key("c")
                os88qemu.pace(m, 0.8)
                mo.to(30, 260)
                os88qemu.pace(m, 0.4)
                w = win()
                check(w is not None and w.h == exp_full_h,
                      f"[vga] Full height restored {exp_full_h} (got {w.h if w else None})")

                # Open full CDRack via 'o' -> launch CDRACK.O88 window, then close
                m.key("o")
                os88qemu.acted(m, lambda: win("CDRack", False) is not None, secs=15, what="CDRack")
                cr_w = win("CDRack", False)
                check(cr_w is not None and not (cr_w.flags & geom.WF_DESK),
                      "[vga] 'o' launched full CDRack window")
                if cr_w is not None:
                    cx, cy = geom.close_xy(cr_w.x, cr_w.y)
                    mo.click(cx, cy)
                    os88qemu.acted(m, lambda: win("CDRack", False) is None, secs=10, what="CDRack closed")

                # Re-activate Desk CD, let hover-leave settle, and verify 0 idle redraws over 2.5s
                mo.click(w.x + 16, w.y + 3)
                os88qemu.pace(m, 0.3)
                mo.to(30, 260)
                os88qemu.pace(m, 1.2)
                im1 = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
                os88qemu.pace(m, 2.5)
                im2 = save_shot(inst.sock, tmp, None, wbox(w, pad=0), zoom=1, scr_h=scr[1])
                bbox = ImageChops.difference(im1, im2).getbbox()
                check(bbox is None, f"[vga] zero idle redraws over 2.5 guest seconds (diff={bbox})")

                # Click Play button (B_PLAY at x = w.x+1+54, y = w.y+62) -> CPS_NOAUD
                mo.click(w.x + 1 + 54, w.y + 62)
                os88qemu.acted(m, lambda: rseg(w, "dk_state", 1)[0] == 4, secs=8, what="CPS_NOAUD")
                check(rseg(w, "dk_state", 1)[0] == 4,
                      "[vga] Play on QEMU ATAPI drive -> honest NO CD AUDIO (CPS_NOAUD)")
                mo.to(30, 260)
                os88qemu.pace(m, 0.3)
                save_shot(inst.sock, tmp, sname("noaudio"), wbox(w), zoom=2, scr_h=scr[1])
            elif mode == "ega":
                m.key("r")
                os88qemu.pace(m, 0.5)
                check((rseg(w, "KAP", 1)[0] & 2) != 0, "[ega] 'r' enables Repeat")
            elif mode == "cga":
                # Click [R] button (w.x+1+135, w.y+13)
                mo.click(w.x + 1 + 135, w.y + 13)
                os88qemu.pace(m, 0.5)
                check((rseg(w, "KAP", 1)[0] & 2) != 0, "[cga] [R] enables Repeat")
                mo.click(w.x + 1 + 159, w.y + 13)
                os88qemu.acted(m, lambda: win("CDRack", False) is not None, secs=15, what="CDRack")
                cr_w = win("CDRack", False)
                check(cr_w is not None, "[cga] [↗] button launches full CDRack")
                if cr_w is not None:
                    cx, cy = geom.close_xy(cr_w.x, cr_w.y)
                    mo.click(cx, cy)
                    os88qemu.acted(m, lambda: win("CDRack", False) is None, secs=10, what="CDRack closed")

            # Wait for stik_save flush and verify DESKCD.DAT in inst.a
            os88qemu.pace(m, 3.0)
            m.quit()
            inst.close()
            dat = os.path.join(tmp, "DESKCD.DAT")
            r = subprocess.run(["mcopy", "-o", "-i", inst.a, "::/SYSTEM/APPDATA/DESKCD.DAT", dat],
                               env=env, capture_output=True)
            check(r.returncode == 0 and os.path.exists(dat),
                  f"[{mode}] SYSTEM\\APPDATA\\DESKCD.DAT saved to boot volume")
            if os.path.exists(dat):
                raw_dat = open(dat, "rb").read()
                pay = raw_dat[os88stik.STIK_HDR_SIZE:]
                pay = pay + bytes(os88stik.DESKCD_PAYLEN - len(pay))
                parsed = os88stik.parse_deskcd(pay)
                check(parsed["repeat"] and not parsed["compact"],
                      f"[{mode}] saved state parses cleanly: {parsed}")
        finally:
            inst.close()

        # On VGA, also capture DATA DISC, NO DISC, and NO CD DRIVER degraded states
        if mode == "vga":
            degraded = [
                ("data", os.path.join(ROOT, "build", "cdromtest.img"), iso, False, 2, "DATA DISC"),
                ("nodisc", os.path.join(ROOT, "build", "cdromtest.img"), None, True, 1, "NO DISC"),
                ("nodrv", os.path.join(ROOT, "build", "os8088.img"), None, False, 0, "NO CD DRIVER"),
            ]
            for tag, s_img, d_iso, emp, want_st, desc in degraded:
                img_d, b_d = stage_deskcd_img(s_img, tmp, tag, with_cdsim=False)
                inst_d = launch_cd_qemu(tmp, img_d, b_d, iso=d_iso, empty_cd=emp)
                try:
                    TW.SOCK = inst_d.sock
                    md = TW.Qemu(inst_d.sock)
                    mod = os88qemu.Mouse(md, S, md.hmp)
                    os88qemu.acted(
                        md,
                        lambda: any(o.title == TITLE and (o.flags & geom.WF_DESK) for o in geom.windows(md, S)),
                        secs=40, what=f"Desk CD ({desc})",
                    )
                    os88qemu.pace(md, 1.5)
                    mod.to(30, 260)
                    os88qemu.pace(md, 0.5)
                    wd = [o for o in geom.windows(md, S) if o.title == TITLE and (o.flags & geom.WF_DESK)][0]
                    wd_seg = TW.u16(md.read(S("wm_wins") + wd.i * dispcp.WIN_SIZE + geom.W_SEG, 2))
                    got_st = md.readseg(wd_seg, syms["dk_state"], 1)[0]
                    check(got_st == want_st, f"[vga-{tag}] dk_state == {want_st} ({desc}, got {got_st})")
                    if shots_dir:
                        boxd = (wd.x - 8, max(0, wd.y - 8), wd.x + wd.w + 8, wd.y + wd.h + 8)
                        save_shot(inst_d.sock, tmp, os.path.join(shots_dir, f"vga-{tag}.png"),
                                  boxd, zoom=2, scr_h=480)
                    md.quit()
                finally:
                    inst_d.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_wire(shots_dir, wpk=False):
    """End-to-end Wire download of DESKCD.O88 / DESKCD.WPK -> C:\\STIKAPPS\\ + Sticky Apps menu."""
    tag = "wirewpk" if wpk else "wire"
    hd_src = os.path.join(ROOT, "build", "wireshort.img")
    dat_src = os.path.join(ROOT, "build", "thewiredata.img")
    if not os.path.exists(hd_src) or not os.path.exists(dat_src):
        sys.exit("deskcd wire: run `make wireshorttest` first")

    tmp = tempfile.mkdtemp(prefix="dk_wire.")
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

    dk_bytes = open(os.path.join(ROOT, "build", "deskcd.o88"), "rb").read()
    pkgdir = os.path.join(tmp, "pkg")
    os.makedirs(pkgdir)
    open(os.path.join(pkgdir, "deskcd.o88"), "wb").write(dk_bytes)
    entry = {"stem": "DESKCD", "title": "Desk CD", "kind": 2, "tier": 0,
             "files": ["deskcd.o88"],
             "description": "Mini CD audio remote Sticky App."}
    served = {"/wire/pkg/DESKCD.O88": dk_bytes}
    if wpk:
        wpk_bytes = open(os.path.join(ROOT, "build", "DESKCD.WPK"), "rb").read()
        open(os.path.join(pkgdir, "DESKCD.WPK"), "wb").write(wpk_bytes)
        entry = dict(entry, archive={"file": "DESKCD.WPK"})
        del entry["files"]
        served = {"/wire/pkg/DESKCD.WPK": wpk_bytes}

    fixture = {"date": "20261217", "entries": [entry]}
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
              f"[{tag}] catalog loaded with Desk CD")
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
        os88qemu.acted(m, lambda: len(srv.asked) > nasked, secs=15, what="DESKCD requested")

        os88qemu.acted(m, lambda: b("wr_job")[0] == 0 and b("wr_state")[0] in (TW.WS_DONE, TW.WS_FAIL),
                       secs=25, what="Add to Disk finished")
        check(b("wr_state")[0] == TW.WS_DONE, f"[{tag}] DESKCD download succeeded")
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
                       secs=15, what="Desk CD launched from Sticky Apps menu")
        dm_w = [o for o in geom.windows(m, S) if o.title == TITLE and (o.flags & geom.WF_DESK)]
        check(bool(dm_w), f"[{tag}] Locator's Sticky Apps menu listed and launched Desk CD!")
        if shots_dir and not wpk and dm_w:
            os88qemu.pace(m, 0.8)
            save_shot(inst.sock, tmp, os.path.join(shots_dir, "wire-3-launched.png"), zoom=1)
        m.quit()

        env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
        mbr = open(hd, "rb").read(512)
        lba = struct.unpack_from("<I", mbr, 446 + 8)[0]
        out_f = os.path.join(tmp, "GOT.O88")
        r = subprocess.run(["mcopy", "-o", "-i", f"{hd}@@{lba * 512}",
                            "::/STIKAPPS/DESKCD.O88", out_f],
                           env=env, capture_output=True)
        check(r.returncode == 0 and os.path.exists(out_f) and open(out_f, "rb").read() == dk_bytes,
              f"[{tag}] C:\\STIKAPPS\\DESKCD.O88 matches built package byte for byte")
    finally:
        inst.close()
        shutil.rmtree(tmp, ignore_errors=True)


def prep_marty_360(tmp):
    img = os.path.join(tmp, "os8088-360.img")
    shutil.copyfile(os.path.join(ROOT, "build", "os8088-360.img"), img)
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    subprocess.run(["mcopy", "-o", "-i", img, os.path.join(ROOT, "build", "deskcd.o88"),
                    "::/STIKAPPS/DESKCD.O88"], check=True, env=env)
    return img


def run_herc(shots_dir):
    """MartyPC Hercules 720x348 1bpp check for Desk CD."""
    import os88marty
    import os88ui

    syms, _ = deskcd_symbols()
    tmp = tempfile.mkdtemp(prefix="dk_herc.")
    img = prep_marty_360(tmp)
    try:
        with os88ui.boot(img, machine="os8088_5150_herc_sb_gla", quick=True) as ui:
            m = ui.m
            w = ui.path("A:/STIKAPPS/DESKCD.O88")
            for o in list(ui.windows()):
                if o.i != w.i and o.visible:
                    ui.close(o)
            os88marty.guest_sleep(m, 1.5)
            ui.mo.to(40, 260)
            os88marty.guest_sleep(m, 0.8)
            w = [o for o in ui.windows() if o.title == TITLE and (o.flags & geom.WF_DESK)]
            w = w[0] if w else None
            if not check(w is not None and (w.flags & geom.WF_DESK),
                         "[herc] Desk CD opens as WF_DESK widget"):
                return
            check(w.w == 178 and w.h == 104,
                  f"[herc] Desk CD MID 1bpp opened 178x104 (got {w.w}x{w.h})")
            w_seg = struct.unpack("<H", m.read(ui._S("wm_wins") + w.i * geom.WIN_SIZE + geom.W_SEG, 2))[0]
            st = m.read((w_seg << 4) + syms["dk_state"], 1)[0]
            check(st == 0, f"[herc] honest NO CD DRIVER on 8088 (dk_state={st})")
            ui.widget_activate(w)
            ui.still()
            ui.press("KeyR")
            check((m.read((w_seg << 4) + syms["KAP"], 1)[0] & 2) != 0,
                  "[herc] KeyR toggles Repeat on")
            ui.press("KeyC")
            w_c = [o for o in ui.windows() if o.title == TITLE and (o.flags & geom.WF_DESK)][0]
            check(w_c.h == 70, f"[herc] KeyC Compact height 70 (got {w_c.h})")
            ui.press("KeyC")
            w = [o for o in ui.windows() if o.title == TITLE and (o.flags & geom.WF_DESK)][0]
            check(w.h == 104, f"[herc] KeyC restores height 104 (got {w.h})")
            ui.mo.to(40, 260)
            os88marty.guest_sleep(m, 0.6)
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
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_perf():
    """Measure exact 4.77 MHz XT cycles/ms on MartyPC across VGA, Hercules, CGA."""
    import os88marty
    import os88ui

    syms, raw = deskcd_symbols()
    onkey_off = syms["dk_onkey"]
    onkey_end = syms["dk_toggle_compact"] - 1
    pcard_off = syms["dk_pcard"]
    pcard_end = syms["dk_compose_slab"] - 1
    tick_off = syms["dk_tick"]
    tick_end = syms["dk_snap"] - 1          # dk_tick's last ret; dk_snap follows
    assert raw[onkey_end] == 0xC3, f"dk_onkey end 0x{raw[onkey_end]:02x} != 0xC3"
    assert raw[pcard_end] == 0xC3, f"dk_pcard end 0x{raw[pcard_end]:02x} != 0xC3"
    assert raw[tick_end] == 0xC3, f"dk_tick end 0x{raw[tick_end]:02x} != 0xC3"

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
        ("vga", "os8088_xt_vga_sb", "VGA TALL 4bpp (176x104)"),
        ("herc", "os8088_5150_herc_sb_gla", "Hercules MID 1bpp (176x90)"),
        ("cga", "os8088_5150_sb_gla", "CGA COMPACT 1bpp (176x56)"),
    ]
    results = {}
    for leg, mach, desc in machines:
        tmp = tempfile.mkdtemp(prefix=f"dk_perf_{leg}.")
        img = prep_marty_360(tmp)
        try:
            with os88ui.boot(img, machine=mach, quick=True) as ui:
                m = ui.m
                w = ui.path("A:/STIKAPPS/DESKCD.O88")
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

                # 1. Repeat toggle reaction + incremental LCD / [R] redraw (KeyR)
                with os88marty.bp_trace(m, *addrs, log=True) as tr:
                    m.key("KeyR")
                    tr.until(lambda: any(h["addr"] == a_onkey_ret for h in tr.hits),
                             "dk_onkey_ret", limit=15.0)
                    os88marty.guest_sleep(m, 0.2)
                rep_key = pair_ms(tr.hits, a_onkey, a_onkey_ret)
                rep_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                rep_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))

                # 2. Idle tick (0 blits)
                with os88marty.bp_trace(m, *addrs, log=True) as tr:
                    tr.until(lambda: any(h["addr"] == a_tick_ret for h in tr.hits),
                             "dk_tick_ret", limit=10.0)
                idle_tick = pair_ms(tr.hits, a_tick, a_tick_ret)
                idle_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                check(idle_blits == 0, f"[{leg}] idle dk_tick makes 0 blits (got {idle_blits})")

                # 3. The seconds-only update a playing disc makes each beat:
                # with no CD driver every poll's dk_disc sets dk_secs = 0, so a
                # poked nonzero dk_secs is a seconds-only change, and dk_refresh
                # takes dk_draw_secs' MM:SS columns (the bar holds: width 0).
                def secs_done():
                    pr = [h["cycles"] for h in tr.hits if h["addr"] == a_pcard_ret]
                    return bool(pr) and any(h["addr"] == a_tick_ret and h["cycles"] > pr[0]
                                            for h in tr.hits)
                with os88marty.bp_trace(m, *addrs, log=True) as tr:
                    m.write(base + syms["dk_secs"], bytes([42, 0]))
                    tr.until(secs_done, "dk_tick_ret after the secs paint", limit=15.0)
                sec_tick = [max(pair_ms(tr.hits, a_tick, a_tick_ret))]
                sec_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                sec_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                check(len(sec_draw) == 1,
                      f"[{leg}] a seconds-only change paints once (got {len(sec_draw)})")

                # 4. Full / Compact card paint
                if leg in ("vga", "herc"):
                    with os88marty.bp_trace(m, *addrs, log=True) as tr:
                        m.key("KeyC")
                        tr.until(lambda: any(h["addr"] == a_pcard_ret for h in tr.hits),
                                 "dk_pcard_ret (compact)", limit=15.0)
                        os88marty.guest_sleep(m, 0.3)
                    comp_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                    comp_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                    with os88marty.bp_trace(m, *addrs, log=True) as tr:
                        m.key("KeyC")
                        tr.until(lambda: any(h["addr"] == a_pcard_ret for h in tr.hits),
                                 "dk_pcard_ret (full)", limit=15.0)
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
                                     "dk_pcard_ret (cga uncover)", limit=15.0)
                            os88marty.guest_sleep(m, 0.3)
                        full_draw = pair_ms(tr.hits, a_pcard, a_pcard_ret)
                        full_blits = sum(1 for h in tr.hits if h["addr"] in (blitp, blit1))
                    else:
                        full_draw, full_blits = [], 0
                    comp_draw, comp_blits = full_draw, full_blits

                results[leg] = {
                    "desc": desc,
                    "rep_key": rep_key, "rep_draw": rep_draw, "rep_blits": rep_blits,
                    "full_draw": full_draw, "full_blits": full_blits,
                    "comp_draw": comp_draw, "comp_blits": comp_blits,
                    "idle_tick": idle_tick, "idle_blits": idle_blits,
                    "sec_tick": sec_tick, "sec_draw": sec_draw, "sec_blits": sec_blits,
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
    print("deskcd[%s]: %s" % (a.leg, "PASS" if not fails else "FAIL (%d): %s" % (len(fails), fails)))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
