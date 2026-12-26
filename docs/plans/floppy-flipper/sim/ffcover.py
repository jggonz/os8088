#!/usr/bin/env python3
"""THE COVER LAYER: what a ball on the floor is drawn UNDER, a bit a pixel a card.

    python3 docs/plans/floppy-flipper/sim/ffcover.py              the layer, checked, and its figures
    python3 docs/plans/floppy-flipper/sim/ffcover.py --pictures   ... and sim/cover-*.png

ehart.py runs write() at the end of its own run, so the command that paints
the plates writes the layer too; this file alone does the same from a fresh
painting, and refuses if the plates in art/ are not the ones that painting
gives. Nothing here runs in `make`.

WHAT IT WRITES (the engine's table packer reads these, and nothing of ours)

    art/eh-cover-vga.png    320 x 600, one bit a pixel: 1 = cover. A pixel of eh-vga-plate.png
    art/eh-cover-cga.png    320 x 600, the same for eh-cga-plate.png
    art/eh-cover-herc.png   640 x 936, the same for eh-herc-plate.png
    art/eh-cover.json       each card's rectangle and counts, and the plate each was checked against

THE RULE. While the ball is on the FLOOR (the model's level 0) a pixel of its
frame that falls on a cover bit is not drawn: the plate's own pixel stays. On
the ramp (level 1) the ball is drawn whole. Nothing else reads the layer.

WHAT IS IN IT. The strokes ehart paints with `over=` (Canvas.over): the ramp's
two rails from RAMP_LIFT units past the mouth to the wire, the wire's hoops
and its two wires down to RAMP_LAND units short of its end. A pixel is cover
when more than half of it is one of those strokes at the end of the painting
(ehart.COVER_T) and nothing later in that card's reduction writes it. On the
CGA and the Hercules that is the stroke's footprint - dark dots and lit.

WHAT IS NOT, and why:
    walls, bumpers, slingshots     the model keeps the ball's centre a radius off them
    the ramp's bed and its bars    painted translucent: the ball shows through
    the sill, the two posts, each rail's first RAMP_LIFT units, the wire's last RAMP_LAND
                                   where the ramp meets the deck it stands ON the deck; and these
                                   are all a ball can reach while it changes level, so that
                                   change is never seen (ehart.ramp_lift)
    the displays' frames           set into the floor: the ball rolls over the glass
    the plunger lane's gate, the wire at each orbit lane's foot, the spinners
                                   gates the ball pushes through at its own height, not things
                                   it passes under (and the last two are props with poses)

THE TRIM. A cover pixel no frame of a floor ball can lie on is left out: the
level-0 map says where the ball's centre can be, ball/ffball.py what its roll
and blur frames cover on each card (the engine's own frames come from there),
and MARGIN pixels are kept round that.

THE CHECK (verify()). The table is painted a second time WITHOUT those strokes
(ehart.build(no_over=True)) and reduced the same way. A pixel of a plate that
is different in that painting is a pixel the strokes wrote. So: every VGA
cover pixel is one; every such pixel that is not cover is under half stroke
(the anti-aliased fringe, counted); and no cover pixel is a label, ink, or - on
the Hercules - a wall or its outline.
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, PLAN)
sys.path.insert(0, os.path.join(PLAN, "ball"))
import ehart  # noqa: E402
import ehcollide as EC  # noqa: E402
import fftable  # noqa: E402
from ehlayout import H, W  # noqa: E402

ART = os.path.join(PLAN, "art")
CARDS = ("vga", "cga", "herc")
PLATE = dict(vga="eh-vga-plate.png", cga="eh-cga-plate.png", herc="eh-herc-plate.png")
FILE = dict(vga="eh-cover-vga.png", cga="eh-cover-cga.png", herc="eh-cover-herc.png")
ADDR = dict(vga=4, cga=4, herc=8)         # pixels to one byte address of the card's picture (VGA: a plane's)
HL = ehart.HERC_LINES
MARGIN = 1                                # pixels kept round what a ball's frames reach


# ------------------------------------------------------------------ plates --
def card_plates(L, cv):
    """The three cards' plates from one painting, as ehart.main() makes them: every lamp off,
    every display dot off, no sprites."""
    pal = ehart.palette(cv)
    rgb, plate = ehart.finish(L, cv, pal, False, False)
    keep = [lm["lit"] for lm in cv.lamps]
    for lm in cv.lamps:
        lm["lit"] = False
    try:
        cga = ehart.cga(cv, ehart.palette(cv, lit=lambda lm_: False), plate, leds=False)
        herc = ehart.hercules(cv, rgb, plate, leds=False).astype(np.uint8)
    finally:
        for lm, k in zip(cv.lamps, keep):
            lm["lit"] = k
    return dict(vga=plate, cga=cga, herc=herc)


def disk_plate(card):
    return np.array(Image.open(os.path.join(ART, PLATE[card])))


def md5(a):
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


# ------------------------------------------------------- where a ball can be --
def floor_centres(C=None):
    """Where the centre of a ball ON THE FLOOR can be: a bool a world pixel, from the compiled
    level-0 map (a superset: every patch - the drop targets, the plunger's gate - is taken as
    open). The model looks a centre up by its pixel and line (ffsim.cell), so this is exact."""
    C = C or EC.build()
    _, blobs = fftable.compile_table((2, 2), C)
    m0 = np.frombuffer(bytes(blobs["map0"]), np.uint8).reshape(H // 2, W // 2)
    return np.kron(m0 == 0, np.ones((2, 2), bool)).astype(bool)


def ball_frames():
    """Each card's ball as the engine draws it (tools/fftable.py's ball_pixels reads the same
    ball/ffball.py): a list of (the pixels some frame of that kind covers, its hot spot) - the
    roll frames, then the eight blur directions - in the card's own pixels and lines. The hot
    spot is the pixel put on the ball's centre; on the Hercules its x is a world pixel doubled."""
    import ffball
    ball = ffball.Ball(ffball.Probe(), "A")
    roll = (np.stack(ball.frames) != 255).any(0)
    v = [(roll, (ffball.BW // 2, ffball.BH // 2))]
    for k in range(ffball.NBLUR):
        v.append(((np.stack(ball.blur[k]) != 255).any(0), tuple(ball.bhot[k])))
    hroll = ffball.herc_of(ball, ball.poles[0]) != 255
    assert np.array_equal(hroll, ball.hgeo.mask), "a Hercules roll frame is not its geometry's disc"
    h = [(hroll, (2 * (ffball.HW // 4), ffball.HH // 2))]
    for k in range(ffball.NBLUR):
        g, _ = ffball.blur_geo(k, W=ffball.HBW, H=ffball.HBH, R=ffball.HR, aspect=ffball.HASPECT,
                               e=2 * ffball.BLUR_E, hh=ffball.HH / 2)
        h.append(((np.stack(ball.hblur[k]) != 255).any(0), (2 * (int(g.centre[0]) // 2), int(g.centre[1]))))
    return dict(vga=v, cga=v, herc=h), ball


def dilate(a, st, anchor):
    """`a` widened by the shape `st`, whose own origin is `anchor` (x, y)."""
    out = np.zeros_like(a)
    ax, ay = anchor
    h, w = a.shape
    for y, x in zip(*np.nonzero(st)):
        dy, dx = int(y) - ay, int(x) - ax
        y0, y1, x0, x1 = max(0, dy), min(h, h + dy), max(0, dx), min(w, w + dx)
        out[y0:y1, x0:x1] |= a[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
    return out


def herc_centres(free):
    """The floor's centres on the Hercules grid: a world pixel is two pixels, and a world line
    every Hercules line it covers (the engine's own rounding of the ball's line is not known
    here; MARGIN is round this too)."""
    out = np.zeros((HL, 2 * W), bool)
    wide = np.repeat(free, 2, 1)
    for y in range(H):
        r0, r1 = y * HL // H, -(-(y + 1) * HL // H)
        out[r0:r1] |= wide[y]
    return out


def reach(free, frames):
    """card -> (the plate's pixels some frame of a floor ball can lie on, that with MARGIN)."""
    out = {}
    for card in CARDS:
        if card == "cga":
            out[card] = out["vga"]
            continue
        cen = herc_centres(free) if card == "herc" else free
        r = np.zeros_like(cen)
        for mask, hot in frames[card]:
            r |= dilate(cen, mask, hot)
        out[card] = (r, dilate(r, np.ones((2 * MARGIN + 1, 2 * MARGIN + 1), bool), (MARGIN, MARGIN)))
    return out


# ------------------------------------------------------------------ figures --
def figures(m, card):
    """A layer's rectangle and counts."""
    ys, xs = np.nonzero(m)
    per = ADDR[card]
    spans = [int((np.diff(np.concatenate(([0], r.astype(np.int8), [0]))) == 1).sum()) for r in m]
    a = m.reshape(m.shape[0], m.shape[1] // per, per).any(2)
    ax = np.nonzero(a.any(0))[0]
    return dict(pixels=int(m.sum()), rect=[int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                lines=int(m.any(1).sum()), addresses=int(a.sum()),
                address_columns=[int(ax.min()), int(ax.max()) + 1],
                most_addresses_a_line=int(a.sum(1).max()), spans=int(sum(spans)), most_spans_a_line=int(max(spans)),
                bytes_one_bit=int(m.reshape(m.shape[0], m.shape[1] // 8, 8).any(2).sum()))


# -------------------------------------------------------------------- build --
def make(L=None, cv=None, C=None):
    """-> dict(raw, cover, reach, plates, free, frames, ball, cv, L): everything from one painting."""
    C = C or EC.build()
    L = L or C["L"]
    cv = cv or ehart.build(L)
    raw = ehart.cover_layers(cv)
    free = floor_centres(C)
    frames, ball = ball_frames()
    rc = reach(free, frames)
    cover = {c: raw[c] & rc[c][1] for c in CARDS}
    return dict(raw=raw, cover=cover, reach=rc, plates=card_plates(L, cv), free=free, frames=frames, ball=ball,
                cv=cv, L=L, C=C)


def verify(M, say=print):
    """THE CHECK (the module's docstring). Returns the figures it found; raises if a hard one fails."""
    L, cv = M["L"], M["cv"]
    for card in CARDS:
        assert np.array_equal(M["plates"][card], disk_plate(card)), \
            "art/%s is not the plate this painting gives: run ehart.py" % PLATE[card]
    cv0 = ehart.build(L, no_over=True)
    assert np.array_equal(cv0.lab, cv.lab) and np.array_equal(cv0.cover, cv.cover) and \
        np.array_equal(cv0.wall, cv.wall) and np.array_equal(cv0.ink, cv.ink), "the second painting moved a map"
    P0 = card_plates(L, cv0)
    wall, ring = ehart.herc_walls(cv)
    other = dict(vga=cv.lab > 0, cga=(cv.lab > 0) | (cv.ink > 0),
                 herc=(ehart.herc_big(cv.lab) > 0) | (ehart.herc_big(cv.ink) > 0) | ring)
    share = dict(vga=cv.over.reshape(H, ehart.S, W, ehart.S).mean((1, 3)), herc=ehart.herc_rs(cv.over))
    share["cga"] = share["vga"]
    grp = np.array(ehart.GROUP + ["label"] * (256 - ehart.N_TABLE))
    out = {}
    for card in CARDS:
        raw, cov, plate = M["raw"][card], M["cover"][card], M["plates"][card]
        wrote = plate != P0[card]                          # the strokes changed this pixel of the plate
        r, rm = M["reach"][card]
        f = dict(untrimmed=int(raw.sum()), kept=int(cov.sum()), trimmed=int((raw & ~rm).sum()),
                 kept_by_margin=int((raw & rm & ~r).sum()),
                 cover_not_written=int((cov & ~wrote).sum()),
                 written_not_cover=int((wrote & ~raw).sum()),
                 written_not_cover_reachable=int((wrote & ~raw & r).sum()),
                 written_not_cover_most_share=float(share[card][wrote & ~raw].max()) if (wrote & ~raw).any() else 0.0,
                 least_share_in_cover=float(share[card][cov].min()),
                 cover_on_other=int((raw & other[card]).sum()))
        assert f["kept"] == f["untrimmed"] - f["trimmed"]
        assert f["cover_on_other"] == 0, "%s: a cover pixel is a label, ink or a wall's outline" % card
        assert f["least_share_in_cover"] >= ehart.COVER_T
        assert f["written_not_cover_most_share"] < ehart.COVER_T, "%s: a pixel that is mostly stroke is not cover" % card
        if card == "vga":
            assert f["cover_not_written"] == 0, "vga: %d cover pixels the strokes did not write" % f["cover_not_written"]
            names, counts = np.unique(grp[plate[cov]], return_counts=True)
            f["colours"] = {str(n): int(c) for n, c in zip(names, counts)}
            fr = wrote & ~raw & r
            names, counts = np.unique(grp[plate[fr]], return_counts=True)
            f["fringe_colours"] = {str(n): int(c) for n, c in zip(names, counts)}
        else:
            f["cover_lit"] = int((cov & (plate != 0)).sum())
        out[card] = f
    # the trim, asked another way: at centres and frames drawn at random, the ball lies on the
    # same pixels of the trimmed layer as of the untrimmed one
    rng = np.random.default_rng(8088)
    ys, xs = np.nonzero(M["free"])
    for card in CARDS:
        raw, cov = M["raw"][card], M["cover"][card]
        n = bad = on = 0
        for j in rng.integers(0, len(ys), 60000):
            y, x = int(ys[j]), int(xs[j])
            mask, hot = M["frames"][card][int(rng.integers(0, len(M["frames"][card])))]
            if card == "herc":
                x, y = 2 * x, int(rng.integers(y * HL // H, -(-(y + 1) * HL // H)))
            x0, y0 = x - hot[0], y - hot[1]
            if x0 < 0 or y0 < 0 or x0 + mask.shape[1] > raw.shape[1] or y0 + mask.shape[0] > raw.shape[0]:
                continue
            a = raw[y0:y0 + mask.shape[0], x0:x0 + mask.shape[1]] & mask
            b = cov[y0:y0 + mask.shape[0], x0:x0 + mask.shape[1]] & mask
            n += 1
            on += bool(a.any())
            bad += not np.array_equal(a, b)
        assert bad == 0, "%s: the trim took a pixel a ball lies on (%d of %d places)" % (card, bad, n)
        out[card]["trim_sample"] = [n, on]
    for card in CARDS:
        f = out[card]
        say("  %-4s check: %d cover pixels, each over half stroke (the least %.2f)%s; no label, ink or outline among them; "
            "%d more pixels the strokes changed are under half stroke (the most %.2f), %d of them where a ball can lie; "
            "the trim took nothing from under the ball at %d places (%d of them on cover)" % (
                card, f["kept"], f["least_share_in_cover"],
                " and each one a pixel the strokes changed" if card == "vga" else
                " (%d lit, %d dark)" % (f["cover_lit"], f["kept"] - f["cover_lit"]),
                f["written_not_cover"], f["written_not_cover_most_share"], f["written_not_cover_reachable"],
                f["trim_sample"][0], f["trim_sample"][1]))
    return out


def props_on_cover(cover):
    """card -> {prop id: cover pixels that one of its poses changes}, from art/props as it stands
    (sim/props.py writes it AFTER the plates, so this is a figure, not a check). Where a pose
    differs from the plate under a cover bit, what stays under the ball is the POSE's pixel: the
    engine and the page both leave what is on the screen, not the bare plate."""
    d = os.path.join(ART, "props")
    if not os.path.exists(os.path.join(d, "props.json")):
        return None
    with open(os.path.join(d, "props.json")) as f:
        props = json.load(f)["props"]
    out = {c: {} for c in CARDS}
    for card in CARDS:
        for r in props:
            path = os.path.join(d, "%s-%s.png" % (r["id"], card))
            if not os.path.exists(path):
                continue
            a = np.array(Image.open(path))
            b = r["herc"] if card == "herc" else r
            x, y, w, h = b["x"], b["y"], b["w"], b["h"]
            if a.shape[0] != h or a.shape[1] % w:
                continue
            c = cover[card][y:y + h, x:x + w]
            ch = np.zeros_like(c)
            for k in range(1, a.shape[1] // w):
                ch |= a[:, k * w:(k + 1) * w] != a[:, :w]
            if (c & ch).any():
                out[card][r["id"]] = int((c & ch).sum())
    return out


def write(L=None, cv=None, say=print, check=True):
    """Make the layer, check it, write art/eh-cover-*.png and art/eh-cover.json. Returns {file: bytes}."""
    M = make(L, cv)
    V = verify(M, say) if check else None
    sizes, cards = {}, {}
    for card in CARDS:
        m = M["cover"][card]
        path = os.path.join(ART, FILE[card])
        Image.fromarray(m.astype(np.uint8) * 255).convert("1").save(path, optimize=True)
        assert np.array_equal(np.array(Image.open(path)) != 0, m)
        sizes[FILE[card]] = os.path.getsize(path)
        f = figures(m, card)
        raw = M["raw"][card]
        r, rm = M["reach"][card]
        f.update(file=FILE[card], plate=PLATE[card], plate_md5=md5(M["plates"][card]),
                 size=[int(m.shape[1]), int(m.shape[0])], pixels_a_byte_address=ADDR[card],
                 bits_md5=md5(np.packbits(m, axis=1)),
                 untrimmed=dict(pixels=int(raw.sum()), rect=figures(raw, card)["rect"]),
                 trimmed=int((raw & ~rm).sum()), kept_by_the_margin=int((raw & rm & ~r).sum()))
        if V:
            f["check"] = V[card]
        cards[card] = f
    doc = dict(
        note="Written by sim/ffcover.py (ehart.py runs it); do not edit. eh-cover-<card>.png is one bit a pixel of that "
             "card's plate, 1 = COVER: while the ball is on the floor (the model's level 0) a pixel of its frame on a "
             "cover bit is not drawn - the plate's pixel stays. On the ramp (level 1) the ball is drawn whole.",
        holds="the ramp's two rails from %g units past its mouth, the wire's hoops, the two wires to %g units short of "
              "their end; a pixel is cover when at least %g of it is one of those strokes" % (
                  ehart.RAMP_LIFT, ehart.RAMP_LAND, ehart.COVER_T),
        rect="[x0, y0, x1, y1): x1 and y1 are one past the last. address_columns the same in byte addresses "
             "(pixels_a_byte_address pixels each). plate_md5 is of the plate's pixels, one byte each, row by row; "
             "bits_md5 of the layer packed 8 pixels a byte, the leftmost the top bit, row by row.",
        trim="a cover pixel no roll or blur frame of a floor ball can lie on is left out (the level-0 map; "
             "ball/ffball.py's frames), with %d pixel kept round what they reach" % MARGIN,
        threshold=ehart.COVER_T, ramp_lift=ehart.RAMP_LIFT, ramp_land=ehart.RAMP_LAND, margin=MARGIN, cards=cards)
    path = os.path.join(ART, "eh-cover.json")
    with open(path, "w") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    sizes["eh-cover.json"] = os.path.getsize(path)
    for card in CARDS:
        c = cards[card]
        say("  %-4s cover: %d pixels (%d before the trim: %d taken, %d kept by the margin), x %d to %d, lines %d to %d; "
            "%d lines, %d byte addresses of %d pixels (columns %d to %d, %d a line at most), %d spans (%d a line at most)" % (
                card, c["pixels"], c["untrimmed"]["pixels"], c["trimmed"], c["kept_by_the_margin"], c["rect"][0],
                c["rect"][2] - 1, c["rect"][1], c["rect"][3] - 1, c["lines"], c["addresses"], ADDR[card],
                c["address_columns"][0], c["address_columns"][1] - 1, c["most_addresses_a_line"], c["spans"],
                c["most_spans_a_line"]))
    pc = props_on_cover(M["cover"])
    if pc is not None:
        say("  cover pixels that a prop's pose changes (art/props as it stands; there the pose's pixel is what stays): " +
            "; ".join("%s %s" % (c, ", ".join("%s %d" % kv for kv in sorted(pc[c].items())) or "none") for c in CARDS))
    write.last = M
    return sizes


def load(card):
    """A card's layer as the engine reads it: (bool array, its record in eh-cover.json)."""
    with open(os.path.join(ART, "eh-cover.json")) as f:
        rec = json.load(f)["cards"][card]
    m = np.array(Image.open(os.path.join(ART, rec["file"]))) != 0
    assert md5(np.packbits(m, axis=1)) == rec["bits_md5"], "art/%s is not the layer eh-cover.json describes" % rec["file"]
    return m, rec


# ----------------------------------------------------------------- pictures --
def compose(card, plate, cov, ball, x, y, level=0, covered=True, blur=None, pole=0):
    """Draw the card's ball into `plate` (in place) with its centre at world pixel x, line y - as
    the engine composes it: whole, or (on the floor, `covered`) without the pixels on cover."""
    import ffball
    if card == "herc":
        fr = ball.hblur[blur][0] if blur is not None else ffball.herc_of(ball, ball.poles[pole])
        if blur is not None:
            g, _ = ffball.blur_geo(blur, W=ffball.HBW, H=ffball.HBH, R=ffball.HR, aspect=ffball.HASPECT,
                                   e=2 * ffball.BLUR_E, hh=ffball.HH / 2)
            hot = (2 * (int(g.centre[0]) // 2), int(g.centre[1]))
        else:
            hot = (2 * (ffball.HW // 4), ffball.HH // 2)
        x, y = 2 * x, -(-(y * HL - 300) // H)
    else:
        fr = ball.blur[blur][0] if blur is not None else ball.frames[pole]
        hot = tuple(ball.bhot[blur]) if blur is not None else (ffball.BW // 2, ffball.BH // 2)
        if card == "cga":
            fr = ffball.cga_frame(ball.bgeo[blur] if blur is not None else ball.geo, ball.skin, fr)
        else:
            fr = np.where(fr == 255, 255, fr + ehart.BALL0).astype(np.uint8)
    fr = np.asarray(fr)
    x0, y0 = x - hot[0], y - hot[1]
    v = plate[y0:y0 + fr.shape[0], x0:x0 + fr.shape[1]]
    m = fr != 255
    if covered and level == 0:
        m &= ~cov[y0:y0 + fr.shape[0], x0:x0 + fr.shape[1]]
    v[m] = fr[m]
    return int(m.sum()), int((fr != 255).sum())


# the ball put at places a floor ball can be (a place that is not one is moved to the nearest), a stretch of rail a picture:
# (name, what it shows, the window x0 y0 x1 y1 in world pixels and lines, [(x, line, level, blur direction or None)])
SHOTS = [
    ("first-leg", "under the ramp's first leg: its left rail (the mouth's long guide) and its right, by the feed lane",
     (188, 184, 292, 340), [(222, 296, 0, None), (247, 214, 0, None), (265, 206, 0, None), (258, 326, 0, None), (236, 252, 0, 5)]),
    ("bends", "under the ramp's top right bend and its top",
     (176, 112, 280, 216), [(214, 124, 0, None), (232, 152, 0, None), (252, 176, 0, None), (196, 146, 0, None), (262, 200, 0, None)]),
    ("top", "under the ramp's top, and where the rails become the wire",
     (40, 100, 176, 204), [(150, 124, 0, None), (118, 136, 0, None), (92, 126, 0, None), (72, 146, 0, 1), (58, 180, 0, None)]),
    ("wire", "under the wire return: in the left orbit lane and beside its guide",
     (0, 216, 104, 320), [(18, 236, 0, None), (41, 252, 0, None), (20, 280, 0, 2), (40, 300, 0, None)]),
    ("drop", "the wire's end: its last units are on the deck, and a ball it has just set down is whole",
     (0, 392, 104, 496), [(19, 408, 0, None), (41, 420, 0, None), (41, 462, 0, None), (33, 440, 1, None)]),
    ("mouth", "the mouth: the sill, the posts and each rail's first 16 units are on the deck - a ball going in is whole",
     (176, 284, 280, 388), [(204, 320, 0, None), (232, 348, 0, None), (252, 340, 0, None), (212, 302, 0, None)]),
    ("on-the-ramp", "a ball ON the ramp (level 1) is drawn whole, wherever it is",
     (176, 112, 280, 300), [(258, 262, 1, None), (251, 204, 1, None), (228, 152, 1, None), (190, 134, 1, 4)]),
]
PIC_SCALE = dict(vga=(4, 4.8), cga=(4, 4.8), herc=(2, 4.8 * H / HL))


def card_rgb(card, a, ball, cv):
    """A card's picture in the colours its tube shows (the VGA's ball in the probe's own sixteen)."""
    if card == "vga":
        pal = ehart.palette(cv).astype(np.uint8)
        pal[ehart.BALL0:ehart.BALL0 + 16] = np.asarray(ball.skin.pal, np.uint8)[:16]
    elif card == "cga":
        pal = np.array(Image.open(os.path.join(ART, PLATE[card])).getpalette()[:12], np.uint8).reshape(4, 3)
    else:
        pal = np.array([(0, 0, 0), (255, 255, 255)], np.uint8)
    return pal[a]


def nearest_free(free, x, y):
    """The place a floor ball's centre can be that is nearest (x, y) - (x, y) itself if it can be there."""
    if free[y, x]:
        return x, y
    ys, xs = np.nonzero(free[max(0, y - 20):y + 21, max(0, x - 20):x + 21])
    k = int(np.argmin((xs - min(x, 20)) ** 2 + ((ys - min(y, 20)) * 1.2) ** 2))
    return int(xs[k]) + max(0, x - 20), int(ys[k]) + max(0, y - 20)


def magnify(rgb, sx, sy):
    rows = np.minimum((np.arange(int(round(rgb.shape[0] * sy))) / sy).astype(int), rgb.shape[0] - 1)
    return np.repeat(rgb[rows], sx, 1)


def pictures(M, say=print):
    """sim/cover-<card>-<stretch>.png: each stretch with the ball as the engine draws it today
    (left) and with the cover (right), at the owner's scale - 4 by 4.8 a world pixel."""
    from PIL import ImageDraw
    ball, free = M["ball"], M["free"]
    wrote = []
    for card in CARDS:
        shots = SHOTS if card == "vga" else [s for s in SHOTS if s[0] in ("first-leg", "wire")]
        for name, what, (x0, y0, x1, y1), balls in shots:
            panes, counts = [], []
            for covered in (False, True):
                p = M["plates"][card].copy()
                for i, (x, y, level, blur) in enumerate(balls):
                    if not level:
                        x, y = nearest_free(free, x, y)
                    counts.append(compose(card, p, M["cover"][card], ball, x, y, level, covered, blur, pole=(17 * i + 3) % 128))
                if card == "herc":
                    c = p[y0 * HL // H:y1 * HL // H, 2 * x0:2 * x1]
                else:
                    c = p[y0:y1, x0:x1]
                panes.append(magnify(card_rgb(card, c, ball, M["cv"]), *PIC_SCALE[card]))
            gap = np.full((panes[0].shape[0], 12, 3), 255, np.uint8)
            img = Image.fromarray(np.concatenate([panes[0], gap, panes[1]], 1))
            cap = Image.new("RGB", (img.size[0], img.size[1] + 30), (255, 255, 255))
            cap.paste(img, (0, 30))
            d = ImageDraw.Draw(cap)
            d.text((4, 2), "%s: %s" % (card.upper(), what), fill=(0, 0, 0))
            d.text((4, 15), "left: as drawn today      right: with the cover layer (level-0 balls only)", fill=(0, 0, 0))
            path = os.path.join(HERE, "cover-%s-%s.png" % (card, name))
            cap.save(path, optimize=True)
            n = len(balls)
            cut = [counts[n + i][1] - counts[n + i][0] for i in range(n)]
            wrote.append(path)
            say("  %s: ball pixels under cover %s" % (os.path.basename(path), cut))
    return wrote


def main():
    ap = argparse.ArgumentParser(description="The cover layer: what a ball on the floor is drawn under.")
    ap.add_argument("--pictures", action="store_true", help="also write sim/cover-*.png")
    a = ap.parse_args()
    sizes = write()
    for k, v in sizes.items():
        print("%-20s %8d bytes" % (k, v))
    if a.pictures:
        pictures(write.last)


if __name__ == "__main__":
    main()
