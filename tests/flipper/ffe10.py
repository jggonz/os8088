#!/usr/bin/env python3
"""Floppy Flipper: ATTRACT MODE held to its rule, image by image
(FLIPPER-SPEC 64; the rule is docs/plans/floppy-flipper/sim/ATTRACT.md).

    python3 tests/flipper/ffe10.py [vga|cga|herc ...] [--images N] [--every K]
    python3 tests/flipper/ffe10.py vga --cost          # the frame's parts, timed

The guest is the SHIPPED engine (build/flipper360.img: the test engine opens
in a game). The launch is stopped before its first frame, and from there the
guest is stopped at the end of EVERY image and read. The rule is worked out
here from sim/attract.json - not from the bytes the engine was given - and
each image must agree:

  the launch     attract runs from the first frame; no step of the model is
                 ever taken (its clock stands), no ball is asked for
  the song       the sound opens with the attract song, before the first
                 frame: no cut is ever queued, and N reopens it (68)
  the view       its line is the rule's on every image: one step of the
                 card's first speed, a rest of exactly HOLD images at each
                 end and nowhere else
  the lamps      what each lamp is asked to show ([ffe_lit]) is its group's
                 step on that image, from the image the group is first set
                 (FFAG_PAY: the entry is spread); every group steps on its
                 beat and only there; every lamp is both lit and dark; at
                 most 4 change on an image once all are set; and what is
                 SHOWN - the pose told to the video module, and on every
                 K-th image the glass itself: a lamp's box on the CGA and the
                 Hercules, its two DAC entries on the VGA - is what the rule
                 had within LAG images
  the picture    every K-th image, the glass against the table at the view's
                 line with each lamp judged on its own (the wheel puts a lamp
                 on the glass a refresh before the image it is counted in)
  the display    the page of words is the rule's (three seconds each, BEST
                 SCORE only once a game has been played); the module's text
                 layer holds exactly those words within a second of a turn
  time           no retrace missed and no frame late
  a game begun   Space held in attract: the view leaves at once by THE MOVE
                 - no step over the card's top speed - and the frame it
                 reaches the plunger's line the model is reset and the frame
                 answers FFX_NEW; the plunger does not charge while that
                 Space is still held, and does when it is pressed again
  and back       a game left to end (its last ball, plunged and not flipped):
                 GAME OVER stands five seconds of images, attract begins by
                 itself from where the view is, keeps the best score and
                 shows its page; Enter starts the next game

It boots MartyPC. Suite rows flipper-attract-<card> (soak). Exit status 1 when
anything is wrong.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffdmd               # noqa: E402

T = ffe1.T
A = T.A
RULE = json.loads((T.PLAN / "sim/attract.json").read_text())
LAG = 4                    # images a lamp on the glass may be behind its want
NLAMP = A["FFJ_NLAMP"]
COLS = A["FFW_COLS"]


def commas(n):
    s, out = str(n), ""
    while len(s) > 3:
        out = "," + s[-3:] + out
        s = s[:-3]
    return s + out


THREE = -1                 # Rule.words: the page of the three best scores


class Rule:
    """sim/ATTRACT.md for one card, from sim/attract.json."""

    def __init__(self, card):
        c = RULE["camera"][card]
        self.top, self.bottom, self.speed = c["top"], c["bottom"], c["speed"]
        self.hold, self.over, self.page = c["hold_images"], c["over_images"], c["page_images"]
        self.groups = RULE["groups"]
        self.pages = RULE["display"]

    def enter(self, cam, lit):
        """Attract begins with the view at `cam` and the lamps as `lit`. The
        pan is one scroll row an image on every card, with the fine scroll or
        without (FLIPPER-SPEC 65)."""
        self.step = self.speed
        self.cam = cam
        self.dir, self.rest = (-1, 0) if cam > self.top else (1, self.hold)
        self.lit = list(lit)
        self.a = 0

    def image(self):
        """One image more. -> lamps that changed."""
        self.a += 1
        if self.rest:
            self.rest -= 1
        else:
            self.cam += self.dir * self.step
            if self.cam <= self.top:
                self.cam, self.dir, self.rest = self.top, 1, self.hold
            elif self.cam >= self.bottom:
                self.cam, self.dir, self.rest = self.bottom, -1, self.hold
        n = 0
        for g in self.groups:
            if self.a < g["pay"]:
                continue
            m = g["steps"][(self.a + g["phase"]) // g["period"] % len(g["steps"])]
            for i, lamp in enumerate(g["lamps"]):
                v = (m >> i) & 1
                n += v != self.lit[lamp]
                self.lit[lamp] = v
        return n

    def words(self, hi):
        p = [x for x in self.pages if x["when"] != "high" or hi]
        i = self.a // self.page % (len(p) + (hi > 0))
        if i == len(p):                                  # (the engine's own, behind them: FLIPPER-SPEC 95.3)
            return THREE, None
        return self.pages.index(p[i]), p[i]


def three(w):
    """The page of the three (ffhs.py holds what is in them)."""
    import ffhs
    r = w.m.read(w.g.eat("ffe_hs"), 21)
    rows = [ffhs.row(i + 1, struct.unpack_from("<I", r, 7 * i)[0], r[7 * i + 4:7 * i + 7].decode().replace("\0", "-")) for i in range(3)]
    return ffhs.canvas("", rows[1], rows[2], top=rows[0])


def canvas(score, page, hi):
    """The display's dots for a page (FLIPPER-SPEC 29's layout)."""
    fig = commas(score)[-A["FFW_LINE"]:]
    left = (A["FFW_LINE"] - len(fig)) // 2
    lines = []
    for t in (page["a"], page["b"]):
        raw = T.text_line(t)
        out = bytearray()
        for i, ch in enumerate(raw):
            if ch >= 0x80:
                out += commas(hi).encode()[:COLS - i].ljust(COLS - i)
                break
            out.append(ch)
        lines.append(bytes(out).decode())
    dots = [[0] * 64 for _ in range(24)]
    ffdmd.text_onto(dots, (" " * left + fig).ljust(A["FFW_LINE"]), 0, 0, 3)
    for x in range(2, 2 + A["FFW_BAR"]):
        dots[8][x] = 1
    ffdmd.small_onto(dots, lines[0], 10, 3)
    ffdmd.small_onto(dots, lines[1], 16, 2)
    return ffdmd.pack([v for row in dots for v in row])


class Watch:
    def __init__(self, g, card, every):
        import numpy as np
        self.np, self.g, self.m, self.card, self.every = np, g, g.m, card, every
        self.pic = ffe1.Picture(card)
        self.spr = T.sprites(card)
        self.lspr = {f["drv"][1]: k for k, f in enumerate(self.spr) if f["drv"][0] == "LAMP"}
        self.bad, self.notes = [], []
        self.zn = g.e["ffa_z1"] - g.e["ffa_z0"]
        self.fps = T.FPS[card]
        self.refp = None
        self.glassn = self.lagmax = self.torn = 0
        self.fine = False

    def fail(self, i, what):
        if len(self.bad) < 40:
            self.bad.append("image %d: %s" % (i, what))
        elif len(self.bad) == 40:
            self.bad.append("...")

    def state(self):
        g, m = self.g, self.m
        s = g.state()
        z = m.read(g.eat("ffa_z0"), self.zn)
        o = lambda n: g.e[n] - g.e["ffa_z0"]                  # noqa: E731
        for n in ("at", "hold", "over", "pgc"):
            s[n] = struct.unpack_from("<H", z, o("ffa_" + n))[0]
        s["on"] = m.read(g.eat("ffe_attr"), 1)[0]
        for n in ("leave", "dir", "pgi", "new", "pmask"):
            s[n] = z[o("ffa_" + n)]
        s["gs"] = z[o("ffa_gs"):o("ffa_gs") + A["FFA_MAXG"]]
        s["lit"] = m.read(g.eat("ffe_lit"), NLAMP)
        s["t"] = g.word(g.eat("ffs_t"))
        s["st"] = g.word(g.eat("ffs_state"))
        s["charge"] = g.word(g.eat("ffs_charge"))
        s["score"], s["hi"] = struct.unpack("<I", m.read(g.eat("ffs_score"), 4))[0], \
            struct.unpack("<I", m.read(g.eat("ffe_hi"), 4))[0]
        s["dsig"] = g.word(g.eat("ffe_dsig"))
        s["clip"] = m.read(g.eat("ffe_clip"), 1)[0]
        s["set"] = m.read(g.eat("ffe_set"), 1)[0]
        return s

    def layer(self):
        """The module's text layer: the 384 bytes the display shows."""
        g = self.g
        return self.m.read(g.vbase + g.word(g.vat("fd_src")), 384)

    def dac(self):
        """VGA: each lamp's pose as its two DAC entries have it (None: the
        colours of neither pose)."""
        m, out = self.m, {}
        for lamp, k in self.lspr.items():
            a, b, cols = self.spr[k]["lamp"]
            got = b""
            for i in (a, b):
                m.outb(0x3C7, i)
                got += bytes(m.inb(0x3C9) & 63 for _ in range(3))
            out[lamp] = cols.index(got) if got in cols else None
        return out

    def glass(self, i, st, older):
        """The picture at the view's line, each lamp judged on its own.
        -> {lamp: the pose the glass shows} for the lamps in view."""
        np, pic, card = self.np, self.pic, self.card
        obs = pic.observed(self.m)
        self.glassn += 1
        if card == "vga":
            best = None
            for s in (st, older):
                if s is None:
                    continue
                o, e = pic.undisplay(obs.copy(), pic.expect(s), pic.top(s))
                w = pic.wrong(o, e)
                best = w if best is None else min(best, w)
            if best:
                self.fail(i, "the glass is not the table at the view's line: %d pixels" % best)
            return self.dac()
        if card == "herc" and pic.yoff is None:
            pic.wrong(obs, pic.expect(st, self.fine), False)   # (finds where the field sits)
        y0, x0 = pic.yoff if card == "herc" and pic.yoff is not None else (0, 0)
        best = None
        for s in (st, older):
            if s is None:
                continue
            # (with the fine scroll R5 draws the table from a line or two above
            # the view's line, and the first and last rows are not judged:
            # ffe1.py Picture.wrong)
            top = pic.top(s, self.fine)
            o, e = pic.undisplay(obs.copy(), pic.expect(s, self.fine), top)
            h, w = e.shape
            o = o[y0:y0 + h, x0:x0 + w]
            d = o != e
            if self.fine:
                k = 2 * pic.d["rowl"]
                d[:k] = False
                d[h - k:] = False
            shows, tornhere = {}, []
            for lamp, k in self.lspr.items():
                fx, fy, boxes = pic.flips[k]
                bh, bw = boxes[0].shape
                cut = 2 * pic.d["rowl"] if self.fine else 0
                a, b = max(fy, top + cut), min(fy + bh, top + h - cut)
                if a >= b:
                    continue
                got = o[a - top:b - top, fx:fx + bw]
                for p, box in enumerate(boxes):
                    if (got == box[a - fy:b - fy, :got.shape[1]]).all():
                        shows[lamp] = p
                        d[a - top:b - top, fx:fx + bw] = False
                        break
                else:
                    # A LAMP ON THE VIEW'S EDGE ROWS may show one pose on the rows
                    # the next view keeps and the other on the row it loses: the
                    # wheel commits to the NEXT image's view a refresh before
                    # that view is shown (FLIPPER-SPEC 64.6). Counted, not failed
                    edge = 2 * self.pic.d["rowl"]
                    if a - top - cut < edge or top + h - cut - b < edge:
                        rows = [[bool((got[r] == box[a - fy + r, :got.shape[1]]).all()) for box in boxes]
                                for r in range(b - a)]
                        if all(any(r) for r in rows):
                            tornhere.append(lamp)
                            d[a - top:b - top, fx:fx + bw] = False
            n = int(d.sum())
            if n and __import__("os").environ.get("FFE10_DEBUG"):
                ys, xs = np.nonzero(d)
                print("    dbg image", i, "top", top, "cam", s["cam"], "bbox y", ys.min() + top, ys.max() + top,
                      "x", xs.min(), xs.max(), "yoff", pic.yoff,
                      [(l, k, pic.flips[k][0], pic.flips[k][1], pic.flips[k][2][0].shape, shows.get(l, "-"))
                       for l, k in self.lspr.items()
                       if pic.flips[k][1] <= ys.max() + top and pic.flips[k][1] + pic.flips[k][2][0].shape[0] > ys.min() + top
                       and pic.flips[k][0] <= xs.max() and pic.flips[k][0] + pic.flips[k][2][0].shape[1] > xs.min()])
            if best is None or n < best[0]:
                best = (n, shows, len(tornhere))
        self.torn += best[2]
        if best[0]:
            self.fail(i, "the glass is not the table at the view's line with each lamp in one of its poses: "
                         "%d pixels" % best[0])
        return best[1]


