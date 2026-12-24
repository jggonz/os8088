#!/usr/bin/env python3
"""A table's file with a wrong byte in it, and NO press of "Reload tables" (docs/FLIPPER-SPEC.md 117.4): its
chunks are not added up then (85.5), and what stands between a bad disk and the memory is the unpacker.

    python3 tests/flipper/ffhurt.py vga|cga|herc [--table eh|k640|esc]

One boot a chunk of the launch, a byte put wrong where the unpacker is bound to notice it (found with
ffunz86.py's own machine), Enter as the window comes up. The launch must END, within a minute of the
guest's, with the sentence "Table damaged", every claim it made given back; and the VGA's desktop back
where the wrong chunk is a band of the picture, which comes inside the bracket.
"""
import argparse
import os
import random
import struct
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffload              # noqa: E402
import ffunz86             # noqa: E402

T, A = ffe1.T, ffe1.T.A


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("card", choices=T.CARDS)
    ap.add_argument("--table", default="esc", choices=ffload.TABLES)
    a = ap.parse_args()
    os.chdir(ROOT)
    _, fft, code = ffload.TABLES[a.table]
    ffe1.Game.TABLE = code
    f = (ROOT / "build" / fft).read_bytes()
    cpu, r, bad = ffunz86.Machine(*ffunz86.build(None)), random.Random(5), 0
    out = ROOT / "build/flipper"
    out.mkdir(parents=True, exist_ok=True)
    chunks = [struct.unpack_from("<BBBBIHH", f, A["FFT_DIR"] + A["FFD_SIZE"] * i) for i in range(struct.unpack_from("<H", f, A["FFT_NCHUNK"])[0])]
    seen = set()
    for cid, card, fl, seq, off, plen, ulen in chunks:
        if (card not in (A["FFK_" + a.card.upper()], A["FFK_ALL"]) or fl & A["FFDF_INLINE"] or not fl & A["FFDF_PACKED"]
                or cid in (A["FFC_HELP"], A["FFC_SHOT"]) or cid in seen):
            continue
        seen.add(cid)                              # (one of each kind: a band is a band)
        z, n = f[off:off + plen], ulen + (fl & A["FFDF_LIST"])
        for _ in range(200):
            k = r.randrange(plen // 3, plen - 40)
            y = bytearray(z)
            y[k] ^= 1 << r.randrange(8)
            if cpu.run(bytes(y), n, over=False)[0]:
                break
        else:
            sys.exit("ffhurt: no byte of %s is noticed" % T.NAMES[cid])
        d = out / ("hurt-%s-%d" % (a.card, os.getpid()))
        d.mkdir(exist_ok=True)
        (d / fft).write_bytes(f[:off] + bytes(y) + f[off + plen:])
        img = d / "t.img"
        subprocess.run([sys.executable, "tools/os88disk.py", "--size", "360", "-o", str(img), "--folder", "SYSTEM/APPDATA",
                        str(d / fft), "build/flipper.o88"], check=True, stdout=subprocess.DEVNULL)
        with os88ui.boot("build/os8088-360.img", apps=str(img), machine=ffe1.MACHINE[a.card], quick=True) as ui:
            g = ffe1.Game(ui, a.card)
            m = g.m
            over = g.at("..@ff_t_over")
            with M.bp_trace(m, over) as tr:
                t0 = m.status()["cycles"]
                m.key("Enter")
                M.until(m, lambda _: tr.hits, "the launch to end", guest=60)
                t = (tr.hits[0]["cycles"] - t0) / M.GUEST_HZ
            M.guest_sleep(m, 3)
            g.rebase()
            err = m.read(g.at("ff_err"), 1)[0]
            left = sum(map(bool, m.read(g.at("ff_claims"), 16)))
            ok = err == 4 and not left and "Floppy Flipper" in ui.titles()
            bad += not ok
            print("ffhurt: %s, %s: %s #%d, byte %d of %d wrong: over in %.1f s, answer %d, %d claims left: %s" % (
                a.table, a.card, T.NAMES[cid], seq, k, plen, t, err, left, "right" if ok else "WRONG"), flush=True)
        for p in d.iterdir():
            p.unlink()
        d.rmdir()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
