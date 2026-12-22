#!/usr/bin/env python3
"""regulusdivguard - one divide fault inside Regulus Run does not stop the
machine (the row `regulus-divguard`; REGULUS-SPEC 19.10.11, 2026-12-22).

The IBM 5150's ROM (27 OCT 82, the owner's) points INT 0 at F000:FF47, which
writes FFh to the 8259's mask: no timer, no key, no redraw, the AdLib's last
note held - docs/FIELD-NOTES.md 75's picture exactly. Regulus owns INT 0 for
its bracket on an 8086-class machine, counts the fault and goes on.

On a 5150 (GLaBIOS: no period ROM needed), at the title:

  1. INT 0 is the spine's inside the bracket;
  2. one real `div bl` by zero, raised from int 1Ch - inside IRQ0, where
     GLaBIOS's own handler masks the timer too, so this stops the game
     WITHOUT the guard: the frames go on, IRQ0 and IRQ1 stay unmasked,
     [rr_dvn] is 1 and [rr_dvat] is the instruction after the divide;
  3. out of the bracket the vector is the ROM's again.

`--red` puts the ROM's vector back first: 2 must fail (the stopped machine).

    python3 tests/regulusdivguard.py [--red]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusflight as RF                                  # noqa: E402
import regulusholdwrap as HW                                # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

STUB = 0x1A0                    # linear: the IVT's unused user vectors
FAILS = []


def check(cond, msg):
    print("regulusdivguard: %s: %s" % ("ok" if cond else "FAIL", msg), flush=True)
    if not cond:
        FAILS.append(msg)
    return cond


def vec(m, n):
    return struct.unpack("<HH", bytes(m.read(n * 4, 4)))


def inject(m):
    """int 1Ch, ONCE: its own vector put back, then a divide by zero"""
    old = vec(m, 0x1C)
    code = (b"\x1e\x50\x53\x31\xc0\x8e\xd8"                     # push ds ax bx; ds = 0
            + b"\xc7\x06\x70\x00" + struct.pack("<H", old[0])   # [70h] = old
            + b"\xc7\x06\x72\x00" + struct.pack("<H", old[1])
            + b"\x30\xdb\xf6\xf3"                               # xor bl, bl / div bl
            + b"\x5b\x58\x1f\xcf")                              # pop bx ax ds / iret
    m.pause()
    try:
        m.write(STUB, code)
        m.write(0x1C * 4, struct.pack("<HH", STUB, 0))
    finally:
        m.run()
    return STUB + code.index(b"\xf6\xf3") + 2


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    red = "--red" in sys.argv[1:]
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine="os8088_5150_herc_gla",
                     quick=True, verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        rom = vec(m, 0)
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(9)
        base = p.block()["spine"] << 4
        check(vec(m, 0)[1] == p.block()["spine"] and rom[1] != p.block()["spine"],
              "INT 0 is the spine's in the bracket (%04X:%04X, the ROM's %04X:%04X)"
              % (vec(m, 0)[1], vec(m, 0)[0], rom[1], rom[0]))
        if red:
            m.write(0, struct.pack("<HH", *rom))
        after = inject(m)
        try:
            p.wait_ticks(4, guest=6.0)
            f = p.block()["frames"]
            p.wait(lambda d: d["frames"] > f + 6, "six frames", 6.0)
            ran = True
        except (M.MartyError, rrprobe.ProbeError):
            ran = False
        mask = m.inb(0x21)
        check(ran and not mask & 3, "the frames go on after a divide by zero, IRQ0 and "
              "IRQ1 unmasked (mask %02X)" % mask)
        if ran:
            # (rr_dvat follows rr_dvn: regulus.asm's RRVARs)
            n, ip, cs = struct.unpack("<HHH", bytes(m.read(
                base + HW.lst_ref("regulus.lst", "rr_dvn"), 6)))
            at = (ip, cs)
            check(n == 1 and at == (after, 0), "counted once, at %04X:%04X (count %d; want 1 at "
                  "0000:%04X)" % (at[1], at[0], n, after))
            p.command("quit")
            M.until(m, lambda mm: vec(mm, 0) == rom, "the ROM's INT 0 back", guest=20.0)
            check(vec(m, 0) == rom, "out of the bracket INT 0 is the ROM's again")
    if FAILS:
        print("regulusdivguard: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusdivguard: OK")


if __name__ == "__main__":
    main()
