#!/usr/bin/env python3
"""strip.png: the plunger's eight poses with the ball on them, on the three cards, at the screen's size and enlarged; from the art's own files.

    python3 docs/plans/floppy-flipper/esc/plunger/strip.py
"""
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(HERE, "..", "box"), os.path.join(HERE, "..")]
import ecards as C  # noqa: E402
import numpy as np  # noqa: E402
import sheet as S  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

LANE, Z = (286, 584, 320, 640), 6


def main():
    import os88lz
    ball = json.load(open(os.path.join(HERE, "..", "ball", "out", "esc-ball-earthshine.json")))
    un = lambda f, h, w: np.frombuffer(bytes(os88lz.decompress(base64.b64decode(f["z"]), os88lz.LZ4, f["n"], tail=False)), np.uint8).reshape(-1, h, w)[0]    # noqa: E731
    d = S.unpack(json.load(open(S.MERGED)))
    prop = next(q for q in d["props"] if q["key"] == "plunger")
    x0, y0, x1, y1 = LANE
    rows = []
    b, pal = un(ball["frames"], 13, 16), S.palette(d, sec=0.1, end="low")
    pal[64:80] = np.array(ball["pal"])[:, :3]
    one = []
    for k, p in enumerate(prop["poses"]):
        a = d["ix"].copy()
        a[p["y"]:p["y"] + p["h"], p["x"]:p["x"] + p["w"]] = S.b64(p["px"]).reshape(p["h"], p["w"])
        if k < 7:
            v = a[593 + prop["ball_dy"][k]:606 + prop["ball_dy"][k], 296:312]
            v[b != 255] = 64 + b[b != 255]
        one.append((Image.fromarray(pal[a[y0:y1, x0:x1]]), (1, 1.2)))
    rows.append(("VGA", one))
    rec = next(p for p in json.load(open(os.path.join(HERE, "..", "out", "esc-props.json")))["props"] if p["id"] == "plunger")
    x, y, w, h = rec["box"]
    box = (x, y, x + w, y + h)
    for cn, h, w in (("cga", 13, 16), ("herc", ball["herc"]["h"], ball["herc"]["w"])):
        card, one = C.CARDS[cn], []
        g, b = C.ground(card), un(ball[cn]["frames"], h, w)
        look = np.array([C.CGA_RGB[q] for q in C.SETS[0][3]] if cn == "cga" else [(0, 0, 0), (255, 255, 255)], np.uint8)
        for k in range(8):
            a = C.draw(g.copy(), card, C.plunger(k, cn), C.cardbox(card, box))
            if k < 7:
                y = int(593 * card.sy) + rec["ball_dy"][cn][k]
                v = a[y:y + h, 296 * card.sx:296 * card.sx + w]
                v[b != 255] = np.minimum(b[b != 255], len(look) - 1)
            one.append((Image.fromarray(look[a[int(y0 * card.sy):int(y1 * card.sy), x0 * card.sx:x1 * card.sx]]), (1 / card.sx, 1.2 / card.sy)))
        rows.append(("CGA" if cn == "cga" else "HERCULES", one))
    big = (int((x1 - x0) * Z), int((y1 - y0) * Z * 1.2))
    small = ((x1 - x0) * 2, int((y1 - y0) * 2.4))                         # (a screen of 640 x 480)
    o = Image.new("RGB", (8 * (big[0] + 8) + 8, 3 * (big[1] + small[1] + 40)), (32, 34, 42))
    t, y = ImageDraw.Draw(o), 0
    for name, one in rows:
        for k, (im, _) in enumerate(one):
            x = 8 + k * (big[0] + 8)
            t.text((x, y + 6), "%s  %s" % (name, "at rest" if k == 0 else "let go" if k == 7 else "pulled %d of 6" % k), fill=(236, 230, 214))
            o.paste(im.resize(big, Image.NEAREST), (x, y + 22))
            o.paste(im.resize(small, Image.NEAREST), (x, y + 28 + big[1]))
        y += big[1] + small[1] + 40
    o.save(os.path.join(HERE, "strip.png"), optimize=True)
    print("strip.png", o.size)


if __name__ == "__main__":
    main()
