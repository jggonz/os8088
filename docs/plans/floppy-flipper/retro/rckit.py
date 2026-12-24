#!/usr/bin/env python3
"""The paint kit the retro table's concept art shares (a PLANNING file, no asset pipeline).

It borrows ../ehart.py's distance fields, metal, deck, fonts and quantiser, lets a table have
its own height and its own 64 art colours, and adds the one thing Event Horizon's script does
not have: a PALETTE PROGRAM. Every animated pixel is a label (index 96-255) belonging to a
RUN; a run is a list of frames of colours and a period, and nothing on the table moves except
by writing those colours. The same program plays in viewer.html and in the GIF this writes.

    import rckit as K
    t = K.Table("name", 640, RAMPS)          # height in world lines, art ramps (<= 64 colours)
    ... paint on t (an ehart.Canvas: t.rgb, t.paint, t.metal, t.flush_walls, t.lab ...) ...
    i = t.run("bus", 8, frames, ms=90)       # allocate 8 indices, give their colours over time
    t.label(sl, mask, i + phase)             # world-resolution pixels that carry the run
    t.save(outdir)

COORDINATES are ehart's: x in world pixels (320), y in world LINES; TRUE units are y * 1.2.
E.XM, E.YM are the master grid (2x, true units), E.XW, E.YW the world grid (true units).
ALWAYS reach grids and sizes as K.E.XM etc. AFTER constructing the Table: it resizes them.
"""
import base64
import json
import math
import os
import sys
import zlib

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ehart as E  # noqa: E402

W = 320
BALL0, LED0, RUN0 = 64, 80, 96


def lerp(a, b, f):
    return tuple(a[k] + (b[k] - a[k]) * f for k in range(3))


def grad(stops, f):
    """A colour at f (0..1) along evenly spaced colour stops."""
    f = min(max(f, 0.0), 1.0) * (len(stops) - 1)
    i = min(int(f), len(stops) - 2)
    return lerp(stops[i], stops[i + 1], f - i)


def rotate(colours, turn=1):
    """The frames of a plain colour cycle: turn=+1 carries the pattern to higher indices."""
    n = len(colours)
    return [[colours[(k - turn * f) % n] for k in range(n)] for f in range(n)]


def pulse(n, stops, width=0.25, tail=True):
    """n colours with one bright packet: head at index n-1, tail (if any) fading behind it."""
    out = []
    for k in range(n):
        d = (n - 1 - k) / n if tail else abs(k - (n - 1) / 2) / n
        out.append(grad(stops, max(0.0, 1 - d / width)))
    return out


def grid_program(na, nb, frames, fn):
    """A TWO-AXIS canvas. Paint pixels with index a * nb + b (a, b any two coordinates: radius
    and angle, x and y, a texture and a beam). fn(a, b, f) with a, b, f in 0..1 gives a colour
    0..255. One painted patch then plays any effect fn can describe."""
    return [[fn(a / na, b / nb, f / frames) for a in range(na) for b in range(nb)] for f in range(frames)]


def setup(height, ramps):
    """Point ehart's module globals at this table's height and colours."""
    E.H, E.MH = height, height * E.S
    E.GY = ((np.arange(E.MH) + 0.5) / E.S * E.ASPECT).astype(np.float32)
    E.XM, E.YM = np.meshgrid(E.GX, E.GY)
    E.XW, E.YW = np.meshgrid((np.arange(W) + 0.5).astype(np.float32),
                             ((np.arange(height) + 0.5) * E.ASPECT).astype(np.float32))
    E.FULL = (slice(0, E.MH), slice(0, E.MW))
    E.RAMPS[:] = ramps
    E.TABLE.clear(), E.GROUP.clear(), E.R.clear(), E.RAMP0.clear()
    for name, cols in ramps:
        cols = [E.dac(c) for c in cols]
        E.RAMP0[name] = len(E.TABLE)
        E.R[name] = np.array(cols, np.float32) / 255.0
        E.TABLE.extend(cols)
        E.GROUP.extend([name] * len(cols))
    E.N_TABLE = len(E.TABLE)
    assert E.N_TABLE <= 64, "%d art colours, 64 at most" % E.N_TABLE
    E.PAL_LAB = E.oklab(np.array(E.TABLE, np.float32) / 255.0)
    E.fbm.__defaults__ = E.fbm.__defaults__[:-1] + ((E.MH, E.MW),)


