#!/usr/bin/env python3
"""640K's ATTRACT MODE (FLIPPER-SPEC 64.7; the rule is k640/ATTRACT.md).

    python3 tests/flipper/ffe17.py [vga|cga|herc ...]          # the show, on the shipped engine
    python3 tests/flipper/ffe17.py [cards] --games             # games begun from each leg, on the test engine

THE SHOW, stopped at the end of every image from the launch's first, against the rule worked
out on the host (ffe10.py's Rule with k640/kshow.py's groups):
  the view, the turn of the pages, every group's step    the rule's, to the image
  the legs       MONO, CGA, EGA, VGA, SCREEN SAVER, each begun as the view comes to rest at an
                 end and nowhere else: the look told, the cards, the levels' lamps; on the VGA
                 the art's 64 colours are the look's twelve images on
  the lamps      what each is asked (its pose too, on the CGA and the Hercules) is its group's
                 of the last LAG images; every one both lit and dark
  the words      a second after a turn the text layer is that page's dots
  the glass      every third image is the picture of the state
  a pause, help  the clock, the view and the leg stand, and go on where they were
  a game's end   five seconds after GAME OVER it begins again, in MONO, by itself
  time           frames that were late are counted and may be one in 200
A GAME BEGUN FROM IT, --games: Enter at each of the five legs. The model's steps from there are
k640/ksim.py's from a new game, every value of every step - over the residue of the leg and of the
game before it; and from the first image, every sprite's pose, the look and each colour of the
VGA's palette is one that a game begun without attract shows too.
Exit status 1 when anything is wrong.
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffk2                # noqa: E402  (ffe1's Picture is 640K's from here)
import ffe1                # noqa: E402
import ffe10               # noqa: E402
import ffe11               # noqa: E402
import ffdmd               # noqa: E402

T, A = ffk2.T, ffk2.T.A
KDIR = ROOT / "docs/plans/floppy-flipper/k640"
sys.path[:0] = [str(KDIR), str(KDIR / "clips")]
LAG = 7                    # images a lamp may be behind its want: looked at every other image, and the wheel
LEGS = [("mono", 0), ("cga", 1), ("ega", 2), ("vga", 3), ("saver-vga", 9)]
WORDS = ["atitle", "atkey", "high", "atplay", "athelp"]
CHIP = 64


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Rule(ffe10.Rule):
    """The pan, the beat and the pages are ../sim/ATTRACT.md's; the groups are this table's."""

    def __init__(self, card):
        super().__init__(card)
        self.groups = load("kshow", KDIR / "kshow.py").groups()
        self.pages = [dict(when="", name=n) for n in WORDS]

    def enter(self, cam, lit):
        super().enter(cam, lit)
        self.leg, self.end = 0, True

    def image(self):
        n = super().image()
        end = self.cam in (self.top, self.bottom)
        if end and not self.end:
            self.leg = (self.leg + 1) % 5
        self.end = end
        return n


def dac(m):
    """The VGA's 256 colours, as the card holds them."""
    m.outb(0x3C7, 0)
    return [tuple(m.inb(0x3C9) & 63 for _ in range(3)) for _ in range(256)]


