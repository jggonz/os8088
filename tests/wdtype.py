#!/usr/bin/env python3
"""TYPING IN THE MIDDLE OF A LINE STOPS AT THE END OF THE LINE (SPEC.md 27.4.3).

    make worddisk && python3 tests/wdtype.py

wd_walk used to lay out every row from the caret to the bottom of the view on
every keystroke, to be told nothing below had changed: 149.2 ms of a 205.6 ms
keystroke on WELCOME.DOC in the shipped window (PERFORMANCE.md Set 117.2).

wd_eoutck stops it. SPEC.md 27.4 says the start of a row is (index, row)
alone, so a row that begins exactly [wd_eodel] characters later than it did
before the edit holds the same characters, at the same pen and the same
height - and so does every row below it. The walk stops there and the indices
below are bumped, which is wd_append's repair applied one case wider.

THE ASSERTION IS PIXELS AND BYTES, because the failure mode is silence. An
early-out that fires when it should not leaves rows standing at the wrong
index: the screen still looks like text, the caret still blinks, and the
damage only shows when something re-lays the note out. So:

  leg A  the early-out is REACHED at all - otherwise every leg below is
         vacuous and would pass on a build with the feature compiled out
  leg B  type a burst mid-paragraph, then scroll a page down and back. A
         formatted document ALWAYS full-repaints on a page up (68.6's
         documented degrade), so the screen that comes back is drawn from the
         model with no early-out anywhere in it - and it must equal the screen
         the incremental keystrokes drew, to the pixel
  leg C  backspace the burst away and require the document BYTES back, both
         claims - the text and its CHP twin - which is what catches an index
         repair that went the wrong way
  leg D  type until the line WRAPS, which is the case the early-out must NOT
         fire on, and check the same pixel identity
"""
import os, sys, subprocess, tempfile, argparse, functools
print = functools.partial(print, flush=True)
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, "tools"); sys.path.insert(0, "tests")
import os88marty as M
from os88mouse import Mouse
import dispcp

u16 = lambda b, i=0: b[i] | (b[i+1] << 8)
FAIL = []


def check(name, ok, detail=""):
    print("   %-52s %s%s" % (name, "ok" if ok else "FAIL", "" if ok else "  " + detail))
    if not ok:
        FAIL.append(name)


def pkg_syms(src="apps/word/word.asm", incs=("apps/", "apps/word/")):
    with tempfile.TemporaryDirectory() as d:
        cp, mp = os.path.join(d,"p.asm"), os.path.join(d,"p.map")
        open(cp,"w").write(open(src).read()+"\n[map symbols %s]\n"%mp)
        subprocess.run(["nasm","-f","bin","-w+error"]+sum([["-I",i] for i in incs],[])
                       +["-o",os.path.join(d,"p.bin"),cp],check=True)
        out={}
        for L in open(mp):
            f=L.split()
            if len(f)==3 and all(c in "0123456789ABCDEF" for c in f[0]): out[f[2]]=int(f[1],16)
        return out, open(os.path.join(d,"p.bin"),"rb").read()


def shot(m):
    if m.cards()[0]["type"] in ("cga", "mda"):
        w, h, rows = m.vram()
        return w, h, bytes(b for r in rows for b in r)
    w, h, px = m.fbuf()
    return w, h, bytes(1 if px[i] or px[i+1] or px[i+2] else 0
                       for i in range(0, len(px), 3))


def band(sh, box):
    w, _, px = sh
    x0, y0, x1, y1 = box
    return bytes(px[y*w + x] for y in range(y0, y1+1) for x in range(x0, x1+1))


ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="os8088_5150_cga_gla")
a = ap.parse_args()
syms, image = pkg_syms()
DISK = "build/wdtypegate.img"
M.scratch_disk(DISK, "build/word.o88", "build/WELCOME.DOC", *M.faces())
S = lambda n: m.sym(n)

