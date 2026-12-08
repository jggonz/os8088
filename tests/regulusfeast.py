#!/usr/bin/env python3
"""regulusfeast - A TALK'S REQUIREMENT on the glass (REGULUS-SPEC 20.13):
THE KLANG's feast-or-duel parley (21.3) in a real run from NEW RUN, on the
emulated 5150 with CGA, a lone Hercules (1bpp) and an XT's VGA:

  1. MET: the hold poked to FOOD 10 and FOOD 2 (the class's first cells);
     a KLANG raider spawned with SPAWN_PARLEY (THROGG, rrnav.pilot_for), C:
     STN's PARKLA - the CHALLENGE node typed equal to rrtalk.page (FEED
     THEM plain, not greyed); Down, Enter: FED, typed equal to rrtalk.page;
     Enter, CLOSE CHANNEL: the outcome LEAVE, the hold rrtalk's after
     `take FOOD 3` (the last cell first: FOOD 10, FOOD 0 -> 10 and empty
     ... exactly rrship.hold_take), credits untouched;
  2. UNMET: the hold poked to FOOD 2; a second KLANG parley, C: the
     CHALLENGE typed equal to rrtalk.page - "FEED THEM (NEED 3 FOOD)", its
     greyed bit rrtalk's; Down, Enter on it: refused - the node stays, the
     foot strip reads NEED 3 FOOD, the hold and credits unchanged; Esc
     (OFFER CREDITS, the last choice): INSULT; Enter, WEAPONS FREE: FIGHT.
  3. A GRANT (20.13.1, run between 1 and 2): a third parley, FEED THEM's
     eight op bytes rewritten in the loaded PARLEY topic (MODELS) to `give
     LURCHER 2; give PLATING 9` with three cells free: two LURCHER instances
     with their first racks and one PLATING land exactly as rrtalk.act /
     rrship.hold_give say, eight are LEFT BEHIND, and FED's foot strip says
     LEFT BEHIND: NO ROOM until a key.

FEASTSHOTS=dir keeps the screens (the greyed row on every adapter).

    python3 tests/regulusfeast.py [--only cga|herc|vga]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88ui                                               # noqa: E402
import regulusarrival as RA                                 # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as RS                                         # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
TALK = 1046                                 # RRST_TALK
KLANG = 6                                   # rrfac: THE KLANG
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusfeast: FAIL " + msg, flush=True)
    return cond


def stn(m, p, lst, name, n=1):
    return RA.stn(m, p, lst, name, n)


def hold_of(m, p):
    rb = RG.run_block(m, p)
    return RS.hold_of(rb[72:72 + 2 * RS.CELLS])


def credits(m, p):
    return struct.unpack_from("<I", RG.run_block(m, p), 66)[0]


def node_is(m, p, lst, tag, rows, node, form, what, ctx):
    nd = TK.topic_nodes("PARLEY")[node]
    want, side, _l, chs = TK.page(nd, form, ctx)
    x0, x1 = TK.box_cells(form, side)
    for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
        rows[r][x0:x1] = [" "] * (x1 - x0)
    got = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
    ok = True
    for r, w in enumerate(want):
        ok &= check(got.get(r, "") == w, "%s: %s: row %d %r (rrtalk %r)" % (tag, what, r, got.get(r), w))
    greys = stn(m, p, lst, "st_tgrey")[0]
    wantg = sum(1 << k for k, c in enumerate(chs) if c[3])
    ok &= check(greys == wantg, "%s: %s: greyed %02X (rrtalk %02X)" % (tag, what, greys, wantg))
    return ok, chs


def klang(m, p, lst, tag, form, cells, nrows):
    """a KLANG raider spawned holding (SPAWN_PARLEY), C: its parley PARKLA
    opened, typed -> the rows"""
    import rrsim as S
    import rrnav as NV
    rec = struct.pack(S.SPAWN_FMT, 1, 2, S.ENEMY_SHIPS["raider"]["profile"] | NV.parley(KLANG, 2),
                      KLANG, *NV.intercept_spawn(0x37), NV.pilot_for(KLANG, 0))
    RG.state_poke(m, p, K["RRST_NAV"] + S.nvb()["SPAWN"], rec)
    p.wait_ticks(150)                   # (the contact, the hail 1 s after it)
    rows, n = RA.typed(m, p, lst, lambda: m.key("KeyC"), cells, nrows)
    ok = check(p.block()["mode"] == K["RRMO_HOLD"] and stn(m, p, lst, "st_tnode")[0] == TK.START("PARKLA"),
               "%s: C on the Klang's hail: mode %d, node %d (want HOLD, PARKLA %d)"
               % (tag, p.block()["mode"], stn(m, p, lst, "st_tnode")[0], TK.START("PARKLA")))
    return ok, rows


def one(tag, machine, form, lst):
    SP, SH = RG._maps()
    cells, nrows = (56, 26) if form == "herc" else (32, 16)
    F = RS.I_FOOD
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
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        rb = RG.run_block(m, p)
        cls = RS.ship_unpack(rb[RS.run3_at("run_ship"):RS.run3_at("run_ship") + RS.SHIP_SIZE])["cls"]
        use = [c for c in range(RS.CELLS) if RS.CLASSES[cls]["mask"] >> c & 1]
        # 1. MET: FOOD 10 and FOOD 2 - the feast eats 3, the last cell first
        h = RS.hold_empty()
        h[use[0]], h[use[1]] = (F, 10), (F, 2)
        RG.state_poke(m, p, K["RRST_RUN"] + 72, RS.hold_bytes(h))
        cr0 = credits(m, p)
        ok, rows = klang(m, p, lst, tag, form, cells, nrows)
        if not ok:
            return
        name = stn(m, p, lst, "st_tname", 10).split(b"\0")[0].decode("latin-1")
        ctx = TK.ctx_new(name=name, v=[0, 0], credits=cr0, hold=list(h))
        _, chs = node_is(m, p, lst, tag, rows, TK.START("PARKLA"), form, "CHALLENGE, fed", ctx)
        check(chs[1][3] is None, "%s: FOOD 12: FEED THEM not greyed" % tag)
        RA.shot(m, tag, "f0-challenge-met")
        NK.key(p, "ArrowDown", "Down: FEED THEM")
        p.wait_ticks(2)
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        TK.act(ctx, "take", [F, 3])
        node_is(m, p, lst, tag, rows, TK.START("PARKLA", "FED"), form, "FED, typed", ctx)
        check(hold_of(m, p) == TK._cells(ctx) and credits(m, p) == cr0,
              "%s: FEED THEM: the hold %r, credits %d (rrtalk %r, %d)"
              % (tag, [x for x in hold_of(m, p) if x[0]], credits(m, p),
                 [x for x in TK._cells(ctx) if x[0]], cr0))
        RA.shot(m, tag, "f1-fed")
        NK.key(p, "Enter", "Enter: CLOSE CHANNEL")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the feast", 20.0)
        check(RG.state_read(m, p, TALK + 3, 1)[0] == 3, "%s: FED: the outcome LEAVE" % tag)
        p.wait_ticks(200)                   # (the Klang turn, spool and jump)
        # 3. A GRANT (20.13.1): FEED THEM's two ops rewritten in the PARLEY
        # topic as loaded (MODELS) to `give LURCHER 2; give PLATING 9` - the
        # same eight bytes - into a hold of three free cells (FOOD 3 a fourth: FEED THEM drawn plain): the LURCHERs
        # land as instances with their first racks, one PLATING bare, eight
        # LEFT BEHIND and said in the foot on FED, until a key
        LU, PL = TK.RES["LURCHER"][0], TK.RES["PLATING"][0]
        h = RS.hold_empty()
        for c in use[4:]:
            h[c] = (RS.I_ORE, 10)
        h[use[0]] = (F, 3)                  # (FEED THEM drawn plain)
        RG.state_poke(m, p, K["RRST_RUN"] + 72, RS.hold_bytes(h))
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_ARMOURY"], bytes(RS.ARM_SIZE * RS.ARMOURY_N))
        cr0 = credits(m, p)
        ok, rows = klang(m, p, lst, tag, form, cells, nrows)
        if not ok:
            return
        old = bytes([TK.OPS["has"][0], F, 3, 0, TK.OPS["take"][0], F, 3, 0, 0])
        new = bytes([TK.OPS["give"][0], LU, 2, 0, TK.OPS["give"][0], PL, 9, 0, 0])
        mseg = p.block()["segs"]["MODELS"]
        m.pause()
        try:
            img = bytes(m.read(mseg << 4, 0x10000))
            at = img.find(b"FEED THEM\0" + old)      # (every copy: the topic
            while at >= 0:                              # store and its window)
                m.write((mseg << 4) + at + 10, new)
                at = img.find(b"FEED THEM\0" + old, at + 1)
            at = img.find(b"FEED THEM\0" + old)
            check(at >= 0, "%s: FEED THEM's ops in MODELS" % tag)
        finally:
            m.run()
        if at < 0:
            return
        NK.key(p, "ArrowDown", "Down: FEED THEM (a grant now)")
        p.wait_ticks(2)
        rows, n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        ctx = TK.ctx_new(name=name, v=[0, 0], credits=cr0, hold=list(h), mask=RS.CLASSES[cls]["mask"],
                         arm=[RS.ARM_EMPTY] * RS.ARMOURY_N)
        ctx["left"] = 0
        TK.act(ctx, "give", [LU, 2])
        TK.act(ctx, "give", [PL, 9])
        rb = RG.run_block(m, p)
        arm = [tuple(e) for e in struct.iter_unpack("<BBBH", rb[K["RRRN_ARMOURY"]:K["RRRN_ARMOURY"]
                                                                 + RS.ARM_SIZE * RS.ARMOURY_N])]
        check(hold_of(m, p) == TK._cells(ctx) and arm == ctx["arm"] and ctx["left"] == 8,
              "%s: the grant: the hold %r, armoury %r (rrtalk %r, %r, %d left)"
              % (tag, [x for x in hold_of(m, p) if x[0]], arm[:3],
                 [x for x in TK._cells(ctx) if x[0]], ctx["arm"][:3], ctx["left"]))
        check(RS.hold_units(hold_of(m, p), LU, arm) == 2 and RS.hold_units(hold_of(m, p), PL, arm) == 1,
              "%s: two LURCHERs (instances, first racks) and one PLATING aboard" % tag)
        foot = stn(m, p, lst, "st_cfoot", 20).decode("latin-1").strip()
        check(stn(m, p, lst, "st_tnode")[0] == TK.START("PARKLA", "FED") and foot == TK.LEFT
              and stn(m, p, lst, "st_twhy")[0] == 1,
              "%s: FED with the foot %r (want %r: LEFT BEHIND said)" % (tag, foot, TK.LEFT))
        RA.shot(m, tag, "f4-left-behind")
        NK.key(p, "ArrowDown", "Down: a key - the foot the keys again")
        p.wait_ticks(4)
        foot = stn(m, p, lst, "st_cfoot", 20).decode("latin-1").strip()
        check(stn(m, p, lst, "st_twhy")[0] == 0 and foot != TK.LEFT,
              "%s: after a key the foot is the keys again (%r)" % (tag, foot))
        NK.key(p, "Enter", "Enter: CLOSE CHANNEL")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the grant", 20.0)
        m.pause()                           # (the topic as shipped again)
        try:
            img = bytes(m.read(mseg << 4, 0x10000))
            at = img.find(b"FEED THEM\0" + new)
            while at >= 0:
                m.write((mseg << 4) + at + 10, old)
                at = img.find(b"FEED THEM\0" + new, at + 1)
        finally:
            m.run()
        p.wait_ticks(200)
        # 2. UNMET: FOOD 2 - greyed, the reason in the row and the foot
        h = RS.hold_empty()
        h[use[0]] = (F, 2)
        RG.state_poke(m, p, K["RRST_RUN"] + 72, RS.hold_bytes(h))
        cr0 = credits(m, p)
        ok, rows = klang(m, p, lst, tag, form, cells, nrows)
        if not ok:
            return
        ctx = TK.ctx_new(name=name, v=[0, 0], credits=cr0, hold=list(h))
        _, chs = node_is(m, p, lst, tag, rows, TK.START("PARKLA"), form, "CHALLENGE, hungry", ctx)
        check(chs[1][2].strip() == "FEED THEM (NEED 3 FOOD)" and chs[1][3] == "NEED 3 FOOD",
              "%s: FOOD 2: the row %r greyed %r" % (tag, chs[1][2], chs[1][3]))
        RA.shot(m, tag, "f2a-greyed")
        NK.key(p, "ArrowDown", "Down: FEED THEM (greyed)")
        p.wait_ticks(4)
        RA.shot(m, tag, "f2-challenge-unmet")
        NK.key(p, "Enter", "Enter: refused")
        p.wait_ticks(6)
        foot = stn(m, p, lst, "st_cfoot", 20).decode("latin-1").strip()
        check(stn(m, p, lst, "st_twhy")[0] == 1 and foot == "NEED 3 FOOD"
              and stn(m, p, lst, "st_tnode")[0] == TK.START("PARKLA")
              and hold_of(m, p) == h and credits(m, p) == cr0,
              "%s: Enter on the greyed feast: foot %r, node %d, the hold kept %s (want NEED 3 FOOD)"
              % (tag, foot, stn(m, p, lst, "st_tnode")[0], hold_of(m, p) == h))
        RA.shot(m, tag, "f3-refused")
        RA.typed(m, p, lst, lambda: m.key("Escape"), cells, nrows)     # (Esc: OFFER CREDITS)
        check(stn(m, p, lst, "st_tnode")[0] == TK.START("PARKLA", "INSULT"), "%s: Esc: INSULT" % tag)
        NK.key(p, "Enter", "Enter: WEAPONS FREE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the insult", 20.0)
        check(RG.state_read(m, p, TALK + 3, 1)[0] == 2, "%s: INSULT: the outcome FIGHT" % tag)
        print("regulusfeast: %s: the feast met and eaten, a grant landed and its overflow said, "
              "unmet and refused with its reason" % tag,
              flush=True)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    if os.environ.get("FEASTSHOTS"):
        os.environ["ARRSHOTS"] = os.environ["FEASTSHOTS"]
    lst = RH.Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst)
    if FAILS:
        print("regulusfeast: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusfeast: OK")


if __name__ == "__main__":
    main()
