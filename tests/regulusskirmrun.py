#!/usr/bin/env python3
"""regulusskirmrun.py - QUICK SKIRMISH AFTER A RUN (REGULUS-SPEC 18.26.5; the
row `regulus-skirmish-after-run`).

    python3 tests/regulusskirmrun.py

The owner, on real images (2026-12-10): "Quick Skirmish in Regulus goes to
the desktop for a moment, before loading me into regulus at last port (not
into a skirmish, the station hails me)". SETUP's flight is REGULUS by design
(18.26.5) and LASTPORT hails there on a fresh launch too; what was wrong is
that the flight carried the RUN the player had just left - STATE's RUN block
stays when a run goes to the title (it is saved, and CONTINUE copies it in
again), and the cockpit's CR and CGO fields, STN and NAV read it whatever
the scenario's flags say: CR 500 and CGO 2/4 at LASTPORT, the player's run.

And the owner again (2026-12-11, a brand-new regulus360, no save): "I just
tried to start a skirmish, and I'm spawned at LASTPORT - no skirmish" - the
title's FIRST action QUICK SKIRMISH, KITE against PICKET. Not a path at
all: since GENVER 9 SETUP had no fight to offer - its SYSTEM row was
REGULUS and the generated system, the ENEMY row inert - so every QUICK
SKIRMISH flew a SYSTEM flight from LASTPORT. The fight areas are values of
the row again and a FIGHT is its default (REGULUS-SPEC 18.26.5, 2026-12-11).

One boot, the 5150's CGA, by keys throughout:

  0. THE OWNER'S PATH, cold: QUICK SKIRMISH first, YOU Left (KITE), ENEMY
     Right x3 (PICKET), Enter: mode FLIGHT - the FIGHT, FLT's - with the
     scenario KITE (1) against PICKET (4) in the default area (rrsim
     FA_DEFAULT), no SYSTEM flag; Esc: SETUP, Esc: the title;
  1. NEW RUN (WREN, VANCE, the hub's START RUN): docked; its arrival's pages
     by Esc, LEAVE (the launch, the run's first save) - SYSTEM;
  2. Esc, Y: the title. The positive control - STATE's RUN block is the
     run's ('RN', its CROWNS not 0), so the check below is not vacuous;
  3. Down, Enter: SETUP; Down to the SYSTEM row, Right (REGULUS), Enter: the SETUP
     flight (SYSTEM): the scenario
     no run (RRSNF_RUN clear) and EVERY byte of the RUN block 0 - what a
     fresh launch's SETUP flight has. And NO RETURN DOOR on the way (the
     owner, 2026-12-10: the desktop for 2.8-4.1 s): the run lent the
     composer's home (13.2.2; the control: 'RX' there at the title), and
     the SETUP flight's other ship RECLAIMS it INSIDE the bracket - the
     composer read there under LOADING... ('RR' in the home after) - so
     the bracket's entry count (RRI_DOORS) is the title's;
  4. Esc (SETUP), Esc (the title), CONTINUE: the run again from its save -
     'RN', the same CROWNS: the flight took nothing from the slot.

Red (by hand, 2026-12-11): SHL's SETUP as it was (the row REGULUS and
the generated system, REGULUS the default) - step 0 reads mode SYSTEM.
Red (by hand, 2026-12-10): SHL's `call sh_runz` in SETUP's Enter taken out -
step 3 reads the run's block ('RN', 500 CROWNS) in the SETUP flight. And
`rr_ckpose`'s `call rr_sinrm` made `stc` (every kernel takes the old return
door for the composer): step 3's door check fails, one door more.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)
os.chdir(REPO)
import os88ui            # noqa: E402
import os88marty as M    # noqa: E402
import rrprobe           # noqa: E402
import rrsim as S        # noqa: E402

K = rrprobe.K
FAILS = []
CREDITS = K["RRRN_CREDITS"]


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def key(p, k, ticks=10):
    M.keystroke(p.m, k)
    p.wait_ticks(ticks)


def run_block(m, p):
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return bytes(mm.read((seg << 4) + K["RRST_RUN"], K["RRRN_SIZE"]))
    return M.heap_read(m, rd, "STATE's RUN block")


def scen_flags(m, p):
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return mm.read((seg << 4) + K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    return M.heap_read(m, rd, "STATE's scenario")


def shl_byte(m, p, sym):
    import regulusgen as RG
    off = RG._maps()[1][sym]

    def rd(mm):
        seg = p.block()["slots"]["M1"][0]
        return mm.read((seg << 4) + off, 1)[0]
    return M.heap_read(m, rd, "SHL's " + sym)


def ck_head(m, p):
    """the composer's home's first two bytes: 'RR' the composer, 'RX'
    (RRCK_LENT) THE RUN'S RAM (REGULUS-SPEC 13.2.2)"""
    import regulusgen as RG
    ck = RG.bss_off("build/regulus.lst", r"\[rr_ckds\]")
    m.pause()
    try:
        seg = struct.unpack("<H", p.spine_read(ck, 2))[0]
        return bytes(m.read(seg << 4, 2))
    finally:
        m.run()


