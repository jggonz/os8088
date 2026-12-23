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
"""
import base64
import importlib.util
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fftable as F                                # noqa: E402
import ffk640 as K                                 # noqa: E402  (a flipper's bands)

DIR = F.PLAN / "esc"
TOWER = F.PLAN / "clockwork/tower"
A = F.abi("ffesca.inc")
CARDS = F.CARDS
LINES, HROWS = 640, 1000                           # its lines, and the Hercules's
TOP1, LOW0 = 200, 424                              # the ends: `top` above the one, `low` from the other
NFLIP, NPOSE = 4, dict(vga=5, cga=6, herc=6)       # (a flipper's poses, as each card's art has them)
FLIPS = ("left", "right", "top", "claw")           # in the model's order everywhere: sprites, its records
DISPLAYS = [(8, 8), (104, 440)]
BALL = "esc-ball-crescent.json"                    # (the likely choice; -earthshine and -moon have the same keys)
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
            runs.append(dict(r, frames=fr, kind=d["kinds"][r["name"]]))
        _P.update(idx=np.frombuffer(zlib.decompress(b(d["idx"])), np.uint8).reshape(LINES, 320).copy(),
                  pal=np.frombuffer(b(d["pal"]), np.uint8).reshape(256, 3).copy(), low=b(d["low_art"]), over=over, runs=runs,
                  path=d["path"], flips={q["key"]: [(p["x"], p["y"], np.frombuffer(b(p["px"]), np.uint8).reshape(p["h"], p["w"]))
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


def card_posed(card, plate, name, k):
    """A small card's plate with a flipper in pose k, from its strip (esc/eprops.py)."""
    r = _P.setdefault("props", {p["id"]: p for p in json.loads((DIR / "out/esc-props.json").read_text())["props"]})["flip_" + name]
    strip = card_picture(card, "props/flip_%s-%s.png" % (name, card))
    x, y, w, h = r["strip"][card]["p%d" % k if k is not None else "none"]
    s = 2 if card == "herc" else 1
    x0, y0 = r["box"][0] * s, int(r["box"][1] * (1.56 if card == "herc" else 1) + 1e-6)
    out = plate.copy()
    out[y0:y0 + h, x0:x0 + w] = strip[y:y + h, x:x + w]
    return out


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
    """The four flippers: kept in bands on the VGA, whole boxes on the others."""
    if card not in _SPR:
        plate, fl = layers(card)
        box = K.banded if card == "vga" else K.boxed
        _SPR[card] = [dict(box(card, p, plate), drv=("FLIP", i), cls="MUST") for i, p in enumerate(fl)]
    return _SPR[card]


