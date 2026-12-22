#!/usr/bin/env python3
"""Build the browser-playable table: ONE self-contained sim/flipper.html.

    python3 docs/plans/floppy-flipper/sim/build_web.py

It embeds, with no network access and no library:
  the compiled table  eh.table.json + eh.table.bin, exactly as ffsim.py loads them
  the constants       ffsim.build_constants(140), and ffsim's SIN/ATAN tables
  the art             the plate ehart paints for the play layout, as palette
                      indices, with its palette, lamps and colour cycles; the
                      collision layer's additions (ehcollide.DIVERGENCES) are
                      drawn on it as plain light lines, so that nothing the
                      ball bounces off is invisible
  sprites             each flipper in 9 poses and the moon, painted by
                      ehart.sprites(); the probe ball's 128 pole frames and 24
                      blur frames from ball/ffball.py (technique A)
  the engine          ffsim.js, the checked port of ffsim.py
  the page            ffui.js: camera, palette cycling, drawing, keys, HUD

Blobs are packed with an LZ4-style block coder (pack()/the page's unlz()) and
base64. Nothing here runs in `make`.
"""
import base64
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, PLAN)
sys.path.insert(0, os.path.join(PLAN, "ball"))
import ehart  # noqa: E402
import ehcollide as EC  # noqa: E402
import ffsim  # noqa: E402
import fftable  # noqa: E402
from ehlayout import ASPECT, H, W  # noqa: E402

NPOSE = 9
ADD_INDEX = ehart.tidx("wall", 4)          # the colour collision-only additions are drawn in
TRANSPARENT = 255


# --------------------------------------------------------------- packing --
def pack(src):
    """An LZ4-style block: token (literals << 4 | match - 4), 255-runs, a
    16-bit offset. Greedy, one candidate a position; the page's unlz() reads it."""
    src = bytes(src)
    n = len(src)
    out = bytearray()
    table = {}
    anchor = i = 0

    def emit(a, b, mlen, off):
        ll = b - a
        out.append((min(ll, 15) << 4) | (min(mlen - 4, 15) if mlen else 0))
        if ll >= 15:
            rem = ll - 15
            while rem >= 255:
                out.append(255)
                rem -= 255
            out.append(rem)
        out.extend(src[a:b])
        if mlen:
            out.append(off & 255)
            out.append(off >> 8)
            if mlen - 4 >= 15:
                rem = mlen - 4 - 15
                while rem >= 255:
                    out.append(255)
                    rem -= 255
                out.append(rem)

    while i < n - 4:
        key = src[i:i + 4]
        cand = table.get(key)
        table[key] = i
        if cand is not None and i - cand < 65536:
            m = 4
            while i + m < n and src[cand + m] == src[i + m]:
                m += 1
            emit(anchor, i, m, i - cand)
            i += m
            anchor = i
        else:
            i += 1
    emit(anchor, n, 0, 0)
    return bytes(out)


def unpack(src, n):
    """The decoder, as the page has it (used here to check pack())."""
    out = bytearray()
    i = 0
    while i < len(src):
        t = src[i]
        i += 1
        ll = t >> 4
        if ll == 15:
            while True:
                b = src[i]
                i += 1
                ll += b
                if b != 255:
                    break
        out += src[i:i + ll]
        i += ll
        if i >= len(src):
            break
        off = src[i] | (src[i + 1] << 8)
        i += 2
        ml = t & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        p = len(out) - off
        for _ in range(ml):
            out.append(out[p])
            p += 1
    assert len(out) == n
    return bytes(out)


def blob(a):
    raw = bytes(a) if not isinstance(a, np.ndarray) else a.tobytes()
    z = pack(raw)
    assert unpack(z, len(raw)) == raw
    return dict(n=len(raw), z=base64.b64encode(z).decode("ascii"))


