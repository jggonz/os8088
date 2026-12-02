#!/usr/bin/env python3
"""xmperf.py - XMASTREE measured on MartyPC's 4.77 MHz VGA XT.

    python3 tests/xmrt/xmperf.py [--apps IMG] [--out JSON]

Runtime lane, a design-deciding measurement (XMASTREE-SPEC 2, 7.3; the slice
budget XT_SLICE_PIT is the number it decides). It reads the package's own
stopwatch, `_xt_pf` (apps/xmastree/xt_native.inc: {mark, last, max} x 8 in
838 ns units of pit_now), through os88marty.pkg_read - no breakpoint, no
pause in the measured work - after driving the real UI from its own widget
table (tests/xmrt/xmdrive.py):

  New Scene     Welcome -> Kyiv -> Classic Fir: LOAD, FULL first paint
  F             full screen, the kernel repaints it whole: FULL, SLICE, TICK
  F             back to the window, the editor repainted whole
  (6 s idle)    the radio playing, no effects: room_rows must stay 0
  Change Space  -> London: LOAD, FIRST, DONE (the card click is the input)
  gift + click  the Room tab's first gift placed on the floor: FIRST, DONE
                (placement_gift = the FIRST item in a fresh scene, reported)
  click again   the same gift 48 px right, a scene that already has an item:
                FIRST, DONE (placement_next = the "next item", the 600 ms gate)
  Snow          the toolbox toggle + 6 s (Low tier on an 8088): SLICE, TICK
It also reports the package's image/bss/overlay and the claims it holds.
"""
import argparse
import json
import os

import struct

import sys


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import heapmap  # noqa: E402
from os88mouse import Mouse  # noqa: E402
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmdrive import Drive, symbols, S_SPACE, S_EDIT, A_SNOW  # noqa: E402

PIT_NS = 838.0965
SLOTS = ("INPUT", "FIRST", "DONE", "SLICE", "TICK", "FULL", "LOAD", "TICKLOAD")
ACCUM = ("COMPOSE", "UI", "OUT", "GAP")          # slots 9..12: {sum, count}



def ms(units):
    return round(units * PIT_NS / 1e6, 2)


class Perf:
    def __init__(self, m, win, off, rows, rrows=None, lng=None, nlng=None):
        self.m, self.win, self.off, self.rows, self.rrows = m, win, off, rows, rrows
        self.lng, self.nlng = lng, nlng

    def read(self):
        raw = M.pkg_read(self.m, self.win, self.off, 14 * 12)
        out = {}
        for i, name in enumerate(SLOTS):
            mk, last, mx = struct.unpack_from("<III", raw, i * 12)
            out[name] = {"last_ms": ms(last), "max_ms": ms(mx)}
        for i, name in enumerate(ACCUM):
            mk, tot, n = struct.unpack_from("<III", raw, (9 + i) * 12)
            out[name] = {"sum_ms": ms(tot), "count": n}
        mk, last, mx = struct.unpack_from("<III", raw, 13 * 12)
        out["STRIP"] = {"max_ms": ms(mx)}
        if self.lng is not None:
            nl = struct.unpack("<h", M.pkg_read(self.m, self.win, self.nlng, 2))[0]
            if nl > 0:
                v = struct.unpack("<%dh" % (6 * nl), M.pkg_read(self.m, self.win, self.lng, 12 * nl))
                out["long_strips"] = [dict(zip(("x", "y", "w", "rows", "chrome", "box"), v[i * 6:i * 6 + 6]))
                                      for i in range(nl)]
        out["rows"] = struct.unpack("<H", M.pkg_read(self.m, self.win, self.rows, 2))[0]
        if self.rrows is not None:
            out["room_rows"] = struct.unpack("<H", M.pkg_read(self.m, self.win, self.rrows, 2))[0]
        return out

    def reset(self):
        """zero every last, max, sum and count (a paused write: os88marty's Pkg.write)"""
        pk = M.Pkg(self.m, self.win)
        for i in range(14):
            pk.write(self.off + i * 12 + 4, b"\0" * 8)   # last (sum) and max (count)
        if self.nlng is not None:
            pk.write(self.nlng, b"\0\0")
        pk.write(self.rows, b"\0\0")
        if self.rrows is not None:
            pk.write(self.rrows, b"\0\0")


def heap(ui):
    """the claim table (tools/heapmap.Map), read paused and not compacting"""
    return M.heap_read(ui.m, lambda _: heapmap.Map(
        ui.m, {n: ui._S(n) for n in ("mem_base", "mem_top", "spl_live", "mem_tab")}))


