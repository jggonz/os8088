#!/usr/bin/env python3
"""xmastreeqa_limit.py - qa1: the 128-item limit and a second instance, on
the 640 KB VGA XT. London + Classic Fir; gift boxes clicked onto the floor
(one tool, one point: each click is one placement) until 128; the 129th must
be refused with a message that says so. Then XMASTREE.O88 is opened a second
time from the Disk window: it must open read-only (or refuse in plain words).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-limit.json")
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    grid = D.surface()
    fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(40, 52) if grid[cy][cx] == 2]
    D.pick(20)
    pts = [D.disp(*fl[i % len(fl)]) for i in range(len(fl))]
    n = D.scene()["n"]
    tries, c0 = 0, int(m.status()["cycles"])
    while n < 128 and tries < 220:
        x, y = pts[tries % len(pts)]
        D.mo.to(x, y)
        D.mo.click(x, y)
        guest(m, 0.2)
        nn = D.scene()["n"]
        if nn == n:
            D.drain()
            nn = D.scene()["n"]
        n = nn
        tries += 1
    D.drain()
    rep["clicks"] = tries
    rep["guest_s_for_128"] = round((int(m.status()["cycles"]) - c0) / M.GUEST_HZ, 1)
    check("128 items placed", D.scene()["n"] == 128, (D.scene()["n"], tries))
    x, y = pts[0]
    D.mo.click(x, y)
    guest(m, 0.5)
    D.drain()
    msg = D.msg()
    rep["limit_msg"] = msg
    check("the 129th is refused with a helpful message", D.scene()["n"] == 128 and "128" in msg, msg)
    D.shot("vga-limit", box=(0, 38, 640, 416), evidence=True)
    D.key("Escape")
    D.shot("limit-128-room", box="room")
    # undo and redo still work at the limit
    D.chord("ControlLeft", "KeyZ")
    check("Ctrl+Z at the limit", D.scene()["n"] == 127, D.scene()["n"])
    D.chord("ControlLeft", "KeyY")
    check("Ctrl+Y back to 128", D.scene()["n"] == 128, D.scene()["n"])
    # a second instance
    first = D.win
    try:
        disk = ui.window("Disk")
        ui.raise_window(disk)
        w2 = ui.open("XMASTREE.O88")
        D2 = QA(ui, w2, D.S, D.mo)
        D2.wait_scr(S_WELCOME, "second instance Welcome", 60)
        D2.drain()
        ro = D2.u8("_xt_readonly")
        rep["second_instance"] = dict(readonly=ro, msg=D2.msg())
        check("a second instance opens read-only", ro == 1, rep["second_instance"])
        D2.shot("vga-second-instance", box=(0, 0, 640, 480), evidence=True)
    except Exception as e:
        rep["second_instance"] = "did not open: %s" % str(e)[:300]
        rep["toast"] = ui.toast()
        D.shot("second-instance-refused", box=(0, 0, 640, 480))
        check("a second instance opens read-only (or refuses in plain words)", bool(rep.get("toast")), rep["second_instance"])
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
