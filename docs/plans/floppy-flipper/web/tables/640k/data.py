"""640K's data file for the page: the picture, the balls, the clips and pages of the display, the music.

A copy of ../../../k640/page/mkpage.py's build(), which goes on building k640.html. kpage.js, kprops.js and
kpropsin.py beside this file are that page's own, byte for byte (`webcheck.js` says so, or says what differs).
"""
import json
import os
import sys

from pagelib import PLAN, ROOT, SIM, TOOLS, b64, rd, thumb, unlz, z

UP = os.path.join(PLAN, "k640")
NAME = "640K"
LINE = "A pinball table inside a PC."
CODE = [os.path.join(UP, "ksim.js"), "kpage.js", "kprops.js", "table.js"]

BALLS = [("bit", "Bit", "ball/out2/k640-ball-bit.json", "A 0 and a 1. The digits light when it is struck."),
         ("phosphor", "Phosphor", "ball/out3/k640-ball-phosphor.json", "One side lit, one dark. It glows, flares when struck, and reddens with Turbo's heat."),
         ("mouse", "Mouse", "ball/out/k640-ball-1.json", "Out of a mouse: rubber, lint and a worn patch."),
         ("chip", "Chip", "ball/out/k640-ball-2.json", "Steel, etched with a die."),
         ("faces", "Faces", "ball/out/k640-ball-5.json", "The PC's own characters 1 and 2.")]


def balls():
    out, poles = [], None
    for bid, label, path, note in BALLS:
        d = json.loads(rd(UP, path))
        un = lambda b: z(unlz(b["z"], b["n"]))                      # noqa: E731
        poles = poles or d["poles"]
        assert poles == d["poles"], bid
        out.append(dict(id=bid, label=label, note=note, frames=un(d["frames"]), blur=un(d["blur"]), spark=un(d["spark"]["frames"]),
                        bhot=d["bhot"], start=d["start"], pals=d["pals"], glow=d.get("glow", {}).get("states")))
    return dict(poles=poles, list=out)


def clips(names):
    blob, out = bytearray(), []
    for name in names:
        m = json.loads(rd(UP, "clips", name + ".json"))
        raw = open(os.path.join(UP, "clips", name + ".raw"), "rb").read()
        assert (m["w"], m["h"], m["levels"], m["fps"]) == (64, 24, 4, 12) and len(raw) == m["frames"] * 1536 and max(raw) < 4
        blob += bytes(raw[i] | raw[i + 1] << 2 | raw[i + 2] << 4 | raw[i + 3] << 6 for i in range(0, len(raw), 4))
        out.append([name, m["frames"]])
    return dict(px=z(blob), list=out)


def pages():
    d = json.loads(rd(UP, "clips", "kscenes.json"))
    return dict(sprites=d["sprites"], pages=[dict(name=p["name"], elements=p["elements"]) for p in d["pages"]])


def show():
    """The show between games: kshow.py's bytes, and what the engine's own file says of it (apps/flipper/ffk640t.inc: its pages
    in their order, its legs, the images a game waits for it to be out of the way). Its pace is the player's, every table's."""
    import re
    import ffattract
    import kshow
    inc = rd(ROOT, "apps", "flipper", "ffk640t.inc")
    n = {m[1]: int(m[2]) for m in re.finditer(r"^FFKA_(\w+)\s+equ\s+(\d+)", inc, re.M)}
    names = [w.lower() for w in re.search(r"^ffka_pages:\s*db\s+(.*)$", inc, re.M)[1].replace("FFWP_", "").replace(" ", "").split(",")]
    own = {p["name"] for p in json.loads(rd(UP, "clips", "kscenes.json"))["pages"]}
    assert len(names) == kshow.PAGES and set(names) <= own, names
    # a lamp by its number (FFKL_*) as the page has it: the art's name for it, and which of them
    art, at = json.loads(rd(UP, "out", "k640-build.json"))["lamps"], {}
    for k, v in kshow.L.items():
        a = {"SIGN": "mem640", "DRIVEIN": "drive"}.get(k, k.lower())        # (the drive's two arrows are one lamp)
        if a in art:
            at.update({v + i: [a, i] for i in range(art[a]["n"])})
    at.update({n["CHIP"] + i: ["chips", i] for i in range(art["chips"]["n"])})
    lamps = sorted(x for g in kshow.groups() for x in g["lamps"])
    pace = ffattract.page_data()
    return dict(chunk=b64(kshow.chunk()), lamps={x: at[x] for x in lamps}, pages=names, legs=n["LEGS"], wait=n["WAIT"],
                speed=pace["speed"], hold=pace["hold"], page=pace["page"])


