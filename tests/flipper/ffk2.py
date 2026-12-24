#!/usr/bin/env python3
"""Floppy Flipper's 640K: the guest's physics against its model, STEP FOR STEP.

Not a suite row (640K's table file does not build yet). docs/plans/floppy-flipper/k640/ksim.py is the specification
and apps/flipper/ffk640.inc, ffk640r.inc and the shared half of ffphys.inc its
port (FLIPPER-SPEC 73); this is tests/flipper/ffe2.py for that table. One input
script goes through both, and EVERY value of the model's snapshot - 28 fields
- with the step count and the step's own events must be the same after EVERY
step. No tolerance.

The script is ktrace.py's: scripted games one after another, nudged and tilted
now and then. 60,000 steps at 140 a second (VGA), 20,000 at 120 (CGA) and at
100 (Hercules) unless --steps says.

    python3 tests/flipper/ffk2.py [vga|cga|herc ...] [--steps N]
    python3 tests/flipper/ffk2.py cga --cost     # what a step costs, by ffe2's own way
    python3 tests/flipper/ffk2.py vga --played   # the glass against the picture, with real keys

FF_NOBUILD=1: the test tree (build/fftest) is there already. FF_TESTDIR: another
one. Every run boots its own machine and ends it (the boot cache would leave
one behind for each new image).
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffk640              # noqa: E402

T = ffk640.describe()       # (from here ffe1's Picture is 640K's)
KDIR = ROOT / "docs/plans/floppy-flipper/k640"
TEST = Path(os.environ.get("FF_TESTDIR") or ROOT / "build/fftest")
RATE = T.RATES
STEPS = {"vga": 60000, "cga": 20000, "herc": 20000}
SEEDS = {"vga": 8, "cga": 60, "herc": 8}     # ktrace.py's pair, which between them cross every event
BATCH = 48                                    # ffeng.asm's FFE_TBATCH for this table
FIELDS = ["x", "y", "vx", "vy", "state", "timer", "fp0", "fp1", "fp2", "fp3", "pch", "pcv", "bug", "score", "drops",
          "gate", "ball", "mode", "mode_t", "cards", "lit", "turbo", "heat", "clip", "progs", "kb", "found|dlit|kick",
          "parts|bugn"]

RECORD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import ktrace, ksim
steps, seed, rate = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
n, marks, r0, s0 = [0], [], ksim.KSim.reset, ksim.KSim.step
def reset(self):
    marks.append(n[0]); r0(self)
def step(self, k):
    n[0] += 1; s0(self, k)
ksim.KSim.reset, ksim.KSim.step = reset, step
S, keys, snaps, events, kinds = ktrace.record(steps, seed, rate)
w = len(snaps) // len(keys)
json.dump([keys, [snaps[i * w:i * w + w] for i in range(len(keys))], events, sorted(set(marks)),
           sorted(map(str, kinds)), len(ksim.EV_NAMES)], sys.stdout)
'''


def record(card, steps):
    """-> ([[inputs, [snapshot + events], kinds, None] a game], the events'
    names met, how many there are). A new game is a new batch: ffe_tbatch
    resets the model where the script did."""
    out = subprocess.run([sys.executable, "-c", RECORD, str(KDIR), str(steps), str(SEEDS[card]), str(RATE[card])],
                         check=True, capture_output=True, text=True).stdout
    keys, snaps, events, marks, kinds, n = json.loads(out)
    marks = [m for m in marks if m < len(keys)] + [len(keys)]
    games = [[keys[a:b], [[s, e] for s, e in zip(snaps[a:b], events[a:b])],
              [sorted({v >> 8 for v in e}) for e in events[a:b]], None] for a, b in zip(marks, marks[1:]) if b > a]
    return games, kinds, n


class Game(ffe1.Game):
    """The game's window open on 640K's own floppy: its engine's symbols."""

    TABLE = "ffk640"

    def start(self):
        """ffe1's; the shipped engine opens in attract (ffe17.py's), so out of it."""
        t, m = super().start(), self.m
        if m.read(self.eat("ffe_attr"), 1)[0]:
            m.pause()
            m.bp_exec(self.eat("..@ffe_t_end"))
            for i in range(200):                   # (images)
                m.run()
                assert m.wait_stop(60) == "breakpoint", "the frame never ended"
                if i == 8:
                    m.key("Enter", down=True, up=False)
                if not m.read(self.eat("ffe_attr"), 1)[0]:
                    break
            else:
                raise AssertionError("Enter began no game")
            m.key("Enter", down=False, up=True)
            m.bp_exec()
            m.run()
        return t

    def state(self):
        """ffe1's, with every sprite's pose (a small card has more than Event
        Horizon's) and the loose things as the engine told them last."""
        st, m = super().state(), self.m
        n = len(T.sprites(self.card))
        st["pose"] = struct.unpack("<%dH" % n, m.read(self.eat("ffe_pose"), 2 * n))
        k = T.A["FFKO_N"]
        a = struct.unpack("<%dH" % (3 * k), m.read(self.eat("ffk_lp"), 6 * k))
        st["loose"] = [(a[i], a[k + i], a[2 * k + i]) for i in range(k)]
        st["look"], st["skin"] = m.read(self.eat("ffk_pl"), 1)[0], m.read(self.eat("ffk_skinw"), 1)[0]
        return st


def build():
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make", "BUILD=build/fftest", "FFTEST=1", "build/fftest/640k-360.img"],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.B = TEST


def boot(card):
    return os88ui.boot("build/os8088-360.img", apps=str(TEST / "640k-360.img"), machine=ffe1.MACHINE[card],
                       quick=True)


def reader(g):
    """bytes of a logged step -> (the 28 values, as KSim.snapshot packs them,
    the step count's low word, its events)."""
    at_, size = [], 0                                # (the table's list of places and bytes: ffk640.asm)
    lst = struct.unpack("<40H", g.m.read(g.eat("ffk_tlist"), 80))
    for a, n in zip(lst[::2], lst[1::2]):
        if not n:
            break
        at_.append((a, n, size))
        size += n

    def where(name):
        for a, n, o in at_:
            if a <= g.e["ffs_" + name] < a + n:
                return o + g.e["ffs_" + name] - a
        raise KeyError(name)
    at = {n: where(n) for n in (
        "y vx vy state timer fp pch pcv bug_i bug_on score drops gate ball mode mode_t cards lit turbo heat clip progs "
        "kb found dlit kickback parts bugn t nev ev").split()}
    U = struct.unpack_from

    def read(b, o):
        w = lambda n, i=0: U("<H", b, o + at[n] + 2 * i)[0]       # noqa: E731
        s = lambda n: U("<h", b, o + at[n])[0]                    # noqa: E731
        d = lambda n: U("<i", b, o + at[n])[0]                    # noqa: E731
        c = [w("cards", i) for i in range(5)]
        snap = [U("<i", b, o)[0], d("y"), s("vx"), s("vy"), w("state"), s("timer")] + [w("fp", i) for i in range(4)] + [
            w("pch"), s("pcv"), w("bug_i") | w("bug_on") << 4, d("score"), d("drops"), w("gate"), w("ball"), w("mode"),
            w("mode_t"), c[0] | c[1] << 2 | c[2] << 4 | c[3] << 6 | c[4] << 8, w("lit"), w("turbo"), w("heat"), w("clip"),
            w("progs"), w("kb"), w("found") | w("dlit") << 5 | w("kickback") << 6, w("parts") | w("bugn") << 4]
        n = w("nev") // 2
        return snap, w("t"), n, [w("ev", i) for i in range(min(n, 8))]
    return size, read


def play(g, games, cost=None):
    """Every game's inputs through the guest, a batch at a time. -> (steps
    compared, the first mismatch or None). (ffe2.play for this snapshot)"""
    m = g.m
    stop = g.eat("..@ffe_t_tbatch")
    size, read = reader(g)
    done = 0
    for inputs, want, kinds, _ in games:
        for i in range(0, len(inputs), BATCH):
            chunk = inputs[i:i + BATCH]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_tgo"), bytes([1 if i else 2]))
            if cost is not None:
                cost(g, len(chunk), kinds[i:i + BATCH])
            else:
                m.bp_exec()                       # (off the stop it stands on, first)
                m.advance(cycles=60)
                m.bp_exec(stop)
                m.run()
                assert m.wait_stop(120) == "breakpoint", "the batch never ended"
            log = m.read(g.eat("ffe_tlog"), len(chunk) * size)
            for j in range(len(chunk)):
                snap, t, n, ev = read(log, j * size)
                ws, we = want[i + j]
                bad = [(f, a, b) for f, a, b in zip(FIELDS, ws, snap) if a != b]
                if t != (i + j + 1) & 0xFFFF:
                    bad.append(("t", (i + j + 1) & 0xFFFF, t))
                if n != len(we) or ev != we[:8]:
                    bad.append(("events", we, ev))
                if bad:
                    return done + j, dict(step=i + j, key=chunk[j], fields=bad, before=want[i + j - 1] if i + j else None)
            done += len(chunk)
    m.pause()
    m.write(g.eat("ffe_tgo"), b"\0")
    m.bp_exec()
    m.run()
    return done, None


def trace(card, steps):
    games, kinds, every = record(card, steps)
    with boot(card) as ui:
        g = Game(ui, card)
        print("     load, Enter to the first frame: %.1f s (%.1f in reads, %.1f unpacking, %d reads)" % g.start())
        n, bad = play(g, games)
        print("==== %s, %d steps a second: %d steps in %d game(s) compared, every one of %d values and its events"
              % (card, RATE[card], n, len(games), len(FIELDS)))
        print("     the script met %d of the model's %d events, and the clips: %s"
              % (sum(k.isdigit() for k in kinds), every, " ".join(k for k in kinds if not k.isdigit())))
        if bad:
            print("  MISMATCH at step %d (input %02x): %s" % (bad["step"], bad["key"], ", ".join(
                "%s model %s guest %s" % f for f in bad["fields"])))
            print("     the step before: %s" % dict(zip(FIELDS, (bad["before"] or [[]])[0])))
            return False
        print("     all matched")
        g.m.key("Escape")
        g.m.advance(frames=30)
    return True


def normals(g):
    m = g.m
    m.pause()
    while g.word(g.eat("ffp_nfi")) < 8:           # (four flippers' faces: FLIPPER-SPEC 37)
        m.run(); m.advance(frames=120); m.pause()
    m.run()


def cost(card, steps):
    """tests/flipper/ffe2.py's --cost, its marks and its classes, on this
    table: the engine's labels are the same ones."""
    ffe2.record = lambda c, n: record(c, n)[:1]
    ffe2.boot, ffe2.play, ffe2.normals, ffe1.Game = boot, play, normals, Game
    ffe2.cost(card, steps)


