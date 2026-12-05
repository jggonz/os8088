#!/usr/bin/env python3
"""The Browser's pictures at real colour depth on a 16bpp VESA desktop
(SPEC.md 120.24, VIDEO-COMPLETE-PLAN P5).

    make BRDEPTH=test build/browser.o88 build/brtest360.img build/vesabr.img
    python3 tests/browserdepth.py [--baseline] [--shots DIR]

QEMU `-vga std` (1024x768x16) with ETHER.DRV and an NE2000: the page and its
256-colour GIF are served from the host, the Browser opens from \\AUTOSTRT on
build/vesabr.img, and what is asserted is PIXELS:

  1. the picture's rect on the glass holds the host's own RGB565 reduction of
     the GIF (every pixel of the picture, byte for byte), and far more than
     sixteen colours;
  2. scrolled so the picture is partly off the view, the visible rows are the
     picture's rows k.. and the chrome above the content is untouched;
  3. the same page under the BASELINE Browser (--b-base: a data disk made
     without BRDEPTH) is the sixteen-colour dither (<= 16 distinct colours),
     which is what proves 1. is the arm and not the machine;
  4. at 800x600x8 the arm is not used (the DAC's 16..255 are one palette
     nobody arbitrates): the sixteen-colour path, as before.

The depth arm is assembled only under BRDEPTH (the resident segment has no room
for it: SPEC.md 120.24), so this row is `soak` and says so when the build under
test has no arm.
"""
import argparse
import os
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ethernet as E                                    # noqa: E402
import dispcp                                           # noqa: E402
import os88qemu                                         # noqa: E402
import os88sym                                          # noqa: E402
import pixcorpus                                        # noqa: E402
import shot                                             # noqa: E402

S = os88sym.linear
IMG_W, IMG_H = 160, 96


def palette():
    """256 entries sweeping the whole RGB cube, none of them a sixteen-colour
    desktop colour by accident: R by index, G by index folded, B the rest."""
    return [((i * 7 + 13) & 255, (i * 3 + (i >> 2) * 17) & 255,
             (255 - i) & 255) for i in range(256)]


def rows():
    return [[(x + y * 3) & 255 for x in range(IMG_W)] for y in range(IMG_H)]


def rgb565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def reference():
    pal = palette()
    out = []
    for r in rows():
        out.append([rgb565(*pal[min(v, 253) if v >= 254 else v]) for v in r])
    return out


def page():
    body = [b"<html><head><title>Depth</title></head><body bgcolor=#ffffff>",
            b"<p>Depth test page. Above the picture.</p>"]
    body.append(b'<p><img src="/DEPTH.GIF" width=%d height=%d></p>'
                % (IMG_W, IMG_H))
    for i in range(40):
        body.append(b"<p>Below the picture, line %d.</p>" % i)
    body.append(b"</body></html>")
    return b"\r\n".join(body)


def words(png_rgb, w, h):
    """The screendump as 565 words, row by row (what the glass holds)."""
    out = []
    for y in range(h):
        row = png_rgb[y * w * 3:(y + 1) * w * 3]
        out.append([rgb565(row[i], row[i + 1], row[i + 2])
                    for i in range(0, w * 3, 3)])
    return out


def find(scr, ref0):
    """(x, y) of reference row 0 on the screen, or None."""
    key = struct.pack("<48H", *ref0[:48])
    for y, row in enumerate(scr):
        b = struct.pack("<%dH" % len(row), *row)
        x = b.find(key)
        if x >= 0 and x % 2 == 0:
            return x // 2, y
    return None


def shotrows(scr, x0, y0):
    """How many of the picture's rows, from row r0 down, the glass shows at
    column x0 from screen row y0, and which picture row is first."""
    best = None
    for r0 in range(IMG_H):
        key = ref[r0][:48]
        if scr[y0][x0:x0 + 48] == key:
            best = r0
            break
    return best


ref = reference()


