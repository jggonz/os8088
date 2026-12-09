#!/usr/bin/env python3
"""PrintWorks XT: the Standard File dialog is SEEN, and Sheet Imposition fits
task 0's stack (docs/PRINTWORKS-SPEC.md 2.1).

    python3 tests/pwdlgstk.py [--machine os8088_xt_vga] [--leg dlg|stack|both]

Two field reports against the shipped package, one gesture each:

**The dialog.** BIRTHDAY.PWX in the editor, Ctrl+O. The kernel opened the
chooser - the bar said "Locator", a third dock icon appeared, Esc closed it -
and PrintWorks then repainted its whole window from inside the key callback,
under the lock and with no clip region armed, straight over it. Nothing could
be opened and no SVG imported from inside the program. The chooser's own
window rect is read off wm_wins and the pixels inside it are compared with the
same rect a moment before Ctrl+O: an overpainted chooser leaves them as they
were. Then the dialog is USED: CERT.PWX is opened through it (the title says
so) and File > Import Graphic... brings STAR.SVG in (the title gains its `*`).

**The stack.** A fresh launch, F5, and a click on Sheet Imposition drew
"STACK OVERFLOW TASK .. PRINTWRK.O88" over the bar, 3 of 3: the click callback
painted the imposed sheet inline, and the sheet's first small text fetched
PWFONT.BIN (the loader, a floppy read, an LZ4 unpack) from the bottom of the
render - 510+ of task 0's 512 bytes on MartyPC. Task 0's stack below its
sleeping frame is filled with 0xCC before F5 (tests/stk0water.py's method),
the gesture is driven, and the deepest byte touched must leave SPEC.md 8.7's
64-byte interrupt floor of STK0_SIZE free - MartyPC charges 32 of those and
iron 64 - with the canary whole and the Sheet Imposition flag set.

The checkbox is found from the package's own `dlg_x`/`dlg_y`/`dlg_w`, read
through a map this row assembles beside the build and checks byte-identical
to build/printwrk.bin, so a stale map refuses rather than clicks blind.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                            # noqa: E402
import os88sym                                                   # noqa: E402
import os88ui                                                    # noqa: E402

SYS = os.path.join(ROOT, "build", "os8088-360.img")
APPS = os.path.join(ROOT, "build", "printwrk360.img")
BIN = os.path.join(ROOT, "build", "printwrk.bin")
FILL = 0xCC
FLOOR = 64                      # SPEC.md 8.7's interrupt floor on iron
T_PAINT = 120.0                 # GUEST seconds: a whole imposed sheet at
                                # 4.77 MHz plus a first part fetch off floppy


def fail(msg):
    print("FAIL: " + msg)
    sys.exit(1)


def pkg_map():
    """{symbol: offset} for printwrk.bin's .bss, from an assembly of the same
    source that must come out byte-identical to the build's."""
    d = tempfile.mkdtemp(prefix="pwdlgstk")
    try:
        src = os.path.join(d, "pw.asm")
        mp = os.path.join(d, "pw.map")
        out = os.path.join(d, "pw.bin")
        with open(os.path.join(ROOT, "apps", "printwrk", "printwrk.asm")) as f:
            body = f.read()
        with open(src, "w") as f:
            f.write(body + "\n[map all %s]\n" % mp)
        r = subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/",
                            "-I", "build/", "-I", "apps/printwrk/",
                            "-o", out, src], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode:
            fail("nasm could not assemble printwrk.asm for its map:\n" + r.stderr)
        if open(out, "rb").read() != open(BIN, "rb").read():
            fail("build/printwrk.bin is not what apps/printwrk assembles to "
                 "now - rebuild (make printworks printworksdisk) first")
        syms = {}
        for line in open(mp):
            p = line.split()
            if len(p) == 3 and p[2].startswith("_"):
                try:
                    syms[p[2]] = int(p[1], 16)
                except ValueError:
                    pass
        return syms
    finally:
        shutil.rmtree(d, True)


