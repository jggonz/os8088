#!/usr/bin/env python3
"""Do the rain and Digital Rain savers leave NOTHING behind? (SPEC.md 79.5.13,
79.5.14)

    make && python3 tests/rainsave.py

Two checks, and the first has already been the failure it looks for:

  1. **No litter.** Every one of these modes erases by REPLACING: a drop's
     band covers what it left last frame as well as what it puts down now
     (svrain.inc), and a Digital Rain column blanks the cell its tail leaves
     (svmatrix.inc). So the picture's lit-pixel count has a ceiling - the
     drops alive times what each one lights - and a mode whose erase misses
     anything climbs through it, because whatever is missed is never visited
     again. Measured while the modes were written, two different misses:
     rain's newborn drops banked an empty rect, so the landing never took
     the last streak off (461 -> 1,106 lit over 16 s), and the splash read
     its frame number out of a register the band address had overwritten,
     so every drop stopped after the splash's FIRST frame and left the crown
     standing (616 -> 1,275). Both read as "a busier picture" in a single
     screenshot. So the count is sampled across 20 guest seconds and the
     last ten may not outgrow the first four by half: a healthy mode holds
     steady (CGA rain 195-274, wind 181-252; the wind swings most, 1.4x on
     a Hercules, with the gusts), and litter climbs - the splash bug put
     back measured 561 -> 1,416 on CGA and 717 -> 1,735 on a Hercules. It
     slows as new litter lands on old, which is why the reference is the
     OPENING and not the first half: against the first half's peak the same
     run passed.

  2. **Hercules' reserved strip stays dark** (SPEC.md 79.5.10) - the right
     SV_HEDGE pixels, which every mode leaves unlit - while the 56 columns
     just before it DO light at least once over the run, so a mode that never
     went near the edge cannot pass as a dark strip. Looked at every quarter
     second, because a single wind streak crosses those columns in a frame
     or two.

On MartyPC because the 1bpp cards' memory decodes exactly (os88marty.vram)
and guest time is cycles. Nothing is timed.
"""
import sys, os, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty                                            # noqa: E402

MODES = [("rain", 32), ("wind", 64), ("matrix", 128)]
HZ = 4772727.0
HEDGE = 8                   # SV_HEDGE
NEAR = 64                   # ...and the columns before it that must light:
                            # Digital Rain runs ~24 streams over 89 columns,
                            # so its LAST one can sit out 20 s (measured, once)
SAMPLES = 10                # ...2 guest seconds apart
GROWTH = 1.5                # the late half's peak over the early half's, at most
STRIPK = 8                  # the strip looks this often between: the wind's
                            # dozen drops on a Hercules crossed the 8 columns
                            # before it in none of ten 2-second snapshots


def start(m, bit):
    os88marty.no_saver(m)
    m.key("Escape")
    os88marty.pace(m, 0.5)
    m.write(m.sym("ss_modes"), bytes([bit]))
    m.write(m.sym("ss_secs"), b"\xff")          # one long turn: no re-pick
    m.write(m.sym("ss_idle"), b"\x1c\x00")      # ~1.5s of idle
    m.key("Space")
    try:
        os88marty.until(m, lambda mm: mm.read(mm.sym("blk_sv"), 1)[0] == 1,
                        "the saver to start", poll=0.05, limit=60)
    except os88marty.MartyError:
        return False
    os88marty.quiesce(m, lambda: m.disk().get("reads"), guest=0.5, stable=2,
                      what="the overlay read")
    return True


def stop(m):
    m.run()                                     # advance() leaves it paused
    m.write(m.sym("ss_idle"), b"\x00\x40")
    m.key("Space")
    try:
        os88marty.until(m, lambda mm: mm.read(mm.sym("blk_sv"), 1)[0] == 0,
                        "the session to end", poll=0.05, limit=30)
        os88marty.ui_done(m, "the desktop to come back")
    except os88marty.MartyError:
        pass                                    # the next start says so


def full_saver(image):
    """SPEC.md 79.5.15: the 360KB system disks carry the FIVE-mode SAVER.DRV
    and this row runs all eight, so it boots a scratch copy of the disk with
    the full build/saver.drv put back (os88fat.swapped_copy)."""
    import tempfile
    import os88fat
    return os88fat.swapped_copy(image, "SAVER.DRV",
                                os.path.join(os.path.dirname(os.path.abspath(
                                    __file__)), "..", "build", "saver.drv"),
                                tempfile.mkdtemp(prefix="fullsaver"))


def run(a, machine, card, strip):
    bad = 0
    with os88marty.launch(a.image, apps=a.apps, machine=machine, boot=False,
                          saver=True, card=card) as m:
        m.run()
        os88marty.kernel_up(m)
        for name, bit in MODES:
            if not start(m, bit):
                print("  %-7s %-5s NEVER STARTED <-- WRONG" % (card, name))
                bad += 1
                continue
            lits = []
            dirty = near = 0
            k = STRIPK if strip else 1
            for i in range(SAMPLES * k):
                m.advance(cycles=int(2 * HZ / k))
                w, h, rows = m.vram(card)
                if i % k == k - 1:
                    lits.append(sum(sum(r) for r in rows))
                if strip:
                    dirty += sum(1 for r in rows if any(r[w - HEDGE:w]))
                    near += sum(1 for r in rows if any(r[w - NEAR:w - HEDGE]))
            stop(m)
            early = max(lits[:2])               # the first four seconds...
            late = max(lits[SAMPLES // 2:])     # ...against the last ten
            ok = min(lits) > 10 and late <= GROWTH * early + 40
            print("  %-7s %-6s lit %s  early %d late %d %s"
                  % (card, name, lits, early, late,
                     "" if ok else "<-- WRONG: it draws nothing, or it "
                     "LITTERS (SPEC.md 79.5.13)"))
            bad += not ok
            if strip:
                ok = dirty == 0 and near > 0
                print("  %-7s %-6s strip: %d row-samples lit in it, %d in the "
                      "56 columns before %s"
                      % ("", "", dirty, near,
                         "" if ok else "<-- WRONG (SPEC.md 79.5.10)"
                         if dirty else "<-- the mode never reached the "
                         "edge, so a dark strip proves nothing"))
                bad += not ok
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default="build/os8088-360.img")
    ap.add_argument("--apps", default="build/apps360.img")
    a = ap.parse_args()
    a.image = full_saver(a.image)        # SPEC.md 79.5.15: all eight modes
    os.chdir(ROOT)
    bad = run(a, "os8088_5150_cga_gla", "cga", False)
    bad += run(a, "os8088_5150_herc_gla", "herc", True)
    print("rainsave: %d finding(s)" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