def launch(ui, card):
    """The game, stopped before its first frame."""
    g = ffe1.Game(ui, card)
    m = g.m
    m.bp_exec(g.at("..@ff_t_loaded"))
    m.run()
    m.key("Enter")
    assert m.wait_stop(300) == "breakpoint", "the launch did not reach its first frame"
    assert m.read(g.at("ff_err"), 1)[0] == 0, "the launch answered an error"
    g.ebase = g.word(g.at("ff_eds")) << 4
    g.vbase = g.word(g.at("ff_vds")) << 4
    return g


def step(g):
    m = g.m
    m.run()
    assert m.wait_stop(120) == "breakpoint", "the frame never ended"


def song(w, name):
    """THE SONG PLAYING is attract's and no cut waits (FLIPPER-SPEC 68)."""
    g, m = w.g, w.m
    mus = g.word(g.eat("ffe_l") + A["FFL_MUS"])
    attr = m.read(g.ebase + mus + A["FFU_ATTR"], 1)[0]
    want = g.word(g.at("ff_songs") + 2 * attr)
    play, nfl = g.word(g.at("fs_mseg")), m.read(g.at("fs_nfl"), 1)[0]
    if not want or play != want or nfl & 0x80:
        w.fail(0, "%s: the song playing is at %04x (attract's, %d, is at %04x), a cut waiting: %d"
               % (name, play, attr, want, nfl >> 7))
    else:
        print("  %s: the attract song (%d) plays and no cut waits" % (name, attr))


