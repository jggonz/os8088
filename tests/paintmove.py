#!/usr/bin/env python3
"""Compact the heap out from under a LIVE Paint canvas (SPEC.md 66.2/42).

    make && make build/heapfrag360.img && python3 tests/paintmove.py

heapfrag proves the mechanism against a package written for it. This proves it
against a real one, and Paint is the case worth proving: its canvas base is not
held in one word at all - `[pt_base]`, then ONE SEGMENT PER ROW in the row table
(a claim of its own since SPEC.md 42.6.7, at `[pt_tabseg]`)
because a canvas can be bigger than a segment, then `[pt_undelta]` linking it
to the undo image. `pt_reloc` has to put all three right, and only two of them
can be checked by reading memory. The third is checked by looking.

THE SEQUENCE MATTERS, and the first attempt at it proved nothing. Claims are
first fit from the BOTTOM, so a Paint launched before anything else sits at
the floor of the arena with no hole under it and compaction correctly leaves
it exactly where it is. To make Paint's canvas actually move there has to be a
hole BELOW it, so heapfrag goes first, Paint lands above it, and heapfrag's
death opens the floor.

Three assertions, and the third is the one a memory dump cannot make:

  1. Paint's canvas claim CHANGED ADDRESS. Without it the rest is vacuous, and
     this script says so rather than passing.
  2. Its CONTENTS survived the move, hashed either side at the two addresses.
  3. Paint REPAINTS THE SAME PICTURE afterwards - which is the only thing that
     tests the row table, because the row table is what a repaint draws through
     and a stale one produces a plausible-looking wrong picture rather than a
     crash.
"""
import sys, os, hashlib, argparse, subprocess, tempfile
# THIS TREE'S root, DERIVED - never a hard-coded path. A literal is right in the
# checkout it was written in and wrong in a git worktree, which is how parallel
# work is done here: os88sym re-assembles ROOT/kernel/kernel.asm and compares it
# against ROOT/build/kernel.bin, so a literal ROOT answers about a DIFFERENT
# kernel from the image being booted.
_OS88_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_OS88_ROOT, "tools"))
sys.path.insert(0, os.path.join(_OS88_ROOT, "tests"))
import os88fixture                                       # noqa: E402
import os88marty, os88mouse, os88sym, os88geom, dispcp

MC_SIZE, MEM_MAX = os88geom.MC_SIZE, os88geom.MEM_MAX
PKG_HEAPFRAG, PKG_PAINT = "HEAPFRAG.O88", "PAINT.O88"


_INC_RE = None


def _inc_closure(src, incs):
    """Every file `src` can %include or %incbin, resolved as nasm resolves them
    here (the working directory, then each -I) and followed into each include
    - or None when a name cannot be resolved, in which case nothing is cached.
    A superset is fine: names inside a false %if still join the key."""
    import re
    global _INC_RE
    if _INC_RE is None:
        _INC_RE = re.compile(r'^\s*%(?:include|incbin)\s+["<]([^">]+)[">]',
                             re.M | re.I)
    seen, todo = [], [src]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.append(f)
        if not f.endswith((".asm", ".inc", ".mac")):
            continue                    # an incbin's bytes: hashed, not read
        try:
            text = open(f, errors="replace").read()
        except OSError:
            return None
        for name in _INC_RE.findall(text):
            for d in ("",) + tuple(incs):
                cand = os.path.join(d, name)
                if os.path.isfile(cand):
                    todo.append(os.path.normpath(cand))
                    break
            else:
                return None
    return sorted(seen)


