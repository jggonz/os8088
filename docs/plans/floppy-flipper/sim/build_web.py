#!/usr/bin/env python3
"""Build the browser-playable table: ONE self-contained sim/flipper.html.

    python3 docs/plans/floppy-flipper/sim/build_web.py

It embeds, with no network access and no library:
  the compiled table  eh.table.json + eh.table.bin, exactly as ffsim.py loads them
  the constants       ffsim.build_constants(140), and ffsim's SIN/ATAN tables
  the art             the plate ehart paints for ehlayout's glass layout, as
                      palette indices, with its palette, lamps and colour
                      cycles. Everything the ball bounces off is in the art
  the cover layer     art/eh-cover-vga.png (sim/ffcover.py): a bit a pixel of
                      the plate, what a ball on the floor is drawn under
  sprites             each flipper in 9 poses and the moon, painted by
                      ehart.sprites(); the probe ball's 128 pole frames and 24
                      blur frames from ball/ffball.py (technique A)
  the clips           the display's seven clips from ../clips/, two bits a dot
  the engine          ffsim.js, the checked port of ffsim.py
  the page            ffui.js: camera, palette cycling, drawing, keys, HUD
  attract and help    ffattract.js and ffhelp.js, ahead of ffui.js in its script, with the
                      table's lamp show (ffattract.py) and help pages (ffhelp.py) as the
                      same bytes the engine is to get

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
import ffattract  # noqa: E402
import ffhelp  # noqa: E402
import ffsim  # noqa: E402
import fftable  # noqa: E402
from ehlayout import ASPECT, H, W  # noqa: E402

NPOSE = 9
TRANSPARENT = 255


# --------------------------------------------------------------- packing --
def pack(src, depth=32):
    """An LZ4-style block: token (literals << 4 | match - 4), 255-runs, a
    16-bit offset; the page's unlz() reads it. The search keeps a chain of
    the last `depth` places each four bytes were seen and takes the longest
    match, one byte later if that is longer still (the first packer took the
    last place only: the same format, a third larger)."""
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

    def best(i):
        bl, bo = 0, 0
        for cand in reversed(table.get(src[i:i + 4], ())[-depth:]):
            if i - cand >= 65536:
                break
            m = 4
            while i + m < n and src[cand + m] == src[i + m]:
                m += 1
            if m > bl:
                bl, bo = m, i - cand
        return bl, bo

    def seen(i):
        table.setdefault(src[i:i + 4], []).append(i)

    while i < n - 4:
        bl, bo = best(i)
        if not bl:
            seen(i)
            i += 1
            continue
        seen(i)
        if i + 1 < n - 4 and best(i + 1)[0] > bl + 1:    # a longer one starts a byte on: a literal first
            i += 1
            continue
        emit(anchor, i, bl, bo)
        for j in range(i + 1, min(i + bl, n - 4)):
            seen(j)
        i += bl
        anchor = i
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
def cover_layer(plate, table, flips, moon):
    """THE COVER LAYER (sim/ffcover.py, art/eh-cover-vga.png): what a ball on the floor is drawn
    UNDER, a bit a pixel of the plate. The page reads the file the engine's packer reads - it
    makes no layer of its own - and this holds the file to the plate the page embeds.

    The page leaves the picture as it is where a floor ball's pixel falls on a cover bit, and
    by then the picture is the plate with the props, the moon and the flippers on it. So no
    flipper pose and no place of the moon may lie on a cover bit (asserted): what stays there
    is always the table."""
    import ffcover
    cov, rec = ffcover.load("vga")
    assert rec["plate_md5"] == ffcover.md5(plate), "art/eh-cover-vga.png is not this plate's: run ehart.py (or sim/ffcover.py)"

    def line(y):
        return (((y >> 2) * 54613) >> 16) >> 6

    def on(sp, x, y):
        raw = np.frombuffer(unpack(base64.b64decode(sp["px"]["z"]), sp["px"]["n"]), np.uint8).reshape(sp["h"], sp["w"])
        x0, y0 = x + sp["dx"], y + sp["dy"]
        return int((cov[y0:y0 + sp["h"], x0:x0 + sp["w"]] & (raw != TRANSPARENT)).sum())

    n = sum(on(sp, f["px"] >> 8, line(f["py"])) for f, poses in zip(table["flippers"], flips) for sp in poses)
    n += sum(on(moon, mp[0] >> 8, line(mp[1])) for mp in table["moon"]["pos"])
    assert n == 0, "%d cover pixels lie under a flipper's pose or the moon" % n
    return np.packbits(cov, axis=1)


def sprite_crop(idx, mask, cx, cy, reach):
    """A sprite out of a full-table render: the box of `mask` near (cx, cy)."""
    x0, x1 = max(0, int(cx - reach)), min(W, int(cx + reach))
    y0, y1 = max(0, int(cy - reach)), min(H, int(cy + reach))
    m = mask[y0:y1, x0:x1]
    ys, xs = np.nonzero(m)
    a, b, c, d = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    px = np.where(m[c:d, a:b], idx[y0 + c:y0 + d, x0 + a:x0 + b], TRANSPARENT).astype(np.uint8)
    return dict(dx=int(x0 + a - int(cx)), dy=int(y0 + c - int(cy)), w=int(b - a), h=int(d - c), px=blob(px))


def pieces(px):
    """How many separate shapes a sprite's opaque pixels make (touching counts, corners too)."""
    m = px != TRANSPARENT
    seen = np.zeros(m.shape, bool)
    n = 0
    for y0, x0 in zip(*np.nonzero(m)):
        if seen[y0, x0]:
            continue
        n += 1
        stack = [(y0, x0)]
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < m.shape[0] and 0 <= xx < m.shape[1] and m[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        stack.append((yy, xx))
    return n


def flipper_sprites(L, table, K):
    """Each flipper in NPOSE poses from rest to up, and the moon, by ehart.sprites().
    ONE FLIPPER A RENDER: with all three painted together, a pose's box could
    take in the tip of the flipper opposite (the lower pair's tips are 26
    pixels apart), and that sliver of red was then drawn beside the flipper
    whenever the other one was in a different pose."""
    out = [[] for _ in table["flippers"]]
    moon = None
    for i, f in enumerate(table["flippers"]):
        ln = f["len"] / 256.0
        px, py = f["px"] / 256.0, f["py"] / 256.0
        for k in range(NPOSE):
            a = (f["rest"] + f["dir"] * K["SWING"][i] * k / (NPOSE - 1.0)) * 2 * math.pi / 1024
            V = dict(L)
            V["flippers"] = []
            V["upper_flipper"] = ((px, py / ASPECT), (px + ln * math.cos(a), (py + ln * math.sin(a)) / ASPECT))
            rgb = np.zeros((ehart.MH, ehart.MW, 3), np.float32)
            lab = np.zeros((H, W), np.uint8)
            alpha = ehart.sprites(V, rgb, lab)
            mask = alpha.reshape(H, ehart.S, W, ehart.S).mean((1, 3)) > 0.4
            idx = ehart.quantise(ehart.reduce2(rgb))
            sp = sprite_crop(idx, mask, px, py / ASPECT, ln + 12)
            raw = np.frombuffer(unpack(base64.b64decode(sp["px"]["z"]), sp["px"]["n"]), np.uint8).reshape(sp["h"], sp["w"])
            assert pieces(raw) == 1, "flipper %d pose %d has a detached fragment (%d pieces)" % (i, k, pieces(raw))
            out[i].append(sp)
            if moon is None:
                hc = ehart.T(L["hole"])
                t = math.radians(250)
                mx = hc[0] + L["moon_orbit_r"] * math.cos(t)
                my = (hc[1] + L["moon_orbit_r"] * math.sin(t)) / ASPECT
                moon = sprite_crop(idx, mask, mx, my, 14)
    return out, moon


def lamp_rules(lamps):
    """Each lamp's `light` rule from art/props/props.json, in the page's lamp order."""
    d = os.path.join(os.path.dirname(HERE), "art", "props")
    by = {r["state"]: r["light"] for r in json.load(open(os.path.join(d, "props.json")))["props"] if r["vga"] == "palette"}
    return [by[lm["name"]] for lm in lamps]


def page_props():
    """The pixel props the page draws, from art/props (sim/props.py): the same records and the same
    VGA strips the engine packs. Lamps stay palette; the moon stays the page's sprite."""
    from PIL import Image
    d = os.path.join(os.path.dirname(HERE), "art", "props")
    out = []
    for r in json.load(open(os.path.join(d, "props.json")))["props"]:
        if r["vga"] != "poses" or r["kind"] == "moon":
            continue
        px = np.array(Image.open(os.path.join(d, r["id"] + "-vga.png")), np.uint8)
        assert px.shape == (r["h"], r["w"] * len(r["poses"])), (r["id"], px.shape)
        out.append(dict(id=r["id"], kind=r["kind"], x=r["x"], y=r["y"], w=r["w"], h=r["h"], poses=r["poses"],
                        events=r.get("events", []), state=r.get("state", ""), light=r.get("light"),
                        ball_dy=r.get("ball_dy"), px=blob(px.tobytes())))
    return out


# THE CLIPS (../clips/, clips/ffclips.py): the seven, in the order of their importance when two are
# asked for in one step (sim/CLIPS-RULE.md). A dot is 0-3; the page gets four dots a byte, first dot
# in the low bits, every frame whole, through the same packer as the art - a frame is 384 bytes, so
# the packer's matches reach back into the frame before and it is a delta coder without being told.
CLIPS = ["singular", "jackpot", "lock", "blackhol", "wormhole", "launch", "tilt"]


def page_clips():
    d = os.path.join(os.path.dirname(HERE), "clips")
    out = []
    for name in CLIPS:
        with open(os.path.join(d, name + ".json")) as f:
            m = json.load(f)
        assert (m["w"], m["h"], m["levels"], m["fps"]) == (64, 24, 4, 12), m
        raw = np.fromfile(os.path.join(d, name + ".raw"), np.uint8).reshape(m["frames"], 24, 64)
        assert raw.max() <= 3
        b2 = np.zeros((m["frames"], 24, 16), np.uint8)
        for k in range(4):
            b2 |= raw[:, :, k::4] << (2 * k)
        out.append(dict(name=name, frames=m["frames"], fps=m["fps"], px=blob(b2)))
    return out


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
    plate = P["plate"]
    flips, moon = flipper_sprites(L, tjson, K)
    cover = cover_layer(plate, tjson, flips, moon)
    lamps = [dict(name=str(n), group=str(g), core=int(c), halo=int(h), on=list(on), off=list(off),
                  halo_on=list(hon), halo_off=list(hoff)) for n, g, c, h, on, off, hon, hoff in P["lamps"]]
    cycles = [dict(name=str(n), start=int(a), len=int(ln), turn=int(t)) for n, a, ln, t in P["cycles"]]
    data = dict(
        table=tjson,
        blobs={k: blob(raw[o:o + n]) for k, (o, n) in tjson["blobs"].items()},
        K=K, K70=ffsim.build_constants(70), TAB=ffsim.tables(), props=page_props(), lampRules=lamp_rules(lamps),
        plate=blob(plate), pal=[[int(v) for v in c] for c in P["pal"]],
        cover=blob(cover), lamps=lamps, cycles=cycles,
        flippers=flips, moon=moon, ball=ball_data(),
        font3=ehart.F3, font5=ehart.F5, led0=int(ehart.LED0), clips=page_clips(),
    )
    # ATTRACT AND HELP (sim/ATTRACT.md, sim/HELP.md): each as the chunk the engine is to get, with the
    # written-out attract.json and help.json held to what their generators say now
    for mod, name in ((ffattract, "attract.json"), (ffhelp, "help.json")):
        with open(os.path.join(HERE, name)) as f:
            assert f.read() == (mod.text if mod is ffattract else mod.text_out)(mod.make()), "%s is stale: run %s" % (name, mod.__name__ + ".py")
    data["attract"] = ffattract.page_data()
    data["help"] = ffhelp.page_data()
    assert data["attract"]["names"] == [lm["name"] for lm in lamps], "attract.json numbers the lamps another way"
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
  #obj { color: #8ae6ff; min-height: 2.8em; font-weight: bold; margin-top: 4px; }
  #log { color: #b8c0d8; white-space: pre; min-height: 5.6em; font-size: 12px; border-top: 1px solid #2a3350;
         margin-top: 4px; padding-top: 4px; }
  #shot { position: relative; }
  #toast { position: absolute; left: 0; right: 0; top: 6px; text-align: center; display: none; pointer-events: none;
           font: bold 15px monospace; color: #ffd070; text-shadow: 0 0 4px #000, 0 0 2px #000, 1px 1px 0 #000; }
  #settings { border: 1px solid #2a3350; padding: 6px 8px; margin: 8px 0; font-size: 12px; }
  #settings td { padding: 2px 10px 2px 0; }
  #settings td:first-child { color: #7d86a0; white-space: nowrap; }
  #settings b { color: #ffd070; font-size: 13px; }
  #settings span { color: #9aa3bd; }
  #settings .cams { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
  #settings .cams span { border: 1px solid #2a3350; border-radius: 3px; padding: 1px 6px; color: #7d86a0; cursor: pointer; }
  #settings .cams span.on { border-color: #ffd070; color: #ffd070; }
  #dbg { color: #7d86a0; white-space: pre; min-height: 2.8em; font-size: 12px; }
  #msg { color: #ffd070; min-height: 2.8em; }
  kbd { border: 1px solid #44507a; border-radius: 3px; padding: 0 4px; color: #e8ecf8; background: #151a2c; }
  table { border-collapse: collapse; }
  td { padding: 1px 8px 1px 0; vertical-align: top; }
  #pad { display: flex; gap: 8px; margin: 8px 0; user-select: none; -webkit-user-select: none; }
  #pad div { flex: 1; text-align: center; padding: 18px 0; border: 1px solid #44507a; border-radius: 6px;
             background: #151a2c; color: #e8ecf8; touch-action: none; }
  #pad div.on { background: #33407a; }
  #toggles { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; }
  #toggles button { font: 12px monospace; color: #e8ecf8; background: #151a2c; border: 1px solid #44507a;
                    border-radius: 4px; padding: 5px 8px; }
  #screen:focus { outline: 1px solid #44507a; }
  .note { color: #7d86a0; font-size: 12px; }
</style>
</head>
<body>
<div id="wrap">
  <div>
    <div id="shot"><canvas id="screen" width="320" height="200"></canvas><div id="toast"></div></div>
    <div id="settings"></div>
    <div id="pad">
      <div data-k="1">LEFT<br>flipper</div>
      <div data-k="4">PLUNGER<br>hold, let go</div>
      <div data-k="2">RIGHT<br>flippers</div>
    </div>
    <div id="toggles">
      <button data-t="KeyP">pause</button>
      <button data-t="KeyR">restart</button>
      <button data-t="KeyB">draw rate</button>
      <button data-t="KeyC">collision map</button>
      <button data-t="KeyL">free look</button>
      <button data-t="KeyI">debug line</button>
      <button data-t="KeyK">camera: next</button>
      <button data-t="KeyH">help</button>
      <button data-t="KeyT">physics 140 / 70 steps a second</button>
    </div>
  </div>
  <div id="side">
    <div id="hud">
      <div id="score">0</div>
      <div><b>BALL</b> <span id="ball">1</span> of 3 &nbsp; <b>LOCKS</b> <span id="locks">0</span> &nbsp; <b>BONUS</b> x<span id="mult">1</span></div>
      <div id="obj"></div>
      <div id="msg"></div>
      <div id="log"></div>
      <div id="dbg"></div>
    </div>
    <table>
      <tr><td><kbd>Z</kbd> <kbd>Left Shift</kbd></td><td>left flipper</td></tr>
      <tr><td><kbd>/</kbd> <kbd>M</kbd> <kbd>Right Shift</kbd></td><td>right flipper and the upper flipper</td></tr>
      <tr><td><kbd>Space</kbd> <kbd>Down</kbd></td><td>plunger: hold and let go. Four notches: the right, the middle and the left top lane, then the left orbit - the display by the flippers shows where a pull is aimed. How far into a notch the pull is picks one of four ways there</td></tr>
      <tr><td><kbd>Left</kbd> <kbd>Right</kbd> <kbd>Up</kbd><br><kbd>A</kbd> <kbd>D</kbd> <kbd>W</kbd></td><td>nudge left, right, up (too many tilts)</td></tr>
      <tr><td><kbd>Enter</kbd> <kbd>Space</kbd></td><td>start a game (the page opens in attract mode, and goes back to it)</td></tr>
      <tr><td><kbd>H</kbd></td><td>help: the table, page by page (<kbd>Left</kbd> <kbd>Right</kbd> or the flipper keys turn it, <kbd>H</kbd> or <kbd>Esc</kbd> shuts it)</td></tr>
      <tr><td><kbd>P</kbd></td><td>pause</td></tr>
      <tr><td><kbd>R</kbd></td><td>restart</td></tr>
      <tr><td><kbd>K</kbd> or <kbd>1</kbd>-<kbd>5</kbd></td><td>the camera: next, or by its number</td></tr>
      <tr><td><kbd>T</kbd></td><td>physics at 140 or 70 steps a second (a trial)</td></tr>
      <tr><td><kbd>B</kbd></td><td>draw on every refresh, or every other one</td></tr>
      <tr><td><kbd>C</kbd></td><td>show the collision map</td></tr>
      <tr><td><kbd>L</kbd></td><td>free look (Up / Down move the view)</td></tr>
      <tr><td><kbd>I</kbd></td><td>the debug line</td></tr>
    </table>
    <p class="note"><b>The line in blue is what to shoot now</b>, and its lamp on the table blinks. The ramp
    (the violet track, from the left flipper) opens the hole; the hole then starts a mode for 20 seconds.
    Spelling HORIZON (the yellow targets, from the upper right flipper) lights a lock; the hole then locks
    a probe; three locks are the Singularity. The three top lanes raise the end-of-ball bonus; the flippers
    move their lights. sim/RULES.md has all of it.</p>
    <p class="note">The displays on the table play a clip when the table holds the ball - the hole, a wormhole, a
    lock - and when a ball is served; if neither display is whole on the screen the view moves just far enough
    to show one (sim/CLIPS-RULE.md).</p>
    <p class="note">The physics is the integer model the 8088 assembly will be written to, at 140 steps a
    second. <kbd>B</kbd> is an approximation: the game will show 35 frames a second, with the option of the
    ball at 70; a browser shows its own refresh rate (usually 60), or half of it.</p>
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
    extra = ""
    for name in ("ffattract.js", "ffhelp.js"):       # ahead of ffui.js in the one script: it calls them (AT/HP)
        with open(os.path.join(HERE, name)) as f:
            extra += f.read() + "\n"
    ui = extra + ui
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = PAGE.replace("__DATA__", js).replace("__ENGINE__", engine).replace("__UI__", ui)
    path = os.path.join(HERE, "flipper.html")
    with open(path, "w") as f:
        f.write(html)
    sizes = dict(plate=len(data["plate"]["z"]), maps=sum(len(v["z"]) for v in data["blobs"].values()),
                 ball=len(data["ball"]["frames"]["z"]) + len(data["ball"]["blur"]["z"]),
                 flippers=sum(len(p["px"]["z"]) for fl in data["flippers"] for p in fl),
                 cover=len(data["cover"]["z"]), clips=sum(len(c["px"]["z"]) for c in data["clips"]),
                 attract=len(json.dumps(data["attract"], separators=(",", ":"))),
                 help=len(json.dumps(data["help"], separators=(",", ":"))))
    print("flipper.html %d bytes (data %d: %s; engine %d; page script %d, %d of it attract and help)" % (
        os.path.getsize(path), len(js), ", ".join("%s %d" % kv for kv in sizes.items()), len(engine), len(ui), len(extra)))


if __name__ == "__main__":
    main()
