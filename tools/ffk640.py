#!/usr/bin/env python3
"""Build 640K's table file, K640.FFT (docs/FLIPPER-SPEC.md 71).

    python3 tools/ffk640.py -o build/K640.FFT [--report]

640K's DESCRIPTION for tools/fftable.py, which builds the file: every name
here that fftable.py has too stands in its place (fftable.use). What is the
same for both tables - the file's shape, the ball, the pole, the packing, the
camera's record - is fftable's own and is not repeated.

Where each thing comes from (all under docs/plans/floppy-flipper/):
  the model      k640/ksim.py build_constants(rate, table), k640/k640.table.*
  the picture    k640/out/k640-plate.png and k640.json; until those are in
                 the tree, their studies ../retro/out/k640b.png and k640b.json
  the flippers   drawn here: the model's own capsules, in the art's own
                 metals (k640.json's `flip`)
  the CGA and    an ordered dither of that picture, FOR NOW: the table's own
  the Hercules   reductions take this function's place when they exist
  the chips      on the VGA two palette entries a chip (158 to 181: the art
                 draws each chip's body in an entry of its own); on the others
                 a box of the picture with that body dark
"""
import argparse
import importlib.util
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fftable as F                                # noqa: E402

DIR = F.PLAN / "k640"
A = F.abi("ffk640a.inc")
CARDS = F.CARDS
NFLIP, NCHIP = 4, 24
CHIP0 = 158                                       # the first chip's palette entry (the art's `chips`)
CHIP_OFF = (4, 8, 12)                             # ...and its colour knocked out (its `off`)

# --------------------------------------------------------------------------
# the model
# --------------------------------------------------------------------------
_SIM = {}


def ksim_():
    """(ksim, the compiled table). k640/ktable.py imports sim/'s module
    `fftable`, whose name is also tools/fftable.py's: sim/'s stands in while
    the two are loaded."""
    if "k" not in _SIM:
        def load(name, path):
            spec = importlib.util.spec_from_file_location(name, path)
            sys.modules[name] = m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
        ours, path = sys.modules.get("fftable"), list(sys.path)
        try:
            sys.path[:0] = [str(DIR), str(F.PLAN / "sim")]
            load("fftable", F.PLAN / "sim/fftable.py")
            ksim, ktable = load("ksim", DIR / "ksim.py"), load("ktable", DIR / "ktable.py")
        finally:
            sys.path[:] = path
            sys.modules.pop("fftable", None)
            if ours is not None:
                sys.modules["fftable"] = ours
        _SIM["k"] = (ksim, ktable.load())
    return _SIM["k"]


def simmods():
    """fftable's pair: the base model's module, whose trig is this one's too,
    and this table."""
    return ksim_()[0].ffsim, ksim_()[1]


def sim(card):
    """A fresh KSim at the card's step rate (tests/flipper/ffk2.py)."""
    ksim, t = ksim_()
    return ksim.KSim(t, ksim.build_constants(F.RATES[card], t))


def model_check():
    """What ffk640a.inc repeats of the model BY NAME: events, states, region
    ids, clips, cards, programs. Refused when one has moved there."""
    ksim, t = ksim_()
    bad = []
    ours = dict(CAP="BUMPER", SLING="SLING", PANEL="STANDUP", CHIP="DROP", SWITCH="KICKBACK", GAMEOVER="OVER",
                BALLEND="BALL_END")
    for n, v in ksim.EV.items():
        if A.get("FFEV_" + ours.get(n, n)) != v:
            bad.append("EV_" + n)
    if A["FFEV_LAST"] != max(ksim.EV.values()):
        bad.append("the last event")
    for n in ("PLAY", "WAIT", "CARRY", "DRAINED", "OVER", "BUS", "DRIVE", "FREEZE"):
        if A["FFST_" + n] != getattr(ksim, "ST_" + n):
            bad.append("ST_" + n)
    for n, v in A.items():
        if n.startswith("FFKR_") and t["regions"][n[5:]] != v:
            bad.append("the region " + n[5:])
        if n.startswith("FFKC_") and getattr(ksim, "CL_" + n[5:]) != v:
            bad.append("CL_" + n[5:])
        if n[:5] in ("FFKD_", "FFKP_") and getattr(ksim, n[5:]) != v:
            bad.append(n[5:])
    if A["FFK_PARTSMAX"] != ksim.PARTS_MAX or A["FFK_NOLIT"] != ksim.NOLIT:
        bad.append("PARTS_MAX or NOLIT")
    if (t["cols"], t["rows"], t["reg_cols"], t["reg_rows"], t["cell"]) != (160, 300, 80, 150, [2, 2]):
        bad.append("the grid")
    if bad:
        raise SystemExit("ffk640: ksim.py and apps/flipper/ffk640a.inc disagree on: " + ", ".join(bad))