def pkg_syms(src, incs=("apps/",)):
    """A package's symbols, by re-assembling it - os88sym.py's trick.

    Paint's bss offsets are `equ os88_image_end + N` behind three macros, so
    they are neither greppable nor stable against an edit. Asking nasm is the
    only answer that cannot go stale: a wrong offset here reads a plausible
    word out of the middle of another variable and the test then reports the
    kernel as broken.

    THE MAP IS CACHED PER SOURCE CLOSURE (os88fixture.cached, SOAK-SPEED 16):
    keyed on the bytes of `src` and of every file it includes, nasm's version
    and the -I list - so an edit anywhere in what nasm reads is a miss, and
    a miss is only slow. SHEET's assemble was ~5 CPU s (12 wall under a soak)
    and twenty-odd rows paid it, two of them twice. OS88_FIXCACHE=0 is the A/B.
    """
    def produce(mp):
        with tempfile.TemporaryDirectory() as d:
            cp = os.path.join(d, "p.asm")
            open(cp, "w").write(open(src).read()
                                + "\n[map symbols %s]\n" % mp)
            subprocess.run(["nasm", "-f", "bin", "-w+error"]
                           + sum([["-I", i] for i in incs], [])
                           + ["-o", os.path.join(d, "p.bin"), cp], check=True)

    with tempfile.TemporaryDirectory() as d:
        mp = os.path.join(d, "p.map")
        deps = _inc_closure(src, incs)
        if deps is None:
            produce(mp)
        else:
            os88fixture.cached(mp, ("pkg_syms", src, tuple(incs)), produce,
                               sources=[os.path.relpath(os.path.abspath(f),
                                                        os88fixture.ROOT)
                                        for f in deps],
                               tools=("nasm",))
        out = {}
        for line in open(mp):
            f = line.split()
            if len(f) == 3 and all(c in "0123456789ABCDEF" for c in f[0]):
                out[f[2]] = int(f[0], 16)
        return out


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


def claims(m, S):
    raw = m.read(S("mem_tab"), MEM_MAX * MC_SIZE)
    return [tuple(u16(raw, i * MC_SIZE + k) for k in (0, 2, 4, 8))
            for i in range(MEM_MAX) if u16(raw, i * MC_SIZE)]


def lin(m, seg, off=0):
    """SEG:OFF linear - an LDT selector's base on kern_mega, where a region
    and every claim are named by one (docs/BOCHS.md)"""
    return m.lin(seg, off) if getattr(m, "bochs", False) else seg * 16 + off


def seg_key(m, v):
    """A segment WORD as mem_tab keys its claim, read NOW: the identity on
    a real-mode kernel, the paragraph under an LDT selector on kern_mega,
    where a move rebases the selector and never changes it (KERN-MEGA-MEMORY-
    PLAN MC7.4; tests/sheetmove.py's seg_key). Paint's rows there are
    OSAPI_SEG windows, each a selector of its own"""
    if v and getattr(m, "bochs", False) and 0x100 <= v < 0xA000 and v & 4:
        b = m.selector(v)
        return b[0] >> 4 if b else v
    return v


def mine(cl, seg):
    """The claims owned by a package's own segment, biggest first."""
    return sorted([c for c in cl if c[2] == seg], key=lambda c: -c[1])


def uncovered(m, S, win, prefer_title=False):
    """A pixel of `win` that no window ABOVE it covers, or None.

    "Covers" is a Z-ORDER question and not a geometry one - the Disk window
    overlaps everything it launches and spends most of a session BELOW them -
    and getting that wrong is how a click meant for one window silently lands
    on another's canvas and draws on it. That is not a hypothetical: it is
    what made this script report Paint's canvas CORRUPT after a move that had
    not happened.
    """
    zn = m.read(S("wm_zn"), 1)[0]
    zord = list(m.read(S("wm_zord"), zn))
    if win.i not in zord:
        return None
    wins = {w.i: w for w in os88geom.windows(m, S) if w.visible}
    above = [wins[i] for i in zord[zord.index(win.i) + 1:] if i in wins]
    ys = ([win.y + 1] if prefer_title
          else range(win.y + os88geom.TITLE_H, win.y + win.h - 2))
    for y in ys:
        for x in range(win.x + 4, win.x + win.w - 18):   # clear of the boxes
            if not any(o.covers(x, y) for o in above):   # and the scroll bar
                return x, y
    return None


