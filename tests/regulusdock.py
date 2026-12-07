#!/usr/bin/env python3
"""regulusdock - Regulus Run's DOCK, LAUNCH and the DERIVED SHIP (REGULUS-SPEC
17.10, 18.22, 19.18.6, 12.7.13; RR_ABI 72) on the emulated 5150 with CGA, a
lone Hercules and an XT's VGA, a real run from NEW RUN:

  0. NEW RUN starts DOCKED: its save written (the record's DOCK byte the home
     system's first station + 1), then mode STATION on that station;
  1. THE REFIT LOSS (the red test): Esc LEAVEs - the launch (FLT's local
     object LAUNCH_HU dead behind, half the top speed, NAV's HERE the
     station) and the save on the way out; the hull worn (FLT's block), the
     STATION opened through the debug mailbox, REPAIR, LEAVE, F10: the SAVED
     record's hull and FLT's block are the REPAIRED hull (before RR_ABI 72
     the save copied FLT's stale block back over the repair);
  2. DOCKING by the hail (C, REQUEST DOCKING): mode STATION on that station
     (the link's RRSL_STN), the record brought up to the flight (the worn
     hull), BUY one unit, LEAVE: the hold has it, FLT's block is the DERIVED
     SHIP of the record (rrship.derive_ship: the cargo's load), saved;
  3. Esc (saved, the title), CONTINUE: FLT's block the derived ship again,
     the hull as saved.

RFSHOTS=dir keeps the screens.

    python3 tests/regulusdock.py [--only cga|herc|vga]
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
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusdock: FAIL", msg, flush=True)
    return cond


def link(m, p, name):
    return m.read((p.block()["segs"]["SCENE"] << 4) + K["RRSL"] + K[name], 1)[0]


def stn_key(p, name, what):
    NK.key(p, name, what)
    p.wait_ticks(2)


def saved(m, p, tag, what):
    """the note RUN SAVED, then the record -> (why, its run)"""
    try:
        M.until(m, lambda mm: b"RUN SAVED" in RG.note(mm, p), "RUN SAVED", guest=8.0)
    except M.MartyError:
        pass
    check(b"RUN SAVED" in RG.note(m, p), "%s: %s: the note %r (want RUN SAVED)"
          % (tag, what, RG.note(m, p)))
    why, rec = RG.rrec(p)
    return why, rec[R.SL_RUN:R.SL_RUN + R.RUN_SAVED]


def leave(m, p, tag, what):
    """Esc on the station's menu: SYSTEM, the launch from the station"""
    st0 = RG.state_read(m, p, K["RRST_RUN"] + G.run_at("run_flags") + 1, 1)[0]
    NK.key(p, "Escape", "LEAVE (%s)" % what)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
    p.wait_ticks(3)
    st, nv, d, raw = NK.whole(m, p)
    check(st.L[0] == 0 and st.L[1] == 0 and st.L[2] >> 8 < 0 and nv.mode == N.NM_AREA
          and st.lkind == N.K_STATION,
          "%s: %s: the launch - the local object at %r (want dead behind), NAV mode %d, "
          "the local object kind %d" % (tag, what, st.L, nv.mode, st.lkind))
    return st0


