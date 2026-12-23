#!/usr/bin/env python3
"""../k640.html: 640K, playable, in one file.   python3 docs/plans/floppy-flipper/k640/page/mkpage.py

It holds, with no network need but a web font: the table and the model (../../sim/ffsim.js and ../ksim.js, their own
bytes, with ksim.py's constants at 140, 120 and 100 steps a second), the picture and its colours (../out/), the balls,
the clips and pages of the display, the music's packed parts (ksound.js plays them), the props when there are any, and
the page's own kpage.js, kprops.js and kdom.js. Then:  node kwebcheck.js
"""
import base64
import json
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
SIM = os.path.join(os.path.dirname(UP), "sim")
sys.path[:0] = [HERE, UP, SIM, os.path.join(UP, "music"), os.path.join(UP, *[".."] * 4, "tools")]
sys.dont_write_bytecode = True
import ffdmd  # noqa: E402
import ffsim  # noqa: E402
import ksim  # noqa: E402
import kmusic  # noqa: E402
from build_web import unpack  # noqa: E402

BALLS = [("bit", "Bit", "ball/out2/k640-ball-bit.json", "A 0 and a 1. The digits light when it is struck."),
         ("phosphor", "Phosphor", "ball/out3/k640-ball-phosphor.json", "One side lit, one dark. It glows, flares when struck, and reddens with Turbo's heat."),
         ("mouse", "Mouse", "ball/out/k640-ball-1.json", "Out of a mouse: rubber, lint and a worn patch."),
         ("chip", "Chip", "ball/out/k640-ball-2.json", "Steel, etched with a die."),
         ("faces", "Faces", "ball/out/k640-ball-5.json", "The PC's own characters 1 and 2.")]


def T(s, x, y, level=3, font="3x5", **k):
    return dict(op="text", font=font, x=x, y=y, s=s, level=level, **k)


HEAD = [T("{SCORE}", None, 0, 3, "5x7", align="center"), dict(op="box", x=2, y=8, w=60, h=1, level=1)]
# PAGES THE PAGE NEEDS AND kscenes.json HAS NOT: parts came to the model after it was written. Its own format.
MORE = dict(
    needparts=HEAD + [T("{CARD} CARD", None, 10, 3, align="center"), T("NEEDS {N} PART{S}", None, 16, 2, align="center", blink="on"),
                      T("NEEDS {N} PART{S}", None, 16, 1, align="center", blink="off")],
    findparts=HEAD + [T("EARN PARTS", None, 10, 3, align="center"), T("BUG CHIPS CPU", None, 16, 2, align="center")],
    drivelit=HEAD + [T("SHOOT DRIVE A", None, 10, 3, align="center"), T("RUN {PROGRAM}", None, 16, 2, align="center")],
    total=HEAD + [T("RECALC TOTAL", None, 10, 3, align="center"), T("{POINTS}", None, 16, 3, align="center", blink="on")])


def rd(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


def b64(b):
    return base64.b64encode(bytes(b)).decode()


def z(b):
    return b64(zlib.compress(bytes(b), 9))


def balls():
    out, poles = [], None
    for bid, label, path, note in BALLS:
        d = json.loads(rd(UP, path))
        un = lambda b: z(unpack(base64.b64decode(b["z"]), b["n"]))                      # noqa: E731
        poles = poles or d["poles"]
        assert poles == d["poles"], bid
        out.append(dict(id=bid, label=label, note=note, frames=un(d["frames"]), blur=un(d["blur"]), spark=un(d["spark"]["frames"]),
                        bhot=d["bhot"], start=d["start"], pals=d["pals"], glow=d.get("glow", {}).get("states")))
    return dict(poles=poles, list=out)


def clips():
    blob, names = bytearray(), []
    for name in ksim.CLIP_NAMES[1:]:
        m, raw = json.loads(rd(UP, "clips", name + ".json")), open(os.path.join(UP, "clips", name + ".raw"), "rb").read()
        assert (m["w"], m["h"], m["levels"], m["fps"]) == (64, 24, 4, 12) and len(raw) == m["frames"] * 1536 and max(raw) < 4
        blob += bytes(raw[i] | raw[i + 1] << 2 | raw[i + 2] << 4 | raw[i + 3] << 6 for i in range(0, len(raw), 4))
        names.append([name, m["frames"]])
    return dict(px=z(blob), list=names)


def pages():
    d = json.loads(rd(UP, "clips", "kscenes.json"))
    out = [dict(name=p["name"], elements=p["elements"]) for p in d["pages"]]
    for p in out:
        for e in p["elements"]:
            if e.get("s") == "CARD IN {NEXT}":                   # eight chips are a part now, not a card
                e["s"] = "PART IN {NEXT}"
    assert not set(MORE) & {p["name"] for p in out}
    return dict(sprites=d["sprites"], pages=out + [dict(name=k, elements=v) for k, v in MORE.items()])


def props():
    try:
        import kpropsin
    except ImportError:
        return []
    return kpropsin.props(UP, z)


def build():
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
        build=json.loads(rd(UP, "out", "k640-build.json")), balls=balls(), clips=clips(), pages=pages(),
        fonts=[{c: g.split("/") for c, g in ffdmd.FONT3.items()},
               {chr(c): ["".join(str(r >> (4 - i) & 1) for i in range(5)) for r in ffdmd.glyph(chr(c))] for c in range(32, 91)}],
        music=dict(snd=b64(snd), songs={k: b64(v) for k, v in parts.items()}), sfx=list(bank.sfx),
        map={r[0]: [r[2], r[3]] for r in kmusic.load_map(bank)}, props=props())


def main():
    data = build()
    s = rd(HERE, "page.src.html")
    props_js = os.path.join(HERE, "kprops.js")
    for tag, body in (("/*DATA*/", json.dumps(data, separators=(",", ":")).replace("</", "<\\/")), ("/*FFSIM*/", rd(SIM, "ffsim.js")), ("/*KSIM*/", rd(UP, "ksim.js")),
                      ("/*KSOUND*/", rd(HERE, "ksound.js")), ("/*KPAGE*/", rd(HERE, "kpage.js")),
                      ("/*KPROPS*/", rd(props_js) if data["props"] and os.path.exists(props_js) else ""), ("/*KDOM*/", rd(HERE, "kdom.js"))):
        assert s.count(tag) == 1, tag
        assert tag == "/*DATA*/" or "</script" not in body, tag
        s = s.replace(tag, body)
    with open(os.path.join(UP, "k640.html"), "w", encoding="utf-8") as f:
        f.write(s)
    print("k640.html: %d bytes; %s" % (len(s.encode()), ", ".join("%s %d" % (k, len(json.dumps(v))) for k, v in data.items() if len(json.dumps(v)) > 9000)))
    print("props: %d" % len(data["props"]))


if __name__ == "__main__":
    main()
