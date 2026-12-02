#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_paint.py - qa3-11 (round C): the program-disk prompt's panel over
a repainting selector, sampled from the frame buffer through the repaint.

    python3 docs/xmastree/qa-probes/xmastreeqa_paint.py

MartyPC VGA XT (os8088_xt_vga_720b), 720 KB set, one drive. New Scene (Kyiv,
Classic Fir); the Rooms disk in B:; Decorate > Change Space... : the selector
repaints and its pictures need the program disk, so "Insert the program disk"
opens over it. From the moment the dialog is open, every STEP_MS guest ms the
machine is paused and the frame buffer read: the panel's pixels (the dialog's
own rectangle from the widget table) are compared with the panel as it
finally stands. A sample whose panel differs from the final one has pixels
inside the panel that are not the dialog's: each such pixel is classed as
OLD (the editor's picture from before the prompt) or OTHER (the selector
being drawn through it).
"""
import os
import sys
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_DISK, A, open_app)

OUT = os.path.join(CAP, "paint-C")
STEP_MS = 100
SECS = 15


def crop(fw, px, r):
    x0, y0, w, h = r
    return b"".join(px[((y0 + y) * fw + x0) * 3:((y0 + y) * fw + x0 + w) * 3] for y in range(h))


def main():
    os.makedirs(OUT, exist_ok=True)
    res = {}
    syms = symbols()
    prog = copy_img(os.path.join(BUILD, "xmastree720.img"), "paintC-prog")
    rooms = copy_img(os.path.join(BUILD, "xmastree720b.img"), "paintC-rooms")
    frames = []
    try:
        with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), apps=prog, machine="os8088_xt_vga_720b",
                         quick=True) as ui:
            m = ui.m
            q = QA(ui, open_app(ui), syms, Mouse(marty=m), [])
            try:
                q.wait_scr(S_WELCOME, "Welcome", 120)
                M.until(m, lambda _: q.find(A["NEW"]) is not None, "New", guest=60)
                q.click(A["NEW"])
                q.wait_scr(S_SPACE, "space")
                q.pick(1)
                q.wait_scr(S_TREE, "tree")
                q.pick(1)
                q.settle_dlg(150)
                guest(m, 6)
                m.mount(1, rooms)
                guest(m, 3)
                m.pause()
                fw, fh, before = m.fbuf()
                m.run()
                ui.menu_pick("Decorate", "Change Space...")
                cyc = int(M.GUEST_HZ * STEP_MS / 1000)
                waited = 0
                while q.word("_xu_dlg") != D_DISK and waited < 600:
                    m.advance(cycles=cyc)
                    waited += 1
                m.run()
                res["prompt_after_menu_ms"] = waited * STEP_MS
                rect = None
                for k in range(int(SECS * 1000 / STEP_MS)):
                    if rect is None:
                        d0 = q.word("_xu_dlg0")
                        ws = q.widgets()
                        if 0 <= d0 < len(ws):
                            w = ws[d0]
                            rect = (w["x"], w["y"], w["w"], w["h"])
                    m.pause()
                    fw, fh, px = m.fbuf()
                    frames.append((k * STEP_MS, crop(fw, px, rect) if rect else None, px if k % 10 == 0 else None))
                    m.advance(cycles=cyc)
                m.run()
                res["rect"] = rect
                res["dq"] = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                res["scr"] = q.word("_xu_scr")
                M.write_png_rgb(os.path.join(OUT, "final.png"), fw, fh, px)
            except BaseException:
                res["error"] = traceback.format_exc()
                print(res["error"], flush=True)
    finally:
        pass
    rect = res.get("rect")
    if frames and rect:
        final = frames[-1][1]
        old = crop(fw, before, rect)
        n = rect[2] * rect[3]
        rows = []
        for t, c, full in frames:
            if c is None:
                rows.append({"t_ms": t, "diff": None})
                continue
            diff = olds = 0
            for i in range(n):
                p = c[i * 3:i * 3 + 3]
                if p != final[i * 3:i * 3 + 3]:
                    diff += 1
                    if p == old[i * 3:i * 3 + 3]:
                        olds += 1
            rows.append({"t_ms": t, "diff": diff, "old": olds, "other": diff - olds})
            if full is not None and diff:
                M.write_png_rgb(os.path.join(OUT, "t%05d.png" % t), fw, fh, full)
        res["samples"] = rows
        bad = [r for r in rows if r["diff"]]
        res["panel_final_from_ms"] = next((r["t_ms"] for k, r in enumerate(rows)
                                           if all(not x["diff"] for x in rows[k:])), None)
        res["samples_with_foreign_pixels"] = len(bad)
        res["max_foreign_pixels"] = max((r["diff"] for r in bad), default=0)
        res["after_final_regressions"] = [r for r in rows if res["panel_final_from_ms"] is not None and
                                          r["t_ms"] >= res["panel_final_from_ms"] and r["diff"]]
    dump(os.path.join(OUT, "report.json"), res)
    print({k: v for k, v in res.items() if k != "samples"})
    print([(r["t_ms"], r.get("diff"), r.get("old")) for r in res.get("samples", []) if r.get("diff")][:60])


if __name__ == "__main__":
    main()
