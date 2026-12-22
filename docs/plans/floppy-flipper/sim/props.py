#!/usr/bin/env python3
"""Everything on the table that moves or lights, as records and pixel poses.

    python3 props.py        writes ../art/props/: props.json, <id>-vga.png, <id>-cga.png,
                            <id>-herc.png, CONTACT*.png, PROPS.md

A POSE is the plate with the prop in that pose over the prop's box (x and w
multiples of 8 world pixels, 16 on Hercules), so one copy erases and draws.
The plate, its palette and the two reductions come from ehart's own code:
this file changes pixels of the VGA index plate inside each box and runs
ehart.cga() and ehart.hercules() over the changed plate, so outside a prop
every pose equals the card's plate exactly. A LAMP is palette on VGA (its
two indices, core and halo) and an off/on pair of poses on the other cards."""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ehart  # noqa: E402
from ehlayout import ASPECT, H, LAYOUTS, W  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "art", "props")
HY = ehart.HERC_LINES / float(H)
NPOSE = 5

# HOW A LAMP IS LIT, as data. `light` = [rule, ...] the engine can carry in a few bytes:
#   ["steady", TEST]                 on while TEST holds
#   ["blink", RATE, TEST, ELSE]      blinking while TEST holds (RATE "slow" = 1.5 Hz: 12 frames on, 12 off;
#                                    "fast" = 3 Hz: 6 on, 6 off); otherwise as ELSE (a TEST, or null = off)
#   ["flash", FRAMES, EVENT, ARG]    on for FRAMES displayed frames after the event with that argument
# A TEST is [state word of ffsim.Sim, op, value]: op is "ge", "eq", "bit" (value = bit number), "nz", "z".
def lamp_light(name):
    n = int("".join(c for c in name if c.isdigit()) or 0)
    modes = ["time dilation", "gravity shift", "lights out", "hawking radiation", "spaghettification"]
    if name.startswith("top lane"):
        return ["blink", "fast", ["skill_lane_wanted", "eq", n - 1], ["lanes", "bit", n - 1]]
    if name.startswith("bumper"):
        return ["flash", 5, "EV_BUMPER", n - 1]
    if name.startswith("stand-up"):
        return ["flash", 8, "EV_STANDUP", n - 1]
    if name.startswith("HORIZON") or name.upper().startswith("DROP"):
        return ["steady", ["drops", "bit", max(n - 1, 0)]]
    if name.endswith("orbit arrow"):
        return ["blink", "fast", ["mode", "eq", 3], None]
    if name == "ramp arrow":
        return ["blink", "fast", ["hole_lit", "z", 0], None]
    if name.endswith("spinner lamp"):
        return ["steady", ["spin_v[%d]" % (0 if name.startswith("left") else 1), "nz", 0]]
    if name.startswith("lock"):
        return ["blink", "slow", ["locks_next_lit", "eq", n], ["locks", "ge", n]]
    if name.startswith("wormhole"):
        return ["flash", 12, "EV_WORM", 0 if " A " in name else 1]
    if name.startswith("mode:"):
        m = modes.index(name[6:]) + 1
        return ["blink", "slow", ["next_mode_open", "eq", m], ["mode", "eq", m]]
    if name.startswith("bonus"):
        return ["steady", ["mult", "ge", n]]
    if name.endswith("inlane"):
        return ["flash", 12, "EV_INLANE", 0 if name.startswith("left") else 1]
    if name.endswith("outlane"):
        return ["flash", 20, "EV_OUTLANE", 0 if name.startswith("left") else 1]
    if name == "kickback":
        return ["steady", ["kickback", "nz", 0]]
    if name == "shoot again":
        return ["blink", "fast", ["save_t", "nz", 0], None]
    if name == "jackpot":
        return ["blink", "fast", ["lock_lit", "nz", 0], ["hole_lit", "nz", 0]]
    return ["steady", [name, "nz", 0]]


