#!/usr/bin/env python3
"""The sheets and the page, from mice.py's builds and micecards.py's crops; and THE PROOF, printed.

    python3 docs/plans/floppy-flipper/esc/mice/sheet.py SCRATCH      # SCRATCH: where mice.py put its .npz
"""
import base64
import json
import os
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "out")
IN = sys.argv[1]
KEYS = ["original", "fixed", "step", "pillar", "beam", "pigeon", "housing"]
WORDS = json.load(open(os.path.join(HERE, "words.json")))
SCENES = ("work", "king", "green", "back", "midnight")
LOOKS = ("The workshop", "Mountain King", "Greensleeves", "Turning back", "Midnight")
REG = (143, 150, 184, 246)                                               # what an option may touch: x0, y0, x1, y1
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
b64 = lambda b: base64.b64encode(b).decode()                             # noqa: E731


def load(k):
    return np.load(os.path.join(IN, k + ".npz"))


def prove():
    o = load("original")
    out = np.ones(o["idx"].shape, bool)
    out[REG[1]:REG[3], REG[0]:REG[2]] = False
    for k in KEYS[1:]:
        a, n = load(k), load(k + "-none")
        px = a["idx"] != n["idx"]
        assert not (a["idx"] != o["idx"])[out].any() and (a["others"] == o["others"]).all() and (a["others"] == n["others"]).all(), k
        left, stray = 0, 0
        for s in SCENES:
            left += (a["away_" + s] != n["away_" + s]).any(-1).sum()
            for p in ("stir", "look", "sniff", "leap", "half"):
                stray += ((a[p + "_" + s] != n["away_" + s]).any(-1) & ~px).sum()
        print("%-8s away, against the picture with no mice, five looks: %d pixels differ; in any pose, off the mice's own %d pixels: %d; the rest of the table: the same"
              % (k, left, px.sum(), stray))
    d = [(o["away_" + s].astype(int)[REG[1]:REG[3], 159:172]) for s in SCENES]
    print("original, away: %d pixels of tail and wood rim lit in front of the post" % sum(((q[:, :, 0] > 60).sum() for q in d[:1])))


def ball():
    page = open(os.path.join(FF, "esc", "ball", "choose.html")).read()
    d = json.JSONDecoder().raw_decode(page[page.index("const D=") + 8:])[0]
    b = next(b for b in d["balls"] if b["name"] == "earthshine")
    return b, np.frombuffer(zlib.decompress(base64.b64decode(b["vga"])), np.uint8).reshape(-1, 13, 16)


def lay(im, B, x, y, n=40):
    b, f = B
    pal = np.array(b["pal"], np.uint8)
    q = f[n % len(f)]
    for j, i in zip(*np.nonzero(q != 255)):
        im[y - 6 + j, x - 8 + i] = pal[q[j, i]]


def screens():
    B = ball()
    cols = (("look", "work", "Three mice", (139, 170)), ("away", "work", "None", (168, 212)), ("half", "work", "One out, one stirring, none", (139, 206)), ("look", "king", "Mountain King", (139, 170)), ("away", "midnight", "Midnight, none", (168, 212)))
    z, h = 2, 34
    o = Image.new("RGB", (len(cols) * 648 - 8, len(KEYS) * (480 + h)), (24, 28, 36))
    dr, ft = ImageDraw.Draw(o), ImageFont.truetype(FONT, 20)
    for j, k in enumerate(KEYS):
        d = load(k)
        for i, (p, s, name, at) in enumerate(cols):
            im = d[p + "_" + s].copy()
            lay(im, B, *at)
            o.paste(Image.fromarray(im[100:300]).resize((320 * z, 240 * z), Image.NEAREST), (i * 648, j * (480 + h) + h))
            if k == "original" and p == "half":
                name = "One out, one leaping, none"
            dr.text((i * 648 + 4, j * (480 + h) + 6), (WORDS[k]["name"] + ": " if i == 0 else "") + name, (240, 226, 196), ft)
    o.quantize(255, method=Image.Quantize.MEDIANCUT, dither=0).save(os.path.join(OUT, "options.png"), optimize=True)


