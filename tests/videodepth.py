#!/usr/bin/env python3
"""The Video player's Preview at real colour depth on a VESA desktop (SPEC.md
120.23).

    make vesatest && python3 tests/videodepth.py [--png DIR] [--leg 16|8]

A 256-colour file's Preview is its luma dithered to ONE BIT (98.4.4) on every
desktop, because the desktop is sixteen colours. On a 1024x768x16 VESA desktop
(`OSAPI_WM_DISPLAY` DL = VID_VESA, DH = 16) the poster is the canvas's palette
INDEXES instead, a byte a pixel, and every paint puts each row up through the
palette's RGB565 words with `OSAPI_GFX_BLITD`, the window's clip walked.

ONE CLIP, made here: a Mode X canvas (160 x 240, 256 colours at least nine
apart in some 6-bit gun, so the glass's colour names its index back), boxes
moving over a ground, a key a second. build/vesavid.img (`make vesatest`) boots
with \\AUTOSTRT\\VVID.LNK naming it on B:, so the player is open on it with no
UI driven.

WHAT IT ASSERTS, once the player's instance is up and its poster is made:

  - 16bpp leg: [vp_pdeep] 1 (the poster is the indexes) and the player's own
    RGB565 table, read out of its memory, is the palette's quantisation
    entry for entry (r5 = r6 >> 1, g6, b5 = b6 >> 1);
  - the glass over the picture's rect is the poster key's canvas, every pixel
    the palette's 565 word - the picture's colours as they are, not a dither:
    the count of distinct colours on it is the canvas's, and it is more than
    sixteen;
  - a window opened OVER part of the picture (the Disk window, dragged onto
    it) is intact, and the picture's uncovered pixels still right: the clip
    was walked, the poster did not paint over it;
  - 8bpp leg (build/vesa8.img's class, 800x600x8): [vp_pdeep] 0 and the glass
    is the one-bit dither as before (98.4.4) - the shared DAC is not given to
    a window.

QEMU by name on CLAUDE.md's closed list, tests/vesa.py's reason. Broken on
purpose (vp_deepq answering "not at depth", the table's words byte-swapped, the
poster drawn through BLIT1 anyway) it FAILS.
"""
import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import shot                                                 # noqa: E402
import vesa                                                 # noqa: E402
import videomcga as vm                                      # noqa: E402
import os88geom                                             # noqa: E402
from os88geom import VID_VESA                               # noqa: E402
from cycweb import pkg_syms                                 # noqa: E402
import pxsyms                                               # noqa: E402

u16 = vm.u16
SOCK, PIDFILE = os88qemu.paths("videodepth")


