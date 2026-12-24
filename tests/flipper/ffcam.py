#!/usr/bin/env python3
"""Floppy Flipper's camera, as a MODEL: the owner's DEAD ZONE rule
(docs/plans/floppy-flipper/sim/CAMERA.md, which is sim/ffui.js moveCamera in
its mode 1) in CARD lines with the table file's constants
(tools/fftable.py card_desc), step for step as apps/flipper/ffeng.asm
ffe_camera has it (FLIPPER-SPEC 49).

Not a suite row of its own (its verdict is flipper-camera-<card>'s). tests/flipper/ffe2.py --camera replays a game through the
guest's frame, gives this model what the guest's camera was given on each
image (the line, the ball's speed, whether a ball is in play, a clip's line)
and requires the same top line back - so the port is held to the rule image
by image, and the rule's own promises (the ball in the view, no turning back
inside TURN, no step over the card's top speed) are counted on what the
guest did.

    python3 tests/flipper/ffcam.py [images]     # the rule alone, on the model's
                                                # autoplay: no emulator
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIG = 0xFFFF


def new(d):
    """The camera as a new game has it: at the table's foot, never moved."""
    return dict(cam=d["maxline"], dir=0, since=0)


def _sgn(v):
    return (v > 0) - (v < 0)


def _move_to(c, t, sp):
    """THE MOVE (the rule's step 3; ffui.js moveCameraTo): the card's top
    speed that way, the last step whatever is left, none against the last
    move inside TURN."""
    dist = t - c["cam"]
    dr = _sgn(dist)
    if not dr:
        return
    if c["dir"] and dr != c["dir"] and c["since"] < sp["turn"]:
        return
    c["cam"] += dr * min(abs(dist), sp["up"] if dr < 0 else sp["dn"])
    c["dir"], c["since"] = dr, 0


def speeds(d, rate2, fine=False):
    """The card's speeds in force: at every refresh with the fine scroll by lines
    and not by rows (FLIPPER-SPEC 101.4)."""
    return d["cam3" if fine else "cam2"] if rate2 else d["cam1"]


