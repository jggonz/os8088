#!/usr/bin/env python3
"""1942 on an MCGA (SPEC.md 101.1.1, 39.35.8): the scroll that tore every other scanline.

    make 1942disk && python3 tests/n1942_mcga.py

1942's CGA arm scrolls by moving the 6845 start address over the CGA's 16KB wrap.  An
MCGA has neither, and on the real card (86Box's Model 30) the terrain came out torn on
alternating rows.  A private `VIDEO=mcga` kernel makes `OSAPI_FSX_CAPS` answer VID_MCGA
on QEMU's VGA (whose mode 4 and B800 are the MCGA's CGA mode, byte for byte), and the
package takes its MCGA arm: the engine writes a 16KB RAM RING in place of the card's
two banks with its ring arithmetic untouched, and `n_present` PRESENTS the frame to B800
(a scrolled frame copies the contiguous window of each bank, split at the ring's wrap; a
frame that did not scroll copies only its damage rectangles at their screen place).

What it asserts, on guest memory and the card's own bytes, never on a coordinate:

  1  the bracket entered MCGA's CGA mode: [n_mcga] = 1, [n_ringseg] != 0, no error, BIOS mode 4;
  2  after real play, with the loop PAUSED between frames, in a frame that SCROLLED
     (n_shift = 160) and in one that did not (n_shift = 0) - both seen:
       a  the card's two banks are the ring's window at [n_cgastart] BYTE FOR BYTE;
       b  the card is tests/n1942.py's reference renderer's picture (the art and the guest's
          own state, independent of the engine) byte for byte - what a real CGA would show;
  3  [n_cgastart] left 0 and took several values (the ring really wrapped its offset);
  4  the 6845 start address was never written: CRTC R12/R13 read 0;
  5  Esc returns to the 640x480 mono desktop (BIOS mode 11h) and the ring is freed.

The pictures are kept under build/1942-proof/mcga-*.png.
"""
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import os88build                # noqa: E402
import os88qemu                 # noqa: E402
import os88sym                  # noqa: E402
import os88qemu as Q            # noqa: E402
import os88marty as M           # noqa: E402
import os88geom as G            # noqa: E402
import ethernet as E            # noqa: E402
import dispcp                   # noqa: E402
import n1942 as N               # noqa: E402

VID_MCGA = 5
N_CBUF = 16384
OUT = os.path.join(ROOT, "build", "1942-proof")


class Guest:
    def __init__(self, m, base, off):
        self.m, self.base, self.off = m, base, off

    def rd(self, n, size=1):
        return self.m.read(self.base + self.off["n_" + n], size)

    def b(self, n):
        return self.rd(n)[0]

    def w(self, n):
        return struct.unpack("<H", self.rd(n, 2))[0]

    def put(self, n, v, size=1):
        Q.poke(self.m.hmp, self.base + self.off["n_" + n], v.to_bytes(size, "little"))

    def held(self):
        f = self.w("frames")
        Q.pace(self.m, 0.6)
        return self.w("frames") == f and self.b("rendered") == 0


def ring_bad(card, ring, start):
    bad = 0
    for bank in (0, 0x2000):
        for i in range(8000):
            if ring[bank + ((start + i) & 0x1FFF)] != card[bank + i]:
                bad += 1
    return bad


class Shim:
    """what tests/n1942.py's reference renderer reads of a Game: get(), m, base, off, code"""
    def __init__(self, g, code):
        self.m, self.base, self.off, self.code = g.m, g.base, g.off, code

    def get(self, k, n=2):
        return int.from_bytes(self.m.read(self.base + self.off["n_" + k], n), "little")


def png(card, name):
    rgb = ((0, 0, 0), (0, 170, 170), (170, 0, 170), (170, 170, 170))
    px = bytearray()
    for y in range(200):
        base = (y & 1) * 0x2000 + (y >> 1) * 80
        for c in range(80):
            b = card[base + c]
            for sh in (6, 4, 2, 0):
                px += bytes(rgb[(b >> sh) & 3])
    M.write_png_rgb(os.path.join(OUT, name + ".png"), 320, 200, bytes(px))


