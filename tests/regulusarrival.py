#!/usr/bin/env python3
"""regulusarrival - Regulus Run's ARRIVAL PAGES (REGULUS-SPEC 19.13.1; Wave
H7's screen half, REGULUS-SHIPS-PLAN H-S24, H-S25): STN's TUTORIAL and the
BACKSTORY talk in the cockpit's viewscreen, on the emulated 5150 with CGA, a
lone Hercules and an XT's VGA.

A NEW RUN in a fresh slot starts DOCKED (RR_ABI 72) with the RUN block's
run_intro 1, so its first station screen opens the tutorial first:

  1. the tutorial, page 0: every text row STN puts (a breakpoint on
     st_pdraw's put: the row, the cells, st_tb) equal rrship.page_rows('help',
     0) - and each row's length on the card (st_plen); Enter: page 1, as
     rrship says, its cost (st_key);
  2. Esc: the talk (run_intro 2), step 0, rows and the box as rrship says;
     Enter: step 1 (VANCE's portrait on the player's side); Esc: the station
     screen (st_scr 1), run_intro 0 - never again this run;
  3. T at the station: the talk again (run_intro stays 0); Esc: the station;
     H: the tutorial; Esc: the station; Esc LEAVEs;
  4. H in SYSTEM: mode HOLD with the tutorial (STATE's RRST_PGREQ), its OPEN's
     cost from the key (st_pgo inside st_frame); Esc: SYSTEM.

ARRSHOTS=dir keeps the screens. The costs are printed (cycles, ms at 4.77 MHz).

    python3 tests/regulusarrival.py [--only cga|herc|vga]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrgal as G                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as RS                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
HZ = 4772727
FAILS = []
COSTS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusarrival: FAIL " + msg, flush=True)
    return cond


def put_site(lst):
    """st_pdraw's row put: the `call st_tput` after its `.p1:`"""
    L = tl().L
    k0 = [k for k, ln in enumerate(L) if re.search(r"\sst_pdraw:", ln)][0]
    k1 = [k for k in range(k0, len(L)) if re.search(r"^\s*\d+\s+(<1>)?\s*\.p1:", L[k])][0]
    for k in range(k1, k1 + 20):
        mm = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)\s+(<1>)?\s+call st_tput", L[k])
        if mm:
            return int(mm.group(1), 16)
    raise SystemExit("regulusarrival: no row put in st_pdraw")


def drawn(m, p, lst, site, press):
    """Every row st_pdraw puts after `press`: {row: text} (the cells put,
    trailing blanks dropped)"""
    seg = p.block()["slots"]["M4"][0]
    tb = tl().bss("st_tb")
    rows = {}
    m.breakpoints([{"type": "execseg", "seg": seg, "off": site}])
    press()
    while True:
        try:
            M.until(m, lambda mm: mm.stopped(), "a row put", guest=3.0)
        except M.MartyError:
            break
        r = m.regs()
        rows[r["bx"] // 8] = bytes(m.read((seg << 4) + tb, r["cx"])).decode("latin-1").rstrip()
        m.run()
    m.breakpoints([])
    m.run()
    return rows


def typed(m, p, lst, press, cells, nrows, ledger=False):
    """THE TALK'S PUTS (REGULUS-SPEC 20.4): every st_tput from `press` until
    the node's typing is out (st_tdone) - its paper, its runs, its choices -
    laid onto a canvas of the view's text rows -> the rows as the card shows
    them (trailing blanks dropped), and the puts' count"""
    seg = p.block()["slots"]["M4"][0]
    tb = tl().bss("st_tb")
    NAME_YS.clear()
    canvas = [[" "] * cells for _ in range(nrows)]
    n = 0
    # (st_tput: the station core's, STN's own source again since
    # REGULUS-SPEC 19.13.4 - every put, the talk's and the core's, stops there)
    m.breakpoints([{"type": "execseg", "seg": seg, "off": tl().label("st_tput")}])
    press()
    idle = 0
    while True:
        try:
            M.until(m, lambda mm: mm.stopped(), "a put", guest=1.5)
        except M.MartyError:
            idle += 1                   # (no put for 6 guest seconds and the
            if stn(m, p, lst, "st_tdone")[0] or idle > 4:   # text not out:
                break                   # no talk - the caller's checks fail)
            continue
        idle = 0
        r = m.regs()
        x, y, k = r["ax"] // 8, r["bx"] // 8, r["cx"]
        if y == 0:
            NAME_YS.add(r["bx"])
        if y < nrows:
            for i, ch in enumerate(bytes(m.read((seg << 4) + tb, k)).decode("latin-1")):
                if x + i < cells:
                    canvas[y][x + i] = ch
        n += 1
        m.run()
    m.breakpoints([])
    m.run()
    if not ledger and ledger_up(m, p, lst):     # (REGULUS-SPEC 20.17) THE LEDGER
        LEDGERS.append({r: "".join(c).rstrip() for r, c in enumerate(canvas)})
        return typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)  # passed: the
    return canvas, n                            # node after it, as before it


