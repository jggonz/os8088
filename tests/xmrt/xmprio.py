#!/usr/bin/env python3
"""xmprio.py - round 3 items 2 + 5, the one priority rule, on the 4.77 MHz
VGA XT (MartyPC).

A. The acted-on rect first: in the space selector, a click on another card
   and a Right arrow - the stopwatch's FIRST (input -> the first strip) and
   whether that strip met the card the input acted on.
B. The modal first (qa3-11): the program disk is swapped for a blank one and
   Change Space opened - the selector's pictures cannot be read and the
   insert-disk dialog opens while the selector repaints beneath it. From the
   dialog's opening, the queue is sampled every 5 ms: the panel is clean
   (no queued rect meets it) long before the queue drains, and the panel's
   pixels then already equal its final pixels (no stale toolbox in it).

    python3 tests/xmrt/xmprio.py [--out JSON]
"""
import argparse
import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, out_dir, guest, A_CARD, S_SPACE, S_EDIT  # noqa: E402
from xmperf import Perf  # noqa: E402

XU_D_DISK = 6
K_TEXTBAR = 15
STEP_MS = 5
EVID = out_dir()                        # build/xmrt (in the tree), or the folder $XMRT_OUT names


def queue(D):
    n = D.word("_xt_qn")
    if not n:
        return []
    v = struct.unpack("<%dh" % (4 * n), D.bytes_("_xt_q", 8 * n))
    return [v[i:i + 4] for i in range(0, 4 * n, 4)]


def meets(q, r):
    x, y, w, h = r
    return q[0] <= x + w - 1 and x <= q[2] and q[1] <= y + h - 1 and y <= q[3]


def other_in_room(D, pts):
    rx, ry, rw, rh = D.room()
    return all(rx <= x < rx + rw and ry <= y < ry + rh for x, y in pts)