class Show:
    def __init__(self, g, card):
        import numpy as np
        self.np, self.g, self.m, self.card = np, g, g.m, card
        self.pic, self.bad = ffk2.Picture(card), []
        self.fps, self.late, self.shots = T.FPS[card], [], {}
        k = load("kclips", KDIR / "clips/kclips.py")
        P = {p["name"]: p for p in k.PAGES}
        self.dots = lambda n, lit, **now: ffdmd.pack([int(v) for row in k.page_dots(P[n], lit, **now) for v in row])
        self.words = [{self.dots(n, lit) for lit in (True, False)} for n in WORDS]

    def page(self, pg, hi):
        """The rule's page by its name and its dots: the best score's is the title again while there is none,
        and says 640K IS ENOUGH from 640,000 up."""
        if WORDS[pg] != "high":
            return WORDS[pg], self.words[pg]
        if not hi:
            return WORDS[0], self.words[0]
        d = self.dots("high", True, HIGH="{:,}".format(hi))
        return "high", {d if hi >= 640000 else d[:19 * 16] + bytes(5 * 16)}

    def fail(self, i, what):
        if len(self.bad) < 30:
            self.bad.append("image %d: %s" % (i, what))

    def byte(self, n):
        return self.m.read(self.g.eat(n), 1)[0]

    def state(self):
        g, m = self.g, self.m
        s = g.state()
        s["on"], s["leg"], s["pgi"], s["page"] = (self.byte(n) for n in ("ffe_attr", "ffka_leg", "ffa_pgi", "ffkw_pg"))
        s["at"], s["st"], s["over"], s["t"] = (g.word(g.eat(n)) for n in ("ffa_at", "ffs_state", "ffa_over", "ffs_t"))
        s["gs"] = m.read(g.eat("ffa_gs"), A["FFA_MAXG"])
        s["lit"] = m.read(g.eat("ffk_lit"), A["FFKL_N"])
        s["drops"] = struct.unpack("<I", m.read(g.eat("ffs_drops"), 4))[0]
        s["cards"] = struct.unpack("<5H", m.read(g.eat("ffs_cards"), 10))
        return s

    def want(self, s, lamp):
        return s["drops"] >> lamp - CHIP & 1 if lamp >= CHIP else s["lit"][lamp]

    def pose(self, s, lamp):                       # (lit or not, as the sprite has it; None: it is a colour)
        if lamp >= CHIP:
            return 1 - s["pose"][A["FFKS_CHIP"] + lamp - CHIP]
        return None if self.card == "vga" else s["pose"][A["FFKS_LAMP"] + lamp]

    def colours(self, i, leg):
        art = ffk2.ffk640.look_colours(LEGS[leg][0])[0]
        got = dac(self.m)[:64]
        off = [k for k in range(64) if list(got[k]) != [v >> 2 for v in art[3 * k:3 * k + 3]]]
        if off:
            self.fail(i, "leg %d: the art's colours %s are not the look %s's" % (leg, off[:6], LEGS[leg][0]))

    def run(self, R, images, first, name):
        g, m, card = self.g, self.m, self.card
        lamps = [x for gr in R.groups for x in gr["lamps"]]
        R.enter(first["cam"], [None] * 128)
        hist, seen, legs = [list(R.lit)], {x: set() for x in lamps}, []
        prev, older, turned, begun, most, glass, torn = first, None, 0, 0, 0, 0, 0
        refp = g.word(g.eat("ffe_k") + A["FFK_REFP"])
        for i in range(1, images + 1):
            ffe10.step(g)
            obs, s0 = self.pic.seen(m, g) if i % 3 == 0 else (None, None)
            s = self.state()
            self.pic.look = s["look"]
            leg0 = R.leg
            R.image()
            hist = (hist + [list(R.lit)])[-LAG - 1:]
            if not s["on"] or s["at"] != R.a:
                self.fail(i, "%s: attract's clock is %d (running %d), the rule's %d" % (name, s["at"], s["on"], R.a))
                break
            if s["st"] != A["FFST_WAIT"] or not s["hide"]:
                self.fail(i, "the model is in state %d, a ball drawn: %d" % (s["st"], not s["hide"]))
            if s["cam"] != R.cam:
                self.fail(i, "the view is at line %d, the rule's %d" % (s["cam"], R.cam))
            if R.leg != leg0 or i == 1:
                begun = i
                legs.append((R.leg, s["cam"]))
            lv = min(R.leg, 3)
            if s["leg"] != R.leg or s["cards"] != (lv,) * 5:
                self.fail(i, "leg %d, cards %s: the rule's leg is %d" % (s["leg"], s["cards"], R.leg))
            if i - begun >= 4:
                if s["look"] != LEGS[R.leg][1]:
                    self.fail(i, "the look told is %d in leg %d" % (s["look"], R.leg))
                if [sum(s["lit"][3 * k:3 * k + 3]) for k in range(5)] != [lv] * 5:
                    self.fail(i, "leg %d: the levels' lamps are %s" % (R.leg, list(s["lit"][:15])))
            if i - begun == 12 and card == "vga":
                self.colours(i, R.leg)
            if i - begun == 40 and R.leg not in self.shots:
                self.shots[R.leg] = 1
                g.shot("k640-attract-%s-%d.png" % (card, R.leg + 1))
            for gi, gr in enumerate(R.groups):
                if s["gs"][gi] != (R.a + gr["phase"]) // gr["period"] % len(gr["steps"]):
                    self.fail(i, "group %s is at step %d" % (gr["name"], s["gs"][gi]))
            for x in lamps:
                if R.lit[x] is None:
                    continue
                seen[x].add(self.want(s, x))
                if self.want(s, x) != R.lit[x]:
                    self.fail(i, "lamp %d is asked %d, the rule's %d" % (x, self.want(s, x), R.lit[x]))
                p, was = self.pose(s, x), [h[x] for h in hist]
                if p is not None and None not in was:
                    if p not in was:
                        self.fail(i, "lamp %d's pose is %d: not the rule's in the last %d images" % (x, p, LAG))
                    elif p != R.lit[x]:
                        most = max(most, next(j for j in range(1, LAG + 1) if was[-1 - j] == p))
            hi = struct.unpack("<I", m.read(g.eat("ffe_hi"), 4))[0]
            pg = R.words(hi)[0]
            pname, pdots = self.page(pg, hi) if pg != ffe10.THREE else (None, None)
            turned = 0 if i == 1 or pg != was_pg else turned + 1
            was_pg = pg
            if (pg == ffe10.THREE) != self.byte("ffn_pg"):
                self.fail(i, "the page of the three best scores is up: %d, the rule's page %d" % (self.byte("ffn_pg"), pg))
            if pg == ffe10.THREE:
                if turned == self.fps and m.read(g.vbase + g.word(g.vat("fd_src")), 384) != ffe10.three(self):
                    self.fail(i, "a second after the turn the text layer is not the three best scores")
            elif s["pgi"] != pg or ffk2.ffk640.PAGE_ORDER[s["page"]] != pname:
                self.fail(i, "page %d (%s), the rule's %s" % (s["pgi"], ffk2.ffk640.PAGE_ORDER[s["page"]], pname))
            if pg != ffe10.THREE and turned >= self.fps and turned % 5 == 0:
                got = m.read(g.vbase + g.word(g.vat("fd_src")), 384)
                if got not in pdots:
                    # (a word that blinks is half sent: its rows are of either)
                    a, b = min(pdots), max(pdots)
                    if any(got[r:r + 16] not in (a[r:r + 16], b[r:r + 16]) for r in range(0, 384, 16)):
                        self.fail(i, "a second after the turn the text layer is not the page %s" % pname)
            if s["per"] > refp * 5 // 2 and (i > 3 or name != "from the launch"):
                self.late.append(i)
            if obs is not None and older:
                if card == "herc" and self.pic.yoff is None:
                    self.pic.wrong(obs, self.pic.expect(prev))
                w = self.pic.judge(obs, prev, s)
                w = min(w, self.pic.judge(obs, older, prev)) if w else 0
                if w and card == "cga":            # a lamp on the view's edge rows: FLIPPER-SPEC 64.6 (9: not judged)
                    obs[:2 * T.card_desc(card)["rowl"]] = obs[-2 * T.card_desc(card)["rowl"]:] = 9
                    w = min(self.pic.judge(obs, prev, s), self.pic.judge(obs, older, prev))
                    torn += not w
                glass += 1
                if w:
                    g.shot("k640-attract-%s-wrong.png" % card)
                    self.fail(i, "the glass is not the picture: %d pixels" % w)
            older, prev = prev, s
        dark = [x for x in lamps if seen[x] != {0, 1}]
        if images > 300 and dark:
            self.fail(images, "lamps never both lit and dark: %s" % dark)
        print("  %s: %d images; legs begun %s; a lamp's pose behind its want at most %d; %d images' glass read (a lamp on the view's edge rows in two poses: %d); late frames so far %d"
              % (name, images, ", ".join("%d at line %d" % (a + 1, b) for a, b in legs), most, glass, torn, len(self.late)))
        return prev


