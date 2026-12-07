#!/usr/bin/env python3
"""The Video player plays what an MCGA's mode 13h can show (SPEC.md 39.35.6).

    python3 tests/videomcga.py [--fmt c160|modex|modex200|vga4] [--png DIR]

An MCGA (IBM PS/2 Model 25/30) has 13h - 320 x 200, 256 colours, linear, one
page, a DAC - and none of the VGA's planes or a 6845 to retime, so C160
(160 x 100 x 16 through the text hack) and Mode X (320 x 240 x 256, four
planes) used to be refused there: "CGA colour: needs a CGA or VGA", "256
colours: a VGA, full screen". They are now copied into 13h by `vp_mblit`:
C160 2 x 2, Mode X with its planes interleaved and every sixth row dropped
(320 x 200 Mode X 1:1). VGA4, which is 16 colours in bit-planes, is still
refused, and with the fact.

QEMU by name on CLAUDE.md's closed list is NOT what this row is: the kernel is
built `VIDEO=mcga`, which forces VID_MCGA on QEMU's standard VGA (SPEC.md
39.9), whose BIOS then sets mode 11h and mode 13h exactly as an MCGA's
linear modes are. MartyPC would do as well; QEMU is what a container has.

ONE CLIP PER FORMAT, made here: coloured boxes that move over a ground, a
band of one value and bursts of noise, 14 frames, a key every second. The
machine boots with \\AUTOSTRT\\V.LNK naming the clip on B:, so the player is
open on it with no UI driven; then, on the guest's clock:

1. THE PLAY IS CHOSEN FROM THE CARD: [vp_mcga] 1, [vp_shadow] 1, [vp_mode]
   FSXM id 6, and the card's line is the MCGA's. For VGA4 it is none of
   that, [vp_ok] is 0 and the line is the fact.
2. F takes the picture full screen, paused on frame 0: the glass is 13h's
   320 x 200, and every pixel of it - read through the DAC's entry that
   colour is - is the clip's frame 0 laid out as the rule says (C160's
   pixels two by two, Mode X's rows 6:5, centred).
3. Space plays: the glass moves, and after a second Space (the pause) it
   holds one of the clip's frames whole - frame k > 0 - bit for bit.
4. Esc ends the play and the desktop is back (mode 11h's 640 x 480).

Broken on purpose, and the row went red: `vp_mrowx` adding nothing to DI for
a plane (the interleave undone) FAILS the Mode X formats on frame 0 (24,000
pixels of 64,000, 2); `vp_mrowc` storing the right nibble's pixels first FAILS
C160's played frame (7,800 pixels off, 3 - frame 0 is one flat colour, which
a swap cannot show, which is why 3 plays on to a frame of noise and boxes).
"""
import argparse
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88build                                            # noqa: E402
import os88geom as geom                                     # noqa: E402
import os88qemu                                             # noqa: E402
import os88sym                                              # noqa: E402
import os88vid as vid                                       # noqa: E402
import shot                                                 # noqa: E402
from cycweb import pkg_syms                                 # noqa: E402
import pxsyms                                               # noqa: E402

MODE_13H = 6                    # the FSX id of mode 13h, kernel/fsx.inc
NF, FPS = 14, 7.0


def u16(b, i=0):
    return struct.unpack_from("<H", b, i)[0]


def pal256():
    """256 colours at least 9 apart in some 6-bit channel: R 3 bits, G 3
    bits, B 2 bits - so nearest-colour reads a pixel's index back exactly"""
    p = bytearray(768)
    for i in range(256):
        p[3 * i:3 * i + 3] = bytes((((i >> 5) & 7) * 9, ((i >> 2) & 7) * 9,
                                    (i & 3) * 21))
    return bytes(p)


