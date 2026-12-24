#!/usr/bin/env python3
"""Build ESCAPEMENT's table file, ESCAPE.FFT (docs/FLIPPER-SPEC.md 110 to 113).

    python3 tools/ffesc.py -o build/ESCAPE.FFT [--report]

ESCAPEMENT's DESCRIPTION for tools/fftable.py, which builds the file, on
tools/ffk640.py's terms: every name here that fftable.py has too stands in its
place (fftable.use). The bands a flipper is kept in are ffk640.py's own routines.

Where each thing comes from (under docs/plans/floppy-flipper/):
  the VGA's plate   clockwork/tower/out/escapement.json: its index picture, its
                    palette and its runs, the flippers' poses, what is overhead
  the small cards'  esc/out/esc-cga-plate.png and esc-herc-plate.png when they are
                    there (esc/ecards.py); a reduction of the VGA's until then
  the ball          esc/ball/out/ (BALL below; esc/ball/EBALLS.md)
  the model         esc/esim.py build_constants(rate, table), esc/escapement.table.*
  the displays, the clips, the sound, attract, the help pages: tools/ffescshow.py
"""
import base64
import importlib.util
import json
import os
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fftable as F                                # noqa: E402
import ffk640 as K                                 # noqa: E402  (a flipper's bands)
import ffescshow as SHOW                           # noqa: E402  (what it says, plays and shows alone)

DIR = F.PLAN / "esc"
TOWER = F.PLAN / "clockwork/tower"
A = F.abi("ffesca.inc")
CARDS = F.CARDS
LINES, HROWS = 640, 1000                           # its lines, and the Hercules's
TOP1, LOW0 = 200, 424                              # the ends: `top` above the one, `low` from the other
NFLIP, NPOSE = 4, dict(vga=5, cga=6, herc=6)       # (a flipper's poses, as each card's art has them)
FLIPS = ("left", "right", "top", "claw")           # in the model's order everywhere: sprites, its records
DISPLAYS = [(8, 8), (104, 440)]
BALL = "esc-ball-earthshine.json"                  # (the owner, 2026-12-23: "its a bit clearer in a fast roll")
_P, _SPR = {}, {}


def art_():
    """The art's record, unpacked: idx (640 x 320), pal (256 x 3, 8 bits), low (the low
    end's 16 of art), over (what stands above the floor), runs, flips."""
    if not _P:
        import numpy as np
        d = json.loads((TOWER / "out/escapement.json").read_text())
        b = base64.b64decode
        assert (d["w"], d["h"]) == (320, LINES)
        over = np.unpackbits(np.frombuffer(b(d["over"]), np.uint8)).reshape(LINES, 320).astype(bool)
        runs = []
        for r in d["runs"]:
            fr = [b(f) for f in r["frames"]]
            assert all(len(f) == 3 * r["n"] for f in fr)
            runs.append(dict(r, frames=fr, kind=d["kinds"][r["name"]], **{k + "_": b(r[k]) for k in ("on", "off") if k in r}))
        _P.update(idx=np.frombuffer(zlib.decompress(b(d["idx"])), np.uint8).reshape(LINES, 320).copy(),
                  pal=np.frombuffer(b(d["pal"]), np.uint8).reshape(256, 3).copy(), low=b(d["low_art"]), over=over, runs=runs,
                  looks={q["id"]: q for q in d["scenes"]},
                  strike=[b(f) for f in next(q for q in d["events"] if q["id"] == "strike")["runs"]["rings"]["frames"]],
                  path=d["path"], plunger=d["props"][0], flips={q["key"]: [(p["x"], p["y"], np.frombuffer(b(p["px"]), np.uint8).reshape(p["h"], p["w"]))
                                                    for p in q["poses"]] for q in d["flippers"]})
        i = _P["idx"]
        for x, y in DISPLAYS:                      # (the preview's words are painted in the glass: dark dots)
            i[y:y + 48, x:x + 128] = 80
        assert not ((i[TOP1:LOW0] >= 192) | ((i[TOP1:LOW0] >= 48) & (i[TOP1:LOW0] < 64))).any(), \
            "an end's colours are used between the ends"
        assert not ((i >= 64) & (i < 80)).any(), "the ball's colours are used by the plate"
    return _P


def posed(name, k):
    """The VGA's picture with one flipper in pose k, under what is overhead."""
    a = art_()
    x, y, px = a["flips"][name][k]
    out = a["idx"].copy()
    win = out[y:y + px.shape[0], x:x + px.shape[1]]
    m = (px != 0) & ~a["over"][y:y + px.shape[0], x:x + px.shape[1]]
    win[m] = px[m]
    return out


def card_picture(card, name):
    """One of the small cards' own pictures (esc/ecards.py, CARDS.md)."""
    import numpy as np
    from PIL import Image
    im = Image.open(DIR / "out" / name)
    assert im.mode == "P", name
    return np.array(im)


def prop_(rid):
    return _P.setdefault("props", {p["id"]: p for p in json.loads((DIR / "out/esc-props.json").read_text())["props"]})[rid]


