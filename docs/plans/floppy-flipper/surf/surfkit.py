#!/usr/bin/env python3
"""The surf tables' paint kit (a PLANNING file, no asset pipeline): clockwork/tower/towerkit.py plus

WATER. Water is a TWO-AXIS CANVAS: a pixel carries a phase (where it is along the way the water goes)
and a level (what its own texture is: glass, ripple, glint, foam), and a run of nphase x nlevel colours
is rewritten a step at a time. The picture's texture stands still and the light goes through it, which
is what water looks like. t.water(); textures caustic(), lace(), ripple(); bayer() to blend levels.

THE STORYBOARD. t.sprite() paints a character or a thing that is not part of the plate, in the common art
colours, as the game would draw it; t.cast are those always there; t.panel() is one picture of the
storyboard: 320 x 200, a scene, an event, poses held, the ball on its way, and a sentence.
t.storyboard(idx, path) renders them. THAT is what the owner is shown.

THE BALL is a beach ball that really rolls (indices 64-79: four hues of four shades; t.ball_hues).
"""
import base64
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "clockwork", "tower"))
import towerkit as T  # noqa: E402

C, K, E, TAU = T.C, T.K, T.E, T.TAU
VIEW = 200


# ------------------------------------------------------------------ textures, 0..1, for any X, Y arrays --
def hash2(i, j, seed=0):
    v = np.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453
    return v - np.floor(v)


