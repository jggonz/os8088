#!/usr/bin/env python3
"""xmprof.py - a sampling profile of ONE key typed into XMASTREE's Save
dialog on the 4.77 MHz VGA XT (qa1-14's "where does the time go").

The guest is advanced 0.5 ms at a time from the key to its echo (the name
holds the letter and the queue has drained); at each stop CS:IP is named
(the package's resident image or overlay from NASM's map, the kernel from
its own map) and the stack is walked for every return address into our
code. Self time is the leaf; inclusive time is every function on the stack.

    python3 tests/xmrt/xmprof.py [--snow] [--step-us 500] [--top 30]
"""
import argparse
import collections
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88sym  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, guest, A_SNOW, A_TAB, TAB_ROOM  # noqa: E402
from xmperf import Perf  # noqa: E402

XU_D_SAVE = 1


def maps():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", "build/",
                        "--before", "[map all %s/map]" % tmp, "-o", tmp + "/x.bin",
                        "apps/xmastree/xmastree.asm"], cwd=ROOT, check=True)
        rows = [re.fullmatch(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)\s*", ln)
                for ln in open(tmp + "/map").read().splitlines()]
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--snow", action="store_true")
    ap.add_argument("--step-us", type=int, default=500)
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--keys", default="ab")
    ap.add_argument("--queue", action="store_true", help="log every queue state")
    ap.add_argument("--evq", action="store_true",
                    help="log the kernel event queue (count, head record types) as it changes")
    ap.add_argument("--gaps", type=int, default=0, metavar="N",
                    help="also print the N longest music-tick gaps with their stacks")
    ap.add_argument("--timeline", type=int, default=0, metavar="MS",
                    help="also print the top three stacks per MS-ms bucket")
    ap.add_argument("--idle", type=int, default=0, metavar="MS",
                    help="with --snow: no key - profile MS ms of the effects alone")
    ap.add_argument("--again", action="store_true", help="with --place: profile the SECOND item")
    ap.add_argument("--place", action="store_true",
                    help="profile a gift placed on the floor (from the press) instead of keys")
    ap.add_argument("--repaint", action="store_true",
                    help="profile the windowed full repaint (F to full screen, F back) instead of keys")
    a = ap.parse_args()
    os.chdir(ROOT)
    S = symbols()
    rows = maps()
    code = lambda k: not k.startswith("L") and not k.startswith("..")  # noqa: E731
    inv_pkg = sorted({(int(r[1], 16), r[3]) for r in rows if r and r[1] == r[2] and code(r[3])
                      and int(r[1], 16) < S["cc_modc_beg"]})
    inv_ovl = sorted({(int(r[2], 16), r[3]) for r in rows if r and r[1] != r[2] and code(r[3])})
    ksy = os88sym.syms()
    inv_k = sorted((v & 0xFFFF, k) for k, v in ksy.items() if isinstance(v, int) and not k.startswith("."))
    img = open(os.path.join(ROOT, "build/xmastree.bin"), "rb").read()
    mod0 = S["cc_modc_beg"]
    eq = os88sym.equates()
    top = eq["LOW_SEG"] * 16 + eq["STK0_TOP"] + 2

    def nm(inv, off):
        import bisect
        i = bisect.bisect_right(inv, (off, "\xff")) - 1
        return inv[i][1] if i >= 0 else "?%04X" % off

    def called(off):
        return 0 < off < len(img) and (
            (off >= 3 and img[off - 3] == 0xE8) or (off >= 2 and img[off - 2] == 0xFF)
            or (off >= 3 and img[off - 3] == 0xFF) or (off >= 5 and img[off - 5] == 0x9A))

    with os88ui.boot("build/os8088.img", apps="build/xmsynth/xmtest-good.img", machine=a.machine) as ui:
        m = ui.m
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        D = Drive(ui, w, S, Mouse(marty=m))
        D.to_editor(1, 1)
        guest(m, 20)
        if a.snow:
            D.click(A_TAB, TAB_ROOM)
            M.Pkg(m, w).write(S["_xt_quality"], bytes([3, 0]))
            D.click(A_SNOW, settle=0)
            guest(D.m, 4)
        if a.idle:
            a.keys = "-"
        elif a.place:
            cell, gift = D.gift_cell()
            D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
            fx, fy = D.floor()
            D.mo.to(fx, fy)
            guest(m, 3)
            a.keys = "c"                        # one press: the click
            if a.again:                         # the NEXT item: place one first
                D.mo.click(fx, fy)
                guest(m, 4)
                fx += 48
                D.mo.to(fx, fy)
                guest(m, 2)
        elif a.repaint:
            ui.press("KeyF")
            guest(m, 12)
            a.keys = "f"                        # back to the window: the editor repainted whole
        else:
            ui.menu_pick("File", "Save Scene...")
            M.until(m, lambda _: D.word("_xu_dlg") == XU_D_SAVE, "the Save dialog", guest=30)
            guest(m, 6)
        P = Perf(m, w, S["_xt_pf"], S["_xt_pf_rows"], S.get("_xt_pf_rrows"))
        pseg = M.pkg_seg(m, w)
        kseg = eq.get("KERNEL_SEG", 0x60)
        cyc = int(M.GUEST_HZ * a.step_us / 1e6)
        for key in a.keys:
            name0 = D.bytes_("_xu_name", 16).split(b"\0")[0]
            P.reset()
            if a.idle:
                m.pause()
            elif a.place:
                D.mo._edge(True)                # the press lands: the click starts now
                m.pause()
            else:
                m.pause()
                m.key("Key" + key.upper(), up=False)    # the make code; the clock starts now
            selfc, incl = collections.Counter(), collections.Counter()
            n = 0
            qseen, qlog = None, []
            tl = {}
            tk_last, ticks, stacks = None, [], []
            evseen, evlog = None, []
            while True:
                m.advance(cycles=cyc)
                r = m.regs()
                cs, ip = r["cs"], r["ip"]
                if cs == pseg:
                    leaf = "pkg:" + nm(inv_pkg, ip) if ip < mod0 else "pkg?:%04X" % ip
                elif cs == kseg:
                    leaf = "kern:" + nm(inv_k, ip)
                else:
                    leaf = "ovl:" + nm(inv_ovl, ip)
                selfc[leaf] += 1
                seen = {leaf}
                sp = r["ss"] * 16 + r["sp"]
                if 0 < top - sp < 600:
                    # the BP chain only: a scan of every word reads dead frames
                    blob = m.read(sp, top - sp)
                    bp, hops = r["bp"], 0
                    while hops < 40:
                        o = r["ss"] * 16 + bp - sp
                        if not 0 <= o < len(blob) - 3:
                            break
                        v = blob[o + 2] | blob[o + 3] << 8
                        if called(v) and v < mod0:
                            seen.add("pkg:" + nm(inv_pkg, v))
                        elif called(mod0 + v) and mod0 + v < len(img):
                            seen.add("ovl:" + nm(inv_ovl, v))
                        nb = blob[o] | blob[o + 1] << 8
                        if nb <= bp:
                            break
                        bp, hops = nb, hops + 1
                for s in seen:
                    incl[s] += 1
                if a.evq:
                    kb = kseg * 16
                    cnt = m.read(kb + ksy["evq_count"], 1)[0]
                    hd = m.read(kb + ksy["evq_head"], 1)[0]
                    lb = eq["LOW_SEG"] * 16 + ksy["evq_buf"]
                    ring = m.read(lb, 8 * 16)
                    ev = tuple(ring[((hd + 8 * i) & 0x7F)] for i in range(cnt))
                    if ev != evseen:
                        evlog.append((n, ev, leaf))
                        evseen = ev
                if a.gaps:
                    tk = M.Pkg(m, w).read(S["_xt_pf"] + 48, 4)
                    if tk != tk_last:
                        ticks.append(n)
                        tk_last = tk
                    stacks.append((leaf, frozenset(seen)))
                if a.timeline:
                    b = int(n * a.step_us / 1000 / a.timeline)
                    tl.setdefault(b, collections.Counter())[leaf + " < " + ",".join(
                        sorted(x for x in seen if x != leaf and "thunk" not in x and "cc_on" not in x))[:90]] += 1
                if a.queue:
                    pk = M.Pkg(m, w)
                    qn = pk.word(S["_xt_qn"])
                    raw = pk.read(S["_xt_q"], 8 * min(qn, 48)) if qn else b""
                    q = tuple(struct.unpack("<%dh" % (4 * qn), raw)) if qn else ()
                    if q != qseen:
                        qlog.append((n, q))
                        qseen = q
                n += 1
                if a.idle:
                    if n * a.step_us >= a.idle * 1000:
                        break
                    continue
                if n == 40 and not a.place:
                    m.key("Key" + key.upper(), down=False)   # the break, 20 ms on
                if n % 20 == 0:
                    p_ = P.read()
                    if (p_["FULL"]["last_ms"] if a.repaint else p_["DONE"]["last_ms"]) > 0:
                        break                   # the stopwatch: input -> drained (or the full repaint)
                    if n * a.step_us > 60e6:
                        print("   gave up after 30 s")
                        break
            ms = a.step_us / 1000.0
            p = P.read()
            print("== key %s: %d samples, %.1f ms sampled; stopwatch: first %.1f done %.1f, rows %d"
                  % (key, n, n * ms, p["FIRST"]["last_ms"], p["DONE"]["last_ms"], p["rows"]))
            for t, q in qlog:
                print("   @%6.1f ms queue %s" % (t * ms, [q[i:i + 4] for i in range(0, len(q), 4)]))
            if a.gaps:
                outc = collections.Counter(lf for lf, sn in stacks
                                           if "pkg:_xt_render_slice" not in sn and lf != "pkg:_xt_render_slice")
                tot = sum(outc.values())
                print("   OUTSIDE A SLICE: %.0f ms; %s" % (tot * ms, ", ".join(
                    "%s %.0f" % (k, c * ms) for k, c in outc.most_common(25))))
            for t, ev, lf in evlog[:80]:
                print("   @%7.1f ms evq %s (at %s)" % (t * ms, ev, lf))
            if a.gaps and len(ticks) > 1:
                gl = sorted(((ticks[i + 1] - ticks[i], ticks[i]) for i in range(len(ticks) - 1)), reverse=True)
                for g, t0 in gl[:a.gaps]:
                    lc, ic = collections.Counter(), collections.Counter()
                    for lf, sn in stacks[t0:t0 + g]:
                        lc[lf] += 1
                        for x in sn:
                            ic[x] += 1
                    print("   GAP %.1f ms from %.1f ms: self %s" % (g * ms, t0 * ms, ", ".join(
                        "%s %.0f" % (k, c * ms) for k, c in lc.most_common(6))))
                    print("       incl %s" % ", ".join("%s %.0f" % (k, c * ms) for k, c in ic.most_common(14)
                                                   if "thunk" not in k))
            for b in sorted(tl):
                print("   [%4d ms] %s" % (b * a.timeline, "; ".join("%s x%d" % kv for kv in tl[b].most_common(3))))
            print("   SELF")
            for k, c in selfc.most_common(a.top):
                print("   %7.1f ms  %s" % (c * ms, k))
            print("   INCLUSIVE")
            for k, c in incl.most_common(a.top):
                print("   %7.1f ms  %s" % (c * ms, k))
            m.run()
            if a.place:
                D.mo._edge(False)
            guest(m, 2)


if __name__ == "__main__":
    main()