def ours(before, after):
    """claims in `after` that `before` did not have: the package's own"""
    old = set((c.seg, c.para, c.own) for c in before.claims)
    return [{"seg": "%04X" % c.seg, "bytes": c.para * 16, "owner": "%04X" % c.own,
             "movable": not c.pinned} for c in after.claims
            if (c.seg, c.para, c.own) not in old]


def guest(m, secs):
    m.advance(cycles=int(M.GUEST_HZ * secs))
    m.run()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", default="build/xmsynth/xmtest-good.img")
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--out", default=os.path.expanduser("~/Repos/xmastree-logs/rt-perf.json"))
    a = ap.parse_args()
    os.chdir(ROOT)
    syms = symbols()
    pf = syms["_xt_pf"]
    rep = {"machine": a.machine, "apps": a.apps}
    with os88ui.boot("build/os8088.img", apps=a.apps, machine=a.machine) as ui:
        m = ui.m
        ui.open_drive("B")
        h0 = heap(ui)
        w = ui.open("XMASTREE.O88")
        P = Perf(m, w, pf, syms["_xt_pf_rows"], syms.get("_xt_pf_rrows"),
                 syms.get("_xt_pf_long"), syms.get("_xt_pf_nlong"))
        mo = Mouse(marty=m)
        D = Drive(ui, w, syms, mo)
        D.to_editor(1, 1)                       # New Scene, Kyiv, Classic Fir
        M.until(m, lambda _: P.read()["LOAD"]["last_ms"] > 0, "the first room to load", guest=120)
        guest(m, 20)                            # its slices drain; the radio is on by default
        rep["launch"] = P.read()
        P.reset()
        ui.press("KeyF")                        # full screen: the kernel repaints it whole
        M.until(m, lambda _: P.read()["FULL"]["last_ms"] > 0, "the full-screen repaint", guest=120)
        guest(m, 2)
        rep["full_repaint_fullscreen"] = P.read()
        P.reset()
        ui.press("KeyF")                        # back to the window: the editor repainted whole
        M.until(m, lambda _: P.read()["FULL"]["last_ms"] > 0, "the windowed repaint", guest=120)
        guest(m, 2)
        rep["full_repaint_window"] = P.read()
        P.reset()
        guest(m, 6)                             # idle, the radio playing, no effects
        rep["idle_6s"] = P.read()
        ui.menu_pick("Decorate", "Change Space...")
        D.wait_scr(S_SPACE, "the space selector")
        guest(m, 8)                             # the selector's own paint drains
        P.reset()
        D.choose(2, S_EDIT)                     # London: a pack load
        D.wait_scr(S_EDIT, "the editor in London")
        guest(m, 20)
        rep["room_change_london"] = P.read()
        cell, gift = D.gift_cell()
        guest(m, 3)
        D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        n0 = D.word("_xt_nitems")
        fx, fy = D.floor()
        mo.to(fx, fy)
        guest(m, 1)
        P.reset()
        mo.click(fx, fy)
        guest(m, 3)
        rep["placement_gift"] = P.read()
        rep["placement_gift"]["def"] = gift
        rep["placement_gift"]["items"] = [n0, D.word("_xt_nitems")]
        guest(m, 1)
        # the NEXT item: a scene that already has one (DECISIONS: the 600 ms
        # target is this one; the first item is reported, not gated)
        mo.to(fx + 48, fy)
        guest(m, 1)
        P.reset()
        mo.click(fx + 48, fy)
        guest(m, 3)
        rep["placement_next"] = P.read()
        rep["placement_next"]["items"] = [n0 + 1, D.word("_xt_nitems")]
        guest(m, 1)
        P.reset()
        if D.find(A_SNOW) is not None:
            D.click(A_SNOW, settle=6)            # snow on (Low tier on an 8088)
            rep["snow_6s"] = P.read()
        else:
            rep["snow_6s"] = "no Snow toggle on this layout's tab"
        claims = ours(h0, heap(ui))
        rep["claims"] = claims
        rep["claims_total_bytes"] = sum(c["bytes"] for c in claims)
        m.pause()
        rep["shot"] = "rt-perf-final.png"
        try:
            fw, fh, px = m.fbuf()
            M.write_png_rgb(os.path.expanduser("~/Repos/xmastree-logs/rt-shots/" + rep["shot"]), fw, fh, px)
        except Exception as e:                  # a screenshot is a bonus
            rep["shot"] = "not captured: %s" % e
    json.dump(rep, open(a.out, "w"), indent=1)
    for k, v in rep.items():
        if k == "claims":
            for c in v:
                print("  claim", c)
        elif isinstance(v, dict):
            print(k, {n: v[n] for n in v if not isinstance(v[n], dict) or any(v[n].values())})
    print("claims_total_bytes", rep.get("claims_total_bytes"))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
