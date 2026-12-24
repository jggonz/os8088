#!/usr/bin/env python3
"""ESCAPEMENT: the guest's physics against its model, STEP FOR STEP (FLIPPER-SPEC 113).

docs/plans/floppy-flipper/esc/esim.py is the specification and apps/flipper/ffesc.inc,
ffescr.inc and the shared half of ffphys.inc its port; this is tests/flipper/ffk2.py for that
table. One input script goes through both, and EVERY value of the model's snapshot
(esim.FIELDS), the step count and the step's own events must be the same after EVERY step. No
tolerance.

The scripts are etrace.py's: 60,000 steps at 140 a second from the first night (VGA), 20,000 at
120 from the third (CGA) and at 100 from the fifth (Hercules), which between them cross every
event there is; and on the VGA a ball that lodges (etrace.LODGED), which the table pushes free.

    python3 tests/flipper/ffs2.py [vga|cga|herc ...] [--steps N]
    python3 tests/flipper/ffs2.py cga --cost     # what a step costs, by ffe2's own way
    python3 tests/flipper/ffs2.py vga --frames   # the real frame, part by part, and its late ones
    python3 tests/flipper/ffs2.py vga --swap     # THE SPLIT in play: every time the view crosses the gap in a long
                                                 # replayed game, how fast, what the colours took, was it late; and
                                                 # the fastest again, each refresh of it judged and kept as a picture
    python3 tests/flipper/ffs2.py vga --late     # late images alone, by the guest's clock (on 86Box too)
    ... --break FIELD                            # a word of the guest's changed once, to see it fail

FF_NOBUILD=1: the test tree (build/fftest) is there already.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
os.environ.setdefault("FF_TESTDIR", str(Path(__file__).resolve().parents[2] / "build/fftest"))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffs1                # noqa: E402  (describes the table)
import ffesc               # noqa: E402

T, Game, boot = ffs1.T, ffs1.Game, ffs1.boot
EDIR = ROOT / "docs/plans/floppy-flipper/esc"
RATE = T.RATES
RUNS = dict(vga=0, cga=1, herc=2)                   # which of etrace.py's
FIELDS = ffesc.esim_()[0].FIELDS

RECORD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import etrace, esim
put = None
if int(sys.argv[2]) < 0:
    steps, rate, night, seed, put = 1000, 140, 1, 1, etrace.LODGED
else:
    steps, rate, night, seed = etrace.RUNS[int(sys.argv[2])]
    steps = int(sys.argv[3]) or steps
n, marks, r0, s0 = [0], [], esim.ESim.reset, esim.ESim.step
def reset(self):
    marks.append(n[0]); r0(self)
def step(self, k):
    n[0] += 1; s0(self, k)
esim.ESim.reset, esim.ESim.step = reset, step
S, keys, snaps, events, kinds = etrace.record(steps, rate, night, seed, put=put)
w = len(snaps) // len(keys)
json.dump([keys, [snaps[i * w:i * w + w] for i in range(len(keys))], events, sorted(set(marks)), sorted(k for k in kinds if isinstance(k, int)), night, rate, put], sys.stdout)
'''


def record(card, steps, run=None):
    """-> ([[inputs, [snapshot + events], kinds, None] a game], the events' codes met, the night they begin on)."""
    out = subprocess.run([sys.executable, "-c", RECORD, str(EDIR), str(RUNS[card] if run is None else run), str(steps)],
                         check=True, capture_output=True, text=True).stdout
    keys, snaps, events, marks, kinds, night, rate, PUT[0] = json.loads(out)
    assert rate == RATE[card]
    marks = [m for m in marks if m < len(keys)] + [len(keys)]
    games = [[keys[a:b], [[s, e] for s, e in zip(snaps[a:b], events[a:b])],
              [sorted({v >> 8 for v in e}) for e in events[a:b]], None] for a, b in zip(marks, marks[1:]) if b > a]
    return games, kinds, night


def reader(g):
    """-> (a logged step's bytes, read(bytes, offset) -> (the snapshot as ESim.snapshot has it, the step
    count's low word, how many events, the first eight))."""
    at_, size = [], 0
    lst = struct.unpack("<20H", g.m.read(g.eat("ffz_tlist"), 40))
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
    U = struct.unpack_from
    dwords, signed = {"x", "y", "score"}, {"vx", "vy", "timer", "s", "v", "fw", "legn"}
    plan = []
    for f in FIELDS:
        if f == "fside":
            plan.append(("side", where("fside")))
            continue
        base = f.rstrip("0123456789")
        i = int(f[len(base):] or 0) if base in ("fp", "fw", "fcap", "did") else 0
        name = base if base in ("fp", "fw", "fcap", "did") else f
        plan.append(("<i" if f in dwords else "<h" if name in signed else "<H", where(name) + 2 * i))
    t, nev, ev = where("t"), where("nev"), where("ev")

    def read(b, o):
        snap = []
        for k, a in plan:
            if k == "side":
                s = U("<4h", b, o + a)
                snap.append(s[0] + 1 | s[1] + 1 << 2 | s[2] + 1 << 4 | s[3] + 1 << 6)
            else:
                snap.append(U(k, b, o + a)[0])
        n = U("<H", b, o + nev)[0] // 2
        return snap, U("<H", b, o + t)[0], n, list(U("<%dH" % min(n, 8), b, o + ev))
    return size, read


def begin(g, night):
    """A new game on a later night: the reset, then what ffp_nightfall leaves for it."""
    m = g.m
    m.pause()
    m.write(g.eat("ffe_tn"), b"\0\0")
    m.write(g.eat("ffe_tgo"), b"\2")
    m.bp_exec()                                   # (off the stop it stands on, first)
    m.advance(cycles=60)
    m.bp_exec(g.eat("..@ffe_t_tbatch"))
    m.run()
    assert m.wait_stop(60) == "breakpoint", "the reset never ended"
    konst = g.word(g.eat("ffe_l") + T.A["FFL_KONST"])
    m.write(g.eat("ffs_night"), struct.pack("<H", night))
    m.write(g.eat("ffz_night"), struct.pack("<H", konst + T.A["FFQ_NIGHTS"] + T.A["FFZN_SIZE"] * (min(night, 6) - 1)))
    if PUT[0]:                                    # (ESim.loose: etrace.begin's)
        x, y = PUT[0]
        m.write(g.eat("ffs_x"), struct.pack("<iihhHH", x * 256 + 128, y * 307, 0, 0, 0, T.A["FFST_PLAY"]))


NIGHT, PUT = [1], [None]


def play(g, games, cost=None, spoil=None):
    """Every game's inputs through the guest, a batch at a time. -> (steps compared, the first mismatch or None)."""
    m = g.m
    stop = g.eat("..@ffe_t_tbatch")
    size, read = reader(g)
    batch = min(48, (g.e["ffe_tab"] - g.e["ffe_tlog"] - 15) // size)      # (the log is what lies before the table)
    done = 0
    for inputs, want, kinds, _ in games:
        begin(g, NIGHT[0])
        for i in range(0, len(inputs), batch):
            chunk = inputs[i:i + batch]
            m.pause()
            if spoil and i >= 10 * batch:
                a = g.eat("ffs_" + spoil)
                m.write(a, struct.pack("<H", g.word(a) ^ 1))
                print("     (BROKEN ON PURPOSE at step %d: %s)" % (i, spoil))
                spoil = None
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_tgo"), b"\1")
            if cost is not None:
                cost(g, len(chunk), kinds[i:i + batch])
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


def trace(card, steps, spoil=None):
    todo = [record(card, steps) + (None,)]
    if card == "vga" and not steps:
        todo.append(record(card, 0, -1) + (PUT[0],))
    esim = ffesc.esim_()[0]
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        for games, kinds, NIGHT[0], PUT[0] in todo:
            n, bad = play(g, games, spoil=spoil)
            print("==== %s, %d steps a second, games from night %d: %d steps in %d game(s) compared, every one of %d values and its events"
                  % (card, RATE[card], NIGHT[0], n, len(games), len(FIELDS)))
            print("     the script met %d of the model's %d events" % (len(set(kinds) - {0}), len(esim.EV)))
            if bad:
                print("  MISMATCH at step %d (input %02x): %s" % (bad["step"], bad["key"], ", ".join(
                    "%s model %s guest %s" % f for f in bad["fields"])))
                print("     the step before: %s" % dict(zip(FIELDS, (bad["before"] or [[]])[0])))
                print("     its events: %s" % [(esim.EV_NAMES.get(e >> 8), e & 255) for e in (bad["before"] or [0, []])[1]])
                if os.environ.get("FF_LOOK"):         # (names of the guest's words to print there)
                    print("     the guest, some steps on: %s" % {k: g.word(g.eat(k)) for k in os.environ["FF_LOOK"].split(",")})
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
    """tests/flipper/ffe2.py's --cost, its marks and its classes, on this table."""
    def rec(c, n):
        games, _, NIGHT[0] = record(c, n)
        return (games,)
    ffe2.record, ffe2.boot, ffe2.play, ffe2.normals, ffe1.Game = rec, boot, play, normals, Game
    ffe2.cost(card, steps)


# A game played an IMAGE at a time, as a hand's keys are (ffe2's RECORD2)
RECORD2 = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import echecks
rate, images, per = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
S = echecks.new_sim(rate)
A = echecks.Clumsy(S, 12, .1)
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
    """tests/flipper/ffe2.py's --frames on this table: the real frame, part by part, over a replayed game of
    768 images at each ball rate."""
    ffe2.SIM, ffe2.RECORD2, ffe2.SNAP = EDIR, RECORD2, struct.Struct("<iihh")
    ffe2.boot, ffe2.normals, ffe1.Game = boot, normals, Game
    ffe2.frames(card)


def replay(g, inputs, names=None, stop=None):
    """A new game, `inputs` an image each through the real frame. names: marks to log. stop: (image, fn): from that
    image on fn is given the machine instead. -> (the marks' hits, the top line of every image)."""
    m, cams, hits = g.m, [], []
    m.pause()
    m.write(g.eat("ffe_tn"), b"\0\0")
    m.write(g.eat("ffe_tgo"), b"\2")
    m.bp_exec(); m.advance(cycles=60)
    m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
    assert m.wait_stop(60) == "breakpoint"
    m.bp_exec()
    for i in range(0, len(inputs), ffe2.RUN):
        chunk = inputs[i:i + ffe2.RUN]
        if stop and i + len(chunk) > stop[0]:
            chunk = inputs[i:stop[0]]
        m.pause()
        if chunk:
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_ti"), b"\0\0")
            m.write(g.eat("ffe_tgo"), b"\3")
            if names:
                with ffe1.M.bp_trace(m, *names, log=True, cap=2000000) as tr:
                    m.run()
                    while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                        m.advance(frames=20)
                hits += [(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names]
            else:
                m.run()
                while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                    m.advance(frames=5)
            m.pause()
            cams += [v[0] for v in ffe2.TCAM.iter_unpack(m.read(g.eat("ffe_tlog"), ffe2.TCAM.size * len(chunk)))]
        if stop and i + ffe2.RUN > stop[0]:
            rest = inputs[stop[0]:stop[0] + ffe2.RUN]
            m.write(g.eat("ffe_tin"), bytes(rest))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(rest)))
            m.write(g.eat("ffe_ti"), b"\0\0")
            m.write(g.eat("ffe_tgo"), b"\3")
            stop[1](g)
            return hits, cams
    return hits, cams


def late(card, images=768):
    """What needs no log of marks, so that 86Box can answer it too (OS88_EMU=86box): the replayed game's late
    images by the guest's own clock - a stop at every present - and which of them cross the gap."""
    out = subprocess.run([sys.executable, "-c", RECORD2, str(EDIR), str(RATE[card]), str(images), "4"],
                         check=True, capture_output=True, text=True).stdout
    inputs, _ = json.loads(out)
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        normals(g)
        m, seen = g.m, []
        miss0 = g.state()["miss"]
        end, done = g.eat("..@ffe_t_end"), g.eat("ffe_tgo")
        pal = [g.vat("..@ffv_t_pal0"), g.vat("..@ffv_t_pal1")] if card == "vga" else []
        replay(g, [])
        for i in range(0, len(inputs), ffe2.RUN):
            chunk = inputs[i:i + ffe2.RUN]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_ti"), b"\0\0")
            m.write(done, b"\3")
            m.bp_exec(end, *pal)
            t0, spent = 0, 0
            k = 0
            while k < len(chunk):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                s = m.status()
                at = m.lin(s["cs"], s["ip"])
                if at != end:
                    if not pal:                    # (the batch's own mark, on a card with no colours to time)
                        continue
                    t0, spent = (s["cycles"], spent) if at == pal[0] else (0, spent + s["cycles"] - t0)
                    continue
                st = g.state()
                seen.append((st.get("ask", st["cam"]), st["miss"], spent if k else 0, 4 * g.word(g.eat("ffe_kel"))))
                spent = 0                         # (a script's first image has the host's hold in it: not counted)
                k += 1
            m.bp_exec()
            m.run()
            while m.read(done, 1)[0] != 4:
                m.advance(frames=2)
        lines = [v[0] for v in seen]
        slow = [seen[i][1] != (seen[i - 1][1] if i else miss0) for i in range(len(seen))]
        gap = {k for i in range(1, len(lines)) for k in (i - 1, i, i + 1) if side(lines[i]) != side(lines[i - 1]) and k < len(lines)}
        print("==== %s on %s: %d of %d images late, %d of the %d about the gap" % (
            card, os.environ.get("OS88_EMU", "MartyPC"), sum(slow), len(seen), sum(slow[i] for i in gap), len(gap)))
        w = sorted(q[3] for q in seen)            # (ffe_passed's count: the guest's own clock, on either machine)
        print("     from a present to the image's work done, clocks by the guest's timer: mean %d, 95th %d, worst %d"
              % (sum(w) / len(w), w[len(w) * 95 // 100], w[-1]))
        if pal and not os.environ.get("OS88_EMU"):
            v = sorted(q[2] for q in seen)
            w = sorted(seen[i][2] for i in gap) or [0]
            print("     the colours, clocks an image: mean %d, worst %d; about the gap %d, %d"
                  % (sum(v) / len(v), v[-1], sum(w) / len(w), w[-1]))
    return True


def side(v):
    return 2 if v < 200 else 1 if v > 224 else 0


def swap(card, images=3072):
    assert card == "vga"
    out = subprocess.run([sys.executable, "-c", RECORD2, str(EDIR), str(RATE[card]), str(images), "4"],
                         check=True, capture_output=True, text=True).stdout
    inputs, _ = json.loads(out)
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        normals(g)
        hits, cams = replay(g, inputs, ffe1.mark_names(g))
        parts = ffe1.frame_parts(hits)
        live = [j for j, v in enumerate(parts["path"]) if v]
        off = len(cams) - len(live)                # (the first image's frame begins before the marks do)
        assert 0 <= off < 2, (len(live), len(cams))
        cams = cams[off:]
        P = {k: [v[j] for j in live] for k, v in parts.items() if v}
        ref = 68100
        # (the first image after the host's hold is measured from a present long gone: not late)
        late = [2.5 * ref < p and s < 4e5 for p, s in zip(P["period"], P["since"])]
        cross, last = [], None
        for i, v in enumerate(cams):
            if side(v):
                if last is not None and side(cams[last]) != side(v):
                    cross.append((last, i))
                last = i
        print("==== the split in play: %d images, %d late; the view crossed the gap %d times" % (len(cams), sum(late), len(cross)))
        cr = {k for a, b in cross for k in range(a, b + 2) if k < len(cams)}
        mean = lambda k, w: sum(P[k][i] for i in w) / max(1, len(w))      # noqa: E731
        rest = [i for i in range(len(cams)) if i not in cr]
        print("     images of a crossing: %d, %d of them late; clocks a frame, there / elsewhere: colours %.0f / %.0f, compose %.0f / %.0f, "
              "steps %.0f / %.0f, idle %.0f / %.0f" % ((len(cr), sum(late[i] for i in cr)) + tuple(
                  mean(k, w) for k in ("palette", "compose", "path", "idle") for w in (sorted(cr), rest))))
        for i in [i for i in range(len(cams)) if late[i]][:60]:
            print("     late, image %d: line %d; steps %.0fk (physics %.0fk) camera %.0fk compose %.0fk write %.0fk colours %.1fk; "
                  "looked at the clock %dk after the present" % ((i, cams[i]) + tuple(P[k][i] / 1000 for k in (
                      "path", "(physics)", "camera", "compose", "ball write", "palette", "since"))))
        for a, b in sorted(cross, key=lambda c: -abs(cams[c[1]] - cams[c[0]]) / (c[1] - c[0]))[:12]:
            w = range(max(0, a - 1), min(len(cams), b + 2))
            print("     images %d to %d: lines %s; late %s; colours %s; idle %s" % (
                a, b, " ".join(str(cams[i]) for i in w), "".join("L" if late[i] else "." for i in w),
                " ".join("%.1fk" % (P["palette"][i] / 1000) for i in w), " ".join("%dk" % (P["idle"][i] / 1000) for i in w)))
        up = [c for c in cross if cams[c[1]] < cams[c[0]]] or cross
        a, b = max(up, key=lambda c: abs(cams[c[1]] - cams[c[0]]) / (c[1] - c[0]))
        pic, res = ffs1.Picture(card), []
        replay(g, inputs, stop=(max(0, a + off - 3), lambda g: res.append(ffs1.follow(g, pic, b - a + 8, shots="swap"))))
        seen, bad, others, held, miss = res[0]
        print("     the fastest up, again: %d refreshes judged, %d wrong (%d pixels the other end's), views held %d, late %d; "
              "build/flipper/s1-swap-*.png" % res[0])
        ok = not bad and not others
        # A HARD FLIP: the ball off a lower flipper as fast as the model lets one be, into the ramp's mouth
        # (of 325 starts the one that is up the table soonest), both keys struck in its first images
        def fly(g):
            m = g.m
            m.pause()
            for n, v, f in (("x", 216 * 256, "<i"), ("y", 702 * 256, "<i"), ("vx", -150, "<h"), ("vy", -1500, "<h"),
                            ("state", 0, "<H"), ("clip", 0, "<H"), ("reg", 0, "<H")):
                m.write(g.eat("ffs_" + n), struct.pack(f, v))
            m.write(g.eat("ffe_cam"), struct.pack("<H", 440))
            m.write(g.eat("ffe_tjk"), b"\1")
            keys = [3, 3, 3] + [0] * 5 + [3] * 3 + [0] * 21
            m.write(g.eat("ffe_tin"), bytes(keys))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(keys)))
            m.write(g.eat("ffe_ti"), b"\0\0")
            m.write(g.eat("ffe_tgo"), b"\3")
            return len(keys)
        replay(g, [0] * 8)
        n = fly(g)
        names = ffe1.mark_names(g)
        with ffe1.M.bp_trace(g.m, *names, log=True, cap=2000000) as tr:
            g.m.run()
            while g.m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                g.m.advance(frames=5)
        g.m.pause()
        lines = [v[0] for v in ffe2.TCAM.iter_unpack(g.m.read(g.eat("ffe_tlog"), ffe2.TCAM.size * n))]
        q = ffe1.frame_parts([(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names])
        w = [j for j, v in enumerate(q["path"]) if v]
        k = n - len(w)
        print("     A HARD FLIP: lines %s" % " ".join(map(str, lines)))
        for i in range(1, len(lines)):
            j = i - k
            if 0 <= j < len(w) and 130 < lines[i] < 290:
                print("       line %d: steps %.0fk compose %.0fk write %.1fk colours %.1fk, done %dk after the present; idle %dk; period %dk"
                      % ((lines[i],) + tuple(q[p][w[j]] / 1000 for p in ("path", "compose", "ball write", "palette", "since", "idle", "period"))))
        replay(g, [0] * 8)
        fly(g)
        r = ffs1.follow(g, pic, 28, shots="flip")
        print("     ...judged: %d refreshes, %d wrong (%d pixels the other end's), views held %d, late %d; build/flipper/s1-flip-*.png" % r)
        g.m.run()
    return ok and not r[1]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--frames", action="store_true")
    ap.add_argument("--swap", action="store_true")
    ap.add_argument("--late", action="store_true")
    ap.add_argument("--break", dest="spoil")
    a = ap.parse_args()
    ffs1.build()
    ok = True
    for c in a.cards:
        if a.cost:
            cost(c, a.steps or 6000)
        elif a.frames:
            frames(c)
        elif a.late:
            late(c, a.steps or 768)
        elif a.swap:
            ok = swap(c, a.steps or 3072) and ok
        else:
            ok = trace(c, a.steps, a.spoil) and ok
    sys.exit(0 if ok else 1)
