#!/usr/bin/env python3
"""regulussalv - Regulus Run's SALVAGE and the RECYCLING YARD by a real run
(the row `regulus-salvage`; docs/REGULUS-SPEC.md 12.10.9, 19.18.12; RR_ABI
95, RR_SIMVER 39) on the emulated 5150's CGA, its lone Hercules and the
XT's VGA, the game on its own clock.

A NEW RUN (2A17, the WREN), the home station LEFT; then:

  1. a gunship's DEBRIS FIELD with salvage put 50 m ahead and the ship
     stopped (one paused write - the harness's, not the game's: a kill's
     field is a draw away from holding salvage): SCR's SALVAGE - the note
     SCRAP SALVAGED, the hold rrship.salvage_take's (SCRAP stacked), the
     field's load counted and its ANIMATION running; while it runs, the
     packet's salvage lines (ink INK_SALV) at frame ends equal rrsim.fx_salv
     for the state FLT drew from (SALV_SHOTS=dir keeps every second frame:
     the clip);
  2. the field's next loads, one an animation, and the field CONSUMED at the
     last one's end; the hold the three loads' (11 SCRAP);
  3. RED: a second field with the hold filled (a poke) says HOLD FULL, and
     the field and its loads stay;
  4. SELLING: the hold's first cell SCRAP 10 (a poke), STATION opened on
     the home station (the debug mailbox), SELL, Enter: the credits up by
     10 x rrship.sell_price there; LEAVE; the station's name made YARDS in
     the system record (a poke), STATION again: STN's st_yard, the title's
     RECYCLER, and SELL pays 10 x the YARD's price - STN_NUM['yard']% of
     the ordinary.

    python3 tests/regulussalv.py [cga|herc|vga ...]   (SALV_SHOTS=DIR: the shots)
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
import regulusnavkeys as NK                                 # noqa: E402
import regulusframe as RFR                                  # noqa: E402
import regulushold as RH                                    # noqa: E402
import reguluspod as RPOD                                   # noqa: E402
import reguluscockpit as RC                                 # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
Q = RPOD.Q
MACHINES = RPOD.MACHINES
FAILS = []
NK.FAILS = FAILS
RG.FAILS = FAILS
RPOD.FAILS = FAILS
FIELD = dict(trad=12, tseed=0x5A35, z=100)      # rrship.SALV_FIELD's, 50 m ahead


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulussalv: FAIL: " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("SALV_SHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def a_field(flags=S.TF_SALV):
    th = S.Rec(S.THING)
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_FIELD, flags, 1, 200
    th.trad, th.tseed = FIELD["trad"], FIELD["tseed"]
    th.T = [0, 0, FIELD["z"] << 8]
    th.tloot = th.tmodel = 0xFF
    th.trange = FIELD["z"]
    return th


def put_field(m, p, n):
    """Thing n made a salvage field 50 m ahead, the ship stopped, nothing
    selected - one paused write."""
    st = p.block()["segs"]["STATE"] << 4
    buf = bytearray()
    S._pack_into(buf, a_field(), S.THING)
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + Q["FS_thing"] + n * Q["FST_SIZE"], bytes(buf))
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.run()


def at_frame_end(m, p, frames=1):
    """STATE and SCENE at the frame loop's end (FRAME's packet is the state's)."""
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": RC.frame_end()}])
    try:
        for _ in range(frames):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
        d = p.block()
        raw = bytes(m.read(d["segs"]["STATE"] << 4, S.STATE_SIZE))
        sc = bytes(m.read(d["segs"]["SCENE"] << 4, 1024))
    finally:
        m.breakpoints([])
        m.run()
    return S.unpack_into(S.Rec(S.STATE), S.STATE, raw), sc


def anim_check(m, p, tag, g, frames=10, clip=None):
    """While a load's animation runs: the packet's INK_SALV lines equal
    rrsim.fx_salv's at each frame end. -> frames compared with pieces."""
    seen = 0
    for k in range(frames):
        st, sc = at_frame_end(m, p)
        nl = sc[K["RRSC_NLINE"]]
        gl = [list(struct.unpack_from("<4hB", sc, K["RRSC_LINE"] + j * K["RRSC_LINESZ"]))
              for j in range(nl)]
        got = [ln[:4] for ln in gl if ln[4] == S.INK_SALV]
        want = []
        for th in st.thing:
            if th.tkind == S.TK_FIELD and th.tflags & S.TF_ANIM:
                S.fx_salv(st, th, g, lambda ln, ink: want.append(ln))
        room = 8 - sum(1 for ln in gl if ln[4] != S.INK_SALV)
        if not check(got == want[:room], "%s: the salvage's pieces at frame %d (tick %d): %r, "
                     "rrsim.fx_salv %r" % (tag, k, st.tick, got, want)):
            return seen
        seen += bool(want)
        if clip is not None and k % 2 == 0:
            shot(m, tag, "clip-%03d" % clip[0])
            clip[0] += 1
    return seen


