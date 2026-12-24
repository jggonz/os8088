#!/usr/bin/env python3
"""The options side by side, and the page to choose on, from out/plates (boxes.py makes them).

    python3 docs/plans/floppy-flipper/esc/box/sheet.py     # out/sheet.png, out/crops.png, choose.html; prints the costs
"""
import base64
import json
import os
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "..", "tools"))
KEYS = "osfcabde"                                                         # the three to compare, then the others
MERGED = os.path.join(HERE, "..", "..", "clockwork", "tower", "out", "escapement.json")   # f: the table itself, with the pillar and the long timbers in it too
NAMES = dict(o="As it was", a="A  Seated", b="B  Sunk", c="C  first draft", s="Finished, as you saw it", f="Finished, now", d="D  Movement", e="E  Station")
OUT = os.path.join(HERE, "out")
b64 = lambda q: np.frombuffer(base64.b64decode(q), np.uint8)  # noqa: E731
enc = lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()  # noqa: E731


def unpack(d):
    d["ix"] = np.frombuffer(zlib.decompress(base64.b64decode(d["idx"])), np.uint8).reshape(640, 320)
    d["ov"] = np.unpackbits(b64(d["over"]))[:204800].reshape(640, 320)
    return d


def load(k):
    d = json.load(open(MERGED if k == "f" else os.path.join(OUT, "plates", k, "escapement.json")))
    return unpack(d)


# what a state group shows, idle and with a song playing; everything else that has poses shows its first
POSE = dict(owl=4, points=0, trapbox=1, trapclaw=0, arms=0, rods=0, latch=0, well=0, hand=7, mouse0=1, mouse1=1, mouse2=1)


def palette(d, scene="work", song=None, sec=0.6, end="low"):
    """The 256 colours with the camera over the box: common and the foot's (or the other end's). song: None, or which of the three plays."""
    pal = b64(d["pal"]).reshape(256, 3).copy()
    sc = next(s for s in d["scenes"] if s["id"] == scene)
    if sc["art"]:
        pal[:64] = b64(sc["art"]).reshape(-1, 3)
    if end == "low":
        pal[48:64] = b64(sc["art_low"] or d["low_art"]).reshape(-1, 3)
    for r in d["runs"]:
        if r["zone"] not in (None, end):
            continue
        p = sc["runs"].get(r["name"], r)
        if "on" in r:
            on = {"songs": {song}, "wish": {1} if song is None else set(), "levers": {0}, "dest": {0}}.get(r["name"], set())
            for k in range(r["n"]):
                pal[r["start"] + k] = b64(r["on" if k in on else "off"]).reshape(-1, 3)[k]
            continue
        n = len(p["frames"])
        k = POSE.get(r["name"], 0) if d["kinds"][r["name"]] == "state" else int(sec * 1000 / p["ms"]) % n
        if r["name"] == "trapbox" and song is not None:                    # (and the mouth with it)
            k = 0
        if r["name"] == "barrel" and song is None:
            k = 0
        pal[r["start"]:r["start"] + r["n"]] = b64(p["frames"][k]).reshape(-1, 3)
    return pal


def flippers(d, ix):
    ix = ix.copy()
    for q in d["flippers"]:
        p = q["poses"][0]
        a, v = b64(p["px"]).reshape(p["h"], p["w"]), ix[p["y"]:p["y"] + p["h"], p["x"]:p["x"] + p["w"]]
        v[a > 0] = a[a > 0]
    return ix


def shot(d, box, sx, **k):
    x0, y0, x1, y1 = box
    im = Image.fromarray(palette(d, **k)[flippers(d, d["ix"])[y0:y1, x0:x1]])
    return im.resize(((x1 - x0) * sx, int(round((y1 - y0) * sx * 1.2))), Image.NEAREST)


STATES = (("idle, the owl asking for it", dict()), ("a song playing", dict(song=0, sec=0.75)), ("Mountain King", dict(scene="king", song=1, sec=0.9)), ("turning back", dict(scene="back")))


def sheets(D):
    w, h, pad = 640, 480, 10
    keys = "osf"
    o = Image.new("RGB", (4 * (w + pad) + 110, len(keys) * (h + pad) + 26), (44, 46, 54))
    g = ImageDraw.Draw(o)
    for c, (n, _) in enumerate(STATES):
        g.text((118 + c * (w + pad), 8), n, fill=(236, 236, 236))
    for r, k in enumerate(keys):
        g.text((10, 40 + r * (h + pad)), NAMES[k], fill=(236, 236, 236))
        for c, (_, q) in enumerate(STATES):
            o.paste(shot(D[k], (0, 208, 320, 408), 2, **q), (110 + c * (w + pad), 26 + r * (h + pad)))
    o.save(os.path.join(OUT, "sheet.png"), optimize=True)
    box = (8, 220, 168, 336)
    cw, ch = 160 * 5, 116 * 6
    o = Image.new("RGB", (3 * (cw + pad), 2 * (ch + 30)), (44, 46, 54))
    g = ImageDraw.Draw(o)
    for n, (k, q) in enumerate([(k, q) for q in (dict(), dict(song=0, sec=0.75)) for k in keys]):
        x, y = n % 3 * (cw + pad), n // 3 * (ch + 30)
        g.text((x + 6, y + 9), NAMES[k] + (", a song playing: trapdoor and mouth shut" if q else ", idle: open"), fill=(236, 236, 236))
        o.paste(shot(D[k], box, 5, **q), (x, y + 26))
    o.save(os.path.join(OUT, "crops.png"), optimize=True)


