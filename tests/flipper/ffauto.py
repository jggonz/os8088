#!/usr/bin/env python3
"""Floppy Flipper: "BALL EVERY REFRESH" CHOOSES FOR ITSELF (FLIPPER-SPEC 101.3).

Suite row flipper-auto-<card> (soak). MartyPC is a 4.77 MHz 8088, where the answer is
no; the others are had by poking the test's count and the kernel's word for the CPU.
On the shipped engine:

  the test   run by the window itself: a count, and this machine's is over the line
  the box    what will happen, for a count at the line and one past it, on this card;
             for a 286, which is not timed; and for each of the three things a record
             says (nothing, yes, no) with each of the machine's two
  a click    the player's own yes or no; a click back is the machine's again, and
             nothing is kept; another control's click leaves the kept word alone
  the file   a record from before this (a tick, and none) reads as it did; the no and
             the yes are in FLIPPER.CFG after Esc
  the game   begins at the rate the box said, and a machine with time to spare at half
             refresh may halve every step (101.5)

    python3 tests/flipper/ffauto.py [vga|cga|herc ...]
"""
import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ffe1                # noqa: E402
import ffhs                # noqa: E402
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402

A = ffe1.T.A
RATE2, FINE, HALF = A["FFS_RATE2"], A["FFS_FINE"], A["FFYO_HALF"]
ON = 10                    # os88ui.inc OS88UI_CK_ON


class Window(ffhs.Run):
    """The game's window, its options and the shell part's own words"""

    def __init__(self, ui, card):
        super().__init__(ui, card, "EVENTHZN")
        self.sh = ffe1.syms("ffshell")

    def at(self, n):
        return self.m.lin(self.g.word(self.g.at("ff_wds")), 0) + self.sh[n]

    def sw(self, n, v=None):
        if v is None:
            return self.g.word(self.at(n))
        self.m.write(self.at(n), struct.pack("<H", v))

    def key(self, k):
        self.m.run(); self.m.key(k); M.guest_sleep(self.m, 5 if k == "Escape" else 2); self.m.pause()

    def shut(self):
        """Esc, off the options' page"""
        for n in range(3):
            self.key("Escape")
            if not self.m.read(self.at("ffw_page"), 1)[0]:
                return
            print("     (Esc %d: the page is still up)" % (n + 1))
        raise AssertionError("the options' page does not go")

    def set(self, v=None):
        a = self.g.at("ff_sh") + A["FFSB_CFG"] + A["FFY_SET"]
        if v is None:
            return self.m.read(a, 1)[0]
        self.m.write(a, bytes([v]))

    def box(self, cal, rec):
        """The options' page opened on a count and a record -> the box"""
        self.sw("ffw_cal", cal); self.set(rec)
        self.key("KeyO")
        for _ in range(10):                        # (the tables' page may still be at its picture)
            if self.m.read(self.at("ffw_page"), 1)[0]:
                break
            self.m.run(); M.guest_sleep(self.m, 1); self.m.pause()
        self.m.run(); M.guest_sleep(self.m, 0.5); self.m.pause()     # (the page's word is written before its boxes')
        return self.m.read(self.at("ffw_cball") + ON, 1)[0]


