#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_probe.py - qa3 (round A): two short looks on the VGA XT.

  1  Settings opened from the EDITOR (File > Settings...): the Done button and
     the "route in effect" line are there (qa3-06), and Done closes it.
  2  the selector's program-disk prompt painted over the selector: shots at
     2, 6 and 15 guest s after it opens (qa3-11; the round-A capture at 2 s
     showed its title over the old editor picture).
"""
import os
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_SET, D_DISK, A, open_app)

OUT = os.path.join(CAP, "probe-A")


def main():
    os.makedirs(OUT, exist_ok=True)
    res = {}
    syms = symbols()
    prog = copy_img(os.path.join(BUILD, "xmastree720.img"), "probeA-prog")
    with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), apps=prog, machine="os8088_xt_vga_720b",
                     quick=True) as ui:
        m = ui.m
        q = QA(ui, open_app(ui), syms, Mouse(marty=m), [])
        q.wait_scr(S_WELCOME, "Welcome", 120)
        M.until(m, lambda _: q.find(A["NEW"]) is not None, "New", guest=60)
        q.click(A["NEW"])
        q.wait_scr(S_SPACE, "space")
        q.pick(1)
        q.wait_scr(S_TREE, "tree")
        q.pick(1)
        q.settle_dlg(150)
        guest(m, 5)
        nw0 = q.word("_xu_nw")
        ui.menu_pick("File", "Settings...")
        q.wait_dlg(D_SET, "Settings", 40)
        M.until(m, lambda _: q.find(A["OPT"], 0) is not None, "Settings widgets", guest=40)
        guest(m, 8)
        nw, d0 = q.word("_xu_nw"), q.word("_xu_dlg0")
        ok_btn = q.find(A["OK"])
        labels = q.words("_xu_wl", nw)
        route_line = [i for i in range(d0, nw) if labels[i] and q.widgets()[i]["a"] == 0 and
                      q.widgets()[i]["k"] == 3]
        q.shot(os.path.join(OUT, "settings-editor.png"))
        q.click(A["OK"], settle=4) if ok_btn else q.press("Escape")
        guest(m, 3)
        closed = q.word("_xu_dlg") == D_NONE
        res["qa3_06"] = {"editor_widgets": nw0, "with_settings": nw, "done_button": ok_btn is not None,
                         "done_closes": closed, "labels_in_dialog": len(route_line)}
        print("qa3-06:", res["qa3_06"], flush=True)
        # the selector's prompt with the program disk out
        m.mount(1, copy_img(os.path.join(BUILD, "xmastree720b.img"), "probeA-content"))
        guest(m, 3)
        ui.menu_pick("Decorate", "Change Space...")
        q.wait_dlg(D_DISK, "the pictures prompt", 90)
        for s in (2, 4, 9):
            guest(m, s)
            q.shot(os.path.join(OUT, "selector-prompt-%02ds.png" % {2: 2, 4: 6, 9: 15}[s]))
        res["qa3_11_scr"] = q.word("_xu_scr")
        dump(os.path.join(OUT, "report.json"), res)
        print(res, flush=True)


if __name__ == "__main__":
    main()