def konst_chunk(card):
    ksim, t = ksim_()
    K = dict(ksim.build_constants(F.RATES[card], t))
    assert K["STEPS"] == F.RATES[card] // F.FPS[card]
    if K["CAP_SCALE"] or not K["FBOX_FIT"]:
        raise SystemExit("ffk640: the engine's strike is the model with CAP_SCALE off and FBOX_FIT on")
    for i, v in enumerate(K.pop("SWING")):
        K["SWING%d" % i] = v
    for n in ("LAUNCH_LEGS", "LOAD_LEGS"):
        K[n] = [v for leg in K[n] for v in leg]
    out = bytearray()
    for n in A["FFQ_ORDER"]:
        if n not in K:
            raise SystemExit("ffk640: ffk640a.inc names the constant %s; ksim.build_constants() has none" % n)
        v = K.pop(n)
        want = A["FFQA"].get(n)
        assert (want is None) == isinstance(v, int) and (want is None or len(v) == want), \
            "the constant %s is %r and ffk640a.inc has %s words for it" % (n, v, want or 1)
        for x in [v] if want is None else v:
            if not (0 <= x <= 0xFFFF or n.endswith("_LEGS") and -32768 <= x < 0):
                raise SystemExit("ffk640: the constant %s = %d does not fit a word" % (n, x))
            out += struct.pack("<H", x & 0xFFFF)
    K.pop("RATE")
    if K:
        raise SystemExit("ffk640: the model has constants the engine does not read: %s (ffk640a.inc's FFQ "
                         "list, and the port)" % ", ".join(sorted(K)))
    assert len(out) == A["FFQ_SIZE"]
    return bytes(out)


