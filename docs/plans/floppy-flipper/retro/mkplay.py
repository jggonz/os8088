#!/usr/bin/env python3
"""play.html: the two pass-two tables, playable: play/engine.js and play/tables.js over the pictures
in out/k640b.json and out/nocarrierb.json. QUIET is play/check.js's own figure (and, for Event
Horizon, the same measure taken with ../sim's model and autoplayer)."""
import base64
import json
import os
import sys
import zlib

import rckit as K

HERE = os.path.dirname(os.path.abspath(__file__))
QUIET = [["Event Horizon", 66, 0], ["640K", 45, 1], ["NO CARRIER", 29, 1]]


def rd(p):
    return open(os.path.join(HERE, p)).read()


# The balls each table offers, the first being its own: files kball.py, kball2.py and nball.py wrote.
sys.path.insert(0, os.path.join(HERE, "..", "sim"))
BALLS = {"k640": [("bit", "Bit", "../k640/ball/out2/k640-ball-bit.json", "A 0 and a 1. The digits light when it is struck."),
                  ("phosphor", "Phosphor", "../k640/ball/out3/k640-ball-phosphor.json",
                   "One side is lit and one is dark, so you can see it roll. It glows, flares when it is struck, takes the colour of the video card and runs hot in Turbo."),
                  ("mouse", "Mouse", "../k640/ball/out/k640-ball-1.json", "Out of a mouse: rubber, lint and a worn patch."),
                  ("chip", "Chip", "../k640/ball/out/k640-ball-2.json", "Steel, etched with a die.")],
         "nocarrier": [("green", "Green face", "../nocarrier/ball/out/nc-ball-2.json", "Characters 1 and 2, in the terminal's green."),
                       ("yellow", "Yellow face", "../nocarrier/ball/out/nc-ball-1.json", "The same two, yellow on blue."),
                       ("white", "White face", "../nocarrier/ball/out/nc-ball-3.json", "The same two, white and red."),
                       ("phosphor", "Phosphor", "../k640/ball/out3/k640-ball-phosphor.json",
                        "One side lit, one dark, and it flares when it is struck. Green offline, cyan online, red when Mom picks up.")]}


def balls():
    """What the page needs of each: frames as zlib, colours, the glow. The poles are one table for all."""
    from build_web import unpack
    out, poles = {}, None
    for t, row in BALLS.items():
        out[t] = []
        for bid, label, path, note in row:
            d = json.loads(rd(path))
            z = lambda b: base64.b64encode(zlib.compress(unpack(base64.b64decode(b["z"]), b["n"]), 9)).decode()   # noqa: E731
            poles = poles or d["poles"]
            assert poles == d["poles"], bid
            out[t].append(dict(id=bid, label=label, note=note, frames=z(d["frames"]), blur=z(d["blur"]), spark=z(d["spark"]["frames"]),
                               bhot=d["bhot"], start=d["start"], pals=d["pals"], glow=d.get("glow", {}).get("states")))
    return dict(poles=poles, tables=out)


data = [json.loads(rd("out/%s.json" % n)) for n in ("k640b", "nocarrierb") if os.path.exists(os.path.join(HERE, "out", n + ".json"))]
s = rd("play/play.src.html")
for tag, body in (("/*DATA*/[]", json.dumps(data, separators=(",", ":"))), ("/*FONT*/{}", json.dumps({"F3": K.E.F3, "F5": K.E.F5})),
                  ("/*QUIET*/[]", json.dumps(QUIET)), ("/*BALLS*/{}", json.dumps(balls(), separators=(",", ":"))), ("/*ENGINE*/", rd("play/engine.js")), ("/*TABLES*/", rd("play/tables.js"))):
    assert s.count(tag) == 1, tag
    s = s.replace(tag, body)
open(os.path.join(HERE, "play.html"), "w").write(s)
print("play.html: %d tables, %d bytes" % (len(data), len(s)))
