#!/usr/bin/env python3
"""regulusmsite - Regulus Run's MISSION SITES on the SYSTEM MAP (REGULUS-SPEC
24.4.5 and 24.13, `RR_ABI` 150; the row `regulus-mission-site`) on the
emulated XT - CGA, Hercules and VGA in turn (--machine: one).

A NEW RUN (its seed regulusmsnlog.premise's pick: THE DRY FEAST's group
rolled) docked at home, LEAVE, the zones calmed; then the RUN block
written as accepting THE DRY FEAST here would leave it (rrmsn.Run.site_make):
run-time site record 2 - HERE's node, SK_MSN KNOWN, the holder, slot 0, the
corvette (28) as its model - slot 0's step 1 `MLS_SITE | MLS_RES` with
ML_TPOI 2, and the link's RRSL_SITE asking RRSIQ_SHOW. Then:

  1. NAV's next tick appends it: RRST_SYS one POI longer, the last a WRECK
     POI with site byte 12, id 82h and model 28;
  2. M: the SYSTEM map's list marks that POI, and only it, with `!`; the
     map draws it as the FILLED diamond (its centre and four inner points
     lit inside the ring) - read back off the glass;
  1b. (RR_ABI 169) the POI NAMED by its model: CORVETTE, never MISSION;
  3. Esc, L, Del, Y: the mission ABANDONED - ms_end releases its site: the
     POI SPENT in HERE's record, the record HELD (SK_MSN | SPENT << 6:
     HERE still has its POI) till the next entry;
  3b. HERE made again mid-visit (21.15.5's in_resolve, poked as a `learn`
     leaves it): the POI back in its place, SPENT, its name kept - the
     owner's "+NPW[???" (2026-12-12) was this remake dropping it;
  4. M: no `!`; the diamond open again (its centre dark, the ring kept);
     the list's row for the site reads its name off the glass.

The fill is found as the pixels lit before the release and dark after it,
so no map geometry is assumed. MSITERED=1 is the red arm: the record
written as kind 11 (RICH ROCK), an ordinary site - no `!`, no fill, and the
row FAILS. MSNSHOTS=dir keeps the glass (build/regulus-proto/missions/ when
unset).

    python3 tests/regulusmsite.py [--machine os8088_xt_vga|..._cga_gla|..._herc_gla]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(HERE, "unit"))
import os88ui                                               # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusmsnlog as L                                   # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrmsn as MS                                          # noqa: E402
import rrsite as S                                          # noqa: E402
from os88fixture import need                                # noqa: E402

K = L.K
SITES = K["RRST_RUN"] + K["RRRN_SITES"]
FAILS = L.FAILS
PLUS = ((0, 0), (0, -1), (-1, 0), (1, 0), (0, 1))
RING = ((0, -2), (-1, -1), (1, -1), (-2, 0), (2, 0), (-1, 1), (1, 1), (0, 2))


def lit(gl):
    gl.grab()
    if gl.vram is not None:
        return {(x, y) for y in range(gl.sh) for x in range(gl.sw)
                if gl.vram[(y & 3) * 0x2000 + (y >> 2) * 90 + (x >> 3)] & (0x80 >> (x & 7))}
    return {(x, y) for y in range(gl.sh) for x in range(gl.sw) if gl.px(x, y) != b"\0\0\0"}


def poke(m, p, red, home, fac, pi):
    st = p.block()["segs"]["STATE"] << 4
    r = 2
    seed = MS.msite_seed(L.GSEED, home, 1, 0, 28)
    kind = S.K_RICH if red else S.K_MSN
    rec = struct.pack("<BBBBH", home, kind | S.ST_KNOWN << 6, fac, 0, seed)
    ent = dict(set=3, hdr=pi, state=1 | MS.MLS_SITE | MS.MLS_RES, gnode=home,
               gpoi=L.RSD.Seed(L.GSEED).station,
               tnode=home, tpoi=r, lanes=5, pay=150)
    m.pause()
    try:
        m.write(st + SITES + S.GEN_BYTES + r * S.RT_BYTES, rec)
        m.write(st + L.MLOG, L.log_bytes({0: ent}))
        m.write((p.block()["segs"]["SCENE"] << 4) + K["RRSL"] + K["RRSL_SITE"],
                bytes([K["RRSIQ_SHOW"], 0]))
    finally:
        m.run()


def sysmap(p, tag, what):
    NK.key(p, "KeyM", "M: the system map (%s)" % what)
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the system map", 20.0)
    p.wait_ticks(20)


def one(machine):
    tag = "cga" if "cga" in machine else ("herc" if "herc" in machine else "vga")
    red = bool(os.environ.get("MSITERED"))
    g, names = L.premise(("THE DRY FEAST",))
    SP, SH = RG._maps()
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=L.GSEED, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)
        home = RG.run_block(m, p)[K["RRRN_NODE"]]
        npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
        poke(m, p, red, home, g["nodes"][home]["faction"], names["THE DRY FEAST"])
        p.wait_ticks(10)
        # 1. appended
        sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (npoi + 1))
        poi = sy[16 + 16 * npoi:32 + 16 * npoi]
        check = L.check
        check(sy[3] == npoi + 1 and poi[9] == S.K_MSN and poi[11] == 0x82 and poi[8] == 28,
              "%s: the MISSION SITE appended at HERE: %d POIs (want %d), the last's site byte "
              "%02X id %02X model %d (want 0C 82 28)" % (tag, sy[3], npoi + 1, poi[9], poi[11],
                                                        poi[8]))
        nm = L.poiname(m, p, npoi)
        if not red:     # (RR_ABI 169, 24.4.5: named by its model, never MISSION)
            check(nm == S.msn_name(28), "%s: the site's POI named %r (want %r)"
                  % (tag, nm, S.msn_name(28)))
        # 2. the map: `!` and the filled diamond
        gl = L.Glass(m, p)
        sysmap(p, tag, "a live mission site")
        L.shot(m, tag, "msite-1-live")
        got = L.marks(m, p, gl, npoi + 1)
        check(got == [npoi], "%s: the system map marks %r with `!` (want the site, POI %d, alone)"
              % (tag, got, npoi))
        a = lit(gl)
        # 3. abandoned: released, spent
        NK.key(p, "Escape", "Esc: SYSTEM")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        NK.key(p, "KeyL", "L: the log page")
        p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the log page", 20.0)
        p.wait_ticks(10)
        NK.key(p, "Delete", "Del: abandon?")
        p.wait_ticks(4)
        NK.key(p, "KeyY", "Y: abandon")
        p.wait_ticks(10)
        NK.key(p, "Escape", "Esc: back to flight")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(6)
        sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (npoi + 1))
        rt = RG.state_read(m, p, SITES + S.GEN_BYTES + 2 * S.RT_BYTES, 2)
        held = S.K_MSN | S.ST_SPENT << 6
        check(sy[16 + 16 * npoi + 9] == S.K_MSN | S.SITEF_SPENT and rt[1] == held,
              "%s: abandoned: the POI's site byte %02X (want 8C, SPENT), the record's kind "
              "byte %02X (want %02X, HELD while HERE has it: RR_ABI 169)"
              % (tag, sy[16 + 16 * npoi + 9], rt[1], held))
        # 3b. (the owner's "+NPW[???", 2026-12-12) HERE made again mid-visit -
        # in_resolve, as a `learn` in the site's talk asks it: the released
        # site's POI comes back where it was, SPENT, still named
        st = p.block()["segs"]["STATE"] << 4
        other = (home + 1) % len(g["nodes"])
        m.pause()
        try:
            o = st + K["RRST_RUN"] + K["RRRN_INTEL"] + other
            m.write(o, bytes([m.read(o, 1)[0] | K["RRIN_PEND"]]))
            m.write((p.block()["segs"]["SCENE"] << 4) + K["RRSL"] + K["RRSL_INTEL"], b"\1")
        finally:
            m.run()
        p.wait(lambda d: not RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_INTEL"] + other, 1)[0]
               & K["RRIN_PEND"], "in_resolve: the pending node made", 20.0)
        p.wait_ticks(4)
        sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (npoi + 1))
        nm2 = L.poiname(m, p, npoi) if sy[3] > npoi else None
        check(sy[3] == npoi + 1 and sy[16 + 16 * npoi + 9] == S.K_MSN | S.SITEF_SPENT
              and nm2 == nm,
              "%s: HERE made again (in_resolve): %d POIs (want %d), POI %d's site byte %02X "
              "(want 8C) named %r (want %r)" % (tag, sy[3], npoi + 1, npoi,
                                               sy[16 + 16 * npoi + 9], nm2, nm))
        # 4. the map again: no `!`, the diamond open
        sysmap(p, tag, "the site released")
        L.shot(m, tag, "msite-2-spent")
        got = L.marks(m, p, gl, npoi + 1)
        check(got == [], "%s: released: marked %r (want none)" % (tag, got))
        ml0 = struct.unpack("<H", L.scr(m, p, r"mov \[nv_ml0\], bx", 2))[0]
        mpt = L.scr(m, p, r"mov \[nv_mpt\], al")[0]
        row = gl.row(0, y0=ml0 + npoi * mpt + (1 if mpt > 8 else 0), cols=gl.sw // 8)[0]
        check(nm in row, "%s: the map's list reads %r on the site's row (want %r) - off the "
              "glass, after the remake" % (tag, row, nm))
        b = lit(gl)
        gone = a - b
        cen = [(x, y) for (x, y) in gone
               if all((x + dx, y + dy) in a for dx, dy in PLUS + RING)
               and all((x + dx, y + dy) in b for dx, dy in RING)
               and (x, y) not in b]
        check(len(cen) == 1, "%s: the FILLED diamond (lit inside a ring that stays, dark once "
              "released) found at %r (want one place)" % (tag, cen))
        print("regulusmsite: %s: POI %d, `!` before, none after, the fill at %r"
              % (tag, npoi, cen), flush=True)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    machines = ([sys.argv[sys.argv.index("--machine") + 1]] if "--machine" in sys.argv
                else L.ADAPTERS)
    if L.RSD.pick_only():
        L.premise(("THE DRY FEAST",))
        sys.exit(0)
    for machine in machines:
        one(machine)
    if FAILS:
        print("regulusmsite: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusmsite: OK - %s: a MISSION SITE appended at HERE, marked `!` and drawn FILLED "
          "on the system map, named by its model; abandoned, its POI SPENT and its record HELD; "
          "HERE made again keeps it; no `!`, the ring open, its name on the glass"
          % ", ".join(m.split("_")[2] for m in machines))


if __name__ == "__main__":
    main()
