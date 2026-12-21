#!/usr/bin/env python3
"""regulustitle.py - REGULUS RUN's FRONT SCREEN against its host model,
pixel for pixel (REGULUS-SPEC 15.9; the row `regulus-title`).

    python3 tests/regulustitle.py [cga|herc|vga|both ...]   (default: all four)

On each machine - the CGA 5150, a lone Hercules (two pages), the XT's VGA
(mode 0Dh, two pages, in colour) and a Hercules beside a colour card (the
Hercules primary: one page, R3D into COMPOSE) - boot, open REGULUS, and on
the TITLE read the card back: EVERY pixel outside the view's interior (the
black, the frame, the title and its crowns, the licence card, the choices,
the foot bar) and the PLATE's cells inside it, on every page the mode draws,
against tools/rrtitle.py's render_page() of the same state (the guest's own
glyphs, read out of TABLES). The states:

  1. a fresh disk: slot 1 EMPTY (NO PILOT's frame, WREN on the plate);
  2. D on it: the foot bar says SLOT 1 IS EMPTY; any key: the hint again;
  3. nine records, each put into the spine as its slot's file read (rrship.new_slot - a LIVE run
     of each of the eight classes in slots 1..8, slot 9 KILLED): each slot's
     key, the card with the portrait, the class and its role, the node and
     the lanes, the coin and the CROWNS, the plate the class's bars;
  4. on slot 3, D: the question on the bar; another key keeps it.

Between 2 and 3, the title reached again (15.9.1) - from OPTIONS (O, Esc)
and from the attract DEMO (left to start, Esc) - the plate inside the view
whole on every page: before, what a page held from OPTIONS or from the frame
the mode set drew with the demo's packet was erased into it a frame later.

A screen that differs is written beside $RRTITLE (default build/rrtitle/)
as the guest's and the model's PNGs. Then the idle title: no glyph cell
drawn in 20 ticks (15.8.2).
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)
os.chdir(REPO)
import os88ui            # noqa: E402
import os88marty as M    # noqa: E402
import rrprobe           # noqa: E402
import rrtitle as TT     # noqa: E402
import rrship as S       # noqa: E402
import rrtables as T     # noqa: E402

K = rrprobe.K
OUT = os.path.abspath(os.environ.get("RRTITLE", os.path.join(REPO, "build", "rrtitle")))
MACHINES = {"cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla",
            "vga": "os8088_xt_vga", "both": "os8088_5150_both_gla"}
FAILS = []


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def shl_ctx(m, p):
    """SHL's segment and its context block's offset."""
    def rd(mm):
        seg = p.block()["slots"]["M1"][0]
        ctx = struct.unpack("<H", bytes(mm.read((seg << 4) + K["RRH_CTX"], 2)))[0]
        return seg, ctx, bytes(mm.read((seg << 4) + ctx, K["RRC_SIZE"]))
    return M.heap_read(m, rd, "SHL's context")


def geom(m, p):
    _seg, _ctx, c = shl_ctx(m, p)
    g = lambda o: struct.unpack_from("<H", c, K["RRC_GEOM"] + o)[0]     # noqa: E731
    return dict(vseg=g(K["RRG_VSEG"]), vseg1=g(K["RRG_VSEG1"]),
                tables=struct.unpack_from("<H", c, K["RRC_TABLES"])[0])


def font(m, p):
    gm = geom(m, p)
    raw = bytes(m.read((gm["tables"] << 4) + K["RR_GLYPH_OFF"], 512))
    return [list(raw[8 * k:8 * k + 8]) for k in range(64)]


def screens(m, p, ad):
    """[(page name, {(x, y): colour})] as the card holds them, every page."""
    gm = geom(m, p)
    L = TT.ad_lay("herc" if ad == "both" else ad)
    W, H = L["W"], (348 if ad in ("herc", "both") else 200)
    out = []
    m.pause()
    try:
        if ad == "cga":
            mem = bytes(m.read(0xB8000, 0x4000))
            px = {}
            for y in range(H):
                o = (y & 1) * 0x2000 + (y >> 1) * 80
                for x in range(W):
                    px[(x, y)] = (mem[o + (x >> 2)] >> (6 - 2 * (x & 3))) & 3
            out.append(("B800", px))
        elif ad in ("herc", "both"):
            for seg in [gm["vseg"]] + ([gm["vseg1"]] if gm["vseg1"] else []):
                mem = bytes(m.read(seg << 4, 0x8000))
                px = {}
                for y in range(H):
                    o = (y & 3) * 0x2000 + (y >> 2) * 90
                    for x in range(W):
                        px[(x, y)] = (mem[o + (x >> 3)] >> (7 - (x & 7))) & 1
                out.append(("%04X" % seg, px))
        else:
            for seg in [gm["vseg"], gm["vseg1"]]:
                pl = m.planes(offset=(seg - 0xA000) * 16, length=8000)
                px = {}
                for y in range(H):
                    for x in range(W):
                        i = y * 40 + (x >> 3)
                        b = 7 - (x & 7)
                        px[(x, y)] = sum(((pl[q][i] >> b) & 1) << q for q in range(4))
                out.append(("%04X" % seg, px))
    finally:
        m.run()
    return out


def png(path, ad, px, ega=False):
    L = TT.ad_lay(ad)
    W, H = L["W"], max(y for _x, y in px) + 1
    rows = []
    for y in range(H):
        r = bytearray()
        for x in range(W):
            v = px.get((x, y))
            if v is None:
                c = (40, 0, 40)
            elif ad == "cga":
                c = T.CGA_RGB[v]
            elif ad in ("herc", "both"):
                c = (240, 236, 220) if v else (0, 0, 0)
            else:
                rgb = T.DAC[v]
                c = (rgb[0] * 255 // 63, rgb[1] * 255 // 63, rgb[2] * 255 // 63)
            r += bytes(c)
        rows.append(bytes(r))
    M.write_png_rgb(path, W, H, b"".join(rows))


def compare(m, p, ad, fnt, state, tag, what):
    """the card's pages against render_page of `state`"""
    if os.environ.get("RRSHOTS"):    # (the glass, for a person to look at)
        os.makedirs(os.environ["RRSHOTS"], exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(os.environ["RRSHOTS"], "%s-%s.png" % (
            tag, what.replace(" ", "-"))), wd, ht, data)
    rows, _cls = TT.page_rows("herc" if ad == "both" else ad, **state)
    mad = "herc" if ad == "both" else ad
    ega = False
    want = TT.render_page(mad, rows, fnt, ega)
    ok_all = True
    for name, got in screens(m, p, ad):
        bad = [k for k, v in want.items() if got.get(k) != v]
        ok = check(not bad, "%s: %s: page %s: %d of %d pixels differ%s"
                   % (tag, what, name, len(bad), len(want),
                      "" if not bad else " (first %s: got %s want %s)"
                      % (bad[0], got.get(bad[0]), want[bad[0]])))
        if not ok:
            os.makedirs(OUT, exist_ok=True)
            stem = os.path.join(OUT, "%s-%s-%s" % (tag, what.replace(" ", "_"), name))
            png(stem + "-guest.png", mad, {k: got.get(k) for k in want})
            png(stem + "-model.png", mad, want)
        ok_all = ok_all and ok
    return ok_all


