#!/usr/bin/env python3
"""t_regulus_mprice - THE SYSTEM MAP's PRICES PAGE (REGULUS-SPEC 17.12.1.5 in
docs/REGULUS-SPEC.md; the owner, 2026-12-13): SCR's nv_mprice and nv_mpgl
in the ASSEMBLED rrscr.bin under unicorn's 8086 say what tools/rrnav.py's
map_prices and map_page_mark say (the row `regulus-map-prices`).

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
  * the NAME line's page mark (nv_mpgl) map_page_mark on both pages;
  * RED ARMS, each must FAIL: the standing's `neg ax` gone (the level moved
    the wrong way), a surface market's want not a WANTS (nv_mpsf never
    set), a reference that lists NEEDED under WANTS, a reference whose mark
    never moves off 1/2.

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

    def page(self, poi, bn=14):
        self.wr("nv_mcho", poi)
        self.wr("nv_bn", bn, 2)
        self.wr("nv_msy", 100, 2)
        self.lines, self.cur = [], {}
        self.near("nv_mprice")
        return self.lines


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


def imm(name):
    """an address loaded as an immediate (`mov si, nv_nbuf`: BE[E77B])"""
    for ln in open(TI.os88build.at("build/rrscr.lst")):
        m = re.search(r" B[EF]\[([0-9A-F]{4})\]\s.*mov [sd]i, %s\s*$" % re.escape(name), ln)
        if m:
            return int(m.group(1)[2:] + m.group(1)[:2], 16)
    raise SystemExit("t_regulus_mprice: no `mov si, %s`" % name)


def marks(scr, ref=None):
    ref = ref or N.map_page_mark
    bad = []
    nb, tb = imm("nv_nbuf"), imm("nv_tb")
    for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
        scr.layout(name, w, h)
        for nm in ("KIKELYR", "ICEFALL", "A", "LONGSHOT"):
            for pg in (0, 1):
                scr.mu.mem_write((TI.MOD << 4) + nb, nm.encode() + b"\0")
                scr.wr("nv_mpg", pg)
                scr.near("nv_mpgl")
                b = bytes(scr.mu.mem_read((TI.MOD << 4) + tb, 34))
                got = b[:b.index(0)].decode()
                want = ref(nm, pg, scr.cells)
                if got != want or len(want) != scr.cells - 1:
                    bad.append("%d wide, %s page %d: %r, rrnav %r" % (w, nm, pg, got, want))
    return bad


def main():
    rnd = random.Random(0x17C5)
    scr = Page()
    seeds = list(range(1, NS + 1))
    bad, cnt = sweep(scr, seeds, rnd)
    check(not bad and cnt["station"] > 50 and cnt["surface"] > 5 and cnt["nomkt"] > 50
          and cnt["needs"] > 5 and cnt["wants"] > 5 and cnt["nothing"] > 0,
          "the PRICES page (nv_mprice) on both layouts equals rrnav.map_prices, cell for cell, "
          "at every POI of galaxies 1-%d: %r" % (NS, cnt), "REGULUS-SPEC 17.12.1.5: " + "; ".join(bad[:1]))
    mb = marks(scr)
    check(not mb, "the NAME line's page mark (nv_mpgl) is rrnav.map_page_mark on both layouts and "
          "both pages, ending at the column's last cell", "REGULUS-SPEC 17.12.1.5: " + "; ".join(mb[:1]))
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
    mb = marks(scr, ref=lambda nm, pg, c: N.map_page_mark(nm, 0, c))
    check(mb, "RED ARM: a reference whose page mark never leaves 1/2 FAILS",
          "a check that passes with its rule broken tests nothing")
    done("t_regulus_mprice")


if __name__ == "__main__":
    main()
