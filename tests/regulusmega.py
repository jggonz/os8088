#!/usr/bin/env python3
"""regulusmega - Regulus Run on kern_mega, under Bochs (docs/BOCHS.md;
docs/REGULUS-SPEC.md 6.3, 7.4, 17; the nav plan's `regulus-nav-mega`).

kern_mega (16MB, Bochs's 386, its VGA: VP's mode 0Dh), REGULUS.O88 in
C:\\RUN started through MEGARUN, the bracket a REAL-MODE one (FSXF_REAL:
the spine runs in a copy of its region at [fsx_rseg], SPEC.md 53.2.3), and
one session, every step asserted on the debug block (REGULUS-SPEC 9) read
in that copy while the bracket runs and in the region outside it, and on
the kernel's fault log (os88bochs faults: a kern_mega #GP or #SS):

   1. the launch; 2. the door: the bracket up, REAL mode, the title's frames;
   3. SETUP; 4. a SKIRMISH flight: ticks and frames moving, VP flipping its
      pages, the mailbox answering, the portraits ON (RRO_NOFACE 0);
   5. flown with keys held; 6. F9: the flight saved (11. replays it);
   7. Shift+F10: nothing - the release package has no DBG (REGULUS-SPEC
      16; plain F10 is G7's save);
   8. SYSTEM BY KEYS: Esc to SETUP, the SYSTEM row at REGULUS, the STATION
      FLIGHT poked (RRST_SCEN, mode SYSTEM by the mailbox - SETUP's Enter is a
      skirmish since REGULUS-SPEC 18.26.5; regulusnavkeys.station_flight's
      pokes) - NAV in slot M2, resident (no part read), at LASTPORT; N held: the
      overlay; Tab round to QUARRY; J held: the spool, mode JUMP, and the
      ARRIVAL - mode SYSTEM, NAV here QUARRY, no enemy;
   9. A MISS: M4 emptied and STN evicted (RR_ABI 87: STN resident since
      the first door, read with the shell half - RRMB_EVICT answers 0; were
      it not resident, RRE_NOMOD), the HOLD asked for - THE RETURN DOOR: out
      of the bracket and back in, REAL mode again, ONE part read (the shell
      half), STN in M4, and the LINK as it stood
      (RRSL_STN, poked KEYSTONE's, still there: RR_ABI 78); I back to
      SYSTEM, and the flight CONTINUED (the sim tick past the one before,
      still at QUARRY);
  10. Esc, Esc, Esc: out of the bracket; a second door reads no part;
      10b. in it, A LANE: NEW RUN 2A17 - through the composer's RETURN
      DOOR (its home forgotten by RRMB_EVICT RRM_CK first: since RR_ABI 87
      the composer stays home, so the door is the test's), its first save
      made after it and the run
      DOCKED (RR_ABI 78) - a gate's choice poked, the mode LANE, the
      arrival with the destination's record, Esc to the title;
  11. the window closed, no fault anywhere; F9's FLIGHT00.RRC copied off
      C: and replayed by rrsim to its checksum.
"""
import os
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "tools"), HERE]
import os88build  # noqa: E402
BUILD = os.path.dirname(os.path.abspath(os88build.at("build/mega.img")))
os.environ["OS88_BUILD"] = os.path.join(BUILD, "megak")
import os88bochs  # noqa: E402
import rrnav as N  # noqa: E402
import rrprobe  # noqa: E402  (for rrabi.inc's constants)
import rrsim as S  # noqa: E402
from os88fixture import need  # noqa: E402


class _A(object):
    sb = keep = floppy = False
    # RRMEGA_PM=1: expect a PROTECTED-mode bracket (a test build without
    # FSXF_REAL - and, against the shipped one, the row's red arm)
    pm = bool(os.environ.get("RRMEGA_PM"))
    pkg = None
    out = os.environ.get("RRMEGA_OUT")


args = _A()
K = rrprobe.K
DBG = K["RR_DBG_OFF"]
SY = N.REGULUS          # SETUP's default SYSTEM (REGULUS-SPEC 18.26.5)
DEST = next(i for i, p in enumerate(SY["pois"]) if p["name"] == "QUARRY")
START = next(i for i, p in enumerate(SY["pois"]) if p["name"] == "LASTPORT")


def spine_syms():
    """the spine's labels off a [map symbols] assembly of regulus.asm,
    checked byte-identical to the build's regulus.bin"""
    import re
    d = tempfile.mkdtemp(prefix="rrmap-")
    w = os.path.join(d, "w.asm")
    with open(w, "w") as f:
        f.write('[map symbols %s/rr.map]\n%%include "regulus.asm"\n' % d)
    subprocess.run(["nasm", "-f", "bin", "-I", ROOT + "/apps/", "-I",
                    ROOT + "/apps/regulus/", "-I", ROOT + "/drivers/sound/",
                    "-I", BUILD + "/rrgen/", "-o", d + "/rr.bin", w], check=True)
    if open(d + "/rr.bin", "rb").read() != open(
            os.path.join(BUILD, "regulus.bin"), "rb").read():
        sys.exit("regulusmega: the build's regulus.bin is not this tree's "
                 "regulus.asm")
    out = {}
    for line in open(d + "/rr.map"):
        m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)$", line)
        if m:
            out[m.group(3)] = int(m.group(2), 16)
    return out


SYM = spine_syms()
FAILS = []
LANE = {}
NAMES = {0: "title", 1: "setup", 2: "flight", 3: "result", 4: "demo"}
NS = K["RR_NSLOT"]


def want(cond, what):
    print("   %s  %s" % ("ok  " if cond else "FAIL", what), flush=True)
    if not cond:
        FAILS.append(what)
    return cond