def one(tag, machine):
    SP, SH = RG._maps()
    nf = len(FAILS)
    lst = RH.Lst()
    sel = lst.bss("st_sel")
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        # 0. NEW RUN, docked
        if not RG.new_run_here(m, p, SH, tag, docked=True):
            return
        try:
            d = p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 20.0)
        except M.MartyError:
            d = p.block()
        p.wait_ticks(6)
        run = RG.run_block(m, p)
        sy = RG.state_read(m, p, K["RRST_SYS"], 512)
        home = R.first_station(sy)
        check(d["mode"] == K["RRMO_STATION"] and run[G.run_at("run_flags") + 1] == home + 1,
              "%s: NEW RUN: mode %d, the run's DOCK %d (want STATION, %d)"
              % (tag, d["mode"], run[G.run_at("run_flags") + 1], home + 1))
        RF.shot(m, tag, "d0-newrun-docked")
        # 1. THE REFIT LOSS
        if d["mode"] == K["RRMO_STATION"]:
            RG.intro_past(m, p)         # (the tutorial and the talk first: H7)
            leave(m, p, tag, "the docked start")
            why, srun = saved(m, p, tag, "the save on LEAVE")
            check(why == R.SW_OK and srun[G.run_at("run_flags") + 1] == 0,
                  "%s: the save on LEAVE: why %d, DOCK %d (want OK, 0: in flight)"
                  % (tag, why, srun[G.run_at("run_flags") + 1]))
            RF.shot(m, tag, "d1-launched")
        hmax = R.stat_of(R.derive(R.WREN)).hull_max
        RG.state_poke(m, p, S.offs_of("phull"), struct.pack("<H", 60))
        RG.state_poke(m, p, K["RRST_RUN"] + G.run_at("run_ship") + 2, struct.pack("<H", 60))
        cr0 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
        sc = p.block()["segs"]["SCENE"] << 4
        m.write(sc + K["RRSL"] + K["RRSL_HOLD"], b"\x02")
        p.command("mode", K["RRMO_STATION"])
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "STATION (the mailbox)", 20.0)
        p.wait_ticks(6)
        seg = p.block()["slots"]["M4"][0]
        while m.read((seg << 4) + sel, 1)[0] < R.M_REPAIR:
            stn_key(p, "ArrowDown", "to REPAIR")
        while m.read((seg << 4) + sel, 1)[0] > R.M_REPAIR:
            stn_key(p, "ArrowUp", "to REPAIR")
        stn_key(p, "Enter", "REPAIR")
        RF.shot(m, tag, "d2-repaired")
        rb = RG.run_block(m, p)
        check(struct.unpack_from("<H", rb, G.run_at("run_ship") + 2)[0] == hmax
              and struct.unpack_from("<I", rb, R.run3_at("run_credits"))[0] < cr0,
              "%s: REPAIR: the record's hull %d, credits %d (want %d, fewer than %d)"
              % (tag, struct.unpack_from("<H", rb, G.run_at("run_ship") + 2)[0],
                 struct.unpack_from("<I", rb, R.run3_at("run_credits"))[0], hmax, cr0))
        leave(m, p, tag, "after REPAIR")
        p.wait_ticks(60)
        NK.key(p, "F10", "F10 after the station")
        why, srun = saved(m, p, tag, "F10 after REPAIR")
        hs = struct.unpack_from("<H", srun, G.run_at("run_ship") + 2)[0]
        hf = struct.unpack_from("<H", RG.state_read(m, p, S.offs_of("phull"), 2))[0]
        check(why == R.SW_OK and hs == hmax and hf == hmax,
              "%s: THE REFIT LOSS: after REPAIR, LEAVE and F10 the saved hull %d and the "
              "flight's %d (want %d both: the repair kept)" % (tag, hs, hf, hmax))
        # 2. DOCKING by the hail, BUY, LEAVE
        RG.state_poke(m, p, S.offs_of("phull"), struct.pack("<H", 90))
        p.wait_ticks(200)
        NK.key(p, "KeyC", "C: answer the hail")
        p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the viewfinder", 20.0)
        p.wait_ticks(20)
        for _ in range(3):
            NK.key(p, "Enter", "Enter: REQUEST DOCKING")
            try:
                p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "STATION by docking", 6.0)
                break
            except M.MartyError:
                pass
        if not check(p.block()["mode"] == K["RRMO_STATION"], "%s: REQUEST DOCKING gave mode "
                     "%d, not STATION" % (tag, p.block()["mode"])):
            return
        p.wait_ticks(6)
        rb = RG.run_block(m, p)
        here = NK.whole(m, p)[1].here
        check(link(m, p, "RRSL_STN") == here + 1 and rb[G.run_at("run_flags") + 1] == here + 1
              and struct.unpack_from("<H", rb, G.run_at("run_ship") + 2)[0] == 90,
              "%s: docked: RRSL_STN %d, the run's DOCK %d, the record's hull %d (want %d, %d, "
              "90: the flight's)" % (tag, link(m, p, "RRSL_STN"), rb[G.run_at("run_flags") + 1],
                                     struct.unpack_from("<H", rb, G.run_at("run_ship") + 2)[0],
                                     here + 1, here + 1))
        RF.shot(m, tag, "d3-docked")
        seg = p.block()["slots"]["M4"][0]
        while m.read((seg << 4) + sel, 1)[0] > R.M_BUY:
            stn_key(p, "ArrowUp", "to BUY")
        stn_key(p, "Enter", "BUY: the market")
        stn_key(p, "Enter", "buy one unit")
        RF.shot(m, tag, "d4-bought")
        stn_key(p, "Escape", "the menu")
        h0 = R.hold_of(rb[R.run3_at("run_hold"):R.run3_at("run_hold") + 2 * R.CELLS])
        rb = RG.run_block(m, p)
        h1 = R.hold_of(rb[R.run3_at("run_hold"):R.run3_at("run_hold") + 2 * R.CELLS])
        check(sum(n for _, n in h1) == sum(n for _, n in h0) + 1, "%s: BUY: the hold %r -> %r "
              "(want one unit more)" % (tag, h0, h1))
        leave(m, p, tag, "after BUY")
        why, srun = saved(m, p, tag, "the save on LEAVE")
        p.wait_ticks(4)
        rb = RG.run_block(m, p)
        want = R.derive_ship(R.run_ship(rb), R.run_cargo(rb))
        got = RG.state_read(m, p, S.offs_of("pstat"), len(want))
        check(got == want, "%s: after the buy and LEAVE FLT's block %s, derive_ship %s"
              % (tag, got.hex(), want.hex()))
        RF.shot(m, tag, "d5-launched")
        # 3. Esc, CONTINUE
        NK.key(p, "Escape", "Esc: save and the title")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        p.wait_ticks(6)
        NK.key(p, "Enter", "CONTINUE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["slots"]["M2"][1] == K["RRM_NAV"],
               "CONTINUE's flight", 40.0)
        p.wait_ticks(8)
        rb = RG.run_block(m, p)
        want = R.derive_ship(R.run_ship(rb), R.run_cargo(rb))
        got = RG.state_read(m, p, S.offs_of("pstat"), len(want))
        hf = struct.unpack_from("<H", RG.state_read(m, p, S.offs_of("phull"), 2))[0]
        check(got == want and hf == 90, "%s: CONTINUE: FLT's block %s (derive_ship %s), hull "
              "%d (want 90)" % (tag, got.hex(), want.hex(), hf))
        RF.shot(m, tag, "d6-continued")
    if len(FAILS) == nf:
        print("regulusdock: %s: NEW RUN docked, the launch, the refit kept through LEAVE and "
              "F10, docking by the hail, BUY, the derived ship, CONTINUE" % tag, flush=True)


def main():
    need(RG.RF.SYSIMG, RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for tag, machine in RG.MACHINES:
        if only and tag != only:
            continue
        one(tag, machine)
    if FAILS:
        print("regulusdock: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusdock: ok")


if __name__ == "__main__":
    main()