def stn_addr(name):
    """A bss byte's offset as STN's listing assembled it into an instruction
    (`mov byte [st_yard], 0`: C6 06 lo hi)."""
    import re
    for ln in open(os.path.join(ROOT, "build", "rrstn.lst"), errors="replace"):
        mm = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{4})\]", ln)
        if mm and re.search(r"\[%s\]" % re.escape(name), ln):
            v = mm.group(1)
            return int(v[2:] + v[:2], 16)
    raise KeyError(name)


def things(m, p):
    return RPOD.things(m, p)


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
        g, _ = RFR.geometry(m, p)
        # 1. the first load
        run0 = RPOD.run_part(m, p)
        put_field(m, p, 0)
        try:
            M.until(m, lambda mm: RPOD.run_part(mm, p) != run0, "the first load", guest=20.0)
        except M.MartyError as e:
            check(False, "%s: no salvage: %s - things %r, note %r, the link SALV %r" % (
                tag, e.args[0][:40], things(m, p), RG.note(m, p),
                RPOD.rd(m, p, "SCENE", K["RRSL"] + K["RRSL_SALV"], 1)))
            shot(m, tag, "1-not-salvaged")
            return
        p.wait_ticks(1)
        exp, how, u = R.salvage_take(run0, a_field(S.TF_SALV | S.TF_IN))
        run1 = RPOD.run_part(m, p)
        th = things(m, p)
        check(how == R.SV_TAKEN and RPOD.hold_of(run1) == RPOD.hold_of(exp)
              and b"SCRAP SALVAGED" in RG.note(m, p)
              and th[0]["kind"] == S.TK_FIELD and (th[0]["flags"] & S.TF_LOADS) >> 3 == 1,
              "%s: the first load (%d SCRAP): hold %r (want %r), note %r, the field %r" % (
                  tag, u, RPOD.hold_of(run1)[:8], RPOD.hold_of(exp)[:8], RG.note(m, p), th[0]))
        shot(m, tag, "1-salvaging")
        clip = [0]
        seen = anim_check(m, p, tag, g, 12, clip)
        check(seen >= 3, "%s: the animation drew in only %d frames" % (tag, seen))
        print("regulussalv: %s: a load of %d SCRAP, SCRAP SALVAGED, the animation equal to "
              "rrsim.fx_salv in %d frames" % (tag, u, seen), flush=True)
        # 2. the next loads, the field consumed (SALV_SHOTS: the clip goes on,
        # a frame in two, about ten seconds of the game)
        if os.environ.get("SALV_SHOTS"):
            for _ in range(70):
                st, _sc = at_frame_end(m, p, 2)
                shot(m, tag, "clip-%03d" % clip[0])
                clip[0] += 1
                if not st.thing[0].tkind:
                    break
        try:
            M.until(m, lambda mm: not any(t["kind"] for t in things(mm, p)),
                    "the field consumed", guest=30.0)
        except M.MartyError as e:
            check(False, "%s: the field not consumed: %s - things %r" % (tag, e.args[0][:40],
                                                                     things(m, p)))
        want, fld = run0, a_field(S.TF_SALV | S.TF_IN)
        for k in range(S.salv_loads(fld)):
            want, how, _ = R.salvage_take(want, fld)
            fld.tflags += 8
        run2 = RPOD.run_part(m, p)
        check(RPOD.hold_of(run2) == RPOD.hold_of(want),
              "%s: three loads: hold %r (want %r)" % (tag, RPOD.hold_of(run2)[:8],
                                                      RPOD.hold_of(want)[:8]))
        shot(m, tag, "2-consumed")
        print("regulussalv: %s: the field's three loads in the hold, the field consumed" % tag,
              flush=True)
        # 3. RED: a full hold - HOLD FULL, the field stays
        h = RPOD.hold_of(run2)
        mask = R.CLASSES[0]["mask"]
        full = bytearray()
        for i, (it, c) in enumerate(h):
            if mask >> i & 1 and not it:
                it, c = R.I_ORE, 10
            elif it == R.I_SCRAP:
                c = 10
            full += bytes([it, c])
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(full))
        put_field(m, p, 0)
        try:
            M.until(m, lambda mm: b"HOLD FULL" in RG.note(mm, p), "HOLD FULL", guest=10.0)
        except M.MartyError:
            pass
        p.wait_ticks(20)
        th = things(m, p)
        check(b"HOLD FULL" in RG.note(m, p) and th[0]["kind"] == S.TK_FIELD
              and th[0]["flags"] & S.TF_SALV and not th[0]["flags"] & (S.TF_LOADS | S.TF_ANIM),
              "%s: a full hold: note %r, the field %r (want HOLD FULL, the field untouched)"
              % (tag, RG.note(m, p), th[0]))
        shot(m, tag, "3-hold-full")
        # 4. SELLING at the home station, then at a YARD
        lst = RH.Lst()
        sel = lst.bss("st_sel")
        yard_at = stn_addr("st_yard")
        sold = []
        for yard in (False, True):
            if yard:
                sy = bytearray(RG.state_read(m, p, K["RRST_SYS"], 512))
                hs = R.first_station(bytes(sy))
                np_, nz, ne = sy[3], sy[4], sy[5]
                nb = 16 + 16 * np_ + 8 * nz + 16 * ne + 8 * hs
                sy[nb:nb + 8] = b"YARDS\0\0\0"
                RG.state_poke(m, p, K["RRST_SYS"] + nb, bytes(sy[nb:nb + 8]))
            hb = bytearray(RG.state_read(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), 2 * R.CELLS))
            c0 = R.inv_first(mask)
            hb[2 * c0:2 * c0 + 2] = bytes([R.I_SCRAP, 10])
            RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(hb))
            sc = p.block()["segs"]["SCENE"] << 4
            m.write(sc + K["RRSL"] + K["RRSL_HOLD"], b"\x02")
            m.write(sc + K["RRSL"] + K["RRSL_STN"], b"\x00")
            p.command("mode", K["RRMO_STATION"])
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
                   "STATION (the mailbox)", 20.0)
            p.wait_ticks(8)
            seg = p.block()["slots"]["M4"][0]
            sy = RG.state_read(m, p, K["RRST_SYS"], 512)
            node = RG.state_read(m, p, K["RRST_RUN"] + R._G().run_at("run_node"), 1)[0]
            home = RG.state_read(m, p, K["RRST_RUN"] + R._G().run_at("run_gal") + 1, 1)[0]
            stn = R.sys_station(sy, 0, node, home)
            gy = m.read((seg << 4) + yard_at, 1)[0]
            check(bool(gy) == yard and stn["yard"] == yard,
                  "%s: STN's st_yard %d, rrship's yard %r (want %r)" % (tag, gy, stn["yard"], yard))
            shot(m, tag, "4-%s-menu" % ("yard" if yard else "station"))
            while m.read((seg << 4) + sel, 1)[0] < R.M_SELL:
                NK.key(p, "ArrowDown", "to SELL")
                p.wait_ticks(2)
            while m.read((seg << 4) + sel, 1)[0] > R.M_SELL:
                NK.key(p, "ArrowUp", "to SELL")
                p.wait_ticks(2)
            NK.key(p, "Enter", "SELL: the cells")
            p.wait_ticks(6)
            shot(m, tag, "5-%s-sell" % ("yard" if yard else "station"))
            cr0 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
            NK.key(p, "Enter", "sell the SCRAP")
            p.wait_ticks(6)
            cr1 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
            unit = R.sell_price(stn, R.I_SCRAP)
            sold.append(unit)
            check(cr1 - cr0 == 10 * unit, "%s: SELL 10 SCRAP at %s: credits %d -> %d (want +%d, "
                  "%d a unit)" % (tag, stn["name"], cr0, cr1, 10 * unit, unit))
            shot(m, tag, "6-%s-sold" % ("yard" if yard else "station"))
            NK.key(p, "Escape", "the menu")
            p.wait_ticks(4)
            NK.key(p, "Escape", "LEAVE")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
            p.wait_ticks(6)
        check(len(sold) == 2 and sold[1] == sold[0] * R.STN_NUM["yard"] // 100,
              "%s: the yard's unit %r against the station's (want %d%%)" % (
                  tag, sold, R.STN_NUM["yard"]))
        print("regulussalv: %s: SCRAP sold at %d CR a unit at the station, %d at the YARD"
              % (tag, *sold), flush=True)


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
        print("regulussalv: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulussalv: OK")


if __name__ == "__main__":
    main()
