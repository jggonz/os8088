#!/usr/bin/env python3
"""The 8086 PS/2's mouse, through its own ROM - SPEC.md 9.9.10.

    python3 tests/ps2m30.py [--leg ps2|none|both]

ON 86BOX's IBM PS/2 MODEL 30 (`vm/ps2-m30`, machine `ibmps2_m30`), with
IBM's own ROM: an 8086 with MCGA and NO 8042 - the keyboard and the mouse
are two serial interfaces in the gate array, both on IRQ1, and the ROM hands
a mouse packet to whatever handler `int 15h C207h` named. MartyPC has no
such machine and QEMU has an 8042, so 86Box is the only instrument for this
(docs/TESTING.md's list, entry 4's shape: the hardware is not there).

LEG ps2 (a PS/2 mouse in the socket):
  1. `[mou_p2bio]` = 1 - model byte FAh seen, the equipment word's bit 2
     set, and C205/C207/C200 all accepted;
  2. `[mou_p2]` = 0 and `[mou_p2st]` = 0 - the 8042 road never ran, so
     nothing touched port 64h (there is none);
  3. relative motion, UNEQUAL on the two axes and in both directions:
     `[mou_seen]` set, `[mou_port]` = MOU_P2ROW, and the pointer moved by
     EXACTLY what the mouse did on each axis - so a lost Y inversion, a
     crossed axis or a sign decoded unsigned each read wrong. A direction
     test is not enough: swapped X and Y keep both signs (they are byte
     0's) and read as large moves the right way;
  4. the left button held and released reaches `[mouse_btn]` both ways.
LEG none (nothing plugged in): `[mou_p2bio]` = 80h - the equipment word
  said no pointing device, so the ROM was never asked - and the desktop is
  up with no PS/2 mouse claimed.

VERIFIED TO FAIL: with mou_p2_init's tier gate sent to `.none` as before
SPEC.md 9.9.10 (the owner's Model 30, four mice, no pointer), leg ps2 reads
mou_p2bio 0 and the pointer never moves; with mou_p2_cb's X and Y stack
slots swapped, step 3's per-axis deltas are each other's.

Every wait is on guest state (`Box.until`, `kernel_up`); `turbo` is on
because the floppy's timing is not the subject.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
os.chdir(ROOT)
import os88box                                                  # noqa: E402
import os88sym                                                  # noqa: E402

SYS = "build/os8088-720.img"
APPS = "build/apps720.img"
POST = (("RESUME", "f1"),)      # the Model 30's POST stops on its 1790 (no
                                # fixed disk configured) until F1


class Fail(Exception):
    pass


def check(bad, what, got, exp):
    ok = got == exp
    print("   %-48s %s%s" % (what, "ok " if ok else "BAD",
                             "" if ok else "  got %r, want %r" % (got, exp)))
    if not ok:
        bad.append(what)


def move(b, dx, dy, what):
    """Relative motion, then wait for the pointer to stop changing: the
    packet's arrival is the ROM's IRQ1, so its effect is read, not timed."""
    x0, y0 = b.pointer()
    b.mouse(dx, dy)
    seen = [None]

    def moved():
        p = b.pointer()
        if p == (x0, y0):
            return False
        if p != seen[0]:
            seen[0] = p
            return False
        return True
    b.until(moved, what, guest_ms=3000, step_ms=50)
    x1, y1 = b.pointer()
    return x1 - x0, y1 - y0


def leg_ps2(eq):
    bad = []
    row = eq["MOU_P2ROW"]
    with os88box.launch("ps2-m30", name="ps2m30-ps2", temp=True, turbo=True,
                        fresh=True, a=SYS, b=APPS,
                        sets=["Input devices.mouse_type=ps2"]) as b:
        b.kernel_up(guest_ms=240000, prompts=POST)
        print(" leg ps2")
        check(bad, "mou_p2bio: the ROM's road is live", b.byte("mou_p2bio"), 1)
        check(bad, "mou_p2bah: no call refused", b.byte("mou_p2bah"), 0)
        check(bad, "mou_p2: the 8042 road did not run", b.byte("mou_p2"), 0)
        check(bad, "mou_p2st: ...not even its first step",
              b.byte("mou_p2st"), 0)
        # down-right, unequal, from the centre: neither axis can clamp
        dx, dy = move(b, 24, 10, "the pointer to move down-right")
        check(bad, "mou_seen", b.byte("mou_seen"), 1)
        check(bad, "mou_port = MOU_P2ROW", b.byte("mou_port"), row)
        # EXACT, not a direction: a swapped X and Y keep both signs here
        # (the sign bits are byte 0's, and a magnitude read as the other
        # axis's is a big move the right way) - MEASURED passing a
        # direction-only check. Motion is 1:1 at this size
        check(bad, "down-right (24, 10): the deltas", (dx, dy), (24, 10))
        dx, dy = move(b, -8, -20, "the pointer to move up-left")
        check(bad, "up-left (-8, -20): the deltas", (dx, dy), (-8, -20))
        b.mouse(0, 0, buttons=1)
        b.until(lambda: b.byte("mouse_btn") & 1, "the left button down",
                guest_ms=3000, step_ms=50)
        check(bad, "mouse_btn: left down", b.byte("mouse_btn") & 3, 1)
        b.mouse(0, 0, buttons=0)
        b.until(lambda: not b.byte("mouse_btn") & 1, "the left button up",
                guest_ms=3000, step_ms=50)
        check(bad, "mouse_btn: up", b.byte("mouse_btn") & 3, 0)
    return bad


def leg_none(eq):
    bad = []
    with os88box.launch("ps2-m30", name="ps2m30-none", temp=True, turbo=True,
                        fresh=True, a=SYS, b=APPS,
                        sets=["Input devices.mouse_type=none"]) as b:
        b.kernel_up(guest_ms=240000, prompts=POST)
        print(" leg none")
        check(bad, "mou_p2bio: POST found no pointing device",
              b.byte("mou_p2bio"), 0x80)
        check(bad, "mou_p2: no PS/2 mouse claimed", b.byte("mou_p2"), 0)
        check(bad, "mou_seen: nothing has spoken", b.byte("mou_seen"), 0)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", choices=("ps2", "none", "both"), default="both")
    a = ap.parse_args()
    eq = os88sym.equates()
    bad = []
    try:
        if a.leg in ("ps2", "both"):
            bad += leg_ps2(eq)
        if a.leg in ("none", "both"):
            bad += leg_none(eq)
    except SystemExit as e:
        if e.code not in (0, None):
            print("ps2m30: FAIL - %s" % e.code)
            return 1
        raise
    if bad:
        print("ps2m30: FAIL - %d check(s): %s" % (len(bad), "; ".join(bad)))
        return 1
    print("ps2m30: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