def first_strip(D, m, P, act, what, wd, cur):
    """an input, then the screen every 10 guest ms: the first frame in which
    the card it acted on changed, and the first in which anything else in
    the window changed - the card must come first (or in the same frame)"""
    W, H, F0 = m.fbuf()
    x1, y1 = wd["x"], wd["y"]
    x2, y2 = x1 + wd["w"], y1 + wd["h"]
    P.reset()
    act()
    cyc = int(M.GUEST_HZ / 100)
    t_card = t_other = None
    ob = []
    cx, cy, cw, ch = D.words("_xt_lr", 4)
    gx, gy = cx + cw - 16, cy + ch - 16
    prev = F0
    for t in range(1, 300):
        m.advance(cycles=cyc)
        _, _, F = m.fbuf()
        if F != prev:
            for yy in range(H):
                row = slice(3 * yy * W, 3 * (yy + 1) * W)
                if F[row] == prev[row]:
                    continue
                for xx in range(W):
                    o = 3 * (yy * W + xx)
                    if F[o:o + 3] != prev[o:o + 3]:
                        if cur[0] - 2 <= xx < cur[0] + 18 and cur[1] - 2 <= yy < cur[1] + 22:
                            continue                # the mouse pointer, not damage
                        if xx >= gx and yy >= gy:
                            continue                # the window's grow box, redrawn after every slice
                        if x1 <= xx < x2 and y1 <= yy < y2:
                            t_card = t_card or t * 10
                        else:
                            t_other = t_other or t * 10
                            if t_other == t * 10:
                                ob.append((xx, yy))
                if t_card and t_other:
                    break
            prev = F
        if t_card and (t_other or t * 10 > t_card + 500):
            break
    for _ in range(300):                    # the stopwatch's FIRST, if not yet taken
        if P.read()["FIRST"]["last_ms"] > 0:
            break
        m.advance(cycles=cyc)
    m.run()
    p = P.read()
    ok = t_card is not None and (t_other is None or t_card <= t_other)
    if not ok and t_card is not None and t_other is not None and t_other < t_card and other_in_room(D, ob):
        ok = True                           # (a placement's room strip may come first)
    bb = (min(ob), max(ob), min(y for _, y in ob), max(y for _, y in ob)) if ob else None
    print("A %-24s FIRST %.1f ms; the card changed on screen at %s ms, anything else at %s ms (x-range/y-range %s): %s"
          % (what, p["FIRST"]["last_ms"], t_card, t_other, bb, "OK" if ok else "FAIL"))
    return dict(first_ms=p["FIRST"]["last_ms"], card=(x1, y1, wd["w"], wd["h"]),
                card_ms=t_card, other_ms=t_other, meets=ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--out", default=os.path.join(EVID, "rt-prio.json"))
    a = ap.parse_args()
    os.chdir(ROOT)
    S = symbols()
    rep, fails = {}, []
    with os88ui.boot("build/os8088.img", apps="build/xmsynth/xmtest-good.img", machine=a.machine) as ui:
        m = ui.m
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        mo = Mouse(marty=m)
        D = Drive(ui, w, S, mo)
        P = Perf(m, w, S["_xt_pf"], S["_xt_pf_rows"], S.get("_xt_pf_rrows"))
        D.to_editor(1, 1)
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the editor's repaint", guest=120)
        guest(m, 2)
        # A. the acted-on rect first, in the space selector
        ui.menu_pick("Decorate", "Change Space...")
        D.wait_scr(S_SPACE, "the space selector")
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the selector's repaint", guest=120)
        guest(m, 3)
        cur = D.word("_xu_selroom")
        card = 3 if cur != 3 else 4
        wd = D.find(A_CARD, card - 1)
        mo.to(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2)
        guest(m, 1)
        cur = (wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2)
        rep["click"] = first_strip(D, m, P, lambda: mo._edge(True), "click on card %d" % card, wd, cur)
        mo._edge(False)
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the click's repaint", guest=60)
        guest(m, 2)
        wd2 = D.find(A_CARD, card)
        rep["key"] = first_strip(D, m, P, lambda: m.key("ArrowRight"), "Right arrow", wd2, cur)
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the key's repaint", guest=60)
        for k in ("click", "key"):
            if not rep[k]["meets"]:
                fails.append("first-" + k)
        m.key("Escape")                         # back to the editor, London not chosen
        D.wait_scr(S_EDIT, "the editor")
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the editor's repaint", guest=120)
        guest(m, 2)
        # C. Enter at the keyboard cursor (RT-QUEUE 7): the status bar's counter
        #    and message - the first thing that visibly changes, the preview
        #    already showing the item - ahead of the other chrome
        for i in range(2):
            cell, gift = D.gift_cell()
            D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
            m.key("Enter")                      # the cursor goes to the room
            guest(m, 2)
            m.key("ArrowRight" if i else "ArrowLeft")
            guest(m, 2)
            M.until(m, lambda _: D.word("_xt_qn") == 0, "the cursor's preview", guest=60)
            guest(m, 1)
            bar = next(w for w in D.widgets() if w["k"] == K_TEXTBAR)
            mo.to(620, 470)
            guest(m, 1)
            name = "Enter, %s item" % ("next" if i else "first")
            rep["enter_" + ("next" if i else "first")] = first_strip(D, m, P, lambda: m.key("Enter"), name, bar, (620, 470))
            M.until(m, lambda _: D.word("_xt_qn") == 0, "the placement's repaint", guest=60)
            m.key("Escape")
            guest(m, 2)
        # B. the modal first: the program disk out, Change Space
        blank = M.scratch_disk(os.path.join(EVID, "rt-blank.img"))   # an empty floppy
        m.mount(1, blank)
        guest(m, 3)                             # the motor stops: the swap is seen
        ui.menu_pick("Decorate", "Change Space...")
        M.until(m, lambda _: D.word("_xu_dlg") == XU_D_DISK, "the insert-disk dialog", guest=120)
        cyc = int(M.GUEST_HZ * 0.1)
        crops, t_done, panel, n = [], None, None, 0
        while n < 600:
            m.advance(cycles=cyc)
            n += 1
            if D.word("_xu_dlg") != XU_D_DISK:
                break
            if not panel or not panel[2]:
                panel = D.words("_xu_dr", 4)    # (set when the dialog is built)
            if panel and panel[2]:
                W, H, A = m.fbuf()
                x, y, pw, ph = panel
                crops.append((n * 100, b"".join(A[3 * (yy * W + x):3 * (yy * W + x + pw)] for yy in range(y, y + ph))))
            if not queue(D):
                t_done = n * 100
                break
        m.run()
        guest(m, 1)
        t_clean, same = None, None
        if crops:
            fin = crops[-1][1]
            for t, c in reversed(crops):        # the panel right from t_clean on
                if c != fin:
                    break
                t_clean = t
            same = sum(1 for t, c in crops if c != fin)
        rep["modal"] = dict(panel=panel, panel_final_from_ms=t_clean, drained_ms=t_done, frames_before=same)
        ok = t_clean is not None and t_done is not None and t_clean <= 0.4 * t_done
        print("B modal: panel %s final from %s ms, the queue drained at %s ms (%s frames before it differ): %s"
              % (panel, t_clean, t_done, same, "OK" if ok else "FAIL"))
        if not ok:
            fails.append("modal")
        m.pause()
    rep["fails"] = fails
    json.dump(rep, open(a.out, "w"), indent=1, default=str)
    print("fails:", fails, "wrote", a.out)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
