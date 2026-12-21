#!/usr/bin/env python3
"""regulusnewrun.py - REGULUS RUN's NEW RUN pages against their host model,
pixel for pixel (REGULUS-SPEC 15.10; the row `regulus-newrun`).

    python3 tests/regulusnewrun.py [cga|herc|vga ...]   (default: all three)

On each machine boot, open REGULUS, Enter, and drive NEW RUN by keys. After
every key the card is read back - every pixel of the screen but the ship's
sub-window (R3D's, turning), on every page the mode draws - against
tools/rrnewrun.py: press() the state after the key, render_px() its page
(in the guest's own glyphs, out of TABLES).

  A. a fresh disk's slot 1 (0 CROWNS, WREN alone): SHIPS (the cursor the
     run's class: Down KITE, Enter NEED 250 MORE CROWNS, Up), Tab to PILOT
     (Right a pilot not met, Enter nothing, Left, Enter takes VANCE: the walk
     skips UPGRADES and PERKS - nothing affordable, no perk owned - to the
     HUB), the hub's arrows, Enter on UPGRADES (a price too dear), Esc, on
     PERKS, Esc, Esc the TITLE.
  B. a KILLED slot 1 put into the spine's record (19.7.4) (1400 CROWNS, four classes,
     three perks, two perk slots, the jump tank at 2, the purse): NEW RUN,
     a locked class bought (Enter asks, Esc no, Enter asks, Enter buys: the
     message, the CROWNS), Tab on through PILOT, UPGRADES (JUMP TANK III
     bought, then Down to the list's last entry: it scrolls, 15.10.9), PERKS
     (two fitted, a third refused NO FREE PERK SLOT, one unfitted, then Down
     to the last), the hub; Esc to the title - the purchases written (RRRQ_META:
     the slot's record in the spine's image holds the META rrship.cat_buy
     made, its sum good); NEW RUN again shows them.
  C. (CGA) debug mode (RRO_DEBUG poked), the seed typed on the hub, S: the
     run starts DOCKED as the chosen class (the live block: rrship.new_run
     with the picks - credits, run_perks, the ship), and LEAVE's launch, its
     first save (RR_ABI 104), writes the same into slot 1.

Red (by hand): a page's cells one cell right; the store's list not
scrolled (15.10.9: nr_stb's window taken out - B's Downs past entry 4); the walk not skipping (Tab
from PILOT shows UPGRADES); a purchase not written at Esc (B's record check).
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
import rrnewrun as N     # noqa: E402
import rrship as S       # noqa: E402
import regulustitle as RT  # noqa: E402

K = rrprobe.K
MACHINES = {"cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla",
            "vga": "os8088_xt_vga"}
OUT = os.path.abspath(os.environ.get("RRNEWRUN", os.path.join(REPO, "build", "rrnewrun")))
SHOTS = os.environ.get("RRSHOTS")
FAILS = []
KEYS = {"up": "ArrowUp", "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight",
        "tab": "Tab", "enter": "Enter", "esc": "Escape"}


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def shl_maps():
    import regulusgen as RG
    return RG._maps()[1]


def shl_rd(m, p, off, n):
    def rd(mm):
        seg = p.block()["slots"]["M1"][0]
        return bytes(mm.read((seg << 4) + off, n))
    return M.heap_read(m, rd, "SHL's bss")


def want_px(ad, st, fnt):
    pg = N.page(st)
    img = N.render_px(ad, pg, ship=False, fnt=fnt)
    vr = N.view_rect(ad, pg)
    out = {}
    for y, row in enumerate(img):
        for x, v in enumerate(row):
            if vr and vr[0] <= x < vr[0] + vr[2] and vr[1] <= y < vr[1] + vr[3]:
                continue
            out[(x, y)] = v
    return out


def compare(m, p, ad, fnt, st, tag, what):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(SHOTS, "%s-%s.png" % (tag, what.replace(" ", "-"))), wd, ht, data)
    want = want_px(ad, st, fnt)
    for name, got in RT.screens(m, p, ad):
        bad = [k for k, v in want.items() if got.get(k) != v]
        if not check(not bad, "%s: %s: page %s: %d of %d pixels differ%s"
                     % (tag, what, name, len(bad), len(want), "" if not bad else
                        " (first %s: got %s want %s)" % (bad[0], got.get(bad[0]), want[bad[0]]))):
            os.makedirs(OUT, exist_ok=True)
            stem = os.path.join(OUT, "%s-%s-%s" % (tag, what.replace(" ", "_"), name))
            RT.png(stem + "-guest.png", ad, {k: got.get(k) for k in want})
            RT.png(stem + "-model.png", ad, want)


def key(p, k, ticks=8):
    M.keystroke(p.m, k)
    p.wait_ticks(ticks)


class Walk:
    """the guest and the model driven together, compared after each key"""

    def __init__(self, m, p, ad, fnt, st, tag):
        self.m, self.p, self.ad, self.fnt, self.st, self.tag = m, p, ad, fnt, st, tag
        self.n = 0

    def look(self, what):
        compare(self.m, self.p, self.ad, self.fnt, self.st, self.tag, what)

    def keys(self, *ks):
        for k in ks:
            self.st, leave = N.press(self.st, k)
            key(self.p, KEYS.get(k, "Key%s" % k if k.isalpha() else "Digit%s" % k),
                12 if self.st.get("page") is not None else 8)
            self.n += 1
            if leave:
                return leave
            self.look("%02d %s %s" % (self.n, k, N.page(self.st).name))
        return None


LATER = dict(S.meta_new(), pts=1400, last=310, unlocked=0x07, perks_owned=0x07 | 1 << S.PK_SPARE, perk_slots=2,
             store=bytes([2, 1]) + bytes(14))


def last_cls(meta):
    """the class NEW RUN's SHIPS opens on: the slot's last, when owned"""
    k = meta["last_class"]
    return k if k < 8 and meta["unlocked"] >> k & 1 else 0


def later_record():
    """slot 1: a run ended KILLED (rrship.run_end) with LATER's META"""
    rec, _blk = S.new_slot(1, 1, 0, 0x2A18, dict(LATER))
    return S.run_end(S.load_slot(rec, 1)[1], S.SS_KILLED)


