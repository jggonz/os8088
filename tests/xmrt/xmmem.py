#!/usr/bin/env python3
"""xmmem.py - qa1-01's acceptance: ten room/tree changes in a row on the
640 KB XT never refuse for memory, and the heap after each equals the heap
after the first (DECISIONS, QA fix assignments).

Welcome -> New Scene -> room 1 -> tree 1, then ten times File > New Scene ->
room k -> tree k (k cycling 2..8, never the one before). After each: the
package's claim table (heapmap, owner and size), the free arena and its
largest run, xp_err, the room and tree the runtime holds, any dialog. The
tree's claim is that tree's size, so "equals" is: the same number of the
package's claims as after the first, and a (room, tree) pair visited again
holds exactly the bytes it held the first time - no claim leaks or grows.

    python3 tests/xmrt/xmmem.py [--apps IMG] [--machine NAME] [--n 10]

The acceptance machine is os8088_xt_vga_sb_144 (640 KB, VGA, AdLib + Sound
Blaster, so SOUND.DRV is loaded; 1.44 MB drives for the test disk).

The row `xmastreemem` (tests/suite.py): every step reaches the editor with
the room and tree asked for, no error, no dialog; the package holds the same
number of claims after each as after the first, at most --claims-max (8;
7 measured), and a pair visited again holds the bytes it held the first time.
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import heapmap  # noqa: E402
from os88mouse import Mouse  # noqa: E402
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmdrive import Drive, symbols, out_path, guest, need, APPS, S_SPACE, S_TREE, S_EDIT  # noqa: E402
from xmperf import heap, ours  # noqa: E402


def table(h0, h):
    c = ours(h0, h)
    for x, cl in zip(c, [k for k in h.claims if (k.seg, k.para, k.own) not in
                         set((o.seg, o.para, o.own) for o in h0.claims)]):
        x["who"] = heapmap.owner(cl.own)
    runs = h.runs(drop_purgeable=True)
    return {"claims": c, "ours_bytes": sum(x["bytes"] for x in c),
            "free_bytes": sum(p for b, p in runs) * 16,
            "largest_bytes": max([p for b, p in runs] or [0]) * 16}


def state(D):
    return {"scr": D.scr(), "dlg": D.word("_xu_dlg"), "xp_err": D.word("_xp_err"),
            "base_room": D.word("_xt_base_room"), "base": "%04X" % (D.word("_xt_base") & 0xFFFF),
            "tree_id": D.word("_xt_tree_id"), "tree_seg": "%04X" % (D.word("_xt_tree_seg") & 0xFFFF)}


def settle(D, m):
    """the deferred load ran and its paint drained"""
    M.until(m, lambda _: D.word("_xt_loading") == 0, "the load to finish", guest=120)
    guest(m, 12)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--machine", default="os8088_xt_vga_sb_144")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--claims-max", type=int, default=8)
    ap.add_argument("--out", default=out_path("xmmem.json"))
    a = ap.parse_args()
    os.chdir(ROOT)
    need()
    syms = symbols()
    rep = {"machine": a.machine, "apps": a.apps, "steps": []}
    with os88ui.boot("build/os8088.img", apps=a.apps, machine=a.machine, quick=True) as ui:
        m = ui.m
        ui.open_drive("B")
        h0 = heap(ui)
        rep["before"] = [{"seg": "%04X" % c.seg, "bytes": c.para * 16, "who": heapmap.owner(c.own)}
                         for c in h0.claims]
        rep["arena_free_before"] = sum(p for b, p in h0.runs(drop_purgeable=True)) * 16
        sseg = M._u16(m.read(M._drvword(m, 0), 2))    # drv_tab row 0 is the sound driver
        rep["sound_drv_seg"] = "%04X" % sseg
        print("SOUND.DRV", "loaded at %04X" % sseg if sseg else "NOT loaded",
              "| arena free before launch", rep["arena_free_before"])
        w = ui.open("XMASTREE.O88")
        D = Drive(ui, w, syms, Mouse(marty=m))
        D.to_editor(1, 1)
        settle(D, m)
        first = dict(step=0, room=1, tree=1, **state(D), **table(h0, heap(ui)))
        seg = "%04X" % M.pkg_seg(m, w)
        first["package"] = sorted(c["bytes"] for c in first["claims"] if c["owner"] == seg or c["seg"] == seg)
        seen = {(1, 1): first["package"]}
        rep["steps"].append(first)
        print("step 0 r1 t1", {k: first[k] for k in ("xp_err", "base_room", "tree_id", "package",
                                                    "free_bytes", "largest_bytes")})
        prev = 1
        fails = 0
        if not 0 < len(first["package"]) <= a.claims_max:
            print("FAIL the package holds %d claims after the first scene, limit %d"
                  % (len(first["package"]), a.claims_max))
            fails += 1
        for k in range(1, a.n + 1):
            rt = 2 + (k - 1) % 7
            if rt == prev:
                rt = 2 + rt % 7
            ui.menu_pick("File", "New Scene...")
            D.wait_scr(S_SPACE, "the space selector")
            guest(m, 6)
            D.choose(rt, S_TREE)
            guest(m, 4)
            try:
                D.choose(rt, S_EDIT)
                settle(D, m)
            except M.MartyError as e:           # a refusal keeps the selector up
                print("   no editor:", str(e).split(".")[0])
            st = dict(step=k, room=rt, tree=rt, **state(D), **table(h0, heap(ui)))
            # the package's own claims (its image's segment owns them); the tree's
            # claim is the tree's size, so a pair is compared with its first visit
            seg = "%04X" % M.pkg_seg(m, w)
            st["package"] = sorted(c["bytes"] for c in st["claims"] if c["owner"] == seg or c["seg"] == seg)
            seen.setdefault((rt, rt), st["package"])
            st["package_equal_first_visit"] = st["package"] == seen[(rt, rt)]
            st["package_count_equal_first"] = len(st["package"]) == len(first["package"])
            ok = st["xp_err"] == 0 and st["base_room"] == rt and st["tree_id"] == rt and st["dlg"] == 0
            st["ok"] = ok
            fails += not ok or not st["package_equal_first_visit"] or not st["package_count_equal_first"]
            rep["steps"].append(st)
            print("step %d r%d t%d" % (k, rt, rt), "OK" if ok else "REFUSED",
                  {x: st[x] for x in ("scr", "dlg", "xp_err", "base_room", "tree_id", "package",
                                      "free_bytes", "largest_bytes", "package_equal_first_visit")})
            if not ok:
                D.m.pause()
                print("   claims", st["claims"])
                break
            prev = rt
        print("claims after step 0:")
        for c in first["claims"]:
            print("  ", c)
        print("claims after the last step:")
        for c in rep["steps"][-1]["claims"]:
            print("  ", c)
        m.pause()
    done = len(rep["steps"]) - 1
    if done < a.n:
        print("FAIL only %d of %d changes reached the editor" % (done, a.n))
        fails += 1
    rep["fails"] = fails
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print("xmmem: %d changes, claims %d each, fails %d:" % (done, len(first["package"]), fails),
          "FAIL" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
