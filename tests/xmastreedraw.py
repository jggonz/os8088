#!/usr/bin/env python3
"""xmastreedraw - XMASTREE's room compositor, byte for byte, on an 8088.
(docs/XMASTREE-SPEC.md 3, 4.1, 4.2, 4.7, 7; apps/xmastree/xt_draw.inc)

    make xmdraw && python3 tests/xmastreedraw.py [--machine M] [--shots DIR]

Boots MartyPC (default the 5150 CGA XT at 4.77 MHz), opens XMDRAW.O88 from
B: (tests/xmdraw: the PRODUCTION xt_draw.inc %included, never a copy). The
fixture composes tools/os88xmref.py's 28 scenes - colour and mono bands at
R = 336, 245, 217, 140; a strip from the room's top, one from its middle
with sprites crossing both edges, a band wider than the room whose chrome
must survive, pictures mapped and not; every sprite shift 0..7; widths 1,
3, 4, 30 (the 240x272 tree) and 56 bytes; clipped on all four sides - and
writes each band to XDnn.BIN on B:. This row reads the floppy back over the
debug server (os88flush: no guest FAT code in the reader) and compares each
band with the host model, which composes pixel by pixel and shares no code
with the assembly. The depth is forced per scene through bx_setup, so the
mono path is proven on any adapter; the window then shows a room through
the ordinary strip loop on the machine's own display (--shots keeps it).

It first runs tests/xmdraw/hostrun.py (the same assembly under Unicorn on
the host: the scripted scenes and 40 random ones; it SKIPs without the
`unicorn` module). It also prints the fixture's pit_now timings (XDTIME.BIN, 838 ns units):
on the 4.77 MHz machine these are the XT costs of each primitive.

A failure prints the first differing bytes with plane, row and column.
"""
import argparse
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import os88flush                                            # noqa: E402
import os88marty                                            # noqa: E402
import os88ui                                               # noqa: E402
import os88xmref                                            # noqa: E402

TIMES = (                       # slot, label, repetitions in the slot
    (0, "base copy, colour, whole room (6 strips of 56 rows)", 1),
    (1, "tree 240x272 aligned, colour (6 strips)", 1),
    (2, "ornament 32x32 shift 3, colour", 16),
    (3, "ornament 32x32 aligned, colour", 16),
    (4, "snow: 16 dots of 2x2 through the glass", 16),
    (5, "picture 128x96 into a 48-row strip, colour", 16),
    (6, "outline 32x32", 16),
    (7, "fletcher-16 over 16 KB", 16),
    (8, "tiny 8x5 shift 5, colour", 16),
    (9, "base copy, mono, whole room (2 strips)", 1),
    (10, "tree 240x272, mono (2 strips)", 1),
    (11, "ornament 32x32 shift 3, mono", 16),
    (12, "ornament 32x32 aligned, mono", 16),
    (13, "base copy, colour, EGA rows R=245", 1),
    (14, "tree, colour, EGA rows R=245", 1),
    (15, "decimate one plane 336 -> 245 rows", 1),
)
PIT_US = 1e6 / 1193182.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_5150_cga_gla")
    ap.add_argument("--sys", default="build/os8088-360.img")
    ap.add_argument("--apps", default="build/xmdraw360.img")
    ap.add_argument("--shots", default=None, help="keep a screenshot here")
    ap.add_argument("--keep", default=None, help="keep the guest's bands here")
    a = ap.parse_args()
    if os88xmref.main(["", "check-header"]):
        return 1
    # the same composer on the host first (Unicorn, seconds): scripted and
    # random scenes, ABI on every call; SKIPs without the unicorn module
    import subprocess
    if subprocess.call([sys.executable, os.path.join(HERE, "xmdraw", "hostrun.py"),
                        "--fuzz", "40"]):
        print("FAIL: tests/xmdraw/hostrun.py")
        return 1
    out = a.keep or tempfile.mkdtemp(prefix="xmdraw-")
    os.makedirs(out, exist_ok=True)
    n = len(os88xmref.scenes())
    with os88ui.boot(a.sys, apps=a.apps, machine=a.machine, quick=True) as ui:
        ui.open_drive("B")
        w = ui.open("XMDRAW.O88", expect="window", limit=1800)
        title = w.title
        print("window: %r" % title)
        f = os88flush.Flush(marty=ui.m)
        vol = f.volume(1)
        for i in range(n):
            name = "XD%02d.BIN" % i
            try:
                data = vol.read(name)
            except Exception as e:              # missing: compare says so
                print("%s: %s" % (name, e))
                continue
            open(os.path.join(out, name), "wb").write(data)
        times = vol.read("XDTIME.BIN")
        if a.shots:
            os88ui.UI.settle(ui)
            os.makedirs(a.shots, exist_ok=True)
            fw, fh, rgb = ui.m.fbuf()
            p = os.path.join(a.shots, "xmdraw-%s.png" % a.machine)
            os88marty.write_png_rgb(p, fw, fh, rgb)
            print("shot: %s (%dx%d)" % (p, fw, fh))
    print("timings (pit_now, %s):" % a.machine)
    for slot, label, reps in TIMES:
        lo, hi = struct.unpack_from("<HH", times, slot * 4)
        us = (lo | hi << 16) * PIT_US / reps
        print("  %2d %-52s %9.2f ms%s" % (slot, label, us / 1000.0,
                                         " (each)" if reps > 1 else ""))
    bad = os88xmref.compare(out)
    ok = title.startswith("XMDRAW done %02d/" % n) and not bad
    print("%s: %d scenes, %d differ, window %r, bands in %s"
          % ("PASS" if ok else "FAIL", n, bad, title, out))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
