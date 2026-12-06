#!/usr/bin/env python3
"""regulusnavkeys - Regulus Run's way into navigation BY KEYS, the owner's
way, on the emulated 5150 with CGA and the XT with VGA, the game on its own
clock (docs/REGULUS-SPEC.md 5, 17; the session REGULUS-SPEC 17 records "by
keys").

For each machine: boot, open B:/REGULUS.O88, and from then on only keys -

  1. Enter at the window: the door; the title (RRDB_MODE TITLE);
  2. Enter: SETUP; Down, Down to the AREA row; Right until the choice is
     the SYSTEM (FA_DEFAULT -> FA_NPUBLIC, rrsim's numbers); Enter: the
     spine in mode SYSTEM with NAV in slot M2, the scenario RRSNF_SYS, NAV
     at HIGHDOCK (here 3) with the station as the local object, no enemy;
  3. N (held): NAVF_OVERLAY on in the NAV block;
  4. Tab (held, released, again): the selection steps POI by POI (each
     Tab a new one) until it is MERIDIAN - the planet no zone covers from
     HIGHDOCK (rrnav.risk_pct 0), so the arrival is certain whatever seed
     the real clock gave the generator;
  5. J (held): NAV spools (NM_SPOOL), the spine goes to mode JUMP, and with
     no key held the ship ARRIVES: the spine back in SYSTEM, NAV in
     NM_AREA, here = MERIDIAN, the first area item MERIDIAN pinned within
     110 of T_PLANET_NEAR, still no enemy;
  6. Esc, Esc, Esc: SETUP, TITLE, out of the bracket - every slot empty,
     the kernel's [fsx_task] FFh, and the desktop the one before the door:
     on CGA the rendered raster pixel for pixel, on VGA the four planes and
     the card's registers byte for byte (desktop()'s note: MartyPC's VGA
     raster stays 400 lines high there). The CONTROL: in flight the same
     reading differs from the desktop's.

Every assertion reads guest state - the debug block (rrprobe) and the NAV
block in STATE read at a frame's end (the breakpoint
tests/regulusflight.py's scene() uses, so no half-written tick is read) -
never a pixel of the game.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusflight as RF                                  # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SY = N.KESTREL
DEST = next(i for i, p in enumerate(SY["pois"]) if p["name"] == "MERIDIAN")
START = next(i for i, p in enumerate(SY["pois"]) if p["name"] == "HIGHDOCK")
MACHINES = (("cga", "os8088_5150_cga_gla"), ("vga", "os8088_xt_vga"))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusnavkeys: FAIL %s" % msg, flush=True)
    return cond


def fend():
    """The frame loop's end in the spine (regulusflight's scene())."""
    if not hasattr(fend, "off"):
        L = open(os88build.at("build/regulus.lst")).read().split("\n")
        k = next(n for n, ln in enumerate(L)
                 if "call rr_mailbox" in ln and "between frames" in ln)
        while not re.match(r"\s*\d+ ([0-9A-F]{8}) 30C0", L[k]):
            k -= 1
        fend.off = int(re.match(r"\s*\d+ ([0-9A-F]{8})", L[k]).group(1), 16)
    return fend.off


def whole(m, p):
    """STATE as a WHOLE frame left it (a breakpoint at the frame loop's end;
    the game's own clock: the next frame's ticks have not run) -> (the sim
    state, its NAV view, the debug block)."""
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": fend()}])
    try:
        for _ in range(2):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
        d = p.block()
        raw = bytes(m.read(d["segs"]["STATE"] << 4, 8192))
    finally:
        m.breakpoints([])
        m.run()
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, raw[:S.STATE_SIZE])
    st.nav = bytearray(raw[K["RRST_NAV"]:K["RRST_NAV"] + S.nvb()["SIZE"]])
    return st, N.NavView(st.nav), d, raw


def nav_now(m, p):
    """The NAV block, cheaply (a paused read: for WAITING only - every
    assertion takes whole())."""
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return bytes(mm.read((seg << 4) + K["RRST_NAV"], S.nvb()["SIZE"]))
    return N.NavView(bytearray(M.heap_read(m, rd, "the NAV block")))


def hold(m, p, name, cond, what, guest=10.0):
    """A HELD key (NAV samples the key map once a frame: a tap can fall
    between two samples) until cond(NavView) holds, then released."""
    m.key(name, down=True, up=False)
    try:
        box = {}

        def ok(mm):
            box["nv"] = nav_now(mm, p)
            return cond(box["nv"])
        M.until(m, ok, what, guest=guest, poll=0.05)
    finally:
        m.key(name, down=False, up=True)
    p.wait_ticks(3)
    return box["nv"]


def desktop(m, tag):
    """The desktop as the machine shows it: on CGA the card's rendered
    raster; on VGA its four planes (mode 12h's 38,400 bytes each) and its
    CRTC, sequencer and graphics registers and misc output, read back - NOT
    the raster, which MartyPC's VGA keeps at the game's 400 lines after the
    bracket although every one of those registers reads mode 12h's again
    (seen 2026-12-06: a FLIGHT, Esc out, fbuf 640x400 with the registers
    and the BIOS mode byte identical to the desktop's before the door)."""
    if tag != "vga":
        return ("raster",) + tuple(m.fbuf())
    m.pause()
    try:
        regs = []
        for idx, dat, n in ((0x3D4, 0x3D5, 0x19), (0x3C4, 0x3C5, 5),
                            (0x3CE, 0x3CF, 9)):
            i0 = m.inb(idx)
            for i in range(n):
                m.outb(idx, i)
                regs.append(m.inb(dat))
            m.outb(idx, i0)
        regs.append(m.inb(0x3CC))
    finally:
        m.run()
    return ("planes", bytes(regs), tuple(m.planes()))


def differ(a, b):
    if a[0] == "raster":
        return ("%dx%d, %d bytes, against %dx%d, %d bytes: %d differ"
                % (a[1], a[2], len(a[3]), b[1], b[2], len(b[3]),
                   sum(x != y for x, y in zip(a[3], b[3]))))
    return ("registers %s against %s; plane bytes differing %s"
            % (a[1].hex(), b[1].hex(), [sum(x != y for x, y in zip(p, q))
                                        for p, q in zip(a[2], b[2])]))


def key(p, name, what):
    M.key_taken(p.m, name, ui=False, tail=0.1, what="Regulus to take %s (%s)"
                % (name, what))


def one(tag, machine):
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        desk = desktop(m, tag)
        ui.press("Enter", done=False)
        d = p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        check(d["mode"] == K["RRMO_TITLE"], "%s: the door entered mode %d, "
              "not TITLE" % (tag, d["mode"]))
        p.wait_ticks(9)
        key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        key(p, "ArrowDown", "the ENEMY row")
        key(p, "ArrowDown", "the AREA row")
        for _ in range((S.FA_NPUBLIC - S.FA_DEFAULT) % (S.FA_NPUBLIC + 1)):
            key(p, "ArrowRight", "the area choice")
        key(p, "Enter", "SETUP -> fly")
        d = p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_FLIGHT"])
                   and d["bracket"], "the flight to start", 40.0)
        if not check(d["mode"] == K["RRMO_SYSTEM"], "%s: SETUP's area row at "
                     "the SYSTEM choice and Enter gave mode %d, not SYSTEM - "
                     "the row or the choice moved" % (tag, d["mode"])):
            return
        p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
        p.wait_ticks(4)
        st, nv, d, raw = whole(m, p)
        scen = raw[K["RRST_SCEN"] + K["RRSN_FLAGS"]]
        check(scen & K["RRSNF_SYS"] and nv.here == START and nv.mode == N.NM_AREA
              and st.lkind == N.K_STATION and not st.flags & S.SF_ENEMY,
              "%s: the SYSTEM flight's start: scenario %02X, NAV here %d mode %d, "
              "the local object kind %d, flags %02X (want RRSNF_SYS, HIGHDOCK "
              "%d, AREA, a station, no enemy)" % (tag, scen, nv.here, nv.mode,
                                                  st.lkind, st.flags, START))
        RF.shot(m, tag, "k1-system")
        # N: the overlay
        nv = hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY,
                  "N to switch the overlay on")
        st, nv, d, _ = whole(m, p)
        check(nv.flags & N.NVF_OVERLAY and d["mode"] == K["RRMO_SYSTEM"],
              "%s: N: the overlay flag %02X, mode %d" % (tag, nv.flags, d["mode"]))
        # Tab round to MERIDIAN, one POI a press: at least once (the nose
        # starts on MERIDIAN, so it is selected before any Tab)
        seen = []
        for _ in range(len(SY["pois"]) + 2):
            if nv.sel == DEST and seen:
                break
            before = nv.sel
            nv = hold(m, p, "Tab", lambda v, b=before: v.sel != b,
                      "Tab to move the selection off %d" % before)
            seen.append(nv.sel)
        st, nv, d, _ = whole(m, p)
        if not check(nv.sel == DEST and len(seen) >= 3
                     and len(set(seen)) == len(seen),
                     "%s: Tab stepped the selection %r and stopped at %d, not "
                     "MERIDIAN %d" % (tag, seen, nv.sel, DEST)):
            return
        RF.shot(m, tag, "k2-selected")
        # J: the spool, the jump, the arrival
        nv = hold(m, p, "KeyJ", lambda v: v.mode in (N.NM_SPOOL, N.NM_JUMP),
                  "J to start the spool")
        d = p.wait(lambda d: d["mode"] == K["RRMO_JUMP"], "the spine in JUMP", 40.0)
        RF.shot(m, tag, "k3-jump")
        jumped = nav_now(m, p)
        check(jumped.mode == N.NM_JUMP and jumped.dest == DEST,
              "%s: in mode JUMP NAV is in mode %d bound for %d (want NM_JUMP, "
              "MERIDIAN %d)" % (tag, jumped.mode, jumped.dest, DEST))
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the arrival (SYSTEM)", 120.0)
        box = {}

        def arrived(mm):
            box["nv"] = nav_now(mm, p)
            return box["nv"].mode == N.NM_AREA
        M.until(m, arrived, "NAV's drop-out to end", guest=20.0)
        st, nv, d, _ = whole(m, p)
        it0 = nv.items()[0] if nv.nitem else {}
        check(nv.here == DEST and it0.get("i") == DEST
              and it0.get("t", 0) >= N.T_PLANET_NEAR - 110
              and not st.flags & S.SF_ENEMY and d["mode"] == K["RRMO_SYSTEM"],
              "%s: the arrival: here %d, the first item %r, flags %02X, mode %d "
              "(want MERIDIAN %d pinned near %d, no enemy, SYSTEM)"
              % (tag, nv.here, it0, st.flags, d["mode"], DEST, N.T_PLANET_NEAR))
        RF.shot(m, tag, "k4-arrived")
        check(desktop(m, tag) != desk, "%s: the machine in flight shows what "
              "the desktop showed - the restore check below would compare "
              "nothing" % tag)
        print("regulusnavkeys: %s: by keys - SETUP's area row to the system, "
              "N, Tab x%d to MERIDIAN, J, arrived (here %d, planet t %d, sim "
              "tick %d)" % (tag, len(seen), nv.here, it0.get("t", -1), st.tick),
              flush=True)
        # out
        key(p, "Escape", "SYSTEM -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))
        M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
                "the kernel to close the FSX bracket", guest=20.0)
        ui.still()
        back = desktop(m, tag)
        check(back == desk, "%s: the desktop after the bracket is not the one "
              "before it: %s" % (tag, differ(back, desk)))
        ui.close(ui.window("Regulus Run"))


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    only = sys.argv[1:] or [t for t, _ in MACHINES]
    for tag, machine in MACHINES:
        if tag in only:
            try:
                one(tag, machine)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusnavkeys: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusnavkeys: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
