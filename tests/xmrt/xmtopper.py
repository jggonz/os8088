#!/usr/bin/env python3
"""xmtopper.py - qa1-12 and qa1-10 on the 4.77 MHz VGA XT (MartyPC).

qa1-12: a star on a small-topper tree (T08 Little Pine, T16 Tabletop: tree
meta flags bit0) is the SMALL form - its selection frame (the overlay rect
xt_ov_r, the item's bounds through xt_look grown by 2 px) is the small
sprite's size, a click on it selects it (the hit test), and Change Tree
(Remap) to a big tree and back re-looks it. A crop of each is written.

qa1-10: a selected gift is dragged across the floor; the room after the
drag must equal the room after a full repaint (F twice) - no frame trail.

    python3 tests/xmrt/xmtopper.py [--out JSON]
"""
import argparse
import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, out_dir, guest, A_TAB, A_CELL, S_EDIT, S_TREE  # noqa: E402

A_PNEXT, A_ANS = 9, 33
STAR = 10
EVID = out_dir()                        # build/xmrt (in the tree), or the folder $XMRT_OUT names


def quiet(D, m, secs=40):
    M.until(m, lambda _: D.word("_xt_qn") == 0 and D.word("_xu_pend") == 0, "the queue to drain", guest=secs)
    guest(m, 1)


def tree_meta(D):
    raw = D.bytes_("_xt_tmbuf", 26)
    w, h, px, py, sy = struct.unpack_from("<hhhhh", raw, 2)
    tops = [struct.unpack_from("<hh", raw, 16 + 4 * i) for i in range(raw[12])]
    return dict(id=raw[0], flags=raw[1], w=w, h=h, pivx=px, pivy=py, tops=tops)


def tree_xy(D):
    raw = D.bytes_("_xt_rmbuf", 68)
    anchors = [struct.unpack_from("<hh", raw, 4 + 4 * i) for i in range(raw[2])]
    tm = tree_meta(D)
    ax, ay = anchors[D.bytes_("_xt_anchor", 1)[0]]
    return (ax - tm["pivx"] + 4) & ~7, ay - tm["pivy"]


def disp(D, lx, ly):
    rx, ry, rw, rh = D.room()
    return rx + lx, ry + (ly * D.word("_xt_rows")) // 336


def items(D):
    n = D.bytes_("_xt_nitems", 1)[0]
    raw = D.bytes_("_xt_item", 8 * 128)
    out = []
    for s in range(128):
        d, v, x, y, a, q = struct.unpack_from("<BBhhBB", raw, 8 * s)
        if d:
            out.append(dict(slot=s, def_=d, var=v, x=x, y=y, attach=a))
    return n, out


def frame(D):
    r = struct.unpack("<5h", D.bytes_("_xt_ov_r", 10))
    return dict(sel=D.word("_xt_sel"), rect=r[:4], w=r[2] - r[0] + 1 - 4, h=r[3] - r[1] + 1 - 4)


def pick(D, m, def_):
    D.click(A_TAB, 2)
    cpp, page = D.word("_xu_cpp"), D.word("_xu_ppage")
    pal = D.words("_xu_pal", 24)
    for wd in D.widgets():
        if wd["a"] == A_CELL and pal[page * cpp + wd["n"]] == def_:
            D.click_at(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2, 1.5)
            return
    raise SystemExit("def %d not on the Lights tab: %s" % (def_, pal))


