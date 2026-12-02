#!/usr/bin/env python3
"""xmtype.py - qa1-14: a key typed into the Save dialog's name field, on the
4.77 MHz VGA XT, with the effects off, then with Snow at High quality.

For each key: the guest time from the key to its echo in the field (the
name buffer holds it and the queue has drained: the stopwatch's DONE span,
INPUT -> drained) and what the drawing cost (rows, compose / UI / out). The
targets (DECISIONS qa1-14): key to echo <= 150 ms at any effects setting;
nine letters typed at 5 keys/s lose none.

The row `xmastreetype` (tests/suite.py) gates exactly that, with the effects
off and with Snow at High, plus the effects standing still under the dialog
and moving again after it. The echo is the package's own stopwatch, pit_now
in guest time, so host load cannot move it.

    python3 tests/xmrt/xmtype.py [--limit-ms 150] [--out JSON]
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmdrive import Drive, symbols, guest, need, APPS, A_SNOW, A_TAB, TAB_ROOM  # noqa: E402
from xmperf import Perf  # noqa: E402

XU_D_SAVE = 1
XT_Q_HIGH = 3


def name(D):
    return D.bytes_("_xu_name", 16).split(b"\0")[0].decode("latin-1")


def type_keys(ui, D, m, P, letters, label, rep):
    rows = []
    for ch in letters:
        before = name(D)
        P.reset()
        ui.press("Key" + ch.upper(), done=False)
        M.until(m, lambda _: name(D) == before + ch.lower() or name(D) == before + ch.upper(),
                "the echo of %s" % ch, guest=30)
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the field's strip drained", guest=30)
        p = P.read()
        r = {"key": ch, "echo_ms": p["DONE"]["last_ms"], "first_ms": p["FIRST"]["last_ms"],
             "rows": p["rows"], "compose": p["COMPOSE"]["sum_ms"], "ui": p["UI"]["sum_ms"],
             "out": p["OUT"]["sum_ms"], "slices": p["SLICE"]["max_ms"], "strip_max": p["STRIP"]["max_ms"]}
        rows.append(r)
        print("  %-10s %s: echo %7.1f ms first %7.1f | rows %4d compose %6.1f ui %6.1f out %6.1f strip max %6.1f"
              % (label, ch, r["echo_ms"], r["first_ms"], r["rows"], r["compose"], r["ui"], r["out"], r["strip_max"]))
    rep[label] = rows
    # a burst at 5 keys/s: nine letters, none lost
    start = name(D)
    for ch in "pinesnowx":
        ui.press("Key" + ch.upper(), done=False)
        guest(m, 0.2)
    try:
        M.until(m, lambda _: len(name(D)) >= min(15, len(start) + 9), "nine letters", guest=60)
        lost = 0
    except M.MartyError:
        lost = min(15, len(start) + 9) - len(name(D))
    rep[label + "_burst"] = {"before": start, "after": name(D), "lost": lost}
    print("  %-10s burst of 9 at 5/s: %r -> %r, lost %d" % (label, start, name(D), lost))
    for _ in range(len(name(D)) - len(start)):
        ui.press("Backspace", done=False)
        guest(m, 0.4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--limit-ms", type=float, default=150.0)
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--out")
    a = ap.parse_args()
    os.chdir(ROOT)
    need()
    syms = symbols()
    rep = {"machine": a.machine}
    with os88ui.boot("build/os8088.img", apps=a.apps, machine=a.machine, quick=True) as ui:
        m = ui.m
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        D = Drive(ui, w, syms, Mouse(marty=m))
        P = Perf(m, w, syms["_xt_pf"], syms["_xt_pf_rows"], syms.get("_xt_pf_rrows"))
        D.to_editor(1, 1)
        guest(m, 20)
        ui.menu_pick("File", "Save Scene...")
        M.until(m, lambda _: D.word("_xu_dlg") == XU_D_SAVE, "the Save dialog", guest=30)
        guest(m, 6)
        for _ in range(16):                     # an empty field: room for the burst
            ui.press("Backspace", done=False)
            guest(m, 0.3)
        guest(m, 4)
        type_keys(ui, D, m, P, "abc", "still", rep)
        ui.press("Escape", done=False)          # close: Snow is on the Room tab
        guest(m, 4)
        D.click(A_TAB, TAB_ROOM)
        M.Pkg(m, w).write(syms["_xt_quality"], bytes([XT_Q_HIGH, 0]))
        D.click(A_SNOW, settle=4)
        ui.menu_pick("File", "Save Scene...")
        M.until(m, lambda _: D.word("_xu_dlg") == XU_D_SAVE, "the Save dialog", guest=30)
        guest(m, 6)
        for _ in range(16):
            ui.press("Backspace", done=False)
            guest(m, 0.3)
        guest(m, 4)
        type_keys(ui, D, m, P, "abc", "snow-high", rep)
        # ruling 2: the effects stand still under the dialog, and move again after it
        ph0 = D.word("_xt_fx_phase"); guest(m, 3); ph1 = D.word("_xt_fx_phase")
        ui.press("Escape", done=False)
        M.until(m, lambda _: D.word("_xu_dlg") == 0, "the dialog to close", guest=30)
        guest(m, 3); ph2 = D.word("_xt_fx_phase")
        rep["fx_frozen"] = {"in_dialog": [ph0, ph1], "after": ph2}
        print("  effects phase under the dialog %d -> %d (3 s), after it %d" % (ph0, ph1, ph2))
        if ph1 != ph0 or ph2 == ph1:
            rep["fx_fail"] = 1
        m.pause()
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    worst = max(r["echo_ms"] for k in ("still", "snow-high") for r in rep[k])
    lost = sum(rep[k + "_burst"]["lost"] for k in ("still", "snow-high"))
    first = max(r["first_ms"] for k in ("still", "snow-high") for r in rep[k])
    fails = []
    for k in ("still", "snow-high"):
        for r in rep[k]:
            if r["echo_ms"] > a.limit_ms:
                fails.append("%s: key %s echoed after %.1f ms, over %.0f" % (k, r["key"], r["echo_ms"], a.limit_ms))
        if rep[k + "_burst"]["lost"]:
            b = rep[k + "_burst"]
            fails.append("%s: nine keys at 5/s lost %d (%r -> %r)" % (k, b["lost"], b["before"], b["after"]))
    if rep.get("fx_fail"):
        f = rep["fx_frozen"]
        fails.append("the effects phase under the dialog went %d -> %d and after it %d: they must stand "
                     "still under the dialog and move after it" % (f["in_dialog"][0], f["in_dialog"][1], f["after"]))
    print("worst echo %.1f ms (limit %.0f), keys lost %d, worst first feedback %.1f ms"
          % (worst, a.limit_ms, lost, first))
    for f in fails:
        print("FAIL", f)
    print("xmtype:", "FAIL" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
