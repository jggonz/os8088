#!/usr/bin/env python3
"""The tuning round's bench: a layout, by name or changed by hand, compiled for ktune.js to play.

    python3 ktune.py OUT [name] ['{"tray_r": 1.5}']    a layout by klayout.py's names, and fields changed over it (JSON)
    python3 ktune.py OUT eh                            Event Horizon, for the yardstick
    node ktune.js OUT play|careful|sweep [rate] [first seed] [games]

OUT gets table.json (the table, its bytes, the constants at 140, 120 and 100, sin and atan) and in it `near`: which
shape is nearest to every 2 x 2 cell, so that a bounce can be given to the thing that made it.
"""
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "sim")]
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
import ffsim  # noqa: E402
import klayout  # noqa: E402
import ksim  # noqa: E402
import ktable  # noqa: E402


def merge(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            merge(a[k], v)
        else:
            a[k] = v
    return a


def near(F):
    """The shape nearest to each cell's middle: (names, one byte a cell)."""
    names = list(F["shapes"])
    st = np.stack([F["shapes"][n] for n in names])
    return names, st.argmin(0)[1::2, 1::2].astype(np.uint8)


def main(out, name=None, change="{}"):
    os.makedirs(out, exist_ok=True)
    if name == "eh":
        import fftable
        t = fftable.load(os.path.join(os.path.dirname(HERE), "sim", "eh.table.json"))
        K = {r: ffsim.build_constants(r) for r in (140, 120, 100)}
        names, nr, faults = [], b"", []
    else:
        L = merge(klayout.layout(name), json.loads(change))
        t = ktable.in_memory(L)
        K = {r: ksim.build_constants(r, t) for r in (140, 120, 100)}
        B = klayout.build(L)
        faults = klayout.space_check(B)
        if L["retry"]:                                      # (a rule and no place: page/kretry.js)
            t["retry"] = 1
        names, nr = near(ktable.fields(B))
        nr = nr.tobytes()
    data = {k: base64.b64encode(bytes(v)).decode() for k, v in t["data"].items()}
    with open(os.path.join(out, "table.json"), "w") as f:
        json.dump(dict(kind="eh" if name == "eh" else "k640", table=dict(t, data=None), data=data, K=K, TAB=ffsim.tables(), names=names,
                       near=base64.b64encode(nr).decode()), f)
    if faults:
        print("SPACE:", "; ".join(faults))


if __name__ == "__main__":
    main(*sys.argv[1:])
