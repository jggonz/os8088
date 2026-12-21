#!/usr/bin/env python3
"""regulushold - Regulus Run's STN (REGULUS-SPEC 19.13, 19.14; Wave H4's first
half): the INVENTORY and the STATION screen in the cockpit's viewscreen, by
keys, on the emulated 5150 with CGA, a lone Hercules and an XT's VGA.

STN is not yet joined to the game's whole flow (Wave H4's second half): the
row POKES the RUN block v3's fields (rrabi.inc RRST_RUN3, which is RRST_RUN
since Wave H1: the ship record, the credits, the hold) and the head's
seed, jumps and kills, from a SYSTEM flight (SETUP's area, the cockpit
drawn), and enters the screens through the debug mailbox (RRMB_MODE HOLD,
STATION) - the way a later wave's dock and SCR's I will. For WREN (6 cells)
and ATLAS (28) - and (0b, 19.4.1) the PILGRIM with a PANNIER, its 18 cells
(the two outside its hull) all holding, the panel rrship's and the glass kept
(PILGRIM-PANNIER-hold):

  1. HOLD: the screen drawn once - its cost in guest cycles (st_open, a
     breakpoint either side) - and every panel line, the title and the detail
     line as the card shows them (STN's row caches, read out of its bss)
     equal rrship.inv_panel, inv_title, inv_detail; the grid's cells drawn;
  2. Right: the cursor moves (rrship.inv_step) - its cost (st_key) - and the
     detail line follows; ZERO transient pixels on the glass while it draws
     (MartyPC's flicker, settled);
  3. E then Y on a stack: the cell empties, a loot record holds it and the
     link's RRSL_POD names it (rrship.eject_request); mission cargo asks a
     second time; I closes: mode SYSTEM;
  4. STATION: the menu (rrship.stn_panel), REPAIR's price and the bank after
     (stn_detail, stn_new), Enter: the bank, the hull and the sections as
     rrship.repair says; SELL, a stack: Enter the item's popup
     (rrship.inv_popup; none to show sells at once), Enter again: the bank
     as rrship.sell says (19.12.2); BUY's
     greyed reason; Esc leaves.

STNSHOTS=dir keeps the screens. The costs are printed: cycles and ms at
4.77 MHz.

    python3 tests/regulushold.py [--only cga|herc|vga]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as RS                                         # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
ADAPTERS = (("cga", "os8088_5150_cga_gla", "lo"),
            ("herc", "os8088_5150_herc_gla", "herc"),
            ("vga", "os8088_xt_vga", "lo"))
HZ = 4772727
FAILS = []
COSTS = []
G2SEEN = []      # (28.14) the trade goods each market listed, their roles
NOFIT = []       # (19.18.7) the markets' WILL NOT FIT THIS SHIP rows the row read


def traded(m, stb, stn, before, after, tag, name):
    """(28.5) a trade good bought or sold: the game's trade records equal
    rrship.here_deal's -> the record with the market made again"""
    it, n0 = before
    n1 = after[1] if after[0] == it else 0
    tr = stn.get('trade') or {}
    if it not in tr or n0 == n1:
        return stn
    delta = n0 - n1                      # (+ sold; a buy passes (it, 0), (it, q): - q)
    run, sysb = stn['_ctx']
    wrun = RS.here_deal(run, sysb, stn['poi'], it, delta)
    g = bytes(m.read(stb + K["RRST_RUN"] + K["RRRN_TRADE"], 64))
    check(g == RS.trade_tbl(wrun), "%s %s: the trade records after %+d %s"
          % (tag, name, delta, RS.ITEMS[it]['name']))
    return RS.with_trade(stn, wrun, sysb)


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulushold: FAIL", msg)
    return cond


class Lst(object):
    """rrstn.lst (or `mod`'s): a label's offset, a bss name's. The pages
    and the talks are STN's again (REGULUS-SPEC 19.13.4; TLK's, rrtlk, from
    RR_ABI 117 to 145), so `mod` is rrstn for all of them."""
    def __init__(self, mod="rrstn"):
        self.mod = mod
        self.L = open(os88build.at("build/%s.lst" % mod)).read().split("\n")
        src = ""
        for gen in ("build/rrgen/rrstn.inc", "build/rrgen/rrarms.inc"):   # (STN's
            src += open(os88build.at(gen)).read() + "\n"     # generated constants)
        # (the code's constants, then THE BSS CHAIN, rrstnb.inc, read last,
        # so every name in it has its offset)
        for inc in ("rrstnce.inc", "rrstn.asm", "rrstnb.inc"):
            src += open(os.path.join(ROOT, "apps", "regulus", inc)).read() + "\n"
        self.src = src

    def label(self, name):
        for k, ln in enumerate(self.L):
            if re.search(r"\s%s:" % re.escape(name), ln):
                for j in range(k, k + 8):
                    m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", self.L[j])
                    if m:
                        return int(m.group(1), 16)
        raise SystemExit("regulushold: no label %s" % name)

    def after_call(self, name, inproc):
        """The offset right after `call <name>` inside proc `inproc`."""
        start = None
        for k, ln in enumerate(self.L):
            if re.search(r"\s%s:" % re.escape(inproc), ln):
                start = k
            if start is not None and re.search(r"call %s\s*$" % re.escape(name), ln):
                m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F]+)", ln)
                return int(m.group(1), 16) + len(m.group(2)) // 2
        raise SystemExit("regulushold: no call %s in %s" % (name, inproc))

    def bss(self, name):
        """A bss name's offset: the source's equ chain from rr_image_end (the
        built image's length, its header's RRH_IMAGE; REGULUS-SPEC 19.13.4)."""
        if not hasattr(self, "_eq"):
            img = open(os88build.at("build/%s.bin" % self.mod), "rb").read()
            env = {"rr_image_end": struct.unpack_from("<H", img, K["RRH_IMAGE"])[0],
                   "rr_hdr": 0}     # (ST_B0 rounds the image's end up from the header)
            for ln in self.src.split("\n"):      # (the code's constants too)
                mm = re.match(r"^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", ln)
                if mm:
                    try:
                        env[mm.group(1)] = int(eval(mm.group(2), {"__builtins__": {}}, env))
                    except (NameError, SyntaxError):
                        pass
            self._eq = env
        return self._eq[name]


