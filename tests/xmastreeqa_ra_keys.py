#!/usr/bin/env python3
"""xmastreeqa_ra_keys.py - qa1 fix round A: the keyboard on the 83-key XT
(MartyPC os8088_xt_vga_144), NumLock OFF and ON.

London + Classic Fir; Room tab, Tab to the palette, Enter on the Gift box:
the placement cursor appears in the room. For each NumLock state: plain and
Shift (held 0.25 guest s BEFORE the arrow) Left / Right / Up / Down, the
cursor's move read from the package; then a HELD Right arrow for 3.0 guest s
(px per guest second) and one tap after it (must be exactly 1 px). Then the
same nudges on a selected item. BIOS flags 0040:0017 are read while Shift is
down."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-keys.json")


def flags(m):
    m.pause()
    try:
        return bytes(m.read(0x417, 1))[0]
    finally:
        m.run()


def cur(D):
    return D.word("_xu_kx"), D.word("_xu_ky")


def press(D, name, shift):
    m = D.m
    fl = None
    if shift:
        m.key("ShiftLeft", down=True, up=False)
        guest(m, 0.25)
        fl = flags(m)
    m.key(name)
    guest(m, 0.3)
    if shift:
        m.key("ShiftLeft", down=False, up=True)
        guest(m, 0.2)
    try:
        D.drain()
    except Exception as e:                       # round B: a nudge that never went idle
        st = dict(key=name, shift=shift, qn=D.word("_xt_qn"), locked=D.word("_xu_locked"),
                  loading=D.word("_xt_loading"), sel=D.word("_xt_sel"), kcur=D.word("_xu_kcur"),
                  dlg=D.dlg(), scr=D.scr(), msg=D.msg(), fx=D.u8("_xt_fx"), flags=hex(flags(m)))
        print("NOT IDLE", st, flush=True)
        rep.setdefault("not_idle", []).append(st)
        D.shot("vga-rb-keys-not-idle", box=(0, 38, 640, 416), evidence=False)
        raise
    return fl


WANT = {"ArrowLeft": (-1, 0), "ArrowRight": (1, 0), "ArrowUp": (0, -1), "ArrowDown": (0, 1)}

with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    choose(D, 4, S_TREE); choose(D, 1, S_EDIT); D.drain(180)
    D.click(A_TAB, 1)
    D.key("Tab")
    D.key("Enter")
    rep["start"] = dict(tool=D.tool(), kcur=D.word("_xu_kcur"), at=cur(D), focus=D.focus())
    # the cursor somewhere with room to move: the middle of the floor
    table = []
    for numlock in (False, True):
        if numlock:
            m.key("NumLock")
            guest(m, 0.5)
            D.drain()
        # the cursor to the middle of the room first, so no row hits an edge
        for _ in range(4):
            x, y = cur(D)
            if 150 <= x <= 300:
                break
            k_ = "ArrowRight" if x < 150 else "ArrowLeft"
            m.key(k_, down=True, up=False); guest(m, 0.8); m.key(k_, down=False, up=True); guest(m, 0.4)
            D.drain()
        nl = bool(flags(m) & 0x20)
        rep.setdefault("numlock_flag", []).append(nl)
        for name in ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"):
            for shift in (False, True):
                a = cur(D)
                fl = press(D, name, shift)
                b = cur(D)
                mv = (b[0] - a[0], b[1] - a[1])
                want = tuple(v * (8 if shift else 1) for v in WANT[name])
                row = dict(numlock=nl, key=("Shift+" if shift else "") + name, moved=mv, want=want,
                           shift_flags=None if fl is None else "%02X" % fl)
                table.append(row)
                print(row, flush=True)
                check("NumLock %s: %s moves %s" % ("on" if nl else "off", row["key"], want), mv == want, row)
        # held Right: px per guest second, then one tap. First walk the
        # cursor to the left edge (a held Left), so the held Right has the
        # whole room width and the edge never clamps the measurement.
        m.key("ArrowLeft", down=True, up=False); guest(m, 6.0); m.key("ArrowLeft", down=False, up=True)
        guest(m, 0.5); D.drain()
        a = cur(D)
        m.key("ArrowRight", down=True, up=False)
        guest(m, 2.0)
        m.key("ArrowRight", down=False, up=True)
        guest(m, 0.5)
        D.drain()
        b = cur(D)
        rate = (b[0] - a[0]) / 2.0
        rep.setdefault("held", []).append(dict(numlock=nl, start=a, end=b, secs=2.0, px_per_s=round(rate, 1),
                                               clamped=b[0] >= 447))
        check("NumLock %s: a held arrow moves >= 40 px per guest second (not clamped at the edge)" % ("on" if nl else "off"),
              rate >= 40 and b[0] < 447, rep["held"][-1])
        a = cur(D)
        press(D, "ArrowLeft", False)
        b = cur(D)
        check("NumLock %s: the tap after it moves exactly 1 px" % ("on" if nl else "off"), b[0] - a[0] == -1, (a, b))
    rep["table"] = table
    m.key("NumLock"); guest(m, 0.3)               # NumLock off again
    # nudges on a selected item: place the gift, select it, Right / Shift+Left
    D.key("Enter")
    n = D.scene()["n"]
    D.key("Escape")
    it = D.scene()["items"][-1]
    D.click_at(*item_centre(D, it))
    s = D.word("_xt_sel")
    x0 = it["x"]
    press(D, "ArrowRight", False)
    x1 = [i for i in D.scene()["items"] if i["slot"] == it["slot"]][0]["x"]
    press(D, "ArrowLeft", True)
    x2 = [i for i in D.scene()["items"] if i["slot"] == it["slot"]][0]["x"]
    rep["nudge"] = dict(sel=s, x0=x0, after_right=x1, after_shift_left=x2, n=n)
    check("a selected item: Right nudges 1 px", x1 == x0 + 1, rep["nudge"])
    check("a selected item: Shift+Left nudges 8 px", x2 == x1 - 8, rep["nudge"])
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
