#!/usr/bin/env python3
"""regulusmsnlog - Regulus Run's MISSIONS LOG PAGE and MARKS (REGULUS-SPEC
24.13, wave M3; the row `regulus-mission-log`) played on the emulated XT -
CGA, Hercules and VGA in turn (--machine: one). A NEW RUN (its seed premise()'s
pick, tests/regulusseed.py; `--pick-only` prints it) docked at home, LEAVE,
the zones calmed; then the RUN block's log written as two accepted missions
would leave it - slot 0 THE SPARE PUMP in this system (IN SYSTEM, its POI
RESOLVED, a crate in the hold), slot 2 WANTED: 1 PIRATE two nodes on (3
lanes, its place an ordinal); STANDING poked to one faction a band. The glass is READ BACK: every 8 x 8 cell the
page puts decoded against TABLES' own glyphs, its ground the row's commonest
colour (the selection's inverse row reads the same), and compared with
tools/rrmsn.py's entry_rows and standing_rows (Concept A, 24.13.1-2):

  1. L in flight: mode MAP, the page - `MISSIONS 2/6   DONE 0`, each
     entry's three rows (the NAME, the faction flush right; `> DELIVER TO
     <POI>` with `HERE`, `> HUNT IN <SYSTEM>` with `2 JUMPS`; `STAY IN
     SYSTEM` - its cells HOT, read as their own ground - `CARGO ABOARD`,
     `STEP 1 OF 2  EXPIRES IN 3` and the pay), the first selected
     (inverse), the STANDING strip (every band, HOSTILE and BARRED HOT),
     the keys row `ENTER MAP   DEL ABANDON   ESC BACK`;
  2. Down: the selection on the second entry - its rows inverse, the
     first's not;
  3. Enter: the GALAXY map, its selection the entry's target node, the
     target ringed by the site's diamond (HOT pixels at its points);
  4. MERIDIAN's standing poked BARRED; L on the galaxy map: the page
     again, the strip's band changed (after Y); Up; Del: the keys row reads
     `ABANDON? Y/N`; Y: slot 0 freed, its crate swept out of the hold, the
     page `MISSIONS 1/6`;
  5. Esc: back to the galaxy map (where L came from); Esc: SYSTEM; M: the
     SYSTEM map - no POI marked `!` (slot 0's target abandoned); the log
     written again: M - its target POI's row starts with `!`, no other;
     (2026-12-11) and DRAWS the galaxy map's target diamond round it: the
     glass with the target and without it differ by those 8 points round
     exactly one centre (nv_mtgt, nv_g_tgt);
  6. slot 2 moved into THIS system, its place resolved; L on the system
     map: slot 0 reads `> DELIVER TO <POI>`, slot 2 `> HUNT AT <POI>` with
     `HERE` (the POIs' names off STATE's own name table); Enter: the
     SYSTEM map, not the galaxy map, its choice on that POI (nv_mwant ->
     nv_mcho); L, Esc: the system map again;
  7. (24.13.2, 2026-12-12) a FULL log, the player's six and the END
     MISSION's slot 6: L - `MISSIONS 6/6`, the six entries at rows 2..19,
     the END MISSION's `> VERB` row alone at row 1, row 20 blank, and the
     STANDING strip over the keys on a 25-row screen too; Up from the
     first entry: row 1 inverse;
  8. (24.13.3, 2026-12-13) Down, Down: the moves INVERT the rows in place
     (nv_lflip, nv_pinv) - the END MISSION's row, entry 0 with its STAY IN
     SYSTEM span, entry 1 - and the glass equals the page put whole (Esc,
     L) byte for byte.

BREAK IT ON PURPOSE (2026-12-11's parts; a rebuilt SCR, no switch): nv_mtgt's
`call nv_ltgt` made `stc`-less (no diamond) fails 5's ring; nv_klog's
`cmp al, [es:RRST_RUN + RRRN_NODE]` against any other byte sends Enter to
the galaxy map and fails 6; nv_lent's hint dropped fails 1's row; (Concept A) the strip's HOT test
(`cmp ah, MS_BANDHOT`) made `MS_BANDHOT + 1` fails 1's strip (HOSTILE not
HOT); nv_lent's `cmp al, ML_PLAYER` against any other slot puts the END
MISSION as three rows at 20..22 over the strip and fails 7; nv_lfr's
NVC_HOT made NVC_VAL (the hot span XORed as the row) fails 8 on CGA and
VGA (a 1bpp card's HOT is its VAL: there the two are one XOR).

MSNLOGRED=1 is the red arm: slot 2's entry written with ML_SET 0 (free) -
the page reads `MISSIONS 1/6` and step 1 FAILS. MSNSHOTS=dir keeps the
glass (the row's own: build/regulus-proto/missions/ when unset).

    python3 tests/regulusmsnlog.py [--machine os8088_xt_vga|..._cga_gla|..._herc_gla]

Hercules is read off the card's page 0 (B0000), not the rendered frame:
MartyPC's Hercules raster crops the left edge, and the page starts there.
"""
import os
import re
import struct
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(HERE, "unit"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusseed as RSD                                   # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as MS                                          # noqa: E402
import rrprobe                                              # noqa: E402
import rrfac                                                # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
GSEED = 0x2A17                      # (premise(): the model's pick)
MLOG = K["RRST_RUN"] + K["RRRN_MLOG"]
HOLD = K["RRST_RUN"] + K["RRRN_HOLD"]
FAILS = []
SCR = "build/rrscr.lst"


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusmsnlog: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("MSNSHOTS") or os.path.join(ROOT, "build", "regulus-proto", "missions")
    os.makedirs(d, exist_ok=True)
    wd, ht, data = m.fbuf(0)
    M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def premise(need=("THE SPARE PUMP", "WANTED: 1 PIRATE")):
    """the pool's MISSIONS headers - at the BUILD's least machine's budget,
    every card's (REGULUS-SPEC 23.19.4). The missions' sets are content
    groups (23.19), so the SEED IS CHOSEN: the first from 2A17
    (tests/regulusseed.py) whose roll loads every group holding `need` (the
    missions the row writes into the log), whose home system has a POI 1
    and a node two lanes from home (slot 2's target) -> the galaxy,
    {name: pool index}; GSEED set"""
    global GSEED

    def ok(s):
        return (s.rolls_msn(*need) and len(s.pois) > 2
                and 2 in G.hops(s.g, s.home).values()) and s.headers()
    sd, out = RSD.pick(ok, "regulus-mission-%s" % ("site" if "THE DRY FEAST" in need
                                                    else "log"))
    GSEED = sd.gs
    return sd.g, out


def log_bytes(entries):
    b = bytearray(MS.ML_SIZE * MS.LOG_N)
    for k, e in entries.items():
        o = k * MS.ML_SIZE
        b[o:o + 8] = bytes([e["set"], e["hdr"], e["state"], e["gnode"], e["gpoi"], e["tnode"],
                            e["tpoi"], e["lanes"]])
        struct.pack_into("<H", b, o + MS.ML_PAY, e["pay"])
    return bytes(b)


def want_rows(g, names, entries, hdr_type, here, hint=None):
    """rrmsn.entry_rows (24.13.1, Concept A) for the entries, as the page
    puts them - (row1, row2, row3, hot); hint {slot: POI name}: an entry in
    HERE's system whose place is known reads `> VERB AT|TO POI`, else
    `> VERB IN|TO SYSTEM`; the right field HERE or n JUMPS (rrgal.hops)"""
    hops = G.hops(g, here)
    out = []
    for k in sorted(entries):
        e = entries[k]
        nm = next(n for n, pi in names.items() if pi == e["hdr"])
        t, steps = hdr_type[nm]
        known = bool(hint and k in hint and e["tnode"] == here)
        out.append(MS.entry_rows(e, nm, t, steps,
                                 rrfac.FACTIONS[g["nodes"][e["gnode"]]["faction"]]["word"],
                                 hint[k] if known else g["nodes"][e["tnode"]]["name"], known,
                                 hops.get(e["tnode"])))
    return out


LW = 40     # the page's rows: NV_LW cells from the left (rrscrm.inc)


class Glass(object):
    """the screen read back as 8 x 8 cells against TABLES' glyphs"""
    def __init__(self, m, p):
        self.m, self.p = m, p
        tb = p.block()["segs"]["TABLES"] << 4
        raw = bytes(m.read(tb + K["RR_GLYPH_OFF"], 512))
        self.glyph = {raw[8 * i:8 * i + 8]: chr(32 + i) for i in range(64)}
        seg = p.block()["slots"]["M3"][0]
        ctx = RG.label_off(SCR, "rr_ctx")
        geo = bytes(m.read((seg << 4) + ctx + K["RRC_GEOM"] + K["RRG_SW"], 4))
        self.sw, self.sh = struct.unpack("<HH", geo)

    def grab(self):
        if self.sw == 720:
            # HERCULES: the card's page 0 (B0000, four banks of 90-byte rows),
            # not the rendered frame - MartyPC's Hercules raster crops the
            # left edge, and the page's columns 0 and 1 would read as gone
            self.vram = bytes(self.m.read(0xB0000, 0x8000))
            return
        self.vram = None
        self.w, self.h, self.data = self.m.fbuf(0)
        self.kx, self.ky = self.w // self.sw, self.h // self.sh

    def px(self, x, y):
        if self.vram is not None:
            b = self.vram[(y & 3) * 0x2000 + (y >> 2) * 90 + (x >> 3)]
            return b"\xff\xff\xff" if b & (0x80 >> (x & 7)) else b"\0\0\0"
        o = 3 * ((y * self.ky) * self.w + x * self.kx)
        return bytes(self.data[o:o + 3])

    def row(self, r, y0=None, cols=None, hot=False):
        """the text of screen row r (pixel row y0 if given) -> (text,
        inverse); hot: (text, inverse, the cells whose OWN ground is not
        the row's - nv_lrow's HOT spans, 24.13.1)"""
        y0 = 8 * r if y0 is None else y0
        cols = cols or LW
        paper = Counter(self.px(x, y) for y in range(y0, y0 + 8)
                        for x in range(0, 8 * cols)).most_common(1)[0][0]
        s, hc = "", []
        for c in range(cols):
            # the cell's ground: the row's if a glyph reads on it, else the
            # cell's other colour (a HOT span's reversed cell)
            cols_ = Counter(self.px(8 * c + i, y0 + j) for i in range(8) for j in range(8))
            ch = "#"
            for cp in [paper] + [k for k, _n in cols_.most_common() if k != paper]:
                g = bytes(sum(0x80 >> i for i in range(8)
                              if self.px(8 * c + i, y0 + j) != cp) for j in range(8))
                if g in self.glyph:
                    ch = self.glyph[g]
                    if cp != paper:
                        hc.append(c)
                    break
            s += ch
        if hot:
            return s.rstrip(), paper != b"\0\0\0", hc
        return s.rstrip(), paper != b"\0\0\0"


def scr(m, p, pat, n=1):
    seg = p.block()["slots"]["M3"][0]
    return bytes(m.read((seg << 4) + RG.bss_off(SCR, pat), n))


def poke_log(m, p, entries, crate):
    seg = p.block()["segs"]["STATE"]
    m.pause()
    try:
        m.write((seg << 4) + MLOG, log_bytes(entries))
        if crate:
            hold = bytes(m.read((seg << 4) + HOLD, 64))
            k = next(i for i in range(0, 64, 2) if hold[i] == 0)
            m.write((seg << 4) + HOLD + k, bytes([MS.I_MSN0, 1]))
    finally:
        m.run()


def stand_block(m, p):
    return RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_MSN"], MS.MSN_BYTES)


def page(gl, tag, what, nwant, rows, sel, strip=None, end=None):
    """the page read back: the title, each entry's three rows (row 3's HOT
    cells: STAY IN SYSTEM's 2..15, 24.13.1), the keys row - and (24.13.2)
    the STANDING strip over the keys equal to rrmsn.standing_rows(strip),
    its HOSTILE and BARRED bands the HOT cells. end: the END MISSION's rows
    (slot 6) - its `> VERB` row ALONE at row 1 (2026-12-12), the selection
    when sel is len(rows); None: row 1 blank"""
    gl.grab()
    title = gl.row(0)[0]
    check(title == "MISSIONS %d/6   DONE 0" % nwant, "%s: %s: the title %r" % (tag, what, title))
    got, inv = gl.row(1)
    want = end[1].rstrip() if end else ""
    check(got == want and inv == bool(end and sel == len(rows)),
          "%s: %s: row 1 (the END MISSION's) reads %r%s (want %r%s)"
          % (tag, what, got, " INVERSE" if inv else "", want,
             " INVERSE" if end and sel == len(rows) else ""))
    if end:
        got, inv = gl.row(2 + 3 * len(rows))
        check(got == "" and not inv, "%s: %s: the row under the last entry %r (want blank: "
              "the END MISSION is row 1's)" % (tag, what, got))
    for k, wr in enumerate(rows):
        for j, want in enumerate(wr[:3]):
            got, inv, hc = gl.row(2 + 3 * k + j, hot=True)
            hw = list(range(2, 16)) if j == 2 and wr[3] else []
            check(got == want.rstrip() and inv == (k == sel) and hc == hw,
                  "%s: %s: entry %d row %d reads %r%s hot %r (want %r%s hot %r)"
                  % (tag, what, k, j, got, " INVERSE" if inv else "", hc, want,
                     " INVERSE" if k == sel else "", hw))
    kr = gl.sh // 8 - 1
    keys = gl.row(kr)[0]
    if strip is not None:
        for i, (want, spans) in enumerate(MS.standing_rows(strip)):
            got, inv, hc = gl.row(kr - 3 + i, hot=True)
            hw = [c for a, b in spans for c in range(a, b)]
            check(got == want and not inv and hc == hw,
                  "%s: %s: standing row %d reads %r hot %r (want %r hot %r)"
                  % (tag, what, i, got, hc, want, hw))
    print("regulusmsnlog: %s: %s: %r / %s / %s / %r" % (
        tag, what, title, [gl.row(2 + i)[0] for i in range(3 * len(rows))],
        [gl.row(kr - 3 + i)[0] for i in range(3)], keys), flush=True)
    return keys


def poke_stand(m, p, st):
    """STANDING (RRRN_STAND, 24.10) written: {faction 1..6: signed}"""
    seg = p.block()["segs"]["STATE"]
    m.pause()
    try:
        for f, v in st.items():
            m.write((seg << 4) + K["RRST_RUN"] + K["RRRN_STAND"] + f - 1, bytes([v & 0xFF]))
    finally:
        m.run()


def marks(m, p, gl, npoi):
    """the system map's list: the rows whose name (at LY_MAPL, right of the
    picture) is marked `!` - the picture's own dots never read as `!X`"""
    gl.grab()
    ml0 = struct.unpack("<H", scr(m, p, r"mov \[nv_ml0\], bx", 2))[0]
    mpt = scr(m, p, r"mov \[nv_mpt\], al")[0]
    out = []
    for i in range(npoi):
        y = ml0 + i * mpt + (1 if mpt > 8 else 0)
        txt = "".join(gl.row(0, y0=y, cols=gl.sw // 8)[0])
        if re.search(r"![A-Z0-9]", txt):
            out.append(i)
    return out


TGT = ((0, -4), (-2, -2), (2, -2), (-4, 0), (4, 0), (-2, 2), (2, 2), (0, 4))


def lit(gl):
    """the glass's lit pixels (any colour but black; Hercules off page 0)"""
    gl.grab()
    if gl.vram is not None:
        return {(x, y) for y in range(gl.sh) for x in range(gl.sw)
                if gl.vram[(y & 3) * 0x2000 + (y >> 2) * 90 + (x >> 3)] & (0x80 >> (x & 7))}
    return {(x, y) for y in range(gl.sh) for x in range(gl.sw) if gl.px(x, y) != b"\0\0\0"}


def poiname(m, p, i):
    """POI i's name as nv_poiname reads it out of STATE's system record"""
    sy = RG.state_read(m, p, K["RRST_SYS"], 16)
    o = 16 + 16 * sy[3] + 8 * sy[4] + 16 * sy[5]
    idx = RG.state_read(m, p, K["RRST_SYS"] + 16 + 16 * i + 14, 1)[0]
    return bytes(RG.state_read(m, p, K["RRST_SYS"] + o + 8 * idx, 8)).split(b"\0")[0] \
        .decode("latin-1").rstrip()


ADAPTERS = ("os8088_5150_cga_gla", "os8088_5150_herc_gla", "os8088_xt_vga")


def one(machine):
    tag = "cga" if "cga" in machine else ("herc" if "herc" in machine else "vga")
    red = bool(os.environ.get("MSNLOGRED"))
    g, names = premise()
    SP, SH = RG._maps()
    gpoi = RSD.Seed(GSEED).station          # (the giver's POI: the home station)
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=GSEED, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)
        home = RG.run_block(m, p)[K["RRRN_NODE"]]
        npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
        hops = G.hops(g, home) if hasattr(G, "hops") else None
        far = next(n for n in range(len(g["nodes"])) if n != home and (
            hops is None or hops[n] == 2))
        tpoi = 1
        e0 = dict(set=3, hdr=names["THE SPARE PUMP"], state=1 | MS.MLS_RES | MS.MLS_CARGO,
                  gnode=home, gpoi=gpoi, tnode=home, tpoi=tpoi, lanes=MS.ML_INSYS, pay=220)
        e2 = dict(set=0 if red else 3, hdr=names["WANTED: 1 PIRATE"], state=1, gnode=home,
                  gpoi=gpoi, tnode=far, tpoi=3, lanes=3, pay=900)
        ents = {0: e0, 2: e2}
        poke_log(m, p, ents, crate=True)
        types = {mm["name"]: (MS.TYPE_IDS.get(mm["type"], 0), len(mm["steps"]))
                 for mm in E.MSN_BYNAME.values()}
        # (24.13.2) the strip's bands: TRUSTED, FRIENDLY, NEUTRAL, WARY,
        # HOSTILE (HOT), BARRED (HOT)
        poke_stand(m, p, {1: 5, 2: 2, 3: MS.REP_BAR, 4: -6, 5: 0, 6: -2})
        gl = Glass(m, p)
        hint = {0: poiname(m, p, tpoi)}
        # 1. L in flight
        NK.key(p, "KeyL", "L: the log page")
        p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the log page", 20.0)
        p.wait_ticks(10)
        shot(m, tag, "log-1")
        rows = want_rows(g, names, {0: e0, 2: e2}, types, home, hint)
        check(rows[0][1].endswith("HERE") and rows[1][1].endswith("2 JUMPS")
              and " IN " in rows[1][1], "%s: the model's rows %r" % (tag, rows))
        keys = page(gl, tag, "L in flight", 2, rows, 0, stand_block(m, p))
        check(keys == "ENTER MAP   DEL ABANDON   ESC BACK", "%s: the keys row %r" % (tag, keys))
        # 2. Down
        NK.key(p, "ArrowDown", "Down")
        p.wait_ticks(6)
        shot(m, tag, "log-2-down")
        page(gl, tag, "Down", 2, want_rows(g, names, {0: e0, 2: e2}, types, home, hint), 1)
        # 3. Enter: the galaxy map at the target, ringed
        NK.key(p, "Enter", "Enter: the galaxy map")
        p.wait_ticks(30)
        shot(m, tag, "log-3-galaxy")
        gsel = scr(m, p, r"mov \[nv_gsel\], al")[0]
        check(gsel == far, "%s: Enter: the galaxy map's selection %d (want the target %d)"
              % (tag, gsel, far))
        gl.grab()
        gk = scr(m, p, r"mov \[nv_gk\], al")[0]
        gox = struct.unpack("<H", scr(m, p, r"mov \[nv_gox\], bx", 2))[0]
        goy = struct.unpack("<H", scr(m, p, r"mov \[nv_goy\], cx", 2))[0]
        nd = RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_NODES"] + 8 * far, 2)
        cx, cy = (nd[0] << gk) + gox, (nd[1] << gk) + goy
        ring = sum(gl.px(cx + (dx << (gk + 1)), cy + (dy << (gk + 1))) != b"\0\0\0"
                   for dx, dy in ((0, -2), (-1, -1), (1, -1), (-2, 0), (2, 0), (-1, 1), (1, 1),
                                 (0, 2)))
        check(ring == 8, "%s: the target node %d ringed: %d of the diamond's 8 points lit"
              % (tag, far, ring))
        # 4. L on the galaxy map (MERIDIAN now BARRED: the strip's band
        # changes, HOT); Up; Del; Y
        poke_stand(m, p, {1: MS.REP_BAR - 2})
        NK.key(p, "KeyL", "L: the log page from the galaxy map")
        p.wait_ticks(10)
        NK.key(p, "ArrowUp", "Up")
        p.wait_ticks(4)
        NK.key(p, "Delete", "Del: abandon?")
        p.wait_ticks(4)
        gl.grab()
        shot(m, tag, "log-4-ask")
        ask = gl.row(gl.sh // 8 - 1)[0]
        check(ask == "ABANDON? Y/N", "%s: Del: the keys row %r" % (tag, ask))
        NK.key(p, "KeyY", "Y: abandon")
        p.wait_ticks(10)
        shot(m, tag, "log-5-abandoned")
        sb = stand_block(m, p)
        check(MS.standing_rows(sb)[0][1] == [(11, 17)], "%s: MERIDIAN poked BARRED: %r"
              % (tag, MS.standing_rows(sb)[0]))
        page(gl, tag, "abandoned", 1, want_rows(g, names, {2: e2}, types, home), 0, sb)
        lg = RG.state_read(m, p, MLOG, MS.ML_SIZE)
        hold = RG.state_read(m, p, HOLD, 64)
        check(lg == bytes(MS.ML_SIZE) and MS.I_MSN0 not in hold[0::2],
              "%s: Y: slot 0 %s, its crate %s (want freed, swept)"
              % (tag, lg.hex(), "swept" if MS.I_MSN0 not in hold[0::2] else "STILL HELD"))
        # 5. Esc, Esc; M: no mark; the log again; M: the mark
        NK.key(p, "Escape", "Esc: back to the galaxy map")
        p.wait_ticks(20)
        check(scr(m, p, r"mov byte \[nv_gal\], 1")[0] == 1 and p.block()["mode"] == K["RRMO_MAP"],
              "%s: Esc from the log: the galaxy map (where L came from)" % tag)
        NK.key(p, "Escape", "Esc: SYSTEM")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        NK.key(p, "KeyM", "M: the system map")
        p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the system map", 20.0)
        p.wait_ticks(20)
        got = marks(m, p, gl, npoi)
        check(got == [], "%s: no target in this system: marked %r" % (tag, got))
        a = lit(gl)
        NK.key(p, "Escape", "Esc: SYSTEM")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        poke_log(m, p, ents, crate=False)
        NK.key(p, "KeyM", "M: the system map")
        p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the system map", 20.0)
        p.wait_ticks(20)
        shot(m, tag, "log-6-sysmap")
        got = marks(m, p, gl, npoi)
        check(got == [tpoi], "%s: the system map marks %r with `!` (want POI %d alone)"
              % (tag, got, tpoi))
        b = lit(gl)                         # (a centre whose 8 points are all lit
        new = b - a                         # now and most of them NEW: a point can
        cen = sorted({(x - dx, y - dy) for (x, y) in new for dx, dy in TGT   # fall on a
                      if all((x - dx + ex, y - dy + ey) in b for ex, ey in TGT)  # neighbour
                      and sum((x - dx + ex, y - dy + ey) in new                 # lit before -
                              for ex, ey in TGT) >= 6})     # DUNOS's station beside it)
        check(len(cen) == 1, "%s: the target POI %d drawn with the target diamond: found round "
              "%r (want one centre)" % (tag, tpoi, cen))
        # 6. L on the system map: the in-system hint; slot 2 moved into THIS
        # system, its place resolved: `HUNT AT <POI>` and HERE (24.13.1);
        # Enter on slot 0: the SYSTEM map at the POI
        e2h = dict(e2, tnode=home, tpoi=2, state=1 | MS.MLS_RES)
        ents = {0: e0, 2: e2h}
        poke_log(m, p, ents, crate=False)
        hint[2] = poiname(m, p, 2)
        NK.key(p, "KeyL", "L: the log page from the system map")
        p.wait_ticks(10)
        gl.grab()
        check(gl.row(0)[0].startswith("MISSIONS"), "%s: L on the system map: the page" % tag)
        rows = want_rows(g, names, ents, types, home, hint)
        check(rows[1][1].startswith("> HUNT AT ") and rows[1][1].endswith("HERE"),
              "%s: the model's in-system HUNT %r" % (tag, rows[1][1]))
        page(gl, tag, "L on the system map", 2, rows, 0, stand_block(m, p))
        NK.key(p, "Enter", "Enter: in this system, the system map")
        p.wait_ticks(30)
        shot(m, tag, "log-7-enter-here")
        check(scr(m, p, r"mov byte \[nv_gal\], 1")[0] == 0 and p.block()["mode"] == K["RRMO_MAP"]
              and scr(m, p, r"mov \[nv_mcho\], al")[0] == tpoi,
              "%s: Enter on an entry in this system: nv_gal %d, the choice %d (want the SYSTEM "
              "map, 0, at POI %d)" % (tag, scr(m, p, r"mov byte \[nv_gal\], 1")[0],
                                      scr(m, p, r"mov \[nv_mcho\], al")[0], tpoi))
        NK.key(p, "KeyL", "L: the log page again")
        p.wait_ticks(10)
        NK.key(p, "Escape", "Esc: back to the system map")
        p.wait_ticks(20)
        check(scr(m, p, r"mov byte \[nv_gal\], 1")[0] == 0 and p.block()["mode"] == K["RRMO_MAP"],
              "%s: Esc: the system map again" % tag)
        # 7. (24.13.2, 2026-12-12) a FULL log - the player's six and the END
        # MISSION's slot 6: seven entries, and the STANDING strip still fits
        # a 25-row screen (the END MISSION one row, at row 1); Up from the
        # first entry wraps to it
        full = {k: dict(e2, pay=100 + k) for k in range(6)}
        full[0] = dict(e2, pay=100, lanes=MS.ML_INSYS)     # (8.'s hot span)
        full[6] = dict(e2, pay=5000)
        poke_log(m, p, full, crate=False)
        NK.key(p, "KeyL", "L: the log page, full")
        p.wait_ticks(10)
        shot(m, tag, "log-8-full")
        wr = want_rows(g, names, full, types, home)
        page(gl, tag, "a full log", 6, wr[:6], 0, stand_block(m, p), end=wr[6])
        NK.key(p, "ArrowUp", "Up: the END MISSION")
        p.wait_ticks(6)
        shot(m, tag, "log-9-full-end")
        page(gl, tag, "a full log, the END MISSION selected", 6, wr[:6], 6,
             stand_block(m, p), end=wr[6])
        # 8. (24.13.3, 2026-12-13) a move INVERTS the two entries' rows where
        # they stand (nv_lflip), nothing put again: Down, Down - the END
        # MISSION's row, entry 0 with its STAY IN SYSTEM span, entry 1 - and
        # the glass equals the page put whole (Esc, L) pixel for pixel
        NK.key(p, "ArrowDown", "Down: entry 0")
        p.wait_ticks(6)
        NK.key(p, "ArrowDown", "Down: entry 1")
        p.wait_ticks(6)
        gl.grab()
        flipped = gl.vram if gl.vram is not None else gl.data
        page(gl, tag, "a full log, Down twice", 6, wr[:6], 1, stand_block(m, p), end=wr[6])
        NK.key(p, "Escape", "Esc: back to the system map")
        p.wait_ticks(20)
        NK.key(p, "KeyL", "L: the page whole, entry 1 selected")
        p.wait_ticks(10)
        gl.grab()
        whole = gl.vram if gl.vram is not None else gl.data
        nd = sum(1 for a, b in zip(flipped, whole) if a != b)
        check(nd == 0, "%s: the moves' inverted rows differ from the page put whole in %d "
              "bytes of the glass (24.13.3: nv_lflip's XOR is not the inverse look)" % (tag, nd))


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    machines = ([sys.argv[sys.argv.index("--machine") + 1]] if "--machine" in sys.argv
                else ADAPTERS)
    if RSD.pick_only():
        premise()
        sys.exit(0)
    for machine in machines:
        one(machine)
    if FAILS:
        print("regulusmsnlog: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusmsnlog: OK - %s: the log page read back as rrmsn.log_rows, the selection "
          "inverse, Enter at the target ringed, Del/Y abandoned and swept, `!` and the target "
          "diamond on the system map, Enter in this system the system map at the POI"
          % ", ".join(m.split("_")[2] for m in machines))


if __name__ == "__main__":
    main()