def run3(cls, hold, credits, hull=None, hdmg=0, route=0, parts=(0,) * 6, util=(0, 0)):
    """The v3 saved part's bytes (RRST_RUN3) for a ship of class `cls`."""
    b = bytearray(RS.RUN_SAVED)
    sh = RS.ship_fresh(cls, list(parts))
    sh['util'] = list(util)
    if hull is not None:
        sh['hull'] = hull
    sh['hdmg'], sh['route'] = hdmg, route
    sh['brk'] = RS.breach_due(sh['hull'], RS.CLASSES[cls]['hull_max'])
    b[26:26 + RS.SHIP_SIZE] = RS.ship_pack(sh)
    struct.pack_into('<I', b, 66, credits)
    b[72:136] = RS.hold_bytes(hold)
    return bytes(b)


def view_of(r3, gseed, jumps, kills):
    b = bytearray(r3)
    struct.pack_into('<HHH', b, 4, gseed, 0, 0)
    struct.pack_into('<H', b, 14, kills)
    struct.pack_into('<H', b, 16, jumps)
    return RS.run_view(bytes(b))


def pilgrim_pannier():
    """(REGULUS-SPEC 19.4.1, RR_ABI 173) the PILGRIM with a PANNIER: its 18
    cells - the two outside its hull, 5 and 21, included - all holding"""
    m = RS.hold_mask(RS.PILGRIM, (RS.U_PANNIER, 0))
    h = RS.hold_empty()
    for it, n in ((RS.I_ORE, 40), (RS.I_FOOD, 30), (RS.I_MACHINES, 20), (RS.I_SCRAP, 40),
                  (RS.I_ICE, 30), (RS.I_LUXURIES, 30)):
        h, _ = RS.hold_put(h, m, 0, it, n)
    return h


def holds():
    """WREN and ATLAS with mixed holds, a breach, mission cargo."""
    h = RS.hold_empty()
    m = RS.CLASSES[RS.WREN]['mask']
    for it, n in ((RS.I_ORE, 14), (RS.I_FOOD, 4), (RS.I_CRATE, 1), (RS.I_MEDICINE, 3)):
        h, _ = RS.hold_put(h, m, 1 << 8, it, n)
    wren = (RS.WREN, h, 1 << 8, 12480, 60)
    h = RS.hold_empty()
    m = RS.CLASSES[RS.ATLAS]['mask']
    for it, n in ((RS.I_ORE, 40), (RS.I_FOOD, 25), (RS.I_MACHINES, 7), (RS.I_CRATE, 1),
                  (RS.I_LUXURIES, 5), (RS.I_SCRAP, 18),
                  # (REGULUS-SPEC 19.18.16) three of the five goods more
                  (RS.I_ICE, 12), (RS.I_CIRCUITS, 3), (RS.I_BOOTLEG, 2)):
        h, _ = RS.hold_put(h, m, 1 << 13, it, n)
    atlas = (RS.ATLAS, h, 1 << 13, 905, 140)
    return (("WREN", wren), ("ATLAS", atlas))


class Stn(object):
    def __init__(self, m, p, lst, form, slot="M4"):
        self.m, self.p, self.lst, self.form = m, p, lst, form
        self.slot = slot
        self.W = RS.VIEW_TEXT[form]

    def seg(self):
        return self.p.block()["slots"][self.slot][0]

    def bss(self, name, n):
        return bytes(self.m.read((self.seg() << 4) + self.lst.bss(name), n))

    def panel(self):
        """The panel's lines as the card shows them (st_cpan)."""
        w = self.W['panel']
        raw = self.bss("st_cpan", 2 * w * RS.PANEL_LINES[self.form])
        return [raw[2 * w * k:2 * w * k + w].decode("latin-1")
                for k in range(RS.PANEL_LINES[self.form])]

    def attrs(self, k):
        w = self.W['panel']
        return self.bss("st_cpan", 2 * w * (k + 1))[2 * w * k + w:2 * w * (k + 1)]

    def detail(self):
        return self.bss("st_cdet", self.W['detail']).decode("latin-1")

    def title(self):
        return self.bss("st_ctit", self.W['title']).decode("latin-1")

    def profile(self, offs, press):
        """Guest cycles between successive offsets of STN's (a breakpoint
        each, in order) - the open's parts (STNPROF=1)."""
        m, seg = self.m, self.seg()
        out = []
        m.breakpoints([{"type": "execseg", "seg": seg, "off": offs[0]}])
        press()
        M.until(m, lambda mm: mm.stopped(), "STN", guest=20.0)
        c = int(m.status()["cycles"])
        for o in offs[1:]:
            m.breakpoints([{"type": "execseg", "seg": seg, "off": o}])
            m.run()
            M.until(m, lambda mm: mm.stopped(), "STN", guest=20.0)
            c1 = int(m.status()["cycles"])
            out.append(c1 - c)
            c = c1
        m.breakpoints([])
        m.run()
        return out

    def close_cycles(self, press):
        """Guest cycles from st_close to the end of the first whole SYSTEM
        frame after it: the leaving's mode set (or not) and the view drawn
        again (two frame-loop ends past the mode's change)."""
        m, seg = self.m, self.seg()
        m.breakpoints([{"type": "execseg", "seg": seg, "off": self.lst.label("st_close")}])
        press()
        M.until(m, lambda mm: mm.stopped(), "st_close", guest=20.0)
        c0 = int(m.status()["cycles"])
        m.breakpoints([{"type": "execseg", "seg": self.p.block()["spine"], "off": NK.fend()}])
        seen = 0
        while True:
            m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
            if self.p.block()["mode"] == K["RRMO_SYSTEM"]:
                seen += 1
                if seen == 2:
                    break
        c1 = int(m.status()["cycles"])
        m.breakpoints([])
        m.run()
        return c1 - c0

    def cycles_of(self, entry, ret, press):
        """Guest cycles from `entry` to `ret` in STN's segment, `press`
        starting it."""
        m, seg = self.m, self.seg()
        m.breakpoints([{"type": "execseg", "seg": seg, "off": entry}])
        press()
        M.until(m, lambda mm: mm.stopped(), "STN's entry", guest=20.0)
        c0 = int(m.status()["cycles"])
        r0 = m.regs()
        m.breakpoints([{"type": "execseg", "seg": seg, "off": ret}])
        m.run()
        try:
            M.until(m, lambda mm: mm.stopped(), "STN's return", guest=20.0)
        except M.MartyError:
            m.pause()
            for n in ("st_t1", "st_t2", "st_pp0", "st_gy0", "st_hn", "st_cqn", "st_pqn", "st_pts"):
                print(n, bytes(m.read((seg << 4) + self.lst.bss(n), 16)).hex(" "))
            print(m.regs())
            raise SystemExit("regulushold: no return to %04X:%04X from %04X:%04X (now at "
                             "%04X:%04X)" % (seg, ret, r0["cs"], r0["ip"], m.regs()["cs"],
                                             m.regs()["ip"]))
        c1 = int(m.status()["cycles"])
        m.breakpoints([])
        m.run()
        return c1 - c0


