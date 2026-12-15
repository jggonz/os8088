#!/usr/bin/env python3
"""regulusmission - Regulus Run's MISSIONS taken off the STATION'S BOARD and
a DOCK step's talk before the station menu (REGULUS-SPEC 24.9, 24.6; wave
M4, the row `regulus-mission`) played on the emulated XT - CGA, Hercules and
VGA in turn (--only cga|herc|vga: one). A NEW RUN docked at its home
station, its seed CHOSEN (choose(): the first from 2A17 whose roll loads the
two missions' groups and whose boards are the premise below, by rrmsn's
Run.board - tests/regulusseed.py; `--pick-only` prints it):

  0. the menu's MISSIONS at the home (MERIDIAN's: nothing a tier-0 station
     of theirs posts) - the BOARD with every {B} `-`, st_bn 0; Esc; LEAVE;
     the station's faction byte in the system record written GORSE CO.'s
     (NEW RUN's seed is the title's, and GORSE's SPARE PUMP is the one
     mission a tier-0 station posts); the re-hail's REQUEST DOCKING;
  1. the menu's MISSIONS (live in a run, not NO MISSIONS YET): Enter opens
     STN's BOARD talk - its page TYPED and laid on a canvas equal to
     rrtalk.page with {B1}-{B3} the rows tools/rrmsn.py's Run.board draws
     for this station (the node, its POI, the faction, DRY, the jumps, the
     log) and board_row labels; STN's st_bo / st_bn its offers exactly;
  2. Enter (the text out), Enter on {B1}: `board 1` - the offer's own talk
     in REGULUS.ENC's chunk (the speaker the encounter topic, the node the
     header's), {0} the offer's pay; TAKE THE JOB: `mission 0` - the log's
     slot 0 is Run.act's, the crate (I_MSN0) in the hold; ON MY WAY: the
     STATION menu again, NAV's chunk descriptor as it was;
  3. the log written as WANTED: 1 PIRATE would leave it with its pirate
     gone - slot 1 at step 2, a DOCK at ANY station of its node (ML_TPOI
     0FFh: 24.4.1.1 claims it where the pirate died; written as this
     node, so this station is one); LEAVE,
     the re-hail's REQUEST DOCKING: the DOCK step's talk MG3CLAIM opens
     BEFORE the station menu (its node the step's); CLAIM THE BOUNTY: the
     slot freed, DONE 1, the credits + the pay, THE FEDS +1, SCALLYWAGS -1;
     REQUEST DOCKING: the station menu;
  4. (M4R, 24.10) GORSE's standing REP_BAR: re-docking opens BARRED in place
     of the menu with the fine; LEAVE launches; again, PAY: the fine taken,
     the standing REP_BAR + 1; REQUEST DOCKING: the menu, prices x (16 -
     s/4) / 16.

And first (REGULUS-SPEC 14.2) MISSIONS' opening keeps the sound going: the
longest gap between the sound's services under GAP_MS (sound_gap;
MSNGAPRED=1 its red arm).

MSNRED=1 is the red arm: slot 1 written at step 1 (the SHORT hunt, not the
DOCK) - no talk opens on docking and step 3 FAILS. MSNRED=2 is step 4's
(REGULUS-SPEC 24.10, M4R): the standing written REP_BAR + 1 - no BARRED. MSNSHOTS=dir keeps the
glass (build/regulus-proto/missions/ when unset).

    python3 tests/regulusmission.py [--only cga|herc|vga]
"""
import copy
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusarrival as RA                                 # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusseed as RSD                                   # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as MS                                          # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
GSEED = 0x2A17                      # (choose(): the model's pick)
NEEDS = ("THE SPARE PUMP", "WANTED: 1 PIRATE")
GORSE = 2
MLOG = K["RRST_RUN"] + K["RRRN_MLOG"]
HOLD = K["RRST_RUN"] + K["RRRN_HOLD"]
CRED = K["RRST_RUN"] + K["RRRN_CREDITS"]
ECHK = K["RRST_NAV"] + K["RRNV_ECHK"]
TALK = K["RRST_TALK"]
FEDS, SCW = 4, 3
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusmission: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("MSNSHOTS") or os.path.join(ROOT, "build", "regulus-proto", "missions")
    os.makedirs(d, exist_ok=True)
    wd, ht, data = m.fbuf(0)
    M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def model_of(gs, g, ld):
    """a roll's pool (rrenc.ram_load) as the guest loads it, the missions'
    names on the headers of every group it loaded -> (Run, {name: header})"""
    pool = [dict(set=r["set"], raw=E.record_bytes(r), sraw=r["sraw"]) for r in ld["pool"]]
    names = {}
    for sd in E.SETS:           # every set with missions: the content groups (23.19.9),
        if not sd.get("msns"):  # and a MEETING's (23.18: THE DESERTER on a board)
            continue
        for ms, pi in zip(sd["msns"], E.loaded_headers(ld, sd)):
            pool[pi]["name"] = ms["name"]
            names[ms["name"]] = pi
    return MS.Run(g, gs, pool), names