with M.launch("build/os8088-360.img", apps=DISK, machine=a.machine,
              boot=False) as m:
    m.run(); M.kernel_up(m); M.no_saver(m)    # the boot gate on STATE
    mo = Mouse(marty=m)
    print("== Word: a keystroke stops at the end of its line (SPEC.md 27.4.3) ==")
    dispcp.open_drive(m, mo, S, lambda mm, **k: M.ui_done(mm), "B")
    w = dispcp.win_list(m, S)[-1]; dx, dy = dispcp.win_rect(m, S, w)[:2]
    dispcp.open_named(m, mo, S, M.settle, dx, dy, "WELCOME.DOC")

    def word_seg():
        """The instance running this word.asm; its I_SPTR is published after
        the entry proc - and the document load in it - return."""
        raw = m.read(S("inst_tab"), 32*12)
        for i in range(12):
            b = i*32
            if raw[b] == 1 and (raw[b+2] & 0x80):
                c = u16(raw, b+6)
                if m.read(c*16+syms["wd_mact"], 48) == image[syms["wd_mact"]:syms["wd_mact"]+48]:
                    return c
        return None
    try:
        M.until(m, lambda _: word_seg(), "Word's instance", poll=0.3,
                limit=60)
    except M.MartyError:
        pass                            # the check below says so
    seg = word_seg()
    if seg is None:
        sys.exit("could not locate the running package (stale build/word.o88?)")
    base = seg*16; P = lambda n: base + syms[n]
    rw = lambda n: u16(m.read(P(n), 2)); rb = lambda n: m.read(P(n), 1)[0]

    # ---- waiting on the guest, not on a clock ------------------------------
    # Every gesture below waits for the UI to be FINISHED with it rather than
    # for a fixed pause: the input is out of both queues (the BIOS keyboard
    # ring and the kernel's event ring) and nobody holds the gfx lock, which
    # ui_task takes around every handler it dispatches.
    KBUF = 0x41A                        # 0040:001A/001C - the BIOS ring's head, tail
    kbhead = lambda: m.read(KBUF, 2)
    evtail = lambda: m.read(S("evq_tail"), 1)[0]
    cyc = lambda: int(m.status()["cycles"])

    def ui_idle():
        kb = m.read(KBUF, 4)
        return (kb[0:2] == kb[2:4] and m.read(S("evq_count"), 1)[0] == 0
                and m.read(S("gfx_lock_flag"), 1)[0] == 0)

    def done(arrived=None, what="the UI to finish with the gesture", tr=None,
             idle=True):
        """`arrived()` true (the gesture reached the guest) and the UI idle -
        twice, a twentieth of a guest second apart, because ui_task pops an
        event a few instructions before it takes the lock for it."""
        wait = ((lambda c, w: tr.until(c, w, 30)) if tr is not None else
                (lambda c, w: M.until(m, lambda _m: c(), w, poll=0.05, limit=30)))
        if tr is None:
            m.run()
        if not idle:                    # ...only that it was DISPATCHED: a text
            wait(lambda: arrived() and     # click's handler holds the lock
                 m.read(S("evq_count"), 1)[0] == 0, what)   # until the release
            return
        wait(lambda: (arrived is None or arrived()) and ui_idle(), what)
        c0 = cyc()
        wait(lambda: cyc() - c0 >= M.GUEST_HZ / 20 and ui_idle(), what)

    def key(k):
        m.run(); h = kbhead(); m.key(k)
        done(lambda: kbhead() != h, "the %s key to be handled" % k)

    def press():
        """the button down, and dispatched: its handler is running"""
        t = evtail(); m.mouse(l=True)
        done(lambda: evtail() != t, "the press to be dispatched", idle=False)

    def release():
        """the button up, and the handler it ends finished"""
        t = evtail(); m.mouse(l=False)
        done(lambda: evtail() != t, "the button release to be handled")

    def sb_click(x, y):
        """a scroll-bar click. The press is HANDLED before the release is
        sent, so wd_onclick's OSAPI_EVQ_PENDING sees no click behind it and
        draws the page itself (SPEC.md 27.7.8)."""
        m.run(); mo.to(x, y); done()
        t = evtail(); m.mouse(l=True)
        done(lambda: evtail() != t, "the scroll-bar press to be handled")
        release()

    def still():
        """before a capture: the UI idle, Word's height count finished (it
        redraws the scroll bar), then the screen still"""
        m.run()
        M.until(m, lambda _m: rb("wd_hdirty") == 0 and ui_idle(),
                "Word to finish its height count", poll=0.1, limit=60)
        M.settle(m, quiet=0.3)

    # the document: wd_onwake clears [wd_argp] and then reads and draws it
    # under the lock, so the lock coming free after that is the load done
    done(lambda: rb("wd_argp") == 0 and rw("wd_len") > 0, "WELCOME.DOC to open")
    # THE WINDOW THE LEGS WERE ARRANGED IN: SPEC.md 11.95 opens Word zoomed
    # to CGA's whole band, where a page down and the page ups that follow no
    # longer come back to the same top. Restore it, as wdscroll does.
    dispcp.unzoom(m, mo, S, dispcp.win_list(m, S)[-1])
    M.settle(m)

    # the height count first, so [wd_drows] stops moving under the captures
    for _ in range(400):
        if rb("wd_hdirty") == 0:
            break
        m.advance(cycles=2_000_000)

    tx, ty = rw("wd_tx"), rw("wd_ty")
    cl, sbr, bot = rw("wd_cl"), rw("wd_sbr"), rw("wd_bot")
    sbb, vrows = rw("wd_sbb"), rw("wd_vrows")
    box = (cl, ty, sbr, bot)
    ln0 = rw("wd_len")
    dseg, cseg = rw("wd_dseg"), rw("wd_cseg")
    txt0 = m.read(dseg*16, ln0); chp0 = m.read(cseg*16, ln0)
    print("   vrows=%d len=%d hasfmt=%d hastab=%d pxon=%d"
          % (vrows, ln0, rb("wd_hasfmt"), rb("wd_hastab"), rb("wd_pxon")))

    def click_row(r, col=20):
        m.run(); mo.to(tx + col*8, ty + r*8 + 3); done()
        press(); release()

    # ---- leg A: the early-out is reached at all ---------------------------
    click_row(1)
    m.bp_exec(P("wd_eoutck"))
    m.key("KeyQ")
    reached = m.wait_stop(15)
    m.bp_exec()
    if reached: m.run()
    done()
    check("A: wd_eoutck is reached on a keystroke", bool(reached),
          "the early-out is never asked - every leg below is vacuous")
    key("Backspace")

    # ---- leg B: pixels, against a repaint the early-out never touched -----
    click_row(1, col=20)
    for ch in ("KeyA", "KeyB", "KeyC", "KeyD", "KeyE"):
        key(ch)
    cur_typed = rw("wd_cur")         # exactly past the five, banked for leg C:
                                     # a second CLICK cannot be used to find it
                                     # again, because the text under the pointer
                                     # has moved by those five characters
    mo.to(4, 4); still()
    typed = shot(m)
    top0 = rw("wd_top")
    sbx = sbr - 7
    ydn = (ty+sbb)//2 + (sbb-ty)//4
    # the FIRST track pixel (SPEC.md 13.10.6: the track is ty+11..sbb-11),
    # above the thumb whenever the view is off the top. A quarter of the
    # bar down was above it on the window these legs were arranged in;
    # CGA's restored Word (SPEC.md 11.95) has a 41px track and a page
    # down puts the 9px thumb right across that point, so every page-up
    # pressed the thumb and the view never came back
    yup = ty + 11
    sb_click(sbx, ydn)
    for _ in range(12):
        if rw("wd_top") <= top0:
            break
        sb_click(sbx, yup)
    mo.to(4, 4); still()
    check("the view came back to the same top (case arranged)",
          rw("wd_top") == top0, "%d -> %d" % (top0, rw("wd_top")))
    repainted = shot(m)
    d = sum(1 for p, q in zip(band(typed, box), band(repainted, box)) if p != q)
    check("B: incrementally typed pixels equal a full repaint", d == 0,
          "%d differing pixels" % d)

    # ---- leg C: the bytes come back ---------------------------------------
    m.write(P("wd_cur"), bytes([cur_typed & 0xFF, (cur_typed >> 8) & 0xFF]))
    for _ in range(5):
        key("Backspace")
    ln2 = rw("wd_len")
    t2 = m.read(rw("wd_dseg")*16, ln2); c2 = m.read(rw("wd_cseg")*16, ln2)
    bad = next((i for i in range(min(len(t2), len(txt0))) if t2[i] != txt0[i]), None)
    check("C: the document BYTES are back, both claims",
          ln2 == ln0 and t2 == txt0 and c2 == chp0,
          "len %d (want %d), first bad byte %s" % (ln2, ln0, bad))

    # ---- leg D: a line that REFLOWS must not take the early-out ----------
    # THIS IS THE LEG THAT CATCHES THE DANGEROUS FAILURE - an early-out that
    # fires WITHOUT its index proof. It stayed green the first time because it
    # never arranged a reflow at all, so it now PROVES one happened before it
    # asserts anything: a row below the caret whose start index moved by
    # something other than the number of characters typed is a row the wrap
    # rule moved, which is exactly the case the proof must refuse.
    rows_before = [u16(m.read(P("wd_rows") + 2*i, 2)) for i in range(vrows)]
    # row 1 col 20 is known to carry text (leg B typed there). A run of
    # non-space characters longer than the row is wide cannot fit whatever the
    # margin: wd_wordfit refuses it and the wrap rule moves it down.
    click_row(1, col=20)
    caret_row = rw("wd_ckpr")
    N = 60
    for _ in range(N):
        key("KeyW")
    mo.to(4, 4); still()
    rows_after = [u16(m.read(P("wd_rows") + 2*i, 2)) for i in range(vrows)]
    moved = [(i, rows_before[i], rows_after[i]) for i in range(caret_row + 1, vrows)
             if rows_after[i] - rows_before[i] != N]
    print("   caret row %d  rows before %s" % (caret_row, rows_before))
    print("                 rows after  %s" % (rows_after,))
    print("   rows below shifted by != %d: %s" % (N, moved if moved else "none"))
    check("D: a REFLOW was actually arranged (case, not assertion)", bool(moved),
          "every row below moved by exactly %d - no wrap happened, so the "
          "assertion below proves nothing" % N)
    wrapped = shot(m)
    top1 = rw("wd_top")
    sb_click(sbx, ydn)
    for _ in range(12):
        if rw("wd_top") <= top1:
            break
        sb_click(sbx, yup)
    mo.to(4, 4); still()
    if rw("wd_top") != top1:
        check("D: the reflow case came back to the same top", False,
              "%d -> %d" % (top1, rw("wd_top")))
    else:
        rp2 = shot(m)
        d2 = sum(1 for p, q in zip(band(wrapped, box), band(rp2, box)) if p != q)
        check("D: a REFLOWING line still equals a full repaint", d2 == 0,
              "%d differing pixels" % d2)

    # ---- leg E: the early-out must actually FIRE --------------------------
    # Legs B..D are CORRECTNESS legs and the old code was correct, so they all
    # pass on a build with the early-out compiled out. This is the leg that
    # fails there, and it is a BREAKPOINT rather than a stopwatch: the first
    # version bounded wd_walk's cycles and passed at 344,824 with the feature
    # disabled, because the walk's cost swings with the caret's row and the
    # margin I assumed was not there. nasm's map carries local labels, so the
    # success path can be named outright - wd_eoutck.rok is reached only after
    # the index has matched.
    click_row(1, col=20)
    m.bp_exec(base + syms["wd_eoutck.rok"])
    m.key("KeyM")
    fired = m.wait_stop(20)
    m.bp_exec()
    if fired: m.run()
    done()
    check("E: the early-out FIRES on a mid-line keystroke", bool(fired),
          "wd_eoutck.rok never reached - the walk is not stopping early")
    key("Backspace")

    # ---- leg F: a caret move is BOUNDED, and still correct ----------------
    # Left and Right used to park [wd_mvbot] at the 0x7FFF sentinel and lay out
    # the whole view to be told nothing moved: 142.8 ms of walk for Right and
    # 164.8 for Left, against Down's 4.3 (SPEC.md 27.4.4). The caret travels
    # ONE character, so the deeper of the two rows whose signatures can differ
    # is never past [wd_ckpr] + 1.
    click_row(1, col=20)
    key("ArrowRight")
    mvb = rw("wd_mvbot")
    check("F: a Right arrow bounds the walk (not the sentinel)", mvb != 0x7FFF,
          "wd_mvbot = 0x%04X - Left/Right are unbounded again" % mvb)
    key("ArrowLeft")
    mvb2 = rw("wd_mvbot")
    check("F: a Left arrow bounds it too", mvb2 != 0x7FFF,
          "wd_mvbot = 0x%04X" % mvb2)

    # ---- leg G: and the pixels survive a burst of them --------------------
    click_row(1, col=20)
    mo.to(4, 4); still()
    before_moves = shot(m)
    for _ in range(8):
        key("ArrowRight")
    for _ in range(8):
        key("ArrowLeft")
    mo.to(4, 4); still()
    after_moves = shot(m)
    dm = sum(1 for p, q in zip(band(before_moves, box), band(after_moves, box))
             if p != q)
    check("G: a caret round trip leaves the screen identical", dm == 0,
          "%d differing pixels" % dm)

print()
print("wdtype: %s" % ("FAILED: " + ", ".join(FAIL) if FAIL else "ok"))
sys.exit(1 if FAIL else 0)