# ---------------------------------------------------------------------------- the page --
Y0, Y1 = 196, 444
PATCH = (0, 224, 168, 332)
BLURB = dict(o="The table today: an even bright brass line round a red picture.",
             a="The modest one. The same box in dark old bronze, seated: an iron sole let into the slate and bolted, the three lamps in the same casting, a copper gland where the shaft goes in.",
             b="It is under the floor. The slate is cut and kerbed with iron; down in the pit the lid leans back, the drum stands on two pedestals, and the tower's own wheels go round beneath.",
             s="The finished cabinet, as you saw it: the spinner level with the floor, the mouth ringed with brass, the arrows out in the alley.",
             c="An oak cabinet with a front you can see. The three song lamps have moved into it as its stops, and two iron straps hold it to the floor.",
             f="Now. The spinner leans as the drum does. The mouth is a hole into the box: no upper lip, and it opens and shuts with the trapdoor over it. The arrows run under the rail. The mice's pillar and the rail's long timbers are in this one too.",
             d="No cabinet. The drum and comb are an organ of the tower on a cast iron bed, with a much fatter drum, straight on the drive. Of the lid only a ruby sun is left, rising behind the drum.",
             e="The rail's own. A little ladder comes down to it from the trapdoor, a strut ties it to the track, and a belt off the line shaft turns the drum.")


def ball():
    import os88lz
    d = json.load(open(os.path.join(HERE, "..", "ball", "out", "esc-ball-earthshine.json")))
    f = os88lz.decompress(base64.b64decode(d["frames"]["z"]), os88lz.LZ4, d["frames"]["n"], tail=False)
    a = np.frombuffer(bytes(f), np.uint8).reshape(-1, d["h"], d["w"])
    # which way the poles' y runs: the moon's cream (colours 0 to 4) lies where the pole points
    yy = np.mgrid[0:d["h"], 0:d["w"]][0] - (d["h"] - 1) / 2.0
    c = [(yy * (q < 5)).sum() / max((q < 5).sum(), 1) for q in a]
    return dict(w=d["w"], h=d["h"], frames=enc(a), poles=d["poles"], pal=d["pal"], radius=d["radius"],
                ysign=1 if np.corrcoef(c, [p[1] for p in d["poles"]])[0, 1] > 0 else -1)


