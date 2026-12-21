#!/usr/bin/env python3
"""regulusmsite - Regulus Run's MISSION SITES on the SYSTEM MAP (REGULUS-SPEC
24.4.5 and 24.13, `RR_ABI` 150; the row `regulus-mission-site`) on the
emulated XT - CGA, Hercules and VGA in turn (--machine: one).

A NEW RUN (its seed regulusmsnlog.premise's pick: THE DRY FEAST's group
rolled) docked at home, LEAVE, the zones calmed; then the RUN block
written as accepting THE DRY FEAST here would leave it (rrmsn.Run.site_make):
run-time site record 2 - HERE's node, SK_MSN KNOWN, the holder, slot 0, the
corvette (28) as its model - slot 0's step 1 `MLS_SITE | MLS_RES` with
ML_TPOI 2, and the link's RRSL_SITE asking RRSIQ_SHOW. Then:

  1. NAV's next tick appends it: RRST_SYS one POI longer, the last a WRECK
     POI with site byte 12, id 82h and model 28;
  2. M: the SYSTEM map's list marks that POI, and only it, with `!`; the
     map draws it as the FILLED diamond (its centre and four inner points
     lit inside the ring) - read back off the glass;
  1b. (RR_ABI 169) the POI NAMED by its model: CORVETTE, never MISSION;
  3. Esc, L, Del, Y: the mission ABANDONED - ms_end releases its site: the
     POI SPENT in HERE's record, the record HELD (SK_MSN | SPENT << 6:
     HERE still has its POI) till the next entry;
  3b. HERE made again mid-visit (21.15.5's in_resolve, poked as a `learn`
     leaves it): the POI back in its place, SPENT, its name kept - the
     owner's "+NPW[???" (2026-12-12) was this remake dropping it;
  4. M: no `!`; the diamond open again (its centre dark, the ring kept);
     the list's row for the site reads its name off the glass.
  5. (REGULUS-SPEC 17.12.1.5, 17.12.1.6) Down to a station, Right: its
     short scan's page 2/3, the SERVICES - every pixel the key changes lies
     in the column - then every POI of HERE (Down round the list) and every
     page it has (Right round them: a station's scan, SERVICES and PRICES,
     a settled planet's scan and PRICES, the rest the scan alone, no mark)
     reads rrnav's map_page_mark, map_services and map_prices off the glass
     (the small 4 x 6 font on the 320-wide cards, TABLES' 8 x 8 on
     Hercules); Left: the page before. Each page's first sight is kept, the
     glass (<tag>-mpage-<page>.png) and the column (<tag>-mpage-<page>-
     <poi>.png). MPRICERED=1: the reference one POI on - it must FAIL.

The fill is found as the pixels lit before the release and dark after it,
so no map geometry is assumed. MSITERED=1 is the red arm: the record
written as kind 11 (RICH ROCK), an ordinary site - no `!`, no fill, and the
row FAILS. MSNSHOTS=dir keeps the glass (build/regulus-proto/missions/ when
unset).

    python3 tests/regulusmsite.py [--machine os8088_xt_vga|..._cga_gla|..._herc_gla]
"""
import os
import struct
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(HERE, "unit"))
import os88ui                                               # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusmsnlog as L                                   # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrmsn as MS                                          # noqa: E402
import rrnav as N                                           # noqa: E402
import rrsite as S                                          # noqa: E402
from os88fixture import need                                # noqa: E402

K = L.K
SITES = K["RRST_RUN"] + K["RRRN_SITES"]
FAILS = L.FAILS
PLUS = ((0, 0), (0, -1), (-1, 0), (1, 0), (0, 1))
RING = ((0, -2), (-1, -1), (1, -1), (-2, 0), (2, 0), (-1, 1), (1, 1), (0, 2))


def lit(gl):
    gl.grab()
    if gl.vram is not None:
        return {(x, y) for y in range(gl.sh) for x in range(gl.sw)
                if gl.vram[(y & 3) * 0x2000 + (y >> 2) * 90 + (x >> 3)] & (0x80 >> (x & 7))}
    return {(x, y) for y in range(gl.sh) for x in range(gl.sw) if gl.px(x, y) != b"\0\0\0"}


