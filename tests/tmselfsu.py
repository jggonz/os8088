#!/usr/bin/env python3
"""The Task Manager does not repaint for ITS OWN raise cache (SPEC.md 28.8.1)

    make && python3 tests/tmselfsu.py [--machine os8088_xt_vga]

28.8's loop, at the one place 28.11 could not reach. Taking a cache is a heap
event; these two pages report heap events; 11.96.18 drops the cache of a
PARTIALLY covered window the moment it paints. So: the cache appears, the page
has changed, the page paints, the cache is gone - and it is never used.

Measured before the fix, with the memory page open: wm_su_segs empty either
side of a drag, wm_su_drop firing for its slot every interval, and 527 cells -
about 505 ms on the target - to come back from a reveal.

  OWNSEG   11.96.3.1's cell answers: our own window's slot names OUR segment,
           a kernel window's names KERNEL_SEG, and an empty slot refuses. The
           exclusion is built on this, so it is asserted before it is used
  QUIET    drag a cover PARTIALLY over the memory page and let it settle: the
           Task Manager must still be HOLDING a cache afterwards. Before, its
           own next interval saw the claim, painted, and dropped it
  CELLS    ...and it put no cells of its own on the glass for it
  OTHERS   ...but somebody ELSE's cache is NOT masked: drag a THIRD window
           over a second one - neither of them this one - so it banks a cache
           while the memory page sits untouched and fully visible, and the
           page must still see that as a change - tm_quiet's key moves and
           the page's content pixels change. A range mask passes QUIET and
           CELLS and fails here, which is the whole of why the cut is the
           self-reference and not the range. READ, not counted: since 28.4.10
           the answer is one chunk and the map, two breakpoint hits the pump
           can lose together (the comment at the leg says how)

Cells, not calls: a culled cell is still a call and a cut chunk retries.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.dirname(__file__))
import os88marty, os88mouse, os88geom, os88sym, dispcp, dispcorner, dispapps
import os88geom  # noqa: E402
import dispcells

MACHINE = "os8088_xt_vga"
for i, a in enumerate(sys.argv):
    if a == "--machine":
        MACHINE = sys.argv[i + 1]

S = os88sym.linear
KSEG = os88geom.KERNEL_SEG
TITLE_H = 18
MAX_WIN = 12
fails = []


def tick(mm, card=None):
    mm.advance(frames=110)
    mm.run()


class Own(dispcells.Cells):
    """Cells, but only the ones OUR package drew, and wm_su_* beside them."""

    def __init__(self, mm, mmo):
        self.occl = self.took = self.dropped = 0
        dispcells.Cells.__init__(self, mm, mmo)
        for nm in ("wm_su_try.occl", "wm_su_take", "wm_su_drop"):
            self.at[mm.sym(nm)] = nm
        mm.bp_exec("font_run_x", "gfx_fill", "wm_su_try.occl", "wm_su_take",
                   "wm_su_drop")
        mm.run()

    def on_stop(self, r, sym):
        if sym == "wm_su_try.occl":
            self.occl += 1
        elif sym == "wm_su_take":
            self.took += 1
        elif sym == "wm_su_drop":
            self.dropped += 1
        else:
            dispcells.Cells.on_stop(self, r, sym)


class MegaOwn(object):
    """Own's counts on kern_mega under Bochs, off FOUR RARE breakpoints.

    Own stops on every font_run_x and gfx_fill on the machine - every cell
    anybody draws - and under Bochs each stop is a debugger round trip at
    real time, so the 900-frame pumps below ran out the row's timeout. What
    CELLS asks is whether the Task Manager PAINTED for its own cache; its
    interval paint has exactly one door, `tm_update` (the worker's, after
    tm_quiet said the page moved), so a stop there IS the page drawing
    cells, and a page that did not enter it drew none. `cells` counts those
    entries; wm_su_try.occl/take/drop are the kernel's same three. The waits are
    GUEST seconds, capped at six memory-page paints (TM_INT x TM_SLOW is 2 s)
    where a pump of N frames would be N/60 of them."""

    def __init__(self, m, mo, upd):
        self.m, self.mo, self.upd = m, mo, upd
        self.occl = self.took = self.dropped = self.cells = self.fills = 0
        self.tr = os88marty.bp_trace(m, "wm_su_try.occl", "wm_su_take",
                                     "wm_su_drop", upd)
        self.tr.__enter__()

    def drag(self, x0, y0, x1, y1):
        self.mo.drag(x0, y0, x1, y1, settle=0)

    def pump(self, k=400, frames=4):
        os88marty.guest_sleep(self.m, min(k * frames / 60.0, 12.0))

    def close(self):
        self.tr.__exit__(None, None, None)
        self.occl = self.tr.count("wm_su_try.occl")
        self.took = self.tr.count("wm_su_take")
        self.dropped = self.tr.count("wm_su_drop")
        self.cells = self.tr.count("%05X" % self.upd)


with os88marty.launch("build/os8088-360.img", apps="build/apps360.img",
                      machine=MACHINE, boot=False) as m:
    m.run()
    # a package segment's linear base: an LDT selector's on kern_mega
    lin = getattr(m, "lin", lambda s_, o_=0: (s_ << 4) + o_)
    os88marty.kernel_up(m)              # the boot gate on state: setup is
    mo = os88mouse.Mouse(marty=m)       # clicks and guest reads
    os88marty.no_saver(m)

    def su(slot):
        b = m.read(S("wm_su_segs") + slot * 2, 2)
        return b[0] | (b[1] << 8)

    def W(i):
        return [x for x in os88geom.windows(m) if x.i == i][0]

    def drag(x0, y0, x1, y1):
        mo.to(x0, y0)
        if mo.where()[2] & 1:       # a button still down from an earlier
            mo._edge(False)         # gesture makes this press NO EDGE AT ALL,
                                    # and _edge returns happy because the level
                                    # it wants is the one already published -
                                    # so the drag is a silent no-op. The guard
                                    # os88mouse's own `drag` has and this
                                    # hand-rolled one did not.
        mo._edge(True); mo.to(x1, y1, l=True); mo._edge(False)
        mo.to(*dispcorner.PARK); os88marty.settle(m, limit=120)

    dispcp.open_drive(m, mo, S, lambda mm, **k: os88marty.ui_done(mm), "B")
    disk = dispcp.win_list(m, S)[-1]
    dx, dy, _, _ = dispcp.win_rect(m, S, disk)
    dispcp.open_named(m, mo, S, lambda mm, **k: os88marty.ui_done(mm),
                      dx, dy, "APPS")
    dispcp.open_named(m, mo, S, tick, dx, dy, "CALC.O88")
    for _ in range(4):
        tick(m)
    calc = [x.i for x in os88geom.windows(m) if x.i != disk][-1]
    c = [x for x in os88geom.windows(m) if x.i == calc][0]
    mo.to(c.x + 30, c.y + 9); mo._edge(True)        # ...out of the Disk
    mo.to(400 + 30, 320 + 9, l=True); mo._edge(False)   # window's list, or
    mo.to(*dispcorner.PARK)                             # the clicks below
    os88marty.settle(m, limit=120)                      # land on IT
    d0 = [x for x in os88geom.windows(m) if x.i == disk][0]
    mo.click(d0.x + 30, d0.y + 9)
    mo.to(*dispcorner.PARK)
    os88marty.settle(m, limit=120)
    dispcp.open_named(m, mo, S, os88marty.settle, dx, dy, "..")
    dispcp.open_named(m, mo, S, os88marty.settle, dx, dy, "SYSTEM")
    dispcp.open_named(m, mo, S, tick, dx, dy, "TASKMGR.O88")
    for _ in range(4):
        tick(m)
    got, i = None, 0
    while dispapps.pkg_seg(m, i) is not None:
        got, i = dispapps.pkg_seg(m, i), i + 1
    if got is None:
        sys.exit("the Task Manager did not open - %r" % os88geom.windows(m))
    slot, seg = got
    if getattr(m, "bochs", False):      # kern_mega: the cheap witness
        _upd = lin(seg, dispapps.sym("taskmgr", "tm_update"))
        Own = lambda mm, mmo: MegaOwn(mm, mmo, _upd)    # noqa: E731

    def view():
        return m.read(lin(seg, dispapps.img_size("taskmgr")
                          + dispapps.bss_off("taskmgr", "tm_view")), 1)[0]

    w = W(slot)
    for _ in range(4):
        if view() == 1:
            break
        mo.click(w.x + 20, w.y + TITLE_H + 40)
        mo.to(*dispcorner.PARK)
        tick(m)
    if view() != 1:
        sys.exit("could not reach the memory page (view %d)" % view())

    # --- OWNSEG ------------------------------------------------------------
    # The cell is 11.96.3.1's and the exclusion is built on it, so read it
    # back through the kernel's own table rather than trusting the routine.
    def wseg(i):
        r = m.read(S("wm_wins") + i * os88geom.WIN_SIZE, os88geom.WIN_SIZE)
        used = (r[0] | (r[1] << 8)) & 1
        sg = r[os88geom.W_SEG] | (r[os88geom.W_SEG + 1] << 8)
        return used, (sg or KSEG)

    used, ours = wseg(slot)
    dused, dseg = wseg(disk)
    free = [i for i in range(MAX_WIN) if not wseg(i)[0]]
    ok = (used and ours == seg and dused and dseg == KSEG and free)
    print("OWNSEG  : slot %d -> %04X (our package %04X), Disk slot %d -> %04X "
          "(KERNEL_SEG %04X), %d free slot(s)"
          % (slot, ours, seg, disk, dseg, KSEG, len(free)))
    if not ok:
        fails.append("OWNSEG: the window table does not carry what 11.96.3.1 "
                     "publishes - our slot must name our segment and a kernel "
                     "window's must name KERNEL_SEG")

    # Park all three clear of each other: memory page top right, Disk bottom
    # left, Calculator top left - the OTHERS leg needs two windows that are
    # not this one, or the page moves and proves nothing.
    c = W(calc);  drag(c.x + 30, c.y + 9, 30 + 30, 30 + 9)
    w = W(slot);  drag(w.x + 30, w.y + 9, 380 + 30, 40 + 9)
    d = W(disk);  drag(d.x + 30, d.y + 9, 8 + 30, 250 + 9)
    for _ in range(6):
        tick(m)
    os88marty.settle(m, limit=120)

    # --- QUIET + CELLS -----------------------------------------------------
    # A drag that covers the memory page PARTIALLY: 11.96.16.2 banks it, and
    # the question is whether its own next interval bins it again.
    # UP TO THREE DROPS, and the retry is the accepted drag race rather than
    # slack: the dragged window's own drag cache is SOMEBODY ELSE's claim
    # appearing, which 28.8.1 deliberately still repaints for - and that
    # repaint takes our cache with it (11.96.18). It fires only when
    # tm_quiet's unlocked sample lands inside the drop's lock hold, so a
    # second drop settles it. What is NOT retried is CELLS below.
    held = 0
    # SIX ATTEMPTS AND NOT THREE, and it does not weaken the assertion: each
    # one is a COMPLETE test of it, so more of them only lowers the chance
    # that every single sample lands inside the lock hold. Three was enough on
    # an idle box and was not enough in the 2026-09-21 full soak, where this
    # read "after 3 drop(s)" with the leg red - and `os88bisect classify` then
    # put it at 0/3 alone, which is the signature of a race whose odds move
    # with the box rather than a feature that is broken. What is NOT retried
    # is CELLS below, which is the half that would hide a real regression.
    for attempt in range(6):
        w, d = W(slot), W(disk)
        p = Own(m, mo)
        if attempt:
            p.drag(d.x + 30, d.y + 9, 8 + 30, 250 + 9)      # off again first
            # ...AND LET THE DOUBLE-CLICK WINDOW EXPIRE BEFORE PRESSING AGAIN.
            # Both of these drags press on the Disk window's TITLE BAR and
            # there was no guest time at all between the first one's release
            # and the second one's press - `d = W(disk)` is a debug read and
            # costs the guest nothing. The window is 9 ticks (os88mouse's
            # DBL_TICKS, ~0.5 s), so the pair read as a DOUBLE-CLICK on the
            # title and MAXIMIZED the cover; a maximized Disk window covers
            # this one WHOLLY, which is 11.96.18's other case, and the leg
            # then refused to conclude - correctly, about a layout the retry
            # had just broken.
            #
            # ONLY EVER ON THE RETRY PATH, which is what makes it legible in
            # the log: every observed failure said "after 3 drop(s)" and every
            # pass "after 1" or "after 2". The retry meant to settle a drag
            # race was failing the leg by itself.
            p.pump(40, 4)               # ~160 frames, comfortably past 9 ticks
            d = W(disk)
        p.drag(d.x + 30, d.y + 9, w.x + w.w // 2 + 30, w.y + 60 + 9)
        p.pump(900, 4)
        p.close()
        os88marty.settle(m, limit=120)
        held = su(slot)
        if getattr(m, "bochs", False):  # (kern_mega: what the drop did)
            print("  drop %d: TM painted %d time(s), %d take(s), %d drop(s)"
                  % (attempt + 1, p.cells, p.took, p.dropped))
        if held:
            break
    d, w = W(disk), W(slot)
    whole = (d.x <= w.x and d.y <= w.y
             and d.x + d.w >= w.x + w.w and d.y + d.h >= w.y + w.h)
    print("QUIET   : dropped over it partially (wholly=%s) after %d of 6 drop(s) "
          "- TM holds %04X   cover (%d,%d %dx%d) over (%d,%d %dx%d)"
          % (whole, attempt + 1, held, d.x, d.y, d.w, d.h,
             w.x, w.y, w.w, w.h))
    if whole:
        fails.append("QUIET: the cover is TOTAL, which is 11.96.18's other "
                     "case - the cache stands there whatever tm_quiet does, "
                     "so this proves nothing")
    if not held:
        fails.append("QUIET: the Task Manager holds no cache after the drop, "
                     "so its own interval saw the claim and dropped it - "
                     "28.8.1's loop, still running")

    # ...and let three more of its intervals go by. tm_quiet runs on each.
    q = Own(m, mo)
    q.pump(700, 8)
    q.close()
    print("CELLS   : %d cells over the intervals after the drop, %d drop(s), "
          "TM still holds %04X" % (q.cells, q.dropped, su(slot)))
    if q.cells:
        fails.append("CELLS: the Task Manager painted %d cell(s) with nothing "
                     "on the machine changing but its own cache" % q.cells)
    if not su(slot):
        fails.append("CELLS: it lost the cache over the following intervals")

    # --- OTHERS ------------------------------------------------------------
    # Somebody else's cache must STILL be news. Put the cover back where it
    # came from, then drag the CALCULATOR over the Disk window - neither of
    # them is this window, which sits untouched and fully visible throughout.
    drag(d.x + 30, d.y + 9, 8 + 30, 250 + 9)
    for _ in range(8):
        tick(m)
    os88marty.settle(m, limit=120)
    d, c = W(disk), W(calc)

    # THE EVIDENCE IS READ, NOT CAUGHT. Since SPEC.md 28.4.10 the page's whole
    # answer to another window's cache is one 5-cell chunk (the Purgeable
    # group's figure) and the map - ONE counted fill. That is two breakpoint
    # hits, both inside one paint, and the paint lands DURING the drag below,
    # where dispcells' pump lets the guest run between its stopped() poll and
    # its advance(): a stop that lands in that gap is run straight past by
    # advance's latched-breakpoint clear (tools/martypc/debug_server.rs). With
    # only two hits to lose, the leg read "0 cells + 0 fills" over a page that
    # had redrawn on the glass - tm_quiet's key moved, the Purgeable figure
    # read 56K -> 86K, measured. So the leg asks the two things a debug read answers
    # whatever the pump did: did tm_quiet's key MOVE (the question the page
    # asks before the lock saw the claim), and did the page's CONTENT pixels
    # change (it put the answer where a reader looks). A range mask fails
    # both: the key cannot move and nothing is painted. Cells and fills are
    # still printed, as what the pump happened to catch.
    def qkey():
        return int.from_bytes(m.read(lin(seg, dispapps.img_size("taskmgr")
                                     + dispapps.bss_off("taskmgr", "tm_qkey")),
                                     2), "little")

    def content():
        w = W(slot)
        return os88marty.crop_rgb(m, w.x + 1, w.y + TITLE_H + 2,
                                  w.w - 2, w.h - TITLE_H - 3)

    # DETAIL ON FIRST.
    # A raise cache is in no total: with DETAIL off the page shows it only
    # as the Ram map's band, and on the 16MB machine that map is ~36 KB a
    # pixel, so another window's few-KB cache truthfully changes nothing on
    # the glass - the leg read "key moved, content UNCHANGED" there every
    # time. With DETAIL on the Purgeable group (28.4.1) lists it on every
    # machine, which is the answer a reader is owed
    def tmb(name, n=2):
        return int.from_bytes(m.read(lin(seg, dispapps.img_size("taskmgr")
                                     + dispapps.bss_off("taskmgr", name)),
                                     n), "little")
    if not tmb("tm_detail", 1):
        # THE PAGE'S OWN BYTES, set and a walk forced, as tmhover's PURGE leg
        # does - not a click: the page would have to come to the front for
        # one, and in front it covers the Disk window, which then banks a
        # cache before the drag and the leg has no baseline left
        def tma(name):
            return lin(seg, dispapps.img_size("taskmgr")
                       + dispapps.bss_off("taskmgr", name))
        shown = (dispapps.bss_off("taskmgr", "tm_rsq")
                 - dispapps.bss_off("taskmgr", "tm_rgid"))      # TM_SHOWN
        m.pause()
        m.write(tma("tm_detail"), b"\x01")
        m.write(tma("tm_elck"), bytes(tma("tm_rowck") - tma("tm_elck")))
        m.write(tma("tm_rowck"), bytes(shown * 5 * 2))      # TM_NCHUNK = 5
        m.run()
        for _ in range(6):
            tick(m)
        os88marty.settle(m, limit=120)
    k0, px0, dsu0 = qkey(), content(), su(disk)
    o = Own(m, mo)
    o.drag(c.x + 30, c.y + 9, d.x + 40 + 30, d.y + 20 + 9)
    o.pump(900, 6)
    o.close()
    os88marty.settle(m, limit=120)
    k1, px1 = qkey(), content()
    print("OTHERS  : Calculator dragged over the Disk window - Disk holds "
          "%04X (was %04X), TM holds %04X; key %04X -> %04X, content %s; "
          "%d cells + %d fills caught"
          % (su(disk), dsu0, su(slot), k0, k1,
             "changed" if px1 != px0 else "UNCHANGED", o.cells, o.fills))
    if not su(disk) or dsu0:
        fails.append("OTHERS: the Disk window did not bank a NEW cache over "
                     "the drag, so this leg cannot say whether the page "
                     "reacts to it")
    elif k1 == k0:
        fails.append("OTHERS: tm_quiet did not see ANOTHER window's cache - "
                     "that is a mask on the range, and 28.8.1 says why it is "
                     "the wrong cut")
    elif px1 == px0:
        fails.append("OTHERS: tm_quiet saw ANOTHER window's cache and the "
                     "page put nothing on the glass for it - a reader is "
                     "looking at a stale page")

    print()
    for f in fails:
        print("FAIL  " + f)
    if not fails:
        print("PASS  it ignores its own cache and still sees everyone else's")
    sys.exit(1 if fails else 0)