def busy(rnd, W, H, nv, f, cv, base):
    """frame f: a diagonal ramp through all 256 indexes, a box moving on it -
    no flat frame, so the poster key is a picture whatever key it is (the
    ramp is the same in every frame: a record is a delta)"""
    for y in range(H):
        for x in range(W):
            cv[y * W + x] = (x * 3 + y * 5) % nv
    x0, y0 = (f * 11) % (W - 40), (f * 7) % (H - 30)
    for y in range(30):
        for x in range(40):
            cv[(y0 + y) * W + x0 + x] = (f * 13 + y // 4) % nv


def cq(c):
    """a displayed pixel as its 565 word's three fields"""
    return (c[0] >> 3, c[1] >> 2, c[2] >> 3)


def q565(r6, g6, b6):
    """a 6-bit gun triple as the player's 565 word, and as QEMU's 565 -> 888
    expansion puts it on the glass"""
    r5, g5, b5 = r6 >> 1, g6, b6 >> 1
    word = (r5 << 11) | (g5 << 5) | b5
    return word, ((r5 << 3) | (r5 >> 2), (g5 << 2) | (g5 >> 4),
                  (b5 << 3) | (b5 >> 2))


def launch(sysimg, bdisk):
    if os88qemu.MEGA:       # kern_mega on Bochs's VBE (tests/vesa.py's launch);
        # B is the scratch disk one() just built, which no row can declare
        # (win16vesa's shape) - declared, the runner refused it before boot
        # ...and the system disk by the name the row DECLARES (one() hands
        # an absolute path, which os88fixture.need does not recognise as
        # build/vesavid.img and refuses under the runner)
        vesa.launch(os.path.relpath(sysimg, ROOT), bdisk, SOCK, PIDFILE,
                    declared=False)
        return
    em = "qemu" + "-system-i386"
    os88qemu.start(
        em + " -machine pc,vmport=off -vga std"
        " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
        " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
        " -serial msmouse"
        " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
        % (sysimg, bdisk, SOCK, PIDFILE), cwd=ROOT, shell=True, check=True)
    os88qemu.own(PIDFILE, SOCK)


def instance(q, S, image):
    """the player's segment: pxsyms.instance's walk, through os88qemu.lin so
    that a kern_mega selector is read at its base"""
    for i in range(12):
        r = q.read(S("inst_tab") + i * os88geom.I_RECSZ, os88geom.I_RECSZ)
        c = u16(r, os88geom.I_SPTR)
        if (r[os88geom.I_STATE] == 1 and c and pxsyms.same_header(
                q.read(os88qemu.lin(c), 32), image)):
            return c
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", help="a directory for the screenshots")
    ap.add_argument("--leg", choices=("16", "8", "v4", "vga"), action="append")
    a = ap.parse_args(argv)
    os.chdir(ROOT)
    legs = a.leg or (["16"] if os88qemu.MEGA else ["16", "8", "v4", "vga"])
    bad = []
    if os88qemu.MEGA:   # the arm's own package: SPEC.md 20.18, 120.23.1
        syms, image = pkg_syms("apps/video/video.asm",
                               ("apps/", "build/megak/apps/"),
                               ("PKG_MEGA",))
    else:
        syms, image = pkg_syms("apps/video/video.asm", ("apps/", "build/"))
    for leg in legs:
        print("== leg %s" % leg)
        bad += one(leg, syms, image, a.png)
    if bad:
        print("videodepth: FAIL")
        for b in bad:
            print("  " + b)
        return 1
    print("videodepth: ok")
    return 0


def one(leg, syms, image, png):
    bad = []
    sysimg = {"8": "build/vesavid8.img", "vga": "build/vgavid.img"}.get(
        leg, "build/vesavid.img")
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "build")) as tmp:
        vm.scene = busy                 # (every frame, the keys too, a picture)
        if leg == "v4":
            clip, cvs, W, H, pal = vm.make_vga4(tmp)
        else:
            clip, cvs, W, H, pal = vm.make_clip(tmp, "modexs")
        bdisk = os.path.join(tmp, "b.img")
        subprocess.run([sys.executable, "tools/os88disk.py", "-o", bdisk,
                        "--size", "1440", clip, "build/megak/apps/video.o88"
                        if os88qemu.MEGA else "build/video.o88"],
                       check=True, capture_output=True)
        vesa.kill_stale()
        launch(os.path.abspath(sysimg), bdisk)
        try:
            bad += drive(leg, syms, image, cvs, W, H, pal, png)
        finally:
            os88qemu.kill(PIDFILE, SOCK)
    return bad


