#!/usr/bin/env python3
"""wallbrowse: Browse... on both Control Panel faces (SPEC.md 136.12, 136.11).

`deskwall` shows a built-in ON THE DESKTOP; nothing drove Browse... at all.
This row opens the Standard File dialog from the Wallpaper page's button, picks
files from a scratch B: and compares the DESKTOP with the .WAL each time:

    python3 tests/wallbrowse.py [compact|wide]

  compact  MartyPC CGA, the 360KB system disk (no CPWIDE.DRV there, so the
           compact face is the only one; no WALLIMP.O88 either), B: a scratch
           floppy holding MYTILE.WAL (a renamed Waves), NOTES.TXT and P2.PNG:
             1. Browse... -> MYTILE.WAL: the desktop IS that tile at once;
             2. Browse... -> Cancel: nothing changes, nothing is said;
             3. Browse... -> NOTES.TXT: "Not a PNG, JPG or WAL", unchanged;
             4. Browse... -> P2.PNG: "Needs WALLIMP.O88", unchanged;
           and the floppy's DESKWALL.WAL is still MYTILE (136.12.9: on every
           refusal nothing changes).
  wide     MartyPC VGA, the 1.44MB system disk with SYSTEM\\WALLIMP.O88 removed
           on a copy (mtools), the wide page's Browse... at R-123, BT+9
           (136.7.3: it applies at once, no Apply press): the same four legs,
           in colour, the PNG's refusal included.

RED ARMS (VERIFIED TO FAIL): WALLBROWSE_RED=tile compares against the wrong
file (Bricks) so every desktop leg goes red; WALLBROWSE_RED=txt expects the
PNG toast for NOTES.TXT, so the refusal leg goes red.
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

RED = os.environ.get("WALLBROWSE_RED", "")
TXT_TOAST = "Not a PNG, JPG or WAL"
NEED_TOAST = "Needs WALLIMP.O88"
fails = []


def check(name, ok, got=""):
    print("  %-70s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)
    return ok


LEAST = {"compact": 0.2, "wide": 0.03}      # the wide panel covers 95%
FACE = ["compact"]


def desktop_is(ui, wal, what, least=None):
    """The ground AROUND the open panel is `wal`'s tile. The panel covers a
    large part of a 640x200 screen, so a leg asks for `least` of the screen
    (and the full 55% is asked once the panel is closed)."""
    least = LEAST[FACE[0]] if least is None else least
    wallui.park(ui)
    c, bad, first, share = wallui.ground_check(ui, wal)
    return check("   %s (%d px, first miss %s)" % (what, c, first),
                 bad == 0 and share >= least,
                 "%d bad, first %s, share %.2f" % (bad, first, share))


def legs(ui, face, mine, other):
    FACE[0] = face
    browse = lambda name: wallui.browse_pick(ui, name, face)   # noqa: E731
    cancel = wallui.press_browse_compact if face == "compact" \
        else wallui.press_browse_wide
    theme = wallui.ground_signature(ui)

    browse("MYTILE.WAL")
    check("1. Browse... MYTILE.WAL: no refusal toast",
          "unavailable" not in wallui.toast_now(ui).lower(),
          wallui.toast_now(ui))
    desktop_is(ui, other if RED == "tile" else mine,
               "the desktop is MYTILE at once")
    check("   ...and it is not the theme's ground",
          wallui.ground_signature(ui) != theme)
    said = ui.toast()[0]

    cancel(ui)
    ui.chooser_cancel("button")
    os88marty.ui_done(ui.m)
    ui.still()
    desktop_is(ui, mine, "2. Browse... Cancel: still MYTILE")
    check("   ...and nothing was said (toast buffer still %r)" % said,
          ui.toast()[0] == said, ui.toast()[0])

    browse("NOTES.TXT")
    want = NEED_TOAST if RED == "txt" else TXT_TOAST
    try:
        got = wallui.wait_toast_up(ui, want[:10], 30.0)
    except Exception as e:                                  # noqa: BLE001
        got = "<%s>" % str(e).splitlines()[0][:60]
    check("3. Browse... NOTES.TXT: toast %r" % want, got == want, got)
    desktop_is(ui, mine, "   still MYTILE")

    browse("P2.PNG")
    try:
        got = wallui.wait_toast_up(ui, "WALLIMP", 30.0)
    except Exception as e:                                  # noqa: BLE001
        got = "<%s>" % str(e).splitlines()[0][:60]
    check("4. Browse... P2.PNG, no WALLIMP.O88: toast %r" % NEED_TOAST,
          got == NEED_TOAST, got)
    desktop_is(ui, mine, "   still MYTILE")
    st = wallui.disk_state(ui)
    check("   DESKWALL.WAL on the floppy is still MYTILE",
          st["wal"] is not None and st["wal"][:mine.size] == mine.raw,
          st["wal"] and st["wal"][:18])
    wallui.close_panel(ui)
    desktop_is(ui, other if RED == "tile" else mine,
               "panel closed: the whole ground is MYTILE", wallui.GROUND_MIN)


def run_compact(bd):
    mine = wallui.wal_named(wallui.builtin("WAVES"), "MYTILE",
                            os.path.join(bd, "MYTILE.WAL"))
    files = [mine, os.path.join(bd, "NOTES.TXT"), os.path.join(bd, "P2.PNG")]
    bdisk = wallui.data_disk("wbc", files)
    img = os.path.join(bd, "sys.img")
    shutil.copy("build/os8088-360.img", img)
    print("== compact (CGA, 360KB)")
    with os88ui.boot(img, apps=bdisk, machine=os88marty.machine("os8088_5150_cga"),
                     quick=True) as ui:
        ui.still()
        wallui.open_compact(ui)
        legs(ui, "compact", wallui.Wal(open(mine, "rb").read()),
             wallui.builtin("BRICKS"))
    os.remove(bdisk)


def run_wide(bd):
    mine = wallui.wal_named(wallui.builtin("WAVES"), "MYTILE",
                            os.path.join(bd, "MYTILE.WAL"))
    files = [mine, os.path.join(bd, "NOTES.TXT"), os.path.join(bd, "P2.PNG")]
    bdisk = wallui.data_disk("wbw", files, size=1440)
    img = os.path.join(bd, "sysbig.img")
    shutil.copy("build/os8088.img", img)
    subprocess.check_call(["mdel", "-i", img, "::SYSTEM/WALLIMP.O88"])
    print("== wide (VGA, 1.44MB, WALLIMP.O88 removed)")
    with os88ui.boot(img, apps=bdisk, machine="os8088_xt_vga_144",
                     quick=True) as ui:
        ui.still()
        wallui.open_wide(ui)
        legs(ui, "wide", wallui.Wal(open(mine, "rb").read()),
             wallui.builtin("BRICKS"))
    os.remove(bdisk)


def main():
    arms = sys.argv[1:] or ["compact", "wide"]
    bd = os88marty._build.at("build/wallbrowse-%d" % os.getpid())
    os.makedirs(bd, exist_ok=True)
    open(os.path.join(bd, "NOTES.TXT"), "wb").write(b"not a picture\r\n")
    wallui.make_png(os.path.join(bd, "P2.PNG"), 128, 96)
    try:
        for a in arms:
            {"compact": run_compact, "wide": run_wide}[a](bd)
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    if fails:
        print("FAIL: %d: %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
