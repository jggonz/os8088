#!/usr/bin/env python3
"""The figures of the four pictures, counted from out/*.json, as section 10's table in
docs/plans/completed/FLOPPY-FLIPPER-CLOCKWORK.md (between its two markers)."""
import base64
import json
import os
import re
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(HERE, "..", "..", "completed", "FLOPPY-FLIPPER-CLOCKWORK.md")
rows = {k: [] for k in ("moving colours, of 160", "separate animations", "share of the table's pixels that belong to one",
                        "colour writes per 35 Hz frame, on average (about 98 fit)",
                        "the plate, zlib level 9 (Event Horizon's is 44,392)",
                        "animation data in memory: at rest, and with every state and event")}
for n in ("anticlockwise", "complications", "minerva", "opus"):
    d = json.load(open(os.path.join(HERE, "out", n + ".json")))
    raw = zlib.decompress(base64.b64decode(d["idx"]))
    idx = np.frombuffer(raw, np.uint8)
    size = lambda rs: [b"".join(base64.b64decode(f) for f in r["frames"]) for r in rs]  # noqa: E731
    base = size(d["runs"])
    every = set(base) | {b for x in d["scenes"] + d["events"] for b in size(x["runs"].values())}
    rate = sum(r["n"] * 1000 / r["ms"] for r in d["runs"] if len(r["frames"]) > 1 and d["kinds"][r["name"]] != "state")
    vals = [sum(r["n"] for r in d["runs"]), len(d["runs"]), "%d%%" % round(100 * (idx >= 96).mean()), round(rate / 35),
            "{:,}".format(len(zlib.compress(raw, 9))), "%.1fKB, %.0fKB" % (sum(map(len, base)) / 1024, sum(map(len, every)) / 1024)]
    for k, v in zip(rows, vals):
        rows[k].append(str(v))
t = "| | ANTICLOCKWISE | COMPLICATIONS | MINERVA | OPUS 8088 |\n|---|---|---|---|---|\n"
t += "".join("| %s | %s |\n" % (k, " | ".join(v)) for k, v in rows.items())
t = "<!-- mktable -->\n" + t + "<!-- /mktable -->"
s = open(DOC).read()
s = s.replace("@@TABLE@@", t) if "@@TABLE@@" in s else re.sub(r"<!-- mktable -->.*?<!-- /mktable -->", lambda m: t, s, flags=re.S)
open(DOC, "w").write(s)
print(t)
