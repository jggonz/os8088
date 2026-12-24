#!/usr/bin/env python3
"""Build a Floppy Flipper table file (docs/FLIPPER-SPEC.md section 6).

    python3 tools/fftable.py -o build/EVENTHZN.FFT [--report]

Deterministic, host only, no network. It READS the table's working files
under docs/plans/floppy-flipper/ (another hand owns them; nothing there is
written): the three pictures in art/, the layout in ehlayout.py and the ball
study's renderer in ball/ffball.py. Every number shared with the guest comes
out of apps/flipper/ffabi.inc - this file holds no copy of a layout.

The file is a HEAD (header, directory and the small chunks, one read) and
then each card's large chunks, contiguous, each a stream of tools/ffpack.py's
(FLIPPER-SPEC 117). A machine reads the head and its own
card's chunks and nothing else.

Importable: tests/flipper/ffe1.py uses art(), ball_pixels() and the card
records to rebuild the picture a frame should show.
"""
import argparse
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs/plans/floppy-flipper"
sys.path.insert(0, str(ROOT / "tools"))
import ffpack                                    # noqa: E402
import os88lz                                    # noqa: E402

CARDS = ("vga", "cga", "herc")
ASPECT = 1.2                                     # a world line in square units
ONE = 1 << 14                                    # 1.0 in 1.14


def abi(own=None):
    """Every `NAME equ value` of apps/flipper/ffabi.inc, evaluated in order,
    and the places its FFQ / FFO / FFOR lines lay out (the physics's
    constants and props: FFQ_<name>, FFO_<name>), as the assembler does.
    `own`: the table's half of it (ffeha.inc, ffk640a.inc), whose lists go on
    from the ones every table has."""
    out = {}
    qn = on = 0
    out["FFQ_ORDER"], out["FFO_ORDER"] = [], []
    lines = (ROOT / "apps/flipper/ffabi.inc").read_text().splitlines()
    if own:
        lines += (ROOT / "apps/flipper" / own).read_text().splitlines()
        out["FFQA"], out["FFEK_ORDER"] = {}, []
    for line in lines:
        code = line.split(";", 1)[0]
        m = re.match(r"^\s+FFQA\s+(\w+),\s*(.+)$", code)      # (an array of words)
        if m:
            out["FFQA"][m.group(1)] = eval(m.group(2), {}, {})                  # noqa: S307
            out["FFQ_" + m.group(1)] = qn
            out["FFQ_ORDER"].append(m.group(1))
            qn += 2 * out["FFQA"][m.group(1)]
            continue
        m = re.match(r"^\s+FFEK\s+([\w, ]+)$", code)           # (a table's own events, from 40)
        if m:
            for n in m.group(1).replace(" ", "").split(","):
                out["FFEV_" + n] = 40 + len(out["FFEK_ORDER"])
                out["FFEK_ORDER"].append(n)
            continue
        m = re.match(r"^(\w+)\s+equ\s+(.+)", code)
        if m:
            expr = re.sub(r"\b0([0-9A-Fa-f]+)h\b", r"0x\1", m.group(2).strip())
            try:
                out[m.group(1)] = eval(expr, {}, dict(out, FFQ_N=qn, FFO_N=on))   # noqa: S307
            except (NameError, SyntaxError):
                pass
            continue
        m = re.match(r"^\s+FFQ\s+([\w, ]+)$", code)
        if m:
            for n in m.group(1).replace(" ", "").split(","):
                out["FFQ_" + n] = qn
                out["FFQ_ORDER"].append(n)
                qn += 2
            continue
        m = re.match(r"^\s+FFEV\s+([\w, ]+)$", code)
        if m:
            for n in m.group(1).replace(" ", "").split(","):
                out.setdefault("FFEV_ORDER", []).append(n)
                out["FFEV_" + n] = len(out["FFEV_ORDER"])
            continue
        m = re.match(r"^\s+FFOR\s+([\w, ]+)$", code)
        if m:
            for n in m.group(1).replace(" ", "").split(","):
                out["FFO_R_" + n] = on
                out["FFO_ORDER"].append(("R_" + n, 1))
                on += 1
            continue
        m = re.match(r"^\s+FFO\s+(\w+),\s*(.+)$", code)
        if m:
            size = eval(m.group(2), {}, dict(out, FFO_N=on))                    # noqa: S307
            out["FFO_" + m.group(1)] = on
            out["FFO_ORDER"].append((m.group(1), size))
            on += size
    return out


A = abi("ffeha.inc")

# A TABLE'S DESCRIPTION (FLIPPER-SPEC 71.2). What build() takes from a table it
# takes from the names of this file: the pictures (art, flips, sprites,
# vga_side, vga_side_rows, flip_chunk, cover_bits, DISPLAYS, CYCLES), the model
# (simmods, sim, model_check, konst_chunk, props_chunk, trig_chunk,
# coll_chunks), what it says and plays (clip_blob, text_chunk, attract_chunk,
# sound, shots) and TABLE below. Event Horizon's are here. Another table is a
# module that puts its own in their place with use() and calls build():
# tools/ffk640.py. clip_blob() and attract_chunk() may answer None: that table
# has none, and the file no such chunk.
TABLE = dict(name=b"EVENT HORIZON", code="ffeh")
NEEDKB = dict(vga=288, cga=322, herc=408)         # what a launch claims at most, the engine and the shell apart, and 6 (FLIPPER-SPEC 93.6)
LINES, HROWS = 600, 936                           # the table's height, world lines; and its rows on the Hercules (FLIPPER-SPEC 110)
BUILD = ROOT / "build"                            # where the table's code is (main: --build)


def use(**names):
    """Another table's inputs in place of Event Horizon's, by name."""
    lost = set(names) - set(globals())
    assert not lost, "fftable has no %s to stand in for" % sorted(lost)
    globals().update(names)


def shots():
    """The desktop window's pictures of the table: tools/ffshart.py's."""
    import ffshart
    return ffshart.shots()


# --------------------------------------------------------------------------
# the pictures
# --------------------------------------------------------------------------
def cga_index(p):
    """A pixel as the CGA's own value: 0 black, 1 cyan, 2 red, 3 white."""
    r, g, b = p
    if r + g + b < 96:
        return 0
    if r > 160 and g > 160 and b > 160:
        return 3
    return 2 if r > b else 1


_ART = {}


def art(card):
    """_art(card), drawn once a run: the rows are bytes, the list the caller's own."""
    if card not in _ART:
        _ART[card] = _art(card)
    rows, pal = _ART[card]
    return list(rows), pal


def _art(card):
    """The table as rows of the card's own pixel values, and its palette.
    vga: 320x600 of 0..255 and 768 bytes of 6-bit DAC. cga: 320x600 of 0..3.
    herc: 640x936 of 0..1."""
    from PIL import Image
    # THE PLATE: the table with no flipper, no moon and blank displays, which
    # ehart.py writes beside the previews. The flippers are sprites (flips()).
    if card == "vga":
        im = Image.open(PLAN / "art/eh-vga-plate.png")
        assert im.mode == "P" and im.size == (320, 600)
        raw = im.tobytes()
        pal = bytes(v >> 2 for v in (im.getpalette() + [0] * 768)[:768])
        return [raw[y * 320:(y + 1) * 320] for y in range(600)], pal
    if card == "cga":
        im = Image.open(PLAN / "art/eh-cga-plate.png").convert("RGB")
        assert im.size == (320, 600)
        px = im.load()
        rows = [bytearray(cga_index(px[x, y]) for x in range(320)) for y in range(600)]
        return [bytes(r) for r in rows], None
    im = Image.open(PLAN / "art/eh-herc-plate.png").convert("1")
    assert im.size == (640, 936)
    px = im.load()
    rows = [bytearray(1 if px[x, y] else 0 for x in range(640)) for y in range(936)]
    return [bytes(r) for r in rows], None


def dark_displays(rows, sx, line, lines):
    """The two displays' dots, dark: the CGA's and the Hercules's plates still
    have the preview's score painted in them, and the display module writes
    only the lines its mode uses over a ground it takes to be black."""
    for x, y in DISPLAYS:
        for r in rows[line(y):line(y) + lines]:
            r[x * sx:(x + 128) * sx] = bytes(128 * sx)
    return rows


# --------------------------------------------------------------------------
# the flippers (FLIPPER-SPEC 13)
# --------------------------------------------------------------------------
NPOSE = 6                                        # a flipper's poses, rest to up
FLIP_STORE = 672                                 # the VGA's pose store: its first VRAM line
_FLIPS = {}


