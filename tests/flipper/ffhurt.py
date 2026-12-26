#!/usr/bin/env python3
"""A table's file with a wrong byte in it, and NO press of "Reload tables" (docs/FLIPPER-SPEC.md 117.4): its
chunks are not added up then but for its code (85.5), and what stands between a bad disk and the memory is
the unpacker.

    python3 tests/flipper/ffhurt.py vga|cga|herc [--table eh|k640|esc]

One boot a chunk of the launch, a byte put wrong where the unpacker is bound to notice it (found with
ffunz86.py's own machine), Enter as the window comes up. The launch must END, within a minute of the
guest's, with the sentence "Table damaged", every claim it made given back; and the VGA's desktop back
where the wrong chunk is a band of the picture, which comes inside the bracket.

And what the unpacker does NOT notice, one boot each: a bit of the table's code (its sum), the top bit of a
chunk's place in the directory (the head's sum: ff_groups divides by it), and, on the CGA, a bit of the ball's
that gives it more lines than its claim holds (ffl_sizes).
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
    seen, cases = set(), []
    for i, (cid, card, fl, seq, off, plen, ulen) in enumerate(chunks):
        if card not in (A["FFK_" + a.card.upper()], A["FFK_ALL"]) or fl & A["FFDF_INLINE"]:
            continue
        z, name = f[off:off + plen], T.NAMES[cid]
        if cid == A["FFC_CODE"]:
            whole = cpu.run(z, ulen, over=False)[1]
            for _ in range(2000):
                k, b = r.randrange(plen // 3, plen - 40), r.randrange(8)
                cf, got, _ = cpu.run(z[:k] + bytes([z[k] ^ 1 << b]) + z[k + 1:], ulen, over=False)
                if not cf and got != whole:
                    break
            else:
                sys.exit("ffhurt: every byte of the code is noticed")
            cases.append(("%s, unnoticed" % name, k, plen, off + k, 1 << b))
        elif cid == A["FFC_BALL"] and a.card == "cga":
            for k, b in ((k, b) for k in range(min(plen, 600)) for b in range(8)):
                cf, got, _ = cpu.run(z[:k] + bytes([z[k] ^ 1 << b]) + z[k + 1:], ulen, over=False)
                if not cf and (got[A["FFB_RH"]] > 21 or got[A["FFB_BH"]] > 56):
                    break
            else:
                sys.exit("ffhurt: no bit makes the ball too big")
            cases.append(("%s of %d and %d lines" % (name, got[A["FFB_RH"]], got[A["FFB_BH"]]), k, plen, off + k, 1 << b))
        elif cid == A["FFC_COLL"] and not seq:
            at = A["FFT_DIR"] + A["FFD_SIZE"] * i + A["FFD_OFF"] + 3
            cases.append(("%s's place" % name, at, A["FFT_DIR"] + A["FFD_SIZE"] * len(chunks), at, 0x80))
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
        cases.append(("%s #%d" % (T.NAMES[cid], seq), k, plen, off + k, z[k] ^ y[k]))
    for name, k, of, at, flip in cases:
        d = out / ("hurt-%s-%d" % (a.card, os.getpid()))
        d.mkdir(exist_ok=True)
        (d / fft).write_bytes(f[:at] + bytes([f[at] ^ flip]) + f[at + 1:])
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
            print("ffhurt: %s, %s: %s, byte %d of %d wrong: over in %.1f s, answer %d, %d claims left: %s" % (
                a.table, a.card, name, k, of, t, err, left, "right" if ok else "WRONG"), flush=True)
        for p in d.iterdir():
            p.unlink()
        d.rmdir()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
