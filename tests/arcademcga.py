#!/usr/bin/env python3
"""ARCADE plays on an MCGA (SPEC.md 39.35.5, ARCADE-SPEC 4.7, 7.7.1, 10.4.1).

    python3 tests/arcademcga.py

A `VIDEO=mcga` kernel (a private tree: SPEC.md 39.9) puts any VGA in mode 11h
and makes OSAPI_FSX_CAPS answer an MCGA's 0x004F - ids 0-3 and FSXM_VGA13 - so
QEMU's VGA runs ARCADE's MCGA paths exactly as a Model 30 would: mode 13h is a
single linear byte-a-pixel plane with a DAC, and nothing here may touch the
Sequencer, Graphics Controller or Attribute Controller (an MCGA has none; QEMU
does, and a stray write to 3C4h in 13h turns chain-4 off and scrambles the
picture, which is how this row would see one).

THE ROMS ARE THE USER'S: the disk is `make arcadedisk`'s (build/arcade720.img,
every set's .ROM beside ARCADE.O88), fetched at pinned hashes and never
committed.

WHAT IT ASSERTS, per game, on the glass AND in the kernel:

  Pac-Man   picked, coined, started: a bracket up ([fsx_task] = 0) in a
            FOREIGN mode 6 ([fsx_cur] = FSXM_VGA13); the screen dump is 640 x
            400 (320 x 200 doubled); the maze's blue walls are there (hundreds
            of pixels), Pac-Man's yellow is, and the picture lies inside
            columns 96-544 of the dump (224 pixels from column 48) - nothing
            lit outside it, so the 13h clear and the layout are both right.
  Q*bert    the same bracket; the pyramid's colours (at least four distinct
            non-black colours of 300 pixels each), inside columns 80-560.
  Invaders  a SAME-MODE bracket ([fsx_cur] = FFh: no mode was set), the
            screen still 640 x 480, the picture lit inside columns 96-544 and
            the desktop's menu bar GONE from the top row (the plane was
            cleared), then Esc: the desktop back (the menu bar's white).

Each game is left with Esc and the launcher is back - the bracket ended, the
screen 640 x 480 with the Arcade window up. THE INSTRUMENT: an MCGA kernel on
QEMU's VGA. MartyPC's VGA XT (`os8088_xt_vga`) runs a VIDEO=mcga kernel as
well and is the first choice by docs/TESTING.md; this row was written and
broken where MartyPC was not built (a worktree), so it is on QEMU - port it
when MartyPC is at hand. Neither emulator is an MCGA: the DCC probe and the
3D8h blank are `vm/ps2-m30`'s (86Box), unexercised here.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88fixture                                          # noqa: E402
import os88build as _B                                      # noqa: E402
import os88sym                                              # noqa: E402
import os88qemu                                             # noqa: E402
import shot                                                 # noqa: E402

SOCK, PIDFILE = os88qemu.paths("arcademcga")
# the desktop's geometry on the B: icon, the Disk window and the Arcade window
# (QEMU's pointer is absolute-by-pinning: tools/mouse.py)
B_ICON = (592, 112)
ARCADE_ROW = (175, 143)             # ARCADE.O88's row in B:'s Disk window
ROW_Y = {"Space Invaders": 151, "Q*bert": 271, "Pac-Man": 295}
PLAY = (80, 360)                    # the launcher's PLAY button
LIST_X = 150

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print("arcademcga: FAIL - %s" % what)
    return cond


def byte(q, sym):
    return q.read(os88sym.linear(sym), 1)[0]


class Mouse:
    def run(self, *args):
        subprocess.run(["python3", "tools/mouse.py", SOCK] + list(args),
                       cwd=ROOT, check=True, capture_output=True)

    def click(self, x, y):
        self.run("click", str(x), str(y))

    def dblclick(self, x, y):
        self.run("to", str(x), str(y))
        subprocess.run(["python3", "tools/qmp.py", SOCK,
                        "mouse_button 1", "sleep 0.08", "mouse_button 0",
                        "sleep 0.12",
                        "mouse_button 1", "sleep 0.08", "mouse_button 0"],
                       cwd=ROOT, check=True, capture_output=True)


def dump(q):
    ppm = os.path.join(os88qemu.RUNDIR, "arcademcga.ppm")
    q.hmp('screendump "%s"' % ppm)
    w, h, pix = shot.read_ppm(ppm)
    os.unlink(ppm)
    return w, h, pix


def census(w, h, pix):
    """Colour -> count, and the extreme columns of anything not black."""
    cnt = {}
    lo, hi = w, -1
    for y in range(h):
        row = pix[y * w * 3:(y + 1) * w * 3]
        for x in range(w):
            c = (row[x * 3], row[x * 3 + 1], row[x * 3 + 2])
            if c != (0, 0, 0):
                cnt[c] = cnt.get(c, 0) + 1
                if x < lo:
                    lo = x
                if x > hi:
                    hi = x
    return cnt, lo, hi


def bracket_up(q):
    return byte(q, "fsx_task") == 0


def launcher(q, m):
    """On the desktop with the Arcade window up: 640 x 480, no bracket."""
    ok = os88qemu.acted(q, lambda: byte(q, "fsx_task") != 0 and True,
                        secs=20.0, what="the bracket to end")
    os88qemu.ui_done(q, os88sym.linear, cap=3.0, what="the desktop")
    w, h, _ = dump(q)
    return ok and w == 640 and h == 480


def play(q, m, game):
    """Pick the game from the list and press PLAY."""
    m.click(LIST_X, ROW_Y[game])
    os88qemu.pace(q, 0.4)
    m.click(*PLAY)
    return os88qemu.acted(q, lambda: bracket_up(q), secs=20.0,
                          what="%s's bracket" % game)


def coin_start(q):
    os88qemu.sendkey(SOCK, "5")
    os88qemu.pace(q, 0.5)
    os88qemu.sendkey(SOCK, "1")


def main():
    os88fixture.need("build/arcade720.img")
    tree = _B.tree("VIDEO=mcga", targets=("os8088-720.img",)).apply()
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (tree.img("os8088-720.img"), _B.at("build/arcade720.img"),
           SOCK, PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(PIDFILE, SOCK)
    q = heapmap.Qmp(SOCK)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)         # host: QEMU's socket coming up
    m = Mouse()
    try:
        if not check(os88qemu.kernel_up(q, os88sym.linear, secs=120.0,
                                        what="the MCGA desktop"),
                     "the desktop never came up"):
            return
        w, h, _ = dump(q)
        check((w, h) == (640, 480), "the forced-MCGA desktop is 640x480 (%dx%d)"
              % (w, h))
        check(byte(q, "vid_kind") == 5,
              "[vid_kind] is VID_MCGA (5): got %d" % byte(q, "vid_kind"))
        m.dblclick(*B_ICON)
        os88qemu.ui_done(q, os88sym.linear, cap=4.0, what="B:'s window")
        m.dblclick(*ARCADE_ROW)
        os88qemu.pace(q, 3.0)
        os88qemu.ui_done(q, os88sym.linear, cap=6.0, what="ARCADE's window")

        # ---- Pac-Man: mode 13h ------------------------------------------
        if check(play(q, m, "Pac-Man"), "Pac-Man refused its bracket"):
            check(byte(q, "fsx_cur") == 6,         # FSXM_VGA13
                  "Pac-Man's bracket is FSXM_VGA13 (fsx_cur %d)"
                  % byte(q, "fsx_cur"))
            coin_start(q)

            def maze():
                w, h, pix = dump(q)
                cnt, lo, hi = census(w, h, pix)
                blue = sum(n for c, n in cnt.items()
                           if c[2] > 180 and c[0] < 90 and c[1] < 90)
                return (w, h) == (640, 400) and blue > 800
            # host: a look is a 640x400 screendump censused on the host; the blue maze on 13h's glass IS the check (no guest byte says it reached the DAC)
            check(os88qemu.acted(q, maze, secs=60.0,
                                 what="Pac-Man's maze on 13h", poll=1.0),
                  "Pac-Man's blue maze never drew on mode 13h")
            w, h, pix = dump(q)
            cnt, lo, hi = census(w, h, pix)
            check((w, h) == (640, 400), "Pac-Man's screen is 640x400 (13h)")
            check(lo >= 96 and hi < 544,
                  "Pac-Man lies in columns 96-543 of the dump (%d..%d)"
                  % (lo, hi))
            yel = sum(n for c, n in cnt.items()
                      if c[0] > 200 and c[1] > 200 and c[2] < 90)
            check(yel >= 30, "Pac-Man's yellow is on the glass (%d)" % yel)
            os88qemu.sendkey(SOCK, "p")                 # the pause box
            os88qemu.pace(q, 1.0)
            w, h, pix = dump(q)
            cnt, _, _ = census(w, h, pix)
            white = sum(n for c, n in cnt.items() if min(c) > 200)
            check(white > 1500, "the PAUSED box drew on 13h (%d white)"
                  % white)
            os88qemu.sendkey(SOCK, "esc")               # (a hold: Esc quits)
            check(launcher(q, m), "Pac-Man left: the launcher is back")
        # ---- Q*bert: mode 13h -------------------------------------------
        if check(play(q, m, "Q*bert"), "Q*bert refused its bracket"):
            check(byte(q, "fsx_cur") == 6,         # FSXM_VGA13
                  "Q*bert's bracket is FSXM_VGA13 (fsx_cur %d)"
                  % byte(q, "fsx_cur"))
            coin_start(q)

            # THE PYRAMID IS ON A BLACK GROUND. Q*bert's attract and "1 COIN
            # = 1 PLAY" screens fill all 320 columns with a blue colour 0 and
            # carry green, yellow and orange text, so "four colours of 300
            # pixels" alone was met by the credit screen whenever the start
            # press had not taken yet - the final pass of 2026-12-05 dumped
            # exactly that (CREDITS 1, the blue reaching columns 0..639) and
            # reported it as the game drawn outside its columns. So the
            # predicate wants black to be most of the dump as well, and a
            # start the game did not take is pressed again (a press with no
            # credit left does nothing once play has begun).
            def pyramid():
                w, h, pix = dump(q)
                cnt, lo, hi = census(w, h, pix)
                big = [c for c, n in cnt.items() if n >= 300]
                black = w * h - sum(cnt.values())
                return ((w, h) == (640, 400) and len(big) >= 4
                        and 2 * black > w * h)
            up = False
            for _ in range(4):
                # host: each look dumps and censuses the whole 13h frame; the pyramid's colours on the glass are the subject, not any game variable
                up = os88qemu.acted(q, pyramid, secs=15.0,
                                    what="Q*bert's pyramid on 13h", poll=1.0)
                if up:
                    break
                os88qemu.sendkey(SOCK, "1")
            check(up, "Q*bert's pyramid never drew (four colours of 300 "
                      "pixels on a black ground)")
            w, h, pix = dump(q)
            cnt, lo, hi = census(w, h, pix)
            check(lo >= 80 and hi < 560,
                  "Q*bert lies in columns 80-559 of the dump (%d..%d)"
                  % (lo, hi))
            os88qemu.sendkey(SOCK, "esc")
            check(launcher(q, m), "Q*bert left: the launcher is back")
        # ---- Space Invaders: a same-mode bracket on mode 11h --------------
        if check(play(q, m, "Space Invaders"), "Invaders refused its bracket"):
            check(byte(q, "fsx_cur") == 0xFF,
                  "Invaders sets NO mode (fsx_cur %d)" % byte(q, "fsx_cur"))
            coin_start(q)

            def invaders():
                w, h, pix = dump(q)
                cnt, lo, hi = census(w, h, pix)
                return (w, h) == (640, 480) and cnt.get((255, 255, 255), 0) > 1500
            # host: each look dumps the 640x480 plane and counts white; the picture on the glass is the assertion, so the floor paces the dumps
            check(os88qemu.acted(q, invaders, secs=40.0,
                                 what="Space Invaders' picture", poll=1.0),
                  "Invaders never drew on the 640x480 plane")
            w, h, pix = dump(q)
            cnt, lo, hi = census(w, h, pix)
            check(lo >= 96 and hi < 544,
                  "Invaders lies in columns 96-543 (%d..%d): the desktop "
                  "under it was cleared" % (lo, hi))
            check(all(pix[(2 * w + x) * 3] == 0 for x in range(0, w, 7)),
                  "the menu bar is gone from row 2")
            os88qemu.sendkey(SOCK, "esc")
            check(launcher(q, m), "Invaders left: the launcher is back")
            w, h, pix = dump(q)
            check(sum(1 for x in range(0, w, 3) if pix[(5 * w + x) * 3]) > 100,
                  "the desktop's menu bar is back")
    finally:
        try:
            q.hmp("quit")
        except Exception:
            pass


if __name__ == "__main__":
    main()
    if fails:
        print("arcademcga: %d FAIL" % len(fails))
        sys.exit(1)
    print("arcademcga: ok - Pac-Man and Q*bert on mode 13h, Invaders on the "
          "same-mode 640x480 plane, each left cleanly")