def poke(m, p, red, home, fac, pi):
    st = p.block()["segs"]["STATE"] << 4
    r = 2
    seed = MS.msite_seed(L.GSEED, home, 1, 0, 28)
    kind = S.K_RICH if red else S.K_MSN
    rec = struct.pack("<BBBBH", home, kind | S.ST_KNOWN << 6, fac, 0, seed)
    ent = dict(set=3, hdr=pi, state=1 | MS.MLS_SITE | MS.MLS_RES, gnode=home,
               gpoi=L.RSD.Seed(L.GSEED).station,
               tnode=home, tpoi=r, lanes=5, pay=150)
    m.pause()
    try:
        m.write(st + SITES + S.GEN_BYTES + r * S.RT_BYTES, rec)
        m.write(st + L.MLOG, L.log_bytes({0: ent}))
        m.write((p.block()["segs"]["SCENE"] << 4) + K["RRSL"] + K["RRSL_SITE"],
                bytes([K["RRSIQ_SHOW"], 0]))
    finally:
        m.run()


def sysmap(p, tag, what):
    NK.key(p, "KeyM", "M: the system map (%s)" % what)
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the system map", 20.0)
    p.wait_ticks(20)


def one(machine):
    tag = "cga" if "cga" in machine else ("herc" if "herc" in machine else "vga")
    red = bool(os.environ.get("MSITERED"))
    g, names = L.premise(("THE DRY FEAST",))
    SP, SH = RG._maps()
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=L.GSEED, docked=True):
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
        poke(m, p, red, home, g["nodes"][home]["faction"], names["THE DRY FEAST"])
        p.wait_ticks(10)
        # 1. appended
        sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (npoi + 1))
        poi = sy[16 + 16 * npoi:32 + 16 * npoi]
        check = L.check
        check(sy[3] == npoi + 1 and poi[9] == S.K_MSN and poi[11] == 0x82 and poi[8] == 28,
              "%s: the MISSION SITE appended at HERE: %d POIs (want %d), the last's site byte "
              "%02X id %02X model %d (want 0C 82 28)" % (tag, sy[3], npoi + 1, poi[9], poi[11],
                                                        poi[8]))
        nm = L.poiname(m, p, npoi)
        if not red:     # (RR_ABI 169, 24.4.5: named by its model, never MISSION)
            check(nm == S.msn_name(28), "%s: the site's POI named %r (want %r)"
                  % (tag, nm, S.msn_name(28)))
        # 2. the map: `!` and the filled diamond
        gl = L.Glass(m, p)
        sysmap(p, tag, "a live mission site")
        L.shot(m, tag, "msite-1-live")
        got = L.marks(m, p, gl, npoi + 1)
        check(got == [npoi], "%s: the system map marks %r with `!` (want the site, POI %d, alone)"
              % (tag, got, npoi))
        a = lit(gl)
        # 3. abandoned: released, spent
        NK.key(p, "Escape", "Esc: SYSTEM")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        NK.key(p, "KeyL", "L: the log page")
        p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the log page", 20.0)
        p.wait_ticks(10)
        NK.key(p, "Delete", "Del: abandon?")
        p.wait_ticks(4)
        NK.key(p, "KeyY", "Y: abandon")
        p.wait_ticks(10)
        NK.key(p, "Escape", "Esc: back to flight")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(6)
        sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (npoi + 1))
        rt = RG.state_read(m, p, SITES + S.GEN_BYTES + 2 * S.RT_BYTES, 2)
        held = S.K_MSN | S.ST_SPENT << 6
        check(sy[16 + 16 * npoi + 9] == S.K_MSN | S.SITEF_SPENT and rt[1] == held,
              "%s: abandoned: the POI's site byte %02X (want 8C, SPENT), the record's kind "
              "byte %02X (want %02X, HELD while HERE has it: RR_ABI 169)"
              % (tag, sy[16 + 16 * npoi + 9], rt[1], held))
        # 3b. (the owner's "+NPW[???", 2026-12-12) HERE made again mid-visit -
        # in_resolve, as a `learn` in the site's talk asks it: the released
        # site's POI comes back where it was, SPENT, still named
        st = p.block()["segs"]["STATE"] << 4
        other = (home + 1) % len(g["nodes"])
        m.pause()
        try:
            o = st + K["RRST_RUN"] + K["RRRN_INTEL"] + other
            m.write(o, bytes([m.read(o, 1)[0] | K["RRIN_PEND"]]))
            m.write((p.block()["segs"]["SCENE"] << 4) + K["RRSL"] + K["RRSL_INTEL"], b"\1")
        finally:
            m.run()
        p.wait(lambda d: not RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_INTEL"] + other, 1)[0]
               & K["RRIN_PEND"], "in_resolve: the pending node made", 20.0)
        p.wait_ticks(4)
        sy = RG.state_read(m, p, K["RRST_SYS"], 16 + 16 * (npoi + 1))
        nm2 = L.poiname(m, p, npoi) if sy[3] > npoi else None
        check(sy[3] == npoi + 1 and sy[16 + 16 * npoi + 9] == S.K_MSN | S.SITEF_SPENT
              and nm2 == nm,
              "%s: HERE made again (in_resolve): %d POIs (want %d), POI %d's site byte %02X "
              "(want 8C) named %r (want %r)" % (tag, sy[3], npoi + 1, npoi,
                                               sy[16 + 16 * npoi + 9], nm2, nm))
        # 4. the map again: no `!`, the diamond open
        sysmap(p, tag, "the site released")
        L.shot(m, tag, "msite-2-spent")
        got = L.marks(m, p, gl, npoi + 1)
        check(got == [], "%s: released: marked %r (want none)" % (tag, got))
        ml0 = struct.unpack("<H", L.scr(m, p, r"mov \[nv_ml0\], bx", 2))[0]
        mpt = L.scr(m, p, r"mov \[nv_mpt\], al")[0]
        row = gl.row(0, y0=ml0 + npoi * mpt + (1 if mpt > 8 else 0), cols=gl.sw // 8)[0]
        check(nm in row, "%s: the map's list reads %r on the site's row (want %r) - off the "
              "glass, after the remake" % (tag, row, nm))
        b = lit(gl)
        gone = a - b
        cen = [(x, y) for (x, y) in gone
               if all((x + dx, y + dy) in a for dx, dy in PLUS + RING)
               and all((x + dx, y + dy) in b for dx, dy in RING)
               and (x, y) not in b]
        check(len(cen) == 1, "%s: the FILLED diamond (lit inside a ring that stays, dark once "
              "released) found at %r (want one place)" % (tag, cen))
        print("regulusmsite: %s: POI %d, `!` before, none after, the fill at %r"
              % (tag, npoi, cen), flush=True)
        # 5. (17.12.1.5) THE PRICES PAGE: Right, the short scan's second page
        prices(m, p, gl, tag)


def column(m, p, gl):
    """the short scan's column, off SCR: (x0 px, the first line's row, the
    pitch, the lines, cell px, glyph rows' offset, cells, LY_LW, small)"""
    ly = struct.unpack("<H", L.scr(m, p, r"mov si, \[nv_ly\]", 2))[0]
    seg = p.block()["slots"]["M3"][0]
    lw = lambda o: struct.unpack("<H", bytes(m.read((seg << 4) + ly + o, 2)))[0]
    small, pt, lbw, mapl = lw(12), lw(14), lw(40), lw(62)
    ml0 = struct.unpack("<H", L.scr(m, p, r"mov \[nv_ml0\], bx", 2))[0]
    mpt = L.scr(m, p, r"mov \[nv_mpt\], al")[0]
    npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
    y0 = ml0 + (npoi + 4) * mpt
    n = max(0, (gl.sh - 9 - y0) // pt)
    cw = 4 if small else 8
    return 8 * mapl, y0, pt, n, cw, 0 if small else 1, (gl.sw - 8 * mapl) // cw, lbw, bool(small)


def sglyphs(m, p):
    """the small font (nv_sfont: 3 bytes a glyph, two rows of nibbles a byte)
    -> {6 rows of 4 bits: character}"""
    seg = p.block()["slots"]["M3"][0]
    raw = bytes(m.read((seg << 4) + RG.label_off(L.SCR, "nv_sfont"), 3 * 67))
    out = {}
    for i in range(67):
        rows = []
        for b in raw[3 * i:3 * i + 3]:
            rows += [b >> 4, b & 15]
        ch = chr(32 + i) if i < 64 else ("." if i == 66 else "?")
        out.setdefault(tuple(rows), ch)
    return out


def creadline(gl, x0, y, cw, ncell, sg):
    """one line of the column read back, cell by cell (cw 4: the small font,
    6 rows; 8: TABLES' 8 x 8)"""
    rh = 6 if cw == 4 else 8
    paper = Counter(gl.px(x, yy) for yy in range(y, y + rh)
                    for x in range(x0, x0 + cw * ncell)).most_common(1)[0][0]
    s = ""
    for c in range(ncell):
        rows = tuple(sum((1 << (cw - 1 - i)) for i in range(cw)
                         if gl.px(x0 + cw * c + i, y + j) != paper) for j in range(rh))
        if cw == 4:
            s += sg.get(rows, "#")
        else:
            s += gl.glyph.get(bytes(rows), "#")
    return s.rstrip()


def readpage(m, p, gl, sg):
    x0, y0, pt, n, cw, r0, cells, lbw, small = column(m, p, gl)
    gl.grab()
    return [creadline(gl, x0, y0 + k * pt + r0, cw, cells, sg) for k in range(n)]


PGNAME = ("scan", "services", "prices")


def want_page(m, p, gl, poi, kind):
    """the column as rrnav says: the NAME line's mark (map_page_mark over the
    POI's map_pages), then the SERVICES (map_services) or the PRICES
    (map_prices) of the RUN block and RRST_SYS, the rest blank; the scan
    page its NAME line alone (its fields are the scan's: 17.12.1.1)"""
    x0, y0, pt, n, cw, r0, cells, lbw, small = column(m, p, gl)
    run = RG.state_read(m, p, K["RRST_RUN"], K["RRRN_SIZE"])
    sysb = RG.state_read(m, p, K["RRST_SYS"], 512)
    pages = N.map_pages(run, sysb, poi)
    kind = N.map_shown(kind, pages)
    out = [(" " + N.map_page_mark(L.poiname(m, p, poi), pages.index(kind), cells,
                                  len(pages))).rstrip()]
    if kind:
        body = N.map_services(run, sysb, poi) if kind == N.MP_SVC else N.map_prices(run, sysb, poi)
        for w, v in body:
            out.append((" " + v) if w is None else ((" " + w).ljust(lbw) + v).rstrip())
        out = out[:n] + [""] * (n - len(out))
    return out[:n], run, sysb, pages, kind


def lit_set(gl):
    gl.grab()
    if gl.vram is not None:
        return {(x, y) for y in range(gl.sh) for x in range(gl.sw)
                if gl.vram[(y & 3) * 0x2000 + (y >> 2) * 90 + (x >> 3)] & (0x80 >> (x & 7))}
    return {(x, y, gl.px(x, y)) for y in range(gl.sh) for x in range(gl.sw)
            if gl.px(x, y) != b"\0\0\0"}


def crop(m, gl, tag, name, x0, y0, y1):
    """the column's crop, three times its size, as a PNG beside the shots"""
    d = os.environ.get("MSNSHOTS") or os.path.join(ROOT, "build", "regulus-proto", "missions")
    os.makedirs(d, exist_ok=True)
    gl.grab()
    w, h, z = gl.sw - x0, y1 - y0, 3
    out = bytearray()
    for y in range(y0, y1):
        row = bytearray()
        for x in range(x0, gl.sw):
            row += gl.px(x, y) * z
        out += bytes(row) * z
    path = os.path.join(d, "%s-%s.png" % (tag, name))
    L.M.write_png_rgb(path, w * z, h * z, bytes(out))
    print("regulusmsite: %s: the crop %s" % (tag, path), flush=True)


def prices(m, p, gl, tag):
    """(17.12.1.5, 17.12.1.6) on the open system map: Down to a STATION, Right
    turns its short scan to page 2/3, the SERVICES - the column alone
    changes - then every POI of HERE (Down round the list) and every page it
    has (Right round them: a station's SCAN, SERVICES, PRICES, a settled
    planet's SCAN and PRICES, anything else its SCAN alone, no mark) read
    rrnav's map_page_mark / map_services / map_prices off the glass; Left:
    the page before. Each page's first sight is kept, the whole glass
    (<tag>-mpage-<page>.png) and the column (<tag>-mpage-<page>-<poi>.png).
    MPRICERED=1: the reference one POI on - it must FAIL"""
    check = L.check
    red = bool(os.environ.get("MPRICERED"))
    sg = sglyphs(m, p)
    x0, y0, pt, n, cw, r0, cells, lbw, small = column(m, p, gl)
    mcho = lambda: L.scr(m, p, r"mov \[nv_mcho\], al")[0]
    mpg = lambda: L.scr(m, p, r"mov \[nv_mpg\], cl")[0]
    npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
    sysb = RG.state_read(m, p, K["RRST_SYS"], 512)
    for _ in range(npoi):                       # to a station
        if sysb[16 + 16 * mcho() + 5] == N.K_STATION:
            break
        NK.key(p, "ArrowDown", "Down: to a station")
        p.wait_ticks(8)
    before = lit_set(gl)
    k0 = mpg()
    NK.key(p, "ArrowRight", "Right: the next page")
    p.wait_ticks(12)
    after = lit_set(gl)
    moved = {q[:2] for q in before ^ after}
    out = [q for q in moved if q[0] < x0 or q[1] < y0 - 1]
    check(moved and not out, "%s: Right redraws the short scan's column alone: %d pixels changed, "
          "%d outside x >= %d, y >= %d (want none: %r)" % (tag, len(moved), len(out), x0, y0,
                                                          sorted(out)[:4]))
    check(mpg() == N.map_turn(k0, (0, 1, 2), True), "%s: Right at a station: page %d (want %d)"
          % (tag, mpg(), N.map_turn(k0, (0, 1, 2), True)))
    seen = dict(market=0, lines=0, services=0, pages=0)
    shot = set()
    for k in range(npoi):
        poi = mcho()
        _, _, _, pages, _ = want_page(m, p, gl, poi, 0)
        for _ in range(len(pages)):
            kind = N.map_shown(mpg(), pages)
            got = readpage(m, p, gl, sg)
            want, run, sysb, _, _ = want_page(m, p, gl, (poi + 1) % npoi if red else poi, kind)
            if not red or k == 0:
                cmpw = want if kind else want[:1]
                check((got if kind else got[:1]) == cmpw, "%s: POI %d's %s page reads %r (want %r)"
                      % (tag, poi, PGNAME[kind], got, cmpw))
            seen["pages"] += 1
            seen["lines"] += len(got)
            seen["services"] += kind == N.MP_SVC
            if kind == N.MP_PRICE and N.map_prices(run, sysb, poi)[0][0] is not None:
                seen["market"] += 1
            if kind not in shot and (kind != N.MP_PRICE or seen["market"]):
                shot.add(kind)
                L.shot(m, tag, "mpage-%s" % PGNAME[kind])
                crop(m, gl, tag, "mpage-%s-%d" % (PGNAME[kind], poi), x0, max(0, y0 - 2 * pt), gl.sh)
            if len(pages) > 1:
                NK.key(p, "ArrowRight", "Right: the next page")
                p.wait_ticks(12)
        NK.key(p, "ArrowDown", "Down: the next POI")
        p.wait_ticks(8)
    check(seen["market"] > 0 and seen["services"] > 0,
          "%s: a market's prices and a station's services among HERE's %d POIs (%r)"
          % (tag, npoi, seen))
    poi = mcho()
    _, _, _, pages, _ = want_page(m, p, gl, poi, 0)
    k0 = N.map_shown(mpg(), pages)
    NK.key(p, "ArrowLeft", "Left: the page before")
    p.wait_ticks(12)
    got = readpage(m, p, gl, sg)
    kl = N.map_turn(k0, pages, False) if len(pages) > 1 else k0
    want, _, _, _, _ = want_page(m, p, gl, poi, kl)
    check(got[:1] == want[:1], "%s: Left: the NAME line %r (want %r, the page before)"
          % (tag, got[:1], want[:1]))
    print("regulusmsite: %s: %d pages at %d POIs, %d markets, %d services pages, Left back"
          % (tag, seen["pages"], npoi, seen["market"], seen["services"]), flush=True)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    machines = ([sys.argv[sys.argv.index("--machine") + 1]] if "--machine" in sys.argv
                else L.ADAPTERS)
    if L.RSD.pick_only():
        L.premise(("THE DRY FEAST",))
        sys.exit(0)
    for machine in machines:
        one(machine)
    if FAILS:
        print("regulusmsite: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusmsite: OK - %s: a MISSION SITE appended at HERE, marked `!` and drawn FILLED "
          "on the system map, named by its model; abandoned, its POI SPENT and its record HELD; "
          "HERE made again keeps it; no `!`, the ring open, its name on the glass"
          % ", ".join(m.split("_")[2] for m in machines))


if __name__ == "__main__":
    main()
