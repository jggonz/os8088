#!/usr/bin/env python3
"""t_regulus_mprice - THE SYSTEM MAP's SHORT-SCAN PAGES (REGULUS-SPEC
17.12.1.5 and 17.12.1.6 in docs/REGULUS-SPEC.md; the owner, 2026-12-13):
SCR's nv_mprice, nv_msvc, nv_mpkind, nv_mpgl and nv_kmap's page turn in the
ASSEMBLED rrscr.bin under unicorn's 8086 say what tools/rrnav.py's
map_prices, map_services, map_pages, map_shown, map_page_mark and map_turn
say (the row `regulus-map-prices`).

Host only, no MartyPC: t_regulus_tradeg's harness (the module's own code by
label, NAV beside it for sf_settled), every glyph caught at nv_gput and
every line at nv_tline (a `ret` here), on both layouts at their real widths
(320: CGA, EGA, VGA's small font; 720: Hercules' 8x8):

  * for galaxies 1..N, every node HERE in turn (random trade records, the
    other nodes stamped, random STANDING with every faction), every POI of
    the system: the PRICES page's lines - a market station at its level
    moved by its faction's standing, a SETTLED planet's surface market, NO
    MARKET elsewhere - cell for cell rrnav.map_prices, the field's split at
    LY_LW, a one-line answer in the label's ink; a short column (two lines
    left) the reference's first two; out of a run PRICES NOT KNOWN;
  * (17.12.1.6) THE SERVICES PAGE (nv_msvc) at every STATION of every node
    of galaxies 1..N, the run's jump fuel SOLD there random: FUEL (SUB ONLY,
    JUMP + SUB) and OFFERS two words a line, cell for cell
    rrnav.map_services, in a run and out of one;
  * (17.12.1.6) every POI's PAGES (nv_mpkind: a station three, a settled
    planet two, the rest one) and the page shown for each kept page,
    map_pages / map_shown; the NAME line's mark (nv_mpgl) map_page_mark -
    <i/n>, none with one page; Left and Right (nv_kmap's turn, nv_mscan a
    `ret`) map_turn;
  * RED ARMS, each must FAIL: the standing's `neg ax` gone (the level moved
    the wrong way), a surface market's want not a WANTS (nv_mpsf never
    set), a reference that lists NEEDED under WANTS, a reference whose mark
    never moves off 1/2; (17.12.1.6) the start station's rule gone from
    nv_msvc (27.6.1: it offers everything), a YARD's market gone (19.18.12),
    a reference blind to the jump
    fuel SOLD, a reference giving a settled planet a SERVICES page, a
    reference whose Left turns right.

    python3 tests/unit/t_regulus_mprice.py [--seeds N]
"""
import os
import random
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import t_regulus_intel as TI                                # noqa: E402
import t_regulus_tradeg as TG                               # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as M                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrship as R                                          # noqa: E402
from unicorn import UC_HOOK_CODE                            # noqa: E402
from unicorn.x86_const import UC_X86_REG_AX, UC_X86_REG_CX  # noqa: E402

K = TI.K
RUN, SYS = K["RRST_RUN"], K["RRST_SYS"]
FLAGS = K["RRST_SCEN"] + K["RRSN_FLAGS"]
NS = 8
NVC_LAB = 1                     # rrnavp.inc: the label's ink (role)
if "--seeds" in sys.argv:
    NS = int(sys.argv[sys.argv.index("--seeds") + 1])
CELLS = ("nv_ly", "nv_bn", "nv_mcho", "nv_mpg", "nv_lsplit", "nv_link2", "nv_msy")
STNS = G.run_at("run_stns")