def park(mo, m):
    """Put the POINTER somewhere neither capture is looking.

    The arrow is drawn into the framebuffer, so it is part of any picture
    compared - and the two captures below are taken after different gestures,
    so it is somewhere different in each. tests/sheetmove.py failed on exactly
    that and the difference was six pixels wide. Bottom-left of the desktop is
    clear of every window these rows open.
    """
    mo.to(5, 195)
    os88marty.settle(m)


def glass(m):
    """The screen as rows of one byte a pixel, on ANY card this row boots.

    `m.vram("cga")` NAMES the card rather than asking it, so on MartyPC's
    VGA machine it read 0xB8000 - unmapped under mode 12h - and handed back
    the same blank screen twice: check 5 was green by construction there,
    and that is how "kern_big passes on os8088_xt_vga" was reported for a
    picture that differed. `vram()` asks the card and refuses a planar one,
    and that refusal is the cue for `fbuf`, the rendered frame (a pixel's
    colour packed into a byte, so a change of colour is a change). On the
    kern_mega shim `vram()` is already the glass (docs/TEST-INCIDENTS.md 81).
    """
    try:
        return m.vram()
    except os88marty.MartyError:
        w, h, px = m.fbuf()
        pk = bytes((px[i] >> 6) << 4 | (px[i + 1] >> 6) << 2 | px[i + 2] >> 6
                   for i in range(0, w * h * 3, 3))
        return w, h, [pk[y * w:(y + 1) * w] for y in range(h)]


def pkg_seg(m, S, title):
    for w in os88geom.windows(m, S):
        if w.title.startswith(title):
            raw = m.read(os88geom.winptr(m, w.i, S) + os88geom.W_SEG, 2)
            return u16(raw), w
    return None, None


def heapfrag_ran(m, S):
    """HEAPFRAG's suite has RETURNED, and the compaction it posts has landed.

    The suite runs inside its first W_PAINT with the gfx lock held, so the
    screen is stillest exactly while it works and a settle alone returns
    mid-run. [hf_done] is set as the run starts, the lock comes free when the
    paint that ran it returns, and [hf_woke] is the posted pass arriving.
    """
    seg, _ = pkg_seg(m, S, "Heap")
    if not seg:
        return False
    img = u16(m.read(lin(m, seg, 8), 2))
    b = m.read(lin(m, seg, img), 48)
    done, posted, woke = b[28], b[46], b[47]      # heapfrag.asm's bss table
    locked = m.read(S("gfx_lock_flag"), 1)[0]
    return bool(done and not locked and (woke or not posted))


