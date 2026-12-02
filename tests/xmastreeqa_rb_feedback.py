#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_rb_feedback.py - qa1-15 and the placement chrome, fix round B,
on the 4.77 MHz VGA XT (MartyPC os8088_xt_vga_144).

THE MACHINE STAYS PAUSED while it is measured: each step is one
`advance(cycles=...)` (it ends stopped) followed by a framebuffer read, and
every time is a difference of the guest's own cycle counter, so host load and
the host round trip add nothing. (xmastreeqa_feedback.py, which gave the
first-pass 180 ms, resumed the machine between its 20 ms steps - its numbers
carry up to one free-running round trip each; this script replaces it.)

t0 for a key = the cycle the make code was delivered (m.key on a paused
machine). t0 for a click = the cycle the press packet was sent to the serial
mouse (input log); the 3-byte packet at 1200 baud takes ~25 ms of that, as on
a real mouse. Reported per input: first changed pixel anywhere in the window,
first in the room, the last change in the room and in the chrome (panel,
toolbar, status bar), and when the package went idle."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "xmrt"))
from xmperf import Perf  # noqa: E402

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rb-feedback.json")
HZ = M.GUEST_HZ
rep = {"runs": []}


def cyc(m):
    return int(m.status()["cycles"])


def fb(m):
    w, h, px = m.fbuf()
    return np.frombuffer(px, dtype=np.uint8).reshape(h, w, 3).copy()


def regions(D):
    lr = [D.words("_xt_lr", 4, i * 4) for i in range(5)]
    return {"room": lr[1], "panel": lr[2], "toolbar": lr[3], "status": lr[4]}


def follow(D, name, t0, base, limit=4.0, quiet=0.4, btn=False, P=None):
    """advance paused; return the timings (ms from t0)"""
    m = D.m
    btn_at = None
    steps, last_any = [], None
    R = regions(D)
    first = first_room = None
    last = {k: None for k in R}
    idle_at = None
    prev = base
    while True:
        st = 0.005 if (cyc(m) - t0) / HZ < 0.5 else 0.02
        m.advance(cycles=int(HZ * st))
        t = (cyc(m) - t0) / HZ * 1000
        img = fb(m)
        d = (img != prev).any(-1)
        if d[20:454].any():
            ys_, xs_ = np.nonzero(d[20:454])
            if len(steps) < 80:
                steps.append((round(t, 1), int(xs_.min()), int(ys_.min()) + 20, int(xs_.max()), int(ys_.max()) + 20,
                              int(d[20:454].sum())))
            last_any = round(t, 1)
            if first is None:
                first = round(t, 1)
            for k, (x, y, w, h) in R.items():
                if d[y:y + h, x:x + w].any():
                    last[k] = round(t, 1)
                    if k == "room" and first_room is None:
                        first_room = round(t, 1)
        prev = img
        if btn and btn_at is None and D.mo.where()[2] & 1:
            btn_at = round(t, 1)
        if idle_at is None and D.idle():
            idle_at = round(t, 1)
        quiet_for = t - max([v for v in last.values() if v is not None] + [first or 0])
        if idle_at is not None and quiet_for >= quiet * 1000:
            break
        if t > limit * 1000:
            break
    chrome = max([last[k] for k in ("panel", "toolbar", "status") if last[k] is not None] or [0]) or None
    pf = P.read() if P else {}
    r = dict(name=name, first_ms=first, first_room_ms=first_room, last=last, chrome_done_ms=chrome,
             idle_ms=idle_at, kernel_btn_ms=btn_at, last_any_ms=last_any, steps=steps,
             pkg_first_ms=pf.get("FIRST", {}).get("last_ms"), pkg_done_ms=pf.get("DONE", {}).get("last_ms"))
    rep["runs"].append(r)
    print("%-34s first %6s  room %6s  room-done %6s  chrome-done %6s  idle %6s  btn %6s  pkgFIRST %6s pkgDONE %6s  %s" % (
        name, first, first_room, last["room"], chrome, idle_at, btn_at, r["pkg_first_ms"], r["pkg_done_ms"],
        {k: v for k, v in last.items() if k != "room"}), flush=True)
    return r