def region(ui, x, y, w, h):
    fw, fh, rgb = ui.m.fbuf()
    rows = []
    for yy in range(max(0, y), min(fh, y + h)):
        a = (yy * fw + max(0, x)) * 3
        rows.append(rgb[a:a + 3 * (min(fw, x + w) - max(0, x))])
    return rows


def changed(a, b):
    n = d = 0
    for ra, rb in zip(a, b):
        for i in range(0, min(len(ra), len(rb)), 3):
            n += 1
            d += ra[i:i + 3] != rb[i:i + 3]
    return d / float(n or 1)


def leg_dlg(ui, w, syms, shots):
    # Ctrl+O is in os88_onkey's control-shortcut block, so the chooser opens
    # from INSIDE the key callback - the path the field report took
    snap = region(ui, 0, 0, 4096, 4096)
    ui.m.ctrl("KeyO")
    c = ui.chooser()
    ui.still()
    before = [r[3 * c.x:3 * (c.x + c.w)] for r in snap[c.y:c.y + c.h]]
    after = region(ui, c.x, c.y, c.w, c.h)
    frac = changed(before, after)
    shots and ui_shot(ui, shots, "dlg")
    print("   chooser at (%d,%d) %dx%d: %.0f%% of its pixels changed by "
          "opening it" % (c.x, c.y, c.w, c.h, 100 * frac))
    if frac < 0.10:             # opened: 44% VGA, 22% Hercules; overpainted: 0%
        fail("the Standard File chooser is up (%s) but its rect still shows "
             "what was there before Ctrl+O (%.0f%% changed): PrintWorks "
             "painted over it" % (c, 100 * frac))
    ui.chooser_open("CERT.PWX")
    ui.still()
    title = pw_title(ui, w, syms)
    print("   opened CERT.PWX through the chooser -> %r" % title)
    if "CERT.PWX" not in title:
        fail("CERT.PWX was answered in the chooser but PrintWorks did not "
             "load it (title %r)" % title)
    ui.menu_pick("File", "Import Graphic...")
    ui.chooser_open("STAR.SVG")
    ui.still()
    title = pw_title(ui, w, syms)
    print("   imported STAR.SVG -> %r" % title)
    if not title.endswith("*"):
        fail("File > Import Graphic... STAR.SVG did not change the document "
             "(title %r)" % title)
    shots and ui_shot(ui, shots, "import")


def pw_title(ui, w, syms):
    """printwrk.c's pw_title_buf: what pw_update_title() last gave the WM."""
    raw = M.pkg_read(ui.m, w.i, syms["_pw_title_buf"], 44)
    return raw.split(b"\0")[0].decode("latin-1")


def ui_shot(ui, d, name):
    from PIL import Image
    fw, fh, rgb = ui.m.fbuf()
    p = os.path.join(d, "pwdlgstk_%s.png" % name)
    Image.frombytes("RGB", (fw, fh), rgb).save(p)
    print("   shot " + p)