def props_chunk():
    """FFC_PROPS: the fixed record (FFO_*), then the door's and a chip's bytes."""
    ksim, t = ksim_()
    D, R = t["data"], t["regions"]
    w, d = (lambda v: struct.pack("<H", v & 0xFFFF)), (lambda v: struct.pack("<i", v))
    at = lambda p: d(p[0]) + d(p[1])                              # noqa: E731
    blobs = bytearray()

    def patch(p, cx0, cy0):
        off = A["FFO_SIZE"] + len(blobs)
        blobs.extend(D[p["blob"]])
        assert p["cw"] < 256 and p["ch"] < 256 and p["cw"] * p["ch"] == len(D[p["blob"]])
        return w(cx0) + w(cy0) + w(p["cw"]) + w(p["ch"]) + w(off)
    gate = [p for p in t["patches"] if p["kind"] == "gate"]
    chips = [p for p in t["patches"] if p["kind"] != "gate"]
    assert len(gate) == 1 and len(chips) == NCHIP and len(t["flippers"]) == NFLIP
    assert [f["key"] for f in t["flippers"]] == ["L", "R", "L", "R"]
    # ONE PATCH, 24 places on a grid
    cx, cy = [chips[i]["cx0"] for i in range(8)], [chips[8 * j]["cy0"] for j in range(3)]
    for k, p in enumerate(chips):
        assert (p["cx0"], p["cy0"], p["blob"]) == (cx[k & 7], cy[k >> 3], chips[0]["blob"]), "chip %d is off the grid" % k
    b = t["bank"]
    fl = b"".join(d(f["px"]) + d(f["py"]) + w(f["len"]) + w(f["rest"]) + w(f["dir"]) + w(f["rb"]) + w(f["rt"])
                  + w(f["taper"]) + w(f["tsin"]) + w(f["tcos"])
                  + w(ksim.K_LEFT if f["key"] == "L" else ksim.K_RIGHT) for f in t["flippers"])
    s, bus = t["speaker"], t["bus"]
    assert max(t["slots"]) + 4096 < 65536 and len(t["slots"]) == 5 and t["pc"]["top"] < 32768 - 1024
    assert max(b["cx0"] + b["cw"], b["cy0"] + b["ch"], max(cx), max(cy)) < 256
    vals = dict(
        FLIP=fl, GATE=patch(gate[0], gate[0]["cx0"], gate[0]["cy0"]), CHIP=patch(chips[0], 0, 0),
        BANK=w(b["cx0"]) + w(b["cy0"]) + w(b["cx0"] + b["cw"]) + w(b["cy0"] + b["ch"]),
        CHIPX=b"".join(map(w, cx)), CHIPY=b"".join(map(w, cy)), BCOL=bytes(b["col"]), BROW=bytes(b["row"]), BPAD=b"\0",
        WAIT=at(t["wait"]), LAUNCH=b"".join(map(at, t["launch"])), LOAD=b"".join(map(at, t["load"])),
        BUS_Y=d(bus["y"]), BUS_X0=d(bus["x0"]), BUS_X1=d(bus["x1"]), DROP_Y=d(t["drop_y"]),
        SLOTS=b"".join(map(w, t["slots"])), KICK=d(t["kick"]["x"]) + d(t["kick"]["y"]),
        DRIVE=d(t["drive"]["x"]) + d(t["drive"]["y"]), SPEAKER=d(s["x"]) + d(s["y"]), SPEAKER_R=w(s["r"]),
        BUG=b"".join(map(at, t["bug"]["pos"])), BUG_R=w(t["bug"]["r"]),
        PC=d(t["pc"]["x"]) + d(t["pc"]["y"]), PC_R=w(t["pc"]["r"]), PC_TOP=w(t["pc"]["top"]),
        COLS=w(t["cols"]), ROWS=w(t["rows"]), PAD=b"\0")
    out = bytearray()
    for n, size in A["FFO_ORDER"]:
        v = bytes([R[n[2:]]]) if n.startswith("R_") else vals[n][:size] if n == "PAD" else vals[n]
        assert len(v) == size, "FFO_%s is %d bytes in ffk640a.inc and %d here" % (n, size, len(v))
        out += v
    assert len(out) == A["FFO_SIZE"]
    return bytes(out + blobs)


def coll_chunks():
    """The map; and the regions grid ALONE - there is no level 1 (FLIPPER-SPEC
    71.3): 48,000 bytes less to read and to claim than Event Horizon's."""
    D = ksim_()[1]["data"]
    assert len(D["map0"]) == A["FFT_MAPB"] and len(D["regions"]) == A["FFT_REGB"]
    return bytes(D["map0"]), bytes(D["regions"])


# --------------------------------------------------------------------------
# the picture
# --------------------------------------------------------------------------
OUT = DIR / "out"
STUDY = F.PLAN / "retro/out"
DISPLAYS = [(176, 54), (96, 412)]                 # the two glass displays (klayout.py)
_PIC = {}


def source():
    """(the picture's PNG, its JSON): the finished plate when it is in the
    tree, or the study it was made from."""
    if (OUT / "k640-plate.png").exists() and (OUT / "k640.json").exists():
        return OUT / "k640-plate.png", OUT / "k640.json"
    return STUDY / "k640b.png", STUDY / "k640b.json"


def picture():
    """(320 x 600 indices as numpy, 256 x 3 bytes, the JSON): the displays'
    glass dark, every chip in its socket."""
    if not _PIC:
        import numpy as np
        from PIL import Image
        png, js = source()
        im = Image.open(png)
        assert im.mode == "P" and im.size == (320, 600), png
        idx = np.array(im)
        pal = np.array((im.getpalette() + [0] * 768)[:768], dtype=np.uint8).reshape(256, 3)
        dark = int(min(range(64), key=lambda i: int(pal[i].astype(int).sum())))
        for x, y in DISPLAYS:
            idx[y:y + 48, x:x + 128] = dark
        rec = json.loads(js.read_text())
        chips = [r for r in rec["runs"] if r["name"] == "chips"][0]
        assert (chips["start"], chips["n"]) == (CHIP0, NCHIP), "the art's chips are not entries 158 to 181"
        import base64
        pal[CHIP0:CHIP0 + NCHIP] = np.frombuffer(base64.b64decode(chips["on"]), dtype=np.uint8).reshape(-1, 3)
        _PIC["p"] = (idx, pal, rec)
    return _PIC["p"]


