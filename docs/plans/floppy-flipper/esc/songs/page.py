#!/usr/bin/env python3
"""choose.html: the choosing of a song, as it is and with the view higher. The page's own game, live, with rule.js over it.

    python3 docs/plans/floppy-flipper/esc/songs/page.py          # choose.html; needs docs/flipper-page (mkpage.py)

NOTHING ON THE TABLE MOVES. The five pages that can stand in the box are made for the display's first 12 rows of dots; what is in the
other 12 is seen only where the whole display is (the Hercules), and is what the page had there.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
WEB = os.path.join(HERE, "..", "..", "web")
sys.path.insert(0, WEB)
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read()  # noqa: E731


def text(s, y, level=3, x=None, **k):
    return dict(op="text", font="3x5", x=x, y=y, s=s, level=level, **(dict(align="center") if x is None else {}), **k)


def pages():
    """The song's name in rows 0 to 10, under the lid's edge as it was: the lid's top bar goes, for it is off the display's top now."""
    old = {p["name"]: p for p in json.loads(rd(HERE, "..", "clips", "escenes.json"))["pages"]}
    out = {}
    for n in ("song1", "song2", "song3"):
        e = [q for q in old[n]["elements"] if not (q["op"] == "box" and q["y"] == 0)]
        w = [q for q in e if q["op"] == "text" and q.get("align")]
        ys = (0, 6) if len(w) == 2 else (3,)
        e = [dict(q, y=ys[w.index(q)]) if q in w else dict(q, y=ys[-1]) if q["op"] == "text" else dict(q, y=0, h=14) if q["op"] == "box" and q["h"] == 13 else q for q in e]
        out[n] = dict(name=n, elements=e)
    out["awake"] = dict(name="awake", elements=[text("THE MUSIC WAKES", 0), text("{HOUR}:00 +{POINTS}", 6), text("NOW CHOOSE", 14, 2), text("A SONG", 20, 2)])
    out["begun"] = old["begun"]                                           # (its first two lines are all it needs)
    return out


def main():
    import mkpage
    code = [rd(mkpage.SIM, "ffsim.js"), rd(WEB, "shell", "kit.js"), rd(WEB, "shell", "board.js").replace("/*FONT*/null", mkpage.font()),
            'window.Flip={table(i,d){this.def=d},data(i,d){this.d=d}};', rd(mkpage.SITE, "escapement.js"), rd(HERE, "rule.js")]
    s = rd(HERE, "choose.src.html")
    for tag, body in (("/*CODE*/", "\n".join(code)), ("/*PAGES*/null", json.dumps(pages(), separators=(",", ":")))):
        assert s.count(tag) == 1 and "</script" not in body, tag
        s = s.replace(tag, body)
    with open(os.path.join(HERE, "choose.html"), "w", encoding="utf-8") as f:
        f.write(s)
    print("choose.html: %d bytes" % len(s.encode()))


if __name__ == "__main__":
    main()