def leg_stack(ui, w, syms, shots):
    m = ui.m
    eq = os88sym.equates(())
    low = eq["LOW_SEG"] * 16
    bot = low + eq["KLOW_SIZE"]
    top = low + eq["STK0_TOP"] + 2
    size = eq["STK0_SIZE"]
    S = lambda n: m.sym(n, ())                                  # noqa: E731
    # tests/stk0water.py: only fill below a frame that is PROVABLY task 0's
    # sleeping one - not running, asleep, and shallow
    margin = 64
    for _ in range(60):
        cur = m.read(S("sch_cur"), 1)[0]
        st = m.read(S("sch_tasks"), 1)[0]
        sp = struct.unpack("<H", m.read(S("sch_tasks") + 2, 2))[0]
        if cur != 0 and st == 2 and eq["STK0_TOP"] - margin < sp <= eq["STK0_TOP"]:
            break
        M.ui_done(m, limit=T_PAINT)
    else:
        fail("task 0 never settled asleep with a shallow frame")
    lo, hi = bot + 2, top - margin
    m.write(lo, bytes([FILL]) * (hi - lo))

    err = None
    try:
        ui.press("F5", limit=T_PAINT)
        ui.still()
        view = struct.unpack("<h", M.pkg_read(m, w.i, syms["_pw_ed"] + 2, 2))[0]
        if view != 2:                                   # PW_VIEW_PREVIEW
            fail("F5 did not open Print Preview (pw_ed.view = %d)" % view)
        dx, dy, dw, dh = struct.unpack("<hhhh",
                                       M.pkg_read(m, w.i, syms["_dlg_x"], 8))
        side = 140 if ui._word("vid_h") <= 200 else 176   # ovl_paint_preview
        rx = dx + 10 + (dw - side - 22) + 8
        cx, cy = rx + 2 + 5, dy + 22 + 118 + 5          # gk_check(rx+2, py+118, 11)
        if cy + 6 <= dy + dh - 30:                      # above Print / Close
            print("   Print Preview box at (%d,%d) %dx%d; Sheet Imposition "
                  "clicked at (%d,%d)" % (dx, dy, dw, dh, cx, cy))
            ui.mo.click(cx, cy, settle=0)
        else:
            # a 200-line box has no room for the tick box (it is drawn under
            # the buttons, off the panel): 'S' is ovl_key_modal's toggle
            print("   Print Preview box at (%d,%d) %dx%d has no room for the "
                  "Sheet Imposition box: pressing S" % (dx, dy, dw, dh))
            ui.press("KeyS", limit=T_PAINT)
        ui.still()
        M.ui_done(m, limit=T_PAINT)
    except Exception as e:                              # a halted machine
        err = str(e).splitlines()[0][:200]
    blob = m.read(lo, hi - lo)
    canary = struct.unpack("<H", m.read(bot, 2))[0]
    deep = next((i for i, b in enumerate(blob) if b != FILL), None)
    used = margin if deep is None else len(blob) - deep + margin
    shots and ui_shot(ui, shots, "sheet")
    print("   task 0: %d of %d bytes at the deepest, %d spare (budget: %d "
          "free for SPEC.md 8.7's interrupt floor); canary %04X"
          % (used, size, size - used, FLOOR, canary))
    if err:
        fail("the machine stopped answering after the Sheet Imposition click "
             "(%s) - task 0 used %d of %d" % (err, used, size))
    if canary != eq.get("SCH_MAGIC", 0x5A57):
        fail("task 0's canary is %04X: the stack went through STK0_BOT" % canary)
    if used > size - FLOOR:
        fail("F5 + Sheet Imposition took task 0 to %d of %d bytes, past the "
             "%d the interrupt floor leaves" % (used, size, size - FLOOR))
    # pw.h: struct pw_print_cfg's eighth int, after dest .. show_fold
    sheet = struct.unpack("<h", M.pkg_read(m, w.i, syms["_pw_prn"] + 14, 2))[0]
    if sheet != 1:
        fail("the click did not reach Sheet Imposition (preview_sheet = %d): "
             "the row aimed at the wrong place and proved nothing" % sheet)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga")
    ap.add_argument("--leg", choices=("dlg", "stack", "both"), default="both")
    ap.add_argument("--shots", default=None, help="write screenshots here")
    a = ap.parse_args()
    for p in (SYS, APPS, BIN):
        if not os.path.exists(p):
            fail("missing %s (make printworks printworksdisk)" % p)
    syms = pkg_map()
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    work = tempfile.mkdtemp(prefix="pwdlgstk")
    try:
        apps = os.path.join(work, "pw.img")
        for leg in (("stack", "dlg") if a.leg == "both" else (a.leg,)):
            shutil.copy2(APPS, apps)
            print("== %s: %s ==" % (a.machine, leg))
            with os88ui.boot(SYS, apps=apps, machine=a.machine) as ui:
                ui.open_drive("B")
                w = ui.open("PRINTWRK.O88")
                ui.still()
                ui.press("Enter", limit=T_PAINT)        # the chooser's Create:
                ui.still()                              # BIRTHDAY.PWX
                if leg == "stack":
                    leg_stack(ui, w, syms, a.shots)
                else:
                    leg_dlg(ui, w, syms, a.shots)
    finally:
        shutil.rmtree(work, True)
    print("ok")


if __name__ == "__main__":
    main()
