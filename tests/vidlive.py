#!/usr/bin/env python3
"""VIDEO.O88 plays LIVE on the desktop - SPEC.md 98.3.10, VIDEO-PLAN W9.

    make && python3 tests/vidlive.py [--screen herc|cga|vga|vga4]

ONE LIVE FILE, made here: RESIDENT, three renditions of a 160 x 60 one-bit
canvas in the LIN80 layout - the shadow's, the band OSAPI_GFX_BLIT1 takes -
each drawn its own way and naming the screen it is for (CGA, Hercules,
VGA), with a seam back to frame 10 and Repeat on. On the screen named:

1. THE SCREEN'S OWN RENDITION, and LIVE: Play starts a live session - no
   bracket, the worker hired - with the desktop still the desktop.
1b. (vga4) THE POSTER HEALED UNDER A WINDOW before any play (the owner's
   09-Track: a second or two a step): a Disk window over part of the box and
   then off it repaints it through BLITP walking the clip, no BLIT4, and the
   box is the poster's frame pixel for pixel (SPEC.md 98.4.5.1).
2. EVERY FRAME, IN THE BOX: held before chosen frames over two laps (the
   worker blits the frame before the hold and then nothing), the box's
   pixels on the desktop's framebuffer against that rendition's decode.
3. THE WINDOW MOVES AND THE PICTURE GOES WITH IT: dragged mid-play, the
   next hold is in the box where the window now is.
4. ON TIME: Repeat off and unheld, the rest of the file plays at its rate -
   the guest's own clock against the frames, within 10%.
4b. A WINDOW OVER IT IS NOT DRAWN ON: a Disk window dragged across part of
   the box mid-play, its pixels inside the box unchanged over a second and a
   half of frames (SPEC.md 5.4.2.7 - gfx_blit1 walks every fragment of the
   region); then the video window raised again.
5. SPACE PAUSES IT, AND IT STAYS; Space again goes on.
6. F HANDS IT TO THE FULL SCREEN, still playing, and F again back to the
   desktop, live and playing; ESC STOPS IT.
7. THE BUTTONS UNDER A WINDOW KEEP THEIR PICTURES (SPEC.md 13.8.9.1): a play
   held near its end, the Disk window moved across the lower half of the
   button row, Repeat off and the hold let go - the stop repaints the player
   through its clip - and every button row above the Disk window is what it
   is once the window is moved off.

--screen vga4 is LIVE IN COLOUR (98.3.10.4): the VGA rendition is a VGA4
canvas of the same size - SUB2 (98.1.3.2.4), its sub-records' lists behind
list maps as the encoder writes every planar file, so the RAM decode
(vp_decram) and the resident check (vp_rbnd) read them - and every hold is
read off the RENDERED glass
against the decode's sixteen colours. The pass's blits are OSAPI_GFX_BLITPs
and no BLIT4 - uncovered, and under the Disk window too, where BLITP walks
the clip (SPEC.md 5.4.3.6): a hold there has the box's uncovered pixels
right while the Disk window's are untouched.

Broken on purpose - vp_lblit's blit skipped - every hold FAILS; vp_canlive
refusing always, the play is a bracket and FAILS 1; gfx_blit1's fragment
walk taken out, the band draws over the Disk window and 4b FAILS; os88ui_btn's cut picture
back to its ground, the pictures above the Disk window are blank and 7
FAILS (20 of 56 rows on the VGA XT). On vga4:
BLITP's plane step wrong, every hold FAILS; the walk not asked for (DI bit
14 clear), the covered count FAILS; the poster drawn by BLIT4 again
(vp_p4planes skipped), 1b FAILS - and on a dithered 200 x 112 poster with
a window still over part of it that heal is 13.4 s against 0.59 (98.4.5.1).
"""
import argparse
import os
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty, os88ui, os88build, os88vid as vid, os88geom as geom  # noqa: E402
from cycweb import pkg_syms                                   # noqa: E402