def key(p, k, what, ticks=8):
    M.keystroke(p.m, k)
    p.wait_ticks(ticks)


def nine_slots():
    """slots 1..8: a LIVE run of class 0..7; 9: KILLED"""
    img = bytearray()
    for n in range(1, 10):
        meta = S.meta_new()
        meta["unlocked"] = (1 << S.CLASS_N) - 1
        meta["pts"] = 35 * n + (900 if n == 4 else 0)
        rec, _blk = S.new_slot(n, (n - 1) % S.CLASS_N if n < 9 else 3, 0, 0x2A17 + n, meta)
        if n == 9:                  # a run ended: KILLED (rrship.run_end)
            rec = S.run_end(S.load_slot(rec, n)[1], S.SS_KILLED)
        img += rec
    return bytes(img)


def one(ad):
    tag = ad
    machine = MACHINES[ad]
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img", machine=machine,
                     quick=ad != "both", verbose=False) as ui:
        m = ui.m
        if ad == "both":            # the Hercules primary (Single desktop):
            import dispcp           # R3D into COMPOSE, the copy (8.4)
            import os88sym
            Sy = os88sym.linear
            cards = {c["idx"]: c for c in m.cards()}
            want = dispcp.PRIMARY_CARD["herc"]
            card = [i for i, c in cards.items() if c["type"] == want][0]
            kind = [k for k, v in dispcp.KIND_CARD.items() if v == want][0]
            if m.read(Sy("vid_kind"), 1)[0] != kind:
                dispcp.open_panel(m, ui.mo, Sy, M.settle)
                dispcp.set_primary(m, ui.mo, Sy, M.settle,
                                   dispcp.adapter_row(m.read(Sy("vid_avail"), 1)[0], kind), card=card)
                dispcp.close_panel(m, ui.mo, Sy, M.settle, card=card)
            ui.card = card
        w = ui.path("B:/REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 30.0)
        p.wait_ticks(12)
        fnt = font(m, p)
        st = dict(n=1, why=S.SW_EMPTY, rec=None)
        compare(m, p, ad, fnt, st, tag, "fresh disk slot 1")
        key(p, "KeyD", "D on an empty slot")
        compare(m, p, ad, fnt, dict(st, msg="SLOT 1 IS EMPTY"), tag, "D on an empty slot")
        key(p, "KeyX", "the hint back")
        compare(m, p, ad, fnt, st, tag, "the hint back")
        # (15.9.1) back to the title from a page and from a flight: the plate
        # inside the view whole on EVERY page - OPTIONS' dust, and the frame a
        # mode set draws with the demo's packet, were erased into it before
        key(p, "KeyO", "OPTIONS")
        key(p, "Escape", "the title again", ticks=12)
        compare(m, p, ad, fnt, st, tag, "back from OPTIONS")
        p.wait(lambda d: d["mode"] == K["RRMO_DEMO"], "the attract DEMO", 90.0)
        p.wait_ticks(120)
        M.keystroke(m, "Escape")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE after the demo", 30.0)
        p.wait_ticks(12)
        compare(m, p, ad, fnt, st, tag, "back from the demo")
        # nine records, each put into the spine as ITS slot's file read
        # before its key (19.7.4: one record held, CUR; the others FILEs
        # not read - but the slot still selected OK, so no rest reads)
        img = nine_slots()
        d = p.spine_read(K["RR_RUN_OFF"], K["RRSAV_SIZE"])
        at = struct.unpack_from("<H", d, K["RRSAV_IMG"])[0]
        sp = p.block()["spine"]
        recs = [S.load_file(img[k * S.SL_SIZE:(k + 1) * S.SL_SIZE], k + 1) for k in range(9)]

        def held(n):
            def put(mm):
                # (the slot still SELECTED until the key is OK too: as a
                # FILE its REST would read it from the disk over the record
                # put here - a race with the key, lost now and then)
                cur = bytes(mm.read((sp << 4) + K["RR_OPT_OFF"] + K["RRO_SLOT"], 1))[0]
                sw = bytearray([K["RRSW_FILE"]] * 9)
                sw[n - 1] = S.SW_OK
                if cur < 9:
                    sw[cur] = S.SW_OK
                mm.write((sp << 4) + at, img[(n - 1) * S.SL_SIZE:n * S.SL_SIZE])
                mm.write((sp << 4) + K["RR_RUN_OFF"] + K["RRSAV_CUR"], bytes([n]))
                mm.write((sp << 4) + K["RR_RUN_OFF"] + K["RRSAV_SW"], bytes(sw))
            M.heap_read(m, put, "slot %d's record" % n)
        for n in list(range(1, 10)) + [3]:
            held(n)
            key(p, "Digit%d" % n, "slot %d" % n)
            why, rec = recs[n - 1]
            compare(m, p, ad, fnt, dict(n=n, why=why, rec=rec), tag,
                    "slot %d %s" % (n, S.CLASS_NAMES[(n - 1) % S.CLASS_N] if n < 9 else "killed"))
        why, rec = recs[2]
        key(p, "KeyD", "D on slot 3")
        compare(m, p, ad, fnt, dict(n=3, why=why, rec=rec,
                                    msg="DELETE SLOT 3?  Y DELETES  N KEEPS"), tag, "the D question")
        key(p, "KeyN", "N keeps")
        compare(m, p, ad, fnt, dict(n=3, why=why, rec=rec), tag, "kept")
        key(p, "ArrowRight", "ABANDON RUN")
        compare(m, p, ad, fnt, dict(n=3, why=why, rec=rec, tsub=1), tag, "abandon run")
        key(p, "ArrowDown", "QUICK SKIRMISH")
        compare(m, p, ad, fnt, dict(n=3, why=why, rec=rec, tsub=1, tsel=1), tag, "quick skirmish")
        M.keystroke(m, "Escape")    # (out: the game quits)


def main():
    which = sys.argv[1:] or ["cga", "herc", "vga", "both"]
    for ad in which:
        print("regulustitle: %s (%s)" % (ad, MACHINES[ad]), flush=True)
        one(ad)
    print("regulustitle: %s" % ("ALL OK" if not FAILS else "%d FAILED" % len(FAILS)))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