def scen(m, p):
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return bytes(mm.read((seg << 4) + K["RRST_SCEN"], 6))
    return M.heap_read(m, rd, "STATE's scenario")


def magic_credits(rb):
    return rb[K["RRRN_MAGIC"]:K["RRRN_MAGIC"] + 2], struct.unpack_from("<I", rb, CREDITS)[0]


def in_mode(p, mode, what, guest=60.0):
    try:
        p.wait(lambda d: d["bracket"] and d["mode"] == mode, what, guest)
    except M.MartyError:
        pass
    return check(p.block()["mode"] == mode and p.block()["bracket"],
                 "%s (mode %d)" % (what, p.block()["mode"]))


def main():
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine="os8088_5150_cga_gla", quick=True, verbose=False) as ui:
        m = ui.m
        w = ui.path("B:/REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"], "TITLE", 60.0)
        p.wait_ticks(20)
        # 0. the owner's path: QUICK SKIRMISH first, KITE against PICKET
        if shl_byte(m, p, "sh_tsel") == 0:
            key(p, "ArrowDown")
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SETUP"], "0. QUICK SKIRMISH, cold: SETUP"):
            return
        p.wait_ticks(12)
        key(p, "ArrowLeft", 8)          # YOU: CORSAIR -> KITE
        key(p, "ArrowDown", 8)          # ENEMY: GUNSHIP -> PICKET
        for _ in range(3):
            key(p, "ArrowRight", 8)
        M.keystroke(m, "Enter")
        try:
            p.wait(lambda d: d["bracket"] and d["mode"] in (K["RRMO_FLIGHT"], K["RRMO_SYSTEM"]),
                   "0. the skirmish", 60.0)
        except M.MartyError:
            pass
        p.wait_ticks(20)
        sc = scen(m, p)
        md = p.block()["mode"]
        check(md == K["RRMO_FLIGHT"] and sc[K["RRSN_PLAYER"]] == 1
              and sc[K["RRSN_ENEMY"]] & 0x1F == 4 and not sc[K["RRSN_FLAGS"]] & K["RRSNF_SYS"]
              and sc[K["RRSN_AREA"]] == S.FA_DEFAULT,
              "0. QUICK SKIRMISH from a cold start is a FIGHT: mode %d (want FLIGHT %d), "
              "KITE v PICKET (player %d, enemy %d: want 1, 4), flags %02X (no SYS), area %d "
              "(want %d) - not a SYSTEM flight from LASTPORT"
              % (md, K["RRMO_FLIGHT"], sc[K["RRSN_PLAYER"]], sc[K["RRSN_ENEMY"]] & 0x1F,
                 sc[K["RRSN_FLAGS"]], sc[K["RRSN_AREA"]], S.FA_DEFAULT))
        M.keystroke(m, "Escape")        # (a Skirmish's Esc: SETUP)
        if not in_mode(p, K["RRMO_SETUP"], "0. Esc: SETUP"):
            return
        M.keystroke(m, "Escape")
        if not in_mode(p, K["RRMO_TITLE"], "0. Esc: the title"):
            return
        p.wait_ticks(20)
        if shl_byte(m, p, "sh_tsel") != 0:
            key(p, "ArrowUp")
        # 1. a run: NEW RUN as WREN with VANCE, START RUN on the hub
        for k in ("Enter", "Tab", "Enter", "ArrowDown", "ArrowDown"):
            key(p, k, 12)
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_STATION"], "1. NEW RUN docked"):
            return
        for _ in range(4):              # the arrival's pages, then LEAVE
            key(p, "Escape", 10)
            if p.block()["mode"] == K["RRMO_SYSTEM"]:
                break
        if not in_mode(p, K["RRMO_SYSTEM"], "1. LEAVE: the run flying"):
            return
        p.wait_ticks(30)
        # 2. the title: the run's block is still STATE's (the control)
        M.keystroke(m, "Escape")        # LEAVE? Y/N (the flight paused)
        M.keystroke(m, "KeyY")
        if not in_mode(p, K["RRMO_TITLE"], "2. Esc, Y: the title"):
            return
        p.wait_ticks(20)
        mg, cr = magic_credits(run_block(m, p))
        if not check(mg == b"RN" and cr != 0, "2. the control: STATE's RUN block at the title "
                     "is the run's (magic %r, %d CROWNS)" % (mg, cr)):
            return
        hd = ck_head(m, p)
        check(hd == struct.pack("<H", K["RRCK_LENT"]), "2. the control: the composer's "
              "home is THE RUN'S RAM at the title (%r, want 'RX'), so the next "
              "composition must reclaim it" % hd)
        # 3. QUICK SKIRMISH: SETUP, and its flight
        if shl_byte(m, p, "sh_tsel") == 0:
            key(p, "ArrowDown")
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SETUP"], "3. QUICK SKIRMISH: SETUP"):
            return
        p.wait_ticks(12)
        for _ in range(3):              # the SYSTEM row (SETUP keeps its row)...
            if shl_byte(m, p, "sh_row") == 2:
                break
            key(p, "ArrowDown", 8)
        key(p, "ArrowRight", 8)         # ...REGULUS (a fight is its default)
        check(shl_byte(m, p, "sh_ar") == S.FA_NPUBLIC, "3. SETUP's SYSTEM row on REGULUS")
        doors0 = p.cache()["doors"]
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SYSTEM"], "3. SETUP's Enter: the flight"):
            return
        p.wait_ticks(40)
        doors1 = p.cache()["doors"]
        hd = ck_head(m, p)
        check(doors1 == doors0 and hd == b"RR", "3. SETUP's Enter took NO return "
              "door - the composer read inside the bracket (doors %d -> %d, the "
              "home %r: want 'RR')" % (doors0, doors1, hd))
        fl = scen_flags(m, p)
        check(not fl & K["RRSNF_RUN"] and fl & K["RRSNF_SYS"],
              "3. the SETUP flight is a SYSTEM flight and no run (flags %02X)" % fl)
        rb = run_block(m, p)
        mg2, cr2 = magic_credits(rb)
        nz = sum(1 for b in rb if b)
        check(nz == 0, "3. the SETUP flight's RUN block is empty, as a fresh launch's: "
              "%d of %d bytes not 0 (magic %r, %d CROWNS)" % (nz, len(rb), mg2, cr2))
        # 4. the run is still the slot's: CONTINUE flies it again
        key(p, "Escape", 12)            # (a SYS flight's Esc: SETUP at once)
        if not in_mode(p, K["RRMO_SETUP"], "4. Esc: SETUP"):
            return
        M.keystroke(m, "Escape")
        if not in_mode(p, K["RRMO_TITLE"], "4. Esc: the title"):
            return
        p.wait_ticks(20)
        if shl_byte(m, p, "sh_tsel") != 0:
            key(p, "ArrowUp")
        M.keystroke(m, "Enter")         # CONTINUE (the slot is live)
        try:
            p.wait(lambda d: d["bracket"] and d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_STATION"]),
                   "CONTINUE flying", 60.0)
        except M.MartyError:
            pass
        p.wait_ticks(20)
        mg3, cr3 = magic_credits(run_block(m, p))
        check(mg3 == b"RN" and cr3 == cr,
              "4. CONTINUE: the run again (magic %r, %d CROWNS, was %d)" % (mg3, cr3, cr))


if __name__ == "__main__":
    main()
    print("regulusskirmrun: %s" % ("OK" if not FAILS else "%d FAILED" % len(FAILS)))
    sys.exit(1 if FAILS else 0)
