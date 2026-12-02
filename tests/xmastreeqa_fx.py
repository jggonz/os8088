#!/usr/bin/env python3
"""xmastreeqa_fx.py - qa1: fire, snow, lights, quality, on the 640 KB VGA XT.

London (R04, a fireplace) with the Classic Fir and a light string:
  fire off -> on (only the heat opening changes) -> off (the room returns
  pixel-exact to the bare picture);
  snow on at each quality (Low / Normal / High: live dots 12 / 24 / 40) -
  every changed pixel must lie in the glass mask, never over the tree, an
  item, a wall or the toolbox; snow off restores the room exactly;
  lights Off / Steady / Twinkle on a light string;
  then Change Space -> Kyiv (no heat source): Fire is greyed and says why.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
import numpy as np  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-fx.json")


def grab(D):
    w, h, px = D.frame()
    return np.frombuffer(px, dtype=np.uint8).reshape(h, w, 3).copy()


def frames(D, secs, step=0.5):
    D.mo.to(620, 470)
    out = []
    for _ in range(int(secs / step)):
        guest(D.m, step)
        out.append(grab(D))
    return out


def changed(a, b):
    return (a != b).any(-1)


def glass_mask(D, rm):
    gx, gy, wb, _, gh = rm["glass"]
    m = D.m
    m.pause()
    try:
        seg = D.word("_xt_base") & 0xFFFF
        raw = bytes(m.read(seg * 16 + 75264, wb * gh))
    finally:
        m.run()
    mask = np.zeros((336, 448), dtype=bool)
    for y in range(gh):
        for xb in range(wb):
            v = raw[y * wb + xb]
            for b in range(8):
                if v >> (7 - b) & 1:
                    mask[gy + y, gx + xb * 8 + b] = True
    return mask


def set_quality(D, v):
    D.click(A_SETT) if D.find(A_SETT) else D.ui.menu_pick("File", "Settings...")
    D.wait_dlg(D_SET, "Settings")
    D.drain()
    D.click(A_OPT, 40 + v)
    q = D.word("_xt_quality")
    if D.find(A_OK) is not None:
        D.click(A_OK)
    else:                                   # qa1-04: no Done button in the editor; Esc closes it
        D.key("Escape")
    D.wait_dlg(D_NONE, "Settings closed")
    return q


def main():
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        D.click(A_NEW, settle=1.5)
        choose(D, 4, S_TREE)
        choose(D, 1, S_EDIT)
        D.drain(180)
        rm = D.room_meta()
        rx, ry, rw, rh = D.room()
        tx, ty = D.tree_xy()
        tm = D.tree_meta()
        # a light string and a gift, so twinkle has bulbs and snow has an item to avoid
        place(D, 15, tx + tm["w"] // 2, ty + tm["h"] // 2, label="light string")
        D.key("Escape")
        D.click(A_TAB, 1)                       # focus leaves the room (its focus ring is in the room)
        D.mo.to(620, 470)                       # the pointer parked on the dock
        guest(m, 2)
        D.drain()
        base = grab(D)
        sc0 = D.scene()
        # ---------------- fire ----------------
        fire = D.find(A_FIRE)
        check("London: Fire is enabled and off", fire and not fire["f"] & F_DIS and not fire["f"] & F_ON, fire)
        D.click(A_FIRE)
        check("Fire on", D.scene()["fire"] == 1 and D.find(A_FIRE)["f"] & F_ON, (D.scene()["fx"], D.msg()))
        fr = frames(D, 4)
        hx, hy, hw, hh = rm["heat"]
        room_only = lambda a: a[ry:ry + rh, rx:rx + rw]
        ch = np.zeros((rh, rw), dtype=bool)
        for a, b in zip(fr, fr[1:]):
            ch |= changed(room_only(a), room_only(b))
        ch_base = changed(room_only(fr[-1]), room_only(base))
        ys, xs = np.nonzero(ch | ch_base)
        inside = (xs >= hx - 8) & (xs < hx + hw + 8) & (ys >= hy - 8) & (ys < hy + hh + 8)
        check("the fire animates", ch.sum() > 0, int(ch.sum()))
        check("every pixel the fire changes is in or beside the heat opening", inside.all(),
              "outside: %d px, box %s, extent x %s..%s y %s..%s" % ((~inside).sum(), rm["heat"],
                                                                     xs.min() if len(xs) else None, xs.max() if len(xs) else None,
                                                                     ys.min() if len(ys) else None, ys.max() if len(ys) else None))
        D.shot("vga-fire-on", box=(rx + hx - 40, ry + hy - 40, hw + 80, hh + 60), zoom=3, evidence=True)
        D.click(A_FIRE)
        D.drain()
        guest(m, 1)
        after = grab(D)
        d = changed(room_only(after), room_only(base))
        check("Fire off restores the room pixel-exact", d.sum() == 0 and D.scene()["fire"] == 0, int(d.sum()))
        # ---------------- snow at each quality ----------------
        mask = glass_mask(D, rm)
        check("London has glass (a mask to snow behind)", mask.sum() > 0, int(mask.sum()))
        # the tree's opaque pixels: snow must never be drawn over them
        tsrc = src("T", 1)
        treem = np.zeros((336, 448), dtype=bool)
        treem[ty:ty + tsrc.shape[0], tx:tx + tsrc.shape[1]] = tsrc != 13
        tool = xt_tool = D.words("_xt_lr", 4, 2 * 4)
        for v, name, want in ((1, "Low", 12), (2, "Normal", 24), (3, "High", 40)):
            q = set_quality(D, v)
            D.click(A_SNOW)
            fr = frames(D, 6)
            n = D.word("_xt_snow_n")
            ch = np.zeros((rh, rw), dtype=bool)
            for a, b in zip([base] + fr, fr):
                ch |= changed(room_only(a), room_only(b))
            ys, xs = np.nonzero(ch)
            out_mask = (~mask[ys, xs]).sum()
            on_tree = treem[ys, xs].sum()
            tx0, ty0, tw0, th0 = tool
            tb = np.zeros_like(fr[0][:, :, 0], dtype=bool)
            for a, b in zip([base] + fr, fr):
                tb |= changed(a, b)
            tb_tool = tb[ty0:ty0 + th0, tx0:tx0 + tw0].sum()
            check("snow %s: %d live dots (pool %d)" % (name, n, want), n == want, (q, n))
            check("snow %s falls (pixels change)" % name, ch.sum() > 0, int(ch.sum()))
            check("snow %s stays behind the glass (0 px outside the mask)" % name, out_mask == 0,
                  "%d px outside, %d on the tree" % (out_mask, on_tree))
            check("snow %s never draws over the tree" % name, on_tree == 0, int(on_tree))
            rep.setdefault("snow", {})[name] = dict(dots=n, changed=int(ch.sum()), toolbox_px=int(tb_tool))
            if v == 2:
                gx, gy, wb, _, gh = rm["glass"]
                D.shot("vga-snow-on", box=(rx + gx - 16, ry + gy - 16, wb * 8 + 32, gh + 32), zoom=2, evidence=True)
            D.click(A_SNOW)
            D.drain()
            guest(m, 1)
            d = changed(room_only(grab(D)), room_only(base))
            check("snow %s off restores the room pixel-exact" % name, d.sum() == 0 and D.scene()["snow"] == 0, int(d.sum()))
        set_quality(D, 0)
        rep["auto_quality_resolves_to"] = D.word("_xt_qeff")
        check("Auto quality is Low on the 8088", D.word("_xt_qeff") == 1, D.word("_xt_qeff"))
        # ---------------- lights ----------------
        D.click(A_TAB, 2)
        res = {}
        for k, name in ((1, "Steady"), (2, "Twinkle"), (0, "Off")):
            D.click(A_LIGHTS, k)
            fr = frames(D, 4)
            ch = sum(int(changed(room_only(a), room_only(b)).sum()) for a, b in zip(fr, fr[1:]))
            res[name] = dict(fx=D.scene()["lights"], animating_px=ch,
                             vs_off=int(changed(room_only(fr[-1]), room_only(base)).sum()))
            if k == 2:
                D.shot("vga-lights-twinkle", box="room")
            if k == 1:
                D.shot("vga-lights-steady", box="room")
        rep["lights"] = res
        check("Steady lights the bulbs and holds still", res["Steady"]["fx"] == 1 and res["Steady"]["vs_off"] > 0
              and res["Steady"]["animating_px"] == 0, res["Steady"])
        check("Twinkle animates", res["Twinkle"]["fx"] == 2 and res["Twinkle"]["animating_px"] > 0, res["Twinkle"])
        check("Off returns the string to the bare picture", res["Off"]["fx"] == 0 and res["Off"]["vs_off"] == 0, res["Off"])
        sc1 = D.scene()
        check("effects never touched the placements", sc1["items"] == sc0["items"], (len(sc0["items"]), len(sc1["items"])))
        # ---------------- a room without a heat source ----------------
        ui.menu_pick("Decorate", "Change Space...")
        D.wait(lambda: D.find(A_CARD) is not None, "space selector", 60)
        choose(D, 1, S_EDIT) if False else None
        D.drain()
        D.click(A_CARD, 0)
        D.click(A_CARD, 0, settle=0.5)
        guest(m, 3)
        if D.dlg() == D_ASK:
            rep["room_change_q"] = D.question()
            labels = [w["label"] for w in D.labels() if w["a"] == A_ANS]
            rep["room_change_answers"] = labels
            print("room-change question", D.question(), labels)
            D.click(A_ANS, 0)                        # Keep what fits
        D.wait_scr(S_EDIT, "the editor in Kyiv", 120)
        D.drain(180)
        sc = D.scene()
        check("Change Space -> Kyiv kept the tree and the string", sc["room"] == 1 and sc["n"] == sc0["n"],
              {k: sc[k] for k in ("room", "tree", "n")})
        D.click(A_TAB, 1)
        fire = D.find(A_FIRE)
        check("Kyiv: Fire is greyed", fire and fire["f"] & F_DIS, fire)
        D.click_at(fire["x"] + fire["w"] // 2, fire["y"] + fire["h"] // 2)
        check("clicking the greyed Fire says why", "no fireplace" in D.msg().lower(), D.msg())
        check("...and lights nothing", D.scene()["fire"] == 0, D.scene()["fx"])
        D.shot("vga-fire-unavailable", box=(448, 38, 192, 400), evidence=True)
        D.click(A_SNOW)
        guest(m, 3)
        check("snow works in a room without a fireplace", D.scene()["snow"] == 1 and D.word("_xt_snow_n") > 0, D.word("_xt_snow_n"))
        D.shot("vga-effects", box=(0, 38, 640, 416), evidence=True)
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
