#!/usr/bin/env python3
"""ESCAPEMENT: every part that changes, as poses for the CGA and the Hercules (the VGA moves by its palette).

    python3 docs/plans/floppy-flipper/esc/eprops.py [--gifs DIR]   # out/esc-props.json, out/props/

A prop is a BOX: whole bytes across, whole lines, a few pictures of it, each the plate with the part in that pose.
Its first pose is the plate exactly. A STAMP is a box whose pictures are the same at several places. ecards.py draws
them (one set of strokes for the plate and the poses); what lies OVER a part on the table lies over it in every pose.
The records and strips are ../k640/kprops.py's form, which tools/ffk640.py reads. CARDS.md has the table of them.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ecards as C  # noqa: E402
from ecards import A, BYTE, CARDS, CGA, HERC, HOLE, cardbox, draw  # noqa: E402

OUT = C.OUT
PR = os.path.join(OUT, "props")
NP = 6                                                     # poses of a flipper's stroke
PROPS = []


def add(pid, cls, driver, poses, box, often, layer=None, places=None, play=None, note="", drop=""):
    """poses: {name: strokes}, the plate's first. box: a world box, out to bytes. often: how often it changes, in words.
    layer: the name it has in ecards.layers() (what is later there is over it); None: nothing is, or it is a stamp."""
    x0, y0, x1, y1 = box
    b = (max(0, int(math.floor(x0 / 4.0)) * 4), int(math.floor(y0)), min(320, int(math.ceil(x1 / 4.0)) * 4), min(640, int(math.ceil(y1))))
    PROPS.append(dict(id=pid, kind="stamp" if places else "box", cls=cls, driver=driver, poses=poses, box=b, often=often, layer=layer, places=places,
                      play=play or {}, note=note, drop=drop, rest=next(iter(poses))))


def around(polys, pad=0.0):
    b = [s[0][1] for q in polys for s in q if not isinstance(s[0], (C.Word, C.Bits))]
    return min(q[0] for q in b) - pad, min(q[1] for q in b) - pad, max(q[2] for q in b) + pad, max(q[3] for q in b) + pad


def lamp(pid, fn, driver, layer, box=None, places=None, note="", often="now and then", half=False):
    ps = dict(off=fn(False), on=fn(True))
    if half:
        ps["half"] = fn("half")                            # (the last, so that off stays 0 and on stays 1)
    add(pid, "SLOW", driver, ps, box or around([ps["off"], ps["on"]]), often, layer, places, {"0": [["on", None]]}, note)


def records():
    # ------------------------------------------------------------ what is played with
    for i, n in enumerate(("left", "right", "claw", "top")):
        ps = dict([("none", [])] + [("p%d" % j, C.flipper(n, j / (NP - 1.0))) for j in range(NP)])
        add("flip_" + n, "MUST", "fp[%s] / swing, the nearest of %d (p0 is at rest)" % (n, NP), ps, around([p for q, p in ps.items() if q != "none"]), "every stroke",
            "flippers", play={"0": [["p0..p5", None]]}, note="`none` is the plate", drop="p2, p4")
    add("pendulum", "MUST", "the bob's angle, the nearest of 7 (%s of the swing)" % " ".join("%g" % v for v in C.PPOS), {"p%d" % k: C.pendulum(k) for k in (3, 0, 1, 2, 4, 5, 6)},
        (C.PIV[0] - 44, 191, C.PIV[0] + 44, 227), "12 a period of 2 s, less each night; never still", "pendulum", play={"0": [["p0..p6", None]]},
        note="p3 hangs straight. The rail lies over it", drop="p1, p5 (then five places)")
    for n in range(3):
        add("cup%d" % n, "FAST", "EV CUP(%d)" % n, dict(rest=C.cup(n), lit=C.cup(n, True)), around([C.cup(n)]), "when hit", "cup%d" % n, play={"0": [["lit", 0.14], ["rest", None]]})
    for n in (0, 1):
        ps = {"f%d" % k: C.fling(n, k) for k in range(4)}
        add("fling%d" % n, "FAST", "always; EV WHEEL(%d) hurries it" % n, ps, around(ps.values()), "10 a second in view; 0.05 s a pose for 0.5 s after a hit", "fling%d" % n,
            play={"0": [["f0", 0.1], ["f1", 0.1], ["f2", 0.1], ["f3", 0.1]]}, note="turns back while time runs back", drop="to 5 a second")
    add("points", "MUST", "rail points", dict(left=C.points(0), right=C.points(1)), around([C.points(0), C.points(1)]), "when thrown", "points", play={"0": [["right", None]]})
    add("trapbox", "MUST", "the music box's trap", dict(open=C.trap("trapbox", True), shut=C.trap("trapbox", False)), around([C.trap("trapbox", True)]), "a lever, a song", "trapbox",
        play={"0": [["shut", None]]}, note="open as a game begins: lever 0")
    add("trapclaw", "MUST", "the owl's trap, and its arrow in the floor", dict(shut=C.trap("trapclaw", False), open=C.trap("trapclaw", True)), around([C.trap("trapclaw", True)]), "a lever", "trapclaw", play={"0": [["open", None]]})
    add("mouse", "MUST", "mouse n; EV MOUSE(n)", {q: C.mouse(q) for q in ("look", "in", "sniff", "leap")}, C.STAMPS["mouse"][1], "look and sniff every second or so; leap when caught", None, C.STAMPS["mouse"][0],
        {"0": [["look", 1.4], ["sniff", 0.3], ["look", 0.5], ["sniff", 0.3]], "MOUSE": [["leap", 0.2], ["in", None]]}, "the three out of step", "sniff")
    add("latch", "MUST", "LATCHED UNLATCHED", dict(open=C.latch(False), shut=C.latch(True)), around([C.latch(True), C.latch(False)]), "when the mice are all caught, and 6 to 15 s later", "latch", play={"0": [["shut", None]]}, note="blinks for its last 3 s")
    add("bowl", "FAST", "the catch: armed; EV SPRING", {q: C.bowl(q) for q in ("set", "gone", "up")}, around([C.bowl(q) for q in ("set", "up")]), "when it is armed, and when it throws", "bowl",
        play={"0": [["set", None]], "dead": [["gone", None]], "SPRING": [["up", 0.25], ["set", None]]})
    add("watch", "FAST", "the catch's watch", {q: C.watch(q) for q in ("up", "left", "down", "right", "dead")}, around([C.watch("up")]), "a pose 0.08 s while a ball is held and time runs back", "watch",
        play={"0": [["up", None]], "dead": [["dead", None]], "TURNBACK": [["left", 0.08], ["down", 0.08], ["right", 0.08], ["up", 0.08]]}, note="dead: neither the ball save nor a turn back")
    ps = {("k%d" % k if v >= 0 else "up"): {cn: C.plunger(k, cn) for cn in CARDS} for k, v in enumerate(C.PULL["cga"])}
    add("plunger", "MUST", "the charge: k0 none, k1 to k6 its sixths, begun", ps, around([q["herc"] for q in ps.values()]), "a line or two at a time while a key is held", "plunger",
        play={"0": [["k0..k6", None]], "LAUNCH": [["up", 0.07], ["k1", 0.03], ["k0", None]]}, note="the ball is drawn `ball_dy` lower; from k1 or k2: up for 0.035 s, then k0. The view stands for the jump, 0.1 s or 0.05")
    PROPS[-1]["ball_dy"] = {cn: [max(0, int(round(v * card.sy))) for v in C.PULL[cn]] for cn, card in CARDS.items()}
    add("vane", "FAST", "EV VANE", {q: C.vane(q) for q in ("a", "b", "blur")}, around([C.vane("a")]), "0.8 s when a ball goes by", "vane", play={"VANE": [["blur", 0.3], ["b", 0.08], ["a", 0.1], ["b", 0.14], ["a", None]]})
    add("spin", "FAST", "EV SPIN", {q: C.spin(q) for q in ("flat", "edge", "half")}, (C.S.PADDLE[0] - 1, C.S.PADDLE[1] - 8, C.S.PADDLE[0] + 10, C.S.PADDLE[1] + 9), "0.6 s when a ball goes by", "spin",
        play={"SPIN": [["half", 0.06], ["edge", 0.06], ["half", 0.08], ["flat", 0.08], ["half", 0.12], ["edge", 0.12], ["flat", None]]})
    # ------------------------------------------------------------ who watches, and what time it is
    add("owl", "FAST", "what is asked for: 0 up, 1 across, 2 down; EV HOOT", {q: C.owl(q) for q in ("you", "shut", "half", "up", "across", "down")}, around([C.owl("you")]), "when she asks for another; a blink every 4 s", "owl",
        play={"0": [["up / across / down", 3.8], ["half", 0.06], ["shut", 0.09], ["half", 0.06]], "HOOT": [["shut", 0.12], ["you", 0.5]]}, drop="half")
    ps = {q: C.cuckoo(q) for q in ("shut", "ajar", "half", "out")}
    add("cuckoo", "FAST", "EV CUCKOO; the bird is there", ps, around([ps["out"]]), "a job done, and 20 s later", "cuckoo",
        play={"CUCKOO": [["ajar", 0.12], ["half", 0.09], ["out", None]], "BIRD": [["half", 0.09], ["ajar", 0.09], ["shut", None]]}, note="while it is out: out 0.4 s, half 0.15 s", drop="ajar")
    ps = {"h%d" % h: C.clock() + C.hands(h) for h in range(7, 13)}
    add("hour", "SLOW", "g.hour, 7 to 12", ps, (C.CK[0] - 6, C.CK[1] - 30, C.CK[0] + 30, C.CK[1] + 24), "a job done", "hour", play={"0": [["h7..h12", None]], "MISSED": [["h11 .. h7", 0.12]]},
        note="a night begins at seven and ends at twelve: no other hour is ever shown")
    ps = {"b%d" % k: C.barrel(k) for k in range(3)}
    add("barrel", "FAST", "a song plays", ps, around(ps.values()), "8 a second while a song plays", "barrel", play={"0": [["b0", 0.12], ["b1", 0.12], ["b2", 0.12]]})
    add("great", "SLOW", "always: it ticks", {"t%d" % k: C.arms(C.GREAT, k) for k in range(3)}, around([C.arms(C.GREAT, 0)[:1]]), "one tick in 0.56 s", "great",
        play={"0": [["t0", 0.56], ["t1", 0.56], ["t2", 0.56]]}, note="only its arms move, a third of their spacing: its teeth stand", drop="first of all")
    # ------------------------------------------------------------ lamps and levers
    for n in range(3):
        a, b = C.lever_arm(n, n == 0), C.lever_arm(n, n != 0)
        add("arm%d" % n, "MUST", "the lever last struck is %d" % n, dict([("over", a), ("up", b)] if n == 0 else [("up", a), ("over", b)]), around([C.lever_arm(n, True), C.lever_arm(n, False)], -0.6), "when a lever is hit", "arm%d" % n, play={"0": [["over", None]]})
    for n in range(3):
        lamp("lever%d" % n, lambda v, n=n: C.lever_lamp(n, v), "the rail is set for it", "lever%d" % n, (C.LEVERS[n][0] - 10.6, C.LEVERS[n][1] - 14.6, C.LEVERS[n][0] + 10.6, C.LEVERS[n][1] + 4.6))
        lamp("dest%d" % n, lambda v, n=n: C.dest(n, v), "the same, down by the display", "dest%d" % n, (C.WIN[n][0] - 8.6, C.WIN[n][1] - 7.4, C.WIN[n][0] + 8.6, C.WIN[n][1] + 7.4))
        lamp("wish%d" % n, lambda v, n=n: C.wish(n, v), "she wants %s" % ("the clock", "the box, the mice", "the levers, the keys")[n], "wish%d" % n, note="blinks for the wanted shot")
        lamp("song%d" % n, lambda v, n=n: C.song(n, v), "the song that is picked, or plays", "song%d" % n)
        lamp("back%d" % n, lambda v, n=n: C.back(n, v), "turn backs held > %d" % n, "back%d" % n)
    for n in range(5):
        lamp("job%d" % n, lambda v, n=n: C.job(n, v), "job %d is done; half, it is begun; blinking, it is the one asked for" % n, "job%d" % n, half=True)
    lamp("keyl", lambda v: C.key_left(0, v), "keys 0 to 2: want winding; EV KEY", None, C.STAMPS["keyl"][1], C.STAMPS["keyl"][0])
    lamp("keyr", lambda v: C.key_right(0, v), "keys 3 to 5", None, C.STAMPS["keyr"][1], C.STAMPS["keyr"][0])


# ================================================================================ the pictures
def strokes(r, n, card):
    """A pose's strokes. (The plunger's are not the same on the two cards.)"""
    st = r["poses"][n]
    return st[card.name] if isinstance(st, dict) else st


def cut(card, pics):
    """What of a box its poses change, out to whole bytes: (x0, y0, x1, y1) in the box."""
    d = np.zeros(pics[0].shape, bool)
    for p in pics[1:]:
        d |= p != pics[0]
    ys, xs = np.nonzero(d)
    n = BYTE[card.name]
    return int(xs.min()) // n * n, int(ys.min()), (int(xs.max()) // n + 1) * n, int(ys.max()) + 1


ROWL = dict(cga=2, herc=4)                                 # a box is whole scroll rows (tools/ffk640.py boxed)


def stored(card, g, r, ps):
    """The bytes the store holds of it, as tools/ffk640.py cuts them: whole bytes, whole rows; the same picture once."""
    cn, seen = card.name, set()
    wn = cardbox(card, r["box"])
    names = [n for n in ps if n != "none"]
    for dx, dy in r["places"] or [(0, 0)]:
        x, y = wn[0] + dx * card.sx, C.place_line(card, r["box"], dy)
        d = np.any([ps[n] != ps[r["rest"]] for n in names], 0)
        ys, xs = np.nonzero(d)
        b, w = BYTE[cn], ROWL[cn]
        x0, x1, y0, y1 = (x + xs.min()) // b * b, -(-(x + xs.max() + 1) // b) * b, (y + ys.min()) // w * w, -(-(y + ys.max() + 1) // w) * w
        pics = []
        for n in names:
            a = g[y0:y1, x0:x1].copy()
            t0, t1, l0, l1 = max(y, y0), min(y + ps[n].shape[0], y1), max(x, x0), min(x + ps[n].shape[1], x1)
            a[t0 - y0:t1 - y0, l0 - x0:l1 - x0] = ps[n][t0 - y:t1 - y, l0 - x:l1 - x]
            pics.append(C.packed(card, a).tobytes())
        seen.add(b"".join(pics))
    return sum(map(len, seen))


def render(ground, later):
    """Every record's pictures on both cards, with the checks."""
    faults = []
    for r in PROPS:
        r["pics"], r["cut"], r["bytes"] = {}, {}, {}
        for cn, card in CARDS.items():
            g = ground[cn]
            wn = cardbox(card, r["box"])
            under = later[cn].get(r["layer"])
            ps = {}
            for n in r["poses"]:
                st, b = strokes(r, n, card), g.copy()
                draw(b, card, st, wn, None if under is None else ~under)
                ps[n] = b[wn[1]:wn[3], wn[0]:wn[2]].copy()
                if r["id"] == "hour":                      # (its strokes are the whole clock's)
                    continue
                f = draw(np.full(g.shape, HOLE, np.uint8), card, st)               # nothing of a pose may be lost at its box's edge
                f[wn[1]:wn[3], wn[0]:wn[2]] = HOLE
                lost = (f != HOLE) & (f != g) & (~under if under is not None else True)
                if lost.any():
                    ys, xs = np.nonzero(lost)
                    faults.append("%s %s: %d of its pixels are cut off by its box on %s, at %s" % (r["id"], n, lost.sum(), cn, (xs.min() / card.sx, ys.min() / card.sy, xs.max() / card.sx, ys.max() / card.sy)))
            names = [n for n in ps if n != "none"]
            for a_, b_ in zip(names, names[1:] + names[:1]):                       # a pose drawn over another leaves nothing of it
                if r["id"][:5] == "flip_":
                    break
                b = g.copy()
                draw(b, card, strokes(r, a_, card), wn, None if under is None else ~under)
                draw(b, card, strokes(r, b_, card), wn, None if under is None else ~under)
                bad = np.zeros(g.shape, bool)
                bad[wn[1]:wn[3], wn[0]:wn[2]] = b[wn[1]:wn[3], wn[0]:wn[2]] != ps[b_]
                q2 = draw(np.full(g.shape, HOLE, np.uint8), card, strokes(r, r["rest"], card), wn, None if under is None else ~under)
                q3 = draw(np.full(g.shape, HOLE, np.uint8), card, strokes(r, b_, card), wn, None if under is None else ~under)
                bad |= (q2 != HOLE) & (q2 != 0) & (q3 == HOLE)
                if bad.any():
                    ys, xs = np.nonzero(bad)
                    faults.append("%s: %s leaves %d pixels of another pose on %s, at %.1f %.1f to %.1f %.1f" % (r["id"], b_, bad.sum(), cn, xs.min() / card.sx, ys.min() / card.sy, xs.max() / card.sx, ys.max() / card.sy))
            rest = ps[r["rest"]]
            q = rest != g[wn[1]:wn[3], wn[0]:wn[2]]
            if q.any():
                ys, xs = np.nonzero(q)
                faults.append("%s: its first pose is not the %s plate: %d pixels, at %s" % (r["id"], cn, q.sum(), ((xs.min() + wn[0]) / card.sx, (ys.min() + wn[1]) / card.sy, (xs.max() + wn[0]) / card.sx, (ys.max() + wn[1]) / card.sy)))
            for dx, dy in r["places"] or []:
                x, y = wn[0] + dx * card.sx, C.place_line(card, r["box"], dy)
                q = g[y:y + wn[3] - wn[1], x:x + wn[2] - wn[0]] != rest
                if q.any():
                    faults.append("%s at %s is another picture on %s: %d pixels" % (r["id"], (dx, dy), cn, q.sum()))
            r["pics"][cn] = ps
            c = cut(card, list(ps.values()))
            r["cut"][cn] = [wn[0] + c[0], wn[1] + c[1], wn[0] + c[2], wn[1] + c[3]]
            r["bytes"][cn] = stored(card, g, r, ps)
            names = list(ps)
            for i, a_ in enumerate(names):
                for b_ in names[i + 1:]:
                    d = int((ps[a_] != ps[b_]).sum())
                    if d < 8:
                        faults.append("%s: %s and %s are one picture on %s (%d pixels)" % (r["id"], a_, b_, cn, d))
    assert not faults, "\n" + "\n".join(faults)


