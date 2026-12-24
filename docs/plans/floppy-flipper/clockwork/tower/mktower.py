#!/usr/bin/env python3
"""tower.html: play.src.html with the engine, the layouts, both tables' pictures (out/*.json) and the words put in."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import towerkit as T  # noqa: E402

rd = lambda *p: open(os.path.join(HERE, *p)).read()  # noqa: E731
data = [json.loads(rd("out", n + ".json")) for n in ("escapement", "overwound") if os.path.exists(os.path.join(HERE, "out", n + ".json"))]
for d in data:
    d["leds"] = []                                                    # the page writes its own words
font = {k: {c: g.split("/") for c, g in f.items()} for k, f in (("F3", dict(T.E.F3, **{"'": "010/010/000/000/000", "!": "010/010/010/000/010", ",": "000/000/000/010/100", "?": "110/001/010/000/010", "+": "000/010/111/010/000", "/": "001/001/010/100/100"})), ("F5", T.E.F5))}
page = rd("..", "..", "esc", "ball", "choose.html")                    # the balls to choose from: the finalists, as the chooser has them
at = page.index("const D=") + 8
balls = [{k: b[k] for k in ("name", "title", "vga", "vb", "hot", "flare", "pal")} for b in json.JSONDecoder().raw_decode(page[at:])[0]["balls"] if b["final"]]
src = rd("play.src.html")
for mark, text in (("/*ENGINE*/", rd("..", "..", "retro", "play", "engine.js") + "\n" + rd("tengine.js") + "\n" + rd("ttables.js")),
                   ("/*DATA*/[]", json.dumps(data, separators=(",", ":"))), ("/*BALLS*/[]", json.dumps(balls, separators=(",", ":"))), ("/*TEXT*/{}", rd("words.json")), ("/*FONT*/{}", json.dumps(font, separators=(",", ":")))):
    assert src.count(mark) == 1, mark
    src = src.replace(mark, text)
with open(os.path.join(HERE, "tower.html"), "w") as f:
    f.write(src)
print("tower.html: %d tables, %d bytes" % (len(data), len(src)))