LEDGERS = []        # typed(): every LEDGER page passed (its rows), REGULUS-SPEC 20.17


def ledger_up(m, p, lst):
    """(REGULUS-SPEC 20.17) a talk's LEDGER page is up: the pages' stage
    holds a talk and st_tsum (over st_cpg, past the pages' own fields) is 1"""
    return (stn(m, p, lst, "st_scr")[0] == 2 and stn(m, p, lst, "st_pgk")[0] == 2
            and stn(m, p, lst, "ST_POVEND")[0] == 1)


def past_ledger(m, p, lst):
    """a key on the LEDGER when it is up (a choice pressed by a bare key)"""
    if ledger_up(m, p, lst):
        m.key("Enter")
        p.wait_ticks(4)


NAME_YS = set()     # typed(): the view y of every put in text row 0


def name_clear(tag, form, what):
    """(REGULUS-SPEC 19.14.5, 20.4) the talk's NAME put a row (Hercules
    two) under the view's top frame - rrtalk.NAME_Y - and nothing else put
    in its text row"""
    import rrtalk as TK
    return check(NAME_YS == {TK.NAME_Y[form]}, "%s: %s: the name put at view y %s (want %d)"
                 % (tag, what, sorted(NAME_YS), TK.NAME_Y[form]))


def talk_is(m, p, lst, tag, rows, n, form, what):
    """a talk's node on the card: its rows and each row's end (st_plen) as
    rrship.page_rows('talk') - rrtalk.page - says"""
    want, nn, box = RS.page_rows("talk", n, 0, form)
    if box:                             # (the speaker's box is no text: its
        import rrtalk as TK             # placeholder's ? cell is a put)
        x0, x1 = TK.box_cells(form, box[0])
        for r in range(TK.TOP, TK.TOP + TK.FORMS[form]["bh"]):
            rows[r][x0:x1] = [" "] * (x1 - x0)
    rows = {r: "".join(c).rstrip() for r, c in enumerate(rows)}
    plen = stn(m, p, lst, "st_plen", len(want))
    ok = check(list(plen) == [len(w) for w in want],
               "%s: %s: the rows' ends %r (rrtalk %r)" % (tag, what, list(plen), [len(w) for w in want]))
    for r, w in enumerate(want):
        ok &= check(rows.get(r, "") == w, "%s: %s: row %d %r (rrtalk %r)" % (tag, what, r, rows.get(r), w))
    return name_clear(tag, form, what) and ok


# THE PAGES ARE STN'S (REGULUS-SPEC 19.13.4, RR_ABI 146; TLK's in slot M5
# from 117 to 145): st_scr says which screen is up (2 while the pages' stage
# holds the pages), and every byte of a page or a talk is STN's bss
STN_OWN = ("st_scr", "st_svc", "st_lmode")
_TL = []


def tl():
    """the pages' and talks' listing: STN's (rrstn.lst) since 19.13.4"""
    if not _TL:
        _TL.append(RH.Lst("rrstn"))
    return _TL[0]


