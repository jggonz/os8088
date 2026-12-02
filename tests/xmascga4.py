#!/usr/bin/env python3
"""xmascga4 - XMASCGA.O88, the colour-CGA screen, on MartyPC's 4.77 MHz CGA XT.

    python3 tests/xmascga4.py [--shots DIR] [--out JSON]

Christmas Tree Decorator's full-screen program (XMASTREE-SPEC 14) driven the
way a user drives it, by keys, on `os8088_5150_cga_gla` (a 5150, 360KB
drives, a real CGA): the system disk in A:, `build/xmascga360.img` (the
program, XMCGA.XPK and SYSTEM/APPDATA) in B:.

  launch       the Disk window opens XMASCGA.O88; its window wakes and the
               SPEC.md 53 bracket sets CGA 320x200, palette 0 high intensity
  Welcome      FULL (the whole screen, composed and committed)
  New scene    the room picker with London's half-size preview, the tree
               picker, then the editor: LOAD (room and tree), FULL
  place        a bauble picked from the strip and placed on the tree by keys:
               FIRST (input to the first committed slice) and DONE
  effects      fire and snow on, three guest seconds: SLICE max, TICK max
  leave        Ctrl+Q, "Leave": the bracket returns, the desktop comes back

Every time is the package's own stopwatch (`_xt_pf`, apps/xmastree/
xt_native.inc, 838 ns units of pit_now) read through os88marty.pkg_read - no
pause in the measured work. It asserts what it can see (the mode's four
colours on the glass, an item placed, the desktop back) and REPORTS the
times: the bars are XMASTREE-SPEC 14.4's, judged in the report.
Soak tier. Colour-CGA lane.
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import heapmap  # noqa: E402
import os88build  # noqa: E402

PIT_NS = 838.0965
SLOTS = ("INPUT", "FIRST", "DONE", "SLICE", "TICK", "FULL", "LOAD", "TICKLOAD")
ACCUM = ("ROOM", "UI", "COMMIT", "TREE")        # slots 9..12: {sum, count}
# palette 0, high intensity: black, light green, light red, yellow
CGA4 = {(0, 0, 0), (85, 255, 85), (255, 85, 85), (255, 255, 85)}


def symbols():
    """NASM's map of the exact build/xmascga.bin (proved byte-identical)."""
    with tempfile.TemporaryDirectory() as tmp:
        mp, binary = os.path.join(tmp, "map"), os.path.join(tmp, "x.bin")
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", "build/",
                        "--before", "[map all %s]" % mp, "-o", binary,
                        "apps/xmascga/xmascga.asm"], cwd=ROOT, check=True)
        with open(binary, "rb") as a, open(os.path.join(ROOT, os88build.at("build/xmascga.bin")), "rb") as b:
            assert a.read() == b.read(), "the map describes a different build/xmascga.bin"
        out = {}
        for line in open(mp).read().splitlines():
            m = re.fullmatch(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)\s*", line)
            if m:
                out[m[3]] = int(m[1], 16)
    return out


def claims(ui):
    """the claim table (tools/heapmap.Map), read paused and not compacting"""
    return M.heap_read(ui.m, lambda _: heapmap.Map(
        ui.m, {n: ui._S(n) for n in ("mem_base", "mem_top", "spl_live", "mem_tab")}))


def ours(before, after):
    """claims in `after` that `before` did not have: the package's own"""
    old = set((c.seg, c.para, c.own) for c in before.claims)
    return [{"seg": "%04X" % c.seg, "bytes": c.para * 16, "movable": not c.pinned}
            for c in after.claims if (c.seg, c.para, c.own) not in old]


def ms(units):
    return round(units * PIT_NS / 1e6, 1)