def attract(w, R, images, first, name):
    """`images` images of attract against the rule. `first`: the state at
    the image attract began on."""
    g, m, card = w.g, w.m, w.card
    fine = bool(first["set"] & A["FFS_FINE"]) and card != "vga"
    w.fine = fine
    R.enter(first["cam"], [None if v == 0xFF else v for v in first["lit"]])
    hist = [list(R.lit)]
    t0, miss0 = first["t"], first["miss"]
    seen = [set() for _ in range(NLAMP)]
    steps = [0] * len(R.groups)
    most = rests = pans = 0
    run, runs, moved = 0, [], 0
    prev, older = first, None
    lastgs = first["gs"]
    stable, lastwords = 0, None
    lateper = 0
    refp = g.word(g.eat("ffe_k") + A["FFK_REFP"])
    for i in range(1, images + 1):
        step(g)
        s = w.state()
        ch = R.image()
        hist.append(list(R.lit))
        if s["at"] != R.a or not s["on"]:
            w.fail(i, "%s: attract's clock is %d (running %d), the rule's %d" % (name, s["at"], s["on"], R.a))
            break
        if s["t"] != t0:
            w.fail(i, "a step of the model was taken (its clock %d -> %d)" % (t0, s["t"]))
        if not s["hide"]:
            w.fail(i, "a ball is asked for")
        # every prop that is not a lamp rests - a probe locked when the game
        # ended is not shown (FLIPPER-SPEC 62) - but the moon and the flippers
        if i > LAG:
            up = [k for k, f in enumerate(w.spr)
                  if f["drv"][0] not in ("LAMP", "FLIP", "MOON") and s["pose"][k]]
            if up:
                w.fail(i, "props not at their first pose: %s" % [(k, w.spr[k]["drv"]) for k in up])
        if s["cam"] != R.cam:
            w.fail(i, "the view is at line %d, the rule's %d" % (s["cam"], R.cam))
        # (the rests and the pans, as the guest made them)
        if s["cam"] == prev["cam"]:
            run += 1
        else:
            if run:
                runs.append((run, prev["cam"]))
            run = 0
            moved += abs(s["cam"] - prev["cam"])
            if abs(s["cam"] - prev["cam"]) != R.step:
                w.fail(i, "the view moved %d lines" % (s["cam"] - prev["cam"]))
        # the lamps: what each is asked to show
        for lamp in range(NLAMP):
            want = R.lit[lamp]
            if want is not None:
                seen[lamp].add(want)
                if s["lit"][lamp] != want:
                    w.fail(i, "lamp %d is asked %d, the rule's %d" % (lamp, s["lit"][lamp], want))
            k = w.lspr.get(lamp)
            if k is not None and want is not None:
                ok = [h[lamp] for h in hist[-LAG - 1:]]
                if s["pose"][k] not in ok:
                    w.fail(i, "lamp %d's pose is %d: not the rule's in the last %d images" % (lamp, s["pose"][k], LAG))
                elif s["pose"][k] != want:
                    back = next(j for j in range(1, LAG + 2) if len(hist) > j and hist[-1 - j][lamp] == s["pose"][k])
                    w.lagmax = max(w.lagmax, back)
        if R.a > len(R.groups):
            most = max(most, ch)
            if ch > RULE["figures"]["worst_lamps_an_image"]:
                w.fail(i, "%d lamps change on one image" % ch)
        for gi, gr in enumerate(R.groups):
            stepped = s["gs"][gi] != lastgs[gi]
            due = (R.a + gr["phase"]) % gr["period"] == 0
            steps[gi] += stepped
            if stepped != due:
                w.fail(i, "group %s %s on image %d" % (gr["name"], "stepped off its beat" if stepped else
                                                        "did not step", R.a))
            if s["gs"][gi] != (R.a + gr["phase"]) // gr["period"] % len(gr["steps"]):
                w.fail(i, "group %s is at step %d" % (gr["name"], s["gs"][gi]))
        lastgs = s["gs"]
        # the display's page
        pg, page = R.words(s["hi"])
        if s["dsig"] != (0x800 if pg == THREE else 0x300 | pg):
            w.fail(i, "the display's words are %04x, the rule's page %d" % (s["dsig"], pg))
        want = three(w) if pg == THREE else canvas(s["score"], page, s["hi"])
        stable = stable + 1 if want == lastwords else 0
        lastwords = want
        if stable >= w.fps and stable % 5 == 0 and w.layer() != want:
            w.fail(i, "a second after the turn the display's layer is not page %d's words" % pg)
        # time
        if s["per"] > refp * 5 // 2 and (i > 3 or name != "from the launch"):   # (a launch's first frames: 64.6)
            lateper += 1
            w.fail(i, "the frame took %d counts (two refreshes are %d)" % (s["per"], 2 * refp))
        # the glass
        if i % w.every == 0:
            # (the frame the card last finished is the image before this one's, or the one before that)
            shows = w.glass(i, prev, older) if i > 1 else {}
            for lamp, p in shows.items():
                if R.lit[lamp] is None:
                    continue
                if p is None or p not in [h[lamp] for h in hist[-LAG - 1:]]:
                    w.fail(i, "lamp %d on the glass is %s: not the rule's in the last %d images" % (lamp, p, LAG))
        older, prev = prev, s
    if run:
        runs.append((run, prev["cam"]))
    full = [r for r in runs[:-1] if not (r is runs[0] and first["cam"] == r[1] and R.hold != r[0])]
    for n, at in full:
        if n != R.hold or at not in (R.top, R.bottom):
            w.fail(images, "the view rested %d images at line %d (HOLD is %d, at an end)" % (n, at, R.hold))
    dark = [lamp for lamp in range(NLAMP) if seen[lamp] != {0, 1}]
    if images >= 200 and dark:
        w.fail(images, "lamps never both lit and dark: %s" % dark)
    if prev["miss"] != miss0:
        w.fail(images, "%d retraces missed" % (prev["miss"] - miss0))
    print("  %s: %d images; the view moved %d lines, rested %s; lamps changed on one image at most %d; "
          "steps a group %s; every lamp lit and dark: %s; a lamp's pose behind its want at most %d image(s); "
          "%d images' glass read (a lamp on the view's edge rows in two poses by row: %d); late frames %d, "
          "retraces missed %d"
          % (name, images, moved, ", ".join("%d at %d" % r for r in runs[:6]) or "nowhere", most,
             "/".join(str(n) for n in steps), "yes" if not dark else "NO", w.lagmax, w.glassn, w.torn, lateper,
             prev["miss"] - miss0))
    return prev


