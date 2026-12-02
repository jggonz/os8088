#!/usr/bin/env python3
"""xmastreeqa_misc - QA 2's short checks around the two programs.

    python3 tests/xmastreeqa_misc.py handoff   # QEMU VGA, the 1.44 MB disk
    python3 tests/xmastreeqa_misc.py missing   # QEMU VGA, a disk without XMASCGA.O88
    python3 tests/xmastreeqa_misc.py herc      # MartyPC Hercules: refusal + grey menu item
    python3 tests/xmastreeqa_misc.py small     # MartyPC 128 KB, kern_small: both refuse

handoff  XMASTREE: New Scene (Kyiv, Classic Fir), a bauble placed by keys,
         Decorate > Colour CGA Screen -> XMASCGA comes up in its editor with
         the item; F (back to the window) -> XMASTREE's editor with it.
missing  the same menu item on a disk that has no XMASCGA.O88: the plain
         message, the window stays.
herc     XMASCGA.O88 refuses ("Needs a CGA, EGA or VGA"); XMASTREE's
         Decorate menu shows Colour CGA Screen greyed with its reason.
small    kern_small on the 128 KB 5150: XMASTREE.O88 and XMASCGA.O88 each
         refuse with a plain message and the desktop stays usable.
QA lane (qa2). Shots in build/xmqa2/misc-<what>/.
"""
import json
import os
import shutil
import struct
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests"),
                os.path.join(ROOT, "tests", "xmrt")]
if len(sys.argv) > 1 and sys.argv[1] == "small":     # before os88geom (tests/ddsmall.py)
    os.environ["OS88_DEFINES"] = "KERN_SMALL"
    os.environ["OS88_BUILD"] = os.path.join(ROOT, "build", "smallk")
    import os88build  # noqa: E402
    import os88sym  # noqa: E402
    os88build.use_build("build/smallk")
    os88sym.default_defines("KERN_SMALL")
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import xmascga4  # noqa: E402
from xmdrive import symbols as xt_symbols  # noqa: E402
from xmastreeqa_adapt import Sess, heap, ours, pick_card, place_by_keys, TAB_TREE, \
    DEC_BAUBLE, S_EDIT, S_SPACE, A, SET144  # noqa: E402

T0 = time.monotonic()


def shot(m, out, name):
    w, h, data = m.fbuf()
    M.write_png_rgb(os.path.join(out, name + ".png"), w, h, data)
    print("%7.1f shot %s" % (time.monotonic() - T0, name), flush=True)


def menu_item_state(s):
    """Decorate > Colour CGA Screen: (live?, text) from the package's own
    xu_mp[] - an item is greyed by pointing AT its OS88_MENU_DIS byte"""
    p = s.words("_xu_mp", 1, 13)[0] & 0xFFFF
    raw = M.pkg_read(s.m, s.win, p, 48)
    txt = raw.split(b"\0")[0]
    live = txt[:1] != b"\x01"
    return live, txt.lstrip(b"\x01").decode("latin-1")