def shot(m, D, name, lx, ly, w=96, h=72):
    W, H, rgb = m.fbuf()
    x0, y0 = disp(D, lx, ly)
    x0, y0 = max(0, x0 - w // 2), max(0, y0 - h // 2)
    try:
        from PIL import Image
        im = Image.frombytes("RGB", (W, H), bytes(rgb)).crop((x0, y0, x0 + w, y0 + h))
        im = im.resize((w * 3, h * 3), Image.NEAREST)
        p = os.path.join(EVID, "rt-%s.png" % name)
        im.save(p)
        return p
    except ImportError:
        return None


def change_tree(D, m, ui, tree):
    ui.menu_pick("Decorate", "Change Tree...")
    D.wait_scr(S_TREE, "the tree selector")
    guest(m, 4)
    for _ in range(3):
        if D.word("_xu_spage") == (tree - 1) // 8:
            break
        D.click(A_PNEXT, settle=0)
        guest(D.m, 2)
    if D.word("_xu_seltree") != tree:
        D.click(7, (tree - 1) % 8)
    D.click(7, (tree - 1) % 8, settle=0)
    guest(D.m, 2)
    M.until(m, lambda _: D.word("_xu_dlg") == 5 or D.scr() == S_EDIT, "the question or the editor", guest=60)
    if D.word("_xu_dlg") == 5:
        D.click(A_ANS, 0, settle=0)
        guest(D.m, 2)            # Remap
    D.wait_scr(S_EDIT, "the editor")
    quiet(D, m, 120)


def select_topper(D, m, mo):
    n, its = items(D)
    st = [i for i in its if i["def_"] == STAR]
    if not st:
        return None
    tx, ty = tree_xy(D)
    it = st[0]
    # the item's pivot is bottom-centre: a few px above it is inside either form
    x, y = disp(D, tx + it["x"], ty + it["y"] - 6)
    mo.click(x, y)
    guest(m, 1.5)
    quiet(D, m)
    return it


def topper_cases(D, m, ui, mo, rep, fails):
    tm = tree_meta(D)
    tx, ty = tree_xy(D)
    rep["t08"] = dict(meta=tm, xy=(tx, ty))
    pick(D, m, STAR)
    top = tm["tops"][0]
    x, y = disp(D, tx + top[0], ty + top[1] + 2)
    mo.to(x, y)
    guest(m, 1)
    mo.click(x, y)
    guest(m, 1.5)
    quiet(D, m)
    n, its = items(D)
    rep["placed"] = its
    m.key("Escape")                         # drop the tool
    guest(m, 2)
    it = select_topper(D, m, mo)
    f = frame(D)
    rep["t08_frame"] = f
    ok = it is not None and f["sel"] == it["slot"] and f["w"] <= 28 and (tm["flags"] & 1)
    print("T08 (small toppers %d): star placed %s, selected %s, frame %dx%d (small 24x24, big 40x36): %s"
          % (tm["flags"] & 1, it is not None, f["sel"], f["w"], f["h"], "OK" if ok else "FAIL"))
    if not ok:
        fails.append("t08")
    if it:
        rep["t08_shot"] = shot(m, D, "qa1-12-t08-star", tx + it["x"], ty + it["y"] - 12)
    for tree, small in ((1, 0), (16, 1)):
        change_tree(D, m, ui, tree)
        tm = tree_meta(D)
        it = select_topper(D, m, mo)
        f = frame(D)
        tx, ty = tree_xy(D)
        rep["t%02d" % tree] = dict(meta=tm, frame=f, item=it)
        good = it is not None and f["sel"] == it["slot"] and ((f["w"] <= 28) if small else (f["w"] >= 36))
        print("T%02d (small toppers %d): star %s, selected %s, frame %dx%d: %s"
              % (tree, tm["flags"] & 1, it is not None, f["sel"], f["w"], f["h"], "OK" if good else "FAIL"))
        if not good:
            fails.append("t%02d" % tree)
        if it:
            rep["t%02d_shot" % tree] = shot(m, D, "qa1-12-t%02d-star" % tree, tx + it["x"], ty + it["y"] - 14)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--out", default=os.path.join(EVID, "rt-topper.json"))
    ap.add_argument("--trail-only", action="store_true", help="qa1-10 alone (a build without xt_ov_r)")
    a = ap.parse_args()
    os.chdir(ROOT)
    S = symbols()
    rep, fails = {}, []
    with os88ui.boot("build/os8088.img", apps="build/xmsynth/xmtest-good.img", machine=a.machine) as ui:
        m = ui.m
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        mo = Mouse(marty=m)
        D = Drive(ui, w, S, mo)
        D.to_editor(1, 8)                       # Kyiv + T08 Little Pine
        quiet(D, m, 120)
        if not a.trail_only:
            topper_cases(D, m, ui, mo, rep, fails)
        # qa1-10: a gift on the floor, selected and dragged
        cell, gift = D.gift_cell()
        D.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 2)
        fx, fy = D.floor()
        D.click_at(fx, fy, 3)
        quiet(D, m)
        m.key("Escape")
        guest(m, 2)
        n, its = items(D)
        g = [i for i in its if i["def_"] == gift][-1]
        gx, gy = disp(D, g["x"], g["y"] - 8)
        mo.click(gx, gy)
        guest(m, 1.5)
        quiet(D, m)
        sel = D.word("_xt_sel")
        mo.drag(gx, gy, gx - 72, gy - 18)
        guest(m, 2)
        quiet(D, m)
        rx, ry, rw, rh = D.room()
        W, H, A = m.fbuf()
        for _ in range(2):
            m.key("KeyF")
            guest(m, 4)
            quiet(D, m, 120)
        W2, H2, B = m.fbuf()
        diff = []
        if (W, H) == (W2, H2):
            for yy in range(ry, ry + rh):
                for xx in range(rx, rx + rw):
                    o = 3 * (yy * W + xx)
                    if A[o:o + 3] != B[o:o + 3]:
                        diff.append((xx, yy))
        n2, its2 = items(D)
        g2 = [i for i in its2 if i["slot"] == g["slot"]]
        moved = bool(g2) and (g2[0]["x"], g2[0]["y"]) != (g["x"], g["y"])
        rep["qa1_10"] = dict(selected=sel == g["slot"], moved=moved, before=g, after=g2,
                            diff_px=len(diff), diff_box=(min(diff), max(diff)) if diff else None)
        ok = sel == g["slot"] and moved and not diff and (W, H) == (W2, H2)
        print("qa1-10: gift selected %s, dragged %s, room pixels differing from a full repaint: %d %s: %s"
              % (sel == g["slot"], moved, len(diff), rep["qa1_10"]["diff_box"] or "", "OK" if ok else "FAIL"))
        if not ok:
            fails.append("qa1-10")
        m.pause()
    rep["fails"] = fails
    json.dump(rep, open(a.out, "w"), indent=1, default=str)
    print("fails:", fails, "wrote", a.out)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
