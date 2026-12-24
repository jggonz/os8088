#!/usr/bin/env python3
"""choose.html, the moving page, and out/teeth.png, four ticks of each way side by side; from out/plates (teeth.py makes them)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "..", "box"))
import numpy as np  # noqa: E402
import sheet as S  # noqa: E402
from PIL import Image  # noqa: E402

KEYS = ("o", "cut", "gap")
NAMES = dict(o="As it is", cut="Fine cut", gap="Broad teeth")
TEXT = dict(o="The arms turn and the teeth stand. A tick is exactly one tooth, so a tooth on, they look as they did.",
            cut="Every tooth turns. Five fine teeth where there were four, on a deeper rim: a tick takes them a tooth and a quarter, exactly as far as the arms go.",
            gap="Today's teeth stay as painted. One gap in four is filled, so each arm ends in a broad tooth, and that goes round with it.")


def main():
    D = {k: S.unpack(json.load(open(os.path.join(HERE, "out", "plates", k + ".json")))) for k in KEYS}
    o = D["o"]
    fr = lambda p: dict(ms=p["ms"], f=p["frames"])                                          # noqa: E731
    opts = []
    for k in KEYS:
        d = D[k]
        assert all(d[q] == o[q] for q in ("runs", "pal", "low_art")), k
        at = np.flatnonzero(d["ix"] != o["ix"]).astype(np.uint32)
        opts.append(dict(k=k, name=NAMES[k], text=TEXT[k], at=S.enc(at), px=S.enc(d["ix"].ravel()[at])))
    scenes = {s["id"]: dict(label=s["label"], art=s["art"], low=s["art_low"] or o["low_art"], runs={n: fr(r) for n, r in s["runs"].items()}) for s in o["scenes"]}
    runs = [dict(name=r["name"], start=r["start"], n=r["n"], zone=r["zone"], kind=o["kinds"][r["name"]], on=r.get("on"), off=r.get("off"), **fr(r)) for r in o["runs"]]
    floor = [dict(speed=170, pts=[[150, 190], [138, 262], [141, 340], [148, 400], [146, 470], [160, 560], [158, 640]]),
             dict(speed=200, pts=[[230, 640], [238, 470], [150, 420], [128, 268], [150, 214], [110, 150], [90, 130], [110, 86]]),
             dict(speed=170, pts=[[246, 200], [240, 300], [232, 350], [150, 420], [110, 520], [140, 640]])]
    doc = dict(base=S.enc(o["ix"]), over=S.enc(np.packbits(o["ov"])), pal=o["pal"], opts=opts, scenes=scenes, runs=runs, pose=S.POSE,
               flips=[q["poses"][0] for q in o["flippers"]], ball=S.ball(), paths=dict(floor=floor))
    src = open(os.path.join(HERE, "choose.src.html")).read()
    assert src.count("/*DATA*/null") == 1
    out = src.replace("/*DATA*/null", json.dumps(doc, separators=(",", ":")))
    open(os.path.join(HERE, "choose.html"), "w").write(out)
    print("choose.html: %d bytes" % len(out))
    rows = []
    for k in KEYS:
        r = []
        for box in ((44, 340, 150, 434), (196, 238, 300, 332)):
            for s in (0.1, 0.66, 1.22, 1.78)[:3]:
                a = S.palette(D[k], sec=s)[S.flippers(D[k], D[k]["ix"])[box[1]:box[3], box[0]:box[2]]]
                r.append(Image.fromarray(a).resize((318, 338), Image.NEAREST))
        rows.append(r)
    im = Image.new("RGB", (6 * 324 - 6, 3 * 344 - 6), (60, 62, 70))
    for y, r in enumerate(rows):
        for x, q in enumerate(r):
            im.paste(q, (x * 324, y * 344))
    im.save(os.path.join(HERE, "out", "teeth.png"), optimize=True)


if __name__ == "__main__":
    main()
