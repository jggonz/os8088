#!/usr/bin/env python3
"""xmperf.py - the Gate B slice measured on MartyPC's 4.77 MHz VGA XT.

    python3 tests/xmrt/xmperf.py [--apps IMG] [--out JSON]

Runtime lane, a design-deciding measurement (XMASTREE-SPEC 2, 7.3; the slice
budget XT_SLICE_PIT is the number it decides). It reads the package's own
stopwatch, `_xt_pf` (apps/xmastree/xt_native.inc: {mark, last, max} x 8 in
838 ns units of pit_now), through os88marty.pkg_read - no breakpoint, no
pause in the measured work - after driving the slice's temporary keys:

  launch        LOAD (Kyiv + Classic Fir from XMBASE.XPK), FULL first paint
  (music)       on by default once the first room is in (the PC speaker here)
  P             a whole-window repaint WITH music: FULL, SLICE max, TICK max
  2 + click     a gift placed on the floor: FIRST (feedback), DONE
  R             room change to London: LOAD, DONE
  S + 6 s       snow on (Low tier on an 8088): SLICE max, TICK max
It also reports the package's image/bss/overlay and the claims it holds.
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import heapmap  # noqa: E402
from os88mouse import Mouse  # noqa: E402

PIT_NS = 838.0965
SLOTS = ("INPUT", "FIRST", "DONE", "SLICE", "TICK", "FULL", "LOAD", "TICKLOAD")
ACCUM = ("COMPOSE", "UI", "OUT", "GAP")          # slots 9..12: {sum, count}


def symbols():
    """NASM's map of the exact build/xmastree.bin (proved byte-identical)."""
    with tempfile.TemporaryDirectory() as tmp:
        mp, binary = os.path.join(tmp, "map"), os.path.join(tmp, "x.bin")
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", "build/",
                        "--before", "[map all %s]" % mp, "-o", binary,
                        "apps/xmastree/xmastree.asm"], cwd=ROOT, check=True)
        assert open(binary, "rb").read() == open(os.path.join(ROOT, "build/xmastree.bin"), "rb").read(), \
            "the map describes a different build/xmastree.bin"
        out = {}
        for line in open(mp).read().splitlines():
            m = re.fullmatch(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)\s*", line)
            if m:
                out[m[3]] = int(m[1], 16)
    return out


def ms(units):
    return round(units * PIT_NS / 1e6, 2)


class Perf:
    def __init__(self, m, win, off, rows):
        self.m, self.win, self.off, self.rows = m, win, off, rows

    def read(self):
        raw = M.pkg_read(self.m, self.win, self.off, 13 * 12)
        out = {}
        for i, name in enumerate(SLOTS):
            mk, last, mx = struct.unpack_from("<III", raw, i * 12)
            out[name] = {"last_ms": ms(last), "max_ms": ms(mx)}
        for i, name in enumerate(ACCUM):
            mk, tot, n = struct.unpack_from("<III", raw, (9 + i) * 12)
            out[name] = {"sum_ms": ms(tot), "count": n}
        out["rows"] = struct.unpack("<H", M.pkg_read(self.m, self.win, self.rows, 2))[0]
        return out

    def reset(self):
        """zero every last, max, sum and count (a paused write: os88marty's Pkg.write)"""
        pk = M.Pkg(self.m, self.win)
        for i in range(13):
            pk.write(self.off + i * 12 + 4, b"\0" * 8)   # last (sum) and max (count)
        pk.write(self.rows, b"\0\0")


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
        P = Perf(m, w, pf, syms["_xt_pf_rows"])
        M.until(m, lambda _: P.read()["FULL"]["last_ms"] > 0 and P.read()["LOAD"]["last_ms"] > 0,
                "the first room to load and paint", guest=180)
        guest(m, 3)
        rep["launch"] = P.read()
        mo = Mouse(marty=m)
        guest(m, 2)                             # the radio is on by default
        P.reset()
        ui.press("KeyP")                        # whole-window repaint
        M.until(m, lambda _: P.read()["FULL"]["last_ms"] > 0, "the full repaint", guest=120)
        rep["full_repaint_with_music"] = P.read()
        P.reset()
        ui.press("Digit2")                      # the gift tool
        guest(m, 1)
        cx, cy = 330, 320                       # the floor, right of the tree
        mo.to(cx, cy)
        guest(m, 1)
        P.reset()
        mo.click(cx, cy)
        guest(m, 3)
        rep["placement_gift"] = P.read()
        ui.press("Digit0")
        guest(m, 1)
        P.reset()
        ui.press("KeyR")                        # London
        guest(m, 15)
        rep["room_change_london"] = P.read()
        P.reset()
        ui.press("KeyS")                        # snow
        guest(m, 6)
        rep["snow_6s"] = P.read()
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
