#!/usr/bin/env python3
"""out/cards.png: the view while a song is chosen on the CGA (192 lines), as it is and by the rule, and on the Hercules, which has it all as it is."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, os.path.join(HERE, ".."), os.path.join(HERE, "..", "clips")]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import ecards as C  # noqa: E402
import eclips  # noqa: E402
import page  # noqa: E402

HERC = {0: 0.0, 1: 0.25, 2: 0.5, 3: 1.0}


def main():
    old = next(p for p in eclips.PAGES if p["name"] == "song2")
    ims = []
    for cn, tops in (("cga", ((302, old), (272, page.pages()["song2"]))), ("herc", ((271, page.pages()["song2"]),))):
        card = C.CARDS[cn]
        base = C.draw(C.ground(card), card, C.song(1, True))
        for top, p in tops:
            a = C.with_flippers(card, base.copy())
            d = np.asarray(eclips.page_dots(dict(p, example={}), True)).reshape(24, 64)
            dx, dy = (2, 2) if cn == "cga" else (4, 3)
            x0, y0 = 104 * card.sx, int(round(440 * card.sy))
            q = np.repeat(np.repeat(d, dy, 0), dx, 1)
            if cn == "herc":
                by = np.array([[0, 2], [3, 1]])[np.arange(q.shape[0])[:, None] % 2, np.arange(q.shape[1]) % 2]
                q = (np.vectorize(HERC.get)(q) > (by + 0.5) / 4).astype(a.dtype)
            a[y0:y0 + q.shape[0], x0:x0 + q.shape[1]] = q
            y = int(round(top * card.sy))
            im = C.look(card, a[y:y + (192 if cn == "cga" else 348)], 2)
            ims.append(im)
    o = Image.new("RGB", (sum(i.width + 8 for i in ims) - 8, max(i.height for i in ims)), (80, 80, 90))
    x = 0
    for i in ims:
        o.paste(i, (x, 0))
        x += i.width + 8
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    o.convert("P", palette=Image.ADAPTIVE, colors=16).save(os.path.join(HERE, "out", "cards.png"), optimize=True)
    print(o.size)


if __name__ == "__main__":
    main()
