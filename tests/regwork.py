#!/usr/bin/env python3
"""A WORKER-OWNING region moves, and the worker is re-entered (SPEC.md 66.6.2).

    make && make build/regpin360.img && python3 tests/regwork.py

THE LAST POPULATION. §66.6.1 opened the door for a region with no worker and
`tests/regmove.py` gates it; §66.6.1's own limit was that a package which hires
a worker stays pinned however it declares, because `task_spawn` wrote the
segment into the worker's frame before its first instruction and its own chain
has pushed it again since. `tests/regpin.py` gates THAT refusal.

This is the way past it, and it is the package's to authorise:
`OSAPI_TASK_RESTARTABLE` says *"throw my worker's stack away and re-enter me
here"*. So the two rows are one experiment with one key between them - the same
disk, the same arena, the same forcing ask, and `tests/pinme` pressing 'R' or
not:

    regpin   no declaration   ->  the region MUST NOT move
    regwork  'R' pressed      ->  the region MOVES and the worker comes back

WHAT "COMES BACK" HAS TO MEAN, because the easy version of this row is a false
green. `pm_worker` increments `[pm_nstart]` at its entry and `[pm_ntick]` every
time round its loop, both in bss and so carried by the move. A restart that
built a frame the scheduler never resumed would leave `nstart` = 2 and the
machine one worker short - so the assertion is that `ntick` KEEPS RISING after
the move, read twice, seconds apart.

FIVE ASSERTIONS:

  1. the region is declared movable AND restartable, both read back from the
     kernel's own tables - a refused declaration is silent from inside the
     package (SPEC.md 66.5.6.2) and would make the rest vacuous;
  2. the worker was hired - I_TASK, not the package's own byte;
  3. THE REGION MOVED, and `pm_reloc` was called for it;
  4. the worker was RE-ENTERED - `[pm_nstart]` 1 -> 2;
  5. and it is still RUNNING - `[pm_ntick]` rises across two reads.

BREAK IT ON PURPOSE (docs/WRITING-TESTS.md 1): take `sch_wk_restart`'s
`[sch_parked]` clear out and assertion 5 survives but the machine is left
believing a running worker is parked for ever; take the `mem_frameless` arm out
and assertion 3 goes red, which is regpin's arm seen from the other side.
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import os88fixture                                      # noqa: E402
import os88geom                                         # noqa: E402
import os88marty                                        # noqa: E402
import os88mouse                                        # noqa: E402
import os88sym                                          # noqa: E402
import dispcp                                           # noqa: E402
import regpin                                           # noqa: E402
import sheetmove                                        # noqa: E402
import os88build                                       # noqa: E402

DISK = regpin.DISK
u16, claims, uncovered = sheetmove.u16, sheetmove.claims, sheetmove.uncovered
pkg_seg = sheetmove.pkg_seg
PM_NRELOC, PM_MOV = regpin.PM_NRELOC, regpin.PM_MOV
PM_NSTART, PM_NTICK, PM_RST = 8, 10, 12
I_RECSZ, I_TASK = os88geom.I_RECSZ, os88geom.I_TASK
I_SPTR, INST_MAX = os88geom.I_SPTR, os88geom.INST_MAX


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_5150_cga_gla")
    a = ap.parse_args()
    S = os88sym.linear
    os88fixture.need(DISK)

    base = struct.unpack("<H", open(os88build.at("build/pinme.o88"), "rb").read()[8:10])[0]

    def bss(m, seg, off, n=2):
        return m.readseg(seg, base + off, n)

    with os88marty.launch("build/os8088-360.img", apps=DISK,
                          machine=a.machine, boot=False) as m:
        m.run()
        os88marty.kernel_up(m)  # SOAK-SPEED 12
        # every read below is guest MEMORY (claims, bss), so the UI being
        # done with a gesture is the wait (SOAK-SPEED technique 4)
        done = lambda m, **k: os88marty.ui_done(m, lock=False)  # noqa: E731
        mo = os88mouse.Mouse(marty=m)
        mega = getattr(m, "bochs", False)

        def key(v):                     # (a selector's paragraph on kern_mega)
            return sheetmove.seg_key(m, v)

        dispcp.open_drive(m, mo, S, done, "B")
        dslot = dispcp.win_list(m, S)[-1]
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)
        mo.drag(wx + 60, wy + 9, wx + 60 + 215, wy + 9)
        done(m)
        disk = dispcp.win_rect(m, S, dslot)[:2]

        def raise_disk():
            dw = [w for w in os88geom.windows(m, S) if w.i == dslot][0]
            pt = uncovered(m, S, dw)
            if pt is None:           # SPEC.md 11.95: buried on CGA
                dispcp.raise_covered(m, mo, S, dw.i)
                return
            mo.click(*pt, settle=0)
            done(m)

        def front(win, what):
            pt = uncovered(m, S, win, prefer_title=True)
            if pt is None:          # SPEC.md 11.95: a CGA window opened
                dispcp.raise_covered(m, mo, S, win.i)   # zoomed over it
                return
            mo.click(*pt, settle=0)
            done(m)

        def open_named(name, secs, at):
            before = set(w.i for w in os88geom.windows(m, S) if w.visible)
            dispcp.open_named(m, mo, S, done, *disk, name=name)
            try:                            # a load freezes the UI, which a
                os88marty.until(            # screen settle takes for "done"
                    m, lambda _: any(w.visible and w.i not in before
                                     for w in os88geom.windows(m, S)),
                    "%s's window" % name, limit=secs * 10)
            except os88marty.MartyError:
                pass                        # ...reported just below
            done(m)
            new = [w for w in os88geom.windows(m, S)
                   if w.visible and w.i not in before]
            if not new:
                print("FAIL: %s never opened a window" % name)
                raise SystemExit(1)
            w = new[0]
            seg = os88marty.pkg_live(m, w, S)
            mo.drag(w.x + 60, w.y + 9, at[0] + 60, at[1] + 9)
            done(m)
            w = [x for x in os88geom.windows(m, S) if x.i == w.i][0]
            return seg, w

        # regpin's arena exactly: two Paints as spacers whose closing makes the
        # two holes, PINME below them, the filler LAST as the asker
        p1_seg, p1 = open_named("PAINT.O88", 6, (8, 22))
        raise_disk()
        ca_seg, ca = open_named("CALC.O88", 8, (8, 60))
        raise_disk()
        p2_seg, p2 = open_named("PAINT.O88", 6, (8, 98))
        raise_disk()
        # THE SUBJECT MUST OPEN BELOW PAINT #2, and it is the row's to make
        # sure of rather than the arena's to happen to allow: a region goes
        # into the HIGHEST hole it fits, and PINME's is one 512-byte block, so
        # a sliver left free above the Paints takes it - kern_mega's arena has
        # one at its ceiling, over the descriptor tables - and the subject is
        # then flush against the ceiling, where no pass could move it and the
        # stacking check below refuses the run. So an instance that lands
        # above Paint #2 is left open as a PLUG for that sliver and another is
        # opened; the last one is the subject. (A plug is never 'R'-pressed
        # and, flush where it is, is no part of the experiment)
        for _ in range(4):
            pm_seg, pm = open_named("PINME.O88", 5, (8, 136))
            if key(pm_seg) < key(p2_seg):
                break
            print("pinme %04x opened above Paint #2: left as a plug"
                  % pm_seg)
            raise_disk()

        def pm_now_seg():
            """THE SUBJECT's W_SEG now, by its own window - never by title,
            which would answer a plug's"""
            return u16(m.read(os88geom.winptr(m, pm.i, S) + os88geom.W_SEG,
                              2))
        # THE PARAGRAPHS, NOW: on kern_mega the words are selectors whose
        # base a move rebases, so key() read later answers where they ARE
        pm_p = key(pm_seg)
        print("paint1 %04x   calc %04x   paint2 %04x   pinme %04x"
              % (p1_seg, ca_seg, p2_seg, pm_seg))
        if not (key(p1_seg) > key(ca_seg) > key(p2_seg) > pm_p):
            print("FAIL: the regions are not stacked in open order")
            return 1

        bad = 0
        front(pm, "PinMe")
        m.key("KeyR")                       # ...and THIS is the whole difference
        try:                                # from tests/regpin.py
            os88marty.until(m, lambda _: bss(m, pm_seg, PM_RST, 1)[0] == 1,
                            "PinMe's restart declaration",
                            limit=10)
        except os88marty.MartyError:
            pass                            # a refusal: judged below
        done(m)

        def slot_of(seg):
            """The instance slot whose region is `seg`, or None. The side
            tables are indexed by it and by nothing else (inst_fhome_idx)."""
            t = m.read(S("inst_tab"), INST_MAX * I_RECSZ)
            for i in range(INST_MAX):
                if u16(t, i * I_RECSZ + I_SPTR) == seg:
                    return i
            return None

        reg = [c for c in claims(m, S) if c[0] == pm_p]
        rloc = reg[0][3] if reg else 0
        slot = slot_of(pm_seg)
        rst = (u16(m.read(S("inst_restart") + slot * 2, 2))
               if slot is not None else 0)
        print("  1 declared movable+restart %s"
              % ("MC_RLOC=%04x, inst_restart=%04x (the package agrees %d/%d)"
                 % (rloc, rst, bss(m, pm_seg, PM_MOV, 1)[0],
                    bss(m, pm_seg, PM_RST, 1)[0]) if rloc and rst else
                 "NO (MC_RLOC=%04x inst_restart=%04x) <-- a refused "
                 "declaration makes every assertion below vacuous"
                 % (rloc, rst)))
        bad += not (rloc and rst)

        inst = m.read(S("inst_tab"), INST_MAX * I_RECSZ)
        task = (inst[slot * I_RECSZ + I_TASK] if slot is not None else None)
        hired = task is not None and task != 0xFF
        nstart0 = u16(bss(m, pm_seg, PM_NSTART))
        print("  2 the worker was hired     %s"
              % ("I_TASK=%d, entered %d time(s) so far" % (task, nstart0)
                 if hired else "NO (I_TASK=%s)" % task))
        bad += not hired

        for w, what in ((p1, "Paint #1"), (p2, "Paint #2")):
            front(w, what)
            mo.click(w.x + 8, w.y + 9, settle=0)
            done(m)
            if any(x.i == w.i and x.visible for x in os88geom.windows(m, S)):
                print("FAIL: %s did not close, so its hole never opened" % what)
                return 1

        raise_disk()
        fl_seg, fl = open_named("FILLER.O88", 8, (150, 136))
        raise_disk()
        front(fl, "the Filler")
        for _ in range(5):
            m.key("KeyA")
            try:                            # the claim, and the move it forces
                os88marty.until(
                    m, lambda _: key(pm_now_seg())
                    not in (pm_p, None),
                    "PinMe's region to move",
                    guest=6 * os88marty.GUEST_PACE)
            except os88marty.MartyError:
                pass                        # ...press again
            done(m)
            if key(pm_now_seg()) not in (pm_p, None):
                break

        pm_now = pm_now_seg()
        if pm_now is None:
            print("  3 the region moved         the PinMe window is GONE or "
                  "its title is unreadable - which is what a W_SEG the move "
                  "did not fix looks like from out here")
            print("VERDICT: 1 PROBLEM(S)")
            return 1
        nreloc = u16(bss(m, pm_now, PM_NRELOC))
        moved = key(pm_now) != pm_p
        if not mega:
            print("  3 the region MOVED         %s"
                  % ("%04x -> %04x, pm_reloc called %d time(s)"
                     % (pm_seg, pm_now, nreloc) if moved and nreloc else
                     "NO (%04x, pm_reloc %d) <-- a declared, restartable, "
                     "PARKED worker's region was still pinned"
                     % (pm_now, nreloc)))
            bad += not (moved and nreloc)
        else:
            # KERN_MEGA (KERN-MEGA-MEMORY-PLAN MC7.4): a protected-mode move
            # REBASES the region's selectors and calls no proc - every
            # holder, the worker's own frame included, names the selector -
            # so "pm_reloc was called" becomes "it was NOT", heapfrag check
            # 11's arm, and the move is read off the paragraph
            print("  3 the region MOVED         %s"
                  % ("%04x -> %04x, pm_reloc called %d time(s), as a rebase "
                     "calls none" % (pm_p, key(pm_now), nreloc)
                     if moved and not nreloc else
                     "NO (%04x, pm_reloc %d) <-- %s"
                     % (key(pm_now), nreloc,
                        "a proc was CALLED under protected mode" if moved
                        else "a declared, restartable, PARKED worker's "
                        "region was still pinned")))
            bad += not (moved and not nreloc)

        nstart1 = u16(bss(m, pm_now, PM_NSTART))
        if not mega:
            print("  4 the worker was RE-ENTERED %s"
                  % ("entered %d -> %d" % (nstart0, nstart1)
                     if nstart1 > nstart0 else
                     "NO (%d -> %d) <-- the region moved and the worker was "
                     "left standing on a stack that names the old segment"
                     % (nstart0, nstart1)))
            bad += not nstart1 > nstart0
        else:
            # ...and the worker is NOT re-entered: its parked frame names the
            # region by SELECTOR, which the rebase has already aimed at the
            # new bytes, so it resumes where it parked (sch_wk_restart is
            # mem_region_reloc's, which a protected-mode move does not run)
            print("  4 the worker RESUMED       %s"
                  % ("in place, entered %d -> %d" % (nstart0, nstart1)
                     if nstart1 == nstart0 else
                     "NO (%d -> %d) <-- it was restarted, which nothing on "
                     "kern_mega's protected-mode move does"
                     % (nstart0, nstart1)))
            bad += nstart1 != nstart0

        t0 = u16(bss(m, pm_now, PM_NTICK))
        try:                        # its next loop, or what an idle box's
            os88marty.until(        # four seconds gave it of none
                m, lambda _: u16(bss(m, pm_now, PM_NTICK)) > t0,
                "the worker to loop", poll=0.05,
                guest=4 * os88marty.GUEST_PACE)
        except os88marty.MartyError:
            pass
        t1 = u16(bss(m, pm_now, PM_NTICK))
        print("  5 ...and it is RUNNING     %s"
              % ("loop %d -> %d" % (t0, t1) if t1 > t0 else
                 "NO (%d -> %d) <-- the frame was rebuilt and the scheduler "
                 "never resumed it: the machine is one worker short and "
                 "nothing else would say so" % (t0, t1)))
        bad += not t1 > t0

        print("VERDICT:", "OK" if not bad else "%d PROBLEM(S)" % bad)
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