def begin(w, R, key, name):
    """A game asked for with `key` held: the leave, the image it begins on.
    -> the state after it."""
    g, m, card = w.g, w.m, w.card
    d = T.card_desc(card)
    m.key(key, down=True, up=False)
    prev = w.state()
    line = (struct.unpack("<i", m.read(g.eat("ffo") + A["FFO_PL_RESTY"], 4))[0] >> 8) * d["yk"] >> 16
    n, top = 0, d["cam1"]["up"]
    t0 = prev["t"]
    while True:
        step(g)
        s = w.state()
        n += 1
        mv = abs(s["cam"] - prev["cam"])
        if mv > max(d["cam1"]["up"], d["cam1"]["dn"]):
            w.fail(n, "%s: the view moved %d lines on the way to the plunger" % (name, mv))
        if not s["on"]:
            break
        if not s["leave"] and n > 2:
            w.fail(n, "%s: the key did not ask for a game" % name)
            return s
        if s["t"] != t0:
            w.fail(n, "%s: a step was taken before the view was at the plunger" % name)
        if n > 60:
            w.fail(n, "%s: the view never reached the plunger" % name)
            return s
        prev = s
    on = line - s["cam"]
    if not d["zt"] <= on <= d["zb"] and s["cam"] not in (d["top"], d["maxline"]):
        w.fail(n, "%s: the game began with the plunger's line %d lines into the view" % (name, on))
    # the key that asked is still down: no charge
    for _ in range(12):
        step(g)
        s = w.state()
        if s["charge"]:
            w.fail(n, "%s: the plunger charges (%d) under the key that started the game" % (name, s["charge"]))
            break
    if s["t"] == t0 or s["on"]:
        w.fail(n, "%s: the model does not step after the game began" % name)
    print("  %s: the view left at once and was at the plunger's line after %d image(s) (line %d, the plunger's "
          "%d lines into the view), no step over %d lines; the game began there; the key still held charged "
          "nothing in 12 images" % (name, n, s["cam"], on, max(d["cam1"]["up"], d["cam1"]["dn"])))
    m.key(key, down=False, up=True)
    for _ in range(4):
        step(g)
    return w.state()