def help_():
    import ffhelp
    import khelp
    font = ffhelp.tallx()
    return dict(chunk=b64(khelp.chunk()), font=b64(bytes(v for c in range(32, 127) for v in font[c])))


def picture():
    """The whole table as the VGA shows it with every card in and every lamp lit, for the picker: 600 x 320 x (r, g, b)."""
    import base64
    import zlib
    import numpy as np
    a, B = json.loads(rd(UP, "out", "k640.json")), json.loads(rd(UP, "out", "k640-build.json"))
    pal = np.frombuffer(base64.b64decode(a["pal"]), np.uint8).copy()

    def put(at, h):
        v = np.frombuffer(bytes.fromhex(h), np.uint8)
        pal[at * 3:at * 3 + len(v)] = v
    put(0, B["art"]["vga"])
    for r in B["runs"].values():
        put(r["start"], r["after"]["vga"]["frames"][0])
    for r in B["lamps"].values():
        put(r["start"], r["vga"]["on"])
    return pal.reshape(-1, 3)[np.frombuffer(zlib.decompress(base64.b64decode(a["idx"])), np.uint8).reshape(600, 320)]


def card():
    """The picker's picture: the processor with the captive ball."""
    x = json.loads(rd(UP, "k640.table.json"))["pc"]["x"] >> 8
    return thumb(picture(), x - 49, 214, 120)


def build():
    sys.path[:0] = [UP, SIM, TOOLS, os.path.join(UP, "music"), os.path.dirname(os.path.abspath(__file__))]
    import ffdmd
    import ffsim
    import kmusic
    import kpropsin
    import ksim
    t = json.loads(rd(UP, "k640.table.json"))
    raw = open(os.path.join(UP, "k640.table.bin"), "rb").read()
    a = json.loads(rd(UP, "out", "k640.json"))
    assert (a["w"], a["h"]) == (320, 600)
    bank, _songs, snd, parts = kmusic.load()
    scenes = []
    for s in a["scenes"]:
        own = s["id"] in ("post", "saver", "parity", "boot")     # the rest are out/k640-build.json's, and give their remap
        scenes.append(dict(id=s["id"], remap=s.get("remap"), art=s.get("art") if own else None, runs=s["runs"] if own else {}))
    return dict(
        table=t, tablebin=z(raw), K={r: ksim.build_constants(r, dict(t, data=None)) for r in (140, 120, 100)}, TAB=ffsim.tables(),
        idx=a["idx"], pal=a["pal"], scenes=scenes, events=[e for e in a["events"] if e["id"] in ("hit", "parity", "upgrade")],
        build=json.loads(rd(UP, "out", "k640-build.json")), balls=balls(), clips=clips(ksim.CLIP_NAMES[1:]), pages=pages(),
        fonts=[{c: g.split("/") for c, g in ffdmd.FONT3.items()},
               {chr(c): ["".join(str(r >> (4 - i) & 1) for i in range(5)) for r in ffdmd.glyph(chr(c))] for c in range(32, 91)}],
        music=dict(snd=b64(snd), songs={k: b64(v) for k, v in parts.items()}), sfx=list(bank.sfx),
        map={r[0]: [r[2], r[3]] for r in kmusic.load_map(bank)}, props=kpropsin.props(UP, z), show=show(), help=help_())
