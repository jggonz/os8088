#!/usr/bin/env python3
"""xmfx.py - qa1-17 on the 4.77 MHz VGA XT (MartyPC): Snow (and Fire) at a
given quality must never repaint the whole window, and the dots must move.

The editor (Kyiv, Classic Fir), quality forced (3 = High), Snow and Fire on,
then 12 guest s sampled every 0.1 s: the effects phase, the render queue
(count and rows). A whole-window repaint shows as the queue jumping past 800
rows; the dots must advance at least every 0.5 s; the music tick gap is the
stopwatch's TICK max over the window.

The row `xmastreefx` (tests/suite.py) gates High: at least --min-steps (20)
steps in the 12 s, no whole-window repaint, the dots never still for more
than 0.5 s. Measured at 82e466a06: 26 steps, 0 repaints; the head before
qa1-17 (e5fceffe7) gave 2 steps and 2 whole-window repaints - the red run.

    python3 tests/xmrt/xmfx.py [--q 3] [--min-steps 20] [--out JSON]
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
from xmdrive import Drive, symbols, guest, need, APPS, A_SNOW, A_FIRE, A_TAB, TAB_ROOM  # noqa: E402
from xmperf import Perf  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--q", type=int, default=3)
    ap.add_argument("--min-steps", type=int, default=20)
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--out")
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
        D.click(A_SNOW, settle=1)
        if D.find(A_FIRE) is not None:
            D.click(A_FIRE, settle=1)
        mo.to(620, 470)
        guest(m, 3)
        P.reset()
        out = []
        for i in range(120):
            m.advance(cycles=int(M.GUEST_HZ * 0.1))
            qn = D.word("_xt_qn")
            q = D.words("_xt_q", 4 * max(qn, 1))
            rows = sum(q[j * 4 + 3] - q[j * 4 + 1] + 1 for j in range(qn))
            out.append(dict(t=round((i + 1) * 0.1, 1), phase=D.word("_xt_fx_phase"), qn=qn, rows=rows))
        m.run()
        p = P.read()
    full = sum(1 for x, y in zip(out, out[1:]) if y["rows"] >= 800 and x["rows"] < 800)
    steps = out[-1]["phase"] - out[0]["phase"]
    still, run = 0, 0
    for x, y in zip(out, out[1:]):
        run = run + 1 if y["phase"] == x["phase"] else 0
        still = max(still, run)
    rep = dict(q=a.q, steps_12s=steps, full_repaints_12s=full, longest_still_s=round(still * 0.1, 1),
               max_qn=max(s["qn"] for s in out), max_rows=max(s["rows"] for s in out),
               tick_max_ms=p["TICK"]["max_ms"], strip_max_ms=p["STRIP"]["max_ms"], samples=out)
    ok = full == 0 and still * 0.1 <= 0.5 and steps >= a.min_steps
    rep["ok"] = ok
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print("q %d: %d steps in 12 s (at least %d), %d whole-window repaints, dots still for %.1f s at most, queue max %d rects / %d rows, "
          "tick gap %.1f ms, strip %.1f ms: %s" % (a.q, steps, a.min_steps, full, still * 0.1, rep["max_qn"], rep["max_rows"],
                                                  rep["tick_max_ms"], rep["strip_max_ms"], "OK" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