def tip(f, swing, k, n):
    """A flipper's pivot and tip in world pixels and LINES at pose k of n."""
    a = (f["rest"] + f["dir"] * swing * k / (n - 1.0)) * 2 * math.pi / 1024
    x, y, ln = f["px"] / 256.0, f["py"] / 256.0, f["len"] / 256.0
    return (x, y), (x + ln * math.cos(a), y + ln * math.sin(a))


def draw_flipper(idx, f, ends):
    """A flipper onto the indices: the model's tapered capsule, a rubber's
    edge round a metal body lit from above."""
    import numpy as np
    rec = picture()[2]["flip"]
    (ax, ay), (bx, by) = ends
    rb, rt = f["art_rb"], f["art_rt"]
    x0, x1 = int(min(ax, bx) - rb - 2), int(max(ax, bx) + rb + 3)
    y0, y1 = int((min(ay, by) - rb) / 1.2) - 2, int((max(ay, by) + rb) / 1.2) + 3
    X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, (np.arange(y0, y1) + 0.5) * 1.2)
    dx, dy = bx - ax, by - ay
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
    px, py = X - (ax + t * dx), Y - (ay + t * dy)
    d, r = np.hypot(px, py), rb + (rt - rb) * t
    box = idx[y0:y1, x0:x1]
    box[d < r + 0.4] = rec["rubber"]
    body = d < r - 1.7
    shade = np.clip((-py / np.maximum(r, 1) * 0.8 + 0.5) * len(rec["body"]), 0, len(rec["body"]) - 1).astype(int)
    box[body] = np.array(rec["body"], dtype=idx.dtype)[shade][body]


def swings():
    ksim, t = ksim_()
    s = {tuple(ksim.build_constants(r, t)["SWING"]) for r in F.RATES.values()}
    assert len(s) == 1
    return t["flippers"], s.pop()


def reduce_(card, idx, pal):
    """The picture as the card's own pixel values. The CGA and the Hercules by
    an ordered dither (FOR NOW: the module's head says so)."""
    import numpy as np
    if card == "vga":
        return idx
    rgb = pal[idx].astype(np.float32)
    lum = (rgb @ np.array([0.30, 0.59, 0.11], dtype=np.float32)) / 255.0
    b4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) + 0.5) / 16
    if card == "cga":
        v = np.clip(lum ** 0.8 * 1.35 - 0.10, 0, 1) * 2
        lvl = np.minimum(np.floor(v + np.tile(b4, (150, 80))), 2)
        hue = np.where(rgb[..., 0] > rgb[..., 2] + 12, 2, 1)
        return np.where(lvl == 0, 0, np.where(lvl == 1, hue, 3)).astype(np.uint8)
    ys = ((np.arange(936) + 0.5) * 600 / 936).astype(int)
    big = np.repeat(lum[ys], 2, axis=1)
    v = np.clip(big ** 0.8 * 1.25 - 0.10, 0, 1)
    return (v > np.tile(b4, (234, 160))).astype(np.uint8)


NPOSE = F.NPOSE
_ART = {}


def layers():
    """{card: (the plate, [flipper][pose] whole pictures, the plate with
    every chip's body dark, the plate with no middle flipper)}.

    WHAT NO POSE CHANGES IS ON THE PLATE (FLIPPER-SPEC 76.1): the half of each
    hub that is the same in all six, so a flipper's box is what moves and no
    more - the VGA's spare memory would not hold four boxes with their hubs.
    And the MIDDLE flipper is on it whole, at rest: the video modules know
    three flippers, and a fourth is a prop to them, whose pose 0 IS the
    plate."""
    if not _ART:
        import numpy as np
        idx, pal, _ = picture()
        fl, sw = swings()

        def pose(ground, i, k):
            a = ground.copy()
            draw_flipper(a, fl[i], tip(fl[i], sw[i], k, NPOSE))
            return a
        hubs = idx.copy()
        for i in range(NFLIP):
            six = [pose(idx, i, k) for k in range(NPOSE)]
            same = np.all([p == six[0] for p in six], axis=0)
            hubs[same] = np.where(six[0] != idx, six[0], hubs)[same]
        plate = pose(hubs, 3, 0)
        posed = [[pose(plate if i < 3 else hubs, i, k) for k in range(NPOSE)] for i in range(NFLIP)]
        off = pal.copy()
        off[CHIP0:CHIP0 + NCHIP] = CHIP_OFF
        for c in CARDS:
            red = lambda a, p=pal: reduce_(c, a, p)               # noqa: E731
            _ART[c] = (red(plate), [[red(a) for a in row] for row in posed],
                       red(plate, off) if c != "vga" else plate, red(hubs))
        assert (_ART["vga"][1][3][0] == plate).all()
    return _ART