def paths():
    """Where the page's ball goes: over the floor past the box, touching its walls; and along the rail to its trapdoor."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "clockwork", "tower"))
    import escapement as M
    L = M.TK.layout("escapement")
    R, _ = M.rail_lines(L)
    W = lambda p: [round(float(p[0]), 1), round(float(p[1]) / 1.2, 1)]                      # noqa: E731
    left = [W(p) for p in R["left"]]
    n = min(range(len(left)), key=lambda i: abs(left[i][0] - 84) + abs(left[i][1] - 223))
    ride = [W(p) for p in R["up"]][:-1] + left[:n] + [[84, 223], [83, 238], [82.4, 262]]
    return dict(floor=[dict(speed=150, pts=[[150, 190], [93.5, 244.7], [112, 235.5], [124, 238], [132, 254], [136, 290], [141, 340], [148, 400], [146, 452]]),
                       dict(speed=210, pts=[[150, 452], [126.9, 267.8], [150, 214], [160, 186]]),
                       dict(speed=190, pts=[[36, 452], [37, 330], [36, 280], [40, 236], [62, 186]])],
                rail=[dict(speed=130, rail=True, pts=ride)])


def touching(D):
    """out/ball.png: a ball lying against each wall of the box, on the three. The walls are layouts.json's."""
    b = ball()
    fr = np.frombuffer(base64.b64decode(b["frames"]), np.uint8).reshape(-1, b["h"], b["w"])[2]
    lut = np.array(b["pal"], np.uint8)
    B4 = [(42, 266 * 1.2), (114, 246 * 1.2), (124, 292 * 1.2), (52, 314 * 1.2)]
    at = []
    for p, q in zip(B4, B4[1:] + B4[:1]):
        l = np.hypot(q[0] - p[0], q[1] - p[1])
        nx, ny = (q[1] - p[1]) / l, -(q[0] - p[0]) / l
        at.append(((p[0] * .45 + q[0] * .55) + 8 * nx, ((p[1] * .45 + q[1] * .55) + 8 * ny) / 1.2))
    o = Image.new("RGB", (3 * 710, 706), (44, 46, 54))
    for n, k in enumerate("osf"):
        d = D[k]
        a = palette(d)[flippers(d, d["ix"])]
        for x, y in at:
            x0, y0 = int(round(x - 8)), int(round(y - 6.5))
            m = (fr != 255) & (d["ov"][y0:y0 + 13, x0:x0 + 16] == 0)
            a[y0:y0 + 13, x0:x0 + 16][m] = lut[np.where(m, fr, 0)][m]
        im = Image.fromarray(a[220:336, 28:168]).resize((700, 696), Image.NEAREST)
        o.paste(im, (n % 3 * 710, n // 3 * 706))
    o.save(os.path.join(OUT, "ball.png"), optimize=True)


def page(D):
    o = D["o"]
    runs = [r for r in o["runs"] if r["zone"] != "top"]
    fr = lambda p: dict(ms=p["ms"], f=p["frames"])                                          # noqa: E731
    scenes = {s["id"]: dict(label=s["label"], art=s["art"], low=s["art_low"] or o["low_art"],
                            runs={r["name"]: fr(s["runs"][r["name"]]) for r in runs if r["name"] in s["runs"]}) for s in o["scenes"]}
    opts = []
    for k in KEYS:
        d = D[k]
        x0, y0, x1, y1 = pt = (0, Y0, 320, Y1) if k == "f" else PATCH
        own = ("barrel", "mouse0", "mouse1", "mouse2") if k == "f" else ("barrel",)
        diff = np.argwhere(d["ix"][Y0:Y1] != o["ix"][Y0:Y1]) + (Y0, 0)
        assert not len(diff) or (diff.min(0) >= (y0, x0)).all() and (diff.max(0) < (y1, x1)).all(), k
        rn = {r["name"]: r for r in d["runs"]}
        for r in runs:                                                    # nothing but the barrel's own colours may differ
            assert r["name"] in own or (rn[r["name"]]["start"], rn[r["name"]]["frames"]) == (r["start"], r["frames"]), (k, r["name"])
        br = {n: {s["id"]: fr(s["runs"].get(n, rn[n])) for s in d["scenes"]} for n in own}
        opts.append(dict(k=k, name=NAMES[k].replace("  ", " "), more=k in "cabde", text=BLURB[k], px=enc(d["ix"][y0:y1, x0:x1]), ov=enc(np.packbits(d["ov"][y0:y1, x0:x1])), own=br, patch=pt))
    flips = [q["poses"][0] for q in o["flippers"] if q["key"] in ("top", "claw")]
    doc = dict(y0=Y0, y1=Y1, base=enc(o["ix"][Y0:Y1]), over=enc(np.packbits(o["ov"][Y0:Y1])), pal=o["pal"], opts=opts, scenes=scenes, flips=flips, pose=POSE, ball=ball(), paths=paths(),
               runs=[dict(name=r["name"], start=r["start"], n=r["n"], kind=o["kinds"][r["name"]], on=r.get("on"), off=r.get("off"), **fr(r)) for r in runs])
    src = open(os.path.join(HERE, "choose.src.html")).read()
    assert src.count("/*DATA*/null") == 1
    out = src.replace("/*DATA*/null", json.dumps(doc, separators=(",", ":")))
    open(os.path.join(HERE, "choose.html"), "w").write(out)
    print("choose.html: %d bytes" % len(out))


def costs(D):
    import os88lz
    ref = None
    for k in KEYS:
        d = D[k]
        ix = d["ix"]
        z, lz = len(zlib.compress(ix.tobytes(), 9)), sum(len(os88lz.compress(ix[a:a + 160].tobytes(), os88lz.LZ4)) for a in range(0, 640, 160))
        js = os.path.getsize(MERGED if k == "f" else os.path.join(OUT, "plates", k, "escapement.json"))
        n = {q: sum(r["n"] for r in d["runs"] if (r["zone"] or "common") == q) for q in ("common", "top", "low")}
        ref = ref or (z, lz, js, ix)
        mv = int(((ix != ref[3])).sum())
        print("%s: common %d top %d low %d; plate zlib-9 %d (%+d), LZ4 in 4 pieces %d (%+d), json %d (%+d); %d pixels differ" % (
            NAMES[k], n["common"], n["top"], n["low"], z, z - ref[0], lz, lz - ref[1], js, js - ref[2], mv))


if __name__ == "__main__":
    D = {k: load(k) for k in KEYS}
    costs(D)
    sheets(D)
    touching(D)
    page(D)