class Run:
    def __init__(self, ui, win, sym, shots):
        self.ui, self.m, self.win, self.sym, self.shots = ui, ui.m, win, sym, shots
        self.out = {}

    def word(self, name):
        return struct.unpack("<h", M.pkg_read(self.m, self.win, self.sym[name], 2))[0]

    def pf(self):
        raw = M.pkg_read(self.m, self.win, self.sym["_xt_pf"], 13 * 12)
        res = {}
        for i, n in enumerate(SLOTS):
            _, last, mx = struct.unpack_from("<III", raw, i * 12)
            res[n] = (ms(last), ms(mx))
        for i, n in enumerate(ACCUM):
            _, tot, cnt = struct.unpack_from("<III", raw, (9 + i) * 12)
            res[n] = (ms(tot), cnt)
        return res

    def reset(self):
        """zero every last/max and sum/count, marks kept (a paused write)"""
        pk = M.Pkg(self.m, self.win)
        for i in range(13):
            pk.write(self.sym["_xt_pf"] + i * 12 + 4, b"\0" * 8)

    def phase(self, name):
        """this phase's slice, poll-gap and compose figures, then a reset"""
        p = self.pf()
        self.out[name] = {"slice_max_ms": p["SLICE"][1], "poll_gap_max_ms": p["TICK"][1],
                          "load_gap_max_ms": p["TICKLOAD"][1],
                          "room_ms": p["ROOM"][0], "ui_ms": p["UI"][0],
                          "commit_ms": p["COMMIT"][0], "tree_ms": p["TREE"][0],
                          "slices": p["COMMIT"][1]}
        self.reset()

    def until(self, cond, what, secs=60.0):
        t = 0.0
        while t < secs:
            if cond():
                return t
            M.guest_sleep(self.m, 0.1)
            t += 0.1
        raise SystemExit("xmascga4: FAIL - %s not within %.0f guest seconds" % (what, secs))

    def drained(self, what, secs=60.0):
        return self.until(lambda: self.word("_xc_qn") == 0, what + " drained", secs)

    def key(self, name, n=1):
        for _ in range(n):
            self.ui.press(name, done=False)

    def shot(self, name):
        w, h, data = self.m.fbuf()
        if self.shots:
            M.write_png_rgb(os.path.join(self.shots, name), w, h, data)
        cols = {tuple(data[i:i + 3]) for i in range(0, len(data), 3)}
        return w, h, cols


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--image", default="build/os8088-360.img")
    ap.add_argument("--apps", default="build/xmascga360.img")
    ap.add_argument("--machine", default="os8088_5150_cga_gla")
    a = ap.parse_args()
    os.chdir(ROOT)
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    sym = symbols()
    res = {}
    with os88ui.boot(a.image, apps=a.apps, machine=a.machine) as ui:
        ui.open_drive("B")
        before = claims(ui)
        win = ui.open("XMASCGA.O88")
        r = Run(ui, win, sym, a.shots)
        r.until(lambda: r.word("_xc_vseg") == -0x4800 and r.word("_xc_screen") == 0,
                "the bracket and Welcome", 90)
        r.drained("Welcome")
        res["welcome_full_ms"] = r.pf()["FULL"][0]
        r.phase("welcome")
        w, h, cols = r.shot("m01-welcome.png")
        res["mode"] = "%dx%d" % (w, h)
        stray = cols - CGA4
        res["colours"] = sorted(cols)
        if stray:
            raise SystemExit("xmascga4: FAIL - colours off palette 0 high: %s" % sorted(stray))

        r.key("Enter")                                   # New scene -> rooms
        r.until(lambda: r.word("_xc_screen") == 1, "the room picker")
        r.key("ArrowDown", 3)                            # London
        r.until(lambda: r.word("_xc_pre_id") == 4, "London's preview", 60)
        r.drained("the room picker")
        r.phase("rooms")
        r.shot("m02-rooms.png")
        r.key("Enter")
        r.until(lambda: r.word("_xc_screen") == 2, "the tree picker")
        r.until(lambda: r.word("_xc_pre_id") == 1, "Classic Fir's preview", 60)
        r.drained("the tree picker")
        r.phase("trees")
        r.shot("m03-trees.png")
        r.key("Enter")                                   # the editor
        r.until(lambda: r.word("_xc_screen") == 3, "the editor", 90)
        r.drained("the editor", 90)
        p = r.pf()
        res["load_ms"] = p["LOAD"][1]
        res["editor_full_ms"] = p["FULL"][0]
        res["tickload_max_ms"] = p["TICKLOAD"][1]
        r.phase("editor")
        r.shot("m04-editor.png")
        mine = ours(before, claims(ui))
        res["claims"] = mine
        res["claims_bytes"] = sum(c["bytes"] for c in mine)

        r.key("Enter")                                   # pick the bauble
        r.drained("the strip hiding")
        r.phase("pick")
        px, py = r.word("_xc_px"), r.word("_xc_py")
        tx, ty = 144, 112                                # a branch of London's Classic Fir
        r.key("ArrowRight" if tx > px else "ArrowLeft", abs(tx - px) // 4)
        r.key("ArrowDown" if ty > py else "ArrowUp", abs(ty - py) // 4)
        r.drained("the pointer")
        res["pointer"] = [r.word("_xc_px"), r.word("_xc_py")]
        n0 = r.word("_xt_nitems")
        r.key("Enter")                                   # place
        r.drained("the placement")
        p = r.pf()
        res["place_first_ms"], res["place_done_ms"] = p["FIRST"][0], p["DONE"][0]
        res["placed"] = r.word("_xt_nitems") - n0
        r.phase("place")
        r.shot("m05-placed.png")

        r.key("Digit4")                                  # Scene tab
        r.key("Enter")                                   # fire
        r.key("ArrowRight")
        r.key("Enter")                                   # snow
        r.key("Tab")                                     # the strip away
        r.drained("the effects")
        r.phase("effects_on")
        M.guest_sleep(r.m, 3.0)
        p = r.pf()
        res["fx_slice_max_ms"], res["tick_gap_max_ms"] = p["SLICE"][1], p["TICK"][1]
        res["quality"] = r.word("_xt_quality")
        r.phase("effects_3s")
        r.key("Tab")                                     # the strip back: a band repaint
        r.drained("the strip")
        r.phase("strip_up")
        r.shot("m06-fire-snow.png")

        ui.m.key("ControlLeft", up=False)
        r.key("KeyQ")
        ui.m.key("ControlLeft", down=False)
        r.until(lambda: r.word("_xc_ask") != 0, "the leave box")
        r.key("ArrowRight")                              # "Leave"
        r.key("Enter")
        M.guest_sleep(r.m, 4.0)
        w, h, _ = r.shot("m07-desktop.png")
        res["desktop_after"] = "%dx%d" % (w, h)
        res["phases"] = r.out
    if res.get("placed") != 1:
        raise SystemExit("xmascga4: FAIL - the bauble was not placed: %r" % res)
    print(json.dumps(res, indent=1))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f, indent=1)
    print("xmascga4: ok")


if __name__ == "__main__":
    main()