def holes():
    z, x0, y0, x1, y1 = 4, 140, 152, 184, 240
    w, h = (x1 - x0) * z, int((y1 - y0) * z * 1.2)
    o = Image.new("RGB", (len(KEYS) * (w + 8) - 8, 5 * (h + 8) + 26), (110, 112, 120))
    dr, ft = ImageDraw.Draw(o), ImageFont.truetype(FONT, 14)
    for i, k in enumerate(KEYS):
        d = load(k)
        dr.text((i * (w + 8) + 2, 5), "BEFORE" if i == 0 else WORDS[k]["name"], (0, 0, 0), ft)
        for j, s in enumerate(SCENES):
            o.paste(Image.fromarray(d["away_" + s][y0:y1, x0:x1]).resize((w, h), Image.NEAREST), (i * (w + 8), 26 + j * (h + 8)))
    o.quantize(255, method=Image.Quantize.MEDIANCUT, dither=0).save(os.path.join(OUT, "empty-holes.png"), optimize=True)


def page():
    doc = json.load(open(os.path.join(FF, "clockwork", "tower", "out", "escapement.json")))
    raw = lambda s: base64.b64decode(s)                                  # noqa: E731
    runs = [r for r in doc["runs"] if r["zone"] != "low"]
    names = {r["name"] for r in runs}
    fr = lambda q: b64(zlib.compress(b"".join(raw(f) for f in q), 9))     # noqa: E731
    D = dict(idx=doc["idx"], over=b64(zlib.compress(raw(doc["over"]), 9)), pal=doc["pal"], reg=REG,
             runs=[dict(name=r["name"], start=r["start"], n=r["n"], ms=r["ms"], kind=doc["kinds"][r["name"]], f=fr(r["frames"]), off=r.get("off")) for r in runs],
             scenes=[dict(id=s["id"], label=s["label"], art=s.get("art"), runs={n: dict(ms=q["ms"], f=fr(q["frames"])) for n, q in s["runs"].items() if n in names and not n.startswith("mouse")}) for s in doc["scenes"]],
             flips=[dict(q["poses"][0]) for q in doc["flippers"] if q["key"] in ("top", "claw")], opts=[])
    o = load("original")
    x0, y0, x1, y1 = REG
    mine = lambda a: b64(np.clip(np.round(np.asarray(a, float) / 255 * 63) * 255 / 63, 0, 255).round().astype(np.uint8).tobytes())     # noqa: E731
    for k in KEYS:
        d = load(k)
        if k == "original":
            q = {r["name"]: r for r in doc["runs"]}
            sc = [q] + [s["runs"] for s in doc["scenes"][1:]]
            m = b64(b"".join(b"".join(raw(f) for f in s["mouse%d" % n]["frames"]) for s in sc for n in range(3)))
            poses = 4
        else:
            m = mine(np.concatenate([d["frames"][None], d["graded"]]))
            poses = 5
        cards = {c: "data:image/png;base64," + b64(open(os.path.join(IN, "%s-%s.png" % (k, c)), "rb").read()) for c in ("cga", "herc")}
        D["opts"].append(dict(key=k, idx=b64(zlib.compress(d["idx"][y0:y1, x0:x1].tobytes(), 9)), mice=m, poses=poses, cards=cards, **WORDS[k]))
        assert ((d["idx"] != o["idx"])[:, :x0].sum(), (d["idx"] != o["idx"])[:, x1:].sum()) == (0, 0)
    b, _ = ball()
    D["ball"] = dict(vga=b["vga"], pal=b["pal"])
    src = open(os.path.join(HERE, "choose.src.html")).read()
    assert src.count("/*DATA*/{}") == 1
    src = src.replace("/*DATA*/{}", json.dumps(D, separators=(",", ":")))
    open(os.path.join(HERE, "choose.html"), "w").write(src)
    print("choose.html: %d bytes" % len(src))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    prove()
    screens()
    holes()
    if os.path.exists(os.path.join(HERE, "choose.src.html")):
        page()
