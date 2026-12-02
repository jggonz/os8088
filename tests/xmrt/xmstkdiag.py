#!/usr/bin/env python3
"""xmstkdiag.py - WHO takes task 0's stack deep in XMASTREE, and what the
0xCC fill of xmstack.py's placement phase really filled.

    python3 tests/xmrt/xmstkdiag.py [--depth 340] [--apps IMG]

Runtime lane (DECISIONS: stack <= 368, root-cause the fill hang).

1. CHAINS. A `mem` breakpoint on the task-0 stack word DEPTH bytes below its
   top stops the guest the first time anything reaches that deep, in each
   phase (F repaint, a gift placement, Change Space -> London). At the stop
   the BP chain is walked (SmallerC frames: [bp] = caller's bp, [bp+2] = the
   near return) and every return address is named from NASM's map of the
   package (the resident image) or reported as CS:IP when it is not ours.
2. FILL. Before the placement, the fill's own preconditions are sampled with
   the guest paused: sch_cur, task 0's T_STATE and saved T_SP, and the CPU's
   live SS:SP and CS:IP - is the live stack inside the range the fill would
   write?
3. THE HANG. Section 3 repeats xmstack.py's OLD fill on purpose - the
   preconditions read while the guest runs, the pause after - with int 0/1/
   3/4 and the BIOS's F000:FF24 trapped. On the UI of 410e05845 it caught
   the race: at the fill the live SP was 0C4D:1630, inside the fill range,
   in bx_rect under os88_onwake -> xt_render_slice (the armed gift tool
   kicks a wake every few ticks), and the stop had BP = CCCC - a return
   through a filled frame. xmstack.py now checks and writes in one pause.
"""
import argparse
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88sym  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, guest, S_SPACE, S_EDIT  # noqa: E402