def put_records(m, p, recs):
    """`recs` {n: record} - ONE of them (19.7.4: the spine holds one record)
    - put into the spine as slot n's file read: the record, CUR n, its
    RRSW_OK; the other eight EMPTY"""
    (n, rec), = recs.items()
    d = p.spine_read(K["RR_RUN_OFF"], K["RRSAV_SIZE"])
    at = struct.unpack_from("<H", d, K["RRSAV_IMG"])[0]
    sp = p.block()["spine"]
    sw = bytearray([S.SW_EMPTY] * 9)
    sw[n - 1] = S.SW_OK
    M.heap_read(m, lambda mm: (mm.write((sp << 4) + at, bytes(rec)),
                               mm.write((sp << 4) + K["RR_RUN_OFF"] + K["RRSAV_CUR"], bytes([n])),
                               mm.write((sp << 4) + K["RR_RUN_OFF"] + K["RRSAV_SW"], bytes(sw))),
                "the save record")


def slot_record(m, p, n):
    """slot n's record as the spine holds it (zero unless it is CUR)"""
    d = p.spine_read(K["RR_RUN_OFF"], K["RRSAV_SIZE"])
    at = struct.unpack_from("<H", d, K["RRSAV_IMG"])[0]
    if d[K["RRSAV_CUR"]] != n:
        return bytes(S.SL_SIZE)
    return p.spine_read(at, S.SL_SIZE)


