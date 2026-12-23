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
  the ball          Event Horizon's, for now
  the model         a stand-in: the flippers' places are clockwork/tower/
                    layouts.json's, their numbers Event Horizon's, and the ball goes
                    along the art's own `path`
"""
import base64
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
NFLIP, NPOSE = 4, 5
FLIPS = ("left", "right", "claw", "top")           # in this order everywhere: sprites, the model's records
KEYS = dict(left=1, right=2, claw=2, top=1)        # ffsim's K_LEFT, K_RIGHT
DISPLAYS = [(8, 8), (104, 440)]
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


# --------------------------------------------------------------------------
# the small cards' pictures, until theirs are drawn: an ordered reduction
# --------------------------------------------------------------------------
def reduced(card, idx):
    import numpy as np
    a = art_()
    pal = a["pal"].astype(np.float32)
    rgb = pal[idx]
    low = pal.copy()
    low[48:64] = np.frombuffer(a["low"], np.uint8).reshape(16, 3)
    for r in a["runs"]:
        if r["zone"] == "low":
            low[r["start"]:r["start"] + r["n"]] = np.frombuffer(r["frames"][0], np.uint8).reshape(-1, 3)
    rgb[LOW0:] = low[idx[LOW0:]]
    lum = (0.3 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]) / 255
    bay = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 + 1 / 32
    if card == "cga":
        t = bay[np.arange(LINES)[:, None] % 4, np.arange(320) % 4]
        v = lum ** 0.75
        warm = rgb[..., 0] > rgb[..., 2] * 1.15
        out = np.where(v * 1.6 > t + 0.15, np.where(warm, 2, 1), 0)
        return np.where(v > 0.55 + 0.4 * t, 3, out).astype(np.uint8)
    ys = np.minimum((np.arange(HROWS) / 1.56).astype(int), LINES - 1)
    big = np.repeat(lum[ys], 2, axis=1) ** 0.8
    t = bay[np.arange(HROWS)[:, None] % 4, np.arange(640) % 4]
    return (big * 1.15 > t + 0.05).astype(np.uint8)


def layers(card):
    """(the plate, [flipper][pose] whole pictures) of a card."""
    if card not in _P.setdefault("layers", {}) if _P else True:
        art_().setdefault("layers", {})
        if card == "vga":
            _P["layers"][card] = (_P["idx"], [[posed(n, k) for k in range(NPOSE)] for n in FLIPS])
        else:
            _P["layers"][card] = (reduced(card, _P["idx"]),
                                  [[reduced(card, posed(n, k)) for k in range(NPOSE)] for n in FLIPS])
    return _P["layers"][card]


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
            at += NPOSE * f["w"] * f["h"]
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
    struct.pack_into("<HHHHH", b, 0, NPOSE, store, len(fl), 0, max(1, round(F.RATES[card] / 6)))
    struct.pack_into("<H", b, A["FFJ_FLS"], len(b))
    bk = bytearray(A["FFBK_SIZE"])
    if card == "vga":
        struct.pack_into("<HH", bk, 0, NFLIP, 1)
        struct.pack_into("<H", bk, A["FFBK_PAL"], _P["pal_at"] if "pal_at" in _P else ball_chunk(card) and _P["pal_at"])
    else:
        struct.pack_into("<HH", bk, 0, NFLIP, 0)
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
    head = bytearray(A["FFZB_RUNS"] + A["FFZR_SIZE"] * len(runs))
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
        struct.pack_into("<BBBBHBB", head, A["FFZB_RUNS"] + A["FFZR_SIZE"] * i, at, n, end, len(fr),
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


_BALL_CHUNK = F.ball_chunk


def ball_chunk(card):
    b = _BALL_CHUNK(card)
    b += bytes(len(b) & 1)
    if card != "vga":
        return b
    lists, n = change_table(card)
    b = bytearray(b)
    struct.pack_into("<HHH", b, A["FFBV_PAIR"], len(b), NFLIP * NPOSE * NPOSE, n)
    b += lists
    b += bytes(len(b) & 1)
    _P["pal_at"] = len(b)
    return bytes(b) + pal_block(len(b))


# --------------------------------------------------------------------------
# the model, for now a stand-in
# --------------------------------------------------------------------------
def model_check():
    pass


def konst_chunk(card):
    """The constants the engine reads (FFQ_SHARED), Event Horizon's own."""
    ffsim, _ = F.simmods()
    k = ffsim.build_constants(F.RATES[card])
    vals = dict(k, STEPS=F.RATES[card] // F.FPS[card], SWING0=162, SWING1=162, SWING2=162, SWING3=162)
    return b"".join(struct.pack("<H", vals[n]) for n in A["FFQ_ORDER"])


def props_chunk():
    """FFC_PROPS: the flippers, the ball's wait, and behind them the scripted way."""
    w, d = (lambda v: struct.pack("<H", v & 0xFFFF)), (lambda v: struct.pack("<i", v))
    lay = {f["name"]: f for f in json.loads((TOWER / "layouts.json").read_text())["escapement"]["flippers"]}
    like = F.simmods()[1]["flippers"][0]
    fl = b""
    for n in FLIPS:
        f = lay[n]
        fl += (d(round(f["piv"][0] * 256)) + d(round(f["piv"][1] * 1.2 * 256)) + w(round(f["len"] * 256))
               + w(round(f["rest"] * 1024 / 360)) + w(-1 if f["swing"] < 0 else 1) + w(like["rb"]) + w(like["rt"])
               + w(like["taper"]) + w(like["tsin"]) + w(like["tcos"]) + w(KEYS[n]))
    pts = [(round(x * 256), round(y * 1.2 * 256)) for x, y, _ in art_()["path"]]
    pts = pts[1:]                                  # (the first is before the launch)
    vals = dict(FLIP=fl, GATE=bytes(A["FFH_SIZE"]), BANK=bytes(8), WAIT=d(pts[0][0]) + d(pts[0][1]),
                WAY=w(A["FFO_SIZE"]), WAYN=w(len(pts) - 1), COLS=w(160), ROWS=w(LINES // 2))
    out = bytearray()
    for n, size in A["FFO_ORDER"]:
        v = bytes(size) if n.startswith("R_") or n.startswith("PAD") else vals[n]
        assert len(v) == size, n
        out += v
    # a leg a tenth of a second: how far, in 1/256ths of the whole
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        out += d(x1 - x0) + d(y1 - y0)
    return bytes(out)


def coll_chunks():
    return bytes(160 * (LINES // 2)), bytes(80 * (LINES // 4))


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
    K.NPOSE = NPOSE                                # (its bands count the poses)
    F.use(A=A, TABLE=dict(name=b"ESCAPEMENT", code="ffesc"), NEEDKB=dict(vga=283, cga=318, herc=402), LINES=LINES, HROWS=HROWS,
          SIDE_Y=LINES, FLIP_STORE=LINES + F.SIDE_H, NPOSE=NPOSE, DISPLAYS=DISPLAYS, CYCLES=[], with_changes=lambda c: c,
          model_check=model_check, konst_chunk=konst_chunk, props_chunk=props_chunk, coll_chunks=coll_chunks, art=art,
          sprites=sprites, vga_side_rows=vga_side_rows, flip_store=flip_store, flip_chunk=flip_chunk, cover_bits=lambda c: None,
          text_chunk=text_chunk, sound=sound, shots=shots, clip_blob=lambda card=None: None, attract_chunk=lambda: None,
          help_words=lambda: None, ball_chunk=ball_chunk)
    return F


if __name__ == "__main__":
    describe()
    F.main()