def change_table(card):
    """(ffk640.change_table, of these)"""
    at, got = 0, []
    for f in sprites(card):
        got.append({k: [(x, y, w, h, at + src, stride, f["x"], f["y"]) for x, y, w, h, src, stride in v]
                    for k, v in K.changes(card, f).items()})
        at += sum(len(row) // K.PERB[card] for p in K.kept(card, f) for row in p)
    return F.change_lists(NFLIP, lambda i, a, b: got[i][a, b])


def flip_store(card):
    if card == "vga":
        flat = b"".join(row for f in sprites(card) for p in K.kept(card, f) for row in p)
        flat += bytes(-len(flat) % 320)
        return [flat[i:i + 320] for i in range(0, len(flat), 320)]
    bits = 2 if card == "cga" else 1
    return b"".join(F.pack_rows(p, bits) for f in sprites(card) for p in f["data"])


def cga_sets():
    return json.loads((DIR / "out/esc-props.json").read_text())["cga_sets"]


def vga_side_rows():
    return [bytes(320)] * F.SIDE_H                 # (nothing beside the compose buffer yet)


def flip_chunk(card, store):
    """FFC_FLIP (FLIPPER-SPEC 13, 80): four flippers and nothing else."""
    fl, per = sprites(card), K.PERB[card]
    b, at = bytearray(A["FFJ_FLIP"] + len(fl) * A["FFJF_SIZE"]), 0
    for i, f in enumerate(fl):
        struct.pack_into("<HHHHHH", b, A["FFJ_FLIP"] + i * A["FFJF_SIZE"], f["x"], f["y"], f["w"], f["h"], at, len(b))
        assert f["h"] <= 72 and f["w"] < 256       # (ffvga.asm FFV_R80N)
        b += bytes(v for r in f["rows"] for v in r)
        if "bands" not in f:
            at += NPOSE[card] * f["w"] * f["h"]
            continue
        at += f["w"] * f["h"]
        for rects in f["bands"]:
            e = bytearray(A["FFBD_SIZE"])
            e[A["FFBD_N"]] = len(rects)
            for j, (y0, y1, x0, x1) in enumerate(rects):
                struct.pack_into("<BBBBH", e, A["FFBD_B"] + j * A["FFBB_SIZE"], x0, y0, x1 - x0, y1 - y0, at)
                at += (x1 - x0) * (y1 - y0)
            b += e
    assert at == sum(len(row) // per for f in fl for p in K.kept(card, f) for row in p)
    b += bytes(len(b) & 1)
    struct.pack_into("<HHHHH", b, 0, NPOSE[card], store, len(fl), 0, max(1, round(F.RATES[card] / 6)))
    struct.pack_into("<H", b, A["FFJ_FLS"], len(b))
    bk = bytearray(A["FFBK_SIZE"])
    if card == "vga":
        struct.pack_into("<HH", bk, 0, NFLIP, 1)
        struct.pack_into("<H", bk, A["FFBK_PAL"], _P["pal_at"] if "pal_at" in _P else ball_chunk(card) and _P["pal_at"])
    else:
        struct.pack_into("<HH", bk, 0, NFLIP, 0)
    if card == "cga":                              # (its moods: 3D8h and 3D9h each)
        layers(card)
        struct.pack_into("<H", bk, A["FFBK_PAL"], len(b) + len(bk))
        bk += b"".join(bytes([c["mode_3D8"], c["colour_3D9"]]) for c in cga_sets())
    b += bk
    struct.pack_into("<H", b, A["FFJ_DRV"], len(b))
    for i in range(len(fl)):
        b += bytes([A["FFJK_FLIP"], 0, 0, 0, A["FFJC_MUST"], 0])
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


def bank(end):
    """An end's 80 colours as they first stand: art 48 to 63, then 192 to 255."""
    a = art_()
    out = bytearray(a["low"] if end == "low" else a["pal"][48:64].tobytes()) + bytearray(192)
    seen = set()
    for r in a["runs"]:
        if r["zone"] == end:
            o = 48 + 3 * (r["start"] - 192)
            out[o:o + 3 * r["n"]] = r["frames"][0]
            seen |= set(range(r["start"], r["start"] + r["n"]))
    assert seen == set(range(192, 256)), "the end %s does not say what every entry of its bank is" % end
    return six(out)


def turning():
    """The runs that turn by the clock: (first entry, colours, end, frames, ticks). Each is written
    whole in one window, so it is 24 colours at most (ffvga.asm ffv_unrolled)."""
    return [(r["start"], r["n"], END[r["zone"]], r["frames"], max(1, min(255, round(r["ms"] * 70 / 1000))))
            for r in art_()["runs"] if r["kind"] == "cycle"]


def pal_block(base):
    """ffvsplit.inc's block, to lie at `base` in the ball's chunk."""
    runs = turning()
    assert len(runs) <= A["FFZ_MAXRUN"]
    head = bytearray(A["FFZB_RUNS"] + A["FFZU_SIZE"] * len(runs))
    tail, seen = bytearray(), {}

    def put(b):
        if b not in seen:
            seen[b] = base + len(head) + len(tail)
            tail.extend(b)
        return seen[b]
    struct.pack_into("<HHHBB", head, 0, 0, put(bank("low")), put(bank("top")), len(runs), 0)
    for i, (at, n, end, fr, ticks) in enumerate(runs):
        step = 3 * n
        assert n <= 24 and len(fr) < 128
        struct.pack_into("<BBBBHBB", head, A["FFZB_RUNS"] + A["FFZU_SIZE"] * i, at, n, end, len(fr),
                         put(b"".join(map(six, fr))), step, ticks)
    return bytes(head + tail)


def first_palette():
    """The 256 entries a launch begins with: the low end's bank."""
    a = art_()
    pal = bytearray(six(a["pal"].tobytes()))
    for r in a["runs"]:
        if r["zone"] is None:
            pal[3 * r["start"]:3 * (r["start"] + r["n"])] = six(r["frames"][0])
    b = bank("low")
    pal[3 * 48:3 * 64], pal[3 * 192:] = b[:48], b[48:]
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
    b += lists
    b += bytes(len(b) & 1)
    _P["pal_at"] = len(b)
    return bytes(b) + pal_block(len(b))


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
# what it says and plays, for now
# --------------------------------------------------------------------------
def text_chunk():
    return bytes(A["FFW_SIZE"])


def sound():
    """Event Horizon's bank and no song: (what rides the first map, FFC_MUSIC, FFC_SFX, notes)."""
    import ffmusic
    snd = ffmusic.build_snd(ffmusic.parse_bank())
    base = 160 * (LINES // 2)
    assert base % 16 == 0 and base + len(snd) <= 0xF000
    mus = struct.pack("<HHHHHHHH", base // 16, (len(snd) + 15) // 16, 1, 0, A["FFU_SONG"] + 4, 0, 0, 0)
    mus += struct.pack("<HH", 0, 0) + b"\xff\xff" * (A["FFEV_LAST"] + 1)
    return snd, mus, b"\xff\x00" * (A["FFEV_LAST"] + 1 + A["FFSO_N"]), []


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
    F.use(A=A, TABLE=dict(name=b"ESCAPEMENT", code="ffesc"), NEEDKB=dict(vga=283, cga=318, herc=402), LINES=LINES, HROWS=HROWS,
          SIDE_Y=LINES, FLIP_STORE=LINES + F.SIDE_H, NPOSE=NPOSE["vga"], DISPLAYS=DISPLAYS, CYCLES=[], with_changes=lambda c: c,
          simmods=simmods, sim=sim, model_check=model_check, konst_chunk=konst_chunk, props_chunk=props_chunk, coll_chunks=coll_chunks, art=art,
          sprites=sprites, vga_side_rows=vga_side_rows, flip_store=flip_store, flip_chunk=flip_chunk, cover_bits=lambda c: None,
          text_chunk=text_chunk, sound=sound, shots=shots, clip_blob=lambda card=None: None, attract_chunk=lambda: None,
          help_words=lambda: None, ball_chunk=ball_chunk, ball_pixels=ball_pixels, ball_palette=ball_palette,
          _ball=lambda: (None, _Poles()), POLE0=tuple(ball_()["start"]))
    return F


if __name__ == "__main__":
    describe()
    F.main()