def model(g):
    """the pool as the guest loads it - at the BUILD's least machine's budget,
    the one every card's roll spends (REGULUS-SPEC 23.19.4) - the missions'
    names on their headers -> Run. The mission sets are CONTENT GROUPS
    (23.19): choose() picked a seed that rolls the ones this row flies"""
    ld = E.ram_load(GSEED, g, open(os.path.join(ROOT, "build", "rrgen", "regulus.enc"),
                                   "rb").read(), E.build_least())
    run, names = model_of(GSEED, g, ld)
    if not all(n in names for n in NEEDS):
        raise SystemExit("regulusmission: seed %04X's roll loads no %s (a content group, "
                         "REGULUS-SPEC 23.19): the pick and the model disagree"
                         % (GSEED, [n for n in NEEDS if n not in names]))
    return run, names


def choose(fly=False, tier=2):
    """THE SEED IS CHOSEN (REGULUS-SPEC 23.19: a galaxy loads 17-21 of its
    content groups): the first from 2A17 (tests/regulusseed.py) whose roll
    loads THE SPARE PUMP's and WANTED: 1 PIRATE's groups, whose home system
    has a planet (m1's place), and whose boards are the row's premise, by
    rrmsn's Run.board at the home station - its own faction's offering no
    SPARE PUMP; GORSE CO.'s (the faction byte the row writes) offering it;
    with `fly` (regulus-mission-flown) THE FEDS' at the home made tier
    `tier` offering WANTED - each with the station's DRY service either way
    -> the Seed, GSEED set"""
    global GSEED

    def need(s):
        if not s.rolls_msn(*NEEDS) or not s.of_kind(E.N.K_PLANET):
            return None
        g = copy.deepcopy(s.g)
        run, names = model_of(s.gs, g, s.ld)
        st = s.station
        hf = s.rec[16 + 16 * st + 10]
        # (2026-12-14) HERE's node and record, as open_board gives the Run on
        # the glass: without them Run.board draws BOARD_ROWS - no 24.9.4 cap
        # of 4 a system shared by its stations - and the pick read boards the
        # guest never shows (regulus-mission-flown's FEDS board: one row)
        run.here, run.rec = s.home, bytearray(s.rec)

        def offers(fac, dry, r=run):
            return [o["hdr"] for o in r.board(s.home, st, fac, dry)]
        pump, wanted = names[NEEDS[0]], names[NEEDS[1]]
        for dry in (False, True):
            if pump in offers(hf, dry) or pump not in offers(GORSE, dry):
                return None
        if fly:
            g["nodes"][s.home]["tier"] = tier
            for dry in (False, True):
                # the row takes THE SPARE PUMP first, at this station: its DRAW
                # row is TAKEN in the station's run record (24.9.1), and the
                # FEDS board is the same station's rows - WANTED must be on
                # another row than the pump's to be shown after it
                r2 = copy.deepcopy(run)
                o = next(o for o in r2.board(s.home, st, GORSE, dry) if o["hdr"] == pump)
                r2.stns = R.board_take(r2.stns, r2.bmask, s.home, st, o["row"])
                if wanted not in offers(FEDS, dry, r2):
                    return None
        return True
    sd, _ok = RSD.pick(need, "regulus-mission%s" % ("-flown" if fly else ""))
    GSEED = sd.gs
    return sd


