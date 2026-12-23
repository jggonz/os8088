#!/usr/bin/env python3
"""viewer.html: viewer.src.html with the four tables' palette programs (out/*.json) put in, and
out/NAME-scenes.png: each table's states side by side, the same pixels under each palette."""
import base64
import json
import os
import zlib

import numpy as np
from PIL import Image

import rckit as K

HERE = os.path.dirname(os.path.abspath(__file__))
data = []
for n in ("k640", "nocarrier", "vblank", "sideb"):
    p = os.path.join(HERE, "out", n + ".json")
    if os.path.exists(p):
        data.append(json.load(open(p)))
src = open(os.path.join(HERE, "viewer.src.html")).read()
assert src.count("/*DATA*/[]") == 1
with open(os.path.join(HERE, "viewer.html"), "w") as f:
    f.write(src.replace("/*DATA*/[]", json.dumps(data, separators=(",", ":"))))
print("viewer.html: %d tables, %d bytes" % (len(data), os.path.getsize(os.path.join(HERE, "viewer.html"))))


def colours(s):
    return np.frombuffer(base64.b64decode(s), np.uint8).reshape(-1, 3).astype(np.float32)


for d in data + [json.load(open(os.path.join(HERE, "out", n + ".json"))) for n in ("k640b", "nocarrierb")]:
    idx = np.frombuffer(zlib.decompress(base64.b64decode(d["idx"])), np.uint8).reshape(d["h"], d["w"])
    sheet = Image.new("RGB", (326 * len(d["scenes"]) - 6, int(d["h"] * 1.2)))
    for k, sc in enumerate(d["scenes"]):
        pal = colours(d["pal"]).copy()
        if sc["art"]:
            pal[:64][:len(colours(sc["art"]))] = colours(sc["art"])
        for r in d["runs"]:
            q = sc["runs"].get(r["name"], r)
            pal[r["start"]:r["start"] + r["n"]] = colours(q["frames"][int(1700 / q["ms"]) % len(q["frames"])])
        if sc["remap"]:
            pal = K.remap(pal, *sc["remap"])
        im = Image.fromarray(np.clip(pal, 0, 255).astype(np.uint8)[idx])
        sheet.paste(im.resize((320, sheet.height), Image.NEAREST), (326 * k, 0))
    sheet.quantize(256, dither=0).save(os.path.join(HERE, "out", d["name"] + "-scenes.png"), optimize=True)
