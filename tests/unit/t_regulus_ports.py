#!/usr/bin/env python3
"""t_regulus_ports - Regulus Run's PORTRAIT TILES as the GUEST makes them
(REGULUS-SPEC 15.9.8): SHL's sh_tport, assembled in a private tree's
rrshl.bin, run on an 8086 emulated by unicorn with the pilot store laid in
TABLES as the spine lays it (rrfst<k>.bin at RRF_OFF), for EVERY portrait
tile id on EVERY card - the title's VANCE, NEW RUN's card faces, the
Hercules' silhouette - against the tile the old image carried
(rrtitle.tile_bytes of rrtitle.tiles(), which port_compose / sil_tile are
proved against at the build), byte for byte.

Host only, no emulator of the machine. RED ARM: the same module with one
byte of sh_tport's mode 0Dh nibble shift changed (shl al, 4 -> 3) must
differ - the row can fail. (Until this row, the build proved only the host's
port_compose against the tiles; the guest's code was never run against it,
and a mode 0Dh face came out barred: sh_praw keeps CX but not AH, and
the first nibble was held in AH across the second read.)
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from harness import check, done                             # noqa: E402
import rrtitle as TT                                        # noqa: E402
import t_regulus_save as SV                                 # noqa: E402
from unicorn.x86_const import UC_X86_REG_SI                 # noqa: E402

K = SV.K
TABLES = 0x5000
CARDS = (("vga", 2, 2), ("cga", 1, 1), ("herc", 0, 1))   # card, store, pmapd


def tiles_of(img, S, gen, ad, k, pmapd):
    """[(tile id, got, want)] for every portrait tile of card ad"""
    sh = SV.Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    sh.wr(SV.MOD, ctx + K["RRC_TABLES"], struct.pack("<H", TABLES))
    sh.wr(SV.MOD, ctx + K["RRC_GEOM"] + K["RRG_SH"],
          struct.pack("<H", 348 if ad == "herc" else 200))
    sh.wr(TABLES, K["RRF_OFF"], open(os.path.join(gen, "rrfst%d.bin" % k), "rb").read())
    sh.wr(SV.MOD, S["sh_pmapd"], bytes([pmapd]))
    ts = TT.tiles(ad)
    out = []
    for t in range(1, len(ts)):
        px = ts[t]
        if ad == "cga":
            cx = len(px[0]) // 4
        else:
            cx = len(px[0]) // 8
        want = TT.tile_bytes(px, ad)
        sh.wr(SV.MOD, S["sh_trows"], struct.pack("<H", len(px)))
        sh.wr(SV.MOD, S["sh_qt"], b"\xEE" * 32)
        sh.call(S["sh_tport"], ax=t, cx=cx)
        si = sh.mu.reg_read(UC_X86_REG_SI)
        out.append((t, sh.rd(SV.MOD, si, len(want)), want))
    return out


def run(img, S, gen):
    bad, n = [], 0
    for ad, k, pmapd in CARDS:
        for t, got, want in tiles_of(img, S, gen, ad, k, pmapd):
            n += 1
            if got != want:
                bad.append("%s tile %d: %s, want %s" % (ad, t, got.hex(), want.hex()))
    return bad, n


def main():
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    gen = os.path.join(t.dir, "rrgen")
    img = open(os.path.join(t.dir, "rrshl.bin"), "rb").read()
    S = SV.mapped("apps/regulus/rrshl.asm", ["apps", "apps/regulus", gen], img, equs=True)
    bad, n = run(img, S, gen)
    check(not bad, "sh_tport makes all %d portrait tiles (VGA/EGA, CGA, Hercules "
          "with its silhouette) byte for byte as the image carried them" % n,
          "; ".join(bad[:6]))
    # RED ARM: the nibble shift one bit short
    a = S["sh_tport"]
    i = img.index(b"\xB1\x04\xD2\xE0", a)          # mov cl, 4 / shl al, cl
    red = img[:i + 1] + b"\x03" + img[i + 2:]
    rb, _ = run(red, S, gen)
    check(bool(rb), "RED ARM: sh_tport with its mode 0Dh nibble shift 3 differs",
          "%d tiles differ" % len(rb))
    done("t_regulus_ports")


if __name__ == "__main__":
    main()
