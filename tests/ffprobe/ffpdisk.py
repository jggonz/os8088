#!/usr/bin/env python3
"""One floppy with both Floppy Flipper probes and their pictures, for a real
machine: build/ffp/ffprobe-360.img and build/ffp/ffprobe-1440.img.

Boot os8088 as usual, put this disk in B:, open it and run:
  FFP1.O88  on a VGA: the table in 256 colours, scrolled, palette cycling
  FFP2.O88  on a CGA or a Hercules: the table through the ring, with the
            R5 fine scroll (F turns it on and off)

    python3 tests/ffprobe/ffpdisk.py
"""
import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "ffp"


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    load("ffp1").build()
    load("ffp2").build()
    files = [str(OUT / n) for n in ("ffp1.o88", "ffp2.o88", "EHPAL.BIN", "EHTBL.BIN",
                                    "EHCGA.BIN", "EHHRC.BIN")]
    for size in ("360", "1440"):
        img = OUT / ("ffprobe-%s.img" % size)
        subprocess.run(["python3", "tools/os88disk.py", "-o", str(img), "--size", size,
                        "--no-pack"] + files, cwd=ROOT, check=True)
        subprocess.run(["python3", "tools/os88disk.py", "--verify", str(img)], cwd=ROOT, check=True)