def drive(leg, syms, image, cvs, W, H, pal, png):
    bad = []
    S = os88sym.linear
    q = heapmap.Qmp(SOCK)
    if not os88qemu.kernel_up(q, S, secs=120.0, what="the desktop"):
        return ["the desktop never came up"]
    kind = 0 if leg == "vga" else VID_VESA
    os88qemu.acted(q, lambda: vesa.byte(q, "vid_kind") == kind, 120.0,
                   "vid_kind %d" % kind)
    if vesa.byte(q, "vid_kind") != kind:
        return ["the desktop did not come up on kind %d" % kind]
    base = [None]

    def find():
        seg = instance(q, S, image)
        if seg:
            base[0] = os88qemu.lin(seg)
        return bool(seg)
    if not os88qemu.acted(q, find, secs=60.0, what="the player's instance"):
        return ["the AUTOSTRT link opened no player"]
    b = base[0]

    def rb(n):
        return q.read(b + syms[n], 1)[0]

    def rw(n):
        return u16(q.read(b + syms[n], 2))
    if not os88qemu.acted(q, lambda: rb("vp_loaded") == 1, secs=30.0,
                          what="the header"):
        return ["the clip was not loaded"]
    os88qemu.ui_done(q, S, cap=4.0, what="the player's first paint")
    if leg == "v4":
        return bad + play_v4(q, S, rb, rw, png)
    os88qemu.acted(q, lambda: rw("vp_pseg") != 0 and rw("vp_ppx") != 0,
                   secs=30.0, what="the poster")
    os88qemu.pace(q, 2.0)
    deep = rb("vp_pdeep")
    px, py = rw("vp_px"), rw("vp_py")
    pdw, pdh = rw("vp_pdw"), rw("vp_pdh")
    print("   vp_pdeep %d, the picture at (%d,%d) %dx%d, ps %d" % (
        deep, px, py, pdw, pdh, rw("vp_ps")))
    w, h, pix = vesa.screendump(q, "videodepth")
    print("   the glass is %dx%d" % (w, h))
    if png:
        shot.png(os.path.join(png, "videodepth-%s.png" % leg), w, h, pix)
    if leg in ("8", "vga"):
        # NOTHING CHANGES where the display is not at 16bpp: the 8bpp DAC is
        # one palette no window arbitrates, and a plain VGA is sixteen colours.
        # The poster is the one-bit luma dither (98.4.4): two colours, the
        # desktop's black and white
        if deep != 0:
            bad.append("%s: [vp_pdeep] %d, want 0" % (
                "8bpp (the DAC is shared)" if leg == "8" else "VGA", deep))
        cols = set(tuple(pix[((py + y) * w + px + x) * 3:
                              ((py + y) * w + px + x) * 3 + 3])
                   for y in range(pdh) for x in range(pdw))
        print("   %d colours on the poster" % len(cols))
        if len(cols) > 2:
            bad.append("%d colours on the poster, want the dither's two" %
                       len(cols))
        return bad
    if deep != 1:
        return bad + ["[vp_pdeep] %d, want 1: the poster is not at depth" % deep]
    # --- the player's own 565 table, entry for entry
    tab = q.read(b + syms["vp_d565"], 512)
    got = [tab[2 * i] | (tab[2 * i + 1] << 8) for i in range(256)]
    want = [q565(pal[3 * i], pal[3 * i + 1], pal[3 * i + 2])[0]
            for i in range(256)]
    nbad = sum(1 for i in range(256) if got[i] != want[i])
    if nbad:
        bad.append("the RGB565 table differs from the palette's quantisation "
                   "in %d of 256 entries (%04X for index 1, want %04X)" % (
                       nbad, got[1], want[1]))
    # --- the picture on the glass: which canvas is it, and is it exact
    # (a display may fill the 565 word's low bits its own way - Bochs's with
    # ones - so a pixel is compared as the 565 word it came from)
    rgb = [cq(q565(pal[3 * i], pal[3 * i + 1], pal[3 * i + 2])[1])
           for i in range(256)]

    def region(x0, y0, x1, y1):
        return [cq(pix[(y * w + x) * 3:(y * w + x) * 3 + 3])
                for y in range(y0, y1) for x in range(x0, x1)]
    pw = min(pdw, W)
    ph = min(pdh, H)
    glass = region(px, py, px + pw, py + ph)
    if os88qemu.MEGA:   # (the poster alone: the window and bracket legs drive
        pass            # a 1024 x 768 desktop QEMU's way)
    best = None
    for k, cv in enumerate(cvs):
        exp = [rgb[cv[y * W + x]] for y in range(ph) for x in range(pw)]
        d = sum(1 for g, e in zip(glass, exp) if g != e)
        if best is None or d < best[0]:
            best = (d, k)
    print("   best canvas %d: %d of %d pixels differ" % (best[1], best[0],
                                                       pw * ph))
    if best[0]:
        bad.append("the picture on the glass is no canvas of the clip: the "
                   "best (%d) is %d of %d pixels off" % (best[1], best[0],
                                                         pw * ph))
    ncol = len(set(glass))
    print("   %d distinct colours on the picture" % ncol)
    if ncol <= 16:
        bad.append("%d distinct colours on the picture: not at depth" % ncol)
    # --- a window over part of it, dragged, and away
    if os88qemu.MEGA:
        return bad
    bad += covered(q, rgb, w, h, px, py, pw, ph, glass, pix, png)
    bad += roundtrip(q, S, rb, rgb, cvs, W, pw, ph, px, py, png)
    return bad