def main():
    off, code = N.symbols()
    tree = os88build.tree("VIDEO=mcga", targets=("os8088-360.img",)).apply()
    sysimg = tree.img("os8088-360.img")
    disk = os88build.at("build/1942-360.img")
    S = os88sym.linear
    os88qemu.make_test("TESTIMG=" + sysimg, "TESTAPPS=" + disk)
    m = E.Qemu()
    mo = E.Mouse()
    os.makedirs(OUT, exist_ok=True)
    try:
        Q.pace(m, 8)
        E.settle(m)
        dispcp.open_drive(m, mo, S, E.settle, "B")
        win = next(w for w in G.windows(m, S) if w.visible and w.title == "Disk")
        dispcp.open_named(m, mo, S, E.settle, win.x, win.y, "1942.O88")
        win = next(w for w in G.windows(m, S) if w.visible and w.title == "1942")
        raw = m.read(S("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        base = struct.unpack_from("<H", raw, win.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        E.settle(m)
        g = Guest(m, base, off)

        # 1  Enter: the front end runs the bracket; the MCGA arm is taken
        Q.key(m, "ret", secs=0.3)
        assert Q.acted(m, lambda: g.b("infs") == 1 and g.b("mcga") == 1 and g.w("ringseg") != 0, secs=90,
                       what="the bracket"), "did not enter the bracket on an MCGA arm (error %d)" % g.b("error")
        assert g.b("error") == 0, "the bracket reported an error %d" % g.b("error")
        assert g.b("cga") == 1 and g.b("fskind") == VID_MCGA, "kind"
        assert m.read(0x449, 1)[0] == 4, "BIOS mode %d, not 4" % m.read(0x449, 1)[0]

        # start the game (Enter on the title) and play to the scroll
        Q.pace(m, 3)
        if g.b("state") != 1:
            Q.key(m, "ret", secs=0.3)
        assert Q.acted(m, lambda: g.b("state") == 1 and g.w("flightphase") == 0, secs=240, what="takeoff over")
        seen = {"scrolled": 0, "still": 0}
        starts = set()
        tries = 0
        while (not seen["scrolled"] or not seen["still"] or len(starts) < 3) and tries < 40:
            tries += 1
            g.put("paused", 0, 1)
            Q.pace(m, 0.4 + 0.13 * (tries % 7))        # a different phase each time
            g.put("paused", 1, 1)
            assert Q.acted(m, g.held, secs=30, what="the loop to hold"), "the loop did not hold"
            start = g.w("cgastart")
            shifted = g.w("shift") == 160
            card = m.read(0xB8000, 0x4000)
            ring = m.read(g.w("ringseg") << 4, 0x4000)
            assert any(card), "the card is blank"
            bad = ring_bad(card, ring, start)
            assert bad == 0, "the present copied the wrong window (%d bytes differ, start %d)" % (bad, start)
            exp = N.reference(Shim(g, code), "cga")        # the independent renderer: art + guest state
            if bytes(card) != exp:
                bad = [i for i, (x, y) in enumerate(zip(card, exp)) if x != y]
                png(card, "mcga-bad-actual"), png(exp, "mcga-bad-expected")
                raise AssertionError("the card is not the reference picture (%d bytes differ, first %s, start %d, "
                                     "shift %d)" % (len(bad), bad[:8], start, g.w("shift")))
            seen["scrolled" if shifted else "still"] += 1
            starts.add(start)
            if tries in (3, 9):
                png(card, "mcga-play%d" % tries)
        assert seen["scrolled"] and seen["still"], ("did not see both kinds of frame", seen, tries)
        assert len(starts) >= 3 and starts != {0}, ("the ring offset never moved", sorted(starts))

        # 4  no 6845 start address
        for r in (12, 13):
            m.hmp("o /b 0x3d4 %d" % r)
            v = m.hmp("i /b 0x3d5")
            n = int(re.findall(r"0x[0-9a-fA-F]+", v)[-1], 16)
            assert n == 0, "CRTC R%d = %d: the start address was written (%r)" % (r, n, v)

        # 5  Esc leaves; the desktop comes back and the ring goes back to the heap
        g.put("paused", 0, 1)
        Q.key(m, "esc", secs=0.3)
        assert Q.acted(m, lambda: g.b("infs") == 0, secs=30, what="the bracket to close"), "still in the bracket"
        E.settle(m)
        assert g.w("ringseg") == 0, "the ring was not freed"
        assert m.read(0x449, 1)[0] == 0x11, "the desktop mode was not restored (%d)" % m.read(0x449, 1)[0]
        print("n1942_mcga: PASS (frames: %s, ring offsets seen %d)" % (seen, len(starts)))
    finally:
        Q.kill()


if __name__ == "__main__":
    main()
