#!/usr/bin/env python3
"""viewer.html: viewer.src.html with the four tables' palette programs (out/*.json) and the words
(words.json) put in; and out/NAME-scenes.png, each table's states side by side, flippers and all."""
import base64
import json
import os
import zlib

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
data = [json.load(open(os.path.join(HERE, "out", n + ".json"))) for n in ("anticlockwise", "complications", "minerva", "opus")
        if os.path.exists(os.path.join(HERE, "out", n + ".json"))]
words = json.load(open(os.path.join(HERE, "words.json")))
src = open(os.path.join(HERE, "viewer.src.html")).read()
for mark, text in (("/*DATA*/[]", json.dumps(data, separators=(",", ":"))), ("/*TEXT*/{}", json.dumps(words["tables"])),
                   ("<!--VERDICT-->", words["verdict"])):
    assert src.count(mark) == 1, mark
    src = src.replace(mark, text)
with open(os.path.join(HERE, "viewer.html"), "w") as f:
    f.write(src)
print("viewer.html: %d tables, %d bytes" % (len(data), len(src)))


def colours(s):
    return np.frombuffer(base64.b64decode(s), np.uint8).reshape(-1, 3)


for d in data:
    idx = np.frombuffer(zlib.decompress(base64.b64decode(d["idx"])), np.uint8).reshape(d["h"], d["w"]).copy()
    for q in d["flippers"]:
        p = q["poses"][0]
        i = np.frombuffer(base64.b64decode(p["px"]), np.uint8).reshape(p["h"], p["w"])
        v = idx[p["y"]:p["y"] + p["h"], p["x"]:p["x"] + p["w"]]
        i = i[:v.shape[0], :v.shape[1]]
        v[i > 0] = i[i > 0]
    sheet = Image.new("RGB", (326 * len(d["scenes"]) - 6, int(d["h"] * 1.2)))
    for k, sc in enumerate(d["scenes"]):
        pal = colours(d["pal"]).copy()
        if sc["art"]:
            a = colours(sc["art"])
            pal[:len(a)] = a
        for r in d["runs"]:
            q = sc["runs"].get(r["name"], r)
            n = 2 if r["name"] == "gaze" and r["name"] not in sc["runs"] else int(1700 / q["ms"]) % len(q["frames"])
            pal[r["start"]:r["start"] + r["n"]] = colours(q["frames"][n])
        sheet.paste(Image.fromarray(pal[idx]).resize((320, sheet.height), Image.NEAREST), (326 * k, 0))
    sheet.quantize(256, dither=0).save(os.path.join(HERE, "out", d["name"] + "-scenes.png"), optimize=True)