def anykey(w, waits=None):
    """PRESS ANY KEY (FLIPPER-SPEC 98.1), on either table: `waits` = the state of a ball that
    waits for a key (640K's), or None. Every tap here is DOWN AFTER a frame has read the keys and
    UP BEFORE the next does. The engine is stopped at an image's end, and is left there."""
    g, m = w.g, w.m
    end, mid = g.eat("..@ffe_t_end"), g.eat("..@ffe_t_rows")
    word = lambda n: g.word(g.eat(n))                       # noqa: E731
    on = lambda: m.read(g.eat("ffe_attr"), 1)[0]            # noqa: E731
    over, n0 = A["FFST_OVER"], len(w.bad)      # ([ffn_done] with each: no name is asked for here, ffhs.py does)

    def frames(n):
        for _ in range(n):
            step(g)

    def tap(key):
        m.bp_exec(mid)
        step(g)
        m.key(key, down=True, up=False)
        m.bp_exec(end)
        step(g)
        m.key(key, down=False, up=True)
        frames(3)

    def attract():
        m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", over)); m.write(g.eat("ffa_over"), struct.pack("<H", 1000))
        m.write(g.eat("ffe_clip"), b"\xff")
        frames(4)
        assert on(), "attract did not begin"

    def begun(what, limit=80):
        for i in range(limit):
            if not on() and word("ffs_state") != over:
                return True
            step(g)
        w.fail(0, "any key: %s began no game" % what)
        return False

    # --- attract: what has work of its own begins nothing; anything else does
    attract()
    for key in ("KeyU", "KeyU", "KeyL", "Digit1", "KeyS", "KeyS", "AltLeft", "KeyT", "KeyT", "KeyN"):
        tap(key)
        if not on() or m.read(g.eat("ffa_leave"), 1)[0]:
            w.fail(0, "any key: %s, which has work of its own, asks for a game in attract" % key)
            attract()
    tried = ("Space", "KeyX", "ShiftLeft", "ShiftRight", "KeyZ", "ArrowUp", "Enter", "KeyR", "F5")
    for key in tried:
        attract()
        tap(key)
        begun("a tap of %s in attract" % key)
        frames(4)
    # --- a flipper's key held as it begins is nobody's until it has come up
    attract()
    m.key("ShiftLeft", down=True, up=False)
    begun("ShiftLeft held in attract")
    frames(40)
    up = lambda: word("ffs_fp")                             # noqa: E731
    if up() or waits is not None and word("ffs_state") != waits:
        w.fail(0, "any key: the Shift that began the game lifts its flipper, or sent the ball (state %d)" % word("ffs_state"))
    m.key("ShiftLeft", down=False, up=True)
    frames(2)
    m.key("ShiftLeft", down=True, up=False)
    frames(3)
    if not up():
        w.fail(0, "any key: the Shift pressed again does not lift its flipper")
    if waits is not None and word("ffs_state") == waits:
        w.fail(0, "any key: the Shift pressed again does not send the ball")
    m.key("ShiftLeft", down=False, up=True)
    # --- a ball that waits for ANY KEY
    for key in ("KeyX", "ArrowUp", "Space", "ShiftRight") if waits is not None else ():
        attract()
        tap("Enter")
        for i in range(200):
            if word("ffs_state") == waits and not on():
                break
            step(g)
        frames(3)
        tap(key)
        if word("ffs_state") == waits:
            w.fail(0, "any key: a tap of %s does not send the ball that waits" % key)
    # --- GAME OVER: Enter and R at once, any other after a second and a half, and pressed after it
    late = w.fps * 3 // 2
    for key, at, starts in (("Enter", 4, True), ("KeyR", 4, True), ("Space", 4, False), ("KeyX", late - 8, False),
                            ("Space", late + 4, True), ("KeyX", late + 4, True), ("ShiftLeft", late + 4, True), ("KeyU", late + 4, False)):
        m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", over)); m.write(g.eat("ffa_over"), b"\0\0"); m.write(g.eat("ffa_ovk"), b"\0\0")
        frames(at)
        tap(key)
        if (word("ffs_state") != over) != starts:
            w.fail(0, "any key: GAME OVER, %s %d images into it: %s" % (key, at, "no new game" if starts else "a new game"))
            m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", over))
        frames(2)
    m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", over)); m.write(g.eat("ffa_over"), b"\0\0"); m.write(g.eat("ffa_ovk"), b"\0\0")
    m.key("ShiftLeft", down=True, up=False)
    frames(late + 10)
    if word("ffs_state") != over:
        w.fail(0, "any key: a Shift held since before the wait was over began a game")
    m.key("ShiftLeft", down=False, up=True)
    frames(3)
    if w.bad[n0:]:
        return
    print("  ANY KEY, each a tap between two frames: %s in attract%s; on GAME OVER from %d images on, Enter and R at once; "
          "a Shift held as the game began was nobody's, and its next press was a flipper's"
          % (", ".join(tried), ", and the ball that waits" if waits is not None else "", late))


