#!/usr/bin/env python3
"""play.html: the two pass-two tables, playable: play/engine.js and play/tables.js over the pictures
in out/k640b.json and out/nocarrierb.json. QUIET is play/check.js's own figure (and, for Event
Horizon, the same measure taken with ../sim's model and autoplayer)."""
import json
import os

import rckit as K

HERE = os.path.dirname(os.path.abspath(__file__))
QUIET = [["Event Horizon", 66, 0], ["640K", 45, 1], ["NO CARRIER", 29, 1]]


def rd(p):
    return open(os.path.join(HERE, p)).read()


data = [json.loads(rd("out/%s.json" % n)) for n in ("k640b", "nocarrierb") if os.path.exists(os.path.join(HERE, "out", n + ".json"))]
s = rd("play/play.src.html")
for tag, body in (("/*DATA*/[]", json.dumps(data, separators=(",", ":"))), ("/*FONT*/{}", json.dumps({"F3": K.E.F3, "F5": K.E.F5})),
                  ("/*QUIET*/[]", json.dumps(QUIET)), ("/*ENGINE*/", rd("play/engine.js")), ("/*TABLES*/", rd("play/tables.js"))):
    assert s.count(tag) == 1, tag
    s = s.replace(tag, body)
open(os.path.join(HERE, "play.html"), "w").write(s)
print("play.html: %d tables, %d bytes" % (len(data), len(s)))