def offer_at(m, p, board, hdr):
    """the board's row offering `hdr` (others may be posted at the same
    station, ahead of it: MISSIONS B and C) -> its index, the BOARD's
    selection moved down to it; None when the board does not offer it"""
    for i, o in enumerate(board):
        if o["hdr"] == hdr:
            for _ in range(i):
                NK.key(p, "ArrowDown", "Down: to the offer")
                p.wait_ticks(2)
            return i
    return None


def tlk(m, p, name, n=1):
    seg = p.block()["slots"]["M4"][0]
    return bytes(m.read((seg << 4) + RA.tl().label(name), n))


def card(rows):
    return {r: "".join(c).rstrip() for r, c in enumerate(rows)}


def board_is(m, p, lst, tag, rows, form, brows, bdest=()):
    """the BOARD node on the card equal to rrtalk.page, {B1}-{B3} Run.board's
    and (24.9.2) {D1}-{D3} where each goes, before it is taken"""
    name = RA.stn(m, p, lst, "st_tname", 10).split(b"\0")[0].decode("latin-1")
    ctx = TK.ctx_new(name=name, svc_not=RA.stn(m, p, lst, "st_tsvn")[0])
    ctx["board_rows"] = brows
    ctx["board_dest"] = bdest
    nd = TK.topic_nodes("HAILS")[TK.START("BOARD")]
    want, side, _l, _c = TK.page(nd, form, ctx)
    if side is not None:
        x0, x1 = TK.box_cells(form, side)
        for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
            rows[r][x0:x1] = [" "] * (x1 - x0)
    got = card(rows)
    for r, w in enumerate(want):
        check(got.get(r, "") == w, "%s: the BOARD: row %d %r (rrtalk %r)" % (tag, r, got.get(r), w))
    print("regulusmission: %s: the board %r" % (tag, [got.get(r, "") for r in range(len(want))]),
          flush=True)


def open_board(m, p, lst, tag, form, run, cells, nrows, sel, shotn):
    """MISSIONS on the station menu: the BOARD typed, checked against
    Run.board for this station -> (offers, the talk's ctx, NAV's chunk)"""
    seg4 = p.block()["slots"]["M4"][0]
    rb = RG.run_block(m, p)
    st = lambda nm: bytes(m.read((seg4 << 4) + lst.bss(nm), 1))[0]     # noqa: E731
    run.m[:] = RG.state_read(m, p, MLOG, MS.MSN_BYTES)
    run.stns = rb[K["RRRN_STNS"]:K["RRRN_STNS"] + 72]          # (24.9.1: the boards'
    run.bmask = bytearray(rb[K["RRRN_BMASK"]:K["RRRN_BMASK"] + 18])     # taken rows)
    here = rb[K["RRRN_NODE"]]             # (24.4.4, 24.9: STN resolves a step on
    run.here, run.rec = here, bytearray(RG.state_read(m, p, K["RRST_SYS"], 512))  # HERE's
    run.vis = struct.unpack_from("<H", rb, K["RRRN_VMAP"] + 2 * here)[0]   # node at once)
    c = TK.ctx_new()
    c.update(set=3, here=here, poi=rb[G.run_at("run_flags") + 1] - 1,
             sfac=st("st_sfac"), dry=bool(st("st_svc") & K["RRSS_JFUEL"]),
             jumps=struct.unpack_from("<H", rb, K["RRRN_JUMPS"])[0])
    board = run.board_of(c)
    while bytes(m.read((seg4 << 4) + sel, 1))[0] < R.M_MISSIONS:
        NK.key(p, "ArrowDown", "to MISSIONS")
        p.wait_ticks(2)
    echk0 = RG.state_read(m, p, ECHK, 6)
    rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
    check(RA.stn(m, p, lst, "st_pgk")[0] == 2 and tlk(m, p, "st_bn")[0] == len(board),
          "%s: MISSIONS: the pages %d, st_bn %d (want the talk, %d rows)"
          % (tag, RA.stn(m, p, lst, "st_pgk")[0], tlk(m, p, "st_bn")[0], len(board)))
    bo = tlk(m, p, "st_bo", 24)
    got = []
    for r in range(tlk(m, p, "st_bn")[0]):
        b = bo[8 * r:8 * r + 8]
        pay, v1 = struct.unpack("<HH", b[1:5])
        got.append(dict(hdr=b[0], pay=pay, v1=v1, tnode=b[5], back=bool(b[6]), ord=b[7]))
    wk = [{k: o[k] for k in ("hdr", "pay", "v1", "tnode", "back", "ord")} for o in board]
    check(got == wk, "%s: the board's offers: guest %r, rrmsn %r" % (tag, got, wk))
    board_is(m, p, lst, tag, rows, form, c["board_rows"], c["board_dest"])
    shot(m, tag, shotn + "-board")
    return board, c, echk0


