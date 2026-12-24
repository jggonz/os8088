#!/usr/bin/env python3
"""Floppy Flipper: HOW LONG A LAUNCH IS, from Enter in the window to the first frame. A bench, no row.

    OS88_EMU=86box python3 tests/flipper/ffstart.py [--table k640|eh] [--machine NAME] [--image DISK --maps DIR]

On 86Box the machine is an 8088 at 4.77 MHz with an OTI VGA and a Sound Blaster 2.0 (as the owner's, whose
VGA has wait states and whose disk turns); without OS88_EMU it is MartyPC's, whose VGA has none.
A disk of another build wants that build's flipper.map: copy both into a directory and name it (--maps).
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffk2                # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--table", choices=("k640", "eh"), default="k640")
    p.add_argument("--machine", default="os8088_xt_vga_sb")
    p.add_argument("--image")
    p.add_argument("--maps", type=Path)
    a = p.parse_args()
    os.chdir(ROOT)
    if a.maps:
        ffe1.B = a.maps
    img = a.image or {"k640": "build/640k-360.img", "eh": "build/flipper360.img"}[a.table]
    with os88ui.boot("build/os8088-360.img", apps=img, machine=a.machine, quick=True) as ui:
        g = {"k640": ffk2.Game, "eh": ffe1.Game}[a.table](ui, "vga" if "vga" in a.machine else "cga" if "cga" in a.machine else "herc")
        m = g.m
        m.bp_exec(g.at("..@ff_t_loaded"))
        m.run()
        t0 = m.status()["cycles"]
        m.key("Enter")
        assert m.wait_stop(300) == "breakpoint", "the launch did not reach its first frame"
        print("%s on %s: Enter to the first frame %.1f s" % (img, a.machine, (m.status()["cycles"] - t0) / 4772727.0))
        m.bp_exec()


if __name__ == "__main__":
    main()