def opened(m, S, title):
    """Wait for a package's window, then for the claims it makes to land."""
    try:
        os88marty.until(m, lambda _: pkg_seg(m, S, title)[0],
                        "%s's window" % title, poll=0.3, limit=60)
    except os88marty.MartyError as e:
        print("  (%s)" % e)             # the row's own check says the rest
        return
    os88marty.quiesce(m, lambda: claims(m, S), guest=1.0,
                      what="%s's claims" % title)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_5150_cga_gla")
    a = ap.parse_args()
    S = os88sym.linear

    # THE DOCSTRING'S RECIPE, RUN rather than transcribed. build/heapfrag360.img
    # carries PAINT.O88 and is NOT in `all`, so a plain `make` leaves it holding
    # whatever paint.o88 existed the last time somebody typed its target - and
    # the symbols below come from the SOURCE. The offsets then miss by a few
    # bytes and [pt_base] reads as garbage, which looks exactly like the heap
    # corruption this row exists to catch. Make is the dependency graph; ask it.
    # THE SAME `make`, AND IT DOES NOTHING once the runner has built the
    # artefact: Row(wants=...) declares it and os88test's prebuild builds
    # it before any row starts. That is what lets this row drop
    # builds=True and share the emulator lane.
    os88fixture.need("build/heapfrag360.img")
    # has
        # already built the artefact (Row(wants=...) and os88test's prebuild).
        # That is what lets this row drop builds=True and share the lane.
    with os88marty.launch("build/os8088-360.img", apps="build/heapfrag360.img",
                          machine=a.machine, boot=False) as m:
        m.run()
        os88marty.settle(m, gate=os88marty.desktop_up)
        mo = os88mouse.Mouse(marty=m)

        dispcp.open_drive(m, mo, S, os88marty.settle, "B")
        dslot = dispcp.win_list(m, S)[-1]
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)

        # SHOVE IT RIGHT, once, before anything else opens. A Disk window is
        # 320 wide at x=103 and a package opens at x=135, so the browser sits
        # squarely on top of everything it launches - which makes heapfrag's
        # close box unreachable later and every attempt to raise it a click on
        # somebody else's window. 640x200 has room for exactly this: the
        # browser on the right, the packages on the left.
        mo.drag(wx + 60, wy + 9, wx + 60 + 215, wy + 9)
        os88marty.settle(m)
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)
        print("disk window moved to (%d,%d)" % (wx, wy))
        disk = (wx, wy)

        def raise_disk():
            """Bring the browser to the front to click a row in it."""
            dw = [w for w in os88geom.windows(m, S) if w.i == dslot][0]
            pt = uncovered(m, S, dw)
            if pt is None:           # SPEC.md 11.95: buried on CGA
                dispcp.raise_covered(m, mo, S, dw.i)
                return
            mo.click(*pt)
            os88marty.settle(m)

        # --- heapfrag first, so it owns the floor of the arena --------------
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, PKG_HEAPFRAG)
        os88marty.until(m, lambda _: heapfrag_ran(m, S),
                        "heapfrag's suite and its posted pass", poll=0.5,
                        limit=120)
        os88marty.settle(m)
        hf_seg, hf_win = pkg_seg(m, S, "Heap")
        print("heapfrag at %04x" % (hf_seg or 0))

        # --- then Paint, which lands ABOVE it -------------------------------
        raise_disk()
        dispcp.open_named(m, mo, S, os88marty.settle, *disk, name=PKG_PAINT)
        opened(m, S, "Paint")
        os88marty.settle(m)
        pt_seg, pt_win = pkg_seg(m, S, "Paint")
        if pt_seg is None:
            print("FAIL: Paint never opened a window")
            return 1
        before = mine(claims(m, S), pt_seg)
        print("Paint at %04x holds %s"
              % (pt_seg, ["%04x/%dKB%s" % (b, p // 64, "*" if r else "")
                          for b, p, _, r in before]))
        if not any(r for _, _, _, r in before):
            print("FAIL: Paint declared no claim movable")
            return 1

        # ON A 640x480 SCREEN (kern_mega's VGA) PAINT OPENS OVER ALL OF
        # HEAPFRAG, title bar and close box, and the hole below could never be
        # opened. Paint goes down far enough to leave heapfrag's title bar
        # clear - only then, so the 640x200 run is the one it always was.
        if uncovered(m, S, hf_win, prefer_title=True) is None:
            dy = hf_win.y + os88geom.TITLE_H + 2 - pt_win.y
            mo.drag(pt_win.x + 60, pt_win.y + 9, pt_win.x + 60,
                    pt_win.y + 9 + dy)
            os88marty.settle(m)
            pt_seg, pt_win = pkg_seg(m, S, "Paint")
            print("Paint moved down to clear heapfrag: %s"
                  % ((pt_win.x, pt_win.y, pt_win.w, pt_win.h),))

        # --- draw, so the canvas holds something a stale row table wrecks ---
        cx0, cy0, cx1, cy1 = pt_win.content
        for i in range(4):
            y = cy0 + 24 + i * 12
            mo.drag(cx0 + 20, y, cx0 + 150, y + 8)
        os88marty.settle(m)

        # WHICH claim is the canvas is asked of Paint, not guessed from the
        # map: the undo image is claimed at the SAME size, so "the biggest
        # block Paint holds" is ambiguous between two - and picking the undo
        # image reads as CORRUPT the moment anything touches it.
        P = pkg_syms("apps/paint/paint.asm")

        def pword(name):
            return u16(m.read(lin(m, pt_seg, P[name]), 2))

        def rowdeltas(base):
            tab = pword("pt_tabseg")            # SPEC.md 42.6.7: the row
            rows = m.read(lin(m, tab), nrows * 4)   # table is a claim, entry
            return [(seg_key(m, u16(rows, i * 4 + 2)) - base) & 0xFFFF  # y*4
                    for i in range(nrows)]
        # (THROUGH lin(), not `tab << 4`: on kern_mega the table's word is an
        # LDT SELECTOR like every claim's, so `tab << 4` read whatever sat at
        # that number's paragraph - other bytes after the move than before
        # it - and check 3 read STALE over a table that had followed, while
        # check 5's repaint, which draws through it, came out identical)

        cbase = seg_key(m, pword("pt_base"))
        csize = [c[1] for c in before if c[0] == cbase]
        if not csize:
            print("FAIL: [pt_base] %04x is not a claim Paint holds" % cbase)
            return 1
        canvas = (cbase, csize[0])
        nrows = pword("pt_ch")
        # the ROW TABLE is checked as DELTAS off the base: that is exactly what
        # pt_geom would recompute, so it must survive a move unchanged
        d0 = rowdeltas(cbase)
        h0 = hashlib.md5(m.read(cbase * 16, canvas[1] * 16)).hexdigest()
        park(mo, m)
        shot0 = glass(m)
        print("canvas [pt_base]=%04x %dKB rows=%d  md5 %s"
              % (cbase, canvas[1] // 64, nrows, h0[:12]))

        # --- close heapfrag: the floor under Paint opens up -----------------
        #
        # Its close box is UNDER Paint by now, and a click there goes to
        # Paint's canvas - which draws a dot, changes nothing about the heap,
        # and leaves the rest of the run measuring an arena that never opened
        # a hole. So find a pixel of heapfrag that nothing covers, raise it
        # with that, and only then aim at the box.
        pt = uncovered(m, S, hf_win, prefer_title=True)
        if pt is None:                # SPEC.md 11.95: Paint opened zoomed
            dispcp.raise_covered(m, mo, S, hf_win.i)    # on CGA, over it all
        else:
            mo.click(*pt)
        os88marty.settle(m)
        mo.click(hf_win.x + 8, hf_win.y + 9)          # now its close box
        os88marty.settle(m)
        if any(w.i == hf_win.i and w.visible
               for w in os88geom.windows(m, S)):
            print("FAIL: heapfrag did not close, so no hole opened under Paint")
            return 1

        # --- and run it again, whose big claim forces the compaction --------
        raise_disk()
        dispcp.open_named(m, mo, S, os88marty.settle, *disk, name=PKG_HEAPFRAG)
        os88marty.until(m, lambda _: heapfrag_ran(m, S),
                        "heapfrag's suite and its posted pass", poll=0.5,
                        limit=120)
        os88marty.settle(m)

        # **PAINT'S OWN SEGMENT IS RE-RESOLVED, because the compaction this
        # row just forced is exactly the thing that moves it.** `pt_seg` was
        # banked before the second HEAPFRAG opened, and `mine()` matches a
        # claim's OWNER against it - so a Paint whose region moved owns
        # nothing as far as that banked number is concerned, and the row
        # printed `Paint now holds []` and failed check 1 with
        # `[pt_base] names no claim Paint holds`.
        #
        # It is the sharpest possible false alarm here: checks 2 to 5 all
        # PASSED in the same run - the canvas moved 5600 -> 3880, the
        # contents survived to the md5, the row table followed, the undo
        # delta was right and the repaint was identical - so the feature
        # worked perfectly and the row said it had not. tests/kdhdd.py's
        # dos_state is the same correction one package along.
        pt_seg2, _ = pkg_seg(m, S, "Paint")
        if pt_seg2 is not None and pt_seg2 != pt_seg:
            print("Paint's own region moved %04x -> %04x" % (pt_seg, pt_seg2))
            pt_seg = pt_seg2
        after = mine(claims(m, S), pt_seg)
        print("Paint now holds %s"
              % ["%04x/%dKB" % (b, p // 64) for b, p, _, r in after])

        bad = 0
        newbase = seg_key(m, pword("pt_base"))
        moved = newbase != cbase
        print("  1 canvas moved        %s"
              % ("%04x -> %04x" % (cbase, newbase) if moved
                 else "NO  <-- the run proves nothing"))
        bad += not moved
        if newbase not in [c[0] for c in after]:
            print("      ...and [pt_base] names no claim Paint holds")
            bad += 1

        h1 = hashlib.md5(m.read(newbase * 16, canvas[1] * 16)).hexdigest()
        ok2 = h1 == h0
        print("  2 contents survived   %s  (%s)"
              % ("OK" if ok2 else "CORRUPT", h1[:12]))
        bad += not ok2

        d1 = rowdeltas(newbase)
        ok3 = d0 == d1
        print("  3 row table followed  %s  (%d rows)"
              % ("OK" if ok3 else "STALE", nrows))
        bad += not ok3

        # ...as the WORDS Paint holds, since that is what pt_reloc recomputes
        # the delta from: paragraphs on a real-mode kernel, and on kern_mega
        # two selectors a move rebases and never renumbers (its windowed
        # layout reaches the undo rows through pt_uwin[], not the delta)
        und = pword("pt_unseg")
        ok4 = (und == 0) or (((und - pword("pt_base")) & 0xFFFF)
                             == pword("pt_undelta"))
        print("  4 undo delta correct  %s" % ("OK" if ok4 else "WRONG"))
        bad += not ok4

        # --- raise Paint: the repaint is what reads the row table -----------
        # ON AN UNCOVERED PIXEL OF ITS TITLE: the second heapfrag opens over
        # the left of Paint's title bar on a 640x480 screen, and a click at
        # (x+60, y+9) raised heapfrag and captured it over the canvas
        pt = uncovered(m, S, pt_win, prefer_title=True)
        if pt is None:              # SPEC.md 11.95: buried under a window
            dispcp.raise_covered(m, mo, S, pt_win.i)    # CGA opened zoomed
        else:
            mo.click(*pt)
        os88marty.settle(m)
        park(mo, m)
        shot1 = glass(m)

        def band(v):
            """The window's content rectangle, ONE BYTE PER PIXEL.

            m.vram() answers a row per scanline and a BYTE per pixel - the
            colour index, not packed bits - so the slice is x directly. It
            said `x // 8` for a year, which against a 640-wide frame compared
            the leftmost (cx1-cx0)/8 PIXELS of each row instead of this
            window: a strip of desktop that is identical in both captures
            whatever the window does. The assertion below was therefore green
            by construction. Found while writing tests/sheetmove.py, which
            failed on it the other way round - the strip it happened to
            compare had a window in one capture and desktop in the other.
            """
            _, _, rows = v
            return b"".join(bytes(rows[y][cx0:cx1])
                            for y in range(cy0, min(cy1, len(rows))))

        b0, b1 = band(shot0), band(shot1)
        same = b0 == b1
        if not same:                    # where, so a failure reads off the log
            w = cx1 - cx0
            rows = [y for y in range(len(b0) // w)
                    if b0[y * w:(y + 1) * w] != b1[y * w:(y + 1) * w]]
            xs = set()
            for y in rows:
                xs |= set(i for i in range(w)
                          if b0[y * w + i] != b1[y * w + i])
            zn = m.read(S("wm_zn"), 1)[0]
            print("      differs at screen x %d..%d, y %d..%d (%d of %d rows);"
                  " z-order %s, Paint slot %d"
                  % (cx0 + min(xs), cx0 + max(xs), cy0 + rows[0],
                     cy0 + rows[-1], len(rows), len(b0) // w,
                     list(m.read(S("wm_zord"), zn)), pt_win.i))
        print("  5 repaint identical   %s" % ("OK" if same else "DIFFERENT"))
        bad += not same
        print("VERDICT:", "OK" if not bad else "%d PROBLEM(S)" % bad)
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
