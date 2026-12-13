#!/usr/bin/env python3
"""t_regulus_galmap - Regulus Run's GALAXY MAP as ASSEMBLED in SCR
(apps/regulus/rrgmap.inc in a private tree's rrscr.bin) says what the
reference says, on an 8086 emulated by unicorn (REGULUS-SPEC 18.19 in
docs/REGULUS-SPEC.md, Wave G5).

Host only, no MartyPC: t_regulus_genmod's Scr harness, the module laid at a
paragraph with a STATE of its own holding a RUN block (`rrgal.new_run`) and
the node's system. The map's routines are NEAR procs, entered at their
listing offsets; the drawing ones (nv_fill, nv_glanes, nv_glabs, nv_gnodes,
nv_scopy, nv_gsover) are a `ret` in the row's copy of the image, and
nv_gtext - the one way a line reaches the glass - is a `ret` whose entry is
hooked: the row reads the line it was handed out of nv_gtb.

  * nv_gopen over many galaxies and run states (a path toward REGULUS,
    every node's visited bit as `run_state` has it): the top line is
    `gmap_top` (the run's SEED, G-S15), the three info lines are
    `node_info`, the foot is `gmap_foot`, the selection starts at
    `gmap_start` (here: the map is for planning, 18.25);
  * nv_gstep for every key from every node equals `gmap_step`; nv_ginfo
    after the step equals `node_info` for the new selection;
  * A GATE LEADS TO ITS OWN SYSTEM (18.25): at every gate of every node's
    system, the ship in its RING (the packet's EV2_GATE) makes nv_gring
    write the link's RRSL_LANE = that gate's node + 1 (`gate_node`), once a
    passage (the latch), and nothing out of a run or away from a gate; the
    DOCK offer's page at a run's gate (nv_fdock) has the text
    `gate_dock_text`, and out of a run 17.10's placeholder text;
  * the EXPANDER's gate in a run (18.19 amends 18.9): every gate POI of every
    node's system, its scan's DEST and SECS are the far node's name and
    `lane_secs(lane_len)` - `rrgal.expand(sy, i, dest, secs)`; with
    RRSNF_RUN clear, the defaults (`expand(sy, i)`);
  * EVT_LANE on the host: `rrsim.apply_event` sets the block's `lane` and
    `llen` (its two bytes, G6), and a recording carrying one replays it;
  * THE LINES' GLASS (21.11.2): nv_gtext REAL and nv_put a recording `ret`,
    on both layouts and as a 1bpp card and a colour one, the info lines
    after every selection step - each line repainted only where its cells
    changed - equal, cell for cell (character, ink, paper), a fresh draw
    of the same selection on a cleared page; the head's NAME in the
    selection's colour, or on 1bpp the head an inverse bar its text and a
    cell wide; the stat lines' COLUMNS (rrgal.SCAN_TPL). Red arms: the
    cache's compare doctored to see no change, the name's colour gone, a
    reference without the columns;
  * RED ARMS: a doctored arrow score (`shl cx, 1` gone: along + |across|)
    DIFFERS from gmap_step, a doctored lane-to-seconds constant DIFFERS
    from the expander's reference, and nv_gring writing the node, not
    the node + 1, DIFFERS from gate_node - the row can fail.

    python3 tests/unit/t_regulus_galmap.py [--seeds N]
"""
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrgal as G                                           # noqa: E402
import rrship as SH                                         # noqa: E402
import rrnav as N                                           # noqa: E402
import rrsim                                                # noqa: E402
import rrtext as rrtextk                                    # noqa: E402
import t_regulus_genmod as T                                # noqa: E402
from unicorn import UC_HOOK_CODE                            # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CS,  # noqa: E402
                               UC_X86_REG_CX,
                               UC_X86_REG_DS, UC_X86_REG_DX, UC_X86_REG_ES,
                               UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS,
                               UC_X86_REG_EFLAGS)

K = T.K
SYS = K["RRST_SYS"]
RUN = K["RRST_RUN"]
KEPT = G.run_at(G.RUN_KEPT)
NVB = rrsim.nvb()
NV = K["RRST_NAV"]
SEEDS = 12
RET = 0xFFF0                    # a near call's return: where a run stops
KEYS = G.GM_KEYS


def seedlist(n):
    out = [0x2A17, 0xC0DE, 0, 0xFFFF]
    s = 0
    while len(out) < n:
        out.append((s * 2654435761 >> 9) & 0xFFFF)
        s += 1
    return out


class Lst(object):
    """Offsets out of rrscr.lst: a label's, and the bss a line names."""
    def __init__(self, path):
        self.dir = os.path.dirname(path)
        self.L = open(path).read().split("\n")

    def label(self, name):
        for k, ln in enumerate(self.L):
            if re.search(r"\s%s:" % re.escape(name), ln):
                for j in range(k, k + 8):
                    m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", self.L[j])
                    if m:
                        return int(m.group(1), 16)
        raise SystemExit("t_regulus_galmap: no label %s" % name)

    def bss(self, name):
        """The address of [name]: the first instruction naming it alone."""
        pat = re.compile(r"\[%s\]" % re.escape(name))
        for ln in self.L:
            if pat.search(ln):
                m = re.search(r"\[([0-9A-F]{2})([0-9A-F]{2})\]", ln)
                if m:
                    return int(m.group(2) + m.group(1), 16)
        pat = re.compile(r"mov di, %s$" % re.escape(name))   # an address loaded
        for ln in self.L:
            if pat.search(ln.rstrip()):
                m = re.search(r" BF\[([0-9A-F]{2})([0-9A-F]{2})\]", ln)
                if m:
                    return int(m.group(2) + m.group(1), 16)
        raise SystemExit("t_regulus_galmap: no [%s]" % name)


STUBS = ("nv_fill", "nv_glanes", "nv_glabs", "nv_gnodes", "nv_scopy", "nv_gsover", "nv_gtext",
         "nv_vdraw", "nv_msg", "nv_tline")
CELLS = ("nv_gsel", "nv_gat", "nv_gtb", "nv_greg", "nv_gn", "nv_gdat", "nv_gringl", "nv_dst",
         "nv_mcho", "nv_bn", "nv_mst", "nv_gal", "nv_gdn", "nv_gdc", "nv_gk")
DIGS = [0]              # (27.4) the lanes' digits compared (mapcheck)