GAP_MS = 100                        # (the board's opening: 825 ms on the CGA before)
SPL = None


def spine_label(name):
    """a label of the spine's listing (build/regulus.lst) -> its offset (its
    first line of code: a macro's expansion may lie between)"""
    global SPL
    if SPL is None:
        import os88build
        SPL = open(os88build.at("build/regulus.lst")).read().split("\n")
    for k, ln in enumerate(SPL):
        if re.search(r"\s%s:" % re.escape(name), ln):
            for j in range(k, k + 80):
                a = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", SPL[j])
                if a:
                    return int(a.group(1), 16)
    raise SystemExit("regulusmission: no %s in the spine's listing" % name)


def sound_gap(m, p, lst, tag, sel):
    """(REGULUS-SPEC 14.2, the owner 2026-12-15: "when going into a mission
    dialog the sound pauses") MISSIONS' first opening at the station - the
    HAILS topic UNPACKED and its line lists made again, the board drawn -
    with the sound's service point taking its periods all the way: the
    longest gap between two of rr_sndpt's periods taken, from the Enter to
    the typing, under GAP_MS (the rate's 27.5 ms a period; the typing's own
    gaps are ~35 ms). Esc back to the menu. MSNGAPRED=1 is the red arm: the
    spine's poll (rr_kpoll, rr_kpgo) made a bare `ret` - the stall again"""
    d = p.block()
    sp, seg4 = d["spine"], d["slots"]["M4"][0]
    if os.environ.get("MSNGAPRED") == "1":
        for nm in ("rr_kpoll", "rr_kpgo"):
            p._write(spine_label(nm), b"\xC3")
    while bytes(m.read((seg4 << 4) + sel, 1))[0] < R.M_MISSIONS:
        NK.key(p, "ArrowDown", "to MISSIONS")
        p.wait_ticks(2)
    p.wait_ticks(4)
    go = (sp << 4) + spine_label("..@rr_sndpt_go")
    cp = (sp << 4) + spine_label("rr_tpcopy")
    with M.bp_trace(m, go, cp, log=True, cap=20000) as tr:
        m.key("Enter")
        p.wait(lambda d: RA.stn(m, p, lst, "st_pgk")[0] == 2, "the BOARD talk", 20.0)
        p.wait_ticks(20)
    hs = tr.hits
    gs = [h["cycles"] for h in hs if h["addr"] == go & 0xFFFFF]
    unp = [h["cycles"] for h in hs if h["addr"] == cp & 0xFFFFF]
    worst = max((b - a for a, b in zip(gs, gs[1:])), default=0) * 1000.0 / 4772727
    print("regulusmission: %s: MISSIONS' opening: %d periods taken, the topic unpacked %d "
          "time(s), the longest gap %.1f ms" % (tag, len(gs), len(unp), worst), flush=True)
    check(unp and len(gs) > 10 and worst < GAP_MS,
          "%s: MISSIONS' opening: the topic unpacked %d time(s), %d services, the longest "
          "gap between the sound's services %.1f ms (want an unpack, and under %d)"
          % (tag, len(unp), len(gs), worst, GAP_MS))
    NK.key(p, "Escape", "Esc: NOTHING FOR ME")
    p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu again", 20.0)
    p.wait_ticks(6)


