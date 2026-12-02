#!/usr/bin/env python3
"""xmastreeqa_window.py - qa1: Celebrate, native full screen, window overlap,
shrink to the minimum and restore, and trails after removal / move (US-11,
US-12, brief 13), on the 640 KB VGA XT.

London + Classic Fir with a few items, lights Steady (a still picture: fire
and snow off so frames compare pixel for pixel).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_fx import grab, changed  # noqa
import numpy as np  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-window.json")


def snapsc(D):
    sc = D.scene()
    return (sc["room"], sc["tree"], sc["fx"], sc["rev"], sc["saved"],
            sorted((i["def_"], i["var"], i["x"], i["y"], i["attach"], i["seq"]) for i in sc["items"]))


def room_px(D, img=None):
    img = grab(D) if img is None else img
    rx, ry, rw, rh = D.room()
    # the room's own focus ring (2 px, drawn inside the room when the room
    # has the keyboard focus) is not scene content: leave a 3-px border out
    return img[ry + 3:ry + rh - 3, rx + 3:rx + rw - 3].copy()


def settle_pic(D, secs=2):
    D.mo.to(620, 470)                   # the pointer parked on the dock, out of every compare
    D.drain(120, strict=True)           # a picture compare waits for an EMPTY queue (final pass)
    guest(D.m, secs)
    D.drain(120, strict=True)


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        D.click(A_NEW, settle=1.5)
        choose(D, 4, S_TREE)
        choose(D, 1, S_EDIT)
        D.drain(180)
        tx, ty = D.tree_xy()
        tm = D.tree_meta()
        gw, gh, cells = D.canopy()
        mid = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))
        place(D, 1, tx + mid[0][0] * 4 + 2, ty + mid[0][1] * 4 + 1)
        place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2)
        place(D, 10, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2)
        grid = D.surface()
        fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(36, 41) for cx in range(36, 54) if grid[cy][cx] == 2]
        place(D, 21, *fl[0])
        D.key("Escape")
        D.click(A_TAB, 2)
        D.click(A_LIGHTS, 1)
        if D.word("_xu_mlevel") or True:
            D.key("Space")                  # pause the radio: its meter would move in every compare
        settle_pic(D)
        ed_room = room_px(D)
        sc0 = snapsc(D)
        # ---- trails: a gift placed, dragged, removed -> the picture returns exactly
        place(D, 20, *fl[len(fl) // 2])
        D.key("Escape")
        it = [i for i in D.scene()["items"] if i["def_"] == 20][0]
        x0, y0 = item_centre(D, it)
        D.slow_drag(x0, y0, x0 - 60, y0 - 4)
        D.key("Delete")
        settle_pic(D)
        d = changed(room_px(D), ed_room)
        check("place, drag and delete leave no trail (room pixel-exact)", d.sum() == 0, int(d.sum()))
        if d.sum():
            D.shot("trail", box="room")
        D.chord("ControlLeft", "KeyZ")      # undo the delete, then the move, then the place
        D.chord("ControlLeft", "KeyZ")
        D.chord("ControlLeft", "KeyZ")
        settle_pic(D)
        d = changed(room_px(D), ed_room)
        check("undo x3 (delete, move, place) leaves no trail either", d.sum() == 0 and snapsc(D)[5] == sc0[5], int(d.sum()))
        if d.sum():
            D.shot("undo-trail", box="room")
            ys, xs = np.nonzero(d)
            rep["undo_trail_box"] = (int(xs.min()) + 3, int(ys.min()) + 3, int(xs.max()) + 3, int(ys.max()) + 3)
            rep["undo_trail_items"] = [i for i in D.scene()["items"]]
        # ---- Celebrate
        settle_pic(D)
        ed_room = room_px(D)
        sc0 = snapsc(D)
        D.click(A_CELEB, settle=2)
        D.wait_scr(S_CELEB, "Celebrate")
        settle_pic(D)
        acts = sorted(set(w["act"] for w in D.labels() if w["a"]))
        rep["celebrate_widgets"] = acts
        check("Celebrate hides the editing chrome", not ({"A_CELL", "A_TAB", "A_UNDO", "A_SAVE", "A_CLEAR"} & set(acts)), acts)
        D.shot("vga-celebrate", box=(0, 38, 640, 416), evidence=True)
        cel = grab(D)
        rx, ry, rw, rh = D.room()
        rep["celebrate_room_rect"] = (rx, ry, rw, rh)
        check("the scene is unchanged in Celebrate", snapsc(D) == sc0)
        D.key("Escape")
        check("Esc returns to the editor", D.scr() == S_EDIT, D.scr())
        settle_pic(D)
        check("...with nothing changed (no surprise ornaments, still clean/dirty as before)", snapsc(D) == sc0,
              (snapsc(D)[:5], sc0[:5]))
        d = changed(room_px(D), ed_room)
        check("the editor's room returns pixel-exact after Celebrate", d.sum() == 0, int(d.sum()))
        # ---- native full screen: F, Esc, Alt+Enter twice
        D.key("KeyF")
        settle_pic(D)
        check("F enters native full screen", D.word("_xt_full") == 1, D.word("_xt_full"))
        rep["fullscreen_lr"] = [D.words("_xt_lr", 4, i * 4) for i in range(5)]
        D.shot("vga-fullscreen", evidence=True)
        fs_room = room_px(D)
        check("full screen shows the same room", changed(fs_room, ed_room).sum() == 0 if fs_room.shape == ed_room.shape else False,
              (fs_room.shape, ed_room.shape))
        D.key("Escape")
        settle_pic(D)
        check("Esc leaves full screen", D.word("_xt_full") == 0, D.word("_xt_full"))
        d = changed(room_px(D), ed_room)
        check("back in the window: room pixel-exact", d.sum() == 0, int(d.sum()))
        D.chord("AltLeft", "Enter")
        settle_pic(D)
        check("Alt+Enter enters full screen", D.word("_xt_full") == 1, D.word("_xt_full"))
        D.chord("AltLeft", "Enter")
        settle_pic(D)
        check("Alt+Enter again leaves it", D.word("_xt_full") == 0, D.word("_xt_full"))
        before_win = grab(D)
        # ---- overlap: the Disk window dragged over the room, then the app raised again
        w = ui.window("Christmas Tree Decorator")
        try:
            dw = ui.window("Disk")
            ui.raise_window(dw)
            ui.move_window(dw, 120, 120)
            guest(m, 2)
            D.shot("overlap", box=(0, 0, 640, 480))
            ui.raise_window(w)
            settle_pic(D, 3)
            after = grab(D)
            d = changed(after[38:454, 0:640], before_win[38:454, 0:640])
            ys_, xs_ = np.nonzero(d)
            bb = (int(xs_.min()), int(ys_.min()) + 38, int(xs_.max()), int(ys_.max()) + 38) if len(xs_) else None
            rep["overlap_diff_bbox"] = bb
            from PIL import Image
            Image.fromarray(before_win).save(os.path.join(SHOTS, "final-window-before-overlap.png"))
            Image.fromarray(after).save(os.path.join(SHOTS, "final-window-after-raise.png"))
            check("raised again after an overlap: the whole window pixel-exact (no stale pixels)", d.sum() == 0,
                  (int(d.sum()), bb))
            if d.sum():
                D.shot("overlap-stale", box=(0, 0, 640, 480))
        except Exception as e:
            check("overlap test ran", False, e)
        # ---- shrink to the minimum, then restore
        w = ui.window("Christmas Tree Decorator")
        rep["window_before"] = (w.x, w.y, w.w, w.h)
        gx, gy = w.x + w.w - 4, w.y + w.h - 4
        D.mo.drag(gx, gy, w.x + 60, w.y + 40, settle=3)
        settle_pic(D, 3)
        w2 = ui.window("Christmas Tree Decorator")
        rep["window_min"] = (w2.x, w2.y, w2.w, w2.h, D.word("_xt_lay"), [D.words("_xt_lr", 4, i * 4) for i in range(5)])
        D.shot("vga-minimum", box=(0, 0, 640, 480), evidence=True)
        check("the window refused to shrink below a usable minimum", w2.w >= 200 and w2.h >= 120, rep["window_min"][:4])
        check("at the minimum the layout still has the room and the toolbox",
              D.find(A_ROOM) is not None and (D.find(A_CELL) is not None or D.find(A_PAGE) is not None),
              sorted(set(x["act"] for x in D.labels() if x["a"])))
        gx, gy = w2.x + w2.w - 4, w2.y + w2.h - 4
        D.mo.drag(gx, gy, w.x + w.w - 4, w.y + w.h - 4, settle=3)
        settle_pic(D, 3)
        w3 = ui.window("Christmas Tree Decorator")
        for _ in range(2):                  # the drag can land a few pixels short: finish it
            if (w3.w, w3.h) == (w.w, w.h):
                break
            gx, gy = w3.x + w3.w - 4, w3.y + w3.h - 4
            D.mo.drag(gx, gy, gx + (w.x + w.w) - (w3.x + w3.w), gy + (w.y + w.h) - (w3.y + w3.h), settle=3)
            settle_pic(D, 3)
            w3 = ui.window("Christmas Tree Decorator")
        if (w3.x, w3.y) != (w.x, w.y):
            ui.move_window(w3, w.x, w.y)
            settle_pic(D, 3)
            w3 = ui.window("Christmas Tree Decorator")
        rep["window_restored"] = (w3.x, w3.y, w3.w, w3.h)
        restored = grab(D)
        # the criterion is "no stale pixels": the window as it stands after the
        # restore must equal the same window freshly repainted whole (F twice)
        D.key("KeyF")
        settle_pic(D, 2)
        D.key("Escape")
        settle_pic(D, 3)
        fresh = grab(D)
        wy0, wy1 = w3.y + 18, min(480, w3.y + w3.h)
        d = changed(restored[wy0:wy1, w3.x:w3.x + w3.w], fresh[wy0:wy1, w3.x:w3.x + w3.w])
        ys_, xs_ = np.nonzero(d)
        rep["restore_diff_bbox"] = (int(xs_.min()) + w3.x, int(ys_.min()) + wy0, int(xs_.max()) + w3.x,
                                    int(ys_.max()) + wy0) if len(xs_) else None
        from PIL import Image
        Image.fromarray(restored).save(os.path.join(SHOTS, "final-window-restored.png"))
        Image.fromarray(fresh).save(os.path.join(SHOTS, "final-window-fresh.png"))
        print("restore diff bbox", rep["restore_diff_bbox"], flush=True)
        check("after shrink and restore the window matches a fresh full repaint (no stale pixels)", d.sum() == 0,
              ((w3.w, w3.h), (w.w, w.h), int(d.sum())))
        if d.sum():
            D.shot("restore-diff", box=(0, 0, 640, 480))
        D.shot("vga-restored", box=(0, 0, 640, 480), evidence=True)
        check("the scene survived all of it", snapsc(D)[5] == sc0[5])
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
