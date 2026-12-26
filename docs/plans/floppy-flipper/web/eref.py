#!/usr/bin/env python3
"""What ESCAPEMENT's show between games and its help pages are held to: the RULE played by itself, from the tools the game's are made
with and never from the bytes the page reads (kref.py is 640K's).    eref.py escapement KEYS OUT.json      KEYS = the page's own rows

show   image by image (../esc/ATTRACT.md, FLIPPER-SPEC 64, 115.4): the view's line, the hour, the page of words, every lamp
help   each page as sim/ffhelp.py's own render() draws it, of a table whose pixels say WHERE they are: so a pixel is a place of the
       table or one of the page's four inks; and the end of the table its pictures are of"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
from pagelib import PLAN, SIM, TOOLS  # noqa: E402

UP = os.path.join(PLAN, "esc")
sys.path[:0] = [UP, SIM, TOOLS]
import numpy as np  # noqa: E402
import ffattract  # noqa: E402
import ffhelp  # noqa: E402
import ehelp  # noqa: E402
import eshow  # noqa: E402

FOOT, HOURS = 440, 6                               # 640 lines less a view; seven o'clock to twelve
IMAGES = 1900                                      # every hour, and seven again
PAGES = ["atitle", "atplay", "open1", "open2", "open3", "high", "athelp"]        # ATTRACT.md, "The words"


def show():
    d = ffattract.make()["camera"]["vga"]
    gs, out = eshow.groups(), []
    cam, way, rest, leg, stood, lit = FOOT, -1, 0, 0, True, [0] * len(eshow.LAMPS)
    for a in range(1, IMAGES + 1):
        if rest:
            rest -= 1
        else:
            cam = min(FOOT, max(0, cam + way * d["speed"]))
            if cam in (0, FOOT):
                way, rest = -way, d["hold_images"]
        stands = cam in (0, FOOT)
        if stands and not stood:
            leg = (leg + 1) % HOURS
        stood = stands
        for g in gs:
            if a >= g["pay"]:
                m = g["steps"][(a + g["phase"]) // g["period"] % len(g["steps"])]
                for i, x in enumerate(g["lamps"]):
                    lit[x] = m >> i & 1
        out.append([cam, leg, PAGES[a // d["page_images"] % len(PAGES)], "".join(map(str, lit))])
    return dict(images=out, lamps=eshow.LAMPS, lead=d["hold_images"])


def helps(keys):
    raw = ehelp.chunk()
    d = ffhelp.decode(raw)
    arrows = {"←": "\x80", "→": "\x81", "↑": "\x82", "↓": "\x83"}
    rows = [it[2] for it in d["pages"][0]["items"] if it[0] == ffhelp.I_TEXT and it[1] == 17]          # (its list of keys)
    lo, hi = min(rows), max(rows)
    own = [it for it in d["pages"][0]["items"] if it[0] != ffhelp.I_TEXT or not lo <= it[2] <= hi]
    for i, (what, which) in enumerate(keys):       # the first page's keys are this page's
        if i < 2:
            own.append((ffhelp.I_TEXT, 0, lo + i, "\x04" + str(i + 1)))
        own += [(ffhelp.I_TEXT, 2, lo + i, "\x02" + what), (ffhelp.I_TEXT, 17, lo + i, "".join(arrows.get(c, c) for c in which))]
    d["pages"][0]["items"] = own
    y, x = np.mgrid[0:640, 0:320]
    where = np.dstack([x & 255, y & 255, 128 | x >> 8 | (y >> 8) << 1]).astype(np.uint8)
    font, out, ends = ffhelp.tallx(), [], [e for _, e in ehelp.pages(ehelp._ffhelp(), ehelp.Features())]
    for k in range(raw[1]):
        r = ffhelp.render("vga", dict(d, colours=[(i, i, i) for i in range(4)]), k, where, font).astype(int)
        at = (r[..., 0] | (r[..., 2] & 1) << 8) + 320 * (r[..., 1] | (r[..., 2] >> 1 & 3) << 8)
        out.append(dict(end=ends[k], map=np.where(r[..., 2] & 128, at, -1 - (r[..., 0] >> 2)).ravel().tolist()))
    return dict(pages=out, ink=[ehelp.GROUND, ehelp.WORDS, ehelp.ACCENT, ehelp.MARK])


if __name__ == "__main__":
    with open(sys.argv[3], "w") as f:
        json.dump(dict(show=show(), help=helps(json.loads(sys.argv[2]))), f)