def one(tag, machine, form, lst):
    red = os.environ.get("MSNRED") == "1"
    SP, SH = RG._maps()
    g = G.galaxy(GSEED)
    run, names = model(g)
    cells, nrows = (56, 26) if form == "herc" else (32, 16)
    sel = lst.bss("st_sel")
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=GSEED, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        sound_gap(m, p, lst, tag, sel)
        # 0. the home station (MERIDIAN's): nothing of MISSIONS' posted
        # (MISSIONS B and C post MERIDIAN work there: open_board holds the
        # guest's rows to Run.board's either way)
        board, c, echk0 = open_board(m, p, lst, tag, form, run, cells, nrows, sel, "m0")
        check(names["THE SPARE PUMP"] not in [o["hdr"] for o in board],
              "%s: the home station's board: rrmsn %r (want no SPARE PUMP)"
              % (tag, c["board_rows"]))
        NK.key(p, "Escape", "Esc: NOTHING FOR ME")
        p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu again", 20.0)
        p.wait_ticks(6)
        # the station written GORSE CO.'s (the system record's faction byte,
        # as a GORSE station's reads): THE SPARE PUMP posted on re-docking
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.state_poke(m, p, K["RRST_SYS"] + 16 + 16 * c["poi"] + 10, bytes([GORSE]))
        RG.rehail_dock(m, p, tag)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "re-docked", 30.0)
        p.wait_ticks(6)
        # 1. MISSIONS: the BOARD
        board, c, echk0 = open_board(m, p, lst, tag, form, run, cells, nrows, sel, "m1")
        bi = offer_at(m, p, board, names["THE SPARE PUMP"])
        check(bi is not None,
              "%s: rrmsn's board at %d/%d (faction %d): %r (want THE SPARE PUMP on it)"
              % (tag, c["here"], c["poi"], c["sfac"], c["board_rows"]))
        if bi is None:
            return
        here, spoi = c["here"], c["poi"]
        # 2. {B<bi+1>}: the offer, TAKE THE JOB, ON MY WAY (each Enter on a
        # page whose text is out takes the selected choice)
        run.act(c, "board", [bi + 1])
        o = board[bi]
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        hdr = run.header(o["hdr"])
        v0 = struct.unpack("<H", RA.stn(m, p, lst, "st_tv0", 2))[0]
        check(RA.stn(m, p, lst, "st_tnode")[0] == hdr["node"]
              and RA.stn(m, p, lst, "st_tspk")[0] & K["RRTS_ENC"] and v0 == o["pay"],
              "%s: {B1}: node %d (want the offer's %d), speaker %02X (want the encounter "
              "topic), {0} %d (want %d)" % (tag, RA.stn(m, p, lst, "st_tnode")[0], hdr["node"],
                                            RA.stn(m, p, lst, "st_tspk")[0], v0, o["pay"]))
        txt = " ".join(" ".join(card(rows).values()).split())
        check("%d CREDITS" % o["pay"] in txt and "SPARE" in txt,
              "%s: the offer's page names the pay %d and the spare: %r" % (tag, o["pay"], txt))
        shot(m, tag, "m2-offer")
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        shot(m, tag, "m3-taken")
        run.act(c, "mission", [0])
        run.give_cargo(c, 1)
        lg = RG.state_read(m, p, MLOG, MS.MSN_BYTES)
        hold = RG.state_read(m, p, HOLD, 64)
        txt = " ".join(" ".join(card(rows).values()).split())
        check(lg[:MS.ML_SIZE] == bytes(run.m[:MS.ML_SIZE]) and MS.I_MSN0 in hold[0::2]
              and "CRATE'S ABOARD" in txt,
              "%s: TAKE THE JOB: slot 0 %s (rrmsn %s), the crate %s, the page %r"
              % (tag, lg[:MS.ML_SIZE].hex(), bytes(run.m[:MS.ML_SIZE]).hex(),
                 "held" if MS.I_MSN0 in hold[0::2] else "MISSING", txt))
        NK.key(p, "Enter", "Enter: ON MY WAY")
        p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu again", 20.0)
        p.wait_ticks(6)
        check(RG.state_read(m, p, ECHK, 6) == echk0, "%s: the talk's end: NAV's chunk %s "
              "(want %s back)" % (tag, RG.state_read(m, p, ECHK, 6).hex(), echk0.hex()))
        shot(m, tag, "m4-menu")
        # 3. the DOCK step's talk before the menu
        pi = names["WANTED: 1 PIRATE"]
        ent = bytearray(MS.ML_SIZE)
        ent[:8] = bytes([3, pi, (1 if red else 2) | MS.MLS_RES, here, spoi, here, 0xFF, 5])
        struct.pack_into("<H", ent, MS.ML_PAY, 900)
        RG.state_poke(m, p, MLOG + MS.ML_SIZE, bytes(ent))
        lg0 = RG.state_read(m, p, MLOG, MS.MSN_BYTES)
        cr0 = struct.unpack("<I", RG.state_read(m, p, CRED, 4))[0]
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        claim = run.step(pi, 2)["node"]
        RG.rehail_dock(m, p, tag)

        def talk(d):
            return (d["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] != 1
                    and RA.stn(m, p, lst, "st_tnode")[0] == claim)
        try:
            p.wait(talk, "the DOCK step's talk", 20.0)
        except M.MartyError:
            pass
        RA.typed(m, p, lst, lambda: None, cells, nrows)     # (its typing out)
        shot(m, tag, "m5-claim")
        if not check(RA.stn(m, p, lst, "st_scr")[0] != 1 and RA.stn(m, p, lst, "st_pgk")[0] == 2
                     and RA.stn(m, p, lst, "st_tnode")[0] == claim
                     and RA.stn(m, p, lst, "st_tspk")[0] & K["RRTS_ENC"],
                     "%s: docking with a DOCK step here: st_scr %d, the pages %d, node %d, "
                     "speaker %02X (want the talk - MG3CLAIM's %d, the encounter topic - "
                     "before the menu)" % (tag, RA.stn(m, p, lst, "st_scr")[0],
                                          RA.stn(m, p, lst, "st_pgk")[0],
                                          RA.stn(m, p, lst, "st_tnode")[0],
                                          RA.stn(m, p, lst, "st_tspk")[0], claim)):
            return
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        shot(m, tag, "m6-paid")
        lg = RG.state_read(m, p, MLOG, MS.MSN_BYTES)
        cr = struct.unpack("<I", RG.state_read(m, p, CRED, 4))[0]
        st = lambda b, f: b[MS.O_STAND + f - 1] - 256 if b[MS.O_STAND + f - 1] & 0x80 \
            else b[MS.O_STAND + f - 1]                                    # noqa: E731
        txt = " ".join(" ".join(card(rows).values()).split())
        check(lg[MS.ML_SIZE:2 * MS.ML_SIZE] == bytes(MS.ML_SIZE)
              and lg[MS.O_MDONE] == lg0[MS.O_MDONE] + 1 and cr == cr0 + 900
              and st(lg, FEDS) == st(lg0, FEDS) + 1 and st(lg, SCW) == st(lg0, SCW) - 1
              and "900 CREDITS" in txt,
              "%s: CLAIM THE BOUNTY: slot 1 %s (want free), DONE %d (%d), credits %d (%d + 900), "
              "FEDS %d (%d + 1), SCALLYWAGS %d (%d - 1), the page %r"
              % (tag, lg[MS.ML_SIZE:2 * MS.ML_SIZE].hex(), lg[MS.O_MDONE], lg0[MS.O_MDONE] + 1,
                 cr, cr0, st(lg, FEDS), st(lg0, FEDS), st(lg, SCW), st(lg0, SCW), txt))
        NK.key(p, "Enter", "Enter: REQUEST DOCKING")
        try:
            p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu", 20.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        check(p.block()["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] == 1,
              "%s: REQUEST DOCKING: mode %d, st_scr %d (want the station menu)"
              % (tag, p.block()["mode"], RA.stn(m, p, lst, "st_scr")[0]))
        shot(m, tag, "m7-menu")
        barred(m, p, lst, tag, cells, nrows)
        print("regulusmission: %s: the board, {B1} taken, the DOCK talk before the menu, paid; "
              "BARRED, refused, fined, docked" % tag, flush=True)