# ehart.Canvas.metal() shades with ramp "wall" and deck() with "hull", "brass", "cyan", "red":
# either define those ramps or pass your own names.
class Table(E.Canvas):
    def __init__(self, name, height, ramps, led=None):
        setup(height, ramps)
        super().__init__()
        self.name, self.h = name, height
        self.runs, self.next = {}, RUN0
        self.scenes, self.events, self.views, self.leds2, self.path = [], [], [], [], []
        self.led_pal = led or [(18, 9, 2), (255, 168, 40)]
        self.title = name

    # -- the palette program ------------------------------------------------
    def run(self, name, n, frames, ms=100, kind="cycle"):
        """Allocate n consecutive indices. frames: list of lists of n rgb (0..255)."""
        i = self.next
        assert i + n <= 256, "out of colours at %s: %d over" % (name, i + n - 256)
        assert all(len(f) == n for f in frames), name
        self.next += n
        self.runs[name] = dict(name=name, start=i, n=n, ms=ms, frames=frames, kind=kind)
        for k in range(n):
            self.pal[i + k] = np.array(frames[0][k], np.float32)
        return i

    def lamprun(self, name, n, on, off=None, pattern=None, ms=120):
        """n lamps of ONE colour each. pattern: list of frames, each n brightnesses 0..1
        (default: a chase). off defaults to a dim version of on; on may be a list of n colours."""
        ons = on if isinstance(on, list) else [on] * n
        offs = off if isinstance(off, list) else [off or lerp((6, 6, 10), c, 0.18) for c in ons]
        pattern = pattern or [[1.0 if k == f else 0.0 for k in range(n)] for f in range(n)]
        i = self.run(name, n, [[lerp(offs[k], ons[k], p[k]) for k in range(n)] for p in pattern], ms, "lamp")
        self.runs[name].update(on=ons, off=offs)
        return i

    def label(self, sl, mask, index):
        """World-resolution pixels -> run indices. mask bool, index int or array, both sl-shaped."""
        v = self.lab[sl]
        v[mask] = np.broadcast_to(np.asarray(index), v.shape)[mask]

    def scene(self, sid, label, note="", runs=None, art=None, remap=None):
        """A named state of the table. runs: {run name: (frames, ms)} replacing the base program;
        art: a list of rgb replacing the art colours (0-63); remap: ("lum", [colours dark to
        light]) or ("nearest", [colours]) applied to EVERYTHING shown, as an older video card would."""
        self.scenes.append(dict(id=sid, label=label, note=note, art=art, remap=remap,
                                runs={k: dict(frames=f, ms=m) for k, (f, m) in (runs or {}).items()}))

    def event(self, eid, label, runs, note=""):
        """A one-shot: {run name: (frames, ms)} played once over the scene, then handed back."""
        self.events.append(dict(id=eid, label=label, note=note,
                                runs={k: dict(frames=f, ms=m) for k, (f, m) in runs.items()}))

    def view(self, name, top):
        self.views.append((name, top))

    def display(self, x, y, dots, ms=400):
        """A glass display, 64x24 dots of 2x2, left edge x on a multiple of 8. dots: list of
        24x64 arrays of 0..15; the frames are pixels, not palette (the engine writes dots)."""
        assert x % 8 == 0
        self.leds2.append(dict(x=x, y=y, ms=ms, frames=[np.asarray(d, np.uint8) for d in dots]))
        self.lab[y:y + 48, x:x + 128] = LED0 + E.scale_mask(self.leds2[-1]["frames"][0], 2, 2)

    def ball(self, points):
        """The viewer's demonstration ball: [(x, y, seconds from start), ...] in world units."""
        self.path = [[round(float(v), 2) for v in p] for p in points]

    # -- output --------------------------------------------------------------
    def basepal(self):
        pal = np.zeros((256, 3), np.float32)
        pal[:E.N_TABLE] = E.TABLE
        for k in range(16):
            f = k / 15.0
            pal[BALL0 + k] = lerp((14, 18, 30), (255, 255, 255), f ** 1.1)
            pal[LED0 + k] = lerp(self.led_pal[0], self.led_pal[1], f ** 1.2)
        for k, c in self.pal.items():
            pal[k] = c
        return pal

    def index(self, gain=1.0):
        rgb, lab = self.rgb.copy(), self.lab
        u = E.up(lab)
        pal = self.basepal()
        m = u > 0
        rgb[m] = pal[u[m]] / 255.0
        idx = E.quantise(E.reduce2(rgb), gain)
        idx[lab > 0] = lab[lab > 0]
        return idx

    def palette_at(self, sec, scene=None, event=None):
        """The 256 colours at a time in seconds. event: (id, seconds since it fired)."""
        pal = self.basepal()
        sc = next((s for s in self.scenes if s["id"] == scene), None)
        if sc and sc["art"]:
            pal[:len(sc["art"])] = sc["art"]
        ev = next((e for e in self.events if event and e["id"] == event[0]), None)
        for name, r in self.runs.items():
            p = sc["runs"].get(name, r) if sc else r
            fr = p["frames"][int(sec * 1000 / p["ms"]) % len(p["frames"])]
            if ev and name in ev["runs"]:
                q = ev["runs"][name]
                k = int(event[1] * 1000 / q["ms"])
                if 0 <= k < len(q["frames"]):
                    fr = q["frames"][k]
            pal[r["start"]:r["start"] + r["n"]] = fr
        if sc and sc["remap"]:
            pal = remap(pal, *sc["remap"])
        return np.array([E.dac(c) for c in np.clip(pal, 0, 255)], np.uint8)

    def picture(self, idx, sec=0.0, scene=None, event=None, top=None, sx=3, crop=None):
        """An RGB image at true shape. top: a 200-line view from there; crop: world (x0,y0,x1,y1)."""
        x0, y0, x1, y1 = crop or ((0, top, W, top + 200) if top is not None else (0, 0, W, self.h))
        a = self.palette_at(sec, scene, event)[idx[y0:y1, x0:x1]]
        im = Image.fromarray(a)
        return im.resize(((x1 - x0) * sx, int(round((y1 - y0) * sx * 1.2))), Image.NEAREST)

    def strip(self, idx, times=(0.0,), scene=None, tops=None, sx=2, event=None, crop=None):
        """Pictures side by side: every framing at one time, or one crop at several times."""
        ims = [self.picture(idx, s, scene, event and (event, s), top, sx, crop)
               for top in (tops or [None]) for s in times]
        out = Image.new("RGB", (sum(i.width for i in ims) + 6 * (len(ims) - 1), max(i.height for i in ims)))
        x = 0
        for i in ims:
            out.paste(i, (x, 0))
            x += i.width + 6
        return out

    def gif(self, idx, path, top, sec=3.0, fps=15, scene=None, sx=2):
        ims = [self.picture(idx, k / fps, scene, None, top, sx).quantize(256, dither=0)
               for k in range(int(sec * fps))]
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=int(1000 / fps), loop=0, optimize=False)

    def save(self, outdir):
        """NAME.png (indexed plate), NAME.json (what viewer.html plays); prints the budget."""
        idx = self.index()
        os.makedirs(outdir, exist_ok=True)
        im = Image.fromarray(idx, "P")
        im.putpalette(self.palette_at(0).reshape(-1).tolist())
        im.save(os.path.join(outdir, self.name + ".png"))

        def fr(p):
            return dict(ms=p["ms"], frames=[base64.b64encode(np.array(
                [E.dac(c) for c in np.clip(np.array(f, np.float32), 0, 255)], np.uint8).tobytes()).decode()
                for f in p["frames"]])

        def raw(cols):
            return base64.b64encode(np.array([E.dac(c) for c in cols], np.uint8).tobytes()).decode()

        def rm(m):
            return m and [m[0], [list(map(int, c)) for c in m[1]]]
        doc = dict(name=self.name, title=self.title, w=W, h=self.h,
                   idx=base64.b64encode(zlib.compress(idx.tobytes(), 9)).decode(),
                   pal=base64.b64encode(self.palette_at(0).tobytes()).decode(),
                   runs=[dict(name=r["name"], start=r["start"], n=r["n"], **fr(r),
                              **({"on": raw(r["on"]), "off": raw(r["off"])} if "on" in r else {})) for r in self.runs.values()],
                   flip=getattr(self, "flipcols", None),
                   scenes=[dict(id=s["id"], label=s["label"], note=s["note"], remap=rm(s["remap"]),
                                art=s["art"] and base64.b64encode(np.array([E.dac(c) for c in s["art"]], np.uint8)
                                                                 .tobytes()).decode(),
                                runs={k: fr(v) for k, v in s["runs"].items()}) for s in self.scenes],
                   events=[dict(id=s["id"], label=s["label"], note=s["note"],
                                runs={k: fr(v) for k, v in s["runs"].items()}) for s in self.events],
                   views=self.views, path=self.path,
                   leds=[dict(x=d["x"], y=d["y"], ms=d["ms"],
                              frames=[base64.b64encode(zlib.compress(f.tobytes(), 9)).decode() for f in d["frames"]])
                         for d in self.leds2])
        with open(os.path.join(outdir, self.name + ".json"), "w") as f:
            json.dump(doc, f, separators=(",", ":"))
        print("%s: %d art colours defined, %d used; %d of 160 run colours in %d runs; %d%% of the table moves; "
              "plate zlib-9 %d bytes" % (self.name, E.N_TABLE, len(np.unique(idx[idx < 64])), self.next - RUN0,
                                         len(self.runs), round(100 * float((idx >= RUN0).mean())),
                                         len(zlib.compress(idx.tobytes(), 9))))
        rate = sum(r["n"] * 1000.0 / r["ms"] for r in self.runs.values() if len(r["frames"]) > 1)
        print("  colour writes: %.0f a second = %.0f per 35 Hz frame (the window takes about 98)" % (rate, rate / 35))
        return idx