class Page(TI.Mod):
    """SCR with nv_tline a hooked `ret`: each line its cells, split, ink"""
    def __init__(self, patch=None, navpatch=None):
        TI.Mod.__init__(self, "rrscr", patch, navpatch)
        lst = TI.os88build.at("build/rrscr.lst")
        self.B = {n: TI.equ_at(lst, n) for n in CELLS}
        mu = self.mu
        mu.mem_write((TI.MOD << 4) + self.L["nv_tline"], b"\xc3")
        a = (TI.MOD << 4) + self.L["nv_gput"]
        mu.hook_add(UC_HOOK_CODE, self._put, begin=a, end=a)
        a = (TI.MOD << 4) + self.L["nv_tline"]
        mu.hook_add(UC_HOOK_CODE, self._line, begin=a, end=a)
        self.cur, self.lines = {}, []
        ctx = struct.unpack_from("<H", self.img, K["RRH_CTX"])[0]
        self.geo = (TI.MOD << 4) + ctx + K["RRC_GEOM"] + K["RRG_SW"]

    def _put(self, uc, addr, size, ud):
        self.cur[uc.reg_read(UC_X86_REG_CX)] = chr(uc.reg_read(UC_X86_REG_AX) & 0x7F)

    def _line(self, uc, addr, size, ud):
        t = [" "] * 64
        for x, c in self.cur.items():
            t[x] = c
        self.lines.append(("".join(t).rstrip(), self.rd("nv_lsplit", 2), self.rd("nv_link2", 1)))
        self.cur = {}

    def rd(self, n, k):
        b = bytes(self.mu.mem_read((TI.MOD << 4) + self.B[n], k))
        return b[0] if k == 1 else struct.unpack("<H", b)[0]

    def wr(self, n, v, k=1):
        self.mu.mem_write((TI.MOD << 4) + self.B[n], bytes([v]) if k == 1 else struct.pack("<H", v))

    def layout(self, name, w, h):
        self.wr("nv_ly", self.L[name], 2)
        self.mu.mem_write(self.geo, struct.pack("<HH", w, h))
        ly = self.L[name]
        self.lw = struct.unpack("<H", self.mine_at(ly + 40, 2))[0]
        small = struct.unpack("<H", self.mine_at(ly + 12, 2))[0]
        mapl = struct.unpack("<H", self.mine_at(ly + 62, 2))[0]
        self.small = bool(small)
        self.cells = (w // 8 - mapl) * (2 if small else 1)

    def mine_at(self, off, n):
        return bytes(self.mu.mem_read((TI.MOD << 4) + off, n))

    def page(self, poi, bn=14, lab="nv_mprice"):
        self.wr("nv_mcho", poi)
        self.wr("nv_bn", bn, 2)
        self.wr("nv_msy", 100, 2)
        self.lines, self.cur = [], {}
        self.near(lab)
        return self.lines

    def near_at(self, off, ax):
        self.L["_at"] = off
        return self.near("_at", ax=ax)

    def kind(self, poi, pg):
        """nv_mpkind -> (the page shown, the set as a tuple of pages)"""
        self.wr("nv_mcho", poi)
        self.wr("nv_mpg", pg)
        ax, _ = self.near("nv_mpkind")
        return ax & 0xFF, tuple(k for k in range(3) if ax >> 8 & (1 << k))


def render(scr, ref):
    """the reference's lines as the glass must hold them: (text, split, ink
    of the value) - a field's word from cell 1, its value from LY_LW; a line
    alone from cell 1 in the label's ink"""
    out = []
    split = scr.lw // 2 if scr.small else scr.lw
    for w, v in ref:
        if w is None:
            out.append(((" " + v).rstrip(), 0, NVC_LAB))
        else:
            out.append((((" " + w).ljust(scr.lw) + v).rstrip(), split, None))
    return out


def same(got, want):
    if len(got) != len(want):
        return False
    for (gt, gs, gi), (wt, ws, wi) in zip(got, want):
        if gt != wt or gs != ws or (wi is not None and gi != wi):
            return False
    return True


def setup(scr, g, blk, sysbs, node, rnd):
    sysb = sysbs[node]
    sy = G.generate(G.node_context(g, node))
    sts = [i for i, p in enumerate(sy["pois"]) if p["kind"] == R.N_K_STATION][:3]
    planets = [i for i, p in enumerate(sy["pois"]) if p["kind"] == R.N_K_PLANET]
    b = bytearray(blk)
    b[6] = node
    jumps = rnd.randint(0, 600)
    struct.pack_into("<H", b, 16, jumps)
    a = G.run_at("run_trade")
    b[a:a + 64] = TG.rand_trade(rnd, node, sts + planets, jumps)
    for j in range(len(g["nodes"])):
        if j != node and rnd.random() < 0.25:
            continue
        struct.pack_into("<H", b, G.run_at("run_mkey") + 2 * j, R.market_key(sysbs[j]))
        b[G.run_at("run_mkind") + j] = R.market_kinds(sysbs[j])
        b[G.run_at("run_mnear") + j] = R.market_near(sysbs[j])
        b[G.run_at("run_mplan") + j] = R.market_plan(sysbs[j])
    st = G.run_at("run_msn") + M.O_STAND
    for f in range(6):
        b[st + f] = rnd.randint(M.REP_MIN, M.REP_MAX) & 0xFF
    run = bytes(b)
    scr.poke(RUN, run)
    scr.poke(SYS, bytes(sysb).ljust(512, b"\0"))
    scr.poke(FLAGS, [K["RRSNF_RUN"] | K["RRSNF_SYS"] | K["RRSNF_SET"]])
    return run, sysb, sy


def sweep(scr, seeds, rnd, ref=None, short=True):
    """every POI of every node of galaxies `seeds`, on both layouts ->
    (bad, counts)"""
    ref = ref or N.map_prices
    bad, cnt = [], dict(lines=0, station=0, surface=0, nomkt=0, needs=0, wants=0, nothing=0,
                        unknown=0, pois=0)
    for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
        scr.layout(name, w, h)
        for gs in seeds:
            g, blk, _ = G.new_run(gs)
            sysbs = [G.system_bytes(G.generate(G.node_context(g, i))) for i in range(len(g["nodes"]))]
            for node in range(len(g["nodes"])):
                run, sysb, sy = setup(scr, g, blk, sysbs, node, rnd)
                for i in range(len(sy["pois"])):
                    r = ref(run, sysb, i)
                    got, want = scr.page(i), render(scr, r)
                    cnt["pois"] += 1
                    cnt["lines"] += len(got)
                    kind = sysb[16 + 16 * i + 5]
                    if r[0][0] is None:
                        cnt["nomkt"] += 1
                    elif kind == N.K_STATION:
                        cnt["station"] += 1
                    else:
                        cnt["surface"] += 1
                    cnt["needs"] += any(x[0] == "NEEDS" for x in r)
                    cnt["wants"] += any(x[0] == "WANTS" and x[1] != "NOTHING" for x in r)
                    cnt["nothing"] += any(x[1] == "NOTHING" for x in r)
                    if not same(got, want):
                        bad.append("%d wide, galaxy %d node %d POI %d: %r, rrnav %r"
                                   % (w, gs, node, i, got, want))
                        return bad, cnt
                    if short and r[0][0] is not None and len(r) > 2:
                        got = scr.page(i, bn=2)
                        if not same(got, want[:2]):
                            bad.append("%d wide, galaxy %d node %d POI %d, two lines left: %r"
                                       % (w, gs, node, i, got))
                            return bad, cnt
                scr.poke(FLAGS, [K["RRSNF_SYS"] | K["RRSNF_SET"]])     # out of a run
                got = scr.page(0)
                want = render(scr, ref(None, sysb, 0))
                cnt["unknown"] += 1
                if not same(got, want):
                    bad.append("%d wide, galaxy %d node %d out of a run: %r" % (w, gs, node, got))
                    return bad, cnt
    return bad, cnt


def sold_recs(run, node, sy, rnd):
    """the RUN block with random jump-fuel lanes SOLD at the node's stations
    (19.18.10's run records) -> bytes"""
    b = bytearray(run)
    t = bytes(b[STNS:STNS + R.STNREC_BYTES])
    for i, p in enumerate(sy["pois"]):
        if p["kind"] == R.N_K_STATION and rnd.random() < 0.5:
            t = R.stnrec_put(t, node, i, sold=rnd.randint(0, 3))
    b[STNS:STNS + R.STNREC_BYTES] = t
    return bytes(b)


def svc_sweep(scr, seeds, rnd, ref=None, guest="nv_msvc"):
    """(17.12.1.6) the SERVICES page at every STATION of every node of
    galaxies `seeds`, both layouts, in a run (jump fuel sold at random) and
    out of one -> (bad, counts)"""
    ref = ref or N.map_services
    bad = []
    cnt = dict(stations=0, jump=0, sub=0, home=0, short=0, two=0, lines=0, yard=0, out=0)
    for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
        scr.layout(name, w, h)
        for gs in seeds:
            g, blk, _ = G.new_run(gs)
            sysbs = [G.system_bytes(G.generate(G.node_context(g, i))) for i in range(len(g["nodes"]))]
            for node in range(len(g["nodes"])):
                run, sysb, sy = setup(scr, g, blk, sysbs, node, rnd)
                run = sold_recs(run, node, sy, rnd)
                scr.poke(RUN, run)
                sts = [i for i, p in enumerate(sy["pois"]) if p["kind"] == R.N_K_STATION]
                for runs in (True, False):
                    if not runs:
                        scr.poke(FLAGS, [K["RRSNF_SYS"] | K["RRSNF_SET"]])
                    for i in sts:
                        r = ref(run if runs else None, sysb, i)
                        got, want = scr.page(i, lab=guest), render(scr, r)
                        cnt["stations"] += 1
                        cnt["lines"] += len(got)
                        cnt["jump" if r[0][1] == "JUMP + SUB" else "sub"] += 1
                        cnt["home"] += runs and node == g["home"] and i == sts[0]
                        cnt["two"] += len(r) > 2
                        cnt["yard"] += sy["pois"][i]["name"].startswith("YARDS")
                        cnt["out"] += not runs
                        if not same(got, want):
                            bad.append("%d wide, galaxy %d node %d station %d%s: %r, rrnav %r"
                                       % (w, gs, node, i, "" if runs else " out of a run", got, want))
                            return bad, cnt
                        if len(r) > 2:
                            got = scr.page(i, bn=2, lab=guest)
                            cnt["short"] += 1
                            if not same(got, want[:2]):
                                bad.append("%d wide, galaxy %d node %d station %d, two lines left: %r"
                                           % (w, gs, node, i, got))
                                return bad, cnt
    return bad, cnt


def pg_label(scr, proc, local):
    """a local label's offset (`.pg` of nv_kmap), off the listing"""
    L = open(TI.os88build.at("build/rrscr.lst")).read().split("\n")
    k = next(j for j, ln in enumerate(L) if re.search(r"\s%s:(\s|$)" % proc, ln))
    for j in range(k, len(L)):
        if re.search(r"\s\%s:(\s|$)" % local, L[j]):
            for jj in range(j, j + 8):
                a = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", L[jj])
                if a:
                    return int(a.group(1), 16)
    raise SystemExit("t_regulus_mprice: no %s%s" % (proc, local))


def pages_sweep(scr, turner, seeds, rnd, pref=None, tref=None, mref=None):
    """(17.12.1.6) every POI of every node of galaxies `seeds`: nv_mpkind's set
    and page shown for each kept page, the NAME line's mark (nv_mpgl), and
    Left / Right (`turner`: SCR with nv_mscan and nv_gcoff a `ret`) -> (bad,
    counts)"""
    pref, tref, mref = pref or N.map_pages, tref or N.map_turn, mref or N.map_page_mark
    bad, cnt = [], dict(pois=0, three=0, two=0, one=0, turns=0)
    nb, tb = imm("nv_nbuf"), imm("nv_tb")
    pga = pg_label(turner, "nv_kmap", ".pg")
    for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
        scr.layout(name, w, h)
        for gs in seeds:
            g, blk, _ = G.new_run(gs)
            sysbs = [G.system_bytes(G.generate(G.node_context(g, i))) for i in range(len(g["nodes"]))]
            for node in range(len(g["nodes"])):
                run, sysb, sy = setup(scr, g, blk, sysbs, node, rnd)
                turner.poke(RUN, run)
                turner.poke(SYS, bytes(sysb).ljust(512, b"\0"))
                turner.poke(FLAGS, [K["RRSNF_RUN"] | K["RRSNF_SYS"] | K["RRSNF_SET"]])
                for i in range(len(sy["pois"])):
                    want = pref(run, sysb, i)
                    cnt["pois"] += 1
                    cnt[("one", "two", "three")[len(want) - 1]] += 1
                    for pg in range(3):
                        got = scr.kind(i, pg)
                        sh = N.map_shown(pg, want)
                        if got != (sh, want):
                            bad.append("galaxy %d node %d POI %d kept page %d: nv_mpkind %r, rrnav %r"
                                       % (gs, node, i, pg, got, (sh, want)))
                            return bad, cnt
                        nm = sy["pois"][i]["name"]
                        scr.mu.mem_write((TI.MOD << 4) + nb, nm.encode() + b"\0")
                        scr.near("nv_mpgl")
                        b = bytes(scr.mu.mem_read((TI.MOD << 4) + tb, 34))
                        mk = b[:b.index(0)].decode()
                        wm = mref(nm, want.index(sh), scr.cells, len(want))
                        if mk != wm:
                            bad.append("%d wide, galaxy %d node %d POI %d page %d: the mark %r, rrnav %r"
                                       % (w, gs, node, i, pg, mk, wm))
                            return bad, cnt
                        for key, right in ((0x4D00, True), (0x4B00, False)):
                            turner.wr("nv_mcho", i)
                            turner.wr("nv_mpg", pg)
                            turner.near_at(pga, key)
                            gp = turner.rd("nv_mpg", 1)
                            wp = tref(pg, want, right) if len(want) > 1 else pg
                            cnt["turns"] += 1
                            if gp != wp:
                                bad.append("galaxy %d node %d POI %d page %d, %s: nv_mpg %d, rrnav %d"
                                           % (gs, node, i, pg, "Right" if right else "Left", gp, wp))
                                return bad, cnt
    return bad, cnt


def imm(name):
    """an address loaded as an immediate (`mov si, nv_nbuf`: BE[E77B])"""
    for ln in open(TI.os88build.at("build/rrscr.lst")):
        m = re.search(r" B[EF]\[([0-9A-F]{4})\]\s.*mov [sd]i, %s\s*$" % re.escape(name), ln)
        if m:
            return int(m.group(1)[2:] + m.group(1)[:2], 16)
    raise SystemExit("t_regulus_mprice: no `mov si, %s`" % name)


def main():
    rnd = random.Random(0x17C5)
    scr = Page()
    seeds = list(range(1, NS + 1))
    bad, cnt = sweep(scr, seeds, rnd)
    check(not bad and cnt["station"] > 50 and cnt["surface"] > 5 and cnt["nomkt"] > 50
          and cnt["needs"] > 5 and cnt["wants"] > 5 and cnt["nothing"] > 0,
          "the PRICES page (nv_mprice) on both layouts equals rrnav.map_prices, cell for cell, "
          "at every POI of galaxies 1-%d: %r" % (NS, cnt), "REGULUS-SPEC 17.12.1.5: " + "; ".join(bad[:1]))
    tu = Page(patch=[("nv_mscan", 0, b"\xc3"), ("nv_gcoff", 0, b"\xc3")])
    sb, sc = svc_sweep(scr, seeds, rnd)
    check(not sb and sc["home"] > 0 and sc["jump"] > 20 and sc["sub"] > 20 and sc["two"] > 20
          and sc["short"] > 0 and sc["out"] > 0,
          "(17.12.1.6) the SERVICES page (nv_msvc) at every station on both layouts, in a run and "
          "out of one, equals rrnav.map_services cell for cell: %r" % sc,
          "REGULUS-SPEC 17.12.1.6: " + "; ".join(sb[:1]))
    pb, pc = pages_sweep(scr, tu, seeds[:4], rnd)
    check(not pb and pc["three"] > 20 and pc["two"] > 3 and pc["one"] > 50,
          "(17.12.1.6) every POI's pages and the page shown (nv_mpkind), the NAME line's mark "
          "(nv_mpgl) and Left / Right (nv_kmap's turn) equal rrnav map_pages, map_shown, "
          "map_page_mark, map_turn: %r" % pc, "REGULUS-SPEC 17.12.1.6: " + "; ".join(pb[:1]))
    # RED ARMS
    img = scr.img
    a = scr.L["nv_mprice"]
    k = img.find(bytes([0x98, 0xF7, 0xD8]), a, a + 160)        # cbw / neg ax
    if check(k > 0, "nv_mprice's `cbw / neg ax` is where the red arm looks", "the arm would patch nothing"):
        red = Page(patch=[("nv_mprice", k + 1 - a, b"\x90\x90")])
        rb, _ = sweep(red, seeds[:2], random.Random(3), short=False)
        check(rb, "RED ARM: the standing moving the level the wrong way FAILS",
              "a check that passes with its rule broken tests nothing")
    pat = bytes([0xC6, 0x06]) + struct.pack("<H", TI.equ_at(TI.os88build.at("build/rrscr.lst"),
                                                            "nv_mpsf")) + bytes([0x80])
    k = img.find(pat, a, a + 200)                               # mov byte [nv_mpsf], 80h
    if check(k > 0, "nv_mprice's `mov byte [nv_mpsf], 80h` is where the red arm looks",
             "the arm would patch nothing"):
        red = Page(patch=[("nv_mprice", k + 4 - a, b"\x00")])
        rb, _ = sweep(red, seeds[:3], random.Random(3), short=False)
        check(rb, "RED ARM: a surface market's want not a WANTS FAILS",
              "a check that passes with its rule broken tests nothing")

    def swapped(run, sysb, i):                                  # NEEDED listed as WANTS
        return [("WANTS" if w == "NEEDS" else w, v) for w, v in N.map_prices(run, sysb, i)]
    rb, _ = sweep(scr, seeds[:3], random.Random(3), ref=swapped, short=False)
    check(rb, "RED ARM: a reference listing NEEDED under WANTS FAILS",
          "a check that passes with its rule broken tests nothing")
    mb, _ = pages_sweep(scr, tu, seeds[:2], random.Random(3),
                        mref=lambda nm, pg, c, n=2: N.map_page_mark(nm, 0, c, n))
    check(mb, "RED ARM: a reference whose page mark never leaves 1/n FAILS",
          "a check that passes with its rule broken tests nothing")
    # (17.12.1.6) the SERVICES page's red arms
    a = scr.L["nv_msvc"]
    k = img.find(bytes([0x80, 0xFA, 0x03]), a, a + 120)        # cmp dl, 3
    if check(k > 0, "nv_msvc's `cmp dl, 3` (the start station) is where the red arm looks",
             "the arm would patch nothing"):
        red = Page(patch=[("nv_msvc", k + 2 - a, b"\x04")])
        rb, _ = svc_sweep(red, seeds[:4], random.Random(3))
        check(rb, "RED ARM: the start station's rule (27.6.1: it offers everything) gone FAILS",
              "a check that passes with its rule broken tests nothing")

    k = img.find(bytes([0x80, 0xE3, 0xFF & ~K["RRSS_MARKET"]]), a, a + 160)  # and bl, ~MARKET
    if check(k > 0, "nv_msvc's `and bl, ~RRSS_MARKET` (a YARD) is where the red arm looks",
             "the arm would patch nothing"):
        red = Page(patch=[("nv_msvc", k + 2 - a, b"\xff")])
        rb, _ = svc_sweep(red, seeds, random.Random(3))
        check(rb, "RED ARM: a YARD's market (19.18.12) not offered FAILS",
              "a check that passes with its rule broken tests nothing")

    def blind(run, sysb, i):                             # the lanes SOLD not read
        if run is not None:
            run = bytes(run[:STNS]) + bytes(R.STNREC_BYTES) + bytes(run[STNS + R.STNREC_BYTES:])
        return N.map_services(run, sysb, i)
    rb, _ = svc_sweep(scr, seeds[:3], random.Random(3), ref=blind)
    check(rb, "RED ARM: a reference blind to the jump fuel SOLD FAILS",
          "a check that passes with its rule broken tests nothing")

    def svcplanet(run, sysb, i):                                # a settled planet's services
        p = N.map_pages(run, sysb, i)
        return (0, 1, 2) if p == (0, 2) else p
    rb, _ = pages_sweep(scr, tu, seeds[:3], random.Random(3), pref=svcplanet)
    check(rb, "RED ARM: a reference giving a settled planet a SERVICES page FAILS",
          "a check that passes with its rule broken tests nothing")
    rb, _ = pages_sweep(scr, tu, seeds[:2], random.Random(3),
                        tref=lambda pg, pages, right: N.map_turn(pg, pages, True))
    check(rb, "RED ARM: a reference whose Left turns right FAILS",
          "a check that passes with its rule broken tests nothing")
    done("t_regulus_mprice")


if __name__ == "__main__":
    main()