def hold_menu(ui, out, title, name):
    bar = ui.menus()
    for t, x0, x1, _items in bar:
        if t == title:
            ui.mo.to((x0 + x1) // 2, 4)
            ui.mo._edge(True)
            M.guest_sleep(ui.m, 1.0)
            shot(ui.m, out, name)
            ui.mo.to((x0 + x1) // 2, 4)
            ui.mo._edge(False)
            M.guest_sleep(ui.m, 0.5)
            ui.press("Escape", done=False)
            return True
    return False


def editor_with_bauble(ui, out, syms, room=1, tree=1, dset=SET144, disks=None):
    s = Sess(ui, syms, out, dset, disks or {})
    s.win = ui.open("XMASTREE.O88")
    s.until(lambda: s.word("_xu_ready") == 1, "Welcome", 120)
    s.settle("Welcome", 120)
    s.click(A["NEW"])
    s.until(lambda: s.word("_xu_scr") == S_SPACE, "the space selector")
    s.settle("spaces", 120)
    pick_card(s, room)
    s.until(lambda: s.word("_xu_scr") == 2, "the tree selector")
    s.settle("trees", 120)
    pick_card(s, tree)
    s.until(lambda: s.word("_xu_scr") == S_EDIT and s.byte("_xt_tree") == tree, "the editor", 180)
    s.settle("the editor", 180)
    place_by_keys(s, TAB_TREE, DEC_BAUBLE, [], "bauble on the tree")
    return s


def handoff(out, res):
    os.environ["OS88_EMU"] = "qemu"
    img = os.path.join(out, "xmastree.img")
    shutil.copyfile(os.path.join(ROOT, "build/xmastree.img"), img)
    syms, csym = xt_symbols(), xmascga4.symbols()
    with os88ui.boot(os.path.join(ROOT, "build/os8088.img"), apps=img, machine="os8088_xt_vga",
                     quick=True) as ui:
        ui.open_drive("B")
        h0 = heap(ui)
        s = editor_with_bauble(ui, out, syms)
        live, txt = menu_item_state(s)
        res["menu_item"] = {"live": live, "text": txt}
        hold_menu(ui, out, "Decorate", "decorate-menu-vga")
        shot(ui.m, out, "window-before-give")
        for trip in (1, 2):
            ui.menu_pick("Decorate", "Colour CGA Screen")
            M.guest_sleep(ui.m, 3)
            cw = ui.wait_window("Tree Decorator: colour", limit=60)
            cpk = M.Pkg(ui.m, cw)

            def cword(n):
                return struct.unpack("<h", cpk.read(csym[n], 2))[0]
            M.until(ui.m, lambda _: cword("_xc_vseg") == -0x4800 and cword("_xc_screen") == 3,
                    "XMASCGA's editor with the scene", guest=120)
            M.guest_sleep(ui.m, 4)
            items = cword("_xt_nitems") & 0xFF
            res["trip%d_cga_items" % trip] = items
            print("trip %d: XMASCGA editor, %d items" % (trip, items), flush=True)
            shot(ui.m, out, "trip%d-in-cga" % trip)
            ui.press("KeyF", done=False)                # back to the window
            M.guest_sleep(ui.m, 4)
            ww = ui.wait_window("Christmas Tree Decorator", limit=60)
            s.win = ww
            s.until(lambda: s.word("_xu_scr") == S_EDIT and s.byte("_xt_nitems") >= 1,
                    "XMASTREE's editor with the scene back", 120)
            s.settle("the window again", 120)
            res["trip%d_window_items" % trip] = s.byte("_xt_nitems")
            res["trip%d_unsaved" % trip] = s.word("_xt_rev") != s.word("_xt_saved_rev")
            print("trip %d: window editor, %d items, unsaved %s" % (
                trip, res["trip%d_window_items" % trip], res["trip%d_unsaved" % trip]), flush=True)
            shot(ui.m, out, "trip%d-back-in-window" % trip)
        s.ctrl("KeyQ")
        M.guest_sleep(ui.m, 2)
        if s.word("_xu_dlg") == 5:
            s.click(A["ANS"], 1, settle=1)               # Don't save
        M.guest_sleep(ui.m, 6)
        res["claims_after"] = ours(h0, heap(ui))
        shot(ui.m, out, "desktop-after")


def missing(out, res):
    os.environ["OS88_EMU"] = "qemu"
    from os88fat import Fat12
    img = os.path.join(out, "xmastree-nocga.img")
    shutil.copyfile(os.path.join(ROOT, "build/xmastree.img"), img)
    v = Fat12(img)
    v.delete("XMASCGA.O88")
    v.save()
    syms = xt_symbols()
    with os88ui.boot(os.path.join(ROOT, "build/os8088.img"), apps=img, machine="os8088_xt_vga",
                     quick=True) as ui:
        ui.open_drive("B")
        s = editor_with_bauble(ui, out, syms)
        ui.menu_pick("Decorate", "Colour CGA Screen")
        M.guest_sleep(ui.m, 4)
        res["dlg"] = s.word("_xu_dlg")
        res["windows"] = ui.titles()
        shot(ui.m, out, "missing-xmascga")
        print("after the pick: dlg %d windows %s" % (res["dlg"], res["windows"]), flush=True)
        s.key("Enter")                              # OK
        for t in (2, 10, 30):
            M.guest_sleep(ui.m, t if t == 2 else t - (2 if t == 10 else 10))
            res["after_ok_%ds" % t] = {"dlg": s.word("_xu_dlg"), "npal": s.word("_xu_npal"),
                                       "items": s.byte("_xt_nitems"), "qn": s.word("_xt_qn"),
                                       "pend": s.word("_xu_pend")}
            print("after OK +%ds: %s" % (t, res["after_ok_%ds" % t]), flush=True)
            shot(ui.m, out, "after-ok-%ds" % t)


def herc(out, res):
    os.environ["OS88_EMU"] = ""
    img = os.path.join(out, "xmastree360.img")
    shutil.copyfile(os.path.join(ROOT, "build/xmastree360.img"), img)
    syms = xt_symbols()
    with os88ui.boot(os.path.join(ROOT, "build/os8088-360.img"), apps=img,
                     machine="os8088_5150_herc_gla", quick=True) as ui:
        ui.open_drive("B")
        h0 = heap(ui)
        try:
            ui.open("XMASCGA.O88", limit=20)
        except Exception as e:
            print("open XMASCGA: %s" % str(e).splitlines()[0][:160], flush=True)
        M.guest_sleep(ui.m, 0.5)
        res["toast"] = ui.toast()
        shot(ui.m, out, "herc-xmascga-refusal")
        print("toast: %r" % (res["toast"],), flush=True)
        M.guest_sleep(ui.m, 4)
        res["claims_after_refusal"] = ours(h0, heap(ui))
        s = Sess(ui, syms, out, SET144, {})
        s.win = ui.open("XMASTREE.O88")
        s.until(lambda: s.word("_xu_ready") == 1, "Welcome", 120)
        s.settle("Welcome", 120)
        live, txt = menu_item_state(s)
        res["menu_item"] = {"live": live, "text": txt}
        print("Decorate > %r live=%s" % (txt, live), flush=True)
        hold_menu(ui, out, "Decorate", "herc-decorate-menu")


def small(out, res):
    os.environ["OS88_EMU"] = ""
    img = os.path.join(out, "xmastree360.img")
    shutil.copyfile(os.path.join(ROOT, "build/xmastree360.img"), img)
    with os88ui.boot(os.path.join(ROOT, "build/small360.img"), apps=img,
                     machine="os8088_5150_cga_128k", quick=True) as ui:
        ui.open_drive("B")
        shot(ui.m, out, "small-desktop")
        for prog in ("XMASTREE.O88", "XMASCGA.O88"):
            try:
                ui.open(prog, limit=40)
                res[prog] = "OPENED a window"
            except Exception as e:
                res[prog] = "no window: %s" % str(e).splitlines()[-1][:200]
            M.guest_sleep(ui.m, 0.3)
            res[prog + " toast"] = ui.toast()
            shot(ui.m, out, "small-" + prog.split(".")[0].lower())
            print("%s: %s / toast %r" % (prog, res[prog], res[prog + " toast"]), flush=True)
            M.guest_sleep(ui.m, 5)
        res["windows_after"] = ui.titles()
        # the desktop still answers: the Disk window raises and lists
        ui.open_drive("B")
        res["disk_listing_after"] = len(ui.listing() or [])
        shot(ui.m, out, "small-after")


def main():
    what = sys.argv[1]
    out = os.path.join(ROOT, "build", "xmqa2", "misc-" + what)
    os.makedirs(out, exist_ok=True)
    os.chdir(ROOT)
    res = {"what": what}
    try:
        {"handoff": handoff, "missing": missing, "herc": herc, "small": small}[what](out, res)
        res["status"] = "COMPLETED"
    finally:
        with open(os.path.join(out, "result.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
        print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
