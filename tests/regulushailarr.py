#!/usr/bin/env python3
"""regulushailarr - Regulus Run: A STATION HAILS AN ARRIVAL (REGULUS-SPEC
17.12, *The hails*) on the emulated XT's VGA, a real run from NEW RUN.

The owner (2026-12-09): "I am not getting hailed approaching a station (The
message on the bar and ring) (I have to hail them)". An in-system jump's
ARRIVAL is the NAV tick that writes HERE - and that tick leaves NAV in
NM_DROP (nv_dropout). SCR's nv_hupd raised the hail when HERE changed and,
in the same frame, dropped it again because the mode was >= NM_SPOOL ("a
spool begins"): no station ever hailed a jump's arrival, only the flight's
start did (mode AREA there).

  1. NEW RUN 2A17 docked at LOCKSIDE (POI 2, greeted by the docking), the
     arrival's pages past, LEAVE;
  2. the system map, J to the system's OTHER station (POI 4, never docked
     at, so not greeted): on the arrival, within 6 s of the guest's clock,
     the message line reads `<its name> C:ANSWER` and the hail is SCR's
     (nv_hk the station's TK_HAIL, raised) - red before the fix: the line
     stays on the selection's `<NAME> STN 0K`;
  3. the map, J back to LOCKSIDE, which HAS hailed you this run (docked):
     no hail on the arrival (20.7's greet bit still answers).

HAILSHOTS=dir keeps the screens.

    python3 tests/regulushailarr.py [--machine os8088_5150_cga_gla]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
NVK_STATION = 4
RRT_TK_HAIL = 3          # (build/rrgen/rrtext.inc)
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulushailarr: FAIL " + msg, flush=True)
    return cond


def note(mm, p):
    seg = p.block()["segs"]["SCENE"]
    return bytes(mm.read((seg << 4) + K["RRSI"] + K["RRSI_NOTET"], K["RRSI_NOTEN"]))


def shot(m, tag, name):
    d = os.environ.get("HAILSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def jump_to(m, p, tag, target, npoi):
    """jump1 until NAV is HERE at `target`: a jump an INTERCEPTION ends
    short of it (the CGA's timing meets a WREN on the way at this seed)
    waits out the contact - up to 90 s of the guest's - and engages again"""
    for _ in range(3):
        name = jump1(m, p, tag, target, npoi)
        if NK.nav_now(m, p).here == target:
            return name
        print("regulushailarr: %s: the jump to %d ended short (an interception); "
              "the contact waited out" % (tag, target), flush=True)
        M.until(m, lambda mm: not NK.nav_now(mm, p).flags & N.NVF_CONTACT,
                "the contact to go", guest=90.0)
    check(False, "%s: three jumps to POI %d, none arrived" % (tag, target))
    sys.exit(1)


def jump1(m, p, tag, target, npoi):
    """M, Down to `target` (the map's list starts at the selection, else
    HERE), J (Enter off the CGA), the jump to its end -> the selection's
    name the message line showed on the way (`<NAME> STN nK`)"""
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0
            and NK.nav_now(mm, p).mode == N.NM_AREA
            and not NK.nav_now(mm, p).flags & N.NVF_CONTACT, "the drive to charge", guest=30.0)
    nv = NK.nav_now(m, p)
    start = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
    NK.key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    for _ in range((target - start) % npoi):
        NK.key(p, "ArrowDown", "Down: the map's choice")
    p.wait_ticks(4)
    NK.key(p, "KeyJ" if tag == "cga" else "Enter", "engage")
    M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
            "the map's J to spool", guest=10.0)
    check(NK.nav_now(m, p).dest == target, "%s: the map's J bound for %d, not %d"
          % (tag, NK.nav_now(m, p).dest, target))
    box = {}

    def arrived(mm):
        t = note(mm, p)
        if b" STN " in t:
            box["name"] = t.split(b" STN ")[0]
        return NK.nav_now(mm, p).mode == N.NM_AREA
    M.until(m, arrived, "the jump to end", guest=120.0, poll=0.05)
    return box.get("name")


def hail_within(m, p, guest):
    box = {}

    def hailed(mm):
        box["t"] = note(mm, p)
        return b"C:ANSWER" in box["t"]
    try:
        M.until(m, hailed, "a hail on the message line", guest=guest)
    except M.MartyError:
        pass
    return box.get("t", b"")


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    machine = (sys.argv[sys.argv.index("--machine") + 1] if "--machine" in sys.argv
               else "os8088_xt_vga")
    tag = "cga" if "cga" in machine else ("herc" if "herc" in machine else "vga")
    hk = RG.bss_off("build/rrscr.lst", r"mov \[nv_hk\], bx")
    said = RG.bss_off("build/rrscr.lst", r"mov byte \[nv_hsaid\], 1")
    SP, SH = RG._maps()
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        home = RG.run_block(m, p)[9] - 1
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)             # (no interception's draw: the row is
                                        # about arrivals at stations)
        npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
        pois = RG.state_read(m, p, K["RRST_SYS"] + 16, 16 * npoi)
        other = [i for i in range(npoi) if i != home and pois[16 * i + 5] == NVK_STATION]
        if not check(other, "%s: NEW RUN 2A17's first system has no second station "
                     "(kinds %r): the row's premise moved" % (tag, list(pois[5::16]))):
            sys.exit(1)
        far = other[0]
        # 2. THE ARRIVAL at a station not greeted: its hail
        name = jump_to(m, p, tag, far, npoi)
        t = hail_within(m, p, 6.0)
        p.wait_ticks(20)                # (the line on the glass: VID's next
                                        # bar, up to ~10 ticks on VGA)
        shot(m, tag, "arrived-%d" % far)
        hkv = RG.scr_read(m, p, hk, 2) + RG.scr_read(m, p, said, 1)
        check(name and t.startswith(name + b" C:ANSWER") and hkv[0] == RRT_TK_HAIL
              and hkv[1] == far and hkv[2] == 1,
              "%s: the jump's arrival at %r (POI %d, not greeted): the message line %r, "
              "SCR's hail %r (want '<NAME> C:ANSWER', the station's hail raised - "
              "nv_hupd dropped it in the arrival's NM_DROP)" % (tag, name, far, t, hkv.hex()))
        # 3. THE ARRIVAL at a station that has hailed you: none
        name = jump_to(m, p, tag, home, npoi)
        t = hail_within(m, p, 4.0)
        p.wait_ticks(20)
        shot(m, tag, "arrived-home")
        check(b"C:ANSWER" not in t, "%s: the arrival at %r (POI %d, greeted by the docking) "
              "raised a hail: %r" % (tag, name, home, t))
    if FAILS:
        print("regulushailarr: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulushailarr: OK - %s: a station hails a jump's arrival, a greeted one does not" % tag)


if __name__ == "__main__":
    main()