# ------------------------------------------------------------------- art --
def additions(C):
    """Lines (world pixels, lines) for what the collision layer adds to the art."""
    L = C["L"]
    pfx0, pfy0, pfx1, _ = L["playfield"]
    cx = (pfx0 + pfx1) / 2.0
    out = [[(pfx0, 418), (pfx0 + 12, 436)], [(pfx1, 418), (pfx1 - 12, 436)]]
    arc = []
    for k in range(40, 65):
        t = math.pi / 2 * k / 64
        arc.append((cx + (pfx1 - cx) * math.sin(t), pfy0 + 43.0 - 43.0 * math.cos(t)))
    arc.append((pfx1, L["plunger"][1]))
    out.append(arc)
    e0 = C["props"]["ramp"]["mouth"]
    dx, dy = C["props"]["ramp"]["dir"]
    for sgn in (-1, 1):
        a = (e0[0] - 5 * dx - sgn * 12 * dy, e0[1] - 5 * dy + sgn * 12 * dx)
        b = (e0[0] + 30 * dx - sgn * 3.5 * dy, e0[1] + 30 * dy + sgn * 3.5 * dx)
        out.append([(a[0], a[1] / ASPECT), (b[0], b[1] / ASPECT)])
    return out


def draw_additions(plate, lines):
    im = Image.fromarray(plate.copy(), "P")
    d = ImageDraw.Draw(im)
    for ln in lines:
        d.line([(float(x), float(y)) for x, y in ln], fill=ADD_INDEX, width=1)
    return np.asarray(im).copy()


def ramp_over(L):
    """Pixels of the ramp's rails and wire: drawn OVER a ball that is under the ramp."""
    X, Y = ehart.XW, ehart.YW
    pts = [ehart.T(p) for p in L["ramp"]]
    kw = L["ramp_wire"]
    solid, wire = pts[:kw + 1], pts[kw:]

    def cut(p, q):
        ln = math.hypot(q[0] - p[0], q[1] - p[1])
        return ((X - p[0]) * (q[0] - p[0]) + (Y - p[1]) * (q[1] - p[1])) / ln

    d_s = ehart.sd_pline(X, Y, solid)
    inb = np.minimum(cut(solid[0], solid[1]), cut(solid[-1], solid[-2]))
    rail = (np.abs(d_s - 9.2) < 1.3) & (inb > 0)
    d_w = ehart.sd_pline(X, Y, wire)
    inw = np.minimum(cut(wire[0], wire[1]), cut(wire[-1], wire[-2]) + 2)
    wires = (np.abs(d_w - 3.8) < 0.9) & (inw > 0)
    return rail | wires


def sprite_crop(idx, mask, cx, cy, reach):
    """A sprite out of a full-table render: the box of `mask` near (cx, cy)."""
    x0, x1 = max(0, int(cx - reach)), min(W, int(cx + reach))
    y0, y1 = max(0, int(cy - reach)), min(H, int(cy + reach))
    m = mask[y0:y1, x0:x1]
    ys, xs = np.nonzero(m)
    a, b, c, d = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    px = np.where(m[c:d, a:b], idx[y0 + c:y0 + d, x0 + a:x0 + b], TRANSPARENT).astype(np.uint8)
    return dict(dx=int(x0 + a - int(cx)), dy=int(y0 + c - int(cy)), w=int(b - a), h=int(d - c), px=blob(px))


def flipper_sprites(L, table, K):
    """Each flipper in NPOSE poses from rest to up, and the moon, by ehart.sprites()."""
    out = [[] for _ in table["flippers"]]
    moon = None
    for k in range(NPOSE):
        V = dict(L)
        tips = []
        for i, f in enumerate(table["flippers"]):
            a = (f["rest"] + f["dir"] * K["SWING"][i] * k / (NPOSE - 1.0)) * 2 * math.pi / 1024
            ln = f["len"] / 256.0
            px, py = f["px"] / 256.0, f["py"] / 256.0
            tips.append(((px, py / ASPECT), (px + ln * math.cos(a), (py + ln * math.sin(a)) / ASPECT)))
        V["flippers"] = tips[:2]
        V["upper_flipper"] = tips[2]
        rgb = np.zeros((ehart.MH, ehart.MW, 3), np.float32)
        lab = np.zeros((H, W), np.uint8)
        alpha = ehart.sprites(V, rgb, lab)
        mask = alpha.reshape(H, ehart.S, W, ehart.S).mean((1, 3)) > 0.4
        idx = ehart.quantise(ehart.reduce2(rgb))
        for i, (piv, tip) in enumerate(tips):
            out[i].append(sprite_crop(idx, mask, piv[0], piv[1], 56))
        if moon is None:
            hc = ehart.T(L["hole"])
            t = math.radians(250)
            mx = hc[0] + L["moon_orbit_r"] * math.cos(t)
            my = (hc[1] + L["moon_orbit_r"] * math.sin(t)) / ASPECT
            moon = sprite_crop(idx, mask, mx, my, 14)
    return out, moon


