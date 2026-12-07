#!/usr/bin/env python3
"""EXCITEBIKE on an MCGA (SPEC.md 39.35.4): the game that REFUSED a Model 25/30 plays.

    make excitebikedisk && python3 tests/excitebike_mcga.py

A private `VIDEO=mcga` kernel makes `OSAPI_FSX_CAPS` answer VID_MCGA (mask 0x4F:
the CGA modes and 13h, never Mode X or 0Dh) on QEMU's VGA, whose mode 4 and B800
are byte-for-byte what the MCGA's CGA mode is.  The package then takes its MCGA arm
(mcga.inc): the CGA scroll engine over a 16KB RAM ring and a software present,
with no 6845 start address written - which a real MCGA does not have.

What it asserts, on guest memory and the card's own bytes, never on a remembered coordinate:

  1  the front end PLAYS: xb_frontplay = 1 and xb_fskind = VID_MCGA before Enter (it said
     `VGA, CGA OR HERC ONLY` and refused before this arm existed);
  2  the bracket entered MCGA's CGA mode: xb_fs = 1, no error, [xb_mcga] = 1 and BIOS mode 4;
  3  after a jump and a scrolling run the card's two banks are the ring's window at
     [xb_shownS] BYTE FOR BYTE (the present copied the right 8,000 bytes a bank), and
     the picture is the reference renderer's PIXEL FOR PIXEL with two sprites on it
     (tools/exbsim.py - the same oracle excitebikevideocga holds the CGA to);
  4  a LATER frame in which only the sprites moved (no scroll) is again exactly the reference:
     the boxes-only present, and the old footprints erased;
  5  the CRTC start address was never written: 6845 R12/R13 read back 0;
  6  Esc returns to the 640x480 mono desktop (BIOS mode 11h, 640x480 framebuffer).

The picture is kept under build/excitebike-proof/mcga-*.png.
"""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import os88build                # noqa: E402
import os88qemu                 # noqa: E402
import os88qemu as Q            # noqa: E402
import os88sym                  # noqa: E402
import os88marty as M           # noqa: E402
import os88geom as G            # noqa: E402
import ethernet as E            # noqa: E402
import dispcp                   # noqa: E402
import excitebike_video as V    # noqa: E402

X = V.X
VID_MCGA = 5
OUT = os.path.join(ROOT, "build", "excitebike-proof")


class Guest:
    def __init__(self, m, base, sym):
        self.m, self.base, self.sym = m, base, sym

    def rd(self, n, size=1):
        return self.m.read(self.base + self.sym[n], size)

    def b(self, n):
        return self.rd(n)[0]

    def w(self, n):
        return struct.unpack("<H", self.rd(n, 2))[0]

    def put(self, n, v, size=1):
        v = bytes([v]) if isinstance(v, int) and size == 1 else (
            struct.pack("<H", v) if isinstance(v, int) else bytes(v))
        Q.poke(self.m.hmp, self.base + self.sym[n], v)

    def held(self):
        """the race loop is parked at the end of a frame (xb_tpause) and has stopped drawing"""
        if self.b("xb_tpause") != 1:
            return False
        f = self.w("xb_frames")
        Q.pace(self.m, 0.5)
        return self.w("xb_frames") == f

    def go(self, frames):
        self.put("xb_tframes", frames, 2)
        self.put("xb_tpause", 0)
        assert Q.acted(self.m, lambda: self.b("xb_tpause") == 1, secs=60,
                       what="%d frames to be rendered" % frames), "the frames never finished"
        assert Q.acted(self.m, self.held, secs=10, what="the loop to hold"), "the loop did not hold"

    def set_bikes(self, bikes):
        raw = bytearray(6 * 8)
        for i, b in enumerate(bikes):
            raw[i * 8:i * 8 + 8] = struct.pack("<BBhHBB", 1, b["pose"], b["x"], b["y"], 10, 0)
        self.put("xb_bikes", raw)

    def state(self):
        S = self.w("xb_shownS")
        hud = bytes(self.rd("xb_hudcur", 20)).decode("latin1")
        raw = self.rd("xb_bikes", 48)
        bikes = []
        for i in range(6):
            act, pose, x, y, rider, _ = struct.unpack_from("<BBhHBB", raw, i * 8)
            if act:
                bikes.append({"pose": pose, "x": x, "y": y, "rider": rider})
        return S, hud, bikes