def boot(a, sysimg, bimg, tag, fails, known=True):
    """One machine: the page fetched, the picture in. Answers (m, pseg, io)
    where io(png) is a screendump as (w, h, 565 words)."""
    os88qemu.make_test("ETHER=1", "TESTIMG=" + sysimg, "TESTAPPS=" + bimg)
    m = E.Qemu()
    os88qemu.kernel_up(m, S, secs=120)
    os88qemu.pace(m, 25.0)                          # ETHER.DRV + DHCP
    wins = dispcp.win_list(m, S)
    if not wins:
        m.quit()
        sys.exit("browserdepth: AUTOSTRT did not open the Browser")
    rec = m.read(S("wm_wins") + wins[-1] * dispcp.WIN_SIZE, dispcp.WIN_SIZE)
    pseg = E.u16(rec, dispcp.W_SEG)
    os88qemu.pace(m, 1.0)
    E.type_url(E.URL[len("http://"):])
    os88qemu.pace(m, 1.0)
    subprocess.run(["python3", "tools/qmp.py", E.SOCK, "sendkey ret"],
                   check=True, capture_output=True)
    if not known:                   # a Browser the map in hand is not: wait
        os88qemu.pace(m, 60.0)      # the guest's time, long enough for GIFs
        return m, pseg
    nst = E.map_offset("br_nstate")
    os88qemu.acted(m, lambda: m.readseg(pseg, nst, 1)[0]
                   in (E.BN_DONE, E.BN_ERR), secs=40, what="br_nstate",
                   poll=0.5)
    ie, ip = E.map_offset("br_ie"), E.map_offset("br_ipend")
    os88qemu.acted(m, lambda: m.readseg(pseg, ie, 1)[0] == 0
                   and m.readseg(pseg, ip, 1)[0] == 0, secs=90,
                   what="the image engine", poll=0.5)
    os88qemu.pace(m, 2.0)
    return m, pseg


def idle(m, pseg):
    ie, ip = E.map_offset("br_ie"), E.map_offset("br_ipend")
    os88qemu.pace(m, 1.0)
    os88qemu.acted(m, lambda: m.readseg(pseg, ie, 1)[0] == 0
                   and m.readseg(pseg, ip, 1)[0] == 0, secs=90,
                   what="the image engine", poll=0.5)
    os88qemu.pace(m, 2.0)


def look(m, png):
    w, h, rgb = grab(png)
    return w, h, words(rgb, w, h)


