#!/usr/bin/env python3
"""xmtype.py - qa1-14: a key typed into the Save dialog's name field, on the
4.77 MHz VGA XT, with the effects off, then with Snow at High quality.

For each key: the guest time from the key to its echo in the field (the
name buffer holds it and the queue has drained: the stopwatch's DONE span,
INPUT -> drained) and what the drawing cost (rows, compose / UI / out). The
targets (DECISIONS qa1-14): key to echo <= 150 ms at any effects setting;
nine letters typed at 5 keys/s lose none.

The row `xmastreetype` (tests/suite.py) gates, with the effects off and with
Snow at High (RT-QUEUE 14): the letter VISIBLE - the key's first strip, the
name field's own (the priority rule draws the focused widget first) -
<= 150 ms; everything the key repaints drained <= 250 ms (the first letter
into an empty name also un-greys Save: ~185 ms); nine keys none lost; the
effects stand still under the dialog and move after it. Once, the glass
proves the first strip carries the letter: the field's pixels have changed
by the moment the stopwatch closes FIRST. The echo is the package's own stopwatch, pit_now
in guest time, so host load cannot move it.

    python3 tests/xmrt/xmtype.py [--limit-ms 150] [--drain-ms 250] [--out JSON]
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
from xmdrive import Drive, symbols, out_path, guest, need, APPS, A_SNOW, A_TAB, TAB_ROOM  # noqa: E402
from xmperf import Perf  # noqa: E402

XU_D_SAVE = 1
A_FIELD = 30
XT_Q_HIGH = 3


def name(D):
    return D.bytes_("_xu_name", 16).split(b"\0")[0].decode("latin-1")


def field_px(m, wd):
    """the name field's pixels (its widget rect), from a paused frame"""
    m.pause()
    try:
        fw, _, px = m.fbuf()
    finally:
        m.run()
    return b"".join(px[((wd["y"] + y) * fw + wd["x"]) * 3:((wd["y"] + y) * fw + wd["x"] + wd["w"]) * 3]
                    for y in range(wd["h"]))


def glass_first(D, m, P, rep):
    """the proof on the glass (RT-QUEUE 14): the key's FIRST strip carries
    the letter - the field's pixels have changed by the moment the stopwatch
    closes FIRST (what else the key repaints may follow)"""
    step = int(M.GUEST_HZ * 0.005)
    for _ in range(200):                        # <= 1 s, 5 ms at a time
        m.advance(cycles=step)
        if P.read()["FIRST"]["last_ms"] > 0:
            break
    m.run()
    return D.word("_xt_qn")


def type_keys(ui, D, m, P, letters, label, rep):
    rows = []
    wd = D.find(A_FIELD)
    for ch in letters:
        before = name(D)
        P.reset()
        proof = before == "" and label == "still" and wd is not None
        if proof:
            px0 = field_px(m, wd)
        ui.press("Key" + ch.upper(), done=False)
        if proof:
            qn = glass_first(D, m, P, rep)
            px1 = field_px(m, wd)
            p = P.read()
            rep["glass"] = {"first_ms": p["FIRST"]["last_ms"], "field_changed": px1 != px0,
                            "queued_still": qn, "name": name(D)}
            print("  glass: at the first strip (%.1f ms) the field %s, %d rect(s) queued, name %r"
                  % (p["FIRST"]["last_ms"], "shows the letter (its pixels changed)" if px1 != px0
                     else "is UNCHANGED", qn, name(D)))
        M.until(m, lambda _: name(D) == before + ch.lower() or name(D) == before + ch.upper(),
                "the echo of %s" % ch, guest=30)
        M.until(m, lambda _: D.word("_xt_qn") == 0, "the field's strip drained", guest=30)
        p = P.read()
        r = {"key": ch, "drain_ms": p["DONE"]["last_ms"], "echo_ms": p["FIRST"]["last_ms"],
             "rows": p["rows"], "compose": p["COMPOSE"]["sum_ms"], "ui": p["UI"]["sum_ms"],
             "out": p["OUT"]["sum_ms"], "slices": p["SLICE"]["max_ms"], "strip_max": p["STRIP"]["max_ms"]}
        rows.append(r)
        print("  %-10s %s: echo (the field's strip) %7.1f ms, drained %7.1f | rows %4d compose %6.1f ui %6.1f out %6.1f strip max %6.1f"
              % (label, ch, r["echo_ms"], r["drain_ms"], r["rows"], r["compose"], r["ui"], r["out"], r["strip_max"]))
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
    ap.add_argument("--limit-ms", type=float, default=150.0, help="the letter visible (the field's strip)")
    ap.add_argument("--drain-ms", type=float, default=250.0, help="everything the key repaints, drained")
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--out", default=out_path("xmtype.json"))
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
        D.click(A_SNOW, settle=0)
        guest(D.m, 4)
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
    drain = max(r["drain_ms"] for k in ("still", "snow-high") for r in rep[k])
    fails = []
    for k in ("still", "snow-high"):
        for r in rep[k]:
            if not 0 < r["echo_ms"] <= a.limit_ms:
                fails.append("%s: key %s - its letter's strip after %.1f ms, limit %.0f" % (k, r["key"], r["echo_ms"], a.limit_ms))
            if not 0 < r["drain_ms"] <= a.drain_ms:
                fails.append("%s: key %s - drained after %.1f ms, limit %.0f" % (k, r["key"], r["drain_ms"], a.drain_ms))
    g = rep.get("glass")
    if not g or not g["field_changed"] or g["name"].lower() != "a":
        fails.append("the glass: at the first key's first strip the name field did not show the letter (%s)" % g)
        if rep[k + "_burst"]["lost"]:
            b = rep[k + "_burst"]
            fails.append("%s: nine keys at 5/s lost %d (%r -> %r)" % (k, b["lost"], b["before"], b["after"]))
    if rep.get("fx_fail"):
        f = rep["fx_frozen"]
        fails.append("the effects phase under the dialog went %d -> %d and after it %d: they must stand "
                     "still under the dialog and move after it" % (f["in_dialog"][0], f["in_dialog"][1], f["after"]))
    print("worst echo (the letter's strip) %.1f ms (limit %.0f), worst drain %.1f ms (limit %.0f), keys lost %d"
          % (worst, a.limit_ms, drain, a.drain_ms, lost))
    for f in fails:
        print("FAIL", f)
    print("xmtype:", "FAIL" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