class Map(T.Scr):
    def __init__(self, img, text, lst, stubs=STUBS):
        self.off = {n: lst.label(n) for n in stubs + ("nv_gtext", "nv_gopen", "nv_gstep", "nv_ginfo",
                                                      "nv_gring", "nv_fdock", "nv_jammed",
                                                      "nv_mrow", "nv_mheld", "nv_fmap", "nv_gput")}
        self.cell = {n: lst.bss(n) for n in CELLS}
        im = bytearray(img)
        for n in stubs:
            im[self.off[n]] = 0xC3                      # ret
        T.Scr.__init__(self, bytes(im), text, lst.dir)
        self.lines = []
        a = (T.MOD << 4) + self.off["nv_gtext"]
        self.mu.hook_add(UC_HOOK_CODE, self._text, begin=a, end=a)
        self.ctx = lst.label("rr_ctx")
        self.lyat = lst.bss("nv_ly")
        self.puts = []
        a = (T.MOD << 4) + self.off["nv_gput"]
        self.mu.hook_add(UC_HOOK_CODE, self._put, begin=a, end=a)

    def _put(self, uc, addr, size, ud):
        self.puts.append((uc.reg_read(UC_X86_REG_CX), uc.reg_read(UC_X86_REG_AX) & 0xFF))

    def _text(self, uc, addr, size, ud):
        b = bytes(uc.mem_read((T.MOD << 4) + self.cell["nv_gtb"], 80))
        b = bytes(c & 0x7F for c in b[:b.index(0)])     # (bit 7: nv_gcatv's
        self.lines.append(b.decode("latin-1"))          # value mark, 21.11.1)

    def near(self, name, ax=0, dx=0):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, T.STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 2)
        mu.mem_write((T.STK << 4) + 0xFFF0 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, T.MOD), (UC_X86_REG_DS, T.MOD), (UC_X86_REG_ES, 0),
                     (UC_X86_REG_AX, ax), (UC_X86_REG_DX, dx), (UC_X86_REG_BX, 0),
                     (UC_X86_REG_IP, self.off[name])):
            mu.reg_write(r, v)
        self.lines = []
        mu.emu_start((T.MOD << 4) + self.off[name], (T.MOD << 4) + RET, count=5000000)
        return mu.reg_read(UC_X86_REG_AX) & 0xFF

    def zf(self, name):
        """near(name) -> ZF on its return"""
        self.near(name)
        return bool(self.mu.reg_read(UC_X86_REG_EFLAGS) & 0x40)

    def peek(self, name):
        return self.mu.mem_read((T.MOD << 4) + self.cell[name], 1)[0]

    def poke1(self, name, v):
        self.mu.mem_write((T.MOD << 4) + self.cell[name], bytes([v]))


FUEL = [None]           # (F1) a run's jump tank: the tanks counting, else None
FACTS = [True]          # (21.14) the run's facts stamped (False: a reference without them)
ATLAS = [False]         # (15.10.4) the run owns FUEL ATLAS (run_perks[2]'s RRPU_ATLAS)
ATLAS_REF = [None]      # the RED ARM's: a reference that forgets it (None: the run's)
SHIP = [0, 0, 0]        # (21.11) the run's ship: class, utility slots (the reach)


def reach():
    return G.scan_reach(SHIP[0], SHIP[1:])


def state(scr, g, blk, path, run=True):
    """The run's block in STATE at path[-1], having crossed path's lanes;
    FUEL[0] a jump tank - NAV's block with the tanks counting (F1)."""
    at = path[-1]
    b = bytearray(blk)
    b[K["RRRN_NODE"]] = at
    sh = K["RRRN_SHIP"]
    b[sh + K["RRSH_CLASS"]] = SHIP[0]
    b[sh + K["RRSH_UTIL"]:sh + K["RRSH_UTIL"] + 2] = bytes(SHIP[1:])
    struct.pack_into("<H", b, K["RRRN_JUMPS"], len(path) - 1)
    vis = 0
    for v in path:
        vis |= 1 << v
    struct.pack_into("<I", b, K["RRRN_VISITED"], vis)
    # (21.14) THE FACTS: every node of the path stamped as NAV would have -
    # but a path's detour (the [h, j, h] shape) leaves j without a record,
    # so a VISITED node with none reads the forecast; and on a path of even
    # length every station HERE was bought out before the stamp (a launch's:
    # FUEL SOLD OUT where it stocked)
    fa, st = K["RRRN_FACTS"], K["RRRN_STNS"]
    tbl = bytearray(b[st:st + SH.STNREC_BYTES])
    rec = lambda v: G.system_bytes(G.generate(G.node_context(g, v)))
    if len(path) % 2 == 0:
        ra = rec(at)
        for p in range(ra[3]):
            if ra[16 + 16 * p + 5] == N.K_STATION:
                tbl = bytearray(SH.stnrec_put(tbl, at, p, sold=15))
        b[st:st + SH.STNREC_BYTES] = tbl
    stamp = [v for v in path if not (len(path) == 3 and path[0] == path[2] and v == path[1])]
    for v in stamp:
        b[fa:fa + SH.FACTS_BYTES] = SH.facts_put(b[fa:fa + SH.FACTS_BYTES], v,
                                                 SH.node_facts(rec(v), bytes(tbl), v, v == g["home"]))
    STAMP[0] = bytes(b[fa:fa + SH.FACTS_BYTES])
    import rrship as R_
    b[K["RRRN_PERKS"] + 2] = R_.UPF_ATLAS if ATLAS[0] else 0      # (15.10.4) FUEL ATLAS
    scr.poke(RUN, b)
    scr.poke(RUN + K["RRRN_LCOST"], G.lcost_bytes(g))   # (27.3.1) NAV's g_lcost's
    fl = K["RRSNF_SET"] | K["RRSNF_SYS"] | (K["RRSNF_RUN"] if run else 0)
    scr.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl])
    sy = G.generate(G.node_context(g, at))
    scr.poke(SYS, G.system_bytes(sy) + bytes(512 - len(G.system_bytes(sy))))
    jf = FUEL[0]
    scr.poke(NV + NVB["FLAGS"], [N.NVF_FUEL if jf is not None and run else 0])
    scr.poke(NV + NVB["JFUEL"], [jf or 0])
    return sy


STAMP = [None]          # (21.14) state()'s run_facts


def info(g, vis, at, sel):
    """node_info as the module must draw it, the run's facts included"""
    atl = ATLAS[0] if ATLAS_REF[0] is None else ATLAS_REF[0]
    if not FACTS[0]:
        return G.node_info(g, vis, at, sel, FUEL[0], reach(), atlas=atl)
    return G.node_info(g, vis, at, sel, FUEL[0], reach(), facts=STAMP[0], atlas=atl)


def paths(g):
    """Run states: home alone, then 1..3 hops toward REGULUS, and one by a
    neighbour that is not on that way (a visited node off the path)."""
    out = []
    for n in range(4):
        p, _ = G.run_state(g, n)
        if g["regulus"] in p[:-1]:
            break
        out.append(p)
    h = g["home"]
    for j in g["nodes"][h]["nb"]:
        if len(out) and j not in out[-1]:
            out.append([h, j, h])
            break
    return out