def flips():
    """Every flipper in NPOSE poses, as each card shows it: ehart.py's own
    plate and its own sprites, reduced by its own functions (nothing here
    draws). -> {card: [per flipper dict(x, y, w, h in the card's bytes and
    lines, rows=[(first, past) a pose], data=[the box's packed bytes a pose])]}

    A pose's picture is the PLATE WITH THE FLIPPER IN IT over the flipper's
    box - the bounding box of every pose - so one copy of it both takes the
    last pose away and puts this one down."""
    if _FLIPS:
        return _FLIPS
    import numpy as np
    from PIL import Image
    if str(PLAN) not in sys.path:
        sys.path.insert(0, str(PLAN))
    import ehart
    ffsim, t = simmods()
    K = ffsim.build_constants(RATES["vga"])
    assert all(ffsim.build_constants(r)["SWING"] == K["SWING"] for r in RATES.values())
    L = ehart.LAYOUTS["glass"]
    cv = ehart.build(L)
    pal = ehart.palette(cv)
    _, plate = ehart.finish(L, cv, pal, False, False)
    # THE PLATES AND THE POSES SHOW EVERY LAMP OFF, as ehart.py's own plates do
    # (and the glass of the displays empty: leds=False): the engine lights
    # what the state says
    for lm in cv.lamps:
        lm["lit"] = False
    off = ehart.palette(cv, lit=lambda lm_: False)
    rgb_p, _ = ehart.finish(L, cv, pal, False, False)
    base = {"vga": plate, "cga": ehart.cga(cv, off, plate, leds=False),
            "herc": ehart.hercules(cv, rgb_p, plate, leds=False).astype(np.uint8)}
    for c, name in (("vga", "eh-vga-plate.png"), ("cga", "eh-cga-plate.png"), ("herc", "eh-herc-plate.png")):
        ref = np.array(Image.open(PLAN / "art" / name))
        if ref.shape != base[c].shape or not (ref == base[c]).all():
            raise SystemExit("fftable: art/%s is not what ehart.py draws now - run ehart.py" % name)
    asp = ehart.ASPECT

    def tip(f, i, k):
        a = (f["rest"] + f["dir"] * K["SWING"][i] * k / (NPOSE - 1.0)) * 2 * math.pi / 1024
        px, py, ln = f["px"] / 256.0, f["py"] / 256.0, f["len"] / 256.0
        return (px, py / asp), (px + ln * math.cos(a), (py + ln * math.sin(a)) / asp)
    poses = {c: [] for c in CARDS}
    for k in range(NPOSE):
        V = dict(L)
        ends = [tip(f, i, k) for i, f in enumerate(t["flippers"])]
        V["flippers"], V["upper_flipper"] = ends[:2], ends[2]
        rgb, idx = ehart.finish(V, cv, pal, True, False)
        poses["vga"].append(idx)
        poses["cga"].append(ehart.cga(cv, off, idx, leds=False))
        poses["herc"].append(ehart.hercules(cv, rgb, idx, cv.sprite, leds=False).astype(np.uint8))
    # a flipper's own window in world pixels and lines: its pivot and every
    # tip, 12 round them; the lower pair parted half way between their pivots
    mid = (t["flippers"][0]["px"] + t["flippers"][1]["px"]) / 512.0
    for c in CARDS:
        sx, sy = (2, 936 / 600) if c == "herc" else (1, 1)
        perb = {"vga": 4, "cga": 4, "herc": 8}[c]
        rowl = {"vga": 1, "cga": 2, "herc": 4}[c]
        hh, ww = base[c].shape
        out = []
        for i, f in enumerate(t["flippers"]):
            pts = [q for k in range(NPOSE) for q in tip(f, i, k)]
            x0, x1 = min(q[0] for q in pts) - 12, max(q[0] for q in pts) + 12
            y0, y1 = min(q[1] for q in pts) - 12, max(q[1] for q in pts) + 12
            if i < 2:
                x0, x1 = (x0, min(x1, mid)) if f["px"] / 256.0 < mid else (max(x0, mid), x1)
            wx0, wx1 = max(0, int(x0 * sx)), min(ww, int(x1 * sx) + 1)
            wy0, wy1 = max(0, int(y0 * sy)), min(hh, int(y1 * sy) + 1)
            diff = [poses[c][k][wy0:wy1, wx0:wx1] != base[c][wy0:wy1, wx0:wx1] for k in range(NPOSE)]
            anyd = np.any(diff, axis=0)
            ys, xs = np.nonzero(anyd)
            assert len(xs) and xs.min() > 0 and xs.max() < wx1 - wx0 - 1 and ys.min() > 0 \
                and ys.max() < wy1 - wy0 - 1, "flipper %d runs out of its window on %s" % (i, c)
            bx0 = (wx0 + int(xs.min())) // perb * perb
            bx1 = -(-(wx0 + int(xs.max()) + 1) // perb) * perb
            by0 = (wy0 + int(ys.min())) // rowl * rowl
            by1 = -(-(wy0 + int(ys.max()) + 1) // rowl) * rowl
            rows, data = [], []
            for k in range(NPOSE):
                r = np.nonzero(np.any(diff[k], axis=1))[0]
                a, b = wy0 + int(r.min()) - by0, wy0 + int(r.max()) + 1 - by0
                rows.append((a // rowl * rowl, -(-b // rowl) * rowl))
                box = [bytes(row) for row in poses[c][k][by0:by1, bx0:bx1]]
                data.append(box)
            out.append(dict(x=bx0 // perb, y=by0, w=(bx1 - bx0) // perb, h=by1 - by0, rows=rows, data=data))
        _FLIPS[c] = out
    # nothing but the flippers' boxes differs from the plate, the moon aside
    # (ehart.sprites paints it with them; it is not ours yet)
    return _FLIPS


PROPS_DIR = PLAN / "art/props"
# the props a card shows, in the order the chunk lists them after the
# flippers (FLIPPER-SPEC 16): (the record's id on the CGA and the Hercules,
# on the VGA, the driver). A VGA id whose record says "palette" is a lamp.
_SPR = {}


NLAMP = 44                                       # the lamps, in sim/ffui.js's numbers


def prop_list(card, recs):
    """What a card shows after its flippers: (record id, driver, lamp number
    or None). The LAMPS are the export's lamp records in their order, which
    is sim/ffui.js's lampStates numbering (0 to 43): a lamp's pose is that
    function's answer, ported (apps/flipper/ffeng.asm ffe_lamps) - the
    export's own `light` rules were written from the lamps' names and are
    not what the page does (FLIPPER-SPEC 16.3 lists the differences)."""
    lamps = [r["id"] for r in recs.values() if "indices" in r]
    assert len(lamps) == NLAMP, len(lamps)
    # THE RECORDS' RULES ARE READ - against what the engine does: each lamp's
    # `light` must be the rule ffe_lamps carries for its number, or the build
    # stops (the engine evaluates the page's lampStates and objective in
    # code; a record that says something else is a lamp that would not do
    # what the record says)
    B = lambda test, other: ["blink", "fast", test, other]       # noqa: E731
    want = ([B(["want_lane", "eq", i], ["lanes", "bit", i]) for i in range(3)]
            + [B(["want_bumpers", "nz", 0], ["hit_bumper_%d" % i, "nz", 0]) for i in range(3)]
            + [["steady", ["drops", "bit", i]] for i in range(7)]
            + [B(["want_standups", "nz", 0], ["hit_standup_%d" % i, "z", 0]) for i in range(4)]
            + [B(["want_arrows", "nz", 0], ["always", "nz", 0])] * 2
            + [B(["want_ramp", "nz", 0], None)]
            + [["steady", ["spin_v[%d]" % i, "nz", 0]] for i in range(2)]
            + [B(["want_lock", "eq", i], ["locks", "ge", i]) for i in (1, 2, 3)]
            + [["steady", ["cool_worm", "z", 0]]] * 2
            + [B(["want_mode", "eq", i], ["mode", "eq", i]) for i in range(1, 6)]
            + [["steady", ["mult", "ge", i]] for i in range(2, 7)]
            + [["flash", None, "EV_INLANE", i] for i in range(2)]
            + [["flash", None, "EV_OUTLANE", i] for i in range(2)]
            + [["steady", ["kickback", "nz", 0]], ["steady", ["save_t", "nz", 0]],
               # (the jackpot's: lit for the record's frames after EITHER
               # jackpot - ARG "any" - and the wanted shot's blink under it:
               # a flash's fifth element is the rule while it is not flashing)
               ["flash", None, "EV_JACKPOT", "any", B(["want_jackpot", "nz", 0], None)]])
    for n, rid in enumerate(lamps):
        got = list(recs[rid]["light"])
        if got[0] == "flash":
            got[1] = None
        if got != want[n]:
            raise SystemExit("fftable: lamp %d (%s) has the rule %r; apps/flipper/ffeng.asm "
                             "ffe_lamps carries %r" % (n, rid, recs[rid]["light"], want[n]))
    if recs["hole"]["light"] != ["blink", "slow", ["lock_lit", "nz", 0], ["hole_lit", "nz", 0]]:
        raise SystemExit("fftable: the hole's rule is not the one ffe_props carries")
    global FLASH
    FLASH = {"INLANE": recs[lamps[37]]["light"][1], "OUTLANE": recs[lamps[39]]["light"][1],
             "JACKPOT": recs[lamps[43]]["light"][1]}
    out = [("sling%d" % i, ("EVENT", "SLING", i)) for i in range(2)]
    out += [("spinner%d" % i, ("SPIN", i)) for i in range(2)]
    out += [("plunger", ("PLUNGE",)), ("kick", ("EVENT", "KICKBACK", 255)), ("hole", ("HOLE",))]
    out += [("moon%d" % i, ("MOON", i)) for i in range(8)]
    if card != "vga":                            # (the export's `vga: none`)
        out += [("scoop%d" % i, ("SCOOP", i)) for i in range(2)]
        out += [("disk", ("DISK",))]             # (the VGA's turns by its palette)
    for n, rid in enumerate(lamps):
        if 3 <= n <= 5 and card != "vga":        # a bumper: its cap, on these cards
            rid = "bumper%d" % (n - 3)
        out.append((rid, ("LAMP", n)))
    return out


def moon_vga(r, r0, plate_rows):
    """The VGA's moon at a place the export gives no box: the one sprite
    (moon0-vga.png) laid over the plate at that place's centre."""
    from PIL import Image
    im = Image.open(PROPS_DIR / "moon0-vga.png").load()
    w0, h0 = r0["w"], r0["h"]
    x, y, w, h = r["x"], r["y"], r["w"], r["h"]
    dx = round(r["centre"][0] - r0["centre"][0]) + r0["x"] - x
    dy = round(r["centre"][1] - r0["centre"][1]) + r0["y"] - y
    away = [bytes(plate_rows[y + j][x:x + w]) for j in range(h)]
    poses = [away]
    for k in (1, 2):
        box = [bytearray(row) for row in away]
        for j in range(h0):
            for i in range(w0):
                v = im[k * w0 + i, j]
                if v != im[i, j] and 0 <= i + dx < w and 0 <= j + dy < h:
                    box[j + dy][i + dx] = v
        poses.append([bytes(row) for row in box])
    return poses


def lamp_places(card):
    """Where each lamp is on a 1bpp or 2bpp card: {record id: (x0, y0, x1,
    y1)}, the rectangle round its pixels on the VGA's plate (they are its two
    palette entries), in the card's own pixels and lines. A Hercules line that
    is part of two world lines holds both. A RECTANGLE, because a Hercules
    pose's dither reaches pixels the VGA's lamp has none at."""
    import json
    exp = json.loads((PROPS_DIR / "props.json").read_text())
    vga, lines = art("vga")[0], len(art(card)[0])
    out = {}
    for r in exp["props"]:
        if "indices" not in r:
            continue
        own = (r["indices"]["core"], r["indices"]["halo"])
        at = [(x, y) for y, row in enumerate(vga) for x, v in enumerate(row) if v in own]
        xs, ys = [p[0] for p in at], [p[1] for p in at]
        x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
        if card == "herc":
            x0, x1 = 2 * x0, 2 * x1
            y0, y1 = max(0, herc_line(y0)), min(lines, herc_line(y1))
        out[r["id"]] = (x0, y0, x1, y1)
    return out


def sprites(card):
    """Every sprite of a card: the three flippers, then the props of
    prop_list out of the table agent's export (art/props/props.json and a
    strip a prop a card: its poses side by side, pose 0 the plate), top to
    bottom. Each is a dict like a flipper's, with `drv`, `cls` and, for a
    VGA lamp, `lamp` = (core, halo, [(r, g, b, r, g, b) a pose])."""
    if card in _SPR:
        return _SPR[card]
    import json
    from PIL import Image
    exp = json.loads((PROPS_DIR / "props.json").read_text())
    recs, rate = {r["id"]: r for r in exp["props"]}, exp["frame_rate"]
    out = [dict(f, drv=("FLIP",)) for f in flips()[card]]
    perb = {"vga": 4, "cga": 4, "herc": 8}[card]
    props = []
    places = None if card == "vga" else lamp_places(card)
    for rid, drv in prop_list(card, recs):
        r = recs[rid]
        cls = {"AMBIENT": "AMB"}.get(r["class"], r["class"])
        if drv[0] == "LAMP" and 6 <= drv[1] <= 12:
            cls = "MUST"                         # a drop target: the ball hits it or not
        if drv[0] == "EVENT":                    # (its frames are at the export's rate)
            frames = [e for e in r["events"] if e["ev"] == "EV_" + drv[1]][0]["frames"][0]
            drv = drv + (max(1, round(frames * FPS[card] / rate)),)
        if drv[0] == "MOON":
            drv = drv + (max(1, round(r["events"][0]["frames"][0] * FPS[card] / rate)),)
        if drv[0] == "SCOOP":
            # (its record has a STATE, not an event: sprung while the ball is
            # over its foot going down. That is a few steps: it is shown for a
            # slingshot's frames from the last of them, or nobody sees it)
            assert "FOOT_" + "LR"[drv[1]] in r["state"], r["id"]
            drv = drv + (max(2, round(SCOOP_FRAMES * FPS[card] / rate)),)
        if drv[0] == "DISK":                     # (its poses, and the steps each is shown: FLIPPER-SPEC 94.4)
            drv = drv + (len(r["poses"]), round(RATES[card] / DISK_HZ))
        if card == "vga" and r["vga"] == "palette":
            c = r["rgb"]
            six = lambda a, b: bytes(v >> 2 for v in a + b)      # noqa: E731
            props.append(dict(lamp=(r["indices"]["core"], r["indices"]["halo"],
                                    [six(c["off"], c["halo_off"]), six(c["on"], c["halo_on"])]),
                              drv=drv, cls=cls, y=r["y"]))
            continue
        box = r["herc"] if card == "herc" else r
        x, y, w, h = box["x"], box["y"], box["w"], box["h"]
        n = len(r["poses"])
        if card == "vga" and r["vga"] == "sprite":
            data = moon_vga(r, recs["moon0"], art("vga")[0])
        else:
            assert r["vga"] == "poses" or card != "vga", "%s is not pixel poses on the VGA" % r["id"]
            im = Image.open(PROPS_DIR / ("%s-%s.png" % (r["id"], card)))
            assert im.size == (w * n, h), r["id"]
            px = im.convert("RGB").load() if card == "cga" else im.load()
            val = cga_index if card == "cga" else (lambda v: v)
            data = [[bytes(val(px[k * w + i, j]) for i in range(w)) for j in range(h)]
                    for k in range(n)]
            if card == "herc":
                data = [[bytes(1 if v else 0 for v in row) for row in pose] for pose in data]
        assert x % perb == 0 and w % perb == 0, r["id"]
        # ANOTHER LAMP'S PIXELS IN THIS LAMP'S BOX stay the plate's (that lamp
        # off): a lit pose is cut from a picture with EVERY lamp lit, and would
        # paint the neighbour on whatever it is. The box is then cut (below) to
        # this lamp's own pixels, which leaves the neighbours' boxes apart
        # (FLIPPER-SPEC 68.2; tests/flipper/ffe13.py)
        if places is not None and drv[0] == "LAMP" and r["id"] in places:
            mx0, my0, mx1, my1 = places[r["id"]]
            for pid, (ox0, oy0, ox1, oy1) in places.items():
                if pid == r["id"]:
                    continue
                for j in range(max(y, oy0), min(y + h, oy1)):
                    for i in range(max(x, ox0), min(x + w, ox1)):
                        if mx0 <= i < mx1 and my0 <= j < my1:
                            continue
                        for k in range(1, n):
                            if data[k][j - y][i - x] != data[0][j - y][i - x]:
                                row = bytearray(data[k][j - y])
                                row[i - x] = data[0][j - y][i - x]
                                data[k][j - y] = bytes(row)
        # a pose's own lines: those where it or pose 0 differs from... every
        # pose is the plate but for the prop, so the lines any pose differs
        # from pose 0 on are the only ones a change need move
        # THE BOX IS CUT to what a pose changes (whole bytes across): every
        # pose is the plate but for the prop, so nothing else need be kept
        # or moved (the export's boxes are generous: 35KB of poses on the
        # Hercules as given)
        plate = art(card)[0]
        if any(data[0][j] != plate[y + j][x:x + w] for j in range(h)):
            raise SystemExit("fftable: %s's pose 0 on the %s is not the plate (the engine "
                             "starts every prop from the plate)" % (r["id"], card))
        dif = [j for j in range(h) if any(data[k][j] != data[0][j] for k in range(1, n))] or [0]
        cols = [i for i in range(w) if any(data[k][j][i] != data[0][j][i]
                                           for k in range(1, n) for j in range(h))] or [0]
        j0, j1 = dif[0], dif[-1] + 1
        i0, i1 = cols[0] // perb * perb, -(-(cols[-1] + 1) // perb) * perb
        data = [[row[i0:i1] for row in pose[j0:j1]] for pose in data]
        x, y, w, h = x + i0, y + j0, i1 - i0, j1 - j0
        props.append(dict(x=x // perb, y=y, w=w // perb, h=h, rows=[(0, h)] * n, data=data,
                          drv=drv, cls=cls))
    # THE LOCKED PROBES, still, beside the black hole (sim/ffui.js: the ball's
    # roll frame 3 + 40 i at the hole's centre, x - 20 + 20 i, 20 lines under
    # it, for i < locks; under the cover like any ball on the floor). Not in
    # the export: three sprites made here - pose 0 the plate, pose 1 the plate
    # with that ball on it - which the engine shows while i < locks
    # (FFJK_LOCK; FLIPPER-SPEC 62)
    _, t = simmods()
    plate = art(card)[0]
    roll, _b, rhot, _h = ball_pixels(card)
    cov = cover_bits(card)
    xs = 2 if card == "herc" else 1
    hx, hy = t["hole"]["x"] >> 8, (((t["hole"]["y"] >> 2) * 54613) // 65536) >> 6
    for i in range(3):
        fr = roll[3 + 40 * i]
        ly = hy + 20
        x0, y0 = (hx - 20 + 20 * i - rhot[0]) * xs, (herc_line(ly) if card == "herc" else ly) - rhot[1]
        bx0, bx1 = x0 // perb * perb, -(-(x0 + len(fr[0])) // perb) * perb
        lit = [bytearray(plate[y0 + j][bx0:bx1]) for j in range(len(fr))]
        for j, row in enumerate(fr):
            for k, v in enumerate(row):
                if v != 255 and not (cov is not None and cov[y0 + j][x0 + k]):
                    lit[j][x0 - bx0 + k] = v + (64 if card == "vga" else 0)
        dark = [bytes(plate[y0 + j][bx0:bx1]) for j in range(len(fr))]
        props.append(dict(x=bx0 // perb, y=y0, w=(bx1 - bx0) // perb, h=len(fr), rows=[(0, len(fr))] * 2,
                          data=[dark, [bytes(r) for r in lit]], drv=("LOCK", i), cls="SLOW"))
    props.sort(key=lambda f: f["y"])             # (the wheel walks the raster)
    # THE MOOD (FLIPPER-SPEC 32): Lights Out dims the table - sim/ffui.js
    # buildPalette takes the 64 table colours to 5/16. Not a box: on the VGA
    # the DAC's entries 0 to 63, on the CGA the colour select's intensity
    # (ffabi.inc FFJK_MOOD); the Hercules has no colour to dim
    if card != "herc":
        props.insert(0, dict(lamp=(0, 0, []), mood=(0, 64) if card == "vga" else None,
                             drv=("MOOD", MOOD_MODE), cls="MUST", y=0))
    # A FLIPPER'S BOX MAY HOLD A LAMP (the ball saver's between the lower
    # two, the ramp's arrow by the upper one), and ehart draws the poses with
    # the lamps lit: in a flipper's pose a pixel that shows the lit lamp is
    # made the plate's, so that a flipper's copy leaves the lamp OFF and the
    # module puts a lit one back after it (ff6845.inc ffv_over)
    # ...and where a flipper AT REST OR HELD UP lies in a lamp's box (the
    # upper flipper, up, in the ramp arrow's corner), no order of two
    # rectangles is right: the lamp's box is cut back to clear the flipper's -
    # its rows above or its columns beside, whichever keep more of the lamp -
    # and that part of the lamp does not light (FLIPPER-SPEC 16.3)
    def meet(q, f):
        return (q["x"] < f["x"] + f["w"] and f["x"] < q["x"] + q["w"]
                and q["y"] < f["y"] + f["h"] and f["y"] < q["y"] + q["h"])

    for f in out:
        for q in props:
            if "lamp" in q or not meet(q, f):
                continue
            x0, x1 = max(q["x"], f["x"]) * perb, min(q["x"] + q["w"], f["x"] + f["w"]) * perb
            y0, y1 = max(q["y"], f["y"]), min(q["y"] + q["h"], f["y"] + f["h"])
            fx, qx = f["x"] * perb, q["x"] * perb
            for k, box in enumerate(f["data"]):
                box = [bytearray(r) for r in box]
                for j in range(y0, y1):
                    off, lit, row = q["data"][0][j - q["y"]], q["data"][1][j - q["y"]], box[j - f["y"]]
                    for x in range(x0, x1):
                        if off[x - qx] != lit[x - qx] and row[x - fx] == lit[x - qx]:
                            row[x - fx] = off[x - qx]
                f["data"][k] = [bytes(r) for r in box]
            held = max(sum(f["data"][k][j - f["y"]][x - fx] != q["data"][0][j - q["y"]][x - qx]
                           for j in range(y0, y1) for x in range(x0, x1))
                       for k in (0, len(f["data"]) - 1))
            if not held:
                continue
            lamp = lambda a, b, c, d: sum(                       # noqa: E731
                q["data"][0][j][i] != q["data"][1][j][i] for j in range(a, b) for i in range(c, d))
            w, h = q["w"] * perb, q["h"]
            cuts = [(0, y0 - q["y"], 0, w), (y1 - q["y"], h, 0, w),
                    (0, h, 0, x0 - qx), (0, h, x1 - qx, w)]
            a, b, c, d = max(cuts, key=lambda r: lamp(*r) if r[0] < r[1] and r[2] < r[3] else -1)
            assert a < b and c < d, "a lamp wholly inside a held flipper"
            q["data"] = [[row[c:d] for row in pose[a:b]] for pose in q["data"]]
            q.update(x=q["x"] + c // perb, y=q["y"] + a, w=(d - c) // perb, h=b - a,
                     rows=[(0, b - a)] * len(q["data"]))
            print("fftable: %s: lamp %s cut back to clear a held flipper (%d of its pixels lit)"
                  % (card, q["drv"], lamp(0, b - a, 0, d - c)), file=sys.stderr)
    out += props
    assert len(out) <= A["FFJ_MAXSPR"], len(out)
    _SPR[card] = out
    return out


FLASH = {}
DISK_HZ = 7                                      # poses a second of the disk, turning (FLIPPER-SPEC 94.4)
SCOOP_FRAMES = 6                                 # a scoop shown sprung, at the export's 35
MOOD_MODE = 3                                    # Lights Out (ffsim's mode numbers)
MOOD_SCALE = (5, 4)                              # the page's dim: x 5 >> 4
SIDE_X, SIDE_W, SIDE_Y, SIDE_H = 16, 64, 600, 72  # the VGA: beside the compose buffer


def vga_side():
    """THE VGA'S POSE VRAM (FLIPPER-SPEC 16.4). After the table's 600 lines
    VRAM has 219 more: 72 hold the compose buffer and the save areas, which
    are 16 addresses wide, and 147 are the linear store. The flippers alone
    are 121 of those, so props are kept BESIDE the compose buffer where they
    fit - a column each, pose under pose - and the rest go in the store.
    -> {sprite index: its column's first address}"""
    side, col = {}, SIDE_X
    fl = sprites("vga")
    order = sorted((i for i, f in enumerate(fl) if "lamp" not in f and i >= A["FFJ_NFLIP"]),
                   key=lambda i: -len(fl[i]["data"]) * fl[i]["w"] * fl[i]["h"])
    for i in order:
        f = fl[i]
        if len(f["data"]) * f["h"] <= SIDE_H and col + f["w"] <= SIDE_X + SIDE_W:
            side[i] = col
            col += f["w"]
    return side


def flip_store(card):
    """A card's poses as the bytes it keeps them in: every sprite's every
    pose, box after box. vga: pixel rows of 320 for vga_planar (an address is
    four pixels), but for those vga_side() keeps elsewhere; cga, herc: the
    packed bytes."""
    fl = [f for f in sprites(card) if "lamp" not in f]
    if card == "vga":
        side = vga_side()
        flat = b"".join(b"".join(box) for i, f in enumerate(sprites(card))
                        if "lamp" not in f and i not in side for box in f["data"])
        flat += bytes(-len(flat) % 320)
        return [flat[i:i + 320] for i in range(0, len(flat), 320)]
    bits = 2 if card == "cga" else 1
    return b"".join(pack_rows(box, bits) for f in fl for box in f["data"])


def vga_side_rows():
    """The 72 lines after the table as an FFC_ART band: nothing where the
    compose buffer and the save areas are, vga_side()'s sprites beside them."""
    rows = [bytearray(320) for _ in range(SIDE_H)]
    fl = sprites("vga")
    for i, col in vga_side().items():
        lines = [row for box in fl[i]["data"] for row in box]
        for j, row in enumerate(lines):
            rows[j][col * 4:col * 4 + len(row)] = row
    return [bytes(r) for r in rows]


def flip_chunk(card, store):
    """FFC_FLIP: where a card's sprites are, how big and what moves them."""
    fl = sprites(card)
    n = len(fl)
    side = vga_side() if card == "vga" else {}
    b = bytearray(A["FFJ_FLIP"] + n * A["FFJF_SIZE"])
    at = 0
    for i, f in enumerate(fl):
        rec = A["FFJ_FLIP"] + i * A["FFJF_SIZE"]
        if "mood" in f:
            first, n_ = f["mood"] or (0, 0)
            struct.pack_into("<HHHHHH", b, rec, first, n_, 0, 0xFFFF if f["mood"] else 0, *MOOD_SCALE)
            continue
        if "lamp" in f:
            core, halo, cols = f["lamp"]
            struct.pack_into("<HHHHHH", b, rec, core, halo, 0, len(cols), len(b), 0)
            b += b"".join(cols)
            continue
        if i in side:                            # (below 0: beside the compose buffer)
            struct.pack_into("<HHHHhH", b, rec, f["x"], f["y"], f["w"], f["h"],
                             SIDE_Y * 80 + side[i] - store, len(b))
        else:
            struct.pack_into("<HHHHHH", b, rec, f["x"], f["y"], f["w"], f["h"], at, len(b))
            at += len(f["data"]) * f["w"] * f["h"]
        assert len(f["data"]) <= 9
        for a0, a1 in f["rows"]:
            assert 0 <= a0 < a1 <= f["h"] <= 255
            b += bytes([a0, a1])
    b += bytes(len(b) & 1)
    rate = RATES[card]
    K = simmods()[0].build_constants(rate)
    secs = lambda steps: max(1, round(steps * rate / 138))       # noqa: E731 (the page's steps)
    q = K["SPIN_UNIT"] // 4
    # FFJ_PLDY: the ball's ride on the plunger's cap, a pull each - the
    # record's ball_dy (the table's lines) in the card's lines
    import json
    pl = [r for r in json.loads((PROPS_DIR / "props.json").read_text())["props"] if r["id"] == "plunger"][0]
    assert len(pl["poses"]) == 9 == len(pl["ball_dy"])
    pldy = len(b)
    b += bytes(round(v * len(art(card)[0]) / 600) for v in pl["ball_dy"]) + b"\0"
    struct.pack_into("<HHHHHHHHH", b, 0, NPOSE, store, n, len(b),
                     max(1, round(rate / 6)),    # the wanted shot blinks 3 times a second
                     q, K["SPIN_UNIT"] // 8,
                     pldy, 0)
    # (a bumper's and a stand-up's are the page's steps - props.json's
    # hit_bumper_N, hit_standup_N; the lanes' are the records' frames at 35)
    # (...and THE JACKPOT'S LAMP, lit for its record's frames - 52 at 35, a
    # second and a half - after either jackpot: bit 7 is the record's ARG
    # "any", that lamp whatever the event's argument. The record's since the
    # table's ninth pass; it was the engine's own, FLIPPER-SPEC 28)
    fl_rows = (("BUMPER", 3, secs(20)), ("STANDUP", 13, secs(32)),
               ("INLANE", 37, max(1, round(FLASH["INLANE"] * rate / 35))),
               ("OUTLANE", 39, max(1, round(FLASH["OUTLANE"] * rate / 35))),
               ("JACKPOT", 0x80 | 43, max(1, round(FLASH["JACKPOT"] * rate / 35))))
    assert A["FFJ_FLIP"] - A["FFJ_FL"] == 4 * len(fl_rows)
    for i, (ev, base, steps) in enumerate(fl_rows):
        struct.pack_into("<BBH", b, A["FFJ_FL"] + 4 * i, A["FFEV_" + ev], base, steps)
    box = lambda f: "lamp" not in f                              # noqa: E731
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if box(fl[i]) and box(fl[j])
             and fl[i]["x"] < fl[j]["x"] + fl[j]["w"] and fl[j]["x"] < fl[i]["x"] + fl[i]["w"]
             and fl[i]["y"] < fl[j]["y"] + fl[j]["h"] and fl[j]["y"] < fl[i]["y"] + fl[i]["h"]]
    meets = {i for p in pairs for i in p}
    for i, f in enumerate(fl):
        d = f["drv"]
        cls = A["FFJC_" + f.get("cls", "MUST")]
        m = 1 if i in meets else 0
        if d[0] == "FLIP":
            b += bytes([A["FFJK_FLIP"], 0, 0, 0, cls, m])
        elif d[0] == "EVENT":
            b += bytes([A["FFJK_EVENT"], A["FFEV_" + d[1]], d[2], min(255, d[3]), cls, m])
        elif d[0] in ("MOON", "SCOOP"):
            b += bytes([A["FFJK_" + d[0]], d[1], 0, min(255, d[2]), cls, m])
        elif d[0] == "DISK":
            b += bytes([A["FFJK_DISK"], d[1], d[2], 0, cls, m])
        else:
            b += bytes([A["FFJK_" + d[0]], d[1] if len(d) > 1 else 0, 0, 0, cls, m])
    struct.pack_into("<H", b, A["FFJ_PAIR"], len(b))
    b += bytes([len(pairs)]) + bytes(v for p in pairs for v in p)
    assert len(b) <= A["FFJ_BYTES"], "FFC_FLIP is %d bytes" % len(b)
    return bytes(b)


# what a latch copy costs on the VGA, CPU clocks (FLIPPER-SPEC 36, 38): a
# rectangle's own start, a row beside its addresses, an address
RECT_COST = (150, 33, 17)


def change_rects(u, kmax):
    """A change of pose as RECTANGLES. u[r][c] is true where the two poses'
    boxes differ at row r, address c - exactly what a glass showing one must
    have written to show the other. -> the cheapest cover by at most kmax
    rectangles that are bands of rows, each as narrow as its rows' own
    columns: [(row, past, address, past)], by RECT_COST."""
    h = len(u)
    span = []                                    # each row's first and past address, or None
    for r in u:
        xs = [c for c, v in enumerate(r) if v]
        span.append((xs[0], xs[-1] + 1) if xs else None)
    per_rect, per_row, per_addr = RECT_COST

    def band(a, b):
        rows = [i for i in range(a, b) if span[i]]
        if not rows:
            return 0, None
        y0, y1 = rows[0], rows[-1] + 1
        x0, x1 = min(span[i][0] for i in rows), max(span[i][1] for i in rows)
        return per_rect + (y1 - y0) * (per_row + per_addr * (x1 - x0)), (y0, y1, x0, x1)
    best = {(0, 0): (0, [])}
    for k in range(1, kmax + 1):
        for b in range(1, h + 1):
            cands = []
            for a in range(b):
                if (k - 1, a) not in best:
                    continue
                c, rect = band(a, b)
                c0, lst = best[(k - 1, a)]
                cands.append((c0 + c, lst + ([rect] if rect else [])))
            if cands:
                best[(k, b)] = min(cands, key=lambda t: (t[0], len(t[1])))
        best[(k, 0)] = (0, [])
    return min((best[(k, h)] for k in range(1, kmax + 1) if (k, h) in best), key=lambda t: (t[0], len(t[1])))[1]


# WHAT A COPY THROUGH THE VGA'S LATCHES COSTS in ffvga.asm's lists (FLIPPER-SPEC
# 89), CPU clocks: a rectangle, a row, an address; and the widest and tallest its
# straight code takes in one
LIST_COST, LIST_W, LIST_H = (230, 8, 18), A["FFBC_MAXW"], A["FFBC_MAXH"]


def cover_rects(u):
    """The cheapest cover, at LIST_COST, of the true cells of u[row][address] by
    bands of rows, each as narrow as its rows' own cells: [(row, past, address,
    past)], none wider or taller than the module's straight code."""
    per_rect, per_row, per_addr = LIST_COST
    cells = [[c for c, v in enumerate(r) if v] for r in u]

    def band(a, b):
        ys = [r for r in range(a, b) if cells[r]]
        if not ys:
            return 0, []
        y0, y1 = ys[0], ys[-1] + 1
        x0, x1 = min(cells[r][0] for r in ys), max(cells[r][-1] for r in ys) + 1
        cut = list(range(x0, x1, LIST_W)) + [x1]
        n = len(cut) - 1
        return (n * per_rect + (y1 - y0) * (n * per_row + per_addr * (x1 - x0)),
                [(y0, y1, p, q) for p, q in zip(cut, cut[1:])])
    best = [(0, [])]
    for b in range(1, len(u) + 1):
        best.append(min(((best[a][0] + c, best[a][1] + r) for a in range(max(0, b - LIST_H), b)
                         for c, r in [band(a, b)]), key=lambda t: t[0]))
    return best[-1][1]


def change_lists(n, rects):
    """The VGA's flippers' changes of pose as lists of copies (FLIPPER-SPEC 38,
    89): for each of n flippers NPOSE x NPOSE words, by (the pose on the glass,
    the pose wanted), where its list is from here; then the lists. rects(i, a,
    b) -> [(address and line in the box, addresses, rows, where in the store,
    the store's addresses a line, the box's address and line on the glass)]. A
    copy is FFBC_SIZE bytes; one of no rows ends a list. -> (bytes, how many
    copies and ends there are)."""
    words, recs, seen = bytearray(2 * n * NPOSE * NPOSE), bytearray(), {}
    for i in range(n):
        for a in range(NPOSE):
            for b in range(NPOSE):
                if a == b:
                    continue
                r = bytearray()
                for x, y, w, h, src, stride, bx, by in rects(i, a, b):
                    assert 0 < w <= LIST_W and 0 < h <= LIST_H and stride - w < 256
                    r += struct.pack("<HHBBBB", src, (by + y) * 80 + bx + x, w, h, stride - w, 80 - w)
                r = bytes(r) + bytes(A["FFBC_SIZE"])
                if r not in seen:
                    seen[r] = len(words) + len(recs)
                    recs += r
                struct.pack_into("<H", words, 2 * ((i * NPOSE + a) * NPOSE + b), seen[r])
    return bytes(words + recs), len(recs) // A["FFBC_SIZE"]


def with_changes(chunk):
    """The VGA's ball chunk with the flippers' changes behind it (FFBV_PAIR):
    whole boxes in the store, a pose after another."""
    fl, at = sprites("vga")[:A["FFJ_NFLIP"]], []
    for i, f in enumerate(fl):
        assert i not in vga_side() and len(f["data"]) == NPOSE
        at.append((at[-1] + NPOSE * fl[i - 1]["w"] * fl[i - 1]["h"]) if i else 0)

    def rects(i, a, b):
        f = fl[i]
        w, h = f["w"], f["h"]
        old, new = f["data"][a], f["data"][b]
        u = [[old[r][c * 4:c * 4 + 4] != new[r][c * 4:c * 4 + 4] for c in range(w)] for r in range(h)]
        got = cover_rects(u)
        # every address that differs is in one rectangle, and none in two
        seen = [[0] * w for _ in range(h)]
        for y0, y1, x0, x1 in got:
            for r in range(y0, y1):
                for c in range(x0, x1):
                    seen[r][c] += 1
        assert all(seen[r][c] == 1 if u[r][c] else seen[r][c] <= 1 for r in range(h) for c in range(w))
        return [(x0, y0, x1 - x0, y1 - y0, at[i] + b * w * h + y0 * w + x0, w, f["x"], f["y"])
                for y0, y1, x0, x1 in got]
    lists, n = change_lists(len(fl), rects)
    chunk = bytearray(chunk + bytes(len(chunk) & 1))
    struct.pack_into("<HHH", chunk, A["FFBV_PAIR"], len(chunk), len(fl) * NPOSE * NPOSE, n)
    return bytes(chunk + lists)


def pack_rows(rows, bits):
    """Rows of pixel values -> the card's bytes, most significant pixel first."""
    per = 8 // bits
    out = bytearray()
    for row in rows:
        for i in range(0, len(row), per):
            v = 0
            for p in row[i:i + per]:
                v = v << bits | p
            out.append(v)
    return bytes(out)


def vga_band(rows):
    """A band of 320-pixel rows IN PIXEL ORDER, a byte a pixel - pixel i of a
    row is plane i & 3 of address i >> 2, and the spine deals them out
    (ffload.inc ffl_v_upload). The same bytes as four planes one after another
    are what the card wants and what hides a picture's repetition from a
    byte-wise packer: the six VGA chunks pack to 104,187 bytes so and to
    71,774 in this order (FLIPPER-SPEC 56)."""
    assert all(len(r) == 320 for r in rows)
    return b"".join(bytes(r) for r in rows)


# --------------------------------------------------------------------------
# the ball: ffball.py's probe, technique A, and its 24 blur frames
# --------------------------------------------------------------------------
_BALL = None


def _ball():
    global _BALL
    if _BALL is None:
        sys.path.insert(0, str(PLAN / "ball"))
        import ffball
        _BALL = (ffball, ffball.Ball(ffball.Probe(), "A"))
    return _BALL


def ball_pixels(card):
    """(roll, blur, rhot, bhot): frames as lists of rows of the card's pixel
    values, 255 where the table shows through. roll[i] for pole i, blur[k*3+v]
    for direction k, variant v. rhot = (x in world pixels, y in card lines) of
    the centre in a roll frame; bhot[k] the same for a blur direction."""
    ff, ball = _ball()
    skin = ball.skin

    def rows(a):
        return [bytes(int(v) for v in r) for r in a]
    if card == "vga":
        roll = [rows(f) for f in ball.frames]
        blur = [rows(ball.blur[k][v]) for k in range(ff.NBLUR) for v in range(ff.NVAR)]
        return roll, blur, (ff.BW // 2, ff.BH // 2), list(ball.bhot)
    if card == "cga":
        roll = [rows(ff.cga_frame(ball.geo, skin, f)) for f in ball.frames]
        blur = [rows(ff.cga_frame(ball.bgeo[k], skin, ball.blur[k][v]))
                for k in range(ff.NBLUR) for v in range(ff.NVAR)]
        return roll, blur, (ff.BW // 2, ff.BH // 2), list(ball.bhot)
    roll = [rows(ff.herc_of(ball, p)) for p in ball.poles]
    blur = [rows(ball.hblur[k][v]) for k in range(ff.NBLUR) for v in range(ff.NVAR)]
    bhot = []
    for k in range(ff.NBLUR):
        g, _ = ff.blur_geo(k, W=ff.HBW, H=ff.HBH, R=ff.HR, aspect=ff.HASPECT,
                           e=2 * ff.BLUR_E, hh=ff.HH / 2)
        bhot.append((int(g.centre[0]) // 2, int(g.centre[1])))
    return roll, blur, (ff.HW // 4, ff.HH // 2), bhot


def ball_palette():
    """The probe's 16 colours, 6 bits a gun: DAC entries 64-79."""
    _, ball = _ball()
    return bytes(int(v) >> 2 for c in ball.skin.pal for v in c)


def pole_map():
    """2 x 32 x 32 bytes: the nearest pole frame to the direction whose x and
    y fall in a cell and whose z is positive (first half) or negative."""
    import numpy as np
    _, ball = _ball()
    out = bytearray()
    for sign in (1.0, -1.0):
        for iy in range(32):
            for ix in range(32):
                x, y = (ix + 0.5) / 16 - 1, (iy + 0.5) / 16 - 1
                r2 = x * x + y * y
                if r2 >= 1:
                    r = math.sqrt(r2)
                    v = (x / r, y / r, 0.0)
                else:
                    v = (x, y, sign * math.sqrt(1 - r2))
                out.append(int(np.argmax(ball.poles @ np.array(v))))
    return bytes(out)


def ball_head(card, roll, blur, rhot, bhot):
    per = 4 if card != "herc" else 8             # pixels a byte or an address
    h = bytearray(A["FFB_HEAD"])
    h[A["FFB_RW"]] = len(roll[0][0]) // per
    h[A["FFB_RH"]] = len(roll[0])
    h[A["FFB_RHX"]], h[A["FFB_RHY"]] = rhot
    h[A["FFB_BW"]] = len(blur[0][0]) // per
    h[A["FFB_BH"]] = len(blur[0])
    for k, (x, y) in enumerate(bhot):
        h[A["FFB_BHOT"] + 2 * k], h[A["FFB_BHOT"] + 2 * k + 1] = x, y
    return h


# THE BALL'S OUTLINE, every roll frame's, that ffvga.asm draws by straight code of
# its own (FFV_DISC): each row's first pixel, the row symmetrical. A roll whose
# outline is another is a list of rectangles like any shape
DISC = (4, 3, 2, 1, 0, 0, 0, 0, 0, 1, 2, 3, 4)
# what a shape's rectangle, and a row of it by its addresses, cost the reader
SHAPE_RECT, SHAPE_ROW = 68, (0, 26, 33, 49, 57, 75)
_COVERS = {}


def cell_rects(cells):
    """The cheapest cover of a set of (row, address) cells by rectangles of at
    most 5 addresses by 16 rows, no cell twice: [(row, address, w, h)]. The
    search tries the largest first and stops at a count of tries, so a big shape
    may get a cover a little dearer than the best."""
    cells = frozenset(cells)
    if cells in _COVERS:
        return _COVERS[cells]
    best = [1 << 30, None]
    seen, tried = {}, [0]

    def go(left, cost, got):
        tried[0] += 1
        if not left:
            if cost < best[0]:
                best[:] = cost, got
            return
        if (tried[0] > 4000 and best[1]) or cost + SHAPE_RECT + 14 * len(left) >= best[0] or seen.get(left, 1 << 30) <= cost:
            return
        seen[left] = cost
        r, c = min(left)
        tries, h0 = [], 16
        for w in range(1, 6):
            if (r, c + w - 1) not in left:
                break
            h = 0
            while h < h0 and all((r + h, c + i) in left for i in range(w)):
                h += 1
            h0 = h
            # (as far as it goes; or to where a row beside it begins or ends)
            ends = {h} | {k for k in range(1, h) if any(((r + k, x) in left) != ((r + k - 1, x) in left)
                                                        for x in (c - 1, c + w))}
            tries += [(w, k) for k in ends]
        tries.sort(key=lambda t: -t[0] * t[1])
        for w, h in tries:
            go(left - {(r + i, c + j) for i in range(h) for j in range(w)},
               cost + SHAPE_RECT + h * SHAPE_ROW[w], got + [(r, c, w, h)])
    go(cells, 0, [])
    _COVERS[cells] = best[1]
    return best[1]


def vga_shape(frame, hole=255, add=64):
    """A frame as the unchained VGA's reader has it (FLIPPER-SPEC 89): its SHAPE,
    records of four bytes, and its pixel bytes in the same order (palette index
    `add` + the frame's value). For each of the four planes of the frame - a pixel
    column mod 4 - its opaque addresses (`hole` is no colour) as RECTANGLES: word the first's address
    (a row is 80), byte addresses a row, byte rows; then 0, 0 ends a plane and
    0, 1 the frame. ffvga.asm ffv_shinit puts code addresses in the last word."""
    shape, data = bytearray(), bytearray()
    for p in range(4):
        cols = [row[p::4] for row in frame]
        cells = [(r, a) for r, col in enumerate(cols) for a, v in enumerate(col) if v != hole]
        for r, a, w, h in cell_rects(cells):
            shape += struct.pack("<HBB", r * 80 + a, w, h)
            for i in range(h):
                data += bytes(add + v for v in cols[r + i][a:a + w])
        shape += struct.pack("<HBB", 0, 0, p == 3)
    assert vga_drawn(shape, data, frame, hole, add), "a ball's shape does not draw its frame"
    return bytes(shape), bytes(data)


def vga_drawn(shape, data, frame, hole, add):
    """The reader, on the host: do these records and bytes draw the frame, each
    pixel once?"""
    got, p, at = {}, 0, 0
    for i in range(0, len(shape), 4):
        ad, w, h = struct.unpack_from("<HBB", shape, i)
        if not w:
            p += 1
            continue
        for r in range(h):
            for c in range(w):
                y, a = divmod(ad + r * 80 + c, 80)
                if (y, a * 4 + p) in got:
                    return False
                got[y, a * 4 + p] = data[at] - add
                at += 1
    return at == len(data) and p == 4 and got == {(y, x): v for y, row in enumerate(frame)
                                                  for x, v in enumerate(row) if v != hole}


def disc_data(frame):
    """A roll frame's bytes as FFV_DISC takes them: a plane, a row, or None when
    its outline is not the disc's."""
    if [[v == 255 for v in r] for r in frame] != [[not a <= x < 16 - a for x in range(16)] for a in DISC]:
        return None
    return bytes(64 + v for p in range(4) for r in frame for v in r[p::4] if v != 255)


def ball_chunk(card):
    """The card's ball chunk, as the file holds it (FLIPPER-SPEC 6.6, 6.7)."""
    roll, blur, rhot, bhot = ball_pixels(card)
    assert len(roll) == A["FFB_NROLL"] and len(blur) == A["FFB_NBLUR"]
    head = ball_head(card, roll, blur, rhot, bhot)
    if card == "vga":
        # the shapes stand together, so the module walks them once (FFBV_AREA)
        disc = all(disc_data(f) is not None for f in roll)
        rshape = b"" if disc else vga_shape(roll[0])[0]
        rdata = [disc_data(f) if disc else vga_shape(f)[1] for f in roll]
        assert disc or all(vga_shape(f)[0] == rshape for f in roll), "a roll frame's outline differs from frame 0's"
        blurs = [vga_shape(f) for f in blur]
        tab = A["FFBV_BLUR"] - A["FFB_HEAD"]
        body = bytearray(A["FFBV_BODY"] - A["FFB_HEAD"])
        base = len(head) + len(body)
        shapes = bytearray(rshape)
        at = []
        for sh, _ in blurs:
            at.append(base + len(shapes))
            shapes += sh
        tail = bytearray()
        off = base + len(shapes)
        for d in rdata:
            tail += d
        for i, (_, d) in enumerate(blurs):
            struct.pack_into("<HH", body, tab + 4 * i, at[i], off + len(tail))
            tail += d
        struct.pack_into("<HHH", body, 0, 0 if disc else base, len(rdata[0]), off)
        struct.pack_into("<HH", body, A["FFBV_AREA"] - A["FFB_HEAD"], base, len(shapes) // 4)
        return bytes(head + body + shapes + tail)
    bits = 2 if card == "cga" else 1
    keep = (1 << bits) - 1

    def mask_of(f):
        return pack_rows([bytes(keep if v == 255 else 0 for v in r) for r in f], bits)

    def bits_of(f):
        return pack_rows([bytes(0 if v == 255 else v for v in r) for r in f], bits)
    out = bytearray(head)
    m0 = mask_of(roll[0])
    out += m0
    for f in roll:
        assert mask_of(f) == m0, "a roll frame's outline differs from frame 0's"
        out += bits_of(f)
    for f in blur:
        out += mask_of(f) + bits_of(f)
    return bytes(out)


# --------------------------------------------------------------------------
# the cover: what a ball on the floor is drawn under (FLIPPER-SPEC 60)
# --------------------------------------------------------------------------
COVER_JSON = PLAN / "art/eh-cover.json"
PLATES = {"vga": "eh-vga-plate.png", "cga": "eh-cga-plate.png", "herc": "eh-herc-plate.png"}
_COVER = {}


def cover_bits(card):
    """The card's cover layer (sim/ffcover.py wrote it beside the plates): a
    numpy bool a pixel of the card's plate, or None when the table has none.
    REFUSED when the layer is not the one its record describes, or was made
    for another plate than the one this build packs: a cover bit that is not
    the rail's pixel punches a hole of floor into the ball."""
    if card in _COVER:
        return _COVER[card]
    import hashlib
    import json
    import numpy as np
    from PIL import Image
    if not COVER_JSON.exists():
        _COVER[card] = None
        return None
    rec = json.loads(COVER_JSON.read_text())["cards"][card]
    md5 = lambda a: hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()   # noqa: E731
    plate = np.array(Image.open(PLAN / "art" / PLATES[card]))
    if rec["plate"] != PLATES[card] or md5(plate) != rec["plate_md5"]:
        raise SystemExit("fftable: the %s cover layer was made for another plate than art/%s "
                         "(run docs/plans/floppy-flipper/sim/ffcover.py)" % (card, PLATES[card]))
    a = np.array(Image.open(PLAN / "art" / rec["file"]).convert("L")) != 0
    if list(a.shape[::-1]) != rec["size"] or a.shape[::-1] != plate.shape[1::-1] \
            or md5(np.packbits(a, axis=1)) != rec["bits_md5"] or int(a.sum()) != rec["pixels"]:
        raise SystemExit("fftable: art/%s is not the layer art/eh-cover.json describes" % rec["file"])
    _COVER[card] = a
    return a


ZONES = 3                                         # the zones a table's cover may be kept in (FFCV_ZONES at most): the
#                                                   fewest that are smaller than the table with the biggest cover's


def more_zones(fine, most, tall):
    """The lines a cover is kept in when two zones are too many bytes (FLIPPER-SPEC 114): [(first line, past,
    first address, past, where its gap begins, ends - or None, None)], `most` at the most, the fewest bytes, a
    zone's own record among them. NONE IS SHORTER THAN THE BALL (`tall` lines), so one never lies in three: a
    zone more under it is its set-up again. Lines with no cover are in none."""
    import numpy as np
    pad, step = A["FFCV_PAD"], 2
    h = fine.shape[0] // step
    rows = (fine != 0).reshape(h, step, -1).any(1)

    def shape(cols):
        nz = np.nonzero(cols)[0]
        x0, x1 = int(nz[0]), int(nz[-1]) + 1
        full = (x1 - x0 + pad, x0, x1, None, None)
        if len(nz) < 2:
            return full
        d = np.diff(nz)
        k = int(d.argmax())
        a, b = int(nz[k]) + 1, int(nz[k + 1])
        return min(full, (x1 - x0 - (b - a) + 2 * pad, x0, x1, a, b), key=lambda v: v[0]) if b - a > 2 * pad + 2 else full
    far = 1 << 30
    cost, form = np.full((h, h + 1), far), {}
    for i in range(h):
        if not rows[i].any():
            continue
        acc = np.zeros(rows.shape[1], bool)
        for j in range(i, h):
            acc = acc | rows[j]
            if rows[j].any() and (j + 1 - i) * step >= tall:
                form[i, j + 1] = shape(acc)
                cost[i, j + 1] = form[i, j + 1][0] * step * (j + 1 - i) + 16 + A["FFCZ_SIZE"]
    best, frm = [[0] + [0 if not rows[:j].any() else far for j in range(1, h + 1)]], []
    for k in range(most):
        now, src = [0], [None]
        for j in range(1, h + 1):
            v, s = (now[j - 1], None) if not rows[j - 1].any() else (far, None)
            if rows[j - 1].any():
                c = np.array(best[k][:j]) + cost[:j, j]
                i = int(c.argmin())
                v, s = int(c[i]), i
            now.append(v)
            src.append(s)
        best.append(now)
        frm.append(src)
    if best[most][h] >= far:                      # (a cover shorter than the ball, or a piece of it)
        assert tall > step
        return more_zones(fine, most, step)
    out, j, k = [], h, min(range(1, most + 1), key=lambda n: best[n][h])
    while j and k:
        s = frm[k - 1][j]
        if s is None:
            j -= 1
            continue
        out.append((s * step, j * step) + form[s, j][1:])
        j, k = s, k - 1
    return out[::-1]


def cover_block(card):
    """-> (the card's cover block, FFCV_*: its head, the near map, the packed
    lines; a dict of what it is, for the report) or (b"", None).

    THE FINE MAP is the cover in the card's own bytes - on the VGA bit p of
    a byte is the address's pixel p, which is plane p - over the addresses
    and lines that hold some. The video module unpacks it into its own
    segment, FFCV_PAD empty bytes after every line and before the first: a
    ball's box is FFCV_BOXW addresses at most, so one that hangs off either
    side of the map reads nothing there and nothing is clipped across.
    THE NEAR MAP answers the usual image in one look: a bit for every address
    and every 4 lines of the table, set where a box that BEGINS there - six
    addresses, the tallest frame's lines and the 3 the 4 lines hide - holds a
    cover byte."""
    import numpy as np
    cov = cover_bits(card)
    if cov is None or not cov.any():
        return b"", None
    h, w = cov.shape
    per = w // 80
    assert w == 80 * per and per in (4, 8)
    cells = cov.reshape(h, 80, per)
    if card == "vga":
        wt = [1 << p for p in range(4)]
    elif card == "cga":
        wt = [3 << (6 - 2 * p) for p in range(4)]
    else:
        wt = [0x80 >> p for p in range(8)]
    fine = (cells * np.array(wt, dtype=np.uint16)).sum(2).astype(np.uint8)
    ys, xs = np.nonzero(fine)
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
    pad = A["FFCV_PAD"]
    # THE ZONES (FLIPPER-SPEC 60.7). One zone is every address from x0 to x1
    # on every line. Two: the lines down to yt whole, and below them the two
    # sides alone - [x0, xa) and [xb, x1), a pad between - where no line has
    # cover from xa to xb. The split that keeps the fewest bytes is taken
    full = x1 - x0 + pad
    best = (full * (y1 - y0), None)
    for yt in range(y0, y1):
        cols = fine[yt:y1, x0:x1].any(0)
        gap, run = (0, 0), 0
        for i, c in enumerate(list(cols) + [True]):
            if c:
                if run > gap[1] - gap[0]:
                    gap = (i - run, i)
                run = 0
            else:
                run += 1
        xa, xb = x0 + gap[0], x0 + gap[1]
        if xb - xa > 2 * pad + 2:
            size = full * (yt - y0) + (x1 - x0 - (xb - xa) + 2 * pad) * (y1 - yt)
            if size < best[0]:
                best = (size, (yt, xa, xb))
    never = 0x7FFF
    if best[1] is None:
        zones = [dict(y0=y0, y1=y1, stride=full, xl=x0, mid=never, split=never, xr=x0, place=lambda a: a - x0)]
    else:
        yt, xa, xb = best[1]
        fold = xb - (xa - x0 + pad)               # a right-hand address less this is its place
        zones = []
        if yt > y0:
            zones.append(dict(y0=y0, y1=yt, stride=full, xl=x0, mid=never, split=never, xr=x0,
                              place=lambda a: a - x0))
        zones.append(dict(y0=yt, y1=y1, stride=x1 - x0 - (xb - xa) + 2 * pad, xl=x0, mid=xa, split=xb - pad,
                          xr=fold, place=lambda a, xa=xa, fold=fold: a - x0 if a < xa else a - fold))
    if ZONES > 2:
        zones = []
        roll, blur, _, _ = ball_pixels(card)
        for a, b, xl, xr, ga, gb in more_zones(fine, ZONES, max(len(roll[0]), len(blur[0]))):
            if ga is None:
                zones.append(dict(y0=a, y1=b, stride=xr - xl + pad, xl=xl, mid=never, split=never, xr=xl, place=lambda v, xl=xl: v - xl))
                continue
            fold = gb - (ga - xl + pad)
            zones.append(dict(y0=a, y1=b, stride=xr - xl - (gb - ga) + 2 * pad, xl=xl, mid=ga, split=gb - pad, xr=fold,
                              place=lambda v, xl=xl, ga=ga, fold=fold: v - xl if v < ga else v - fold))
    assert len(zones) <= ZONES <= A["FFCV_ZONES"]
    unpacked = pad + sum(z["stride"] * (z["y1"] - z["y0"]) for z in zones)
    room = A["FFCV_FINE" + card[0].upper()]
    if unpacked > room:
        raise SystemExit("fftable: the %s cover is %d bytes unpacked; its video module keeps %d (FFCV_FINE%s)"
                         % (card, unpacked, room, card[0].upper()))
    roll, blur, _, _ = ball_pixels(card)
    tall = max(len(roll[0]), len(blur[0]))
    bw = A["FFCV_BOXW"]
    assert A["FFCV_PAD"] == bw - 1 and max(len(roll[0][0]), len(blur[0][0])) + per - 1 <= bw * per
    nb = A["FFCV_NEARB"]
    assert nb == 16 and h % 4 == 0
    anyb = fine != 0
    # a box beginning at (address a, line y) holds cover: any of [a, a+bw) x [y, y+tall)
    acc = np.zeros((h + tall + 3, 80 + bw), bool)
    acc[:h, :80] = anyb
    box = np.zeros((h, 80), bool)
    for dy in range(tall + 3):                    # (+3: the lines of a near row)
        for dx in range(bw):
            box |= acc[dy:dy + h, dx:dx + 80]
    allrows = box[0::4]                           # the row's first line reaches the rest
    live = np.nonzero(allrows.any(1))[0]
    ny0, nyh = 4 * int(live.min()), 4 * int(live.max() - live.min() + 1)
    near_rows = allrows[ny0 // 4:(ny0 + nyh) // 4]   # (only the lines a box can reach the map from)
    wide = np.zeros((len(near_rows), 8 * nb), bool)
    wide[:, :80] = near_rows
    near = np.packbits(wide, axis=1, bitorder="little").tobytes()
    assert len(near) == nb * (nyh // 4)
    rows = bytearray()
    spans = 0
    for z in zones:
        above = None
        for y in range(z["y0"], z["y1"]):
            begun = len(rows)
            nz = np.nonzero(fine[y])[0]
            runs = []                             # [place in the line, bytes]
            for x in nz.tolist():
                at = z["place"](x)
                assert 0 <= at < z["stride"] - pad, "a cover byte outside its zone's layout"
                if runs and at - (runs[-1][0] + len(runs[-1][1])) <= 2 and at >= runs[-1][0] + len(runs[-1][1]):
                    runs[-1][1] += bytes(at - (runs[-1][0] + len(runs[-1][1]))) + bytes([int(fine[y, x])])
                else:
                    runs.append([at, bytes([int(fine[y, x])])])
            assert len(runs) < A["FFCV_AGAIN"]
            rows.append(len(runs))
            for at, data in runs:
                assert len(data) < 256
                rows += bytes([at, len(data)]) + data
            spans += len(runs)
            line = bytes(rows[begun:])
            if line == above and len(line) > 1 and len(zones) > A["FFCV_MAXZ"]:      # (a table of one or two zones is as it was)
                rows[begun:] = bytes([A["FFCV_AGAIN"]])
            above = line
    zrec = b"".join(struct.pack("<HHHHHHH", z["y0"], z["y1"] - z["y0"], z["stride"], z["xl"], z["mid"],
                                z["split"], z["xr"]) for z in zones)
    zrec += bytes(max(0, A["FFCV_MAXZ"] * A["FFCZ_SIZE"] - len(zrec)))
    head = struct.pack("<HHHH", ny0, nyh, A["FFCV_ZONE"] + len(zrec) + len(near), len(zones)) + zrec
    assert len(zones) > A["FFCV_MAXZ"] or len(head) == A["FFCV_NEAR"] == A["FFCV_ZONE"] + A["FFCV_MAXZ"] * A["FFCZ_SIZE"]
    blk = head + near + bytes(rows)
    blk += bytes(len(blk) & 1)
    info = dict(pixels=int(cov.sum()), addresses=int(anyb.sum()), y0=y0, y1=y1, x0=x0, x1=x1,
                zones=[{k: v for k, v in z.items() if k != "place"} for z in zones],
                whole=pad + full * (y1 - y0), unpacked=unpacked, near=len(near),
                near_set=int(near_rows.sum()), near_cells=near_rows.size, ny0=ny0, nyh=nyh, packed=len(rows), runs=spans,
                block=len(blk), tall=tall)
    return blk, info


# --------------------------------------------------------------------------
# the camera record, a card at a time
# --------------------------------------------------------------------------
# THE CUT (the rule's step 9) is the VGA's alone: there a new view is a start
# address. A ring card would write its whole view - 96 rows, 400k clocks, on
# the CGA and 78 rows, 620k, on the Hercules: three frames of a picture half
# written - so on those a ball that was MOVED (nothing in play moves one: a
# held ball's next place is where the view already goes) is gone after at
# the fourth speed, as a ball at the screen's edge is. A line no table has:
NOCUT = 0x7000


def card_desc(card):
    """A card's numbers, as a dict (the model in ffe1.py reads them, and
    tests/flipper/ffcam.py the camera's) - every length in CARD lines.

    THE CAMERA is the owner's DEAD ZONE (sim/CAMERA.md; FLIPPER-SPEC 49). The
    rule's numbers are the VGA's, a view of 200 lines at 35 frames a second:
    the zone lines 50 to 150, the screen's edge 10, EDGE 24, the steps 2, 4,
    8 and 16 lines a frame, CHASE 24, TURN 12 frames, the cut 40 lines out.
    A LENGTH is scaled to the card's lines and a SPEED to its lines AND its
    frames (a frame is 1/35, 1/30 and 1/25 s), in whole scroll rows; a card
    whose ring cannot gain the rows of a speed has the fastest it can, and
    its chase starts EARLIER instead (`fastu`, `edgeu`).

      cam1, cam2   the speeds at half refresh and at every refresh (half of
                   them an image, and TURN twice as many images), in whole
                   rows; cam3 at every refresh with the fine scroll, where a
                   row's lines need not move together (FLIPPER-SPEC 101.4):
        s          the rule's 2, 4, 8, 16
        up, dn     the card's TOP SPEED each way: the rule's CHASE, and the
                   move for a held ball or a clip
        fastu, fastd   lines an image: a ball faster than this is chased
                   (step 7) when it is within edgeu, edged of that edge
        tv         a ball faster than this may turn the camera back (step 8)
        turn       images before a move against the last
        row        lines: every speed and every place the view goes to is a
                   multiple of it
    """
    def cam(s, up, dn, fastu, fastd, tv, turn, row=1):
        return dict(s=s, up=up, dn=dn, fastu=fastu, fastd=fastd, tv=tv, turn=turn, row=row)
    if card == "herc":
        # 312 lines of 936 at 25 frames a second, a row 4 lines. A row gained
        # is 8.0k clocks (FLIPPER-SPEC 10), and more when the picture must
        # first be brought up to date for a sprite: SEVEN rows an image is
        # the top speed. Eight was the old camera's chase, which was rare;
        # as this camera's fourth speed it was one image in eight (58k to
        # 92k clocks of a 188k frame), and of twelve late frames in a
        # replayed 768 nine were late by under 6k - less than a row
        # (FLIPPER-SPEC 50). 28 lines an image is short of the rule's 16
        # here (16 x 1.56 x 35/25 = 35), far short of its CHASE (52), and
        # the model's fastest ball is 43. So the chase is the fourth speed
        # begun EARLY: a ball faster than 24 lines an image in the HALF of
        # the view it is heading out of, where the rule waits for one faster
        # than the camera 24 lines from the edge. 120,000 images of the
        # model's autoplay: never out of view.
        return dict(tlines=HROWS, view=312, rowl=4, top=0, maxline=HROWS - 312,
                    zt=78, zb=234, near=16, edgeu=156, edged=156, cut=NOCUT, keep=44, show=12,
                    cam1=cam([4, 8, 16, 28], 28, 28, 24, 24, 8, 9, 4),
                    cam2=cam([4, 4, 8, 16], 16, 16, 12, 12, 4, 18, 4),
                    cam3=cam([2, 4, 8, 14], 14, 14, 12, 12, 4, 18, 2),
                    slack=0, topg=0, yk=int(round(936 / 720 * 65536)),
                    # (ART: CLIPS-RULE's 6 lines are 9.4 here - three whole rows)
                    art=12, dres=DRES[card], dmode=1, disp=[(x // 4, herc_line(y)) for x, y in DISPLAYS])
    d = dict(tlines=LINES, view=200, rowl=1, top=0, maxline=LINES - 200,
             zt=50, zb=150, near=10, edgeu=24, edged=24, cut=40, keep=28, show=8,
             cam1=cam([2, 4, 8, 16], 24, 24, 16, 16, 4, 12),
             cam2=cam([1, 2, 4, 8], 12, 12, 8, 8, 2, 24),
             cam3=cam([1, 2, 4, 8], 12, 12, 8, 8, 2, 24),
             slack=0, topg=0, yk=int(round(600 / 720 * 65536)),
             art=6, dres=DRES[card], dmode=1, disp=[(x // 4, y) for x, y in DISPLAYS])
    # (dmode: EVERY OTHER LINE on every card, the VGA too since 2026-12-23 - the
    # owner: "it saves some cycles, and it looks/feels like a purposeful design
    # choice (for a display) instead of like a performance one")
    if card == "cga":
        # 30 frames a second, a row 2 lines - and THE VIEW IS 96 ROWS, 192
        # LINES, centred in the mode's 200 as the Hercules's field is in its
        # 348 (apps/flipper/ffcga.asm). The ring is 8,192 bytes a bank and a
        # row is 80: with 100 rows shown the slack held 2 rows, two more went
        # in after the sync, and the view moved 8 lines an image - under
        # which the model's ball (23 lines an image at its fastest, 17 to 19
        # off a flipper) was out of the view on 5% of the images it was in
        # play (one image in twenty). Four rows fewer shown is 6 rows of
        # slack: 8 rows an image going UP (6 and the 2 after the sync, 4.2k
        # clocks a row), so the rule's 16 - its CHASE cannot be had that way,
        # and is 16 begun early: a ball rising faster than 12 lines an image
        # in the view's upper half. Going DOWN the rows the slack has no room
        # for are the view's last and the beam is 60k clocks from them: 12
        # rows, the rule's 24. 120,000 images of the model's autoplay: never
        # out of view.
        d.update(view=192, rowl=2, maxline=LINES - 192, zt=48, zb=144, edgeu=96, cut=NOCUT,
                 cam1=cam([2, 4, 8, 16], 16, 24, 12, 16, 4, 10, 2),
                 cam2=cam([2, 2, 4, 8], 8, 12, 6, 8, 2, 20, 2),
                 cam3=cam([1, 2, 4, 8], 8, 12, 6, 8, 2, 20),
                 slack=12, topg=16)
    return d


def desc_chunk(card, cov=0):
    """cov: where the card's cover block is in the chunk it rides (FFP_COV)."""
    d = card_desc(card)
    b = bytearray(A["FFP_SIZE"])
    w = lambda off, v: struct.pack_into("<H", b, off, v)   # noqa: E731
    rowl = d["rowl"]
    w(A["FFP_TLINES"], d["tlines"]); w(A["FFP_VIEW"], d["view"]); w(A["FFP_ROWL"], rowl)
    assert d["top"] % rowl == 0 and d["maxline"] % rowl == 0 and d["maxline"] <= d["tlines"] - d["view"]
    assert 0 < d["near"] < d["zt"] < d["zb"] < d["view"] - d["near"]
    for n in ("maxline", "top", "zt", "zb", "near", "edgeu", "edged", "cut", "keep", "show", "slack", "topg"):
        w(A["FFP_" + n.upper()], d[n])
    for key, c in (("FFP_CAM1", d["cam1"]), ("FFP_CAM2", d["cam2"]), ("FFP_CAM3", d["cam3"])):
        o = A[key]
        s, rowl = c["s"], c["row"]
        assert d["rowl"] % rowl == 0 and rowl in (1, 2, 4)
        # the steps are whole rows and climb; no step is past the card's top
        # speed either way, so the rule's "never past the zone's edge" is the
        # only thing that slows one; the speeds fit the 1/256 line compare
        assert len(s) == 4 and all(v % rowl == 0 and v > 0 for v in s + [c["up"], c["dn"]])
        assert all(x <= y for x, y in zip(s, s[1:])) and s[3] <= min(c["up"], c["dn"]) < 128
        assert d["slack"] == 0 or d["slack"] % d["rowl"] == 0
        for i in range(4):
            w(o + A["FFPC_S"] + 2 * i, s[i])
        w(o + A["FFPC_UP"], c["up"]); w(o + A["FFPC_DN"], c["dn"])
        w(o + A["FFPC_FASTU"], c["fastu"] * 256); w(o + A["FFPC_FASTD"], c["fastd"] * 256)
        w(o + A["FFPC_TV"], c["tv"] * 256); w(o + A["FFPC_TURN"], c["turn"])
        w(o + A["FFPC_ROW"], rowl)
    struct.pack_into("<I", b, A["FFP_YK"], d["yk"])
    w(A["FFP_RATE"], RATES[card]); w(A["FFP_FPS"], FPS[card])
    w(A["FFP_DRES"], d["dres"]); w(A["FFP_DMODE"], d["dmode"]); w(A["FFP_DPOSE"], DPOSE[card])
    w(A["FFP_DSHIFT"], DSHIFT[card])
    w(A["FFP_DLINES"], 72 if card == "herc" else 48)  # (the modules' FV_DLINES)
    assert d["art"] % d["rowl"] == 0
    w(A["FFP_ART"], d["art"])
    for i, (x, y) in enumerate(d["disp"]):
        assert y % d["rowl"] in (0, 2) or card == "herc"
        w(A["FFP_DISP"] + 4 * i, x); w(A["FFP_DISP"] + 4 * i + 2, y)
    w(A["FFP_COV"], cov)
    return bytes(b)


# --------------------------------------------------------------------------
# the palette and its cycles (VGA)
# --------------------------------------------------------------------------
# (base, length, turn, period in frames): PALETTE.md's six cycles. turn +1
# winds DOWN the indices, 0xFF up - the probe's convention (tests/ffprobe).
CYCLES = [(184, 16, 1, 3), (200, 8, 0xFF, 3), (208, 8, 1, 3),
          (216, 8, 0xFF, 3), (224, 8, 0xFF, 3), (232, 8, 0xFF, 6)]
ALIGN = 1024                                     # a stored chunk starts on this (OSAPI_FILE_READ_SEQ)
PAL_WINDOW = 49                                  # colours one blanking window takes (probe P3)


def pal_chunk(pal):
    """768 DAC bytes, a count, then 6 bytes a cycle: base, length, turn,
    period, the frame in its period it steps on, 0. The steps are spread so
    no frame owes one window more than PAL_WINDOW colours."""
    # (ffehf.inc ffe_disk speaks to the first of them, the disk's, and gives it back its own)
    rest = [int(re.search(r"^FFE_%s\s+equ (\d+)" % n, (ROOT / "apps/flipper/ffehf.inc").read_text(), re.M).group(1))
            for n in ("CYT", "CYP")]
    if CYCLES and CYCLES[0][1:] != (16, rest[0], rest[1] // 2):
        raise SystemExit("fftable: CYCLES' first is not the disk ffehf.inc's FFE_CYT and FFE_CYP describe")
    pal = bytearray(pal)
    pal[64 * 3:80 * 3] = ball_palette()
    load = {}
    out = bytearray(pal) + bytes([len(CYCLES)])
    for base, n, turn, period in CYCLES:
        best = min(range(period), key=lambda ph: max(
            load.get(f, 0) + (n if f % period == ph else 0) for f in range(6)))
        for f in range(6):
            if f % period == best:
                load[f] = load.get(f, 0) + n
        out += bytes([base, n, turn, period, best, 0])
    worst = max(load.values(), default=0)
    if worst > PAL_WINDOW:
        raise SystemExit("fftable: a frame owes %d palette colours; a blanking window takes %d"
                         % (worst, PAL_WINDOW))
    return bytes(out), worst


# --------------------------------------------------------------------------
# E1's scripted path (a development chunk): world pixels, world lines, and a
# speed in pixels a displayed frame at half refresh
# --------------------------------------------------------------------------
PATH = [((118, 552), 2), ((60, 500), 4), ((18, 420), 20), ((18, 140), 8), ((60, 40), 6),
        ((240, 40), 8), ((282, 140), 16), ((282, 380), 3), ((200, 300), 2), ((100, 300), 5),
        ((150, 182), 1), ((170, 200), 20), ((150, 470), 6)]
POLE0 = (0.55, -0.45, 0.70)


def fx(v):
    return int(round(v * ONE)) & 0xFFFF


def path_segments():
    """[(halfsteps, x0, y0, hvx, hvy, tx, ty, c1, s1, c2, s2, speed, dir)] in
    square units; the path closes on its first point."""
    out = []
    for i, ((x, y), speed) in enumerate(PATH):
        nx, ny = PATH[(i + 1) % len(PATH)][0]
        x0, y0, x1, y1 = x, y * ASPECT, nx, ny * ASPECT
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(round(d / speed)))
        step = d / n                              # square units a full step
        tx, ty = (x1 - x0) / d, (y1 - y0) / d
        th = step / 8.0                           # the ball's radius is 8
        dirk = int(round(math.atan2(ty, tx) / (2 * math.pi / 8))) % 8
        out.append((2 * n, int(round(x0)), int(round(y0)),
                    int(round((x1 - x0) / n * 128)) & 0xFFFF,
                    int(round((y1 - y0) / n * 128)) & 0xFFFF,
                    fx(tx), fx(ty), fx(math.cos(th)), fx(math.sin(th)),
                    fx(math.cos(th / 2)), fx(math.sin(th / 2)),
                    min(255, int(round(step))), dirk))
    return out


def path_chunk():
    segs = path_segments()
    n = math.sqrt(sum(v * v for v in POLE0))
    out = bytearray(struct.pack("<H3H", len(segs), *[fx(v / n) for v in POLE0]))
    for s in segs:
        out += struct.pack("<11HBB", *s)
        assert len(out) % 2 == 0
    assert A["FFA_SSIZE"] == 24 and A["FFA_SEG"] == 8
    return bytes(out)


# --------------------------------------------------------------------------
# the physics: the MODEL's own numbers, read from docs/plans/floppy-flipper/
# sim/ every build (FLIPPER-SPEC 6.9). Nothing here is typed in twice.
# --------------------------------------------------------------------------
RATES = {"vga": 140, "cga": 120, "herc": 100}    # steps a second (ffsim.py)
FPS = {"vga": 35, "cga": 30, "herc": 25}         # displayed frames a second
_SIM = {}


def simmods():
    """(ffsim, the compiled table): the model and what it plays."""
    if "m" not in _SIM:
        import importlib.util
        sim = PLAN / "sim"
        if str(sim) not in sys.path:
            sys.path.append(str(sim))            # (after tools/: `fftable` stays ours)
        import ffsim
        spec = importlib.util.spec_from_file_location("ffsimtable", sim / "fftable.py")
        st = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(st)
        _SIM["m"] = (ffsim, st.load())
    return _SIM["m"]


def sim(card):
    """A fresh ffsim.Sim at the card's step rate: the reference the guest's
    port is compared with (tests/flipper/ffe2.py)."""
    ffsim, table = simmods()
    return ffsim.Sim(table, ffsim.build_constants(RATES[card]))


def model_check():
    """The model's formats the engine's source repeats by NAME - its events,
    input bits, states, materials and grid - must be what ffabi.inc says."""
    ffsim, t = simmods()
    bad = []
    for n in A["FFEV_ORDER"]:
        if getattr(ffsim, "EV_" + n, None) != A["FFEV_" + n]:
            bad.append("EV_" + n)
    if len(A["FFEV_ORDER"]) != len(ffsim.EV_NAMES):
        bad.append("the number of events")
    for a, b in (("FFI_LEFT", "K_LEFT"), ("FFI_RIGHT", "K_RIGHT"), ("FFI_PLUNGE", "K_PLUNGE"),
                 ("FFI_NL", "K_NL"), ("FFI_NR", "K_NR"), ("FFI_NU", "K_NU"),
                 ("FFST_PLAY", "ST_PLAY"), ("FFST_HOLE", "ST_HOLE"), ("FFST_WORM", "ST_WORM"),
                 ("FFST_DRAINED", "ST_DRAINED"), ("FFST_OVER", "ST_OVER"),
                 ("FFMAT_WALL", "MAT_WALL"), ("FFMAT_RUBBER", "MAT_RUBBER"), ("FFMAT_KICK", "MAT_KICK")):
        if A[a] != getattr(ffsim, b):
            bad.append(b)
    if (t["cols"], t["rows"], t["reg_cols"], t["reg_rows"], t["cell"]) != (160, 300, 80, 150, [2, 2]):
        bad.append("the grid (the engine's cell and region lookups are for 160 x 300 and 80 x 150)")
    if bad:
        raise SystemExit("fftable: ffsim.py and apps/flipper/ffabi.inc disagree on: " + ", ".join(bad))


def konst_chunk(card):
    ffsim, _ = simmods()
    K = ffsim.build_constants(RATES[card])
    vals = dict(K, STEPS=RATES[card] // FPS[card],
                SWING0=K["SWING"][0], SWING1=K["SWING"][1], SWING2=K["SWING"][2], SWING3=0)
    out = bytearray()
    for i, v in enumerate(K["PL_V"]):            # the sixteen launches, a word each
        vals["PL_V%d" % i] = v
    assert len(K["PL_V"]) == 16 and K["PL_STEP"] == 4 * K["PL_SUB"] and K["PL_MAX"] == 16 * K["PL_SUB"]
    for n in A["FFQ_ORDER"]:
        if n not in vals:
            raise SystemExit("fftable: ffabi.inc names the constant %s; ffsim.build_constants() has none" % n)
        if not 0 <= vals[n] <= 0xFFFF:
            raise SystemExit("fftable: the constant %s = %d does not fit a word" % (n, vals[n]))
        out += struct.pack("<H", vals[n])
    used = set(A["FFQ_ORDER"]) | {"SWING", "RATE", "PL_V"}
    # FBOX_FIT is ported (ffphys.inc ffp_setup builds either box from the
    # constants here, FLIPPER-SPEC 25): the engine follows the model's switch
    if K.get("CAP_SCALE"):
        raise SystemExit("fftable: the model has CAP_SCALE on, and the engine's strike "
                         "(apps/flipper/ffphys.inc) is the model with it off")
    if K["FBOX"] > 32000 - 256 or K["FBOX_PAD"] > 8192:
        raise SystemExit("fftable: FBOX or FBOX_PAD is past what the engine's 16-bit box test holds")
    extra = sorted(set(K) - used)
    if extra:
        raise SystemExit("fftable: the model has constants the engine does not read: %s "
                         "(add them to ffabi.inc's FFQ list, and to the port)" % ", ".join(extra))
    return bytes(out)


def props_chunk():
    """FFC_PROPS: the fixed record (FFO_*), then the patches' bytes."""
    ffsim, t = simmods()
    D, R = t["data"], t["regions"]
    w, d = (lambda v: struct.pack("<H", v & 0xFFFF)), (lambda v: struct.pack("<i", v))
    blobs = bytearray()

    def patch(p):
        off = A["FFO_SIZE"] + len(blobs)
        blobs.extend(D[p["blob"]])
        return w(p["cx0"]) + w(p["cy0"]) + w(p["cw"]) + w(p["ch"]) + w(off)
    gate = [p for p in t["patches"] if p["kind"] == "gate"]
    drops = [p for p in t["patches"] if p["kind"] != "gate"]
    assert len(gate) == 1 and len(drops) == 7 and len(t["flippers"]) == 3
    fl = b""
    for f in t["flippers"]:
        fl += (d(f["px"]) + d(f["py"]) + w(f["len"]) + w(f["rest"]) + w(f["dir"]) + w(f["rb"])
               + w(f["rt"]) + w(f["taper"]) + w(f["tsin"]) + w(f["tcos"])
               + w(ffsim.K_LEFT if f["key"] == "L" else ffsim.K_RIGHT))
    vals = dict(
        FLIP=fl + bytes(A["FFF_SIZE"]), HOLE_X=d(t["hole"]["x"]), HOLE_Y=d(t["hole"]["y"]),
        WORM=b"".join(d(k["x"]) + d(k["y"]) + w(k["ox"]) + w(k["oy"]) for k in t["worms"]),
        MOON_R=w(t["moon"]["r"]), MOON_POS=b"".join(d(x) + d(y) for x, y in t["moon"]["pos"]),
        PL_X=d(t["plunger"]["x"]), PL_RESTY=d(t["plunger"]["rest_y"]),
        RAMP_DX=w(t["ramp"]["dx"]), RAMP_DY=w(t["ramp"]["dy"]),
        RAMP_ENDY=d(t["ramp"]["end_y"]), RAMP_CROSSY=d(t["ramp"]["cross_y"]),
        SLOW=b"".join(d(v) for v in t["slow_zone"]),
        COLS=w(t["cols"]), ROWS=w(t["rows"]),
        GATE=patch(gate[0]), DROPS=b"".join(patch(p) for p in drops),
        BANK=(w(min(p["cx0"] for p in drops)) + w(min(p["cy0"] for p in drops))
              + w(max(p["cx0"] + p["cw"] for p in drops)) + w(max(p["cy0"] + p["ch"] for p in drops))),
        PAD=b"\0")
    out = bytearray()
    for n, size in A["FFO_ORDER"]:
        b = bytes([R[n[2:]]]) if n.startswith("R_") else b"\0" * size if n.startswith("PAD") else vals[n]
        assert len(b) == size, "FFO_%s is %d bytes in ffabi.inc and %d here" % (n, size, len(b))
        out += b
    assert len(out) == A["FFO_SIZE"]
    assert t["cell"] == [2, 2] and t["cols"] * t["rows"] == A["FFT_MAPB"]
    return bytes(out + blobs)


def trig_chunk():
    ffsim, t = simmods()
    out = b"".join(struct.pack("<h", v) for v in ffsim.SIN) + bytes(ffsim.ATAN)
    out += b"".join(struct.pack("<h", n[0]) for n in t["normals"])
    out += b"".join(struct.pack("<h", n[1]) for n in t["normals"])
    assert len(out) == A["FFG_SIZE"]
    return out


def coll_chunks():
    """Level 0's map; level 1's with the regions grid after it."""
    _, t = simmods()
    D = t["data"]
    assert len(D["map0"]) == A["FFT_MAPB"] == len(D["map1"]) and len(D["regions"]) == A["FFT_REGB"]
    return bytes(D["map0"]), bytes(D["map1"]) + bytes(D["regions"])


# --------------------------------------------------------------------------
# the display (FLIPPER-SPEC 15)
# --------------------------------------------------------------------------
DISPLAYS = [(80, 158), (88, 448)]                # the two glass displays: x, y (ehlayout)
# THE RESERVE, PIT counts (4 clocks): what a frame still has to do AFTER the
# display's write (which follows the rows the view gains), at the 95th centile
# of each part as measured (FLIPPER-SPEC 12.6, 14: compose, flip and rows
# after the sync, palette, ball write, sound) - and what two flippers' change
# of pose adds in a frame that has one (FLIPPER-SPEC 13, the worst).
DRES = {"vga": 17500, "cga": 14000, "herc": 18000}
DPOSE = {"vga": 6000, "cga": 13000, "herc": 19500}
# a unit: fd_write's own 86 to 218 clocks (P6), and on the Hercules a dot
# row's three lines to the ring as whole 4-line rows, about as much again
DSHIFT = {"vga": 6, "cga": 6, "herc": 7}
CLIPS = ["blackhol", "jackpot", "launch", "lock", "singular", "tilt", "wormhole"]
assert CLIPS == sorted(CLIPS, key=lambda n: A["FFCL_" + n.upper()]) and len(CLIPS) == A["FFCL_N"], \
    "ffabi.inc's FFCL_* are not the blob's order"


def herc_line(y):
    """The first Hercules line of world line y, as ehart.hercules has it."""
    return -(-(y * 936 - 300) // 600)


def clip_blob(card=None):
    """tools/ffdmd.py's own blob of the seven clips - ONE for every card (the
    Hercules had its own, without `tilt`, riding its picture: FLIPPER-SPEC 56)."""
    import ffdmd
    blob, clips = ffdmd.build([PLAN / "clips" / (n + ".json") for n in CLIPS], quiet=True)
    # (the engine reckons a clip's frame off the model's steps at ONE rate,
    # ffeng.asm FFE_CLIPFPS: sim/CLIPS-RULE.md's twelve a second)
    assert all(m["fps"] == 12 for m, _, _ in clips), "a clip is not 12 frames a second"
    return blob


# THE DISPLAY'S WORDS (FLIPPER-SPEC 29). The score's line is ten characters of
# the 5 x 7 font; an objective or a message is TWO LINES OF SIXTEEN in the
# 3 x 5 font, which is what sim/ffui.js writes them for: its `small` pairs and
# its messages' `a` and `b` are here as they are there, but for the three the
# page has no words for (a ball served, the tilt's warning, the jackpot).
# {NAME} is a FIGURE the engine fills in (ffabi.inc's FFWC_*): one character,
# but {BONUS}, {HIGH} and {SCORE}, which run to the line's end.
MODE_SHORT = ["TIME DILATION", "GRAVITY SHIFT", "LIGHTS OUT", "HAWKING", "SPAGHETTI"]
MODE_SMALL = ["ALL SHOTS X2", "HOLE IS 10000", "RAMP ORBITS X5", "BUMPERS 500 UP", "TARGETS 2500"]
OBJECTIVES = ([("GAME OVER", "PRESS R"), ("BALL {BALL1} OVER", "BONUS {BONUS}"), ("TILT", "BALL IS LOST"),
               # (the ball climbing the lane: while it LIES on the plunger the
               # skill shot's page is up instead - sim/DISPLAY-SKILL.md)
               ("SKILL SHOT", "BLINKING LANE")]
              + [(m + " {SEC10}{SEC1}", g) for m, g in zip(MODE_SHORT, MODE_SMALL)]
              + [("LOCK IS LIT", "SHOOT THE HOLE"), ("THE HOLE IS OPEN", "SHOOT THE HOLE"),
                 ("SKILL SHOT", "BLINKING LANE"), ("SHOOT THE RAMP", "TO OPEN THE HOLE"),
                 # (the Singularity, FLIPPER-SPEC 94: {BALL1} is the probe in it, and {BONUS} what the
                 # hole pays, then the total)
                 ("PROBE {BALL1} OF 3", "HOLE PAYS {BONUS}"), ("PROBE {BALL1} OF 3", "GET READY"),
                 ("SINGULARITY", "TOTAL {BONUS}"),
                 # (the status page, which takes turns with the objective: the
                 # page's scanner line, and the best score of this sitting)
                 ("BALL {BALL} LOCK {LOCKS} X{MULT}", "HIGH {HIGH}")])
FFWF = {"ARG": 1, "ARG1": 4}
MESSAGES = {                                     # event: (flags, [(line, line) ...], clip)
    "SKILL": (0, [("SKILL SHOT", "5000")], None),
    "RAMP_DONE": (0, [("RAMP 2500", "THE HOLE IS OPEN")], None),
    "ORBIT_DONE": (1, [("LEFT ORBIT", "OTHER SIDE X2"), ("RIGHT ORBIT", "OTHER SIDE X2")], None),
    "HORIZON": (0, [("HORIZON COMPLETE", "LOCK IS LIT")], None),
    # (the third lock is the Singularity's to announce: the page says nothing)
    "LOCK": (1, [("", ""), ("PROBE 1 LOCKED", "2 MORE TO GO"), ("PROBE 2 LOCKED", "1 MORE TO GO"),
                 ("PROBE 3 LOCKED", "")], "lock"),
    "SINGULARITY": (0, [("SINGULARITY", "100000")], "singular"),
    "MODE": (1, [("", "")] + list(zip(MODE_SHORT, MODE_SMALL)), None),
    "MODE_END": (1, [("", "")] + [(m, "IS OVER") for m in MODE_SHORT], None),
    "LANES": (0, [("TOP LANES DONE", "BONUS X{MULT}")], None),
    "KICKBACK": (0, [("KICKBACK", "TARGETS RELIGHT")], None),
    "SAVED": (0, [("BALL SAVED", "SHOOT AGAIN")], None),
    "SERVE": (0, [("GET READY", "BALL {BALL}")], "launch"),
    "TILT": (0, [("TILT", "BALL IS LOST")], "tilt"),
    "OVER": (0, [("GAME OVER", "{SCORE}")], None),
    # (the jackpot-class award. Argument 1 is the Gravity Shift hole's 10,000;
    # argument 2 is the Singularity's 100,000, which comes with
    # FFEV_SINGULARITY and is that event's words and clip - so this one shows
    # for argument 1 alone, FFWF_ARG1)
    "JACKPOT": (4, [("JACKPOT", "10000")], "jackpot"),
    # (the finale's own event, by its argument: the total, a probe let go, a lit shot, the hole)
    "FINALE": (1, [("SINGULARITY", "TOTAL {BONUS}")] + [("PROBE %d OF 3" % i, "JACKPOTS ARE LIT") for i in (1, 2, 3)]
               + [(a, "JACKPOT 10000") for a in ("THE RAMP", "LEFT ORBIT", "RIGHT ORBIT", "HORIZON")]
               + [("INTO THE HOLE", "{BONUS}")], None),
    "HOLE": (None, [], "blackhol"),
    "WORM": (None, [], "wormhole"),
    "BALL_END": ("down", [], None),              # the message showing comes down
}
WARNING = ("DANGER", "ONE MORE TILTS")           # the engine's own: no event has it


def text_line(t):
    """A line of words -> FFW_COLS bytes, from the first, each {FIGURE} its code. The
    module puts it in the middle, with the figures it then has (FLIPPER-SPEC 107)."""
    out, width, tail = bytearray(), 0, False
    for part in re.split(r"(\{\w+\})", t):
        if not part:
            continue
        if part.startswith("{"):
            code = A["FFWC_" + part[1:-1]]
            out.append(code)
            tail = code >= A["FFWC_NUM"]
            width += 5 if tail else 1            # (a number: about five figures)
        else:
            assert not tail and part == part.upper() and all(32 <= ord(c) < 91 for c in part), t
            out += part.encode("ascii")
            width += len(part)
    n = A["FFW_COLS"]
    assert width <= n and len(out) <= n, t
    return bytes(out) + b" " * (n - len(out))


def skill_art():
    """The skill shot's page's pictures, from the page's own source
    (sim/ffui.js SKILL_*; sim/DISPLAY-SKILL.md): -> dict of the three cells
    (8 strings of 16 digits), the two aims (4 of 4) and the arrow (8 of 8), a
    digit a dot's level."""
    src = (PLAN / "sim/ffui.js").read_text()

    def lst(name):
        m = re.search(r"\b%s\s*[:=]\s*\[([^\]]*)\]" % name, src)
        assert m, "sim/ffui.js has no %s" % name
        return re.findall(r'"([0-3]+)"', m.group(1))
    out = dict(hollow=lst("hollow"), bright=lst("bright"), dim=lst("dim"),
               ball=lst("SKILL_BALL"), hole=lst("SKILL_HOLE"), past=lst("SKILL_PAST"))
    assert [len(out[k]) for k in ("hollow", "bright", "dim", "ball", "hole", "past")] == [8, 8, 8, 4, 4, 8]
    assert re.search(r"SKILL_X = 8, SKILL_Y = 16;", src), "the page's cells have moved (sim/ffui.js)"
    return out


def skill_cell(art_, kind, aimed):
    """A lane's cell as 8 rows of 16 levels: hollow, bright or dim, with the
    aim in it (a ball in a hollow lane, a dark disc with a bright core in the
    wanted one)."""
    rows = [[int(c) for c in r] for r in art_[kind]]
    if aimed:
        mark = art_["ball" if kind == "hollow" else "hole"]
        for r in range(4):
            rows[2 + r][6:10] = [int(c) for c in mark[r]]
    return rows


def skill_block():
    """FFW_SKILL: the page's line, its six cells and the arrow, as the canvas
    has them (four dots a byte, the first in the two high bits)."""
    art_ = skill_art()
    pk = lambda row: bytes(sum(v << (6 - 2 * i) for i, v in enumerate(row[k:k + 4]))    # noqa: E731
                           for k in range(0, len(row), 4))
    out = text_line("PLUNGE FOR")
    for aimed in (False, True):
        for kind in ("hollow", "bright", "dim"):
            out += b"".join(pk(r) for r in skill_cell(art_, kind, aimed))
    out += b"".join(pk([int(c) for c in r]) for r in art_["past"])
    assert len(out) == A["FFW_COLS"] + 6 * 32 + 16
    return out


def text_chunk():
    """FFC_SCENES #0: the objectives, the messages and what each event shows."""
    assert len(OBJECTIVES) == A["FFOB_N"] and A["FFOB_STAT"] == A["FFOB_N"] - 1
    obj = b"".join(text_line(a) + text_line(b) for a, b in OBJECTIVES)
    msgs, ev = bytearray(), bytearray(b"\xff\x00\xff" * (A["FFEV_LAST"] + 1))
    rec = 2 * A["FFW_COLS"]
    for name, (flags, lines, clip) in MESSAGES.items():
        e = 3 * A["FFEV_" + name]
        if flags == "down":
            ev[e] = 0xFE
            continue
        if lines:
            ev[e], ev[e + 1] = len(msgs) // rec, flags
            for a, b in lines:
                msgs += text_line(a) + text_line(b)
        if clip:
            ev[e + 2] = CLIPS.index(clip)
    warn = len(msgs) // rec
    msgs += text_line(WARNING[0]) + text_line(WARNING[1])
    assert len(msgs) // rec < 254
    head = struct.pack("<HHHHH", A["FFW_SIZE"], A["FFW_SIZE"] + len(obj), A["FFW_SIZE"] + len(obj) + len(msgs),
                       warn, A["FFW_SIZE"] + len(obj) + len(msgs) + len(ev))
    assert len(head) == A["FFW_SIZE"]
    return head + obj + bytes(msgs) + bytes(ev) + skill_block()


# --------------------------------------------------------------------------
# ATTRACT (FLIPPER-SPEC 64): the table track's lamp show, as its tool wrote
# it (sim/attract.json's chunk: sim/ATTRACT.md "The bytes"), and the display's
# pages behind it
# --------------------------------------------------------------------------
ATTRACT_JSON = PLAN / "sim/attract.json"


# --------------------------------------------------------------------------
# HELP (FLIPPER-SPEC 66): the table track's pages, as its tool wrote them
# (sim/help.json's chunk: sim/HELP.md "The bytes")
# --------------------------------------------------------------------------
HELP_JSON = PLAN / "sim/help.json"


def help_words():
    """The table's help pages as their tool wrote them; None: it has none, and
    H does nothing."""
    import base64
    import json
    return base64.b64decode(json.loads(HELP_JSON.read_text())["chunk"])


def help_chunk():
    """FFC_HELP, unchanged. The module reads it into its cover map's room, in
    front of the glyphs and its notes: the smallest room is the VGA's."""
    raw = help_words()
    if raw is None:
        return None
    assert raw[0] == 1 and 0 < raw[A["FFHC_N"]] < 100, "the help pages: not format 1"
    room = min(A["FFH_ROOMV"], A["FFCV_FINEC"], A["FFCV_FINEH"]) - A["FFH_TAIL"]
    if len(raw) > room:
        raise SystemExit("fftable: the help pages are %d bytes; a module's room takes %d" % (len(raw), room))
    return raw


def attract_chunk():
    """FFC_ATTRACT: the show's bytes unchanged, then byte P and P pages of
    a flag byte (1: only once a game has been played) and two lines of words."""
    import base64
    import json
    d = json.loads(ATTRACT_JSON.read_text())
    show = base64.b64decode(d["chunk"]["b64"])
    assert len(show) == d["chunk"]["bytes"] and show[0] == 1, "sim/attract.json: not format 1"
    g, o, seen, pays = show[1], 2, [], []
    if not 0 < g <= A["FFA_MAXG"]:
        raise SystemExit("fftable: the attract show has %d groups; the engine runs %d" % (g, A["FFA_MAXG"]))
    for _ in range(g):
        n, period, phase, steps, pay = show[o:o + 5]
        assert 1 <= n <= 16 and period and phase < period and steps >= 2, "sim/attract.json: a group's head"
        seen += list(show[o + 5:o + 5 + n])
        pays.append(pay)
        o += 5 + n + 2 * steps
    assert o == len(show), "sim/attract.json: the chunk's length"
    if sorted(seen) != list(range(NLAMP)):
        raise SystemExit("fftable: the attract show does not have every lamp in exactly one group")
    if sorted(pays) != list(range(1, g + 1)):
        raise SystemExit("fftable: the attract show's groups are not paid 1 to %d" % g)
    pages = d["display"]
    out = bytearray(show) + bytes([len(pages)])
    for p in pages:
        assert p["when"] in ("", "high"), p
        out += bytes([p["when"] == "high"]) + text_line(p["a"]) + text_line(p["b"])
    assert len(out) == len(show) + 1 + len(pages) * A["FFAP_SIZE"]
    return bytes(out)


# --------------------------------------------------------------------------
# the sound (FLIPPER-SPEC 14)
# --------------------------------------------------------------------------
PLAY_SONG = "Gravity Well"                       # the table's music (eh3)
SFX_MAP = ROOT / "apps/flipper/music/sfx.map"    # the music agent's: EVENT effect [priority]
SFX_STUB = {"BUMPER": "test_bump", "DRAIN": "test_fall"}   # until that file exists


def sound():
    """tools/ffmusic.py's own parts, built by its own functions: -> (the
    rider that follows the first collision map - the bank, then the songs,
    each on a paragraph - FFC_MUSIC, FFC_SFX, notes).

    THE RIDER'S ROOM is what is left of a 61,440-byte chunk after the map:
    13,440 bytes. The table's song goes in first, then the manifest's others
    in order while they fit; one that does not fit, or whose file the music
    tree does not have yet, is listed with no paragraphs (FFU_SONG 0, 0) and
    named in the build's report - the manifest's numbering is kept either way."""
    import os
    import ffmusic
    bank = ffmusic.parse_bank()
    snd = ffmusic.build_snd(bank)
    parts, names, notes = [], [], []
    for f in ffmusic.SONGS:
        path = os.path.join(ffmusic.MUSDIR, f)
        if not os.path.exists(path):
            parts.append(None); names.append(None)
            notes.append("song %s is in tools/ffmusic.py's manifest and not in the tree: left out" % f)
            continue
        song = ffmusic.parse_song(path, bank)
        parts.append(ffmusic.build_song(song, bank)); names.append(song.name)
    if PLAY_SONG not in names:
        raise SystemExit("fftable: no song named %r in tools/ffmusic.py's manifest" % PLAY_SONG)
    play = names.index(PLAY_SONG)
    base, room = A["FFT_MAPB"], 0xF000 - A["FFT_MAPB"]
    assert base % 16 == 0
    rider, where = bytearray(), {}

    def ride(key, blob):
        at = len(rider) + (-len(rider) % 16)
        if at + len(blob) > room:
            return False
        rider.extend(bytes(at - len(rider)) + blob)
        where[key] = ((base + at) // 16, (len(blob) + 15) // 16)
        return True
    assert ride("bank", snd) and ride(play, parts[play])
    for i, blob in enumerate(parts):
        if blob is not None and i != play and not ride(i, blob):
            notes.append("song %d (%s) does not fit the sound's %d bytes: left out" % (i, names[i], room))
    assert len(parts) <= A["FFU_MAXSONG"]
    stem = [f.rsplit(".", 1)[0] for f in ffmusic.SONGS]
    evm = bytearray(b"\xff\xff" * (A["FFEV_LAST"] + 1))
    if hasattr(ffmusic, "parse_sfxmap") and SFX_MAP.exists():
        # WHAT THE MUSIC DOES at an event: sfx.map's last column, the music
        # agent's (INTERFACE.md): sting=SONG, cut=SONG or cut=mode, back
        for name, no, fx, prio, music in ffmusic.parse_sfxmap(bank):
            if no is None or music == "-" or not 0 <= no <= A["FFEV_LAST"]:
                continue
            for word in music.split(","):
                k, _, v = word.partition("=")
                if k == "sting":
                    evm[2 * no] = stem.index(v)
                elif k == "cut":
                    evm[2 * no + 1] = A["FFUC_MODE"] if v == "mode" else stem.index(v)
                elif k in ("back", "mode"):
                    evm[2 * no + 1] = A["FFUC_BACK"] if k == "back" else A["FFUC_MODE"]
                else:
                    raise SystemExit("fftable: sfx.map's %s says %r" % (name, word))
    # WHAT PLAYS IS THE STATE'S (FLIPPER-SPEC 28): a mode's song while the mode
    # runs, the attract loop when the game is over, the table's song
    # otherwise - the engine works that out, so `back` and `mode` above are
    # read by nobody. An event whose `cut` names a SONG (the Singularity's)
    # has that song wanted for one pass of it, FFU_SINGT seconds
    own = [i for i in range(A["FFEV_LAST"] + 1) if evm[2 * i + 1] < A["FFUC_MODE"]]
    secs = 0
    for i in own:
        sg = ffmusic.parse_song(os.path.join(ffmusic.MUSDIR, ffmusic.SONGS[evm[2 * i + 1]]), bank)
        secs = max(secs, round(ffmusic.row_ticks(sg.groove, sg.rows)[-1] * len(sg.order) / ffmusic.TICK_HZ))
    size = A["FFU_SONG"] + 4 * len(parts)
    mus = struct.pack("<HHHHHHHH", where["bank"][0], where["bank"][1], len(parts), play, size,
                      stem.index("mdilate") if "mdilate" in stem else play,
                      stem.index("attract") if "attract" in stem else play, secs)
    assert len(mus) == A["FFU_SONG"]
    for i in range(len(parts)):
        mus += struct.pack("<HH", *where.get(i, (0, 0)))
    mus += bytes(evm)
    # an event's effect and priority: the music agent's sfx.map, packed by ITS
    # tool (EHEVM.BIN's bytes: the effect's number or FFh, the priority; a
    # priority of 0 is "the effect's own", which this makes a number, so the
    # engine can compare two events of a frame)
    sfxn = list(bank.sfx)
    sfx = bytearray(b"\xff\x00" * (A["FFEV_LAST"] + 1))
    if hasattr(ffmusic, "build_evmap") and SFX_MAP.exists():
        bad = ffmusic.sfxmap_problems(bank)
        if bad:
            raise SystemExit("fftable: " + "; ".join(bad[:4]))
        m = ffmusic.build_evmap(bank)[0]
        m = m[:len(sfx)].ljust(len(sfx), b"\xff")
        for i in range(0, len(sfx), 2):
            fx, prio = m[i], m[i + 1]
            if fx != 0xFF:
                sfx[i], sfx[i + 1] = fx, max(1, prio or bank.sfx[sfxn[fx]].prio)
    else:
        for e, x in SFX_STUB.items():
            if x in bank.sfx:
                sfx[2 * A["FFEV_" + e]:2 * A["FFEV_" + e] + 2] = bytes([sfxn.index(x), bank.sfx[x].prio or 1])
    if not SFX_MAP.exists():
        notes.append("no %s yet: the stub map (%s)" % (SFX_MAP.name, ", ".join(
            "%s -> %s" % kv for kv in SFX_STUB.items())))
    # THE ENGINE'S OWN (sfx.map's rows with no event number): a pair each, in
    # ffabi.inc's FFSO_* order, after the events'
    OWN = {"KEY_FLIP_L": "FLIPL", "KEY_FLIP_R": "FLIPR", "KEY_FLIP_DOWN": "FLIPDN", "LANE_CHANGE": "LANECHG",
           "WORMHOLE_OUT": "WORMOUT", "TILT_WARNING": "TILTWARN", "BONUS_TICK": "BONUS", "EXTRA_BALL": "EXTRA"}
    ownp = bytearray(b"\xff\x00" * A["FFSO_N"])
    if hasattr(ffmusic, "parse_sfxmap") and SFX_MAP.exists():
        for name, no, fxn, prio, _ in ffmusic.parse_sfxmap(bank):
            if no is None and name in OWN and fxn in bank.sfx:
                k = 2 * A["FFSO_" + OWN[name]]
                ownp[k], ownp[k + 1] = sfxn.index(fxn), max(1, prio or bank.sfx[fxn].prio)
    sfx += ownp
    return bytes(rider), mus, bytes(sfx), notes


# --------------------------------------------------------------------------
# the file
# --------------------------------------------------------------------------
def flip_store6():
    """The poses a Hercules keeps behind the regions grid, in that claim: none
    (640K's flippers: FLIPPER-SPEC 81)."""
    return b""


def pose_boxes6():
    """...as boxes."""
    return []


def second_ball():
    """A VGA's second ball chunk, or nothing (FLIPPER-SPEC 83)."""
    return b""


def keep_whole():
    """[(first, past) Hercules line] no claim of the picture may end in, beside
    the sprites' boxes and the displays."""
    return []


# --------------------------------------------------------------------------
# turned chunks (FLIPPER-SPEC 102.3)
# --------------------------------------------------------------------------
class Turned(bytes):
    """A chunk's bytes as they lie in memory, and the boxes in them that pack
    smaller by columns: [(bytes a row, rows, how many)], one of no width being
    `rows` bytes as they are."""
    boxes, maybe = (), False


def turned(data, boxes, maybe=True):
    """`data` as a Turned: the boxes from its first byte on, what is behind them
    plain. `maybe`: only if it is worth its seconds (grouped)."""
    out = []
    for w, h, n in boxes:
        if out and w == out[-1][0] and (not w or h == out[-1][1]):
            out[-1] = (w, h, out[-1][2] + n) if w else (0, out[-1][1] + h, 1)
        elif h and n:
            out.append((w, h, n))
    rest = len(data) - sum((w or 1) * h * n for w, h, n in out)
    assert rest >= 0, "the boxes are more than the chunk"
    t = Turned(data)
    t.boxes, t.maybe = out + ([(0, rest, 1)] if rest else []), maybe
    return t


def listed(data):
    """A chunk's bytes as they are packed: (a list of records and the boxes by columns behind it, the
    list's bytes), or as they are."""
    if not getattr(data, "boxes", None):
        return bytes(data), 0
    rec = b"".join(struct.pack("<BBH", w, n, h) for w, h, n in data.boxes)
    rec += bytes(-len(rec) % 8)
    assert len(rec) & ~A["FFDF_LIST"] == 0 and all(w < 256 and n < 256 for w, h, n in data.boxes), "a list of %d boxes" % len(data.boxes)
    out, at = bytearray(rec), 0
    for w, h, n in data.boxes:
        for _ in range(n):
            box = data[at:at + (w or 1) * h]
            out += b"".join(box[x::w] for x in range(w)) if w else box
            at += len(box)
    assert at == len(data) and unturned(out, len(rec)) == data
    return bytes(out), len(rec)


SECS = {}                                          # a stream: the seconds it takes to unpack


def packed(data):
    """A chunk as the file has it: (its stored bytes, FFDF_*)."""
    b, n = listed(data)
    z, clocks = ffpack.packed(b, BUILD / "ffpack")
    if z is None or len(z) >= len(b) and not n:
        return bytes(data), 0
    SECS[z] = clocks / 4772727
    return z, A["FFDF_PACKED"] | n


def unpacked(z, flags, n):
    """The n bytes in memory of a chunk whose directory entry has these flags (the tests read files with it)."""
    rec = flags & A["FFDF_LIST"]
    b = ffpack.unpack(z, n + rec) if flags & A["FFDF_PACKED"] else bytes(z)
    return unturned(b, rec) if rec else b


def unturned(b, n):
    """ffl_turn, on the host: n bytes of records and the boxes behind them, as rows."""
    out, at = bytearray(), n
    for i in range(0, n, 4):
        w, many, h = struct.unpack_from("<BBH", b, i)
        for _ in range(many if w else 1):
            box = b[at:at + (w or 1) * h]
            out += b"".join(box[y::h] for y in range(h)) if w else box
            at += len(box)
    return bytes(out)


def ball_boxes(card, chunk):
    """A ball chunk's frames as boxes: a ring card's each by columns, the mask of
    the roll and the masks of the blur among them; the VGA's roll frames as ONE
    box, a frame a row, where they are the disc's."""
    if card == "vga":
        n, off = struct.unpack_from("<HH", chunk, A["FFB_HEAD"] + 2)
        return [(0, off, 1), (n, A["FFB_NROLL"], 1)] if n < 256 else []
    return [(0, A["FFB_HEAD"], 1), (4, chunk[A["FFB_RH"]], A["FFB_NROLL"] + 1), (5, chunk[A["FFB_BH"]], 2 * A["FFB_NBLUR"])]


def pose_boxes(card):
    """flip_store(card)'s boxes, a ring card's."""
    return [(f["w"], f["h"], len(f["data"])) for f in sprites(card) if "lamp" not in f]


# --------------------------------------------------------------------------
# the file's groups (FLIPPER-SPEC 93.2, 102.2, 102.4)
# --------------------------------------------------------------------------
STAGE_VGA = 0xFE00                                # flipper.asm FF_SCRATCH: the VGA's staging buffer
CYL = 9                                           # a 360KB disk's cylinder, in clusters
TURN = 0.2                                        # a turn of the disk, seconds
BYTES_SEC = 20 * 1024                             # what a second of a launch is worth on the disk (the owner's trade, 2026-12-23)


def turn_secs(c):
    """What a packed chunk takes of a launch behind its read, seconds: unpacked (tools/ffpack.py's own
    reckoning), and put back into rows by ffl_turn, which was measured on MartyPC (FLIPPER-SPEC 102.5):
    clocks a byte, a column and a box, and a byte that is not turned."""
    if not c[7] & A["FFDF_LIST"]:
        return SECS.get(c[6], 0)
    return SECS[c[6]] + sum(n * (w * (22 * h + 230) + 300) if w else 13 * h for w, h, n in c[5].boxes) / 4772727


def stage(card, chunks):
    """The bytes of a card's staging buffer (flipper.asm ff_claimall)."""
    if card == "vga":
        return STAGE_VGA
    m = next(len(c[5]) for c in chunks if c[0] == A["FFC_COLL"] and c[2] == 0)
    return (m + 1024 + 511) & 0xFE00


def group_fits(card, group, size):
    """May these chunks be one read? They come to the buffer's end, whole
    clusters: as much as a cluster less a byte before them, and behind them. One
    that is unpacked at the buffer's front - what is turned, the VGA's bands, a ring
    card's first map - may cover its own packed bytes, which a stream unpacked
    down allows as long as it ends no later than they do (its tail: tools/ffpack.py),
    and so covers none that come after it."""
    n = sum(len(c[6]) for c in group)
    if -(-(ALIGN - 1 + n) // ALIGN) * ALIGN > size:
        return False
    at = size - (ALIGN - 1) - n
    for c in group:
        at += len(c[6])
        rec = c[7] & A["FFDF_LIST"]
        front = rec or c[0] == A["FFC_ART"] and card == "vga" or c[0] == A["FFC_COLL"] and c[2] == 0 and card != "vga"
        if front and rec + len(c[5]) > at:
            return False
    return True


def cylinders(at, n):
    """How many cylinders n clusters from cluster `at` of the file are in: a
    read's calls, on a disk where the file begins with a cylinder (make
    flipperdisk's 360KB and 720KB ones: cluster 5 is one's first)."""
    return (at + n - 1) // CYL - at // CYL + 1


def grouped(big, headlen):
    """The chunks behind the head, whose directory ends at `headlen`, in the
    file's order: [[a group's (id, card, seq, a, b, data, stored, flags)]], each
    group's first with FFDF_GROUP.

    A ring card reads its own first, the raw ball before what lies where it waits, and
    then what every card reads, the map last; the VGA what every card reads, its
    balls - the bigger one last - and its bands. So the file is: the code; the two
    ring cards' runs; what every card reads and the VGA's after it. What no launch
    reads lies between them. Which order of all that takes the fewest seconds is
    tried, every one: a read is a turn a cylinder and a turn for nine sectors
    (93.1), and what is turned costs its turning and saves bytes, at BYTES_SEC."""
    from itertools import permutations, product
    K = {c: A["FFK_" + c.upper()] for c in CARDS}
    out, plain = [], {}
    ffpack.ahead_of([listed(v)[0] for c in big for v in ((c[5], bytes(c[5])) if getattr(c[5], "boxes", None) and c[5].maybe else (c[5],))],
                    BUILD / "ffpack")
    for cid, card, seq, a, b, data in big:
        assert len(data) <= 0xFB00, "a chunk and its read must fit a segment"
        out.append((cid, card, seq, a, b, data) + packed(data))
        if getattr(data, "boxes", None) and data.maybe:
            plain[cid, card, seq] = (cid, card, seq, a, b, data) + packed(bytes(data))
    code = [c for c in out if c[0] == A["FFC_CODE"]]
    loose = [c for c in out if c[0] in (A["FFC_HELP"], A["FFC_SHOT"])]
    common = [c for c in out if c[1] == A["FFK_ALL"] and c not in loose and c not in code]
    own = {c: [x for x in out if x[1] == K[c] and x not in loose] for c in CARDS}
    # a card with its own of what every card has (640K's second map, the
    # Hercules's): then the others have a copy each, and it is small
    for x in list(common):
        if any((y[0], y[2]) == (x[0], x[2]) for c in CARDS for y in own[c]):
            common.remove(x)
            for c in CARDS:
                if not any((y[0], y[2]) == (x[0], x[2]) for y in own[c]):
                    own[c].insert(0, (x[0], K[c]) + x[2:])
    common.sort(key=lambda c: (c[0] == A["FFC_COLL"], -c[2]))
    size = lambda g: sum(len(c[6]) for c in g)                    # noqa: E731
    price = lambda ways: sum(turn_secs(c) + len(c[6]) / BYTES_SEC for g in ways for c in g)      # noqa: E731

    def runs(card, orders):
        """Every way of a run of items (each a list of chunks that no read parts) as
        reads, for each of its orders and with what may be turned turned or
        not: [(its price apart from the disk, [a group's chunks])]."""
        room, got = stage(card, common + own[card]), []
        for order in orders:
            maybe = [i for i, x in enumerate(order) if x[0][:3] in plain]
            for pick in product((0, 1), repeat=len(maybe)):
                items = [[plain[x[0][:3]]] if (i in maybe and pick[maybe.index(i)]) else x for i, x in enumerate(order)]
                ok = []
                for cut in product((0, 1), repeat=len(items) - 1):
                    g = [list(items[0])]
                    for c, x in zip(cut, items[1:]):
                        g.append(list(x)) if c else g[-1].extend(x)
                    if all(group_fits(card, x, room) for x in g):
                        ok.append(g)
                few = min(map(len, ok), default=0)
                got += [(price(g), g) for g in ok if len(g) <= few + 1]
        if not got:
            raise SystemExit("fftable: the %s's chunks do not fit its staging buffer" % card)
        return got
    is_ball = lambda c: c[0] == A["FFC_BALL"]                     # noqa: E731
    ring = {}
    for card in ("cga", "herc"):
        ball, rest = [c for c in own[card] if is_ball(c)], [c for c in own[card] if not is_ball(c)]
        ring[card] = runs(card, [[[c] for c in ball] + [[c] for c in p] for p in permutations(rest)])
        runs(card, [[common]])                    # (and what every card reads is one)
    art = [c for c in own["vga"] if c[0] == A["FFC_ART"]]
    desk = [c for c in own["vga"] if c not in art]
    desks = runs("vga", [[common] + [[c] for c in p] for p in permutations(desk)])
    arts = runs("vga", [[[c] for c in art]])

    def reads(at, groups):
        """What these reads are, one after another from byte `at`, in seconds."""
        t = 0
        for g in groups:
            a, b = at // ALIGN, -(-(at + size(g)) // ALIGN)
            t += cylinders(a, b - a) + (b - a) * 2 / 9
            at += size(g)
        return t * TURN
    memo = {}

    def best(name, at, ways):
        if (name, at) not in memo:
            memo[name, at] = min((p + reads(at, g), i) for i, (p, g) in enumerate(ways))
        return memo[name, at]
    first, found = headlen + size(code), None
    for order in (("cga", "herc"), ("herc", "cga")):
        for slot in product(range(5), repeat=len(loose)):
            at, cost, plan = first, 0, []
            for k, name in enumerate(order + ("desk", "art", None)):
                for c, s in zip(loose, slot):
                    if s == k:
                        plan.append([c])
                        at += len(c[6])
                if name:
                    ways = {"desk": desks, "art": arts}.get(name) or ring[name]
                    t, i = best(name, at, ways)
                    cost += t
                    if name == "desk":            # (every ring card reads the first of it too)
                        cost += 2 * reads(at, [common])
                    plan += ways[i][1]
                    at += sum(map(size, ways[i][1]))
            if found is None or cost < found[0]:
                found = cost, plan
    marked = [[g[0][:7] + (g[0][7] | A["FFDF_GROUP"],)] + g[1:] for g in found[1]]
    return [code] + marked


def build():
    """-> (file bytes, report lines)."""
    K = {c: A["FFK_" + c.upper()] for c in CARDS}
    inline, big = [], []                          # (id, card, seq, a, b, bytes)
    pictures = {c: art(c) for c in CARDS}
    # THE COVER RIDES A CHUNK THE CARD READS ANYWAY (FLIPPER-SPEC 60): the
    # VGA's ball, the others' first band of the picture - no read and no
    # claim of its own (a Hercules launch holds all eight). FFP_COV says where
    covers = {c: cover_block(c) for c in CARDS}
    herc_rows = pictures["herc"][0]
    boxes = [(f["y"], f["y"] + f["h"]) for f in sprites("herc") if "lamp" not in f]
    boxes += [(herc_line(y), herc_line(y) + 72) for _, y in DISPLAYS]
    boxes += keep_whole()
    clips = clip_blob()
    ok = [y for y in range(4, HROWS, 4)
          if not any(a < y < b for a, b in boxes)
          and y * 80 + len(covers["herc"][0]) <= 0xFB00
          and (HROWS - y) * 80 + len(clips or b"") + 2 * 1024 + 15 <= 0xFFF0
          and (HROWS - y) * 80 >= len(ball_chunk("herc"))]
    if not ok:
        raise SystemExit("fftable: no line parts the Hercules's picture into two claims, the clips behind the second")
    split = min(ok, key=lambda y: abs(y - HROWS // 2))
    vball = with_changes(ball_chunk("vga"))
    vball += bytes(len(vball) & 1)
    covat = {"vga": len(vball), "cga": LINES * 80, "herc": split * 80}
    for c in CARDS:
        inline.append((A["FFC_DESC"], K[c], 0, 0, 0, desc_chunk(c, covat[c] if covers[c][0] else 0)))
    pal, worst = pal_chunk(pictures["vga"][1])
    inline.append((A["FFC_PAL"], K["vga"], 0, 0, 0, pal))
    model_check()
    for c in CARDS:
        inline.append((A["FFC_KONST"], K[c], 0, RATES[c], 0, konst_chunk(c)))
    inline.append((A["FFC_PROPS"], A["FFK_ALL"], 0, 0, 0, props_chunk()))
    inline.append((A["FFC_TRIG"], A["FFK_ALL"], 0, 0, 0, trig_chunk()))
    inline.append((A["FFC_POLE"], A["FFK_ALL"], 0, 0, 0, pole_map()))
    inline.append((A["FFC_PATH"], A["FFK_ALL"], 0, 0, 0, path_chunk()))
    # WHAT EVERY CARD READS COMES FIRST, in the order a launch reads it (the
    # clips, the two maps), then each card's own: the ball, then the art. So a
    # launch's reads run FORWARD through the file - the maps used to be at
    # its end and were read first, a seek across the whole file and back on a
    # floppy (FLIPPER-SPEC 33)
    if clips is not None:
        big.append((A["FFC_SCENES"], A["FFK_ALL"], 1, 0, 0, clips))
    m0, m1 = coll_chunks()
    rider, mus, sfx, notes = sound()              # (the sound rides the first map)
    for n in notes:
        print("fftable: " + n)
    big.append((A["FFC_COLL"], A["FFK_ALL"], 0, 0, 0, m0 + rider))
    more = flip_store6()
    if more:                                      # (the Hercules's own copy, first: the finder takes the first
        assert len(m1) + len(more) + 1024 + 15 <= 0xFFF0   # that is its card's or
        big.append((A["FFC_COLL"], K["herc"], 1, 0, 0, turned(m1 + more, [(0, len(m1), 1)] + pose_boxes6())))                      # every card's)
    big.append((A["FFC_COLL"], A["FFK_ALL"], 1, 0, 0, m1))
    rows = pictures["vga"][0]
    big.append((A["FFC_BALL"], K["vga"], 0, 0, 0, turned(vball + covers["vga"][0], ball_boxes("vga", vball))))
    if second_ball():
        big.append((A["FFC_BALL"], K["vga"], 1, 0, 0, turned(second_ball(), ball_boxes("vga", second_ball()))))
    lines = LINES // 4
    for band in range(4):                         # (150 lines of Event Horizon's: 12,000 bytes a plane)
        big.append((A["FFC_ART"], K["vga"], band, band * lines, lines,
                    vga_band(rows[band * lines:band * lines + lines])))
    # the VGA's poses: one more band, off the bottom of the table and its
    # buffers (FLIP_STORE), which the same upload puts in VRAM
    store = flip_store("vga")
    assert FLIP_STORE + len(store) <= 65536 // 80, "the poses do not fit the VGA's memory"
    big.append((A["FFC_ART"], K["vga"], 4, FLIP_STORE, len(store), vga_band(store)))
    big.append((A["FFC_ART"], K["vga"], 5, SIDE_Y, SIDE_H, vga_band(vga_side_rows())))
    fl = flip_chunk("vga", FLIP_STORE * 80)
    fls, = struct.unpack_from("<H", fl, A["FFJ_FLS"])     # (what the VGA's module copies: all, or what is before the engine's own)
    kept = struct.unpack_from("<H", fl, fls + A["FFBK_PLAY"])[0] if fls else 0
    if (kept or len(fl)) > A["FFJ_BYTESV"]:
        raise SystemExit("fftable: the VGA's module keeps %d bytes of FFC_FLIP and this table's needs %d (FFJ_BYTESV)"
                         % (A["FFJ_BYTESV"], kept or len(fl)))
    if fls and struct.unpack_from("<H", fl, fls + A["FFBK_PAL"])[0] not in (0, 0xFFFF) and cover_bits("vga") is not None:
        raise SystemExit("fftable: a palette by state (FFBK_PAL) and a cover: the VGA's module has one room for the two")
    inline.append((A["FFC_FLIP"], K["vga"], 0, 0, 0, fl))
    # the CGA's and the Hercules's: in RAM, after the picture, in its (last)
    # claim - a launch holds as many claims as an owner may (FLIPPER-SPEC 5.1)
    big.append((A["FFC_BALL"], K["cga"], 0, 0, 0, turned(ball_chunk("cga"), ball_boxes("cga", ball_chunk("cga")))))
    pic = pack_rows(pictures["cga"][0], 2)
    # (the CGA's poses are 17KB with every prop: a claim of their own, as a
    # second band that holds no line - a CGA launch had one claim to spare)
    inline.append((A["FFC_FLIP"], K["cga"], 0, 0, 0, flip_chunk("cga", 0)))
    big.append((A["FFC_ART"], K["cga"], 0, 0, LINES, turned(pic + covers["cga"][0], [(80, LINES, 1)], False)))
    big.append((A["FFC_ART"], K["cga"], 1, LINES, 0, turned(flip_store("cga"), pose_boxes("cga"))))
    rows = pictures["herc"][0]
    big.append((A["FFC_BALL"], K["herc"], 0, 0, 0, turned(ball_chunk("herc"), ball_boxes("herc", ball_chunk("herc")))))
    # THE POSES ARE A BAND OF THEIR OWN that holds no line (#2), read next:
    # the spine puts it in the ball's blur frames' claim, behind them, which is
    # 30KB of a possible 64KB (FLIPPER-SPEC 31) - so the picture's second claim
    # is the picture's alone and has room again
    store_h = flip_store("herc")
    blur_h = A["FFB_NBLUR"] * 4 * 2 * A["FFB6_ROWB"] * len(ball_pixels("herc")[1][0])
    if blur_h + len(store_h) + 1024 + 32 > 0xFFF0:
        raise SystemExit("fftable: the Hercules's poses (%d bytes) do not fit behind its blur frames (%d)"
                         % (len(store_h), blur_h))
    inline.append((A["FFC_FLIP"], K["herc"], 0, 0, 0, flip_chunk("herc", 0)))
    big.append((A["FFC_ART"], K["herc"], 2, HROWS, 0, turned(store_h, pose_boxes("herc"))))
    # The picture: two bands, a claim each. THE CLIPS ARE READ BEHIND THE SECOND
    # (no claim is left for them): the one chunk every card reads, into a
    # segment over that claim's tail (flipper.asm ff_hclips; FLIPPER-SPEC
    # 56) - and the raw ball frames are read where that band will be, before
    # it. WHERE THE BANDS PART is chosen: a whole scroll row, no sprite's box
    # and no display across it (the engine takes a box to lie in one claim),
    # the first band under a chunk's size, the second with the clips, their
    # read's cluster and its own inside a segment, and the raw ball chunk no
    # bigger than it - the line nearest the middle that will do.
    # (...and the first band's chunk with the cover behind it: chosen above,
    # where FFP_COV is written)
    big.append((A["FFC_ART"], K["herc"], 0, 0, split, turned(pack_rows(rows[:split], 1) + covers["herc"][0], [(80, split, 1)], False)))
    big.append((A["FFC_ART"], K["herc"], 1, split, HROWS - split, turned(pack_rows(rows[split:], 1), [(80, HROWS - split, 1)], False)))

    # HELP: read when H is pressed, by no launch (FLIPPER-SPEC 66)
    pages = help_chunk()
    if pages is not None:
        big.append((A["FFC_HELP"], A["FFK_ALL"], 0, 0, 0, pages))

    # SHELL: the desktop window's pictures, one a desktop, the file's LAST
    # chunks - no launch reads them (FLIPPER-SPEC 57; tools/ffshart.py)
    for c, (w, h, data) in shots().items():
        big.append((A["FFC_SHOT"], K[c], 0, w, h, data))

    inline.append((A["FFC_SCENES"], A["FFK_ALL"], 0, 0, 0, text_chunk()))
    inline.append((A["FFC_MUSIC"], A["FFK_ALL"], 0, 0, 0, mus))
    inline.append((A["FFC_SFX"], A["FFK_ALL"], 0, 0, 0, sfx))
    show = attract_chunk()                        # ATTRACT
    if show is not None:
        inline.append((A["FFC_ATTRACT"], A["FFK_ALL"], 0, 0, 0, show))
    # the table's own code, first, and the head's inline chunks behind it in the one
    # stream (FLIPPER-SPEC 102.1): a launch's first read takes it with the directory
    code = (BUILD / (TABLE["code"] + ".bin")).read_bytes()
    code += bytes(len(code) & 1)
    small = b"".join(x[5] + bytes(len(x[5]) & 1) for x in inline)
    big.insert(0, (A["FFC_CODE"], A["FFK_ALL"], 0, len(code), 0, code + small))
    n = len(inline) + len(big) + bool(flip_store6())      # (the Hercules's own second map: a copy for each of the others)
    groups = grouped(big, A["FFT_DIR"] + n * A["FFD_SIZE"])
    assert n == len(inline) + sum(len(g) for g in groups)
    headlen = A["FFT_DIR"] + n * A["FFD_SIZE"] + sum(len(x[5]) + (len(x[5]) & 1) for x in inline)
    head = bytearray(A["FFT_DIR"])
    head[0:4] = b"FFT1"
    head[A["FFT_ABI"]] = A["FF_ABI"]
    head[A["FFT_NCARD"]] = len(CARDS)
    struct.pack_into("<HHHH", head, A["FFT_NCHUNK"], n, headlen, 320, LINES)
    name = TABLE["name"]
    for c in CARDS:
        head[A["FFT_NEED"] + K[c]] = -(-NEEDKB[c] // 2)
    head[A["FFT_NAME"]:A["FFT_NAME"] + len(name)] = name
    dirb, body, report = bytearray(), bytearray(), []
    off = A["FFT_DIR"] + n * A["FFD_SIZE"]
    for cid, card, seq, a, b, data in inline:
        dirb += struct.pack("<BBBBIHHHHH", cid, card, A["FFDF_INLINE"], seq, off,
                            len(data), len(data), a, b, 0)
        report.append((cid, card, seq, 0, len(data), "in the head, packed with the code"))
        off += len(data) + (len(data) & 1)
    assert off == headlen
    off = A["FFT_DIR"] + n * A["FFD_SIZE"]        # (in the file the code's stream stands there)
    for i, g in enumerate(groups):
        for cid, card, seq, a, b, data, z, flags in g:
            dirb += struct.pack("<BBBBIHHHHH", cid, card, flags, seq, off, len(z), len(data), a, b, words(z))
            body += z
            report.append((cid, card, seq, len(z), len(data), ("packed" if flags & A["FFDF_PACKED"] else "raw") + ", group %d" % i
                           + (", by columns" if flags & A["FFDF_LIST"] else "")))
            off += len(z)
            if cid == A["FFC_CODE"]:               # (a launch's first read takes it with the head)
                first = -(-off // ALIGN) * ALIGN
                assert len(report) == len(inline) + 1 and first <= A["FFE_TABSZ"], "the code stands behind the head"
                head[A["FFT_NEED"] + 3] = first // 1024
    if headlen > A["FFE_HEADSZ"]:
        raise SystemExit("fftable: the head is %d bytes; the engine's buffer is %d"
                         % (headlen, A["FFE_HEADSZ"]))
    for c in CARDS:
        i = covers[c][1]
        if i:
            z = len(os88lz.compress(covers[c][0], os88lz.LZ4))
            print("fftable: the %s cover: %d pixels in %d addresses, lines %d to %d; its block %d bytes "
                  "(about %d stored: near map %d, %d lines packed to %d), unpacked by the module to %d in %d "
                  "zone(s) (%d as one): %s"
                  % (c, i["pixels"], i["addresses"], i["y0"], i["y1"] - 1, i["block"], z, i["near"],
                     i["y1"] - i["y0"], i["packed"], i["unpacked"], len(i["zones"]), i["whole"],
                     "; ".join("lines %d-%d, %d bytes a line" % (q["y0"], q["y1"] - 1, q["stride"]) + (
                         "" if q["mid"] == 0x7FFF else ", nothing from address %d to %d" % (q["mid"], q["split"] + 4))
                         for q in i["zones"])))
    out = head + dirb + body
    out += bytes(-len(out) % ALIGN)               # (a read is whole clusters: an odd chunk's 0 is there)
    struct.pack_into("<H", out, A["FFT_SUM"], -words(out[:len(head) + len(dirb)]) & 0xFFFF)
    return bytes(out), report, worst, headlen


def words(b):
    """The bytes as words, added (FFD_SUM, FFT_SUM: FLIPPER-SPEC 85.5)."""
    b = bytes(b) + bytes(len(b) & 1)
    return sum(struct.unpack("<%dH" % (len(b) // 2), b)) & 0xFFFF


NAMES = {1: "DESC", 2: "PAL", 3: "ART", 4: "BALL", 5: "POLE", 6: "PATH",
         16: "COLL", 17: "PROPS", 19: "SCENES", 20: "MUSIC", 22: "KONST", 23: "TRIG", 24: "FLIP", 25: "SFX",
         26: "SHOT",                              # SHELL
         27: "ATTR", 28: "HELP", 29: "CODE"}                              # ATTRACT
CARDN = {0: "vga", 1: "cga", 2: "herc", 255: "all"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--report", action="store_true", help="print every chunk's size")
    ap.add_argument("--build", type=Path, default=BUILD, help="where the table's linked code is (tools/fftlink.py)")
    a = ap.parse_args()
    globals()["BUILD"] = a.build
    data, report, worst, headlen = build()
    Path(a.out).write_bytes(data)
    if a.report:
        print("%s: %d bytes; head %d in memory; worst palette window %d of %d colours"
              % (Path(a.out).name, len(data), headlen, worst, PAL_WINDOW))
        tot = {}
        for cid, card, seq, plen, ulen, how in report:
            print("  %-5s %-4s #%d  %6d stored  %6d unpacked  %s"
                  % (NAMES.get(cid, cid), CARDN[card], seq, plen, ulen, how))
            if cid not in (A["FFC_SHOT"], A["FFC_HELP"]):   # the window's, H's: not a launch's
                tot[card] = tot.get(card, 0) + plen
        for card, n in sorted(tot.items()):
            if card != 255:
                print("  a %s machine reads %d bytes after the head"
                      % (CARDN[card], n + tot.get(255, 0)))


if __name__ == "__main__":
    main()