def remap(pal, mode, cols):
    cols = np.array(cols, np.float32)
    lum = pal @ np.array([0.30, 0.59, 0.11], np.float32) / 255.0
    if mode == "lum":
        return cols[np.clip((lum ** 0.8 * len(cols)).astype(int), 0, len(cols) - 1)]
    d = ((pal[:, None] - cols[None]) ** 2 * np.array([0.30, 0.59, 0.11], np.float32)).sum(-1)
    return cols[d.argmin(1)]


def dots(rows=24, cols=64):
    return np.zeros((rows, cols), np.uint8)


def dot_text(d, x, y, s, v=15, font=None, centre=False):
    m = E.text_mask(s, font or E.F3)
    if centre:
        x -= m.shape[1] // 2
    x0, y0 = max(x, 0), max(y, 0)
    v_ = d[y0:y + m.shape[0], x0:x + m.shape[1]]
    v_[m[y0 - y:, x0 - x:][:v_.shape[0], :v_.shape[1]]] = v
    return d


def ball_sprite(r=8.0):
    """16 x 13 indices (0 clear) for the demonstration ball: a lit steel sphere."""
    w, h = 16, 14
    x, y = np.meshgrid(np.arange(w) + 0.5 - 8, (np.arange(h) + 0.5 - 7) * E.ASPECT)
    q = np.hypot(x, y)
    nz = np.sqrt(np.clip(1 - (q / r) ** 2, 0, 1))
    lit = np.clip(0.15 + 0.85 * (-x * 0.45 - y * 0.6) / r + 0.35 * nz, 0, 1)
    lit = np.maximum(lit, 1.2 * np.exp(-((x + 2.6) ** 2 + (y + 3.2) ** 2) / 3.2))
    return np.where(q < r, BALL0 + np.clip(lit * 15, 1, 15).astype(int), 0)


