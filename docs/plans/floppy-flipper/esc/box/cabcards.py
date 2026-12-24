#!/usr/bin/env python3
"""THE CABINET, finished, for the CGA and the Hercules: painters that drop into ../ecards.py. Nothing there is changed.

    python3 docs/plans/floppy-flipper/esc/box/cabcards.py      # out/cabinet-cards.png, out/cabinet-props.png; checks the prop boxes

put() lays them over ecards.py's own. ../eprops.py needs no change: every prop keeps its name, its poses and its driver,
and its box follows its painter. BOXES.md has the list. The numbers of the box itself are cabinet.py's.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import boxcards as BC  # noqa: E402
import ecards as K  # noqa: E402
from boxcards import A, C2, LA, bq, bx, both, circ, line, poly, rect, star, sun  # noqa: E402
from cabinet import HT, MOUTH, STRAPS, SUN  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

SONGAT = ((65.5, 301.5), (88.5, 294.5), (111.5, 287.5))
WAY = ((34.4, 254.4, -135, 3.6), (34.8, 263.0, -108, 4.6), (35.6, 271.6, -92, 4.6), (36, 300, -90, 4.6), (36.5, 310, -90, 4.6))


def musicbox():
    """An outline, a lid with a mouth in its edge, the works in the dark, and a front with its three stops."""
    up = lambda p: (p[0], p[1] - HT / A)                                                   # noqa: E731
    Cp, Dp = K.S.BOX[2], K.S.BOX[3]
    s = [(poly(K.S.BOX, 4.0), 0, 0), (poly(K.S.BOX, 2.0), 3, 1), (poly(K.S.BOX, -0.6), 0, 0)]
    lid = bq(2.4, 2.4, LA - 2.4, 14.6)
    s += [(lid, C2, 0.25)] + sun(lid, SUN, 14.6, 4.8, 11.5, 7) + star(LA - 9.4, 7.4, 4.0)
    m = lambda g: bq(MOUTH - 8.6 - g, -0.4, MOUTH + 8.6 + g, 7.0 + g)                       # noqa: E731
    s += [(both(m(2.9), lid), 0, 0), (m(1.7), 3, 1), (bq(MOUTH - 8.6, 0.8, MOUTH + 8.6, 7.0), 0, 0), (bq(0, 14.6, LA, 16.0), 3, 1)]   # its lip joins the frame
    front = poly([up(Dp), up(Cp), Cp, Dp], -0.4)
    s += [(front, 0, 0), (front, ("row", 0, 2), 0.25), (line([up(Dp), up(Cp)], 1.1), 3, 1)]
    for f in STRAPS:
        x, y = 52 + 72 * f, 314 - 22 * f
        s += [(rect(x - 2.6, y - 16.0, x + 2.6, y + 7.0), 0, 0), (rect(x - 1.4, y - 15.6, x + 1.4, y + 6.2), 1, 1)]
    # the drum's arbor comes out by a boss; the drive goes in by a gland
    s += [(circ(43.6, 285, 4.4, 5.0), 0, 0), (circ(43.8, 285, 3.2, 4.0), 3, 1)]
    return s + [(rect(120.0, 268.6, 127.0, 282.4), 0, 0), (rect(121.0, 269.6, 123.6, 281.4), 2, 1), (rect(124.6, 271.4, 126.4, 279.6), 2, 1)]


def barrel(k):
    return BC.works(k, 13, 62, 22.4, 5.0, 28.8, 34.0)


def song(k, lit=False):
    x, y = SONGAT[k]
    a = K.Bits(int(math.floor(x - 3.5 + 0.5)), int(round(y - 3.4)), K.SONG[k])
    return K.lens(a.x + 3.5, a.y + 3.5, 7.4, lit, a, (2, 2, 1)[k])


def spin(pose):
    """The paddle wheel on the drum's arbor: two cheeks and its blades, a third of the way from one to the next each pose."""
    s = [(rect(30, 278, 43, 292), 0, 0), (rect(30, 284.4, 43, 285.6), 1, 1), (rect(30, 282, 31.4, 288), 3, 1)]
    s += [(rect(33, 279, 41, 291), 2, 1), (rect(34, 279, 40, 291), 0, 0)]
    for y in {"flat": (279, 284.2, 289.6), "half": (280.6, 286.4), "edge": (282.4, 288.2)}[pose]:
        s.append((rect(34, y, 40, y + 1.7), 3, 1))
    return s


def lane_arrows():
    """ecards.py's own over the clock; up the alley the last two turn, into the hole under the rail."""
    s = OLD["lane_arrows"]()[:-8]
    for x, y, ang, w in WAY:
        c = K.chevron(x, y, ang, w, 0.9)
        s += [(K.grow(c, 1.0), 0, 0), (c, 1, 1)]
    return s