def one(ad, SH):
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine=MACHINES[ad], quick=True, verbose=False) as ui:
        m = ui.m
        w = ui.path("B:/REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"], "TITLE", 60.0)
        p.wait_ticks(12)
        fnt = RT.font(m, p)
        seed = lambda: struct.unpack("<H", shl_rd(m, p, SH["sh_rseed"], 2))[0]  # noqa: E731
        # A. a fresh slot
        key(p, "Enter", 12)
        st = N.first(S.meta_new(), seed=seed())
        wk = Walk(m, p, ad, fnt, st, ad + "-A")
        wk.look("00 SHIPS")
        leave = wk.keys("down", "enter", "up", "tab", "right", "enter", "left", "enter",
                        "up", "right", "enter", "down", "enter", "esc", "up", "enter",
                        "esc", "left", "down", "right", "down", "esc")  # (Left, Right off START RUN)
        check(leave == "title", "%s A: Esc on the hub leaves for the title" % ad)
        p.wait_ticks(36)                # (both of a flipping card's pages redrawn)
        check(RT.compare(m, p, ad, fnt, dict(n=1, why=S.SW_EMPTY, rec=None), ad, "A the title again"),
              "%s A: the title again, as rrtitle draws it" % ad)
        # B. a KILLED slot with CROWNS
        rec = later_record()
        put_records(m, p, {1: rec})
        key(p, "Digit1")
        key(p, "Enter", 12)
        st = N.first(dict(S.load_slot(rec, 1)[1]["meta"]), cls=1, seed=seed())
        wk = Walk(m, p, ad, fnt, st, ad + "-B")
        wk.look("00 SHIPS")
        wk.keys("down", "down", "down", "enter", "esc", "enter", "enter",  # MASTIFF bought
                "tab", "tab",                                           # PILOT, UPGRADES
                "down", "down", "down", "down", "enter", "enter",       # JUMP TANK III
                                                                        # (15.10.4: row 4)
                *["down"] * 5,                                          # (15.10.9) to the
                                                                        # list's end: it scrolls
                "tab",                                                  # PERKS
                "enter", "down", "enter", "down", "enter", "up", "enter",   # fit, fit, refused, unfit
                *["down"] * 8,                                          # (15.10.9) the end
                "tab")                                                  # the HUB
        meta = wk.st["meta"]
        leave = wk.keys("esc")
        check(leave == "title", "%s B: Esc on the hub leaves for the title" % ad)
        p.wait_ticks(30)
        why, r = S.load_slot(slot_record(m, p, 1), 1)
        check(why == S.SW_OK, "%s B: slot 1's record after the purchases loads (%r)" % (ad, why))
        if why == S.SW_OK:
            got = {k: r["meta"][k] for k in ("pts", "unlocked", "perk_slots", "perks_owned", "store")}
            exp = {k: meta[k] for k in got}
            check(got == exp, "%s B: the purchases written at Esc (RRRQ_META): %s (want %s)"
                  % (ad, got, exp))
        key(p, "Enter", 12)             # NEW RUN again: what was bought shows
        st = N.first(dict(meta), cls=last_cls(meta), seed=seed())
        Walk(m, p, ad, fnt, st, ad + "-B2").look("00 SHIPS again")
        if ad == "cga":
            run_leg(m, p, SH, fnt, meta)
        M.keystroke(m, "Escape")


