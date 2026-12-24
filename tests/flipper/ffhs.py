#!/usr/bin/env python3
"""Floppy Flipper: THE BONUS COUNTED OUT, THE THREE BEST SCORES AND THEIR LETTERS
(FLIPPER-SPEC 95), on the engine that ships.

    python3 tests/flipper/ffhs.py [vga|cga|herc ...] [--k640|--esc]

A game is launched from a disk whose FLIPPER.CFG is the 680 bytes it was before (one
best score, no name), and played by keys alone but for the ball's number, its bonus and
the score, which are written into the model:

  the count     every image of it: the score shown is the model's less what is left; it
                only climbs, ends at the model's, and the words are BALL n OVER and
                BONUS with what is left; the ticks are heard; the ball is served when the
                hold is over, as before, and at once for a key. The last ball's too
  the letters   GAME OVER first; given with the flippers and the plunger alone, and
                typed (F, H and P among them, which leave, help and pause in a game); the
                display's dots are the words' at each letter; a score that is not one of
                the three asks nothing; left with Esc in the middle, the score is kept
  attract       the engine's page of the three, dot for dot, after the table's own
  the window    the best score and whose it is; the file is 1,020 bytes with the three in
                it, and another boot from that disk has them in the engine again

--k640: 640K instead, whose bonus is its own; --esc: ESCAPEMENT, which has none. --options: the balls a game, the nudges a
tilt takes, both sets of keys and the help pages' words for them (95.5). --window: the
window after each of four games, from the disk that ships. Exit status 1 when anything is wrong.
"""
import argparse
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffdmd               # noqa: E402

T, A, B = ffe1.T, ffe1.T.A, ffe1.B
OUT = B / "flipper" / "hs"
W, L = A["FFW_COLS"], A["FFW_LINE"]
OLDBEST = 5000


def commas(n):
    return "{:,}".format(n)


def canvas(big, a, b, top=None):
    """The display's 384 bytes: `big` in its line, or `top` in small letters there."""
    d = [[0] * 64 for _ in range(24)]
    if top is None:
        ffdmd.text_onto(d, big.ljust(L), 0, 0, 3)
    else:
        ffdmd.small_onto(d, top.ljust(W), 1, 3)
    for x in range(2, 2 + A["FFW_BAR"]):
        d[8][x] = 1
    ffdmd.small_onto(d, a.ljust(W), 10, 3)
    ffdmd.small_onto(d, b.ljust(W), 16, 2)
    return ffdmd.pack([v for row in d for v in row])


