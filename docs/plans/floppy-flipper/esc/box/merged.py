#!/usr/bin/env python3
"""The whole table before the cabinet, the pillar and the long timbers went in, and with them, on the three cards.

    python3 docs/plans/floppy-flipper/esc/box/merged.py       # out/table-vga.png, table-cga.png, table-herc.png

One 320 x 200 screen at a time, five down the table, at a tube's shape: above as it was (from git, commit BEFORE), below as it is.
"""
import io
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
import sheet as S  # noqa: E402
from PIL import Image  # noqa: E402

BEFORE, PLAN = "b9be671ec", "docs/plans/floppy-flipper/"
ROOT = os.path.join(S.HERE, "..", "..", "..", "..", "..")
TOPS = (0, 110, 200, 320, 440)


def was(p):
    return subprocess.run(["git", "show", BEFORE + ":" + PLAN + p], cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout


def grid(rows, path, colours=None):
    w, h = rows[0][0].size
    o = Image.new("RGB", (len(rows[0]) * (w + 8) - 8, len(rows) * (h + 8) - 8), (60, 62, 70))
    for y, r in enumerate(rows):
        for x, im in enumerate(r):
            o.paste(im, (x * (w + 8), y * (h + 8)))
    (o.convert("P", palette=Image.ADAPTIVE, colors=colours) if colours else o).save(os.path.join(S.OUT, path), optimize=True)


def main():
    now = "clockwork/tower/out/escapement.json"
    P = [S.unpack(json.loads(was(now))), S.unpack(json.load(open(S.MERGED)))]
    grid([[screen(d, y) for y in TOPS] for d in P], "table-vga.png")
    for c, n in (("cga", 200), ("herc", 312)):
        f = "esc/out/esc-%s-plate.png" % c
        ims = [Image.open(io.BytesIO(was(f))).convert("RGB"), Image.open(os.path.join(ROOT, PLAN, f)).convert("RGB")]
        k = n / 200.0
        grid([[im.crop((0, int(y * k), im.width, int(y * k) + n)).resize((640, 480), Image.NEAREST) for y in TOPS] for im in ims], "table-%s.png" % c, 8)


def screen(d, top):
    """A screen as the camera has it there: the foot's colours or the top's."""
    a = S.flippers(d, d["ix"])[top:top + 200]
    return Image.fromarray(S.palette(d, end="low" if top + 200 > 424 else "top")[a]).resize((640, 480), Image.NEAREST)


if __name__ == "__main__":
    main()