def mapcheck(scr, seeds, deep=True):
    """-> (what differs, cases compared)"""
    bad, n = [], 0
    for seed in seeds:
        g, blk, _ = G.new_run(seed)
        for path in paths(g):
            at, vis = path[-1], set(path)
            sy = state(scr, g, blk, path)
            scr.near("nv_gopen")
            got = scr.lines
            sel = G.gmap_start(g, at)
            want = ([G.gmap_top(g, at, len(path) - 1, FUEL[0])] + info(g, vis, at, sel)
                    + [G.gmap_foot()])
            n += 1
            gs = scr.peek("nv_gsel")
            if got != want or gs != sel:
                bad.append("seed %04X at %d: sel %d/%d %r != %r" % (seed, at, gs, sel, got, want))
                return bad, n
            dn = scr.peek("nv_gdn")             # (27.4) THE LANES' DIGITS: nv_gdigs'
            gc = struct.unpack("<%dH" % (2 * dn), bytes(scr.mu.mem_read(   # cells, in
                (T.MOD << 4) + scr.cell["nv_gdc"], 4 * dn)))                # its order
            ad = "herc" if scr.peek("nv_gk") else "cga"
            wc = [c for c in G.lane_labels(g, ad).values() if c is not None]
            if [tuple(gc[k:k + 2]) for k in range(0, len(gc), 2)] != wc:
                bad.append("seed %04X at %d: the lanes' digits (%s) %r != rrgal.lane_labels %r"
                           % (seed, at, ad, gc, wc))
                return bad, n
            DIGS[0] += dn
            if not deep:
                continue
            for s in range(len(g["nodes"])):
                for k, key in enumerate(KEYS):
                    scr.poke1("nv_gsel", s)
                    a = scr.near("nv_gstep", dx=k << 8)
                    w = G.gmap_step(g, at, s, key)
                    n += 1
                    if a != w:
                        bad.append("seed %04X at %d: from %d %s guest %d rrgal %d" % (
                            seed, at, s, key, a, w))
                        return bad, n
                scr.poke1("nv_gsel", s)
                scr.near("nv_ginfo")
                w = info(g, vis, at, s)
                n += 1
                if scr.lines != w:
                    bad.append("seed %04X at %d sel %d: %r != %r" % (seed, at, s, scr.lines, w))
                    return bad, n
    return bad, n


def scene(scr, off, n):
    return bytes(scr.mu.mem_read((T.SCENE << 4) + off, n))


def spoke(scr, off, b):
    scr.mu.mem_write((T.SCENE << 4) + off, bytes(b))


def ring(scr, seeds):
    """A GATE LEADS TO ITS OWN SYSTEM (18.25): nv_gring at every gate of
    every node's system, in a run and out of one; and the dock offer's page
    (nv_fdock) at it -> (what differs, cases)"""
    bad, n = [], 0
    lane = K["RRSL"] + K["RRSL_LANE"]
    fev2 = K["RRSX"] + K["RRSX_FEV2"]
    text = K["RRSP"] + K["RRSP_TEXT"]
    for seed in seeds:
        g, blk, _ = G.new_run(seed)
        for at in range(len(g["nodes"])):
            for run in (True, False):
                sy = state(scr, g, blk, [at], run)
                for i, q in enumerate(sy["pois"]):
                    gate = q["kind"] == N.K_GATE
                    if not gate and i % 3:
                        continue
                    scr.poke(NV + NVB["HERE"], [i])
                    j = G.gate_node(g, at, q["name"]) if run and gate else None
                    # out of the ring: the latch clears, nothing asked
                    spoke(scr, lane, [0])
                    spoke(scr, fev2, struct.pack("<H", 0))
                    scr.poke1("nv_gringl", 1)
                    scr.near("nv_gring")
                    l0 = scene(scr, lane, 1)[0]
                    # in it: the gate's node + 1, once a passage
                    spoke(scr, fev2, struct.pack("<H", rrsim.EV2_GATE))
                    scr.near("nv_gring")
                    l1 = scene(scr, lane, 1)[0]
                    spoke(scr, lane, [0])
                    scr.near("nv_gring")
                    l2 = scene(scr, lane, 1)[0]
                    w = 0 if j is None else j + 1
                    n += 1
                    if (l0, l1, l2) != (0, w, 0) or scr.peek("nv_gringl") != 1:
                        bad.append("seed %04X node %d POI %d (%s) %s: the link %d, %d, %d "
                                   "(want 0, %d, 0: gate_node %s)" % (
                                       seed, at, i, q["name"], "run" if run else "no run",
                                       l0, l1, l2, w, j))
                        return bad, n
                    if not gate:
                        continue
                    # the dock offer's page: where it leads, fly through it
                    scr.poke1("nv_dst", 0)
                    scr.near("nv_fdock")
                    e = scene(scr, text, 192)
                    parts = e.split(b"\0")
                    title = parts[0].decode("latin-1")
                    k = 1                   # the fields: db id, the text\0 ...
                    while parts[k]:
                        k += 1
                    got = parts[k + 1].decode("latin-1")
                    want = (G.gate_dock_text(g, at, q["name"], FUEL[0]) if run
                            else N.IA_TEXT[N.IA_GATE])
                    n += 1
                    if title != q["name"].rstrip() or got != want:
                        bad.append("seed %04X node %d gate %s %s: the dock page %r %r (want "
                                   "%r)" % (seed, at, q["name"], "run" if run else "no run",
                                            title, got, want))
                        return bad, n
    return bad, n