def noise(X, Y, cell, seed=0):
    """Smooth value noise with features of `cell` true units. Works on any window: no whole-table array."""
    x, y = X / cell, Y / cell
    i, j = np.floor(x), np.floor(y)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = hash2(i, j, seed), hash2(i + 1, j, seed)
    c, d = hash2(i, j + 1, seed), hash2(i + 1, j + 1, seed)
    return ((a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy).astype(np.float32)


def fnoise(X, Y, cell, seed=0, octaves=3):
    out, amp, tot = 0, 1.0, 0
    for o in range(octaves):
        out = out + noise(X, Y, cell / 2 ** o, seed + 17 * o) * amp
        tot += amp
        amp *= 0.5
    return out / tot


def cells(X, Y, cell, seed=0, jitter=0.85):
    """Worley cells: (distance to the nearest point, to the second), in cells. d2 - d1 is small on the borders."""
    x, y = X / cell, Y / cell
    i, j = np.floor(x), np.floor(y)
    d1 = np.full(X.shape, 9.0, np.float32)
    d2 = d1.copy()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            px = i + a + 0.5 + (hash2(i + a, j + b, seed) - 0.5) * jitter
            py = j + b + 0.5 + (hash2(i + a, j + b, seed + 5) - 0.5) * jitter
            d = np.hypot(x - px, y - py)
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    return d1, d2


def caustic(X, Y, cell=15.0, seed=0, sharp=2.2):
    """The net of light on the floor of clear, shallow water: bright, thin, curved lines."""
    wx = X + (noise(X, Y, cell * 1.4, seed + 1) - 0.5) * cell * 0.9
    wy = Y + (noise(X, Y, cell * 1.4, seed + 2) - 0.5) * cell * 0.9
    d1, d2 = cells(wx, wy * 1.25, cell, seed)
    return np.clip(1 - (d2 - d1) * sharp, 0, 1) ** 1.5


def lace(X, Y, cell=9.0, seed=0, holes=0.55):
    """Foam: a white sheet with round holes in it; 1 is foam. Raise `holes` and it breaks up into threads."""
    wx = X + (noise(X, Y, cell * 2, seed + 3) - 0.5) * cell
    wy = Y + (noise(X, Y, cell * 2, seed + 4) - 0.5) * cell
    d1, d2 = cells(wx, wy, cell, seed)
    big = np.clip((holes - d2 + d1) * 4 + 0.2, 0, 1)
    e1, e2 = cells(wx, wy, cell * 0.45, seed + 9)
    return np.clip(np.maximum(big, 0.75 * (e2 - e1 < holes * 0.35)), 0, 1).astype(np.float32)


def ripple(X, Y, wave=7.0, seed=0, bend=9.0):
    """Lines of small ripples lying across the way of the wind, broken here and there."""
    y = Y + (fnoise(X, Y, 40, seed) - 0.5) * bend * 2 + (noise(X, Y * 2, 11, seed + 1) - 0.5) * 3
    return (0.5 + 0.5 * np.cos(TAU * y / wave)) * np.clip(noise(X, Y * 2.5, 17, seed + 2) * 2.4 - 0.7, 0, 1)


_B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 + 1 / 32


def bayer(shape, sl=None):
    """Ordered dither, 0..1, at WORLD resolution, lined up with the table wherever the window lies."""
    y0, x0 = (sl[0].start or 0, sl[1].start or 0) if sl else (0, 0)
    return _B[(np.arange(shape[0])[:, None] + y0) % 4, (np.arange(shape[1])[None] + x0) % 4]


# ------------------------------------------------------------------------------------ the table --
class Surf(T.Tower):
    """Surf(name, common, top, low, height=640): ramps of up to 48, 16 and 16 colours (towerkit's split
    palette). Name one common ramp "wall": metal() and the bezels use it."""
    ball_hues = [(255, 252, 240), (238, 58, 48), (255, 204, 40), (30, 120, 214)]

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.sprites, self.cast, self.panels = {}, [], []

    # -- water ---------------------------------------------------------------
    def water(self, name, sl, mask, phase, level, fn, nphase=12, nlevel=4, frames=None, ms=90, blend=0.8, kind="cycle"):
        """World-resolution water. sl: a world window (E.wwin); mask, phase, level: sl-shaped arrays (grids:
        E.XW[sl], E.YW[sl]). phase: any real number, one whole wave per 1.0, growing THE WAY THE WATER GOES.
        level 0..1. fn(p, v) -> rgb 0..255, p = 0..1 the place in the wave now passing (0 its front), v the
        level. Costs nphase*nlevel colours, all of them every `ms`. blend: how much neighbouring colours
        are dithered into one another. Returns the first index. Call it after flush_walls(): walls win.
        If the colours should not move with the phase but by a rule of your own, pass fn(p, v, f): f 0..1
        is the time in the loop, and p is then the pixel's own fixed phase."""
        frames = frames or nphase
        own = fn.__code__.co_argcount >= 3
        fr = []
        for f in range(frames):
            fr.append([tuple(np.clip(fn(((k + 0.5) / nphase) % 1, j / max(1, nlevel - 1), f / frames) if own else
                                     fn((((f / frames) - (k + 0.5) / nphase) % 1), j / max(1, nlevel - 1)), 0, 255))
                       for k in range(nphase) for j in range(nlevel)])
        i = self.run(name, nphase * nlevel, fr, ms, kind)
        b = (bayer(mask.shape, sl) - 0.5) * blend
        p = np.floor(phase * nphase + b * 0.9).astype(int) % nphase
        q = np.clip(np.floor(level * (nlevel - 1) + 0.5 + b), 0, nlevel - 1).astype(int)
        m = mask & (self.cover_w()[sl] < 0.5) & (self.lab[sl] == 0)
        self.label(sl, m, i + p * nlevel + q)
        return i

    # -- things that are not on the plate -------------------------------------
    def sprite(self, name, win, fn, gain=0.35, zone=None):
        """fn(X, Y) -> (rgb 0..1, alpha) in the master window win (E.bwin / E.mwin) where the thing is AT HOME.
        Kept as indices of the common art (zone="top"/"low": those colours too). 0 is clear."""
        X, Y = E.XM[win], E.YM[win]
        rgb, a = fn(X, Y)
        rgb = np.broadcast_to(np.asarray(rgb, np.float32), X.shape + (3,))
        h, w = X.shape[0] // 2, X.shape[1] // 2
        a = np.clip(a, 0, 1).astype(np.float32).reshape(h, 2, w, 2).mean((1, 3))
        small = rgb.reshape(h, 2, w, 2, 3).mean((1, 3)).astype(np.float32)
        nc, nt, nl = self.pad_
        ids = list(range(1, nc)) + (list(range(T.ART, T.ART + (nt if zone == "top" else nl))) if zone else [])
        cols = [E.TABLE[i] if not (zone == "low" and i >= T.ART) else self.low_art[i - T.ART] for i in ids]
        keep = E.PAL_LAB
        E.PAL_LAB = E.oklab(np.array(cols, np.float32) / 255.0)
        ph, pw = -h % 4, -w % 4
        q = E.quantise(np.pad(small, ((0, ph), (0, pw), (0, 0)), mode="edge"), gain)[:h, :w]
        E.PAL_LAB = keep
        px = np.where(a > 0.5, np.array(ids, np.uint8)[q], 0).astype(np.uint8)
        self.sprites[name] = dict(x=win[1].start // 2, y=win[0].start // 2, px=px)
        return name

    def panel(self, title, text, top, scene=None, event=None, sec=0.6, ball=None, cast=(), hide=(), hold=None,
              up=(), led=0, trail=0):
        """One picture of the storyboard. top: the first line of its 200. event: an event's id, fired at 0 and
        again every 2.5 s; the still picture is taken `sec` seconds in. ball: [(x, line)] standing, or
        [(x, line, seconds), ...] a short way it goes, over and over. cast: [(sprite, dx, dy)] or
        [(sprite, dx, dy, from, to)] (seconds of the ball's loop), shown besides t.cast; hide: names in
        t.cast, or keys of flippers, to leave out. hold: {run: frame}, a run standing still at that frame (poses, lamps).
        up: flipper keys raised ("left!": swung to its `alt` angle). led: which frame of the displays. trail: ghosts of the ball behind it."""
        self.panels.append(dict(title=title, text=text, top=top, scene=scene, event=event, sec=sec,
                                ball=[list(map(float, p)) for p in (ball or [])], cast=[list(c) for c in cast],
                                hide=list(hide), hold=hold or {}, up=list(up), led=led, trail=trail))

    # -- flippers: a second way to swing, and flippers that are not there yet ----
    def with_flippers(self, idx, up=(), hide=()):
        """up: keys raised; "left!" swings that one to its `alt` angle instead (a fin that also kicks DOWN).
        hide: keys not on the table in this picture (a fin not found yet)."""
        idx = idx.copy()
        for q in self.flippers:
            if q["key"] in hide:
                continue
            alt = q["key"] + "!" in up
            x, y, i = self.flipper_frames(dict(q, up=q["alt"]) if alt else q)[-1 if alt or q["key"] in up else 0]
            y0, x0 = max(0, -y), max(0, -x)
            v = idx[y + y0:y + i.shape[0], x + x0:x + i.shape[1]]
            i = i[y0:, x0:][:v.shape[0], :v.shape[1]]
            v[i > 0] = i[i > 0]
        return idx

    # -- looking ----------------------------------------------------------------
    def basepal(self):
        p = super().basepal()
        for h, c in enumerate(self.ball_hues):
            for s, f in enumerate((0.38, 0.68, 0.92, 1.0)):
                v = np.array(c, np.float32) * f + (np.array((60, 60, 60)) if s == 3 else 0)
                p[K.BALL0 + h * 4 + s] = np.clip(v, 0, 255)
        return p

    @staticmethod
    def ball_px(R=np.eye(3), r=8.0):
        """(dx, dy, index): the beach ball, six panels, turned by the matrix R."""
        x, y = np.meshgrid(np.arange(16) + 0.5 - 8, (np.arange(14) + 0.5 - 7) * E.ASPECT)
        q = np.hypot(x, y)
        z = np.sqrt(np.clip(r * r - q * q, 0, None))
        n = np.stack([x, y, z], -1) / r
        m = n @ R                                                    # the point in the ball's own frame
        lon = (np.arctan2(m[..., 0], m[..., 2]) / TAU) % 1.0
        hue = np.array([1, 0, 2, 0, 3, 0])[np.minimum((lon * 6).astype(int), 5)]
        hue = np.where(np.abs(m[..., 1]) > 0.93, 0, hue)
        lit = n @ np.array([-0.42, -0.62, 0.66])
        s = np.digitize(lit, [0.05, 0.42, 0.9])
        out = [(i - 8, j - 7, K.BALL0 + int(hue[j, i]) * 4 + int(s[j, i])) for j in range(14) for i in range(16) if q[j, i] < r]
        return out

    def _panel(self, idx, p, sx=2):
        """One panel as an image."""
        buf = self.with_flippers(idx, p["up"], p["hide"])
        for d in self.leds2:
            f = d["frames"][p["led"] % len(d["frames"])]
            buf[d["y"]:d["y"] + 48, d["x"]:d["x"] + 128] = K.LED0 + E.scale_mask(f, 2, 2)

        def put(name, dx=0, dy=0):
            s = self.sprites[name]
            h, w = s["px"].shape
            x, y = s["x"] + int(round(dx)), s["y"] + int(round(dy))
            x0, y0, x1, y1 = max(0, x), max(0, y), min(320, x + w), min(self.h, y + h)
            if x1 > x0 and y1 > y0:
                v, q = buf[y0:y1, x0:x1], s["px"][y0 - y:y1 - y, x0 - x:x1 - x]
                v[q > 0] = q[q > 0]
        for c in self.cast:
            c = (c,) if isinstance(c, str) else c
            if c[0] not in p["hide"]:
                put(*c)
        b = p["ball"]
        loop = b[-1][2] if b and len(b[0]) > 2 else 2.5
        t = p["sec"] % loop if loop else 0
        for c in p["cast"]:
            if len(c) < 5 or c[3] <= t < c[4]:
                put(*c[:3])

        def at(u):
            if len(b[0]) < 3:
                return b[0][0], b[0][1]
            u = min(max(u, b[0][2]), b[-1][2])
            for q, r in zip(b, b[1:]):
                if u <= r[2]:
                    f = (u - q[2]) / max(1e-6, r[2] - q[2])
                    return q[0] + (r[0] - q[0]) * f, q[1] + (r[1] - q[1]) * f
            return b[-1][0], b[-1][1]
        if b:
            for g in range(p["trail"], -1, -1):
                x, y = at(t - g * 0.09)
                a = 0.5 + x * 0.05
                R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]) @ \
                    np.array([[1, 0, 0], [0, math.cos(0.9), -math.sin(0.9)], [0, math.sin(0.9), math.cos(0.9)]])
                for i, j, c in self.ball_px(R):
                    X, Y = int(round(x)) + i, int(round(y)) + j
                    if 0 <= X < 320 and 0 <= Y < self.h and not (g and (i + j) % 2):
                        buf[Y, X] = c
        runs, scenes = self.runs, self.scenes
        self.runs = {k: dict(r, frames=[r["frames"][p["hold"][k]]]) if k in p["hold"] else r for k, r in runs.items()}
        self.scenes = [dict(s, runs={k: dict(r, frames=[r["frames"][p["hold"][k] % len(r["frames"])]]) if k in p["hold"] else r
                                     for k, r in s["runs"].items()}) for s in scenes]
        try:
            return self.picture(buf, p["sec"], p["scene"], p["event"] and (p["event"], p["sec"]), p["top"], sx)
        finally:
            self.runs, self.scenes = runs, scenes

    def storyboard(self, idx, path, sx=2, cols=3):
        """Every panel, with its title and sentence: the sheet the owner reads. LOOK at it as he will."""
        from PIL import ImageDraw, ImageFont
        try:
            big, small = ImageFont.load_default(17), ImageFont.load_default(14)
        except TypeError:
            big = small = ImageFont.load_default()
        ims = [self._panel(idx, p, sx) for p in self.panels]
        w, h = ims[0].size
        cap = 82
        rows = -(-len(ims) // cols)
        o = Image.new("RGB", (cols * (w + 14) + 14, rows * (h + cap + 10) + 14), (18, 32, 44))
        d = ImageDraw.Draw(o)
        for k, (im, p) in enumerate(zip(ims, self.panels)):
            x, y = 14 + (k % cols) * (w + 14), 14 + (k // cols) * (h + cap + 10)
            o.paste(im, (x, y))
            d.text((x, y + h + 5), "%d. %s" % (k + 1, p["title"]), fill=(255, 224, 130), font=big)
            line, yy = "", y + h + 26
            for word in p["text"].split() + [None]:
                if word is None or d.textlength(line + " " + word, font=small) > w - 4:
                    d.text((x, yy), line, fill=(222, 234, 240), font=small)
                    yy, line = yy + 17, word or ""
                else:
                    line = (line + " " + word).strip()
        o.save(path)

    def whole(self, idx, path, scenes=None, sx=1, sec=0.4):
        """The whole table in each of its states, side by side, flippers and cast in."""
        ims = []
        for s in scenes or [q["id"] for q in self.scenes] or [None]:
            buf = self.with_flippers(idx)
            for c in self.cast:
                c = (c,) if isinstance(c, str) else c
                q = self.sprites[c[0]]
                x, y = q["x"] + (c[1] if len(c) > 1 else 0), q["y"] + (c[2] if len(c) > 2 else 0)
                px = q["px"][max(0, -y):, max(0, -x):]
                v = buf[max(0, y):max(0, y) + px.shape[0], max(0, x):max(0, x) + px.shape[1]]
                px = px[:v.shape[0], :v.shape[1]]
                v[px > 0] = px[px > 0]
            ims.append(self.picture(buf, sec, s, sx=sx))
        o = Image.new("RGB", (sum(i.width + 6 for i in ims) - 6, ims[0].height))
        x = 0
        for i in ims:
            o.paste(i, (x, 0))
            x += i.width + 6
        o.save(path)

    def save(self, outdir):
        idx = super().save(outdir)
        p = os.path.join(outdir, self.name + ".json")
        doc = json.load(open(p))
        doc["sprites"] = {k: dict(x=s["x"], y=s["y"], w=s["px"].shape[1], h=s["px"].shape[0],
                                  px=base64.b64encode(s["px"].tobytes()).decode()) for k, s in self.sprites.items()}
        doc["cast"] = [[c, 0, 0] if isinstance(c, str) else list(c) for c in self.cast]
        doc["panels"] = self.panels
        doc["scene_cast"] = getattr(self, "scene_cast", {})           # {scene id: the cast there}, if it differs
        for q, d in zip(self.flippers, doc["flippers"]):
            if "alt" in q:
                d["alt"] = [dict(x=x, y=y, w=i.shape[1], h=i.shape[0], px=base64.b64encode(i.tobytes()).decode())
                            for x, y, i in self.flipper_frames(dict(q, up=q["alt"]))]
        json.dump(doc, open(p, "w"), separators=(",", ":"))
        if self.panels:                                               # the page's picture of this table
            self._panel(idx, self.panels[getattr(self, "thumb", 0)], 1).save(os.path.join(outdir, self.name + "-thumb.png"))
        return idx


# ----------------------------------------------------------------------- cartoon drawing for characters --
def ink(parts, X, Y, outline=1.3, line=(0.05, 0.04, 0.08)):
    """A cartoon figure from distance fields, back to front: parts = [(d, base rgb 0..1 or HxWx3), ...], d < 0
    inside. Each part is lit from the upper left, shaded at its lower right, and has a dark outline.
    Returns (rgb, alpha), for sprite() or animate(). Build d with E.sd_seg - r, E.sd_ell, E.sd_poly, np.minimum."""
    rgb = np.zeros(X.shape + (3,), np.float32)
    al = np.zeros(X.shape, np.float32)
    for d, c in parts:
        gy, gx = np.gradient(d.astype(np.float32), E.DY, E.DX)
        n = np.hypot(gx, gy) + 1e-6
        lit = (gx * C.LIGHT[0] + gy * C.LIGHT[1]) / n * np.clip(1 + d / 5.0, 0, 1)
        o = E.aa(d - outline)[..., None]
        rgb = rgb * (1 - o) + np.array(line, np.float32) * o
        a = E.aa(d)[..., None]
        col = np.clip(np.asarray(c, np.float32) * (1 + 0.34 * lit[..., None]) + 0.07 * np.clip(lit, 0, 1)[..., None], 0, 1)
        rgb = rgb * (1 - a) + col * a
        al = np.maximum(al, o[..., 0])
    return rgb, al


def fin_draw(body=(1.0, 0.80, 0.12), rib=(0.86, 0.48, 0.05), foot=(0.93, 0.62, 0.42), blade=17.0):
    """draw= for a flipper dict: a SWIM FIN. Heel and foot pocket at the pivot, ribs, a blade that widens to a square,
    floppy tip. The ball still meets a plain capsule; the blade spreads to either side of it by a little."""
    def draw(X, Y, c, tip):
        vx, vy = tip[0] - c[0], tip[1] - c[1]
        L = math.hypot(vx, vy)
        ux, uy = vx / L, vy / L
        s = (X - c[0]) * ux + (Y - c[1]) * uy
        q = -(X - c[0]) * uy + (Y - c[1]) * ux
        f = np.clip(s / L, 0, 1)
        half = 5.4 + (blade * 0.5 + 1.6 - 5.4) * E.smooth(0.25, 1.0, f)
        d = np.maximum(np.abs(q) - half, np.maximum(-s - 5.4, s - L - 1.5 + 0.10 * np.abs(q)))
        d = np.where(s < 0, np.hypot(s, q) - 5.8, d)
        rgb = np.broadcast_to(np.array(body, np.float32), X.shape + (3,)).copy()
        rgb *= (1.08 - 0.30 * np.clip(q / half, -1, 1) * np.sign(ux if abs(ux) > 0.2 else 1))[..., None]
        ribs = (np.abs(np.abs(q) - half * 0.52) < 0.7) & (s > L * 0.35)
        edge = np.abs(q) > half - 1.5
        rgb[ribs | edge & (s > L * 0.3)] = rib
        hole = np.hypot((s + 1.0) / 1.25, q) - 3.4
        rgb[hole < 0] = foot
        rgb[(hole >= 0) & (hole < 1.0)] = np.array(rib) * 0.7
        return d, np.clip(rgb, 0, 1)
    return draw


def look(out):
    """A look at the water, the sand, the ball and a pair of fins."""
    common = [("black", [(0, 0, 0)]),
              ("wall", [(30, 40, 60), (74, 92, 120), (130, 152, 178), (196, 212, 226), (255, 255, 255)]),
              ("sand", [(120, 78, 44), (168, 118, 66), (206, 160, 96), (232, 194, 128), (246, 218, 160), (255, 238, 196)]),
              ("fin", [(150, 60, 10), (220, 110, 20), (255, 176, 40), (255, 222, 90)]),
              ("skin", [(120, 60, 40), (190, 110, 74), (236, 164, 116)])]
    t = Surf("surfkit", common, height=640)
    X, Y = E.XM, E.YM
    t.rgb[:] = E.rc("sand", np.clip(0.55 + 0.5 * (fnoise(X, Y, 26, 3) - 0.5) + 0.12 * (ripple(X, Y, 6, 4) - 0.3), 0, 1))
    t.flush_walls()
    sl = E.wwin(0, 0, 320, 128)
    XX, YY = E.XW[sl], E.YW[sl]
    shore = 118 + 9 * np.sin(XX / 41) + 5 * np.sin(XX / 17 + 1)
    ph = (YY + 7 * np.sin(XX / 53) + 9 * noise(XX, YY, 60, 8)) / 52.0
    deep = np.clip(YY / shore, 0, 1)

    def sea(p, v):
        c = K.grad([(4, 92, 142), (8, 150, 178), (60, 206, 206), (190, 250, 236)], 0.12 + 0.5 * v)
        crest = max(0, 1 - p / 0.12) if p < 0.5 else 0
        back = max(0, 1 - abs(p - 0.2) / 0.16)
        c = K.lerp(c, (255, 255, 255), min(1, crest * (0.25 + 1.2 * v)))
        c = K.lerp(c, (150, 240, 232), 0.55 * back * v)
        return K.lerp(c, (2, 70, 122), 0.45 * max(0, 1 - abs(p - 0.92) / 0.14))
    t.water("sea", sl, YY < shore, ph, np.clip(0.62 * caustic(XX, YY, 17, 2) + 0.4 * deep ** 2 + 0.35 * lace(XX, YY, 9, 3) * deep, 0, 1), sea, 16, 5, ms=70)
    t.flippers = [dict(key="left", piv=(108, 172), len=44, rest=24, up=-28, alt=60, r0=6, r1=6, draw=fin_draw()),
                  dict(key="right", piv=(212, 172), len=44, rest=156, up=208, r0=6, r1=6, draw=fin_draw())]
    t.panel("The kit", "Water, sand, a pair of fins and the ball.", 0, ball=[(60, 40, 0), (200, 100, 1.2)], sec=0.7, trail=3, up=("left!",))
    idx = t.save(out)
    t.strip(t.with_flippers(idx), (0, 0.3, 0.6), sx=3, crop=(0, 0, 320, 200)).save(os.path.join(out, "surfkit-look.png"))
    t._panel(idx, t.panels[0], 4).save(os.path.join(out, "surfkit-panel.png"))


if __name__ == "__main__":
    look(sys.argv[1])