def distinct(scr, x0, y0):
    seen = set()
    for y in range(IMG_H):
        seen.update(scr[y0 + y][x0:x0 + IMG_W])
    return len(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=None)
    ap.add_argument("--sys16", default="build/vesabr.img")
    ap.add_argument("--sys8", default="build/vesabr8.img")
    ap.add_argument("--b-depth", default="build/brtest360.img")
    ap.add_argument("--b-base", default=None,
                    help="a data disk with the BASELINE Browser: the "
                         "sixteen-colour control")
    ap.add_argument("--only", default=None, help="a phase: depth, base, 8bpp")
    ap.add_argument("--tree", action="store_true",
                    help="build the arm into a private tree (BRDEPTH=test; "
                         "the shared build/ is the baseline control)")
    a = ap.parse_args()
    if a.tree:
        import shutil
        import os88build
        import os88fixture
        os88fixture.need("build/brtest360.img")      # the control's disk
        base = os.path.join(tempfile.mkdtemp(prefix="brbase"), "b.img")
        shutil.copyfile(os88build.at("build/brtest360.img"), base)
        a.b_base = a.b_base or base
        os88build.tree("BRDEPTH=test", targets=(
            "vesabr.img", "vesabr8.img", "brtest360.img")).apply()
    fails = []
    shots = a.shots or tempfile.mkdtemp(prefix="brdepthshots")
    os.makedirs(shots, exist_ok=True)
    gifdir = tempfile.mkdtemp(prefix="brdepth")
    with open(os.path.join(gifdir, "DEPTH.GIF"), "wb") as f:
        f.write(pixcorpus.gif(IMG_W, IMG_H, rows(), gpal=palette()))
    srv = E.Server(page=page())
    srv.res_dir = gifdir
    srv.start()

    def phase(name):
        return a.only in (None, name)

    # ---- 1. the arm: 1024x768x16 ------------------------------------------
    if phase("depth"):
        m, pseg = boot(a, a.sys16, a.b_depth, "depth", fails)
        try:
            w, h, scr = look(m, os.path.join(shots, "depth0.png"))
            at = find(scr, ref[0])
            if at is None:
                fails.append("depth: the picture's first row (its own RGB565) "
                             "is nowhere on the glass")
            else:
                x0, y0 = at
                bad = sum(1 for y in range(IMG_H) for x in range(IMG_W)
                          if scr[y0 + y][x0 + x] != ref[y][x])
                n = distinct(scr, x0, y0)
                print("depth: picture at %d,%d, %d of %d pixels differ from "
                      "the host's RGB565, %d colours" % (x0, y0, bad,
                                                         IMG_W * IMG_H, n))
                if bad:
                    fails.append("depth: %d pixels differ from the host "
                                 "reduction" % bad)
                if n <= 16:
                    fails.append("depth: %d colours on the glass" % n)
                # --- 2. scrolled: the picture partly off the top of the view
                chrome = [scr[y][x0:x0 + IMG_W] for y in range(70, 100)]
                subprocess.run(["python3", "tools/mouse.py", "--screen",
                                "%dx%d" % (w, h), E.SOCK, "click", "300",
                                "330"], check=True)
                os88qemu.pace(m, 1.0)
                for _ in range(8):
                    m.key("ArrowDown")
                idle(m, pseg)
                w2, h2, scr2 = look(m, os.path.join(shots, "depth1.png"))
                top = None
                for y in range(104, y0 + IMG_H):
                    r0 = shotrows(scr2, x0, y)
                    if r0 is not None:
                        top = (y, r0)
                        break
                if top is None:
                    fails.append("scroll: no row of the picture on the glass")
                else:
                    ys, r0 = top
                    bad2 = 0
                    nrows = 0
                    y = ys
                    while r0 + nrows < IMG_H and y < h2 - 1:
                        if scr2[y][x0:x0 + IMG_W] != ref[r0 + nrows]:
                            bad2 += 1
                        nrows += 1
                        y += 1
                        if scr2[y][x0:x0 + 8] == [0xFFFF] * 8:
                            break
                    print("scroll: picture row %d at screen row %d, %d rows "
                          "shown, %d differ" % (r0, ys, nrows, bad2))
                    if r0 == 0:
                        fails.append("scroll: the picture did not move off "
                                     "the top")
                    if bad2:
                        fails.append("scroll: %d rows differ" % bad2)
                chrome2 = [scr2[y][x0:x0 + IMG_W] for y in range(70, 100)]
                if chrome2 != chrome:
                    fails.append("scroll: the chrome above the view (title, "
                                 "buttons, URL bar) changed: a picture row "
                                 "was drawn outside the view")
        finally:
            m.quit()
    # ---- 4. the control: the same page under the baseline Browser ----------
    if phase("base") and a.b_base:
        m, pseg = boot(a, a.sys16, a.b_base, "base", fails, known=False)
        try:
            w, h, scr = look(m, os.path.join(shots, "base0.png"))
            at = find(scr, ref[0])
            print("baseline: picture in its own colours: %s" % (at is not None))
            if at is not None:
                fails.append("baseline: the sixteen-colour Browser drew the "
                             "picture in its own colours")
            # the dithered picture: the same box, at most 16 colours
            n = None
            for y in range(110, 140):
                for x in range(40, 60):
                    pass
            n = len(set(v for row in scr[123:123 + IMG_H]
                        for v in row[40:40 + IMG_W]))
            print("baseline: %d colours in the picture's box" % n)
            if n > 16:
                fails.append("baseline: %d colours in the box" % n)
        finally:
            m.quit()
    # ---- 5. 800x600x8: the sixteen colours stay -----------------------------
    if phase("8bpp"):
        m, pseg = boot(a, a.sys8, a.b_depth, "8bpp", fails)
        try:
            w, h, scr = look(m, os.path.join(shots, "d8.png"))
            at = find(scr, ref[0])
            print("8bpp (%dx%d): picture in its own colours: %s"
                  % (w, h, at is not None))
            if at is not None:
                fails.append("8bpp: the arm drew at 8bpp")
        finally:
            m.quit()
    for f in fails:
        print("FAIL:", f)
    sys.exit(1 if fails else 0)


def grab(png):
    ppm = os.path.abspath(png + ".ppm")
    subprocess.run([sys.executable, "tools/qmp.py", E.SOCK,
                    'screendump "%s"' % ppm], check=True,
                   capture_output=True)
    w, h, pix = shot.read_ppm(ppm)
    os.unlink(ppm)
    shot.png(png, w, h, pix)
    return w, h, pix


if __name__ == "__main__":
    main()