def step(d, c, line, av, up, playing, clip=None, rate2=False, fine=False):
    """One image. line: the ball's card line, or the line a held ball will
    next appear on; av: the ball's speed, 1/256 line an image, and up: it is
    rising; playing: a ball is in play; clip: the line the clip's camera
    answered, or None. -> the view's top line. c["why"] says which of the
    rule's steps made the move (for the checks)."""
    sp = speeds(d, rate2, fine)
    rowl, top, bot, view = sp["row"], d["top"], d["maxline"], d["view"]
    c["why"] = ""
    if c["since"] < BIG:
        c["since"] += 1
    if clip is not None:                                  # 1
        c["why"] = "clip"
        _move_to(c, clip, sp)
        return c["cam"]
    cam = c["cam"]
    on = line - cam
    if not playing:                                       # 3
        t = cam
        if on < d["zt"]:
            t = (line - d["zt"]) // rowl * rowl
        elif on > d["zb"]:
            t = -(-(line - d["zb"]) // rowl) * rowl
        c["why"] = "held"
        _move_to(c, max(top, min(bot, t)), sp)
        return c["cam"]
    S = sp["s"]
    dd = on - d["zt"] if on < d["zt"] else (on - d["zb"] if on > d["zb"] else 0)
    a = abs(dd)
    stp, must = 0, False
    if a >= S[0]:                                         # 5
        i = 0
        while i < 3 and av > (S[i + 1] - 1) * 256:
            i += 1
        if i < 3 and S[i] * 256 < av:
            i += 1
        while S[i] > a:
            i -= 1
        stp = -S[i] if dd < 0 else S[i]
        c["why"] = "zone"
    if on < d["near"]:                                    # 6
        stp, must, c["why"] = -S[3], True, "edge"
    elif on >= view - d["near"]:
        stp, must, c["why"] = S[3], True, "edge"
    if up and av > sp["fastu"] * 256 and on < d["edgeu"]:   # 7
        stp, must, c["why"] = -sp["up"], True, "chase"
    elif not up and av > sp["fastd"] * 256 and on >= view - d["edged"]:
        stp, must, c["why"] = sp["dn"], True, "chase"
    if stp and c["dir"] and _sgn(stp) != c["dir"] and c["since"] < sp["turn"]:   # 8
        if must and av > sp["tv"] * 256 and up == (stp < 0):
            c["why"] += " turned"
        else:
            stp = 0
    n = max(top, min(bot, cam + stp))                     # 9
    if n < cam and d["slack"] and cam - n > d["slack"] and line - n < d["topg"]:
        n = cam - d["slack"]                              # (the ring's: FLIPPER-SPEC 7)
    if n != cam:
        c["dir"], c["since"] = _sgn(n - cam), 0
    if line < n - d["cut"] or line >= n + view + d["cut"]:
        n = max(top, min(bot, (line - view // 2) // d["rowl"] * d["rowl"]))
        c["why"] = "cut"
    c["cam"] = n
    return n


def top_speed(d, rate2=False):
    sp = d["cam2"] if rate2 else d["cam1"]
    return max(sp["up"], sp["dn"])


class Judge:
    """The rule's promises, counted over a run of images: the ball's line in
    the view on every image a ball is in play; no move against the last move
    inside TURN images but by step 8's exception; no move over the card's
    top speed that way but step 9's cut."""

    def __init__(self, d, rate2=False, fine=False):
        self.d, self.sp = d, speeds(d, rate2, fine)
        self.play = self.out = self.worst = self.rev = self.turned = self.fast = self.cuts = 0
        self.images = self.moves = 0
        self.last, self.at = 0, -BIG
        self.hist = {}
        self.said = []

    def image(self, i, cam0, cam, line, playing, why):
        d, sp = self.d, self.sp
        self.images += 1
        mv = cam - cam0
        self.hist[mv] = self.hist.get(mv, 0) + 1
        if mv:
            self.moves += 1
            sg = _sgn(mv)
            if why == "cut":
                self.cuts += 1
            else:
                if abs(mv) > (sp["up"] if mv < 0 else sp["dn"]):
                    self.fast += 1
                    self.said.append("image %d: the view moved %d lines" % (i, mv))
                if self.last and sg != self.last and i - self.at < sp["turn"]:
                    if "turned" in why:
                        self.turned += 1
                    else:
                        self.rev += 1
                        self.said.append("image %d: the view turned back %d images after its last move (%s)"
                                         % (i, i - self.at, why))
            self.last, self.at = sg, i
        if playing:
            self.play += 1
            on = line - cam
            if on < 0 or on >= d["view"]:
                self.out += 1
                self.worst = max(self.worst, -on if on < 0 else on - d["view"] + 1)
                if self.out <= 4:
                    self.said.append("image %d: the ball's line is %d of a view of %d" % (i, on, d["view"]))

    def report(self):
        h = self.hist
        return ("%d images, a ball in play on %d: its line out of the view on %d (worst %d lines); "
                "the view moved on %d, turned back inside TURN %d times by step 8's exception and %d "
                "against the rule; %d moves over the top speed; %d cuts\n       lines an image: %s"
                % (self.images, self.play, self.out, self.worst, self.moves, self.turned, self.rev,
                   self.fast, self.cuts, "  ".join("%d: %d" % (k, h[k]) for k in sorted(h))))

    def ok(self):
        return not (self.rev or self.fast)


# the model's autoplay, an image at a time, as the camera is given it
RECORD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
rate, images, per, seed = (int(v) for v in sys.argv[2:6])
out, left = [], images
while left > 0:
    S = checks.new_sim(K=ffsim.build_constants(rate))
    A = checks.Auto(S, seed=seed)
    over = 0
    while left > 0 and over < 60:
        k = A.keys()
        for j in range(per):
            S.step(k)
        y = S.y
        if S.state == ffsim.ST_WORM:
            y = S.T["worms"][S.worm_to]["y"]
        elif S.state == ffsim.ST_DRAINED or (S.state == ffsim.ST_HOLE and S.hole_serve):
            y = S.T["plunger"]["rest_y"]
        out.append([y, S.vy, int(S.state == ffsim.ST_PLAY)])
        over += S.state == ffsim.ST_OVER
        left -= 1
    seed += 1
json.dump(out, sys.stdout)
"""


def alone(card, images, rate2=False, seed=11, fine=False):
    """The rule on the model's own autoplay, no guest: -> a Judge."""
    sys.path.insert(0, str(ROOT / "tools"))
    import fftable as T
    d = T.card_desc(card)
    rate = T.RATES[card]
    per = rate // T.FPS[card] // (2 if rate2 else 1)
    rows = json.loads(subprocess.run(
        [sys.executable, "-c", RECORD, str(ROOT / "docs/plans/floppy-flipper/sim"), str(rate),
         str(images), str(per), str(seed)], check=True, capture_output=True, text=True).stdout)
    c, j = new(d), Judge(d, rate2, fine)
    for i, (y, vy, playing) in enumerate(rows):
        line = ((y >> 8) * d["yk"]) >> 16
        av = (abs(vy) * per * d["yk"]) >> 16 if playing else 0
        cam0 = c["cam"]
        step(d, c, line, av, vy < 0, playing, rate2=rate2, fine=fine)
        j.image(i, cam0, c["cam"], line, playing, c["why"])
    return j


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
    for card in ("vga", "cga", "herc"):
        for r2, fine in ((False, False), (True, False), (True, True)):
            j = alone(card, n, r2, fine=fine)
            print("==== %s, the ball at %s refresh%s: %s" % (card, "every" if r2 else "half", ", the fine scroll" if fine else "", j.report()))
            for line in j.said[:6]:
                print("       " + line)
