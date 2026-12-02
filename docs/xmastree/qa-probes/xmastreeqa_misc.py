#!/usr/bin/env python3
"""MANUAL PROBE - not a gate.

xmastreeqa_misc - QA 2's short checks around the two programs.

    python3 docs/xmastree/qa-probes/xmastreeqa_misc.py handoff   # QEMU VGA, the 1.44 MB disk
    python3 docs/xmastree/qa-probes/xmastreeqa_misc.py missing   # QEMU VGA, a disk without XMASCGA.O88
    python3 docs/xmastree/qa-probes/xmastreeqa_misc.py herc      # MartyPC Hercules: refusal + grey menu item
    python3 docs/xmastree/qa-probes/xmastreeqa_misc.py small     # MartyPC 128 KB, kern_small: both refuse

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

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests"),
                os.path.join(ROOT, "tests", "xmrt"), os.path.dirname(os.path.abspath(__file__))]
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


def rmissing(out, res):
    """XMASCGA's "Back to the window" on a disk without XMASTREE.O88: from Welcome
    (no scene) and from the editor (an unsaved scene). What it says, whether it
    stays, and whether the scene survives."""
    os.environ["OS88_EMU"] = "qemu"
    from os88fat import Fat12
    img = os.path.join(out, "xmastree-nowin.img")
    shutil.copyfile(os.path.join(ROOT, "build/xmastree.img"), img)
    v = Fat12(img)
    if "corrupt" in sys.argv:              # qa2-19's late refusal: the probe finds it, the loader refuses it
        data = bytearray(v.read("XMASTREE.O88"))
        data[0:4] = b"QA2!"
        bad = os.path.join(out, "XMASTREE.BAD")
        open(bad, "wb").write(data)
        v.delete("XMASTREE.O88")
        v.add(bad, "XMASTREE.O88")
        res["corrupt"] = "XMASTREE.O88's first 4 bytes overwritten (%d bytes)" % len(data)
    else:
        v.delete("XMASTREE.O88")
    v.save()
    csym = xmascga4.symbols()
    with os88ui.boot(os.path.join(ROOT, "build/os8088.img"), apps=img, machine="os8088_xt_vga",
                     quick=True) as ui:
        ui.open_drive("B")
        h0 = heap(ui)

        def launch():
            cw = ui.open("XMASCGA.O88")
            cpk = M.Pkg(ui.m, cw)
            M.until(ui.m, lambda _: struct.unpack("<h", cpk.read(csym["_xc_vseg"], 2))[0] == -0x4800
                    and struct.unpack("<h", cpk.read(csym["_xc_screen"], 2))[0] == 0, "XMASCGA's Welcome", guest=120)
            M.guest_sleep(ui.m, 3)
            return cpk

        def cw_(cpk, n):
            return struct.unpack("<h", cpk.read(csym[n], 2))[0]

        def key(k, n=1):
            for _ in range(n):
                ui.press(k, done=False)
                M.guest_sleep(ui.m, 0.15)

        def watch(tag):
            seen = []
            for t in (0.4, 1.2, 2.5, 6.0):
                M.guest_sleep(ui.m, t - (seen[-1][0] if seen else 0))
                seen.append((t, ui.toast(), ui.titles()))
                shot(ui.m, out, "%s-%.1fs" % (tag, t))
            return [[t, tt, w] for t, tt, w in seen]

        cpk = launch()
        shot(ui.m, out, "rm-welcome")
        key("ArrowDown", 4)                            # Back to the window (Continue skipped)
        M.guest_sleep(ui.m, 0.5)
        shot(ui.m, out, "rm-welcome-back-focused")
        key("Enter")
        res["from_welcome"] = watch("rm-welcome-after")
        print("from Welcome: %s" % res["from_welcome"], flush=True)
        if any("colour" in t for t in ui.titles()):    # round B: XMASCGA stays
            st = {"screen": cw_(cpk, "_xc_screen"), "room": cw_(cpk, "_xt_room") & 0xFF,
                  "tree": cw_(cpk, "_xt_tree") & 0xFF}
            res["welcome_F_stayed"] = st
            print("from Welcome XMASCGA stayed: %s" % st, flush=True)
            if st["screen"] == 0:
                for _ in range(8):                     # to New scene, wherever the cursor is
                    if cw_(cpk, "_xc_wsel") == 0:
                        break
                    key("ArrowUp")
                M.guest_sleep(ui.m, 0.5)
                shot(ui.m, out, "rm-welcome-cursor-up")
                res["welcome_wsel_after_up"] = cw_(cpk, "_xc_wsel") if "_xc_wsel" in csym else None
            if st["screen"] != 0:                      # not on Welcome: where did it put us?
                shot(ui.m, out, "rm-welcome-F-landed")
                key("Escape")
                M.guest_sleep(ui.m, 1.5)
                res["welcome_F_after_esc"] = cw_(cpk, "_xc_screen")
                shot(ui.m, out, "rm-welcome-F-esc")
                ui.m.key("ControlLeft", up=False)
                ui.press("KeyQ", done=False)
                ui.m.key("ControlLeft", down=False)
                M.guest_sleep(ui.m, 2)
                if any("colour" in t for t in ui.titles()) and cw_(cpk, "_xc_ask"):
                    shot(ui.m, out, "rm-welcome-F-leave-ask")
                    key("ArrowRight"); key("Enter")
                M.guest_sleep(ui.m, 6)
                res["claims_after_welcome"] = ours(h0, heap(ui))
                cpk = launch()
        else:
            res["claims_after_welcome"] = ours(h0, heap(ui))
            cpk = launch()
        key("Enter")                                   # New scene
        try:
            M.until(ui.m, lambda _: cw_(cpk, "_xc_screen") == 1, "the room picker", guest=20)
        except M.MartyError:
            shot(ui.m, out, "rm-no-room-picker")
            res["no_room_picker"] = {"screen": cw_(cpk, "_xc_screen"), "ask": cw_(cpk, "_xc_ask"),
                                     "titles": ui.titles(), "front": str(ui.front())}
            print("no room picker: %s" % res["no_room_picker"], flush=True)
            raise
        M.guest_sleep(ui.m, 3)
        key("Enter")
        M.until(ui.m, lambda _: cw_(cpk, "_xc_screen") == 2, "the tree picker", guest=60)
        M.guest_sleep(ui.m, 3)
        key("Enter")
        M.until(ui.m, lambda _: cw_(cpk, "_xc_screen") == 3, "the editor", guest=120)
        M.guest_sleep(ui.m, 4)
        key("Enter")                                   # pick the bauble, then click the tree
        M.guest_sleep(ui.m, 1)
        n0 = cw_(cpk, "_xt_nitems") & 0xFF
        vw, vh = ui._word("vid_w"), ui._word("vid_h")
        for (x, y) in [(x, y) for y in range(110, 60, -8) for x in range(70, 180, 12)]:
            ui.mo.to(x * vw // 320, y * vh // 200)
            M.guest_sleep(ui.m, 0.3)
            ui.mo.click(*ui.mo.where())
            M.guest_sleep(ui.m, 0.8)
            if (cw_(cpk, "_xt_nitems") & 0xFF) > n0:
                break
        key("Escape")
        M.guest_sleep(ui.m, 1)
        res["editor_items"] = cw_(cpk, "_xt_nitems") & 0xFF
        res["editor_dirty"] = cw_(cpk, "_xt_rev") != cw_(cpk, "_xt_saved_rev")
        shot(ui.m, out, "rm-editor-before")
        key("KeyF")                                    # back to the window
        res["from_editor"] = watch("rm-editor-after")
        print("from the editor (items %d, unsaved %s): %s" % (res["editor_items"], res["editor_dirty"],
                                                            res["from_editor"]), flush=True)
        try:
            res["after_F_state"] = {"screen": cw_(cpk, "_xc_screen"), "items": cw_(cpk, "_xt_nitems") & 0xFF,
                                    "unsaved": cw_(cpk, "_xt_rev") != cw_(cpk, "_xt_saved_rev"),
                                    "windows": ui.titles()}
            ptr = struct.unpack("<H", cpk.read(csym["_xc_msg"], 2))[0]
            res["after_F_status"] = cpk.read(ptr, 48).split(b"\0")[0].decode("latin-1") if ptr else ""
        except Exception as e:
            res["after_F_state"] = "XMASCGA gone: %s" % e
        print("after F: %s %r" % (res["after_F_state"], res.get("after_F_status")), flush=True)
        if isinstance(res["after_F_state"], dict) and res["after_F_state"]["screen"] == 3:
            n1 = cw_(cpk, "_xt_nitems") & 0xFF
            key("Enter"); M.guest_sleep(ui.m, 1)
            for (x, y) in [(x, y) for y in range(100, 60, -8) for x in range(80, 180, 12)]:
                ui.mo.to(x * vw // 320, y * vh // 200)
                M.guest_sleep(ui.m, 0.3)
                ui.mo.click(*ui.mo.where())
                M.guest_sleep(ui.m, 0.8)
                if (cw_(cpk, "_xt_nitems") & 0xFF) > n1:
                    break
            key("Escape")
            M.guest_sleep(ui.m, 2)
            res["after_F_placed_more"] = (cw_(cpk, "_xt_nitems") & 0xFF) - n1
            shot(ui.m, out, "rm-editor-still-works")
            ui.m.key("ControlLeft", up=False)          # leave without saving
            ui.press("KeyQ", done=False)
            ui.m.key("ControlLeft", down=False)
            M.guest_sleep(ui.m, 2)
            if cw_(cpk, "_xc_ask"):
                shot(ui.m, out, "rm-leave-ask")
                key("ArrowRight"); key("Enter")
            M.guest_sleep(ui.m, 6)
        res["claims_after_editor"] = ours(h0, heap(ui))
        if any("colour" in t for t in ui.titles()):
            ui.m.key("ControlLeft", up=False); ui.press("KeyQ", done=False); ui.m.key("ControlLeft", down=False)
            M.guest_sleep(ui.m, 2)
            if any("colour" in t for t in ui.titles()) and cw_(cpk, "_xc_ask"):
                key("ArrowRight"); key("Enter")
            M.guest_sleep(ui.m, 6)
        cpk = launch()                                 # is the scene still anywhere?
        shot(ui.m, out, "rm-relaunch-welcome")
        res["relaunch_room_tree_items"] = [cw_(cpk, "_xt_room") & 0xFF, cw_(cpk, "_xt_tree") & 0xFF,
                                           cw_(cpk, "_xt_nitems") & 0xFF]
        print("relaunched: room/tree/items %s" % res["relaunch_room_tree_items"], flush=True)
        ui.m.key("ControlLeft", up=False)
        ui.press("KeyQ", done=False)
        ui.m.key("ControlLeft", down=False)
        M.guest_sleep(ui.m, 6)
        res["claims_after"] = ours(h0, heap(ui))


def rstuck(out, res):
    """after a refused Back to the window on the start screen (XMASTREE.O88
    missing): do keys and the mouse still reach XMASCGA?"""
    os.environ["OS88_EMU"] = "qemu"
    from os88fat import Fat12
    img = os.path.join(out, "xmastree-nowin.img")
    shutil.copyfile(os.path.join(ROOT, "build/xmastree.img"), img)
    v = Fat12(img)
    v.delete("XMASTREE.O88")
    v.save()
    csym = xmascga4.symbols()
    with os88ui.boot(os.path.join(ROOT, "build/os8088.img"), apps=img, machine="os8088_xt_vga",
                     quick=True) as ui:
        ui.open_drive("B")
        cw = ui.open("XMASCGA.O88")
        cpk = M.Pkg(ui.m, cw)

        def w(n):
            return struct.unpack("<h", cpk.read(csym[n], 2))[0]

        def key(k):
            ui.press(k, done=False)
            M.guest_sleep(ui.m, 0.3)
        M.until(ui.m, lambda _: w("_xc_vseg") == -0x4800 and w("_xc_screen") == 0, "Welcome", guest=120)
        M.guest_sleep(ui.m, 3)
        seq = []
        key("ArrowDown"); seq.append(["Down (before F)", w("_xc_wsel")])
        key("ArrowUp"); seq.append(["Up (before F)", w("_xc_wsel")])
        for _ in range(4):
            key("ArrowDown")
        seq.append(["Down x4", w("_xc_wsel")])
        key("Enter")                                   # Back to the window: refused
        M.guest_sleep(ui.m, 4)
        seq.append(["Enter on Back, +4 s", w("_xc_wsel"), w("_xc_screen")])
        for t in (0, 5, 20):
            M.guest_sleep(ui.m, t)
            key("ArrowUp"); seq.append(["Up after %d s more" % t, w("_xc_wsel")])
        key("KeyF"); M.guest_sleep(ui.m, 1); seq.append(["F", w("_xc_wsel"), w("_xc_screen")])
        vw, vh = ui._word("vid_w"), ui._word("vid_h")
        ui.mo.to(180 * vw // 320, 60 * vh // 200)      # New scene's row (row 7, 8-px rows)
        M.guest_sleep(ui.m, 0.5)
        ui.mo.click(*ui.mo.where()); M.guest_sleep(ui.m, 0.8)
        seq.append(["mouse click on New scene", w("_xc_wsel"), w("_xc_screen")])
        ui.mo.click(*ui.mo.where()); M.guest_sleep(ui.m, 2)
        seq.append(["second click", w("_xc_wsel"), w("_xc_screen")])
        shot(ui.m, out, "rstuck-after")
        key("Escape"); M.guest_sleep(ui.m, 1)
        seq.append(["Esc", w("_xc_screen")])
        res["seq"] = seq
        for r in seq:
            print(r, flush=True)


def osswap(out, res):
    """the relaunch-after-swap failure WITHOUT either decorator running: list the
    program disk, swap to 360d (motor stopped), list it, swap back, list, open
    XMASCGA.O88. MartyPC 5150 CGA, no change line."""
    os.environ["OS88_EMU"] = ""
    prog = os.path.join(out, "xmastree360.img")
    cga = os.path.join(out, "xmastree360d.img")
    for f in (prog, cga):
        shutil.copyfile(os.path.join(ROOT, "build", os.path.basename(f)), f)
    with os88ui.boot(os.path.join(ROOT, "build/os8088-360.img"), apps=prog,
                     machine="os8088_5150_cga_gla", quick=True) as ui:
        inb = [prog]

        def swap(img):
            ui.m.pause()
            ui.m.flush(1, inb[0])
            ui.m.mount(1, img)
            ui.m.run()
            inb[0] = img
            M.guest_sleep(ui.m, 4)                     # past the 2 s motor-off countdown

        def listing(tag):
            ui.open_drive("B")
            M.guest_sleep(ui.m, 2)
            lst = [str(e)[:30] for e in (ui.listing() or [])]
            res["listing_" + tag] = lst
            shot(ui.m, out, "osswap-" + tag)
            print("%s: B: holds %s, the window lists %s" % (tag, os.path.basename(inb[0]), lst), flush=True)

        def refresh(tag):
            ui.open_drive("B")
            ui.menu_pick("Nav", "Refresh")
            M.guest_sleep(ui.m, 3)
            lst = [str(e)[:30] for e in (ui.listing() or [])]
            res["refreshed_" + tag] = lst
            shot(ui.m, out, "osswap-refresh-" + tag)
            print("Nav > Refresh with %s in B: lists %s" % (os.path.basename(inb[0]), lst), flush=True)

        listing("1-program")
        swap(cga)
        listing("2-content")
        if "refresh" in sys.argv:                      # make the kernel READ 360d, as XMASCGA's pack read does
            refresh("content")
        swap(prog)
        listing("3-program-again")
        try:
            ui.open("XMASCGA.O88", limit=60)
            res["open"] = "OPENED"
        except Exception as e:
            res["open"] = " | ".join(l.strip() for l in str(e).splitlines() if "ld_status" in l)[:300] or str(e)[:300]
            res["toast"] = ui.toast()
        print("open XMASCGA.O88 after the swaps: %s" % res["open"], flush=True)
        shot(ui.m, out, "osswap-4-open")
        if res["open"] != "OPENED" and "refresh" in sys.argv:
            M.guest_sleep(ui.m, 4)
            refresh("program")
            try:
                ui.open("XMASCGA.O88", limit=60)
                res["open_after_refresh"] = "OPENED"
            except Exception as e:
                res["open_after_refresh"] = " | ".join(l.strip() for l in str(e).splitlines() if "ld_status" in l)[:300]
            print("open after Nav > Refresh on the program disk: %s" % res["open_after_refresh"], flush=True)
            shot(ui.m, out, "osswap-5-open-after-refresh")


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
    out = os.path.join(ROOT, "build", "xmqa2", "misc-" + what + ("-refresh" if "refresh" in sys.argv else "")
                       + ("-corrupt" if "corrupt" in sys.argv else ""))
    os.makedirs(out, exist_ok=True)
    os.chdir(ROOT)
    res = {"what": what}
    try:
        {"handoff": handoff, "missing": missing, "herc": herc, "small": small, "rmissing": rmissing, "osswap": osswap, "rstuck": rstuck}[what](out, res)
        res["status"] = "COMPLETED"
    finally:
        with open(os.path.join(out, "result.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
        print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