DERIVED = dict(skill_lane_wanted="skill_lane while skill_t > 0, else -1",
               locks_next_lit="locks + 1 while lock_lit, else 0",
               next_mode_open="next_mode while hole_lit, else 0")
GROUPS = {
    "stand-up lamps": dict(kind="standup", cls="FAST"), "wormhole lamps": dict(kind="wormhole", cls="FAST"),
    "bumper flashes": dict(kind="bumper-lamp", cls="FAST"),
}


def box8(x0, y0, x1, y1):
    x0, x1 = max(0, int(x0) // 8 * 8), min(W, -(-int(math.ceil(x1)) // 8) * 8)
    return x0, max(0, int(y0)), x1, min(H, int(math.ceil(y1)))


def bulge(P, src, a, b, n, amp, half=3.5):
    """Move the strip of art along a-b (world pixels, lines) out along n by amp * sin(pi t)."""
    ax, ay, bx, by = a[0], a[1] * ASPECT, b[0], b[1] * ASPECT
    ln = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / ln, (by - ay) / ln
    x0, y0, x1, y1 = box8(min(a[0], b[0]) - 8, min(a[1], b[1]) - 7, max(a[0], b[0]) + 8, max(a[1], b[1]) + 7)
    for y in range(y0, y1):
        for x in range(x0, x1):
            px, py = x + 0.5 - ax, (y + 0.5) * ASPECT - ay
            t = (px * ux + py * uy) / ln
            if 0 < t < 1:
                off = amp * math.sin(math.pi * t)
                d = px * n[0] + py * n[1]
                if -half <= d <= half + off:
                    sx, sy = int(x + 0.5 - n[0] * off), int((y + 0.5) - n[1] * off / ASPECT)
                    if 0 <= sx < W and 0 <= sy < H:
                        P[y, x] = src[sy, sx]


def main():
    L = LAYOUTS["glass"]
    cv = ehart.build(L)
    pal = ehart.palette(cv)
    rgb, plate = ehart.finish(L, cv, pal, False, False)
    S = rgb.shape[0] // H
    lum = pal[:, 0] * 0.299 + pal[:, 1] * 0.587 + pal[:, 2] * 0.114
    table = json.load(open(os.path.join(HERE, "eh.table.json")))
    plates = [plate.copy() for _ in range(NPOSE)]
    props = []

    def bright(box, lo=False):
        v = plate[box[1]:box[3], box[0]:box[2]]
        v = v[v < ehart.N_TABLE]
        return int(v[np.argmin(lum[v]) if lo else np.argmax(lum[v])])

    def add(pid, kind, box, poses, cls, **kw):
        r = dict(id=pid, kind=kind, x=box[0], y=box[1], w=box[2] - box[0], h=box[3] - box[1], poses=poses)
        r["class"] = cls
        r.update(kw)
        props.append(r)
        return r

    # ---- slingshots: the band bulges out on a kick
    cxm = (L["playfield"][0] + L["playfield"][2]) / 2.0
    for k, tri in enumerate(L["slings"]):
        a, b = tri[0], tri[2]
        gx, gy = sum(p[0] for p in tri) / 3.0, sum(p[1] for p in tri) / 3.0
        nx, ny = -(b[1] - a[1]) * ASPECT, (b[0] - a[0])
        nl = math.hypot(nx, ny)
        nx, ny = nx / nl, ny / nl
        if nx * ((a[0] + b[0]) / 2 - gx) + ny * ((a[1] + b[1]) / 2 - gy) * ASPECT < 0:
            nx, ny = -nx, -ny
        # only the middle half of the face is redrawn: the whole triangle is 40 x 52 pixels, and a
        # diagonal's box cannot be tight
        a2 = (a[0] + (b[0] - a[0]) * 0.22, a[1] + (b[1] - a[1]) * 0.22)
        b2 = (a[0] + (b[0] - a[0]) * 0.78, a[1] + (b[1] - a[1]) * 0.78)
        bulge(plates[1], plate, a2, b2, (nx, ny), 3.5)
        hi_s = int(np.argmax(lum[:ehart.N_TABLE]))
        for y in range(int(gy) - 9, int(gy) + 10):        # the starburst, alight (it reads on every card)
            for x in range(int(gx) - 10, int(gx) + 11):
                rr = math.hypot(x + 0.5 - gx, ((y + 0.5) - gy) * ASPECT)
                ray = abs(((math.atan2(((y + 0.5) - gy) * ASPECT, x + 0.5 - gx) + math.pi / 8) % (math.pi / 4)) - math.pi / 8) * rr
                if rr < 3.6 or (ray < 0.9 and rr < 9.5):
                    plates[1][y, x] = hi_s
        box = box8(min(a2[0], b2[0], gx - 10) - 1, min(a2[1], gy - 9) - 1, max(a2[0], b2[0], gx + 10) + 4, max(b2[1], gy + 9) + 2)
        add("sling%d" % k, "sling", box, ["rest", "kick"], "FAST", vga="poses",
            events=[dict(ev="EV_SLING", arg=k, play=["kick", "rest"], frames=[4])],
            note="the starburst inside rides the bumper-gradient cycle on VGA (palette, free)")
    # ---- bumpers: the cap and a ring light when struck
    R = float(L["bumper_r"])
    hi = max((bright(box8(bc[0] - R, bc[1] - R / ASPECT, bc[0] + R, bc[1] + R / ASPECT)) for bc in L["bumpers"]),
             key=lambda i_: lum[i_])
    for k, bc in enumerate(L["bumpers"]):
        box = box8(bc[0] - R - 1, bc[1] - (R + 1) / ASPECT, bc[0] + R + 1, bc[1] + (R + 1) / ASPECT)
        lo = bright(box, True)
        for y in range(box[1], box[3]):
            for x in range(box[0], box[2]):
                r = math.hypot(x + 0.5 - bc[0], ((y + 0.5) - bc[1]) * ASPECT)
                if r < R - 1.5:                           # the whole cap alight, one dark ring left in it
                    plates[1][y, x] = lo if R - 7.0 <= r < R - 5.5 else hi
        add("bumper%d" % k, "bumper", box, ["idle", "struck"], "FAST", vga="lamp",
            lamp="bumper_%d_flash" % (k + 1),
            events=[dict(ev="EV_BUMPER", arg=k, play=["struck", "idle"], frames=[5])])
    # ---- spinners: the vane turning, and a blur
    for k, (sx, sy) in enumerate(L["spinners"]):
        box = box8(sx - 10, sy - 4, sx + 10, sy + 5)
        hi, lo = bright(box), bright(box, True)
        box = box8(sx - 10, sy - 4, sx + 10, sy + 5)
        for pose in (1, 2, 3, 4):
            P = plates[pose]
            P[sy - 3:sy + 4, sx - 9:sx + 9] = lo                                      # the slot under the vane
            if pose == 1:                                                             # three-quarter, lit side
                P[sy - 2:sy + 2, sx - 8:sx + 8] = hi
            elif pose == 2:                                                           # edge on
                P[sy, sx - 8:sx + 8] = hi
            elif pose == 3:                                                           # three-quarter, the dark side
                P[sy - 2, sx - 8:sx + 8] = hi
                P[sy + 1, sx - 8:sx + 8] = hi
                P[sy - 1:sy + 1, sx - 8] = hi
                P[sy - 1:sy + 1, sx + 7] = hi
            else:
                for y in range(sy - 3, sy + 4):
                    P[y, sx - 8 + (y & 1):sx + 8:2] = hi                              # too fast to see
        add("spinner%d" % k, "spinner", box, ["face", "threeq", "edge", "back", "blur"], "FAST", vga="poses",
            state="spin_a[%d] * 4 / SPIN_UNIT: 0 face, 1 threeq, 2 edge, 3 back; blur while spin_v[%d] is over SPIN_UNIT / 8 a step" % (k, k))
    # ---- the plunger: pulled back as it charges
    pl = L["plunger"]
    rest = int(table["plunger"]["rest_y"] / 256.0 / ASPECT)
    box = box8(pl[0], rest + 6, pl[2], min(H, rest + 36))
    for pose, dy in ((1, 4), (2, 8)):
        P = plates[pose]
        P[box[1] + dy:box[3], box[0]:box[2]] = plate[box[1]:box[3] - dy, box[0]:box[2]]
        P[box[1]:box[1] + dy, box[0]:box[2]] = plate[box[1] - 1:box[1], box[0]:box[2]]
    add("plunger", "plunger", box, ["rest", "half", "full"], "FAST", vga="poses",
        state="charge * 3 / (PL_MAX + 1) while the ball is in the plunger lane; rest otherwise")
    # ---- the kickback: its chevron jumps and lights when it fires
    kx, ky = L["kickback"]
    box = box8(kx - 8, ky - 8, kx + 8, ky + 6)
    hi_k = bright(box)
    v = plate[box[1]:box[3], box[0]:box[2]]
    dark = lum[v] < (lum[v].min() + lum[v].max()) / 2.0
    P = plates[1]
    P[box[1]:box[3] - 3, box[0]:box[2]] = np.where(dark[3:], plate[box[1]:box[3] - 3, box[0]:box[2]], hi_k)
    add("kick", "kickback", box, ["armed", "fired"], "FAST", vga="poses",
        events=[dict(ev="EV_KICKBACK", arg="any", play=["fired", "armed"], frames=[6])])
    # ---- the hole: a ring of light round its mouth while a shot at it is worth something
    hx, hy = L["hole"]
    hr = float(L["hole_r"])
    box = box8(hx - hr - 3, hy - (hr + 3) / ASPECT, hx + hr + 3, hy + (hr + 3) / ASPECT)
    hi_h = int(np.argmax(lum[:ehart.N_TABLE]))
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            r = math.hypot(x + 0.5 - hx, ((y + 0.5) - hy) * ASPECT)
            if hr + 0.5 <= r < hr + 2.6:
                plates[1][y, x] = hi_h
    add("hole", "hole", box, ["shut", "open"], "SLOW", vga="poses",
        light=["blink", "slow", ["lock_lit", "nz", 0], ["hole_lit", "nz", 0]])
    # ---- the orbit feet's sprung wires: only the free end gives (the whole wire is 40 x 70 pixels)
    for side in (0, 1):
        arc = ehart.foot_arc(L, side)
        a, b = arc[-5], arc[-1]
        sg = 1 if side == 0 else -1
        ang = math.radians(L["orbit_feet"]["sweep"])
        n = (-sg * math.cos(ang), math.sin(ang))
        bulge(plates[1], plate, a, (b[0] + (b[0] - a[0]) * 0.6, b[1] + (b[1] - a[1]) * 0.6), n, 2.5, half=2.5)
        box = box8(min(a[0], b[0]) - 5, a[1] - 4, max(a[0], b[0]) + 6, b[1] + 6)
        add("scoop%d" % side, "scoop", box, ["rest", "sprung"], "AMBIENT", vga="none",
            state="sprung for 4 frames after the ball leaves region FOOT_%s going down" % "LR"[side])
    # ---- the moon: one sprite, at each of its places on the arc
    V = dict(L)
    V["flippers"] = []
    mrgb = np.zeros((ehart.MH, ehart.MW, 3), np.float32)
    alpha = ehart.sprites(V, mrgb, np.zeros((H, W), np.uint8))
    mmask = alpha.reshape(H, ehart.S, W, ehart.S).mean((1, 3)) > 0.4
    midx = ehart.quantise(ehart.reduce2(mrgb))
    hc = ehart.T(L["hole"])
    mx = hc[0] + L["moon_orbit_r"] * math.cos(math.radians(250))
    my = (hc[1] + L["moon_orbit_r"] * math.sin(math.radians(250))) / ASPECT
    ys, xs = np.nonzero(mmask & (np.abs(np.arange(W)[None, :] - mx) < 12) & (np.abs(np.arange(H)[:, None] - my) < 11))
    mpos = [(p[0] / 256.0, p[1] / 256.0 / ASPECT) for p in table["moon"]["pos"]]
    moons = []
    for k, (px, py) in enumerate(mpos):
        dx, dy = int(round(px - mx)), int(round(py - my))
        P = plates[1]
        P[ys + dy, xs + dx] = midx[ys, xs]
        plates[2][ys + dy, xs + dx] = int(np.argmax(lum[:ehart.N_TABLE]))      # struck: the whole disc white
        b = box8(xs.min() + dx, ys.min() + dy, xs.max() + dx + 1, ys.max() + dy + 1)
        moons.append(add("moon%d" % k, "moon", b, ["away", "here", "hit"], "SLOW", vga="sprite" if k else "poses",
                         state="here while the moon's position index is %d" % k,
                         events=[dict(ev="EV_MOON", arg="any", play=["hit", "here"], frames=[3])],
                         centre=[round(px, 1), round(py, 1)]))
    # ---- lamps: palette on VGA, off / on poses on the other cards
    lamps = []
    for lm in cv.lamps:
        ys, xs = np.nonzero((plate == lm["core"]) | (plate == lm["halo"]))
        if not len(ys):
            continue
        b = box8(xs.min() - 1, ys.min() - 1, xs.max() + 2, ys.max() + 2)
        g = GROUPS.get(lm["group"], dict(kind="lamp", cls="SLOW"))
        nm = lm["name"]
        kind, cls = g["kind"], g["cls"]
        if nm.upper().startswith("HORIZON") or "drop" in lm["group"]:
            kind, cls = "drop", "MUST"
        pid = "".join(c if c.isalnum() else "_" for c in nm.lower())
        r = add(pid, kind, b, ["off", "on"], cls, vga="palette", state=nm, group=lm["group"],
                indices=dict(core=int(lm["core"]), halo=int(lm["halo"])),
                rgb=dict(off=[int(round(v)) for v in lm["off"]], on=[int(round(v)) for v in lm["on"]],
                         halo_off=[int(round(v)) for v in lm["halo_off"]], halo_on=[int(round(v)) for v in lm["halo_on"]],
                         dim=[int(round((a_ + b_) / 2)) for a_, b_ in zip(lm["off"], lm["on"])]))
        r["light"] = lamp_light(nm)
        lamps.append(r)

    # ---- the cards' pictures of every pose
    def master(P):
        m = rgb.copy()
        ch = np.repeat(np.repeat(P != plate, S, 0), S, 1)
        m[ch] = np.repeat(np.repeat(pal[P].astype(np.float32), S, 0), S, 1)[ch]
        return m

    cga = [ehart.cga(cv, pal, P, leds=False) for P in plates]
    herc = [ehart.hercules(cv, master(P), P, leds=False).astype(np.uint8) for P in plates]
    keep = [lm["lit"] for lm in cv.lamps]
    lcga, lherc = [], []
    for on in (False, True):
        for lm in cv.lamps:
            lm["lit"] = on
        p2 = ehart.palette(cv, lit=lambda lm_: on)
        lcga.append(ehart.cga(cv, p2, plate, leds=False))
        lherc.append(ehart.hercules(cv, rgb, plate, leds=False).astype(np.uint8))
    for lm, k_ in zip(cv.lamps, keep):
        lm["lit"] = k_
    cpal = Image.open(os.path.join(OUT, "..", "eh-cga-plate.png")).getpalette()[:12]
    same = np.array_equal(cga[0], np.array(Image.open(os.path.join(OUT, "..", "eh-cga-plate.png"))))
    hsame = np.array_equal(herc[0], np.array(Image.open(os.path.join(OUT, "..", "eh-herc-plate.png"))))

    def save(arr, palette, path):
        im = Image.fromarray(arr.astype(np.uint8), "P")
        im.putpalette(list(palette) + [0] * (768 - len(palette)))
        im.save(path, optimize=True)
        return im

    sheets = dict(vga=[], cga=[], herc=[])
    tot = dict(vga=0, cga=0, herc=0, vga_poses=0, poses=0)
    for r in props:
        x0, y0, x1, y1 = r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]
        hy0, hy1 = int(math.floor(y0 * HY)), int(math.ceil(y1 * HY))
        r["herc"] = dict(x=2 * x0, y=hy0, w=2 * r["w"], h=hy1 - hy0)
        n = len(r["poses"])
        if r["vga"] == "palette":
            cs, hs = [c[y0:y1, x0:x1] for c in lcga], [h_[hy0:hy1, 2 * x0:2 * x1] for h_ in lherc]
            vs = None
        else:
            src = list(range(n))
            vs = [plates[i][y0:y1, x0:x1] for i in src]
            cs = [cga[i][y0:y1, x0:x1] for i in src]
            hs = [herc[i][hy0:hy1, 2 * x0:2 * x1] for i in src]
            save(np.hstack(vs), pal.flatten().tolist(), os.path.join(OUT, r["id"] + "-vga.png"))
            if r["vga"] != "poses":                       # one moon sprite at 8 places; a bumper is its lamp
                n = 0                                     # on VGA; a scoop end is not drawn there
            tot["vga"] += n * r["w"] * r["h"]
            tot["vga_poses"] += n
        save(np.hstack(cs), cpal, os.path.join(OUT, r["id"] + "-cga.png"))
        save(np.hstack(hs), [0, 0, 0, 255, 255, 255], os.path.join(OUT, r["id"] + "-herc.png"))
        n2 = len(r["poses"])
        r["bytes"] = dict(vga=0 if vs is None else n * r["w"] * r["h"], cga=n2 * r["w"] // 4 * r["h"],
                          herc=n2 * r["w"] // 4 * (hy1 - hy0))
        tot["cga"] += r["bytes"]["cga"]
        tot["herc"] += r["bytes"]["herc"]
        tot["poses"] += n
        sheets["vga"].append((r, None if vs is None else (np.hstack(vs), pal.flatten().tolist(), 3, 3.6)))
        sheets["cga"].append((r, (np.hstack(cs), cpal, 3, 3.6)))
        sheets["herc"].append((r, (np.hstack(hs), [0, 0, 0, 255, 255, 255], 1.5, 1.154)))
    json.dump(dict(note="see sim/props.py; boxes in world pixels (320 x 600); herc boxes in 640 x 936",
                   light_rules="steady TEST | blink RATE TEST ELSE (slow: 12 frames on, 12 off; fast: 6 and 6) | "
                               "flash FRAMES EVENT ARG; TEST = [state word, ge|eq|bit|nz|z, value]",
                   derived_states=DERIVED,
                   frame_rate=35, palette_indices=2 * len(lamps), props=props),
              open(os.path.join(OUT, "props.json"), "w"), indent=1)
    for card, name in (("vga", "CONTACT.png"), ("cga", "CONTACT-cga.png"), ("herc", "CONTACT-herc.png")):
        rows = [(r, s) for r, s in sheets[card] if s is not None]
        cw, per = 400, (len(rows) + 2) // 3
        sheet = Image.new("RGB", (cw * 3, 60), (24, 26, 40))
        tiles, yy, col, hmax = [], 4, 0, 0
        for i, (r, (arr, pl_, fx, fy)) in enumerate(rows):
            if i and i % per == 0:
                hmax, yy, col = max(hmax, yy), 4, col + 1
            im = save(arr, pl_, os.path.join(OUT, ".tmp.png")).convert("RGB")
            im = im.resize((max(1, int(im.size[0] * fx)), max(1, int(im.size[1] * fy))), Image.NEAREST)
            if im.size[0] > cw - 8:
                im = im.resize((cw - 8, int(im.size[1] * (cw - 8) / float(im.size[0]))), Image.NEAREST)
            tiles.append((col * cw + 4, yy, im, "%s  %dx%d  %s" % (r["id"], r["w"], r["h"], "/".join(r["poses"]))))
            yy += im.size[1] + 16
        hmax = max(hmax, yy)
        sheet = Image.new("RGB", (cw * 3, hmax + 4), (24, 26, 40))
        d = ImageDraw.Draw(sheet)
        for x, y, im, text in tiles:
            d.text((x, y), text[:62], fill=(210, 214, 235))
            sheet.paste(im, (x, y + 12))
        sheet.save(os.path.join(OUT, name))
    os.remove(os.path.join(OUT, ".tmp.png"))
    o = ["# Event Horizon: the props\n",
         "Written by `sim/props.py` from ehart's plate; do not edit. `props.json` is the data, this is a reading of it.\n",
         "A pose is the plate with the prop in that pose over its box, so a copy erases and draws. "
         "Lamps are palette on VGA (two indices each: core, halo) and an off/on pair of poses on CGA and Hercules.\n",
         "| id | kind | class | box (w x h) | poses | VGA | bytes VGA / CGA / Hercules |", "|---|---|---|---|---|---|---|"]
    for r in props:
        o.append("| %s | %s | %s | %d x %d | %s | %s | %d / %d / %d |" % (
            r["id"], r["kind"], r["class"], r["w"], r["h"], ", ".join(r["poses"]),
            "indices %d, %d" % (r["indices"]["core"], r["indices"]["halo"]) if r["vga"] == "palette" else r["vga"],
            r["bytes"]["vga"], r["bytes"]["cga"], r["bytes"]["herc"]))
    o.append("\n**Totals**: %d props, %d of them lamps; %d palette indices (the lamps' own, already in PALETTE.md - "
             "no new index); %d pixel poses on VGA in %d bytes; %d poses on CGA in %d bytes; on Hercules %d bytes.\n" % (
                 len(props), len(lamps), 2 * len(lamps), tot["vga_poses"], tot["vga"], tot["poses"], tot["cga"], tot["herc"]))
    o.append("## Not a pixel prop, and why\n")
    o.append("- **The arch gate** and the whole of each orbit foot's wire: 86 units of wire is a 40 x 70 box. Only each "
             "foot's free end is a prop (`scoop0/1`, AMBIENT, the first to drop).")
    o.append("- **The hole opening, a lit lock, a wormhole's capture, the kickback firing, the HORIZON targets, the "
             "stand-ups, every arrow**: these are lamps. Palette on VGA, an off/on pair here.")
    o.append("- **The slingshots' and bumpers' glow** between hits: the bumper-gradient cycle (palette) on VGA; "
             "nothing on the other cards.")
    o.append("- **The moon** is one sprite on VGA (`moon0-vga.png`, pose `here`), drawn at the eight `centre`s; the "
             "other cards get a pose pair a position.\n")
    o.append("- **Bumpers on VGA** are their flash lamps (`vga: lamp`); the pose pair is for CGA and Hercules. "
             "**Scoop ends** are not drawn on VGA (`vga: none`).\n")
    o.append("VGA if a prop's first pose is taken from the plate instead of stored: %d bytes.\n" %
             sum(r["bytes"]["vga"] * (len(r["poses"]) - 1) // len(r["poses"]) for r in props if r["vga"] == "poses"))
    o.append("The CGA pose 0 of every pixel prop equals `eh-cga-plate.png`: %s; Hercules against `eh-herc-plate.png`: %s.\n" % (same, hsame))
    open(os.path.join(OUT, "PROPS.md"), "w").write("\n".join(o) + "\n")
    print("%d props (%d lamps); VGA %d poses %d bytes; CGA %d bytes; Hercules %d bytes; plates match: cga %s herc %s" % (
        len(props), len(lamps), tot["vga_poses"], tot["vga"], tot["cga"], tot["herc"], same, hsame))


if __name__ == "__main__":
    main()
