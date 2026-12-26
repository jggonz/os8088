#!/usr/bin/env python3
"""What 640K's show between games and its help pages are held to: the RULE played by itself, from the tools the game's are made with
and never from the bytes the page reads.    kref.py 640k KEYS OUT.json      KEYS = the page's own rows, [[what, which], ...]

show   image by image (k640/ATTRACT.md, FLIPPER-SPEC 64): the view's line, the leg, the page of words, every lamp of a group that is set
help   each page as sim/ffhelp.py's own render() draws it, of a table whose pixels say WHERE they are: so a pixel is a place of the
       table or one of the page's four inks; and the colours of the page's look, as tools/ffk640.py gives them to the game"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
from pagelib import PLAN, SIM, TOOLS  # noqa: E402

UP = os.path.join(PLAN, "k640")
sys.path[:0] = [UP, SIM, TOOLS]
import numpy as np  # noqa: E402
import ffattract  # noqa: E402
import ffhelp  # noqa: E402
import kshow  # noqa: E402

IMAGES = 1500                                      # every leg, and MONO again
LEGS = ["mono", "cga", "ega", "vga", "saver-vga"]
PAGES = ["atitle", "atkey", "high", "atplay", "athelp"]          # ATTRACT.md, "The words"


def show():
    d = ffattract.make()["camera"]["vga"]
    gs, out = kshow.groups(), []
    cam, way, rest, leg, stood = 400, -1, 0, 0, True
    lit = {}
    for a in range(1, IMAGES + 1):
        if rest:
            rest -= 1
        else:
            cam = min(400, max(0, cam + way * d["speed"]))
            if cam in (0, 400):
                way, rest = -way, d["hold_images"]
        stands = cam in (0, 400)
        if stands and not stood:
            leg = (leg + 1) % 5
        stood = stands
        for g in gs:
            if a >= g["pay"]:
                m = g["steps"][(a + g["phase"]) // g["period"] % len(g["steps"])]
                lit.update({x: m >> i & 1 for i, x in enumerate(g["lamps"])})
        out.append([cam, leg, PAGES[a // d["page_images"] % 5], "".join(str(lit.get(x, 2)) for x in sorted(x for g in gs for x in g["lamps"]))])
    return dict(images=out, lamps=sorted(x for g in gs for x in g["lamps"]))


def helps(keys):
    import khelp
    spec = importlib.util.spec_from_file_location("ffk640", os.path.join(TOOLS, "ffk640.py"))
    F = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(F)
    d = ffhelp.decode(khelp.chunk())
    arrows = {"←": "\x80", "→": "\x81", "↑": "\x82", "↓": "\x83"}
    own = [it for it in d["pages"][0]["items"] if it[0] != ffhelp.I_TEXT or not 10 <= it[2] <= 20]
    for i, (what, which) in enumerate(keys):       # the first page's keys are this page's
        if i < 2:
            own.append((ffhelp.I_TEXT, 0, 10 + i, "\x04" + str(i + 1)))
        own += [(ffhelp.I_TEXT, 2, 10 + i, "\x02" + what), (ffhelp.I_TEXT, 17, 10 + i, "".join(arrows.get(c, c) for c in which))]
    d["pages"][0]["items"] = own
    y, x = np.mgrid[0:600, 0:320]
    where = np.dstack([x & 255, y & 255, 128 | x >> 8 | (y >> 8) << 1]).astype(np.uint8)
    font, out = ffhelp.tallx(), []
    for k, (look, *ink) in enumerate(khelp.LOOKS):
        r = ffhelp.render("vga", dict(d, colours=[(i, i, i) for i in range(4)]), k, where, font).astype(int)
        at = (r[..., 0] | (r[..., 2] & 1) << 8) + 320 * (r[..., 1] | (r[..., 2] >> 1 & 3) << 8)
        out.append(dict(look=F.LOOKS[look], ink=ink, map=np.where(r[..., 2] & 128, at, -1 - (r[..., 0] >> 2)).ravel().tolist()))
    return out, {n: colours(F, n) for n in [p["look"] for p in out] + LEGS}


def colours(F, look):
    art, led, runs, asleep, on, off, _, _ = F.look_colours(look)
    info = F.build_json()["runs"]
    return dict(art=list(art), led=list(led), on=list(on), off=list(off),
                runs={n: dict(start=info[n]["start"], sets=[list(f) for f in runs[n][1]] + ([list(asleep[n])] if asleep[n] else [])) for n in F.RUN_ORDER})


if __name__ == "__main__":
    pages, looks = helps(json.loads(sys.argv[2]))
    with open(sys.argv[3], "w") as f:
        json.dump(dict(show=show(), help=pages, looks=looks, legs=LEGS), f)