def card_prop(card, plate, rid, pose, place=(0, 0)):
    """A small card's plate with a prop in a pose, from its strip (esc/eprops.py)."""
    r = prop_(rid)
    x, y, w, h = r["strip"][card][pose]
    strip = _P.setdefault(("strip", rid, card), None)
    if strip is None:
        strip = _P[("strip", rid, card)] = card_picture(card, "props/%s-%s.png" % (rid, card))
    s = 2 if card == "herc" else 1
    x0, y0 = (r["box"][0] + place[0]) * s, int((r["box"][1] + place[1]) * (1.56 if card == "herc" else 1) + 1e-6)
    out = plate.copy()
    out[y0:y0 + h, x0:x0 + w] = strip[y:y + h, x:x + w]
    return out


def card_posed(card, plate, name, k):
    return card_prop(card, plate, "flip_" + name, "none" if k is None else "p%d" % k)


# ffesca.inc FFZP_*'s order: (the record, which of its places)
BOXES = [("plunger", 0), ("great", 0), ("pendulum", 0), ("cup0", 0), ("cup1", 0), ("cup2", 0), ("fling0", 0), ("fling1", 0), ("points", 0), ("trapbox", 0),
         ("trapclaw", 0), ("mouse", 0), ("mouse", 1), ("mouse", 2), ("latch", 0), ("bowl", 0), ("watch", 0), ("vane", 0),
         ("spin", 0), ("owl", 0), ("cuckoo", 0), ("hour", 0), ("barrel", 0), ("arm0", 0), ("arm1", 0), ("arm2", 0)]
BOXES += [(n + str(k), 0) for n in ("lever", "dest", "wish", "song", "back") for k in range(3)] + [("job%d" % k, 0) for k in range(5)]
BOXES += [("keyl", k) for k in range(3)] + [("keyr", k) for k in range(3)]
CLASSES = {}                                      # (a prop whose class is not its record's)


def layers(card):
    """(the plate, [flipper][pose] whole pictures) of a card."""
    got = art_().setdefault("layers", {})
    if card not in got:
        if card == "vga":
            plate, posed_ = _P["idx"], posed
        else:
            plate = card_picture(card, "esc-%s-plate.png" % card)
            assert plate.shape == ((HROWS, 640) if card == "herc" else (LINES, 320))
            for n in FLIPS:
                assert (card_posed(card, plate, n, None) == plate).all(), "%s's `none` is not the %s plate" % (n, card)
            posed_ = lambda n, k: card_posed(card, plate, n, k)   # noqa: E731
        got[card] = (plate, [[posed_(n, k) for k in range(NPOSE[card])] for n in FLIPS])
    return got[card]


def art(card):
    return [bytes(r) for r in layers(card)[0]], first_palette() if card == "vga" else None


def sprites(card):
    """The four flippers: kept in bands on the VGA, whole boxes on the others; the plunger (FLIPPER-SPEC 114.8); and behind it, on
    those, every other prop and lamp of CARDS.md."""
    if card in _SPR:
        return _SPR[card]
    plate, fl = layers(card)
    box = K.banded if card == "vga" else K.boxed
    out = [dict(box(card, p, plate), drv=("FLIP", i), cls="MUST", name=FLIPS[i]) for i, p in enumerate(fl)]
    if card == "vga":
        import numpy as np
        p = art_()["plunger"]
        assert p["key"] == BOXES[0][0]
        pics = []
        for q in p["poses"]:
            pics.append(plate.copy())
            pics[-1][q["y"]:q["y"] + q["h"], q["x"]:q["x"] + q["w"]] = np.frombuffer(base64.b64decode(q["px"]), np.uint8).reshape(q["h"], q["w"])
        assert (pics[0] == plate).all(), "the plunger at rest is not the plate"
        out.append(dict(K.boxed(card, pics, plate), drv=("EVENT", 0), cls="MUST", name=p["key"]))
    if card != "vga":
        for rid, k in BOXES:
            r = prop_(rid)
            pics = [card_prop(card, plate, rid, n, (r.get("places") or [(0, 0)])[k]) for n in r["poses"]]
            for p in pics if card == "cga" and rid == "fling1" else ():
                p[:, 231] = plate[:, 231]              # (one column, and its box would write the lower display's last byte)
            assert (pics[0] == plate).all(), "%s's `%s` is not the %s plate" % (rid, r["poses"][0], card)
            out.append(dict(K.boxed(card, pics, plate), drv=("EVENT", 0), cls=CLASSES.get(rid, r["cls"]), name=rid + "." * k))
        assert len(out) == A["FFZP_N"] and [f["name"] for f in out].index("lever0") == A["FFZP_LAMP"]
    _SPR[card] = out
    return out


def kept_beside(card):
    """How many sprites' poses lie behind the regions grid (the Hercules: the flippers, the plunger and `great`)."""
    return A["FFZP_GREAT"] + 1 if card == "herc" else 0