def run_leg(m, p, SH, fnt, meta):
    """C. debug mode, the seed typed, the picks, the run, its first save"""
    key(p, "Escape", 12)
    sp = p.block()["spine"]
    M.heap_read(m, lambda mm: mm.write((sp << 4) + K["RR_OPT_OFF"] + K["RRO_DEBUG"], b"\x01"),
                "RRO_DEBUG")
    key(p, "Enter", 12)
    # D. LANTERN (debug mode takes it) has two utility slots: PERKS greys
    # the owned HARDPOINT with the reason (two is the most, REGULUS-SPEC
    # 15.10.3), and Enter refuses it
    st = N.first(dict(meta), cls=last_cls(meta), seed=struct.unpack("<H", shl_rd(m, p, SH["sh_rseed"], 2))[0],
                 debug=True)
    wk = Walk(m, p, "cga", fnt, st, "cga-D")
    wk.keys(*(["down"] * (6 - last_cls(meta))))
    for _ in range(3):
        if wk.st["page"] == N.P_PERKS:
            break
        wk.keys("tab")
    wk.keys(*(["down"] * S.PK_SPARE))
    wk.keys("enter")                    # (the cursor on HARDPOINT, owned)
    check(wk.st.get("msg", "").startswith("NO SLOT FITS IT ON LANTERN"),
          "D: Enter on HARDPOINT for LANTERN refused (%r)" % wk.st.get("msg"))
    for _ in range(6):
        if wk.keys("esc") == "title":
            break
    p.wait_ticks(12)
    key(p, "Enter", 12)
    st = N.first(dict(meta), cls=last_cls(meta), seed=struct.unpack("<H", shl_rd(m, p, SH["sh_rseed"], 2))[0],
                 debug=True)
    wk = Walk(m, p, "cga", fnt, st, "cga-C")
    wk.keys(*(["down"] * (3 - last_cls(meta))))             # MASTIFF, locked: debug mode takes it
    for _ in range(3):                  # to PERKS (UPGRADES skipped or not:
        if wk.st["page"] == N.P_PERKS:  # it is when nothing there is
            break                       # affordable - the prices' business)
        wk.keys("tab")
    wk.keys("enter", "down", "enter", "tab")    # two perks, the hub
    wk.keys("C", "0", "D", "E")
    picks = list(wk.st["picks"])
    wk.keys("down", "down")         # START RUN (S started it until REGULUS-SPEC
    M.keystroke(m, "Enter")         # 19.12.2: Enter on START RUN does now)
    # NO RUN-START SAVE any more (RR_ABI 104, REGULUS-SPEC 18.22.1): the run
    # starts DOCKED with RRRNF_FRESH (SHL's sh_nset does the set-up in its
    # first frame - the ship, the pilot, the bank) and RRRNF_SAVE owed, and
    # the slot is first written by LEAVE's launch. This leg used to read
    # slot 1 40 ticks into SYSTEM and so read B's stale record; now it checks
    # the LIVE run block once docked (the picks really are the run that
    # flies), then LEAVEs and checks the first save.
    _g, blk, _ = S.new_run(3, 0, 0xC0DE, dict(meta), picks=picks)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 60.0)
    except M.MartyError:
        pass
    if not check(p.block()["mode"] == K["RRMO_STATION"], "C: NEW RUN: STATION after its "
                 "set-up (%d: a run starts docked)" % p.block()["mode"]):
        return
    p.wait_ticks(4)

    def live():
        seg = p.block()["segs"]["STATE"]
        return bytes(m.read((seg << 4) + K["RRST_RUN"], S.run3_at("run_perks") + 4))

    def fields(run, what):
        for f, n in (("run_bg", 1), ("run_credits", 4), ("run_perks", 4)):
            a = S.run3_at(f)
            check(run[a:a + n] == blk[a:a + n], "C: %s run_%s %s (rrship.new_run %s)"
                  % (what, f[4:], run[a:a + n].hex(), blk[a:a + n].hex()))
        sh = S.ship_unpack(run[S.run3_at("run_ship"):S.run3_at("run_ship") + S.SHIP_SIZE])
        want = S.ship_unpack(blk[S.run3_at("run_ship"):S.run3_at("run_ship") + S.SHIP_SIZE])
        check(sh["cls"] == 3, "C: %s: the run flies MASTIFF (%d)" % (what, sh["cls"]))
        for f in ("jfuel", "util", "hull", "flares"):
            check(sh[f] == want[f], "C: %s: the ship record's %s %r (rrship.new_run %r)"
                  % (what, f, sh[f], want[f]))

    fields(live(), "docked, the live block")
    n = 0                               # the arrival's pages (19.13.1)
    while live()[S.run3_at("run_intro")] and n < 3:
        key(p, "Escape", 8)
        n += 1
    M.keystroke(m, "Escape")            # LEAVE: the launch, the run's first save
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
    except M.MartyError:
        pass
    if not check(p.block()["mode"] == K["RRMO_SYSTEM"], "C: LEAVE: SYSTEM (%d)"
                 % p.block()["mode"]):
        return
    p.wait_ticks(40)
    why, r = S.load_slot(slot_record(m, p, 1), 1)
    if not check(why == S.SW_OK, "C: the run's first save (LEAVE's): slot 1 loads (%r)" % why):
        return
    fields(r["run"], "the first save")

def main(argv):
    SH = shl_maps()
    for ad in argv or ["cga", "herc", "vga"]:
        one(ad, SH)
    print("regulusnewrun: %s" % ("OK" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
