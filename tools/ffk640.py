#!/usr/bin/env python3
"""Build 640K's table file, 640K.FFT (docs/FLIPPER-SPEC.md 71).

    python3 tools/ffk640.py -o build/640K.FFT [--report]

640K's DESCRIPTION for tools/fftable.py, which builds the file: every name
here that fftable.py has too stands in its place (fftable.use). What is the
same for both tables - the file's shape, the ball, the pole, the packing, the
camera's record - is fftable's own and is not repeated.

Where each thing comes from (all under docs/plans/floppy-flipper/):
  the model      k640/ksim.py build_constants(rate, table), k640/k640.table.*
  the plates     k640/out/k640-plate.png, -cga-plate.png, -herc-plate.png, and
                 k640.json's runs of colour (k640/KART.md)
  the flippers   k640/out/k640-props.json's records and out/props/ strips
  the chips      the same on the CGA and the Hercules; on the VGA a chip's body
                 is a palette entry of its own, 158 to 181 (k640/KPROPS.md)
  the ball       k640/ball/out2/k640-ball-bit.json (k640/ball/BALLS.md)
"""
import argparse
import importlib.util
import json
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fftable as F                                # noqa: E402

DIR = F.PLAN / "k640"
A = F.abi("ffk640a.inc")


def _places():
    """FFKY_*: ffk640a.inc's places in the engine's part of FFC_FLIP."""
    at = 6 * A["FFKQ_N"]
    for line in (ROOT / "apps/flipper/ffk640a.inc").read_text().splitlines():
        m = re.match(r"^\s+FFKY\s+(\w+),\s*([\d *]+)", line)
        if m:
            A["FFKY_" + m.group(1)] = at
            at += eval(m.group(2), {}, {})                        # noqa: S307
    A["FFKY_SIZE"] = at


_places()
CARDS = F.CARDS
NFLIP, NCHIP = 4, 24
CHIP0 = 158                                       # the first chip's palette entry (the art's `chips`)
CHIP_OFF = (4, 8, 12)                             # ...and its colour knocked out (the art's `off`)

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
    k = ksim.build_constants(F.RATES["vga"], t)
    if (A["FFK_STEPS"], A["FFK_TURBO"]) != (k["STEPS"], k["STEPS_TURBO"]):
        bad.append("STEPS or STEPS_TURBO")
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
    start = sim(card)                             # (what KSim.reset types rather than names)
    K["PARTS0"] = start.parts
    lit = start.lit
    ksim.relight(start)                           # (the engine's reset works it out)
    if (lit, start.next_mode, start.ball, start.cards) != (start.lit, 1, 1, [0] * 5):
        raise SystemExit("ffk640: a game starts otherwise than ffk640.inc's ffp_reset has it")
    if sum(f["swing"] + 1 for f in t["flippers"]) > 832:
        raise SystemExit("ffk640: the flippers' swings are more places than ffeng.asm's FFP_NTSZ holds")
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
        COLS=w(t["cols"]), ROWS=w(t["rows"]), PAD0=b"\0\0", PAD=b"\0\0")
    out = bytearray()
    for n, size in A["FFO_ORDER"]:
        v = bytes([R[n[2:]]]) if n.startswith("R_") else vals[n][:size] if n.startswith("PAD") else vals[n]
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
DISPLAYS = [(176, 54), (96, 412)]                 # the two glass displays (klayout.py)
NPOSE = F.NPOSE
_PIC, _ART, _STRIP = {}, {}, {}


def picture():
    """(the VGA plate's indices, 256 x 3 bytes with every chip in its socket,
    k640.json, the props' records by id)."""
    if not _PIC:
        import base64
        import numpy as np
        im = _open("k640-plate.png", (320, 600))
        pal = np.array((im.getpalette() + [0] * 768)[:768], dtype=np.uint8).reshape(256, 3)
        rec = json.loads((OUT / "k640.json").read_text())
        chips = [r for r in rec["runs"] if r["name"] == "chips"][0]
        assert (chips["start"], chips["n"]) == (CHIP0, NCHIP), "the art's chips are not entries 158 to 181"
        pal[CHIP0:CHIP0 + NCHIP] = np.frombuffer(base64.b64decode(chips["on"]), dtype=np.uint8).reshape(-1, 3)
        props = {r["id"]: r for r in json.loads((OUT / "k640-props.json").read_text())["props"]}
        _PIC["p"] = (np.array(im), pal, rec, props)
    return _PIC["p"]


def _open(name, size=None):
    from PIL import Image
    im = Image.open(OUT / name)
    assert im.mode == "P" and (size is None or im.size == size), name
    return im


def line_of(card, y):
    return y * 936 // 600 if card == "herc" else y        # (kcards.py's Card.win)


def strip(card, rid, pose):
    """Prop `rid`'s own picture `pose` for a card, as its strip has it."""
    import numpy as np
    x, y, w, h = picture()[3][rid]["strip"][card][pose]
    if (rid, card) not in _STRIP:
        _STRIP[rid, card] = np.array(_open("props/%s-%s.png" % (rid, card)))
    return _STRIP[rid, card][y:y + h, x:x + w]


def posed(card, ground, rid, pose, place=(0, 0)):
    """A copy of the card's picture with prop `rid` in `pose` at a place."""
    import numpy as np
    r = picture()[3][rid]
    cut = strip(card, rid, pose)
    h, w = cut.shape
    k = 2 if card == "herc" else 1
    x0, y0 = (r["box"][0] + place[0]) * k, line_of(card, r["box"][1] + place[1])
    a = ground.copy()
    a[y0:y0 + h, x0:x0 + w] = cut
    return a


FLIPS = ("flip_left", "flip_right", "flip_upper", "flip_middle")


def layers():
    """{card: (the plate, [flipper][pose] whole pictures)}. The plate has no
    flipper on it: every one is a sprite kept in bands (FLIPPER-SPEC 80)."""
    if not _ART:
        import numpy as np
        for c in CARDS:
            plate = picture()[0] if c == "vga" else np.array(
                _open("k640-%s-plate.png" % c, (640, 936) if c == "herc" else (320, 600)))
            for rid in FLIPS:
                assert (posed(c, plate, rid, "none") == plate).all(), "%s's `none` is not the %s plate" % (rid, c)
            _ART[c] = (plate, [[posed(c, plate, rid, "p%d" % k) for k in range(NPOSE)] for rid in FLIPS])
    return _ART


def art(card):
    return [bytes(r) for r in layers()[card][0]], first_palette() if card == "vga" else None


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


def rects_of(u, most, cost):
    """fftable's change_rects at another price: (a rectangle, a row, a byte)."""
    keep, F.RECT_COST = F.RECT_COST, cost
    try:
        return F.change_rects(u, most)
    finally:
        F.RECT_COST = keep


KEEP = (1, 0, 1)                                  # a band is kept: its bytes are the price


def banded(card, pics, plate):
    """A flipper: boxed()'s record, and for each pose the bands of rows, at
    most FFBD_MAX and each as narrow as its rows' own bytes, that hold every
    byte the pose is not the plate on, the fewest bytes such: `bands`, a pose [(y0, y1, x0, x1)] in bytes of the box."""
    f = boxed(card, pics, plate)
    per = PERB[card]
    ground = [bytes(v) for v in plate[f["y"]:f["y"] + f["h"], f["x"] * per:(f["x"] + f["w"]) * per]]
    f["ground"], f["bands"] = ground, []
    for box in f["data"]:
        u = [[box[r][c * per:c * per + per] != ground[r][c * per:c * per + per] for c in range(f["w"])]
             for r in range(f["h"])]
        rects = rects_of(u, A["FFBD_MAX"], KEEP)
        assert 0 < len(rects) <= A["FFBD_MAX"] and all(p[1] <= q[0] for p, q in zip(rects, rects[1:]))
        held = {(r, c) for y0, y1, x0, x1 in rects for r in range(y0, y1) for c in range(x0, x1)}
        assert all((r, c) in held for r in range(f["h"]) for c in range(f["w"]) if u[r][c])
        f["bands"].append(rects)
    f["rows"] = [(r[0][0], r[-1][1]) for r in f["bands"]]
    return f


