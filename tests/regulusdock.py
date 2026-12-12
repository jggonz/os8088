#!/usr/bin/env python3
"""regulusdock - Regulus Run's DOCK, LAUNCH and the DERIVED SHIP (REGULUS-SPEC
17.10, 18.22, 19.18.6, 12.7.13; RR_ABI 72) on the emulated 5150 with CGA, a
lone Hercules and an XT's VGA, a real run from NEW RUN:

  0. NEW RUN starts DOCKED: its set-up made (the run's DOCK byte the home
     system's first station + 1), then mode STATION on that station - and
     NOTHING written (RR_ABI 104: the slot untouched until the launch);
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

THE COCKPIT WHILE DOCKED (REGULUS-SPEC 19.18.9, RR_ABI 82; the owner's
"buying Sub fuel doesn't refill the meter bar until I exit the station"):
in 1 the flares and both tanks are drawn down too, and after each of
REPAIR, REARM (and in 4 REFUEL) - the station screen still up - VID's instrument
caches on EVERY page show the purchase (the HULL bar full, the flares'
digit, the JMP pips, the SUB bar full, the credits); in 2 the BUY's unit is
in the status strip's cargo count before LEAVE.

REFUEL'S PAGE AND THE STOCK (REGULUS-SPEC 19.18.10, 27.5, 27.6.1, RR_ABI
83, 165): 4, after CONTINUE, the mailbox on the home's SECOND station (the
first, where NEW RUN docks, sells no jump fuel since 27.6.1) with the jump
tank at 1 unit and the station its whole stock, 2 units (jhome): the page
opens filled (two units, the sub tank), Left makes it a PART purchase (a
unit), the gauges follow; F and Enter take the last unit - SOLD OUT on the
page, the record's 2.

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
import reguluscockpit as RC                                 # noqa: E402
import rrpanel as RP                                        # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
FAILS = []
RG.FAILS = FAILS                # (regulusgen's own checks - rehail_dock's - count here too)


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


VIDS = {"cga": ("cga", "build/rrvidc.lst", 1), "herc": ("herc", "build/rrvid.lst", 2),
        "vga": ("p16", "build/rrvp.lst", 2)}


class Hud(object):
    """VID's instrument caches, each page's set, read at a frame's end
    (reguluscockpit's method): the HULL and SUB bars' lengths in pixels,
    the JMP pips', AMMO's, CREDITS' and CARGO's cells."""
    def __init__(self, m, p, tag):
        adapter, lst, npg = VIDS[tag]
        _, inst, _ = RP.build(adapter, "wren")
        txt = (RP.IT_TEXT, RP.IT_STEXT)
        bar = (RP.IT_HBAR, RP.IT_VBAR)

        def find(f):
            return next((n, i) for n, i in enumerate(inst) if f(i))
        self.ins = dict(
            hull=find(lambda i: i["type"] in bar and i["src"] == RP.SRC["hull"]),
            sub=find(lambda i: i["type"] in bar and i["src"] == RP.SRC["subspace"]),
            jump=find(lambda i: i["type"] in txt and i["src"] == RP.TS_JUMP),
            ammo=find(lambda i: i["type"] in txt and i["src"] == RP.TS_AMMO),
            cred=find(lambda i: i["type"] in txt and i["src"] == RP.TS_CRED),
            cargo=find(lambda i: i["type"] in txt and i["src"] == RP.TS_CARGO))
        self.sets = [RC.lst_imm(lst, "vid_ic")] + ([RC.lst_imm(lst, "vid_ic2")] if npg > 1 else [])
        self.m, self.p = m, p

    def full(self, what):
        return self.ins[what][1]["len"]

    def read(self):
        m, p = self.m, self.p
        m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": RC.frame_end()}])
        try:
            for _ in range(2):
                if m.stopped():
                    m.run()
                M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
            vseg = p.block()["slots"]["V"][0] << 4
            pages = []
            for base in self.sets:
                pg = {}
                for k, (n, i) in self.ins.items():
                    c = vseg + base + n * RC.RP_CACHE
                    if i["type"] in (RP.IT_TEXT, RP.IT_STEXT):
                        pg[k] = bytes(m.read(c + RC.RPC_TEXT, RP.TEXTLEN[i["src"]]))
                    else:
                        pg[k] = struct.unpack("<H", bytes(m.read(c + RC.RPC_D, 2)))[0]
                pages.append(pg)
        finally:
            m.breakpoints([])
            m.run()
        return pages

    def until(self, ok, tries=30):
        """Frame ends until ok(page) on every page -> the last pages."""
        for _ in range(tries):
            pages = self.read()
            if all(ok(pg) for pg in pages):
                break
        return pages


def fu_(m, seg, lst, name):
    return m.read((seg << 4) + lst.bss(name), 1)[0]


def to_entry(m, p, seg, sel, k, what):
    while m.read((seg << 4) + sel, 1)[0] < k:
        stn_key(p, "ArrowDown", "to " + what)
    while m.read((seg << 4) + sel, 1)[0] > k:
        stn_key(p, "ArrowUp", "to " + what)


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
            check(why == R.SW_OK and srun[G.run_at("run_flags") + 1] == 0
                  and not srun[G.run_at("run_flags")] & G.RUNF_SAVE
                  and G.run_place(srun)[0] == home,
                  "%s: the save on LEAVE - NEW RUN's FIRST (RR_ABI 104): why %d, DOCK %d, "
                  "flags %02X, place %r (want OK, 0: in flight, the first save made, at "
                  "the station %d)" % (tag, why, srun[G.run_at("run_flags") + 1],
                                       srun[G.run_at("run_flags")], G.run_place(srun), home))
            RF.shot(m, tag, "d1-launched")
        hmax = R.stat_of(R.derive(R.WREN)).hull_max
        fmax = R.stat_of(R.derive(R.WREN)).flares
        RG.state_poke(m, p, S.offs_of("phull"), struct.pack("<H", 60))
        RG.state_poke(m, p, S.offs_of("pflare"), b"\0")    # (REARM: the flares)
        o = S.nvb()                     # (REFUEL: a lane's jump fuel, a little sub)
        jcap = RG.state_read(m, p, K["RRST_NAV"], o['SIZE'])[o['JCAP']]
        RG.state_poke(m, p, K["RRST_NAV"] + o['JFUEL'], bytes([1, 5]))
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_credits"),   # (the bank
                      struct.pack("<I", 20000))     # for every service and the BUY)
        RG.state_poke(m, p, K["RRST_RUN"] + G.run_at("run_ship") + 2, struct.pack("<H", 60))
        node = RG.state_read(m, p, K["RRST_RUN"] + G.run_at("run_node"), 1)[0]
        cr0 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
        sc = p.block()["segs"]["SCENE"] << 4
        m.write(sc + K["RRSL"] + K["RRSL_HOLD"], b"\x02")
        p.command("mode", K["RRMO_STATION"])
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "STATION (the mailbox)", 20.0)
        p.wait_ticks(6)
        seg = p.block()["slots"]["M4"][0]
        hud = Hud(m, p, tag)
        h0 = hud.until(lambda pg: True, 1)
        RF.shot(m, tag, "h0-docked-worn")
        check(all(pg["hull"] < hud.full("hull") and pg["sub"] < hud.full("sub") for pg in h0),
              "%s: docked worn: the HULL and SUB bars %r (want short of %d, %d)"
              % (tag, [(pg["hull"], pg["sub"]) for pg in h0], hud.full("hull"), hud.full("sub")))
        to_entry(m, p, seg, sel, R.M_REPAIR, "REPAIR")
        stn_key(p, "Enter", "REPAIR")
        RF.shot(m, tag, "d2-repaired")
        pg = hud.until(lambda pg: pg["hull"] == hud.full("hull"))
        RF.shot(m, tag, "h1-repaired")
        check(all(x["hull"] == hud.full("hull") for x in pg),
              "%s: REPAIR, docked: the cockpit's HULL bar %r px on the pages (want %d: full "
              "before LEAVE)" % (tag, [x["hull"] for x in pg], hud.full("hull")))
        to_entry(m, p, seg, sel, R.M_REARM, "REARM")
        stn_key(p, "Enter", "REARM")
        fd = str(min(9, fmax)).encode()
        pg = hud.until(lambda pg: (b"F" + fd) in pg["ammo"])
        RF.shot(m, tag, "h2-rearmed")
        check(all((b"F" + fd) in x["ammo"] for x in pg),
              "%s: REARM, docked: the cockpit's AMMO %r (want F%s)"
              % (tag, [x["ammo"] for x in pg], fd.decode()))
        # A WEAPON'S ROUNDS ARE ITS OWN (RR_ABI 88, 19.18.11): OUTFIT, the
        # ALT's stock LURCHER REMOVED to the hold - an instance carrying its
        # rack and reserve, the mount empty, the cockpit's AMMO following -
        # then FITTED back: the same rounds, the rack first
        sh0 = R.run_ship(RG.run_block(m, p))
        rounds = sh0["ammo"][1] + sh0["rsv"][1]
        to_entry(m, p, seg, sel, R.M_OUTFIT, "OUTFIT")
        stn_key(p, "Enter", "OUTFIT's slots")
        stn_key(p, "ArrowDown", "the ALT")
        stn_key(p, "Enter", "its form")
        stn_key(p, "ArrowDown", "REMOVE")
        RF.shot(m, tag, "w1-remove-row")
        stn_key(p, "Enter", "REMOVE: to the hold")
        rb = RG.run_block(m, p)
        sh1, arm = R.run_ship(rb), R.armoury_of(rb)
        hold = R.hold_of(rb[R.run3_at("run_hold"):R.run3_at("run_hold") + 2 * R.CELLS])
        inst = [arm[it - R.I_ARMOURY] for it, n in hold if it >= R.I_ARMOURY]
        pg = hud.until(lambda pg: b"M-" in pg["ammo"] or b"M0" in pg["ammo"], 20)
        RF.shot(m, tag, "w2-removed")
        check(sh1["parts"][1] == R.W_EMPTY and (R.W_LURCHER, 0, 0, rounds) in inst,
              "%s: REMOVE: the ALT %02X, the instances %r (want empty, LURCHER with %d rounds)"
              % (tag, sh1["parts"][1], inst, rounds))
        stn_key(p, "Enter", "FIT it back")
        rb = RG.run_block(m, p)
        sh2 = R.run_ship(rb)
        rk = R.WEAPONS[R.W_LURCHER]["rack"]
        want = (R.W_LURCHER, min(rounds, rk), rounds - min(rounds, rk))
        pg = hud.until(lambda pg: (b"M%d" % min(9, want[1])) in pg["ammo"], 20)
        RF.shot(m, tag, "w3-fitted-back")
        check((sh2["parts"][1], sh2["ammo"][1], sh2["rsv"][1]) == want
              and all((b"M%d" % min(9, want[1])) in x["ammo"] for x in pg),
              "%s: FIT back: the ALT %r, the cockpit's AMMO %r (want %r)"
              % (tag, (sh2["parts"][1], sh2["ammo"][1], sh2["rsv"][1]), [x["ammo"] for x in pg], want))
        stn_key(p, "Escape", "the slots")
        stn_key(p, "Escape", "the menu")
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
        # (RR_ABI 98: C at the greeted station is its faction's RE-HAIL, not
        # the viewfinder's hail - REGULUS-SPEC 21.3; REQUEST DOCKING its first choice)
        RG.rehail_dock(m, p, tag)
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
        hb = RG.run_block(m, p)[R.run3_at("run_hold"):R.run3_at("run_hold") + 2 * R.CELLS]
        used = sum(1 for it, n in R.hold_of(hb) if it)
        pg = Hud(m, p, tag).until(lambda pg: pg["cargo"].lstrip().startswith(b"%d/" % used))
        check(all(x["cargo"].lstrip().startswith(b"%d/" % used) for x in pg),
              "%s: BUY, docked: the cockpit's CARGO %r (want %d/..)"
              % (tag, [x["cargo"] for x in pg], used))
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
        # 3. Esc, CONTINUE. (Moved by the keymap, REGULUS-SPEC 19.12.2: Esc in
        # a run's flight no longer saves and leaves at once - it PAUSES the
        # flight and asks LEAVE? Y/N; Y is yes: the run saved, the title.)
        d = RG.leave_q(p, "Esc: LEAVE?")
        check(d["paused"] and d["mode"] == K["RRMO_SYSTEM"],
              "%s: Esc in the run's flight: mode %d, paused %r (want SYSTEM, LEAVE? up)"
              % (tag, d["mode"], d["paused"]))
        NK.key(p, "KeyY", "LEAVE? Y: save and the title")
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
        # 4. REFUEL's PAGE (RR_ABI 83, 165, 19.18.10, 27.5, 27.6.1): the home's
        # SECOND station's stock of 2 units (jhome - the first, where the run
        # started, sells none), none sold and greeted (the run's station
        # record), opened through the mailbox with a unit in the jump tank:
        # the page opens filled (two units, the sub tank), Left takes a unit
        # off - a PART purchase - the gauges follow; then F and Enter take
        # the last unit: SOLD OUT, the record's 2
        sts = [i for i in range(sy[3]) if sy[16 + 16 * i + 5] == N.K_STATION]
        fst = sts[1]                    # (every home has two stations or three: fuelcheck)
        o = S.nvb()
        RG.state_poke(m, p, K["RRST_NAV"] + o['JFUEL'], bytes([1, 5]))
        tb = RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_STNS"], R.STNREC_BYTES)
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_STNS"],
                      R.greet(R.stnrec_put(tb, node, fst, sold=0), node, fst))
        sc = p.block()["segs"]["SCENE"] << 4
        m.write(sc + K["RRSL"] + K["RRSL_STN"], bytes([fst + 1]))
        m.write(sc + K["RRSL"] + K["RRSL_HOLD"], b"\x02")
        p.command("mode", K["RRMO_STATION"])
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "STATION (the mailbox) on the home's second station", 20.0)
        p.wait_ticks(6)
        seg = p.block()["slots"]["M4"][0]
        hud = Hud(m, p, tag)
        check(fu_(m, seg, lst, "st_spoi") == fst, "%s: the mailbox's station %d (want %d)"
              % (tag, fu_(m, seg, lst, "st_spoi"), fst))
        to_entry(m, p, seg, sel, R.M_REFUEL, "REFUEL")
        stx = RH.Stn(m, p, lst, "herc" if tag == "herc" else "lo")   # (its costs:
        ke, kr = lst.label("st_key"), lst.after_call("st_key", "st_frame")  # 19.14.3's way)

        def cost(code, what):
            c = stx.cycles_of(ke, kr, lambda: m.key(code))
            p.wait_ticks(2)
            print("regulusdock: %-4s REFUEL's %-10s %8d cycles %6.1f ms" % (tag, what, c, c / 4772.727),
                  flush=True)
        cost("Enter", "page open")
        fu = lambda n: m.read((seg << 4) + lst.bss(n), 1)[0]   # noqa: E731
        RF.shot(m, tag, "r1-refuel-page")
        check((fu("st_foc"), fu("st_fja"), fu("st_fsa"), fu("st_jrem")) == (6, 2, 35, 2),
              "%s: REFUEL's page: focus, jump, sub chosen, units left %r (want 6, 2, 35, 2)"
              % (tag, (fu("st_foc"), fu("st_fja"), fu("st_fsa"), fu("st_jrem"))))
        cost("ArrowLeft", "step")
        RF.shot(m, tag, "r2-partial-chosen")
        cost("Enter", "buy")
        cr = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
        pg = hud.until(lambda pg: pg["jump"].count(bytes([RP.RP_PIPF])) == 2
                       and pg["sub"] == hud.full("sub") and str(cr).encode() in pg["cred"])
        RF.shot(m, tag, "r3-partial-bought")
        sh = R.run_ship(RG.run_block(m, p))
        tb = RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_STNS"], R.STNREC_BYTES)
        check((sh["jfuel"], sh["sfuel"], R.fsold_get(tb, node, fst), fu("st_jrem")) == (2, 40, 1, 1),
              "%s: a part REFUEL: the record's tanks %d/%d, the station's units sold %d, left %d "
              "(want 2/40, 1, 1)" % (tag, sh["jfuel"], sh["sfuel"], R.fsold_get(tb, node, fst),
                                     fu("st_jrem")))
        check(all(x["jump"].count(bytes([RP.RP_PIPF])) == 2 and x["sub"] == hud.full("sub")
                  for x in pg),
              "%s: a part REFUEL, docked: the cockpit's JMP pips %r, SUB bar %r px (want 2 filled, "
              "%d px: before LEAVE)" % (tag, [x["jump"] for x in pg], [x["sub"] for x in pg],
                                        hud.full("sub")))
        check(all(str(cr).encode() in x["cred"] for x in pg),
              "%s: the services, docked: the cockpit's credits %r (want %d)"
              % (tag, [x["cred"] for x in pg], cr))
        stn_key(p, "KeyF", "F: fill")
        stn_key(p, "Enter", "the last unit")
        lanes = 3                       # (27.5: the pips are units - 1 + 2 bought)
        pg = hud.until(lambda pg: pg["jump"].count(bytes([RP.RP_PIPF])) == lanes)
        p.wait_ticks(2)
        RF.shot(m, tag, "r4-sold-out")
        W = R.body_w("herc" if tag == "herc" else "lo")
        row2 = bytes(m.read((seg << 4) + lst.bss("st_cpg") + 2 * W * 2, W)).decode("latin-1")
        tb = RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_STNS"], R.STNREC_BYTES)
        check("SOLD OUT" in row2 and R.fsold_get(tb, node, fst) == 2 and fu("st_jrem") == 0
              and all(x["jump"].count(bytes([RP.RP_PIPF])) == lanes for x in pg),
              "%s: SOLD OUT: the page's row %r, units sold %d, the pips %r (want SOLD OUT, 2, "
              "%d filled)" % (tag, row2, R.fsold_get(tb, node, fst), [x["jump"] for x in pg], lanes))
        stn_key(p, "Escape", "the menu")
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