def rows(scr, seeds, lst, redl=None):
    """(21.5) the system map's list rows and the short scan's HELD BY line
    ON BOTH LAYOUTS at their real screen widths (320: CGA, EGA, VGA; 720:
    Hercules): no row puts a glyph past cell 11 - no faction letter (the
    owner withdrew it, 2026-12-08) - nor past the row (SW / 8 - LY_MAPL
    cells: the mask has no more); nv_mheld puts rrnav.map_held, the faction
    holding the place in words, the name at the label's width LY_LW, and
    nothing for NOBODY. REDL: the 320 layout's LY_MAPL poked to it first (a
    red arm) -> (what differs, rows, holders seen)"""
    geo = (T.MOD << 4) + scr.ctx + K["RRC_GEOM"] + K["RRG_SW"]
    keep = bytes(scr.mu.mem_read(geo, 4))
    lyat = (T.MOD << 4) + scr.lyat
    keepl = bytes(scr.mu.mem_read(lyat, 2))
    bad, n, seen = [], 0, set()
    try:
        for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
            ly = lst.label(name)
            ml = (T.MOD << 4) + ly + 62
            keepm = bytes(scr.mu.mem_read(ml, 2))
            if redl is not None and w == 320:
                scr.mu.mem_write(ml, struct.pack("<H", redl))
            try:
                scr.mu.mem_write(lyat, struct.pack("<H", ly))
                scr.mu.mem_write(geo, struct.pack("<HH", w, h))
                mapl = struct.unpack("<H", scr.mu.mem_read(ml, 2))[0]
                lw = struct.unpack("<H", scr.mu.mem_read((T.MOD << 4) + ly + 40, 2))[0]
                b, k = _rows(scr, seeds, w // 8 - mapl, lw, seen, "%d wide" % w)
            finally:
                scr.mu.mem_write(ml, keepm)
            bad += b
            n += k
            if bad:
                break
    finally:
        scr.mu.mem_write(geo, keep)
        scr.mu.mem_write(lyat, keepl)
    return bad, n, seen


def _rows(scr, seeds, cells, lw, seen, tag):
    bad, n = [], 0
    for seed in seeds:
        g, blk, _ = G.new_run(seed)
        for at in range(len(g["nodes"])):
            sy = state(scr, g, blk, [at], False)
            for i in range(len(sy["pois"])):
                scr.puts = []
                scr.near("nv_mrow", ax=i)
                out = [x for x, c in scr.puts if x >= min(cells, 12) and c != 32]
                scr.puts = []
                scr.poke1("nv_mcho", i)
                scr.mu.mem_write((T.MOD << 4) + scr.cell["nv_bn"], struct.pack("<H", 5))
                scr.near("nv_mheld")
                line = [" "] * 40
                for x, c in scr.puts:
                    line[x] = chr(c & 0x7F)
                got = "".join(line).rstrip() or None
                want = N.map_held(sy, i)
                if want is not None:
                    want = (" " + want[:7]).ljust(lw) + want[8:]
                n += 1
                seen.add(want)
                if got != want or out:
                    bad.append("%s, seed %04X node %d POI %d: HELD BY %r, rrnav %r; glyphs past "
                               "cell 11 or the row's %d: %r" % (tag, seed, at, i, got, want,
                                                                cells, out))
                    return bad, n
    return bad, n


def marks(scr, seeds, lst):
    """(17.12.1.4) WHERE YOU HAVE BEEN: every list row's first cell is
    rrnav.map_mark - '+' HERE, the centred dot for a bit of the RUN block's
    word of the run's node in RRRN_VMAP (RR_ABI 130: every node's word a
    different one, so a row read from another node's word differs), else
    blank - in a run, and no dot out of one; on both layouts -> (what
    differs, rows, dots)"""
    geo = (T.MOD << 4) + scr.ctx + K["RRC_GEOM"] + K["RRG_SW"]
    keep = bytes(scr.mu.mem_read(geo, 4))
    lyat = (T.MOD << 4) + scr.lyat
    keepl = bytes(scr.mu.mem_read(lyat, 2))
    try:
        bad, n, dots = [], 0, 0
        for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
            scr.mu.mem_write(lyat, struct.pack("<H", lst.label(name)))
            scr.mu.mem_write(geo, struct.pack("<HH", w, h))
            b, k, d = _marks(scr, seeds)
            bad += b
            n += k
            dots += d
            if bad:
                break
    finally:
        scr.mu.mem_write(geo, keep)
        scr.mu.mem_write(lyat, keepl)
    return bad, n, dots


def _marks(scr, seeds):
    import random
    rnd = random.Random(1209)
    bad, n, dots = [], 0, 0
    for seed in seeds:
        g, blk, _ = G.new_run(seed)
        for at in range(0, len(g["nodes"]), 5):
            sy = state(scr, g, blk, [at], True)
            np_ = len(sy["pois"])
            for _ in range(3):
                here = rnd.choice(list(range(np_)) + [0xFF])
                vmap = bytes(rnd.getrandbits(8) for _ in range(64))
                vis = struct.unpack_from("<H", vmap, 2 * at)[0]
                for run in (True, False):
                    scr.poke(NV + NVB["FLAGS"], [N.NVF_FUEL if run else 0])
                    scr.poke(NV + NVB["HERE"], [here])
                    scr.poke(RUN + K["RRRN_VMAP"], vmap)
                    for i in range(np_):
                        scr.puts = []
                        scr.near("nv_mrow", ax=i)
                        got = [c for x, c in scr.puts if x == 0]
                        want = N.map_mark(i, here, vis if run else 0)
                        n += 1
                        dots += want == N.VIS_DOT
                        if got != [want]:
                            bad.append("seed %04X node %d POI %d HERE %d vis %04X %s: the first "
                                       "cell %r, rrnav.map_mark %r" % (seed, at, i, here, vis,
                                                                       "a run" if run else "no run",
                                                                       got, want))
                            return bad, n, dots
    return bad, n, dots


def dotglyph(scr, lst):
    """(17.12.1.4) the centred dot as nv_gput draws it: Hercules' 8 x 8 is
    rrnav.GDOT8, the small font's glyph 66 rrnav.GDOT_ROWS -> what differs"""
    bad = []
    a = lambda nm: (T.MOD << 4) + lst.bss(nm)
    lw = 8
    for font, want in ((0, list(N.GDOT8)), (1, [r << 4 for r in N.GDOT_ROWS] + [0, 0])):
        scr.mu.mem_write(a("nv_lfont"), bytes([font]))
        scr.mu.mem_write(a("nv_lr0"), struct.pack("<H", 0))
        scr.mu.mem_write(a("nv_lw"), struct.pack("<H", lw))
        scr.mu.mem_write(a("nv_lmask"), bytes(8 * lw))
        scr.mu.reg_write(UC_X86_REG_CX, 0)
        scr.near("nv_gput", ax=N.VIS_DOT)
        m = bytes(scr.mu.mem_read(a("nv_lmask"), 8 * lw))
        got = [m[r * lw] for r in range(8)]
        if got != want or any(m[r * lw + c] for r in range(8) for c in range(1, lw)):
            bad.append("font %d: the dot's rows %r, rrnav %r" % (font, got, want))
    scr.mu.mem_write(a("nv_lfont"), bytes([0]))
    return bad


def titles(scr, seeds, lst):
    """(17.12.1.3) the system map's title: nv_fmap's first line (on the 320
    layout, the narrower) is rrnav.map_title - SYSTEM, the name, the
    primary faction once -> (what differs, systems, with a faction)"""
    geo = (T.MOD << 4) + scr.ctx + K["RRC_GEOM"] + K["RRG_SW"]
    keep = bytes(scr.mu.mem_read(geo, 4))
    lyat = (T.MOD << 4) + scr.lyat
    keepl = bytes(scr.mu.mem_read(lyat, 2))
    try:
        scr.mu.mem_write(lyat, struct.pack("<H", lst.label("nv_lylo")))
        scr.mu.mem_write(geo, struct.pack("<HH", 320, 200))
        return _titles(scr, seeds)
    finally:
        scr.mu.mem_write(geo, keep)
        scr.mu.mem_write(lyat, keepl)


def _titles(scr, seeds):
    bad, n, y = [], 0, 0
    for seed in seeds:
        g, blk, _ = G.new_run(seed)
        for at in range(len(g["nodes"])):
            sy = state(scr, g, blk, [at], False)
            scr.poke1("nv_mst", 0)
            scr.poke1("nv_gal", 0)
            scr.puts = []
            scr.near("nv_fmap")
            got = ""
            for k, (x, c) in enumerate(scr.puts):
                if x != k:
                    break
                got += chr(c & 0x7F)
            want = N.map_title(sy)
            n += 1
            y += " - " in want
            if got != want:
                bad.append("seed %04X node %d: title %r, rrnav %r" % (seed, at, got, want))
                return bad, n, y
    return bad, n, y


def jam(scr):
    """-> (what differs, systems, jammed)"""
    bad, n, y = [], 0, 0
    for t in range(len(G.TIERS)):
        for k in range(60):
            sy = G.generate(G.context((k * 7919 + t * 131) & 0xFFFF, tier=t))
            b = G.system_bytes(sy)
            scr.poke(SYS, b + bytes(512 - len(b)))
            got, want = scr.zf("nv_jammed"), G.scans_jammed(sy)
            n += 1
            y += want
            if got != want:
                bad.append("seed %04X tier %d: guest %s rrgal %s" % (sy["seed"], t, got, want))
    return bad, n, y


STATS = {}


def gates(scr, seeds, stats=STATS):
    """The expander's gates in a run, and out of one -> (what differs, n);
    (F1) and its stations' FUEL line, the home's first station's too"""
    bad, n = [], 0
    for seed in seeds:
        g, blk, _ = G.new_run(seed)
        for at in range(len(g["nodes"])):
            for run in (True, False):
                sy = state(scr, g, blk, [at], run)
                for i, q in enumerate(sy["pois"]):
                    if q["kind"] == N.K_STATION:    # (F1) a station's FUEL: its
                        got = scr.entry(None, rrtextk.TK_POI, i)    # stock, the
                        w = G.entry_for(sy, i, home=run and at == g["home"])[:192]  # home's
                        n += 1                      # first always
                        stats["stations"] = stats.get("stations", 0) + 1
                        stats["jump"] = stats.get("jump", 0) + (b"JUMP + SUB" in w)
                        if got is None or got[:len(w)] != w:
                            bad.append("seed %04X node %d station %d %s: guest %r rrgal %r" % (
                                seed, at, i, "run" if run else "no run", got and got[:len(w)], w))
                            return bad, n
                        continue
                    if q["kind"] != N.K_GATE:
                        continue
                    got = scr.entry(None, rrtextk.TK_POI, i)
                    j = G.gate_node(g, at, q["name"]) if run else None
                    if j is None:
                        w = G.entry_for(sy, i)
                    else:
                        w = G.entry_for(sy, i, g["nodes"][j]["name"],
                                     G.lane_secs(G.lane_len(g, at, j)))
                    n += 1
                    if got is None or got[:len(w)] != w:
                        bad.append("seed %04X node %d gate %d %s: guest %r rrgal %r" % (
                            seed, at, i, "run" if run else "no run", got and got[:len(w)], w))
                        return bad, n
            if run is False and n > 400:
                break
    return bad, n


class Map2(Map):
    def entry(self, rec, kind, poi):
        """Scr.entry with the record already in STATE (rec None)"""
        if rec is None:
            keep = bytes(self.mu.mem_read((T.STATE << 4) + SYS, 512))
            return T.Scr.entry(self, keep, kind, poi)
        return T.Scr.entry(self, rec, kind, poi)


GSTUBS = tuple(n for n in STUBS if n != "nv_gtext") + ("nv_put",)
GCELLS = ("nv_px", "nv_pw", "nv_py", "nv_pink", "nv_ppap", "nv_gtl", "nv_lfont", "nv_gy",
          "nv_gpt", "nv_ly", "nv_fmt", "nv_gcache")
BLANK = (" ", None, K["NVC_BG"] if "NVC_BG" in K else 0)


class Glass(Map2):
    """(21.11.2) nv_gtext REAL, nv_put a `ret` whose entry records, cell by
    cell, what it would put: self.glass[(row, cell)] = (character, ink,
    paper) - a blank cell (" ", None, paper)"""
    def __init__(self, img, text, lst):
        Map2.__init__(self, img, text, lst, stubs=GSTUBS)
        self.g = {n: lst.bss(n) for n in GCELLS}
        self.glass = {}
        a = (T.MOD << 4) + self.off["nv_put"]
        self.mu.hook_add(UC_HOOK_CODE, self._gput, begin=a, end=a)

    def rd(self, n, k=2):
        b = bytes(self.mu.mem_read((T.MOD << 4) + self.g[n], k))
        return b[0] if k == 1 else struct.unpack("<H", b)[0]

    def wr(self, n, b):
        self.mu.mem_write((T.MOD << 4) + self.g[n], bytes(b))

    def _gput(self, uc, addr, size, ud):
        px, pw, py = self.rd("nv_px"), self.rd("nv_pw"), self.rd("nv_py")
        ink, pap = self.rd("nv_pink", 1), self.rd("nv_ppap", 1)
        tl = self.rd("nv_gtl")
        tb = bytes(uc.mem_read((T.MOD << 4) + self.cell["nv_gtb"], 80))
        cpb = 2 if self.rd("nv_lfont", 1) else 1
        for b in range(px, px + pw):
            for c in range((b - 1) * cpb, b * cpb):     # (byte 0: the margin)
                ch = chr(tb[c] & 0x7F) if 0 <= c < tl else " "
                self.glass[(py, c)] = (ch, None if ch == " " else ink, pap)


NVC = {n: K[n] if n in K else v for n, v in (("NVC_BG", 0), ("NVC_LAB", 1), ("NVC_VAL", 2),
                                             ("NVC_SINK", 5), ("NVC_SPAP", 6), ("NVC_HOT", 7))}


def glass(gs, seeds, lst, colour=True):
    """-> (what differs, steps compared, heads checked) on both layouts, a
    1bpp card (colour False) or a colour one: every selection step's lines
    against a fresh draw on a cleared page, and the head's colours"""
    geo = (T.MOD << 4) + gs.ctx + K["RRC_GEOM"] + K["RRG_SW"]
    keep = bytes(gs.mu.mem_read(geo, 4))
    keepl, keepf = gs.rd("nv_ly"), gs.rd("nv_fmt", 1)
    bad, n, heads = [], 0, 0
    try:
        for name, w, h in (("nv_lylo", 320, 200), ("nv_lyh", 720, 348)):
            gs.wr("nv_ly", struct.pack("<H", lst.label(name)))
            gs.mu.mem_write(geo, struct.pack("<HH", w, h))
            gs.wr("nv_fmt", [K["RRF_PLANAR16"] if colour else K["RRF_1BPP"]])
            for seed in seeds:
                g, blk, _ = G.new_run(seed)
                for path in paths(g)[:3]:
                    at, vis = path[-1], set(path)
                    state(gs, g, blk, path)
                    gs.glass = {}
                    gs.near("nv_gopen")
                    part = gs.glass
                    y0, pt = gs.rd("nv_gy"), gs.rd("nv_gpt", 1)
                    rows = [y0 + k * pt for k in range(5)]
                    order = list(range(len(g["nodes"]))) + [at, g["regulus"], at]
                    for s in order:
                        gs.poke1("nv_gsel", s)
                        gs.glass = part
                        gs.near("nv_ginfo")
                        gs.wr("nv_gcache", b" " * 64 * 5)   # (63 cells, the ink ' ')
                        gs.glass = {}
                        gs.near("nv_ginfo")
                        fresh = gs.glass
                        n += 1
                        for y in rows:
                            for c in range(-2, 66):
                                a, b = part.get((y, c), BLANK), fresh.get((y, c), BLANK)
                                if a[0] == " " and a[2] == NVC["NVC_BG"]:
                                    a = BLANK
                                if b[0] == " " and b[2] == NVC["NVC_BG"]:
                                    b = BLANK
                                if a != b:
                                    bad.append("%s %s seed %04X at %d sel %d row %d cell %d: "
                                               "after the step %r, a fresh draw %r" % (
                                                   name, "colour" if colour else "1bpp", seed, at,
                                                   s, y, c, a, b))
                                    return bad, n, heads
                        head = info(g, vis, at, s)[0]
                        y = rows[0]
                        nd = g["nodes"][s]
                        scanned = "  DANGER " in head
                        cpb = 2 if name == "nv_lylo" else 1
                        bar = -(-(len(head) + 1) // cpb) * cpb
                        for c in range(-2, 66):
                            got = fresh.get((y, c), BLANK)
                            if colour:
                                want = None
                                if scanned and 2 <= c < 2 + len(nd["name"]):
                                    want = NVC["NVC_HOT"]
                                elif c < len(head) and head[c] != " ":
                                    want = got[1] if got[1] != NVC["NVC_HOT"] else "not HOT"
                                ok = got[1] == want
                            else:
                                inbar = -cpb <= c < bar
                                ok = (got[2] == NVC["NVC_SPAP"] and got[1] in (None, NVC["NVC_SINK"])
                                      if inbar else got == BLANK)
                            if not ok:
                                bad.append("%s %s seed %04X sel %d head %r: cell %d is %r" % (
                                    name, "colour" if colour else "1bpp", seed, s, head, c, got))
                                return bad, n, heads
                        heads += 1
    finally:
        gs.mu.mem_write(geo, keep)
        gs.wr("nv_ly", struct.pack("<H", keepl))
        gs.wr("nv_fmt", [keepf])
    return bad, n, heads


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrscr.bin"), "rb").read()
    text = open(os.path.join(t.dir, "rrgen", "rrtext.bin"), "rb").read()
    lst = Lst(os.path.join(t.dir, "rrscr.lst"))
    check(img[:4] == b"RRM1" and img[K["RRH_ID"]] == K["RRM_SCR"],
          "rrscr.bin is a module image, id RRM_SCR", "REGULUS-SPEC 7.1")
    t0 = time.time()
    seeds = seedlist(nseeds)
    scr = Map2(img, text, lst)
    scr.call(K["RRV_INIT"])
    bad, n = mapcheck(scr, seeds)
    check(not bad, "%d galaxies: the map's top line, info lines, foot and start, and every "
          "key from every node, equal rrgal's gmap_top, node_info, gmap_foot, gmap_start "
          "and gmap_step (%d cases); the lanes' digits' cells (27.4, nv_gdigs) rrgal's "
          "lane_labels, %d digits" % (len(seeds), n, DIGS[0]),
          "REGULUS-SPEC 18.19: " + "; ".join(bad))
    keep = G.GL_BOX                 # RED ARM (27.4): a reference whose digits
    G.GL_BOX = -99                  # ignore the nodes' boxes parts from the map
    try:
        rb, _ = mapcheck(scr, seeds[:4], deep=False)
    finally:
        G.GL_BOX = keep
    check(rb and "digits" in rb[0], "RED ARM: a reference that places the lanes' digits on "
          "the nodes' boxes parts from the map", "if not, the digits compare nothing (%r)" % rb[:1])
    # (21.11.2) THE LINES' GLASS: a step repaints what changed, and nothing
    # it leaves differs from a fresh draw; the head's colour, or its bar
    gs = Glass(img, text, lst)
    gs.call(K["RRV_INIT"])
    for colour, FUEL[0] in ((True, None), (False, None), (True, 0)):
        gb, gn, gh = glass(gs, seeds[:3], lst, colour)
        check(not gb and gh > 100, "the galaxy map's info lines on both layouts, %s: after every "
              "selection step (%d) each cell equals a fresh draw's on a cleared page, and the "
              "head %s (%d heads)" % ("a colour card" if colour else "a 1bpp card", gn,
                                      "its NAME in the selection's colour" if colour else
                                      "an inverse bar its text and a cell wide", gh)
              + (", the tank empty: SHORT OF FUEL's ink in and out" if FUEL[0] == 0 else ""),
              "REGULUS-SPEC 21.11.2: " + "; ".join(gb[:1]))
    a, z = lst.label("nv_gtext"), lst.label("nv_gdots")
    k = img.find(bytes([0x3A, 0x01]), a, z)          # cmp al, [bx + di]: the cache's compare
    if check(k > 0, "nv_gtext's cache compare is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[k:k + 2] = bytes([0x38, 0xC0])          # cmp al, al: no change, ever
        rg = Glass(bytes(red), text, lst)
        rg.call(K["RRV_INIT"])
        gb, _, _ = glass(rg, seeds[:1], lst)
        check(gb, "RED ARM: a cache that sees no change leaves a line the fresh draw parts from",
              "if not, the glass compares nothing")
    k = img.find(bytes([0x3B, 0x36]) + struct.pack("<H", lst.bss("nv_gnme")), a, z)
                                                    # cmp si, [nv_gnme]
    if check(k > 0 and img[k + 4] == 0x73 and img[k + 6] == 0x40,
             "nv_gtext's `cmp si, [nv_gnme] / jae / inc ax` is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[k + 6] = 0x90                           # the NAME's class gone
        rg = Glass(bytes(red), text, lst)
        rg.call(K["RRV_INIT"])
        gb, _, _ = glass(rg, seeds[:1], lst)
        check(gb and "head" in gb[0], "RED ARM: a head whose name is not the selection's colour "
              "parts from the reference", "if not, the head's colour compares nothing")
    keep = G.SCAN_TPL                # RED ARM: a reference without the columns
    G.SCAN_TPL = tuple("".join(ch for i, ch in enumerate(t) if ord(ch) != G.SCAN_COL
                               and (i == 0 or ord(t[i - 1]) != G.SCAN_COL)) for t in keep)
    try:
        cb, _ = mapcheck(scr, seeds[:1])
    finally:
        G.SCAN_TPL = keep
    check(cb, "RED ARM: a reference whose stat lines have no columns parts from the map",
          "if not, the columns compare nothing")
    rb, rn = ring(scr, seeds[:8])
    check(not rb, "%d galaxies: through every gate's RING the link asks for that gate's own "
          "node (gate_node), once a passage, and nothing out of a run or off a gate; the dock "
          "offer's page at a run's gate is gate_dock_text, out of a run 17.10's (%d cases)"
          % (len(seeds[:8]), rn), "REGULUS-SPEC 18.25: " + "; ".join(rb))
    # FUEL (F1, 27.4): a run's tanks counting - the info lines' JUMP FUEL
    # (the fuel-cheapest way's first lane against what is held) and the
    # gate's page's fuel sentence (refused, the lane's cost, the LAST LANE),
    # for tanks of 0, 2 and 1 unit (the last the red arm's: some way's first
    # lane dearer than it)
    for jf in (0, 2, 1):
        FUEL[0] = jf
        fb, fn = mapcheck(scr, seeds[:4])
        rb2, rn2 = ring(scr, seeds[:3])
        check(not fb and not rb2, "fuel %d: the galaxy map's lines (route_fuel) and every gate's "
              "page (gate_fuel_text) equal rrgal, %d + %d cases" % (jf, fn, rn2),
              "; ".join((fb + rb2)[:2]))
    keep = G.node_info              # RED ARM (fuel): a reference that forgets
    G.node_info = lambda g_, v_, a_, s_, jf=None, r_=1, **kw: keep(g_, v_, a_, s_, reach=r_, **kw)
    try:                            # the tank must part from the module
        fb, _ = mapcheck(scr, seeds[:1])
    finally:
        G.node_info = keep
    check(fb and "SHORT" in fb[0], "RED ARM: with a tank of 1 a reference with no SHORT OF FUEL parts from the map",
          "if not, the fuel lines compare nothing (%r)" % fb[:1])
    FACTS[0] = False                # RED ARM (21.14): a reference of forecasts
    try:                            # only must part from the module
        fb, _ = mapcheck(scr, seeds[:1])
    finally:
        FACTS[0] = True
    check(fb, "RED ARM: a reference that shows HERE's and VISITED's forecast parts from the map",
          "if not, the facts compare nothing")
    if fb:
        print("t_regulus_galmap: red arm (facts): %s" % fb[0][:200])
    FUEL[0] = None
    # FUEL ATLAS (REGULUS-SPEC 15.10.4): the scan's FUEL odds a quarter of
    # the way to the node's truth - the module's lines equal rrgal's with
    # the upgrade, and a reference that forgets it parts (the red arm)
    ATLAS[0] = True
    try:
        ab, an = mapcheck(scr, seeds[:4])
        check(not ab, "FUEL ATLAS: the galaxy scan's FUEL odds (rrgal.atlas_fuel) equal rrgal's "
              "on %d cases" % an, "; ".join(ab[:2]))
        ATLAS_REF[0] = False
        ab, _ = mapcheck(scr, seeds[:1])
        check(ab, "RED ARM: a reference without FUEL ATLAS parts from the module with it",
              "if not, the atlas lines compare nothing")
    finally:
        ATLAS[0], ATLAS_REF[0] = False, None
    # THE SCANNER'S REACH (21.11): the LANTERN 2 lanes, with a MASTHEAD 3,
    # a WREN with one 2 - the scan lines past the first lane equal rrgal's
    import rrship as SH
    for sh in ([SH.CLASSES.index(next(c for c in SH.CLASSES if c["name"] == "LANTERN")), 0, 0],
               [6, SH.U_MASTHEAD, 0], [0, 0, SH.U_MASTHEAD], [6, SH.U_MASTHEAD, SH.U_MASTHEAD]):
        SHIP[:] = sh
        sb, sn = mapcheck(scr, seeds[:4])
        check(not sb, "ship %r: reach %d - the map's info lines equal node_info's, %d cases"
              % (sh, reach(), sn), "REGULUS-SPEC 21.11: " + "; ".join(sb[:1]))
    SHIP[:] = [6, SH.U_MASTHEAD, 0]
    keep = G.scan_reach             # RED ARM (reach): a reference whose scanner
    G.scan_reach = lambda c_=0, u_=None: 1      # reaches one lane must part
    try:
        sb, _ = mapcheck(scr, seeds[:2])
    finally:
        G.scan_reach = keep
    SHIP[:] = [0, 0, 0]
    check(sb, "RED ARM: a LANTERN with a MASTHEAD against a one-lane reference parts from the map",
          "if not, the reach compares nothing")
    rs = Map2(img, text, lst)       # (its own machine: the list's line buffers
    rs.call(K["RRV_INIT"])          # are the screen's, not this harness's)
    wb, wn, seen = rows(rs, seeds[:3], lst)
    check(not wb and len(seen - {None}) >= 4, "the system map, 320 and 720 wide: no list row "
          "puts a glyph past cell 11 (no faction letter) or past the row, and the short scan's "
          "HELD BY line is rrnav.map_held, the faction holding the place in words (%d POIs, "
          "%d holders)" % (wn, len(seen - {None})), "REGULUS-SPEC 21.5: " + "; ".join(wb[:1]))
    wb, _, _ = rows(rs, seeds[:1], lst, redl=31)    # RED ARM (the fit): the
    check(wb, "RED ARM: the 320 list three cells narrower (LY_MAPL 31, nine cells) puts a "
          "name past the row", "if not, the fit compares nothing")
    keep = N.map_held               # RED ARM: a reference that names the
    N.map_held = lambda sy_, i_: "HELD BY " + N.FACTIONS[sy_["faction"]]   # primary
    try:
        wb, _, _ = rows(rs, seeds[:3], lst)
    finally:
        N.map_held = keep
    check(wb, "RED ARM: a HELD BY naming the system's primary for every POI parts from the "
          "guest", "if not, the lines compare nothing")
    # (17.12.1.4) WHERE YOU HAVE BEEN: the list's first cell, and the dot
    mb, mn, md = marks(rs, seeds[:3], lst)
    check(not mb and md > 20, "the system map's list: every row's first cell is rrnav.map_mark - "
"'+' HERE, the centred dot where the run's node's word of RRRN_VMAP has the POI's bit, "
          "blank else, and no dot out of a run (%d rows, %d dots)" % (mn, md), "REGULUS-SPEC 17.12.1.4: " + "; ".join(mb[:1]))
    gb = dotglyph(rs, lst)
    check(not gb, "nv_gput's code NV_GDOT draws the centred dot: Hercules' 8 x 8 rrnav.GDOT8, "
          "the small font's glyph 66 rrnav.GDOT_ROWS", "REGULUS-SPEC 17.12.1.4: " + "; ".join(gb))
    a = lst.label("nv_mrow")
    k = img.find(bytes([0xB0, N.VIS_DOT]), a, a + 120)       # mov al, NV_GDOT
    if check(k > 0, "nv_mrow's `mov al, NV_GDOT` is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[k:k + 2] = b"\x90\x90"                          # no dot, ever
        rm = Map2(bytes(red), text, lst)
        rm.call(K["RRV_INIT"])
        mb, _, _ = marks(rm, seeds[:1], lst)
        check(mb, "RED ARM: a list that never puts the dot parts from rrnav.map_mark",
              "if not, the marks compare nothing")
    k = img.find(bytes([0x26, 0x8A, 0x1E]) + struct.pack("<H", RUN + K["RRRN_NODE"]), a, a + 120)
    if check(k > 0, "nv_mrow's `mov bl, [es:RUN + RRRN_NODE]` is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[k:k + 5] = b"\x30\xDB\x90\x90\x90"              # xor bl, bl: node 0's word
        rm = Map2(bytes(red), text, lst)
        rm.call(K["RRV_INIT"])
        mb, _, _ = marks(rm, seeds[:1], lst)
        check(mb, "RED ARM: the list reading node 0's word, not the run's node's, parts from "
              "rrnav.map_mark", "if not, the node's word is checked by nothing")
    a = lst.label("nv_gput")
    k = img.find(bytes([0xB0, 66]), a, a + 24)             # mov al, NV_GDOTG
    if check(k > 0, "nv_gput's `mov al, NV_GDOTG` is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[k + 1] = ord('?') - 32                          # the dot drawn as '?'
        rm = Map2(bytes(red), text, lst)
        rm.call(K["RRV_INIT"])
        check(len(dotglyph(rm, lst)) == 2, "RED ARM: a dot drawn as '?' parts from rrnav's glyph "
              "on both fonts", "if not, the glyph compares nothing")
    tb, tn, ty = titles(rs, seeds[:3], lst)
    check(not tb and 0 < ty, "the system map's title is rrnav.map_title - the primary faction "
          "once (%d systems, %d with one)" % (tn, ty), "REGULUS-SPEC 17.12.1.3: " + "; ".join(tb[:1]))
    keep = N.map_title              # RED ARM: a title with no faction
    N.map_title = lambda sy_: "SYSTEM " + sy_["name"]
    try:
        tb, _, _ = titles(rs, seeds[:3], lst)
    finally:
        N.map_title = keep
    check(tb, "RED ARM: a title without the faction parts from the guest",
          "if not, the titles compare nothing")
    # (21.10) A PULSAR'S SYSTEM: nv_jammed's ZF is rrgal.scans_jammed, over
    # every tier's systems - jammed ones among them
    jb, jn, jy = jam(scr)
    check(not jb and 0 < jy < jn, "nv_jammed equals rrgal.scans_jammed over %d systems (%d "
          "jammed)" % (jn, jy), "REGULUS-SPEC 21.10: " + "; ".join(jb[:1]))
    a = lst.label("nv_jammed")
    k = img.find(bytes([0x3C, K["RRBD_PULSAR"]]), a, a + 24)    # cmp al, RRBD_PULSAR
    if check(k > 0, "nv_jammed's `cmp al, RRBD_PULSAR` is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[k + 1] ^= 1
        rs = Map2(bytes(red), text, lst)
        rs.call(K["RRV_INIT"])
        jb, _, _ = jam(rs)
        check(jb, "RED ARM: a jam test for another form DIFFERS from scans_jammed",
              "if not, the jam compares nothing")
    xb, xn = gates(scr, seeds[:6])
    check(STATS.get("stations", 0) > 50 and 0 < STATS.get("jump", 0) < STATS["stations"],
          "(F1) the expander's stations' FUEL line equals rrgal: %r - both stocks seen" % STATS)
    check(not xb, "the expander's gates in a run: DEST the far node and SECS the lane's "
          "transit, and the defaults out of a run - %d entries equal rrgal.expand" % xn,
          "REGULUS-SPEC 18.19: " + "; ".join(xb))
    # EVT_LANE, host: apply_event, and a recording replays the choice
    st0 = rrsim.new_system(nav=bytes(N.nav_init(N.KESTREL)))
    data, fin = rrsim.record(st0, [0] * 40, events={5: [(rrsim.EVT_LANE, bytes([5, 19]))]})
    ev = []
    ok, msg, pst = rrsim.play(data, events=ev)
    check(st0.nav[NVB["LANE"]] == 0xFF and fin.nav[NVB["LANE"]] == 5 and ok
          and pst.nav[NVB["LANE"]] == 5 and pst.nav[NVB["LLEN"]] == 19
          and ev == [(5, rrsim.EVT_LANE, bytes([5, 19]))],
          "EVT_LANE (%d): the block's lane is 0FFh at the start; a recording with one "
          "replays it (%s)" % (rrsim.EVT_LANE, msg),
          "REGULUS-SPEC 18.19: a recording must replay the choice")
    # RED ARM 1: the arrow's score without its doubled across
    pat = bytes([0xD1, 0xE1, 0x01, 0xC8])                 # shl cx, 1 / add ax, cx
    at = [i for i in range(len(img) - 4) if img[i:i + 4] == pat]
    if check(len(at) == 1, "the arrow score's `shl cx, 1` is in rrscr.bin once",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[at[0]:at[0] + 2] = b"\x90\x90"
        rs = Map2(bytes(red), text, lst)
        rs.call(K["RRV_INIT"])
        rb, _ = mapcheck(rs, seeds[:4])
        check(rb, "RED ARM: a doctored arrow score DIFFERS from gmap_step",
              "if not, this row compares nothing")
        if rb:
            print("t_regulus_galmap: red arm 1: %s" % rb[0][:160])
    # RED ARM 2: the lane's seconds (3 + (L - 16) * 5 // 48): 48 -> 40
    pat = bytes([0xB9, 48, 0])                            # mov cx, 48
    at = [i for i in range(len(img) - 3) if img[i:i + 3] == pat]
    if check(len(at) == 1, "lane_secs' divisor is in rrscr.bin once",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[at[0] + 1] = 40
        rs = Map2(bytes(red), text, lst)
        rs.call(K["RRV_INIT"])
        rb, _ = gates(rs, seeds[:6])
        check(rb, "RED ARM: a doctored lane transit DIFFERS from the expander's reference",
              "if not, the gate arm compares nothing")
        if rb:
            print("t_regulus_galmap: red arm 2: %s" % rb[0][:160])
    # RED ARM 3: nv_gring's `inc ax` gone - the link holds the node, not
    # the node + 1: a lane to the neighbour before it
    a = lst.label("nv_gring")
    seg = img[a:a + 64]
    k = seg.find(bytes([0x40, 0x8E]))         # inc ax / mov es, ...
    if check(k >= 0, "nv_gring's `inc ax` is where the red arm looks",
             "the red arm would patch nothing"):
        red = bytearray(img)
        red[a + k] = 0x90
        rs = Map2(bytes(red), text, lst)
        rs.call(K["RRV_INIT"])
        rb, _ = ring(rs, seeds[:2])
        check(rb, "RED ARM: a ring that writes the node, not the node + 1, DIFFERS from gate_node",
              "if not, the ring arm compares nothing")
        if rb:
            print("t_regulus_galmap: red arm 3: %s" % rb[0][:160])
    print("t_regulus_galmap: %d map cases, %d ring and dock cases, %d gate entries in %.0f s"
          % (n, rn, xn, time.time() - t0))
    done("t_regulus_galmap")


if __name__ == "__main__":
    main()