def changes(card, f):
    """A flipper's changes of pose: {(a, b): [(x, y, w, h, at, stride)]} in
    bytes of its box, every byte a and b differ in and no byte twice, each
    rectangle whole in one of b's bands or clear of them all - where b is the
    plate, and the clean copy has it. `at` is from the flipper's own bytes."""
    per, w, h = PERB[card], f["w"], f["h"]
    byte = lambda box, r, c: box[r][c * per:c * per + per]        # noqa: E731
    out, start, at = {}, [], w * h
    for rects in f["bands"]:
        start.append([])
        for y0, y1, x0, x1 in rects:
            start[-1].append(at)
            at += (x1 - x0) * (y1 - y0)
    for a in range(NPOSE):
        for b in range(NPOSE):
            if a == b:
                continue
            u = [[byte(f["data"][a], r, c) != byte(f["data"][b], r, c) for c in range(w)] for r in range(h)]
            got = []

            def cover(y0, y1, x0, x1, at0, stride):
                """...the differing bytes of one part, at0 its corner's byte."""
                part = [u[r][x0:x1] for r in range(y0, y1)]
                if any(map(any, part)):
                    for p0, p1, q0, q1 in F.cover_rects(part):
                        got.append((x0 + q0, y0 + p0, q1 - q0, p1 - p0, at0 + p0 * stride + q0, stride))
            y = 0
            for (y0, y1, x0, x1), at0 in list(zip(f["bands"][b], start[b])) + [((h, h, 0, 0), 0)]:
                if y0 > y:
                    cover(y, y0, 0, w, y * w, w)
                if y1 > y0:
                    if x0:
                        cover(y0, y1, 0, x0, y0 * w, w)
                    cover(y0, y1, x0, x1, at0, x1 - x0)
                    if x1 < w:
                        cover(y0, y1, x1, w, y0 * w + x1, w)
                y = y1
            seen = [[0] * w for _ in range(h)]
            for x, y, dx, dy, _, _ in got:
                for r in range(y, y + dy):
                    for c in range(x, x + dx):
                        seen[r][c] += 1
            assert all(seen[r][c] == 1 if u[r][c] else seen[r][c] < 2 for r in range(h) for c in range(w))
            out[a, b] = got
    return out