def roundtrip(q, S, rb, rgb, cvs, W, pw, ph, px, py, png):
    """F takes the clip full screen (Mode X: a 256-colour file plays in its own
    mode from a VESA desktop, the bracket's caps are the VGA's), Space plays and
    Space pauses, Esc comes back - and the Preview then shows the frame the play
    stopped on, made from the session's keeper AT DEPTH (vp_sesspic, 120.23):
    some canvas of the clip, every pixel, in the palette's 565 colours"""
    bad = []
    vesa.SOCK = SOCK
    m = vesa.Mouse()
    m.click(150, 30)                    # the player raised (the Disk window
    os88qemu.pace(q, 1.0)               # was dragged off it)
    os88qemu.sendkey(SOCK, "f")

    def fullscreen():
        sw, sh, p = vesa.screendump(q, "videodepth")
        return (sw, sh) != (vesa.WANT_W, vesa.WANT_H)
    # host: the glass's size is QEMU's own record of the mode the card was put in, which fsx_cur only claims; a look is a dump
    if not os88qemu.acted(q, fullscreen, secs=20.0, what="F's mode set",
                          poll=0.2):
        return ["F did not take the 256-colour clip full screen"]
    os88qemu.pace(q, 1.0)
    os88qemu.sendkey(SOCK, "spc")
    os88qemu.pace(q, 0.5)
    os88qemu.sendkey(SOCK, "spc")
    os88qemu.pace(q, 0.5)
    os88qemu.sendkey(SOCK, "esc")

    def back():
        sw, sh, p = vesa.screendump(q, "videodepth")
        return (sw, sh) == (vesa.WANT_W, vesa.WANT_H)
    # host: the desktop's 1024x768 coming back is read off QEMU's display (a dump a look), the card's state rather than the kernel's
    if not os88qemu.acted(q, back, secs=20.0, what="the desktop back",
                          poll=0.3):
        return ["the desktop never came back after the full-screen play"]
    os88qemu.pace(q, 2.0)
    sw, sh, p = vesa.screendump(q, "videodepth")
    if png:
        shot.png(os.path.join(png, "videodepth-back.png"), sw, sh, p)
    glass = [cq(p[((py + y) * sw + px + x) * 3:((py + y) * sw + px + x) * 3 + 3])
             for y in range(ph) for x in range(pw)]
    best = None
    for k, cv in enumerate(cvs):
        d = sum(1 for g, e in zip(glass, [rgb[cv[y * W + x]] for y in range(ph)
                                         for x in range(pw)]) if g != e)
        if best is None or d < best[0]:
            best = (d, k)
    print("   after the play the Preview holds canvas %d: %d pixels differ" %
          (best[1], best[0]))
    if best[0]:
        bad.append("after the full-screen play the Preview is no canvas of the "
                   "clip at depth: the best (%d) is %d pixels off" % best[::-1])
    return bad


def play_v4(q, S, rb, rw, png):
    """A 16-colour file, the one an IN-WINDOW play would take (98.3.7): its
    bracket decodes into the framebuffer the desktop IS - mode 12h's planes at
    A000h - and on a packed VESA desktop A000h is a banked window, so the
    first build of the same-mode bracket on VESA (fsx F1, 120.16) wrote the
    planes across the glass and the picture never moved. vp_canwin now says no
    on a packed desktop (120.23), so Play is the full screen: the glass changes
    mode (a bracket), [vp_winm] is 0, and the desktop is whole again after"""
    bad = []
    vesa.SOCK = SOCK
    m = vesa.Mouse()
    m.click(150, 30)                    # (the window raised, then Play)
    os88qemu.pace(q, 1.0)
    m.click(160, 176)
    seen = []

    def fullscreen():
        sw, sh, p = vesa.screendump(q, "videodepth")
        if (sw, sh) != (vesa.WANT_W, vesa.WANT_H):
            seen.append((sw, sh, rb("vp_winm")))
            if png:
                shot.png(os.path.join(png, "videodepth-v4play.png"), sw, sh, p)
            return True
        return False
    # host: the mode the PLAY actually set, as QEMU displays it (a dump a look); vp_winm alone cannot tell window from bracket on the glass
    if not os88qemu.acted(q, fullscreen, secs=20.0, what="the play's mode set",
                          poll=0.2):
        return ["Play from the VESA desktop never left the desktop's mode: the "
                "window's in-place play, writing planes at A000h (%d)" % 0]
    print("   in the play: the glass %dx%d, [vp_winm] %d" % seen[0])
    if seen[0][2] != 0:
        bad.append("[vp_winm] %d in the play: the window hosted it" % seen[0][2])
    os88qemu.sendkey(SOCK, "esc")

    def back():
        sw, sh, p = vesa.screendump(q, "videodepth")
        return (sw, sh) == (vesa.WANT_W, vesa.WANT_H)
    # host: after Esc the card must be back at 1024x768 on QEMU's display - a dump a look, what the user sees rather than what the kernel says
    if not os88qemu.acted(q, back, secs=20.0, what="the desktop back", poll=0.3):
        return bad + ["the desktop (1024x768) never came back after Esc"]
    os88qemu.pace(q, 2.0)
    sw, sh, p = vesa.screendump(q, "videodepth")
    if png:
        shot.png(os.path.join(png, "videodepth-v4after.png"), sw, sh, p)
    n = nonblack(p, sw, 600, 300, 1000, 700)
    if n < 0.9:
        bad.append("the desktop after the play: only %.0f%% of its right half "
                   "is the dither (junk written, or not restored)" % (100 * n))
    return bad