def first(card, img, boot=None):
    """THE FIRST KEY IS SEEN (FLIPPER-SPEC 98.1): a launch, nothing touched, then ONE press and a
    game begins - Space in one machine, X in another; and the first press after GAME OVER, after
    a pause and after help. (A frame whose map is the last one's looks at no key: 92.4.)"""
    from ffe11 import HWAIT
    over, bad = A["FFST_OVER"], []
    boot = boot or (lambda c: os88ui.boot("build/os8088-360.img", apps=str(ffe1.B / img), machine=ffe1.MACHINE[c], quick=True))
    for key, other in (("Space", "KeyX"), ("KeyX", "Space")):
        with boot(card) as ui:
            g = launch(ui, card)
            m, end = g.m, g.eat("..@ffe_t_end")
            on = lambda: m.read(g.eat("ffe_attr"), 1)[0]            # noqa: E731
            state = lambda: g.word(g.eat("ffs_state"))              # noqa: E731
            m.bp_exec(end)

            def frames(n):
                for _ in range(n):
                    step(g)

            def one(k, what):
                m.key(k, down=True, up=False)
                frames(3)
                m.key(k, down=False, up=True)
                for _ in range(80):
                    if not on() and state() != over:
                        break
                    step(g)
                ok = not on() and state() != over
                print("  %s: %s %s" % (what, k, "begins a game" if ok else "IS NOT SEEN"))
                if not ok:
                    bad.append(what)
                    m.write(g.eat("ffa_leave"), b"\1")
                    frames(80)
                frames(4)

            def attract():
                m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", over)); m.write(g.eat("ffa_over"), struct.pack("<H", 1000))
                m.write(g.eat("ffe_clip"), b"\xff")
                frames(4)
                assert on(), "attract did not begin"
            assert on(), "the game does not open in attract"
            frames(40)
            one(key, "a launch, and nothing touched")
            m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", over)); m.write(g.eat("ffa_over"), b"\0\0")
            frames(2 * T.FPS[card])
            one(other, "GAME OVER, two seconds on")
            attract()
            for _ in range(2):
                m.key("KeyP", down=True, up=False); frames(3); m.key("KeyP", down=False, up=True); frames(12)
            one(key, "after a pause, in attract")
            attract()
            m.bp_exec(g.at(HWAIT))
            m.key("KeyH", down=True, up=False); frames(3); m.key("KeyH", down=False, up=True); frames(12)
            m.bp_exec(end)
            m.key("KeyH", down=True, up=False); frames(3); m.key("KeyH", down=False, up=True); frames(12)
            one(other, "after help, in attract")
            m.bp_exec()
    print("==== %s, %s: the first key pressed %s" % (card, img, "is seen, at all four places" if not bad else "IS LOST: %s" % ", ".join(bad)))
    return not bad


