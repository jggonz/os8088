#!/usr/bin/env python3
"""The Browser's pictures survive a covering window and a drag (SPEC.md
71.11.1), on a plain VGA and on the 1024x768x16 VESA desktop.

    make build/vgabr.img build/vesabr.img build/brtest360.img
    python3 tests/brcover.py [--leg vga|noplane|16] [--b B.IMG] [--png DIR]

QEMU with ETHER.DRV and an NE2000 (QEMU by name: the NIC, CLAUDE.md's list
entry 5). The row serves a page with four 160x96 256-colour GIFs itself, the
Browser opens from \\AUTOSTRT and fetches it, and then:

  S0  the page settled: N0 COLOURED pixels (neither black nor white) inside
      the Browser's content - the pictures, which are the only colour there;
  S1  the A: Disk window opened over the pictures and dragged off them: the
      exposed part comes back, and S1 holds at least 97% of N0;
  S2  the Browser itself dragged by its title: again at least 97% of N0.

Before 71.11.1 the window was born WF_1BPP and every cache the kernel took of
it - the raise cache under its promise, and the drag cache, which every
window takes - was one plane: the exposed pictures came back black and white
(blank at depth), and a dragged Browser had none at all. Broken on purpose
(measured): the WFB_1BPP re-statement taken out of br_promise - S1 and S2
fall to a fraction of N0 on both legs (the row's registry text has the
numbers). gfx_blitp's region walk, which the defect was first reported
against, is tests/blitpwalk.py's.

  NP  (the `noplane` leg, SPEC.md 71.34.18) the same page on a NOPLANE=1
      kernel built into a private tree, where gfx_blitp refuses EVERY
      slice - as it does across a seam or on a 1bpp display, which a
      one-display QEMU cannot reach otherwise. The page below the location
      bar must equal the vga leg's S0 pixel for pixel: the slices went up
      through the Browser's packed fallback (its transpose, then
      OSAPI_GFX_BLIT4). Broken on purpose (measured): the fallback taken
      out, 116 coloured pixels for 56,442 (S0 fails); planes 1 and 2
      swapped in the transpose, 7,764 of 159,264 pixels differ.
"""
import argparse
import http.server
import os
import socketserver
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ethernet as E                                    # noqa: E402
import os88build                                        # noqa: E402
import os88geom                                         # noqa: E402
import os88qemu                                         # noqa: E402
import os88sym                                          # noqa: E402
import pixcorpus                                        # noqa: E402
import shot                                             # noqa: E402

S = os88sym.linear
PORT = 8197                     # its own, LEASED (slirp cannot remap it)
IMG = {"vga": "build/vgabr.img", "16": "build/vesabr.img"}
W, H = 160, 96


def page():
    body = [b"<html><head><title>Pics</title></head><body bgcolor=#ffffff>",
            b"<p>Top line of the page.</p>"]
    for i in range(2):
        body.append(b'<p><img src="/DEPTH.GIF" width=160 height=96> and '
                    b'<img src="/DEPTH.GIF" width=160 height=96></p>'
                    b'<p>row %d text</p>' % i)
    body.append(b"</body></html>")
    return b"".join(body)


def gif():
    pal = [((i * 7 + 13) & 255, (i * 3 + (i >> 2) * 17) & 255,
            (255 - i) & 255) for i in range(256)]
    rows = [[(x + y * 3) & 255 for x in range(W)] for y in range(H)]
    return pixcorpus.gif(W, H, rows, gpal=pal)