def nonblack(p, w, x0, y0, x1, y1):
    """the share of a rect that is the desktop's black-and-white dither: every
    2x2 block holds both"""
    ok = tot = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            c = {tuple(p[((y + dy) * w + x + dx) * 3:((y + dy) * w + x + dx) * 3 + 3])
                 for dx in (0, 1) for dy in (0, 1)}
            tot += 1
            ok += (0, 0, 0) in c and (255, 255, 255) in c
    return ok / tot


def inbox(x, y, r, grow=0):
    return r[0] - grow <= x < r[2] + grow and r[1] - grow <= y < r[3] + grow


def covered(q, rgb, w, h, px, py, pw, ph, glass, pix0, png):
    """The Disk window opens over the picture's lower right (the cascade puts
    it there), is dragged, and is dragged away. What the poster's clipped
    BLITD must do: leave the window's own pixels alone (no poster colour
    inside it), put every exposed picture pixel up right, and give the whole
    picture back when the window is gone"""
    bad = []
    vesa.SOCK = SOCK                    # (vesa.Mouse drives vesa's socket)
    m = vesa.Mouse()
    poster = set(rgb)
    plain = set((v, v, v) for v in range(256))

    def shotn(name):
        sw, sh, p = vesa.screendump(q, "videodepth")
        if png:
            shot.png(os.path.join(png, "videodepth-%s.png" % name), sw, sh, p)
        return sw, sh, p

    def window_rect():
        # the frontmost window's record: (x, y, w, h) -> a rect
        z = os88geom.zorder(q, os88sym.linear)
        if not z:
            return None
        x, y, ww, hh = os88geom.win_rect(q, z[-1], os88sym.linear)
        return (x, y, x + ww, y + hh)

    def leaked(p, r):
        # poster colours inside the window's rect (inset past its frame)
        n = 0
        for y in range(r[1] + 3, r[3] - 3):
            for x in range(r[0] + 3, r[2] - 3):
                i = (y * w + x) * 3
                c = tuple(p[i:i + 3])
                if cq(c) in poster and c not in plain:
                    n += 1
        return n

    def picture_wrong(p, r):
        # the picture's pixels outside the window's rect (grown past its
        # frame): all the poster's
        n = 0
        for y in range(ph):
            for x in range(pw):
                if inbox(px + x, py + y, r, 3):
                    continue
                i = ((py + y) * w + px + x) * 3
                if cq(p[i:i + 3]) != glass[y * pw + x]:
                    n += 1
        return n
    m.dblclick(vesa.ICON_X, 45)
    os88qemu.pace(q, 4.0)
    sw, sh, p1 = shotn("cover1")
    r1 = window_rect()
    if not r1 or not (r1[0] < px + pw and r1[1] < py + ph):
        return bad + ["no Disk window over the picture after a double-click "
                      "on A: (changed rect %r)" % (r1,)]
    print("   Disk window at %r over the picture %r" % (r1, (px, py, px + pw,
                                                          py + ph)))
    n = picture_wrong(p1, r1)
    if n:
        bad.append("window opened over the picture: %d uncovered picture "
                   "pixels are wrong" % n)
    # drag it: the player behind repaints what it uncovers, through a clip
    m.press(r1[0] + 100, r1[1] + 6)
    m.release_at(r1[0] + 100 + 36, r1[1] + 6 + 44)
    os88qemu.pace(q, 4.0)
    sw, sh, p2 = shotn("cover2")
    r2 = window_rect()
    if r2 == r1:
        return bad + ["the Disk window did not follow the drag: still %r" % (
            r1,)]
    n = leaked(p2, r2)
    print("   dragged to %r: %d poster-coloured pixels inside it" % (r2, n))
    if n > 8:
        bad.append("%d pixels of poster colour inside the Disk window after a "
                   "drag: the poster painted over a window in front of it" % n)
    n = picture_wrong(p2, r2)
    if n:
        bad.append("window dragged over the picture: %d uncovered picture "
                   "pixels are wrong" % n)
    # ...and away: the whole picture again
    m.press(r2[0] + 100, r2[1] + 6)
    m.release_at(700, 500)
    os88qemu.pace(q, 4.0)
    sw, sh, p3 = shotn("cover3")
    n = picture_wrong(p3, (0, 0, 0, 0))
    print("   window away: %d picture pixels wrong" % n)
    if n:
        bad.append("window dragged away: %d picture pixels wrong (the exposed "
                   "part was not put up)" % n)
    return bad


if __name__ == "__main__":
    sys.exit(main())