def scene(rnd, W, H, nv, f, cv, base):
    """frame f of the clip: `cv` a W*H list of colour indexes, in place"""
    k = f % 7
    if k == 0:
        cv[:] = [(base + f // 7 * 5) % nv or 1] * (W * H)
    elif k in (3, 4):
        for _ in range(120):
            a = rnd.randrange(W * H - 10)
            for i in range(10):
                cv[a + i] = rnd.randrange(nv)
    elif k == 5:
        for y in range(H // 4, H // 2):
            for x in range(W // 8, W - W // 8):
                cv[y * W + x] = (nv - 1) - (y % 3)
    else:
        x0, y0 = (f * 11) % (W - 24), (f * 7) % (H - 18)
        for y in range(18):
            for x in range(24):
                cv[(y0 + y) * W + x0 + x] = (f * 3 + y // 3) % nv


def make_clip(tmp, fmt):
    """-> (v88 path, canvases [W*H lists of colour indexes], W, H, palette
    as 768 6-bit bytes or None)"""
    rnd = random.Random(8088)
    if fmt == "c160":
        W, H, nv = 120, 80, 16
        g = vid.Geom(vid.LAY_C160, W // 2, H)
        pf, pal, kw = vid.PF_C160, None, {}
    else:
        W = 160
        H = {"modex": 240, "modex200": 200, "modexs": 96}[fmt]
        nv = 256
        g = vid.Geom(vid.LAY_MODEX, W // 4, H)
        pf, pal, kw = vid.PF_VGA8, pal256(), {}
        if fmt == "modex200":
            kw["screen"] = vid.SCR_320X200
    cvs, cur = [], [0] * (W * H)
    for f in range(NF):
        scene(rnd, W, H, nv, f, cur, 1)
        cvs.append(list(cur))
    packed = []
    for cv in cvs:
        if fmt == "c160":
            b = bytearray(g.wb * H)
            for y in range(H):
                for x in range(0, W, 2):
                    b[y * g.wb + x // 2] = (cv[y * W + x] << 4) | \
                        cv[y * W + x + 1]
        else:
            b = bytearray(cv)
        packed.append(bytes(b))
    out = os.path.join(tmp, "V.V88")
    vid.encode_canvases(packed, g, out, FPS, pf, pal, "videomcga " + fmt,
                        keysecs=1.0, poster=1, **kw)
    vid.verify_v88(out)
    return out, cvs, W, H, pal


def lay_out(fmt, cv, W, H):
    """a canvas's 320 x 200 picture on 13h, by the rule of SPEC.md 39.35.6:
    colour indexes, 0 where nothing is drawn"""
    scr = [0] * (320 * 200)
    if fmt == "c160":
        x0, y0 = 160 - W, 100 - H           # 4 pixels a byte = 2 a pixel
        for y in range(H):
            for x in range(W):
                c = cv[y * W + x]
                for dy in (0, 1):
                    for dx in (0, 1):
                        scr[(y0 + 2 * y + dy) * 320 + x0 + 2 * x + dx] = c
        return scr
    rows = list(range(H)) if fmt == "modex200" else \
        [y for y in range(H) if y % 6 != 5]
    hout = len(rows)
    x0, y0 = 160 - W // 2, (200 - hout) // 2
    for o, y in enumerate(rows):
        scr[(y0 + o) * 320 + x0:(y0 + o) * 320 + x0 + W] = \
            cv[y * W:(y + 1) * W]
    return scr


def to_index(w, h, pix, pal):
    """a screendump (flat RGB bytes) as colour indexes: each pixel's nearest
    DAC entry (the 6-bit entry expanded as the VGA does, v << 2 | v >> 4)"""
    rgb = [((pal[3 * i] << 2) | (pal[3 * i] >> 4),
            (pal[3 * i + 1] << 2) | (pal[3 * i + 1] >> 4),
            (pal[3 * i + 2] << 2) | (pal[3 * i + 2] >> 4))
           for i in range(len(pal) // 3)]
    near = {}
    out = []
    for i in range(w * h):
        c = tuple(pix[3 * i:3 * i + 3])
        if c not in near:
            near[c] = min(range(len(rgb)), key=lambda i: sum(
                (a - b) ** 2 for a, b in zip(rgb[i], c)))
        out.append(near[c])
    return out


def half(w, h, pix):
    """13h's 320 x 200 out of a dump, which QEMU may double"""
    if (w, h) == (320, 200):
        return pix
    out = bytearray()
    for y in range(200):
        for x in range(320):
            o = ((y * 2) * w + x * 2) * 3
            out += pix[o:o + 3]
    return bytes(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fmt", action="append",
                    choices=("c160", "modex", "modex200", "modexs", "vga4"))
    ap.add_argument("--png", help="a directory for the screenshots")
    a = ap.parse_args(argv)
    fmts = a.fmt or ["c160", "modex", "modex200", "modexs", "vga4"]
    os.chdir(ROOT)
    tdir = os.environ.get("VIDMCGA_TREE")
    if tdir:                                    # (a developer's own tree)
        args = ("VIDEO=mcga",)
        t = os88build.Tree(tdir, args, os88build.defines_for(
            args, build=tdir), ("mcgavid.img",))
    else:
        t = os88build.tree("VIDEO=mcga", targets=("mcgavid.img",))
    t.apply()
    sysimg, pkg = t.img("mcgavid.img"), t.img("video.o88")
    syms, image = pkg_syms("apps/video/video.asm", ("apps/", t.dir + "/"))
    S = os88sym.linear
    bad = []
    for fmt in fmts:
        print("== %s" % fmt)
        bad += one(fmt, sysimg, pkg, syms, image, S, a.png)
    if bad:
        print("videomcga: FAIL")
        for b in bad:
            print("  " + b)
        return 1
    print("videomcga: ok")
    return 0


def one(fmt, sysimg, pkg, syms, image, S, png):
    bad = []
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "build")) as tmp:
        if fmt == "vga4":
            out, cvs, W, H, pal = make_vga4(tmp)
        else:
            out, cvs, W, H, pal = make_clip(tmp, fmt)
        bdisk, adisk = os.path.join(tmp, "b.img"), os.path.join(tmp, "a.img")
        subprocess.run([sys.executable, "tools/os88disk.py", "-o", bdisk,
                        "--size", "1440", out, pkg], check=True,
                       capture_output=True)
        shutil.copyfile(sysimg, adisk)
        sock, pidfile = os88qemu.paths("videomcga")
        em = "qemu" + "-system-i386"
        os88qemu.start(
            em + " -machine pc,vmport=off -vga std"
            " -drive file=%s,format=raw,if=floppy,snapshot=on -boot a"
            " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
            " -serial msmouse"
            " -display none -qmp unix:%s,server,nowait -daemonize"
            " -pidfile %s" % (adisk, bdisk, sock, pidfile),
            cwd=ROOT, shell=True, check=True)
        os88qemu.own(pidfile, sock)
        try:
            bad += drive(fmt, sock, S, syms, image, cvs, W, H, pal, png)
        finally:
            os88qemu.kill(pidfile, sock)
    return bad


def make_vga4(tmp):
    """a 16-colour file on mode 12h's own layout: what an MCGA cannot show"""
    rnd = random.Random(4)
    W, H, nv = 160, 96, 16
    g = vid.Geom(vid.LAY_LIN80, W // 8, H, bitplanes=True)
    cvs, cur = [], [0] * (W * H)
    for f in range(NF):
        scene(rnd, W, H, nv, f, cur, 1)
        cvs.append(bytes(cur))
    out = os.path.join(tmp, "V.V88")
    vid.encode_canvases(cvs, g, out, FPS, vid.PF_VGA4, None, "videomcga v4",
                        keysecs=1.0, poster=1)
    vid.verify_v88(out)
    return out, cvs, W, H, None


def drive(fmt, sock, S, syms, image, cvs, W, H, pal, png):
    bad = []
    q = heapmap.Qmp(sock)
    if not os88qemu.kernel_up(q, S, secs=120.0, what="the desktop"):
        return ["the desktop never came up"]

    def rb(base, n):
        return q.read(base + syms[n], 1)[0]

    def rw(base, n):
        return u16(q.read(base + syms[n], 2))

    base = [None]

    def find():
        seg = pxsyms.instance(q, S, image)
        if seg:
            base[0] = seg * 16
        return bool(seg)
    if not os88qemu.acted(q, find, secs=60.0, what="the player's instance"):
        return ["the AUTOSTRT link opened no player"]
    b = base[0]
    if not os88qemu.acted(q, lambda: rb(b, "vp_loaded") == 1, secs=30.0,
                          what="the header"):
        return ["the clip was not loaded"]
    os88qemu.ui_done(q, S, cap=4.0, what="the player's first paint")

    # --- 1: the card's choice
    if fmt == "vga4":
        if rb(b, "vp_ok") != 0 or rb(b, "vp_mcga") != 0:
            bad.append("VGA4 on an MCGA: vp_ok %d vp_mcga %d, the fact "
                       "expected" % (rb(b, "vp_ok"), rb(b, "vp_mcga")))
        msg = rw(b, "vp_msg")
        if msg != syms["vp_s_mcpl"]:
            bad.append("VGA4's line is %#x, not vp_s_mcpl (%#x)" %
                       (msg, syms["vp_s_mcpl"]))
        return bad
    got = (rb(b, "vp_ok"), rb(b, "vp_mcga"), rb(b, "vp_shadow"),
           rb(b, "vp_fsmode"), rb(b, "vp_tlay"))
    want = (1, 1, 1, MODE_13H, 3)
    if got != want:
        bad.append("(ok, mcga, shadow, fsmode, tlay) %s, want %s" %
                   (got, want))
    # --- 2: F, paused on frame 0
    os88qemu.sendkey(sock, "f")
    pal_t = bytes(vid.STD16) if pal is None else pal
    scr0 = lay_out(fmt, cvs[0], W, H)

    def dump():
        ppm = os.path.join(os88qemu.RUNDIR, "vmcga.ppm")
        q.hmp('screendump "%s"' % ppm)
        w, h, pix = shot.read_ppm(ppm)
        os.unlink(ppm)
        return w, h, pix

    def settled():
        w, h, pix = dump()
        return (w, h) in ((320, 200), (640, 400)) and rb(b, "vp_fsmode") \
            == MODE_13H
    if not os88qemu.acted(q, settled, secs=20.0, what="13h on the glass"):
        w, h, _ = dump()
        return bad + ["the glass is %dx%d after F, not 13h's" % (w, h)]
    print("   vp_mtb %d vp_h %d vp_wb %d vp_dy0/1 %d/%d" % (
        rw(b, "vp_mtb"), rw(b, "vp_h"), rw(b, "vp_wb"), rw(b, "vp_dy0"),
        rw(b, "vp_dy1")))
    os88qemu.quiesce(q, lambda: q.read(S("mouse_x"), 2), secs=0.5)
    os88qemu.pace(q, 1.0)
    w, h, pix = dump()
    print("   the dump is %dx%d" % (w, h))
    if png:
        shot.png(os.path.join(png, "%s-raw.png" % fmt), w, h, pix)
    pix = half(w, h, pix)
    idx = to_index(320, 200, pix, pal_t)
    d = sum(1 for x, y in zip(idx, scr0) if x != y)
    if png:
        shot.png(os.path.join(png, "%s-f0.png" % fmt), 320, 200, pix)
    if d:
        bad.append("frame 0 on the glass differs from the rule's picture in "
                   "%d of 64000 pixels" % d)
    # --- 3: Space plays, Space pauses: a whole frame k > 0
    os88qemu.sendkey(sock, "spc")
    os88qemu.pace(q, 0.7)
    os88qemu.sendkey(sock, "spc")
    os88qemu.pace(q, 1.0)
    w, h, pix = dump()
    pix = half(w, h, pix)
    idx = to_index(320, 200, pix, pal_t)
    if png:
        shot.png(os.path.join(png, "%s-play.png" % fmt), 320, 200, pix)
    match = [k for k, cv in enumerate(cvs)
             if idx == lay_out(fmt, cv, W, H)]
    print("   after the play the glass holds frame(s) %s" % match)
    if not match or match == [0]:
        best = min(sum(1 for x, y in zip(idx, lay_out(fmt, cv, W, H))
                       if x != y) for cv in cvs)
        bad.append("after Space, Space the glass is no frame k > 0 of the "
                   "clip (best of %d: %d pixels off)" % (len(cvs), best))
    # --- 4: Esc, the desktop
    os88qemu.sendkey(sock, "esc")
    os88qemu.pace(q, 1.0)

    def desk():
        w, h, _ = dump()
        return (w, h) == (640, 480)
    if not os88qemu.acted(q, desk, secs=20.0, what="the desktop back"):
        bad.append("the desktop (640x480) never came back after Esc")
    return bad


if __name__ == "__main__":
    sys.exit(main())
