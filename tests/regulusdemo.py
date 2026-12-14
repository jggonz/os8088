#!/usr/bin/env python3
"""regulusdemo.py - REGULUS RUN's ATTRACT DEMO from an IDLE title, on the
composing adapters (REGULUS-SPEC 15.3, 23.19.13; the row `regulus-demo-idle`).

    python3 tests/regulusdemo.py [cga|herc ...]     (default: both)
    RRDEMO_APPS=<dir>/regulus360.img python3 tests/regulusdemo.py
                                    (a private tree's game disk: the red arm)

On the CGA 5150 and a lone Hercules (the _gla twins), boot, open REGULUS,
Enter through the door and leave the TITLE alone: no key at all, until its
20 s (728 ticks) start the DEMO by themselves (15.2's table). Then, on the
guest's own clock (RRDB_TICKS), the demo must RUN: about three seconds of
it with the mode still DEMO, no RRDB_ERR, and the frame counter climbing.
Then Esc: the TITLE again. 15.3 (2026-12-14): the title has TWO demos and
plays them in turn - so it is left alone a second time, and the second
DEMO's start state (STATE's RRST_RSTART, what sh_demo_go loaded) must be
the OTHER recording's: the first start is fighter-gunship-s7-person.rrc's,
the second kite-raider-s7-person.rrc's (RED by construction: a SHL that
always unpacks one stream loads the first file's start twice).

The bug it holds (23.19.13, 062fbe927): rr_npool tested NAV's LINK, which
rr_blink writes for an image M2 only HOLDS; the demo's mode row leaves M2 as
it is, so nv_enter ran on an unbound context block and nv_svc far-called
through a zero RRC_SVC - the machine went into the weeds a moment after the
demo started, and its ticks and frames stopped. A key pressed on the title
(regulus-title's path is O, Esc, then idle) is not this row's path: only a
title nobody touched, which is what a machine left on a desk does.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)
os.chdir(REPO)
import os88ui            # noqa: E402
import os88marty as M    # noqa: E402
import rrprobe           # noqa: E402
import rrsim             # noqa: E402

K = rrprobe.K
APPS = os.environ.get("RRDEMO_APPS", "build/regulus360.img")
MACHINES = {"cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla"}
RUN_TICKS = 110          # ~3 s of the demo (Regulus ticks are 36.4 Hz)
MIN_FRAMES = 8           # the demo draws ~11 fps on the XT (REGULUS-SPEC 23)
FAILS = []
DEMOS = ("fighter-gunship-s7-person.rrc", "kite-raider-s7-person.rrc")   # (15.3: in turn)


def demo_start(m, p):
    """-> the start state the running demo was loaded from (STATE's
    RRST_RSTART, rrsim.START_SIZE bytes), read paused and compactor-idle"""
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return bytes(mm.read((seg << 4) + K["RRST_RSTART"], rrsim.START_SIZE)) if seg else b""
    return M.heap_read(m, rd, "the Regulus STATE segment")


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def where(m, p):
    """CS:IP and the block, for a report of a demo that stopped"""
    try:
        r = m.regs()
        cs = "CS:IP %04X:%04X SS %04X" % (r.get("cs", 0), r.get("ip", 0), r.get("ss", 0))
    except Exception as e:      # noqa: BLE001 - the report only
        cs = "(no registers: %s)" % e
    try:
        return cs + "\n" + p.text()
    except Exception as e:      # noqa: BLE001
        return cs + "\n(the block unreadable: %s)" % e


def one(ad):
    with os88ui.boot("build/os8088-360.img", apps=APPS,
                     machine=MACHINES[ad], quick=True, verbose=False) as ui:
        m = ui.m
        w = ui.path("B:/REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 30.0)
        starts = [rrsim.parse_rrc(open(os.path.join(REPO, "tests", "regulus", f), "rb")
                                  .read())["start"] for f in DEMOS]
        for n in range(2):
            if not demo(ad, m, p, n, starts):
                return


def demo(ad, m, p, n, starts):
    """The idle title's demo number `n` (0, 1): it starts, its start state is
    DEMOS[n]'s, it runs ~3 s, and Esc gives the title back. -> carry on."""
    # no key from here: the title's own 728 ticks start the demo
    try:
        d0 = p.wait(lambda d: d["mode"] == K["RRMO_DEMO"],
                    "the attract DEMO from an idle title", 40.0)
    except M.MartyError as e:
        check(False, "%s: the demo never started: %s\n%s" % (ad, e, where(m, p)))
        return False
    check(True, "%s: the idle title started DEMO %d (tick %d)" % (ad, n + 1, d0["ticks"]))
    got = demo_start(m, p)
    if not check(got == starts[n], "%s: demo %d is %s (the start state loaded: %s)"
                 % (ad, n + 1, DEMOS[n], "it" if got == starts[n] else
                    "%s's" % DEMOS[1 - n] if got == starts[1 - n] else "neither")):
        return False
    try:
        d1 = p.wait_ticks(RUN_TICKS, guest=RUN_TICKS / 36.4 + 10.0)
    except M.MartyError as e:
        check(False, "%s: the demo's clock stopped: %s\n%s" % (ad, e, where(m, p)))
        return False
    fr = d1["frames"] - d0["frames"]
    check(d1["mode"] == K["RRMO_DEMO"] and d1["bracket"] and not d1["err"]
          and fr >= MIN_FRAMES,
          "%s: %d ticks of the demo: mode %d (DEMO %d), err %d, %d frames drawn (>= %d)%s"
          % (ad, d1["ticks"] - d0["ticks"], d1["mode"], K["RRMO_DEMO"], d1["err"],
             fr, MIN_FRAMES, "" if fr >= MIN_FRAMES else "\n" + where(m, p)))
    M.keystroke(m, "Escape")
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"] and d["bracket"],
               "TITLE after the demo", 15.0)
        check(True, "%s: Esc: the TITLE again" % ad)
    except M.MartyError as e:
        check(False, "%s: Esc did not return to the title: %s\n%s" % (ad, e, where(m, p)))
        return False
    return True


def main():
    which = sys.argv[1:] or ["cga", "herc"]
    for ad in which:
        print("regulusdemo: %s (%s)" % (ad, MACHINES[ad]), flush=True)
        one(ad)
    print("regulusdemo: %s" % ("ALL OK" if not FAILS else "%d FAILED" % len(FAILS)))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