def perf(D):
    return Perf(D.m, D.win, D.S["_xt_pf"], D.S["_xt_pf_rows"])


def key(D, name, k, limit=4.0, park=True):
    m = D.m
    if park:
        D.mo.to(620, 470)
    D.drain(); guest(m, 0.5)
    m.pause()
    P = perf(D); P.reset()
    base = fb(m)
    m.key(k, up=False)                 # the make code, on the paused machine
    t0 = cyc(m)
    m.advance(cycles=int(HZ * 0.06))
    m.key(k, down=False)               # the break 60 ms on: a typist's tap
    r = follow(D, name, t0, base, limit, P=P)
    m.run()
    return r


def click(D, name, x, y, limit=4.0):
    """the press packet is sent on the PAUSED machine and the guest is then
    advanced in steps - it services the UART as it runs; the kernel's
    published button says when the press was decoded"""
    m = D.m
    D.mo.to(x, y)
    guest(m, 0.8); D.drain(); guest(m, 0.5)
    m.pause()
    P = perf(D); P.reset()
    base = fb(m)
    m.mouse(0, 0, l=True)
    t0 = cyc(m)
    r = follow(D, name, t0, base, limit, btn=True, P=P)
    m.mouse(0, 0, l=False)
    m.run()
    guest(m, 0.3)
    if D.mo.where()[2] & 1:
        D.mo._edge(False)
    return r


def calibrate(D):
    """key delivery on a paused machine: Shift's make code to the BIOS
    shift flag (0040:0017 bit 1) in 1 ms steps"""
    m = D.m
    m.pause()
    m.key("ShiftLeft", up=False)
    t0 = cyc(m)
    at = None
    for _ in range(100):
        m.advance(cycles=int(HZ * 0.001))
        if m.read(0x417, 1)[0] & 2:
            at = round((cyc(m) - t0) / HZ * 1000, 1)
            break
    m.key("ShiftLeft", down=False)
    m.run()
    rep["calibrate_shift_flag_ms"] = at
    print("calibrate: Shift make -> BIOS flag in %s ms" % at, flush=True)


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "w"); D.drain()
        D.click(A_NEW, settle=1.5)
        D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
        D.mo.to(620, 470)
        calibrate(D)
        for i in range(3):
            key(D, "space selector Right #%d" % (i + 1), "ArrowRight")
        choose(D, 4, S_TREE)
        D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
        for i in range(3):
            key(D, "tree selector Right #%d" % (i + 1), "ArrowRight")
        for _ in range(3):
            D.key("ArrowLeft", 0.3)
        choose(D, 1, S_EDIT); D.drain(180)
        guest(m, 3)
        tx, ty = D.tree_xy()
        gw, gh, cells = D.canopy()
        spots = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh * 0.6))
        picks = [spots[0], spots[40], spots[80]]
        D.pick(1)                                            # Bauble
        for i, c in enumerate(picks):
            x, y = D.disp(tx + c[0] * 4 + 2, ty + c[1] * 4 + 2)
            click(D, "click: bauble on the tree #%d" % (i + 1), x, y)
        n_after = D.scene()["n"]
        rep["baubles_placed"] = n_after
        D.pick(20)                                           # Gift box
        rx, ry, rw, rh = D.room()
        for i, fx in enumerate((60, 330, 390)):
            x, y = D.disp(fx, 300)
            click(D, "click: gift on the floor #%d" % (i + 1), x, y)
        rep["after_gifts"] = D.scene()["n"]
        # Enter at the keyboard cursor
        D.key("Escape", 0.5)
        D.pick(1)
        D.key("Enter", 0.8)                                  # Enter on the focused cell: cursor to the tree
        rep["kcur"] = (D.word("_xu_kcur"), D.word("_xu_kx"), D.word("_xu_ky"))
        for i in range(3):
            for _ in range(12):
                D.key("ArrowDown", 0.15)
            key(D, "Enter: bauble at the cursor #%d" % (i + 1), "Enter")
        rep["after_enter"] = D.scene()["n"]
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    print("placed: baubles %s, after gifts %s, after Enter %s, kcur %s" % (
        rep.get("baubles_placed"), rep.get("after_gifts"), rep.get("after_enter"), rep.get("kcur")))


if __name__ == "__main__":
    main()