def run(card):
    img = ffhs.disk(card, "EVENTHZN")
    with os88ui.boot("build/os8088-360.img", apps=str(img), machine=ffe1.MACHINE[card], quick=True) as ui:
        w = Window(ui, card)
        g, m, say = w.g, w.m, w.say
        print("==== %s" % card)
        m.pause()
        line = g.word(w.at("ffw_fastn") + 2 * {"vga": 0, "cga": 1, "herc": 2}[card])
        w.key("KeyO"); m.run(); M.guest_sleep(m, 3); m.pause()
        cal = w.sw("ffw_cal")
        say("the window's test: %d counts, the line here %d; the box is not ticked" % (cal, line),
            line < 4000 < cal < 6000 and not m.read(w.at("ffw_cball") + ON, 1)[0], cal)
        w.shut()
        for c, on in ((line, 1), (line + 1, 0)):
            got = w.box(c, FINE)
            say("a count of %d: the box is %s" % (c, "ticked" if on else "not"), got == on,
                (got, w.sw("ffw_cal"), w.set(), m.read(w.at("ffw_page"), 1)[0], line))
            w.shut()
        # a 286 is not timed
        tier = m.sym("cpu_tier")
        was = m.read(tier, 1)
        m.write(tier, b"\1")
        got = w.box(0, FINE)
        say("a 286: ticked, and no test was run", got == 1 and w.sw("ffw_cal") == 1, (got, w.sw("ffw_cal")))
        w.shut()
        m.write(tier, was)
        # the record's three words, the machine's two; and what a click makes of each
        for auto, c in ((1, line), (0, line + 1)):
            for rec, shown in ((0, auto), (RATE2, 1), (HALF, 0)):
                got = w.box(c, rec | FINE)
                w.key("KeyM"); w.key("KeyM")       # (the music's box, twice: not ours)
                kept = w.set()
                w.key("KeyB")
                one, tick = w.set(), m.read(w.at("ffw_cball") + ON, 1)[0]
                want = 0 if (1 - shown) == auto else HALF if shown else RATE2
                w.key("KeyB")
                two = w.set()
                back = 0 if shown == auto else rec
                say("the machine says %s, the record %s: the box %s; a click keeps %d, another %d" % (
                    "yes" if auto else "no", {0: "nothing", RATE2: "yes", HALF: "no"}[rec], "ticked" if shown else "not", want, back),
                    got == shown and kept == rec | FINE and one == want | FINE and tick == 1 - shown and two == back | FINE,
                    (got, kept, one, tick, two))
                w.shut()
        # every box's key takes it off again when the page opened with it on
        for k, bit in (("KeyG", A["FFYO_BALL5"]), ("KeyK", A["FFYO_KEYS2"]), ("KeyF", FINE)):
            w.box(line, FINE | A["FFYO_BALL5"] | A["FFYO_KEYS2"])
            w.key(k)
            off = w.set()
            w.key(k)
            greyed = card == "vga" and bit == FINE
            say("%s turns its box off, and on again%s" % (k, ": greyed here, and what is kept stands" if greyed else ""),
                bool(off & bit) == greyed and w.set() & bit, (off, w.set()))
            w.shut()
        # the file
        for rec in (HALF, RATE2):
            w.box(line if rec == HALF else line + 1, FINE)
            w.key("KeyB"); w.shut()
            m.run(); M.guest_sleep(m, 6); m.pause()
            m.flush(1, str(ffhs.OUT / "auto.img"))
            c = ffhs.cfgfile(ffhs.OUT / "auto.img")
            say("FLIPPER.CFG has the player's %s" % ("no" if rec == HALF else "yes"), c[A["FFY_SET"]] == rec | FINE, c[A["FFY_SET"]])
        # the game
        hmax = {"vga": 0, "cga": 12, "herc": 13}[card]
        spare = 0x7FFF
        for c, rec, on, h in ((line, 0, 1, spare), (line, HALF, 0, spare), (3000, 0, 0, spare), (4800, 0, 0, hmax), (4800, RATE2, 1, hmax)):
            w.sw("ffw_cal", c); w.set(rec | FINE)
            w.launch()
            s, k = m.read(g.eat("ffe_set"), 1)[0], g.word(g.eat("ffe_k") + A["FFK_HMAX"])
            say("a count of %d and a record of %d: the game at %s refresh, steps up to %d halved" % (c, rec, "every" if on else "half", h),
                s & RATE2 == on and k == h and s & FINE, (s, k))
            m.run(); m.key("Escape"); M.guest_sleep(m, 9); m.pause(); g.rebase()
        print("  %s: %s" % (card, "right" if not w.bad else "WRONG, %d" % w.bad))
        return not w.bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    a = ap.parse_args()
    ffhs.OUT.mkdir(parents=True, exist_ok=True)
    ok = True
    for card in a.cards:
        ok = run(card) and ok
    sys.exit(0 if ok else 1)