def ball_data():
    import ffball
    ball = ffball.Ball(ffball.Probe(), "A")
    frames = np.stack(ball.frames).astype(np.uint8)                 # 128 x 13 x 16, 0..15 or 255
    blur = np.stack([np.stack(v) for v in ball.blur]).astype(np.uint8)   # 8 x 3 x 16 x 20
    return dict(w=int(frames.shape[2]), h=int(frames.shape[1]), n=int(frames.shape[0]), frames=blob(frames),
                poles=[[round(float(v), 5) for v in p] for p in ball.poles],
                bw=int(blur.shape[3]), bh=int(blur.shape[2]), blur=blob(blur),
                bhot=[[int(a), int(b)] for a, b in ball.bhot],
                pal=[[int(v) for v in c] for c in ball.skin.pal],
                radius=float(ffball.BR), blur_on=float(ffball.BLUR_ON), blur_off=float(ffball.BLUR_OFF))


def build():
    C = EC.build()
    L = C["L"]
    P = EC.render_plate(L)
    table, blobs = fftable.compile_table((2, 2), C)
    tjson, raw = fftable.pack(table, blobs)
    with open(os.path.join(HERE, "eh.table.json")) as f:
        assert json.load(f) == json.loads(json.dumps(tjson)), "eh.table.json is stale: run fftable.py"
    K = ffsim.build_constants(140)
    plate = draw_additions(P["plate"], additions(C))
    over = np.packbits(ramp_over(L), axis=1)
    flips, moon = flipper_sprites(L, tjson, K)
    lamps = [dict(name=str(n), group=str(g), core=int(c), halo=int(h), on=list(on), off=list(off),
                  halo_on=list(hon), halo_off=list(hoff)) for n, g, c, h, on, off, hon, hoff in P["lamps"]]
    cycles = [dict(name=str(n), start=int(a), len=int(ln), turn=int(t)) for n, a, ln, t in P["cycles"]]
    data = dict(
        table=tjson,
        blobs={k: blob(raw[o:o + n]) for k, (o, n) in tjson["blobs"].items()},
        K=K, TAB=ffsim.tables(),
        plate=blob(plate), pal=[[int(v) for v in c] for c in P["pal"]],
        over=blob(over), lamps=lamps, cycles=cycles,
        flippers=flips, moon=moon, ball=ball_data(),
        font3=ehart.F3, font5=ehart.F5, led0=int(ehart.LED0), add_index=int(ADD_INDEX),
    )
    return data


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Floppy Flipper - Event Horizon (host model)</title>
<meta name="claude:search" content="A playable pinball table in the browser: Event Horizon, a deep-space table built around a black hole, drawn in 320 by 200 pixel art with palette-cycled animation. Flip with the Shift keys or Z and slash, hold Space to plunge, and aim for the ramp, the orbits and the HORIZON drop targets. A retro video pinball prototype with a scrolling table.">
<style>
  html, body { margin: 0; background: #06070c; color: #c8cede; font: 14px/1.35 monospace; }
  #wrap { display: flex; flex-wrap: wrap; justify-content: center; align-items: flex-start; gap: 14px; padding: 8px; }
  #screen { image-rendering: pixelated; image-rendering: crisp-edges; background: #000; display: block;
            touch-action: none; }
  #side { max-width: 330px; min-width: 250px; }
  #hud { border: 1px solid #2a3350; padding: 6px 8px; margin-bottom: 8px; }
  #hud b { color: #ffd070; }
  #score { font-size: 24px; color: #ffb030; }
  #mode { color: #8ae6ff; min-height: 1.4em; }
  #dbg { color: #7d86a0; white-space: pre; min-height: 2.8em; font-size: 12px; }
  #msg { color: #ff8a8a; }
  kbd { border: 1px solid #44507a; border-radius: 3px; padding: 0 4px; color: #e8ecf8; background: #151a2c; }
  table { border-collapse: collapse; }
  td { padding: 1px 8px 1px 0; vertical-align: top; }
  #pad { display: flex; gap: 8px; margin: 8px 0; user-select: none; -webkit-user-select: none; }
  #pad div { flex: 1; text-align: center; padding: 18px 0; border: 1px solid #44507a; border-radius: 6px;
             background: #151a2c; color: #e8ecf8; touch-action: none; }
  #pad div.on { background: #33407a; }
  .note { color: #7d86a0; font-size: 12px; }
</style>
</head>
<body>
<div id="wrap">
  <div>
    <canvas id="screen" width="320" height="200"></canvas>
    <div id="pad">
      <div data-k="1">LEFT<br>flipper</div>
      <div data-k="4">PLUNGER<br>hold, let go</div>
      <div data-k="2">RIGHT<br>flippers</div>
    </div>
  </div>
  <div id="side">
    <div id="hud">
      <div id="score">0</div>
      <div><b>BALL</b> <span id="ball">1</span> of 3 &nbsp; <b>LOCKS</b> <span id="locks">0</span> &nbsp; <b>BONUS</b> x<span id="mult">1</span></div>
      <div id="mode"></div>
      <div id="msg"></div>
      <div id="dbg"></div>
    </div>
    <table>
      <tr><td><kbd>Z</kbd> <kbd>Left Shift</kbd></td><td>left flipper</td></tr>
      <tr><td><kbd>/</kbd> <kbd>M</kbd> <kbd>Right Shift</kbd></td><td>right flipper and the upper flipper</td></tr>
      <tr><td><kbd>Space</kbd> <kbd>Down</kbd></td><td>plunger: hold to charge, let go</td></tr>
      <tr><td><kbd>Left</kbd> <kbd>Right</kbd> <kbd>Up</kbd><br><kbd>A</kbd> <kbd>D</kbd> <kbd>W</kbd></td><td>nudge left, right, up (too many tilts)</td></tr>
      <tr><td><kbd>P</kbd></td><td>pause</td></tr>
      <tr><td><kbd>R</kbd></td><td>restart</td></tr>
      <tr><td><kbd>C</kbd></td><td>show the collision map</td></tr>
      <tr><td><kbd>L</kbd></td><td>free look (Up / Down move the view)</td></tr>
      <tr><td><kbd>I</kbd></td><td>the debug line</td></tr>
    </table>
    <p class="note">The flippers also change the lit top lane. The ramp lights the hole; the hole then starts
    a mode (scores doubled; Time Dilation slows the open floor). All of HORIZON lights a lock; three locks
    are the Singularity. This is the host model of a game for a 4.77 MHz 8088: the physics is the integer
    model the assembly will be written to, at 140 steps and 35 frames a second.</p>
    <p class="note">Plain light lines on the table (a flap at each orbit's foot, the arc at the top right,
    the funnel at the ramp's mouth) are walls the collision layer adds to the art.</p>
  </div>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
__ENGINE__
</script>
<script>
__UI__
</script>
</body>
</html>
"""


def main():
    data = build()
    with open(os.path.join(HERE, "ffsim.js")) as f:
        engine = f.read()
    with open(os.path.join(HERE, "ffui.js")) as f:
        ui = f.read()
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = PAGE.replace("__DATA__", js).replace("__ENGINE__", engine).replace("__UI__", ui)
    path = os.path.join(HERE, "flipper.html")
    with open(path, "w") as f:
        f.write(html)
    sizes = dict(plate=len(data["plate"]["z"]), maps=sum(len(v["z"]) for v in data["blobs"].values()),
                 ball=len(data["ball"]["frames"]["z"]) + len(data["ball"]["blur"]["z"]),
                 flippers=sum(len(p["px"]["z"]) for fl in data["flippers"] for p in fl),
                 over=len(data["over"]["z"]))
    print("flipper.html %d bytes (data %d: %s; engine %d; page script %d)" % (
        os.path.getsize(path), len(js), ", ".join("%s %d" % kv for kv in sizes.items()), len(engine), len(ui)))


if __name__ == "__main__":
    main()