# kern_mega (tests/megaport.txt): the shipped player refuses under protected
# mode, so the row plays the ARM - build/megak/apps/, assembled -DPKG_MEGA -
# and reads the arm's symbols; a segment the player holds is an LDT selector
# there, read through its descriptor (tests/vidvga4.py's port)
MEGA = bool(os.environ.get("OS88_MEGA"))
MEGA_DEFS = ("PKG_MEGA",) if MEGA else ()
VIDEO_O88 = "build/megak/apps/video.o88" if MEGA else "build/video.o88"


def lin(m, seg, off=0):
    """seg << 4 - or the base in a kern_mega selector's descriptor"""
    return m.lin(seg, off) if getattr(m, "bochs", False) else (seg << 4) + off

WB, H, NF, FPS, L = 20, 60, 40, 15.0, 10
TARGETS = ("cga", "herc", "vga")
SCREEN = {"herc": ("os8088_5150_herc_gla", 0xB0000, "herc", 348, 90),
          "cga": ("os8088_5150_cga_gla", 0xB8000, "cga", 200, 80),
          "vga": ("os8088_xt_vga", 0xA0000, "lin80", 480, 80),
          "vga4": ("os8088_xt_vga", 0xA0000, "lin80", 480, 80)}
HZ = 4772727.0
PAL8 = [tuple((v * 255 + 31) // 63 for v in vid.STD16[3 * i:3 * i + 3])
        for i in range(16)]


class Stop(Exception):
    pass


def u16(b, i=0):
    return struct.unpack_from("<H", b, i)[0]


def canvases(ri):
    out = []
    for f in range(NF):
        cv = bytearray(WB * H)
        for y in range(H):
            x0 = (f * (ri + 2) + y // 6) % WB
            for x in range(x0, min(WB, x0 + 3 + ri)):
                cv[y * WB + x] = (0xF0, 0x3C, 0x5A)[ri] if (y + f) % 3 \
                    else 0xFF
        out.append(bytes(cv))
    return out


def canvases4():
    """the VGA4 rendition's: a band of colour stripes that walks across"""
    w, out = WB * 8, []
    for f in range(NF):
        cv = bytearray(w * H)
        for y in range(H):
            x0 = (f * 12 + (y // 6) * 8) % w
            for x in range(x0, min(w, x0 + 40)):
                cv[y * w + x] = 1 + (x // 4 + y // 3 + f) % 15
        out.append(bytes(cv))
    return out


def writer4():
    g = vid.Geom(vid.LAY_LIN80, WB, H, bitplanes=True)
    g.sub2 = True                   # list maps, as the encoder writes it
    w = vid.Writer(g, int(FPS * 100), 100, vid.AUD_NONE, 0, vid.PF_VGA4,
                   title="live", keysecs=100.0, loop=L)
    surf, prev = g.surface(), bytes(WB * 8 * H)
    for cv in canvases4():
        g.put(surf, cv)
        w.frame(vid.vga4_subs(cv, prev, g), surf)
        prev = cv
    return w


def writer(ri):
    g = vid.Geom(vid.LAY_LIN80, WB, H)
    w = vid.Writer(g, int(FPS * 100), 100, vid.AUD_NONE, 0, vid.PF_MONO1,
                   title="live", keysecs=100.0, loop=L)
    surf = g.surface()
    for cv in canvases(ri):
        ch = []
        for y, b in enumerate(g.base):
            for x in range(WB):
                if surf[b + x] != cv[y * WB + x]:
                    ch.append(b + x)
                    surf[b + x] = cv[y * WB + x]
        w.frame(vid.spans(ch, surf, g), surf)
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--screen", choices=sorted(SCREEN), default="herc")
    a = ap.parse_args()
    machine, vseg, dlay, rows, stride = SCREEN[a.screen]
    colour = a.screen == "vga4"
    want_r = TARGETS.index("vga" if colour else a.screen)
    os.chdir(ROOT)
    syms, _ = pkg_syms("apps/video/video.asm", ("apps/",), MEGA_DEFS)
    pkg = os88build.at(VIDEO_O88)
    bad = []
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "build")) as tmp:
        v88 = os.path.join(tmp, "LIVE.V88")
        vid.write_resident(v88, [writer(0), writer(1),
                                 writer4() if colour else writer(2)],
                           title="live",
                           repeat=True,
                           live=[vid.TARGETS[t] for t in TARGETS])
        vid.verify_v88(v88)
        r = vid.Reader(v88, want_r)
        disk = os.path.join(tmp, "live.img")
        subprocess.run([sys.executable, "tools/os88disk.py", "-o", disk,
                        "--size", "360", pkg, v88], check=True,
                       capture_output=True)
        with os88ui.boot(os88build.at("build/os8088-360.img"), apps=disk,
                         machine=machine, quick=True) as ui:
            m = ui.m
            w = ui.path("B:/LIVE.V88")
            rec = m.read(ui._S("wm_wins") + w.i * geom.WIN_SIZE,
                         geom.WIN_SIZE)
            base = lin(m, u16(rec, geom.W_SEG))
            rw = lambda n: u16(m.read(base + syms[n], 2))
            rb = lambda n: m.read(base + syms[n], 1)[0]
            ww = lambda n, v: m.write(base + syms[n], struct.pack("<H", v))
            dg = vid.Geom(vid.LAYOUT_BY_NAME[dlay], stride, rows)

            def wait(cond, what, guest=60.0):
                try:
                    os88marty.until(m, cond, what, poll=0.05, limit=600.0,
                                    guest=guest)
                except os88marty.MartyError as e:
                    raise Stop("%s never happened (%s)"
                               % (what, str(e).split(".")[0]))

            def box4(n, what, excl=None):
                """the box's pixels on the RENDERED glass against frame n's
                colours - but for `excl`, a screen rect a window covers"""
                px, py = rw("vp_px"), rw("vp_py")
                fw, fh, rgb = m.fbuf(0)
                sx, sy = fw / 640, fh / 480
                want = vid.decode_at(r, n)
                w, wrong, seen = WB * 8, 0, 0
                for y in range(H):
                    ry = int((py + y + 0.5) * sy)
                    for x in range(w):
                        if excl and excl[0] <= px + x < excl[2] and \
                                excl[1] <= py + y < excl[3]:
                            continue
                        seen += 1
                        o = 3 * (ry * fw + int((px + x + 0.5) * sx))
                        c = PAL8[want[y * w + x]]
                        if max(abs(rgb[o + j] - c[j]) for j in range(3)) > 6:
                            wrong += 1
                print("   %s: the glass holds frame %d, %d pixels of %d "
                      "wrong (at %d,%d)" % (what, n, wrong, seen, px, py))
                if wrong or not seen:
                    bad.append("%s: frame %d wrong in %d pixels of %d"
                               % (what, n, wrong, seen))

            def box(n, what, excl=None):
                """the box's pixels on the desktop against frame n"""
                if colour:
                    return box4(n, what, excl)
                px, py = rw("vp_px"), rw("vp_py")
                seg = bytes(m.read(vseg, 65536))
                got = b"".join(seg[dg.base[py + y] + px // 8:
                                   dg.base[py + y] + px // 8 + WB]
                               for y in range(H))
                want = vid.decode_at(r, n)
                d = sum(1 for x, y in zip(got, want) if x != y)
                print("   %s: the box holds frame %d, %d bytes of %d differ "
                      "(at %d,%d)" % (what, n, d, len(got), px, py))
                if d:
                    bad.append("%s: frame %d differs in %d bytes"
                               % (what, n, d))

            cost = os.environ.get("VIDLIVE_COST") == "1"
            lb = [base + syms["vp_lblit"], base + syms["vp_lblit.th"]] \
                if cost else []

            def passes(tr, what):
                """VIDLIVE_COST=1: a pass's blits, vp_lblit to .th, in
                cycles - every pass that blitted, their mean"""
                if not cost:
                    return
                sp, t0 = [], None
                for h in tr.hits:
                    if h["addr"] == lb[0]:
                        t0 = h["cycles"]
                    elif h["addr"] == lb[1] and t0 is not None:
                        sp.append(h["cycles"] - t0)
                        t0 = None
                if sp:
                    print("   %s: %d passes blitted, mean %.0f cycles "
                          "(%.2f ms), max %d" % (what, len(sp),
                                                  sum(sp) / len(sp),
                                                  1000 * sum(sp) / len(sp)
                                                  / HZ, max(sp)))

            def hold(n, what, excl=None):
                wait(lambda mm: rb("vp_held") == 1 and rw("vp_done") == n
                     and rw("vp_dy1") == 0, "%s (frame %d)" % (what, n))
                os88marty.pace(m, 0.3)      # the worker's next pass, idle
                box(n - 1, what, excl)
            try:
                wait(lambda mm: rw("vp_ploads") >= 1, "the poster")
                got1 = (rb("vp_flive"), rb("vp_rend"), rb("vp_target"))
                print("   live %d, rendition %d (want %d), target %d"
                      % (got1[0], got1[1], want_r, got1[2]))
                if got1[:2] != (1, want_r):
                    bad.append("the player took %s" % (got1,))
                if colour:
                    # --- 1b: THE POSTER HEALED UNDER A WINDOW, before any
                    # play (the owner's 09-Track: a second or two a heal,
                    # instant once a play had begun). A Disk window over
                    # part of the box and then off it: the repaint is
                    # BLITP walking the clip, no BLIT4 - which under a
                    # region gives up its fast path - and the box is the
                    # poster's frame, pixel for pixel
                    px, py = rw("vp_px"), rw("vp_py")
                    dk = ui.open_drive("A")
                    if ui.spans(dk):            # SPEC.md 11.95: CGA opens it zoomed,
                        dk = ui.unzoom(dk)      # and a band-wide window does not move across
                    ui.move_window(dk, px + WB * 4, py + H // 3)
                    os88marty.pace(m, 0.5)
                    pp = [base + syms["vp_pposter"],
                          base + syms["vp_pposter.out"]]
                    with os88marty.bp_trace(m, "gfx_blitp", "gfx_blit4",
                                            *pp) as tr:
                        ui.move_window(ui._as_win(dk.i), 300, 330)
                        ui.mo.to(8, 470)
                        os88marty.pace(m, 1.0)
                    nb, n4 = tr.count("gfx_blitp"), tr.count("gfx_blit4")
                    sp, t0 = [], None
                    for h_ in tr.hits:
                        if h_["addr"] == pp[0]:
                            t0 = h_["cycles"]
                        elif h_["addr"] == pp[1] and t0 is not None:
                            sp.append(h_["cycles"] - t0)
                            t0 = None
                    ms = 1000.0 * max(sp) / HZ if sp else 0.0
                    print("   the poster healed: %d BLITP, %d BLIT4, %d "
                          "repaints, the slowest %.1f ms of a 4.77 MHz "
                          "8088" % (nb, n4, len(sp), ms))
                    if n4 or not nb or not sp:
                        bad.append("the poster healed with %d BLITP and %d "
                                   "BLIT4" % (nb, n4))
                    box4(r.key(r.poster)[0], "the poster healed")
                    ui.raise_window(ui.window("Video Player"))  # (its keys)
                    ui.mo.to(8, 470)
                ui.mo.to(8, rows - 8 if rows < 400 else 470)
                ww("vp_stopat", 5)
                m.write(base + syms["vp_played"], b"\0")
                m.type_text("p")
                wait(lambda mm: rb("vp_lsess") == 1, "a live session", 20.0)
                st = (rb("vp_lsess"), rb("vp_hired"), rb("vp_ready"),
                      rb("vp_winm"))
                print("   Play: live %d, worker %d, ready %d, bracket in "
                      "the window %d" % st)
                if st != (1, 1, 1, 0):
                    bad.append("Play started %s, not a live session" % (st,))
                # --- 2, 3: holds over two laps, a drag between two
                stops = (5, NF, L + 1, 25, NF, L + 1)
                tr = None
                for i, n in enumerate(stops):
                    if colour and i == 3:   # UNCOVERED: the planes as they are
                        tr = os88marty.bp_trace(m, "gfx_blitp", "gfx_blit4",
                                                *lb)
                        tr.__enter__()
                    hold(n, "hold %d" % i)
                    nxt = stops[i + 1] if i + 1 < len(stops) else 0xFFFF
                    if i == 2:              # a DRAG, the live session held
                        # (the window re-read: the file's relayout made it
                        # another size than it opened at). The window
                        # manager moves the pixels; the frames after it go
                        # where the window now is
                        ui.drag_window(ui.window("Video Player"), 24, 16)
                        ui.mo.to(8, rows - 8 if rows < 400 else 470)
                    # (the next stop AFTER the drag: a hold stops only at the
                    # frame it names, so written before, the play would run
                    # on through the drag)
                    ww("vp_stopat", nxt)
                    m.write(base + syms["vp_held"], b"\0")
                if tr is not None:
                    tr.__exit__(None, None, None)
                    nb, n4 = tr.count("gfx_blitp"), tr.count("gfx_blit4")
                    print("   uncovered: %d BLITP, %d BLIT4" % (nb, n4))
                    passes(tr, "uncovered")
                    if nb < 3 or n4:
                        bad.append("uncovered, %d BLITP and %d BLIT4" % (nb, n4))
                # --- 4: the rest unheld, Repeat off, on time
                m.write(base + syms["vp_rep"], b"\0")

                # EACH SAMPLE IS ONE STOP: the frame counter and the guest
                # clock read with the guest paused, so the pair is exact
                # whatever the host does. This used to read the clock AFTER
                # a host-paced poll saw the end, and a guest running at up
                # to 4x real time (Bochs's ROW_RATE) ran on past the end
                # for every host ms the poll was late: alone 2.00-2.12 s
                # for 1.93, in the whole-tier soak 2.99 (2026-11-28). A
                # late poll now only means fewer samples, never a wrong one.
                def sample():
                    m.pause()
                    try:
                        return (rw("vp_done"), rb("vp_lsess"),
                                int(m.status().get("cycles", 0)))
                    finally:
                        m.run()
                d0, _, c0 = sample()
                last = (d0, c0)
                while True:
                    d, live, c = sample()
                    if not live:
                        break
                    if d > last[0]:
                        last = (d, c)
                    if c - c0 > 60.0 * HZ:
                        raise RuntimeError("the play did not end in 60 "
                                           "guest s (frame %d)" % d)
                    time.sleep(0.02)
                secs = (last[1] - c0) / HZ
                want = (last[0] - d0) / FPS
                print("   frames %d to %d unheld: %.2f guest s (want %.2f)"
                      % (d0, last[0], secs, want))
                if abs(secs - want) > want * 0.1 + 0.2:
                    bad.append("the live play took %.2f s for %.2f"
                               % (secs, want))
                # --- 5: Space pauses; it stays; Space again; Esc
                m.write(base + syms["vp_rep"], b"\1")
                m.write(base + syms["vp_played"], b"\0")
                m.type_text("p")
                wait(lambda mm: rb("vp_lrun") == 1, "live again", 20.0)
                # --- 4b: a window over part of the box is not drawn on
                vw = ui.window("Video Player")
                px, py = rw("vp_px"), rw("vp_py")
                dk = ui.open_drive("A")
                if ui.spans(dk):            # SPEC.md 11.95: CGA opens it zoomed,
                    dk = ui.unzoom(dk)      # and a band-wide window does not move across
                ui.move_window(dk, px + WB * 4, py + H // 3)
                dk = ui._as_win(dk.i)
                x0, x1 = (dk.x + 2) // 8 + 1, min(px // 8 + WB, (dk.x + dk.w)
                                                    // 8) - 1
                y0, y1 = dk.y + 12, min(py + H, dk.y + dk.h) - 2

                def under():
                    if colour:          # (the glass: planes are not bytes)
                        fw, fh, rgb = m.fbuf(0)
                        sx, sy = fw / 640, fh / 480
                        return bytes(rgb[3 * (int((y + 0.5) * sy) * fw +
                                              int((x + 0.5) * sx)) + j]
                                     for y in range(y0, y1)
                                     for x in range(x0 * 8, x1 * 8)
                                     for j in range(3))
                    seg = bytes(m.read(vseg, 65536))
                    return b"".join(seg[dg.base[y] + x0:dg.base[y] + x1]
                                    for y in range(y0, y1))
                os88marty.pace(m, 0.3)
                if colour:
                    tr = os88marty.bp_trace(m, "gfx_blitp", "gfx_blit4", *lb)
                    tr.__enter__()
                u0, v0 = under(), rw("vp_vseq")
                os88marty.pace(m, 1.5)
                u1, v1 = under(), rw("vp_vseq")
                if colour:
                    tr.__exit__(None, None, None)
                    nb, n4 = tr.count("gfx_blitp"), tr.count("gfx_blit4")
                    print("   covered: %d BLITP, %d BLIT4" % (nb, n4))
                    passes(tr, "covered")
                    if nb < 3 or n4:
                        bad.append("covered, %d BLITP and %d BLIT4" % (nb, n4))
                    # a hold under it: the box's uncovered pixels right
                    nh = rw("vp_done") + 4
                    if nh > NF:
                        nh = L + 4
                    ww("vp_stopat", nh)
                    m.write(base + syms["vp_held"], b"\0")
                    ui.mo.to(8, 470)
                    hold(nh, "covered", (dk.x - 2, dk.y - 2, dk.x + dk.w + 3,
                                         dk.y + dk.h + 3))
                    ww("vp_stopat", 0xFFFF)
                    m.write(base + syms["vp_held"], b"\0")
                dch = sum(1 for p, q in zip(u0, u1) if p != q)
                print("   a Disk window over the box: %d frames played, %d of "
                      "%d bytes of it inside the box changed" % (v1 - v0, dch,
                                                                  len(u0)))
                if dch or v1 - v0 < 5 or not u0:
                    bad.append("the Disk window over the box: %d bytes drawn "
                               "on in %d frames" % (dch, v1 - v0))
                ui.raise_window(vw)
                os88marty.pace(m, 0.5)
                m.type_text(" ")
                wait(lambda mm: rb("vp_upause") == 1, "Space to pause", 10.0)
                d1 = rw("vp_done")
                os88marty.pace(m, 1.5)
                d2 = rw("vp_done")
                m.type_text(" ")
                s2 = rw("vp_vseq")
                wait(lambda mm: rb("vp_lrun") == 1 and rw("vp_vseq") > s2 + 3,
                     "Space to go on", 10.0)
                # --- 6: F hands it to the full screen, still playing, and F
                # again hands it back to the desktop, live and playing
                os88marty.pace(m, 0.3)
                m.type_text("f")
                wait(lambda mm: rb("vp_ready") == 1 and rb("vp_lrun") == 0
                     and rb("vp_upause") == 0 and rb("vp_winm") == 0,
                     "F to the full screen, playing", 20.0)
                # (progress in vp_vseq, which counts every lap: vp_done
                # wraps at the seam, and a wait on it from frame 37 of 40
                # never comes true - the row's own intermittent)
                df = rw("vp_done")
                sf = rw("vp_vseq")
                wait(lambda mm: rw("vp_vseq") > sf + 3, "the full screen's "
                     "frames", 10.0)
                m.type_text("f")
                wait(lambda mm: rb("vp_lsess") == 1 and rb("vp_lrun") == 1,
                     "F back to live", 20.0)
                db = rw("vp_done")
                sb = rw("vp_vseq")
                wait(lambda mm: rw("vp_vseq") > sb + 3, "live frames after "
                     "it", 10.0)
                print("   F: the full screen went on from %d, and F again "
                      "went on live from %d" % (df, db))
                m.key("Escape")
                wait(lambda mm: rb("vp_lsess") == 0 and rb("vp_sess") == 0,
                     "Esc to stop it", 10.0)
                print("   paused at %d, still %d 1.5 guest s later; Space "
                      "went on and Esc stopped it" % (d1, d2))
                if d2 != d1:
                    bad.append("%d frames drawn while paused" % (d2 - d1))
                # --- 7: THE BUTTONS UNDER A WINDOW KEEP THEIR PICTURES
                # (SPEC.md 13.8.9.1): a Live play ends - Repeat off - with a
                # Disk window over the lower half of the button row, and the
                # stop repaints the player through its clip. Each button's
                # visible top must then be what it is with nothing over it
                bt = [struct.unpack("<4h", m.read(base + syms["vp_brects"]
                                                  + 8 * i, 8))
                      for i in range(7)]
                btop = min(r[1] for r in bt)
                bbot = max(r[3] for r in bt)
                m.write(base + syms["vp_rep"], b"\0")
                m.write(base + syms["vp_played"], b"\0")
                ww("vp_stopat", NF - 3)
                m.write(base + syms["vp_held"], b"\0")
                m.type_text("p")
                wait(lambda mm: rb("vp_held") == 1, "the play held near "
                     "its end", 20.0)
                vw = ui.window("Video Player")
                dk = ui._as_win(dk.i)       # 4b's, still open
                ui.move_window(dk, vw.x + 2, (btop + bbot) // 2)
                dk = ui._as_win(dk.i)
                ui.mo.to(8, rows - 8 if rows < 400 else 470)
                ww("vp_stopat", 0xFFFF)
                m.write(base + syms["vp_held"], b"\0")
                wait(lambda mm: rb("vp_lsess") == 0 and rb("vp_sess") == 0,
                     "the play's end under the Disk window", 20.0)
                os88marty.pace(m, 0.5)
                sw = 720 if a.screen == "herc" else 640

                def tops():
                    """the buttons' rows above the Disk window, rendered"""
                    fw, fh, rgb = m.fbuf(0)
                    sx, sy = fw / sw, fh / rows
                    out = []
                    for (x1, y1, x2, y2) in bt:
                        for y in range(y1, min(y2, dk.y - 2) + 1):
                            ry = int((y + 0.5) * sy)
                            out.append(bytes(
                                rgb[3 * (ry * fw + int((x + 0.5) * sx)) + j]
                                for x in range(x1, x2 + 1) for j in range(3)))
                    return out
                cut = tops()
                ui.move_window(dk, dk.x, bbot + 12)
                ui.mo.to(8, rows - 8 if rows < 400 else 470)
                os88marty.pace(m, 0.5)
                whole = tops()
                nd = sum(1 for p, q in zip(cut, whole) if p != q)
                print("   the play ended under a Disk window at y %d: %d of "
                      "%d button rows above it differ from the row "
                      "uncovered" % (dk.y, nd, len(whole)))
                if nd or dk.y <= btop + 4 or dk.y >= bbot:
                    bad.append("buttons cut by a window: %d of %d rows "
                               "drawn wrong (window at y %d, row %d..%d)"
                               % (nd, len(whole), dk.y, btop, bbot))
            except Stop as e:
                bad.append(str(e))
    for b in bad:
        print("   FAIL: %s" % b)
    if not bad:
        print("   ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
