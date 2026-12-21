#!/usr/bin/env python3
"""regulusholdrace - Regulus Run's PICK-UP AND HOLD RACE by a real run (the
row `regulus-hold-race`; REGULUS-SPEC 19.10.8, 2026-12-16) on the emulated
5150's lone Hercules (the owner's) and the XT's VGA.

The owner's report (pc5150 on 86Box, Hercules, twice): "slowly moving
forward. Pressed R. Debris field collected. It had just disappeared when I
collect the pod. The pod message showed up. I pressed I. Freeze." The
freeze did not reproduce here (MartyPC and 86Box's pc5150, ~300 sweeps of
the gaps below); what the sequence DID show is the race this row pins - the
field's drop on the tick after SCR's pick-up moved the pod down a place,
FLT's link dropped the place the pick named (empty), the pod stood and SCR
took its cargo a second time.

A NEW RUN (2A17, the WREN), the home station LEFT; then:

  A. THE RACE, deterministic: at SCR's frame entry (a breakpoint: the tick
     of that frame has run) thing 0 is made a debris field whose last
     load's animation has ended - FLT's next tick drops it - and thing 1 a
     kill's pod the ship is inside, stopped. SCR takes the pod (CARGO
     TAKEN, RRSL_PICK 2); FLT's next tick drops the field, then the pick.
     Then I after 0, 1, 3 and 6 ticks: the HOLD opens and its frames run
     (no freeze), the hold has the pod's cargo ONCE (rrship.kill_cargo's
     count; RED, before the fix: twice) and no thing stands after it;
  B. THE OWNER'S SEQUENCE: a kill's field 80 m ahead and its pod just
     behind it, the ship at a crawl; R takes the field's last load and the
     ship runs into the pod as the field goes (three spacings across the
     window); I 2 ticks after CARGO TAKEN: the HOLD opens and runs, the
     cargo once.

    python3 tests/regulusholdrace.py [herc|vga ...]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import os88build                                            # noqa: E402
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import reguluspod as RPOD                                   # noqa: E402
import regulussalv as SV                                    # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
Q = RPOD.Q
MACHINES = (("herc", "os8088_5150_herc_gla"), ("vga", "os8088_xt_vga"))
FAILS = []
NK.FAILS = FAILS
RG.FAILS = FAILS
RPOD.FAILS = FAILS
SV.FAILS = FAILS
TSEED = 0x1234


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusholdrace: FAIL: " + msg, flush=True)
    return cond


def pod_rec(z, flags=0):
    th = S.Rec(S.THING)
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_POD, flags, 1, 0
    th.tloot, th.tmodel = 0x80 | 2, S.MDL_POD
    th.trad, th.tseed = S.POD_RAD, TSEED
    th.T = [0, 0, z << 8]
    th.trange = z
    return th


def rec_bytes(th):
    b = bytearray()
    S._pack_into(b, th, S.THING)
    return bytes(b)


def sc_frame():
    import re
    L = open(os88build.at("build/rrscr.lst"), errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)sc_frame:", ln):
            for l2 in L[i:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError("sc_frame")


KC = R.kill_cargo(TSEED, 0x80 | 2, 1)       # (the item, the count)


def units(m, p, item):
    return sum(c for it, c in RPOD.hold_of(RPOD.run_part(m, p)) if it == item)


def clear(m, p, hold0):
    st = p.block()["segs"]["STATE"] << 4
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + Q["FS_thing"], bytes(2 * Q["FST_SIZE"]))
    finally:
        m.run()
    RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), hold0)
    p.wait_ticks(40)


def hold_open(m, p, tag, what, delay, u0):
    """CARGO TAKEN on the line: I after `delay` ticks - the HOLD opens and
    its frames run, the cargo once; I closes. -> ok"""
    try:
        M.until(m, lambda mm: b"CARGO TAKEN" in RG.note(mm, p), "CARGO TAKEN", guest=10.0,
                poll=0.002)
    except M.MartyError:
        return check(False, "%s: %s: no CARGO TAKEN: note %r, things %r" % (
            tag, what, RG.note(m, p), RPOD.things(m, p)))
    t = p.ticks()
    while p.ticks() - t < delay:
        pass
    m.key("KeyI")
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 15.0)
        f0 = p.block()["frames"]
        p.wait(lambda d: d["frames"] > f0 + 4, "the HOLD's frames", 10.0)
    except (M.MartyError, rrprobe.ProbeError) as e:
        return check(False, "%s: %s: I %d ticks after CARGO TAKEN: %s (mode %d)"
                     % (tag, what, delay, e, p.block()["mode"]))
    got = units(m, p, KC[0])
    ok = check(got == u0 + KC[1], "%s: %s, I after %d ticks: item %d x%d in the hold (want "
               "%d: the pod's %d ONCE)" % (tag, what, delay, KC[0], got, u0 + KC[1], KC[1]))
    m.key("KeyI")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 15.0)
    p.wait_ticks(6)
    th = RPOD.things(m, p)
    ok &= check(not any(t["kind"] for t in th) and units(m, p, KC[0]) == u0 + KC[1],
                "%s: %s: after the HOLD things %r, item %d x%d (want none standing, the "
                "cargo once)" % (tag, what, th, KC[0], units(m, p, KC[0])))
    return ok


def race(m, p, tag, delay, hold0):
    """A. the race, at SCR's frame entry"""
    u0 = units(m, p, KC[0])
    st = p.block()["segs"]["STATE"] << 4
    done = SV.a_kill_field(0, 160, tage=200)      # the last load's animation over
    seg = p.block()["slots"]["M3"][0]
    m.breakpoints([{"type": "execseg", "seg": seg, "off": sc_frame()}])
    try:
        M.until(m, lambda mm: mm.stopped(), "SCR's frame", guest=10.0)
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + Q["FS_thing"], rec_bytes(done) + rec_bytes(pod_rec(0, S.TF_IN)))
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.breakpoints([])
        m.run()
    return hold_open(m, p, tag, "A (the field dropped as the pod is taken)", delay, u0)


