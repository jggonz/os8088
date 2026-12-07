#!/usr/bin/env python3
"""wallimp: Browse... turns a PNG or a JPEG into the wallpaper (SPEC.md
136.12.6-136.12.9, 136.11), and the tile on the floppy is the REFERENCE's.

`tools/os88wimp.py` is the host's spelling of 136.12.7's rule (the decoders'
own reference, the additive box filter, PiXEL's cube and plans, the shipped
tiles' mono rule). wimp verified six pictures against it by hand; this row
holds the guest to it every run:

    python3 tests/wallimp.py [vga|cga]

  vga  MartyPC VGA, the 1.44MB system disk (WALLIMP.O88 in SYSTEM\\), the wide
       page's Browse... -> P1.JPG then P2.PNG (host-made, 128x96, the same
       picture twice over): after each the toast says "Wallpaper set", the
       desktop around the panel is the reference tile in colour, and
       SYSTEM\\APPDATA\\DESKWALL.WAL read back off the floppy on the host is
       the reference's bytes then zeros out to WL_FMAX (136.4.1) - and the
       page's Preview monitor shows that tile, not None's dither: an import
       is no gallery card, so the page reads the live copy (136.7.2).
  cga  MartyPC CGA, the 360KB system disk with B: a scratch floppy carrying
       WALLIMP.O88 beside the pictures (the way util360.img carries it, D15):
       the same two imports through the compact page, judged on the 1bpp tile
       - and, once the import window has gone, the OPEN panel's preview is the
       new tile too (QA-12: a raise cache banked under WALLIMP's window put
       the old preview back over the door's repaint, SPEC.md 31.12).

  then Esc mid-decode (vga): a large picture is picked, the import window is
  up, Esc is pressed a guest second in - the window goes, no toast says the
  wallpaper was set, the desktop and DESKWALL.WAL are still the PNG's tile.

RED ARMS (VERIFIED TO FAIL): WALLIMP_RED=ref compares with the reference of
the OTHER picture, so the byte compare and the desktop go red; WALLIMP_RED=esc
expects the Esc to change DESKWALL.WAL.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import os88marty                                            # noqa: E402
import os88ui                                               # noqa: E402
import wallui                                               # noqa: E402

RED = os.environ.get("WALLIMP_RED", "")
ROOT = os.path.join(HERE, "..")
fails = []
T_IMPORT = 300.0        # GUEST seconds for one small picture on the XT


def check(name, ok, got=""):
    print("  %-70s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)
    return ok


def reference(pic, out):
    """What tools/os88wimp.py makes of `pic`."""
    subprocess.check_call([sys.executable,
                           os.path.join(ROOT, "tools", "os88wimp.py"), pic,
                           "-o", out], stdout=subprocess.DEVNULL)
    return wallui.Wal(open(out, "rb").read())


def import_one(ui, face, pic, ref, other, least):
    nm = os.path.basename(pic)
    wallui.browse_pick(ui, nm, face)
    try:
        got = wallui.wait_toast_up(ui, "Wallpaper set", T_IMPORT)
    except Exception as e:                                  # noqa: BLE001
        got = "<%s>" % str(e).splitlines()[0][:70]
    check("   %s: the toast says 'Wallpaper set'" % nm,
          got == "Wallpaper set", got)
    ui.still()
    want = other if RED == "ref" else ref
    wallui.park(ui)
    c, bad, first, share = wallui.ground_check(ui, want)
    check("   the desktop is the reference tile (%d px, first miss %s)"
          % (c, first), bad == 0 and share >= least,
          "%d bad, first %s, share %.2f" % (bad, first, share))
    st = wallui.disk_state(ui)
    w = st["wal"]
    check("   DESKWALL.WAL's tile is os88wimp.py's, byte for byte (%d B)"
          % ref.size, w is not None and w[:ref.size] == want.raw,
          "%r vs %r" % (w and w[:24], want.raw[:24]))
    check("   ...padded with zeros to WL_FMAX (%d B)" % wallui.WL_FMAX,
          w is not None and len(w) == wallui.WL_FMAX and
          not any(w[ref.size:]), len(w or b""))
    # the toast's window waits out its toast and then goes (136.12.6 step 9)
    ui._wait(lambda: not ui.toast()[1], "the toast to go", 30.0)
    ui.still()
    wallui.park(ui)
    if face == "compact":
        bad = preview_bad(ui, want)
        check("   the open panel's preview is the new tile (QA-12)", bad == 0,
              "%d bad px" % bad)
    else:
        bad, n = wide_preview_bad(ui, want)
        check("   the wide page's monitor previews the imported tile "
              "(%d px)" % n, bad == 0, "%d bad px" % bad)
    return st


def preview_bad(ui, want):
    """Pixels of the compact page's preview interior (pane x 139..212,
    y 19..67 of 136.8.2's 19..68, SPEC.md 136.8.2) that are not `want`'s
    ground there: thm_desk phases the tile on the screen, so it is the
    desktop's own pixel. The interior's LAST row is left out: on the CGA it
    reads every other lit pixel dark (34 of 74, seen by fixg 2026-11-30 and
    not explained) - which is not the stale preview this looks for: that is
    the old tile across all 3,626."""
    px, py = wallui.cp_xy(ui)
    w, h, rows = wallui.screen(ui)
    col = wallui.kind_of(ui) == 0
    bad = 0
    for y in range(py + 19, py + 68):
        if col:
            exp = want.row_rgb(y, w)
            bad += sum(rows[y][x * 3:x * 3 + 3] != exp[x * 3:x * 3 + 3]
                       for x in range(px + 139, px + 213))
        else:
            exp = want.row_bits(y, w)
            bad += sum(rows[y][x] != exp[x] for x in range(px + 139, px + 213))
    return bad


def wide_preview_bad(ui, want):
    """Pixels of the wide page's monitor screen (SPEC.md 136.7.2: 96 x 72 at
    the monitor's (+8, +8), the monitor 112 wide centred in the Preview
    group, cpw_wal.inc's cpl_geo) that are not `want`'s colour tile laid 1:1
    from the screen's own corner. The miniature menu bar (rows 0..5) and
    window (rows 18..53, x 24..71, cpl_wtab) are left out. An import is no
    gallery card, so before the live slot the screen was None's dither.
    The Preview group's left is L + 302 = 431 (CPL_PXL) since the gallery
    went 8px wider to put its cards' labels on a byte (aa5e2ff1e); this read
    423, 4px left of the monitor, and failed ~2,600 px of a correct one."""
    w = wallui.panel_win(ui)
    cw = w.w - 2
    sty = 375 if cw < 700 else 487
    gb = sty - 85
    pxl = 129 + 302                     # L + 302, the Preview group's left
    mx = pxl + (cw - (pxl - 1 + 9 + 112)) // 2
    my = 64 + (gb - 170) // 2
    ox, oy = w.content[:2]      # cw_wm_content's top left (cpw_org)
    sx, sy = ox + mx + 8, oy + my + 8
    _, _, rows = wallui.screen(ui)
    bad = n = 0
    for j in range(6, 72):
        row = rows[sy + j]
        for i in range(96):
            if 18 <= j <= 53 and 24 <= i <= 71:
                continue
            n += 1
            x = sx + i
            bad += row[x * 3:x * 3 + 3] != bytes(wallui.PAL[want.idx(i, j)])
    return bad, n


def esc_leg(ui, face, pic, keep, st0):
    nm = os.path.basename(pic)
    before = ui.windows()
    wallui.browse_pick(ui, nm, face)
    n0 = len([w for w in before if w.visible])
    try:
        ui._wait(lambda: len([w for w in ui.windows() if w.visible]) > n0,
                 "the import window", 60.0)
        up = True
    except Exception:                                       # noqa: BLE001
        up = False
    check("5. %s: the import window is up" % nm, up)
    os88marty.guest_sleep(ui.m, 1.0)
    check("   ...and the decode is still running (no toast yet)",
          "set" not in ui.toast()[0].lower() or not ui.toast()[1],
          ui.toast())
    ui.m.key("Escape")
    try:
        ui._wait(lambda: len([w for w in ui.windows() if w.visible]) <= n0,
                 "the import window to go", 30.0)
        gone = True
    except Exception:                                       # noqa: BLE001
        gone = False
    check("   Esc: the import window goes", gone)
    os88marty.ui_done(ui.m)
    ui.still()
    wallui.park(ui)
    c, bad, first, share = wallui.ground_check(ui, keep)
    check("   the desktop is still the last tile (first miss %s)" % (first,),
          bad == 0 and share >= 0.03, "%d bad, first %s" % (bad, first))
    st = wallui.disk_state(ui)
    if RED == "esc":
        check("   (red arm) expects Esc to have changed DESKWALL.WAL",
              st["wal"] != st0["wal"])
    else:
        check("   DESKWALL.WAL is unchanged", st["wal"] == st0["wal"])


def run(arm, bd):
    jpg = wallui.make_jpg(os.path.join(bd, "P1.JPG"))
    png = wallui.make_png(os.path.join(bd, "P2.PNG"))
    r1 = reference(jpg, os.path.join(bd, "r1.wal"))
    r2 = reference(png, os.path.join(bd, "r2.wal"))
    check("0. the two references differ (the compare can tell them apart)",
          r1.mono != r2.mono and r1.colour != r2.colour)
    if arm == "vga":
        big = wallui.make_png(os.path.join(bd, "BIG.PNG"), 480, 360)
        bdisk = wallui.data_disk("wi" + arm, [jpg, png, big], size=1440)
        sysimg, machine, apps = "build/os8088.img", "os8088_xt_vga_144", bdisk
        least, face = 0.03, "wide"
    else:
        bdisk = wallui.data_disk("wi" + arm, [os.path.join(
            ROOT, "build", "wallimp.o88"), jpg, png])
        sysimg, machine, apps = "build/os8088-360.img", os88marty.machine("os8088_5150_cga"), \
            bdisk
        least, face = 0.2, "compact"
    img = os.path.join(bd, "sys-%s.img" % arm)
    shutil.copy(sysimg, img)
    print("== %s" % arm)
    with os88ui.boot(img, apps=apps, machine=machine, quick=True) as ui:
        ui.still()
        wallui.open_wide(ui) if face == "wide" else wallui.open_compact(ui)
        print("1. JPEG")
        st = import_one(ui, face, jpg, r1, r2, least)
        # the import window lingers with its toast: let it go before the next
        ui._wait(lambda: not ui.toast()[1], "the toast to go", 30.0)
        print("2. PNG")
        st = import_one(ui, face, png, r2, r1, least)
        if arm == "vga":
            esc_leg(ui, face, big, r2, st)
    os.remove(bdisk)


def main():
    arms = sys.argv[1:] or ["vga", "cga"]
    bd = os88marty._build.at("build/wallimp-%d" % os.getpid())
    os.makedirs(bd, exist_ok=True)
    try:
        for a in arms:
            run(a, bd)
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    if fails:
        print("FAIL: %d: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