def run(card, images, every, cost):
    with os88ui.boot("build/os8088-360.img", apps=str(ffe1.B / "flipper360.img"),
                     machine=ffe1.MACHINE[card], quick=True) as ui:
        g = launch(ui, card)
        m = g.m
        print("==== %s: attract against sim/ATTRACT.md (the shipped engine)" % card)
        w, R = Watch(g, card, every), Rule(card)
        first = w.state()
        if not first["on"] or first["at"]:
            w.fail(0, "the game does not open in attract")
        if not cost:
            song(w, "at the launch, before the first frame")
        m.bp_exec(g.eat("..@ffe_t_end"))                # (attract began in FFE_INIT: the first frame is image 1)
        if cost:
            m.bp_exec()
            m.run()
            m.advance(frames=40)
            names = ffe1.mark_names(g)
            f0 = g.state()["frames"]
            with M.bp_trace(m, *names.keys(), log=True, cap=2000000) as tr:
                while g.state()["frames"] < f0 + cost + 2:
                    m.advance(frames=20)
            hits = [(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names]
            parts = ffe1.frame_parts(hits)
            ffe1.table("attract", parts)
            # (attract's own: its clock, the view, the lamps asked for - on the
            # VGA each FFV_POSE - the flippers' look and the wheel's queue)
            own = sorted(ffe1.spans(hits, "step", "rows"))
            pal = sorted(parts["palette"])
            work = sorted(f - i for f, i in zip(parts["frame"], parts["idle"]))
            late = sum(1 for v in parts["period"] if v > 2.5 * M.GUEST_HZ / {"vga": 70, "cga": 60, "herc": 50}[card])
            print("    attract's own part (clock, view, lamps asked, queue): mean %d, 95th %d, worst %d clocks"
                  % (sum(own) // len(own), own[len(own) * 95 // 100], own[-1]))
            print("    the frame's work (all but the waits): mean %d, 95th %d, worst %d clocks of %d a frame"
                  % (sum(work) // len(work), work[len(work) * 95 // 100], work[-1],
                     sum(parts["frame"]) // len(parts["frame"])))
            print("    the palette's window: mean %d, worst %d clocks" % (sum(pal) // len(pal), pal[-1]))
            print("    frames of more than two and a half refreshes: %d of %d" % (late, len(parts["period"])))
            m.key("Escape")
            m.advance(frames=30)
            return True
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        s = attract(w, R, images, dict(first, at=0), "from the launch")
        M.write_png_rgb(str(ffe1.OUT / ("attract-%s.png" % card)), *m.fbuf())
        song(w, "after those images")
        m.key("KeyN", down=True, up=False)              # (the sound reopened)
        for _ in range(3):
            step(g)
        m.key("KeyN", down=False, up=True)
        for _ in range(3):
            step(g)
        song(w, "after N")
        # --- a game from attract: Space, held -----------------------------------
        s = begin(w, R, "Space", "Space")
        # ...and pressed again it is the plunger
        m.key("Space", down=True, up=False)
        got = 0
        for _ in range(10):
            step(g)
            got = max(got, w.state()["charge"])
        m.key("Space", down=False, up=True)
        if not got:
            w.fail(0, "Space pressed again does not charge the plunger")
        print("  Space pressed again charges the plunger (%d)" % got)
        # --- the game ends by itself: its last ball, plunged, never flipped ------
        m.write(g.eat("ffs_ball"), struct.pack("<H", 3))
        m.write(g.eat("ffn_done"), b"\1")               # (its score asks for no name: ffhs.py's)
        m.write(g.eat("ffe_hs"), struct.pack("<I", 1234) + b"ABC")
        m.write(g.eat("ffe_hi"), struct.pack("<I", 1234))
        m.write(g.eat("ffs_locks"), struct.pack("<H", 2))   # (...with two probes locked: none shows in attract)
        m.bp_exec()
        over, t = False, 0
        while t < 90 * w.fps and not over:
            m.run()
            m.key("Space", down=True, up=False)
            m.advance(frames=20)
            m.key("Space", down=False, up=True)
            m.advance(frames=40)
            t += 60
            m.pause()
            over = g.word(g.eat("ffs_state")) == A["FFST_OVER"] or w.state()["on"]
        if not over:
            w.fail(0, "the game left alone did not end")
            print("  THE GAME DID NOT END")
        else:
            m.bp_exec(g.eat("..@ffe_t_end"))
            n, shown = None, w.state()["pose"]
            for i in range(R.over + 3 * w.fps):
                step(g)
                s = w.state()
                if s["on"]:
                    break
                n = s["over"]
                shown = s["pose"]
            if not s["on"]:
                w.fail(0, "attract did not begin after the game was over")
            elif n != R.over - 1:
                w.fail(0, "attract began after %d images of game over, the rule's %d" % ((n or 0) + 1, R.over))
            print("  the game ended (score %s); GAME OVER stood %d images (the rule: %d) and attract began by "
                  "itself with the view at line %d, the best score %s"
                  % (commas(s["score"]), (n or 0) + 1, R.over, s["cam"], commas(s["hi"])))
            locks = g.word(g.eat("ffs_locks"))
            lk = [k for k, f in enumerate(w.spr) if f["drv"][0] == "LOCK"]
            if locks and not any(shown[k] for k in lk):
                w.fail(0, "the locked probes were not shown while the game was over: the check proves nothing")
            print("    (the game ended with %d probes locked; the lock sprites' poses while GAME OVER stood %s, "
                  "as attract began %s)" % (locks, [shown[k] for k in lk], [s["pose"][k] for k in lk]))
            w.glassn = w.torn = 0
            s = attract(w, R, min(images, 4 * R.page + 20), s, "after game over")
            pgs = "BEST SCORE" if any(p["when"] == "high" for p in R.pages) and s["hi"] else "no best score"
            print("    (its pages in turn include %s)" % pgs)
            M.write_png_rgb(str(ffe1.OUT / ("attract-%s-over.png" % card)), *m.fbuf())
            s = begin(w, R, "Enter", "Enter")
            anykey(w)
        m.bp_exec()
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    for b in w.bad:
        print("  WRONG  " + b)
    print("  %s: %s" % (card, "attract holds to the rule" if not w.bad else "%d THINGS WRONG" % len(w.bad)))
    return not w.bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--images", type=int, default=480, help="images of attract from the launch")
    ap.add_argument("--every", type=int, default=3, help="the glass is read every this many images")
    ap.add_argument("--cost", type=int, default=0, help="time this many frames of attract instead")
    ap.add_argument("--first", action="store_true", help="the first key pressed is seen, and no more")
    a = ap.parse_args()
    ffe1.build()
    ok = [first(c, "flipper360.img") if a.first else run(c, a.images, a.every, a.cost) for c in a.cards]
    sys.exit(0 if all(ok) else 1)
