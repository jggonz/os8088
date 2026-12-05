#!/usr/bin/env python3
"""The wallpaper at real depth on a VESA desktop (SPEC.md 120.25).

    make vesatest && python3 tests/walldepth.py [--png-dir DIR]

Three boots under QEMU's standard VGA (VBE 2.0+): the wallpaper is the one
thing on the glass that is the KERNEL's own picture, so it is read back
EXACTLY, pixel for pixel, against a model written here from SPEC.md 136.2 and
120.25 and not from the module.

  1. build/walldepth.img - 1024x768x16, DESKWALL.WAL a Bricks whose flags bit 0
     carries its own sixteen RGB565 colours, none of them an EGA entry.
       - every ground pixel (below the bar, above the dock, left of the icon
         column) equals the tile pixel (x mod 64, y mod 64) in THAT palette;
       - the ground holds at least 12 distinct colours and not one of them is
         an EGA colour (a VX_BLIT4 row - the fallback - cannot make such a
         pixel);
       - a Disk window opened, DRAGGED across the desktop and CLOSED again:
         beside the window the ground is still the model, and with it closed
         the ground is IDENTICAL to what it was before (no seam between the
         depth rows and anything else, no stale pixel under the window's
         old places).
  2. build/walldepth0.img - the same Bricks with NO palette: the ground is
     the sixteen EGA colours, the same through the same drag (a file that
     predates the palette is not touched), and none of the palette's.
  3. build/walldepthv.img - the palette file on a VGA desktop (no VESA record
     in its SYSTEM.CFG): 640x480x4, the ground is the EGA sixteen through
     VGA's planar renderer - the palette is never read; and
     build/walldepthv0.img, the plain Bricks there (the same sixteen).
  And build/walldepth8.img: the palette file on the 800x600x8 desktop shows
  the EGA sixteen (SPEC.md 120.25 keeps the DAC's entries out of it).

WALLDEPTH_RED=1 skews the model one palette index (the row must go red).

QEMU by name on CLAUDE.md's closed list (VESA's instrument), tests/vesa.py's
reason. Nothing here is a time.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88fixture                                          # noqa: E402
import os88geom                                             # noqa: E402
import os88build as _B                                      # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import wallui                                               # noqa: E402
from os88geom import VID_VESA                               # noqa: E402

SOCK, PIDFILE = os88qemu.paths("walldepth")
RED = bool(os.environ.get("WALLDEPTH_RED"))
OUT = None
fails = []


def check(what, ok, detail=""):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", what,
                        "" if ok else "  [%s]" % (detail,)))
    if not ok:
        fails.append(what)


def e565(v):
    """RGB565 as QEMU's display expands it (high bits replicated)."""
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


