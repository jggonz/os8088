#!/usr/bin/env python3
"""xmfx.py - qa1-17 on the 4.77 MHz VGA XT (MartyPC): Snow (and Fire) at a
given quality must never repaint the whole window, and the dots must move.

The editor (Kyiv, Classic Fir), quality forced (3 = High), Snow and Fire on,
then 12 guest s sampled every 20 ms: the effects phase, the render queue
(count and rows). A whole-window repaint shows as the queue jumping past 800
rows; the dots must advance at least every 0.5 s; the music tick gap is the
stopwatch's TICK max over the window.

The row `xmastreefx` (tests/suite.py) gates High: at least --min-steps (20)
steps in the 12 s, no whole-window repaint, no more than 0.75 s between two
steps (to the sampler's 20 ms; RT-QUEUE 17: 0.56 s measured - the earlier
"0.5 s" was a round number a 0.1 s sampler could not tell from 0.56). Measured at 82e466a06: 26 steps, 0 repaints; the head before
qa1-17 (e5fceffe7) gave 2 steps and 2 whole-window repaints - the red run.

Then qa1-21's question (RT-QUEUE 16 (4)): the effects off, a gift on the
floor, Lights Steady, the radio paused - leave full screen (F then Esc, and
Alt+Enter twice) and wait until the render queue is EMPTY: the window must
equal the same window repainted whole (another window raised over it and
the app raised again), 0 differing pixels; and again after that other window
is dragged across the app and back (every pixel it no longer covers). A
picture taken while the queue still holds the exit's repaint is not a
verdict - qa1-21 was exactly that (its drain counted <= 6 queued rects as
idle while an effect was on).

    python3 tests/xmrt/xmfx.py [--q 3] [--min-steps 20] [--no-exit] [--negative] [--out JSON]
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, out_path, guest, need, APPS, A_SNOW, A_FIRE, A_TAB, TAB_ROOM  # noqa: E402
from xmperf import Perf  # noqa: E402

A_LIGHTS = 22
STEP = 0.02                             # the sampler, guest s
TAB_FX = 2


def empty(D, m):
    """the render queue empty and nothing loading, and still so 1 s later"""
    for _ in range(3):
        M.until(m, lambda _: D.word("_xt_qn") == 0 and D.word("_xt_loading") == 0,
                "the render queue to empty", guest=60)
        guest(m, 1)
        if D.word("_xt_qn") == 0:
            return
    raise SystemExit("the render queue never stayed empty")


def alt_enter(m):
    """Alt held, Enter tapped, Alt released - on the guest's clock"""
    m.key("AltLeft", down=True, up=False)
    guest(m, 0.25)
    m.key("Enter")
    guest(m, 0.2)
    m.key("AltLeft", down=False, up=True)
    guest(m, 0.6)


def frame(m):
    m.pause()
    try:
        return m.fbuf()
    finally:
        m.run()


def differ(fa, fb, box, hole=None):
    """pixels of box (x, y, w, h) that differ between two frames, and their
    bounding box; `hole` (x, y, w, h) is left out"""
    fw, _, a = fa
    b = fb[2]
    x0, y0, bw, bh = box
    n, bb = 0, None
    for y in range(y0, y0 + bh):
        o = (y * fw + x0) * 3
        ra, rb = a[o:o + bw * 3], b[o:o + bw * 3]
        if ra == rb:
            continue
        for i in range(bw):
            x = x0 + i
            if hole and hole[0] <= x < hole[0] + hole[2] and hole[1] <= y < hole[1] + hole[3]:
                continue
            if ra[i * 3:i * 3 + 3] != rb[i * 3:i * 3 + 3]:
                n += 1
                bb = (x, y, x, y) if bb is None else (min(bb[0], x), min(bb[1], y), max(bb[2], x), max(bb[3], y))
    return n, bb