def decode_card(card):
    """B800 as 200 rows of 320 inks: the card shows offset 0 (no start address on an MCGA)."""
    img = []
    for y in range(200):
        base = (y & 1) * 0x2000 + (y >> 1) * 80
        row = []
        for c in range(80):
            b = card[base + c]
            row += [(b >> 6) & 3, (b >> 4) & 3, (b >> 2) & 3, b & 3]
        img.append(row)
    return img


def ring_matches(card, ring, S):
    bad = 0
    for bank in (0, 0x2000):
        for i in range(8000):
            if ring[bank + ((2 * S + i) & 0x1FFF)] != card[bank + i]:
                bad += 1
    return bad


def main():
    tree = os88build.tree("VIDEO=mcga", targets=("os8088-360.img",)).apply()
    sysimg = tree.img("os8088-360.img")
    disk = os88build.at("build/excitebike360.img")
    sym = V.symbols()
    S = os88sym.linear
    os88qemu.make_test("TESTIMG=" + sysimg, "TESTAPPS=" + disk)
    m = E.Qemu()
    mo = E.Mouse()
    ref = V.exbsim.Ref()
    os.makedirs(OUT, exist_ok=True)
    try:
        Q.pace(m, 8)
        E.settle(m)
        dispcp.open_drive(m, mo, S, E.settle, "B")
        win = next(w for w in G.windows(m, S) if w.visible and w.title == "Disk")
        dispcp.open_named(m, mo, S, E.settle, win.x, win.y, "EXCBIKE.O88")
        win = next(w for w in G.windows(m, S) if w.visible and w.title == "Excitebike")
        raw = m.read(S("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        base = struct.unpack_from("<H", raw, win.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        E.settle(m)
        g = Guest(m, base, sym)

        # 1  the front end plays on an MCGA
        assert Q.acted(m, lambda: g.b("xb_frontplay") == 1 or g.w("xb_artseg") != 0, secs=20,
                       what="the splash")
        assert g.b("xb_fskind") == VID_MCGA, ("the display is not an MCGA", g.b("xb_fskind"))
        assert g.b("xb_frontplay") == 1, "an MCGA does not play: the refusal is back"

        # 2  Enter: the raw race loop (the harness's, no menus) in the MCGA arm
        g.put("xb_noflow", 1)
        Q.key(m, "ret", secs=0.3)
        assert Q.acted(m, lambda: g.b("xb_fs") == 1 and g.w("xb_frames") > 3, secs=60,
                       what="the race loop"), "did not enter the bracket"
        assert g.b("xb_error") == 0, "the bracket reported an error %d" % g.b("xb_error")
        assert (g.b("xb_cga"), g.b("xb_mcga"), g.b("xb_herc")) == (1, 1, 0), "the MCGA arm was not taken"
        assert m.read(0x449, 1)[0] == 4, "BIOS mode %d, not 4" % m.read(0x449, 1)[0]

        # park the loop, then drive it: two bikes, a jump into the course, a scrolling run
        g.put("xb_tpause", 1)                            # hold at the end of the frame in flight
        ok = Q.acted(m, g.held, secs=30, what="a held frame")
        assert ok, "no held frame: tpause=%d tframes=%d frames=%d xc_to=%d" % (
            g.b("xb_tpause"), g.w("xb_tframes"), g.w("xb_frames"), g.b("xc_to"))
        g.put("xb_simon", 0)
        g.set_bikes([{"pose": 0, "x": 88, "y": 100}, {"pose": 3, "x": 200, "y": 140}])
        g.put("xb_tcol", 120, 2)
        g.put("xb_tset", 1)
        g.put("xb_tspeed", 0x0366, 2)                     # the scripted scroll speed (const.inc XB_TSPEED)
        g.go(240)                                        # a jump, then a scroll over it (QEMU frames are ~1/8 of a sub-tick: the sim steps in sub-ticks)
        cids = ref.course_cids(0)

        def check(what, keep):
            for _ in range(8):                           # a frame whose retrace never came commits nothing
                if g.b("xc_to") == 0:
                    break
                g.go(1)
            Sx, hud, bikes = g.state()
            card = m.read(0xB8000, 0x4000)
            ring = m.read(struct.unpack("<H", g.rd("xm_rseg", 2))[0] << 4, 0x4000)
            assert any(card), "the card is blank"
            bad = ring_matches(card, ring, Sx)
            assert bad == 0, "%s: the present copied the wrong window (%d bytes differ, S=%d)" % (what, bad, Sx)
            got = decode_card(card)
            exp = ref.frame(cids, Sx, bikes, hud.strip("\xff"), cga=True)
            V.diff_report(got, exp, "%s (S=%d)" % (what, Sx), keep)
            rgb = X.CGA_RGB_HIGH
            M.write_png_rgb(os.path.join(OUT, keep + ".png"), 320, 200,
                            bytes(c for row in got for v in row for c in rgb[v]))
            return Sx, bikes

        # 3  a scrolled frame: the whole-window present
        S3, bikes3 = check("a scrolled frame", "mcga-scrolled")
        assert S3 > 120 and len(bikes3) == 2, (S3, bikes3, [(n, g.w(n)) for n in (
            "xb_period", "xb_Smax", "xb_steps", "xb_frames", "xb_tspeed", "xb_simon", "xb_pos")])
        g.go(480)
        S4, _ = check("a longer scroll", "mcga-scrolled2")
        assert S4 > S3, "the window did not scroll (%d -> %d)" % (S3, S4)

        # 4  sprites move, the window does not: the boxes-only present
        g.put("xb_tspeed", 0, 2)
        g.go(4)
        g.set_bikes([{"pose": 2, "x": 120, "y": 110}, {"pose": 1, "x": 60, "y": 150}])
        g.go(3)
        S5, bikes5 = check("sprites moved, no scroll", "mcga-sprites")
        assert S5 == g.w("xb_shownS") and len(bikes5) == 2

        # 5  no 6845 start address: R12/R13 still read 0 after hundreds of scrolling frames.  QEMU's
        # VGA has a CRTC to read; the CGA arm would have left the shown column there.
        import re
        for r in (12, 13):
            m.hmp("o /b 0x3d4 %d" % r)
            v = m.hmp("i /b 0x3d5")
            n = int(re.findall(r"0x[0-9a-fA-F]+", v)[-1], 16)
            assert n == 0, "CRTC R%d = %d: the start address was written (%r)" % (r, n, v)

        # 6  Esc leaves; the 640x480 mono desktop comes back
        Q.key(m, "esc", secs=0.3)
        assert Q.acted(m, lambda: g.b("xb_fs") == 0, secs=30, what="the bracket to close"), "still in the bracket"
        E.settle(m)
        assert m.read(0x449, 1)[0] == 0x11, "the desktop mode was not restored (%d)" % m.read(0x449, 1)[0]
        path = os.path.join(os88qemu.RUNDIR, "after.ppm")
        m.hmp('screendump "%s"' % path)
        w, h, px = V.read_ppm(path)
        M.write_png_rgb(os.path.join(OUT, "mcga-desktop.png"), w, h, bytes(px))
        assert (w, h) == (640, 480), ("the desktop is not 640x480", w, h)
        print("excitebike_mcga: PASS")
    finally:
        Q.kill()


if __name__ == "__main__":
    main()