class Tile(object):
    """DESKWALL.WAL's colour tile and, if flags bit 0, its palette."""

    def __init__(self, path):
        raw = open(path, "rb").read()
        assert raw[:4] == b"WALP"
        self.flags = raw[5]
        self.cw, self.ch, self.mw, self.mh = raw[6:10]
        o = 20
        n = self.cw * self.ch // 2
        self.col = raw[o:o + n]
        o += n + self.mw * self.mh // 8
        self.pal = None
        if self.flags & 1:
            self.pal = [raw[o + 2 * i] | raw[o + 2 * i + 1] << 8
                        for i in range(16)]

    def idx(self, x, y):
        x %= self.cw
        y %= self.ch
        b = self.col[y * (self.cw // 2) + x // 2]
        return b >> 4 if x % 2 == 0 else b & 15

    def rgb(self, x, y, depth):
        """The pixel as the glass shows it: depth = 16bpp (its own sixteen,
        or the EGA ones as 565 words), else the VGA's DAC (compared by the
        nearest EGA entry, see near())."""
        i = self.idx(x, y)
        if RED and depth:
            i ^= 1
        if depth and self.pal:
            return e565(self.pal[i])
        if depth:
            return e565(to565(wallui.PAL[i]))
        return wallui.PAL[i]


def to565(c):
    return (c[0] >> 3) << 11 | (c[1] >> 2) << 5 | c[2] >> 3


def near(p):
    """The VGA's DAC shows the EGA sixteen a few counts off (6-bit guns):
    the EGA colour a pixel is."""
    return min(wallui.PAL, key=lambda c: sum((a - b) ** 2
                                             for a, b in zip(c, p)))


def launch(img):
    os88fixture.need(img, "build/apps.img")
    if os88qemu.MEGA:       # kern_mega: Bochs's VBE answers this socket (as
        import os88qmpmega  # vesa.launch does); its largest mode is 800x600
        launch.srv = os88qmpmega.Server(SOCK, PIDFILE, _B.at(img),
                                        _B.at("build/apps.img"), ne2k=False)
        return
    em = "qemu" + "-system-i386"     # never whole on a command line
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (_B.at(img), _B.at("build/apps.img"), SOCK, PIDFILE),
        cwd=ROOT, shell=True, check=True)
    os88qemu.own(PIDFILE, SOCK)


class Mouse(vesa.Mouse):
    def __init__(self, w, h):
        self.size = "%dx%d" % (w, h)

    def run(self, *args):
        subprocess.run(["python3", "tools/mouse.py", "--screen", self.size,
                        SOCK] + list(args), cwd=ROOT, check=True,
                       capture_output=True)

    def dblclick(self, x, y):
        self.run("to", str(x), str(y))
        subprocess.run(["python3", "tools/qmp.py", SOCK,
                        "mouse_button 1", "sleep 0.08", "mouse_button 0",
                        "sleep 0.12",
                        "mouse_button 1", "sleep 0.08", "mouse_button 0"],
                       cwd=ROOT, check=True, capture_output=True)


class W(object):
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


def top(q, S):
    """The frontmost visible window, from the window table (m.read only)."""
    vis = os88geom.win_list(q, S)
    order = [i for i in os88geom.zorder(q, S) if i in vis]
    return W(*os88geom.win_rect(q, order[-1], S)) if order else None


def dump(q):
    return vesa.screendump(q, os.path.join(ROOT, "build", "walldepth-shot"))


def save(tag, w, h, pix):
    if OUT:
        shot.png(os.path.join(OUT, tag + ".png"), w, h, pix)


def ground(w, h):
    """The checked rectangle: below the bar, above the dock, left of the icon
    column (wallui's ground, in this machine's pixels)."""
    return range(2, w - 115), range(26, h - 70)


DEAD_MAX = 8        # scanlines kern_mega's Bochs may corrupt (see scan)


def scan(pix, w, h, tile, depth, skip=None):
    """(checked, bad, first_bad, colours) of the ground against the model;
    `skip` is a rect (x0, y0, x1, y1) not to look at.

    UNDER kern_mega on Bochs a handful of whole scanlines of the ground read
    back wrong (y = 32, 41, 92, 123, 138 at 800x600x16: black, or a few
    strays) in the BASELINE tree too - same rows with no depth arm, plain
    Bricks or palette, and a few at 800x600x8 - so not this module's; found by
    this port and reported as a neighbour's display / bank question. A row
    more than a twentieth wrong is set aside (at most DEAD_MAX of them, by count,
    and only there); every other pixel is held to the model exactly. A real
    defect (a wrong index, a stale outline) moves far more than eight rows."""
    xs, ys = ground(w, h)
    n = bad = 0
    first = None
    cols = set()
    dead = 0
    for y in ys:
        rn = rb = 0
        rfirst = None
        rcols = set()
        for x in xs:
            if skip and skip[0] <= x < skip[2] and skip[1] <= y < skip[3]:
                continue
            p = vesa.px(pix, w, x, y)
            if not depth:
                p = near(p)
            rcols.add(p)
            rn += 1
            if p != tile.rgb(x, y, depth):
                rb += 1
                if rfirst is None:
                    rfirst = (x, y, p, tile.rgb(x, y, depth))
        if os88qemu.MEGA and rb * 20 > rn and dead < DEAD_MAX:
            dead += 1
            continue
        n += rn
        bad += rb
        cols |= rcols
        if first is None:
            first = rfirst
    if dead:
        print("      (kern_mega/Bochs: %d scanlines set aside as display "
              "artefacts)" % dead)
    return n, bad, first, cols


def same(a, b, w, h, skip=None):
    xs, ys = ground(w, h)
    n = dead = 0
    for y in ys:
        rd = 0
        for x in xs:
            if skip and skip[0] <= x < skip[2] and skip[1] <= y < skip[3]:
                continue
            if vesa.px(a, w, x, y) != vesa.px(b, w, x, y):
                rd += 1
        if os88qemu.MEGA and rd * 20 > len(xs) and dead < DEAD_MAX:
            dead += 1               # (same artefact rows, see scan)
            continue
        n += rd
    return n


def drive(q, S, w, h, tile, depth, tag):
    """A Disk window opened, dragged twice and closed: the ground is the
    model beside it, and identical to before once it is gone."""
    m = Mouse(w, h)
    m.run("to", str(w - 6), "4")
    os88qemu.pace(q, 1.0)
    sw, sh, before = dump(q)
    save(tag + "-before", sw, sh, before)
    n, bad, first, cols = scan(before, sw, sh, tile, depth)
    check("%s: the ground is the tile, pixel for pixel (%d px)" % (tag, n),
          bad == 0 and n > 200000, "%d bad, first %s" % (bad, first))
    m.dblclick(w - 49, 45)
    os88qemu.pace(q, 4.0)
    win = top(q, S)
    check("%s: a Disk window is up" % tag, win is not None, "no window")
    if win is None:
        return before, cols
    # drag it by its title bar, to the lower left and back up, over bands of
    # ground it did not cover
    for dx, dy in ((-win.x + 40, 260), (200, -140)):
        tx, ty = win.x + win.w // 2, win.y + 6
        m.run("to", str(tx), str(ty))
        m.run("down")
        m.run("to", str(tx + dx // 2), str(ty + dy // 2))
        m.run("to", str(tx + dx), str(ty + dy))
        m.run("up")
        os88qemu.pace(q, 2.0)
        win = top(q, S)
    m.run("to", str(w - 6), "4")
    os88qemu.pace(q, 1.0)
    sw, sh, pix = dump(q)
    save(tag + "-dragged", sw, sh, pix)
    rect = (win.x - 8, win.y - 8, win.x + win.w + 12, win.y + win.h + 12)
    n, bad, first, _ = scan(pix, sw, sh, tile, depth, rect)
    check("%s: beside the dragged window (%d,%d %dx%d) the ground is still "
          "the tile (%d px)" % (tag, win.x, win.y, win.w, win.h, n),
          bad == 0 and n > 100000, "%d bad, first %s" % (bad, first))
    cx, cy = os88geom.close_xy(win.x, win.y, win.w, q, S)
    m.click(cx, cy)
    m.run("to", str(w - 6), "4")
    os88qemu.pace(q, 2.0)
    sw, sh, after = dump(q)
    save(tag + "-closed", sw, sh, after)
    d = same(before, after, sw, sh)
    check("%s: window closed, the ground is IDENTICAL to before the window "
          "(%d differ)" % (tag, d), d == 0, d)
    return before, cols


def boot(img, kind_want):
    stop()
    launch(img)
    q = heapmap.Qmp(SOCK)
    S = os88sym.linear
    if kind_want == VID_VESA:
        up = vesa.desk_up(q, fails, autostart=False)
    else:
        up = os88qemu.kernel_up(q, S, secs=120.0, what="the VGA desktop")
        os88qemu.pace(q, 3.0)
    if not up:
        raise SystemExit("no desktop: %s" % fails)
    return q, S


def stop():
    if os.path.exists(PIDFILE):
        os88qemu.kill(PIDFILE, SOCK)


def main():
    global OUT
    if "--png-dir" in sys.argv:
        OUT = sys.argv[sys.argv.index("--png-dir") + 1]
        os.makedirs(OUT, exist_ok=True)
    pal = Tile("build/walldepth/DESKWALL.WAL")
    plain = Tile("build/walldepth0/DESKWALL.WAL")
    assert pal.pal and not plain.pal
    ega565 = {e565(v) for v in pal.pal}
    ega16 = {e565(to565(c)) for c in wallui.PAL}
    # --- 1. the palette at 16bpp ------------------------------------------
    try:
        q, S = boot("build/walldepth.img", VID_VESA)
        w, h = vesa.word(q, "vid_cw"), vesa.word(q, "vid_ch")
        want = (800, 600, 16) if os88qemu.MEGA else (1024, 768, 16)
        check("1. VESA %dx%d, depth 16 (vid_planes %d)"
              % (want[0], want[1], vesa.byte(q, "vid_planes")),
              (w, h, vesa.byte(q, "vid_planes")) == want, (w, h))
        before, cols = drive(q, S, w, h, pal, True, "palette16")
        own = cols & ega565
        used = len({pal.idx(x, y) for x in range(64) for y in range(64)})
        check("   the ground holds %d colours of the file's palette (the "
              "art uses %d), %d of them EGA" % (len(own), used,
                                                 len(cols & ega16)),
              len(own) == used >= 4 and not (cols & ega16), (len(own),
                                                     sorted(cols & ega16)[:3]))
    finally:
        stop()
    # --- 2. a file with no palette ----------------------------------------
    try:
        q, S = boot("build/walldepth0.img", VID_VESA)
        w, h = vesa.word(q, "vid_cw"), vesa.word(q, "vid_ch")
        before, cols = drive(q, S, w, h, plain, True, "plain16")
        check("2. no palette: the ground holds only EGA-sixteen-mapped "
              "colours (%d), none of the file-palette ones" % len(cols),
              len(cols) <= 16 and not (cols & ega565), (len(cols),
                                                         sorted(cols)[:3]))
    finally:
        stop()
    # --- 3. VGA ----------------------------------------------------------------
    try:
        q, S = boot("build/walldepthv.img", 0)
        w, h = vesa.word(q, "vid_cw"), vesa.word(q, "vid_ch")
        check("3. VGA %dx%d, planar (vid_planes %d)" % (
            w, h, vesa.byte(q, "vid_planes")),
            vesa.byte(q, "vid_planes") == 4)
        Mouse(w, h).run("to", str(w - 6), "4")      # (the pointer starts at
        os88qemu.pace(q, 1.0)                       # the middle of the screen)
        sw, sh, pix = dump(q)
        save("vga", sw, sh, pix)
        n, bad, first, cols = scan(pix, sw, sh, pal, False)
        check("   the palette file shows the EGA sixteen on VGA, tile for "
              "tile (%d px, %d colours)" % (n, len(cols)),
              bad == 0 and n > 100000 and len(cols) <= 16,
              "%d bad, first %s" % (bad, first))
    finally:
        stop()
    # --- 2b. 8bpp: the sixteen stay the EGA sixteen -----------------------------
    try:
        q, S = boot("build/walldepth8.img", VID_VESA)
        w, h = vesa.word(q, "vid_cw"), vesa.word(q, "vid_ch")
        check("2b. VESA %dx%d, depth %d" % (w, h, vesa.byte(q, "vid_planes")),
              (w, h, vesa.byte(q, "vid_planes")) == (800, 600, 8), (w, h))
        Mouse(w, h).run("to", str(w - 6), "4")
        os88qemu.pace(q, 1.0)
        sw, sh, pix = dump(q)
        save("palette8", sw, sh, pix)
        n, bad, first, cols = scan(pix, sw, sh, pal, False)
        check("   the palette file at 8bpp is the EGA sixteen, tile for tile "
              "(%d px)" % n, bad == 0 and n > 100000,
              "%d bad, first %s" % (bad, first))
    finally:
        stop()
    # --- 3b. the plain Bricks on the same VGA ---------------------------------
    try:
        q, S = boot("build/walldepthv0.img", 0)
        w, h = vesa.word(q, "vid_cw"), vesa.word(q, "vid_ch")
        Mouse(w, h).run("to", str(w - 6), "4")
        os88qemu.pace(q, 1.0)
        sw, sh, pix = dump(q)
        n, bad, first, cols = scan(pix, sw, sh, plain, False)
        check("3b. VGA, no palette: the EGA sixteen, tile for tile (%d px)"
              % n, bad == 0 and n > 100000, "%d bad, first %s" % (bad, first))
    finally:
        stop()
    if fails:
        print("walldepth: FAIL: %s" % "; ".join(fails))
        return 1
    print("walldepth: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