def exits(ui, D, m, mo, negative=False):
    """qa1-21: the window after leaving full screen, against it repainted whole"""
    out, fails = {}, []
    if D.word("_xt_fx") & 0x03:                 # snow / fire still on: off, for a still picture
        D.click(A_TAB, TAB_ROOM)
        if D.word("_xt_fx") & 0x02 and D.find(A_SNOW) is not None:
            D.click(A_SNOW, settle=0)
            guest(D.m, 1)
        if D.word("_xt_fx") & 0x01 and D.find(A_FIRE) is not None:
            D.click(A_FIRE, settle=0)
            guest(D.m, 1)
    cell, _ = D.gift_cell()
    D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 1)
    fx, fy = D.floor()
    n0 = D.bytes_("_xt_nitems", 1)[0]
    D.click_at(fx, fy, 2)
    ui.press("Escape", done=False)              # drop the tool
    guest(m, 1)
    D.click(A_TAB, TAB_FX)
    if D.find(A_LIGHTS, 1) is not None:
        D.click(A_LIGHTS, 1)                    # Lights Steady
    ui.press("Space", done=False)               # the radio paused: its meter stands still
    mo.to(620, 470)                             # the pointer on the dock, off the window
    guest(m, 2)
    empty(D, m)
    out["scene"] = dict(items=[n0, D.bytes_("_xt_nitems", 1)[0]], fx=D.word("_xt_fx"), radio=D.word("_xa_st") & 0xFF)
    for how in ("F then Esc", "Alt+Enter twice"):
        if how == "F then Esc":
            ui.press("KeyF", done=False); guest(m, 2); empty(D, m); ui.press("Escape", done=False)
        else:
            alt_enter(m); guest(m, 2); empty(D, m)
            alt_enter(m)
        guest(m, 1)
        if not negative:                        # --negative: qa1-21's moment, the repaint still queued
            empty(D, m)
        w = ui.window("Christmas Tree Decorator")
        box = (w.x, w.y + 18, w.w, min(480, w.y + w.h) - (w.y + 18))
        a = frame(m)
        ui.raise_window(ui.window("Disk")); guest(m, 2)
        ui.raise_window(ui.window("Christmas Tree Decorator")); mo.to(620, 470); guest(m, 1); empty(D, m)
        b = frame(m)
        n, bb = differ(a, b, box)
        # the same after another window is dragged across the app and back,
        # against the frame taken with that window raised and not yet moved
        # (the app is then inactive: its grow box is drawn so)
        dk = ui.window("Disk")
        ui.raise_window(dk); mo.to(620, 470); guest(m, 1); empty(D, m)
        b = frame(m)
        ui.drag_window(dk, 160, 80); guest(m, 1)
        ui.drag_window(ui.window("Disk"), -160, -80)
        mo.to(620, 470); guest(m, 1); empty(D, m)
        dk = ui.window("Disk")
        c = frame(m)
        n2, bb2 = differ(c, b, box, hole=(dk.x - 4, dk.y - 4, dk.w + 12, dk.h + 12))
        ui.raise_window(ui.window("Christmas Tree Decorator")); mo.to(620, 470); guest(m, 1); empty(D, m)
        out[how] = dict(after_exit_px=n, bbox=bb, after_drag_px=n2, bbox_drag=bb2, window=box)
        print("%-16s the window after leaving full screen against it repainted whole: %d px %s; "
              "after a window dragged across and back: %d px %s" % (how, n, bb or "", n2, bb2 or ""))
        if n:
            fails.append("%s: %d pixels of the window differ from it repainted whole, at %s" % (how, n, bb))
        if n2:
            fails.append("%s: after a window dragged across and back, %d pixels differ, at %s" % (how, n2, bb2))
    return out, fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--q", type=int, default=3)
    ap.add_argument("--min-steps", type=int, default=20)
    ap.add_argument("--max-gap", type=float, default=0.75, help="guest s between two steps (0.46-0.48 usual, 0.62 the worst seen; a skipped step is ~0.9)")
    ap.add_argument("--no-exit", action="store_true", help="skip the full-screen exit check")
    ap.add_argument("--negative", action="store_true",
                    help="capture 1 s after the exit, the repaint still queued: the exit check must FAIL")
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--out", default=out_path("xmfx.json"))
    a = ap.parse_args()
    os.chdir(ROOT)
    need()
    S = symbols()
    with os88ui.boot("build/os8088.img", apps=a.apps, machine=a.machine, quick=True) as ui:
        m = ui.m
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        mo = Mouse(marty=m)
        D = Drive(ui, w, S, mo)
        P = Perf(m, w, S["_xt_pf"], S["_xt_pf_rows"], S.get("_xt_pf_rrows"))
        D.to_editor(1, 1)
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the editor's repaint", guest=120)
        D.click(A_TAB, TAB_ROOM)
        M.Pkg(m, w).write(S["_xt_quality"], bytes([a.q, 0]))
        D.click(A_SNOW, settle=0)
        guest(D.m, 1)
        if D.find(A_FIRE) is not None:
            D.click(A_FIRE, settle=0)
            guest(D.m, 1)
        mo.to(620, 470)
        guest(m, 3)
        P.reset()
        out = []
        for i in range(int(12 / STEP)):
            m.advance(cycles=int(M.GUEST_HZ * STEP))
            qn = D.word("_xt_qn")
            q = D.words("_xt_q", 4 * max(qn, 1))
            rows = sum(q[j * 4 + 3] - q[j * 4 + 1] + 1 for j in range(qn))
            out.append(dict(t=round((i + 1) * STEP, 2), phase=D.word("_xt_fx_phase"), qn=qn, rows=rows))
        m.run()
        p = P.read()
        ex, exf = ({}, []) if a.no_exit else exits(ui, D, m, mo, a.negative)
    full = sum(1 for x, y in zip(out, out[1:]) if y["rows"] >= 800 and x["rows"] < 800)
    steps = out[-1]["phase"] - out[0]["phase"]
    # the longest time between two steps, to the sampler's STEP: from the
    # sample where the phase moved to the sample where it moved next
    ch = [i for i in range(1, len(out)) if out[i]["phase"] != out[i - 1]["phase"]]
    still = max([(b - a_) * STEP for a_, b in zip(ch, ch[1:])] or [12.0])
    rep = dict(q=a.q, steps_12s=steps, full_repaints_12s=full, longest_still_s=round(still, 2),
               max_qn=max(s["qn"] for s in out), max_rows=max(s["rows"] for s in out),
               tick_max_ms=p["TICK"]["max_ms"], strip_max_ms=p["STRIP"]["max_ms"], samples=out)
    ok = full == 0 and still <= a.max_gap + 1e-6 and steps >= a.min_steps and not exf
    rep["exits"] = ex
    rep["ok"] = ok
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print("q %d: %d steps in 12 s (at least %d), %d whole-window repaints, between steps %.2f s at most (limit %.2f), queue max %d rects / %d rows, "
          "tick gap %.1f ms, strip %.1f ms: %s" % (a.q, steps, a.min_steps, full, still, a.max_gap, rep["max_qn"], rep["max_rows"],
                                                  rep["tick_max_ms"], rep["strip_max_ms"], "OK" if ok else "FAIL"))
    for f in exf:
        print("FAIL", f)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