def mode_raw(m, p, row):
    """RRMB_MODE written straight into the mailbox on a paused guest (the
    caller's breakpoint already armed, so nothing runs past it), then on."""
    m.pause()
    sc = p.block()["segs"]["SCENE"] << 4          # what STN opens: the link's
    m.write(sc + K["RRSL"] + K["RRSL_HOLD"],      # RRSL_HOLD, as SCR's I and a
            bytes([1 if row == K["RRMO_HOLD"] else 2]))   # dock write it
    base = (p.block()["spine"] << 4) + K["RR_DBG_OFF"]
    m.write(base + K["RRMB_ARG0"], struct.pack("<HH", row, 0))
    m.write(base + K["RRMB_CMD"], bytes([K["RRMB_MODE"]]))
    m.run()


def poke(m, p, r3, gseed, jumps, kills):
    st = p.block()["segs"]["STATE"] << 4
    m.write(st + K["RRST_RUN3"] + 26, r3[26:])  # (RRST_RUN3 is RRST_RUN since H1:
                                                # the head - 'RN', the flags - kept)
    m.write(st + K["RRST_RUN"] + 4, struct.pack("<H", gseed))
    m.write(st + K["RRST_RUN"] + 14, struct.pack("<HH", kills, jumps))


def shot(m, tag, name):
    d = os.environ.get("STNSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def live(m, p):
    """The flight's own stat block's armour and routing (FLT's pstat,
    proute: what the panel shows in flight, Wave H2)."""
    q = {}
    for ln in open(os88build.at("build/rrgen/rrsimeq.inc")):
        mm = re.match(r"^(\w+) equ (\d+)", ln)
        if mm:
            q[mm.group(1)] = int(mm.group(2))
    st = p.block()["segs"]["STATE"] << 4
    return dict(armour=m.read(st + q["FS_pstat"] + q["FSS_armour"], 1)[0],
                route=m.read(st + q["FS_proute"], 1)[0])


def settle(p, n=6):
    p.wait_ticks(n)


def one(tag, machine, form, lst):
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        m.key("Enter")
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 60.0)
        p.wait_ticks(5)
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        # (SETUP's Enter is a skirmish, REGULUS-SPEC 18.26.5: the station
        # flight poked)
        NK.station_flight(m, p)
        p.wait_ticks(30)
        st = Stn(m, p, lst, form)
        open_e, open_r = lst.label("st_oprep"), lst.after_call("st_odraw", "st_frame")
        key_e, key_r = lst.label("st_key"), lst.after_call("st_key", "st_frame")
        # STN into M4 once (from the cache), so its segment is known to the
        # breakpoints; SYSTEM's row leaves M4 as it is
        p.command("mode", K["RRMO_HOLD"])
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "STN in M4", 20.0)
        p.wait_ticks(10)
        shot(m, tag, "0-empty-run")
        NK.key(p, "KeyI", "I closes (st_close: the foot strip put back)")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(30)
        # 0b (19.4.1, RR_ABI 173) the PILGRIM's PANNIER: its two cells outside
        # the hull drawn and counted - the panel rrship's, every cell holding
        hp = pilgrim_pannier()
        r3 = run3(RS.PILGRIM, hp, 3000, route=1, util=(RS.U_PANNIER, 0))
        poke(m, p, r3, 0x2A17, 4, 7)
        v = view_of(r3, 0x2A17, 4, 7)
        v.update(live(m, p))
        mode_raw(m, p, K["RRMO_HOLD"])
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD (PILGRIM)", 20.0)
        settle(p)
        want = [t for t, *_ in RS.inv_panel(v, form)]
        check(st.panel() == want and sum(1 for c in range(32) if hp[c][1]) == 18,
              "%s PILGRIM + PANNIER: the panel %r, rrship %r (18 cells holding)"
              % (tag, st.panel(), want))
        shot(m, tag, "PILGRIM-PANNIER-hold")
        NK.key(p, "KeyI", "I closes")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(30)
        for name, (cls, h, hdmg, credits, hull) in holds():
            r3 = run3(cls, h, credits, hull=hull, hdmg=hdmg, route=1)
            gseed, jumps, kills = 0x2A17, 4, 7
            poke(m, p, r3, gseed, jumps, kills)
            v = view_of(r3, gseed, jumps, kills)
            v.update(live(m, p))
            # 1 HOLD
            if os.environ.get("STNPROF"):
                parts = ["st_title", "st_panel", "st_right", "st_detail", "st_foot", "st_copyall"]
                offs = [lst.label("st_oprep")] + [lst.after_call(n, "st_odraw") for n in parts[:-1]]
                offs.append(open_r)
                pr = st.profile(offs, lambda: mode_raw(m, p, K["RRMO_HOLD"]))
                print("regulushold: %s %s open by part: %s" % (tag, name, list(zip(["geo+run"] + parts, pr))))
                p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0)
                NK.key(p, "KeyI", "I closes")
                p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
                p.wait_ticks(10)
            cyc = st.cycles_of(open_e, open_r,
                               lambda: mode_raw(m, p, K["RRMO_HOLD"]))
            p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0)
            settle(p)
            COSTS.append((tag, name, "inventory open", cyc))
            want = [t for t, *_ in RS.inv_panel(v, form)]
            got = st.panel()
            check(got == want, "%s %s: the panel %r, rrship %r" % (tag, name, got, want))
            t, _ = RS.inv_title(v, 0, form)
            check(st.title() == t, "%s %s: the title %r, rrship %r" % (tag, name, st.title(), t))
            mask = RS.CLASSES[cls]['mask']
            cur = RS.inv_first(mask)
            check(st.detail() == RS.inv_detail(v, cur, form), "%s %s: the detail %r, rrship %r"
                  % (tag, name, st.detail(), RS.inv_detail(v, cur, form)))
            shot(m, tag, "%s-1-inventory" % name)
            # 2 a cursor move: its cost, the detail, no transient pixel
            cyc = st.cycles_of(key_e, key_r, lambda: m.key("ArrowRight"))
            COSTS.append((tag, name, "cursor move", cyc))
            cur = RS.inv_step(mask, cur, 'right')
            settle(p)
            check(st.detail() == RS.inv_detail(v, cur, form), "%s %s: after Right the detail "
                  "%r, rrship %r" % (tag, name, st.detail(), RS.inv_detail(v, cur, form)))
            m.pause()
            m.key("ArrowDown")
            fl = m.flicker(frames=40)
            m.run()
            cur = RS.inv_step(mask, cur, 'down')
            check(fl["settled"] and fl["worst_transient"] == 0,
                  "%s %s: a cursor move's flicker: settled %s, worst transient %d px"
                  % (tag, name, fl["settled"], fl["worst_transient"]))
            settle(p)
            shot(m, tag, "%s-2-cursor" % name)
            # 3 eject the cursor's stack (find a plain one: walk to cell 0's)
            ci = [i for i in range(32) if mask >> i & 1 and h[i][0] and
                  not RS.eject_needs_second(h[i][0])][0]
            for _ in range(4):
                NK.key(p, "ArrowUp", "up")
                NK.key(p, "ArrowLeft", "left")
            cur = RS.inv_first(mask)
            while cur != ci:
                nxt = RS.inv_step(mask, cur, 'right')
                key = "ArrowRight"
                if nxt == cur:
                    nxt = RS.inv_step(mask, cur, 'down')
                    key = "ArrowDown"
                    while RS.inv_step(mask, nxt, 'left') != nxt:
                        nxt = RS.inv_step(mask, nxt, 'left')
                    NK.key(p, key, "down")
                    for _ in range(8):
                        NK.key(p, "ArrowLeft", "left")
                else:
                    NK.key(p, key, "right")
                cur = nxt
            NK.key(p, "KeyE", "E")
            settle(p)
            check(st.detail() == RS.inv_eject_ask(v, ci, False, form),
                  "%s %s: E asked %r" % (tag, name, st.detail()))
            shot(m, tag, "%s-3-eject-ask" % name)
            NK.key(p, "KeyY", "Y")
            settle(p)
            stb = p.block()["segs"]["STATE"] << 4
            got3 = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
            node = m.read(stb + K["RRST_RUN"] + 6, 1)[0]
            exp3, pod, _why = RS.eject_request(r3, ci, node)
            sc = p.block()["segs"]["SCENE"] << 4
            gpod = m.read(sc + K["RRSL"] + K["RRSL_POD"], 1)[0]
            check(got3[72:136] == exp3[72:136] and got3[140:204] == exp3[140:204] and gpod == pod,
                  "%s %s: the eject's request: hold %s, loot %s, RRSL_POD %d (rrship %d)"
                  % (tag, name, got3[72:136] == exp3[72:136], got3[140:204] == exp3[140:204],
                     gpod, pod))
            cyc = st.close_cycles(lambda: m.key("KeyI"))
            COSTS.append((tag, name, "close (I)", cyc))
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after I", 20.0)
            p.wait_ticks(20)
            shot(m, tag, "%s-3b-closed" % name)
            # 4 STATION
            poke(m, p, r3, gseed, jumps, kills)
            cyc = st.cycles_of(open_e, open_r,
                               lambda: mode_raw(m, p, K["RRMO_STATION"]))
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "STATION", 20.0)
            settle(p)
            COSTS.append((tag, name, "station open", cyc))
            # THE STATION'S RECORD (19.18): the game's own system record and
            # the link's RRSL_STN and RRSL_SVC, made again by rrship
            stb = p.block()["segs"]["STATE"] << 4
            sc = p.block()["segs"]["SCENE"] << 4
            sysb = bytes(m.read(stb + K["RRST_SYS"], 512))
            run = bytes(m.read(stb + K["RRST_RUN"], K["RRRN_SIZE"]))
            spoi = m.read(sc + K["RRSL"] + K["RRSL_STN"], 1)[0]
            lsvc = m.read(sc + K["RRSL"] + K["RRSL_SVC"], 1)[0]
            stn = RS.with_link(RS.sys_station(sysb, spoi, run[6], run[K["RRRN_GAL"] + 1],
                                              run=run), lsvc)       # (28.14: HERE's trade)
            stns = bytes(m.read(stb + K["RRST_RUN"] + K["RRRN_STNS"], RS.STNREC_BYTES))
            inrun = m.read(stb + K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0] & K["RRSNF_RUN"]
            stn = RS.with_sold(stn, RS.fsold_get(stns, run[6], stn['poi']) if inrun else 0)   # (19.18.10)
            sel = RS.M_SELL
            want = [t for t, *_ in RS.stn_panel(v, stn, sel, form)]
            check(st.panel() == want, "%s %s: the station's menu %r, rrship %r"
                  % (tag, name, st.panel(), want))
            check(st.title() == RS.stn_title(v, stn, form), "%s %s: the station's title %r, rrship %r"
                  % (tag, name, st.title(), RS.stn_title(v, stn, form)))
            check(st.detail() == RS.stn_detail(v, stn, sel, None, form),
                  "%s %s: SELL's line %r" % (tag, name, st.detail()))
            NK.key(p, "ArrowUp", "BUY")
            settle(p)
            check(st.detail() == RS.stn_detail(v, stn, RS.M_BUY, None, form),
                  "%s %s: BUY's reason %r" % (tag, name, st.detail()))
            NK.key(p, "ArrowDown", "SELL")
            NK.key(p, "ArrowDown", "REPAIR")
            settle(p)
            want = [t for t, *_ in RS.stn_panel(v, stn, RS.M_REPAIR, form)]
            check(st.panel() == want and st.detail() == RS.stn_detail(v, stn, RS.M_REPAIR, None, form),
                  "%s %s: REPAIR's price and NEW: %r %r" % (tag, name, st.panel()[8:12], st.detail()))
            shot(m, tag, "%s-4-station-repair" % name)
            NK.key(p, "Enter", "REPAIR")
            settle(p)
            w2 = RS.stn_take(v, stn, RS.M_REPAIR)
            cr, hl, sh2 = w2['credits'], w2['ship']['hull'], w2['ship']
            g = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
            gs = RS.ship_unpack(g[26:26 + RS.SHIP_SIZE])
            gcr = struct.unpack_from('<I', g, 66)[0]
            check(gcr == cr and gs['hull'] == hl and gs['hdmg'] == sh2['hdmg'] and gs['brk'] == sh2['brk'],
                  "%s %s: REPAIR: credits %d hull %d hdmg %X brk %d; rrship %d %d %X %d"
                  % (tag, name, gcr, gs['hull'], gs['hdmg'], gs['brk'], cr, hl, sh2['hdmg'], sh2['brk']))
            v2 = RS.run_view(g)
            v2['gseed'], v2['jumps'], v2['kills'] = gseed, jumps, kills
            W = RS.body_w(form)

            def rows():
                raw = st.bss("st_cpg", 2 * W * RS.BODY_ROWS[form])
                return [raw[2 * W * r:2 * W * r + W].decode("latin-1") for r in range(RS.BODY_ROWS[form])]

            def mkey(code, what):       # a key's cost (st_key's entry to its return)
                COSTS.append((tag, name, what, st.cycles_of(key_e, key_r, lambda: m.key(code))))
                settle(p)

            for k_, key_ in ((RS.M_REARM, "REARM"), (RS.M_REFUEL, "REFUEL")):
                mkey("ArrowDown", "station menu cursor")   # REARM, REFUEL: the panel,
                                                           # the price, Enter's purchases
                want = [t for t, *_ in RS.stn_panel(v2, stn, k_, form)]
                check(st.panel() == want and st.detail() == RS.stn_detail(v2, stn, k_, None, form),
                      "%s %s: %s's panel and line: %r %r" % (tag, name, key_, st.panel()[8:15], st.detail()))
                if k_ == RS.M_REFUEL and RS.stn_entry(v2, stn, k_)[0]:
                    # REFUEL's PAGE (19.18.10): its open, a step, the buy
                    mkey("Enter", "REFUEL's page open")
                    ja, sa = RS.refuel_fill(v2, stn)
                    mkey("ArrowDown", "REFUEL's page, a tank")
                    mkey("ArrowLeft", "REFUEL's page, a step")
                    cu, ja, sa = RS.refuel_key(v2, stn, 1, ja, sa, 'l')
                    rr = rows()
                    want = [t for t, _ in RS.refuel_page(v2, stn, form, 1, ja, sa)]
                    check(rr == want and st.detail() == RS.refuel_detail(v2, stn, form, 1, ja, sa),
                          "%s %s: REFUEL's page %r %r, rrship %r" % (tag, name, rr[:7], st.detail(), want[:7]))
                    shot(m, tag, "%s-4-station-refuel-page" % name)
                    mkey("Enter", "REFUEL (a purchase)")
                    w2 = RS.refuel_take(v2, stn, ja, sa)[0]
                    NK.key(p, "Escape", "the menu")
                    settle(p)
                elif RS.stn_entry(v2, stn, k_)[0]:
                    q = None            # (19.18.15) REARM's QUANTITY: LEFT a step
                    if k_ == RS.M_REARM:            # down from ALL, on the glass
                        mx = RS.rearm_max(v2, stn)
                        mkey("ArrowLeft", "REARM's quantity")
                        q = RS.qty_key(None, 'l', mx, RS.rearm_step(mx))
                        check(st.detail() == RS.stn_detail(v2, stn, k_, None, form, q),
                              "%s %s: REARM %d of %d: %r, rrship %r" % (
                                  tag, name, q, mx, st.detail(), RS.stn_detail(v2, stn, k_, None, form, q)))
                        shot(m, tag, "%s-4q-station-rearm-qty" % name)
                    mkey("Enter", "%s (a purchase)" % key_)
                    w2 = RS.stn_take(v2, stn, k_, None, q)
                else:
                    NK.key(p, "Enter", key_)
                    settle(p)
                    w2 = RS.stn_take(v2, stn, k_)
                g = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
                gs = RS.ship_unpack(g[26:26 + RS.SHIP_SIZE])
                gv = (struct.unpack_from('<I', g, 66)[0], gs['ammo'], gs['rsv'], gs['flares'], gs['jfuel'],
                      gs['sfuel'])
                ws = w2['ship']
                wv = (w2['credits'], ws['ammo'], ws['rsv'], ws['flares'], ws['jfuel'], ws['sfuel'])
                check(gv == wv, "%s %s: %s: %r, rrship %r" % (tag, name, key_, gv, wv))
                shot(m, tag, "%s-4-station-%s" % (name, key_.lower()))
                v2 = RS.run_view(g)
                v2['gseed'], v2['jumps'], v2['kills'] = gseed, jumps, kills
            for _ in range(3):
                NK.key(p, "ArrowUp", "back to SELL")
            sell_live = RS.stn_entry(v2, stn, RS.M_SELL)[0]
            NK.key(p, "Enter", "SELL: the cells")
            settle(p)
            if sell_live:
                c0 = RS.inv_first(mask)
                check(st.detail() == RS.stn_detail(v2, stn, RS.M_SELL, c0, form),
                      "%s %s: SELL on a stack %r, rrship %r" % (tag, name, st.detail(),
                                                                RS.stn_detail(v2, stn, RS.M_SELL, c0, form)))
                shot(m, tag, "%s-5-station-sell" % name)
                # (Moved by the keymap, REGULUS-SPEC 19.12.2: Enter on SELL's
                # grid opens the item's POPUP and sells nothing; with it up a
                # second Enter sells. A stack with nothing to show - no
                # popup, rrship.inv_popup None - sells on the first.)
                if RS.inv_popup(v2, form, 0, c0, st=stn) is not None:
                    NK.key(p, "Enter", "SELL's grid: the popup")
                    settle(p)
                    g = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
                    check(st.bss("st_popu", 1)[0] != 0
                          and struct.unpack_from('<I', g, 66)[0] == v2['credits'],
                          "%s %s: SELL's first Enter: the popup %d, credits %d (want it up, "
                          "%d: nothing sold)" % (tag, name, st.bss("st_popu", 1)[0],
                                                 struct.unpack_from('<I', g, 66)[0], v2['credits']))
                    shot(m, tag, "%s-5p-station-sell-popup" % name)
                    # (19.18.15) the QUANTITY: it starts at the whole stack;
                    # LEFT once with the popup up - one fewer (one if that is
                    # all), the popup up
                    NK.key(p, "ArrowLeft", "SELL's quantity")
                    settle(p)
                    sq = RS.qty_key(None, 'l', v2['hold'][c0][1])
                    check(st.bss("st_popu", 1)[0] != 0
                          and st.detail() == RS.stn_detail(v2, stn, RS.M_SELL, c0, form, sq),
                          "%s %s: SELL %d: the popup %d, %r, rrship %r" % (
                              tag, name, sq, st.bss("st_popu", 1)[0], st.detail(),
                              RS.stn_detail(v2, stn, RS.M_SELL, c0, form, sq)))
                    shot(m, tag, "%s-5q-station-sell-qty" % name)
                else:
                    sq = None           # (no popup: the first Enter sells the stack)
                NK.key(p, "Enter", "sell it")
                settle(p)
                check(st.bss("st_popu", 1)[0] == 0, "%s %s: SELL left the popup up" % (tag, name))
                # (19.18.15: the quantity starts at the stack and LEFT made
                # it sq; the cell keeps the rest.)
                cr2, h2, ok = RS.sell(v2['credits'], v2['hold'], c0, stn, v2.get('arm'), sq)
                g = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
                check(struct.unpack_from('<I', g, 66)[0] == cr2
                      and (not ok or tuple(g[72 + 2 * c0:74 + 2 * c0]) == tuple(h2[c0])),
                      "%s %s: SELL: credits %d, rrship %d" % (tag, name, struct.unpack_from('<I', g, 66)[0],
                                                             cr2))
                stn = traded(m, stb, stn, v2['hold'][c0], h2[c0] if ok else v2['hold'][c0], tag, name)
                NK.key(p, "Escape", "the menu")
            # OUTFIT AND BUY (19.18.5, 19.18.7): the pages, a cursor, a take
            g = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
            v2 = RS.run_view(g)
            v2['gseed'], v2['jumps'], v2['kills'] = gseed, jumps, kills
            for _ in range(4):
                NK.key(p, "ArrowDown", "to OUTFIT")
            settle(p)
            if RS.stn_entry(v2, stn, RS.M_OUTFIT)[0]:
                mkey("Enter", "OUTFIT open")
                want = [t for t, _ in RS.outfit_page(v2, stn, form, 0, None)]
                check(rows() == want, "%s %s: OUTFIT's page %r, rrship %r" % (tag, name, rows(), want))
                shot(m, tag, "%s-6-station-outfit" % name)
                mkey("ArrowDown", "OUTFIT slot move")
                want = [t for t, _ in RS.outfit_page(v2, stn, form, 1, None)]
                check(rows() == want, "%s %s: OUTFIT's ALT %r, rrship %r" % (tag, name, rows(), want))
                NK.key(p, "ArrowUp", "GUN")
                settle(p)
                sl = RS.SL_GUN
                nsel = sum(1 for r_ in RS.outfit_rows(v2, stn, sl) if r_[0] in RS.O_PICK)
                if nsel:
                    mkey("Enter", "OUTFIT form")
                    fc = 0
                    if nsel > 1:
                        mkey("ArrowDown", "OUTFIT form cursor")
                        fc = 1
                    want = [t for t, _ in RS.outfit_page(v2, stn, form, 0, fc)]
                    check(rows() == want and st.detail() == RS.outfit_detail(v2, stn, form, 0, fc),
                          "%s %s: OUTFIT's form %r %r" % (tag, name, rows(), st.detail()))
                    shot(m, tag, "%s-7-station-outfit-form" % name)
                    row = RS.outfit_sel(v2, stn, sl, fc)
                    if RS.outfit_entry(v2, stn, sl, row)[0]:
                        mkey("Enter", "OUTFIT take (a purchase)")
                        w2 = RS.outfit_take(v2, stn, sl, row)
                        gv = RS.run_view(bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED)))
                        check((gv['credits'], gv['ship']['parts'], gv['ship']['upg'], gv['hold'])
                              == (w2['credits'], w2['ship']['parts'], w2['ship']['upg'], w2['hold']),
                              "%s %s: OUTFIT's take: %r, rrship %r" % (tag, name, gv['ship']['upg'],
                                                                     w2['ship']['upg']))
                        shot(m, tag, "%s-8-station-outfit-taken" % name)
                    NK.key(p, "Escape", "OUTFIT's slots")
                NK.key(p, "Escape", "the menu")
                settle(p)
            for _ in range(5):
                NK.key(p, "ArrowUp", "to BUY")
            settle(p)
            g = bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED))
            v2 = RS.run_view(g)
            v2['gseed'], v2['jumps'], v2['kills'] = gseed, jumps, kills
            if RS.stn_entry(v2, stn, RS.M_BUY)[0]:
                mkey("Enter", "market open")
                want = [t for t, _ in RS.market_page(v2, stn, form, 0)]
                check(rows() == want, "%s %s: the market %r, rrship %r" % (tag, name, rows(), want))
                shot(m, tag, "%s-9-station-market" % name)
                cur = 0
                if len(stn['stock']) > 1:
                    mkey("ArrowDown", "market cursor")
                    cur = 1
                bq = 1
                if RS.market_entry(v2, stn, cur)[0]:
                    # (19.18.15) BUY's QUANTITY: RIGHT twice on the row
                    for _ in range(2):
                        mkey("ArrowRight", "BUY's quantity")
                        bq = RS.qty_key(bq, 'r', RS.market_max(v2, stn, cur))
                    check(st.detail() == RS.market_detail(v2, stn, form, cur, bq),
                          "%s %s: BUY %d: %r, rrship %r" % (tag, name, bq, st.detail(),
                                                            RS.market_detail(v2, stn, form, cur, bq)))
                    shot(m, tag, "%s-9q-station-market-qty" % name)
                    mkey("Enter", "a buy (a purchase)")
                bit = stn['stock'][cur]
                bn = RS.qty_clamp(bq, RS.market_max(v2, stn, cur)) if RS.market_entry(v2, stn, cur)[0] else 0
                w2 = RS.market_take(v2, stn, cur, bq)
                gv = RS.run_view(bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED)))
                check((gv['credits'], gv['hold']) == (w2['credits'], w2['hold']),
                      "%s %s: a buy: %r, rrship %r" % (tag, name, gv['credits'], w2['credits']))
                stn = traded(m, stb, stn, (bit, 0), (bit, bn), tag, name)
                cur = max(0, min(cur, len(stn['stock']) - 1))
                # (REGULUS-SPEC 28.14, 28.7) THE ROLES: the cursor on the
                # first trade good listed whose role is not the default
                # TRADES - the list scrolled to it, its price by the role,
                # the panel's MADE HERE / FROM NEARBY / WANTED line
                tr = stn.get('trade') or {}
                g2r = [k for k, it in enumerate(stn['stock']) if it in tr]
                mc = cur                # (the market's cursor, for the warning below)
                if g2r:
                    v3 = RS.run_view(bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED)))
                    v3['gseed'], v3['jumps'], v3['kills'] = gseed, jumps, kills
                    gk = next((k for k in g2r if k >= cur and tr[stn['stock'][k]]['role'] != RS.R_T),
                              g2r[-1])
                    gk = max(gk, cur)
                    for _ in range(gk - cur):
                        mkey("ArrowDown", "market cursor to a good with a role")
                    want = [t for t, _ in RS.market_page(v3, stn, form, gk)]
                    check(rows() == want, "%s %s: the market at %s %r, rrship %r"
                          % (tag, name, RS.ITEMS[stn['stock'][gk]]['name'], rows(), want))
                    G2SEEN.append((tag, name, [RS.ITEMS[stn['stock'][k]]['name'] for k in g2r],
                                   [RS.ROLE_WORDS[tr[stn['stock'][k]]['role']] for k in g2r]))
                    shot(m, tag, "%s-9g-station-market-goods" % name)
                    mc = gk
                # (19.18.7, the owner 2026-12-13) THE WARNING: the cursor on
                # a weapon or utility no slot of this ship takes - the line
                # WILL NOT FIT THIS SHIP (rrship.fits_ship), still live
                v4 = RS.run_view(bytes(m.read(stb + K["RRST_RUN3"], RS.RUN_SAVED)))
                v4['gseed'], v4['jumps'], v4['kills'] = gseed, jumps, kills
                nf = [k for k in range(len(stn['stock'])) if RS.market_entry(v4, stn, k)[1] == RS.MKT_NOFIT]
                if nf:
                    wk = min(nf, key=lambda k: abs(k - mc))
                    for _ in range(max(0, wk - mc)):
                        NK.key(p, "ArrowDown", "market cursor to a weapon that will not fit")
                    for _ in range(max(0, mc - wk)):
                        NK.key(p, "ArrowUp", "market cursor to a weapon that will not fit")
                    settle(p)
                    want = RS.market_detail(v4, stn, form, wk)
                    check(st.detail() == want and RS.MKT_NOFIT in want,
                          "%s %s: the market's warning on %s: %r, rrship %r"
                          % (tag, name, RS.ITEMS[stn['stock'][wk]]['name'], st.detail(), want))
                    NOFIT.append((tag, name, RS.ITEMS[stn['stock'][wk]]['name']))
                    shot(m, tag, "%s-9w-station-market-nofit" % name)
                NK.key(p, "Escape", "the menu")
            NK.key(p, "Escape", "LEAVE")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
            p.wait_ticks(20)
        page_check(m, p, st, lst, tag)
        # THE VIEW ON EVERY PAGE after the inventory's close, twice (19.14.3;
        # a Skirmish's packets carry NAV's extension - the run's case, none,
        # is regulus-arrival's)
        p.wait_ticks(20)
        for k in range(2):
            view_close(m, p, tag, check, "the inventory's close %d" % (k + 1),
                       lambda: mode_raw(m, p, K["RRMO_HOLD"]), lambda: m.key("KeyI"),
                       lambda: p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0),
                       lambda: p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0))


