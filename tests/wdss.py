#!/usr/bin/env python3
"""Cooperative mode's watchdog keeps its period across a FOREIGN SS (SPEC.md
8.2, 8.5).

    make build/wdstk.o88 && python3 tests/wdss.py [--machine M]

In cooperative mode `sch_isr` counts `[sch_hold]` DOWN and falls into
`sch_switch` when it reaches 0. `sch_switch` refuses to switch on any SS that
is not LOW_SEG (8.5) - WIN16 programs (124.2) and DOS programs (96.4.1) live
on such a stack - and before the fix it took that refusal BEFORE re-arming
the budget, so the counter stayed at 0, the next tick wrapped it to 255 and the
next watchdog attempt came 256 ticks (~14 s) later instead of SCH_WD_TICKS
(~1 s). A cooperative task that spends most of its time on a foreign stack was
then pre-empted ~14 times less often than the contract says.

tests/wdstk makes the case: a task that never yields, alternating 6 ticks on
its own segment's stack with 2 on LOW_SEG, for 600 ticks. This row sets
[sch_coop] and arms a breakpoint at `sch_isr.wd` (every watchdog attempt),
reading [ticks] and the guest's cycle counter at each, and SS - LOW_SEG means
the attempt could switch.

Two readings:

  1. the GAP between consecutive attempts, in ticks: at most SCH_WD_TICKS plus
     the slack of a switch that succeeded (other tasks run, then the budget
     starts again). A refused attempt that does not re-arm reads 256;
  2. at least one attempt on each kind of stack, or the window proved nothing.

VERIFIED TO FAIL with the re-arm back below the SS test: see the commit that
added this row for the readings.
"""
import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                             # noqa: E402
import os88marty                                             # noqa: E402
import os88sym                                               # noqa: E402
import os88ui                                                # noqa: E402

MACHINES = ("os8088_5150_herc_gla",)
ICA = 0x4F0                 # 0040:00F0, the BIOS's intra-application area
WD = 18                     # SCH_WD_TICKS
SLACK = 12                  # ticks other tasks may hold after a real switch


def run(machine, image, apps):
    os88build.plain().apply()
    S = os88sym.linear
    low = os88sym.equates().get("LOW_SEG")
    wd = os88sym.equates().get("SCH_WD_TICKS", WD)
    at_wd = S("sch_isr.wd")
    a_ticks, a_coop, a_hold = S("ticks"), S("sch_coop"), S("sch_hold")
    bad = []
    with os88ui.boot(image, apps=apps, machine=machine, quick=True) as ui:
        ui.still(0)
        m = ui.m
        m.write(ICA, b"\0\0")
        ui.path("B:/APPS")
        hits = []

        def hit(mm, rec):
            r = rec.get("regs") or {}
            t = mm.read(a_ticks, 2)
            hits.append((t[0] | t[1] << 8, int(mm.status().get("cycles", 0)),
                         r.get("ss", r.get("SS"))))

        m.pause()
        m.write(a_hold, bytes([wd]))        # sched_mode_set's two stores
        m.write(a_coop, b"\1")
        m.go()
        with os88marty.bp_trace(m, at_wd, regs=True, on_hit=hit):
            ui.open("WDSTK.O88", expect=None)
            os88marty.until(m, lambda mm: mm.read(ICA, 1) == b"W",
                            "WDSTK's window", limit=120.0)
            peak = [0]

            def done(mm):               # ...and the budget's highest reading
                peak[0] = max(peak[0], mm.read(a_hold, 1)[0])
                return mm.read(ICA, 1) == b"D"
            os88marty.until(m, done, "WDSTK's window to close", limit=300.0)
        hold = peak[0]
        m.pause()
        m.write(a_coop, b"\0")
        m.go()
    on_low = [h for h in hits if h[2] == low]
    gaps = [(b[0] - a[0]) & 0xFFFF for a, b in zip(hits, hits[1:])]
    cyc = [b[1] - a[1] for a, b in zip(hits, hits[1:])]
    print("   %s: %d watchdog attempts, %d on LOW_SEG (could switch), %d on "
          "the foreign stack; gaps in ticks %s; widest %s cycles (%.2f s at "
          "4.77 MHz); [sch_hold] read as high as %d"
          % (machine, len(hits), len(on_low), len(hits) - len(on_low),
             sorted(set(gaps)), max(cyc) if cyc else "-",
             (max(cyc) if cyc else 0) / 4772727.0, hold))
    if len(hits) < 2:
        bad.append("fewer than two watchdog attempts in a 600-tick window")
    if not on_low or len(on_low) == len(hits):
        bad.append("the attempts did not land on both kinds of stack - the "
                   "row proved nothing")
    wide = [g for g in gaps if g > wd + SLACK]
    if wide:
        bad.append("%d watchdog gap(s) wider than %d ticks: %s - a refused "
                   "attempt on a foreign SS did not re-arm [sch_hold]"
                   % (len(wide), wd + SLACK, sorted(wide)))
    if hold > wd:
        bad.append("[sch_hold] read %d during the window, above "
                   "SCH_WD_TICKS: it wrapped" % hold)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default="build/os8088-360.img")
    ap.add_argument("--apps", default=os.path.join(tempfile.gettempdir(),
                                                   "wdss.img"))
    ap.add_argument("--machine", action="append")
    a = ap.parse_args()
    os88marty.scratch_disk(a.apps, "APPS:build/wdstk.o88")
    bad = []
    for mach in a.machine or MACHINES:
        bad += ["%s: %s" % (mach, b) for b in run(mach, a.image, a.apps)]
    for b in bad:
        print("wdss: " + b)
    if bad:
        sys.exit("wdss: FAILED")
    print("wdss: every watchdog attempt came within SCH_WD_TICKS of the last, "
          "refused on a foreign stack or not")
    return 0


if __name__ == "__main__":
    sys.exit(main())
