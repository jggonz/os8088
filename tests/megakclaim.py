#!/usr/bin/env python3
"""kern_mega: a KERNEL claim that is not a cache goes above 1MB too
(SPEC.md 50.6.14)

    python3 tests/megakclaim.py               16MB: the claim is in the POOL
    OS88_BOCHS_MEGS=1 python3 tests/megakclaim.py
                                              1MB: no pool, so CONVENTIONAL

Until SPEC.md 50.6.14 the kernel's claims went above 1MB only from a list
(`mem_hitag`: the raise caches, the menu save-under, the icon store, the FAT
windows, the clipboard, the shortcuts' table and a mounted image's runs), and
every other claim was conventional whether it had to be or not. The list is
inverted now: every claim under a kernel tag is the pool's first, and what
must be below 1MB asks `mem_claim_lo_x` and says why.

THE SUBJECT is the association cache's claim (`MEM_K_ASC`, SPEC.md 54.7):
never on the list, an ordinary data claim read by `dsk_read_chain` (which
bounces a selector above 1MB, KERN-MEGA-PLAN item 85) and walked by offset -
and made at every MOUNT, by the icon harvest (`asc_use_x`), which is a
moment a row can make happen: open B:'s Disk window. The claim lives one
call (asc_use frees it before it returns), so the row does not look for it
afterwards: it STOPS the guest at `asc_use_x.claimed`, the instruction after
the claim is stored, and reads DX there - the selector - and its descriptor.

  16MB  the descriptor's base is at or above 1MB (the pool's): the claim
        came off `mega_claimkf`, the pool's one claim body.
  1MB   no pool: the claim is CONVENTIONAL (a base under 1MB) and the open
        still finishes - the refusal is the heap's, never the claim's.

Both legs then let the Disk window open and require it to: a claim the
association code could not use would be a broken listing, not a pass.

THE FAILING CASE (docs/WRITING-TESTS.md 1): put `mem_hitag`'s gate back -
`jmp .low` for any tag but the caches in `mem_claim_x`'s kern_mega arm - and
the 16MB leg reads a base under 1MB. Seen red when the row was written.
"""
import os
import sys

os.environ.setdefault("OS88_MEGA", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import os88ui          # noqa: E402
import os88geom as geom  # noqa: E402

MEGS = int(os.environ.get("OS88_BOCHS_MEGS", "16"))
ONE_MB = 0x100000
fails = []

with os88ui.boot("build/os8088-360.img", apps="build/apps360.img",
                 machine="os8088_xt_vga") as ui:
    m = ui.m
    x, y = geom.drive_pt(m, "B", m.sym)
    m.bp_exec("asc_use_x.claimed")
    ui.mo.dblclick(x, y, settle=0)
    if not m.wait_stop(guest=60):
        print("\nFAIL  no stop at asc_use_x.claimed in 60 guest seconds: "
              "opening B: did not mount it, or the association cache's "
              "claim was refused")
        sys.exit(1)
    dx = m.regs()["dx"]
    d = m.selector(dx)
    m.bp_exec()
    m.run()
    if not d:
        fails.append("DX = %04X at the claim names no descriptor" % dx)
    else:
        base = d[0]
        where = "above 1MB" if base >= ONE_MB else "conventional"
        print("megakclaim: %dMB, MEM_K_ASC's claim %04X based at %06X - %s"
              % (MEGS, dx, base, where))
        if MEGS > 1 and base < ONE_MB:
            fails.append("the association cache's claim is CONVENTIONAL "
                         "(%06X) on a %dMB machine: a kernel claim that is "
                         "not on the old cache list did not go to the pool "
                         "(SPEC.md 50.6.14)" % (base, MEGS))
        if MEGS == 1 and base >= ONE_MB:
            fails.append("a 1MB machine has no pool, yet the claim is at "
                         "%06X" % base)
    try:
        ui._wait(lambda: any(ui.fs_of(w) == (1, 0, 1)
                             for w in ui.windows() if w.visible),
                 "B:'s Disk window to open after the claim", 60)
    except os88ui.UIError as e:
        fails.append("B:'s Disk window did not open: %s" % e)

for f in fails:
    print("FAIL  " + f)
if fails:
    sys.exit(1)
print("megakclaim: OK")
