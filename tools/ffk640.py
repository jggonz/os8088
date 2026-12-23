#!/usr/bin/env python3
"""Build 640K's table file, K640.FFT (docs/FLIPPER-SPEC.md 71).

    python3 tools/ffk640.py -o build/K640.FFT [--report]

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
DISPLAYS = [(176, 54), (96, 412)]                 # the two glass displays (klayout.py)
NPOSE = F.NPOSE
_PIC, _ART = {}, {}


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


def posed(card, ground, rid, pose, place=(0, 0)):
    """A copy of the card's picture with prop `rid` in `pose` at a place."""
    import numpy as np
    r = picture()[3][rid]
    x, y, w, h = r["strip"][card][pose]
    cut = np.array(_open("props/%s-%s.png" % (rid, card)))[y:y + h, x:x + w]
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


def rects_of(u, most, cost):
    """fftable's change_rects at another price: (a rectangle, a row, a byte)."""
    keep, F.RECT_COST = F.RECT_COST, cost
    try:
        return F.change_rects(u, most)
    finally:
        F.RECT_COST = keep


KEEP = (1, 0, 1)                                  # a band is kept: its bytes are the price
DRAW = (330, 33, 17)                              # a change is drawn: CPU clocks (ffband.inc ffv_bchg)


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
                    for p0, p1, q0, q1 in rects_of(part, 3, DRAW):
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
    """The flippers' changes() as the modules read them (ffabi.inc FFBK_PAIR,
    FFBC_*): the words by sprite, pose showing, pose wanted, then the lists."""
    fl, at, recs = sprites(card)[:NFLIP], 0, bytearray()
    words = bytearray(2 * NFLIP * NPOSE * NPOSE)
    for i, f in enumerate(fl):
        for (a, b), rects in changes(card, f).items():
            assert 0 < len(rects) < 32
            struct.pack_into("<H", words, 2 * ((i * NPOSE + a) * NPOSE + b), len(words) + len(recs))
            recs += bytes([len(rects)])
            for x, y, w, h, src, stride in rects:
                recs += struct.pack("<HHBBB", at + src, (f["y"] + y) * 80 + f["x"] + x, w, h, stride)
        at += sum(len(row) // PERB[card] for p in kept(card, f) for row in p)
    return bytes(words + recs)


def kept(card, f):
    """The pictures the store keeps of a sprite, each a list of rows: a
    flipper's clean box and its poses' bands; any other's boxes."""
    per = PERB[card]
    if "bands" not in f:
        return f["data"]
    return [f["ground"]] + [[row[x0 * per:x1 * per] for row in box[y0:y1]]
                            for box, rects in zip(f["data"], f["bands"]) for y0, y1, x0, x1 in rects]


def flip_store(card):
    """Every sprite's kept() pictures, one after another: on the VGA as rows of
    320 pixels, on the others packed."""
    pics = [p for f in sprites(card) if "lamp" not in f for p in kept(card, f)]
    if card != "vga":
        return b"".join(F.pack_rows(p, 2 if card == "cga" else 1) for p in pics)
    flat = b"".join(row for p in pics for row in p)
    flat += bytes(-len(flat) % 320)
    return [flat[i:i + 320] for i in range(0, len(flat), 320)]


_SPR = {}


def sprites(card):
    """Every sprite of a card: the left, right, upper and middle flipper, then
    the 24 chips."""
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
    _SPR[card] = out
    return out


def flip_chunk(card, store):
    """FFC_FLIP (FLIPPER-SPEC 13, 16, 80)."""
    fl = sprites(card)
    n, per = len(fl), PERB[card]
    b, at = bytearray(A["FFJ_FLIP"] + n * A["FFJF_SIZE"]), 0
    for i, f in enumerate(fl):
        rec = A["FFJ_FLIP"] + i * A["FFJF_SIZE"]
        if "lamp" in f:
            core, halo, cols = f["lamp"]
            struct.pack_into("<HHHHHH", b, rec, core, halo, 0, len(cols), len(b), 0)
            b += b"".join(cols)
            continue
        struct.pack_into("<HHHHHH", b, rec, f["x"], f["y"], f["w"], f["h"], at, len(b))
        for a0, a1 in f["rows"]:
            assert 0 <= a0 < a1 <= f["h"] <= 255
            b += bytes([a0, a1])
        if "bands" in f:
            assert i < NFLIP and f["w"] < 256
            at += f["w"] * f["h"]
            for rects in f["bands"]:
                e = bytearray(A["FFBD_SIZE"])
                e[A["FFBD_N"]] = len(rects)
                for j, (y0, y1, x0, x1) in enumerate(rects):
                    struct.pack_into("<BBBBH", e, A["FFBD_B"] + j * A["FFBB_SIZE"], x0, y0, x1 - x0, y1 - y0, at)
                    at += (x1 - x0) * (y1 - y0)
                b += e
        else:
            at += len(f["data"]) * f["w"] * f["h"]
    assert at == sum(len(row) // per for f in fl if "lamp" not in f for p in kept(card, f) for row in p)
    b += bytes(len(b) & 1)
    struct.pack_into("<HHHHH", b, 0, NPOSE, store, n, len(b), max(1, round(F.RATES[card] / 6)))
    struct.pack_into("<H", b, A["FFJ_FLS"], len(b))
    b += struct.pack("<HH", NFLIP, len(ball_chunk(card, False)) if card == "vga" else 0)
    struct.pack_into("<H", b, 6, len(b))
    box = lambda f: "lamp" not in f                               # noqa: E731
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if box(fl[i]) and box(fl[j])
             and fl[i]["x"] < fl[j]["x"] + fl[j]["w"] and fl[j]["x"] < fl[i]["x"] + fl[i]["w"]
             and fl[i]["y"] < fl[j]["y"] + fl[j]["h"] and fl[j]["y"] < fl[i]["y"] + fl[i]["h"]]
    meets = {i for p in pairs for i in p}
    for i, f in enumerate(fl):
        b += bytes([A["FFJK_" + f["drv"][0]], f["drv"][1] if len(f["drv"]) > 1 else 0, 0, 0,
                    A["FFJC_" + f["cls"]], int(i in meets)])
    struct.pack_into("<H", b, A["FFJ_PAIR"], len(b))
    b += bytes([len(pairs)]) + bytes(v for p in pairs for v in p) + b"\0\0"   # (no flipper's rectangles)
    assert len(b) <= A["FFJ_BYTESV" if card == "vga" else "FFJ_BYTES"], "FFC_FLIP is %d bytes" % len(b)
    return bytes(b)


def cover_bits(card):
    return None                                   # (nothing here stands over the ball)


# The free runs the VGA module turns, first come first kept: eight cycles, 64
# colours. The four that always run; then as many of those a card wakes as
# there is room for, FOR NOW all awake (FLIPPER-SPEC 78)
RUNS = ("packet", "core", "fan", "ribbon", "rippleA", "rippleB", "wind", "sound")


def cycles():
    """RUNS as the module's cycles: (base, length, turn, period in frames).
    Each must be ONE TURNING PATTERN."""
    import base64
    runs = {r["name"]: r for r in picture()[2]["runs"]}
    out = []
    for name in RUNS:
        r = runs[name]
        fr, n = [base64.b64decode(v) for v in r["frames"]], r["n"]

        def turns(k):
            return all(fr[i] == fr[0][-3 * k * i % (3 * n):] + fr[0][:-3 * k * i % (3 * n)] for i in range(n))
        if len(fr) != n or not (turns(1) or turns(-1)):
            raise SystemExit("ffk640: the run %s is not one pattern turning" % name)
        out.append((r["start"], n, 1 if turns(1) else 0xFF, max(1, round(r["ms"] * 35 / 1000))))
    assert len(out) <= 8 and sum(c[1] for c in out) <= 64
    return out


# --------------------------------------------------------------------------
# the ball: the bit
# --------------------------------------------------------------------------
_BALL = {}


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
    return b + change_table(card) if card == "vga" and changes else b


def ball_palette():
    return bytes(v >> 2 for c in ball_()["pals"]["vga"] for v in c)


class _Poles:
    """(what fftable.pole_map asks of the ball: its frames' poles)"""
    @property
    def poles(self):
        import numpy as np
        return np.array(ball_()["poles"])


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
    im = Image.fromarray(picture()[1][layers()["vga"][0]])
    keep = ffshart._source, ffshart.PIC
    full, hole = (8, 40, 192, 264), (8, 40, 184, 216)             # (the same sizes: the window's faces)
    try:
        ffshart._source = lambda variant: im
        ffshart.PIC = {c: (full if p[0] == ffshart.CUT_FULL else hole, p[1], p[2]) for c, p in keep[1].items()}
        return ffshart.shots()
    finally:
        ffshart._source, ffshart.PIC = keep


_EH_SOUND, _BALL_CHUNK = F.sound, F.ball_chunk
F_EV = {n: F.A["FFEV_" + n] for n in F.A["FFEV_ORDER"]}
F_EV["last"] = F.A["FFEV_LAST"]


def describe():
    """This table into fftable: from here fftable.build() is 640K's."""
    F.use(A=A, TABLE=dict(name=b"640K", engine=A["FFENG_K640"]), DISPLAYS=DISPLAYS, CYCLES=cycles(),
          simmods=simmods, sim=sim, model_check=model_check, konst_chunk=konst_chunk, props_chunk=props_chunk,
          coll_chunks=coll_chunks, art=art, sprites=sprites, vga_side=dict, flip_store=flip_store,
          flip_chunk=flip_chunk, cover_bits=cover_bits, text_chunk=text_chunk, sound=sound, shots=shots,
          clip_blob=lambda card=None: None, attract_chunk=lambda: None,
          ball_pixels=ball_pixels, ball_chunk=ball_chunk, ball_palette=ball_palette, _ball=lambda: (None, _Poles()),
          POLE0=tuple(ball_()["start"]))
    return F


if __name__ == "__main__":
    describe()
    F.main()
