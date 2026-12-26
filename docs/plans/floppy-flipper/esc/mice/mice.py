#!/usr/bin/env python3
"""ESCAPEMENT's mice and the post they live in, six ways: OPTIONS, not the table.

    python3 docs/plans/floppy-flipper/esc/mice/mice.py SCRATCH [KEY ...]   # SCRATCH/KEY.npz, SCRATCH/KEY-none.npz

../../clockwork/tower/escapement.py is imported and not changed: its painter `mice` is replaced for one build.
MICE.md says what each option is, what was wrong, and how it is proved.

THE FIX, in every option. A mouse is drawn by writing five colours, so each of its pixels must already be, when the
mouse is away, a colour one of the five can stand for. The table had them all stand for black, which is why a black
square lay on the floor. Here the mouse is cut where the wood ends: what is behind that line stands in the hole and is
black when he has gone (ONE history, `H`); what is in front stands on a SHELF of one flat colour and is that colour when
he has gone (four histories: fur, shade, pink, whiskers). Fifteen entries for three mice, as before. For it: he comes
two pixels further out, so that his whole ear is over the shelf; his outline inside the hole is the hole itself; and the
23 sparks of his leap are gone.
"""
import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "clockwork", "tower"))
import escapement as M  # noqa: E402

E, TK, ASP = M.E, M.TK, M.ASP
rc, slide, oak = M.rc, M.slide, M.oak
X0, X1, Y0, Y1 = 143, 184, 150, 246                                     # the ground these options draw on: world pixels
TOP = [166 + 22 * k for k in range(3)]                                  # row 0 of each mouse's window
AT, EDGE = 153, 159                                                     # his column 0, and the first column in front of the wood
ART = [r.ljust(24, ".") for r in M.MOUSE.split()]


def ix(name, k):
    """A colour of a ramp, by its place: its index in the picture."""
    return E.RAMP0[name] + k


def pixels():
    """The mouse's pixels by history: H in the hole; L fur, D shade, P pink, W whiskers on the shelf."""
    out = {q: [] for q in "HLDPW"}
    for j, row in enumerate(ART):
        for i, ch in enumerate(row):
            if ch == ".":
                continue
            if AT + i >= EDGE:
                out["D" if ch == "K" else ch].append((AT + i, j + 1))
            elif ch in "LK":                                            # (his outline, in there, is the dark)
                out["H"].append((AT + i, j + 1))
            else:
                assert ch == "D", (i, j, ch)
    out["W"] = [(AT + i, j + 1) for j, i in M.TWITCH]
    return out


FUR, SHADE, HOT, WHITE = [tuple(255 * v for v in c) for c in ((0.72, 0.74, 0.80), (0.42, 0.44, 0.52), (1.0, 0.62, 0.62), (0.95, 0.97, 1.0))]
POSES = ("away", "look", "sniff", "leap", "stir")                       # the first four are the table's own; "stir": only what is in the hole


def histories(hole, shelf):
    """Five colours a pose, for H L D P W."""
    h, s = E.TABLE[hole], E.TABLE[shelf]
    back, dim = tuple(0.91 * v for v in FUR), tuple(0.34 * v for v in FUR)      # the wood's shade is on what is still inside
    return [[h, s, s, s, s], [back, FUR, SHADE, HOT, s], [back, FUR, SHADE, HOT, WHITE], [FUR, WHITE, FUR, HOT, WHITE], [dim, s, s, s, s]]