def owner(m, p, tag, D, hold0, speed=400):
    """B. R at a kill's field, its pod D hu past it, the ship at a crawl"""
    u0 = units(m, p, KC[0])
    st = p.block()["segs"]["STATE"] << 4
    fld = SV.a_kill_field(S.TF_SALV | ((S.salv_loads(SV.a_kill_field(0, 160)) - 1) << 3), 160)
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + Q["FS_thing"], rec_bytes(fld) + rec_bytes(pod_rec(160 + D)))
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.run()
    if not SV.offer(m, p, b"R:SALVAGE DEBRIS", tag, guest=10.0):
        return False
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", speed))
    finally:
        m.run()
    NK.key(p, "KeyR", "R: the field's load")
    return hold_open(m, p, tag, "B (R, the pod %d hu past the field)" % D, 2, u0)


def one(tag, machine):
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(9)
        RG.nr_pages(m, p, "TITLE: NEW RUN")
        p.wait_ticks(2)
        m.key("Enter")
        if RG.fly_run(m, p, tag, 0x2A17, None) is None:
            return
        p.wait_ticks(8)
        RG.calm(m, p, None)
        hold0 = RG.state_read(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), 2 * R.CELLS)
        n = 0
        for delay in (0, 1, 3, 6):
            n += race(m, p, tag, delay, hold0)
            clear(m, p, hold0)
        for D in (-8, -4, 0):
            n += owner(m, p, tag, D, hold0)
            clear(m, p, hold0)
        print("regulusholdrace: %s: %d of 7 pick-ups then I: the HOLD opened and ran, the "
              "cargo taken once" % (tag, n), flush=True)


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    want = sys.argv[1:] or [t for t, _ in MACHINES]
    for tag, machine in MACHINES:
        if tag in want:
            try:
                one(tag, machine)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusholdrace: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusholdrace: OK")


if __name__ == "__main__":
    main()