def sprite_flipper(t, piv, tip, r0=6.6, r1=3.6, body="wall", rubber="red"):
    """A flipper painted into the picture (in the game it is a sprite)."""
    a, b = E.T(piv), E.T(tip)
    sl = E.bwin([piv, tip], 12)
    X, Y = E.XM[sl], E.YM[sl]
    vx, vy = b[0] - a[0], b[1] - a[1]
    f = np.clip(((X - a[0]) * vx + (Y - a[1]) * vy) / (vx * vx + vy * vy), 0, 1)
    d = np.hypot(X - (a[0] + f * vx), Y - (a[1] + f * vy)) - (r0 + (r1 - r0) * f)
    n = E.R[rubber].shape[0]
    t.paint(sl, E.aa(d - 1.2) * 0.8, (0, 0, 0.02), cover=True)
    t.paint(sl, E.aa(d), E.R[rubber][n - 1], cover=True)
    t.paint(sl, E.aa(d + 1.5), E.rc(body, 0.9 - 0.05 * np.clip(d + 8, 0, 8)), cover=True)
    t.paint(sl, E.aa(np.hypot(X - a[0], Y - a[1]) - 2.2), E.rc(body, 0.35))
    c = d.reshape(d.shape[0] // 2, 2, d.shape[1] // 2, 2).mean((1, 3)) < 0.6
    ws = (slice(sl[0].start // 2, sl[0].stop // 2), slice(sl[1].start // 2, sl[1].stop // 2))
    t.lab[ws][c] = 0


# ------------------------------------------------- pass two: a layout that can be played --
def layout(name):
    """One table of layouts.json (play/export.js writes it): the numbers the ball meets."""
    with open(os.path.join(HERE, "layouts.json")) as f:
        return json.load(f)[name]


def overlay(t, idx, L, path, sec=0.0, scene=None, sx=3):
    """The picture with the collision drawn on it: red walls (white where they come and go),
    green targets, yellow zones, cyan flippers at rest. Whatever the ball meets must be
    something the picture shows, and nothing solid in the picture may lack a line."""
    from PIL import ImageDraw
    im = t.picture(idx, sec, scene, sx=sx).convert("RGB")
    d = ImageDraw.Draw(im)
    P = lambda p: (p[0] * sx, p[1] * sx * 1.2)                                   # noqa: E731
    C = lambda x, y, r, c: d.ellipse([(x - r) * sx, y * sx * 1.2 - r * sx, (x + r) * sx, y * sx * 1.2 + r * sx], outline=c)  # noqa: E731
    for w in L["walls"]:
        d.line([P(w["a"]), P(w["b"])], fill=(255, 255, 255) if w["id"] else (255, 40, 40), width=2)
    for c in L["circles"]:
        C(c["x"], c["y"], c["r"], (60, 255, 60))
    for m in L["movers"]:
        for q in m["pts"]:
            C(q[0], q[1], m["r"], (60, 255, 60))
    for c in L["captives"]:
        C(c["x"], c["y0"], 8, (60, 255, 60))
    for z in L["zones"]:
        d.rectangle([P(z["box"][:2]), P(z["box"][2:])], outline=(255, 230, 60))
    for f in L["flippers"]:
        d.line([P(f["piv"]), P(f["tip"])], fill=(60, 255, 255), width=3)
    im.save(path)