def boxes(card):
    """Every sprite's own rectangle on a card: (name, x0, y0, x1, y1)."""
    out = []
    for r in PROPS:
        x0, y0, x1, y1 = r["cut"][card.name]
        base = C.place_line(card, r["box"], 0)
        for i, (dx, dy) in enumerate(r["places"] or [(0, 0)]):
            y = C.place_line(card, r["box"], dy) - base
            out.append((r["id"] + ("[%d]" % i if r["places"] else ""), x0 + dx * card.sx, y0 + y, x1 + dx * card.sx, y1 + y))
    return out


MEET = {}                                                  # pairs of boxes that meet, and the cards they do on


def meetings():
    m = {}
    for cn, card in CARDS.items():
        b = boxes(card)
        for i, p in enumerate(b):
            for q in b[i + 1:]:
                if p[1] < q[3] and q[1] < p[3] and p[2] < q[4] and q[2] < p[4]:
                    m.setdefault("%s %s" % (p[0], q[0]), []).append(cn)
    return m


# ================================================================================ to look at
def contact(card, ground, path, z=3, only=None, width=1500):
    """Every prop's poses, each on the plate with a little of what is round it."""
    rows = []
    for r in PROPS:
        if only and r["id"] not in only:
            continue
        m = 6
        b = r["box"]
        wn = cardbox(card, (max(0, b[0] - m), max(0, b[1] - 3), min(320, b[2] + m), min(640, b[3] + 3)))
        wb = cardbox(card, b)
        ts = []
        for n, p in r["pics"][card.name].items():
            if n == "none":
                continue
            g = ground[card.name].copy()
            g[wb[1]:wb[3], wb[0]:wb[2]] = p
            ts.append(C.look(card, g[wn[1]:wn[3], wn[0]:wn[2]], z))
        rows.append((r["id"] + ": " + " ".join(n for n in r["poses"] if n != "none"), ts))
    x, y, hh, at = 4, 4, 0, []
    for w_, ts in rows:
        w = max(sum(t.width + 4 for t in ts), 100)
        if x + w > width and x > 4:
            x, y, hh = 4, y + hh + 18, 0
        at.append((x, y))
        x, hh = x + w + 14, max(hh, ts[0].height)
    o = Image.new("RGB", (width, y + hh + 18), (60, 60, 74))
    from PIL import ImageDraw
    d = ImageDraw.Draw(o)
    for (w_, ts), (x, y) in zip(rows, at):
        d.text((x, y), w_[:max(16, sum(t.width + 4 for t in ts) // 6)], fill=(235, 235, 235))
        for t in ts:
            o.paste(t, (x, y + 12))
            x += t.width + 4
    o.convert("P", palette=Image.ADAPTIVE, colors=16).save(path, optimize=True)


def scene(card, ground, poses):
    """The table with some props in other poses: {id or id[n]: pose}."""
    a = ground[card.name].copy()
    for r in PROPS:
        for i, (dx, dy) in enumerate(r["places"] or [(0, 0)]):
            n = poses.get("%s[%d]" % (r["id"], i), poses.get(r["id"], "p0" if r["id"][:5] == "flip_" else r["rest"]))
            wn = cardbox(card, r["box"])
            y = C.place_line(card, r["box"], dy)
            p = r["pics"][card.name][n]
            a[y:y + p.shape[0], wn[0] + dx * card.sx:wn[0] + dx * card.sx + p.shape[1]] = p
    return a


PLAY = dict(owl="across", wish1="on", cuckoo="out", hour="h9", pendulum="p5", cup1="lit", lever1="on", arm0="up", arm1="over", dest1="on", points="right", trapbox="shut", trapclaw="open",
            job0="on", job1="on", back0="on", song2="on", barrel="b1", flip_right="p5", latch="shut", watch="left", great="t1", fling0="f1", fling1="f2", vane="blur", bowl="up", plunger="k3", spin="half",
            **{"mouse[1]": "leap", "mouse[2]": "in", "keyl[1]": "on", "keyr[0]": "on"})


def files(ground):
    os.makedirs(PR, exist_ok=True)
    for f in os.listdir(PR):
        os.remove(os.path.join(PR, f))
    recs = []
    for r in PROPS:
        o = {q: r[q] for q in ("id", "kind", "cls", "driver", "often")}
        o.update(poses=list(r["poses"]), rest=r["rest"], cards=list(CARDS), play=r["play"], box=[r["box"][0], r["box"][1], r["box"][2] - r["box"][0], r["box"][3] - r["box"][1]], cut=r["cut"])
        for q in ("places", "note", "drop", "ball_dy"):
            if r.get(q):
                o[q] = r[q]
        o["bytes"], o["strip"] = r["bytes"], {}
        if r["id"] in BEHIND:
            o["herc_store"] = "behind the regions grid"
        for cn, ps in r["pics"].items():
            sh, x, cells = np.concatenate(list(ps.values()), 1), 0, {}
            for n, p in ps.items():
                cells[n] = [x, 0, p.shape[1], p.shape[0]]
                x += p.shape[1]
            C.save(sh, C.pal(CARDS[cn]), os.path.join(PR, "%s-%s.png" % (r["id"], cn)))
            o["strip"][cn] = cells
        recs.append(o)
    doc = dict(about="ESCAPEMENT's props: ../CARDS.md. Boxes are [x, y, w, h] in world pixels and lines; `cut` is [x0, y0, x1, y1] in the card's own pixels: what the poses "
                     "change, whole bytes across. `strip` says where each picture is in props/<id>-<card>.png. The first pose is the plate.",
               herc_lines=C.HH, herc_scale=C.HY, meet=MEET, cga_sets=[dict(name=a, mode_3D8=b, colour_3D9=c, colours=list(d)) for a, b, c, d in C.SETS], props=recs)
    with open(os.path.join(OUT, "esc-props.json"), "w") as f:
        f.write(json.dumps(doc, separators=(",", ":")).replace('{"id"', '\n{"id"') + "\n")
    for cn, card in CARDS.items():
        contact(card, ground, os.path.join(PR, "CONTACT-%s.png" % cn))
        C.views(card, scene(card, ground, PLAY), os.path.join(OUT, "esc-%s-play.png" % cn), cols=4 if cn == "cga" else 2)


STORE = dict(cga=65535, herc=34512)                        # FLIPPER-SPEC 31, 77: the CGA's claim; the room behind the Hercules's blur frames
REGROOM = 0xFFF0 - 1024 - 15 - 80 * 160                    # and behind the regions grid, where a Hercules's flippers are (tools/ffk640.py store6)


BEHIND = ("flip_left", "flip_right", "flip_claw", "flip_top", "great", "plunger")                              # so these go there


def table():
    """CARDS.md's table, between its marks: the rest of that file is written by hand."""
    o = ["| part | what moves it | poses | box | CGA | Hercules | how often it changes |", "|---|---|---|---|---|---|---|"]
    for r in PROPS:
        b = "%d, %d: %d x %d" % (r["box"][0], r["box"][1], r["box"][2] - r["box"][0], r["box"][3] - r["box"][1]) + (", at %d places" % len(r["places"]) if r["places"] else "")
        o.append("| `%s` | %s | %s | %s | %d | %d | %s |" % (r["id"], r["driver"], " ".join(r["poses"]), b, r["bytes"]["cga"], r["bytes"]["herc"], r["often"]))
    t = {cn: sum(r["bytes"][cn] for r in PROPS) for cn in CARDS}
    f = sum(r["bytes"]["herc"] for r in PROPS if r["id"] in BEHIND)
    o.append("| **all %d sprites** | | | | **%d** | **%d** | |" % (len(boxes(CGA)), t["cga"], t["herc"]))
    path = os.path.join(HERE, "CARDS.md")
    if os.path.exists(path):
        s = open(path).read()
        a, b = "<!-- table: eprops.py writes it -->\n", "<!-- end of the table -->"
        i, j = s.index(a) + len(a), s.index(b)
        with open(path, "w") as h:
            h.write(s[:i] + "\n".join(o) + "\n" + s[j:])
    return t, f


def main():
    ground, later = {}, {}
    for cn, card in CARDS.items():
        later[cn] = {}
        ground[cn] = C.ground(card, later[cn])
    records()
    render(ground, later)
    m = meetings()
    assert m == MEET, "boxes that meet: %r" % m
    files(ground)
    t, f = table()
    n = len(boxes(CGA))
    print("%d props, %d sprites (at most 104)" % (len(PROPS), n))
    print("CGA      %6d bytes of poses, of %d" % (t["cga"], STORE["cga"]))
    print("Hercules %6d: %d (the flippers, `great` and `plunger`) behind the regions grid (room %d), %d behind the blur frames (room %d)" % (t["herc"], f, REGROOM, t["herc"] - f, STORE["herc"]))
    assert n <= 104 and t["cga"] <= STORE["cga"] and f <= REGROOM and t["herc"] - f <= STORE["herc"]


if __name__ == "__main__":
    main()