def shafts():
    """The short one to the box is a rod of its own now: threaded, not a groove with a scratch in it."""
    s = OLD["shafts"]()
    s += [(line([(127, 276), (145.4, 279.2)], 5.8), 0, 0), (line([(127, 276), (145.4, 279.2)], 2.9), 1, 1)]
    for j in range(5):
        x, y = 129.4 + 3.8 * j, 276.4 + 0.66 * j
        s.append((line([(x - 0.9, y + 3.0), (x + 0.9, y - 3.0)], 0.75), 0, 0))
    for q in ([(147, 273), (147, 286), (151.5, 282.5), (151.5, 276.5)], [(149, 283), (163, 283), (160, 288), (152, 288)]):
        s += K.solid(poly(q), 2, 1, 1.2)                                      # the wheels it is turned by, again on top
    return s


def layers():
    """The songs' lamps are ON the box: they come after it and its works."""
    o = OLD["layers"]()
    songs = [q for q in o if q[0] and q[0].startswith("song")]
    o = [q for q in o if q not in songs]
    i = next(i for i, q in enumerate(o) if q[0] == "barrel")
    return o[:i + 1] + songs + o[i + 1:]


MINE = dict(musicbox=musicbox, barrel=barrel, song=song, spin=spin, lane_arrows=lane_arrows, shafts=shafts, layers=layers, SONGAT=SONGAT)
OLD = {n: getattr(K, n) for n in MINE}


def put(on=True):
    for n, f in (MINE if on else OLD).items():
        setattr(K, n, f)


def props():
    """../eprops.py's own records and renderer over these painters: its check that no two boxes meet, and the bytes."""
    import eprops as P
    got = {}
    for on in (False, True):
        put(on)
        P.PROPS.clear()
        ground, later = {}, {}
        for cn, card in K.CARDS.items():
            later[cn] = {}
            ground[cn] = K.ground(card, later[cn])
        P.records()
        P.render(ground, later)
        got[on] = {r["id"]: (dict(r["bytes"]), r["cut"], r["pics"]) for r in P.PROPS}
        t = {cn: sum(r["bytes"][cn] for r in P.PROPS) for cn in K.CARDS}
        f = sum(r["bytes"]["herc"] for r in P.PROPS if r["id"] in P.BEHIND)
        print("%s: %d sprites; CGA %d of %d; Hercules %d behind the grid of %d, %d behind the blur of %d; boxes that meet: %s" % (
            "finished" if on else "today   ", len(P.boxes(K.CGA)), t["cga"], P.STORE["cga"], f, P.REGROOM, t["herc"] - f, P.STORE["herc"], P.meetings() or "none"))
    for n in got[True]:
        if got[True][n][0] != got[False][n][0] or got[True][n][1] != got[False][n][1]:
            print("   %-9s bytes %s -> %s, CGA cut %s -> %s" % (n, got[False][n][0], got[True][n][0], got[False][n][1]["cga"], got[True][n][1]["cga"]))
    return {c: {n: got[True][n][2][c] for n in ("barrel", "spin", "song0", "song1", "song2")} for c in K.CARDS}


def main():
    put(False)
    old = {c: K.with_flippers(k, K.ground(k)) for c, k in K.CARDS.items()}
    was = {c: K.lz4(k, K.ground(k)) for c, k in K.CARDS.items()}
    put(True)
    new = {c: K.with_flippers(k, K.ground(k)) for c, k in K.CARDS.items()}
    print({c: "plate %d, %+d" % (K.lz4(k, K.ground(k)), K.lz4(k, K.ground(k)) - was[c]) for c, k in K.CARDS.items()})
    w, h = K.look(K.CGA, new["cga"][int(208 * K.CGA.sy):int(372 * K.CGA.sy), 0:200 * K.CGA.sx], 5).size
    o = Image.new("RGB", (2 * w + 10, 2 * (h + 24)), (58, 60, 70))
    g = ImageDraw.Draw(o)
    for r, (c, card) in enumerate(K.CARDS.items()):
        for q, (a, say) in enumerate(((old, "as it is"), (new, "the cabinet"))):
            g.text((q * (w + 10) + 6, r * (h + 24) + 7), "%s, %s" % (c.upper(), say), fill=(235, 235, 235))
            o.paste(K.look(card, a[c][int(208 * card.sy):int(372 * card.sy), 0:200 * card.sx], 5).resize((w, h), Image.NEAREST), (q * (w + 10), r * (h + 24) + 22))
    o.save(os.path.join(HERE, "out", "cabinet-cards.png"), optimize=True)
    ps = props()
    y, rows = 4, []
    for c, card in K.CARDS.items():
        x, tall = 4, 0
        for n, pics in ps[c].items():
            for p in pics.values():
                im = K.look(card, p, 6)
                rows.append((im, x, y))
                x, tall = x + im.width + 6, max(tall, im.height)
            x += 14
        y += tall + 10
    o = Image.new("RGB", (max(x + i.width for i, x, _ in rows) + 6, y), (58, 60, 70))
    for im, x, yy in rows:
        o.paste(im, (x, yy))
    o.save(os.path.join(HERE, "out", "cabinet-props.png"), optimize=True)
    put(False)


if __name__ == "__main__":
    main()