class Ground:
    """World pixels, by index. -1 is what the table has there."""
    def __init__(self):
        self.a = np.full((M.H, M.W), -1, np.int16)
        self.sh = np.zeros((M.H, M.W), np.float32)                      # shadow on what is left

    def box(self, x0, y0, x1, y1, c):
        """Columns x0..x1, rows y0..y1, both ends in."""
        self.a[y0:y1 + 1, x0:x1 + 1] = c

    def cols(self, x0, y0, y1, cs):
        for k, c in enumerate(cs):
            if c is not None:
                self.a[y0:y1 + 1, x0 + k] = c

    def rows(self, x0, x1, y0, cs):
        for k, c in enumerate(cs):
            if c is not None:
                self.a[y0 + k, x0:x1 + 1] = c

    def art(self, x, y, rows, key):
        for j, r in enumerate(rows.split()):
            for i, ch in enumerate(r):
                if ch in key:
                    self.a[y + j, x + i] = key[ch]

    def shade(self, x0, y0, x1, y1, k):
        v = self.sh[y0:y1 + 1, x0:x1 + 1]
        np.maximum(v, k, out=v)

    def put(self, t):
        big = lambda m: np.repeat(np.repeat(m, 2, 0), 2, 1)              # noqa: E731
        sl = (slice(2 * Y0, 2 * Y1), slice(2 * X0, 2 * X1))
        w = (slice(Y0, Y1), slice(X0, X1))
        t.paint(sl, big(self.sh[w]), (0, 0, 0.02))
        m = self.a[w] >= 0
        c = np.array(E.TABLE, np.float32)[np.maximum(self.a[w], 0)] / 255.0
        t.paint(sl, big(m).astype(np.float32), big(c), cover=True)
        t.lab[w][m] = 0


def mouth(g, k, rim=None, x0=153):
    """The hole: a clean dark arch in the wood, on its side, open to the shelf. rim: (above, behind, below) or None."""
    y0, y1 = TOP[k] + 1, TOP[k] + 16
    inset = (3, 1, 1) + (0,) * 10 + (1, 1, 3)                             # how far in the dark begins, row by row
    if rim:
        up, back, down = rim
        g.box(x0 + 2, y0 - 1, EDGE - 1, y0 - 1, up)
        g.box(x0 + 2, y1 + 1, EDGE - 1, y1 + 1, down)
        for j, q in enumerate(inset):
            g.box(x0 - 1 + max(0, q - 1), y0 + j, x0 + q - 1, y0 + j, up if j < 2 else down if j > 13 else back)
    for j, q in enumerate(inset):
        g.box(x0 + q, y0 + j, EDGE - 1, y0 + j, 0)


# ================================================================== the options ==
PIERS = ((183, 188), (205, 210))                                         # the wood between the holes


def I(k): return ix("iron", k)                                           # noqa: E743,E704
def OA(k): return ix("oak", k)                                           # noqa: E704
def BR(k): return ix("brass", k)                                         # noqa: E704
def CU(k): return ix("copper", k)                                        # noqa: E704
def WA(k): return ix("wall", k)                                          # noqa: E704


def slab(g, c=None, x1=176, y0=160, y1=232, seams=True):
    """The floor itself, plain: slate laid along the post, a joint between one mouse and the next."""
    c = I(2) if c is None else c
    g.box(EDGE, y0, x1, y1, c)
    g.rows(EDGE, x1, y0 - 1, (I(0), I(3)))
    g.box(EDGE, y1 + 1, x1, y1 + 1, I(0))
    if seams:
        for y in (186, 208):
            g.rows(EDGE, x1, y - 1, (I(0), I(3)))
    return c


def cast(g):
    """The post's own shadow on the shelf, where no mouse stands."""
    for y0, y1 in ((160, 166),) + PIERS + ((227, 232),):
        g.box(EDGE, y0, EDGE + 1, y1, I(0))


def lipline(g, x=177, y0=158, y1=214):
    """The rolled brass edge of the pit, where the shelf goes out over it."""
    g.cols(x, y0, y1, (BR(2), BR(1), 0))
    g.box(x, y1 + 1, x, 233, I(0))                                       # below that it is floor again: a joint
    g.box(166, y0, x, y0, BR(2))


