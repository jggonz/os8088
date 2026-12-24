#!/usr/bin/env python3
"""Floppy Flipper: a launch SPLIT into its parts, on 86Box as on MartyPC. A bench, no row.

    OS88_EMU=86box python3 tests/flipper/ffsplit.py [eh|k640|esc] [vga|cga|herc] [--ready] [--each]
                   [--tree DIR] [--disk NAME] [--machine NAME]

Enter in the window to the first frame, in guest seconds: the reads, the unpacking, the copy to the VGA, the
ring cards' shifts, the rest, and how many int 13h calls. ffload.py says the same of MartyPC and holds the bytes;
its breakpoint log is MartyPC's alone, so here the machine is stopped at each mark and let go.

$OS88_86BOX_VM names 86Box's machine: vm/xt640 (an XT with the BIOS of 1986) when it is not set. THE BIOS MATTERS
(FLIPPER-SPEC 117.8): that one waits a second for a floppy's motor, a 5150's does not. The names of machines are
MartyPC's; the default has a Sound Blaster. --disk flipper3-720.img: the table is the list's, by its place.
"""
import argparse
import os
import shutil
import struct
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffload              # noqa: E402

MARKS = ("read0", "read1", "decomp0", "decomp1", "loaded")
CARD = {"vga": ("up0", "up1"), "cga": ("shift0", "shift1"), "herc": ("shift0", "shift1")}
NAME = {"vga": "xt_vga_sb", "cga": "5150_cga_sb_gla", "herc": "5150_herc_sb_gla"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("table", nargs="?", default="esc", choices=ffload.TABLES)
    ap.add_argument("card", nargs="?", default="vga", choices=NAME)
    ap.add_argument("--ready", action="store_true", help="Enter once the window has made ready all it means to")
    ap.add_argument("--each", action="store_true", help="every mark, and when")
    ap.add_argument("--tree", type=Path, default=ROOT / "build", help="the disks and the maps of another build")
    ap.add_argument("--disk")
    ap.add_argument("--machine")
    a = ap.parse_args()
    os.chdir(ROOT)
    img, _, code = ffload.TABLES[a.table]
    ffe1.B, ffe1.Game.TABLE = a.tree, code
    img = a.disk or (img if (a.tree / img).exists() else ffload.OLD)
    home = ROOT / ("build/flipper/split-%d.img" % os.getpid())
    home.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(a.tree / img, home)
    try:
        with os88ui.boot("build/os8088-360.img", apps=str(home), machine=a.machine or "os8088_" + NAME[a.card], quick=True) as ui:
            g = ffe1.Game(ui, a.card)
            m = g.m
            for _ in range(list(ffload.TABLES).index(a.table) if "3-720" in img else 0):
                m.key("ArrowDown")
                M.guest_sleep(m, 2.5 if a.ready else 1.5)
            if a.ready:
                M.until(m, lambda _: (g.rebase(), m.read(g.at("ff_pre"), 1)[0])[1] >= 5, "the window ready", guest=120)
                M.guest_sleep(m, 3)
            g.rebase()
            m.pause()
            off, seg = struct.unpack("<HH", m.read(0x13 * 4, 4))
            marks = {g.at("..@ff_t_" + k): k for k in MARKS + CARD[a.card]}
            marks[(seg << 4) + off] = "int 13h"
            m.bp_exec(*marks)
            m.run()
            t0, hits = m.status()["cycles"], []
            m.key("Enter")
            while not hits or hits[-1][0] != "loaded":
                assert m.wait_stop(120) == "breakpoint", "the launch did not reach its first frame"
                r = m.regs()
                hits.append((marks[(r["cs"] << 4) + r["ip"]], (m.status()["cycles"] - t0) / M.GUEST_HZ))
                m.run()
            m.bp_exec()
    finally:
        home.unlink(missing_ok=True)
    part, count = {}, {}
    begun = {}
    for k, t in hits:
        if k[-1] == "0":
            begun[k[:-1]] = t
        elif k[-1] == "1":
            part[k[:-1]] = part.get(k[:-1], 0) + t - begun[k[:-1]]
            count[k[:-1]] = count.get(k[:-1], 0) + 1
    total = hits[-1][1]
    print("%s %s, %s, %s: %.1f s = reads %.1f (%d) + unpacking %.1f + %s %.1f + the rest %.1f; int 13h %d" % (
        a.table, a.card, img, "ready" if a.ready else "at once", total, part.get("read", 0), count.get("read", 0), part.get("decomp", 0),
        "the copy to the card" if a.card == "vga" else "the shifts", part.get(CARD[a.card][0][:-1], 0), total - sum(part.values()),
        sum(k == "int 13h" for k, _ in hits)))
    if a.each:
        print("  ".join("%s %.2f" % h for h in hits))


if __name__ == "__main__":
    main()