def show(card):
    with os88ui.boot("build/os8088-360.img", apps="build/640k-360.img", machine=ffe1.MACHINE[card], quick=True) as ui:
        ffe1.Game = ffk2.Game
        g = ffe10.launch(ui, card)
        m = g.m
        # (the picture is judged without the fine scroll: ffe1.py start)
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))
        print("==== %s: 640K's attract against k640/ATTRACT.md (the shipped engine)" % card)
        w, R = Show(g, card), Rule(card)
        first = w.state()
        if not first["on"]:
            w.fail(0, "the game does not open in attract")
        ffe10.song(w, "at the launch, before the first frame")
        end = g.eat("..@ffe_t_end")
        m.bp_exec(end)
        legs = 2 * (R.bottom // R.speed + R.hold)
        s = w.run(R, legs * 3, first, "from the launch")
        n = legs * 3
        # --- a pause, and help: held ---------------------------------------------------
        keep = lambda s: {k: s[k] for k in ("at", "cam", "leg", "pgi", "t", "gs", "drops")}      # noqa: E731
        for key, name in (("KeyP", "a pause"), ("KeyH", "help")):
            # (help's own wait for a key is where its frames go by)
            at, was = {"KeyP": end, "KeyH": g.at(ffe11.HWAIT)}[key], w.state()
            m.bp_exec(at)
            m.key(key, down=True, up=False)
            for _ in range(4):
                ffe10.step(g)
            m.key(key, down=False, up=True)
            for _ in range(30):
                ffe10.step(g)
            now = w.state()
            g.shot("k640-attract-%s-%s.png" % (card, name.split()[-1]))
            if now["at"] - was["at"] > 4 or not now["on"]:
                w.fail(n, "%s did not hold attract: image %d to %d" % (name, was["at"], now["at"]))
            hold = keep(now)
            for _ in range(30):
                ffe10.step(g)
            if keep(w.state()) != hold:
                w.fail(n, "attract moves under %s" % name)
            m.bp_exec(end)
            m.key(key, down=True, up=False)
            for _ in range(4):
                ffe10.step(g)
            m.key(key, down=False, up=True)
            for _ in range(20):
                ffe10.step(g)
            now = w.state()
            if not now["on"] or not hold["at"] < now["at"] < hold["at"] + 60 or now["leg"] not in (hold["leg"], (hold["leg"] + 1) % 5):
                w.fail(n, "after %s attract is at image %d, leg %d; it was held at %d, leg %d" % (name, now["at"], now["leg"], hold["at"], hold["leg"]))
            print("  %s held it at image %d, leg %d, and it goes on (image %d)" % (name, hold["at"], hold["leg"] + 1, now["at"]))
        # --- a game, begun with Enter, left to end ---------------------------------------
        m.key("Enter", down=True, up=False)
        k = 0
        while w.byte("ffe_attr") and k < 200:
            ffe10.step(g)
            k += 1
            cam = g.word(g.eat("ffe_cam"))
            if not R.top <= cam <= R.bottom:
                w.fail(n, "the view left the table on its way to the ball: line %d" % cam)
        m.key("Enter", down=False, up=True)
        s = w.state()
        print("  Enter: the game began %d images on, the view at line %d, the look %d" % (k, s["cam"], s["look"]))
        if k >= 200 or s["look"]:
            w.fail(n, "Enter: %d images, the look %d" % (k, s["look"]))
        m.write(g.eat("ffs_ball"), struct.pack("<H", 3))
        m.write(g.eat("ffn_done"), b"\1")               # (its score asks for no name: ffhs.py's)
        over, k = False, 0
        while k < 4500 and not over:
            if k % 16 in (0, 8):
                m.key("Space", down=not k % 16, up=bool(k % 16))
            ffe10.step(g)
            k += 1
            if not k % 900:                        # (one that will not drain: over the drain)
                m.write(g.eat("ffs_state"), b"\0\0"); m.write(g.eat("ffs_x"), struct.pack("<iihh", 160 * 256, 590 * 256, 0, 300))
            over = g.word(g.eat("ffs_state")) == A["FFST_OVER"]
        m.key("Space", down=False, up=True)
        k, s = 0, w.state()
        while over and not s["on"] and k < 2 * R.over + 200:
            ffe10.step(g)
            last, s = s["over"], w.state()
            k += 1
        if not s["on"]:
            w.fail(n, "attract did not begin after the game was over")
        else:
            if last != R.over - 1:
                w.fail(n, "attract began after %d images of game over, the rule's %d" % (last + 1, R.over))
            print("  the game over, %d images later attract began by itself at line %d" % (last + 1, s["cam"]))
            w.pic.look = s["look"]
            late = len(w.late)
            w.run(R, 60, s, "after the game")
            if len(w.late) > late + 2:
                w.fail(n, "late as it began again: %s" % w.late[late:])
        ffe10.anykey(w, A["FFST_WAIT"])
        if len(w.late) > max(2, legs * 3 // 200):
            w.fail(n, "%d late frames: %s" % (len(w.late), w.late))
        # --- the last game's score is the window's LAST, though the show stands on a model reset
        score = lambda: struct.unpack("<I", m.read(g.eat("ffs_score"), 4))[0]      # noqa: E731
        for again in (True, False):
            m.write(g.eat("ffs_score"), struct.pack("<I", 123450)); m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", A["FFST_OVER"]))
            m.write(g.eat("ffa_over"), struct.pack("<H", 1000)); m.write(g.eat("ffe_clip"), b"\xff")
            for _ in range(60):
                ffe10.step(g)
            if not w.byte("ffe_attr") or score() != 123450:
                w.fail(n, "in attract after a game of 123,450 the score is %d (running %d)" % (score(), w.byte("ffe_attr")))
            if again:                              # (a game begun from there is a new one's)
                m.key("Enter", down=True, up=False)
                k = 0
                while w.byte("ffe_attr") and k < 200:
                    ffe10.step(g)
                    k += 1
                m.key("Enter", down=False, up=True)
                if k >= 200 or score():
                    w.fail(n, "the game begun from attract starts at %d" % score())
                for _ in range(8):
                    ffe10.step(g)
        m.bp_exec()
        m.key("Escape")
        m.run()
        last = lambda _: struct.unpack("<I", m.read(g.at("ff_sh") + A["FFSB_LAST"], 4))[0] == 123450      # noqa: E731
        try:
            M.until(m, last, "LAST", guest=15)
            print("  Esc from attract: the window's LAST is that game's, 123,450")
        except Exception:
            w.fail(n, "Esc from attract: the window's LAST is %d" % struct.unpack("<I", m.read(g.at("ff_sh") + A["FFSB_LAST"], 4))[0])
    for b in w.bad:
        print("  WRONG  " + b)
    print("  %s: %s" % (card, "attract holds to the rule" if not w.bad else "%d THINGS WRONG" % len(w.bad)))
    return not w.bad


def games(card, steps):
    """A game begun at each leg (the test engine: it stays out of attract until told)."""
    script, _, _ = ffk2.record(card, steps * 5)
    script = [[q[:steps] for q in gm[:3]] + [None] for gm in script if len(gm[0]) >= 1000]
    bad, total = [], 0
    with os88ui.boot("build/os8088-360.img", apps=str(ffk2.TEST / "640k-360.img"), machine=ffe1.MACHINE[card], quick=True) as ui:
        ffe1.Game = ffk2.Game
        g = ffe10.launch(ui, card)
        m = g.m
        end, w = g.eat("..@ffe_t_end"), Show(g, card)
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))
        m.bp_exec(end)
        # what a game begun without attract shows: 16 images in, and on
        ref, cols = [], [set() for _ in range(256)]
        for i in range(90):
            ffe10.step(g)
            if i == 0 and w.byte("ffe_attr"):
                bad.append("the test engine opened in attract")
            if i >= 16:
                s = w.state()
                ref.append(s["pose"])
                if card == "vga":
                    for q, c in zip(cols, dac(m)):
                        q.add(c)
        poses = [set(p) for p in zip(*ref)]
        if card != "vga":                              # (the fan turns in every look, and stands out of the view as it was)
            poses[A["FFKS_LAMP"] + A["FFKL_FAN"]] = {0, 1, 2}
        size, read = ffk2.reader(g)
        for leg in range(5):
            # attract from a game that is over - the last one played, wherever it was - then the leg
            m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", A["FFST_OVER"])); m.write(g.eat("ffa_auto"), b"\1")
            m.write(g.eat("ffa_over"), struct.pack("<H", 1000)); m.write(g.eat("ffe_clip"), b"\xff")
            n, was = 0, None
            while not (w.byte("ffe_attr") and w.byte("ffka_leg") == leg):
                ffe10.step(g)
                n += 1
                if w.byte("ffe_attr") and n > 2 and w.byte("ffka_leg") not in (leg, was):
                    was = w.byte("ffka_leg")
                    d = T.card_desc(card)          # (on to the next end: the pan is the other arm's)
                    m.write(g.eat("ffe_cam"), struct.pack("<H", d["top"] + 6 if w.byte("ffa_dir") == 0xFF else d["maxline"] - 6))
                    m.write(g.eat("ffa_hold"), b"\0\0")
                assert n < 3000, "no leg %d" % leg
            for _ in range(24 + 3 * leg):
                ffe10.step(g)
            at = w.state()
            m.write(g.eat("ffa_auto"), b"\0")
            m.key("Enter", down=True, up=False)
            k = 0
            while w.byte("ffe_attr"):
                ffe10.step(g)
                k += 1
                assert k < 200, "Enter began no game"
            m.key("Enter", down=False, up=True)
            m.pause()
            s, off, seen = w.state(), [], None
            what = "leg %d (look %d, line %d)" % (leg + 1, at["look"], at["cam"])
            # the first image of it and those after: nothing of the show
            if leg % 2:
                for i in range(12):
                    if s["look"]:
                        off.append("the look is %d" % s["look"])
                    off += ["sprite %d's pose is %d" % (q, p) for q, p in enumerate(s["pose"]) if p not in poses[q]]
                    if card == "vga":
                        off += ["colour %d is %s" % (q, c) for q, c in enumerate(dac(m)) if c not in cols[q] and not 64 <= q < 80]
                    if off:
                        bad.append("%s: image %d of the game: %s" % (what, i, "; ".join(off[:4])))
                        break
                    ffe10.step(g)
                    s = w.state()
                seen = "its first 12 images like one's begun without attract"
            else:
                m.bp_exec()
                q = script[leg // 2 % len(script)]
                stop, done = g.eat("..@ffe_t_tbatch"), 0
                for i in range(0, len(q[0]), ffk2.BATCH):
                    part = q[0][i:i + ffk2.BATCH]
                    m.pause()
                    m.write(g.eat("ffe_tin"), bytes(part)); m.write(g.eat("ffe_tn"), struct.pack("<H", len(part)))
                    m.write(g.eat("ffe_tgo"), b"\1")       # (on from where it is: no reset)
                    m.bp_exec(); m.step(); m.step(); m.bp_exec(stop); m.run()
                    assert m.wait_stop(120) == "breakpoint"
                    log = m.read(g.eat("ffe_tlog"), len(part) * size)
                    for j in range(len(part)):
                        snap, t, _, ev = read(log, j * size)
                        ws, we = q[1][i + j]
                        if snap != ws or t != (i + j + 1) & 0xFFFF or ev != we[:8]:
                            off.append("step %d: %s" % (i + j, [(f, a, b) for f, a, b in zip(ffk2.FIELDS, ws, snap) if a != b][:4] or (t, we, ev)))
                            break
                        done += 1
                    if off:
                        bad.append("%s: %s" % (what, off[0]))
                        break
                total += done
                m.write(g.eat("ffe_tgo"), b"\0")
                m.bp_exec(end)
                seen = "%d steps the model's" % done
            print("  from %s: the game %d images after Enter; %s%s" % (what, k, seen, "" if not off else " - WRONG"))
        m.bp_exec()
    for b in bad:
        print("  WRONG  " + b)
    print("==== %s: games begun from attract: %s" % (card, "as if it had not been" if not bad else "%d THINGS WRONG" % len(bad)))
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--games", type=int, nargs="?", const=3000, default=0, metavar="STEPS")
    ap.add_argument("--first", action="store_true", help="the first key pressed is seen (ffe10.py's)")
    a = ap.parse_args()
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make"] + (["BUILD=build/fftest", "FFTEST=1", "build/fftest/640k-360.img"] if a.games else ["build/640k-360.img"]),
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.OUT.mkdir(parents=True, exist_ok=True)
    if a.games:
        ffe1.B = ffk2.TEST
    else:
        ffk2.TEST = ffe1.B = ROOT / "build"
    if a.first:
        ffe1.Game = ffk2.Game
        sys.exit(0 if all([ffe10.first(c, "640k-360.img") for c in a.cards]) else 1)
    sys.exit(0 if all([games(c, a.games) if a.games else show(c) for c in a.cards]) else 1)
