#!/usr/bin/env python3
"""../k640-tuning.html: 640K with the tuning round's changes on switches (../TUNING.md).

    python3 ktunebuild.py WORK && python3 page/mktune.py WORK && node page/ktunecheck.js

The page is k640.html's own (mkpage.py builds it), with a row of switches over it and, for every combination
klayout.combos() names, what differs from the table as it is: the picture (as what to flip in the first one), the map,
the table's numbers, the props that changed.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
sys.path[:0] = [HERE, UP]
sys.dont_write_bytecode = True
import klayout  # noqa: E402
import kpropsin  # noqa: E402
import mkpage  # noqa: E402
from mkpage import ksim, rd, z  # noqa: E402


def load(d):
    t = json.loads(rd(d, "k640.table.json"))
    with open(os.path.join(d, "k640.table.bin"), "rb") as f:
        raw = f.read()
    return dict(table=t, raw=raw, K={r: ksim.build_constants(r, dict(t, data=None)) for r in (140, 120, 100)},
                plate=np.array(Image.open(os.path.join(d, "out", "k640-plate.png"))).tobytes(), props=kpropsin.props(d, z),
                art=json.loads(rd(d, "out", "k640-build.json")))


def flips(a, b):
    assert len(a) == len(b)
    return z((np.frombuffer(a, np.uint8) ^ np.frombuffer(b, np.uint8)).tobytes())


def main(work):
    base = load(os.path.join(work, "now", "k640"))
    for a, b in ((base["raw"], open(os.path.join(UP, "k640.table.bin"), "rb").read()),
                 (base["plate"], np.array(Image.open(os.path.join(UP, "out", "k640-plate.png"))).tobytes())):
        assert a == b, "WORK's `now` is not the table this folder has: run the rebuild chain, or ktunebuild.py again"
    out = {}
    for name in klayout.combos()[1:]:
        v = load(os.path.join(work, name, "k640"))
        assert v["art"] == base["art"], name + ": its colours are not the table's"
        out[name] = dict(
            idx=flips(v["plate"], base["plate"]), bin=flips(v["raw"], base["raw"]),
            table={k: q for k, q in v["table"].items() if q != base["table"].get(k)},
            K={r: {k: q for k, q in v["K"][r].items() if q != base["K"][r][k]} for r in v["K"]},
            props=[p for p, q in zip(v["props"], base["props"]) if p != q])
    s = mkpage.page(tune=json.dumps(dict(changes=klayout.ABOUT, sets=out, clash=klayout.CLASH), separators=(",", ":")).replace("</", "<\\/"),
                    script=rd(HERE, "kretry.js") + rd(HERE, "ktune.page.js"), html=rd(HERE, "ktune.page.html"))[0]
    with open(os.path.join(UP, "k640-tuning.html"), "w", encoding="utf-8") as f:
        f.write(s)
    print("k640-tuning.html: %d bytes, %d tables, of them %d bytes" % (len(s.encode()), len(out), sum(len(json.dumps(v)) for v in out.values())))


if __name__ == "__main__":
    main(*sys.argv[1:])