def card_store(card):
    """A small card's poses: (the store's bytes, {sprite: where its first is}, the bytes behind the regions).
    The same pictures are there once."""
    key = ("store", card)
    if key not in _P:
        bits, out, beside, at, seen = 2 if card == "cga" else 1, bytearray(), bytearray(), {}, {}
        boxes = _P["boxes", card] = ([], [])          # (those pictures as boxes, for the file: FLIPPER-SPEC 102.3)
        for i, f in enumerate(sprites(card)):
            b = b"".join(F.pack_rows(p, bits) for p in f["data"])
            if i < kept_beside(card):
                at[i] = 80 * (LINES // 4) + len(beside)
                beside += b
                boxes[1].append((f["w"], f["h"], len(f["data"])))
                continue
            if b not in seen:
                seen[b] = len(out)
                out += b
                boxes[0].append((f["w"], f["h"], len(f["data"])))
            at[i] = seen[b]
        _P[key] = bytes(out), at, bytes(beside)
    return _P[key]


def change_table(card):
    """(ffk640.change_table, of these)"""
    at, got = 0, []
    for f in sprites(card)[:NFLIP]:
        got.append({k: [(x, y, w, h, at + src, stride, f["x"], f["y"]) for x, y, w, h, src, stride in v]
                    for k, v in K.changes(card, f).items()})
        at += sum(len(row) // K.PERB[card] for p in K.kept(card, f) for row in p)
    return F.change_lists(NFLIP, lambda i, a, b: got[i][a, b])


def flip_store(card):
    if card == "vga":
        flat = b"".join(row for f in sprites(card) for p in K.kept(card, f) for row in p)
        flat += bytes(-len(flat) % 320)
        return [flat[i:i + 320] for i in range(0, len(flat), 320)]
    return card_store(card)[0]


def flip_store6():
    return card_store("herc")[2]


def pose_boxes(card):
    card_store(card)
    return _P["boxes", card][0]


def pose_boxes6():
    card_store("herc")
    return _P["boxes", "herc"][1]


def reached():
    """Where some part of a ball on the floor can be drawn: every place its middle can come to on the map from
    where the launch lets it go, and the disc round each. (320 x 640; the cover elsewhere hides nothing.)"""
    import numpy as np
    m = np.frombuffer(esim_()[1]["data"]["map0"], np.uint8).reshape(LINES // 2, 160) == 0
    seen, todo = np.zeros_like(m), [(15, 116)]
    assert m[todo[0]]
    seen[todo[0]] = True
    while todo:
        y, x = todo.pop()
        for a, b in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= a < m.shape[0] and 0 <= b < 160 and m[a, b] and not seen[a, b]:
                seen[a, b] = True
                todo.append((a, b))
    at = np.pad(np.kron(seen, np.ones((2, 2), bool)), 12)
    out = np.zeros_like(at)
    for dy in range(-9, 10):                       # (a frame is 16 x 13 and a blurred one 20 x 16 about its middle)
        for dx in range(-11, 12):
            out |= np.roll(at, (dy, dx), (0, 1))
    return out[12:-12, 12:-12]


def cover_bits(card):
    """What stands over a ball on the floor, on this card: the art's layer (the VGA's), or the card's own
    (CARDS.md), where such a ball can be."""
    import numpy as np
    key = ("cover", card)
    if key not in _P:
        if card == "vga":
            _P[key] = art_()["over"] & reached()
        else:
            a = card_picture(card, "esc-%s-over.png" % card) != 0
            r = reached()
            if card == "herc":                     # (its lines are the world's x 1.56, and a line's either side)
                y = np.minimum(np.arange(HROWS) * 100 // 156, LINES - 1)
                r = np.repeat((r[y] | r[np.maximum(y - 1, 0)] | r[np.minimum(y + 1, LINES - 1)]), 2, axis=1)
            _P[key] = a & r
    return _P[key]


def cga_sets():
    return json.loads((DIR / "out/esc-props.json").read_text())["cga_sets"]


def vga_side_rows():
    return [bytes(320)] * F.SIDE_H                 # (nothing beside the compose buffer yet)


def flip_chunk(card, store):
    """FFC_FLIP (FLIPPER-SPEC 13, 80, 114): the flippers, and the small cards' props."""
    fl, per = sprites(card), K.PERB[card]
    b, at, rows = bytearray(A["FFJ_FLIP"] + len(fl) * A["FFJF_SIZE"]), 0, {}
    for i, f in enumerate(fl):
        r = bytes(v for q in f["rows"] for v in q)
        if "bands" in f or r not in rows:          # (the same lines: once)
            rows[r] = len(b)
            b += r
        struct.pack_into("<HHHHHH", b, A["FFJ_FLIP"] + i * A["FFJF_SIZE"], f["x"], f["y"], f["w"], f["h"],
                         at if card == "vga" else card_store(card)[1][i], rows[r])
        assert f["h"] <= (72 if card == "vga" else 255) and f["w"] < 256       # (ffvga.asm FFV_R80N)
        if "bands" not in f:
            at += len(f["data"]) * f["w"] * f["h"]
            continue
        at += f["w"] * f["h"]
        for rects in f["bands"]:
            e = bytearray(A["FFBD_SIZE"])
            e[A["FFBD_N"]] = len(rects)
            for j, (y0, y1, x0, x1) in enumerate(rects):
                struct.pack_into("<BBBBH", e, A["FFBD_B"] + j * A["FFBB_SIZE"], x0, y0, x1 - x0, y1 - y0, at)
                at += (x1 - x0) * (y1 - y0)
            b += e
    assert card != "vga" or at == sum(len(row) // per for f in fl for p in K.kept(card, f) for row in p)
    dy = art_()["plunger"]["ball_dy"] if card == "vga" else prop_(BOXES[0][0])["ball_dy"][card]
    assert len(dy) == len(fl[A["FFZP_PLUNGER"]]["data"]) == 8
    struct.pack_into("<H", b, A["FFJ_PLDY"], len(b))
    b += bytes(dy)
    b += bytes(len(b) & 1)
    struct.pack_into("<HHHHH", b, 0, NPOSE[card], store, len(fl), 0, max(1, round(F.RATES[card] / 6)))
    struct.pack_into("<H", b, A["FFJ_FLS"], len(b))
    bk = bytearray(A["FFBK_SIZE"])
    if card == "vga":
        struct.pack_into("<HH", bk, 0, NFLIP, 1)
        struct.pack_into("<H", bk, A["FFBK_PAL"], 0xFFFF)      # (ffvsplit.inc: the block is in FFL_BALL1's segment)
    else:
        struct.pack_into("<HH", bk, 0, NFLIP, 0)
        struct.pack_into("<H", bk, A["FFBK_SEG"], max(0, kept_beside(card) - NFLIP + 1))
    if card == "cga":                              # (its moods: 3D8h and 3D9h each)
        layers(card)
        struct.pack_into("<H", bk, A["FFBK_PAL"], len(b) + len(bk))
        bk += b"".join(bytes([c["mode_3D8"], c["colour_3D9"]]) for c in cga_sets())
    b += bk
    struct.pack_into("<H", b, A["FFJ_DRV"], len(b))
    meet = lambda f, g: (f["x"] < g["x"] + g["w"] and g["x"] < f["x"] + f["w"] and f["y"] < g["y"] + g["h"]    # noqa: E731
                         and g["y"] < f["y"] + f["h"])
    pairs = [(fl[i]["name"], fl[j]["name"]) for i in range(len(fl)) for j in range(i + 1, len(fl)) if meet(fl[i], fl[j])]
    assert not pairs, "boxes meet (CARDS.md says none do): %s" % pairs
    for f in fl:
        b += bytes([A["FFJK_" + f["drv"][0]], f["drv"][1], 0, 0, A["FFJC_" + f["cls"]], 0])
    struct.pack_into("<H", b, A["FFJ_PAIR"], len(b))
    b += bytes(2)
    assert len(b) <= A["FFJ_BYTES"]
    return bytes(b)


# --------------------------------------------------------------------------
# the colours (FLIPPER-SPEC 111; apps/flipper/ffvsplit.inc has the block's layout)
# --------------------------------------------------------------------------
END = {None: 0, "low": 1, "top": 2}


def six(b):
    return bytes(v >> 2 for v in b)


# THE GROUPS every entry is in, in ffabi.inc's order (FFZ_*): a run of the art's record by its name, or
# (first entry, colours, end). The lamps' (FFPL_ON's bytes), what turns by the clock, what the engine
# says the frame of (FFPL_FR's bytes)
ARTS = [(0, 16, None), (16, 16, None), (32, 16, None), (48, 16, "low"), (48, 16, "top")]
LAMPRUNS = ["levers", "dest", "wish", "songs", "back", "jobs", "keys", "cups", "jobsup"]
CYCLERUNS = ["train", "works", "chain", "vane", "barrel", "climb", "clockrim", "floor", "fling"]
STATERUNS = ["hand", "mouse0", "mouse1", "mouse2", "points", "trapbox", "trapclaw", "owl", "cuckoo", "arms", "rods", "latch", "well",
             "pendulum", "rings"]
LOOKS = ["work", "king", "green", "back", "midnight"]


def runs_by_name():
    """The picture's, by name; the jobs' ten lamps - five lower halves, five upper - as two: a group of lamps is a byte."""
    if "byname" not in _P:
        out = {r["name"]: r for r in art_()["runs"]}
        j = out["jobs"]
        assert j["n"] == 10

        def half(k):
            cut = lambda b: b[15 * k:][:15]                        # noqa: E731
            return dict(j, name="jobs" + "up" * k, start=j["start"] + 5 * k, n=5, on_=cut(j["on_"]), off_=cut(j["off_"]), frames=[cut(f) for f in j["frames"]])
        out["jobs"], out["jobsup"] = half(0), half(1)
        _P["byname"] = out
    return _P["byname"]


def look_runs(look):
    """{run: (its frames, ms)} in a look: the look's own, else the picture's."""
    r, sc = runs_by_name(), art_()["looks"][look]["runs"]
    out = {n: ([base64.b64decode(f) for f in sc[n]["frames"]], sc[n]["ms"]) if n in sc else (q["frames"], q["ms"]) for n, q in r.items()}
    if look == "work":                             # (the clock strikes: a ring of light, behind the ones that turn)
        out["rings"] = (out["rings"][0] + art_()["strike"], out["rings"][1])
    return out


def look_art(look):
    """The 80 colours of a look's art: its 64, then its sixteen of the low end."""
    a, sc = art_(), art_()["looks"][look]
    b = base64.b64decode
    return (b(sc["art"]) if sc["art"] else a["pal"][:64].tobytes()) + (b(sc["art_low"]) if sc["art_low"] else a["low"])


def ticks(ms):
    return max(1, min(255, round(ms * 70 / 1000)))


def flare():
    """The ball's colours when it is struck: (their frames, ms)."""
    f = ball_()["glow"]["states"]["vga"]["flare"]
    return [base64.b64decode(v) for v in f["frames"]], f["ms"]


def pal_block():
    """ffvsplit.inc's block (ffabi.inc FFZB_*): FFL_BALL1's segment, from its first byte."""
    r = runs_by_name()
    lamps, cycles, states = ([r[n] for n in v] for v in (LAMPRUNS, CYCLERUNS, STATERUNS))
    assert (len(ARTS), len(lamps), len(cycles), len(states), len(LOOKS)) == tuple(
        A["FFZ_" + n] for n in ("NART", "NLG", "NCYC", "NST", "NLOOK"))
    assert [q["kind"] for q in lamps + cycles + states] == ["lamp"] * len(lamps) + ["cycle"] * len(cycles) + ["cycle" if q["name"] in ("pendulum", "rings")
                                                                                                           else "state" for q in states]
    assert {q["name"] for q in lamps + cycles + states} == set(r) and sum(q["n"] for q in lamps) == A["FFZ_NLAMP"]
    room = A["FFZB_LOOK0"] + A["FFZ_NLOOK"] * A["FFZ_NG"] * A["FFZL_SIZE"]
    base = room + 3 * (80 + A["FFZ_NLAMP"])
    base += base & 1
    tail, seen = bytearray(), {}

    def put(b):
        b = six(b)
        if b not in seen:
            at = tail.find(b)                      # (frames that lie in others' already)
            seen[b] = base + (at if at >= 0 else len(tail))
            if at < 0:
                tail.extend(b)
        return seen[b]
    groups = [(s, n, END[z], 1) for s, n, z in ARTS] + [(64, 16, 0, 1)]
    groups += [(q["start"], q["n"], END[q["zone"]], len(q["frames"]) if q["kind"] != "lamp" else 1) for q in lamps + cycles + states]
    assert len(groups) == A["FFZ_NG"] and all(n <= 24 and f < 128 for _, n, _, f in groups)
    assert all(A["FFZV_" + n.upper()] == len(r[n]["frames"]) and CYCLERUNS.index(n) == k for n, k in (("train", 0), ("works", 1), ("barrel", 4), ("clockrim", 6), ("floor", 7))), \
        "a run that marches (ffescv.inc ffz_mrun) has other frames, or another place"
    for z in ("low", "top"):                       # an end's groups are its bank, every entry once
        own = sorted(e for s, n, end, _ in groups if end == END[z] for e in range(s, s + n))
        assert own == [*range(48, 64), *range(192, 256)], "the end %s does not say what every entry of its bank is" % z
    head = bytearray(base)
    fl, ms = flare()
    six16 = ball_palette()
    struct.pack_into("<HHHHHBB", head, 0, room, put(b"".join(q["on_"] for q in lamps)), put(b"".join(q["off_"] for q in lamps)),
                     put(bytes(v << 2 for v in six16)), put(b"".join(fl)), len(fl), ticks(ms))
    for i, g in enumerate(groups):
        struct.pack_into("<BBBB", head, A["FFZB_GRP"] + i * A["FFZU_SIZE"], *g)
    for k, look in enumerate(LOOKS):
        art80, lr = look_art(look), look_runs(look)
        at = A["FFZB_LOOK0"] + k * A["FFZ_NG"] * A["FFZL_SIZE"]
        recs = [(put(art80[o:o + 48]), 0) for o in (0, 48, 96, 192, 144)] + [(put(bytes(v << 2 for v in six16)), 0)]
        o = room + 240
        for q in lamps:                            # (made in the room, dark to begin with)
            recs.append((o, 0))
            o += 3 * q["n"]
        for q in cycles + states:
            fr, ms = lr[q["name"]]
            assert len(fr) == len(q["frames"]) + len(art_()["strike"]) * (look == "work" and q["name"] == "rings") and all(len(f) == 3 * q["n"] for f in fr), (look, q["name"])
            recs.append((put(b"".join(fr)), ticks(ms)))
        for i, (src, t) in enumerate(recs):
            struct.pack_into("<HBB", head, at + i * A["FFZL_SIZE"], src, t, 0)
    head[room + 240:room + 240 + 3 * A["FFZ_NLAMP"]] = six(b"".join(q["off_"] for q in lamps))
    return bytes(head + tail)


def second_ball():
    """What lies in the VGA's second ball's segment: the colours (there is one ball)."""
    if "colours" not in _P:
        _P["colours"] = pal_block()
    return _P["colours"]


def first_palette():
    """The 256 entries a launch begins with: the first look at the low end, every state's first frame, every
    lamp dark - what ffvsplit.inc takes the card to have."""
    a, art80 = art_(), look_art("work")
    pal = bytearray(six(a["pal"].tobytes()))
    pal[:144], pal[144:192] = six(art80[:144]), six(art80[192:240])
    for n, (fr, _) in look_runs("work").items():
        r = runs_by_name()[n]
        if r["zone"] != "top":
            pal[3 * r["start"]:3 * (r["start"] + r["n"])] = six(r["off_"] if r["kind"] == "lamp" else fr[0])
    return bytes(pal)


def ball_():
    if "ball" not in _P:
        d = json.loads((DIR / "ball/out" / BALL).read_text())
        d["blob"] = lambda b: F.os88lz.lz4_decompress(base64.b64decode(b["z"]), b["n"], tail=False)
        art_()["ball"] = d
    return _P["ball"]


def ball_pixels(card):
    """ffk640.ball_pixels, of this ball."""
    keep, K.ball_ = K.ball_, ball_
    try:
        return K.ball_pixels(card)
    finally:
        K.ball_ = keep


def ball_palette():
    return bytes(v >> 2 for c in ball_()["pals"]["vga"] for v in c)


class _Poles:
    """(what fftable.pole_map asks of the ball: its frames' poles)"""
    @property
    def poles(self):
        import numpy as np
        return np.array(ball_()["poles"])


_BALL_CHUNK = F.ball_chunk


def ball_chunk(card):
    b = _BALL_CHUNK(card)
    b += bytes(len(b) & 1)
    if card != "vga":
        return b
    lists, n = change_table(card)
    b = bytearray(b)
    struct.pack_into("<HHH", b, A["FFBV_PAIR"], len(b), NFLIP * NPOSE[card] ** 2, n)
    return bytes(b + lists)


# --------------------------------------------------------------------------
# the model
# --------------------------------------------------------------------------
_SIM = {}


def esim_():
    """(esim, the compiled table). esc/etable.py imports sim/'s module `fftable`, whose name is also
    tools/fftable.py's: sim/'s stands in while the two are loaded (as ffk640.ksim_)."""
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
            etable = load("etable", DIR / "etable.py")
            esim = load("esim", DIR / "esim.py")
        finally:
            sys.path[:] = path
            sys.modules.pop("fftable", None)
            if ours is not None:
                sys.modules["fftable"] = ours
        _SIM["k"] = (esim, etable.load(), etable)
    return _SIM["k"]


def simmods():
    """fftable's pair: the base model's module, whose trig is this one's too, and this table."""
    return esim_()[0].ffsim, esim_()[1]


def sim(card):
    """A fresh ESim at the card's step rate (tests/flipper/ffs2.py)."""
    esim, t, _ = esim_()
    return esim.ESim(t, esim.build_constants(F.RATES[card], t))


def model_check():
    """What ffesca.inc repeats of the model BY NAME: events, states, region ids, clips, the rail's
    ends, the ring. Refused when one has moved there."""
    esim, t, etable = esim_()
    bad = []
    ours = dict(CUP="BUMPER", HEAD="SLING", TARGET="STANDUP", MOUSE="DROP", GAMEOVER="OVER")
    for n, v in esim.EV.items():
        if A.get("FFEV_" + ours.get(n, n)) != v:
            bad.append("EV_" + n)
    if A["FFEV_LAST"] != max(esim.EV.values()):
        bad.append("the last event")
    for n in ("PLAY", "WAIT", "CARRY", "DRAINED", "OVER", "RAIL", "BOX", "FREEZE", "CATCH", "BACK"):
        if A["FFST_" + n] != getattr(esim, "ST_" + n):
            bad.append("ST_" + n)
    for n, v in A.items():
        if n.startswith("FFZR_") and t["regions"][n[5:]] != v:
            bad.append("the region " + n[5:])
        if n.startswith("FFZC_") and getattr(esim, "CL_" + n[5:]) != v:
            bad.append("CL_" + n[5:])
        if n.startswith("FFZG_") and getattr(etable, "SEG_" + n[5:]) != v:
            bad.append("SEG_" + n[5:])
    if (A["FFZ_RING"], A["FFZ_ONRAIL"], A["FFZ_STROKES"], A["FFZ_NIGHTS"]) != (esim.RING, esim.ON_RAIL, esim.STROKES, esim.NIGHTS):
        bad.append("RING, ON_RAIL, STROKES or NIGHTS")
    if t["regions"]["BODY"] != A["FFZR_WHEEL0"] or t["regions"]["LAST_EDGE"] != A["FFZR_DRAIN"]:
        bad.append("BODY or LAST_EDGE")
    if (t["cols"], t["rows"], t["reg_cols"], t["reg_rows"], t["cell"]) != (160, LINES // 2, 80, LINES // 4, [2, 2]):
        bad.append("the grid")
    if [f["name"] for f in t["flippers"]] != list(FLIPS):
        bad.append("the flippers' order")
    if bad:
        raise SystemExit("ffesc: esim.py and apps/flipper/ffesca.inc disagree on: " + ", ".join(bad))


NOT_READ = {"RATE", "RAIL_G"}                      # what build_constants makes others of


def konst_chunk(card):
    esim, t, _ = esim_()
    k = dict(esim.build_constants(F.RATES[card], t))
    assert k["STEPS"] == F.RATES[card] // F.FPS[card]
    if k["CAP_SCALE"] or not k["FBOX_FIT"]:
        raise SystemExit("ffesc: the engine's strike is the model with CAP_SCALE off and FBOX_FIT on")
    for i, v in enumerate(k.pop("SWING")):
        k["SWING%d" % i] = v
    if sum(f["swing"] + 1 for f in t["flippers"]) > 4 * 163:
        raise SystemExit("ffesc: the flippers' swings are more places than ffesc.asm's FFT_NTSZ holds")
    for n in ("LAUNCH_LEGS", "UNDER_LEGS", "NIGHTS"):
        k[n] = [v for row in k[n] for v in row]
    out = bytearray()
    for n in A["FFQ_ORDER"]:
        if n not in k:
            raise SystemExit("ffesc: ffesca.inc names the constant %s; esim.build_constants() has none" % n)
        v, want = k.pop(n), A["FFQA"].get(n)
        assert (want is None) == isinstance(v, int) and (want is None or len(v) == want), \
            "the constant %s is %r and ffesca.inc has %s words for it" % (n, v, want or 1)
        for x in [v] if want is None else v:
            if not (0 <= x <= 0xFFFF or n in ("LAUNCH_LEGS", "UNDER_LEGS", "SEG_G", "WHEEL_V") and -32768 <= x < 0):
                raise SystemExit("ffesc: the constant %s = %d does not fit a word" % (n, x))
            out += struct.pack("<H", x & 0xFFFF)
    if set(k) - NOT_READ:
        raise SystemExit("ffesc: the model has constants the engine does not read: %s (ffesca.inc's FFQ list, and the port)"
                         % ", ".join(sorted(set(k) - NOT_READ)))
    return bytes(out)


def props_chunk():
    """FFC_PROPS: the fixed record (FFO_*, to FFO_SIZE), what is read where it is, the patches' bytes."""
    _, t, _ = esim_()
    D, R = t["data"], t["regions"]
    w, d = (lambda v: struct.pack("<H", v & 0xFFFF)), (lambda v: struct.pack("<i", v))
    at = lambda p: d(p[0]) + d(p[1])                              # noqa: E731
    xy = lambda p: d(p["x"]) + d(p["y"])                          # noqa: E731
    blobs = bytearray()

    def patch(p):
        off = A["FFO_ALL"] + len(blobs)
        blobs.extend(D[p["blob"]])
        assert p["cw"] < 256 and p["ch"] < 256 and p["cw"] * p["ch"] == len(D[p["blob"]])
        return w(p["cx0"]) + w(p["cy0"]) + w(p["cw"]) + w(p["ch"]) + w(off)
    gate = [p for p in t["patches"] if p["kind"] == "gate"]
    mice = [p for p in t["patches"] if p["kind"] != "gate"]
    assert len(gate) == 1 and len(mice) == 3 and len(t["flippers"]) == NFLIP
    m0, m2, g = mice[0], mice[2], gate[0]
    assert all((p["cx0"], p["cw"], p["ch"], p["blob"]) == (m0["cx0"], m0["cw"], m0["ch"], m0["blob"]) for p in mice), "the mice are not one patch"
    assert g["cy0"] >= m2["cy0"] + m2["ch"], "the latch and the mice share rows (ffesc.inc ffz_rows)"
    s = lambda v: struct.pack("<h", v)                            # noqa: E731
    fl = b"".join(d(f["px"]) + d(f["py"]) + w(f["len"]) + w(f["rest"]) + w(f["dir"]) + w(f["rb"]) + w(f["rt"])
                  + w(f["taper"]) + w(f["tsin"]) + w(f["tcos"]) + w(1 if f["key"] == "L" else 2) for f in t["flippers"])
    b = t["bob"]
    vals = dict(
        FLIP=fl,
        # (the engine's two for a fast move's rows, the other way about: ffesca.inc)
        GATE=w(m0["cx0"]) + w(m0["cy0"]) + w(m0["cw"]) + w(m2["cy0"] + m2["ch"] - m0["cy0"]) + w(0),
        BANK=w(g["cx0"]) + w(g["cy0"]) + w(g["cx0"] + g["cw"]) + w(g["cy0"] + g["ch"]),
        LATCH=patch(g), MOUSE=patch(m0), MOUSEY=b"".join(w(p["cy0"]) for p in mice), MICE=b"".join(map(w, t["mice"])),
        WAIT=at(t["wait"]), DRAWER=at(t["drawer"]), CATCH=at(t["catch"]), UPOUT=at(t["up_out"]), BIRD=xy(t["bird"]),
        BIRD_R=w(t["bird"]["r"]), WHEEL0=xy(t["wheels"][0]), WHEEL1=xy(t["wheels"][1]),
        WHEEL_R=w(t["wheels"][0]["r"]) + w(t["wheels"][1]["r"]), BOB=xy(b), BOB_R=w(b["r"]),
        PSIDING=bytes([t["piece_first"]["siding"]]), PUP=bytes([t["piece_first"]["up"]]), PLEFT=bytes([t["piece_first"]["left"]]),
        PRIGHT=bytes([t["piece_first"]["right"]]), PUPLAST=bytes([t["piece_last"]["up"]]), COLS=w(t["cols"]), ROWS=w(t["rows"]),
        LAUNCHP=b"".join(map(at, t["launch"])), UNDERP=b"".join(map(at, t["under"])),
        SEGS=b"".join(d(g_["x"]) + d(g_["y"]) + s(g_["ux"]) + s(g_["uy"]) + s(g_["len"]) + bytes([g_["fwd"], g_["bck"]]) for g_ in t["segs"]),
        BOBP=b"".join(s(v) for q in b["path"] for v in q))
    out = bytearray()
    for n, size in A["FFO_ORDER"]:
        v = bytes([R[n[2:]]]) if n.startswith("R_") else bytes(size) if n.startswith(("PAD", "PPAD")) else vals[n]
        assert len(v) == size, "FFO_%s is %d bytes in ffesca.inc and %d here" % (n, size, len(v))
        out += v
    assert len(out) == A["FFO_ALL"]
    return bytes(out + blobs)


def coll_chunks():
    """The map; and the regions grid ALONE: there is no level 1."""
    D = esim_()[1]["data"]
    assert (len(D["map0"]), len(D["regions"])) == (160 * (LINES // 2), 80 * (LINES // 4))
    return bytes(D["map0"]), bytes(D["regions"])


# --------------------------------------------------------------------------
# what it says and plays: tools/ffescshow.py; here the window's pictures
# --------------------------------------------------------------------------
_CARD_DESC = F.card_desc


def card_desc(card):
    """fftable's; the small cards' views stop where the lower display is whole at their top - a CGA's of 192 lines would cut
    half the score off. What is lost is 14 and 10 lines under the flippers."""
    d = _CARD_DESC(card)
    if card != "vga":
        d["maxline"] = (d["disp"][1][1] - d["art"]) // d["rowl"] * d["rowl"]
    return d


def text_chunk():
    return bytes(A["FFW_SIZE"])


def shots():
    """The desktop window's pictures (ffk640.shots, of this table)."""
    import ffshart
    from PIL import Image
    a = art_()
    im = Image.fromarray(a["pal"][a["idx"]])
    keep = ffshart._source, ffshart.PIC
    full, hole = (130, 0, 314, 224), (134, 0, 310, 176)           # (ffk640.py's sizes, about the clock)
    try:
        ffshart._source = lambda variant: im
        ffshart.PIC = {c: (full if p[0] == ffshart.CUT_FULL else hole, p[1], p[2]) for c, p in keep[1].items()}
        return ffshart.shots()
    finally:
        ffshart._source, ffshart.PIC = keep


def describe():
    """This table into fftable: from here fftable.build() is ESCAPEMENT's."""
    K.NPOSE = NPOSE["vga"]                         # (its bands count the poses)
    F.use(A=A, TABLE=dict(name=b"ESCAPEMENT", code="ffesc"), NEEDKB=dict(vga=286, cga=306, herc=408), LINES=LINES, HROWS=HROWS,
          SIDE_Y=LINES, FLIP_STORE=LINES + F.SIDE_H, NPOSE=NPOSE["vga"], DISPLAYS=DISPLAYS, CYCLES=[], with_changes=lambda c: c,
          simmods=simmods, sim=sim, model_check=model_check, konst_chunk=konst_chunk, props_chunk=props_chunk, coll_chunks=coll_chunks, art=art,
          sprites=sprites, vga_side_rows=vga_side_rows, flip_store=flip_store, flip_chunk=flip_chunk, cover_bits=cover_bits, card_desc=card_desc, ZONES=A["FFCV_ZONES"],
          text_chunk=text_chunk, shots=shots, **SHOW.use(A),
          ball_chunk=ball_chunk, ball_pixels=ball_pixels, ball_palette=ball_palette, second_ball=second_ball, flip_store6=flip_store6, pose_boxes=pose_boxes, pose_boxes6=pose_boxes6,
          _ball=lambda: (None, _Poles()), POLE0=tuple(ball_()["start"]))
    return F


if __name__ == "__main__":
    describe()
    F.main()
