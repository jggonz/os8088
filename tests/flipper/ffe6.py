#!/usr/bin/env python3
"""Floppy Flipper, E6: the pause, leaving, and the keys (FLIPPER-SPEC 21, 22).

    python3 tests/flipper/ffe6.py [vga|cga|herc ...] [--taps N]

THE PAUSE: P stops the model's clock ([ffs_t]) and silences the sound
([fs_paus]) whatever device N opens meanwhile, the display's text is the pause's, a flipper held across it is
still held after, P again goes on, and Esc leaves from a pause and from the
middle of a clip with the sound closed ([fs_arm] 0).

THE KEYS: taps of each flipper's keys, held from 4 ms to 120 ms at phases the
frame does not choose, counted against the presses the model was handed
([ffe_tfl], the test build's). A typed key (Z, /) must never be lost; a Shift
shorter than a frame can be - the map is the keys held at one instant
(SPEC.md 9.7.3) - and the count says how short.

It boots MartyPC. Suite row flipper-pause-keys-cga (soak).
"""
import argparse
import random
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402

HZ = M.GUEST_HZ


def secs(m, s):
    m.advance(cycles=int(s * HZ))


def tap(m, key, hold, gap):
    m.key(key, down=True, up=False)
    secs(m, hold)
    m.key(key, down=False, up=True)
    secs(m, gap)


def word(g, name, n=1):
    v = struct.unpack("<%dH" % n, g.m.read(g.eat(name), 2 * n))
    return v[0] if n == 1 else v


def leaves(g):
    """Esc, and the launch's claims given back (ff_unload) within 20 s."""
    m = g.m
    m.bp_exec(g.at("ff_unload"))
    m.run()
    m.key("Escape")
    left = m.wait_stop(20) == "breakpoint"
    m.bp_exec()
    m.run()
    return left


def pause(card):
    T = ffe1.T
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        m.pause()
        still = T.A["FFS_STILL"]
        byte = lambda at: m.read(at, 1)[0]                           # noqa: E731
        tap(m, "Space", 0.6, 1.5)                    # the ball is in play
        t0 = word(g, "ffs_t")
        m.key("ShiftLeft", down=True, up=False)      # a flipper held across the pause
        secs(m, 0.3)
        tap(m, "KeyP", 0.08, 0.4)
        t1 = word(g, "ffs_t")
        secs(m, 3.0)
        t2 = word(g, "ffs_t")
        ok = [("P pauses", byte(g.eat("ffe_set")) & still and byte(g.at("fs_paus")) == 1),
              ("the model's clock stands", t1 > t0 and t2 == t1),
              ("the display says so", word(g, "ffe_dsig") == 0x0200)]
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        M.write_png_rgb(str(ffe1.OUT / ("e6-%s-paused.png" % card)), *m.fbuf())
        dev = []
        for _ in range(3):                           # (N under the pause: every device, and round to the first)
            tap(m, "KeyN", 0.08, 0.4)
            dev.append((byte(g.at("fs_arm")), byte(g.at("fs_paus"))))
        ok.append(("N under it opens each device silent: %s" % dev, len({v for v, _ in dev}) > 1 and all(p == (v != 0) for v, p in dev)))
        tap(m, "KeyP", 0.08, 0.5)
        t3 = word(g, "ffs_t")
        ok += [("P resumes", not byte(g.eat("ffe_set")) & still and byte(g.at("fs_paus")) == 0),
               ("the clock goes on from where it stood: %d steps in 0.58 s at %d a second"
                % (t3 - t2, T.RATES[card]), 0 < t3 - t2 <= 0.62 * T.RATES[card]),
               ("the flipper is still held", byte(g.eat("ffe_in")) & T.A["FFI_LEFT"])]
        m.key("ShiftLeft", down=False, up=True)
        # three keys at once
        for k in ("ShiftLeft", "ShiftRight", "Space"):
            m.key(k, down=True, up=False)
        secs(m, 0.3)
        both = byte(g.eat("ffe_in"))
        for k in ("ShiftLeft", "ShiftRight", "Space"):
            m.key(k, down=False, up=True)
        want = T.A["FFI_LEFT"] | T.A["FFI_RIGHT"] | T.A["FFI_PLUNGE"]
        ok.append(("both flippers and the plunger held at once", both & want == want))
        # leaving from a pause
        tap(m, "KeyP", 0.08, 0.4)
        left = leaves(g)
        secs(m, 1.0)
        ok.append(("Esc leaves from a pause, the sound closed", left and byte(g.at("fs_arm")) == 0))
        M.write_png_rgb(str(ffe1.OUT / ("e6-%s-left.png" % card)), *m.fbuf())
        # ...and from the middle of the serve's clip
        m.run()
        g.start()                                    # (Enter again, in the window)
        m.pause()
        secs(m, 0.5)
        left = leaves(g)
        secs(m, 1.0)
        ok.append(("Esc leaves from the serve's clip", left and byte(g.at("fs_arm")) == 0))
        m.run()
    print("==== %s: the pause and leaving" % card)
    for what, v in ok:
        print("     %-74s %s" % (what, "yes" if v else "NO"))
    return all(v for _, v in ok)