# THE VIEW AFTER A CLOSE (REGULUS-SPEC 19.14.3): the card's view rectangle on
# EVERY page, as card units (a byte; mode 0Dh's four planes' bytes at one
# offset as one unit) - rrpanel's view, the card pages regulusckart reads
VIEWCARD = {"cga": ("cga", 4, (0xB8000,)), "herc": ("herc", 8, (0xB0000, 0xB8000)),
            "vga": ("p16", 8, (0, 32000))}


def view_units(m, tag):
    """[page] -> the view's units, row by row (the machine paused round it)"""
    import rrpanel as RP
    ad, ppb, pages = VIEWCARD[tag]
    A = RP.ADAPTERS[ad]
    vx, vy, vw, vh = A["view"]
    b0, b1 = vx // ppb, (vx + vw) // ppb
    m.pause()
    out = []
    try:
        for pg in pages:
            if ad == "p16":
                pl = m.planes(pg, 8000)
                out.append([(pl[0][o], pl[1][o], pl[2][o], pl[3][o])
                            for y in range(vy, vy + vh) for o in range(y * 40 + b0, y * 40 + b1)])
                continue
            bsh = 2 if ad == "herc" else 1
            raw = bytes(m.read(pg, 0x8000 if ad == "herc" else 0x4000))
            out.append([raw[(y & ((1 << bsh) - 1)) * 0x2000 + (y >> bsh) * A["stride"] + b]
                        for y in range(vy, vy + vh) for b in range(b0, b1)])
    finally:
        m.run()
    return out