MARGIN = 64
T_STATE, T_SP = 0, 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", default="build/xmsynth/xmtest-good.img")
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--depth", type=int, default=340)
    a = ap.parse_args()
    os.chdir(ROOT)
    eq = os88sym.equates()
    low = eq["LOW_SEG"] * 16
    top = low + eq["STK0_TOP"] + 2
    lo, hi = low + eq["KLOW_SIZE"] + 2, top - MARGIN
    S = symbols()
    import re, subprocess, tempfile
    with tempfile.TemporaryDirectory() as tmp:     # real AND virtual columns
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", "build/",
                        "--before", "[map all %s/map]" % tmp, "-o", tmp + "/x.bin",
                        "apps/xmastree/xmastree.asm"], cwd=ROOT, check=True)
        rows = [re.fullmatch(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)\s*", ln)
                for ln in open(tmp + "/map").read().splitlines()]
    code = lambda k: not k.startswith("L") and not k.startswith("..")
    inv_pkg = sorted({(int(r[1], 16), r[3]) for r in rows if r and r[1] == r[2] and code(r[3])
                      and int(r[1], 16) < S["cc_modc_beg"]})
    inv_ovl = sorted({(int(r[2], 16), r[3]) for r in rows if r and r[1] != r[2] and code(r[3])})

    def nm(inv, off):
        best = None
        for v, k in inv:
            if v > off:
                break
            best = (k, off - v)
        return "%s+%d" % best if best else "?%04X" % off

    def name(off):
        return nm(inv_pkg, off)

    def oname(off):
        return nm(inv_ovl, off)

    with os88ui.boot("build/os8088.img", apps=a.apps, machine=a.machine) as ui:
        m = ui.m
        KS = ui._S
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        mo = Mouse(marty=m)
        D = Drive(ui, w, S, mo)
        D.to_editor(1, 1)
        guest(m, 40)
        pseg = M.pkg_seg(m, w)
        kseg = eq.get("KERNEL_SEG", 0x60)

        def where(cs, ip):
            if cs == pseg:
                return "pkg:" + name(ip)
            if cs == kseg:
                return "kern:%04X" % ip
            return "%04X:%04X (ovl:%s?)" % (cs, ip, oname(ip))

        img = open(os.path.join(ROOT, "build/xmastree.bin"), "rb").read()
        mod0 = S["cc_modc_beg"]

        def called(off):
            """off follows a call instruction in the image"""
            return 0 < off < len(img) and (
                (off >= 3 and img[off - 3] == 0xE8) or (off >= 2 and img[off - 2] == 0xFF)
                or (off >= 3 and img[off - 3] == 0xFF) or (off >= 5 and img[off - 5] == 0x9A))

        def chain(r):
            """every word between SP and the top that is a return address
            into our code (resident or overlay), deepest first"""
            out = [where(r["cs"], r["ip"])]
            sp = r["ss"] * 16 + r["sp"]
            blob = m.read(sp, top - sp)
            for o in range(0, len(blob) - 1, 2):
                v = blob[o] | blob[o + 1] << 8
                tags = []
                if called(v) and v < mod0:
                    tags.append("pkg:" + name(v))
                if called(mod0 + v) and mod0 + v < len(img):
                    tags.append("ovl:" + oname(v))
                if tags:
                    out.append("@%3d  %s" % (top - (sp + o), " | ".join(tags)))
            return out

        def armed(label, act, secs, depth=None):
            depth = depth or a.depth
            addr = top - depth
            m.breakpoints([{"type": "mem", "addr": addr}])
            m.run()
            try:
                act()
            except Exception as e:              # the stop can land mid-gesture
                print("   (gesture interrupted: %s)" % str(e)[:80])
            hit = "breakpoint" if m.stopped() else m.wait_stop(limit=secs * 4)
            if hit and hit != "running":
                r = m.regs()
                sp_depth = top - (r["ss"] * 16 + r["sp"])
                print("== %s: reached depth %d (sp depth %d) at %s" %
                      (label, depth, sp_depth, where(r["cs"], r["ip"])))
                for f in chain(r):
                    print("     ", f)
            else:
                print("== %s: never reached depth %d" % (label, depth))
            m.breakpoints([])
            m.run()
            guest(m, secs)

        armed("repaint (F)", lambda: ui.press("KeyF"), 15, 360)
        ui.press("KeyF"); guest(m, 15)
        cell, _ = D.gift_cell(); guest(m, 3)
        D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        fx, fy = D.floor(); mo.to(fx, fy); guest(m, 1)

        # the fill's preconditions, sampled
        print("== fill preconditions with the gift tool armed (fill range %05X..%05X)" % (lo, hi))
        for k in range(3):
            m.pause()
            r = m.regs()
            cur = m.read(KS("sch_cur"), 1)[0]
            st = m.read(KS("sch_tasks") + T_STATE, 1)[0]
            tsp = int.from_bytes(m.read(KS("sch_tasks") + T_SP, 2), "little")
            live = r["ss"] * 16 + r["sp"]
            print("   sample %2d: sch_cur=%d t0.state=%d t0.sp=%04X | live %04X:%04X (%05X)%s cs:ip %s"
                  % (k, cur, st, tsp, r["ss"], r["sp"], live,
                     "  INSIDE FILL RANGE" if lo <= live < hi else "",
                     where(r["cs"], r["ip"])))
            m.run()
            guest(m, 0.13)

        # 3. the hang: xmstack.py's fill before a placement, with traps armed
        for _ in range(60):
            cur = m.read(KS("sch_cur"), 1)[0]
            st = m.read(KS("sch_tasks") + T_STATE, 1)[0]
            tsp = int.from_bytes(m.read(KS("sch_tasks") + T_SP, 2), "little")
            if cur != 0 and st == 2 and eq["STK0_TOP"] - MARGIN < tsp <= eq["STK0_TOP"]:
                break
            guest(m, 0.2)
        m.pause()
        r = m.regs()
        print("== fill at: sch_cur=%d t0.sp=%04X live %04X:%04X cs:ip %s" %
              (cur, tsp, r["ss"], r["sp"], where(r["cs"], r["ip"])))
        m.write(lo, bytes([0xCC]) * (hi - lo))
        m.breakpoints([{"type": "exec", "addr": 0xFFF24}, {"type": "int", "addr": 3},
                       {"type": "int", "addr": 0}, {"type": "int", "addr": 1},
                       {"type": "int", "addr": 4}])
        m.run()
        try:
            mo.click(fx, fy)
        except Exception as e:
            print("   (click: %s)" % str(e)[:80])
        st = "breakpoint" if m.stopped() else m.wait_stop(limit=30)
        if st and st != "running":
            r = m.regs()
            print("== TRAP: %s" % {k: "%04X" % v for k, v in r.items() if isinstance(v, int)})
            print("   at", where(r["cs"], r["ip"]))
            try:
                h = m.history()
                for e in h[-60:]:
                    print("   hist", e)
            except Exception as e:
                print("   (no history: %s)" % e)
            if r["ss"] * 16 + r["sp"] < top and r["ss"] == eq["LOW_SEG"]:
                for f in chain(r):
                    print("     ", f)
            blob = m.read(lo, hi - lo)
            print("   fill intact from the bottom for", next((i for i, b in enumerate(blob) if b != 0xCC), None), "bytes")
        else:
            print("== no trap: the click completed with the fill in place")
        m.breakpoints([])
        m.run()
        guest(m, 4)
        ui.press("Escape"); guest(m, 1)
        ui.menu_pick("Decorate", "Change Space...")
        D.wait_scr(S_SPACE, "the space selector")
        guest(m, 8)
        D.click(7, 1)
        armed("load (London)", lambda: (D.click(7, 1, settle=0), guest(m, 0.5)), 25, 400)



if __name__ == "__main__":
    main()