def main():
    out = args.out or tempfile.mkdtemp(prefix="rrmega-")
    os.makedirs(out, exist_ok=True)
    pkg = args.pkg or os.path.join(BUILD, "regulus.o88")
    disp = os.environ.get("OS88_BOCHS_DISPLAY") or os88bochs.take_display()
    kw = dict(megs=16, display=disp)
    if not args.floppy:                 # C: as an installed system has it:
        keep = os.path.join(out, "keep.txt")    # a SYSTEM\APPDATA, where
        with open(keep, "w") as f:      # 10b's Esc saves the run (18.22;
            f.write("APPDATA\r\n")    # od_write refuses a volume without one)
        kw["put"] = ("SYSTEM/APPDATA:" + keep,)
    if args.sb:
        kw.update(sb=True, cfg=1)
    if args.floppy:
        kw.update(bimg=os.path.join(ROOT, "build", "regulus.img"),
                  btype="1_44")
        pkgs = []
    else:
        pkgs = [pkg]
    box = os88bochs.Box(out, pkgs, build=BUILD, **kw)
    print("regulusmega: Bochs pid %d, out %s, display %s" % (box.p.pid, out, disp),
          flush=True)
    TPS = 18.2

    def ticks():
        return int.from_bytes(box.read(box.sym("ticks"), 2), "little")

    def gsleep(secs):
        t = ticks()
        # host: Bochs has no guest-clock wait; the condition is guest state, poll is the read interval
        box.until(lambda: (ticks() - t) & 0xFFFF >= secs * TPS,
                  "%g guest s" % secs, 60 + secs * 10, poll=0.25)

    def dbase():
        """the linear base of the debug block NOW"""
        if box.in_fsx():
            rseg = int.from_bytes(box.read(box.sym("fsx_rseg"), 2), "little")
            rmode = box.read(box.sym("fsx_rmode"), 1)[0]
            if rmode:
                return rseg * 16 + DBG
        b = box.pkg_base("Regulus")
        return None if b is None else b + DBG

    def blk():
        a = dbase()
        if a is None:
            return None
        r = box.read(a, K["RRDB_SIZE"])
        if r[:4] != b"RRDB":
            return {"bad": r[:8].hex()}
        u16 = lambda o: int.from_bytes(r[o:o + 2], "little")
        u32 = lambda o: int.from_bytes(r[o:o + 4], "little")
        i = box.read(a - DBG + u16(K["RRDB_INFO"]), K["RRI_SIZE"])
        sres = list(box.read(a - DBG + u16(K["RRDB_SRES"]), NS))
        iw = lambda o: int.from_bytes(i[o:o + 2], "little")
        return dict(kind=i[4], snd=i[5], fm=i[6], sres=sres,
                    cread=iw(K["RRI_CREAD"]), cres=iw(K["RRI_CRES"]),
                    cmiss=iw(K["RRI_CMISS"]),
                    cevict=iw(K["RRI_CEVICT"]), doors=iw(K["RRI_DOORS"]),
                    mode=r[5], flags=r[6], err=r[7], ticks=u32(8),
                    frames=u32(12), spine=u16(16),
                    slotseg=[u16(K["RRDB_SLOTSEG"] + 2 * j)
                             for j in range(NS)],
                    slotid=list(r[K["RRDB_SLOTID"]:K["RRDB_SLOTID"] + NS]),
                    fsxm=r[K["RRDB_FSXM"]], seq=r[K["RRMB_SEQ"]],
                    res0=u16(K["RRMB_RES0"]), res1=u16(K["RRMB_RES1"]),
                    trace=u16(K["RRDB_TRACE"]), addr=a)

    def stateb():
        """STATE's bytes (the real-mode bracket: its segment is a paragraph)."""
        bb = blk()
        if not bb or not box.in_fsx():
            return None
        a = bb["addr"]
        seg = int.from_bytes(box.read(a + K["RRDB_SEGS"], 2), "little")
        base = box.sel_base(seg) if bb["flags"] & 8 else seg * 16
        return box.read(base, K["RRST_NAV"] + S.nvb()["SIZE"])

    def panel():
        """SCENE's panel record's serial (17.12: 0, no panel)"""
        bb = blk()
        if not bb or not box.in_fsx():
            return None
        seg = int.from_bytes(box.read(bb["addr"] + K["RRDB_SEGS"]
                                      + 2 * K["RRSEG_SCENE"], 2), "little")
        base = box.sel_base(seg) if bb["flags"] & 8 else seg * 16
        return box.read(base + K["RRSP"] + K["RRSP_SERIAL"], 1)[0]

    def navb():
        raw = stateb()
        return None if raw is None else N.NavView(bytearray(
            raw[K["RRST_NAV"]:K["RRST_NAV"] + S.nvb()["SIZE"]]))

    def simb():
        raw = stateb()
        return None if raw is None else S.unpack_into(
            S.Rec(S.STATE), S.STATE, bytes(raw[:S.STATE_SIZE]))

    def hold(k, cond, what, secs=60):
        """a HELD key until cond(NavView) (NAV samples the key map a frame)"""
        box.xd("keydown", k)
        try:
            # host: Bochs has no guest-clock wait; the condition is guest state, poll is the read interval
            box.until(lambda: (lambda v: v is not None and cond(v))(navb())
                      or box.faults(), what, secs, poll=0.1)
        finally:
            box.xd("keyup", k)
        gsleep(0.3)

    def show(tag):
        b = blk()
        print("   [%s] %s" % (tag, b), flush=True)
        return b

    def shot(name):
        box.shot(os.path.join(out, name + ".png"))

    def moving(secs=2.0):
        b0 = blk()
        gsleep(secs)
        b1 = blk()
        return b0, b1, (b1 and b0 and b1.get("frames", 0) > b0.get("frames", 0))

    def mbox(cmd, a0=0, a1=0, secs=30):
        """the mailbox (REGULUS-SPEC 9): ARGs, then CMD; wait on SEQ"""
        a = dbase()
        seq = box.read(a + K["RRMB_SEQ"], 1)[0]
        box.dbg(["setpmem 0x%x 2 0x%x" % (a + K["RRMB_ARG0"], a0),
                 "setpmem 0x%x 2 0x%x" % (a + K["RRMB_ARG1"], a1),
                 "setpmem 0x%x 1 0x%x" % (a + K["RRMB_CMD"], cmd)])
        # host: Bochs has no guest-clock wait; the condition is guest state, poll is the read interval
        box.until(lambda: box.read(a + K["RRMB_SEQ"], 1)[0] != seq,
                  "the mailbox's answer to %d" % cmd, secs, poll=0.2)
        r = box.read(a + K["RRMB_RES0"], 4)
        return (int.from_bytes(r[0:2], "little"),
                int.from_bytes(r[2:4], "little"))

    def to_mode(row, what, secs=90):
        box.until(lambda: (lambda b: b and b.get("mode") == row and
                           box.in_fsx() and b.get("frames", 0) > 3)(blk())
                  or box.faults(), what, secs)
        gsleep(1)
        return show(what)

    def segbase(i):
        bb = blk()
        seg = int.from_bytes(box.read(bb["addr"] + K["RRDB_SEGS"] + 2 * i, 2),
                             "little")
        return box.sel_base(seg) if bb["flags"] & 8 else seg * 16

    def lane_leg():
        """10b. A LANE on kern_mega (REGULUS-SPEC 18.20, 18.23.5): NEW RUN
        2A17 from the title, a gate's choice poked (RRSL_LANE, as G5's
        choosing form writes it) for the home node's first neighbour, the
        mode row LANE, the arrival - RRST_SYS the destination's record byte
        for byte, the RUN block's node and from, at the gate named for the
        node left - then Esc: the run saved, the TITLE."""
        import rrgal as G
        box.key("2")                    # SLOT 2 (19.7): selected, no disk
        gsleep(1)
        box.dbg(["setpmem 0x%x 1 1" % (dbase() - DBG + K["RR_OPT_OFF"] + K["RRO_DEBUG"])])
        box.key("Return")               # NEW RUN, the empty slot's first choice:
        gsleep(1)                       # SHIPS (DEBUG mode: the seed SHL's 2A17,
        for _ in range(2):              # not rolled). Tab to PILOT, Tab to the
            box.key("Tab")              # HUB, the cursor on START RUN (RR_ABI 93,
            gsleep(1)                   # REGULUS-SPEC 15.10; regulusgen.nr_pages)
        # - and NOT Enter on it yet: the pages' walk is shorter than the five
        # steps it replaced, so the old four Enters STARTED the run here, the
        # composer still home, and the Enter below found no door to take
        # NEW RUN ACROSS A RETURN DOOR (REGULUS-SPEC 7.4, 18.22): the
        # composer's home forgotten (RRMB_EVICT RRM_CK) and the Skirmish's
        # CORSAIR in the art buffer, so NEW RUN's WREN wants the composer,
        # which a real-mode bracket cannot read (its table refuses READ_AT
        # and DECOMP, SPEC.md 53.2.3; every other bracket reads it inside,
        # REGULUS-SPEC 13.2.1) - rr_ckpose leaves by the
        # return door, and SHL is INITed
        # again on the way back in. NEW RUN's pending SET-UP must come
        # through it (RR_ABI 104: the RUN block's RUNF_FRESH, the pilot in
        # STATE's RRST_NPIL): the door taken, then the run DOCKED. Red before
        # RR_ABI 78: SHL's pending save came back 0 and LOADING... held the
        # view for ever; since 104 there is no save at the start at all
        mbox(K["RRMB_EVICT"], K["RRM_CK"])  # (RR_ABI 87: the composer stays
        b0 = blk() or {}                    # home - forget it, so the run's
        m4 = (b0.get("sres") or [0] * NS)[K["RRS_M4"]]  # cockpit asks the
        doors0 = b0.get("doors", 0)         # return door for it)
        box.key("Return")
        try:
            box.until(lambda: (lambda b: b and (b.get("doors", 0) > doors0) != args.pm
                               and box.in_fsx() and b.get("frames", 0) > 3
                               and b.get("mode") == K["RRMO_STATION"])(blk())
                      or box.faults(), "NEW RUN docked after the "
                      "composer's return door", 90)
        except RuntimeError:
            pass
        bb = blk() or {}
        door = bb.get("doors", 0) > doors0      # (RRMEGA_PM: a protected
        want(m4 == K["RRM_STN"] and door != args.pm  # one reads it inside)
             and bb.get("mode") == K["RRMO_STATION"] and bb.get("err") == 0,
             "10b. NEW RUN with STN in M4: the composer %s (doors %s "
             "-> %s, M4 held %s) and the run's set-up made, docked "
             "(mode %s)" % ("read inside the bracket, no door" if args.pm else
                            "by the RETURN DOOR", doors0, bb.get("doors"), m4,
                            bb.get("mode")))
        # NEW RUN starts DOCKED (RR_ABI 72): SYSTEM only until its set-up is
        # made (no save there since RR_ABI 104), then the home STATION - with, a slot's first run, the
        # arrival's pages over it (19.13.1: RUN's run_intro 1 -> 2 -> 0, Esc
        # each). Waiting on SYSTEM here caught that window or did not; the
        # STATION is waited for, its pages passed, and LEAVE taken
        # (regulusgen.undock's sequence) before the gate's choice is poked.
        try:
            to_mode(K["RRMO_STATION"], "NEW RUN 2A17: docked at the home station", 60)
            docked = True
        except RuntimeError:
            docked = False
        bb = blk() or {}
        want(docked, "10b. NEW RUN starts DOCKED at the home station (19.7, RR_ABI 72) - "
             "mode %s (its set-up never made)" % (bb.get("mode"),))
        if docked:
            intro = K["RRST_RUN"] + G.run_at("run_intro")
            for _ in range(3):
                if not box.read(segbase(K["RRSEG_STATE"]) + intro, 1)[0]:
                    break
                box.key("Escape")       # past one of the arrival's pages
                gsleep(1)
            want(not box.read(segbase(K["RRSEG_STATE"]) + intro, 1)[0],
                 "10b. NEW RUN: the arrival's pages passed by Esc (run_intro 0)")
            box.key("Escape")           # LEAVE the home station (its save)
            to_mode(K["RRMO_SYSTEM"], "NEW RUN 2A17: LEAVE -> fly")
            box.until(lambda: box.read(segbase(K["RRSEG_SCENE"]) + K["RRSL"]
                                       + K["RRSL_NHOLD"], 1)[0] == 0
                      or box.faults(), "LEAVE's save note to go", 30)
        b = show("NEW RUN 2A17: flying")    # (undocked, or never docked: the
                                            # lane below is tested either way)
        box.until(lambda: (lambda v: v is not None and v.mode == N.NM_AREA)(navb())
                  or box.faults(), "NAV in AREA at the run's start", 60)
        g = G.galaxy(0x2A17)
        home = g["home"]
        to = g["nodes"][home]["nb"][0]
        LANE["to"] = to
        run = K["RRST_RUN"]
        raw = box.read(segbase(K["RRSEG_STATE"]), K["RRST_RUN"] + 16)
        want(b and b["mode"] == K["RRMO_SYSTEM"] and raw[run:run + 2] == b"RN"
             and raw[run + K["RRRN_NODE"]] == home,
             "10b. NEW RUN: a run's SYSTEM at the home node (mode %s, magic %r, "
             "node %d, want %d)" % (b and b["mode"], bytes(raw[run:run + 2]),
                                    raw[run + K["RRRN_NODE"]], home))
        shot("10b-run")
        gsleep(2)
        sc = segbase(K["RRSEG_SCENE"])
        nvj = segbase(K["RRSEG_STATE"]) + K["RRST_NAV"] + N.nav_off("jfuel")
        box.dbg(["setpmem 0x%x 1 0x%x" % (nvj, 3)])     # (REGULUS-SPEC 27.5: a run
        box.dbg(["setpmem 0x%x 1 0x%x" % (sc + K["RRSL"] + K["RRSL_LANE"], to + 1)])  # starts EMPTY)
        box.until(lambda: (blk() or {}).get("mode") == K["RRMO_LANE"]
                  or box.faults(), "the lane", 30)
        b = show("lane")
        want(b and b["mode"] == K["RRMO_LANE"], "10b. the gate's choice: the "
             "mode row LANE (mode %s)" % (b and b["mode"]))
        gsleep(1)
        shot("10b-lane")
        box.until(lambda: (lambda b, v: b and v and b.get("mode") ==
                           K["RRMO_SYSTEM"] and v.mode == N.NM_AREA)(blk(), navb())
                  or box.faults(), "the lane's arrival", 120)
        want_sys = G.system_bytes(G.generate(G.node_context(g, to)))
        raw = box.read(segbase(K["RRSEG_STATE"]), K["RRST_RUN"] + 16)
        got = bytes(raw[K["RRST_SYS"]:K["RRST_SYS"] + len(want_sys)])
        kk = next((i for i in range(len(want_sys)) if got[i] != want_sys[i]), None)
        sy = G.generate(G.node_context(g, to))
        nv = navb()
        here = sy["pois"][nv.here]["name"] if nv and nv.here != 0xFF else None
        want(kk is None and raw[run + K["RRRN_NODE"]] == to
             and raw[run + K["RRRN_FROM"]] == home
             and here == (">" + g["nodes"][home]["name"])[:8] and not box.faults(),
             "10b. the ARRIVAL (%s -> %s): RRST_SYS the node's record (first "
             "difference %s), run node %d from %d, here %r"
             % (g["nodes"][home]["name"], g["nodes"][to]["name"], kk,
                raw[run + K["RRRN_NODE"]], raw[run + K["RRRN_FROM"]], here))
        shot("10b-arrived")
        box.key("Escape")               # LEAVE? Y/N, the flight paused, and a
        box.until(lambda: (blk() or {}).get("flags", 0) & K["RRDF_PAUSE"]
                  or box.faults(), "Esc: LEAVE?", 60)     # second Esc: yes
        box.key("Escape")               # (REGULUS-SPEC 19.12.2)
        box.until(lambda: (blk() or {}).get("mode") == K["RRMO_TITLE"]
                  or box.faults(), "Esc: the run saved, the title", 60)
        gsleep(1)
        b = show("Esc: saved")
        want(b and b["mode"] == K["RRMO_TITLE"] and b["err"] == 0 and not box.faults(),
             "10b. Esc in the run: the TITLE, no RRE (mode %s, err %s)"
             % (b and b["mode"], b and b["err"]))

    t0 = time.time()
    try:
        box.up()
        print("regulusmega: desktop after %.0fs" % (time.time() - t0), flush=True)
        if args.floppy:
            box.capture()
            box.dbl(591, 105, "B:'s Disk window")
            shot("00-bwin")
            box.dbl(150, 123, "REGULUS's start", lock=False)
        else:
            box.megarun()
        box.until(lambda: box.pkg_base("Regulus"), "Regulus started", 180)
        rb = box.pkg_base("Regulus")
        print("regulusmega: Regulus up after %.0fs, region at %06X"
              % (time.time() - t0, rb), flush=True)
        box.ui_done("the window's paint", secs=60)
        shot("01-window")
        show("window")
        f = box.faults()
        want(not f, "1. launch: no fault (%s)" % (f,))

        # --- 2. the door: Enter -----------------------------------------
        box.key("Return")
        box.until(lambda: box.in_fsx() or box.faults(), "the bracket", 180)
        want(box.in_fsx(), "2. the door: the bracket is up")
        rmode = box.read(box.sym("fsx_rmode"), 1)[0]
        rseg = int.from_bytes(box.read(box.sym("fsx_rseg"), 2), "little")
        print("regulusmega: fsx_rmode %d fsx_rseg %04X" % (rmode, rseg))
        box.until(lambda: (blk() or {}).get("frames", 0) > 5 or box.faults()
                  or not box.in_fsx(), "title frames", 120)
        b = show("title")
        want(b and b.get("mode") == 0 and b.get("err") == 0,
             "2. title: mode 0, no RRE (err %s)" % (b and b.get("err")))
        want(b and bool(b.get("flags", 0) & 8) == args.pm,
             "2. the bracket is %s mode (RRDF_PM; flags %s)"
             % ("PROTECTED" if args.pm else "REAL", b and b.get("flags")))
        b0, b1, mv = moving()
        want(mv, "2. title frames move")
        shot("02-title")

        # --- 3. setup -----------------------------------------------------
        box.key("Down")                 # QUICK SKIRMISH (19.7.1: the front screen's second choice)
        gsleep(0.5)
        box.key("Return")
        box.until(lambda: (blk() or {}).get("mode") == 1 or box.faults(),
                  "setup", 60)
        gsleep(1.5)
        b = show("setup")
        want(b and b.get("mode") == 1 and b.get("err") == 0, "3. setup")
        shot("03-setup")

        # --- 4. flight ----------------------------------------------------
        # (a SKIRMISH by the mailbox, the regulusframe way: SETUP's Enter
        # flies the SYSTEM row's REGULUS since REGULUS-SPEC 18.26.5)
        mbox(K["RRMB_MODE"], K["RRMO_FLIGHT"])
        box.until(lambda: (blk() or {}).get("mode") == 2 or box.faults(),
                  "flight", 60)
        gsleep(2)
        b0, b1, mv = moving(3)
        show("flight")
        want(b1 and b1.get("mode") == 2 and mv and
             b1["ticks"] > b0["ticks"], "4. flight: ticks and frames move "
             "(ticks %s->%s, frames %s->%s)" % (
                 b0 and b0.get("ticks"), b1 and b1.get("ticks"),
                 b0 and b0.get("frames"), b1 and b1.get("frames")))
        shot("04-flight")
        if b1 and b1.get("fsxm") == 5:      # VP: the page flip (8.3)
            a = dbase()
            comp = int.from_bytes(box.read(a + 18 + 4, 2), "little")
            if b1["flags"] & 8:             # a selector: its base
                cb = box.sel_base(comp)
            else:
                cb = comp * 16
            # (REGULUS-SPEC 18.23.5) THE FRAME COUNT AND THE PAGE IN ONE
            # STOP, until two samples an ODD number of frames apart: Bochs's
            # clock is its instruction count, so a frame costs the same ticks
            # every time and a fixed cadence of 3 ticks could land on an even
            # number of frames every sample - one page seen while VP flipped
            # every frame. The cadence now varies (1, 2, 3 ticks) and the
            # sampling goes on until the parity has been seen to change.
            seen, smp, odd = set(), [], False
            for k in range(40):
                fr, hs = box.reads([(a + 12, 4), (cb + K["RRD_HSEG"], 2)])
                fr, hs = int.from_bytes(fr, "little"), int.from_bytes(hs, "little")
                if smp and (fr - smp[-1][0]) & 1:
                    odd = True
                smp.append((fr, hs))
                seen.add(hs)
                if odd and len(seen) == 2:
                    break
                gsleep((k % 3 + 1) / TPS)
            want(odd and len(seen) == 2, "4. VP flips: the hidden page alternates "
                 "(RRD_HSEG %s over frames %s)" % (
                     sorted("%04X" % v for v in seen),
                     [f - smp[0][0] for f, _ in smp][:12]))
        r = mbox(1, 41)
        want(r[0] == 42, "4. the mailbox answers a ping (%s)" % (r,))
        a = dbase()
        o = box.read(a - DBG + K["RR_OPT_OFF"], K["RRO_SIZE"])
        want(o[K["RRO_NOFACE"]] == 0, "4. the portraits ON in the flight "
             "(RRO_NOFACE %d)" % o[K["RRO_NOFACE"]])
        want(o[K["RRO_FACET"]] == 0, "4. FULL backdrops on a 286 or later (Bochs's 386: "
             "OSAPI_CPU_INFO past CPU_8086, REGULUS-SPEC 5.3) - RRO_FACET %d" % o[K["RRO_FACET"]])
        want(o[K["RRO_ILACE"]] == 0, "4. the backdrop WHOLE on a 286 or later's VGA (the "
             "interlace defaults on there on Hercules alone, REGULUS-SPEC 5.3) - RRO_ILACE %d"
             % o[K["RRO_ILACE"]])

        # --- 5. fly: keys held --------------------------------------------
        box.xd("keydown", "Left", "keydown", "space")
        gsleep(2)
        box.xd("keyup", "Left", "keyup", "space")
        b = show("flown")
        shot("05-flown")
        want(b and b.get("mode") in (2, 3) and not box.faults(),
             "5. flew with keys held")

        # --- 6. F9: save ------------------------------------------------
        box.key("F9")
        gsleep(2)
        b = show("F9")
        shot("06-f9")
        want(b and b.get("err") == 0, "6. F9: no RRE")

        # --- 7. Shift+F10: nothing in a release package (REGULUS-SPEC 16) --
        box.key("shift+F10")
        gsleep(2)
        b = show("F10")
        shot("07-f10")
        want(b and not (b.get("flags", 0) & 2) and b["slotid"][5] == 0
             and b.get("err") == 0,
             "7. Shift+F10 in the release package loads nothing - DBG is a "
             "debug package's (flags %s, err %s, X1 %s)" % (
                 b and b.get("flags"), b and b.get("err"),
                 b and b["slotid"][5]))

        # --- 8. SYSTEM BY KEYS: the SYSTEM row at REGULUS ----------------
        M2, NAV = K["RRS_M2"], K["RRM_NAV"]
        want(b and b["slotid"][M2] == 0, "8. slot M2 is empty in a "
             "skirmish (%s)" % (b and b["slotid"]))
        cread = b and b.get("cread")
        box.key("Escape")
        to_mode(K["RRMO_SETUP"], "Esc -> SETUP")
        box.key("Down", "Down")
        gsleep(0.5)
        # (the SYSTEM row's default is REGULUS: REGULUS-SPEC 18.26.5). SETUP's
        # Enter is a SKIRMISH since 18.26.5 - a random place, the ENEMY row's
        # ship hostile - so the STATION FLIGHT this step is about is poked as
        # regulusnavkeys.station_flight pokes it on MartyPC: RRST_SCEN set
        # (SETUP's default ships, CORSAIR v gunship; RRSNF_SET | NEW | SYS,
        # REGULUS) and mode SYSTEM asked by the mailbox
        fl = K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"]
        sc = segbase(K["RRSEG_STATE"]) + K["RRST_SCEN"]
        box.dbg(["setpmem 0x%x 1 0x%x" % (sc + k, v) for k, v in
                 enumerate(struct.pack("<BBHBBH", 2, 1, 1, fl, 0, 0))])
        mbox(K["RRMB_MODE"], K["RRMO_SYSTEM"])
        b = to_mode(K["RRMO_SYSTEM"], "SETUP's SYSTEM row at REGULUS: the station flight")
        # every jump in REGULUS crosses a zone: its dangers poked to 0, so
        # the arrival below is certain whatever seed the clock gave
        import rrgal as G
        sa = segbase(K["RRSEG_STATE"]) + K["RRST_SYS"]
        c = G.parse_record(bytes(box.read(sa, 512)))
        c["danger"] = 0
        for z in c["zones"]:
            z["danger"] = 0
        box.dbg(["setpmem 0x%x 1 0x%x" % (sa + k, v)
                 for k, v in enumerate(G.system_bytes(c))
                 if v != box.read(sa + k, 1)[0]])
        nv = navb()
        want(b and b["slotid"][M2] == NAV and b["cread"] == cread
             and b["err"] == 0 and nv and nv.here == START,
             "8. SYSTEM by keys: NAV in M2, resident, no part read, "
             "at LASTPORT (M2 %s, parts read %s -> %s, here %s)"
             % (b and b["slotid"][M2], cread, b and b["cread"],
                nv and nv.here))
        shot("08a-system")
        hold("n", lambda v: v.flags & N.NVF_OVERLAY, "N: the overlay")
        nv = navb()
        want(nv and nv.flags & N.NVF_OVERLAY, "8. N held: the overlay on "
             "(NAV flags %s)" % (nv and nv.flags))
        seen = []
        for _ in range(len(SY["pois"]) + 2):
            nv = navb()
            if nv.sel == DEST and seen:
                break
            hold("Tab", lambda v, b0=nv.sel: v.sel != b0, "Tab")
            seen.append(navb().sel)
        nv = navb()
        want(nv.sel == DEST and len(seen) >= 3, "8. Tab round to QUARRY "
             "(the selection %s)" % seen)
        shot("08b-selected")
        hold("j", lambda v: v.mode in (N.NM_SPOOL, N.NM_JUMP), "J: the spool")
        b = to_mode(K["RRMO_JUMP"], "the jump")
        want(b and b["mode"] == K["RRMO_JUMP"] and navb().dest == DEST,
             "8. J held: the spool and the JUMP (bound for %s)" % navb().dest)
        shot("08c-jump")
        box.until(lambda: (lambda b, v: b and v and b.get("mode") ==
                           K["RRMO_SYSTEM"] and v.mode == N.NM_AREA)(blk(), navb())
                  or box.faults(), "the arrival", 180)
        nv, st = navb(), simb()
        want(nv and nv.here == DEST and st and not st.flags & S.SF_ENEMY
             and not box.faults(), "8. the ARRIVAL at QUARRY (here %s, "
             "flags %s)" % (nv and nv.here, st and st.flags))
        shot("08d-arrived")
        tick0 = st and st.tick

        # --- 9. a MISS: the return door (STN: RR_ABI 70, no cache) -------
        M4, STN = K["RRS_M4"], K["RRM_STN"]
        mbox(K["RRMB_UNLOAD"], M4)
        b0 = blk()
        was = b0 and b0["sres"][M4] == STN
        r = mbox(K["RRMB_EVICT"], STN)
        b = show("evicted")
        want(b and b["sres"][M4] != STN and
             (r[0] == 0 and b["cevict"] == 1 if was else
              r[0] == K["RRE_NOMOD"] and b["cevict"] == 0),
             "9. STN not resident in M4 (it was %s; RRMB_EVICT answered %04X, "
             "evictions %s)" % ("resident" if was else "not: the composer's",
                                r[0], b and b["cevict"]))
        doors = b and b["doors"]
        cread = b and b["cread"]
        # THE LINK OUTLIVES THE DOOR (REGULUS-SPEC 7.4, RR_ABI 78): what the
        # flight asked through SCENE's link before a return door is still
        # asked after it - a dock at KEYSTONE (REGULUS' SECOND station:
        # RRSL_STN its POI + 1, as NAV's dock writes it) opens KEYSTONE, not
        # the record's first station. Red before 78: SCR's INIT, run again
        # by the door, zeroed the link
        stn_ask = next(i for i, p in enumerate(SY["pois"])
                       if p["name"] == "KEYSTONE") + 1
        box.dbg(["setpmem 0x%x 1 0x%x" % (segbase(K["RRSEG_SCENE"]) + K["RRSL"]
                                          + K["RRSL_STN"], stn_ask)])
        a_ = dbase()
        box.dbg(["setpmem 0x%x 2 0x%x" % (a_ + K["RRMB_ARG0"],
                                          K["RRMO_HOLD"]),
                 "setpmem 0x%x 1 0x%x" % (a_ + K["RRMB_CMD"],
                                          K["RRMB_MODE"])])
        box.until(lambda: (lambda b: b and b.get("doors", 0) > doors and
                           box.in_fsx() and b.get("frames", 0) > 3)(blk())
                  or box.faults(), "the return door", 180)
        gsleep(1)
        b = show("returned")
        want(b and b["mode"] == K["RRMO_HOLD"] and b["slotid"][M4] == STN
             and b["cmiss"] == 1 and b["cread"] == cread + 1 and
             b["err"] == 0 and box.in_fsx(),
             "9. the RETURN DOOR: left the bracket, read ONE part, came "
             "back into the HOLD with STN (misses %s, parts read %s -> %s, "
             "doors %s -> %s)" % (b and b["cmiss"], cread, b and b["cread"],
                                  doors, b and b["doors"]))
        got_stn = box.read(segbase(K["RRSEG_SCENE"]) + K["RRSL"] + K["RRSL_STN"], 1)[0]
        want(got_stn == stn_ask, "9. the link outlived the RETURN DOOR: RRSL_STN %d "
             "(asked %d, KEYSTONE's; 0 = SCR's INIT zeroed the link)"
             % (got_stn, stn_ask))
        want(b and bool(b.get("flags", 0) & 8) == args.pm,
             "9. the bracket it came back into is %s mode"
             % ("PROTECTED" if args.pm else "REAL"))
        box.key("i")                    # the hold closed: SYSTEM, NAV's flight
        b = to_mode(K["RRMO_SYSTEM"], "I: back to SYSTEM")
        nv, st = navb(), simb()
        want(st and tick0 is not None and st.tick > tick0 and nv.here == DEST,
             "9. the flight CONTINUED through the door (tick %s -> %s, here %s)"
             % (tick0, st and st.tick, nv and nv.here))
        gsleep(1.0)
        shot("09-returned")
        # THE COCKPIT after the return door (Q130): the door resumed the HOLD,
        # an RRMF_CKPT mode, and I's SYSTEM sets no video mode after one - so
        # the bracket's first mode set must have drawn the cockpit for it
        # (regulus.asm's rr_video: CX = RRMF_VSET | RRMF_CKPT). The panel
        # under the view, mode 0Dh doubled in Bochs's window: lit pixels, not
        # black (it was 0 of 73,600 with CX = RRMF_VSET alone; ~41,000 lit)
        from PIL import Image
        im = Image.open(os.path.join(out, "09-returned.png")).convert("RGB")
        lit = sum(1 for x in range(640) for y in range(275, 390)
                  if im.getpixel((x, y)) != (0, 0, 0))
        want(lit > 20000, "9. the cockpit stands after the return door into "
             "the HOLD and I to SYSTEM (%d lit pixels under the view)" % lit)
        f = box.faults()
        want(not f, "9. no fault (%s)" % (f,))

        # --- 10. Esc out ---------------------------------------------------
        # at QUARRY with the overlay on and the planet on the nose NAV has
        # the POI's CONSOLE form open (17.12, Wave N6): Esc puts THAT away
        # first, and the flight goes on - the next Esc is SHL's
        pan = panel()
        print("regulusmega: at QUARRY the panel serial is %s" % pan, flush=True)
        if pan:
            box.key("Escape")
            box.until(lambda: not panel() or box.faults(), "the form put "
                      "away", 60)
            gsleep(1)
            b = show("Esc: the form")
            want(b and b.get("mode") == K["RRMO_SYSTEM"] and not panel(),
                 "10. Esc puts the console form away, still in SYSTEM "
                 "(mode %s, serial %s)" % (b and b.get("mode"), panel()))
        for want_mode, what in ((1, "setup"), (0, "title")):
            box.key("Escape")
            box.until(lambda: (blk() or {}).get("mode") == want_mode or
                      box.faults(), what, 60)
            gsleep(1)
            b = show("Esc " + what)
            want(b and b.get("mode") == want_mode, "10. Esc -> " + what)
        box.key("Escape")
        box.until(lambda: not box.in_fsx() or box.faults(),
                  "the bracket's end", 60)
        want(not box.in_fsx(), "10. Esc on the title leaves the bracket")
        box.ui_done("the desktop back", secs=60)
        shot("08-desk")
        b = show("after")
        want(b and b.get("err") == 0, "10. no RRE after the bracket")

        cread = b and b.get("cread")
        # --- 10. a SECOND door: no disk at all (resident modules, 7.4) ------
        box.key("Return")
        box.until(lambda: box.in_fsx() or box.faults(), "bracket 2", 120)
        box.until(lambda: (blk() or {}).get("frames", 0) > 5 or
                  box.faults(), "title frames (2)", 120)
        b = show("door 2")
        want(b and b.get("cread") == cread and b.get("err") == 0,
             "10. the second door read no part (RRI_CREAD %s -> %s)"
             % (cread, b and b.get("cread")))
        box.key("shift+F10")            # (a release package: no DBG, 16)
        gsleep(2)
        b = show("F10 (2)")
        want(b and not (b.get("flags", 0) & 2) and b["slotid"][5] == 0
             and b.get("err") == 0,
             "10. Shift+F10 on the title loads nothing (no DBG in a release "
             "package)")
        shot("09-door2-f10")
        lane_leg()
        box.key("Escape")
        box.until(lambda: not box.in_fsx() or box.faults(),
                  "the bracket's end (2)", 60)
        want(not box.in_fsx(), "10. Esc leaves again")
        box.ui_done("the desktop back (2)", secs=60)
        # --- 10. close ----------------------------------------------------
        # --- 10. close the window: the close box at the title bar's left -
        box.capture()
        box.click(67, 64, "the close box")
        box.until(lambda: box.pkg_base("Regulus") is None or box.faults(),
                  "Regulus closed", 60)
        want(box.pkg_base("Regulus") is None, "11. the window closes")
        shot("10-closed")
        f = box.faults()
        want(not f, "11. no fault anywhere (%s)" % (f,))
        # --- 11. F9's file, off the disk, replayed by rrsim -----------------
        box.stop()
        env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
        if args.floppy:
            img = os.path.join(out, "b.img")
            src = "::FLIGHT00.RRC"
        else:
            d = open(os.path.join(out, "c.img"), "rb").read()
            lba, n = struct.unpack_from("<II", d, 0x1C6)
            img = os.path.join(out, "cpart.img")
            open(img, "wb").write(d[lba * 512:(lba + n) * 512])
            src = "::RUN/FLIGHT00.RRC"
        rrc = os.path.join(out, "flight00.rrc")
        r = subprocess.run(["mcopy", "-o", "-i", img, src, rrc], env=env,
                           capture_output=True, text=True)
        if want(r.returncode == 0, "11. F9 wrote FLIGHT00.RRC (%s)"
                % r.stderr.strip()):
            r = subprocess.run([sys.executable, os.path.join(
                ROOT, "tools", "rrsim.py"), "play", rrc],
                capture_output=True, text=True)
            want(r.returncode == 0 and r.stdout.strip().endswith("OK"),
                 "11. rrsim replays it: %s" % r.stdout.strip()[-60:])
        if not args.floppy and LANE.get("to") is not None:
            # 10b's Esc saved the run: kern_mega's DEFERRED write (18.22,
            # RRSV_DEFER in a real-mode bracket), off C: and through
            # rrgal's fence - LIVE, at the node the lane arrived at
            # - the SLOT FILES (19.7.4): REGULUS2.SAV written whole at the
            # exit, LIVE at the lane's end, no other slot's file, and the
            # selection kept in REGULUS.CFG
            import rrgal as G
            import rrship as RS
            folder = {}
            for n in range(1, RS.SLOTS + 1):
                sv = os.path.join(out, "regulus%d.sav" % n)
                r = subprocess.run(["mcopy", "-o", "-i", img, "::SYSTEM/APPDATA/"
                                    + RS.slot_file(n), sv], env=env, capture_output=True,
                                   text=True)
                if r.returncode == 0:
                    folder[n] = open(sv, "rb").read()
            sl = RS.load_save(folder)
            why, rec = sl[1]
            want(why == RS.SW_OK and rec["state"] == RS.SS_LIVE
                 and rec["run"][G.run_at("run_node")] == LANE["to"]
                 and sorted(folder) == [2],
                 "11. 10b's Esc wrote REGULUS2.SAV after the bracket: by rrship's fence "
                 "%s, state %s, node %s, the slot files %r (want OK, LIVE, %d, slot 2's "
                 "alone)" % (why, rec and rec["state"],
                             rec and rec["run"][G.run_at("run_node")], sorted(folder),
                             LANE["to"]))
            cf = os.path.join(out, "regulus.cfg")
            r = subprocess.run(["mcopy", "-o", "-i", img, "::SYSTEM/APPDATA/REGULUS.CFG",
                                cf], env=env, capture_output=True, text=True)
            cfg = open(cf, "rb").read() if r.returncode == 0 else b""
            want(len(cfg) == 4 + K["RRO_NOPT"] and cfg[4 + K["RRO_SLOT"]] == 1,
                 "11. REGULUS.CFG keeps the selected slot (RRO_SLOT 1: slot 2): %r"
                 % cfg.hex())
    except Exception as e:
        FAILS.append("exception: %s" % e)
        print("regulusmega: EXCEPTION %s" % e, flush=True)
        try:
            print("regulusmega: faults %s" % (box.faults(),))
            show("at exception")
            shot("99-exception")
            print(box.dbg(["r", "sreg"]))
        except Exception as e2:
            print("regulusmega: (and %s)" % e2)
    finally:
        if not args.keep:
            box.stop()
    print("regulusmega: %s (%d failed) in %.0fs; out %s" % (
        "FAIL" if FAILS else "ok", len(FAILS), time.time() - t0, out))
    return 1 if FAILS else 0


if __name__ == "__main__":
    for p_ in ("build/mega.img", "build/megarun.o88", "build/mbr.bin",
               "build/regulus.o88"):
        need(p_)
    sys.exit(main())