def change_table(card):
    """The flippers' changes() as the module reads them (fftable.change_lists):
    (bytes, copies)."""
    fl, at, got = sprites(card)[:NFLIP], 0, []
    for f in fl:
        got.append({k: [(x, y, w, h, at + src, stride, f["x"], f["y"]) for x, y, w, h, src, stride in v]
                    for k, v in changes(card, f).items()})
        at += sum(len(row) // PERB[card] for p in kept(card, f) for row in p)
    return F.change_lists(len(fl), lambda i, a, b: got[i][a, b])


def kept(card, f):
    """The pictures the store keeps of a sprite, each a list of rows: a
    flipper's clean box and its poses' bands; any other's boxes."""
    per = PERB[card]
    if "loose" in f:
        return []
    if "bands" not in f:
        return f["data"]
    return [f["ground"]] + [[row[x0 * per:x1 * per] for row in box[y0:y1]]
                            for box, rects in zip(f["data"], f["bands"]) for y0, y1, x0, x1 in rects]


# THE VGA'S 64 ADDRESSES BESIDE THE COMPOSE BUFFER, 72 lines of them (FLIPPER-
# SPEC 81): the loose things' cells and the plate under them, which must be 80
# to a line; and five boxes, a column each. (column, line) of each
SIDE_BOX = dict(SPEAKER=(48, 0), SWITCH=(56, 0), DISK=(62, 0), HEAD=(71, 0), KEYH=(77, 0), KEYA=(77, 18))
SIDE_LOOSE = dict(BUG=((16, 0), (16, 30), (16, 51)), CARD=((28, 0), (28, 30), (28, 46)),
                  CHIP=((35, 0), (35, 18), (35, 33)), PART=((35, 48), (43, 56), (71, 60)),
                  PC=((43, 0), (43, 30), (43, 43)))              # the cell, the two saves
# a cell's bytes a line and lines on each card: what two places of the thing
# that can be told as one change cover
CELL = dict(vga=dict(BUG=(12, 30), CARD=(7, 30), PART=(5, 20), CHIP=(8, 18), PC=(5, 26)),
            cga=dict(BUG=(12, 30), CARD=(6, 30), PART=(4, 20), CHIP=(7, 18), PC=(6, 26)),
            herc=dict(BUG=(12, 48), CARD=(6, 48), PART=(4, 32), CHIP=(7, 30), PC=(6, 42)))
SLOTS = ("BUG", "CARD", "PART", "CHIP", "PC")
assert max(h for _, h in CELL["vga"].values()) <= 72, "a cell taller than ffvga.asm FFV_R80N"


def side_boxes():
    """{sprite: its (column, line)} of the boxes kept beside the compose buffer."""
    return {A["FFKS_BOX"] + A["FFKB_" + n]: c for n, c in SIDE_BOX.items()}


def flip_store(card):
    """Every sprite's kept() pictures, one after another: on the VGA as rows of
    320 pixels, but for side_boxes()'s; on the others packed, a picture that
    is there already not again, and behind them the loose things' pictures
    and the room their cells take."""
    if card != "vga":
        return store6(card)[0]
    side = side_boxes()
    pics = [p for i, f in enumerate(sprites(card)) if "lamp" not in f and i not in side for p in kept(card, f)]
    flat = b"".join(row for p in pics for row in p)
    flat += bytes(-len(flat) % 320)
    return [flat[i:i + 320] for i in range(0, len(flat), 320)]


_SPR = {}


def vga_side_rows():
    """The 72 lines after the table as an FFC_ART band: side_boxes()'s."""
    rows = [bytearray(320) for _ in range(F.SIDE_H)]
    fl = sprites("vga")
    taken = [bytearray(80) for _ in range(F.SIDE_H)]
    for i, (col, r) in side_boxes().items():
        w = fl[i]["w"]
        for j, row in enumerate([row for box in fl[i]["data"] for row in box], r):
            assert col >= 16 and not any(taken[j][col:col + w]), "the boxes beside the compose buffer lie over each other"
            taken[j][col:col + w] = b"\1" * w
            rows[j][col * 4:col * 4 + len(row)] = row
    for n, v in SIDE_LOOSE.items():
        for k, (c, r) in enumerate(v):
            w, h = CELL["vga"][n] if k == 0 else slot_size("vga", n)
            assert c >= 16 and c + w <= 80 and r + h <= F.SIDE_H, n
            for j in range(r, r + h):
                assert not any(taken[j][c:c + w]), "%s's place %d is over another's" % (n, k)
                taken[j][c:c + w] = b"\1" * w
    return [bytes(r) for r in rows]


def flip_store6():
    """The Hercules's flippers, which are kept behind the regions grid (their
    six whole boxes are more than the room behind the blur frames)."""
    return b"".join(F.pack_rows(p, 1) for f in sprites("herc")[:NFLIP] for p in f["data"])


def store6(card):
    """A small card's pose store: (its bytes, {sprite: where its pictures begin},
    {a loose picture: where it is}, {a slot: its three places})."""
    if card in _STORE:
        return _STORE[card]
    bits = 2 if card == "cga" else 1
    out, at, seen, boxes = bytearray(), {}, {}, []
    for i, f in enumerate(sprites(card)):
        if "loose" in f:
            continue
        if card == "herc" and i < NFLIP:
            at[i] = A["FFT_REGB"] + sum(6 * g["w"] * g["h"] for g in sprites(card)[:i])
            continue
        b = b"".join(F.pack_rows(p, bits) for p in f["data"])
        if b not in seen:
            seen[b] = len(out)
            out += b
            boxes.append((f["w"], f["h"], len(f["data"])))
        at[i] = seen[b]
    pics = {}
    for k, (px, hx, hy, hole) in enumerate(loose_pics(card)):
        keep = (1 << bits) - 1
        pics[k] = len(out)
        out += F.pack_rows([[keep if v == hole else 0 for v in r] for r in px.tolist()], bits)
        out += F.pack_rows([[0 if v == hole else v for v in r] for r in px.tolist()], bits)
        boxes.append((px.shape[1] // PERB[card], px.shape[0], 2))
    cells = {}
    for n in SLOTS:
        cw, ch = CELL[card][n]
        w, h = slot_size(card, n)
        assert w <= cw and h <= ch
        cells[n] = [len(out), 0, 0]               # (the plate is the picture's: nothing to keep)
        out += bytes(cw * ch)
    _BOXES[card] = boxes
    _STORE[card] = (bytes(out), at, pics, cells)
    return _STORE[card]


def pose_boxes(card):
    """store6()'s pictures as boxes, for the file (FLIPPER-SPEC 102.3)."""
    store6(card)
    return _BOXES[card]


def pose_boxes6():
    """flip_store6()'s."""
    return [(f["w"], f["h"], len(f["data"])) for f in sprites("herc")[:NFLIP]]


_STORE, _LOOSE, _BOXES = {}, {}, {}
BUGS = ("e0", "e1", "ne0", "ne1", "se0", "se1", "s0", "s1", "w0", "w1", "sw0", "sw1", "squash", "puff", "fixed", "hole")
CARDN = ("video", "sound", "memory", "disk", "turbo")


def loose_pics(card):
    """Every loose picture of a card, FFKX_*'s order: (its pixels, whole bytes
    wide, from its left edge to its place in world pixels, from its first
    line to it in card lines, the value of a hole)."""
    if card in _LOOSE:
        return _LOOSE[card]
    import numpy as np
    props, out = picture()[3], []
    hole = {"vga": 255, "cga": 4, "herc": 2}[card]

    def add(rid, pose, mirror=None, odd=False):
        r = props[rid]
        x0, y0, x1, _ = r["at"][pose]
        px = strip(card, rid, pose + ("+2" if odd and card != "vga" else ""))
        if mirror:
            px, x0 = px[:, ::-1], -x1
        # (the lines: from the first of its places)
        py = r["places"][0][1]
        hy = line_of(card, py) - line_of(card, py + y0)
        out.append((np.array(px), -x0 + (2 if odd and card != "vga" else 0), hy, hole))
    for n in BUGS:
        m = props["bug"]["mirror"].get(n)
        add("bug", m or n, m)
    for n in CARDN:
        add("card", n)
    for n in ("part", "spark"):
        add("part", n)
    for odd in (False, True):
        for n in ("up", "tilt", "tilt_l", "bits"):
            add("chip_out", n.replace("_l", ""), n == "tilt_l", odd)
    assert len(out) == A["FFKX_N"]
    for px, hx, hy, _ in out:
        assert px.shape[1] % PERB[card] == 0 and (card == "vga" or px.shape[1] // PERB[card] in (4, 6, 8)) and -128 <= hx < 128 and -128 <= hy < 128
    _LOOSE[card] = out
    return out


def slot_size(card, slot):
    """The most bytes a line and lines a slot's thing covers (the VGA: an
    address more, for a place that is not a whole one)."""
    if slot == "PC":
        return {"vga": (5, 13), "cga": (6, A["FFB_RHC"] if "FFB_RHC" in A else 13), "herc": (6, 20)}[card]
    first = {"BUG": 0, "CARD": A["FFKX_CARD"], "PART": A["FFKX_PART"], "CHIP": A["FFKX_CHIP"]}[slot]
    last = {"BUG": A["FFKX_CARD"], "CARD": A["FFKX_PART"], "PART": A["FFKX_CHIP"], "CHIP": A["FFKX_N"]}[slot]
    pics = [p[0].shape for p in loose_pics(card)[first:last]]
    return max(w for _, w in pics) // PERB[card] + (card == "vga"), max(h for h, _ in pics)


def keep_whole():
    """[(first, past) Hercules line] where a loose thing may be: each lies in
    one claim of the picture, as a box does."""
    props, out = picture()[3], []
    for rid in ("bug", "part", "chip_out"):
        lo = min(at[1] for at in props[rid]["at"].values())
        hi = max(at[3] for at in props[rid]["at"].values())
        ys = [p[1] for p in props[rid]["places"]] + ([128] if rid == "part" else [])
        out.append((line_of("herc", min(ys) + lo) - 1, line_of("herc", max(ys) + hi) + 2))
    out.append((line_of("herc", 58 - 8) - 1, line_of("herc", 91 + 8) + 2))
    pc = json.loads((DIR / "k640.table.json").read_text())["pc"]
    ln = lambda v: v / 256 / 1.2 * 1.56                           # noqa: E731
    out.append((int(ln(pc["y"] - pc["top"])) - 12, int(ln(pc["y"])) + 12))
    return out


def loose_chunk(card, base):
    """The loose pictures as the VGA's module reads them, to lie at `base` in
    the ball's chunk -> (bytes, {picture: where its two words are - its shape and
    its bytes})."""
    shapes, datas, pics, seen = bytearray(), bytearray(), {}, {}
    todo = []
    for k, (px, hx, hy, hole) in enumerate(loose_pics(card)):
        shape, data = F.vga_shape(px.tolist(), hole, 0)
        key = shape + data
        if key not in seen:
            seen[key] = len(todo)
            todo.append((shape, data))
        pics[k] = seen[key]
    at0 = [0]
    for shape, _ in todo:                         # the shapes together (FFBV_AREA), then a word
        at0.append(at0[-1] + len(shape))          # pair a picture, then the bytes
    nsh, npic = at0[-1], len(todo)
    head = bytearray()
    for i, (shape, data) in enumerate(todo):
        shapes += shape
        head += struct.pack("<HH", base + at0[i], base + nsh + 4 * npic + len(datas))
        datas += data
    _BUILD["loose_area"] = (base, nsh // 4)
    return bytes(shapes + head + datas), {k: base + nsh + 4 * i for k, i in pics.items()}



def play_block(card):
    """The engine's part of FFC_FLIP: ffk640a.inc FFKY_*."""
    props, rate = picture()[3], F.RATES[card]
    steps = lambda s: max(1, min(253, round(s * rate)))           # noqa: E731
    head, tail = bytearray(A["FFKY_SIZE"]), bytearray()

    def seq(name, levels, loop=False):
        """levels: for VIDEO 0, 1, 2 up, [(pose number, seconds or None)]."""
        for v, lst in enumerate(levels):
            b = bytearray()
            for pose, sec in lst:
                if None not in (pose, sec):        # (no time: it rests there, which is its state's own picture;
                                                   # no pose: this card has not got it)
                    b += bytes([pose, steps(sec)])
            b += b"\xfe" if loop else b"\xff"
            struct.pack_into("<H", head, 6 * A["FFKQ_" + name] + 2 * v, A["FFKY_SIZE"] + len(tail))
            tail.extend(b)

    def play(name, rid, key=None, number=None, loop=False):
        p = props[rid]["play"]
        number = number or (lambda n, p=poses_of(card, rid): p.index(n) if n in p else None)
        if key:
            levels = [p[key]] * 3
        else:
            levels = [p["0"], p.get("1", p["0"]), p.get("2", p.get("1", p["0"]))]
        seq(name, [[(number(n), s) for n, s in lst] for lst in levels], loop)
    play("CAP", "cap0")
    play("SLING", "sling")
    play("SPEAKER", "speaker")
    play("SWITCH", "switch")
    play("SWLIT", "switch", "SWITCHLIT")
    play("DOOR", "door")
    play("DISK", "disk")
    d = poses_of(card, "disk")
    head[A["FFKY_SEAT"]] = d.index("seat")
    out = [(d.index(n) if n in d else None, 0.09) for n in ("in2", "in1")]
    seq("DISKOUT", [[], out, out])
    assert props["disk"]["play"]["last 0.18 s"] == [["in2", 0.09], ["in1", 0.09], ["none", None]]
    play("HEAD", "head", loop=True)
    p = props["anykey"]["play"]
    # (the VGA's bar has no lit picture: the lamp says it)
    lit = 0 if card == "vga" else 1
    seq("PRESS", [[(poses_of(card, "anykey").index("down"), p["LAUNCH"][0][1])]] * 3)
    seq("ANYKEY", [[(lit, p["0"][0][1]), (0, p["0"][1][1])]] * 3, True)
    seq("KEY", [[(1, props["key_h"]["play"]["0"][0][1])]] * 3)
    seq("FAN", [[(k, s) for k, (_, s) in enumerate(props["fan"]["play"]["0"])]] * 3, True)
    play("BUGHIT", "bug", "BUG", lambda n: BUGS.index(n))
    c = props["card"]["play"]
    assert [s for s, _ in c["0"]] == ["at line 72", "at its level's lamp"]
    assert [s for s, _ in c["1"]] == ["at line 58", "line 72", "2 lines past its lamp", "at its lamp"]
    c0, c1 = ([s for _, s in c[k]] for k in "01")
    seq("CARD", [[(1, c0[0]), (3, c0[1])]] + [list(enumerate(c1))] * 2)
    q = [s for _, s in props["part"]["play"]["1"]]
    seq("PART", [[]] + [list(enumerate(q))] * 2)
    play("CHIP", "chip_out", None, lambda n: ("up", "tilt", "tilt_l", "bits").index(n))
    y = lambda n: A["FFKY_" + n]                                  # noqa: E731
    # the bug: where it stands, and a third and two thirds of the way on
    places, ways = props["bug"]["places"], "e se ne se se e se s s sw w w hole".split()
    for i, (px, py) in enumerate(places):
        nx, ny = places[min(12, i + 1)]
        for k in range(3):
            n = BUGS.index("hole") if ways[i] == "hole" else BUGS.index(ways[i] + "0") + (k == 1)
            x, ln = px + (nx - px) * k / 3, line_of(card, round(py + (ny - py) * k / 3))
            x = round(x) if card == "vga" else round(x / 4) * 4    # (a whole byte: KPROPS.md, the engine's note 2)
            struct.pack_into("<BHH", head, y("BUG") + 15 * i + 5 * k, n, x, ln)
    card_at = props["card"]["places"]
    struct.pack_into("<5H", head, y("CARDX"), *[p[0] for p in card_at])
    lines = [58, 72] + [v for lv in (1, 2, 3) for v in (89 - 11 * (lv - 1) + 2, 89 - 11 * (lv - 1))]
    struct.pack_into("<8H", head, y("CARDY"), *[line_of(card, v) for v in lines])
    part = props["part"]["places"]
    struct.pack_into("<9H", head, y("PARTX"), *[p[0] + (0 if card == "vga" else -(p[0] % 4)) for p in part])
    struct.pack_into("<3H", head, y("PARTY"), *[line_of(card, v) for v in (128, 136, 141)])
    chips = props["chip_out"]["places"]
    assert all(chips[i] == [chips[i & 7][0], chips[i & 24][1]] for i in range(NCHIP))
    struct.pack_into("<8H", head, y("CHIPX"), *[chips[i][0] for i in range(8)])
    struct.pack_into("<3H", head, y("CHIPY"), *[line_of(card, chips[i][1]) for i in (0, 8, 16)])
    # the captive ball: its x, and the frame of sixteen turns of a ball that
    # rolls straight up: the pole goes round in the plane of y and z
    import json
    pc = json.loads((DIR / "k640.table.json").read_text())["pc"]
    struct.pack_into("<H", head, y("PCX"), pc["x"] >> 8)
    head[y("WAKES"):y("WAKES") + 26] = wakes()
    poles = F.pole_map()
    for i in range(16):
        a = 2 * math.pi * i / 16
        cell = min(31, int((-math.sin(a) + 1) * 16))
        head[y("PCFR") + i] = poles[(0 if math.cos(a) >= 0 else 1024) + cell * 32 + 16]
    return bytes(head + tail)


# the boxes every card has, FFKB_*'s order, and the pictures of each: the first
# is the plate
BOXES_POSES = dict(cap0=("rest", "up", "down"), cap1=("rest", "up", "down"), cap2=("rest", "up", "down"),
                   sling=("rest", "kick", "back"), speaker=("rest", "out", "inn"), switch=("on", "mid", "slam", "off"),
                   door=("open", "shut", "up1", "up2", "up3"), disk=("none", "in1", "in2", "seat"),
                   head=("t0", "t1", "t2", "t3"), anykey=("up", "lit", "down"), key_h=("up", "down"),
                   key_a=("up", "down"), turbo=("out", "in"))
# the small cards' lamps, FFKL_*'s order: how many, what moves them (FFJC_*)
LAMPS = (("level", 15, "SLOW"), ("want", 5, "SLOW"), ("parts", 9, "SLOW"), ("op", 5, "MUST"), ("prog", 5, "SLOW"),
         ("drive", 1, "SLOW"), ("boot", 1, "SLOW"), ("heat", 7, "SLOW"), ("extra", 1, "SLOW"), ("sign", 1, "SLOW"),
         ("save", 1, "SLOW"), ("drive_in", 1, "SLOW"), ("fan", 1, "AMB"))


# what the VGA has not the room for (the first to go by KPROPS.md: the door has
# one place between shut and open, the disk one on its way, the sling no settle), and the bar's
# lit picture, which is a lamp there
VGA_NOT = {("anykey", "lit"), ("door", "up1"), ("door", "up3"), ("disk", "in1"), ("sling", "back")}


def poses_of(card, rid):
    return [n for n in BOXES_POSES[rid] if card != "vga" or (rid, n) not in VGA_NOT]


def sprites(card):
    """Every sprite of a card, in ffk640a.inc's order: the left, right, upper
    and middle flipper, the 24 chips, the boxes, two a loose thing (their box
    and picture are made as the game runs) and the small cards' lamps."""
    if card in _SPR:
        return _SPR[card]
    plate, fl = layers()[card]
    box = banded if card == "vga" else boxed
    out = [dict(box(card, fl[i], plate), drv=("FLIP", i), cls="MUST") for i in range(NFLIP)]
    on = picture()[1][CHIP0]
    for k in range(NCHIP):
        if card == "vga":
            six = lambda c: bytes(int(v) >> 2 for v in c) * 2     # noqa: E731
            out.append(dict(lamp=(CHIP0 + k, CHIP0 + k, [six(on), six(CHIP_OFF)]), drv=("DROP", k), cls="MUST",
                            y=271 + 16 * (k >> 3)))
            continue
        rid, place = ("chip%d" % k, (0, 0)) if k & 7 == 7 else ("chip", (18 * (k & 7), 16 * (k >> 3)))
        assert (posed(card, plate, rid, "in", place) == plate).all(), "chip %d's `in` is not the %s plate" % (k, card)
        f = boxed(card, [plate, posed(card, plate, rid, "gone", place)], plate)
        out.append(dict(f, rows=[(0, f["h"])] * 2, drv=("DROP", k), cls="MUST"))

    def prop(rid, poses, cls, place=(0, 0)):
        pics = [posed(card, plate, rid, n, place) for n in poses]
        assert (pics[0] == plate).all(), "%s's `%s` is not the %s plate" % (rid, poses[0], card)
        out.append(dict(boxed(card, pics, plate), drv=("EVENT", 0), cls=cls))
    assert len(out) == A["FFKS_BOX"]
    for rid, poses in BOXES_POSES.items():
        prop(rid, poses_of(card, rid),
             {"door": "MUST", "head": "SLOW", "disk": "MUST", "key_h": "SLOW", "key_a": "SLOW"}.get(rid, "FAST"))
    assert len(out) == A["FFKS_LOOSE"]
    for _ in range(2 * A["FFKO_N"]):
        out.append(dict(loose=1, x=0, y=0, w=1, h=1, rows=[(0, 1)], drv=("EVENT", 0), cls="MUST"))
    if card != "vga":
        assert len(out) == A["FFKS_LAMP"]
        rec = picture()[3]
        for name, n, cls in LAMPS:
            for k in range(n):
                rid, place = (name, (rec[name].get("places") or [(0, 0)] * (k + 1))[k]) if name != "op" else ("op%d" % k, (0, 0))
                prop(rid, rec[rid]["poses"], cls, place)
        assert len(out) == A["FFKS_LAMP"] + A["FFKL_N"]
    assert len(out) <= A["FFJ_MAXSPR" if card == "vga" else "FFJ_MAXSPR2"]
    _SPR[card] = out
    return out


def flip_chunk(card, store):
    """FFC_FLIP (FLIPPER-SPEC 13, 16, 80)."""
    fl = sprites(card)
    n, per = len(fl), PERB[card]
    b, at = bytearray(A["FFJ_FLIP"] + n * A["FFJF_SIZE"]), 0
    side = side_boxes() if card == "vga" else {}
    where = None if card == "vga" else store6(card)[1]
    rows, cols = {}, {}                           # (the same lines, the same colours: once)
    for i, f in enumerate(fl):
        rec = A["FFJ_FLIP"] + i * A["FFJF_SIZE"]
        if "lamp" in f:
            core, halo, cols_ = f["lamp"]
            c = b"".join(cols_)
            if c not in cols:
                cols[c] = len(b)
                b += c
            struct.pack_into("<HHHHHH", b, rec, core, halo, 0, len(cols_), cols[c], 0)
            continue
        if "bands" in f:
            struct.pack_into("<HHHHHH", b, rec, f["x"], f["y"], f["w"], f["h"], at, len(b))
        else:
            r = bytes(v for p in f["rows"] for v in p)
            if r not in rows:
                rows[r] = len(b)
                b += r
            if "loose" in f:
                src = 0
            elif i in side:                       # (below 0: beside the compose buffer)
                src = (F.SIDE_Y + side[i][1]) * 80 + side[i][0] - store & 0xFFFF
            else:
                src = at if card == "vga" else where[i]
            struct.pack_into("<HHHHHH", b, rec, f["x"], f["y"], f["w"], f["h"], src, rows[r])
        for a0, a1 in f["rows"]:
            assert 0 <= a0 < a1 <= f["h"] <= 255
            if "bands" in f:
                b += bytes([a0, a1])
        if "bands" in f:
            assert i < NFLIP and f["w"] < 256 and f["h"] <= 72      # (ffvga.asm FFV_R80N)
            at += f["w"] * f["h"]
            for rects in f["bands"]:
                e = bytearray(A["FFBD_SIZE"])
                e[A["FFBD_N"]] = len(rects)
                for j, (y0, y1, x0, x1) in enumerate(rects):
                    struct.pack_into("<BBBBH", e, A["FFBD_B"] + j * A["FFBB_SIZE"], x0, y0, x1 - x0, y1 - y0, at)
                    at += (x1 - x0) * (y1 - y0)
                b += e
        elif card == "vga" and i not in side and "loose" not in f:
            at += len(f["data"]) * f["w"] * f["h"]
    assert at == sum(len(row) // per for i, f in enumerate(fl) if card == "vga" and "lamp" not in f and i not in side
                     for p in kept(card, f) for row in p)
    b += bytes(len(b) & 1)
    struct.pack_into("<HHHHH", b, 0, NPOSE, store, n, len(b), max(1, round(F.RATES[card] / 6)))
    struct.pack_into("<H", b, A["FFJ_FLS"], len(b))
    at = len(b)
    b += bytes(A["FFBK_SIZE"])
    struct.pack_into("<HH", b, at, NFLIP, len(ball_chunk(card, False)) if card == "vga" else 0)
    struct.pack_into("<H", b, at + A["FFBK_SEG"], card == "herc")
    if card == "vga":
        base = len(ball_chunk(card, False)) + len(change_table(card)[0])
        pics = loose_chunk(card, base)[1]
        cells = {k: [(F.SIDE_Y + r) * 80 + c for c, r in v] for k, v in SIDE_LOOSE.items()}
    else:
        pics, cells = store6(card)[2:]
        pics = {k: v + store for k, v in pics.items()}
        cells = {k: [c + store for c in v] for k, v in cells.items()}
    if card == "vga":
        ball_chunk(card)
        struct.pack_into("<H", b, at + A["FFBK_PAL"], build_json()["pal_at"])
    elif card == "cga":
        struct.pack_into("<H", b, at + A["FFBK_PAL"], len(b))
        b += cga_sets()
    los = len(b)
    struct.pack_into("<H", b, at + A["FFBK_LOOSE"], los)
    b += struct.pack("<HBBH", A["FFKS_LOOSE"], len(SLOTS), len(pics), los + A["FFLO_SLOTS"] + len(SLOTS) * A["FFLS_SIZE"])
    for k in SLOTS:
        b += struct.pack("<BBHHH", *CELL[card][k], *cells[k])
    for k, (px, hx, hy, _) in enumerate(loose_pics(card)):
        b += struct.pack("<BBbbH", px.shape[1] // per, px.shape[0], hx, hy, pics[k])
    b += bytes(len(b) & 1)
    struct.pack_into("<H", b, 6, len(b))
    box = lambda f: "lamp" not in f and "loose" not in f          # noqa: E731
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if box(fl[i]) and box(fl[j])
             and fl[i]["x"] < fl[j]["x"] + fl[j]["w"] and fl[j]["x"] < fl[i]["x"] + fl[i]["w"]
             and fl[i]["y"] < fl[j]["y"] + fl[j]["h"] and fl[j]["y"] < fl[i]["y"] + fl[i]["h"]]
    meets = {i for p in pairs for i in p}
    for i, f in enumerate(fl):
        b += bytes([A["FFJK_" + f["drv"][0]], f["drv"][1] if len(f["drv"]) > 1 else 0, 0, 0,
                    A["FFJC_" + f["cls"]], int(i in meets)])
    struct.pack_into("<H", b, A["FFJ_PAIR"], len(b))
    b += bytes([len(pairs)]) + bytes(v for p in pairs for v in p) + b"\0\0"   # (no flipper's rectangles)
    assert len(b) <= A["FFJ_BYTES"], "FFC_FLIP is %d bytes" % len(b)
    b += bytes(len(b) & 1)
    struct.pack_into("<H", b, at + A["FFBK_PLAY"], len(b))
    b += play_block(card)
    return bytes(b)


def cover_bits(card):
    return None                                   # (nothing here stands over the ball)


# The free runs the VGA module turns, first come first kept: eight cycles, 64
# colours. The four that always run; then as many of those a card wakes as
# there is room for, FOR NOW all awake (FLIPPER-SPEC 78)


def first_palette():
    """The 256 entries a launch begins with: MONO, everything asleep and dark."""
    art_, led, runs, asleep, on, off, _, _ = look_colours("mono")
    pal = bytearray(768)
    pal[0:192], pal[240:288], pal[3 * CHIP0:] = art_, led, off
    for n in RUN_ORDER:
        s = 3 * build_json()["runs"][n]["start"]
        c = asleep[n] or runs[n][1][0]
        pal[s:s + len(c)] = c
    return bytes(v >> 2 for v in pal)


# --------------------------------------------------------------------------
# the ball: the bit
# --------------------------------------------------------------------------
_BALL = {}
_PHOS = {}


def phosphor_():
    if not _PHOS:
        import base64
        d = json.loads((DIR / "ball/out3/k640-ball-phosphor.json").read_text())
        _PHOS.update(d, blob=lambda b: F.os88lz.lz4_decompress(base64.b64decode(b["z"]), b["n"], tail=False))
        assert all(d[k] == ball_()[k] for k in ("poles", "start", "bhot", "w", "h", "bw", "bh")), \
            "the two balls do not roll alike: a swap would turn the ball"
    return _PHOS


def redden(a, b, t, up):
    """kpage.js redden(): colour a on its way to b, t of it, by hue."""
    def hsv(p):
        r, g, l = (v / 255 for v in p)
        x = max(r, g, l)
        d = x - min(r, g, l)
        h = -1 if not d else ((g - l) / d + 6) % 6 if x == r else (l - r) / d + 2 if x == g else (r - g) / d + 4
        return [h, d / x if x else 0, x]
    if t <= 0 or a == b:
        return bytes(a)
    p, q = hsv(a), hsv(b)
    p[0] = q[0] if p[0] < 0 else p[0]
    q[0] = p[0] if q[0] < 0 else q[0]
    d = q[0] - p[0]
    d = d - 6 if d > 3 else d + 6 if d < -3 else d
    d = d + 6 if up and p[0] > 2 and d < 0 else d
    h, s, v = (p[0] + d * t + 6) % 6, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t
    return bytes(max(0, min(255, int(255 * (v - v * s * max(0, min(k, 4 - k, 1)))))) for k in ((n + h) % 6 for n in (5, 3, 1)))


def embers(h, video, fr):
    """The phosphor's idle and flare frames at heat h of 0 to 3: on their way to
    Turbo's ember."""
    import base64
    if not h:
        return fr["idle"], fr["flare"]
    hot = phosphor_()["glow"]["states"]["turbo"]
    out = []
    for k in ("idle", "flare"):
        to = [base64.b64decode(f) for f in hot[k]["frames"]]
        out.append([b"".join(redden(f[j:j + 3], g[j:j + 3], h / 3, video == "vga") for j in range(0, 48, 3))
                    for f, g in zip(fr[k], to)])
    return out[0][::2], out[1]                    # (every other idle frame, for twice as long)


def _as_phosphor(f):
    """f() with the phosphor in the bit's place."""
    g = globals()
    keep, g["ball_"] = g["ball_"], phosphor_
    try:
        return f()
    finally:
        g["ball_"] = keep


def second_ball():
    """The VGA's phosphor: a ball chunk of its own, its colours behind it ->
    (bytes, where those are)."""
    b = _as_phosphor(lambda: _BALL_CHUNK("vga"))
    b += bytes(len(b) & 1)
    return b + ball_programs(phosphor_(), len(b), embers), len(b)


def ball_():
    if not _BALL:
        import base64
        d = json.loads((DIR / "ball/out2/k640-ball-bit.json").read_text())
        _BALL.update(d, blob=lambda b: F.os88lz.lz4_decompress(base64.b64decode(b["z"]), b["n"], tail=False))
    return _BALL


def ball_pixels(card):
    """fftable.ball_pixels's answer, of the bit."""
    d = ball_()
    r = d if card == "vga" else d[card]
    w, h, bw, bh = (r.get(k, d[k]) for k in ("w", "h", "bw", "bh"))
    half = 2 if card == "herc" else 1

    def cut(b, w, h):
        b = bytes(d["blob"](b))
        return [[b[o + j * w:o + j * w + w] for j in range(h)] for o in range(0, len(b), w * h)]
    roll, blur = cut(r["frames"], w, h), cut(r["blur"], bw, bh)
    assert len(roll) == A["FFB_NROLL"] and len(blur) == A["FFB_NBLUR"]
    return roll, blur, (w // 2 // half, h // 2), [(x // half, y) for x, y in r.get("bhot", d["bhot"])]


def ball_chunk(card, changes=True):
    """fftable.ball_chunk's, with the flippers' changes behind the VGA's (its
    pose store is video memory: nothing is read there)."""
    b = _BALL_CHUNK(card)
    b += bytes(len(b) & 1)
    if card != "vga" or not changes:
        return b
    lists, n = change_table(card)
    pair = len(b), NFLIP * NPOSE * NPOSE, n
    b += lists
    b += loose_chunk(card, len(b))[0]
    b += bytes(len(b) & 1)
    b = bytearray(b)
    struct.pack_into("<HHH", b, A["FFBV_PAIR"], *pair)
    struct.pack_into("<HH", b, A["FFBV_AREA"] + 4, *_BUILD["loose_area"])
    b = bytes(b)
    _BUILD["pal_at"] = len(b)
    return b + pal_block(len(b))


# --------------------------------------------------------------------------
# the colours: ffvpal.inc's block, and a real CGA's registers
# --------------------------------------------------------------------------
VIDEO = ("mono", "cga", "ega", "vga")
LOOKS = VIDEO + ("turbo", "boot") + tuple("saver-" + v for v in VIDEO) + ("parity",)
RUN_ORDER = ("packet", "rippleA", "rippleB", "sound", "disk", "mem", "wind", "chase", "core", "city", "fan", "ribbon",
             "charge")
LAMP_ORDER = ("chips", "mem640", "launch", "load", "want", "cards", "bay", "parts", "op", "extra", "heat", "drive", "prog",
              "boot", "switch", "turbo", "anykey", "save", "speaker")
CARD_NO = dict(VIDEO=0, SOUND=1, MEMORY=2, DISK=3, TURBO=4)
SAVER_KEEP = 0.35                                 # kpage.js dark(): in the saver a lamp shows so much of itself
_BUILD = {}


def build_json():
    if not _BUILD:
        _BUILD.update(json.loads((OUT / "k640-build.json").read_text()))
    return _BUILD


def remap(p, video):
    """kpage.js remap(): colours as a lesser card shows them, k640.json's own rule."""
    rule = [s for s in picture()[2]["scenes"] if s["id"] == video][0].get("remap")
    if not rule:
        return bytes(p)
    out, (how, c) = bytearray(), rule
    for i in range(0, len(p), 3):
        r, g, b = p[i:i + 3]
        if how == "lum":
            k = min(len(c) - 1, int(((0.3 * r + 0.59 * g + 0.11 * b) / 255) ** 0.8 * len(c)))
        else:
            k = min(range(len(c)), key=lambda j: 0.3 * (r - c[j][0]) ** 2 + 0.59 * (g - c[j][1]) ** 2 + 0.11 * (b - c[j][2]) ** 2)
        out += bytes(c[k])
    return bytes(out)


def look_colours(look):
    """One look as 8-bit colours: art, the displays' sixteen, {run: (ms, frames)},
    {run: asleep}, the lamps lit, the lamps dark, whether halves are shown, and
    the row of the ball's colours."""
    import base64
    b, rec, hx = build_json(), picture()[2], bytes.fromhex
    pal = base64.b64decode(rec["pal"])
    if look in VIDEO or look in ("turbo", "boot"):
        v = look if look in VIDEO else "vga"
        runs = {n: (r["after"][look]["ms"], [hx(f) for f in r["after"][look]["frames"]]) for n, r in b["runs"].items()}
        asleep = {n: hx(r["before"][v]) if r["before"] else None for n, r in b["runs"].items()}
        on = b"".join(hx(b["lamps"][n][v]["on"]) for n in LAMP_ORDER)
        off = b"".join(hx(b["lamps"][n][v]["off"]) for n in LAMP_ORDER)
        return hx(b["art"][look]), remap(pal[240:288], v), runs, asleep, on, off, v in ("mono", "vga"), VIDEO.index(v)
    # the scenes that are a picture of their own: every run stands, a lamp's dark is the scene's
    scene, v = look.split("-") if "-" in look else (look, "mono")
    sc = [s for s in rec["scenes"] if s["id"] == scene][0]
    part = lambda n: remap(base64.b64decode(sc["runs"][n]["frames"][0]), v)           # noqa: E731
    runs = {n: (1000, [part(n)]) for n in RUN_ORDER}
    asleep = {n: runs[n][1][0] for n in runs}
    if scene == "saver":                           # (in it a run is awake while it is touched: the VIDEO card's own; FLIPPER-SPEC 104)
        runs = {n: (r["after"][v]["ms"], [hx(f) for f in r["after"][v]["frames"]]) for n, r in b["runs"].items()}
    if scene == "saver":                           # (its own program's light blinks in it: a lamp's dark is its dimmest frame)
        dim = lambda n: remap(bytes(map(min, *(base64.b64decode(f) for f in 2 * sc["runs"][n]["frames"]))), v)      # noqa: E731
    else:
        dim = part
    off = b"".join(dim(n) for n in LAMP_ORDER)
    lit = b"".join(hx(b["lamps"][n][v]["on"]) for n in LAMP_ORDER)
    keep = 1.0 if scene == "saver" else 0.0
    on = bytes(round(o + (w - o) * keep) for o, w in zip(off, lit))
    return (remap(base64.b64decode(sc["art"]), v), remap(pal[240:288], v), runs, asleep, on, off,
            v in ("mono", "vga"), VIDEO.index(v))


def ball_programs(d, base, heats=None):
    """A ball's colours as ffvpal.inc's BP_* reads them, to lie at `base`: 4
    heats x VIDEO's four; the bit has one heat."""
    import base64
    six = lambda f: bytes(v >> 2 for v in f)                      # noqa: E731
    head, tail, seen = bytearray(4 * 4 * 8), bytearray(), {}

    def put(frames):
        c = b"".join(map(six, frames))
        if c not in seen:
            seen[c] = base + len(head) + len(tail)
            tail.extend(c)
        return seen[c]
    for h in range(4):
        for i, v in enumerate(VIDEO):
            s = d["glow"]["states"][v]
            fr = {k: [base64.b64decode(f) for f in s[k]["frames"]] for k in ("idle", "flare")}
            n_idle = len(fr["idle"])
            idle, flare = heats(h, v, fr) if heats else (fr["idle"], fr["flare"])
            ticks = lambda ms: max(1, round(ms * 70 / 1000))      # noqa: E731
            if len(idle) == 1:
                t = 250
            else:
                t = max(1, round(ticks(s["idle"]["ms"]) * n_idle / len(idle) / (1 + h / 3)))
            struct.pack_into("<HHBBBB", head, (h * 4 + i) * 8, put(idle), put(flare), len(idle), len(flare),
                             t, ticks(s["flare"]["ms"]))
    return bytes(head + tail)


def pal_block(base):
    """ffvpal.inc's block, to lie at `base` in the ball's chunk."""
    six = lambda f: bytes(v >> 2 for v in f)                      # noqa: E731
    ticks = lambda ms: max(1, min(255, round(ms * 70 / 1000)))    # noqa: E731
    head, tail, seen = bytearray(6 + 14 * len(LOOKS)), bytearray(), {}

    def put(c):
        if c not in seen:
            seen[c] = base + len(head) + len(tail)
            tail.extend(c)
        return seen[c]
    runs_n = {n: build_json()["runs"][n]["n"] for n in RUN_ORDER}
    assert [build_json()["runs"][n]["start"] for n in RUN_ORDER] == sorted(r["start"] for r in build_json()["runs"].values())
    assert build_json()["lamps"]["chips"]["start"] == CHIP0 and sum(build_json()["lamps"][n]["n"] for n in LAMP_ORDER) == 98
    for i, look in enumerate(LOOKS):
        art, led, runs, asleep, on, off, smooth, row = look_colours(look)
        t = bytearray()
        for n in RUN_ORDER:
            ms, fr = runs[n]
            fr, k = [six(f) for f in fr], 3 * runs_n[n]
            assert all(len(f) == k for f in fr) and len(fr) < 128
            if len(fr) == runs_n[n] and all(f == fr[0][k - 3 * j:] + fr[0][:k - 3 * j] for j, f in enumerate(fr)) and len(fr) > 1:
                t += struct.pack("<HBB", put(fr[0] * 2), len(fr) | 0x80, ticks(ms))
            else:
                t += struct.pack("<HBB", put(b"".join(fr)), len(fr), ticks(ms))
        before = b"".join(six(asleep[n] or bytes(3 * runs_n[n])) for n in RUN_ORDER)
        struct.pack_into("<HHHHHHBB", head, 6 + 14 * i, put(six(art)), put(six(led)), put(bytes(t)), put(before),
                         put(six(on)), put(six(off)), int(smooth), row)
    tail += bytes(len(tail) & 1)                   # the module's own: the lamps' colours, the second ball's (FFV_PST)
    room = base + len(head) + len(tail)
    tail += bytes(3 * 98 + 48)
    p = base + len(head) + len(tail)
    struct.pack_into("<HHH", head, 0, p, second_ball()[1], room)
    return bytes(head + tail) + ball_programs(ball_(), p)


def wakes():
    """What the engine reads of the runs: (card, level) each, a level of 0 for
    one that is always awake."""
    out = b""
    for n in RUN_ORDER:
        w = build_json()["runs"][n]["wakes"]
        out += bytes([CARD_NO[w["card"]], w["level"]]) if w else b"\0\0"
    return out


# KPROPS.md, "The CGA's colours are two registers": 3D8h, 3D9h
CGA_SETS = dict(mono=(0x1E, 0x0F), cga=(0x2A, 0x30), ega=(0x2A, 0x10), vga=(0x2E, 0x30), turbo=(0x2E, 0x30),
                boot=(0x2E, 0x31), parity=(0x1E, 0x07))


def cga_sets():
    out = b""
    for look in LOOKS:
        if look.startswith("saver"):              # (the set's dark half: less 10h; black and white, grey ink)
            a, b = CGA_SETS[look.split("-")[1]]
            out += bytes([a, b & ~0x10 if a != 0x1E else 0x07])
        else:
            out += bytes(CGA_SETS[look])
    return out


def ball_palette():
    return bytes(v >> 2 for c in ball_()["pals"]["mono"] for v in c)


class _Poles:
    """(what fftable.pole_map asks of the ball: its frames' poles)"""
    @property
    def poles(self):
        import numpy as np
        return np.array(ball_()["poles"])


# --------------------------------------------------------------------------
# what it says and plays, for now
# --------------------------------------------------------------------------
def _page_order():
    out = []
    for line in (ROOT / "apps/flipper/ffk640a.inc").read_text().splitlines():
        m = re.match(r"^\s+FFWP\s+([\w, ]+)$", line)
        if m:
            out += m.group(1).lower().replace(" ", "").split(",")
    return out


PAGE_ORDER = _page_order()                         # FFWP_*: the pages by number
PAGE_VALUES = {k[5:]: v for k, v in A.items() if k.startswith("FFWV_")}
PAGE_WIDEST = dict(SCORE=9, HIGH=9, TOTAL=9, POINTS=9, BALL=1, BALLS=1, KB=4, SECS=2, LEFT=2, NEXT=1, MULT=1, N=1,
                   CARD=6, PROGRAM=9, OP=3, S=1, VWORD=16, LITWORD=10, ENOUGH=14)
PAGE_WIDEST["memory", "KB"] = 3                     # (a thousand is BOOT's alone)


def pages_blob():
    """The displays' pages (k640/clips/kscenes.json; tools/ffpages.py)."""
    import ffpages

    def words(page, e):                            # what depends on more than the page
        if page.startswith("video") and e["y"] == 11:
            return "{VWORD}"
        return {("bug", 17): "{LITWORD}", ("high", 19): "{ENOUGH}"}.get((page, e["y"]))

    return ffpages.pack(json.loads((DIR / "clips/kscenes.json").read_text()), PAGE_ORDER, PAGE_VALUES, PAGE_WIDEST,
                        constant=("VWORD",), rename=words)


CLIPS = ["post", "signal", "video", "disk", "halt", "memfull", "parity", "boot", "gameover"]      # FFKC_* less one


def clip_blob(card=None):
    import ffdmd
    blob, clips = ffdmd.build([DIR / "clips" / (n + ".json") for n in CLIPS], quiet=True)
    assert all(m["fps"] == 12 for m, _, _ in clips)
    assert all(A["FFKC_" + n.upper()] == i + 1 for i, n in enumerate(CLIPS))
    assert struct.unpack_from("<H", blob, 4)[0] == len(blob)
    return blob + pages_blob()                     # (ffpages.inc finds them by the clips' own length)


def text_chunk():
    """FFC_SCENES #0: no lines of words - its displays are pages of its own."""
    return bytes(A["FFW_SIZE"])


# FOR NOW: an effect of Event Horizon's bank for each event that has a cousin
# there. The table's own bank and song are in k640/music
def kmusic_():
    """k640/music/kmusic.py: the bank, the songs, the map, and its packer. (Importing it
    puts its sequencer in tools/ffmusic.py's place: nothing here plays one.)"""
    if "music" not in _SIM:
        spec = importlib.util.spec_from_file_location("kmusic", DIR / "music" / "kmusic.py")
        _SIM["music"] = m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    return _SIM["music"]


# the engine's own effects, then this table's (ffk640a.inc's FFKE_*), by sfx.map's names
OWNFX = ("KEY_LEFT", "KEY_RIGHT", "KEY_UP", "FIRST_LAUNCH", "BUS_STEP", "BUG_STEP", "HEAD_STEP", "DISK_SPIN", "BONUS_TICK")


def sound():
    """What fftable.sound() returns, of k640/music: its bank and every song of it behind the
    first collision map, each on a paragraph; the events' effects and stings (FLIPPER-SPEC 88)."""
    k = kmusic_()
    bank, songs, snd, parts = k.load()
    if [s.id for s in songs] != k.SONGS or len(songs) > A["FFU_MAXSONG"]:
        raise SystemExit("ffk640: kmusic.py's manifest has songs that are not there, or too many")
    for n, song in dict(MAIN="turnkey", PROG="kdebug", BOOT="kboot", CARD="scard", ATTRACT="kattract").items():
        if A["FFKM_" + n] != k.SONGS.index(song):
            raise SystemExit("ffk640: FFKM_%s is not %s's number" % (n, song))
    base, room = A["FFT_MAPB"], 0xF000 - A["FFT_MAPB"]
    rider, where = bytearray(), []
    for blob in [snd] + [parts[n] for n in k.SONGS]:
        rider += bytes(-len(rider) % 16)
        where.append(((base + len(rider)) // 16, (len(blob) + 15) // 16))
        rider += blob
    if len(rider) > room:
        raise SystemExit("ffk640: the music is %d bytes; there is room for %d behind the first map" % (len(rider), room))
    last, fxn = A["FFEV_LAST"], list(bank.sfx)
    evm, sfx, own = bytearray(b"\xff\xff" * (last + 1)), bytearray(b"\xff\x00" * (last + 1)), {}
    for name, no, fx, fam, prio, music in k.load_map(bank):
        pair = bytes([fxn.index(fx), fam | (prio or bank.sfx[fx].prio)]) if fx else b"\xff\x00"
        if no is None:
            own[name] = pair
            continue
        sfx[2 * no:2 * no + 2] = pair
        if fam:                                    # (a family is one priority: but PC's top, ffk_sfx's)
            n = 1
            while re.sub(r"\d+$", "", fxn[fxn.index(fx) + n]) == fx[:-1]:
                n += 1
            other = [i for i in range(n) if bank.sfx[fxn[fxn.index(fx) + i]].prio != bank.sfx[fx].prio]
            if other != ([4] if name == "PC" else []):
                raise SystemExit("ffk640: %s's effects are not of one priority: %s" % (name, other))
        for w in music.split(","):
            if w.startswith("sting=") and name != "CARD":     # (a card's: not SOUND's, ffk640w.inc)
                evm[2 * no] = k.SONGS.index(w[6:])
    assert set(own) == set(OWNFX)
    sfx += b"".join(own[n] for n in OWNFX)
    mus = struct.pack("<HHHHHHHH", *where[0], len(songs), A["FFKM_MAIN"], A["FFU_SONG"] + 4 * len(songs),
                      A["FFKM_PROG"], A["FFKM_ATTRACT"], 0)
    mus += b"".join(struct.pack("<HH", *w) for w in where[1:]) + bytes(evm)
    return bytes(rider), mus, bytes(sfx), []


def attract_chunk():
    """FFC_ATTRACT (k640/kshow.py: its lamps' groups; its pages are pages like the others)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("kshow", DIR / "kshow.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.CHIP == 64 and len(m.groups()) <= A["FFA_MAXG"]
    return m.chunk()


def load_khelp():
    import importlib.util
    spec = importlib.util.spec_from_file_location("khelp", DIR / "khelp.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def help_words():
    """The help pages (k640/khelp.py: its words, FLIPPER-SPEC 66.8)."""
    return load_khelp().chunk()


def shots():
    """The desktop window's pictures: ffshart's cuts, of this table."""
    import ffshart
    from PIL import Image
    im = Image.fromarray(picture()[1][layers()["vga"][0]])
    keep = ffshart._source, ffshart.PIC
    full, hole = (8, 40, 192, 264), (8, 40, 184, 216)             # (the same sizes: the window's faces)
    try:
        ffshart._source = lambda variant: im
        ffshart.PIC = {c: (full if p[0] == ffshart.CUT_FULL else hole, p[1], p[2]) for c, p in keep[1].items()}
        return ffshart.shots()
    finally:
        ffshart._source, ffshart.PIC = keep


_BALL_CHUNK = F.ball_chunk


def describe():
    """This table into fftable: from here fftable.build() is 640K's."""
    F.use(A=A, TABLE=dict(name=b"640K", code="ffk640"), NEEDKB=dict(vga=302, cga=284, herc=376), DISPLAYS=DISPLAYS, CYCLES=[], with_changes=lambda c: c,
          simmods=simmods, sim=sim, model_check=model_check, konst_chunk=konst_chunk, props_chunk=props_chunk,
          coll_chunks=coll_chunks, art=art, sprites=sprites, vga_side_rows=vga_side_rows, flip_store=flip_store,
          flip_chunk=flip_chunk, cover_bits=cover_bits, text_chunk=text_chunk, sound=sound, shots=shots,
          clip_blob=clip_blob, attract_chunk=attract_chunk, help_words=help_words,
          ball_pixels=ball_pixels, ball_chunk=ball_chunk, ball_palette=ball_palette, _ball=lambda: (None, _Poles()),
          POLE0=tuple(ball_()["start"]), flip_store6=flip_store6,
          pose_boxes=pose_boxes, pose_boxes6=pose_boxes6, second_ball=lambda: second_ball()[0], keep_whole=keep_whole)
    return F


if __name__ == "__main__":
    describe()
    F.main()