def art(card):
    pal = bytes(v >> 2 for v in picture()[1].reshape(-1).tolist())
    return [bytes(r) for r in layers()[card][0]], pal if card == "vga" else None


PERB = {"vga": 4, "cga": 4, "herc": 8}            # pixels a byte (a VGA address)
ROWL = {"vga": 1, "cga": 2, "herc": 4}


def boxed(card, pics, ground):
    """A sprite: whole pictures `pics`, a pose each, cut to the box that
    differs between any two of them or from `ground` (whole bytes across,
    whole card rows down); a pose's own lines are those it is not the ground
    on."""
    import numpy as np
    per, rowl = PERB[card], ROWL[card]
    ys, xs = np.nonzero(np.any([p != ground for p in pics] + [p != pics[0] for p in pics], axis=0))
    x0, x1 = int(xs.min()) // per * per, -(-(int(xs.max()) + 1) // per) * per
    y0, y1 = int(ys.min()) // rowl * rowl, -(-(int(ys.max()) + 1) // rowl) * rowl
    rows, data = [], []
    for p in pics:
        r = np.nonzero(np.any(p[y0:y1, x0:x1] != ground[y0:y1, x0:x1], axis=1))[0]
        a, b = (int(r.min()), int(r.max()) + 1) if len(r) else (0, 1)
        rows.append((a // rowl * rowl, -(-b // rowl) * rowl))
        data.append([bytes(v) for v in p[y0:y1, x0:x1]])
    return dict(x=x0 // per, y=y0, w=(x1 - x0) // per, h=y1 - y0, rows=rows, data=data)


SLICE = 12                                        # F.SIDE_H lines / NPOSE poses


def sliced(card, pics, ground):
    """THE VGA'S MIDDLE FLIPPER, as sprites of SLICE lines (FLIPPER-SPEC
    76.2): six poses of one are the 72 lines beside the compose buffer
    exactly. Each is cut to its own columns; one no pose changes is left out."""
    import numpy as np
    whole = boxed(card, pics, ground)
    out = []
    for y in range(whole["y"], whole["y"] + whole["h"], SLICE):
        cut = [np.array(ground) for _ in pics]
        for c, p in zip(cut, pics):
            c[y:y + SLICE] = p[y:y + SLICE]
        if any((c != cut[0]).any() for c in cut):
            f = boxed(card, cut, ground)
            assert f["h"] * len(pics) <= F.SIDE_H
            out.append(f)
    return out


_SPR = {}


def sprites(card):
    """Every sprite of a card: the left, the right and the upper flipper, the
    middle one (on the VGA in slices), then the 24 chips."""
    if card in _SPR:
        return _SPR[card]
    import numpy as np
    plate, posed, bare, open_ = layers()[card]
    out = [dict(boxed(card, posed[i], plate), drv=("FLIP", i), cls="MUST") for i in range(3)]
    mid = sliced(card, posed[3], open_) if card == "vga" else [boxed(card, posed[3], open_)]
    out += [dict(f, drv=("FLIP", 3), cls="MUST") for f in mid]
    on = picture()[1][CHIP0]
    for k in range(NCHIP):
        if card == "vga":
            six = lambda c: bytes(int(v) >> 2 for v in c) * 2     # noqa: E731
            out.append(dict(lamp=(CHIP0 + k, CHIP0 + k, [six(on), six(CHIP_OFF)]), drv=("DROP", k), cls="MUST",
                            y=271 + 16 * (k >> 3)))
            continue
        # (whole bytes a chip, and no byte two chips': a pitch is four and a half)
        x0, x1 = (round((11 + 18 * (k + n & 7) + (18 * 8 if k + n >> 3 != k >> 3 else 0)) / 4) * 4 for n in (0, 1))
        y0 = 270 + 16 * (k >> 3)
        sx, sy = (2, 936 / 600) if card == "herc" else (1, 1)
        one = np.array(plate)
        win = (slice(int(y0 * sy), int((y0 + 16) * sy)), slice(x0 * sx, x1 * sx))
        one[win] = bare[win]
        f = boxed(card, [plate, one], plate)
        out.append(dict(f, rows=[(0, f["h"])] * 2, drv=("DROP", k), cls="MUST"))
    _SPR[card] = out
    return out


def vga_side():
    """What the VGA keeps beside its compose buffer: the middle flipper's
    slices, a column each. -> {sprite: its column's first address}"""
    side, col = {}, F.SIDE_X
    for i, f in enumerate(sprites("vga")):
        if f["drv"] == ("FLIP", 3):
            side[i] = col
            col += f["w"]
    assert col <= F.SIDE_X + F.SIDE_W, "the middle flipper is %d addresses wide in all" % (col - F.SIDE_X)
    return side


def flip_chunk(card, store):
    """FFC_FLIP (FLIPPER-SPEC 13, 16, 76)."""
    fl = sprites(card)
    n = len(fl)
    side = vga_side() if card == "vga" else {}
    b, at = bytearray(A["FFJ_FLIP"] + n * A["FFJF_SIZE"]), 0
    for i, f in enumerate(fl):
        rec = A["FFJ_FLIP"] + i * A["FFJF_SIZE"]
        if "lamp" in f:
            core, halo, cols = f["lamp"]
            struct.pack_into("<HHHHHH", b, rec, core, halo, 0, len(cols), len(b), 0)
            b += b"".join(cols)
            continue
        if i in side:                            # (below 0: beside the compose buffer)
            struct.pack_into("<HHHHhH", b, rec, f["x"], f["y"], f["w"], f["h"],
                             F.SIDE_Y * 80 + side[i] - store, len(b))
        else:
            struct.pack_into("<HHHHHH", b, rec, f["x"], f["y"], f["w"], f["h"], at, len(b))
            at += len(f["data"]) * f["w"] * f["h"]
        for a0, a1 in f["rows"]:
            assert 0 <= a0 < a1 <= f["h"] <= 255
            b += bytes([a0, a1])
    b += bytes(len(b) & 1)
    struct.pack_into("<HHHHH", b, 0, NPOSE, store, n, len(b), max(1, round(F.RATES[card] / 6)))
    box = lambda f: "lamp" not in f                               # noqa: E731
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if box(fl[i]) and box(fl[j])
             and fl[i]["x"] < fl[j]["x"] + fl[j]["w"] and fl[j]["x"] < fl[i]["x"] + fl[i]["w"]
             and fl[i]["y"] < fl[j]["y"] + fl[j]["h"] and fl[j]["y"] < fl[i]["y"] + fl[i]["h"]]
    meets = {i for p in pairs for i in p}
    for i, f in enumerate(fl):
        b += bytes([A["FFJK_" + f["drv"][0]], f["drv"][1] if len(f["drv"]) > 1 else 0, 0, 0,
                    A["FFJC_" + f["cls"]], int(i in meets)])
    struct.pack_into("<H", b, A["FFJ_PAIR"], len(b))
    b += bytes([len(pairs)]) + bytes(v for p in pairs for v in p)
    if card == "vga":
        b += F.flip_rects(fl, side, len(b))
    assert len(b) <= A["FFJ_BYTESV" if card == "vga" else "FFJ_BYTES"], "FFC_FLIP is %d bytes" % len(b)
    return bytes(b)


def cover_bits(card):
    return None                                   # (nothing here stands over the ball)


def cycles():
    """The art's free runs that are ONE TURNING PATTERN, as the VGA module's
    cycles: (base, length, turn, period in frames). A run that is authored
    frame by frame waits for the palette's own milestone (FLIPPER-SPEC 78)."""
    import base64
    out, spent = [], 0
    for r in picture()[2]["runs"]:
        fr = [base64.b64decode(v) for v in r["frames"]]
        n = r["n"]
        if "on" in r or len(fr) != n or n < 4 or len(out) == 8 or spent + n > 64:
            continue
        turn = lambda k: all(fr[i] == fr[0][-3 * k * i % (3 * n):] + fr[0][:-3 * k * i % (3 * n)]  # noqa: E731
                             for i in range(n))
        way = 1 if turn(1) else -1 if turn(-1) else 0
        if way:
            out.append((r["start"], n, 1 if way > 0 else 0xFF, max(1, round(r["ms"] * 35 / 1000))))
            spent += n
    return out


# --------------------------------------------------------------------------
# what it says and plays, for now
# --------------------------------------------------------------------------
def text_chunk():
    """FFC_SCENES #0: no words yet (FLIPPER-SPEC 78)."""
    return struct.pack("<HHHH", *[A["FFW_SIZE"]] * 4)


# FOR NOW: an effect of Event Horizon's bank for each event that has a cousin
# there. The table's own bank and song are in k640/music
COUSIN = dict(BUMPER="BUMPER", SLING="SLING", STANDUP="STANDUP", DROP="DROP", INLANE="INLANE", OUTLANE="OUTLANE",
              KICKBACK="KICKBACK", DRAIN="DRAIN", LAUNCH="LAUNCH", NUDGE="NUDGE", SERVE="SERVE", OVER="OVER",
              SAVED="SAVED", TILT="TILT", BALL_END="BALL_END", OFFBUS="TOPLANE", CARD="LOCK", CARDFULL="TOPLANE",
              MEMFULL="SINGULARITY", PCHIT="MOON", HALT="JACKPOT", SPEAKER="BUMPER", DISK="HOLE", BOOT="SINGULARITY",
              BUG="HORIZON", EXTRA="JACKPOT")


def sound():
    rider, mus, sfx, _ = _EH_SOUND()
    bank, paras = struct.unpack_from("<HH", mus, 0)
    rider = rider[:bank * 16 - F.A["FFT_MAPB"] + paras * 16]      # (the bank alone)
    last, eh = A["FFEV_LAST"], F_EV
    out = bytearray(b"\xff\x00" * (last + 1))
    for ours, theirs in COUSIN.items():
        k = 2 * A["FFEV_" + ours]
        out[k:k + 2] = sfx[2 * eh[theirs]:2 * eh[theirs] + 2]
    out += sfx[2 * (eh["last"] + 1):]             # (the engine's own: the flippers' thunks)
    size = A["FFU_SONG"] + 4
    m = struct.pack("<HHHHHHHH", bank, paras, 1, 0, size, 0, 0, 0) + struct.pack("<HH", 0, 0)
    return bytes(rider), m + b"\xff\xff" * (last + 1), bytes(out), ["640K has no song yet: its bank is Event Horizon's"]


def shots():
    """The desktop window's pictures: ffshart's cuts, of this table."""
    import ffshart
    from PIL import Image
    idx, pal, _ = picture()
    im = Image.fromarray(pal[idx], "RGB")
    keep = ffshart._source, ffshart.PIC
    full, hole = (8, 40, 192, 264), (8, 40, 184, 216)             # (the same sizes: the window's faces)
    try:
        ffshart._source = lambda variant: im
        ffshart.PIC = {c: (full if p[0] == ffshart.CUT_FULL else hole, p[1], p[2]) for c, p in keep[1].items()}
        return ffshart.shots()
    finally:
        ffshart._source, ffshart.PIC = keep


_EH_SOUND = F.sound
F_EV = {n: F.A["FFEV_" + n] for n in F.A["FFEV_ORDER"]}
F_EV["last"] = F.A["FFEV_LAST"]


def describe():
    """This table into fftable: from here fftable.build() is 640K's."""
    F.use(A=A, TABLE=dict(name=b"640K", engine=A["FFENG_K640"]), DISPLAYS=DISPLAYS, CYCLES=cycles(),
          simmods=simmods, sim=sim, model_check=model_check, konst_chunk=konst_chunk, props_chunk=props_chunk,
          coll_chunks=coll_chunks, art=art, sprites=sprites, vga_side=vga_side,
          flip_chunk=flip_chunk, cover_bits=cover_bits, text_chunk=text_chunk, sound=sound, shots=shots,
          clip_blob=lambda card=None: None, attract_chunk=lambda: None)
    return F


if __name__ == "__main__":
    describe()
    F.main()