def keys(card, taps):
    T = ffe1.T
    rnd = random.Random(88)
    rows = []
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        m.pause()
        tap(m, "Space", 0.6, 1.0)                    # a ball in play: frames of every length
        f0 = word(g, "ffe_frames")
        for kind, pair in (("typed (Z, /)", ("KeyZ", "Slash")), ("Shift", ("ShiftLeft", "ShiftRight"))):
            for hold in (0.004, 0.012, 0.03, 0.06, 0.12):
                a = word(g, "ffe_tfl", 2)
                sent = [0, 0]
                for _ in range(taps):
                    side = rnd.randrange(2)
                    sent[side] += 1
                    # (70 ms: the same key again inside two frames is one
                    # press to the engine, and no finger does it)
                    tap(m, pair[side], hold, rnd.uniform(0.07, 0.3))
                secs(m, 0.3)
                b = word(g, "ffe_tfl", 2)
                rows.append((kind, hold, sum(sent), b[0] - a[0] + b[1] - a[1],
                             (sent[0], b[0] - a[0], sent[1], b[1] - a[1])))
        frames, miss = word(g, "ffe_frames") - f0, word(g, "ffe_miss")
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    print("==== %s: %d taps a row, over %d frames (%d retraces missed)" % (card, taps, frames, miss))
    bad = 0
    for kind, hold, sent, seen, sides in rows:
        print("     %-13s held %3d ms: %3d sent, %3d flips seen   (left %d/%d, right %d/%d)"
              % (kind, hold * 1000, sent, seen, sides[1], sides[0], sides[3], sides[2]))
        if kind.startswith("typed") and seen != sent:
            bad += 1
    return not bad


def commit(card):
    """THE WHEEL'S COMMIT, reached on purpose: with the ball at rest in the
    plunger's lane a slingshot is told it was struck (its frames poked, as
    an event would), which makes it a candidate away from the ball - and the
    glass is compared with the picture while it is shown struck and after."""
    T = ffe1.T
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        pic = ffe1.Picture(card)
        spr = [i for i, f in enumerate(T.sprites(card)) if f["drv"][:2] == ("EVENT", "SLING")]
        m.advance(frames=120)
        m.pause()
        pic.wrong(pic.observed(m), pic.expect(g.state()), False)   # (the Hercules: where its field sits)
        c0, wrong, shown = word(g, "ffe_wcom"), 0, 0
        for k in range(12):
            i = spr[k % 2]
            m.write(g.eat("ffe_pt") + i, bytes([30]))
            m.write(g.eat("ffe_pact"), bytes([1]))
            for want in (1, 0):
                secs(m, 0.45 if want else 1.0)
                m.bp_exec(g.eat("..@ffe_t_end"))             # (looked at between two frames)
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                m.bp_exec()
                secs(m, 0.004)
                st = g.state()
                shown += st["pose"][i] == want
                o, e = pic.undisplay(pic.observed(m).copy(), pic.expect(st), pic.top(st))
                wrong += bool(pic.wrong(o, e, False))
        done = word(g, "ffe_wcom") - c0
        late = word(g, "ffe_wover")
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    print("==== %s: the wheel's commit: 24 changes of a slingshot's pose, %d shown when looked at, "
          "%d by FFV_COMMIT (%d past the deadline), %d pictures wrong of 24"
          % (card, shown, done, late, wrong))
    return wrong == 0 and done > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["cga"])
    ap.add_argument("--taps", type=int, default=60)
    ap.add_argument("--only", choices=("pause", "keys", "commit"))
    a = ap.parse_args()
    ffe2.build()
    ok = True
    for card in a.cards:
        if a.only in (None, "pause"):
            ok &= pause(card)
        if a.only in (None, "keys"):
            ok &= keys(card, a.taps)
        if a.only in (None, "commit"):
            ok &= commit(card)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