def barred(m, p, lst, tag, cells, nrows):
    """4. (REGULUS-SPEC 24.10, M4R) GORSE CO.'s standing written REP_BAR
    (MSNRED=2: REP_BAR + 1, no refusal - the step FAILS): LEAVE, re-dock -
    HAILS' BARRED opens IN PLACE OF the menu, {0} the fine FINE_CR x (tier
    + 1); LEAVE launches (SYSTEM); re-dock, BARRED again; PAY: the credits
    less the fine, the standing REP_BAR + 1; REQUEST DOCKING: the menu, the
    price level x (16 - s/4) / 16 (rrship.price_level)"""
    near = os.environ.get("MSNRED") == "2"
    STAND = K["RRST_RUN"] + K["RRRN_STAND"] + GORSE - 1
    RG.state_poke(m, p, STAND, bytes([(MS.REP_BAR + (1 if near else 0)) & 255]))
    node = TK.START("BARRED")

    def dock_barred(n):
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.rehail_dock(m, p, tag)
        try:
            p.wait(lambda d: (d["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] != 1
                              and RA.stn(m, p, lst, "st_tnode")[0] == node), "BARRED", 20.0)
        except M.MartyError:
            pass
        rows, _n = RA.typed(m, p, lst, lambda: None, cells, nrows)
        tier = RA.stn(m, p, lst, "st_tier")[0]
        fine = MS.fine(tier)
        v0 = struct.unpack("<H", RA.stn(m, p, lst, "st_tv0", 2))[0]
        txt = " ".join(" ".join(card(rows).values()).split())
        shot(m, tag, "m%d-barred" % n)
        ok = check(RA.stn(m, p, lst, "st_scr")[0] != 1 and RA.stn(m, p, lst, "st_tnode")[0] == node
                   and v0 == fine and ("%d CR" % fine) in txt,
                   "%s: docking at standing %d: st_scr %d, node %d (want BARRED %d), {0} %d "
                   "(want the fine %d), the page %r" % (tag, MS.REP_BAR + near,
                                                        RA.stn(m, p, lst, "st_scr")[0],
                                                        RA.stn(m, p, lst, "st_tnode")[0], node,
                                                        v0, fine, txt))
        return ok, fine, tier

    ok, fine, tier = dock_barred(8)
    if not ok:
        return
    NK.key(p, "ArrowDown", "to LEAVE")
    p.wait_ticks(2)
    NK.key(p, "Enter", "Enter: LEAVE")
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "refused: the flight", 20.0)
    except M.MartyError:
        pass
    check(p.block()["mode"] == K["RRMO_SYSTEM"], "%s: BARRED's LEAVE: mode %d (want SYSTEM, "
          "launched)" % (tag, p.block()["mode"]))
    p.wait_ticks(40)
    RG.rehail_dock(m, p, tag)
    p.wait(lambda d: (d["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_tnode")[0] == node),
           "BARRED again", 20.0)
    RA.typed(m, p, lst, lambda: None, cells, nrows)
    cr0 = struct.unpack("<I", RG.state_read(m, p, CRED, 4))[0]
    rows, _n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
    shot(m, tag, "m9-fined")
    cr = struct.unpack("<I", RG.state_read(m, p, CRED, 4))[0]
    sb = RG.state_read(m, p, STAND, 1)[0]
    check(cr == cr0 - fine and sb == (MS.REP_BAR + 1) & 255,
          "%s: PAY THE FINE: credits %d (want %d - %d), standing %d (want %d)"
          % (tag, cr, cr0, fine, sb - 256 if sb & 128 else sb, MS.REP_BAR + 1))
    NK.key(p, "Enter", "Enter: REQUEST DOCKING")
    try:
        p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu", 20.0)
    except M.MartyError:
        pass
    p.wait_ticks(6)
    lvl = struct.unpack("<H", RA.stn(m, p, lst, "st_lvl", 2))[0]
    want = MS.price_level(R.STN_NUM["level"][tier], MS.REP_BAR + 1)
    check(p.block()["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] == 1
          and lvl == want,
          "%s: fined and docked: mode %d, st_scr %d (want the menu), the price level %d "
          "(want %d)" % (tag, p.block()["mode"], RA.stn(m, p, lst, "st_scr")[0], lvl, want))
    shot(m, tag, "m10-docked")


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    choose()
    if RSD.pick_only():
        sys.exit(0)
    lst = RH.Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst)
    if FAILS:
        print("regulusmission: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusmission: OK")


if __name__ == "__main__":
    main()
