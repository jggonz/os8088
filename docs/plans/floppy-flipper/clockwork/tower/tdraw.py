#!/usr/bin/env python3
"""tdraw.py NAME TRAILS.json OUT.png: a layout with where scripted balls went. For looking only."""
import json
import os
import sys

from PIL import Image, ImageDraw

L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "layouts.json")))[sys.argv[1]]
S = 3
im = Image.new("RGB", (320 * S, int(L["h"] * 1.2 * S)), (12, 14, 22))
d = ImageDraw.Draw(im, "RGBA")
P = lambda p: (p[0] * S, p[1] * 1.2 * S)  # noqa: E731
for x, y, k in json.load(open(sys.argv[2])):
    a, b = P((x, y))
    d.ellipse([a - 2, b - 2, a + 2, b + 2], fill=[(90, 170, 255, 34), (255, 170, 60, 60), (160, 160, 160, 30), (255, 0, 255, 90), (180, 90, 255, 40)][k])
for z in L["zones"]:
    d.rectangle([P(z["box"][:2]), P(z["box"][2:])], outline=(230, 220, 60))
    d.text(P(z["box"][:2]), "%s%s" % (z["id"], "" if z["n"] is None else z["n"]), fill=(230, 220, 60))
for w in L["walls"]:
    d.line([P(w["a"]), P(w["b"])], fill=(255, 90, 80) if w["on"] else (120, 60, 60), width=int(w["r"] * 2 * S))
for c in L["circles"]:
    x, y = P((c["x"], c["y"]))
    d.ellipse([x - c["r"] * S, y - c["r"] * S, x + c["r"] * S, y + c["r"] * S], outline=(80, 255, 120) if c["on"] else (60, 110, 60), width=4)
    if c["spin"]:
        d.text((x - 8, y - 6), "CW" if c["spin"] > 0 else "CCW", fill=(80, 255, 120))
for r in L["rails"]:
    d.line([P(p) for p in r["pts"]], fill=(255, 180, 70, 160), width=5)
    for t in r["traps"]:
        x, y = P((t["x"], t["y"]))
        d.rectangle([x - 12, y - 8, x + 12, y + 8], outline=(255, 255, 255), width=3)
for f in L["flippers"]:
    d.line([P(f["piv"]), P(f["tip"])], fill=(80, 240, 255), width=22)
for x, y in L["displays"]:
    d.rectangle([P((x, y)), P((x + 128, y + 48))], outline=(255, 160, 60), width=3)
if L["pendulum"]:
    p = L["pendulum"]
    x, y = P((p["x"], p["y"]))
    d.line([(x, y), (x, y + p["len"] * S)], fill=(200, 200, 90), width=4)
    d.ellipse([x - p["r"] * S, y + (p["len"] - p["r"]) * S, x + p["r"] * S, y + (p["len"] + p["r"]) * S], outline=(200, 200, 90), width=4)
for y in range(0, L["h"], 50):
    d.text((2, y * 1.2 * S), str(y), fill=(200, 200, 200))
im.resize((im.width * 5 // 12, im.height * 5 // 12), Image.LANCZOS).save(sys.argv[3])
