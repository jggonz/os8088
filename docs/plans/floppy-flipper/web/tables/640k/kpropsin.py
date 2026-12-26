"""The VGA pictures of ../out/k640-props.json as kprops.js draws them: a byte a pixel, 255 see-through. Of a box only the
pixels that are not the plate's are kept, so one prop never wipes another."""
import json
import os

import numpy as np
from PIL import Image


def props(up, z):
    path = os.path.join(up, "out", "k640-props.json")
    if not os.path.exists(path):
        return []
    plate = np.array(Image.open(os.path.join(up, "out", "k640-plate.png")))
    assert plate.shape == (600, 320)
    out = []
    for r in json.load(open(path))["props"]:
        if "vga" not in r["cards"]:
            continue
        sheet = np.array(Image.open(os.path.join(up, "out", "props", r["id"] + "-vga.png")))
        assert sheet.ndim == 2, r["id"]
        blob, pics = bytearray(), {}
        for n, (x, y, w, h) in r["strip"]["vga"].items():
            p = sheet[y:y + h, x:x + w].copy()
            if r["kind"] == "loose":
                x0, y0 = r["at"][n][:2]
            else:
                x0, y0 = r["box"][:2]
                p[p == plate[y0:y0 + h, x0:x0 + w]] = 255
            pics[n] = dict(x=x0, y=y0, w=w, h=h, o=len(blob))
            blob += p.astype(np.uint8).tobytes()
        out.append(dict(id=r["id"], kind=r["kind"], play=r["play"], mirror=r.get("mirror", {}), places=r.get("places"), pics=pics, px=z(blob)))
    return out
