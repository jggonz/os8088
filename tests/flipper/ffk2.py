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
SEEDS = {"vga": 68, "cga": 470, "herc": 68}     # ktrace.py's pair, which between them cross every event
BATCH = 64                                    # ffeng.asm's FFE_TBATCH for this table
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
        subprocess.run(["make", "BUILD=build/fftest", "FFTEST=1", "build/fftest/k640-360.img"],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.B = TEST


def boot(card):
    return os88ui.boot("build/os8088-360.img", apps=str(TEST / "k640-360.img"), machine=ffe1.MACHINE[card],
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
    for j in range(per):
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
        put("ffs_state", struct.pack("<Hh", 7, 30000))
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
        m.bp_exec()
        m.run()
    print("==== %s: %s" % (card, "every look is its own" if ok else "FAILED"))
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--played", type=int, nargs="?", const=600, default=0, metavar="IMAGES",
                    help="the shipped engine (build/), played: each frame against the picture")
    ap.add_argument("--hand", type=int, default=0, metavar="SEED", help="--played by kchecks.py's player")
    ap.add_argument("--frames", action="store_true", help="the frame, part by part, by ffe2's own way")
    ap.add_argument("--chips", action="store_true", help="the shipped engine: the bank knocked out and stood up again")
    ap.add_argument("--looks", action="store_true", help="the shipped engine: the colours by state")
    a = ap.parse_args()
    if a.played or a.chips or a.looks:
        if not os.environ.get("FF_NOBUILD"):
            subprocess.run(["make", "build/k640-360.img"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        TEST = ROOT / "build"
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        sys.exit(0 if all([looks(c) if a.looks else staged(c) if a.chips else played(c, a.played, seed=a.hand) for c in a.cards]) else 1)
    build()
    ok = True
    for c in a.cards:
        if a.frames:
            frames(c)
        elif a.cost:
            cost(c, a.steps or 4096)
        else:
            ok = trace(c, a.steps or STEPS[c]) and ok
    sys.exit(0 if ok else 1)