class ViewWatch(object):
    """NOTHING AN STN SCREEN DREW SURVIVES ITS CLOSE, on any page (19.14.3):
    `pre` the view's units on every page before the open (the flight), `up`
    while the screen is up, `closed` a few frames after the close and again
    later - (1) of the units the screen changed on a page (up != pre), at
    most 1 in 20 may still hold the screen's value (a fresh flight frame
    matches the screen only by chance: a star, the dust), and (2) on a card
    of two pages the two views agree but for the motion between two frames
    (a page that kept the screen, or a screen from an EARLIER opening that
    the visible-page choice left on the page out of sight, disagrees by
    hundreds of units). The link's RRSLH_VIEW is R3D's to clear: 0 after."""
    def __init__(self, m, p, tag):
        self.m, self.p, self.tag = m, p, tag
        self.pre = view_units(m, tag)
        self.during = None

    def up(self):
        self.during = view_units(self.m, self.tag)


    def closed(self, what, chk, ticks=(6, 30)):
        m, p = self.m, self.p
        for n in ticks:
            p.wait_ticks(n)
            now = view_units(m, self.tag)
            sc = p.block()["segs"]["SCENE"] << 4
            hold = m.read(sc + K["RRSL"] + K["RRSL_HOLD"], 1)[0]
            fl = m.read(sc + K["RRSC_FLAGS"], 1)[0]
            chk(not hold & 0x80, "%s: %s: RRSLH_VIEW still set %d ticks after the close (no "
                "frame made the view afresh)" % (self.tag, what, n))
            for k in range(len(now)):
                ch = [i for i, (a, b) in enumerate(zip(self.pre[k], self.during[k])) if a != b]
                st = sum(1 for i in ch if now[k][i] == self.during[k][i])
                chk(st <= max(32, len(ch) // 20),
                    "%s: %s: page %d %d ticks after the close still holds %d of the %d view "
                    "units the screen drew" % (self.tag, what, k, n, st, len(ch)))
            if len(now) == 2:
                dif = sum(1 for a, b in zip(now[0], now[1]) if a != b)
                print("regulushold: %s %s +%d ticks: pages differ in %d of %d view units "
                      "(the packet's flags %02X)" % (self.tag, what, n, dif, len(now[0]), fl))
                chk(dif <= VIEW_PGDIFF, "%s: %s: %d ticks after the close the two pages' views "
                    "differ in %d units (a page kept a screen)" % (self.tag, what, n, dif))
        self.pre = view_units(m, self.tag)


VIEW_PGDIFF = 400


def view_close(m, p, tag, chk, what, opener, closer, wait_open, wait_closed):
    """An STN screen opened over the flight and closed, the view checked on
    every page after (ViewWatch)"""
    vw = ViewWatch(m, p, tag)
    opener()
    wait_open()
    p.wait_ticks(4)
    vw.up()
    closer()
    wait_closed()
    vw.closed(what, chk)


def page_check(m, p, st, lst, tag):
    """THE PAGE STN DRAWS IS THE ONE ON THE GLASS, every open (REGULUS-SPEC
    19.14.1): I pressed again at once after each close (the reopen lands in
    the flight's restore, its last flip perhaps not latched - the owner's
    report), the class alternating so that what each open draws differs
    from what the page last showed. A frame after the panel is put
    (st_right's entry) the GLASS's panel must already be the open's final
    one: drawn on a page out of sight and copied at the end, it would still
    show the last open's class or the flight."""
    herc = tag.startswith("herc")
    # (MartyPC's Hercules picture starts 16 pixels into the card's line: the
    # view's x 136 is the picture's 120. Read at 136 the region ran 16
    # pixels past the panel's gutter into the grid area, whose hull - an
    # ATLAS's reaches the area's left edge, a WREN's does not - is drawn
    # after st_right: the "76 pixels" the row once allowed for)
    x0, y0, pw = (120, 16, 112) if herc else (32, 8, 64)
    sw, sh_ = (720, 350) if herc else (320, 200)
    seg = st.seg()
    hs = holds()

    def panel(buf, w1, h1):
        fx, fy = w1 / sw, h1 / sh_
        return [buf[(int(y * fy) * w1 + int(x * fx)) * 3:(int(y * fy) * w1 + int(x * fx)) * 3 + 3]
                for y in range(y0 + 8, y0 + 64) for x in range(x0, x0 + pw)]
    for rep in range(4):
        name, (cls, h, hdmg, credits, hull) = hs[rep % len(hs)]
        poke(m, p, run3(cls, h, credits, hull=hull, hdmg=hdmg, route=1), 0x2A17, 4, 7)
        m.breakpoints([{"type": "execseg", "seg": seg, "off": lst.label("st_right")}])
        mode_raw(m, p, K["RRMO_HOLD"])
        M.until(m, lambda mm: mm.stopped(), "st_right", guest=20.0)
        m.breakpoints([])
        m.advance(cycles=120000)            # (a frame and more: the glass's)
        w1, h1, mid = m.fbuf(0)
        m.run()
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0)
        p.wait_ticks(4)
        m.pause()
        _, _, end = m.fbuf(0)
        m.run()
        a, b = panel(mid, w1, h1), panel(end, w1, h1)
        bad = sum(1 for u, v in zip(a, b) if u != v)
        check(bad == 0, "%s: open %d (%s) drew out of sight: %d of the panel's pixels on the glass "
              "a frame after it was put were not yet its own" % (tag, rep + 1, name, bad))
        m.key("KeyI")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)