def old_board(t, g):
    """The table's own strip of wood, as it is painted there."""
    sl = E.mwin(136, 152, 184, 244)
    X, Y = E.XM[sl], E.YM[sl]
    d = E.sd_box(X, Y, 150, 160.4 * ASP, 158.6, 234.0 * ASP)
    t.paint(sl, E.aa(d - 0.9), (0.01, 0.01, 0.02), cover=True)
    t.paint(sl, E.aa(d), oak(t, X, Y, Y, X, 0.80, sl), cover=True)
    t.paint(sl, E.aa(np.abs(X - 150.9) - 0.7) * E.aa(d), rc("oak", 1.0) * 1.25, cover=True)
    t.paint(sl, E.aa(np.abs(X - 157.6) - 0.6) * E.aa(d), rc("oak", 0.30), cover=True)


def fixed(t, g):
    s = slab(g)
    cast(g)
    lipline(g)
    for k in range(3):
        mouth(g, k, (BR(3), BR(4), BR(5)))
    return s


def grain(g, x0, x1, y0, y1, every=7, c=None):
    """A few long marks down a piece of oak: the same ones each time."""
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            if (y * 5 + x * x * 11 + (y // every) * 3) % 23 < 2 and g.a[y, x] == g.a[y, x0]:
                g.a[y, x] = c


def step(t, g):
    """A skirting board with its moulding, and the oak tread before it, between two blocks."""
    s = OA(1)
    g.box(EDGE, 160, 176, 233, s)
    g.cols(176, 160, 233, (OA(3), OA(2), 0, 0))                          # the nosing, out over the pit
    for y in (186, 208):
        g.rows(EDGE, 176, y - 1, (0, OA(2)))
    g.cols(150, 160, 233, (OA(3), OA(4), OA(3), OA(3), OA(3), OA(1), OA(4), OA(2), OA(0)))
    grain(g, 153, 154, 160, 233, c=OA(2))
    for y0, y1 in PIERS:
        g.box(EDGE, y0, EDGE, y1, OA(0))
    for y in (158, 228):                                                  # the blocks it stops against
        g.rows(149, 178, y, (OA(4), OA(3), OA(3), OA(2), OA(0), 0))
        g.box(149, y, 149, y + 4, OA(4))
        g.box(178, y + 1, 178, y + 4, OA(1))
        for x in (154, 168):
            g.box(x, y + 2, x, y + 2, BR(6))
            g.box(x, y + 3, x, y + 3, OA(1))
    g.shade(151, 234, 180, 236, 0.55)
    for k in range(3):
        mouth(g, k, (OA(1), OA(2), BR(5)))
    return s


def pillar(t, g):
    """A turned pillar off a clock case, a brass ring between one hole and the next, its cap and foot screwed to the slate."""
    s = slab(g)
    lipline(g)
    g.cols(150, 162, 231, (OA(1), OA(3), OA(4), OA(4), OA(3), OA(3), OA(2), OA(1), OA(0)))
    g.cols(EDGE, 162, 231, (I(0),))
    for y0, y1 in PIERS:
        for y, c in ((y0 + 1, 5), (y0 + 2, 6), (y0 + 3, 4), (y0 + 4, 2)):
            g.cols(150, y, y, (BR(c - 1), BR(c), BR(min(7, c + 1)), BR(c), BR(c - 1), BR(c - 1), BR(max(0, c - 2)), BR(max(0, c - 3)), BR(0), I(0)))
    for y, turn in ((157, 1), (228, 0)):
        prof = ((149, 160, 6), (149, 160, 4), (150, 159, 2), (149, 160, 5), (150, 159, 3), (151, 158, 1))
        for j, (a, b, c) in enumerate(prof if turn else prof[2::-1] + prof[3:]):
            for x in range(a, b + 1):
                q = c - (x > a + 5) - (x > a + 8) + (x == a + 2)
                g.a[y + j, x] = BR(max(0, min(7, q)))
    for x, y in ((163, 162), (173, 162), (163, 230), (173, 230)):          # and the slab is screwed down
        g.art(x, y, "ab bc", dict(a=I(6), b=I(4), c=I(0)))
    g.shade(151, 234, 163, 236, 0.5)
    for k in range(3):
        mouth(g, k, (BR(2), BR(3), BR(5)))
        g.box(EDGE, TOP[k] + 1, EDGE, TOP[k] + 16, s)
    return s


def beam(t, g):
    """The end of one of the tower's own timbers, strapped to the floor with iron; the rail lies over its foot."""
    s = slab(g, seams=False)
    lipline(g)
    g.cols(150, 158, 240, (OA(4), OA(3), OA(3), OA(2), OA(3), OA(3), OA(3), OA(2), OA(0), I(0), I(0)))
    grain(g, 152, 156, 162, 240, 9, OA(1))
    g.rows(150, 158, 157, (OA(4), OA(4), OA(3), OA(1)))                   # its sawn end
    g.art(152, 158, "a.a.a.a", dict(a=OA(2)))
    for y0, y1 in ((160, 163),) + tuple((a + 1, b - 1) for a, b in PIERS) + ((228, 231),):
        g.rows(149, 176, y0, (I(5), I(4), I(3), I(0)))
        g.rows(150, 158, y0, (I(6), I(5), I(4), I(0)))                    # up over the timber
        g.box(159, y0, 159, y0 + 2, I(2))
        for x in (154, 164, 172):
            g.box(x, y0 + 1, x, y0 + 1, WA(4) if x == 154 else I(6))
            g.box(x + 1, y0 + 2, x + 1, y0 + 2, I(0))
    for k in range(3):
        mouth(g, k, (OA(1), OA(3), BR(4)))
        g.box(EDGE, TOP[k] + 1, EDGE + 1, TOP[k] + 16, s)
    return s


def pigeon(t, g):
    """Three pigeon-holes let into the floor, a card in a brass holder on the shelf over each."""
    s = OA(0)
    g.box(149, 157, 178, 233, OA(3))
    g.box(150, 158, 177, 160, OA(3))
    g.box(149, 157, 178, 157, OA(4))
    g.box(149, 157, 149, 233, OA(4))
    g.box(178, 158, 178, 233, OA(1))
    g.box(149, 233, 178, 233, OA(1))
    g.cols(150, 163, 232, (OA(3), OA(3), OA(2), OA(3), OA(3), OA(3), OA(3), OA(2), OA(1)))
    g.box(179, 157, 179, 233, 0)
    for k in range(3):
        y = TOP[k] - 5
        g.box(EDGE, y + 5, 176, TOP[k] + 16, s)
        g.rows(EDGE, 176, y, (OA(4), OA(3), OA(3), OA(3), OA(2), 0))
        g.rows(163, 172, y, (BR(5), WA(2), WA(2), BR(3)))                 # the holder, and what is written on the card
        g.box(163, y, 163, y + 3, BR(5))
        g.box(172, y, 172, y + 3, BR(3))
        for x in range(165, 166 + 2 * k, 2):
            g.box(x, y + 1, x, y + 2, OA(1))
        mouth(g, k, (OA(1), OA(2), OA(4)))
    g.rows(EDGE, 176, 227, (OA(4), OA(3), OA(3), OA(3), OA(2), OA(2)))
    g.shade(151, 234, 182, 236, 0.5)
    return s


def housing(t, g):
    """The iron casing of the wheels beside it: a riveted plate, three brass-lipped ports in it, a deck before them."""
    s = slab(g, seams=False)
    g.cols(176, 158, 230, (I(0), I(5), I(3), 0))
    g.cols(150, 160, 232, (I(5), I(6), I(4), I(4), I(4), I(4), I(4), I(3), I(1), I(0)))
    for y0, n in ((157, 5), (184, 4), (206, 4), (228, 5)):
        g.rows(150, 178, y0, ((I(6), I(5), I(4), I(3), I(0)) if n == 5 else (I(6), I(4), I(3), I(0))))
        for x in (155, 173):
            g.art(x, y0 + 1, "ab .c", dict(a=BR(6), b=BR(3), c=I(0)))
    g.shade(151, 233, 180, 235, 0.5)
    for k in range(3):
        mouth(g, k, (BR(2), BR(3), BR(5)))
        g.box(EDGE, TOP[k] + 1, EDGE, TOP[k] + 16, s)
    return s


OPTIONS = dict(fixed=("The post as it was, mended", fixed), step=("Skirting and step", step), pillar=("Clock-case pillar", pillar),
               beam=("The tower's beam", beam), pigeon=("Pigeon-holes", pigeon), housing=("The wheels' housing", housing))


# ===================================================================== a build ==
def painter(key, none):
    def mice(t, L):
        for k in range(3):                                               # the entries are taken either way
            t.run("mouse%d" % k, 5, [[(0, 0, 0)] * 5] * len(POSES), 600, "state")
        g = Ground()
        if key == "fixed":
            old_board(t, g)
        shelf = OPTIONS[key][1](t, g)
        shelf = (shelf,) * 3 if isinstance(shelf, int) else shelf
        g.put(t)
        px = pixels()
        for k in range(3):
            r = t.runs["mouse%d" % k]
            r["frames"] = histories(0, shelf[k])
            for n, q in enumerate("HLDPW"):
                t.pal[r["start"] + n] = np.array(r["frames"][0][n], np.float32)
                for x, j in px[q]:
                    y = TOP[k] + j
                    want = 0 if q == "H" else shelf[k]
                    assert g.a[y, x] == want, "%s: mouse %d stands on colour %d at %d, %d" % (key, k, g.a[y, x], x, y)
                    if not none:
                        t.lab[y, x] = r["start"] + n
    return mice


def build(key, none=False):
    keep = M.mice
    if key != "original":
        M.mice = painter(key, none)
    try:
        t, L = M.build()
    finally:
        M.mice = keep
    return t, t.index()


SCENES = ("work", "king", "green", "back", "midnight")


def looks(t, idx, pose=(0, 0, 0)):
    """The picture in RGB in each of the five looks, the mice in these poses, everything else at its first frame."""
    out = {}
    for s in SCENES:
        a, b = t.palettes(0, None if s == "work" else s)
        sc = next(q for q in t.scenes if q["id"] == s)
        for k in range(3):
            r = t.runs["mouse%d" % k]
            fr = (sc["runs"].get(r["name"], (r["frames"], 0)) if sc["runs"] else (r["frames"], 0))
            fr = fr["frames"] if isinstance(fr, dict) else fr[0]
            for q in (a, b):
                q[r["start"]:r["start"] + r["n"]] = [E.dac(c) for c in np.clip(fr[pose[k]], 0, 255)]
        out[s] = np.concatenate([a[idx[:312]], b[idx[312:]]])
    return out


def main():
    out, keys = sys.argv[1], sys.argv[2:] or ["original"] + list(OPTIONS)
    os.makedirs(out, exist_ok=True)
    for key in keys:
        for none in (False, True) if key != "original" else (False,):
            t, idx = build(key, none)
            d = dict(idx=idx)
            for name, poses in (("away", (0, 0, 0)), ("look", (1, 1, 1)), ("half", (1, 4, 0)), ("sniff", (2, 2, 2)), ("leap", (3, 3, 3)), ("stir", (4, 4, 4))):
                if key == "original" and name in ("half", "stir"):
                    poses = (1, 3, 0)
                for s, im in looks(t, idx, poses).items():
                    d[name + "_" + s] = im
            if not none and key != "original":
                r = [t.runs["mouse%d" % k] for k in range(3)]
                d["start"], d["frames"] = r[0]["start"], np.array([q["frames"] for q in r])
                d["graded"] = np.array([[next(q for q in t.scenes if q["id"] == s)["runs"]["mouse%d" % k]["frames"] for k in range(3)] for s in SCENES[1:]])
            d["others"] = np.concatenate([np.array(f, np.float32).ravel() for n, q in sorted(t.runs.items()) if not n.startswith("mouse")
                                          for f in [q["start"], q["frames"]] + [v["runs"][n]["frames"] for v in t.scenes[1:] if n in v["runs"]]])
            np.savez_compressed(os.path.join(out, key + ("-none" if none else "")), **d)


if __name__ == "__main__":
    main()