def centred(n):
    s = commas(n)
    return " " * ((L - len(s)) // 2) + s


def row(i, score, name):
    if not score:
        return ""
    return "%d %s %s" % (i, name or "---", commas(score).rjust(W - 6))


def boot(card, stem, img):
    if stem == "ESCAPE":                             # (it and the package are for a 720KB drive: ffs1.py)
        import ffs1
        return ffs1.boot(card, img=img)
    return os88ui.boot("build/os8088-360.img", apps=str(img), machine=ffe1.MACHINE[card], quick=True)


class Run:
    def __init__(self, ui, card, stem):
        ffe1.Game.TABLE = {"640K": "ffk640", "ESCAPE": "ffesc"}.get(stem, ffe1.Game.TABLE)
        self.stem, self.card, self.bad = stem, card, 0
        self.g = ffe1.Game(ui, card)
        self.m = ui.m

    def say(self, what, ok, got=""):
        self.bad += not ok
        print("     %-78s %s" % (what, "yes" if ok else "NO  <- %s" % (got,)), flush=True)

    def w(self, n):
        return self.g.word(self.g.eat(n))

    def b(self, n):
        return self.m.read(self.g.eat(n), 1)[0]

    def d(self, n):
        return struct.unpack("<I", self.m.read(self.g.eat(n), 4))[0]

    def put(self, **words):
        for n, v in words.items():
            self.m.write(self.g.eat(n), struct.pack("<I" if n == "ffs_score" else "<H", v))

    def hs(self):
        r = self.m.read(self.g.eat("ffe_hs"), 21)
        return [(struct.unpack_from("<I", r, i)[0], r[i + 4:i + 7].decode("latin1").replace("\0", "-")) for i in (0, 7, 14)]

    def layer(self):
        g = self.g
        return self.m.read(g.vbase + g.word(g.vat("fd_src")), 384)

    def frame(self, n=1):
        """n images on, stopped at the end of one."""
        g, m = self.g, self.m
        at = g.eat("..@ffe_t_out")
        m.bp_exec(at)
        for _ in range(n):
            m.run()
            assert m.wait_stop(120) == "breakpoint", "the frame never ended"
        m.bp_exec()

    def until(self, cond, what, images=1200):
        for _ in range(images):
            if cond():
                return True
            self.frame()
        self.say(what, False, "never: state %d, on %d" % (self.w("ffs_state"), self.b("ffn_on")))
        return False

    def tap(self, key, held=2, after=2):
        self.m.key(key, down=True, up=False); self.frame(held)
        self.m.key(key, down=False, up=True); self.frame(after)

    def shot(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        M.write_png_rgb(str(OUT / ("%s-%s.png" % (name, self.card))), *self.m.fbuf())

    def shows(self, what, *lines, **kw):
        """The text layer is these lines within ten images."""
        want = canvas(*lines, **kw)
        for _ in range(10):
            if self.layer() == want:
                self.say(what, True)
                return
            self.frame()
        got = self.layer()
        self.say(what, False, "\n" + "\n".join("".join(" .oO"[(got[r * 16 + c // 4] >> (6 - 2 * (c % 4))) & 3] for c in range(64)) for r in range(24)))

    # --- a game ---------------------------------------------------------------
    def launch(self):
        g, m = self.g, self.m
        g.rebase()
        m.bp_exec(g.at("..@ff_t_loaded")); m.run(); m.key("Enter")
        assert m.wait_stop(300) == "breakpoint", "no first frame"
        assert m.read(g.at("ff_err"), 1)[0] == 0, "the launch answered an error"
        g.ebase, g.vbase = g.word(g.at("ff_eds")) << 4, g.word(g.at("ff_vds")) << 4
        m.bp_exec()
        self.frame(4)

    def begin(self):
        """A game, from attract or from one that is over."""
        on = lambda: not self.b("ffe_attr") and self.w("ffs_state") != A["FFST_OVER"]
        self.tap("Enter", 3)
        if not self.until(on, "a game begins, by the first Enter", 150):
            self.tap("Enter", 3)                     # (the rest is judged all the same)
            self.until(on, "...or the second", 150)

    def lose(self, **words):
        """The ball in play is lost, with those words set: stopped as its end has been told."""
        # (640K counts its own bonus, so its hold says it, and a saved ball's has none)
        esc = self.stem == "ESCAPE"
        if esc:                                      # (nothing of time to turn back, and the cup has given its one)
            words = dict(words, ffs_back=0, ffs_saved=1)
        gone = lambda: self.b("ffn_on") or self.w("ffs_state") == A["FFST_OVER"] or \
            not esc and self.w("ffs_state") == A["FFST_DRAINED"] and self.w("ffs_bonus_hold")      # noqa: E731
        for _ in range(40):                          # (plunged, or let go of the bus, and never flipped)
            self.put(**words)
            self.put(ffs_save_t=0)
            if gone():
                return True
            key = "Space" if self.stem == "EVENTHZN" else "ShiftLeft"
            for i in range(42):
                if i == 0 and (self.stem == "EVENTHZN" or self.w("ffs_state") != A["FFST_PLAY"]):
                    self.m.key(key, down=True, up=False)   # (a flipper is not moved with 640K's ball in play)
                if i == 12:
                    self.m.key(key, down=False, up=True)
                self.frame()
                self.put(ffs_save_t=0)
                if gone():
                    self.m.key(key, down=False, up=True)
                    return True
        self.say("the ball is lost", False)
        return False


def count(r, ball, last):
    """The bonus counted out, image by image."""
    model, tot = r.d("ffs_score"), r.d("ffs_last_bonus")
    seen, ticks, words, wrong, n = [], 0, 0, [], 0
    while r.b("ffn_on") == 1 and n < 200:
        rem, shown = r.d("ffn_rem"), r.d("ffe_dscore")
        if shown != 0xFFFFFFFF:
            seen.append(shown)
        if rem != (ticks and wrem):
            ticks += 1
        wrem = rem
        if rem and n > 3:
            left = "BONUS %s X3" % commas(rem // 3).rjust(7)
            words += r.layer()[160:] == canvas("", "  BALL %d OVER" % ball, left)[160:]
        r.frame(); n += 1
    r.say("%s: %d images, %d ticks of %s, from %s to %s, never back" % ("the last ball" if last else "ball %d" % ball, n, ticks - 1, commas(tot), commas(seen[0]), commas(seen[-1])),
          seen == sorted(seen) and seen[-1] == model and min(seen) <= model - tot + tot // 8 and 8 <= ticks - 1 <= 16, seen)
    r.say("...its words are what is left, in %d of its images" % words, words * 4 > n, n)
    return n


def engine_part(r):
    """The count and the letters."""
    g, m, eh = r.g, r.m, r.stem == "EVENTHZN"
    first = r.hs()
    r.say("the engine has the disk's one best score, with no name", first[0] == (640000 if r.stem == "640K" else OLDBEST, "---") and first[1][0] == 0, first)
    r.begin()
    if eh:
        r.lose(ffs_ball=1, ffs_bonus=23, ffs_mult=3, ffs_score=40000)
        t0 = r.w("ffn_t0")
        r.frame(8); r.shot("count")
        count(r, 1, False)
        r.until(lambda: r.w("ffs_state") == A["FFST_PLAY"], "the next ball is served")
        rate = r.w("ffe_rate")
        r.say("...and the next ball is served 2.5 s on, as the model has it", abs((r.w("ffs_t") - t0) / rate - 2.5) < .15, (r.w("ffs_t") - t0) / rate)
        r.lose(ffs_ball=2, ffs_bonus=20, ffs_mult=3, ffs_score=50000)
        r.frame(24); t0 = r.w("ffs_t"); r.tap("ShiftRight")
        r.say("a flipper ends it: the ball is served, the score whole", r.w("ffs_state") == A["FFST_PLAY"], r.w("ffs_state"))
        r.frame(8)
        r.say("...", r.d("ffe_dscore") == r.d("ffs_score"), (r.d("ffe_dscore"), r.d("ffs_score")))
    # --- the last ball, and a name given with the flippers and the plunger
    top = 60000 if eh else 700000
    r.lose(ffs_ball=3, ffs_score=top, **(dict(ffs_bonus=23, ffs_mult=3) if eh else {}))
    if eh:
        count(r, 3, True)
    score = r.d("ffs_score")
    r.say("the score is in the three at once, best first", r.hs()[0][0] == score and r.hs()[1] == first[0], r.hs())
    r.say("GAME OVER is said first", r.b("ffn_on") == 2, r.b("ffn_on"))
    r.tap("Enter")
    r.say("...and a key then begins nothing", r.b("ffn_on") == 2 and r.w("ffs_state") == A["FFST_OVER"])
    r.until(lambda: r.b("ffn_on") == 3, "the letters are asked for", 900)
    place = "1ST" + commas(score).rjust(W - 3)
    r.tap("ShiftRight"); r.tap("ShiftRight")
    r.shows("C, the first letter, by two taps of a flipper", "  C - -", " ENTER INITIALS", place)
    r.shot("entry")
    r.tap("Space")
    for _ in range(3):
        r.tap("ShiftLeft")
    r.shows("9, the second, back round the ring", "  C 9 -", " ENTER INITIALS", place)
    r.tap("ArrowDown")
    m.key("ShiftRight", down=True, up=False); r.frame(40); m.key("ShiftRight", down=False, up=True); r.frame(2)
    got = r.hs()[0][1]
    r.say("a flipper held goes on through the ring", got[:2] == "C9" and got[2] > "E", got)
    r.tap("Space")
    r.say("the third taken ends it", r.b("ffn_on") == 0 and r.w("ffs_state") == A["FFST_OVER"], r.b("ffn_on"))
    who = got
    if eh:
        r.shows("GAME OVER again, and the score in its big letters", centred(score), "   GAME OVER", " " * ((W - len(commas(score))) // 2) + commas(score))
    # --- typed, with letters that are keys in a game
    r.begin()
    r.lose(ffs_ball=3, ffs_score=top + 15000)
    r.until(lambda: r.b("ffn_on") == 3, "asked again", 900)
    r.frame(200)
    r.say("left alone for longer than attract waits, the name is still asked for", r.b("ffn_on") == 3 and not r.b("ffe_attr"), r.b("ffe_attr"))
    r.shows("the last name stands ready", "  %s %s %s" % tuple(who), " ENTER INITIALS", "1ST" + commas(r.d("ffs_score")).rjust(W - 3))
    for k in ("KeyF", "KeyX", "Backspace", "KeyH", "KeyP"):
        r.tap(k)
    r.say("F, X, Backspace, H, P typed are FHP: no key left, helped or paused", r.hs()[0][1] == "FHP" and r.b("ffn_on") == 3 and not r.b("ffe_set") & A["FFS_STILL"], r.hs())
    r.tap("Enter", 20)
    r.tap("KeyX")
    r.say("Enter ends it, and begins no game, held; nor does a key within the second", r.b("ffn_on") == 0 and r.w("ffs_state") == A["FFST_OVER"] and not r.b("ffe_attr"))
    second = r.d("ffs_score")
    # --- attract's page
    r.until(lambda: r.b("ffe_attr"), "attract begins", 400)
    r.until(lambda: r.b("ffn_pg"), "attract comes to the page of the three", 1500)
    r.frame(6)
    three = r.hs()
    r.shows("the three, on a page of attract", "", *[row(i + 1, *three[i]) for i in (1, 2)], top=row(1, *three[0]))
    r.shot("attract")
    r.until(lambda: not r.b("ffn_pg"), "the page turns", 400)
    r.frame(12)
    r.say("...and the score is back in its big letters", r.d("ffe_dscore") == r.d("ffs_score") or not eh)
    # --- one that is not of the three; then one left with Esc
    if not three[2][0]:                              # (640K: two scores so far)
        m.write(g.eat("ffe_hs") + 14, struct.pack("<I", 500) + b"LOW")
        three = r.hs()
    r.begin()
    r.lose(ffs_ball=3, ffs_score=10)
    r.until(lambda: r.b("ffn_on") == 0 and r.w("ffs_state") == A["FFST_OVER"], "the count is over", 400)
    r.frame(90)
    r.say("a score that is not of the three asks nothing", r.b("ffn_on") == 0 and r.hs() == three, r.hs())
    r.until(lambda: r.b("ffe_attr") or r.w("ffs_state") == A["FFST_OVER"], "", 10)
    r.begin()
    r.lose(ffs_ball=3, ffs_score=top + 25000)
    r.until(lambda: r.b("ffn_on") == 3, "asked once more", 900)
    r.tap("KeyQ")
    last = r.hs()
    r.say("the third is gone and the new best is in front", last[0] == (r.d("ffs_score"), "Q  ") and last[1:] == three[:2], last)
    return last


def cfgfile(img):
    p = OUT / "read.cfg"
    subprocess.run(["mcopy", "-o", "-i", str(img), "::SYSTEM/APPDATA/FLIPPER.CFG", str(p)], check=True)
    return p.read_bytes()


def options(card, stem):
    """FLIPPER-SPEC 95.5: what the settings' four bits make of a game."""
    k2, b5, strict, loose = (A["FFYO_" + n] for n in ("KEYS2", "BALL5", "STRICT", "LOOSE"))
    bad = 0
    keys = dict(ArrowLeft="NL", ArrowRight="NR", ArrowUp="NU", KeyZ="LEFT", Slash="RIGHT", KeyM="RIGHT", ShiftLeft="LEFT",
                ShiftRight="RIGHT", Space="PLUNGE", ArrowDown="PLUNGE")
    other = dict(keys, ArrowLeft="LEFT", ArrowRight="RIGHT", KeyZ="NL", Slash="NR", KeyM="NR")
    for bits, balls, times, half, km, words in (
            (0, 3, 3, 2, keys, (b"Left Shift or Z", b"Right Shift, / or M", b"\x80 \x81 \x82")),
            (k2 | b5 | strict, 5, 2, 1, other, (b"Left Shift or \x80", b"Right Shift or \x81   ", b"Z / \x82")),
            (loose, 3, 4, 3, keys, None)):
        img = disk(card, stem, bits)
        with boot(card, stem, img) as ui:
            r = Run(ui, card, stem)
            g, m = r.g, r.m
            print("   options %02X" % bits)
            r.launch()
            k = g.word(g.eat("ffe_l") + A["FFL_KONST"])
            table, now = g.word(g.ebase + k + A["FFQ_TILT_MAX"]), g.word(g.eat("ffq") + A["FFQ_TILT_MAX"])
            r.say("%d balls, and the tilt at %d of the table's %d" % (balls, now, table),
                  r.w("ffe_balls") == balls and now == {1: table // 2, 2: table, 3: table + table // 2}[half], (r.w("ffe_balls"), now))
            r.begin()
            got = {}
            for key in km:                           # (one image of each, as the model is handed it)
                m.key(key, down=True, up=False); r.frame(2); got[key] = r.b("ffe_kin")
                m.key(key, down=False, up=True); r.frame(2)
            r.say("every key is its set's", got == {n: A["FFI_" + v] for n, v in km.items()}, got)
            # the tilt, by nudges as close as the model takes them: 0.3 s
            left = [n for n in km if km[n] == "NL"][0]
            r.until(lambda: r.w("ffs_state") == A["FFST_PLAY"], "a ball in play", 400) if stem == "EVENTHZN" else \
                (r.tap("ShiftLeft", 12), r.until(lambda: r.w("ffs_state") == A["FFST_PLAY"], "a ball in play", 900))
            r.frame(4)
            r.put(ffs_tilt_m=0, ffs_tilted=0)
            fps, n = {"vga": 35, "cga": 30, "herc": 25}[card], 0
            while n < 7 and not r.w("ffs_tilted") and r.w("ffs_state") != A["FFST_DRAINED"]:
                n += 1
                r.tap(left, 3, 0)
                if not r.w("ffs_tilted"):
                    r.frame(fps * 3 // 10 + 1 - 3)
            r.say("the tilt comes with nudge %d" % times, n == times and r.w("ffs_tilted"), (n, r.w("ffs_tilt_m"), r.w("ffs_state")))
            r.put(ffs_tilted=0, ffs_tilt_m=0)
            if balls == 5:
                r.lose(ffs_ball=3)
                r.say("ball 3 of five is not the last", r.w("ffs_state") != A["FFST_OVER"] and r.w("ffs_ball") == 4, (r.w("ffs_state"), r.w("ffs_ball")))
                r.until(lambda: r.b("ffn_on") == 0 and r.w("ffs_state") != A["FFST_DRAINED"], "the next is served", 400)
                r.lose(ffs_ball=5)
                r.say("ball 5 is", r.w("ffs_state") == A["FFST_OVER"], r.w("ffs_state"))
            if words:
                m.run(); m.key("Escape"); M.guest_sleep(m, 9); g.rebase(); r.launch()
                m.run(); m.key("KeyH"); M.guest_sleep(m, 5); m.pause()
                n = struct.unpack_from("<H", m.read(g.at("ff_hent"), 16), A["FFD_ULEN"])[0]
                chunk = m.read(g.word(g.at("ff_hseg")) << 4, n)
                r.say("the help pages name them", all(w in chunk for w in words), [w for w in words if w not in chunk])
                r.shot("help-%s-%02X" % (stem, bits)); m.run()
            bad += r.bad
    print("  %s, %s: the options are %s" % (stem, card, "right" if not bad else "WRONG, %d" % bad))
    return not bad


def disk(card, stem, bits=0):
    """The game and a table, with the settings file as it was before (680 bytes)."""
    OUT.mkdir(parents=True, exist_ok=True)
    img, fft = OUT / ("%s-%s.img" % (stem, card)), B / (stem + ".FFT")
    subprocess.run(["python3", "tools/os88disk.py", "-o", str(img), "--size", "720" if stem == "ESCAPE" else "360", "--folder", "SYSTEM/APPDATA", str(fft), str(B / "flipper.o88")],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    best = 640000 if stem == "640K" else OLDBEST
    rec = stem.ljust(8).encode() + struct.pack("<II", fft.stat().st_size, best) + b"A TABLE".ljust(16, b"\0")
    c = (b"FFY\1" + bytes([0, 1, 2 | bits, 0]) + stem.ljust(8).encode() + rec).ljust(680, b"\0")
    p = OUT / "old.cfg"; p.write_bytes(c)
    subprocess.run(["mcopy", "-o", "-i", str(img), str(p), "::SYSTEM/APPDATA/FLIPPER.CFG"], check=True)
    return img


def run(card, stem):
    print("==== %s, %s" % (stem, card))
    img = disk(card, stem)
    with boot(card, stem, img) as ui:
        r = Run(ui, card, stem)
        r.launch()
        last = engine_part(r)
        m = r.m
        m.run(); m.key("Escape")
        M.guest_sleep(m, 9)
        r.g.rebase()
        r.shot("window")
        m.pause(); m.flush(1, str(img)); m.run()
        c = cfgfile(img)
        got = c[A["FFY_TAB"] + A["FFYT_BEST"]:][:4] + c[A["FFY_HI"]:][:17]
        want = b"".join(struct.pack("<I", s) + n.encode() for s, n in last).replace(b"---", b"\0\0\0")
        r.say("the file is 1,020 bytes with the three in it", len(c) == 1020 == A["FFY_SIZE"] and got == want, (len(c), got, want))
        bad = r.bad
    with boot(card, stem, img) as ui:
        r = Run(ui, card, stem)
        r.launch()
        r.say("another boot: the engine has them again", r.hs() == last, r.hs())
        bad += r.bad
    print("  %s, %s: %s" % (stem, card, "right" if not bad else "%d THINGS WRONG" % bad))
    return not bad


def window(card, stem):
    """What the window says after each of four games (95.3), from the disk that ships, which has no
    FLIPPER.CFG: the best, and under it the player's own; "Reload tables" is not grey for them; the
    same once it is opened again."""
    img = OUT / ("win-%s-%s.img" % (stem, card)); OUT.mkdir(parents=True, exist_ok=True)
    img.write_bytes((B / {"640K": "640k-360.img", "EVENTHZN": "flipper360.img"}[stem]).read_bytes())
    boot, eh = dict(machine=ffe1.MACHINE[card], quick=True), stem == "EVENTHZN"
    sh = ffe1.syms("ffshell")

    def lines(g, m):
        """The two scores of the read-out as they are drawn: the page of the options, and back."""
        seg = m.lin(g.word(g.at("ff_wds")), 0)
        m.key("KeyO"); M.guest_sleep(m, 1)
        m.bp_exec(seg + sh["ffw_dmd.score"], seg + sh["ffw_dmd.put"])
        m.key("Escape"); out = {}
        while True:
            assert m.wait_stop(60) == "breakpoint", "the read-out is not drawn"
            q = m.regs()
            if (q["cs"] << 4) + q["ip"] != seg + sh["ffw_dmd.score"]:
                break
            out[q["bx"] & 255] = (m.read(seg + q["si"], 6).split(b"\0")[0].decode(), q["dx"] << 16 | q["ax"])
            m.run()
        m.bp_exec(); m.run(); M.guest_sleep(m, 1)
        return [out[k] for k in sorted(out)]
    print("==== %s, %s: the window" % (stem, card))
    with os88ui.boot("build/os8088-360.img", apps=str(img), **boot) as ui:
        r = Run(ui, card, stem)
        g, m, best, got = r.g, r.m, [] if eh else [(640000, "BEST")], None
        for n, (score, name) in enumerate(((123456, "ABC"), (50000, "DEF"), (800000, "GHI"), (300, None))):
            r.launch(); r.begin()
            r.lose(ffs_ball=3, ffs_score=score)
            score = r.d("ffs_score")
            if name:
                r.until(lambda: r.b("ffn_on") == 3, "the letters are asked for", 900)
                for c in name:
                    r.tap("Key" + c)
                r.tap("Enter"); best.append((score, name))
            r.frame(8)
            best = sorted(best, reverse=True)[:3]
            m.run(); m.key("Escape"); M.guest_sleep(m, 9); g.rebase()
            grey = m.read(m.lin(g.word(g.at("ff_wds")), 0) + sh["ffw_bflg0"] + 4, 2) != b"\0\0"
            r.say("game %d: \"Reload tables\" is not grey as the window comes back" % (n + 1), not grey)
            top = (best[0][1], best[0][0])
            if (score, name) != best[0]:
                want = [top, (name if (score, name) in best else "LAST", score)]
            else:
                want = [top, (best[1][1] if best[1][1] != "BEST" else "2ND", best[1][0])] if len(best) > 1 else [("LAST", score), top]
            r.shot("window-%s-%d" % (stem, n + 1))
            got = lines(g, m)
            r.say("...and it says %s" % " / ".join("%s %s" % (a, commas(b)) for a, b in want), got == want, got)
        m.pause(); m.flush(1, str(img)); m.run()
        bad = r.bad
    with os88ui.boot("build/os8088-360.img", apps=str(img), **boot) as ui:
        r = Run(ui, card, stem)
        want = [(best[0][1], best[0][0]), (best[1][1] if best[1][1] != "BEST" else "2ND", best[1][0])]
        got = lines(r.g, r.m)
        r.say("opened another day: the first two of the three", got == want, got)
        bad += r.bad
    print("  %s, %s: the window is %s" % (stem, card, "right" if not bad else "WRONG, %d" % bad))
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*")
    ap.add_argument("--k640", action="store_true")
    ap.add_argument("--esc", action="store_true")
    ap.add_argument("--options", action="store_true", help="the balls, the tilt and the flippers' keys instead")
    ap.add_argument("--window", action="store_true", help="what the window says of the scores, game after game")
    a = ap.parse_args()
    ffe1.build()
    ok = [(options if a.options else window if a.window else run)(c, "640K" if a.k640 else "ESCAPE" if a.esc else "EVENTHZN") for c in (a.cards or ["vga", "cga", "herc"])]
    sys.exit(0 if all(ok) else 1)