def run_view(tag, machine, form, lst):
    """A RUN's flight (REGULUS-SPEC 19.14.3): NEW RUN, docked, the arrival's
    pages and the station passed by Esc, LEAVE - a flight with nobody about,
    whose packets carry no NAV extension (the case R3D's NAVX-only door
    missed: the screen stayed on its page). The inventory's close timed, then
    the view on every page after I, H (the tutorial) and I again"""
    import regulusgen as RG
    SP, SH = RG._maps()
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not check(RG.new_run_here(m, p, SH, tag, docked=True), "%s: the run's NEW RUN" % tag):
            return
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        NK.key(p, "Escape", "the tutorial -> the talk")
        p.wait_ticks(4)
        NK.key(p, "Escape", "the talk -> the station")
        p.wait_ticks(4)
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(30)
        sysm = lambda: p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        hold = lambda: p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0)
        st = Stn(m, p, lst, form)
        vw = ViewWatch(m, p, tag)
        m.key("KeyI")
        hold()
        p.wait_ticks(4)
        vw.up()
        COSTS.append((tag, "run", "close (I)", st.close_cycles(lambda: m.key("KeyI"))))
        sysm()
        vw.closed("a run's inventory close", check)
        for what, key, out in (("a run's tutorial close", "KeyH", "Escape"),
                               ("a run's second inventory close", "KeyI", "KeyI")):
            view_close(m, p, tag, check, what, lambda: m.key(key), lambda: m.key(out), hold, sysm)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    lst = Lst()
    for tag, machine, form in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst)
        run_view(tag, machine, form, lst)
    for tag, name, goods, kinds in G2SEEN:
        print("regulushold: %-4s %-5s the trade goods listed %s, roles %s" % (tag, name, goods, kinds))
    check(G2SEEN, "no market listed a trade good (28.14): the row tested none")
    for tag, name, what in NOFIT:
        print("regulushold: %-4s %-5s the market warned WILL NOT FIT THIS SHIP on %s" % (tag, name, what))
    for tag, name, what, cyc in COSTS:
        print("regulushold: %-4s %-5s %-15s %9d cycles  %7.1f ms" % (tag, name, what, cyc,
                                                                      cyc * 1000.0 / HZ))
    if FAILS:
        print("regulushold: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulushold: OK")


if __name__ == "__main__":
    main()