def stn(m, p, lst, name, n=1):
    seg = p.block()["slots"]["M4"][0]
    return bytes(m.read((seg << 4) + (lst if name in STN_OWN else tl()).bss(name), n))


def intro(m, p):
    return RG.run_block(m, p)[G.run_at("run_intro")]


def page_is(m, p, lst, tag, rows, kind, n, form, what, whole=True):
    want, nn, box = RS.page_rows(kind, n, 0, form)
    plen = stn(m, p, lst, "st_plen", len(want))
    ok = check(list(plen) == [len(w) for w in want],
               "%s: %s: the rows' lengths %r (rrship %r)" % (tag, what, list(plen), [len(w) for w in want]))
    for r, w in enumerate(want):
        if r in rows or whole:
            ok &= check(rows.get(r, "") == w, "%s: %s: row %d %r (rrship %r)" % (tag, what, r, rows.get(r), w))
    return ok


def shot(m, tag, name):
    d = os.environ.get("ARRSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def one(tag, machine, form, lst):
    SP, SH = RG._maps()
    site = put_site(lst)
    # (the pages' keys and open: st_kpg and st_pgo in st_frame's pages'
    # stage; the open's cost is the pages' draw - the screens' part,
    # st_pgask's geometry and the foot strip's save, is before it)
    key_e, key_r = tl().label("st_kpg"), tl().after_call("st_kpg", "st_frame")
    go_e, go_r = tl().label("st_pgo"), tl().after_call("st_pgo", "st_frame")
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
        st = RH.Stn(m, p, tl(), form, "M4")
        # 1 THE TUTORIAL, opened by the arrival
        check(stn(m, p, lst, "st_scr")[0] == 2 and stn(m, p, lst, "st_pgk")[0] == 1 and intro(m, p) == 1,
              "%s: the arrival: st_scr %d, the kind %d, run_intro %d (want the pages, the tutorial, 1)"
              % (tag, stn(m, p, lst, "st_scr")[0], stn(m, p, lst, "st_pgk")[0], intro(m, p)))
        want, nn, _b = RS.page_rows("help", 0, 0, form)
        check(list(stn(m, p, lst, "st_plen", len(want))) == [len(x) for x in want]
              and stn(m, p, lst, "st_pnn")[0] == nn,
              "%s: the tutorial's page 0: lengths %r, pages %d (rrship %r, %d)"
              % (tag, list(stn(m, p, lst, "st_plen", len(want))), stn(m, p, lst, "st_pnn")[0],
                 [len(x) for x in want], nn))
        shot(m, tag, "a0-tutorial")
        COSTS.append((tag, "a page step (Enter)", st.cycles_of(key_e, key_r, lambda: m.key("Enter"))))
        p.wait_ticks(4)
        rows = drawn(m, p, lst, site, lambda: m.key("ArrowLeft"))
        page_is(m, p, lst, tag, rows, "help", 0, form, "Left: page 0 again", whole=False)
        rows = drawn(m, p, lst, site, lambda: m.key("Enter"))
        page_is(m, p, lst, tag, rows, "help", 1, form, "Enter: page 1", whole=False)
        shot(m, tag, "a1-tutorial1")
        # 2 THE TALK (on the conversation engine, REGULUS-SPEC 20): typed
        cells, nrows = (56, 26) if form == "herc" else (32, 16)
        rows, n = typed(m, p, lst, lambda: m.key("Escape"), cells, nrows)
        talk_is(m, p, lst, tag, rows, 0, form, "Esc: the talk's node 0, typed (%d puts)" % n)
        check(intro(m, p) == 2 and stn(m, p, lst, "st_pgk")[0] == 2,
              "%s: Esc on the tutorial: run_intro %d, kind %d (want 2, the talk)"
              % (tag, intro(m, p), stn(m, p, lst, "st_pgk")[0]))
        shot(m, tag, "a2-talk0")
        tt_e, tt_r = tl().label("st_ttype"), tl().after_call("st_ttype", "st_frame")
        rows, n = typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        talk_is(m, p, lst, tag, rows, 1, form, "Enter: the talk's node 1, typed (%d puts)" % n)
        check(stn(m, p, lst, "st_pside")[0] == 4,
              "%s: node 1's box %d (want 4: a portrait, the player's side)"
              % (tag, stn(m, p, lst, "st_pside")[0]))
        shot(m, tag, "a3-talk1")
        COSTS.append((tag, "a talk's step (Enter)", st.cycles_of(key_e, key_r, lambda: m.key("Enter"))))
        COSTS.append((tag, "a typing frame", st.cycles_of(tt_e, tt_r, lambda: None)))
        p.wait_ticks(2)
        COSTS.append((tag, "a typing frame, later", st.cycles_of(tt_e, tt_r, lambda: None)))
        NK.key(p, "Escape", "Esc: past the talk")
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_scr")[0] == 1 and intro(m, p) == 0,
              "%s: after the talk: st_scr %d, run_intro %d (want the station, 0)"
              % (tag, stn(m, p, lst, "st_scr")[0], intro(m, p)))
        shot(m, tag, "a4-station")
        # 3 T AND H AT THE STATION
        NK.key(p, "KeyT", "T: the talk again")
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_pgk")[0] == 2 and stn(m, p, lst, "st_scr")[0] == 2 and intro(m, p) == 0,
              "%s: T: kind %d, st_scr %d, run_intro %d (want the talk, 0)"
              % (tag, stn(m, p, lst, "st_pgk")[0], stn(m, p, lst, "st_scr")[0], intro(m, p)))
        NK.key(p, "Escape", "Esc: the station")
        p.wait_ticks(4)
        NK.key(p, "KeyH", "H: the tutorial at the station")
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_pgk")[0] == 1 and stn(m, p, lst, "st_scr")[0] == 2,
              "%s: H at the station: kind %d, st_scr %d" % (tag, stn(m, p, lst, "st_pgk")[0],
                                                          stn(m, p, lst, "st_scr")[0]))
        NK.key(p, "Escape", "Esc: the station")
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_scr")[0] == 1, "%s: back at the station: st_scr %d"
              % (tag, stn(m, p, lst, "st_scr")[0]))
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(30)
        # 4 H IN FLIGHT: the open's cost from the key - and THE VIEW ON EVERY
        # PAGE after its close, then after I's open and close, then H's again
        # (REGULUS-SPEC 19.14.3: nothing a screen drew survives on any page -
        # a run's flight, whose packets carry no NAV extension: the case R3D's
        # NAVX-only door missed, red there on every one of the three closes)
        vw = RH.ViewWatch(m, p, tag)
        COSTS.append((tag, "H in flight: the open", st.cycles_of(go_e, go_r, lambda: m.key("KeyH"))))
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD (the tutorial)", 20.0)
        p.wait_ticks(4)
        check(stn(m, p, lst, "st_scr")[0] == 2 and stn(m, p, lst, "st_pgk")[0] == 1,
              "%s: H in flight: st_scr %d, kind %d" % (tag, stn(m, p, lst, "st_scr")[0],
                                                     stn(m, p, lst, "st_pgk")[0]))
        shot(m, tag, "a5-flight-help")
        vw.up()
        NK.key(p, "Escape", "Esc: the flight")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the tutorial", 20.0)
        vw.closed("the tutorial's close in flight", check)
        shot(m, tag, "a6-flight")
        sysm = lambda: p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        hold = lambda: p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0)
        RH.view_close(m, p, tag, check, "the inventory's close after it", lambda: m.key("KeyI"),
                      lambda: m.key("KeyI"), hold, sysm)
        RH.view_close(m, p, tag, check, "the tutorial's second close", lambda: m.key("KeyH"),
                      lambda: m.key("Escape"), hold, sysm)
        shot(m, tag, "a7-flight")


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    lst = RH.Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst)
    for tag, what, cyc in COSTS:
        print("regulusarrival: %-4s %-24s %9d cycles  %7.1f ms" % (tag, what, cyc, cyc * 1000.0 / HZ))
    if FAILS:
        print("regulusarrival: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusarrival: OK")


if __name__ == "__main__":
    main()
