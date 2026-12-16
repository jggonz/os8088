#!/usr/bin/env python3
"""regulustalk - Regulus Run's CONVERSATIONS in flight (REGULUS-SPEC 20.7,
20.8) on the emulated 5150 with CGA, a lone Hercules and an XT's VGA, a real
run from NEW RUN:

  1. NEW RUN docked; the arrival's pages skipped; the home station is
     GREETED by the docking itself (its entry's RRFS_GREET); LEAVE;
  2. THE STATION'S HAIL (20.7): the greet bit cleared (as a station never
     docked at), C: mode HOLD, STN's talk - its FACTION's (REGULUS-SPEC 21.3),
     the hail its hash picks - its first node TYPED -
     every put laid on a canvas equal to rrtalk.page with the station's
     name and its services (the record's, st_tsvn); its open timed (C to the
     typing's first frame); Down, Enter: WHAT DO YOU OFFER, the services
     paragraph from the record; Enter REQUEST DOCKING (CLEARED: its ANY
     NEWS? first exactly when SCR's roll gave the station news, 21.15.7 -
     TF_NEWS rrtalk.station_news's), Enter DOCK: mode
     STATION on that station, the talk block's outcome DOCK, the station
     GREETED; LEAVE, then C again: the viewfinder's hail (PANEL), as before
     (a redock is the plain dock); JUST PASSING on a fresh greet bit ends
     the talk with nothing (back to SYSTEM, not greeted) - the close timed.

TALKSHOTS=dir keeps the screens; the costs are printed (cycles, ms).

    python3 tests/regulustalk.py [--only cga|herc|vga]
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
import regulusarrival as RA                                 # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrprobe                                              # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
HZ = 4772727
STNS, STNS_N, GREET = 204, 12, 0x40         # rrstnrec.inc: RRRN_STNS, RRFS_GREET
TALK = 1046                                 # RRST_TALK
FAILS = []
COSTS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulustalk: FAIL " + msg, flush=True)
    return cond


def stn(m, p, lst, name, n=1):
    return RA.stn(m, p, lst, name, n)


def greeted(m, p, node, poi):
    t = RG.state_read(m, p, K["RRST_RUN"] + STNS, 2 * STNS_N)
    for k in range(STNS_N):
        f, b = t[2 * k], t[2 * k + 1]
        if f & 0x80 and f & 0x1F == node and b >> 4 == poi:
            return bool(f & GREET)
    return False


def ungreet(m, p):
    RG.state_poke(m, p, K["RRST_RUN"] + STNS, bytes(2 * STNS_N))


def node_is(m, p, lst, tag, rows, node, form, what, topic="HAILS"):
    """the node on the card equal to rrtalk.page with the guest's own name
    and services (st_tname, st_tsvn)"""
    name = stn(m, p, lst, "st_tname", 10).split(b"\0")[0].decode("latin-1")
    fl = u16(RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_TFLAGS"], 2))  # (21.15.7: TF_NEWS)
    ctx = TK.ctx_new(name=name, svc_not=stn(m, p, lst, "st_tsvn")[0], flags=fl)
    nd = TK.topic_nodes(topic)[node]
    # (20.8.4) the cursor's start: the default, or the next choice the GUEST
    # greyed (st_tgrey: its run's intel, which a bare ctx cannot know), round
    g, nch = stn(m, p, lst, "st_tgrey")[0], stn(m, p, lst, "st_tnch")[0] & 7
    d = nd["dflt"] if nd["dflt"] < nch else 0      # (a hidden default: from the first)
    sel = d
    for k in range(nch):
        if not g >> ((d + k) % nch) & 1:
            sel = (d + k) % nch
            break
    want, side, _l, _c = TK.page(nd, form, ctx, sel=sel)
    if side is not None:
        x0, x1 = TK.box_cells(form, side)
        for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
            rows[r][x0:x1] = [" "] * (x1 - x0)
    got = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
    ok = check(stn(m, p, lst, "st_tsel")[0] == sel, "%s: %s: the cursor starts on %d (greyed %02x: "
               "want %d, 20.8.4)" % (tag, what, stn(m, p, lst, "st_tsel")[0], g, sel))
    for r, w in enumerate(want):
        ok &= check(got.get(r, "") == w, "%s: %s: row %d %r (rrtalk %r)" % (tag, what, r, got.get(r), w))
    ok &= check(RA.NAME_YS == {TK.NAME_Y[form]}, "%s: %s: the name put at view y %s (want %d)"
                % (tag, what, sorted(RA.NAME_YS), TK.NAME_Y[form]))   # (19.14.5)
    plen = stn(m, p, lst, "st_plen", len(want))
    ok &= check(list(plen) == [len(w) for w in want], "%s: %s: the rows' ends %r (rrtalk %r)"
                % (tag, what, list(plen), [len(w) for w in want]))
    return ok, name


def hail_of(m, p, poi):
    """(REGULUS-SPEC 21.3) the station's talk and its hail: its faction's
    STN talk (the POI record's byte 10), HAIL1 + (mix(seed, poi + 1) >> 8)
    mod 3 - SCR's nv_tkstn -> (talk name, the hail's node)"""
    import rrfac as F
    import rrgal as G
    sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (poi + 1))
    fac = sy[16 + 16 * poi + 10]
    name = F.talk_tables()[0][fac if fac < F.F_N else 0]
    v = (G.mix(u16(sy[10:12]), poi + 1) >> 8) % F.HAILS
    return name, TK.START(name, "HAIL%d" % (v + 1))


def one(tag, machine, form, lst):
    SP, SH = RG._maps()
    cells, nrows = (56, 26) if form == "herc" else (32, 16)
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, docked=True):
            return
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        rb = RG.run_block(m, p)
        node = rb[6]
        home = rb[9] - 1                    # (run_dock: the station + 1)
        svc_home = stn(m, p, lst, "st_svc")[0]
        check(greeted(m, p, node, home), "%s: the home station GREETED by the docked start "
              "(node %d, POI %d)" % (tag, node, home))
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        # 2. THE STATION'S HAIL
        ungreet(m, p)
        sname, hail = hail_of(m, p, home)
        st = RH.Stn(m, p, RA.tl(), form, "M4")     # (the talk: STN's, 19.13.4)
        rows, n = RA.typed(m, p, lst, lambda: m.key("KeyC"), cells, nrows)
        check(p.block()["mode"] == K["RRMO_HOLD"] and stn(m, p, lst, "st_pgk")[0] == 2
              and stn(m, p, lst, "st_tnode")[0] == hail,
              "%s: C on a station not greeted: mode %d, kind %d, node %d (want HOLD, the talk, %d)"
              % (tag, p.block()["mode"], stn(m, p, lst, "st_pgk")[0],
                 stn(m, p, lst, "st_tnode")[0], hail))
        ok, name = node_is(m, p, lst, tag, rows, hail, form, "the hail, typed (%d puts)" % n)
        yard = stn(m, p, lst, "st_yard")[0]     # (RR_ABI 95: bit 64, SCRAP RECYCLING,
        want_svn = svc_home | (0 if yard else TK.SVC_NAMES[-1][0])  # a yard's alone)
        check(stn(m, p, lst, "st_tsvn")[0] == want_svn and name,
              "%s: the speaker: %r, services not offered %02X (the station screen's %02X, "
              "want %02X)" % (tag, name, stn(m, p, lst, "st_tsvn")[0], svc_home, want_svn))
        RA.shot(m, tag, "t0-hail")
        NK.key(p, "ArrowDown", "Down: WHAT DO YOU OFFER")
        p.wait_ticks(4)
        RA.shot(m, tag, "t1-choice")
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        node_is(m, p, lst, tag, rows, TK.START(sname, "OFFER"), form, "OFFER, typed (%d puts)" % n)
        RA.shot(m, tag, "t2-offer")
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        node_is(m, p, lst, tag, rows, TK.START(sname, "CLEARED"), form, "CLEARED, typed (%d puts)" % n)
        RA.shot(m, tag, "t3-cleared")
        # (21.15.7) THE STATION'S NEWS: SCR's roll at the hail's open made
        # TF_NEWS rrtalk.station_news's; CLEARED keeps ANY NEWS? first only
        # then (the page above, with the guest's flags) - one choice or two
        sy = RG.state_read(m, p, K["RRST_SYS"], 12)
        news = TK.station_news(u16(sy[10:12]), home)
        fl = u16(RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_TFLAGS"], 2))
        nch = stn(m, p, lst, "st_tnch")[0] & 7
        check(bool(fl >> TK.TF_NEWS & 1) == news and nch == 1 + news,
              "%s: the home station's news %s: TF_NEWS %d, CLEARED's choices %d (want %d, %d)"
              % (tag, news, fl >> TK.TF_NEWS & 1, nch, news, 1 + news))
        print("regulustalk: %s: the home station %s news" % (tag, "HAS" if news else "has no"), flush=True)
        if news and not stn(m, p, lst, "st_tgrey")[0] & 1:
            NK.key(p, "ArrowDown", "Down: past ANY NEWS?")    # (greyed: the cursor
            p.wait_ticks(2)                                 # started on DOCK, 20.8.4)
        print("regulustalk: %s: CLEARED's cursor on %d (ANY NEWS? %s)" % (
            tag, stn(m, p, lst, "st_tsel")[0], "greyed" if news and stn(m, p, lst, "st_tgrey")[0] & 1
            else "open" if news else "hidden"), flush=True)
        NK.key(p, "Enter", "Enter: DOCK")
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "STATION by the talk's DOCK", 20.0)
        p.wait_ticks(6)
        out = RG.state_read(m, p, TALK + 3, 1)[0]
        check(out == 1 and greeted(m, p, node, home) and stn(m, p, lst, "st_scr")[0] == 1,
              "%s: DOCK: outcome %d, greeted %s, st_scr %d (want 1, True, the station)"
              % (tag, out, greeted(m, p, node, home), stn(m, p, lst, "st_scr")[0]))
        RA.shot(m, tag, "t4-docked")
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        NK.key(p, "KeyC", "C: greeted, the faction's RE-HAIL (21.3)")
        p.wait(lambda d: d["mode"] in (K["RRMO_PANEL"], K["RRMO_HOLD"]), "C's screen", 20.0)
        p.wait_ticks(4)
        check(p.block()["mode"] == K["RRMO_HOLD"]
              and stn(m, p, lst, "st_tnode")[0] == TK.START(sname, "REHAIL"),
              "%s: C at a greeted station: mode %d, node %d (want HOLD, %s's REHAIL %d)"
              % (tag, p.block()["mode"], stn(m, p, lst, "st_tnode")[0], sname,
                 TK.START(sname, "REHAIL")))
        RA.shot(m, tag, "t4b-rehail")
        # ONE Esc: a talk's Esc is its END or its LAST choice at once, typing
        # or not (st_ktalk, SPEC 20) - here LEAVE. The re-hail's check (RR_ABI
        # 98) pressed it twice, "the text out" then LEAVE: the second Esc
        # landed in the flight and left the run (TITLE, then DEMO), and the
        # JUST PASSING C below waited for a STN that never came (2026-12-08)
        NK.key(p, "Escape", "Esc: LEAVE, the last choice")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        out = RG.state_read(m, p, TALK + 3, 1)[0]
        check(out == 0 and greeted(m, p, node, home),
              "%s: the re-hail's LEAVE: outcome %d, greeted %s (want 0, True)"
              % (tag, out, greeted(m, p, node, home)))
        p.wait_ticks(30)
        # JUST PASSING: the talk ends with nothing, back to the flight
        ungreet(m, p)
        go_e, go_r = RA.tl().label("st_pgo"), RA.tl().after_call("st_pgo", "st_frame")
        COSTS.append((tag, "C: the hail's open", st.cycles_of(go_e, go_r, lambda: m.key("KeyC"))))
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD (the hail)", 20.0)
        p.wait_ticks(4)
        NK.key(p, "Enter", "Enter: the text out")
        p.wait_ticks(4)
        NK.key(p, "ArrowDown", "Down")
        NK.key(p, "ArrowDown", "Down: JUST PASSING")
        p.wait_ticks(2)
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        node_is(m, p, lst, tag, rows, TK.START(sname, "BYE"), form, "BYE, typed")
        vw = RH.ViewWatch(m, p, tag)
        vw.up()
        NK.key(p, "Enter", "Enter: CLOSE CHANNEL")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after JUST PASSING", 20.0)
        vw.closed("the talk's close", check)
        out = RG.state_read(m, p, TALK + 3, 1)[0]
        check(out == 0 and not greeted(m, p, node, home),
              "%s: JUST PASSING: outcome %d, greeted %s (want 0, False)" % (tag, out, greeted(m, p, node, home)))
        RA.shot(m, tag, "t5-flight")
        # DOCKING at a station not greeted (the offer's Enter, through mode
        # DOCK: SCR's nv_dstn - asked here through the mailbox, the ship 1 km
        # out after the launch, outside the offer's 300 m): the hail too
        p.wait_ticks(40)
        RH.mode_raw(m, p, K["RRMO_DOCK"])
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD (the offer's hail)", 20.0)
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_tnode")[0] == hail,
              "%s: mode DOCK, not greeted: node %d (want the hail's %d)"
              % (tag, stn(m, p, lst, "st_tnode")[0], hail))
        NK.key(p, "Escape", "Esc: JUST PASSING")
        p.wait_ticks(4)
        NK.key(p, "Escape", "Esc: CLOSE CHANNEL")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after Esc, Esc", 20.0)
        print("regulustalk: %s: the station's hail typed, its choices, DOCK greeted, the "
              "redock's viewfinder, JUST PASSING" % tag, flush=True)
        # 3. THE PIRATE'S HAIL (20.8): a parley spawn, C, PAY / NO DEAL
        pirate(m, p, lst, tag, form, cells, nrows, pay=True)
        busy(m, p, lst, tag, form, cells, nrows)
        pirate(m, p, lst, tag, form, cells, nrows, pay=False)


def u16(b):
    return struct.unpack("<H", bytes(b))[0]


def busy(m, p, lst, tag, form, cells, nrows):
    """(REGULUS-SPEC 20.8.3, the owner 2026-12-16: "hailed by Spork ... the
    bribe text is Krag of the scallywags") a FEDS interceptor flown by
    SPORK, its hail raised, then NOT holding (the fight on: its AI poked to
    APPROACH, as its patience running out leaves it): C opens PARFED's BUSY
    (rrtalk.pirate_talk), SPORK speaking - the page typed equal to
    rrtalk.page with SPORK, no KRAG on it, the cursor on its one choice;
    Enter, CLOSE CHANNEL: SYSTEM, no outcome, the enemy still there. Then
    it is sent away (AI_FLEE, as LEAVE does) for the next leg"""
    import rrsim as S
    import rrnav as NV
    import rrfac as F
    spork = F.pilot_id("SPORK")
    rec = struct.pack(S.SPAWN_FMT, 1, 2, S.ENEMY_SHIPS["raider"]["profile"] | NV.parley(4, 2),
                      4, *NV.intercept_spawn(0x37), spork)
    RG.state_poke(m, p, K["RRST_NAV"] + S.nvb()["SPAWN"], rec)
    p.wait_ticks(150)                   # (the contact, the hail 1 s after it)
    RG.state_poke(m, p, S.offs_of("ai"), bytes([S.AI_APPROACH]))    # (the fight on)
    want, sid = TK.pirate_talk(spork, False)
    rows, _n = RA.typed(m, p, lst, lambda: m.key("KeyC"), cells, nrows)
    node = stn(m, p, lst, "st_tnode")[0]
    name = stn(m, p, lst, "st_tname", 10).split(b"\0")[0].decode("latin-1")
    if not check(p.block()["mode"] == K["RRMO_HOLD"] and node == want and name == "SPORK",
                 "%s: BUSY: C on SPORK's hail, not holding: mode %d, node %d, speaker %r (want "
                 "HOLD, PARFED's BUSY %d, SPORK)" % (tag, p.block()["mode"], node, name, want)):
        return
    nd = TK.topic_nodes("PARLEY")[want]
    ctx = TK.ctx_new(name="SPORK", v=[u16(stn(m, p, lst, "st_tv0", 2)), 0])
    page, side, _l, _c = TK.page(nd, form, ctx)
    x0, x1 = TK.box_cells(form, side)
    for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
        rows[r][x0:x1] = [" "] * (x1 - x0)
    got = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
    for r, w in enumerate(page):
        check(got.get(r, "") == w, "%s: BUSY row %d %r (rrtalk %r)" % (tag, r, got.get(r), w))
    check(any("SPORK" in g for g in got.values()) and not any("KRAG" in g for g in got.values()),
          "%s: BUSY names SPORK and not KRAG: %r" % (tag, got))
    check(stn(m, p, lst, "st_tsel")[0] == nd["dflt"] == 0, "%s: BUSY: the cursor on CLOSE CHANNEL" % tag)
    RA.shot(m, tag, "p1b-busy")
    NK.key(p, "Enter", "Enter: CLOSE CHANNEL")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after BUSY", 20.0)
    out = RG.state_read(m, p, TALK + 3, 1)[0]
    enemy = RG.state_read(m, p, S.offs_of("flags"), 1)[0] & S.SF_ENEMY
    check(out == 0 and enemy, "%s: BUSY's CLOSE CHANNEL: outcome %d, enemy %s (want none, still there)"
          % (tag, out, bool(enemy)))
    RG.state_poke(m, p, S.offs_of("ai"), bytes([S.AI_FLEE, S.LEAVE_T]))     # (sent away)
    for _ in range(60):
        p.wait_ticks(10)
        if not RG.state_read(m, p, S.offs_of("flags"), 1)[0] & S.SF_ENEMY:
            break
    check(not RG.state_read(m, p, S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
          "%s: BUSY: SPORK sent away (AI_FLEE) is gone before the next leg" % tag)
    print("regulustalk: %s: a fight already on: BUSY, SPORK speaking" % tag, flush=True)


def pirate(m, p, lst, tag, form, cells, nrows, pay):
    """a PIRATES' raider spawned with SPAWN_PARLEY (as rrnav.parley's table
    makes it): it HOLDS (FLT's block AI_HOLD, no fight begun); its hail
    raised, C: STN's talk PARSCW (KRAG's faction's parley, 21.3), KRAG speaking, V0 the DEMAND by the node's
    tier, the DEMAND node typed equal to rrtalk.page, the greyed choices
    rrtalk's, the cursor on NO DEAL (20.8.2: the default). PAY (Up, Up): the credits less V0, CLOSE CHANNEL: SYSTEM, the outcome
    LEAVE, the pirate jumps away (no enemy). NO DEAL is a ROLL (REGULUS-SPEC
    20.14), a bare Enter: rrtalk.roll's pick off the run's own seed, node, lanes, kills,
    tier and ship - REFUSED, WEAPONS FREE: the outcome FIGHT, it engages
    (no longer HOLD) and its fight is counted then (START means combat
    engaged); BLINKED, CLOSE CHANNEL: LEAVE, the pirate gone, nothing
    paid"""
    import rrsim as S
    import rrnav as NV
    what = "PAY" if pay else "NO DEAL"
    rec = struct.pack(S.SPAWN_FMT, 1, 2, S.ENEMY_SHIPS["raider"]["profile"] | NV.parley(3, 2),
                      3, *NV.intercept_spawn(0x37), NV.pilot_for(3, 0))

    def fights():
        return u16(RG.state_read(m, p, K["RRST_FIGHTS"], 2))
    f0 = fights()
    RG.state_poke(m, p, K["RRST_NAV"] + S.nvb()["SPAWN"], rec)
    p.wait_ticks(150)                   # (the contact, the hail 1 s after it)
    ai = RG.state_read(m, p, S.offs_of("ai"), 1)[0]
    check(ai == S.AI_HOLD and fights() == f0, "%s: %s: the parley spawn: AI %d, fights %d -> %d "
          "(want HOLD, none begun)" % (tag, what, ai, f0, fights()))
    cr0 = struct.unpack_from("<I", RG.run_block(m, p), 66)[0]
    rows, n = RA.typed(m, p, lst, lambda: m.key("KeyC"), cells, nrows)
    if not check(p.block()["mode"] == K["RRMO_HOLD"] and
                 stn(m, p, lst, "st_tnode")[0] == TK.START("PARSCW"),
                 "%s: %s: C on the pirate's hail: mode %d, node %d (want HOLD, %d)"
                 % (tag, what, p.block()["mode"], stn(m, p, lst, "st_tnode")[0], TK.START("PARSCW"))):
        return
    v0 = u16(stn(m, p, lst, "st_tv0", 2))
    tier = min(7, RG.state_read(m, p, K["RRST_SYS"] + 13, 1)[0])
    rb0 = RG.run_block(m, p)            # (20.8.1) THE ROLL: + 0..15%, this interception's
    epilot = RG.state_read(m, p, S.offs_of("epilot"), 1)[0]
    dw = NV.demand(tier, struct.unpack_from("<H", rb0, K["RRRN_GSEED"])[0], rb0[K["RRRN_NODE"]],
                   struct.unpack_from("<H", rb0, K["RRRN_JUMPS"])[0], epilot)
    check(v0 == dw and NV.DEMAND[tier] <= v0 <= NV.DEMAND[tier] * 115 // 100,
          "%s: %s: the demand %d (rrnav.demand: tier %d's %d rolled to %d)"
          % (tag, what, v0, tier, NV.DEMAND[tier], dw))
    nd = TK.topic_nodes("PARLEY")[TK.START("PARSCW")]
    rb = RG.run_block(m, p)
    hold = [(rb[72 + 2 * i], rb[73 + 2 * i]) for i in range(32) if rb[72 + 2 * i] or rb[73 + 2 * i]]
    ctx = TK.ctx_new(name="KRAG", v=[v0, 0], credits=cr0, hold=hold)
    want, side, _l, chs = TK.page(nd, form, ctx)
    x0, x1 = TK.box_cells(form, side)
    for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
        rows[r][x0:x1] = [" "] * (x1 - x0)
    got = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
    for r, w in enumerate(want):
        check(got.get(r, "") == w, "%s: %s: DEMAND row %d %r (rrtalk %r)" % (tag, what, r, got.get(r), w))
    greys = stn(m, p, lst, "st_tgrey")[0]
    wantg = sum(1 << k for k, c in enumerate(chs) if c[3])
    check(greys == wantg, "%s: %s: greyed %02X (rrtalk %02X: %r)" % (tag, what, greys, wantg,
                                                                      [c[3] for c in chs]))
    # (20.8.2, the owner 2026-12-16: "make Refuse the default (selected)
    # option") the cursor starts on NO DEAL, rrtalk's default: a stray
    # Enter fights, never pays (the page above drew its `>` there too)
    sel = stn(m, p, lst, "st_tsel")[0]
    check(sel == nd["dflt"] == 2, "%s: %s: the cursor starts on %d (rrtalk's default %d, NO DEAL 2)"
          % (tag, what, sel, nd["dflt"]))
    RA.shot(m, tag, "p0-demand" if pay else "p2-demand")
    if pay:
        NK.key(p, "ArrowUp", "Up")      # (PAY is two up from the default)
        NK.key(p, "ArrowUp", "Up: PAY")
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_tsel")[0] == 0, "%s: PAY: Up, Up: the cursor on %d (want PAY, 0)"
              % (tag, stn(m, p, lst, "st_tsel")[0]))
        # (REGULUS-SPEC 20.17) PAY's `takecr $0` moved credits, so THE
        # LEDGER comes between the choice and PAID: `-v0 CREDITS` and
        # nothing else, the guest's entries (st_tlog) rrtalk.ledger's of
        # the run before and after; any key then types PAID, and Enter on
        # its CLOSE CHANNEL ends the talk
        rows, _n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows, ledger=True)    # Enter: PAY
        cr_l = struct.unpack_from("<I", RG.run_block(m, p), 66)[0]
        povend = RA.tl().bss("ST_POVEND")
        seg = p.block()["slots"]["M4"][0]
        led = bytes(m.read((seg << 4) + povend, 4 + 4 * TK.LEDGER_N))
        want = TK.ledger((cr0, [], [0] * 6, 0, 0), (cr_l, [], [0] * 6, 0, 0))
        check(led[0] == 1 and want == [(TK.TLK_CR, 0, -v0)]
              and led[4:4 + 4 * led[3]] == TK.ledger_bytes(want),
              "%s: PAY: the ledger up %d, credits %d -> %d, the guest's entries %s (want "
              "up, less %d: %s)" % (tag, led[0], cr0, cr_l, led[4:4 + 4 * led[3]].hex(), v0,
                                    TK.ledger_bytes([(TK.TLK_CR, 0, -v0)]).hex()))
        got = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
        x0 = u16(stn(m, p, lst, "st_tx0", 2))
        for r, w in enumerate(TK.ledger_rows([(TK.TLK_CR, 0, -v0)])):
            g = got.get(r, "")
            g = g if r == 0 else g[x0:]
            check(g == w, "%s: PAY: ledger row %d %r (rrtalk %r)" % (tag, r, g, w))
        RA.shot(m, tag, "p1-ledger")
        rows, _n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        check(not RA.ledger_up(m, p, lst)
              and stn(m, p, lst, "st_tnode")[0] == TK.START("PARSCW", "PAID"),
              "%s: PAY: Enter on the ledger: still up %s, node %d (want PAID, %d)"
              % (tag, RA.ledger_up(m, p, lst), stn(m, p, lst, "st_tnode")[0],
                 TK.START("PARSCW", "PAID")))
        RA.shot(m, tag, "p1-paid")
        NK.key(p, "Enter", "Enter: CLOSE CHANNEL")
    else:
        import rrship as RS             # (20.14) the roll's pick, the reference's
        run = K["RRRN_NODE"]
        here = rb[run]
        sh = RS.ship_unpack(bytes(rb[K["RRRN_SHIP"]:K["RRRN_SHIP"] + RS.SHIP_SIZE]))
        rc = TK.ctx_new(credits=cr0, hold=hold, cls=sh["cls"], ship=sh, here=here,
                        gseed=struct.unpack_from("<H", rb, K["RRRN_GSEED"])[0],
                        jumps=struct.unpack_from("<H", rb, K["RRRN_JUMPS"])[0],
                        kills=struct.unpack_from("<H", rb, K["RRRN_KILLS"])[0],
                        tier=rb[K["RRRN_NODES"] + 8 * (here & 31) + 2] & 15)
        rv = next(v for n, v in nd["choices"][2][1] if n == "roll")
        rolled = TK.roll(rc, rv)[0]
        NK.key(p, "Enter", "Enter: NO DEAL, the default (no arrow)")
        p.wait_ticks(30)
        RA.shot(m, tag, "p3-refused" if rolled == 0 else "p3-blinked")
        NK.key(p, "Enter", "Enter: WEAPONS FREE" if rolled == 0 else "Enter: CLOSE CHANNEL")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the pirate's talk", 20.0)
    out = RG.state_read(m, p, TALK + 3, 1)[0]
    cr1 = struct.unpack_from("<I", RG.run_block(m, p), 66)[0]
    p.wait_ticks(150)
    enemy = RG.state_read(m, p, S.offs_of("flags"), 1)[0] & S.SF_ENEMY
    ai = RG.state_read(m, p, S.offs_of("ai"), 1)[0]
    if pay:
        check(out == 3 and cr1 == cr0 - v0 and not enemy,
              "%s: PAY: outcome %d, credits %d -> %d, enemy %s (want LEAVE, less %d, gone)"
              % (tag, out, cr0, cr1, bool(enemy), v0))
    elif rolled:
        check(out == 3 and cr1 == cr0 and not enemy,
              "%s: NO DEAL, the bluff called (the roll's outcome 2): outcome %d, credits %d -> "
              "%d, enemy %s (want LEAVE, the same, gone)" % (tag, out, cr0, cr1, bool(enemy)))
    else:
        check(out == 2 and cr1 == cr0 and enemy and ai != S.AI_HOLD and fights() == f0 + 1,
              "%s: NO DEAL: outcome %d, credits %d -> %d, enemy %s, AI %d, fights %d -> %d "
              "(want FIGHT, the same, there, engaged, one begun)"
              % (tag, out, cr0, cr1, bool(enemy), ai, f0, fights()))
    RA.shot(m, tag, "p4-after-pay" if pay else "p5-blinked" if rolled else "p5-fight")
    print("regulustalk: %s: the pirate's hail, %s" % (tag, what), flush=True)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    if os.environ.get("TALKSHOTS"):
        os.environ["ARRSHOTS"] = os.environ["TALKSHOTS"]
    lst = RH.Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst)
    for tag, what, cyc in COSTS:
        print("regulustalk: %-4s %-24s %9d cycles  %7.1f ms" % (tag, what, cyc, cyc * 1000.0 / HZ))
    if FAILS:
        print("regulustalk: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulustalk: OK")


if __name__ == "__main__":
    main()