def serve(pg, gf):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            d, t = ((gf, "image/gif") if self.path.endswith(".GIF")
                    else (pg, "text/html"))
            self.send_response(200)
            self.send_header("Content-Type", t)
            self.send_header("Content-Length", str(len(d)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(d)

        def log_message(self, *a):
            pass
    os88qemu.lease_port(PORT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


PAGE = {}                       # leg -> S0's page rows, for the noplane leg


def noplane():
    """NP (SPEC.md 71.34.18): the same page on a NOPLANE=1 kernel, where
    OSAPI_GFX_BLITP refuses EVERY slice - the refusal a seam or a 1bpp
    display makes, on the one display QEMU has. Each slice goes up through
    the Browser's packed fallback (OSAPI_GFX_BLIT4 off its transpose), and
    the page must be the plain VGA leg's PIXEL FOR PIXEL: a plane or a
    nibble transposed wrong is a different colour, and a refusal with no
    fallback is four empty boxes."""
    ref, got = PAGE.get("vga"), PAGE.get("noplane")
    if not ref or not got or len(ref) != len(got):
        return ["NP: no vga page to compare with (%s rows against %s)"
                % (ref and len(ref), got and len(got))]
    bad = sum(1 for r0, r1 in zip(ref, got) for i in range(0, len(r0), 3)
              if r0[i:i + 3] != r1[i:i + 3])
    print("brcover noplane: NP %d of %d page pixels differ from the vga "
          "leg's" % (bad, sum(len(r) // 3 for r in ref)))
    if bad:
        return ["NP: every BLITP refused, the page differs from the planar "
                "one in %d pixels - the packed fallback is wrong or absent"
                % bad]
    return []


def one(leg, bimg, png):
    fails = []
    img = IMG.get(leg)
    if leg == "noplane":
        knob = os88build.tree("NOPLANE=1", targets=("vgabr.img",)).apply()
        img = knob.img("vgabr.img")
    os88qemu.make_test("ETHER=1", "TESTIMG=" + img, "TESTAPPS=" + bimg)
    m = E.Qemu()
    try:
        if not os88qemu.kernel_up(m, S, secs=120):
            return ["the desktop never came up"]
        os88qemu.pace(m, 25.0)                  # ETHER.DRV + DHCP
        E.type_url("10.0.2.2:%d/eth.htm" % PORT)
        os88qemu.pace(m, 1.0)
        subprocess.run(["python3", "tools/qmp.py", E.SOCK, "sendkey ret"],
                       check=True, capture_output=True)
        os88qemu.pace(m, 60.0)                  # the page and four GIFs
        sw, sh = [640, 480] if leg == "vga" else [1024, 768]

        def mouse(*a):
            subprocess.run(["python3", "tools/mouse.py", "--screen",
                            "%dx%d" % (sw, sh), E.SOCK] + list(a),
                           check=True, capture_output=True)

        def drag(x0, y0, x1, y1):
            mouse("to", str(x0), str(y0))
            mouse("down")
            mouse("to", str((x0 + x1) // 2), str((y0 + y1) // 2))
            mouse("to", str(x1), str(y1))
            mouse("up")
            os88qemu.pace(m, 3.0)

        def rect(slot):
            x, y, w, h = os88geom.win_rect(m, slot, S)
            return x, y, x + w, y + h

        def coloured(name, br):
            mouse("to", str(sw - 20), str(sh - 40))
            os88qemu.pace(m, 1.0)
            ppm = os.path.join(os88qemu.RUNDIR, "brcover.ppm")
            subprocess.run([sys.executable, "tools/qmp.py", E.SOCK,
                            'screendump "%s"' % ppm], check=True,
                           capture_output=True)
            w, h, pix = shot.read_ppm(ppm)
            os.unlink(ppm)
            if png:
                shot.png(os.path.join(png, "brcover-%s-%s.png" % (leg, name)),
                         w, h, pix)
            if name == "s0":            # the page below the location bar
                PAGE[leg] = [bytes(pix[(y * w + br[0] + 4) * 3:
                                       (y * w + br[2] - 20) * 3])
                             for y in range(br[1] + 52, br[3] - 4)]
            n = 0
            for y in range(br[1] + 24, br[3] - 4):
                for x in range(br[0] + 4, br[2] - 20):
                    i = (y * w + x) * 3
                    c = (pix[i], pix[i + 1], pix[i + 2])
                    if c != (0, 0, 0) and c != (255, 255, 255):
                        n += 1
            return n

        z = os88geom.zorder(m, S)
        if not z:
            return ["the Browser did not open"]
        brs = z[-1]
        n0 = coloured("s0", rect(brs))
        print("brcover %s: S0 %d coloured pixels in the Browser" % (leg, n0))
        if n0 < 4 * W * H // 2:
            return ["S0: only %d coloured pixels - the page's pictures "
                    "did not draw in colour" % n0]
        if leg == "noplane":
            return noplane()
        mouse("to", str(sw - 49), "45")         # the A: disk
        subprocess.run(["python3", "tools/qmp.py", E.SOCK, "mouse_button 1",
                        "sleep 0.08", "mouse_button 0", "sleep 0.12",
                        "mouse_button 1", "sleep 0.08", "mouse_button 0"],
                       check=True, capture_output=True)
        os88qemu.pace(m, 3.0)
        z = os88geom.zorder(m, S)
        if z[-1] == brs:
            return ["no Disk window opened"]
        d = rect(z[-1])
        drag(d[0] + 60, d[1] + 6, d[0] + 60 + sw // 2, d[1] + 6 + sh // 2)
        n1 = coloured("s1", rect(brs))
        print("brcover %s: S1 (a window moved off) %d" % (leg, n1))
        if n1 < n0 * 97 // 100:
            fails.append("a window moved off the pictures: %d coloured "
                         "pixels of %d - the exposure came back from a "
                         "one-plane cache" % (n1, n0))
        b = rect(brs)
        drag(b[0] + 150, b[1] + 6, b[0] + 190, b[1] + 36)
        n2 = coloured("s2", rect(brs))
        print("brcover %s: S2 (the Browser dragged) %d" % (leg, n2))
        if n2 < n0 * 97 // 100:
            fails.append("the Browser dragged: %d coloured pixels of %d - "
                         "the drag cache was one plane" % (n2, n0))
    finally:
        m.quit()
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", choices=("vga", "noplane", "16"),
                    action="append")
    ap.add_argument("--b", default="build/brtest360.img",
                    help="the B: disk carrying BROWSER.O88")
    ap.add_argument("--png", help="a directory for the screenshots")
    a = ap.parse_args(argv)
    os.chdir(ROOT)
    srv = serve(page(), gif())
    bad = []
    try:
        legs = a.leg or ["vga", "noplane", "16"]
        if "noplane" in legs and "vga" not in legs:
            legs.insert(legs.index("noplane"), "vga")   # its reference
        for leg in legs:
            if leg != "noplane":
                os88build.plain().apply()
            bad += ["%s: %s" % (leg, f) for f in one(leg, a.b, a.png)]
    finally:
        srv.shutdown()
    if bad:
        print("brcover: FAIL")
        for b in bad:
            print("  " + b)
        return 1
    print("brcover: ok - the pictures survive a cover and a drag")
    return 0


if __name__ == "__main__":
    sys.exit(main())