# A game played an IMAGE at a time, as a hand's keys are (ffe2's RECORD2)
RECORD2 = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import kchecks
rate, images, per = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
S = kchecks.new_sim(rate)
A = kchecks.Auto(S, 8)
inputs, snaps = [], []
for i in range(images):
    k = A.keys()
    for j in range(S.steps_a_frame() * per // S.K["STEPS"]):       # (five in Turbo)
        S.step(k)
    inputs.append(k)
    snaps.append([S.x, S.y, S.vx, S.vy])
json.dump([inputs, snaps], sys.stdout)
"""


def frames(card):
    """tests/flipper/ffe2.py's --frames on this table: the real frame, part by
    part, over a replayed game of 768 images at each ball rate."""
    ffe2.SIM, ffe2.RECORD2, ffe2.BATCH, ffe2.SNAP = KDIR, RECORD2, BATCH, struct.Struct("<iihh")
    ffe2.boot, ffe2.normals, ffe1.Game = boot, normals, Game
    ffe2.frames(card)


def halves(card, images=256, every=False):
    """THE SCROLL IN HALF-STEPS on this table (FLIPPER-SPEC 67): ffe12.py's look
    at the finished frame of every refresh, over this table's own game - with the
    loose things and the second box of the ball over them."""
    import ffe12
    ffe2.SIM, ffe2.RECORD2, ffe2.BATCH = KDIR, RECORD2, BATCH
    class HGame(Game):
        def __init__(self, *a):
            super().__init__(*a)
            HPicture.g = self

    class HPicture(Picture):
        def observed(self, m):                    # (a CGA's registers are the look's)
            return self.seen(m, self.g)[0] if self.busy() else super().observed(m)

        def bbox(self, o, e):
            o = o.copy()
            o[o == 9] = e[o == 9] if o.shape == e.shape else 9
            return super().bbox(o, e)

        def busy(self):
            self.in_ = not getattr(self, "in_", False)
            return self.in_
    plain, late = ffe12.Glass.wrong, set()

    def wrong(self, obs, st, poses, balls=()):
        """ffe12's, but a loose thing that MOVED in this image is judged as a sprite
        that changes pose is there: its lines go down after the present and can be
        behind the beam for one refresh (FLIPPER-SPEC 52). Those are counted."""
        was = getattr(self, "seen_", None)
        if was is None or st["frames"] != was[1]["frames"]:
            was = self.seen_ = (was[1] if was else st, dict(st))
        w = plain(self, obs, st, poses, balls)
        moved = [q for a, b in zip(was[0]["loose"], st["loose"]) if a != b for q in (a, b) if q[0] != 0xFF]
        if w and moved and not plain(self, obs, st, poses, tuple(balls) + tuple(dict(bx=x, by=y) for _, x, y in moved)):
            late.add(st["frames"])
            return 0
        return w
    ffe2.boot, ffe2.normals, ffe1.Game, ffe1.Picture, ffe12.Glass.wrong = boot, normals, HGame, HPicture, wrong
    ok = (ffe12.every if every else ffe12.run)(card, images, 0, attract=False)      # (every: FLIPPER-SPEC 101.4)
    print("     a loose thing that moved, its lines behind the beam for a refresh: %d image(s)" % len(late))
    return ok and len(late) <= 4


def pages(card):
    """THE HELP PAGES of this table (FLIPPER-SPEC 66.8), from a game in MONO with a ball in
    flight, from one whose VIDEO card has just gone in (its colours still owed), from Turbo and
    from attract: each page forward and round against sim/ffhelp.py's own render of the chunk in
    640K.FFT over the table as the card holds it, IN ITS OWN LOOK whatever the game's - on the VGA
    every one of the 256 colours but the ball's, on the CGA the glass itself in that set - then
    shut: the claims, the cover's map, the VGA's memory and the engine as they were (ffe11.py's
    checks), the game's colours again, and the glass right in the images that follow."""
    import ffe11
    np = ffe11.np
    kh = ffk640.load_khelp()

    class Help(ffe11.Help):
        def __init__(self, g):
            self.g, self.m, self.card = g, g.m, g.card
            f = (ffe1.B / "640K.FFT").read_bytes()
            for i in range(struct.unpack_from("<H", f, T.A["FFT_NCHUNK"])[0]):
                cid, _, fl, _, off, plen, ulen = struct.unpack_from("<BBBBIHH", f, T.A["FFT_DIR"] + T.A["FFD_SIZE"] * i)
                if cid == T.A["FFC_HELP"]:
                    self.raw = ffe11.os88lz.decompress(f[off:off + plen], ffe11.os88lz.LZ4, ulen) if fl & T.A["FFDF_LZ4"] else f[off:off + plen]
            self.raw = bytes(self.raw)
            assert self.raw == ffk640.help_words(), "the file's pages are not khelp.py's"
            self.d, self.pic, self.spr = ffe11.ffhelp.decode(self.raw), Picture(self.card), T.sprites(self.card)
            self.tl, self.bad, self.times = {"vga": 600, "cga": 600, "herc": 936}[self.card], [], []
            self.room = T.A["FFCV_FINE" + {"vga": "V", "cga": "C", "herc": "H"}[self.card]]
            self.tag = ""

        def expected(self, pose, lit=None):
            keep, self.pic.d = self.pic.d, dict(self.pic.d, view=self.tl)
            out = self.pic.expect(dict(cam=0, pose=pose, hide=1, skin=0, loose=[]))
            self.pic.d = keep
            return out

        def dac(self):
            self.m.outb(0x3C7, 0)
            return [tuple(self.m.inb(0x3C9) & 63 for _ in range(3)) for _ in range(256)]

        def colours(self, look, what):
            """Every colour the card has is look `look`'s: the VGA's DAC, the CGA's glass."""
            name = ffk640.LOOKS[look]
            if self.card == "cga":
                wd, ht, rgb = self.m.fbuf()         # (not the border's lines, where MartyPC paints a debug colour)
                rgb = np.frombuffer(rgb, np.uint8).reshape(ht, wd, 3)[8:192].reshape(-1, 3)
                a, b = ffk640.cga_sets()[2 * look:2 * look + 2]
                got = {tuple(map(int, c)) for c in np.unique(rgb, axis=0)}
                if a == 0x1E:                       # (640 dots of one ink; MartyPC has a debug colour of its own there)
                    ok = all(max(c) - min(c) < 24 or c[0] > c[2] + 50 for c in got) and len(got) > 1
                else:
                    ok = got <= set(self.pic.SETS.get(a << 8 | b) or self.pic.SETS[b]) and len(got) > 2
                if not ok:
                    self.fail("%s: the glass is in %s, not in the set of %s" % (what, sorted(got), name))
            if self.card != "vga":
                return
            art, led, runs, asleep, on, off, _, _ = ffk640.look_colours(name)
            six = lambda c, n: [tuple(v >> 2 for v in c[3 * i:3 * i + 3]) for i in range(n)]      # noqa: E731
            want = dict(enumerate([c] for c in six(art, 64)))
            want.update({80 + i: [c] for i, c in enumerate(six(led, 16))})
            info = ffk640.build_json()["runs"]
            for n in ffk640.RUN_ORDER:
                k = info[n]["n"]
                sets = [six(f, k) for f in runs[n][1]] + ([six(asleep[n], k)] if asleep[n] else [])
                want.update({info[n]["start"] + i: [q[i] for q in sets] for i in range(k)})
            lit, dark, got = six(on, 98), six(off, 98), self.dac()
            for i in range(98):                     # (a lamp may be partly lit: between the two, or past it to white)
                lo, hi = [min(a, b) for a, b in zip(lit[i], dark[i])], [(max(a, b) + 63) // 2 for a, b in zip(lit[i], dark[i])]
                if not all(a - 1 <= v <= b + 1 for a, v, b in zip(lo, got[158 + i], hi)):
                    want[158 + i] = [lit[i], dark[i]]
            off = [k for k, c in want.items() if got[k] not in c]
            if off:
                self.fail("%s: %d colours are not the look %s's: %s" % (what, len(off), name, [(k, got[k]) for k in off[:5]]))

        def page(self, k):
            look, own = kh.LOOKS[k][0], np.arange(256)
            d = self.d
            if self.card == "vga":              # (its four colours are entries of the table's)
                own[240:244] = kh.LOOKS[k][1:]
                r = ffe11.ffhelp.render("vga", dict(d, colours=[(i, i, i) for i in range(4)]), k,
                                        np.dstack([self.table(), np.ones((600, 320), np.uint8), np.full((600, 320), 77, np.uint8)]), self.font())
                want = np.where(r[..., 2] == 77, r[..., 0], own[240 + (r[..., 0] >> 2).clip(0, 3)])
            elif self.card == "cga" and look == 0:  # (MONO is 640 dots of one ink: its accent is white)
                white = lambda v: v.replace("\x02", "\x03") if isinstance(v, str) else v         # noqa: E731
                r = dict(d, pages=[dict(p, items=[tuple(map(white, it)) for it in p["items"]]) for p in d["pages"]])
                r["foot"] = "\x03" + r["foot"]
                keep, self.d = self.d, r
                want, self.d = self.render(k, self.table(), self.font()), keep
                want[23 * 8:, 35 * 8:] = np.where(want[23 * 8:, 35 * 8:] == 1, 3, want[23 * 8:, 35 * 8:])
            else:
                want = self.render(k, self.table(), self.font())
            n = int((self.screen() != want).sum())
            if n:
                self.fail("%s, page %d: %d pixels are not the reference's" % (self.tag, k + 1, n))
            self.m.advance(frames=2)            # (a frame of it on the glass)
            M.write_png_rgb(str(ffe1.OUT / ("help-k640-%s-%d.png" % (self.card, k + 1))), *self.m.fbuf())
            self.colours(look, "%s, page %d" % (self.tag, k + 1))
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m = g.m
        m.advance(frames=30)
        m.key("Space"); m.advance(frames=500)     # (a ball on its way)
        h = Help(g)
        end, seen, bad = g.eat("..@ffe_t_end"), 0, 0
        put = lambda n, *v: m.write(g.eat(n), struct.pack("<%dH" % len(v), *v))    # noqa: E731

        def images(n):
            m.bp_exec(end)
            for _ in range(n):
                m.run()
                assert m.wait_stop(60) == "breakpoint"

        def still(cards, mode=0, turbo=0):        # the ball stopped, the model as the host says
            m.pause()
            m.write(g.eat("ffs_x"), struct.pack("<iihh", 176 * 256, 180 * 256, 0, 0))
            put("ffs_state", 7); put("ffs_clip", 0); put("ffs_timer", 30000); put("ffs_cards", *cards)
            put("ffs_mode", mode); put("ffs_mode_t", 9000); put("ffs_turbo", turbo); put("ffs_heat", 0)

        def attract():
            put("ffs_state", T.A["FFST_OVER"]); m.write(g.eat("ffa_auto"), b"\1")
            put("ffa_over", 1000); m.write(g.eat("ffe_clip"), b"\xff")
            images(40)
            assert m.read(g.eat("ffe_attr"), 1)[0], "attract did not begin"
        CASES = [("MONO, a ball in flight", lambda: None, 0, 0), ("VIDEO's third card just in", lambda: (still([3, 1, 1, 1, 1]), images(2)), 3, 1),
                 ("Turbo", lambda: (still([3, 2, 2, 2, 3], 0, 1), images(30)), 4, 0), ("attract", attract, None, 0)]
        for name, prep, look, owed in CASES:
            prep()
            h.tag, wrong, look = name, len(h.bad), g.state()["look"] if look is None else look
            h.to("..@ff_t_frame")
            s = dict(eng=m.read(g.ebase, g.e["ffe_end"]), mod=m.read(g.vbase, g.v["ffv_end"]), heap=h.heap(), st=g.state())
            if card == "vga":
                s["vram"], s["dac"] = h.vram(), h.dac()
            else:
                s["table"], s["stale"] = h.table(), 1
            m.bp_exec()
            m.key("KeyH", down=True, up=False)
            h.to(ffe11.HWAIT)
            h.release("KeyH")
            n = len(h.d["pages"])
            at = m.read(g.at("ff_hpage"), 1)[0]
            for k in range(n + 1):
                h.to(ffe11.HWAIT)
                h.page((at + k) % n)
                if k < n:
                    h.turn("ArrowRight")
            h.turn("ArrowLeft")                   # (a page back goes back a look)
            h.to(ffe11.HWAIT)
            h.page((at + n - 1) % n)
            m.key("KeyH", down=True, up=False)
            h.to("..@ff_t_frame")
            cov = g.v["ffv_cov"]
            if not s["mod"][g.v["ffv_cvmask"]]:   # (no cover: its map is never read, and is help's leavings)
                g.v["ffv_cov"] = g.v["ffv_end"]
            if card == "vga" and s["mod"][g.v["ffv_lln"]]:
                m.write(g.vat("ffv_lln"), b"\0")  # (it was so before)
            h.same(s, "%s, after help" % name)
            g.v["ffv_cov"] = cov
            if card == "vga":
                h.colours(look, "%s, after help" % name)
                now = h.dac()
                off = [k for k in range(256) if now[k] != s["dac"][k] and not 64 <= k < 80 and not 96 <= k < 158]
                left = lambda b, a: [b[a + 10 * r + 8:a + 10 * r + 10] for r in range(13)]      # noqa: E731
                was, is_ = left(s["mod"], g.v["ffv_prn"]), left(m.read(g.vbase, g.v["ffv_end"]), g.v["ffv_prn"])
                if any(a[1] != b[1] or b[1] and not 1 <= b[0] <= b[1] for a, b in zip(was, is_)):      # (RN_LEFT, RN_N: they turned meanwhile)
                    h.fail("%s, after help: a run is at no frame of its own: %s, before %s" % (name, is_, was))
                if off and not owed:
                    h.fail("%s, after help: colours %s are not what they were" % (name, off[:8]))
                if owed and not off:
                    h.fail("%s: nothing was owed as help opened: the check proves nothing" % name)
            m.bp_exec()
            m.key("KeyH", down=False, up=True)
            pic, hist = h.pic, []
            if card == "herc" and pic.yoff is None:
                m.run()
                ffe1.check(g, pic, 4)             # (finds where the Hercules's field sits)
            m.bp_exec(end)
            pic.look = g.state()["look"]
            for q in range(60 if not seen else 24):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                obs, now = pic.seen(m, g)
                if hist:
                    seen += 1
                    w = min(pic.judge(obs, st, now) for st in hist)
                    if w and name == "attract" and card == "cga":     # (a lamp on the view's edge rows: 64.6)
                        obs[:4] = obs[-4:] = 9
                        w = min(pic.judge(obs, st, now) for st in hist)
                    bad += w > 0
                hist = (hist + [now])[-2:]
            if card == "cga":
                h.colours(now["look"] if name == "attract" else look, "%s, play after help" % name)
            m.bp_exec()
            m.run()
            print("     %s, %s: %s" % (card, name, "ok" if len(h.bad) == wrong else "WRONG"))
        print("==== %s: 640K's help: %d pages and round from %d states, %s; %d images after it, %d wrong"
              % (card, n, len(CASES), "all the reference's, each in its look, and all as it was" if not h.bad else "%d WRONG" % len(h.bad), seen, bad))
    return not h.bad and not bad


class Picture(ffe1.Picture):
    """ffe1's, but every colour is judged - this table's turning ones are not
    where Event Horizon's are, and all of them land in the blank - and a dark
    display is entry 80, which only the displays use here (255 is the
    speaker's cone). The loose things (FLIPPER-SPEC 81) lie over the boxes and
    under the ball."""

    def __init__(self, card):
        real, T.sprites = T.sprites, lambda c: [dict(f, lamp=1) if "loose" in f else f for f in real(c)]
        try:
            super().__init__(card)
        finally:
            T.sprites = real
        self.loose = ffk640.loose_pics(card)
        self.balls = [self.frames, self.frames]
        if card == "vga":                         # (the phosphor: FLIPPER-SPEC 83)
            roll, blur = ffk640._as_phosphor(lambda: ffk640.ball_pixels("vga"))[:2]
            self.balls[1] = [self.np.array([list(r) for r in f], dtype=self.np.uint8) for f in roll + blur]
        self.sets, self.regs = ffk640.cga_sets(), (0x2E, 0x30)

    def expect(self, st, fine=False):
        np, top = self.np, self.top(st, fine)
        self.frames = self.balls[st["skin"]]
        pic = super().expect(dict(st, hide=1), fine)
        for p, x, ln in st["loose"]:
            if p == 0xFF:
                continue
            if p >= T.A["FFLX_BALL"]:
                f, (hx, hy) = self.frames[p - T.A["FFLX_BALL"]], self.rhot
                self.lay(pic, np.where(f == 255, 255, f + (64 if self.card == "vga" else 0)), 255, x - hx, ln - hy - top)
            else:
                f, hx, hy, hole = self.loose[p]
                self.lay(pic, f, hole, x - hx, ln - hy - top)
        if not st.get("hide"):
            f = self.frames[st["bfr"]]
            nroll = T.A["FFB_NROLL"]
            hx, hy = self.rhot if st["bfr"] < nroll else self.bhot[(st["bfr"] - nroll) // 3]
            self.lay(pic, np.where(f == 255, 255, f + (64 if self.card == "vga" else 0)), 255, st["bx"] - hx, st["by"] - hy - top)
        return pic

    def seen(self, m, g):
        """The last finished frame and the state now. (The look is told in the
        image before its registers go: the one before is the glass's)"""
        now = g.state()
        look = getattr(self, "look", now["look"])
        self.regs = tuple(self.sets[2 * look:2 * look + 2]) if look < 11 else (0x2E, 0x30)
        self.look = now["look"]
        return self.observed(m), now

    # a real CGA's sets (FLIPPER-SPEC 82): the colours of 0 to 3
    SETS = {0x30: ((0, 0, 0), (85, 255, 255), (255, 85, 255), (255, 255, 255)),
            0x10: ((0, 0, 0), (85, 255, 85), (255, 85, 85), (255, 255, 85)),
            0x2E30: ((0, 0, 0), (85, 255, 255), (255, 85, 85), (255, 255, 255)),
            0x2E31: ((0, 0, 170), (85, 255, 255), (255, 85, 85), (255, 255, 255)),
            0x20: ((0, 0, 0), (0, 170, 170), (170, 0, 170), (170, 170, 170)),
            0x00: ((0, 0, 0), (0, 170, 0), (170, 0, 0), (170, 85, 0)),
            0x2E20: ((0, 0, 0), (0, 170, 170), (170, 0, 0), (170, 170, 170))}

    def observed(self, m):
        """ffe1's; a CGA's by the look the guest says it is in: 640 x 200 in
        black and white has colour 1 as the right dot of a pair, 2 the left."""
        if self.card != "cga":
            return super().observed(m)
        np = self.np
        a, b = self.regs
        wd, ht, rgb = m.fbuf()
        v = np.frombuffer(rgb, dtype=np.uint8).reshape(ht, wd, 3).astype(np.int32)
        if a == 0x1E:
            lit = v.sum(-1) > 96
            out = (lit[:, ::2] * 2 + lit[:, 1::2]).astype(np.uint8)
            # (in this mode MartyPC paints what it draws while a write to the card
            # catches it up in a colour of its own, CGA_DEBUG2_COLOR: not judged)
            odd = v[..., 0] > v[..., 2] + 50
            out[odd[:, ::2] | odd[:, 1::2]] = 9
        else:
            v = v[:, ::2] if wd == 640 else v
            pal = np.array(self.SETS.get(a << 8 | b, self.SETS.get(b)))
            out = ((v[:, :, None, :] - pal[None, None]) ** 2).sum(-1).argmin(-1)
        y0 = (ht - self.d["view"]) // 2
        return out.astype(np.uint8)[y0:y0 + self.d["view"]]

    def judge(self, obs, st, after):
        """Pixels wrong of a glass that shows state `st` - or, a sprite at a
        time, the pose it has in the state after: what the wheel commits goes
        on to the image that is showing (ffe_wheel), whole."""
        w = lambda s: self.wrong(*self.undisplay(obs.copy(), self.expect(s), self.top(s)))      # noqa: E731
        bad = w(st)
        if bad and after:
            pose = list(st["pose"])
            for i, f in enumerate(T.sprites(self.card)):
                if pose[i] != after["pose"][i] and f["cls"] != "MUST":
                    keep, pose[i] = pose[i], after["pose"][i]
                    b = w(dict(st, pose=pose))
                    if b < bad:
                        bad = b
                    else:
                        pose[i] = keep
        return bad

    def lay(self, pic, f, hole, x, y):
        """A picture with holes, its left edge at world x, its first line y of
        the view."""
        for r in range(f.shape[0]):
            if 0 <= y + r < pic.shape[0]:
                row = pic[y + r, x * self.xs:x * self.xs + f.shape[1]]
                row[f[r] != hole] = f[r][f[r] != hole]

    def undisplay(self, obs, exp, top, only=None):
        obs, exp = super().undisplay(obs, exp, top, only)
        if self.card == "vga":
            for x, y in T.DISPLAYS:
                a, b = max(y - top, 0), min(y + 48 - top, exp.shape[0])
                if a < b:
                    exp[a:b, x:x + 128] = 80
        return obs, exp

    def wrong(self, obs, exp, fine=False):
        np = self.np
        if self.card == "cga":
            obs = np.where(obs[:exp.shape[0]] == 9, exp, obs[:exp.shape[0]]) if (obs == 9).any() else obs
        if self.card != "vga":
            return super().wrong(obs, exp, fine)
        np, bad = self.np, 0
        for i in np.unique(exp):
            v = obs[:exp.shape[0]][exp == i]
            bad += int(v.size - np.unique(v, return_counts=True)[1].max())
        return bad


class Hand:
    """kchecks.py's player at the machine's keys: it looks at the guest's own
    state once an image and holds what it would hold."""
    KEYS = {1: "ShiftLeft", 2: "ShiftRight", 4: "Space"}

    def __init__(self, g, seed):
        sys.path.insert(0, str(KDIR))
        ffk640.ksim_()                            # (its ktable imports sim's fftable: loaded its way)
        import kchecks
        self.g, self.S = g, kchecks.new_sim(RATE[g.card])
        self.A, self.down = kchecks.Auto(self.S, seed), 0

    def look(self):
        g, S = self.g, self.S
        w = lambda n, k="H": struct.unpack("<" + k, g.m.read(g.eat(n), struct.calcsize("<" + k)))      # noqa: E731
        S.x, S.y = w("ffs_x", "ii")
        S.state, S.lit, S.bus_lock, S.turbo, S.hot, S.heat, S.t = (
            w("ffs_" + n)[0] for n in "state lit bus_lock turbo hot heat t".split())
        S.cards = list(w("ffs_cards", "5H"))
        S.band = w("ffk_band", "B")[0]
        want = self.A.keys() & 7
        for bit, key in self.KEYS.items():
            if (want ^ self.down) & bit:
                g.m.key(key, down=bool(want & bit), up=not want & bit)
        self.down = want


def played(card, images, shots=True, seed=0):
    """THE GLASS AGAINST THE PICTURE WITH THE GAME PLAYED BY REAL KEYS: each
    finished frame compared with what the guest's state says is on it - the
    plate under the view, the four flippers in the poses it reports, the
    chips that are gone, the ball at its place or none (ffe1.Picture) - at
    half refresh, and at every refresh. The Shifts are held 8 images in 20 (seed:
    kchecks.py's player holds them, one rate only, and what it built is told);
    pictures go to build/flipper/k640-*.png."""
    import random
    ok = True
    with boot(card) as ui:
        g = Game(ui, card)
        g.shot("k640-%s-window.png" % card)
        print("==== %s: load, Enter to the first frame: %.1f s (%.1f in reads, %.1f unpacking, %d reads)"
              % ((card,) + g.start()))
        m, pic = g.m, Picture(card)
        drops = lambda: struct.unpack("<I", m.read(g.eat("ffs_drops"), 4))[0]      # noqa: E731
        names = {v: k for k, v in dict(PLAY=0, WAIT=1, CARRY=2, DRAINED=3, OVER=4, BUS=5, DRIVE=6, FREEZE=7).items()}
        for rate, key, on in (("half refresh", "Digit1", False), ("every refresh", "Digit2", True)):
            g.setting(key, T.A["FFS_RATE2"], on)
            rnd = random.Random(5)
            m.bp_exec(g.eat("..@ffe_t_end"))
            s0 = g.state()
            prev = older = None
            first = [i for i, f in enumerate(T.sprites(card)) if f["drv"][0] == "DROP"][0]
            swing = T.simmods()[1]["flippers"]
            seen, bad, worst, met, poses, gone, cams = 0, 0, 0, {}, set(), set(), set()
            down, posebad, loose = {}, 0, set()
            hand = Hand(g, seed) if seed else None
            if hand and on:
                break
            for i in range(images):
                if hand:
                    hand.look()
                for k in ("ShiftLeft", "ShiftRight") if not hand else ():
                    want = i % 20 < 8 if i < 200 else rnd.random() < 0.4 if i % 6 == 0 else down.get(k, False)
                    if want != down.get(k, False):
                        m.key(k, down=want, up=not want)
                        down[k] = want
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                obs, now = pic.seen(m, g)
                now["st"], now["dr"] = g.word(g.eat("ffs_state")), drops()
                fp = struct.unpack("<4H", m.read(g.eat("ffs_fp"), 8))  # (each flipper's pose, all of its sprites)
                want = [(p * 5 + f["swing"] // 2) // f["swing"] for p, f in zip(fp, swing)]
                asked = list(now["pose"][:first])
                if asked != want[:3] + want[3:] * (first - 3):
                    posebad += 1
                    print("     THE FLIPPERS at image %d: poses %s, the model's places %s" % (i, asked, fp))
                if prev is not None and prev["frames"] > 1:
                    if card == "herc" and pic.yoff is None:
                        pic.wrong(obs, pic.expect(prev))
                    w = pic.judge(obs, prev, now)
                    if w and older:
                        w = min(w, pic.judge(obs, older, prev))
                    seen += 1
                    if w:
                        bad, worst = bad + 1, max(worst, w)
                        if bad <= 3:
                            g.shot("k640-%s-wrong%d.png" % (card, bad))
                            st = prev
                            print("     wrong image %d: %d pixels at %s, state %s" % (i, w, pic.bbox(
                                *pic.undisplay(obs.copy(), pic.expect(st), pic.top(st))),
                                {k: v for k, v in st.items() if k != "pose"}))
                older, prev = prev, now
                loose |= {(k, v[0] if v[0] < 256 else 256) for k, v in enumerate(now["loose"]) if v[0] != 255}
                name = names[now["st"]]
                if name not in met or (name == "PLAY" and met[name] in (30, 90, 160, 300)):
                    if shots and not on:
                        g.shot("k640-%s-%s%s.png" % (card, name.lower(), "%d" % met[name] if name in met else ""))
                met[name] = met.get(name, 0) + 1
                poses |= {(k, v) for k, v in enumerate(now["pose"][:4])}
                cams.add(now["cam"])
                new = {k for k in range(24) if not now["dr"] >> k & 1}
                if shots and new - gone and len(gone) == 0:
                    g.shot("k640-%s-chip.png" % card)
                gone |= new
            for k, v in down.items():
                if v:
                    m.key(k, down=False, up=True)
            s1 = g.state()
            if hand:
                print("     the player: cards %s, parts %d, programs %d, ball %d; shown loose %s" % (
                    hand.S.cards, g.word(g.eat("ffs_parts")), g.word(g.eat("ffs_progs")), g.word(g.eat("ffs_ball")),
                    sorted(loose)))
            m.bp_exec()
            m.run()
            print("  %s: %d images judged, %d wrong (worst %d pixels); %d frames, %d late; states %s; %d of 24 flipper "
                  "poses; chips gone %s; the view at %d to %d" % (rate, seen, bad, worst, s1["frames"] - s0["frames"],
                  s1["miss"] - s0["miss"], met, len(poses), sorted(gone), min(cams), max(cams)))
            ok = ok and not posebad and (on or not bad)
        m.key("Escape")
        m.advance(frames=30)
        g.shot("k640-%s-after.png" % card)
    return ok


def story(card, secs=None):
    """A game that meets every page and every clip (FLIPPER-SPEC 87): the player
    alone for a while, then the model put where each thing begins. -> what
    tests/flipper/ffkpage.js answers: the keys, the pages, the dots."""
    rate, per = RATE[card], 4
    at, stage, hold, t = lambda s: int(s * rate / per), [], [], 13.0                  # noqa: E731
    calm = dict(mode=0, mode_t=0, dlit=1, tilted=0, turbo=0, heat=0, hot=0, save_t=0, parts=0, clip=0, bus_lock=0, gate=1)
    for n in range(1, 6):                              # each program: the drive, its page, the bus, its run, its end
        stage.append([at(t), dict(calm, to="DISK", next_mode=n, cards=[3, 1, 1, 1, 1])])
        stage.append([at(t + 7), dict(mode_t=rate // 2)])
        if n == 4:                                     # (two slots of the three already)
            stage[-1:] = [[at(t + 7), dict(to="SLOT:3", recalc=0b10001, mode=4)], [at(t + 9.5), dict(mode_t=rate // 2)]]
            t += 2.5
        t += 9
    stage.append([at(t), dict(calm, to="DISK", progs=31, cards=[3, 2, 1, 1, 0])])      # it boots
    stage.append([at(t + 9), dict(to="CHIP")])
    stage.append([at(t + 13), dict(mode_t=rate // 2, xlit=0, fulls=0)])
    t += 17
    stage.append([at(t), dict(calm, to="CHIP", fulls=0, xlit=0)])                      # the last chip; HLT; its ball
    stage.append([at(t + 6), dict(calm, to="CAP", pch=0, pcv=4000, pcup=1, xlit=1)])
    t += 11
    stage.append([at(t), dict(calm, to="BUG", kickback=0)])
    stage.append([at(t + 2.2), dict(calm, to="SWITCH", kickback=1)])
    stage.append([at(t + 4.4), dict(calm, to="DRIVESHUT", cards=[1, 1, 1, 0, 1], gate=0)])
    stage.append([at(t + 6), dict(calm, to="SLOT:2", cards=[1, 1, 1, 1, 1], lit=7, dlit=0)])
    stage.append([at(t + 8.2), dict(calm, to="SLOT:2", cards=[3, 3, 3, 3, 3], lit=7)])
    t += 10.4
    for k in range(15):                                # each card at each level
        i, lv = k % 5, k // 5
        stage.append([at(t), dict(calm, to="SLOT:%d" % i, cards=[lv] * 5, parts=lv + 1, lit=i, progs=0)])
        t += 3.6 + 1.5 * (i == 0)
    stage.append([at(t), dict(calm, to="CAP", turbo=1, cards=[3, 3, 3, 3, 3])])        # Turbo, too long
    stage.append([at(t + 4), dict(to="CAP", turbo=1, heat=ffk640.sim(card).K["HEAT_MAX"] - 300)])
    t += 12
    stage.append([at(t), dict(calm, to="DRAIN", save_t=500)])                          # a ball saved
    t += 7
    stage.append([at(t), dict(calm, to="DRAIN", ball=1, extra=0, kb=144, cards=[1, 1, 2, 1, 1])])        # one lost
    t += 4
    stage.append([at(t), dict(calm, to="CAP", tilt_m=0)])                              # shaken until it tilts
    hold += [[at(t) + 4 * k, at(t) + 4 * k + 1, 8] for k in range(1, 20)]
    stage.append([at(t + 3), dict(to="DRAIN")])
    t += 7
    hold.append([at(t), at(t + 14), 0])                # (served, and then nobody gets off the bus)
    stage.append([at(t), dict(calm, state=3, timer=2, ball=2)])
    hold.insert(0, [at(t + 1), at(t + 1) + 1, 1])
    # (the ball left of 24 on the bus as its page is drawn, where a drop from VIDEO's slot puts it: its
    # picture once went a row down, and a spot stayed until the page went - FLIPPER-SPEC 105.2)
    stage.append([at(t + 5), dict(turns=3)])
    stage.append([at(t + 5.3), dict(x=22 * 256 - per * ffk640.sim(card).K["BUS_V"], bus_d=1, turns=0)])
    t += 14
    stage.append([at(t), dict(calm, to="DRAIN", ball=3, score=702900, extra=0, kb=208)])   # the game's end, a new best
    t += 19
    q = dict(card=card, rate=rate, per=per, images=at(min(secs or t, t)), seed=8, hold=hold, stage=stage)
    out = subprocess.run(["node", str(ROOT / "tests/flipper/ffkpage.js")], input=json.dumps(q), check=True,
                         capture_output=True, text=True).stdout
    return json.loads(out)


def put_stage(g, f, edges):
    """A stage's fields into the guest's model (story, ffkpage.js), between two images."""
    m = g.m
    put = lambda n, b: m.write(g.eat(n), b)            # noqa: E731
    for k, v in f.items():
        fmt = "<5H" if isinstance(v, list) else "<i" if k in ("x", "y", "score") else "<I" if k == "drops" else "<H"
        v = v if isinstance(v, list) else [v & 0xFFFF if fmt == "<H" else v]
        put("ffs_" + k, struct.pack(fmt, *v))
        if k in ("score", "kb", "ball"):   # (what the last step with events left, as the display kept it)
            put("ffkw_%s0" % k, struct.pack(fmt, *v)[:1 if k == "ball" else 4])
    if "x" in f:
        put("ffe_tjk", b"\1")
    if "bus_d" in f:                       # (the eighth of the bus it was in: no tick for a ball that was put there)
        put("ffkw_oct", b"\0")
    if "turbo" in f:                       # (its rules set the steps with it)
        m.write(g.eat("ffq") + T.A["FFQ_STEPS"], struct.pack("<H", 5 if f["turbo"] else 4))
        # (the image that has just ended may have its steps still to count, and those were of the Turbo there was:
        # they are counted for it, and the next image's are of this one - in play Turbo comes and goes in a step)
        w_ = lambda n: g.word(g.eat(n))                # noqa: E731
        owes, was = (w_("ffs_t") - w_("ffkw_t")) & 0xFFFF, w_("ffkw_tb")
        owes = owes * 4 // 5 if was else owes
        if m.read(g.eat("ffkw_up"), 1)[0]:
            m.write(g.eat("ffkw_m") + 2, struct.pack("<H", (g.word(g.eat("ffkw_m") + 2) - owes) & 0xFFFF))
        put("ffkw_turn", struct.pack("<H", w_("ffkw_turn") + owes)); put("ffkw_t", struct.pack("<H", w_("ffs_t")))
        put("ffkw_tb", struct.pack("<H", f["turbo"]))
    if "gate" in f:                        # (what a fast move asks first: the door's and the bank's edges)
        put("ffp_sg1", struct.pack("<H", 0 if f["gate"] else edges[0]))
    if "drops" in f:
        put("ffp_sb1", struct.pack("<H", edges[1] if f["drops"] else 0))


def displays(card, secs=None):
    """WHAT THE DISPLAYS SHOW IS WHAT THE PAGE SHOWS (FLIPPER-SPEC 87): the same
    game, key for key, played by the page the owner has played (its own scripts:
    ffkpage.js) and by the guest through its real frame. At every image the text
    layer - or the clip's - must be the page's own dots, of this image or of one
    of the last few: how many is what is counted. And the glass: each display's
    lines in the view are the layer's, as they stood within half a second."""
    ref = story(card, secs)
    import ffdmd
    F = [bytes.fromhex(f) for f in ref["frames"]]
    names = {v: k for k, v in enumerate(ffk640.PAGE_ORDER)}
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, pic = g.m, Picture(card)
        np = pic.np
        g.setting("Digit1", T.A["FFS_RATE2"], False)
        m.pause()
        m.write(g.eat("ffe_tn"), struct.pack("<H", 0))
        m.write(g.eat("ffe_tgo"), b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        s0 = g.state()
        put = lambda n, b: m.write(g.eat(n), b)        # noqa: E731
        put("ffe_ti", b"\0\0"); put("ffe_tn", struct.pack("<H", 255)); put("ffe_tin", bytes([ref["images"][0][0]]))
        put("ffe_tgo", b"\3")
        if os.environ.get("FF_DARK"):                  # (the displays never written: what the late frames are without)
            put("ffth", m.read(g.eat("ffth"), 56) + b"\0\0")
        m.bp_exec(g.eat("..@ffe_t_end"))
        stage, edges = {}, struct.unpack("<HH", m.read(g.eat("ffp_sg1"), 2) + m.read(g.eat("ffp_sb1"), 2))
        for i, f in ref["stage"]:
            stage.setdefault(i, {}).update(f)
        bss, lag, bad, pages, clips, cbad, hist, off, late_, most, other, apart, glass, was_, shot, before, ages, waits = g.vat("ffv_dbss"), {}, 0, {}, {}, [], [], 0, [], RATE[card] // 8, [], None, [0, 0], None, {}, None, [0] * 24, {}
        clock, before_ = [], ("", "", False)
        for i, (keys, page, a, b, state, x, y, score, over_, dots, more) in enumerate(ref["images"]):
            if i in stage:
                put_stage(g, stage[i], edges)
            put("ffe_tin", bytes([keys] * 2)); put("ffe_ti", b"\0\0")      # (the index moves on behind the stop)
            m.run()
            if m.wait_stop(60) != "breakpoint":
                g.shot("k640-%s-stuck.png" % card)
                raise AssertionError("image %d never ended (%s)" % (i, m.status()))
            w = lambda n, k="H": struct.unpack("<" + k, m.read(g.eat(n), struct.calcsize("<" + k)))      # noqa: E731
            got = w("ffs_state") + w("ffs_x", "ii") + w("ffs_score", "i")
            if got != (state, x, y, score):
                off += 1
                if off == 1:
                    print("     THE GAMES PART at image %d: the page's state, place and score %s, the guest's %s"
                          % (i, (state, x, y, score), got))
                    print("       its speed, the captive ball, the bug, band, switch, door, lit slot, chips, cards: %s, the guest's %s; an image before %s" % (
                        more, sum((w("ffs_" + n) for n in ("vx", "vy", "pch", "pcv", "bug_i", "bug_on")), ()) + w("ffk_band", "B")
                        + w("ffs_kickback") + w("ffs_gate") + w("ffs_lit") + w("ffs_drops", "I") + w("ffs_cards", "5H"), ref["images"][i - 1][4:8] + ref["images"][i - 1][10]))
                if off > 40:
                    break
            clip = m.read(g.eat("ffe_clip"), 1)[0]
            on, over = m.read(bss, 384), m.read(bss + 384, 384)
            # THE MESSAGE'S CLOCK is the page's (FLIPPER-SPEC 105.1): the same message with as much left, to the STEP,
            # an image being four. The guest is read before the image's end, where one without a look is counted: what
            # it is still to take off goes off here (four of Turbo's five steps are counted)
            mq = m.read(g.eat("ffkw_m"), 4)
            mine = ("", 0) if mq[0] == 255 else (ffk640.PAGE_ORDER[mq[0]], struct.unpack("<h", mq[2:])[0])
            owes = (g.word(g.eat("ffs_t")) - g.word(g.eat("ffkw_t"))) & 0xFFFF
            if mine[0] and m.read(g.eat("ffkw_up"), 1)[0]:
                mine = (mine[0], mine[1] - (owes * 4 // 5 if g.word(g.eat("ffkw_tb")) else owes))
            its = (ref["said"][i][0], round(ref["said"][i][1] * RATE[card]))
            if mine[0] != its[0] and (mine[0], its[0]) != before_[:2] and before_[2] or mine[0] == its[0] and mine[0] and mine[1] != its[1]:
                clock.append((i, its, mine))
            before_ = (mine[0], its[0], mine[0] != its[0])
            q = ref["images"][min(i + 1, len(ref["images"]) - 1)]    # (its clock may turn a page an image sooner)
            hist = (hist[:-1] + [(page, a, b, over_, dots), (q[1], q[2], q[3], q[8], q[9])])[-41:]
            # (a page that changes goes over eight rows an image, and what moves
            # on it a thing at a time: each DOT is the page's of one of the last
            # images, and the oldest of them all is what is counted)
            k = 1
            if on not in (F[a], F[b]):
                see = lambda q: (np.frombuffer(q, np.uint8)[:, None] >> np.array([6, 4, 2, 0]) & 3).ravel()      # noqa: E731
                left, k = see(on), None
                todo = np.ones(1536, bool)
                for n, h in enumerate(reversed(hist)):
                    todo &= (see(F[h[1]]) != left) & (see(F[h[2]]) != left)
                    if not todo.any():
                        k = n
                        break
            k = k and max(k - 1, 0) if k is not None else None
            lag[k] = lag.get(k, 0) + 1
            if k is not None:
                pages.setdefault(hist[-2 - k][0], []).append(k)
            if over_ or clip != 0xFF:                  # THE CLIP: its frame, or the one before
                name = over_.split()[1] if over_ else None
                want = [h for h in hist[-4:] if h[3]]
                if clip == 0xFF or not any(F[h[4]] == over for h in want):
                    cbad.append((i, over_, clip))
                else:
                    clips[name] = clips.get(name, 0) + 1
            sp = m.read(bss + 768, 48) if clip == 0xFF and not m.read(g.vat("ffv_dnone"), 1)[0] else b"\xff" * 48
            ages = [ages[r] + 1 if sp[2 * r + 1] != 0xFF else 0 for r in range(24)]
            owed = max(ages)                           # (the row of a display in the view that has waited longest)
            waits[owed // most] = waits.get(owed // most, 0) + 1
            # THE GLASS, one image in five: a display in the view whose rows have all
            # been written, over two images that changed nothing, is the layer's dots
            if i % 5 < 2:
                st = g.state()
                now_ = (on if clip == 0xFF else over, clip, st["cam"], st["shown"] if "shown" in st else 0,
                        m.read(g.vat("fd_nd"), 1)[0], m.read(g.vat("ffv_dcur"), 1)[0], m.read(g.vat("ffv_dnone"), 1)[0])
                if i % 5 and now_ == was_ and not now_[4] and not now_[6] and state != 7:
                    obs = pic.seen(m, g)[0]
                    if card == "herc" and pic.yoff is None:
                        pic.wrong(obs, pic.expect(st))
                    y0, x0 = pic.yoff if card == "herc" and pic.yoff is not None else (0, 0)
                    n, px = (72, 8) if card == "herc" else (48, 4)
                    bx, by = pic.d["disp"][now_[5]]
                    top = pic.top(st)
                    a_, b_ = max(by - top, 0), min(by + n - top, pic.d["view"])
                    if b_ - a_ >= 8 and (st.get("hide") or not by - 40 < st["by"] < by + n + 40):
                        want = np.array(ffdmd.render(card, now_[0], m.read(g.vat("ffv_dmode"), 1)[0], 80 if card == "vga" else 0),
                                        dtype=np.uint8)[a_ + top - by:b_ + top - by]
                        o = obs[y0 + a_:y0 + b_, x0 + bx * px:x0 + bx * px + want.shape[1]]
                        if card == "vga":              # (an index is one colour, and two are two)
                            cols = {int(v): set(int(q_) for q_ in o[want == v].ravel()) for v in np.unique(want)}
                            wrong = sum(len(v) != 1 for v in cols.values()) + (st["look"] != 1 and len(set(map(frozenset, cols.values()))) != len(cols))
                        else:                          # (the CGA's look has no dim: k640-build.json)
                            wrong = int(((o != want) & (o != 9)).sum())
                        glass[0] += 1
                        if wrong:
                            glass[1] += 1
                            if glass[1] <= 3:
                                g.shot("k640-%s-display%d.png" % (card, glass[1]))
                                print("     THE GLASS at image %d (%s): %d of the display's dots are not the layer's%s" % (i, page, wrong, " (look %d: %s)" % (st["look"], cols) if card == "vga" else ""))
                was_ = now_
                pic.look = st["look"]                  # (seen() goes by the look an image ago, and is not asked in each)
            if page != before and page not in shot:
                shot[page] = i + 12
            if i in shot.values() and os.environ.get("FF_SHOTS"):
                g.shot("k640-%s-page-%s.png" % (card, over_.split()[1] if over_ else page))
            before = page
            if k is None or k > most:
                late_.append((i, page, k))
            theirs = ffk640.PAGE_ORDER[min(m.read(g.eat("ffg_pg"), 1)[0], len(ffk640.PAGE_ORDER) - 1)]
            if theirs != page and not over_:           # (the page the guest draws, when it can be seen)
                apart = apart if apart and apart[1:3] == (page, theirs) else (i, page, theirs)
                if i - apart[0] == 3 * most:
                    other.append(apart)
            else:
                apart = None
            if k is None:
                bad += 1
                if str(i) in os.environ.get("FF_DOTS", "").split(","):
                    print("     image %d (%s; the guest's page %s, clip %d): dots that are none of the last forty images'" % (
                        i, page, ffk640.PAGE_ORDER[min(m.read(g.eat("ffg_pg"), 1)[0], 53)], clip))
                    want = F[a]
                    for r in range(24):
                        f = lambda q: "".join(" .+#"[q[16 * r + c // 4] >> (6 - 2 * (c % 4)) & 3] for c in range(64))      # noqa: E731
                        print("       |%s|%s|" % (f(on), f(want)))
        m.bp_exec()
        s1 = g.state()
        n = len(ref["images"])
        late = {k: v for k, v in sorted(lag.items(), key=lambda q: (q[0] is None, q[0] or 0))}
        print("==== %s: %d images of one game, the page's and the guest's; %d pages of %d and %d clips met; behind by so many "
              "images: %s; %d never the page's; %d frames, %d late" % (card, n, len(pages), len(names), len(clips), late, bad,
              s1["frames"] - s0["frames"], s1["miss"] - s0["miss"]))
        print("     another page than the page's for a second and a half: %s" % (other[:20] or "never"))
        runs = []                                      # (runs of images: from, to, the page, how far)
        for i, page, k in late_:
            if runs and runs[-1][1] >= i - 2:
                runs[-1] = (runs[-1][0], i, page, k if k is None or runs[-1][3] is None else max(k, runs[-1][3]))
            else:
                runs.append((i, i, page, k))
        print("     the message that is up, and its time: %d images not the page's%s" % (
            len(clock), ": %s (image, the page's, the guest's)" % clock[:6] if clock else ""))
        print("     more than half a second behind: %d images, in %d runs: %s" % (len(late_), len(runs), runs[:40]))
        never = max([sum(1 for q in late_ if r[0] <= q[0] <= r[1] and q[2] is None) for r in runs] or [0])
        print("     dots that were never the page's, images running at most: %d" % never)
        print("     the glass: %d looks at a display that stands, %d not the layer's; the longest a row of one in the view has waited, in half "
              "seconds, images: %s" % (*glass, dict(sorted(waits.items()))))
        print("     the clips, images right: %s; wrong: %d%s" % (clips, len(cbad), " (image, the page's, the guest's: %s)" % cbad[:12] if cbad else ""))
        print("     never met: %s" % ", ".join(sorted(set(names) - set(pages))))
        print("     met latest: %s" % ", ".join("%s %d" % (k, min(v)) for k, v in sorted(pages.items(), key=lambda q: -min(q[1]))[:8]))
        # WHAT THE ENGINE HAS TO SAY COMES OVER A PAGE, on its own lines, and the page
        # comes back whole: a pause, and why help cannot be had (FLIPPER-SPEC 66.5)
        m.step()                                       # (off the stop it stands on)
        put("ffe_tgo", b"\0")
        said = []

        def lines(what, at):
            text = m.read(g.eat(at), 32).decode()
            score = "{:,}".format(g.word(g.eat("ffs_score")) + (g.word(g.eat("ffs_score") + 2) << 16))
            want = ffdmd.pack([v for r in ffdmd.page(score, text[:16], text[16:]) for v in r])
            stands(what, lambda _: m.read(bss, 384) == want)

        def stands(what, cond):
            try:
                M.until(m, cond, what, guest=6)
            except M.MartyError as err:                # (it never did: said, and the next looked at)
                said.append("%s (%s)" % (what, str(err)[:90]))
            m.pause()

        put("ffe_note", bytes([T.A.get("FFEN_DISK", 1), 200])); m.run()
        lines("why help is refused", "ffe_ntext")
        def again(what):
            m.run()
            stands("the page after " + what, lambda _: m.read(g.eat("ffe_dsig") + 1, 1)[0] == 6 and not m.read(g.eat("ffg_st"), 1)[0]
                   and m.read(bss, 384) == m.read(g.eat("ffg_cv"), 384))

        put("ffe_note", b"\1\1")
        again("it")
        m.run(); m.key("KeyP")
        lines("the pause", "ffe_ptext")
        m.run(); m.key("KeyP")
        again("the pause")
        print("     the engine's own lines over a page, and the page again: %s" % ("right" if not said else "WRONG: %s" % said))
    # (the VGA's frame has the least left: FLIPPER-SPEC 87 has the figures)
    # one page passed over in the busiest stretch, and a clip that starts two images late: two of
    # eight runs, 2026-12-23 (87.1)
    v = card == "vga"
    return (not off and len(other) <= v and not said and glass[0] > 150 and glass[1] <= 1 and len(cbad) <= (6 if v else 2)
            and len(late_) <= (n // 12 if card == "vga" else n // 100) and len(clips) == 9 and len(pages) >= 44
            and never <= most and not clock)                             # (half a second: a spot that stays is red)


def corner(card):
    """A DISPLAY'S ROWS THAT CHANGE UNDER THE BUG are the display's when the bug has gone
    (FLIPPER-SPEC 105.8; the VGA keeps the ground under a loose thing, and puts back what
    was there). The bug is put at every place of its round and on the way between them.
    Where it meets a display the rows it meets are turned over in the module's layer and
    owed; when it has gone on, what the card has of that display is held to the layer."""
    import ffdmd
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, np = g.m, Picture(card).np
        end, bss, disp = g.eat("..@ffe_t_end"), g.vat("ffv_dbss"), T.card_desc(card)["disp"]
        two = 992                                    # (ffdmd.inc FD_BSS1, where its tables are the includer's: the VGA)
        m.pause()
        m.bp_exec(end)

        def images(n, bug, third=0):
            """n images with the bug at a place of its round, or a third or two of the way to the next (which it
            has with a VIDEO card of two levels, in the last quarter of its time)"""
            t = g.word(g.eat("ffq") + T.A["FFQ_BUG_T"])
            for _ in range(n):
                for k, v in (("ffs_bug_i", bug), ("ffs_bug_on", 1), ("ffs_cards", 3), ("ffs_bug_t", (t - 1, t * 3 // 16, t // 16)[third])):
                    m.write(g.eat(k), struct.pack("<H", v))
                m.run()
                assert m.wait_stop(60) == "breakpoint"

        def box():
            b = m.read(g.vat("ffv_ls"), 9)       # (slot 0's: address, line, addresses, lines; it is there)
            return struct.unpack("<4H", b[:8]) if b[8] else None
        images(60, 0)
        n, bad = len(ffk640.ksim_()[1]["bug"]["pos"]), []
        met = 0
        for i in range(n):
            for third in range(3):                   # (it walks on: is it by a display here?)
                images(12, i, third)
                b, hit = box(), None
                for d, (dx, dy) in enumerate(disp):
                    if b[0] >= dx + 32 or b[0] + b[2] <= dx or b[1] >= dy + 48 or b[1] + b[3] <= dy:
                        continue
                    hit = d, dx, dy, b
                    for r in range((max(b[1], dy) - dy) // 2, (min(b[1] + b[3], dy + 48) - dy + 1) // 2):
                        row = m.read(bss + 16 * r, 16)
                        m.write(bss + 16 * r, bytes(v ^ 0x55 for v in row))
                        for tab in (768, two):       # (the module's spans: both displays' rows, whole)
                            m.write(bss + tab + 2 * r, b"\x00\x0f")
                    for k, tab in (("fd_nd", 768), ("fd_nd2", two)):
                        sp = m.read(bss + tab, 48)
                        m.write(g.vat(k), bytes([sum(sp[2 * r + 1] != 255 for r in range(24))]))
                if not hit:
                    continue
                d, dx, dy, b = hit
                met += 1
                images(12, i, third)
                images(6, *((i, third + 1) if third < 2 else ((i + 1) % n, 0)))      # (a step on, one cell for both places;
                images(30, (i + n // 2) % n)                                        # and far off, the old place's ground alone)
                want = np.array(ffdmd.render(card, m.read(bss, 384), m.read(g.vat("ffv_dmode"), 1)[0], 80), dtype=np.int32)
                pl = m.planes(offset=dy * 80 + dx, length=47 * 80 + 32)
                got = np.zeros((48, 128), dtype=np.int32)
                for p in range(4):
                    got[:, p::4] = np.frombuffer(bytes(pl[p]) + bytes(48), dtype=np.uint8)[:48 * 80].reshape(48, 80)[:, :32]
                waits = m.read(g.vat("fd_nd"), 1)[0] + m.read(g.vat("fd_nd2"), 1)[0]
                wrong = int((got != want).sum())
                if wrong or waits:
                    ys, xs = np.nonzero(got != want)
                    bad.append((i, b, d, wrong, waits, (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if wrong else None))
        m.bp_exec(); m.run(); m.key("Escape"); m.advance(frames=30)
    print("==== %s: the bug is by a display at %d of %d places; rows changed under it, and it gone on: %s" % (
        card, met, 3 * n, "the display's own" if met and not bad else "WRONG: %s (place, its box, the display, pixels, rows waiting, where)" % bad if met else "NOT ONE"))
    return bool(met) and not bad


def sound(card, secs=None):
    """WHAT IS HEARD IS WHAT THE PAGE ASKS FOR (FLIPPER-SPEC 88): the game of
    --displays, and at every frame what the engine hands the spine - the effect, the
    one that waits, the fitting, the hang, the sting, the song that is wanted -
    against every sound() of the page's event() and step() in that frame. (A frame
    has one effect, the page's of the highest priority, the later of two; the page
    has no sound for a flipper's key let go, sfx.map has: `keyup`.) How the
    sequencer plays them is ffk3.py's."""
    ref = story(card, secs)
    k = ffk640.kmusic_()
    bank = k.load_bank()
    names, prio = list(bank.sfx), {n: x.prio for n, x in bank.sfx.items()}
    own = ("busstep", "bugstep", "headstep", "diskspin", "bonus")      # (looked for once a frame: they may be one late)
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m = g.m
        g.setting("Digit1", T.A["FFS_RATE2"], False)
        m.pause()
        put = lambda n, b: m.write(g.eat(n), b)        # noqa: E731
        put("ffe_tn", b"\0\0"); put("ffe_tgo", b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        put("ffe_ti", b"\0\0"); put("ffe_tn", struct.pack("<H", 255)); put("ffe_tin", bytes([ref["images"][0][0]]))
        put("ffe_tgo", b"\3")
        m.bp_exec(g.at("..@ff_t_heard"))
        stage, edges = {}, struct.unpack("<HH", m.read(g.eat("ffp_sg1"), 2) + m.read(g.eat("ffp_sb1"), 2))
        for i, f in ref["stage"]:
            stage.setdefault(i, {}).update(f)
        want, got, off, song = [], [], [], 0
        d, bugs = Picture(card).d, ffk640.ksim_()[1]["bug"]["pos"]
        m.run()                                        # (the frame that was under way: none of the game's)
        assert m.wait_stop(60) == "breakpoint"
        for i, im in enumerate(ref["images"]):
            if i in stage:
                put_stage(g, stage[i], edges)
            put("ffe_tin", bytes([im[0]] * 2)); put("ffe_ti", b"\0\0")
            m.run()
            assert m.wait_stop(60) == "breakpoint", "frame %d never ended" % i
            state = struct.unpack("<H", m.read(g.eat("ffs_state"), 2))[0]
            if (state,) + struct.unpack("<ii", m.read(g.eat("ffs_x"), 8)) != tuple(im[4:7]):
                off.append(i)
            r = m.regs()
            fx, late, sting = r["bx"] & 255, r["di"] & 255, r["si"] & 255
            song = song if r["si"] >> 8 == 0xFF else r["si"] >> 8
            got.append(dict(fx=None if fx == 0xFF else names[fx], prio=r["bx"] >> 8, late=None if late == 0xFF else names[late],
                            hang=r["di"] >> 8, sting=None if sting == 0xFF else k.SONGS[sting], song=k.SONGS[song], fit=r["ax"] >> 8))
            w = dict(fx=None, prio=0, late=None, hang=0, sting=None, song=want[-1]["song"] if want else "turnkey",
                     fit=im[10][11 + ffk640.A["FFKD_SOUND"]])
            # (the bug's steps are heard where it is SEEN, and the camera is the guest's own)
            ops, bug = [op for op in ref["heard"][i] if op != ["fx", "bugstep"]], im[10][4:6]
            if i and bug[1] and bug[0] != ref["images"][i - 1][10][4] and im[4] == T.A["FFST_PLAY"]:
                at = ffk640.line_of(card, int(bugs[bug[0]][1] / 307.2))
                cam = struct.unpack("<H", m.read(g.eat("ffe_cam"), 2))[0]
                if cam <= at < cam + d["view"]:
                    ops.append(["fx", "bugstep"])
            for op in ops:
                if op[0] == "fx" and prio[op[1]] >= w["prio"]:
                    w["fx"], w["prio"] = op[1], prio[op[1]]
                elif op[0] == "fxlate":
                    w["late"] = op[1]
                elif op[0] in ("hang", "sting"):
                    w[op[0]] = op[1]
                elif op[0] in ("cut", "back"):
                    w["song"] = op[1] if op[0] == "cut" else "turnkey"
            want.append(w)
    bad, met, near, ups = [], {}, 0, 0
    for i, (w, q) in enumerate(zip(want, got)):
        for f in ("late", "hang", "sting", "song", "fit"):
            if w[f] != q[f]:
                bad.append((i, f, w[f], q[f]))
            elif w[f] and (f in ("late", "sting", "hang") or i and want[i - 1][f] != w[f]):
                met[str(w[f])] = met.get(str(w[f]), 0) + 1
        if (w["fx"], w["prio"]) == (q["fx"], q["prio"] if q["fx"] else 0):
            if w["fx"]:
                met[w["fx"]] = met.get(w["fx"], 0) + 1
            continue
        around = lambda x, n: any(y["fx"] == n for y in x[max(i - 2, 0):i + 3])      # noqa: E731
        if q["fx"] == "keyup" and w["fx"] is None:
            ups += 1
        elif w["fx"] in own + (None,) and q["fx"] in own + (None, "keyup") and (not w["fx"] or around(got, w["fx"])) \
                and (q["fx"] in (None, "keyup") or around(want, q["fx"])):
            near += 1
        else:
            bad.append((i, "fx", (w["fx"], w["prio"]), (q["fx"], q["prio"])))
    print("==== %s: %d frames of one game, the page's and the guest's (%d of the model apart); %d of one of its own noises a frame or "
          "two off, %d of a key let go; %d not the page's%s" % (card, len(want), len(off), near, ups, len(bad), ": %s" % bad[:24] if bad else ""))
    print("     met: %s" % ", ".join("%s %d" % q for q in sorted(met.items())))
    out = [n for n in list(prio) + k.STINGS + k.SONGS if n not in met and n not in ("keyup", "turnkey", "shalt")]
    print("     never met: %s" % ", ".join(dict.fromkeys(out)))
    if off:
        print("     the games are apart at: %s" % off[:30])
    return not off and not bad


def captive(card):
    """THE CAPTIVE BALL'S FLIGHT ON THE GLASS: the ball held where the view has the processor whole, and the captive
    one sent up at fifteen speeds, soft to HLT; every frame against the picture. Its steps light as it passes them, and
    on the CGA and the Hercules a lamp's box a byte into its place left the rows it had come from (kprops.py's
    clear_of_captive)."""
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, pic = g.m, Picture(card)
        g.setting("Digit1", T.A["FFS_RATE2"], False)
        m.pause()
        put = lambda n, b: m.write(g.eat(n), b)                   # noqa: E731
        m.bp_exec(g.eat("..@ffe_t_end"))
        prev, older, bad, seen, tops, speeds = None, None, 0, 0, set(), (500, 700, 900, 1100, 1300, 1500, 600, 800, 1000, 1200, 1400, 400, 1750, 650, 1650)
        for i in range(45 * len(speeds)):
            put("ffs_x", struct.pack("<iihh", 176 * 256, int(330 * 1.2 * 256), 0, 0))
            put("ffs_state", b"\0\0")
            if i % 45 == 20:
                put("ffs_pcv", struct.pack("<h", speeds[i // 45]))
                put("ffs_pcup", b"\1\0")
            m.run()
            assert m.wait_stop(60) == "breakpoint"
            obs, now = pic.seen(m, g)
            now["st"], now["dr"] = 0, 0
            if prev is not None and i > 12:
                if card == "herc" and pic.yoff is None:
                    pic.wrong(obs, pic.expect(prev))
                w = pic.judge(obs, prev, now)
                if w and older:
                    w = min(w, pic.judge(obs, older, prev))
                seen, bad = seen + 1, bad + (w > 0)
                tops.add(now["loose"][4][2])
                if w and bad <= 3:
                    print("     wrong image %d: %d pixels, the captive ball at %s, %s, %s" % (i, w, older["loose"][4], prev["loose"][4], now["loose"][4]))
            older, prev = prev, now
        print("==== %s: %d images of the captive ball judged, %d wrong; it was at %d lines, %d to %d" % (
            card, seen, bad, len(tops), min(tops), max(tops)))
        return not bad and len(tops) > 20


def drive(card):
    """A DISK READ, THE DRIVE'S DOOR SHUT and then open (FLIPPER-SPEC 106): the ball put in the
    drive's mouth, the model's own read of it, and four seconds after - the ball held with the
    view still, then higher and lower so that the view goes from the drive and back. Every image
    against the picture; and in the picture itself the shut door has every pixel of its own,
    whatever the disk does (one box may lie over another there too)."""
    A, D = T.A, T.simmods()[1]["drive"]
    ok = True
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, pic = g.m, Picture(card)
        g.setting("Digit1", A["FFS_RATE2"], False)
        m.pause()
        put = lambda n, *v: m.write(g.eat(n), struct.pack("<%dH" % len(v), *v))    # noqa: E731
        at = lambda x, y: m.write(g.eat("ffs_x"), struct.pack("<iihh", x, y, 0, 0))                # noqa: E731
        m.bp_exec(g.eat("..@ffe_t_end"))
        door, disk = (A["FFKS_BOX"] + A["FFKB_" + n] for n in ("DOOR", "DISK"))
        fx, fy, poses = pic.flips[door]
        own = poses[1] != poses[0]                                 # (the shut door's own pixels)
        for gate in (0, 1):
            put("ffs_cards", 1, 1, 1, gate, 0)
            put("ffs_gate", gate)
            prev = older = None
            bad = holes = judged = out = 0
            reads, disks, lines = False, set(), set()
            for i in range(330):
                if i == 40:                                        # (into its mouth)
                    put("ffs_state", 0)
                    at(D["x"], D["y"])
                if out and i > out:                                # (out again: held)
                    k = i - out
                    y = 0 if k < 60 else min(k - 60, 28) if k < 130 else max(158 - k, -40)
                    put("ffs_state", 7)
                    put("ffs_timer", 30000)
                    put("ffs_clip", 0)
                    at(100 * 256, D["y"] + y * 6 * 307)
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                obs, now = pic.seen(m, g)
                st = g.word(g.eat("ffs_state"))
                if not out and reads and st != 6:
                    out = i
                reads = reads or st == 6
                if prev and i > 30:
                    if card == "herc" and pic.yoff is None:
                        pic.wrong(obs, pic.expect(prev))
                    w, s = min(((pic.judge(obs.copy(), q, now), q) for q in (prev, older) if q), key=lambda t: t[0])
                    judged, bad = judged + 1, bad + (w > 0)
                    disks.add(s["pose"][disk])
                    lines.add(s["cam"])
                    top = pic.top(s)
                    a, b = max(0, fy - top), min(pic.d["view"], fy + own.shape[0] - top)
                    if not gate and a < b:
                        r = slice(a + top - fy, b + top - fy)
                        holes += bool((pic.expect(s)[a:b, fx:fx + own.shape[1]] != poses[1][r])[own[r]].any())
                    if w and bad <= 3:
                        print("     wrong image %d, %d after the read: %d pixels, the view at %d, the door in pose %d, the disk in %d" % (
                            i, i - out if out else -1, w, s["cam"], s["pose"][door], s["pose"][disk]))
                older, prev = prev, now
                if i == (out + 20 if out else 75):
                    g.shot("k640-%s-drive-%s-%s.png" % (card, "open" if gate else "shut", "after" if out else "read"))
            good = bool(out and not bad and not holes and len(disks) > 1 and max(lines) - min(lines) > 60)
            ok = ok and good
            print("     the door %s: %d images judged, %d wrong; the disk in poses %s and out at image %d; the view from %d to %d; a hole in the door on %d   %s" % (
                "open" if gate else "shut", judged, bad, sorted(disks), out, min(lines), max(lines), holes, "yes" if good else "NO"))
        m.bp_exec()
        m.run()
    print("==== %s: %s" % (card, "a disk read leaves the drive as it was" if ok else "FAILED"))
    return ok


def staged(card):
    """THE CHIPS ON THE GLASS: the ball stopped beside the bank (the model's
    ST_FREEZE, written by the host), the 24 knocked out a few at a time, then
    all 24 back; every frame against the picture, and each chip's pose
    against its bit."""
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, pic = g.m, Picture(card)
        g.setting("Digit1", T.A["FFS_RATE2"], False)
        m.pause()
        put = lambda n, b: m.write(g.eat(n), b)                   # noqa: E731
        put("ffs_x", struct.pack("<iihh", 176 * 256, int(300 * 1.2 * 256), 0, 0))
        put("ffs_state", struct.pack("<H", 7))
        put("ffs_timer", struct.pack("<H", 30000))
        m.bp_exec(g.eat("..@ffe_t_end"))
        first = [i for i, f in enumerate(T.sprites(card)) if f["drv"][0] == "DROP"][0]
        drops, prev, older, bad, seen, waves = 0xFFFFFF, None, None, 0, 0, []
        for i in range(110):
            if 30 <= i < 54:
                drops &= ~(1 << (i - 30) * 7 % 24)
                put("ffs_drops", struct.pack("<I", drops))
            elif i == 70:
                drops = 0xFFFFFF
                put("ffs_drops", struct.pack("<I", drops))
            m.run()
            assert m.wait_stop(60) == "breakpoint"
            obs, now = pic.seen(m, g)
            gone = [now["pose"][first + k] for k in range(24)]
            waves.append(sum(gone))
            if prev is not None:
                if card == "herc" and pic.yoff is None:
                    pic.wrong(obs, pic.expect(prev))
                if i > 25:
                    w = min(pic.wrong(*pic.undisplay(obs.copy(), pic.expect(st), pic.top(st))) for st in (prev, older) if st)
                    seen, bad = seen + 1, bad + (w > 0)
                    if w and bad <= 3:
                        print("     wrong image %d: %d pixels at %s, %s" % (i, w, pic.bbox(*pic.undisplay(obs.copy(), pic.expect(prev), pic.top(prev))), {k: v for k, v in prev.items() if k != "pose"}))
            older, prev = prev, now
            if i in (42, 66, 76):
                g.shot("k640-%s-chips%d.png" % (card, i))
        print("==== %s: %d images of the bank judged, %d wrong; chips gone, an image each: %s" % (card, seen, bad, waves[28:90]))
        m.bp_exec()
        m.run()
    return not bad and waves[-1] == 0 and max(waves) == 24


LOOKS = (("mono", (0, 0, 0, 0, 0), 0, 0, 0), ("cga", (1, 1, 0, 0, 0), 0, 0, 0), ("ega", (2, 1, 1, 1, 0), 0, 0, 0),
         ("vga", (3, 3, 3, 3, 3), 0, 0, 0), ("turbo", (3, 3, 3, 3, 3), 0, 1, 0), ("boot", (3, 3, 3, 3, 3), 6, 0, 0),
         ("saver-vga", (3, 3, 3, 3, 3), 5, 0, 0), ("saver-mono", (0, 0, 0, 0, 0), 5, 0, 0),
         ("parity", (3, 3, 3, 3, 3), 0, 0, 1), ("vga", (3, 0, 0, 0, 0), 0, 0, 0))


def saver(g, look, put):
    """SCREEN SAVER's rule (FLIPPER-SPEC 104), off the card's own palette: at rest every run is the
    scene's and every lamp dark, but for what the page's dark() keeps a part of, and the running
    program's; a cap struck lights its run in the VIDEO card's own colours, and it goes out again."""
    m, B = g.m, ffk640.build_json()
    art, _, runs, asleep, on, dark, _, _ = ffk640.look_colours(look)
    keep = set(re.search(r"const keep = /\^\(([\w|]+)\)\$/", (KDIR / "page/kpage.js").read_text())[1].split("|"))
    six = lambda c, n: [tuple(v >> 2 for v in c[3 * i:3 * i + 3]) for i in range(n)]              # noqa: E731

    def step(n=1):
        for _ in range(n):
            m.run()
            assert m.wait_stop(60) == "breakpoint"

    def card():
        m.outb(0x3C7, 0)
        return [tuple(m.inb(0x3C9) & 63 for _ in range(3)) for _ in range(256)]

    def judged(lit=()):
        got, bad, at = card(), [], 0
        for n in ffk640.RUN_ORDER:
            k, s = B["runs"][n]["n"], B["runs"][n]["start"]
            sets = [six(f, k) for f in runs[n][1]] if n in lit else [six(asleep[n], k)]
            if got[s:s + k] not in sets:
                bad.append(n)
        for n in ffk640.LAMP_ORDER:
            for i in range(B["lamps"][n]["n"]):
                a, d, c = six(on[3 * at:3 * at + 3], 1)[0], six(dark[3 * at:3 * at + 3], 1)[0], got[158 + at]
                part = [(abs(v - q), abs(p - q)) for v, p, q in zip(c, a, d)]
                if n not in lit and not (n == "prog" and i == 4) and any(x > (0.4 * y + 1 if n in keep else 0) for x, y in part):
                    bad.append("%s %d" % (n, i))
                at += 1
        return bad
    put("ffs_parts", 9)
    put("ffs_kickback", 1)
    step(60)
    rest = judged()
    x, y = T.simmods()[1]["bumpers"][0][:2]                            # a cap, struck from above
    put("ffs_state", 0)
    m.write(g.eat("ffs_x"), struct.pack("<iihh", x, y - 24 * 256, 0, 300))
    hit = []
    for i in range(24):
        step()
        s = B["runs"]["charge"]["start"]
        if card()[s:s + 3] in [six(f, 3) for f in runs["charge"][1]]:
            hit.append(i)
    put("ffs_state", 7)                                                 # (and held where nothing is)
    m.write(g.eat("ffs_x"), struct.pack("<iihh", 176 * 256, int(150 * 1.2 * 256), 0, 0))
    step(60)
    after = judged()
    print("     %-10s at rest %s; a cap struck lights in %d of 24 images; %d images on %s" % (
        look, "dark" if not rest else "NOT DARK: %s" % rest[:8], len(hit), 60, "dark again" if not after else "NOT DARK: %s" % after[:8]))
    return not rest and len(hit) > 8 and not after


def looks(card):
    """THE COLOURS BY STATE (FLIPPER-SPEC 82, 83): the ball stopped (the model's
    ST_FREEZE), the cards, the program, Turbo and the tilt written by the host,
    a look after another; the picture every frame of the way, and on the VGA
    the art, the chips and the ball against k640-build.json's and the ball's
    own colours 24 images on."""
    import base64
    import numpy as np
    ok = True
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, pic = g.m, Picture(card)
        m.pause()
        put = lambda n, *v: m.write(g.eat(n), struct.pack("<%dH" % len(v), *v))    # noqa: E731
        m.write(g.eat("ffs_x"), struct.pack("<iihh", 176 * 256, int(150 * 1.2 * 256), 0, 0))
        put("ffs_state", 7)
        put("ffs_clip", 0)
        m.bp_exec(g.eat("..@ffe_t_end"))
        prev = older = None
        for look, cards, mode, turbo, tilt in LOOKS:
            put("ffs_timer", 30000)
            put("ffs_cards", *cards)
            put("ffs_mode", mode)
            put("ffs_mode_t", 9000)
            put("ffs_turbo", turbo)
            put("ffs_tilted", tilt)
            bad = 0
            for i in range(24):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                obs, now = pic.seen(m, g)
                if prev:
                    if card == "herc" and pic.yoff is None:
                        pic.wrong(obs, pic.expect(prev))
                    w = pic.judge(obs, prev, now)
                    if w and older:
                        w = min(w, pic.judge(obs, older, prev))
                    bad += w > 0
                older, prev = prev, now
            g.shot("k640-%s-look-%s.png" % (card, look))
            off = []
            if card == "vga":
                e = pic.expect(now)
                art, _, _, _, on, dark, _, row = ffk640.look_colours(look)
                balls = [ffk640.ball_()["glow"], ffk640.phosphor_()["glow"]][now["skin"]]["states"]
                want = {v: [art[3 * v:3 * v + 3]] for v in range(64)}
                want.update({158 + k: [on[3 * k:3 * k + 3], dark[3 * k:3 * k + 3]] for k in range(24)})
                fr = [base64.b64decode(f) for q in balls[ffk640.VIDEO[row]].values() for f in q["frames"]]
                want.update({64 + k: [f[3 * k:3 * k + 3] for f in fr] for k in range(16)})
                for v in np.unique(e):
                    if int(v) in want:
                        u, c = np.unique(obs[:e.shape[0]][e == v], return_counts=True)
                        q = int(u[c.argmax()])
                        q = [q >> s & 63 for s in (18, 10, 2)]
                        if q not in [[x >> 2 for x in w] for w in want[int(v)]]:
                            off.append((int(v), q))
            print("     %-10s look %2d, ball %d: %d of 24 images wrong%s" % (
                look, now["look"], now["skin"], bad, "; colours not the look's: %s" % off if card == "vga" else ""))
            ok = ok and not bad and not off and now["look"] == ffk640.LOOKS.index(look)
            if card == "vga" and look.startswith("saver"):
                ok = saver(g, look, put) and ok
                prev = older = None                         # (sixty images and a strike since)
        m.bp_exec()
        m.run()
    print("==== %s: %s" % (card, "every look is its own" if ok else "FAILED"))
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--halves", action="store_true", help="the scroll in half-steps, every refresh's frame (cga, herc)")
    ap.add_argument("--halves-every", action="store_true", help="...and the view by lines at every refresh (FLIPPER-SPEC 101.4)")
    ap.add_argument("--pages", action="store_true", help="the help pages against their reference")
    ap.add_argument("--played", type=int, nargs="?", const=600, default=0, metavar="IMAGES",
                    help="the shipped engine (build/), played: each frame against the picture")
    ap.add_argument("--hand", type=int, default=0, metavar="SEED", help="--played by kchecks.py's player")
    ap.add_argument("--frames", action="store_true", help="the frame, part by part, by ffe2's own way")
    ap.add_argument("--chips", action="store_true", help="the shipped engine: the bank knocked out and stood up again")
    ap.add_argument("--captive", action="store_true", help="the shipped engine: the captive ball's flight")
    ap.add_argument("--door", action="store_true", help="the shipped engine: a disk read, the drive's door shut and open")
    ap.add_argument("--looks", action="store_true", help="the shipped engine: the colours by state")
    ap.add_argument("--displays", type=float, nargs="?", const=1000, default=0, metavar="SECONDS",
                    help="what the displays show against the page the owner has played")
    ap.add_argument("--corner", action="store_true", help="a display's rows changed under the bug, on the VGA")
    ap.add_argument("--sound", type=float, nargs="?", const=1000, default=0, metavar="SECONDS",
                    help="what the engine asks of the sound against the page")
    a = ap.parse_args()
    if a.played or a.chips or a.looks or a.captive or a.door:
        if not os.environ.get("FF_NOBUILD"):
            subprocess.run(["make", "build/640k-360.img"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        TEST = ROOT / "build"
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        sys.exit(0 if all([drive(c) if a.door else captive(c) if a.captive else looks(c) if a.looks else staged(c) if a.chips else played(c, a.played, seed=a.hand) for c in a.cards]) else 1)
    build()
    if a.halves_every:
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        sys.exit(0 if all([halves(c, every=True) for c in a.cards]) else 1)
    if a.halves or a.pages:
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        sys.exit(0 if all([(halves if a.halves else pages)(c) for c in a.cards]) else 1)
    if a.corner:
        sys.exit(0 if all([corner(c) for c in a.cards]) else 1)
    if a.sound:
        sys.exit(0 if all([sound(c, a.sound) for c in a.cards]) else 1)
    if a.displays:
        sys.exit(0 if all([displays(c, a.displays) for c in a.cards]) else 1)
    ok = True
    for c in a.cards:
        if a.frames:
            frames(c)
        elif a.cost:
            cost(c, a.steps or 4096)
        else:
            ok = trace(c, a.steps or STEPS[c]) and ok
    sys.exit(0 if ok else 1)
