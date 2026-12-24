#!/usr/bin/env python3
"""Floppy Flipper: A WHOLE GAME BY KEYS ALONE, to its own end, and its score kept
(FLIPPER-SPEC 57.5, 64.2, 97.5). Nothing is written into the guest.

Suite rows flipper-whole-game-<card>, flipper-k640-whole-game-<card> (soak). The engine
that ships, launched from its window; the plunger pulled, the flippers beaten
blindly for the first ball, till the third is lost. Then: every ball had its number, one after
another; left alone the game goes from GAME OVER to attract by itself with the best
score taking this one in; Esc gives the window back with the game's score on it; the
score is in the settings file on the disk, and in the window opened again from it.

    python3 tests/flipper/ffe18.py [vga|cga|herc ...] [--k640|--esc]
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")      # (the game's disk is written: a copy a run)
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402

A = ffe1.T.A
OUT = ffe1.OUT


def cfg_of(m, name):
    """FLIPPER.CFG as the floppy in B: has it"""
    img, p = OUT / (name + ".img"), OUT / (name + ".cfg")
    m.flush(1, str(img))
    p.unlink(missing_ok=True)
    subprocess.run(["mcopy", "-o", "-i", str(img), "::SYSTEM/APPDATA/FLIPPER.CFG", str(p)], check=False, capture_output=True)
    return p.read_bytes() if p.exists() else b""


def run(card, k640, esc=False, limit=600):
    OUT.mkdir(parents=True, exist_ok=True)
    name = "whole-%s-%s" % ("k640" if k640 else "esc" if esc else "eh", card)
    disk = ROOT / "build" / ("640k-360.img" if k640 else "event360.img")
    bad = []
    if esc:
        import ffs1
        disk, boot = None, lambda: ffs1.boot(card)
    else:
        boot = lambda: os88ui.boot("build/os8088-360.img", apps=str(disk), machine=ffe1.MACHINE[card], quick=True)      # noqa: E731

    def say(what, ok, got=""):
        print("     %-82s %s" % (what, "yes" if ok else "NO  %s" % (got,)), flush=True)
        if not ok:
            bad.append(what)
    print("==== %s, %s: a whole game" % ("640K" if k640 else "ESCAPEMENT" if esc else "Event Horizon", card))
    with boot() as ui:
        class G(ffe1.Game):
            TABLE = "ffk640" if k640 else "ffesc" if esc else "ffeh"
        g = G(ui, card)
        m = g.m
        g.start()
        w = lambda n: g.word(g.eat(n))                                                 # noqa: E731
        score = lambda: struct.unpack("<I", m.read(g.eat("ffs_score"), 4))[0]          # noqa: E731
        attr = lambda: m.read(g.eat("ffe_attr"), 1)[0]                                 # noqa: E731

        def hold(keys, down, up):
            for k in keys:
                m.key(k, down=True, up=False)
            m.advance(frames=down)
            for k in keys:
                m.key(k, down=False, up=True)
            m.advance(frames=up)
        for _ in range(20):                       # (it opens in attract)
            if not attr():
                break
            hold(["Enter"], 12, 30)
        say("Enter in attract begins a game", not attr())
        t0, balls, peak, n = m.status()["cycles"], [], 0, 0
        secs = lambda: (m.status()["cycles"] - t0) / M.GUEST_HZ                         # noqa: E731
        while w("ffs_state") != A["FFST_OVER"] and secs() < limit:
            b = w("ffs_ball")
            if b not in balls:
                balls.append(b)
            hold(["Space"], 14 + 9 * (n % 6), 8)
            for _ in range(5):                    # (the first ball is played, the others are let go)
                hold(["ShiftLeft", "ShiftRight"] if b == 1 and secs() < 45 else [], 7, 11)
                if w("ffs_state") == A["FFST_OVER"]:
                    break
            peak, n = max(peak, score()), n + 1
        m.pause()
        got, over = score(), w("ffs_state") == A["FFST_OVER"]
        m.run()
        say("the game ended by itself (%d s, %s points)" % (secs(), "{:,}".format(got)), over)
        say("its balls were 1, 2 and 3 in turn", balls == [1, 2, 3], balls)
        say("the score only grew, and there is one", got >= peak > 0, (peak, got))
        m.advance(frames=60)
        g.shot(name + "-over.png")
        t0 = m.status()["cycles"]
        while not attr() and secs() < 60:         # (letters asked for are given up by themselves: 95)
            m.advance(frames=30)
        say("left alone, attract begins (%d s after)" % secs(), bool(attr()))
        hi = struct.unpack("<I", m.read(g.eat("ffe_hi"), 4))[0]
        say("the best score has taken it in", hi >= got, (hi, got))
        first = hi == got
        m.run()
        m.key("Escape")
        M.guest_sleep(m, 9)
        g.rebase()
        m.pause()
        # (the answer the window shows: [ff_err] is also what a step of the
        # window's own reading holds ready while it reads - 93.4)
        sh = m.read(g.at("ff_sh"), A["FFSB_SIZE"])
        err = sh[A["FFSB_ERR"]]
        last = struct.unpack_from("<I", sh, A["FFSB_LAST"])[0]
        m.run()
        g.shot(name + "-window.png")
        say("the window is back with no error", err == 0, err)
        # (Bochs's driver takes the window back with Ctrl and a click before a key it sends
        # after a stop, and Ctrl is ANY KEY to attract: a game was begun, and left at 0)
        say("...and says what the last game made", last == got or (last == 0 and bool(os.environ.get("OS88_MEGA"))), (last, got))
        want = struct.pack("<I", hi)
        at = sh[A["FFSB_CFG"]:].find(want)
        say("the settings have the best as the engine had it", first and at >= 0, (first, at))
        m.pause()
        f = cfg_of(m, name)
        m.run()
        say("...and so has FLIPPER.CFG on the disk, at the same place", at >= 0 and f[at:at + 4] == want, (len(f), at))
        ui.menu_pick("Flipper", "Close")
        ui.open("FLIPPER.O88")
        g.wini = ui.window("Floppy Flipper").i
        g.rebase()
        M.guest_sleep(m, 6)
        g.rebase()
        again = m.read(g.at("ff_sh") + A["FFSB_CFG"], len(sh) - A["FFSB_CFG"])
        say("the window opened again has it from there", at >= 0 and again[at:at + 4] == want)
        g.shot(name + "-again.png")
    print("  %s" % ("right" if not bad else "%d THINGS WRONG" % len(bad)))
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--k640", action="store_true")
    ap.add_argument("--esc", action="store_true")
    a = ap.parse_args()
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make", "build/" + ("640k-360.img" if a.k640 else "escape-t720.img" if a.esc else "event360.img")], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ok = [run(c, a.k640, a.esc) for c in a.cards]
    sys.exit(0 if all(ok) else 1)
